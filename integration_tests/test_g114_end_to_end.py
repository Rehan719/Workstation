"""G114 (P18.8, "Workstation and two different entities, driven end to end and read back"). Rows FU-3249 (one scenario
guard: Workstation's own organisation and two Owner-only entities - an adult courses business and a small catalogue
shop, neither care nor religion - each driven through the wave 4 rounds' own routes and read back from its stores, with
isolation driven in every direction), FU-3250 (the scale ladder stated in P18.8's record), FU-3251 (the records pass
for P18.1-P18.21), FU-3252 (wave 4's found rows closed under the 23 Dec standing ruling) and FU-3253 (the G104 rider,
a note only).

THE SCRIPT. The outside text of 24 Dec asked for a demonstration in twelve parts, A-L; the text itself is not kept in
the tree (the plan kept a digest of it, whose acceptance list is read here). Each stage of the scenario below is
mapped to its letter, and a letter only partly shown says so:
  A  an Owner-only entity born through Genesis with its own Chief, Board, plan and tailored organisation: its roster
     with states (G107, G109) - SHOWN for both entities; Workstation's roster read from its catalogue - SHOWN.
  B  two materially different entities: different archetypes, active roles, delivery stages and kits - SHOWN.
  C  Business Development from the start: BDP's eight stages kept by Genesis (G108c), an opportunity walked to its
     proposal drafts, stopped at the owner's authorisation and authorised by a person (G108a, G108b) - SHOWN for both
     entities and for Workstation (BDP in Genesis is the entities' only: Workstation was not born through Genesis).
  D  real agent execution: duty -> assignment -> commission -> durable job -> claim -> service-identity check ->
     bounded run on the native floor -> the Instrument Cell's check (G110a, G110b) - SHOWN for every active role of
     both entities (G135, FU-3254: every role that can be active carries a duty drafted from the scope's own records;
     the Board's finance seat, held by the Owner, is a person's own work) and for Workstation's own active roles (G135,
     FU-3253); PARTLY: the Agent Hub's leg is G110b's guard, not driven here.
  E  each entity's service identity on every job (G111) - SHOWN for every job the scenario queues; Workstation's
     identity is made by the Owner's command, and every Workstation job runs as it (G135), never as its IVVA.
  F  only a named person accepts; never the seat, its identity or a machine (G110a) - SHOWN.
  G  the operational and governed-evolution loops: a returned draft's lesson cited by the seat's next run, the AI
     CEO's observation filing a role change that a person decides (G112) - SHOWN for both entities and for
     Workstation (G135: its CFO's lesson cited, and the loop's roster proposal applied only with a person's ratified
     Change Control record).
  H  biomimetic operation: the entity's vital signs from its own records (G117) - PARTLY: the signs are read and
     checked against the stores; the regulator behind WORKSTATION_REGULATION stays off and no turnover is driven.
  I  a bespoke application delivering the business's own solution (G115a, G115b) - PARTLY: the archetype is
     confirmed by the owner and each kit carries only its archetype's modules; the rendered workflow is G115b's
     vitest, not run here.
  J  a complete, reproducible repository (G116) - PARTLY: generated and read back (manifest, digest, tests listed);
     the namespace-box run of its tests is G116's guard, not run here.
  K  verification at arm's length: the entity's own IVVA check run as its own ivva identity on its own records (G130)
     - SHOWN, at the evidence classes that check can reach (E1/E2; nothing at E4).
  L  scaling and migration - NOT SHOWN: the five-rung ladder is stated in P18.8's record (L1 is the rung driven
     here); a synthetic migration is not part of this scenario.

Every summary figure is computed from the stores (the entity records, the design store, the commission store, the
assignments, the knowledge store, the job queue, the users store, the IVVA runs) and compared with what the routes
say; a stage that produced nothing turns the guard red by its name.

Made-up concepts, parties and records only, in this test's own data root; sign-in is set by monkeypatch in this
process only. Nothing connects outward, decides, releases a hold, moves money, or deletes an entity. No switch is
flipped: the jobs' switches are passed to on_beat() and claim() as values, in this process only."""
from __future__ import annotations

import asyncio
import json
import pathlib
import re
import sys
import uuid

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "integration_tests"))

from test_mvp_spine import client  # noqa: E402,F401
from test_g17_org import _done, _got, _world  # noqa: E402
from test_g108c_bdp import BDP_IDS, _no_connect  # noqa: E402
from test_g112_learning import _cca  # noqa: E402

#  two made-up Owner-only businesses of different archetypes (not care, not religion)
COURSES = {"problem": "Adults returning to work want evening bookkeeping courses they can follow after their shift.",
           "domain": "education",
           "concept": "A small courses business teaching bookkeeping to adult learners in evening sessions, with "
                      "course notes.",
           "design": "Lessons in a rented room; course materials written by the tutor; adult learners only.",
           "commercialisation": "A fee per course, paid by the learner."}
SHOP = {"problem": "Neighbours want to order bread and cake boxes from our shop's catalogue the night before.",
        "domain": "enterprise",
        "concept": "A small catalogue shop that sells bread and cake boxes; customers order from the catalogue and "
                   "collect.",
        "design": "A shop counter and a stock room; products listed in a catalogue.",
        "commercialisation": "A price per item in the catalogue."}
KIT = {"courses": "courses", "shop": "catalogue_orders"}
ON = {"switch_on": lambda s: True}
DUTIES_ON = lambda s: s == "auto_role_duties"          # noqa: E731
OFF = lambda s: False                                  # noqa: E731
#  the proposal drafts' path to the owner's authorisation, each step by the seat its record says leads it
WALK = (("opportunity", "cascade_cbdo"), ("research", "cascade_cbdo"), ("customer_discovery", "cascade_cbdo"),
        ("validation", "cascade_cbdo"), ("competition", "cascade_cbdo"), ("value_proposition", "cascade_cbdo"),
        ("business_model", "cascade_cbdo"), ("product_service_design", "cascade_cpo"),
        ("pricing_unit_economics", "cascade_cfo"), ("go_to_market", "cascade_cbdo"))
REASON = "made-up: the note leaves out the month's third figure"
STAGES = ("roster", "bdp_in_genesis", "bd_proposal_drafts", "bd_authorised_by_a_person", "duties_delivered",
          "accepted_by_a_person", "role_change_decided", "lesson_cited", "jobs_as_its_identity", "vital_signs",
          "app_kit_modules", "repository", "ivva_check")
PLATFORM_STAGES = ("roster", "bd_proposal_drafts", "bd_authorised_by_a_person", "role_change_decided",
                   "service_identity", "duties_delivered", "accepted_by_a_person", "lesson_cited",
                   "loop_proposal_decided")         # G135 (FU-3253): Workstation runs the same machinery


def _stage(scope, figures, names):
    """Red, by its name, on any stage that produced nothing."""
    empty = [n for n in names if not figures.get(n)]
    assert not empty, f"{scope}: these stages produced nothing: {empty} ({figures})"


def _establish(client, c, H):
    body = {**c, "name": f"G114 {uuid.uuid4().hex[:6]}", "ship_output": False}
    if c["domain"] == "education":
        body["adult_learners_confirmed"] = True
    return _got(client.post("/api/v1/genesis/establish", json=body, headers=H))["vsb_id"]


