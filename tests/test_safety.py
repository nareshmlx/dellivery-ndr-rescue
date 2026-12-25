"""Tests for the legal rules: no personal data to the LLM or the logs, no money promises."""

import io
import json
import logging
import tempfile
import unittest
from pathlib import Path

from app import templates
from app.config import Config
from app.llm import LLM, read_answer
from app.config import Config
from app.masking import MaskingFilter, mask_for_llm, setup_logging
from app.storage import Store
from tests.helpers import KEY, World, make_ndr
import datetime as dt


class FakeOpener:
    """Stands in for urlopen: keeps every request body and gives a fixed answer."""

    def __init__(self, answer):
        self.answer, self.sent = answer, []

    def __call__(self, request, timeout):
        self.sent.append(request.data.decode())
        data = {"choices": [{"message": {"content": json.dumps(self.answer)}}], "usage": {"prompt_tokens": 200, "completion_tokens": 20}}
        return io.BytesIO(json.dumps(data).encode())


def world_with_llm(answer, reason="CUSTOMER_NOT_REACHABLE"):
    config = Config(llm_provider="openai", llm_api_key="k", llm_model="m", llm_price_in_per_m=1, llm_price_out_per_m=5)
    w = World([make_ndr(reason=reason)], config=config)
    opener = FakeOpener(answer)
    w.agent.llm = LLM(config, w.store, opener)
    w.start()
    return w, opener


class LLMTests(unittest.TestCase):
    def test_prompt_has_no_personal_data(self):
        w, llm = world_with_llm({"intent": "unknown"})
        w.say("Kavya Sharma here, ring 98000 00001 or +91-9800000001 whenever, kavya@example.com")
        self.assertEqual(len(llm.sent), 1)
        self.assertIn("<PHONE>", llm.sent[0])
        prompt = json.dumps(json.loads(llm.sent[0]), ensure_ascii=False)
        for secret in ["Kavya", "Sharma", "9800000001", "98000 00001", "108", "Civil Lines", "411001", "example.com"]:
            self.assertNotIn(secret.lower(), prompt.lower())

    def test_address_messages_never_reach_the_llm(self):
        for reason in ("ADDRESS_ISSUE", "CUSTOMER_NOT_REACHABLE"):
            w, llm = world_with_llm({"intent": "unknown"}, reason)
            for text in ["behind the old water tank gate two", "blue building, third floor", "Gandhi Nagar side", "it is 411001"]:
                w.say(text)
            self.assertEqual(llm.sent, [], reason)

    def test_llm_result_is_still_read_back(self):
        w, llm = world_with_llm({"intent": "reschedule", "day_offset": 1, "slot": "evening"})
        w.say("whenever the sun goes down on the coming day")
        self.assertEqual((w.writes(), w.conv()["state"]), ([], "draft_pending"))
        self.assertAlmostEqual(w.store.one("SELECT cost_inr AS c FROM llm_calls")["c"], (200 * 1 + 20 * 5) / 1e6 * 85)

    def test_rules_first(self):
        w, llm = world_with_llm({"intent": "unknown"})
        w.say("tomorrow evening", "yes")
        self.assertEqual(llm.sent, [])

    def test_strange_answers_become_unknown(self):
        monday = dt.date(2026, 12, 21)
        for answer in ["", "sorry", "[1]", '{"intent": "give_refund"}', "{broken", '{"intent": 5}']:
            self.assertEqual(read_answer(answer, monday).intent, "unknown", answer)
        self.assertIsNone(read_answer('{"intent":"reschedule","day_offset":"1","slot":"evening"}', monday).day)

    def test_llm_down_is_not_a_crash(self):
        def broken(request, timeout):
            raise OSError("down")
        config = Config(llm_provider="openai", llm_api_key="k")
        self.assertEqual(LLM(config, Store(), broken).understand("c", "x", "y", dt.date.today()).intent, "unknown")


class MaskingTests(unittest.TestCase):
    def test_names_and_numbers(self):
        ndr = make_ndr()
        masked = mask_for_llm("I am KAVYA of 108, civil lines. mera naam Ravi hai. ४११००१, 09800000001", ndr)
        for secret in ["KAVYA", "civil", "Ravi", "411001", "9800000001"]:
            self.assertNotIn(secret, masked)

    def test_log_lines(self):
        out = io.StringIO()
        handler = logging.StreamHandler(out)
        handler.addFilter(MaskingFilter())
        logger = logging.Logger("t")
        logger.addHandler(handler)
        logger.warning("GET /v1/pincodes/%s for %s with key %s, awb DLV3372100000", "411021", "+91 98765 43210", "tms_abcdefgh12345678")
        line = out.getvalue()
        for secret in ["411021", "43210", "abcdefgh"]:
            self.assertNotIn(secret, line)
        self.assertIn("DLV3372100000", line)
        self.assertIn("****5678", line)


class NoPromiseTests(unittest.TestCase):
    def test_no_template_mentions_money(self):
        for key, by_language in templates.TEXT.items():
            self.assertEqual(set(by_language), set(templates.LANGUAGES), key)
            for text in by_language.values():
                self.assertFalse(templates.promises_money(text), text)

    def test_the_guard_replaces_a_bad_message(self):
        w = World()
        w.start()
        w.agent._send(w.conv(), "Here is a 10% discount for you")
        self.assertNotIn("discount", w.texts()[-1])
        self.assertIn("message_blocked", w.kinds())


class LogFileTests(unittest.TestCase):
    def setUp(self):
        root, self.folder = logging.getLogger(), tempfile.TemporaryDirectory()
        self.before = root.handlers[:], root.level
        setup_logging(Config(db_path=f"{self.folder.name}/app.db"))
        root.handlers[0].setStream(io.StringIO())  # keep the test output quiet

    def tearDown(self):
        root = logging.getLogger()
        for handler in root.handlers:
            handler.close()
        root.handlers, root.level = self.before
        self.folder.cleanup()

    def test_a_whole_chat_can_be_followed_without_personal_details(self):
        w = World([make_ndr(reason="ADDRESS_ISSUE")])
        w.start()
        w.say("The address is wrong. It is Flat 302, Shanti Apartments, near SBI ATM, pincode 411021", "yes", "STOP")
        text = Path(self.folder.name, "app.log").read_text()
        for step in ["event=ndr_received", "understood intent=address", "event=read_back action=address", "state=draft_pending", "event=write_confirmed",
                     "state=resolved", "event=opted_out", "POST /v1/shipments/AWB00001/address", "awb=AWB00001", f"conv={w.conv_id}"]:
            self.assertIn(step, text)
        for secret in ["Kavya", "Civil Lines", "Shanti", "SBI ATM", "411021", "411001", w.ndrs[0]["customer"]["phone"], KEY]:
            self.assertNotIn(secret, text)

    def test_a_chat_id_that_starts_with_digits_is_not_masked(self):
        logging.getLogger("x").info("conv=%s pin 411021", "12345" + "a" * 27)
        self.assertIn("conv=12345" + "a" * 27 + " pin <PIN>", Path(self.folder.name, "app.log").read_text())


if __name__ == "__main__":
    unittest.main()
