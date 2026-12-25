"""Client for Dellivery's TMS (transport management system) API.

Every call the app makes to the TMS goes through this one module, so the
rules the TMS team asked for live in one place:

- Rate limit: 30 requests a minute per API key. We stay at 25 to keep
  headroom, with one token bucket per key (the eval hooks bring their own key).
- Flaky server: 5xx, timeouts and dropped connections are retried with
  exponential backoff (1s, 2s, 4s, 8s) plus a little random jitter.
- Pagination: the NDR feed returns 50 per page; we follow next_page to the end.
- Idempotent writes: every write sends an Idempotency-Key header, and every
  retry of that write reuses the SAME key. Before retrying a write whose
  response was lost, we read the shipment back and stop if the change is
  already there. So a lost response can never turn into a second reschedule.

Only the Python standard library is used, so the module is easy to read and
has nothing to install.
"""

from __future__ import annotations

import json
import logging
import random
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from typing import Any, Callable, Iterator

log = logging.getLogger("tms")

# Status codes worth retrying: the server or a proxy had a bad moment.
RETRYABLE_STATUS = {500, 502, 503, 504}


class TransportError(Exception):
    """The request may or may not have reached the TMS (timeout, reset).

    This is the dangerous case for writes: the TMS might have applied the
    change and we just never heard back.
    """


class TMSError(Exception):
    """The TMS answered with an error we should not retry (like 400 or 404)."""

    def __init__(self, status: int, body: Any):
        super().__init__(f"TMS returned {status}: {body}")
        self.status = status
        self.body = body
        error = body.get("error") if isinstance(body, dict) else None
        self.code = error.get("code", "") if isinstance(error, dict) else ""  # e.g. "OPTED_OUT"


@dataclass
class Response:
    status: int
    headers: dict
    data: Any  # parsed JSON, or None


# A transport sends one HTTP request and returns (status, headers, body bytes).
# The real one uses urllib; tests plug in a fake TMS instead.
# Arguments: method, url, headers, body, timeout.
Transport = Callable[..., tuple]


