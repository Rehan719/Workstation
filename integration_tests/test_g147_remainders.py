"""G147 - THE REMAINDERS OF P18.11, P18.17 AND P18.18, and P12.6's environment rows read again.

P18.11 (FU-3210) the vital signs' other sources: the economy, the screen, tickets, requests, role duties by outcome.
P18.17 (FU-3261, FU-3131) an unclassed licence, one computation, no lock changed; the register's first read shortened.
P18.18 (FU-3240) an entity's repository tests in the box with a blind per archetype kit, the readiness card, review
       requests in G124's fields.
P12.6  the set the Owner signed is the set in the tree (its requests' digest), and each clause's guard is there.

Made-up records only, in this test's own folders; sign-in and the sandbox's worker setting are set by monkeypatch in
this process only. Nothing connects outward, decides, releases a hold or deletes an entity; no switch is flipped.
Blinds: S/plan/G147.blinds.md."""
from __future__ import annotations

import asyncio
import json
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

A, B = "vsb-g147-alpha", "vsb-g147-beta"
NEW_SIGNS = ("role_duties_by_outcome", "economy_cycles_posted", "economy_cash_virtual_wst", "screen_latest",
             "tickets_by_state", "requests_by_state")


# ══ P18.11, FU-3210: the statement's other sources ══════════════════════════════════════════════════════════════════
@pytest.fixture
def own(monkeypatch, tmp_path):
    """Every store the vital signs read, in this test's folder."""
    from agentic_core.api import commissions as cm
    from agentic_core.customers import records as rc
    from agentic_core.economy import ledger, living_vsbs
    from agentic_core.org import assignments
    from agentic_core.organism import jobs, vitals
    from agentic_core.support import tickets
    monkeypatch.setattr(assignments, "_path", lambda v: tmp_path / "org" / v / "assignments.json")
    monkeypatch.setattr(cm, "_store", lambda: tmp_path / "commissions.json")
    monkeypatch.setattr(jobs, "jobs_dir", lambda: tmp_path / "jobs")
    monkeypatch.setattr(vitals, "_setpoints_path", lambda v: tmp_path / "org" / v / "vital_setpoints.json")
    monkeypatch.setattr(ledger, "_STORE", tmp_path / "economy")
    monkeypatch.setattr(living_vsbs, "_HISTORY", tmp_path / "history.json")
    monkeypatch.setattr(tickets, "_store", lambda: tmp_path / "tickets.json")
    monkeypatch.setattr(rc, "path", lambda v: tmp_path / "customers" / f"{v}.json")
    return tmp_path


def _put(path, doc):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(doc), encoding="utf-8")


def _books(root, vid, tokens, cash):
    from agentic_core.economy import ledger
    b = ledger._new_books(vid)
    b["entries"] = [{"memo": "cycle intake", "ref": t} for t in tokens]
    b["accounts"] = {"cash": cash}
    _put(root / "economy" / f"{vid}_ledger.json", b)


def _fill(root):
    """Alpha's own records, and Beta's beside them in every shared store: none of Beta's may reach Alpha."""
    def duty(n, state):
        return {"assignment_id": f"as-{n:012x}", "state": state, "responsible_seat": "cascade_cfo", "due": None,
                "failure": None, "checks": [], "from_duty": {"seat_id": "cascade_cfo", "duty_key": "cascade_cfo#0",
                                                             "period": f"2026-W{n}"}}
    plain = {**duty(9, "open")}
    plain.pop("from_duty")
    _put(root / "org" / A / "assignments.json", {"assignments": [duty(1, "accepted"), duty(2, "accepted"),
                                                                 duty(3, "failed"), plain]})
    _put(root / "org" / B / "assignments.json", {"assignments": [duty(n, "delivered") for n in range(20, 25)]})
    _books(root, A, ["c1", "c2", "c2", "c3"], 41.5)
    _books(root, B, [f"b{i}" for i in range(9)], -7.0)
    _put(root / "history.json", {A: {"overall": "caution", "last_at": "2026-12-20T00:00:00Z", "history": [{}, {}]},
                                 B: {"overall": "fail", "last_at": "2026-12-21T00:00:00Z", "history": [{}]}})
    _put(root / "tickets.json", [{"id": f"t{i}", "vsb_id": v, "state": s, "owner_id": "made-up-asker",
                                  "query": "made-up words of a person"}
                                 for i, (v, s) in enumerate([(A, "open"), (A, "open"), (A, "confirmed_resolved"),
                                                             (B, "escalated"), (None, "reopened")])])
    for v, states in ((A, ["open", "closed", "closed"]), (B, ["answered"] * 4)):
        _put(root / "customers" / f"{v}.json", {
            "api": "customers/1", "vsb_id": v, "customers": {"cu-1": {"name": "Made-up Customer"}},
            "requests": {f"rq-{i}": {"state": s, "what": "made-up words of a person", "customer_id": "cu-1"}
                         for i, s in enumerate(states)}})


