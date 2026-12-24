"""Merged round G88 (P7.6, P8.9, P17.33): PEOPLE'S ACTS ON THE CENTRES. A person's scoped stop and an administrator's
peer moves on the Collaboration tab (FU-2971, FU-2841), the reviewer-safe reads of the Agent Card and of the capability
lifecycle (FU-2854, FU-2974), the Owner's one act for the day's held immune defences on Change Control's page
(FU-2942), and a typed recovery action queued, a lever's rollback and its verification by another person (FU-2941).

Every act is a verified person's, held with the one Centre page (H66), refused to a machine (a loop principal), refused
across entities, and no read carries evidence text. Each guard drives the routes through FastAPI's test client with the
caller stood in (the routes' own checks run unchanged), on made-up stores under tmp; sign-in is turned on by monkeypatch
in this process only. Nothing connects outward and nothing reaches a model."""
from __future__ import annotations

import ast
import asyncio
import json
import pathlib
import re
import sys
import uuid

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
ENT_MINE = "vsb-0000000881"
ENT_THEIRS = "vsb-0000000882"
LOOP = {"username": "g88-loop", "user_id": "g88-loop-id", "role": "loop", "account_kind": "loop_principal",
        "made_by": "python -m agentic_core.auth.loop_principals", "loop_role": "builder"}


@pytest.fixture
def g88(monkeypatch, tmp_path):
    """The one ledger, the jobs, ATS's records and Change Control under tmp; sign-in on with made-up accounts."""
    from agentic_core.api import change_control as CC
    from agentic_core.auth import core, loop_principals
    from agentic_core.mcp import grants as G
    from agentic_core.ops import alerts, approvals, run, verify
    from agentic_core.organism import jobs
    from agentic_core.organism import reconfiguration as R
    if not core._AUTH_DEPS_OK:
        pytest.skip("auth crypto deps not installed")
    monkeypatch.setattr(G, "ledger_path", lambda: tmp_path / "g88_grants.json")
    monkeypatch.setattr(jobs, "jobs_dir", lambda: tmp_path / "g88_jobs")
    (tmp_path / "g88_jobs").mkdir()
    for mod, name in ((alerts, "alerts"), (approvals, "approvals"), (run, "runs"), (verify, "vrf")):
        monkeypatch.setattr(mod, "store_path", lambda n=name: tmp_path / f"g88_{n}.json")
    monkeypatch.setattr(CC, "_CCA_STORE", tmp_path / "g88_cca")
    (tmp_path / "g88_cca").mkdir()
    monkeypatch.setattr(CC, "_log_decision", lambda e: True)
    monkeypatch.setattr(CC, "_log_decision_on", lambda *a, **k: True)
    monkeypatch.setattr(R, "_CONFIG_STORE", tmp_path / "g88_organism_config.json")
    monkeypatch.setattr(R, "_CONFIG_HISTORY", tmp_path / "g88_organism_config_history.json")
    store = tmp_path / "g88_users.json"
    monkeypatch.setattr(core, "_USER_STORE", store)
    monkeypatch.setattr(core, "_ATTEMPTS", {})
    run_ = uuid.uuid4().hex[:6]
    people = {}
    for k, role in (("owner", "admin"), ("adm", "admin"), ("ann", "user"), ("rev", "reviewer")):
        n = f"g88-{k}-{run_}"
        people[k] = {"username": n, "user_id": str(uuid.uuid4()), "role": role}
    store.write_text(json.dumps({p["username"]: {**p, "hashed_password": "made-up", "created_at": "2026-12-23T00:00:00Z",
                                                 "api_keys": []} for p in people.values()}), encoding="utf-8")
    monkeypatch.setenv("AUTH_ENABLED", "true")
    monkeypatch.setenv("WORKSTATION_OWNER_ID", people["owner"]["username"])
    monkeypatch.setattr(loop_principals, "is_loop_principal",
                        lambda u: isinstance(u, dict) and u.get("account_kind") == "loop_principal")
    owned = {ENT_MINE: people["ann"]["user_id"], ENT_THEIRS: people["adm"]["user_id"]}
    from agentic_core.auth import owner_ids
    monkeypatch.setattr(owner_ids, "is_owner", lambda u, v: isinstance(u, dict) and owned.get(v) == u.get("user_id"))
    #  review 1: the Centre's acts ask by the entity's id through ops.scope.owns (is_owner takes the entity's record)
    from agentic_core.ops import scope
    monkeypatch.setattr(scope, "owns", lambda u, v: isinstance(u, dict) and owned.get(v) == u.get("user_id"))
    return {"people": people, "tmp": tmp_path, "mp": monkeypatch}