def _vsb(vid):
    from agentic_core.api import vsb as _v
    return _v._load_vsb(vid)


def _mv(client, H, vid, cid, frm, to, seat=None, typed=None):
    return client.post(f"/api/v1/org/{vid}/bd/{cid}/move", headers=H, json={
        "from_step": frm, "to": to, "seat_id": seat, "evidence": "made-up evidence for the step", "typed": typed})


def _bd(client, H, vid, what):
    """An opportunity walked to its proposal drafts; refused past the owner's authorisation until a person types it
    back; then the first step after it, a draft that is never sent."""
    cid = _got(client.post(f"/api/v1/org/{vid}/bd", headers=H, json={
        "what": what, "evidence": "made-up notes of three asks"}))["opportunity"]["commission_id"]
    frm = "signals"
    for to, seat in WALK:
        _got(_mv(client, H, vid, cid, frm, to, seat))
        frm = to
    r = _mv(client, H, vid, cid, frm, "acquisition", "cascade_cmo")
    assert r.status_code == 409, r.text[:300]                       # stopped at the owner's authorisation
    #  a forged step (the store's step set to the authorisation with no person's act on the path) moves nothing
    from agentic_core.api import commissions as cm
    from agentic_core.config import atomic_write_json
    d = cm.read_all()
    d["commissions"][cid]["bd"]["step"] = "owner_authorisation"
    atomic_write_json(cm._store(), d)
    r = _mv(client, H, vid, cid, "owner_authorisation", "acquisition", "cascade_cmo")
    assert r.status_code == 409 and r.json()["detail"]["refused"] == "NOT_AUTHORISED", r.text[:300]
    d["commissions"][cid]["bd"]["step"] = frm
    atomic_write_json(cm._store(), d)
    assert _mv(client, H, vid, cid, frm, "owner_authorisation", typed="cm-000000000000").status_code == 422
    got = _got(_mv(client, H, vid, cid, frm, "owner_authorisation", typed=cid))
    assert got["authorisation"] is True and got["recorded"]["person"] is True
    _got(_mv(client, H, vid, cid, "owner_authorisation", "acquisition", "cascade_cmo"))
    return cid


def _bd_figures(cid):
    from agentic_core.api import commissions as cm
    from agentic_core.org import bd
    c = cm.read_all()["commissions"][cid]
    h = c["bd"]["history"]
    drafts = [x for x in h if (x.get("output") or {}).get("label") == "draft"]
    assert all(x["output"]["sent"] is False for x in drafts)
    before = [x for x in drafts if x["to"] in bd.STEP_IDS[:bd.AUTH_AT]]
    auth = [x for x in h if x["to"] == "owner_authorisation" and x.get("person") is True and x.get("typed_back")]
    return c, len(before), len(auth)


def _jobs_run(jobs, kinds=("entity.commission",)):
    done = []
    while True:
        j = jobs.claim(list(kinds), **ON)
        if j is None:
            return done
        out = asyncio.run(jobs.run(j))
        assert out["ok"] and out["job"]["state"] == "done", out
        done.append(out["job"])


def _open(client, H, vid, aid, uses):
    return _got(client.post(f"/api/v1/org/{vid}/assignments/{aid}/run", headers=H,
                            json={"act": "draft", "uses": uses, "budget_tokens": 8000}))


def _open_raw(client, H, vid, aid, uses):
    return client.post(f"/api/v1/org/{vid}/assignments/{aid}/run", headers=H,
                       json={"act": "draft", "uses": uses, "budget_tokens": 8000})


def _check(client, H, vid, aid, met, note):
    return _got(client.post(f"/api/v1/org/{vid}/assignments/{aid}/check", headers=H, json={"met": met, "note": note}))


def _assign(client, H, vid, n):
    return _got(client.post(f"/api/v1/org/{vid}/assignments", headers=H, json={
        "objective": f"a made-up note on this month's figures {n}", "responsible_seat": "cascade_cfo",
        "expected_output": "a short made-up note", "acceptance_criterion": "names the month and its three figures",
        "review_seat": "dir_finance", "owner_word": "Draft it (made up)"}))


@pytest.fixture
def scene(client, monkeypatch, tmp_path):
    from agentic_core.api import people
    from agentic_core.ivva import agency, worker  # noqa: F401 - the Owner's worker registers the runners
    from agentic_core.organism import jobs, vitals
    from agentic_core.org import design
    W = _world(client, monkeypatch, tmp_path, "g114")
    monkeypatch.setattr(jobs, "jobs_dir", lambda: tmp_path / "g114_jobs")
    monkeypatch.setattr(design, "_path", lambda: tmp_path / "organisation_designs.json")
    monkeypatch.setattr(vitals, "_setpoints_path", lambda v: W["org"] / v / "vital_setpoints.json")
    monkeypatch.setattr(agency, "store_path", lambda: tmp_path / "ivva" / "runs.json")
    monkeypatch.setattr(people, "_platform_roster_path", lambda: tmp_path / "platform_roster.json")
    W["spy"] = _no_connect(monkeypatch)
    try:
        yield W, jobs
    finally:
        _done(W)


