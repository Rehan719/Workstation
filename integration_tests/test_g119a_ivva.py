"""G119a (P18.12 part 1) - IVVA, THE AGENCY, RUNNING: its record, its job kinds on the one queue, findings to rows and
QMS records, started by a person.

FU-3199 the agency record read from G107's one catalogue, its line to the Owner and the Board, its G111 identity.
FU-3200 ivva.check, ivva.request and ivva.ingest on the one queue under auto_ivva (off), started by a person only, run as
the platform's ivva identity; a job a machine queued runs nothing; an unregistered check is refused.
FU-3201 a check's findings become rows (scripts/followups.py add) and QMS records, each with its class and its commit.
FU-3202 at arm's length: the AI CEO cannot instruct IVVA (403); IVVA closes, approves, accepts and verifies nothing.
FU-3203 the registers.

Blinds (S/plan/G119a.blinds.md): the CEO instructing IVVA; IVVA closing a finding; a check run by a machine; a finding
without its commit - each seen red.
"""
from __future__ import annotations

import asyncio
import hashlib
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "integration_tests"))

from test_mvp_spine import client  # noqa: E402,F401

ON = {"switch_on": lambda s: True}
OFF = {"switch_on": lambda s: False}


@pytest.fixture
def iv(monkeypatch, tmp_path):
    """The agency's stores in this test's folder; a register copy for the row writer; the platform ivva identity."""
    from agentic_core.auth import entity_service as es
    from agentic_core.ivva import agency, worker  # noqa: F401 - the Owner's worker registers the three runners
    from agentic_core.organism import jobs
    from agentic_core import plan_followups  # noqa: F401 - imported before its root is set below, so it keeps the tree's
    monkeypatch.setenv("AUTH_ENABLED", "false")
    monkeypatch.setattr(jobs, "jobs_dir", lambda: tmp_path / "jobs")
    monkeypatch.setattr(agency, "store_path", lambda: tmp_path / "ivva" / "runs.json")
    rows = tmp_path / "rows"
    (rows / "docs").mkdir(parents=True)
    for f in ("FOLLOWUPS.json", "FABLE_DELIVERY_PROMPT.md", "WORKSTATION_IDBO_LIVING_PLAN.md"):
        shutil.copy(ROOT / "docs" / f, rows / "docs" / f)
    monkeypatch.setenv("WORKSTATION_FOLLOWUPS_ROOT", str(rows))
    if es.live(es.PLATFORM, es.IVVA_KIND) is None:
        acct, why = es.make(es.PLATFORM, es.IVVA_KIND)
        assert acct is not None, why
    return {"rows": rows / "docs" / "FOLLOWUPS.json", "tmp": tmp_path, "agency": agency, "jobs": jobs, "es": es}


def _start(client, body, code=200):
    r = client.post("/api/v1/ivva/start", json=body)
    assert r.status_code == code, (code, r.status_code, r.text[:400])
    return r.json()


def _claim_run(jobs):
    j = jobs.claim(jobs.IVVA_KINDS, **ON)
    assert j is not None, "a person's start was not claimed with the switch on"
    asyncio.run(jobs.run(j))
    return jobs.fold(jobs.read_rows())[j["id"]]


def _made_up_check(monkeypatch, found, seen=None):
    from agentic_core.ivva import checks as C

    def run(root):
        from agentic_core.auth import entity_service as es
        if seen is not None:
            seen.append(es.acting())
        return list(found)
    monkeypatch.setitem(C.CHECKS, "g119a_made_up", {"what": "a made-up check", "seat": "ivva_reproducer",
                                                    "class": "E1", "run": run})


# ══ FU-3199: the agency's record, from the one catalogue ═══════════════════════════════════════════════════════════
def test_g119a_fu3199_the_agency_record_is_the_catalogues_with_its_line_to_the_owner_and_the_board(client, iv):
    from agentic_core.api import swarm
    rec = client.get("/api/v1/ivva/agency").json()
    cat = [s for s in swarm.catalogue() if s["tier"] == "ivva_seat"]
    assert rec["seat_count"] == len(cat) == 11 and {s["seat_id"] for s in rec["seats"]} == {s["seat_id"] for s in cat}
    assert rec["agency"]["seat_id"] == "ivva" and rec["agency"]["parent"] == "owner_and_board"
    assert rec["reporting_line"] == "independent_assurance" and rec["reports_to"] == ["owner", "board"]
    assert rec["sponsor"] == "dir_governance" and set(rec["never"]) >= {"approve", "release", "sign", "decide", "close"}
    assert all(s["parent"] == "ivva" and s["reporting_line"] == "independent_assurance" for s in rec["seats"])
    idn = rec["identity"]
    assert idn["role"] == "ivva" and idn["live"] is True and idn["grants_are"] == "read only"
    acct = iv["es"].live("platform", iv["es"].IVVA_KIND)
    assert acct["user_id"] not in json.dumps(rec), "the identity's account id is shown"
    assert rec["job_kinds"] == ["ivva.check", "ivva.request", "ivva.ingest"] and rec["switch"] == "auto_ivva"


