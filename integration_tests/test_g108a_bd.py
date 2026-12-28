"""G108a (P18.2 part 1, "Business Development nested in the organisational cascade"): the CBDO, the Business
Development Centre, the Board's oversight, the seventeen steps as states on the existing commissions, and no outbound
act. Rows FU-3162 (the CBDO active for Workstation and in each entity's design, activated by a person; the centre's
units as catalogue roles; the Director of Strategy's recorded oversight; Genesis drafts the path for a new concept),
FU-3163 (an opportunity is a commission carrying its seventeen steps, each move recorded with its evidence), FU-3164
(the owner's authorisation is a person's typed-back act, and nothing after it moves without it), FU-3165 (the role
split: a step moves only by its lead seat or that seat's officer, active or pooled here) and FU-3166 (no outbound act:
drafts only, no contact detail, made-up parties only until the Owner rules on FU-2922).

Made-up concepts, parties and records only, in this test's own data root; sign-in is set by monkeypatch in this process
only. Nothing connects outward, decides, releases a hold, moves money or deletes an entity. No switch is flipped."""
from __future__ import annotations

import json
import pathlib
import re
import socket
import sys
import threading
import uuid

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "integration_tests"))

from test_mvp_spine import client  # noqa: E402,F401
from test_g109_designer import BAKERY, TUTORS, _cca, _establish, _load  # noqa: E402

#  the seat that moves each step of the made-up bakery (its BD centre is latent at birth, so the CBDO, active by its
#  record, moves the steps its centre's units lead)
WALK = (("opportunity", "cascade_cbdo"), ("research", "cascade_cbdo"), ("customer_discovery", "cascade_cbdo"),
        ("validation", "cascade_cbdo"), ("competition", "cascade_cbdo"), ("value_proposition", "cascade_cbdo"),
        ("business_model", "cascade_cbdo"), ("product_service_design", "cascade_cpo"),
        ("pricing_unit_economics", "cascade_cfo"), ("go_to_market", "cascade_cbdo"))
AFTER = (("acquisition", "cascade_cmo"), ("onboarding_delivery", "cascade_coo"), ("success", "cascade_cco"),
         ("retention_expansion", "cascade_cco"), ("feedback", "cascade_cbdo"))


@pytest.fixture
def stores(monkeypatch, tmp_path):
    from agentic_core.api import commissions as cm
    from agentic_core.org import design
    monkeypatch.setattr(cm, "_store", lambda: tmp_path / "commissions.json")
    monkeypatch.setattr(design, "_path", lambda: tmp_path / "organisation_designs.json")
    monkeypatch.setenv("AUTH_ENABLED", "false")
    return tmp_path


def _open(client, vid, what="a made-up signal: households ask for an earlier loaf", **kw):
    r = client.post(f"/api/v1/org/{vid}/bd", json={"what": what, "evidence": "made-up notes of three asks", **kw})
    return r


def _mv(client, vid, cid, frm, to, seat=None, typed=None, ev="made-up evidence for the step", **kw):
    return client.post(f"/api/v1/org/{vid}/bd/{cid}/move", json={"from_step": frm, "to": to, "seat_id": seat,
                                                                 "evidence": ev, "typed": typed, **kw})


def _walk(client, vid, cid, frm="signals", steps=WALK):
    for to, seat in steps:
        r = _mv(client, vid, cid, frm, to, seat)
        assert r.status_code == 200, (to, r.text[:300])
        frm = to
    return frm


def _bakery(client):
    vid = _establish(client, BAKERY)
    r = _open(client, vid)
    assert r.status_code == 200, r.text[:300]
    return vid, r.json()["opportunity"]["commission_id"]


