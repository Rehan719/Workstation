"""G20 (merged round): Models - the native pool by slot, evaluation against the incumbent, promotion by a person. O04
(W2507, W2508 + the OSICAE rider; P12.7, P12.8) and OS-02a (W3005, W3006; P15.8, P15.9), with FU-2689 (P12.1 clause
1: every Resource Fabric registration declares a data class of ai/data_class.py) riding the lab round.

One guard per absorbed brief (test_w2507_, test_w2508_, test_w3005_, test_w3006_) and one for the rider row
(test_fu2689_), each driving its clauses. Nothing connects outward and no model is asked or downloaded: the local
runtime's list and descriptions are made-up stand-ins (monkeypatch), every lab run is a made-up kept record or is driven
with a made-up maker (no sandbox is made), and every comparison is on synthetic, held-out data inside the lab. A
promotion is approved only as a person approves one: W2111's capability.promote filed with Change Control and decided
by the Owner at the console (sign-in off, a terminal stood in), never by a machine. The Owner's switches are never set
for good: sign-in is turned on by monkeypatch only, and the outside switch is never set."""
from __future__ import annotations

import asyncio
import copy
import datetime
import hashlib
import json
import os
import pathlib
import re
import sys
import time

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
TTY = {"env": {}, "isatty": lambda fd: True, "ttyname": lambda fd: "/dev/pts/g20"}
EXECUTOR = {"username": "g20-an-administrator", "role": "admin", "user_id": "g20-admin-id"}
WORKER = (lambda: {"available": True, "why": "a made-up worker"})


def _in(hours: float = 1.0) -> str:
    return datetime.datetime.fromtimestamp(time.time() + hours * 3600, datetime.timezone.utc).strftime(
        "%Y-%m-%dT%H:%M:%SZ")


@pytest.fixture(scope="module")
def g20_client():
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
        c.portal.call(_stop)
        yield c


@pytest.fixture
def stores(monkeypatch, tmp_path):
    """The two capability stores, the lifecycle store and Change Control's and approvals' records, kept in tmp."""
    from agentic_core import config
    d = tmp_path / "g20_data"
    d.mkdir()
    #  the whole data root moved to tmp in place (undone with the test), never config.data_path wrapped: a module first
    #  imported under the wrapper kept it after the test, and its later reads went to this test's tmp (PR 486's CI)
    (d / "lab").mkdir()
    monkeypatch.setitem(config.settings.__dict__, "data_dir", str(d))
    from agentic_core.ai.native import model_resource as mr
    monkeypatch.setattr(mr, "_lifecycle_path", lambda: d / "model_lifecycle.json")
    from agentic_core.ops import approvals as A
    monkeypatch.setattr(A, "store_path", lambda: d / "ops_approvals.json")
    monkeypatch.delenv("AUTH_ENABLED", raising=False)
    monkeypatch.delenv("OLLAMA_MODEL", raising=False)
    for k in [k for k in os.environ if k.startswith("WS_MODEL_SLOT_")]:
        monkeypatch.delenv(k)
    return d


def _approve(action_id, targets, args, *, high=False, ratify=True):
    """W2111's exact kind filed and decided by the Owner at the console (sign-in off); a HIGH one ratified too."""
    from agentic_core.api import change_control as CC
    from agentic_core.ops import approvals as A
    env = A.machine_environment()[0]
    p = A.payload_for(action_id, list(targets), environment=env, expires_at=_in(), args=args)
    cid = asyncio.run(A.file_approval(p, None))["cca_id"]
    A.console_decide(cid, "approve", A.digest(p), **TTY)
    if high and ratify:
        A.console_ratify(cid, CC.body_digest(CC._load_change(cid)), **TTY)
    return cid


def _machine_decided(cid, how):
    """Plant a machine's (or a loop's) decision on a filed record, as Change Control would store one."""
    from agentic_core.api import change_control as CC

    def plant(c):
        c.update(status="approved", decision=how.get("decision", "approved"),
                 decision_source=how.get("source", "auto_approved"))
        c["audit_trail"].append({"event": "approved", "by": how.get("by", "system"), "by_verified": False,
                                 "via": how.get("source", "auto_approved"), "decided_by": how.get("source")})
        CC.stamp_decision_digest(c)
    CC._update_change(cid, plant)


def _file_only(action_id, targets, args):
    from agentic_core.ops import approvals as A
    env = A.machine_environment()[0]
    p = A.payload_for(action_id, list(targets), environment=env, expires_at=_in(), args=args)
    return asyncio.run(A.file_approval(p, None))["cca_id"]


def _env_run(run_id, slot, cases, *, set_version=None, calibrated=True, kind="environments", unchanged=True):
    from agentic_core.ai.native import pool
    from agentic_core.lab import fixtures
    sv = set_version if set_version is not None else fixtures.set_version()
    rows = [{"environment": e, "outcome": o, "why": "made up"} for e, o in cases.items()]
    #  review 1 (G20): a kept run carries the slot's tag by reference (as the runner writes it), read when it is made
    tag_ref = None if slot == "floor" else pool.tag_ref(pool.slot_tag(slot)["tag"])
    return {"run_id": run_id, "kind": kind, "experiment": "env:all", "model_slot": slot, "data": "synthetic",
            "model_tag_sha256": tag_ref, "stopped": False,
            "set_version": sv, "set_calibrated": calibrated, "data_root_unchanged": unchanged,
            "ended_at": "2026-12-12T12:00:00Z",
            "arms": {"environments": {"cases": rows, "passing": sum(o == "pass" for o in cases.values()),
                                      "denominator": len(rows), "of": len(rows)}}}


ALL_PASS = {f"AE{i:02d}": "pass" for i in range(1, 13)}


