"""Capture SeatsPanel.fixture.json and PayRunsPanel.fixture.json from the people routes' own answers (M11: W1800,
W1801), on a fresh isolated data root with made-up accounts. Run as a pytest module so sign-in is turned on only by
monkeypatch, in this process (usage, from inside the tree:
  W1800_ROOT=<tree> DATA_DIR=<fresh> ... python -m pytest <S>/w1800_capture.py -q -p no:cacheprovider --import-mode=importlib).

SeatsPanel.fixture.json
  vsb_id              an entity whose record carries a Religion-domain board (A.8's executive board: vacant seats)
  signed_out          GET seats with sign-in off: every seat a platform resource or vacant
  refused_signed_out  PUT a person with sign-in off: the 409 detail
  filled              GET seats after the founder (a review account) put a made-up person in a seat, sign-in on
  refused_field       PUT with a contact field: the 422 detail
  held                GET seats by an account that is not a review account: the 423 detail
PayRunsPanel.fixture.json
  vsb_id              an entity established through Genesis by the founder (registered)
  no_seats            GET pay-runs before any person holds a seat
  with_seats          GET pay-runs once two made-up people hold seats
  compose_request     the body the page sends
  composed            the compose answer (held, nothing posted)
  after_compose       GET pay-runs after it
  refused_cover       a run the reserve cannot cover: the 409 detail
  released            GET pay-runs after a person's approval and the release
  signed_out          GET pay-runs with sign-in off (the approver's sentence)"""
import json
import os
import pathlib
import uuid

import pytest

TREE = pathlib.Path(os.environ["W1800_ROOT"])
OUT = pathlib.Path(__file__).resolve().parent / "w1800_src" / "apps/workstation-superapp/src/components/enterprise"


