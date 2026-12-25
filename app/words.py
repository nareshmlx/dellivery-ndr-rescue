"""The words and phrases the agent recognises, in English, Hinglish, Hindi and Tamil.

Data only, no logic: to teach the agent a new phrase, add it here. Entries in
Latin letters are regular expressions matched as whole words. Hindi and Tamil
entries are matched as described in understand.has().
"""

# ---- Tamil typed in English letters has no fixed spelling: madhiyam, mathiyam, madiyam... ----
_DAY_TA = "na+l(ai|ay|a|i)?(k+[ui])"                                # naalaikku, nalaiku, nalaki
_TODAY_TA = "in+(ai|a|i)?k+[ui]"                                    # innaikku, inniku
_IN = "(la|le|yil|yila|ila|ku|kku)?"                                     # kaalaila = in the morning
_MORNING_TA, _EVENING_TA = f"ka+lai{_IN}", f"ma+lai{_IN}"
_NOON_TA = "ma(d|t|dh|th)i?y+a+(n+a+)?((m|th)[a-z]*| neram)"
_DUSK_TA = "sa+ya?n(g|k|d|t|dh|th)[a-z]*m"                          # sayangalam, saayantharam
_DONT_WANT_TA = "(ve+(nd|n)a+m?|vendaanga|venaanga)"                # vendam, venaam, venda
_DONT_DO_TA = "[a-z]*(a|aa)(th|dh)(inga|eenga|enga|ing|e)"          # anuppathinga, pannadheenga
_KIZHAMAI = "( ?k?ki[zl]h?amai)?"

# ---- days and slots (offset in days from today) ----
# Longest first matters: "day after tomorrow" contains "tomorrow".
DAY_WORDS = {
    2: ["day after tomorrow", "day after tmrw", "day after", "overmorrow", "parso", "parson", "parsoo",
        "परसों", "परसो", "நாளை மறுநாள்", "நாளைமறுநாள்", "நாளா?ன்[னன][ைி]க்க", "நாளை மறுநாளை", "மறுநாள்", f"(naalai |nalai |{_DAY_TA} )?maru ?na+l[a-z]*", "na+la+n+(ai|a|i)?k+[ui]", "parsu", "parsoo?n", "prso"],
    1: ["tomorrow", "tomorow", "tommorow", "tommorrow", "tmrw", "tmr", "kal", "कल", "நாளை", "நாளைக்கு", "டுமாரோ", "टुमॉरो", "naalai", "nalai", _DAY_TA, "2moro", "2morrow", "tomoro", "kl", "tmrow", "tomrw", "tomo"],
    0: ["today", "tonight", "right now", "aaj", "abhi bhej", "abhi aa", "आज", "अभी भेज", "अभी आ",
        "இன்று", "இன்றைக்கு", "இன்ன[ைி]க்க", "டுடே", "टुडे", "indru", "inru", "intru", _TODAY_TA, "aj"],
}
WEEKDAYS = [  # Monday first, like Python's date.weekday()
    ["monday", "mon", "somvar", "somwar", "सोमवार", "திங்கள்", "திங்கட்கிழமை", "thingal", "thinga[lt] ?ki[zl]h?amai"],
    ["tuesday", "tue", "tues", "mangalvar", "mangalwar", "मंगलवार", "செவ்வாய்", f"sev+a+i{_KIZHAMAI}"],
    ["wednesday", "wed", "budhvar", "budhwar", "बुधवार", "புதன்", f"(budhan|puthan|pudhan){_KIZHAMAI}"],
    ["thursday", "thu", "thurs", "guruvar", "guruwar", "गुरुवार", "वीरवार", "வியாழன்", "வியாழக்கிழமை", "v[iy]+y?a+[zl]h?a(n|k+i[zl]h?amai|n ?ki[zl]h?amai)"],
    ["friday", "fri", "shukravar", "shukrawar", "शुक्रवार", "வெள்ளி", f"vel+i{_KIZHAMAI}"],
    ["saturday", "sat", "shanivar", "shaniwar", "शनिवार", "சனிக்கிழமை", "சனி", f"sani{_KIZHAMAI}"],
    ["sunday", "itvar", "itwar", "ravivar", "raviwar", "रविवार", "इतवार", "ஞாயிறு", "ஞாயிற்றுக்கிழமை", "(gn|ny|n)a+y[iy]?(ru|tru|thu)( ?k?ki[zl]h?amai)?"],
]
MONTHS = [["january", "jan", "जनवरी", "ஜனவரி"], ["february", "feb", "फरवरी", "பிப்ரவரி"],
          ["march", "mar", "मार्च", "மார்ச்"], ["april", "apr", "अप्रैल", "ஏப்ரல்"],
          ["may", "मई", "மே"], ["june", "jun", "जून", "ஜூன்"], ["july", "jul", "जुलाई", "ஜூலை"],
          ["august", "aug", "अगस्त", "ஆகஸ்ட்"], ["september", "sept", "sep", "सितंबर", "செப்டம்பர்"],
          ["october", "oct", "अक्टूबर", "அக்டோபர்"], ["november", "nov", "नवंबर", "நவம்பர்"],
          ["december", "dec", "दिसंबर", "டிசம்பர்"]]
