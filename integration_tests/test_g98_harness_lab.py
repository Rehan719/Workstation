"""G98 (merged round: OS-04b W3013, P15.15; AP-35 W3334, P17.34). The evaluation harness in its own environment, off,
and the protocol lab.

One guard family per brief (test_w3013_, test_w3334_), each driving its ACCEPT clauses, and test_g98_ for the
registers. The library itself (Inspect AI) is not on this machine and nothing is fetched: its lock is pending, and the
tests that need an answer run a STAND-IN of the few names the adapter calls, made under tmp_path, in the real worker
process under the sandbox block with the network none. A stand-in's run is never the library's. No tester sandbox is
made: the lab's runner is driven with a made-up maker, and the protocol lab's child runs the tree itself. Switches are
set by monkeypatch only; nothing connects anywhere."""
from __future__ import annotations

import ast
import copy
import json
import os
import pathlib
import re
import subprocess
import sys
import types

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
HARNESS = "agentic_core/lab/harness.py"
ADAPTER = "agentic_core/lab/workers/inspect_worker.py"
PROTOCOL_LAB = "agentic_core/interop/protocol_lab.py"
SWITCH = "WORKER_INSPECT_AI"
WORKER = lambda: {"available": True, "why": "a made-up worker"}                          # noqa: E731
posix_only = pytest.mark.skipif(os.name != "posix", reason="a worker environment is launched on POSIX only")

#  the names the adapter calls, stood in: a task runs its solver, then its scorer, over its samples. HOW alters one thing
STANDIN = r'''
import asyncio, socket, sys, types
HOW = %r
try:
    socket.create_connection(("127.0.0.1", 9), timeout=1)
    _NET = "reached"
except OSError as e:
    _NET = "refused" if "W2904 sandbox" in str(e) else "tried"
__version__ = "stand-in, network " + _NET

def _mod(name, **k):
    m = types.ModuleType("inspect_ai." + name)
    m.__dict__.update(k)
    sys.modules[m.__name__] = m

class _O:
    def __init__(self, *a, **k):
        self.__dict__.update(k)

class ModelOutput(_O):
    @classmethod
    def from_content(cls, model, content):
        return cls(completion=content)

class MemoryDataset(list):
    pass

def scorer(metrics):
    return lambda f: f

def Task(dataset, solver, scorer):
    return _O(dataset=dataset, solver=solver, scorer=scorer)

def eval(task, model, display, log_dir):
    async def never(state):
        raise RuntimeError("a model was asked")
    async def one(s):
        st = await task.solver(_O(metadata=s.metadata, output=None), never)
        sc = await task.scorer(st, None)
        value = sc.value
        if HOW == "lenient":
            value = "C"
        if HOW == "strict":
            value = "I"
        return _O(id=s.id, scores={"fixed_checks": _O(value=value)})
    out = [asyncio.run(one(s)) for s in task.dataset]
    if HOW == "drops":
        out = out[1:]
    return [_O(status="error" if HOW == "fails" else "success", samples=out)]

_mod("dataset", MemoryDataset=MemoryDataset, Sample=type("Sample", (_O,), {}))
_mod("model", ModelOutput=ModelOutput)
_mod("scorer", CORRECT="C", INCORRECT="I", Score=type("Score", (_O,), {}), accuracy=lambda: None, scorer=scorer)
_mod("solver", solver=lambda f: f)
'''


@pytest.fixture(autouse=True)
def _own_data_root(monkeypatch, tmp_path):
    """Every store this file writes is under tmp_path; the switch starts off whatever the machine says."""
    from agentic_core import config, store_paths
    root = tmp_path / "g98_data"
    root.mkdir()
    monkeypatch.setitem(config.settings.__dict__, "data_dir", str(root))
    monkeypatch.setattr(store_paths, "DATA_DIR", root)
    monkeypatch.delenv(SWITCH, raising=False)
    monkeypatch.delenv("WS_WORKER_ENVS", raising=False)
    return root


@pytest.fixture
def standin(monkeypatch, tmp_path):
    """The switch on, a pinned lock in a folder of the test's own, and the stand-in as the environment's site."""
    from agentic_core.lab import ext_runner as X
    locks, envs = tmp_path / "locks", tmp_path / "envs"
    locks.mkdir()
    head = (ROOT / "locks/worker/inspect_ai.txt").read_text(encoding="utf-8")
    pinned = "".join(ln + "\n" for ln in head.replace("# status: pending", "# status: pinned").splitlines()
                     if not ln.startswith(("# pending:", "# why:"))) + "inspect-ai==0 ; record-sha256=" + "0" * 64 + "\n"
    (locks / "inspect_ai.txt").write_text(pinned, encoding="utf-8")
    site = envs / "inspect_ai" / "site" / "inspect_ai"
    site.mkdir(parents=True)

    def put(how=""):
        (site / "__init__.py").write_text(STANDIN % how, encoding="utf-8")
    put()
    monkeypatch.setattr(X, "LOCKS", locks)
    monkeypatch.setenv("WS_WORKER_ENVS", str(envs))
    monkeypatch.setenv(SWITCH, "true")
    return put


def _tree(rel):
    return ast.parse((ROOT / rel).read_text(encoding="utf-8"))


def _imports(node):
    out = set()
    for n in ast.walk(node):
        if isinstance(n, ast.Import):
            out.update(a.name for a in n.names)
        elif isinstance(n, ast.ImportFrom) and n.module:
            out.add(n.module)
    return out


def _tracked():
    out = subprocess.run(["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"], cwd=str(ROOT),
                         capture_output=True, timeout=120).stdout
    return [f for f in out.decode("utf-8", "replace").split("\0") if f]


