"""COMPETITIONS, FIRST SLICE (W1829, merged round M44; P5.17 clause 5). Nobody is ranked by the platform.

The canon: recitation is never scored, by a machine or as a figure anyone else sees; no learner is ranked by the
platform; no placings for children (a child takes part in nothing here: every route is for an adult's account, and
child mode's floor refuses a child's account first). Memorisation is never a public figure: every count here is shown
only to the person it counts, or as the circle's sum. Nothing here hears, scores or transcribes a recitation; that is
P6.16's own round, and its scores never feed anything here.

1. THE PERSONAL CHALLENGE. An adult learner, signed in, sets a challenge against their own past: one kind of their own
   practice facts (W1772's facts kept in their record: a verse opened hidden, a verse revealed, a verse returned to
   on a later day), this week against their own last week or their own best earlier week. Nothing about recitation
   quality is read, no similarity is stored (decision 10), and no other learner is read or compared. One challenge
   per learner, kept after their opt-in (W1729); theirs to stop at any time.
2. THE CIRCLE'S SHARED TOTAL (adults). On the teaching circle (W1777): the portions the circle's learners marked
   done this week beside the circle's earlier weeks, as the circle's sum only: never one learner's count, never a
   rank, and nothing at all below MIN_LEARNERS learners whose opt-in stands (a sum of two would let each read the
   other's count). Review 1 (M44): the sum is the circle's weekly tally (circle_extras/store.py), each portion counted
   once on the day it was marked done while its learner's opt-in stood, and never taken back. Computed from the
   learners whose opt-in stands now, it fell by exactly the count of a learner who withdrew or left, which told every
   other learner that count (driven). A week is shown only when every count in it was made with at least
   MIN_LEARNERS learners whose opt-in stood; otherwise that week says it is not shown. Review 2 (M44): and only while
   every learner counted in it is still in the circle with their opt-in standing, since the educator sees each
   remaining learner's done facts and the tally less those told the educator a withdrawn or departed learner's count
   (driven); a leave, a learner's own delete or an erasure closes the weeks that counted them (store.py).
3. THE JUDGED EVENT, held for a real marking scheme. The circle's educator organises: writes the criteria in their own
   words and names human judges (accounts). It cannot be opened to learners until the Owner records that a real
   marking scheme was read: the register row SCHEME_ROW in docs/SOURCES.json current, read within the register's
   review period, with what it permits (today it is named and not read, so every event stays closed, the screen
   saying SCHEME_HELD). Once open, an adult learner of the circle chooses to take part; each judge enters a mark per
   criterion per entrant; the platform records and adds up what the judges entered and ranks nobody of its own
   motion: entrants are listed in the order they entered, never by their sums, and no place is computed. The sums are
   shown to the organiser and to each entrant for themselves only; a judge sees what they entered.
4. X2's ADULT PRACTICE COMPETITIONS (W1953, P6.16 clause 6, by the default of about 22:40; merged round G53). An
   organiser may mark a judged event as a practice competition (practice_ai) and describe its prize in their own
   words. Then each entrant, an adult, may check their own takes with recitation scoring while the event is open: the
   result is the scorer's (recitation_scoring.score_verse), carries the one label (recitation_scoring/label.py, with
   its scope, confidence and sources), is shown to that entrant only, and is never kept, never
   added to the judges' sums and never used to list, place or rank anyone. PRIZES ARE JUDGED BY PEOPLE: only the
   named judges' marks decide them, never a model. The closed-event rule stands: an event not opened (no real marking
   scheme read) takes no practice, as it takes no entry and no mark; recitation scoring's own hold (H21) is asked as
   well; and no child takes part (the circle's gate refuses a child's account first).
Everything is kept in the teaching circle's one store (its later parts challenges and events), read and written whole
under its lock; the leave, the learner's own delete, the export and the erasure reach them (circle_extras/store.py).
Not a route module.
"""
from __future__ import annotations

import datetime as _dt
from typing import Any, Dict, List, Optional

from agentic_core.religious_domain import circle as _ci
from agentic_core.religious_domain.circle_extras import gate as _gate
from agentic_core.religious_domain.recitation_scoring import label as _label     # W1953 - the one label's words