# ══ FU-3162: the CBDO, its centre, the Board's oversight, Genesis's drafts ══════════════════════════════════════════
def test_g108a_fu3162_the_cbdo_its_centre_and_the_boards_oversight_are_in_the_one_catalogue(client, stores):
    from agentic_core.api import commissions as cm
    from agentic_core.api import people, swarm
    from agentic_core.org import bd, design
    seats = {s["seat_id"]: s for s in swarm.catalogue()}
    assert seats["cascade_cbdo"]["parent"] == "cascade_ceo" and seats["cascade_cbdo"]["authority"]["decides"] is False
    assert "contact anyone outside" in seats["cascade_cbdo"]["authority"]["never"]
    units = [s for s in seats.values() if s.get("parent") == "coe_business_development"]
    assert seats["coe_business_development"]["sponsor"] == "cascade_cbdo" and len(units) >= 6
    assert any("business development" in o for o in seats[bd.BOARD_OVERSEER].get("oversees") or [])
    assert seats[bd.BOARD_OVERSEER]["tier"] == "board"
    assert bd.check() == [] and swarm.check_catalogue() == []
    #  no new director: the Board is the one it was
    from agentic_core.api import board
    assert {d["id"] for d in board._BOARD} == {s for s, x in seats.items() if x["tier"] == "board"}
    #  active for Workstation (its own roster); in each entity's design by its record, activated by a person
    assert bd.cbdo("platform", None)["state"] == "active"
    assert next(s for s in people.platform_roster_seats() if s["seat_id"] == "cascade_cbdo")["state"] == "A"
    vid = _establish(client, BAKERY)
    v = _load(vid)
    assert bd.cbdo(vid, v)["state"] == "active"
    tv = _establish(client, TUTORS)
    t = _load(tv)
    assert bd.cbdo(tv, t)["state"] == "latent"
    url = f"/api/v1/org/{tv}/design/roles/cascade_cbdo"
    assert client.post(url, json={"typed": "cascade_cbdo", "to": "active", "reason": "w108a the owner's act"}).status_code == 409
    ok = client.post(url, json={"typed": "cascade_cbdo", "to": "active", "reason": "w108a the owner's act", "cca_id": _cca(tv, "cascade_cbdo")})
    assert ok.status_code == 200, ok.text[:300]
    assert bd.cbdo(tv, _load(tv))["state"] == "active"
    #  Genesis drafted the path for the concept: seventeen steps, drafts labelled, read from the record, and no
    #  commission opened at birth
    gp = v["business_development"]
    assert [r["step"] for r in gp["path"]] == list(bd.STEP_IDS) and len(gp["path"]) == 17
    before = [r for r in gp["path"] if r["step"] in bd.STEP_IDS[:bd.AUTH_AT]]
    assert all(r["draft"]["label"] == "draft" for r in before)
    quoted = [r["draft"]["text"] for r in before if r["draft"]["from"]]
    blob = " ".join(BAKERY[k] for k in ("problem", "concept", "design", "commercialisation"))
    assert quoted and all(q in blob for q in quoted)
    assert all(r["draft"] is None for r in gp["path"][bd.AUTH_AT:])
    assert gp["cbdo_state"] == "active" and "nothing" in gp["outbound"]
    assert cm.for_entity(vid) == []
    got = client.get(f"/api/v1/org/{vid}/bd").json()
    assert got["genesis_path"] == gp and got["board_oversight"]["seat_id"] == "dir_strategy"


# ══ FU-3163: the seventeen steps on one commission, each move with its evidence ═════════════════════════════════════
def test_g108a_fu3163_an_opportunity_is_a_commission_moving_through_the_seventeen_steps(client, stores):
    from agentic_core.api import commissions as cm
    from agentic_core.org import bd
    vid, cid = _bakery(client)
    c = cm.read_all()["commissions"][cid]
    assert c["source"]["kind"] == "bd_opportunity" and c["scope"] == vid and c["state"] == "proposed"
    assert c["bd"]["step"] == "signals" and c["kind"] == "organisation"
    assert len(bd.STEPS) == 17 and bd.STEP_IDS[bd.AUTH_AT] == "owner_authorisation"
    #  the step read must be the step now; only the next step
    assert _mv(client, vid, cid, "research", "customer_discovery", "cascade_cbdo").json()["detail"]["refused"] == \
        "STATE_CHANGED"
    r = _mv(client, vid, cid, "signals", "research", "cascade_cbdo")
    assert r.status_code == 409 and r.json()["detail"]["refused"] == "TRANSITION_NOT_ALLOWED"
    assert _mv(client, vid, cid, "signals", "opportunity", "cascade_cbdo", ev=" ").status_code == 422
    at = _walk(client, vid, cid)
    assert at == "go_to_market"
    c = cm.read_all()["commissions"][cid]
    h = c["bd"]["history"]
    assert [x["to"] for x in h] == ["signals"] + [s for s, _ in WALK]
    assert all(x["evidence"] and x.get("output", {}).get("label") == "draft" for x in h)
    assert all(x["output"]["sent"] is False for x in h)
    pr = next(x for x in h if x["to"] == "pricing_unit_economics")
    assert "price_terms_version" in pr["reads"]
    assert c["state"] == "proposed"                    # the commission's own states are unchanged by the path
    listed = client.get(f"/api/v1/org/{vid}/bd").json()["opportunities"]
    assert [o["commission_id"] for o in listed] == [cid] and listed[0]["next"]["step"] == "owner_authorisation"
    #  withdrawn by a person: kept, moving no further
    assert _mv(client, vid, cid, "go_to_market", "withdrawn").status_code == 200
    assert _mv(client, vid, cid, "withdrawn", "owner_authorisation", typed=cid).status_code == 409
    assert cid in cm.read_all()["commissions"]


