"""G119b (P18.12 part 2, P18.13 as reshaped) - IVVA'S TRIGGERS, RE-VERIFICATION, SESSION REQUESTS, AND THE AUDIT'S
RECORDS READ IN.

FU-3204 on a change: a landed commit touching a slice IVVA has checked FILES that slice's check, and that slice only.
FU-3205 on a fix: a row IVVA found, closed as fixed, FILES its re-verification against the commit that fixed it; the
        result is recorded; IVVA closes no row (the owning role does, citing the re-verification).
FU-3206 the cadence, behind its own switch as well; it only files checks. With the switches off, nothing files itself.
FU-3207 a request for a separate verification session, which the Owner starts; refused when it names the session that
        built the work; a trigger never files one.
FU-3208 the audit's E3/E4/E5 records read into the evidence index by class, invalidated on change, the cases re-graded;
        idle ("no audit records yet") until those records exist.
FU-3209 the registers.

Blinds (S/plan/G119b.blinds.md): a trigger firing with the switch off; IVVA closing a row; a session request naming the
builder's session; evidence counted after its slice changed - each seen red.
"""
from __future__ import annotations

import asyncio
import contextlib
import json
import pathlib
import re
import subprocess
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "integration_tests"))

from test_mvp_spine import client  # noqa: E402,F401
from test_g119a_ivva import ON, iv  # noqa: E402,F401

HEAD = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()


@pytest.fixture
def sw(monkeypatch):
    """The Owner's switches, as this test sets them (never the saved ones)."""
    from agentic_core.ivva import agency, triggers as T
    on = set()
    monkeypatch.setattr(T, "_switch", lambda name: name in on)
    monkeypatch.setattr(agency, "switch_on", lambda: agency.SWITCH in on)
    return on


def _run_all(jobs):
    """Claim and run each IVVA job queued now (the Owner's worker), the job switches as the test's."""
    out = []
    while True:
        j = jobs.claim(jobs.IVVA_KINDS, **ON)
        if j is None:
            return out
        asyncio.run(jobs.run(j))
        out.append(jobs.fold(jobs.read_rows())[j["id"]])


def _checked(agency, *slices):
    """Slices IVVA has checked before (a slice check that ran on each)."""
    for s in slices:
        agency._write(lambda rows, s=s: rows.append({"id": f"ivva-run-seed-{s}", "kind": "check",
                                                     "check": "slice_inspection", "slice": s, "state": "ran",
                                                     "started_by": {"kind": "person", "account": agency.SINGLE_USER}}))


# ══ FU-3204 / FU-3206: with the switch off nothing files itself; a change files the touched checked slice only ═══
def test_g119b_fu3204_off_nothing_files_itself_and_a_change_to_one_slice_files_that_slice_only(client, iv, sw):
    from agentic_core.ivva import triggers as T, worker
    agency, jobs = iv["agency"], iv["jobs"]
    _checked(agency, "governance", "economy")
    gov = "agentic_core/api/ivva.py"                     # a module of the governance slice
    n = len(agency.runs())
    off = worker.on_landing("a" * 40, HEAD, changed=lambda a, b: [gov], closed=lambda a, b: [])
    assert off["filed"] == [] and "auto_ivva is off" in off["said"], off
    assert T.file("on_change", "slice_inspection", {"slice": "governance"})["filed"] is None
    assert T.cadence()["filed"] == [] and T.cadence_due() is False
    assert len(agency.runs()) == n and jobs.claim(jobs.IVVA_KINDS, **ON) is None, "a trigger filed with the switch off"
    st = client.get("/api/v1/ivva/status").json()
    assert st["triggers"]["on_change"]["armed"] is False and "nothing was filed" in st["triggers"]["on_change"]["said"]
    sw.add("auto_ivva")
    got = worker.on_landing("a" * 40, HEAD, changed=lambda a, b: [gov, "docs/README.md"], closed=lambda a, b: [])
    assert len(got["filed"]) == 1, got
    run = agency.run_of(got["filed"][0])
    assert run["slice"] == "governance" and run["check"] == "slice_inspection" and run["state"] == "queued"
    assert run["started_by"]["kind"] == "trigger" and run["started_by"]["trigger"] == "on_change"
    assert client.get("/api/v1/ivva/status").json()["stale_slices"] == ["governance"]
    #  a slice IVVA never checked is not filed; the same check queued twice is not filed twice
    again = worker.on_landing("a" * 40, HEAD, changed=lambda a, b: [gov, "agentic_core/api/marketplace.py"],
                              closed=lambda a, b: [])
    assert again["filed"] == [], again
    #  a triggered run queued, then the switch off again: refused at its claim, never run
    sw.discard("auto_ivva")
    assert jobs.claim(jobs.IVVA_KINDS, **ON) is None
    assert "auto_ivva is off" in str(jobs.fold(jobs.read_rows())[run["job"]]["reason"])
    #  on again: a new filing runs as the ivva identity and reads the slice at the commit
    sw.add("auto_ivva")
    fresh = worker.on_landing("a" * 40, HEAD, changed=lambda a, b: [gov], closed=lambda a, b: [])
    assert len(fresh["filed"]) == 1
    done = _run_all(jobs)
    assert done and done[-1]["state"] == "done", done
    ran = agency.run_of(fresh["filed"][0])
    assert ran["state"] == "ran" and ran["commit"] == HEAD and ran["found"] == 0, ran


