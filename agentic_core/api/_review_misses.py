"""W1817 (P5.15 clause 8) - A REVIEW THAT MISSED SOMETHING IS ANSWERED.

A miss is something a reviewer agent's review did not flag and that was found later: in a row of the platform's
register, in an audit's finding, or in a person's report. An administrator records it (POST /api/v1/review/misses)
against the review record it was missed in, and the miss carries that record's tool, the tool's version, the agent and
the model and build that reviewed, copied from the record and never from the caller. It names the checklist item it
falls under, by the discipline's own words, what was missed, where and when it was found, and the closed register row
it rests on where there is one.

What it changes, and what it never changes:
- the agent's record shows its misses beside its rates (GET /api/v1/review/calibration/{agent}); the rates are its
  calibration run's, and a miss never changes them, never changes the review it was missed in, and is never recorded
  against a person: a review a qualified person signed, or a rule's check, is refused as the record of a miss;
- a miss enters the method only through its own door, as a candidate lesson (POST /api/v1/method/derive with the miss
  and the closed register row it rests on); a miss with no row does not enter it, and no other door reads a miss;
- the second miss of the same kind (the same checklist item on the same tool) asks a person to check that item by hand
  on that tool's next review: one item on the one list of what waits on a person (GET /api/v1/waiting), for an
  administrator, and every later review of that tool by an agent, and the tool's review statement, say that a person's
  check is asked for. Nothing here calls an agent a professional, and nothing touches a payment path."""
from __future__ import annotations

import datetime as _dt
import time
import uuid
from typing import Any, Dict, List, Optional

STORE = "review_misses.json"
FOUND_IN = ("a register row", "an audit finding", "a person's report")
REPEAT_AT = 2                    # the second miss of the same kind asks a person's check
WHAT_MOST = 500
NO_PERSON = ("A miss is recorded against the review of a reviewer agent; this record is {kind}, and a miss is never "
             "recorded against a person or a rule's check. Nothing was written.")
CHECK_SAID = ("A person's check is asked for: {agent} missed \"{item}\" on {tool} {times} times, so a person checks "
              "that item by hand on that tool's next review.")
OF_AGENT_BASIS = ("A miss is a later finding against one of this agent's reviews, recorded by an administrator with "
                  "where it was found. Its rates are its calibration run's and a miss does not change them, nor the "
                  "review it was missed in.")
WAITING_SAID = "a person's check by hand of one checklist item, on that tool's next review"


def _path():
    #  resolved when called: the data root differs per test worker
    from agentic_core.config import data_path
    return data_path(STORE)


def _read() -> List[Dict[str, Any]]:
    """Every recorded miss, [] when none is; raises StoreUnavailable when the store exists and cannot be read whole."""
    from agentic_core.config import read_json_strict
    return read_json_strict(_path(), [], list)


def _kind_of(rec: Dict[str, Any]) -> Optional[str]:
    """None for a reviewer agent's review; otherwise what the record is, in words (a miss is never recorded against it)."""
    from agentic_core.api import _review_tier as _rt
    if rec.get("tier") == _rt.REVIEWED_BY_AGENT and str(rec.get("agent") or "").strip():
        return None
    if rec.get("tier") == _rt.SIGNED_BY_PERSON:
        return "a qualified person's signed review"
    if rec.get("tier") == _rt.CHECKED_BY_RULE:
        return "a rule's check"
    return "not a reviewer agent's review"