# ══ FU-3200: on the one queue, switch off, started by a person, refused otherwise ═════════════════════════════════
def test_g119a_fu3200_the_switch_off_claims_nothing_and_says_so_and_an_unregistered_check_is_refused(client, iv):
    jobs = iv["jobs"]
    for k in ("ivva.check", "ivva.request", "ivva.ingest"):        # G119b's cadence is its own (test_g119b)
        spec = jobs.JOB_KINDS[k]
        assert spec["switch"] == "auto_ivva" and not spec["default_on"] and not spec["periodic"]
        assert k not in jobs.DUE and k not in jobs.FEEDERS, "an IVVA kind is scheduled or fed"
    from agentic_core.organism.heartbeat import heartbeat
    assert heartbeat.job_switch("auto_ivva") is False, "auto_ivva is not off by default"
    out = _start(client, {"kind": "check", "check": "ivva_acceptance"})
    assert out["switch"]["on"] is False and "nothing is claimed" in out["said"]
    assert jobs.claim(jobs.IVVA_KINDS, **OFF) is None
    st = client.get("/api/v1/ivva/status").json()
    assert st["switch"]["on"] is False and "nothing is claimed" in st["switch"]["said"]
    assert st["queue"] == {"queued": 1} and st["directing_acts"] == []
    assert "not independently verified" in st["verified"]
    #  the server's beat never claims one, even with the switch on: the Owner's command on a development machine runs it
    beat = asyncio.run(jobs.on_beat("ACTIVE_FOCUS", lambda s: s == "auto_ivva", {}))
    assert not [c for c in beat["claimed"] if c["kind"].startswith("ivva.")], beat
    from agentic_core.ivva import worker
    assert worker.main([]) == 0                              # off: the worker claims nothing
    assert jobs.fold(jobs.read_rows())[out["job"]["id"]]["state"] == "queued"
    bad = client.post("/api/v1/ivva/start", json={"kind": "check", "check": "no_such_check"})
    assert bad.status_code == 422 and "not a registered IVVA check" in bad.text
    assert client.get("/api/v1/ivva/status").json()["queue"] == {"queued": 1}


def test_g119a_fu3200_a_check_run_by_a_machine_runs_nothing(client, iv, monkeypatch):
    agency, jobs, es = iv["agency"], iv["jobs"], iv["es"]
    acct = es.live("platform", es.IVVA_KIND)
    #  a job queued straight onto the queue, naming a run no person started: ended at its claim, never run
    forged = jobs.enqueue("ivva.check", payload={"as": acct["user_id"], "scope": "platform", "run": "ivva-run-forged",
                                                 "started_by": agency.SINGLE_USER})
    assert jobs.claim(jobs.IVVA_KINDS, **ON) is None
    got = jobs.fold(jobs.read_rows())[forged["id"]]
    assert got["state"] != "leased" and "no person started" in str(got["reason"]), got
    #  a run record a machine wrote, not a person: refused the same way
    agency._write(lambda rows: rows.append({"id": "ivva-run-m", "kind": "check", "check": "ivva_acceptance",
                                            "started_by": {"kind": "machine", "account": "loop"}, "job": None}))
    j2 = jobs.enqueue("ivva.check", payload={"as": acct["user_id"], "scope": "platform", "run": "ivva-run-m",
                                             "started_by": "loop"})
    assert jobs.claim(jobs.IVVA_KINDS, **ON) is None
    assert "no person started" in str(jobs.fold(jobs.read_rows())[j2["id"]]["reason"])
    #  and a machine never starts one: a service identity, a job running as one, a loop principal, a machine's account
    monkeypatch.setenv("AUTH_ENABLED", "true")
    for who in ({"username": "lp", "user_id": "u-lp", "role": "loop", "account_kind": "loop_principal"},
                {"username": "mcp", "user_id": "u-mcp", "role": "admin", "account_kind": "mcp_client"}, acct):
        with pytest.raises(agency.Refused) as e:
            agency.start(who, {"kind": "check", "check": "ivva_acceptance"})
        assert e.value.status == 403 and e.value.detail == agency.PERSON_REFUSAL, who
    with es.running_as(acct):
        with pytest.raises(agency.Refused) as e:
            agency.start({"username": "o", "user_id": "u-o", "role": "admin"}, {"kind": "check",
                                                                                 "check": "ivva_acceptance"})
        assert e.value.status == 403
    with pytest.raises(agency.Refused) as e:                     # a person who is not the Owner
        agency.start({"username": "p", "user_id": "u-p", "role": "user"}, {"kind": "check", "check": "ivva_acceptance"})
    assert e.value.status == 403 and e.value.detail == agency.OWNER_ONLY
    monkeypatch.setenv("AUTH_ENABLED", "false")
    #  no live identity: nothing is started
    monkeypatch.setattr(es, "live", lambda *a, **k: None)
    r = client.post("/api/v1/ivva/start", json={"kind": "check", "check": "ivva_acceptance"})
    assert r.status_code == 409 and "ivva identity" in r.text


