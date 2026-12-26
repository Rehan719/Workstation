"""G109 (P18.3, "Organisation 5"): a designer for each entity; pooled, latent and active roles; growth re-reads;
activation by a person. Rows FU-3142 (the designer reads the record and the catalogue), FU-3143 (the three states,
pooling never across a pair kept apart), FU-3144 (birth writes the design; the roster and the cascade read it; an
entity born before reads as before), FU-3145 (delivery stages composed for the entity), FU-3146 (the growth re-read
proposes, never applies), FU-3147 (activation is the owner's act, with its record; a machine is refused) and FU-3148
(a role is kept, never deleted).

Made-up concepts and records only, in this test's own data root; sign-in is set by monkeypatch in this process only.
Nothing connects outward, decides, releases a hold or deletes an entity."""
from __future__ import annotations

import json
import pathlib
import sys
import uuid

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "integration_tests"))

from test_mvp_spine import client  # noqa: E402,F401

#  two made-up concepts, as unlike as a small bakery and a tutoring app
BAKERY = {"problem": "Families in our town cannot get fresh bread before work. We want to help them.",
          "domain": "enterprise",
          "concept": "A small bakery with a shop and a delivery bike selling bread by subscription to local households.",
          "design": "Ovens in a rented kitchen; flour from a local supplier; food hygiene certification needed.",
          "commercialisation": "A monthly subscription fee per household."}
TUTORS = {"problem": "Independent tutors lose hours every week matching students to lesson slots.",
          "domain": "education",
          "concept": "An online booking app and dashboard for tutors, with an AI assistant that proposes a schedule.",
          "design": "A web platform with an API; privacy and consent for learner data; analytics of attendance.",
          "commercialisation": ""}


def _rec(c, vid="vsb-g109-rec"):
    return {"vsb_id": vid, "challenge": c["problem"], "domain": c["domain"],
            "genesis_blueprint": {"concept": c["concept"], "design": c["design"],
                                  "commercialisation": c["commercialisation"]}}


def _active(rec, tier="csuite"):
    return {r["seat_id"] for r in rec["roles"] if r["tier"] == tier and r["state"] == "active"}


def _states(rec):
    return {r["seat_id"]: r["state"] for r in rec["roles"]}


def _establish(client, c, headers=None):
    body = {**c, "name": f"G109 {uuid.uuid4().hex[:6]}", "ship_output": False}
    r = client.post("/api/v1/genesis/establish", json=body, headers=headers or {})
    assert r.status_code == 200, r.text[:400]
    return r.json()["vsb_id"]


def _load(vid):
    from agentic_core.api import vsb
    return vsb._load_vsb(vid)


@pytest.fixture
def store(monkeypatch, tmp_path):
    from agentic_core.org import design
    p = tmp_path / "organisation_designs.json"
    monkeypatch.setattr(design, "_path", lambda: p)
    return p


# ══ FU-3142: the designer reads the record and the catalogue ═════════════════════════════════════════════════════
def test_g109_fu3142_two_concepts_yield_measurably_different_structures():
    from agentic_core.api import swarm
    from agentic_core.org import design
    a, b = design.design(_rec(BAKERY)), design.design(_rec(TUTORS))
    sa, sb = _states(a), _states(b)
    differ = [k for k in sa if sa.get(k) != sb.get(k)]
    assert len(differ) >= 10, differ                                   # measurably different organisations
    assert len(_active(a) ^ _active(b)) >= 4, (_active(a), _active(b))  # different active officers
    assert a["archetype"]["value"] != b["archetype"]["value"]
    assert [s["instruction"] for s in a["stages"]] != [s["instruction"] for s in b["stages"]]
    assert a["digest"] != b["digest"]
    #  red when the designer hands back the cascade's default set as the organisation
    for rec in (a, b):
        assert _active(rec) != {f"cascade_{k.lower()}" for k in swarm._DEFAULT_CSUITE}, _active(rec)
    #  the record decides: the bakery's officers of operations and quality are active, the tutors' of technology and AI
    assert {"cascade_coo", "cascade_cqo"} <= _active(a) and "cascade_cto" not in _active(a)
    assert {"cascade_cto", "cascade_caio", "cascade_education"} <= _active(b) and "cascade_cfo" not in _active(b)


