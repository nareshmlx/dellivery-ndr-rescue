"""Hindi and Tamil typed in English letters, with the many ways people spell them, plus typos.

A customer typed "mathiyam" (afternoon) and the bot only knew "madhiyam". Of the first 226
spellings only 84 were understood; after the fix, 108 of 122 new ones. The misses were then
fixed too, so this file guards against going backwards. It does not measure accuracy.

Each row: what we expect, then the messages. (1, "evening") = tomorrow evening.
"""

import datetime as dt
import unittest

from app.understand import understand

MONDAY = dt.date(2026, 12, 21)
PHRASES = [
    ((None, "afternoon"), "mathiyam|madhiyam|mathiyaanam|madiyam|matiyam|mathyam|madhyanam|mathiyam vaanga|mathiyathula vaanga"),
    ((None, "morning"), "kaalai|kalai|kaalaila|kalaila vaanga|kaalaiyil|kaalai la|morning la"),
    ((None, "evening"), "maalai|malai|maalaila|sayangalam|saayangaalam|sayantharam|saayandhiram|sayankalam|evening la|evening ku mela|rathiri|iravu|night la vaanga"),
    ((1, None), "naalai|nalai|naalaikku|nalaiku|nalaikku vaanga|naalaiku|nalaki|naliku"),
    ((0, None), "innaiku|inniku|innikku|innaikku|indru|inaiku|inniki"),
    ((2, None), "naalai marunaal|nalaikku marunaal|marunaal|nalanniku|naalannaikku"),
    ((1, "evening"), "naalaikku maalai vaanga|nalaiku sayangalam vaanga|nalaiku evening vanga|naalai saayangaalam 6 maniku"),
    ((1, "morning"), "nalaiku kaalaila vaanga|nalaiku morning 10 mani|naan veetla illa, nalaiku kaalai vaanga"),
    ((1, "afternoon"), "nalaiku mathiyam|nalaikku madhiyam 2 mani"),
    ((3, None), "viyazhakizhamai|vyazhan|viyalan"),
    ((2, None), "budhan kizhamai|puthan"),
    ((4, None), "velli kizhamai|vellikilamai"),
    ("yes", "aama|aamaa|aamam|aam|amaam|ama|sari|seri|saringa|seringa|sari pannunga|ok pannunga|pannunga|pannidunga|book pannunga|kandippa|aama sari|ok nga"),
    ("no", "illa|illai|ille|illainga|thappu|thavaru"),
    ("refuse", "vendam|vendaam|venam|venaam|venda|enaku vendam|ithu vendam|naan order pannala|naan order pannave illa|order pannavillai|order seiyala|thiruppi anuppunga|thirupi edukonga|return pannunga|cancel pannunga|cancel pannidunga"),
    ("want", "venum|vendum|enaku venum|aama venum|anuppunga|anupunga|kondu vaanga|eppo varum|eppo varuvinga|cancel panna vendam|cancel pannathinga|naan refuse pannala"),
    ("prepaid", "online la pay panren|gpay la anuppalama|upi link anuppunga|online pay pannalama|panam illa online la kattalama"),
    ("opt_out", "message anuppathinga|message anuppadheenga|message anupatheenga|message vendam|message panna vendam|msg pannathinga|niruthunga|niruthu"),
    ("money", "discount kudunga|thallupadi kudunga|konjam kammi pannunga|vilai kammi pannunga|panatha thirupi kudunga"),
    ("abuse", "loosu|muttal|thollai pannathinga|loosu payale"),
    ("human", "call pannunga|phone pannunga|yaar kittayavathu pesanum|manager kitta pesanum"),
    ("who", "neenga yaaru|yaaru ithu|nee yaaru|yaar neenga"),
    ("confused", "enna|puriyala|puriyalai|enna solringa|enaku puriyala"),
    ("address", "mugavari thappu|address thappu|address maathanum"),
    ("offtopic", "match yaar jeichanga"),
    ((None, "afternoon"), "dopahar|dopeher|dophar|dopehar|dopahar ko|dupahar|dupehar|dophr"),
    ((None, "evening"), "shaam|sham|shyam|shaam ko|saam ko|raat ko"),
    ((None, "morning"), "subah|subha|subeh|suba|subhah|savere"),
    ((2, None), "parso|parson|parsu|parsoon"),
    ((1, None), "kal|kal aana|tomorow|tomoro|2moro|tmrow|tomrw"),
    ((0, None), "aaj|aj|aaj hi"),
    ("yes", "haan|haa|han ji|hanji|theek h|thik hai|thik h|sahi h|sahi hai|haan bhai|kr do|kardo"),
    ("refuse", "nahi chaiye|nai chahiye|nhi chaiye|nahi chahie|mat bhejo|cancel krdo|wapis le jao|vapas bhej do"),
    ("opt_out", "msg mat karo|message mat karo|msg mt bhejo|message mat karna"),
    ((None, "afternoon"), "afternun|aftrnoon|afternoom|noon"),
    ((None, "evening"), "evenning|evenin|evng|eveing"),
    ((None, "morning"), "mornig|moring|mrng|morining"),
    ((1, "evening"), "nalaikku saayandram vaanga pls|naalaiku evening 5 maniku mela vaanga|kal shyam ko aana|kl shaam ko bhejna|tommorow evning|naalaikku night anuppunga"),
    ((1, "morning"), "nalaiki kalaila anupunga|kal subha subha aa jao|tomorrow mrning|tomorrow in the mornng|naalai kaalaiyila varalam"),
    ((1, "afternoon"), "naalaikku mathiyaanam vaanga|kal dophar me|tomorow aftrnoon|nalaiku madhiyathuku mela|naalai mathiya neram"),
    ((None, "afternoon"), "madhyaanam|mathiyam 2 maniku|matiyanam|dopaher|after noon"),
    ((None, "evening"), "saayndharam|sayangaalam|saayankaalam vaanga|maalaiyil|mala neram|sayntharam"),
    ((None, "morning"), "kaalaiyila|kaalai neram|kaalaile|vidiya kaalai|subh"),
    ((0, "evening"), "innaikku saayangalam|aj sham|innikku night"),
    ((2, None), "naalaikku maru naal|naalaannaikku|prso|parson aao"),
    ((4, "morning"), "vellikizhamai kaalai vaanga|friday morng"),
    ((4, None), "nalaiku vendam, velli kizhamai vaanga|naalai mudiyathu velli vaanga|kal mat aana, shukravar ko aana"),
    ((2, None), "kal mat bhejo, parso bhejo|kal nahi parso aana|aaj nahi chahiye, parso bhejo"),
    ("yes", "aamaanga|sari thaan|seri pa|sari da|ok pa|haan ji kar dijiye|hmm sari|aama crct|correct ah irukku|ok sir pannunga|haan bilkul sahi|thik h kr do"),
    ("no", "illa illa|illa thappu|nahi galat hai|thappa irukku"),
    ("refuse", "enakku venaam pa|parcel vendam|naan order panave illa|order pannala naan|thiruppi eduthukonga|parcel return pannidunga|nhi chahiye mujhe|mat bhejo ab|wapas le jaiye|ab nai chaiye|i dont wnt it"),
    ("want", "parcel eppo varum|enakku parcel venum|kondu vaanga pa|order cancel pannaatheenga|mera parcel kab aayega|haan chahiye bhai|cancel mat karna"),
    ("prepaid", "gpay panren|online payment panna mudiyuma|upi la pay pannalama|phonepe kar du kya"),
    ("opt_out", "inime message anuppatheenga|messages venaam|msg anuppa vendam|message mat bhejna|msg na bhejo|whatsapp anuppathinga|sms mat bhejo"),
    ("money", "discount kidaikuma|konjam kammi pannuveengala|kuch kam karo|thallupadi iruka"),
    ("abuse", "poda loosu|thollai panathinga|pagal hai kya"),
    ("human", "unga manager kitta pesanum|call panunga|mujhe call karo|yaarkitayavathu pesanum"),
    ("who", "neenga yaar|yaru ithu|yaar pesurathu|kaun bol raha hai"),
    ("confused", "puriyala pa|enna solreenga|samajh nhi aaya|onnum puriyala|kya bola"),
    ("refuse", "I never ordered this sari"),
    ("want", "where is my sari"),
    ((1, "morning"), "Shyam here, come tomorrow morning"),
    ("offtopic", "who won the match yesterday"),
    ("yes", "ok good"),
    ("prepaid", "upi ke madhyam se payment karunga"),
    ("unknown", "my pan card number|I live in Tamil Nadu|the vending machine|Malaika"),
    # Everyday spoken Hindi and Tamil in their own script. First try: 81 of 123, then 59 of 61 new ones.
    ((1, "evening"), "நாளைக்கு சாயங்காலம்|நாளைக்கு சாயந்தரம் வாங்க|நாளைக்கு ஈவ்னிங்|कल शाम को आ जाना|कल ईवनिंग"),
    ((1, "morning"), "நாளைக்கு காலைல வாங்க|நாளைக்கு மார்னிங்|कल मॉर्निंग में|कल सुबह आ जाओ"),
    ((1, "afternoon"), "நாளைக்கு மதியானம்|நாளைக்கு 2 மணிக்கு|कल दोपहर में|कल 2 बजे"),
    ((0, "evening"), "இன்னைக்கு நைட்|இன்னிக்கு சாயங்காலம்|आज रात"),
    ((None, "afternoon"), "மதியம்|மதியானம்|दोपहर"),
    ((None, "evening"), "சாயங்காலம்|ஈவ்னிங்|शाम"),
    ((None, "morning"), "காலைல|மார்னிங்|सुबह"),
    ((0, None), "இன்னைக்கே வாங்க|இன்னிக்கு"),
    ((1, None), "நாளைக்கு வாங்க|टुमॉरो"),
    ((2, None), "நாளான்னிக்கு|நாளன்னைக்கு|நாளை மறுநாள்|परसों"),
    ("yes", "சரிங்க|ஆமாங்க|ஆமா|ஓகே|ஓகே பண்ணுங்க|பண்ணிடுங்க|புக் பண்ணிடுங்க|பண்ணுங்க|சரி பண்ணுங்க|ஓகேங்க|हाँ जी|हां कर दो|ओके|ठीक है जी|बुक कर दो|कर दीजिए|यस"),
    ("no", "இல்லங்க|இல்ல|தப்பு|नहीं जी|गलत है|नो"),
    ("refuse", "வேணாம்|வேண்டாங்க|எனக்கு வேணாம்|நான் ஆர்டர் பண்ணல|நான் ஆர்டர் பண்ணவே இல்ல|திருப்பி அனுப்பிடுங்க|ரிட்டர்ன் பண்ணிடுங்க|கேன்சல் பண்ணிடுங்க|रिटर्न कर दो|कैंसल कर दो|नहीं चाहिए|मैंने ऑर्डर नहीं किया|मत भेजो"),
    ("want", "வேணும்|எனக்கு வேணும்|அனுப்புங்க|கொண்டு வாங்க|எப்போ வரும்|கேன்சல் பண்ணாதீங்க|चाहिए|भेज दो|कब आएगा|कैंसल मत करो"),
    ("prepaid", "ஆன்லைன்ல பே பண்றேன்|ஜிபே பண்ணலாமா|யுபிஐ லிங்க் அனுப்புங்க|ऑनलाइन पे करूँगा|जीपे कर दूँ|गूगल पे|फोन पे से कर दूं"),
    ("opt_out", "மெசேஜ் பண்ணாதீங்க|மெசேஜ் அனுப்பாதீங்க|மெசேஜ் வேணாம்|ஸ்டாப்|मैसेज मत करो|मैसेज मत भेजो|स्टॉप"),
    ("money", "டிஸ்கவுண்ட் குடுங்க|கொஞ்சம் கம்மி பண்ணுங்க|डिस्काउंट दो|थोड़ा कम करो"),
    ("amount", "எவ்ளோ|எவ்வளவு|எவ்ளோ குடுக்கணும்|399 ஆ?|कितना देना है|कितने पैसे"),
    ("confused", "புரியல|எனக்கு புரியல|என்ன|என்னது|क्या|समझ नहीं आया"),
    ("human", "கால் பண்ணுங்க|யார்கிட்டயாவது பேசணும்|कॉल करो|किसी से बात करनी है"),
    ("who", "நீங்க யாரு|யாரு இது|आप कौन हो|कौन है"),
    ("item", "என்ன ஆர்டர்|எந்த ஆர்டர்|कौन सा ऑर्डर"),
    ("abuse", "லூசு|தொல்லை பண்ணாதீங்க|पागल हो क्या"),
    ((4, "morning"), "நாளைக்கு வேணாம், வெள்ளிக்கிழமை காலைல வாங்க|நாளைக்கு முடியாது வெள்ளி காலைல வாங்க|कल नहीं, शुक्रवार सुबह आना"),
    ((1, "evening"), "நாளைக்கு ஆபீஸ் முடிஞ்சு சாயங்காலம் வாங்க|நாளைக்கு நைட் 8 மணிக்கு|कल ऑफिस के बाद शाम को आइए|நாளைக்கு காலைல வேணாம் சாயந்தரம் வாங்க"),
    ((1, "morning"), "நாளைக்கு காலைல 10 மணிக்கு வந்துடுங்க|कल सुबह 10 बजे तक भेज देना"),
    ((2, None), "நாளான்னைக்கு வாங்க|परसों आ जाइए"),
    ((0, "evening"), "இன்னைக்கு சாயந்தரமே அனுப்பிடுங்க|आज शाम को ही भेज दो"),
    ("yes", "ஆமாங்க பண்ணிடுங்க|சரி ஓகே|ம் சரி|हाँ हाँ कर दो|जी बिल्कुल|हाँ ठीक है|ஓகே தான்|எஸ்"),
    ("no", "இல்லைங்க|தப்பா இருக்கு|नहीं नहीं"),
    ("refuse", "எனக்கு இந்த ஆர்டர் வேண்டாங்க|திருப்பி எடுத்துக்கோங்க|நான் எதுவும் ஆர்டர் பண்ணலயே|मुझे नहीं चाहिए ये|वापस ले जाओ|रिटर्न कर दीजिए प्लीज|மறுபடியும் அனுப்ப வேண்டாம்"),
    ("want", "எனக்கு கண்டிப்பா வேணும்|सामान कब मिलेगा|ஆர்டர் எப்போ கிடைக்கும்"),
    ("prepaid", "ஃபோன்பே பண்றேன்|ஆன்லைன்ல கட்டிடுறேன்|ऑनलाइन कर दूँगा|यूपीआई से दे दूं"),
    ("opt_out", "இனிமே மெசேஜ் பண்ணாதீங்க|மெசேஜ் அனுப்ப வேணாம்|अब मैसेज मत भेजना|मुझे मैसेज नहीं चाहिए"),
    ("money", "விலை கொஞ்சம் கம்மி பண்ணுவீங்களா|कुछ डिस्काउंट मिलेगा|थोड़ा रेट कम कर दो"),
    ("amount", "எவ்ளோ காசு|மொத்தம் எவ்வளவு|कुल कितना हुआ|कितने रुपये देने हैं"),
    ("confused", "ஒண்ணும் புரியல|कुछ समझ नहीं आया|என்ன சொல்றீங்க"),
    ("human", "உங்க டீம்கிட்ட பேசணும்|எனக்கு கால் பண்ணுங்க|मुझे कॉल कीजिए"),
    ("who", "நீங்க யாரு பேசுறது|आप कौन बोल रहे हैं"),
    ("item", "எந்த பார்சல்|ये कौन सा पार्सल है"),
    ("abuse", "தொல்லை பண்ணாத|बकवास बंद करो"),
]

