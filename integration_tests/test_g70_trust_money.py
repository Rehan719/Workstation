"""G70 (merged round "QEP 2: the trust's money rows, and the learner, teacher and child pages left undrawn"): the server
side. FU-2919 (a contributor's expression of interest by invitation, H20), FU-2920 (a new gift to an entity of QEP's
form redirected into QEP's trust), FU-2921 (approved, purpose-named grants and charges posted in both books), FU-2923
(measured impact, aggregate only) and FU-2933's read side (the scholar-approved ruling phrases at their versioned key).
Made-up accounts and stores in each test's own folder; sign-in on in this process only (monkeypatch). Virtual WST only:
REAL_MONEY_ENABLED and SOLE_TRADER_PACK_ENABLED are never set; nothing is approved by a machine, released or deleted."""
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
PW = "g70 a made-up password"
ZAKAT, SPONSOR = "/api/v1/qep/contribute/zakat", "/api/v1/qep/contribute/sponsor-a-student"
T = "/api/v1/qep/trust"
M = "/api/v1/qep/trust/movements"


def _trust(monkeypatch, tmp_path):
    from agentic_core.economy import ledger as lg
    from agentic_core.economy import qep_trust as qt
    monkeypatch.setattr(qt, "ledger_path", lambda: tmp_path / "qep_trust_ledger.json")
    monkeypatch.setattr(qt, "governance_path", lambda: tmp_path / "qep_trust_governance.json")
    monkeypatch.setattr(qt, "interest_path", lambda: tmp_path / "qep_trust_interest.json")
    monkeypatch.setattr(lg, "_STORE", tmp_path / "economy")
    (tmp_path / "economy").mkdir(exist_ok=True)
    return qt


def _world(client, monkeypatch, tmp_path, review=(), plain=(), child=(), admin=False):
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
    base = {"role": "user", "hashed_password": h, "api_keys": [], "created_at": "2026-12-20T00:00:00Z"}
    users = {}
    for n in review:
        users[n] = {"username": n, "user_id": f"id-{n}", **base, "account_kind": "owner-review",
                    "review_made_by": core.REVIEW_MADE_BY, "review_mode": "adult"}
    for n in plain:
        users[n] = {"username": n, "user_id": f"id-{n}", **base}
    for n in child:
        users[n] = {"username": n, "user_id": f"id-{n}", **base, "account_kind": "owner-review",
                    "review_made_by": core.REVIEW_MADE_BY, "review_mode": "child"}
    if admin:
        users["admin"] = {"username": "admin", "user_id": f"g70-admin-{uuid.uuid4().hex[:6]}", **base, "role": "admin",
                          "password_source": "owner-set"}
    store.write_text(json.dumps(users), encoding="utf-8")
    H = {}
    for n in users:
        if n in child:
            continue
        r = client.post("/api/v1/auth/token", data={"username": n, "password": PW})
        assert r.status_code == 200, (n, r.text[:300])
        H[n] = {"Authorization": f"Bearer {r.json()['access_token']}"}
    return H


def _calls(name):
    out = []
    for f in (ROOT / "agentic_core").rglob("*.py"):
        t = f.read_text(encoding="utf-8", errors="replace")
        if name not in t:
            continue
        for n in ast.walk(ast.parse(t)):
            if isinstance(n, ast.Call) and getattr(n.func, "attr", getattr(n.func, "id", None)) == name:
                out.append(f.relative_to(ROOT).as_posix())
    return sorted(out)


# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
#  FU-2920 - a new gift to an entity of QEP's form is redirected into QEP's trust
# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
def test_fu2920_a_gift_to_an_entity_of_qeps_form_is_booked_in_qeps_trust_and_never_in_the_entitys_books(
        client, monkeypatch, tmp_path):
    """R1 a gift through each channel to an entity of form qep_waqf_trust is booked in QEP's own ledger, to the channel's
    purpose, with the entity's id as redirected_from; R2 the entity's Workstation books do not move (no qep_ posting, its
    balances as they were) and no donor reference is kept; R3 another form is still refused 422, nothing written; R4 the
    redirected gift is held (H18) for a plain account, 423, before anything is kept."""
    qt = _trust(monkeypatch, tmp_path)
    from agentic_core.economy import ledger as lg
    monkeypatch.delenv("AUTH_ENABLED", raising=False)
    q = client.post("/api/v1/genesis/establish", json={"problem": "g70 QEP form", "name": "G70 QEP form",
                                                       "domain": "religion", "entity_type": "qep_waqf_trust"})
    assert q.status_code == 200, q.text[:200]
    vid = q.json()["vsb_id"]
    before = lg.VirtualLedger(vid).chart_balances()
    for path, amt, purpose in ((ZAKAT, 7.0, "zakat"), (SPONSOR, 3.0, "sponsor_a_student")):
        r = client.post(path, json={"vsb_id": vid, "amount_wst": amt, "donor_ref": "a made-up donor's name"})
        assert r.status_code == 200, (path, r.text[:300])
        j = r.json()
        assert j["trust_id"] == qt.TRUST_ID and j["purpose"] == purpose and j["redirected_from"] == vid, j
        assert j["donor_ref_kept"] is False and "made-up donor" not in json.dumps(j), j
    doc = qt._read()
    assert [(g["purpose"], g["amount_wst"], g.get("redirected_from")) for g in doc["gifts"]] == [
        ("zakat", 7.0, vid), ("sponsor_a_student", 3.0, vid)], doc["gifts"]
    assert "made-up donor" not in qt.ledger_path().read_text(encoding="utf-8")
    #  R2
    after = lg.VirtualLedger(vid)
    assert after.chart_balances() == before, ("R2: the entity's Workstation books moved", before, after.chart_balances())
    assert not [p for p in after._data.get("postings", []) if str(p.get("source", "")).startswith("qep_")], (
        "R2: a gift was posted in the entity's books")
    #  R3
    other = client.post("/api/v1/genesis/establish", json={"problem": "g70 a bee service", "name": "G70 Bees",
                                                           "domain": "science"}).json()["vsb_id"]
    snap = qt.ledger_path().read_bytes()
    r = client.post(ZAKAT, json={"vsb_id": other, "amount_wst": 1.0})
    assert r.status_code == 422 and "not a QEP entity" in r.text, r.text[:300]
    assert qt.ledger_path().read_bytes() == snap
    #  R4
    tag = uuid.uuid4().hex[:6]
    H = _world(client, monkeypatch, tmp_path, plain=(f"g70p{tag}",))
    r = client.post(ZAKAT, headers=H[f"g70p{tag}"], json={"vsb_id": vid, "amount_wst": 1.0})
    assert r.status_code == 423, r.text[:300]
    assert qt.ledger_path().read_bytes() == snap, "R4: a held gift was kept"


# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
#  FU-2921 - approved, purpose-named grants and charges, posted in both books
# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
def test_fu2921_a_grant_and_a_charge_move_only_on_a_persons_approval_and_are_posted_in_both_books(
        client, monkeypatch, tmp_path):
    """M1 a proposal moves nothing in either book; M2 an approved grant posts Dr held / Cr granted in QEP's ledger and Dr
    qep_trust_grant / Cr cash in the host books, each naming the other's posting; an approved charge the reverse, a spend
    of its purpose; M3 a charge above what the purpose holds is refused and neither book moves; a decision stands; M4
    the host accounts and sources are refused in an entity's ledger, and the host books refuse any other source; QEP's
    ledger still refuses a Workstation account; M5 with sign-in on, only the administrator proposes, approves or reads;
    a machine's principal is refused; M6 nothing in the tree calls approve but its route; M7 the published books show
    the movements apart from the givers' cells, whole, and the trial balance balances."""
    qt = _trust(monkeypatch, tmp_path)
    from agentic_core.economy import ledger as lg
    from agentic_core.economy import qep_movements as qm
    monkeypatch.delenv("AUTH_ENABLED", raising=False)
    assert client.post(ZAKAT, json={"vsb_id": qt.TRUST_ID, "amount_wst": 20.0}).status_code == 200
    host = tmp_path / "economy" / f"{lg.QEP_HOST_ID}_ledger.json"
    #  M1
    before = qt._read()["accounts"]
    g = client.post(M, json={"kind": "grant", "purpose": "sponsor_a_student", "amount_wst": 50.0,
                             "what_for": "learners' places this term"})
    assert g.status_code == 200 and g.json()["movement"]["state"] == "proposed", g.text[:300]
    assert qt._read()["accounts"] == before and not host.exists(), "M1: a proposal moved money"
    #  CHANGED ON PURPOSE (merged round G82, FU-2983): a grant draws on what the host books hold, so with nothing in them
    #  it is refused with neither book moved, and the Owner funds them from a stated source first
    r = client.post(f"{M}/{g.json()['movement']['movement_id']}/approve")
    assert r.status_code == 409 and "virtual cash" in r.text and qt._read()["accounts"] == before and not host.exists()
    f = client.post(f"{M}/host-funding", json={"source": "owner_virtual_endowment", "amount_wst": 60.0,
                                               "confirm_amount_wst": 60.0})
    assert f.status_code == 200 and f.json()["funding"]["cash_wst"] == 60.0, f.text[:300]
    #  M2 grant
    a = client.post(f"{M}/{g.json()['movement']['movement_id']}/approve")
    assert a.status_code == 200, a.text[:300]
    mv = a.json()["movement"]
    doc = qt._read()
    assert doc["accounts"]["held:sponsor_a_student"] == 50.0 and doc["accounts"]["granted:sponsor_a_student"] == 50.0
    tp = next(p for p in doc["postings"] if p["posting_id"] == mv["trust_posting_id"])
    assert tp["source"] == "trust_grant" and tp["ref"] == mv["host_posting_id"], tp
    hb = lg.VirtualLedger(lg.QEP_HOST_ID)
    hp = next(p for p in hb._data["postings"] if p["posting_id"] == mv["host_posting_id"])
    assert (hp["debit"], hp["credit"], hp["amount"], hp["source"]) == ("qep_trust_grant", "cash", 50.0,
                                                                       "host_grant_to_qep"), hp
    assert mv["movement_id"] in hp["memo"] and mv["trust_posting_id"] in hp["memo"], hp["memo"]
    #  M2 charge
    c = client.post(M, json={"kind": "charge", "purpose": "zakat", "amount_wst": 4.0, "what_for": "hosting"}).json()
    c = client.post(f"{M}/{c['movement']['movement_id']}/approve").json()["movement"]
    doc = qt._read()
    assert doc["accounts"]["held:zakat"] == 16.0 and doc["accounts"]["charged:zakat"] == 4.0, doc["accounts"]
    hp = next(p for p in lg.VirtualLedger(lg.QEP_HOST_ID)._data["postings"] if p["posting_id"] == c["host_posting_id"])
    assert (hp["debit"], hp["credit"], hp["source"]) == ("cash", "qep_trust_charge", "host_charge_from_qep"), hp
    #  M3
    big = client.post(M, json={"kind": "charge", "purpose": "zakat", "amount_wst": 99.0, "what_for": "x"}).json()
    snap_t, snap_h = qt.ledger_path().read_bytes(), host.read_bytes()
    r = client.post(f"{M}/{big['movement']['movement_id']}/approve")
    assert r.status_code == 409 and "less than" in r.text, r.text[:300]
    assert qt.ledger_path().read_bytes() == snap_t and host.read_bytes() == snap_h, "M3: a refused charge moved a book"
    assert client.post(f"{M}/{c['movement_id']}/approve").status_code == 409
    d = client.post(f"{M}/{big['movement']['movement_id']}/decline")
    assert d.status_code == 200 and d.json()["movement"]["state"] == "declined"
    assert client.post(f"{M}/{big['movement']['movement_id']}/approve").status_code == 409
    #  M4
    other = lg.VirtualLedger(f"vsb-g70{uuid.uuid4().hex[:6]}")
    for dr, cr, src in (("qep_trust_grant", "cash", "host_grant_to_qep"), ("cash", "revenue", "host_charge_from_qep"),
                        ("cash", "qep_trust_charge", None)):
        with pytest.raises(lg.PostingRefused):
            other.post(dr, cr, 1.0, source=src)
    with pytest.raises(lg.PostingRefused):
        lg.VirtualLedger(lg.QEP_HOST_ID).post("cash", "revenue", 1.0, source="cycle_intake")
    with pytest.raises(qt.TrustRefused):
        qt._post(qt._read(), "held:zakat", "qep_trust_grant", 1.0, "trust_grant")
    #  M7
    monkeypatch.setattr(qt, "_today", lambda: "2099-01-01")
    pub = qt.published()
    mo = pub["months"][-1]
    assert mo["grants_in"]["by_purpose"]["sponsor_a_student"] == {"amount_wst": 50.0}, mo
    assert mo["charges_out"]["by_purpose"]["zakat"] == {"amount_wst": 4.0}, mo
    assert mo["income"]["by_purpose"]["sponsor_a_student"] in ({"withheld": True}, {"amount_wst": 0.0, "count": 0}), (
        "M7: a grant was counted as a giver's gift", mo["income"])
    assert client.get(f"{T}/ledger").json()["trial_balance"]["balanced"] is True
    #  M5
    tag = uuid.uuid4().hex[:6]
    rv, pl = f"g70r{tag}", f"g70p{tag}"
    H = _world(client, monkeypatch, tmp_path, review=(rv,), plain=(pl,), admin=True)
    for who in (rv, pl):
        for meth, path, body in (("post", M, {"kind": "grant", "purpose": "zakat", "amount_wst": 1.0, "what_for": "x"}),
                                 ("post", f"{M}/{c['movement_id']}/approve", None), ("get", M, None)):
            r = getattr(client, meth)(path, headers=H[who], **({"json": body} if body else {}))
            assert r.status_code in (403, 423), (who, path, r.status_code, r.text[:200])
    with pytest.raises(qt.TrustRefused):
        qt.person_of({"username": "biobus", "user_id": "biobus-id", "role": "admin"}, admin=True)
    ok = client.get(M, headers=H["admin"])
    assert ok.status_code == 200 and ok.json()["host_books"] == lg.QEP_HOST_ID, ok.text[:300]
    #  M6
    importers = []
    for f in (ROOT / "agentic_core").rglob("*.py"):
        t = f.read_text(encoding="utf-8", errors="replace")
        if "qep_movements" not in t:
            continue
        for n in ast.walk(ast.parse(t)):
            if (isinstance(n, ast.ImportFrom) and (n.module == "agentic_core.economy.qep_movements" or (
                    n.module == "agentic_core.economy" and any(a.name == "qep_movements" for a in n.names)))):
                importers.append(f.relative_to(ROOT).as_posix())
    assert importers == ["agentic_core/app_mvp.py"], ("M6: approve is reachable outside its route", importers)
    src = (ROOT / "agentic_core/economy/qep_movements.py").read_text(encoding="utf-8")
    tree = ast.parse(src)
    callers = [fn.name for fn in ast.walk(tree) if isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef))
               and any(isinstance(n, ast.Call) and getattr(n.func, "id", None) == "approve" for n in ast.walk(fn))]
    assert callers == ["movements_approve"], callers
    fn = next(n for n in ast.walk(tree) if isinstance(n, ast.AsyncFunctionDef) and n.name == "movements_approve")
    assert "person_of(user, admin=True)" in ast.unparse(fn)
    #  QEP's trust module still imports neither the Workstation's ledger nor the fund (G56's B5)
    tq = ast.parse((ROOT / "agentic_core/economy/qep_trust.py").read_text(encoding="utf-8"))
    mods = {n.module for n in ast.walk(tq) if isinstance(n, ast.ImportFrom)}
    assert not mods & {"agentic_core.economy.ledger", "agentic_core.api.capital_fund"}, mods


# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
#  FU-2919 - a contributor's expression of interest, by invitation (H20)
# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
def test_fu2919_an_expression_of_interest_is_by_the_owners_invitation_kept_for_the_owner_and_erasable(
        client, monkeypatch, tmp_path):
    """I1 an invitation is made by the Owner's command alone (no route makes one); a child's account is never invited;
    I2 the invited adult sees their own invitation and writes their words; another account is answered as for no
    invitation and sees none; I3 the Owner reads every invitation's words, no one else does; I4 the invited adult erases
    their words, and the account's erasure takes the invitation out whole; I5 held (H20) for a plain account."""
    qt = _trust(monkeypatch, tmp_path)
    tag = uuid.uuid4().hex[:6]
    rv, rv2, ch, pl = f"g70a{tag}", f"g70b{tag}", f"g70c{tag}", f"g70p{tag}"
    H = _world(client, monkeypatch, tmp_path, review=(rv, rv2), child=(ch,), plain=(pl,), admin=True)
    #  I1
    assert qt.main(["invite", rv, "tier_6"]) == 0
    with pytest.raises(qt.TrustRefused):
        qt.invite(ch, "tier_6")
    with pytest.raises(qt.TrustRefused):
        qt.invite(rv, "waqf_board")
    assert not [r for r in client.app.routes if "/qep/" in getattr(r, "path", "") and "invite" in r.path
                and "POST" in getattr(r, "methods", ())
                and "{invite_id}" not in r.path], "I1: a route makes an invitation"
    #  I2
    mine = client.get(f"{T}/interest", headers=H[rv])
    assert mine.status_code == 200, mine.text[:300]
    inv = mine.json()["invitations"]
    assert [i["tier"] for i in inv] == ["tier_6"] and "Owner only" in mine.json()["said"], mine.json()
    iid = inv[0]["invite_id"]
    w = client.post(f"{T}/interest/{iid}", headers=H[rv], json={"words": "I could help with outreach."})
    assert w.status_code == 200 and w.json()["invitation"]["words"] == "I could help with outreach.", w.text[:300]
    assert client.get(f"{T}/interest", headers=H[rv2]).json()["invitations"] == []
    r = client.post(f"{T}/interest/{iid}", headers=H[rv2], json={"words": "not mine"})
    assert r.status_code == 404, r.text[:200]
    #  I3
    assert client.get(f"{T}/interest/all", headers=H[rv]).status_code == 403
    allv = client.get(f"{T}/interest/all", headers=H["admin"])
    assert allv.status_code == 200 and allv.json()["invitations"][0]["words"] == "I could help with outreach."
    #  I4
    e = client.post(f"{T}/interest/{iid}", headers=H[rv], json={"words": None})
    assert e.status_code == 200 and e.json()["invitation"]["words"] is None
    assert "outreach" not in qt.interest_path().read_text(encoding="utf-8"), "I4: erased words are kept"
    assert qt.erase_interest_hook(rv, {"user_id": f"id-{rv}"}) == 1
    assert f"id-{rv}" not in qt.interest_path().read_text(encoding="utf-8")
    from agentic_core.auth import erase_person
    assert erase_person.HOOKS["qep_trust/interest.json"][2] == "agentic_core.economy.qep_trust:erase_interest_hook"
    #  I5
    assert client.get(f"{T}/interest", headers=H[pl]).status_code == 423


# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
#  FU-2923 - measured impact, aggregate only
# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
def _hifz(d, name, days, **mark):
    d.mkdir(parents=True, exist_ok=True)
    (d / f"{name}.json").write_text(json.dumps({"uid": name, "sessions": [{"reviewed_at": f"{x}T10:00:00Z"}
                                                                          for x in days], **mark}), encoding="utf-8")


def test_fu2923_impact_is_measured_from_learners_records_aggregate_only_and_names_no_learner(
        client, monkeypatch, tmp_path):
    """P1 learners active and courses completed are counted from the learners' own records, closed months only; P2 a
    figure stands on at least MIN_COUNT learners or is withheld; P3 review and demonstration records are left out; P4 no
    learner's key reaches the published books; the figures are labelled measured; P5 none measured says so."""
    qt = _trust(monkeypatch, tmp_path)
    root = tmp_path / "data"
    monkeypatch.setattr(qt, "_learner_dirs", lambda: {"hifz": root / "hifz_progress",
                                                      "lessons": root / "qep_lesson_completions"})
    assert qt.published(today="2026-12-20")["impact"]["months"] == []
    assert "No impact figure" in qt.published(today="2026-12-20")["impact_said"]
    h, c = root / "hifz_progress", root / "qep_lesson_completions"
    for i in range(6):
        _hifz(h, f"g70-planted-learner-{i}", ["2026-11-03", "2026-11-04"])
    for i in range(3):
        _hifz(h, f"g70-planted-few-{i}", ["2026-10-03"])
    _hifz(h, "g70-planted-review", ["2026-11-05"], review_account="owner-review")
    _hifz(h, "g70-planted-demo", ["2026-11-05"], demo=True)
    _hifz(h, "g70-planted-now", ["2026-12-05"])
    c.mkdir(parents=True)
    for i in range(5):
        (c / f"g70-planted-learner-{i}.json").write_text(json.dumps({"facts": [], "records": [
            {"course": "t1", "recorded_at": "2026-11-20T00:00:00"}]}), encoding="utf-8")
    out = qt.published(today="2026-12-20")
    months = {m["month"]: m for m in out["impact"]["months"]}
    assert sorted(months) == ["2026-10", "2026-11"], ("P1: an open month was measured", sorted(months))
    assert months["2026-11"]["learners_active"] == {"count": 6, "measured": True}, months["2026-11"]
    assert months["2026-11"]["courses_completed"] == {"count": 5, "measured": True}, months["2026-11"]
    assert months["2026-10"]["learners_active"] == {"withheld": True}, ("P2", months["2026-10"])
    text = json.dumps(out)
    assert "planted" not in text, "P4: a learner's key reached the books"
    assert out["impact"]["label"] == "measured" and "Measured" in out["impact_said"]


# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
#  FU-2933's read side - the scholar-approved ruling phrases at their versioned key
# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
def test_fu2933_a_ruling_phrase_a_scholar_approved_is_read_from_its_versioned_key_and_the_fixed_list_stands(
        monkeypatch, tmp_path):
    """S1 with no approved list the fixed list alone applies; S2 a phrase of the list a rostered scholar approved at
    board-ruling-phrases:v1 is routed to Ask a Scholar; S3 a list whose text changed after its approval is not read;
    S4 an empty roster reads no list; the fixed list's words are refused throughout."""
    from agentic_core.api import scholar_review as sr
    from agentic_core.religious_domain.community import boards as bo
    from agentic_core.religious_domain.community import Refusal
    monkeypatch.setattr(sr, "_review_path", lambda: tmp_path / "scholar_review.json")
    monkeypatch.setattr(sr, "_roster_path", lambda: tmp_path / "scholar_roster.json")
    phrase = "may i do this during the fast"
    bo._ruling("a made-up question about may i do this during the fast")          # S1: not refused
    with pytest.raises(Refusal):
        bo._ruling("Is it halal?")
    body = f"{phrase}\nwould it be wrong"
    (tmp_path / "scholar_roster.json").write_text(json.dumps({"g70-s": {"name": "A made-up scholar"}}), "utf-8")
    #  G81 (FU-2154), CHANGED ON PURPOSE: an approval carries the fingerprint of the text the scholar was shown, as
    #  decide() now records it; one without it is withheld (APPROVED_UNSEEN)
    rec = {"state": sr.APPROVED, "body": body, "body_hash": sr.body_hash(body), "reviewer_id": "g70-s",
           "reviewed_at": "2026-12-20T00:00:00Z", "seen_hash": sr.body_hash(body)}
    (tmp_path / "scholar_review.json").write_text(json.dumps({bo.RULING_LIST_KEY: rec}), "utf-8")
    assert bo.RULING_LIST_KEY == "board-ruling-phrases:v1"
    with pytest.raises(Refusal) as e:
        bo._ruling("Hello all", f"A made-up question: {phrase.upper()}?")          # S2
    assert e.value.status == 409 and "Ask a Scholar" in str(e.value)
    bo._ruling("the fasting timetable")                                            # a phrase, not a word inside one
    (tmp_path / "scholar_review.json").write_text(json.dumps({bo.RULING_LIST_KEY: {**rec, "body": body + "\nx y"}}),
                                                  "utf-8")
    bo._ruling(f"{phrase}")                                                        # S3: changed text not read
    (tmp_path / "scholar_review.json").write_text(json.dumps({bo.RULING_LIST_KEY: rec}), "utf-8")
    (tmp_path / "scholar_roster.json").write_text("{}", "utf-8")
    bo._ruling(f"{phrase}")                                                        # S4
    with pytest.raises(Refusal):
        bo._ruling("I need a fatwa")


def test_g70_the_switches_stay_off_and_the_new_stores_are_registered():
    """G1 the five switches are set nowhere in this round's files and REAL_MONEY_ENABLED is False; G2 the interest store
    has its retention entry and erasure row; G3 the new route kinds are in the census; G4 qep_movements.py is a
    protected path."""
    files = ["agentic_core/economy/qep_trust.py", "agentic_core/economy/qep_movements.py",
             "agentic_core/economy/ledger.py", "agentic_core/religious_domain/community/boards.py"]
    pat = re.compile(r"(?i)\b(AUTH_ENABLED|SELF_SERVE_SIGNUP\w*|AI_ALLOW_EXTERNAL|REAL_MONEY_ENABLED|"
                     r"SOLE_TRADER_PACK_ENABLED)\b\s*=\s*(True|['\"]?true)")
    for f in files:
        assert not pat.search((ROOT / f).read_text(encoding="utf-8")), f
    from agentic_core.economy import owner_payments as op
    assert op.REAL_MONEY_ENABLED is False
    from agentic_core import retention
    reg = {e["store"]: e for e in retention.load_register()["stores"]}
    assert reg["qep_trust/interest.json"]["erasure"]["key"] == "the account's id"
    from agentic_core import route_inventory as ri
    assert "invite_id" in ri.KINDS and "movement_id" in ri.KINDS
    prot = json.loads((ROOT / "docs/PROTECTED_PATHS.json").read_text(encoding="utf-8"))
    globs = {p["glob"] for p in prot["paths"]} if "paths" in prot else {p["glob"] for v in prot.values()
                                                                        if isinstance(v, list) for p in v
                                                                        if isinstance(p, dict) and "glob" in p}
    assert "agentic_core/economy/qep_movements.py" in globs