def urllib_transport(method: str, url: str, headers: dict, body: bytes | None,
                     timeout: float) -> tuple[int, dict, bytes]:
    req = urllib.request.Request(url, data=body, method=method, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, dict(resp.headers), resp.read()
    except urllib.error.HTTPError as e:  # 4xx and 5xx still carry a body
        return e.code, dict(e.headers or {}), e.read()
    except (urllib.error.URLError, TimeoutError, ConnectionError, OSError) as e:
        raise TransportError(str(e)) from e


class TokenBucket:
    """Allows `rate_per_min` requests a minute, refilling smoothly.

    acquire() blocks until a token is free. Thread-safe, because the poller,
    the reminder loop and web requests can all call the TMS at once.
    """

    def __init__(self, rate_per_min: float, clock=time.monotonic, sleep=time.sleep):
        self.capacity = max(1.0, rate_per_min / 6)  # allow a small burst (~10s worth)
        self.tokens = self.capacity
        self.refill_per_sec = rate_per_min / 60.0
        self.clock, self.sleep = clock, sleep
        self.updated = clock()
        self.lock = threading.Lock()

    def acquire(self) -> None:
        while True:
            with self.lock:
                now = self.clock()
                self.tokens = min(self.capacity,
                                  self.tokens + (now - self.updated) * self.refill_per_sec)
                self.updated = now
                if self.tokens >= 1 - 1e-9:  # small tolerance for float rounding
                    self.tokens -= 1
                    return
                wait = max(0.01, (1 - self.tokens) / self.refill_per_sec)
            self.sleep(wait)


# One bucket per API key, shared by every client object that uses that key.
_buckets: dict[str, TokenBucket] = {}
_buckets_lock = threading.Lock()


def bucket_for(api_key: str, rate_per_min: float, clock, sleep) -> TokenBucket:
    with _buckets_lock:
        if api_key not in _buckets:
            _buckets[api_key] = TokenBucket(rate_per_min, clock, sleep)
        return _buckets[api_key]


def mask_key(api_key: str) -> str:
    """Show only the last 4 characters of a key in logs."""
    return "****" + api_key[-4:] if api_key else "(none)"


def write_applied(shipment: Any, action: str, payload: dict) -> bool:
    """Does this shipment show the change we asked for?

    Used in two places: on the answer to a write (a reused Idempotency-Key makes
    the TMS replay its OLD answer with a 200, so a 200 alone proves nothing), and
    on the shipment we read back after a response was lost.
    Field names are the real ones, recorded in docs/tms-notes.md.
    """
    if not isinstance(shipment, dict):
        return False
    if action == "reattempt":
        booked = shipment.get("next_attempt") or {}
        return booked.get("date") == payload["date"] and booked.get("slot") == payload["slot"]
    if action == "address":
        saved = shipment.get("address") or {}
        return all((saved.get(f) or "") == (payload[f] or "")
                   for f in ("line1", "landmark", "city", "pincode"))
    if action == "payment_mode":
        # The TMS says PREPAID_PENDING until the customer has paid.
        return str(shipment.get("payment_mode", "")).upper().startswith("PREPAID")
    if action == "rto":
        return shipment.get("status") == "RTO_CONFIRMED"
    if action == "opt_out":
        return shipment.get("opted_out") is True
    return False


class TMSClient:
    def __init__(self, base_url: str, api_key: str, *, transport: Transport | None = None,
                 rate_per_min: float = 25, max_tries: int = 5, timeout: float = 10.0,
                 sleep=time.sleep, clock=time.monotonic, rng: random.Random | None = None):
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.transport = transport or urllib_transport
        self.max_tries = max_tries
        self.timeout = timeout
        self.sleep = sleep
        self.rng = rng or random.Random()
        self.bucket = bucket_for(api_key, rate_per_min, clock, sleep)

    # ---- low level ---------------------------------------------------------

    def _backoff(self, attempt: int, retry_after: str | None = None) -> None:
        """Wait before the next try: Retry-After if the TMS sent one, else 1, 2, 4, 8s."""
        if retry_after:
            try:
                self.sleep(float(retry_after))
                return
            except ValueError:
                pass
        delay = min(8.0, 2 ** (attempt - 1))
        self.sleep(delay + self.rng.uniform(0, 0.3 * delay))

    def _send_once(self, method: str, path: str, params: dict | None,
                   body: dict | None, idem_key: str | None) -> Response:
        url = self.base_url + path
        if params:
            url += "?" + urllib.parse.urlencode({k: v for k, v in params.items() if v is not None})
        headers = {"Authorization": f"Bearer {self.api_key}", "Accept": "application/json"}
        raw = None
        if body is not None:
            headers["Content-Type"] = "application/json"
            raw = json.dumps(body).encode()
        if idem_key:
            headers["Idempotency-Key"] = idem_key
        self.bucket.acquire()  # never more than our share of 30/min
        started = time.monotonic()
        status, resp_headers, resp_body = self.transport(method, url, headers, raw, self.timeout)
        log.info("%s %s page=%s -> %d in %.2fs", method, path, (params or {}).get("page", "-"), status, time.monotonic() - started)
        try:
            data = json.loads(resp_body) if resp_body else None
        except ValueError:
            data = None
        return Response(status, {k.lower(): v for k, v in resp_headers.items()}, data)

    def request(self, method: str, path: str, *, params: dict | None = None,
                body: dict | None = None, idem_key: str | None = None,
                ok_statuses=(200, 201, 202, 204)) -> Response:
        """Send a request, retrying 429, 5xx and transport errors. Used for reads."""
        last_error: Exception | None = None
        for attempt in range(1, self.max_tries + 1):
            try:
                resp = self._send_once(method, path, params, body, idem_key)
            except TransportError as e:
                last_error = e
                log.warning("TMS %s %s: no response (try %d): %s", method, path, attempt, e)
                self._backoff(attempt)
                continue
            if resp.status in ok_statuses:
                return resp
            if resp.status == 429:
                log.warning("TMS rate limited %s %s (try %d)", method, path, attempt)
                self._backoff(attempt, resp.headers.get("retry-after"))
                last_error = TMSError(429, resp.data)
                continue
            if resp.status in RETRYABLE_STATUS:
                log.warning("TMS %s %s returned %d (try %d)", method, path, resp.status, attempt)
                last_error = TMSError(resp.status, resp.data)
                self._backoff(attempt)
                continue
            raise TMSError(resp.status, resp.data)  # 400, 401, 404...: don't retry
        raise last_error or TMSError(0, "no response")

    # ---- reads ---------------------------------------------------------------

    def get_ndr_page(self, page: int, status: str = "open", per_page: int = 50) -> dict:
        """One page of the feed: {"data": [...], "total": n, "next_page": n or null}."""
        return self.request("GET", "/v1/ndr",
                            params={"status": status, "page": page, "per_page": per_page}).data

    def iter_ndrs(self, status: str = "open", per_page: int = 50,
                  start_page: int = 1) -> Iterator[tuple[int, list]]:
        """Yield (page_number, events) for every page until next_page is null."""
        page: int | None = start_page
        while page:
            data = self.get_ndr_page(page, status, per_page)
            yield page, data["data"]
            page = data["next_page"]

    def get_ndr_by_awb(self, awb: str) -> dict | None:
        """Find the NDR event for one shipment. The TMS ignores status when awb is given."""
        for item in self.request("GET", "/v1/ndr", params={"awb": awb}).data["data"]:
            if item.get("awb") == awb:
                return item
        return None

    def create_test_ndr(self, reason_code: str, language: str | None, customer_name: str) -> dict:
        """Sandbox only: make a fresh NDR for a demo or a live check."""
        return self.request("POST", "/v1/sandbox/ndr", body={
            "reason_code": reason_code, "language": language, "customer_name": customer_name}).data

    def get_shipment(self, awb: str) -> Any:
        return self.request("GET", f"/v1/shipments/{urllib.parse.quote(awb)}").data

    def pincode_serviceable(self, pincode: str) -> bool:
        """True only if the TMS says it delivers to this pincode."""
        data = self.request("GET", f"/v1/pincodes/{urllib.parse.quote(pincode)}").data
        return data.get("serviceable") is True

    # ---- writes ------------------------------------------------------------

    def write(self, action: str, awb: str, path: str, payload: dict, idem_key: str,
              on_event: Callable[[str, dict], None] | None = None) -> dict:
        """Send one write exactly once, from the TMS's point of view.

        Returns {"status": "confirmed" | "confirmed_by_readback", "tries": n, "response": ...}
        Raises TMSError if the TMS rejects it, or after every try fails.
        on_event(kind, detail) lets the caller record each step in the timeline.
        """
        emit = on_event or (lambda kind, detail: None)
        last_error: Exception | None = None
        maybe_applied = False  # did an earlier try end without a clear answer?
        for attempt in range(1, self.max_tries + 1):
            if maybe_applied:
                # Read before retry: maybe the last try worked and only the reply was lost.
                try:
                    if write_applied(self.get_shipment(awb), action, payload):
                        emit("write_confirmed_by_readback", {"action": action, "tries": attempt - 1})
                        return {"status": "confirmed_by_readback", "tries": attempt - 1}
                except (TMSError, TransportError) as e:
                    log.warning("read-back of %s failed: %s", awb, e)
            if attempt > 1:
                emit("write_retry", {"action": action, "try": attempt})
            try:
                resp = self._send_once("POST", path, None, payload, idem_key)
            except TransportError as e:
                last_error, maybe_applied = e, True
                log.warning("write %s %s: response lost (try %d)", action, awb, attempt)
                self._backoff(attempt)
                continue
            if resp.status in (200, 201):
                if not write_applied(resp.data, action, payload):
                    # Same key, different details: the TMS replayed an older answer.
                    emit("write_failed", {"action": action, "error": "TMS kept an earlier write"})
                    raise TMSError(resp.status, "answer does not show the requested change")
                emit("write_confirmed", {"action": action, "tries": attempt})
                return {"status": "confirmed", "tries": attempt, "response": resp.data}
            if resp.status == 429:  # turned away at the door, so certainly not applied
                last_error = TMSError(resp.status, resp.data)
                self._backoff(attempt, resp.headers.get("retry-after"))
                continue
            if resp.status in RETRYABLE_STATUS:
                last_error, maybe_applied = TMSError(resp.status, resp.data), True
                self._backoff(attempt)
                continue
            # Everything else is a clear no: 422 bad date or pincode, 409 customer opted out.
            emit("write_rejected", {"action": action, "status": resp.status, "body": resp.data})
            raise TMSError(resp.status, resp.data)
        # Out of tries. The last try may still have worked, so look one final time.
        try:
            if write_applied(self.get_shipment(awb), action, payload):
                emit("write_confirmed_by_readback", {"action": action, "tries": self.max_tries})
                return {"status": "confirmed_by_readback", "tries": self.max_tries}
        except (TMSError, TransportError) as e:
            log.warning("final read-back of %s failed: %s", awb, e)
        emit("write_failed", {"action": action, "error": str(last_error)})
        raise last_error or TMSError(0, "no response")

    def reattempt(self, awb, date, slot, idem_key, note="", **kw):
        payload = {"date": date, "slot": slot, "note": note}
        return self.write("reattempt", awb, f"/v1/shipments/{awb}/reattempt", payload, idem_key, **kw)

    def update_address(self, awb, line1, landmark, city, pincode, idem_key, **kw):
        payload = {"line1": line1, "landmark": landmark, "city": city, "pincode": pincode}
        return self.write("address", awb, f"/v1/shipments/{awb}/address", payload, idem_key, **kw)

    def switch_to_prepaid(self, awb, idem_key, **kw):
        return self.write("payment_mode", awb, f"/v1/shipments/{awb}/payment-mode",
                          {"mode": "prepaid"}, idem_key, **kw)

    def mark_rto(self, awb, reason, idem_key, **kw):
        return self.write("rto", awb, f"/v1/shipments/{awb}/rto", {"reason": reason}, idem_key, **kw)

    def opt_out(self, awb, idem_key, **kw):
        return self.write("opt_out", awb, f"/v1/shipments/{awb}/opt-out", {}, idem_key, **kw)