def test_g109_fu3142_the_same_record_gives_the_same_design_and_digest():
    from agentic_core.org import design
    one, two = design.design(_rec(BAKERY)), design.design(_rec(BAKERY))
    assert one == two and one["digest"] == two["digest"] == design.digest(one)
    changed = _rec(BAKERY)
    changed["genesis_blueprint"]["design"] = "Ovens in a rented kitchen."
    assert design.design(changed)["digest"] != one["digest"]
    assert one["model"] is None and "no model is called" in one["how"]


def test_g109_fu3142_every_reason_is_the_records_own_and_silence_is_not_stated():
    from agentic_core.org import design
    for c in (BAKERY, TUTORS):
        rec = _rec(c)
        d = design.design(rec)
        assert set(d["concept"]) == set(design.FACETS) and len(design.FACETS) == 13
        for facet, f in d["concept"].items():
            if not f["stated"]:
                assert f == {"stated": False, "says": design.NOT_STATED}, facet
            for e in f.get("evidence") or []:
                assert e["quote"] in design._field(rec, e["field"]), (facet, e)     # word for word, from its field
        for r in d["roles"]:
            for e in r["evidence"]:
                assert e["quote"] in design._field(rec, e["field"]), (r["seat_id"], e)
            assert r["reason"] and r["authority"] == {"decides": False}
    #  a silent record supposes nothing: every facet but the stated problem and the domain reads "not stated"
    bare = design.design({"vsb_id": "v", "challenge": "w a made-up thing", "domain": "general"})
    assert [k for k, v in bare["concept"].items() if v["stated"]] == ["objectives"]
    assert _active(bare) == {"cascade_cso"}
    assert "not stated" in bare["stages"][-1]["instruction"]


def test_g109_fu3142_the_design_names_no_person_and_carries_no_contact_detail():
    import re
    from agentic_core.org import design
    blob = json.dumps(design.design(_rec(BAKERY)))
    assert "@" not in blob and not re.search(r"\b\d{1,3}(\.\d{1,3}){3}\b", blob)


# ══ FU-3143: the three states, and pooling never across a pair kept apart ═════════════════════════════════════════
def test_g109_fu3143_three_states_defined_once_and_pools_never_hold_a_pair_kept_apart():
    from agentic_core.api import swarm
    from agentic_core.org import design
    seats = swarm.catalogue()
    assert set(design.STATES) == {"active", "latent", "pooled"}
    bare = design.design({"vsb_id": "v", "challenge": "w a made-up thing", "domain": "general"})
    for d in (design.design(_rec(BAKERY)), design.design(_rec(TUTORS)), bare):
        for r in d["roles"]:
            assert r["state"] in design.STATES
            assert (r["state"] == "latent") == bool(r.get("condition")), r
            assert (r["state"] == "pooled") == bool(r.get("held_by")), r
        holders = {sid: pid for pid, sids in d["pools"].items() for sid in sids}
        assert swarm.holders_apart(holders, seats) == [], swarm.holders_apart(holders, seats)
        assert any(len(v) > 1 for v in d["pools"].values())           # one AI seat covers several roles early
    #  the CFO and the risk officer are both pooled on a silent record, and never in one pool
    st = _states(bare)
    assert st["cascade_cfo"] == st["cascade_crao"] == "pooled"
    held = {r["seat_id"]: r["held_by"] for r in bare["roles"] if r.get("held_by")}
    assert held["cascade_cfo"] != held["cascade_crao"]
    #  the IVVA set is proportionate and latent: never pooled, never active at birth
    iv = [r for r in bare["roles"] if r["tier"] in ("ivva", "ivva_seat")]
    assert iv and all(r["state"] == "latent" for r in iv) and bare["not_in_set"]