#  the personal challenge
CHALLENGE_FACTS = {
    "verse_opened": "the verses you opened to practise hidden",
    "verse_revealed": "the verses you asked to see whole",
    "returned_to": "the verses you returned to on a later day",
}
AGAINST = {"last_week": "your own last week", "best_earlier_week": "your own best of the earlier weeks shown"}
EARLIER_WEEKS = 4
CHALLENGE_BASIS = ("a count of what you did, from your own practice facts, beside your own earlier weeks: never how "
                   "well, never a recitation, and never shown to or compared with anyone else")
#  the circle's shared total
MIN_LEARNERS = 3
TOTAL_BASIS = ("the circle's sum of portions marked done each week, as one figure for the circle: never one "
               "learner's count, never a rank; each portion is counted once, on the day it was marked done while that "
               "learner's opt-in stood, and a week is shown only when at least three learners' opt-in stood at every "
               "count in it and every learner counted in it is still in the circle with their opt-in standing")
TOTAL_NOT_SHOWN = (f"Not shown: fewer than {MIN_LEARNERS} learners of this circle have opted in to keeping their "
                   "practice, and a smaller sum would let a learner read another's count.")
WEEK_NOT_SHOWN = (f"not shown: a portion was marked done this week while fewer than {MIN_LEARNERS} learners of the "
                  "circle had opted in")
WEEK_CLOSED = ("not shown: a learner counted this week has since withdrawn, left the circle or deleted their records, "
               "and the week's figure would let their count be worked out")
#  the judged event
SCHEME_ROW = "quran-competition-marking-scheme"
EVENTS_CAP = 5
CRITERIA_MOST = 8
JUDGES_MOST = 5
MARK_MOST = 100
SCHEME_HELD = ("Held: this event cannot be opened to learners until the Owner records that a real marking scheme was "
               "read (the register row of a Quran competition's marking scheme, read by a person, with what it "
               "permits). Until then no learner takes part and no mark is entered.")
RANKS_NOBODY = ("listed in the order they entered: the platform adds up what the judges entered and ranks nobody; no "
                "place is computed, and no child takes part")
EVENT_SAID = ("an event is a title (1 to 120 characters), 1 to 8 criteria each with a name (1 to 200 characters of "
              "your own words) and the most a judge may enter (a whole number from 1 to 100), and 1 to 5 judges by "
              "account. Nothing was kept.")
#  X2 (W1953): the adult practice competitions
PRIZE_MOST = 200
PRACTICE_SAID = ("A practice competition: each entrant may check their own takes with recitation scoring while the "
                 "event is open. That check carries the label " + _label.LABEL + ", is shown to you only, "
                 "never kept, never added to the judges' marks and never used to list or place anyone.")
PRIZES_SAID = ("Prizes are judged by people: only the named judges' marks decide them, never a model, and the platform "
               "ranks nobody.")
PRACTICE_NOT = ("Not a practice competition: its organiser did not choose recitation scoring for practice, so nothing "
                "was scored and nothing was kept.")
PRACTICE_CLOSED = ("Practice in this event waits until it is open: " + "{held}" + " Nothing was scored and nothing "
                   "was kept.")
PRACTICE_FIELDS_SAID = ("practice_ai is true or false, and a prize is 1 to 200 characters of your own words describing "
                        "what the judges award. Nothing was kept.")
MARK_SAID = "a mark is a whole number from 0 to the criterion's most, for an entrant and a criterion. Nothing was kept."
#  G81 (FU-2939): the prize as the judges awarded it, recorded by the organiser as people's decision
AWARD_SAID = ("Recorded by the organiser as the named judges' own decision. The platform did not choose it, work it out "
              "from the marks or check it against them.")
AWARD_FIELDS = ("a prize is recorded for one entrant, with the judges of this event who awarded it (at least one, each "
                "named once). Nothing was kept.")
NO_PRIZE = "This event has no prize to record; nothing was kept."
JUDGE_NOT_FOUND = "No adult account of that name can be named a judge; nothing was changed."
JUDGE_IS_NOT = ("A judge is a person other than the organiser and other than an entrant; nothing was changed.")
EVENTS_CAPPED = f"At most {EVENTS_CAP} events are kept for a circle; nothing was kept."


