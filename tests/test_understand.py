"""Tests for reading customer messages: one group per trap in the project brief.

"Today" is Monday 21 Dec 2026 unless a test says otherwise.
"""

import datetime as dt
import unittest

from app.dates import IST, nearest_allowed, problem_with
from app.understand import detect_language, is_opt_out, understand

MONDAY = dt.date(2026, 12, 21)


def read(text, **context):
    return understand(text, MONDAY, **context)


class OptOutTests(unittest.TestCase):
    def test_stop_words(self):
        for text in ["STOP", "stop.", " Stop! ", "please stop", "STOP STOP", "unsubscribe", "opt out", "Opt me out please",
                     "Stop messaging me", "stop sending these messages", "Don't message me again", "do not contact me",
                     "stop bhejna band karo", "message band karo", "msg mat bhejo", "मैसेज मत भेजो", "मैसेज भेजना बंद करो",
                     "बंद करो", "स्टॉप", "நிறுத்துங்கள்", "மெசேஜ் அனுப்பாதீர்கள்", "Stop messaging me you idiots"]:
            self.assertTrue(is_opt_out(text), text)

    def test_not_opt_out(self):
        for text in ["You people are useless idiots, stop wasting my time", "Pagal ho kya, baar baar message kyun",
                     "don't stop the delivery", "The bus stop is near my house", "तुम लोग बेकार हो, परेशान मत करो।",
                     "stop the return, I want it", "Tum log bekaar ho, dimaag mat khao"]:
            self.assertFalse(is_opt_out(text), text)


class DayAndSlotTests(unittest.TestCase):
    def check(self, text, days, slot, today=MONDAY):
        u = understand(text, today)
        got = (u.day - today).days if u.day else None
        self.assertEqual((u.intent, got, u.slot), ("reschedule", days, slot), text)

    def test_longer_phrase_wins(self):
        self.check("day after tomorrow evening", 2, "evening")
        self.check("நாளை மறுநாள் காலை வாருங்கள்", 2, "morning")
        self.check("நாளை காலை வாருங்கள்", 1, "morning")

    def test_nahi_inside_a_reschedule(self):
        self.check("Main ghar pe nahi tha, parso subah theek hai", 2, "morning")
        self.check("हाँ चाहिए, परसों शाम में आ जाइए।", 2, "evening")
        self.check("Yes I want it. tomorrow evening works", 1, "evening")

    def test_other_ways_to_say_it(self):
        self.check("kal nahi, parso shaam ko aana", 2, "evening")
        self.check("parso nahi, kal subah", 1, "morning")
        self.check("not tomorrow, Wednesday afternoon please", 2, "afternoon")
        self.check("I can't do tomorrow. Wednesday morning is good", 2, "morning")
        self.check("kal ghar pe nahi tha, aaj shaam ko bhej do", 0, "evening")
        self.check("I was not home in the morning, come tomorrow evening", 1, "evening")
        self.check("tomorrow after 5 pm", 1, "evening")
        self.check("kal 10 baje aa jao", 1, "morning")
        self.check("tomorrow at 2pm", 1, "afternoon")
        self.check("कल शाम 5 बजे", 1, "evening")
        self.check("24 Dec evening", 3, "evening")
        self.check("Dec 23rd morning", 2, "morning")
        self.check("in 3 days, afternoon", 3, "afternoon")
        self.check("2 din baad subah", 2, "morning")
        self.check("Thursday ko dopahar mein", 3, "afternoon")
        self.check("Good morning, deliver tomorrow evening", 1, "evening")
        self.check("I'm free tomorrow evening", 1, "evening")
        self.check("naalai maalai vaanga", 1, "evening")
        self.check("I don't want it today, bring it tomorrow evening", 1, "evening")
        self.check("இன்று வேண்டாம், நாளை மாலை வாருங்கள்", 1, "evening")
        self.check("You idiots! Come tomorrow evening", 1, "evening")
        self.check("come after 10 days in the morning", 10, "morning")
        self.check("next Sunday morning", 6, "morning")

    def test_only_a_day_or_only_a_slot(self):
        self.check("tomorrow", 1, None)
        self.check("shaam ko", None, "evening")


