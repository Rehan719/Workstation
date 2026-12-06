"""The routes of W1906 (P6.3 clauses 2, 3, 5 and 7), under /api/v1/qep. See tracks.py, player.py, path.py and
completion.py for the rules; these routes only hand them the account signed in and say their refusals.

Every route is held (tracks.HOLD; 423 with the held sentence, which says what opens it, to every account it does not
open for, as every hold answers (F05 review); a child's account always refused, 403):
  GET /tracks                          the four tracks in decision 13's order, each open or "not open" with what is
                                       missing; an open track's course (the lessons a learner is played) and what this
                                       learner finished of it
  GET /tracks/{track_id}               one track's page (the fixed four; another id is not found)
  GET /player/{qep_lesson_id}          the lesson player: the approved version on an open track, part by part, each with
                                       its text equivalent; a review account also the draft, banded (hold H09)
  POST /player/{qep_lesson_id}/completion   the learner finished the activity: a fact, kept after the opt-in
  GET /learning-goals                  the fixed list of goals Settings offers
  GET /next-lesson?goal=               the next lesson for the goal the learner chose, saying why (no model)
  POST /courses/{course_id}/completion-record   the record of completion (qep_flagship.certifications): refused (404)
                                       without the learner's recorded completion of every lesson of the course;
                                       is_credential false and "not a credential" once made
A lesson id that is not played to this account, another learner's anything and an id that names nothing are answered
alike. Nothing sent is said back; no route here reads a body.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException

from agentic_core.auth.core import get_current_user
from agentic_core.religious_domain import roles as _roles
from agentic_core.religious_domain.authored_lessons import completion as _cp
from agentic_core.religious_domain.authored_lessons import path as _path
from agentic_core.religious_domain.authored_lessons import player as _pl
from agentic_core.religious_domain.authored_lessons import store as _st
from agentic_core.religious_domain.authored_lessons import tracks as _tr

_ASKS = [Depends(get_current_user)]
router = APIRouter(tags=["qep"], route_class=_roles.RoledRoute)
NO_TRACK = "No track has this id: the tracks are reading-foundations, tajwid, quranic-arabic and tafsir."
NO_RECORD = ("No record of completion is made: no completion of every lesson of this course is recorded for this "
             "account.")
TRACKS_BASIS = _tr.STATE_BASIS + "; the order is " + _tr.ORDER_SAID
PLAYER_BASIS = ("a lesson is played only in the version a scholar on the roster approved in its exact text, on an open "
                "track; each part carries a text equivalent; the Arabic of a passage is drawn from the verified source "
                "text by its number, never typed; audio only where its register row permits it, fetched per request "
                "and never cached here; video only with a licensed row and captions")
DRAFT_BASIS = ("shown to this review account only, in a reviewer view, marked 'draft, not approved by a scholar' (hold "
               "H09); a review account never approves, releases or edits a lesson")


def _go(fn, *a):
    from agentic_core.config import StoreUnavailable
    try:
        return fn(*a)
    except _st.Refusal as r:
        raise HTTPException(status_code=r.status, detail=r.detail)
    except StoreUnavailable as e:
        raise HTTPException(status_code=503, detail=f"{e}. Nothing was changed.")


def _learner(user):
    """The signed-in adult the hold opens for, or the held refusal (423, as every hold; F05 review): a child's account
    never (403)."""
    from agentic_core.holds import install_person as _person2702   # W2702 - sign-in off: the install's owner
    who = _person2702(user)
    if _tr._child(who):
        raise HTTPException(status_code=403, detail=_tr.CHILD_NEVER)
    if not _tr.opens(who):
        raise HTTPException(status_code=423, detail=_tr.HELD)     # F05 review: a hold answers 423, as every hold
    return who


def _key(who):
    from agentic_core.religious_domain import api as _q
    return _q._learner_key(str(who.get("username")), who)


def _track_page(t, key):
    page = dict(t)
    if t["open"]:
        course = _go(_pl.course, t["id"])
        page["course"] = [{"id": x["id"], "version": x["version"], "objective": _path._objective(x)} for x in course]
        page["finished"] = _go(_cp.summary, key, t["id"])
    else:
        page["course"] = []
    return page


@router.get("/tracks", dependencies=_ASKS)
async def qep_tracks(user: dict | None = Depends(get_current_user)):
    """The four tracks in the learner-facing order, each with its state and what is missing."""
    who = _learner(user if isinstance(user, dict) else None)
    key = _key(who)
    pages = [_track_page(t, key) for t in _go(_tr.every)]
    from agentic_core import holds as _holds2702
    return {"tracks": pages, "open": [t["id"] for t in pages if t["open"]], "order": _tr.ORDER_SAID,
            "basis": TRACKS_BASIS, "delivered": _holds2702.delivered_line(_tr.HOLD)}   # review 2 - the page's line


@router.get("/tracks/{track_id}", dependencies=_ASKS)
async def qep_track(track_id: str, user: dict | None = Depends(get_current_user)):
    """One track's page: its state, and when open its course and what this learner finished of it."""
    who = _learner(user if isinstance(user, dict) else None)
    if track_id not in _tr.TRACK_IDS:
        raise HTTPException(status_code=404, detail=NO_TRACK)
    return {"track": _track_page(_go(_tr.state, track_id), _key(who)), "basis": TRACKS_BASIS}


