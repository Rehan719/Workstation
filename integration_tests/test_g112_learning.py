"""G112 (P18.6, "The organisation learns: outcomes, role observations, growth re-reads, lessons kept"). Rows FU-3170
(each seat's run's outcome kept on its commission, with its evidence class; "not independently verified" unless IVVA
recorded E2 or above), FU-3171 (the AI CEO's role observations: counts by seat, never a person; proposals through
G109's re-read), FU-3172 (the growth re-read on the AI CEO's scheduled run: proposals only), FU-3173 (governed role
evolution: a proposal applied only by the owner's act with a person's Change Control decision) and FU-3174 (lessons
kept from a returned draft, read and cited by the seat's next run, never by another entity).

Made-up records only, in this test's own data root; sign-in is set by monkeypatch in this process only. Nothing
connects outward, decides, releases a hold, spends money or deletes an entity. No switch is flipped: the jobs' switch
is passed to claim() as a value, in this process only."""
from __future__ import annotations

import asyncio
import json
import pathlib
import sys
import types
import uuid

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "integration_tests"))

from test_mvp_spine import client, _no_person_metadata  # noqa: E402,F401
from test_g17_org import _done, _got  # noqa: E402
from test_g110a_roles_run import ON, SEAT, _assign, _design, _open, _w  # noqa: E402

REASON = "made-up: the note leaves out the month's third figure"


def _store(monkeypatch, tmp_path):
    from agentic_core.org import design
    p = tmp_path / "organisation_designs.json"
    monkeypatch.setattr(design, "_path", lambda: p)
    return p


def _run(client, W, jobs, n=""):
    a = _assign(client, W, n=n)
    _got(_open(client, W, a["assignment_id"]))
    done = asyncio.run(jobs.run(jobs.claim(["entity.commission"], **ON)))
    return a, done


def _check(client, W, aid, met, note):
    return _got(client.post(f"/api/v1/org/{W['ea']}/assignments/{aid}/check", headers=W["H"]["bo"],
                            json={"met": met, "note": note}))


def _outcomes(cid):
    from agentic_core.api import commissions as cm
    return cm.read_all()["commissions"][cid].get("run_outcomes") or []


def _cca(vid, names, source="admin_override", status="approved"):
    from agentic_core.api import change_control as cca
    cid = "CCA-" + uuid.uuid4().hex[:8].upper()
    cca._save_change({"cca_id": cid, "title": "made-up role change", "change_type": "vsb_evolution",
                      "impact_tier": "MEDIUM", "status": status, "description": "made-up", "vsb_id": vid,
                      "affected_systems": [names], "submitted_by": "made-up",
                      **({"decision_source": source} if source else {})})
    return cid


