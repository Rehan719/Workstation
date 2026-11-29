"""LANE-L W1804 (P5.9 clause 2) - invoices and bills as records in virtual WST: raised by one registered entity on
another, a draft until a person approves it, the payer's bill from then on, never edited once approved, settled only
through the transfer between the two entities held for a person at any amount, and read "settled" only when that
transfer's posting is found; the books' reconciliation names the three ways they can disagree.

Built in lane L (the Owner's local session) beside the cloud's rounds; the cloud moves this guard into the spine at
integration. Its own copy of the spine's `client` fixture is here, so this file runs alone:
    python -m pytest integration_tests/test_lane_l_w1804.py -q
The page's half is components/enterprise/InvoicesPanel.test.tsx, run with vitest.
"""
import asyncio
import json
import os
import pathlib
import uuid

import pytest
from fastapi.testclient import TestClient

os.environ.setdefault("AI_DISABLE_LOCAL", "1")
ROOT = pathlib.Path(__file__).resolve().parents[1]


def _refuse_an_unisolated_run(env=os.environ):
    """As the spine's (W748): never against the repository's own data/."""
    real = os.path.normcase(os.path.realpath(ROOT / "data"))
    roots = [env.get("DATA_DIR") or "", env.get("WORKSTATION_DATA_DIR") or ""]
    if not all(roots) or any(os.path.normcase(os.path.realpath(r)) == real for r in roots):
        raise RuntimeError("DATA_DIR or WORKSTATION_DATA_DIR is not set, or names the repository's own data/: run this "
                           "file with integration_tests/conftest.py loaded.")


_refuse_an_unisolated_run()


@pytest.fixture(scope="module")
def client():
    """The spine's fixture (W748): the startup heartbeat loop is stopped, and none is left running."""
    from agentic_core.app_mvp import app
    with TestClient(app, raise_server_exceptions=True) as c:
        from agentic_core.organism import heartbeat as hb

        async def _stop():
            hb.heartbeat.stop()
            t = hb.heartbeat._task
            if t is not None and not t.done():
                t.cancel()
                await asyncio.wait({t})
        c.portal.call(_stop)
        yield c
        import gc
        alive = [id(o) for o in gc.get_objects() if type(o).__name__ == "OrganismHeartbeat"
                 and callable(getattr(getattr(o, "_task", None), "done", None)) and not o._task.done()]
        assert not alive, "a test started the heartbeat loop again and left it running"


def _accounts(client, monkeypatch, tag):
    import agentic_core.auth.core as ac
    monkeypatch.setenv("AUTH_ENABLED", "true")
    names = {"own": f"w1804-own-{tag}", "two": f"w1804-two-{tag}", "adm": f"w1804-adm-{tag}", "rv": f"w1804-rv-{tag}"}
    roles = {"own": "user", "two": "user", "adm": "admin", "rv": ac.REVIEWER_ROLE}
    users = ac._load_users()
    for k, n in names.items():
        users[n] = {"user_id": n, "username": n, "hashed_password": ac._pwd_ctx.hash("pw12345678"), "role": roles[k],
                    "created_at": "2026-11-29T00:00:00Z", "api_keys": []}
    ac._save_users(users)
    H = {}
    for k, n in names.items():
        t = client.post("/api/v1/auth/token", data={"username": n, "password": "pw12345678"})
        assert t.status_code == 200, (k, t.text[:200])
        H[k] = {"Authorization": "Bearer " + t.json()["access_token"]}
    return names, H


def _debits(vsb, xid):
    from agentic_core.economy import transfers as tr
    path = tr._ledger_path(vsb)
    ps = json.loads(path.read_text(encoding="utf-8")).get("postings") or [] if path.exists() else []
    return [p for p in ps if tr._posting_names(p, xid)]