def _client(routers, who):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from agentic_core.auth.core import get_current_user
    app = FastAPI()
    for r in routers:
        app.include_router(r)
    app.dependency_overrides[get_current_user] = lambda: who["now"]
    return TestClient(app)


def _centre(who):
    from agentic_core.api import centre_acts
    return _client([centre_acts.router], who)


def _peer(account, entities=()):
    from agentic_core.interop import peers
    return peers.add("Made up peer", "protocol_peer", ["A2A"], entities=list(entities), account=account)


# ══ FU-2971 (P17.33): a person's scoped stop, the scope typed back; no lift ══════════════════════════════════════════
def test_fu2971_a_persons_stop_is_typed_back_recorded_with_who_and_when_held_and_refused_to_a_machine_and_across_entities(
        g88, monkeypatch):
    """FU-2971 ACCEPT: the Collaboration tab offers a person's stop of one peer, one protocol, one entity or all, with
    the typed-back confirmation, recorded with who and when; no lift from the page; a machine refused. The rendered test
    (CentreActs.test.tsx) waits for its words in light and dark. Also: the hold (H66) refuses an account it does not
    open for; a stop of all is an administrator's; an entity is stopped only by its owner, anyone else (an administrator
    included) meets the unknown entity's answer; a review account reads and makes no act."""
    from agentic_core import holds
    from agentic_core.interop import stop
    P = g88["people"]
    who = {"now": P["adm"]}
    c = _centre(who)
    #  the typed-back confirmation: a scope not typed back exactly is refused and nothing is written
    r = c.post("/api/v1/interop/centre/stop", json={"scope": "protocol:A2A", "typed": "protocol:a2a"})
    assert r.status_code == 409 and stop.rows() == [], r.text
    r = c.post("/api/v1/interop/centre/stop", json={"scope": "protocol:A2A", "typed": "protocol:A2A"})
    assert r.status_code == 200, r.text
    rec = stop.rows()[-1]
    assert rec["scope"] == "protocol:A2A" and rec["made_at"] and rec["made_by"] == f"account {P['adm']['user_id']}", rec
    assert P["adm"]["username"] not in json.dumps(rec), "the stop's record names the person"
    assert stop.refusal(protocol="A2A") is not None
    assert "lift" in r.json()["said"] and "terminal" in r.json()["said"]
    #  a peer the administrator listed is stopped (and suspended by it); one listing another's entity is not theirs
    pe = _peer(P["adm"])
    r = c.post("/api/v1/interop/centre/stop", json={"scope": f"peer:{pe['id']}", "typed": f"peer:{pe['id']}"})
    assert r.status_code == 200, r.text
    #  an ordinary account: all, a protocol and a peer are an administrator's; an entity only its owner's
    who["now"] = P["ann"]
    monkeypatch.setattr(holds, "is_open", lambda h, u: h == "H66")      # the hold stood open, to drive what follows
    n = len(stop.rows())
    for scope in ("all", "protocol:MCP", f"peer:{pe['id']}"):
        r = c.post("/api/v1/interop/centre/stop", json={"scope": scope, "typed": scope})
        assert r.status_code == 403, (scope, r.text)
    r = c.post("/api/v1/interop/centre/stop", json={"scope": f"entity:{ENT_THEIRS}", "typed": f"entity:{ENT_THEIRS}"})
    assert r.status_code == 404 and len(stop.rows()) == n, r.text
    r = c.post("/api/v1/interop/centre/stop", json={"scope": f"entity:{ENT_MINE}", "typed": f"entity:{ENT_MINE}"})
    assert r.status_code == 200 and stop.refusal(entity=ENT_MINE) is not None, r.text
    who["now"] = P["adm"]                                              # across entities: an administrator too
    r = c.post("/api/v1/interop/centre/stop", json={"scope": f"entity:{ENT_MINE}", "typed": f"entity:{ENT_MINE}"})
    assert r.status_code == 404, r.text
    #  a review account reads and makes no act; a machine is refused first
    who["now"] = P["rev"]
    r = c.post("/api/v1/interop/centre/stop", json={"scope": "all", "typed": "all"})
    assert r.status_code == 403 and "review account" in r.json()["detail"], r.text
    who["now"] = LOOP
    r = c.post("/api/v1/interop/centre/stop", json={"scope": "all", "typed": "all"})
    assert r.status_code == 403, r.text


