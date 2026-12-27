"""G110a (P18.4 part 1, "Every active role runs: seat -> assignment -> commission -> job, with a permission and budget -
the Instrument Cell residual"). Rows FU-3149 (the seat's bounds: its state, its permission read from the catalogue's
authority and the Instrument Cell's contracts, its budget), FU-3150 (the owner opens an AI seat's assignment: one job of
the existing kind entity.commission, admitted at the act, at its claim and before it runs), FU-3151 (the run, as the
entity's service identity, on the native floor; the draft on the assignment with its provenance and the Instrument
Cell's check; honest status), FU-3152 (an active role with nothing executable is refused, here and at activation) and
FU-3153 (only the named person accepts: never the seat that did the work, its identity, a machine or an AI).

Made-up records only, in this test's own data root; sign-in is set by monkeypatch in this process only. Nothing
connects outward, decides, releases a hold, spends money or deletes an entity. No switch is flipped: the jobs' switch
is passed to claim() as a value, in this process only."""
from __future__ import annotations

import asyncio
import json
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "integration_tests"))

from test_mvp_spine import client  # noqa: E402,F401
from test_g17_org import _done, _got, _world  # noqa: E402
from test_g111_service_identity import _acct, _make  # noqa: E402

ON = {"switch_on": lambda s: True}
OFF = {"switch_on": lambda s: False}
SEAT = "cascade_cfo"                                  # an AI seat of the made-up entity (a platform resource)
USES = ["resource:capital_fund"]                       # a capability it plays: S0, trust platform


def _w(client, monkeypatch, tmp_path, tag):
    from agentic_core.organism import jobs
    W = _world(client, monkeypatch, tmp_path, tag)
    monkeypatch.setattr(jobs, "jobs_dir", lambda: tmp_path / f"{tag}_jobs")
    _got(_make(client, W["H"]["ann"], W["ea"]))
    return W, jobs


def _assign(client, W, seat=SEAT, review="dir_finance", n=""):
    return _got(client.post(f"/api/v1/org/{W['ea']}/assignments", headers=W["H"]["ann"], json={
        "objective": f"a made-up note on this month's figures {n}", "responsible_seat": seat,
        "expected_output": "a short made-up note", "acceptance_criterion": "names the month and its three figures",
        "review_seat": review, "owner_word": "Draft it (made up)"}))


def _open(client, W, aid, who="ann", act="draft", uses=None, budget=8000):
    return client.post(f"/api/v1/org/{W['ea']}/assignments/{aid}/run", headers=W["H"][who],
                       json={"act": act, "uses": USES if uses is None else uses, "budget_tokens": budget})


def _design(ea):
    from agentic_core.api import vsb as _vsb
    from agentic_core.org import design
    v = _vsb._load_vsb(ea)
    v["organisation_design"] = design.design(v)
    _vsb._save_vsb(v)
    return _vsb._load_vsb(ea)


def _history(ea):
    from agentic_core.org import design
    return json.dumps(design._store().get(ea) or {}, sort_keys=True)


