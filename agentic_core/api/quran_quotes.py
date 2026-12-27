"""W1956 (P6.18 clause 1) - THE RENDERER'S SOURCE: the licensed dataset's own bytes for each passage an AI quoted by
reference.

GET /api/v1/quran/quotes?refs=SURAH:AYAH:FIRST-LAST,... answers, for each reference (at most MAX_REFS, each in ASCII
digits), the dataset's bytes for those words of the verse (agentic_core/ai/quran_arabic_gate.source_words), with the
dataset's licence row and notice; never a model's text. A reference the dataset does not hold is answered with
quran_arabic_gate.NO_PASSAGE, one that holds the Basmala the file writes at the head of another surah's verse 1 with
OPENING (G187: a scholar has yet to say how it is named), and with no licensed dataset pinned every reference is answered
with NO_DATASET (NOT_AS_PINNED when a file is pinned and its bytes are not the pin's), so nothing is shown that has not been
read from the pinned file. The notice is the file's own. An answer read from the file says that no scholar has confirmed it
(not_confirmed), or when one did (confirmed, G184: the scholar's dated record of this file's digest), and the renderer draws
that sentence with the quote (G187 review 1).

HELD (hold H34 of docs/HOLDS_REGISTER.json, quran_arabic_gate.HOLD): only the Owner's review accounts are answered; for
every other account, a child's, and with sign-in off, the route answers exactly as a path that is not served (404), as
before this round. It reads nothing of a person and writes nothing.
"""
from __future__ import annotations

from typing import Any, Dict, List

from fastapi import APIRouter, Depends, HTTPException

from agentic_core.ai import quran_arabic_gate as _qag
from agentic_core.auth.core import get_current_user

router = APIRouter(prefix="/api/v1/quran", tags=["quran"])
MAX_REFS = 20
BAD_REFS = (f"refs must be up to {MAX_REFS} references, each SURAH:AYAH:FIRST-LAST in ASCII digits, separated by "
            f"commas (the form an AI quotes by: {_qag.REFERENCE_FORM})")
BASIS = ("each passage's Arabic is the licensed dataset's own bytes for the words cited, read from the file pinned by its "
         "sha256; a model's text is never shown in its place (W1956)")


@router.get("/quotes")
async def quran_quotes_read(refs: str = "", user: dict | None = Depends(get_current_user)) -> Dict[str, Any]:
    """The verified source text for each reference an AI quoted by, for the Owner's review accounts (see the module)."""
    who = user if isinstance(user, dict) else None
    if who is None or not _qag.opened_for(who):
        raise HTTPException(status_code=404, detail="Not Found")
    parts = [p.strip() for p in str(refs or "").split(",") if p.strip()]
    wanted: List[tuple] = []
    for p in parts:
        m = _qag.REFERENCE.fullmatch("{{quran:" + p + "}}")
        if m is None:
            raise HTTPException(status_code=422, detail=BAD_REFS)
        wanted.append(tuple(int(x) for x in m.groups()))
    if not wanted or len(wanted) > MAX_REFS:
        raise HTTPException(status_code=422, detail=BAD_REFS)
    verses = _qag.dataset()
    row = _qag._licence_row(_qag.ROOT) if verses is not None else None
    if row:                                      # G187 - the file's own notice, as the file has it
        row = {**row, "notice": _qag.file_notice() or row.get("notice")}
    quotes = []
    for s, a, w1, w2 in wanted:
        text, why = _qag.quotable(verses, s, a, w1, w2)
        quotes.append({"reference": f"{s}:{a}:{w1}-{w2}", "surah": s, "ayah": a, "first_word": w1, "last_word": w2,
                       "arabic": text,
                       "withheld": why})
    return {"quotes": quotes, "dataset_pinned": verses is not None,
            "source": ({"row": row.get("id"), "notice": row.get("notice"), "page": row.get("page")} if row else None),
            **(_qag.edition_said() if verses is not None else {"not_confirmed": None, "confirmed": None}),
            "basis": BASIS, "hold": _qag.HOLD}
