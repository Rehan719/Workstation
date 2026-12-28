"""G135 (a wave 4 gap round: P18.4 and P18.8). Rows FU-3254 (every role of G107's catalogue that can be active carries
a standing duty; each duty is a deterministic draft from the scope's own records - the role's evidence and outputs -
never an invented figure, never outward, never a decision: a person accepts or returns it; a role whose work is a
person's own legal or professional act PREPARES only and says so) and FU-3253 (Workstation's own organisation runs the
same machinery as an entity, on its own records only: its active roles' duties filed - the Owner's switch off by
default - opened by a person and delivered as its own service identity, a lesson kept and cited by a later run, and
the G112 loop proposing a roster change that a person decides; its IVVA identity stays separate).

Made-up records only, in this test's own data root; sign-in is set by monkeypatch in this process only. Nothing
connects outward, decides, releases a hold, spends money or deletes an entity. No switch is flipped: the jobs'
switches are passed to on_beat() and claim() as values, in this process only."""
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
from test_g108c_bdp import _no_connect  # noqa: E402
from test_g110b_duties import _beat  # noqa: E402
from test_g114_end_to_end import COURSES, SHOP, _establish  # noqa: E402

OFF = lambda s: False                                  # noqa: E731
ON = lambda s: True                                    # noqa: E731
DUTIES_ON = lambda s: s == "auto_role_duties"          # noqa: E731
P = "platform"
#  the seats whose work ends in a person's own legal or professional act: their duty prepares only, and says so
PERSONS_ACT = ("chief", "dir_finance", "dir_governance", "cascade_clo", "cascade_law", "cascade_religion",
               "cascade_care", "cascade_education", "cascade_chro", "coe_legal", "coe_compliance", "coe_finance_tax",
               "coe_people_operations", "coe_bd_partnerships", "coe_bd_proposals", "coe_customer_community")
REASON = "made-up: the note leaves out the month's third figure"


@pytest.fixture
def scene(client, monkeypatch, tmp_path):
    from agentic_core.api import people
    from agentic_core.organism import jobs
    from agentic_core.org import design
    W = _world(client, monkeypatch, tmp_path, "g135")
    monkeypatch.setattr(jobs, "jobs_dir", lambda: tmp_path / "g135_jobs")
    monkeypatch.setattr(design, "_path", lambda: tmp_path / "organisation_designs.json")
    monkeypatch.setattr(people, "_platform_roster_path", lambda: tmp_path / "platform_roster.json")
    #  G164 review 1 - _run_all claims with the switches ON as values; a run reads the duties' switch again, so the same value
    from agentic_core.org import role_run
    monkeypatch.setattr(role_run, "duties_switch", lambda: True)
    #  G164 review 2 - an order given in one test stood for Workstation in the next one's: kept beside this world's channels
    from agentic_core.org import comms, standing_order
    monkeypatch.setattr(standing_order, "_path", lambda v: comms._channels_path(v).parent / "standing_order.json")
    W["spy"] = _no_connect(monkeypatch)
    try:
        yield W, jobs
    finally:
        _done(W)


def _vsb(vid):
    from agentic_core.api import vsb as _v
    return _v._load_vsb(vid)


def _run_all(jobs):
    done = []
    while True:
        j = jobs.claim(["entity.commission"], switch_on=ON)
        if j is None:
            return done
        out = asyncio.run(jobs.run(j))
        assert out["ok"] and out["job"]["state"] == "done", (out["job"].get("reason"), out["job"].get("payload"))
        done.append(out["job"])


def _open(client, H, vid, a):
    return _got(client.post(f"/api/v1/org/{vid}/assignments/{a['assignment_id']}/run", headers=H, json={
        "act": "draft", "uses": a["from_duty"]["uses"] if a.get("from_duty") else ["resource:capital_fund"],
        "budget_tokens": 8000}))