# ══ FU-3144: birth writes the design; the roster and the cascade read it ══════════════════════════════════════════
def test_g109_fu3144_birth_writes_the_design_and_the_roster_and_swarm_config_read_it(client):
    from agentic_core.api import people
    vid = _establish(client, BAKERY)
    e = _load(vid)
    d = e["organisation_design"]
    assert d["digest"] and d["roles"] and e.get("organisation_design_error") is None
    from agentic_core.api import swarm
    from agentic_core.org import design
    keys = design.cascade_keys(d)
    act = {r["agent_key"] for r in d["roles"] if r["tier"] == "csuite" and r["state"] == "active"}
    assert keys[:5] == list(swarm._DEFAULT_CSUITE) and act <= set(keys)       # the five, then every active officer
    assert set(e["swarm_config"]) == {"CEO", "CoE", "CoE_latent", "CoE_latent_basis"} | set(keys)
    #  G107 review: a new entity's centres are its template's, the catalogue's others latent until a person acts
    assert set(e["swarm_config"]["CoE"]) <= set(swarm.ENTITY_TEMPLATE_COE)
    assert set(e["swarm_config"]["CoE"]) | set(e["swarm_config"]["CoE_latent"]) == set(
        __import__("agentic_core.facts").facts.COE_UNITS)
    seats = [s["seat_id"] for s in people.roster_seats(e) if s["source"] == "cascade"]
    assert seats == ["cascade_ceo"] + [f"cascade_{k.lower()}" for k in keys], seats
    assert "cascade_chro" not in seats                       # a latent officer holds no seat
    lat = {r["seat_id"] for r in d["roles"] if r["state"] == "latent" and r["tier"] == "csuite"}
    assert lat and not lat & set(seats)
    g = client.get(f"/api/v1/org/{vid}/design").json()
    assert g["designed"] is True and g["design"]["digest"] == d["digest"]


def test_g109_fu3144_a_cascade_scoped_to_the_entity_engages_its_active_officers(client, monkeypatch):
    from agentic_core.api import swarm
    vid = _establish(client, TUTORS)
    seen = {}

    class _Stop(Exception):
        pass

    def _probe(roles, coe):
        seen["roles"] = list(roles or [])
        raise _Stop()
    monkeypatch.setattr(swarm, "cascade_demand", _probe)
    with pytest.raises(_Stop):
        client.post("/api/v1/swarm/cascade", json={"mission": "w109 a made-up mission", "scope": vid})
    from agentic_core.org import design
    want = design.serving_agent_keys(_load(vid))
    assert seen["roles"] == want and {"CTO", "CAIO", "education"} <= set(want)
    assert not {"CHRO", "CRO", "CISO"} & set(want)          # a latent officer never runs
    with pytest.raises(_Stop):                                # an explicit choice is the caller's, unchanged
        client.post("/api/v1/swarm/cascade", json={"mission": "w109 m", "scope": vid, "csuite_roles": ["CFO"]})
    assert seen["roles"] == ["CFO"]


def test_g109_fu3144_an_entity_made_before_reads_unchanged(client, store):
    from agentic_core.api import board, people, swarm, vsb
    from agentic_core.org import design
    vid = f"vsb-g109-old-{uuid.uuid4().hex[:6]}"
    old = {"vsb_id": vid, "name": "G109 old", "owner_id": "default", "board": board.board_for_owner("default", "x")}
    vsb._save_vsb(old)
    try:
        cascade = [s["seat_id"] for s in people.roster_seats(old) if s["source"] == "cascade"]
        assert cascade == ["cascade_ceo"] + [f"cascade_{k.lower()}" for k in swarm._DEFAULT_CSUITE]
        assert design.current(old) is None and design.serving_agent_keys(old) is None
        g = client.get(f"/api/v1/org/{vid}/design").json()
        assert g["designed"] is False
        r = client.post(f"/api/v1/org/{vid}/design/roles/cascade_cfo", json={"typed": "cascade_cfo", "to": "latent", "reason": "w109"})
        assert r.status_code == 409 and not store.exists()
        assert vsb._load_vsb(vid) == old                     # the record itself is untouched
    finally:
        pathlib.Path(vsb._vsb_path(vid)).unlink(missing_ok=True)    # this test's own made-up file, not a deletion
    #  Workstation's own roster is the catalogue's, unchanged by the designer
    assert [s["seat_id"] for s in people.roster_seats(people.PLATFORM)] == [s["seat_id"] for s in swarm.catalogue()]


