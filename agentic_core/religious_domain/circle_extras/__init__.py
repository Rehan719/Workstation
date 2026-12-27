"""THE CIRCLE'S EXTRAS (merged round M44: W1828, W1829; P5.17 clauses 4 and 5). Mounted by one line of
religious_domain/api.py on the Quran platform's router (/api/v1/qep).

W1828 (pinned.py): the educator's note pinned to a word of an assigned passage, read by that learner only; the
educator's attestation, kept under the educator's name, its wording held until a scholar on the roster has approved it.
W1829 (competitions.py): the personal challenge against one's own past; the circle's shared total for adults; the
judged event, held until the Owner records that a real marking scheme was read. W1953 (merged round G53): X2's adult
practice competitions - an entrant's own take checked by recitation scoring, labelled, never kept or ranked, prizes
judged by people (the practice route, below). G81 (FU-2936, FU-2939; spot_checks.py): the results a learner chose to
keep for their teacher and the teacher's optional spot-check, and the prize the organiser records as the judges awarded
it. Nobody is ranked by the platform, no
recitation is scored, no memorisation is a public figure, and no child takes part.

HOLDS. Built, held from the public, ON for the Owner's review accounts (gate.py: the hold gate.HOLD, written by the
apply as the register's next free id). The circle's parts also ask the teaching circle's own gate first (H28). Every
route asks the gate before it reads a byte of its body or anything kept, and a refusal reads nothing. No route here
calls a model, and none approves, attests or releases religious content.

ANSWERS. A body is read bounded (BODY_MOST bytes) as a JSON object with only the fields the route takes: a field it
does not take is refused without being named or kept, and no refusal says back a value sent. Another account's id
and an id that names nothing are answered alike (404, circle.NOT_FOUND).
"""
from __future__ import annotations

import json
import re
from typing import Any, Dict, Iterable, Optional

from fastapi import APIRouter, Depends, HTTPException, Request

from agentic_core.auth import one_delete as _one_delete
from agentic_core.auth.core import get_current_user
from agentic_core.religious_domain import circle as _ci
from agentic_core.religious_domain import roles as _roles
from agentic_core.religious_domain.circle_extras import competitions as _comp
from agentic_core.religious_domain.circle_extras import gate as _gate
from agentic_core.religious_domain.circle_extras import pinned as _pinned

HOLD = _gate.HOLD
BODY_MOST = 16 * 1024
_ASKS = [Depends(get_current_user)]
router = APIRouter(tags=["qep"], route_class=_roles.RoledRoute)


def _do(fn, *args):
    try:
        return fn(*args)
    except _ci.Refusal as r:
        raise HTTPException(status_code=r.status, detail=r.detail)


async def _body(request: Request, takes: Iterable[str]) -> Dict[str, Any]:
    raw = b""
    async for chunk in request.stream():
        raw += chunk
        if len(raw) > BODY_MOST:
            raise HTTPException(status_code=413, detail=f"Nothing was kept: a body is at most {BODY_MOST} bytes.")
    try:
        doc = json.loads(raw.decode("utf-8")) if raw.strip() else {}
    except (ValueError, UnicodeDecodeError, RecursionError):
        raise HTTPException(status_code=422, detail="Nothing was kept: the body is not JSON text.") from None
    if not isinstance(doc, dict):
        raise HTTPException(status_code=422, detail="Nothing was kept: the body is not a JSON object.")
    if set(doc) - set(takes):
        raise HTTPException(status_code=422, detail=("Nothing was kept: the body carries a field this route does not "
                                                     "take, and an unknown field is neither kept nor said back."))
    return doc


def _cid(b: Dict[str, Any]) -> Optional[str]:
    """G51 (FU-2906) - the circle being viewed, named in a body ("circle"), or None (the educator's first)."""
    c = b.get("circle")
    if c is None:
        return None
    if not isinstance(c, str) or not c or len(c) > 64:
        raise HTTPException(status_code=422, detail="Nothing was kept: a circle is named by its id.")
    return c


def _circle_who(user) -> dict:
    return _do(_gate.circle_caller, user if isinstance(user, dict) else None)


def _own_who(user) -> dict:
    return _do(_gate.own_caller, user if isinstance(user, dict) else None)


