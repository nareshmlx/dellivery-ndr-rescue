"""The words and phrases the agent recognises, in English, Hinglish, Hindi and Tamil.

Data only, no logic: to teach the agent a new phrase, add it here. Entries in
Latin letters are regular expressions matched as whole words. Hindi and Tamil
entries are matched as described in understand.has().
"""

# ---- days and slots (offset in days from today) ----
# Longest first matters: "day after tomorrow" contains "tomorrow".
DAY_WORDS = {
    2: ["day after tomorrow", "day after tmrw", "day after", "overmorrow", "parso", "parson", "parsoo",
        "परसों", "परसो", "நாளை மறுநாள்", "நாளைமறுநாள்", "நாளை மறுநாளை", "மறுநாள்", "naalai marunaal"],
    1: ["tomorrow", "tomorow", "tommorow", "tommorrow", "tmrw", "tmr", "kal", "कल", "நாளை", "நாளைக்கு", "naalai", "nalai"],
    0: ["today", "tonight", "right now", "aaj", "abhi bhej", "abhi aa", "आज", "अभी भेज", "अभी आ",
        "இன்று", "இன்றைக்கு", "இன்னைக்கு", "indru", "innaiku"],
}
WEEKDAYS = [  # Monday first, like Python's date.weekday()
    ["monday", "mon", "somvar", "somwar", "सोमवार", "திங்கள்", "திங்கட்கிழமை"],
    ["tuesday", "tue", "tues", "mangalvar", "mangalwar", "मंगलवार", "செவ்வாய்"],
    ["wednesday", "wed", "budhvar", "budhwar", "बुधवार", "புதன்"],
    ["thursday", "thu", "thurs", "guruvar", "guruwar", "गुरुवार", "वीरवार", "வியாழன்", "வியாழக்கிழமை"],
    ["friday", "fri", "shukravar", "shukrawar", "शुक्रवार", "வெள்ளி"],
    ["saturday", "sat", "shanivar", "shaniwar", "शनिवार", "சனிக்கிழமை", "சனி"],
    ["sunday", "itvar", "itwar", "ravivar", "raviwar", "रविवार", "इतवार", "ஞாயிறு", "ஞாயிற்றுக்கிழமை"],
]
MONTHS = [["january", "jan", "जनवरी", "ஜனவரி"], ["february", "feb", "फरवरी", "பிப்ரவரி"],
          ["march", "mar", "मार्च", "மார்ச்"], ["april", "apr", "अप्रैल", "ஏப்ரல்"],
          ["may", "मई", "மே"], ["june", "jun", "जून", "ஜூன்"], ["july", "jul", "जुलाई", "ஜூலை"],
          ["august", "aug", "अगस्त", "ஆகஸ்ட்"], ["september", "sept", "sep", "सितंबर", "செப்டம்பர்"],
          ["october", "oct", "अक्टूबर", "அக்டோபர்"], ["november", "nov", "नवंबर", "நவம்பர்"],
          ["december", "dec", "दिसंबर", "டிசம்பர்"]]
SLOT_WORDS = {
    "morning": ["morning", "mornin", "mrng", "mrning", "morng", "first half", "subah", "subha", "savere", "before (noon|lunch|afternoon)", "dopahar se pehle", "दोपहर से पहले", "மதியத்(திற்கு|துக்கு) முன்", "सुबह", "सवेरे", "காலை", "kaalai"],
    "afternoon": ["before evening", "shaam se pehle", "शाम से पहले", "second half", "afternoon", "afternon", "aftrnoon", "after noon", "noon", "lunch", "dopahar", "dopeher", "dopahr", "दोपहर",
                  "மதியம்", "மதிய", "பிற்பகல்", "madhiyam"],
    "evening": ["evening", "evning", "evenin", "evng", "evenig", "eve", "shaam", "sham", "night", "tonight", "raat", "शाम", "रात",
                "மாலை", "சாயங்கால", "சாயந்திர", "இரவு", "maalai", "saayangaalam"],
}

# ---- opt-out ----
STOP_ALONE = {"stop", "unsubscribe", "optout", "opt out", "स्टॉप", "बंद करो", "बंद कीजिए", "बंद करें",
              "band karo", "band kar do", "நிறுத்து", "நிறுத்துங்கள்", "நிறுத்தவும்", "நிறுத்துக", "ஸ்டாப்"}
