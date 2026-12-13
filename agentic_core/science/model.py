"""W2317 (merged round G05; P10.19 clauses 1-5) - THE MODELLING ENGINE: declared models, units, symbolic algebra, ODEs,
fitting and sensitivity. No code is run: a model is DATA, its equations are text in the restricted grammar
(agentic_core/simulation/expr.py), evaluated by a fold over the accepted tree (never eval, exec, lambdify or sympify).

A MODEL: {"name", "kind": "ode" | "algebraic", "independent": {"name", "unit"}, "variables": [{"name", "unit",
"initial" (ode)}], "parameters": [{"name", "value", "unit", "source"}], "equations": {variable: expression},
"illustrative": bool}. For an ODE each equation is d<variable>/d<independent>; for an algebraic model it is the
variable's value in terms of the independent and the parameters.

UNITS: Pint is not installed (requirements.txt is unchanged) and SymPy is a dependency the Owner ruled removed (FU-604),
so units are this module's closed SI table UNITS (each unit's factor to SI and its dimension); a unit is an expression
in the grammar over its names ("m/s**2", "1/s", "mol/L", "1" for none). Every quantity is
taken into one internal scale by its unit's factor in UNITS and reported back in its declared unit. THE DIMENSION
CHECK runs before anything is computed: a sum of different dimensions, a function of a dimensioned argument, a power
with a dimensioned or non-numeric exponent, or an equation whose dimension is not its variable's (per unit of the
independent, for an ODE) is refused, naming the equation.

NUMERIC: scipy.integrate.solve_ivp with the method, tolerances and step control given, and the solver's own status,
message and evaluation count reported. FITTING: scipy.optimize.least_squares, parameter intervals from the Jacobian
(t, n-p df). SENSITIVITY: one parameter at a time over its stated range. SYMBOLIC: differentiation, folding and a
linear solve on the grammar's trees (SYMBOLIC_LIMIT).
CLASSIFICATION on every run: "deterministic-numerical", "illustrative" (the model says so), or "validated" only when
compared within tolerance with a benchmark recorded in docs/SCIENCE_MODEL_BENCHMARKS.json; never "AI", never a
forecast. A model's declared names pass the hazard screen first (hazard.screen, surface model_request): held while the
screen is not configured.
"""
from __future__ import annotations

import json
import math
import pathlib
import re
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

from agentic_core.simulation import expr

ROOT = pathlib.Path(__file__).resolve().parents[2]
BENCHMARKS = ROOT / "docs" / "SCIENCE_MODEL_BENCHMARKS.json"
_L, _T, _M, _N, _TH, _I, _J = ("length", "time", "mass", "amount_of_substance", "temperature", "current",
                               "luminous_intensity")
#  the closed unit table: each unit's factor to its SI base units and its dimension (exponents of the seven SI bases)
UNITS = {"m": (1.0, {_L: 1}), "km": (1e3, {_L: 1}), "cm": (1e-2, {_L: 1}), "mm": (1e-3, {_L: 1}),
         "s": (1.0, {_T: 1}), "min": (60.0, {_T: 1}), "h": (3600.0, {_T: 1}), "day": (86400.0, {_T: 1}),
         "kg": (1.0, {_M: 1}), "g": (1e-3, {_M: 1}), "mg": (1e-6, {_M: 1}), "mol": (1.0, {_N: 1}),
         "K": (1.0, {_TH: 1}), "A": (1.0, {_I: 1}), "cd": (1.0, {_J: 1}), "N": (1.0, {_M: 1, _L: 1, _T: -2}),
         "J": (1.0, {_M: 1, _L: 2, _T: -2}), "W": (1.0, {_M: 1, _L: 2, _T: -3}), "Pa": (1.0, {_M: 1, _L: -1, _T: -2}),
         "Hz": (1.0, {_T: -1}), "L": (1e-3, {_L: 3}), "V": (1.0, {_M: 1, _L: 2, _T: -3, _I: -1}),
         "C": (1.0, {_I: 1, _T: 1}), "rad": (1.0, {})}
METHODS = ("RK45", "RK23", "DOP853", "Radau", "BDF", "LSODA")
CLASSES = ("deterministic-numerical", "illustrative", "validated")
_NAME = re.compile(r"[A-Za-z][A-Za-z0-9]{0,31}")


class Refused(ValueError):
    pass


# ── units and dimensions ──────────────────────────────────────────────────────────────────────────────────────────
def _base(unit_name: str) -> Tuple[float, Dict[str, float]]:
    scale, dims = UNITS[unit_name]
    return scale, {k: float(v) for k, v in dims.items()}


