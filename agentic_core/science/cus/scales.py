"""G33 (merged round; W2325, P10.22 clause 1) - INCREMENT 1, THE SCALE NAVIGATOR, behind Gate 4.

navigator() answers the sourced reference set (docs/instruments/cus/scales.json) as the page draws it: each scale with
its value in its unit, its log10 for the axis, its dimension, how the source gives it (exact by definition, nominal by
resolution, or computed here from two such values, the computation said), and its SOURCE: the docs/SOURCES.json row,
its status and its licence. A value is SHOWN only when its source row is read and current and names a licence (and,
for a computed value, every value it is computed from is shown too); otherwise it is WITHHELD with the reason, never
guessed. Scales are grouped by dimension (length, time) and each stands alone: the answer carries the claim ledger's
wording that nothing joins them, and no line, ratio or fit between scales is computed. gate() first: before the Owner's
clearance nothing is read."""
from __future__ import annotations

import json
import math
import pathlib
from typing import Any, Dict, List, Optional

from agentic_core.science import cus

SOURCES = pathlib.Path(__file__).resolve().parents[3] / "docs" / "SOURCES.json"
DIMENSIONS = ("length", "time")
NO_CONTINUITY = "Each scale is shown as its own sourced value; nothing joins them."
NOT_READ = "withheld: its source row ({row}) is not read and current, so its value is not shown"
NO_LICENCE = "withheld: its source row ({row}) names no licence, so its value is not shown"
NO_ROW = "withheld: its source row ({row}) is not in docs/SOURCES.json"


def _rows() -> Dict[str, Dict[str, Any]]:
    try:
        doc = json.loads(SOURCES.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raise cus.Refused("docs/SOURCES.json could not be read whole, so no value is shown") from None
    return {r["id"]: r for r in doc.get("rows") or [] if isinstance(r, dict) and r.get("id")}


def licence_of(row: Dict[str, Any]) -> Optional[str]:
    for k in ("licence_says", "licence_named"):
        if isinstance(row.get(k), str) and row[k].strip():
            return row[k].strip()
    return None


def _source(rows: Dict[str, Dict[str, Any]], rid: str) -> Dict[str, Any]:
    r = rows.get(rid)
    if r is None:
        return {"row": rid, "shown": False, "why": NO_ROW.format(row=rid)}
    out = {"row": rid, "names": list(r.get("names") or []), "status": r.get("status"), "licence": licence_of(r),
           "read_on": r.get("read_on")}
    if r.get("status") != "current":
        return {**out, "shown": False, "why": NOT_READ.format(row=rid)}
    if not out["licence"]:
        return {**out, "shown": False, "why": NO_LICENCE.format(row=rid)}
    return {**out, "shown": True, "why": None}


def check(doc: Dict[str, Any]) -> List[str]:
    """Each way the reference set is not whole (every scale with a dimension, a unit, a source row and a value or a
    computation from values the set holds)."""
    out = []
    consts = {c.get("id"): c for c in doc.get("constants") or [] if isinstance(c, dict)}
    scales = [s for s in doc.get("scales") or [] if isinstance(s, dict)]
    known = set(consts) | {s.get("id") for s in scales}
    for s in scales:
        if s.get("dimension") not in DIMENSIONS or not s.get("unit") or not s.get("source_row") or not s.get("id"):
            out.append(f"{s.get('id')}: a scale has an id, a dimension, a unit and a source row")
        comp = s.get("computed")
        if comp is None and not isinstance(s.get("value"), (int, float)):
            out.append(f"{s.get('id')}: a scale has a value or says how it is computed")
        if comp is not None:
            names = comp.get("divide") if isinstance(comp.get("divide"), list) else [comp.get("invert")]
            if not names or any(n not in known for n in names):
                out.append(f"{s.get('id')}: it is computed from a value the set does not hold")
    for c in consts.values():
        if not isinstance(c.get("value"), (int, float)) or not c.get("source_row"):
            out.append(f"{c.get('id')}: a constant has a value and a source row")
    return out


def navigator() -> Dict[str, Any]:
    """The Scale Navigator's answer (gate() first). Raises cus.NotCleared before the Owner's clearance."""
    cus.gate()
    doc = cus.read("scales.json")
    problems = check(doc)
    if problems:
        raise cus.Refused("the reference set is not whole: " + "; ".join(problems))
    rows = _rows()
    consts = {c["id"]: c for c in doc["constants"]}
    by_id = {**consts, **{s["id"]: s for s in doc["scales"]}}
    shown: Dict[str, float] = {}

    def value(i: str) -> Optional[float]:
        x = by_id[i]
        if not _source(rows, x["source_row"])["shown"]:
            return None
        if "computed" not in x:
            return float(x["value"])
        comp = x["computed"]
        if "divide" in comp:
            a, b = (value(n) for n in comp["divide"])
            return None if a is None or b is None else a / b
        b = value(comp["invert"])
        return None if b is None else 1.0 / b
    groups: Dict[str, List[Dict[str, Any]]] = {d: [] for d in DIMENSIONS}
    withheld = []
    for s in doc["scales"]:
        src = _source(rows, s["source_row"])
        v = value(s["id"])
        if v is None or not math.isfinite(v) or v <= 0:
            withheld.append({"id": s["id"], "quantity": s["quantity"], "dimension": s["dimension"],
                             "why": src["why"] or "withheld: a value it is computed from is withheld",
                             "source": src})
            continue
        shown[s["id"]] = v
        groups[s["dimension"]].append({"id": s["id"], "quantity": s["quantity"], "value": v, "unit": s["unit"],
                                       "log10": math.log10(v), "basis": s["basis"], "source": src,
                                       "computed": s.get("computed")})
    for d in groups:
        groups[d].sort(key=lambda r: r["value"])
    return {"instrument_increment": "the Scale Navigator (increment 1)", "groups": groups, "withheld": withheld,
            "no_continuity": NO_CONTINUITY, "axis": "log10 of the value in the unit shown; one axis per dimension"}