def test_fu2971_the_hold_stands_before_the_act_and_no_route_lifts_a_stop(g88):
    """The stop is held with the one Centre page: an ordinary account the hold does not open for is answered 423 and
    nothing is written. No route of the module lifts: its source never calls stop.lift and names no lift path."""
    from agentic_core.interop import stop
    P = g88["people"]
    c = _centre({"now": P["ann"]})
    r = c.post("/api/v1/interop/centre/stop", json={"scope": f"entity:{ENT_MINE}", "typed": f"entity:{ENT_MINE}"})
    assert r.status_code == 423 and stop.rows() == [], r.text
    src = (ROOT / "agentic_core/api/centre_acts.py").read_text(encoding="utf-8")
    assert "stop.lift" not in src and "lift(" not in src
    assert not [p for p in re.findall(r'@router\.\w+\("([^"]+)"', src) if "lift" in p]


# ══ FU-2841 (P17.33): an administrator's peer moves ════════════════════════════════════════════════════════════════
def test_fu2841_an_administrator_moves_a_peer_typed_back_and_a_non_administrator_a_machine_and_sign_in_off_are_refused(
        g88, monkeypatch):
    """FU-2841 ACCEPT: with sign-in on the Collaboration Centre offers an administrator the moves (assess, review,
    suspend, retire), each a verified person's decision (never a model, loop or peer); the rendered test waits for its
    words in light and dark. The record keeps the role, never the name; "<move> <peer id>" is typed back; a peer listing
    an entity another account owns is answered as not listed; with sign-in off the page names the terminal."""
    from agentic_core import holds
    from agentic_core.interop import peers
    P = g88["people"]
    who = {"now": P["adm"]}
    c = _centre(who)
    pe = _peer(P["adm"])
    url = f"/api/v1/interop/centre/peers/{pe['id']}/move"
    r = c.post(url, json={"move": "assess", "typed": f"assess {pe['id'][:-1]}"})
    assert r.status_code == 409 and peers.state_of(peers.peer(pe["id"])) == "discovered", r.text
    r = c.post(url, json={"move": "assess", "typed": f"assess {pe['id']}"})
    assert r.status_code == 200 and r.json()["peer"]["state"] == "assessed", r.text
    r = c.post(url, json={"move": "suspend", "typed": f"suspend {pe['id']}"})
    assert r.status_code == 200 and r.json()["peer"]["state"] == "suspended", r.text
    rec = [x for x in peers.rows() if x["id"] == pe["id"]][0]
    hist = json.dumps(rec.get("state_history"))
    assert "an administrator" in hist and P["adm"]["username"] not in hist and P["adm"]["user_id"] not in hist
    #  review: suspended back to approved needs a trust (approval is protocol.peer_approve's): refused, nothing moved
    r = c.post(url, json={"move": "review", "typed": f"review {pe['id']}"})
    assert r.status_code == 409 and peers.stored_state(rec) == "suspended", r.text
    r = c.post(url, json={"move": "retire", "typed": f"retire {pe['id']}"})
    assert r.status_code == 200 and r.json()["peer"]["state"] == "revoked", r.text
    #  a non-administrator (the hold stood open), a review account and a machine are refused; nothing moves
    p2 = _peer(P["adm"])
    url2 = f"/api/v1/interop/centre/peers/{p2['id']}/move"
    monkeypatch.setattr(holds, "is_open", lambda h, u: h == "H66")
    for p, code in ((P["ann"], 403), (P["rev"], 403), (LOOP, 403)):
        who["now"] = p
        r = c.post(url2, json={"move": "suspend", "typed": f"suspend {p2['id']}"})
        assert r.status_code == code, (p.get("username"), r.text)
    assert peers.stored_state(peers.peer(p2["id"])) == "discovered"
    #  a peer listing an entity another account owns: answered as not listed
    from agentic_core.mcp import grants as G
    monkeypatch.setattr(G, "scope_allowed", lambda *a, **k: None)
    p3 = _peer(P["adm"], entities=[ENT_MINE])
    who["now"] = P["adm"]
    r = c.post(f"/api/v1/interop/centre/peers/{p3['id']}/move", json={"move": "assess", "typed": f"assess {p3['id']}"})
    assert r.status_code == 404 and peers.stored_state(peers.peer(p3["id"])) == "discovered", r.text
    #  sign-in off: the page refuses and names the terminal
    monkeypatch.setenv("AUTH_ENABLED", "false")
    monkeypatch.setattr(holds, "is_open", lambda h, u: True)
    r = c.post(url2, json={"move": "suspend", "typed": f"suspend {p2['id']}"})
    assert r.status_code == 403 and "terminal" in r.json()["detail"], r.text


