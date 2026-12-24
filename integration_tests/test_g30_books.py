"""G30 (merged round: M42 W1805 + W1806, P5.9 clauses 4 to 6 and the ACCEPT; BM-12 W3113, P16.15; BM-13 W3114, P16.16).
Books: what is owed and what was asked for, one read-only view of an entity's books, finance imported as records
(never money), and reconciliation to the penny with the bank statement reader.

One guard per absorbed brief and clause (test_w1805_, test_w1806_, test_w3113_, test_w3114_), each driving its ACCEPT
clauses, a guard for the round's new stores in the one erasure journal, and a static guard over every module the round
wrote. Every record is made up (the finance fixtures under integration_tests/fixtures/migration/finance/ are synthetic,
shaped after each product's export as recalled, never a real business's); sign-in is turned on by monkeypatch in a
test's own process only; REAL_MONEY_ENABLED is turned on by monkeypatch only to show it is never read as permission;
nothing leaves the machine."""
from __future__ import annotations

import ast
import asyncio
import datetime
import json
import pathlib
import re
import sys
import uuid

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
FIX = ROOT / "integration_tests" / "fixtures" / "migration" / "finance"
G30_MODULES = ("agentic_core/economy/obligations.py", "agentic_core/economy/funding.py", "agentic_core/economy/books.py",
               "agentic_core/migration/finance.py", "agentic_core/migration/bank.py",
               "agentic_core/migration/reconcile.py", "agentic_core/statement_text.py")
TODAY = datetime.datetime.now(datetime.timezone.utc).date()


def _day(n: int) -> str:
    return (TODAY + datetime.timedelta(days=n)).isoformat()