#  ═══ W2507 (O04, P12.7) ═══════════════════════════════════════════════════════════════════════════════════════════
def test_w2507_the_pool_is_keyed_by_slot_read_now_downloads_nothing_and_holds_merged_slots(g20_client, monkeypatch,
                                                                                            stores, tmp_path):
    """P12.7: (1) the dated register keyed by slot (role, licence named, date) beside its entries; the default local name
    left code and .env.example; no name added; runtime tags read at run time; (2) GET /pool (administrator) lists each
    slot with installed (read now), licence read vs named, role, quantisation, parameter size and the latest environment
    run with its set version; (3) not read is never not installed; (4) nothing downloads a model; (5) a planted merged
    slot is refused "held: the Owner's decision (MQ41)"."""
    from agentic_core.ai import gateway as G
    from agentic_core.ai.native import model_resource as mr, pool
    from agentic_core.api import native_ai as na
    from agentic_core.lab import record, runner
    from agentic_core.model_tag import MODEL_ID
    #  (1) the slots, one per dated entry, in its order
    slots = mr.candidate_slots()
    assert [s["slot"] for s in slots] == [f"lead_model_{i}" for i in range(1, len(mr.CANDIDATE_LEADS) + 1)]
    assert len(slots) == len(mr.CANDIDATE_LEADS) == 8
    for s, lead in zip(slots, mr.CANDIDATE_LEADS):
        assert s["licence_named"] == lead["licence"] and s["recorded_on"] == mr.CANDIDATE_LEADS_RECORDED
        assert s["role"] in ("local_general", "local_small", "local_tiny", "local_code") and s["entry"] == lead["id"]
    #  the default local name left code: unset, nothing is configured, in the resource and in the gateway
    assert mr.configured_default_local() is None
    assert G.ModelGateway().ollama_model is None
    for rel in ("agentic_core/ai/gateway.py", "agentic_core/ai/native/model_resource.py", ".env.example"):
        src = (ROOT / rel).read_bytes().decode("utf-8")
        assert not re.search(r'getenv\(\s*"OLLAMA_MODEL"\s*,\s*"[^"]+"', src), rel
        assert not re.search(r"^\s*OLLAMA_MODEL\s*=\s*\S", src, re.M), rel
    #  G20 review 2 - and nothing is asked of the runtime with no model named: a runtime that answers is not a model
    #  named (the stream's reachability), and the orchestrator's local call is a skip made before any request
    import importlib
    O = importlib.import_module("agentic_core.ai.native.orchestrator")      # the module (the package exports the instance)
    from agentic_core.organism.self_healing import self_healer
    import httpx as _hx

    class _NoRequest:
        def __init__(self, *a, **k):
            raise AssertionError("a request was made to the local runtime with no model named")
    with pytest.MonkeyPatch.context() as mp:
        mp.delenv("AI_DISABLE_LOCAL", raising=False)
        mp.delenv("OLLAMA_MODEL", raising=False)
        mp.setattr(self_healer, "is_open", lambda *a, **k: False)
        mp.setattr(mr, "ollama_up", lambda *a, **k: True)
        mp.setattr(mr, "ollama_recheck", lambda *a, **k: True)
        mp.setattr(mr, "effective_default_local", lambda *a, **k: None)
        assert G.in_house_reachable() is False, "a runtime with no model named was said reachable"
        mp.setattr(O, "_ungated", lambda *a, **k: None)
        mp.setattr(_hx, "AsyncClient", _NoRequest)
        mp.setattr(_hx, "Client", _NoRequest)
        with pytest.raises(O.ResourceSkipped, match="no local model is named"):
            asyncio.run(O.orchestrator._run_model("ollama", "a made-up prompt"))
        mp.setenv("OLLAMA_MODEL", "g20-the-owners-setting")
        assert G.in_house_reachable() is True
    monkeypatch.setenv("OLLAMA_MODEL", "g20-the-owners-setting")
    assert mr.configured_default_local() == "g20-the-owners-setting"
    monkeypatch.delenv("OLLAMA_MODEL")
    #  no name beyond the dated register: the pool's files name none, and model_resource.py names only the register's
    for rel in ("agentic_core/ai/native/pool.py", "agentic_core/api/native_ai.py", "agentic_core/lab/drives.py",
                "agentic_core/capability_lifecycle.py", "apps/workstation-superapp/src/pages/developers/PoolPanel.tsx",
                "apps/workstation-superapp/src/pages/developers/PoolPanel.fixture.json", "docs/LAB_EXPERIMENTS.json"):
        assert not MODEL_ID.findall((ROOT / rel).read_text(encoding="utf-8")), rel
    src = (ROOT / "agentic_core/ai/native/model_resource.py").read_text(encoding="utf-8")
    reg_text = json.dumps(mr.CANDIDATE_LEADS)
    assert sorted(set(MODEL_ID.findall(src))) == sorted(set(MODEL_ID.findall(reg_text))), "a name beyond the register"
    #  runtime tags read at run time: the Owner's setting, else the register's recorded tag, else none (refused)
    assert pool.slot_tag("lead_model_1")["tag"] == mr.CANDIDATE_LEADS[0]["runtime_tag"]
    assert pool.slot_tag("lead_model_2")["tag"] is None
    with pytest.raises(pool.Refused, match="no runtime tag"):
        pool.slot_tag_for_run("lead_model_2")
    monkeypatch.setenv(pool.setting_name("lead_model_2"), "g20-made-up-tag:q4")
    assert pool.slot_tag_for_run("lead_model_2") == "g20-made-up-tag:q4"

    #  the lab's --model SLOT: the arm's own server is given the slot's tag, read now; a name is never a slot
    from agentic_core.lab import fixtures
    env1 = [e for e in fixtures.environments() if e["id"] == "AE01"]
    got = {}

    def maker(root, arm, setting, seed, serve=False, model_tag=None):
        got["tag"] = model_tag
        box = pathlib.Path(root) / arm
        (box / "data").mkdir(parents=True, exist_ok=True)
        ref = fixtures.REFERENCES["tool_choice"]
        return {"root": box, "code": box, "data": box / "data", "marker": {"synthetic": True},
                "base": "http://127.0.0.1:1", "transport": lambda m, u, b, h: (ref["status"], ref["response"])}
    rec = runner.run_environments("core", tmp_path / "w2507", model="lead_model_2", maker=maker,
                                  teardown=lambda a: True, worker=WORKER, envs=env1, keep=False)
    assert got["tag"] == "g20-made-up-tag:q4" and rec["model_slot"] == "lead_model_2" and rec["shadow"] is True
    with pytest.raises(record.Refused, match="no runtime tag"):
        runner.run_environments("core", tmp_path / "w2507b", model="lead_model_3", maker=maker,
                                teardown=lambda a: True, worker=WORKER, envs=env1, keep=False)

    #  (2) and (3) GET /pool, administrator only, read now
    lic = "Apache License\nVersion 2.0, a made-up stand-in"
    tag1 = mr.CANDIDATE_LEADS[0]["runtime_tag"]
    reading = {"now": {"read": True, "read_at": "T-g20", "models": [
        {"name": tag1, "routing_name": tag1, "quantization_level": "Q4_K_M", "parameter_size": "4.7B",
         "licence": {"first_line": "Apache License", "chars": len(lic), "sha256": hashlib.sha256(lic.encode()).hexdigest()}}]}}
    monkeypatch.setattr(mr, "describe_installed", lambda show=True: reading["now"])
    kept = [_env_run("lab-env-g20a", "lead_model_1", ALL_PASS)]
    monkeypatch.setattr(record, "all_runs", lambda: kept)
    r = g20_client.get("/api/v1/native-ai/pool")
    assert r.status_code == 200, r.text[:300]
    body = r.json()
    by = {s["slot"]: s for s in body["slots"]}
    assert len(by) == 8 and body["evidence_level"] == "configuration"
    one = by["lead_model_1"]
    assert (one["installed"], one["quantisation"], one["parameter_size"]) == (True, "Q4_K_M", "4.7B")
    assert (one["licence_named"], one["licence_read"], one["licence_family"]) == ("Apache-2.0", True, "Apache License")
    assert one["latest_environment_run"]["run_id"] == "lab-env-g20a"
    assert one["latest_environment_run"]["set_version"] == fixtures.set_version()
    assert by["lead_model_2"]["installed"] is False                   # its tag (the setting) is not in the list read
    assert by["lead_model_3"]["installed"] is None and by["lead_model_3"]["installed_basis"].startswith("NOT CHECKED")
    assert not MODEL_ID.findall(json.dumps(body)), "the pool's answer names a model"
    reading["now"] = {"read": False, "read_at": "T-g20b", "models": [], "basis": "NOT READ: the runtime did not answer"}
    body = g20_client.get("/api/v1/native-ai/pool").json()
    for s in body["slots"]:
        assert s["installed"] is not False, ("not read was said as not installed", s["slot"], s["installed_basis"])
    assert body["slots"][0]["installed"] is None and body["slots"][0]["installed_basis"].startswith("NOT READ")
    reading["now"] = {"read": True, "read_at": "T-g20c", "models": []}
    assert g20_client.get("/api/v1/native-ai/pool").json()["slots"][0]["installed"] is False
    #  the administrator's read: the route asks for require_admin
    from agentic_core.auth.core import require_admin
    route = [x for x in na.router.routes if getattr(x, "path", "") == na.router.prefix + "/pool"][0]
    assert require_admin in [d.dependency for d in route.dependencies]

    #  (4) nothing downloads: the pool's code asks the runtime to list and describe only
    for rel in ("agentic_core/ai/native/pool.py",):
        code = (ROOT / rel).read_text(encoding="utf-8")
        for word in ("/api/pull", "/api/push", "/api/create", "/api/copy", "/api/delete", "httpx", "urllib", "requests"):
            assert word not in code, (rel, word)
    pool_src = __import__("inspect").getsource(na.model_pool)
    assert "pull" not in pool_src and "describe_installed" in pool_src

    #  (5) merging and training: held, never pooled or run
    for planted in ({"slot": "lead_model_9", "kind": "merged"}, {"slot": "lead_model_10", "derived_from": ["lead_model_1"]},
                    {"slot": "lead_model_merged_1"}, {"slot": "lead_model_11", "kind": "lora"}):
        with pytest.raises(pool.Refused, match=re.escape(pool.HELD_MQ41)):
            pool.slots(extra=[planted])
    with pytest.raises(pool.Refused, match="lead_model_<n>"):
        pool.slots(extra=[{"slot": "a-model-name-9b"}])


