"""G130 (P18.18) - EACH ENTITY'S OWN IVVA: its seat-set's jobs on its own records, E0-E3, holds, what may apply, review
requests for its owner (agentic_core/ivva/entity_ivva.py; rows FU-3232..FU-3239, placeholders).

FU-3232 the seat-set from G109's designer, latent until the entity has records, started only by its owner; its job runs
        as THAT entity's ivva identity, on its own records only (another entity's record in scope is refused).
FU-3233 its evidence E0-E3 only, labelled: a check green on its plant is E1, never E2; nothing recorded at E4.
FU-3234 its holds by construction. FU-3235 what MAY apply, never the platform's status (a row resolved for the platform
        leaves the entity's view unchanged). FU-3236 review requests prepared for its owner, nothing sent; sent,
        answered and recorded its owner's acts only (an AI seat writing "sent" is refused); no personal data, no DPIA
        request. FU-3237 the card for its owner. FU-3238 its switch: off; set only by its owner in person.
        FU-3239 the registers.

Made-up records only, in this test's own folders; sign-in set by monkeypatch in this process only. Nothing connects
outward, decides, releases a hold or deletes an entity. Blinds: S/plan/G130.blinds.md.
"""
from __future__ import annotations

import asyncio
import copy
import json
import pathlib
import sys
import uuid

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "integration_tests"))

from test_mvp_spine import client  # noqa: E402,F401
from test_g17_org import _done, _got, _world  # noqa: E402

ON = {"switch_on": lambda s: True}


def _ent_world(client, monkeypatch, tmp_path, tag):
    from agentic_core.ivva import agency, worker  # noqa: F401 - the Owner's worker registers the runners
    from agentic_core.organism import jobs
    W = _world(client, monkeypatch, tmp_path, tag)
    monkeypatch.setattr(jobs, "jobs_dir", lambda: tmp_path / f"{tag}_jobs")
    monkeypatch.setattr(agency, "store_path", lambda: tmp_path / "ivva" / "runs.json")
    return W, jobs


def _save(vid, **fields):
    from agentic_core.api import vsb as _vsb
    ent = _vsb._load_vsb(vid)
    ent.update(fields)
    _vsb._save_vsb(ent)
    return ent


def _confirm(vid, arch="appointments"):
    return _save(vid, app_archetype={"value": arch, "by": "the entity's owner", "at": "2026-12-25T00:00:00Z",
                                     "by_person": True})


def _other(W, monkeypatch):
    """A second entity of another person (R), with its own ivva identity."""
    from agentic_core.api import board as _board
    from agentic_core.api import vsb as _vsb
    from agentic_core.auth import entity_service as es
    vid = "vsb-" + uuid.uuid4().hex[:10]
    _vsb._save_vsb({"vsb_id": vid, "name": "G130 other", "owner_id": W["N"]["r"],
                    "board": _board.board_for_owner(W["N"]["r"], "a made-up bakery")})
    W["paths"] += (_vsb._vsb_path(vid),)
    acct, why = es.make(vid, es.IVVA_KIND, "a made-up owner")
    assert acct is not None, why
    return vid, acct


def _start(client, H, vid, check, code=200):
    r = client.post(f"/api/v1/org/{vid}/ivva/start", headers=H, json={"check": check})
    assert r.status_code == code, (code, r.status_code, r.text[:400])
    return r.json()


def _claim_run(jobs):
    j = jobs.claim(jobs.IVVA_KINDS, **ON)
    assert j is not None, "the owner's start was not claimed with the switch on"
    asyncio.run(jobs.run(j))
    return jobs.fold(jobs.read_rows())[j["id"]]


def _ready(client, W):
    H, ea = W["H"], W["ea"]
    _confirm(ea)
    _got(client.post(f"/api/v1/org/{ea}/service-identity", headers=H["ann"], json={"kind": "ivva", "typed": ea}))