def _mul(a: Dict[str, float], b: Dict[str, float], s: float = 1.0) -> Dict[str, float]:
    out = dict(a)
    for k, v in b.items():
        out[k] = out.get(k, 0.0) + s * v
        if abs(out[k]) < 1e-12:
            del out[k]
    return out


def unit(text: Any) -> Tuple[float, Dict[str, float]]:
    """(scale, dimension) of a unit expression in the grammar over UNITS."""
    if text in (None, "", "1"):
        return 1.0, {}
    tree = expr.parse(str(text), UNITS.keys())

    def binop(op, a, b, node):
        if op == "Mult":
            return a[0] * b[0], _mul(a[1], b[1])
        if op == "Div":
            return a[0] / b[0], _mul(a[1], b[1], -1)
        if op == "Pow":
            if b[1] or not isinstance(node.right, (expr.ast.Constant, expr.ast.UnaryOp)):
                raise Refused(f"the unit {text} raises to a non-number")
            return a[0] ** b[0], {k: v * b[0] for k, v in a[1].items()}
        raise Refused(f"the unit {text} adds or subtracts units")
    try:
        got = expr.walk(tree, number=lambda v: (float(v), {}), name=_base, binop=binop,
                        unary=lambda op, a: (-a[0], a[1]) if op == "USub" else a,
                        func=lambda f, a: (_ for _ in ()).throw(Refused(f"the unit {text} applies {f}")))
    except expr.GrammarError as g:
        raise Refused(f"the unit {text}: {g}") from None
    except (ZeroDivisionError, OverflowError, ValueError, TypeError):       # review 1 (G05): "m/0", "m**1e300"
        raise Refused(f"the unit {text} has no finite scale") from None
    #  review 1 (G05): a unit's scale is a finite positive number, and each exponent a finite one
    if not (isinstance(got[0], float) and math.isfinite(got[0]) and got[0] > 0) or \
            not all(math.isfinite(v) and abs(v) <= 12 for v in got[1].values()):
        raise Refused(f"the unit {text} has no finite positive scale, or a power of a base unit beyond 12")
    return got


def _same(a: Dict[str, float], b: Dict[str, float]) -> bool:
    return _mul(a, b, -1) == {}


def _say_dim(d: Dict[str, float]) -> str:
    return " ".join(f"{k}^{v:g}" for k, v in sorted(d.items())) or "dimensionless"


def dimension_of(text: str, dims: Dict[str, Dict[str, float]]) -> Dict[str, float]:
    tree = expr.parse(text, dims.keys())

    def number(v):
        return ("num", float(v), {})

    def name(n):
        return ("sym", None, dims[n])

    def binop(op, a, b, node):
        if op in ("Add", "Sub"):
            if not _same(a[2], b[2]):
                raise Refused(f"in {text}: a sum of {_say_dim(a[2])} and {_say_dim(b[2])}")
            return ("sym", None, a[2])
        if op == "Mult":
            return ("sym", None, _mul(a[2], b[2]))
        if op == "Div":
            return ("sym", None, _mul(a[2], b[2], -1))
        if b[2]:
            raise Refused(f"in {text}: an exponent with a dimension ({_say_dim(b[2])})")
        if a[2] and b[0] != "num":
            raise Refused(f"in {text}: a dimensioned quantity raised to a symbol")
        return ("sym", None, {k: v * (b[1] if b[0] == "num" else 1) for k, v in a[2].items()})

    def unary(op, a):
        return ("num", -a[1], a[2]) if a[0] == "num" and op == "USub" else a

    def func(f, a):
        if f == "abs":
            return ("sym", None, a[2])
        if f == "sqrt":
            return ("sym", None, {k: v / 2 for k, v in a[2].items()})
        if a[2]:
            raise Refused(f"in {text}: {f} of a quantity with a dimension ({_say_dim(a[2])})")
        return ("sym", None, {})
    return expr.walk(tree, number=number, name=name, binop=binop, unary=unary, func=func)[2]