# ══ FU-3164: the owner's authorisation, a person's typed-back act; nothing after it without it ═════════════════════
def test_g108a_fu3164_nothing_after_the_owners_authorisation_moves_without_a_persons_typed_back_act(client, stores):
    from agentic_core.api import commissions as cm
    from agentic_core.config import atomic_write_json
    from agentic_core.org import bd
    vid, cid = _bakery(client)
    _walk(client, vid, cid)
    assert _mv(client, vid, cid, "go_to_market", "acquisition", "cascade_cmo").json()["detail"]["refused"] == \
        "TRANSITION_NOT_ALLOWED"
    #  a machine never authorises (in process, as a service identity, an AI account, a loop principal)
    v = _load(vid)
    for who in ({"user_id": "u-si", "service_identity": True}, {"user_id": "u-ai", "is_ai": True},
                {"user_id": "u-ek", "account_kind": "entity_service_identity"}):
        with pytest.raises(bd.Refused) as e:
            bd.move(vid, v, cid, "go_to_market", "owner_authorisation", None, "made-up", who, typed=cid)
        assert e.value.status == 403 and e.value.word == "MACHINE"
    r = _mv(client, vid, cid, "go_to_market", "owner_authorisation", typed="cm-000000000000")
    assert r.status_code == 422 and r.json()["detail"]["refused"] == "TYPED_BACK"
    #  a forged step (the store's step field set to the authorisation, with no person's act on the path): refused
    d = cm.read_all()
    d["commissions"][cid]["bd"]["step"] = "owner_authorisation"
    atomic_write_json(cm._store(), d)
    r = _mv(client, vid, cid, "owner_authorisation", "acquisition", "cascade_cmo")
    assert r.status_code == 409 and r.json()["detail"]["refused"] == "NOT_AUTHORISED", r.text[:300]
    d["commissions"][cid]["bd"]["step"] = "go_to_market"
    atomic_write_json(cm._store(), d)
    #  the person's act, typed back: then the steps after it, drafts only
    r = _mv(client, vid, cid, "go_to_market", "owner_authorisation", typed=cid)
    assert r.status_code == 200 and r.json()["authorisation"] is True, r.text[:300]
    rec = r.json()["recorded"]
    assert rec["person"] is True and rec["typed_back"] is True and rec["seat_id"] is None
    at = _walk(client, vid, cid, "owner_authorisation", AFTER[:1])
    acq = cm.read_all()["commissions"][cid]["bd"]["history"][-1]
    assert acq["output"]["label"] == "draft" and acq["output"]["sent"] is False and acq["output"]["contacts"] == 0
    #  a return before the authorisation voids it: forward again needs a fresh person's act
    assert _mv(client, vid, cid, at, "pricing_unit_economics", ev="rework: a made-up cost moved").status_code == 200
    assert bd.authorisation(cm.read_all()["commissions"][cid]) is None
    _walk(client, vid, cid, "pricing_unit_economics", WALK[-1:])
    d = cm.read_all()
    d["commissions"][cid]["bd"]["step"] = "owner_authorisation"
    atomic_write_json(cm._store(), d)
    assert _mv(client, vid, cid, "owner_authorisation", "acquisition", "cascade_cmo").json()["detail"]["refused"] \
        == "NOT_AUTHORISED"
    d["commissions"][cid]["bd"]["step"] = "go_to_market"
    atomic_write_json(cm._store(), d)
    assert _mv(client, vid, cid, "go_to_market", "owner_authorisation", typed=cid).status_code == 200
    _walk(client, vid, cid, "owner_authorisation", AFTER)
    assert cm.read_all()["commissions"][cid]["bd"]["step"] == "feedback"