# ══ FU-2854, FU-2974 (P17.33): the reviewer-safe reads ═════════════════════════════════════════════════════════════
def test_fu2854_fu2974_a_reviewer_reads_the_card_and_the_lifecycle_held_with_no_evidence_and_a_machine_is_refused(
        g88, monkeypatch):
    """FU-2854 ACCEPT: the Collaboration Centre shows the card to a reviewer read-only through a reviewer-safe route
    (the administrator's route still refuses them). FU-2974 ACCEPT: a reviewer-safe read of the lifecycle's states and
    bases, no evidence text (no evidence digest, no gap reference). Both held with the one Centre page (423 for an
    account the hold does not open for) and refused to a machine (403)."""
    from agentic_core import holds
    from agentic_core.api import agent_card, instrument_cell
    P = g88["people"]
    who = {"now": P["rev"]}
    c = _client([__import__("agentic_core.api.centre_acts", fromlist=["router"]).router, agent_card.router], who)
    monkeypatch.setattr(instrument_cell, "lifecycle_rows", lambda installed=None: [
        {"lead_id": "lead_g88", "kind": "model", "function": "made-up", "gap_ref": "made-up gap words",
         "state": "held", "basis": "made-up basis", "evidence": ["sha256:" + "e" * 64]}])
    assert c.get("/api/v1/interop/centre/card").status_code == 423          # the hold not open for this account
    monkeypatch.setattr(holds, "is_open", lambda h, u: h == "H66")
    card = c.get("/api/v1/interop/centre/card")
    assert card.status_code == 200 and card.json()["published"] is False and card.json()["card"]["name"], card.text
    assert c.get("/api/v1/interop/a2a/card").status_code == 403, "the administrator's route answered a reviewer"
    lc = c.get("/api/v1/interop/centre/lifecycle")
    assert lc.status_code == 200, lc.text
    body = lc.json()
    assert body["leads"] == [{"lead_id": "lead_g88", "kind": "model", "function": "made-up", "state": "held",
                              "basis": "made-up basis"}], body
    assert "e" * 64 not in lc.text and "made-up gap words" not in lc.text
    who["now"] = LOOP
    assert c.get("/api/v1/interop/centre/card").status_code == 403
    assert c.get("/api/v1/interop/centre/lifecycle").status_code == 403