def _check(client, H, vid, aid, met, note):
    return _got(client.post(f"/api/v1/org/{vid}/assignments/{aid}/check", headers=H, json={"met": met, "note": note}))


def _counts(rows, key):
    out: dict = {}
    for r in rows:
        out[str(key(r))] = out.get(str(key(r)), 0) + 1
    return ", ".join(f"{k} {v}" for k, v in sorted(out.items())) or "none recorded"


def _activatable():
    from agentic_core.api import swarm
    return [s for s in swarm.catalogue() if s["tier"] not in ("ivva", "ivva_seat")]


# ══ FU-3254: every role that can be active has a registered duty, and each drafts from the scope's own records ══════
def test_g135_fu3254_every_activatable_role_has_a_duty_that_drafts_from_its_own_records(client, scene):
    from agentic_core.api import commissions as cm
    from agentic_core.api import swarm
    from agentic_core.org import assignments as A, duty_drafts as DD, role_duties, role_run
    W, jobs = scene
    own = W["H"]["ann"]
    seats = _activatable()
    assert len(seats) >= 60
    #  the register: every activatable seat has a recurring duty, a drafter, and works through a permitted capability
    lacking = [s["seat_id"] for s in seats if not role_duties.recurring(s)]
    assert not lacking, f"roles that can be active with no duty: {lacking}"
    assert not [s["seat_id"] for s in seats if s["seat_id"] not in DD.DRAFTERS], "a role with no drafter"
    assert swarm.check_catalogue() == []
    #  and the catalogue's own check is red on a role that can be active with no duty
    cut = [dict(s, duties=[]) if s["seat_id"] == "coe_quality" else s for s in swarm.catalogue()]
    assert any(f.startswith("coe_quality: a role that can be active with no recurring duty")
               for f in swarm.check_catalogue(cut)), swarm.check_catalogue(cut)
    for s in seats:
        d = role_duties.recurring(s)[0]
        assert d["review_seat"] != s["seat_id"] and role_run.capability(d["uses"][0])["permitted"], s["seat_id"]
        assert s["authority"]["decides"] is False
    prep = {s["seat_id"] for s in seats if role_duties.recurring(s)[0].get("prepares_only")}
    assert set(PERSONS_ACT) <= prep, set(PERSONS_ACT) - prep
    #  IVVA's seats carry none: at arm's length, they run only as IVVA runs
    assert all(not s["duties"] and s["duties_basis"] == swarm.IVVA_NO_DUTY for s in swarm.catalogue()
               if s["tier"] in ("ivva", "ivva_seat"))

    #  a seeded entity: its concept, an offer, an assignment, a Change Control record
    vid = _establish(client, SHOP, own)
    _got(client.post(f"/api/v1/vsb/{vid}/offer", headers=own, json={"items": [
        {"name": "A made-up bread box", "kind": "product", "price": "8.50", "price_approved": True}]}))
    _got(client.post(f"/api/v1/org/{vid}/service-identity", headers=own, json={"kind": "entity", "typed": vid}))
    rec = _vsb(vid)
    for s in seats:
        d = role_duties.recurring(s)[0]
        a = DD.draft(vid, rec, s["seat_id"], d, "2026-W52")
        b = DD.draft(vid, rec, s["seat_id"], d, "2026-W52")
        assert a == b, s["seat_id"]                                      # deterministic
        t = a["text"]
        assert t.startswith("DRAFT (decides nothing") and DD.FROM_RECORDS in t and t.rstrip().endswith(DD.DRAFT_FOOT)
        assert len(a["figures"]) >= 2 and all(f["from"] and f["value"] not in (None, "") for f in a["figures"])
        assert a["decides"] is False and vid in t
        assert ("PREPARES ONLY" in t) == bool(d.get("prepares_only")), s["seat_id"]
    #  every figure is the store's: read back against the stores
    fig = {f["what"]: f["value"] for f in DD.draft(vid, rec, "cascade_coo", role_duties.recurring(
        next(s for s in seats if s["seat_id"] == "cascade_coo"))[0])["figures"]}
    assert fig["assignments by state"] == _counts(A.read_all(vid), lambda a: a.get("state"))
    fig = {f["what"]: f["value"] for f in DD.draft(vid, rec, "cascade_cpo", role_duties.recurring(
        next(s for s in seats if s["seat_id"] == "cascade_cpo"))[0])["figures"]}
    assert fig["offer items recorded"] == 1 and fig["items whose price the owner approved"] == 1
    assert fig["commissions by state"] == _counts(cm.for_entity(vid), lambda c: c.get("state"))

    #  driven on the one path: every active role is due (not four of them) - but a seat a person holds, who does their
    #  own work (the owner on the Board's finance seat, as the CFO's review seat) - and a run's output IS its draft
    _got(client.put(f"/api/v1/people/{vid}/seats/dir_finance/fill", headers=own, json={
        "kind": "person", "label": "Made-up owner", "account_id": W["N"]["ann_id"]}))
    due = _got(client.get(f"/api/v1/org/{vid}/duties", headers=own))["duties"]
    every = [r for r in due if r["role_state"] == "active"]
    active = [r for r in every if r["seat_id"] != "dir_finance"]
    assert active and all(r["state"] == "due" for r in active), [(r["seat_id"], r["state"], r.get("why")) for r in active
                                                                 if r["state"] != "due"]
    assert next(r for r in every if r["seat_id"] == "dir_finance")["state"] == "not an AI's"
    assert len({r["seat_id"] for r in every}) == sum(1 for r in rec["organisation_design"]["roles"]
                                                     if r["state"] == "active") >= 20
    _beat(jobs, OFF)
    assert A.read_all(vid) == []                                         # the switch off: nothing filed
    _beat(jobs, DUTIES_ON)
    filed = [a for a in A.read_all(vid) if a.get("from_duty")]
    assert {a["from_duty"]["seat_id"] for a in filed} == {r["seat_id"] for r in active}
    assert all(a["state"] == "open" and a.get("run") is None for a in filed)          # opened by nobody
    for a in filed:
        _open(client, own, vid, a)
    _run_all(jobs)
    rows = A.read_all(vid)
    for a in rows:
        if not a.get("from_duty"):
            continue
        assert a["state"] == "delivered" and not a["checks"], (a["responsible_seat"], a["state"])  # never by itself
        prov = a["output"]["provenance"]
        assert prov["drafted_from"]["scope"] == vid and prov["drafted_from"]["figures"] >= 2
        assert a["output"]["text"].startswith("DRAFT (decides nothing") and a["output"]["composed_note_is"]
    assert W["spy"] == []


