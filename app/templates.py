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
    "greeting": {
        "en": "Hi {name}! 👋 I'm Dellivery's delivery assistant, messaging about your {brand} order ({item}).",
        "hinglish": 'Hi {name}! 👋 Main Dellivery ka delivery assistant hoon. Aapke {brand} order ({item}) ke liye message kiya hai.',
        "hi": 'नमस्ते {name} जी! 👋 मैं Dellivery का डिलीवरी असिस्टेंट हूँ। आपके {brand} ऑर्डर ({item}) के लिए मैसेज किया है।',
        "ta": 'வணக்கம் {name}! 👋 நான் Dellivery-ஓட டெலிவரி அசிஸ்டன்ட். உங்க {brand} ஆர்டர் ({item}) பத்தி மெசேஜ் பண்றேன்.',
    },
    "greeting_formal": {
        "en": "Hello {name}, I'm Dellivery's delivery assistant, writing about your {brand} order ({item}).",
        "hinglish": 'Namaste {name} ji, main Dellivery ka delivery assistant hoon. Aapke {brand} order ({item}) ke baare mein message kar raha hoon.',
        "hi": 'नमस्ते {name} जी, मैं Dellivery का डिलीवरी असिस्टेंट हूँ। आपके {brand} ऑर्डर ({item}) के बारे में मैसेज कर रहा हूँ।',
        "ta": 'வணக்கம் {name}, நான் Dellivery டெலிவரி அசிஸ்டன்ட். உங்கள் {brand} ஆர்டர் ({item}) பற்றி மெசேஜ் பண்றேன்.',
    },
    "open_not_reachable": {
        "en": 'Our courier came by but couldn\'t reach you. Do you still want it? If yes, just tell me when to come, like "tomorrow evening".',
        "hinglish": 'Courier aaya tha, par aapse baat nahi ho paayi. Order chahiye na? Bas bata dijiye kab aayein, jaise "kal shaam".',
        "hi": 'कूरियर आया था, पर आपसे बात नहीं हो पाई। ऑर्डर चाहिए ना? बस बता दीजिए कब आएँ, जैसे "कल शाम"।',
        "ta": 'கூரியர் வந்தாரு, ஆனா உங்கள ரீச் பண்ண முடியல. ஆர்டர் வேணுமா? எப்போ வரலாம்னு சொல்லுங்க, "நாளைக்கு சாயங்காலம்" மாதிரி.',
    },
    "open_future_delivery": {
        "en": 'You\'d asked us to come another time. When works for you? Something like "tomorrow evening" is fine.',
        "hinglish": 'Aapne baad mein aane ko kaha tha. Kab aayein? Bas "kal shaam" jaisa kuch likh dijiye.',
        "hi": 'आपने बाद में आने को कहा था। कब आएँ? बस "कल शाम" जैसा कुछ लिख दीजिए।',
        "ta": 'அப்புறம் வரச் சொல்லியிருந்தீங்க. எப்போ வரலாம்? "நாளைக்கு சாயங்காலம்" மாதிரி சொன்னா போதும்.',
    },
    "open_address": {
        "en": "Our courier couldn't find your place. Can you send me the full address? I need {missing}.",
        "hinglish": 'Courier ko aapka ghar nahi mila. Poora address bhej denge? Mujhe yeh chahiye: {missing}.',
        "hi": 'कूरियर को आपका घर नहीं मिला। पूरा एड्रेस भेज देंगे? मुझे ये चाहिए: {missing}।',
        "ta": 'கூரியருக்கு உங்க வீட்டைக் கண்டுபிடிக்க முடியல. முழு அட்ரஸ் அனுப்புறீங்களா? எனக்கு இது வேணும்: {missing}.',
    },
    "open_cod": {
        "en": "Looks like the cash wasn't ready when we came, no problem. Would you like to pay online, or should we come again for cash? If cash, tell me when.",
        "hinglish": 'Jab hum aaye tab cash ready nahi tha, koi baat nahi. Online pay karenge, ya cash ke liye phir aayein? Cash ho toh bata dijiye kab.',
        "hi": 'जब हम आए तब कैश रेडी नहीं था, कोई बात नहीं। ऑनलाइन पे करेंगे, या कैश के लिए फिर आएँ? कैश हो तो बता दीजिए कब।',
        "ta": 'நாங்க வந்தப்போ கேஷ் ரெடியா இல்ல, பரவாயில்ல. ஆன்லைன்ல பே பண்றீங்களா, இல்ல கேஷ் வாங்க மறுபடியும் வரவா? கேஷ்னா எப்போ வரலாம்னு சொல்லுங்க.',
    },
    "open_refused": {
        "en": "Our courier said the order wasn't taken. Should we bring it again, or send it back?",
        "hinglish": 'Courier ne bataya ki order liya nahi gaya. Phir se le aayein, ya wapas bhej dein?',
        "hi": 'कूरियर ने बताया कि ऑर्डर लिया नहीं गया। फिर से ले आएँ, या वापस भेज दें?',
        "ta": 'ஆர்டர் வாங்கலன்னு கூரியர் சொன்னாரு. மறுபடியும் கொண்டு வரவா, இல்ல திருப்பி அனுப்பிடவா?',
    },
    "stop_hint": {
        "en": "(Don't want these messages? Just reply STOP.)",
        "hinglish": '(Yeh messages nahi chahiye? Bas STOP likh dijiye.)',
        "hi": '(ये मैसेज नहीं चाहिए? बस STOP लिख दीजिए।)',
        "ta": '(இந்த மெசேஜ் வேண்டாமா? STOP-னு அனுப்புங்க.)',
    },
    "ask_day_slot": {
        "en": 'So, when should we come? Tell me the day, and morning, afternoon or evening.',
        "hinglish": 'Toh kab aayein? Din bata dijiye, aur subah, dopahar ya shaam.',
        "hi": 'तो कब आएँ? दिन बता दीजिए, और सुबह, दोपहर या शाम।',
        "ta": 'எப்போ வரலாம்? எந்த நாள்னு சொல்லுங்க. காலையா, மதியமா, சாயங்காலமா?',
    },
    "ask_slot": {
        "en": 'Okay, {day}. Morning, afternoon or evening?',
        "hinglish": 'Theek hai, {day}. Subah, dopahar ya shaam?',
        "hi": 'ठीक है, {day}। सुबह, दोपहर या शाम?',
        "ta": 'ஓகே, {day}. காலையா, மதியமா, சாயங்காலமா?',
    },
    "ask_day": {
        "en": 'Okay, {slot}. Which day? I can do any day from today up to 3 days ahead, except Sunday.',
        "hinglish": 'Theek hai, {slot}. Kaunse din? Aaj se 3 din aage tak aa sakte hain, bas Sunday nahi.',
        "hi": 'ठीक है, {slot}। कौन से दिन? आज से 3 दिन आगे तक आ सकते हैं, बस संडे नहीं।',
        "ta": 'ஓகே, {slot}. எந்த நாள்? இன்னைக்குல இருந்து 3 நாளுக்குள்ள வரலாம், ஞாயிறு மட்டும் இல்ல.',
    },
    "ask_address": {
        "en": 'Thanks! I just need {missing}.',
        "hinglish": 'Thank you! Bas yeh aur chahiye: {missing}.',
        "hi": 'थैंक यू! बस ये और चाहिए: {missing}।',
        "ta": 'தேங்க்ஸ்! இன்னும் இது மட்டும் வேணும்: {missing}.',
    },
    "bad_pincode": {
        "en": "Hmm, {pin} doesn't look right. A pincode has 6 digits. Can you check it and send it again?",
        "hinglish": 'Hmm, {pin} sahi nahi lag raha. Pincode 6 digit ka hota hai. Ek baar dekhkar phir bhejenge?',
        "hi": '{pin} सही नहीं लग रहा। पिनकोड में 6 नंबर होते हैं। एक बार देखकर फिर भेजेंगे?',
        "ta": 'ம்ம், {pin} சரியா தெரியல. பின்கோடுல 6 நம்பர் இருக்கும். ஒரு தடவை பாத்துட்டு மறுபடியும் அனுப்புறீங்களா?',
    },
    "pincode_not_served": {
        "en": "We don't deliver to {pin}, sorry. Can you check the pincode once?",
        "hinglish": 'Sorry, {pin} par hum deliver nahi karte. Pincode ek baar check karenge?',
        "hi": 'सॉरी, {pin} पर हम डिलीवरी नहीं करते। पिनकोड एक बार चेक करेंगे?',
        "ta": 'சாரி, {pin}-க்கு நாங்க டெலிவரி பண்றதில்ல. பின்கோடை ஒரு தடவை செக் பண்றீங்களா?',
    },
    "ask_pay_or_slot": {
        "en": 'Would you like to pay online, or give cash when we come? If cash, tell me when to come.',
        "hinglish": 'Online pay karenge, ya hum aayein tab cash denge? Cash ho toh bata dijiye kab aayein.',
        "hi": 'ऑनलाइन पे करेंगे, या हम आएँ तब कैश देंगे? कैश हो तो बता दीजिए कब आएँ।',
        "ta": 'ஆன்லைன்ல பே பண்றீங்களா, இல்ல நாங்க வரும்போது கேஷ் தர்றீங்களா? கேஷ்னா எப்போ வரலாம்?',
    },
    "ask_deliver_or_return": {
        "en": 'Should we bring it again, or send it back? If you want it, tell me when to come.',
        "hinglish": 'Phir se le aayein, ya wapas bhej dein? Chahiye toh bata dijiye kab aayein.',
        "hi": 'फिर से ले आएँ, या वापस भेज दें? चाहिए तो बता दीजिए कब आएँ।',
        "ta": 'மறுபடியும் கொண்டு வரவா, இல்ல திருப்பி அனுப்பிடவா? வேணும்னா எப்போ வரலாம்னு சொல்லுங்க.',
    },
    "note_sunday": {
        "en": "Sorry, we don't deliver on Sundays.",
        "hinglish": 'Sorry, Sunday ko delivery nahi hoti.',
        "hi": 'सॉरी, संडे को डिलीवरी नहीं होती।',
        "ta": 'சாரி, ஞாயித்துக்கிழமை டெலிவரி இல்ல.',
    },
    "note_too_far": {
        "en": 'Sorry, I can only book up to 3 days ahead.',
        "hinglish": 'Sorry, main sirf 3 din aage tak book kar sakta hoon.',
        "hi": 'सॉरी, सिर्फ़ 3 दिन आगे तक ही बुक होता है।',
        "ta": 'சாரி, 3 நாளுக்குள்ள தான் புக் பண்ண முடியும்.',
    },
    "note_past": {
        "en": 'That day has already gone by.',
        "hinglish": 'Woh din toh nikal gaya.',
        "hi": 'वो दिन तो निकल गया।',
        "ta": 'அந்த நாள் முடிஞ்சிடுச்சு.',
    },
    "note_slot_over": {
        "en": 'That time has already passed for today.',
        "hinglish": 'Aaj ka woh time toh nikal gaya.',
        "hi": 'आज का वो टाइम तो निकल गया।',
        "ta": 'இன்னைக்கு அந்த டைம் முடிஞ்சிடுச்சு.',
    },
    "read_reattempt": {
        "en": "Got it. We'll come {when}.",
        "hinglish": 'Theek hai. Hum {when} aayenge.',
        "hi": 'ठीक है। हम {when} आएँगे।',
        "ta": 'ஓகே, {when} வர்றோம்.',
    },
    "read_moved": {
        "en": 'The closest I can do is {when}.',
        "hinglish": 'Uske sabse paas {when} aa sakte hain.',
        "hi": 'उसके सबसे पास {when} आ सकते हैं।',
        "ta": 'அதுக்குப் பக்கத்துல {when} வர முடியும்.',
    },
    "read_address": {
        "en": "Thanks! Here's what I have:\n{line1}\nLandmark: {landmark}\n{city} {pincode}",
        "hinglish": 'Thank you! Maine yeh likha hai:\n{line1}\nLandmark: {landmark}\n{city} {pincode}',
        "hi": 'थैंक यू! मैंने ये लिखा है:\n{line1}\nलैंडमार्क: {landmark}\n{city} {pincode}',
        "ta": 'தேங்க்ஸ்! நான் எழுதிக்கிட்டது:\n{line1}\nலேண்ட்மார்க்: {landmark}\n{city} {pincode}',
    },
    "read_same_address": {
        "en": 'I have this address: {line1}, {city} {pincode}.',
        "hinglish": 'Mere paas yeh address hai: {line1}, {city} {pincode}.',
        "hi": 'मेरे पास ये एड्रेस है: {line1}, {city} {pincode}।',
        "ta": 'எங்ககிட்ட இருக்குற அட்ரஸ்: {line1}, {city} {pincode}.',
    },
    "read_prepaid": {
        "en": "Sure, you can pay online. I'll switch your order, and Dellivery will send you a payment link.",
        "hinglish": 'Haan ji, online pay kar sakte hain. Main order change kar deta hoon, aur Dellivery aapko payment link bhej dega.',
        "hi": 'हाँ जी, ऑनलाइन पे कर सकते हैं। मैं ऑर्डर चेंज कर देता हूँ, और Dellivery आपको पेमेंट लिंक भेज देगा।',
        "ta": 'கண்டிப்பா, ஆன்லைன்ல பே பண்ணலாம். நான் ஆர்டரை மாத்திடுறேன், Dellivery உங்களுக்கு பேமெண்ட் லிங்க் அனுப்பும்.',
    },
    "read_rto": {
        "en": "No problem. I'll cancel the delivery and send it back to {brand}.",
        "hinglish": 'Koi baat nahi. Main delivery cancel karke order {brand} ko wapas bhej deta hoon.',
        "hi": 'कोई बात नहीं। मैं डिलीवरी कैंसल करके ऑर्डर {brand} को वापस भेज देता हूँ।',
        "ta": 'பரவாயில்ல. டெலிவரியை கேன்சல் பண்ணிட்டு {brand}-க்கு திருப்பி அனுப்பிடுறேன்.',
    },
    "confirm_reattempt": {
        "en": 'Shall I book it?',
        "hinglish": 'Book kar doon?',
        "hi": 'बुक कर दूँ?',
        "ta": 'புக் பண்ணிடவா?',
    },
    "confirm_address": {
        "en": 'Is that right?',
        "hinglish": 'Sahi hai na?',
        "hi": 'सही है ना?',
        "ta": 'சரியா இருக்கா?',
    },
    "confirm_prepaid": {
        "en": 'Shall I go ahead?',
        "hinglish": 'Kar doon?',
        "hi": 'कर दूँ?',
        "ta": 'பண்ணிடவா?',
    },
    "confirm_rto": {
        "en": 'Shall I go ahead?',
        "hinglish": 'Kar doon?',
        "hi": 'कर दूँ?',
        "ta": 'பண்ணிடவா?',
    },
    "done_reattempt": {
        "en": "All booked! ✅ We'll see you {when}.",
        "hinglish": 'Book ho gaya! ✅ Hum {when} aa rahe hain.',
        "hi": 'बुक हो गया! ✅ हम {when} आ रहे हैं।',
        "ta": 'புக் ஆயிடுச்சு! ✅ {when} வர்றோம்.',
    },
    "keep_cash": {
        "en": 'Please keep ₹{amount} in cash ready.',
        "hinglish": '₹{amount} cash ready rakhiyega.',
        "hi": '₹{amount} कैश रेडी रखिएगा।',
        "ta": '₹{amount} கேஷ் ரெடியா வெச்சிருங்க.',
    },
    "done_address": {
        "en": "Perfect, I've updated your address. ✅",
        "hinglish": 'Ho gaya, aapka address update kar diya hai. ✅',
        "hi": 'हो गया, आपका एड्रेस अपडेट कर दिया है। ✅',
        "ta": 'ஓகே, உங்க அட்ரஸை அப்டேட் பண்ணிட்டேன். ✅',
    },
    "done_prepaid": {
        "en": "Done, your order is now set for online payment. ✅ You'll get the payment link from Dellivery.",
        "hinglish": 'Ho gaya, ab aap online pay kar sakte hain. ✅ Payment link Dellivery se aayega.',
        "hi": 'हो गया, अब आप ऑनलाइन पे कर सकते हैं। ✅ पेमेंट लिंक Dellivery से आएगा।',
        "ta": 'முடிஞ்சது, இப்போ நீங்க ஆன்லைன்ல பே பண்ணலாம். ✅ பேமெண்ட் லிங்க் Dellivery-ல இருந்து வரும்.',
    },
    "offer_day": {
        "en": "Any day you'd like us to come? If not, that's fine too.",
        "hinglish": 'Kisi particular din aayein? Nahi bataya toh bhi chalega.',
        "hi": 'किसी खास दिन आएँ? नहीं बताया तो भी चलेगा।',
        "ta": 'குறிப்பா எந்த நாளாவது வரணுமா? சொல்லலன்னாலும் பரவாயில்ல.',
    },
    "done_rto": {
        "en": "All done. ✅ It'll go back to {brand}, and you don't need to do anything.",
        "hinglish": 'Ho gaya. ✅ Order {brand} ko wapas chala jaayega, aapko kuch nahi karna hai.',
        "hi": 'हो गया। ✅ ऑर्डर {brand} को वापस चला जाएगा, आपको कुछ नहीं करना है।',
        "ta": 'முடிஞ்சது. ✅ ஆர்டர் {brand}-க்கு திரும்பப் போயிடும், நீங்க எதுவும் பண்ண வேண்டாம்.',
    },
    "all_set": {
        "en": "You're all set. Have a great day! 😊",
        "hinglish": 'Sab set hai. Aapka din accha rahe! 😊',
        "hi": 'सब सेट है। आपका दिन अच्छा रहे! 😊',
        "ta": 'எல்லாம் ஓகே. நாள் நல்லா போகட்டும்! 😊',
    },
    "no_promise": {
        "en": "Sorry, I can't change the price or payment terms. But I can bring it on a day that suits you, or send it back. What would you like?",
        "hinglish": 'Sorry, price ya payment main change nahi kar sakta. Par aap jis din bolenge us din la sakte hain, ya wapas bhej sakte hain. Kya karein?',
        "hi": 'सॉरी, प्राइस या पेमेंट मैं चेंज नहीं कर सकता। पर आप जिस दिन बोलेंगे उस दिन ला सकते हैं, या वापस भेज सकते हैं। क्या करें?',
        "ta": 'சாரி, விலையோ பேமெண்ட்டோ என்னால மாத்த முடியாது. ஆனா உங்களுக்கு வசதியான நாள்ல கொண்டு வரலாம், இல்ல திருப்பி அனுப்பலாம். என்ன பண்ணலாம்?',
    },
    "offtopic": {
        "en": 'I wish I could help with that! 😄 I only look after your {brand} delivery.',
        "hinglish": 'Isme toh main help nahi kar paunga! 😄 Main bas aapki {brand} delivery dekhta hoon.',
        "hi": 'इसमें तो मैं हेल्प नहीं कर पाऊँगा! 😄 मैं बस आपकी {brand} डिलीवरी देखता हूँ।',
        "ta": 'அதுல என்னால ஹெல்ப் பண்ண முடியாதே! 😄 நான் உங்க {brand} டெலிவரியை மட்டும் தான் பாக்குறேன்.',
    },
    "who_am_i": {
        "en": "I'm Dellivery's automated assistant, here to sort out your {brand} delivery. If you'd rather talk to a person, just say so.",
        "hinglish": 'Main Dellivery ka automated assistant hoon, aapki {brand} delivery ke liye. Team mein kisi se baat karni ho toh bol dijiye.',
        "hi": 'मैं Dellivery का ऑटोमेटेड असिस्टेंट हूँ, आपकी {brand} डिलीवरी के लिए। टीम में किसी से बात करनी हो तो बोल दीजिए।',
        "ta": 'நான் Dellivery-ஓட ஆட்டோமேட்டிக் அசிஸ்டன்ட், உங்க {brand} டெலிவரிக்காக மெசேஜ் பண்றேன். எங்க டீம்ல யார்கிட்டயாவது பேசணும்னா சொல்லுங்க.',
    },
    "close": {
        "en": "I'm sorry for the trouble. I'll leave it here. If you need help with this order, you can reach {desk}.",
        "hinglish": 'Aapko pareshani hui, uske liye sorry. Main yahin rukta hoon. Is order mein help chahiye ho toh yahan baat kar lijiye: {desk}.',
        "hi": 'आपको परेशानी हुई, उसके लिए सॉरी। मैं यहीं रुकता हूँ। इस ऑर्डर में हेल्प चाहिए हो तो यहाँ बात कर लीजिए: {desk}।',
        "ta": 'தொந்தரவுக்கு சாரி. இதோட நிறுத்திக்குறேன். இந்த ஆர்டருக்கு ஹெல்ப் வேணும்னா இங்க பேசுங்க: {desk}.',
    },
    "opted_out": {
        "en": "Okay, we won't message you again. Take care!",
        "hinglish": 'Theek hai, ab hum aapko message nahi karenge. Take care!',
        "hi": 'ठीक है, अब हम आपको मैसेज नहीं करेंगे। टेक केयर!',
        "ta": 'ஓகே, இனிமே உங்களுக்கு மெசேஜ் பண்ண மாட்டோம். டேக் கேர்!',
    },
    "reminder": {
        "en": 'Hi {name}, just checking in about your {brand} order.',
        "hinglish": 'Hi {name}, aapke {brand} order ke baare mein bas ek baar poochna tha.',
        "hi": 'नमस्ते {name} जी, आपके {brand} ऑर्डर के बारे में बस एक बार पूछना था।',
        "ta": 'ஹாய் {name}, உங்க {brand} ஆர்டர் பத்தி ஒரு தடவை கேக்கலாம்னு மெசேஜ் பண்ணேன்.',
    },
    "cannot_answer": {
        "en": "Sorry, I can't answer that one myself. I've told our team, and they'll contact you here in this chat.",
        "hinglish": 'Sorry, iska jawab mere paas nahi hai. Maine apni team ko bata diya hai, woh aapko isi chat mein contact karenge.',
        "hi": 'सॉरी, इसका जवाब मेरे पास नहीं है। मैंने अपनी टीम को बता दिया है, वो आपको इसी चैट में कॉन्टैक्ट करेंगे।',
        "ta": 'சாரி, இதுக்கு என்னால பதில் சொல்ல முடியல. எங்க டீம்கிட்ட சொல்லிட்டேன், அவங்க இந்த சாட்லயே உங்கள கான்டாக்ட் பண்ணுவாங்க.',
    },
    "still_booked": {
        "en": "Your delivery is still booked for {when}. 👍",
        "hinglish": 'Aapki delivery {when} ke liye booked hi hai. 👍',
        "hi": 'आपकी डिलीवरी {when} के लिए बुक ही है। 👍',
        "ta": 'உங்க டெலிவரி {when} புக் ஆகியே இருக்கு. 👍',
    },
    "handoff": {
        "en": "Let me get someone from our team to look at this. They'll reply to you here.",
        "hinglish": 'Main apni team mein kisi ko bolta hoon yeh dekhne ke liye. Woh aapko yahin reply karenge.',
        "hi": 'मैं अपनी टीम में किसी को बोलता हूँ ये देखने के लिए। वो आपको यहीं रिप्लाई करेंगे।',
        "ta": 'எங்க டீம்ல ஒருத்தரை இதை பாக்க சொல்றேன். அவங்க இங்கயே ரிப்ளை பண்ணுவாங்க.',
    },
    "amount_cash": {
        "en": "It's ₹{amount}. Just pay in cash when your order arrives.",
        "hinglish": '₹{amount} hai. Order aaye tab cash de dijiyega.',
        "hi": '₹{amount} है। ऑर्डर आए तब कैश दे दीजिएगा।',
        "ta": '₹{amount} தான். ஆர்டர் வந்ததும் கேஷா கொடுத்தா போதும்.',
    },
    "amount_online": {
        "en": "It's ₹{amount}. You can pay it with the link Dellivery sends you.",
        "hinglish": '₹{amount} hai. Dellivery ka link aayega, usse pay kar dijiyega.',
        "hi": '₹{amount} है। Dellivery का लिंक आएगा, उससे पे कर दीजिएगा।',
        "ta": '₹{amount} தான். Dellivery அனுப்புற லிங்க்ல பே பண்ணிடுங்க.',
    },
    "amount_return": {
        "en": "There's nothing to pay. Your order is going back.",
        "hinglish": 'Kuch dena nahi hai. Aapka order wapas ja raha hai.',
        "hi": 'कुछ देना नहीं है। आपका ऑर्डर वापस जा रहा है।',
        "ta": 'எதுவும் பே பண்ண வேண்டாம். உங்க ஆர்டர் திரும்பப் போகுது.',
    },
    "which_item": {
        "en": "It's your {brand} order: {item}.",
        "hinglish": 'Yeh aapka {brand} order hai: {item}.',
        "hi": 'ये आपका {brand} ऑर्डर है: {item}।',
        "ta": 'இது உங்க {brand} ஆர்டர்: {item}.',
    },
    "language_ok": {
        "en": "Sure, let's continue in English.",
        "hinglish": 'Zaroor, ab Hinglish mein baat karte hain.',
        "hi": 'ज़रूर, अब हिंदी में बात करते हैं।',
        "ta": 'ஓகே, இனிமே தமிழ்லயே பேசலாம்.',
    },
    "explain": {
        "en": "Sorry, let me explain. Our courier tried to deliver your {brand} order, but it hasn't reached you yet. I'm here to fix that.",
        "hinglish": 'Sorry, main batata hoon. Courier aapka {brand} order lekar aaya tha, par aapko mila nahi. Bas wahi theek karne ke liye message kiya hai.',
        "hi": 'सॉरी, मैं बताता हूँ। कूरियर आपका {brand} ऑर्डर लेकर आया था, पर आपको मिला नहीं। बस वही ठीक करने के लिए मैसेज किया है।',
        "ta": 'சாரி, சொல்றேன். எங்க கூரியர் உங்க {brand} ஆர்டரை கொண்டு வந்தாரு, ஆனா உங்களுக்கு இன்னும் கிடைக்கல. அதை சரி பண்ணத் தான் மெசேஜ் பண்றேன்.',
    },
    "clarify": {
        "en": "Sorry, I didn't quite get that.",
        "hinglish": 'Sorry, main samjha nahi.',
        "hi": 'सॉरी, मैं समझा नहीं।',
        "ta": 'சாரி, எனக்கு சரியா புரியல.',
    },
}