# ══ FU-3201: findings to rows and QMS records, each with its class and its commit ═════════════════════════════════
def test_g119a_fu3201_a_persons_check_files_a_row_and_a_qms_record_with_its_class_and_commit(client, iv, monkeypatch):
    from agentic_core.vbs.registry import qms
    jobs, es = iv["jobs"], iv["es"]
    seen = []
    _made_up_check(monkeypatch, [{"title": "a made-up gap the check found", "detail": "made up for the guard"}], seen)
    head = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    out = _start(client, {"kind": "check", "check": "g119a_made_up"})
    done = _claim_run(jobs)
    assert done["state"] == "done", done
    assert seen and seen[0]["kind"] == es.IVVA_KIND, "the check did not run as the ivva identity"
    run = iv["agency"].run_of(out["run"]["id"])
    assert run["state"] == "ran" and run["commit"] == head and len(run["findings"]) == 1, run
    f = run["findings"][0]
    assert f["class"] == "E1" and f["commit"] == head and f["verified"] == "not independently verified" and f["new"]
    reg = json.loads(iv["rows"].read_text(encoding="utf-8"))
    row = next(r for r in reg["items"] if r["id"] == f["row"])
    assert row["status"] == "open" and "Found by IVVA" in row["why"] and head in row["why"]
    assert "Evidence class E1" in row["why"] and "not independently verified" in row["why"]
    assert row["source"].startswith("IVVA check g119a_made_up")
    d = next(x for x in qms.defects if x["id"] == f["qms"])
    assert d["label"] == "ivva-finding" and d["found_by"] == "IVVA" and d["status"] == "open"
    assert d["meta"]["row"] == f["row"] and d["meta"]["commit"] == head and d["meta"]["evidence_class"] == "E1"
    #  found again while its row is open: the same row and record are cited, nothing new is filed
    n = len(reg["items"])
    _start(client, {"kind": "check", "check": "g119a_made_up"})
    _claim_run(jobs)
    again = iv["agency"].runs()[-1]["findings"][0]
    assert again["row"] == f["row"] and again["qms"] == f["qms"] and again["new"] is False
    assert len(json.loads(iv["rows"].read_text(encoding="utf-8"))["items"]) == n


def test_g119a_fu3201_a_finding_without_its_commit_is_never_filed(client, iv, monkeypatch):
    from agentic_core.ivva import agency, findings as F, worker
    jobs = iv["jobs"]
    _made_up_check(monkeypatch, [{"title": "a made-up gap with no commit"}])
    for bad in (None, "", "abc123", "Z" * 40):
        with pytest.raises(F.FindingRefused) as e:
            F.file_finding("ivva-run-x", "g119a_made_up", {"title": "t"}, bad, "E1")
        assert "exact commit" in str(e.value)
    with pytest.raises(F.FindingRefused):
        F.file_finding("ivva-run-x", "g119a_made_up", {"title": "t"}, "a" * 40, "E9")
    before = iv["rows"].read_bytes()
    monkeypatch.setattr(worker, "commit", lambda: (None, "the repository's commit could not be read here"))
    out = _start(client, {"kind": "check", "check": "g119a_made_up"})
    _claim_run(jobs)
    run = agency.run_of(out["run"]["id"])
    assert run["state"] == "not measured" and not run.get("findings"), run
    assert iv["rows"].read_bytes() == before, "a finding with no commit was filed"


