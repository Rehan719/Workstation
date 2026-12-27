"""THE ROUTES OF REFLECTION AND WORSHIP FOR ADULTS (merged round G50; W1912, W1913; P6.6 clauses 3-6), under
/api/v1/qep, mounted once in religious_domain/api.py. The rules are religious_domain/reflection/__init__.py's.

Held routes (each answers 423 with its hold's sentence to an account the hold does not open for, 403 to a child's):
  H51  GET /reflection/prompts, GET|POST /reflection/writing, DELETE /reflection/writing/{entry_id}
  H13  GET|POST /reflection/fitrah, DELETE /reflection/fitrah/{entry_id}
  H52  GET /worship/prayer-times, GET|POST /worship/deeds, DELETE /worship/deeds/{entry_id}
  H53  GET /worship/duas (G65: ?dua_topic=, the kept selection's duas)
  H54  GET /worship/guidance
The adult's own records, whatever any hold says (an adult's own data is always theirs to take away or delete; a child's
account 403): GET /reflection/mine/export, DELETE /reflection/mine.
No route here takes another account, asks a model, reads a location or sends anything outward.
"""
from __future__ import annotations

from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, HTTPException, Request

from agentic_core.auth.core import get_current_user
from agentic_core.religious_domain import reflection as _r
from agentic_core.religious_domain import roles as _roles
from agentic_core.religious_domain.reflection import fitrah as _fitrah
from agentic_core.religious_domain.reflection import prompts as _prompts
from agentic_core.religious_domain.reflection import writing as _w
from agentic_core.religious_domain.worship import deeds as _deeds
from agentic_core.religious_domain.worship import duas as _duas
from agentic_core.religious_domain.worship import guidance as _guidance
from agentic_core.religious_domain.worship import prayer_times as _pt

_ASKS = [Depends(get_current_user)]
router = APIRouter(tags=["qep"], route_class=_roles.RoledRoute)


def _u(user: Any) -> Optional[dict]:
    return user if isinstance(user, dict) else None


def _mine(who: Optional[dict]) -> Optional[Dict[str, Any]]:
    """The adult's own file for a read (None with sign-in off: nothing is kept, so there is nothing to show)."""
    try:
        own = _w.owner(who)
    except HTTPException:
        return None
    return _w.read_own(own["account_id"])


def _kept(who: Optional[dict]) -> Dict[str, Any]:
    """Whether this account's records can be kept here (after sign-in), and the sentence when they cannot."""
    try:
        _w.owner(who)
        return {"kept_here": True, "sign_in": None}
    except HTTPException:
        return {"kept_here": False, "sign_in": _w.SIGN_IN}


# ── reflection prompts and private writing (H51) ────────────────────────────────────────────────────────────────────

@router.get("/reflection/prompts", dependencies=_ASKS)
async def reflection_prompts(theme: Optional[str] = None, user: dict | None = Depends(get_current_user)):
    """The scholar-approved reflection prompts (by theme when one is chosen); none is entered, and that is said."""
    who = _r.learner(_u(user), _r.PROMPTS_HOLD)
    return {**_prompts.answer(_r.review_view(who), theme), "hold": _r.PROMPTS_HOLD,
            "delivered": _r.delivered(_r.PROMPTS_HOLD)}


@router.get("/reflection/writing", dependencies=_ASKS)
async def reflection_writing(user: dict | None = Depends(get_current_user)):
    """The adult's own private writing, newest first, as they wrote it."""
    who = _r.learner(_u(user), _r.PROMPTS_HOLD)
    doc = _mine(who)
    return {**_w.writing_answer(doc or {"writing": []}), **_kept(who), "hold": _r.PROMPTS_HOLD,
            "delivered": _r.delivered(_r.PROMPTS_HOLD)}


@router.post("/reflection/writing", dependencies=_ASKS)
async def reflection_write(request: Request, user: dict | None = Depends(get_current_user)):
    """Keep a piece of the adult's private writing (after sign-in and their opt-in)."""
    who = _r.learner(_u(user), _r.PROMPTS_HOLD)
    own = _w.owner(who)
    got = _w.read_writing(await _r.body(request, _w.MOST_BYTES, _w.BAD_WRITING))
    _w.opted_in(own, who, "your private writing")
    e = _w.add(own["account_id"], who, "writing", _w.entry("writing", **got))
    return {"kept": e, "said": "Kept, private to you.", "private": _w.PRIVATE}