# ══ FU-3145: the delivery stages composed for the entity ══════════════════════════════════════════════════════════
def test_g109_fu3145_the_delivery_stages_are_composed_for_the_entity_not_the_fixed_four(client):
    from agentic_core.api import resource_fabric as rf
    fixed = [(s["role"], s["instruction"]) for s in rf.PLATFORM_DELIVERY_STAGES]
    got = []
    for c in (BAKERY, TUTORS):
        vid = _establish(client, c)
        e = _load(vid)
        rows = client.get("/api/v1/resources/swarm", params={"vsb_id": vid}).json()["cascades"]
        assert len(rows) == 1
        mine = [(s["role"], s["instruction"]) for s in rows[0]["stages"]]
        assert mine != fixed and rows[0]["template"] is None
        assert mine == [(s["role"], s["instruction"]) for s in e["organisation_design"]["stages"]]
        assert e["native_swarm"]["composed_by"]
        got.append(mine)
    assert got[0] != got[1] and len(got[0]) != len(got[1]) or got[0][1] != got[1][1]
    with client.stream("POST", "/api/v1/genesis/establish/stream", json={
            **BAKERY, "name": f"G109 S {uuid.uuid4().hex[:4]}", "ship_output": False}) as r:
        events = [json.loads(x[6:]) for x in r.iter_lines() if x.startswith("data: ") and x[6:].strip().startswith("{")]
    sw = [e for e in events if e.get("stage") == "swarm"]
    assert len(sw) == 1 and sw[0]["data"]["swarm_is_template"] is False and "composed for this entity" in sw[0]["content"]


# ══ FU-3146: the growth re-read proposes, never applies ═══════════════════════════════════════════════════════════
def test_g109_fu3146_a_reread_on_a_recorded_change_proposes_and_applies_nothing(client, store, monkeypatch, tmp_path):
    from agentic_core.api import people
    from agentic_core.org import design
    vid = _establish(client, BAKERY)
    e = _load(vid)
    before = _states(design.current(e))
    assert before["cascade_chro"] == "latent" and before["coe_people_operations"] == "latent"
    #  the first re-read files what the record already calls for (centres latent at birth whose sponsor is active)
    first = design.reread(e, "the owner asks")
    assert first and all(p["seat_id"].startswith("coe_") and "calls for" in p["why"] for p in first), first
    assert design.reread(e, "nothing changed") == []                     # nothing new: nothing filed twice
    seats = tmp_path / "seats.json"
    seats.write_text(json.dumps({vid: {"cascade_cfo": {"kind": "person", "label": "Made Up", "account_id": None,
                                                         "state": "appointed"}}}), encoding="utf-8")
    monkeypatch.setattr(people, "_seats_path", lambda: seats)
    filed = design.reread(e, "a person filled seat cascade_cfo")
    ids = {p["seat_id"] for p in filed}
    assert {"cascade_chro", "coe_people_operations", "coe_people_pathways"} <= ids, ids
    assert all(p["propose"] == "active" and p["state"] == "proposed" and "nothing" in p["applies"] for p in filed)
    now = design.current(e)
    assert _states(now) == before and now["history"] == []                # proposed, never applied
    assert len(now["proposals"]) == len(filed) + len(first)
    assert design.reread(e, "again") == []                                # an open proposal is not filed twice
    assert _load(vid)["organisation_design"] == e["organisation_design"]  # the birth record is untouched
    r = client.post(f"/api/v1/org/{vid}/design/reread", json={"change": "the owner asks"})
    assert r.status_code == 200 and r.json()["proposed"] == []


