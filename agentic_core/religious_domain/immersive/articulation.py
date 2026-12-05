"""ARTICULATION VISUALISATIONS OF EACH LETTER (W1918; P6.9 clauses 2 and 3; hold H16, the texts under H09's form).

THE LETTERS are the 28 of docs/ARTICULATION_LETTERS.json, each by a fixed id (the id-census's letter_id, a CATALOGUE
published alike to every account the hold opens for) with its code point (the page builds the glyph from it: no Arabic
is typed here or in the file), its articulation point, the point's group (the throat, the tongue, the lips, the nasal
passage) and a DRAFT teaching text at a version.

THE GATE. A letter's teaching (the point's name, its group, the short text and the figure: the point's and the group's
coordinates in the diagram and in the 3D view) is learner-facing material: it reaches a learner only in the exact form
a scholar on the roster approved, through agentic_core/api/scholar_review.published_body under the key
articulation:<letter id>:v<version> (the form's hash bound to the decision). An edit to the text or the figure changes
the form, so the approval no longer covers it: it is withheld again and a new submission reopens review. A review
account (hold H09 open) sees each form not approved in a reviewer view only, marked "draft, not approved by a scholar".
The Owner queues the forms for review by command (no route submits, approves or releases anything):
    python -m agentic_core.religious_domain.immersive.articulation submit

THE FIGURE is an authored placeholder model drawn in code (components/immersive/Articulation.tsx), labelled
PLACEHOLDER_SAID while no current row ASSET_ROW of docs/SOURCES.json names a licensed or authored model; the
placeholder's own row is PLACEHOLDER_ROW (authored in this repository).

TEACH, NEVER ASSESS (clause 3): nothing here reads or returns a learner's recording, score or result; the answer says
nothing about the learner; there is no mark, comparison or correction. The page never draws this view during a
recording or a recitation score.
"""
from __future__ import annotations

import json
import pathlib
import sys
from typing import Any, Dict, List, Optional, Tuple

from fastapi import APIRouter, Depends, HTTPException

from agentic_core.auth.core import get_current_user
from agentic_core.religious_domain import roles as _roles

ROOT = pathlib.Path(__file__).resolve().parents[3]
LETTERS_FILE = ROOT / "docs" / "ARTICULATION_LETTERS.json"
HOLD = "H16"
HOLD_WHAT = ("immersive learning: the scene module's scenes, the articulation view of each letter and the learner's "
             "private memory palace")
HELD_SAID = ("Immersive learning (the articulation view of each letter and your memory palace) is built and held from "
             "the public until the Owner records its educational benefit; it is on for the Owner's review accounts only, "
             "and never for a child's account.")
OPENS_WHEN = ("the Owner records an educational benefit; each letter's text and figure also need a scholar on the "
              "roster to approve them")
TEACH_ONLY = ("This view teaches where a letter is said. It never listens, records or scores, and says nothing about "
              "how you say a letter.")
SURFACE = "articulation"
DRAFT_BAND = "draft, not approved by a scholar"
WITHHELD_SAID = ("This letter's teaching text and figure are not shown: a scholar on the roster has not approved them "
                 "in this form.")
PLACEHOLDER_ROW = "articulation-placeholder-figure"
ASSET_ROW = "articulation-3d-model"
PLACEHOLDER_SAID = "placeholder figure: a licensed or authored model is the Owner's to supply"
NO_LETTER = "No letter with this id."
CHILD_SAID = "Immersive learning is not part of child mode."
#  review 1 (W1918) - who wrote the draft texts, said to the scholar who reviews them and in a reviewer view: the round's
#  AI build session drafted them in English, so a scholar is never told a person wrote them (scholar_review's served_by)
DRAFTED_BY = "an AI build session (round W1918), drafted in English for a scholar to approve, change or reject"
_ASKS = [Depends(get_current_user)]
router = APIRouter(prefix="/articulation", tags=["qep"], route_class=_roles.RoledRoute)