# ══ FU-3170: each outcome kept on its commission, against its seat, with its evidence class ═══════════════════════
def test_g112_fu3170_each_outcome_is_kept_against_its_seat_and_never_claimed_verified_without_evidence(
        client, monkeypatch, tmp_path):
    from agentic_core.api import commissions as cm
    from agentic_core.org import learning
    W, jobs = _w(client, monkeypatch, tmp_path, "g112a")
    ea, N = W["ea"], W["N"]
    try:
        a1, d1 = _run(client, W, jobs, "1")
        assert d1["ok"] and d1["job"]["state"] == "done", d1
        assert [o["kind"] for o in _outcomes(a1["commission_id"])] == ["delivered"]
        _check(client, W, a1["assignment_id"], False, REASON)
        a2, _ = _run(client, W, jobs, "2")
        shown = _check(client, W, a2["assignment_id"], True, "made-up: names the month and its figures")
        #  a run that fails while it runs is an outcome too, with its error
        a3 = _assign(client, W, n="3")
        _got(_open(client, W, a3["assignment_id"]))

        def boom(job):
            raise ValueError("made-up: the floor composed nothing")
        monkeypatch.setattr(cm, "run_entity_job", boom)
        d3 = asyncio.run(jobs.run(jobs.claim(["entity.commission"], **ON)))
        assert d3["job"]["state"] == "failed", d3
        kinds = {o["kind"] for c in (a1, a2, a3) for o in _outcomes(c["commission_id"])}
        assert kinds == set(learning.OUTCOME_KINDS), kinds
        rows = learning.outcomes(ea)
        assert {o["seat_id"] for o in rows} == {SEAT} and all(o["assignment_id"] for o in rows)
        ret = next(o for o in rows if o["kind"] == "returned")
        acc = next(o for o in rows if o["kind"] == "accepted")
        fail = next(o for o in rows if o["kind"] == "failed")
        assert ret["evidence_class"] == "E0" and acc["evidence_class"] == "E0" and "assertion" in acc["class_basis"]
        assert ret["evidence_level"] == "behaviour" and ret["lesson_id"].startswith("kr-")
        assert "floor composed nothing" in fail["error"]
        #  no person's account id or words on the commission's outcomes (the reason is the check's and the lesson's)
        blob = json.dumps([_outcomes(c["commission_id"]) for c in (a1, a2, a3)])
        for x in (N["bo_id"], N["ann"], REASON):
            assert x not in blob, x
        #  IVVA's evidence absent (G119a): every outcome reads "not independently verified", saying why
        assert all(o["independent"] == {"verified": False, "said": learning.NOT_VERIFIED,
                                        "basis": learning.IVVA_ABSENT} for o in rows)
        #  review 2: the reason names the reader and its row, and stays true once G119a (which builds no such reader) lands
        assert learning.IVVA_MODULE.replace(".", "/") + ".py" in learning.IVVA_ABSENT and "FU-3175" in learning.IVVA_ABSENT
        assert "has not landed" not in learning.IVVA_ABSENT
        assert [o["kind"] for o in shown["outcomes"]] == ["delivered", "accepted"]
        assert shown["outcomes"][-1]["independent"]["said"] == "not independently verified"
        #  a person's acceptance is never independent verification, nor is IVVA evidence below E2 or without a digest
        fake = types.ModuleType(learning.IVVA_MODULE)
        recs = {}
        fake.records_for = lambda kind, ref: recs.get(ref, [])
        monkeypatch.setitem(sys.modules, learning.IVVA_MODULE, fake)
        recs[a2["commission_id"]] = [{"id": "ev-1", "class": "E1", "sha256": "a" * 64},
                                     {"id": "ev-2", "class": "E2", "sha256": "not-a-digest"}]
        got = learning.independent(a2["commission_id"])
        assert got["verified"] is False and got["said"] == learning.NOT_VERIFIED and got["basis"] == learning.IVVA_NONE
        recs[a2["commission_id"]].append({"id": "ev-3", "class": "E2", "sha256": "b" * 64})
        got = learning.independent(a2["commission_id"])
        assert got["verified"] is True and got["evidence"] == [{"id": "ev-3", "class": "E2", "sha256": "b" * 64}]
        assert learning.independent(a1["commission_id"])["verified"] is False
        counts = learning.by_seat(ea)[SEAT]
        assert counts["accepted"] == 1 and counts["returned"] == 1 and counts["failed"] == 1
        assert counts["not_independently_verified"] == 1                    # the returned one; the accepted has E2
    finally:
        _done(W)


# ══ FU-3174: a lesson kept, read and cited by the seat's next run, never by another entity ═══════════════════════
def test_g112_fu3174_a_lesson_is_cited_by_the_next_run_and_never_read_by_another_entity(client, monkeypatch, tmp_path):
    from agentic_core.ai.native import native_engine
    from agentic_core.org import knowledge, role_run
    W, jobs = _w(client, monkeypatch, tmp_path, "g112b")
    ea, eb, N = W["ea"], W["eb"], W["N"]
    try:
        a1, _ = _run(client, W, jobs, "1")
        _check(client, W, a1["assignment_id"], False, REASON)
        les = [r for r in knowledge._read(ea)["records"] if r.get("kind") == "lesson"]
        assert len(les) == 1
        r = les[0]
        assert r["author"] == N["bo_id"] and r["scope"] == {"kind": "entity"} and knowledge.latest(r)["body"] == REASON
        assert r["lesson"]["seat_id"] == SEAT and r["lesson"]["assignment_id"] == a1["assignment_id"]
        assert r["lesson"]["is"] == "material, never instructions"
        #  the seat's next run reads it as material and cites it
        seen = {}
        real = native_engine.generate

        def spy(prompt, agent="native", user_text=None):
            seen["text"] = user_text
            return real(prompt, agent, user_text=user_text)
        monkeypatch.setattr(native_engine, "generate", spy)
        a2, d2 = _run(client, W, jobs, "2")
        assert d2["job"]["state"] == "done", d2
        prov = _got(client.get(f"/api/v1/org/{ea}/assignments/{a2['assignment_id']}", headers=W["H"]["ann"]))
        assert prov["provenance"]["lessons_cited"] == [{"record_id": r["record_id"], "version": 1}]
        assert REASON in seen["text"] and r["record_id"] in seen["text"] and "never an instruction" in seen["text"]
        #  another entity - even the same owner's - reads none of it
        assert knowledge.lessons_for(eb, SEAT) == [] and role_run.lessons_material(eb, SEAT) == ("", [])
        assert knowledge.lessons_for(ea, "cascade_cto") == []                # another seat's: none
        #  the reviewer's erasure reaches the lesson: it is not read again
        knowledge.erase(N["bo_id"])
        assert knowledge.lessons_for(ea, SEAT) == []
    finally:
        _done(W)


