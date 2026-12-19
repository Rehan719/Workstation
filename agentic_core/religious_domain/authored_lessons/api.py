"""The routes of W1905's lessons and explanations (P6.3 clauses 1 and 6), under /api/v1/qep. See the package's words.

THE AUTHOR'S (a named author only; never held, never public; 403 to every other account, a review account's attempt
logged):  GET /authoring (their own lessons whole, every version and decision, and the verses learners asked about, as
counts); POST /authoring/lessons (a draft, version 1); PUT /authoring/lessons/{qep_lesson_id} (a draft changed in
place, or a new version put to the scholars); POST /authoring/lessons/{qep_lesson_id}/submit (the draft put to the
scholars); POST /authoring/lessons/{qep_lesson_id}/explanations (an explanation of one of its passages, put to the
scholars). Another author's id and an id that names nothing are answered alike (404).

THE LEARNER'S (held: the package's hold; 423 with the held sentence to every account it does not open for, as every
hold answers (F05 review); a child's account always refused, 403):  GET /authored-lessons and GET /authored-lessons/{qep_lesson_id} (the versions a scholar approved, each with
the scholar's name and date, "a newer version is in review" where one is; a review account also sees drafts banded);
POST /explanation-requests (a request for an explanation of a passage, kept only after the opt-in); GET
/explanation-requests and GET /explanation-requests/{explanation_request_id} (the learner's own, "requested" or the
approved text).

Every body is read bounded (32 KB) as JSON and checked here: a field the route does not take is refused without being
named, and nothing sent is said back.
"""
from __future__ import annotations

import json

from fastapi import APIRouter, Depends, HTTPException, Request

from agentic_core.auth.core import get_current_user
from agentic_core.religious_domain import roles as _roles
from agentic_core.religious_domain.authored_lessons import explanations as _ex
from agentic_core.religious_domain.authored_lessons import store as _st

_ASKS = [Depends(get_current_user)]
router = APIRouter(tags=["qep"], route_class=_roles.RoledRoute)
NOT_PUBLISHED = "No lesson a scholar approved has this id."
NONE_SHOWN = "No lesson written by a named author has been approved by a rostered scholar yet."
SHOWN_BASIS = ("a lesson is shown only in the latest version a scholar on the roster, rostered for its track, approved "
               "in its exact text at the review store's decide route; an edited text is a new version, withheld until "
               "it is approved, and the earlier approved version is shown meanwhile with \"a newer version is in "
               "review\"; every decision on every version is kept")
DRAFTS_BASIS = ("shown to this review account only, in a reviewer view, each marked 'draft, not approved by a scholar' "
                "(hold H09); a review account never approves, releases or edits a lesson")
AUTHOR_BASIS = ("your own lessons and explanations, every version and every decision a scholar recorded on them, "
                "kept; a draft is yours to change, a version put to the scholars is never changed (an edit is a new "
                "version); a learner sees a version only once a scholar on the roster approves its exact text")


def _go(fn, *a):
    from agentic_core.config import StoreUnavailable
    try:
        return fn(*a)
    except _st.Refusal as r:
        raise HTTPException(status_code=r.status, detail=r.detail)
    except StoreUnavailable as e:
        raise HTTPException(status_code=503, detail=f"{e}. Nothing was changed.")


async def _doc(request: Request):
    """The JSON body, read in chunks and refused past its bound before it is parsed; never said back."""
    body = b""
    async for chunk in request.stream():
        body += chunk
        if len(body) > _st.MOST_BYTES:
            raise HTTPException(status_code=413, detail=f"Nothing was kept: a body is at most {_st.MOST_BYTES} bytes.")
    try:
        return json.loads(body.decode("utf-8")) if body.strip() else None
    except (UnicodeDecodeError, ValueError, RecursionError):
        raise HTTPException(status_code=422, detail="Nothing was kept: the body is not JSON text.")


def _author(user):
    return _go(_st.author_of, user if isinstance(user, dict) else None)


def _learner(user):
    """The signed-in adult the package's hold opens for, or the held refusal (423, as every hold; F05 review): a child's
    account never (403)."""
    from agentic_core.religious_domain import authored_lessons as _al
    from agentic_core.holds import install_person as _person2702   # W2702 - sign-in off: the install's owner
    who = _person2702(user)
    if _al._child(who):
        raise HTTPException(status_code=403, detail=_al.CHILD_NEVER)
    if not _al.opens(who):
        raise HTTPException(status_code=423, detail=_al.HELD)     # F05 review: a hold answers 423, as every hold
    return who


