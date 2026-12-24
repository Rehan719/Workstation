"""THE CIRCLE STORE'S LATER PARTS (merged round M44: W1828, W1829): word_notes, attestations, challenges, events and
tallies, kept in the teaching circle's one store (circle.STORE). circle.py asks this module, under the store's lock and
inside its own whole read and write, at five places, so each reaches what is kept here:
- the leave (circle._remove_learner_records, also run by the erasure for a learner's place in a circle);
- the account erasure (circle.erase_person, agentic_core/retention.py's eraser for the store);
- the learner's own delete (circle.delete_own, DELETE /api/v1/qep/learner/{uid});
- the learner's export (circle.export_of, GET /api/v1/qep/learner/{uid}/export);
- a learner's mark of a portion done (circle.mark), which counts it into its circle's weekly tally (review 1).
A tally holds no name: the circle, the week, how many portions were marked done in it, the fewest learners whose
opt-in stood at any one of those marks, and the account ids of the learners whose opt-in stood at them (who was
counted among, not who marked). Its count is never taken back by one learner's going (review 1, M44: computed from
the learners whose opt-in stood, the total fell by exactly the count of a learner who withdrew, which told the others
that count, driven). Review 2 (M44): the educator sees every remaining learner's done facts, so the tally less those
facts told the educator the count of a learner who withdrew, left or deleted their records (driven). So a week is shown
only while every learner counted in it is still in the circle with their opt-in standing (competitions.shared_total),
and the leave, the learner's own delete and the erasure close every tally that counted that learner: the count is
dropped and the week is not shown again, so nothing kept lets anyone work out that learner's count.
Each function takes the store's dict as circle.py read it and changes it in place; none writes, reads a file or
touches an entity. Not a route module.
"""
from __future__ import annotations

from typing import Any, Dict, List

LATER = ("word_notes", "attestations", "challenges", "events", "tallies")
#  G49 (W1909, P6.5 clauses 1 and 3): lesson assignments, announcements, written feedback and the board's opt-ins
#  (coursework.py, board.py), reached at the same five places, and at the close of a circle (circle.end_educator)
G49 = ("lesson_assignments", "announcements", "feedback", "board")


def _named(x: Dict[str, Any], key: str, name: str) -> bool:
    return x.get(key) == name


def _out_of_events(d: Dict[str, Any], who: Dict[str, Any], circle_id=None) -> int:
    """A learner's entries and the marks entered for them taken out of the events (of one circle, or all). W3102
    (FU-2314) - WHO is the leaver as an account (username and user_id): an entry or a mark is theirs by its name AND the
    account id it carries (circle._same), never the bare name."""
    from agentic_core.religious_domain import circle as _ci
    n = 0
    for e in d["events"]:
        if circle_id is not None and e.get("circle") != circle_id:
            continue
        before = len(e.get("entrants") or []) + len(e.get("marks") or [])
        e["entrants"] = [x for x in e.get("entrants") or [] if not _ci._same(x, who)]
        e["marks"] = [m for m in e.get("marks") or [] if not _ci._same(m, who, "learner", "learner_id")]
        n += before - len(e["entrants"]) - len(e["marks"])
        n += _drop_award(e, who)
    return n


def _drop_award(e: Dict[str, Any], who: Dict[str, Any]) -> int:
    """G81 (FU-2939) - the prize recorded for this learner goes with their entry."""
    if not (e.get("award") and _mine(e["award"], who)):
        return 0
    e["award"] = None
    return 1


def _monday(day: str) -> str:
    import datetime as _dt
    d = _dt.date.fromisoformat(day)
    return (d - _dt.timedelta(days=d.weekday())).isoformat()


def tally_done(d: Dict[str, Any], a: Dict[str, Any]) -> None:
    """Review 1 (M44): a portion marked done (its done_on just set, its learner's opt-in standing, checked by
    circle.mark first) counted once into its circle's tally for that week, with the fewest learners of the circle
    whose opt-in stood at any count of that week (a week is shown only when that is at least MIN_LEARNERS)."""
    from agentic_core.religious_domain import circle as _ci
    cid, day = a.get("circle"), a.get("done_on")
    c = next((c for c in d["circles"] if c.get("id") == cid), None)
    if c is None or not isinstance(day, str):
        return
    ids = sorted({str(x.get("account_id")) for x in c.get("learners") or []
                  if x.get("account_id") and _ci._not_withdrawn(str(x.get("account")))})
    present = len(ids)
    week = _monday(day)
    t = next((t for t in d["tallies"] if t.get("circle") == cid and t.get("week_of") == week), None)
    if t is None:
        d["tallies"].append({"circle": cid, "week_of": week, "portions_done": 1, "learners_least": present,
                             "counted_ids": ids, "closed": False})
    elif t.get("closed") is not False:
        return                              # review 2: a closed week counts nothing more (it is never shown again)
    else:
        t["portions_done"] = int(t.get("portions_done") or 0) + 1
        t["learners_least"] = min(int(t.get("learners_least") or 0), present)
        t["counted_ids"] = sorted(set(map(str, t.get("counted_ids") or [])) | set(ids))


