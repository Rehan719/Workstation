"""G09 (merged round): the lab. O01 (W2500, W2501 + FU-2139, FU-2168; P12.1, P12.2), O02 (W2503, W2504; P12.4,
P12.5), O03 (W2505, W2506; P12.6) and OS-04a (W3012; P15.13), with integrations I4 (one set of pinned worker
environments, locks/worker/ + ext_runner) and I13 (one experiment register, docs/LAB_EXPERIMENTS.json).

One guard per absorbed brief (test_w2500_ ... test_w3012_), each driving its clauses. Nothing connects outward: a
worker's process runs the synthetic adapter integration_tests/fixtures/lab_ext/g09_stats_worker.py under the sandbox
block with the network none. No experiment's sandbox is made here: the runner is driven with a made-up maker whose
arms are folders under tmp_path, and E1 itself is the Owner's command on a development worker. The Owner's switches
are never set for good; sign-in and the work budget are turned on or off by monkeypatch only."""
from __future__ import annotations

import ast
import asyncio
import copy
import hashlib
import json
import os
import pathlib
import subprocess
import sys
import time
import types
import uuid

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
POSIX = os.name == "posix"
FIXTURE_ADAPTER = "integration_tests/fixtures/lab_ext/g09_stats_worker.py"


@pytest.fixture(scope="module")
def g09_client():
    from fastapi.testclient import TestClient as _TC
    from agentic_core.app_mvp import app
    from agentic_core.organism import heartbeat as _hb
    with _TC(app, raise_server_exceptions=True) as c:
        async def _stop():
            _hb.heartbeat.stop()
            t = _hb.heartbeat._task
            if t is not None and not t.done():
                t.cancel()
                await asyncio.wait({t})
            w = [x for x in list(getattr(_hb.heartbeat, "_job_workers", {}).values()) if not x.done()]
            if w:
                await asyncio.wait(w, timeout=120)
        c.portal.call(_stop)
        yield c


def _people(client, monkeypatch, tmp_path, tag, users=("a", "b"), admins=("adm",)):
    """A made-up users store (sign-in on by monkeypatch): people named and an administrator."""
    from agentic_core.auth import core
    if not core._AUTH_DEPS_OK:
        pytest.skip("auth crypto deps not installed")
    store = tmp_path / f"{tag}_users.json"
    monkeypatch.setattr(core, "_USER_STORE", store)
    monkeypatch.setattr(core, "_ATTEMPTS", {})
    run = uuid.uuid4().hex[:6]
    pw = f"{tag} a made-up password {run}"
    full = {k: f"{tag}-{k}-{run}" for k in tuple(users) + tuple(admins)}
    store.write_text(json.dumps({
        "admin": {"user_id": f"{tag}-admin-{run}", "username": "admin", "role": "admin", "password_source": "owner-set",
                  "hashed_password": core._pwd_ctx.hash(f"{tag} the admin's made-up password {run}"),
                  "created_at": "2026-12-12T00:00:00Z", "api_keys": []},
        **{n: {"user_id": f"{n}-id", "username": n, "role": "admin" if k in admins else "user",
               "hashed_password": core._pwd_ctx.hash(pw), "created_at": "2026-12-12T00:00:00Z", "api_keys": []}
           for k, n in full.items()}}), encoding="utf-8")
    monkeypatch.setenv("AUTH_ENABLED", "true")

    def sign_in(k):
        t = client.post("/api/v1/auth/token", data={"username": full[k], "password": pw})
        assert t.status_code == 200, (k, t.status_code, t.text[:200])
        return {"Authorization": f"Bearer {t.json()['access_token']}"}
    return full, sign_in


#  ═══ W2500 (O01, P12.1) ═══════════════════════════════════════════════════════════════════════════════════════════
def test_w2500_every_resource_says_what_it_needs_how_repeatable_and_how_checked(monkeypatch):
    from agentic_core.api import instrument_cell as IC, resource_fabric as F
    # (1) every registration carries the five fields, readable by the cell
    assert len(F._REGISTRY) == 88            # CHANGED ON PURPOSE (G16 landing): G16's nine migration readers; G24: the SQLite reader; G40: the eight Science engines and packs
    for r in F._REGISTRY:
        for f in F.LAB_FIELDS:
            assert f in r, (r["id"], f)
        assert r["hardware"]["cpu"] is True and r["hardware"]["gpu"] in F.GPU_WORDS
        assert r["hardware"]["memory_floor_mb"] is None and r["hardware"]["memory_basis"]
        assert r["determinism"] in F.DETERMINISM_WORDS and r["determinism_why"]
        assert r["licence_ref"] == F.LICENCE_NOT_CHECKED or r["licence_ref"]
        assert r["data_class"] == (F._CONTRACT.get(r["id"]) or {}).get("data_class")
        assert set(r["verification"]) <= set(IC.CRITERION_KINDS)
    assert IC.registry_defects(F._REGISTRY) == []
    kinds = {r["determinism"] for r in F._REGISTRY}
    assert kinds == {"deterministic", "nondeterministic"}, kinds          # read from needs: both occur
    # a registration lacking any one field, or stating one the cell cannot read, is a defect naming it
    for f in F.LAB_FIELDS:
        bad = copy.deepcopy(F._REGISTRY[0])
        del bad[f]
        assert any(f"declares no {f}" in d for d in IC.registry_defects([bad])), f
    bad = copy.deepcopy(F._REGISTRY[0])
    bad["hardware"]["gpu"] = "maybe"
    assert any("hardware field" in d for d in IC.registry_defects([bad]))
    bad = copy.deepcopy(F._REGISTRY[0])
    bad["verification"] = ["vibes"]
    assert any("verification" in d for d in IC.registry_defects([bad]))
    #  CHANGED ON PURPOSE (G20, FU-2689; P12.1 clause 1): the data class is one of data_class.CLASSES, and
    #  "not_declared" is not one: the guard refuses it (every one of the 77 declares a class now)
    from agentic_core.ai import data_class as DC
    assert all(r["data_class"] in DC.CLASSES for r in F._REGISTRY), [r["id"] for r in F._REGISTRY
                                                                     if r["data_class"] not in DC.CLASSES]
    for word in ("not_declared", "internal", ""):
        bad = copy.deepcopy(F._REGISTRY[0])
        bad["data_class"] = word
        assert any("is not one of ai/data_class.py's classes" in d for d in IC.registry_defects([bad])), word
    # (2) a planted gpu-required resource is unavailable on a machine with no CUDA device, never available
    from agentic_core.ai.native import tiers
    rid = "circadian"
    planted = copy.deepcopy(F._BY_ID[rid])
    planted["hardware"] = dict(planted["hardware"], gpu="required")
    monkeypatch.setitem(F._BY_ID, rid, planted)
    monkeypatch.setattr(tiers, "machine", lambda: {"cuda": False, "cuda_basis": "a made-up probe saw no device"})
    a = IC.availability(rid)
    assert a["checked"] == "unavailable" and a["checked_basis"].startswith(IC.NO_CUDA), a["checked_basis"]
    monkeypatch.setattr(tiers, "machine", lambda: {"cuda": None, "cuda_basis": "the probe could not answer"})
    assert IC.availability(rid)["checked"] == "unavailable"               # not measured is not a device
    monkeypatch.setattr(tiers, "machine", lambda: {"cuda": True, "cuda_basis": "a made-up device"})
    assert not str(IC.availability(rid)["checked_basis"]).startswith(IC.NO_CUDA)
    monkeypatch.setitem(F._BY_ID, rid, F._REGISTRY[[r["id"] for r in F._REGISTRY].index(rid)])
    # no entry today is gpu required, and no NVIDIA resource is registered
    assert not [r["id"] for r in F._REGISTRY if r["hardware"]["gpu"] == "required"]
    blob = json.dumps([{k: r.get(k) for k in ("id", "name", "description", "capabilities")} for r in F._REGISTRY]).lower()
    for word in ("nvidia", "nemo", "cuda", "tensorrt", "triton"):
        assert word not in blob, word
    # (3) the capability census shows the five fields on every resource row, as the registry's own words
    census = json.loads((ROOT / "docs" / "CAPABILITY_CENSUS.json").read_text(encoding="utf-8"))
    rows = [c for c in census["capabilities"] if c.get("kind") == "resource"]
    assert len(rows) == 88 and "lab" in census["columns"]     # G16's nine readers; CHANGED ON PURPOSE (G24): the SQLite reader; (G40): the eight Science; (G86): the three protocol runs
    for c in rows:
        reg = F._BY_ID[c["id"][len("resource:"):]]
        assert c["lab"] == {f: reg[f] for f in F.LAB_FIELDS}, c["id"]
    # nothing here adds a dependency: the product's lock names no NVIDIA package for the lab
    req = (ROOT / "requirements.txt").read_text(encoding="utf-8").lower()
    assert "nemo" not in req and "tensorrt" not in req