def _unwritten(own, who, entry_id: str) -> dict:
    """G193 (FU-3552) - one entry deleted: a line of the journal, so no restore brings it back."""
    from agentic_core.auth import one_delete
    return {"deleted": entry_id, "said": "Deleted.",
            "journal": one_delete.journal("reflection", entry_id, who, own["account_id"])}


@router.delete("/reflection/writing/{entry_id}", dependencies=_ASKS)
async def reflection_unwrite(entry_id: str, user: dict | None = Depends(get_current_user),
                             confirm: Optional[str] = None):
    """Delete one piece of the adult's own writing (G58, FU-2703: ENTRY_WORDS typed back, once it is theirs)."""
    who = _r.learner(_u(user), _r.PROMPTS_HOLD)
    own = _w.owner(who)
    _w.remove(own["account_id"], who, "writing", entry_id, confirm)
    return _unwritten(own, who, entry_id)


# ── the Fitrah reflection aid (H13) ─────────────────────────────────────────────────────────────────────────────────

@router.get("/reflection/fitrah", dependencies=_ASKS)
async def reflection_fitrah(user: dict | None = Depends(get_current_user)):
    """The aid: the named scholar's approved aspects (the empty list said as empty) and the adult's own words."""
    who = _r.learner(_u(user), _r.FITRAH_HOLD)
    return {**_fitrah.answer(_mine(who), _r.review_view(who)), **_kept(who), "hold": _r.FITRAH_HOLD,
            "delivered": _r.delivered(_r.FITRAH_HOLD)}


@router.post("/reflection/fitrah", dependencies=_ASKS)
async def reflection_fitrah_write(request: Request, user: dict | None = Depends(get_current_user)):
    """The self-report form: the adult's own words on an offered aspect. Never a score."""
    who = _r.learner(_u(user), _r.FITRAH_HOLD)
    own = _w.owner(who)
    got = _fitrah.read_words(await _r.body(request, _w.MOST_BYTES, _fitrah.BAD_WORDS))
    _w.opted_in(own, who, "your words on the Fitrah aid")
    e = _w.add(own["account_id"], who, "fitrah", _w.entry("fitrah", **got))
    return {"kept": {"entry_id": e["entry_id"], "written_at": e["written_at"], "aspect_id": e["aspect_id"],
                     "words": e["words"]}, "said": "Kept, private to you.", "never": _fitrah.NEVER}


@router.delete("/reflection/fitrah/{entry_id}", dependencies=_ASKS)
async def reflection_fitrah_unwrite(entry_id: str, user: dict | None = Depends(get_current_user),
                                    confirm: Optional[str] = None):
    who = _r.learner(_u(user), _r.FITRAH_HOLD)
    own = _w.owner(who)
    _w.remove(own["account_id"], who, "fitrah", entry_id, confirm)            # G58 (FU-2703)
    return _unwritten(own, who, entry_id)


# ── the adult's own records: export and delete everything (no hold: their own data) ────────────────────────────────

def _own_adult(user: Any) -> Dict[str, str]:
    who = _u(user)
    if _r.child(who):
        raise HTTPException(status_code=403, detail=_r.CHILD_NEVER)
    return _w.owner(who)


@router.get("/reflection/mine/export", dependencies=_ASKS)
async def reflection_export(user: dict | None = Depends(get_current_user)):
    """Every private record of the adult's, whole, as they wrote it (their export)."""
    own = _own_adult(user)
    return _w.export_of(_w.read_own(own["account_id"]))