# ══ FU-3165: the role split ═════════════════════════════════════════════════════════════════════════════════════════
def test_g108a_fu3165_a_cmo_never_moves_a_business_development_step_and_a_latent_seat_moves_nothing(client, stores):
    from agentic_core.api import commissions as cm
    from agentic_core.org import bd
    vid, cid = _bakery(client)
    before = json.dumps(cm.read_all(), sort_keys=True)
    for to, seat in (("opportunity", "cascade_cmo"), ("opportunity", "cascade_cfo"), ("opportunity", "cascade_ceo"),
                     ("opportunity", "dir_strategy"), ("opportunity", None)):
        r = _mv(client, vid, cid, "signals", to, seat)
        assert r.status_code == 403 and r.json()["detail"]["refused"] == "ROLE_SPLIT", (seat, r.text[:200])
    assert json.dumps(cm.read_all(), sort_keys=True) == before          # nothing written
    _walk(client, vid, cid, steps=WALK[:8])
    r = _mv(client, vid, cid, "product_service_design", "pricing_unit_economics", "cascade_cbdo")
    assert r.status_code == 403 and r.json()["detail"]["refused"] == "ROLE_SPLIT"      # the CBDO sets no price
    for step_id in bd.STEP_IDS:
        s = bd.step(step_id)
        if s["function"] == "business_development":
            assert not bd.may_move("cascade_cmo", step_id)
    #  a unit latent here moves nothing; the CBDO latent in another entity: nothing opens there
    r = _mv(client, vid, cid, "product_service_design", "pricing_unit_economics", "cascade_cfo")
    assert r.status_code == 200
    tv = _establish(client, TUTORS)
    r = _open(client, tv)
    assert r.status_code == 409 and r.json()["detail"]["refused"] == "SEAT_LATENT"


