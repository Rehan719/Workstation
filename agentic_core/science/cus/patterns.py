"""G33 (merged round; W2326, P10.22 clauses 2-4) - INCREMENT 2, THE PATTERN EXPLORER AND ITS CLASSICAL CASES, behind
Gate 4.

A RELATIONSHIP is a P10.19 declared model (agentic_core/science/model.py) with its variables and units, and beside it,
declared in docs/instruments/cus/cases.json: its assumptions, domain of validity, boundary conditions, references and
limits. THE CLASSICAL CASES (undamped and damped oscillator, Kepler two-body orbit, 1D heat diffusion, 1D wave) are
each run through agentic_core/science/runs.py (screened first, admitted by the work budget, computed in its contained
child under the sandbox block with the network none, kept in the person's own store with its manifest) at TWO STEP
SIZES, each against its recorded benchmark (docs/SCIENCE_MODEL_BENCHMARKS.json: a closed-form solution derived there,
compared by the engine, which classes a run "validated" only within the benchmark's tolerance on its own model and
span). The case's answer says, for each step: the run's id, its outcome, the largest error against the benchmark and
the tolerance, and whether it is within; then the CONVERGENCE CHECK (the error at the smaller step is not larger than
at the larger one; the observed order where both errors are above rounding), the case's STABILITY statement and its
LIMITS. A case outside its tolerance is said as failed, with both numbers: never hidden or retried.

The later increments (comparative analytics with a null model, anomaly flags, sonification, small models of quantum
systems solved classically, tensor networks) are listed in the file and NOT built. gate() first: before the Owner's
clearance nothing is read or run."""
from __future__ import annotations

import copy
import json
import math
import pathlib
from typing import Any, Dict, List, Optional

from agentic_core.science import cus

BENCHMARKS = pathlib.Path(__file__).resolve().parents[3] / "docs" / "SCIENCE_MODEL_BENCHMARKS.json"
CASE_KEYS = ("id", "title", "relationship", "assumptions", "domain_of_validity", "boundary_conditions", "references",
             "steps", "stability", "limits")
ROUNDING = 1e-12
CLASSICAL = "a benchmarked classical case only: nothing here is a finding about the world"


def _benchmarks() -> Dict[str, Dict[str, Any]]:
    try:
        rows = json.loads(BENCHMARKS.read_text(encoding="utf-8"))["benchmarks"]
    except (OSError, ValueError, KeyError, TypeError):
        raise cus.Refused("the benchmarks register could not be read whole, so no case is run") from None
    return {b["id"]: b for b in rows if isinstance(b, dict) and b.get("id")}


def check(doc: Dict[str, Any], bench: Dict[str, Dict[str, Any]]) -> List[str]:
    """Each way the cases file is not whole: every case with its declared fields and exactly two steps, each step's
    benchmark recorded."""
    out = []
    for c in doc.get("cases") or []:
        if not isinstance(c, dict) or set(CASE_KEYS) - set(c):
            out.append(f"{(c or {}).get('id')}: a case declares {', '.join(CASE_KEYS)}")
            continue
        steps = c.get("steps")
        if not isinstance(steps, list) or len(steps) != 2:
            out.append(f"{c['id']}: a case is run at exactly two step sizes")
            continue
        for s in steps:
            if s.get("benchmark") not in bench:
                out.append(f"{c['id']}: its benchmark {s.get('benchmark')} is not recorded")
    if not isinstance(doc.get("later_increments_not_built"), list):
        out.append("the later increments are listed, not built")
    return out


def _cases() -> Dict[str, Any]:
    doc = cus.read("cases.json")
    bench = _benchmarks()
    problems = check(doc, bench)
    if problems:
        raise cus.Refused("the cases are not whole: " + "; ".join(problems))
    return {"doc": doc, "bench": bench}


