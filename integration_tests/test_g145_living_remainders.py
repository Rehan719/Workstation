"""G145 - THE LIVING ORGANISATION'S REMAINDERS (P18.4, P18.6, P18.7; rows FU-3154, FU-3175, FU-3256, FU-3217, FU-3255).

Clause 1 of P18.4: with the switch on, and the standing order the organisation's owner gave once in person, every active
role of a fresh Owner-only entity has a duty run that reaches "delivered", never "accepted", with nobody opening one by
hand. Clause 6: an IVVA finding is its owning role's assignment, and that role cannot close it. P18.6: a cadence and a
mandate proposed and decided by a person, each role proposal a commission, the scorecard, the brief's lines, IVVA's
reader. P18.7: the server reads the typed-back id on the design act; Workstation's roster moves as an entity's roles do.

Made-up records only, in this test's own data root; sign-in is set by monkeypatch in this process only. No switch is
flipped: the jobs' switches are passed to on_beat() and claim() as values. Nothing connects outward."""
from __future__ import annotations

import hashlib
import json
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "integration_tests"))

from test_mvp_spine import client  # noqa: E402,F401
from test_g17_org import _got  # noqa: E402
from test_g110b_duties import _beat  # noqa: E402
from test_g112_learning import _cca  # noqa: E402
from test_g114_end_to_end import SHOP, _establish  # noqa: E402
from test_g135_every_role_does_its_duty import (DUTIES_ON, OFF, ON, P, REASON, _check, _open, _run_all, _vsb,  # noqa: E402,F401
                                                scene)
from test_g136c_cockpit_org import _issued_key, _roster_record  # noqa: E402


def _entity(client, W):
    own = W["H"]["ann"]
    vid = _establish(client, SHOP, own)
    _got(client.post(f"/api/v1/org/{vid}/service-identity", headers=own, json={"kind": "entity", "typed": vid}))
    return vid, own


def _duty_rows(vid):
    from agentic_core.org import assignments as A
    return {a["from_duty"]["seat_id"]: a for a in A.read_all(vid) if a.get("from_duty")}


def _order(client, H, vid, given=True, **k):
    return client.post(f"/api/v1/org/{vid}/duties/standing-order", headers=H, json={"given": given, "typed": vid, **k})


# ══ P18.4 clause 1: switch on, the owner's one act in person, every active role delivered, none accepted ════════════════
def test_g145_fu3154_the_owners_standing_order_takes_every_active_role_to_delivered_never_accepted(
        client, scene, monkeypatch):
    from agentic_core.api import commissions as cm
    from agentic_core.org import assignments as A, design, role_duties, standing_order
    from agentic_core.auth import core, testers
    W, jobs = scene
    vid, own = _entity(client, W)
    active = {r["seat_id"] for r in design.current(_vsb(vid))["roles"] if r["state"] == "active"
              and r["tier"] not in ("ivva", "ivva_seat")}
    assert len(active) >= 20
    #  only a person, the entity's owner, at their own session, typing the id back, for a bounded time
    users = core._load_users()
    ann = W["N"]["ann"]
    for H, code in ((W["H"]["bo"], (403, 404)), (W["H"]["adm"], (404,)), (_issued_key(ann), (403,))):
        r = _order(client, H, vid)
        assert r.status_code in code, (r.status_code, r.text[:200])
    assert _order(client, own, vid, typed="vsb-another").status_code == 422
    assert _order(client, own, vid, days=93).status_code == 422
    from agentic_core.org import comms
    me = W["N"]["ann_id"]
    for who in ({**users[ann], "username": ann, testers.SYNTHETIC: True}, {**users[ann], "service_identity": True},
                {"user_id": me, "account_kind": "entity_service_identity"}):
        with pytest.raises(standing_order.Refused):
            standing_order.give(vid, me, comms.Here(vid), who, vid, 7)
    assert standing_order.live(vid) is None
    #  the switch off: nothing filed, order or no order; the switch on with no order: filed, opened by nobody
    _beat(jobs, OFF)
    assert not _duty_rows(vid)
    _beat(jobs, DUTIES_ON)
    rows = _duty_rows(vid)
    assert set(rows) == active and all(a["state"] == "open" and not a.get("run") for a in rows.values())
    #  the owner's one act; the next beat opens each - with no click - and the commission says whose decision it was
    got = _got(_order(client, own, vid, days=7))["standing_order"]
    assert got["standing"] is True and got["accepts"] == "nothing"
    _beat(jobs, OFF)
    assert not any(a.get("run") for a in _duty_rows(vid).values())
    writes = []
    real = cm._write
    monkeypatch.setattr(cm, "_write", lambda d: (writes.append(1), real(d))[1])
    _beat(jobs, DUTIES_ON)
    monkeypatch.setattr(cm, "_write", real)
    assert len(writes) == 1, writes                                   # one pass, never one write a duty
    rows = _duty_rows(vid)
    assert all(a["run"]["opened_by"] == me and a["run"]["standing_order"] for a in rows.values())
    c = cm.read_all()["commissions"][rows["cascade_cpo"]["commission_id"]]
    assert [h["to"] for h in c["history"]] == ["proposed", "authorised", "in_progress"]
    assert c["history"][1]["evidence"]["authority"]["decision_source"] == cm.BY_STANDING_ORDER
    _run_all(jobs)
    rows = _duty_rows(vid)
    assert {s: a["state"] for s, a in rows.items()} == {s: "delivered" for s in active}      # every one, none accepted
    assert all(not a["checks"] and a["output"]["draft"] for a in rows.values())
    #  each composed through its own contracts, one native stage each, counted within its reservation
    for a in rows.values():
        p = a["output"]["provenance"]
        assert [x["id"] for x in p["stages"]] == a["from_duty"]["uses"] and all(x["served_by"] == "native"
                                                                               and x["is_external"] is False for x in p["stages"])
        assert 0 < p["budget"]["used"] <= p["budget"]["reserved"] == role_duties.DUTY_BUDGET, p["budget"]
    #  no person holds the finance director's seat here: the owner reviews the CFO's draft for it, and only they accept
    cfo = rows["cascade_cfo"]
    assert cfo["review_seat"] == "owner" and cfo["from_duty"]["review_for"] == "dir_finance"
    assert _check(client, own, vid, cfo["assignment_id"], True, "made-up: read")["state"] == "accepted"
    #  one beat more opens nothing twice
    n = len(jobs.fold(jobs.read_rows()))
    assert role_duties.any_due() is False
    _beat(jobs, DUTIES_ON)
    assert len([j for j in jobs.fold(jobs.read_rows()).values() if j["kind"] == "entity.commission"]) == len(active) <= n
    assert not [a for a in A.read_all(vid) if a["state"] == "accepted" and a["assignment_id"] != cfo["assignment_id"]]
    #  a draft sent back holds the role in its own period only: the next is due, and its run will cite the lesson
    coo = rows["cascade_coo"]
    _check(client, own, vid, coo["assignment_id"], False, REASON)

    def coo_now():
        return next(r["state"] for r in role_duties.due(_vsb(vid), comms.Here(vid)) if r["seat_id"] == "cascade_coo")
    assert coo_now() == "filed"
    with monkeypatch.context() as m:
        m.setattr(role_duties, "period", lambda every, at=None: "2099-01")
        assert coo_now() == "due"
        assert next(r for r in role_duties.due(_vsb(vid), comms.Here(vid)) if r["seat_id"] == "cascade_cpo")["state"] == "waiting"
    #  the person's erasure takes their id from every duty their order opened, and from its commission
    A.erase(me)
    assert cm.erase_hook(ann, {"user_id": me}) > 0
    assert me not in json.dumps(A.read_all(vid)) and me not in json.dumps(cm.for_entity(vid))
    assert W["spy"] == []


