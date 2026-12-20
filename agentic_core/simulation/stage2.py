"""W1925 (merged round G55; P6.14 clause 1) - THE STAGE-2 SIMULATION: ARITHMETIC OVER STATED ASSUMPTIONS, MODELLED.

A stage-2 model is DATA (never code): the assumptions a person states, each with its value and who or what stated it,
and the quantities worked out from them, each an expression in the one restricted grammar
(agentic_core/simulation/expr.py, seam 28: numbers, declared names, + - * / ** and a closed list of functions; never a
call, an attribute, a string or anything else). run(model) evaluates the quantities in their order (a quantity may use
the assumptions, the quantities before it, and `t` when the model has periods), then each assumption moved up and down
by the stated step one at a time (the sensitivity), then the model's own checks.

EVERY FIGURE IS LABELLED "modelled": it is what the stated assumptions give under the stated expressions, and nothing
else. It is not a measurement, an observation or a forecast of an outcome (P3.24's ruling stands): the record says so
in `basis`. A quantity that cannot be worked out (a division by zero, a number too large, a value that is not finite)
is reported as not computable with the reason, never estimated. An assumption with no statement of who or what stated
it is refused: an assumption nobody stated is not a stated assumption.

A MODEL NEVER COMMITS ANYTHING. run() writes nothing and changes nothing; its record carries `commits: "nothing"` and
`decided_by: "a person"`. The cascade's "model before commit" (agentic_core/cognitive/cascade_v16.py) and the twin
pre-validation of a HIGH change (agentic_core/api/change_control.py) show the modelled figures to the person who
decides; a check that holds in the model is not a pass of the change and is never read as one.
"""
from __future__ import annotations

import ast
import hashlib
import json
import math
import re
from typing import Any, Dict, List, Optional

from agentic_core.simulation import expr

LABEL = "modelled"
LEVEL = "executable model"
MAX_ASSUMPTIONS = 100
MAX_QUANTITIES = 100
MAX_PERIODS = 600
MAX_CHECKS = 50
#  review (G55): the work one run may ask for, bounded before anything is worked out - each expression's nodes, times
#  the periods, times the base run and the two moves of each assumption (the sensitivity). A request is answered on the
#  server's own time, so a model past this is refused, never run slowly
MAX_WORK = 2_000_000
DEFAULT_STEP = 10.0
COMMITS = "nothing"
DECIDED_BY = "a person"
BASIS = ("MODELLED: worked out by arithmetic from the assumptions stated here, under the expressions stated here. It "
         "is not a measurement, an observation or a forecast of an outcome, and it commits nothing: a person decides")
_NAME = re.compile(r"^[A-Za-z][A-Za-z0-9_]{0,63}$")
_RESERVED = {"t"} | set(expr.FUNCTIONS)


class Refused(ValueError):
    """The model is not run, with the reason; nothing was worked out."""


def _num(v: Any, where: str) -> float:
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(float(v)):
        raise Refused(f"{where} is not a finite number")
    return float(v)


