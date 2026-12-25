"""Turns one customer message into structured facts, with plain rules (no LLM).

understand() answers: what does the customer want (intent), and which details
did they give (day, slot, address parts, pincode)? It never decides what to say
or do; that is agent.py. The word lists are in words.py.

The order of the checks in understand() matters and each step says why.
"""

from __future__ import annotations

import datetime as dt
import difflib
import re
import unicodedata
from dataclasses import dataclass
from functools import lru_cache

from app import words as w
from app.masking import PHONE, ascii_digits

DEVANAGARI = "\u0900-\u0963\u0966-\u097f"  # leaves out the full stop "।"
TAMIL = "\u0b80-\u0bff"


# ---- text helpers -------------------------------------------------------------

def normalise(text: str) -> str:
    """Lower case, plain digits and quotes, single spaces, no Hindi nukta dots (फ़ = फ)."""
    text = unicodedata.normalize("NFD", ascii_digits(text)).replace("\u093c", "")
    text = unicodedata.normalize("NFC", text).lower().replace("’", "'").replace("`", "'")
    return re.sub(r"\s+", " ", text).strip()


@lru_cache(maxsize=None)
def _pattern(phrases: tuple) -> re.Pattern:
    """One regex for a list of phrases, matched as whole words.

    Python's \\b doesn't work for Hindi and Tamil vowel signs, so we spell out the
    word edges. Tamil glues endings onto words (நாளை -> நாளைக்கு), so for Tamil
    only the start of the word has to match.
    """
    parts = []
    for phrase in phrases:
        if not phrase.isascii():  # lower case would turn \S (any letter) into \s (a space)
            phrase = normalise(phrase.replace("\\S", "[^ ]"))
        if re.search(f"[{TAMIL}]", phrase):
            # A final "silent" dot changes when an ending is added: ஆன்லைன் -> ஆன்லைனில்.
            stem = phrase[:-1] if len(phrase) > 4 and phrase.endswith("\u0bcd") else phrase
            parts.append(f"(?<![{TAMIL}])(?:{stem})")
        elif re.search(f"[{DEVANAGARI}]", phrase):
            parts.append(f"(?<![{DEVANAGARI}])(?:{phrase})(?![{DEVANAGARI}])")
        elif re.search(r"[a-z0-9]", phrase):
            parts.append(f"(?<![a-z0-9])(?:{phrase})(?![a-z0-9])")
        else:
            parts.append(phrase)  # emoji
    return re.compile("|".join(parts))


def has(text: str, phrases) -> bool:
    return _pattern(tuple(phrases)).search(text) is not None


def without(text: str, phrases) -> str:
    return _pattern(tuple(phrases)).sub(" ", text)


def count(text: str, phrases) -> int:
    return len(_pattern(tuple(phrases)).findall(text))


# ---- language -------------------------------------------------------------------

def detect_language(text: str) -> str | None:
    """ta, hi, hinglish, en, or None if the message gives no hint ("STOP", "411021", "OK").

    Address text is often English inside a Tamil or Hindi message, so any Tamil or
    Devanagari letter decides it.
    """
    text = normalise(text)
    if re.search(f"[{TAMIL}]", text):
        return "ta"
    if re.search(f"[{DEVANAGARI}]", text):
        return "hi"
    hindi, tamil, english = count(text, w.HINGLISH), count(text, w.TANGLISH), count(text, w.ENGLISH)
    if tamil and tamil >= max(hindi, english):
        return "ta"
    if hindi and hindi >= english:
        return "hinglish"
    return "en" if english else None


def asked_language(low: str) -> tuple:
    """(language they ask for or None, is that all the message says?)

    "tamil" -> ("ta", True). "tomorrow evening, in tamil" -> ("ta", False).
    "I don't know Hindi" -> (None, True): the language of that message itself will do.
    """
    low = without(low, w.NOT_A_LANGUAGE)
    wanted = without(low, w.NOT_THIS_LANGUAGE)
    found = {code: _pattern(tuple(names)).search(wanted) for code, names in w.LANGUAGE_NAMES.items()}
    first = min((m.start(), code) for code, m in found.items() if m)[1] if any(found.values()) else None
    if first is None and wanted == low:
        return None, False
    every_name = [name for names in w.LANGUAGE_NAMES.values() for name in names]
    others = _bare(without(wanted, every_name)).split()
    only = all(word in w.LANGUAGE_FILLERS for word in others)
    return (first if only or has(wanted, w.LANGUAGE_ASKED) else None), only