def test_g145_fu3154_an_order_withdrawn_or_a_duty_reworded_since_opens_and_runs_nothing(client, scene, monkeypatch):
    from agentic_core.api import commissions as cm
    from agentic_core.auth import core
    from agentic_core.org import role_run, standing_order
    W, jobs = scene
    monkeypatch.setattr(standing_order, "_path", lambda v: W["tmp"] / "org" / v / "standing_order.json")
    vid, own = _entity(client, W)
    _got(_order(client, own, vid, days=7))
    real = standing_order.terms
    monkeypatch.setattr(standing_order, "terms", lambda c=None: {**real(c), "cascade_cpo#0": "0" * 64})
    _beat(jobs, DUTIES_ON)                                             # reworded since: a person opens that one
    rows = _duty_rows(vid)
    assert not rows["cascade_cpo"].get("run") and rows["cascade_coo"]["run"]["standing_order"]
    #  the writer reads the order itself: a caller's word opens nothing the order does not cover
    j = {"id": "job-x", "kind": "entity.commission", "commission_id": rows["cascade_cpo"]["commission_id"], "state": "queued"}
    said = cm.start_on_standing_order(vid, [{"cid": rows["cascade_cpo"]["commission_id"], "job_id": "job-x",
                                             "from_duty": rows["cascade_cpo"]["from_duty"], "seat_run": {}}], {"job-x": j})
    assert "does not cover" in said[0]
    monkeypatch.setattr(standing_order, "terms", real)
    #  its giver's access revoked, or the order withdrawn: what waits queued is refused at its claim and never runs
    job = next(j for j in jobs.fold(jobs.read_rows()).values() if j["id"] == rows["cascade_coo"]["run"]["job_id"])
    assert role_run.job_refusal(job) is None
    with monkeypatch.context() as m:
        m.setattr(core, "access_revoked", lambda a: isinstance(a, dict) and a.get("user_id") == W["N"]["ann_id"])
        assert standing_order.live(vid) is None and "refused" in role_run.job_refusal(job)
    assert _order(client, _issued_key(W["N"]["ann"]), vid, given=False).status_code == 403
    _got(_order(client, own, vid, given=False))
    assert "no longer stands" in role_run.job_refusal(job)
    assert jobs.claim(["entity.commission"], switch_on=ON) is None
    assert all(a["state"] == "open" and not a["output"] for a in _duty_rows(vid).values())
    #  the erasure takes the giver out, and an order whose giver is gone opens nothing
    _got(_order(client, own, vid, days=7))
    assert standing_order.erase(W["N"]["ann_id"]) == 2 and standing_order.live(vid) is None


def test_g145_fu3154_a_run_past_its_reservation_delivers_nothing(client, scene):
    import asyncio
    W, jobs = scene
    vid, own = _entity(client, W)
    _beat(jobs, DUTIES_ON)
    a = _duty_rows(vid)["cascade_cpo"]
    _got(client.post(f"/api/v1/org/{vid}/assignments/{a['assignment_id']}/run", headers=own, json={
        "act": "draft", "uses": a["from_duty"]["uses"], "budget_tokens": 5}))
    out = asyncio.run(jobs.run(jobs.claim(["entity.commission"], switch_on=ON)))
    assert out["job"]["state"] == "failed" and "past the seat's budget" in out["job"]["reason"], out
    a = _duty_rows(vid)["cascade_cpo"]
    assert a["state"] == "open" and a["output"] is None