# ── W1828: the note pinned to a word, and the attestation ─────────────────────────────────────────────────────────
@router.get("/circle/teaching", dependencies=_ASKS)
async def qep_circle_teaching(circle_id: str | None = None, user: dict | None = Depends(get_current_user)):
    """W1828 - the notes pinned to a word and the attestations: the educator's own, or the learner's own."""
    who = _circle_who(user if isinstance(user, dict) else None)
    return _do(_pinned.view, who, circle_id)


@router.post("/circle/word-notes", dependencies=_ASKS)
async def qep_circle_word_note(request: Request, user: dict | None = Depends(get_current_user)):
    """W1828 - the educator pins a note to a word (by its number) of a passage assigned to a learner of their circle."""
    who = _circle_who(user if isinstance(user, dict) else None)
    b = await _body(request, ("assignment", "word", "note", "circle"))
    n = _do(_pinned.pin_word_note, who, b.get("assignment"), b.get("word"), b.get("note"), _cid(b))
    return {"word_note": _pinned._note_for_educator(n), "basis": ("pinned for that learner only, in your own words, "
                                                                  "beside the word of the passage you assigned")}


@router.delete("/circle/word-notes/{word_note_id}", dependencies=_ASKS)
async def qep_circle_word_note_delete(word_note_id: str, user: dict | None = Depends(get_current_user),
                                      confirm: Optional[str] = None):
    """W1828 - the learner takes a note pinned for them out of their view. G58 (FU-2703): NOTE_WORDS typed back, asked
    once the note is known to be the caller's."""
    who = _circle_who(user if isinstance(user, dict) else None)
    return {**_do(_pinned.delete_word_note, who, word_note_id, confirm),
            "journal": _one_delete.journal("circle", word_note_id, who), "basis": "the note is deleted from your view"}


@router.post("/circle/attestations", dependencies=_ASKS)
async def qep_circle_attest(request: Request, user: dict | None = Depends(get_current_user)):
    """W1828 - the educator records an attestation under their own name; its wording is held for a scholar."""
    who = _circle_who(user if isinstance(user, dict) else None)
    b = await _body(request, ("learner", "attested", "on", "circle"))
    a = _do(_pinned.attest, who, b.get("learner"), b.get("attested"), b.get("on"), _cid(b))
    return {"attestation": _pinned._attestation_for_educator(a, _pinned.wording_approved()),
            "basis": "kept under your own name, in your own words; the learner sees it only once its wording is reviewed"}


# ── W1829: the personal challenge, the circle's total, the judged event ───────────────────────────────────────────
@router.get("/challenge", dependencies=_ASKS)
async def qep_challenge(user: dict | None = Depends(get_current_user)):
    """W1829 - the caller's own challenge, with their own facts this week beside their own earlier weeks."""
    from agentic_core.religious_domain import api as q
    who = _own_who(user if isinstance(user, dict) else None)
    key = q._learner_key(str(who.get("username") or ""), who)
    facts = q._load_hifz(key).get("practice_facts") or []
    from agentic_core import holds as _holds2702
    return {**_do(_comp.challenge_view, who, facts if isinstance(facts, list) else []),
            "delivered": _holds2702.delivered_line(HOLD)}           # W2702 review 2 - the page's one plain line


@router.post("/challenge", dependencies=_ASKS)
async def qep_challenge_set(request: Request, user: dict | None = Depends(get_current_user)):
    """W1829 - the caller sets their challenge against their own past (one; a new one replaces it)."""
    who = _own_who(user if isinstance(user, dict) else None)
    b = await _body(request, ("fact", "against"))
    rec = _do(_comp.set_challenge, who, b.get("fact"), b.get("against"))
    return {"challenge": {k: rec[k] for k in ("fact", "against", "set_on")}, "basis": _comp.CHALLENGE_BASIS}


@router.delete("/challenge", dependencies=_ASKS)
async def qep_challenge_stop(user: dict | None = Depends(get_current_user)):
    """W1829 - the caller stops their challenge."""
    who = _own_who(user if isinstance(user, dict) else None)
    return {**_do(_comp.stop_challenge, who), "basis": "your challenge is stopped and no longer kept"}