#  ═══ W2508 (O04, P12.8) and the OSICAE rider ══════════════════════════════════════════════════════════════════════
def _promotable(monkeypatch, model, digest="sha256:g20aaaa"):
    from agentic_core.ai.native import model_resource as mr, pool
    from agentic_core.api import native_ai as na
    monkeypatch.setattr(mr, "local_models", lambda: [model])
    monkeypatch.setattr(mr, "local_model_digest", lambda name: digest if name == model else None)
    text = "G20 MADE-UP LICENCE TEXT"
    monkeypatch.setattr(mr, "describe_installed_one", lambda name: {
        "name": name, "show_read": True, "show_basis": None, "licence": {
            "first_line": text, "chars": len(text), "sha256": hashlib.sha256(text.encode()).hexdigest()}})
    monkeypatch.setenv(pool.setting_name("lead_model_1"), model)
    st = mr.lifecycle_state()
    st["evaluations"].append({"model": model, "can_serve": True, "control": {"marker_absent": True},
                              "probe_set": {"version": na._EVAL_PROBE_SET_VERSION, "digest": na._eval_probe_digest()},
                              "serving": {"identity": digest}, "at": "2026-12-12T10:00:00Z"})
    mr.save_lifecycle(st)


def test_w2508_a_slot_serves_by_default_only_on_environment_evidence_no_worse_and_a_persons_approval(
        g20_client, monkeypatch, stores, tmp_path):
    """P12.8: (1) promote needs environment-set runs of the candidate slot and the incumbent on the current set version,
    both calibrated, and refuses when the candidate fails a case the incumbent passes (naming the cases) or is
    dominated; (2) the record names both runs' ids and digests; (3) a shadow run is the environment set only; (4) E2:
    routing compared the same way, only the floor arm on a machine with no local model; (5) the page shows the pool
    panel (held). The rider (P15.9, models): the promotion needs the person's capability.promote naming the slot, the
    build digest and both runs; the route refuses without it."""
    from agentic_core.ai.native import model_resource as mr, pool
    from agentic_core.api import native_ai as na
    from agentic_core.lab import record, runner, drives, verifiers, fixtures
    from agentic_core.ops import approvals as A
    #  (1) the evidence, read from kept runs
    model = "g20-candidate-model"
    _promotable(monkeypatch, model)
    sv = fixtures.set_version()
    cand = _env_run("lab-env-g20cand", "lead_model_1", ALL_PASS)
    inc = _env_run("lab-env-g20inc", "floor", ALL_PASS)
    runs = [cand, inc]
    monkeypatch.setattr(record, "all_runs", lambda: runs)
    ok = pool.promotion_evidence("lead_model_1", cand["run_id"], inc["run_id"])
    assert ok["candidate_run"] == {"run_id": cand["run_id"], "digest": A.digest(cand), "passing": 12, "of": 12}
    assert ok["incumbent_run"]["digest"] == A.digest(inc) and ok["incumbent"] == "floor"
    cases = [
        ({**ALL_PASS, "AE03": "fail", "AE09": "error"}, None, True, "AE03, AE09"),          # the cases are named
        (ALL_PASS, {"version": 0, "digest": "an older set"}, True, "not on the current set version"),
        (ALL_PASS, None, False, "not calibrated"),
    ]
    for c_cases, c_sv, c_cal, words in cases:
        bad = _env_run("lab-env-g20bad", "lead_model_1", c_cases, set_version=c_sv, calibrated=c_cal)
        runs[:] = [bad, inc]
        with pytest.raises(pool.Refused) as x:
            pool.promotion_evidence("lead_model_1", bad["run_id"], inc["run_id"])
        assert words in str(x.value), (words, str(x.value))
    #  dominated by the incumbent (it passes more), and an incumbent's run on another set version
    weak_inc = _env_run("lab-env-g20inc2", "floor", {**ALL_PASS})
    cand_less = _env_run("lab-env-g20less", "lead_model_1", {k: v for k, v in ALL_PASS.items() if k != "AE12"})
    runs[:] = [cand_less, weak_inc]
    with pytest.raises(pool.Refused, match="AE12"):
        pool.promotion_evidence("lead_model_1", cand_less["run_id"], weak_inc["run_id"])
    runs[:] = [cand, _env_run("lab-env-g20old", "floor", ALL_PASS, set_version={"version": 0, "digest": "x"})]
    with pytest.raises(pool.Refused, match="another version do not count"):
        pool.promotion_evidence("lead_model_1", cand["run_id"], "lab-env-g20old")
    runs[:] = [cand, _env_run("lab-env-g20slot", "lead_model_2", ALL_PASS)]
    with pytest.raises(pool.Refused, match="not floor"):
        pool.promotion_evidence("lead_model_1", cand["run_id"], "lab-env-g20slot")
    #  G20 review 2 - a run that is not synthetic, that changed the data root, or that is not an environment-set run is
    #  not evidence (the candidate's or the incumbent's)
    for bad in ({**_env_run("lab-env-g20cust", "lead_model_1", ALL_PASS), "data": "a customer's records"},
                _env_run("lab-env-g20root", "lead_model_1", ALL_PASS, unchanged=False)):
        runs[:] = [bad, inc]
        with pytest.raises(pool.Refused, match="not a synthetic run that left the data root unchanged"):
            pool.promotion_evidence("lead_model_1", bad["run_id"], inc["run_id"])
    runs[:] = [cand, _env_run("lab-env-g20kind", "floor", ALL_PASS, kind="experiment")]
    with pytest.raises(pool.Refused, match="not an environment-set run"):
        pool.promotion_evidence("lead_model_1", cand["run_id"], "lab-env-g20kind")
    runs[:] = [cand, inc]

    #  the route, in order: no slot, no runs, no approval, then a person's approval
    def promote(**kw):
        return g20_client.post("/api/v1/native-ai/lifecycle/promote", json={"model": model, **kw})
    r = promote()
    assert r.status_code == 409 and "names the candidate's slot" in r.json()["detail"], r.text[:300]
    r = promote(slot="lead_model_1")
    assert r.status_code == 409 and "two kept environment runs" in r.json()["detail"], r.text[:300]
    r = promote(slot="lead_model_3", candidate_run=cand["run_id"], incumbent_run=inc["run_id"])
    assert r.status_code == 409 and "not the runtime tag of the slot" in r.json()["detail"], r.text[:300]
    r = promote(slot="lead_model_1", candidate_run=cand["run_id"], incumbent_run=inc["run_id"])
    assert r.status_code == 409 and "a person's act" in r.json()["detail"], r.text[:300]
    assert mr.lifecycle_state()["default_local"] is None, "promoted without a person's approval"
    args = na.promotion_args2508("lead_model_1", "sha256:g20aaaa", ok)
    #  the rider: an approval naming another build, or a machine's decision, is refused and nothing is promoted
    other = _approve("capability.promote", ["lead_model_1"], {**args, "build_digest": "sha256:g20-another-build"})
    r = promote(slot="lead_model_1", candidate_run=cand["run_id"], incumbent_run=inc["run_id"], approval_id=other)
    assert r.status_code == 409 and "not_exact" in r.json()["detail"], r.text[:300]
    machine = _file_only("capability.promote", ["lead_model_1"], args)
    _machine_decided(machine, {"source": "auto_approved", "decision": "auto_approved"})
    r = promote(slot="lead_model_1", candidate_run=cand["run_id"], incumbent_run=inc["run_id"], approval_id=machine)
    assert r.status_code == 409 and "not_a_person" in r.json()["detail"], r.text[:300]
    assert mr.lifecycle_state()["default_local"] is None
    cid = _approve("capability.promote", ["lead_model_1"], args)
    r = promote(slot="lead_model_1", candidate_run=cand["run_id"], incumbent_run=inc["run_id"], approval_id=cid)
    assert r.status_code == 200, r.text[:400]
    out = r.json()
    assert out["promoted"] == model and out["slot"] == "lead_model_1" and out["approval_id"] == cid
    #  (2) the promotion record names both runs, by id and digest, and the person's approval
    ev = [e for e in mr.lifecycle_state()["events"] if e["event"] == "promoted"][-1]
    assert ev["environment_runs"]["candidate"]["run_id"] == cand["run_id"]
    assert ev["environment_runs"]["incumbent"]["digest"] == A.digest(inc)
    assert ev["approval_id"] == cid and ev["decided_by"] == A.CONSOLE and ev["slot"] == "lead_model_1"
    #  the approval is single use
    st = mr.lifecycle_state()
    st["default_local"] = None
    mr.save_lifecycle(st)
    r = promote(slot="lead_model_1", candidate_run=cand["run_id"], incumbent_run=inc["run_id"], approval_id=cid)
    assert r.status_code == 409 and "used" in r.json()["detail"], r.text[:300]

    #  (3) a shadow run is the environment set only: no product route runs the lab, and no request path reads a slot's
    #  setting, so no person's request is served by a candidate
    for f in (ROOT / "agentic_core").rglob("*.py"):
        rel = f.relative_to(ROOT).as_posix()
        code = f.read_bytes().decode("utf-8", "replace")
        if rel not in ("agentic_core/ai/native/pool.py", "agentic_core/lab/runner.py", "agentic_core/api/native_ai.py"):
            #  the slot's tag is read by the lab's runner (a shadow arm) and the promotion's check only
            assert not re.search(r"(?:getenv|environ)[^\n]*(?:WS_MODEL_SLOT_|SETTING_PREFIX)|slot_tag", code), rel
        if rel.startswith("agentic_core/api/"):
            assert "lab import runner" not in code and "lab.runner" not in code, rel
    assert "slot_tag" not in (ROOT / "agentic_core/ai/gateway.py").read_text(encoding="utf-8")
    assert "slot_tag" not in (ROOT / "agentic_core/ai/native/orchestrator.py").read_text(encoding="utf-8")

    #  (4) E2: the routing tie-break, its current setting against one alternative, on the environment set
    defn = record.experiment("E2")
    assert defn["kind"] == "comparison" and defn["arms_are"] == "settings" and defn["data"] == "synthetic"
    assert defn["baseline"]["setting"] == "tie_break=ruled"
    record.check_functions(defn)

    def maker(root, arm, setting, seed, serve=False):
        assert setting == "HEAD", "a setting arm's sandbox is made from HEAD"
        box = pathlib.Path(root) / arm
        box.mkdir(parents=True, exist_ok=True)
        return {"root": box, "code": box, "data": box, "marker": {"synthetic": True}}
    monkeypatch.setattr(mr, "local_models", lambda: [])
    rec = runner.run_experiment("E2", tmp_path / "e2a", maker=maker, teardown=lambda a: True, worker=WORKER, keep=False)
    assert {t["outcome"] for t in rec["trials"] if t["arm"] == "baseline"} == {"pass"}
    cand_trials = [t for t in rec["trials"] if t["arm"] == "candidate_1"]
    assert cand_trials and {t["outcome"] for t in cand_trials} == {"not run"}
    assert "only the floor arm runs" in cand_trials[0]["why"]
    assert record.compare(defn, record.arms_of([rec]))["verdict"] == record.KEEP_INCUMBENT
    monkeypatch.setattr(mr, "local_models", lambda: ["g20-a", "g20-b"])
    rec = runner.run_experiment("E2", tmp_path / "e2b", maker=maker, teardown=lambda a: True, worker=WORKER, keep=False)
    assert {t["outcome"] for t in rec["trials"]} == {"pass"}
    cmp_ = record.compare(defn, record.arms_of([rec]))
    assert cmp_["verdict"] == record.KEEP_INCUMBENT and cmp_["weighted_total"] is None
    st = drives.e2_routing_tie_break({"setting": "tie_break=headroom_first"}, "0" * 32, 0)
    assert len(st["cases"]) == len(fixtures.environments()) and verifiers.e2_route_holds(st)["verdict"] == "PASS"
    assert verifiers.e2_route_holds({"cases": [{"environment": "AE06", "data_class": "special", "first": "x",
                                                "first_local": False}]})["verdict"] == "FAIL"
    with pytest.raises(ValueError):
        drives.e2_routing_tie_break({"setting": "tie_break=summed"}, "0" * 32, 0)

    #  (5) the page draws the pool panel, held
    page = (ROOT / "apps/workstation-superapp/src/pages/developers/NativeAI.tsx").read_text(encoding="utf-8")
    panel = (ROOT / "apps/workstation-superapp/src/pages/developers/PoolPanel.tsx").read_text(encoding="utf-8")
    assert "<PoolPanel />" in page and "from './PoolPanel'" in page
    assert "who.review === true || who.role === 'admin'" in panel and "/api/v1/native-ai/pool" in panel
    assert "promotes nothing" in panel and "method:" not in panel