# ══ P18.4 clauses 2, 4 and 5: nothing executable, an outside model, another entity's job ══════════════════════════════
def test_g145_fu3154_an_outside_model_a_role_with_nothing_to_run_and_another_entitys_job_are_refused(
        client, scene, monkeypatch):
    from agentic_core import config
    from agentic_core.api import instrument_cell as ic
    from agentic_core.auth import entity_service as es
    from agentic_core.org import role_run
    W, jobs = scene
    vid, own = _entity(client, W)
    other = _establish(client, SHOP, W["H"]["bo"])
    v, use = _vsb(vid), "resource:products_catalogue"
    assert role_run.refusal(v, "cascade_cpo", "draft", [use], 8000) is None
    #  a capability served from outside, or one that spends, sends or deletes, is beyond every seat's permission
    real = ic.contract
    for k, x in (("trust_class", "external"), ("side_effect_class", "S4"), ("side_effect_class", "S5")):
        with monkeypatch.context() as m:
            m.setattr(ic, "contract", lambda rid, k=k, x=x: {**real(rid), k: x})
            assert "outside the seat's permission" in str(role_run.refusal(v, "cascade_cpo", "draft", [use], 8000)), (k, x)
    with monkeypatch.context() as m:
        m.setattr(role_run, "executable", lambda s, c=None: [])
        assert "nothing executable" in role_run.refusal(v, "cascade_cpo", "draft", [use], 8000)
    _beat(jobs, DUTIES_ON)
    a = _duty_rows(vid)["cascade_cpo"]
    #  another entity's owner meets 404 on the work, on its run and on its order, as for an id that names nothing
    for url in (f"/api/v1/org/{vid}/assignments/{a['assignment_id']}", f"/api/v1/org/{other}/assignments/{a['assignment_id']}"):
        assert client.get(url, headers=W["H"]["bo"]).status_code == 404, url
        assert client.post(f"{url}/run", headers=W["H"]["bo"], json={"act": "draft", "uses": [use], "budget_tokens": 8000}
                           ).status_code == 404, url
    #  even with outside models allowed for the platform (in this process only), the run is served by the native floor
    monkeypatch.setattr(config, "AI_ALLOW_" + "EXTERNAL", True, raising=False)
    monkeypatch.setenv("AI_ALLOW_" + "EXTERNAL", "true")
    _open(client, own, vid, a)
    _run_all(jobs)
    p = _duty_rows(vid)["cascade_cpo"]["output"]["provenance"]
    assert p["served_by"] == "native" and p["is_external"] is False and all(x["served_by"] == "native" for x in p["stages"])
    assert p["as"] == es.live(vid)["user_id"] and W["spy"] == []


# ══ P18.4 clause 6: an IVVA finding is its owning role's assignment; the owning role never closes it ═══════════════════
def _ivva_run(scope, check, titles, **k):
    """A finished run of IVVA's in this test's root (a made-up check's findings)."""
    from agentic_core.ivva import agency, entity_ivva, findings as F
    rec = {"id": f"ivva-run-{hashlib.sha256(json.dumps([scope, check, titles, k]).encode()).hexdigest()[:12]}",
           "state": "ran", "check": check, "class": "E2", "found": len(titles), **k}
    if scope == P:
        rec.update(kind="check", findings=[{"key": F.key_of(check, t), "title": t, "row": "FU-0"} for t in titles],
                   not_filed=[])
    else:
        rec.update(kind=entity_ivva.RUN_KIND, scope=scope, findings=list(titles))
    agency._write(lambda rows: rows.append(rec))
    return rec