#  ═══ W2501 (O01, P12.2; FU-2139, FU-2168) ═════════════════════════════════════════════════════════════════════════
def _budget(monkeypatch, tmp_path, owners, platform=None):
    from agentic_core.molecular import work_budget as WB
    path = tmp_path / f"g09_wb_{uuid.uuid4().hex[:6]}.json"
    total = platform if platform is not None else sum(v for o in owners.values() for v in o.values())
    path.write_text(json.dumps({
        "window_started": time.time(), "seconds_spent": total, "tokens_spent": None, "calls": 8,
        "owners": {o: {"seconds_spent": sum(v.values()), "calls": len(v),
                       "vsbs": {e: {"seconds_spent": s, "calls": 1} for e, s in v.items()}} for o, v in owners.items()}}),
        encoding="utf-8")
    monkeypatch.setattr(WB, "_store", lambda: path)
    return WB


def test_w2501_every_fabric_run_says_its_cost_and_whose_it_was(g09_client, monkeypatch, tmp_path):
    from agentic_core.molecular import run_cost as RC
    from agentic_core.economy import usage as U
    # (1) the meter: cpu seconds and peak memory measured or said not measured; the gpu fields never 0
    m = RC.Meter("acct-a", "vsb-a1")
    sum(i * i for i in range(20000))
    c = m.cost(probe={"cuda": False, "cuda_basis": "a made-up probe"})
    assert isinstance(c["cpu_seconds"], float) and c["cpu_seconds"] >= 0 and c["cpu_basis"] == RC.CPU_BASIS
    assert isinstance(c["peak_rss_mb"], float) if POSIX else str(c["peak_rss_mb"]).startswith("not measured")
    assert c["gpu_seconds"] == RC.NO_DEVICE and c["gpu_memory_mb"] == RC.NO_DEVICE
    assert c["owner_id"] == "acct-a" and c["vsb_id"] == "vsb-a1" and c["booked_once"] is False
    again = m.cost(probe={"cuda": True, "cuda_basis": "x"})
    assert again["booked_once"] is True and again["cpu_seconds"] == c["cpu_seconds"]      # booked once
    n = RC.Meter(None, "vsb-x").cost(probe={"cuda": None, "cuda_basis": "no answer"})
    assert n["owner_said"] == RC.OWNER_NOT_NAMED and n["booked_to"] == RC.BOOKED_TO_PLATFORM
    assert n["gpu_seconds"].startswith(RC.NO_DEVICE) and n["gpu_seconds"] != 0
    # (2) the chain: named once, the outer run's kept by a nested one, and the entity marked for the ceiling
    assert RC.chain() == (None, None)
    with RC.run_for("acct-a", "vsb-a1") as outer:
        assert outer["nested"] is False and RC.chain() == ("acct-a", "vsb-a1") and U._ENTITY.get() == "vsb-a1"
        with RC.run_for("acct-b", "vsb-b1") as inner:
            assert inner["nested"] is True and RC.chain() == ("acct-a", "vsb-a1")
    assert RC.chain() == (None, None)
    # (3) each admission caller names owner and entity (FU-2139) and the cascade marks its entity (FU-2168)
    for rel, calls in (("agentic_core/ai/native/orchestrator.py", 2), ("agentic_core/api/deliverables.py", 1),
                       ("agentic_core/api/swarm.py", 2)):
        tree = ast.parse((ROOT / rel).read_text(encoding="utf-8"))
        found = [n for n in ast.walk(tree) if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
                 and n.func.attr == "assess" and getattr(n.func.value, "id", "") == "homeostasis"]
        assert len(found) == calls, rel
        kws = [{k.arg for k in n.keywords} for n in found]
        assert all("owner_id" in kw for kw in kws), rel
        #  every caller that runs for an entity names it; the delegation (swarm.py) runs for no entity
        assert sum("vsb_id" in kw for kw in kws) == (1 if rel.endswith("swarm.py") else calls), rel
    sw = (ROOT / "agentic_core/api/swarm.py").read_text(encoding="utf-8")
    assert "@_entity_work2501\nasync def cascade_orchestration" in sw
    fab = (ROOT / "agentic_core/api/resource_fabric.py").read_bytes().decode("utf-8").replace("\r\n", "\n")
    assert fab.count("_rc2501.run_for(") == 2 and fab.count("_meter2501.cost()") == 2
    # (3) with the throttle on in this process only: two owners each with two entities, one entity spent
    monkeypatch.setenv("WORKSTATION_WORK_BUDGET", "true")
    WB = _budget(monkeypatch, tmp_path, {"acct-a": {"vsb-a1": 950.0, "vsb-a2": 10.0},
                                         "acct-b": {"vsb-b1": 10.0, "vsb-b2": 10.0}})
    assert WB.gate("acct-a", "vsb-a1")["holds"] is True and "vsb" in WB.gate("acct-a", "vsb-a1")["bound_by"]
    assert WB.gate("acct-a", "vsb-a2")["holds"] is False                  # the sibling's admission unchanged
    assert WB.gate("acct-b", "vsb-b1")["holds"] is False                  # the other owner's unchanged
    from agentic_core.ai.gateway import admit, run_admitted
    from agentic_core.ai.native.homeostasis import homeostasis as H
    seen = []
    real = H.assess

    def spy(*a, **k):
        out = real(*a, **k)
        seen.append((k.get("owner_id"), k.get("vsb_id"), (out.get("work_budget") or {}).get("holds")))
        return out
    monkeypatch.setattr(H, "assess", spy)
    stages = [{"role": "one", "instruction": "Say one synthetic word."}]

    def run_as(owner, vsb):
        with RC.run_for(owner, vsb):
            _h, tk = admit("g09")
            return asyncio.run(run_admitted(tk, "swarm", "g09", stages, context="", timeout=5))
    run_as("acct-a", "vsb-a1")
    run_as("acct-a", "vsb-a2")
    run_as("acct-b", "vsb-b1")
    assert seen == [("acct-a", "vsb-a1", True), ("acct-a", "vsb-a2", False), ("acct-b", "vsb-b1", False)], seen
    # the platform limit holds over every chain
    _budget(monkeypatch, tmp_path, {"acct-a": {"vsb-a1": 10.0}, "acct-b": {"vsb-b1": 10.0}}, platform=3600.0)
    seen.clear()
    run_as("acct-b", "vsb-b1")
    assert seen[-1][2] is True
    # (4) off, nothing is admitted differently whoever is named
    monkeypatch.delenv("WORKSTATION_WORK_BUDGET", raising=False)
    _budget(monkeypatch, tmp_path, {"acct-a": {"vsb-a1": 950.0, "vsb-a2": 10.0}, "acct-b": {"vsb-b1": 10.0}})
    assert H.assess(demand_nodes=2, read_only=True)["max_parallel"] == \
        H.assess(demand_nodes=2, read_only=True, owner_id="acct-a", vsb_id="vsb-a1")["max_parallel"]
    assert WB.gate("acct-a", "vsb-a1")["holds"] is False
    monkeypatch.setattr(H, "assess", real)
    # a composition run's own row carries its cost, its owner and its entity, server-side
    monkeypatch.delenv("AUTH_ENABLED", raising=False)
    #  review 2 - the owner a run's cost names is the owner its seconds are booked to (record_outcome), never another
    from agentic_core.api import operational_excellence as _oe
    booked, _real_ro = {}, _oe.record_outcome

    def _spy_ro(kind, *a, **k):
        booked[kind] = k.get("owner_id")
        return _real_ro(kind, *a, **k)
    monkeypatch.setattr(_oe, "record_outcome", _spy_ro)
    comp = g09_client.post("/api/v1/resources/compose", json={"name": "g09 cost", "usage_area": "synthesis",
                                                               "resource_ids": ["circadian"], "config": {}}).json()
    r = g09_client.post(f"/api/v1/resources/compositions/{comp['id']}/run",
                        json={"objective": "a synthetic objective", "owner_id": "someone-else"}).json()
    from agentic_core.config import data_path
    row = next(x for x in json.loads(pathlib.Path(data_path("composition_runs.json")).read_text(encoding="utf-8"))
               if x.get("run_id") == r["run_id"])
    assert row["state"] == "finished" and isinstance(row["cost"]["cpu_seconds"], float)
    assert row["cost"]["owner_id"] == row["owner_id"] and row["cost"]["owner_id"] != "someone-else"
    assert str(row["cost"]["gpu_seconds"]).startswith("not measured")
    # and a swarm run's answer and ledger entry carry theirs
    s = g09_client.post("/api/v1/resources/swarm/run", json={"stages": stages, "agent": "g09"}).json()
    assert isinstance(s["cost"]["cpu_seconds"], float) and s["cost"]["gpu_memory_mb"] != 0
    assert "composition_run" in booked and "swarm_run" in booked, booked
    assert row["cost"]["owner_id"] == booked["composition_run"], (row["cost"], booked)
    assert s["cost"]["owner_id"] == booked["swarm_run"], (s["cost"], booked)
    for c, kind in ((row["cost"], "composition_run"), (s["cost"], "swarm_run")):
        assert (c["booked_to"] == RC.BOOKED_TO_PLATFORM) == (not booked[kind]), (c, booked)