# ══ FU-3147 / FU-3148: activation is the owner's act, with its record; kept, never deleted ══════════════════════
def _cca(vid, seat, change_type="vsb_evolution", status="approved", entity=None, source="admin_override"):
    from agentic_core.api import change_control as cca
    cid = "CCA-" + uuid.uuid4().hex[:8].upper()
    if not cca._valid_cca_id(cid):
        pytest.skip("the change id pattern changed")
    #  G109 review 1 - decided by a person's explicit decision (admin_override) unless a test names another source
    cca._save_change({"cca_id": cid, "title": "made-up activation", "change_type": change_type,
                      "impact_tier": "MEDIUM", "status": status, "description": "made-up",
                      "vsb_id": entity or vid, "affected_systems": [f"organisation_design:{seat}:active"],
                      "submitted_by": "made-up", **({"decision_source": source} if source else {})})
    return cid


def test_g109_fu3147_a_role_is_activated_only_by_the_owners_act_with_its_record(client, store):
    from agentic_core.org import design
    vid = _establish(client, BAKERY)
    url = f"/api/v1/org/{vid}/design/roles/cascade_chro"
    for cid, why in ((None, "No Change Control record"),
                     (_cca(vid, "cascade_chro", change_type="config_minor"), "not a vsb_evolution"),
                     (_cca(vid, "cascade_chro", status="submitted"), "not approved by a person"),
                     (_cca(vid, "cascade_chro", entity="vsb-someone-else"), "not this entity's"),
                     (_cca(vid, "cascade_cdao"), "does not name this change")):
        r = client.post(url, json={"typed": "cascade_chro", "to": "active", "reason": "w109 a person joins", "cca_id": cid})
        assert r.status_code == 409 and why in r.json()["detail"], (cid, r.text[:300])
        assert not store.exists()                                           # nothing written
    assert client.post(url, json={"typed": "cascade_chro", "to": "active", "reason": " "}).status_code == 422
    ok = _cca(vid, "cascade_chro")
    r = client.post(url, json={"typed": "cascade_chro", "to": "active", "reason": "w109 a person joins", "cca_id": ok})
    assert r.status_code == 200, r.text[:300]
    now = design.current(_load(vid))
    assert _states(now)["cascade_chro"] == "active" and now["history"][-1]["cca_id"] == ok
    assert client.post(url, json={"typed": "cascade_chro", "to": "pooled", "reason": "w109 not yet"}).status_code == 200
    assert client.post(url, json={"typed": "cascade_chro", "to": "active", "reason": "again", "cca_id": ok}).status_code == 409  # applied once
    assert client.post(url, json={"typed": "cascade_chro", "to": "latent", "reason": "w109 paused"}).status_code == 200
    now = design.current(_load(vid))
    #  FU-3148: the role is kept, with every act in its history; nothing is removed
    assert _states(now)["cascade_chro"] == "latent" and now["roles"][0]
    assert [h["to"] for h in now["history"]] == ["active", "pooled", "latent"]
    assert {r["seat_id"] for r in now["roles"]} == {r["seat_id"] for r in _load(vid)["organisation_design"]["roles"]}
    assert client.post(f"/api/v1/org/{vid}/design/roles/chief", json={"typed": "chief", "to": "latent", "reason": "x"}).status_code == 409
    assert client.post(f"/api/v1/org/{vid}/design/roles/no_such", json={"typed": "no_such", "to": "latent", "reason": "x"}).status_code == 404
    #  pooled again: never in a pool with a role kept apart from it
    holders = {sid: pid for pid, sids in now["pools"].items() for sid in sids}
    from agentic_core.api import swarm
    assert swarm.holders_apart(holders) == []