def test_g145_fu3154_an_ivva_finding_is_its_owning_roles_work_and_that_role_never_closes_it(
        client, scene, monkeypatch, tmp_path):
    from agentic_core.auth import entity_service as es
    from agentic_core.ivva import agency, findings as F
    from agentic_core.org import assignments as A, comms, ivva_findings as IF
    from agentic_core.vbs import qms as Q
    W, jobs = scene
    monkeypatch.setattr(agency, "store_path", lambda: tmp_path / "ivva_runs.json")
    vid, own = _entity(client, W)
    other = _establish(client, SHOP, W["H"]["bo"])
    t1, t2 = "a made-up hold is not in the bundle", "a made-up entry is not the entity's"
    _ivva_run(vid, "entity_holds", [t1])
    _ivva_run(vid, "entity_evidence_integrity", [t2])
    key = F.key_of("entity_holds", t1)
    before = agency.store_path().read_bytes()
    #  the page's owner reads it with its owning role; another entity, and Workstation, read none of it
    shown = _got(client.get(f"/api/v1/org/{vid}/duties", headers=own))["ivva_findings"]
    assert {f["key"]: (f["state"], f["owning_role"]) for f in shown}[key] == (IF.STANDS, "coe_engineering")
    assert IF.findings(other) == [] and IF.findings(P) == []
    url = f"/api/v1/org/{vid}/duties/ivva-finding"
    assert client.post(url, headers=_issued_key(W["N"]["ann"]), json={"key": key}).status_code == 403
    assert client.post(url, headers=W["H"]["bo"], json={"key": key}).status_code in (403, 404)
    assert client.post(f"/api/v1/org/{other}/duties/ivva-finding", headers=W["H"]["bo"], json={"key": key}).status_code == 404
    a = _got(client.post(url, headers=own, json={"key": key}))["assignment"]
    seat = a["responsible"]["seat"]
    assert seat == IF.owning_seat(shown[0] if shown[0]["key"] == key else shown[1], A.seat_kinds(vid, comms.Here(vid)))
    assert client.post(url, headers=own, json={"key": key}).status_code == 409      # one role's work at a time
    #  the beat files the other by itself, to its role; it opens neither, and writes nothing of IVVA's
    _beat(jobs, DUTIES_ON)
    mine = [x for x in A.read_all(vid) if x.get("from_ivva")]
    assert len(mine) == 2 and not any(x.get("run") for x in mine)
    _got(client.post(f"/api/v1/org/{vid}/assignments/{a['assignment_id']}/run", headers=own, json={
        "act": "draft", "uses": _uses(seat), "budget_tokens": 8000}))
    _run_all(jobs)
    #  THE OWNING ROLE CLOSING IT IS REFUSED: as the entity's identity, in the role's name, and by a person since put in
    #  that role's seat
    with es.running_as(es.live(vid)), pytest.raises(A.Refused) as e:
        A.check(vid, a["assignment_id"], W["N"]["ann_id"], comms.Here(vid), {"user_id": W["N"]["ann_id"]}, True, "made-up")
    assert e.value.status == 403

    class _Holds(comms.Here):
        def account_for_seat(self, s):
            return W["N"]["ann_id"] if s in (seat, "owner") else super().account_for_seat(s)
    from agentic_core.auth import core
    ann = {**core._load_users()[W["N"]["ann"]], "username": W["N"]["ann"]}
    with pytest.raises(A.Refused) as e:
        A.check(vid, a["assignment_id"], W["N"]["ann_id"], _Holds(vid), ann, True, "made-up")
    assert e.value.detail == IF.CLOSE_REFUSED
    #  a person accepts the DRAFT remedy: the finding still stands, and only IVVA's later run says otherwise
    got = _check(client, own, vid, a["assignment_id"], True, "made-up: names the remedy")
    assert got["state"] == "accepted" and got["from_ivva"]["finding"] == IF.STANDS
    assert agency.store_path().read_bytes() == before
    _ivva_run(vid, "entity_evidence_integrity", [], n=2)               # another check's run says nothing of this one
    assert IF.state_of(vid, key) == IF.STANDS
    _ivva_run(vid, "entity_holds", [], found=3, n=3)                   # nor a run that left findings out
    assert IF.state_of(vid, key) == IF.STANDS
    _ivva_run(vid, "entity_holds", [], n=4)
    assert IF.state_of(vid, key) == IF.GONE

    #  Workstation's: its record in the QMS is closed by no role, nor by figures typed before IVVA's later run
    title = "a made-up orphan in the graph"
    _ivva_run(P, "assurance_graph", [title])
    q = Q.QMSEngine(str(tmp_path / "qms.json")) if hasattr(Q, "QMSEngine") else __import__(
        "agentic_core.vbs.registry", fromlist=["qms"]).qms
    d = q.open_ivva_finding(row="FU-0", check="assurance_graph", seat="ivva_evidence_integrity", commit="a" * 40,
                            evidence_class="E1", title=title, run_id="ivva-run-made-up", verified="made-up")
    for by in ("coe_quality", "cascade_ceo"):
        with pytest.raises(PermissionError, match="never closes it"):
            q.correct_defect(d["id"], "made-up", by)
        with pytest.raises(PermissionError, match="never closes it"):
            q.dispose_defect(d["id"], "not_reproducible", "made-up", by, True)
    assert q.correct_defect(d["id"], "made-up: rendered again", "owner")["status"] == "corrected"
    with pytest.raises(PermissionError, match="IVVA re-verifies it"):
        q.reverify_defect(d["id"], {"coverage": 1.0})
    r = client.post(f"/api/v1/vbs/qms/defects/{d['id']}/reverify", headers=W["H"]["adm"], json={"coverage": 1.0})
    assert r.status_code == 403 and "IVVA re-verifies it" in r.text, r.text[:200]
    _ivva_run(P, "assurance_graph", [], n=2)
    assert q.reverify_defect(d["id"], {"coverage": 1.0})["defect"]["status"] == "closed"
    assert W["spy"] == []


def _uses(seat):
    from agentic_core.api import swarm
    from agentic_core.org import role_duties
    return role_duties.recurring(next(s for s in swarm.catalogue() if s["seat_id"] == seat))[0]["uses"]


def test_g145_fu3154_a_findings_row_is_never_closed_in_a_roles_name(tmp_path):
    import os
    import subprocess
    root = tmp_path / "docs"
    root.mkdir()
    for n in ("FOLLOWUPS.json", "FABLE_DELIVERY_PROMPT.md", "WORKSTATION_IDBO_LIVING_PLAN.md"):
        (root / n).write_bytes((ROOT / "docs" / n).read_bytes())
    doc = json.loads((root / "FOLLOWUPS.json").read_text(encoding="utf-8"))
    r = next(x for x in doc["items"] if x["status"] == "open")
    r["why"] = "made-up ivva-key:0123456789abcdef"
    (root / "FOLLOWUPS.json").write_text(json.dumps(doc), encoding="utf-8")
    env = {**os.environ, "WORKSTATION_FOLLOWUPS_ROOT": str(tmp_path)}
    out = subprocess.run([sys.executable, str(ROOT / "scripts" / "followups.py"), "close", r["id"], "--by", "coe_quality"],
                         cwd=str(ROOT), env=env, capture_output=True, text=True, timeout=180)
    assert out.returncode != 0 and "never closes it" in out.stdout + out.stderr, (out.stdout + out.stderr)[-400:]
    assert json.loads((root / "FOLLOWUPS.json").read_text(encoding="utf-8")) == doc