def _close(t: Dict[str, Any], gone: set) -> int:
    """Review 2 (M44): a tally that counted a learner now gone is closed: its count dropped, the learner's id taken
    out, never shown again."""
    ids = set(map(str, t.get("counted_ids") or []))
    if not ids & gone:
        return 0
    t["counted_ids"] = sorted(ids - gone)
    t["portions_done"], t["closed"] = None, True
    return 1


def _close_gone(d: Dict[str, Any], circle_id=None) -> int:
    """Close every tally (of one circle, or all) that counted a learner no longer in its circle."""
    here = {c.get("id"): {str(x.get("account_id")) for x in c.get("learners") or []} for c in d["circles"]}
    n = 0
    for t in d["tallies"]:
        if circle_id is not None and t.get("circle") != circle_id:
            continue
        n += _close(t, set(map(str, t.get("counted_ids") or [])) - here.get(t.get("circle"), set()))
    return n


def remove_learner(d: Dict[str, Any], circle_id: str, who: Dict[str, Any]) -> int:
    """The leave: the learner's notes pinned for them, attestations about them and their event entries in that
    circle go with them. W3102 - WHO is the leaver as an account: by the learner name AND learner_id (_mine).
    G49 - and their lesson assignments, the feedback written to them and their place on the board, in that circle."""
    n = 0
    for part in ("word_notes", "attestations", "lesson_assignments", "feedback", "board", "spot_checks"):   # G81 last
        keep = [x for x in d[part] if not (x.get("circle") == circle_id and _mine(x, who))]
        n += len(d[part]) - len(keep)
        d[part] = keep
    return n + _out_of_events(d, who, circle_id) + _close_gone(d, circle_id)      # review 2: the tallies counting them


def erase(d: Dict[str, Any], name: str) -> int:
    """The account erasure: everything here naming the person, as a learner, an educator, an organiser, a judge or a
    challenger; and anything whose circle no longer exists (an erased educator's circle, with its tallies, which name
    no one)."""
    circles = {c.get("id") for c in d["circles"]}
    n = 0
    for part in ("word_notes", "attestations"):
        keep = [x for x in d[part] if x.get("learner") != name and x.get("educator") != name
                and x.get("circle") in circles]
        n += len(d[part]) - len(keep)
        d[part] = keep
    keep = [x for x in d["challenges"] if x.get("learner") != name]
    n += len(d["challenges"]) - len(keep)
    d["challenges"] = keep
    keep = [e for e in d["events"] if e.get("organiser") != name and e.get("circle") in circles]
    n += len(d["events"]) - len(keep)
    d["events"] = keep
    keep = [t for t in d["tallies"] if t.get("circle") in circles]
    n += len(d["tallies"]) - len(keep)
    d["tallies"] = keep
    #  G49 - lesson assignments, feedback and board places naming the person (as learner or educator), and an erased
    #  educator's announcements; anything whose circle no longer exists
    for part in ("lesson_assignments", "feedback", "board", "announcements", "spot_checks"):     # G81 (FU-2936)
        keep = [x for x in d[part] if x.get("learner") != name and x.get("educator") != name
                and x.get("circle") in circles]
        n += len(d[part]) - len(keep)
        d[part] = keep
    for x in d["spot_checks"]:              # G81 - what an erased teacher wrote on a learner's kept result
        if (x.get("looked") or {}).get("by") == name:
            x["looked"] = None
            n += 1
    n += _close_gone(d)                     # review 2: every tally that counted the person, closed
    for e in d["events"]:                   # the erasure by the removed name (as the rest of erase)
        before = len(e.get("entrants") or []) + len(e.get("judges") or []) + len(e.get("marks") or [])
        e["entrants"] = [x for x in e.get("entrants") or [] if x.get("account") != name]
        e["judges"] = [j for j in e.get("judges") or [] if j.get("account") != name]
        e["marks"] = [m for m in e.get("marks") or [] if m.get("judge") != name and m.get("learner") != name]
        n += before - len(e["entrants"]) - len(e["judges"]) - len(e["marks"])
        a = e.get("award")                  # G81 (FU-2939) - the prize recorded for them, or their name as a judge of it
        if a and a.get("learner") == name:
            e["award"] = None
            n += 1
        elif a:
            a["judges"] = [j for j in a["judges"] if j != name]
    return n


