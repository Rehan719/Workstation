"""HISTORICAL SETTINGS AND THE VIRTUAL MOSQUE (W1919; P6.9 clause 2; merged round G53; hold H16, the texts under H09's
form). Mounted by religious_domain/api.py under /api/v1/qep/immersive, beside articulation.py and palace.py.

THE SETTINGS are those of docs/IMMERSIVE_SETTINGS.json, each by a fixed id (the id-census's setting_id, a CATALOGUE
published alike to every account the hold opens for): a virtual mosque (a placeholder layout of a mosque's parts) and
historical settings (none listed yet: each waits for its sourced narrative). The page draws each through the shared
scene module (components/immersive/Scene.tsx): a 3D view where the browser has WebGL and the learner asks for it, and
ALWAYS a flat view and a text equivalent the keyboard walks, the narrative read in order with each paragraph's source.

THE NARRATIVE IS SOURCED AND SCHOLAR-REVIEWED, AND FAILS CLOSED. No narrative is written by this round: an AI build
session composes no religious or historical text. A paragraph is a person's words entered from a source whose row in
docs/SOURCES.json is current (with where in it); problems() lists what keeps a setting from a learner: no narrative,
a paragraph with no current source row, Arabic script anywhere in the form (a verse is never typed: none is quoted
here), or a field out of its shape. A setting reaches a learner only with no problem and only in the exact form a
scholar on the roster approved, through agentic_core/api/scholar_review.published_body under the key
setting:<id>:v<version>; an edit to any part withholds it again. A review account (hold H09 open) sees each form not
approved marked "draft, not approved by a scholar", with its problems. The Owner queues a form with no problem for
review by command (no route submits, approves or releases anything; a form with a problem is refused at this door):
    python -m agentic_core.religious_domain.immersive.settings submit

THE LAYOUT is an authored placeholder drawn in code, labelled PLACEHOLDER_SAID (its row PLACEHOLDER_ROW).

TEACH, NEVER ASSESS: nothing here reads or returns a learner's recording, score or result; nothing listens. Held (H16)
until the Owner records an educational benefit; never for a child's account.
"""
from __future__ import annotations

import json
import pathlib
import sys
import unicodedata
from typing import Any, Dict, List, Optional, Tuple

from fastapi import APIRouter, Depends, HTTPException

from agentic_core.auth.core import get_current_user
from agentic_core.religious_domain import roles as _roles
from agentic_core.religious_domain.immersive import articulation as _art

ROOT = pathlib.Path(__file__).resolve().parents[3]
SETTINGS_FILE = ROOT / "docs" / "IMMERSIVE_SETTINGS.json"
HOLD = _art.HOLD
SURFACE = "setting"
KINDS = ("virtual_mosque", "historical")
DRAFT_BAND = _art.DRAFT_BAND
WITHHELD_SAID = ("This setting is not shown: its narrative is not sourced and approved by a scholar on the roster in "
                 "this form.")
NO_NARRATIVE = ("no narrative: a person enters each paragraph from a source whose register row is current; none is "
                "written by the platform or an AI")
NO_SOURCE = "a paragraph names no current row of the register of sources"
ARABIC = "Arabic script in the form: a verse is never typed here"
SHAPE = "a field is out of its shape"
PLACEHOLDER_ROW = "immersive-settings-placeholder-layout"
PLACEHOLDER_SAID = "placeholder layout: drawn in code, not a picture of any real place"
NO_SETTING = "No setting with this id."
TEACH_ONLY = ("These scenes teach. They never listen, record or score, and say nothing about how you learn. Each "
              "setting's narrative is shown only as a scholar approved it, each paragraph with its source.")
DRAFTED_BY = ("an AI build session (merged round G53), which drafted the placeholder layout's English labels only and "
              "no narrative")
_ASKS = [Depends(get_current_user)]
router = APIRouter(prefix="/settings", tags=["qep"], route_class=_roles.RoledRoute)


def catalogue(path: Optional[pathlib.Path] = None) -> Dict[str, Any]:
    """docs/IMMERSIVE_SETTINGS.json as read now."""
    return json.loads(pathlib.Path(path or SETTINGS_FILE).read_text(encoding="utf-8"))


def setting_ids() -> List[str]:
    return [str(s["id"]) for s in catalogue()["settings"]]


def review_key(s: Dict[str, Any]) -> str:
    return f"{SURFACE}:{s.get('id')}:v{s.get('version')}"


def _form(s: Dict[str, Any]) -> Dict[str, Any]:
    """What a scholar approves for one setting, whole: which setting, its title, summary, layout and narrative."""
    return {"setting_id": s.get("id"), "kind": s.get("kind"), "version": s.get("version"), "title": s.get("title"),
            "summary": s.get("summary"), "layout": s.get("layout"), "stops": s.get("stops"),
            "narrative": s.get("narrative")}


def review_body(s: Dict[str, Any]) -> str:
    return json.dumps(_form(s), sort_keys=True, ensure_ascii=False)