# ══ FU-3249: Workstation and two entities, driven end to end and read back, isolation in every direction ═══════════
def test_g114_fu3249_workstation_and_two_entities_driven_end_to_end_and_read_back(client, scene, monkeypatch):
    from agentic_core.api import commissions as cm
    from agentic_core.api import people
    from agentic_core.auth import core, entity_service as es
    from agentic_core.ivva import agency as IA
    from agentic_core.org import assignments as A, design, knowledge, learning, observations as obs
    from agentic_core.vbs import kits
    W, jobs = scene
    H, N = W["H"], W["N"]
    own = H["ann"]                                                    # the Owner, alone in each entity
    E = {"courses": _establish(client, COURSES, own), "shop": _establish(client, SHOP, own)}
    fig = {k: {} for k in E}

    # ── A, B: each roster with its states, from the entity's own record; two materially different organisations ──
    states = {}
    for k, vid in E.items():
        v = _vsb(vid)
        d = design.current(v)
        states[k] = {r["seat_id"]: r["state"] for r in d["roles"]}
        seats = _got(client.get(f"/api/v1/people/{vid}/seats", headers=own))["seats"]
        officers = {r["seat_id"] for r in d["roles"] if r["tier"] == "csuite" and r["state"] == "active"}
        assert officers and {s["seat_id"] for s in seats} >= officers, (k, officers)   # the roster seats them
        fig[k]["roster"] = {st: sum(1 for x in states[k].values() if x == st) for st in design.STATES}
        assert all(fig[k]["roster"][st] for st in design.STATES), (k, fig[k]["roster"])
        fig[k]["archetype"] = d["archetype"]["value"]
    assert fig["courses"]["archetype"] != fig["shop"]["archetype"]
    act = {k: {s for s, x in states[k].items() if x == "active"} for k in E}
    assert act["courses"] != act["shop"], act
    assert sum(1 for s in states["courses"] if states["courses"][s] != states["shop"].get(s)) >= 3
    assert [s["instruction"] for s in design.current(_vsb(E["courses"]))["stages"]] != \
        [s["instruction"] for s in design.current(_vsb(E["shop"]))["stages"]]

    # ── C: BDP in Genesis, read back by the owner; an opportunity to its proposal drafts, authorised by a person ──
    opp = {}
    for k, vid in E.items():
        plan = _vsb(vid)["business_development_plan"]
        got = _got(client.get(f"/api/v1/org/{vid}/bd", headers=own))
        assert got["business_development_plan"] == plan
        assert [s["stage"] for s in plan["stages"]] == list(BDP_IDS)
        src = COURSES if k == "courses" else SHOP
        blob = " ".join(src[f] for f in ("problem", "domain", "concept", "design", "commercialisation"))
        quoted = [s["draft"]["text"] for s in plan["stages"] if s["draft"]["from"]]
        assert quoted and all(q in blob for q in quoted)
        fig[k]["bdp_in_genesis"] = len(quoted)
        opp[k] = _bd(client, own, vid, f"a made-up signal for the {k}: three asks this month")
        c, n_drafts, n_auth = _bd_figures(opp[k])
        assert c["scope"] == vid and c["bd"]["step"] == "acquisition"
        fig[k]["bd_proposal_drafts"], fig[k]["bd_authorised_by_a_person"] = n_drafts, n_auth
    #  (review 1) a second opportunity of the courses, walked to the step before the owner's authorisation and left
    #  there: the authorisation is tried by machines at the end (_review1_every_direction)
    fresh = _got(client.post(f"/api/v1/org/{E['courses']}/bd", headers=own, json={
        "what": "a made-up signal: a second evening class", "evidence": "made-up notes"}))["opportunity"]["commission_id"]
    frm = "signals"
    for to, seat in WALK:
        _got(_mv(client, own, E["courses"], fresh, frm, to, seat))
        frm = to

    # ── E: each entity's service identity, made by its owner's act; the Owner's review seat held by the Owner ──
    for vid in E.values():
        _got(client.post(f"/api/v1/org/{vid}/service-identity", headers=own, json={"kind": "entity", "typed": vid}))
        _got(client.put(f"/api/v1/people/{vid}/seats/dir_finance/fill", headers=own, json={
            "kind": "person", "label": "Made-up owner", "account_id": N["ann_id"]}))
    ident = {k: es.live(vid)["user_id"] for k, vid in E.items()}
    assert ident["courses"] != ident["shop"]

    # ── D, F: every active role's recurring duty filed (the switch passed ON as a value), opened by a person, run,
    #    delivered - never accepted by itself; one accepted by the person the catalogue names ──
    from test_g110b_duties import _beat
    for _ in range(2):                                                # the switch off: nothing filed or queued
        out = _beat(jobs, OFF)
        assert not out["enqueued"] and not out["claimed"]
    assert all(A.read_all(vid) == [] for vid in E.values())
    due = {k: _got(client.get(f"/api/v1/org/{vid}/duties", headers=own))["duties"] for k, vid in E.items()}
    #  G135 (FU-3254) - CHANGED ON PURPOSE: every active role carries a duty now; each is due, but the Board's finance
    #  seat, which the Owner holds here (a person does their own work)
    with_duty = {k: {r["seat_id"] for r in due[k] if r["role_state"] == "active" and r["state"] == "due"} for k in E}
    for k in E:
        rows = [r for r in due[k] if r["role_state"] == "active"]
        assert with_duty[k] and all(r["state"] == "due" or (r["seat_id"] == "dir_finance" and r["state"] == "not an AI's")
                                    for r in rows), [(r["seat_id"], r["state"]) for r in rows if r["state"] != "due"]
        fig[k]["active_roles_without_a_recurring_duty"] = len(act[k] - {r["seat_id"] for r in rows})
        assert fig[k]["active_roles_without_a_recurring_duty"] == 0, (k, act[k] - {r["seat_id"] for r in rows})
    _beat(jobs, DUTIES_ON)
    duty_rows = {}
    for k, vid in E.items():
        filed = [a for a in A.read_all(vid) if a.get("from_duty")]
        assert {a["from_duty"]["seat_id"] for a in filed} == with_duty[k], (k, filed)
        assert len(filed) >= 19, (k, len(filed))                       # G135: not four of them
        assert all(a["state"] == "open" and a.get("run") is None for a in filed)
        for a in filed:
            _open(client, own, vid, a["assignment_id"], a["from_duty"]["uses"])
        duty_rows[k] = {a["from_duty"]["seat_id"]: a["assignment_id"] for a in filed}
    ran = _jobs_run(jobs)
    for k, vid in E.items():
        rows = {a["assignment_id"]: a for a in A.read_all(vid)}
        delivered = [rows[aid] for aid in duty_rows[k].values()]
        assert all(a["state"] == "delivered" for a in delivered), [(a["responsible_seat"], a["state"]) for a in delivered]
        assert all(a["output"]["provenance"]["job_id"] for a in delivered)
        fig[k]["duties_delivered"] = len(delivered)
        #  the CPO's duty: accepted by the person the catalogue names (the owner); a machine never accepts
        acc = _check(client, own, vid, duty_rows[k]["cascade_cpo"], True, "made-up: names its three items")
        assert acc["state"] == "accepted"

    # ── G: a returned draft's lesson, cited by the seat's next run; the AI CEO's observation files a role change ──
    for k, vid in E.items():
        _check(client, own, vid, duty_rows[k]["cascade_cfo"], False, f"{REASON} ({k})")
        les = [r for r in knowledge._read(vid)["records"] if r.get("kind") == "lesson"]
        assert len(les) == 1 and les[0]["lesson"]["seat_id"] == "cascade_cfo"
        a2 = _assign(client, own, vid, "2")
        _open(client, own, vid, a2["assignment_id"], ["resource:capital_fund"])
        ran += _jobs_run(jobs)
        prov = _got(client.get(f"/api/v1/org/{vid}/assignments/{a2['assignment_id']}", headers=own))["provenance"]
        assert prov["lessons_cited"] == [{"record_id": les[0]["record_id"], "version": 1}], prov
        fig[k]["lesson_cited"] = len(prov["lessons_cited"])
        _check(client, own, vid, a2["assignment_id"], False, f"{REASON} again ({k})")
        a3 = _assign(client, own, vid, "3")
        _open(client, own, vid, a3["assignment_id"], ["resource:capital_fund"])
        ran += _jobs_run(jobs)
        assert _check(client, own, vid, a3["assignment_id"], True, "made-up: fine")["state"] == "accepted"
        fig[k]["accepted_by_a_person"] = sum(1 for a in A.read_all(vid) if a["state"] == "accepted")
    monkeypatch.setattr(obs, "_entities", lambda: list(E.values()))
    filed = json.loads(obs.scheduled())
    assert filed["proposed"]["filed"] >= 2, filed
    for k, vid in E.items():
        now = design.current(_vsb(vid))
        assert now["history"] == [] and states[k]["cascade_cfo"] == {r["seat_id"]: r["state"] for r in now["roles"]}[
            "cascade_cfo"]                                            # nothing applied itself
        prop = next(p for p in now["proposals"] if p["seat_id"] == "cascade_cfo" and p["source"] == "role_observation")
        names = f"organisation_design:cascade_cfo:{prop['to'] if 'to' in prop else 'latent'}"
        assert prop["needs"]["names"] == names
        body = {"typed": "cascade_cfo", "to": names.rsplit(":", 1)[1], "reason": "made-up: its drafts are sent back",
                "proposal_id": prop["proposal_id"]}
        url = f"/api/v1/org/{vid}/design/roles/cascade_cfo"
        assert client.post(url, headers=own, json={**body, "cca_id": None}).status_code == 409   # no person's record
        _got(client.post(url, headers=own, json={**body, "cca_id": _cca(vid, names)}))
        h = design.current(_vsb(vid))["history"]
        assert h[-1]["proposal_id"] == prop["proposal_id"] and h[-1]["by"] == "the entity's owner"
        fig[k]["role_change_decided"] = sum(1 for x in h if x.get("proposal_id"))

    # ── E: every job the scenario queued carried ITS entity's live identity, and nothing else ran ──
    q = jobs.fold(jobs.read_rows())
    by_vid = {vid: k for k, vid in E.items()}
    for j in q.values():
        if j["kind"] == "entity.commission":
            k = by_vid[j["payload"]["vsb_id"]]
            assert j["payload"]["as"] == ident[k] and j["state"] == "done", j
            fig[k]["jobs_as_its_identity"] = fig[k].get("jobs_as_its_identity", 0) + 1
    assert sum(fig[k]["jobs_as_its_identity"] for k in E) == len(ran)

    # ── H: the vital signs, read from the entity's own records, agree with the stores ──
    for k, vid in E.items():
        v = {s["sign"]: s for s in _got(client.get(f"/api/v1/org/{vid}/vitals", headers=own))["signs"]}
        rows = A.read_all(vid)
        assert v["assignments_open"]["value"] == sum(1 for a in rows if a["state"] in ("open", "delivered"))
        mine = [c for c in cm.read_all()["commissions"].values() if c.get("scope") == vid]
        by_state: dict = {}
        for c in mine:
            by_state[c["state"]] = by_state.get(c["state"], 0) + 1
        assert v["commissions_by_state"]["value"] == by_state, (v["commissions_by_state"], by_state)
        fig[k]["vital_signs"] = sum(1 for s in v.values() if s["assessable"])
        #  the observation's counts by seat are learning's, from the commissions; it names no person
        seen = _got(client.get(f"/api/v1/org/{vid}/observations", headers=own))["roles"]["by_seat"]
        cfo = next(x for x in seen if x["seat_id"] == "cascade_cfo")
        n = learning.by_seat(vid)["cascade_cfo"]
        assert (cfo["returned"], cfo["accepted"]) == (n["returned"], n["accepted"]) == (2, 1), (cfo, n)
        assert N["ann_id"] not in json.dumps(seen) and REASON not in json.dumps(seen)

    # ── I, J: the owner confirms the archetype; the kit carries only its modules; the repository read back ──
    for k, vid in E.items():
        a = _got(client.post(f"/api/v1/vsb/{vid}/app-archetype", headers=own, json={"archetype": KIT[k]}))["archetype"]
        assert a["value"] == KIT[k] and a["confirmed"] is True
        for surface in ("website", "webapp", "mobile"):
            _got(client.post(f"/api/v1/vsb/{vid}/{surface}", headers=own))
        kit = _got(client.get(f"/api/v1/vsb/{vid}/app-kit", headers=own))
        assert kit["archetype"]["value"] == KIT[k]
        m = _got(client.post(f"/api/v1/vsb/{vid}/repo", headers=own))
        from agentic_core.api import vsb as _v
        root = _v._REPO_STORE / vid
        idx = (root / "webapp" / "index.html").read_text(encoding="utf-8")
        data = json.loads(re.search(r'<script type="application/json" id="appdata">(.*?)</script>', idx, re.S).group(1))
        assert list(data["kit"]["modules"]) == list(kits.ARCHETYPES[KIT[k]])
        assert "connect-src 'none'" in idx
        fig[k]["app_kit_modules"] = len(data["kit"]["modules"])
        files = [p for p in root.rglob("*") if p.is_file() and ".git" not in p.parts]
        assert (root / "DEPENDENCIES.md").is_file() and (root / "DEPLOY.md").is_file(), m
        fig[k]["repository"] = len(files)
    assert fig["courses"]["app_kit_modules"] and set(kits.ARCHETYPES["courses"]) != set(kits.ARCHETYPES["catalogue_orders"])

    # ── K: the entity's own IVVA check, started by its owner, run as ITS ivva identity on its own records ──
    from agentic_core.ivva import entity_ivva as EI
    ivjob = {}
    for k, vid in E.items():
        _got(client.post(f"/api/v1/org/{vid}/service-identity", headers=own, json={"kind": "ivva", "typed": vid}))
        started = _got(client.post(f"/api/v1/org/{vid}/ivva/start", headers=own, json={"check": "entity_holds"}))
        j = jobs.claim(jobs.IVVA_KINDS, **ON)
        assert j is not None and j["payload"]["vsb_id"] == vid
        assert j["payload"]["as"] == es.live(vid, es.IVVA_KIND)["user_id"] != ident[k]
        asyncio.run(jobs.run(j))
        ivjob[k] = j
        run = IA.run_of(started["run"]["id"])
        assert run["state"] == "ran" and run["class"] in ("E1", "E2"), run
        fig[k]["ivva_check"] = len(EI.entity_runs(vid))

    # ── Workstation's own organisation: its roster, its BD, a role change a person decides, its identity ──
    P = {}
    roster = people.platform_roster_seats()
    P["roster"] = {st: sum(1 for s in roster if s["state"] == st) for st in {s["state"] for s in roster}}
    assert len(P["roster"]) >= 2 and next(s for s in roster if s["seat_id"] == "cascade_cbdo")["state"] == "A"
    pc = _bd(client, H["adm"], "platform", "a made-up signal for Workstation: schools ask for a term plan")
    c, P["bd_proposal_drafts"], P["bd_authorised_by_a_person"] = _bd_figures(pc)
    assert c["scope"] == "platform"
    r = _got(client.post("/api/v1/cca/submit", headers=H["adm"], json={
        "title": "made-up roster change", "change_type": "platform_roster", "description": "made-up",
        "affected_systems": ["platform_roster:coe_design:retire"]}))
    cid = r["cca_id"]
    _got(client.post(f"/api/v1/cca/{cid}/review", headers=H["adm"], json={
        "override_decision": "approved", "reviewer_notes": "made-up", "board_ratification_requested": True}))
    _got(client.post(f"/api/v1/board/ratifications/{cid}", headers=H["adm"],
                     json={"decision": "ratify", "notes": "made-up", "on_owner_direction": True}))
    people.change_platform_roster("coe_design", "retire", cid)
    P["role_change_decided"] = sum(1 for s in people.platform_roster_seats() if s["state"] == "retired")
    monkeypatch.setattr("builtins.input", lambda *_a: "make")
    assert es.main(["make", "platform"]) == 0
    acct = es.live(es.PLATFORM)
    assert acct and "hashed_password" not in acct and acct["role"] != "admin"
    P["service_identity"] = 1
    #  G135 (FU-3253) - Workstation's own roles' duties: filed by the beat above (the switch passed ON as a value),
    #  opened by an administrator (a person), run as Workstation's own identity on its own records, delivered; one
    #  accepted; the CFO's returned, its lesson cited by its next run; the loop's proposal decided by a person
    from agentic_core.org import platform_org as PO
    adm, WS = H["adm"], "platform"
    wfiled = [a for a in A.read_all(WS) if a.get("from_duty")]
    live_roles = {s["seat_id"] for s in people.platform_roster_seats() if s["state"] == "A"}
    for a in wfiled:
        r = _open_raw(client, adm, WS, a["assignment_id"], a["from_duty"]["uses"])
        if a["from_duty"]["seat_id"] in live_roles:
            assert r.status_code == 200, (a["from_duty"]["seat_id"], r.text[:300])
        else:                                                         # the role retired above runs nothing
            assert r.status_code == 409 and a["from_duty"]["seat_id"] == "coe_design", r.text[:300]
    wran = _jobs_run(jobs)
    assert wran and all(j["payload"]["vsb_id"] == WS and j["payload"]["as"] == acct["user_id"] for j in wran)
    wrows = {a["assignment_id"]: a for a in A.read_all(WS)}
    wdone = [wrows[a["assignment_id"]] for a in wfiled if wrows[a["assignment_id"]]["state"] == "delivered"]
    assert {a["responsible_seat"] for a in wdone} == {a["from_duty"]["seat_id"] for a in wfiled} - {"coe_design"}
    assert all("Workstation's own organisation" in a["output"]["text"] and not any(v in a["output"]["text"]
                                                                                   for v in E.values()) for a in wdone)
    P["duties_delivered"] = len(wdone)
    wduty = {a["responsible_seat"]: a["assignment_id"] for a in wdone}
    _check(client, adm, WS, wduty["cascade_cpo"], True, "made-up: names its items")
    _check(client, adm, WS, wduty["cascade_cfo"], False, f"{REASON} (Workstation)")
    wles = [r for r in knowledge._read(WS)["records"] if r.get("kind") == "lesson"]
    assert len(wles) == 1 and all(not knowledge.lessons_for(v, "cascade_cfo") or wles[0]["record_id"] not in
                                  {x["record_id"] for x in knowledge.lessons_for(v, "cascade_cfo")} for v in E.values())
    w2 = _assign(client, adm, WS, "W2")
    _open(client, adm, WS, w2["assignment_id"], ["resource:capital_fund"])
    _jobs_run(jobs)
    wprov = _got(client.get(f"/api/v1/org/{WS}/assignments/{w2['assignment_id']}", headers=adm))["provenance"]
    assert wprov["lessons_cited"] == [{"record_id": wles[0]["record_id"], "version": 1}], wprov
    P["lesson_cited"] = len(wprov["lessons_cited"])
    _check(client, adm, WS, w2["assignment_id"], False, f"{REASON} again (Workstation)")
    w3 = _assign(client, adm, WS, "W3")
    _open(client, adm, WS, w3["assignment_id"], ["resource:capital_fund"])
    _jobs_run(jobs)
    _check(client, adm, WS, w3["assignment_id"], True, "made-up: fine")
    P["accepted_by_a_person"] = sum(1 for a in A.read_all(WS) if a["state"] == "accepted")
    monkeypatch.setattr(obs, "_entities", lambda: [])
    assert json.loads(obs.scheduled())["proposed"]["workstation"] == 1
    wprop = next(p for p in PO.proposals() if p["seat_id"] == "cascade_cfo" and p["state"] == "proposed")
    assert next(s for s in people.platform_roster_seats() if s["seat_id"] == "cascade_cfo")["state"] == "A"
    wcid = _got(client.post("/api/v1/cca/submit", headers=adm, json={
        "title": "made-up roster change", "change_type": "platform_roster", "description": "made-up",
        "affected_systems": [wprop["needs"]["names"]]}))["cca_id"]
    _got(client.post(f"/api/v1/cca/{wcid}/review", headers=adm, json={
        "override_decision": "approved", "reviewer_notes": "made-up", "board_ratification_requested": True}))
    _got(client.post(f"/api/v1/board/ratifications/{wcid}", headers=adm,
                     json={"decision": "ratify", "notes": "made-up", "on_owner_direction": True}))
    PO.apply(wprop["proposal_id"], wcid, {**core._load_users()["admin"], "username": "admin"})
    #  CHANGED ON PURPOSE (G145, FU-3256): the loop proposes latent, as an entity's does
    assert next(s for s in people.platform_roster_seats() if s["seat_id"] == "cascade_cfo")["state"] == "L"
    P["loop_proposal_decided"] = sum(1 for p in PO.proposals() if p["state"] == "applied")
    #  its IVVA stays the separate identity: no Workstation job ran as it
    assert all(j["payload"]["as"] != (es.live(es.PLATFORM, es.IVVA_KIND) or {}).get("user_id") for j in wran)
    _stage("Workstation", P, PLATFORM_STAGES)

    # ── isolation, driven in every direction between all three ──
    none = "vsb-g114-names-nothing"
    pairs = [("courses", "shop"), ("shop", "courses")]
    for a, b in pairs:
        va, vb = E[a], E[b]
        #  another scope's ids are not found under this one: an opportunity, an assignment, a step move
        aid_b = next(iter(duty_rows[b].values()))
        for r in (client.get(f"/api/v1/org/{va}/assignments/{aid_b}", headers=own),
                  client.post(f"/api/v1/org/{va}/bd/{opp[b]}/move", headers=own, json={
                      "from_step": "acquisition", "to": "onboarding_delivery", "seat_id": "cascade_coo",
                      "evidence": "made-up"}),
                  client.post(f"/api/v1/org/{va}/assignments/{aid_b}/check", headers=own,
                              json={"met": True, "note": "made-up"})):
            assert r.status_code == 404, (a, b, r.status_code, r.text[:200])
        #  a job for this entity carrying the other's identity is ended at its claim, never run
        bad = jobs.enqueue(cm.ENTITY_JOB_KIND, commission_id=opp[a], payload={"vsb_id": va, "as": ident[b]})
        assert jobs.claim([cm.ENTITY_JOB_KIND], **ON) is None
        q = jobs.fold(jobs.read_rows())[bad["id"]]
        assert q["state"] == "failed" and "another entity's" in q["reason"]
        #  and an IVVA job of this entity carrying the other's ivva identity runs nothing
        badiv = jobs.enqueue(ivjob[a]["kind"], payload={**ivjob[a]["payload"],
                                                         "as": es.live(vb, es.IVVA_KIND)["user_id"]})
        assert jobs.claim(jobs.IVVA_KINDS, **ON) is None
        q = jobs.fold(jobs.read_rows())[badiv["id"]]
        assert q["state"] == "failed" and q["reason"].startswith("refused"), q
        #  the other's lessons, outcomes, vital signs and IVVA runs reach none of this one's readings
        les_b = {r["record_id"] for r in knowledge._read(vb)["records"] if r.get("kind") == "lesson"}
        assert les_b and not les_b & {r["record_id"] for r in knowledge.lessons_for(va, "cascade_cfo")}
        assert not {o["commission_id"] for o in learning.outcomes(va)} & {o["commission_id"] for o in learning.outcomes(vb)}
        assert vb not in json.dumps(_got(client.get(f"/api/v1/org/{va}/vitals", headers=own)))
        assert {r["id"] for r in EI.entity_runs(va)}.isdisjoint({r["id"] for r in EI.entity_runs(vb)})
    #  Workstation's and each entity's: the platform's opportunity is not found under an entity, nor theirs under it
    for vid, k in by_vid.items():
        assert _mv(client, own, vid, pc, "acquisition", "onboarding_delivery", "cascade_coo").status_code == 404
        assert _mv(client, H["adm"], "platform", opp[k], "acquisition", "onboarding_delivery",
                   "cascade_coo").status_code == 404
        assert client.get(f"/api/v1/org/{vid}/bd", headers=H["adm"]).status_code == 404
    assert client.get("/api/v1/org/platform/bd", headers=own).status_code == 404
    #  everyone else - another entity's owner, a reviewer of another entity, a person with no seat - meets the answer
    #  an id that names nothing gets, on every route the scenario used
    for vid in E.values():
        for who in ("q", "r", "bo"):
            for path in ("bd", "duties", "vitals", "observations", "ivva", "design"):
                got, nothing = (client.get(f"/api/v1/org/{x}/{path}", headers=H[who]) for x in (vid, none))
                assert got.status_code == nothing.status_code == 404, (who, path, got.status_code, got.text[:200])
            assert client.post(f"/api/v1/org/{vid}/ivva/start", headers=H[who],
                               json={"check": "entity_holds"}).status_code == 404
            assert client.get(f"/api/v1/vsb/{vid}/app-kit", headers=H[who]).status_code == 404
    _review1_every_direction(client, H, N, E, opp, fresh, duty_rows, pc, jobs, es, core, W["spy"])
    assert W["spy"] == [], "the scenario connected outward"

    # ── the summary: every figure from the stores; red on any stage that produced nothing ──
    for k in E:
        _stage(k, fig[k], STAGES)
    assert {k: fig[k]["duties_delivered"] for k in E} == {k: len(with_duty[k]) for k in E}
    assert all(fig[k]["accepted_by_a_person"] == 2 for k in E)       # the CPO's duty and the CFO's third run
    #  nothing accepted itself: every acceptance on the stores names a person's check
    for vid in E.values():
        for a in A.read_all(vid):
            if a["state"] == "accepted":
                assert a["checks"][-1]["met"] is True and a["checks"][-1].get("by") == N["ann_id"], a["checks"]
    assert core._load_users_strict()                                 # the users store is whole


