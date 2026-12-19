"""MEMORISATION EXTRAS (W1908; P6.4; element V18): a map of the learner's own reviews, loop and segment of a reference
recitation, export and import of the learner's own portion plan, and method tips. Mounted by one line of
religious_domain/api.py under /api/v1/qep/memorisation.

HOLDS. The map, loop and segment, and the plan file are built and held from the public under the hold whose id is
HOLD (docs/HOLDS_REGISTER.json, "memorisation extras: the review map, loop and segment, plan export and import"):
they open for one of the Owner's review accounts only (agentic_core/holds.py is_open, the account signed in, read by
the server), never for a child's account (adults only, question Q-B1) and, with sign-in off, for no one. A held
route refuses (423, as every hold; a child's account 403) in one sentence and reads nothing. Method tips are under hold H09 (tips.py): the public sees only a
tip a scholar approved in its exact text from a read method source (none, today), a review account sees the drafts
banded. No tester, AI or review account approves or releases religious content: a named scholar on the roster does.

RELIGIOUS CONTENT. Nothing here holds, composes or changes Qur'an text: a verse is named by its surah and ayah numbers,
a portion by its track and bounds, a recitation segment by word and verse numbers from the timings the server checked;
nothing synthesises a voice, scores a recitation or says how well anything is known; no model is called by any route
here, and the publisher's audio is never handed to one.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request

from agentic_core.auth.core import get_current_user
from agentic_core.religious_domain import roles as _roles
from agentic_core.religious_domain.memorisation_extras import plans as _plans
from agentic_core.religious_domain.memorisation_extras import playback as _playback
from agentic_core.religious_domain.memorisation_extras import review_map as _map
from agentic_core.religious_domain.memorisation_extras import tips as _tips

#  the hold's id: the next free id of docs/HOLDS_REGISTER.json, written here by w1908_apply.py and its row added by
#  w1908_part2_apply.py, each found by the row's what, never typed by hand
HOLD = "H29"
HOLD_WHAT = "memorisation extras: the review map, loop and segment, plan export and import"
EXTRAS_HELD = ("The map of your reviews, looping and segments of a reference recitation, and your plan's export and "
               "import are built and held from the public until the Owner releases them; they are on for the Owner's "
               "review accounts only, and never for a child's account.")
OPENS_WHEN = ("the Owner's dated release; for loop and segment also the publisher's register row permitting a fetched "
              "recitation to be played again; for method tips a read method source and a scholar's approval of each")
_ASKS = [Depends(get_current_user)]
router = APIRouter(prefix="/memorisation", tags=["qep"], route_class=_roles.RoledRoute)


def _opened(user) -> bool:
    """The hold's decision for the account signed in: a review account's, never a child's, never with sign-in off."""
    from agentic_core import holds as _holds
    from agentic_core.auth import core as _core
    from agentic_core.holds import install_person as _person2702   # W2702 - sign-in off: the install's owner
    who = _person2702(user)
    if who is None or isinstance(who.get("child"), dict) or _core.is_child_account(who):
        return False
    return _holds.is_open("H29", who)


def _held(user) -> None:
    if not _opened(user):
        #  F05 review: a hold answers 423 with its sentence, as every hold does; a child's account keeps its 403
        from agentic_core.holds import install_person as _person2702   # W2702 - sign-in off: the install's owner
        who = _person2702(user)
        from agentic_core.auth import core as _core
        child = who is not None and (isinstance(who.get("child"), dict) or who.get("review_mode") == "child"
                                     or _core.is_child_account(who))
        if child:
            raise HTTPException(status_code=403, detail=f"{EXTRAS_HELD} {_map.NOT_A_CERTIFICATION}")
        raise HTTPException(status_code=423, detail=f"{EXTRAS_HELD} {_map.NOT_A_CERTIFICATION}")


def _q():
    from agentic_core.religious_domain import api as q
    return q