# ── 1. the personal challenge ─────────────────────────────────────────────────────────────────────────────────────
def _monday(day: _dt.date) -> _dt.date:
    return day - _dt.timedelta(days=day.weekday())


def _today_date() -> _dt.date:
    return _dt.date.fromisoformat(_ci._today())


def set_challenge(user: dict, fact: Any, against: Any) -> Dict[str, Any]:
    if fact not in CHALLENGE_FACTS or against not in AGAINST:
        raise _ci.Refusal(422, ("fact is one of " + ", ".join(CHALLENGE_FACTS) + " and against is one of "
                                + ", ".join(AGAINST) + ". Nothing was kept."))
    _ci._opted_in(user, "your personal challenge")

    def run(d):
        d["challenges"] = [x for x in d["challenges"] if not _ci._same(x, user, "learner", "learner_id")]
        rec = {"id": _ci._new_id("p"), "learner": user["username"], "learner_id": user["user_id"], "fact": fact,
               "against": against, "set_on": _ci._today()}
        d["challenges"].append(rec)
        return rec
    return _ci._change(run)


def stop_challenge(user: dict) -> Dict[str, Any]:
    def run(d):
        mine = [x for x in d["challenges"] if _ci._same(x, user, "learner", "learner_id")]
        if not mine:
            raise _ci.Refusal(404, "You have set no challenge, so nothing was changed.")
        d["challenges"] = [x for x in d["challenges"] if not any(x is m for m in mine)]
        return {"stopped": True}, [m.get("id") for m in mine if m.get("id")]
    said, ids = _ci._change(run)
    from agentic_core.auth import one_delete            # G193 (FU-3640) - a restored copy does not start it again
    for i in ids:
        said["journal"] = one_delete.journal("circle", i, user)
    return said


def challenge_of(d: Dict[str, Any], user: dict) -> Optional[Dict[str, Any]]:
    return next((x for x in d["challenges"] if _ci._same(x, user, "learner", "learner_id")), None)


def weekly(facts: List[Dict[str, Any]], fact: str, today: _dt.date) -> Dict[str, Any]:
    """This week's count of one kind of the learner's own facts, and their own earlier weeks', newest first."""
    mon = _monday(today)
    weeks = [mon - _dt.timedelta(weeks=i) for i in range(EARLIER_WEEKS + 1)]
    counts = {w: 0 for w in weeks}
    for f in facts:
        if not isinstance(f, dict) or f.get("fact") != fact:
            continue
        try:
            day = _dt.date.fromisoformat(str(f.get("on")))
        except ValueError:
            continue
        w = _monday(day)
        if w in counts and day <= today:
            counts[w] += 1
    return {"this_week": {"week_of": mon.isoformat(), "count": counts[mon]},
            "earlier_weeks": [{"week_of": w.isoformat(), "count": counts[w]} for w in weeks[1:]]}


def challenge_view(user: dict, facts: List[Dict[str, Any]]) -> Dict[str, Any]:
    rec = challenge_of(_ci._read(), user)
    if rec is None:
        return {"challenge": None, "facts": CHALLENGE_FACTS, "against": AGAINST, "basis": CHALLENGE_BASIS}
    w = weekly(facts, rec["fact"], _today_date())
    earlier = [x["count"] for x in w["earlier_weeks"]]
    bar = earlier[0] if rec["against"] == "last_week" else max(earlier)
    return {"challenge": {"fact": rec["fact"], "fact_said": CHALLENGE_FACTS[rec["fact"]], "against": rec["against"],
                          "against_said": AGAINST[rec["against"]], "set_on": rec["set_on"]},
            **w, "against_count": bar, "beaten": w["this_week"]["count"] > bar,
            "facts": CHALLENGE_FACTS, "basis": CHALLENGE_BASIS}