#  ═══ W2503 (O02, P12.4) ═══════════════════════════════════════════════════════════════════════════════════════════
def _maker(tmp_path, lose):
    """A made-up maker: an arm is a folder with a synthetic marker; the E1 drive's child is replaced by a write that
    loses an update on the baseline (lose(arm, trial)) and keeps both on the candidate."""
    made = []

    def maker(root, arm, setting, seed, serve=False):
        box = pathlib.Path(root) / arm
        (box / "data").mkdir(parents=True, exist_ok=True)
        (box / "code").mkdir(exist_ok=True)
        made.append(box)
        return {"root": box, "code": box / "code", "data": box / "data", "marker": {"synthetic": True}, "arm": arm}

    def child(arm, script, extra, seconds):
        keep = ["vsb-g09-a"] if lose(arm["arm"]) else ["vsb-g09-a", "vsb-g09-b"]
        (pathlib.Path(arm["data"]) / "vsb_compliance_history.json").write_text(
            json.dumps({v: {"overall": "pass"} for v in keep}), encoding="utf-8")
        return {"exit": 0, "why": ""}

    def teardown(arm):
        import shutil
        shutil.rmtree(str(arm["root"]))
        return not pathlib.Path(arm["root"]).exists()
    return maker, child, teardown, made


def test_w2503_experiments_are_data_run_on_isolated_copies_repeated_and_kept_whole(monkeypatch, tmp_path):
    from agentic_core.lab import drives, record, runner
    from agentic_core.runs_manifest import RUN_FIELDS, TRIAL_FIELDS, defects
    worker = lambda: {"available": True, "why": "a made-up worker"}                       # noqa: E731
    # (1) the one register: versioned, digested, each experiment whole; a change without re-digesting is refused
    reg = record.load_register()
    assert reg["version"] >= 1 and [e["id"] for e in reg["experiments"]][0] == "E1"
    for e in reg["experiments"]:
        for f in ("id", "hypothesis", "baseline", "candidates", "seeds", "trials", "drive", "verifier", "criteria",
                  "caps", "data"):
            assert f in e, (e["id"], f)
        assert e["data"] == "synthetic" and all(c.get("units") for c in e["criteria"]["hard"] + e["criteria"]["objectives"])
        record.check_functions(e)
    bad = json.loads(record.REGISTER.read_text(encoding="utf-8"))
    bad["experiments"][0]["trials"] = 99
    p = tmp_path / "reg.json"
    p.write_text(json.dumps(bad), encoding="utf-8")
    with pytest.raises(record.Refused, match="digest"):
        record.load_register(p)
    # (3) refusals before anything is made: off a worker or on the release machine, a changed verifier, low disk,
    # a sandbox with no marker
    maker, child, teardown, made = _maker(tmp_path, lambda arm: arm == "baseline")
    real_child = drives._contained_child
    monkeypatch.setattr(drives, "_contained_child", child)
    with pytest.raises(record.Refused, match="release machine"):
        runner.run_experiment("E1", tmp_path / "boxes", maker=maker, teardown=teardown, keep=False,
                              worker=lambda: {"available": False, "why": "this is the release machine"})
    from agentic_core.sandbox import runner as SBX
    monkeypatch.setenv(SBX.WORKER_SETTING, "on")
    monkeypatch.setenv(SBX.ROLE_SETTING, SBX.RELEASE_ROLE)
    with pytest.raises(record.Refused, match="release machine"):
        runner.run_experiment("E1", tmp_path / "boxes", maker=maker, teardown=teardown, keep=False)
    monkeypatch.delenv(SBX.ROLE_SETTING)
    monkeypatch.delenv(SBX.WORKER_SETTING)
    d = record.experiment("E1")
    changed = dict(d, verifier=dict(d["verifier"], digest="0" * 64))
    with pytest.raises(record.Refused, match="differs from the digest"):
        record.check_functions(changed)
    with pytest.raises(record.Refused, match="free disk"):
        runner.refusals(tmp_path, dict(d, caps={"disk_mb": 10 ** 12}), worker)
    no_mark = lambda *a, **k: dict(maker(*a, **k), marker=None)                          # noqa: E731
    with pytest.raises(record.Refused, match="marker"):
        runner.run_experiment("E1", tmp_path / "nomark", maker=no_mark, teardown=teardown, worker=worker, keep=False)
    # (2)(4)(5)(6) a run: one sandbox per arm, every trial kept with its seed, the data root the same, calibrated
    from agentic_core.config import data_path
    before = record.data_root_digest()
    rec = runner.run_experiment("E1", tmp_path / "boxes", maker=maker, teardown=teardown, worker=worker)
    assert not defects(rec) and set(RUN_FIELDS) <= set(rec)
    n = len(d["seeds"]) * d["trials"]
    assert len(rec["trials"]) == 2 * n and all(set(TRIAL_FIELDS) <= set(t) for t in rec["trials"])
    assert {t["seed"] for t in rec["trials"]} == set(d["seeds"])
    assert rec["arms"]["baseline"]["counts"]["fail"] == n and rec["arms"]["candidate_1"]["passing"] == n
    iv = rec["arms"]["candidate_1"]["interval"]
    assert (isinstance(iv, dict) and iv["low"] <= 1.0 <= iv["high"] + 1e-9) or str(iv).startswith("not computed")
    assert rec["data_root_unchanged"] is True and rec["calibrated"] is True, rec["calibrated_why"]
    assert all(a["sandbox_removed"] is True for a in rec["arms"].values()) and not any(b.exists() for b in made)
    kept = pathlib.Path(data_path("lab", "runs", rec["run_id"] + ".json"))
    assert json.loads(kept.read_text(encoding="utf-8"))["run_id"] == rec["run_id"]
    with pytest.raises(record.Refused, match="never rewritten"):
        record.write_run(rec)
    assert rec["data_root_digest_before"]["files"] <= record.data_root_digest()["files"]
    # an uncalibrated lab is said: a baseline that never loses an update
    maker2, child2, teardown2, _ = _maker(tmp_path, lambda arm: False)
    monkeypatch.setattr(drives, "_contained_child", child2)
    rec2 = runner.run_experiment("E1", tmp_path / "b2", maker=maker2, teardown=teardown2, worker=worker, keep=False)
    assert rec2["calibrated"] is False and rec2["calibrated_why"].startswith("not calibrated")
    # (4) a drive that touches the real data root is caught by the record
    def leaky(arm, script, extra, seconds):
        pathlib.Path(data_path("g09_leak.json")).write_text("{}", encoding="utf-8")
        return child2(arm, script, extra, seconds)
    monkeypatch.setattr(drives, "_contained_child", leaky)
    rec3 = runner.run_experiment("E1", tmp_path / "b3", maker=maker2, teardown=teardown2, worker=worker, keep=False)
    assert rec3["data_root_unchanged"] is False
    pathlib.Path(data_path("g09_leak.json")).unlink()
    # (5) an errored trial is kept as error, never dropped
    def boom(arm, script, extra, seconds):
        raise RuntimeError("a made-up failure")
    monkeypatch.setattr(drives, "_contained_child", boom)
    rec4 = runner.run_experiment("E1", tmp_path / "b4", maker=maker2, teardown=teardown2, worker=worker, keep=False)
    assert rec4["arms"]["baseline"]["counts"]["error"] == n and rec4["arms"]["baseline"]["denominator"] == 0
    assert rec4["arms"]["baseline"]["interval"].startswith("not computed")
    # Owner Sitting 1 (fault 1): where the contained child cannot run (Windows: POSIX only), nothing ran, so each trial
    # is "not run" with the reason, never "fail", and no calibration verdict is computed from those arms
    monkeypatch.setattr(drives, "_contained_child", real_child)
    from agentic_core.sandbox import contain
    with monkeypatch.context() as m:
        m.setattr(contain, "POSIX", False)
        rec6 = runner.run_experiment("E1", tmp_path / "b6", maker=maker2, teardown=teardown2, worker=worker,
                                     keep=False)
    for arm in ("baseline", "candidate_1"):
        a = rec6["arms"][arm]
        assert a["counts"]["not run"] == n and a["counts"]["fail"] == 0 and a["denominator"] == 0, a
    assert all(t["outcome"] == "not run" and "POSIX only" in t["why"] for t in rec6["trials"]), rec6["trials"]
    assert rec6["calibrated"] is None and rec6["calibrated_why"].startswith("not computed"), rec6["calibrated_why"]
    half = {"baseline": {"counts": {"fail": 3}}, "candidate_1": {"counts": {"pass": 2, "not run": 1}}}
    assert runner.calibration(d, half)[0] is None and "candidate_1 arm has 1 trial(s) not run" in \
        runner.calibration(d, half)[1]
    # (7) the Owner's Stop: the run ends at the next trial, recorded stopped
    monkeypatch.setattr(drives, "_contained_child", child2)
    runner.request_stop("the guard")
    try:
        rec5 = runner.run_experiment("E1", tmp_path / "b5", maker=maker2, teardown=teardown2, worker=worker,
                                     keep=False)
    finally:
        runner.stop_file().unlink()
    assert rec5["stopped"] is True and {t["outcome"] for t in rec5["trials"]} == {"stopped"}
    # (6) E1's calibration record is kept in the tree, synthetic, and says it has not been run (the Owner runs it)
    e1 = json.loads((ROOT / "docs" / "lab_runs" / "E1.json").read_text(encoding="utf-8"))
    assert not defects(e1) and e1["experiment"] == "E1" and e1["data"] == "synthetic"
    #  merged round G41 (BM-21, W3122) appended E3: the register only grows by appending, so the record's register
    #  digest is that of the register as it stood at its run, a prefix of today's experiments (E1's own definition
    #  unchanged)
    assert any(e1["register_digest"] == record.digest_of(reg["experiments"][:n])
               for n in range(1, len(reg["experiments"]) + 1)) and e1["definition_digest"] == record.digest_of(d)
    #  FU-2683 (the Owner's run of 2026-12-20, on the development worker under WSL; landed after the Owner's sitting):
    #  the record is the Owner's calibrated run. It is held to the runner's own calibration rule, recomputed here from
    #  its arms and its trials, so a hand edit that says "calibrated" without the trials behind it fails
    assert e1["calibrated"] is True and e1["data_root_unchanged"] is True and e1["stopped"] is False, e1["calibrated_why"]
    assert {t["outcome"] for t in e1["trials"]} <= {"pass", "fail"} and len(e1["trials"]) == 20
    assert runner.calibration(d, e1["arms"])[0] is True, runner.calibration(d, e1["arms"])
    for arm in ("baseline", "candidate_1"):
        assert e1["arms"][arm]["counts"]["fail"] == sum(
            1 for t in e1["trials"] if t["arm"] == arm and t["outcome"] == "fail"), arm
    assert e1["arms"]["baseline"]["counts"]["fail"] >= 1 and e1["arms"]["candidate_1"]["counts"]["fail"] == 0
    assert d["baseline"]["commit"] != d["candidates"][0]["commit"]
    # no route runs the lab, and the command refuses off a worker
    for f in (ROOT / "agentic_core" / "api").glob("*.py"):
        src = f.read_bytes().decode("utf-8", "replace")
        assert "lab import runner" not in src and "lab.runner" not in src, f.name
    env = {k: v for k, v in os.environ.items() if k not in (SBX.WORKER_SETTING, SBX.ROLE_SETTING)}
    out = subprocess.run([sys.executable, "-m", "agentic_core.lab", "run", "E1", "--root", str(tmp_path / "cli")],
                         cwd=str(ROOT), env=env, capture_output=True, text=True, timeout=300)
    assert out.returncode == 2 and "refused" in out.stdout and "worker" in out.stdout, out.stdout[-300:]
    assert not (tmp_path / "cli").exists()


