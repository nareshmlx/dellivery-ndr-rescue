"""Every sentence the bot can say, in English, Hinglish, Hindi and Tamil.

The LLM never writes to customers: replies come only from this file. So the bot
can't promise a discount, and the same situation always gets the same answer.
guard() is a second check that stops a money promise if someone later edits a
template badly. The desk's own typed messages go through the same check.
"""

from __future__ import annotations

import datetime as dt

from app import words as w
from app.understand import has, normalise

LANGUAGES = ("en", "hinglish", "hi", "ta")

TEXT = {
    # ---- first message, by failure reason ----
    "greeting": {
        "en": "Hi {name}, this is Dellivery about your {brand} order ({item}).",
        "hinglish": "Namaste {name}, main Dellivery se, aapke {brand} order ({item}) ke baare mein.",
        "hi": "नमस्ते {name}, यह संदेश Dellivery से आपके {brand} ऑर्डर ({item}) के बारे में है।",
        "ta": "வணக்கம் {name}, உங்கள் {brand} ஆர்டர் ({item}) பற்றி Dellivery-இலிருந்து."},
    "greeting_formal": {
        "en": "Dear {name}, this is a message from Dellivery regarding your {brand} order ({item}).",
        "hinglish": "Priya {name}, yeh Dellivery ka message hai, aapke {brand} order ({item}) ke vishay mein.",
        "hi": "प्रिय {name}, यह Dellivery का संदेश है, आपके {brand} ऑर्डर ({item}) के विषय में।",
        "ta": "அன்புள்ள {name}, உங்கள் {brand} ஆர்டர் ({item}) தொடர்பாக Dellivery-இன் செய்தி."},
    "open_not_reachable": {
        "en": "We tried to deliver it but couldn't reach you. Do you still want it? If yes, which day and time suits you: morning, afternoon or evening?",
        "hinglish": "Hum deliver karne aaye the par aapse baat nahi ho paayi. Kya aapko order chahiye? Agar haan, toh kaunsa din aur time theek rahega: subah, dopahar ya shaam?",
        "hi": "हम डिलीवरी के लिए आए थे, पर आपसे संपर्क नहीं हो पाया। क्या आपको ऑर्डर चाहिए? अगर हाँ, तो कौन सा दिन और समय ठीक रहेगा: सुबह, दोपहर या शाम?",
        "ta": "டெலிவரி செய்ய வந்தோம், ஆனால் உங்களைத் தொடர்பு கொள்ள முடியவில்லை. ஆர்டர் வேண்டுமா? வேண்டுமென்றால் எந்த நாள், எந்த நேரம் வசதி: காலை, மதியம் அல்லது மாலை?"},
    "open_future_delivery": {
        "en": "You asked us to come later. Which day and time suits you: morning, afternoon or evening?",
        "hinglish": "Aapne baad mein aane ko kaha tha. Kaunsa din aur time theek rahega: subah, dopahar ya shaam?",
        "hi": "आपने बाद में आने को कहा था। कौन सा दिन और समय ठीक रहेगा: सुबह, दोपहर या शाम?",
        "ta": "பிறகு வரச் சொன்னீர்கள். எந்த நாள், எந்த நேரம் வசதி: காலை, மதியம் அல்லது மாலை?"},
    "open_address": {
        "en": "We couldn't deliver it because of a problem with the address. Please send the full address: {missing}.",
        "hinglish": "Address mein dikkat ki wajah se delivery nahi ho paayi. Please poora address bhejiye: {missing}.",
        "hi": "पते में दिक्कत की वजह से डिलीवरी नहीं हो पाई। कृपया पूरा पता भेजिए: {missing}।",
        "ta": "முகவரியில் சிக்கல் இருந்ததால் டெலிவரி செய்ய முடியவில்லை. முழு முகவரியை அனுப்புங்கள்: {missing}."},
    "open_cod": {
        "en": "The cash wasn't ready when we came. Would you like to pay online instead, or should we come again when the cash is ready? If so, which day and time?",
        "hinglish": "Jab hum aaye tab cash ready nahi tha. Kya aap online pay karna chahenge, ya cash ready hone par hum dobara aayein? Agar haan, toh kis din aur kis time?",
        "hi": "जब हम आए तब नकद तैयार नहीं था। क्या आप ऑनलाइन भुगतान करना चाहेंगे, या नकद तैयार होने पर हम दोबारा आएँ? अगर हाँ, तो किस दिन और किस समय?",
        "ta": "நாங்கள் வந்தபோது பணம் தயாராக இல்லை. ஆன்லைனில் செலுத்த விரும்புகிறீர்களா, அல்லது பணம் தயாரானதும் மீண்டும் வரட்டுமா? அப்படியென்றால் எந்த நாள், எந்த நேரம்?"},
    "open_refused": {
        "en": "Our courier noted that the order was refused. Should we deliver it again, or send it back to the seller?",
        "hinglish": "Courier ne likha hai ki order lene se mana kiya gaya. Hum dobara deliver karein, ya seller ko wapas bhej dein?",
        "hi": "कूरियर ने लिखा है कि ऑर्डर लेने से मना किया गया। हम दोबारा डिलीवर करें, या विक्रेता को वापस भेज दें?",
        "ta": "ஆர்டர் மறுக்கப்பட்டதாக கூரியர் குறிப்பிட்டுள்ளார். மீண்டும் டெலிவரி செய்யவா, அல்லது விற்பனையாளருக்குத் திருப்பி அனுப்பவா?"},
    "stop_hint": {
        "en": "Reply STOP to get no more messages.",
        "hinglish": "Aur messages nahi chahiye toh STOP likhiye.",
        "hi": "और संदेश नहीं चाहिए तो STOP लिखें।",
        "ta": "மேலும் செய்திகள் வேண்டாமெனில் STOP என்று அனுப்பவும்."},
    # ---- questions ----
    "ask_day_slot": {
        "en": "Which day should we come, and at what time: morning, afternoon or evening?",
        "hinglish": "Hum kis din aayein, aur kis time: subah, dopahar ya shaam?",
        "hi": "हम किस दिन आएँ, और किस समय: सुबह, दोपहर या शाम?",
        "ta": "எந்த நாள் வர வேண்டும், எந்த நேரம்: காலை, மதியம் அல்லது மாலை?"},
    "ask_slot": {
        "en": "{day}: what time suits you, morning, afternoon or evening?",
        "hinglish": "{day}: kaunsa time theek rahega, subah, dopahar ya shaam?",
        "hi": "{day}: कौन सा समय ठीक रहेगा, सुबह, दोपहर या शाम?",
        "ta": "{day}: எந்த நேரம் வசதி, காலை, மதியம் அல்லது மாலை?"},
    "ask_day": {
        "en": "Which day should we come in the {slot}? We can come from today up to 3 days ahead, except Sunday.",
        "hinglish": "{slot} mein kis din aayein? Aaj se 3 din aage tak aa sakte hain, Sunday chhodkar.",
        "hi": "{slot} में किस दिन आएँ? हम आज से 3 दिन आगे तक आ सकते हैं, रविवार छोड़कर।",
        "ta": "{slot} எந்த நாள் வர வேண்டும்? இன்று முதல் 3 நாட்களுக்குள் வரலாம், ஞாயிறு தவிர."},
    "ask_address": {
        "en": "Please send this to complete the address: {missing}.",
        "hinglish": "Address poora karne ke liye yeh bhejiye: {missing}.",
        "hi": "पता पूरा करने के लिए यह भेजिए: {missing}।",
        "ta": "முகவரியை முடிக்க இதை அனுப்புங்கள்: {missing}."},
    "bad_pincode": {
        "en": "{pin} is not a valid pincode. A pincode has 6 digits. Please send the correct pincode.",
        "hinglish": "{pin} sahi pincode nahi hai. Pincode 6 digit ka hota hai. Please sahi pincode bhejiye.",
        "hi": "{pin} सही पिनकोड नहीं है। पिनकोड 6 अंकों का होता है। कृपया सही पिनकोड भेजिए।",
        "ta": "{pin} சரியான பின்கோடு அல்ல. பின்கோடு 6 இலக்கங்கள் கொண்டது. சரியான பின்கோடை அனுப்புங்கள்."},
    "pincode_not_served": {
        "en": "We don't deliver to pincode {pin}. Please check it and send the correct pincode.",
        "hinglish": "Pincode {pin} par hum deliver nahi karte. Please check karke sahi pincode bhejiye.",
        "hi": "पिनकोड {pin} पर हम डिलीवरी नहीं करते। कृपया जाँचकर सही पिनकोड भेजिए।",
        "ta": "பின்கோடு {pin}-க்கு நாங்கள் டெலிவரி செய்வதில்லை. சரிபார்த்து சரியான பின்கோடை அனுப்புங்கள்."},
    "ask_pay_or_slot": {
        "en": "Would you like to pay online, or should we come again to collect cash? If cash, which day and time?",
        "hinglish": "Aap online pay karenge, ya hum cash lene dobara aayein? Agar cash, toh kis din aur kis time?",
        "hi": "आप ऑनलाइन भुगतान करेंगे, या हम नकद लेने दोबारा आएँ? अगर नकद, तो किस दिन और किस समय?",
        "ta": "ஆன்லைனில் செலுத்துகிறீர்களா, அல்லது பணம் பெற மீண்டும் வரட்டுமா? பணம் என்றால் எந்த நாள், எந்த நேரம்?"},
    "ask_deliver_or_return": {
        "en": "Should we deliver it again, or send it back? If deliver, please tell me the day and time.",
        "hinglish": "Hum dobara deliver karein, ya wapas bhej dein? Agar deliver, toh din aur time bataiye.",
        "hi": "हम दोबारा डिलीवर करें, या वापस भेज दें? अगर डिलीवर, तो दिन और समय बताइए।",
        "ta": "மீண்டும் டெலிவரி செய்யவா, அல்லது திருப்பி அனுப்பவா? டெலிவரி என்றால் நாளும் நேரமும் சொல்லுங்கள்."},
    # ---- why we offer another day ----
    "note_sunday": {
        "en": "We don't deliver on Sundays.", "hinglish": "Sunday ko delivery nahi hoti.",
        "hi": "रविवार को डिलीवरी नहीं होती।", "ta": "ஞாயிற்றுக்கிழமை டெலிவரி இல்லை."},
    "note_too_far": {
        "en": "We can only book up to 3 days ahead.", "hinglish": "Hum sirf 3 din aage tak book kar sakte hain.",
        "hi": "हम केवल 3 दिन आगे तक बुक कर सकते हैं।", "ta": "3 நாட்களுக்குள் மட்டுமே பதிவு செய்ய முடியும்."},
    "note_past": {
        "en": "That day has already passed.", "hinglish": "Woh din nikal chuka hai.",
        "hi": "वह दिन निकल चुका है।", "ta": "அந்த நாள் கடந்துவிட்டது."},
    "note_slot_over": {
        "en": "That time is over for today.", "hinglish": "Aaj ka woh time nikal chuka hai.",
        "hi": "आज का वह समय निकल चुका है।", "ta": "இன்றைக்கான அந்த நேரம் முடிந்துவிட்டது."},
    # ---- read-back: nothing is written to the TMS until the customer says yes ----
    "read_reattempt": {
        "en": "We will deliver on {day}, in the {slot}.", "hinglish": "Hum {day} ko {slot} mein deliver karenge.",
        "hi": "हम {day} को {slot} में डिलीवर करेंगे।", "ta": "{day}, {slot} டெலிவரி செய்வோம்."},
    "read_address": {
        "en": "New address: {line1}, landmark {landmark}, {city}, {pincode}.",
        "hinglish": "Naya address: {line1}, landmark {landmark}, {city}, {pincode}.",
        "hi": "नया पता: {line1}, लैंडमार्क {landmark}, {city}, {pincode}।",
        "ta": "புதிய முகவரி: {line1}, அடையாளம் {landmark}, {city}, {pincode}."},
    "read_same_address": {
        "en": "Address: {line1}, {city}, {pincode}.", "hinglish": "Address: {line1}, {city}, {pincode}.",
        "hi": "पता: {line1}, {city}, {pincode}।", "ta": "முகவரி: {line1}, {city}, {pincode}."},
    "read_prepaid": {
        "en": "We will switch your order to online payment and Dellivery will send you a payment link.",
        "hinglish": "Hum aapka order online payment par badal denge aur Dellivery aapko payment link bhejega.",
        "hi": "हम आपका ऑर्डर ऑनलाइन भुगतान पर बदल देंगे और Dellivery आपको भुगतान लिंक भेजेगा।",
        "ta": "உங்கள் ஆர்டரை ஆன்லைன் கட்டணத்திற்கு மாற்றுவோம்; Dellivery கட்டண லிங்கை அனுப்பும்."},
    "read_rto": {
        "en": "We will cancel the delivery and send the order back to the seller.",
        "hinglish": "Hum delivery cancel karke order seller ko wapas bhej denge.",
        "hi": "हम डिलीवरी रद्द करके ऑर्डर विक्रेता को वापस भेज देंगे।",
        "ta": "டெலிவரியை ரத்து செய்து ஆர்டரை விற்பனையாளருக்குத் திருப்பி அனுப்புவோம்."},
    "confirm": {
        "en": "Is that correct? Reply YES to confirm.", "hinglish": "Kya yeh sahi hai? Confirm karne ke liye HAAN likhiye.",
        "hi": "क्या यह सही है? पक्का करने के लिए हाँ लिखें।", "ta": "இது சரியா? உறுதி செய்ய ஆம் என்று அனுப்புங்கள்."},
    # ---- done: sent only after the TMS confirmed the write ----
    "done_reattempt": {
        "en": "Done. Your delivery is booked for {day}, in the {slot}.", "hinglish": "Ho gaya. Aapki delivery {day} ko {slot} mein book ho gayi hai.",
        "hi": "हो गया। आपकी डिलीवरी {day} को {slot} में बुक हो गई है।", "ta": "முடிந்தது. உங்கள் டெலிவரி {day}, {slot} பதிவு செய்யப்பட்டது."},
    "done_address": {
        "en": "Done. Your address is updated, and the courier will use it for the next attempt.",
        "hinglish": "Ho gaya. Aapka address update ho gaya hai, courier agli baar isi par aayega.",
        "hi": "हो गया। आपका पता अपडेट हो गया है, कूरियर अगली बार इसी पर आएगा।",
        "ta": "முடிந்தது. உங்கள் முகவரி புதுப்பிக்கப்பட்டது; கூரியர் அடுத்த முறை இங்கே வருவார்."},
    "done_prepaid": {
        "en": "Done. Your order is switched to online payment. The payment link comes from Dellivery.",
        "hinglish": "Ho gaya. Aapka order online payment par badal gaya hai. Payment link Dellivery se aayega.",
        "hi": "हो गया। आपका ऑर्डर ऑनलाइन भुगतान पर बदल गया है। भुगतान लिंक Dellivery से आएगा।",
        "ta": "முடிந்தது. உங்கள் ஆர்டர் ஆன்லைன் கட்டணத்திற்கு மாற்றப்பட்டது. கட்டண லிங்க் Dellivery-இலிருந்து வரும்."},
    "offer_day": {
        "en": "If you want a particular day, tell me the day and time.", "hinglish": "Agar koi khaas din chahiye, toh din aur time bataiye.",
        "hi": "अगर कोई खास दिन चाहिए, तो दिन और समय बताइए।", "ta": "குறிப்பிட்ட நாள் வேண்டுமென்றால், நாளும் நேரமும் சொல்லுங்கள்."},
    "done_rto": {
        "en": "Done. The order will go back to the seller. You don't need to do anything else.",
        "hinglish": "Ho gaya. Order seller ko wapas chala jaayega. Aapko aur kuch nahi karna hai.",
        "hi": "हो गया। ऑर्डर विक्रेता को वापस चला जाएगा। आपको और कुछ नहीं करना है।",
        "ta": "முடிந்தது. ஆர்டர் விற்பனையாளருக்குத் திரும்பிச் செல்லும். நீங்கள் வேறு எதுவும் செய்ய வேண்டாம்."},
    "all_set": {
        "en": "You're all set. Thank you!", "hinglish": "Sab ho gaya hai. Dhanyavaad!",
        "hi": "सब हो गया है। धन्यवाद!", "ta": "எல்லாம் முடிந்தது. நன்றி!"},
    # ---- special situations ----
    "no_promise": {
        "en": "I can't change the price or the payment terms. I can deliver it again on a day that suits you, or send it back.",
        "hinglish": "Price ya payment ki sharten badli nahi ja sakti. Aapke bataye din dobara deliver ho sakta hai, ya wapas bheja ja sakta hai.",
        "hi": "कीमत या भुगतान की शर्तें बदली नहीं जा सकतीं। आपके बताए दिन दोबारा डिलीवरी हो सकती है, या ऑर्डर वापस भेजा जा सकता है।",
        "ta": "விலையையோ கட்டண விதிகளையோ மாற்ற முடியாது. உங்களுக்கு வசதியான நாளில் மீண்டும் டெலிவரி செய்யலாம், அல்லது திருப்பி அனுப்பலாம்."},
    "offtopic": {
        "en": "I can only help with your {brand} delivery.", "hinglish": "Is chat par sirf aapki {brand} delivery mein madad mil sakti hai.",
        "hi": "इस चैट पर केवल आपकी {brand} डिलीवरी में मदद मिल सकती है।", "ta": "உங்கள் {brand} டெலிவரி பற்றி மட்டுமே உதவ முடியும்."},
    "close": {
        "en": "Sorry for the trouble. We'll stop here. If you need help with this order, please contact {desk}.",
        "hinglish": "Pareshani ke liye maaf kijiye. Hum yahin rukte hain. Is order mein madad chahiye toh sampark karein: {desk}.",
        "hi": "परेशानी के लिए क्षमा करें। हम यहीं रुकते हैं। इस ऑर्डर में मदद चाहिए तो संपर्क करें: {desk}।",
        "ta": "சிரமத்திற்கு மன்னிக்கவும். இத்துடன் நிறுத்திக்கொள்கிறோம். இந்த ஆர்டருக்கு உதவி தேவைப்பட்டால் தொடர்பு கொள்ளுங்கள்: {desk}."},
    "opted_out": {
        "en": "You're unsubscribed. We won't message you again.", "hinglish": "Aap unsubscribe ho gaye hain. Hum aapko dobara message nahi karenge.",
        "hi": "आपको अनसब्सक्राइब कर दिया गया है। हम आपको दोबारा संदेश नहीं भेजेंगे।", "ta": "நீங்கள் விலக்கப்பட்டீர்கள். இனி உங்களுக்குச் செய்தி அனுப்ப மாட்டோம்."},
    "reminder": {
        "en": "A quick reminder about your {brand} order: it's still waiting for your reply.",
        "hinglish": "Aapke {brand} order ke baare mein ek reminder: aapke jawab ka intezaar hai.",
        "hi": "आपके {brand} ऑर्डर के बारे में एक रिमाइंडर: आपके जवाब का इंतज़ार है।",
        "ta": "உங்கள் {brand} ஆர்டர் பற்றி ஒரு நினைவூட்டல்: உங்கள் பதிலுக்காகக் காத்திருக்கிறோம்."},
    "handoff": {
        "en": "Our team will look at this and get back to you.", "hinglish": "Hamari team isse dekhegi aur aapse baat karegi.",
        "hi": "हमारी टीम इसे देखेगी और आपसे संपर्क करेगी।", "ta": "எங்கள் குழு இதைப் பார்த்து உங்களைத் தொடர்பு கொள்ளும்."},
    "clarify": {
        "en": "Sorry, I didn't understand that.", "hinglish": "Maaf kijiye, baat samajh nahi aayi.",
        "hi": "माफ़ कीजिए, बात समझ नहीं आई।", "ta": "மன்னிக்கவும், புரியவில்லை."},
}