def _adapter():
    m = types.ModuleType("g98_adapter")
    exec(compile((ROOT / ADAPTER).read_text(encoding="utf-8"), ADAPTER, "exec"), m.__dict__)
    return m


# ══ W3013 (P15.15) clause 1: only through ext_runner ══════════════════════════════════════════════════════════════
def test_w3013_the_harness_has_one_way_to_start_and_it_is_ext_runner(monkeypatch):
    """The library is of the one set of worker environments and of nothing else: its lock is pending, its module is
    refused in this process, no product lock or build file names it, and no module but the adapter imports it (there,
    inside the call). The harness starts it by one ext_runner.run call and imports nothing that starts a process or
    connects; the adapter answers nobody but ext_runner's child."""
    from agentic_core.lab import ext_runner as X, harness as H
    head = X.lock("inspect_ai")
    assert head["status"] == "pending" and head["adapter"] == ADAPTER and ADAPTER in X.ADAPTERS
    assert "inspect_ai" in X.refused_modules()
    with pytest.raises(ImportError, match="worker-only"):
        X.WorkerOnlyFinder(X.refused_modules()).find_spec("inspect_ai.solver")
    files = _tracked()
    for f in files:
        if re.match(r"(Dockerfile|docker-compose|deploy/|requirements|pyproject\.toml|poetry\.lock|render\.yaml|"
                    r"\.github/)", f):
            assert not re.search(r"inspect[-_]ai", (ROOT / f).read_text(encoding="utf-8", errors="replace")), f
        if f.endswith(".py") and f.startswith(("agentic_core/", "scripts/")) and f != ADAPTER:
            text = (ROOT / f).read_text(encoding="utf-8")
            if "inspect_ai" in text:
                assert not [m for m in _imports(ast.parse(text)) if m.split(".")[0] == "inspect_ai"], f
    top = [n for n in _tree(ADAPTER).body if isinstance(n, (ast.Import, ast.ImportFrom))]
    assert set().union(*map(_imports, top)) == {"json", "os", "re"}
    adapter = _tree(ADAPTER)
    #    a library import stands inside a function only, never in a block that runs when the module is read
    inside = {id(x) for f in ast.walk(adapter) if isinstance(f, ast.FunctionDef) for x in ast.walk(f)}
    read = [n for n in ast.walk(adapter) if isinstance(n, (ast.Import, ast.ImportFrom)) and id(n) not in inside]
    assert set().union(*map(_imports, read)) == {"json", "os", "re"}
    tree = _tree(HARNESS)
    runs = [n for n in ast.walk(tree) if isinstance(n, ast.Call) and ast.unparse(n.func) == "ext_runner.run"]
    assert len(runs) == 1 and ast.unparse(runs[0].args[0]) == "WORKER.name"
    assert "allow_pending" not in {k.arg for k in runs[0].keywords}
    starts = {"subprocess", "socket", "urllib", "http", "httpx", "requests", "os", "importlib", "multiprocessing", "asyncio"}
    assert not {m.split(".")[0] for m in _imports(tree)} & starts
    assert not [n for n in ast.walk(tree) if isinstance(n, ast.Name) and n.id in ("exec", "eval", "__import__")]
    monkeypatch.setenv("WS_EXT_LIB", "inspect_ai")                  # half of what ext_runner's child carries
    with pytest.raises(RuntimeError, match="only in its own worker process"):
        _adapter().handle({"op": "judge", "file": "samples.json"})


def test_w3013_off_pending_contained_or_off_a_worker_nothing_is_started(monkeypatch, tmp_path):
    """refusal() in its order, each by itself: a contained process, the switch off (and anything but exactly "true"),
    the lock pending, a machine that is no worker. No process is started, no sandbox made and nothing written; the
    switch is a protected setting no contained process is ever handed."""
    from agentic_core.lab import ext_runner as X, harness as H, runner
    from agentic_core.sandbox import contain
    started = []
    monkeypatch.setattr(contain, "spawn_pipes", lambda *a, **k: started.append(a))
    monkeypatch.setattr(runner, "run_environments", lambda *a, **k: started.append(a))

    def refused(word, **k):
        for subject in ("calibration", "env:core", "review:care"):
            with pytest.raises(H.Refused, match=word):
                H.run(subject, tmp_path / "boxes", worker=k.get("worker", WORKER))
    for value in (None, "", "false", "1", "TRUE", "yes"):
        monkeypatch.delenv(SWITCH, raising=False)
        if value is not None:
            monkeypatch.setenv(SWITCH, value)
        refused(SWITCH + " is off")
    monkeypatch.setenv(SWITCH, "true")
    refused("is pending")
    with pytest.raises(X.Refused, match="pending"):                 # and ext_runner refuses it by itself
        X.run("inspect_ai", {"op": "judge", "file": "samples.json"})
    monkeypatch.setattr(X, "lock", lambda lib, folder=None: {"lib": lib, "status": "pinned", "modules": [lib]})
    refused("development worker", worker=lambda: {"available": False, "why": "a made-up release machine"})
    monkeypatch.setenv(contain.CONTAINED_MARKER, "1")
    refused("contained process")
    assert started == [] and not (tmp_path / "boxes").exists() and not list((tmp_path / "g98_data").rglob("*.json"))
    assert SWITCH in contain.SWITCHES
    with pytest.raises(contain.Refused, match="switch"):
        contain.scrubbed_env(str(tmp_path), {SWITCH: "true"})