# ── declaring a model ─────────────────────────────────────────────────────────────────────────────────────────────
def declare(m: Dict[str, Any]) -> Dict[str, Any]:
    """The model checked as data: names, units, grammar and dimensions. Refused before anything runs."""
    if not isinstance(m, dict) or m.get("kind") not in ("ode", "algebraic"):
        raise Refused("a model is {name, kind: ode | algebraic, independent, variables, parameters, equations}")
    ind = m.get("independent") or {}
    names = [ind.get("name")] + [v.get("name") for v in m.get("variables") or []] + \
        [p.get("name") for p in m.get("parameters") or []]
    for n in names:
        if not isinstance(n, str) or not _NAME.fullmatch(n) or n in expr.FUNCTIONS:
            raise Refused(f"the name {n!r} is not 1-32 letters and digits starting with a letter, or is reserved")
    if len(set(names)) != len(names):
        raise Refused("a name is declared twice")
    eqs = m.get("equations") or {}
    vars_ = [v["name"] for v in m["variables"]]
    if set(eqs) != set(vars_):
        raise Refused("each variable has exactly one equation")
    dims, scale = {}, {}
    dims[ind["name"]] = unit(ind.get("unit"))[1]
    scale[ind["name"]] = unit(ind.get("unit"))[0]
    for v in m["variables"]:
        scale[v["name"]], dims[v["name"]] = unit(v.get("unit"))
        if m["kind"] == "ode" and not isinstance(v.get("initial"), (int, float)):
            raise Refused(f"the variable {v['name']} has no initial value")
    for p in m.get("parameters") or []:
        scale[p["name"]], dims[p["name"]] = unit(p.get("unit"))
        if not isinstance(p.get("value"), (int, float)) or not math.isfinite(p["value"]):
            raise Refused(f"the parameter {p['name']} has no numeric value")
        if not isinstance(p.get("source"), str) or not p["source"].strip():
            raise Refused(f"the parameter {p['name']} names no source (say \"assumed\" if it is)")
    trees = {}
    for v in vars_:
        try:
            trees[v] = expr.parse(eqs[v], dims.keys())
        except expr.GrammarError as g:
            raise Refused(f"the equation for {v}: {g}") from None
        got = dimension_of(eqs[v], dims)
        want = _mul(dims[v], dims[ind["name"]], -1) if m["kind"] == "ode" else dims[v]
        if not _same(got, want):
            raise Refused(f"unit mismatch in the equation for {v}: it gives {_say_dim(got)}, and "
                          f"{'d' + v + '/d' + ind['name'] if m['kind'] == 'ode' else v} is {_say_dim(want)}")
    return {"model": m, "dims": dims, "scale": scale, "trees": trees}


def _screen(m: Dict[str, Any]) -> Dict[str, Any]:
    from agentic_core.science import hazard
    words = [m.get("name"), m.get("description")] + [x.get("name") for x in m.get("variables") or []] + \
        [x.get("name") for x in m.get("parameters") or []] + [x.get("source") for x in m.get("parameters") or []]
    got = hazard.screen(words, "model_request")
    if got["outcome"] != "not_refused":
        raise Refused(got["said"])
    return got


_NP = {"exp": np.exp, "log": np.log, "sqrt": np.sqrt, "sin": np.sin, "cos": np.cos, "tan": np.tan, "tanh": np.tanh,
       "abs": np.abs}
_OPS = {"Add": lambda a, b: a + b, "Sub": lambda a, b: a - b, "Mult": lambda a, b: a * b, "Div": lambda a, b: a / b,
        "Pow": lambda a, b: a ** b}


def evaluate(tree, values: Dict[str, Any]) -> Any:
    """The numeric value of an accepted tree (a fold; nothing is compiled or run). Review 1 (G05): every number is a
    float64, so a division by zero, an overflow or a log of a non-positive value gives inf or nan (which the callers
    say) and never raises mid-run; a value that is not finite is reported as such, never as a result."""
    with np.errstate(all="ignore"):
        return expr.walk(tree, number=np.float64, name=lambda n: np.asarray(values[n], dtype=float),
                         binop=lambda op, a, b, _n: _OPS[op](a, b),
                         unary=lambda op, a: -a if op == "USub" else a, func=lambda f, a: _NP[f](a))


NOT_FINITE = ("the result holds values that are not finite numbers (a division by zero, an overflow, or a log or "
              "square root of a value outside its domain): those values are shown as null and nothing is validated")


def _finite_series(series: Dict[str, List[Any]]) -> Tuple[Dict[str, List[Any]], bool]:
    out, ok = {}, True
    for k, vals in series.items():
        row = []
        for v in vals:
            if isinstance(v, (int, float)) and math.isfinite(v):
                row.append(v)
            else:
                row.append(None)
                ok = False
        out[k] = row
    return out, ok


