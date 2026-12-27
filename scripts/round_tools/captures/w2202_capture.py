"""Capture SeatsPanel.fixture.json and OrganisationView.fixture.json from the people and organisation routes' own
answers (merged round R02: W2202, W2203), on a fresh isolated data root with made-up accounts. Run as a pytest module
so sign-in is turned on only by monkeypatch, in this process (usage, from inside the tree, with every data root pointed
at a fresh folder and W2202_CAPTURE_OUT naming where the two files are written:
  python -m pytest scripts/round_tools/captures/w2202_capture.py -q -p no:cacheprovider --import-mode=importlib).

SeatsPanel.fixture.json (W1800's keys, re-captured, and W2202's)
  vsb_id              an entity whose record carries a Religion-domain board (A.8's executive board: vacant seats)
  signed_out          GET seats with sign-in off: every seat a platform resource or vacant
  refused_signed_out  PUT a person with sign-in off: the 409 detail
  filled              GET seats after the founder (a review account) put a made-up person in a seat, sign-in on
  refused_field       PUT with a contact field: the 422 detail
  held                GET seats by an account that is not a review account: the 423 detail
  suspended           GET seats by the founder after suspending that fill (W2202): its state and dated facts
  as_holder           GET seats by the holder, a second review account (W2202): their own facts, no seat's past
  ended               GET seats by the founder after the holder left (W2202): the fill kept as the seat's past
OrganisationView.fixture.json (W2203)
  vsb_id              the same entity
  owner               GET the organisation view by the founder, with a made-up person in a seat
  as_holder           GET it by the holder: their own seat's terms only
  not_member          GET it by a review account holding no seat there: the 404 detail
  held                GET it by an administrator given a seat: a member, held (the 423 detail)"""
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
    out = pathlib.Path(os.environ.get("W2202_CAPTURE_OUT") or tmp_path / "out")
    store = tmp_path / "users.json"
    seats_p = tmp_path / "people" / "seats.json"
    monkeypatch.setattr(core, "_USER_STORE", store)
    #  G146 (FU-3134) - in this capture's own process its made-up accounts stand for ones a gated route made
    monkeypatch.setattr(core, "core_gate_refusal", lambda **_k: "")
    monkeypatch.setattr(core, "_ATTEMPTS", {})
    monkeypatch.setattr(ra, "_store", lambda: store)
    monkeypatch.setattr(_pp, "_seats_path", lambda: seats_p)
    monkeypatch.setattr(_pp, "_runs_path", lambda: tmp_path / "people" / "pay_runs.json")
    pw = "r02 capture a made-up password"
    store.write_text(json.dumps({
        "admin": {"user_id": "r02cap-admin", "username": "admin", "role": "admin", "password_source": "owner-set",
                  "hashed_password": core._pwd_ctx.hash(pw), "created_at": "2026-12-05T09:00:00Z", "api_keys": []},
        "r02cap-user": {"user_id": "r02cap-user-id", "username": "r02cap-user", "role": "user",
                        "hashed_password": core._pwd_ctx.hash(pw), "created_at": "2026-12-05T09:00:00Z",
                        "api_keys": []}}), encoding="utf-8")
    ann, why = ra.make("r02cap-founder", mode=ra.ADULT, hashed=core._pwd_ctx.hash(pw))
    assert why is None, why
    bo, why = ra.make("r02cap-holder", mode=ra.ADULT, hashed=core._pwd_ctx.hash(pw))
    assert why is None, why
    qq, why = ra.make("r02cap-other", mode=ra.ADULT, hashed=core._pwd_ctx.hash(pw))
    assert why is None, why
    seats_out, view_out = {}, {}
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
        A, P, Q, U, ADM = tok(ann["username"]), tok(bo["username"]), tok(qq["username"]), tok("r02cap-user"), \
            tok("admin")
        sv = f"vsb-r02cap-{uuid.uuid4().hex[:8]}"
        _vsb._save_vsb({"vsb_id": sv, "name": "A made-up study circle", "owner_id": ann["username"],
                        "board": _board.board_for_owner(ann["username"], "a made-up study circle", domain="religion")})
        own = f"vsb-r02cap-u-{uuid.uuid4().hex[:8]}"
        _vsb._save_vsb({"vsb_id": own, "name": "A made-up shop", "owner_id": "r02cap-user",
                        "board": _board.board_for_owner("r02cap-user", "a made-up shop")})
        seats_out["vsb_id"] = view_out["vsb_id"] = sv
        base = f"/api/v1/people/{sv}/seats"
        try:
            seats_out["held"] = ok(c.get(f"/api/v1/people/{own}/seats", headers=U), 423)["detail"]
            seats_out["refused_field"] = ok(c.put(f"{base}/dir_finance/fill", headers=A, json={
                "kind": "person", "label": "Made-up Person One", "email": "someone@example.com"}), 422)["detail"]
            ok(c.put(f"{base}/dir_finance/fill", headers=A, json={"kind": "person", "label": "Made-up Person One",
                                                                  "account_id": bo["user_id"]}))
            seats_out["filled"] = ok(c.get(base, headers=A))
            view_out["owner"] = ok(c.get(f"/api/v1/org/{sv}/view", headers=A))
            view_out["as_holder"] = ok(c.get(f"/api/v1/org/{sv}/view", headers=P))
            view_out["not_member"] = ok(c.get(f"/api/v1/org/{sv}/view", headers=Q), 404)["detail"]
            ok(c.put(f"{base}/dir_finance/fill/state", headers=A, json={"to": "suspended", "reason_kind": "by the owner"}))
            seats_out["suspended"] = ok(c.get(base, headers=A))
            ok(c.put(f"{base}/dir_finance/fill/state", headers=A, json={"to": "appointed", "reason_kind": "by the owner"}))
            seats_out["as_holder"] = ok(c.get(base, headers=P))
            ok(c.post(f"{base}/dir_finance/leave", headers=P))
            seats_out["ended"] = ok(c.get(base, headers=A))
            doc = json.loads(seats_p.read_text(encoding="utf-8"))
            doc[sv]["dir_strategy"] = {"kind": "person", "label": "Made-up Admin", "account_id": "r02cap-admin",
                                       "entered_by": ann["username"], "entered_at": "2026-12-05T09:00:00Z",
                                       "verified": False}
            seats_p.write_text(json.dumps(doc), encoding="utf-8")
            view_out["held"] = ok(c.get(f"/api/v1/org/{sv}/view", headers=ADM), 423)["detail"]
            monkeypatch.setenv("AUTH_ENABLED", "false")
            seats_out["signed_out"] = ok(c.get(base))
            seats_out["refused_signed_out"] = ok(c.put(f"{base}/dir_finance/fill", json={
                "kind": "person", "label": "Made-up Person One"}), 409)["detail"]
        finally:
            for v in (sv, own):
                _vsb._vsb_path(v).unlink(missing_ok=True)
    out.mkdir(parents=True, exist_ok=True)
    order = ("vsb_id", "held", "refused_field", "filled", "signed_out", "refused_signed_out", "suspended", "as_holder",
             "ended")
    (out / "SeatsPanel.fixture.json").write_text(json.dumps({k: seats_out[k] for k in order}, indent=1,
                                                            ensure_ascii=False) + "\n", encoding="utf-8")
    (out / "OrganisationView.fixture.json").write_text(json.dumps(view_out, indent=1, ensure_ascii=False) + "\n",
                                                       encoding="utf-8")