# ══ FU-2942 (P7.6): the Owner's one act for the day's held defences ════════════════════════════════════════════════
def test_fu2942_the_owners_signed_in_session_approves_the_days_held_list_in_one_act_and_another_administrator_is_refused(
        g88, monkeypatch):
    """FU-2942 ACCEPT: with sign-in on, the Owner's signed-in session approves the day's held list in one act on Change
    Control's page (each by its id, the list's digest typed back, recorded under the Owner's verified account), never
    by a route a model, loop or reflex can call; a guard drives it and a non-Owner administrator's attempt."""
    from agentic_core.api import change_control as CC
    from agentic_core.ops import immune_approvals as IA
    from agentic_core.organism import reconfiguration as R
    P = g88["people"]
    monkeypatch.setattr(CC, "_immune_threat", lambda: "HIGH")
    monkeypatch.setattr(CC, "admins_counted", lambda: 2)
    lever = lambda: ((R._load_config() or {}).get("organism") or {}).get("metabolic_throttle")  # noqa: E731
    before = lever()
    monkeypatch.setenv("AUTH_ENABLED", "false")
    cid = CC.engage_immune_defence("HIGH", requested_by="g88", threat_source="measured")["cca_id"]
    monkeypatch.setenv("AUTH_ENABLED", "true")
    day = CC._load_change(cid)["held_day"]
    who = {"now": P["adm"]}
    c = _client([CC.router], who)
    got = c.get(f"/api/v1/cca/immune-day?day={day}")
    assert got.status_code == 200 and [h["cca_id"] for h in got.json()["held"]] == [cid], got.text
    digest = got.json()["digest"]
    body = {"day": day, "ids": [cid], "digest": digest}
    #  another administrator: refused, nothing approved or applied
    r = c.post("/api/v1/cca/immune-day/approve", json=body)
    assert r.status_code == 403 and "Owner's own signed-in account" in r.json()["detail"], r.text
    assert CC._load_change(cid)["status"] == "submitted" and lever() == before
    #  a machine, and an ordinary account, are refused too
    for p in (LOOP, P["ann"]):
        who["now"] = p
        assert c.post("/api/v1/cca/immune-day/approve", json=body).status_code == 403
    #  the Owner: a digest that is not the list's is refused; the list's approves each by its id, verified, applied
    who["now"] = P["owner"]
    r = c.post("/api/v1/cca/immune-day/approve", json={**body, "digest": "0" * 64})
    assert r.status_code == 409 and CC._load_change(cid)["status"] == "submitted", r.text
    r = c.post("/api/v1/cca/immune-day/approve", json=body)
    assert r.status_code == 200 and r.json()["approved"] == [cid], r.text
    x = CC._load_change(cid)
    assert x["decision_source"] == IA.SIGNED_IN_SOURCE and x["by_verified"] is True, x
    assert x["decided_by"] == P["owner"]["user_id"] and P["owner"]["username"] not in json.dumps(x["audit_trail"])
    assert lever() is True and x["reverts_to"]["key"] == "metabolic_throttle", x
    #  once decided, the list is empty: a second act approves nothing
    r = c.post("/api/v1/cca/immune-day/approve", json=body)
    assert r.status_code == 409, r.text
    #  no owner named: no account is the Owner's
    monkeypatch.delenv("WORKSTATION_OWNER_ID")
    assert IA.owner_refusal(P["owner"]) == IA.NO_OWNER_NAMED
    #  no reflex, loop or job module imports the signed-in act
    for rel in ("agentic_core/organism/heartbeat.py", "agentic_core/organism/jobs.py", "agentic_core/ops/run.py"):
        assert "approve_day_signed_in" not in (ROOT / rel).read_text(encoding="utf-8"), rel