# ── 2. the circle's shared total ──────────────────────────────────────────────────────────────────────────────────
def _the_callers_circle(d: Dict[str, Any], user: dict, cid: Optional[str] = None) -> Dict[str, Any]:
    #  G51 (FU-2906): an educator's, the circle viewed (named; another's id is as none), else their first
    c = _ci._circle_of_educator(d, user, cid)
    if c is None and (cid is None or not _ci.circles_of_educator(d, user)):
        c = _ci._circle_of_learner(d, user)
    if c is None:
        raise _ci.Refusal(404, _ci.NO_CIRCLE)
    return c


def shared_total(user: dict, cid: Optional[str] = None) -> Dict[str, Any]:
    d = _ci._read()
    c = _the_callers_circle(d, user, cid)
    names = {x["account"] for x in c["learners"] if _ci._not_withdrawn(x["account"])}
    if len(names) < MIN_LEARNERS:
        return {"shown": False, "said": TOTAL_NOT_SHOWN, "basis": TOTAL_BASIS}
    mon = _monday(_today_date())
    weeks = [(mon - _dt.timedelta(weeks=i)).isoformat() for i in range(EARLIER_WEEKS + 1)]
    #  review 1 (M44): the circle's weekly tally, never the learners' records read now (see the module's note 2)
    tally = {t.get("week_of"): t for t in d["tallies"] if t.get("circle") == c["id"]}
    standing = {str(x.get("account_id")) for x in c["learners"] if _ci._not_withdrawn(x["account"])}

    def week(w: str) -> Dict[str, Any]:
        t = tally.get(w)
        if t is None:
            return {"week_of": w, "portions_done": 0}
        counted = t.get("counted_ids")
        if t.get("closed") is not False or not isinstance(counted, list) or not set(map(str, counted)) <= standing:
            return {"week_of": w, "portions_done": None, "said": WEEK_CLOSED}      # review 2 (see the module's note 2)
        if not isinstance(t.get("learners_least"), int) or t["learners_least"] < MIN_LEARNERS:
            return {"week_of": w, "portions_done": None, "said": WEEK_NOT_SHOWN}
        return {"week_of": w, "portions_done": int(t.get("portions_done") or 0)}
    return {"shown": True, "this_week": week(weeks[0]), "earlier_weeks": [week(w) for w in weeks[1:]],
            "basis": TOTAL_BASIS}


# ── 3. the judged event ───────────────────────────────────────────────────────────────────────────────────────────
def scheme_read() -> Dict[str, Any]:
    """Whether the Owner has recorded that a real marking scheme was read: the register row current, read within the
    register's review period (the one rule of scripts/sources_check.py, as playback.row_fresh reads it), with what it
    permits."""
    from agentic_core.religious_domain import passages as _passages
    from agentic_core.religious_domain.memorisation_extras import playback as _playback
    try:
        row = (_passages.register_rows() or {}).get(SCHEME_ROW)
    except Exception:                       # noqa: BLE001 - a register not read whole opens nothing
        row = None
    if not isinstance(row, dict):
        return {"read": False, "row": SCHEME_ROW, "why": "its register row could not be read"}
    if row.get("status") != "current":
        return {"read": False, "row": SCHEME_ROW, "why": f"its register row is {row.get('status')!r}, not read"}
    fresh, why = _playback.row_fresh(row)
    if not fresh:
        return {"read": False, "row": SCHEME_ROW, "why": f"its register row is not recently checked: {why}"}
    permits = row.get("permits")
    if not isinstance(permits, list) or not permits or not all(isinstance(x, str) and x.strip() for x in permits):
        return {"read": False, "row": SCHEME_ROW, "why": "its register row says nothing it permits"}
    return {"read": True, "row": SCHEME_ROW, "read_on": row.get("read_on"), "why": why}


def _account(name: Any) -> Optional[dict]:
    from agentic_core.auth import core as _core
    acct = _core._load_users_strict().get(str(name or ""))
    if not isinstance(acct, dict) or not acct.get("user_id") or _core.access_revoked(acct):
        return None
    return acct


def _criteria(raw: Any) -> List[Dict[str, Any]]:
    if not isinstance(raw, list) or not 1 <= len(raw) <= CRITERIA_MOST:
        raise _ci.Refusal(422, EVENT_SAID)
    out = []
    for x in raw:
        if not isinstance(x, dict) or set(x) != {"name", "most"}:
            raise _ci.Refusal(422, EVENT_SAID)
        name = x["name"].strip() if isinstance(x["name"], str) else ""
        most = x["most"]
        if not name or len(name) > 200 or not isinstance(most, int) or isinstance(most, bool) \
                or not 1 <= most <= MARK_MOST:
            raise _ci.Refusal(422, EVENT_SAID)
        _ci._no_arabic(name)
        out.append({"name": name, "most": most})
    return out


