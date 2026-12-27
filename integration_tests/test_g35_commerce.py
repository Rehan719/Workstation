"""G35 (merged round): AP-26 (W3325; P17.25), AP-27 (W3326; P17.26) and AP-29 (W3328; P17.28). The Agentic Commerce
checkout facade over the marketplace's purchase (four modes, real always refused, XWS and XTS never "WST", no float but
the one ledger conversion), feed, orders, refunds (HIGH), disputes as records, signed inbound webhooks (off), the
reviewer's floor and its census, and AP2 mandates as SD-JWT chains on stand-in test roots (no agent signs; a person
signs through the trusted surface only; the closer is not model-callable).

One guard per absorbed brief (test_w3325_, test_w3326_, test_w3328_) and a guard of the landing (test_g35_). Nothing
here connects outward (a socket spy), reaches a model or sets a switch for good: sign-in, COMMERCE_WEBHOOKS and the
materiality threshold are set by monkeypatch only. Approvals are filed and decided at a faked console (sign-in off) in
tmp stores; every store lives under tmp."""
from __future__ import annotations

import ast
import asyncio
import base64
import datetime
import hashlib
import json
import pathlib
import re
import secrets
import socket
import subprocess
import sys
import threading
import time

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
EXTERNAL = "AI_ALLOW_" + "EXTERNAL"
TTY = {"env": {}, "isatty": lambda fd: True, "ttyname": lambda fd: "/dev/pts/g35"}
ENT = "vsb-0123456789"
ENT2 = "vsb-abcdefabcd"
PKG = ROOT / "agentic_core" / "interop" / "commerce"
AP2 = ROOT / "agentic_core" / "interop" / "ap2"


def _in(hours: float = 1.0) -> str:
    return datetime.datetime.fromtimestamp(time.time() + hours * 3600, datetime.timezone.utc).strftime(
        "%Y-%m-%dT%H:%M:%SZ")


@pytest.fixture
def g35(monkeypatch, tmp_path):
    """Every store under tmp; sign-in off; every switch off; no real connection possible; the console's terminal."""
    from agentic_core import config
    from agentic_core.api import marketplace as M
    from agentic_core.economy import revenue as R
    from agentic_core.interop.commerce import checkout as C
    from agentic_core.mcp import grants as G
    from agentic_core.ops import approvals as A
    from agentic_core.organism import jobs as J
    data = tmp_path / "data"
    data.mkdir()
    #  the data root moved in place (undone with the test), never config.data_path replaced: a module first
    #  imported under a replaced data_path keeps it (PR 486's CI: ops.mode kept G34's, w2015 read it)
    monkeypatch.setitem(config.settings.__dict__, "data_dir", str(data))
    monkeypatch.setattr(M, "data_path", lambda *parts: data.joinpath(*parts))
    monkeypatch.setattr(M, "_LISTINGS_DIR", tmp_path / "listings")
    (tmp_path / "listings").mkdir()
    monkeypatch.setattr(R, "_STORE", data / "revenue_events.json", raising=False)
    monkeypatch.setenv("DATA_DIR", str(data))
    monkeypatch.setattr(A, "store_path", lambda: tmp_path / "g35_approvals.json")
    monkeypatch.setattr(J, "jobs_dir", lambda: tmp_path / "g35_jobs")
    (tmp_path / "g35_jobs").mkdir()
    monkeypatch.setenv("AUTH_ENABLED", "false")
    for s in ("A2A_LISTEN", "AGUI_LISTEN", "PEER_OUTBOUND", "COMMERCE_WEBHOOKS", EXTERNAL, "REAL_MONEY_ENABLED"):
        monkeypatch.delenv(s, raising=False)
    monkeypatch.setattr(G, "terminal_refusal", lambda *a, **k: None)
    _real_connect, _real_pair = socket.socket.connect, socket.socketpair
    _in_pair = threading.local()

    def _pair(*a, **k):
        # Windows asyncio builds its self-pipe with socket.socketpair(), whose fallback connects a loopback pair it
        # has just created itself; that is not an outward connection
        _in_pair.on = True
        try:
            return _real_pair(*a, **k)
        finally:
            _in_pair.on = False

    def no_connect(self, *a, **k):
        if getattr(_in_pair, "on", False):
            return _real_connect(self, *a, **k)
        raise AssertionError("a real connection was attempted")
    monkeypatch.setattr(socket.socket, "connect", no_connect)
    monkeypatch.setattr(socket, "socketpair", _pair)
    vdir = data / "vsb_entities"
    vdir.mkdir(parents=True)
    for v in (ENT, ENT2):
        (vdir / f"{v}.json").write_text(json.dumps({"vsb_id": v, "name": "Synthetic", "owner_id": "the-one"}),
                                        encoding="utf-8")
    from agentic_core.api import vsb as V
    monkeypatch.setattr(V, "_load_vsb", lambda vid: json.loads((vdir / f"{vid}.json").read_text(encoding="utf-8"))
                        if (vdir / f"{vid}.json").exists() else None)
    return {"A": A, "C": C, "M": M, "tmp": tmp_path, "data": data, "mp": monkeypatch}


def _listing(M, lid, vsb=ENT, price=2.5, status="active", priced=True):
    (M._LISTINGS_DIR / f"{lid}.json").write_text(json.dumps({
        "id": lid, "name": f"Made-up {lid}", "description": "a made-up product", "price_wst": price, "priced": priced,
        "status": status, "vsb_id": vsb, "origin": "user", "creator_id": "seller-name", "author": "seller-name",
        "created_at": 1.0, "updated_at": 1.0}), encoding="utf-8")