def test_g119b_fu3204_a_trigger_files_checks_only_never_a_request(iv, sw):
    from agentic_core.ivva import triggers as T
    agency, jobs = iv["agency"], iv["jobs"]
    sw.add("auto_ivva")
    acct = iv["es"].live("platform", iv["es"].IVVA_KIND)
    agency._write(lambda rows: rows.append({"id": "ivva-run-trq", "kind": "request", "state": "queued",
                                            "request": {"kind": "assess"}, "job": None,
                                            "started_by": {"kind": "trigger", "trigger": "on_change"}}))
    j = jobs.enqueue("ivva.request", payload={"as": acct["user_id"], "scope": "platform", "run": "ivva-run-trq",
                                              "started_by": "trigger:on_change"})
    assert jobs.claim(jobs.IVVA_KINDS, **ON) is None
    assert "a trigger files checks only" in str(jobs.fold(jobs.read_rows())[j["id"]]["reason"])
    assert T.file("on_change", "no_such_check")["filed"] is None
    assert "names the slice" in T.file("on_change", "slice_inspection", {})["said"]


# ══ FU-3205: a fix re-verified against the commit that fixed it; IVVA closes no row ═════════════════════════════
def _made_up(monkeypatch, found):
    from agentic_core.ivva import checks as C
    monkeypatch.setitem(C.CHECKS, "g119b_made_up", {"what": "a made-up check", "seat": "ivva_reproducer",
                                                    "class": "E1", "run": lambda root: list(found)})


def _row(iv, rid):
    return next(r for r in json.loads(iv["rows"].read_text(encoding="utf-8"))["items"] if r["id"] == rid)


