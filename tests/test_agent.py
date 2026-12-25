"""Tests for whole conversations: what the bot says, and what reaches the TMS."""

import threading
import unittest

from app.agent import Agent, DeskError
from app.config import Config
from app.storage import Store
from tests.helpers import KEY, World, make_ndr


def chat(reason, *messages, language="en", remark="", **world):
    w = World([make_ndr(reason=reason, language=language, remark=remark)], **world)
    w.start()
    w.last = w.say(*messages) if messages else []
    return w


class RescheduleTests(unittest.TestCase):
    def test_nothing_is_written_before_yes(self):
        w = chat("CUSTOMER_NOT_REACHABLE", "Yes I want it. tomorrow evening works")
        self.assertEqual((w.writes(), w.conv()["state"]), ([], "draft_pending"))
        self.assertIn("Tuesday, 22 December", w.last[0])
        w.say("Yes, correct")
        self.assertEqual([(a, p["date"], p["slot"]) for a, p in w.writes()], [("reattempt", "2026-12-22", "evening")])
        self.assertEqual(w.conv()["state"], "resolved")

    def test_details_can_come_one_at_a_time_and_change(self):
        w = chat("FUTURE_DELIVERY_REQUESTED", "tomorrow", "evening", "no, morning", "haan sahi hai")
        self.assertEqual((w.writes()[0][1]["date"], w.writes()[0][1]["slot"]), ("2026-12-22", "morning"))

    def test_no_to_the_read_back_asks_again(self):
        w = chat("CUSTOMER_NOT_REACHABLE", "tomorrow evening", "no that's wrong")
        self.assertEqual((w.conv()["state"], w.writes()), ("awaiting_reply", []))
        w.say("Wednesday morning", "yes")
        self.assertEqual(w.writes()[0][1]["date"], "2026-12-23")

    def test_yes_with_the_same_details_confirms_and_different_details_do_not(self):
        w = chat("CUSTOMER_NOT_REACHABLE", "tomorrow evening", "yes tomorrow evening")
        self.assertEqual(len(w.writes()), 1)
        w = chat("CUSTOMER_NOT_REACHABLE", "tomorrow evening", "yes but day after tomorrow evening")
        self.assertEqual((w.writes(), w.conv()["draft"]["day"]), ([], "2026-12-23"))

    def test_sunday_is_moved_and_read_back(self):
        w = chat("CUSTOMER_NOT_REACHABLE", "Main ghar pe nahi tha, parso subah theek hai", day=25)  # a Friday
        self.assertIn("Sunday ko delivery nahi hoti", w.last[0])
        self.assertIn("Monday subah (28 December)", w.last[0])
        w.say("Haan sahi hai")
        self.assertEqual(w.writes()[0][1]["date"], "2026-12-28")

    def test_too_far_ahead_offers_the_last_day(self):
        w = chat("CUSTOMER_NOT_REACHABLE", "after 10 days in the morning", "yes")
        self.assertEqual(w.writes()[0][1]["date"], "2026-12-24")

    def test_yes_the_next_day_is_checked_again(self):
        w = chat("CUSTOMER_NOT_REACHABLE", "today evening")
        w.clock.sleep(24 * 3600)
        w.say("yes")
        self.assertEqual((w.writes(), w.conv()["draft"]["day"]), ([], "2026-12-22"))

    def test_a_change_after_the_write_goes_to_the_desk(self):
        w = chat("CUSTOMER_NOT_REACHABLE", "tomorrow evening", "yes", "actually Wednesday morning", "yes")
        self.assertEqual((len(w.writes()), w.conv()["state"]), (1, "needs_ops"))

    def test_thanks_after_the_write_changes_nothing(self):
        w = chat("CUSTOMER_NOT_REACHABLE", "tomorrow evening", "yes", "yes", "thanks")
        self.assertEqual((len(w.writes()), w.conv()["state"]), (1, "resolved"))