def _key(who):
    from agentic_core.religious_domain import api as _q
    return _q._learner_key(str(who.get("username")), who)


# ── the author's ─────────────────────────────────────────────────────────────────────────────────────────────────
@router.get("/authoring", dependencies=_ASKS)
async def lesson_authoring(user: dict | None = Depends(get_current_user)):
    """The named author's own page: their lessons whole, and the verses learners asked about (counts, never who)."""
    from agentic_core.religious_domain import lessons as _ls
    who = _author(user if isinstance(user, dict) else None)
    mine = _go(lambda: [_st.author_view(r) for r in _st.every() if _st._mine(r, who)])
    return {"lessons": mine, "count": len(mine), "requested": _go(_ex.requested_counts), "tracks": _ls.tracks_said(),
            "basis": AUTHOR_BASIS}


@router.post("/authoring/lessons", dependencies=_ASKS)
async def lesson_authoring_create(request: Request, user: dict | None = Depends(get_current_user)):
    """A new lesson, version 1, a draft: the author's own until they put it to the scholars."""
    who = _author(user if isinstance(user, dict) else None)
    rec = _go(_st.create, who, await _doc(request))
    return {"lesson": _st.author_view(rec), "said": "draft version 1 kept; put it to the scholars when it is ready",
            "basis": AUTHOR_BASIS}


@router.put("/authoring/lessons/{qep_lesson_id}", dependencies=_ASKS)
async def lesson_authoring_edit(qep_lesson_id: str, request: Request, user: dict | None = Depends(get_current_user)):
    """An edit: a draft changed in place, or (once put to the scholars) a new version put to them at once."""
    who = _author(user if isinstance(user, dict) else None)
    _go(_st._own, who, qep_lesson_id)                 # another author's id is not found before the body is read
    rec, said = _go(_st.edit, who, qep_lesson_id, await _doc(request))
    return {"lesson": _st.author_view(rec), "said": said, "basis": AUTHOR_BASIS}


@router.post("/authoring/lessons/{qep_lesson_id}/submit", dependencies=_ASKS)
async def lesson_authoring_submit(qep_lesson_id: str, user: dict | None = Depends(get_current_user)):
    """The draft put to the scholars rostered for its track: from now on it is never changed."""
    who = _author(user if isinstance(user, dict) else None)
    rec, said = _go(_st.submit, who, qep_lesson_id)
    return {"lesson": _st.author_view(rec), "said": said, "basis": AUTHOR_BASIS}


@router.post("/authoring/lessons/{qep_lesson_id}/explanations", dependencies=_ASKS)
async def lesson_authoring_explanation(qep_lesson_id: str, request: Request,
                                       user: dict | None = Depends(get_current_user)):
    """An explanation of one of the lesson's passages, in English, put to the scholars at once."""
    who = _author(user if isinstance(user, dict) else None)
    _go(_st._own, who, qep_lesson_id)
    rec, said = _go(_st.write_explanation, who, qep_lesson_id, await _doc(request))
    return {"lesson": _st.author_view(rec), "said": said, "basis": AUTHOR_BASIS}


# ── the learner's (held) ─────────────────────────────────────────────────────────────────────────────────────────
def _none_said() -> str:
    from agentic_core.api import scholar_review as _sr
    if _sr.roster_is_empty():                        # published_body's own sentence: no scholar is on the roster
        return NONE_SHOWN + " " + _sr.published_body(_st.lesson_key("L-000000000000", 1), "")[2]
    return NONE_SHOWN


@router.get("/authored-lessons", dependencies=_ASKS)
async def authored_lessons(user: dict | None = Depends(get_current_user)):
    """The lessons a learner is shown; a review account also sees the drafts, banded, in a reviewer view."""
    from agentic_core import holds as _holds
    from agentic_core.religious_domain import authored_lessons as _al
    who = _learner(user if isinstance(user, dict) else None)
    recs = _go(_st.every)
    views = [(r, _st.learner_view(r)) for r in recs]
    shown = [v for _r, v in views if v]
    out = {"lessons": shown, "count": len(shown), "said": f"{len(shown)} lesson(s) a scholar approved" if shown
           else _none_said(), "basis": SHOWN_BASIS,
           "delivered": _holds.delivered_line(_al.HOLD)}           # W2702 review 2 - the page's one plain line
    if _al.review_view(who):
        drafts = [d for d in (_st.draft_view(r) for r in recs) if d]
        out.update(drafts=[{**d, "band": _holds.delivered_line("H09")} for d in drafts],
                   band=_holds.delivered_line("H09"), drafts_basis=DRAFTS_BASIS)
    return out


