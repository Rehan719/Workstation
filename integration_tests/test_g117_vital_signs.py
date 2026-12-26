"""G117 (P18.11, "An entity's vital signs from its own records; setpoints stated; the unused regulators' archive").
Rows FU-3190 (each vital sign from the entity's own records only, with its source, "not measured" where none measures
it), FU-3191 (each sign's setpoint stated by the entity's owner, with who set it, "not set" by default, never inferred),
FU-3192 (the regulators and layer modules no live path reaches, listed in a generated archive record with their reason,
moved nowhere) and FU-3193 (the registers).

Made-up records only, in this test's own data root; sign-in is set by monkeypatch in this process only. Nothing
connects outward, decides, releases a hold, moves a file or deletes an entity. No switch is flipped."""
from __future__ import annotations

import json
import pathlib
import subprocess
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "integration_tests"))

from test_mvp_spine import client  # noqa: E402,F401

A, B = "vsb-g117-alpha", "vsb-g117-beta"


@pytest.fixture
def stores(monkeypatch, tmp_path):
    """Every store the vital signs read, in this test's folder."""
    from agentic_core.api import commissions as cm
    from agentic_core.org import assignments
    from agentic_core.organism import jobs, vitals
    org = tmp_path / "org"
    monkeypatch.setattr(assignments, "_path", lambda v: org / v / "assignments.json")
    monkeypatch.setattr(cm, "_store", lambda: tmp_path / "commissions.json")
    monkeypatch.setattr(jobs, "jobs_dir", lambda: tmp_path / "jobs")
    monkeypatch.setattr(vitals, "_setpoints_path", lambda v: org / v / "vital_setpoints.json")
    return {"org": org, "tmp": tmp_path}


def _put(path: pathlib.Path, doc) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(doc), encoding="utf-8")


def _assignment(n, state, failure=None, due=None):
    return {"assignment_id": f"as-{n:012x}", "state": state, "responsible_seat": "cascade_cfo", "due": due,
            "failure": failure, "checks": []}


def _jobs(path: pathlib.Path, plan) -> None:
    """Rows for made-up jobs: (job id, commission id, end state or None for still queued)."""
    rows = []
    for jid, cid, end in plan:
        rows.append({"row": "enqueue", "job": jid, "at": "2026-12-20T00:00:00Z", "kind": "entity.commission",
                     "commission_id": cid, "limits": {}})
        if end:
            rows.append({"row": "claim", "job": jid, "at": "2026-12-20T00:01:00Z", "holder": {"pid": 1},
                         "expires_at": "2026-12-20T00:10:00Z", "attempt": 1})
            rows.append({"row": "finish" if end == "done" else "fail", "job": jid, "at": "2026-12-20T00:02:00Z",
                         "result": None, "reason": None if end == "done" else "made-up failure"})
    path.mkdir(parents=True, exist_ok=True)
    (path / "jobs.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")


def _two_entities(stores):
    """Alpha: 3 assignments (1 open, 1 accepted, 1 failed), 2 commissions (verified, failed), 2 ended jobs (done,
    failed). Beta: many more of everything, all failing - none of it may reach Alpha's readings."""
    org, tmp = stores["org"], stores["tmp"]
    _put(org / A / "assignments.json", {"assignments": [
        _assignment(1, "open", due="2000-01-01"), _assignment(2, "accepted"),
        _assignment(3, "failed", failure={"error": "made-up", "by": "x", "at": "t"})]})
    _put(org / B / "assignments.json", {"assignments": [
        _assignment(10 + i, "failed", failure={"error": "made-up", "by": "y", "at": "t"}) for i in range(7)]})
    comms = {"cm-a1": {"id": "cm-a1", "scope": A, "state": "verified"},
             "cm-a2": {"id": "cm-a2", "scope": A, "state": "failed"}}
    comms.update({f"cm-b{i}": {"id": f"cm-b{i}", "scope": B, "state": "failed"} for i in range(5)})
    comms["cm-p"] = {"id": "cm-p", "scope": "platform", "state": "failed"}
    _put(tmp / "commissions.json", {"commissions": comms, "cycle_log": []})
    _jobs(tmp / "jobs", [("job-a1", "cm-a1", "done"), ("job-a2", "cm-a2", "failed")]
          + [(f"job-b{i}", f"cm-b{i}", "failed") for i in range(5)] + [("job-p", "cm-p", "failed")])


def _by(v):
    return {s["sign"]: s for s in v["signs"]}