def _signs(vid):
    from agentic_core.organism import vitals
    return {s["sign"]: s for s in vitals.vitals(vid)["signs"]}


def test_g147_fu3210_each_other_source_is_read_from_the_entitys_own_records_with_its_source(own):
    """ACCEPT (1). The duties, the economy, the screen, tickets and requests, each a sign of Alpha's own records that
    names them; Beta's records in the same stores reach none; an entity with none of them reads "not measured", and a
    store that cannot be read whole is never a zero."""
    _fill(own)
    s = _signs(A)
    assert set(NEW_SIGNS) <= set(s)
    assert s["role_duties_by_outcome"]["value"] == {"accepted": 2, "failed": 1}
    assert s["economy_cycles_posted"]["value"] == 3 and s["economy_cash_virtual_wst"]["value"] == 41.5
    assert "virtual" in s["economy_cash_virtual_wst"]["what"] and "never real money" in s["economy_cash_virtual_wst"]["what"]
    assert s["screen_latest"]["value"] == "caution"
    assert s["tickets_by_state"]["value"] == {"confirmed_resolved": 1, "open": 2}
    assert s["requests_by_state"]["value"] == {"closed": 2, "open": 1}
    for k in NEW_SIGNS:
        assert s[k]["assessable"] is True and s[k]["measured_from"], s[k]
        for src in s[k]["measured_from"]:
            assert src["source"] and isinstance(src["records"], int) and src["records"] > 0, (k, src)
            assert A in src["source"] and B not in src["source"], (k, src)
    none = _signs("vsb-g147-none")
    for k in NEW_SIGNS:
        assert none[k]["assessable"] is False and none[k]["value"] is None, none[k]
        assert none[k]["basis"].startswith("not measured: "), none[k]["basis"]
    #  recorded and none of the kind: a measured zero, never an absence
    _put(own / "org" / A / "assignments.json", {"assignments": [
        {"assignment_id": "as-000000000009", "state": "open", "responsible_seat": "cascade_cfo", "checks": []}]})
    assert _signs(A)["role_duties_by_outcome"]["value"] == {}
    #  the review of G147: one entry that is no record is said as not read, never as "never screened" or left out of a count
    _put(own / "history.json", {A: ["made up"]})
    _put(own / "customers" / f"{A}.json", {"api": "customers/1", "vsb_id": A, "customers": {},
                                           "requests": {"rq-0": {"state": "open"}, "rq-1": "made up"}})
    s = _signs(A)
    for k in ("screen_latest", "requests_by_state"):
        assert s[k]["assessable"] is False and "could not be read whole" in s[k]["basis"], s[k]
    for torn in ("history.json", "tickets.json", f"customers/{A}.json", f"economy/{A}_ledger.json"):
        (own / torn).write_text("{torn", encoding="utf-8")
    s = _signs(A)
    for k in NEW_SIGNS[1:]:
        assert s[k]["assessable"] is False and "could not be read whole" in s[k]["basis"], s[k]


def test_g147_fu3210_no_person_is_named_or_scored_and_a_sign_with_no_setpoint_says_so(own):
    """ACCEPT (3), (4). No asker, customer or seat, and none of their words, is in the answer; no sign counts by who.
    Every new sign says it has no setpoint, or that no range applies; a stated one is compared, on its own sign only."""
    from agentic_core.organism import vitals
    _fill(own)
    text = json.dumps(vitals.vitals(A))
    for word in ("made-up-asker", "Made-up Customer", "made-up words", "cascade_cfo"):
        assert word not in text, word
    s = _signs(A)
    for k in NEW_SIGNS:
        want = vitals.NOT_SET if k in vitals.RANGED else vitals.NO_RANGE[vitals.SIGNS[k]["unit"]]
        assert s[k]["setpoint"] == {"stated": False, "said": want} and s[k]["against_setpoint"] is None, s[k]
    assert "economy_cash_virtual_wst" in vitals.RANGED and "screen_latest" not in vitals.RANGED
    vitals.state_setpoint({"vsb_id": A}, "economy_cash_virtual_wst", 50, None, "made-up: keep fifty", None)
    s = _signs(A)
    assert s["economy_cash_virtual_wst"]["against_setpoint"] == "below"
    assert s["economy_cycles_posted"]["against_setpoint"] is None
    with pytest.raises(vitals.Refused, match="not a vital sign with a range"):
        vitals.state_setpoint({"vsb_id": A}, "screen_latest", 0, 1, "made-up", None)