def test_g119b_fu3205_a_fix_is_re_verified_against_its_commit_and_ivva_closes_no_row(client, iv, sw, monkeypatch):
    from agentic_core.ivva import findings as F, worker
    agency, jobs = iv["agency"], iv["jobs"]
    found = [{"title": "a made-up gap for the re-verification", "detail": "made up"}]
    _made_up(monkeypatch, found)
    sw.add("auto_ivva")
    first = client.post("/api/v1/ivva/start", json={"kind": "check", "check": "g119b_made_up"}).json()
    _run_all(jobs)
    f = agency.run_of(first["run"]["id"])["findings"][0]
    row, key = f["row"], f["key"]
    assert key == F.key_of("g119b_made_up", found[0]["title"])
    pins = []

    @contextlib.contextmanager
    def pinned(c):
        pins.append(c)
        yield ROOT
    monkeypatch.setattr(worker, "pinned", pinned)
    fixed = "c" * 40
    #  the owning role says it is fixed: the landing's on-fix trigger files the re-verification
    del found[:]
    got = worker.on_landing("a" * 40, HEAD, changed=lambda a, b: [],
                            closed=lambda a, b: [{"row": row, "key": key, "check": "g119b_made_up",
                                                  "fixed_at": fixed}])
    assert len(got["filed"]) == 1 and got["fixed_rows"] == [row], got
    before = _row(iv, row)
    _run_all(jobs)
    rv = agency.run_of(got["filed"][0])
    assert pins == [fixed] and rv["commit"] == fixed, "not re-checked against the commit that fixed it"
    assert rv["reverified"]["result"] == "not found again at the fixing commit" and "new_row" not in rv["reverified"]
    assert "the owning role closes the row" in rv["reverified"]["closes"]
    after = _row(iv, row)
    assert after == before and after["status"] == "open", "IVVA changed the row's status"
    st = client.get("/api/v1/ivva/status").json()
    assert any(x["row"] == row and x["result"].startswith("not found again") for x in st["reverifications"])
    assert st["closes"].startswith("nothing")
    #  a person asks for it too; still found at the fix: a NEW open row and QMS record cite it, the row is untouched
    found.append({"title": "a made-up gap for the re-verification", "detail": "made up"})
    r = client.post("/api/v1/ivva/start", json={"kind": "check", "check": "g119b_made_up",
                                                "reverify": {"row": row, "key": key, "fixed_at": fixed}})
    assert r.status_code == 200, r.text[:300]
    _run_all(jobs)
    rv2 = agency.run_of(r.json()["run"]["id"])["reverified"]
    assert rv2["result"] == "still found at the fixing commit" and rv2["new_row"] != row, rv2
    new = _row(iv, rv2["new_row"])
    assert new["status"] == "open" and f"re-verification of {row} failed" in new["title"]
    assert _row(iv, row) == before
    bad = client.post("/api/v1/ivva/start", json={"kind": "check", "check": "g119b_made_up",
                                                  "reverify": {"row": row, "key": key, "fixed_at": "abc"}})
    assert bad.status_code == 422


# ══ FU-3206: the cadence, behind its own switch, only files ════════════════════════════════════════════════════
def test_g119b_fu3206_the_cadence_is_off_behind_its_own_switch_and_only_files(iv, sw, monkeypatch):
    from agentic_core.ivva import triggers as T
    from agentic_core.organism.heartbeat import heartbeat
    agency, jobs = iv["agency"], iv["jobs"]
    k = jobs.JOB_KINDS["ivva.cadence"]
    assert k["switch"] == "auto_ivva_cadence" and k["periodic"] and not k["default_on"]
    assert "ivva.cadence" in jobs.DUE and "ivva.cadence" in jobs.IVVA_KINDS
    assert heartbeat.job_switch("auto_ivva_cadence") is False and heartbeat.job_switch("auto_ivva") is False
    beat = asyncio.run(jobs.on_beat("ACTIVE_FOCUS", lambda s: s in sw, {}))
    assert not beat["enqueued"] or all(jobs.fold(jobs.read_rows())[e]["kind"] != "ivva.cadence"
                                       for e in beat["enqueued"]), "the cadence enqueued with its switches off"
    sw.add("auto_ivva_cadence")
    assert T.cadence_due() is False, "the cadence is due without auto_ivva"
    sw.add("auto_ivva")
    assert T.cadence_due() is True
    beat = asyncio.run(jobs.on_beat("ACTIVE_FOCUS", lambda s: s in sw, {}))
    cad = [e for e in beat["enqueued"] if jobs.fold(jobs.read_rows())[e]["kind"] == "ivva.cadence"]
    assert len(cad) == 1 and not [c for c in beat["claimed"] if c["kind"].startswith("ivva.")], beat
    j = jobs.claim(["ivva.cadence"], **ON)
    assert j is not None
    asyncio.run(jobs.run(j))
    filed = [r for r in agency.runs() if (r.get("started_by") or {}).get("trigger") == "cadence"]
    assert {r["check"] for r in filed} == set(T.cadence_checks()) and all(r["state"] == "queued" for r in filed)
    assert T.cadence_due() is False, "due again within its days"
    #  batch K landing (2026-12-26): a check the cap leaves out is named, never dropped in silence
    monkeypatch.setattr(T, "FILE_CAP", 1)
    monkeypatch.setattr(T, "file", lambda *a, **k: {"filed": None, "said": "made up"})
    said = T.cadence()["said"]
    assert all(c in said for c in T.cadence_checks()[1:]), said


