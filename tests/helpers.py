"""Shared test setup: an agent wired to the fake TMS, with a clock we control."""

import datetime as dt
import random

from app import tms_client
from app.agent import Agent
from app.config import Config
from app.dates import IST
from app.storage import Store
from app.tms_client import TMSClient
from tests.fake_tms import FakeTMS

KEY = "tms_test_key"


class Clock:
    def __init__(self, day=21, hour=10):  # 21 Dec 2026 is a Monday
        self.now = dt.datetime(2026, 12, day, hour, tzinfo=IST).timestamp()

    def __call__(self):
        return self.now

    def sleep(self, seconds):
        self.now += max(0, seconds)


def make_ndr(n=1, reason="CUSTOMER_NOT_REACHABLE", language="en", remark="", brand="Wakefit", attempted_at="2026-12-21T04:00:00.000Z"):
    return {"ndr_id": f"NDR{n:05d}", "awb": f"AWB{n:05d}", "brand": brand, "reason_code": reason, "courier_remark": remark,
            "attempt_no": 1, "attempted_at": attempted_at, "payment_mode": "COD", "cod_amount": 399,
            "customer": {"name": "Kavya Sharma", "phone": f"98{n:08d}", "preferred_language": language},
            "address": {"line1": "108, Civil Lines", "city": "Pune", "pincode": "411001"}, "items": [{"name": "Kurta", "qty": 1}]}


class World:
    """One agent, one fake TMS, one in-memory database."""

    def __init__(self, ndrs=None, day=21, hour=10, llm=None, store=None, config=None, **tms):
        tms_client._buckets.clear()
        self.clock = Clock(day, hour)
        self.ndrs = ndrs or [make_ndr()]
        self.tms = FakeTMS(self.ndrs, today=dt.date(2026, 12, day), **tms)
        self.store = store or Store(clock=self.clock)
        self.config = config or Config(tms_api_key=KEY)
        self.agent = Agent(self.store, self.client_for, self.config, llm=llm, clock=self.clock)

    def client_for(self, key):
        return TMSClient("https://fake", key, transport=self.tms, sleep=self.clock.sleep, clock=self.clock, rng=random.Random(0))

    def start(self, n=0):
        self.conv_id = self.agent.start(self.ndrs[n], KEY)["id"]
        return self.texts()[0] if self.texts() else None

    def say(self, *messages):
        """Send customer messages one by one; return the bot's replies to the last one."""
        for text in messages:
            replies = self.agent.handle_message(self.conv_id, text)
        return replies

    def conv(self):
        return self.store.get(self.conv_id)

    def texts(self):
        return [m["text"] for m in self.store.messages(self.conv_id) if m["direction"] == "out"]

    def kinds(self):
        return [e["kind"] for e in self.store.events(self.conv_id)]

    def writes(self):
        return [(action, payload) for _, action, payload in self.tms.writes]