def _issued_key(core, username):
    """A key held by a job or a script, put on an account's record (as test_g109r1_ does): never a person."""
    import secrets
    raw = f"{core.API_KEY_MARK}{secrets.token_hex(24)}"
    users = core._load_users()
    users[username].setdefault("api_keys", []).append({
        "key_id": uuid.uuid4().hex[:8], "key_prefix": raw[:core.API_KEY_PREFIX_LEN],
        "hashed_key": core._pwd_ctx.hash(raw), "created_at": "2026-12-25T00:00:00Z"})
    core._save_users(users)
    return {"Authorization": f"Bearer {raw}"}


def _review1_every_direction(client, H, N, E, opp, fresh, duty_rows, pc, jobs, es, core, spy):
    """G114 review 1: the directions the scenario left undriven. (a) every listing, search, export and aggregate route
    (each GET with no path parameter) read by another entity's owner, a reviewer, a seatless person and each
    service identity (entity and ivva, each entity's and Workstation's, by a key put on its record) carries neither
    entity's id nor its distinctive words, nor Workstation's opportunity; (b) every single-scope GET answers each of
    them for an entity exactly as for an id that names nothing; (c) each entity's records named under the other
    entity's scope - a lesson, an assignment, an opportunity - are not found by reads or writes, and nothing changes;
    (d) every person-only step (the owner's authorisation, a draft's acceptance, a role change, the identity's own
    making and revoking, Change Control's review and the Board's ratification) is refused to the owner's and the
    administrator's issued keys and to every service identity, and nothing changes."""
    from agentic_core.api import commissions as cm
    from agentic_core.api import change_control as cca
    from agentic_core.org import assignments as A, knowledge
    from test_g112_learning import _cca as _cca112
    none = "vsb-g114-names-nothing"
    marks = {E["courses"]: (E["courses"], "bookkeeping to adult learners", "evening bookkeeping"),
             E["shop"]: (E["shop"], "bread and cake boxes", "cake boxes")}
    plat = ("schools ask for a term plan",)
    EVIDENCE = {"kind": "evidence", "text": "made-up: three asks", "source": "made-up notes", "dated": "2026-12-24"}
    K = {}
    for k, vid in E.items():
        for kind in (es.ENTITY_KIND, es.IVVA_KIND):
            K[(vid, kind)] = _issued_key(core, es.live(vid, kind)["username"])
    K[("platform", es.ENTITY_KIND)] = _issued_key(core, es.live(es.PLATFORM)["username"])
    people_ = {("other", "q"): H["q"], ("other", "r"): H["r"], ("other", "bo"): H["bo"]}
    readers = {**people_, **K}

    def get(path, h):
        """A read; a status read that tries this machine's own local model port is refused by the spy (nothing left
        the machine). Anything but this machine's loopback stays in the spy and fails the scenario's outward check."""
        n = len(spy)
        r = client.get(path, headers=h)
        spy[n:] = [a for a in spy[n:] if not (a and isinstance(a[0], tuple) and a[0][0] in ("127.0.0.1", "::1",
                                                                                              "localhost"))]
        return r
    #  (a) listings, search, export, aggregates
    for r in client.app.routes:
        p = getattr(r, "path", "")
        if "GET" not in (getattr(r, "methods", None) or ()) or "{" in p or any(
                x in p for x in ("stream", "sse", "events", "/ws", "websocket")):
            continue
        for who, h in readers.items():
            body = get(p, h).text
            for vid, words in marks.items():
                if who[0] != vid:
                    assert not any(w in body for w in words), (who, p, vid)
            assert not any(w in body for w in plat), (who, p)
    #  (b) every single-scope GET: as for an id that names nothing
    for r in client.app.routes:
        p = getattr(r, "path", "")
        ps = re.findall(r"{([^}]+)}", p)
        if "GET" not in (getattr(r, "methods", None) or ()) or ps != ["vsb_id"] or any(
                x in p for x in ("stream", "sse", "events")):
            continue
        for who, h in readers.items():
            for vid in E.values():
                if who[0] == vid:
                    continue
                got, nothing = (get(p.replace("{vsb_id}", x), h) for x in (vid, none))
                assert got.status_code == nothing.status_code, (who, p, got.status_code, nothing.status_code)
                assert not any(w in got.text for w in marks[vid][1:]), (who, p)
    #  (c) one entity's records named under the other's scope: not found, nothing changes
    snap = lambda: json.dumps([A.read_all(v) for v in E.values()] + [knowledge._read(v) for v in E.values()]  # noqa
                              + [cm.read_all()], sort_keys=True, default=str)
    before = snap()
    for va, vb in ((E["courses"], E["shop"]), (E["shop"], E["courses"])):
        kb = "courses" if vb == E["courses"] else "shop"
        les_b = next(r["record_id"] for r in knowledge._read(vb)["records"] if r.get("kind") == "lesson")
        aid_b = duty_rows[kb]["cascade_cso"]
        own = H["ann"]
        for r in (client.get(f"/api/v1/org/{va}/knowledge/{les_b}", headers=own),
                  client.post(f"/api/v1/org/{va}/knowledge/{les_b}/withdraw", headers=own, json={"reason": "made-up"}),
                  client.post(f"/api/v1/org/{va}/assignments/{aid_b}/run", headers=own,
                              json={"act": "draft", "uses": ["resource:capital_fund"], "budget_tokens": 8000}),
                  client.post(f"/api/v1/org/{va}/assignments/{aid_b}/failed", headers=own, json={"error": "made-up"}),
                  client.post(f"/api/v1/org/{va}/bd/{opp[kb]}/records", headers=own,
                              json=EVIDENCE),
                  client.post(f"/api/v1/org/{va}/bd/{pc}/records", headers=own, json=EVIDENCE)):
            assert r.status_code == 404, (va, r.request.url.path, r.status_code, r.text[:200])
    assert snap() == before
    #  (d) the person-only steps, refused to keys and service identities; nothing changes
    vid, frm = E["courses"], WALK[-1][0]
    machines = {"the owner's key": _issued_key(core, N["ann"]), **{w: h for w, h in K.items() if w[0] == vid}}
    machines["the shop's identity"] = K[(E["shop"], es.ENTITY_KIND)]
    adm_key = _issued_key(core, "admin")
    names = "organisation_design:cascade_cso:latent"
    cid_role = _cca112(vid, names)
    aid = duty_rows["courses"]["cascade_cso"]
    before = snap() + json.dumps(core._load_users_strict(), sort_keys=True, default=str)
    for who, h in machines.items():
        steps = (_mv(client, h, vid, fresh, frm, "owner_authorisation", typed=fresh),
                 client.post(f"/api/v1/org/{vid}/assignments/{aid}/check", headers=h,
                             json={"met": True, "note": "made-up"}),
                 client.post(f"/api/v1/org/{vid}/design/roles/cascade_cso", headers=h,
                             json={"typed": "cascade_cso", "to": "latent", "reason": "made-up", "cca_id": cid_role}),
                 client.post(f"/api/v1/org/{vid}/service-identity/revoke", headers=h, json={"typed": vid}),
                 client.post(f"/api/v1/org/{vid}/bd/{fresh}/records", headers=h, json=EVIDENCE),
                 client.post(f"/api/v1/org/{E['shop']}/design/roles/cascade_cso", headers=h,
                             json={"typed": "cascade_cso", "to": "latent", "reason": "made-up", "cca_id": _cca112(E["shop"], names)}))
        for r in steps:
            assert r.status_code in (403, 404), (who, r.request.url.path, r.status_code, r.text[:200])
    assert snap() + json.dumps(core._load_users_strict(), sort_keys=True, default=str) == before
    assert A.read_all(vid) and next(a for a in A.read_all(vid) if a["assignment_id"] == aid)["state"] == "delivered"
    #  Workstation's person-only steps: Change Control's review and the Board's ratification, refused to the
    #  administrator's issued key and to every service identity
    c2 = _got(client.post("/api/v1/cca/submit", headers=H["adm"], json={
        "title": "made-up roster change 2", "change_type": "platform_roster", "description": "made-up",
        "affected_systems": ["platform_roster:coe_design:pooled"]}))["cca_id"]
    for h in (adm_key, *K.values()):
        r = client.post(f"/api/v1/cca/{c2}/review", headers=h, json={
            "override_decision": "approved", "reviewer_notes": "made-up", "board_ratification_requested": True})
        assert r.status_code == 403 if h is adm_key else r.status_code in (403, 404), (r.status_code, r.text[:200])
        r = client.post(f"/api/v1/board/ratifications/{c2}", headers=h,
                        json={"decision": "ratify", "notes": "made-up", "on_owner_direction": True})
        assert r.status_code == 403, (r.status_code, r.text[:200])
    rec = cca._load_change(c2)
    assert rec["status"] not in ("approved", "ratified") and not rec.get("board_ratification"), rec