# ══ FU-3207: a request for a separate verification session, which the Owner starts ═════════════════════════════
def test_g119b_fu3207_a_session_request_naming_the_builders_session_is_refused(client, iv, sw, monkeypatch):
    from agentic_core.ivva import requests as R, worker
    agency, jobs = iv["agency"], iv["jobs"]
    sw.add("auto_ivva")
    built, read = worker.builder_sessions(HEAD, ["docs/IVVA_ACCEPTANCE.json"])
    assert read is True                                  # the real commit's trailers are read
    builder = "session_madeUpBuilder0001"
    monkeypatch.setattr(worker, "builder_sessions", lambda at, packet: ({R.session_digest(builder)}, True))
    spec = {"kind": "assess", "commit": HEAD, "slices": ["governance"], "packet": ["docs/IVVA_ACCEPTANCE.json"],
            "checks": ["ivva_acceptance"]}
    named = client.post("/api/v1/ivva/start", json={"kind": "request", "request": {**spec,
                                                                                     "verifier_session": builder}})
    assert named.status_code == 200
    _run_all(jobs)
    assert agency.run_of(named.json()["run"]["id"])["state"] == "refused"
    assert "the session that built the work" in agency.run_of(named.json()["run"]["id"])["said"]
    out = client.post("/api/v1/ivva/start", json={"kind": "request", "request": spec}).json()
    _run_all(jobs)
    run = agency.run_of(out["run"]["id"])
    assert run["state"] == "prepared" and run["request"]["checks"] == ["ivva_acceptance"]
    assert builder not in json.dumps(run), "a session id was kept, not its digest"
    with pytest.raises(R.RequestRefused) as e:
        R.record_session_start(run["id"], builder)
    assert "the session that built the work" in str(e.value)
    acct = iv["es"].live("platform", iv["es"].IVVA_KIND)
    with iv["es"].running_as(acct), pytest.raises(R.RequestRefused):
        R.record_session_start(run["id"], "session_madeUpVerifier01")
    assert agency.run_of(run["id"])["state"] == "prepared"
    rec = R.record_session_start(run["id"], "session_madeUpVerifier01")
    assert rec["by"].startswith("the Owner") and agency.run_of(run["id"])["state"] == "session started"
    st = client.get("/api/v1/ivva/status").json()
    assert any(s["run"] == run["id"] and s["session_started"] for s in st["session_requests"])
    #  nothing in the agency starts a session or reaches outward
    #  CHANGED ON PURPOSE (wave 4 batch F landing): G127's capacity check (agentic_core/ivva/capacity.py) asks the
    #  machine for a free port on 127.0.0.1 for the server of its own it measures (_free_port binds 127.0.0.1:0 and
    #  connects nowhere); that one function is read here to bind the loopback only, and the rest of the file as before
    for f in sorted((ROOT / "agentic_core" / "ivva").glob("*.py")):
        src = f.read_text(encoding="utf-8")
        if f.name == "capacity.py":
            fp = re.search(r"\ndef _free_port\(\)[^\n]*\n((?:    [^\n]*\n|\n)+)", src)
            assert fp and 's.bind(("127.0.0.1", 0))' in fp.group(1) and "connect" not in fp.group(1), f
            src = src.replace(fp.group(0), "\n")
        assert not re.search(r"\b(requests\.post|httpx|urllib\.request|socket\.)", src), f