def test_g147_fu3210_the_statements_address_answers_as_the_organisations_does_and_only_who_reaches_it(
        client, monkeypatch, tmp_path):
    """ACCEPT (2). GET /api/v1/vsb/{id}/vitals, the address P18.11's statement names: the owner reads what
    /api/v1/org/{id}/vitals answers; another entity's owner and a person with no seat get the 404 of an id that names
    nothing."""
    from test_g17_org import _done, _got, _world
    from agentic_core.organism import jobs, vitals
    W = _world(client, monkeypatch, tmp_path, "g147v")
    monkeypatch.setattr(jobs, "jobs_dir", lambda: tmp_path / "g147_jobs")
    monkeypatch.setattr(vitals, "_setpoints_path", lambda v: W["org"] / v / "vital_setpoints.json")
    H, ea = W["H"], W["ea"]
    try:
        v = _got(client.get(f"/api/v1/vsb/{ea}/vitals", headers=H["ann"]))
        assert v == _got(client.get(f"/api/v1/org/{ea}/vitals", headers=H["ann"]))
        assert {s["sign"] for s in v["signs"]} == set(vitals.SIGNS)
        for who in ("r", "q"):
            got = client.get(f"/api/v1/vsb/{ea}/vitals", headers=H[who])
            none = client.get("/api/v1/vsb/vsb-g147-names-nothing/vitals", headers=H[who])
            assert got.status_code == none.status_code == 404, (who, got.text[:200])
            assert got.text.replace(ea, "X") == none.text.replace("vsb-g147-names-nothing", "X"), who
    finally:
        _done(W)


# ══ P18.18, FU-3240: the repository's tests in the box, a blind per kit; the card; the requests ═════════════════════
def _ivva(monkeypatch, tmp_path):
    from agentic_core.ivva import agency, worker  # noqa: F401 - the Owner's worker registers the runners
    from agentic_core.organism import jobs
    monkeypatch.setattr(jobs, "jobs_dir", lambda: tmp_path / "ivva_jobs")
    monkeypatch.setattr(agency, "store_path", lambda: tmp_path / "ivva" / "runs.json")
    return jobs


def _box_or_skip(monkeypatch):
    from agentic_core.sandbox import namespace
    monkeypatch.setenv("WS_LOOP_WORKER", "on")
    a = namespace.availability()
    if not a["available"] or not shutil.which("node"):
        pytest.skip(f"the namespace box is not evaluable here: {a['why']}")


def _with_identity(vid):
    from agentic_core.auth import entity_service as es
    acct, why = es.make(vid, es.IVVA_KIND, "a made-up owner")
    assert acct is not None, why
    return acct


def _confirm(vid, kit):
    from agentic_core.api import vsb as _vsb
    ent = _vsb._load_vsb(vid)
    ent["app_archetype"] = {"value": kit, "by": "the entity's owner", "at": "2026-12-26T00:00:00Z", "by_person": True}
    _vsb._save_vsb(ent)


def _run_check(jobs, vid, check):
    from agentic_core.ivva import agency as AG, entity_ivva as E
    rid = E.start(vid, None, {"check": check})["run"]["id"]
    j = jobs.claim(jobs.IVVA_KINDS, switch_on=lambda s: True)
    assert j is not None, "the owner's start was not claimed with the switch on"
    asyncio.run(jobs.run(j))
    return AG.run_of(rid)


