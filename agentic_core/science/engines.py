"""W3014 (OS-05, P15.16; merged round G40) - THE ENGINE PACKS: DISCRETE-EVENT, OPTIMISATION AND SYMBOLIC, EACH ONLY
BEHIND ITS ADAPTER.

THE PACKS (docs/SCIENCE_ENGINE_CASES.json, PACKS): a pack names its PRIMARY engine (a library in its own worker
environment, locks/worker/<lib>.txt, the one set of integration I4) and its INCUMBENT, where there is one:
  discrete_event  SimPy (locks/worker/simpy.txt) behind agentic_core/lab/workers/simpy_worker.py; no incumbent;
  optimisation    OR-Tools (locks/worker/ortools.txt) behind agentic_core/lab/workers/ortools_worker.py; the incumbent
                  scipy.optimize.linprog, in the science run's contained child;
  symbolic        SymPy NOT WIRED: it is in the product's lock only because a kept package requires it, and the
                  Owner's ruling FU-604 (test_w907) keeps live code from importing it, so no worker lock is written for
                  it (FU-2688, recorded by this round); the incumbent is SC09's grammar (simulation/expr.py).

EACH ENGINE RUNS ONLY BEHIND ITS ADAPTER (P15.16 ACCEPT 1). A run is a science run of kind "engine"
(agentic_core/science/runs.py: screened first, admitted by the work budget, kept with its manifest in the caller's own
store and scope): the incumbent is computed in runs.py's contained child (the sandbox's block, the network none), and
the primary only through ext_runner.run(<lib>, ...) (its own process under the same block, the network none). Neither
library is imported here or anywhere in the product's process (the worker-only finder refuses it; a guard reads the
tree). A primary whose lock is PENDING is refused before anything starts, honestly: "not installed" (G09's rule: a pin
is written only for what is present; nothing is fetched; a pending pin is never counted as pinned). SimPy and OR-Tools
are installed by the Owner on the development worker (FU-2687), never into the product's lock.

EACH ANSWER RECORDS ITS ASSUMPTIONS, UNITS AND LIMITS (P15.16 ACCEPT 2): answer() puts the case's three beside the
result, the engine (library, version, role) and the check against the case's reference (within its tolerance or not,
with both numbers). A run names a CASE of the table; no request carries code or a problem of its own (the problem is
read from the table by the parent, so the child computes only what the table says).

This module imports only the standard library at module level; the incumbents' libraries are imported in the child."""
from __future__ import annotations

import copy
import json
import pathlib
from typing import Any, Dict, List, Optional

ROOT = pathlib.Path(__file__).resolve().parents[2]
CASES = ROOT / "docs" / "SCIENCE_ENGINE_CASES.json"
ROLES = ("primary", "incumbent")
MOST_ITEMS = 1000
MOST_LP = 50
NOT_INSTALLED = ("not installed: {lib} is not present on this machine (locks/worker/{lib}.txt is pending), so "
                 "nothing was started. A pin is written only for what is present and nothing is fetched; the Owner "
                 "installs it on the development worker (FU-2687), never into the product's lock")
NO_INCUMBENT = "the {pack} pack has no incumbent: {said}"
SYMPY_NOT_WIRED_SAID = "SymPy is not wired (FU-604, FU-2688)"


class Refused(ValueError):
    pass


def table() -> Dict[str, Any]:
    return json.loads(CASES.read_text(encoding="utf-8"))


def packs() -> Dict[str, Any]:
    return table()["packs"]


def case(case_id: Any) -> Dict[str, Any]:
    for c in table()["cases"]:
        if c["id"] == case_id:
            return copy.deepcopy(c)
    raise Refused("an engine run names one of the cases in docs/SCIENCE_ENGINE_CASES.json")


def lock_state(lib: Optional[str]) -> Dict[str, Any]:
    """The primary's worker lock, read now: pinned | pending | none (no worker environment), with why."""
    if not lib:
        return {"state": "none", "said": SYMPY_NOT_WIRED_SAID}
    from agentic_core.lab import ext_runner
    try:
        head = ext_runner.lock(lib)
    except ext_runner.Refused as e:
        return {"state": "none", "said": str(e)}
    if head["status"] != "pinned":
        return {"state": "pending", "said": NOT_INSTALLED.format(lib=lib)}
    if not head.get("adapter"):
        return {"state": "pending", "said": f"locks/worker/{lib}.txt names no adapter, so nothing would answer"}
    return {"state": "pinned", "said": f"{lib} pinned in locks/worker/{lib}.txt, behind {head['adapter']}"}


def catalogue() -> List[Dict[str, Any]]:
    """Each pack with its engines' state read now, its incumbent and its named cases (what the page shows)."""
    t = table()
    out = []
    for pid, p in t["packs"].items():
        prim = p["primary"]
        st = lock_state(prim.get("worker"))
        if pid == "symbolic":
            st = {"state": "not_wired", "said": p["primary_not_wired"]}
        out.append({"pack": pid, "title": p["title"],
                    "primary": {"library": prim["library"], "state": st["state"], "said": st["said"]},
                    "incumbent": p["incumbent"], "incumbent_said": p["incumbent_said"],
                    "cases": [{k: c[k] for k in ("id", "title", "units", "assumptions", "limits")}
                              for c in t["cases"] if c["pack"] == pid]})
    return out


