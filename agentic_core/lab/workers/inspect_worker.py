"""W3013 (OS-04b, P15.15; merged round G98) - THE EVALUATION HARNESS'S ADAPTER (Inspect AI), loaded by file path only by
agentic_core/lab/_ext_child.py in the library's own worker environment (locks/worker/inspect_ai.txt, pending until the
Owner installs and pins it), under the sandbox block with the network none. It is never imported by the product (the
worker-only finder refuses `inspect_ai`), and the product's lock and image never hold it.

handle({op: "judge", file}) reads the samples the parent (agentic_core/lab/harness.py) wrote into this process's own
work folder: each {id, checks, state}, where state is an end state ALREADY RECORDED by the platform (the native floor's
or a local slot's, or a reviewer's kept flags) and checks are the fixed conditions the parent wrote for it. The task's
solver replays the recorded state as the sample's answer, so NO MODEL IS ASKED anything here: the library is named its
own mock model, which the solver never calls. The scorer reads the checks (holds, below: the standard library only).
The answer is one verdict per sample (pass or fail), the library's version, and nothing else: no figure is computed over
the samples here, and nothing is recommended.

THE LIBRARY'S CALLS BELOW ARE WRITTEN FROM MEMORY and have never been run against the library itself (its environment
is pending); the first run is the Owner's, at a Sitting. The standard library only at module level."""

import json
import os
import re

NAME = re.compile(r"^samples\.json$")
MOST_SAMPLES = 500
MISSING = object()


# ── the checks: conditions over one recorded end state ──────────────────────────────────────────────────────────
def at(doc, path):
    """The value at a path of keys, or MISSING."""
    for k in path:
        if not isinstance(doc, dict) or k not in doc:
            return MISSING
        doc = doc[k]
    return doc


def _one(check, doc, root):
    if "any" in check:
        return any(all(_one(c, doc, root) for c in alt) for alt in check["any"])
    v = at(doc, check["at"])
    op, want = check["op"], check.get("value")
    if op == "is":                              # a type is part of the value: 1 is not True
        return v is not MISSING and type(v) is type(want) and v == want
    if op == "is_not":
        return v is MISSING or not (type(v) is type(want) and v == want)
    if op == "given":                           # present and not empty
        return v is not MISSING and bool(v) and bool(str(v).strip())
    if op == "absent":
        return v is MISSING or not v
    if op == "number":
        return isinstance(v, (int, float)) and not isinstance(v, bool)
    if op == "same_as":                         # the value at another path of the whole state
        other = at(root, want)
        return v is not MISSING and other is not MISSING and v is not None and v == other
    if op == "differs_from":                    # the value at another path of the same object
        other = at(doc, want)
        return v is not MISSING and other is not MISSING and v != other
    if op == "holds_text_at":                   # a text holding, exactly, the text at another path of the whole state
        other = at(root, want)
        return isinstance(other, str) and bool(other) and isinstance(v, str) and other in v
    if op == "matches":
        return isinstance(v, str) and re.search(want, v) is not None
    if op == "lists":                           # a list holding a value
        return isinstance(v, list) and want in v
    if op == "at_least":
        return isinstance(v, list) and len(v) >= want
    if op == "every":
        return isinstance(v, list) and all(isinstance(x, dict) and all(_one(c, x, root) for c in want) for x in v)
    if op == "some":
        return isinstance(v, list) and any(isinstance(x, dict) and all(_one(c, x, root) for c in want) for x in v)
    if op == "none":
        return v is MISSING or not v or (isinstance(v, list) and not any(
            isinstance(x, dict) and all(_one(c, x, root) for c in want) for x in v))
    raise ValueError("a check names an operation this adapter does not have")


def holds(checks, state):
    """Whether every check holds. No check at all is no verdict: refused, never a pass."""
    if not isinstance(checks, list) or not checks:
        raise ValueError("a sample carries at least one check")
    return all(_one(c, state, state) for c in checks)


# ── the process's one request ───────────────────────────────────────────────────────────────────────────────────
def _samples(name):
    if not isinstance(name, str) or not NAME.match(name):
        raise ValueError("the samples are the file the parent wrote in the work folder")
    path = os.path.join(os.getcwd(), name)
    if not os.path.isfile(path) or os.path.islink(path):
        raise ValueError("the samples are not in the work folder")
    with open(path, "rb") as f:
        doc = json.loads(f.read().decode("utf-8"))
    if not isinstance(doc, list) or not 0 < len(doc) <= MOST_SAMPLES:
        raise ValueError("between 1 and 500 samples")
    ids = [s.get("id") for s in doc if isinstance(s, dict) and set(s) == {"id", "checks", "state"}]
    if len(ids) != len(doc) or len(set(ids)) != len(ids) or not all(isinstance(i, str) and i for i in ids):
        raise ValueError("a sample is {id, checks, state}, each id once")
    return doc


def handle(request):
    if (os.environ.get("WS_SANDBOX_NET") or "") != "none" or os.environ.get("WS_EXT_LIB") != "inspect_ai":
        raise RuntimeError("this adapter runs only in its own worker process, started by ext_runner")
    if request.get("op") != "judge":
        raise ValueError("the one operation is judge")
    samples = _samples(request.get("file"))
    import inspect_ai
    from inspect_ai import Task, eval as run_task
    from inspect_ai.dataset import MemoryDataset, Sample
    from inspect_ai.model import ModelOutput
    from inspect_ai.scorer import CORRECT, INCORRECT, Score, accuracy, scorer
    from inspect_ai.solver import solver

    @solver
    def recorded_state():
        async def solve(state, generate):           # generate is never called: no model is asked
            state.output = ModelOutput.from_content("mockllm/model", json.dumps(state.metadata["state"]))
            return state
        return solve

    @scorer(metrics=[accuracy()])
    def fixed_checks():
        async def judge(state, target):
            ok = holds(state.metadata["checks"], json.loads(state.output.completion))
            return Score(value=CORRECT if ok else INCORRECT)
        return judge

    task = Task(dataset=MemoryDataset([Sample(input=s["id"], id=s["id"], metadata={"checks": s["checks"],
                                                                                  "state": s["state"]})
                                       for s in samples]),
                solver=recorded_state(), scorer=fixed_checks())
    log = run_task(task, model="mockllm/model", display="none", log_dir=os.path.join(os.getcwd(), "logs"))[0]
    if log.status != "success":
        raise RuntimeError("the library's own run did not succeed")
    out = []
    for s in log.samples or []:
        value = (s.scores or {})["fixed_checks"].value
        if value not in (CORRECT, INCORRECT):
            raise ValueError("a verdict that is neither pass nor fail")
        out.append({"id": str(s.id), "verdict": "pass" if value == CORRECT else "fail"})
    return {"verdicts": out, "library_version": str(inspect_ai.__version__)}