def opened(user) -> bool:
    """The hold's decision for the account signed in: a review account's (or every account's once the Owner's dated
    release is in the row), never a child's, never with sign-in off for a review account."""
    from agentic_core import holds as _holds
    from agentic_core.auth import core as _core
    from agentic_core.holds import install_person as _person2702   # W2702 - sign-in off: the install's owner
    who = _person2702(user)
    if who is not None and (isinstance(who.get("child"), dict) or _core.is_child_account(who)):
        return False
    try:
        if _holds.released(HOLD):
            return True
    except Exception:                       # noqa: BLE001 - a register not read whole opens nothing
        return False
    return who is not None and _holds.is_open("H16", who)


def refuse_unless_open(user) -> None:
    """423 with the held sentence (a child's account: 403 with its own) unless the hold opens for this account."""
    from agentic_core.auth import core as _core
    from agentic_core.holds import install_person as _person2702   # W2702 - sign-in off: the install's owner
    who = _person2702(user)
    if who is not None and (isinstance(who.get("child"), dict) or _core.is_child_account(who)):
        raise HTTPException(status_code=403, detail=f"{CHILD_SAID} {HELD_SAID}")
    if not opened(who):
        #  review 1 - a hold answers 423 with its own sentence (as the children's gate and wellbeing's hold do)
        raise HTTPException(status_code=423, detail=HELD_SAID)


def catalogue(path: Optional[pathlib.Path] = None) -> Dict[str, Any]:
    """docs/ARTICULATION_LETTERS.json as read now (groups, points, letters)."""
    return json.loads(pathlib.Path(path or LETTERS_FILE).read_text(encoding="utf-8"))


def letter_ids() -> List[str]:
    return [str(x["id"]) for x in catalogue()["letters"]]


def review_key(letter: Dict[str, Any]) -> str:
    return f"{SURFACE}:{letter.get('id')}:v{letter.get('version')}"


def _form(letter: Dict[str, Any], doc: Dict[str, Any]) -> Dict[str, Any]:
    """What a scholar approves for one letter: which letter it is (its code point and the name it is shown by), the
    point's name, its group, the text and the figure, whole. Review 2 - the code point and the name are in the form, so
    the scholar sees the glyph the text is bound to and an edit to either withholds the text again (before, a letter's
    code point could change under an approved text and the learner see that text beside another glyph)."""
    points = {p["id"]: p for p in doc["points"]}
    groups = {g["id"]: g for g in doc["groups"]}
    pt = points[letter["point"]]
    also = [points[a] for a in letter.get("also") or []]
    shown_groups = [pt["group"]] + [p["group"] for p in also if p["group"] != pt["group"]]
    return {
        "letter_id": letter["id"], "code_point": letter["code_point"], "name": letter["name"],
        "version": letter["version"], "text": letter["text"],
        "point": {"id": pt["id"], "name": pt["name"], "group": pt["group"]},
        "also": [{"id": p["id"], "name": p["name"], "group": p["group"]} for p in also],
        "figure": {"id": pt["figure_id"],
                   "points": [{"id": p["id"], "name": p["name"], "flat": p["flat"], "at": p["at"]} for p in [pt, *also]],
                   "groups": [{"id": g, "name": groups[g]["name"], "flat": groups[g]["flat"], "at": groups[g]["at"]}
                              for g in shown_groups]},
    }


def review_body(letter: Dict[str, Any], doc: Dict[str, Any]) -> str:
    """The form as the exact text the gate binds a decision to (sorted keys, so the same form is the same bytes)."""
    return json.dumps(_form(letter, doc), sort_keys=True, ensure_ascii=False)