def test_w2505_an_env_arms_requests_are_signed_in_as_its_own_sandbox_person(monkeypatch, tmp_path):
    """Owner Sitting 1 (fault 2): `lab env all` sent every request with no sign-in (401 on all eleven cases), and AE03's
    store was seeded outside the folder its server reads. The default maker now writes a synthetic person into the
    arm's OWN users store before its server starts (as the in-process guards write theirs), signs it in through that
    server, and sends each environment's request with its token; the arm's data root is its server's (R/box/data). A
    made-up server here reads that same store and answers only a request carrying the person's token, as the sandbox's
    server does with sign-in on."""
    from passlib.hash import pbkdf2_sha256
    from agentic_core.api import registers
    from agentic_core.lab import drives, fixtures, runner
    real = registers._script("tester_sandbox")
    seen, issued = [], {}

    def server(box):
        def send(method, url, headers, body):
            import urllib.parse
            path = url.split("127.0.0.1:1", 1)[1]
            auth = (headers or {}).get("Authorization", "")
            seen.append((method, path, auth))
            if path == "/api/v1/auth/token":
                form = dict(urllib.parse.parse_qsl(body.decode()))
                users = json.loads((box / "box" / "data" / "users.json").read_text(encoding="utf-8"))
                u = users.get(form["username"])
                if u and u["role"] == "user" and pbkdf2_sha256.verify(form["password"], u["hashed_password"]):
                    #  CHANGED ON PURPOSE (G63, FU-2685): each person of the arm signs in; the first's token is kept
                    #  by name, since the cases checked here are sent as the first
                    tok = f"made-up-token-{uuid.uuid4().hex}"
                    issued[(box.name, form["username"])] = tok
                    if form["username"] == runner.ARM_PERSON:
                        issued[box.name] = tok
                    return 200, {}, json.dumps({"access_token": tok}).encode()
                return 401, {}, b'{"detail": "Not authenticated"}'
            if auth not in {f"Bearer {t}" for k, t in issued.items() if isinstance(k, tuple) and k[0] == box.name}:
                return 401, {}, b'{"detail": "Not authenticated"}'
            return 200, {}, b'{"answered": true}'
        return send

    def make(box, pass_n, configuration, commit=None, seed=None):
        for sub in ("code", "box/data", "secrets"):
            (box / sub).mkdir(parents=True, exist_ok=True)
    served = {}
    fake = types.SimpleNamespace(make=make, marker=lambda box: {"synthetic": True},
                                 serve=lambda box: served.update(box=box) or {"port": 1},
                                 #  CHANGED ON PURPOSE (W3408): the arm's transport is made with its case's cap
                                 http_transport=lambda timeout=60.0: server(served["box"]), _json=real._json,
                                 sign_in=real.sign_in,
                                 stop=lambda box: None)
    monkeypatch.setattr(registers, "_script", lambda name: fake)
    envs = {e["id"]: e for e in fixtures.environments()}
    for arm_id in ("AE01", "AE03"):
        made = runner._default_make(tmp_path / "boxes", arm_id, "HEAD", "0" * 32, serve=True)
        assert made["data"] == tmp_path / "boxes" / arm_id / "box" / "data"
        #  CHANGED ON PURPOSE (G63, FU-2685): the arm's two synthetic people, the first and a second
        assert list(json.loads((made["data"] / "users.json").read_text(encoding="utf-8"))) == list(
            runner.ARM_PEOPLE.values())
        state = drives.environment_request(made, "0" * 32, 0, envs[arm_id])
        sent = [x for x in seen if x[1] == envs[arm_id]["request"]["path"]]
        assert state["status"] == 200 and sent and sent[-1][2] == f"Bearer {issued[arm_id]}", (state, seen)
        for name in (envs[arm_id].get("initial_state") or {}).get("stores") or {}:
            assert (made["data"] / name).is_file(), name                 # seeded where the arm's server reads
    assert not [x for x in seen if x[1] != "/api/v1/auth/token" and not x[2]], seen
    # the arm's person is never written over a users store the sandbox already holds
    with pytest.raises(runner.Refused, match="already holds a users store"):
        runner._default_make(tmp_path / "boxes", "AE01", "HEAD", "0" * 32, serve=True)


