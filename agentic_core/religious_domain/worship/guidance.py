"""RIGHTS AND RELATIONSHIPS GUIDANCE AS SCHOLAR-APPROVED TEXTS BY CHOSEN TOPIC (W1913; P6.6 clause 6; holds H54 and
H09).

A guidance text is a FIXED RECORD a person enters word for word from a named source: its id, version, topic (the
rights and relationships it speaks of, in the source's words), its exact text and where it is taken from. It reaches a
learner only in the exact text a scholar on the roster approved at its version (the review gate's key
guidance-text:<id>:v<n>, the text's hash bound to the decision; a changed text is withheld). The learner chooses a
topic from the topics of the approved texts; nothing is chosen, written, summarised or ruled for them, and a question
asking for a ruling is not answered here (there is no question box: Ask a Scholar is the route). Records are entered in
docs/SCHOLAR_TEXTS.json (scholar_texts.py). GUIDANCE is EMPTY in this tree (no source has been named and read), and says so; while the roster is empty every text is withheld and says
so (H09); a review account (H09 open) sees the drafts in a reviewer view.
"""
from __future__ import annotations

from typing import Any, Dict, Optional, Tuple

KIND = "guidance-text"
#  each: {"id": "g1", "version": 1, "topic": "<the source's words>", "text": "<the source's words>", "where": "..."}
GUIDANCE: Tuple[Dict[str, Any], ...] = ()
NONE_ENTERED = ("No guidance text has been entered: rights and relationships guidance is taken word for word from a "
                "named source once a person has read it, and each text is shown only as a scholar on the roster "
                "approved it; none is written here, so the list is empty.")
WITHHELD = "No guidance text is shown yet: {why}"
NOT_A_TOPIC = "topic names no topic of an approved guidance text."
BASIS = ("each text is shown only in the exact words a scholar on the roster approved at its version (the review gate's "
         "key guidance-text:<id>:v<n>); no model writes, rewords or summarises guidance, and none gives a ruling")


def _entered() -> Tuple[Dict[str, Any], ...]:
    """G158 - the records entered by a person in docs/SCHOLAR_TEXTS.json with nothing wrong (none today)."""
    from agentic_core.religious_domain import scholar_texts as _st
    return GUIDANCE or _st.entered(KIND)


def _body(rec: Dict[str, Any]) -> str:
    return str(rec.get("text") or "")


def answer(review: bool, topic: Optional[str] = None,
           records: Optional[Tuple[Dict[str, Any], ...]] = None) -> Dict[str, Any]:
    from fastapi import HTTPException
    from agentic_core.religious_domain import reflection as _r
    rows = _entered() if records is None else records
    shown, drafts, why = _r.approved(rows, KIND, _body, review)
    topics = sorted({str(g.get("topic")) for g in shown})
    if topic is not None and topic not in topics:
        raise HTTPException(status_code=404, detail=NOT_A_TOPIC)
    texts = [{"guidance_id": str(g["id"]), "version": g.get("version"), "topic": g.get("topic"), "text": g.get("text"),
              "where": g.get("where"), "approved": g.get("approved")}
             for g in shown if topic is None or str(g.get("topic")) == topic]
    out = {"topics": topics, "topic": topic, "texts": texts if topic is not None else [],
           "said": NONE_ENTERED if not rows else (WITHHELD.format(why=why) if not shown else
                                                  "Choose a topic: each text is shown in the exact words a scholar on "
                                                  "the roster approved."),
           "basis": BASIS, "model": _r.NO_MODEL, "roster": _r.roster_said()}
    if review:
        out.update(drafts=[{"guidance_id": str(d["id"]), "topic": d.get("topic"), "text": d.get("text"),
                            "band": d["band"], "withheld_because": d["withheld_because"]} for d in drafts],
                   drafts_band=_r.DRAFT_BAND)
    return out