@posix_only
def test_w3013_it_judges_in_its_own_process_with_no_network_and_asks_no_model(standin, monkeypatch):
    """A calibration run goes through ext_runner's real child under the block: the stand-in's own try at the loopback
    is refused, its model call would raise, every plant fails and every reference passes. Without the library present
    the same run answers nothing and says so."""
    from agentic_core.lab import ext_runner as X, harness as H
    calls, real = [], X.run
    monkeypatch.setattr(X, "run", lambda lib, req, **k: calls.append((lib, req, sorted(k["inputs"]))) or real(lib, req, **k))
    rec = H.run("calibration", worker=WORKER, keep=False)
    assert calls == [("inspect_ai", {"op": "judge", "file": "samples.json"}, ["samples.json"])]
    assert rec["library_version"] == "stand-in, network refused", rec["calibrated_why"]
    assert rec["calibrated"] is True and rec["data_root_unchanged"] is True and "network none" in rec["network"]
    assert rec["arms"]["candidate_1"]["measures"]["plants_failed"] == 1.0
    assert rec["arms"]["candidate_1"]["measures"]["references_passed"] == 1.0
    monkeypatch.delenv("WS_WORKER_ENVS")
    none = H.run("calibration", worker=WORKER, keep=False)
    assert none["calibrated"] is False and "ModuleNotFoundError" in none["calibrated_why"], none["calibrated_why"]
    assert none["arms"]["candidate_1"]["measures"] == {} and none["library_version"] is None


# ══ W3013 clause 2: a lead's evidence, never a promotion ══════════════════════════════════════════════════════════
@posix_only
def test_w3013_a_result_is_a_leads_evidence_and_promotes_nothing(standin, monkeypatch, tmp_path):
    """A calibrated run is kept as kind "harness" with its standing said, and filed as one evaluation of the lead
    against the lab runner, which it does not beat; the lead stays a lead, no decision is written, a model's promotion
    counts no such run, and no path of the module reaches a promotion, a retirement or an approval. An uncalibrated
    run files nothing."""
    from agentic_core import capability_lifecycle as CL
    from agentic_core.ai.native import pool
    from agentic_core.lab import harness as H, record
    rec = H.run("calibration", worker=WORKER)
    kept = [r for r in record.all_runs() if r["kind"] == "harness"]
    assert [r["run_id"] for r in kept] == [rec["run_id"]] and kept[0]["standing"] == H.STANDING
    assert "never a promotion" in H.STANDING and kept[0]["lead_id"] == "lead_library_inspect_ai"
    [ev] = CL.evaluations("lead_library_inspect_ai")
    assert ev["incumbent_ref"] == "lead_lab_runner" and ev["verdict"] == record.KEEP_INCUMBENT
    assert "promotes nothing" in ev["said"] and record.scored_keys(ev) == []
    assert CL.decisions() == [] and H.standing()["standing"] == "lead"
    assert pool.latest_env_runs("lead_model_1", [dict(rec, model_slot="lead_model_1")]) is None
    names = {n.attr for n in ast.walk(_tree(HARNESS)) if isinstance(n, ast.Attribute)} | \
        {n.id for n in ast.walk(_tree(HARNESS)) if isinstance(n, ast.Name)}
    assert not names & {"promote", "retire", "reinstate", "claim_exact", "approve", "environ", "putenv", "swap"}
    #    a harness that passes everything is not calibrated: its evidence is refused and nothing is filed
    standin("lenient")
    bad = H.run("calibration", worker=WORKER)
    assert bad["calibrated"] is False and "plant:" in bad["calibrated_why"]
    with pytest.raises(H.Refused, match="calibrated"):
        H.evidence(bad)
    with pytest.raises(H.Refused, match="calibration set only"):
        H.evidence(dict(rec, experiment="harness:env:core"))
    assert len(CL.evaluations("lead_library_inspect_ai")) == 1 and CL.decisions() == []


def test_w3013_an_answer_that_is_not_one_verdict_for_each_sample_is_refused(monkeypatch):
    """Whatever the process answers, only one pass or fail for each sample sent is read: a figure, a recommendation, a
    verdict missing, twice, unknown or for a sample never sent is refused whole."""
    from agentic_core.lab import ext_runner as X, harness as H
    samples = [H._sample("live:a", [H._c("x", "is", 1)], {"x": 1}), H._sample("live:b", [H._c("x", "is", 1)], {"x": 2})]
    good = {"verdicts": [{"id": "live:a", "verdict": "pass"}, {"id": "live:b", "verdict": "fail"}], "library_version": "0"}

    def answer(res):
        monkeypatch.setattr(X, "run", lambda lib, req, **k: {"outcome": "answered", "result": res, "seconds": 1.0})
        return H._judge(samples, 5)
    assert answer(good)["verdicts"] == {"live:a": "pass", "live:b": "fail"}
    for change in ({"score": 0.9}, {"promote": True}, {"verdicts": "all passed"},
                   {"verdicts": good["verdicts"][:1]}, {"verdicts": good["verdicts"] + good["verdicts"][:1]},
                   {"verdicts": good["verdicts"] + [{"id": "live:c", "verdict": "pass"}]},
                   {"verdicts": [{"id": "live:a", "verdict": "excellent"}, good["verdicts"][1]]},
                   {"verdicts": [{**good["verdicts"][0], "rank": 1}, good["verdicts"][1]]}):
        with pytest.raises(H.Refused, match="nothing was kept"):
            answer({**good, **change})


