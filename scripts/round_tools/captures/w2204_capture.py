"""Capture Messages.fixture.json from the channel routes' own answers (merged round R03: W2204), on a fresh isolated
data root with made-up accounts. Run as a pytest module so sign-in is turned on only by monkeypatch, in this process
(usage, from inside the tree, with every data root pointed at a fresh folder and W2204_CAPTURE_OUT naming where the file
is written:
  python -m pytest scripts/round_tools/captures/w2204_capture.py -q -p no:cacheprovider --import-mode=importlib).

Messages.fixture.json
  vsb_id       an entity whose owner put a made-up person in a Board seat
  channels     GET .../channels by that holder: a group channel and the Board's channel, the not-encrypted sentence
  messages     GET .../channels/{id}/messages by the holder: a message of theirs, a reply, one removed by its author,
               one whose author asked for an acknowledgement
  not_member   GET .../channels by a review account holding no seat there: the 404 detail
  held         GET .../channels by the owner of another entity who is not a review account: the 423 detail
  signed_out   GET .../channels with sign-in off: the 423 detail"""
import json
import os
import pathlib
import uuid


def test_capture(monkeypatch, tmp_path):
    import asyncio
    from fastapi.testclient import TestClient
    from agentic_core.app_mvp import app
    from agentic_core.organism import heartbeat as hb
    from agentic_core.api import board as _board, people as _pp, vsb as _vsb
    from agentic_core.auth import core, review_accounts as ra
    from agentic_core.org import comms as _cm
    out = pathlib.Path(os.environ.get("W2204_CAPTURE_OUT") or tmp_path / "out")
    store = tmp_path / "users.json"
    org = tmp_path / "org"
    monkeypatch.setattr(core, "_USER_STORE", store)
    #  G146 (FU-3134) - in this capture's own process its made-up accounts stand for ones a gated route made
    monkeypatch.setattr(core, "core_gate_refusal", lambda **_k: "")
    monkeypatch.setattr(core, "_ATTEMPTS", {})
    monkeypatch.setattr(ra, "_store", lambda: store)
    monkeypatch.setattr(_pp, "_seats_path", lambda: tmp_path / "people" / "seats.json")
    monkeypatch.setattr(_pp, "_runs_path", lambda: tmp_path / "people" / "pay_runs.json")
    monkeypatch.setattr(_cm, "_channels_path", lambda v: org / v / "channels.json")
    monkeypatch.setattr(_cm, "_messages_path", lambda v, c: org / v / "messages" / f"{c}.json")
    pw = "r03 capture a made-up password"
    store.write_text(json.dumps({
        "admin": {"user_id": "r03cap-admin", "username": "admin", "role": "admin", "password_source": "owner-set",
                  "hashed_password": core._pwd_ctx.hash(pw), "created_at": "2026-12-05T09:00:00Z", "api_keys": []},
        "r03cap-user": {"user_id": "r03cap-user-id", "username": "r03cap-user", "role": "user",
                        "hashed_password": core._pwd_ctx.hash(pw), "created_at": "2026-12-05T09:00:00Z",
                        "api_keys": []}}), encoding="utf-8")
    made = {}
    for k in ("founder", "holder", "other"):
        acct, why = ra.make(f"r03cap-{k}", mode=ra.ADULT, hashed=core._pwd_ctx.hash(pw))
        assert why is None, why
        made[k] = acct
    fx = {}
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
        A, P, Q, U = (tok(made["founder"]["username"]), tok(made["holder"]["username"]), tok(made["other"]["username"]),
                      tok("r03cap-user"))
        sv = f"vsb-r03cap-{uuid.uuid4().hex[:8]}"
        _vsb._save_vsb({"vsb_id": sv, "name": "A made-up repair cooperative", "owner_id": made["founder"]["username"],
                        "board": _board.board_for_owner(made["founder"]["username"], "a made-up repair cooperative")})
        own = f"vsb-r03cap-u-{uuid.uuid4().hex[:8]}"
        _vsb._save_vsb({"vsb_id": own, "name": "A made-up shop", "owner_id": "r03cap-user",
                        "board": _board.board_for_owner("r03cap-user", "a made-up shop")})
        fx["vsb_id"] = sv
        base = f"/api/v1/org/{sv}/channels"
        try:
            ok(c.put(f"/api/v1/people/{sv}/seats/dir_finance/fill", headers=A, json={
                "kind": "person", "label": "Made-up Person One", "account_id": made["holder"]["user_id"]}))
            ch = ok(c.post(base, headers=A, json={"kind": "group", "title": "made-up workshop rota",
                                                  "members": ["dir_finance"]}))["channel_id"]
            ok(c.post(base, headers=A, json={"kind": "board", "title": "made-up board"}))
            first = ok(c.post(f"{base}/{ch}/messages", headers=P, json={
                "body": "A made-up note: the workshop opens at nine on Saturday.", "idempotency_key": "cap-1"}))
            ok(c.post(f"{base}/{ch}/messages", headers=A, json={
                "body": "A made-up reply: thank you.", "idempotency_key": "cap-2",
                "reply_to": first["message"]["message_id"]}))
            gone = ok(c.post(f"{base}/{ch}/messages", headers=P, json={
                "body": "A made-up note sent by mistake.", "idempotency_key": "cap-3"}))
            ok(c.post(f"{base}/{ch}/messages/{gone['message']['message_id']}/remove", headers=P,
                      json={"confirm_seq": gone["message"]["seq"]}))
            ok(c.post(f"{base}/{ch}/messages", headers=A, json={
                "body": "A made-up rota change: please acknowledge.", "idempotency_key": "cap-4", "needs_ack": True}))
            fx["channels"] = ok(c.get(base, headers=P))
            fx["messages"] = ok(c.get(f"{base}/{ch}/messages", headers=P))
            fx["not_member"] = ok(c.get(base, headers=Q), 404)["detail"]
            fx["held"] = ok(c.get(f"/api/v1/org/{own}/channels", headers=U), 423)["detail"]
            monkeypatch.setenv("AUTH_ENABLED", "false")
            fx["signed_out"] = ok(c.get(base), 423)["detail"]
        finally:
            for v in (sv, own):
                _vsb._vsb_path(v).unlink(missing_ok=True)
    out.mkdir(parents=True, exist_ok=True)
    order = ("vsb_id", "channels", "messages", "not_member", "held", "signed_out")
    (out / "Messages.fixture.json").write_text(json.dumps({k: fx[k] for k in order}, indent=1, ensure_ascii=False)
                                               + "\n", encoding="utf-8")