# ══ FU-3254: a duty never decides: nothing accepts itself, and an act a person reserves is refused ══════════════════
def test_g135_fu3254_a_duty_never_decides_and_a_persons_act_is_never_a_seats(client, scene):
    from agentic_core.api import swarm
    from agentic_core.org import assignments as A, role_duties, role_run
    W, jobs = scene
    own = W["H"]["ann"]
    vid = _establish(client, COURSES, own)
    _got(client.post(f"/api/v1/org/{vid}/service-identity", headers=own, json={"kind": "entity", "typed": vid}))
    v = _vsb(vid)
    for s in _activatable():
        d = role_duties.recurring(s)[0]
        assert d["output"].startswith("a draft"), s["seat_id"]
        assert role_run.refusal(v, s["seat_id"], "sign", d["uses"], 100) is not None
    cfo = role_duties.recurring(next(s for s in _activatable() if s["seat_id"] == "cascade_cfo"))[0]
    for act in swarm.HUMAN_RESERVED:
        assert "outside the seat's permission" in role_run.refusal(v, "cascade_cfo", act, cfo["uses"], 100)
    _beat(jobs, DUTIES_ON)
    cpo = next(a for a in A.read_all(vid) if (a.get("from_duty") or {}).get("seat_id") == "cascade_cpo")
    _open(client, own, vid, cpo)
    _run_all(jobs)
    a = next(x for x in A.read_all(vid) if x["assignment_id"] == cpo["assignment_id"])
    assert a["state"] == "delivered" and a["checks"] == [] and a["output"]["draft"] is True
    #  only the person the catalogue names checks it; the seat's identity is refused
    from agentic_core.auth import entity_service as es
    with pytest.raises(A.Refused):
        from agentic_core.org import comms
        A.check(vid, a["assignment_id"], es.live(vid)["user_id"], comms.Here(vid), es.live(vid), True, "made-up")
    assert _check(client, own, vid, a["assignment_id"], True, "made-up: names its items")["state"] == "accepted"


