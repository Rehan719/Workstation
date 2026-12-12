"""A DEFECT BEYOND THE RUNBOOKS BECOMES A PROPOSAL WITH A REPRODUCTION, NEVER CODE (W2113, P8.12 clauses 3 and 4; merged
round G18, absorbing A07).

A problem (agentic_core/ops/incidents.py: a recurring (service, failure class)) whose diagnosis REPRODUCED it
deterministically (level 4, a recipe of agentic_core/ops/sandbox.py on made-up data) becomes a
TechnicalImprovementProposal: a REPRODUCTION PACKAGE of
  problem, service, failure_class        the problem's own fields
  reproduction                           the recipe, the known error it reproduces, the diagnosis that ran it and what
                                         it said (the failing store fixture is the recipe's made-up data)
  minimal_case                           the smallest case: the recipe on a fresh made-up data root
  evidence_refs                          the incidents' ids and the diagnosis' id
  services                               the service and its blast radius from the inventory (agentic_core/ops/
                                         inventory.py)
  guards                                 the guard names the capability census holds for the service
and NOTHING ELSE: no code, no diff, no patch, no command (PACKAGE_KEYS is the whole shape; a field outside it is never
carried). agentic_core/ops/commission_bridge.py files it as a commission of source "problem" in the loop's commission
store (P7.5) with a Change Control record of type code_change (HIGH: a person approves and the Board ratifies). The
round package is the sibling's (P7.10) and the build is the chain's: ATS writes no code.

AFTER THE FIX: the problem's own states say it (incidents.problem_state): "fixed in tree, not deployed" until the
Owner's deploy is recorded ("deploy:<what>"), then the recurrence watch closes it only on a verified absence over the
watch window (OPS_PROBLEM_WATCH_DAYS). said(problem) reads it so.
"""
from __future__ import annotations

import json
import pathlib
from typing import Any, Dict, List, Optional

from agentic_core.ops import contracts as C

ROOT = pathlib.Path(__file__).resolve().parents[2]
PACKAGE_KEYS = ("problem", "service", "failure_class", "reproduction", "minimal_case", "evidence_refs", "services",
                "guards", "no_code")
NO_CODE = ("this package carries a reproduction and no code: ATS writes no code; the round package is the loop's "
           "(P7.10) and the build is the chain's")
NO_REPRODUCTION = ("no deterministic reproduction: none of this problem's incidents has a diagnosis whose level 4 "
                   "reproduced it on made-up data, so it is not a proposal yet (a person reads the evidence)")


class Refused(Exception):
    def __init__(self, status: int, detail: str):
        super().__init__(detail)
        self.status = status
        self.detail = detail


def problem(problem_id: str) -> Dict[str, Any]:
    from agentic_core.ops import incidents
    p = next((x for x in incidents.read_doc()["problems"] if x.get("id") == problem_id), None)
    if p is None:
        raise Refused(404, f"no problem {str(problem_id)[:40]}")
    return p


def said(p: Dict[str, Any]) -> str:
    from agentic_core.ops import incidents
    return incidents.PROBLEM_SAID.get(p.get("state"), "open")


def _reproduced(p: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    from agentic_core.ops import diagnosis
    for iid in reversed(p.get("incidents") or []):
        d = diagnosis.latest_for(iid)
        for cause, r in ((d or {}).get("reproductions") or {}).items():
            if isinstance(r, dict) and r.get("reproduced") is True:
                return {"diagnosis": d["id"], "known_error": cause, "recipe": r.get("recipe"),
                        "said": str(r.get("said") or "")[:300], "incident": iid}
    return None


def _guards(service: str) -> List[str]:
    try:
        cen = json.loads((ROOT / "docs" / "CAPABILITY_CENSUS.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    for e in cen.get("capabilities") or []:
        if e.get("id") == service:
            v = e.get("verified")
            return [str(x) for x in v][:40] if isinstance(v, list) else []
    return []


def _services(service: str) -> List[str]:
    out = [service]
    try:
        from agentic_core.ops import inventory
        rows = inventory.services(only=service).get("services") or []
        for r in rows:
            br = r.get("blast_radius") or {}
            for k in ("dependents", "services", "affected"):
                v = br.get(k) if isinstance(br, dict) else None
                if isinstance(v, list):
                    out += [str(x) for x in v if isinstance(x, (str,))]
    except Exception:                                   # noqa: BLE001 - an unread inventory names only the service
        pass
    return list(dict.fromkeys(out))[:40]


def package(problem_id: str) -> Dict[str, Any]:
    """The reproduction package of one problem (Refused 409 without a deterministic reproduction)."""
    p = problem(problem_id)
    if p.get("state") not in ("open", "known_error"):
        raise Refused(409, f"the problem reads {said(p)}; a proposal is filed for an open problem or a known error")
    rep = _reproduced(p)
    if rep is None:
        raise Refused(409, NO_REPRODUCTION)
    recipe = rep["recipe"] or rep["known_error"]
    pkg = {"problem": p["id"], "service": p["service"], "failure_class": p["failure_class"],
           "reproduction": {**rep, "deterministic": True, "fixture": f"agentic_core/ops/sandbox.py recipe {recipe} "
                                                                     "(made-up data in a fresh data root)"},
           "minimal_case": (f"run the recipe {recipe} on a fresh made-up data root: it reproduces "
                            f"{p['failure_class']} on {p['service']}"),
           "evidence_refs": [f"incident:{i}" for i in (p.get("incidents") or [])][:20] +
                            [f"diagnosis:{rep['diagnosis']}"],
           "services": _services(p["service"]), "guards": _guards(p["service"]), "no_code": NO_CODE}
    return {k: pkg[k] for k in PACKAGE_KEYS}


def proposal(problem_id: str, by: str) -> Dict[str, Any]:
    """A TechnicalImprovementProposal record (not stored here: the commission keeps it)."""
    t = C.now_iso()
    rec = {"id": C.new_id("TechnicalImprovementProposal"), "version": 1, "problem": problem_id,
           "package": package(problem_id), "at": t, "provenance": C.provenance(by, "agentic_core/ops/problems.py", t)}
    probs = C.check("TechnicalImprovementProposal", rec)
    if probs:
        raise Refused(500, "a proposal is not in its shape (" + "; ".join(probs[:3]) + ")")
    return rec
