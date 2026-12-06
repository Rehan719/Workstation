"""A PASSAGE AND ITS SOURCES - one place for what every Quran answer says about where its text comes from.

W1725 (FU-1921, P5.17; the restart's round R1): every answer that carries sourced text says the register rows its text
comes from, each with what its terms permit as the register records them, and names each verse by a stable passage id.
This module holds the two parts more than one door needs - the register read and the passage id - so the routes, the
practice functions and the later lesson catalogue (FU-1932, FU-1936) import one definition and none keeps a copy.

WHAT IT DOES NOT DO
- It copies no row's words: a row is read from the register of sources (docs/SOURCES.json) when an answer is made, and
  a row the register does not hold is said as missing, never filled in.
- A passage id is derived when an answer is read. Nothing stored is rewritten to carry one: a learner's cards and
  portions keep their "surah:ayah" references exactly as they were saved.
- It fetches nothing and composes nothing; no verse text passes through it.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional

REGISTER = Path(__file__).resolve().parents[2] / "docs" / "SOURCES.json"

PASSAGE_ID_SCHEME = (
    "edition/riwayah/surah:ayah - the edition the text was fetched in, the riwayah that edition carries (or "
    "'riwayah-not-declared' where none is established), and the verse by the Hafs (Kufan) count. It is derived when an "
    "answer is read and never stored, so the same verse of the same edition has the same id at every door. A translation "
    "of the meanings carries no riwayah, so its id reads 'riwayah-not-declared' by this scheme, kept as it is so that "
    "no id changes; where a translation's passage is shown, its label says 'translation' in that place (W1957b)")

_REF = re.compile(r"^\s*(\d{1,3}):(\d{1,3})\s*$")
_cache: Dict[str, Any] = {"mtime": None, "rows": None}


def register_rows() -> Optional[Dict[str, Dict[str, Any]]]:
    """The register of sources by row id, or None when it cannot be read (re-read when the file changes)."""
    try:
        mtime = REGISTER.stat().st_mtime_ns
        if _cache["mtime"] != mtime:
            rows = json.loads(REGISTER.read_text(encoding="utf-8"))["rows"]
            _cache["rows"] = {str(r["id"]): r for r in rows if isinstance(r, dict) and r.get("id")}
            _cache["mtime"] = mtime
        return _cache["rows"]
    except (OSError, ValueError, KeyError, TypeError):
        return None


def rows_said(ids: Iterable[str]) -> List[Dict[str, Any]]:
    """Each named row as an answer says it: its id, page, status and the date it was read, and what its terms permit
    as the row records them; a row whose status is not current says its status in place of a permission it may not
    give, and a row the register does not hold is said as missing."""
    rows = register_rows()
    out = []
    for rid in ids:
        r = (rows or {}).get(rid)
        if r is None:
            out.append({"id": rid, "held": False,
                        "said": ("the register of sources could not be read" if rows is None else
                                 "the register of sources holds no row with this id")})
            continue
        said = {"id": rid, "held": True, "page": r.get("page"), "status": r.get("status"), "read_on": r.get("read_on")}
        if r.get("status") == "current":
            said["permits"] = list(r.get("permits") or [])
        else:
            said["status_said"] = (f"this row's status is {r.get('status')!r}, so nothing is said of what it "
                                   f"permits")
        out.append(said)
    return out


def _slug(riwayah: Optional[str]) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", str(riwayah or "").lower()).strip("-")
    return s or "riwayah-not-declared"


def passage_id(edition: str, riwayah: Optional[str], surah: int, ayah: int) -> str:
    """The stable id of one verse of one edition (PASSAGE_ID_SCHEME)."""
    return f"{edition}/{_slug(riwayah)}/{int(surah)}:{int(ayah)}"


def passage_label(edition: str, riwayah: Optional[str], surah: int, ayah: int, translation: bool = False) -> str:
    """W1957b - how a passage is named where it is shown: its id, except that a translation of the meanings, which
    carries no riwayah, says 'translation' where its id says 'riwayah-not-declared' (the id itself is unchanged)."""
    if translation:
        return f"{edition}/translation/{int(surah)}:{int(ayah)}"
    return passage_id(edition, riwayah, surah, ayah)


def ref_passage_id(edition: str, riwayah: Optional[str], ref: Any) -> Optional[str]:
    """The id for a stored "surah:ayah" reference, or None when the reference is not one."""
    m = _REF.match(str(ref or ""))
    return passage_id(edition, riwayah, int(m.group(1)), int(m.group(2))) if m else None