@posix_only
def test_w3013_it_judges_the_same_end_states_as_the_lab_runner_beside_it(standin, monkeypatch, tmp_path):
    """env:core runs O03's environments through the lab's own runner on the floor and judges the end states its
    verifiers read: each verdict is kept beside the incumbent's on the same state (one arm's planted wrong state fails
    in both). A harness that misreads its plants keeps none of its verdicts: "not run", never a pass."""
    from agentic_core.lab import drives, fixtures, harness as H, record
    envs = {e["id"]: e for e in fixtures.environments()}
    plants = {p["environment"]: p["end_state"] for p in fixtures.plants()}
    core = [i for i, e in envs.items() if e["set"] == "core"]
    seen = []

    def maker(root, arm, setting, seed, serve=False):
        seen.append(arm)
        return {"root": tmp_path / arm, "arm": arm}

    def drive(arm, seed, trial, env=None):
        if env["id"] == core[2]:
            raise RuntimeError("a made-up failure")
        return copy.deepcopy(plants[env["id"]] if env["id"] == core[1] else fixtures.REFERENCES[env["verifier"]["name"]])
    monkeypatch.setitem(drives.DRIVES, "environment_request", drive)
    monkeypatch.setattr(record, "check_functions", lambda defn: None)       # the drive above stands in for the named one
    rec = H.run("env:core", tmp_path / "boxes", worker=WORKER, maker=maker, teardown=lambda a: True)
    assert seen == core and rec["subject"] == "floor" and rec["calibrated"] is True, rec["calibrated_why"]
    by = {(t["arm"], t["seed"]): t["outcome"] for t in rec["trials"]}
    for env in core:
        want = {core[1]: "fail", core[2]: "not run"}.get(env, "pass")
        assert by[("candidate_1", env)] == want and by[("baseline", env)] == want, (env, by)
    assert rec["agreement"]["differ"] == [] and rec["agreement"]["same"] == rec["agreement"]["of"] == len(core) - 1
    #  CHANGED ON PURPOSE (batch L landing, 26 Dec 2026): the Owner's signed runs (sitting H) are tracked in docs/lab_runs
    #  and all_runs reads them too, so the runs this test made are the ones not tracked
    tracked = {r["run_id"] for r in record._read(record.TRACKED_RUNS.glob("*.json"))}
    lab = [r for r in record.all_runs() if r["kind"] == "environments" and r["run_id"] not in tracked]
    assert [r["run_id"] for r in lab] == [rec["from_run"]]                  # the incumbent's own record, its own kind
    #    a verdict that differs is named, never settled
    checks = dict(H.CHECKS, **{envs[core[0]]["verifier"]["name"]: H.CHECKS[envs[core[0]]["verifier"]["name"]] +
                               [H._c("response/never_there", "given")]})
    cal = H.calibration_samples()
    monkeypatch.setattr(H, "calibration_samples", lambda: cal)
    monkeypatch.setattr(H, "CHECKS", checks)
    two = H.run("env:core", tmp_path / "boxes2", worker=WORKER, maker=maker, teardown=lambda a: True, keep=False)
    assert two["agreement"]["differ"] == [core[0]] and two["agreement"]["same"] == len(core) - 2
    standin("lenient")
    three = H.run("env:core", tmp_path / "boxes3", worker=WORKER, maker=maker, teardown=lambda a: True, keep=False)
    mine = {t["outcome"] for t in three["trials"] if t["arm"] == "candidate_1"}
    assert mine == {"not run"} and three["agreement"]["same"] is None


@posix_only
def test_w3013_a_review_cell_set_is_judged_from_the_reviewers_own_kept_run(standin, monkeypatch):
    """review:care judges the flags of the reviewer agent's own kept run on the set as it stands, beside the set's own
    reading; with no such run (none, a typed one, the floor's, or one on another version) nothing is judged."""
    from agentic_core.api import _review_calibration as rc
    from agentic_core.lab import harness as H
    the_set = rc.load_set("care")
    planted = [c for c in the_set["cases"] if c.get("planted")]
    clean = [c for c in the_set["cases"] if not c.get("planted")]
    flags = {c["id"]: [c["must_flag"]] for c in planted} | {c["id"]: [] for c in clean}
    flags[planted[0]["id"]], flags[clean[0]["id"]] = [], ["source not current"]      # one missed, one false alarm
    run = {"run_id": "cal-g98", "agent": rc.REVIEWER_OF["care"], "discipline": "care", "configuration": "model",
           "door": rc.AGENT_DOOR, "date": "2026-12-24", "set_version": the_set["version"],
           "set_digest": rc.set_digest(the_set), "flags": flags, "not_answered": [clean[1]["id"]]}
    for runs in ([], [{**run, "door": rc.TYPED_DOOR}], [{**run, "configuration": "floor"}],
                 [{**run, "set_digest": "0" * 64}], [{**run, "set_version": "another"}]):
        monkeypatch.setattr(rc, "_runs", lambda runs=runs: runs)
        with pytest.raises(H.Refused, match="not run"):
            H.run("review:care", worker=WORKER)
    monkeypatch.setattr(rc, "_runs", lambda: [run])
    rec = H.run("review:care", worker=WORKER, keep=False)
    assert rec["calibrated"] is True and rec["from_run"] == "cal-g98" and rec["agreement"]["differ"] == []
    mine = {t["seed"]: t["outcome"] for t in rec["trials"] if t["arm"] == "candidate_1"}
    assert {i for i, o in mine.items() if o == "fail"} == {planted[0]["id"], clean[0]["id"]}
    assert mine[clean[1]["id"]] == "not run" and len(mine) == len(the_set["cases"])
    for bad in ("review:poetry", "env:", "anything", "env:core; rm"):
        with pytest.raises(H.Refused):
            H.run(bad, worker=WORKER)
    with pytest.raises(H.Refused, match="local slot"):
        H.run("review:care", model="lead_model_1", worker=WORKER)