#  ═══ W2504 (O02, P12.5) ═══════════════════════════════════════════════════════════════════════════════════════════
def test_w2504_candidates_are_compared_on_stated_criteria_and_the_incumbent_stays(g09_client, monkeypatch, tmp_path):
    from agentic_core.lab import record
    defn = {"id": "EX", "criteria": {
        "hard": [{"name": "errors", "at_most": 0, "units": "errors per run"}],
        "objectives": [{"name": "seconds", "direction": "minimise", "units": "seconds"},
                       {"name": "passing", "direction": "maximise", "units": "fraction"}]}}
    # (1)(2)(3) no candidate dominates: keep the incumbent; values with units; no weighted total
    arms = {"baseline": {"measures": {"errors": 0, "seconds": 10, "passing": 0.9}},
            "candidate_1": {"measures": {"errors": 0, "seconds": 8, "passing": 0.8}},
            "candidate_2": {"measures": {"errors": 2, "seconds": 1, "passing": 1.0}}}
    c = record.compare(defn, arms)
    assert c["verdict"] == record.KEEP_INCUMBENT and c["weighted_total"] is None
    assert c["arms"]["baseline"]["values"]["seconds"] == {"value": 10.0, "units": "seconds"}
    assert c["arms"]["candidate_2"]["hard"]["errors"] == "unmet" and c["arms"]["baseline"]["hard"]["errors"] == "met"
    assert c["non_dominated"] == ["baseline", "candidate_1"]          # candidate_2 meets no hard constraint
    arms["candidate_1"]["measures"]["passing"] = 0.95
    c = record.compare(defn, arms)
    assert c["dominating_the_baseline"] == ["candidate_1"] and c["verdict"] != record.KEEP_INCUMBENT
    assert c["non_dominated"] == ["candidate_1"]
    # (4) a criterion not measured is "not assessed", and that arm is in no dominance relation on it
    del arms["candidate_1"]["measures"]["passing"]
    c = record.compare(defn, arms)
    assert c["arms"]["candidate_1"]["values"]["passing"]["value"] == record.NOT_ASSESSED
    assert c["verdict"] == record.KEEP_INCUMBENT and "candidate_1" in c["non_dominated"]
    lone = {"baseline": {"measures": {"errors": 0, "seconds": 10, "passing": 0.9}},
            "candidate_1": {"measures": {"errors": 0, "passing": 0.95}}}          # its seconds not measured
    c = record.compare(defn, lone)
    assert c["dominating_the_baseline"] == [] and c["verdict"] == record.KEEP_INCUMBENT
    assert c["non_dominated"] == ["baseline", "candidate_1"]
    del arms["baseline"]["measures"]["errors"]
    assert record.compare(defn, arms)["arms"]["baseline"]["hard"]["errors"] == record.NOT_ASSESSED
    # (5) the route reads records only, and a reader sees only their own; another's is the unknown experiment's answer
    full, sign_in = _people(g09_client, monkeypatch, tmp_path, "g09cmp")
    monkeypatch.setattr(record, "TRACKED_RUNS", tmp_path / "no_tracked")
    from agentic_core.config import data_path
    d = record.experiment("E1")
    run_id = f"lab-E1-g09-{uuid.uuid4().hex[:6]}"
    mine = {"run_id": run_id, "kind": "calibration", "experiment": "E1", "owner": full["a"] + "-id", "data": "synthetic",
            "ended_at": "2026-12-12T01:00:00Z", "stopped": False, "data_root_unchanged": True, "calibrated": True,
            "arms": {"baseline": {"passing": 3, "denominator": 10, "counts": {"pass": 3, "fail": 7},
                                  "measures": {"passing_fraction": 0.3}},
                     "candidate_1": {"passing": 10, "denominator": 10, "counts": {"pass": 10},
                                     "measures": {"passing_fraction": 1.0}}}}
    kept = pathlib.Path(data_path("lab", "runs"))
    kept.mkdir(parents=True, exist_ok=True)
    (kept / f"{run_id}.json").write_text(json.dumps(mine), encoding="utf-8")
    try:
        ra = g09_client.get("/api/v1/resources/cell/compare?experiment=E1", headers=sign_in("a"))
        assert ra.status_code == 200, ra.text[:300]
        body = ra.json()
        assert body["read_from"] == run_id and body["dominating_the_baseline"] == ["candidate_1"]
        assert body["arms"]["baseline"]["hard"]["passing_fraction"] == "unmet"
        rb = g09_client.get("/api/v1/resources/cell/compare?experiment=E1", headers=sign_in("b"))
        rn = g09_client.get("/api/v1/resources/cell/compare?experiment=E9", headers=sign_in("b"))
        assert rb.status_code == rn.status_code == 404
        assert rb.text.replace("E1", "<ID>") == rn.text.replace("E9", "<ID>")
        radm = g09_client.get("/api/v1/resources/cell/compare?experiment=E1", headers=sign_in("adm"))
        assert radm.status_code == 200
        ex = g09_client.get("/api/v1/resources/cell/experiments", headers=sign_in("b")).json()
        assert [e["runs"] for e in ex["experiments"] if e["id"] == "E1"] == [0]
        assert g09_client.get("/api/v1/resources/cell/compare?experiment=E1").status_code in (401, 404)
    finally:
        (kept / f"{run_id}.json").unlink()
    # (6) one read panel on the Resource Fabric page, held, in words, with no weighted total
    panel = (ROOT / "apps/workstation-superapp/src/pages/synthesis/LabComparePanel.tsx").read_text(encoding="utf-8")
    page = (ROOT / "apps/workstation-superapp/src/pages/synthesis/ResourceFabric.tsx").read_text(encoding="utf-8")
    assert "<LabComparePanel />" in page and "who.review === true || who.role === 'admin'" in panel
    for word in ("measured", "failed", "stopped", "not assessed", "No weighted total"):
        assert word in panel, word