# ══ FU-3150, FU-3151, FU-3153: the one path, a draft with its provenance, accepted only by the named person ════════
def test_g110a_fu3150_fu3151_fu3153_an_active_seat_runs_through_the_one_path_and_only_the_person_accepts(
        client, monkeypatch, tmp_path):
    from agentic_core.org import comms
    from agentic_core.api import commissions as cm
    from agentic_core.auth import entity_service as es
    from agentic_core.org import assignments as A, role_run
    W, jobs = _w(client, monkeypatch, tmp_path, "g110a1")
    H, ea = W["H"], W["ea"]
    try:
        a = _assign(client, W)
        aid = a["assignment_id"]
        assert a["responsible"]["holder"] == "ai" and a["run"] is None
        #  only the entity's owner opens the work: the reviewer 403, anyone else as for an id that names nothing
        assert _open(client, W, aid, who="bo").status_code == 403
        for who in ("q", "r"):
            assert _open(client, W, aid, who=who).status_code == 404
        #  outside the seat's permission, or over its budget: refused, nothing queued
        for kw, word in (({"act": "pay"}, "outside the seat's permission"),
                         ({"uses": ["resource:sandbox"]}, "not a capability this seat plays"),
                         ({"uses": ["route:GET /api/v1/fund/status", "resource:nope"]}, "not a capability"),
                         ({"budget": 20001}, "over budget")):
            r = _open(client, W, aid, **kw)
            assert r.status_code == 409 and word in r.text, (kw, r.text[:300])
        assert not jobs.fold(jobs.read_rows()), "a refused act queued a job"
        before = _history(ea)
        got = _got(_open(client, W, aid))
        assert got["status"] == role_run.QUEUED and got["bounds"]["budget"]["tokens_per_run"] == 20000
        run = got["assignment"]["run"]
        assert run["job_state"] == "queued" and run["said"] == role_run.QUEUED and run["seat_id"] == SEAT
        q = jobs.fold(jobs.read_rows())
        assert len(q) == 1
        job = next(iter(q.values()))
        assert job["kind"] == "entity.commission" and job["limits"]["tokens"] == 8000     # no new kind; the budget
        assert job["payload"]["seat_id"] == SEAT and job["payload"]["as"] == _acct(ea)["user_id"]
        c = cm.read_all()["commissions"][a["commission_id"]]
        assert c["state"] == "in_progress" and c["seat_run"]["uses"][0]["side_effect_class"] == "S0"
        assert _open(client, W, aid).status_code == 409                                    # one run per assignment
        #  the switch off: nothing runs
        assert jobs.claim(["entity.commission"], **OFF) is None
        assert A.read_all(ea)[0]["state"] == "open"
        #  on (in this process only, as a value): it runs as the entity's identity, on the native floor - with the
        #  outside switch on in this process too, nothing outside is used
        monkeypatch.setenv("AI_ALLOW_" + "EXTERNAL", "true")
        seen = {}
        real = cm.run_entity_job

        def spy(j):
            seen["acting"] = es.acting()
            return real(j)
        monkeypatch.setattr(cm, "run_entity_job", spy)
        leased = jobs.claim(["entity.commission"], **ON)
        assert leased and leased["id"] == job["id"]
        done = asyncio.run(jobs.run(leased))
        assert done["ok"] and done["job"]["state"] == "done", done
        assert seen["acting"]["account_id"] == _acct(ea)["user_id"] and seen["acting"]["scope"] == ea
        assert _history(ea) == before, "the job path changed a role of the design"          # it never activates
        shown = _got(client.get(f"/api/v1/org/{ea}/assignments/{aid}", headers=H["ann"]))
        assert shown["state"] == "delivered" and shown["state"] != "accepted"
        assert shown["output"]["draft"] is True and shown["output"]["by_label"] == "the organisation's AI"
        prov = shown["provenance"]
        assert prov["job_id"] == job["id"] and prov["commission_id"] == a["commission_id"] and prov["seat_id"] == SEAT
        assert prov["as"] == _acct(ea)["user_id"] and prov["served_by"] == "native" and prov["is_external"] is False
        assert shown["run"]["said"] == role_run.EXECUTED and "recorded only" in shown["run"]["recorded_only"]
        ic = shown["ic_check"]
        assert [r["state"] for r in ic["criteria"]] == ["not_assessed", "met"] and ic["all_met"] is False
        assert cm.read_all()["commissions"][a["commission_id"]]["state"] == "delivered"
        #  ACCEPTANCE IS A PERSON'S: the identity that ran it, a check made while a job runs as it, the owner (not the
        #  named reviewer) - each refused; the named person accepts
        here = comms.Here(ea)
        with pytest.raises(A.Refused) as e:
            A.check(ea, aid, _acct(ea)["user_id"], here, _acct(ea), True, "made-up")
        assert e.value.status == 403
        with es.running_as(_acct(ea)), pytest.raises(A.Refused) as e:
            A.check(ea, aid, W["N"]["bo_id"], here, {"user_id": W["N"]["bo_id"]}, True, "made-up")
        assert e.value.status == 403
        ck = f"/api/v1/org/{ea}/assignments/{aid}/check"
        assert client.post(ck, headers=H["ann"], json={"met": True, "note": "made-up"}).status_code == 403
        assert A.read_all(ea)[0]["state"] == "delivered"
        ok = _got(client.post(ck, headers=H["bo"], json={"met": True, "note": "names the month (made up)"}))
        assert ok["state"] == "accepted" and ok["checks"][-1]["met"] is True
    finally:
        _done(W)