def _benchmark(bid: Optional[str]) -> Optional[Dict[str, Any]]:
    if not bid:
        return None
    try:
        rows = json.loads(BENCHMARKS.read_text(encoding="utf-8"))["benchmarks"]
    except Exception:                                   # noqa: BLE001
        return None
    return next((b for b in rows if b.get("id") == bid), None)


def _is_benchmark_run(m: Dict[str, Any], t_span: List[float], b: Dict[str, Any]) -> bool:
    """Whether `m` over `t_span` is the benchmark's own model and span (names, units, values and equations; a
    parameter's source and the model's name aside)."""
    def canon(x: Dict[str, Any]) -> Any:
        try:
            return {"kind": x["kind"], "independent": dict(x["independent"]),
                    "variables": sorted((v["name"], v.get("unit") or "1", float(v.get("initial", 0.0)))
                                        for v in x["variables"]),
                    "parameters": sorted((q["name"], q.get("unit") or "1", float(q["value"]))
                                         for q in x.get("parameters") or []),
                    "equations": {k: str(e).replace(" ", "") for k, e in dict(x["equations"]).items()}}
        except (KeyError, TypeError, ValueError):
            return None
    want = b.get("model")
    try:
        span_ok = [float(t_span[0]), float(t_span[1])] == [float(v) for v in b.get("t_span") or []]
    except (TypeError, ValueError, IndexError):
        span_ok = False
    return bool(want) and span_ok and canon(m) is not None and canon(m) == canon(want)


def run(m: Dict[str, Any], t_span: List[float], *, points: int = 51, method: str = "RK45", rtol: float = 1e-6,
        atol: float = 1e-9, max_step: Optional[float] = None, benchmark: Optional[str] = None) -> Dict[str, Any]:
    """An ODE model integrated, or an algebraic one evaluated, over t_span (in the independent's unit)."""
    _screen(m)
    return _compute(m, t_span, points=points, method=method, rtol=rtol, atol=atol, max_step=max_step,
                    benchmark=benchmark)


def _compute(m: Dict[str, Any], t_span: List[float], *, points: int = 51, method: str = "RK45", rtol: float = 1e-6,
             atol: float = 1e-9, max_step: Optional[float] = None, benchmark: Optional[str] = None) -> Dict[str, Any]:
    """W2318 (G15) - run()'s computation after its screen. Called only by run() and by the contained child of
    agentic_core/science/runs.py, whose parent screened the same model's words with _screen before starting it (the
    child's data root is fresh and empty, so it could not read the pattern file)."""
    d = declare(m)
    if method not in METHODS:
        raise Refused(f"the method is one of {', '.join(METHODS)}")
    #  review 1 (G05): the span, the points and the tolerances are finite numbers in range before anything runs
    try:
        t0, t1 = (float(t_span[0]), float(t_span[1]))
    except (TypeError, ValueError, IndexError, KeyError):
        raise Refused("the span is two numbers") from None
    if len(t_span) != 2 or not (math.isfinite(t0) and math.isfinite(t1)) or t0 == t1:
        raise Refused("the span is two different finite numbers")
    if not isinstance(points, int) or isinstance(points, bool) or not 2 <= points <= 100_001:
        raise Refused("points is a whole number from 2 to 100001")
    for nm, tol in (("rtol", rtol), ("atol", atol)) + ((("max_step", max_step),) if max_step is not None else ()):
        if not isinstance(tol, (int, float)) or isinstance(tol, bool) or not math.isfinite(tol) or tol <= 0:
            raise Refused(f"{nm} is a positive finite number")
    ind = m["independent"]["name"]
    s = d["scale"]
    params = {p["name"]: p["value"] * s[p["name"]] for p in m.get("parameters") or []}
    t = np.linspace(t_span[0], t_span[1], points) * s[ind]
    vars_ = [v["name"] for v in m["variables"]]
    solver: Dict[str, Any] = {}
    if m["kind"] == "ode":
        from scipy.integrate import solve_ivp

        def rhs(tt, y):
            vals = {**params, ind: tt, **dict(zip(vars_, y))}
            return [float(evaluate(d["trees"][v], vals)) for v in vars_]
        y0 = [v["initial"] * s[v["name"]] for v in m["variables"]]
        kw = {"max_step": max_step * s[ind]} if max_step else {}
        sol = solve_ivp(rhs, (t[0], t[-1]), y0, method=method, t_eval=t, rtol=rtol, atol=atol, **kw)
        solver = {"name": "scipy.integrate.solve_ivp", "method": method, "rtol": rtol, "atol": atol,
                  "max_step": max_step, "status": int(sol.status), "message": str(sol.message),
                  "success": bool(sol.success), "nfev": int(sol.nfev)}
        series = {v: (sol.y[i] / s[v]).tolist() for i, v in enumerate(vars_)} if sol.success else {}
        times = (sol.t / s[ind]).tolist()
    else:
        vals = {**params, ind: t}
        series = {v: (np.broadcast_to(evaluate(d["trees"][v], vals), t.shape) / s[v]).tolist() for v in vars_}
        times = (t / s[ind]).tolist()
        solver = {"name": "direct evaluation of the declared expressions", "status": 0, "success": True,
                  "message": "evaluated"}
    series, finite = _finite_series(series)
    if not finite:
        solver = dict(solver, success=False, message=f"{solver.get('message')}; {NOT_FINITE}", not_finite=True)
    cls, compared = ("illustrative" if m.get("illustrative") else "deterministic-numerical"), None
    b = _benchmark(benchmark)
    if benchmark and b is None:
        compared = {"benchmark": benchmark, "said": "no recorded benchmark of that id: not validated"}
    elif b and series and not finite:
        compared = {"benchmark": benchmark, "said": "not compared: " + NOT_FINITE}
    elif b and b.get("variable") not in series:
        compared = {"benchmark": benchmark, "said": "the benchmark's variable is not this model's: not validated"}
    elif b and not _is_benchmark_run(m, t_span, b):
        #  review 2 (G05): a benchmark validates the engine on ITS model over ITS span; another model that comes near
        #  its solution (a constant over a short span, the analytic answer typed as an algebraic model, other units)
        #  is not validated by it
        compared = {"benchmark": benchmark, "said": "this run is not the benchmark's declared model over its span: "
                                                    "not compared, not validated"}
    elif b and series:
        an = expr.parse(b["analytic"], [ind])
        want = np.asarray(evaluate(an, {ind: np.asarray(times)}), dtype=float)
        got = np.asarray(series[b["variable"]])
        err = float(np.max(np.abs(got - want)))
        ok = math.isfinite(err) and err <= float(b["tolerance"])
        compared = {"benchmark": benchmark, "max_abs_error": err, "tolerance": b["tolerance"], "within": ok}
        if ok and not m.get("illustrative"):
            cls = "validated"
    return {"model": m.get("name"), "kind": m["kind"], "classification": cls, "solver": solver, "times": times,
            "series": series, "units": {v["name"]: v.get("unit") or "1" for v in m["variables"]},
            "compared": compared, "not": "not a forecast of any outcome"}