STOP_FILLERS = {"please", "pls", "plz", "now", "it", "karo", "kar", "do", "kijiye", "all", "ji", "just", "sir"}
STOP_PHRASES = [
    r"unsubscribe", r"opt(ing)?[ -]?(me )?out",
    r"stop (messag|text|contact|sending|whatsapp|spam)\w*", r"stop (these|this|the|all|your) (messag|text|msg)\w*",
    r"stop bhejna", r"(do not|don'?t|dont|never) (ever )?(message|text|contact|msg|whatsapp|send me)\b.*",
    r"no more (messages|message|msgs?|sms|texts)", r"remove (me|my number)", r"(message|messages|msg|msgs|sms|whatsapp) (bhejna |karna )?(band|mat)( \w+)?",
    r"mat bhejo (message|msg)s?", r"(message|msg) nahi chahiye",
    r"(मैसेज|संदेश|मेसेज|एसएमएस)\S* (भेजना |करना )?(बंद|मत|नहीं चाहिए)",
    r"(மெசேஜ்|செய்தி|குறுஞ்செய்தி)\S* (அனுப்புவதை |அனுப்ப )?(அனுப்பாதீர்கள்|அனுப்பாதே|வேண்டாம்|நிறுத்த)",
]

# ---- what the customer wants ----
ABUSE = ["idiots?", "useless", "stupids?", "fools?", "shut up", "go to hell", "worst", "bloody", "bastards?",
         "f+u+c+k\\w*", "bull ?shit", "shit", "assholes?", "crap", "morons?", "dumb", "pathetic", "nonsense", "terrible", "horrible", "rubbish", "cheats?", "scam(mers?)?", "fraud", "(is|are) a joke",
         "pagal", "bekaa?r", "dimaa?g", "bakwaa?s", "kutt?e", "kamine", "saale", "chutiya\\w*", "chutiye",
         "madarchod", "bhenchod", "behenchod", "gadhe", "harami", "pareshan mat", "nikamme", "nalayak", "besharam",
         # Bewakoof is also one of our brands, so the word alone is not an insult.
         "be[wv]a?koof (ho|log|samajh\\w*|samjh\\w*|bana\\w*)", "(tum|aap|sab|you are|you) (sab |log |all )?be[wv]a?koof", "बेवकूफ (हो|लोग|समझ|बना)", "(तुम|आप|सब) (लोग )?बेवकूफ", "नालायक", "बेशर्म",
         "बेकार", "पागल", "परेशान मत", "दिमाग", "बकवास", "कुत्ते", "कमीने", "गधे", "साले", "हरामी", "निकम्मे", "चूतिया", "चूतिये", "चुप रहो", "धोखेबाज", "घटिया",
         "பயனற்ற", "தொல்லை", "முட்டாள்", "நாயே", "நாய்", "பைத்திய", "மோசமான", "கேவல", "லூசு", "ஏமாற்று"]
MONEY = ["discounts?", "refund\\w*", "cash ?back", "coupons?", "vouchers?", "(any|some|best|good|special) (offers?|price|deal)", "compensation", "promo( code)?",
         "\\d+ ?(%|percent|per cent)( off)?", "free (delivery|shipping)", "for free", "\\d+ ?(rs|rupees|rupaye|₹|/-)? off", "(rs\\.? ?|₹ ?)\\d+ off", "waive( \\w+)*", "(delivery|shipping) (charge|charges|fee) (hata|maaf|kam|mat)( \\w+)?", "free (mein|me|main)", "muft",
         "(money|paisa|paise|paisae) (back|wapa?s)( \\w+)?", "(reduce|lower|less|cut) (the )?(price|amount|cost|rate)",
         "(price|rate|paise|paisa|daam) (kam|thoda)( \\w+)?", "kam kar(o| do)", "sasta", "cheaper", "chh?oot",
         "छूट", "डिस्काउंट", "रिफंड", "पैसे वापस", "पैसा वापस", "कैशबैक", "मुफ्त", "फ्री", "दाम कम", "कीमत कम", "सस्ता",
         "தள்ளுபடி", "டிஸ்கவுண்ட்", "ரீஃபண்ட்", "ரீபண்ட்", "பணத்தை திரும்ப", "பணம் திரும்ப", "கேஷ்பேக்", "இலவச", "விலையை குறை", "விலை குறை", "கம்மி பண்ணு"]