SLOT_WORDS = {
    "morning": ["morning", "mornin", "mrng", "mrning", "morng", "first half", "subah", "subha", "savere", "before (noon|lunch|afternoon)", "dopahar se pehle", "दोपहर से पहले", "மதியத்(திற்கு|துக்கு) முன்", "सुबह", "सवेरे", "मॉर्निंग", "மார்னிங்", "காலை", _MORNING_TA, "morningla", "subeh", "suba", "subhah", "subh"],
    "afternoon": ["before evening", "shaam se pehle", "शाम से पहले", "second half", "afternoon", "after ?nun", "afternon", "aftrnoon", "after noon", "noon", "lunch", "dopahar", "dopeher", "dopahr", "दोपहर",
                  "மதியம்", "மதிய", "பிற்பகல்", "ஆஃப்டர்நூன்", "आफ्टरनून", _NOON_TA, "do?u?ph?[ae]?ha?r", "dupahar", "dupehar", "dopehar", "dopa?her", "dophr"],
    "evening": ["evening", "evning", "evenin", "evng", "evenig", "eve", "shaam", "sham", "night", "tonight", "raat", "शाम", "रात",
                "மாலை", "சாயங்கால", "சாயந்திர", "சாயந்தர", "ஈவ்னிங்", "ईवनिंग", "ராத்திரி", "நைட்", "नाइट", "இரவு", _EVENING_TA, "ma+la neram", _DUSK_TA, "(evening|night)la", "ra+th?iri", "iravu", "saam", "shyam (ko|tak|mein|me)", "^shyam$"],
}
# "do baje", "rendu mani", "two pm"
HOUR_WORDS = {word: hour for hour, names in {
    1: "one ek dedh oru एक ஒரு", 2: "two do dhai rendu irandu दो ढाई இரண்டு ரெண்டு", 3: "three teen moonu munu तीन மூன்று மூணு",
    4: "four char chaar naalu nalu चार நான்கு நாலு", 5: "five paanch panch paach anju ainthu पांच पाँच ஐந்து அஞ்சு", 6: "six chhe che chhah aaru aru छह छः छे ஆறு",
    7: "seven saat ezhu elu सात ஏழு", 8: "eight aath ettu आठ எட்டு", 9: "nine nau onbathu ombathu नौ ஒன்பது",
    10: "ten das dus pathu दस பத்து", 11: "eleven gyarah gyara pathinonnu ग्यारह பதினொன்று", 12: "twelve barah bara pannendu pannandu बारह பன்னிரண்டு",
}.items() for word in names.split()}

# ---- opt-out ----
STOP_ALONE = {"stop", "unsubscribe", "optout", "opt out", "स्टॉप", "बंद करो", "बंद कीजिए", "बंद करें",
              "band karo", "band kar do", "நிறுத்து", "நிறுத்துங்கள்", "நிறுத்தவும்", "நிறுத்துக", "ஸ்டாப்", "niruthu", "niruthunga", "niruthungal", "niruthidunga"}
STOP_FILLERS = {"please", "pls", "plz", "now", "it", "karo", "kar", "do", "kijiye", "all", "ji", "just", "sir"}
STOP_PHRASES = [
    r"unsubscribe", r"opt(ing)?[ -]?(me )?out",
    r"stop (messag|text|contact|sending|whatsapp|spam)\w*", r"stop (these|this|the|all|your) (messag|text|msg)\w*",
    r"stop bhejna", r"(do not|don'?t|dont|never) (ever )?(message|text|contact|msg|whatsapp|send me)\b.*",
    r"no more (messages|message|msgs?|sms|texts)", r"remove (me|my number)", r"(message|messages|msg|msgs|sms|whatsapp) (bhejna |karna )?(band|mat)( \w+)?",
    r"mat bhejo (message|msg)s?", r"(message|msg) (nahi|nahin|nhi|nai) cha+h?i?y?e", r"(message|messages|msg|msgs) (mt|na) (bhej|kar)[a-z]*",
    # Tamil in English letters: "message anuppathinga", "msg vendam"
    f"(message|messages|msg|msgs|sms|whatsapp) ((anup+a|panna|seiya) )?({_DONT_WANT_TA}|{_DONT_DO_TA}|niruth[a-z]*)",
    r"(मैसेज|संदेश|मेसेज|एसएमएस)\S* (भेजना |करना )?(बंद|मत|नहीं चाहिए)",
    r"(மெசேஜ்|செய்தி|குறுஞ்செய்தி)\S* (அனுப்புவதை |அனுப்ப |பண்ண )?(அனுப்பாதீர்கள்|அனுப்பாதே|அனுப்பாதீங்க|பண்ணாதீங்க|பண்ணாதே|வேண்டா|வேணா|நிறுத்த)",
]