def test_g109_fu3147_a_machine_is_refused_403_and_another_persons_entity_is_404(client, store, monkeypatch):
    from agentic_core.auth import core, review_accounts as ra
    from agentic_core.org import design
    from agentic_core.auth import loop_principals as lp
    for who in ({"user_id": "u1", "account_kind": lp.ACCOUNT_KIND, "role": lp.LOOP_ROLE, "made_by": lp.COMMAND,
                 "loop_role": "builder"},
                {"user_id": "u2", "is_ai": True}, {"user_id": "u3", "service_identity": True},
                {"user_id": "u4", "account_kind": "entity_service_identity"}):
        assert design.is_machine(who), who
        with pytest.raises(design.Refused) as e:
            design.act({"vsb_id": "v", "organisation_design": design.design(_rec(BAKERY))},
                       "cascade_chro", "pooled", "x", who)
        assert e.value.status == 403
    assert not design.is_machine({"user_id": "u5", "role": "user"}) and not design.is_machine(None)
    assert e.value.status == 403 and not store.exists()
    monkeypatch.setenv("AUTH_ENABLED", "true")
    pw = "w109 a made-up password"
    H, N = {}, {}
    for k in ("own", "other", "bot"):
        acct, why = ra.make(f"g109-{k}-{uuid.uuid4().hex[:6]}", mode=ra.ADULT, hashed=core._pwd_ctx.hash(pw))
        assert why is None, why
        N[k] = acct["username"]
        if k == "bot":                                           # a made-up account marked as a machine
            users = core._load_users()
            users[N[k]]["service_identity"] = True
            core._save_users(users)
        t = client.post("/api/v1/auth/token", data={"username": N[k], "password": pw})
        assert t.status_code == 200, t.text[:200]
        H[k] = {"Authorization": f"Bearer {t.json()['access_token']}"}
    vid = _establish(client, BAKERY, headers=H["own"])
    url = f"/api/v1/org/{vid}/design/roles/cascade_chro"
    body = {"typed": "cascade_chro", "to": "pooled", "reason": "w109"}
    r = client.post(url, json=body, headers=H["other"])
    assert r.status_code == 404 and client.get(f"/api/v1/org/{vid}/design", headers=H["other"]).status_code == 404
    assert client.post(f"/api/v1/org/{vid}/design/reread", json={"change": "x"}, headers=H["other"]).status_code == 404
    r = client.post(url, json=body, headers=H["own"])
    assert r.status_code == 200, r.text[:300]
    #  a machine that owns an entity is still refused: the owner's act is a person's
    bid = _establish(client, BAKERY, headers=H["bot"])
    before = store.read_bytes()
    r = client.post(f"/api/v1/org/{bid}/design/roles/cascade_chro", json=body, headers=H["bot"])
    assert r.status_code == 403 and "never changes an organisation's design" in r.json()["detail"], r.text[:300]
    assert client.post(f"/api/v1/org/{bid}/design/reread", json={"change": "x"}, headers=H["bot"]).status_code == 403
    assert store.read_bytes() == before


# ══ the religion domain: A.8's executive board kept; the religion role gives no ruling ═══════════════════════════
def test_g109_a_religion_domain_entity_keeps_a8s_executive_board_and_its_role_gives_no_ruling():
    from agentic_core.api import board, swarm
    from agentic_core.org import design
    rec = {"vsb_id": "v", "challenge": "A made-up faith community wants to organise its study circle.",
           "domain": "religion", "board": board.board_for_owner("default", "x", domain="religion")}
    kept = json.dumps(rec["board"], sort_keys=True)
    d = design.design(rec)
    assert json.dumps(rec["board"], sort_keys=True) == kept and rec["board"]["executive_board"]
    rel = next(r for r in d["roles"] if r["seat_id"] == "cascade_religion")
    assert rel["state"] == "active" and "gives no religious ruling" in rel["reason"]
    assert rel["authority"] == {"decides": False}
    seat = next(s for s in swarm.catalogue() if s["seat_id"] == "cascade_religion")
    assert "make a religious or safeguarding decision" in seat["authority"]["never"]
    assert "gives NO religious ruling" in swarm._AGENTS["religion"]["expertise"]
    assert "ivva_domain_verification" in {r["seat_id"] for r in d["roles"]}
    from agentic_core.api import people
    titles = [s["source"] for s in people.roster_seats({**rec, "organisation_design": d})]
    assert titles.count("executive_board") == len(rec["board"]["executive_board"])   # A.8's board still seats