# ══ FU-3208: the audit's records read in by class, invalidated on change, the cases re-graded ══════════════════
def _audit_records(tmp):
    from scripts import audit_reproduce as ar
    (tmp / "docs" / "fidelity_runs").mkdir(parents=True)
    (tmp / "docs" / "assurance" / "reproductions").mkdir(parents=True)
    run = {"measured_commit": "d" * 40, "environment": "B", "counted": True,
           "configurations": {"floor": {"ran": True, "slices": [{"region": "governance", "status": "ok"}]}}}
    (tmp / "docs" / "fidelity_runs" / "final_g45_made_up.json").write_text(json.dumps(run), encoding="utf-8")
    (tmp / "docs" / "fidelity_runs" / "final_in_a_worktree.json").write_text(json.dumps(
        {**run, "environment": "A", "root": "S/wt_made_up"}), encoding="utf-8")
    rep = {"kind": "reproduction", "measured_commit": "d" * 40, "run_ids": ["r"],
           "reproducer": {"slot": ar.REPRODUCER_SLOT, "context": "a fresh sandbox"},
           "results": [{"finding": "governance-1", "reproduced": True, "class": "E4", "evidence": "made up"}]}
    (tmp / "docs" / "assurance" / "reproductions" / "g45_made_up.json").write_text(json.dumps(rep), encoding="utf-8")
    fp = lambda d: {"digest": d}  # noqa: E731
    cal = [{"kind": "calibration", "passed": True, "fingerprint": fp("e" * 64)},
           {"kind": "holdout", "passed": True, "fingerprint": fp("e" * 64), "burned": True},
           {"kind": "calibration", "passed": True, "fingerprint": fp("f" * 64)},
           {"kind": "holdout", "passed": True, "fingerprint": fp("f" * 64)}]
    (tmp / "docs" / "AUDIT_CALIBRATION_RESULTS.json").write_text(json.dumps(cal), encoding="utf-8")


def test_g119b_fu3208_the_audits_records_are_read_by_class_and_stop_counting_when_their_slice_changes(tmp_path):
    from agentic_core.ivva import audit_intake as AI
    from scripts import assurance_graph as G
    idle = AI.intake()                                   # the tree as it is: the audit has not run
    assert idle["said"] == "no audit records yet" and not idle["added"] and idle["written"] is False
    _audit_records(tmp_path)
    idx = tmp_path / "docs" / "assurance" / "EVIDENCE_INDEX.json"
    got = AI.intake(root=tmp_path, index=idx, write=True, changed_since=lambda c, r: [])
    assert got["counted_by_class"] == {"E3": 1, "E4": 1, "E5": 1}, got
    assert any("not on B or is rooted in a worktree" in x for x in got["refused"]), got["refused"]
    assert any("burn mark" in x for x in got["refused"]), got["refused"]
    e3 = next(e for e in json.loads(idx.read_text())["entries"] if e["class"] == "E3")
    assert e3["id"] in G.counted_records(tmp_path)
    case = {"cases": [{"id": "C-made-up", "evidence": [{"kind": "record", "ref": e3["id"], "class": "E3"}]}]}
    assert AI.regrade(tmp_path, set(got["counted"]), case)["cases"][0]["now"] == "E3"
    #  read again: nothing is added twice
    assert AI.intake(root=tmp_path, index=idx, write=True, changed_since=lambda c, r: [])["added"] == []
    #  a change to the governance slice after the measured commit: its evidence stops counting
    later = AI.intake(root=tmp_path, index=idx, write=True,
                      changed_since=lambda c, r: ["agentic_core/api/ivva.py"])
    assert {i["entry"] for i in later["invalidated"]} >= {e3["id"]}, later
    assert later["counted_by_class"] == {"E5": 1}, later["counted_by_class"]
    assert e3["id"] not in G.counted_records(tmp_path), "the graph still counts a record whose slice changed"
    assert AI.regrade(tmp_path, set(later["counted"]), case)["cases"][0]["now"] == "none"
    #  G119b review 2 - read again after the change: the stale records are not read in (and invalidated) once more
    n = len(json.loads(idx.read_text())["entries"])
    again = AI.intake(root=tmp_path, index=idx, write=True, changed_since=lambda c, r: ["agentic_core/api/ivva.py"])
    assert again["added"] == [] and again["invalidated"] == [], again
    assert len(json.loads(idx.read_text())["entries"]) == n, "a stale record was appended to the index again"
    from scripts import evidence_index as ei
    assert ei.check(ei.load(idx), root=tmp_path, committed=[]) == []          # append-only, every rule kept


