"""SCHOLAR-APPROVED REFLECTION PROMPTS (W1912; P6.6 clause 3; holds H51 and H09).

A prompt is a FIXED RECORD a person enters word for word from a named source: its id, its version, its theme (one of
THEMES: worship, character, deeds, rights and relationships), its exact text and the place in the source it is taken
from. No model writes, rewords, shortens or translates a prompt, and nothing here composes one. A prompt reaches a
learner only in the exact text a scholar on the roster approved at its version, under the versioned key
reflection-prompt:<id>:v<n> (agentic_core/api/scholar_review.published_body: the text's hash bound to the decision; a
changed text is withheld). No tester, AI tester or review account decides.
Records are entered in docs/SCHOLAR_TEXTS.json (scholar_texts.py: each with its source row and digest).
PROMPTS is EMPTY in this tree: no source has been named and read, so no prompt text exists to enter, and the list says
so; while no scholar is on the roster every prompt would be withheld and says so (H09). A review account (H09 open)
sees each prompt not approved in a reviewer view, marked "draft, not approved by a scholar".
An adult may answer an approved prompt in their private writing (writing.py), naming it by its id: the prompt is not
copied into the writing and nothing judges the answer.
"""
from __future__ import annotations

from typing import Any, Dict, FrozenSet, Optional, Tuple

THEMES = ("worship", "character", "deeds", "rights", "relationships")
KIND = "reflection-prompt"
#  each: {"id": "p1", "version": 1, "theme": "worship", "text": "<the source's words>", "where": "<the place in it>"}
PROMPTS: Tuple[Dict[str, Any], ...] = ()
NONE_ENTERED = ("No reflection prompt has been entered: prompts are taken word for word from a named source once a "
                "person has read it, and each is shown only as a scholar on the roster approved it; none is written "
                "here, so the list is empty.")
NOT_A_PROMPT = "Nothing was kept: prompt_id names no prompt a scholar on the roster has approved."
BAD_THEME = f"theme is one of: {', '.join(THEMES)}."
BASIS = ("each prompt is shown only in the exact text a scholar on the roster approved at its version (the review "
         "gate's key reflection-prompt:<id>:v<n>, its text's hash bound to the decision); no model writes or rewords "
         "a prompt")


def _entered() -> Tuple[Dict[str, Any], ...]:
    """G158 - the records entered by a person in docs/SCHOLAR_TEXTS.json with nothing wrong (none today)."""
    from agentic_core.religious_domain import scholar_texts as _st
    return PROMPTS or _st.entered(KIND)


def _body(rec: Dict[str, Any]) -> str:
    return str(rec.get("text") or "")


def answer(review: bool, theme: Optional[str] = None, records: Optional[Tuple[Dict[str, Any], ...]] = None) -> Dict[str, Any]:
    """What a learner may be shown (approved prompts, by theme when one is chosen), and (review) the drafts."""
    from agentic_core.religious_domain import reflection as _r
    rows = _entered() if records is None else records
    if theme is not None and theme not in THEMES:
        from fastapi import HTTPException
        raise HTTPException(status_code=422, detail=BAD_THEME)
    rows = tuple(p for p in rows if theme is None or p.get("theme") == theme)
    shown, drafts, why = _r.approved(rows, KIND, _body, review)
    if not rows:
        said = NONE_ENTERED
    elif not shown:
        said = why
    else:
        said = "Each prompt below is shown in the exact words a scholar on the roster approved."
    out = {"prompts": [{"prompt_id": p["id"], "version": p.get("version"), "theme": p.get("theme"),
                        "text": p.get("text"), "where": p.get("where"), "approved": p.get("approved")} for p in shown],
           "themes": list(THEMES), "theme": theme, "said": said, "basis": BASIS, "model": _r.NO_MODEL,
           "roster": _r.roster_said()}
    if review:
        out.update(drafts=[{"prompt_id": d["id"], "version": d.get("version"), "theme": d.get("theme"),
                            "text": d.get("text"), "band": d["band"], "withheld_because": d["withheld_because"]}
                           for d in drafts], drafts_band=_r.DRAFT_BAND)
    return out


def approved_ids(records: Optional[Tuple[Dict[str, Any], ...]] = None) -> FrozenSet[str]:
    """The ids of the prompts a learner may answer: those shown approved now."""
    from agentic_core.religious_domain import reflection as _r
    shown, _d, _w = _r.approved(_entered() if records is None else records, KIND, _body, False)
    return frozenset(str(p["id"]) for p in shown)