MISSING = {
    "line1": {"en": "the house number and street", "hinglish": "ghar ka number aur gali", "hi": "मकान नंबर और गली", "ta": "வீட்டு நம்பர், தெரு"},
    "landmark": {"en": "a nearby landmark", "hinglish": "paas ka landmark", "hi": "पास का लैंडमार्क", "ta": "பக்கத்துல இருக்குற லேண்ட்மார்க்"},
    "pincode": {"en": "the 6-digit pincode", "hinglish": "6 digit ka pincode", "hi": "6 नंबर का पिनकोड", "ta": "6 நம்பர் பின்கோடு"},
}
SLOTS = {
    "morning": {"en": "morning", "hinglish": "subah", "hi": "सुबह", "ta": "காலை"},
    "afternoon": {"en": "afternoon", "hinglish": "dopahar", "hi": "दोपहर", "ta": "மதியம்"},
    "evening": {"en": "evening", "hinglish": "shaam", "hi": "शाम", "ta": "சாயங்காலம்"},
}
NEAR_DAYS = {"en": ["today", "tomorrow"], "hinglish": ["aaj", "kal"], "hi": ["आज", "कल"], "ta": ["இன்னைக்கு", "நாளைக்கு"]}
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


def say_day(day: dt.date, lang: str, today: dt.date, slot: str | None = None) -> str:
    """The way people say it, plus the date so there is no doubt.

    "tomorrow evening (Saturday, 26 December)", "Monday morning (28 December)".
    """
    names = lang if lang in DAYS else "en"
    weekday, date = DAYS[names][day.weekday()], f"{day.day} {MONTHS[names][day.month - 1]}"
    part = f" {SLOTS[slot][lang]}" if slot else ""
    ahead = (day - today).days
    if ahead in (0, 1):
        near = NEAR_DAYS[lang][ahead]
        if lang == "en" and ahead == 0 and slot:
            near = "this"  # "this evening", not "today evening"
        return f"{near}{part} ({weekday}, {date})"
    return f"{weekday}{part} ({date})"


def say_missing(parts: list, lang: str) -> str:
    names = [MISSING[p][lang] for p in parts]
    joiner = {"en": " and ", "hinglish": " aur ", "hi": " और "}.get(lang, ", ")
    return joiner.join([", ".join(names[:-1]), names[-1]]) if len(names) > 1 else names[0]


def promises_money(text: str) -> bool:
    """True if a message mentions a discount, refund, cashback, free delivery or "% off"."""
    return has(normalise(text), w.MONEY)