def _approval(A, action_id, targets, args, high=False):
    from agentic_core.api import change_control as CC
    env = A.machine_environment()[0]
    p = A.payload_for(action_id, list(targets), environment=env, expires_at=_in(2), args=args)
    cid = asyncio.run(A.file_approval(p, None))["cca_id"]
    A.console_decide(cid, "approve", A.digest(p), **TTY)
    if high:
        A.console_ratify(cid, CC.body_digest(CC._load_change(cid)), **TTY)
    return cid


def _commerce_peer(g35, operations=("order.updated",), label="Peer A"):
    """G73 (FU-2888): a commerce peer on the one list, listed for ACP_COMMERCE, approved by a person for ACP_COMMERCE
    and these event types (the trust webhooks.receive reads)."""
    from agentic_core.interop import peers as PE
    pid = PE.add(label, "protocol_peer", ["ACP_COMMERCE"], [], ["interop.peer"], None)["id"]
    PE.transition(pid, "assessed", by={"decided_by_kind": "person", "decided_by": "the Owner at the terminal"},
                  why="read")
    args = {"peer_id": pid, "protocols": ["ACP_COMMERCE"], "operations": sorted(operations)}
    cid = _approval(g35["A"], "protocol.peer_approve", [pid], args)
    PE.approve(pid, approval_id=cid, protocols=["ACP_COMMERCE"], operations=list(operations))
    return pid


def _k():
    # a fresh key each call: Windows' clock is too coarse for time_ns() to tell racing threads apart (PR 493)
    return "idem-" + secrets.token_hex(10)


def _session(C, mode="wst", items=None, principal="platform", buyer=None, merchant=ENT):
    body = {"mode": mode, "merchant": merchant, "items": items or [{"id": "l-one", "quantity": 2}],
            "idempotency_key": _k()}
    return C.create(json.dumps(body), principal=principal, buyer=buyer)


def _approve_checkout(M, s):
    C = M["C"]
    st = C.read()["sessions"][s["id"]]
    return _approval(M["A"], C.ACTION, [s["id"]], C.approval_args(st))


def _complete(C, sid, cid, principal="platform", key=None):
    return asyncio.run(C.complete(sid, json.dumps({"approval_id": cid, "idempotency_key": key or _k()}),
                                  principal=principal))


def _open_wallet():
    """The buyer's wallet opened before the purchase, so a debit is measured from a number."""
    from agentic_core.commercial.token_ledger import TokenLedger
    TokenLedger().initialize_user(_buyer())


def _balance(name):
    from agentic_core.commercial.token_ledger import TokenLedger
    return TokenLedger().ledgers.get(name, {}).get("balance")


def _buyer():
    from agentic_core.config import single_user_owner
    return single_user_owner()["owner_id"]


# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
#  W3325 (AP-26, P17.25) - the checkout facade
# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════

def test_w3325_a_wst_checkout_completes_only_with_a_persons_exact_approval_through_the_marketplace(g35):
    M, C, A = g35["M"], g35["C"], g35["A"]
    _listing(M, "l-one")
    s = _session(C)
    assert s["currency"] == "XWS" and s["mode"] == "wst" and s["status"] == "ready_for_payment"
    assert s["totals"][-1] == {"type": "total", "display_text": "Total (XWS)", "amount": 500}
    assert "not accepted by any platform" in s["compat"] and s["amount_said"] == "5.00 XWS"
    # (1) no approval: refused, nothing debited
    with pytest.raises(C.Refused) as e:
        _complete(C, s["id"], None)
    assert e.value.status == 403
    _open_wallet()
    before = _balance(_buyer())
    # an approval of another amount (one byte of the args changed) is refused
    st = C.read()["sessions"][s["id"]]
    other = dict(C.approval_args(st), total=499)
    bad = _approval(A, C.ACTION, [s["id"]], other)
    with pytest.raises(C.Refused, match="not_exact"):
        _complete(C, s["id"], bad)
    cid = _approve_checkout(g35, s)
    assert _balance(_buyer()) == before
    o = _complete(C, s["id"], cid)
    assert o["captured"] == 500 and o["mode"] == "wst" and o["currency"] == "XWS" and o["receipt_id"]
    after = _balance(_buyer())
    assert round(before - after, 2) == 5.0
    assert C.read()["sessions"][s["id"]]["status"] == "completed"
    assert A._read()["uses"].get(cid), "the person's single-use approval was not taken"
    # single use: the same approval never completes again
    s2 = _session(C)
    with pytest.raises(C.Refused):
        _complete(C, s2["id"], cid)


def test_w3325_an_internal_agent_prepares_and_never_completes(g35):
    M, C = g35["M"], g35["C"]
    _listing(M, "l-one")
    s = _session(C, principal="agent:shopping", buyer="platform")
    cid = _approve_checkout(g35, s)
    # (2) an internal agent principal completing, with or without the approval: refused
    for who in ("agent:shopping", "agent:bto", "model:x", "peer-" + "0" * 32, "loop:remediation", "biobus"):
        with pytest.raises(C.Refused):
            _complete(C, s["id"], cid, principal=who)
    assert C.read()["sessions"][s["id"]]["status"] == "ready_for_payment"
    # the buyer completes it with the approval the agent could not use
    assert _complete(C, s["id"], cid)["captured"] == 500


