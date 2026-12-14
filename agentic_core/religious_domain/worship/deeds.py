"""THE PRIVATE DEEDS LOG (W1913; P6.6 clause 5; hold H52).

An adult notes a deed in their own words on a day they name. The log is theirs alone: kept in their own private file
(religious_domain/reflection/writing.py, part "deeds"), only after sign-in and their religious-data opt-in, read only by
their own account, exportable, deletable (one entry or everything) and erased with the account. NOTHING IS SCORED OR
WATCHED: no count, total, streak, rank, goal, reward or comparison is kept or shown, and nothing is inferred; the log
lists the adult's own entries as they wrote them, newest day first. No model reads it.
"""
from __future__ import annotations

import datetime as _dt
from typing import Any, Dict, Optional

MOST_WORDS = 500
BAD_DEED = (f"Nothing was kept: a deed is sent as day (YYYY-MM-DD) and words (1 to {MOST_WORDS} characters of your own "
            "words); no other field is taken, and nothing is scored or counted.")
NEVER = ("your deeds log is yours alone: nothing in it is counted, totalled, scored, ranked, compared or watched, and no "
         "one else (no administrator, teacher or model) reads it")


def read_deed(doc: Any) -> Dict[str, str]:
    from fastapi import HTTPException
    if not isinstance(doc, dict) or set(doc) != {"day", "words"}:
        raise HTTPException(status_code=422, detail=BAD_DEED)
    day, words = doc["day"], doc["words"]
    if not isinstance(day, str) or not isinstance(words, str) or not words.strip() or len(words) > MOST_WORDS:
        raise HTTPException(status_code=422, detail=BAD_DEED)
    try:
        if len(day) != 10 or _dt.date.fromisoformat(day).isoformat() != day:
            raise ValueError(day)
    except ValueError:
        raise HTTPException(status_code=422, detail=BAD_DEED)
    return {"day": day, "words": words}


def answer(doc: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    rows = [e for e in (doc or {}).get("deeds") or [] if isinstance(e, dict)]
    rows.sort(key=lambda e: (str(e.get("day")), str(e.get("written_at"))), reverse=True)
    return {"deeds": [{"entry_id": e.get("entry_id"), "day": e.get("day"), "words": e.get("words"),
                       "written_at": e.get("written_at")} for e in rows], "never": NEVER}