def test_g147_fu3240_an_entitys_ivva_runs_its_repositorys_tests_in_the_box_with_a_blind_for_each_kit(
        client, monkeypatch, tmp_path):
    """For each of the five archetype kits: the entity's own IVVA runs its repository's tests in the box, they pass,
    and the defect planted for that kit turns that kit's own workflow test red on both apps (so the check is E2, never
    E3 or above); its repository is byte for byte what it was. With the plant made to plant nothing the class is E1; a
    repository whose own app is broken is found; one whose manifest names another entity is refused; where the box is
    not evaluable the run says "not evaluated" and records nothing."""
    from agentic_core.assurance import entity as AE
    from agentic_core.ivva import entity_ivva as E
    from agentic_core.vbs import entity_repo, kits
    from test_g116_entity_repo import _build, _establish, _root
    jobs = _ivva(monkeypatch, tmp_path)
    _box_or_skip(monkeypatch)
    assert set(E.KIT_PLANTS) == set(kits.KITS_BUILT)
    ran = []
    real = entity_repo.run_tests_in_box
    monkeypatch.setattr(entity_repo, "run_tests_in_box",
                        lambda repo, work, timeout=120: ran.append((pathlib.Path(repo), real(repo, work, timeout))) or
                        ran[-1][1])
    vid = None
    for kit in kits.KITS_BUILT:
        vid = _establish(client, kit)
        _confirm(vid, kit)
        _with_identity(vid)
        with pytest.raises(E.Refused) as none:
            E.start(vid, None, {"check": E.REPO_CHECK})
        assert none.value.status == 409 and none.value.detail == E.NO_REPOSITORY
        _build(client, vid)
        before = {p: p.read_bytes() for p in _root(vid).rglob("*") if p.is_file()}
        ran.clear()
        r = _run_check(jobs, vid, E.REPO_CHECK)
        assert r["state"] == "ran" and r["found"] == 0, (kit, r)
        assert r["plant"] == "red" and r["class"] == "E2", (kit, r)
        assert len(ran) == 2 and all(o["in_box"] and o["network"] == "none" for _p, o in ran), kit
        assert ran[0][1]["passed"] and not ran[1][1]["passed"]
        for sf in E.APP_SURFACES:
            assert re.search(rf"(?m)^not ok \d+ - {re.escape(E.workflow_test(sf, kit))}$", ran[1][1]["stdout"]), (kit, sf)
        assert not any(p.exists() for p, _o in ran), "a copy of the repository was left behind"
        assert {p: p.read_bytes() for p in _root(vid).rglob("*") if p.is_file()} == before, "the repository was written"
        ev = [e for e in AE.evidence(vid) if E.REPO_CHECK in str(e.get("what"))]
        assert [e["class"] for e in ev] == ["E2"] and ev[0]["of"] == vid, ev
    kit = kits.KITS_BUILT[-1]
    #  a plant that plants nothing leaves the workflow test green: E1, never E2 (the changed-file record is no blind)
    with monkeypatch.context() as m:
        m.setitem(E.KIT_PLANTS, kit, ("", "", "nothing"))
        r = _run_check(jobs, vid, E.REPO_CHECK)
        assert (r["class"], r["plant"]) == ("E1", "green"), r
        m.setitem(E.KIT_PLANTS, kit, ("'use strict';", "'use strict'; /* made-up */", "a comment: the digests change, the app does not"))
        r = _run_check(jobs, vid, E.REPO_CHECK)
        assert (r["class"], r["plant"]) == ("E1", "green"), "a changed file alone was taken for a blind"
    #  its own app broken: found, by the app's own test
    js = _root(vid) / "webapp" / "kit.js"
    good = js.read_bytes()
    old, new, _w = E.KIT_PLANTS[kit]
    js.write_bytes(good.replace(old.encode(), new.encode()))
    r = _run_check(jobs, vid, E.REPO_CHECK)
    js.write_bytes(good)
    assert r["found"] >= 1 and any(E.workflow_test("webapp", kit) in f for f in r["findings"]), r
    #  another entity's repository in its place: refused, nothing recorded
    n = len(AE.evidence(vid))
    man = _root(vid) / "manifest.json"
    kept = man.read_bytes()
    man.write_text(json.dumps({**json.loads(kept), "vsb_id": "vsb-0000000000"}), encoding="utf-8")
    r = _run_check(jobs, vid, E.REPO_CHECK)
    man.write_bytes(kept)
    assert r["state"] == "refused" and r["said"] == E.SCOPE_REFUSED, r
    #  no box here: not evaluated, never run outside it, nothing recorded
    monkeypatch.delenv("WS_LOOP_WORKER", raising=False)
    r = _run_check(jobs, vid, E.REPO_CHECK)
    assert r["state"] == E.NOT_EVALUATED and "not evaluable here" in r["said"] and r.get("class") is None, r
    assert len(AE.evidence(vid)) == n


