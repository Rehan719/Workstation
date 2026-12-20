"""AN ADULT'S OWN STREAK, OPT-IN (G49: X4, P6.4 clause 5; FU-2824).

By the Owner's default of 28 Nov about 22:40 (X4 built, held, adults only): a streak is off until the adult turns it on,
is never for a child, is never shown to anyone but its adult, and is never compared.

WHAT IT COUNTS. The days in a row, ending today or yesterday (UTC), on which the adult recorded at least one review in
their own memorisation record (POST /api/v1/qep/hifz/review keeps each as a session with its day). A count of days with
a recorded review only: a review's quality, interval or ease is never read, so it says nothing about how well anything
is known or recited, and it is not a hifz certification. It is worked out on each read and kept nowhere else.

THE CHOICE. Kept in the adult's own memorisation record (the field FIELD: on or off and the day it was changed), so it
is exported, deleted and erased with that record; off by default (no field is off). Turning it off hides it at once.

WHO SEES IT. Only the signed-in adult, through their own record (the route resolves the record from the account signed
in, as every memorisation route does; another learner's id is not found). No route, board, leaderboard, circle or
educator's view reads it, and its answer has no field for anyone else. A child's account is refused (403) before
anything is read, and the hold (HOLD) opens for the Owner's review accounts only.
"""
from __future__ import annotations

import datetime as _dt
import re
import time
from typing import Any, Dict, Optional

HOLD = "H62"
HOLD_WHAT = "an adult's own streak: days in a row with a recorded review, opt-in, shown only to its adult"
FIELD = "streak"
STREAK_HELD = ("Held: an adult's own streak is built and held from the public until the Owner releases it; it is on "
               "for the Owner's review accounts only. Nothing was read or written.")
CHILD_NEVER = ("A streak is never for a child's account: no streak, ranking or reminder is shown to a child. Nothing "
               "was read or written.")
OFF_SAID = ("Your streak is off. It stays off until you turn it on; when on, it is shown only to you and compared with "
            "no one.")
ON_SAID = ("Days in a row on which you recorded at least one review, ending today or yesterday. Only you see it; it is "
           "compared with no one, and it says nothing about how well you know or recite anything.")
_DAY = re.compile(r"(\d{4}-\d{2}-\d{2})")


def _today() -> str:
    return time.strftime("%Y-%m-%d", time.gmtime())


def is_on(record: Any) -> bool:
    c = (record or {}).get(FIELD) if isinstance(record, dict) else None
    return isinstance(c, dict) and c.get("on") is True


def days_in_a_row(record: Any, today: Optional[str] = None) -> int:
    """The run of days with a recorded review ending today or yesterday, from the record's sessions' days alone."""
    days = set()
    for s in (record or {}).get("sessions") or []:
        m = _DAY.match(str(s.get("reviewed_at") or "")) if isinstance(s, dict) else None
        if m:
            days.add(m.group(1))
    d = _dt.date.fromisoformat(today or _today())
    if d.isoformat() not in days:
        d -= _dt.timedelta(days=1)
    n = 0
    while d.isoformat() in days:
        n += 1
        d -= _dt.timedelta(days=1)
    return n


def answer(record: Any) -> Dict[str, Any]:
    """The adult's own streak as shown to them: off (and nothing counted), or on with the count."""
    if not is_on(record):
        return {"on": False, "said": OFF_SAID}
    return {"on": True, "days_in_a_row": days_in_a_row(record), "since": record[FIELD].get("changed_on"),
            "said": ON_SAID}


def choose(record: Dict[str, Any], on: bool) -> Dict[str, Any]:
    """The adult's choice, written into their own record (the caller holds the record's lock and writes it)."""
    record[FIELD] = {"on": bool(on), "changed_on": _today()}
    return record