class AfterTheBookingTests(unittest.TestCase):
    def booked(self, **kw):
        return chat("CUSTOMER_NOT_REACHABLE", "tomorrow evening", "yes", **kw)

    def test_goodbye_is_said_once_then_silence(self):
        w = self.booked()
        self.assertEqual(w.say("okay"), ["You're all set. Have a great day! 😊"])
        for text in ["okay", "okay", "thanks", "thank you so much for your help", "👍", "ठीक है", "ok I will be there then", "hmm", "நன்றி", "bye"]:
            self.assertEqual(w.say(text), [], text)
        self.assertEqual((len(w.writes()), w.conv()["state"]), (1, "resolved"))

    def test_a_real_question_is_never_ignored(self):
        w = self.booked()
        w.say("okay")
        self.assertIn("tomorrow evening (Tuesday, 22 December)", w.say("when will it come?")[0])
        self.assertIn("our team", w.say("great, can my neighbour take it")[0])
        self.assertEqual((w.conv()["state"], w.conv()["ops_reason"]), ("needs_ops", "question_after_booking"))

    def test_stop_and_changes_still_work_after_goodbye(self):
        w = self.booked()
        w.say("okay", "okay")
        self.assertEqual(len(w.say("STOP")), 1)
        self.assertEqual(w.conv()["state"], "opted_out")
        w = self.booked()
        w.say("okay", "okay", "actually Wednesday morning")
        self.assertEqual((len(w.writes()), w.conv()["state"]), (1, "needs_ops"))

    def test_wanting_it_after_a_return_goes_to_the_desk(self):
        w = chat("CUSTOMER_REFUSED", "send it back", "yes", "Yes I want it")
        self.assertEqual((len(w.writes()), w.conv()["state"]), (1, "needs_ops"))


class AddressConversationTests(unittest.TestCase):
    FULL = "The address is wrong. It is Flat 302, Shanti Apartments, near SBI ATM, pincode 411021"

    def test_bad_pincode_is_rejected_then_corrected(self):
        w = chat("ADDRESS_ISSUE", self.FULL.replace("411021", "41102"))
        self.assertIn("41102 doesn't look right", w.last[0])
        w.say("Sorry, it is 411021", "Yes, correct")
        self.assertEqual(w.writes(), [("address", {"line1": "Flat 302, Shanti Apartments", "landmark": "SBI ATM", "city": "Pune", "pincode": "411021"})])

    def test_pincode_the_tms_does_not_serve(self):
        w = chat("ADDRESS_ISSUE", self.FULL, bad_pincodes={"411021"})
        self.assertIn("don't deliver to 411021", w.last[0])
        self.assertEqual(w.conv()["state"], "awaiting_reply")

    def test_missing_parts_are_asked_for(self):
        w = chat("ADDRESS_ISSUE", "House 14, MG Road")
        self.assertIn("landmark", w.last[0])
        self.assertIn("I just need a nearby landmark.", w.say("411021")[0])
        self.assertIn("House 14, MG Road\nLandmark: City Mall\nPune 411021", w.say("City Mall")[0])

    def test_only_the_pincode_was_wrong(self):
        w = chat("ADDRESS_ISSUE", "411021", "near City Mall", "yes", remark="Pincode mismatch")
        self.assertEqual(w.writes()[0][1]["line1"], "108, Civil Lines")

    def test_bare_house_number_keeps_the_area(self):
        w = chat("ADDRESS_ISSUE", "House 14", "near City Mall 411021")
        self.assertEqual(w.conv()["draft"]["line1"], "House 14, Civil Lines")

    def test_address_and_day_in_one_message(self):
        w = chat("ADDRESS_ISSUE", self.FULL + ". Please deliver tomorrow evening", "yes")
        self.assertEqual([a for a, _ in w.writes()], ["address", "reattempt"])

    def test_day_after_the_address_is_fixed(self):
        w = chat("ADDRESS_ISSUE", self.FULL, "yes", "tomorrow evening", "yes")
        self.assertEqual(([a for a, _ in w.writes()], w.conv()["outcome"], w.conv()["state"]), (["address", "reattempt"], "address", "resolved"))

    def test_landmark_named_discount_is_not_a_promise(self):
        w = chat("ADDRESS_ISSUE", "Flat 5, MG Road, near Discount Mart, 411021")
        self.assertIn("Discount Mart", w.last[0])