def _declared(c: Dict[str, Any], bench: Dict[str, Dict[str, Any]]) -> Dict[str, Any]:
    b = bench[c["steps"][0]["benchmark"]]
    m = b["model"]
    return {**{k: copy.deepcopy(c[k]) for k in CASE_KEYS if k != "steps"},
            "variables": [{"name": v["name"], "unit": v.get("unit") or "1"} for v in m["variables"]][:6],
            "variables_count": len(m["variables"]),
            "parameters": [{k: p.get(k) for k in ("name", "value", "unit")} for p in m.get("parameters") or []],
            "independent": m["independent"],
            "steps": [{"label": s["label"], "benchmark": s["benchmark"],
                       "tolerance": bench[s["benchmark"]]["tolerance"],
                       "derivation": bench[s["benchmark"]]["derivation"]} for s in c["steps"]],
            "said": CLASSICAL}


def cases() -> Dict[str, Any]:
    """The Pattern Explorer's cases as declared (gate() first)."""
    cus.gate()
    got = _cases()
    doc, bench = got["doc"], got["bench"]
    return {"instrument_increment": "the Pattern Explorer (increment 2)",
            "cases": [_declared(c, bench) for c in doc["cases"]],
            "later_increments_not_built": list(doc["later_increments_not_built"]), "said": CLASSICAL}


def run_case(owner_id: Optional[str], vsb_id, case_id: str, *, start=None) -> Dict[str, Any]:
    """One classical case run at its two step sizes through runs.start (screened, admitted, contained), each
    compared with its benchmark; the convergence check said. gate() first."""
    cus.gate()
    got = _cases()
    doc, bench = got["doc"], got["bench"]
    c = next((x for x in doc["cases"] if x.get("id") == case_id), None)
    if c is None:
        raise cus.Refused("no case of that id")
    from agentic_core.science import runs
    start = start or runs.start
    steps = []
    for s in c["steps"]:
        b = bench[s["benchmark"]]
        m = copy.deepcopy(b["model"])
        m["assumptions"] = list(c["assumptions"])
        req = {"kind": "model", "question": f"classical case: {c['title']}, {s['label']}", "model": m,
               "t_span": list(b["t_span"]), "settings": {**s["settings"], "benchmark": s["benchmark"]},
               "profile": "inline"}
        rec = start(owner_id, vsb_id, req)
        cmp_ = ((rec.get("outputs") or {}).get("compared") or {})
        steps.append({"label": s["label"], "run_id": rec["id"], "outcome": rec["outcome"], "why": rec.get("why"),
                      "classification": (rec.get("outputs") or {}).get("classification"),
                      "max_abs_error": cmp_.get("max_abs_error"), "tolerance": b["tolerance"],
                      #  within only where the engine compared it within AND its error is within the tolerance this
                      #  case reads (the same register; the two never disagree silently)
                      "within": cmp_.get("within") is True and isinstance(cmp_.get("max_abs_error"), (int, float))
                      and cmp_["max_abs_error"] <= b["tolerance"], "compared_said": cmp_.get("said")})
    e1, e2 = steps[0]["max_abs_error"], steps[1]["max_abs_error"]
    if not all(isinstance(e, (int, float)) and math.isfinite(e) for e in (e1, e2)):
        conv = {"converged": None, "said": "not checked: a step did not compute an error against its benchmark"}
    elif e2 > e1:
        conv = {"converged": False, "said": f"the error at the smaller step ({e2:.3g}) is larger than at the larger "
                                            f"step ({e1:.3g}): not converging over these two steps"}
    elif e2 <= ROUNDING:
        conv = {"converged": True, "said": "the error at the smaller step is at rounding level: no order is read"}
    else:
        order = math.log2(e1 / e2)
        conv = {"converged": True, "observed_order": order,
                "said": f"the error fell from {e1:.3g} to {e2:.3g} as the step halved (observed order {order:.2f})"}
    ok = all(st["outcome"] == "completed" and st["within"] for st in steps)
    return {"case": case_id, "title": c["title"], "steps": steps, "convergence": conv, "stability": c["stability"],
            "limits": c["limits"], "assumptions": c["assumptions"], "domain_of_validity": c["domain_of_validity"],
            "boundary_conditions": c["boundary_conditions"],
            "outcome": "within its benchmark's tolerance at both steps" if ok else
                       "FAILED: outside its benchmark's tolerance, or not computed, at a step (both numbers above)",
            "said": CLASSICAL}