# ══ FU-3190: each vital sign from the entity's OWN records, with its source ═════════════════════════════════════════
def test_g117_fu3190_a_vital_sign_reads_only_its_own_entity_s_records(stores):
    """Blind: a vital sign computed from another entity's records (Beta's failures, a platform commission)."""
    from agentic_core.organism import vitals
    _two_entities(stores)
    s = _by(vitals.vitals(A))
    assert s["assignments_open"]["value"] == 1
    assert s["assignments_overdue"]["value"] == 1
    assert s["assignment_acceptance_share"]["value"] == {"share": 0.5, "of": 2, "count": 1}
    assert s["commissions_by_state"]["value"] == {"failed": 1, "verified": 1}
    assert s["commission_verified_share"]["value"] == {"share": 0.5, "of": 2, "count": 1}
    assert s["job_failure_share"]["value"] == {"share": 0.5, "of": 2, "count": 1}
    assert s["errors_recorded"]["value"] == 2                     # one failed assignment, one failed job: Alpha's
    #  CHANGED ON PURPOSE (G147, FU-3210): the signs of the sources this test records nothing in say so, never a figure
    #  (test_g147_fu3210_ fills them); every other sign is measured
    unrecorded = {"economy_cycles_posted", "economy_cash_virtual_wst", "screen_latest", "tickets_by_state",
                  "requests_by_state"}
    assert {k for k, x in s.items() if not x["assessable"]} == unrecorded
    for sign in s.values():
        assert sign["measured_from"] and (sign["assessable"] or sign["basis"].startswith("not measured: ")), sign
        for src in sign["measured_from"]:
            assert B not in src["source"] and "platform" not in src["source"], src
    b = _by(vitals.vitals(B))
    assert b["errors_recorded"]["value"] == 12 and b["commissions_by_state"]["value"] == {"failed": 5}
    #  the source path is the data root's relative path, never a home folder
    assert all(not src["source"].startswith("/") for x in s.values() for src in x["measured_from"])


def test_g117_fu3190_no_figure_without_a_measurement(stores):
    """Blind: a figure with no measurement (an entity with no record reads zero errors, or a share of nothing)."""
    from agentic_core.organism import vitals
    v = vitals.vitals("vsb-g117-empty")
    assert v["measured"] == 0 and len(v["not_measured"]) == len(vitals.SIGNS)
    for s in v["signs"]:
        assert s["assessable"] is False and s["value"] is None, s
        assert s["basis"].startswith("not measured: "), s["basis"]
        assert s["against_setpoint"] is None
    #  a recorded zero IS a measurement: an entity whose records exist and none failed reads 0, assessable
    _put(stores["org"] / A / "assignments.json", {"assignments": [_assignment(1, "open")]})
    s = _by(vitals.vitals(A))
    assert s["errors_recorded"]["assessable"] is True and s["errors_recorded"]["value"] == 0
    assert s["assignments_overdue"]["assessable"] is False                       # no due date stated: not measured
    assert s["assignment_acceptance_share"]["assessable"] is False               # nothing closed: no share of nothing
    #  a store that cannot be read whole is "not measured", never zero
    (stores["tmp"] / "commissions.json").write_text("{torn", encoding="utf-8")
    s = _by(vitals.vitals(A))
    for k in ("commissions_by_state", "commission_verified_share", "job_failure_share"):
        assert s[k]["assessable"] is False and "could not be read" in s[k]["basis"], s[k]


def test_g117_fu3190_no_second_health_system_and_nothing_outward():
    """vitals.py imports only the entity's record stores and the config's lock and writer: no organism system (it is
    not a second health system, and writes nothing to one), no queue move, nothing outward; and it names no person."""
    import ast
    tree = ast.parse((ROOT / "agentic_core/organism/vitals.py").read_text(encoding="utf-8"))
    imported = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.ImportFrom):
            imported |= {f"{n.module}.{a.name}" for a in n.names}
        elif isinstance(n, ast.Import):
            imported |= {a.name for a in n.names}
    assert imported <= {"__future__.annotations", "time", "typing.Any", "typing.Dict", "typing.List",
                        "typing.Optional", "typing.Tuple", "pathlib", "agentic_core.org.assignments",
                        "agentic_core.api.commissions", "agentic_core.organism.jobs", "agentic_core.org.design",
                        "agentic_core.config.data_path", "agentic_core.config.read_json_strict",
                        "agentic_core.config.atomic_write_json", "agentic_core.config.store_lock",
                        "agentic_core.config.StoreUnavailable",
                        #  CHANGED ON PURPOSE (G147, FU-3210): P18.11's other named sources, each the entity's own
                        #  record store, read only: its books, its screen, the tickets about it, its customers' requests
                        "agentic_core.economy.ledger.VirtualLedger", "agentic_core.economy.living_vsbs",
                        "agentic_core.support.tickets", "agentic_core.customers.records"}, imported
    called = {n.func.attr for n in ast.walk(tree) if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)}
    assert not called & {"enqueue", "claim", "finish", "fail", "transition", "propose", "check", "fire_signal",
                         "record_error", "_write"}, called & {"enqueue", "transition", "propose", "check"}
    keys = {k.value for n in ast.walk(tree) if isinstance(n, ast.Dict) for k in n.keys if isinstance(k, ast.Constant)}
    assert not keys & {"score", "composite", "health", "rank", "person", "user_id", "account_id", "name", "email"}
    from agentic_core.vbs import quality as Q
    assert set(Q.LAYER_STATE) == set(Q.BIOMIMETIC_LAYERS)          # the layers' labels are unchanged