def test_w3325_a_review_account_never_pays_and_the_census_fails_on_an_unlisted_route(g35):
    from agentic_core.auth import core
    from fastapi import HTTPException
    sys.path.insert(0, str(ROOT / "scripts"))
    import reviewer_money_census as RMC
    floor = {(m, p): w for w, rs in core.REVIEWER_REFUSED for m, p in rs}
    mine = [op for op in floor if op[1].startswith(("/api/v1/interop/commerce", "/api/v1/interop/ap2"))]
    #  CHANGED ON PURPOSE (merged round G36, W3329) 8 -> 9: the trusted surface's request to sign an open mandate
    #  (POST /api/v1/interop/ap2/surface/requests) joins the floor
    #  CHANGED ON PURPOSE (G44a, FU-2969) 9 -> 10: the flow over a person's own signed mandate
    #  (POST /api/v1/interop/ap2/surface/flows) joins it too
    assert len(mine) == 10 and ("POST", "/api/v1/interop/commerce/orders/{order_id}/refunds") in mine
    assert ("POST", "/api/v1/interop/ap2/mandates/sign") in mine

    class Req:
        def __init__(self, m, p):
            self.method, self.scope = m, {"route": type("R", (), {"path": p})()}
    for m, p in mine:
        with pytest.raises(HTTPException) as e:
            core._refuse_what_a_reviewer_may_not({"role": "reviewer"}, Req(m, p))
        assert e.value.status_code == 403 and "agent commerce" in e.value.detail
        core._refuse_what_a_reviewer_may_not({"role": "user"}, Req(m, p))
    # the facade refuses a review account itself (the reviewer role, and an account the Owner's command made)
    C = g35["C"]
    g35["mp"].setenv("AUTH_ENABLED", "true")
    from agentic_core.interop import delegation as D
    for acct in ({"role": "reviewer", "user_id": "u-r"},
                 {"role": "user", "user_id": "u-o", "account_kind": "owner-review", "review_made_by": "review_accounts",
                  "review_mode": "adult"}):
        g35["mp"].setattr(D, "principal_of", lambda p, a=acct: ("account:" + a["user_id"], a))
        with pytest.raises(C.Refused, match="review account may not pay"):
            C.person(acct)
    # the census: the app holds; a planted unlisted POST fails it; a GET not declared fails it
    ok = [("POST", p, "agentic_core.api.agent_commerce") for (_m, p) in mine]
    assert RMC.problems(ok + [("GET", "/api/v1/interop/commerce/feed", "agentic_core.api.agent_commerce")]) == []
    assert RMC.problems([("GET", "/api/v1/elsewhere", "agentic_core.api.other")]) == [RMC.NOTHING]
    planted = ok + [("POST", "/api/v1/interop/commerce/planted", "agentic_core.api.agent_commerce")]
    assert any("planted" in x for x in RMC.problems(planted))
    assert any("elsewhere" in x for x in RMC.problems(ok + [("DELETE", "/api/v1/x/elsewhere",
                                                             "agentic_core.interop.ap2.routes")]))
    out = subprocess.run([sys.executable, str(ROOT / "scripts" / "reviewer_money_census.py")], cwd=str(ROOT),
                         capture_output=True, text=True, timeout=900)
    assert out.returncode == 0 and "census: ok" in out.stdout, out.stdout[-500:] + out.stderr[-500:]


def test_w3325_no_currency_field_holds_wst_and_real_is_refused_whatever_is_set(g35, monkeypatch):
    M, C = g35["M"], g35["C"]
    from agentic_core.interop.commerce import modes, types
    _listing(M, "l-one")
    s = _session(C)
    assert s["currency"] == "XWS"
    syn = g35["C"]
    C.synthetic_fixture(merchant=ENT, listing_id="x-1", price_minor=300, buyer="platform", balance_minor=10_000)
    s2 = _session(C, mode="synthetic", items=[{"id": "x-1", "quantity": 1}])
    assert s2["currency"] == "XTS"
    bad = dict(C.read()["sessions"][s["id"]], currency="WST")
    with pytest.raises(types.Refused):
        types.check_currency(bad)
    # every currency anywhere in the store is XWS or XTS
    text = json.dumps(C.read())
    assert '"currency": "WST"' not in text and '"WST"' not in text
    # (9) real, and the sandbox, refused with every combination of switches
    for real in ("true", "True", "1", "false", ""):
        for auth in ("true", "false"):
            monkeypatch.setenv("REAL_MONEY_ENABLED", real)
            g35["mp"].setenv("AUTH_ENABLED", auth)
            for mode in ("real", "processor_sandbox", "REAL", None, "live"):
                with pytest.raises(modes.Refused):
                    _session(C, mode=mode)
    g35["mp"].setenv("AUTH_ENABLED", "false")
    # REAL_MONEY_ENABLED is never read by the package
    for f in PKG.glob("*.py"):
        tree = ast.parse(f.read_text(encoding="utf-8"))
        doc = ast.get_docstring(tree, clean=False)
        consts = [n.value for n in ast.walk(tree) if isinstance(n, ast.Constant) and isinstance(n.value, str)
                  and n.value != doc]
        assert not any("REAL_MONEY" in v for v in consts), f.name
    #  CHANGED ON PURPOSE (W3498, FU-2885; the schema vendored at the Owner's sitting G): a synthetic session is
    #  serialised to the vendored schema, and says it is simulated; a WST session never is
    assert types.wire(C.read()["sessions"][s2["id"]])["metadata"]["simulated"] is True
    with pytest.raises(types.Refused, match="OD-P8"):
        types.wire(C.read()["sessions"][s["id"]])


def test_w3325_a_float_is_refused_but_in_the_one_ledger_conversion(g35):
    from agentic_core.interop.commerce import modes, types
    with pytest.raises(types.Refused):
        types.parse_json(b'{"items": [{"id": "a", "quantity": 1.0}]}')
    with pytest.raises(types.Refused):
        types.body({"amount": 2.5}, ("amount",))
    with pytest.raises(modes.Refused):
        modes.minor(2.5)
    assert modes.to_ledger_wst(1234) == 12.34 and modes.minor_of_ledger(12.34) == 1234
    with pytest.raises(modes.Refused):
        modes.minor_of_ledger(0.125)
    offenders = []
    for f in sorted(PKG.glob("*.py")):
        tree = ast.parse(f.read_text(encoding="utf-8"))
        allowed = set()
        for n in ast.walk(tree):
            if isinstance(n, ast.FunctionDef) and n.name == "to_ledger_wst" and f.name == "modes.py":
                allowed |= {id(x) for x in ast.walk(n)}
        for n in ast.walk(tree):
            if id(n) in allowed:
                continue
            if (isinstance(n, ast.Constant) and type(n.value) is float) or (isinstance(n, ast.Name) and n.id == "float") \
                    or isinstance(n, ast.Div):
                offenders.append((f.name, getattr(n, "lineno", 0)))
    assert offenders == [], offenders


