"""W3333 (AP-34, P17.33; merged round G41) - THE COVERAGE MATRIX, READ: docs/PROTOCOL_COVERAGE.json.

Every realm and domain against every spoken namespace: allowed_outward, internal_only or refused, each cell with the
rule that sets it. load() reads it whole (a matrix that cannot be read whole allows nothing outward); problems() is its
schema check (every cell a known value with a known rule; every data class of agentic_core/ai/data_class.py in exactly
one row; the namespaces exactly the register's spoken ones; religion, care and health, children's education and legal
refused on every namespace that can cross; employment internal only); row_for(reg) finds a fabric registration's row
(its id's prefix first, then its data class); outward(namespace) lists the registrations whose row allows that
namespace outward. The A2A Agent Card (a2a/card.py, AP-07) reads its OUTWARD list from outward("A2A").

A cell says what MAY cross. Nothing here sets a switch, listens, sends or reaches a model."""
from __future__ import annotations

import json
import pathlib
from typing import Any, Dict, List, Optional, Tuple

PATH = pathlib.Path(__file__).resolve().parents[2] / "docs" / "PROTOCOL_COVERAGE.json"
VALUES = ("allowed_outward", "internal_only", "refused")
INSIDE = ("AG_UI", "A2UI")                 # rendered only inside the platform's own pages: never outward
PROTECTED = ("religion", "care and health", "children's education", "legal")
EMPLOYMENT = "employment"
SPOKEN = ("built", "built_off", "not_built")


def load(path: Optional[pathlib.Path] = None) -> Optional[Dict[str, Any]]:
    """The matrix, or None when it cannot be read whole (then nothing is outward)."""
    try:
        d = json.loads((path or PATH).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return d if isinstance(d, dict) and not problems(d) else None


def _register_namespaces() -> List[str]:
    reg = json.loads((PATH.parent / "PROTOCOL_REGISTER.json").read_text(encoding="utf-8"))
    return [r["namespace"] for r in reg["rows"] if r.get("status") in SPOKEN]


def problems(d: Any) -> List[str]:
    """What is wrong with a matrix (empty when nothing is)."""
    out: List[str] = []
    if not isinstance(d, dict):
        return ["the matrix is not an object"]
    ns, rules, rows = d.get("namespaces"), d.get("rules"), d.get("rows")
    if not isinstance(ns, list) or not isinstance(rules, dict) or not isinstance(rows, list) or not rows:
        return ["the matrix holds namespaces, rules and rows"]
    if set(d.get("values") or {}) != set(VALUES):
        out.append("the values are exactly " + ", ".join(VALUES))
    try:
        if sorted(ns) != sorted(_register_namespaces()):
            out.append("the namespaces are not exactly the register's spoken ones")
    except (OSError, ValueError, KeyError, TypeError):
        out.append("the protocol register could not be read whole")
    seen_classes: Dict[str, str] = {}
    seen_pairs = set()
    for i, r in enumerate(rows):
        if not isinstance(r, dict):
            out.append(f"row {i} is not an object")
            continue
        pair = (r.get("realm"), r.get("domain"))
        if pair in seen_pairs:
            out.append(f"row {i} repeats a realm and domain")
        seen_pairs.add(pair)
        if r.get("rule") not in rules:
            out.append(f"row {i} names no known rule")
        cells = r.get("cells")
        if not isinstance(cells, dict) or sorted(cells) != sorted(ns):
            out.append(f"row {i} has not exactly one cell per namespace")
            continue
        for n, v in cells.items():
            if v not in VALUES:
                out.append(f"row {i} cell {n} is not one of the values")
            if n in INSIDE and v == "allowed_outward":
                out.append(f"row {i} cell {n}: a namespace rendered inside the platform is never outward")
            if r.get("domain") in PROTECTED and n not in INSIDE and v != "refused":
                out.append(f"row {i} cell {n}: {r.get('domain')} is refused outward")
            if r.get("domain") == EMPLOYMENT and v != "internal_only":
                out.append(f"row {i} cell {n}: employment is internal only")
        for c in r.get("data_classes") or []:
            if c in seen_classes:
                out.append(f"data class {c} is in two rows")
            seen_classes[c] = str(pair)
    try:
        from agentic_core.ai import data_class as dc
        missing = sorted(set(dc.CLASSES) - set(seen_classes))
        if missing:
            out.append("data class(es) in no row: " + ", ".join(missing))
    except Exception:                                      # noqa: BLE001 - said
        out.append("the data classes could not be read")
    if not any(r.get("domain") == EMPLOYMENT for r in rows if isinstance(r, dict)):
        out.append("employment has no row")
    for p in PROTECTED:
        if not any(r.get("domain") == p for r in rows if isinstance(r, dict)):
            out.append(f"{p} has no row")
    return out


def row_for(reg: Dict[str, Any], d: Optional[Dict[str, Any]] = None) -> Optional[Dict[str, Any]]:
    """A fabric registration's row: its id's prefix first (a domain's forms), then its data class; None when no row
    names it (then it is refused outward)."""
    d = d if d is not None else load()
    if d is None:
        return None
    rid = str(reg.get("id") or "")
    for r in d["rows"]:
        if any(rid.startswith(p) for p in r.get("id_prefixes") or []):
            return r
    for r in d["rows"]:
        if reg.get("data_class") in (r.get("data_classes") or []):
            return r
    return None


def cell(reg: Dict[str, Any], namespace: str, d: Optional[Dict[str, Any]] = None) -> Tuple[str, Optional[str]]:
    """(value, rule) of a registration on a namespace; ("refused", None) when no row names it."""
    r = row_for(reg, d)
    if r is None:
        return "refused", None
    return str(r["cells"].get(namespace) or "refused"), r.get("rule")


def outward(namespace: str, registrations: Optional[List[Dict[str, Any]]] = None) -> Tuple[str, ...]:
    """The registration ids whose row allows this namespace outward (none when the matrix cannot be read whole)."""
    d = load()
    if d is None:
        return ()
    if registrations is None:
        from agentic_core.api import resource_fabric as RF
        registrations = list(RF._REGISTRY)
    return tuple(str(r["id"]) for r in registrations if cell(r, namespace, d)[0] == "allowed_outward")


def summary() -> Dict[str, Any]:
    """The matrix as the Collaboration Centre shows it: each row's realm, domain, rule and cells; counts by value."""
    d = load()
    if d is None:
        return {"read": False, "basis": "docs/PROTOCOL_COVERAGE.json could not be read whole, so nothing is outward"}
    counts = {v: 0 for v in VALUES}
    for r in d["rows"]:
        for v in r["cells"].values():
            counts[v] += 1
    return {"read": True, "namespaces": list(d["namespaces"]),
            "rows": [{"realm": r["realm"], "domain": r["domain"], "rule": r["rule"], "rule_text": d["rules"][r["rule"]],
                      "cells": dict(r["cells"])} for r in d["rows"]],
            "counts": counts, "values": dict(d["values"]),
            "basis": "docs/PROTOCOL_COVERAGE.json, each cell with its rule; a cell sets no switch"}