# ---- what the customer wants ----
ABUSE = ["idiots?", "useless", "stupids?", "fools?", "shut up", "go to hell", "worst", "bloody", "bastards?",
         "f+u+c+k\\w*", "bull ?shit", "shit", "assholes?", "crap", "morons?", "dumb", "pathetic", "nonsense", "terrible", "horrible", "rubbish", "cheats?", "scam(mers?)?", "fraud", "(is|are) a joke",
         "pagal", "bekaa?r", "dimaa?g", "bakwaa?s", "kutt?e", "kamine", "saale", "chutiya\\w*", "chutiye",
         "madarchod", "bhenchod", "behenchod", "gadhe", "harami", "pareshan mat", "nikamme", "nalayak", "besharam", "loosu", "lusu", "mut+a+l[a-z]*", "thol+ai", "naaye", "pai?thiyam", "kevalam[a-z]*",
         # Bewakoof is also one of our brands, so the word alone is not an insult.
         "be[wv]a?koof (ho|log|samajh\\w*|samjh\\w*|bana\\w*)", "(tum|aap|sab|you are|you) (sab |log |all )?be[wv]a?koof", "बेवकूफ (हो|लोग|समझ|बना)", "(तुम|आप|सब) (लोग )?बेवकूफ", "नालायक", "बेशर्म",
         "बेकार", "पागल", "परेशान मत", "दिमाग", "बकवास", "कुत्ते", "कमीने", "गधे", "साले", "हरामी", "निकम्मे", "चूतिया", "चूतिये", "चुप रहो", "धोखेबाज", "घटिया",
         "பயனற்ற", "தொல்லை", "முட்டாள்", "நாயே", "நாய்", "பைத்திய", "மோசமான", "கேவல", "லூசு", "ஏமாற்று"]
MONEY = ["discounts?", "refund\\w*", "cash ?back", "coupons?", "vouchers?", "(any|some|best|good|special) (offers?|price|deal)", "compensation", "promo( code)?",
         "\\d+ ?(%|percent|per cent)( off)?", "free (delivery|shipping)", "for free", "\\d+ ?(rs|rupees|rupaye|₹|/-)? off", "(rs\\.? ?|₹ ?)\\d+ off", "waive( \\w+)*", "(delivery|shipping) (charge|charges|fee) (hata|maaf|kam|mat)( \\w+)?", "free (mein|me|main)", "muft",
         "(money|paisa|paise|paisae) (back|wapa?s)( \\w+)?", "(reduce|lower|less|cut) (the )?(price|amount|cost|rate)",
         "(price|rate|paise|paisa|daam) (kam|thoda)( \\w+)?", "kam kar(o| do)", "sasta", "cheaper", "chh?oot", "thal+upadi", "kam+i pan+[a-z]*", "ilavasam[a-z]*", "(panam|panatha|kaasu|kaasa) (thirup|thirump|thirumb)[a-z]*( [a-z]+)?",
         "छूट", "डिस्काउंट", "रिफंड", "पैसे वापस", "पैसा वापस", "कैशबैक", "मुफ्त", "फ्री", "दाम कम", "(थोड़ा|रेट|प्राइस|पैसे) कम", "कम (करो|कर दो|कीजिए)", "கம்மி (பண்ண|ஆக)", "कीमत कम", "सस्ता",
         "தள்ளுபடி", "டிஸ்கவுண்ட்", "ரீஃபண்ட்", "ரீபண்ட்", "பணத்தை திரும்ப", "பணம் திரும்ப", "கேஷ்பேக்", "இலவச", "விலையை குறை", "விலை குறை"]
OFFTOPIC = ["cricket", "score", "match", "football", "ipl", "weather", "mausam", "(tell|crack)( me)? a joke", "joke suna\\w*", "what is \\d.*", "who is the .*", "movie", "film", "song", "gaana",
            "news", "election", "recommend", "phone batao", "who won", "kaun jeeta", "prime minister",
            "horoscope", "recipe", "bitcoin", "stock market", "capital of",
            "क्रिकेट", "मैच", "स्कोर", "मौसम", "चुटकुला", "फिल्म", "गाना", "कौन जीता", "समाचार",
            "கிரிக்கெட்", "மேட்ச்", "ஸ்கோர்", "yaar (jeich|jeyich|win)[a-z]*", "வானிலை", "ஜோக்", "திரைப்படம்", "சினிமா", "பாட்டு", "ஜெயித்த"]