# ══ FU-3149, FU-3152: a latent role, a pooled one beyond its bounds, or one with nothing executable runs nothing ════
def test_g110a_fu3149_fu3152_a_latent_or_pooled_beyond_bounds_role_runs_nothing(client, monkeypatch, tmp_path):
    from agentic_core.org import assignments as A, design, role_run
    W, jobs = _w(client, monkeypatch, tmp_path, "g110a2")
    H, ea = W["H"], W["ea"]
    try:
        v = _design(ea)
        a = _assign(client, W)
        st = role_run.role_state(v, SEAT)
        assert st["state"] in ("active", "pooled"), st
        _got(_open(client, W, a["assignment_id"]))
        #  the owner makes the role latent after the work was opened: at its claim it is refused, nothing runs
        design.act(v, SEAT, "latent", "made-up: not yet", None)
        assert role_run.role_state(v, SEAT)["state"] == "latent"
        assert jobs.claim(["entity.commission"], **ON) is None
        j = next(iter(jobs.fold(jobs.read_rows()).values()))
        assert j["state"] == "failed" and "latent" in j["reason"], j
        row = A.read_all(ea)[0]
        assert row["state"] == "open" and row["output"] is None
        shown = _got(client.get(f"/api/v1/org/{ea}/assignments/{a['assignment_id']}", headers=H["ann"]))
        assert shown["run"]["said"].startswith("never executed: refused") and "latent" in shown["run"]["said"]
        #  a latent role's next work is refused at the owner's act too
        assert "latent" in role_run.refusal(v, SEAT, "draft", USES, 100)
        #  pooled beyond its bounds: no pool holds it, or its pool is serving another run
        with monkeypatch.context() as m:
            m.setattr(role_run, "role_state", lambda vs, s: {"state": "pooled", "held_by": None, "pool": []})
            assert "pooled beyond its bounds" in role_run.refusal(v, SEAT, "draft", USES, 100)
            m.setattr(role_run, "role_state", lambda vs, s: {"state": "pooled", "held_by": "pool_1",
                                                             "pool": [SEAT, "cascade_clo"]})
            m.setattr(role_run, "_seat_jobs", lambda vid, s: [{"id": "job-other", "state": "queued",
                                                               "payload": {}}] if s == "cascade_clo" else [])
            assert "serving another run" in role_run.refusal(v, SEAT, "draft", USES, 100)
        #  an active role with nothing executable: refused here (and at the owner's activation, below)
        with monkeypatch.context() as m:
            m.setattr(role_run, "role_state", lambda vs, s: {"state": "active"})
            #  CHANGED ON PURPOSE (G135, FU-3254): the forecasting officer now plays what its duty reads; an IVVA seat
            #  (playing nothing a seat runs) is the example of a role with nothing executable
            assert "nothing executable" in role_run.refusal(v, "ivva_chief_verification_officer", "draft", ["x"], 100)
            assert role_run.refusal(v, SEAT, "draft", USES, 100) is None
    finally:
        _done(W)


def test_g110a_fu3152_activation_refuses_a_role_with_nothing_executable(monkeypatch):
    from agentic_core.api import swarm
    from agentic_core.org import design, role_run
    seat = next(s for s in swarm.catalogue() if s["seat_id"] == "ivva_chief_verification_officer")
    assert role_run.executable(seat) == []
    vid = "vsb-g110a-made-up"
    v = {"vsb_id": vid, "organisation_design": design.design({"vsb_id": vid, "challenge": "a made-up bakery"})}
    monkeypatch.setattr(design, "_store", lambda: {})
    with pytest.raises(design.Refused) as e:
        design.act(v, "ivva_chief_verification_officer", "active", "made-up", None, cca_id="CCA-X")
    assert e.value.status == 409 and "nothing executable" in str(e.value)
    #  every capability a seat plays is read through the Instrument Cell's contract, never typed
    caps = {x: role_run.capability(x) for x in ("resource:capital_fund", "route:POST /api/v1/swarm/cascade")}
    assert caps["resource:capital_fund"]["permitted"] and caps["resource:capital_fund"]["side_effect_class"] == "S0"
    assert caps["route:POST /api/v1/swarm/cascade"]["executable"]
    assert not caps["route:POST /api/v1/swarm/cascade"]["permitted"]