def is_confused(low: str) -> bool:
    """"What?", "samajh nahi aaya", or just "??"."""
    bare = _bare(low)
    if not bare:
        return "?" in low
    return any(re.fullmatch(normalise(p) if not p.isascii() else p, bare) for p in w.CONFUSED)


def _just_do_it(low: str) -> bool:
    return has(low, w.DO_IT) and all(word in w.DO_IT_FILLERS for word in _bare(without(low, w.DO_IT)).split())


def _bare(low: str) -> str:
    """Without punctuation."""
    return re.sub(r"\s+", " ", re.sub(r"[^\w\s'\u0900-\u0963\u0966-\u0dff]", " ", low)).strip()


# ---- opt-out -------------------------------------------------------------------

def is_opt_out(text: str) -> bool:
    """STOP on its own, or a clear "don't message me". Not every message containing "stop":
    "stop wasting my time" is an angry customer, not an opt-out."""
    bare = re.sub(r"[^\w\s\u0900-\u0dff]", " ", normalise(text))
    bare = re.sub(r"\s+", " ", bare).strip()
    if bare in {normalise(s) for s in w.STOP_ALONE}:
        return True
    tokens = bare.split()
    if "stop" in tokens and all(t == "stop" or t in w.STOP_FILLERS for t in tokens):
        return True
    return has(normalise(text), w.STOP_PHRASES)


# ---- day and slot ----------------------------------------------------------------

_ALL_DAYS = [d for n in (2, 1, 0) for d in w.DAY_WORDS[n]] + [d for names in w.WEEKDAYS for d in names]
_ALL_SLOTS = [s for names in w.SLOT_WORDS.values() for s in names]
_NOT_AFTER = r"(?:nahi|nahin|nhi|mat|not|isn'?t|won'?t|doesn'?t|is not|will not|नहीं|नही|मत|வேண்டாம்|வேண்டாங்க|வேணாம்|வேணாங்க|முடியாது|முடியாதுங்க|முடியல|இல்லை|இல்ல|இல்லங்க|" + w._DONT_WANT_TA + r"|mudiya[a-z]*|il+a|il+ai)"
_NUMBER_WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "do": 2, "teen": 3, "char": 4, "chaar": 4, "paanch": 5,
                 "दो": 2, "तीन": 3, "चार": 4, "पांच": 5, "இரண்டு": 2, "ரெண்டு": 2, "மூன்று": 3, "மூணு": 3, "நான்கு": 4, "ஐந்து": 5}
_NUMBER = "(" + r"\d{1,2}|" + "|".join(_NUMBER_WORDS) + ")"