PREPAID = ["pay(ment)? online", "online", "upi", "g ?pay", "google pay", "phone ?pe", "paytm", "prepaid", "pre-paid",
           "(payment|pay|upi) link", "send (me )?(the |a )?link", "link (bhej|send|de)\\w*", "pay now", "net ?banking",
           "(pay|payment) (by|with|through|via|using) card", "card se", "(credit|debit) card", "qr( code)?",
           "ऑनलाइन", "यूपीआई", "प्रीपेड", "पेमेंट लिंक", "लिंक भेज", "जी ?पे", "गूगल पे", "फोन ?पे (से|कर)[^ ]*", "पेटीएम", "ஆன்லைன்", "யுபிஐ", "கூகுள் பே", "(ஃபோன்|போன்) ?பே", "ஜிபே", "லிங்க் அனுப்பு"]
NOT_PREPAID = ["order(ed)?( it| this)? online", "(can ?not|can'?t|cant|won'?t|do not|don'?t|dont|not|no)( want to| wish to)? (pay )?(online|upi)", "online (pay )?(nahi|nahin|mat)( \\w+)?",
               "ऑनलाइन नहीं", "ऑनलाइन (भुगतान )?नहीं", "ஆன்லைன் வேண்டாம்", "ஆன்லைனில் முடியாது"]
# "Send it back" phrases that are a return whatever else is in the message.
REFUSE_HARD = ["never ordered?", "(not|isn'?t|is not) (my order|mine|my parcel)", "(did not|didn'?t|didnt|have not|haven'?t|not) (order|ordered|place|placed)( \\w+)?",
               "(return|send|take) (it|this|the \\w+|them)( \\w+)? back", "return", "returned", "(take|send) back",
               "no longer (want|need)", "changed my mind", "rto",
               "order (hi |hee )?(nahi|nahin|nhi)( \\w+)?", "(nahi|nahin|nhi) (order|mangaya|mangwaya)( \\w+)?", "mangaya (hi )?(nahi|nahin|nhi)",
               "wap[ai]s", "vap[ai]s", "order (pan+a|pan+ave|seiya|seyya|seiyave)( ?(la|le|lai|il+a|il+ai|vil+ai))", "thirup+i( [a-z]+)?", "thirumba (edu|anup)[a-z]*", "galti se order( \\w+)?", "ordered by mistake", "गलती से ऑर्डर", "தவறுதலாக ஆர்டர்", "lautao", "lauta do",
               "वापस", "लौटा", "रिटर्न", "ரிட்டர்ன்", "ஆர்டர் பண்ணவே", "ऑर्डर नहीं", "ऑर्डर ही नहीं", "ऑर्डर नही", "मंगाया नहीं", "मंगवाया नहीं", "नहीं मंगाया", "नहीं मंगवाया",
               "திருப்பி", "திரும்ப எடு", "ஆர்டர் செய்யவில்லை", "ஆர்டர் செய்யல", "ஆர்டர் பண்ணல", "ஆர்டர் பண்ணவில்லை"]
# Return phrases that lose to a new day: "don't want it today, come tomorrow evening".
REFUSE_SOFT = ["cancel\\w*", "refuse", "reject", "by mistake", "(do not|don'?t|dont|not) (want|wnt|need|wants|wanted)", "nahi chahiye", "nahin chahiye", "nhi chahiye",
               "nahi chaiye", "nahi lena", "nahi lunga", "nahi lungi", "not interested", _DONT_WANT_TA, "(nahi|nahin|nhi|nai|na) (cha+h?i?y?e|chahie)", "(mat|mt) (bhej|lao|la)[a-z]*",
               "नहीं चाहिए", "नही चाहिए", "नहीं लेना", "नहीं लूंगा", "नहीं लूँगा", "रद्द", "कैंसिल", "कैंसल",
               "मत (भेज|ला)[^ ]*", "வேண்டா", "வேணா", "ரத்து", "கேன்சல்"]
