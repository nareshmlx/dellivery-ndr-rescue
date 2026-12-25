"""Hides personal details before text leaves our system or reaches a log file.

Legal's rule from the kick-off call: no customer phone numbers or addresses in
third-party AI logs. mask_for_llm() is used on every message the LLM sees.
MaskingFilter is a safety net on our own logs; the code also simply avoids
logging message text at all.
"""

from __future__ import annotations

import logging
import re
import unicodedata

# 98765 43210, +91-9876543210, 09876543210
PHONE = re.compile(r"(?<![\w])(?:\+?91[\s-]?|0)?[6-9]\d{4}[\s-]?\d{5}(?!\d)")
PIN = re.compile(r"(?<!\w)\d{3}\s?\d{2,3}(?!\d)")
EMAIL = re.compile(r"\S+@\S+")
API_KEY = re.compile(r"\b(?:tms|sk|gsk)[-_][\w-]{8,}")
LONG_NUMBER = re.compile(r"(?<!\w)\d{7,}(?!\d)")  # any other long number: could be a phone or a card
# "my name is Asha", "mera naam Asha hai", "मेरा नाम आशा है", "என் பெயர் ஆஷா"
SAID_NAME = re.compile(r"(my name is|mera naam|naam|मेरा नाम|என் பெயர்)\s+\S+", re.I)


def ascii_digits(text: str) -> str:
    """Turn ४११०२१ or ௪௧௧ into 411021, so one set of number rules is enough."""
    return "".join(str(unicodedata.digit(c)) if c.isdigit() and not c.isascii()
                   and unicodedata.digit(c, None) is not None else c for c in text)


def mask_numbers(text: str) -> str:
    text = PHONE.sub("<PHONE>", ascii_digits(text))
    text = LONG_NUMBER.sub("<NUMBER>", text)
    return PIN.sub("<PIN>", text)


def mask_for_llm(text: str, ndr: dict) -> str:
    """Replace the customer's name, address, phone and pincode with placeholders."""
    customer, address = ndr.get("customer") or {}, ndr.get("address") or {}
    # The whole address first, then its parts ("108, Civil Lines" -> "Civil Lines").
    line1 = address.get("line1") or ""
    pieces = [line1] + [p.strip() for p in line1.split(",")] + [address.get("landmark") or ""]
    for piece in sorted(pieces, key=len, reverse=True):
        if len(piece) >= 3:
            text = re.sub(re.escape(piece), "<ADDR>", text, flags=re.I)
    name = customer.get("name") or ""
    for part in sorted([name] + name.split(), key=len, reverse=True):
        if len(part) >= 3:
            text = re.sub(r"(?<!\w)" + re.escape(part) + r"(?!\w)", "<NAME>", text, flags=re.I)
    text = SAID_NAME.sub(r"\1 <NAME>", text)
    text = EMAIL.sub("<EMAIL>", text)
    return mask_numbers(text)


class MaskingFilter(logging.Filter):
    """Rewrites every log line: long numbers and API keys never reach the log."""

    def filter(self, record: logging.LogRecord) -> bool:
        text = API_KEY.sub(lambda m: "****" + m.group(0)[-4:], record.getMessage())
        record.msg, record.args = mask_numbers(text), ()
        return True


def setup_logging() -> None:
    handler = logging.StreamHandler()
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s %(message)s"))
    handler.addFilter(MaskingFilter())
    logging.basicConfig(level=logging.INFO, handlers=[handler], force=True)