def make_event(user: dict, title: Any, criteria: Any, judges: Any, practice_ai: Any = False,
               prize: Any = None, cid: Optional[str] = None) -> Dict[str, Any]:
    why = _ci._a_tester(user)
    if why:
        raise _ci.Refusal(403, why)
    #  X2 (W1953): a practice competition, and its prize in the organiser's words (judged by people)
    if not isinstance(practice_ai, bool):
        raise _ci.Refusal(422, PRACTICE_FIELDS_SAID)
    if prize is not None:
        if not isinstance(prize, str) or not prize.strip() or len(prize.strip()) > PRIZE_MOST:
            raise _ci.Refusal(422, PRACTICE_FIELDS_SAID)
        prize = prize.strip()
        _ci._no_arabic(prize)
    t = title.strip() if isinstance(title, str) else ""
    if not t or len(t) > 120:
        raise _ci.Refusal(422, EVENT_SAID)
    _ci._no_arabic(t)
    crit = _criteria(criteria)
    if not isinstance(judges, list) or not 1 <= len(judges) <= JUDGES_MOST or len(set(map(str, judges))) != len(judges):
        raise _ci.Refusal(422, EVENT_SAID)
    d0 = _ci._read()
    if not _ci.circles_of_educator(d0, user):                  # the caller's own circle first: anyone else as before
        raise _ci.Refusal(403, _ci.NOT_THE_EDUCATOR)
    if _ci._circle_of_educator(d0, user, cid) is None:         # G51 (FU-2906): the circle viewed, their own only
        raise _ci.Refusal(404, _ci.NOT_FOUND)
    named = []
    for j in judges:
        acct = _account(j)
        if acct is None or _ci._adult(acct) or _ci._a_tester(acct):
            raise _ci.Refusal(404, JUDGE_NOT_FOUND)
        if acct["username"] == user["username"]:
            raise _ci.Refusal(409, JUDGE_IS_NOT)
        if not _gate.target_opens(acct):
            raise _ci.Refusal(409, _gate.TARGET_HELD)
        named.append({"account": acct["username"], "account_id": acct["user_id"]})

    def run(d):
        c = _ci._circle_of_educator(d, user, cid)
        if c is None:
            raise _ci.Refusal(403, _ci.NOT_THE_EDUCATOR)
        if len([e for e in d["events"] if e.get("circle") == c["id"]]) >= EVENTS_CAP:
            raise _ci.Refusal(409, EVENTS_CAPPED)
        e = {"id": _ci._new_id("e"), "circle": c["id"], "organiser": user["username"], "organiser_id": user["user_id"],
             "title": t, "criteria": crit, "judges": named, "made_on": _ci._today(), "opened_on": None,
             "scheme": None, "entrants": [], "marks": [], "practice_ai": practice_ai, "prize": prize}
        d["events"].append(e)
        return e
    return _ci._change(run)


def _live(d: Dict[str, Any], e: Dict[str, Any]) -> bool:
    """G49 review 1 (FU-2141) - an event whose circle stands open: once its educator's naming ended and the circle was
    closed, its organiser and judges see and do nothing more with it (its entrants' own records stay in their export,
    and an entrant may still leave it)."""
    return any(c.get("id") == e.get("circle") and _ci._open(c) for c in d["circles"])


def _event(d: Dict[str, Any], eid: str, closed_too: bool = False) -> Optional[Dict[str, Any]]:
    e = next((e for e in d["events"] if e.get("id") == str(eid)), None)
    return e if e is not None and (closed_too or _live(d, e)) else None


def _is_organiser(e: Dict[str, Any], user: dict) -> bool:
    return _ci._same(e, user, "organiser", "organiser_id")


def _is_judge(e: Dict[str, Any], user: dict) -> bool:
    return any(_ci._same(j, user) for j in e.get("judges") or [])