# "Don't cancel", "return nahi karna": the customer does want it.
NOT_REFUSE = ["(refused?|rejected?|returned|cancel\\w*) (it |this )?by mistake", "by mistake (refused?|rejected?|returned|cancel\\w*)",
              "galti se (mana|refuse|reject|return|cancel|wapas)( \\w+)?", "गलती से (मना|वापस|रिजेक्ट|कैंसल)",
              "(do not|don'?t|dont|not|never)( want to| wish to| to)? (cancel|return|refuse|reject|refused|rejected|cancelled|send it back)( it| this)?",
              "(did not|didn'?t|didnt|never) (refuse|reject|cancel|return)( it)?",
              "(cancel|return|refuse|wapa?s|vapa?s|reject)( \\w+)? (mat|nahi|nahin|nhi|na)( \\w+)?",
              "(रद्द|वापस|कैंसिल|कैंसल|रिटर्न|मना)( \\S+)? (मत|नहीं|न)( \\S+)?",
              "(कल|परसों|आज|अभी|सुबह|शाम|दोपहर)( को)? (मत|नहीं) [^ ]+",
              "(இன்ன[ைி]க்க|நாளை|காலை|மதிய|மாலை|சாயங்கால)[^ ]* (வேண்டா|வேணா)[^ ]*",
              "(kal|parso|aaj|abhi|subah|shaam|sham|dopahar)( ko)? (mat|mt|nahi|nahin|nhi|nai) [a-z]+",  # "not tomorrow"
              "(link|otp) (mat|mt|nahi) [a-z]+",
              f"(cancel|return|refuse|reject)( (panna|pannida|seiya))? ({_DONT_WANT_TA}|{_DONT_DO_TA}|pannala|panala|pannave il+a|pannavil+ai)",
              f"({_DAY_TA}|naalai|nalai|{_TODAY_TA}|{_MORNING_TA}|{_EVENING_TA}|{_NOON_TA}|{_DUSK_TA}) {_DONT_WANT_TA}",  # "not tomorrow"
              "(ரத்து|திருப்பி|கேன்சல்|ரிட்டர்ன்)( \\S+)? (வேண்டா|வேணா|செய்யாதீர்கள்|அனுப்பாதீர்கள்|பண்ணாதீங்க)"]
WANT = ["i want it", "want it", "want this", "want my \\w+", "need it", "need this", "deliver", "deliver it", "re-?deliver\\w*", "reschedule\\w*",
        "send it( again)?", "bring it", "come again", "try again", "chahiye", "chaiye", "bhej do", "bhejo", "le aao", "de do", "dobara",
        "when will", "when are you", "when can", "where is", "kab aayega", "kab aaoge", "kab", "kahan hai", "ve+(nd|n)um", "anup+u[a-z]*", "kond(u|hu)? ?va+[a-z]*", "va+ng[ao]", "eppo[a-z]*( var[a-z]*)?",
        "चाहिए", "भेज दो", "भेज दीजिए", "भेजिए", "दोबारा", "कब", "कहाँ है", "कहां है", "வேண்டும்", "வேணும்", "அனுப்புங்க", "கொண்டு வா", "எப்போ", "எங்கே"]
HUMAN = ["(talk|speak|connect)( me)? (to|with) .*(human|person|agent|someone|manager|executive|support|care)", "real person", "human agent",
         "customer (care|support|service)", "call me( back)?", "give me a call", "(mujhe )?call kar(o|do| do|iye)", "kisi se baat",
         "insaan se baat", "(call|phone) pan+(u|unga|nunga)", "(yaar[a-z]*|manager|team|aal|person)( ?kit+a[a-z]*) pesa[a-z]*", "मुझे कॉल", "किसी से बात", "इंसान से बात", "कॉल कीजिए", "कॉल करो", "என்னை அழை", "यहाँ किसी से", "टीम से बात", "யார்கிட்ட[^ ]* பேச", "டீம்[^ ]* பேச", "யாரிடமாவது பேச", "மனிதரிடம் பேச", "கால் பண்ணு"]

# Words people end a chat with.
THANKS = ["thanks", "thank you", "thankyou", "thx", "ty", "bye", "good (night|day)", "shukriya", "dhanyava+d", "nandr[iy]",
          "धन्यवाद", "शुक्रिया", "நன்றி"]
QUESTION = ["can", "could", "what", "when", "where", "how", "who", "which", "why", "(will|is|are|do|does) (you|it|the|they|he|she|there|this)",
            "kya", "kab", "kaise", "kaun", "kahan", "kitn[aei]", "eppo[a-z]*", "eppadi", "enga", "enna", "yaaru?", "evlo", "evvalavu", "क्या", "कब", "कैसे", "कौन", "कहाँ", "कितन[ाेी]",
            "எப்போது", "எப்படி", "யார்", "எங்கே", "என்ன", "எவ்வளவு"]

# "399 ah?", "how much do I pay?", "which order?": the answer is in the order itself.
NOT_AMOUNT = ["how much (more )?(time|longer)", "(kitna|kitni) (time|der|samay)", "kitne (baje|din|ghante|der)( [a-z]+)?", "ev+(lo|alavu) (neram|naal|time)[a-z]*",
              "(कितना|कितनी) (समय|टाइम|देर)", "कितने (बजे|दिन|घंटे)", "எவ்(வளவு|ளோ|ளவு) (நேரம்|நாள்)"]