def check(req: Dict[str, Any]) -> Dict[str, Any]:
    """In the parent: the request names a pack's case and a role; the case's problem is read from the table into the
    request (the child computes only that). A primary whose lock is not pinned, and a pack with no incumbent asked
    for one, are refused here: nothing starts."""
    c = case(req.get("case"))
    if req.get("pack") not in (None, c["pack"]):
        raise Refused(f"the case {c['id']} is of the {c['pack']} pack")
    which = req.get("engine", "incumbent")
    if which not in ROLES:
        raise Refused("the engine is primary (the pack's library, in its worker environment) or incumbent")
    p = packs()[c["pack"]]
    if which == "primary":
        if c["pack"] == "symbolic":
            raise Refused(p["primary_not_wired"])
        st = lock_state(p["primary"]["worker"])
        if st["state"] != "pinned":
            raise Refused(st["said"])
    elif p["incumbent"] is None:
        raise Refused(NO_INCUMBENT.format(pack=c["pack"], said=p["incumbent_said"]))
    req.update(pack=c["pack"], engine=which, problem=copy.deepcopy(c["problem"]))
    return req


# ── the answer: the result with its assumptions, units and limits, and its check against the reference ─────────
def _close(a: Any, b: Any, tol: float) -> bool:
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(_close(x, y, tol) for x, y in zip(a, b))
    try:
        return abs(float(a) - float(b)) <= tol
    except (TypeError, ValueError):
        return a == b


def answer(case_id: str, which: str, engine: Dict[str, Any], result: Dict[str, Any]) -> Dict[str, Any]:
    c = case(case_id)
    ref = c["reference"]
    keys = [k for k in ref if k not in ("tolerance", "basis")]
    within = all(_close(result.get(k), ref[k], float(ref.get("tolerance") or 0)) for k in keys)
    return {"case": c["id"], "pack": c["pack"], "engine": {**engine, "role": which}, "result": result,
            "assumptions": c["assumptions"], "units": c["units"], "limits": c["limits"],
            "reference_check": {"within_tolerance": within, "tolerance": ref.get("tolerance"), "basis": ref["basis"],
                                "reference": {k: ref[k] for k in keys}, "computed": {k: result.get(k) for k in keys},
                                "said": ("within the case's tolerance of its reference" if within else
                                         "FAILED: outside the case's tolerance of its reference (both shown)")}}


# ── the incumbents, in runs.py's contained child only ─────────────────────────────────────────────────────────
def _linprog(pr: Dict[str, Any]) -> Dict[str, Any]:
    import scipy
    from scipy.optimize import linprog
    n = len(pr["variables"])
    rows = pr["constraints"]
    if not 0 < n <= MOST_LP or len(rows) > MOST_LP:
        raise Refused("a programme of at most 50 variables and 50 constraints")
    sign = -1.0 if pr.get("sense") == "max" else 1.0
    r = linprog([sign * float(v) for v in pr["objective"]], A_ub=[[float(x) for x in c["coefficients"]] for c in rows],
                b_ub=[float(c["at_most"]) for c in rows],
                bounds=[(float(lb), None) for lb in pr.get("lower_bounds") or [0] * n], method="highs")
    if r.status != 0:
        return {"engine": {"library": "scipy", "version": scipy.__version__, "call": "scipy.optimize.linprog"},
                "result": {"solver_status": f"not solved: {r.message}"}}
    return {"engine": {"library": "scipy", "version": scipy.__version__, "call": "scipy.optimize.linprog (highs)"},
            "result": {"x": [round(float(v), 9) for v in r.x], "objective": round(sign * float(r.fun), 9),
                       "solver_status": f"optimal: {r.message}"}}


def _symbolic(pr: Dict[str, Any]) -> Dict[str, Any]:
    from agentic_core.simulation import expr
    if pr.get("op") != "diff":
        raise Refused("the symbolic cases differentiate")
    tree = expr.parse(pr["expression"], pr.get("symbols") or [])
    out = expr.simplify(expr.differentiate(tree, pr["wrt"]))
    return {"engine": {"library": "the grammar's own algebra", "version": "agentic_core/simulation/expr.py",
                       "call": "expr.differentiate, expr.simplify"},
            "result": {"result": expr.text(out), "solver_status": "exact: symbolic steps on the grammar's trees"}}


def child_compute(req: Dict[str, Any]) -> Dict[str, Any]:
    """The incumbent computed in the child (its parent checked and screened the request)."""
    pr = req["problem"]
    got = _linprog(pr) if req["pack"] == "optimisation" else _symbolic(pr) if req["pack"] == "symbolic" else None
    if got is None:
        raise Refused(NO_INCUMBENT.format(pack=req["pack"], said="none"))
    return answer(req["case"], "incumbent", got["engine"], got["result"])


# ── the primaries, only through ext_runner (their own process, the network none) ──────────────────────────────
def worker_compute(req: Dict[str, Any], seconds: float) -> Dict[str, Any]:
    """{proc, got} in runs.py's shape from one ext_runner call to the pack's worker environment."""
    from agentic_core.lab import ext_runner
    lib = packs()[req["pack"]]["primary"]["worker"]
    got = ext_runner.run(lib, {"case": req["case"], "problem": req["problem"]}, seconds=float(seconds))
    proc = {"stopped": False, "timed_out": got.get("outcome") == "outcome_unknown" and "no answer within" in str(
        got.get("why") or ""), "exit": got.get("exit"), "limits": got.get("limits"), "stdout": "", "stderr": ""}
    if got.get("outcome") != "answered" or not isinstance(got.get("result"), dict):
        return {"proc": proc, "got": {"ok": False, "error": f"the worker did not answer: {got.get('why')}"}}
    res = got["result"]
    eng = {"library": lib, "version": str(res.get("library_version") or "not said"),
           "call": f"agentic_core/lab/ext_runner.py run('{lib}')", "network": got.get("network")}
    out = answer(req["case"], "primary", eng, {k: v for k, v in res.items() if k != "library_version"})
    return {"proc": proc, "got": {"ok": True, "outputs": out,
                                  "solver": {"name": eng["call"], "library": lib, "version": eng["version"]},
                                  "libraries": {lib: eng["version"]}}}