def test_w3325_mode_is_fixed_cross_mode_refused_and_idempotency_holds(g35):
    M, C = g35["M"], g35["C"]
    from agentic_core.interop.commerce import modes
    _listing(M, "l-one")
    body = {"mode": "wst", "merchant": ENT, "items": [{"id": "l-one", "quantity": 1}], "idempotency_key": "same-key-1"}
    a = C.create(json.dumps(body), principal="platform")
    b = C.create(json.dumps(body), principal="platform")
    assert a == b and len(C.read()["sessions"]) == 1
    with pytest.raises(C.Refused) as e:
        C.create(json.dumps(dict(body, items=[{"id": "l-one", "quantity": 3}])), principal="platform")
    assert e.value.status == 409
    assert all(r["mode"] == "wst" for r in C.read()["idempotency"].values())
    with pytest.raises(C.Refused, match="mode is fixed"):
        C.update(a["id"], json.dumps({"mode": "synthetic", "idempotency_key": _k()}), principal="platform")
    with pytest.raises(modes.Refused):
        modes.same_mode({"mode": "synthetic"}, {"mode": "wst"})


def test_w3325_another_entitys_listing_held_or_draft_listing_refused(g35):
    M, C = g35["M"], g35["C"]
    _listing(M, "l-two", vsb=ENT2)
    _listing(M, "l-held", status="held")
    _listing(M, "l-free", price=0.0, priced=False)
    for lid in ("l-two", "l-held", "l-free", "l-none"):
        with pytest.raises(C.Refused):
            _session(C, items=[{"id": lid, "quantity": 1}])


def test_w3325_materiality_holds_and_a_concurrent_completion_debits_once(g35):
    M, C, A = g35["M"], g35["C"], g35["A"]
    from agentic_core.economy import governance as GV
    _listing(M, "l-one")
    s = _session(C)
    cid = _approve_checkout(g35, s)
    g35["mp"].setattr(GV, "MATERIALITY_WST", 1.0)
    with pytest.raises(C.Refused) as e:
        _complete(C, s["id"], cid)
    assert e.value.status == 409 and e.value.more.get("hold")
    assert A._read()["uses"].get(cid) is None, "the approval was spent on a held completion"
    g35["mp"].setattr(GV, "MATERIALITY_WST", 1e12)
    _open_wallet()
    before = _balance(_buyer())
    results = []

    def go(i):
        try:
            results.append(_complete(C, s["id"], cid, key=f"race-key-{i:04d}"))
        except C.Refused as r:
            results.append(r)
    ts = [threading.Thread(target=go, args=(i,)) for i in range(6)]
    [t.start() for t in ts]
    [t.join() for t in ts]
    done = [r for r in results if isinstance(r, dict)]
    assert len(done) == 1 and len(C.read()["orders"]) == 1
    after = _balance(_buyer())
    assert round(before - after, 2) == 5.0


def test_w3325_a_price_moved_after_the_approval_charges_nothing_and_marketplace_is_unchanged(g35):
    M, C = g35["M"], g35["C"]
    _listing(M, "l-one")
    s = _session(C)
    cid = _approve_checkout(g35, s)
    _listing(M, "l-one", price=3.0)
    _open_wallet()
    before = _balance(_buyer())
    with pytest.raises(C.Refused, match="the price read now is not the amount the person approved; nothing was"):
        _complete(C, s["id"], cid)
    assert _balance(_buyer()) == before
    # the marketplace's own check, inside its lock, before any debit
    from fastapi import HTTPException
    with pytest.raises(HTTPException) as e:
        asyncio.run(M.purchase("l-one", M.PurchaseRequest(user_id=_buyer(), quantity=2), None, expect_total_wst=5.0))
    assert e.value.status_code == 409 and _balance(_buyer()) == before
    # the route is the extracted function's caller, byte-identical: it passes no expected amount
    src = (ROOT / "agentic_core/api/marketplace.py").read_text(encoding="utf-8")
    route = src[src.index("async def purchase_listing("):src.index("#  W3325 (AP-26, P17.25; merged round G35) - THE PURCHASE")]
    assert "return await purchase(listing_id, req, user)\n" in route and "expect_total_wst" not in route
    r = asyncio.run(M.purchase("l-one", M.PurchaseRequest(user_id="someone-else", quantity=1), None))
    assert r["total_cost_wst"] == 3.0 and set(r) == {"receipt_id", "listing_id", "listing_name", "user_id", "quantity",
                                                     "total_cost_wst", "purchased_at", "status",
                                                     "revenue_recognised_for",
                                                     #  G193 (FU-3554), on purpose: whose sale, and which wallet paid
                                                     "wallet_id", "seller_vsb"}


# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
#  W3326 (AP-27, P17.26) - feed, orders, refunds, disputes, webhooks
# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════

def _order(g35, mode="wst"):
    M, C = g35["M"], g35["C"]
    if mode == "wst":
        _listing(M, "l-one")
        s = _session(C)
    else:
        C.synthetic_fixture(merchant=ENT, listing_id="x-1", price_minor=300, buyer="platform", balance_minor=10_000)
        s = _session(C, mode="synthetic", items=[{"id": "x-1", "quantity": 2}])
    return _complete(C, s["id"], _approve_checkout(g35, s))