def declare(model: Any) -> Dict[str, Any]:
    """The model read strictly, or Refused naming the first fault."""
    if not isinstance(model, dict):
        raise Refused("a stage-2 model is an object of assumptions and quantities")
    extra = set(model) - {"assumptions", "quantities", "periods", "checks", "step_percent", "title"}
    if extra:
        raise Refused(f"a stage-2 model holds no field named {sorted(extra)[0]!r}")
    a_in, q_in = model.get("assumptions"), model.get("quantities")
    if not isinstance(a_in, list) or not a_in or len(a_in) > MAX_ASSUMPTIONS:
        raise Refused(f"a stage-2 model states 1 to {MAX_ASSUMPTIONS} assumptions")
    if not isinstance(q_in, list) or not q_in or len(q_in) > MAX_QUANTITIES:
        raise Refused(f"a stage-2 model works out 1 to {MAX_QUANTITIES} quantities")
    seen: set = set()
    assumptions: List[Dict[str, Any]] = []
    for i, a in enumerate(a_in):
        if not isinstance(a, dict):
            raise Refused(f"assumption {i + 1} is not an object")
        name = str(a.get("name") or "")
        if not _NAME.match(name) or name in _RESERVED or name.startswith("__"):
            raise Refused(f"assumption {i + 1}'s name is not a plain name (letters, digits and _; not t or a "
                          f"function's name)")
        if name in seen:
            raise Refused(f"the name {name!r} is stated twice")
        stated = str(a.get("stated_by") or "").strip()
        if not stated:
            raise Refused(f"the assumption {name!r} says nothing of who or what stated it (stated_by): an assumption "
                          f"nobody stated is not run")
        seen.add(name)
        assumptions.append({"name": name, "value": _num(a.get("value"), f"the assumption {name!r}'s value"),
                            "unit": str(a.get("unit") or "")[:40], "stated_by": stated[:200]})
    periods = model.get("periods")
    if periods is not None:
        if isinstance(periods, bool) or not isinstance(periods, int) or not 1 <= periods <= MAX_PERIODS:
            raise Refused(f"periods is a whole number from 1 to {MAX_PERIODS}")
    quantities: List[Dict[str, Any]] = []
    for i, q in enumerate(q_in):
        if not isinstance(q, dict):
            raise Refused(f"quantity {i + 1} is not an object")
        name = str(q.get("name") or "")
        if not _NAME.match(name) or name in _RESERVED or name.startswith("__") or name in seen:
            raise Refused(f"quantity {i + 1}'s name is not a plain name, or is stated twice")
        allowed = seen | ({"t"} if periods else set())
        try:
            tree = expr.parse(q.get("expression"), names=allowed)
        except expr.GrammarError as e:
            raise Refused(f"the quantity {name!r}: {e}") from None
        seen.add(name)
        quantities.append({"name": name, "expression": expr.text(tree.body), "tree": tree,
                           "unit": str(q.get("unit") or "")[:40]})
    checks: List[Dict[str, Any]] = []
    for i, c in enumerate(model.get("checks") or []):
        if i >= MAX_CHECKS:
            raise Refused(f"a stage-2 model carries at most {MAX_CHECKS} checks")
        if not isinstance(c, dict) or c.get("quantity") not in {q["name"] for q in quantities}:
            raise Refused(f"check {i + 1} names no quantity of the model")
        bounds = {k: _num(c[k], f"check {i + 1}'s {k}") for k in ("at_least", "at_most") if k in c}
        if not bounds:
            raise Refused(f"check {i + 1} states at_least or at_most")
        checks.append({"quantity": c["quantity"], **bounds})
    nodes = sum(sum(1 for _ in ast.walk(q["tree"])) for q in quantities)
    work = nodes * (periods or 1) * (1 + 2 * len(assumptions))
    if work > MAX_WORK:
        raise Refused(f"the model asks for {work:,} steps of arithmetic (its expressions, periods and sensitivity), "
                      f"more than the {MAX_WORK:,} one run may take")
    step = _num(model.get("step_percent", DEFAULT_STEP), "step_percent")
    if not 0 < step <= 100:
        raise Refused("step_percent is above 0 and at most 100")
    return {"assumptions": assumptions, "quantities": quantities, "periods": periods, "checks": checks,
            "step_percent": step, "title": str(model.get("title") or "")[:200]}


def _evaluate(tree, values: Dict[str, float]) -> float:
    def binop(op, a, b, _n):
        if op == "Add":
            return a + b
        if op == "Sub":
            return a - b
        if op == "Mult":
            return a * b
        if op == "Div":
            return a / b
        if abs(b) > 1000 or (a == 0 and b < 0):
            raise OverflowError("a power out of range")
        return a ** b

    def func(f, a):
        return {"exp": math.exp, "log": math.log, "sqrt": math.sqrt, "sin": math.sin, "cos": math.cos,
                "tan": math.tan, "tanh": math.tanh, "abs": abs}[f](a)
    v = expr.walk(tree, number=float, name=lambda n: values[n], binop=binop,
                  unary=lambda op, a: -a if op == "USub" else a, func=func)
    if isinstance(v, complex) or not math.isfinite(float(v)):
        raise OverflowError("the value is not a finite number")
    return float(v)