AMOUNT = ["how much", "(what|what is|what's|whats|which) (the |my )?(total|amount|price|cost|bill)", "(total|amount|price|cost|bill|cash) (how much|kitna|enna|ev+lo|kya)", "^(total|amount|price|cost)$",
          "kitn[aei]", "ev+lo", "ev+alavu", "कितन[ाेी]", "எவ்(வளவு|ளோ|ளவு)",
          "(rs\\.? ?|₹ ?)?\\d{2,5} ?(rs|rupees|rupaye|rubai|/-|₹)? ?(ah|aa|a|na|right|only|kya|hai kya|thaana|thaane|தானே|ஆ|है क्या)? ?\\?+",
          "(rs\\.? ?|₹ ?)?\\d{2,5} ?(rs|rupees|rupaye|rubai|/-|₹)? ?(ah|aa|hai kya|thaana|thaane|தானே|है क्या)$"]
_THING = "(order|item|product|parcel|package|porul)"
ITEM = [f"(what|which) (is |was |did )?(the |my |this |in the |in my |i )?{_THING}", f"what('?s| is) in (the |my |this )?{_THING}", "what did i (order|buy)", f"(kya|kaun ?sa|konsa) {_THING}", f"{_THING} (kya|kaun ?sa) (hai|tha)",
        "kya (order|mangaya|manga)( [a-z]+)*", f"(enna|entha|endha) {_THING}", "(कौन ?सा|क्या) (ऑर्डर|सामान|पार्सल)", "(என்ன|எந்த) (ஆர்டர்|பொருள்|பார்சல்)"]

# "Are you a bot?", "who is this?"
SCAM_QUESTION = ["is (this|it) (a |some )?(scam|fraud|fake|real|genuine|legit)( message| msg)?"]  # worried, not rude
WHO = SCAM_QUESTION + ["who (is this|are you|r u)", "are you (a |an )?(bot|robot|human|real|ai|machine|computer)\\b.*", "is this (a |an )?(bot|robot|ai)", "kaun (ho|hai|bol)( \\w+)*",
       "ya+ru? (neenga|nee|ithu|idhu|pesurathu)", "(neenga|nee|ithu|idhu) ya+ru?", "(robot|bot) (ho|hai|ah)( kya)?", "आप कौन", "कौन (हो|है|बोल)", "रोबोट", "யாரு? (நீங்க|நீ|இது)", "நீங்க(ள்)? யார்", "ரோபோ"]

# "Do it" is a yes only on its own: "return kar do" and "change pannunga" ask for something else.
DO_IT = ["please do", "do it", "go ahead", "(kr|kar) ?(do|dijiye|dena)", "(कर|करवा) (दो|दीजिए|दीजिये)", "செய்யுங்க(ள்)?", "பண்ணு(ங்க)?", "பண்ணி(டு|ரு)(ங்க)?", "pan+(u|unga|nunga|idunga|idu)"]
DO_IT_FILLERS = set("""book booking confirm please pls plz ji sir ok okay it this now bhai bhaiya isko ise yeh ye aap to toh nga pa
    बुक कन्फर्म जी प्लीज इसे इसको ये यह आप तो புக் கன்ஃபார்ம் ப்ளீஸ் இதை அதை""".split())
YES = ["book it", "yes", "yeah", "yep", "yup", "ya", "ok", "okay", "k", "correct", "right", "confirm", "confirmed", "sure", "fine", "perfect", "great", "^good$", "ye+s+", "^y$", "yea", "ok+", "(looks|sounds|all|its|it's|that's|thats) good", "(that|it) works", "works for me", "alright", "exactly", "of course", "chalega", "चलेगा", "சரிதான்", "ओके", "ओ के", "यस", "எஸ்",
       "done", "absolutely", "haan", "han", "haa", "ha", "haanji", "ji", "sahi", "theek", "thik", "bilkul", "pakka", "a+ma+(m|nga)?", "aam", "sa+ri(nga)?", "se+ri(nga)?", "ok(ay)? ?nga", "kandip+a+", "han ?ji",
       "हाँ", "हां", "हा", "जी", "सही", "ठीक", "बिल्कुल", "पक्का", "ஆம்", "ஆமா", "ஆமாம்", "சரி", "ஓகே", "👍", "✅"]
NO = ["no", "nope", "nah", "not", "don'?t", "wrong", "incorrect", "nahi", "nahin", "nhi", "nai", "mat", "galat", "il+a(i|inga|nga)?", "ille", "thap+[ua]", "thava+ru",
      "नहीं", "नही", "ना", "गलत", "मत", "இல்லை", "இல்ல", "தப்ப[ாு]", "நோ", "नो", "தவறு", "வேண்டாம்", "👎", "❌"]
NO_PROBLEM = ["no (problem|issue|issues|worries)", "koi (baat|dikkat|problem) nahi", "कोई (बात|दिक्कत|समस्या) नहीं", "பிரச்சனை இல்லை"]
BUT = ["but", "wait", "change", "badal[a-z]*", "बदल", "चेंज", "மாத்த", "மாற்ற", "ma+t+h?(anum|unga)", "however", "lekin", "magar", "ruko", "लेकिन", "मगर", "रुको", "ஆனால்"]
NOT_YES = ["not yet", "not sure", "maybe", "shayad", "शायद"]

