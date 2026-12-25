"""An in-memory stand-in for the Dellivery TMS sandbox, for tests and the eval.

Response shapes, error codes and replay behaviour are copied from the real
sandbox (see docs/tms-notes.md), plus the bad behaviour the graders use:
- 30 requests a minute per key (429 with Retry-After when exceeded)
- random 500s before a write is applied
- "lost responses": the write IS applied, but the caller gets a timeout or a 500
- Idempotency-Key dedupe on writes (can be switched off to prove the
  read-back check works on its own)

It plugs into TMSClient as its `transport`, so no network is used.
"""

from __future__ import annotations

import copy
import datetime as dt
import json
import random
import re
import urllib.parse

from app.tms_client import TransportError


class FakeTMS:
    def __init__(self, ndrs: list, *, error_rate=0.0, lost_rate=0.0, dedupe=True,
                 rate_limit=None, clock=None, seed=1, bad_pincodes=frozenset(), today=None):
        self.ndrs = {n["awb"]: dict(n) for n in ndrs}
        self.shipments = {n["awb"]: self._new_shipment(n) for n in ndrs}
        self.error_rate, self.lost_rate = error_rate, lost_rate
        self.dedupe = dedupe
        self.rate_limit = rate_limit  # requests per minute, or None
        self.clock = clock
        self.rng = random.Random(seed)
        self.bad_pincodes = set(bad_pincodes)
        self.today = today            # a date: switches on the TMS's own date rules
        self.seen_keys: dict = {}
        self.writes: list = []        # (awb, action, payload) actually applied
        self.request_times: list = []
        self.calls = 0

    @staticmethod
    def _new_shipment(n):
        return {"awb": n["awb"], "status": "NDR", "payment_mode": "COD", "payment_link": None,
                "address": dict(n["address"]), "next_attempt": None, "opted_out": False,
                "timeline": [{"event": "DELIVERY_FAILED", "detail": n["reason_code"]}]}

    def count(self, awb: str, action: str | None = None) -> int:
        """How many writes were really applied to one shipment."""
        return sum(1 for a, act, _ in self.writes if a == awb and action in (None, act))

    def __call__(self, method, url, headers, body, timeout):
        self.calls += 1
        if self.rate_limit and self.clock:
            now = self.clock()
            self.request_times = [t for t in self.request_times if now - t < 60]
            if len(self.request_times) >= self.rate_limit:
                wait = 60 - (now - self.request_times[0])  # until the oldest call leaves the window
                return 429, {"Retry-After": f"{wait:.1f}"}, b'{"error":{"code":"RATE_LIMITED"}}'
            self.request_times.append(now)
        if self.rng.random() < self.error_rate:
            return self._error(500, "INTERNAL")  # failed before doing anything
        parsed = urllib.parse.urlparse(url)
        path, query = parsed.path, dict(urllib.parse.parse_qsl(parsed.query))
        if method == "POST":
            return self._write(path, json.loads(body or b"{}"), headers.get("Idempotency-Key"))
        return self._read(path, query)

    def _json(self, status, data, headers=None):
        return status, headers or {}, json.dumps(data).encode()

    def _error(self, status, code):
        return self._json(status, {"error": {"code": code, "message": code}})

    def _read(self, path, query):
        if path == "/v1/ndr":
            if "awb" in query:  # the real one ignores status here and adds it to the event
                items = [n for a, n in self.ndrs.items() if a == query["awb"]]
            else:
                items = [n for a, n in self.ndrs.items() if self.shipments[a]["status"] == "NDR"]
            page, per = int(query.get("page", 1)), int(query.get("per_page", 50))
            more = page * per < len(items)
            return self._json(200, {"data": items[(page - 1) * per: page * per], "page": page,
                                    "per_page": per, "total": len(items),
                                    "next_page": page + 1 if more else None})
        m = re.fullmatch(r"/v1/shipments/([^/]+)", path)
        if m and m.group(1) in self.shipments:
            return self._json(200, self.shipments[m.group(1)])
        m = re.fullmatch(r"/v1/pincodes/(\d+)", path)
        if m:
            pin = m.group(1)
            valid = len(pin) == 6
            return self._json(200, {"pincode": pin, "valid": valid, "serviceable":
                                    valid and pin[0] != "0" and pin not in self.bad_pincodes})
        return self._error(404, "NOT_FOUND")

    def _write(self, path, payload, key):
        m = re.fullmatch(r"/v1/shipments/([^/]+)/(reattempt|address|payment-mode|rto|opt-out)", path)
        if not m or m.group(1) not in self.shipments:
            return self._error(404, "NOT_FOUND")
        awb, action = m.group(1), m.group(2)
        if self.dedupe and key and key in self.seen_keys:  # replay the first answer, whatever is asked now
            return self._json(200, self.seen_keys[key], {"Idempotent-Replay": "true"})
        ship = self.shipments[awb]
        problem = self._problem(ship, action, payload)
        if problem:
            return self._error(*problem)
        # Apply the write.
        self.writes.append((awb, action, payload))
        if action == "reattempt":
            ship["status"] = "REATTEMPT_SCHEDULED"
            ship["next_attempt"] = {"date": payload["date"], "slot": payload["slot"]}
        elif action == "address":
            ship["address"] = {**payload, "landmark": payload["landmark"] or None}
        elif action == "payment-mode":
            ship["payment_mode"] = "PREPAID_PENDING"
        elif action == "rto":
            ship["status"] = "RTO_CONFIRMED"
        else:
            ship["opted_out"] = True
        ship["timeline"].append({"event": action, "detail": str(payload)})
        answer = copy.deepcopy(ship)
        if key:
            self.seen_keys[key] = answer
        if self.rng.random() < self.lost_rate:
            if self.rng.random() < 0.5:
                return self._error(500, "INTERNAL")
            raise TransportError("read timed out (write was applied)")
        return self._json(200, answer)

    def _problem(self, ship, action, payload):
        """The TMS's own validation. Returns (status, code), or None if the write is fine."""
        if ship["opted_out"] and action != "opt-out":
            return 409, "OPTED_OUT"
        if action == "reattempt" and self.today:
            day = dt.date.fromisoformat(payload["date"])
            if not 0 <= (day - self.today).days <= 3:
                return 422, "BAD_DATE"
            if day.weekday() == 6:
                return 422, "SUNDAY"
        if action == "reattempt" and payload["slot"] not in ("morning", "afternoon", "evening"):
            return 422, "BAD_SLOT"
        if action == "address" and not re.fullmatch(r"\d{6}", payload["pincode"]):
            return 422, "BAD_PINCODE"
        if action == "address" and payload["pincode"] in self.bad_pincodes:
            return 422, "NOT_SERVICEABLE"
        return None
