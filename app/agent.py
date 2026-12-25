"""The conversation agent: decides what to say and when to write to the TMS.

The web chat, the eval hooks, the poller and the 300-sample eval all use this
one class. The shape of every conversation is the same:

    opener -> customer answers -> draft -> read back -> customer says yes -> write

Nothing is written to the TMS before the customer says yes to the read-back, and
"done" is only sent after the TMS confirmed the write.

States: awaiting_reply, draft_pending (read-back sent), resolved, closed (abuse),
opted_out, needs_ops (waiting for the desk), human (desk has taken over).
"""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import logging
import re
import threading
import time
from collections import defaultdict

from app import templates, words
from app.config import ROOT
from app.dates import ist, nearest_allowed, problem_with
from app.masking import mask_for_llm
from app.templates import say, say_day, say_missing
from app.tms_client import TMSError, TransportError
from app.understand import Understood, detect_language, has, mentions_address, normalise, understand

log = logging.getLogger("agent")

OPEN_STATES = ("awaiting_reply", "draft_pending")
OPENERS = {"CUSTOMER_NOT_REACHABLE": "open_not_reachable", "FUTURE_DELIVERY_REQUESTED": "open_future_delivery",
           "ADDRESS_ISSUE": "open_address", "COD_NOT_READY": "open_cod", "CUSTOMER_REFUSED": "open_refused"}
# The bot may pick these up again if the customer comes back with something clear.
RESUMABLE = ("no_reply", "unclear", "asked_for_human", "tms_unavailable")
FACTS = ("amount", "item")  # questions the order itself answers
ACTIONABLE = ("reschedule", "address", "address_ok", "prepaid", "refuse", "want")


class DeskError(Exception):
    """The desk asked for something the rules don't allow. The text is shown to them."""


def tenant_of(api_key: str) -> str:
    """A short id for a TMS key, safe to store and log."""
    return hashlib.sha256(api_key.encode()).hexdigest()[:12]


def customer_hash(tenant: str, ndr: dict) -> str:
    """Who an opt-out belongs to: the phone number, stored only as a hash.

    Exception: every NDR made with POST /v1/sandbox/ndr (id NDRS...) carries the same
    phone number, so for those the AWB stands in for the customer.
    """
    who = ndr["awb"] if ndr["ndr_id"].startswith("NDRS") else ndr["customer"]["phone"]
    return hashlib.sha256(f"{tenant}:{who}".encode()).hexdigest()


def needs_an_answer(u: Understood, text: str) -> bool:
    """After a booking: a real question, or only "okay", "thanks", "bye"?"""
    low = normalise(text)
    long_and_unclear = u.intent == "unknown" and len(low.split()) > 3 and not has(low, words.THANKS)
    return "?" in text or has(low, words.QUESTION) or long_and_unclear


def first_name(ndr: dict) -> str:
    return (ndr["customer"]["name"].split() or [""])[0]


def load_brands() -> dict:
    return json.loads((ROOT / "config" / "brands.json").read_text(encoding="utf-8"))