def _in_its_circle(d: Dict[str, Any], e: Dict[str, Any], user: dict) -> bool:
    c = _ci._circle_of_learner(d, user)
    return c is not None and c["id"] == e.get("circle")


def _sees(d: Dict[str, Any], e: Dict[str, Any], user: dict) -> bool:
    if not _live(d, e):                     # G49 review 1 (FU-2141) - a closed circle's event is shown to no one here
        return False
    return _is_organiser(e, user) or _is_judge(e, user) or _in_its_circle(d, e, user)


def open_event(user: dict, eid: str) -> Dict[str, Any]:
    def run(d):
        e = _event(d, eid)
        if e is None or not _is_organiser(e, user):
            raise _ci.Refusal(404, _ci.NOT_FOUND)
        s = scheme_read()
        if not s["read"]:
            raise _ci.Refusal(409, f"{SCHEME_HELD} ({s['why']}.)")
        if e.get("opened_on") is None:
            e["opened_on"], e["scheme"] = _ci._today(), {"row": s["row"], "read_on": s.get("read_on")}
        return e
    return _ci._change(run)


def _still_read() -> None:
    """Review 1 (M44): an opened event takes an entry or a mark only while the scheme's row still stands (current, read
    within the review period, with what it permits): once the Owner withdraws the row, or it goes past the review
    period, the event took entries and marks on a scheme no longer relied on (driven)."""
    s = scheme_read()
    if not s["read"]:
        raise _ci.Refusal(409, f"{SCHEME_HELD} ({s['why']}.)")


def enter(user: dict, eid: str) -> Dict[str, Any]:
    d0 = _ci._read()
    e0 = _event(d0, eid)
    if e0 is None or not _in_its_circle(d0, e0, user) or _is_judge(e0, user):
        raise _ci.Refusal(404, _ci.NOT_FOUND)
    if e0.get("opened_on") is None:
        raise _ci.Refusal(409, SCHEME_HELD)
    _still_read()
    _ci._opted_in(user, "your taking part in a judged event")

    def run(d):
        e = _event(d, eid)
        if e is None or not _in_its_circle(d, e, user) or _is_judge(e, user):
            raise _ci.Refusal(404, _ci.NOT_FOUND)
        if e.get("opened_on") is None:
            raise _ci.Refusal(409, SCHEME_HELD)
        if not any(_ci._same(x, user) for x in e["entrants"]):
            e["entrants"].append({"account": user["username"], "account_id": user["user_id"],
                                  "entered_on": _ci._today()})
        return {"entered": e["id"]}
    return _ci._change(run)


def leave_event(user: dict, eid: str) -> Dict[str, Any]:
    """An entrant leaves an event: their entry and every mark entered for them go with them."""
    def run(d):
        e = _event(d, eid, closed_too=True)         # G49 review 1 - an entrant may leave a closed circle's event too
        if e is None or not any(_ci._same(x, user) for x in e.get("entrants") or []):
            raise _ci.Refusal(404, _ci.NOT_FOUND)
        e["entrants"] = [x for x in e["entrants"] if not _ci._same(x, user)]
        e["marks"] = [m for m in e["marks"] if not _ci._same(m, user, "learner", "learner_id")]
        from agentic_core.religious_domain.circle_extras import store as _st2939
        _st2939._drop_award(e, user)                       # G81 (FU-2939) - a prize recorded for them goes too
        return {"left": e["id"]}
    return _ci._change(run)


