"""THE MCP STDIO SERVER'S RECORD OF ITS CALLS (merged round G58; FU-2871, P14.16's statement: "the last calls'
outcomes in words").

The stdio server (agentic_core/mcp/server.py, a separate process an MCP host starts) appends one entry per read and per
tool call to CALLS (mcp/calls.json under the data root, beside the grant ledger): when, the grant's id, the operation
(read or call), the projection it reached (a fixed word such as "entity.overview") and the OUTCOME as a word
(OUTCOMES). A call answered UNKNOWN (an id the grant does not reach) opens no store at its own call (W2903's S1): the
server counts it, and the next entry written carries the count (unknown_before). Ids and words only: never the URI as asked, an
argument, a requirement's words or any part of a result's text. The record keeps the last CALLS_KEPT entries; it is read
whole and replaced whole under its store lock (W1517), and a record that cannot be written never changes the answer
(the call is answered as before, and the next call writes again). The governance panel (projections.governance_panel,
the one Centre page's MCP grants tab, merged round G41) shows the last entries and the counts by outcome.

Retention: the record names a grant by its id only, never an account; the grant's account id is taken out by the
erasure's "mcp" row (agentic_core/retention.py _erase_mcp_grants), so nothing here is a person's. It is kept with the
ledger (docs/RETENTION_REGISTER.json, the store "mcp").
"""
from __future__ import annotations

import time
from typing import Any, Dict, List, Optional

CALLS_KEPT = 500
SHOWN = 20
OUTCOMES = ("answered", "withheld", "unknown", "bad arguments", "error")
OPERATIONS = ("read", "call")


def path():
    import pathlib
    from agentic_core.config import data_path
    return pathlib.Path(data_path("mcp")) / "calls.json"


def record(grant_id: Any, operation: str, projection: Optional[str], outcome: str, unknown_before: int = 0) -> bool:
    """Append one call's entry; True when written. Never raises: the answer never depends on the record.
    UNKNOWN_BEFORE: how many calls of this server since its last entry were answered unknown (an id the grant does
    not reach); they are not written at their own call, which opens no store (W2903's S1)."""
    try:
        if operation not in OPERATIONS or outcome not in OUTCOMES or outcome == "unknown":
            return False
        entry = {"at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                 "grant": str(grant_id)[:64] if grant_id else None, "op": operation,
                 "projection": projection if isinstance(projection, str) and len(projection) <= 40 else None,
                 "outcome": outcome, "unknown_before": max(0, int(unknown_before or 0))}
        from agentic_core.config import atomic_write_json, read_json_strict, store_lock
        p = path()
        p.parent.mkdir(parents=True, exist_ok=True)
        with store_lock(p):
            rows = read_json_strict(p, list, expect=list) if p.exists() else []
            rows = [r for r in rows if isinstance(r, dict)] + [entry]
            atomic_write_json(p, rows[-CALLS_KEPT:])
        return True
    except Exception:                                   # noqa: BLE001 - the record never changes the answer
        return False


def last(n: int = SHOWN) -> Dict[str, Any]:
    """The last N entries and the counts by outcome over the record kept; {"readable": False} when it cannot be read."""
    try:
        from agentic_core.config import read_json_strict
        p = path()
        rows: List[Dict[str, Any]] = [r for r in (read_json_strict(p, list, expect=list) if p.exists() else [])
                                      if isinstance(r, dict)]
    except Exception:                                   # noqa: BLE001
        return {"readable": False, "said": "the record of calls could not be read whole"}
    counts: Dict[str, int] = {}
    for r in rows:
        counts[str(r.get("outcome"))] = counts.get(str(r.get("outcome")), 0) + 1
        if isinstance(r.get("unknown_before"), int) and r["unknown_before"] > 0:
            counts["unknown"] = counts.get("unknown", 0) + r["unknown_before"]
    keys = ("at", "grant", "op", "projection", "outcome", "unknown_before")
    return {"readable": True, "kept": len(rows), "last": [{k: r.get(k) for k in keys} for r in rows[-n:]],
            "counts": counts}