@router.get("/authored-lessons/{qep_lesson_id}", dependencies=_ASKS)
async def authored_lesson(qep_lesson_id: str, user: dict | None = Depends(get_current_user)):
    """One lesson as a learner is shown it, with the explanations a scholar approved and this learner's requests."""
    from agentic_core import holds as _holds
    from agentic_core.religious_domain import authored_lessons as _al
    who = _learner(user if isinstance(user, dict) else None)
    rec = _go(_st.load, qep_lesson_id) if _st.ID_RE.fullmatch(str(qep_lesson_id or "")) else None
    view = _st.learner_view(rec) if rec else None
    draft = _st.draft_view(rec) if rec and _al.review_view(who) else None
    if draft is not None:
        draft = {**draft, "band": _holds.delivered_line("H09")}
    if view is None and draft is None:
        raise HTTPException(status_code=404, detail=NOT_PUBLISHED)
    verses = {_st.verse_of(p) for p in ((view or {}).get("passages") or (draft or {}).get("passages") or [])}
    reqs = [_ex.view(r) for r in _go(_ex.mine, _key(who)) if r.get("passage") in verses]
    out = {"lesson": view, "requests": reqs, "basis": SHOWN_BASIS}
    if view is None:
        out["withheld"] = _st.shown(rec)[1]
    if draft is not None:
        out.update(draft=draft, drafts_basis=DRAFTS_BASIS)
    return out


@router.post("/explanation-requests", dependencies=_ASKS)
async def explanation_request(request: Request, user: dict | None = Depends(get_current_user)):
    """"Explain this passage": kept as the learner's request (after their opt-in), shown "requested" until a scholar
    approves an explanation of that verse."""
    from agentic_core.religious_domain import api as _q
    who = _learner(user if isinstance(user, dict) else None)
    doc = await _doc(request)
    ref = _st.passage(doc.get("passage")) if isinstance(doc, dict) and set(doc) == {"passage"} else None
    if ref is None:
        raise HTTPException(status_code=422, detail=("Nothing was kept: a request is sent as its passage only, "
                                                     "surah:ayah in plain digits, the ayah within its surah"))
    key = _key(who)
    _q._kept_only_after_opt_in(key, who, "your request for an explanation of a passage")       # W1729
    r = _go(_ex.ask, key, who, ref)
    return {"request": _ex.view(r), "basis": ("kept as your own request: the passage and when you asked, yours to "
                                              "export or delete with your record")}


@router.get("/explanation-requests", dependencies=_ASKS)
async def explanation_requests(user: dict | None = Depends(get_current_user)):
    """The learner's own requests, each "requested" or answered with a scholar's approved text."""
    who = _learner(user if isinstance(user, dict) else None)
    reqs = [_ex.view(r) for r in _go(_ex.mine, _key(who))]
    return {"requests": reqs, "count": len(reqs), "basis": "your own requests, keyed by your account only"}


@router.get("/explanation-requests/{explanation_request_id}", dependencies=_ASKS)
async def explanation_request_one(explanation_request_id: str, user: dict | None = Depends(get_current_user)):
    """One of the learner's own requests; another learner's id and an id that names nothing are answered alike."""
    who = _learner(user if isinstance(user, dict) else None)
    return {"request": _go(_ex.one, _key(who), explanation_request_id),
            "basis": "your own request, keyed by your account only"}


# ── G49 (W1907, P6.3 clauses 4 and 8): a lesson's quiz, and badges for recorded facts ───────────────────────────────
QUIZ_BASIS = ("a quiz is shown only in the latest version a scholar on the roster, rostered for its lesson's track, "
              "approved in its exact text, and only while its lesson is shown; it checks written knowledge only and "
              "says nothing about recitation; your answers are checked against the approved key and only the fact that "
              "you finished it is kept, after your opt-in, in your own record")


