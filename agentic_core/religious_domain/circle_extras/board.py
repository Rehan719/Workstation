"""THE ADULTS-ONLY EFFORT BOARD OF ONE PRIVATE CIRCLE, AND X3'S OPT-IN LEADERBOARD IN IT (G49: W1909, P6.5 clause 3;
FU-2825). Held: hold BOARD_HOLD (H12), on for the Owner's review accounts only, inside the teaching circle's own hold
(H28, circle.caller). Not a route module: the routes are in circle_extras/__init__.py.

WHAT IT SHOWS. For one circle only, the learners of that circle who chose to be on its board (opt-in, off by default;
off again at any time, which takes them off at once), each with this week's count of their own assignments (portions,
lessons and quizzes) they marked done: effort as dated facts the circle already keeps, never a recitation score,
never a duration, never a similarity. With X3 (the Owner's default of 28 Nov about 22:40: opt-in adult leaderboards in
a private circle) the board is ordered by that count, highest first, and shown as a leaderboard only while at least
MIN_ON learners are on it; with fewer it is said as "too few on the board to show".

WHO SEES IT. The circle's own educator, and those of its learners who are on its board themselves; nobody else, no
other circle (a second circle's board is its own), never platform-wide or by region. Badges and streaks are never on it
(they are never compared). NO CHILD, EVER (X5): a child's account is never in a circle (circle._adult) and is refused
here again before anything is read; an entry whose account is now a child's is left out.
"""
from __future__ import annotations

import datetime as _dt
from typing import Any, Dict, List, Optional

from agentic_core.religious_domain import circle as _ci

BOARD_HOLD = "H12"
MIN_ON = 2
HELD = ("Held: the circle's effort board (opt-in, adults only, private to one circle) is built and held from the public "
        "until the first stage's review; it is on for the Owner's review accounts only (hold H12). Nothing was read "
        "or written.")
CHILD_NEVER = ("No board, leaderboard or comparison ever reaches a child's account. Nothing was read or written.")
NOT_ON = ("You are not on this circle's board, so it is not shown to you. You can choose to be on it; you can leave it "
          "at any time.")
TOO_FEW = f"Too few on the board to show: it is shown once at least {MIN_ON} of the circle's learners have chosen it."
BOARD_SAID = ("This circle's board, private to it: the learners who chose to be on it, each with this week's count of "
              "their own assignments they marked done, highest first. Effort as dated facts only: nothing here scores, "
              "times or compares a recitation, and no badge or streak is on it.")


def _monday(today: str) -> str:
    d = _dt.date.fromisoformat(today)
    return (d - _dt.timedelta(days=d.weekday())).isoformat()


def opens(user: Any) -> bool:
    from agentic_core import holds as _holds
    try:
        return isinstance(user, dict) and bool(_holds.is_open("H12", user))      # BOARD_HOLD
    except Exception:                       # noqa: BLE001 - a register not read whole opens nothing
        return False


def caller(user: Any) -> dict:
    """The circle's gate first (H28: a child refused 403 there), a child refused again (X5), then H12."""
    from agentic_core.auth import core as _core
    u = _ci.caller(user if isinstance(user, dict) else None)
    if _core.is_child_account(u) or isinstance(u.get("child"), dict):
        raise _ci.Refusal(403, CHILD_NEVER)
    if not opens(u):
        raise _ci.Refusal(423, HELD)
    return u


def choose(user: dict, on: Any) -> Dict[str, Any]:
    """A learner chooses to be on their circle's board, or to leave it (taken off at once)."""
    if not isinstance(on, bool):
        raise _ci.Refusal(422, "the choice is on true or false. Nothing was kept.")

    def run(d):
        c = _ci._circle_of_learner(d, user)
        if c is None:
            raise _ci.Refusal(404, _ci.NO_CIRCLE)
        d["board"] = [b for b in d["board"] if not (b.get("circle") == c["id"]
                                                    and _ci._same(b, user, "learner", "learner_id"))]
        if on:
            _ci._opted_in(user, "your place on your circle's board")
            d["board"].append({"circle": c["id"], "learner": user["username"], "learner_id": user["user_id"],
                               "on_since": _ci._today()})
        return {"on": on, "circle": c["id"]}
    return _ci._change(run)


def _done_this_week(d: Dict[str, Any], cid: str, entry: Dict[str, Any], week: str) -> int:
    who = {"username": entry.get("learner"), "user_id": entry.get("learner_id")}
    n = 0
    for part in ("assignments", "lesson_assignments"):
        n += sum(1 for a in d[part] if a.get("circle") == cid and _ci._same(a, who, "learner", "learner_id")
                 and isinstance(a.get("done_on"), str) and a["done_on"] >= week)
    return n


def _still_adult_in(c: Dict[str, Any], entry: Dict[str, Any]) -> bool:
    from agentic_core.auth import core as _core
    if not any(_ci._same(x, {"username": entry.get("learner"), "user_id": entry.get("learner_id")})
               for x in c.get("learners") or []):
        return False
    acct = _core._get_user(str(entry.get("learner") or ""))
    return isinstance(acct, dict) and not _core.is_child_account(acct) and _ci._not_withdrawn(str(entry.get("learner")))


def view(user: dict, cid: Optional[str] = None) -> Dict[str, Any]:
    """The board of the caller's own circle: its educator's (the circle viewed, else their first: G51, FU-2906), or a
    learner's who is on it."""
    d = _ci._read()
    c = _ci._circle_of_educator(d, user, cid)
    as_ = "educator"
    if c is None and cid is not None and _ci.circles_of_educator(d, user):
        raise _ci.Refusal(404, _ci.NOT_FOUND)
    if c is None:
        c, as_ = _ci._circle_of_learner(d, user), "learner"
        if c is None:
            raise _ci.Refusal(404, _ci.NO_CIRCLE)
    entries = [b for b in d["board"] if b.get("circle") == c["id"] and _still_adult_in(c, b)]
    me_on = any(_ci._same(b, user, "learner", "learner_id") for b in entries)
    if as_ == "learner" and not me_on:
        return {"as": as_, "circle": c["id"], "on": False, "board": None, "said": NOT_ON}
    if len(entries) < MIN_ON:
        return {"as": as_, "circle": c["id"], "on": me_on, "board": None, "said": TOO_FEW}
    week = _monday(_ci._today())
    rows: List[Dict[str, Any]] = [{"learner": b["learner"], "done_this_week": _done_this_week(d, c["id"], b, week)}
                                  for b in entries]
    rows.sort(key=lambda r: (-r["done_this_week"], r["learner"]))
    return {"as": as_, "circle": c["id"], "on": me_on, "week_of": week, "board": rows, "said": BOARD_SAID}