def _refund(g35, o, amount, mode=None, key=None, approve=True):
    from agentic_core.interop.commerce import refunds as RF
    st = g35["C"].read()["orders"][o["id"]]
    cid = _approval(g35["A"], RF.ACTION, [o["id"]], RF.approval_args(st, amount, "made up"), high=True) \
        if approve else None
    body = {"amount": amount, "mode": mode or o["mode"], "reason": "made up", "approval_id": cid,
            "idempotency_key": key or _k()}
    return asyncio.run(RF.refund(o["id"], json.dumps(body), principal="platform"))


def test_w3326_a_refund_above_the_order_refused_and_a_refund_needs_a_persons_high_approval(g35):
    C = g35["C"]
    o = _order(g35, "synthetic")
    assert o["captured"] == 600
    with pytest.raises(C.Refused, match="never above"):
        _refund(g35, o, 601)
    with pytest.raises(C.Refused):
        _refund(g35, o, 100, approve=False)
    r = _refund(g35, o, 400)
    assert r["order_status"] == "partially_refunded" and r["mode"] == "synthetic"
    with pytest.raises(C.Refused, match="never above"):
        _refund(g35, o, 201)
    assert _refund(g35, o, 200)["order_status"] == "refunded"
    # a synthetic order refunded in WST: refused (S-14)
    o2 = _order(g35, "synthetic")
    from agentic_core.interop.commerce import modes
    with pytest.raises(modes.Refused):
        _refund(g35, o2, 100, mode="wst")


def test_w3326_a_wst_refund_goes_through_the_marketplace_and_the_merchants_books(g35):
    o = _order(g35, "wst")
    before = _balance(_buyer())
    r = _refund(g35, o, 250)
    assert r["order_status"] == "partially_refunded"
    assert round(_balance(_buyer()) - before, 2) == 2.5
    ev = json.loads((g35["data"] / "revenue_events.json").read_text(encoding="utf-8"))
    rows = ev if isinstance(ev, list) else ev.get("events", ev)
    assert any(isinstance(x, dict) and x.get("source") == "commerce_refund" and x.get("ref") == o["id"] for x in rows)


def test_w3326_a_refund_never_reaches_another_wallet_when_the_buyer_cannot_be_read(g35):
    """Review 1 of G35: a WST order whose buyer account cannot be read now (erased, or the users store not read whole)
    was credited to the single-user owner's wallet (checkout.buyer_name's fallback), after the approval was spent.
    Now refused before the approval is taken; no wallet moves."""
    from agentic_core.auth import owner_ids
    from agentic_core.interop.commerce import orders as OR, refunds as RF
    from agentic_core.ops import approvals
    C = g35["C"]
    o = _order(g35, "wst")
    with C.lock():
        d = C.read()
        d["orders"][o["id"]]["buyer"] = "account:u-gone"
        C.write(d)
    g35["mp"].setenv("AUTH_ENABLED", "true")
    g35["mp"].setattr(owner_ids, "account_by_id", lambda uid: None)
    g35["mp"].setattr(C, "person", lambda p: ("account:u-m", {"user_id": "u-m", "username": "merchant-owner"}))
    g35["mp"].setattr(OR, "merchant_side", lambda *a: True)
    claimed = []
    g35["mp"].setattr(approvals, "claim_exact", lambda ex: claimed.append(ex) or {})
    before = _balance(_buyer())
    body = {"amount": 100, "mode": "wst", "reason": "r", "approval_id": "cca-x", "idempotency_key": _k()}
    with pytest.raises(C.Refused, match="cannot be read now"):
        asyncio.run(RF.refund(o["id"], json.dumps(body), principal="platform"))
    assert _balance(_buyer()) == before and claimed == []
    assert C.read()["orders"][o["id"]]["refunded"] == 0


def test_w3326_a_webhook_with_a_far_timestamp_is_refused_not_a_crash(g35):
    """Review 1 of G35: a 12-digit webhook-timestamp raised ValueError (year out of range) instead of a refusal."""
    from agentic_core.interop import peers as PE
    from agentic_core.interop.commerce import webhooks as W
    C = g35["C"]
    o = _order(g35, "synthetic")
    pid = _commerce_peer(g35)                                  # CHANGED ON PURPOSE (G73, FU-2888): a commerce peer
    secret = W.set_key(pid, terminal_check=lambda: None).encode()
    g35["mp"].setenv("COMMERCE_WEBHOOKS", "true")
    body = json.dumps({"type": "order.updated", "mode": "synthetic", "order_id": o["id"], "data": {}}).encode()
    eid = "evt_" + "f" * 20
    for ts in ("999999999999", "99999999999"):
        with pytest.raises(C.Refused, match="window"):
            W.receive(pid, {"webhook-id": eid, "webhook-timestamp": ts,
                            "webhook-signature": W.signature(secret, eid, ts, body)}, body)


def test_w3326_a_dispute_moves_no_money(g35):
    from agentic_core.interop.commerce import disputes as DP
    C = g35["C"]
    o = _order(g35, "synthetic")
    bal = C.read()["synthetic_balances"]["buyers"]["platform"]
    d = DP.open_dispute(json.dumps({"order_id": o["id"], "reason": "made up", "idempotency_key": _k()}),
                        principal="platform")
    for to in ("under_review", "resolved_for_buyer"):
        d = DP.move(d["id"], json.dumps({"to": to, "idempotency_key": _k()}), principal="platform")
    assert d["state"] == "resolved_for_buyer" and "moves no money" in d["money"]
    assert C.read()["synthetic_balances"]["buyers"]["platform"] == bal
    assert C.read()["orders"][o["id"]]["refunded"] == 0 and not C.read()["refunds"]
    tree = ast.parse((PKG / "disputes.py").read_text(encoding="utf-8"))
    names = {n.attr for n in ast.walk(tree) if isinstance(n, ast.Attribute)} | \
        {a.name for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) for a in n.names}
    assert not names & {"refund", "refunds", "purchase", "credit_tokens", "consume_tokens", "record_event",
                        "_refund_or_record", "synthetic_balances"}, names
    with pytest.raises(C.Refused):
        DP.move(d["id"], json.dumps({"to": "under_review", "idempotency_key": _k()}), principal="agent:shopping")