# ══ FU-2941 (P8.9): a typed recovery action queued, a lever's rollback, its verification by another ════════════════
def test_fu2941_a_typed_action_is_queued_naming_its_approval_a_levers_rollback_is_an_administrators_and_another_verifies_it(
        g88, monkeypatch):
    """FU-2941 ACCEPT: an administrator's route (and the support page) enqueues a typed action by its id, target and
    typed arguments, naming the standing approval, and shows its run and its rollback; lever.set's rollback is an
    administrator's act (Change Control's page offers it); a person other than the executor verifies a rollback there;
    each with a guard. The rendered tests are RecoveryActions.test.tsx and ImmuneDayList.test.tsx."""
    from agentic_core.api import change_control as CC
    from agentic_core.api import ops as OPS
    from agentic_core.ops import run
    from agentic_core.organism import jobs
    from agentic_core.organism import reconfiguration as R
    P = g88["people"]
    who = {"now": P["adm"]}
    c = _client([OPS.router], who)
    #  a typed action enqueued (nothing runs here); not typed, a guarded target, an untyped argument: refused
    r = c.post("/api/v1/ops/recover", json={"action_id": "heartbeat.restart", "target": "heartbeat", "args": {},
                                            "approval_id": "cca-g88standing"})
    assert r.status_code == 200, r.text
    js = [j for j in jobs.listing()["jobs"] if j["kind"] == "ops.recover"]
    assert len(js) == 1 and js[0]["payload"]["approval_id"] == "cca-g88standing", js
    assert js[0]["payload"]["requested_by"] == P["adm"]["user_id"] and js[0]["payload"]["target"] == "heartbeat"
    for bad, code in (({"action_id": "disk.resize", "target": "heartbeat"}, 422),
                      ({"action_id": "heartbeat.restart", "target": "audit_chain"}, 403),
                      ({"action_id": "lever.set", "target": "heartbeat"}, 409),
                      ({"action_id": "heartbeat.restart", "target": "heartbeat", "args": {"cmd": "rm"}}, 422)):
        r = c.post("/api/v1/ops/recover", json={"args": {}, "approval_id": "cca-x", **bad})
        assert r.status_code == code, (bad, r.text)
    assert len([j for j in jobs.listing()["jobs"] if j["kind"] == "ops.recover"]) == 1
    #  the job's run records who asked for it, so they never verify it
    seen = {}
    real_run = run.run

    async def fake_run(*a, **k):
        seen.update(k)
        return {"id": "run-x", "state": "proposed"}
    monkeypatch.setattr(run, "run", fake_run)
    asyncio.run(run.run_job(js[0], lambda: None))
    assert seen["requested_by"] == P["adm"]["user_id"] and seen["approval_id"] == "cca-g88standing", seen
    monkeypatch.setattr(run, "run", real_run)
    #  lever.set's rollback: an administrator's act, recorded under their account id
    applied = R.apply_config_change("gateway", "temperature_bias", "precise", reason="g88 a made-up change",
                                    updated_by="g88")
    cid = "cca-" + uuid.uuid4().hex[:10]
    CC._save_change({"cca_id": cid, "title": "g88 lever.set", "change_type": "config_major", "status": "implemented",
                     "config_change": {"section": "gateway", "key": "temperature_bias", "value": "precise"},
                     "audit_trail": [{"event": "implemented", "applied": applied}]})
    who["now"] = LOOP
    assert c.post(f"/api/v1/ops/recover/lever/{cid}/rollback").status_code == 403
    assert (R._load_config().get("gateway") or {}).get("temperature_bias") == "precise"
    who["now"] = P["adm"]
    r = c.post(f"/api/v1/ops/recover/lever/{cid}/rollback")
    assert r.status_code == 200 and r.json()["run"]["rollback"]["outcome"] == "succeeded", r.text
    run_id = r.json()["run"]["id"]
    assert (R._load_config().get("gateway") or {}).get("temperature_bias") == applied["old_value"]
    assert run.get(run_id)["executor"] == P["adm"]["user_id"]
    listing = c.get("/api/v1/ops/recover").json()
    row = [x for x in listing["runs"] if x["id"] == run_id][0]
    assert row["rollback"]["ran"] and row["verified"]["verified"] is None, row
    #  its executor never verifies it; another person does; a machine never
    checks = {k: {"result": "PASS", "evidence": [f"ops_action_runs:{run_id}"]} for k in ("action_ran", "right_target", "condition_absent", "function_works",
                                               "security_intact")}
    r = c.post(f"/api/v1/ops/recover/runs/{run_id}/verify", json={"checks": checks})
    assert r.status_code == 403, r.text
    who["now"] = LOOP
    assert c.post(f"/api/v1/ops/recover/runs/{run_id}/verify", json={"checks": checks}).status_code == 403
    who["now"] = P["owner"]
    r = c.post(f"/api/v1/ops/recover/runs/{run_id}/verify", json={"checks": checks})
    assert r.status_code == 200 and r.json()["outcome"] == "PASS", r.text
    assert run.rollback_verified(run_id)["verified"] is True
    assert c.post("/api/v1/ops/recover/runs/run-nothing/verify", json={"checks": checks}).status_code == 404