def record(record_id: str, item: str, what: str, found_in: str, found_ref: str, found_on: str,
           row_id: Optional[str], entered_by: str) -> Dict[str, Any]:
    """Record one miss, or raise HTTPException naming why nothing was written. Returns the miss and the check it asks
    for, if this is the second of its kind."""
    from fastapi import HTTPException
    from agentic_core.api import _review_calibration as _cal
    from agentic_core.api import _review_tier as _rt
    from agentic_core.config import atomic_write_json, store_lock
    recs = _rt._records()
    if recs is None:
        raise HTTPException(status_code=503, detail=("The record of reviews could not be read whole, so the review a "
                                                     "miss is against cannot be found. Nothing was written."))
    rec = next((r for r in recs if r.get("record_id") == record_id), None)
    if rec is None:
        raise HTTPException(status_code=404, detail=f"No review record {str(record_id)[:40]!r}. Nothing was written.")
    kind = _kind_of(rec)
    if kind:
        raise HTTPException(status_code=409, detail=NO_PERSON.format(kind=kind))
    discipline = str(rec.get("discipline") or "care")
    checklist = list(_cal.load_set(discipline).get("checklist") or []) if discipline in _cal.SETS else []
    if item not in checklist:
        raise HTTPException(status_code=422, detail=(
            f"A miss names the checklist item it falls under, in the {discipline} checklist's own words; this names "
            f"none of its {len(checklist)} items. Nothing was written."))
    what = " ".join(str(what or "").split())
    if not what or len(what) > WHAT_MOST:
        raise HTTPException(status_code=422, detail=(f"Say what was missed, in at most {WHAT_MOST} characters. "
                                                     "Nothing was written."))
    if found_in not in FOUND_IN:
        raise HTTPException(status_code=422, detail=(f"Say where the miss was found: one of {', '.join(FOUND_IN)}. "
                                                     "Nothing was written."))
    try:
        day = _dt.date.fromisoformat(str(found_on))
    except ValueError:
        raise HTTPException(status_code=422, detail="Say when it was found, as a date (YYYY-MM-DD). Nothing was "
                                                    "written.") from None
    if day > _cal._today():
        raise HTTPException(status_code=422, detail="A miss is found on or before today. Nothing was written.")
    row = " ".join(str(row_id or "").split())[:40] or None
    miss = {"miss_id": f"miss-{uuid.uuid4().hex[:10]}", "record_id": record_id, "tool": rec.get("tool"),
            "tool_version": rec.get("tool_version"), "agent": rec.get("agent"), "model": rec.get("model"),
            "build": rec.get("build"), "discipline": discipline, "item": item, "what": what, "found_in": found_in,
            "found_ref": " ".join(str(found_ref or "").split())[:200] or None, "found_on": day.isoformat(),
            "row_id": row, "entered_by": entered_by,
            "entered_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    p = _path()
    p.parent.mkdir(parents=True, exist_ok=True)
    with store_lock(p):
        rows = _read()
        rows.append(miss)
        atomic_write_json(p, rows)
    times = sum(1 for m in rows if (m.get("tool"), m.get("item")) == (miss["tool"], item))
    check = (CHECK_SAID.format(agent=miss["agent"], item=item, tool=miss["tool"], times=times)
             if times >= REPEAT_AT else None)
    return {"recorded": True, "miss": miss, "times_of_its_kind": times, "check_asked": check}


def find(miss_id: str) -> Optional[Dict[str, Any]]:
    return next((m for m in _read() if m.get("miss_id") == miss_id), None)


def checks_asked(tool: Optional[str] = None, rows: Optional[List[Dict[str, Any]]] = None) -> List[Dict[str, Any]]:
    """Each kind of miss (a checklist item on a tool) recorded REPEAT_AT times or more: the check a person makes."""
    rows = _read() if rows is None else rows
    kinds: Dict[tuple, List[Dict[str, Any]]] = {}
    for m in rows:
        if tool is None or m.get("tool") == tool:
            kinds.setdefault((m.get("tool"), m.get("item")), []).append(m)
    out = []
    for (t, item), ms in kinds.items():
        if len(ms) >= REPEAT_AT:
            ms.sort(key=lambda m: str(m.get("entered_at")))
            out.append({"tool": t, "item": item, "agent": ms[-1].get("agent"), "times": len(ms),
                        "since": ms[REPEAT_AT - 1].get("entered_at"),
                        "said": CHECK_SAID.format(agent=ms[-1].get("agent"), item=item, tool=t, times=len(ms))})
    return out


def of_agent(agent: str) -> Dict[str, Any]:
    """The misses recorded against an agent's reviews, shown beside its rates."""
    try:
        ms = [m for m in _read() if m.get("agent") == agent]
    except Exception as e:                       # noqa: BLE001 - said in its place, never read as no misses
        return {"read": False, "said": f"the misses could not be read ({e.__class__.__name__}), so none is shown",
                "basis": OF_AGENT_BASIS}
    return {"read": True, "count": len(ms),
            "misses": [{k: m.get(k) for k in ("miss_id", "tool", "item", "what", "found_in", "found_on", "row_id")}
                       for m in ms],
            "said": (f"{len(ms)} miss{'es' if len(ms) != 1 else ''} recorded against this agent's reviews"
                     if ms else "no miss is recorded against this agent's reviews"),
            "basis": OF_AGENT_BASIS}