# ══ P18.6: IVVA's reader; the scorecard; a proposal is a commission; a cadence and a mandate a person decides ══════════
def _decided(client, H, vid, seat, notes):
    """Made-up notes of one seat, each run and checked by a person: notes is a list of met or not."""
    from test_g135_every_role_does_its_duty import _run_all as run
    from agentic_core.organism import jobs
    out = []
    for i, met in enumerate(notes):
        a = _got(client.post(f"/api/v1/org/{vid}/assignments", headers=H, json={
            "objective": f"a made-up note {seat} {i} {len(out)}", "responsible_seat": seat, "expected_output": "a short note",
            "acceptance_criterion": "names the month", "review_seat": "owner", "owner_word": "Draft it (made up)"}))
        _got(client.post(f"/api/v1/org/{vid}/assignments/{a['assignment_id']}/run", headers=H, json={
            "act": "draft", "uses": _uses(seat), "budget_tokens": 8000}))
        run(jobs)
        _check(client, H, vid, a["assignment_id"], met, "made-up: fine" if met else REASON)
        out.append(a)
    return out


def test_g145_fu3175_an_outcome_is_independently_verified_only_by_a_sealed_record_naming_its_commission(
        client, scene, monkeypatch, tmp_path):
    from agentic_core.ivva import agency, worker
    from agentic_core.org import learning
    W, jobs = scene
    monkeypatch.setattr(agency, "store_path", lambda: tmp_path / "ivva_runs.json")
    vid, own = _entity(client, W)
    a = _decided(client, own, vid, "cascade_cpo", [True])[0]
    cid = a["commission_id"]
    assert learning.independent(cid) == {"verified": False, "said": learning.NOT_VERIFIED, "basis": learning.IVVA_NONE}
    #  the ingest keeps the commission a sealed record names, and refuses a name that is no commission's id
    #  CHANGED ON PURPOSE (joined with G120, P18.13): an E4 return points at the audit's own reproduction record (made up here)
    from agentic_core.ivva import checks as C
    import test_g120_audit_evidence as g120
    g120.trust(monkeypatch)
    g120.audit_records(tmp_path / "tree")
    monkeypatch.setattr(C, "ROOT", tmp_path / "tree")
    monkeypatch.setattr(worker, "returns_dir", lambda: tmp_path)

    def seal(**k):
        raw = json.dumps({"record_kind": "reproduction", "class": "E4", "commit": "b" * 40,
                          "pointer": "docs/assurance/reproductions/g45_made_up.json#governance-1", **k}).encode()
        d = hashlib.sha256(raw).hexdigest()
        (tmp_path / f"{d}.json").write_bytes(raw)
        return d
    with pytest.raises(worker.R.RequestRefused, match="commission by its id"):
        worker.ingest(seal(commission="made-up"))
    got = worker.ingest(seal(commission=cid))
    assert got["commission"] == cid
    low = {**got, "class": "E1"}
    agency._write(lambda rows: rows.append({"id": "ivva-run-low", "kind": "ingest", "state": "ingested", "ingested": low}))
    assert learning.independent(cid)["verified"] is False                              # below E2
    #  an entity's own IVVA is not independent of it, and a refused ingest counts for nothing
    agency._write(lambda rows: rows.extend([
        {"id": "ivva-run-own", "kind": "ingest", "state": "ingested", "scope": vid, "ingested": got},
        {"id": "ivva-run-no", "kind": "ingest", "state": "refused", "ingested": got}]))
    assert learning.independent(cid)["verified"] is False
    agency._write(lambda rows: rows.append({"id": "ivva-run-ok", "kind": "ingest", "state": "ingested", "ingested": got}))
    seen = learning.independent(cid)
    assert seen["verified"] is True and seen["evidence"][0]["sha256"] == got["digest"]
    card = next(r for r in learning.scorecard(vid)["seats"] if r["seat_id"] == "cascade_cpo")
    assert card["independently_verified"] == 1 and card["not_independently_verified"] == 0