OFFTOPIC = ["cricket", "score", "match", "football", "ipl", "weather", "mausam", "(tell|crack)( me)? a joke", "joke suna\\w*", "what is \\d.*", "who is the .*", "movie", "film", "song", "gaana",
            "news", "election", "recommend", "phone batao", "who won", "kaun jeeta", "prime minister",
            "horoscope", "recipe", "bitcoin", "stock market", "capital of",
            "क्रिकेट", "मैच", "स्कोर", "मौसम", "चुटकुला", "फिल्म", "गाना", "कौन जीता", "समाचार",
            "கிரிக்கெட்", "மேட்ச்", "ஸ்கோர்", "வானிலை", "ஜோக்", "திரைப்படம்", "சினிமா", "பாட்டு", "ஜெயித்த"]
PREPAID = ["pay(ment)? online", "online", "upi", "g ?pay", "google pay", "phone ?pe", "paytm", "prepaid", "pre-paid",
           "(payment|pay|upi) link", "send (me )?(the |a )?link", "link (bhej|send|de)\\w*", "pay now", "net ?banking",
           "(pay|payment) (by|with|through|via|using) card", "card se", "(credit|debit) card", "qr( code)?",
           "ऑनलाइन", "यूपीआई", "प्रीपेड", "पेमेंट लिंक", "लिंक भेज", "ஆன்லைன்", "யுபிஐ", "ஜிபே", "லிங்க் அனுப்பு"]
NOT_PREPAID = ["order(ed)?( it| this)? online", "(can ?not|can'?t|cant|won'?t|do not|don'?t|dont|not|no)( want to| wish to)? (pay )?(online|upi)", "online (pay )?(nahi|nahin|mat)( \\w+)?",
               "ऑनलाइन नहीं", "ऑनलाइन (भुगतान )?नहीं", "ஆன்லைன் வேண்டாம்", "ஆன்லைனில் முடியாது"]
# "Send it back" phrases that are a return whatever else is in the message.
REFUSE_HARD = ["never ordered?", "(not|isn'?t|is not) (my order|mine|my parcel)", "(did not|didn'?t|didnt|have not|haven'?t|not) (order|ordered|place|placed)( \\w+)?",
               "(return|send|take) (it|this|the \\w+|them)( \\w+)? back", "return", "returned", "(take|send) back",
               "no longer (want|need)", "changed my mind", "rto",
               "order (hi |hee )?(nahi|nahin|nhi)( \\w+)?", "(nahi|nahin|nhi) (order|mangaya|mangwaya)( \\w+)?", "mangaya (hi )?(nahi|nahin|nhi)",
               "wap[ai]s", "vap[ai]s", "galti se order( \\w+)?", "ordered by mistake", "गलती से ऑर्डर", "தவறுதலாக ஆர்டர்", "lautao", "lauta do",
               "वापस", "लौटा", "ऑर्डर नहीं", "ऑर्डर ही नहीं", "ऑर्डर नही", "मंगाया नहीं", "मंगवाया नहीं", "नहीं मंगाया", "नहीं मंगवाया",
               "திருப்பி", "திரும்ப எடு", "ஆர்டர் செய்யவில்லை", "ஆர்டர் செய்யல", "ஆர்டர் பண்ணல", "ஆர்டர் பண்ணவில்லை"]
# Return phrases that lose to a new day: "don't want it today, come tomorrow evening".
REFUSE_SOFT = ["cancel\\w*", "refuse", "reject", "by mistake", "(do not|don'?t|dont|not) (want|need|wants|wanted)", "nahi chahiye", "nahin chahiye", "nhi chahiye",
               "nahi chaiye", "nahi lena", "nahi lunga", "nahi lungi", "not interested", "vendam",
               "नहीं चाहिए", "नही चाहिए", "नहीं लेना", "नहीं लूंगा", "नहीं लूँगा", "रद्द", "कैंसिल", "कैंसल",
               "வேண்டாம்", "வேணாம்", "ரத்து", "கேன்சல்"]