# ══ FU-3250: the scale ladder is stated in P18.8's record ═══════════════════════════════════════════════════════
def test_g114_fu3250_the_scale_ladder_is_stated_in_p18_8s_record():
    fdp = (ROOT / "docs" / "FABLE_DELIVERY_PROMPT.md").read_text(encoding="utf-8")
    start = fdp.index("\n P18.8 ")
    item = fdp[start:fdp.index("\n P18.9 ", start)]
    text = " ".join(item.split())
    for rung in ("L1 Owner-only", "L2 people fill seats", "L3 several products", "L4 parent and child",
                 "L5 multinational"):
        assert rung in text, rung
    assert "SCALE LADDER" in text and "the rung driven by test_g114_fu3249_" in text, text[-600:]
    #  the records pass is stated beside it: each P18 item's state, and an open one with the rows that hold it open
    assert "RECORDS PASS (G114" in text
    rows = {r["id"]: r for r in json.loads((ROOT / "docs" / "FOLLOWUPS.json").read_text(encoding="utf-8"))["items"]}
    rec = text[text.index("RECORDS PASS (G114"):]
    for fid in re.findall(r"FU-\d{4}", rec):
        assert fid in rows, fid                                      # every row it names is a row of the register
    import agentic_core.plan_followups as pf
    for it in pf.plan_items(fdp):
        if it["phase"] == "P18" and not it["done"]:
            assert f"{it['slot']} open" in rec, it["slot"]             # an open item is said open, with its rows