SYMBOLIC_LIMIT = ("symbolic steps on the grammar's own trees: differentiation by the standard rules, constant folding "
                  "and the identities with 0 and 1, and a solve only where the equation is linear in the unknown. Not a "
                  "computer-algebra system: SymPy is a dependency the Owner ruled removed (FU-604; FU-2522). The "
                  "identities x*0 = 0, 0/x = 0 and x**0 = 1 assume x is a finite number, and a quotient holds only where "
                  "its denominator is not zero")


def symbolic(m: Dict[str, Any], op: str, variable: str, wrt: Optional[str] = None) -> Dict[str, Any]:
    """simplify (folding only), diff (with respect to a declared name) or solve (<variable> = expr for wrt, linear
    only), on the grammar's trees (agentic_core/simulation/expr.py)."""
    _screen(m)
    d = declare(m)
    if variable not in d["trees"]:
        raise Refused(f"{variable} is not a declared variable")
    tree = d["trees"][variable]
    try:
        if op == "simplify":
            out = expr.simplify(tree)
        elif op == "diff":
            if wrt not in d["dims"]:
                raise Refused("diff names a declared symbol")
            out = expr.differentiate(tree, wrt)
        elif op == "solve":
            if m["kind"] != "algebraic" or wrt not in d["dims"]:
                raise Refused("solve is for an algebraic model's equation, for a declared symbol")
            out = expr.solve_linear(tree, variable, wrt)
            #  review 1 (G05): the solve divides by the slope, which can be zero for some values (or always, where
            #  folding does not see it, as a - a): the condition is said with the answer, never left out
            condition = f"holds only where {expr.text(expr.differentiate(tree, wrt))} is not zero"
        else:
            raise Refused("simplify, diff or solve")
    except expr.GrammarError as g:
        raise Refused(str(g)) from None
    out_ = {"op": op, "variable": variable, "wrt": wrt, "result": expr.text(out), "limit": SYMBOLIC_LIMIT}
    if op == "solve":
        out_["condition"] = condition
    return out_