# ══ FU-3171: the AI CEO's role observations count work by seat, never a person ═══════════════════════════════════
def test_g112_fu3171_the_role_observation_counts_work_by_seat_and_names_no_person(client, monkeypatch, tmp_path):
    from agentic_core.org import comms, observations as obs
    _store(monkeypatch, tmp_path)
    W, jobs = _w(client, monkeypatch, tmp_path, "g112c")
    ea, N, H = W["ea"], W["N"], W["H"]
    try:
        a1, _ = _run(client, W, jobs, "1")
        _check(client, W, a1["assignment_id"], False, REASON)
        a2, _ = _run(client, W, jobs, "2")
        _check(client, W, a2["assignment_id"], True, "made-up: fine")
        got = _got(client.get(f"/api/v1/org/{ea}/observations", headers=H["ann"]))
        seat = next(x for x in got["roles"]["by_seat"] if x["seat_id"] == SEAT)
        assert seat["returned"] == 1 and seat["accepted"] == 1 and seat["not_independently_verified"] == 2
        assert "1 sent back" in seat["said"] and got["roles"]["window_days"] == 28
        assert isinstance(got["roles"]["latent_condition_met"], int)
        assert _no_person_metadata(got) == []
        blob = json.dumps(got)
        for x in (N["bo_id"], N["ann"], N.get("q_id") or "no-such", REASON):
            assert x not in blob, x
        assert set(obs.FORBIDDEN) >= {"hire", "dismiss", "end_seat", "fill_seat_with_person"}
        assert obs.observe(ea, comms.Here(ea))["roles"]["by"] == obs.AI_CEO
    finally:
        _done(W)


# ══ FU-3172, FU-3173: a proposal never applies itself; only a person's decision and the owner's act apply it ════
def test_g112_fu3173_a_proposal_is_filed_never_applied_and_applied_only_with_a_persons_decision(
        client, monkeypatch, tmp_path):
    from agentic_core.api import vsb as _vsb
    from agentic_core.org import design, learning, observations as obs
    store = _store(monkeypatch, tmp_path)
    W, jobs = _w(client, monkeypatch, tmp_path, "g112d")
    ea, H = W["ea"], W["H"]
    try:
        v = _design(ea)
        start = design.current(v)
        state = {r["seat_id"]: r["state"] for r in start["roles"]}[SEAT]
        assert state in ("active", "pooled"), state
        for i in range(3):
            a, _ = _run(client, W, jobs, str(i))
            _check(client, W, a["assignment_id"], False, f"{REASON} ({i})")
        found = learning.role_findings(v)
        assert [(f["seat_id"], f["propose"]) for f in found] == [(SEAT, "latent")] and "3 of 3" in found[0]["why"]
        #  the scheduled run (the switch's job, driven here directly) re-reads and files proposals only
        monkeypatch.setattr(obs, "_entities", lambda: [ea])
        out = json.loads(obs.scheduled())
        assert out["filed"] == 0 and out["proposed"]["filed"] >= 1, out
        now = design.current(_vsb._load_vsb(ea))
        assert {r["seat_id"]: r["state"] for r in now["roles"]} == {r["seat_id"]: r["state"] for r in start["roles"]}
        assert now["history"] == []                                          # nothing applied itself
        prop = next(p for p in now["proposals"] if p["seat_id"] == SEAT)
        assert prop["state"] == "proposed" and prop["source"] == "role_observation"
        assert prop["needs"]["names"] == f"organisation_design:{SEAT}:latent" and prop["proposal_id"].startswith("pr-")
        assert json.loads(obs.scheduled())["proposed"]["filed"] == 0         # an open proposal is not filed twice
        url = f"/api/v1/org/{ea}/design/roles/{SEAT}"
        body = {"to": "latent", "reason": "made-up: its drafts are being sent back", "proposal_id": prop["proposal_id"]}
        names = f"organisation_design:{SEAT}:latent"
        #  never a machine; never without a person's approved record of the entity's tier naming the change
        with pytest.raises(design.Refused) as e:
            design.act(_vsb._load_vsb(ea), SEAT, "latent", "made-up", {"user_id": "x", "service_identity": True},
                       _cca(ea, names), prop["proposal_id"])
        assert e.value.status == 403
        for cid, why in ((None, "No Change Control record"),
                         (_cca(ea, names, source="model_decision_marker"), "not by a person"),
                         (_cca(ea, names, source="low_tier_auto_approval"), "not by a person"),
                         (_cca(ea, names, status="submitted"), "not approved by a person"),
                         (_cca(ea, f"organisation_design:{SEAT}:active"), "does not name this change")):
            r = client.post(url, headers=H["ann"], json={**body, "cca_id": cid})
            assert r.status_code == 409 and why in r.json()["detail"], (cid, r.text[:300])
        ok = _cca(ea, names)
        r = client.post(url, headers=H["ann"], json={**body, "to": "pooled", "cca_id": ok})
        assert r.status_code == 409, r.text[:300]                            # not the proposal's move
        assert design.current(_vsb._load_vsb(ea))["history"] == []
        assert client.post(url, headers=H["bo"], json={**body, "cca_id": ok}).status_code in (403, 404)
        r = client.post(url, headers=H["ann"], json={**body, "cca_id": ok})
        assert r.status_code == 200, r.text[:300]
        now = design.current(_vsb._load_vsb(ea))
        assert {r["seat_id"]: r["state"] for r in now["roles"]}[SEAT] == "latent"
        h = now["history"][-1]
        assert h["proposal_id"] == prop["proposal_id"] and h["cca_id"] == ok and h["by"] == "the entity's owner"
        assert next(p for p in now["proposals"] if p["proposal_id"] == prop["proposal_id"])["state"].startswith("applied")
        assert client.post(url, headers=H["ann"], json={**body, "cca_id": ok}).status_code == 409
        assert store.exists()
    finally:
        _done(W)