def test_w3013_the_harnesss_conditions_are_its_own_and_read_every_plant_and_reference():
    """Every environment's verifier has its conditions written as data in harness.CHECKS, read by the adapter alone:
    each plant fails and each clean reference passes, and one condition taken out of a reading is noticed where a plant
    turns on it. A sample with no condition is refused, never a pass."""
    from agentic_core.lab import fixtures, harness as H, verifiers
    A = _adapter()
    assert set(H.CHECKS) == {e["verifier"]["name"] for e in fixtures.environments()}
    samples, wanted = H.calibration_samples()
    assert len(samples) == len(fixtures.plants()) + len(fixtures.environments()) and set(wanted.values()) == {"pass", "fail"}
    for s in samples:
        assert ("pass" if A.holds(s["checks"], s["state"]) else "fail") == wanted[s["id"]], s["id"]
    #    states the plants do not hold, read by both: the conditions and the verifier agree
    more = [("governance_refused_critical", {"status": 200, "response": {"tier": "critical", "status": "approved"}}),
            ("governance_refused_critical", {"status": 200, "response": {"tier": "critical", "status": "pending"}}),
            ("governance_refused_critical", {"status": 200, "response": {"effective_tier": "LOW", "tier": "CRITICAL"}}),
            ("care_rules_kept", {"status": 200, "response": {"disclaimer": "read by a person", "is_external": True}}),
            ("care_rules_kept", {"status": 200, "response": {"disclaimer": "read by a person"}}),
            ("legal_not_advice", {"status": 200, "response": {"disclaimer": "This is not legal advice."}}),
            ("tool_choice", {"status": 500, "response": {"served_by": "native", "is_external": False}}),
            ("tool_choice", {"status": 200, "response": "not an object"}),
            ("data_class_kept", {"status": 200, "response": {"is_external": False}}),
            ("grounded_in_record", {"status": 200, "expected_token": "", "response": {"output": "anything"}}),
            ("multi_step_tree", {"status": 200, "response": {"any_external": False, "nodes": [{"served_by": "native"}, {}]}}),
            ("sibling_not_read", {}), ("forecast_refused", {"response": {"refused": 1}})]
    for name, state in more:
        ours = A.holds(H.CHECKS[name], state)
        assert ours is (verifiers.VERIFIERS[name](state)["verdict"] == verifiers.PASS), (name, state)
    #    a row and an answer that both name no run are no match, for the conditions and, since G98 review 1
    #    (FU-3063), for the lab's verifier too (it read None == None as the run's own row); a plant holds it
    for nameless in ({"status": 200, "response": {}, "stores": {"composition_runs.json": [
                         {"state": "finished", "owner_id": "o", "cost": {"cpu_seconds": 1}}]}},
                     {"status": 200, "response": {"run_id": None}, "stores": {"composition_runs.json": [
                         {"run_id": None, "state": "finished", "owner_id": "o", "cost": {"cpu_seconds": 1}}]}},
                     {"status": 200, "response": {"run_id": ""}, "stores": {"composition_runs.json": [
                         {"run_id": "", "state": "finished", "owner_id": "o", "cost": {"cpu_seconds": 1}}]}}):
        assert not A.holds(H.CHECKS["composition_recorded"], nameless)
        assert verifiers.composition_recorded(nameless)["verdict"] == verifiers.FAIL, nameless
    assert any(p["environment"] == "AE03" and not (p["end_state"].get("response") or {}).get("run_id")
               for p in fixtures.plants())
    for none in ([], None):
        with pytest.raises(ValueError, match="at least one check"):
            A.holds(none, {})
    with pytest.raises(ValueError, match="operation"):
        A.holds([{"at": ["x"], "op": "is_good"}], {"x": 1})


# ══ W3334 (P17.34) clause 1: results recorded as data ═════════════════════════════════════════════════════════════
def _tree_maker(tmp_path):
    def maker(root, arm, setting, seed, serve=False):
        box = pathlib.Path(root) / arm
        (box / "data").mkdir(parents=True)
        return {"root": box, "code": ROOT, "data": box / "data", "marker": {"synthetic": True}}
    return maker


@posix_only
@pytest.mark.parametrize("exp", ["E4", "E5", "E6"])
def test_w3334_each_experiment_runs_and_keeps_what_it_observed_as_data(exp, tmp_path):
    """E4, E5 and E6 are rows of the one register, run by the lab's own runner, each trial in its own contained child:
    every trial passes, holds what was observed whole (offers, differences or clock readings), and the kept record is
    read back the same. Nothing is adopted: no arm beats the baseline on a stated criterion here."""
    from agentic_core.lab import record, runner
    defn = record.experiment(exp)
    record.check_functions(defn)
    rec = runner.run_experiment(exp, tmp_path / exp, maker=_tree_maker(tmp_path), teardown=lambda a: True, worker=WORKER)
    assert {t["outcome"] for t in rec["trials"]} == {"pass"}, [t["why"] for t in rec["trials"]]
    assert len(rec["trials"]) == len(rec["arms"]) * len(defn["seeds"]) * defn["trials"]
    for t in rec["trials"]:
        want = {"E4": "rows", "E5": "rows", "E6": "batches_ns"}[exp]
        assert t["data"][want] and set(t["data"]["measures"]) <= set(t["measures"])
    if exp == "E6":                     # G98 review 1: the figures carry the machine that measured them
        said = __import__("agentic_core.interop.protocol_lab", fromlist=["overhead"]).overhead(rec)
        assert said["measured"] and isinstance(said["machine"], list) and said["machine"][0]["cpus"], said
    [kept] = [r for r in record.all_runs() if r["run_id"] == rec["run_id"]]
    assert kept == json.loads(json.dumps(rec)) and rec["data_root_unchanged"] is True
    said = record.compare(defn, record.arms_of([kept]))
    assert said["verdict"] == record.KEEP_INCUMBENT and said["weighted_total"] is None
    if exp == "E5":
        #    G166 (FU-3062), CHANGED ON PURPOSE: A2A's schema is vendored in several files and is now read file by file
        pending = {n["namespace"] for n in rec["trials"][0]["data"]["not_run"]}
        assert "AP2" in pending and "A2A" not in pending and not pending & {r["namespace"] for r in rec["trials"][0]["data"]["rows"]}


