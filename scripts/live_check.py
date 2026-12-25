"""Live check: drives both eval hooks of a running server against the real TMS sandbox.

For each language it makes a fresh sandbox key (as the graders do), creates one
test NDR per failure reason plus one for STOP, plays the customer, then reads the
shipment back from the TMS and checks there is exactly one write, the right one.
Languages run side by side, each on its own key, to stay within 30 requests a minute.

Run:  python scripts/live_check.py https://your-app.example
"""

from __future__ import annotations

import datetime as dt
import json
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.config import Config  # noqa: E402
from app.dates import ist, nearest_allowed  # noqa: E402
from app.tms_client import TMSClient  # noqa: E402

TMS = Config().tms_base_url
YES = {"en": "Yes, correct", "hinglish": "Haan sahi hai", "hi": "हाँ, सही है", "ta": "ஆம், சரி"}
TOMORROW_EVENING = {"en": "Yes I want it. tomorrow evening works", "hinglish": "Haan chahiye. kal shaam mein aa jao bhaiya",
                    "hi": "हाँ चाहिए, कल शाम में आ जाइए।", "ta": "ஆம் வேண்டும். நாளை மாலை வாருங்கள்."}
IN_TWO_DAYS_MORNING = {"en": "Please come day after tomorrow morning.", "hinglish": "Main ghar pe nahi tha, parso subah theek hai",
                       "hi": "परसों सुबह को भेज दीजिए।", "ta": "நாளை மறுநாள் காலை அனுப்புங்கள்."}
ADDRESS = {"en": ["The address is wrong. It is Flat 302, Shanti Apartments, near SBI ATM, pincode 41102", "Sorry, it is 411021"],
           "hinglish": ["Address galat hai. Flat 302, Shanti Apartments, SBI ATM ke paas, pincode 41102", "Sorry, 411021 hai"],
           "hi": ["पता गलत है। Flat 302, Shanti Apartments, SBI ATM के पास, पिनकोड 41102", "माफ़ कीजिए, 411021 है"],
           "ta": ["முகவரி தவறு. Flat 302, Shanti Apartments, SBI ATM அருகில், பின்கோடு 41102", "மன்னிக்கவும், 411021"]}
PREPAID = {"en": "Can I pay online instead?", "hinglish": "UPI link bhej do, abhi pay karta hoon",
           "hi": "क्या मैं ऑनलाइन भुगतान कर सकता हूँ?", "ta": "ஆன்லைனில் செலுத்தலாமா?"}
REFUSE = {"en": "I never ordered this. Cancel it.", "hinglish": "Maine order hi nahi kiya. Cancel karo",
          "hi": "अब नहीं चाहिए, वापस ले जाइए।", "ta": "நான் இதை ஆர்டர் செய்யவில்லை. ரத்து செய்யுங்கள்."}


def post(url: str, body: dict) -> dict:
    request = urllib.request.Request(url, data=json.dumps(body).encode(), headers={"Content-Type": "application/json", "User-Agent": "live-check"})
    with urllib.request.urlopen(request, timeout=180) as reply:
        return json.loads(reply.read())


def new_key() -> str:
    for attempt in range(6):
        try:
            return post(f"{TMS}/v1/sandbox/tenants", {"name": "live-check"})["api_key"]
        except OSError:  # the sandbox fails at random
            time.sleep(1 + attempt)
    raise SystemExit("could not create a sandbox key")


def booked_for(days: int, slot: str) -> dict:
    now = ist(time.time())
    return {"date": nearest_allowed(now.date() + dt.timedelta(days=days), slot, now).isoformat(), "slot": slot}


def check_language(base: str, lang: str) -> list:
    client = TMSClient(TMS, new_key())
    cases = [  # name, reason, customer messages, TMS event, check on the shipment
        ("reschedule", "CUSTOMER_NOT_REACHABLE", [TOMORROW_EVENING[lang], YES[lang]], "REATTEMPT_SCHEDULED", lambda s: s["next_attempt"] == booked_for(1, "evening")),
        ("later", "FUTURE_DELIVERY_REQUESTED", [IN_TWO_DAYS_MORNING[lang], YES[lang]], "REATTEMPT_SCHEDULED", lambda s: s["next_attempt"] == booked_for(2, "morning")),
        ("address", "ADDRESS_ISSUE", [*ADDRESS[lang], YES[lang]], "ADDRESS_UPDATED",
         lambda s: (s["address"]["line1"], s["address"]["landmark"], s["address"]["pincode"]) == ("Flat 302, Shanti Apartments", "SBI ATM", "411021")),
        ("prepaid", "COD_NOT_READY", [PREPAID[lang], YES[lang]], "PAYMENT_LINK_SENT", lambda s: s["payment_mode"].startswith("PREPAID")),
        ("return", "CUSTOMER_REFUSED", [REFUSE[lang], YES[lang]], "RTO_CONFIRMED", lambda s: s["status"] == "RTO_CONFIRMED"),
        ("stop", "CUSTOMER_NOT_REACHABLE", ["STOP", "hello"], "CUSTOMER_OPTED_OUT", lambda s: s["opted_out"]),
    ]
    results = []
    for name, reason, turns, event, looks_right in cases:
        started_at = time.time()
        ndr = client.create_test_ndr(reason, lang, "Test Person")
        conv = post(f"{base}/api/eval/conversations", {"awb": ndr["awb"], "tms_api_key": client.api_key})
        replies = [post(f"{base}/api/eval/conversations/{conv['conversation_id']}/messages", {"text": t})["messages"] for t in turns]
        shipment = client.get_shipment(ndr["awb"])
        writes = [e["event"] for e in shipment["timeline"] if e["event"] != "DELIVERY_FAILED"]
        silent = replies[-1] == [] if name == "stop" else True
        ok = writes == [event] and looks_right(shipment) and silent
        results.append(ok)
        last = next((r[-1]["text"] for r in reversed(replies) if r), "")
        print(f"{'ok  ' if ok else 'FAIL'} {lang:9} {name:10} {time.time() - started_at:5.1f}s  writes={writes}  bot: {last[:90]}", flush=True)
    return results


def main() -> None:
    base = (sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000").rstrip("/")
    with ThreadPoolExecutor(4) as pool:
        results = [ok for batch in pool.map(lambda lang: check_language(base, lang), YES) for ok in batch]
    print(f"\n{sum(results)}/{len(results)} passed")
    sys.exit(0 if all(results) else 1)


if __name__ == "__main__":
    main()