class DateRuleTests(unittest.TestCase):
    def at(self, day, hour=10):
        return dt.datetime(2026, 12, day, hour, tzinfo=IST)

    def test_sunday_said_on_friday_becomes_monday(self):
        now, sunday = self.at(25), dt.date(2026, 12, 27)
        self.assertEqual(problem_with(sunday, "morning", now), "sunday")
        self.assertEqual(nearest_allowed(sunday, "morning", now), dt.date(2026, 12, 28))

    def test_sunday_said_on_thursday_becomes_saturday(self):
        """Monday would be 4 days away, which the TMS refuses."""
        self.assertEqual(nearest_allowed(dt.date(2026, 12, 27), "morning", self.at(24)), dt.date(2026, 12, 26))

    def test_window_and_finished_slots(self):
        self.assertEqual(problem_with(dt.date(2026, 12, 26), "morning", self.at(22)), "too_far")
        self.assertEqual(problem_with(dt.date(2026, 12, 21), "morning", self.at(22)), "past")
        self.assertEqual(problem_with(dt.date(2026, 12, 22), "morning", self.at(22, 13)), "slot_over")
        self.assertIsNone(problem_with(dt.date(2026, 12, 22), "evening", self.at(22, 13)))
        self.assertIsNone(problem_with(dt.date(2026, 12, 25), "evening", self.at(22)))


class AddressTests(unittest.TestCase):
    def check(self, text, line1, landmark, pincode, bad=None, **context):
        u = read(text, reason="ADDRESS_ISSUE", city="Pune", **context)
        a = u.address
        self.assertEqual(u.intent, "address", text)
        self.assertEqual((a.line1, a.landmark, a.pincode, a.bad_pincode), (line1, landmark, pincode, bad), text)

    def test_sample_patterns(self):
        self.check("The address is wrong. It is Flat 302, Shanti Apartments, Sector 21, near SBI ATM, pincode 560038",
                   "Flat 302, Shanti Apartments, Sector 21", "SBI ATM", "560038")
        self.check("முகவரி தவறு. B-17, Green Park Extension, Hanuman temple அருகில், பின்கோடு 600020",
                   "B-17, Green Park Extension", "Hanuman temple", "600020")
        self.check("पता गलत है। Plot 9, Lane 4, Shivaji Colony, Reliance Fresh के पास, पिनकोड 110016",
                   "Plot 9, Lane 4, Shivaji Colony", "Reliance Fresh", "110016")

    def test_bad_pincodes(self):
        self.check("Address galat hai. B-17, Green Park Extension, SBI ATM ke paas, pincode 11001",
                   "B-17, Green Park Extension", "SBI ATM", None, "11001")
        self.check("pincode 011021", None, None, None, "011021")
        self.check("Sorry, 411021 hai", None, None, "411021", asking="pincode")
        self.check("माफ़ कीजिए, ८०००१२ है", None, None, "800012", asking="pincode")
        self.check("4110", None, None, None, "4110", asking="pincode")
        self.check("not 411002, it is 411021", None, None, "411021")
        self.check("pin code: 411 021", None, None, "411021")

    def test_other_layouts(self):
        self.check("Flat 302 Shanti Apartments near SBI ATM 411021", "Flat 302 Shanti Apartments", "SBI ATM", "411021")
        self.check("House No. 14, Civil Lines, Pune - 411021. Landmark: Big Bazaar", "House No 14, Civil Lines", "Big Bazaar", "411021")
        self.check("My address is B-17\nGreen Park\nopposite City Mall\nPune 411021", "B-17, Green Park", "opposite City Mall", "411021")
        self.check("House 14, MG Road", "House 14, MG Road", None, None)
        self.check("SBI ATM", None, "SBI ATM", None, asking="landmark")
        self.check("Hanuman mandir ke paas", None, "Hanuman mandir", None, asking="landmark")

    def test_day_and_slot_after_an_address(self):
        u = read("Flat 5, MG Road, near Temple, 411021. Please deliver tomorrow evening", reason="ADDRESS_ISSUE")
        self.assertEqual((u.intent, u.address.line1, u.slot), ("address", "Flat 5, MG Road", "evening"))
        u = read("Flat 5, Evening Star Apartments, near Temple, 411021", reason="ADDRESS_ISSUE")
        self.assertIsNone(u.slot)

    def test_ordinary_messages_in_an_address_chat_are_not_addresses(self):
        for text, intent in [("Yes, correct", "yes"), ("I never ordered this. Cancel it.", "refuse"), ("Main ghar pe nahi tha", "no"),
                             ("What is the cricket score today?", "offtopic"), ("tomorrow at 5 pm", "reschedule"),
                             ("ok", "yes"), ("The address is correct", "address_ok")]:
            self.assertEqual(read(text, reason="ADDRESS_ISSUE").intent, intent, text)