def test_capture(monkeypatch, tmp_path):
    import asyncio
    from fastapi.testclient import TestClient
    from agentic_core.app_mvp import app
    from agentic_core.organism import heartbeat as hb
    from agentic_core.api import board as _board, people as _pp, vsb as _vsb
    from agentic_core.auth import core, review_accounts as ra
    from agentic_core.economy.ledger import VirtualLedger
    store = tmp_path / "users.json"
    monkeypatch.setattr(core, "_USER_STORE", store)
    #  G146 (FU-3134) - in this capture's own process its made-up accounts stand for ones a gated route made
    monkeypatch.setattr(core, "core_gate_refusal", lambda **_k: "")
    monkeypatch.setattr(core, "_ATTEMPTS", {})
    monkeypatch.setattr(ra, "_store", lambda: store)
    monkeypatch.setattr(_pp, "_seats_path", lambda: tmp_path / "people" / "seats.json")
    monkeypatch.setattr(_pp, "_runs_path", lambda: tmp_path / "people" / "pay_runs.json")
    pw = "m11 capture a made-up password"
    store.write_text(json.dumps({
        "admin": {"user_id": "m11cap-admin", "username": "admin", "role": "admin", "password_source": "owner-set",
                  "hashed_password": core._pwd_ctx.hash(pw), "created_at": "2026-11-29T09:00:00Z", "api_keys": []},
        "m11cap-user": {"user_id": "m11cap-user-id", "username": "m11cap-user", "role": "user",
                        "hashed_password": core._pwd_ctx.hash(pw), "created_at": "2026-11-29T09:00:00Z",
                        "api_keys": []}}), encoding="utf-8")
    ann, why = ra.make("m11cap-founder", mode=ra.ADULT, hashed=core._pwd_ctx.hash(pw))
    assert why is None, why
    seats_out, runs_out = {}, {}
    with TestClient(app) as c:
        async def _stop():
            hb.heartbeat.stop()
            t = hb.heartbeat._task
            if t is not None and not t.done():
                t.cancel()
                await asyncio.wait({t})
        c.portal.call(_stop)

        def tok(name):
            r = c.post("/api/v1/auth/token", data={"username": name, "password": pw})
            assert r.status_code == 200, r.text[:200]
            return {"Authorization": f"Bearer {r.json()['access_token']}"}

        def ok(r, code=200):
            assert r.status_code == code, (r.status_code, r.text[:300])
            return r.json()

        monkeypatch.setenv("AUTH_ENABLED", "true")
        A, U, ADM = tok("m11cap-founder"), tok("m11cap-user"), tok("admin")
        sv = f"vsb-m11cap-{uuid.uuid4().hex[:8]}"
        _vsb._save_vsb({"vsb_id": sv, "name": "A made-up study circle", "owner_id": ann["username"],
                        "board": _board.board_for_owner(ann["username"], "a made-up study circle", domain="religion")})
        own = f"vsb-m11cap-u-{uuid.uuid4().hex[:8]}"
        _vsb._save_vsb({"vsb_id": own, "name": "A made-up shop", "owner_id": "m11cap-user",
                        "board": _board.board_for_owner("m11cap-user", "a made-up shop")})
        seats_out["vsb_id"] = sv
        base = f"/api/v1/people/{sv}/seats"
        seats_out["held"] = ok(c.get(f"/api/v1/people/{own}/seats", headers=U), 423)["detail"]
        seats_out["refused_field"] = ok(c.put(f"{base}/dir_finance/fill", headers=A, json={
            "kind": "person", "label": "Made-up Person One", "email": "someone@example.com"}), 422)["detail"]
        ok(c.put(f"{base}/dir_finance/fill", headers=A, json={"kind": "person", "label": "Made-up Person One"}))
        seats_out["filled"] = ok(c.get(base, headers=A))
        ok(c.put(f"{base}/dir_finance/fill", headers=A, json={"kind": "none"}))
        monkeypatch.setenv("AUTH_ENABLED", "false")
        seats_out["signed_out"] = ok(c.get(base))
        seats_out["refused_signed_out"] = ok(c.put(f"{base}/dir_finance/fill", json={
            "kind": "person", "label": "Made-up Person One"}), 409)["detail"]

        monkeypatch.setenv("AUTH_ENABLED", "true")
        ea = ok(c.post("/api/v1/genesis/establish", headers=A, json={
            "problem": "a made-up tool library for a made-up street", "ship_output": False,
            "name": "A made-up tool library"}))["vsb_id"]
        runs_out["vsb_id"] = ea
        rb = f"/api/v1/people/{ea}/pay-runs"
        runs_out["no_seats"] = ok(c.get(rb, headers=A))
        for sid, label in (("dir_finance", "Made-up Person One"), ("cascade_cto", "Made-up Person Two")):
            ok(c.put(f"/api/v1/people/{ea}/seats/{sid}/fill", headers=A, json={"kind": "person", "label": label}))
        led = VirtualLedger(ea)
        led.record("revenue", 1000.0, memo="m11 capture: a made-up intake")
        led.record("reserves", 400.0, memo="m11 capture: a made-up reserve")
        runs_out["with_seats"] = ok(c.get(rb, headers=A))
        req = {"lines": [{"seat_id": "dir_finance", "amount_wst": 40}, {"seat_id": "cascade_cto", "amount_wst": 60.5}]}
        runs_out["compose_request"] = req
        reserve = VirtualLedger(ea).chart_balances()["reserve_fund"]
        runs_out["refused_cover"] = ok(c.post(rb, headers=A, json={"lines": [
            {"seat_id": "dir_finance", "amount_wst": round(reserve + 1, 2)}]}), 409)["detail"]
        run = ok(c.post(rb, headers=A, json=req))
        runs_out["composed"] = run
        runs_out["after_compose"] = ok(c.get(rb, headers=A))
        ok(c.post(f"/api/v1/cca/{run['cca_id']}/review", headers=ADM, json={
            "override_decision": "approved", "admin_decision_for_critical": True, "reviewer_notes": "m11 capture"}))
        ok(c.post(f"{rb}/{run['run_id']}/release", headers=A))
        runs_out["released"] = ok(c.get(rb, headers=A))
        monkeypatch.setenv("AUTH_ENABLED", "false")
        runs_out["signed_out"] = ok(c.get(rb))
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "SeatsPanel.fixture.json").write_text(json.dumps(seats_out, indent=1, ensure_ascii=False) + "\n",
                                                 encoding="utf-8")
    (OUT / "PayRunsPanel.fixture.json").write_text(json.dumps(runs_out, indent=1, ensure_ascii=False) + "\n",
                                                   encoding="utf-8")