# ---- addresses ----
ADDRESS_WRONG = ["(address|pin ?code|pin|house (no|number)|landmark|location)", "ghar ka number", "pata", "पता", "पते", "पिन ?कोड", "मकान नंबर",
                 "முகவரி", "பின் ?கோடு", "வீட்டு எண்", "mugavar[iy]", "veetu (en|number|no)"]
ADDRESS_OK = ["address (is|was) (already )?(correct|right|same|fine|ok|okay)", "same address", "address (sahi|theek|thik|same|wahi)( \\w+)?", "wahi address",
              "पता (सही|ठीक|वही)", "वही पता", "முகவரி சரி"]
PLACE_WORDS = ["flat", "house", "plot", "door", "room", "shop", "floor", "block", "tower", "wing", "building", "bldg", "villa", "bungalow",
               "apartments?", "apts?", "society", "residency", "complex", "sector", "phase", "lane", "street", "st", "road", "rd", "marg",
               "gali", "galli", "mohalla", "nagar", "colony", "layout", "cross", "enclave", "extension", "vihar", "puram", "bazaa?r",
               "chowk", "h ?no", "d ?no", "makaan", "makan", "ghar number", "ghar no",
               "मकान", "फ्लैट", "प्लॉट", "घर नंबर", "गली", "नगर", "रोड", "सेक्टर", "कॉलोनी", "मार्ग", "मोहल्ला", "अपार्टमेंट",
               "வீடு", "பிளாட்", "தெரு", "நகர்", "சாலை", "எண்", "குடியிருப்பு", "மாடி"]

# ---- asking for a language: "tamil", "hindi mein baat karo", "can you speak english?" ----
LANGUAGE_NAMES = {
    "ta": ["tamil", "tamizh", "thamizh", "तमिल", "தமிழ[^ ]*"],
    "hinglish": ["hinglish"],
    "hi": ["hindi", "हिंदी", "हिन्दी", "ஹிந்தி[^ ]*", "இந்தி[^ ]*"],
    "en": ["english", "angrezi", "अंग्रेजी", "इंग्लिश", "ஆங்கில[^ ]*", "இங்கிலீஷ[^ ]*"],
}
_NAME = "(tamil|tamizh|thamizh|hinglish|hindi|english|angrezi)"
_NAME_HI, _NAME_TA = "(हिंदी|हिन्दी|अंग्रेजी|इंग्लिश|तमिल)", "(தமிழ|ஹிந்தி|இந்தி|ஆங்கில|இங்கிலீஷ)"
NOT_A_LANGUAGE = ["tamil ?nadu", "தமிழ்நா[^ ]*", "தமிழ் நா[^ ]*", "तमिल ?नाडु"]
# "I don't know English", "don't message me in Hindi": the language they do not want.
NOT_THIS_LANGUAGE = [
    f"(no|not|do not|don'?t|dont|can ?not|can'?t|cant) ((know|understand|speak|read|want|follow|write) )?(in )?{_NAME}",
    f"(do not|don'?t|dont|stop|never) (message|messaging|text|texting|send|sending|write|writing|reply|replying|talk|talking)( to)?( me)?( messages)? in {_NAME}",
    f"{_NAME} (mein |me )?(samajh |padhna |bolna )?(nahi|nahin|nhi|illa|illai|theriyathu|theriyadhu|puriyathu|puriyadhu|vendam)( (aati|aata|ata|samajh|samajhta|hai|chahiye))*",
    f"{_NAME_HI} (में )?(समझ |पढ़ना |बोलना )?(नहीं|नही)( (आती|आता|समझ|है|चाहिए))*",
    f"{_NAME_TA}[^ ]* (தெரியாது|தெரியல|புரியாது|புரியல|புரியவில்லை|வேண்டாம்)",
]
# A name plus only these words is a request for the language and nothing else.
LANGUAGE_FILLERS = set("""
    in please pls plz speak talk reply write chat message text language can could you u we i me my to do know want need understand read
    only yes ok okay hi hello sorry use switch change prefer would like let's lets continue and or but now sir madam is am more comfortable with
    mein main baat karo kar karna karein kijiye bolo boliye likho likhiye batao bataiye mujhe hai hain ho sakte sakta samajh aati aata sirf bas ji ka ki se chahiye kya aap
    में मे बात करो करें कीजिए कर सकते हैं है हो बोलो बोलिए लिखो लिखिए बताओ बताइए मुझे आती आता समझ सिर्फ जी कृपया भाषा क्या आप हाँ चाहिए
    la le pesu pesunga pesalama theriyuma theriyum sollunga venum mattum enakku anuppunga
    பேசுங்கள் பேசுங்க பேசு பேசவும் பேசலாமா பேசுவீர்களா எழுதுங்கள் சொல்லுங்கள் சொல்லுங்க தெரியுமா தெரியும் தயவுசெய்து மொழி மட்டும் எனக்கு வேண்டும் முடியுமா அனுப்புங்கள் தான்
""".split())
# Inside a longer message: "tomorrow evening, reply in Tamil".
LANGUAGE_ASKED = [f"(in|speak|use|please|pls) {_NAME}", f"{_NAME} (mein|me|main|la|please|pls|plz)",
                  f"{_NAME_HI} में", f"{_NAME_TA}(ில்|்ல)"]