def enter_mark(user: dict, eid: str, learner: Any, criterion: Any, mark: Any) -> Dict[str, Any]:
    why = _ci._a_tester(user)
    if why:
        raise _ci.Refusal(403, why)

    def run(d):
        e = _event(d, eid)
        if e is None or not _is_judge(e, user):
            raise _ci.Refusal(404, _ci.NOT_FOUND)
        if e.get("opened_on") is None:
            raise _ci.Refusal(409, SCHEME_HELD)
        _still_read()
        x = next((x for x in e["entrants"] if x.get("account") == learner and _ci._not_withdrawn(x["account"])
                  and _ci.reaches(user, x["account"], x.get("account_id"))), None)        # FU-2908: as not found
        crit = e["criteria"]
        if x is None:
            raise _ci.Refusal(404, _ci.NOT_FOUND)
        if not isinstance(criterion, int) or isinstance(criterion, bool) or not 0 <= criterion < len(crit) \
                or not isinstance(mark, int) or isinstance(mark, bool) or not 0 <= mark <= crit[criterion]["most"]:
            raise _ci.Refusal(422, MARK_SAID)
        e["marks"] = [m for m in e["marks"] if not (_ci._same(m, user, "judge", "judge_id")
                                                    and _ci._same(m, {"username": x["account"],
                                                                      "user_id": x["account_id"]},
                                                                  "learner", "learner_id")
                                                    and m.get("criterion") == criterion)]
        m = {"judge": user["username"], "judge_id": user["user_id"], "learner": x["account"],
             "learner_id": x["account_id"], "criterion": criterion, "mark": mark, "entered_on": _ci._today()}
        e["marks"].append(m)
        return {"entered": {k: m[k] for k in ("learner", "criterion", "mark", "entered_on")}}
    return _ci._change(run)


def record_award(user: dict, eid: str, learner: Any, judges: Any) -> Dict[str, Any]:
    """G81 (FU-2939) - the organiser records which entrant the judges awarded the event's prize, and which of its named
    judges awarded it. It is a person's record of people's decision: no mark, sum or scoring result is read here, none
    is compared with it, and nothing is suggested. Recorded again, it replaces what was recorded."""
    why = _ci._a_tester(user)
    if why:
        raise _ci.Refusal(403, why)

    def run(d):
        e = _event(d, eid)
        if e is None or not _is_organiser(e, user):
            raise _ci.Refusal(404, _ci.NOT_FOUND)
        if e.get("opened_on") is None:
            raise _ci.Refusal(409, SCHEME_HELD)
        if not e.get("prize"):
            raise _ci.Refusal(409, NO_PRIZE)
        named = [j["account"] for j in e["judges"]]
        if not isinstance(judges, list) or not judges or not all(isinstance(j, str) and j in named for j in judges) \
                or len(set(judges)) != len(judges) or not isinstance(learner, str):
            raise _ci.Refusal(422, AWARD_FIELDS)
        x = next((x for x in e["entrants"] if x.get("account") == learner and _ci._not_withdrawn(x["account"])
                  and _ci.reaches(user, x["account"], x.get("account_id"))), None)
        if x is None:
            raise _ci.Refusal(404, _ci.NOT_FOUND)
        e["award"] = {"learner": x["account"], "learner_id": x["account_id"], "judges": list(judges),
                      "recorded_by": user["username"], "recorded_on": _ci._today()}
        return award_shown(e, user)
    return _ci._change(run)


def award_shown(e: Dict[str, Any], user: dict) -> Optional[Dict[str, Any]]:
    """The recorded prize, to the organiser, the judges and the entrant it names; to another entrant, only that one was
    recorded; to all of them none while the named learner's opt-in is withdrawn."""
    a = e.get("award")
    if not a or not _ci._not_withdrawn(str(a["learner"])):
        return None
    yours = _ci._same(a, user, "learner", "learner_id")
    if not (yours or _is_organiser(e, user) or _is_judge(e, user)):
        return {"recorded_on": a["recorded_on"], "yours": False, "said": AWARD_SAID}
    return {"learner": a["learner"], "judges": a["judges"], "recorded_by": a["recorded_by"],
            "recorded_on": a["recorded_on"], "prize": e.get("prize"), "yours": yours, "said": AWARD_SAID}


def _sums(e: Dict[str, Any], x: Dict[str, Any]) -> Dict[str, Any]:
    """What the judges entered for one entrant, added up per criterion and in all: the platform's only arithmetic."""
    mine = [m for m in e.get("marks") or [] if m.get("learner") == x.get("account")
            and str(m.get("learner_id")) == str(x.get("account_id"))]
    per = []
    for i, c in enumerate(e.get("criteria") or []):
        ms = [m["mark"] for m in mine if m.get("criterion") == i and isinstance(m.get("mark"), int)]
        per.append({"criterion": c["name"], "judges_entered": len(ms), "sum": sum(ms)})
    return {"per_criterion": per, "sum_of_all": sum(p["sum"] for p in per)}