# ══ FU-3202: at arm's length - never instructed by the AI CEO, never closing, approving or deciding ═══════════════
def test_g119a_fu3202_the_ai_ceo_cannot_instruct_ivva_and_a_status_read_changes_nothing(client, iv):
    from fastapi import HTTPException
    from agentic_core.api import swarm
    for on in ("cascade_ceo", "CEO", "ai_ceo", "cascade_cfo", "bto", None):
        r = client.post("/api/v1/ivva/start", json={"kind": "check", "check": "ivva_acceptance", "on_behalf_of": on})
        assert r.status_code == 403 and "cannot instruct" in r.json()["detail"], (on, r.text[:200])
        r = client.post("/api/v1/ivva/start", json={"kind": "check", "check": "ivva_acceptance", "instructed_by": on})
        assert r.status_code == 403, on
    assert not iv["agency"].store_path().exists(), "an instruction from the CEO's line wrote a run"
    assert _start(client, {"kind": "check", "check": "ivva_acceptance", "on_behalf_of": "board"})["job"]["id"]
    for where in ("delegation", "cascade"):                     # G107's refusal: no IVVA seat under the CEO
        with pytest.raises(HTTPException) as e:
            swarm.refuse_ivva_under_ceo(["Reproducer"], where)
        assert e.value.status_code == 403
    before = (iv["agency"].store_path().read_bytes(), (iv["tmp"] / "jobs" / "jobs.jsonl").read_bytes())
    for _ in range(2):
        assert client.get("/api/v1/ivva/status").status_code == 200
        assert client.get("/api/v1/ivva/agency").status_code == 200
    assert (iv["agency"].store_path().read_bytes(), (iv["tmp"] / "jobs" / "jobs.jsonl").read_bytes()) == before
    #  W3549: the status read while a loop principal acts (the AI's own account), and in the AI CEO's name: the same
    #  answer, nothing changed
    from agentic_core.auth import loop_principals as lp
    ceo = {"username": "a-made-up-loop-account", "user_id": "u-made-up-loop", "role": lp.LOOP_ROLE,
           "account_kind": lp.ACCOUNT_KIND, "made_by": lp.COMMAND, "loop_role": sorted(lp.ROLES)[0]}
    assert lp.is_loop_principal(ceo)
    token = lp._ACTING.set(None)
    try:
        lp.note_acting(ceo)
        assert lp.acting() is not None and iv["agency"].status()["directing_acts"] == []
    finally:
        lp._ACTING.reset(token)
    assert client.get("/api/v1/ivva/status", params={"on_behalf_of": "cascade_ceo"}).json()["directing_acts"] == []
    assert (iv["agency"].store_path().read_bytes(), (iv["tmp"] / "jobs" / "jobs.jsonl").read_bytes()) == before


def _directs_ivva(files, tails):
    """(file, the route's words) for each page's source that names an act on IVVA, or writes to any path of it."""
    out = []
    for name, src in files:
        code = re.sub(r"(?s:/\*.*?\*/)|(?m:^[ \t]*//[^\n]*$)", "", src)
        out += [(name, t) for t in tails if t in code]
        out += [(name, "a write to IVVA") for m in re.finditer(r"/ivva\b[^;]{0,200}?method:\s*['\"](?!GET)", code)]
    return out


def test_g119a_w3549_no_page_offers_a_directing_act(client):
    """P18.12 clause 3, second half: every act on IVVA the server has (each route that writes, with an ivva part in its
    path) is read from the live routes, and no page's source names one. A page planted with one is found."""
    acts = {r.path for r in client.app.routes for m in getattr(r, "methods", None) or ()
            if m not in ("GET", "HEAD", "OPTIONS") and "ivva" in getattr(r, "path", "").split("/")}
    assert {"/api/v1/ivva/start", "/api/v1/org/{vsb_id}/ivva/start", "/api/v1/org/{vsb_id}/ivva/switch"} <= acts, acts
    tails = sorted({"/ivva/" + p.split("/ivva/", 1)[1].split("/")[0] for p in acts})
    pages = [(p.relative_to(ROOT).as_posix(), p.read_text(encoding="utf-8"))
             for p in sorted((ROOT / "apps" / "workstation-superapp" / "src").rglob("*.ts*"))
             if ".test." not in p.name and ".fixture." not in p.name]
    assert len(pages) > 100 and any("/ivva`" in s for _, s in pages), "the pages were not read"
    assert _directs_ivva(pages, tails) == [], "a page offers an act that directs IVVA"
    assert len(re.findall("apiJson|fetch", "".join(re.sub(r"(?s:/\*.*?\*/)|(?m:^[ \t]*//[^\n]*$)", "", s)
                                                    for _, s in pages))) > 500, "the pages' own code was not read"
    for bad in ("// a page\napiJson('/api/v1/ivva/start', { method: 'POST', body: { on_behalf_of: 'cascade_ceo' } })",
                "apiJson(`/api/v1/org/${v}/ivva/switch`, { method: 'POST' })", "apiJson(`${b}/ivva`, { method: 'POST' })"):
        assert _directs_ivva([("a made-up page", bad)], tails), bad