#  ═══ W3005 (OS-02a, P15.8) ════════════════════════════════════════════════════════════════════════════════════════
def _arm(run_id, passing, *, sv="set-1", cal=True, data="synthetic", **extra):
    return {"run_id": run_id, "set_version": sv, "calibrated": cal, "data": data,
            "measures": {"passing_fraction": passing}, **extra}


ENGINE = {"assumptions": ["a synthetic case set"], "units": "seconds", "boundary_conditions": ["closed system"],
          "solver": "a declared solver", "limits": ["CPU only"], "fabric_run": True}


def test_w3005_every_kind_is_evaluated_against_its_incumbent_with_no_weighted_total(g20_client, monkeypatch, stores,
                                                                                    tmp_path):
    """P15.8: (1) a planted weighted-total field is refused (the register, a comparison, an evaluation); (2) when nothing
    dominates the record says keep the incumbent; (3) a shell-requiring agent is never evaluated (refused before any
    run); (4) a model's description of a simulation is not a run. A run on another set version does not count; the data
    is synthetic only; GET /cell/lifecycle (the administrator's) lists each lead's derived state, basis, gap and
    evidence ids, and runs nothing."""
    from agentic_core import capability_lifecycle as cl
    from agentic_core.lab import record
    lead = {"lead_id": "lead_model_1", "kind": "model"}
    #  (1) planted weighted fields
    reg = json.loads((ROOT / "docs/LAB_EXPERIMENTS.json").read_text(encoding="utf-8"))
    for where in ("criteria", "top"):
        bad = copy.deepcopy(reg)
        e = bad["experiments"][-1]
        if where == "criteria":
            e["criteria"]["weights"] = {"passing_fraction": 7}
        else:
            e["weighted_total"] = 1
        bad["digest"] = record.digest_of(bad["experiments"])
        p = tmp_path / f"reg_{where}.json"
        p.write_text(json.dumps(bad), encoding="utf-8")
        with pytest.raises(record.Refused, match="no weighted total"):
            record.load_register(p)
    defn = record.experiment("E2")
    with pytest.raises(record.Refused, match="no weighted total"):
        record.compare(defn, {"baseline": {"measures": {"passing_fraction": 1, "total": 3}}})
    with pytest.raises(cl.Refused, match="no weighted total"):
        cl.evaluate(lead, _arm("r1", 1.0), _arm("r2", 1.0), incumbent_ref="floor",
                    criteria={"objectives": [{"name": "passing_fraction", "direction": "maximise", "rank": 1}]})
    with pytest.raises(record.Refused, match="lead_id and incumbent_ref"):
        record.check_definition({"id": "EX", "lead_id": "a model's name"})
    #  (2) keep the incumbent when nothing dominates; a better lead dominates, and a person still decides
    same = cl.evaluate(lead, _arm("r1", 1.0), _arm("r2", 1.0), incumbent_ref="floor")
    assert same["verdict"] == record.KEEP_INCUMBENT and same["calibrated"] is True
    assert same["set_version"] == same["incumbent_set_version"] == "set-1"
    better = cl.evaluate(lead, _arm("r3", 1.0), _arm("r4", 0.5), incumbent_ref="floor")
    assert better["verdict"].startswith("a candidate dominates") and "a person decides" in better["verdict"]
    assert "promote" not in json.dumps({k: v for k, v in better.items() if k != "said"}).lower()
    #  a run on another set version, or not calibrated, or not synthetic, does not count
    for la, ia, words in ((_arm("r5", 1.0, sv="set-2"), _arm("r6", 1.0), "different set versions"),
                          (_arm("r5", 1.0, cal=False), _arm("r6", 1.0), "calibrated"),
                          (_arm("r5", 1.0, data="a customer's records"), _arm("r6", 1.0), "synthetic")):
        with pytest.raises(cl.Refused, match=words):
            cl.evaluate(lead, la, ia, incumbent_ref="floor")
    #  (3) a shell-requiring agent: refused before any run
    agent = {"lead_id": "lead_agent_1", "kind": "agent", "requires": {"shell": True}}
    assert "refused before any run" in cl.refuse_before_run(agent)
    with pytest.raises(cl.Refused, match="shell sandbox"):
        cl.evaluate(agent, _arm("r7", 1.0), _arm("r8", 1.0), incumbent_ref="floor")
    assert cl.refuse_before_run({"lead_id": "lead_agent_2", "kind": "agent", "requires": {"shell": False}}) is None
    #  (4) an engine's arm is a recorded fabric run; a description of a simulation is not one
    eng = {"lead_id": "lead_engine_1", "kind": "engine"}
    described = {"run_id": "r9", "description": "the model says the simulation converged", "set_version": "set-1",
                 "calibrated": True, "data": "synthetic"}
    with pytest.raises(cl.Refused, match="description of a simulation is not a run"):
        cl.evaluate(eng, described, _arm("r10", 1.0, **ENGINE), incumbent_ref="lead_engine_0")
    with pytest.raises(cl.Refused, match="not a run"):
        cl.evaluate(eng, {**described, **ENGINE}, _arm("r10", 1.0, **ENGINE), incumbent_ref="lead_engine_0")
    with pytest.raises(cl.Refused, match="not a kept run"):
        cl.evaluate(lead, {"description": "it would pass"}, _arm("r10", 1.0), incumbent_ref="floor")
    done = cl.evaluate(eng, _arm("r11", 1.0, **ENGINE), _arm("r12", 1.0, **ENGINE), incumbent_ref="lead_engine_0")
    assert done["verdict"] == record.KEEP_INCUMBENT
    #  kept, append-only, and its digest is its own
    cl.record_evaluation(same)
    tampered = dict(same, verdict="a candidate dominates the baseline")
    with pytest.raises(cl.Refused, match="digest is not its own"):
        cl.record_evaluation(tampered)
    assert [e["digest"] for e in cl.evaluations("lead_model_1")] == [same["digest"]]
    #  GET /cell/lifecycle: the derived state, its basis, gap and evidence ids, for the administrator; reads only
    r = g20_client.get("/api/v1/resources/cell/lifecycle")
    assert r.status_code == 200, r.text[:300]
    rows = {x["lead_id"]: x for x in r.json()["leads"]}
    assert rows["lead_model_1"]["state"] == "evaluated" and rows["lead_model_1"]["evidence"] == [same["digest"]]
    assert rows["lead_model_2"]["state"] == "held" and "weight format" in rows["lead_model_2"]["basis"]
    assert all(x["gap_ref"] and x["basis"] for x in rows.values())
    from agentic_core.api import instrument_cell as IC
    from agentic_core.auth.core import require_admin
    route = [x for x in IC.router.routes if getattr(x, "path", "") == IC.router.prefix + "/lifecycle"][0]
    assert require_admin in [d.dependency for d in route.dependencies]