class Agent:
    def __init__(self, store, client_for, config, llm=None, clock=time.time, brands=None):
        self.store = store
        self.client_for = client_for  # api key -> TMSClient
        self.config = config
        self.llm = llm
        self.clock = clock
        self.brands = brands or load_brands()
        self._locks = defaultdict(threading.RLock)  # one per conversation

    def now(self) -> dt.datetime:
        return ist(self.clock())

    def brand_rules(self, brand: str) -> dict:
        return {**self.brands["default"], **self.brands.get(brand, {})}

    # ---- starting a conversation -------------------------------------------------

    def start(self, ndr: dict, api_key: str) -> dict:
        """Open a conversation for one NDR and send the first message."""
        tenant = tenant_of(api_key)
        with self._locks[f"{tenant}:{ndr['ndr_id']}"]:
            old = self.store.latest_for_ndr(tenant, ndr["ndr_id"])
            if old and old["state"] in OPEN_STATES:
                if not old["last_customer_at"]:
                    return old  # same request twice: don't send the opener twice
                self.store.update(old["id"], state="closed", ops_reason="replaced by a newer conversation")
            language = ndr["customer"].get("preferred_language")
            if language not in self.brand_rules(ndr["brand"])["languages"]:
                language = "en"
            attempted = dt.datetime.fromisoformat(ndr["attempted_at"].replace("Z", "+00:00")).timestamp()
            conv = self.store.create_conversation(
                ndr_id=ndr["ndr_id"], awb=ndr["awb"], tenant=tenant, tms_key=api_key, brand=ndr["brand"],
                reason_code=ndr["reason_code"], language=language, state="awaiting_reply", ndr=ndr,
                attempted_at=attempted)
            self.store.add_event(conv, "ndr_received", {"reason": ndr["reason_code"], "attempt": ndr["attempt_no"],
                                                        "remark": ndr["courier_remark"]})
            if self._is_opted_out(conv):
                self.store.update(conv["id"], state="opted_out")
                self.store.add_event(conv, "not_contacted_opted_out")
            else:
                for text in self._opener(conv):
                    self._send(conv, text)
            return self.store.get(conv["id"])

    def _opener(self, conv: dict) -> list:
        """Two short messages, the way a person would type them: hello, then the question."""
        ndr, lang = conv["ndr"], conv["language"]
        formal = self.brand_rules(conv["brand"])["tone"] == "formal"
        item = ndr["items"][0]["name"] if ndr.get("items") else "parcel"
        key = OPENERS.get(conv["reason_code"], "open_not_reachable")
        question = say(key, lang, missing=say_missing(self._missing_address(conv, {}), lang))
        return [say("greeting_formal" if formal else "greeting", lang, name=first_name(ndr), brand=conv["brand"], item=item),
                question + "\n\n" + say("stop_hint", lang)]

    # ---- a customer message ----------------------------------------------------------

    def handle_message(self, conv_id: str, text: str) -> list:
        """Act on one customer message and return the bot's replies.

        The lock means two messages in one conversation are handled one after the
        other, so a double tap on "yes" can't start two writes.
        """
        with self._locks[conv_id]:
            conv = self.store.get(conv_id)
            self.store.add_message(conv_id, "in", text)
            seen = self.store.messages(conv_id)[-1]["id"]
            self.store.update(conv_id, last_customer_at=self.clock())
            self.store.add_event(conv, "customer_message")
            self._react(conv, text)
            return [m["text"] for m in self.store.messages(conv_id) if m["id"] > seen and m["direction"] == "out"]

    def _react(self, conv: dict, text: str) -> None:
        # 1. Opt-out comes before everything, takeover included.
        if self._is_opted_out(conv):
            return
        draft = conv["draft"] or {}
        # Waiting for a time of day? Then a bare "2" is a time.
        asking = draft.get("asking") or ("slot" if draft.get("day") and not draft.get("slot") else None)
        u = understand(text, self.now().date(), reason=conv["reason_code"], city=conv["ndr"]["address"]["city"],
                       address_draft=draft.get("action") == "address", asking=asking)
        if u.intent == "opt_out":
            return self._opt_out(conv)
        # 2. The desk has the chat: stay quiet.
        if conv["takeover"]:
            return
        # 3. Answer in the language they just used, or keep to the one they asked for.
        asked = u.intent == "language" or u.language
        keep = not asked and self._happened(conv, "language_chosen")
        language = None if keep else u.language or detect_language(text)
        if language and language != conv["language"] and language in self.brand_rules(conv["brand"])["languages"]:
            self.store.update(conv["id"], language=language)
            conv["language"] = language
        if asked:
            self.store.add_event(conv, "language_chosen", {"language": conv["language"]})
        # 4. Only if the rules found nothing: ask the LLM, with masked text. Never when the
        #    message or the conversation is about an address.
        if (u.intent == "unknown" and self.llm and conv["reason_code"] != "ADDRESS_ISSUE"
                and draft.get("action") != "address" and not mentions_address(text)):
            # A fixed description, not our real question: a read-back can contain the address.
            waiting_for = f"yes or no to: {draft['action']}" if conv["state"] == "draft_pending" else conv["reason_code"]
            u = self.llm.understand(conv["id"], mask_for_llm(text, conv["ndr"]), waiting_for, self.now().date())
            self.store.add_event(conv, "llm_used", {"intent": u.intent})
            if u.intent == "opt_out":
                return self._opt_out(conv)
        log.info("understood intent=%s day=%s slot=%s address=%s language=%s conv=%s", u.intent, u.day, u.slot,
                 "yes" if u.address else "no", conv["language"], conv["id"])
        # 5. Conversations that are already finished.
        if conv["state"] not in OPEN_STATES and not self._reopen(conv, u, text):
            return
        self._decide(conv, u, short=len(text.split()) <= 3)

    def _reopen(self, conv: dict, u: Understood, text: str) -> bool:
        """A message after the end. Returns True if the normal flow should carry on."""
        state = conv["state"]
        if u.intent in FACTS:
            if state != "closed":
                self._send(conv, self._fact(conv, u.intent))
            return False
        if state == "closed":  # ended after abuse: only carry on if they now want something
            return u.intent in ACTIONABLE
        if state == "needs_ops":
            if conv["ops_reason"] in RESUMABLE and (u.intent in ACTIONABLE or (u.yes and conv["draft"])):
                return True
            if u.intent == "language" and conv["ops_reason"] in ("unclear", "no_reply"):
                return True  # the language was the problem
            if not self._told_about_desk(conv):  # say it once, not every time
                self._say(conv, "handoff")
            return False
        # resolved
        written = {w["action"]: w["payload"] for w in self.store.writes(conv["id"]) if w["status"] == "confirmed"}
        if u.intent == "money":
            self._say(conv, "no_promise")
        elif u.intent == "human":
            self._to_ops(conv, "asked_for_human")
        elif u.intent == "language":
            self._say(conv, "language_ok")
            if "reattempt" in written:
                self._say_booking(conv, written["reattempt"])
        elif u.intent in ("reschedule", "address", "prepaid", "refuse"):
            booked = written.get("reattempt")
            if u.intent == "reschedule" and not booked and "rto" not in written:
                return True  # address or payment is fixed, now they also pick a day
            same_day = booked and u.day in (None, dt.date.fromisoformat(booked["date"])) and u.slot in (None, booked["slot"])
            if u.intent == "reschedule" and same_day:
                self._say_booking(conv, booked)
            else:  # changed their mind after the write: a person decides, not a second write
                self._to_ops(conv, "changed_after_booking")
        elif u.intent == "who":
            self._say(conv, "who_am_i", brand=conv["brand"])
        elif u.intent == "want":  # "when will it come?", "yes I want it"
            if "rto" in written:
                self._to_ops(conv, "changed_after_booking")
            elif "reattempt" in written:
                self._say_booking(conv, written["reattempt"])
            else:
                self._say(conv, "offer_day")
        elif u.intent != "abuse":
            if u.intent == "confused" or (u.intent != "offtopic" and needs_an_answer(u, text)):
                self._to_ops(conv, "question_after_booking", written.get("reattempt"))  # a person may know
            else:
                self._goodbye(conv)
        return False

    def _say_booking(self, conv: dict, booked: dict, key: str = "done_reattempt") -> None:
        when = say_day(dt.date.fromisoformat(booked["date"]), conv["language"], self.now().date(), booked["slot"])
        self._say(conv, key, when=when)

    def _told_about_desk(self, conv: dict) -> bool:
        """Since the chat went to the desk, have we said so in the language they use now?"""
        since = max(e["created_at"] for e in self.store.events(conv["id"]) if e["kind"] == "handed_to_desk")
        known = [say(key, conv["language"]) for key in ("handoff", "cannot_answer")]
        return any(m["text"] in known and m["created_at"] >= since for m in self.store.messages(conv["id"]))

    def _fact(self, conv: dict, question: str) -> str:
        """"399 ah?", "which order?": answered from the order, in the state it is in now."""
        ndr, lang = conv["ndr"], conv["language"]
        if question == "item":
            items = ", ".join(i["name"] for i in ndr.get("items") or []) or "parcel"
            return say("which_item", lang, brand=conv["brand"], item=items)
        done = {w["action"] for w in self.store.writes(conv["id"]) if w["status"] == "confirmed"}
        key = "amount_return" if "rto" in done else "amount_online" if "prepaid" in done else "amount_cash"
        return say(key, lang, amount=ndr.get("cod_amount"))

    def _happened(self, conv: dict, kind: str) -> bool:
        return any(e["kind"] == kind for e in self.store.events(conv["id"]))

    def _goodbye(self, conv: dict) -> None:
        """Say goodbye once per chat. After that "okay" and "thanks" need no answer."""
        goodbyes = templates.TEXT["all_set"].values()
        if not any(m["text"] in goodbyes for m in self.store.messages(conv["id"]) if m["direction"] == "out"):
            self._say(conv, "all_set")

    def _decide(self, conv: dict, u: Understood, short: bool) -> None:
        """The heart of the agent: one intent in, one next step out."""
        draft = dict(conv["draft"] or {})
        action = draft.get("action")
        pending = conv["state"] == "draft_pending" and bool(draft)  # they have seen a read-back
        if u.intent != "unknown" and conv["unclear_count"]:
            self.store.update(conv["id"], unclear_count=0)

        if u.intent == "abuse":
            self.store.update(conv["id"], state="closed", draft=None, ops_reason="abusive")
            self.store.add_event(conv, "closed_politely")
            return self._say(conv, "close", desk=self.config.desk_contact)
        if u.intent == "human":
            return self._to_ops(conv, "asked_for_human")
        if u.intent == "language":  # same question again, now in their language
            message = say("language_ok", conv["language"]) + " " + self._question(conv, draft)
            return self._wait(conv, draft, message, ready=self._is_complete(conv, draft))
        if u.intent == "confused" and not self._happened(conv, "explained"):  # explain once, then treat it as unclear
            self.store.add_event(conv, "explained")
            return self._send(conv, say("explain", conv["language"], brand=conv["brand"]) + "\n\n" + self._question(conv, draft))
        if u.intent in ("unknown", "confused"):
            if conv["unclear_count"] >= 1:
                return self._to_ops(conv, "unclear")
            self.store.update(conv["id"], unclear_count=1)
            return self._send(conv, say("clarify", conv["language"]) + " " + self._question(conv, draft))
        if u.intent == "who":  # sounds friendly, but never pretends to be a person
            return self._send(conv, say("who_am_i", conv["language"], brand=conv["brand"]) + "\n\n" + self._question(conv, draft))
        if u.intent in FACTS:
            return self._send(conv, self._fact(conv, u.intent) + " " + self._question(conv, draft))
        if u.intent == "offtopic":
            return self._send(conv, say("offtopic", conv["language"], brand=conv["brand"]) + " " + self._question(conv, draft))
        if u.money:
            self._say(conv, "no_promise")
            if u.intent == "money":
                return self._send(conv, self._question(conv, draft)) if pending else None

        # "Yes" confirms only what they have already seen. "Yes, tomorrow evening" with
        # nothing pending, or with a different day pending, is new information.
        new_details = (u.address is not None or (u.day and u.day.isoformat() != draft.get("day"))
                       or (u.slot and u.slot != draft.get("slot")))
        same_wish = {"yes": True, "refuse": action == "rto", "prepaid": action == "prepaid",
                     "reschedule": bool(draft.get("day")), "want": action != "rto"}.get(u.intent, False)
        # "If they insist, we mark RTO": repeating the refusal after the read-back counts as a yes.
        insists = u.intent == "refuse" and action == "rto"
        if pending and same_wish and not new_details and (u.yes or insists):
            return self._commit(conv, draft)

        if u.intent == "refuse":
            draft = {"action": "rto"}
        elif u.intent == "prepaid":
            draft = {"action": "prepaid", **self._timing(u, draft)}
        elif u.intent == "address":
            draft = {**(draft if action == "address" else {"action": "address"}), **self._timing(u, draft)}
            self._merge_address(conv, draft, u.address)
        elif u.intent == "reschedule":
            if action not in ("address", "prepaid") or (action == "prepaid" and u.no):
                draft["action"] = "reattempt"
            draft.update(self._timing(u, draft))
        elif u.intent == "address_ok":
            draft = {"action": "reattempt", **self._timing(u, draft)}
        elif u.intent == "no" and not draft and short and conv["reason_code"] == "CUSTOMER_NOT_REACHABLE":
            draft = {"action": "rto"}  # "do you still want it?" - "no"
        elif action == "rto" and u.intent in ("no", "want"):
            draft = {"action": "reattempt"}  # don't send it back, so deliver it
        elif u.intent == "no" and pending:  # the read-back was wrong: start that part again
            draft = {"action": action} if action in ("reattempt", "address") else {}
        elif u.intent == "want" and not draft and conv["reason_code"] in ("CUSTOMER_NOT_REACHABLE", "FUTURE_DELIVERY_REQUESTED", "CUSTOMER_REFUSED"):
            draft = {"action": "reattempt"}
        elif u.intent == "yes" and not draft and conv["reason_code"] in ("CUSTOMER_NOT_REACHABLE", "FUTURE_DELIVERY_REQUESTED"):
            draft = {"action": "reattempt"}
        self._next_step(conv, draft, u)

    @staticmethod
    def _timing(u: Understood, draft: dict) -> dict:
        """Day and slot from this message, or else from the draft."""
        timing = {"day": u.day.isoformat() if u.day else draft.get("day"), "slot": u.slot or draft.get("slot")}
        return {k: v for k, v in timing.items() if v}

    # ---- the draft: ask for what is missing, then read it back ------------------------------

    def _next_step(self, conv: dict, draft: dict, u: Understood | None = None) -> None:
        action, lang = draft.get("action"), conv["language"]
        draft.pop("asking", None)
        if action and action not in self.brand_rules(conv["brand"])["allowed_actions"]:
            return self._to_ops(conv, "not_allowed_for_brand")
        if action == "address":
            try:
                problem = self._check_pincode(conv, draft, u.address.bad_pincode if u and u.address else None)
            except (TMSError, TransportError):
                self.store.update(conv["id"], draft=draft)
                return self._to_ops(conv, "tms_unavailable")
            if problem:
                return self._wait(conv, {**draft, "asking": "pincode"}, problem)
            missing = self._missing_address(conv, draft)
            if missing:
                draft["asking"] = missing[0]
        if action in ("address", "prepaid") and not (draft.get("day") and draft.get("slot")):
            draft.pop("day", None), draft.pop("slot", None)  # half a booking is no use here
        notes = []
        if draft.get("day"):
            day, slot, now = dt.date.fromisoformat(draft["day"]), draft.get("slot"), self.now()
            problem = problem_with(day, slot, now)
            if problem:
                notes.append(say(f"note_{problem}", lang))
                draft["day"] = nearest_allowed(day, slot, now).isoformat()
        question = self._question(conv, draft, moved=bool(notes))
        ready = self._is_complete(conv, draft)
        if draft.get("asking") == "line1" and draft.get("line1"):
            draft["no_number_ok"] = True  # asked for the house number once; some houses only have a name
        self._wait(conv, draft, " ".join(notes + [question]), ready)

    def _wait(self, conv: dict, draft: dict, message: str, ready: bool = False) -> None:
        self.store.update(conv["id"], draft=draft or None, state="draft_pending" if ready else "awaiting_reply", ops_reason=None)
        if ready:
            self.store.add_event(conv, "read_back", {"action": draft["action"]})
        self._send(conv, message)

    def _is_complete(self, conv: dict, draft: dict) -> bool:
        action = draft.get("action")
        if action == "reattempt":
            return bool(draft.get("day") and draft.get("slot"))
        if action == "address":
            return not self._missing_address(conv, draft)
        return action in ("prepaid", "rto")

    def _question(self, conv: dict, draft: dict, moved: bool = False) -> str:
        """What we are waiting for: a missing detail, a yes to the read-back, or a first answer."""
        lang, action, address = conv["language"], draft.get("action"), conv["ndr"]["address"]
        slot = draft.get("slot")
        day = say_day(dt.date.fromisoformat(draft["day"]), lang, self.now().date(), slot) if draft.get("day") else None
        # "We're closed on Sundays. The closest I can do is Monday morning."
        booking = "read_moved" if moved else "read_reattempt"
        if self._is_complete(conv, draft):
            if action == "reattempt":
                lines = [say(booking, lang, when=day)]
                if conv["reason_code"] == "ADDRESS_ISSUE" and not self._address_written(conv):
                    lines.append(say("read_same_address", lang, **{f: address[f] for f in ("line1", "city", "pincode")}))
            elif action == "address":
                lines = [say("read_address", lang, city=address["city"], **{f: draft[f] for f in ("line1", "landmark", "pincode")})]
            else:
                lines = [say(f"read_{action}", lang, brand=conv["brand"])]
            if action in ("address", "prepaid") and day and slot:
                lines.append(say(booking, lang, when=day))
            return ("\n" if action == "address" else " ").join(lines + [say(f"confirm_{action}", lang)])
        if action == "address" or (not action and conv["reason_code"] == "ADDRESS_ISSUE"):
            return say("ask_address", lang, missing=say_missing(self._missing_address(conv, draft), lang))
        if day:
            return say("ask_slot", lang, day=day)
        if slot:
            return say("ask_day", lang, slot=templates.SLOTS[slot][lang])
        if not action and conv["reason_code"] == "COD_NOT_READY":
            return say("ask_pay_or_slot", lang)
        if not action and conv["reason_code"] == "CUSTOMER_REFUSED":
            return say("ask_deliver_or_return", lang)
        return say("ask_day_slot", lang)

    # ---- addresses ------------------------------------------------------------------------------

    def _merge_address(self, conv: dict, draft: dict, address) -> None:
        if address is None:
            return
        if address.line1:
            before = draft.get("line1") or conv["ndr"]["address"]["line1"]
            draft["line1"] = address.line1
            if re.fullmatch(r"\D*\d+\w?", address.line1) and len(address.line1.split()) <= 3:
                # Just "House 14": keep the street or area we already have, without its old number.
                area = [part.strip() for part in before.split(",") if not re.search(r"\d", part)]
                draft["line1"] = ", ".join([address.line1] + area)
        if address.landmark:
            draft["landmark"] = address.landmark
        if address.pincode:
            draft["pincode"] = address.pincode
        elif address.bad_pincode:
            draft.pop("pincode", None)

    def _missing_address(self, conv: dict, draft: dict) -> list:
        """House number, landmark and pincode are all needed (NDR desk lead, kick-off call)."""
        remark = conv["ndr"].get("courier_remark", "").lower()
        if "line1" not in draft and draft.get("action") == "address" and ("pincode" in remark or "landmark" in remark):
            draft["line1"] = conv["ndr"]["address"]["line1"]  # the courier had no problem with this part
        missing = [part for part in ("line1", "landmark", "pincode") if not draft.get(part)]
        if draft.get("line1") and not re.search(r"\d", draft["line1"]) and not draft.get("no_number_ok"):
            missing.insert(0, "line1")
        if not draft.get("action"):  # opener: ask first for what the courier said was wrong
            first = next((p for p, word in {"line1": "house", "landmark": "landmark", "pincode": "pincode"}.items() if word in remark), None)
            missing.sort(key=lambda p: p != first)
        return missing

    def _check_pincode(self, conv: dict, draft: dict, bad: str | None) -> str | None:
        """Returns what to say if the pincode is wrong, or None if it's fine or not given yet."""
        lang, pin = conv["language"], draft.get("pincode")
        if bad and not pin:
            return say("bad_pincode", lang, pin=bad)
        if not pin or draft.get("pincode_ok") == pin:
            return None
        served = self.client_for(conv["tms_key"]).pincode_serviceable(pin)
        self.store.add_event(conv, "pincode_checked", {"served": served})
        if served:
            draft["pincode_ok"] = pin
            return None
        del draft["pincode"]
        return say("pincode_not_served", lang, pin=pin)

    def _address_written(self, conv: dict) -> bool:
        return any(w["action"] == "address" and w["status"] == "confirmed" for w in self.store.writes(conv["id"]))

    # ---- write-back -----------------------------------------------------------------------------------

    def _commit(self, conv: dict, draft: dict) -> None:
        """The customer said yes. Write to the TMS, and say "done" only once it is."""
        if draft.get("day") and draft.get("slot"):
            if problem_with(dt.date.fromisoformat(draft["day"]), draft["slot"], self.now()):
                return self._next_step(conv, draft)  # they said yes a day later: offer a new day
        self.store.add_event(conv, "customer_confirmed", {"action": draft["action"]})
        for action, payload in self._writes_for(conv, draft):
            if not self._write(conv, action, payload):
                return
        booked = bool(draft.get("day") and draft.get("slot")) and draft["action"] != "rto"
        self.store.update(conv["id"], state="resolved", draft=None, ops_reason=None, resolved_at=conv["resolved_at"] or self.clock(),
                          outcome=conv["outcome"] or draft["action"])
        self.store.add_event(conv, "resolved", {"outcome": draft["action"]})
        lang, lines = conv["language"], []
        if draft["action"] != "reattempt":
            lines.append(say(f"done_{draft['action']}", lang, brand=conv["brand"]))
        if booked:
            when = say_day(dt.date.fromisoformat(draft["day"]), lang, self.now().date(), draft["slot"])
            lines.append(say("done_reattempt", lang, when=when))
            amount = conv["ndr"].get("cod_amount")
            paying_online = any(w["action"] == "prepaid" and w["status"] == "confirmed" for w in self.store.writes(conv["id"]))
            if amount and not paying_online:
                lines.append(say("keep_cash", lang, amount=amount))
        self._send(conv, " ".join(lines))
        if draft["action"] in ("address", "prepaid") and not booked:
            self._say(conv, "offer_day")

    def _writes_for(self, conv: dict, draft: dict) -> list:
        """The TMS writes behind one confirmed draft: the fix itself, plus the day if they gave one."""
        writes = []
        if draft["action"] == "address":
            writes.append(("address", {"line1": draft["line1"], "landmark": draft["landmark"],
                                       "city": conv["ndr"]["address"]["city"], "pincode": draft["pincode"]}))
        elif draft["action"] == "prepaid":
            writes.append(("prepaid", {}))
        elif draft["action"] == "rto":
            writes.append(("rto", {"reason": "Customer confirmed the return on chat"}))
        if draft["action"] != "rto" and draft.get("day") and draft.get("slot"):
            writes.append(("reattempt", {"date": draft["day"], "slot": draft["slot"]}))
        return writes

    def _write(self, conv: dict, action: str, payload: dict) -> bool:
        """One write, at most once. The row is saved before the TMS is called.

        The key is the same for every try, and also after a crash and restart, so
        neither the TMS nor our own table will accept the same write twice.
        """
        key = f"{conv['tenant']}:{conv['ndr_id']}:{action}"
        row = self.store.begin_write(key, conv["id"], action, payload)
        if row["status"] == "confirmed":
            if row["payload"] == payload:
                return True  # already done: don't call the TMS again
            self._to_ops(conv, "changed_after_booking")
            return False
        self.store.update_write(key, conversation_id=conv["id"], payload=payload, status="pending", error=None)
        self.store.add_event(conv, "write_requested", {"action": action})
        client, extra = self.client_for(conv["tms_key"]), {"idem_key": key, "on_event": lambda kind, d: self.store.add_event(conv, kind, d)}
        awb = conv["awb"]
        try:
            if action == "reattempt":
                result = client.reattempt(awb, payload["date"], payload["slot"], note="Confirmed by customer on chat", **extra)
            elif action == "address":
                result = client.update_address(awb, **payload, **extra)
            elif action == "prepaid":
                result = client.switch_to_prepaid(awb, **extra)
            elif action == "rto":
                result = client.mark_rto(awb, payload["reason"], **extra)
            else:
                result = client.opt_out(awb, **extra)
        except (TMSError, TransportError) as e:
            self.store.update_write(key, status="failed", error=str(e)[:300])
            if getattr(e, "code", "") == "OPTED_OUT":  # opted out somewhere else: respect it, say nothing
                self.store.add_opt_out(customer_hash(conv["tenant"], conv["ndr"]), awb)
                self.store.update(conv["id"], state="opted_out", draft=None)
            elif action != "opt_out":
                self._to_ops(conv, "write_failed")
            return False
        self.store.update_write(key, status="confirmed", tries=result["tries"])
        return True

    def finish_interrupted_writes(self) -> None:
        """After a restart: finish writes that were cut off. Safe, because the key is the same."""
        for row in self.store.query("SELECT * FROM writes WHERE status = 'pending' OR (status = 'failed' AND action = 'opt_out')"):
            with self._locks[row["conversation_id"]]:
                conv = self.store.get(row["conversation_id"])
                if row["action"] == "opt_out":
                    self._write(conv, "opt_out", {})  # legal's rule: keep trying until the TMS has it
                elif conv["state"] == "draft_pending" and conv["draft"]:
                    self._commit(conv, conv["draft"])

    # ---- opt-out ------------------------------------------------------------------------------------------

    def _is_opted_out(self, conv: dict) -> bool:
        return self.store.is_opted_out(customer_hash(conv["tenant"], conv["ndr"]))

    def _opt_out(self, conv: dict) -> None:
        """Remember it here first, so nothing else goes out even if the TMS is down."""
        self.store.add_opt_out(customer_hash(conv["tenant"], conv["ndr"]), conv["awb"])
        self.store.update(conv["id"], state="opted_out", draft=None, takeover=0)
        self.store.add_event(conv, "opted_out")
        self._write(conv, "opt_out", {})
        self._send(conv, say("opted_out", conv["language"]), last_word=True)

    # ---- sending ----------------------------------------------------------------------------------------------

    def _say(self, conv: dict, key: str, **values) -> None:
        self._send(conv, say(key, conv["language"], **values))

    def _send(self, conv: dict, text: str, last_word: bool = False) -> None:
        """The only way a bot message leaves. Checks the opt-out list and the no-promise rule every time."""
        if self._is_opted_out(conv) and not last_word:
            return
        # Their own words (a landmark called "Discount Mart") are not a promise by us.
        ours, draft = text, self.store.get(conv["id"])["draft"] or {}
        for theirs in (draft.get("line1"), draft.get("landmark"), conv["ndr"]["address"]["line1"], conv["brand"]):
            ours = ours.replace(theirs, "") if theirs else ours
        if templates.promises_money(ours):
            log.error("blocked a bot message that mentioned money, conversation %s", conv["id"])
            self.store.add_event(conv, "message_blocked", {"why": "money promise"})
            text = say("no_promise", conv["language"])
        self.store.add_message(conv["id"], "out", text)
        now = self.clock()
        self.store.update(conv["id"], last_bot_at=now, first_contact_at=self.store.get(conv["id"])["first_contact_at"] or now)

    def _to_ops(self, conv: dict, reason: str, booked: dict | None = None) -> None:
        self.store.update(conv["id"], state="needs_ops", ops_reason=reason)
        self.store.add_event(conv, "handed_to_desk", {"reason": reason})
        self._say(conv, "cannot_answer" if reason == "question_after_booking" else "handoff")
        if booked:  # the question doesn't touch the booking, so say it's safe
            self._say_booking(conv, booked, "still_booked")

    # ---- no reply: one reminder, then the desk --------------------------------------------------------------------

    def tick(self) -> None:
        """Called every few seconds by the reminder loop."""
        now = self.clock()
        due = self.store.query(
            "SELECT id FROM conversations WHERE state IN ('awaiting_reply','draft_pending') AND takeover = 0 "
            "AND ((reminder_sent_at IS NULL AND last_bot_at <= ?) OR (reminder_sent_at IS NOT NULL AND last_bot_at <= ?))",
            [now - self.config.reminder_after_minutes * 60, now - self.config.handoff_after_minutes * 60])
        for row in due:
            with self._locks[row["id"]]:
                conv = self.store.get(row["id"])  # read again: they may have replied while we waited
                if conv["state"] not in OPEN_STATES or conv["takeover"] or (conv["last_customer_at"] or 0) > conv["last_bot_at"]:
                    continue
                if self._is_opted_out(conv):
                    self.store.update(conv["id"], state="opted_out", draft=None)
                elif conv["resolved_at"]:  # already fixed, they just didn't pick a day as well
                    self.store.update(conv["id"], state="resolved", draft=None)
                elif conv["reminder_sent_at"] is None:
                    self.store.update(conv["id"], reminder_sent_at=now)
                    self.store.add_event(conv, "reminder_sent")
                    self._send(conv, say("reminder", conv["language"], name=first_name(conv["ndr"]), brand=conv["brand"]) + " " + self._question(conv, conv["draft"] or {}))
                else:  # quiet handover: "we don't spam"
                    self.store.update(conv["id"], state="needs_ops", ops_reason="no_reply")
                    self.store.add_event(conv, "handed_to_desk", {"reason": "no_reply"})

    # ---- the desk -----------------------------------------------------------------------------------------------------

    def take_over(self, conv_id: str) -> None:
        with self._locks[conv_id]:
            conv = self.store.get(conv_id)
            if self._is_opted_out(conv):
                raise DeskError("This customer opted out. Nobody may message them.")
            self.store.update(conv_id, takeover=1, state="human")
            self.store.add_event(conv, "desk_took_over")

    def hand_back(self, conv_id: str) -> None:
        with self._locks[conv_id]:
            conv = self.store.get(conv_id)
            if not conv["takeover"]:
                raise DeskError("The bot already has this conversation.")
            # The draft may be out of date after the desk's chat, so the bot starts fresh.
            self.store.update(conv_id, takeover=0, draft=None, ops_reason=None, last_bot_at=self.clock(),
                              state="resolved" if conv["resolved_at"] else "awaiting_reply")
            self.store.add_event(conv, "desk_handed_back")

    def desk_message(self, conv_id: str, text: str) -> None:
        with self._locks[conv_id]:
            conv = self.store.get(conv_id)
            if self._is_opted_out(conv):
                raise DeskError("This customer opted out. Nobody may message them.")
            if not conv["takeover"]:
                raise DeskError("Take over the conversation first.")
            if templates.promises_money(text):
                raise DeskError("Not sent: nobody can promise refunds, discounts or free delivery.")
            self.store.add_message(conv_id, "desk", text)
            self.store.add_event(conv, "desk_message")
            self.store.update(conv_id, last_bot_at=self.clock())