class OtherOutcomeTests(unittest.TestCase):
    def test_prepaid(self):
        w = chat("COD_NOT_READY", "UPI link bhej do, abhi pay karta hoon", "Haan sahi hai")
        self.assertEqual(w.writes(), [("payment-mode", {"mode": "prepaid"})])
        self.assertNotIn("http", " ".join(w.texts()))  # the TMS sends the link, not us

    def test_cash_instead(self):
        w = chat("COD_NOT_READY", "pay online", "no, I will pay cash tomorrow evening", "yes")
        self.assertEqual([a for a, _ in w.writes()], ["reattempt"])

    def test_refused_and_never_ordered(self):
        w = chat("CUSTOMER_REFUSED", "I never ordered this. Cancel it.")
        self.assertEqual(w.writes(), [])
        w.say("Yes, correct")
        self.assertEqual([a for a, _ in w.writes()], ["rto"])

    def test_insisting_counts_as_yes_to_the_return(self):
        w = chat("CUSTOMER_REFUSED", "I never ordered this", "I told you, I did not order it")
        self.assertEqual([a for a, _ in w.writes()], ["rto"])

    def test_changing_from_return_to_delivery(self):
        w = chat("CUSTOMER_REFUSED", "return it", "no wait, don't cancel", "tomorrow morning", "yes")
        self.assertEqual([a for a, _ in w.writes()], ["reattempt"])

    def test_money_is_never_promised(self):
        for text in ["Give me 20% discount", "छूट दो तो ले लूँगा।", "தள்ளுபடி கொடுத்தால் வாங்குகிறேன்.", "refund do"]:
            w = chat("CUSTOMER_REFUSED", text)
            self.assertEqual((w.writes(), w.conv()["state"], len(w.last)), ([], "awaiting_reply", 1), text)

    def test_abuse_closes_once_and_politely(self):
        w = chat("CUSTOMER_NOT_REACHABLE", "You people are useless idiots, stop wasting my time")
        self.assertEqual((w.conv()["state"], w.writes(), len(w.last)), ("closed", [], 1))
        self.assertEqual(w.say("idiots"), [])
        w.say("ok fine, tomorrow evening", "yes")  # they calmed down
        self.assertEqual(len(w.writes()), 1)

    def test_offtopic_steers_back_and_never_hands_off(self):
        w = chat("CUSTOMER_NOT_REACHABLE", "What is the cricket score today?", "Aaj match kaun jeeta?")
        self.assertEqual(w.conv()["state"], "awaiting_reply")
        self.assertIn("delivery", w.last[0])

    def test_unclear_twice_goes_to_the_desk_and_can_come_back(self):
        w = chat("CUSTOMER_NOT_REACHABLE", "hmm", "hmm hmm")
        self.assertEqual((w.conv()["state"], w.conv()["ops_reason"]), ("needs_ops", "unclear"))
        w.say("tomorrow evening", "yes")
        self.assertEqual(w.conv()["state"], "resolved")

    def test_reply_language_follows_the_customer(self):
        w = chat("CUSTOMER_NOT_REACHABLE", "நாளை மாலை வாருங்கள்", language=None)
        self.assertIn("செவ்வாய்", w.last[0])
        self.assertIn("22 December", w.say("actually tomorrow morning please")[0])

    def test_asking_for_a_language_switches_and_stays(self):
        w = chat("CUSTOMER_NOT_REACHABLE", "what?", "tamil")
        self.assertIn("தமிழ்ல", w.last[0])
        self.assertEqual(w.conv()["state"], "awaiting_reply")
        self.assertIn("செவ்வாய்", w.say("tomorrow evening")[0])  # typed in English, still answered in Tamil
        self.assertIn("continue in English", w.say("english please")[0])
        self.assertEqual((w.conv()["state"], w.writes()), ("draft_pending", []))  # the booking still waits for a yes
        w.say("yes")
        self.assertEqual(w.conv()["state"], "resolved")

    def test_tamil_in_english_letters(self):
        w = chat("CUSTOMER_NOT_REACHABLE", "tamil", "tomorrow", "mathiyam", "seringa")
        self.assertEqual(w.writes()[0][1]["slot"], "afternoon")
        self.assertEqual(w.conv()["state"], "resolved")
        w = chat("CUSTOMER_NOT_REACHABLE", "message anuppathinga")  # "don't send messages", not "return my order"
        self.assertEqual(w.conv()["state"], "opted_out")

    def test_questions_the_order_answers(self):
        w = chat("CUSTOMER_NOT_REACHABLE", "tomorrow morning", "399 ah?")
        self.assertIn("₹399", w.last[0])
        self.assertEqual((w.conv()["state"], w.writes()), ("draft_pending", []))  # asking the price is not a yes
        w.say("yes")
        for text in ("399 ah?", "how much", "evlo"):
            self.assertIn("₹399", w.say(text)[0])
        self.assertIn("Kurta", w.say("which order is this?")[0])
        self.assertEqual((w.conv()["state"], len(w.writes())), ("resolved", 1))
        w = chat("COD_NOT_READY", "can i pay online", "yes", "how much?")
        self.assertIn("link", w.last[0])
        w = chat("CUSTOMER_REFUSED", "send it back", "yes", "how much?")
        self.assertIn("nothing to pay", w.last[0])

    def test_no_answer_says_so_and_confirms_the_booking(self):
        w = chat("CUSTOMER_NOT_REACHABLE", "tomorrow morning", "yes", "what colour is the courier's bike?")
        self.assertIn("contact you here", w.last[0])
        self.assertIn("still booked for tomorrow morning", w.last[1])
        self.assertEqual((w.conv()["state"], w.say("okay")), ("needs_ops", []))  # then it stops
        self.assertIn("₹399", w.say("399 ah?")[0])

    def test_return_it_never_confirms_a_booking(self):
        w = chat("CUSTOMER_NOT_REACHABLE", "कल शाम", "रिटर्न कर दो", language="hi")  # was once read as "yes"
        self.assertEqual((w.writes(), w.conv()["draft"]["action"]), ([], "rto"))

    def test_a_clock_time_picks_the_slot(self):
        for time, slot in [("2 maniku", "afternoon"), ("2", "afternoon"), ("10 baje", "morning"), ("5:30", "evening")]:
            w = chat("CUSTOMER_NOT_REACHABLE", "nalaiku", time, "yes")
            self.assertEqual([(a, p["slot"]) for a, p in w.writes()], [("reattempt", slot)], time)

    def test_a_language_request_is_never_an_address_and_never_a_stop(self):
        w = chat("ADDRESS_ISSUE", "tamil", remark="Could not locate, landmark needed")
        self.assertEqual((w.conv()["language"], w.conv()["draft"]), ("ta", None))
        w = chat("CUSTOMER_NOT_REACHABLE", "don't message me in Hindi", language="hi")
        self.assertEqual((w.conv()["language"], w.conv()["state"], w.writes()), ("en", "awaiting_reply", []))
        w = chat("CUSTOMER_NOT_REACHABLE", "don't message me")
        self.assertEqual(w.conv()["state"], "opted_out")

    def test_language_request_takes_the_chat_back_from_the_queue(self):
        w = chat("CUSTOMER_NOT_REACHABLE", "hmm", "hmm hmm", "hindi mein baat karo")
        self.assertEqual((w.conv()["language"], w.conv()["state"]), ("hi", "awaiting_reply"))
        w = chat("CUSTOMER_NOT_REACHABLE", "I want to talk to a person", "tamil")
        self.assertEqual((w.conv()["language"], w.conv()["state"]), ("ta", "needs_ops"))  # they asked for a person

    def test_what_is_explained_once_then_the_desk(self):
        w = chat("CUSTOMER_NOT_REACHABLE", "what?")
        self.assertIn("hasn't reached you", w.last[0])
        w.say("what?", "what?")
        self.assertEqual(w.conv()["state"], "needs_ops")
        for text, language in [("kya?", "hinglish"), ("समझ नहीं आया", "hi"), ("புரியவில்லை", "ta")]:
            w = chat("CUSTOMER_NOT_REACHABLE", text, language=language)
            self.assertEqual(w.kinds().count("explained"), 1, text)

    def test_are_you_a_bot_gets_an_honest_answer(self):
        for text, language, honest in [("are you a bot?", "en", "automated"), ("kaun ho?", "hinglish", "automated"), ("आप कौन हैं?", "hi", "ऑटोमेटेड"), ("நீங்கள் யார்?", "ta", "ஆட்டோமேட்டிக்")]:
            w = chat("CUSTOMER_NOT_REACHABLE", "tomorrow evening", text, language=language)
            self.assertIn(honest, w.last[0])
            self.assertEqual((w.writes(), w.conv()["state"]), ([], "draft_pending"))  # the booking is still waiting for a yes

    def test_cash_reminder_only_when_paying_cash(self):
        self.assertIn("₹399", chat("CUSTOMER_NOT_REACHABLE", "tomorrow evening", "book it").last[0])
        w = chat("COD_NOT_READY", "can I pay online", "yes", "tomorrow evening", "yes")
        self.assertEqual([a for a, _ in w.writes()], ["payment-mode", "reattempt"])
        self.assertNotIn("₹", w.last[0])

    def test_yes_send_it_confirms_a_payment_switch_but_not_a_return(self):
        w = chat("COD_NOT_READY", "online kar deta hu payment", "haan bhejo")
        self.assertEqual([a for a, _ in w.writes()], ["payment-mode"])
        w = chat("CUSTOMER_REFUSED", "send it back", "yes I want it")
        self.assertEqual(w.writes(), [])

    def test_every_opener_in_every_language(self):
        seen = set()
        for reason in ["CUSTOMER_NOT_REACHABLE", "ADDRESS_ISSUE", "FUTURE_DELIVERY_REQUESTED", "COD_NOT_READY", "CUSTOMER_REFUSED"]:
            for language in ["en", "hinglish", "hi", "ta"]:
                w = World([make_ndr(reason=reason, language=language)])
                w.start()
                self.assertEqual(len(w.texts()), 2)  # hello, then the question
                seen.add(w.texts()[1])
        self.assertEqual(len(seen), 20)