# ══ FU-3166: no outbound act; made-up parties only ══════════════════════════════════════════════════════════════════
def test_g108a_fu3166_nothing_contacts_anyone_and_a_real_party_is_refused(client, stores, monkeypatch):
    from agentic_core.api import commissions as cm
    from agentic_core.customers import records as rc
    from agentic_core.org import bd
    vid = _establish(client, BAKERY)
    v = _load(vid)
    #  a real party: a customer id that is no made-up record of this entity, an inline party not marked made-up
    for kw in ({"customer_ids": ["cu-000000000000"]}, {"parties": [{"name": "a party", "made_up": False}]},
               {"parties": [{"name": "a party"}]}, {"parties": [{"name": "x", "made_up": True, "email": "x"}]}):
        r = _open(client, vid, **kw)
        assert r.status_code == 422 and r.json()["detail"]["refused"] == "REAL_PARTY", (kw, r.text[:200])
    with pytest.raises(rc.CustomerRefused):
        rc.add(vid, {"name": "a party", "made_up": False}, "made-up")
    cu = rc.add(vid, {"name": "A made-up household", "made_up": True}, "made-up")
    #  a record not marked made-up (planted in the store as a real one would be): never named by an opportunity
    doc = rc.read(vid)
    doc["customers"]["cu-0000000000aa"] = {"customer_id": "cu-0000000000aa", "vsb_id": vid, "made_up": False,
                                           "name": "a planted record"}
    rc.write(vid, doc)
    r = _open(client, vid, customer_ids=["cu-0000000000aa"])
    assert r.status_code == 422 and r.json()["detail"]["refused"] == "REAL_PARTY", r.text[:200]
    #  a contact detail in the evidence
    for ev in ("write to someone@example.org", "see https://example.org/x", "ring +44 20 7946 0000"):
        r = _open(client, vid, what=f"made-up {uuid.uuid4().hex[:4]}", evidence=ev)
        assert r.status_code == 422 and r.json()["detail"]["refused"] == "CONTACT_DETAIL", (ev, r.text[:200])
    #  G108a review 2: a source's date is no telephone number (it was refused as one), and a number beside it still is
    for ev in ("a made-up survey, 2026-11-03", "made-up notes 2026-11-03 to 2026-12-01T09:30Z"):
        r = _open(client, vid, what=f"made-up {uuid.uuid4().hex[:4]}", evidence=ev)
        assert r.status_code == 200, (ev, r.text[:200])
    r = _open(client, vid, what=f"made-up {uuid.uuid4().hex[:4]}", evidence="2026-11-03 ring 020 7946 0000")
    assert r.status_code == 422 and r.json()["detail"]["refused"] == "CONTACT_DETAIL", r.text[:200]
    #  the whole path in process with every outward connection refused: nothing connects
    spy = []
    _real_connect, _real_pair = socket.socket.connect, socket.socketpair
    _in_pair = threading.local()

    def _pair(*a, **k):
        _in_pair.on = True
        try:
            return _real_pair(*a, **k)
        finally:
            _in_pair.on = False

    def no_connect(self, *a, **k):
        if getattr(_in_pair, "on", False):
            return _real_connect(self, *a, **k)
        spy.append(a)
        raise AssertionError("a connection was attempted")
    monkeypatch.setattr(socket.socket, "connect", no_connect)
    monkeypatch.setattr(socket.socket, "connect_ex", lambda self, *a, **k: no_connect(self, *a, **k))
    monkeypatch.setattr(socket, "create_connection", lambda *a, **k: no_connect(None, *a))
    monkeypatch.setattr(socket, "socketpair", _pair)
    c = bd.open_opportunity(vid, v, "a made-up opportunity", "made-up asks", None,
                            customer_ids=[cu["customer_id"]])
    frm = "signals"
    for to, seat in WALK:
        bd.move(vid, v, c["id"], frm, to, seat, "made-up", None)
        frm = to
    bd.move(vid, v, c["id"], frm, "owner_authorisation", None, "made-up", None, typed=c["id"])
    frm = "owner_authorisation"
    for to, seat in AFTER:
        out = bd.move(vid, v, c["id"], frm, to, seat, "made-up", None)
        assert out["recorded"]["output"]["sent"] is False and "nothing outbound" in out["recorded"]["output"]["outbound"]
        frm = to
    assert spy == []
    monkeypatch.undo()
    assert cm.read_all is not None
    #  the source: no step that contacts, no sending or network module, no outward verb
    src = (ROOT / "agentic_core" / "org" / "bd.py").read_text(encoding="utf-8")
    assert not re.search(r"^\s*(import|from)\s+(socket|smtplib|urllib|http\.client|httpx|requests|aiohttp)\b", src,
                         re.M)
    assert not {"contacted", "sent", "emailed", "posted", "called"} & set(bd.STEP_IDS)
    assert not any(re.search(r"\b(send|post|mail|publish)\w*\(", line) for line in src.splitlines()
                   if not line.lstrip().startswith("#"))
    #  the routes the platform serves, read whole (W3549: bd.py alone was read, so a send route in api/org.py passed):
    #  the BD routes are these six, and no word of one, in its path or its function's name, contacts or sends
    from agentic_core.api import org as org_api
    bd_routes = {(m, r.path, r.endpoint.__name__) for r in [*client.app.routes, *org_api.router.routes]
                 if {"bd", "bdp"} & set(getattr(r, "path", "").split("/")) for m in getattr(r, "methods", None) or ()}
    outward = re.compile(r"^(?:send|sent|contact|email|mail|message|sms|text|call|dial|ring|phone|invite|outreach|reach|"
                         r"publish|post|share|notify|deliver|dispatch|submit|forward|reply|approach|pitch)")
    for m, path, name in bd_routes:
        words = [w for w in re.split(r"[^a-z]+", re.sub(r"\{[^}]*\}", "", path).lower() + " " + name.lower()) if w]
        assert not [w for w in words if outward.match(w)], f"a BD route contacts or sends: {m} {path} ({name})"
    assert {(m, p) for m, p, _ in bd_routes if "/bd" in p and "/bdp" not in p} == {
        ("GET", "/api/v1/org/{vsb_id}/bd"), ("POST", "/api/v1/org/{vsb_id}/bd"),
        ("POST", "/api/v1/org/{vsb_id}/bd/{commission_id}/move"),
        ("POST", "/api/v1/org/{vsb_id}/bd/{commission_id}/records"),
        ("GET", "/api/v1/org/{vsb_id}/bd/measures"), ("POST", "/api/v1/org/{vsb_id}/bd/plan")}, "a BD route is new: read it"