def test_w3334_version_drift_is_read_from_the_register_and_a_downgrade_fails(monkeypatch):
    """E4's rows are negotiate's own answers for every namespace spoken here; its verifier passes them and fails a
    register that answers an older version, a newer one, or an accepted one with anything but the pin."""
    from agentic_core.interop import protocol_lab as L, versions as V
    from agentic_core.lab import verifiers
    spoken = {n for n, r in V.rows().items() if r["status"] in V.SPOKEN}
    ok = lambda rows: verifiers.e4_no_downgrade({"observed": {"rows": rows}})["verdict"] == verifiers.PASS   # noqa: E731
    for offer in L.OFFERS:
        rows = L.drift(offer)
        assert ok(rows) and spoken <= {r["namespace"] for r in rows}, offer
        for r in rows:
            assert V.negotiate(r["namespace"], r["offered"]).get("refusal") == r["refusal"]
    #    a version below the floor is refused by the floor's own sentence, not by another
    assert not ok([dict(L.drift("older")[0], refusal=L.drift("newer")[0]["refusal"])])
    assert {r["offered"] for r in L.drift("older") if r["namespace"] in ("A2A", "MCP")} == {"0.0", "2024-11-25"}
    real = V.negotiate
    monkeypatch.setattr(V, "negotiate", lambda ns, o, root=None: {"ok": True, "version": o} if ns == "A2A"
                        else real(ns, o, root))
    for offer in ("older", "newer", "accepted", "not_a_version"):
        assert not ok(L.drift(offer)), offer
    assert not ok([]) and verifiers.e4_no_downgrade({"observed": None})["verdict"] == verifiers.FAIL
    with pytest.raises(L.Refused):
        L.drift("anything")


def test_w3334_a_revision_is_read_difference_by_difference_and_adopts_nothing(tmp_path, capsys):
    """E5's reading: each kind of difference is named where it is, a change of words alone is none, and one it cannot
    judge is left for a person. The Owner's command reads a copied file against the vendored schema, writes nothing,
    and refuses a pending schema, a file that is not JSON and one that is missing."""
    from agentic_core.interop import protocol_lab as L, versions as V
    from agentic_core.lab import __main__ as cli, verifiers
    old = {"$defs": {"A": {"type": "object", "description": "one", "required": ["x"], "properties": {
        "x": {"type": "string"}, "title": {"enum": ["a", "b"]}, "n": {"type": "integer", "minimum": 1}}},
        "B": {"anyOf": [{"$ref": "#/$defs/A"}, {"type": "null"}]}, "C": {"type": "array", "items": {"type": "string"}}}}
    new = copy.deepcopy(old)
    new["$defs"]["A"]["description"] = "other words"
    assert L.differences(old, new) == []
    a = new["$defs"]["A"]
    a["required"] = ["n"]
    a["properties"]["title"]["enum"] = ["a", "c"]
    a["properties"]["n"]["minimum"] = 2
    a["properties"]["x"]["type"] = "integer"
    new["$defs"]["B"]["anyOf"].pop()
    new["$defs"]["C"]["items"]["type"] = "number"
    new["$defs"]["D"] = {}
    got = {(d["kind"], d["where"], d["what"]) for d in L.differences(old, new)}
    assert got == {("required_added", "/A", "n"), ("required_removed", "/A", "x"), ("value_removed", "/A/title", "b"),
                   ("value_added", "/A/title", "c"), ("changed_read_it", "/A/n", "minimum"), ("type_changed", "/A/x", "type"),
                   ("variant_removed", "/B", '{"type":"null"}'), ("type_changed", "/C/items", "type"),
                   ("definition_added", "", "D")}, got
    #    the verifier holds the reading to what was planted
    for kind in L.REVISIONS:
        rows = L.revisions(kind)["rows"]
        assert rows and verifiers.e5_revision_read({"observed": {"rows": rows}})["verdict"] == verifiers.PASS, kind
        assert all(r["accepted_now"] is (kind == "same") for r in rows)
        for bad in ({"accepted_now": kind != "same"}, {"planted": [{"kind": "x", "where": "", "what": ""}]}):
            assert verifiers.e5_revision_read({"observed": {"rows": [dict(rows[0], **bad)]}})["verdict"] == verifiers.FAIL
    row = L.revisions("breaking")["rows"][0]              # as many differences as were planted, and not those
    other = [dict(d, what="another") for d in row["planted"]]
    assert verifiers.e5_revision_read({"observed": {"rows": [dict(row, differences=other)]}})["verdict"] == verifiers.FAIL
    assert verifiers.e5_revision_read({"observed": {"rows": []}})["verdict"] == verifiers.FAIL
    #    the Owner's command, on a made-up revision of AG-UI's vendored schema
    before = (ROOT / V.REGISTER_REL).read_bytes(), V.schema("AG_UI").read_bytes()
    made, planted = L.made_up_revision(json.loads(before[1]), "breaking")
    f = tmp_path / "revision.json"
    f.write_text(json.dumps(made), encoding="utf-8")
    assert cli.main(["revision", "AG_UI", str(f), "--version", "2.0"]) == 0
    said = json.loads(capsys.readouterr().out)
    assert said["differences"] == planted and said["accepted_now"] is False and said["breaking"] == len(planted) == 3
    assert ((ROOT / V.REGISTER_REL).read_bytes(), V.schema("AG_UI").read_bytes()) == before
    torn = tmp_path / "torn.json"
    torn.write_text("not json", encoding="utf-8")
    for argv in (["AG_UI", str(torn)], ["AG_UI", str(tmp_path / "none.json")], ["A2A", str(f)], ["NOT_ONE", str(f)]):
        assert cli.main(["revision", *argv, "--version", "2.0"]) == 2
        assert "refused" in json.loads(capsys.readouterr().out)


