"""DUAS AND AYAT BY A TOPIC THE LEARNER CHOOSES, FROM A LICENSED SOURCE ONLY (W1913; P6.6 clause 5; holds H53 and H09).

AYAT: a topic's list of ayat is a FIXED RECORD (TOPICS): its id, version, the topic's words, the passages it names BY
REFERENCE ONLY ({{quran:SURAH:AYAH:FIRST-LAST}}, W1956's form), the scholar who supplied it and where it is taken
from. A topic is offered only when it names its scholar and a scholar on the roster approved it at its version (the
review gate's key ayat-topic:<id>:v<n>, over the topic's words and its references). The Arabic of each passage is never
here: the page draws each reference through W1956's renderer (GET /api/v1/quran/quotes, components/qep/QuotedText.tsx),
which inserts the licensed dataset's own bytes, and while no dataset is pinned (FU-2164, the Owner's) answers that the
Arabic is withheld: the feature fails closed. TOPICS is EMPTY in this tree (no scholar has supplied a list).
DUAS come only from a licensed source of duas named in the register of sources (docs/SOURCES.json, SOURCE_ROW), read
and current, whose file is pinned by its sha256. NO SUCH ROW EXISTS: no source of duas has been licensed, so no dua is
shown, and the answer says so (NO_SOURCE). No dua is written, bundled, translated or completed here, and no model is
asked; Arabic is never composed (W1826: no voice reads it).
"""
from __future__ import annotations

import json
import pathlib
from typing import Any, Dict, List, Optional, Tuple

KIND = "ayat-topic"
SOURCE_ROW = "duas-licensed-source"
#  each: {"id": "t1", "version": 1, "topic": "<the scholar's words>", "references": ["2:255:1-10"],
#         "scholar": "<as the scholar asks to be named>", "where": "<the place in the scholar's list>"}
TOPICS: Tuple[Dict[str, Any], ...] = ()
NO_TOPICS = ("No topic of ayat is offered: a topic's ayat are a list a named scholar supplies and a scholar on the "
             "roster approves, and none has been supplied, so the list is empty. Nothing is chosen for you here.")
WITHHELD = "No topic of ayat is offered yet: {why}"
NO_SOURCE = ("No dua is shown: duas come only from a licensed source of duas, read and recorded in the register of "
             "sources with its file pinned, and none is licensed yet. None is written here in its place.")
NOT_READ = ("No dua is shown: the register's licensed source of duas is not read and current, so its text is not "
            "shown.")
NO_READER = ("No dua is shown: a licensed source of duas is recorded, and the reading of its pinned file waits on its "
             "format being recorded with it; nothing is shown until then.")
QUOTED = ("each passage is named by reference and drawn by the renderer from the licensed dataset's own bytes; while "
          "no dataset is pinned its Arabic is withheld and says so")
NOT_A_TOPIC = "topic_id names no topic offered now."


def _body(rec: Dict[str, Any]) -> str:
    return json.dumps({"topic": rec.get("topic"), "references": list(rec.get("references") or [])},
                      ensure_ascii=False, sort_keys=True)


def _well_formed(rec: Dict[str, Any]) -> bool:
    from agentic_core.ai import quran_arabic_gate as _qag
    refs = rec.get("references")
    return isinstance(refs, (list, tuple)) and bool(refs) and all(
        isinstance(r, str) and _qag.REFERENCE.fullmatch("{{quran:" + r + "}}") for r in refs)


def source_state(root: Optional[pathlib.Path] = None) -> str:
    """NO_SOURCE (no row), NOT_READ (a row not current) or NO_READER (a current row: the file's format is not recorded)."""
    root = pathlib.Path(root or pathlib.Path(__file__).resolve().parents[3])
    try:
        rows = json.loads((root / "docs" / "SOURCES.json").read_text(encoding="utf-8"))["rows"]
    except Exception:                       # noqa: BLE001 - a register not read whole: no source
        return NO_SOURCE
    hit = [r for r in rows if isinstance(r, dict) and r.get("id") == SOURCE_ROW]
    if not hit:
        return NO_SOURCE
    return NO_READER if hit[0].get("status") == "current" else NOT_READ


def answer(review: bool, topic_id: Optional[str] = None,
           records: Optional[Tuple[Dict[str, Any], ...]] = None) -> Dict[str, Any]:
    from fastapi import HTTPException
    from agentic_core.ai import quran_arabic_gate as _qag
    from agentic_core.religious_domain import reflection as _r
    rows = tuple(t for t in (TOPICS if records is None else records) if _well_formed(t))
    shown, drafts, why = _r.approved(rows, KIND, _body, review, named_scholar=True)
    topics = [{"topic_id": str(t["id"]), "version": t.get("version"), "topic": t.get("topic"),
               "scholar": t.get("scholar"), "where": t.get("where")} for t in shown]
    chosen: List[Dict[str, Any]] = []
    if topic_id is not None:
        hit = [t for t in shown if str(t["id"]) == topic_id]
        if not hit:
            raise HTTPException(status_code=404, detail=NOT_A_TOPIC)
        chosen = [{"reference": "{{quran:" + r + "}}", "ref": r} for r in hit[0]["references"]]
    out = {"topics": topics, "topic_id": topic_id, "ayat": chosen, "quoted": QUOTED,
           "dataset_pinned": _qag.dataset() is not None,
           "said": NO_TOPICS if not rows else (WITHHELD.format(why=why) if not shown else
                                               "Each topic below was supplied by the scholar named beside it and "
                                               "approved as it stands."),
           "duas": [], "duas_said": source_state(), "model": _r.NO_MODEL}
    if review:
        out.update(drafts=[{"topic_id": str(d["id"]), "topic": d.get("topic"), "references": d.get("references"),
                            "band": d["band"], "withheld_because": d["withheld_because"]} for d in drafts],
                   drafts_band=_r.DRAFT_BAND)
    return out