def test_w1804_an_invoice_between_two_registered_entities_is_settled_once_through_their_transfer_and_read_settled_only_from_the_posting(
        client, monkeypatch):
    """W1804 (lane L). Held with sign-in on in this process only, made-up accounts and two made-up entities of one
    account, registered on the roster for this test and taken off it after:
    L1 raised as a draft, approved by a person, held at Change Control at any amount (no threshold, nothing paid),
       approved there, settled: ONE transfer, ONE debit in the payer's ledger, read settled only once that debit is
       found; both ledgers' trial balances hold after every step;
    L2 the same invoice sent twice is one invoice; the same number with other lines, and a second for one contract,
       refused; an approved invoice's edit 409 with nothing written; a party not on the roster refused with why; a
       second person answered as for no invoice; a reviewer refused;
    L3 a settlement asked again pays nothing; an invoice planted as settled with no posting reads not settled;
    L4 the reconciliation names (a) a settled invoice with no posting, (b) a settlement debit naming an invoice no
       invoice holds, (c) an invoice whose amount differs from its debit; the read writes nothing;
    L5 the settlement's hold title is reserved; raise, approve and settle are money acts a reviewer is refused; the
       store is in the retention register; VAT reads not_determined and nothing computes a tax."""
    from agentic_core.api import vsb as _vsb
    from agentic_core.economy import governance as gov
    from agentic_core.economy import invoices as inv_mod
    from agentic_core.economy import living_vsbs as lv
    from agentic_core.economy.ledger import VirtualLedger
    tag = uuid.uuid4().hex[:6]
    N, H = _accounts(client, monkeypatch, tag)
    ea, eb, ec = f"vsb-w1804-a-{tag}", f"vsb-w1804-b-{tag}", f"vsb-w1804-c-{tag}"
    for v, nm in ((ea, "A"), (eb, "B"), (ec, "C")):
        _vsb._save_vsb({"vsb_id": v, "name": f"W1804 made-up {nm} {tag}", "owner_id": N["own"]})
    lv.register(ea, name=f"W1804 made-up A {tag}")
    lv.register(eb, name=f"W1804 made-up B {tag}")
    try:
        lb = VirtualLedger(eb)
        lb.record("revenue", 1000.0, memo="w1804 a made-up intake")
        lb.record("reserves", 600.0, memo="w1804 a made-up reserve")
        store = inv_mod._path()
        body = {"issuer_vsb": ea, "payer_vsb": eb, "number": f"W1804-{tag}-1",
                "lines": [{"description": "w1804 made-up bookkeeping", "amount_wst": 250},
                          {"description": "w1804 made-up filing", "amount_wst": 50}], "total_wst": 300}

        def tb_both():
            for v in (ea, eb):
                if VirtualLedger(v).path.exists():
                    assert VirtualLedger(v).trial_balance()["balanced"], v

        #  L1 - raise, approve, hold, approve at Change Control, settle
        r = client.post("/api/v1/economy/invoices", headers=H["own"], json=body)
        assert r.status_code == 200, r.text[:300]
        inv = r.json()
        iid = inv["invoice_id"]
        assert (inv["state"], inv["reads"], inv["total_wst"], inv["vat"], inv["currency"]) == (
            "draft", "draft", 300.0, "not_determined", inv_mod.CURRENCY), inv
        tb_both()
        a = client.post(f"/api/v1/economy/invoices/{iid}/approve", headers=H["own"])
        assert a.status_code == 200 and a.json()["state"] == "approved" and a.json()["approved_by"] == N["own"], a.text[:300]
        tb_both()
        s1 = client.post(f"/api/v1/economy/invoices/{iid}/settle", headers=H["own"])
        assert s1.status_code == 200, s1.text[:300]
        s1 = s1.json()
        xid = s1["settling"]["transfer_id"]
        assert s1["state"] == "settlement_held" and s1["reads"] == "settlement_held", s1
        assert s1["governance"]["materiality_threshold_wst"] is None and s1["governance"]["cca_id"], s1["governance"]
        assert _debits(eb, xid) == [], "a held settlement paid"
        tb_both()
        from agentic_core.api import change_control as cca
        rec = cca._load_change(s1["governance"]["cca_id"])
        assert rec["title"] == gov.INVOICE_HOLD_TITLE_PREFIX + iid, rec["title"]
        again_held = client.post(f"/api/v1/economy/invoices/{iid}/settle", headers=H["own"]).json()
        assert again_held["state"] == "settlement_held" and again_held["settling"]["transfer_id"] == xid
        assert _debits(eb, xid) == []
        d = client.post(f"/api/v1/cca/{s1['governance']['cca_id']}/review", headers=H["adm"], json={
            "override_decision": "approved", "admin_decision_for_critical": True, "reviewer_notes": "w1804"})
        assert d.status_code == 200, d.text[:300]
        s2 = client.post(f"/api/v1/economy/invoices/{iid}/settle", headers=H["own"])
        assert s2.status_code == 200, s2.text[:300]
        s2 = s2.json()
        assert (s2["state"], s2["reads"]) == ("settled", "settled"), s2
        debits = _debits(eb, xid)
        assert len(debits) == 1 and debits[0]["amount"] == 300.0 and inv_mod.memo_of(inv) in debits[0]["memo"], debits
        assert s2["settled_by_posting"] == debits[0]["posting_id"]
        tb_both()

        #  L3 - settled again: nothing more paid
        s3 = client.post(f"/api/v1/economy/invoices/{iid}/settle", headers=H["own"]).json()
        assert s3["note"] == "Already settled: nothing more was paid." and len(_debits(eb, xid)) == 1, s3
        tb_both()

        #  L2 - one invoice for one request; numbers and contracts unique; never edited once approved; parties
        again = client.post("/api/v1/economy/invoices", headers=H["own"], json=body).json()
        assert again["invoice_id"] == iid and again["already_raised"] is True, again
        other = client.post("/api/v1/economy/invoices", headers=H["own"], json={
            **body, "lines": [{"description": "w1804 other", "amount_wst": 300}]})
        assert other.status_code == 409 and "a second invoice with the same number is refused" in other.json()["detail"]
        c1 = client.post("/api/v1/economy/invoices", headers=H["own"], json={
            **body, "number": f"W1804-{tag}-2", "contract_id": f"ctr-w1804-{tag}"})
        assert c1.status_code == 200, c1.text[:300]
        c2 = client.post("/api/v1/economy/invoices", headers=H["own"], json={
            **body, "number": f"W1804-{tag}-3", "contract_id": f"ctr-w1804-{tag}"})
        assert c2.status_code == 409 and "already has an invoice" in c2.json()["detail"], c2.text[:300]
        before = store.read_bytes()
        e = client.put(f"/api/v1/economy/invoices/{iid}", headers=H["own"], json={
            "lines": [{"description": "w1804 changed", "amount_wst": 1}], "total_wst": 1})
        assert e.status_code == 409 and "never edited" in e.json()["detail"] and store.read_bytes() == before, e.text[:300]
        third = client.post("/api/v1/economy/invoices", headers=H["own"], json={**body, "payer_vsb": ec,
                                                                              "number": f"W1804-{tag}-4"})
        assert third.status_code == 409 and inv_mod.OWN_ONLY in third.json()["detail"], third.text[:300]
        bad_total = client.post("/api/v1/economy/invoices", headers=H["own"], json={**body, "number": f"W1804-{tag}-5",
                                                                                   "total_wst": 299})
        assert bad_total.status_code == 422 and "not the sum of the lines entered" in bad_total.json()["detail"]
        assert client.post("/api/v1/economy/invoices", headers=H["two"], json={**body, "number": "x"}).status_code == 404
        assert client.get(f"/api/v1/economy/invoices/{iid}", headers=H["two"]).status_code == 404
        assert client.post(f"/api/v1/economy/invoices/{iid}/settle", headers=H["two"]).status_code == 404
        rv = client.post("/api/v1/economy/invoices", headers=H["rv"], json={**body, "number": "x"})
        assert rv.status_code == 403, rv.text[:300]
        assert client.post(f"/api/v1/economy/invoices/{iid}/settle", headers=H["rv"]).status_code == 403

        #  L3 - a stored "settled" with no posting reads as not settled
        p_id = c1.json()["invoice_id"]
        doc = json.loads(store.read_text(encoding="utf-8"))
        doc["invoices"][p_id]["state"] = "settled"
        store.write_bytes(json.dumps(doc, indent=2).encode("utf-8"))
        rd = client.get(f"/api/v1/economy/invoices/{p_id}", headers=H["own"]).json()
        assert rd["state"] == "settled" and rd["reads"] == "not settled" and "no debit" in rd["reads_basis"], rd

        #  L4 - the reconciliation names (a), (b) and (c); the read writes nothing
        lb.post("transfer_out", "reserve_fund", 5.0, memo=(f"inter-VSB transfer → {ea} (xfer-w1804{tag}) — invoice "
                                                           f"W1804-{tag}-9 (inv-00000{tag[:5]}) settlement"))
        doc = json.loads(store.read_text(encoding="utf-8"))
        doc["invoices"][iid]["total_wst"] = 299.0
        store.write_bytes(json.dumps(doc, indent=2).encode("utf-8"))
        snap = {pth: pth.read_bytes() for pth in (store, VirtualLedger(eb).path)}
        rc = client.get("/api/v1/economy/reconciliation", headers=H["adm"])
        assert rc.status_code == 200, rc.text[:300]
        ri = rc.json()["invoices"]
        assert p_id in [x["invoice_id"] for x in ri["marked_settled_with_no_posting"]], ri
        assert iid not in [x["invoice_id"] for x in ri["marked_settled_with_no_posting"]]
        assert any(x["names_invoice"] == f"inv-00000{tag[:5]}" and x["vsb_id"] == eb
                   for x in ri["posting_names_no_invoice"]), ri["posting_names_no_invoice"]
        assert not any(x["names_invoice"] == iid for x in ri["posting_names_no_invoice"]), "a real settlement flagged"
        assert [x["invoice_id"] for x in ri["amount_differs"] if x["invoice_id"] in (iid, p_id)] == [iid], ri
        assert "capital_fund" in rc.json()
        assert {pth: pth.read_bytes() for pth in snap} == snap, "the reconciliation wrote"

        #  L5 - the title reserved, the money acts refused to a reviewer, the store in the register
        sub = client.post("/api/v1/cca/submit", headers=H["adm"], json={
            "title": gov.INVOICE_HOLD_TITLE_PREFIX + "inv-w1804", "description": "w1804", "change_type": "config_minor"})
        assert sub.status_code == 422 and "[economy] invoice settlement" in sub.json()["detail"], sub.text[:300]
        from agentic_core.auth import core as ac
        for route in (("POST", "/api/v1/economy/invoices"), ("PUT", "/api/v1/economy/invoices/{invoice_id}"),
                      ("POST", "/api/v1/economy/invoices/{invoice_id}/approve"),
                      ("POST", "/api/v1/economy/invoices/{invoice_id}/settle")):
            assert route in ac._REVIEWER_REFUSED_AT, route
        from agentic_core import retention as rt
        assert "economy_invoices.json" in {e["store"] for e in rt.load_register()["stores"]}
        src = (ROOT / "agentic_core" / "economy" / "invoices.py").read_text(encoding="utf-8").lower()
        assert "* 0.2" not in src and "vat_rate" not in src and "tax_rate" not in src
    finally:
        for v in (ea, eb):
            try:
                lv.deregister(v)
            except Exception:
                pass
