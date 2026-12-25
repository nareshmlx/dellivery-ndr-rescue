"""Delivery dates: which days are allowed, and what to offer instead.

The rule from the client brief: today to 3 days ahead, no Sundays, slots
morning, afternoon, evening. "Today" always means today in India (IST), because
a server running on UTC is still on yesterday's date until 5:30 in the morning.
"""

from __future__ import annotations

import datetime as dt

IST = dt.timezone(dt.timedelta(hours=5, minutes=30))
MAX_DAYS_AHEAD = 3
SUNDAY = 6
# After this hour, the slot is over for today and can't be booked any more.
SLOT_ENDS = {"morning": 12, "afternoon": 16, "evening": 21}


def ist(timestamp: float) -> dt.datetime:
    return dt.datetime.fromtimestamp(timestamp, IST)


def problem_with(day: dt.date, slot: str | None, now: dt.datetime) -> str | None:
    """Why this day can't be booked: "past", "too_far", "sunday", "slot_over", or None if it can."""
    ahead = (day - now.date()).days
    if ahead < 0:
        return "past"
    if ahead > MAX_DAYS_AHEAD:
        return "too_far"
    if day.weekday() == SUNDAY:
        return "sunday"
    if ahead == 0 and slot and now.hour >= SLOT_ENDS[slot]:
        return "slot_over"
    return None


def nearest_allowed(day: dt.date, slot: str | None, now: dt.datetime) -> dt.date:
    """The next bookable day after `day`, or the last bookable one if we'd run past 3 days.

    Asked for Sunday on a Friday: offers Monday. Asked for Sunday on a Thursday:
    Monday is 4 days away, which the TMS refuses, so it offers Saturday.
    """
    allowed = [now.date() + dt.timedelta(days=n) for n in range(MAX_DAYS_AHEAD + 1)]
    allowed = [d for d in allowed if problem_with(d, slot, now) is None]
    later = [d for d in allowed if d >= day]
    return later[0] if later else allowed[-1]