#  ═══ W3006 (OS-02a, P15.9) ════════════════════════════════════════════════════════════════════════════════════════
def test_w3006_promotion_is_a_persons_act_and_retirement_never_deletes(g20_client, monkeypatch, stores, tmp_path):
    """P15.9: (1) an auto-approved, marker-approved, loop-approved or biobus-approved record is refused; (2) a digest
    difference is refused (one byte), and a second use; (3) no scheduler, watch or lab path reaches promotion (static);
    (4) a retired lead stays readable and can be reinstated. capability.retire is HIGH: refused without the Board's
    ratification of another person's approval. The native retire of the promoted default needs capability.retire;
    any other model's stays the administrator's act. record-decision is the one writer of a lead row's decisions."""
    from agentic_core import capability_lifecycle as cl
    from agentic_core.api import change_control as CC
    from agentic_core.ops import approvals as A
    ev = cl.evaluate({"lead_id": "lead_library_1", "kind": "library"}, _arm("q1", 1.0), _arm("q2", 0.5),
                     incumbent_ref="lead_library_0")
    cl.record_evaluation(ev)
    lid = "lead_library_1"
    args = {"lead_id": lid, "kind": "library", "evidence_digests": [ev["digest"]]}
    #  (1) a machine's decision, in each of its forms, is refused, and nothing is recorded
    for how in ({"source": "auto_approved", "decision": "auto_approved"},
                {"source": "auto_approved_immune_defence"},
                {"source": "model_marker", "by": "cca_ai_model_marker"},
                {"source": "biobus", "by": "biobus"},
                {"source": "admin_override", "by": "loop:g20-a-loop-principal"}):
        cid = _file_only("capability.promote", [lid], args)
        _machine_decided(cid, how)
        with pytest.raises(cl.Refused, match="not_a_person"):
            cl.promote(lid, cid, args=args, evidence_now=[ev["digest"]], executor=EXECUTOR)
    assert cl.decisions(lid) == []
    #  a request that a person has not decided is not an approval
    pending = _file_only("capability.promote", [lid], args)
    with pytest.raises(cl.Refused):
        cl.promote(lid, pending, args=args, evidence_now=[ev["digest"]], executor=EXECUTOR)
    #  (2) a digest one byte different: in the evidence now, and in the approved arguments
    cid = _approve("capability.promote", [lid], args)
    one_off = ev["digest"][:-1] + ("0" if ev["digest"][-1] != "0" else "1")
    with pytest.raises(cl.Refused, match="digest difference"):
        cl.promote(lid, cid, args=args, evidence_now=[one_off], executor=EXECUTOR)
    with pytest.raises(cl.Refused, match="digest difference"):
        cl.promote(lid, cid, args={**args, "evidence_digests": [one_off]}, evidence_now=[ev["digest"]],
                   executor=EXECUTOR)
    with pytest.raises(cl.Refused, match="not_exact"):
        cl.promote(lid, cid, args={**args, "kind": "library", "note": "one more key"}, evidence_now=[ev["digest"]],
                   executor=EXECUTOR)
    #  the executor is never the approver
    with pytest.raises(cl.Refused, match="executor"):
        cl.promote(lid, cid, args=args, evidence_now=[ev["digest"]], executor=None)
    d = cl.promote(lid, cid, args=args, evidence_now=[ev["digest"]], executor=EXECUTOR)
    assert d["decided_by_kind"] == cl.PERSON and d["decided_by"] == A.CONSOLE and d["approval_id"] == cid
    with pytest.raises(cl.Refused, match="used"):
        cl.promote(lid, cid, args=args, evidence_now=[ev["digest"]], executor=EXECUTOR)
    lead = {"lead_id": lid, "kind": "library", "recorded_by": cl.RECORDED_BY, "code_licence_class": "permissive",
            "requires": {}}
    assert cl.derive(lead, present=True, evaluations=cl.evaluations(), decisions=cl.decisions())["state"] == "incumbent"
    #  HIGH: capability.retire needs the Board's ratification of the person's approval
    rargs = {"lead_id": lid, "kind": "library"}
    unratified = _approve("capability.retire", [lid], rargs, high=True, ratify=False)
    with pytest.raises(cl.Refused, match="not_ratified"):
        cl.retire(lid, unratified, args=rargs, executor=EXECUTOR)
    rid = _approve("capability.retire", [lid], rargs, high=True)
    assert CC.effective_tier(CC._load_change(rid)) == "HIGH"
    cl.retire(lid, rid, args=rargs, executor=EXECUTOR)
    #  (4) a retired lead stays readable, its evidence and decisions kept, and can be reinstated
    st = cl.derive(lead, present=True, evaluations=cl.evaluations(), decisions=cl.decisions())
    assert st["state"] == "retired"
    assert [x["kind"] for x in cl.decisions(lid)] == ["promote", "retire"] and cl.evaluations(lid)
    cl.reinstate(lid, by="the Owner")
    assert [x["kind"] for x in cl.decisions(lid)] == ["promote", "retire", "reinstate"]
    assert cl.derive(lead, present=True, evaluations=cl.evaluations(),
                     decisions=cl.decisions())["state"] == "incumbent"
    #  the store only grows: a write that would drop a decision is refused
    before = cl._store(cl.DECISIONS_STORE).read_bytes()
    assert cl.count_guard({"rows": cl.decisions()}, {"rows": cl.decisions()[:-1]}, ("rows",))
    assert cl._store(cl.DECISIONS_STORE).read_bytes() == before
    src = (ROOT / "agentic_core/capability_lifecycle.py").read_text(encoding="utf-8")
    for word in ("unlink(", "os.remove", ".pop(", "del rows", "rmtree"):
        assert word not in src.split("# ── W3005")[1], word

    #  (3) no scheduler, watch or lab path reaches promote or retire: only the administrator's routes call them
    callers = []
    for f in list((ROOT / "agentic_core").rglob("*.py")) + list((ROOT / "scripts").rglob("*.py")):
        rel = f.relative_to(ROOT).as_posix()
        code = f.read_bytes().decode("utf-8", "replace")
        if re.search(r"\b(?:_cl|cl|capability_lifecycle)\.(?:promote|retire)\(", code):
            callers.append(rel)
    assert sorted(callers) == ["agentic_core/api/native_ai.py"], callers
    for rel in ("agentic_core/organism", "agentic_core/lab"):
        for f in (ROOT / rel).rglob("*.py"):
            code = f.read_text(encoding="utf-8", errors="replace")
            assert "capability.promote" not in code and "claim_exact" not in code, f
    watch_src = (ROOT / "scripts/capability_watch.py").read_text(encoding="utf-8")
    assert "claim_exact" not in watch_src and "cl.promote" not in watch_src

    #  the native retire: the promoted default needs capability.retire; another model stays the administrator's act
    from agentic_core.ai.native import model_resource as mr, pool
    model = "g20-retire-model"
    _promotable(monkeypatch, model, digest="sha256:g20rrrr")
    st = mr.lifecycle_state()
    st.update(default_local=model, default_local_digest="sha256:g20rrrr")
    mr.save_lifecycle(st)
    r = g20_client.post("/api/v1/native-ai/lifecycle/retire", json={"model": model})
    assert r.status_code == 409 and "capability.retire" in r.json()["detail"], r.text[:300]
    assert mr.lifecycle_state()["default_local"] == model and model not in mr.lifecycle_state()["retired"]
    rr = {"lead_id": "lead_model_1", "kind": "model", "slot": "lead_model_1", "build_digest": "sha256:g20rrrr"}
    rcid = _approve("capability.retire", ["lead_model_1"], rr, high=True)
    r = g20_client.post("/api/v1/native-ai/lifecycle/retire", json={"model": model, "approval_id": rcid})
    assert r.status_code == 200, r.text[:300]
    last = mr.lifecycle_state()["events"][-1]
    assert last["event"] == "retired" and last["approval_id"] == rcid and last["promotion_then"]["digest"]
    r = g20_client.post("/api/v1/native-ai/lifecycle/retire", json={"model": "g20-not-the-default"})
    assert r.status_code == 200, r.text[:300]

    #  record-decision: the one writer of a lead row's decisions, after checking the live record; no name kept
    import importlib.util
    spec = importlib.util.spec_from_file_location("_g20_watch", ROOT / "scripts" / "capability_watch.py")
    cw = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(cw)
    root = tmp_path / "watch_root"
    (root / "docs").mkdir(parents=True)
    held = json.loads((ROOT / "docs/CAPABILITY_CENSUS.json").read_text(encoding="utf-8"))
    row = {"lead_id": lid, "kind": "library", "function": "statistics", "gap_ref": "FU-2338", "upstream": "g20pkg",
           "publisher": "", "licence_as_read": {"words": "MIT", "quote": "", "url": "", "read_on": "2026-12-12"},
           "code_licence_class": "permissive", "weight_licence_class": "permissive", "release": {},
           "advisories": [], "requires": {}, "disposition": "lead", "note": "", "recorded_by": cl.RECORDED_BY,
           "recorded_on": "2026-12-12", "decisions": []}
    captured = {}
    monkeypatch.setattr(cw, "read_register", lambda root=None: {**held, "leads": {"first_count": 0, "rows": [row]}})
    monkeypatch.setattr(cw, "_write_register", lambda h, block, r: captured.update(block=copy.deepcopy(block)))
    with pytest.raises(cw.Refused, match="CI is set"):
        cw.record_decision(cid, root, env={"CI": "1"})
    with pytest.raises(cw.Refused, match="agent session"):
        cw.record_decision(cid, root, env={"CLAUDECODE": "1"})
    machine = _file_only("capability.promote", [lid], args)
    _machine_decided(machine, {"source": "auto_approved"})
    with pytest.raises(cw.Refused, match="person"):
        cw.record_decision(machine, root, env={})
    got = cw.record_decision(cid, root, env={})
    assert got["kind"] == "promote" and got["decided_by_kind"] == "person" and got["approval_id"] == cid
    assert got["decided_by"] == "a person at the console" and re.fullmatch(r"[0-9a-f]{16}", got["decided_by_ref"])
    assert captured["block"]["rows"][0]["decisions"] == [got]
    assert not cl.validate_row(captured["block"]["rows"][0], gap_ids=None), cl.validate_row(captured["block"]["rows"][0])
    row["decisions"] = [got]
    with pytest.raises(cw.Refused, match="already recorded"):
        cw.record_decision(cid, root, env={})


