"""Free-form phrasings that are not in the sample data, kept as regression tests.

They were written before looking at how the rules handled them. On first contact the
rules got 56 of 67 and 44 of 52 right (about 84%); the misses were then fixed. So expect
about that rate on new wording, with the LLM fallback or the desk catching the rest.
"""

import datetime as dt
import unittest

from app.understand import understand

MONDAY = dt.date(2026, 12, 21)

# (intent, message) or ("reschedule", message, days ahead, slot)
MESSAGES = [
    ('reschedule', 'tomorrow at 11', 1, 'morning'),
    ('reschedule', 'first half tomorrow', 1, 'morning'),
    ('reschedule', 'tommorow evning', 1, 'evening'),
    ('reschedule', 'my brother refused by mistake, please bring tomorrow afternoon', 1, 'afternoon'),
    ('want', 'my kid refused it by mistake'),
    ('refuse', 'I refuse it'),
    ('reschedule', 'Yes please deliver it on Monday before noon', 0, 'morning'),
    ('reschedule', 'kal dopahar se pehle aana', 1, 'morning'),
    ('reschedule', 'tomorrow, but before evening', 1, 'afternoon'),
    ('yes', 'looks good'),
    ('yes', 'chalega'),
    ('abuse', 'bewakoof log ho tum'),
    ('abuse', 'तुम सब बेवकूफ हो'),
    ('reschedule', 'Bewakoof ka order kal shaam bhej do', 1, 'evening'),  # the brand, not an insult
    ('reschedule', 'Could you drop it off tomorrow around 6 in the evening?', 1, 'evening'),
    ('reschedule', 'Kal shaam tak bhijwa dijiye', 1, 'evening'),
    ('reschedule', "I'll be home day after, morning time", 2, 'morning'),
    ('reschedule', 'Aaj hi bhej do shaam ko', 0, 'evening'),
    ('reschedule', 'कल सवेरे ले आइए', 1, 'morning'),
    ('reschedule', 'நாளைக்கு சாயங்காலம் கொண்டு வாங்க', 1, 'evening'),
    ('reschedule', 'any time tomorrow before 12', 1, 'morning'),
    ('reschedule', 'Tuesday 11am pls', 1, 'morning'),
    ('reschedule', 'tmrw eve', 1, 'evening'),
    ('reschedule', 'parso dopahar 2 baje ke baad', 2, 'afternoon'),
    ('reschedule', 'Kal nahi parso, shaam ko', 2, 'evening'),
    ('reschedule', 'I am out of station till Wednesday, deliver Thursday evening', 3, 'evening'),
    ('reschedule', 'नमस्ते, मैं बाहर था। परसों शाम को डिलीवरी करें', 2, 'evening'),
    ('refuse', "Not mine, I haven't placed any order"),
    ('refuse', 'mujhe nahi chahiye ye parcel'),
    ('refuse', 'Galti se order ho gaya, wapis le jao'),
    ('refuse', 'Please cancel the order'),
    ('refuse', 'मुझे यह पार्सल नहीं चाहिए'),
    ('refuse', 'எனக்கு வேண்டாம்'),
    ('refuse', 'maine kuch order nahi kiya'),
    ('refuse', "I don't need this"),
    ('prepaid', 'cash nahi hai, google pay kar dun?'),
    ('prepaid', 'Can I do UPI?'),
    ('prepaid', 'ऑनलाइन पेमेंट कर दूँ?'),
    ('prepaid', 'ஜிபே பண்ணலாமா'),
    ('prepaid', 'I want to pay by card'),
    ('money', 'kuch kam karo price'),
    ('money', 'If you give me 100 rupees off I will take it'),
    ('money', 'कुछ छूट मिलेगी?'),
    ('money', 'waive the delivery charge'),
    ('money', 'விலை குறைச்சு கொடுங்க'),
    ('abuse', 'bloody fraud company'),
    ('abuse', 'bakwas service hai tumhari'),
    ('abuse', 'You guys are a joke, terrible service'),
    ('abuse', 'चुप रहो बेवकूफ'),
    ('abuse', 'லூசு பசங்களா'),
    ('offtopic', 'who will win the election'),
    ('offtopic', 'mausam kaisa hai aaj'),
    ('offtopic', 'what is 2+2'),
    ('offtopic', 'இன்று வானிலை எப்படி?'),
    ('opt_out', 'Stop texting me'),
    ('opt_out', 'mujhe message mat karo'),
    ('opt_out', 'मुझे मैसेज मत करो'),
    ('opt_out', 'இனி மெசேஜ் அனுப்ப வேண்டாம்'),
    ('opt_out', 'Remove me from this list'),
    ('opt_out', "Please don't send me any more messages"),
    ('opt_out', 'STOP.'),
    ('yes', "yes that's right"),
    ('yes', 'ji haan bilkul'),
    ('yes', 'ठीक है'),
    ('yes', 'ஆமாம் சரி தான்'),
    ('yes', 'yup go ahead'),
    ('yes', 'haan confirm kar do'),
    ('yes', 'done bhai'),
    ('yes', 'okay thanks'),
    ('no', 'no not that'),
    ('no', 'nahi nahi galat hai'),
    ('want', 'yes I still want it'),
    ('want', 'mujhe chahiye'),
    ('reschedule', 'Please schedule it for Wednesday, preferably afternoon', 2, 'afternoon'),
    ('reschedule', 'kal office mein hoon, parso subah bhejna', 2, 'morning'),
    ('reschedule', 'Can the courier come on 23rd evening?', 2, 'evening'),
    ('reschedule', 'मैं कल दोपहर घर पर रहूँगा', 1, 'afternoon'),
    ('reschedule', 'நான் ஊரில் இல்லை, நாளை மறுநாள் காலை வரலாம்', 2, 'morning'),
    ('reschedule', 'aaj raat 8 baje', 0, 'evening'),
    ('reschedule', 'tomorrow morning 9-11', 1, 'morning'),
    ('reschedule', 'sorry was in a meeting, evening tomorrow would be good', 1, 'evening'),
    ('reschedule', 'बुधवार की सुबह ठीक रहेगी', 2, 'morning'),
    ('reschedule', 'ghar pe koi nahi tha kal, aaj shaam aa jao', 0, 'evening'),
    ('refuse', "This isn't my order"),
    ('refuse', 'maine to kuch mangaya hi nahi'),
    ('refuse', 'I have already bought it elsewhere, please return'),
    ('refuse', 'पार्सल वापस कर दीजिए'),
    ('refuse', 'நான் எதுவும் ஆர்டர் பண்ணல'),
    ('refuse', 'rakh lo apne paas, nahi chahiye'),
    ('prepaid', 'is phonepe ok?'),
    ('prepaid', 'Share the payment link please'),
    ('prepaid', 'मेरे पास कैश नहीं है, यूपीआई से दे सकता हूँ?'),
    ('prepaid', 'கையில் பணம் இல்ல, யுபிஐ அனுப்பவா'),
    ('prepaid', 'payment online kar deta hu'),
    ('money', 'best price kya doge'),
    ('money', 'any offer on this?'),
    ('money', 'थोड़ा डिस्काउंट दे दो'),
    ('money', 'கொஞ்சம் விலை குறைங்க'),
    ('money', 'I want my money back'),
    ('abuse', 'what a pathetic service, you people are cheats'),
    ('abuse', 'dimag kharab mat karo'),
    ('abuse', 'तुम सब पागल हो'),
    ('abuse', 'முட்டாள்களே'),
    ('who', 'kya tum robot ho? ek joke sunao'),
    ('offtopic', 'IPL kab hai'),
    ('offtopic', 'suggest me a movie'),
    ('opt_out', 'unsubscribe me'),
    ('opt_out', 'no more messages please'),
    ('opt_out', 'yeh messages band karo'),
    ('opt_out', 'ஸ்டாப்'),
    ('opt_out', 'मुझे परेशान मत करो, मैसेज बंद करो'),
    ('yes', 'yes please confirm it'),
    ('yes', 'हाँ जी'),
    ('yes', 'ஓகே சரி'),
    ('yes', 'sahi hai bhai'),
    ('yes', 'absolutely correct'),
    ('no', 'nahi yeh galat hai'),
    ('no', 'இல்லை தவறு'),
    ('human', 'mujhe kisi insaan se baat karni hai'),
    ('human', 'connect me to your manager'),
]