@router.get("/circle/total", dependencies=_ASKS)
async def qep_circle_total(circle_id: str | None = None, user: dict | None = Depends(get_current_user)):
    """W1829 - the circle's shared total this week beside its earlier weeks: the circle's sum, never one learner's."""
    who = _circle_who(user if isinstance(user, dict) else None)
    return _do(_comp.shared_total, who, circle_id)


@router.get("/circle/events", dependencies=_ASKS)
async def qep_circle_events(circle_id: str | None = None, user: dict | None = Depends(get_current_user)):
    """W1829 - the judged events the caller organises, judges or may take part in."""
    who = _circle_who(user if isinstance(user, dict) else None)
    return _do(_comp.events_view, who, circle_id)


@router.post("/circle/events", dependencies=_ASKS)
async def qep_circle_event_make(request: Request, user: dict | None = Depends(get_current_user)):
    """W1829 - the organiser (the circle's educator) writes the criteria and names human judges; held until opened."""
    who = _circle_who(user if isinstance(user, dict) else None)
    b = await _body(request, ("title", "criteria", "judges", "circle", "practice_ai", "prize"))
    e = _do(_comp.make_event, who, b.get("title"), b.get("criteria"), b.get("judges"), b.get("practice_ai", False),
            b.get("prize"), _cid(b))
    return {"event": _do(_comp._event_shown, _ci._read(), e, who), "basis": _comp.SCHEME_HELD}


@router.post("/circle/events/{event_id}/open", dependencies=_ASKS)
async def qep_circle_event_open(event_id: str, user: dict | None = Depends(get_current_user)):
    """W1829 - the organiser opens the event to learners: only once a real marking scheme's read is recorded."""
    who = _circle_who(user if isinstance(user, dict) else None)
    e = _do(_comp.open_event, who, event_id)
    return {"event": _do(_comp._event_shown, _ci._read(), e, who), "basis": _comp.RANKS_NOBODY}


@router.post("/circle/events/{event_id}/entry", dependencies=_ASKS)
async def qep_circle_event_enter(event_id: str, user: dict | None = Depends(get_current_user)):
    """W1829 - a learner of the circle chooses to take part in an opened event."""
    who = _circle_who(user if isinstance(user, dict) else None)
    return {**_do(_comp.enter, who, event_id), "basis": "you take part by your own choice, and may leave at any time"}


@router.delete("/circle/events/{event_id}/entry", dependencies=_ASKS)
async def qep_circle_event_leave(event_id: str, user: dict | None = Depends(get_current_user)):
    """W1829 - an entrant leaves; their entry and every mark entered for them go with them."""
    who = _circle_who(user if isinstance(user, dict) else None)
    return {**_do(_comp.leave_event, who, event_id), "basis": "your entry and every mark entered for you are deleted"}


@router.post("/circle/events/{event_id}/marks", dependencies=_ASKS)
async def qep_circle_event_mark(event_id: str, request: Request, user: dict | None = Depends(get_current_user)):
    """W1829 - a named judge enters a mark for an entrant on one criterion (the judge's own; the platform only adds)."""
    who = _circle_who(user if isinstance(user, dict) else None)
    b = await _body(request, ("learner", "criterion", "mark"))
    return {**_do(_comp.enter_mark, who, event_id, b.get("learner"), b.get("criterion"), b.get("mark")),
            "basis": "kept as what you entered, under your name; the platform adds the judges' marks and ranks nobody"}


# ── G49 (W1909, P6.5 clauses 1 and 3): lessons and quizzes assigned, announcements, written feedback; the board ──────
def _coursework_who(user) -> dict:
    """The teaching circle's gate (H28: the public 423, a child 403) before anything is read."""
    return _do(_ci.caller, user if isinstance(user, dict) else None)


@router.get("/circle/coursework", dependencies=_ASKS)
async def qep_circle_coursework(circle_id: str | None = None, user: dict | None = Depends(get_current_user)):
    """W1909 - the educator's own circle (named, else the first) or the learner's own: lessons and quizzes assigned,
    announcements and written feedback."""
    from agentic_core.religious_domain.circle_extras import coursework as _cw
    who = _coursework_who(user)
    return _do(_cw.view, who, circle_id)


