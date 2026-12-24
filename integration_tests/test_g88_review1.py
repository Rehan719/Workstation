"""Review 1 of merged round G88 (security): A PERSON'S STOP OF THEIR OWN ENTITY, AND A PEER LISTING THEIR ENTITY, READ
THE ENTITY'S RECORD. The Centre's acts asked owner_ids.is_owner with the entity's ID, but is_owner takes the entity's
RECORD (bound() reads its owner_account_id); given an id it answered no for everyone, so with sign-in on an entity's
own owner could never stop it and a peer listing an entity was "not listed" even to its owner. G88's own guard stood
in a made-up is_owner keyed by id, so it never met the real one. These guards use real entity records under tmp and
the real is_owner: the owner stops their entity, another person and an administrator meet the unknown entity's answer,
and an administrator moves a peer listing an entity they own but not one listing another's. Nothing connects outward."""
from __future__ import annotations

import json
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "integration_tests"))

from test_g88_centre_acts import _centre, _peer, g88  # noqa: E402,F401 - g88: G88's own fixture, used below
from agentic_core.auth import owner_ids as _oi  # noqa: E402

from agentic_core.ops import scope as _scope  # noqa: E402

_REAL_IS_OWNER, _REAL_OWNS = _oi.is_owner, _scope.owns   # read before G88's fixture stands made-up ones in

ENT_ANN = "vsb-00000008a1"
ENT_ADM = "vsb-00000008a2"


@pytest.fixture
def real(g88, monkeypatch, tmp_path):
    """G88's own stores under tmp, sign-in on, with the REAL is_owner reading entity records under tmp."""
    from agentic_core.api import vsb
    from agentic_core.auth import owner_ids
    gen = g88
    monkeypatch.setattr(owner_ids, "is_owner", _REAL_IS_OWNER)
    monkeypatch.setattr(_scope, "owns", _REAL_OWNS)
    store = tmp_path / "g88r1_vsb"
    store.mkdir()
    monkeypatch.setattr(vsb, "_VSB_STORE", store)
    P = gen["people"]
    for vid, who in ((ENT_ANN, P["ann"]), (ENT_ADM, P["adm"])):
        (store / f"{vid}.json").write_text(json.dumps({"vsb_id": vid, "owner_id": who["username"],
                                                       owner_ids.ENTITY_ACCOUNT: who["user_id"]}), encoding="utf-8")
    return gen


def test_g88r1_an_entitys_own_owner_stops_it_and_no_one_else_does(real, monkeypatch):
    from agentic_core import holds
    from agentic_core.interop import stop
    P = real["people"]
    monkeypatch.setattr(holds, "is_open", lambda h, u: h == "H66")      # the hold stood open, as G88's guard does
    who = {"now": P["ann"]}
    c = _centre(who)
    r = c.post("/api/v1/interop/centre/stop", json={"scope": f"entity:{ENT_ANN}", "typed": f"entity:{ENT_ANN}"})
    assert r.status_code == 200, r.text
    assert stop.refusal(entity=ENT_ANN) is not None
    n = len(stop.rows())
    #  an administrator, and another person, meet the unknown entity's answer; nothing written
    who["now"] = P["adm"]
    r = c.post("/api/v1/interop/centre/stop", json={"scope": f"entity:{ENT_ANN}", "typed": f"entity:{ENT_ANN}"})
    assert r.status_code == 404 and len(stop.rows()) == n, r.text
    who["now"] = P["ann"]
    r = c.post("/api/v1/interop/centre/stop", json={"scope": f"entity:{ENT_ADM}", "typed": f"entity:{ENT_ADM}"})
    assert r.status_code == 404 and len(stop.rows()) == n, r.text
    #  an entity that does not exist is no one's
    r = c.post("/api/v1/interop/centre/stop", json={"scope": "entity:vsb-00000008ff", "typed": "entity:vsb-00000008ff"})
    assert r.status_code == 404 and len(stop.rows()) == n, r.text


def test_g88r1_an_administrator_moves_a_peer_listing_their_own_entity_never_one_listing_anothers(real, monkeypatch):
    from agentic_core.interop import peers
    from agentic_core.mcp import grants as G
    P = real["people"]
    monkeypatch.setattr(G, "scope_allowed", lambda *a, **k: None)
    c = _centre({"now": P["adm"]})
    mine = _peer(P["adm"], entities=[ENT_ADM])
    theirs = _peer(P["adm"], entities=[ENT_ANN])
    r = c.post(f"/api/v1/interop/centre/peers/{mine['id']}/move", json={"move": "assess", "typed": f"assess {mine['id']}"})
    assert r.status_code == 200 and r.json()["peer"]["state"] == "assessed", r.text
    r = c.post(f"/api/v1/interop/centre/peers/{theirs['id']}/move",
               json={"move": "assess", "typed": f"assess {theirs['id']}"})
    assert r.status_code == 404 and peers.stored_state(peers.peer(theirs["id"])) == "discovered", r.text


@pytest.mark.parametrize("named", ["unset", "missing", "not_admin"])
def test_g88r1_the_owners_one_act_is_refused_when_the_owner_is_unset_missing_or_not_an_administrator(
        real, monkeypatch, named):
    """The departure (the Owner = the administrator holding WORKSTATION_OWNER_ID's name): unset, a name no account
    holds, or a name a non-administrator holds, and no account is the Owner's: every administrator is refused."""
    from agentic_core.ops import immune_approvals as IA
    P = real["people"]
    if named == "unset":
        monkeypatch.delenv("WORKSTATION_OWNER_ID")
    elif named == "missing":
        monkeypatch.setenv("WORKSTATION_OWNER_ID", "g88r1-no-such-account")
    else:
        monkeypatch.setenv("WORKSTATION_OWNER_ID", P["ann"]["username"])
    for p in (P["owner"], P["adm"], P["ann"]):
        assert IA.owner_refusal(p) is not None, (named, p["role"])