# ══ FU-3130 (wave 4's found row, closed here): a revoked identity is replaced by a new one, never re-activated ═══════
def test_g114_fu3130_a_revoked_identity_is_replaced_by_the_owners_act_and_the_old_one_stays_revoked(client, scene):
    from agentic_core.api import commissions as cm
    from agentic_core.auth import core, entity_service as es
    W, jobs = scene
    H, ea = W["H"], W["ea"]
    mk = lambda who="ann", typed=None: client.post(f"/api/v1/org/{ea}/service-identity", headers=H[who],  # noqa: E731
                                                   json={"kind": "entity", "typed": ea if typed is None else typed})
    rv = f"/api/v1/org/{ea}/service-identity/revoke"
    _got(mk())
    old = es.live(ea)
    assert mk().status_code == 409                                  # one live per scope
    _got(client.post(rv, headers=H["ann"], json={"typed": ea}))
    assert es.live(ea) is None
    #  nobody but the owner, typed back, makes the new one; a refused act writes nothing
    before = json.dumps(core._load_users_strict(), sort_keys=True)
    for who in ("bo", "q", "r"):
        assert mk(who).status_code == 404
    assert mk(typed="not-it").status_code == 422
    assert json.dumps(core._load_users_strict(), sort_keys=True) == before
    _got(mk())
    new = es.live(ea)
    users = core._load_users_strict()
    kept = next(a for a in users.values() if a.get("user_id") == old["user_id"])
    assert new["user_id"] != old["user_id"] and new["username"] != old["username"] and new["replaces"] == old["user_id"]
    assert kept.get(core.REVOKED) and kept["username"] == old["username"]           # kept, never re-activated
    assert "hashed_password" not in new and new["role"] == "entity_service"
    assert mk().status_code == 409                                  # a second live identity is still refused
    #  the entity's jobs run as the new one; one carrying the revoked one is refused at its claim
    c = _got(client.post(f"/api/v1/organism/commissions/entity/{ea}", headers=H["ann"],
                         json={"what": "a made-up note on our own plan", "where": "plan"}))["commission"]
    assert es.job_payload(ea)["as"] == new["user_id"]
    stale = jobs.enqueue(cm.ENTITY_JOB_KIND, commission_id=c["id"], payload={"vsb_id": ea, "as": old["user_id"]})
    assert jobs.claim([cm.ENTITY_JOB_KIND], **ON) is None
    assert "revoked" in jobs.fold(jobs.read_rows())[stale["id"]]["reason"]
    assert es.job_refusal({"payload": {"vsb_id": ea, "as": new["user_id"]}}) == (None, es.live(ea))
    #  the revoked one is never brought back: revoking again revokes the new one, and a third is a third account
    _got(client.post(rv, headers=H["ann"], json={"typed": ea}))
    _got(mk())
    names = [a["username"] for a in core._load_users_strict().values()
             if es.kind_of(a) == es.ENTITY_KIND and a.get("vsb_id") == ea]
    assert len(names) == len(set(names)) == 3 and sum(
        1 for a in core._load_users_strict().values() if es.kind_of(a) == es.ENTITY_KIND and a.get("vsb_id") == ea
        and not a.get(core.REVOKED)) == 1