def test_g147_fu3240_the_card_counts_its_readiness_and_never_says_ready(client, monkeypatch, tmp_path):
    from agentic_core.ivva import entity_ivva as E
    from test_g116_entity_repo import _establish
    jobs = _ivva(monkeypatch, tmp_path)
    vid = _establish(client, "appointments")
    _confirm(vid, "appointments")
    _with_identity(vid)
    card = client.get(f"/api/v1/org/{vid}/ivva").json()
    rd = card["readiness"]
    assert {r["check"] for r in rd["checks"]} == set(E.ENTITY_CHECKS) and rd["ran"] == 0, rd
    assert "entity_holds" in rd["not_run"] and E.REPO_CHECK in rd["not_run"]
    assert _run_check(jobs, vid, "entity_holds")["state"] == "ran"
    rd = client.get(f"/api/v1/org/{vid}/ivva").json()["readiness"]
    row = next(r for r in rd["checks"] if r["check"] == "entity_holds")
    assert row == {"check": "entity_holds", "state": "ran", "class": "E2", "found": 0} and rd["ran"] == 1
    assert "entity_holds" not in rd["not_run"] and "never a statement that it is ready" in rd["said"]
    assert not any(k in rd for k in ("ready", "score", "status"))


def test_g147_fu3240_a_prepared_request_carries_g124s_question_fields_and_passes_its_checks(client, monkeypatch,
                                                                                            tmp_path):
    from agentic_core.ivva import agency as AG, entity_ivva as E, outside_review as OR
    _ivva(monkeypatch, tmp_path)
    #  the fields are G124's own: the platform's prepared questions about a row carry exactly these
    doc = json.loads((ROOT / OR.RENDER).read_text(encoding="utf-8"))
    rows = [q for q in doc["questions"] if q["kind"] == "regulatory row"]
    assert rows and all(set(q) == set(OR.QUESTION_FIELDS) for q in rows)
    ent = {"vsb_id": A, "domain": "enterprise", "app_archetype": {"value": "appointments", "by_person": True,
                                                                 "by": "the entity's owner", "at": "2026-12-26T00:00:00Z"}}
    listed = E.may_apply(ent)
    made = E.prepare_requests(A, listed, "ivva-run-000000000147", "E2")
    reqs = [r for r in AG.runs() if r["id"] in made]
    qs = [q for r in reqs for q in r["questions"]]
    assert qs and {q["unblocks"]["rows"][0] for q in qs} == {m["row"] for m in listed["may_apply"] if m["professional_kind"]}
    for q in qs:
        assert set(q) == set(OR.QUESTION_FIELDS), q
        assert q["role"] in OR.ROLES and q["state"] == "prepared" and q["flags"] == [] and q["asks"].endswith("?")
        assert all(e["class"] in E.OWN_CLASSES for e in q["established"])
    assert OR.problems({"questions": qs}) == []
    #  the entity's record holding an e-mail or a claim: the question is prepared without quoting it
    bad = "sells to " + "someone" + "@" + "example" + ".org, approved"
    m = {**next(m for m in listed["may_apply"] if m["professional_kind"]), "because": bad}
    q = E.question(m, "ivva-run-000000000147", "E1", listed)
    assert "@" not in json.dumps(q) and "approved" not in json.dumps(q) and OR.problems({"questions": [q]}) == []
    #  one G124's checks still refuse is not prepared
    with pytest.raises(E.Refused):
        E.question({**m, "professional_kind": "an AI"}, "ivva-run-000000000147", "E1", listed)


# ══ P18.17, FU-3261 clause 5: its rounds changed no lock ═══════════════════════════════════════════════════════════
LOCK = re.compile(r"(?:^|/)(?:package-lock\.json|npm-shrinkwrap\.json|yarn\.lock|pnpm-lock\.yaml|poetry\.lock|uv\.lock|"
                  r"Pipfile\.lock|requirements[^/]*\.txt|[^/]*\.requirements\.txt)$|^locks/")
P18_17_ROUNDS = ("G126", "G127")


def _git(repo, *args):
    r = subprocess.run(["git", "-C", str(repo), "-c", "core.quotePath=false", *args], capture_output=True, text=True,
                       encoding="utf-8", timeout=120)
    assert r.returncode == 0, r.stderr[:300]
    return r.stdout