# ══ isolation: an entity's path to its founder; Workstation's to an administrator ══════════════════════════════════
def test_g108a_isolation_another_person_meets_an_unknown_ids_answer(client, monkeypatch, tmp_path):
    from test_g17_org import _done, _world
    W = _world(client, monkeypatch, tmp_path, "g108a")
    H, ea, beta = W["H"], W["ea"], W["beta"]
    try:
        none = client.get("/api/v1/org/vsb-no-such-entity-0/bd", headers=H["ann"])
        assert none.status_code == 404
        for who in ("q", "r", "bo", "adm"):
            for r in (client.get(f"/api/v1/org/{ea}/bd", headers=H[who]),
                      client.post(f"/api/v1/org/{ea}/bd", headers=H[who],
                                  json={"what": "made-up", "evidence": "made-up"}),
                      client.post(f"/api/v1/org/{ea}/bd/cm-000000000000/move", headers=H[who],
                                  json={"from_step": "signals", "to": "opportunity", "evidence": "made-up"})):
                assert r.status_code == 404 and "No entity" in r.text, (who, r.status_code, r.text[:200])
        assert client.get(f"/api/v1/org/{ea}/bd", headers=H["ann"]).status_code == 200
        #  Workstation's own: an administrator only
        for who in ("ann", "q", "r"):
            assert client.get("/api/v1/org/platform/bd", headers=H[who]).status_code == 404
        got = client.get("/api/v1/org/platform/bd", headers=H["adm"])
        assert got.status_code == 200 and got.json()["cbdo"]["state"] == "active"
        r = client.post("/api/v1/org/platform/bd", headers=H["adm"],
                        json={"what": "a made-up signal for Workstation", "evidence": "made-up"})
        assert r.status_code == 200, r.text[:300]
        pc = r.json()["opportunity"]["commission_id"]
        #  another scope's commission id is not found under this entity
        r = client.post(f"/api/v1/org/{beta}/bd/{pc}/move", headers=H["r"],
                        json={"from_step": "signals", "to": "opportunity", "seat_id": "cascade_cbdo",
                              "evidence": "made-up"})
        assert r.status_code == 404
    finally:
        _done(W)


# ══ review 1 (G108a): erased with the person; a contact detail however it is written ════════════════════════════════
def test_g108ar1_an_opportunitys_path_is_erased_with_the_person_who_moved_it(client, stores):
    from agentic_core.api import commissions as cm
    from agentic_core.org import bd
    vid = _establish(client, BAKERY)
    v = _load(vid)
    who = {"user_id": "u-g108ar1-made-up", "username": "g108ar1-made-up"}
    c = bd.open_opportunity(vid, v, "a made-up opportunity", "made-up words of the person", who,
                            inline=[{"name": "a made-up household", "made_up": True}])
    bd.move(vid, v, c["id"], "signals", "opportunity", "cascade_cbdo", "more made-up words", who)
    pc = bd.open_opportunity(bd.PLATFORM, None, "a made-up signal for Workstation", "made-up words", who)
    assert cm.erase_hook(who["username"], who) >= 2
    d = cm.read_all()["commissions"]
    blob = json.dumps([d[c["id"]], d[pc["id"]]])
    for kept in ("u-g108ar1-made-up", "made-up words", "a made-up household"):
        assert kept not in blob, kept
    assert d[c["id"]]["bd"]["step"] == "opportunity" and len(d[c["id"]]["bd"]["history"]) == 2   # nothing deleted


def test_g108ar1_a_contact_detail_is_refused_however_it_is_written(client, stores):
    vid = _establish(client, BAKERY)
    for ev in ("ring 07700/900123", "write to someone\uff20example.org", "see example.org/page",
               "ring \uff10\uff17\uff17\uff10\uff10 \uff19\uff10\uff10\uff11\uff12\uff13"):
        r = _open(client, vid, what=f"made-up {uuid.uuid4().hex[:4]}", evidence=ev)
        assert r.status_code == 422 and r.json()["detail"]["refused"] == "CONTACT_DETAIL", (ev, r.text[:200])
    assert _open(client, vid).status_code == 200


# ══ review 2: what G108a leaves unwired is said on its row, not only in the build notes ═══════════════════════════
def test_g108a_review2_the_unwired_seat_jobs_are_said_on_a_row():
    rows = {r["id"]: r for r in json.loads((ROOT / "docs" / "FOLLOWUPS.json").read_text(encoding="utf-8"))["items"]
            if str(r.get("id", "")).startswith("FU-316")}
    why = rows["FU-3163"]["why"]
    #  a seat's job (G110a) does not yet move a business development step: G110b's and G108b's
    assert "Not wired yet" in why and "G110b" in why and "G108b" in why, why