# ══ FU-3181 (wave 4's found row, closed here): the website states the owner's own offer, through kits.offer_for ══════
def test_g114_fu3181_the_website_states_the_owners_offer_through_the_kits_rule_only(client, monkeypatch):
    from agentic_core.api import vsb as _v
    from agentic_core.config import atomic_write_json
    from agentic_core.vbs import kits
    monkeypatch.setenv("AUTH_ENABLED", "false")
    vid = _establish(client, SHOP, {})
    page = lambda: (_v._REPO_STORE / vid / "web" / "solution.html").read_text(encoding="utf-8")  # noqa: E731
    _got(client.post(f"/api/v1/vsb/{vid}/website"))
    assert "What we offer" not in page()                            # nothing before the owner records an offer
    _got(client.post(f"/api/v1/vsb/{vid}/offer", json={"items": [
        {"name": "A made-up sourdough box", "kind": "product", "description": "Four loaves, collected at the counter.",
         "price": "8.50", "price_approved": True},
        {"name": "A made-up cake box", "kind": "product", "price": "12.00", "price_approved": False}],
        "terms": "Orders close at six the evening before."}))
    #  a testimonial and an invented figure planted in the stored record by hand (the route refuses both when recorded)
    p = _v._VSB_STORE / f"{vid}.json"
    rec = json.loads(p.read_text(encoding="utf-8"))
    rec["offer"]["items"].append({"name": "Best bakery in town - 5 stars from 500 happy customers", "kind": "product",
                                  "price": "3.00", "price_approved": True})
    atomic_write_json(p, rec)
    _got(client.post(f"/api/v1/vsb/{vid}/website"))
    html = page()
    assert "What we offer" in html and "A made-up sourdough box" in html and "8.50" in html
    assert "A made-up cake box" in html and "12.00" not in html and kits.PRICE_NOT_SHOWN in html
    assert "500 happy customers" not in html and "5 stars" not in html
    assert "Orders close at six" in html and kits.PAYMENT_NONE.split(":")[0] in html
    #  the apps and the website say the same offer
    _got(client.post(f"/api/v1/vsb/{vid}/webapp"))
    shown = [i["name"] for i in kits.offer_for(_v._load_vsb(vid))["items"]]
    assert shown == ["A made-up sourdough box", "A made-up cake box"]