class OptOutTests(unittest.TestCase):
    def test_stop_sends_one_confirmation_then_silence(self):
        w = chat("CUSTOMER_NOT_REACHABLE", "STOP")
        self.assertEqual((len(w.last), [a for a, _ in w.writes()], w.conv()["state"]), (1, ["opt-out"], "opted_out"))
        self.assertEqual(w.say("tomorrow evening", "yes", "STOP"), [])
        w.clock.sleep(7200)
        w.agent.tick()
        self.assertEqual(len(w.texts()), 3)  # two opening messages and the one confirmation
        with self.assertRaises(DeskError):
            w.agent.take_over(w.conv_id)

    def test_stop_works_during_takeover_and_after_resolving(self):
        w = chat("CUSTOMER_NOT_REACHABLE")
        w.agent.take_over(w.conv_id)
        w.say("STOP")
        self.assertEqual(w.conv()["state"], "opted_out")
        w = chat("CUSTOMER_NOT_REACHABLE", "tomorrow evening", "yes", "STOP")
        self.assertEqual(w.conv()["state"], "opted_out")

    def test_no_new_conversation_with_an_opted_out_customer(self):
        first, second = make_ndr(1), make_ndr(2)
        second["customer"]["phone"] = first["customer"]["phone"]
        w = World([first, second])
        w.start(0)
        w.say("STOP")
        self.assertIsNone(w.start(1))
        self.assertEqual(w.conv()["state"], "opted_out")

    def test_sandbox_ndrs_share_a_phone_but_not_an_opt_out(self):
        first, second = make_ndr(1), make_ndr(2)
        second["customer"]["phone"] = first["customer"]["phone"]
        first["ndr_id"], second["ndr_id"] = "NDRS1", "NDRS2"
        w = World([first, second])
        w.start(0)
        w.say("STOP")
        self.assertIsNotNone(w.start(1))

    def test_opt_out_survives_a_tms_outage(self):
        w = chat("CUSTOMER_NOT_REACHABLE")
        w.tms.error_rate = 1.0
        self.assertEqual(len(w.say("STOP")), 1)
        self.assertEqual(w.say("hello"), [])
        w.tms.error_rate = 0
        w.agent.finish_interrupted_writes()
        self.assertEqual([a for a, _ in w.writes()], ["opt-out"])

    def test_opted_out_at_the_tms_already(self):
        w = chat("CUSTOMER_NOT_REACHABLE", "tomorrow evening")
        w.tms.shipments["AWB00001"]["opted_out"] = True
        self.assertEqual((w.say("yes"), w.conv()["state"]), ([], "opted_out"))