@router.get("/player/{qep_lesson_id}", dependencies=_ASKS)
async def qep_player(qep_lesson_id: str, user: dict | None = Depends(get_current_user)):
    """The lesson player: the approved version's parts on an open track; a review account also the draft, banded."""
    who = _learner(user if isinstance(user, dict) else None)
    rec = _go(_st.load, qep_lesson_id) if _st.ID_RE.fullmatch(str(qep_lesson_id or "")) else None
    played = _go(_pl.played, rec) if rec else None
    draft = _go(_pl.draft, rec) if rec and _tr.review_view(who) else None
    if played is None and draft is None:
        raise HTTPException(status_code=404, detail=_pl.NOT_PLAYED)
    out = {"lesson": played, "basis": PLAYER_BASIS}
    if draft is not None:
        out.update(draft=draft, drafts_basis=DRAFT_BASIS)
    return out


@router.post("/player/{qep_lesson_id}/completion", dependencies=_ASKS)
async def qep_player_completion(qep_lesson_id: str, user: dict | None = Depends(get_current_user)):
    """The learner finished the lesson's activity: a fact on the version played, kept after the opt-in."""
    from agentic_core.religious_domain import api as _q
    who = _learner(user if isinstance(user, dict) else None)
    rec = _go(_st.load, qep_lesson_id) if _st.ID_RE.fullmatch(str(qep_lesson_id or "")) else None
    if rec is None or _go(_pl.played, rec) is None:
        raise HTTPException(status_code=404, detail=_pl.NOT_PLAYED)
    key = _key(who)
    _q._kept_only_after_opt_in(key, who, "your record that you finished a lesson")       # W1729
    fact = _go(_cp.finish, key, who, rec)
    return {"completion": fact, "said": _cp.FINISHED,
            "basis": "kept as your own record: the lesson, the version you were played and when; yours to export or "
                     "delete with your record"}


@router.get("/learning-goals", dependencies=_ASKS)
async def qep_learning_goals(user: dict | None = Depends(get_current_user)):
    """The fixed list of goals a learner may state in Settings (nothing is inferred)."""
    _learner(user if isinstance(user, dict) else None)
    return {"goals": _path.goals(), "basis": _path.BASIS}


@router.get("/next-lesson", dependencies=_ASKS)
async def qep_next_lesson(goal: str = "", user: dict | None = Depends(get_current_user)):
    """The next lesson for the goal the learner stated, with why; never inferred, never a model."""
    who = _learner(user if isinstance(user, dict) else None)
    if goal and goal not in _path.GOALS:
        raise HTTPException(status_code=422, detail="goal is one of the goals Settings offers (GET /learning-goals).")
    return _go(_path.suggest, _key(who), goal or None)


@router.post("/courses/{course_id}/completion-record", dependencies=_ASKS)
async def qep_completion_record(course_id: str, user: dict | None = Depends(get_current_user)):
    """The record of completion (A.12.2): made by qep_flagship.certifications from this learner's recorded completion
    of every lesson of the course, and never a credential; refused without it."""
    from agentic_core.reactor.religion.qep_flagship import qep_flagship_service
    from agentic_core.religious_domain import api as _q
    who = _learner(user if isinstance(user, dict) else None)
    key = _key(who)
    _q._kept_only_after_opt_in(key, who, "your record of completion")       # W1729
    #  review 1 (2026-12-04) - probed: an id of another shape was answered with a shorter 404 than an unknown course or
    #  one this learner has not completed; every course id now reaches certifications(), whose progress reader
    #  (completion.course_progress) refuses an id that is not one of the four tracks, so every refusal reads alike
    try:
        got = await qep_flagship_service.certifications(key, course_id)
    except _st.Refusal as r:
        raise HTTPException(status_code=r.status, detail=r.detail)
    if got.get("status") != "RECORDED" or got.get("is_credential") is not False:
        raise HTTPException(status_code=404, detail=NO_RECORD + " " + str(got.get("detail") or ""))
    return {"record": got, "said": got["detail"], "is_credential": False}