@router.get("/extras", dependencies=_ASKS)
async def memorisation_extras(user: dict | None = Depends(get_current_user)):
    """The hold's answer for the account signed in, and what each feature needs to open."""
    from agentic_core import holds as _holds
    from agentic_core.holds import install_person as _person2702   # W2702 - sign-in off: the install's owner
    who = _person2702(user)
    opened = _opened(who)
    said = {"hold": HOLD, "open": bool(opened), "said": _holds.delivered_line(HOLD) if opened else EXTRAS_HELD,
            "map_said": _map.NOT_A_CERTIFICATION, "opens_when": OPENS_WHEN,
            "basis": (f"the holds register's row {HOLD}, decided for the account signed in by the server; method tips "
                      f"are under hold H09")}
    if opened:
        said.update(loop=_playback.loop_decision(), plan_most_bytes=_plans.MOST_BYTES,
                    plan_said=_plans.IMPORTED_BASIS)
    return said


@router.get("/map/{uid}", dependencies=_ASKS)
async def memorisation_review_map(uid: str, user: dict | None = Depends(get_current_user)):
    """Counts of the caller's own recorded reviews by surah and page: a count, never a certification."""
    from agentic_core.holds import install_person as _person2702   # W2702 - sign-in off: the install's owner
    who = _person2702(user)
    _held(who)
    q = _q()
    key = q._learner_key(uid, who)                   # the caller's own record; another learner's is not found
    record = q._load_hifz(key)

    def page_of(s, a):
        return q._known_juz_page(s, a).get("page")
    said = _map.review_map(record, page_of, q._HIFZ_SESSIONS_KEPT)
    return {"uid": key, **said, "page_basis": q._page_juz()["said"], "page_row": q._LAYOUT_ROW,
            "surah_basis": f"surahs numbered as the practice edition numbers them ({q.PRACTICE_EDITION})",
            **q._identity(key, who)}


@router.get("/plan/{uid}/export", dependencies=_ASKS)
async def memorisation_plan_export(uid: str, user: dict | None = Depends(get_current_user)):
    """The caller's own portion plan as a file to keep."""
    from agentic_core.holds import install_person as _person2702   # W2702 - sign-in off: the install's owner
    who = _person2702(user)
    _held(who)
    q = _q()
    key = q._learner_key(uid, who)
    return {"uid": key, "file": _plans.export_file(q._load_hifz(key)), "file_name": "quran-portion-plan.json",
            **q._identity(key, who)}


@router.post("/plan/{uid}/import", dependencies=_ASKS)
async def memorisation_plan_import(uid: str, request: Request, user: dict | None = Depends(get_current_user)):
    """A plan file the caller chose, checked whole; kept as imported by them, a teacher's field dropped and said."""
    from agentic_core.auth import core as _core
    from agentic_core.config import atomic_write_json, store_lock
    from agentic_core.holds import install_person as _person2702   # W2702 - sign-in off: the install's owner
    who = _person2702(user)
    _held(who)
    q = _q()
    key = q._learner_key(uid, who)
    body = b""
    async for chunk in request.stream():
        body += chunk
        if len(body) > _plans.MOST_BYTES:
            raise HTTPException(status_code=413, detail=(f"Nothing was kept: a plan file is at most "
                                                         f"{_plans.MOST_BYTES} bytes."))
    try:
        doc = _plans.read_bounded(body)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=f"Nothing was kept: {e}.")
    portions, dropped, problems = _plans.read_file(doc, q._AYAH_COUNTS)
    if problems:
        raise HTTPException(status_code=422, detail="Nothing was kept: " + "; ".join(problems[:12]))
    q._kept_only_after_opt_in(key, who, "the plan you import")                       # W1729
    rec = _core.review_mark(_plans.kept_record(key, (who or {}).get("username"), portions, dropped))
    path = _plans.path_for(key)
    with store_lock(path):
        atomic_write_json(path, rec)
    return {"uid": key, "imported": True, "plan": rec, "dropped": dropped, "said": _plans.IMPORTED_SAID,
            "basis": _plans.IMPORTED_BASIS, **q._identity(key, who)}


@router.get("/plan/{uid}/imported", dependencies=_ASKS)
async def memorisation_plan_imported(uid: str, user: dict | None = Depends(get_current_user)):
    """The caller's own last imported plan, as kept."""
    from agentic_core.holds import install_person as _person2702   # W2702 - sign-in off: the install's owner
    who = _person2702(user)
    _held(who)
    q = _q()
    key = q._learner_key(uid, who)
    rec = _plans.load(key)
    if isinstance(rec, dict) and rec.get("unreadable"):          # review 2: a copy not read whole is said, not shown
        return {"uid": key, "plan": None, "said": _plans.UNREAD, "unreadable": True, **q._identity(key, who)}
    return {"uid": key, "plan": rec, "said": _plans.IMPORTED_SAID if rec else "No plan has been imported.",
            **q._identity(key, who)}