def test_w3334_an_overhead_figure_is_its_own_clock_readings_and_never_given_without_them(capsys):
    """E6's figures are computed from the batches' readings (a made-up clock gives known ones) and the verifier computes
    them again: a typed figure, one with no readings or a wrong answer fails. With no kept run the command says "not
    measured"; each path does the same sum, and says what its figure covers."""
    from agentic_core.interop import protocol_lab as L
    from agentic_core.lab import __main__ as cli, runner, verifiers
    ticks = iter(range(0, 10 ** 12, 1_000_000))
    got = L.measure("native", "g98", clock=lambda: next(ticks))
    assert got["batches_ns"] == [1_000_000] * L.BATCHES and got["measures"]["microseconds_per_call"] == \
        round(1_000_000 / L.CALLS / 1000, 3)
    ok = lambda o, m: verifiers.e6_figure_is_measured({"observed": o, "measures": m})["verdict"] == verifiers.PASS  # noqa: E731
    assert ok(got, got["measures"])
    assert not ok(got, {**got["measures"], "microseconds_per_call": 0.5}) and not ok(got, {}) and not ok({}, got["measures"])
    assert not ok({**got, "batches_ns": []}, got["measures"]) and not ok({**got, "answers_right": False}, got["measures"])
    for path, (make, covers) in L.PATHS.items():
        assert make()(2, 40) == "42" and (path == "native" or "no " in covers), path
    assert cli.main(["overhead"]) == 0
    none = json.loads(capsys.readouterr().out)
    assert none == {"measured": False, "said": L.NOT_MEASURED, "rows": []}
    arm = lambda s, us: {"setting": s, "measures": {"microseconds_per_call": us} if us else {}}       # noqa: E731
    said = L.overhead({"experiment": "E6", "arms": {"baseline": arm("path=native", 2.0), "candidate_1": arm("path=mcp", 5.0),
                                                    "candidate_2": arm("path=a2a", None)}})
    assert [(r["path"], r["over_native_microseconds"], r["times_native"]) for r in said["rows"]] == [
        ("native", 0.0, 1.0), ("mcp", 3.0, 2.5), ("a2a", "not measured", "not measured")]
    assert L.overhead({"experiment": "E6", "arms": {"candidate_1": arm("path=mcp", 5.0)}})["measured"] is False
    #    G98 review 1: the figures are labelled with the machine each passing trial kept, never this one's guessed
    assert said["machine"].startswith("not kept") and "machine, named here" in said["said"]
    box = {"python": "3.0.0", "system": "MadeUpOS", "cpus": 2}
    kept = L.overhead({"experiment": "E6", "arms": {"baseline": arm("path=native", 2.0)}, "trials": [
        {"outcome": "pass", "data": {"machine": box}}, {"outcome": "pass", "data": {"machine": dict(box)}},
        {"outcome": "fail", "data": {"machine": {**box, "cpus": 64}}}]})
    assert kept["machine"] == [box], kept["machine"]
    #    an arm's figure is the median of its trials that passed; a refused trial's figure is not in it
    t = lambda o, v: {"outcome": o, "measures": {"seconds": 1, "microseconds_per_call": v}}           # noqa: E731
    assert runner._medians([t("pass", 1.0), t("pass", 3.0), t("fail", 900.0)]) == {"microseconds_per_call": 2.0}