# ══ FU-3191: setpoints stated by the owner, never inferred ══════════════════════════════════════════════════════════
def test_g117_fu3191_a_setpoint_is_stated_with_who_set_it_and_not_set_by_default(stores):
    from agentic_core.organism import vitals
    _two_entities(stores)
    v = vitals.vitals(A)
    assert v["setpoints_stated"] == 0
    for s in v["signs"]:
        assert s["setpoint"]["stated"] is False and s["against_setpoint"] is None
        assert s["setpoint"]["said"] in (vitals.NOT_SET, *vitals.NO_RANGE.values())      # G147: a verdict has none either
    rec = vitals.state_setpoint({"vsb_id": A}, "job_failure_share", None, 0.2, "made-up: at most one in five", None)
    assert rec["set_by"] == "the entity's owner" and rec["high"] == 0.2
    s = _by(vitals.vitals(A))
    assert s["job_failure_share"]["setpoint"]["stated"] is True
    assert s["job_failure_share"]["against_setpoint"] == "above"               # 0.5 against a high of 0.2
    assert s["errors_recorded"]["setpoint"]["stated"] is False                 # one sign's setpoint is not another's
    assert _by(vitals.vitals(B))["job_failure_share"]["setpoint"]["stated"] is False   # nor another entity's
    for bad, word in (((0.5, 0.1), "above the high end"), ((None, 2.0), "between 0 and 1"), ((True, None), "number")):
        with pytest.raises(vitals.Refused, match=word):
            vitals.state_setpoint({"vsb_id": A}, "job_failure_share", *bad, "made-up", None)
    with pytest.raises(vitals.Refused, match="not a vital sign with a range"):
        vitals.state_setpoint({"vsb_id": A}, "commissions_by_state", 0, 1, "made-up", None)
    with pytest.raises(vitals.Refused) as e:
        vitals.state_setpoint({"vsb_id": A}, "errors_recorded", 0, 1, "made-up", {"service_identity": True})
    assert e.value.status == 403
    #  cleared: "not set" again, the history kept
    vitals.state_setpoint({"vsb_id": A}, "job_failure_share", None, None, "made-up: cleared", None)
    assert _by(vitals.vitals(A))["job_failure_share"]["setpoint"]["stated"] is False
    doc = vitals.setpoints(A)
    assert len(doc["history"]) == 2 and all(set(h) == {"sign", "low", "high", "reason", "set_by", "at"}
                                            for h in doc["history"])