# ══ the switches arming the triggers are set by a person only (on G119a's review 1) ════════════════════════════
def test_g119b_fu3206_the_triggers_switches_are_turned_on_by_the_owners_session_never_by_an_issued_key(
        client, iv, monkeypatch, tmp_path):
    """An issued key cannot turn auto_ivva or auto_ivva_cadence on, so no trigger arms on a machine's word: with the
    key's call refused nothing files itself; the Owner's own session arms them."""
    from test_mvp_spine import _w1950_stores
    from agentic_core.ivva import triggers as T, worker
    from agentic_core.organism.heartbeat import heartbeat
    pw, N = _w1950_stores(client, monkeypatch, tmp_path, "g119b")
    t = client.post("/api/v1/auth/token", data={"username": N["adm"], "password": pw})
    S = {"Authorization": f"Bearer {t.json()['access_token']}"}
    K = {"Authorization": f"Bearer {client.post('/api/v1/auth/api-key', headers=S).json()['api_key']}"}
    monkeypatch.setattr(heartbeat, "job_switches", {})
    monkeypatch.setattr(heartbeat, "_save_autonomy", lambda: None)
    _checked(iv["agency"], "governance")
    for sw_ in ({"auto_ivva": True}, {"auto_ivva_cadence": True}, {"auto_ivva": True, "auto_ivva_cadence": True}):
        r = client.post("/api/v1/heartbeat/configure", headers=K, json={"job_switches": sw_})
        assert r.status_code == 403, (sw_, r.status_code, r.text[:200])
    assert not heartbeat.job_switch("auto_ivva") and not heartbeat.job_switch("auto_ivva_cadence")
    land = lambda: worker.on_landing("a" * 40, HEAD, changed=lambda a, b: ["agentic_core/api/ivva.py"],  # noqa: E731
                                     closed=lambda a, b: [])
    assert land()["filed"] == [] and T.cadence_due() is False, "a trigger armed on an issued key's word"
    assert client.post("/api/v1/heartbeat/configure", headers=S,
                       json={"job_switches": {"auto_ivva": True, "auto_ivva_cadence": True}}).status_code == 200
    if iv["es"].live("platform", iv["es"].IVVA_KIND) is None:         # the stores above are new: the Owner makes it
        assert iv["es"].make("platform", iv["es"].IVVA_KIND)[0] is not None
    got = land()
    assert len(got["filed"]) == 1 and T.cadence_due() is True, got
    assert client.post("/api/v1/heartbeat/configure", headers=K,
                       json={"job_switches": {"auto_ivva": False, "auto_ivva_cadence": False}}).status_code == 200
    assert T.armed("on_change")[0] is False


# ══ FU-3209: the registers ════════════════════════════════════════════════════════════════════════════════════════
def test_g119b_fu3209_the_registers():
    assert "`auto_ivva_cadence`" in (ROOT / "docs" / "DEPLOYMENT.md").read_text(encoding="utf-8")
    assert (ROOT / "docs" / "assurance" / "IVVA_SESSION.md").is_file()
    pat = re.compile(r"from agentic_core\.ivva import [^\n]*\b(worker|findings|audit_intake)\b"
                     r"|agentic_core\.ivva\.(worker|findings|audit_intake)\b")
    for f in sorted((ROOT / "agentic_core").rglob("*.py")):
        #  CHANGED ON PURPOSE (G153, FU-3435): the capacity check measures IVVA's jobs by their own runners, in a child; no
        #  module the server reaches imports it (test_g127_fu3226_the_capacity_check_is_registered_)
        if f.name not in ("worker.py", "capacity.py"):
            assert not pat.search(f.read_text(encoding="utf-8", errors="ignore")), f
    src = (ROOT / "agentic_core" / "ivva" / "triggers.py").read_text(encoding="utf-8")
    assert "subprocess" not in src and "scripts" not in src.split('"""', 2)[2], "the server's triggers run a script"
    reg = json.loads((ROOT / "docs" / "FOLLOWUPS.json").read_text(encoding="utf-8"))
    mine = [r for r in reg["items"] if str(r.get("source", "")).startswith("G119b")]
    assert len(mine) == 6 and {r["slot"] for r in mine} <= {"P18.12", "P18.13"}, [r["id"] for r in mine]