def fit(m: Dict[str, Any], data: Dict[str, Any], variable: str, free: List[str], level: float = 0.95) -> Dict[str, Any]:
    """Least squares of an algebraic model's variable on data {origin, columns: {<independent>: [...], <variable>:
    [...]}} over the free parameters (start: their declared values). Intervals: t with n-p df from the Jacobian."""
    from scipy import optimize, stats as st
    from agentic_core.science import stats as sstats
    _screen(m)
    d = declare(m)
    if m["kind"] != "algebraic":
        raise Refused("fitting here is for an algebraic model")
    sstats.accept(data)
    ind = m["independent"]["name"]
    if variable not in d["trees"] or ind not in data["columns"] or variable not in data["columns"]:
        raise Refused(f"the data has a column for {ind} and one for the declared variable {variable}")
    x = sstats._nums(data["columns"][ind], ind)          # review 1 (G05): numbers, each finite
    y = sstats._nums(data["columns"][variable], variable)
    pars = {p["name"]: p for p in m["parameters"]}
    if not free or any(f not in pars for f in free) or len(x) != len(y) or len(x) <= len(free):
        raise Refused("free parameters are declared ones, with more data points than parameters")

    def resid(theta):
        vals = {n: p["value"] for n, p in pars.items()}
        vals.update(dict(zip(free, theta)))
        vals[ind] = x
        return np.broadcast_to(evaluate(d["trees"][variable], vals), x.shape) - y
    try:
        r = optimize.least_squares(resid, [pars[f]["value"] for f in free], method="lm", xtol=1e-14, ftol=1e-14)
    except ValueError as exc:                           # review 1 (G05): residuals not finite at the start
        raise Refused(f"the fit cannot start: {exc}") from None
    dof = len(x) - len(free)
    s2 = float(np.sum(r.fun ** 2) / dof)
    try:
        cov = np.linalg.inv(r.jac.T @ r.jac) * s2
        with np.errstate(all="ignore"):
            se = np.sqrt(np.diag(cov))
    except np.linalg.LinAlgError:
        se = np.full(len(free), np.nan)
    q = st.t.ppf(0.5 + level / 2, dof)
    #  review 1 (G05): an estimate the optimiser did not reach, or one whose standard error is not a finite number
    #  (the Jacobian singular: the parameter is not identified by these data), carries no interval and says why
    converged = bool(r.success) and bool(np.all(np.isfinite(r.x))) and math.isfinite(s2)
    params = {}
    for f, v, e in zip(free, r.x, se):
        if converged and math.isfinite(float(e)) and float(e) >= 0:
            params[f] = {"estimate": float(v), "se": float(e), "low": float(v - q * e), "high": float(v + q * e),
                         "level": level}
        else:
            params[f] = {"estimate": float(v) if math.isfinite(float(v)) else None, "se": None, "low": None,
                         "high": None, "level": level,
                         "said": ("no interval: the fit did not converge" if not converged else
                                  "no interval: this parameter is not identified by these data (singular Jacobian)")}
    return {"method": "scipy.optimize.least_squares (lm)", "status": int(r.status), "message": str(r.message),
            "converged": converged, "parameters": params,
            "residual_ss": float(np.sum(r.fun ** 2)), "n": int(len(x)), "classification": "deterministic-numerical"}


def sensitivity(m: Dict[str, Any], t_span: List[float], ranges: Dict[str, List[float]], variable: str,
                steps: int = 5, **solver: Any) -> Dict[str, Any]:
    """One at a time: each parameter over [low, high] in `steps`, the others at their declared values; the variable's
    final value for each."""
    base = {p["name"]: p["value"] for p in m["parameters"]}
    out = {}
    for name, (lo, hi) in ranges.items():
        if name not in base:
            raise Refused(f"{name} is not a declared parameter")
        rows = []
        for val in np.linspace(lo, hi, steps):
            mm = json.loads(json.dumps(m))
            for p in mm["parameters"]:
                if p["name"] == name:
                    p["value"] = float(val)
            r = run(mm, t_span, **solver)
            rows.append({"value": float(val), "final": r["series"][variable][-1] if r["series"] else None,
                         "solver_status": r["solver"]["status"]})
        finals = [r["final"] for r in rows if r["final"] is not None]
        out[name] = {"range": [lo, hi], "runs": rows, "span": (max(finals) - min(finals)) if finals else None}
    return {"method": "one-at-a-time", "variable": variable, "parameters": out,
            "classification": "deterministic-numerical"}