def _lock_changes(repo, rounds):
    """{round: [commits read]} and every lock file a commit of these rounds changed, read from git's own record."""
    read, changed = {k: [] for k in rounds}, []
    for ln in _git(repo, "log", "--format=%H %s", "HEAD").splitlines():
        sha, _, subject = ln.partition(" ")
        who = next((k for k in rounds if re.match(rf"{k}\b", subject)), None)
        if who is None:
            continue
        read[who].append(sha)
        files = _git(repo, "show", "--first-parent", "-m", "--format=", "--name-only", sha).splitlines()
        changed += [(who, sha[:8], f) for f in files if LOCK.search(f)]
    return read, changed


def test_g147_fu3261_the_rounds_of_p18_17_changed_no_lock(tmp_path):
    """P18.17 ACCEPT (5), read from git: every commit of G126 and G127 (their reviews and landings included) and the
    files it changed; none is a lock. A made-up repository whose G126 changed one is found, so the reading reads."""
    repo = tmp_path / "made"
    repo.mkdir()
    _git(repo, "init", "-q")
    me = ("-c", "user.name=made up", "-c", "user.email=made-up", "-c", "commit.gpgsign=false")
    for subject, name in (("G126 (made up): a check", "scripts/x.py"), ("G1260: not this round", "poetry.lock"),
                          ("G127 review: a pin moved", "locks/worker/a.txt"), ("G126 landing", "requirements.txt"),
                          ("G127: the pages", "ui/package-lock.json")):
        (repo / name).parent.mkdir(parents=True, exist_ok=True)
        (repo / name).write_text(subject, encoding="utf-8")
        _git(repo, "add", "-A")
        _git(repo, *me, "commit", "-q", "-m", subject)
    read, changed = _lock_changes(repo, P18_17_ROUNDS)
    assert [len(read[k]) for k in P18_17_ROUNDS] == [2, 2]
    assert sorted((w, f) for w, _s, f in changed) == [("G126", "requirements.txt"), ("G127", "locks/worker/a.txt"),
                                                      ("G127", "ui/package-lock.json")]
    #  the locks this tree holds are what the pattern reads
    tracked = _git(ROOT, "ls-files").splitlines()
    for f in ("package-lock.json", "poetry.lock", "requirements.txt", "locks/worker/duckdb.txt"):
        assert f in tracked and LOCK.search(f), f
    read, changed = _lock_changes(ROOT, P18_17_ROUNDS)
    if not all(read.values()) and _git(ROOT, "rev-parse", "--is-shallow-repository").strip() == "true":
        pytest.skip("this clone is shallow: the rounds' commits are not in it, so nothing is examined")
    assert all(read.values()), f"a round's commits were not found, so nothing was examined: {read}"
    assert changed == [], changed


# ══ FU-3131: the register's first read, each part of the plan derived once in it ════════════════════════════════════
def _read_bytes():
    from agentic_core.api import living_plan as lp
    return json.dumps(lp._followups_read(), default=str).encode("utf-8")


def test_g147_fu3131_the_shortened_read_answers_the_same_bytes_and_derives_each_part_once(monkeypatch):
    """The register's read and the plan's counts are byte for byte (their order too) what they are with nothing derived
    once; the plan's rows are scored in one pass and git asked for the tracked files at most twice, not once a part;
    nothing a caller was given was changed under another; nothing derived is left when the read ends."""
    from contextlib import nullcontext
    from agentic_core import plan_followups as fu, plan_priority as pp
    from agentic_core.api import living_plan as lp
    passes, asked, kept = [], [], []
    real_c, real_t, real_one = pp.completion, pp._tracked_files, fu.one_read
    monkeypatch.setattr(pp, "completion", lambda *a, **k: passes.append(1) or real_c(*a, **k))
    monkeypatch.setattr(pp, "_tracked_files", lambda root: asked.append(1) or real_t(root))

    import contextlib

    @contextlib.contextmanager
    def watched():
        with real_one():
            yield
            memo = fu._READ.get()
            kept.append(len(memo))
            token = fu._READ.set(None)                         # every kept answer derived again, whole
            try:
                for key, (args, out) in memo.items():
                    again = getattr(fu, key[0])(*args)
                    assert json.dumps(again, default=str) == json.dumps(out, default=str) or (
                        isinstance(out, set) and again == out), f"{key[0]}'s answer was changed while the read ran"
            finally:
                fu._READ.reset(token)
    fast, fast_sum = _read_bytes(), json.dumps(lp._followup_summary_read())
    n_pass, n_asked = len(passes), len(asked)
    assert fu._READ.get() is None, "what was derived outlived its read"
    monkeypatch.setattr(fu, "one_read", nullcontext)
    passes.clear()
    slow, slow_sum = _read_bytes(), json.dumps(lp._followup_summary_read())
    assert fast == slow and fast_sum == slow_sum, "the shortened read does not answer the same bytes"
    assert len(json.loads(fast)["closed"]) > 1000 and json.loads(fast)["available"] is True
    assert n_pass == 2 and len(passes) > 10, (n_pass, len(passes))        # one a read, two reads
    assert n_asked <= 4, n_asked
    monkeypatch.setattr(fu, "one_read", watched)
    assert _read_bytes() == slow and kept and kept[0] > 10


