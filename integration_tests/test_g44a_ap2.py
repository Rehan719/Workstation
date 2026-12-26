"""G44a (P17.35: FU-2969): the AP2 flows' route and the signed mandate kept for its person, and what the catastrophic
journey found: a checkout cut off after its purchase. In G35's and G36's own sandbox (their fixtures: every store under
tmp, sign-in off, every switch off, no connection). Synthetic money and virtual WST only."""
from __future__ import annotations

import json
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "integration_tests"))

from test_g35_commerce import _claims, _k, g35  # noqa: E402,F401
from test_g36_commerce2 import _balance, _fund, _own_change_control  # noqa: E402,F401


@pytest.fixture
def ap2(g35, _own_change_control):  # noqa: F811
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from agentic_core.api import ap2_surface
    app = FastAPI()
    app.include_router(ap2_surface.router)
    return {**g35, "c": TestClient(app)}


def _sign_through_the_route(ap2, claims=None):
    from agentic_core.interop.ap2 import mandates as MD
    from test_g35_commerce import _approval
    c = claims or _claims()
    cid = _approval(ap2["A"], MD.ACTION, [MD.digest(c)], MD.approval_args(c), high=True)
    r = ap2["c"].post("/api/v1/interop/ap2/mandates/sign", json={"claims": c, "approval_id": cid})
    assert r.status_code == 200 and r.json()["kept"] is True, r.text[:300]
    return cid, r.json()["mandate"]


def test_g44a_fu2969_a_signed_mandate_is_kept_for_its_person_and_its_flow_charges_once(ap2, monkeypatch):
    """FU-2969 ACCEPT: the flow has its route, reading the mandate the signing kept; another person's request, one that
    is not kept, an expired one and one never signed answer alike (404); the token is on no view; a flow past the limit
    charges nothing; whichever flow and key come next, one charge; the person's erasure takes the token and the label;
    a review account never reaches the route."""
    from agentic_core.auth import core
    from agentic_core.interop.ap2 import flows as F
    from agentic_core.interop.commerce import checkout as C
    c, url = ap2["c"], "/api/v1/interop/ap2/surface/flows"
    cid, token = _sign_through_the_route(ap2, {**_claims(), "constraints": {**_claims()["constraints"], "items": ["x-1"]}})
    _fund()
    rows = c.get("/api/v1/interop/ap2/surface")
    assert [r["status"] for r in rows.json()["requests"]] == ["signed"] and token[:40] not in rows.text

    def flow(code=200, **kw):
        r = c.post(url, json={"approval_id": cid, "idempotency_key": _k(), **kw})
        assert r.status_code == code, r.text[:300]
        return r.json()
    none = c.post(url, json={"approval_id": "CCA-NONE", "idempotency_key": _k()})
    assert none.status_code == 404
    with monkeypatch.context() as mp:                     # another person at the same route
        mp.setattr(F, "_person", lambda p: "account:another")
        assert flow(404) == none.json()
    with monkeypatch.context() as mp:                     # expired: said so, offered to no flow
        real = F._now
        mp.setattr(F, "_now", lambda: real() + 90000)
        assert F.surface("platform")["requests"][0]["status"] == "expired"
    flow(403, cart={"currency": "XTS", "total": 1050, "items": [{"id": "x-1", "quantity": 3, "unit_amount": 350}]})
    flow(422, present="yes")
    assert _balance() == 5000
    first = flow()
    assert first["amount"] == 350 and first["present"] is True and _balance() == 4650
    for present in (True, False):
        assert flow(present=present)["id"] == first["id"]
    assert _balance() == 4650 and c.get("/api/v1/interop/ap2/surface").json()["requests"][0]["status"] == "completed"
    assert any(("POST", url) in routes for _w, routes in core.REVIEWER_REFUSED)
    #  the erasure of a person: their kept mandate's token and label go
    with C.lock():
        d = C.read()
        d["ap2_mandates"]["CCA-X"] = {"person": "account:gone", "token": "a-made-up-token", "parent": "0" * 64}
        C.write(d)
    assert C.erase_hook("gone", {"user_id": "gone", "username": "gone"}) >= 1
    kept = C.read()["ap2_mandates"]["CCA-X"]
    assert kept == {"person": C.ERASED, "token": None, "parent": "0" * 64}, kept


# ══ what journey J found: a checkout cut off after its purchase ═════════════════════════════════════════════════════

def test_g44a_a_checkout_cut_off_after_its_purchase_is_given_its_order_once_and_one_before_it_buys_nothing(
        g35, monkeypatch):  # noqa: F811
    """P17.35 (2), at the store: killed after the purchase, the session says it is in progress and the next completion,
    or a cancellation, finds the receipt that names it: one order, one charge. Killed before the purchase, nothing was
    bought and the session is ready for a new approval. A receipt that names no session is never taken for one."""
    import asyncio
    from test_g35_commerce import _approve_checkout, _balance as _wallet, _buyer, _complete, _listing, _open_wallet, _session
    C, M = g35["C"], g35["M"]
    _listing(M, "l-one")
    _open_wallet()
    had = _wallet(_buyer())

    class Cut(RuntimeError):
        pass

    def cut(when):
        real = getattr(C, when)

        def boom(*a, **k):
            raise Cut(when)
        return real, boom
    #  a purchase of the same listing made directly: its receipt names no session
    asyncio.run(M.purchase("l-one", M.PurchaseRequest(user_id=_buyer(), quantity=2), None))
    base = had - _wallet(_buyer())
    for act in ("complete", "cancel"):
        s = _session(C)
        cid = _approve_checkout(g35, s)
        from agentic_core.interop.commerce import orders
        with monkeypatch.context() as mp:
            mp.setattr(orders, "from_session", cut("read")[1])
            with pytest.raises(Cut):
                _complete(C, s["id"], cid)
        assert C.get(s["id"], principal="platform")["status"] == "in_progress"
        paid = had - _wallet(_buyer())
        if act == "complete":
            o = _complete(C, s["id"], cid)
            assert o["captured"] == 500
        else:
            with pytest.raises(C.Refused, match="completed"):
                C.cancel(s["id"], json.dumps({"idempotency_key": _k()}), principal="platform")
        assert had - _wallet(_buyer()) == paid and C.get(s["id"], principal="platform")["status"] == "completed"
        assert [x["session_id"] for x in C.read()["orders"].values()].count(s["id"]) == 1
    assert had - _wallet(_buyer()) == base + 10
    #  cut before the purchase
    s = _session(C)
    cid = _approve_checkout(g35, s)
    with monkeypatch.context() as mp:
        mp.setattr(C, "_purchase_wst", cut("read")[1])
        with pytest.raises(Cut):
            _complete(C, s["id"], cid)
    with pytest.raises(C.Refused):
        _complete(C, s["id"], cid)                                     # its approval was spent; nothing is bought on it
    assert C.get(s["id"], principal="platform")["status"] == "ready_for_payment" and had - _wallet(_buyer()) == base + 10
    assert _complete(C, s["id"], _approve_checkout(g35, s))["captured"] == 500