# ══ FU-3253: Workstation's own organisation runs the machinery on its own records; a person decides the loop ══════════
def test_g135_fu3253_workstation_runs_duties_lessons_and_a_loop_on_its_own_records_only(client, scene, monkeypatch):
    from agentic_core.api import commissions as cm, people
    from agentic_core.api import vsb as _v
    from agentic_core.auth import entity_service as es
    from agentic_core.org import assignments as A, knowledge, learning, observations as obs, platform_org as PO
    W, jobs = scene
    from agentic_core.auth import core
    H, N, ea = W["H"], W["N"], W["ea"]
    adm = H["adm"]
    adm_user = {**core._load_users()["admin"], "username": "admin"}
    #  a customer entity with records of its own, which Workstation's duties never read
    cust = _establish(client, SHOP, H["ann"])
    _got(client.post(f"/api/v1/org/{cust}/bd", headers=H["ann"], json={"what": "a made-up signal", "evidence": "made-up"}))
    _got(client.post(f"/api/v1/org/{cust}/service-identity", headers=H["ann"], json={"kind": "entity", "typed": cust}))
    monkeypatch.setattr("builtins.input", lambda *_a: "make")
    assert es.main(["make", P]) == 0 and es.main(["make", P, "--ivva"]) == 0
    me, iv = es.live(P)["user_id"], es.live(P, es.IVVA_KIND)["user_id"]
    assert me != iv

    #  the duties, read by an administrator; anyone else as for an id that names nothing
    due = _got(client.get(f"/api/v1/org/{P}/duties", headers=adm))["duties"]
    act = {s["seat_id"] for s in people.platform_roster_seats() if s["state"] == "A"}
    mine = [r for r in due if r["role_state"] == "active" and r["state"] == "due"]
    assert {r["seat_id"] for r in mine} >= act - {"chief"} - {s for s in act if s.startswith("dir_")}
    for who in ("ann", "bo", "q"):
        assert client.get(f"/api/v1/org/{P}/duties", headers=H[who]).status_code == 404
    #  the switch off: nothing of Workstation's is filed; on (a value, this process): each due duty filed, opened by none
    for _ in range(2):
        _beat(jobs, OFF)
    assert A.read_all(P) == []
    _beat(jobs, DUTIES_ON)
    filed = [a for a in A.read_all(P) if a.get("from_duty")]
    assert {a["from_duty"]["seat_id"] for a in filed} == {r["seat_id"] for r in mine}
    assert all(a["state"] == "open" and a.get("run") is None for a in filed)
    #  the entity's owner opens nothing of Workstation's; an administrator, a person, opens each
    assert client.post(f"/api/v1/org/{P}/assignments/{filed[0]['assignment_id']}/run", headers=H["ann"],
                       json={"act": "draft", "uses": filed[0]["from_duty"]["uses"], "budget_tokens": 8000}
                       ).status_code == 404
    seen = []
    real = _v._load_vsb
    monkeypatch.setattr(_v, "_load_vsb", lambda x: (seen.append(x), real(x))[1])
    for a in filed:
        _open(client, adm, P, a)
    ran = _run_all(jobs)
    monkeypatch.setattr(_v, "_load_vsb", real)
    assert ran and all(j["payload"]["vsb_id"] == P and j["payload"]["as"] == me != iv for j in ran)
    assert not [x for x in seen if x != P], seen                        # no customer entity's record was read
    rows = {a["assignment_id"]: a for a in A.read_all(P)}
    for a in filed:
        got = rows[a["assignment_id"]]
        assert got["state"] == "delivered", (got["responsible_seat"], got["state"])
        t = got["output"]["text"]
        assert "Workstation's own organisation" in t and cust not in t and ea not in t
        assert got["output"]["provenance"]["drafted_from"]["scope"] == P
        c = cm.read_all()["commissions"][got["commission_id"]]
        assert cm.org_platform(c) and c["authority"]["ratified"] is True
    #  Workstation's figures are its own records' (its scope only), never a customer entity's
    from agentic_core.org import duty_drafts as DD, role_duties
    from agentic_core.api import swarm
    cpo = role_duties.recurring(next(s for s in swarm.catalogue() if s["seat_id"] == "cascade_cpo"))[0]
    fig = {f["what"]: f["value"] for f in DD.draft(P, PO.record(), "cascade_cpo", cpo)["figures"]}
    own_cm = [c for c in cm.read_all()["commissions"].values() if c.get("scope") == P]
    assert fig["commissions by state"] == _counts(own_cm, lambda c: c.get("state")), fig
    assert any(c.get("scope") == cust for c in cm.read_all()["commissions"].values())
    with pytest.raises(ValueError):                                    # a duty reads its own scope's record only
        DD.draft(P, _vsb(cust), "cascade_cpo", cpo)
    duty = {a["from_duty"]["seat_id"]: a["assignment_id"] for a in filed}
    assert _check(client, adm, P, duty["cascade_cpo"], True, "made-up: names its items")["state"] == "accepted"

    #  a lesson: the CFO's draft returned; the seat's next run cites it; Workstation's lesson stays Workstation's
    _check(client, adm, P, duty["cascade_cfo"], False, REASON)
    les = [r for r in knowledge._read(P)["records"] if r.get("kind") == "lesson"]
    assert len(les) == 1 and les[0]["lesson"]["seat_id"] == "cascade_cfo"
    assert not knowledge.lessons_for(ea, "cascade_cfo") and not knowledge.lessons_for(cust, "cascade_cfo")

    def again(n, met):
        a = _got(client.post(f"/api/v1/org/{P}/assignments", headers=adm, json={
            "objective": f"a made-up note on this month's figures {n}", "responsible_seat": "cascade_cfo",
            "expected_output": "a short made-up note", "acceptance_criterion": "names the month and its three figures",
            "review_seat": "dir_finance", "owner_word": "Draft it (made up)"}))
        _open(client, adm, P, {**a, "from_duty": None})
        _run_all(jobs)
        prov = _got(client.get(f"/api/v1/org/{P}/assignments/{a['assignment_id']}", headers=adm))["provenance"]
        _check(client, adm, P, a["assignment_id"], met, "made-up: fine" if met else f"{REASON} again")
        return prov
    prov = again(2, False)
    assert prov["lessons_cited"] == [{"record_id": les[0]["record_id"], "version": 1}], prov
    again(3, True)
    n = learning.by_seat(P)["cascade_cfo"]
    assert (n["returned"], n["accepted"]) == (2, 1), n

    #  the loop: the AI CEO's observation proposes a roster change; nothing applies itself; a person decides it
    monkeypatch.setattr(obs, "_entities", lambda: [])
    out = json.loads(obs.scheduled())
    assert out["proposed"]["workstation"] == 1, out
    prop = next(p for p in PO.proposals() if p["seat_id"] == "cascade_cfo")
    #  CHANGED ON PURPOSE (G145, FU-3256): Workstation's loop proposes the state an entity's does (latent), not a retirement
    assert prop["state"] == "proposed" and prop["needs"]["names"] == "platform_roster:cascade_cfo:latent"
    assert next(s for s in people.platform_roster_seats() if s["seat_id"] == "cascade_cfo")["state"] == "A"
    with pytest.raises(PO.Refused):
        PO.apply(prop["proposal_id"], "CCA-NONE", {"user_id": me, "role": "entity_service",
                                                    "account_kind": "entity_service_identity"})
    with pytest.raises(PO.Refused):                                    # no person's record: refused, nothing written
        PO.apply(prop["proposal_id"], "CCA-NONE", adm_user)
    cid = _got(client.post("/api/v1/cca/submit", headers=adm, json={
        "title": "made-up roster change", "change_type": "platform_roster", "description": "made-up",
        "affected_systems": [prop["needs"]["names"]]}))["cca_id"]
    _got(client.post(f"/api/v1/cca/{cid}/review", headers=adm, json={
        "override_decision": "approved", "reviewer_notes": "made-up", "board_ratification_requested": True}))
    _got(client.post(f"/api/v1/board/ratifications/{cid}", headers=adm,
                     json={"decision": "ratify", "notes": "made-up", "on_owner_direction": True}))
    #  (G135 review 2) a machine is refused even with the ratified record in hand; nothing is applied
    with pytest.raises(PO.Refused):
        PO.apply(prop["proposal_id"], cid, {"user_id": me, "role": "entity_service",
                                            "account_kind": "entity_service_identity"})
    assert next(s for s in people.platform_roster_seats() if s["seat_id"] == "cascade_cfo")["state"] == "A"
    PO.apply(prop["proposal_id"], cid, adm_user)
    assert next(s for s in people.platform_roster_seats() if s["seat_id"] == "cascade_cfo")["state"] == "L"
    assert next(p for p in PO.proposals() if p["proposal_id"] == prop["proposal_id"])["state"] == "applied"
    #  the latent role is filed no more
    assert all(r["state"] != "due" for r in _got(client.get(f"/api/v1/org/{P}/duties", headers=adm))["duties"]
               if r["seat_id"] == "cascade_cfo")

    #  isolation: the customer entity's stores hold nothing of Workstation's, and Workstation's nothing of theirs
    assert not [o for o in learning.outcomes(cust)] and not knowledge.lessons_for(cust, "cascade_cfo")
    assert {c["id"] for c in cm.for_entity(cust)}.isdisjoint({c["id"] for c in cm.for_organisation(P)})
    assert client.get(f"/api/v1/org/{cust}/assignments/{duty['cascade_cpo']}", headers=H["ann"]).status_code == 404
    assert client.get(f"/api/v1/org/{P}/assignments/{duty['cascade_cpo']}", headers=H["ann"]).status_code == 404
    assert W["spy"] == []