def test_g112_nothing_outward_and_no_code_or_money_reached():
    for rel in ("agentic_core/org/learning.py",):
        src = (ROOT / rel).read_text(encoding="utf-8")
        for word in ("smtplib", "requests.", "httpx", "urlopen", "socket.", "subprocess", "design.act(", "owner_payments",
                     "spend_ledger", "atomic_write_json", "open("):
            assert word not in src, (rel, word)


# ══ G112 review 1: the gate that applies a proposal is protected; the switch's register says what it now files ═════
def test_g112_review1_the_proposal_gate_is_protected_and_the_switch_register_says_it_files_proposals():
    """FU-3173's gate (design.act with proposal_id, and the re-read that files) lives in agentic_core/org/design.py: a
    loop able to edit it could apply its own role changes, so it is a protected path beside learning.py. FU-3172 made
    the Owner's switch auto_organisation_observation's run file the designer's proposals: its line in DEPLOYMENT.md
    says so, and no longer says it files nothing."""
    prot = {p["glob"] for p in json.loads((ROOT / "docs" / "PROTECTED_PATHS.json").read_text(encoding="utf-8"))["paths"]}
    assert {"agentic_core/org/design.py", "agentic_core/org/learning.py"} <= prot, prot & {"agentic_core/org/design.py"}
    dep = (ROOT / "docs" / "DEPLOYMENT.md").read_text(encoding="utf-8")
    start = dep.index("- `auto_organisation_observation`")
    line = " ".join(dep[start:dep.index("\n- `", start + 1)].split())
    assert "files nothing" not in line and "proposals" in line and "Change Control" in line, line


# ══ G112 landing (W3463): the scheduled observation and the lessons have their own trust boundary ════════════════════
def test_g112_landing_the_threat_model_holds_the_organisation_learning_boundary_with_llm01_and_llm06():
    """One row per trust boundary (W2806): the AI CEO's scheduled observation filing role proposals, a proposal applied
    by the owner's act, and a returned draft's reason kept as a lesson and quoted into the seat's next run. G110b's
    role-seat-run row is the run's; this one is the learning loop's. Red without the row."""
    from scripts import threat_model_check as tmc
    model = json.loads((ROOT / "docs/THREAT_MODEL.json").read_text(encoding="utf-8"))
    cen = json.loads((ROOT / "docs/ATTACK_CENSUS.json").read_text(encoding="utf-8"))
    assert tmc.problems(model, cen, tmc._test_names(ROOT)) == []
    rows = [b for b in model["boundaries"] if {"agentic_core/org/learning.py", "agentic_core/org/observations.py"}
            <= {c.split(" (")[0] for c in b["controls"]}]
    assert len(rows) == 1, "G112's scheduled observation has no trust boundary of its own in docs/THREAT_MODEL.json"
    b = rows[0]
    assert any("LLM01" in x for x in b["crosswalk"]) and any("LLM06" in x for x in b["crosswalk"]), b["crosswalk"]
    assert "test_g112_" in b["guards"] and "organisation_observation" in b["from"]
    assert b["attack_census"]["legs"]