# ══ FU-3182 (wave 4's found row, closed here): the designer reads the owner's confirmed application archetype ═══════
def test_g114_fu3182_the_designer_reads_the_owners_confirmed_archetype_and_never_a_proposal(client, monkeypatch):
    from agentic_core.api import vsb as _v
    from agentic_core.org import design
    from agentic_core.vbs import kits
    monkeypatch.setenv("AUTH_ENABLED", "false")
    #  a record whose stated rules derive no learning archetype (enterprise, no product and premises both stated)
    plain = {"problem": "Adults want help with their household accounts.", "domain": "enterprise",
             "concept": "", "design": "", "commercialisation": ""}
    vid = _establish(client, plain, {})
    v = _v._load_vsb(vid)
    assert design.design(v)["archetype"]["value"] == "general"
    assert kits.proposed(v)["value"] != "courses"
    #  a proposal, or a value written without a person's act, is never read as confirmed
    v["app_archetype"] = {"value": "courses", "by_person": False}
    assert design.design(v)["archetype"]["value"] == "general"
    #  the owner's act (the route): the designer's re-read now reads that archetype, by the stated mapping
    _got(client.post(f"/api/v1/vsb/{vid}/app-archetype", json={"archetype": "courses"}))
    v = _v._load_vsb(vid)
    got = design.design(v)["archetype"]
    assert got["value"] == design.FROM_APP_ARCHETYPE["courses"] == "learning" and got["confirmed"] == "courses"
    assert "confirmed by the entity's owner" in got["basis"] and "no model" in got["basis"]
    assert design.design(v)["digest"] == design.design(v)["digest"]                       # still deterministic
    #  an application archetype with no organisation counterpart leaves the stated rules deciding, and says so
    _got(client.post(f"/api/v1/vsb/{vid}/app-archetype", json={"archetype": "requests_reports"}))
    got = design.design(_v._load_vsb(vid))["archetype"]
    assert got["value"] == "general" and "requests_reports" in got["basis"] and "confirmed" not in got
    assert set(design.FROM_APP_ARCHETYPE) <= set(kits.ARCHETYPES)
    assert set(design.FROM_APP_ARCHETYPE.values()) <= {n for n, _r in design.ARCHETYPE_RULES}


# ══ G114 review 2: a done P18 item's completion record cites, for EVERY clause of its ACCEPT, a blind seen red ════════
_BLIND_CITED = re.compile(r"\bB\d+[a-z]?\b|\bG1\d\d[a-c]? \d+\b|\bR\d+\b|the landing's blind")


def test_g114r2_every_done_p18_items_record_cites_a_blind_for_each_clause_of_its_accept():
    import agentic_core.plan_followups as pf
    fdp = (ROOT / "docs" / "FABLE_DELIVERY_PROMPT.md").read_text(encoding="utf-8")
    done = [it["slot"] for it in pf.plan_items(fdp) if it["phase"] == "P18" and it["done"]]
    assert done, "no P18 item is marked done"
    missing = []
    for slot in done:
        start = fdp.index(f"\n {slot} ")
        nxt = re.search(r"\n P\d+\.\d+ ", fdp[start + 2:])
        item = " ".join(fdp[start:start + 2 + (nxt.start() if nxt else len(fdp))].split())
        accept = item[item.index("ACCEPT:"):item.index("Each clause is driven red")]
        n = len(re.findall(r"\((\d+)\) ", accept))
        rec = item[item.index("COMPLETION RECORD"):]
        rec = rec[:rec.index(" The rows FU-")]
        parts = re.split(r"\((\d+)\) ", rec)
        segs = {int(parts[i]): parts[i + 1] for i in range(1, len(parts) - 1, 2)}
        assert set(segs) >= set(range(1, n + 1)), (slot, n, sorted(segs))
        missing += [f"{slot} ({c})" for c in range(1, n + 1) if not _BLIND_CITED.search(segs[c])]
    assert not missing, f"a done item's clause with no blind cited in its completion record: {missing}"