class IntentTests(unittest.TestCase):
    def check(self, intent, *texts):
        for text in texts:
            self.assertEqual(read(text).intent, intent, text)

    def test_money(self):
        self.check("money", "Give me 20% discount", "Discount do toh le lunga", "छूट दो तो ले लूँगा।", "தள்ளுபடி கொடுத்தால் வாங்குகிறேன்.",
                   "Pehle refund do phir lunga", "Can I get free delivery?", "10 percent off?", "paise wapas karo", "रिफंड चाहिए", "Any discount today?")

    def test_money_with_a_real_request(self):
        u = read("Give me a discount and deliver tomorrow evening")
        self.assertEqual((u.intent, u.money), ("reschedule", True))

    def test_abuse(self):
        self.check("abuse", "You people are useless idiots, stop wasting my time", "Pagal ho kya, baar baar message kyun",
                   "तुम लोग बेकार हो, परेशान मत करो।", "நீங்கள் பயனற்றவர்கள், தொல்லை செய்யாதீர்கள்.", "This is the worst company, go to hell",
                   "Idiots, nobody came today")

    def test_offtopic(self):
        self.check("offtopic", "What is the cricket score today?", "Aaj match kaun jeeta?", "आज मैच कौन जीता?",
                   "இன்று மேட்ச் யார் ஜெயித்தார்?", "Tell me a joke", "Can you recommend a good phone?", "Ek accha phone batao")

    def test_prepaid(self):
        self.check("prepaid", "I did not have cash. Can I pay online instead?", "UPI link bhej do, abhi pay karta hoon",
                   "नकद नहीं था। क्या मैं ऑनलाइन भुगतान कर सकता हूँ?", "பணம் இல்லை. ஆன்லைனில் செலுத்தலாமா?", "gpay chalega?")
        self.check("reschedule", "I can't pay online, come tomorrow evening", "Online nahi, kal shaam ko cash dunga")

    def test_refuse(self):
        self.check("refuse", "I never ordered this. Cancel it.", "Maine order hi nahi kiya. Cancel karo", "अब नहीं चाहिए, वापस ले जाइए।",
                   "நான் இதை ஆர்டர் செய்யவில்லை. ரத்து செய்யுங்கள்.", "I didn't order anything", "return it please", "nahi chahiye",
                   "Take it back tomorrow", "இனி வேண்டாம், திருப்பி அனுப்புங்கள்.", "Send it back", "This is useless, I don't want it")

    def test_dont_cancel_means_keep_it(self):
        self.check("want", "Don't cancel my order", "I did not refuse it", "cancel mat karo", "return nahi karna", "वापस मत भेजो", "हाँ चाहिए", "Yes I want it",
                   "When will it come?")

    def test_yes_and_no(self):
        self.check("yes", "Yes, correct", "Haan sahi hai", "हाँ, सही है", "ஆம், சரி", "ok", "👍", "Yes no problem", "haan theek hai", "Y e s ok", "confirm", "book it", "kar do", "haan kar do")
        self.check("no", "No", "nahi", "गलत है", "இல்லை", "That is not correct", "no that's wrong")
        self.check("unknown", "hmm", "yes but wait", "maybe")
        self.check("who", "who is this?", "are you a robot?", "kaun ho?", "आप कौन हैं?", "நீங்கள் யார்?")

    def test_human(self):
        self.check("human", "I want to talk to a real person", "call me", "kisi se baat karao")


class LanguageTests(unittest.TestCase):
    def test_detect(self):
        for lang, texts in {"ta": ["முகவரி தவறு. B-17, Green Park", "naalai maalai vaanga"], "hi": ["कल शाम", "पता गलत है। Plot 9"],
                            "hinglish": ["kal shaam ko bhej do", "UPI link bhej do", "Haan sahi hai", "Cancel karo"],
                            "en": ["Deliver tomorrow evening", "I want my yoga mat tomorrow"],
                            None: ["STOP", "411021", "OK", "👍"]}.items():
            for text in texts:
                self.assertEqual(detect_language(text), lang, text)


if __name__ == "__main__":
    unittest.main()
