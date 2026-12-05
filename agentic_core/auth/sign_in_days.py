"""W1710 (FU-1878, P4.2's pre-flight) - THE SIGN-IN DAYS, AND HOW MANY PEOPLE COME BACK.

The Owner's ruling of 2026-11-22 (P5.6, recorded by W1192): the return measurement, one sign-in day per person, is
built as a pre-flight of the invited stage; it keeps something about a person, so it is counted across people only.

THE STORE (sign_in_days.json, beside the users store): per account id (never the name), the distinct dates (UTC,
YYYY-MM-DD) on which the account signed in or renewed a sign-in. No time of day, no address, no device, no page; at
most one entry a day. It is written at a sign-in and at a renewal only (agentic_core/auth/core.py's login and refresh),
never on every request, and only with sign-in on. It is read whole (read_json_strict) under its own store_lock and
written whole (atomic_write_json); one that cannot be read whole is never written over. A day that cannot be recorded
never refuses the sign-in: it is said once in the log, with the reason and nothing of the person.

THE COUNT (GET /api/v1/auth/returns, an administrator's route): across people only, each figure with its denominator
and its window: the people with a sign-in day in the window, those with two or more distinct days in it, and those who
came back within 7 and within 30 days of their first day. Never a list, never a figure about one person. Its basis says
that only sign-in days are counted, which says a sign-in, not use. With sign-in off it answers NOT MEASURED with why.
How long the dates are kept is the Owner's to decide (W1716's register); a person's dates go with their erasure (W1717).
"""
from __future__ import annotations

import calendar
import logging
import time

from agentic_core.config import data_path

log = logging.getLogger("workstation.auth.sign_in_days")
_SAID: set = set()
BASIS = ("Counted from sign-in days alone: one entry an account a day, by its account id, on each day it signed in or "
         "renewed a sign-in, recorded only with sign-in on and only from W1710. A day says a sign-in, not use, and "
         "nothing here is about one person: each figure is a count across people, with its denominator.")
NOT_MEASURED = ("NOT MEASURED: sign-in is off on this platform (single-user mode), so no sign-in day is recorded and "
                "no one's return can be counted.")


def _path():
    return data_path("sign_in_days.json")


def _now() -> float:
    return time.time()


def _today() -> str:
    return time.strftime("%Y-%m-%d", time.gmtime(_now()))


def _say_once(why: str) -> None:
    if why not in _SAID:
        _SAID.add(why)
        log.warning("W1710: a sign-in day was not recorded (%s); the sign-in was answered as usual", why)


def _read() -> dict:
    from agentic_core.config import read_json_strict
    return read_json_strict(_path(), {}, expect=dict)


def record(account_id) -> bool:
    """The day this account signed in or renewed, once a day. True when the day is held after the call; never raises."""
    if not isinstance(account_id, str) or not account_id:
        return False
    try:
        from agentic_core.config import atomic_write_json, store_lock
        day = _today()
        path = _path()
        with store_lock(path):
            days = _read()
            held = days.get(account_id)
            held = [d for d in held if isinstance(d, str)] if isinstance(held, list) else []
            if day in held:
                return True
            days[account_id] = sorted(set(held) | {day})
            path.parent.mkdir(parents=True, exist_ok=True)
            atomic_write_json(path, days)
        return True
    except Exception as e:                       # noqa: BLE001 - a day not recorded never refuses a sign-in
        _say_once(e.__class__.__name__)
        return False


def not_measured() -> dict:
    return {"state": "NOT MEASURED", "basis": NOT_MEASURED}


def _day_number(day: str):
    try:
        return calendar.timegm(time.strptime(day, "%Y-%m-%d")) // 86400
    except (TypeError, ValueError, OverflowError):
        return None


def counts(window_days: int = 30) -> dict:
    """Counts across people only, each with its denominator and window. A store that cannot be read whole is said."""
    from agentic_core.config import StoreUnavailable
    window = max(1, min(int(window_days or 30), 3660))
    try:
        days = _read()
    except StoreUnavailable as e:
        return {"state": "NOT READ", "basis": f"the sign-in days could not be read whole ({e.problem}): nothing is counted"}
    today = _day_number(_today())
    first_in, people_in, back7, back30, with_first = 0, 0, 0, 0, 0
    for held in days.values():
        nums = sorted({n for n in (_day_number(d) for d in (held if isinstance(held, list) else [])) if n is not None})
        if not nums:
            continue
        with_first += 1
        inside = [n for n in nums if today - window < n <= today]
        if inside:
            people_in += 1
            if len(inside) >= 2:
                first_in += 1
        later = [n - nums[0] for n in nums[1:]]
        back7 += any(0 < g <= 7 for g in later)
        back30 += any(0 < g <= 30 for g in later)
    return {
        "state": "PARTLY",
        "window_days": window,
        "people_with_a_sign_in_day": {"count": people_in, "of": with_first,
                                       "denominator": "people with any sign-in day recorded"},
        "people_with_two_or_more_days": {"count": first_in, "of": people_in,
                                         "denominator": "people with a sign-in day in the window"},
        "came_back_within_7_days": {"count": back7, "of": with_first,
                                    "denominator": "people with a first sign-in day recorded"},
        "came_back_within_30_days": {"count": back30, "of": with_first,
                                     "denominator": "people with a first sign-in day recorded"},
        "basis": BASIS,
    }