def _code(src: str) -> str:
    """A module's code without its docstrings or comments (what it does, not what it says)."""
    tree = ast.parse(src)
    for n in ast.walk(tree):
        if isinstance(n, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and n.body and \
                isinstance(n.body[0], ast.Expr) and isinstance(getattr(n.body[0], "value", None), ast.Constant) and \
                isinstance(n.body[0].value.value, str):
            n.body = n.body[1:] or [ast.Pass()]
    return ast.unparse(tree)


@pytest.fixture(autouse=True)
def _own_customer_list(monkeypatch, tmp_path):
    from agentic_core.migration import mandate as _m
    monkeypatch.setattr(_m, "customer_entities_path", lambda: tmp_path / "g30_customer_entities.json")


@pytest.fixture(autouse=True)
def _leave_no_migration_records():
    """What a test here made under data/migrations/ is taken out when it ends (as G24's tests do)."""
    import shutil
    from agentic_core.migration import mandate as _m
    root = pathlib.Path(_m.root())
    before = {p for p in root.rglob("*")} if root.exists() else set()
    existed = root.exists()
    yield
    if not root.exists():
        return
    if not existed:
        shutil.rmtree(root, ignore_errors=True)
        return
    for p in sorted((p for p in root.rglob("*") if p not in before), key=lambda p: len(p.parts), reverse=True):
        if p.is_dir() and not p.is_symlink():
            shutil.rmtree(p, ignore_errors=True)
        elif p.exists() or p.is_symlink():
            p.unlink(missing_ok=True)


@pytest.fixture(scope="module")
def g30_client():
    from fastapi.testclient import TestClient as _TC
    from agentic_core.app_mvp import app
    from agentic_core.organism import heartbeat as _hb
    with _TC(app, raise_server_exceptions=True) as c:
        async def _stop():
            _hb.heartbeat.stop()
            t = _hb.heartbeat._task
            if t is not None and not t.done():
                t.cancel()
                await asyncio.wait({t})
            w = [x for x in list(getattr(_hb.heartbeat, "_job_workers", {}).values()) if not x.done()]
            if w:
                await asyncio.wait(w, timeout=120)
        c.portal.call(_stop)
        yield c


def _people(client, monkeypatch, tmp_path, tag, users=("own", "two", "agent"), admins=("adm",)):
    from agentic_core.auth import core
    if not core._AUTH_DEPS_OK:
        pytest.skip("auth crypto deps not installed")
    store = tmp_path / f"{tag}_users.json"
    monkeypatch.setattr(core, "_USER_STORE", store)
    monkeypatch.setattr(core, "_ATTEMPTS", {})
    run = uuid.uuid4().hex[:6]
    pw = f"{tag} a made-up password {run}"
    full = {k: f"{tag}-{k}-{run}" for k in tuple(users) + tuple(admins)}
    rows = {"admin": {"user_id": f"{tag}-admin-{run}", "username": "admin", "role": "admin",
                      "password_source": "owner-set", "created_at": "2026-11-29T00:00:00Z", "api_keys": [],
                      "hashed_password": core._pwd_ctx.hash(f"{tag} the admin's made-up password {run}")}}
    for k, n in full.items():
        rows[n] = {"user_id": f"{n}-id", "username": n, "role": "admin" if k in admins else "user",
                   "hashed_password": core._pwd_ctx.hash(pw), "created_at": "2026-11-29T00:00:00Z", "api_keys": [],
                   **({"account_kind": "agent"} if k == "agent" else {})}
    store.write_text(json.dumps(rows), encoding="utf-8")
    monkeypatch.setenv("AUTH_ENABLED", "true")

    def sign_in(k):
        t = client.post("/api/v1/auth/token", data={"username": full[k], "password": pw})
        assert t.status_code == 200, (k, t.status_code, t.text[:200])
        return {"Authorization": f"Bearer {t.json()['access_token']}"}
    return full, sign_in


def _entity(owner_name, owner_id=None, **more):
    from agentic_core.api import vsb as V
    vid = f"vsb-{uuid.uuid4().hex[:10]}"
    V._save_vsb({"vsb_id": vid, "name": f"G30 made-up business {vid[-4:]}", "owner_id": owner_name,
                 **({"owner_account_id": owner_id} if owner_id else {}), "stage": "launch", "status": "operating",
                 "created_at": "2026-12-01T00:00:00Z", **more})
    return vid


def _w464(monkeypatch, CC):
    async def _q(prompt, agent=None, **kw):
        return "[TWIN: PASS]" if agent == "cca_twin_prevalidation" else "[DECISION: APPROVED]"

    async def _qm(*a, **k):
        return {"output": await _q(*a, **k), "served_by": "test-stub", "is_external": False}
    monkeypatch.setattr(CC.gateway, "query", _q)
    monkeypatch.setattr(CC.gateway, "query_meta", _qm)
    real_ctx = CC.biobus.organism_context

    def _ctx():
        c = dict(real_ctx())
        c["composite_health"] = 0.87
        c["immune"] = {**(c.get("immune") or {}), "threat_level": "NOMINAL"}
        c["composite_health_measured_only"] = 0.87
        c["composite_health_measured_weight"] = c.get("composite_health_measured_weight") or 0.4
        c["mode_decidable"] = True
        return c
    monkeypatch.setattr(CC.biobus, "organism_context", _ctx)
    monkeypatch.setattr(CC, "_immune_threat", lambda: "NOMINAL")


def _entry(**over):
    e = {"what": "g30 made-up annual fee", "to_whom": "a made-up registrar", "due_on": _day(-5),
         "source": "the made-up registrar's page", "source_read_on": _day(-10)}
    e.update(over)
    return e


def _src():
    return {"name": "a made-up grant scheme", "address": "the scheme's made-up page", "read_on": _day(-3)}


# ══ M42 (W1805): what is owed and when; what has been asked for ════════════════════════════════════════════════════

def test_w1805_the_calendar_holds_only_what_the_owner_entered_with_its_source_the_approved_bills_and_computes_nothing(
        g30_client, monkeypatch):
    """W1805 (P5.9 clause 4). L1 an entry holds what, to whom, the date, the source and the date that source was read,
    each needed; an amount is integer minor units with its currency, a float or a fraction refused; a field the
    calendar does not hold (a computed or tax figure) is refused naming it, and nothing is written on a refusal;
    L2 each declared figure is labelled declared (its date has come) or forecast (about the future), and nothing is
    summed; L3 an approved bill not yet settled is on the payer's calendar, read from the invoices store, a draft is
    not; L4 a wrong entry is withdrawn by a second record and the first stays byte for byte; L5 the fixed sentence;
    the calendar is bounded."""
    from agentic_core.economy import invoices as I
    from agentic_core.economy import living_vsbs as LV
    from agentic_core.economy import obligations as OB
    monkeypatch.delenv("AUTH_ENABLED", raising=False)
    c = g30_client
    payer, issuer = _entity("the Owner"), _entity("the Owner")
    url = f"/api/v1/economy/{payer}/obligations"
    #  L1
    r = c.post(url, json=_entry(amount={"minor": 4000, "currency": "GBP"}))
    assert r.status_code == 200, r.text[:300]
    first = r.json()["entry"]
    assert (first["amount"], first["computed"]) == ({"minor": 4000, "currency": "GBP"}, False), first
    store = OB._path(payer)
    before = store.read_bytes()
    for bad, field in ((_entry(tax_due="12"), "tax_due"), (_entry(computed_amount=5), "computed_amount"),
                       (_entry(amount={"minor": 40.5, "currency": "GBP"}), "amount"),
                       (_entry(amount={"minor": "40.50", "currency": "GBP"}), "amount"),
                       (_entry(amount={"minor": True, "currency": "GBP"}), "amount"),
                       (_entry(amount={"minor": 1, "currency": "pounds"}), "amount"),
                       (_entry(source=""), "source"), (_entry(source_read_on="31/12/2026"), "source_read_on"),
                       (_entry(source_read_on=_day(3)), "source_read_on"), (_entry(due_on="tomorrow"), "due_on")):
        rr = c.post(url, json=bad)
        assert rr.status_code == 422 and rr.json()["detail"]["field"] == field, (field, rr.text[:300])
    for missing in ("what", "to_whom", "due_on", "source", "source_read_on"):
        e = _entry()
        e.pop(missing)
        assert c.post(url, json=e).status_code == 422, missing
    assert store.read_bytes() == before, "a refused entry wrote"
    #  L2
    c.post(url, json=_entry(what="g30 made-up rent", due_on=_day(40), amount={"minor": 125050, "currency": "GBP"}))
    cal = c.get(url).json()
    labels = [(e["what"], e["label"], e["amount_shown"]) for e in cal["entries"]]
    assert labels == [("g30 made-up annual fee", "declared", "GBP 40.00"),
                      ("g30 made-up rent", "forecast", "GBP 1,250.50")], labels
    assert cal["summed"] is False and "total" not in json.dumps(cal).lower().replace("total_wst", ""), cal
    #  L3 - the approved, unsettled bill; a draft is no bill
    LV.register(payer, name="g30 made-up payer")
    LV.register(issuer, name="g30 made-up issuer")
    try:
        d1 = I.raise_invoice(issuer, payer, "G30-D", [{"description": "g30 made-up draft", "amount_wst": 5}], 5, None, "x")
        d2 = I.raise_invoice(issuer, payer, "G30-A", [{"description": "g30 made-up work", "amount_wst": 70}], 70, None, "x")
        I.approve(d2["invoice_id"], "x", "a person's decision")
        bills = c.get(url).json()["bills"]
        assert [b["invoice_id"] for b in bills] == [d2["invoice_id"]] and bills[0]["label"] == "virtual", bills
        assert d1["invoice_id"] not in json.dumps(bills)
        assert c.get(f"/api/v1/economy/{issuer}/obligations").json()["bills"] == [], "an issuer's invoice read as its bill"
    finally:
        for v in (payer, issuer):
            LV.deregister(v)
    #  L4 - withdrawn by a second record; the first stays
    raw_first = json.dumps(first, sort_keys=True)
    w = c.post(f"{url}/{first['entry_id']}/withdraw", json={"reason": "g30 entered twice"})
    assert w.status_code == 200 and w.json()["withdrawal"]["entry_id"] == first["entry_id"], w.text[:300]
    held = json.loads(store.read_text(encoding="utf-8"))
    assert json.dumps(next(e for e in held["entries"] if e["entry_id"] == first["entry_id"]), sort_keys=True) == raw_first
    assert c.post(f"{url}/{first['entry_id']}/withdraw", json={"reason": "again"}).status_code == 409
    assert c.post(f"{url}/obl-000000000000/withdraw", json={"reason": "x"}).status_code == 404
    again = c.get(url).json()
    assert [e.get("withdrawn", {}).get("reason") for e in again["entries"]] == ["g30 entered twice", None], again
    #  L5
    assert again["said"] == OB.SAID and "computes no tax and files nothing" in OB.SAID
    monkeypatch.setattr(OB, "ENTRIES_MOST", 2)
    assert c.post(url, json=_entry()).status_code == 409


def test_w1805_a_funding_record_moves_one_step_at_a_time_received_is_refused_and_permissibility_is_not_assessed(
        g30_client, monkeypatch):
    """W1805 (P5.9 clause 5). L1 a record needs its source's address and the date it was read, and says whether it
    bears interest and that its permissibility is NOT ASSESSED; L2 it moves only to the next state; "submitted" and
    every later state is the Owner recording what they did, with a date not after today; L3 "received" is refused
    while money is virtual, with that reason, REAL_MONEY_ENABLED notwithstanding, and nothing after it is reachable;
    L4 a certificate recorded by the Owner (as stated) changes the permissibility, once."""
    from agentic_core.economy import funding as FD
    monkeypatch.delenv("AUTH_ENABLED", raising=False)
    c = g30_client
    v = _entity("the Owner")
    url = f"/api/v1/economy/{v}/funding"
    #  L1
    for bad in ({"need": "x", "source": {**_src(), "address": ""}}, {"need": "x", "source": {"name": "n"}},
                {"need": "x", "source": {**_src(), "read_on": _day(2)}}, {"need": "x", "source": _src(), "rate": "5%"},
                {"need": "x", "source": _src(), "bears_interest": "maybe"}):
        assert c.post(url, json=bad).status_code == 422, bad
    r = c.post(url, json={"need": "g30 made-up working capital", "source": _src(), "bears_interest": "no"})
    assert r.status_code == 200, r.text[:300]
    rec = r.json()["record"]
    fid = rec["funding_id"]
    assert (rec["state"], rec["permissibility"], rec["bears_interest"]) == ("need_identified", FD.NOT_ASSESSED, "no")
    assert "NOT ASSESSED" in FD.NOT_ASSESSED
    mv = lambda to, **k: c.post(f"{url}/{fid}/move", json={"to": to, **k})  # noqa: E731
    #  L2
    assert mv("submitted", done_on=_day(-1)).status_code == 409, "a step skipped"
    for s in FD.STATES[1:5]:
        assert mv(s).status_code == 200, s
    assert mv("submitted").status_code == 422, "an Owner's act without its date"
    assert mv("submitted", done_on=_day(1)).status_code == 422, "an act dated after today"
    s5 = mv("submitted", done_on=_day(-1)).json()["record"]
    assert s5["history"][-1]["done_on"] == _day(-1) and s5["history"][-1]["said"] == FD.OWNER_ACT_SAID, s5["history"][-1]
    for s in ("acknowledged", "due_diligence", "decision", "accepted"):
        assert mv(s, done_on=_day(-1)).status_code == 200, s
    #  L3 - received refused, whatever the switch says; nothing after it is reachable
    monkeypatch.setenv("REAL_MONEY_ENABLED", "true")
    rr = mv("received", done_on=_day(-1))
    assert rr.status_code == 409 and rr.json()["detail"]["message"] == FD.RECEIVED_REFUSED, rr.text[:300]
    assert "no ledger here holds real currency" in FD.RECEIVED_REFUSED
    assert mv("accounted_for", done_on=_day(-1)).status_code == 409
    assert c.get(url).json()["records"][0]["state"] == "accepted"
    monkeypatch.delenv("REAL_MONEY_ENABLED", raising=False)
    #  L4
    cert = c.post(f"{url}/{fid}/certificate", json={"issued_by": "a made-up board", "reference": "MU-1",
                                                     "dated": _day(-2)})
    assert cert.status_code == 200 and cert.json()["record"]["permissibility"] == FD.CERTIFIED, cert.text[:300]
    assert c.post(f"{url}/{fid}/certificate", json={"issued_by": "b", "reference": "c", "dated": _day(-2)}).status_code == 409
    #  the record's history keeps every step, none changed
    hist = c.get(url).json()["records"][0]["history"]
    assert [h["state"] for h in hist][:10] == list(FD.STATES[:10]), [h["state"] for h in hist]


def test_w1805_and_w1806_are_the_owners_and_a_persons_only(g30_client, monkeypatch, tmp_path):
    """Isolation (sign-in on in this process): another person meets the unknown entity's 404 on every new route; an
    administrator reaches a customer business's books only under a grant (404 without one); a write by an account
    that is not a person's (an agent) is refused 403 and writes nothing."""
    from agentic_core.economy import obligations as OB
    c = g30_client
    full, sign_in = _people(c, monkeypatch, tmp_path, "g30iso")
    own, two, agent, adm = (sign_in(k) for k in ("own", "two", "agent", "adm"))
    v = _entity(full["own"], f"{full['own']}-id")
    cust = _entity(full["own"], f"{full['own']}-id", customer_business=True)
    gets = [f"/api/v1/economy/{v}/obligations", f"/api/v1/economy/{v}/funding", f"/api/v1/economy/{v}/books"]
    for u in gets:
        assert c.get(u, headers=own).status_code == 200, u
        assert c.get(u, headers=two).status_code == 404, u
    assert c.post(gets[0], headers=two, json=_entry()).status_code == 404
    assert c.post(gets[1], headers=two, json={"need": "x", "source": _src()}).status_code == 404
    r = c.post(gets[0], headers=own, json=_entry())
    assert r.status_code == 200 and r.json()["recorded_by"] == f"{full['own']}-id", r.text[:300]
    va = _entity(full["agent"], f"{full['agent']}-id")
    before = OB._path(va).read_bytes() if OB._path(va).exists() else None
    ra = c.post(f"/api/v1/economy/{va}/obligations", headers=agent, json=_entry())
    assert ra.status_code == 403, ra.text[:300]
    assert (OB._path(va).read_bytes() if OB._path(va).exists() else None) == before
    for u in (f"/api/v1/economy/{cust}/books", f"/api/v1/economy/{cust}/obligations"):
        assert c.get(u, headers=own).status_code == 200
        assert c.get(u, headers=adm).status_code == 404, ("an administrator read a customer business without a grant", u)
    assert c.get(gets[2], headers=adm).status_code == 200, "an administrator's own platform reach of a non-customer entity"


# ══ M42 (W1806): one read-only view of the books ═══════════════════════════════════════════════════════════════════

def test_w1806_the_books_view_labels_every_figure_adds_none_across_labels_says_what_was_not_read_and_writes_nothing(
        g30_client, monkeypatch):
    """W1806 (P5.9 clause 6). L1 every figure carries one label (virtual, declared, forecast) and no total is made
    across labels (nor of declared figures); L2 a store that cannot be read is said as not read with its reason, never
    as none or nought, and the rest is still read; L3 reading the view writes nothing to any store."""
    from agentic_core.config import data_path
    from agentic_core.economy import books as BK
    from agentic_core.economy import invoices as I
    from agentic_core.economy.ledger import VirtualLedger
    monkeypatch.delenv("AUTH_ENABLED", raising=False)
    c = g30_client
    v = _entity("the Owner")
    VirtualLedger(v).record("revenue", 300.0, memo="g30 a made-up intake")
    c.post(f"/api/v1/economy/{v}/obligations", json=_entry(amount={"minor": 999, "currency": "GBP"}))
    c.post(f"/api/v1/economy/{v}/obligations", json=_entry(due_on=_day(9), amount={"minor": 1, "currency": "GBP"}))
    c.post(f"/api/v1/economy/{v}/funding", json={"need": "g30 made-up", "source": _src(),
                                                  "amount": {"minor": 50000, "currency": "GBP"}})
    root = pathlib.Path(data_path())
    snap = {p: p.read_bytes() for p in root.rglob("*.json") if p.is_file()}
    b = c.get(f"/api/v1/economy/{v}/books").json()
    assert {p: p.read_bytes() for p in root.rglob("*.json") if p.is_file()} == snap, "the books view wrote"
    #  L1
    assert {f["label"] for f in b["figures"]} == {"virtual", "declared", "forecast"}, b["figures"]
    assert all(f["label"] in BK.LABELS for f in b["figures"])
    assert sorted((f["label"], f["shown"]) for f in b["figures"] if f["label"] != "virtual") == [
        ("declared", "GBP 9.99"), ("forecast", "GBP 0.01"), ("forecast", "GBP 500.00")], b["figures"]
    assert b["totals_across_labels"] is None and "no total is made across labels" in b["totals_said"]
    assert not any(f["shown"] in ("GBP 10.00", "GBP 500.01", "GBP 510.00") for f in b["figures"])
    assert b["by_label"]["declared"] == [f for f in b["figures"] if f["label"] == "declared"]
    assert b["ledger"]["trial_balance"]["balanced"] is True and b["not_read"] == [], b["not_read"]
    #  L2 - not read, said
    ledger_path, held_inv = VirtualLedger(v).path, (I._path().read_bytes() if I._path().exists() else None)
    ledger_path.write_bytes(b"\xff not a ledger")
    I._path().write_bytes(b"[1, 2")
    try:
        b2 = c.get(f"/api/v1/economy/{v}/books").json()
    finally:                                   # no later test (a snapshot's verify among them) meets the made-up wreck
        ledger_path.unlink()
        if held_inv is None:
            I._path().unlink()
        else:
            I._path().write_bytes(held_inv)
    sections = {n["section"] for n in b2["not_read"]}
    assert {"ledger", "invoices", "bills"} <= sections, b2["not_read"]
    assert "ledger" not in b2 and "invoices" not in b2, "an unread store was drawn"
    assert all("not read" in n["why"] or "not shown" in n["why"] or "none is shown" in n["why"] for n in b2["not_read"])
    assert [f["label"] for f in b2["figures"]] == ["declared", "forecast", "forecast"], "the rest was not read"


def test_w1806_accept_one_invoice_from_draft_to_settled_read_back_through_the_view_and_reconciled(
        g30_client, monkeypatch, tmp_path):
    """W1806 (P5.9's ACCEPT, sign-in on in this process): one invoice between two registered made-up entities, drafted,
    approved, held at Change Control, approved there and settled; the trial balance holds after every step; the same
    invoice sent twice is one invoice and the same settlement sent twice one transfer; the view reads back the profile,
    the invoice settled from its transfer's posting and the hold; a reversal leaves both postings, the first unchanged;
    the view's reconciliation names a settled invoice with no posting, a posting naming no invoice and an amount that
    differs, each made to happen here; "received" cannot be entered."""
    from agentic_core.api import change_control as CC
    from agentic_core.economy import invoices as I
    from agentic_core.economy import living_vsbs as LV
    from agentic_core.economy import transfers as TR
    from agentic_core.economy.ledger import VirtualLedger
    c = g30_client
    _w464(monkeypatch, CC)
    full, sign_in = _people(c, monkeypatch, tmp_path, "g30acc")
    own, adm = sign_in("own"), sign_in("adm")
    tag = uuid.uuid4().hex[:6]
    issuer, payer = _entity(full["own"], f"{full['own']}-id"), _entity(full["own"], f"{full['own']}-id")
    LV.register(issuer, name=f"g30 made-up issuer {tag}")
    LV.register(payer, name=f"g30 made-up payer {tag}")
    try:
        lp = VirtualLedger(payer)
        lp.record("revenue", 1000.0, memo="g30 a made-up intake")
        lp.record("reserves", 600.0, memo="g30 a made-up reserve")

        def tb():
            for x in (issuer, payer):
                if VirtualLedger(x).path.exists():
                    assert VirtualLedger(x).trial_balance()["balanced"], x
        c.put(f"/api/v1/economy/{payer}/profile", headers=own, json={"legal_form": "g30 made-up partnership"})
        body = {"issuer_vsb": issuer, "payer_vsb": payer, "number": f"G30-{tag}",
                "lines": [{"description": "g30 made-up bookkeeping", "amount_wst": 300}], "total_wst": 300}
        inv = c.post("/api/v1/economy/invoices", headers=own, json=body).json()
        iid = inv["invoice_id"]
        assert c.post("/api/v1/economy/invoices", headers=own, json=body).json()["invoice_id"] == iid
        tb()
        assert c.post(f"/api/v1/economy/invoices/{iid}/approve", headers=own).json()["state"] == "approved"
        tb()
        held = c.post(f"/api/v1/economy/invoices/{iid}/settle", headers=own).json()
        assert held["state"] == "settlement_held", held
        tb()
        cca = held["governance"]["cca_id"]
        d = c.post(f"/api/v1/cca/{cca}/review", headers=adm, json={
            "override_decision": "approved", "admin_decision_for_critical": True, "reviewer_notes": "g30"})
        assert d.status_code == 200, d.text[:300]
        s2 = c.post(f"/api/v1/economy/invoices/{iid}/settle", headers=own).json()
        assert (s2["state"], s2["reads"]) == ("settled", "settled"), s2
        #  review 2 of G30 - a bill whose transfer's debit is in the payer's ledger is settled: off the payer's calendar
        assert iid not in json.dumps(c.get(f"/api/v1/economy/{payer}/obligations", headers=own).json()["bills"])
        tb()
        s3 = c.post(f"/api/v1/economy/invoices/{iid}/settle", headers=own).json()
        xid = s2["settlement"]["transfer_id"]
        path = TR._ledger_path(payer)
        debits = [p for p in json.loads(path.read_text(encoding="utf-8"))["postings"] if TR._posting_names(p, xid)]
        assert len(debits) == 1 and s3["reads"] == "settled", ("the same settlement made two transfers", debits)
        tb()
        #  the view reads it all back from the stores
        b = c.get(f"/api/v1/economy/{payer}/books", headers=own).json()
        assert b["profile"]["fields"]["legal_form"]["value"] == "g30 made-up partnership"
        mine = next(x for x in b["invoices"] if x["invoice_id"] == iid)
        assert mine["reads"] == "settled" and mine["settled_by_posting"] == debits[0]["posting_id"], mine
        assert mine["settlement"]["transfer_id"] == xid and held["governance"]["cca_id"] == cca
        assert b["ledger"]["trial_balance"]["balanced"] is True
        #  a reversal leaves both postings, the first unchanged
        intake = next(p for p in json.loads(path.read_text(encoding="utf-8"))["postings"]
                      if p["debit"] == "cash" and p["credit"] == "revenue")
        first = json.dumps(intake, sort_keys=True)
        rurl = f"/api/v1/economy/{payer}/postings/{intake['posting_id']}/reverse"
        h = c.post(rurl, headers=own, json={"reason": "g30 entered wrongly"}).json()
        assert h["state"] == "held" and h["posted"] is False, h
        c.post(f"/api/v1/cca/{h['cca_id']}/review", headers=adm, json={
            "override_decision": "approved", "admin_decision_for_critical": True, "reviewer_notes": "g30"})
        done = c.post(rurl, headers=own, json={"reason": "g30 entered wrongly"})
        assert done.status_code == 200, done.text[:300]
        ps = json.loads(path.read_text(encoding="utf-8"))["postings"]
        assert json.dumps(next(p for p in ps if p["posting_id"] == intake["posting_id"]), sort_keys=True) == first
        assert any(intake["posting_id"] in str(p.get("memo")) for p in ps if p["posting_id"] != intake["posting_id"])
        tb()
        #  reconciliation names (a), (b) and (c), each made to happen
        other = c.post("/api/v1/economy/invoices", headers=own, json={**body, "number": f"G30-{tag}-b"}).json()["invoice_id"]
        doc = json.loads(I._path().read_text(encoding="utf-8"))
        doc["invoices"][other]["state"] = "settled"
        doc["invoices"][iid]["total_wst"] = 299.0
        I._path().write_text(json.dumps(doc), encoding="utf-8")
        lp.post("transfer_out", "reserve_fund", 5.0, memo=(f"inter-VSB transfer → {issuer} (xfer-g30{tag}) — invoice "
                                                           f"G30-{tag}-9 (inv-00000{tag[:5]}) settlement"))
        rec = c.get(f"/api/v1/economy/{payer}/books", headers=own).json()["reconciliation"]
        assert [x["invoice_id"] for x in rec["marked_settled_with_no_posting"]] == [other], rec
        #  review 2 of G30 - and one marked settled with no posting reads not settled, so it stays the payer's bill on
        #  the calendar (settled only from the ledger, never because a request said so); the settled one stays off it
        cal_bills = c.get(f"/api/v1/economy/{payer}/obligations", headers=own).json()["bills"]
        assert [(x["invoice_id"], x["reads"]) for x in cal_bills] == [(other, "not settled")], cal_bills
        assert [x["names_invoice"] for x in rec["posting_names_no_invoice"]] == [f"inv-00000{tag[:5]}"], rec
        assert [x["invoice_id"] for x in rec["amount_differs"]] == [iid], rec
        #  "received" cannot be entered
        f = c.post(f"/api/v1/economy/{payer}/funding", headers=own, json={"need": "g30", "source": _src()}).json()
        assert c.post(f"/api/v1/economy/{payer}/funding/{f['record']['funding_id']}/move", headers=own,
                      json={"to": "received", "done_on": _day(-1)}).status_code == 409
    finally:
        for x in (issuer, payer):
            LV.deregister(x)


# ══ BM-12 (W3113): finance import as records, never money ══════════════════════════════════════════════════════════

def _mandate(ops=("read", "stage", "import", "verify")):
    from agentic_core.config import single_user_owner
    from agentic_core.migration import mandate as M
    from agentic_core.migration import synthetic
    by = single_user_owner()
    exp = (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(days=30)).strftime("%Y-%m-%dT%H:%M:%SZ")
    doc = {"entity_target": {"kind": "new", "name": "G30 made-up bakery"},
           "sources": [{"source_id": synthetic.make_source()["source_id"]}], "datasets": ["finance"],
           "operations": list(ops), "purposes": ["move the business's own books onto the platform"],
           "expires_at": exp, "basis_of_authority": "the business's sole director (as stated)"}
    return M.make(doc, by=by)["mandate_id"], by


def _land(mid, by, name, data=None):
    from agentic_core.migration import staging as ST
    item, p = ST.new_upload(mid)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(data if data is not None else (FIX / name).read_bytes())
    return ST.land(mid, item, name, by=by)


CHART = {"090": "asset", "970": "equity", "610": "asset", "200": "income", "400": "expense"}


def _j(ref, date, *lines):
    return {"source_ref": ref, "date": date, "lines": [
        {"account": a, "debit_minor": d, "credit_minor": cr, "currency": cur} for a, d, cr, cur in lines]}


def test_w3113_an_unbalanced_trial_balance_is_refused_listing_its_accounts_and_nothing_is_kept(monkeypatch):
    """W3113 (P16.15). An unbalanced journal, and a trial balance at the cut-off that is not zero per currency, each stop
    the import with an exception naming the accounts and the difference; nothing is kept; a balanced import is."""
    from agentic_core.migration import finance as F
    monkeypatch.delenv("AUTH_ENABLED", raising=False)
    mid, by = _mandate()
    with pytest.raises(F.Unbalanced) as e:
        F.check_journal(_j("j1", "2026-04-01", ("090", 1000, 0, "GBP"), ("970", 0, 999, "GBP")), CHART)
    assert e.value.differences == {"GBP": 1} and e.value.accounts == {"GBP": ["090", "970"]}, e.value
    opening = {"source_ref": "ob", "rows": [{"account": "090", "debit_minor": 120450, "credit_minor": 0, "currency": "GBP"},
                                            {"account": "970", "debit_minor": 0, "credit_minor": 120449, "currency": "GBP"}]}
    with pytest.raises(F.Unbalanced) as e2:
        F.import_records(mid, chart=CHART, by=by, cut_off="2026-04-30", opening=opening, from_staging=False)
    assert e2.value.differences == {"GBP": 1} and e2.value.accounts == {"GBP": ["090", "970"]}
    assert "no plug, suspense or rounding line is made" in str(e2.value)
    assert not F._path(mid).exists(), "an unbalanced import kept something"
    #  the trial balance's own check, reached alone (each journal balancing, a trial balance always does: a source's
    #  trial balance report read as rows is where a penny can be out)
    with pytest.raises(F.Unbalanced) as e3:
        F.check_trial_balance({"GBP": {"090": 120450, "970": -120449}})
    assert e3.value.differences == {"GBP": 1}
    opening["rows"][1]["credit_minor"] = 120450
    rec = F.import_records(mid, chart=CHART, by=by, cut_off="2026-04-30", opening=opening, from_staging=False)
    assert rec["trial_balance"] == {"GBP": {"090": 120450, "970": -120450}} and rec["review"] == F.NOT_REVIEWED


def test_w3113_a_float_anywhere_is_refused_and_an_amount_is_never_rounded(monkeypatch):
    """W3113. A binary float, a boolean, a fraction of a minor unit or a text that does not read exactly is refused in a
    line, an opening row, an FX rate and a money cell; more decimal places than the currency has is refused, not
    rounded (GBP 12.345, JPY 12.5); an exact text reads exactly (1,234.56 is 123456 pence; JPY 1,200 is 1200 yen)."""
    from decimal import Decimal
    from agentic_core.migration import finance as F
    for bad in (10.0, 0.1, True, "12.50", "1e3", Decimal("1.5"), None, "", " "):
        with pytest.raises(F.Refused):
            F.minor(bad)
    assert F.minor(12) == 12 and F.minor("-12") == -12 and F.minor(Decimal("40")) == 40
    for cell, cur in (("12.345", "GBP"), ("12.5", "JPY"), ("1.2.3", "GBP"), ("(-1.00)", "GBP"), ("=1+1", "GBP")):
        with pytest.raises(F.Refused):
            F.minor_of_text(cell, cur)
    with pytest.raises(F.Refused):
        F.minor_of_text(12.5, "GBP")
    assert [F.minor_of_text(x, c) for x, c in (("1,234.56", "GBP"), ("(12.30)", "GBP"), ("$1,000.00", "USD"),
                                               ("1,200", "JPY"), ("0.001", "KWD"), ("", "GBP"), ("-£0.29", "GBP"))] == [
        123456, -1230, 100000, 1200, 1, 0, -29]
    with pytest.raises(F.Refused):
        F.check_journal(_j("j", "2026-04-01", ("090", 10.0, 0, "GBP"), ("970", 0, 10, "GBP")), CHART)
    with pytest.raises(F.Refused):
        F.check_fx([{"from": "USD", "to": "GBP", "rate": 0.79, "on": "2026-04-01", "source_ref": "fx1"}])
    src = (ROOT / "agentic_core/migration/finance.py").read_text(encoding="utf-8")
    assert "float(" not in src and "round(" not in src, "the finance import reads or rounds money through a float"


def test_w3113_a_plug_suspense_or_rounding_line_and_an_untraceable_line_are_refused(monkeypatch):
    """W3113. A line whose kind is a plug, a suspense or a rounding line (or one marked generated) is refused; so is a
    line with no source_ref, a line naming another journal's source, and, with records from an upload, a line whose
    source is not a record the mandate's staging holds past quarantine; an unmapped account code is an exception
    naming every such code."""
    from agentic_core.migration import finance as F
    monkeypatch.delenv("AUTH_ENABLED", raising=False)
    for kind in ("plug", "suspense", "rounding", "Rounding", "balancing figure"):
        j = _j("j", "2026-04-01", ("090", 100, 0, "GBP"), ("970", 0, 100, "GBP"))
        j["lines"][1]["kind"] = kind
        with pytest.raises(F.Refused):
            F.check_journal(j, CHART)
    j = _j("j", "2026-04-01", ("090", 100, 0, "GBP"), ("970", 0, 100, "GBP"))
    j["lines"][1]["generated"] = True
    with pytest.raises(F.Refused):
        F.check_journal(j, CHART)
    j = _j("j", "2026-04-01", ("090", 100, 0, "GBP"), ("970", 0, 100, "GBP"))
    j["lines"][1]["source_ref"] = "another-journal"
    with pytest.raises(F.Refused):
        F.check_journal(j, CHART)
    j = _j("", "2026-04-01", ("090", 100, 0, "GBP"), ("970", 0, 100, "GBP"))
    with pytest.raises(F.Refused):
        F.check_journal(j, CHART)
    with pytest.raises(F.Unmapped) as e:
        F.check_journal(_j("j", "2026-04-01", ("091", 100, 0, "GBP"), ("971", 0, 100, "GBP")), CHART)
    assert e.value.codes == ["091", "971"]
    mid, by = _mandate()
    with pytest.raises(F.Refused) as e2:
        F.import_records(mid, chart=CHART, by=by, mode="full_history",
                         journals=[_j("up-0123456789abcdef:0:1", "2026-04-01", ("090", 1, 0, "GBP"), ("970", 0, 1, "GBP"))])
    assert "not traceable" in str(e2.value)


def test_w3113_a_wst_posting_is_impossible_and_real_money_enabled_is_never_read_as_permission(monkeypatch):
    """W3113. Static: no module under migration/ imports agentic_core.economy, the people module or its pay run, or reads
    REAL_MONEY_ENABLED. Runtime: the ledger's one posting function refuses a posting whose source is a migration's (or a
    real money's: a bank, a card, a payment rail, open banking, a currency other than WST), with REAL_MONEY_ENABLED
    turned on, and nothing is posted; WST is refused as an imported currency."""
    from agentic_core.economy import ledger as L
    from agentic_core.migration import finance as F
    mig = ROOT / "agentic_core" / "migration"
    for p in sorted(mig.rglob("*.py")):
        tree = ast.parse(p.read_text(encoding="utf-8"))
        for n in ast.walk(tree):
            names = ([a.name for a in n.names] if isinstance(n, ast.Import) else
                     [n.module or ""] + [f"{n.module}.{a.name}" for a in n.names] if isinstance(n, ast.ImportFrom) else [])
            for nm in names:
                assert not nm.startswith(("agentic_core.economy", "agentic_core.api.people")), (p.name, nm)
                assert not re.search(r"pay_?run", nm), (p.name, nm)
        src = _code(p.read_text(encoding="utf-8"))
        assert "REAL_MONEY" not in src, ("a migration module reads the real-money switch", p.name)
        assert not re.search(r"\bpay_?runs?\s*\(", src), p.name
    monkeypatch.setenv("REAL_MONEY_ENABLED", "true")
    v = f"vsb-g30-{uuid.uuid4().hex[:8]}"
    led = L.VirtualLedger(v)
    led.record("revenue", 50.0, memo="g30 a made-up intake")
    before = led.path.read_bytes()
    for source in ("migration", "migration:finance", "Migrations/finance", "real_money", "bank:transfer", "open_banking",
                   "card", "payment_rail:x"):
        with pytest.raises(L.PostingRefused):
            led.post("cash", "revenue", 10.0, memo="g30", source=source)
        with pytest.raises(L.PostingRefused):
            led.record("revenue", 10.0, memo="g30", source=source)
    with pytest.raises(L.PostingRefused):
        led.post("cash", "revenue", 10.0, memo="g30", source="cycle", terms={"currency": "GBP"})
    assert led.path.read_bytes() == before, "a refused posting changed the ledger"
    assert led.post("cash", "revenue", 1.0, memo="g30", source="cycle")["source"] == "cycle"
    assert L.posting_refusal("finance_import/x") and L.posting_refusal(None) is None
    with pytest.raises(F.Refused) as e:
        F.currency_of("WST")
    assert "virtual unit" in str(e.value), e.value


def test_w3113_currencies_are_never_converted_and_each_balances_on_its_own(monkeypatch):
    """W3113. Journals in GBP and USD keep their currencies; the trial balance is per currency; a USD difference names
    USD's accounts alone; FX rates are kept as records, never applied; nothing multiplies an amount by a rate."""
    from agentic_core.migration import finance as F
    monkeypatch.delenv("AUTH_ENABLED", raising=False)
    mid, by = _mandate()
    js = [_j("g1", "2026-04-01", ("090", 1000, 0, "GBP"), ("970", 0, 1000, "GBP")),
          _j("u1", "2026-04-02", ("090", 777, 0, "USD"), ("970", 0, 777, "USD"))]
    fx = [{"from": "USD", "to": "GBP", "rate": "0.7912", "on": "2026-04-02", "source_ref": "fx-1"}]
    rec = F.import_records(mid, chart=CHART, by=by, mode="full_history", journals=js, fx_rates=fx, from_staging=False)
    assert rec["trial_balance"] == {"GBP": {"090": 1000, "970": -1000}, "USD": {"090": 777, "970": -777}}
    assert rec["converted"] is False and rec["fx_rates"][0]["applied"] is False and rec["fx_rates"][0]["rate"] == "0.7912"
    with pytest.raises(F.Unbalanced) as e:
        F.check_trial_balance({"GBP": {"090": 5, "970": -5}, "USD": {"090": 5, "970": -4}})
    assert e.value.differences == {"USD": 1} and e.value.accounts == {"USD": ["090", "970"]}
    for p in ("agentic_core/migration/finance.py", "agentic_core/migration/reconcile.py", "agentic_core/migration/bank.py"):
        src = (ROOT / p).read_text(encoding="utf-8")
        assert not re.search(r"\[[\"']rate[\"']\]\s*\*|\*\s*\w*rate\b", src), (p, "an amount multiplied by a rate")


def test_w3113_modes_read_untrusted_uploads_after_the_screens_and_a_held_upload_is_not_read(monkeypatch):
    """W3113. Every finance export is an upload screened by G16's screens: one in quarantine is not read; one that
    passed is read from the raw zone. Opening balances at a cut-off with the archive as historical records (the
    default), full history, federated (nothing copied) and progressive (each batch checked, the whole trial balance
    again). A memo a spreadsheet could read as a formula is flagged and neutralised on export. Only the mandate's
    representative, a person, imports."""
    from agentic_core.migration import finance as F
    monkeypatch.delenv("AUTH_ENABLED", raising=False)
    mid, by = _mandate()
    held = _land(mid, by, "held.csv", b"Date,Journal Number\x00,Debit\n")
    assert held["zone"] == "quarantine", held
    with pytest.raises(F.Refused) as e:
        F.journals_from_upload(mid, held["item_id"], "xero", "GBP")
    assert e.value.status == 409 and "quarantine" in str(e.value)
    jit = _land(mid, by, "xero_journals.csv")
    tit = _land(mid, by, "xero_trial_balance.csv")
    js = F.journals_from_upload(mid, jit["item_id"], "xero", "GBP")
    tb = F.trial_balance_from_upload(mid, tit["item_id"], "xero", "GBP")
    rec = F.import_records(mid, chart=CHART, by=by, cut_off="2026-04-30", opening=tb, journals=js)
    assert rec["mode"] == "opening_balances" == F.DEFAULT_MODE and len(rec["historical"]) == 4, rec["mode"]
    assert rec["trial_balance"]["GBP"] == {"090": 120450, "400": 4550, "200": -25000, "970": -100000}
    assert tb["report_total"]["debit_minor"] == tb["report_total"]["credit_minor"] == 125000
    full = F.import_records(mid, chart=CHART, by=by, mode="full_history", journals=js, cut_off="2026-04-30")
    assert full["trial_balance"]["GBP"] == {"090": 120450, "970": -100000, "610": 0, "200": -25000, "400": 4550}
    fed = F.import_records(mid, chart=CHART, by=by, mode="federated",
                           federated={"source": "made-up ledger", "report": "TB April", "read_on": "2026-05-01"})
    assert fed["copied"] is False and fed["journals"] == []
    with pytest.raises(F.Refused):
        F.import_records(mid, chart=CHART, by=by, mode="federated", journals=js,
                         federated={"source": "s", "report": "r", "read_on": "2026-05-01"})
    p1 = F.import_records(mid, chart=CHART, by=by, mode="progressive", journals=js[:2])
    p2 = F.import_records(mid, chart=CHART, by=by, mode="progressive", journals=js[2:], continues=p1["import_id"])
    assert p2["import_id"] == p1["import_id"] and p2["batches"] == 2 and len(p2["journals"]) == 4
    with pytest.raises(F.Refused):
        F.import_records(mid, chart=CHART, by=by, mode="progressive", journals=js[2:], continues=p1["import_id"])
    out = F.export_csv(mid, full["import_id"], by)
    assert "'=HYPERLINK(" in out and "\n2026-04-12,J4,400,4550,0,GBP,\"=HYPERLINK" not in out, out
    assert any(ln.get("formula_like") for j in full["journals"] for ln in j["lines"])
    for machine in ({"username": "biobus"}, {"username": "x", "account_kind": "agent"}):
        with pytest.raises(F.Refused) as e3:
            F.import_records(mid, chart=CHART, by=machine, mode="full_history", journals=js)
        assert e3.value.status == 403, machine


# ══ BM-13 (W3114): reconciliation to the penny; the bank statement reader ═══════════════════════════════════════════

def test_w3114_a_one_penny_difference_raises_one_exception_never_absorbed():
    """W3114 (P16.16). In each kind - bank, AR ageing, VAT return, inventory, fixed assets, statements - the same figures
    reconcile with no exception, and a difference of one minor unit is exactly one exception, never absorbed."""
    from agentic_core.migration import bank as B
    from agentic_core.migration import finance as F
    from agentic_core.migration import reconcile as R
    st = B.read_statement((FIX / "bank_statement_gbp.csv").read_text(encoding="utf-8"), currency="GBP")
    js = [F.check_journal(_j("a", "2026-04-01", ("090", 100000, 0, "GBP"), ("970", 0, 100000, "GBP")), CHART),
          F.check_journal(_j("b", "2026-04-10", ("090", 25000, 0, "GBP"), ("610", 0, 25000, "GBP")), CHART),
          F.check_journal(_j("c", "2026-04-12", ("400", 4550, 0, "GBP"), ("090", 0, 4550, "GBP")), CHART)]
    assert R.bank(st, js, "090")["reconciled"] is True
    js[2] = F.check_journal(_j("c", "2026-04-12", ("400", 4551, 0, "GBP"), ("090", 0, 4551, "GBP")), CHART)
    r = R.bank(st, js, "090")
    assert (r["reconciled"], len(r["exceptions"]), r["exceptions"][0]["difference_minor"]) == (False, 1, 1), r
    assert r["exceptions"][0]["absorbed"] is False and R.TOLERANCE_MINOR == 0
    items = [{"party": "P", "due_on": "2026-04-30", "outstanding_minor": 10000, "currency": "GBP"},
             {"party": "P", "due_on": "2026-03-20", "outstanding_minor": 5000, "currency": "GBP"}]
    rep = {"currency": "GBP", "totals": {"current": 10000, "1_30": 0, "31_60": 5000, "61_90": 0, "over_90": 0,
                                         "total": 15000}}
    assert R.ageing(items, "2026-04-30", rep)["reconciled"] is True
    one = R.ageing(items, "2026-04-30", {**rep, "totals": {**rep["totals"], "current": 10001, "total": 15001}})
    assert [x["what"] for x in one["exceptions"]] == ["current", "total"], "the bucket and the total each differ by 1p"
    one_bucket = R.ageing(items, "2026-04-30", {**rep, "totals": {**rep["totals"], "31_60": 4999, "1_30": 1}})
    assert len(one_bucket["exceptions"]) == 2
    vat = {"period": "2026Q1", "currency": "GBP", "boxes": {"1": 2000, "4": 500, "5": 1500}}
    assert R.vat_return(vat, {"boxes": dict(vat["boxes"])})["reconciled"] is True
    v1 = R.vat_return(vat, {"boxes": {**vat["boxes"], "5": 1501}})
    assert len(v1["exceptions"]) == 1 and v1["filed"] is False and v1["computed"] is False
    inv = [{"item": "flour", "quantity": "2.5", "unit_cost_minor": 200, "currency": "GBP"}]
    assert R.inventory(inv, {"currency": "GBP", "items": {"flour": 500}, "total": 500})["reconciled"] is True
    assert len(R.inventory(inv, {"currency": "GBP", "items": {"flour": 500}, "total": 501})["exceptions"]) == 1
    odd = R.inventory([{"item": "x", "quantity": "0.3", "unit_cost_minor": 5, "currency": "GBP"}],
                      {"currency": "GBP", "items": {}, "total": 0})
    assert odd["reconciled"] is False and "never rounded" in odd["exceptions"][0]["what"]
    fa = [{"asset": "oven", "cost_minor": 100000, "accumulated_depreciation_minor": 25000, "nbv_minor": 75000,
           "currency": "GBP"}]
    assert R.fixed_assets(fa, {"currency": "GBP", "cost": 100000, "accumulated_depreciation": 25000, "nbv": 75000})["reconciled"]
    fa1 = R.fixed_assets([{**fa[0], "nbv_minor": 74999}],
                         {"currency": "GBP", "cost": 100000, "accumulated_depreciation": 25000, "nbv": 74999})
    assert len(fa1["exceptions"]) == 1, fa1
    s = [{"statement": "P&L", "currency": "GBP", "lines": [{"caption": "sales", "minor": 25000},
                                                           {"caption": "costs", "minor": -4550}], "stated_total": 20450}]
    assert R.statements(s)["reconciled"] is True
    assert len(R.statements([{**s[0], "stated_total": 20451}])["exceptions"]) == 1


def test_w3114_a_statement_whose_running_balance_disagrees_raises_and_pending_and_fee_lines_are_dispositions():
    """W3114. The bank statement reader reads the balance and currency columns: a line whose stated balance is not the
    running balance raises (a domain error, never an HTTP one), and so does a stated closing balance that disagrees; a
    pending line and a fee are kept as dispositions; a statement mixing currencies is refused; a sort code and account
    number pair in a description is masked."""
    from fastapi import HTTPException
    from agentic_core.migration import bank as B
    with pytest.raises(B.RunningBalanceDisagrees) as e:
        B.read_statement((FIX / "bank_statement_disagrees.csv").read_text(encoding="utf-8"), currency="GBP")
    assert (e.value.row, e.value.expected, e.value.found) == (2, 125000, 125001)
    assert isinstance(e.value, ValueError) and not isinstance(e.value, HTTPException)
    st = B.read_statement((FIX / "bank_statement_gbp.csv").read_text(encoding="utf-8"), currency="GBP")
    assert (st["opening_minor"], st["closing_minor"]) == (0, 120450)
    assert st["dispositions"]["pending"] == 1 and st["lines"][-1]["balance_minor"] is None
    usd = B.read_statement((FIX / "bank_statement_usd.csv").read_text(encoding="utf-8"))
    fee = [ln for ln in usd["lines"] if ln["disposition"] == "fee"]
    assert len(fee) == 1 and fee[0]["amount_minor"] == -150 and usd["closing_minor"] == 60000, usd["lines"]
    closing = "Date,Description,Amount,Balance\n01/04/2026,made-up,10.00,10.00\n,Closing balance,,10.01\n"
    with pytest.raises(B.RunningBalanceDisagrees):
        B.read_statement(closing, currency="GBP")
    mixed = "Date,Description,Amount,Currency,Balance\n01/04/2026,a,1.00,GBP,1.00\n02/04/2026,b,1.00,USD,2.00\n"
    with pytest.raises(B.StatementRefused):
        B.read_statement(mixed)
    with pytest.raises(B.StatementRefused):
        B.read_statement("Date,Description,Amount\n01/04/2026,a,1.00\n", currency="GBP")      # no balance column
    pair = "sort " + "12-34-" + "56 acct " + "1234" + "5678"
    masked = B.read_statement(f"Date,Description,Amount,Balance\n01/04/2026,{pair},1.00,1.00\n", currency="GBP")
    assert "****5678" in masked["lines"][0]["description"] and "12-34-56" not in masked["lines"][0]["description"]


def test_w3114_a_usd_statement_reconciles_in_usd_and_is_never_converted(monkeypatch):
    """W3114. A USD statement, uploaded and screened, reconciles to the USD lines of the bank account's journals; the
    account's GBP lines are not its; nothing is converted."""
    from agentic_core.migration import bank as B
    from agentic_core.migration import finance as F
    from agentic_core.migration import reconcile as R
    monkeypatch.delenv("AUTH_ENABLED", raising=False)
    mid, by = _mandate()
    up = _land(mid, by, "bank_statement_usd.csv")
    st = B.from_upload(mid, up["item_id"])
    assert st["currency"] == "USD" and st["item_id"] == up["item_id"] and st["lines"][0]["source_ref"].startswith(up["item_id"])
    js = [F.check_journal(_j("u1", "2026-05-01", ("090", 50000, 0, "USD"), ("970", 0, 50000, "USD")), CHART),
          F.check_journal(_j("u2", "2026-05-03", ("090", 11850, 0, "USD"), ("200", 0, 11850, "USD")), CHART),
          F.check_journal(_j("u3", "2026-05-04", ("400", 1850, 0, "USD"), ("090", 0, 1850, "USD")), CHART),
          F.check_journal(_j("g1", "2026-05-02", ("090", 99999, 0, "GBP"), ("970", 0, 99999, "GBP")), CHART)]
    r = R.bank(st, js, "090")
    assert r["reconciled"] is True and r["currency"] == "USD" and r["converted"] is False, r


def test_w3114_the_sole_trader_fixtures_are_byte_identical_after_the_extraction():
    """W3114. The pack's reader (read_export) and its pence reader, header helper and masking answer every case of the
    sole-trader comparison set exactly as before the extraction (sole_trader_reader_answers.jsonl, captured on the tree
    before it): every line read and every refusal's words; and the pack's helpers are the shared ones."""
    from fastapi import HTTPException
    from agentic_core import statement_text as T
    from agentic_core.api import sole_trader as st
    pair = "sort " + "12-34-" + "56 acct " + "1234" + "5678 GB29" + "NWBK6016" + "1331926819"
    csvs = [
        "Date,Description,Amount,Balance\n07/04/2026,a fee,1200.00,1450.00\n08/04/2026,stationery,-4.35,1445.65\n09/04/2026,fare,-0.29,1445.36\n",
        "W made-up statement\nPeriod,April 2026\n\nTransaction Date,Transaction Type,Transaction Description,Debit Amount,Credit Amount,Balance\n12 Apr 2026,FPI,second fee,,\"£1,250.50\",2572.76\n2026-04-13,DEB,software,1.15,,2571.61\n14-April-26,DEB,refund,0.29,0.00,2571.32\n",
        "Date;Details;Money in;Money out\n15.04.2026;course;;(nought)\n",
        "Date;Details;Money in;Money out\n15.04.2026;course;;19.99\n",
        "Date,Description,Amount\n01/05/2026,x,1,234.56\n",
        "Date,Description,Amount\n01/05/2026,Total,5.00\n",
        "Date,Description,Amount,Status\n01/05/2026,x,5.00,pending\n",
        "Date,Description,Amount,Currency\n01/05/2026,x,5.00,USD\n",
        "Date,Description,Amount,Fee\n01/05/2026,x,5.00,0.20\n",
        "Date,Description,Amount,Type\n01/05/2026,x,5.00,DR\n02/05/2026,y,6.00,CR\n",
        "Date,Description,Amount\n2026-05-01T10:00:00Z,x,5.00\n",
        "Date,Description,Amount\n01/05/2026,x,12 50\n",
        "Date,Description,Amount\n01/05/2026,x,(-12.00)\n",
        f"Date,Description,Amount\n01/05/2026,{pair}, -1 234.56\n",
        "Date,Description,Amount\n01/05/2026,x,£1000000000.00\n",
        "nothing,here\n1,2\n", "", "Date,Description,Amount,Paid in\n",
        "Date,Description,Amount\n31/02/2026,x,1.00\n",
        "Date,Description,Amount\n01/05/2026,x,\n",
        "Date,Description,Paid in,Paid out\n01/05/2026,x,1.00,2.00\n",
        "Date,Description,Paid in,Paid out\n01/05/2026,x,-1.00,\n",
        "Date,Description,Amount,Dr/Cr\n01/05/2026,x,5.00,ZZ\n",
        "Date,Description,Amount,Dr/Cr\n01/05/2026,x,-5.00,CR\n",
        "Date,Description,Amount\n01/05/2026,x,1.00,extra\n",
        "Date,Description,Amount\nPending,x,1.00\n"]

    def norm(x):
        return re.sub(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z", "<T>", json.dumps(x, sort_keys=True))
    got = []
    for t in csvs:
        try:
            got.append(("read_export", norm(st.read_export(t))))
        except HTTPException as e:
            got.append(("read_export!", e.status_code, e.detail))
    for cell in ["£999,999,999.99", "1,234.56", "-0.29", "(12.00)", "12 50", "1 234.56", "− 3.00", "+£4", "£+4",
                 "abc", "-£1,000.10", "0.5", "1.234", "", "£ (3.00)"]:
        try:
            got.append(("pence", cell, st.pence(cell, row=3, what="amount")))
        except HTTPException as e:
            got.append(("pence!", cell, e.status_code, e.detail))
    for h in ["Date", "Paid In (GBP)", "£ Amount GBP", "Dr/Cr"]:
        got.append(("_head", h, st._head(h)))
    got.append(("_masked", st._masked(pair)))
    want = (FIX / "sole_trader_reader_answers.jsonl").read_text(encoding="utf-8")
    assert "\n".join(json.dumps(x, ensure_ascii=False) for x in got) + "\n" == want, "the pack reads otherwise now"
    assert (st._head, st._pick, st._masked, st._quote, st._MONEY) == (T.head, T.pick, T.masked, T.quote, T.MONEY)
    assert st.DATE_HEADS is T.DATE_HEADS and st.UNSETTLED is T.UNSETTLED and st.MAX_POUND_DIGITS == 9


def test_w3114_intercompany_non_zero_raises_and_no_payment_payroll_filing_or_bank_route_exists_under_migration():
    """W3114. Intercompany balances net to zero per pair and currency, or an exception; and no module under migration/
    defines a route, a router or a function that pays, runs payroll, files or submits a return, or instructs a bank;
    api/migrations.py has no such path."""
    from agentic_core.migration import reconcile as R
    ok = [{"entity": "A", "counterparty": "B", "balance_minor": 500, "currency": "GBP"},
          {"entity": "B", "counterparty": "A", "balance_minor": -500, "currency": "GBP"}]
    assert R.intercompany(ok)["reconciled"] is True
    bad = R.intercompany([ok[0], {**ok[1], "balance_minor": -499}])
    assert len(bad["exceptions"]) == 1 and bad["exceptions"][0]["difference_minor"] == 1
    forbidden = re.compile(r"(^|_)(pay|payment|payments|payout|payroll|payrun|pay_run|file_return|file_tax|filing|"
                           r"tax_return|submit|submit_return|instruct|instruction|bank_instruction|transfer_funds|"
                           r"send_money|initiate_payment)(_|$)")
    #  CHANGED ON PURPOSE (batch-2 landing): G89 (Migration 3) added field_words.pay_or_performance, the one reader
    #  that names a field's kind ("pay", "performance" or None) so the products and imported people REFUSE pay and
    #  performance fields. It pays nothing: it is named here, by file and name, and held to a pure name reader (its
    #  module imports only re, unicodedata and typing; it returns "pay" for a salary field). Any other name still fails.
    named_readers = {("field_words.py", "pay_or_performance")}
    from agentic_core.migration import field_words as FW
    fw_tree = ast.parse((ROOT / "agentic_core/migration/field_words.py").read_text(encoding="utf-8"))
    fw_imports = {a.name for n in ast.walk(fw_tree) if isinstance(n, ast.Import) for a in n.names} | {
        n.module for n in ast.walk(fw_tree) if isinstance(n, ast.ImportFrom)}
    assert fw_imports <= {"__future__", "re", "unicodedata", "typing"}, fw_imports
    assert FW.pay_or_performance("base_salary") == "pay" and FW.pay_or_performance("customer_name") is None
    seen = set()
    for p in sorted((ROOT / "agentic_core" / "migration").rglob("*.py")):
        tree = ast.parse(p.read_text(encoding="utf-8"))
        for n in ast.walk(tree):
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
                if (p.name, n.name) in named_readers and p.parent.name == "migration":
                    seen.add((p.name, n.name))
                else:
                    assert not forbidden.search(n.name.lower()), (p.name, n.name)
                for dec in n.decorator_list:
                    src = ast.unparse(dec)
                    assert not re.search(r"\b(router|app)\.(get|post|put|patch|delete|api_route)\b", src), (p.name, src)
            if isinstance(n, ast.Name):
                assert n.id not in ("APIRouter", "FastAPI"), (p.name, n.id)
    assert seen == named_readers, ("a named reader is gone: drop it from the list", named_readers - seen)
    assert forbidden.search("pay_or_performance") and forbidden.search("pay_supplier"), "the pattern still bites"
    api = (ROOT / "agentic_core" / "api" / "migrations.py").read_text(encoding="utf-8")
    for path in re.findall(r"@router\.\w+\(\s*[\"']([^\"']+)", api):
        assert not re.search(r"pay|payroll|tax|filing|submit|bank|instruct", path, re.I), path


def test_w3114_reconciliation_proposes_and_only_a_person_decides(monkeypatch):
    """W3114. Matches between statement lines and journal lines are proposed by a stated rule and kept as proposed, never
    final; a machine's decision is refused (403); a person's accept or reject is final and stays; only decide() marks a
    proposal final (static)."""
    from agentic_core.migration import bank as B
    from agentic_core.migration import finance as F
    from agentic_core.migration import reconcile as R
    monkeypatch.delenv("AUTH_ENABLED", raising=False)
    mid, by = _mandate()
    st = B.from_upload(mid, _land(mid, by, "bank_statement_gbp.csv")["item_id"], currency="GBP")
    js = F.journals_from_upload(mid, _land(mid, by, "xero_journals.csv")["item_id"], "xero", "GBP")
    ps = R.propose_matches(mid, st, js, "090", by=by)
    assert len(ps) == 3 and all(p["status"] == "proposed" and p["final"] is False for p in ps), ps
    assert R.propose_matches(mid, st, js, "090", by=by) == [], "a line already proposed was proposed again"
    for machine in ({"username": "biobus"}, {"username": "model"}, {"username": "x", "account_kind": "mcp_client"}):
        with pytest.raises(R.Refused) as e:
            R.decide(mid, ps[0]["proposal_id"], "accept", by=machine)
        assert e.value.status == 403
    d = R.decide(mid, ps[0]["proposal_id"], "accept", by=by)
    assert d["final"] is True and d["status"] == "accepted" and d["decided"]["said"] == "a person's decision"
    with pytest.raises(R.Refused):
        R.decide(mid, ps[0]["proposal_id"], "reject", by=by)
    assert R.decide(mid, ps[1]["proposal_id"], "reject", by=by)["status"] == "rejected"
    tree = ast.parse((ROOT / "agentic_core/migration/reconcile.py").read_text(encoding="utf-8"))
    finals = [f.name for f in ast.walk(tree) if isinstance(f, ast.FunctionDef)
              and re.search(r"final\s*=\s*True|[\"']final[\"']\s*:\s*True", ast.unparse(f))]
    assert finals == ["decide"], finals


def test_w3114_xero_quickbooks_and_sage_exports_are_read_and_every_view_says_not_reviewed_until_a_person_records_it(
        monkeypatch):
    """W3114. The three products' trial balance, journal and aged report exports (synthetic fixtures) are read through
    their profiles: each trial balance equals its report's own total, each journal balances, each aged report gives its
    totals; every finance import and run says "not reviewed by a professional" until a person records a review (name,
    role, date as stated)."""
    from agentic_core.migration import finance as F
    from agentic_core.migration import reconcile as R
    monkeypatch.delenv("AUTH_ENABLED", raising=False)
    mid, by = _mandate()
    want = {"xero": ("xero_aged_receivables.csv", 17001), "qbo": ("qbo_aged_receivables.csv", 7525),
            "sage": ("sage_aged_debtors.csv", 3000)}
    charts = {"xero": CHART, "qbo": {"Checking": "asset", "Owner's Equity": "equity", "Advertising": "expense"},
              "sage": {"1200": "asset", "3000": "equity", "6201": "expense"}}
    for prof, (aged, total) in want.items():
        tb = F.trial_balance_from_upload(mid, _land(mid, by, f"{prof}_trial_balance.csv")["item_id"], prof, "GBP")
        dr = sum(r["debit_minor"] for r in tb["rows"])
        assert dr == sum(r["credit_minor"] for r in tb["rows"]) == tb["report_total"]["debit_minor"], (prof, tb)
        js = F.journals_from_upload(mid, _land(mid, by, f"{prof}_journals.csv")["item_id"], prof, "GBP")
        rec = F.import_records(mid, chart=charts[prof], by=by, mode="full_history", journals=js)
        assert rec["review"] == F.NOT_REVIEWED == "not reviewed by a professional"
        ar = R.aged_report_from_upload(mid, _land(mid, by, aged)["item_id"], prof, "GBP")
        assert ar["totals"]["total"] == total, (prof, ar)
    imports = F.imports(mid, by)
    assert imports and all(i["review"] == F.NOT_REVIEWED for i in imports)
    with pytest.raises(R.Refused):
        R.record_review(mid, imports[0]["import_id"], {"name": "x"}, by=by)
    with pytest.raises(R.Refused):
        R.record_review(mid, imports[0]["import_id"], {"name": "A Made-up", "role": "accountant",
                                                       "reviewed_on": "2026-05-01"}, by={"username": "model"})
    R.record_review(mid, imports[0]["import_id"], {"name": "A Made-up", "role": "accountant (as stated)",
                                                   "reviewed_on": "2026-05-01"}, by=by)
    again = {i["import_id"]: i["review"] for i in F.imports(mid, by)}
    assert again[imports[0]["import_id"]].startswith(R.REVIEWED) and list(again.values()).count(F.NOT_REVIEWED) == 2
    run = R.keep_run(mid, R.intercompany([]), by=by)
    assert R.runs(mid, by)[0]["review"] == F.NOT_REVIEWED and run["run_id"].startswith("rec-")


# ══ the round's stores, one erasure journal; static guard ═════════════════════════════════════════════════════════

def test_g30_new_stores_are_rows_of_the_one_erasure_journal(monkeypatch):
    """The calendar and the funding records are rows of the one erasure journal's account table (the erased account's
    id taken out, every record kept with its entity); the finance records are a data-subject row (whole mandate:
    removed; one subject: memos and references given the erased marker, amounts kept)."""
    from agentic_core.auth import erase_person as E
    from agentic_core.economy import funding as FD
    from agentic_core.economy import obligations as OB
    from agentic_core.migration import finance as F
    from agentic_core.migration import staging as ST
    monkeypatch.delenv("AUTH_ENABLED", raising=False)
    assert E.HOOKS["economy_obligations"][2] == "agentic_core.economy.obligations:erase_hook"
    assert E.HOOKS["economy_funding"][2] == "agentic_core.economy.funding:erase_hook"
    assert E.SUBJECT_HOOKS["migrations/finance"][2] == "agentic_core.migration.finance:erase_hook"
    v = f"vsb-g30e-{uuid.uuid4().hex[:8]}"
    OB.enter(v, _entry(), "g30-erased-person-id")
    rec = FD.create(v, {"need": "g30", "source": _src()}, "g30-erased-person-id")
    FD.move(v, rec["funding_id"], "eligibility_screened", "g30-erased-person-id")
    acct = {"user_id": "g30-erased-person-id"}
    assert E.run_hook(E.HOOKS["economy_obligations"][2], "g30-erased", acct) == 1
    assert E.run_hook(E.HOOKS["economy_funding"][2], "g30-erased", acct) == 2
    assert "g30-erased-person-id" not in OB._path(v).read_text(encoding="utf-8") + FD._path(v).read_text(encoding="utf-8")
    assert len(OB.entries_of(v)) == 1 and len(FD.records_of(v)) == 1, "a record was removed"
    mid, by = _mandate()
    up = _land(mid, by, "xero_journals.csv")
    js = F.journals_from_upload(mid, up["item_id"], "xero", "GBP")
    F.import_records(mid, chart=CHART, by=by, mode="full_history", journals=js)
    subject = f"{up['item_id']}:0:7"
    out = ST.erase_subject(mid, [subject], by=by, reason="g30 a made-up subject's erasure")
    assert out["journal"].startswith("journalled"), out

    def journalled():
        return [json.loads(x) for x in pathlib.Path(E.journal_paths()[0]).read_text(encoding="utf-8").splitlines() if x]
    counts = [x["counts"] for x in journalled() if x.get("event") == "subject_erased" and x.get("mandate_id") == mid]
    assert counts[-1]["migrations/finance"] == 1, counts
    held = F._path(mid).read_text(encoding="utf-8")
    assert "HYPERLINK" not in held and F.ERASED in held and '"debit_minor": 4550' in held
    ST.erase_mandate(mid, by=by, reason="g30 the whole mandate")
    assert not F._path(mid).exists()
    whole = [x for x in journalled() if x.get("event") == "subject_erased" and x.get("mandate_id") == mid
             and x.get("extent") == "mandate"]
    assert whole and whole[-1]["counts"]["migrations/finance"] >= 0 and "migrations/finance" in whole[-1]["counts"]


def test_g30_static_guard_over_every_module_the_round_wrote():
    """Every module the round wrote: no float conversion of money, no rounding, no network client, no switch read or set
    (REAL_MONEY_ENABLED, AUTH_ENABLED, SELF_SERVE_SIGNUP, the external-AI switch, SOLE_TRADER_PACK_ENABLED), no model
    call, nothing that deletes an entity; each file is LF; no fixture holds a sort code and account number pair."""
    switches = ("REAL_MONEY_ENABLED", "AUTH_ENABLED", "SELF_SERVE_SIGNUP", "AI_ALLOW_" + "EXTERNAL",
                "SOLE_TRADER_PACK_ENABLED")
    for rel in G30_MODULES:
        raw = (ROOT / rel).read_bytes()
        assert b"\r\n" not in raw, rel
        tree = ast.parse(raw.decode("utf-8"))
        code = src = _code(raw.decode("utf-8"))
        assert "float(" not in code and not re.search(r"\bround\(", code), rel
        for n in ast.walk(tree):
            if isinstance(n, (ast.Import, ast.ImportFrom)):
                mods = [a.name for a in n.names] if isinstance(n, ast.Import) else [n.module or ""]
                for m in mods:
                    assert not m.split(".")[0] in ("requests", "httpx", "urllib", "socket", "aiohttp", "http"), (rel, m)
                    assert "gateway" not in m and "orchestrator" not in m, (rel, m)
        for s in switches:
            assert s not in src, (rel, s)
        assert not re.search(r"delete_entity|remove_entity|deregister\(", src), rel
    sc = re.compile(r"(?<!\d)\d{2}-\d{2}-\d{2}(?!\d).{0,40}?(?<!\d)\d{8}(?!\d)")
    for p in FIX.iterdir():
        assert not sc.search(p.read_text(encoding="utf-8")), p.name


# ══ review 1 of G30 ═════════════════════════════════════════════════════════════════════════════════════════════════

def test_g30_review1_the_reader_answers_fixture_is_committed():
    """review 1 of G30. The pack's comparison set (sole_trader_reader_answers.jsonl) is a tracked file: *.jsonl is
    ignored by the tree's .gitignore, so the round's commit carried the guard without its fixture and the guard failed
    on every clean checkout."""
    import subprocess
    rel = "integration_tests/fixtures/migration/finance/sole_trader_reader_answers.jsonl"
    r = subprocess.run(["git", "ls-files", "--error-unmatch", rel], cwd=ROOT, capture_output=True, text=True)
    assert r.returncode == 0, ("the fixture is not tracked", r.stderr[:200])


def test_g30_review1_every_difference_is_an_exception_and_no_code_or_reference_is_cut_or_guessed():
    """review 1 of G30. (1) An aged report's party total that differs from that party's open items is an exception (it
    was reconciled with none). (2) Two account codes longer than the bound are refused, never cut to one prefix (they
    were one account, the second's kind written over the first's). (3) A line's source_ref that is a bare prefix of
    its journal's ("J1" in "J10") names another journal and is refused. (4) The ledger's runtime refusal reads a
    hyphen, a space or an invisible character in a refused source's root as the same root."""
    from agentic_core.economy import ledger as L
    from agentic_core.migration import finance as F
    from agentic_core.migration import reconcile as RC
    rep = {"currency": "GBP", "totals": {"current": 100, "total": 100},
           "parties": {"Made-up Ltd": {"current": 100, "total": 999}}}
    r = RC.ageing([{"party": "Made-up Ltd", "due_on": "2026-01-10", "outstanding_minor": 100, "currency": "GBP"}],
                  "2026-01-01", rep)
    assert not r["reconciled"] and [(e["ref"], e["what"], e["difference_minor"]) for e in r["exceptions"]] == [
        ("Made-up Ltd", "total", -899)], r["exceptions"]
    long1, long2 = "X" * 64 + "1", "X" * 64 + "2"
    with pytest.raises(F.Refused):
        F.check_chart({long1: "asset", long2: "expense"})
    assert F.check_chart({"X" * 64: "asset"}) == {"X" * 64: "asset"}
    chart = {"A": "asset", "B": "liability"}
    j = {"source_ref": "J10", "date": "2026-01-01",
         "lines": [{"account": "A", "debit_minor": 5, "currency": "GBP", "source_ref": "J1"},
                   {"account": "B", "credit_minor": 5, "currency": "GBP"}]}
    with pytest.raises(F.Refused) as e:
        F.check_journal(j, chart)
    assert "another journal" in str(e.value)
    j["lines"][0]["source_ref"] = "J10:row:1"
    assert F.check_journal(j, chart)["lines"][0]["source_ref"] == "J10:row:1"
    for s in ("open-banking", "payment rail", "finance-import", "real-money", "mig​ration:x", "Open Banking/x"):
        assert L.posting_refusal(s), s
    for s in ("cycle_intake", "inter_vsb_transfer", "pay_run", "qep_zakat", "reversal", None):
        assert L.posting_refusal(s) is None, s


# ══ the erasure gap review 1 left open ══════════════════════════════════════════════════════════════════════════════

def test_g30_a_subjects_erasure_tombstones_the_party_name_in_every_kept_ageing_run_and_a_restore_keeps_it_gone(
        monkeypatch):
    """After review 1 of G30. A kept ageing run held a party's name (an exception's ref) after that data subject's
    erasure: the finance row of the one erasure journal erased memos, statement descriptions and match references only.
    Now each party exception carries the source references its figures came from; one subject's erasure gives the
    party's name the erased marker in every kept ageing run of the mandate (a run kept with no references included,
    found by the name), drops its references and puts the journal's tombstone beside it; another party is kept; and a
    restore of the reconciliation store from before the erasure is erased again by the journal's replay."""
    from agentic_core.auth import erase_person as E
    from agentic_core.migration import finance as F
    from agentic_core.migration import reconcile as R
    from agentic_core.migration import staging as ST
    monkeypatch.delenv("AUTH_ENABLED", raising=False)
    mid, by = _mandate()
    up = _land(mid, by, "xero_aged_receivables.csv")
    rep = R.aged_report_from_upload(mid, up["item_id"], "xero", "GBP")
    name, other = "Made-up Customer A", "Made-up Customer B"
    subject = [r["source_ref"] for r in F.raw_rows(mid, up["item_id"])
               if name in json.dumps(r.get("values"), ensure_ascii=False)]
    assert len(subject) == 1 and rep["party_refs"][name] == subject, rep.get("party_refs")
    items = [{"party": name, "due_on": "2026-04-30", "outstanding_minor": 100, "currency": "GBP"},
             {"party": other, "due_on": "2026-04-30", "outstanding_minor": 7, "currency": "GBP"}]
    r1 = R.ageing(items, "2026-04-30", rep)
    assert {e["ref"] for e in r1["exceptions"]} >= {name, other}
    assert all(e["source_refs"] == subject for e in r1["exceptions"] if e["ref"] == name)
    R.keep_run(mid, r1, by=by)
    #  a run kept with no source references at all (the report given in hand): found by the party's name
    bare = {"currency": "GBP", "totals": rep["totals"], "parties": rep["parties"]}
    r2 = R.ageing(items, "2026-04-30", bare)
    assert all(not e.get("source_refs") for e in r2["exceptions"])
    R.keep_run(mid, r2, by=by)
    before = R._path(mid).read_bytes()
    assert name.encode() in before
    out = ST.erase_subject(mid, subject, by=by, reason="g30 a made-up subject's erasure")
    assert out["journal"].startswith("journalled"), out
    jid = [json.loads(x) for x in pathlib.Path(E.journal_paths()[0]).read_text(encoding="utf-8").splitlines()
           if x and json.loads(x).get("event") == "subject_erased" and json.loads(x).get("mandate_id") == mid][-1]["id"]

    def check():
        held = R._path(mid).read_text(encoding="utf-8")
        assert name not in held, "the erased party's name is still in a kept ageing run"
        assert other in held, "another party's name was erased"
        doc = json.loads(held)
        gone = [e for run in doc["runs"].values() for e in run["exceptions"] if e.get("ref") == F.ERASED]
        assert gone and all(e["source_refs"] == [] and e["tombstone"]["journal_id"] for e in gone), gone
        assert all(e["difference_minor"] for e in gone), "the amounts are kept"
        return gone
    assert {e["tombstone"]["journal_id"] for e in check()} == {jid}
    R._path(mid).write_bytes(before)                    # a restore of the store from before the erasure
    rp = E.replay(via="g30 test restore")
    assert not rp.get("stopped") and rp.get("held") is None, rp
    check()