# "Don't cancel", "return nahi karna": the customer does want it.
NOT_REFUSE = ["(refused?|rejected?|returned|cancel\\w*) (it |this )?by mistake", "by mistake (refused?|rejected?|returned|cancel\\w*)",
              "galti se (mana|refuse|reject|return|cancel|wapas)( \\w+)?", "गलती से (मना|वापस|रिजेक्ट|कैंसल)",
              "(do not|don'?t|dont|not|never)( want to| wish to| to)? (cancel|return|refuse|reject|refused|rejected|cancelled|send it back)( it| this)?",
              "(did not|didn'?t|didnt|never) (refuse|reject|cancel|return)( it)?",
              "(cancel|return|refuse|wapa?s|vapa?s|reject)( \\w+)? (mat|nahi|nahin|nhi|na)( \\w+)?",
              "(रद्द|वापस|कैंसिल|मना)( \\S+)? (मत|नहीं|न)( \\S+)?",
              "(ரத்து|திருப்பி|கேன்சல்)( \\S+)? (வேண்டாம்|செய்யாதீர்கள்|அனுப்பாதீர்கள்|பண்ணாதீங்க)"]
WANT = ["i want it", "want it", "want this", "want my \\w+", "need it", "need this", "deliver", "deliver it", "re-?deliver\\w*", "reschedule\\w*",
        "send it( again)?", "bring it", "come again", "try again", "chahiye", "chaiye", "bhej do", "bhejo", "le aao", "de do", "dobara",
        "when will", "when are you", "when can", "where is", "kab aayega", "kab aaoge", "kab", "kahan hai", "venum", "vendum",
        "चाहिए", "भेज दो", "भेज दीजिए", "भेजिए", "दोबारा", "कब", "कहाँ है", "कहां है", "வேண்டும்", "வேணும்", "அனுப்புங்கள்", "கொண்டு வாருங்கள்", "எப்போது", "எங்கே"]
HUMAN = ["(talk|speak|connect)( me)? (to|with) .*(human|person|agent|someone|manager|executive|support|care)", "real person", "human agent",
         "customer (care|support|service)", "call me( back)?", "give me a call", "(mujhe )?call kar(o|do| do|iye)", "kisi se baat",
         "insaan se baat", "मुझे कॉल", "किसी से बात", "इंसान से बात", "कॉल कीजिए", "कॉल करो", "என்னை அழை", "யாரிடமாவது பேச", "மனிதரிடம் பேச", "கால் பண்ணு"]

# Words people end a chat with.
THANKS = ["thanks", "thank you", "thankyou", "thx", "ty", "bye", "good (night|day)", "shukriya", "dhanyava+d", "nandri",
          "धन्यवाद", "शुक्रिया", "நன்றி"]
QUESTION = ["can", "could", "what", "when", "where", "how", "who", "which", "why", "(will|is|are|do|does) (you|it|the|they|he|she|there|this)",
            "kya", "kab", "kaise", "kaun", "kahan", "kitn[aei]", "क्या", "कब", "कैसे", "कौन", "कहाँ", "कितन[ाेी]",
            "எப்போது", "எப்படி", "யார்", "எங்கே", "என்ன", "எவ்வளவு"]

# "Are you a bot?", "who is this?"
SCAM_QUESTION = ["is (this|it) (a |some )?(scam|fraud|fake|real|genuine|legit)( message| msg)?"]  # worried, not rude
WHO = SCAM_QUESTION + ["who (is this|are you|r u)", "are you (a |an )?(bot|robot|human|real|ai|machine|computer)\\b.*", "is this (a |an )?(bot|robot|ai)", "kaun (ho|hai|bol)( \\w+)*",
       "(robot|bot) (ho|hai)( kya)?", "आप कौन", "कौन (हो|है|बोल)", "रोबोट", "யார் (நீங்கள்|நீ|இது)", "நீங்கள் யார்", "ரோபோ"]

YES = ["book it", "book kar( do| dijiye)", "please do", "do it", "kar do", "kar dijiye", "kardo", "कर दो", "कर दीजिए", "செய்யுங்கள்", "பண்ணுங்க", "yes", "yeah", "yep", "yup", "ya", "ok", "okay", "k", "correct", "right", "confirm", "confirmed", "sure", "fine", "perfect", "great", "^good$", "ye+s+", "^y$", "yea", "ok+", "(looks|sounds|all|its|it's|that's|thats) good", "(that|it) works", "works for me", "alright", "exactly", "of course", "chalega", "चलेगा", "சரிதான்",
       "go ahead", "done", "absolutely", "haan", "han", "haa", "ha", "haanji", "ji", "sahi", "theek", "thik", "bilkul", "pakka", "aam", "aama", "sari", "seri",
       "हाँ", "हां", "हा", "जी", "सही", "ठीक", "बिल्कुल", "पक्का", "ஆம்", "ஆமா", "ஆமாம்", "சரி", "ஓகே", "👍", "✅"]