def problems(s: Dict[str, Any], rows: Optional[Dict[str, Any]] = None) -> List[str]:
    """What keeps a setting from a learner (empty: nothing does but the scholar's approval)."""
    from agentic_core.religious_domain import passages as _passages
    from agentic_core.religious_domain import composed_text as _ct
    out: List[str] = []
    table = _passages.register_rows() if rows is None else rows
    if s.get("kind") not in KINDS or not isinstance(s.get("version"), int) or not isinstance(s.get("layout"), list) \
            or not isinstance(s.get("narrative"), list):
        out.append(SHAPE)
    para = s.get("narrative") if isinstance(s.get("narrative"), list) else []
    if not para:
        out.append(NO_NARRATIVE)
    for p in para:
        if not isinstance(p, dict) or not isinstance(p.get("text"), str) or not p["text"].strip() \
                or not isinstance(p.get("source"), str) or not isinstance(p.get("at"), str) or not p["at"].strip():
            out.append(SHAPE)
            continue
        row = (table or {}).get(p["source"]) if isinstance(table, dict) else None
        if not (isinstance(row, dict) and row.get("status") == "current" and row.get("permits")):
            out.append(NO_SOURCE)
    if _ct.VOICE_ARABIC_RE.search(unicodedata.normalize("NFKC", review_body(s))):
        out.append(ARABIC)
    return sorted(set(out))


def _setting_answer(s: Dict[str, Any], review_view: bool) -> Dict[str, Any]:
    from agentic_core.api import scholar_review as _sr
    body = review_body(s)
    why_not = problems(s)
    out: Dict[str, Any] = {"setting_id": s["id"], "kind": s.get("kind"), "version": s.get("version")}
    shown, state, why = _sr.published_body(review_key(s), body)
    if not why_not and state == _sr.APPROVED and shown == body:
        out.update(setting=json.loads(shown), approved=why)
    else:
        out.update(setting=None, withheld=WITHHELD_SAID, withheld_because=(why_not or [why]))
        if review_view:
            out["draft"] = {**_form(s), "band": DRAFT_BAND, "drafted_by": DRAFTED_BY, "problems": why_not}
    return out


def settings_answer(review_view: bool, only: Optional[str] = None) -> Dict[str, Any]:
    doc = catalogue()
    items = [x for x in doc["settings"] if only is None or x["id"] == only]
    out = {"settings": [_setting_answer(x, review_view) for x in items], "said": TEACH_ONLY,
           "layout": {"placeholder": True, "said": PLACEHOLDER_SAID, "row": PLACEHOLDER_ROW},
           "review_view": bool(review_view),
           "basis": ("each setting is shown only with its narrative sourced paragraph by paragraph from a current row "
                     "of the register of sources and in the exact form a scholar on the roster approved (the review "
                     "gate's key setting:<id>:v<version>); nothing here listens, records or scores")}
    if review_view:
        out["drafts_band"] = DRAFT_BAND
    return out


def _review_view(who) -> bool:
    from agentic_core import holds as _holds
    return who is not None and _holds.is_open("H09", who)


@router.get("", dependencies=_ASKS)
async def immersive_settings(user: dict | None = Depends(get_current_user)):
    """The historical settings and the virtual mosque, each only as a scholar approved it; drafts banded."""
    from agentic_core.holds import install_person as _person2702   # W2702 - sign-in off: the install's owner
    who = _person2702(user)
    _art.refuse_unless_open(who)
    return {"hold": HOLD, **settings_answer(_review_view(who))}


@router.get("/{setting_id}", dependencies=_ASKS)
async def immersive_setting(setting_id: str, user: dict | None = Depends(get_current_user)):
    """One setting of the fixed list (an id it does not hold: 404)."""
    from agentic_core.holds import install_person as _person2702   # W2702 - sign-in off: the install's owner
    who = _person2702(user)
    _art.refuse_unless_open(who)
    if setting_id not in setting_ids():
        raise HTTPException(status_code=404, detail=NO_SETTING)
    return {"hold": HOLD, **settings_answer(_review_view(who), only=setting_id)}


def submit_for_review() -> List[Tuple[str, str]]:
    """The Owner's command: queue each setting's form with no problem for a scholar's review. Approves nothing."""
    from agentic_core.api import scholar_review as _sr
    out = []
    for s in catalogue()["settings"]:
        why_not = problems(s)
        if why_not:
            out.append((review_key(s), "refused: " + "; ".join(why_not)))
            continue
        rec = _sr.submit_if_new(review_key(s), SURFACE, review_body(s),
                                reference=f"docs/IMMERSIVE_SETTINGS.json#{s['id']}", served_by=DRAFTED_BY)
        out.append((review_key(s), str(rec.get("state"))))
    return out


def main(argv: Optional[List[str]] = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv != ["submit"]:
        print("usage: python -m agentic_core.religious_domain.immersive.settings submit")
        return 2
    for key, state in submit_for_review():
        print(f"{key}: {state}")
    return 0


if __name__ == "__main__":                  # pragma: no cover - the Owner's command
    raise SystemExit(main())