# ══ FU-3232, FU-3238: started by its owner only; as its own ivva identity; its own records only ════════════════════
def test_g130_fu3232_the_owner_starts_it_and_it_reads_only_its_own_records(client, monkeypatch, tmp_path):
    from agentic_core.assurance import entity as AE
    from agentic_core.auth import entity_service as es
    from agentic_core.ivva import agency as A
    from agentic_core.ivva import entity_ivva as E
    W, jobs = _ent_world(client, monkeypatch, tmp_path, "g130a")
    H, ea = W["H"], W["ea"]
    try:
        assert AE.valid_id(ea)
        #  latent until it has records: its seat-set is the designer's proportionate one, and no run starts
        card = _got(client.get(f"/api/v1/org/{ea}/ivva", headers=H["ann"]))
        ss = card["seat_set"]
        assert ss["state"].startswith("latent") and not ss["records"], ss
        assert "ivva_evidence_integrity" in ss["seat_ids"] and "ivva_release_readiness" in ss["seat_ids"]
        assert "ivva_regulatory_analyst" not in ss["seat_ids"], "a seat its record does not call for is in its set"
        assert card["switch"]["on"] is False and "E4" in card["verified"]
        r = _start(client, H["ann"], ea, "entity_holds", 409)
        assert "latent" in r["detail"]
        _confirm(ea)
        assert _start(client, H["ann"], ea, "entity_holds", 409)["detail"].startswith("The entity has no live ivva")
        _got(client.post(f"/api/v1/org/{ea}/service-identity", headers=H["ann"], json={"kind": "ivva", "typed": ea}))
        #  nobody but its owner: another person, another entity's owner, an administrator - as for no entity
        none = "vsb-" + "0" * 10
        for who in ("bo", "q", "r", "adm"):
            a = client.post(f"/api/v1/org/{ea}/ivva/start", headers=H[who], json={"check": "entity_holds"})
            b = client.post(f"/api/v1/org/{none}/ivva/start", headers=H[who], json={"check": "entity_holds"})
            assert a.status_code == b.status_code == 404 and a.json() == b.json(), (who, a.text[:200])
            assert client.get(f"/api/v1/org/{ea}/ivva", headers=H[who]).status_code == 404
        #  a machine at the owner's door (a job running as a service identity) is refused
        acct = es.live(ea, es.IVVA_KIND)
        with es.running_as(acct), pytest.raises(E.Refused) as ex:
            E.start(ea, {"username": W["N"]["ann"], "user_id": W["N"]["ann_id"]}, {"check": "entity_holds"})
        assert ex.value.status == 403
        assert _start(client, H["ann"], ea, "entity_regulatory_nothing", 422)
        assert "not in this entity's proportionate" in _start(client, H["ann"], ea, "entity_may_apply", 409)["detail"]
        assert not E.entity_runs(ea), "a refused start wrote a run"
        #  the owner's start: queued, claimed, run AS this entity's own ivva identity
        seen = []
        real = E.ENTITY_CHECKS["entity_holds"]["run"]
        monkeypatch.setitem(E.ENTITY_CHECKS["entity_holds"], "run",
                            lambda v: (seen.append((es.acting() or {}).get("scope")), real(v))[1])
        started = _start(client, H["ann"], ea, "entity_holds")
        done = _claim_run(jobs)
        assert done["state"] == "done", done
        run = A.run_of(started["run"]["id"])
        assert run["state"] == "ran" and run["class"] in ("E1", "E2") and run["found"] == 0, run
        assert seen and set(seen) == {ea}, seen
        assert any(e.get("kind") == "own_check" and e.get("of") == ea for e in AE.evidence(ea))
        #  a job naming another entity's ivva identity, or the platform's scope, or no owner's run, runs nothing
        ef, other = _other(W, monkeypatch)
        rid = _start(client, H["ann"], ea, "entity_holds")["run"]["id"]
        job = next(j for j in jobs.fold(jobs.read_rows()).values() if j.get("payload", {}).get("run") == rid)
        for bad in ({**job["payload"], "as": other["user_id"]}, {**job["payload"], "vsb_id": ef},
                    {**job["payload"], "vsb_id": es.PLATFORM}, {**job["payload"], "run": "ivva-run-000000000000"},
                    {**job["payload"], "started_by": W["N"]["r_id"]}):
            why, _a = E.job_refusal({**job, "payload": bad})
            assert why and why.startswith("refused"), bad
        assert E.job_refusal(job)[0] is None
        #  ANOTHER ENTITY'S RECORD IN SCOPE IS REFUSED: nothing runs, nothing is recorded
        before = len(AE.evidence(ea))
        own = AE.evidence
        monkeypatch.setattr(AE, "evidence", lambda v: own(v) + [{"kind": "own_check", "class": "E1", "of": ef}])
        _claim_run(jobs)
        monkeypatch.setattr(AE, "evidence", own)
        r2 = A.run_of(rid)
        assert r2["state"] == "refused" and r2["said"] == E.SCOPE_REFUSED, r2
        assert len(AE.evidence(ea)) == before and not AE.evidence(ef)[1:], "a refused run recorded evidence"
    finally:
        _done(W)