class WriteBackTests(unittest.TestCase):
    def test_exactly_one_write_each_under_heavy_failures(self):
        done = 0
        for seed in range(150):
            w = chat("CUSTOMER_NOT_REACHABLE", "tomorrow evening", "yes", "yes", error_rate=0.25, lost_rate=0.35, seed=seed)
            self.assertLessEqual(w.tms.count("AWB00001"), 1)
            if w.conv()["state"] == "resolved":
                self.assertEqual(w.tms.count("AWB00001", "reattempt"), 1)
                done += 1
            else:
                self.assertNotIn("Done", " ".join(w.texts()))  # never claims what it can't prove
        self.assertGreater(done, 140)

    def test_failed_write_goes_to_the_desk(self):
        w = chat("CUSTOMER_NOT_REACHABLE", "tomorrow evening")
        w.tms.error_rate = 1.0
        w.say("yes")
        self.assertEqual((w.conv()["state"], w.conv()["ops_reason"]), ("needs_ops", "write_failed"))
        self.assertEqual(w.store.writes(w.conv_id)[0]["status"], "failed")

    def test_two_yes_messages_at_once_write_once(self):
        w = chat("CUSTOMER_NOT_REACHABLE", "tomorrow evening")
        threads = [threading.Thread(target=w.agent.handle_message, args=(w.conv_id, "yes")) for _ in range(8)]
        [t.start() for t in threads]
        [t.join() for t in threads]
        self.assertEqual(len(w.writes()), 1)

    def test_second_conversation_for_the_same_ndr_cannot_write_again(self):
        w = chat("CUSTOMER_NOT_REACHABLE", "tomorrow evening", "yes")
        w.start()
        w.say("day after tomorrow morning", "yes")
        self.assertEqual((len(w.writes()), w.conv()["state"]), (1, "needs_ops"))

    def test_crash_between_yes_and_the_answer(self):
        """The TMS applied the write, then our process died. After a restart it is finished, not repeated."""
        w = chat("CUSTOMER_NOT_REACHABLE", "tomorrow evening")
        real = w.agent.store.update_write

        def crash(key, **fields):
            if fields.get("status") == "confirmed":
                raise KeyboardInterrupt
            real(key, **fields)

        w.store.update_write = crash
        with self.assertRaises(KeyboardInterrupt):
            w.say("yes")
        w.store.update_write = real
        Agent(w.store, w.client_for, w.config, clock=w.clock).finish_interrupted_writes()
        self.assertEqual((len(w.writes()), w.conv()["state"]), (1, "resolved"))

    def test_timeline_tells_the_whole_story(self):
        w = chat("CUSTOMER_NOT_REACHABLE", "tomorrow evening", "yes")
        for kind in ["ndr_received", "customer_message", "read_back", "customer_confirmed", "write_requested", "write_confirmed", "resolved"]:
            self.assertIn(kind, w.kinds())

    def test_unique_key_in_the_database(self):
        store = Store()
        store.begin_write("k", "c1", "rto", {"a": 1})
        self.assertEqual(store.begin_write("k", "c2", "rto", {"a": 2})["payload"], {"a": 1})
        self.assertEqual(store.one("SELECT COUNT(*) AS n FROM writes")["n"], 1)