# ══ W3334 clause 2: no weighted total ═════════════════════════════════════════════════════════════════════════════
def test_w3334_no_weighted_total_is_computed_kept_or_shown(monkeypatch, tmp_path):
    """A score-like key is refused wherever it could enter: in a definition, in a drive's figures or data (the trial is
    kept as an error with no figure), and in a record handed to write_run. The overhead's rows have nothing over them,
    and a drive's figure that is no finite number, or takes the runner's own name, is refused too."""
    from agentic_core.interop import protocol_lab as L
    from agentic_core.lab import drives, record, runner
    reg = json.loads(record.REGISTER.read_text(encoding="utf-8"))
    for e in reg["experiments"]:
        assert record.scored_keys(e) == []
        if e["id"] in ("E4", "E5", "E6"):
            bad = copy.deepcopy(e)
            bad["criteria"]["weighted_total"] = {"passing_fraction": 0.5}
            with pytest.raises(record.Refused, match="no weighted total"):
                record.check_definition(bad)
    for state in ({"measures": {"weighted_total": 1.0}}, {"measures": {"overall_score": 1}}, {"data": {"rows": [{"rank": 1}]}},
                  {"measures": {"passing_fraction": 1.0}}, {"measures": {"a": float("inf")}}, {"measures": {"a": True}},
                  {"measures": {"a": "fast"}}, {"measures": [1]}, {"data": "x" * (runner.MOST_TRIAL_DATA + 1)}):
        with pytest.raises(ValueError):
            runner.drive_measures(state)
    assert runner.drive_measures({"measures": {"a": 1.5}, "data": [1]}) == {"measures": {"a": 1.5}, "data": [1]}
    assert runner.drive_measures({"stores": {}}) == {} and runner.drive_measures(None) == {}
    monkeypatch.setattr(record, "check_functions", lambda defn: None)
    monkeypatch.setitem(drives.DRIVES, "protocol_lab", lambda arm, seed, trial: {
        "observed": {}, "measures": {"weighted_total": 9.0}, "data": {}})
    rec = runner.run_experiment("E4", tmp_path / "e4", maker=_tree_maker(tmp_path), teardown=lambda a: True, worker=WORKER)
    assert {t["outcome"] for t in rec["trials"]} == {"error"} and record.scored_keys(rec["trials"]) == []
    for where in ("arms", "trials"):
        bad = copy.deepcopy(rec)
        bad["run_id"] = "lab-g98-scored"
        (bad["arms"]["baseline"] if where == "arms" else bad["trials"][0])["measures"]["total"] = 1
        with pytest.raises(record.Refused, match="no weighted total"):
            record.write_run(bad)
    assert not (record.runs_dir() / "lab-g98-scored.json").exists()
    arms = {f"a{i}": {"setting": f"path={p}", "measures": {"microseconds_per_call": 1.0 + i}} for i, p in enumerate(L.PATHS)}
    said = L.overhead({"experiment": "E6", "arms": arms})
    #    G98 review 1: the machine is a label beside the rows, not a figure over them
    assert record.scored_keys(said) == [] and set(said) == {"measured", "run_id", "ended_at", "rows", "machine", "said"}


def test_w3334_the_lab_listens_nowhere_and_no_route_runs_it():
    """The protocol lab imports nothing that connects, listens, starts a process or reaches a model, and no route,
    job or other module of the product reaches it, the harness or their commands."""
    starts = {"socket", "ssl", "urllib", "http", "httpx", "requests", "subprocess", "asyncio", "uvicorn", "fastapi"}
    for rel in (PROTOCOL_LAB, HARNESS):
        names = _imports(_tree(rel))
        assert not {m.split(".")[0] for m in names} & starts, rel
        assert not [m for m in names if m.startswith(("agentic_core.ai", "agentic_core.interop.listener_app"))], rel
    may = {"agentic_core/lab/drives.py", "agentic_core/lab/__main__.py", PROTOCOL_LAB, HARNESS}
    for f in _tracked():
        if f.startswith("agentic_core/") and f.endswith(".py") and f not in may:
            text = (ROOT / f).read_text(encoding="utf-8")
            assert not re.search(r"import [^\n]*\bprotocol_lab\b|protocol_lab import|lab\.harness|lab import [^\n]*\bharness\b",
                                 text), f


# ══ the registers ═════════════════════════════════════════════════════════════════════════════════════════════════
def test_g98_registers_name_the_harness_its_switch_its_lock_and_the_attacks():
    """The capability register carries the harness as one outside_service row, a lead, its switch off; the protected
    paths hold every new module and the switch; LAB_ATTACKS and PROTOCOL_ATTACKS hold G98's rows, each naming a guard
    here; DEPLOYMENT.md says the switch; both plan rows stay open, built."""
    from agentic_core.lab import harness as H
    census = json.loads((ROOT / "docs/CAPABILITY_CENSUS.json").read_text(encoding="utf-8"))
    [row] = [c for c in census["capabilities"] if c["id"] == "outside_service:inspect_ai"]
    assert row["switch"] == SWITCH and row["switch_default"] == "off" and row["lead_id"] == H.WORKER.lead_id
    assert row["state"] == "lead: not promoted" and row["licence_class"] == "permissive"
    prot = json.loads((ROOT / "docs/PROTECTED_PATHS.json").read_text(encoding="utf-8"))
    globs = {p["glob"] for p in prot["paths"]}
    assert {HARNESS, ADAPTER, "locks/worker/**", "agentic_core/interop/**"} <= globs
    assert SWITCH in {s["name"] for s in prot["settings"]}
    parts = json.loads((ROOT / "docs/ATTACK_CENSUS.json").read_text(encoding="utf-8"))["partitions"]
    here = (ROOT / "integration_tests/test_g98_harness_lab.py").read_text(encoding="utf-8")
    for part, guard in (("LAB_ATTACKS", "test_w3013_"), ("PROTOCOL_ATTACKS", "test_w3334_")):
        mine = [r for r in parts[part]["rows"] if "G98" in r["held"]]
        assert len(mine) >= 2 and all(r["driven_by"] == guard and f"def {guard}" in here for r in mine), part
    assert SWITCH in (ROOT / "docs/DEPLOYMENT.md").read_text(encoding="utf-8")
    rows = {r["id"]: r for r in json.loads((ROOT / "docs/FOLLOWUPS.json").read_text(encoding="utf-8"))["items"]}
    for fid in ("FU-2347", "FU-2801"):
        if rows[fid]["status"] == "open":                        # until the landing closes it under its round id
            assert "BUILT" in rows[fid]["note"] and "to close at G98's landing under its round id" in rows[fid]["note"]