# ══ G119b review 1: a failed re-verification cannot be closed past; a builder's id is not renamed; stale is not re-added ═
def test_g119b_review1_a_failed_re_verifications_row_is_re_verified_against_the_original_finding(
        client, iv, sw, monkeypatch):
    """Closing the row a failed re-verification filed is re-verified against the ORIGINAL finding: its own title is
    reported by no check, so read as its own it would always pass and the still-found finding would be closed past."""
    from agentic_core.ivva import triggers as T, worker
    agency, jobs = iv["agency"], iv["jobs"]
    found = [{"title": "a made-up gap kept after its fix", "detail": "made up"}]
    _made_up(monkeypatch, found)
    sw.add("auto_ivva")
    first = client.post("/api/v1/ivva/start", json={"kind": "check", "check": "g119b_made_up"}).json()
    _run_all(jobs)
    f = agency.run_of(first["run"]["id"])["findings"][0]

    @contextlib.contextmanager
    def pinned(c):
        yield ROOT
    monkeypatch.setattr(worker, "pinned", pinned)
    fixed = "c" * 40
    #  a person's re-verification names a row IVVA found with that finding's key: another key or row records nothing
    other = next(x["id"] for x in json.loads(iv["rows"].read_text(encoding="utf-8"))["items"] if x["id"] != f["row"])
    for rv in ({"row": f["row"], "key": "0" * 16}, {"row": other, "key": f["key"]},
               {"row": "FU-999999", "key": f["key"]}):
        bad = client.post("/api/v1/ivva/start", json={"kind": "check", "check": "g119b_made_up",
                                                      "reverify": {**rv, "fixed_at": fixed}})
        assert bad.status_code == 422, (rv, bad.status_code, bad.text[:200])
    r = client.post("/api/v1/ivva/start", json={"kind": "check", "check": "g119b_made_up",
                                                "reverify": {"row": f["row"], "key": f["key"], "fixed_at": fixed}})
    assert r.status_code == 200, r.text[:300]
    _run_all(jobs)
    new = agency.run_of(r.json()["run"]["id"])["reverified"]["new_row"]
    stands = T.finding_of(_row(iv, new))
    assert stands == {"key": f["key"], "check": "g119b_made_up"}, stands
    #  the owning role closes the new row with the finding still there: its re-verification says still found
    got = worker.on_landing("a" * 40, HEAD, changed=lambda a, b: [],
                            closed=lambda a, b: [{"row": new, **stands, "fixed_at": "e" * 40}])
    _run_all(jobs)
    assert agency.run_of(got["filed"][0])["reverified"]["result"] == "still found at the fixing commit"


def test_g119b_review1_a_session_named_in_another_case_or_beside_another_is_not_a_separate_session():
    from agentic_core.ivva import requests as R
    b = "session_madeUpBuilder0001"
    assert R.session_digest(" " + b.lower() + "\n") == R.session_digest(b) == R.session_digest(b.upper()[:8].lower()
                                                                                              + b[8:].upper())
    assert R.session_digest(f"{b} session_madeUpVerifier01") is None
    assert R.session_digest(f"session_madeUpVerifier01/{b}") is None
    assert R.session_digest("SESSION_madeUpVerifier01") is None


def test_g119b_review1_an_invalidated_audit_record_is_not_added_again(tmp_path):
    from agentic_core.ivva import audit_intake as AI
    _audit_records(tmp_path)
    idx = tmp_path / "docs" / "assurance" / "EVIDENCE_INDEX.json"
    AI.intake(root=tmp_path, index=idx, write=True, changed_since=lambda c, r: [])
    later = AI.intake(root=tmp_path, index=idx, write=True, changed_since=lambda c, r: ["agentic_core/api/ivva.py"])
    assert later["invalidated"]
    n = len(json.loads(idx.read_text())["entries"])
    again = AI.intake(root=tmp_path, index=idx, write=True, changed_since=lambda c, r: ["agentic_core/api/ivva.py"])
    assert again["added"] == [] and again["invalidated"] == [], again
    assert len(json.loads(idx.read_text())["entries"]) == n, "stale evidence appended again at every intake"