def test_w3326_the_feed_lists_only_the_entitys_own_active_listings_and_no_persons_data(g35):
    from agentic_core.interop.commerce import feed as F
    M = g35["M"]
    _listing(M, "l-one")
    _listing(M, "l-two", vsb=ENT2)
    _listing(M, "l-held", status="held")
    _listing(M, "l-draft", status="draft")
    f = F.feed(ENT)
    assert [i["id"] for i in f["items"]] == ["l-one"]
    assert f["items"][0]["price"] == {"amount": 250, "currency": "XWS"}
    assert set(f["items"][0]) == set(F.FIELDS)
    assert "seller-name" not in json.dumps(f) and "creator" not in json.dumps(f)
    assert [i["id"] for i in F.feed(ENT2)["items"]] == ["l-two"]


def test_w3326_webhooks_are_off_signed_and_a_replay_is_refused(g35):
    from agentic_core.interop import peers as PE
    from agentic_core.interop.commerce import webhooks as W
    C = g35["C"]
    o = _order(g35, "synthetic")
    #  CHANGED ON PURPOSE (G73, FU-2888): the peer's trust names ACP_COMMERCE and the event's type
    pid = _commerce_peer(g35)
    secret = W.set_key(pid, terminal_check=lambda: None)
    sealed = (g35["data"] / "keys" / "commerce_webhooks.json").read_text(encoding="utf-8")
    assert secret not in sealed
    if sys.platform != "win32":
        assert oct((g35["data"] / "keys" / "commerce_webhooks.json").stat().st_mode & 0o777) == "0o600"
    body = json.dumps({"type": "order.updated", "mode": "synthetic", "order_id": o["id"], "data": {}}).encode()
    ts = str(int(time.time()))
    eid = "evt_" + "a" * 20

    def hdr(sig=None, t=ts, i=eid):
        return {"webhook-id": i, "webhook-timestamp": t,
                "webhook-signature": sig or W.signature(secret.encode(), i, t, body)}
    with pytest.raises(C.Refused, match="off"):
        W.receive(pid, hdr(), body)
    g35["mp"].setenv("COMMERCE_WEBHOOKS", "true")
    with pytest.raises(C.Refused, match="signature"):
        W.receive(pid, hdr(sig="v1,AAAA"), body)
    with pytest.raises(C.Refused, match="window"):
        W.receive(pid, hdr(t=str(int(time.time()) - 600)), body)
    #  review 2 (G35): a timestamp past the calendar's range is refused as outside the window, never a ValueError
    with pytest.raises(C.Refused, match="window"):
        W.receive(pid, hdr(t="999999999999"), body)
    rec = W.receive(pid, hdr(), body)
    assert rec["moved"].startswith("nothing") and rec["mode"] == "synthetic"
    with pytest.raises(C.Refused, match="replay"):
        W.receive(pid, hdr(), body)
    wst = json.dumps({"type": "order.updated", "mode": "wst", "order_id": o["id"], "data": {}}).encode()
    from agentic_core.interop.commerce import modes
    with pytest.raises(modes.Refused):
        W.receive(pid, {"webhook-id": "evt_" + "b" * 20, "webhook-timestamp": ts,
                        "webhook-signature": W.signature(secret.encode(), "evt_" + "b" * 20, ts, wst)}, wst)
    # inbound only: nothing in the package sends
    src = (PKG / "webhooks.py").read_text(encoding="utf-8")
    assert "PeerSender" not in src and "httpx" not in src and "urllib" not in src


# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
#  W3328 (AP-29, P17.28) - AP2 mandates
# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════

def _claims(kind="OpenCheckoutMandate", max_total=1000, hours=2):
    c = {"type": kind, "ap2_version": "0.2", "mode": "synthetic", "person": "platform", "merchant": ENT,
         "expires_at": int(time.time()) + int(hours * 3600)}
    c["constraints"] = ({"currency": "XTS", "max_total": max_total, "items": ["x-1", "x-2"]}
                        if kind == "OpenCheckoutMandate" else {"currency": "XTS", "max_amount": max_total, "payee": ENT})
    return c


def _signed(g35, claims=None):
    from agentic_core.interop.ap2 import mandates as MD
    c = claims or _claims()
    cid = _approval(g35["A"], MD.ACTION, [MD.digest(c)], MD.approval_args(c), high=True)
    return MD.sign_open(c, principal="platform", approval_id=cid, surface=MD.SURFACE), c


def test_w3328_only_the_surface_with_a_persons_high_approval_signs_and_no_agent_does(g35):
    from agentic_core.interop.ap2 import mandates as MD
    c = _claims()
    cid = _approval(g35["A"], MD.ACTION, [MD.digest(c)], MD.approval_args(c), high=True)
    for surface in (None, object(), "SURFACE", MD._Surface()):
        with pytest.raises(MD.Refused, match="trusted surface"):
            MD.sign_open(c, principal="platform", approval_id=cid, surface=surface)
    for who in ("agent:shopping", "model:x", "peer-" + "1" * 32, "loop:x"):
        with pytest.raises(MD.Refused):
            MD.sign_open(c, principal=who, approval_id=cid, surface=MD.SURFACE)
    # a digest that differs (one byte of the claims) is refused at signing
    with pytest.raises(MD.Refused):
        MD.sign_open(dict(c, constraints=dict(c["constraints"], max_total=1001)), principal="platform",
                     approval_id=cid, surface=MD.SURFACE)
    # a MEDIUM (unratified) approval is not enough
    c2 = _claims(max_total=900)
    med = _approval(g35["A"], MD.ACTION, [MD.digest(c2)], MD.approval_args(c2), high=False)
    with pytest.raises(MD.Refused):
        MD.sign_open(c2, principal="platform", approval_id=med, surface=MD.SURFACE)
    tok = MD.sign_open(c, principal="platform", approval_id=cid, surface=MD.SURFACE)
    assert tok.count("~") >= 2
    # the agent only proposes: a proposal is signed by no one
    assert MD.propose_cart(by="agent:shopping", merchant=ENT, items=["x-1"])["signed"] is False
    # no module but the surface's route names SURFACE or sign_open
    hits = []
    for f in (ROOT / "agentic_core").rglob("*.py"):
        rel = f.relative_to(ROOT).as_posix()
        if rel in ("agentic_core/interop/ap2/mandates.py", "agentic_core/api/ap2_surface.py"):
            continue
        t = f.read_text(encoding="utf-8", errors="replace")
        if "sign_open" in t or "SURFACE" in t and "mandates" in t:
            hits.append(rel)
    assert hits == [], hits


