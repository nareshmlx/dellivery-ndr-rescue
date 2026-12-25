"""Tests for the TMS client: retries, rate limit, pagination, idempotent writes.

Run with:  python -m unittest discover -s tests -v   (from the project folder)

A fake clock replaces real sleeping, so the tests finish in about a second
even though they "wait" through many minutes of backoff and rate limiting.
"""

import random
import unittest

from app import tms_client
from app.tms_client import TMSClient, TMSError, TokenBucket
from tests.fake_tms import FakeTMS


class FakeClock:
    def __init__(self):
        self.now = 0.0

    def __call__(self):
        return self.now

    def sleep(self, seconds):
        self.now += max(0.0, seconds)


def make_ndrs(n):
    return [{"ndr_id": f"NDR{i:05d}", "awb": f"AWB{i:05d}", "reason_code": "CUSTOMER_NOT_REACHABLE",
             "customer": {"name": "Test", "phone": "9000000000"},
             "address": {"line1": "1, Main Road", "city": "Pune", "pincode": "411021"}}
            for i in range(n)]


def client(fake, clock, key="test-key", **kw):
    tms_client._buckets.clear()  # each test gets a fresh rate limiter
    return TMSClient("https://tms.example", key, transport=fake, sleep=clock.sleep,
                     clock=clock, rng=random.Random(0), **kw)


class PaginationTests(unittest.TestCase):
    def test_reads_every_page(self):
        clock = FakeClock()
        fake = FakeTMS(make_ndrs(120))
        pages = list(client(fake, clock).iter_ndrs())
        self.assertEqual([p for p, _ in pages], [1, 2, 3])
        self.assertEqual(sum(len(items) for _, items in pages), 120)

    def test_find_by_awb(self):
        clock = FakeClock()
        fake = FakeTMS(make_ndrs(10))
        ndr = client(fake, clock).get_ndr_by_awb("AWB00007")
        self.assertEqual(ndr["ndr_id"], "NDR00007")


class RetryTests(unittest.TestCase):
    def test_reads_survive_random_500s(self):
        clock = FakeClock()
        fake = FakeTMS(make_ndrs(200), error_rate=0.3, seed=3)
        total = sum(len(items) for _, items in client(fake, clock).iter_ndrs())
        self.assertEqual(total, 200)

    def test_400_is_not_retried(self):
        clock = FakeClock()
        fake = FakeTMS(make_ndrs(1))
        with self.assertRaises(TMSError) as ctx:
            client(fake, clock).reattempt("NO_SUCH_AWB", "2026-12-28", "evening", "k1")
        self.assertEqual(ctx.exception.status, 404)
        self.assertEqual(fake.calls, 1)

    def test_rate_limit_respected(self):
        """100 requests at 25/min must take about 4 minutes, and the TMS never says 429."""
        clock = FakeClock()
        fake = FakeTMS(make_ndrs(1), rate_limit=30, clock=clock)
        c = client(fake, clock)
        for _ in range(100):
            c.get_shipment("AWB00000")
        self.assertGreaterEqual(clock.now, 3.5 * 60)
        self.assertEqual(fake.calls, 100)  # no 429s, so no extra calls

    def test_429_waits_and_retries(self):
        clock = FakeClock()
        fake = FakeTMS(make_ndrs(1), rate_limit=5, clock=clock)
        c = client(fake, clock, rate_per_min=1000)  # our limiter too loose on purpose
        for _ in range(8):
            c.get_shipment("AWB00000")  # must not raise