# ══ FU-3149, FU-3150: over budget, the wrong identity and another entity's job ═════════════════════════════════════
def test_g110a_fu3149_fu3150_over_budget_and_the_wrong_identity_never_run(client, monkeypatch, tmp_path):
    from agentic_core.org import assignments as A, role_run
    W, jobs = _w(client, monkeypatch, tmp_path, "g110a3")
    H, ea, eb = W["H"], W["ea"], W["eb"]
    try:
        monkeypatch.setitem(role_run.SEAT_BUDGET, "tokens_per_day", 10000)
        a1, a2, a3, a4 = (_assign(client, W, n=str(i)) for i in range(4))
        _got(_open(client, W, a1["assignment_id"], budget=8000))
        done = asyncio.run(jobs.run(jobs.claim(["entity.commission"], **ON)))
        assert done["ok"] and done["job"]["state"] == "done", done
        #  the day's budget: 8000 of 10000 reserved, so 8000 more is refused at the act, nothing queued
        r = _open(client, W, a2["assignment_id"], budget=8000)
        assert r.status_code == 409 and "over budget" in r.text and "left today" in r.text, r.text[:300]
        assert len(jobs.fold(jobs.read_rows())) == 1
        #  the budget read again at the claim: lowered after the act, the run is refused and never runs
        got = _got(_open(client, W, a3["assignment_id"], budget=1500))
        monkeypatch.setitem(role_run.SEAT_BUDGET, "tokens_per_run", 1000)
        assert jobs.claim(["entity.commission"], **ON) is None
        j = jobs.fold(jobs.read_rows())[got["assignment"]["run"]["job_id"]]
        assert j["state"] == "failed" and "over budget" in j["reason"], j
        assert [x for x in A.read_all(ea) if x["assignment_id"] == a3["assignment_id"]][0]["output"] is None
        monkeypatch.setitem(role_run.SEAT_BUDGET, "tokens_per_run", 20000)
        monkeypatch.setitem(role_run.SEAT_BUDGET, "tokens_per_day", 60000)
        #  THE WRONG IDENTITY: the opened job, its identity swapped for another entity's, is refused at run()
        _got(_make(client, H["ann"], eb))
        got = _got(_open(client, W, a4["assignment_id"], budget=500))
        leased = jobs.claim(["entity.commission"], **ON)
        assert leased and leased["id"] == got["assignment"]["run"]["job_id"]
        bad = dict(leased, payload={**leased["payload"], "as": _acct(eb)["user_id"]})
        out = asyncio.run(jobs.run(bad))
        assert out["ok"] and out["job"]["state"] == "failed" and "another entity's" in out["job"]["reason"], out
        assert [x for x in A.read_all(ea) if x["assignment_id"] == a4["assignment_id"]][0]["output"] is None
        #  another entity's owner reads nothing and opens nothing: as for an id that names nothing
        assert client.get(f"/api/v1/org/{ea}/assignments/{a4['assignment_id']}", headers=H["r"]).status_code == 404
        assert _open(client, W, a4["assignment_id"], who="r").status_code == 404
    finally:
        _done(W)


def test_g110a_fu3153_the_seat_that_works_never_reviews_and_nothing_goes_outward(client, monkeypatch, tmp_path):
    W, jobs = _w(client, monkeypatch, tmp_path, "g110a4")
    try:
        r = client.post(f"/api/v1/org/{W['ea']}/assignments", headers=W["H"]["ann"], json={
            "objective": "made-up", "responsible_seat": "dir_finance", "expected_output": "made-up",
            "acceptance_criterion": "made-up", "review_seat": "dir_finance", "owner_word": "made up"})
        assert r.status_code == 422 and "not the seat responsible" in r.text
        src = (ROOT / "agentic_core/org/role_run.py").read_text(encoding="utf-8")
        for word in ("smtplib", "requests.", "httpx", "urlopen", "socket.", "design.act(", ".act(vsb"):
            assert word not in src, word                    # nothing outward; the job path never activates a role
    finally:
        _done(W)