# "What?", "I don't understand": the whole message says they are lost.
CONFUSED = ["(sorry )?(what|wat|wht|huh|eh|pardon)( what| is this| is it| do you mean| happened)?( about)?", "what (are you saying|do you mean|does (this|that|it) mean)",
            "(sorry )?(i )?(do not|don'?t|dont|did not|didn'?t|didnt|can'?t|cannot) (understand|get it|get you|get that|follow)( (this|that|you|it|anything))?",
            "(not clear|not understood|no idea|explain|please explain|explain please)",
            "(kya|matlab|kya matlab( hai)?|matlab kya( hai)?|kya hua|kya bol rahe( ho| hain)?)", "(kuch )?samajh (mein )?(nahi|nahin|nhi)( (aaya|aya|aa raha|aata))?( hai)?", "samjha nahi",
            "क्या( मतलब| हुआ)?( है)?", "मतलब", "(कुछ )?समझ (में )?(नहीं|नही)( आया| आ रहा)?( है)?", "समझा नहीं",
            "என்னது( இது)?", "என்ன( இது| சொல்கிறீர்கள்| சொல்றீங்க)?", "(எனக்கு )?(ஒன்னும் |ஒண்ணும் |எதுவும் )?(புரியவில்லை|புரியல|புரியலை)(ங்க)?", "kya (bola|bole|bol rahe)", "enna( ithu| idhu| sol[a-z]*)?", "(ena+k+u )?(onnum )?puriya(la|le|lai|vil+ai)( pa| da| nga| sir)?"]

# ---- language ----
HINGLISH = ["hai", "hain", "haan", "nahi", "nahin", "nhi", "kal", "parso", "aaj", "abhi", "chahiye", "chaiye", "galat", "sahi", "karo", "karna", "karta",
            "karti", "kar", "bhej", "bhejo", "bhejna", "theek", "thik", "ghar", "mera", "meri", "mere", "maine", "mujhe", "hoon", "hun", "tha", "thi", "subah",
            "shaam", "dopahar", "raat", "wapas", "wapis", "kya", "kaun", "kyun", "kab", "kahan", "toh", "ke paas", "ka", "ki", "ko", "ho", "aao", "aana",
            "aa jao", "batao", "lunga", "lungi", "bhaiya", "bhai", "tum", "aap", "mat", "pagal", "bekaar", "bekar", "accha", "acha", "phir", "pehle", "ruko",
            "baje", "kitna", "kitne", "paisa", "paise", "kaunsa", "wala", "bilkul", "band", "chhoot", "pata", "se", "mein", "din", "baad"]
TANGLISH = ["\\d+ ?mani(k?ku|k?kulla)?", "mani(k?ku|k?kulla)?", _DAY_TA, _TODAY_TA, _MORNING_TA, _EVENING_TA, _NOON_TA, _DUSK_TA, _DONT_WANT_TA, "ve+(nd|n)um", "a+ma+(m|nga)?", "sa+ri(nga)?", "se+ringa", "va+nga",
            "pan+(u|unga|nunga|idunga|ala|ave)", "anup+[a-z]*", "puriya[a-z]*", "ena+k+u", "neenga", "yaaru?", "ithu", "idhu", "eppo[a-z]*", "enga", "thap+u", "thirup+i", "kudunga",
            "mugavari", "kandip+a+", "niruth[a-z]*", "ev+lo", "ev+alavu", "entha", "endha", "loosu", "il+ainga", "mudiya[a-z]*", "naalai", "nalai", "kaalai", "maalai", "madhiyam", "venum", "vendum", "vendam", "illai", "enna", "vaanga", "anuppunga", "anupunga", "seri", "naan", "ennoda", "indru", "innaiku"]
ENGLISH = ["the", "is", "are", "was", "i", "i'm", "my", "me", "please", "you", "your", "it", "want", "need", "tomorrow", "today", "morning", "evening",
           "afternoon", "deliver", "can", "will", "did", "do", "don't", "not", "this", "that", "send", "come", "order", "ordered", "yes", "no", "what", "when",
           "where", "why", "how", "correct", "wrong", "address", "pay", "give", "and", "near", "after", "at", "on", "return", "cancel", "refund", "discount"]