class IdempotencyTests(unittest.TestCase):
    """The core promise: a shipment is never rescheduled twice."""

    def check_writes(self, fake, clock, n):
        """Send n writes. Never two on one shipment, "done" is always true, giving up is rare."""
        c = client(fake, clock)
        gave_up = 0
        for i in range(n):
            awb = f"AWB{i:05d}"
            try:
                c.reattempt(awb, "2026-12-28", "evening", idem_key=f"tenant:NDR{i:05d}:reattempt")
                self.assertEqual(fake.count(awb, "reattempt"), 1)
            except TMSError:  # five failures in a row: reported as failed, never as done
                gave_up += 1
                self.assertLessEqual(fake.count(awb, "reattempt"), 1)
        self.assertLessEqual(gave_up, n * 0.02)

    def test_lost_responses_with_tms_dedupe(self):
        self.check_writes(FakeTMS(make_ndrs(200), error_rate=0.2, lost_rate=0.3, seed=7),
                          FakeClock(), 200)

    def test_lost_responses_without_tms_dedupe(self):
        """Even if the TMS ignored Idempotency-Key, read-before-retry stops a double booking."""
        self.check_writes(FakeTMS(make_ndrs(200), error_rate=0.2, lost_rate=0.3, dedupe=False,
                                  seed=11), FakeClock(), 200)

    def test_stress_never_double_books(self):
        """20 random runs, harsh failure rates: never two writes, never a false 'done'."""
        for seed in range(20):
            for dedupe in (True, False):
                clock = FakeClock()
                fake = FakeTMS(make_ndrs(50), error_rate=0.25, lost_rate=0.35,
                               dedupe=dedupe, seed=seed)
                c = client(fake, clock)
                for i in range(50):
                    awb = f"AWB{i:05d}"
                    try:
                        c.reattempt(awb, "2026-12-28", "evening", idem_key=f"k{i}")
                        reported_ok = True
                    except Exception:
                        reported_ok = False
                    applied = fake.count(awb, "reattempt")
                    self.assertLessEqual(applied, 1)           # never double-booked
                    if reported_ok:
                        self.assertEqual(applied, 1)           # "done" really means done

    def test_same_key_sent_on_every_retry(self):
        clock = FakeClock()
        sent_keys = []
        fake = FakeTMS(make_ndrs(1), lost_rate=1.0)  # every write "loses" its response

        def spy(method, url, headers, body, timeout):
            if method == "POST":
                sent_keys.append(headers.get("Idempotency-Key"))
            return fake(method, url, headers, body, timeout)

        c = client(spy, clock)
        result = c.reattempt("AWB00000", "2026-12-28", "evening", idem_key="K-1")
        self.assertEqual(result["status"], "confirmed_by_readback")
        self.assertEqual(set(sent_keys), {"K-1"})
        self.assertEqual(fake.count("AWB00000", "reattempt"), 1)

    def test_events_are_reported_for_the_timeline(self):
        clock = FakeClock()
        fake = FakeTMS(make_ndrs(1), lost_rate=1.0)
        events = []
        client(fake, clock).mark_rto("AWB00000", "customer did not order", "K-2",
                                     on_event=lambda kind, d: events.append(kind))
        self.assertEqual(events, ["write_confirmed_by_readback"])
        self.assertEqual(fake.count("AWB00000", "rto"), 1)


    def test_opted_out_409_is_a_rejection_not_a_success(self):
        """The real TMS uses 409 for OPTED_OUT. Treating it as "already done" would be a lie."""
        clock = FakeClock()
        fake = FakeTMS(make_ndrs(1))
        c = client(fake, clock)
        c.opt_out("AWB00000", "K-stop")
        with self.assertRaises(TMSError) as ctx:
            c.reattempt("AWB00000", "2026-12-28", "evening", "K-3")
        self.assertEqual((ctx.exception.status, ctx.exception.code), (409, "OPTED_OUT"))

    def test_replayed_old_answer_is_not_reported_as_done(self):
        """Same key, different slot: the TMS answers 200 but keeps the first slot."""
        clock = FakeClock()
        c = client(FakeTMS(make_ndrs(1)), clock)
        c.reattempt("AWB00000", "2026-12-28", "morning", "K-4")
        with self.assertRaises(TMSError):
            c.reattempt("AWB00000", "2026-12-29", "evening", "K-4")

    def test_every_write_type_survives_a_lost_response(self):
        writes = {
            "address": lambda c: c.update_address("AWB00000", "Flat 1", "Temple", "Pune", "411021", "k"),
            "payment-mode": lambda c: c.switch_to_prepaid("AWB00000", "k"),
            "rto": lambda c: c.mark_rto("AWB00000", "not ordered", "k"),
            "opt-out": lambda c: c.opt_out("AWB00000", "k"),
        }
        for action, send in writes.items():
            fake = FakeTMS(make_ndrs(1), lost_rate=1.0, dedupe=False)
            self.assertEqual(send(client(fake, FakeClock()))["status"], "confirmed_by_readback")
            self.assertEqual(fake.count("AWB00000", action), 1)


class PincodeTests(unittest.TestCase):
    def test_serviceable_and_not(self):
        clock = FakeClock()
        fake = FakeTMS(make_ndrs(1), bad_pincodes={"999999"})
        c = client(fake, clock)
        self.assertTrue(c.pincode_serviceable("411021"))
        self.assertFalse(c.pincode_serviceable("999999"))
        self.assertFalse(c.pincode_serviceable("41102"))


class TokenBucketTests(unittest.TestCase):
    def test_burst_then_steady(self):
        clock = FakeClock()
        bucket = TokenBucket(30, clock=clock, sleep=clock.sleep)
        for _ in range(35):
            bucket.acquire()
        # 5 tokens of burst, then 30 more at 2s each = about 60s
        self.assertAlmostEqual(clock.now, 60, delta=2.5)


if __name__ == "__main__":
    unittest.main()