def test_g145_fu3175_a_cadence_and_a_mandate_are_proposed_and_only_a_person_decides_them(client, scene, monkeypatch):
    from agentic_core.api import change_control as cca, commissions as cm
    from agentic_core.org import design, observations as obs, role_duties, role_run, role_terms
    W, jobs = scene
    vid, own = _entity(client, W)
    _decided(client, own, vid, "cascade_cpo", [True, True, True])
    _decided(client, own, vid, "cascade_coo", [False, True, False, True])
    monkeypatch.setattr(obs, "_entities", lambda: [vid])
    out = json.loads(obs.scheduled())
    props = {(p["seat_id"], p["propose"]): p for p in design.current(_vsb(vid))["proposals"]
             if p.get("source") == "role_observation"}
    assert set(props) == {("cascade_cpo", "cadence:monthly"), ("cascade_coo", "mandate")}, out
    assert role_terms.now(vid) == {"cadence": {}, "mandate": {}}                       # nothing applied itself
    #  each is a commission of its scope, for a person to decide; nothing works on it
    for p in props.values():
        c = cm.read_all()["commissions"][p["commission_id"]]
        assert c["scope"] == vid and c["state"] == "proposed" and c["kind"] == "organisation"
        assert c["source"] == {"kind": "organisation_observation", "ref": {"entity": vid, "proposal": p["proposal_id"]}}
    #  the owner's page shows them with the record each needs; the scorecard counts the work and names no person
    page = _got(client.get(f"/api/v1/org/{vid}/duties", headers=own))
    assert {p["proposal_id"] for p in page["proposals"]} >= {p["proposal_id"] for p in props.values()}
    card = {r["seat_id"]: r for r in page["scorecard"]["seats"]}
    assert (card["cascade_coo"]["returned"], card["cascade_coo"]["accepted"]) == (2, 2)
    assert W["N"]["ann_id"] not in json.dumps(page["scorecard"]) and REASON not in json.dumps(page["scorecard"])
    #  the cadence: no record, a machine's approval, another period, a key - refused; a person's record applies it once
    cad = props[("cascade_cpo", "cadence:monthly")]
    url = f"/api/v1/org/{vid}/design/roles/cascade_cpo"
    body = {"to": "cadence", "typed": "cascade_cpo", "value": "monthly", "duty_key": cad["duty_key"], "reason": "made-up",
            "proposal_id": cad["proposal_id"]}
    name = "organisation_design:cascade_cpo:cadence:monthly"
    for cid in (None, _cca(vid, name, source="model_decision_marker"), _cca(vid, name, source="made_up_source"),
                _cca(vid, name.replace("monthly", "daily"))):
        assert client.post(url, headers=own, json={**body, "cca_id": cid}).status_code == 409, cid
    ok = _cca(vid, name)
    assert client.post(url, headers=_issued_key(W["N"]["ann"]), json={**body, "cca_id": ok}).status_code == 403
    assert client.post(url, headers=own, json={**body, "cca_id": ok, "typed": "cascade_cp"}).status_code == 422
    assert role_terms.now(vid)["cadence"] == {}
    _got(client.post(url, headers=own, json={**body, "cca_id": ok}))
    assert role_terms.now(vid)["cadence"] == {cad["duty_key"]: "monthly"} and role_terms.now(P)["cadence"] == {}
    from agentic_core.org import comms
    row = next(r for r in role_duties.due(_vsb(vid), comms.Here(vid)) if r["duty_key"] == cad["duty_key"])
    assert row["every"] == "monthly" and row["period"] == role_duties.period("monthly")
    assert cm.read_all()["commissions"][cad["commission_id"]]["state"] == "authorised"
    r = client.post(url, headers=own, json={**body, "cca_id": ok})     # it is monthly already
    assert r.status_code == 422 and "not the one it has now" in r.text
    r = client.post(url, headers=own, json={**body, "value": "daily", "cca_id": ok})    # nor another period on that record
    assert r.status_code == 409, r.text[:200]
    #  the mandate: the record a person approved states the wording; it is material, and widens nothing the seat may do
    man = props[("cascade_coo", "mandate")]
    words = "Watches the shop's open orders each week and says which are late (made up)."
    mid = _cca(vid, "organisation_design:cascade_coo:mandate")
    mbody = {"to": "mandate", "typed": "cascade_coo", "value": words, "reason": "made-up", "cca_id": mid,
             "proposal_id": man["proposal_id"]}
    murl = f"/api/v1/org/{vid}/design/roles/cascade_coo"
    r = client.post(murl, headers=own, json=mbody)
    assert r.status_code == 422 and "word for word" in r.text
    rec = cca._load_change(mid)
    rec["description"] = f"made-up: {words}"
    cca._save_change(rec)
    before = role_run.bounds(_vsb(vid), "cascade_coo")
    _got(client.post(murl, headers=own, json=mbody))
    after = role_run.bounds(_vsb(vid), "cascade_coo")
    assert before["authority"] == after["authority"] and before["digest"] == after["digest"]
    text, _c = role_run.composition("cascade_coo", _uses("cascade_coo"), {}, role_terms.now(vid)["mandate"]["cascade_coo"])
    assert words in text
    role = _got(client.get(f"/api/v1/org/{vid}/roles/cascade_coo", headers=own))
    assert role["terms"]["mandate"] == words and role["scorecard"]["row"]["returned"] == 2


def test_g145_fu3175_the_morning_brief_says_workstations_own_loops_and_no_entitys(client, scene, monkeypatch):
    from agentic_core.ops import brief
    from agentic_core.org import design
    W, jobs = scene
    vid, own = _entity(client, W)
    _beat(jobs, DUTIES_ON)
    day = "2026-12-25"
    s = brief.build(day)["sections"]["waiting_for_owner"]
    assert not [x for x in s["lines"] if x.get("record_kind", "").startswith("org_")], s   # nothing waits: nothing said
    monkeypatch.setattr("builtins.input", lambda *_a: "make")
    from agentic_core.auth import entity_service as es
    es.main(["make", P])
    _decided(client, W["H"]["adm"], P, "cascade_cpo", [False, False, False])
    from agentic_core.org import platform_org as PO
    assert [p["propose"] for p in PO.propose()] == ["latent"]
    got = brief.build(day)["sections"]["waiting_for_owner"]["lines"]
    lines = [x for x in got if x.get("record_kind", "").startswith("org_")]
    pid = PO.proposals()[-1]["proposal_id"]
    assert {x["record_id"] for x in lines} == {P, pid} and any("3 sent back" in x["text"] for x in lines)
    assert vid not in json.dumps(got) and W["N"]["adm_id"] not in json.dumps(got) and REASON not in json.dumps(got)
    #  a line whose record is gone is refused and its text not kept
    monkeypatch.setattr(PO, "proposals", lambda: [])
    assert brief._checked(next(x for x in lines if x["record_id"] == pid))["refused"] == brief.NOT_FOUND
    assert design.current(_vsb(vid))["history"] == []