def test_w3328_v01_refused_and_simulation_only(g35):
    from agentic_core.interop.ap2 import mandates as MD
    for bad in (dict(_claims(), type="IntentMandate"), dict(_claims(), type="CartMandate"),
                dict(_claims(), ap2_version="0.1")):
        with pytest.raises(MD.Refused, match="v0.1"):
            MD.check_open_claims(bad)
    with pytest.raises(MD.Refused, match="simulation"):
        MD.check_open_claims(dict(_claims(), mode="wst"))
    with pytest.raises(MD.Refused):
        MD.check_open_claims(dict(_claims(), constraints={"currency": "WST", "max_total": 1, "items": ["x"]}))


def test_w3328_tampered_wrong_audience_replay_expiry_and_binding_refused(g35):
    from agentic_core.interop.ap2 import closer as CL, mandates as MD, sdjwt as SJ, trust as T
    tok, c = _signed(g35)
    cart = {"currency": "XTS", "total": 700, "items": [{"id": "x-1", "quantity": 2, "unit_amount": 350}]}
    closed = CL.close(tok, cart=cart)
    p = CL.present(tok, aud=ENT)
    ok = MD.verify_chain(p["presented"], closed, aud=ENT, nonce=p["nonce"])
    assert ok["closed"]["cart"]["total"] == 700 and "cnf" not in ok["closed"]
    # reused nonce: a replay
    with pytest.raises(MD.Refused, match="replay"):
        MD.verify_chain(p["presented"], closed, aud=ENT, nonce=p["nonce"])
    # wrong audience
    p2 = CL.present(tok, aud=ENT)
    with pytest.raises(MD.Refused, match="audience"):
        MD.verify_chain(p2["presented"], closed, aud=ENT2, nonce=p2["nonce"])
    # a tampered disclosure (the constraints widened)
    jws, *discs, _ = tok.split("~")
    raw = json.loads(SJ.unb64u(discs[0]))
    if raw[1] == "constraints":
        raw[2]["max_total"] = 10 ** 6
    else:
        raw[2] = raw[2] + 1
    forged = jws + "~" + SJ.b64u(json.dumps(raw).encode()) + "~" + "~".join(discs[1:]) + "~"
    with pytest.raises(MD.Refused, match="tampered"):
        CL.close(forged, cart=cart)
    # a key binding made by another key than cnf's
    other = SJ.new_key()
    wrong = SJ.present(tok, other, aud=ENT, nonce="n-" + "c" * 20, iat=int(time.time()))
    with pytest.raises(MD.Refused):
        MD.verify_chain(wrong, closed, aud=ENT, nonce="n-" + "c" * 20)
    # no key binding at all on a cnf-bound token
    with pytest.raises(MD.Refused, match="key-binding"):
        MD.verify_chain(tok, closed, aud=ENT, nonce="n")
    # expired
    with pytest.raises(MD.Refused, match="expired"):
        CL.close(tok, cart=cart, now=c["expires_at"] + 1)
    # alg none and a header carrying a key: refused
    hdr = SJ.b64u(json.dumps({"alg": "none", "typ": MD.TYP}).encode())
    with pytest.raises(MD.Refused, match="none"):
        CL.close(hdr + "." + jws.split(".")[1] + ".~" + "~".join(discs) + "~", cart=cart)
    # a closed hop past the open constraints is never minted; one signed by another key is refused
    with pytest.raises(MD.Refused, match="exceeds"):
        CL.close(tok, cart={"currency": "XTS", "total": 1050, "items": [{"id": "x-1", "quantity": 3,
                                                                         "unit_amount": 350}]})
    with pytest.raises(MD.Refused, match="allows"):
        CL.close(tok, cart={"currency": "XTS", "total": 10, "items": [{"id": "x-9", "quantity": 1, "unit_amount": 10}]})
    rogue = SJ.issue(SJ.new_key(), typ=MD.TYP, iat=int(time.time()), exp=c["expires_at"],
                     claims={"type": "CheckoutMandate", "ap2_version": "0.2", "mode": "synthetic", "merchant": ENT,
                             "parent": MD.parent_digest(tok)},
                     disclose={"cart": {"currency": "XTS", "total": 990, "items": [{"id": "x-1", "quantity": 1,
                                                                                   "unit_amount": 990}]}})
    p3 = CL.present(tok, aud=ENT)
    with pytest.raises(MD.Refused, match="signature"):
        MD.verify_chain(p3["presented"], rogue, aud=ENT, nonce=p3["nonce"])
    # a receipt for another leaf
    r = MD.receipt(closed, receipt_id="r-1")
    MD.check_receipt(r, closed)
    other_closed = CL.close(tok, cart={"currency": "XTS", "total": 350, "items": [{"id": "x-1", "quantity": 1,
                                                                                  "unit_amount": 350}]})
    with pytest.raises(MD.Refused, match="another leaf"):
        MD.check_receipt(r, other_closed)
    # a mandate made (signed) by an agent's own key with a forged certificate: refused
    with pytest.raises(T.Refused):
        T.certify("agent:shopping", int(time.time()))
    # no real root is ever accepted
    with pytest.raises(T.Refused, match="no real trust root"):
        T.accept_root(SJ.public_jwk(SJ.new_key()))
    assert T.REAL_ROOTS == () and "STAND-IN TEST ROOT" in T.TEST_ROOT_LABEL


