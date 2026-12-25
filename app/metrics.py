"""The numbers on the ops console, worked out from the database each time.

Definitions, so nobody has to guess:
- contacted: conversations where at least one message was sent
- rescued: the TMS confirmed a new slot, a fixed address or a switch to prepaid
- resolved: rescued, plus confirmed returns
- time to resolve: first message to confirmed write (median)
- cost per rescue: all LLM spend divided by rescued shipments
"""

from __future__ import annotations

from statistics import median

RESCUED = ("reattempt", "address", "prepaid")


def _median_minutes(seconds: list) -> float | None:
    return round(median(seconds) / 60, 1) if seconds else None


def compute(store) -> dict:
    rows = store.query("SELECT id, state, outcome, attempted_at, first_contact_at, last_customer_at, resolved_at "
                       "FROM conversations")
    contacted = [r for r in rows if r["first_contact_at"]]
    resolved = [r for r in rows if r["resolved_at"]]
    rescued = [r for r in resolved if r["outcome"] in RESCUED]
    waits = [r["first_contact_at"] - r["attempted_at"] for r in contacted]
    cost = store.one("SELECT COALESCE(SUM(cost_inr), 0) AS rs, COUNT(*) AS calls FROM llm_calls")

    def share(part, whole):
        return round(100 * part / whole, 1) if whole else None

    return {
        "conversations": len(rows),
        "contacted": len(contacted),
        "replied": sum(1 for r in contacted if r["last_customer_at"]),
        "resolved": len(resolved),
        "rescued": len(rescued),
        "rescued_pct": share(len(rescued), len(contacted)),
        "returns": len(resolved) - len(rescued),
        "needs_ops": sum(1 for r in rows if r["state"] == "needs_ops"),
        "median_resolve_min": _median_minutes([r["resolved_at"] - r["first_contact_at"] for r in resolved if r["first_contact_at"]]),
        "median_first_contact_min": _median_minutes(waits),
        "contacted_in_30_min_pct": share(sum(1 for w in waits if w <= 30 * 60), len(waits)),
        "opt_outs": store.one("SELECT COUNT(*) AS n FROM opt_outs")["n"],
        "takeovers": store.one("SELECT COUNT(DISTINCT conversation_id) AS n FROM timeline_events "
                               "WHERE kind = 'desk_took_over'")["n"],
        "failed_writes": store.one("SELECT COUNT(*) AS n FROM writes WHERE status = 'failed'")["n"],
        "llm_calls": cost["calls"],
        "llm_cost_inr": round(cost["rs"], 4),
        "cost_per_rescue_inr": round(cost["rs"] / len(rescued), 4) if rescued else None,
    }
