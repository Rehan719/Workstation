"""W3014 (OS-05, P15.16; merged round G40) - THE OR-TOOLS ADAPTER: the optimisation pack's primary engine, loaded by
file path only by agentic_core/lab/_ext_child.py in OR-Tools' own worker environment (locks/worker/ortools.txt), under
the sandbox block with the network none. It is never imported by the product (the worker-only finder refuses
`ortools`), and the product's lock and image never hold OR-Tools.

handle({case, problem}) solves one named linear programme of docs/SCIENCE_ENGINE_CASES.json (the parent read it from
that table) with OR-Tools' linear solver GLOP, and answers the values, the objective, the solver's status and
OR-Tools' version. The standard library only at module level."""

MOST_LP = 50


def handle(request):
    pr = request.get("problem") or {}
    names = [str(v) for v in pr.get("variables") or []]
    rows = pr.get("constraints") or []
    if not 0 < len(names) <= MOST_LP or len(rows) > MOST_LP:
        raise ValueError("a programme of at most 50 variables and 50 constraints")
    import ortools
    from ortools.linear_solver import pywraplp
    solver = pywraplp.Solver.CreateSolver("GLOP")
    if solver is None:
        raise RuntimeError("GLOP is not available in this OR-Tools")
    lows = pr.get("lower_bounds") or [0] * len(names)
    xs = [solver.NumVar(float(lo), solver.infinity(), n) for n, lo in zip(names, lows)]
    for c in rows:
        solver.Add(sum(float(a) * x for a, x in zip(c["coefficients"], xs)) <= float(c["at_most"]))
    obj = sum(float(a) * x for a, x in zip(pr["objective"], xs))
    solver.Maximize(obj) if pr.get("sense") == "max" else solver.Minimize(obj)
    status = solver.Solve()
    if status != pywraplp.Solver.OPTIMAL:
        return {"solver_status": f"not solved: status {status}", "library_version": ortools.__version__}
    return {"x": [round(x.solution_value(), 9) for x in xs], "objective": round(solver.Objective().Value(), 9),
            "solver_status": "optimal (GLOP)", "library_version": ortools.__version__}