TIMES = [
    ('afternoon', "2 maniku|2 mani|2 manikku vaanga|2maniku|2 mani ku|madhiyam 2 mani|rendu mani|rendu maniku|2.30 mani|1 maniku|12 mani|3 mani pola|2 baje|do baje|teen baje|dhai baje|12 baje|barah baje|2pm|2 pm|2 p.m.|2:30 pm|2 o clock|two o'clock|two pm|14:00|15:30|2 மணி|2 மணிக்கு|இரண்டு மணிக்கு|ரெண்டு மணிக்கு வாங்க|दो बजे|2 बजे|तीन बजे|around 2|at 2|after 2|at 1.30|2 bje|2 bajey|2 PM please|by 3|3 baje ke baad|1 baje tak"),
    ('morning', "10 maniku|10 mani|pathu mani|pathu maniku|11 mani|9.30 mani|ettu mani|10 baje|das baje|gyarah baje|10am|10 am|10:30|11 o'clock|ten am|11 baje se pehle|12 baje se pehle|before 12|before 12 pm|12 manikulla|12 maniku munnadi|दस बजे|பத்து மணிக்கு|9 மணிக்கு|8 to 10 am|8am"),
    ('evening', '5 maniku|5 mani|anju mani|anju maniku|aaru mani|6 maniku mela|5 mani ku mela|7 pm|5 baje|paanch baje|panch baje|chhe baje|6 baje ke baad|5pm|five pm|18:00|after 5|5 மணிக்கு|ஐந்து மணிக்கு|ஆறு மணிக்கு|पांच बजे|पाँच बजे|छह बजे|5:30 pm|sade paanch baje|4 mani|5 to 7 pm|raat 8 baje|8 pm|night 8 mani'),
    ("afternoon", "tomorrow 230 pm|tomorrow half past 2|can you come at 3 tomorrow|tomorrow between 1 and 3|kal dopahar 1 bje"),
    ("evening", "7 baje|sorry 5 ku mela|nalaiku 6 maniku apram vaanga|office la irundhu 7 pm ku varuven|கல்யாணம், மாலை 5 மணிக்கு"),
    ("morning", "tomorrow 10ish|kal subah 7 baje|naalaikku pathu manikku mela varalam"),
]
# Only a time when the bot has just asked "morning, afternoon or evening?"
BARE_TIMES = [
    ('afternoon', '2|2.30|2:30|12|1|3|2-4|1 to 3|2 ku|2 ok'),
    ('morning', '10|11|9|10-12|10.30|9 to 11'),
    ('evening', '5|6|5.30|4|5-7|4 to 6|around 5'),
]
NOT_TIMES = "call me in 2 hours|2 mani neram aagum|flat 2|2 items|2 din baad|411021|no 2|50"