@router.delete("/reflection/mine", dependencies=_ASKS)
async def reflection_delete_all(confirm: Optional[str] = None, user: dict | None = Depends(get_current_user)):
    """Delete every private record of the adult's (writing, the Fitrah aid's words, the deeds log). It cannot be undone,
    so it waits for REFLECTION_WORDS typed back (W1797, agentic_core/api/_irreversible.py; G50 review 2)."""
    from agentic_core.api._irreversible import REFLECTION_WORDS, typed_back
    own = _own_adult(user)
    typed_back(confirm, REFLECTION_WORDS, f"'{REFLECTION_WORDS}'")
    n = _w.remove_all(own["account_id"])
    #  G58 (FU-2859) - journalled, so a restore of a snapshot taken before it deletes them again before serving
    from agentic_core.auth import erase_person as _ep2859
    journal = _ep2859.journal_self_deleted("reflection_private", str((user or {}).get("username") or ""),
                                           own["account_id"])
    return {"deleted": bool(n), "said": _w.DELETED_ALL if n else _w.NOTHING_TO_DELETE, "journal": journal}


# ── prayer times on the device and the deeds log (H52) ──────────────────────────────────────────────────────────────

@router.get("/worship/prayer-times", dependencies=_ASKS)
async def worship_prayer_times(user: dict | None = Depends(get_current_user)):
    """The named methods and Asr rules; the times are calculated on the learner's device. No place is asked."""
    _r.learner(_u(user), _r.WORSHIP_HOLD)
    return {**_pt.about(), "hold": _r.WORSHIP_HOLD, "delivered": _r.delivered(_r.WORSHIP_HOLD)}


@router.get("/worship/deeds", dependencies=_ASKS)
async def worship_deeds(user: dict | None = Depends(get_current_user)):
    who = _r.learner(_u(user), _r.WORSHIP_HOLD)
    return {**_deeds.answer(_mine(who)), **_kept(who), "hold": _r.WORSHIP_HOLD,
            "delivered": _r.delivered(_r.WORSHIP_HOLD)}


@router.post("/worship/deeds", dependencies=_ASKS)
async def worship_deed_write(request: Request, user: dict | None = Depends(get_current_user)):
    who = _r.learner(_u(user), _r.WORSHIP_HOLD)
    own = _w.owner(who)
    got = _deeds.read_deed(await _r.body(request, _w.MOST_BYTES, _deeds.BAD_DEED))
    _w.opted_in(own, who, "your deeds log")
    e = _w.add(own["account_id"], who, "deeds", _w.entry("deeds", **got))
    return {"kept": e, "said": "Kept, private to you.", "never": _deeds.NEVER}


@router.delete("/worship/deeds/{entry_id}", dependencies=_ASKS)
async def worship_deed_unwrite(entry_id: str, user: dict | None = Depends(get_current_user),
                               confirm: Optional[str] = None):
    who = _r.learner(_u(user), _r.WORSHIP_HOLD)
    own = _w.owner(who)
    _w.remove(own["account_id"], who, "deeds", entry_id, confirm)             # G58 (FU-2703)
    return _unwritten(own, who, entry_id)


# ── duas and ayat by topic (H53), guidance by topic (H54) ───────────────────────────────────────────────────────────

@router.get("/worship/duas", dependencies=_ASKS)
async def worship_duas(topic_id: Optional[str] = None, dua_topic: Optional[str] = None,
                       user: dict | None = Depends(get_current_user)):
    """The topics a named scholar supplied and a roster scholar approved; a chosen topic's ayat by reference only. G65:
    a chosen topic of duas, each from the kept selection's stored text only, word for word with its reference, credit
    and link, as a roster scholar approved it (nothing is fetched here)."""
    who = _r.learner(_u(user), _r.DUAS_HOLD)
    return {**_duas.answer(_r.review_view(who), topic_id, dua_topic=dua_topic), "hold": _r.DUAS_HOLD,
            "delivered": _r.delivered(_r.DUAS_HOLD)}


@router.get("/worship/guidance", dependencies=_ASKS)
async def worship_guidance(topic: Optional[str] = None, user: dict | None = Depends(get_current_user)):
    """Rights and relationships guidance: the approved texts of the topic the learner chooses."""
    who = _r.learner(_u(user), _r.GUIDANCE_HOLD)
    return {**_guidance.answer(_r.review_view(who), topic), "hold": _r.GUIDANCE_HOLD,
            "delivered": _r.delivered(_r.GUIDANCE_HOLD)}