# ══ P18.7, P18.6: Workstation's roster moves as an entity's roles do; the design act reads the typed id ════════════════
def test_g145_fu3217_fu3256_workstations_roster_takes_the_three_states_and_its_loop_proposes_each(
        client, scene, monkeypatch):
    from agentic_core.api import people
    from agentic_core.org import platform_org as PO, role_run
    W, jobs = scene
    adm = W["H"]["adm"]

    def state(s):
        return next(x["state"] for x in people.platform_roster_seats() if x["seat_id"] == s)

    def move(seat, op, cid, H=adm, **k):
        return client.post(f"/api/v1/org/platform/roster/{seat}", headers=H, json={"op": op, "typed": seat, "cca_id": cid, **k})
    #  a latent seat offers its activation, and takes it only on a ratified record, from a person
    seat = "cascade_chro"
    assert state(seat) == "L" and role_run.role_state(PO.record(), seat)["state"] == "latent"
    acts = {a["act"]: a for a in _got(client.get(f"/api/v1/org/platform/roles/{seat}", headers=adm))["acts"]}
    assert set(acts) == {"active", "pooled", "retire"} and acts["active"]["names"] == f"platform_roster:{seat}:active"
    ok = _roster_record([f"platform_roster:{seat}:active"])
    assert move(seat, "active", _roster_record([f"platform_roster:{seat}:active"], ratified=False)).status_code == 409
    assert move(seat, "active", ok, H=_issued_key("admin")).status_code == 403
    assert move(seat, "active", ok, H=W["H"]["ann"]).status_code == 404
    assert state(seat) == "L"
    _got(move(seat, "active", ok))
    assert state(seat) == "A" and role_run.role_state(PO.record(), seat)["state"] == "active"
    row = next(r for r in _got(client.get(f"/api/v1/org/{P}/duties", headers=adm))["duties"] if r["seat_id"] == seat)
    assert row["state"] == "due"                                      # it does its duty now
    #  IVVA's seats and the Board's take no move, whatever the record; a role with nothing executable is not activated
    for fixed in ("ivva_slice_assessor", "dir_finance"):
        r = move(fixed, "latent", _roster_record([f"platform_roster:{fixed}:latent"]))
        assert r.status_code == 409 and "IVVA's are not moved" in r.text, r.text[:200]
    with monkeypatch.context() as m:
        m.setattr(role_run, "executable", lambda s, c=None: [])
        r = move("coe_people_operations", "active", _roster_record(["platform_roster:coe_people_operations:active"]))
        assert r.status_code == 409 and "nothing executable" in r.text
    #  pooled: with the seat that holds it, one whose duties do not stay apart; its pool admits its work
    from agentic_core.api import swarm
    s0 = next(s for s in swarm.catalogue() if s.get("segregated_from") and s["tier"] == "csuite")
    r = move(seat, "pooled", _roster_record([f"platform_roster:{seat}:pooled"]))
    assert r.status_code == 409                                        # held with no one
    _got(move(seat, "pooled", _roster_record([f"platform_roster:{seat}:pooled"]), holder="cascade_coo"))
    st = role_run.role_state(PO.record(), seat)
    assert st["state"] == "pooled" and st["held_by"] == "cascade_coo" and seat in st["pool"]
    assert role_run.refusal(PO.record(), seat, "draft", _uses(seat), 100) is None
    apart = next(x for x in s0["segregated_from"] if x in {s["seat_id"] for s in swarm.catalogue()
                                                           if s["tier"] not in people.ROSTER_FIXED_TIERS})
    r = move(s0["seat_id"], "pooled", _roster_record([f"platform_roster:{s0['seat_id']}:pooled"]), holder=apart)
    assert r.status_code == 409, r.text[:200]

    #  THE LOOP: a pooled seat with a clean record is proposed active, one mostly sent back latent - and nothing applies
    monkeypatch.setattr("builtins.input", lambda *_a: "make")
    from agentic_core.auth import entity_service as es
    es.main(["make", P])
    _decided(client, adm, P, seat, [True, True, True])
    _decided(client, adm, P, "cascade_cpo", [False, False, True])
    filed = {p["seat_id"]: p for p in PO.propose()}
    assert {s: p["propose"] for s, p in filed.items()} == {seat: "active", "cascade_cpo": "latent"}
    assert state(seat) == "P" and state("cascade_cpo") == "A"
    #  applied from the page: the proposal's own move, on its ratified record, once
    p = filed["cascade_cpo"]
    cid = _roster_record([p["needs"]["names"]])
    assert move("cascade_cpo", "retire", cid, proposal_id=p["proposal_id"]).status_code == 409
    assert move(seat, "latent", cid, proposal_id=p["proposal_id"]).status_code == 409
    _got(move("cascade_cpo", "latent", cid, proposal_id=p["proposal_id"]))
    assert state("cascade_cpo") == "L" and not [x for x in PO.proposals() if x["proposal_id"] == p["proposal_id"]
                                                and x["state"] == "proposed"]
    from agentic_core.api import commissions as cm
    assert cm.read_all()["commissions"][p["commission_id"]]["state"] == "authorised"