def test_g119a_fu3202_ivva_never_closes_a_row_or_a_finding_and_decides_nothing(client, iv):
    from agentic_core import owner_records
    from agentic_core.ops import verify
    from agentic_core.vbs.registry import qms
    es = iv["es"]
    acct = es.live("platform", es.IVVA_KIND)
    reg = json.loads(iv["rows"].read_text(encoding="utf-8"))
    some = next(r["id"] for r in reg["items"] if r.get("status") == "open")
    before = iv["rows"].read_bytes()
    env = {**os.environ, "WORKSTATION_IVVA_RUN": "ivva-run-g119a"}
    acts = (["close", some, "--by", "W3460"], ["drop", some, "--note", "made up"], ["reslot", some, "--slot", "auto"],
            ["reopen", some, "--because", "made up", "--by", "W3460"], ["done", "P0.0", "--by", "W3460"],
            ["batch", some, "--round", "W3460", "--file", "x", "--by", "W3460"], ["reprioritise", some, "--tier", "3"],
            ["route", "--slot", "P0.0"], ["render"],
            ["owner-word", "P0.0", "--date", "2026-12-25", "--said", "made up", "--by", "W3460"])
    #  W3549: every act the row writer has but `add` and its reads, by its own list, so a new one is driven here too
    src = (ROOT / "scripts" / "followups.py").read_text(encoding="utf-8")
    named = set(re.findall(r'sub\.add_parser\("([a-z-]+)"', src))
    reads = set(re.findall(r'"([a-z-]+)"', re.search(r"_reads = \(([^)]*)\)", src).group(1)))
    assert len(named) > 15 and {a[0] for a in acts} == named - reads - {"add"}, named - reads - {"add"}
    for args in acts:
        done = subprocess.run([sys.executable, str(ROOT / "scripts" / "followups.py"), *args], env=env,
                              capture_output=True, text=True, timeout=120)
        assert done.returncode != 0 and "an IVVA run registers findings" in done.stderr, (args, done.stderr[-300:])
    done = subprocess.run([sys.executable, str(ROOT / "scripts" / "followups.py"), "close", some, "--by", "IVVA"],
                          capture_output=True, text=True, timeout=120)
    assert done.returncode != 0 and "IVVA never" in (done.stdout + done.stderr), done.stdout[-300:]
    assert iv["rows"].read_bytes() == before, "a row was closed in IVVA's name"
    d = qms.open_ivva_finding(row="FU-0-g119a", check="g119a", seat="ivva_reproducer", commit="a" * 40,
                              evidence_class="E1", title="a made-up finding", run_id="ivva-run-g119a",
                              verified="not independently verified")
    with es.running_as(acct):
        for close in (lambda: qms.correct_defect(d["id"], "made up"),
                      lambda: qms.reverify_defect(d["id"], {"coverage": 1.0}),
                      lambda: qms.dispose_defect(d["id"], "not_reproducible", "made up", "ivva", False)):
            with pytest.raises(PermissionError):
                close()
        with pytest.raises(owner_records.Refused):              # the Owner's records: a release, a hold release
            owner_records.record("children-release", "release")
        with pytest.raises(verify.Refused) as e:                # a VerificationResult
            verify.record("closure", "inc-g119a", {}, acct)
        assert "never verifies" in str(e.value)
        #  W3549: the one place a VerificationResult is written is the one refused above
        writers = [p.relative_to(ROOT).as_posix() for p in (ROOT / "agentic_core").rglob("*.py")
                   if 'C.check("VerificationResult"' in p.read_text(encoding="utf-8", errors="replace")]
        assert writers == ["agentic_core/ops/verify.py"], writers
        sys.path.insert(0, str(ROOT / "scripts"))
        import dependency_audit
        with pytest.raises(dependency_audit.Refused):            # dependency acceptance
            dependency_audit.accept({"entries": []}, "npm", "x", "GHSA-x", "made up", "2026-12-25", "GHSA-x")
    assert next(x for x in qms.defects if x["id"] == d["id"])["status"] == "open"