# ══ G135 review 2, defect 1: the duties job reads each scope ONCE, files in one pass, and names what it did not reach ═
def test_g135_review2_the_duties_job_reads_each_scope_once_and_names_every_scope_it_did_not_reach(
        client, scene, monkeypatch, request):
    """Every role carries a duty now, so an entity files ~20 at once: the job once re-read due() for EVERY filing and
    ran ~9 minutes against its 300 seconds with 45 entities in the data root (review 2). Red if due() is read more
    than once for a scope in one run (the per-filing recomputation back), if the catalogue is built per duty, or if a scope the run did not reach is not named in its record and first in the next run.
    PR 501 CI: on a data root already holding other entities (CI's worker) the run once named a scope it had read, as
    the order it said and the order it took were two (and the test's clock was the process's, which any other reader
    advances). Here the data root holds other entities and a prior run's record names where to resume: red unless the
    one order (role_duties._order) is the run's, the resume included, and the run's own clock is the one read."""
    import collections
    import itertools
    from agentic_core.api import swarm
    from agentic_core.org import assignments as A, role_duties as RD
    W, jobs = scene
    own = W["H"]["ann"]
    E = [_establish(client, SHOP if i % 2 else COURSES, own) for i in range(3)]
    from agentic_core.api import vsb as _v
    others = [_v._VSB_STORE / f"vsb-{k}g135other.json" for k in ("0000", "zzzz")]   # around E, no owner
    request.addfinalizer(lambda: [p.unlink(missing_ok=True) for p in others])
    for p in others:
        p.write_text(json.dumps({"vsb_id": p.stem}))
    resume = sorted(E)[1]                                 # a prior run of the job named where the next one starts
    jobs.enqueue(RD.JOB_KIND)
    prior = jobs.claim([RD.JOB_KIND], switch_on=DUTIES_ON)
    jobs.finish(prior, json.dumps({"resume_at": resume, "not_reached": [resume]}))
    assert RD._last_resume() == resume and RD._order()[0] == resume and set(RD._order()) == set(RD._fixed_order())
    mp = pytest.MonkeyPatch()                             # this test's spies alone (the scene's patches stay)
    request.addfinalizer(mp.undo)
    seen: collections.Counter = collections.Counter()
    census = collections.Counter()
    real_due, real_census = RD.due, swarm._census_ids
    mp.setattr(RD, "due", lambda v, *a, **k: (seen.update([str(v.get("vsb_id"))]), real_due(v, *a, **k))[1])
    mp.setattr(swarm, "_census_ids", lambda: (census.update(["read"]), real_census())[1])
    real_cat = swarm.catalogue
    mp.setattr(swarm, "catalogue", lambda: (census.update(["catalogue"]), real_cat())[1])
    said = json.loads(RD.scheduled(budget_seconds=10_000))
    filed = {vid: [a for a in A.read_all(vid) if a.get("from_duty")] for vid in E}
    assert all(len(filed[vid]) >= 15 for vid in E), {vid: len(x) for vid, x in filed.items()}
    assert said["filed_count"] >= sum(len(x) for x in filed.values()) and said["not_reached"] == []
    assert seen and max(seen.values()) == 1, seen                        # one due() per scope, never one per filing
    assert all(seen[vid] == 1 for vid in E), seen
    #  what every duty reads alike is read per scope at most (a few catalogue builds), never once per duty filed
    assert census["catalogue"] <= 4 * len(seen) < said["filed_count"], (census, len(seen), said["filed_count"])
    assert census["read"] <= 4 * census["catalogue"] + 1, census
    for vid in E:                                                         # one assignment per seat, its commission
        assert len({a["responsible_seat"] for a in filed[vid]}) == len(filed[vid])
        assert all(a["commission_id"] and a["holder"] == "ai" for a in filed[vid])
    assert json.loads(RD.scheduled(budget_seconds=10_000))["filed_count"] == 0     # nothing filed twice in a period

    #  past its share of the job's seconds the run starts no new scope: the rest are NAMED, and come first next run
    order = RD._order()                                                   # the run's one order, its resume included
    assert order[0] == resume and {p.stem for p in others} <= set(order), order
    clock = itertools.count()
    mp.setattr(RD, "_clock", lambda: float(next(clock)))        # the run's own clock, no other reader's
    reached: list = []
    real_now = RD._due_now
    mp.setattr(RD, "_due_now", lambda vid, *a, **k: (reached.append(vid), real_now(vid, *a, **k))[1])
    seen.clear()
    said = json.loads(RD.scheduled(budget_seconds=1.5))
    assert said["not_reached"] == order[1:] and said["resume_at"] == order[1], said
    assert reached == [order[0]] and list(seen) == [order[0]], (reached, seen)
    reached.clear()
    RD.scheduled(budget_seconds=1.5, resume_at=said["resume_at"])
    assert reached == [order[1]], reached                                 # the first not reached is first now
    mp.undo()                                     # the scene's own job store stays this test's

    #  on the beat: a run that reaches nothing says so in the job's own record, and the next run starts there
    from agentic_core.org import role_duties as RD2
    monkeypatch.setattr(RD2, "RUN_SHARE", 0.0)
    monkeypatch.setattr(RD2, "_clock", lambda: 0.0)                       # as on Windows, whose clock moves in steps
    monkeypatch.setattr(RD2, "any_due", lambda: True)
    _beat(jobs, DUTIES_ON)
    done = [j for j in jobs.fold(jobs.read_rows()).values() if j["kind"] == RD2.JOB_KIND]
    assert done and done[-1]["state"] == "done" and '"resume_at": "' in done[-1]["result"], done
    assert RD2._last_resume() == RD2._order()[0] == resume                # it reached nothing: it names where it began