def test_g117_fu3190_fu3191_the_routes_answer_only_who_reaches_the_entity(client, monkeypatch, tmp_path):
    """The owner reads the vitals and states a setpoint; another entity's owner and a person with no seat are answered
    exactly as for an id that names nothing (404); a reviewer holding a seat may not state a setpoint."""
    from test_g17_org import _done, _got, _world
    from agentic_core.organism import jobs, vitals
    W = _world(client, monkeypatch, tmp_path, "g117r")
    monkeypatch.setattr(jobs, "jobs_dir", lambda: tmp_path / "g117_jobs")
    monkeypatch.setattr(vitals, "_setpoints_path", lambda v: W["org"] / v / "vital_setpoints.json")
    H, ea, beta = W["H"], W["ea"], W["beta"]
    try:
        v = _got(client.get(f"/api/v1/org/{ea}/vitals", headers=H["ann"]))
        assert v["vsb_id"] == ea and {s["sign"] for s in v["signs"]} == set(vitals.SIGNS)
        none = client.get("/api/v1/org/vsb-g117-names-nothing/vitals", headers=H["r"])
        for who in ("r", "q"):
            got = client.get(f"/api/v1/org/{ea}/vitals", headers=H[who])
            assert got.status_code == 404 == none.status_code, (who, got.text[:200])
        body = {"sign": "assignments_open", "low": 0, "high": 5, "reason": "made-up: a small team's load"}
        assert client.post(f"/api/v1/org/{ea}/vitals/setpoints", json=body, headers=H["r"]).status_code == 404
        assert client.post(f"/api/v1/org/{ea}/vitals/setpoints", json={**body, "extra": 1},
                           headers=H["ann"]).status_code == 422
        got = _got(client.post(f"/api/v1/org/{ea}/vitals/setpoints", json=body, headers=H["ann"]))
        assert got["recorded"]["set_by"] == "the entity's owner"
        assert _by(got)["assignments_open"]["setpoint"]["high"] == 5
        assert not (W["org"] / beta / "vital_setpoints.json").exists()
        b = _got(client.get(f"/api/v1/org/{beta}/vitals", headers=H["r"]))
        assert _by(b)["assignments_open"]["setpoint"]["stated"] is False
        kept = (W["org"] / ea / "vital_setpoints.json").read_text(encoding="utf-8")
        for k in ("ann", "bo", "q", "r"):
            assert W["N"][k] not in kept                               # no name of anyone kept
    finally:
        _done(W)


# ══ FU-3192: the unused regulators' archive ═════════════════════════════════════════════════════════════════════════
def test_g117_fu3192_the_archive_on_disk_is_what_the_tree_gives_and_lists_every_unreached_regulator():
    """Blind: an unreached regulator not listed (the archive skips one, or the file on disk is stale)."""
    from scripts import regulator_reach as rr
    from scripts import unused_regulators_archive as ua
    doc = json.loads((ROOT / ua.OUT).read_text(encoding="utf-8"))
    assert doc == ua.archive(), "docs/UNUSED_REGULATORS_ARCHIVE.json is stale: --write"
    reached, _ = rr.graph()
    listed = {e["file"] for e in doc["entries"]}
    for f in ua._examined(ROOT):
        mod = rr._mod_of(f, ROOT)
        if mod not in reached and f.stat().st_size:
            assert f.relative_to(ROOT).as_posix() in listed, f"{mod} is reached by nothing and not in the archive"
    for row in rr.census():
        if not row["reached"]:
            assert row["file"] in listed, row
    for e in doc["entries"]:
        assert e["moved"] is None and e["reason"] and (ROOT / e["file"]).is_file()    # moved nowhere
    assert {"agentic_core/biomimicry/geospheric/regulator.py",
            "agentic_core/biomimicry/geospheric/homeostatic_regulator.py"} <= listed
    r = subprocess.run([sys.executable, "scripts/unused_regulators_archive.py", "--check"], cwd=ROOT,
                       capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stdout + r.stderr


def test_g117_fu3192_a_planted_unreached_regulator_is_listed_with_its_reason(tmp_path):
    from scripts import unused_regulators_archive as ua
    pkg = tmp_path / "agentic_core"
    for rel, text in (("__init__.py", ""), ("app_mvp.py", "from agentic_core.organism import heartbeat\n"),
                      ("organism/__init__.py", ""), ("organism/heartbeat.py", "from agentic_core.organism import used\n"),
                      ("organism/used.py", "X = 1\n"), ("organism/idle_regulator.py", "class R: pass\n"),
                      ("molecular/__init__.py", ""),
                      ("molecular/broken.py", "from .gone_sibling import X\n"),
                      ("elsewhere/__init__.py", ""), ("elsewhere/flow_regulator.py", "class F: pass\n"),
                      ("elsewhere/regulatory_text.py", "Y = 2\n")):
        (pkg / rel).parent.mkdir(parents=True, exist_ok=True)
        (pkg / rel).write_text(text, encoding="utf-8")
    doc = ua.archive(tmp_path)
    by = {e["file"]: e for e in doc["entries"]}
    assert set(by) == {"agentic_core/organism/idle_regulator.py", "agentic_core/molecular/broken.py",
                       "agentic_core/elsewhere/flow_regulator.py"}, sorted(by)
    assert by["agentic_core/organism/idle_regulator.py"]["reason"].startswith("nothing imports it")
    assert by["agentic_core/molecular/broken.py"]["reason"].startswith("cannot be imported")
    assert all(e["moved"] is None for e in by.values())
    assert (pkg / "organism/idle_regulator.py").is_file()                    # nothing moved, nothing deleted