# ══ G110a review 1: read again at the claim - the seat's fill now, and the opener still the owner with access ══════
def test_g110ar1_a_seat_refilled_with_a_person_after_the_open_runs_nothing(client, monkeypatch, tmp_path):
    from agentic_core.org import assignments as A
    W, jobs = _w(client, monkeypatch, tmp_path, "g110ar1a")
    H, ea, N = W["H"], W["ea"], W["N"]
    try:
        a1, a2 = (_assign(client, W, n=str(i)) for i in range(2))
        j1 = _got(_open(client, W, a1["assignment_id"], budget=100))["assignment"]["run"]["job_id"]
        _got(client.put(f"/api/v1/people/{ea}/seats/{SEAT}/fill", headers=H["ann"],
                        json={"kind": "person", "label": "Made-up Q", "account_id": N["q_id"]}))
        assert jobs.claim(["entity.commission"], **ON) is None
        j = jobs.fold(jobs.read_rows())[j1]
        assert j["state"] == "failed" and "not an AI seat" in j["reason"], j
        assert all(x["output"] is None for x in A.read_all(ea))
        #  the open reads the fill now too, not the holder recorded when the assignment was made
        assert [x for x in A.read_all(ea) if x["assignment_id"] == a2["assignment_id"]][0]["holder"] == "ai"
        r = _open(client, W, a2["assignment_id"], budget=100)
        assert r.status_code == 409 and "AI seat" in r.text, r.text[:300]
        assert len(jobs.fold(jobs.read_rows())) == 1
    finally:
        _done(W)


def test_g110ar1_an_opener_whose_access_is_revoked_after_the_open_runs_nothing(client, monkeypatch, tmp_path):
    from agentic_core.auth import core
    from agentic_core.org import assignments as A
    W, jobs = _w(client, monkeypatch, tmp_path, "g110ar1b")
    ea, N = W["ea"], W["N"]
    try:
        a1 = _assign(client, W)
        j1 = _got(_open(client, W, a1["assignment_id"], budget=100))["assignment"]["run"]["job_id"]
        users = core._load_users()
        core.revoke_access(users[N["ann"]], "made-up")
        core._save_users(users)
        assert jobs.claim(["entity.commission"], **ON) is None
        j = jobs.fold(jobs.read_rows())[j1]
        assert j["state"] == "failed" and "revoked" in j["reason"], j
        assert A.read_all(ea)[0]["output"] is None
    finally:
        _done(W)


# ══ G110a review 2: what G110a leaves to G110b is named in an open row of P18.4, never only in a commit message ═══
def test_g110a_review2_the_remainder_left_to_g110b_is_an_open_row():
    reg = json.loads((ROOT / "docs/FOLLOWUPS.json").read_text(encoding="utf-8"))
    #  CHANGED ON PURPOSE (G164 review 2): the row was closed as built by W3521 (G145), and this guard still asked for it
    #  open. It is held open until it is built, and closed only on guards that are in the tree and named by the item
    rows = [r for r in reg["items"] if isinstance(r, dict) and r.get("slot") == "P18.4"
            and "G110b" in str(r.get("title")) + str(r.get("why"))]
    if not any(r.get("status") == "open" for r in rows):
        plan = (ROOT / "docs/FABLE_DELIVERY_PROMPT.md").read_text(encoding="utf-8")
        item = plan[plan.index("\n P18.4 "):plan.index("\n P18.5 ")]
        tree = "".join(p.read_text(encoding="utf-8") for p in (ROOT / "integration_tests").glob("test_g1*.py"))
        assert rows and all(r.get("status") == "done" and r.get("closed_by") and r.get("because") == "built" for r in rows)
        for guard in ("test_g145_fu3154_the_owners_standing_order_", "test_g145_fu3154_a_run_past_",
                      "test_g145_fu3154_an_outside_", "test_g145_fu3154_an_ivva_finding_"):
            assert guard in item and f"def {guard}" in tree, guard
    said = " ".join(str(r.get("why")) for r in rows)
    for word in ("_MAX_AGENTS_PER_RUN", "role_duty", "Agent Hub", "IVVA finding", "LLM01", "LLM06",
                 "recorded only", "review seat the catalogue names", "SEAT_BUDGET"):
        assert word in said, f"P18.4's remainder after G110a does not name {word!r} in an open row"
    #  G164 review 1 - closed (G145), it stays named, and its closing names the guards that hold it, each of them here
    row = next(r for r in rows if r["id"] == "FU-3154")
    if row["status"] != "open":
        import re
        note = str(row.get("close_note"))
        held = re.findall(r"test_g145_fu3154_\w+", note)
        tests = (ROOT / "integration_tests/test_g145_living_remainders.py").read_text(encoding="utf-8")
        assert row["status"] == "done" and row.get("closed_by") and row.get("because") == "built", row["status"]
        assert any("standing_order" in h for h in held) and any("ivva_finding" in h for h in held), held
        assert all(f"def {h}" in tests for h in held), held
        assert all(f"({k})" in note for k in "adg") and "clause 1" in note, "a remainder is closed unsaid"