# ══ FU-3233: E0-E3 only; green on a plant is E1, never E2 ═════════════════════════════════════════════════════════
def test_g130_fu3233_a_check_green_on_its_plant_is_e1_and_nothing_is_e4(client, monkeypatch, tmp_path):
    from agentic_core.assurance import entity as AE
    from agentic_core.ivva import agency as A
    from agentic_core.ivva import entity_ivva as E
    W, jobs = _ent_world(client, monkeypatch, tmp_path, "g130b")
    H, ea = W["H"], W["ea"]
    try:
        _ready(client, W)
        rid = _start(client, H["ann"], ea, "entity_evidence_integrity")["run"]["id"]
        _claim_run(jobs)
        r = A.run_of(rid)
        assert r["class"] == "E2" and r["plant"] == "red" and r["label"] == E.LABELS["E2"], r
        #  a plant that plants nothing: the check stays green on it, so E1 - never E2
        monkeypatch.setitem(E.ENTITY_CHECKS["entity_evidence_integrity"], "plant", lambda v: copy.deepcopy(v))
        rid = _start(client, H["ann"], ea, "entity_evidence_integrity")["run"]["id"]
        _claim_run(jobs)
        r = A.run_of(rid)
        assert r["class"] == "E1" and r["plant"] == "green", r
        assert E.grade(False) == "E1" and E.grade(True) == "E2"
        #  never E4 or above: refused here and by the entity's store; every kept entry is E0-E3
        for cls in ("E4", "E5", "E7"):
            with pytest.raises(E.Refused):
                E.record_evidence(ea, cls, "a made-up claim")
        assert all(e.get("class") in E.OWN_CLASSES for e in AE.evidence(ea))
        assert set(E.LABELS) == set(E.OWN_CLASSES)
        card = _got(client.get(f"/api/v1/org/{ea}/ivva", headers=H["ann"]))
        assert all(e["class"] in E.OWN_CLASSES for e in card["evidence"]) and "independent" in card["verified"]
        assert not any(c in json.dumps(card) for c in ('"E4"', '"E5"', '"E6"', '"E7"'))
    finally:
        _done(W)


# ══ FU-3234, FU-3235: holds by construction; what MAY apply, never the platform's status ═══════════════════════════
def test_g130_fu3235_what_may_apply_is_the_entitys_own_and_a_platform_row_resolved_changes_nothing(client, monkeypatch,
                                                                                                  tmp_path):
    from agentic_core.ivva import entity_ivva as E
    W, jobs = _ent_world(client, monkeypatch, tmp_path, "g130c")
    ea = W["ea"]
    try:
        ent = _confirm(ea)
        hb = {h["hold"]: h["said"] for h in E.holds_by_construction()}
        assert hb["payment"] == "not available" and hb["network"] == "connect-src 'none'"
        before = E.may_apply(ent)
        ids = {m["row"] for m in before["may_apply"]}
        assert {"uk-dp-dpia", "uk-consumer-terms"} <= ids, ids
        assert not ids & {"uk-osa-user-to-user", "uk-childrens-code", "uk-money-custody"}, ids
        text = json.dumps(before).lower()
        for word in ('"applies"', "exempt", "compliant", '"approved"'):
            assert word not in text, word
        assert all("status" not in m for m in before["may_apply"] + before["not_indicated"])
        #  a platform row resolved by a professional: the entity's view is exactly as it was
        reg = json.loads((ROOT / "docs" / "REGULATORY_APPLICABILITY.json").read_text(encoding="utf-8"))
        for r in reg["rows"]:
            r["status"] = "resolved-by-professional"
            r["note"] = "a made-up answer for the platform"
        real = E._doc
        monkeypatch.setattr(E, "_doc", lambda rel: copy.deepcopy(reg) if rel.endswith("APPLICABILITY.json")
                            else real(rel))
        assert E.may_apply(ent) == before
    finally:
        _done(W)