def _mine(x: Dict[str, Any], user: dict) -> bool:
    return (x.get("learner") == user.get("username") and bool(x.get("learner_id"))
            and str(x.get("learner_id")) == str(user.get("user_id") or ""))


def _entrant(x: Dict[str, Any], user: dict) -> bool:
    return (x.get("account") == user.get("username") and bool(x.get("account_id"))
            and str(x.get("account_id")) == str(user.get("user_id") or ""))


def delete_own(d: Dict[str, Any], user: dict) -> List[str]:
    """The learner's own delete: the notes pinned for them, attestations about them, their challenge, and their event
    entries with the marks entered for them; said as the route says what it removed."""
    said = []
    for part, what in (("word_notes", "notes pinned to a word for you"), ("attestations", "attestations about you"),
                       ("challenges", "personal challenges"),
                       #  G49 (W1909) - their lesson assignments, the feedback written to them, their board place
                       ("lesson_assignments", "lessons and quizzes assigned to you"),
                       ("feedback", "written feedback to you"), ("board", "your place on your circle's board"),
                       ("spot_checks", "scoring results kept for your teacher")):                      # G81 (FU-2936)
        keep = [x for x in d[part] if not _mine(x, user)]
        if len(keep) != len(d[part]):
            said.append(f"{what} ({len(d[part]) - len(keep)})")
        d[part] = keep
    n = 0
    for e in d["events"]:
        before = len(e.get("entrants") or [])
        e["entrants"] = [x for x in e.get("entrants") or [] if not _entrant(x, user)]
        e["marks"] = [m for m in e.get("marks") or [] if not _mine(m, user)]
        _drop_award(e, user)                                                       # G81 (FU-2939)
        n += before - len(e["entrants"])
    if n:
        said.append(f"judged event entries, with the marks entered for you ({n})")
    #  review 2: their done facts are gone, so a week that counted them would tell the educator their count
    closed = sum(_close(t, {str(user.get("user_id") or "")}) for t in d["tallies"]) if user.get("user_id") else 0
    if closed:
        said.append(f"weeks of your circle's total that counted you, no longer shown ({closed})")
    return said


def export(d: Dict[str, Any], user: dict) -> Dict[str, Any]:
    """The learner's own records here, for their export: the notes pinned for them, an attestation about them once its
    wording is approved (until then it is shown to the educator only, W1828), their challenge and their event
    entries with what the judges entered for them, added up."""
    from agentic_core.religious_domain.circle_extras import competitions as _comp
    from agentic_core.religious_domain.circle_extras import pinned as _pinned
    approved = _pinned.wording_approved()
    entries = []
    for e in d["events"]:
        me = next((x for x in e.get("entrants") or [] if _entrant(x, user)), None)
        if me is not None:
            entries.append({"event": e.get("id"), "title": e.get("title"), "entered_on": me.get("entered_on"),
                            **_comp._sums(e, me),
                            #  G81 (FU-2939) - the prize the organiser recorded for them, when there is one
                            **({"award": _comp.award_shown(e, user)} if _mine(e.get("award") or {}, user) else {})})
    from agentic_core.religious_domain.circle_extras import coursework as _cw          # G49 (W1909)
    from agentic_core.religious_domain.circle_extras import spot_checks as _sc         # G81 (FU-2936)
    return {**_cw.export_parts(d, user),
            "kept_for_your_teacher": [_sc._shown(x, True) for x in d["spot_checks"] if _mine(x, user)],
            "board": [{k: b.get(k) for k in ("circle", "on_since")} for b in d["board"] if _mine(b, user)],
            "word_notes": [_pinned._note_for_learner(n) for n in d["word_notes"] if _mine(n, user)],
            "attestations": ([_pinned._attestation_for_learner(a) for a in d["attestations"] if _mine(a, user)]
                             if approved else []),
            "challenge": next(({k: x.get(k) for k in ("fact", "against", "set_on")} for x in d["challenges"]
                               if _mine(x, user)), None),
            "judged_events": entries}


def close_circle(d: Dict[str, Any], circle_id: str) -> int:
    """G49 (FU-2141) - a circle closed by the end of its educator's naming: its board is taken down and every tally that
    counted a learner no longer in it is closed (its learners' own records are kept for them)."""
    before = len(d["board"])
    d["board"] = [b for b in d["board"] if b.get("circle") != circle_id]
    return before - len(d["board"]) + _close_gone(d, circle_id)
