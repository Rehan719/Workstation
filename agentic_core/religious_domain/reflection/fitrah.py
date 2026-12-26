"""THE FITRAH REFLECTION AID (W1912; P6.6 clause 4; hold H13; X7 as a score stays out).

The Owner, 2026-11-28 about 20:45, question 36: built in full, in its self-report form and the vision's form,
calibrated: the learner's own words; its aspect list supplied and approved by a named scholar; held (H13) until then;
the empty list said as empty; never a score, a trait stored or a comparison.

THE ASPECT LIST is a list of FIXED RECORDS a named scholar supplies: each aspect's id, version, its exact words, the
scholar who supplied it (by name, as the scholar asks to be named) and where it is taken from. An aspect is offered
only when (1) it names the scholar who supplied it and (2) a scholar on the roster approved its exact words at its
version, under the versioned key fitrah-aspect:<id>:v<n> (scholar_review.published_body). No model writes, rewords or
adds an aspect. Records are
entered in docs/SCHOLAR_TEXTS.json (scholar_texts.py). ASPECTS is EMPTY in this tree (no scholar has supplied the list), and the aid says so: EMPTY_LIST.
THE CALIBRATION of an aid that never measures is its list: only the approved aspects are offered, so the aid is
calibrated when the named scholar's list is approved, and not before.

THE TWO FORMS, both over the adult's own words only:
- the SELF-REPORT FORM: the adult writes, in their own words, on an aspect they choose, when they choose (POST);
- the VISION'S FORM: looking back - the adult's own words on each aspect, side by side in the order written, exactly as
  written (GET's by_aspect). Nothing is compared, measured, summarised, inferred or said about the person.
NEVER A SCORE (X7): no answer here holds a number, a rank, a grade, a level, a trait or a comparison (test_g50 walks
every answer for a number); a body that carries any field but aspect_id and words is refused whole; nothing is inferred
(X6). The words are kept in the adult's own private file (writing.py: part "fitrah"), exportable, deletable and erased
with the account.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple

KIND = "fitrah-aspect"
#  each: {"id": "a1", "version": 1, "text": "<the scholar's words>", "scholar": "<as the scholar asks to be named>",
#         "where": "<the place in the scholar's list>"}
ASPECTS: Tuple[Dict[str, Any], ...] = ()
MOST_WORDS = 2_000
EMPTY_LIST = ("The aspect list is empty: the Fitrah aid's aspects are supplied and approved by a named scholar, and "
              "none has supplied them yet, so there is no aspect to reflect on. Nothing here is written in their "
              "place.")
WITHHELD = "No aspect is offered yet: {why}"
NEVER = ("the Fitrah aid never scores: it holds no number, rank, grade, level or trait, compares you with no one (and "
         "with no earlier you), and infers nothing; it keeps only your own words, private to you")
FORMS = {"self_report": "you write, in your own words, on an aspect you choose, when you choose",
         "vision": ("looking back: your own words on each aspect, side by side in the order you wrote them, exactly as "
                    "written; nothing is compared, measured or summarised")}
BAD_WORDS = (f"Nothing was kept: the Fitrah aid takes aspect_id (an offered aspect's id) and words (1 to {MOST_WORDS} "
             "characters of your own words); no other field is taken, and nothing is ever scored.")
NOT_AN_ASPECT = "Nothing was kept: aspect_id names no aspect offered now (only a named scholar's approved aspects are)."


def _entered() -> Tuple[Dict[str, Any], ...]:
    """G158 - the records entered by a person in docs/SCHOLAR_TEXTS.json with nothing wrong (none today)."""
    from agentic_core.religious_domain import scholar_texts as _st
    return ASPECTS or _st.entered(KIND)


def _body(rec: Dict[str, Any]) -> str:
    return str(rec.get("text") or "")


def offered(review: bool = False, records: Optional[Tuple[Dict[str, Any], ...]] = None):
    from agentic_core.religious_domain import reflection as _r
    return _r.approved(_entered() if records is None else records, KIND, _body, review, named_scholar=True)


def _aspect(rec: Dict[str, Any]) -> Dict[str, Any]:
    return {"aspect_id": str(rec.get("id")), "version": f"v{rec.get('version')}", "text": rec.get("text"),
            "scholar": rec.get("scholar"), "where": rec.get("where")}


def answer(doc: Optional[Dict[str, Any]], review: bool,
           records: Optional[Tuple[Dict[str, Any], ...]] = None) -> Dict[str, Any]:
    """The aid for this adult: the offered aspects (or the empty list said as empty), and their own words, in both
    forms. No number anywhere."""
    from agentic_core.religious_domain import reflection as _r
    rows = _entered() if records is None else records
    shown, drafts, why = offered(review, rows)
    mine = [e for e in (doc or {}).get("fitrah") or [] if isinstance(e, dict)]
    mine.sort(key=lambda e: str(e.get("written_at")))
    by_aspect: Dict[str, List[Dict[str, Any]]] = {}
    for e in mine:
        by_aspect.setdefault(str(e.get("aspect_id")), []).append(
            {"entry_id": e.get("entry_id"), "written_at": e.get("written_at"), "words": e.get("words")})
    out: Dict[str, Any] = {
        "aspects": [_aspect(a) for a in shown],
        "said": EMPTY_LIST if not rows else (WITHHELD.format(why=why) if not shown else
                                             "Each aspect below was supplied by the scholar named beside it and "
                                             "approved in these exact words."),
        "empty": not shown, "forms": dict(FORMS), "never": NEVER, "model": _r.NO_MODEL,
        "yours": [{"entry_id": e.get("entry_id"), "written_at": e.get("written_at"), "aspect_id": e.get("aspect_id"),
                   "words": e.get("words")} for e in reversed(mine)],
        "by_aspect": by_aspect}
    if review:
        out.update(drafts=[{**_aspect(d), "band": d["band"], "withheld_because": d["withheld_because"]}
                           for d in drafts], drafts_band=_r.DRAFT_BAND)
    return out


def read_words(doc: Any, records: Optional[Tuple[Dict[str, Any], ...]] = None) -> Dict[str, str]:
    """The self-report's body read closed: aspect_id (an offered aspect) and words. Any other field (a score, a level,
    a rating among them) refuses the body whole."""
    from fastapi import HTTPException
    if not isinstance(doc, dict) or set(doc) != {"aspect_id", "words"}:
        raise HTTPException(status_code=422, detail=BAD_WORDS)
    aid, words = doc["aspect_id"], doc["words"]
    if not isinstance(aid, str) or not isinstance(words, str) or not words.strip() or len(words) > MOST_WORDS:
        raise HTTPException(status_code=422, detail=BAD_WORDS)
    shown, _d, _w = offered(False, records)
    hit = [a for a in shown if str(a.get("id")) == aid]
    if not hit:
        raise HTTPException(status_code=409, detail=(EMPTY_LIST if not shown else NOT_AN_ASPECT))
    return {"aspect_id": aid, "aspect_version": f"v{hit[0].get('version')}", "words": words}
