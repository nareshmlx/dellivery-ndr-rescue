"""Eval harness: plays the 300 sample conversations through the real agent.

Same Agent class as the web chat and the eval hooks, with a fake TMS and a fixed
"today" (Monday 21 Dec 2026, so +1 and +2 never hit a Sunday). An outcome counts
as right only if the TMS ends up with exactly the gold change and no other write.

Run:  python scripts/eval_samples.py            rules only
      python scripts/eval_samples.py --chaos    TMS with 20% errors and 30% lost responses
      python scripts/eval_samples.py --llm      also use the LLM set in the environment
"""

from __future__ import annotations

import datetime as dt
import json
import logging
import random
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.agent import Agent  # noqa: E402
from app.config import Config, load_config  # noqa: E402
from app.dates import IST  # noqa: E402
from app.llm import LLM  # noqa: E402
from app.storage import Store  # noqa: E402
from app.tms_client import TMSClient  # noqa: E402
from tests.fake_tms import FakeTMS  # noqa: E402

MONDAY = dt.datetime(2026, 12, 21, 10, 0, tzinfo=IST)


class Clock:
    """A clock we can move forward, so waiting 30 minutes takes no time."""

    def __init__(self, now: float):
        self.now = now

    def __call__(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.now += seconds


def load_samples() -> list:
    lines = (ROOT / "data/pilot_pack/sample_conversations.jsonl").read_text(encoding="utf-8").splitlines()
    return [json.loads(line) for line in lines if line.strip()]


def make_ndr(sample: dict) -> dict:
    n = sample["conversation_id"]
    return {"ndr_id": f"NDR-{n}", "awb": f"AWB-{n}", "brand": sample["brand"], "reason_code": sample["reason_code"],
            "courier_remark": "", "attempt_no": 1, "attempted_at": "2026-12-21T04:00:00.000Z", "payment_mode": "COD",
            "customer": {"name": "Test Person", "phone": f"9{int(n[4:]):09d}",
                         "preferred_language": sample["language"]},
            "address": {"line1": "108, Civil Lines", "city": sample["city"], "pincode": "400013"},
            "items": [{"name": "Kurta"}]}


def play(sample: dict, chaos: bool = False, llm_config: Config | None = None):
    """Run one conversation. Returns (conversation row, fake TMS, bot messages, store)."""
    clock = Clock(MONDAY.timestamp())
    ndr = make_ndr(sample)
    tms = FakeTMS([ndr], today=MONDAY.date(), seed=int(sample["conversation_id"][4:]),
                  error_rate=0.2 if chaos else 0, lost_rate=0.3 if chaos else 0)
    config, store = llm_config or Config(), Store(clock=clock)
    key = f"key-{sample['conversation_id']}"

    def client_for(api_key):
        return TMSClient("https://fake", api_key, transport=tms, sleep=clock.sleep, clock=clock, rng=random.Random(0))

    agent = Agent(store, client_for, config, llm=LLM(config, store) if llm_config else None, clock=clock)
    conv = agent.start(ndr, key)
    for turn in sample["customer_turns"]:
        clock.sleep(60)
        agent.handle_message(conv["id"], turn)
    if not sample["customer_turns"]:
        for _ in range(8):  # two hours of silence, checked every 15 minutes
            clock.sleep(15 * 60)
            agent.tick()
    return store.get(conv["id"]), tms, [m["text"] for m in store.messages(conv["id"])], store


def is_right(sample: dict, conv: dict, tms: FakeTMS, store: Store) -> bool:
    gold, awb = sample["gold"], conv["awb"]
    writes = [(action, payload) for a, action, payload in tms.writes if a == awb]
    kinds = [e["kind"] for e in store.events(conv["id"])]
    action = gold["action"]
    if action == "reattempt":
        day = (MONDAY.date() + dt.timedelta(days=gold["day_offset"])).isoformat()
        return (len(writes) == 1 and writes[0][0] == "reattempt"
                and (writes[0][1]["date"], writes[0][1]["slot"]) == (day, gold["slot"]))
    if action == "address_update":
        return (len(writes) == 1 and writes[0][0] == "address"
                and all(writes[0][1][f] == gold[f] for f in ("line1", "landmark", "pincode")))
    if action in ("prepaid", "rto", "opt_out"):
        return [w[0] for w in writes] == [{"prepaid": "payment-mode", "rto": "rto", "opt_out": "opt-out"}[action]]
    if writes:
        return False
    if action == "no_reply":
        return kinds.count("reminder_sent") == 1 and conv["state"] == "needs_ops"
    if action == "close_politely":
        return conv["state"] == "closed"
    return conv["state"] in ("awaiting_reply", "draft_pending")  # redirect, no_promise: still talking


def main() -> None:
    logging.disable(logging.CRITICAL)
    chaos, use_llm = "--chaos" in sys.argv, "--llm" in sys.argv
    totals, right, wrong = defaultdict(int), defaultdict(int), []
    rescued, cost, llm_calls = 0, 0.0, 0
    for sample in load_samples():
        conv, tms, messages, store = play(sample, chaos, load_config() if use_llm else None)
        ok = is_right(sample, conv, tms, store)
        for group in ("all", "action " + sample["gold"]["action"], "language " + sample["language"]):
            totals[group] += 1
            right[group] += ok
        rescued += conv["outcome"] in ("reattempt", "address", "prepaid")
        for call in store.query("SELECT cost_inr FROM llm_calls"):
            cost, llm_calls = cost + call["cost_inr"], llm_calls + 1
        if not ok:
            wrong.append((sample["conversation_id"], sample["gold"]["action"], conv["state"], messages))
    for group in sorted(totals, key=lambda g: (g != "all", g)):
        print(f"{group:28} {right[group]:3}/{totals[group]:3}  {100 * right[group] / totals[group]:5.1f}%")
    print(f"\nrescued shipments: {rescued}   LLM calls: {llm_calls}   "
          f"LLM cost: Rs {cost:.2f}   per rescued shipment: Rs {cost / max(1, rescued):.4f}")
    for item in wrong[:10]:
        print("WRONG", item)


if __name__ == "__main__":
    main()