def placeholder(rows: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Whether the figure is still the authored placeholder: true while no current ASSET_ROW names a supplied model."""
    from agentic_core.religious_domain import passages as _passages
    table = _passages.register_rows() if rows is None else rows
    row = (table or {}).get(ASSET_ROW) if isinstance(table, dict) else None
    supplied = isinstance(row, dict) and row.get("status") == "current"
    return {"placeholder": not supplied, "said": None if supplied else PLACEHOLDER_SAID,
            "row": ASSET_ROW if supplied else PLACEHOLDER_ROW}


def _letter_answer(letter: Dict[str, Any], doc: Dict[str, Any], review_view: bool) -> Dict[str, Any]:
    from agentic_core.api import scholar_review as _sr
    body = review_body(letter, doc)
    shown, state, why = _sr.published_body(review_key(letter), body)
    out: Dict[str, Any] = {"letter_id": letter["id"], "code_point": letter["code_point"], "name": letter["name"],
                           "version": letter["version"]}
    if state == _sr.APPROVED and shown == body:
        #  review 2 - the glyph and the name drawn beside an approved text are the approved form's own
        taught = json.loads(shown)
        out.update(teaching=taught, approved=why, code_point=taught["code_point"], name=taught["name"])
    else:
        out.update(teaching=None, withheld=WITHHELD_SAID, withheld_because=why)
        if review_view:
            out["draft"] = {**_form(letter, doc), "band": DRAFT_BAND, "drafted_by": DRAFTED_BY,
                            **({"for_the_scholar": letter["for_the_scholar"]} if letter.get("for_the_scholar") else {})}
    return out


def letters_answer(review_view: bool, only: Optional[str] = None) -> Dict[str, Any]:
    doc = catalogue()
    letters = [x for x in doc["letters"] if only is None or x["id"] == only]
    out = {"letters": [_letter_answer(x, doc, review_view) for x in letters], "said": TEACH_ONLY,
           "figure": placeholder(), "review_view": bool(review_view),
           "basis": ("each letter's text and figure are shown only in the exact form a scholar on the roster approved "
                     "(the review gate's key articulation:<letter id>:v<version>); the glyph is built from its code "
                     "point; nothing here listens, records or scores")}
    if review_view:
        out["drafts_band"] = DRAFT_BAND
    return out


def _review_view(who) -> bool:
    from agentic_core import holds as _holds
    return who is not None and _holds.is_open("H09", who)


@router.get("", dependencies=_ASKS)
async def articulation_letters(user: dict | None = Depends(get_current_user)):
    """The 28 letters, each with its teaching only where a scholar approved it; drafts banded for a review account."""
    from agentic_core.holds import install_person as _person2702   # W2702 - sign-in off: the install's owner
    who = _person2702(user)
    refuse_unless_open(who)
    return {"hold": HOLD, **letters_answer(_review_view(who))}


@router.get("/{letter_id}", dependencies=_ASKS)
async def articulation_letter(letter_id: str, user: dict | None = Depends(get_current_user)):
    """One letter of the fixed list (an id it does not hold: 404)."""
    from agentic_core.holds import install_person as _person2702   # W2702 - sign-in off: the install's owner
    who = _person2702(user)
    refuse_unless_open(who)
    if letter_id not in letter_ids():
        raise HTTPException(status_code=404, detail=NO_LETTER)
    return {"hold": HOLD, **letters_answer(_review_view(who), only=letter_id)}


def submit_for_review() -> List[Tuple[str, str]]:
    """The Owner's command: queue each letter's form for a scholar's review (an unchanged form is not queued again;
    an edited one is, and its earlier decision is kept in the record's history). Approves nothing."""
    from agentic_core.api import scholar_review as _sr
    from agentic_core.religious_domain import composed_text as _ct
    doc = catalogue()
    out = []
    for letter in doc["letters"]:
        body = review_body(letter, doc)
        if _ct.VOICE_ARABIC_RE.search(body):      # refused at this door: a form carries no Arabic (the glyph is a code point)
            out.append((review_key(letter), "refused: the form carries Arabic"))
            continue
        ref = f"docs/ARTICULATION_LETTERS.json#{letter['id']}"
        if letter.get("for_the_scholar"):           # review 1 - the question the draft leaves open, put to the scholar
            ref += f"; for the scholar: {letter['for_the_scholar']}"
        rec = _sr.submit_if_new(review_key(letter), SURFACE, body, reference=ref, served_by=DRAFTED_BY)
        out.append((review_key(letter), str(rec.get("state"))))
    return out


def main(argv: Optional[List[str]] = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv != ["submit"]:
        print("usage: python -m agentic_core.religious_domain.immersive.articulation submit")
        return 2
    for key, state in submit_for_review():
        print(f"{key}: {state}")
    return 0


if __name__ == "__main__":                  # pragma: no cover - the Owner's command
    raise SystemExit(main())