def _work_out(m: Dict[str, Any], base: Dict[str, float]) -> Dict[str, Any]:
    """{name: value | [values by period] | {"not_computable": reason}}."""
    periods = m["periods"]
    out: Dict[str, Any] = {}
    series: Dict[str, List[Optional[float]]] = {}
    #  review 1 (G55): each period's values are built ONCE and each quantity's series added to them as it is worked out.
    #  Rebuilding them for every quantity and period cost (assumptions + quantities) per step, which MAX_WORK did not
    #  count: 100 assumptions, 100 one-name quantities and 33 periods (inside the bound) held a request for 6 s
    envs = [dict(base, **({"t": float(t)} if periods else {})) for t in range(periods or 1)]
    for q in m["quantities"]:
        vals: List[Optional[float]] = []
        why = None
        used = expr.names(q["tree"].body)
        for t in range(periods or 1):
            env = envs[t]
            if any(env.get(n) is None for n in used):
                why = "it uses a quantity that could not be worked out"
                break
            try:
                vals.append(_evaluate(q["tree"], env))
            except (ZeroDivisionError, OverflowError, ValueError) as e:
                why = f"{e.__class__.__name__}: {e}" if str(e) else e.__class__.__name__
                break
        if why:
            series[q["name"]] = [None] * (periods or 1)
            out[q["name"]] = {"not_computable": why}
        else:
            series[q["name"]] = vals
            out[q["name"]] = vals if periods else vals[0]
        for t, env in enumerate(envs):
            env[q["name"]] = series[q["name"]][t]
    return out


def _last(v: Any) -> Optional[float]:
    if isinstance(v, list):
        return v[-1] if v else None
    return v if isinstance(v, float) else None


def digest(model: Any) -> str:
    return hashlib.sha256(json.dumps(model, sort_keys=True, separators=(",", ":"), default=str)
                          .encode("utf-8")).hexdigest()


def run(model: Any) -> Dict[str, Any]:
    """The stage-2 record (module docstring), or Refused. Writes nothing; commits nothing."""
    m = declare(model)
    base = {a["name"]: a["value"] for a in m["assumptions"]}
    got = _work_out(m, base)
    figures = {q["name"]: {"value": got[q["name"]] if not isinstance(got[q["name"]], dict) else None,
                           **({"not_computable": got[q["name"]]["not_computable"]}
                              if isinstance(got[q["name"]], dict) else {}),
                           "unit": q["unit"], "expression": q["expression"], "label": LABEL}
               for q in m["quantities"]}
    step = m["step_percent"] / 100.0
    sensitivity = []
    for a in m["assumptions"]:
        row = {"assumption": a["name"], "step_percent": m["step_percent"], "label": LABEL, "effects": {}}
        for sign, key in ((-1, "down"), (1, "up")):
            moved = dict(base)
            moved[a["name"]] = a["value"] * (1 + sign * step)
            alt = _work_out(m, moved)
            for q in m["quantities"]:
                b0, b1 = _last(got[q["name"]]), _last(alt[q["name"]])
                row["effects"].setdefault(q["name"], {})[key] = (None if b0 is None or b1 is None
                                                                 else round(b1 - b0, 12))
        sensitivity.append(row)
    checks = []
    for c in m["checks"]:
        v = _last(got[c["quantity"]])
        holds = None if v is None else ((("at_least" not in c) or v >= c["at_least"])
                                        and (("at_most" not in c) or v <= c["at_most"]))
        checks.append({**c, "value": v, "holds_in_the_model": holds, "label": LABEL,
                       "said": ("not computable, so not checked" if holds is None else
                                "holds in the model" if holds else "does not hold in the model")})
    return {"label": LABEL, "level": LEVEL, "title": m["title"], "basis": BASIS,
            "assumptions": [{**a, "label": "stated"} for a in m["assumptions"]], "periods": m["periods"],
            "figures": figures, "sensitivity": sensitivity, "checks": checks, "commits": COMMITS,
            "decided_by": DECIDED_BY, "model_digest": digest(model)}


def summary(rec: Dict[str, Any]) -> str:
    """One plain paragraph of a record, every figure said as modelled (for a page or a Forge stage's text)."""
    parts = []
    for name, f in rec["figures"].items():
        v = f.get("value")
        shown = (f"not computable ({f['not_computable']})" if f.get("not_computable") else
                 f"{_last(v):.6g} at the last of {len(v)} periods" if isinstance(v, list) else f"{v:.6g}")
        parts.append(f"{name} = {shown}{(' ' + f['unit']) if f.get('unit') else ''} (modelled)")
    return ("Modelled from the stated assumptions (" + ", ".join(f"{a['name']} = {a['value']:g}"
                                                                  for a in rec["assumptions"]) + "): "
            + "; ".join(parts) + ". " + BASIS + ".")