@router.post("/circle/lesson-assignments", dependencies=_ASKS)
async def qep_circle_lesson_assign(request: Request, user: dict | None = Depends(get_current_user)):
    """W1909 - the educator assigns a shown lesson, or its shown quiz, to a learner of their own circle."""
    from agentic_core.religious_domain.circle_extras import coursework as _cw
    who = _coursework_who(user)
    b = await _body(request, ("learner", "lesson", "quiz", "instruction"))
    a = _do(_cw.assign_lesson, who, b.get("learner"), b.get("lesson"), b.get("quiz", False), b.get("instruction"))
    return {"lesson_assignment": _cw._la_shown(a, False), "basis": _ci.FACTS_BASIS}


@router.post("/circle/lesson-assignments/{lesson_assignment_id}/done", dependencies=_ASKS)
async def qep_circle_lesson_done(lesson_assignment_id: str, user: dict | None = Depends(get_current_user)):
    """W1909 - the learner marks their own lesson or quiz assignment done (a dated fact)."""
    from agentic_core.religious_domain.circle_extras import coursework as _cw
    who = _coursework_who(user)
    return {"lesson_assignment": _cw._la_shown(_do(_cw.mark_done, who, lesson_assignment_id), True),
            "basis": _ci.FACTS_BASIS}


@router.post("/circle/announcements", dependencies=_ASKS)
async def qep_circle_announce(request: Request, user: dict | None = Depends(get_current_user)):
    """W1909 - the educator posts an announcement, in their own words, to one of their own circles."""
    from agentic_core.religious_domain.circle_extras import coursework as _cw
    who = _coursework_who(user)
    b = await _body(request, ("text", "circle"))
    x = _do(_cw.announce, who, b.get("text"), b.get("circle"))
    return {"announcement": {k: x[k] for k in ("id", "text", "posted_on")},
            "basis": "read by this circle's learners only, in your own words"}


@router.post("/circle/shares/{share_id}/feedback", dependencies=_ASKS)
async def qep_circle_feedback(share_id: str, request: Request, user: dict | None = Depends(get_current_user)):
    """W1909 - the educator's written feedback on one share made with them (never a grade or a score)."""
    from agentic_core.religious_domain.circle_extras import coursework as _cw
    who = _coursework_who(user)
    b = await _body(request, ("text",))
    return {"feedback": _cw._fb_shown(_do(_cw.write_feedback, who, share_id, b.get("text"))),
            "basis": _cw.FEEDBACK_BASIS}


@router.get("/circle/board", dependencies=_ASKS)
async def qep_circle_board(circle_id: str | None = None, user: dict | None = Depends(get_current_user)):
    """W1909 (clause 3, hold H12; X3) - the caller's own circle's effort board: its educator's, or a learner's who
    chose to be on it; adults only, never a child."""
    from agentic_core.religious_domain.circle_extras import board as _board
    who = _do(_board.caller, user if isinstance(user, dict) else None)
    return _do(_board.view, who, circle_id)


@router.post("/circle/board", dependencies=_ASKS)
async def qep_circle_board_choose(request: Request, user: dict | None = Depends(get_current_user)):
    """W1909 (H12) - a learner chooses to be on their circle's board ({"on": true}) or leaves it ({"on": false})."""
    from agentic_core.religious_domain.circle_extras import board as _board
    who = _do(_board.caller, user if isinstance(user, dict) else None)
    b = await _body(request, ("on",))
    return {**_do(_board.choose, who, b.get("on")), "basis": "your own choice: off unless you choose it, off at once"}


