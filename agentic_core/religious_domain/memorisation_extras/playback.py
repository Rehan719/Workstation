"""LOOP AND SEGMENT OF A REFERENCE RECITATION, ONLY WHERE THE SOURCE'S TERMS PERMIT IT (W1908; P6.4 clause 2).

The reference player (components/qep/ReferencePlayer.tsx, W1774) plays a human reciter's recording from the address the
publisher returned for that request. Playing a part of it (a word or verse range by id, from the timings the server
checked) or playing it again by itself (a loop) is offered ONLY when the publisher's register row (docs/SOURCES.json:
the one row with hosts whose used_by names AUDIO_READER, the module that fetches the audio; only religious_domain/api.py
imports that module, test_w1724) is current and one of its `permits` says that a fetched
recitation may be played again, and none of its `forbids` says otherwise. The register's words decide, read when the
answer is made; nothing here is typed as permitted. As read in this tree, the row permits no such thing, so both are
held and the player says why ("looping is not permitted by this source's terms").

Nothing here, or in the player, keeps the audio: it is played from the publisher's address in the page's own audio
element and is gone with the page. No copy is written to a store, a cache, browser storage or a database, whatever the
row says about keeping audio on a device (the offline copy, W1776, keeps no audio). Nothing is synthesised.
"""
from __future__ import annotations

import datetime as _dt
import json
import re
from typing import Any, Dict, Optional, Tuple

LOOP_HELD = ("Segments and loops are held: looping is not permitted by this source's terms. The publisher's register "
             "row says nothing that permits playing a fetched recitation again by itself, so the verse plays once for "
             "each press of play.")
LOOP_OPEN = ("A segment and a loop play the recitation fetched for this request again, from the page's memory only: "
             "the publisher's register row permits playing it again, and nothing is kept.")
STORED_BASIS = ("the recitation is played from the publisher's address for this page only; no copy is written to a "
                "store, a cache, browser storage or a database")
AUDIO_READER = "agentic_core/religious_domain/quran_foundation.py"
MOST_LOOPS = 10                    # this platform's own bound on repeats, not a memorisation method's
MOST_VERSES = 10                   # the most verses one segment may run across
#  a permit (or a forbid) that speaks of playing a fetched recitation again: repeat, replay, loop
_AGAIN = re.compile(r"\b(repeat(ed|ing)?|replay(ed|ing)?|loop(ed|ing|s)?)\b", re.I)


def review_days() -> int:
    """The register's own review period (docs/SOURCES.json review_days; 90 when it cannot be read)."""
    from agentic_core.religious_domain import passages as _passages
    try:
        return int(json.loads(_passages.REGISTER.read_text(encoding="utf-8")).get("review_days") or 90)
    except (OSError, ValueError, TypeError, AttributeError):
        return 90


def row_fresh(row: Dict[str, Any], today: Optional[_dt.date] = None,
              days: Optional[int] = None) -> Tuple[bool, str]:
    """Review 1 (W1908) - whether a current row was read within the register's review period, by the one rule of
    scripts/sources_check.py row_standing: a current row read more than review_days ago is not recently checked, and
    what it permits is not relied on; a row with no readable read_on date is not fresh."""
    today = today or _dt.date.today()
    days = review_days() if days is None else days
    try:
        age = (today - _dt.date.fromisoformat(str(row.get("read_on")))).days
    except ValueError:
        return False, "it carries no date it was read"
    if age < 0 or age > days:
        return False, f"it was read {age} days ago, outside the register's {days}-day review period"
    return True, f"read {age} days ago"


def loop_decision(rows: Optional[Dict[str, Any]] = None, today: Optional[_dt.date] = None) -> Dict[str, Any]:
    """Whether a segment and a loop may be offered, read from the publisher's register row."""
    from agentic_core.religious_domain import passages as _passages
    table = _passages.register_rows() if rows is None else rows
    found = sorted(k for k, r in (table if isinstance(table, dict) else {}).items()
                   if isinstance(r, dict) and r.get("hosts") and AUDIO_READER in (r.get("used_by") or []))
    rid = found[0] if len(found) == 1 else "the publisher's row"
    row = (table or {}).get(rid) if len(found) == 1 else None
    said = {"row": rid, "stored": False, "stored_basis": STORED_BASIS, "most_loops": MOST_LOOPS,
            "most_verses": MOST_VERSES, "human_recitation_only": True}
    if not isinstance(row, dict):
        return {**said, "permitted": False, "said": LOOP_HELD, "basis": f"the register row {rid} could not be read"}
    if row.get("status") != "current":
        return {**said, "permitted": False, "said": LOOP_HELD,
                "basis": f"the register row {rid} is {row.get('status')!r}, not current"}
    fresh, age_said = row_fresh(row, today)
    if not fresh:                       # review 1: a current row not read within the review period permits nothing
        return {**said, "permitted": False, "said": LOOP_HELD,
                "basis": f"the register row {rid} is not recently checked: {age_said}"}
    permits = [p for p in (row.get("permits") or []) if isinstance(p, str) and _AGAIN.search(p)]
    forbids = [f for f in (row.get("forbids") or []) if isinstance(f, str) and _AGAIN.search(f)]
    if permits and not forbids:
        return {**said, "permitted": True, "said": LOOP_OPEN, "permits": permits,
                "basis": f"the register row {rid} permits it: {permits[0]}"}
    return {**said, "permitted": False, "said": LOOP_HELD,
            "basis": (f"the register row {rid} forbids it: {forbids[0]}" if forbids else
                      f"none of the register row {rid}'s permits speaks of playing a fetched recitation again")}