class SpellingTests(unittest.TestCase):
    def test_every_spelling(self):
        for want, messages in PHRASES:
            for text in messages.split("|"):
                with self.subTest(text):
                    u = understand(text, MONDAY)
                    if isinstance(want, tuple):
                        self.assertEqual((u.intent, (u.day - MONDAY).days if u.day else None, u.slot), ("reschedule", *want))
                    else:
                        self.assertEqual(u.intent, want)

    def test_clock_times_become_slots(self):
        for want, messages in TIMES:
            for text in messages.split("|"):
                with self.subTest(text):
                    self.assertEqual(understand(text, MONDAY).slot, want)

    def test_a_bare_number_is_a_time_only_when_asked(self):
        for want, messages in BARE_TIMES:
            for text in messages.split("|"):
                with self.subTest(text):
                    self.assertEqual(understand(text, MONDAY, asking="slot").slot, want)
                    self.assertNotEqual(understand("2", MONDAY).intent, "reschedule")
        for text in NOT_TIMES.split("|"):
            self.assertIsNone(understand(text, MONDAY, asking="slot").slot, text)

    def test_do_it_is_a_yes_only_on_its_own(self):
        for text in ("kar do", "haan book kar do", "sari pannunga", "हाँ बुक कर दीजिए", "பண்ணிடுங்க", "go ahead"):
            self.assertTrue(understand(text, MONDAY).yes, text)
        for text in ("return kar do", "रिटर्न कर दो", "change pannunga", "मेरा एड्रेस चेंज कर दो", "மாத்திடுங்க", "delete kar do", "ok change it"):
            self.assertFalse(understand(text, MONDAY).yes, text)


if __name__ == "__main__":
    unittest.main()