# ══ FU-3200: a request is prepared, never a session started; a sealed record taken back by its digest ═════════════
def test_g119a_fu3200_a_request_refuses_an_answer_or_a_claim_and_an_ingest_keeps_only_a_class_its_kind_carries(
        client, iv, monkeypatch):
    from agentic_core.ivva import worker
    jobs, agency = iv["jobs"], iv["agency"]
    head = "b" * 40
    for packet in (["docs/AUDIT_CALIBRATION.json"], ["docs/audit_kits/x.json"], ["S/plan/G119a.notes.md"],
                   ["S/plan/G119a.blinds.md"], ["S/plan/G119a.review1.txt"], ["docs/ASSURANCE_GRAPH.json"],
                   ["docs/FABLE_DELIVERY_PROMPT.md"], ["docs/WORKSTATION_IDBO_LIVING_PLAN.md"],
                   ["docs/FOLLOWUPS.json"], ["../outside.txt"], []):
        r = client.post("/api/v1/ivva/start", json={"kind": "request", "request": {
            "kind": "assess", "commit": head, "slices": ["ivva"], "packet": packet}})
        assert r.status_code == 422, (packet, r.text[:200])
    out = _start(client, {"kind": "request", "request": {"kind": "refute", "commit": head, "slices": ["ivva"],
                                                         "packet": ["docs/IVVA_ACCEPTANCE.json"]}})
    _claim_run(jobs)
    run = agency.run_of(out["run"]["id"])
    assert run["state"] == "prepared" and len(run["request"]["packet_digest"]) == 64
    assert "never by IVVA" in run["request"]["session"]
    monkeypatch.setattr(worker, "returns_dir", lambda: iv["tmp"] / "returns")
    (iv["tmp"] / "returns").mkdir()

    def sealed(rec):
        raw = json.dumps(rec).encode()
        dg = hashlib.sha256(raw).hexdigest()
        (iv["tmp"] / "returns" / f"{dg}.json").write_bytes(raw)
        return dg
    #  CHANGED ON PURPOSE (G120, P18.13): an E4 return points at the audit's own reproduction record (made up here), which
    #  the evidence index would take; the class word alone is refused
    from agentic_core.ivva import checks as C
    import test_g120_audit_evidence as g120
    g120.trust(monkeypatch)                                 # G120b: the made-up launcher's key
    g120.audit_records(iv["tmp"] / "tree")
    monkeypatch.setattr(C, "ROOT", iv["tmp"] / "tree")
    ok = sealed({"record_kind": "reproduction", "class": "E4", "commit": head,
                 "pointer": "docs/assurance/reproductions/g45_made_up.json#governance-1"})
    over = sealed({"record_kind": "inspection", "class": "E4", "commit": head})
    for dg, state in ((ok, "ingested"), (over, "refused")):
        o = _start(client, {"kind": "ingest", "digest": dg})
        _claim_run(jobs)
        assert agency.run_of(o["run"]["id"])["state"] == state, dg
    assert agency.run_of(o["run"]["id"])["state"] == "refused"
    got = [r for r in agency.runs() if r.get("state") == "ingested"][0]["ingested"]
    assert got["class"] == "E4" and got["verified"] == "independently verified"


# ══ FU-3203: the registers ════════════════════════════════════════════════════════════════════════════════════════
def test_g119a_fu3203_the_registers_name_the_agency():
    pp = json.loads((ROOT / "docs" / "PROTECTED_PATHS.json").read_text(encoding="utf-8"))
    globs = {p.get("glob") for p in (pp.get("paths") if isinstance(pp, dict) else pp) or [] if isinstance(p, dict)}
    assert "agentic_core/ivva/**" in globs or "agentic_core/ivva/" in globs, "the agency's modules are not protected"
    assert "`auto_ivva`" in (ROOT / "docs" / "DEPLOYMENT.md").read_text(encoding="utf-8")
    #  the server reaches neither the worker nor the row writer's caller: only the Owner's command imports them
    import re
    pat = re.compile(r"from agentic_core\.ivva import [^\n]*\b(worker|findings)\b|agentic_core\.ivva\.(worker|findings)\b")
    for f in sorted((ROOT / "agentic_core").rglob("*.py")):
        #  CHANGED ON PURPOSE (G153, FU-3435): the capacity check, imported by the worker alone, measures IVVA's jobs by their
        #  own runners in a child (test_g127_fu3226_the_capacity_check_is_registered_ holds that no other module does)
        if f.name not in ("worker.py", "capacity.py"):
            assert not pat.search(f.read_text(encoding="utf-8", errors="ignore")), f
    reg = json.loads((ROOT / "docs" / "FOLLOWUPS.json").read_text(encoding="utf-8"))
    mine = [r for r in reg["items"] if str(r.get("source", "")).startswith("G119a")]
    assert len(mine) == 5 and all(r["slot"] == "P18.12" for r in mine), [r["id"] for r in mine]