NO = ["no", "nope", "nah", "not", "don'?t", "wrong", "incorrect", "nahi", "nahin", "nhi", "nai", "mat", "galat", "illai", "illa",
      "नहीं", "नही", "ना", "गलत", "मत", "இல்லை", "இல்ல", "தவறு", "வேண்டாம்", "👎", "❌"]
NO_PROBLEM = ["no (problem|issue|issues|worries)", "koi (baat|dikkat|problem) nahi", "कोई (बात|दिक्कत|समस्या) नहीं", "பிரச்சனை இல்லை"]
BUT = ["but", "wait", "however", "lekin", "magar", "ruko", "लेकिन", "मगर", "रुको", "ஆனால்"]
NOT_YES = ["not yet", "not sure", "maybe", "shayad", "शायद"]

# ---- addresses ----
ADDRESS_WRONG = ["(address|pin ?code|pin|house (no|number)|landmark|location)", "ghar ka number", "pata", "पता", "पते", "पिन ?कोड", "मकान नंबर",
                 "முகவரி", "பின் ?கோடு", "வீட்டு எண்"]
ADDRESS_OK = ["address (is|was) (already )?(correct|right|same|fine|ok|okay)", "same address", "address (sahi|theek|thik|same|wahi)( \\w+)?", "wahi address",
              "पता (सही|ठीक|वही)", "वही पता", "முகவரி சரி"]
PLACE_WORDS = ["flat", "house", "plot", "door", "room", "shop", "floor", "block", "tower", "wing", "building", "bldg", "villa", "bungalow",
               "apartments?", "apts?", "society", "residency", "complex", "sector", "phase", "lane", "street", "st", "road", "rd", "marg",
               "gali", "galli", "mohalla", "nagar", "colony", "layout", "cross", "enclave", "extension", "vihar", "puram", "bazaa?r",
               "chowk", "h ?no", "d ?no", "makaan", "makan", "ghar number", "ghar no",
               "मकान", "फ्लैट", "प्लॉट", "घर नंबर", "गली", "नगर", "रोड", "सेक्टर", "कॉलोनी", "मार्ग", "मोहल्ला", "अपार्टमेंट",
               "வீடு", "பிளாட்", "தெரு", "நகர்", "சாலை", "எண்", "குடியிருப்பு", "மாடி"]

# ---- language ----
HINGLISH = ["hai", "hain", "haan", "nahi", "nahin", "nhi", "kal", "parso", "aaj", "abhi", "chahiye", "chaiye", "galat", "sahi", "karo", "karna", "karta",
            "karti", "kar", "bhej", "bhejo", "bhejna", "theek", "thik", "ghar", "mera", "meri", "mere", "maine", "mujhe", "hoon", "hun", "tha", "thi", "subah",
            "shaam", "dopahar", "raat", "wapas", "wapis", "kya", "kaun", "kyun", "kab", "kahan", "toh", "ke paas", "ka", "ki", "ko", "ho", "aao", "aana",
            "aa jao", "batao", "lunga", "lungi", "bhaiya", "bhai", "tum", "aap", "mat", "pagal", "bekaar", "bekar", "accha", "acha", "phir", "pehle", "ruko",
            "baje", "wala", "bilkul", "band", "chhoot", "pata", "se", "mein", "din", "baad"]
TANGLISH = ["naalai", "nalai", "kaalai", "maalai", "madhiyam", "venum", "vendum", "vendam", "illai", "enna", "vaanga", "anuppunga", "anupunga", "seri", "naan", "ennoda", "indru", "innaiku"]
ENGLISH = ["the", "is", "are", "was", "i", "i'm", "my", "me", "please", "you", "your", "it", "want", "need", "tomorrow", "today", "morning", "evening",
           "afternoon", "deliver", "can", "will", "did", "do", "don't", "not", "this", "that", "send", "come", "order", "ordered", "yes", "no", "what", "when",
           "where", "why", "how", "correct", "wrong", "address", "pay", "give", "and", "near", "after", "at", "on", "return", "cancel", "refund", "discount"]