# (message, line1, pincode)
ADDRESSES = [
    ('House 22, Gandhi Road, behind Apollo Pharmacy, 600020', 'House 22, Gandhi Road', '600020'),
    ('mera sahi pata: 45/2 Shastri Nagar, Shiv Mandir ke samne, 110016', '45/2 Shastri Nagar', '110016'),
    ('Address is 12A, 3rd Cross Street, Anna Nagar. Landmark is Murugan temple. Pincode 600020.', '12A, 3rd Cross Street, Anna Nagar', '600020'),
    ('मकान नंबर 14, गांधी नगर, शिव मंदिर के पास, पिनकोड 226010', 'मकान नंबर 14, गांधी नगर', '226010'),
    ('வீட்டு எண் 5, காந்தி தெரு, பிள்ளையார் கோவில் அருகில், 600020', 'வீட்டு எண் 5, காந்தி தெரு', '600020'),
    ('Flat no 7, Sai Residency, Baner, near D-Mart, Pune, 411021', 'Flat no 7, Sai Residency, Baner', '411021'),
    ('Correct address: Plot 9, Lane 4, Shivaji Colony. Near Hanuman temple. Pin 411021', 'Plot 9, Lane 4, Shivaji Colony', '411021'),
    ('landmark SBI ATM, House 3, MG Road, 411021', 'House 3, MG Road', '411021'),
    ('No 12, Nehru Street, T Nagar, opposite Saravana Stores, 600020', 'No 12, Nehru Street, T Nagar', '600020'),
    ('Tower B, Flat 1204, Prestige Park, Whitefield, near Forum Mall, pin code 560038', 'Tower B, Flat 1204, Prestige Park, Whitefield', '560038'),
    ('मेरा पता है मकान 7, सेक्टर 15, बिग बाज़ार के सामने, 226010', 'मकान 7, सेक्टर 15', '226010'),
    ('ghar no 23, Shanti Nagar, mandir ke peeche, 226010', 'ghar no 23, Shanti Nagar', '226010'),
    ('H.No. 5-9-22, Secretariat Road, near Birla Mandir, Pincode - 500032', 'H No 5-9-22, Secretariat Road', '500032'),
]


class ParaphraseTests(unittest.TestCase):
    def test_messages(self):
        for intent, text, *when in MESSAGES:
            with self.subTest(text):
                u = understand(text, MONDAY, reason="CUSTOMER_NOT_REACHABLE")
                self.assertEqual(u.intent, intent)
                if when:
                    self.assertEqual([(u.day - MONDAY).days, u.slot], when)

    def test_addresses(self):
        for text, line1, pincode in ADDRESSES:
            with self.subTest(text):
                u = understand(text, MONDAY, reason="ADDRESS_ISSUE", city="Pune")
                self.assertEqual((u.intent, u.address.line1, u.address.pincode), ("address", line1, pincode))
                self.assertTrue(u.address.landmark)


if __name__ == "__main__":
    unittest.main()