# ══ G135 review 2, defect 2: each role's draft says what is its own, from its own records ══════════════════════════
def test_g135_review2_no_two_roles_drafts_are_alike_and_each_says_its_own_work(client, scene):
    from agentic_core.org import assignments as A, duty_drafts as DD, role_duties as RD
    W, jobs = scene
    own = W["H"]["ann"]
    vid = _establish(client, SHOP, own)
    _got(client.put(f"/api/v1/people/{vid}/seats/dir_finance/fill", headers=own, json={
        "kind": "person", "label": "Made-up owner", "account_id": W["N"]["ann_id"]}))
    _got(client.post(f"/api/v1/vsb/{vid}/offer", headers=own, json={"items": [
        {"name": "A made-up cake box", "kind": "product", "price": "12.00", "price_approved": False}]}))
    #  varied records: every active role's duty filed (each its own assignment), and a member's work for the CFO
    RD.scheduled(budget_seconds=10_000)
    _got(client.post(f"/api/v1/org/{vid}/assignments", headers=own, json={
        "objective": "a made-up note on this month's figures", "responsible_seat": "cascade_cfo",
        "expected_output": "a short made-up note", "acceptance_criterion": "names the month and its three figures",
        "review_seat": "dir_finance", "owner_word": "Draft it (made up)"}))
    rows = A.read_all(vid)
    duty_of = {a["responsible_seat"]: a["assignment_id"] for a in rows if a.get("from_duty")}
    assert len(duty_of) >= 15
    rec = _vsb(vid)
    seats = {s["seat_id"]: s for s in _activatable()}
    drafts = {}
    for sid, aid in sorted(duty_of.items()):
        d = RD.recurring(seats[sid])[0]
        got = DD.draft(vid, rec, sid, d, "2099-W01")
        assert got == DD.draft(vid, rec, sid, d, "2099-W01"), sid           # still deterministic
        t = got["text"]
        fig = {f["what"]: f["value"] for f in got["figures"]}
        assert DD.OWN_HEAD in t and aid in fig["this role's open items"], (sid, fig)
        assert f"since {aid} (period " in fig["changed since this role's last duty"], (sid, fig)
        others = set(duty_of.values()) - {aid}
        assert not any(o in t for o in others), sid                           # never another role's items
        assert "£" not in t and "GBP" not in t
        drafts[sid] = t
    #  no two roles' drafts alike: whole, and with the head line (duty, title) taken off
    assert len(set(drafts.values())) == len(drafts)
    bodies = {sid: t.split("\n", 1)[1] for sid, t in drafts.items()}
    assert len(set(bodies.values())) == len(bodies), [s for s in bodies if list(bodies.values()).count(bodies[s]) > 1]
    cfo = {f["what"]: f["value"] for f in DD.draft(vid, rec, "cascade_cfo", RD.recurring(seats["cascade_cfo"])[0],
                                                     "2099-W01")["figures"]}
    assert "work assigned by a member" in cfo["this role's open items"]
    assert "cascade_cfo 1" in cfo["changed since this role's last duty"]
    #  with no earlier duty, a role says so (its first look), never a made-up history
    now = next(a for a in rows if a.get("from_duty"))["from_duty"]["period"]
    first = DD.draft(vid, rec, "cascade_cfo", RD.recurring(seats["cascade_cfo"])[0], now)
    assert "no earlier duty of this role here" in first["text"]