# ══ G109 review 1: a person's act only - never an issued key's, never on an approval no person made ═══════════════
def test_g109r1_a_machine_approved_record_never_activates_a_role(client, store):
    vid = _establish(client, BAKERY)
    url = f"/api/v1/org/{vid}/design/roles/cascade_chro"
    for src in ("model_decision_marker", "health_threshold_rule", "low_tier_auto_approval", None):
        cid = _cca(vid, "cascade_chro", source=src)          # None: an unrecorded decision
        r = client.post(url, json={"typed": "cascade_chro", "to": "active", "reason": "w109r1 a machine approved it", "cca_id": cid})
        assert r.status_code == 409 and "not by a person" in r.json()["detail"], (src, r.text[:300])
        assert not store.exists()                                           # nothing written


def test_g113_review_fu3218_an_unknown_decision_source_is_never_a_persons_approval(client, store):
    """G113 review (FU-3218) - FAIL CLOSED: an approval whose decision_source is a word no person's decision path writes
    (or an empty one) counts as no person's, at Change Control's ratification gate (which the implement gate, G109's
    activation, G112's apply, commissions and the VSB claim read) and at G109's activation; the four person sources
    are unchanged; G109 review 1's machine refusal still holds."""
    from agentic_core.api import change_control as cca
    vid = _establish(client, BAKERY)
    url = f"/api/v1/org/{vid}/design/roles/cascade_chro"
    for src in ("a_person_said_so", "owner", "cca_ai", "model_decision_marker", ""):
        cid = _cca(vid, "cascade_chro", source=src or None)
        rec = cca._load_change(cid)
        assert cca.machine_approval(rec) and cca.awaiting_board_ratification(rec), src
        for tier in ("LOW", "HIGH"):
            assert cca.awaiting_board_ratification({**rec, "impact_tier": tier}), (src, tier)
        r = client.post(url, json={"typed": "cascade_chro", "to": "active", "reason": "fu3218 an unknown source", "cca_id": cid})
        assert r.status_code == 409 and "not by a person" in r.json()["detail"], (src, r.text[:300])
        imp = {**rec, "status": "implemented"}
        assert cca.machine_approval(imp), src
        assert not store.exists()
    from agentic_core.ops import approvals as _A, immune_approvals as _IA
    assert set(cca.person_approval_sources()) == {"admin_override", _A.CONSOLE_SOURCE, _IA.SOURCE, _IA.SIGNED_IN_SOURCE,
                                                _A.REPRESENTATIVE_SOURCE}
    for src in (_IA.SOURCE, _IA.SIGNED_IN_SOURCE, _A.REPRESENTATIVE_SOURCE):
        rec = cca._load_change(_cca(vid, "cascade_chro", source=src))
        assert not cca.machine_approval(rec) and not cca.awaiting_board_ratification(rec), src
    r = client.post(url, json={"typed": "cascade_chro", "to": "active", "reason": "fu3218 a person", "cca_id": _cca(vid, "cascade_chro")})
    assert r.status_code == 200, r.text[:300]