@router.get("/tips", dependencies=_ASKS)
async def memorisation_tips(user: dict | None = Depends(get_current_user)):
    """Method tips: only a scholar-approved exact text from a read method source; drafts banded for a review account."""
    from agentic_core import holds as _holds
    from agentic_core.auth import core as _core
    from agentic_core.holds import install_person as _person2702   # W2702 - sign-in off: the install's owner
    who = _person2702(user)
    child = who is not None and (isinstance(who.get("child"), dict) or _core.is_child_account(who))
    if child:
        raise HTTPException(status_code=403, detail="Method tips are for adult learners only.")
    review = who is not None and _holds.is_open("H09", who)
    return {**_tips.tips_answer(review_view=bool(review)), "hold": "H09", "review_view": bool(review)}


# ── G49 (X4, P6.4 clause 5): an adult's own streak, opt-in, never for a child, never compared ────────────────────────
def _streak_who(user) -> dict:
    """The signed-in adult the streak's hold opens for: a child's account refused first (403), then the hold (423)."""
    from agentic_core import holds as _holds
    from agentic_core.auth import core as _core
    from agentic_core.holds import install_person as _person2702   # W2702 - sign-in off: the install's owner
    from agentic_core.religious_domain.memorisation_extras import streaks as _streaks
    who = _person2702(user)
    if who is not None and (isinstance(who.get("child"), dict) or who.get("review_mode") == "child"
                            or _core.is_child_account(who)):
        raise HTTPException(status_code=403, detail=_streaks.CHILD_NEVER)
    try:
        opened = who is not None and _holds.is_open("H62", who)       # streaks.HOLD
    except Exception:                       # noqa: BLE001 - a register not read whole opens nothing
        opened = False
    if not opened:
        raise HTTPException(status_code=423, detail=_streaks.STREAK_HELD)
    return who


@router.get("/streak/{uid}", dependencies=_ASKS)
async def memorisation_streak(uid: str, user: dict | None = Depends(get_current_user)):
    """The caller's own streak: off until they turn it on; shown to them only, compared with no one."""
    from agentic_core.religious_domain.memorisation_extras import streaks as _streaks
    who = _streak_who(user)
    q = _q()
    key = q._learner_key(uid, who)                   # the caller's own record; another learner's is not found
    return {"uid": key, **_streaks.answer(q._load_hifz(key)), "basis": ("your own memorisation record's review days "
            "only; no one else's streak is read or shown, and nothing ranks or compares anyone"),
            **q._identity(key, who)}


@router.post("/streak/{uid}", dependencies=_ASKS)
async def memorisation_streak_choose(uid: str, request: Request, user: dict | None = Depends(get_current_user)):
    """The caller turns their own streak on or off ({"on": true|false}); kept in their own record after the opt-in."""
    import json as _json
    from agentic_core.config import store_lock
    from agentic_core.religious_domain.memorisation_extras import streaks as _streaks
    who = _streak_who(user)
    q = _q()
    key = q._learner_key(uid, who)
    body = b""
    async for chunk in request.stream():
        body += chunk
        if len(body) > 256:
            raise HTTPException(status_code=413, detail="Nothing was kept: the choice is {\"on\": true} or false.")
    try:
        doc = _json.loads(body.decode("utf-8")) if body.strip() else None
    except (UnicodeDecodeError, ValueError, RecursionError):
        doc = None
    if not isinstance(doc, dict) or set(doc) != {"on"} or not isinstance(doc.get("on"), bool):
        raise HTTPException(status_code=422, detail="Nothing was kept: the choice is {\"on\": true} or {\"on\": false}.")
    q._kept_only_after_opt_in(key, who, "your choice to see your streak")             # W1729
    with store_lock(q._hifz_path(key)):
        rec = _streaks.choose(q._load_hifz(key), doc["on"])
        q._save_hifz(key, rec)
    return {"uid": key, **_streaks.answer(rec), "basis": "your own memorisation record: the choice is yours alone",
            **q._identity(key, who)}