@router.post("/quiz-authoring/{qep_lesson_id}", dependencies=_ASKS)
async def lesson_quiz_authoring(qep_lesson_id: str, request: Request, user: dict | None = Depends(get_current_user)):
    """W1907 - the author writes their lesson's quiz: a new version, put to the scholars at once."""
    from agentic_core.religious_domain.authored_lessons import quiz as _qz
    who = _author(user if isinstance(user, dict) else None)
    _go(_st._own, who, qep_lesson_id)                 # another author's id is not found before the body is read
    rec, said = _go(_qz.write, who, qep_lesson_id, await _doc(request))
    return {"lesson": _st.author_view(rec), "said": said, "basis": AUTHOR_BASIS}


@router.get("/lesson-quizzes/{qep_lesson_id}", dependencies=_ASKS)
async def lesson_quiz(qep_lesson_id: str, user: dict | None = Depends(get_current_user)):
    """W1907 - a lesson's quiz as a learner is shown it (never the key); a review account also sees the draft, banded."""
    from agentic_core import holds as _holds
    from agentic_core.religious_domain import authored_lessons as _al
    from agentic_core.religious_domain.authored_lessons import quiz as _qz
    who = _learner(user if isinstance(user, dict) else None)
    rec = _go(_st.load, qep_lesson_id) if _st.ID_RE.fullmatch(str(qep_lesson_id or "")) else None
    view = _go(_qz.learner_view, rec) if rec else None
    draft = _go(_qz.draft_view, rec) if rec and _al.review_view(who) else None
    if view is None and draft is None:
        if rec is None or _st.learner_view(rec) is None:      # a draft lesson's id is answered as none
            raise HTTPException(status_code=404, detail=NOT_PUBLISHED)
        return {"quiz": None, "withheld": _qz.shown(rec)[1], "said": _qz.NOT_RECITATION, "basis": QUIZ_BASIS}
    out = {"quiz": view, "said": _qz.NOT_RECITATION, "basis": QUIZ_BASIS}
    if view is None:
        out["withheld"] = _qz.shown(rec)[1]
    if draft is not None:
        out.update(draft={**draft, "band": _holds.delivered_line("H09")}, drafts_basis=DRAFTS_BASIS)
    return out


@router.post("/lesson-quizzes/{qep_lesson_id}/answers", dependencies=_ASKS)
async def lesson_quiz_answers(qep_lesson_id: str, request: Request, user: dict | None = Depends(get_current_user)):
    """W1907 - the learner's answers checked against the approved key, question by question; the fact that they
    finished it kept only after their opt-in. Nothing about recitation is read, asked or said."""
    from agentic_core.religious_domain import api as _q
    from agentic_core.religious_domain.authored_lessons import quiz as _qz
    who = _learner(user if isinstance(user, dict) else None)
    rec = _go(_st.load, qep_lesson_id) if _st.ID_RE.fullmatch(str(qep_lesson_id or "")) else None
    if rec is None:
        raise HTTPException(status_code=404, detail=NOT_PUBLISHED)
    said, fact = _go(_qz.check, rec, await _doc(request))
    key = _key(who)
    try:
        _q._kept_only_after_opt_in(key, who, "the fact that you finished this quiz")          # W1729
    except HTTPException as e:
        return {**said, "kept": False, "kept_said": e.detail, "basis": QUIZ_BASIS}
    _go(_qz.keep_fact, key, who, fact)
    return {**said, "kept": True, "kept_said": _qz.KEPT, "basis": QUIZ_BASIS}


@router.get("/badges", dependencies=_ASKS)
async def learner_badges(user: dict | None = Depends(get_current_user)):
    """W1907 (clause 8) - the signed-in learner's own badges, each naming a fact they recorded; never for recitation,
    never compared (held: gamification.BADGE_HOLD, on for review accounts only; never a child's account)."""
    from agentic_core import holds as _holds
    from agentic_core.religious_domain.learning import gamification as _gm
    who = _learner(user if isinstance(user, dict) else None)
    try:
        opened = _holds.is_open("H61", who)          # gamification.BADGE_HOLD
    except Exception:                       # noqa: BLE001 - a register not read whole opens nothing
        opened = False
    if not opened:
        raise HTTPException(status_code=423, detail=_gm.BADGES_HELD)
    badges = _go(_gm.badges_of, _key(who))
    return {"badges": badges, "count": len(badges), "said": _gm.BADGES_SAID,
            "basis": "your own completions file only: no one else's badges, no comparison and no order of people"}