#  ═══ FU-2689 (P12.1 clause 1), riding the lab round ═══════════════════════════════════════════════════════════════
def test_fu2689_every_registration_declares_a_data_class_of_data_class_py_the_stricter_where_unsure():
    """FU-2689: the 42 registrations that carried "not_declared" each declare a class of ai/data_class.py's CLASSES,
    read from what its handler reads, writes or sends (each with its sentence); compliance, whose material cannot be
    told apart from its Sharia and Halal frameworks, the stricter religious_content, and so it is kept from every MCP
    surface; the W2500 guard refuses "not_declared"."""
    from agentic_core.ai import data_class as DC
    from agentic_core.api import instrument_cell as IC, resource_fabric as F
    from agentic_core.mcp import exclusions as X
    assert all(r["data_class"] in DC.CLASSES for r in F._REGISTRY)
    assert "not_declared" not in json.dumps({k: v["data_class"] for k, v in F._CONTRACT.items()})
    #  CHANGED ON PURPOSE (review of batch 3's landing, 2026-12-24): merged round G86 (W3442) registered the three
    #  protocol jobs' runs and gave each its sentence here; the 42 of FU-2689 stay, and the three are named with the
    #  class their material is (a peer's words barred as peer_material; an ACP turn's prompt the repository's text)
    g86 = {"protocol_a2a_task": "peer_material", "protocol_agui_run": "peer_material",
           "protocol_acp_turn": "repository_text"}
    assert len(F._CLASS_BASIS2689) == 42 + len(g86) and all(len(b) > 20 for b in F._CLASS_BASIS2689.values())
    assert {rid: F._CONTRACT[rid]["data_class"] for rid in g86} == g86
    for rid in F._CLASS_BASIS2689:
        assert F._CONTRACT[rid]["data_class"] in DC.CLASSES and F._BY_ID[rid]["data_class"] == F._CONTRACT[rid]["data_class"]
    assert F._CONTRACT["compliance"]["data_class"] == "religious_content" and "compliance" in X.EXCLUDED
    assert X.excluded("compliance") and "compliance" in X.derive()
    assert F._CONTRACT["sandbox"]["data_class"] == "repository_text"
    #  CHANGED ON PURPOSE (review 1 of G20): immune's hot endpoint can carry a caller-named entity id (qms.<id>) or a
    #  model's name, so it declares the stricter person_entered, never platform_metadata
    for rid in ("self_healing", "metabolic", "circadian", "omnimedia", "federation_mesh", "sovereign_evolution"):
        assert F._CONTRACT[rid]["data_class"] == "platform_metadata", rid
    assert F._CONTRACT["immune"]["data_class"] == "person_entered"
    #  nothing barred became laxer: a form keeps its domain's class, the migration readers keep customer_import
    for f in F._FORMS:
        assert F._CONTRACT[f["id"]]["data_class"] == DC.KEPT_IN_DOMAINS.get(f["domain"].lower(), "person_entered")
    bad = copy.deepcopy(F._BY_ID["bdp"])
    bad["data_class"] = "not_declared"
    assert any("not one of ai/data_class.py's classes" in d for d in IC.registry_defects([bad]))