def test_g109r1_an_issued_key_is_refused_403_even_the_owners(client, store, monkeypatch):
    import secrets
    from agentic_core.auth import core, review_accounts as ra
    monkeypatch.setenv("AUTH_ENABLED", "true")
    pw = "w109r1 a made-up password"
    acct, why = ra.make(f"g109r1-own-{uuid.uuid4().hex[:6]}", mode=ra.ADULT, hashed=core._pwd_ctx.hash(pw))
    assert why is None, why
    t = client.post("/api/v1/auth/token", data={"username": acct["username"], "password": pw})
    assert t.status_code == 200, t.text[:200]
    H = {"Authorization": f"Bearer {t.json()['access_token']}"}
    vid = _establish(client, BAKERY, headers=H)
    raw = f"{core.API_KEY_MARK}{secrets.token_hex(24)}"            # a key the owner issued, held by a job or a script
    users = core._load_users()
    users[acct["username"]].setdefault("api_keys", []).append({
        "key_id": uuid.uuid4().hex[:8], "key_prefix": raw[:core.API_KEY_PREFIX_LEN],
        "hashed_key": core._pwd_ctx.hash(raw), "created_at": "2026-12-25T00:00:00Z"})
    core._save_users(users)
    K = {"Authorization": f"Bearer {raw}"}
    assert client.get(f"/api/v1/org/{vid}/design", headers=K).status_code == 200      # it may read
    body = {"typed": "cascade_chro", "to": "pooled", "reason": "w109r1 a job"}
    r = client.post(f"/api/v1/org/{vid}/design/roles/cascade_chro", json=body, headers=K)
    assert r.status_code == 403 and "never changes an organisation's design" in r.json()["detail"], r.text[:300]
    assert client.post(f"/api/v1/org/{vid}/design/reread", json={"change": "x"}, headers=K).status_code == 403
    assert not store.exists()
    assert client.post(f"/api/v1/org/{vid}/design/roles/cascade_chro", json=body, headers=H).status_code == 200


# ══ review 2: each departure from the item's text is said on its own row, not only in the build notes ═════════════
def test_g109_review2_each_departure_from_the_item_is_said_on_its_row():
    rows = {r["id"]: r for r in json.loads((ROOT / "docs" / "FOLLOWUPS.json").read_text(encoding="utf-8"))["items"]
            if r.get("id") in ("FU-3143", "FU-3146", "FU-3148")}
    #  wave4's draft row 4152's ACCEPT (a pooled role's run writes only to the requesting entity): no pooled run exists yet
    assert "not built here" in rows["FU-3143"]["why"] and "G110" in rows["FU-3143"]["why"], rows["FU-3143"]["why"]
    #  wave4's draft row 4154: a proposal filed as a commission, by a periodic job kind
    assert "not a commission" in rows["FU-3146"]["why"], rows["FU-3146"]["why"]
    #  wave4's draft row 4156: retiring a role through P3.26's turnover
    assert "P3.26" in rows["FU-3148"]["why"] and "not built here" in rows["FU-3148"]["why"], rows["FU-3148"]["why"]


def test_g109_review2_a_person_filling_a_seat_through_the_route_files_the_re_reads_proposals(client, store,
                                                                                               monkeypatch, tmp_path):
    """FU-3146 says a person's fill (people.fill_seat) triggers the re-read: driven through the route, not by calling
    design.reread by hand. The proposals are filed; no state changes."""
    from agentic_core.api import people
    from agentic_core.auth import core, review_accounts as ra
    from agentic_core.org import design
    monkeypatch.setattr(people, "_seats_path", lambda: tmp_path / "seats.json")
    monkeypatch.setenv("AUTH_ENABLED", "true")
    pw = "w109 a made-up password"
    acct, why = ra.make(f"g109-fill-{uuid.uuid4().hex[:6]}", mode=ra.ADULT, hashed=core._pwd_ctx.hash(pw))
    assert why is None, why
    t = client.post("/api/v1/auth/token", data={"username": acct["username"], "password": pw})
    assert t.status_code == 200, t.text[:200]
    h = {"Authorization": f"Bearer {t.json()['access_token']}"}
    vid = _establish(client, BAKERY, headers=h)
    before = _states(design.current(_load(vid)))
    r = client.put(f"/api/v1/people/{vid}/seats/cascade_cfo/fill", json={"kind": "person", "label": "Made Up"},
                   headers=h)
    assert r.status_code == 200, r.text[:300]
    now = design.current(_load(vid))
    ids = {p["seat_id"] for p in now["proposals"] if "a person filled seat" in p["on"]}
    assert {"cascade_chro", "coe_people_operations"} <= ids, now["proposals"]
    assert _states(now) == before and now["history"] == []