# ══ the round's static guards ══════════════════════════════════════════════════════════════════════════════════════
def _fn(path, name):
    tree = ast.parse((ROOT / path).read_text(encoding="utf-8"))
    for n in ast.walk(tree):
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name == name:
            return n
    raise AssertionError((path, name))


def _first_call(path, name):
    """The first statement after the docstring, as source."""
    n = _fn(path, name)
    body = [b for b in n.body if not (isinstance(b, ast.Expr) and isinstance(b.value, ast.Constant))]
    return ast.unparse(body[0])


def _fn_src(path, name):
    return ast.unparse(_fn(path, name))


def test_g88_every_new_route_enters_through_the_hold_and_the_person_and_the_acts_module_reaches_nothing_outward():
    """Every route G88 added calls its module's gate (the person, then H66) before anything; the acts module imports no
    network client, gateway or orchestrator, and no stop is lifted from it."""
    gates = {"agentic_core/api/centre_acts.py": {"centre_card": "_gate(user)", "centre_lifecycle": "_gate(user)",
                                                 "centre_stop": "_act_gate(user)",
                                                 "centre_peer_move": "_act_gate(user)"},
             "agentic_core/api/change_control.py": {"immune_day_list": "_held_g88(user)",
                                                    "immune_day_approve": "_held_g88(user)"},
             "agentic_core/api/ops.py": {"ops_recover_enqueue": "_act_g88(user)",
                                         "ops_recover_lever_rollback": "_act_g88(user)",
                                         "ops_recover_verify": "_act_g88(user)",
                                         "ops_recover_listing": "_reads_held(user)"}}
    for path, fns in gates.items():
        for fn, gate in fns.items():
            first = _first_call(path, fn)
            assert first == gate, (path, fn, first)
    assert "collaboration._gate(user)" in _fn_src("agentic_core/api/change_control.py", "_held_g88")
    assert "is_open('H66'" in _fn_src("agentic_core/api/collaboration.py", "_gate")
    assert "is_open('H66'" in _fn_src("agentic_core/api/ops.py", "_act_g88")
    tree = ast.parse((ROOT / "agentic_core/api/centre_acts.py").read_text(encoding="utf-8"))
    mods = {n.module or "" for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)} | {
        a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
    assert not [m for m in mods if re.search(r"(^|\.)(gateway|orchestrator|httpx|requests|urllib|socket|aiohttp)($|\.)",
                                             m)], mods