# ══ G119a review 1: auto_ivva is turned on only by the Owner at their own session ═════════════════════════════════
def test_g119ar1_auto_ivva_is_turned_on_by_the_owners_session_never_by_an_issued_key(client, monkeypatch, tmp_path):
    """The Owner's issued key (an administrator's, so it passes the mount) is refused turning auto_ivva on, as POST
    /api/v1/ivva/start refuses it; nothing of the call is applied. The Owner's session turns it on; a key turns it off."""
    from test_mvp_spine import _w1950_stores
    from agentic_core.organism.heartbeat import heartbeat
    pw, N = _w1950_stores(client, monkeypatch, tmp_path, "g119ar1")
    t = client.post("/api/v1/auth/token", data={"username": N["adm"], "password": pw})
    assert t.status_code == 200, t.text[:200]
    S = {"Authorization": f"Bearer {t.json()['access_token']}"}
    k = client.post("/api/v1/auth/api-key", headers=S)
    assert k.status_code == 200 and k.json()["api_key"].startswith("wstn_"), k.text[:200]
    K = {"Authorization": f"Bearer {k.json()['api_key']}"}
    monkeypatch.setattr(heartbeat, "job_switches", {})
    monkeypatch.setattr(heartbeat, "interval_seconds", heartbeat.interval_seconds)
    monkeypatch.setattr(heartbeat, "_save_autonomy", lambda: None)
    r = client.post("/api/v1/heartbeat/configure", headers=K,
                    json={"interval_seconds": 77, "job_switches": {"auto_ivva": True}})
    assert r.status_code == 403 and "auto_ivva" in r.text, (r.status_code, r.text[:300])
    assert heartbeat.job_switch("auto_ivva") is False and heartbeat.interval_seconds != 77, "a refused call applied"
    assert client.post("/api/v1/heartbeat/configure", headers=S,
                       json={"job_switches": {"auto_ivva": True}}).status_code == 200
    assert heartbeat.job_switch("auto_ivva") is True
    assert client.post("/api/v1/heartbeat/configure", headers=K,
                       json={"job_switches": {"auto_ivva": False}}).status_code == 200
    assert heartbeat.job_switch("auto_ivva") is False


# ══ G119a review 2: the answer files, the class table and the acceptance rule are reused, never retyped ══════════════
def test_g119a_review2_a_packet_never_carries_any_answer_file_and_the_rules_are_the_registers_own(iv, monkeypatch,
                                                                                                  tmp_path):
    """A packet listing ANY of the audit's answer files (scripts/tester_sandbox.py ANSWER_FILES, their one tuple) is
    refused: three of eleven were held, so a calibration's results, the tester set or an instrument's holdouts passed.
    A sealed record's class is kept by evidence_index's own CLASS_FROM (E7 only for a certifying outside document), and
    the acceptance check reads the assurance graph's own rule, not a looser copy of it."""
    import importlib.util
    from agentic_core.ivva import requests as R
    from agentic_core.ivva import worker
    spec = importlib.util.spec_from_file_location("_g119ar2_sb", ROOT / "scripts" / "tester_sandbox.py")
    sb = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(sb)
    assert tuple(a.rstrip("/") for a in R.ANSWER_FILES) == tuple(a.rstrip("/") for a in sb.ANSWER_FILES)
    head = "c" * 40
    for a in sb.ANSWER_FILES:
        for rel in (a, a.rstrip("/") + "/x.json"):
            with pytest.raises(R.RequestRefused):
                R.validate({"kind": "assess", "commit": head, "slices": ["ivva"], "packet": [rel]})
    R.validate({"kind": "assess", "commit": head, "slices": ["ivva"], "packet": ["docs/IVVA_ACCEPTANCE.json"]})
    #  a sealed record: its class by the index's own table
    monkeypatch.setattr(worker, "returns_dir", lambda: tmp_path / "returns")
    (tmp_path / "returns").mkdir()

    def sealed(rec):
        raw = json.dumps({**rec, "commit": head}).encode()
        dg = hashlib.sha256(raw).hexdigest()
        (tmp_path / "returns" / f"{dg}.json").write_bytes(raw)
        return dg
    assert worker.ingest(sealed({"record_kind": "attack_census", "class": "E2"}))["class"] == "E2"
    assert worker.ingest(sealed({"record_kind": "external_document", "class": "E7",
                                 "doc_kind": "certificate"}))["class"] == "E7"
    for rec in ({"record_kind": "external_document", "class": "E7", "doc_kind": "letter"},
                {"record_kind": "guard", "class": "E3"}, {"record_kind": "no_such_kind", "class": "E1"}):
        with pytest.raises(R.RequestRefused):
            worker.ingest(sealed(rec))
    #  the acceptance check: the graph's own rule (a test naming no negative is found)
    root = tmp_path / "root"
    (root / "scripts").mkdir(parents=True)
    (root / "docs").mkdir()
    shutil.copy(ROOT / "scripts" / "assurance_graph.py", root / "scripts" / "assurance_graph.py")
    shutil.copy(ROOT / "docs" / "FOLLOWUPS.json", root / "docs" / "FOLLOWUPS.json")
    (root / "integration_tests").symlink_to(ROOT / "integration_tests", target_is_directory=True)
    doc = json.loads((ROOT / "docs" / "IVVA_ACCEPTANCE.json").read_text(encoding="utf-8"))
    assert worker.acceptance_owned(ROOT) == []                     # the tree, as the graph reads it
    doc["tests"][0]["negative"] = ""
    (root / "docs" / "IVVA_ACCEPTANCE.json").write_text(json.dumps(doc), encoding="utf-8")
    found = worker.acceptance_owned(root)
    assert [f for f in found if "names no negative" in f["detail"]], found


