"""Tests over real HTTP: the eval hooks, the chat, the console and the poller."""

import base64
import json
import threading
import time
import unittest
import urllib.error
import urllib.request

from app import tms_client
from app.config import Config
from app.server import App, make_server
from app.tms_client import TMSClient
from tests.fake_tms import FakeTMS
from tests.helpers import KEY, make_ndr


class ServerCase(unittest.TestCase):
    config = {}

    def setUp(self):
        tms_client._buckets.clear()
        now = time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime())
        self.tms = FakeTMS([make_ndr(n, attempted_at=now) for n in range(1, 61)], lost_rate=0.5, seed=4)
        self.config = Config(**{"db_path": ":memory:", "tms_api_key": KEY, "eval_hooks_enabled": True, **self.config})
        self.app = App(self.config, lambda key: TMSClient("https://fake", key, transport=self.tms, sleep=lambda s: None, rate_per_min=1e6))
        self.server = make_server(self.app, 0, "127.0.0.1")
        self.base = f"http://127.0.0.1:{self.server.server_address[1]}"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()

    def call(self, path, body=None, headers=None):
        request = urllib.request.Request(self.base + path, data=None if body is None else json.dumps(body).encode(),
                                         headers={"Content-Type": "application/json", **(headers or {})})
        try:
            with urllib.request.urlopen(request, timeout=10) as reply:
                raw, status = reply.read(), reply.status
        except urllib.error.HTTPError as e:
            raw, status = e.read(), e.code
        try:
            return status, json.loads(raw)
        except ValueError:
            return status, raw.decode()


class EvalHookTests(ServerCase):
    def test_full_conversation(self):
        status, started = self.call("/api/eval/conversations", {"awb": "AWB00001", "tms_api_key": "grader-key"})
        self.assertEqual((status, set(started), len(started["messages"])), (200, {"conversation_id", "messages"}, 2))
        path = f"/api/eval/conversations/{started['conversation_id']}/messages"
        self.call(path, {"text": "kal shaam ko bhej do"})
        status, reply = self.call(path, {"text": "Haan sahi hai"})
        self.assertEqual((status, set(reply), len(reply["messages"])), (200, {"messages"}, 1))
        self.assertEqual(self.tms.count("AWB00001"), 1)  # already written when the hook answers
        self.call(path, {"text": "STOP"})
        self.assertEqual(self.call(path, {"text": "hello"}), (200, {"messages": []}))

    def test_bad_requests(self):
        self.assertEqual(self.call("/api/eval/conversations", {"awb": "NOPE", "tms_api_key": "k"})[0], 404)
        self.assertEqual(self.call("/api/eval/conversations", {"awb": "AWB00001"})[0], 400)
        self.assertEqual(self.call("/api/eval/conversations/" + "0" * 32 + "/messages", {"text": "hi"})[0], 404)


class HooksOffTests(ServerCase):
    config = {"eval_hooks_enabled": False}

    def test_404_when_off(self):
        self.assertEqual(self.call("/api/eval/conversations", {"awb": "AWB00001", "tms_api_key": "k"})[0], 404)


class ConsoleTests(ServerCase):
    config = {"ops_password": "pässword"}

    def auth(self, password):
        return {"Authorization": "Basic " + base64.b64encode(f"desk:{password}".encode()).decode()}

    def test_login_list_takeover_and_metrics(self):
        for path in ("/ops", "/api/ops/conversations"):
            self.assertEqual(self.call(path)[0], 401)
            self.assertEqual(self.call(path, headers=self.auth("wrong"))[0], 401)
        ok = self.auth("pässword")
        self.assertIn("NDR desk", self.call("/ops", headers=ok)[1])
        conv_id = self.call("/api/ops/start", {"awb": "AWB00002"}, ok)[1]["conversation_id"]
        self.call(f"/api/chat/{conv_id}/messages", {"text": "tomorrow evening"})
        self.call(f"/api/ops/conversations/{conv_id}/takeover", {}, ok)
        self.assertEqual(self.call(f"/api/ops/conversations/{conv_id}/message", {"text": "free delivery for you"}, ok)[0], 409)
        self.assertEqual(self.call(f"/api/ops/conversations/{conv_id}/message", {"text": "Hello from the desk"}, ok)[0], 200)
        chat = self.call(f"/api/chat/{conv_id}/messages")[1]
        self.assertEqual(chat["messages"][-1]["text"], "Hello from the desk")
        detail = self.call(f"/api/ops/conversations/{conv_id}", headers=ok)[1]
        self.assertNotIn(KEY, json.dumps(detail))
        found = self.call("/api/ops/conversations?state=human&awb=00002", headers=ok)[1]
        self.assertEqual((len(found["conversations"]), found["metrics"]["takeovers"]), (1, 1))
        self.assertEqual(self.call("/api/ops/conversations?state=resolved", headers=ok)[1]["conversations"], [])

    def test_pages_and_health(self):
        self.assertEqual(self.call("/health")[1]["ok"], True)
        self.assertIn("<form", self.call("/chat/" + "a" * 32)[1])
        self.assertEqual(self.call("/nope")[0], 404)


class PollerTests(ServerCase):
    config = {"poll_max_new_per_cycle": 25, "poll_backlog_limit": 1000}

    def test_every_ndr_once_and_new_ones_first(self):
        poller = self.app.poller
        poller.poll_once()
        # NDR 60 is on the last page, so it is picked up in the very first cycle.
        self.assertIsNotNone(self.app.store.one("SELECT id FROM conversations WHERE ndr_id = 'NDR00060'"))
        for _ in range(6):
            poller.poll_once()
        count = self.app.store.one("SELECT COUNT(*) AS n, COUNT(DISTINCT ndr_id) AS d FROM conversations")
        self.assertEqual((count["n"], count["d"]), (60, 60))


if __name__ == "__main__":
    unittest.main()