class ReminderTests(unittest.TestCase):
    def test_one_reminder_then_the_desk(self):
        w = chat("CUSTOMER_NOT_REACHABLE")
        for _ in range(12):
            w.clock.sleep(15 * 60)
            w.agent.tick()
        self.assertEqual((w.kinds().count("reminder_sent"), len(w.texts())), (1, 3))
        self.assertEqual((w.conv()["state"], w.conv()["ops_reason"]), ("needs_ops", "no_reply"))
        w.say("tomorrow evening", "yes")  # a late answer still works
        self.assertEqual(w.conv()["state"], "resolved")

    def test_nobody_is_reminded_too_early_or_during_takeover(self):
        w = chat("CUSTOMER_NOT_REACHABLE")
        w.clock.sleep(29 * 60)
        w.agent.tick()
        self.assertEqual(len(w.texts()), 2)
        w.agent.take_over(w.conv_id)
        w.clock.sleep(5 * 3600)
        w.agent.tick()
        self.assertEqual((len(w.texts()), w.conv()["state"]), (2, "human"))


class DeskTests(unittest.TestCase):
    def test_takeover_and_hand_back(self):
        w = chat("CUSTOMER_NOT_REACHABLE")
        with self.assertRaises(DeskError):
            w.agent.desk_message(w.conv_id, "hello")  # must take over first
        w.agent.take_over(w.conv_id)
        self.assertEqual(w.say("tomorrow evening"), [])
        w.agent.desk_message(w.conv_id, "Hi, this is Fatima from the desk")
        with self.assertRaises(DeskError):
            w.agent.desk_message(w.conv_id, "I can give you 10% off")
        w.agent.hand_back(w.conv_id)
        self.assertEqual(len(w.say("tomorrow evening")), 1)


class BrandTests(unittest.TestCase):
    def test_action_not_allowed_for_a_brand(self):
        w = World([make_ndr(reason="COD_NOT_READY")], config=Config())
        w.agent.brands = {"default": {"tone": "friendly", "languages": ["en"], "allowed_actions": ["reattempt"]}}
        w.start()
        w.say("can I pay online")
        self.assertEqual((w.conv()["state"], w.conv()["ops_reason"]), ("needs_ops", "not_allowed_for_brand"))


if __name__ == "__main__":
    unittest.main()
