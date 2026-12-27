"""MEMORISATION METHOD TIPS: FIXED TEXTS FROM THE SCHOLAR-REVIEWED METHOD SOURCE, HELD UNTIL THAT REVIEW (W1908; P6.4
clause 4; decision 6; hold H09).

A tip is a fixed text, entered here (TIPS) by a person from the hifz method source the Owner names: each carries its
id, its version, its exact text and the place in that source it is taken from. No model writes, rewords, shortens or
translates a tip, and nothing here composes one. A tip reaches a learner only when BOTH hold:
1. the method source's row of the register of sources (docs/SOURCES.json, METHOD_ROW) is current: a person has read it
   and entered its page and the date (today it is named_not_read, so every tip is withheld and says so);
2. a scholar on the roster approved that tip's exact text at its version, under the versioned key tip:<id>:v<n>,
   through the review gate (agentic_core/api/scholar_review.published_body: the text's hash bound to the decision, a
   changed text withheld). No tester, AI tester or review account decides (that gate's own refusals).
A review account (hold H09 open) also sees each tip not approved, in a reviewer view only, marked
"draft, not approved by a scholar". No tip is a card: the trouble-spot cards stay the only cards (W957).
A tip is entered in docs/SCHOLAR_TEXTS.json (scholar_texts.py, G158: its source, its place, its digest, the Owner's
sign-off), and the Owner's command there submits it through the versioned gate (W1905: a submit keeps every version's
decision). Until one is entered, signed and approved, nothing is shown.
TIPS is empty in this tree: no method source has been read, so no tip text exists to enter.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple

METHOD_ROW = "hifz-method-primary-text"
#  each: {"id": "t1", "version": 1, "text": "<the source's words>", "where": "<the place in the source>"}
TIPS: Tuple[Dict[str, Any], ...] = ()
DRAFT_BAND = "draft, not approved by a scholar"
SOURCE_NOT_READ = ("held: no reviewed method source yet. Method tips are fixed texts from the hifz method source the "
                   "Owner names, shown only once its register row is read and entered and a scholar on the roster "
                   "approves each tip's exact text; that row is not read, so every tip is withheld.")
NONE_ENTERED = ("No method tip has been entered: tips are taken word for word from the method source once a person has "
                "read it, and none is written here.")
GATE_BASIS = ("each tip is shown only in the exact text a scholar on the roster approved at its version (the review "
              "gate's key tip:<id>:v<n>, its text's hash bound to the decision); no model writes or rewords a tip")


def _entered() -> Tuple[Dict[str, Any], ...]:
    """G158 - the tips entered by a person in docs/SCHOLAR_TEXTS.json with nothing wrong (none today)."""
    from agentic_core.religious_domain import scholar_texts as _st
    return TIPS or _st.entered("tip")


def review_key(tip: Dict[str, Any]) -> str:
    return f"tip:{tip.get('id')}:v{tip.get('version')}"


def _source_row(rows: Optional[Dict[str, Any]] = None) -> Tuple[Optional[Dict[str, Any]], str]:
    from agentic_core.religious_domain import passages as _passages
    table = _passages.register_rows() if rows is None else rows
    row = (table or {}).get(METHOD_ROW) if isinstance(table, dict) else None
    if not isinstance(row, dict):
        return None, f"the register holds no row {METHOD_ROW}"
    if row.get("status") != "current":
        return None, f"the register row {METHOD_ROW} is {row.get('status')!r}: not read"
    from agentic_core.religious_domain.memorisation_extras.playback import row_fresh
    fresh, age_said = row_fresh(row)    # review 1: a row read outside the register's review period shows no tip
    if not fresh:
        return None, f"the register row {METHOD_ROW} is not recently checked: {age_said}"
    return row, f"the register row {METHOD_ROW} ({row.get('page')}, read on {row.get('read_on')})"


def tips_answer(review_view: bool, rows: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """What a learner may be shown, and (review_view) the drafts a review account sees banded."""
    from agentic_core.api import scholar_review as _sr
    row, row_said = _source_row(rows)
    shown: List[Dict[str, Any]] = []
    drafts: List[Dict[str, Any]] = []
    entered = _entered()
    for tip in entered:
        text = str(tip.get("text") or "")
        if row is None:
            state, why, body = "withheld", SOURCE_NOT_READ, None
        else:
            body, state, why = _sr.published_body(review_key(tip), text)
        if row is not None and state == _sr.APPROVED and body == text:
            shown.append({"tip_id": tip.get("id"), "version": tip.get("version"), "text": text,
                          "where": tip.get("where"), "source_row": METHOD_ROW, "approved": why})
        elif review_view:
            drafts.append({"tip_id": tip.get("id"), "version": tip.get("version"), "text": text,
                           "where": tip.get("where"), "band": DRAFT_BAND, "withheld_because": why})
    said = (SOURCE_NOT_READ if row is None else (NONE_ENTERED if not entered else
            f"{len(shown)} of {len(entered)} method tip(s) approved by a scholar on the roster at their current text"))
    out = {"tips": shown, "said": said, "source_row": METHOD_ROW, "source_said": row_said, "basis": GATE_BASIS,
           "entered": len(entered), "deck": "none: the trouble-spot cards stay the only cards"}
    if review_view:
        out.update(drafts=drafts, drafts_band=DRAFT_BAND)
    return out