def test_g147_fu3131_no_later_read_is_answered_from_an_earlier_one(monkeypatch, tmp_path):
    """A row changed between two reads (its size kept, by hand, no server told) is in the next read; a register read
    again INSIDE one read is derived afresh; an answer handed out and changed by its caller is not handed out again."""
    from agentic_core import plan_followups as fu
    from agentic_core.api import living_plan as lp
    reg = tmp_path / "FOLLOWUPS.json"
    raw = fu.REGISTER.read_bytes()
    reg.write_bytes(raw)
    monkeypatch.setattr(fu, "REGISTER", reg)
    old = b"P18.17: Supply chain and capacity"
    assert raw.count(old) >= 1
    first = _read_bytes()
    reg.write_bytes(raw.replace(old, old.replace(b"Supply", b"Suppla")))
    second = _read_bytes()
    assert old in first and old not in second and old.replace(b"Supply", b"Suppla") in second
    prompt = fu.read_doc(fu.PROMPT)
    with fu.one_read():
        a, b = fu.parse_register(raw), fu.parse_register(raw.replace(old, old.replace(b"Supply", b"Suppla")))
        assert json.dumps(fu.schedule(a, prompt)) != json.dumps(fu.schedule(b, prompt))
        got = fu.plan_items(prompt)
        n = len(got)
        got.clear()
        assert len(fu.plan_items(prompt)) == n
        s = fu.schedule(a, prompt)
        s.pop("counts")
        assert "counts" in fu.schedule(a, prompt)
    assert fu._READ.get() is None
    with pytest.raises(RuntimeError):
        with fu.one_read():
            raise RuntimeError("made up")
    assert fu._READ.get() is None, "a read that failed left what it derived behind"
    assert callable(lp._followups_read)


def test_g147_fu3131_measured_before_and_after_under_the_caps_and_no_bound_is_stated():
    """The two kept records are the capped run's on this machine (never the release machine's), the same caps read back
    from the kernel; the register's first read is under a third of what it was. No bound of G147's is stated, and the
    verdict judges neither row met: a person still has to state one."""
    from agentic_core.ivva import capacity as K
    before, after = (json.loads((ROOT / "docs" / f"capacity_2026-12-26_g147{x}.json").read_text(encoding="utf-8"))
                     for x in ("_before", ""))

    def slowest(rec):
        got = [f for key in ("first_read_together", "first_read_alone") for f in rec[key] if f["route"] == K.REGISTER]
        assert len(got) == 2 and all(s == 200 for f in got for s in f["statuses"]), got
        return max(max(f["seconds"]) for f in got)
    for rec in (before, after):
        assert K.label_problems(rec) == [] and rec["machine"] == K.THIS_MACHINE
        assert (rec["caps"]["memory_limit_mib"], rec["caps"]["cpu_share"], rec["caps"]["oom_kills"]) == (1024.0, 0.25, 0)
        assert rec["verdict"] == K.verdict(rec) and rec["verdict"]["fu2994_accept"]["met"] is not True
    assert slowest(after) < slowest(before) / 3, (slowest(before), slowest(after))