#  ── X2 (W1953, P6.16 clause 6; merged round G53): an entrant's own practice take in an adult practice competition ──
@router.post("/circle/events/{event_id}/practice/{surah_number}/{ayah_number}", dependencies=_ASKS)
async def qep_circle_event_practice(event_id: str, surah_number: str, ayah_number: str, request: Request,
                                    user: dict | None = Depends(get_current_user)):
    """X2 - an entrant checks one take of a verse with recitation scoring, for themselves only: the circle's gate (a
    child's account refused), then the event (the caller's own entry, open, practice chosen), then recitation scoring's
    own hold, then the verse's numbers; only then is the take read. The result carries the one label; nothing is kept,
    added to the judges' marks or used to list anyone. Prizes are judged by people."""
    from agentic_core.religious_domain import recitation_scoring as _rs
    who = _circle_who(user if isinstance(user, dict) else None)
    _do(_comp.practice_gate, who, event_id)
    _rs._held(who)
    if not all(re.fullmatch(r"[0-9]{1,3}", str(x)) for x in (surah_number, ayah_number)):
        raise HTTPException(status_code=422, detail=("Nothing was scored: a verse is named by its surah and ayah "
                                                     "numbers, in the digits 0 to 9."))
    out = await _rs.score_verse(int(surah_number), int(ayah_number), request)
    return {**out, "event": event_id, "yours_only": True, "practice_said": _comp.PRACTICE_SAID,
            "prizes_said": _comp.PRIZES_SAID}


#  ── G81 (FU-2939): the prize, recorded as the judges awarded it ─────────────────────────────────────────────────────
@router.post("/circle/events/{event_id}/award", dependencies=_ASKS)
async def qep_circle_event_award(event_id: str, request: Request, user: dict | None = Depends(get_current_user)):
    """FU-2939 - the organiser records the entrant the judges awarded the prize, and which judges: a person's decision."""
    who = _circle_who(user if isinstance(user, dict) else None)
    b = await _body(request, ("learner", "judges"))
    return {"award": _do(_comp.record_award, who, event_id, b.get("learner"), b.get("judges")),
            "basis": _comp.AWARD_SAID, "prizes_said": _comp.PRIZES_SAID}


#  ── G81 (FU-2936): a scoring result kept by the learner for their teacher, and the teacher's optional spot-check ─────
def _scoring_who(user) -> dict:
    """The circle's gate, then recitation scoring's own hold: what is kept here is a scoring result."""
    from agentic_core.religious_domain import recitation_scoring as _rs
    who = _circle_who(user)
    _rs._held(who)
    return who


@router.get("/circle/kept-results", dependencies=_ASKS)
async def qep_circle_kept_results(circle_id: str | None = None, user: dict | None = Depends(get_current_user)):
    """FU-2936 - the learner's own kept results, or those kept for the educator, each with its spot-check if any."""
    from agentic_core.religious_domain.circle_extras import spot_checks as _sc
    return _do(_sc.view, _scoring_who(user), circle_id)


@router.post("/circle/kept-results", dependencies=_ASKS)
async def qep_circle_keep_result(request: Request, user: dict | None = Depends(get_current_user)):
    """FU-2936 - the learner keeps one result's findings for their teacher, by their own consent; never the take."""
    from agentic_core.religious_domain.circle_extras import spot_checks as _sc
    who = _scoring_who(user)
    b = await _body(request, ("result", "consent"))
    return {"kept_result": _do(_sc.keep, who, b.get("result"), b.get("consent")), "basis": _sc.NOT_A_GATE}


@router.delete("/circle/kept-results/{kept_id}", dependencies=_ASKS)
async def qep_circle_remove_result(kept_id: str, user: dict | None = Depends(get_current_user)):
    """FU-2936 - the learner removes a result they kept, with anything a teacher wrote on it. The circle's gate only: a
    learner takes their own back even where scoring is closed to them."""
    from agentic_core.religious_domain.circle_extras import spot_checks as _sc
    who = _circle_who(user if isinstance(user, dict) else None)
    return {**_do(_sc.remove, who, kept_id), "journal": _one_delete.journal("circle", kept_id, who),
            "basis": "removed, with anything your teacher wrote on it"}


@router.post("/circle/kept-results/{kept_id}/spot-check", dependencies=_ASKS)
async def qep_circle_spot_check(kept_id: str, request: Request, user: dict | None = Depends(get_current_user)):
    """FU-2936 - the educator's optional look at a result a learner of theirs kept: their name, the day, their words."""
    from agentic_core.religious_domain.circle_extras import spot_checks as _sc
    who = _scoring_who(user)
    b = await _body(request, ("says", "words"))
    return {"kept_result": _do(_sc.spot_check, who, kept_id, b.get("says"), b.get("words")), "basis": _sc.NOT_A_GATE}
