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
        "hinglish": 'Hi {name}! 👋 Main Dellivery ka delivery assistant hoon, aapke {brand} order ({item}) ke baare mein.',
        "hi": 'नमस्ते {name} जी! 👋 मैं Dellivery का डिलीवरी असिस्टेंट हूँ, आपके {brand} ऑर्डर ({item}) के बारे में।',
        "ta": 'வணக்கம் {name}! 👋 நான் Dellivery-இன் டெலிவரி உதவியாளர். உங்கள் {brand} ஆர்டர் ({item}) பற்றி பேசுகிறேன்.',
    },
    "greeting_formal": {
        "en": "Hello {name}, I'm Dellivery's delivery assistant, writing about your {brand} order ({item}).",
        "hinglish": 'Namaste {name} ji, main Dellivery ka delivery assistant hoon, aapke {brand} order ({item}) ke vishay mein.',
        "hi": 'नमस्कार {name} जी, मैं Dellivery का डिलीवरी असिस्टेंट हूँ, आपके {brand} ऑर्डर ({item}) के विषय में।',
        "ta": 'வணக்கம் {name}, நான் Dellivery-இன் டெலிவரி உதவியாளர். உங்கள் {brand} ஆர்டர் ({item}) தொடர்பாக எழுதுகிறேன்.',
    },
    "open_not_reachable": {
        "en": 'Our courier came by but couldn\'t reach you. Do you still want it? If yes, just tell me when to come, like "tomorrow evening".',
        "hinglish": 'Courier aaya tha, par aapse baat nahi ho paayi. Order chahiye na? Bas bata dijiye kab aayein, jaise "kal shaam".',
        "hi": 'कूरियर आया था, पर आपसे बात नहीं हो पाई। ऑर्डर चाहिए ना? बस बता दीजिए कब आएँ, जैसे "कल शाम"।',
        "ta": 'கூரியர் வந்தார், ஆனால் உங்களைத் தொடர்பு கொள்ள முடியவில்லை. ஆர்டர் வேண்டுமா? எப்போது வரட்டும் என்று சொல்லுங்கள், உதாரணமாக "நாளை மாலை".',
    },
    "open_future_delivery": {
        "en": 'You\'d asked us to come another time. When works for you? Something like "tomorrow evening" is fine.',
        "hinglish": 'Aapne baad mein aane ko kaha tha. Kab aayein? Bas "kal shaam" jaisa kuch likh dijiye.',
        "hi": 'आपने बाद में आने को कहा था। कब आएँ? बस "कल शाम" जैसा कुछ लिख दीजिए।',
        "ta": 'பிறகு வரச் சொல்லியிருந்தீர்கள். எப்போது வரட்டும்? "நாளை மாலை" என்பது போல் சொன்னால் போதும்.',
    },
    "open_address": {
        "en": "Our courier couldn't find your place. Can you send me the full address? I need {missing}.",
        "hinglish": 'Courier ko aapka ghar nahi mila. Poora address bhej denge? Mujhe yeh chahiye: {missing}.',
        "hi": 'कूरियर को आपका घर नहीं मिला। पूरा पता भेज देंगे? मुझे यह चाहिए: {missing}।',
        "ta": 'கூரியருக்கு உங்கள் வீட்டைக் கண்டுபிடிக்க முடியவில்லை. முழு முகவரியை அனுப்ப முடியுமா? தேவையானவை: {missing}.',
    },
    "open_cod": {
        "en": "Looks like the cash wasn't ready when we came, no problem. Would you like to pay online, or should we come again for cash? If cash, tell me when.",
        "hinglish": 'Jab hum aaye tab cash ready nahi tha, koi baat nahi. Online pay karenge, ya cash ke liye phir aayein? Cash ho toh bata dijiye kab.',
        "hi": 'जब हम आए तब नकद तैयार नहीं था, कोई बात नहीं। ऑनलाइन भुगतान करेंगे, या नकद के लिए फिर आएँ? नकद हो तो बता दीजिए कब।',
        "ta": 'நாங்கள் வந்தபோது பணம் தயாராக இல்லை, பரவாயில்லை. ஆன்லைனில் செலுத்துகிறீர்களா, அல்லது பணத்திற்கு மீண்டும் வரட்டுமா? பணம் என்றால் எப்போது என்று சொல்லுங்கள்.',
    },
    "open_refused": {
        "en": "Our courier told us the order wasn't accepted. Should we bring it again, or send it back?",
        "hinglish": 'Courier ne bataya ki order liya nahi gaya. Phir se le aayein, ya wapas bhej dein?',
        "hi": 'कूरियर ने बताया कि ऑर्डर लिया नहीं गया। फिर से ले आएँ, या वापस भेज दें?',
        "ta": 'ஆர்டர் வாங்கப்படவில்லை என்று கூரியர் சொன்னார். மீண்டும் கொண்டு வரட்டுமா, அல்லது திருப்பி அனுப்பட்டுமா?',
    },
    "stop_hint": {
        "en": "(Don't want these messages? Just reply STOP.)",
        "hinglish": '(Yeh messages nahi chahiye? Bas STOP likh dijiye.)',
        "hi": '(ये संदेश नहीं चाहिए? बस STOP लिख दीजिए।)',
        "ta": '(இந்தச் செய்திகள் வேண்டாமா? STOP என்று அனுப்புங்கள்.)',
    },
    "ask_day_slot": {
        "en": 'So, when should we come? Tell me the day, and morning, afternoon or evening.',
        "hinglish": 'Toh kab aayein? Din bata dijiye, aur subah, dopahar ya shaam.',
        "hi": 'तो कब आएँ? दिन बता दीजिए, और सुबह, दोपहर या शाम।',
        "ta": 'எப்போது வரட்டும்? நாளையும், காலை, மதியம் அல்லது மாலை என்றும் சொல்லுங்கள்.',
    },
    "ask_slot": {
        "en": 'Okay, {day}. Morning, afternoon or evening?',
        "hinglish": 'Theek hai, {day}. Subah, dopahar ya shaam?',
        "hi": 'ठीक है, {day}। सुबह, दोपहर या शाम?',
        "ta": 'சரி, {day}. காலை, மதியம் அல்லது மாலை?',
    },
    "ask_day": {
        "en": 'Okay, {slot}. Which day? I can do any day from today up to 3 days ahead, except Sunday.',
        "hinglish": 'Theek hai, {slot}. Kaunse din? Aaj se 3 din aage tak aa sakte hain, bas Sunday nahi.',
        "hi": 'ठीक है, {slot}। कौन से दिन? आज से 3 दिन आगे तक आ सकते हैं, बस रविवार नहीं।',
        "ta": 'சரி, {slot}. எந்த நாள்? இன்று முதல் 3 நாட்களுக்குள் வரலாம், ஞாயிறு மட்டும் இல்லை.',
    },
    "ask_address": {
        "en": 'Thanks! I just need {missing}.',
        "hinglish": 'Thank you! Bas yeh aur chahiye: {missing}.',
        "hi": 'धन्यवाद! बस यह और चाहिए: {missing}।',
        "ta": 'நன்றி! இன்னும் இது மட்டும் தேவை: {missing}.',
    },
    "bad_pincode": {
        "en": "Hmm, {pin} doesn't look right. A pincode has 6 digits. Can you check it and send it again?",
        "hinglish": 'Hmm, {pin} sahi nahi lag raha. Pincode 6 digit ka hota hai. Ek baar dekhkar phir bhejenge?',
        "hi": '{pin} सही नहीं लग रहा। पिनकोड 6 अंकों का होता है। एक बार देखकर फिर भेजेंगे?',
        "ta": '{pin} சரியாகத் தெரியவில்லை. பின்கோடு 6 இலக்கங்கள் கொண்டது. சரிபார்த்து மீண்டும் அனுப்புகிறீர்களா?',
    },
    "pincode_not_served": {
        "en": "We don't deliver to {pin}, sorry. Can you check the pincode once?",
        "hinglish": 'Sorry, {pin} par hum deliver nahi karte. Pincode ek baar check karenge?',
        "hi": 'माफ़ कीजिए, {pin} पर हम डिलीवरी नहीं करते। पिनकोड एक बार देख लेंगे?',
        "ta": 'மன்னிக்கவும், {pin}-க்கு நாங்கள் டெலிவரி செய்வதில்லை. பின்கோடை ஒருமுறை சரிபார்க்கிறீர்களா?',
    },
    "ask_pay_or_slot": {
        "en": 'Would you like to pay online, or give cash when we come? If cash, tell me when to come.',
        "hinglish": 'Online pay karenge, ya hum aayein tab cash denge? Cash ho toh bata dijiye kab aayein.',
        "hi": 'ऑनलाइन भुगतान करेंगे, या हम आएँ तब नकद देंगे? नकद हो तो बता दीजिए कब आएँ।',
        "ta": 'ஆன்லைனில் செலுத்துகிறீர்களா, அல்லது நாங்கள் வரும்போது பணம் தருகிறீர்களா? பணம் என்றால் எப்போது வரட்டும்?',
    },
    "ask_deliver_or_return": {
        "en": 'Should we bring it again, or send it back? If you want it, tell me when to come.',
        "hinglish": 'Phir se le aayein, ya wapas bhej dein? Chahiye toh bata dijiye kab aayein.',
        "hi": 'फिर से ले आएँ, या वापस भेज दें? चाहिए तो बता दीजिए कब आएँ।',
        "ta": 'மீண்டும் கொண்டு வரட்டுமா, அல்லது திருப்பி அனுப்பட்டுமா? வேண்டுமென்றால் எப்போது வரட்டும்?',
    },
    "note_sunday": {
        "en": "We're closed on Sundays, sorry.",
        "hinglish": 'Sorry, Sunday ko delivery nahi hoti.',
        "hi": 'माफ़ कीजिए, रविवार को डिलीवरी नहीं होती।',
        "ta": 'மன்னிக்கவும், ஞாயிற்றுக்கிழமை டெலிவரி இல்லை.',
    },
    "note_too_far": {
        "en": 'I can only book up to 3 days ahead, sorry.',
        "hinglish": 'Sorry, main sirf 3 din aage tak book kar sakta hoon.',
        "hi": 'माफ़ कीजिए, बुकिंग सिर्फ़ 3 दिन आगे तक होती है।',
        "ta": 'மன்னிக்கவும், 3 நாட்களுக்குள் மட்டுமே பதிவு செய்ய முடியும்.',
    },
    "note_past": {
        "en": 'That day has already gone by.',
        "hinglish": 'Woh din toh nikal gaya.',
        "hi": 'वह दिन तो निकल गया।',
        "ta": 'அந்த நாள் கடந்துவிட்டது.',
    },
    "note_slot_over": {
        "en": 'That time has already passed for today.',
        "hinglish": 'Aaj ka woh time toh nikal gaya.',
        "hi": 'आज का वह समय तो निकल गया।',
        "ta": 'இன்று அந்த நேரம் முடிந்துவிட்டது.',
    },
    "read_reattempt": {
        "en": "Got it. We'll come {when}.",
        "hinglish": 'Theek hai. Hum {when} aayenge.',
        "hi": 'ठीक है। हम {when} आएँगे।',
        "ta": 'சரி. நாங்கள் {when} வருகிறோம்.',
    },
    "read_moved": {
        "en": 'The closest I can do is {when}.',
        "hinglish": 'Sabse paas {when} ho sakta hai.',
        "hi": 'सबसे पास {when} हो सकता है।',
        "ta": 'அருகில் உள்ள நேரம் {when}.',
    },
    "read_address": {
        "en": "Thanks! Here's what I have:\n{line1}\nLandmark: {landmark}\n{city} {pincode}",
        "hinglish": 'Thank you! Maine yeh likha hai:\n{line1}\nLandmark: {landmark}\n{city} {pincode}',
        "hi": 'धन्यवाद! मैंने यह लिखा है:\n{line1}\nलैंडमार्क: {landmark}\n{city} {pincode}',
        "ta": 'நன்றி! நான் குறித்தது:\n{line1}\nஅடையாளம்: {landmark}\n{city} {pincode}',
    },
    "read_same_address": {
        "en": 'I have this address: {line1}, {city} {pincode}.',
        "hinglish": 'Mere paas yeh address hai: {line1}, {city} {pincode}.',
        "hi": 'मेरे पास यह पता है: {line1}, {city} {pincode}।',
        "ta": 'என்னிடம் உள்ள முகவரி: {line1}, {city} {pincode}.',
    },
    "read_prepaid": {
        "en": "Sure, you can pay online. I'll switch your order, and Dellivery will send you a payment link.",
        "hinglish": 'Haan ji, online pay kar sakte hain. Main order badal deta hoon, aur Dellivery aapko payment link bhej dega.',
        "hi": 'जी हाँ, ऑनलाइन भुगतान कर सकते हैं। मैं ऑर्डर बदल देता हूँ, और Dellivery आपको भुगतान लिंक भेज देगा।',
        "ta": 'நிச்சயமாக, ஆன்லைனில் செலுத்தலாம். நான் ஆர்டரை மாற்றுகிறேன், Dellivery கட்டண லிங்கை அனுப்பும்.',
    },
    "read_rto": {
        "en": "No problem. I'll cancel the delivery and send it back to {brand}.",
        "hinglish": 'Koi baat nahi. Main delivery cancel karke order {brand} ko wapas bhej deta hoon.',
        "hi": 'कोई बात नहीं। मैं डिलीवरी रद्द करके ऑर्डर {brand} को वापस भेज देता हूँ।',
        "ta": 'பரவாயில்லை. டெலிவரியை ரத்து செய்து {brand}-க்கு திருப்பி அனுப்புகிறேன்.',
    },
    "confirm_reattempt": {
        "en": 'Shall I book it?',
        "hinglish": 'Book kar doon?',
        "hi": 'बुक कर दूँ?',
        "ta": 'பதிவு செய்யட்டுமா?',
    },
    "confirm_address": {
        "en": 'Is that right?',
        "hinglish": 'Sahi hai na?',
        "hi": 'सही है ना?',
        "ta": 'சரியாக இருக்கிறதா?',
    },
    "confirm_prepaid": {
        "en": 'Shall I go ahead?',
        "hinglish": 'Kar doon?',
        "hi": 'कर दूँ?',
        "ta": 'செய்யட்டுமா?',
    },
    "confirm_rto": {
        "en": 'Shall I go ahead?',
        "hinglish": 'Kar doon?',
        "hi": 'कर दूँ?',
        "ta": 'செய்யட்டுமா?',
    },
    "done_reattempt": {
        "en": "All booked! ✅ We'll see you {when}.",
        "hinglish": 'Book ho gaya! ✅ Hum {when} aa rahe hain.',
        "hi": 'बुक हो गया! ✅ हम {when} आ रहे हैं।',
        "ta": 'பதிவு ஆகிவிட்டது! ✅ {when} சந்திப்போம்.',
    },
    "keep_cash": {
        "en": 'Please keep ₹{amount} in cash ready.',
        "hinglish": '₹{amount} cash ready rakhiyega.',
        "hi": '₹{amount} नकद तैयार रखिएगा।',
        "ta": '₹{amount} பணத்தைத் தயாராக வைத்திருங்கள்.',
    },
    "done_address": {
        "en": "Perfect, I've updated your address. ✅",
        "hinglish": 'Ho gaya, aapka address update kar diya hai. ✅',
        "hi": 'हो गया, आपका पता अपडेट कर दिया है। ✅',
        "ta": 'முடிந்தது, உங்கள் முகவரியைப் புதுப்பித்துவிட்டேன். ✅',
    },
    "done_prepaid": {
        "en": "Done, your order is now set for online payment. ✅ You'll get the payment link from Dellivery.",
        "hinglish": 'Ho gaya, aapka order ab online payment par hai. ✅ Payment link Dellivery se aayega.',
        "hi": 'हो गया, आपका ऑर्डर अब ऑनलाइन भुगतान पर है। ✅ भुगतान लिंक Dellivery से आएगा।',
        "ta": 'முடிந்தது, உங்கள் ஆர்டர் இப்போது ஆன்லைன் கட்டணத்தில் உள்ளது. ✅ கட்டண லிங்க் Dellivery-இலிருந்து வரும்.',
    },
    "offer_day": {
        "en": "Any day you'd like us to come? If not, that's fine too.",
        "hinglish": 'Kisi khaas din aayein? Nahi bataya toh bhi chalega.',
        "hi": 'किसी खास दिन आएँ? न बताएँ तो भी चलेगा।',
        "ta": 'குறிப்பிட்ட நாளில் வரட்டுமா? சொல்லாவிட்டாலும் பரவாயில்லை.',
    },
    "done_rto": {
        "en": "All done. ✅ It'll go back to {brand}, and you don't need to do anything.",
        "hinglish": 'Ho gaya. ✅ Order {brand} ko wapas chala jaayega, aapko kuch nahi karna hai.',
        "hi": 'हो गया। ✅ ऑर्डर {brand} को वापस चला जाएगा, आपको कुछ नहीं करना है।',
        "ta": 'முடிந்தது. ✅ ஆர்டர் {brand}-க்குத் திரும்பிவிடும், நீங்கள் எதுவும் செய்ய வேண்டாம்.',
    },
    "all_set": {
        "en": "You're all set. Have a great day! 😊",
        "hinglish": 'Sab ho gaya hai. Aapka din accha rahe! 😊',
        "hi": 'सब हो गया है। आपका दिन अच्छा रहे! 😊',
        "ta": 'எல்லாம் முடிந்தது. இனிய நாளாக அமையட்டும்! 😊',
    },
    "no_promise": {
        "en": "Sorry, I can't change the price or payment terms. But I can bring it on a day that suits you, or send it back. What would you like?",
        "hinglish": 'Sorry, price ya payment ki sharten main nahi badal sakta. Par aapke bataye din la sakte hain, ya wapas bhej sakte hain. Kya karein?',
        "hi": 'माफ़ कीजिए, कीमत या भुगतान की शर्तें मैं नहीं बदल सकता। पर आपके बताए दिन ला सकते हैं, या वापस भेज सकते हैं। क्या करें?',
        "ta": 'மன்னிக்கவும், விலையையோ கட்டண விதிகளையோ மாற்ற முடியாது. உங்களுக்கு வசதியான நாளில் கொண்டு வரலாம், அல்லது திருப்பி அனுப்பலாம். என்ன செய்யட்டும்?',
    },
    "offtopic": {
        "en": 'I wish I could help with that! 😄 I only look after your {brand} delivery.',
        "hinglish": 'Kaash main isme madad kar paata! 😄 Main sirf aapki {brand} delivery dekhta hoon.',
        "hi": 'काश मैं इसमें मदद कर पाता! 😄 मैं सिर्फ़ आपकी {brand} डिलीवरी देखता हूँ।',
        "ta": 'அதில் உதவ முடிந்தால் நன்றாக இருக்கும்! 😄 நான் உங்கள் {brand} டெலிவரியை மட்டுமே பார்க்கிறேன்.',
    },
    "who_am_i": {
        "en": "I'm Dellivery's automated assistant, here to sort out your {brand} delivery. If you'd rather talk to a person, just say so.",
        "hinglish": 'Main Dellivery ka automated assistant hoon, aapki {brand} delivery ke liye. Kisi insaan se baat karni ho toh bata dijiye.',
        "hi": 'मैं Dellivery का ऑटोमेटेड असिस्टेंट हूँ, आपकी {brand} डिलीवरी के लिए। किसी इंसान से बात करनी हो तो बता दीजिए।',
        "ta": 'நான் Dellivery-இன் தானியங்கி உதவியாளர், உங்கள் {brand} டெலிவரிக்காக. ஒரு நபரிடம் பேச வேண்டுமென்றால் சொல்லுங்கள்.',
    },
    "close": {
        "en": "I'm sorry for the trouble. I'll leave it here. If you need help with this order, you can reach {desk}.",
        "hinglish": 'Pareshani ke liye sorry. Main yahin rukta hoon. Is order mein madad chahiye ho toh yahan baat kar sakte hain: {desk}.',
        "hi": 'परेशानी के लिए माफ़ी। मैं यहीं रुकता हूँ। इस ऑर्डर में मदद चाहिए हो तो यहाँ बात कर सकते हैं: {desk}।',
        "ta": 'சிரமத்திற்கு மன்னிக்கவும். இத்துடன் நிறுத்திக்கொள்கிறேன். இந்த ஆர்டருக்கு உதவி தேவைப்பட்டால்: {desk}.',
    },
    "opted_out": {
        "en": "Okay, we won't message you again. Take care!",
        "hinglish": 'Theek hai, ab hum aapko message nahi karenge. Dhyaan rakhiye!',
        "hi": 'ठीक है, अब हम आपको संदेश नहीं भेजेंगे। अपना ध्यान रखिए!',
        "ta": 'சரி, இனி உங்களுக்குச் செய்தி அனுப்ப மாட்டோம். நன்றி!',
    },
    "reminder": {
        "en": 'Hi {name}, just checking in about your {brand} order.',
        "hinglish": 'Hi {name}, aapke {brand} order ke baare mein bas ek baar pooch raha tha.',
        "hi": 'नमस्ते {name} जी, आपके {brand} ऑर्डर के बारे में बस एक बार पूछ रहा था।',
        "ta": 'வணக்கம் {name}, உங்கள் {brand} ஆர்டர் பற்றி ஒருமுறை கேட்க நினைத்தேன்.',
    },
    "handoff": {
        "en": "Let me get someone from our team to look at this. They'll reply to you here.",
        "hinglish": 'Main apni team se kisi ko yeh dekhne ko kehta hoon. Woh aapko yahin jawab denge.',
        "hi": 'मैं अपनी टीम से किसी को यह देखने को कहता हूँ। वे आपको यहीं जवाब देंगे।',
        "ta": 'எங்கள் குழுவில் ஒருவரைப் பார்க்கச் சொல்கிறேன். அவர் இங்கேயே பதிலளிப்பார்.',
    },
    "clarify": {
        "en": "Sorry, I didn't quite get that.",
        "hinglish": 'Sorry, main theek se samjha nahi.',
        "hi": 'माफ़ कीजिए, मैं ठीक से समझा नहीं।',
        "ta": 'மன்னிக்கவும், எனக்குச் சரியாகப் புரியவில்லை.',
    },
}

MISSING = {
    "line1": {"en": "the house number and street", "hinglish": "ghar ka number aur gali", "hi": "मकान नंबर और गली", "ta": "வீட்டு எண், தெரு"},
    "landmark": {"en": "a nearby landmark", "hinglish": "paas ka landmark", "hi": "पास का लैंडमार्क", "ta": "அருகிலுள்ள அடையாளம்"},
    "pincode": {"en": "the 6-digit pincode", "hinglish": "6 digit ka pincode", "hi": "6 अंकों का पिनकोड", "ta": "6 இலக்க பின்கோடு"},
}
SLOTS = {
    "morning": {"en": "morning", "hinglish": "subah", "hi": "सुबह", "ta": "காலை"},
    "afternoon": {"en": "afternoon", "hinglish": "dopahar", "hi": "दोपहर", "ta": "மதியம்"},
    "evening": {"en": "evening", "hinglish": "shaam", "hi": "शाम", "ta": "மாலை"},
}
NEAR_DAYS = {"en": ["today", "tomorrow"], "hinglish": ["aaj", "kal"], "hi": ["आज", "कल"], "ta": ["இன்று", "நாளை"]}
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
