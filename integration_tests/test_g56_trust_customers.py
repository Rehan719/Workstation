"""G56 (merged round "Entities' books and customers: QEP as a trust with its own open books; an enterprise's customers":
W1921 (P6.11 clauses 1-7 and the Owner's rulings of 2026-11-29, about 05:00 and 13:10 UTC) and W1926 (P6.15); rows
FU-2831 and FU-2835). One guard a clause group (test_w1921_, test_w1926_) and the round's own (test_g56_). Made-up
accounts and stores in each test's own folder; sign-in on in this process only (monkeypatch); REAL_MONEY_ENABLED is
turned on by monkeypatch only to show it is never read as permission. Nothing connects outward, nothing is approved by a
machine, released or deleted."""
from __future__ import annotations

import ast
import json
import pathlib
import re
import sys
import uuid

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "integration_tests"))

from test_mvp_spine import client  # noqa: E402,F401

EXTERNAL = "AI_ALLOW_" + "EXTERNAL"
FIVE = ("AUTH_ENABLED", "SELF_SERVE_SIGNUP", EXTERNAL, "REAL_MONEY_ENABLED", "SOLE_TRADER_PACK_ENABLED")
PW = "g56 a made-up password"
ZAKAT, SPONSOR = "/api/v1/qep/contribute/zakat", "/api/v1/qep/contribute/sponsor-a-student"


def _trust(monkeypatch, tmp_path):
    from agentic_core.economy import qep_trust as qt
    monkeypatch.setattr(qt, "ledger_path", lambda: tmp_path / "qep_trust_ledger.json")
    monkeypatch.setattr(qt, "governance_path", lambda: tmp_path / "qep_trust_governance.json")
    return qt


def _world(client, monkeypatch, tmp_path, review=(), plain=(), admin=False):
    """This test's own users store; sign-in on (this process only). review: the Owner's review accounts; plain:
    ordinary adults. Returns {name: headers}."""
    from agentic_core.auth import core, review_accounts as ra, second_factor as sf
    store = tmp_path / "users.json"
    monkeypatch.setattr(core, "_USER_STORE", store)
    monkeypatch.setattr(core, "_ATTEMPTS", {})
    monkeypatch.setattr(ra, "uses_path", lambda: tmp_path / "review_uses.json")
    monkeypatch.setattr(sf, "required", lambda u: False)
    for s in FIVE[1:]:
        monkeypatch.delenv(s, raising=False)
    monkeypatch.setenv("AUTH_ENABLED", "true")
    h = core._pwd_ctx.hash(PW)
    users = {}
    for n in review:
        users[n] = {"username": n, "user_id": f"id-{n}", "role": "user", "hashed_password": h, "api_keys": [],
                    "created_at": "2026-12-14T00:00:00Z", "account_kind": "owner-review",
                    "review_made_by": core.REVIEW_MADE_BY, "review_mode": "adult"}
    for n in plain:
        users[n] = {"username": n, "user_id": f"id-{n}", "role": "user", "hashed_password": h, "api_keys": [],
                    "created_at": "2026-12-14T00:00:00Z"}
    if admin:
        users["admin"] = {"username": "admin", "user_id": f"g56-admin-{uuid.uuid4().hex[:6]}", "role": "admin",
                          "hashed_password": h, "password_source": "owner-set", "api_keys": [],
                          "created_at": "2026-12-14T00:00:00Z"}
    store.write_text(json.dumps(users), encoding="utf-8")
    H = {}
    for n in users:
        r = client.post("/api/v1/auth/token", data={"username": n, "password": PW})
        assert r.status_code == 200, (n, r.text[:300])
        H[n] = {"Authorization": f"Bearer {r.json()['access_token']}"}
    return H


def _ledger_files():
    from agentic_core.economy import ledger
    d = pathlib.Path(ledger._STORE)
    return {p.name: p.read_bytes() for p in sorted(d.glob("*_ledger.json"))} if d.is_dir() else {}


def _fund_bytes():
    from agentic_core.api import capital_fund as cf
    return cf._FUND_STORE.read_bytes() if cf._FUND_STORE.exists() else None


# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
#  W1921 clause 4 - QEP'S OWN BOOKS: never the Workstation's books nor the Capital Fund
# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
def test_w1921_qep_keeps_its_own_books_and_no_posting_crosses_to_the_workstations_books_or_the_capital_fund(
        client, monkeypatch, tmp_path):
    """W1921 (P6.11 clauses 1, 4; the rulings of 2026-11-29). B1 a gift through the existing Zakat and Sponsor-a-Student
    routes to QEP's trust is booked in QEP's own ledger, to the channel's purpose, and no Workstation ledger and not the
    Capital Fund moves; B2 the census of postings: every posting in QEP's ledger names only its own chart and sources; B3
    a planted cross-posting is refused each way (a trust source in a Workstation ledger; a posting for the trust's id
    through a Workstation ledger; a Workstation or Capital Fund account in QEP's ledger), nothing saved; B4 the Capital
    Fund takes nothing from the trust or an entity of QEP's form, and allocates nothing to the trust; B5 no module joins
    them (qep_trust.py imports neither the Workstation's ledger nor the fund)."""
    qt = _trust(monkeypatch, tmp_path)
    from agentic_core.economy import ledger as lg
    from agentic_core.api import capital_fund as cf
    monkeypatch.delenv("AUTH_ENABLED", raising=False)
    before_ledgers, before_fund = _ledger_files(), _fund_bytes()
    #  B1
    for path, amt, purpose in ((ZAKAT, 25.0, "zakat"), (SPONSOR, 10.0, "sponsor_a_student")):
        r = client.post(path, json={"vsb_id": qt.TRUST_ID, "amount_wst": amt, "donor_ref": "a made-up donor's name"})
        assert r.status_code == 200, (path, r.status_code, r.text[:300])
        j = r.json()
        assert j["purpose"] == purpose and j["trust_id"] == qt.TRUST_ID and j["donor_ref_kept"] is False, j
        #  G56 review 2: the answer says what the trust does with the gift, never an entity's waterfall it does not have
        assert "waterfall directs" not in json.dumps(j) and "fund the entity itself" not in json.dumps(j), (
            "B1: a gift to QEP's trust was described as funding an entity's waterfall", j)
    doc = json.loads(qt.ledger_path().read_text(encoding="utf-8"))
    assert doc["accounts"] == {"held:zakat": 25.0, "given:zakat": 25.0, "held:sponsor_a_student": 10.0,
                               "given:sponsor_a_student": 10.0}, doc["accounts"]
    assert "a made-up donor's name" not in json.dumps(doc), "B1: a donor reference was kept"
    assert _ledger_files() == before_ledgers and _fund_bytes() == before_fund, (
        "B1: a gift to QEP's trust moved a Workstation ledger or the Capital Fund")
    #  the statement of the caller's own gifts reads QEP's ledger
    st = client.get(f"/api/v1/qep/contribute/statement/{qt.TRUST_ID}").json()
    assert st["by_purpose_wst"] == {"zakat": 25.0, "sponsor_a_student": 10.0}, st
    #  B2 the census of postings
    for p in doc["postings"]:
        assert p["debit"] in qt.CHART and p["credit"] in qt.CHART and p["source"] in qt.SOURCES, p
        assert p["debit"] not in lg.CHART and p["credit"] not in lg.CHART, p
    #  B3 planted cross-postings
    for src in ("qep_trust:gift", "trust_gift", "trust_spend"):
        with pytest.raises(lg.PostingRefused):
            lg.VirtualLedger(f"g56-{uuid.uuid4().hex[:6]}").post("cash", "revenue", 5.0, source=src)
    with pytest.raises(lg.PostingRefused):
        lg.VirtualLedger(qt.TRUST_ID).post("cash", "revenue", 5.0)
    assert not (pathlib.Path(lg._STORE) / f"{qt.TRUST_ID}_ledger.json").exists(), "B3: a Workstation ledger for QEP"
    snap = qt.ledger_path().read_bytes()
    for dr, cr in (("cash", "given:zakat"), ("held:zakat", "revenue"), ("distribution_capital_fund", "held:zakat"),
                   ("held:zakat", "capital_fund"), ("held:zakat", "revenue:zakat"),
                   ("capital_fund:zakat", "held:zakat")):
        d2 = qt._read()
        with pytest.raises(qt.TrustRefused):
            qt._post(d2, dr, cr, 1.0, "trust_gift")
    with pytest.raises(qt.TrustRefused):
        qt._post(qt._read(), "held:zakat", "given:zakat", 1.0, "cycle_intake")
    assert qt.ledger_path().read_bytes() == snap, "B3: a refused posting was saved"
    #  B4 the Capital Fund
    assert cf.contribute_from_cycle(qt.TRUST_ID, 50.0)["contributed"] is False
    assert cf.recipient_known(qt.TRUST_ID)["known"] is False
    q = client.post("/api/v1/genesis/establish", json={"problem": "g56 QEP form", "name": "G56 QEP form",
                                                       "domain": "religion", "entity_type": "qep_waqf_trust"})
    assert q.status_code == 200, q.text[:200]
    assert cf.contribute_from_cycle(q.json()["vsb_id"], 50.0)["contributed"] is False, (
        "B4: the shared fund took a contribution from an entity of QEP's form")
    #  G56 review 2: such an entity's cycle keeps its capital_fund stage as its own endowment reserve; the share was
    #  booked as paid to the shared fund and then went nowhere (Dr distribution_capital_fund, the fund unchanged)
    vid = q.json()["vsb_id"]
    cyc = client.post("/api/v1/economy/cycle", json={"vsb_id": vid, "revenue": 1000.0})
    assert cyc.status_code == 200, cyc.text[:300]
    cc = cyc.json()["cycle"]["capital_fund_contribution"]
    bal = lg.VirtualLedger(vid).chart_balances()
    assert cc["contributed"] is False and cc.get("kept_in_entity_wst") == cc["amount_wst"] > 0, cc
    assert round(float(bal.get("distribution_capital_fund") or 0.0), 2) == 0.0, (
        "B4: an entity of QEP's form booked a distribution to the shared fund that never reached it", bal)
    assert round(float(bal.get("reserve_fund") or 0.0), 2) >= cc["amount_wst"], bal
    assert _fund_bytes() == before_fund, "B4: the Capital Fund moved"
    #  B5 no module joins them
    tree = ast.parse((ROOT / "agentic_core/economy/qep_trust.py").read_text(encoding="utf-8"))
    mods = {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)} | \
        {a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
    assert not mods & {"agentic_core.economy.ledger", "agentic_core.api.capital_fund", "agentic_core.economy.transfers",
                       "agentic_core.economy.metabolism"}, mods


# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
#  W1921 clauses 2, 5 - spent on its purpose alone; a person approves each spend
# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
def test_w1921_each_gift_is_spent_on_its_purpose_alone_and_a_person_approves_each_spend(client, monkeypatch, tmp_path):
    """W1921 (P6.11 clause 5). S1 a spend of money given for one purpose on another is refused (by the proposal and,
    planted, at the posting function); S2 a proposal moves nothing; an approval by a person books it to its purpose; a
    draw beyond what a purpose holds is refused; a decision stands; S3 with sign-in on, only the administrator proposes,
    approves or reads the whole ledger, a machine's principal is refused, and a review account is refused; S4 what a
    spend is for names no person; S5 nothing in the tree calls approve_spend but its route."""
    qt = _trust(monkeypatch, tmp_path)
    monkeypatch.delenv("AUTH_ENABLED", raising=False)
    for path, amt in ((ZAKAT, 30.0), (SPONSOR, 20.0)):
        assert client.post(path, json={"vsb_id": qt.TRUST_ID, "amount_wst": amt}).status_code == 200
    #  S1
    r = client.post("/api/v1/qep/trust/spends", json={"purpose": "zakat", "spent_on": "sponsor_a_student",
                                                      "amount_wst": 5.0, "what_for": "server costs"})
    assert r.status_code == 409 and "that purpose alone" in r.text, r.text[:300]
    with pytest.raises(qt.TrustRefused, match="different purposes"):
        qt._post(qt._read(), "spent:sponsor_a_student", "held:zakat", 5.0, "trust_spend")
    #  S2
    before = qt.ledger_path().read_bytes()
    r = client.post("/api/v1/qep/trust/spends", json={"purpose": "zakat", "amount_wst": 12.5,
                                                      "what_for": "recitation course hosting"})
    assert r.status_code == 200, r.text[:300]
    sp = r.json()["spend"]
    doc = json.loads(qt.ledger_path().read_text(encoding="utf-8"))
    assert doc["accounts"] == json.loads(before)["accounts"] and sp["state"] == "proposed", "S2: a proposal moved money"
    a = client.post(f"/api/v1/qep/trust/spends/{sp['spend_id']}/approve")
    assert a.status_code == 200 and a.json()["spend"]["state"] == "approved", a.text[:300]
    doc = json.loads(qt.ledger_path().read_text(encoding="utf-8"))
    assert doc["accounts"]["held:zakat"] == 17.5 and doc["accounts"]["spent:zakat"] == 12.5, doc["accounts"]
    assert doc["accounts"]["held:sponsor_a_student"] == 20.0, "S2: a spend touched another purpose's money"
    assert client.post(f"/api/v1/qep/trust/spends/{sp['spend_id']}/approve").status_code == 409
    big = client.post("/api/v1/qep/trust/spends", json={"purpose": "sponsor_a_student", "amount_wst": 25.0,
                                                        "what_for": "learners' places"}).json()["spend"]
    r = client.post(f"/api/v1/qep/trust/spends/{big['spend_id']}/approve")
    assert r.status_code == 409 and "less than" in r.text, r.text[:300]
    led = client.get("/api/v1/qep/trust/ledger").json()
    assert led["trial_balance"]["balanced"] is True, led["trial_balance"]
    #  S3 with sign-in on
    tag = uuid.uuid4().hex[:6]
    rv, pl = f"g56r{tag}", f"g56p{tag}"
    H = _world(client, monkeypatch, tmp_path, review=(rv,), plain=(pl,), admin=True)
    for who in (rv, pl):
        for meth, path, body in (("post", "/api/v1/qep/trust/spends", {"purpose": "zakat", "amount_wst": 1.0,
                                                                       "what_for": "x"}),
                                 ("post", f"/api/v1/qep/trust/spends/{big['spend_id']}/approve", None),
                                 ("get", "/api/v1/qep/trust/ledger", None)):
            r = getattr(client, meth)(path, headers=H[who], **({"json": body} if body else {}))
            assert r.status_code in (403, 423), (who, path, r.status_code, r.text[:200])
    with pytest.raises(qt.TrustRefused):
        qt.person_of({"username": "biobus", "user_id": "biobus-id", "role": "admin"}, admin=True)
    ok = client.post(f"/api/v1/qep/trust/spends/{big['spend_id']}/decline", headers=H["admin"])
    assert ok.status_code == 200 and ok.json()["spend"]["state"] == "declined", ok.text[:300]
    #  S4
    r = client.post("/api/v1/qep/trust/spends", headers=H["admin"], json={
        "purpose": "zakat", "amount_wst": 1.0, "what_for": f"a place for {pl}"})
    assert r.status_code == 422 and "names no person" in r.text, r.text[:300]
    #  S5
    callers = []
    for f in (ROOT / "agentic_core").rglob("*.py"):
        t = f.read_text(encoding="utf-8", errors="replace")
        if "approve_spend" not in t:
            continue
        for n in ast.walk(ast.parse(t)):
            if isinstance(n, ast.Call) and getattr(n.func, "attr", getattr(n.func, "id", None)) == "approve_spend":
                callers.append(f.relative_to(ROOT).as_posix())
    assert callers == ["agentic_core/economy/qep_trust.py"], ("S5: approve_spend is called outside its route", callers)
    src = (ROOT / "agentic_core/economy/qep_trust.py").read_text(encoding="utf-8")
    fn = next(n for n in ast.walk(ast.parse(src)) if isinstance(n, ast.AsyncFunctionDef)
              and n.name == "trust_approve_spend")
    assert "person_of(user, admin=True)" in ast.unparse(fn), "S5: the approval route does not ask for a person"


# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
#  W1921 clause 6 - the published books
# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
def _gift_in(qt, monkeypatch, month, purpose, amount, giver):
    monkeypatch.setattr(qt, "_now", lambda: f"{month}-10T12:00:00Z")
    monkeypatch.setattr(qt, "giver_of", lambda user: giver)
    qt.give({"zakat": "zakat", "sponsor_a_student": "sponsor_a_student"}[purpose], amount, None)


def test_w1921_the_published_books_are_generated_from_the_ledger_aggregate_and_name_no_donor_or_learner(
        client, monkeypatch, tmp_path):
    """W1921 (P6.11 clause 6). P1 closed months only (the current month is never shown, so a published figure never
    changes); P2 a cell stands on at least MIN_COUNT givers, and a withheld cell takes others with it until what is
    withheld together stands on MIN_COUNT, so no withheld figure is a total less the shown ones; P3 every shown figure is
    the ledger's own sum of its postings, and totals are the sums of the shown cells; P4 no giver's id, name or donor
    reference reaches the books (planted names); P5 a giver's erasure changes no published figure; P6 the route is held
    (H18) for a plain account and open for a review account."""
    qt = _trust(monkeypatch, tmp_path)
    givers = [f"g56-donor-planted-name-{i}" for i in range(12)]
    #  2026-10: zakat 6 givers, sponsor 6 givers -> both shown
    for i in range(6):
        _gift_in(qt, monkeypatch, "2026-10", "zakat", 10.0 + i, givers[i])
        _gift_in(qt, monkeypatch, "2026-10", "sponsor_a_student", 5.0, givers[6 + i])
    #  2026-11: zakat 7 givers, sponsor 2 givers -> sponsor withheld, and zakat withheld with it (2 < 5 alone)
    for i in range(7):
        _gift_in(qt, monkeypatch, "2026-11", "zakat", 3.0, givers[i])
    for i in range(2):
        _gift_in(qt, monkeypatch, "2026-11", "sponsor_a_student", 40.0, givers[10 + i])
    #  the current month
    _gift_in(qt, monkeypatch, "2026-12", "zakat", 99.0, givers[0])
    out = qt.published(today="2026-12-19")
    months = {m["month"]: m for m in out["months"]}
    assert sorted(months) == ["2026-10", "2026-11"], ("P1: an open month was published", sorted(months))
    oct_ = months["2026-10"]["income"]
    assert oct_["by_purpose"]["zakat"] == {"amount_wst": 75.0, "count": 6}, oct_
    assert oct_["by_purpose"]["sponsor_a_student"] == {"amount_wst": 30.0, "count": 6}, oct_
    nov = months["2026-11"]["income"]
    assert nov["by_purpose"]["sponsor_a_student"] == {"withheld": True}, ("P2: a cell under the minimum shown", nov)
    assert nov["by_purpose"]["zakat"] == {"withheld": True}, ("P2: one withheld cell could be worked out", nov)
    assert nov["total_shown_wst"] == 0.0 and nov["withheld_cells"] == 2, nov
    #  P3 from the ledger
    doc = qt._read()
    oct_zakat = sum(p["amount_wst"] for p in doc["postings"] if p["at"].startswith("2026-10")
                    and p["purpose"] == "zakat" and p["source"] == "trust_gift")
    assert oct_zakat == 75.0 and out["totals_shown_wst"]["income"] == {"zakat": 75.0, "sponsor_a_student": 30.0,
                                                                      "all": 105.0}, out["totals_shown_wst"]
    #  P4 no giver reaches the books
    text = json.dumps(out)
    assert "planted" not in text and "donor" not in text.lower().replace("no donor", ""), text[:400]
    #  P5 an erasure changes nothing published
    for g in givers[:3]:
        qt.erase_hook(g, {"user_id": g})
    assert qt.published(today="2026-12-19") == out, "P5: an erasure changed a published figure"
    assert not [g for g in qt._read()["gifts"] if g["given_by"] in givers[:3]], "P5: an erased giver's id is kept"
    #  P6 held
    tag = uuid.uuid4().hex[:6]
    rv, pl = f"g56r{tag}", f"g56p{tag}"
    H = _world(client, monkeypatch, tmp_path, review=(rv,), plain=(pl,))
    assert client.get("/api/v1/qep/trust/books", headers=H[pl]).status_code == 423
    assert client.post(ZAKAT, headers=H[pl], json={"vsb_id": qt.TRUST_ID, "amount_wst": 1.0}).status_code == 423
    r = client.get("/api/v1/qep/trust/books", headers=H[rv])
    assert r.status_code == 200 and r.json()["minimum_count"] == qt.MIN_COUNT, r.text[:300]
    g = client.post(ZAKAT, headers=H[rv], json={"vsb_id": qt.TRUST_ID, "amount_wst": 2.0})
    assert g.status_code == 200, g.text[:300]
    mine = client.get("/api/v1/qep/trust/mine", headers=H[rv]).json()
    assert [x["amount_wst"] for x in mine["gifts"]] == [2.0], ("a giver's statement shows another's gifts", mine)


# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
#  W1921 clauses 2, 3, 7 - governance proposed (H20); X13 held (H25); no status claimed
# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
def test_w1921_governance_is_proposed_the_real_money_rail_is_held_and_no_registered_status_is_claimed(
        client, monkeypatch, tmp_path):
    """W1921 (P6.11 clauses 2, 3, 7). G1 every governance body reads proposed, not established, until the Owner's dated
    record (the command alone; a future date and a second record refused); no body names a person; G2 X13's rail is
    refused 423 with REAL_MONEY_ENABLED off, with it turned on (monkeypatch) and with H25 read as released, and nothing
    is posted; the module imports no payment library and nothing that connects; G3 no text of the trust, the new pages
    or the published books claims a registered status (the census of the words); G4 H18 and H20 are built and sited,
    their checks literal calls in the file."""
    qt = _trust(monkeypatch, tmp_path)
    monkeypatch.delenv("AUTH_ENABLED", raising=False)
    #  G1
    g = client.get("/api/v1/qep/trust/governance").json()
    assert len(g["bodies"]) == len(qt.GOVERNANCE) and {b["status"] for b in g["bodies"]} == {qt.PROPOSED}, g
    assert sum(1 for b in g["bodies"] if b["kind"] == "division") == 8, g
    assert all(set(b) == set(qt.GOVERNANCE_FIELDS) | {"status", "established_on"} for b in g["bodies"]), g
    assert qt.main(["established", "waqf_board", "2999-01-01"]) == 1
    assert qt.main(["established", "waqf_board", "2026-12-01"]) == 0
    assert qt.main(["established", "waqf_board", "2026-12-02"]) == 1
    g = qt.governance()
    est = [b for b in g["bodies"] if b["status"] == qt.ESTABLISHED]
    assert [b["body_id"] for b in est] == ["waqf_board"] and est[0]["established_on"] == "2026-12-01", est
    src = (ROOT / "agentic_core/economy/qep_trust.py").read_text(encoding="utf-8")
    routes = [n for n in ast.walk(ast.parse(src)) if isinstance(n, ast.AsyncFunctionDef)]
    assert routes and not [n.name for n in routes if "record_dated" in ast.unparse(n)], (
        "G1: a route reaches the Owner's dated record")
    #  G2
    from agentic_core.economy import owner_payments as op
    assert op.REAL_MONEY_ENABLED is False
    before = qt.ledger_path().read_bytes() if qt.ledger_path().exists() else None
    r = client.post("/api/v1/qep/trust/real-gift", json={"purpose": "zakat", "amount_minor": 1000, "currency": "GBP"})
    assert r.status_code == 423 and "REAL_MONEY_ENABLED is False" in r.text, r.text[:300]
    monkeypatch.setattr(op, "REAL_MONEY_ENABLED", True)
    r = client.post("/api/v1/qep/trust/real-gift", json={"purpose": "zakat", "amount_minor": 1000, "currency": "GBP"})
    assert r.status_code == 423 and "H25" in r.text, r.text[:300]
    from agentic_core import holds
    monkeypatch.setattr(holds, "released", lambda h: True)
    r = client.post("/api/v1/qep/trust/real-gift", json={"purpose": "zakat", "amount_minor": 1000, "currency": "GBP"})
    assert r.status_code == 423 and "No payment provider" in r.text, r.text[:300]
    assert (qt.ledger_path().read_bytes() if qt.ledger_path().exists() else None) == before, "G2: the rail posted"
    tree = ast.parse(src)
    mods = {(n.module or "").split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)} | \
        {a.name.split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
    assert not mods & {"stri" + "pe", "httpx", "requests", "urllib", "socket", "http", "aiohttp"}, mods
    rail = next(n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name == "real_money_gift")
    assert "_post(" not in ast.unparse(rail) and "atomic_write_json" not in ast.unparse(rail), "G2: the rail writes"
    #  G3 the census of the words
    pages = [ROOT / "apps/workstation-superapp/src/components" / f for f in
             ("QepBooks.tsx", "QepGovernance.tsx", "QepDonorStatement.tsx")]
    texts = {"qep_trust.py strings": " ".join(n.value for n in ast.walk(tree) if isinstance(n, ast.Constant)
                                              and isinstance(n.value, str) and n.value is not None
                                              and "(?i)" not in n.value),
             **{p.name: p.read_text(encoding="utf-8") for p in pages if p.exists()},
             "published": json.dumps(qt.published()), "governance": json.dumps(qt.governance())}
    assert {"QepBooks.tsx", "QepGovernance.tsx"} <= set(texts), sorted(texts)
    for k, t in texts.items():
        m = qt.CLAIM_WORDS.search(t)
        assert m is None, ("G3: a registered status is claimed", k, m and m.group(0))
    for planted in ("QEP is a registered charity", "charity number 123", "Gift Aid", "registration number 9"):
        assert qt.CLAIM_WORDS.search(planted), planted
    #  G4
    reg = {r["id"]: r for r in json.loads((ROOT / "docs/HOLDS_REGISTER.json").read_text(encoding="utf-8"))["holds"]}
    for h in ("H18", "H20"):
        assert reg[h]["built"] is True and reg[h]["site"]["file"] == "agentic_core/economy/qep_trust.py", reg[h]
        assert reg[h]["site"]["check"] in src, (h, reg[h]["site"]["check"])
    assert reg["H25"]["opens_for_review_accounts"] is False and reg["H25"]["released_on"] is None


# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
#  W1926 - an enterprise's customers
# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
def test_w1926_an_entitys_customers_requests_and_the_rating_its_customer_gave_never_inferred(client, monkeypatch,
                                                                                               tmp_path):
    """W1926 (P6.15). C1 a customer record is made-up only (made_up: true), with a field outside the list refused; C2
    a request opens in the queue and moves one step at a time; closing it makes no rating; the queue is the requests not
    closed, oldest first; C3 the rating is only what the customer gave: a whole score 1-5, its date (not after today)
    and how given, once, on an answered or closed request; a request not rated is counted not rated; C4 nothing in
    ratings.py or requests.py infers one: no model, gateway or text read writes a rating, and only ratings.give sets it."""
    monkeypatch.delenv("AUTH_ENABLED", raising=False)
    e = client.post("/api/v1/genesis/establish", json={"problem": "g56 a made-up bakery", "name": "G56 Bakery",
                                                       "ship_output": False})
    assert e.status_code == 200, e.text[:200]
    v = e.json()["vsb_id"]
    base = f"/api/v1/vsb/{v}/customers"
    #  C1
    assert client.post(base, json={"name": "a made-up customer"}).status_code == 422
    assert client.post(base, json={"name": "x", "made_up": True, "email": "x"}).status_code == 422
    c = client.post(base, json={"name": "a made-up customer", "note": "orders bread", "made_up": True})
    assert c.status_code == 200, c.text[:300]
    cid = c.json()["customer"]["customer_id"]
    #  C2
    rids = []
    for what in ("a late order", "a wrong loaf"):
        r = client.post(f"{base}/{cid}/requests", json={"what": what})
        assert r.status_code == 200, r.text[:300]
        rids.append(r.json()["request"]["request_id"])
    q = client.get(f"{base}/requests").json()
    assert [x["request_id"] for x in q["queue"]] == rids, q["queue"]
    mv = lambda rid, to: client.post(f"{base}/requests/{rid}/move", json={"to": to})  # noqa: E731
    assert mv(rids[0], "rated").status_code == 422 and mv(rids[1], "open").status_code == 409
    assert mv(rids[0], "answered").status_code == 200 and mv(rids[0], "closed").status_code == 200
    q = client.get(f"{base}/requests").json()
    assert [x["request_id"] for x in q["queue"]] == rids[1:], "C2: a closed request is in the queue"
    assert q["ratings"]["rated"] == 0 and q["ratings"]["not_rated"] == 1, ("C2: a rating appeared", q["ratings"])
    #  C3
    rate = lambda rid, **b: client.post(f"{base}/requests/{rid}/rating", json=b)  # noqa: E731
    good = {"score": 4, "given_on": "2026-12-01", "how_given": "in writing"}
    assert rate(rids[1], **good).status_code == 409, "C3: an open request was rated"
    for bad in ({**good, "score": 4.5}, {**good, "score": True}, {**good, "score": 6}, {**good, "given_on": "2999-01-01"},
                {**good, "how_given": "inferred"}, {**good, "sentiment": 0.9}):
        assert rate(rids[0], **bad).status_code == 422, bad
    r = rate(rids[0], **good, customer_words="good bread")
    assert r.status_code == 200 and r.json()["request"]["rating"]["score"] == 4, r.text[:300]
    assert rate(rids[0], **{**good, "score": 5}).status_code == 409, "C3: a rating was changed"
    s = client.get(base).json()["ratings"]
    assert s["given"]["4"] == 1 and s["rated"] == 1 and s["not_rated"] == 0 and "average" not in json.dumps(s), s
    #  C4
    for f in ("ratings.py", "requests.py", "records.py"):
        t = ast.parse((ROOT / "agentic_core/customers" / f).read_text(encoding="utf-8"))
        mods = {n.module or "" for n in ast.walk(t) if isinstance(n, ast.ImportFrom)} | \
            {a.name for n in ast.walk(t) if isinstance(n, ast.Import) for a in n.names}
        assert not [m for m in mods if m.startswith(("agentic_core.ai", "agentic_core.nlp", "agentic_core.cognitive"))], \
            (f, mods)
    setters = []
    for f in (ROOT / "agentic_core").rglob("*.py"):
        t = f.read_text(encoding="utf-8", errors="replace")
        if '"rating"]' not in t:
            continue
        for n in ast.walk(ast.parse(t)):
            if isinstance(n, ast.Assign) and any(isinstance(x, ast.Subscript) and isinstance(x.slice, ast.Constant)
                                                 and x.slice.value == "rating" for x in n.targets):
                setters.append(f.relative_to(ROOT).as_posix())
    assert setters == ["agentic_core/customers/ratings.py"], ("C4: a rating is set outside ratings.give", setters)


def test_w1926_a_second_entity_reads_none_of_the_firsts_customers(client, monkeypatch, tmp_path):
    """W1926 (P6.15 ACCEPT). I1 one owner's two entities: the first's customer and request ids, asked under the second,
    name nothing (404), and the second's listing holds none of the first's; I2 another person reads none of either
    (404) and writes nothing; I3 a file under one entity's name that names another entity is refused, not read; I4 no
    module but agentic_core/customers/records.py opens the customer store."""
    tag = uuid.uuid4().hex[:6]
    P, Q = f"g56o{tag}", f"g56q{tag}"
    H = _world(client, monkeypatch, tmp_path, plain=(P, Q))
    ids = []
    for n in ("A", "B"):
        e = client.post("/api/v1/genesis/establish", headers=H[P],
                        json={"problem": f"g56 entity {n}", "name": f"G56 {n} {tag}", "ship_output": False})
        assert e.status_code == 200, e.text[:200]
        ids.append(e.json()["vsb_id"])
    A, B = ids
    c = client.post(f"/api/v1/vsb/{A}/customers", headers=H[P], json={"name": "a made-up customer", "made_up": True})
    assert c.status_code == 200, c.text[:300]
    cid = c.json()["customer"]["customer_id"]
    rid = client.post(f"/api/v1/vsb/{A}/customers/{cid}/requests", headers=H[P],
                      json={"what": "a made-up request"}).json()["request"]["request_id"]
    #  I1
    assert client.post(f"/api/v1/vsb/{B}/customers/{cid}/requests", headers=H[P], json={"what": "x"}).status_code == 404
    assert client.post(f"/api/v1/vsb/{B}/customers/requests/{rid}/move", headers=H[P],
                       json={"to": "answered"}).status_code == 404
    lb = client.get(f"/api/v1/vsb/{B}/customers", headers=H[P]).json()
    assert lb["customers"] == [] and lb["queue"] == [] and cid not in json.dumps(lb), lb
    #  I2
    for path in (f"/api/v1/vsb/{A}/customers", f"/api/v1/vsb/{A}/customers/requests"):
        r = client.get(path, headers=H[Q])
        assert r.status_code == 404 and cid not in r.text, (path, r.status_code)
    assert client.post(f"/api/v1/vsb/{A}/customers", headers=H[Q], json={"name": "x", "made_up": True}).status_code == 404
    #  I3
    from agentic_core.customers import records as rc
    from agentic_core.config import StoreUnavailable
    pa = rc.path(A)
    rc.path(B).parent.mkdir(parents=True, exist_ok=True)
    rc.path(B).write_bytes(pa.read_bytes())
    with pytest.raises(StoreUnavailable):
        rc.read(B)
    rc.path(B).unlink()
    #  I4
    openers = []
    for f in (ROOT / "agentic_core").rglob("*.py"):
        t = f.read_text(encoding="utf-8", errors="replace")
        if re.search(r"data_path\(\s*[\"']customers[\"']", t):
            openers.append(f.relative_to(ROOT).as_posix())
    assert openers == ["agentic_core/customers/records.py"], openers


def test_w1921_a_gifts_answer_tells_the_giver_nothing_of_anyone_elses_gifts(client, monkeypatch, tmp_path):
    """Review 1 of G56 (W1921 clause 6). A giver who gives twice, with another person's gift between, reads nothing of
    that gift from the two answers: no balance and no figure but the giver's own amount is answered (a held balance
    would difference, as the published books say)."""
    qt = _trust(monkeypatch, tmp_path)
    tag = uuid.uuid4().hex[:6]
    a, b = f"g56a{tag}", f"g56b{tag}"
    H = _world(client, monkeypatch, tmp_path, review=(a, b))
    answers = []
    for who, amt in ((a, 0.01), (b, 7.77), (a, 0.01)):
        r = client.post(ZAKAT, headers=H[who], json={"vsb_id": qt.TRUST_ID, "amount_wst": amt})
        assert r.status_code == 200, r.text[:300]
        answers.append((who, amt, r.json()))

    def figures(x):
        if isinstance(x, bool):
            return []
        if isinstance(x, (int, float)):
            return [round(float(x), 2)]
        if isinstance(x, dict):
            return [f for v in x.values() for f in figures(v)]
        if isinstance(x, list):
            return [f for v in x for f in figures(v)]
        return []
    for who, amt, j in answers:
        assert figures(j) == [amt], ("a gift's answer holds a figure beyond the giver's own gift", who, j)
        assert "7.78" not in json.dumps(j) and "held_for_purpose_wst" not in j, j


# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
#  G56 - the registers
# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
def test_g56_the_stores_are_in_the_retention_register_and_the_erasure_journal_and_the_switches_stay_off(
        monkeypatch, tmp_path):
    """G56. R1 the four new stores have their retention entries (the customer store reached by W1716's drive, its
    fields named, kept with its entity; QEP's ledger erased by its row); R2 each erasure row is in the one hook table
    and takes the account's id out; R3 the retention drive writes an entity's customers (W1717's drill reaches them); R4
    the five switches are set nowhere in this round's files; R5 QEP's ledger is a religious store."""
    from agentic_core import retention
    from agentic_core.auth import erase_person
    reg = {e["store"]: e for e in retention.load_register()["stores"]}
    c = reg["computed:agentic_core/customers/records.py:path"]
    assert c["reached"] and c["kept"] and "$.requests.*.rating.customer_words" in c["fields"], c
    assert reg["qep_trust/ledger.json"]["erasure"]["key"] == "the account's id", reg["qep_trust/ledger.json"]
    assert "customers" in reg and "qep_trust/governance.json" in reg
    assert retention.is_religious(reg["qep_trust/ledger.json"]) and retention.religious_not_reached() == []
    #  R2
    assert erase_person.HOOKS["qep_trust"][2] == "agentic_core.economy.qep_trust:erase_hook"
    assert erase_person.HOOKS["customers"][2] == "agentic_core.customers.records:erase_hook"
    from agentic_core.customers import records as rc
    monkeypatch.setattr(rc, "data_path", lambda *p: tmp_path.joinpath(*p))
    v = f"vsb-g56{uuid.uuid4().hex[:6]}"
    rec = rc.add(v, {"name": "a made-up customer", "made_up": True}, "id-g56-gone")
    assert rc.erase_hook("g56-gone", {"user_id": "id-g56-gone"}) == 1
    assert rc.read(v)["customers"][rec["customer_id"]]["recorded_by"] == rc.ERASED
    #  R3
    drive = (ROOT / "integration_tests/retention_drive.py").read_text(encoding="utf-8")
    assert "/customers/requests/{rid}/rating" in drive and '"made_up": True' in drive
    #  R4
    files = ["agentic_core/economy/qep_trust.py", "agentic_core/customers/records.py", "agentic_core/customers/api.py",
             "agentic_core/customers/requests.py", "agentic_core/customers/ratings.py"]
    pat = re.compile(r"(?i)\b(AUTH_ENABLED|SELF_SERVE_SIGNUP\w*|AI_ALLOW_EXTERNAL|REAL_MONEY_ENABLED|"
                     r"SOLE_TRADER_PACK_ENABLED)\b\s*=\s*(True|['\"]?true)")
    for f in files:
        assert not pat.search((ROOT / f).read_text(encoding="utf-8")), f
    from agentic_core.economy import owner_payments as op
    assert op.REAL_MONEY_ENABLED is False
    #  R5
    assert "agentic_core/economy/qep_trust.py" in retention.RELIGIOUS_WRITERS