# ══ wave 4 batch E landing (W3468): every switch wave 4 landed is turned on only by the Owner at their own session ══
#  The kinds wave 4 landed (or, for the observation, gave new work: G112's growth re-reads ride it), with their switch.
#  A wave that lands a switch adds it here and to agentic_core/api/heartbeat.py PERSON_ONLY_SWITCHES.
WAVE4_SWITCHES = {"org.role_duties": "auto_role_duties",                    # G110b, standing duties
                  "organisation_observation": "auto_organisation_observation",  # G112, the growth re-reads
                  "ivva.check": "auto_ivva", "ivva.request": "auto_ivva", "ivva.ingest": "auto_ivva",   # G119a
                  "ivva.cadence": "auto_ivva_cadence"}                          # G119b


def test_g119a_landing_every_wave4_switch_is_turned_on_only_by_the_owners_session(client, monkeypatch, tmp_path):
    """G119a review 1 refused an issued key turning auto_ivva on through POST /api/v1/heartbeat/configure; the same
    key could still turn on G110b's auto_role_duties and the observation G112's re-reads ride. Each wave 4 switch is
    now refused to a key (403, nothing of the call applied), turned on by the Owner's session, and off by the key."""
    from test_mvp_spine import _w1950_stores
    from agentic_core.api import heartbeat as hb_api
    from agentic_core.organism import jobs
    from agentic_core.organism.heartbeat import heartbeat
    assert {k: jobs.JOB_KINDS[k]["switch"] for k in WAVE4_SWITCHES} == WAVE4_SWITCHES
    assert set(hb_api.PERSON_ONLY_SWITCHES) == set(WAVE4_SWITCHES.values()), hb_api.PERSON_ONLY_SWITCHES
    pw, N = _w1950_stores(client, monkeypatch, tmp_path, "g119al")
    t = client.post("/api/v1/auth/token", data={"username": N["adm"], "password": pw})
    assert t.status_code == 200, t.text[:200]
    S = {"Authorization": f"Bearer {t.json()['access_token']}"}
    k = client.post("/api/v1/auth/api-key", headers=S)
    assert k.status_code == 200, k.text[:200]
    K = {"Authorization": f"Bearer {k.json()['api_key']}"}
    monkeypatch.setattr(heartbeat, "job_switches", {})
    monkeypatch.setattr(heartbeat, "interval_seconds", heartbeat.interval_seconds)
    monkeypatch.setattr(heartbeat, "_save_autonomy", lambda: None)
    for sw in sorted(set(WAVE4_SWITCHES.values())):
        r = client.post("/api/v1/heartbeat/configure", headers=K,
                        json={"interval_seconds": 77, "job_switches": {sw: True}})
        assert r.status_code == 403 and sw in r.text, (sw, r.status_code, r.text[:300])
        assert heartbeat.job_switch(sw) is False and heartbeat.interval_seconds != 77, (sw, "a refused call applied")
        assert client.post("/api/v1/heartbeat/configure", headers=S, json={"job_switches": {sw: True}}).status_code == 200
        assert heartbeat.job_switch(sw) is True, sw
        assert client.post("/api/v1/heartbeat/configure", headers=K, json={"job_switches": {sw: False}}).status_code == 200
        assert heartbeat.job_switch(sw) is False, sw