def _event_shown(d: Dict[str, Any], e: Dict[str, Any], user: dict, read: Optional[bool] = None) -> Dict[str, Any]:
    #  review 1 (M44): open only while the scheme's row still stands, as an entry and a mark are taken
    is_open = e["opened_on"] is not None and (scheme_read()["read"] if read is None else read)
    out = {"id": e["id"], "title": e["title"], "criteria": e["criteria"], "organiser": e["organiser"],
           "judges": [j["account"] for j in e["judges"]], "made_on": e["made_on"], "opened_on": e["opened_on"],
           "open": is_open, "said": RANKS_NOBODY if is_open else SCHEME_HELD,
           "prize": e.get("prize"), "prizes_said": PRIZES_SAID}
    if e.get("practice_ai") is True:                      # X2 (W1953) - labelled, the entrant's own, never kept
        out["practice_ai"] = {"on": True, "said": PRACTICE_SAID, "ai_label": _label.block()}
    out["award"] = award_shown(e, user)                   # G81 (FU-2939) - as a person recorded it, or None
    live = [x for x in e["entrants"] if _ci._not_withdrawn(x["account"])]
    if _is_organiser(e, user):
        out["as"] = "organiser"
        out["entrants"] = [{"account": x["account"], "entered_on": x["entered_on"], **_sums(e, x)} for x in live]
    elif _is_judge(e, user):
        out["as"] = "judge"
        out["entrants"] = [{"account": x["account"], "entered_on": x["entered_on"],
                            "you_entered": [{"criterion": m["criterion"], "mark": m["mark"]} for m in e["marks"]
                                            if _ci._same(m, user, "judge", "judge_id")
                                            and m.get("learner") == x["account"]]} for x in live]
    else:
        out["as"] = "learner"
        me = next((x for x in e["entrants"] if _ci._same(x, user)), None)
        out["you_take_part"] = me is not None
        if me is not None:
            out["yours"] = _sums(e, me)
    return out


def events_view(user: dict, cid: Optional[str] = None) -> Dict[str, Any]:
    d = _ci._read()
    s = scheme_read()
    if cid is not None and _ci.circles_of_educator(d, user) and _ci._circle_of_educator(d, user, cid) is None:
        raise _ci.Refusal(404, _ci.NOT_FOUND)               # G51 (FU-2906): a circle viewed is the educator's own
    seen = [_event_shown(d, e, user, s["read"]) for e in d["events"] if _sees(d, e, user)
            and (cid is None or e.get("circle") == str(cid) or not _is_organiser(e, user))]
    if not seen and _ci._circle_of_educator(d, user) is None and _ci._circle_of_learner(d, user) is None:
        raise _ci.Refusal(404, _ci.NO_CIRCLE)
    return {"events": seen, "scheme_read": s["read"], "scheme_said": SCHEME_HELD if not s["read"] else RANKS_NOBODY,
            "basis": ("the events of your own circle that you organise, judge or may take part in; the sums are what "
                      "the judges entered, added up, shown to the organiser and to each entrant for themselves; "
                      "nobody is ranked")}


def practice_gate(user: dict, eid: str) -> Dict[str, Any]:
    """X2 (W1953): whether the caller may check a take in this event now. Asked before a byte of the take is read:
    the event is the caller's own entry (another's, or none, answers as for none), it is open while its scheme still
    stands (the closed-event rule), and its organiser chose practice. Recitation scoring's own hold is asked by the
    route after this. Nothing is written."""
    d = _ci._read()
    e = _event(d, eid)
    if e is None or not _in_its_circle(d, e, user) or not any(_ci._same(x, user) for x in e.get("entrants") or []):
        raise _ci.Refusal(404, _ci.NOT_FOUND)
    s = scheme_read()
    if e.get("opened_on") is None or not s["read"]:
        raise _ci.Refusal(409, PRACTICE_CLOSED.format(held=SCHEME_HELD))
    if e.get("practice_ai") is not True:
        raise _ci.Refusal(409, PRACTICE_NOT)
    return e