# ══ FU-3236: requests prepared for the owner; its acts only; nothing sent; no personal data, no DPIA ═══════════════
def test_g130_fu3236_requests_are_prepared_and_only_the_owner_records_them_sent(client, monkeypatch, tmp_path):
    from agentic_core.auth import entity_service as es
    from agentic_core.ivva import agency as A
    from agentic_core.ivva import entity_ivva as E
    W, jobs = _ent_world(client, monkeypatch, tmp_path, "g130d")
    H, ea = W["H"], W["ea"]
    try:
        _ready(client, W)
        #  the regulatory seat is in its set once its record states compliance (G109's designer, proportionate)
        real = E.seat_set
        monkeypatch.setattr(E, "seat_set", lambda ent: (lambda s: {**s, "seat_ids": s["seat_ids"] +
                                                                   ["ivva_regulatory_analyst"]})(real(ent)))
        rid = _start(client, H["ann"], ea, "entity_may_apply")["run"]["id"]
        _claim_run(jobs)
        run = A.run_of(rid)
        assert run["state"] == "ran" and run["requests"], run
        reqs = E.entity_runs(ea, E.REQUEST_KIND)
        assert reqs and all(r["state"] == "prepared" and r["heading"] == E.DRAFT_HEAD for r in reqs)
        assert any("uk-dp-dpia" in r["rows"] for r in reqs)
        assert not any(r["acts"] for r in reqs), "a prepared request carries an act"
        q = reqs[0]["id"]
        #  an AI seat (a job running as a service identity), a machine, another person: refused; nothing changes
        with es.running_as(es.live(ea, es.IVVA_KIND)), pytest.raises(E.Refused):
            E.request_act(ea, q, {"username": W["N"]["ann"], "user_id": W["N"]["ann_id"]}, {"state": "sent"})
        with pytest.raises(E.Refused):
            E.request_act(ea, q, es.live(ea, es.IVVA_KIND), {"state": "sent"})
        for who in ("bo", "r", "adm"):
            assert client.post(f"/api/v1/org/{ea}/ivva/requests/{q}", headers=H[who],
                               json={"state": "sent"}).status_code == 404
        assert all(r["state"] == "prepared" for r in E.entity_runs(ea, E.REQUEST_KIND))
        #  the owner's acts, in order
        assert client.post(f"/api/v1/org/{ea}/ivva/requests/{q}", headers=H["ann"],
                           json={"state": "answered", "digest": "a" * 64}).status_code == 409
        s = _got(client.post(f"/api/v1/org/{ea}/ivva/requests/{q}", headers=H["ann"], json={"state": "sent"}))
        assert s["request"]["state"] == "sent" and s["said"] == E.NOTHING_SENT
        assert client.post(f"/api/v1/org/{ea}/ivva/requests/{q}", headers=H["ann"],
                           json={"state": "answered"}).status_code == 422
        _got(client.post(f"/api/v1/org/{ea}/ivva/requests/{q}", headers=H["ann"],
                         json={"state": "answered", "digest": "b" * 64}))
        _got(client.post(f"/api/v1/org/{ea}/ivva/requests/{q}", headers=H["ann"], json={"state": "recorded"}))
        acts = next(r for r in E.entity_runs(ea, E.REQUEST_KIND) if r["id"] == q)["acts"]
        assert [a["state"] for a in acts] == ["sent", "answered", "recorded"]
        assert all(a["by"]["account"] == W["N"]["ann_id"] for a in acts)
        #  no personal data in its record: no DPIA request
        ent = _confirm(ea, "general")
        listed = E.may_apply(ent)
        assert "uk-dp-dpia" not in {m["row"] for m in listed["may_apply"]}
        made = E.prepare_requests(ea, listed, "ivva-run-000000000000", "E1")
        assert not any("uk-dp-dpia" in r["rows"] for r in E.entity_runs(ea, E.REQUEST_KIND) if r["id"] in made)
        #  no name, email, address or model id in what it prepares
        blob = json.dumps(E.entity_runs(ea, E.REQUEST_KIND))
        assert "@" not in blob and W["N"]["ann"] not in blob and "claude" not in blob.lower()
    finally:
        _done(W)