def test_w3328_payment_mandates_and_the_closer_is_imported_by_no_tool_loop_or_agent(g35):
    from agentic_core.interop.ap2 import closer as CL, mandates as MD
    tok, _c = _signed(g35, _claims("OpenPaymentMandate", max_total=500))
    closed = CL.close(tok, payment={"currency": "XTS", "amount": 500, "payee": ENT})
    p = CL.present(tok, aud=ENT)
    assert MD.verify_chain(p["presented"], closed, aud=ENT, nonce=p["nonce"])["closed"]["type"] == "PaymentMandate"
    with pytest.raises(MD.Refused, match="exceeds"):
        CL.close(tok, payment={"currency": "XTS", "amount": 501, "payee": ENT})
    importers = []
    for f in (ROOT / "agentic_core").rglob("*.py"):
        rel = f.relative_to(ROOT).as_posix()
        if rel == "agentic_core/interop/ap2/closer.py" or rel in CL.ALLOWED_IMPORTERS:
            continue
        try:
            tree = ast.parse(f.read_text(encoding="utf-8", errors="replace"))
        except SyntaxError:
            continue
        for n in ast.walk(tree):
            mods = []
            if isinstance(n, ast.Import):
                mods = [a.name for a in n.names]
            elif isinstance(n, ast.ImportFrom):
                mods = [(n.module or "") + "." + a.name for a in n.names] + [n.module or ""]
            if any(m.endswith("ap2.closer") or m == "agentic_core.interop.ap2.closer" for m in mods):
                importers.append(rel)
    assert importers == [], importers


def test_w3328_no_key_material_in_a_tracked_file(g35):
    tok, _c = _signed(g35)
    assert any((g35["data"] / "interop" / "ap2" / "keys").glob("person-*.pem"))
    assert (g35["data"] / "interop" / "ap2" / "test_roots" / "root.pem").exists()
    tracked = subprocess.run(["git", "ls-files"], cwd=str(ROOT), capture_output=True, text=True).stdout.split()
    assert not [t for t in tracked if t.startswith("data/interop/")]
    pem = re.compile(r"BEGIN (EC |)PRIVATE KEY")
    found = []
    for t in tracked:
        if t.startswith(("agentic_core/interop/", "scripts/reviewer_money", "integration_tests/test_g35")):
            if pem.search((ROOT / t).read_text(encoding="utf-8", errors="replace")):
                found.append(t)
    assert found == []


# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
#  the landing
# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════

def test_g35_the_routes_are_mounted_behind_who_is_calling_and_nothing_is_installed(g35):
    from fastapi.routing import APIRoute
    from agentic_core.app_mvp import app
    ops = {(m, r.path) for r in app.routes if isinstance(r, APIRoute) for m in (r.methods or ())}
    assert ("POST", "/api/v1/interop/commerce/checkout_sessions/{checkout_session_id}/complete") in ops
    assert ("POST", "/api/v1/interop/ap2/mandates/sign") in ops
    for f in ("requirements.txt", "pyproject.toml", "poetry.lock"):
        text = (ROOT / f).read_text(encoding="utf-8").lower()
        assert not re.search(r"(?m)^\s*(name\s*=\s*\")?(ap2|agentic-commerce-protocol)\b", text), f
    reg = json.loads((ROOT / "docs/PROTOCOL_REGISTER.json").read_text(encoding="utf-8"))
    rows = {r["namespace"]: r for r in reg["rows"]}
    assert rows["ACP_COMMERCE"]["status"] == "built_off" and rows["AP2"]["status"] == "built_off"
    assert "ap2" in rows["AP2"]["refused_packages"]
    assert "agentic-commerce-protocol" in rows["ACP_COMMERCE"]["refused_packages"]


def test_g35_the_route_answers_through_the_app(g35):
    from fastapi.testclient import TestClient
    from agentic_core.app_mvp import app
    M = g35["M"]
    _listing(M, "l-one")
    c = TestClient(app)
    r = c.post("/api/v1/interop/commerce/checkout_sessions",
               content=json.dumps({"mode": "real", "merchant": ENT, "items": [{"id": "l-one", "quantity": 1}],
                                   "idempotency_key": _k()}))
    assert r.status_code in (409, 422) and "real money is not available" in r.text
    r = c.post("/api/v1/interop/commerce/checkout_sessions",
               content=b'{"mode": "wst", "merchant": "' + ENT.encode() + b'", "items": [{"id": "l-one", "quantity": 1.5}],'
                       b' "idempotency_key": "kkkkkkkkkk"}')
    assert r.status_code == 422
    r = c.post("/api/v1/interop/commerce/checkout_sessions",
               content=json.dumps({"mode": "wst", "merchant": ENT, "items": [{"id": "l-one", "quantity": 1}],
                                   "idempotency_key": _k()}))
    assert r.status_code == 200 and r.json()["currency"] == "XWS"
    sid = r.json()["id"]
    assert c.get(f"/api/v1/interop/commerce/checkout_sessions/{sid}").json()["id"] == sid
    r = c.post(f"/api/v1/interop/commerce/checkout_sessions/{sid}/complete",
               content=json.dumps({"idempotency_key": _k()}))
    assert r.status_code == 403
    r = c.post("/api/v1/interop/ap2/mandates/sign", content=json.dumps({"claims": _claims(), "approval_id": None}))
    assert r.status_code == 403