MISSING = {
    "line1": {"en": "house number and street", "hinglish": "ghar ka number aur gali", "hi": "मकान नंबर और गली", "ta": "வீட்டு எண், தெரு"},
    "landmark": {"en": "a landmark nearby", "hinglish": "paas ka landmark", "hi": "पास का लैंडमार्क", "ta": "அருகிலுள்ள அடையாளம்"},
    "pincode": {"en": "the 6-digit pincode", "hinglish": "6 digit ka pincode", "hi": "6 अंकों का पिनकोड", "ta": "6 இலக்க பின்கோடு"},
}
SLOTS = {
    "morning": {"en": "morning", "hinglish": "subah", "hi": "सुबह", "ta": "காலை"},
    "afternoon": {"en": "afternoon", "hinglish": "dopahar", "hi": "दोपहर", "ta": "மதியம்"},
    "evening": {"en": "evening", "hinglish": "shaam", "hi": "शाम", "ta": "மாலை"},
}
DAYS = {
    "en": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"],
    "hi": ["सोमवार", "मंगलवार", "बुधवार", "गुरुवार", "शुक्रवार", "शनिवार", "रविवार"],
    "ta": ["திங்கள்", "செவ்வாய்", "புதன்", "வியாழன்", "வெள்ளி", "சனி", "ஞாயிறு"],
}
MONTHS = {
    "en": ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"],
    "hi": ["जनवरी", "फरवरी", "मार्च", "अप्रैल", "मई", "जून", "जुलाई", "अगस्त", "सितंबर", "अक्टूबर", "नवंबर", "दिसंबर"],
    "ta": ["ஜனவரி", "பிப்ரவரி", "மார்ச்", "ஏப்ரல்", "மே", "ஜூன்", "ஜூலை", "ஆகஸ்ட்", "செப்டம்பர்", "அக்டோபர்", "நவம்பர்", "டிசம்பர்"],
}


def say(key: str, lang: str, **values) -> str:
    return TEXT[key][lang].format(**values)


def say_day(day: dt.date, lang: str) -> str:
    names = lang if lang in DAYS else "en"
    return f"{DAYS[names][day.weekday()]}, {day.day} {MONTHS[names][day.month - 1]}"


def say_missing(parts: list, lang: str) -> str:
    return ", ".join(MISSING[p][lang] for p in parts)


def promises_money(text: str) -> bool:
    """True if a message mentions a discount, refund, cashback, free delivery or "% off"."""
    return has(normalise(text), w.MONEY)
