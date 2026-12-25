"""The web server: customer chat, ops console, eval hooks and health check.

Standard library only. ThreadingHTTPServer gives each request its own thread,
so one slow TMS write-back doesn't hold up anyone else. Handlers here only read
the request and call the agent; no business rules live in this file.

Run:  python -m app.server
"""

from __future__ import annotations

import base64
import hmac
import json
import logging
import re
import time
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qsl, urlparse

from app import metrics
from app.agent import Agent, DeskError
from app.config import load_config
from app.llm import LLM
from app.loops import Poller, start_background
from app.masking import setup_logging
from app.storage import Store
from app.tms_client import TMSClient, TMSError, TransportError

log = logging.getLogger("server")
STATIC = Path(__file__).parent / "static"
MAX_BODY = 64 * 1024
MAX_TEXT = 2000


class HTTPError(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status, self.message = status, message


class App:
    """Everything the handlers need, built once at startup (or by a test)."""

    def __init__(self, config, client_for=None, **agent_options):
        self.config = config
        self.store = Store(config.db_path)
        client_for = client_for or (lambda key: TMSClient(config.tms_base_url, key))
        llm = LLM(config, self.store) if config.llm_provider != "none" and config.llm_api_key else None
        self.agent = Agent(self.store, client_for, config, llm=llm, **agent_options)
        self.poller = Poller(self.agent, self.store, config)

    def conversation(self, conv_id: str) -> dict:
        conv = self.store.get(conv_id)
        if not conv:
            raise HTTPError(404, "no such conversation")
        return conv

    def start_from_tms(self, awb: str, api_key: str) -> dict:
        ndr = self.agent.client_for(api_key).get_ndr_by_awb(awb)
        if not ndr:
            raise HTTPError(404, "no NDR for this awb")
        return self.agent.start(ndr, api_key)


# ---- one function per endpoint: (app, body, query, *path parts) -> JSON-able data ----

def health(app, body, query):
    return {"ok": True, "conversations": app.store.one("SELECT COUNT(*) AS n FROM conversations")["n"],
            "poller": bool(app.config.tms_api_key), "eval_hooks": app.config.eval_hooks_enabled}


def eval_start(app, body, query):
    if not app.config.eval_hooks_enabled:
        raise HTTPError(404, "not found")
    conv = app.start_from_tms(text_field(body, "awb"), text_field(body, "tms_api_key"))
    return {"conversation_id": conv["id"], "messages": bot_texts(app, conv["id"])}


def eval_message(app, body, query, conv_id):
    if not app.config.eval_hooks_enabled:
        raise HTTPError(404, "not found")
    app.conversation(conv_id)
    return {"messages": [{"text": t} for t in app.agent.handle_message(conv_id, text_field(body, "text"))]}


def bot_texts(app, conv_id):
    return [{"text": m["text"]} for m in app.store.messages(conv_id) if m["direction"] == "out"]


def chat_read(app, body, query, conv_id):
    conv = app.conversation(conv_id)
    # Only what the customer may see: no states, drafts or internal notes.
    return {"brand": conv["brand"], "messages": [{"id": m["id"], "mine": m["direction"] == "in", "text": m["text"],
                                                  "at": m["created_at"]} for m in app.store.messages(conv_id)]}


def chat_send(app, body, query, conv_id):
    app.conversation(conv_id)
    app.agent.handle_message(conv_id, text_field(body, "text"))
    return chat_read(app, body, query, conv_id)


def ops_list(app, body, query):
    where, args = ["1 = 1"], []
    for field, column in {"state": "state", "reason": "reason_code", "brand": "brand", "language": "language"}.items():
        if query.get(field):
            where.append(f"{column} = ?")
            args.append(query[field])
    if query.get("awb"):
        where.append("awb LIKE ?")
        args.append(f"%{query['awb']}%")
    rows = app.store.query(
        "SELECT id, awb, brand, reason_code, language, state, outcome, ops_reason, takeover, attempted_at, "
        "first_contact_at, last_customer_at, resolved_at, created_at, "
        "MAX(created_at, COALESCE(last_bot_at, 0), COALESCE(last_customer_at, 0)) AS active_at "
        f"FROM conversations WHERE {' AND '.join(where)} ORDER BY active_at DESC LIMIT 200", args)
    brands = [r["brand"] for r in app.store.query("SELECT DISTINCT brand FROM conversations ORDER BY brand")]
    return {"conversations": rows, "brands": brands, "metrics": metrics.compute(app.store)}


def ops_detail(app, body, query, conv_id):
    conv = app.conversation(conv_id)
    del conv["tms_key"]  # never leaves the server
    return {"conversation": conv, "messages": app.store.messages(conv_id), "events": app.store.events(conv_id),
            "writes": app.store.writes(conv_id)}


def ops_take_over(app, body, query, conv_id):
    app.conversation(conv_id)
    app.agent.take_over(conv_id)
    return {"ok": True}


def ops_hand_back(app, body, query, conv_id):
    app.conversation(conv_id)
    app.agent.hand_back(conv_id)
    return {"ok": True}


def ops_message(app, body, query, conv_id):
    app.conversation(conv_id)
    app.agent.desk_message(conv_id, text_field(body, "text"))
    return {"ok": True}


def ops_start(app, body, query):
    """Demo form: start from an existing AWB, or make a fresh test NDR in the sandbox."""
    key = app.config.tms_api_key
    if not key:
        raise HTTPError(400, "TMS_API_KEY is not set on this server")
    if body.get("awb"):
        conv = app.start_from_tms(text_field(body, "awb"), key)
    else:
        ndr = app.agent.client_for(key).create_test_ndr(text_field(body, "reason_code"), body.get("language") or None,
                                                        body.get("customer_name") or "Demo Customer")
        conv = app.agent.start(ndr, key)
    return {"conversation_id": conv["id"]}


def webhook(app, body, query):
    """The TMS says something is new. We don't trust the body, we just poll sooner."""
    app.poller.wake.set()
    return {"ok": True}


ID = r"([0-9a-f]{32})"
ROUTES = [
    ("GET", r"/health", health),
    ("POST", r"/api/eval/conversations", eval_start),
    ("POST", rf"/api/eval/conversations/{ID}/messages", eval_message),
    ("GET", rf"/api/chat/{ID}/messages", chat_read),
    ("POST", rf"/api/chat/{ID}/messages", chat_send),
    ("POST", r"/api/webhooks/tms", webhook),
    ("GET", r"/api/ops/conversations", ops_list),
    ("GET", rf"/api/ops/conversations/{ID}", ops_detail),
    ("POST", rf"/api/ops/conversations/{ID}/takeover", ops_take_over),
    ("POST", rf"/api/ops/conversations/{ID}/handback", ops_hand_back),
    ("POST", rf"/api/ops/conversations/{ID}/message", ops_message),
    ("POST", r"/api/ops/start", ops_start),
]
PAGES = {r"/ops": "ops.html", rf"/chat/{ID}": "chat.html"}


def text_field(body: dict, name: str) -> str:
    value = body.get(name)
    if not isinstance(value, str) or not value.strip():
        raise HTTPError(400, f"'{name}' must be a non-empty string")
    return value.strip()[:MAX_TEXT]


class Handler(BaseHTTPRequestHandler):
    app: App  # set by make_server
    protocol_version = "HTTP/1.1"
    timeout = 90  # seconds a silent connection may stay open

    def do_GET(self):
        self._handle("GET")

    def do_POST(self):
        self._handle("POST")

    def _handle(self, method: str) -> None:
        started, self.status, self.why = time.monotonic(), 0, ""
        try:
            self._answer(method)
        finally:
            path = urlparse(self.path).path[:200]
            # The open pages ask for news every few seconds. Those lines would bury the rest.
            routine = method == "GET" and self.status == 200 and path.startswith(("/api/", "/health"))
            level = logging.DEBUG if routine else logging.WARNING if self.status >= 400 else logging.INFO
            log.log(level, "%s %s -> %s in %.2fs %s", method, path, self.status or "caller hung up", time.monotonic() - started, self.why)

    def _answer(self, method: str) -> None:
        try:
            body = self._read_body() if method == "POST" else {}  # always read it, or keep-alive breaks
            url = urlparse(self.path)
            path = url.path.rstrip("/") or "/"
            if path.startswith(("/ops", "/api/ops")) and not self._logged_in():
                self.why = "login needed"
                return self._reply(401, b'{"error":"login needed"}', "application/json",
                                   {"WWW-Authenticate": 'Basic realm="NDR desk"'})
            if method == "GET" and path == "/":
                return self._reply(302, b"", "text/plain", {"Location": "/ops"})
            for pattern, filename in PAGES.items():
                if method == "GET" and re.fullmatch(pattern, path):
                    return self._reply(200, (STATIC / filename).read_bytes(), "text/html; charset=utf-8")
            for route_method, pattern, endpoint in ROUTES:
                match = re.fullmatch(pattern, path)
                if match and route_method == method:
                    return self._json(200, endpoint(self.app, body, dict(parse_qsl(url.query)), *match.groups()))
            self._json(404, {"error": "not found"})
        except HTTPError as e:
            self._json(e.status, {"error": e.message})
        except DeskError as e:
            self._json(409, {"error": str(e)})
        except TMSError as e:
            bad_key = e.status in (401, 403)
            self._json(400 if bad_key else 502, {"error": "the TMS refused this API key" if bad_key else "the TMS is not answering"})
        except TransportError:
            self._json(502, {"error": "the TMS is not answering"})
        except (BrokenPipeError, ConnectionResetError):
            pass  # the caller hung up
        except Exception:
            log.error("request failed: %s", traceback.format_exc())
            self._json(500, {"error": "internal error"})

    def _read_body(self) -> dict:
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            length = 0
        if length > MAX_BODY:
            self.close_connection = True
            raise HTTPError(413, "body too large")
        raw = self.rfile.read(length)
        # Asking for JSON also stops other websites from posting forms to the console.
        if raw and "application/json" not in self.headers.get("Content-Type", ""):
            raise HTTPError(415, "send application/json")
        try:
            body = json.loads(raw or b"{}")
        except ValueError:
            raise HTTPError(400, "body is not valid JSON") from None
        if not isinstance(body, dict):
            raise HTTPError(400, "body must be a JSON object")
        return body

    def _logged_in(self) -> bool:
        """Basic auth on the console, only if OPS_PASSWORD is set. Any user name works."""
        password = self.app.config.ops_password
        if not password:
            return True
        try:
            given = base64.b64decode(self.headers.get("Authorization", "").removeprefix("Basic ")).decode()
        except ValueError:
            return False
        return hmac.compare_digest(given.partition(":")[2].encode(), password.encode())

    def _json(self, status: int, data) -> None:
        if status >= 400:
            self.why = data["error"]
        self._reply(status, json.dumps(data, ensure_ascii=False).encode(), "application/json; charset=utf-8")

    def _reply(self, status: int, body: bytes, content_type: str, headers: dict | None = None) -> None:
        self.status = status
        self.send_response(status)
        for name, value in {"Content-Type": content_type, "Content-Length": str(len(body)), "Cache-Control": "no-store",
                            "X-Content-Type-Options": "nosniff", "X-Frame-Options": "DENY", **(headers or {})}.items():
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(body)

    def log_request(self, code="-", size="-"):
        pass  # _handle writes its own line, with the time taken

    def log_message(self, fmt, *args):  # broken requests: through our masked logger instead of stderr
        log.warning("bad request: %s", fmt % args)


def make_server(app: App, port: int, host: str = "0.0.0.0") -> ThreadingHTTPServer:
    handler = type("BoundHandler", (Handler,), {"app": app})
    server = ThreadingHTTPServer((host, port), handler)
    server.daemon_threads = True
    return server


def main() -> None:
    config = load_config()
    setup_logging(config)
    log.info("starting: database %s, LLM %s, console password %s", config.db_path, config.llm_provider, "set" if config.ops_password else "NOT set")
    app = App(config)
    start_background(app.agent, app.poller, config)
    log.info("listening on port %d, eval hooks %s", config.port, "on" if config.eval_hooks_enabled else "off")
    make_server(app, config.port).serve_forever()


if __name__ == "__main__":
    main()