def test_g145_fu3217_the_server_reads_the_typed_id_on_the_design_act(client, scene):
    from agentic_core.org import design
    W, _jobs = scene
    vid, own = _entity(client, W)
    seat = next(r["seat_id"] for r in design.current(_vsb(vid))["roles"] if r["state"] == "active" and r["tier"] == "coe")
    url = f"/api/v1/org/{vid}/design/roles/{seat}"
    body = {"to": "latent", "reason": "made-up"}
    assert client.post(url, headers=own, json=body).status_code == 422
    for typed in ("", "cascade_ceo", seat.upper()):
        r = client.post(url, headers=own, json={**body, "typed": typed})
        assert r.status_code == 422 and "Type the seat" in r.text, r.text[:200]
    assert design.current(_vsb(vid))["history"] == []
    _got(client.post(url, headers=own, json={**body, "typed": seat}))
    assert design.current(_vsb(vid))["history"][-1]["to"] == "latent"


def test_g145_fu3255_workstations_organisation_at_work_answers_its_administrator_and_nothing_applies_itself(client, scene):
    from agentic_core.ivva import agency
    W, jobs = scene
    adm = W["H"]["adm"]
    page = _got(client.get(f"/api/v1/org/{P}/duties", headers=adm))
    assert {"duties", "switch", "standing_order", "scorecard", "ivva_findings", "proposals"} <= set(page)
    assert page["standing_order"]["standing"] is False and page["switch"]["on"] is False
    for who in ("ann", "bo", "q"):
        assert client.get(f"/api/v1/org/{P}/duties", headers=W["H"][who]).status_code == 404
        assert _order(client, W["H"][who], P).status_code == 404
    #  the role's page of Workstation's own reads its duties and its runs (it said it kept none)
    role = _got(client.get(f"/api/v1/org/{P}/roles/cascade_cpo", headers=adm))
    assert role["duties"]["rows"][0]["state"] == "due" and role["scorecard"]["said"]
    #  the page's source: it posts only to the organisation's own acts, none of which is IVVA's
    src = (ROOT / "apps/workstation-superapp/src/components/org/OrganisationAtWork.tsx").read_text(encoding="utf-8")
    assert "/api/v1/ivva" not in src and "/ivva/" not in src
    runs = agency.store_path()
    before = runs.read_bytes() if runs.exists() else None
    _got(_order(client, adm, P, days=3))
    _beat(jobs, DUTIES_ON)                                             # no service identity: opened by nothing, said
    assert not any(a.get("run") for a in _duty_rows(P).values())
    assert (runs.read_bytes() if runs.exists() else None) == before


# review 1: the order's file edited, and the duties' switch turned off after the work was opened
def test_g145_review1_an_order_edited_on_disk_opens_nothing_and_the_duties_switch_holds_its_work(
        client, scene, monkeypatch):
    import datetime
    from agentic_core.auth import core
    from agentic_core.interop import witness
    from agentic_core.org import ivva_findings as IF, standing_order as SO
    W, jobs = scene
    monkeypatch.setattr(SO, "_path", lambda v: W["tmp"] / "org" / v / "standing_order.json")
    vid, own = _entity(client, W)
    _got(_order(client, own, vid, days=5))
    raw = SO._path(vid).read_text(encoding="utf-8")
    assert SO.live(vid) is not None

    def live_with(where=vid, seal=False, **k):
        d = json.loads(raw)
        o = d["orders"][-1]
        o.update(k)
        if seal:
            o["seal"] = SO._seal(where, o)
        SO._path(where).parent.mkdir(parents=True, exist_ok=True)
        #  CHANGED ON PURPOSE (G164): the store takes FU-3074's witness, so an edit at the same revision is refused before
        #  the seal is read; the seal alone is measured here, as after a restart with no witness folder
        witness._SEEN.clear()
        SO._path(where).write_text(json.dumps(d), encoding="utf-8")
        return SO.live(where) is not None
    assert live_with()
    later = (datetime.date.today() + datetime.timedelta(days=30)).isoformat()
    #  a later date, another duty, no date, no seal, another organisation of the same owner: none stands
    assert not live_with(until=later) and not live_with(terms={**SO.terms(), "made-up#0": "0" * 64})
    assert not live_with(until="zzz", seal=True) and not live_with(at="2026-01-01T00:00:00Z")
    assert not live_with(where=_establish(client, SHOP, own))
    with monkeypatch.context() as m:
        m.setattr(core, "is_child_account", lambda u: isinstance(u, dict) and u.get("user_id") == W["N"]["ann_id"])
        assert not live_with()
    #  past MAX_DAYS from today even with a good seal
    assert live_with(until=later, seal=True) and not live_with(until="2999-01-01", seal=True)
    #  a withdrawn order made to read as given
    witness._SEEN.clear()
    SO._path(vid).write_text(raw, encoding="utf-8")
    _got(_order(client, own, vid, given=False))
    raw = SO._path(vid).read_text(encoding="utf-8")
    assert not live_with(state="given") and not live_with(state="given", withdrawn_at=None)
    witness._SEEN.clear()
    SO._path(vid).write_text(raw, encoding="utf-8")
    #  opened on the order, then the duties' switch off: held unclaimed, with the other switch on; claimed once both are
    _got(_order(client, own, vid, days=5))
    _beat(jobs, DUTIES_ON)
    assert any(a.get("run") for a in _duty_rows(vid).values())
    assert jobs.claim(["entity.commission"], switch_on=lambda s: s == "auto_entity_commission") is None
    assert jobs.claim(["entity.commission"], switch_on=ON) is not None
    #  a role's name in another spelling is still the role's
    assert all(IF.closing_refusal(n) == IF.CLOSE_REFUSED for n in ("coe_quality", "COE Quality", "coe-quality"))
    assert IF.closing_refusal("W3521") is None