def test_g147_review_the_owners_bound_is_read_from_the_recorded_word_and_judges_the_first_read(monkeypatch, tmp_path):
    """FU-3434, the Owner's word of 26 December 2026. The bound is read from the register's owner_words and from nowhere
    else; with no word about it nothing is judged met; a first read past it, by any caller, together or alone, is red
    and a finding; an unanswered or unmeasured one never meets it."""
    from agentic_core.ivva import capacity as K
    from test_g127_capacity_units import _rec, _stub_drill
    word = {"item": "P18.17", "date": "2026-12-26", "said": "set the bound at 7 seconds", "recorded_by": "W1"}
    reg = tmp_path / "docs" / "FOLLOWUPS.json"

    def said(*words):
        _put(reg, {"items": [], "owner_words": list(words)})
        return K.owner_bound(reg)
    assert said(word)["seconds"] == 7.0 and said(word)["said"] == word["said"]
    for bad in ({**word, "item": "P18.16"}, {**word, "date": ""}, {**word, "said": "the limit is fine"},
                {**word, "said": "set the bound at 0 seconds"}, "set the bound at 7 seconds"):
        assert said(bad) is None, bad
    assert said({**word, "date": "2026-12-27", "said": "set the bound at 5 seconds"}, word)["seconds"] == 5.0
    assert K.owner_bound(tmp_path / "none.json") is None
    #  the run judges by the word in the register it was made with
    said(word)
    monkeypatch.setattr(K, "ROOT", tmp_path)
    for four, one, met in (((6.9, 7.0), 6.5, True), ((7.0, 7.01), 6.9, False), ((6.8, 6.9), 7.01, False)):
        with monkeypatch.context() as m:
            _stub_drill(m, tmp_path, record=_rec(four=four, one=one))
            rec = K.measure()
        assert rec["owner_bound"]["seconds"] == 7.0 and rec["verdict"]["fu2994_accept"]["met"] is met, (four, one)
        assert bool(K.findings_of(rec["verdict"])) is not met and rec["machine_load"]["cpus"]
    for hurt in ({"first_read_alone": []}, {"first_read_together": []}):
        assert K.verdict({**rec, **hurt})["fu2994_accept"]["met"] is False, hurt
    assert K.verdict({**_rec(four=(1.0, 1.0), one=1.0, first_status=503), "owner_bound": word | {"seconds": 7.0}})[
        "owner_first_read"]["held"] is False
    said()
    with monkeypatch.context() as m:
        _stub_drill(m, tmp_path, record=_rec(four=(1.0, 1.0), one=1.0))
        rec = K.measure()
    assert "owner_bound" not in rec and rec["verdict"]["fu2994_accept"]["met"] is None


def test_g147_review_the_registers_first_read_is_within_the_owners_recorded_bound():
    """The kept runs of the review, read against the word in the register now: red past it, and red when no word is
    recorded. This machine's figures under the caps, never the release machine's."""
    from agentic_core.ivva import capacity as K
    bound = K.owner_bound()
    assert bound is not None, "no recorded word of the Owner states the register's first-read bound"
    assert bound["said"] == "set the bound at 10 seconds" and bound["date"] == "2026-12-26"
    for i in (1, 2, 3):
        rec = json.loads((ROOT / "docs" / f"capacity_2026-12-26_g147r_{i}.json").read_text(encoding="utf-8"))
        assert K.label_problems(rec) == [] and K.caps_held(rec["caps"]) and rec["caps"]["oom_kills"] == 0
        assert rec["owner_bound"] == bound, "a kept run was judged by another word than the one recorded"
        v = K.verdict(rec)
        assert v == rec["verdict"] and v["owner_first_read"]["held"] is True and v["fu2994_accept"]["met"] is True, v
    kept = json.loads((ROOT / "docs" / "capacity_2026-12-26_g147r_changed_file.json").read_text(encoding="utf-8"))
    assert len(kept["runs"]) == 3 and K.label_problems(kept) == []
    for r in kept["runs"]:
        assert K.caps_held(r["caps"])
        for k in ("after_a_start", "after_a_changed_file"):
            assert r[k]["statuses"] == [200] * 4 and max(r[k]["seconds"]) <= bound["seconds"], (k, r[k])


# ══ P12.6: the set in the tree is the one whose requests the Owner was given to sign ═══════════════════════════════
def test_g147_p12_6_the_sets_requests_are_unchanged_since_their_digest_was_shown_to_the_owner():
    """FU-2924: the digest `python -m agentic_core.lab sign-digest` shows for the set in the tree is the one the Owner
    was given for version 4 on 25 December 2026. A change to any environment's initial state or request, or to the
    set's version, changes it, and then no real run is sent until the Owner signs again: change it here only with
    that said to the Owner. (Whether a signature is kept is read where the lab runs, never here.)"""
    from agentic_core import owner_signing
    from agentic_core.lab import fixtures, signing
    envs, v = fixtures.environments(), fixtures.set_version()["version"]
    assert v == 4 and len(envs) == 12
    assert owner_signing.signing_digest(signing.subject(envs, v)) == \
        "a36d0004527f92a287da1d6cae91188c76dd6eab0e6494cbdb6f6948bc3bc96c"