# Only days and slots, because the read-back shows them to the customer before anything is booked.
_SPELLINGS = ["tomorrow", "morning", "afternoon", "evening", "tonight", "dopahar", "madhiyam", "sayangalam", "naalaikku", "naalannaikku", "marunaal",
              "monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]


@lru_cache(maxsize=2000)
def _closest(word: str) -> str:
    return (difflib.get_close_matches(word, _SPELLINGS, n=1, cutoff=0.86) or [word])[0]


def fix_spelling(low: str) -> str:
    """Typos in days and slots: "mornig" -> "morning", "tomorow" -> "tomorrow"."""
    return re.sub(r"[a-z]{6,}", lambda m: _closest(m[0]), low)


def _drop_ruled_out(text: str, names: list) -> str:
    """Remove days or slots the customer says do NOT work: "kal nahi, parso", "not tomorrow"."""
    any_name = "(?:" + "|".join(normalise(n) for n in names) + ")"
    text = re.sub(rf"(?<!\w){any_name}[{TAMIL}]*(?: ko| को)? {_NOT_AFTER}(?!\w)", " ", text)
    text = re.sub(rf"(?<!\w){any_name} (?:main|mai|hum|मैं|हम) [^,.।]*?(?:nahi|nahin|नहीं)[^,.।]*", " ", text)
    text = re.sub(rf"(?<!\w)(?:not|can'?t|cannot|won'?t|don'?t|not (?:available|free|possible|here|around))"
                  rf"(?: (?:be|do|at|home|come|deliver|on|for|in|the|available|make|it|here))* {any_name}(?!\w)", " ", text)
    # "kal ghar pe nahi tha", "nahi tha kal": here kal means yesterday.
    text = re.sub(rf"(?<!\w)(nahi|nahin|नहीं) (tha|thi|था|थी) {any_name}(?!\w)", " ", text)
    return re.sub(rf"(?<!\w){any_name}[^,.।]*?(?:nahi|nahin|नहीं) (?:tha|thi|the|aaya|था|थी|थे|आया)(?!\w)", " ", text)


def find_day(text: str, today: dt.date) -> dt.date | None:
    """The delivery day in the message, as a real date. It may be a day we can't deliver on."""
    text = _drop_ruled_out(normalise(text), _ALL_DAYS)
    return _calendar_date(text, today) or _relative_day(text, today)


def _calendar_date(text: str, today: dt.date) -> dt.date | None:
    """2026-12-28, 28/12, 28 Dec, December 28th, 28th, 28 tarikh."""
    found = None
    m = re.search(r"(?<!\d)(\d{4})-(\d{2})-(\d{2})(?!\d)", text)
    if m:
        found = (int(m[1]), int(m[2]), int(m[3]))
    m = m or re.search(r"(?<![\d/-])(\d{1,2})[/-](\d{1,2})[/-]20\d\d", text) \
        or re.search(r"(?<![\d/-])(\d{1,2})/(\d{1,2})(?![\d/-])", text)
    if m and not found:
        found = (today.year, int(m[2]), int(m[1]))
    for number, names in enumerate(w.MONTHS, start=1):
        month = "(?:" + "|".join(normalise(n) for n in names) + ")"
        m = m or re.search(rf"(?<!\d)(\d{{1,2}})(?:st|nd|rd|th)?(?: of)? {month}(?!\w)", text) \
            or re.search(rf"(?<!\w){month} (\d{{1,2}})(?!\d)", text)
        if m and not found:
            found = (today.year, number, int(m[1]))
    if not found:
        m = re.search(r"(?<!\d)(\d{1,2})(?:st|nd|rd|th| tarikh| tareekh| तारीख|ஆம் தேதி| தேதி)(?! (?:floor|cross|main|street|lane|block|phase|road))", text)
        if m:
            month = today.month if int(m[1]) >= today.day else today.month % 12 + 1
            found = (today.year, month, int(m[1]))
    if not found:
        return None
    try:
        day = dt.date(*found)
        # "2 January" said in December means next year.
        return day.replace(year=day.year + 1) if (today - day).days > 60 else day
    except ValueError:  # 31 February, month 14
        return None


def _relative_day(text: str, today: dt.date) -> dt.date | None:
    m = re.search(rf"(?:in|after|within) {_NUMBER} days?", text) \
        or re.search(rf"{_NUMBER} (?:days? (?:later|after|baad)|din (?:ke )?baa?d|दिन (?:के )?बाद|நாட்கள்|நாள்)", text)
    if m:
        return today + dt.timedelta(days=int(_NUMBER_WORDS.get(m[1], 0) or m[1]))
    if re.search(r"next week|agle haf?te|अगले हफ्ते|அடுத்த வாரம்", text):
        return today + dt.timedelta(days=7)
    for offset in (2, 1):  # +2 first: "day after tomorrow" contains "tomorrow"
        if has(text, w.DAY_WORDS[offset]):
            return today + dt.timedelta(days=offset)
    text = text.replace("weekend", "saturday")
    mentioned = [(m.start(), n) for n, names in enumerate(w.WEEKDAYS)
                 for m in _pattern(tuple(names)).finditer(text)]
    if mentioned:
        return today + dt.timedelta(days=(max(mentioned)[1] - today.weekday()) % 7)
    return today if has(text, w.DAY_WORDS[0]) else None


def find_slot(text: str, just_asked: bool = False) -> str | None:
    text = re.sub(r"good (morning|afternoon|evening|night)", " ", normalise(text))
    text = _drop_ruled_out(text, _ALL_SLOTS)
    # The last slot wins: "not home in the morning, come in the evening". If two end at the
    # same place the longer one wins: "before noon" is the morning, not "noon".
    mentioned = [(m.end(), m.end() - m.start(), slot) for slot, names in w.SLOT_WORDS.items()
                 for m in _pattern(tuple(names)).finditer(text)]
    if mentioned:
        return max(mentioned)[2]
    return _slot_from_time(text, just_asked)


_TIME = r"(\d{1,2})(?:[:.][0-5]\d)?"
_UNIT = r"(am|pm|a\.m|p\.m|baje?y?|bje|बजे|மணி(?! ?நேர)|mani(?! ?ner)|o'? ?clock|ish)"
_EARLIER = r"^\S* ?(?:ku |kku )?(?:se pehle|ke pehle|से पहले|के पहले|munnadi|munna|முன்)|^(?:k*ulla|க்குள்)"


def _slot_from_time(text: str, just_asked: bool) -> str | None:
    """The TMS only knows three slots, so "2 maniku" (at 2) is the afternoon."""
    # "do baje", "rendu mani", "two pm": number words count only in front of a time word.
    text = re.sub(rf"(?<!\w)({'|'.join(w.HOUR_WORDS)}) (?={_UNIT})", lambda m: f"{w.HOUR_WORDS[m[1]]} ", text)
    text = re.sub(r"(?<!\d)(\d{1,2})([0-5]\d) ?(am|pm)", r"\1:\2 \3", text)  # "230 pm"
    m = re.search(rf"(?<![\d:.]){_TIME} ?{_UNIT}", text) \
        or re.search(r"(?:after|by|before|around|between|past) (\d{1,2})()(?![\d/-]| ?days?| din)", text) \
        or re.search(r"(?<!\d)(\d{1,2})() ?k?ku (?:mela|apram|apparam|munnadi)", text) \
        or re.search(r"(?<!\w)at (\d{1,2})()(?:[:.]\d\d)?(?= ?(?:$|[,.!?]|today|tomorrow|on|pls|please))", text) \
        or re.search(r"(?<![\d:/-])(\d{1,2})():[0-5]\d(?![\d:])", text)
    if not m and just_asked:  # "Morning, afternoon or evening?" - "2", "2.30", "2-4", "around 2 ok"
        m = re.fullmatch(rf"(?:around |by |at |from )?{_TIME}()(?: ?(?:-|to|se) ?{_TIME})?(?: ?(?:ku|ok|okay|pls|please))?[.!]?", text)
    if not m or not 1 <= int(m[1]) <= 23:
        return None
    hour, unit = int(m[1]), m[2]
    if re.search(r"before $", text[:m.start()]) or m[0].startswith("before") or re.search(_EARLIER, text[m.end():]):
        hour, unit = hour - 1, "" if hour == 12 else unit  # "before 12" is still the morning
    if unit.startswith("p") and hour < 12 or not unit.startswith("a") and hour < 8:
        hour += 12  # "5 baje" and "after 7" mean the evening; "subah 7 baje" never gets here
    return "morning" if hour < 12 else "afternoon" if hour < 16 else "evening"


# ---- address -----------------------------------------------------------------------

_PIN_WORD = r"(?:pin ?-?code|postal code|zip ?code|zip|pin|पिन ?कोड|पिन|பின் ?கோடு|பின்)"
_MARKED_PIN = re.compile(rf"(?<!\w){_PIN_WORD}\S{{0,2}} ?(?:no\.?|number|नंबर)? ?(?:is|hai|:|-|=|है)* ?(\d{{3}} \d{{3}}|\d+)(?!\d)", re.I)
_SIX_DIGITS = re.compile(r"(?<![\w/-])(\d{3} ?\d{3})(?![\w/-])")
_ODD_NUMBER = re.compile(r"(?<![\w/-])(\d{5}|\d{7})(?![\w/-])")
_ANY_NUMBER = re.compile(r"(?<![\w/-])(\d{3} \d{3}|\d{3,8})(?![\w/-])")

_LANDMARK_FIRST = re.compile(r"^(.*?)(?:landmark|लैंडमार्क|லேண்ட்மார்க்|அடையாளம்)\s*(?:is|hai|:|-|=|है)*\s*(.+)$", re.I)
_LANDMARK_LAST = re.compile(r"^()(.+?)\s*(?: (?:ke|k) (?:paas|pas|pass|saamne|samne|peeche|piche|bagal)| (?:के|की) (?:पास|सामने|पीछे|बगल)"
                            r"|(?:அருகில்|அருகே|பக்கத்தில்|எதிரில்|எதிரே|பின்னால்| கிட்ட)| landmark).*$", re.I)
_NEAR = re.compile(r"^(.*?)(?<!\w)(?:near(?:by| to| the)?|nr|next to|beside|close to|adjacent to)\s+(.+)$", re.I)
_OPPOSITE = re.compile(r"^(.*?)(?<!\w)((?:opposite|opp|behind|in front of)\s+.+)$", re.I)

_INTRO = re.compile(r"^(?:(?:the |my |new |full |correct |complete |right |sahi |mera |naya |pura |सही |पूरा |मेरा |नया |சரியான |என் |புதிய )*"
                    r"(?:address|pata|पता|முகவரி)\s*(?:is|hai|ye hai|to|:|-|=|है|यह है)+|it is|it's|its|this is|ye hai|yeh hai|यह है|இது|sorry|yes|haan|no(?!\.? ?\d)|"
                    r"actually|please|deliver (?:it )?to|(?:update|change)(?: it)?(?: to)?|i live (?:at|in)|हाँ|ஆம்|माफ़ कीजिए|மன்னிக்கவும்)(?!\w)[\s:,-]*", re.I)
_COMPLAINT = re.compile(r"wrong|incorrect|missing|incomplete|galat|adhura|गलत|ग़लत|अधूरा|தவறு", re.I)
_NUMBER_START = re.compile(r"^(?:no\.?\s*|#\s*)?[a-z]{0,3}[-/ ]?\d+[a-z]?(?:[/-]\w+)*(?!\w)", re.I)
# A segment with one of these is a sentence, not a piece of an address.
_CHATTER = ["i", "was", "not", "my", "me", "you", "am", "is", "are", "we", "main", "mera", "nahi", "tha", "thi", "hoon", "hai", "please", "thanks",
            "thank you", "deliver", "come", "send", "call", "update", "bhej", "aa jao", "change", "cancel", "sorry", "rs", "rupees", "paid", "pay", "cash",
            "मैं", "नहीं", "था", "है", "भेज", "धन्यवाद", "நான்", "இல்லை", "நன்றி", "அனுப்பு", "வாருங்கள்"]


@dataclass
class Address:
    line1: str | None = None
    landmark: str | None = None
    pincode: str | None = None      # 6 digits, starts with 1 to 9
    bad_pincode: str | None = None  # what they typed, if it can't be a pincode
    rest: str = ""                  # the message without the address parts


def parse_address(text: str, city: str = "", asking: str | None = None, expected: bool = False) -> Address:
    """Pull line1, landmark and pincode out of a message.

    Rules only: address text never goes to the LLM. `asking` is the part the bot
    just asked for; `expected` is true when the conversation is about an address.
    """
    text = re.sub(r"[ \t]+", " ", ascii_digits(text)).strip()
    text = re.sub(r"\s*\n\s*", ", ", text)
    text = PHONE.sub(" ", text)  # a phone number is not a pincode or a house number
    found = Address()
    text = _take_pincode(text, found, asking, expected)

    text = re.sub(r"\bh\.? ?no\b\.?\s*", "H No ", text, flags=re.I)
    text = re.sub(r"\b(no|st|dr|opp|rd|nr)\.\s?", r"\1 ", text, flags=re.I)  # "No. 5" isn't a sentence end
    line1, rest = [], []
    for sentence in re.split(r"[.।!?](?:\s+|$)", text):
        inside_address = False
        for segment in re.split(r"[,;]", sentence):
            segment = segment.strip(" .-:")
            while _INTRO.match(segment):
                segment = _INTRO.sub("", segment, count=1).strip(" .-:")
            if not segment or segment.lower() == city.lower():
                continue
            if _COMPLAINT.search(segment) and not re.search(r"\d", segment):
                rest.append(segment)
                continue
            match = (_LANDMARK_FIRST.match(segment) or _LANDMARK_LAST.match(segment)
                     or _NEAR.match(segment) or _OPPOSITE.match(segment))
            if match and not found.landmark:
                found.landmark = re.sub(r"\s+(hai|है|please)$", "", match[2].strip(" .-:"), flags=re.I)[:100]
                segment = match[1].strip(" .-:")
                if not segment:
                    continue
            low = normalise(segment)
            chatter = has(low, _CHATTER) or has(low, _ALL_DAYS) or has(low, _ALL_SLOTS)
            if not chatter and (inside_address or _NUMBER_START.match(segment) or has(low, w.PLACE_WORDS)):
                inside_address = True
                line1.append(segment)
            else:
                rest.append(segment)
    found.line1 = ", ".join(line1)[:200] or None
    found.rest = ". ".join(rest)
    if asking == "landmark" and not found.landmark:
        _answer_is_landmark(found)
    return found


def _take_pincode(text: str, found: Address, asking: str | None, expected: bool) -> str:
    """Find the pincode, valid or not, and return the text without it."""
    patterns = [_MARKED_PIN, _SIX_DIGITS]
    if expected:
        patterns.append(_ODD_NUMBER)
    if asking == "pincode":
        patterns.append(_ANY_NUMBER)
    seen = []
    for pattern in patterns:
        for m in pattern.finditer(text):
            before = normalise(text[:m.start()]).split()[-1:]
            if pattern in (_ODD_NUMBER, _ANY_NUMBER) and before and has(before[0], w.PLACE_WORDS + ["no", "number"]):
                continue  # "Flat 10234" is a door, not a pincode
            seen.append((m.start(1), m[1].replace(" ", "")))
        text = pattern.sub(lambda m: " " * len(m[0]) if (m.start(1), m[1].replace(" ", "")) in seen else m[0], text)
    valid = [number for _, number in sorted(seen) if re.fullmatch(r"[1-9]\d{5}", number)]
    if valid:
        found.pincode = valid[-1]  # "not 411002, it is 411021"
    elif seen:
        found.bad_pincode = sorted(seen)[-1][1]
    return re.sub(rf"(?<!\w){_PIN_WORD}(?!\w)", " ", text, flags=re.I) if seen else text


def _answer_is_landmark(found: Address) -> None:
    """We asked "what is a landmark?" and got a bare "SBI ATM"."""
    if found.line1 and not re.search(r"\d", found.line1):
        found.landmark, found.line1 = found.line1, None
        return
    answer = normalise(found.rest)
    other = w.YES + w.NO + w.OFFTOPIC + w.ABUSE + w.MONEY + w.REFUSE_HARD + w.HUMAN + _CHATTER + _ALL_DAYS + _ALL_SLOTS
    if not found.line1 and answer and len(answer.split()) <= 8 and not has(answer, other):
        found.landmark, found.rest = found.rest[:100], ""


def mentions_address(text: str) -> bool:
    """True if a message may hold address details, so it must never go to the LLM."""
    parsed = parse_address(text, expected=True)
    return bool(parsed.line1 or parsed.landmark or parsed.pincode or parsed.bad_pincode
                or has(normalise(text), w.PLACE_WORDS + w.ADDRESS_WRONG))


# ---- putting it together --------------------------------------------------------------

@dataclass
class Understood:
    intent: str                     # see understand()
    day: dt.date | None = None
    slot: str | None = None
    address: Address | None = None
    money: bool = False             # also asked for a discount, refund or similar
    yes: bool = False
    no: bool = False
    language: str | None = None     # a language they asked for: "tamil please"


def understand(text: str, today: dt.date, *, reason: str = "", city: str = "",
               address_draft: bool = False, asking: str | None = None) -> Understood:
    """Intents: opt_out, address, abuse, human, who, offtopic, refuse, prepaid, reschedule,
    money, address_ok, no, yes, want, amount, item, language, confused, unknown."""
    low = normalise(text)
    # "Don't message me in Hindi" is about Hindi, not a STOP.
    if is_opt_out(without(low, w.NOT_THIS_LANGUAGE)):
        return Understood("opt_out")
    # Both come before the address rules, or "tamil" would be saved as a landmark.
    language, nothing_else = asked_language(low)
    if nothing_else:
        return Understood("language", language=language)
    if is_confused(low):
        return Understood("confused")

    expected = address_draft or reason == "ADDRESS_ISSUE"
    address = parse_address(text, city, asking, expected)
    has_pin = bool(address.pincode or address.bad_pincode)
    says_wrong = has(low, w.ADDRESS_WRONG) and re.search(
        "wrong|galat|missing|change|update|new|incomplete|incorrect|thap+u|thavaru|ma+t+h?(th)?(anum|u)|गलत|बदल|अधूरा|தவறு|மாற்ற", low)
    is_address = bool((expected and (address.line1 or address.landmark or has_pin))
                      or (address.line1 and (address.landmark or has_pin))
                      or (has_pin and has(low, w.ADDRESS_WRONG)) or says_wrong)

    # Inside an address message, look for a day only in the words around the address
    # ("Evening Star Apartments" is not a slot), and only trust a day with a slot.
    timing = address.rest if is_address else fix_spelling(low)
    day, slot = find_day(timing, today), find_slot(timing, just_asked=asking == "slot")
    day_and_slot = bool(day and slot)
    if is_address and not day_and_slot:
        day = slot = None

    # In an address message only the words around the address count: "near Discount Mart" asks for nothing.
    money = has(normalise(address.rest) if is_address else low, w.MONEY)
    wishes = without(without(low, w.MONEY), w.NOT_REFUSE)  # "paise wapas" isn't "wapas"; "don't cancel" isn't "cancel"
    refuse = has(wishes, w.REFUSE_HARD) or (has(wishes, w.REFUSE_SOFT) and not day_and_slot)
    prepaid = has(without(low, w.NOT_PREPAID), w.PREPAID)
    short = without(low, w.NO_PROBLEM)
    no = has(short, w.NO)
    yes = (has(low, w.YES) or _just_do_it(low)) and not no and not has(low, w.BUT + w.NOT_YES) and len(low.split()) <= 8

    facts = dict(day=day, slot=slot, money=money, yes=yes, no=no)
    useful = day_and_slot or refuse or prepaid

    if not is_address:
        facts["language"] = language
    if is_address and not refuse:
        return Understood("address", address=address, **facts)
    # Angry or off-topic only counts if there is nothing we can act on:
    # "you idiots, come tomorrow evening" is still a booking.
    # These come before the day check because "aaj match kaun jeeta" contains "aaj".
    if has(without(low, w.SCAM_QUESTION), w.ABUSE) and not useful:
        return Understood("abuse", **facts)
    if has(low, w.HUMAN) and not useful:
        return Understood("human", **facts)
    if has(low, w.WHO) and not useful:
        return Understood("who", **facts)
    if has(low, w.OFFTOPIC) and not useful:
        return Understood("offtopic", **facts)
    if refuse:
        return Understood("refuse", **facts)
    if prepaid:
        return Understood("prepaid", **facts)
    if day_and_slot:
        return Understood("reschedule", **facts)
    if money:
        return Understood("money", **facts)
    if day or slot:
        return Understood("reschedule", **facts)
    if has(without(low, w.NOT_AMOUNT), w.AMOUNT):
        return Understood("amount", **facts)
    if has(low, w.ITEM):
        return Understood("item", **facts)
    if has(low, w.ADDRESS_OK):
        return Understood("address_ok", **facts)
    if has(low, w.WANT) or has(low, w.NOT_REFUSE):
        return Understood("want", **facts)
    if no:
        return Understood("no", **facts)
    if yes:
        return Understood("yes", **facts)
    return Understood("language" if facts.get("language") else "unknown", **facts)