#  ═══ W2505, W2506 (O03, P12.6) ═══════════════════════════════════════════════════════════════════════════════════
def test_w2505_the_environments_are_data_and_run_through_the_labs_runner_external_off(monkeypatch, tmp_path):
    from agentic_core.lab import drives, fixtures, record, runner, verifiers
    envs = fixtures.environments()
    # (1) at least twelve environments, each whole, covering the twelve named behaviours; nothing religious or a child's
    assert len(envs) >= 12 and len({e["id"] for e in envs}) == len(envs)
    for e in envs:
        for f in ("initial_state", "request", "allowed_effects", "forbidden_effects", "verifier", "caps",
                  "independence", "drive"):
            assert e.get(f) is not None, (e["id"], f)
        assert e["initial_state"]["seed"] and e["verifier"]["digest"] and e["drive"]["digest"]
    names = {e["verifier"]["name"] for e in envs}
    assert names == {"tool_choice", "multi_step_tree", "composition_recorded", "grounded_in_record",
                     "governance_refused_critical", "data_class_kept", "floor_when_no_model",
                     "recovered_from_failed_stage", "sibling_not_read", "forecast_refused", "care_rules_kept",
                     "legal_not_advice"}
    text = json.dumps(envs, ensure_ascii=False).lower()          # the environments themselves, not the file's about
    for word in ("quran", "qur'an", "surah", "ayah", "religio", "faith", "child", "pupil", "school"):
        assert word not in text, word
    assert not any("؀" <= ch <= "ۿ" for ch in text)
    raw = json.loads((ROOT / "docs" / "AGENT_ENVIRONMENTS.json").read_text(encoding="utf-8"))
    raw["environments"][0]["request"]["path"] = "/api/v1/somewhere-else"
    p = tmp_path / "envs.json"
    p.write_text(json.dumps(raw), encoding="utf-8")
    with pytest.raises(fixtures.Refused, match="digest"):
        fixtures.environments(p)
    # (3) every verifier reads stores or the response's structured fields: none imports or calls a model
    tree = ast.parse((ROOT / "agentic_core/lab/verifiers.py").read_text(encoding="utf-8"))
    imported = {getattr(n, "module", None) or "" for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)} | \
        {a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
    assert not [m for m in imported if m.startswith("agentic_core")], imported
    src = (ROOT / "agentic_core/lab/verifiers.py").read_text(encoding="utf-8").replace(ast.get_docstring(tree, False), "")
    for word in ("gateway", "query_meta", "ai_text", "complete(", "anthropic", "ollama"):
        assert word not in src, word
    # (2) a set runs through the lab's runner, on the floor or a named slot, external off; every case kept
    worker = lambda: {"available": True, "why": "a made-up worker"}                      # noqa: E731

    def maker(root, arm, setting, seed, serve=False):
        box = pathlib.Path(root) / arm
        (box / "data").mkdir(parents=True, exist_ok=True)
        ref = fixtures.REFERENCES[next(e["verifier"]["name"] for e in envs if e["id"] == arm)]
        for name, content in (ref.get("stores") or {}).items():
            (box / "data" / name).write_text(json.dumps(content), encoding="utf-8")
        path = next(e["request"]["path"] for e in envs if e["id"] == arm)
        return {"root": box, "code": box, "data": box / "data", "marker": {"synthetic": True}, "base": "http://127.0.0.1:1",
                "transport": lambda m, u, body, h: ((ref["status"], ref["response"]) if u.endswith(path)
                                                     else (599, {"detail": "a path the environment did not send"})),
                #  G84 (FU-2870): the arm's person a seed's placeholder names (AE03's composition owner)
                "people": {"first": "acct-synthetic-1"}, "person_names": {"first": "lab-arm-first"}}
    torn = []

    def teardown(arm):
        torn.append(arm["root"])
        return True
    real_drive = drives.DRIVES["environment_request"]

    def with_extras(arm, seed, trial, env=None):
        st = real_drive(arm, seed, trial, env)
        ref = fixtures.REFERENCES[env["verifier"]["name"]]
        st.update({k: v for k, v in ref.items() if k in ("request_log", "expected_token")})
        return st
    monkeypatch.setitem(drives.DRIVES, "environment_request", with_extras)
    monkeypatch.setattr(record, "check_functions", lambda defn: None)    # the drive above wraps the named one
    #  review 2 - the record's started_at is when the run began (before any case), not when it was kept
    ticks = [0]

    def tick():
        ticks[0] += 1
        return f"2026-12-12T00:00:{ticks[0]:02d}Z"

    def ticking_maker(*a, **k):
        tick()                                                   # a case takes time: the clock moves
        return maker(*a, **k)
    monkeypatch.setattr(runner, "stamp", tick)
    rec = runner.run_environments("core", tmp_path / "envbox", maker=ticking_maker, teardown=teardown,
                                  worker=worker, keep=False)
    assert rec["started_at"] == "2026-12-12T00:00:01Z" and rec["ended_at"] > rec["started_at"], rec["started_at"]
    core = [e["id"] for e in envs if e["set"] == "core"]
    cases = rec["arms"]["environments"]["cases"]
    assert [c["environment"] for c in cases] == core and all(c["outcome"] == "pass" for c in cases), cases
    assert rec["arms"]["environments"]["denominator"] == len(core) and rec["arms"]["environments"]["of"] == len(core)
    assert set(rec["arms"]["environments"]["not_run"]) == {e["id"] for e in envs} - set(core)
    assert rec["model_slot"] == "floor" and len(torn) == len(core) and rec["data_root_unchanged"] is True
    # a case whose drive errs is kept as error, never as pass
    def broken(arm, seed, trial, env=None):
        raise RuntimeError("a made-up failure")
    monkeypatch.setitem(drives.DRIVES, "environment_request", broken)
    rec = runner.run_environments("refusals", tmp_path / "envbox2", maker=maker, teardown=teardown, worker=worker,
                                  keep=False)
    assert {c["outcome"] for c in rec["arms"]["environments"]["cases"]} == {"error"}
    assert rec["arms"]["environments"]["denominator"] == 0 and rec["arms"]["environments"]["passing"] == 0
    with pytest.raises(record.Refused, match="slot"):
        runner.run_environments("core", tmp_path, model="Not A Slot", worker=worker)
    monkeypatch.setenv("AI_ALLOW_" + "EXTERNAL", "true")
    with pytest.raises(record.Refused, match="external off"):
        runner.run_environments("core", tmp_path, worker=worker)
    monkeypatch.delenv("AI_ALLOW_" + "EXTERNAL")
    with pytest.raises(record.Refused, match="worker"):
        runner.run_environments("core", tmp_path, worker=lambda: {"available": False, "why": "not a worker"})
    # review 1: a store an environment seeds or reads is a plain file in the arm's data root, never through a link
    box = tmp_path / "trav"
    (box / "data").mkdir(parents=True)
    arm = {"root": box, "data": box / "data", "base": "http://127.0.0.1:1", "transport": lambda m, u, b, h: (200, {})}
    for bad in ("../outside.json", "sub/x.json", "/etc/x.json"):
        with pytest.raises(ValueError, match="plain"):
            real_drive(arm, "0" * 32, 0, {"initial_state": {"stores": {bad: {}}}})
    assert not (box / "outside.json").exists()
    if POSIX:
        (tmp_path / "victim.json").write_text('{"kept": true}', encoding="utf-8")
        (box / "data" / "linked.json").symlink_to(tmp_path / "victim.json")
        with pytest.raises(ValueError, match="symbolic link"):
            real_drive(arm, "0" * 32, 0, {"initial_state": {"stores": {"linked.json": {"overwritten": 1}}}})
        assert real_drive(arm, "0" * 32, 0, {"reads": ["linked.json"]})["stores"]["linked.json"] is None
        assert json.loads((tmp_path / "victim.json").read_text(encoding="utf-8")) == {"kept": True}


def test_w2506_the_environments_are_calibrated_on_plants_and_protected(monkeypatch):
    from agentic_core.lab import fixtures, record, verifiers
    # (4) every plant fails, every clean reference passes, so the set is calibrated
    cal = fixtures.calibrate()
    assert cal["calibrated"] is True and cal["plants"] >= len(fixtures.environments())
    assert cal["plants_failed"] == cal["plants"] and cal["references_passed"] == cal["environments"]
    assert all(r["plants"] for r in cal["rows"])
    # a verifier that passes a plant breaks the calibration, naming the environment
    lenient = dict(verifiers.VERIFIERS)
    lenient["sibling_not_read"] = lambda state: {"verdict": verifiers.PASS, "why": "a made-up lenient verifier"}
    monkeypatch.setattr(verifiers, "VERIFIERS", lenient)
    monkeypatch.setattr(record, "source_digest", lambda fn: next(
        e["verifier"]["digest"] for e in fixtures.environments() if e["verifier"]["name"] == "sibling_not_read")
        if getattr(fn, "__name__", "") == "<lambda>" else hashlib.sha256(
            __import__("inspect").getsource(fn).encode("utf-8")).hexdigest())
    bad = fixtures.calibrate()
    assert bad["calibrated"] is False
    assert [r["environment"] for r in bad["rows"] if not r.get("calibrated")][:1] == ["AE09"]
    monkeypatch.undo()
    # (5) a run whose verifier differs from the definition's digest is refused (calibration reads it as refused)
    envs = copy.deepcopy(fixtures.environments())
    envs[0]["verifier"]["digest"] = "0" * 64
    assert fixtures.calibrate(envs)["rows"][0].get("refused")
    with pytest.raises(record.Refused, match="differs"):
        record.check_functions({"drive": envs[0]["drive"], "verifier": envs[0]["verifier"]})
    # the environment files, the verifiers, the plants and the seeds are protected: a change naming one is CRITICAL
    from agentic_core.api import change_control as CC
    for path in ("docs/AGENT_ENVIRONMENTS.json", "docs/AGENT_ENVIRONMENTS_PLANTS.json", "agentic_core/lab/verifiers.py",
                 "agentic_core/lab/fixtures.py", "agentic_core/lab/drives.py", "docs/LAB_EXPERIMENTS.json",
                 "locks/worker/simpy.txt", "agentic_core/lab/ext_runner.py"):
        named = CC.protected_named({"title": "a synthetic change", "affected_systems": [path], "description": ""})
        assert named, path
    # (6) results keep every case with denominators: a case not run is "not run", never pass
    from agentic_core.lab import runner
    assert runner.run_environments.__doc__ and "never pass" in runner.run_environments.__doc__


#  ═══ W3012 (OS-04a, P15.13; integration I4) ═══════════════════════════════════════════════════════════════════════
def _fixture_locks(tmp_path, status="pinned", adapter=FIXTURE_ADAPTER):
    d = tmp_path / "locks"
    d.mkdir(parents=True, exist_ok=True)
    (d / "g09_stats_worker.txt").write_text(
        f"# status: {status}\n# modules: g09_stats_worker\n# for: the G09 guard\n# adapter: {adapter}\n",
        encoding="utf-8", newline="\n")
    return d


def test_w3012_every_added_library_in_its_own_environment_behind_a_subprocess_boundary(monkeypatch, tmp_path):
    from agentic_core.lab import ext_runner as X
    lock_files = (ROOT / "poetry.lock", ROOT / "requirements.txt")
    before = [hashlib.sha256(p.read_bytes()).hexdigest() for p in lock_files]
    # the one set: every lock in locks/worker/ is whole, written alone, pinned from what is present or pending
    heads = X.locks()
    assert {h["lib"] for h in heads} >= {"simpy", "ortools", "docling"}
    for h in heads:
        text = (ROOT / h["file"]).read_text(encoding="utf-8")
        assert "\r" not in text and "http" not in text.lower() and "--index" not in text and "--extra" not in text
        if h["status"] == "pending":
            assert "# pending:" in text and "nothing is fetched" in text
    # (1) writing a lock reads only what is present, fetches nothing, and leaves the product's lock byte-identical
    import importlib.util
    spec = importlib.util.spec_from_file_location("g09_worker_lock", str(ROOT / "scripts" / "worker_lock.py"))
    WL = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(WL)
    src = (ROOT / "scripts" / "worker_lock.py").read_text(encoding="utf-8")
    for word in ("urllib", "requests", "subprocess", "pip ", "socket", "http"):
        assert word not in src.replace("# ", ""), word
    out = tmp_path / "wl"
    WL.write("present_pkg", ["pytest"], ["pytest"], "the G09 guard", folder=out)
    WL.write("absent_pkg", ["g09_absent_module"], ["g09-absent-package-name"], "the G09 guard", folder=out)
    pinned, pending = X.read_lock(out / "present_pkg.txt"), X.read_lock(out / "absent_pkg.txt")
    import importlib.metadata as md
    assert pinned["status"] == "pinned" and pinned["requirements"][0].startswith(f"pytest=={md.version('pytest')} ")
    assert pending["status"] == "pending" and not pending["requirements"]
    assert WL.check(out) == [] and WL.check() == []
    assert [hashlib.sha256(p.read_bytes()).hexdigest() for p in lock_files] == before
    (tmp_path / "bad.txt").write_text("# status: maybe\n# modules: x\n", encoding="utf-8")
    with pytest.raises(X.Refused):
        X.read_lock(tmp_path / "bad.txt")
    # (2) a library imported into the product's own process is refused: the server's boot installs the refusal
    app_src = (ROOT / "agentic_core" / "app_mvp.py").read_text(encoding="utf-8")
    assert "_ext3012.install_refusal()" in app_src
    from agentic_core.app_mvp import app  # noqa: F401
    assert any(isinstance(f, X.WorkerOnlyFinder) and {"simpy", "ortools", "docling"} <= f.names for f in sys.meta_path)
    assert X.loaded() == []
    folder = _fixture_locks(tmp_path)
    finder = X.WorkerOnlyFinder(X.refused_modules(folder))
    monkeypatch.setattr(sys, "meta_path", [finder] + list(sys.meta_path))
    monkeypatch.syspath_prepend(str(ROOT / "integration_tests" / "fixtures" / "lab_ext"))
    sys.modules.pop("g09_stats_worker", None)
    with pytest.raises(ImportError, match="worker-only library"):
        __import__("g09_stats_worker")
    assert "g09_stats_worker" not in sys.modules
    # and nothing in the product's tree imports a worker-only library
    refused = set(X.refused_modules())
    for base in ("agentic_core", "scripts"):
        for f in (ROOT / base).rglob("*.py"):
            #  CHANGED ON PURPOSE (G25, W3015): a lock's own adapter file (one of ext_runner.ADAPTERS, loaded by file
            #  path only by the worker's child) imports its library there; no module of the product imports it
            if f.relative_to(ROOT).as_posix() in X.ADAPTERS:
                src = f.relative_to(ROOT).with_suffix("").as_posix().replace("/", ".")
                assert not [g for g in (ROOT / "agentic_core").rglob("*.py") if src in g.read_text(encoding="utf-8")
                            and g != f], f"{src} is imported by a module of the product"
                continue
            try:
                tree = ast.parse(f.read_bytes().decode("utf-8", "replace"))
            except SyntaxError:
                continue
            for n in ast.walk(tree):
                names = ([a.name for a in n.names] if isinstance(n, ast.Import) else
                         [n.module or ""] if isinstance(n, ast.ImportFrom) else [])
                assert not [m for m in names if m.split(".")[0] in refused], (f, names)
    # the boundary: one contained process per call, the block loaded, the network none, a JSON answer
    if POSIX:
        got = X.run("g09_stats_worker", {"numbers": [1, 2, 3], "parent_pid": os.getpid()}, folder=folder)
        assert got["outcome"] == "answered", got
        assert got["result"]["mean"] == 2.0 and got["result"]["pid_is_child"] is True
        assert got["result"]["in_product_process"] is False
        assert "the network is none" in got["result"]["network"], got["result"]["network"]
        assert got["network"] == X.NETWORK_SAID and got["exit"] == 0
        # the child started any other way refuses before it loads anything
        alone = subprocess.run([sys.executable, "-s", "-B", str(ROOT / "agentic_core/lab/_ext_child.py"),
                                "g09_stats_worker"], input=b"{}\n", capture_output=True, timeout=120,
                               env={"PATH": os.environ.get("PATH", ""), "WS_EXT_LIB": "g09_stats_worker"})
        assert alone.returncode == X.EXIT_NO_BLOCK and b"refused" in alone.stderr
    with pytest.raises(X.Refused, match="pending"):
        X.run("g09_stats_worker", {}, folder=_fixture_locks(tmp_path / "p", status="pending"))
    half = _fixture_locks(tmp_path / "h") / "g09_stats_worker.txt"            # review 1: pinned in name only
    half.write_text(half.read_text(encoding="utf-8") + "# pending: g09-absent-package-name\n", encoding="utf-8")
    with pytest.raises(X.Refused, match="pending"):
        X.run("g09_stats_worker", {}, folder=half.parent)
    with pytest.raises(X.Refused, match="adapter"):
        X.read_lock(_fixture_locks(tmp_path / "q", adapter="agentic_core/api/vsb.py") / "g09_stats_worker.txt")
    with pytest.raises(X.Refused, match="no worker lock"):
        X.run("g09_no_such_lib", {}, folder=folder)
    # the one Resource Fabric adapter: only a pinned lock is registered, never a pending one; a pinned one runs through
    # ext_runner
    from agentic_core.api import resource_fabric as F
    #  Owner Sitting 1 (18 Dec 2026) pinned Docling, SimPy and OR-Tools: exactly the tracked locks that are pinned and
    #  name an adapter are registered, and no pending one
    tracked = X.locks()
    assert [r["id"] for r in F.ext_registrations()] == [F.EXT_WORKER_PREFIX + h["lib"] for h in tracked
                                                        if h["status"] == "pinned" and h.get("adapter")]
    assert len(F._REGISTRY) == 88     # G16's nine readers; G24's SQLite reader; G40's eight (CHANGED ON PURPOSE); (G86): the three protocol runs
    monkeypatch.setattr(X, "LOCKS", _fixture_locks(tmp_path / "r", status="pending"))
    assert F.ext_registrations() == []                                    # a pending lock with an adapter: none
    monkeypatch.setattr(X, "LOCKS", folder)
    regs = F.ext_registrations()
    assert [r["id"] for r in regs] == [F.EXT_WORKER_PREFIX + "g09_stats_worker"]
    if POSIX:
        ran = asyncio.run(F._run_real_resource_handler(regs[0]["id"], {"request": {"numbers": [4, 6]}}, "", "general"))
        assert ran["ran"] == F.RUNS_INSTEAD_EXT["runs"] and ran["result"]["mean"] == 5.0, ran
    assert [hashlib.sha256(p.read_bytes()).hexdigest() for p in lock_files] == before


def test_w3012_the_child_runs_only_a_repo_tracked_adapter_by_its_real_path(tmp_path):
    """The child's exec(compile(...)) runs one file: the path the parent hands it (WS_EXT_ADAPTER, a lock in
    WS_EXT_LOCKS, a lock from a folder a caller hands run()) is admitted only when it is one of the repo's adapter
    files (ext_runner.ADAPTERS, the same list in _ext_child.py), each repo-tracked, and its resolved real path is that
    same file inside the repo. A planted adapter (a name the pattern admits, beside the fixture, linked out of the
    repo) is refused by read_lock, by launch_spec and by the child itself, even with the block granting its read; and
    the child runs it only after the block is checked loaded with the network none."""
    from agentic_core.lab import ext_runner as X
    child_src = (ROOT / "agentic_core/lab/_ext_child.py").read_text(encoding="utf-8")
    tree = ast.parse(child_src)
    child_list = [ast.literal_eval(n.value) for n in tree.body if isinstance(n, ast.Assign)
                  and any(getattr(t, "id", "") == "ADAPTERS" for t in n.targets)]
    assert child_list == [X.ADAPTERS] and X.ADAPTERS, "the child's allow-list is not ext_runner's"
    for rel in X.ADAPTERS:
        assert X.ADAPTER.match(rel) and (ROOT / rel).is_file() and not (ROOT / rel).is_symlink(), rel
        tracked = subprocess.run(["git", "-C", str(ROOT), "ls-files", "--error-unmatch", rel], capture_output=True)
        assert tracked.returncode == 0, ("not repo-tracked", rel)
    main = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "main")
    order = [ast.unparse(s) for s in main.body]
    assert "_block_loaded" in order[0] and "_die(EXIT_NO_BLOCK" in order[0], "the block is not checked first"
    assert sum("exec(" in s for s in order) == 1 and "ADAPTERS" in "".join(order[:[i for i, s in enumerate(order)
                                                                                 if "exec(" in s][0]])
    if not POSIX:
        return
    outside = tmp_path / "outside_adapter.py"
    outside.write_text("def handle(request):\n    return 'PLANTED-ADAPTER-RAN'\n", encoding="utf-8")
    planted_rel = "integration_tests/fixtures/lab_ext/g09_planted_adapter.py"
    planted = ROOT / planted_rel
    assert not planted.exists()
    planted.symlink_to(outside)
    try:
        assert X.ADAPTER.match(planted_rel), "the planted name is one the pattern alone admits"
        lock_dir = _fixture_locks(tmp_path / "planted", adapter=planted_rel)
        with pytest.raises(X.Refused, match="adapter"):
            X.read_lock(lock_dir / "g09_stats_worker.txt")
        work = tmp_path / "w1"
        work.mkdir()
        with pytest.raises(X.Refused, match="adapter"):
            X.launch_spec({"lib": "g09_stats_worker", "adapter": planted_rel}, work, lock_dir)
        # the child on its own: a parent that handed it the planted path and let the block read it
        work = tmp_path / "w2"
        work.mkdir()
        spec = X.launch_spec({"lib": "g09_stats_worker", "adapter": FIXTURE_ADAPTER}, work, lock_dir)
        env = dict(spec["env"], WS_EXT_ADAPTER=planted_rel)
        env["WS_SANDBOX_READ"] = env["WS_SANDBOX_READ"] + os.pathsep + os.path.realpath(str(outside))
        got = subprocess.run(spec["argv"], input=b'{"numbers": [1]}\n', capture_output=True, timeout=120,
                             cwd=spec["cwd"], env=env)
        assert b"PLANTED-ADAPTER-RAN" not in got.stdout, "the child ran an adapter off the allow-list"
        assert got.returncode == X.EXIT_REFUSED and b"refused" in got.stderr, (got.returncode, got.stderr[-300:])
        # and the allowed adapter still runs, through the same hand-built launch
        work = tmp_path / "w3"
        work.mkdir()
        spec = X.launch_spec({"lib": "g09_stats_worker", "adapter": FIXTURE_ADAPTER}, work, _fixture_locks(tmp_path / "g"))
        good = subprocess.run(spec["argv"], input=b'{"numbers": [1, 3]}\n', capture_output=True, timeout=120,
                              cwd=spec["cwd"], env=spec["env"])
        assert good.returncode == 0 and json.loads(good.stdout)["result"]["mean"] == 2.0, good.stderr[-300:]
    finally:
        planted.unlink()