# ══ FU-3238: its switch is off, and only its owner, in person, sets it ═══════════════════════════════════════════
def test_g130_fu3238_no_schedule_unless_its_owner_sets_its_switch(client, monkeypatch, tmp_path):
    from agentic_core.api import vsb as _vsb
    from agentic_core.ivva import entity_ivva as E
    W, jobs = _ent_world(client, monkeypatch, tmp_path, "g130e")
    H, ea = W["H"], W["ea"]
    try:
        _ready(client, W)
        assert _got(client.post(f"/api/v1/org/{ea}/ivva/switch", headers=H["ann"],
                                json={"on": False, "typed": ea}))["switch"]["on"] is False
        _vsb._save_vsb(_vsb._load_vsb(ea))
        assert not E.entity_runs(ea), "a change filed a run with the switch off"
        for who in ("bo", "r", "adm"):
            assert client.post(f"/api/v1/org/{ea}/ivva/switch", headers=H[who],
                               json={"on": True, "typed": ea}).status_code == 404
        assert client.post(f"/api/v1/org/{ea}/ivva/switch", headers=H["ann"],
                           json={"on": True, "typed": "not-it"}).status_code == 422
        assert E.switch_state(ea)["on"] is False
        assert _got(client.post(f"/api/v1/org/{ea}/ivva/switch", headers=H["ann"],
                                json={"on": True, "typed": ea}))["switch"]["on"] is True
        _vsb._save_vsb(_vsb._load_vsb(ea))
        filed = E.entity_runs(ea)
        assert filed and {r["started_by"]["kind"] for r in filed} == {E.SWITCH_KIND}
        assert {r["check"] for r in filed} == {"entity_holds", "entity_evidence_integrity"}
        #  turned off by its owner: what a change filed runs nothing at its claim
        _got(client.post(f"/api/v1/org/{ea}/ivva/switch", headers=H["ann"], json={"on": False, "typed": ea}))
        assert jobs.claim(jobs.IVVA_KINDS, **ON) is None
    finally:
        _done(W)


# ══ FU-3232 (review 2): the seat-set is proportionate - measured on two records of different surface ═════════════
def test_g130_review2_two_entities_of_different_surface_get_different_seat_sets(client, monkeypatch, tmp_path):
    from agentic_core.ivva import entity_ivva as E
    W, _jobs = _ent_world(client, monkeypatch, tmp_path, "g130r2")
    try:
        offer = {"by_person": True, "text": "made-up"}
        plain = {"vsb_id": "vsb-" + uuid.uuid4().hex[:10], "domain": "food", "offer": offer,
                 "challenge": "We bake bread for the street."}
        wide = {"vsb_id": "vsb-" + uuid.uuid4().hex[:10], "domain": "care", "offer": offer,
                "challenge": "We are regulated and keep GDPR consent records. We sell an app as our products."}
        a, b = E.seat_set(plain), E.seat_set(wide)
        assert a["records"] and b["records"]
        assert set(a["seat_ids"]) < set(b["seat_ids"]), (a["seat_ids"], b["seat_ids"])
        assert set(b["seat_ids"]) - set(a["seat_ids"]) == set(a["not_in_set"]) & set(b["seat_ids"])
        #  what each may run follows its own set: the wider record's regulatory check is startable, the plain one's not
        assert E._startable(wide, "entity_may_apply")["seat"] in b["seat_ids"]
        with pytest.raises(E.Refused) as ex:
            E._startable(plain, "entity_may_apply")
        assert ex.value.status == 409 and "proportionate" in ex.value.detail
    finally:
        _done(W)


# ══ FU-3239: the registers ════════════════════════════════════════════════════════════════════════════════════════
def test_g130_fu3239_the_registers_name_it():
    from agentic_core.ivva import agency as A
    from agentic_core.organism import jobs
    assert jobs.JOB_KINDS["ivva.entity_check"]["switch"] == "auto_ivva" and "ivva.entity_check" in jobs.IVVA_KINDS
    assert "ivva.entity_check" in A.ALL_KINDS
    reg = json.loads((ROOT / "docs" / "FOLLOWUPS.json").read_text(encoding="utf-8"))
    mine = [r for r in reg["items"] if r.get("source", "").startswith("G130")]
    assert len(mine) == 8 and all(r["slot"] == "P18.18" for r in mine), [r["id"] for r in mine]
