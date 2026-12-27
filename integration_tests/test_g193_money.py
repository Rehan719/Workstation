"""G193, the money half (W3545): a wrong entry in each other book is answered by one opposite entry (FU-3554), a permission is read
again inside the lock that ends it (FU-3580), and the five deletes that had no id survive a restore (FU-3640). Made-up accounts,
entities and WST; sign-in is on by monkeypatch in this process only."""
from __future__ import annotations

import ast
import asyncio
import json
import pathlib
import sys
import uuid

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "integration_tests"))

from test_g164_owner_rulings import g60_client, move  # noqa: E402,F401
from test_g180_review1 import _open_now, right  # noqa: E402,F401
from test_g193_records import _back, journal  # noqa: E402,F401
from test_mvp_spine import _w1803_accounts, client  # noqa: E402,F401

WHY = {"reason": "made up: entered twice"}


# ── FU-3554 ───────────────────────────────────────────────────────────────────────────────────────────────────────────
@pytest.fixture()
def biz(client, monkeypatch):  # noqa: F811
    """A made-up entity of `own`'s, and ways to read its books and to ask, approve and make a reversal."""
    from types import SimpleNamespace
    from agentic_core.api import vsb as V
    from agentic_core.economy import owner_payments as OP, revenue as RV, ventures as VN
    from agentic_core.economy.ledger import VirtualLedger
    tag = uuid.uuid4().hex[:6]
    N, H = _w1803_accounts(client, monkeypatch, tag)
    v = f"vsb-g193-{tag}"
    V._save_vsb({"vsb_id": v, "name": f"G193 made-up {tag}", "owner_id": N["own"]})

    #  the account is a registered entity's: a simulation's share is never paid (the Owner's ruling)
    accrue = OP.accrue
    monkeypatch.setattr(OP, "accrue", lambda *a, **k: accrue(*a, **{**k, "simulated": False}))

    def ask(book, eid, status=200, who="own", vid=v):
        r = client.post(f"/api/v1/economy/{vid}/books/{book}/{eid}/reverse", headers=H[who], json=WHY)
        assert r.status_code == status, (book, eid, r.status_code, r.text[:400])
        return r.json()

    def approve(cid, word="approved"):
        r = client.post(f"/api/v1/cca/{cid}/review", headers=H["adm"], json={
            "override_decision": word, "admin_decision_for_critical": True, "reviewer_notes": "made up"})
        assert r.status_code == 200, r.text[:300]

    def held(book, eid, **k):
        h = ask(book, eid, **k)
        assert h["state"] == "held" and not h["posted"] and ask(book, eid, **k)["cca_id"] == h["cca_id"], h
        return h["cca_id"]

    def whole(book, eid, **k):
        """Held, approved by an administrator, made once, and refused the second time."""
        cid = held(book, eid, **k)
        approve(cid)
        done = ask(book, eid, **k)
        assert done["state"] == "reversed" and done["posted"] and done["cca_id"] == cid, done
        assert "already reversed" in ask(book, eid, 409, **k)["detail"]
        return done

    def books(vid=v, who="own"):
        r = client.get(f"/api/v1/economy/{vid}/books/entries", headers=H[who])
        assert r.status_code == 200, r.text[:300]
        return r.json()

    def row(book, eid):
        return next(e for e in books()["entries"] if (e["book"], e["entry_id"]) == (book, eid))
    return SimpleNamespace(c=client, mp=monkeypatch, N=N, H=H, v=v, ask=ask, approve=approve, held=held, whole=whole, books=books,
                           row=row, OP=OP, RV=RV, VN=VN, led=lambda: VirtualLedger(v))


def test_g193_a_payout_is_reversed_once_after_an_administrators_decision(biz):
    b = biz
    b.OP.accrue(b.v, 40.0, b.N["own"])
    b.OP.payout(b.v, 15.0, requested_by=b.N["own"], cca_id="cca-made-up")
    paid = next(e for e in b.OP._read()[b.v]["entries"] if e["type"] == "payout_virtual")
    assert b.row("payout", paid["id"])["reversible"] is True
    #  a second person, a reviewer, and an id or a book that is none
    b.ask("payout", paid["id"], 404, who="two")
    b.ask("payout", paid["id"], 403, who="rv")
    assert b.c.get(f"/api/v1/economy/{b.v}/books/entries", headers=b.H["two"]).status_code == 404
    b.ask("payout", "no-such", 404)
    b.ask("rent", paid["id"], 404)
    #  a refusal stands for good, and nothing moves
    b.OP.payout(b.v, 5.0, requested_by=b.N["own"], cca_id="cca-made-up")
    other = next(e for e in b.OP._read()[b.v]["entries"] if e["type"] == "payout_virtual" and e["amount_wst"] == 5.0)
    b.approve(b.held("payout", other["id"]), "rejected")
    assert b.ask("payout", other["id"])["state"] == "rejected" and b.OP._read()[b.v]["paid_out"] == 20.0
    done = b.whole("payout", paid["id"])
    a = b.OP._read()[b.v]
    assert (a["accrued"], a["paid_out"]) == (40.0, 5.0) and next(e for e in a["entries"] if e["id"] == paid["id"]) == paid
    contra = next(e for e in a["entries"] if e["id"] == done["reversal"])
    assert (contra["reverses"], contra["amount_wst"], contra["cca_id"]) == (paid["id"], 15.0, done["cca_id"])
    assert b.row("payout", paid["id"])["reversed_by"] == contra["id"]


def _cycle(b, amount=100.0):
    """One cycle by the platform's own function: (the Owner's accrual, its posting)."""
    from agentic_core.economy.metabolism import EconomicMetabolism
    EconomicMetabolism(b.v).run_cycle(revenue=amount)
    acc = [e for e in b.OP._read()[b.v]["entries"] if e["type"] == "accrual"][-1]
    return acc, next(p for p in b.led()._data["postings"] if p["posting_id"] == acc["posting_id"])


def test_g193_the_owners_share_and_its_posting_are_reversed_together_and_a_stop_between_them_is_finished(biz):
    b = biz
    acc, post = _cycle(b)
    assert post["amount"] == acc["amount_wst"], "the share names another posting"
    done = b.whole("accrual", acc["id"])
    contra = [p for p in b.led()._data["postings"] if p.get("reverses") == post["posting_id"]]
    assert len(contra) == 1 and (contra[0]["debit"], contra[0]["credit"]) == (post["credit"], post["debit"])
    a = b.OP._read()[b.v]
    assert a["accrued"] == 0.0 and [e["id"] for e in a["entries"] if e.get("reverses") == acc["id"]] == [done["reversal"]]
    #  from the other side: the posting's own reversal takes the share back with it
    acc, post = _cycle(b)
    url = f"/api/v1/economy/{b.v}/postings/{post['posting_id']}/reverse"
    b.approve(b.c.post(url, headers=b.H["own"], json=WHY).json()["cca_id"])
    assert b.c.post(url, headers=b.H["own"], json=WHY).json()["state"] == "reversed"
    assert b.OP._read()[b.v]["accrued"] == 0.0 and "already reversed" in b.ask("accrual", acc["id"], 409)["detail"]
    #  a stop between the two books: said, and finished under the same approval, nothing made twice
    acc, post = _cycle(b)
    b.approve(b.held("accrual", acc["id"]))
    from agentic_core.economy.ledger import VirtualLedger
    with b.mp.context() as m:
        m.setattr(VirtualLedger, "reverse", lambda *a: (_ for _ in ()).throw(OSError("made up")))
        assert "It was begun and is not finished" in b.ask("accrual", acc["id"], 503)["detail"]
    assert b.ask("accrual", acc["id"])["state"] == "reversed"
    b.ask("accrual", acc["id"], 409)
    assert sum(p.get("reverses") == post["posting_id"] for p in b.led()._data["postings"]) == 1
    assert b.OP._read()[b.v]["accrued"] == 0.0
    #  a share that was paid out is not taken back below nothing
    acc, _post = _cycle(b)
    b.OP.payout(b.v, acc["amount_wst"], requested_by=b.N["own"], cca_id="cca-made-up")
    assert "Reverse the payout first" in b.ask("accrual", acc["id"], 409)["detail"]


def test_g193_an_event_is_answered_before_or_after_a_cycle_took_it(biz):
    b = biz
    waits = b.RV.record_event(b.v, "revenue", 30.0, "made up")
    taken = b.RV.record_event(b.v, "cost", 7.0, "made up")
    b.RV.consume_events(b.v, [taken["id"]])
    b.whole("event", waits["id"])
    assert b.RV.peek_pending(b.v)["revenue"] == b.RV.peek_pending(b.v)["costs"] == 0.0, "a reversed event would still be taken"
    done = b.whole("event", taken["id"])
    assert b.RV.peek_pending(b.v)["revenue"] == 7.0
    rows = {e["id"]: e for e in b.RV.events_of(b.v)}
    assert rows[waits["id"]]["amount_wst"] == 30.0 and rows[taken["id"]]["kind"] == "cost"
    assert "is not reversed by itself" in b.ask("event", done["reversal"], 409)["detail"]


def _holding(b, amount=100.0):
    b.VN._record_positions_locked(b.v, [{"candidate_id": "hold-1", "id": "hold-1", "name": "made up", "ask_wst": amount,
                                         "amount_wst": amount, "allocated_wst": amount, "score": 1.0}])
    return next(iter(b.VN._load_portfolio()[b.v]["holdings"]))


def test_g193_a_return_is_answered_where_it_waits_or_where_a_cycle_took_it(biz):
    b = biz
    h = _holding(b)
    one = b.VN.record_return(b.v, h, 10.0)["return_id"]
    b.whole("return", one)
    pf = b.VN._load_portfolio()[b.v]
    assert pf["pending_returns_wst"] == 0.0 and pf["holdings"][h]["returned_wst"] == 0.0 and b.RV.peek_pending(b.v)["costs"] == 0.0
    two = b.VN.record_return(b.v, h, 8.0)["return_id"]
    assert b.VN.consume_pending_returns(b.v) == 8.0
    #  a stop between the portfolio and the events
    b.approve(b.held("return", two))
    with b.mp.context() as m:
        m.setattr(b.RV, "answer_return", lambda *a: (_ for _ in ()).throw(OSError("made up")))
        assert "It was begun and is not finished" in b.ask("return", two, 503)["detail"]
    assert b.ask("return", two)["state"] == "reversed"
    b.ask("return", two, 409)
    assert b.RV.peek_pending(b.v)["costs"] == 8.0 and b.VN._load_portfolio()[b.v]["holdings"][h]["returned_wst"] == 0.0


def _sold(b, seller, price=12.0):
    from agentic_core.api import marketplace as M
    lid = f"g193{uuid.uuid4().hex[:8]}"
    M._save(M.Listing(id=lid, name="made up", price_wst=price, vsb_id=seller))
    got = asyncio.run(M.purchase(lid, M.PurchaseRequest(user_id=b.N["two"]), {"username": b.N["two"], "user_id": b.N["two"]}))
    got = got if isinstance(got, dict) else got.model_dump()
    rid = got.get("receipt_id") or got["receipt"]["receipt_id"]
    return rid, M.data_path("marketplace/receipts") / f"{rid}.json"


def test_g193_a_sale_is_reversed_whole_the_buyers_wallet_and_the_sellers_event(biz):
    from agentic_core.commercial.token_ledger import TokenLedger
    b = biz
    rid, path = _sold(b, b.v)
    receipt = json.loads(path.read_text(encoding="utf-8"))
    key = next(k for k, w in TokenLedger().ledgers.items() if w.get("wallet_id") == receipt["wallet_id"])
    wallet = lambda: (round(TokenLedger().ledgers[key]["balance"], 2), round(TokenLedger().ledgers[key]["total_consumed"], 2))  # noqa: E731
    was, ev = wallet(), next(e for e in b.RV.events_of(b.v) if e.get("ref") == rid)
    assert receipt["seller_vsb"] == b.v and b.N["two"] not in receipt["wallet_id"]
    assert "by its receipt" in b.ask("event", ev["id"], 409)["detail"]
    #  a stop after the wallet, before the seller's books
    b.approve(b.held("sale", rid))
    with b.mp.context() as m:
        m.setattr(b.RV, "reverse_event", lambda *a, **k: (_ for _ in ()).throw(OSError("made up")))
        assert "It was begun and is not finished" in b.ask("sale", rid, 503)["detail"]
    assert b.ask("sale", rid)["state"] == "reversed"
    b.ask("sale", rid, 409)
    assert wallet() == (round(was[0] + 12.0, 2), round(was[1] - 12.0, 2)), "given back twice, or not at all"
    assert next(e for e in b.RV.events_of(b.v) if e["id"] == ev["id"])["reversed_by"]
    assert json.loads(path.read_text(encoding="utf-8")) == receipt, "the receipt was changed"
    #  another entity's owner is told of no sale
    b.ask("sale", rid, 404, who="two")


def test_g193_what_was_kept_before_the_ids_is_counted_named_and_left_as_it_stands(biz):
    b = biz
    b.OP.accrue(b.v, 9.0, b.N["own"])                     # no posting named, as every share before this
    share = b.OP._read()[b.v]["entries"][-1]["id"]
    h = _holding(b)
    b.VN.record_return(b.v, h, 6.0)
    d = b.VN._load_portfolio()
    d[b.v].pop("returns")
    b.VN._save_portfolio(d)
    rid, path = _sold(b, b.v)
    r = json.loads(path.read_text(encoding="utf-8"))
    path.write_text(json.dumps({k: x for k, x in r.items() if k not in ("wallet_id", "seller_vsb")}), encoding="utf-8")
    stores = (b.OP._STORE, b.VN._PORTFOLIO_STORE, b.RV._STORE, path)
    was = [pathlib.Path(p).read_bytes() for p in stores]
    old = {o["book"]: o for o in b.books()["without_id"]}
    assert {k: o["count"] for k, o in old.items()} == {"accrual": 1, "return": 1, "sale": 1}
    assert share in old["accrual"]["said"] and h in old["return"]["said"] and "6.0 WST" in old["return"]["said"]
    assert rid in old["sale"]["said"] and all("stay as they are" in o["said"] for o in old.values())
    assert "is not guessed" in b.ask("accrual", share, 409)["detail"] and "is not guessed" in b.ask("sale", rid, 409)["detail"]
    assert not {e["book"] for e in b.books()["entries"]} & {"accrual", "return", "sale"}
    assert [pathlib.Path(p).read_bytes() for p in stores] == was, "an old row was changed"


def test_g193_a_released_pay_run_says_which_of_its_lines_are_reversed(biz):
    """Why a run needs no reversal of its own: each line is a posting."""
    from agentic_core.api import people as P
    from agentic_core.config import atomic_write_json
    b = biz
    led = b.led()
    ids = []
    for n in (3.0, 4.0):
        led.record("costs", n, memo="made-up wages")
        ids.append(led.last_posting_id)
    d = P._read(P._runs_path())
    d.setdefault(b.v, {})["run-1"] = {"run_id": "run-1", "status": "released", "postings": ids}
    atomic_write_json(P._runs_path(), d)
    url = f"/api/v1/economy/{b.v}/postings/{ids[0]}/reverse"
    b.approve(b.c.post(url, headers=b.H["own"], json=WHY).json()["cca_id"])
    b.c.post(url, headers=b.H["own"], json=WHY)
    [run] = b.books()["pay_runs"]
    assert (run["lines"], run["reversed"]) == (2, [ids[0]]) and "reverse it under the postings" in run["said"]


def test_g193_the_trusts_wrong_posting_is_answered_once_whole_and_a_published_month_never_changes(client, monkeypatch, tmp_path):  # noqa: F811
    from test_g56_trust_customers import _gift_in, _trust
    qt = _trust(monkeypatch, tmp_path)
    monkeypatch.delenv("AUTH_ENABLED", raising=False)
    for i in range(6):
        _gift_in(qt, monkeypatch, "2026-10", "zakat", 10.0, f"made-up-{i}")
    october = qt.published(today="2026-11-30")
    gift = qt._read()["postings"][0]
    monkeypatch.setattr(qt, "_now", lambda: "2026-11-10T12:00:00Z")
    url = "/api/v1/qep/trust/spends"
    ask = {"purpose": "zakat", "amount_wst": 10.0, "what_for": "a gift entered twice", "reverses": gift["posting_id"]}
    assert client.post(url, json={**ask, "amount_wst": 4.0}).status_code == 409
    assert client.post(url, json={**ask, "reverses": "no-such"}).status_code == 404
    first, second = (client.post(url, json=ask).json()["spend"]["spend_id"] for _ in range(2))
    assert qt._read()["accounts"]["held:zakat"] == 60.0, "a proposal moved money"
    assert client.post(f"{url}/{first}/approve").status_code == 200
    assert client.post(f"{url}/{second}/approve").status_code == 409, "reversed twice"
    doc = qt._read()
    assert doc["accounts"]["held:zakat"] == 50.0 and doc["postings"][0] == gift and qt.ledger_view()["trial_balance"]["balanced"]
    assert qt.published(today="2026-11-30") == october, "a published month changed"


def test_g193_no_restore_undoes_a_reversal(biz, monkeypatch):
    """A copy taken before a reversal is money that moved since: it is not put back, so nothing is reversed or paid twice."""
    from agentic_core import older_copies as OC
    b = biz
    h, ev = _holding(b), b.RV.record_event(b.v, "revenue", 5.0, "made up")
    ret = b.VN.record_return(b.v, h, 3.0)["return_id"]
    b.OP.accrue(b.v, 9.0, b.N["own"])
    b.OP.payout(b.v, 2.0, requested_by=b.N["own"], cca_id="cca-made-up")
    paid = b.OP._read()[b.v]["entries"][-1]["id"]
    stores = {"payout": (b.OP._STORE, paid), "event": (b.RV._STORE, ev["id"]), "return": (b.VN._PORTFOLIO_STORE, ret)}
    read = lambda p: json.loads(pathlib.Path(p).read_text(encoding="utf-8"))  # noqa: E731
    was = {k: read(p) for k, (p, _e) in stores.items()}
    for book, (p, eid) in stores.items():
        assert OC.moved_since(was[book], read(p)) is None, book
        b.whole(book, eid)
        assert OC.moved_since(was[book], read(p)), (book, "a copy from before the reversal would be put back")


# ── review 1 ──────────────────────────────────────────────────────────────────────────────────────────────────────────
def test_g193_r1_a_reversal_cut_off_between_two_books_is_listed_as_unfinished_until_it_is_finished(biz):
    from agentic_core.economy.ledger import VirtualLedger
    b = biz
    acc, _post = _cycle(b)
    h = _holding(b)
    ret = b.VN.record_return(b.v, h, 8.0)["return_id"]
    b.VN.consume_pending_returns(b.v)
    rid, _path = _sold(b, b.v)
    for book, eid, where, name in (("accrual", acc["id"], VirtualLedger, "reverse"), ("return", ret, b.RV, "answer_return"),
                                   ("sale", rid, b.RV, "reverse_event")):
        cid = b.held(book, eid)
        b.approve(cid)
        with b.mp.context() as m:
            m.setattr(where, name, lambda *a, **k: (_ for _ in ()).throw(OSError("made up")))
            b.ask(book, eid, 503)
        cut = b.row(book, eid)
        assert cut["unfinished"] and cut["reversible"] and cut["reversed_by"], (book, "one book is wrong and the page says it is done", cut)
        assert b.ask(book, eid)["cca_id"] == cid, (book, "finished under another approval")
        done = b.row(book, eid)
        assert "unfinished" not in done and not done["reversible"], (book, done)


def test_g193_r1_an_events_answer_is_not_dropped_while_the_event_is_kept(biz, monkeypatch):
    """The store keeps the newest events and a deliverable's cost for good: its reversal is kept with it, or it could be reversed twice."""
    b = biz
    ev = b.RV.record_event(b.v, "cost", 7.0, "made up")
    rows = b.RV._read_rows()
    next(e for e in rows if e["id"] == ev["id"]).update(deliverable_key="made-up", consumed=True)
    from agentic_core.config import atomic_write_json
    atomic_write_json(b.RV._STORE, rows)
    contra = b.RV.reverse_event(b.v, ev["id"], "cca-made-up")
    b.RV.consume_events(b.v, [contra["id"]])
    monkeypatch.setattr(b.RV, "_CAP", 2)
    for _ in range(4):
        b.RV.consume_events(b.v, [b.RV.record_event(b.v, "cost", 1.0, "made up")["id"]])
    assert next(e for e in b.RV.events_of(b.v) if e["id"] == ev["id"])["reversed_by"] == contra["id"]
    assert "already reversed" in b.ask("event", ev["id"], 409)["detail"]


def test_g193_r1_a_share_accrued_late_is_answered_once_after_a_stop_or_books_that_do_not_read(biz):
    b = biz
    led = b.led()
    led.record("owner", 9.0, memo="made up", source="cycle_distribution")
    pid = led.last_posting_id
    b.OP.record_missed(b.v, 9.0, b.N["own"], "made up", "made up", posting_id=pid)
    url = f"/api/v1/economy/{b.v}/postings/{pid}/reverse"
    b.approve(b.c.post(url, headers=b.H["own"], json=WHY).json()["cca_id"])
    assert "is not accrued yet" in b.c.post(url, headers=b.H["own"], json=WHY).json()["note"]
    raw = led.path.read_bytes()
    led.path.write_bytes(b"{cut")
    try:
        assert b.OP.reconcile_missed(b.v)["still_pending"], "books that do not read were taken as holding no reversal"
    finally:
        led.path.write_bytes(raw)
    assert b.OP._read()[b.v]["accrued"] == 9.0
    assert b.OP.reconcile_missed(b.v)["already_applied"] and b.OP._read()[b.v]["accrued"] == 0.0
    assert not b.OP.reconcile_missed(b.v)["already_applied"] and b.OP._read()[b.v]["accrued"] == 0.0


def test_g193_r1_a_postings_reversal_gives_its_approval_back_when_the_owners_account_does_not_read_and_names_a_share_it_cannot_find(biz):
    b = biz
    led = b.led()
    led.record("owner", 9.0, memo="made up", source="cycle_distribution")
    url = f"/api/v1/economy/{b.v}/postings/{led.last_posting_id}/reverse"
    ask = lambda: b.c.post(url, headers=b.H["own"], json=WHY)  # noqa: E731
    b.approve(ask().json()["cca_id"])
    with b.mp.context() as m:
        m.setattr(b.OP, "accrual_of", lambda *a: (_ for _ in ()).throw(b.OP.OwnerPaymentsUnavailable("made up")))
        r = ask()
        assert r.status_code == 503 and "was given back" in r.json()["detail"], r.text
    done = ask().json()
    assert done["state"] == "reversed" and "No share in the Owner's account names this posting" in done["note"], done


def test_g193_r1_a_claim_parked_while_the_claims_are_accrued_is_not_lost(biz):
    import threading
    b = biz
    b.OP.record_missed(b.v, 9.0, b.N["own"], "made up", "made up")
    accrue, late = b.OP.accrue, []

    def slow(*a, **k):
        late.append(threading.Thread(target=b.OP.record_missed, args=(b.v, 5.0, b.N["own"], "made up", "made up")))
        late[0].start()
        late[0].join(1.0)
        return accrue(*a, **k)
    with b.mp.context() as m:
        m.setattr(b.OP, "accrue", slow)
        assert len(b.OP.reconcile_missed(b.v)["applied"]) == 1
    late[0].join(30)
    assert [r["amount_wst"] for r in b.OP._pending_read() if r["vsb_id"] == b.v] == [5.0], "the Owner's share parked meanwhile is lost"
    b.OP.reconcile_missed(b.v)
    assert b.OP._read()[b.v]["accrued"] == 14.0


@pytest.mark.parametrize("gone", ["the entity", "the account"])
def test_g193_r1_no_bundle_is_finished_for_a_person_whose_permission_ended_while_it_was_made(gone, monkeypatch, tmp_path):
    from test_g37_migration4 import _entity, _people, _sme
    from agentic_core.auth import core, owner_ids
    from agentic_core.migration import bundle as B
    full, who, _ = _people(monkeypatch, tmp_path, "g193r1")
    rep = who["rep"]
    vid = _entity(full["rep"], rep["user_id"])
    _sme(rep, vid, n=2)
    kept = set(B.folder().iterdir()) if B.folder().is_dir() else set()
    with monkeypatch.context() as m:
        def ends(_name, _n):
            if gone == "the entity":                     # another person's now, who gave no grant
                f = owner_ids._store() / f"{vid}.json"
                f.write_text(json.dumps({**json.loads(f.read_text(encoding="utf-8")), "owner_id": full["a"],
                                         "owner_account_id": who["a"]["user_id"]}), encoding="utf-8")
            else:
                m.setattr(core, "is_suspended", lambda *a, **k: True)
        with pytest.raises(B.Refused) as e:
            B.export({"entity": vid}, by=rep, _rows_hook=ends)
    assert e.value.status == (404 if gone == "the entity" else 403)
    assert set(B.folder().iterdir()) == kept, "a bundle, or part of one, was kept"


def test_g193_r1_a_sales_reversal_gives_back_exactly_what_was_charged(biz):
    from agentic_core.commercial.token_ledger import TokenLedger
    b = biz
    before = {k: round(w["balance"], 6) for k, w in TokenLedger().ledgers.items()}
    rid, path = _sold(b, b.v, price=0.336)
    wid = json.loads(path.read_text(encoding="utf-8"))["wallet_id"]
    key, wallet = next((k, w) for k, w in TokenLedger().ledgers.items() if w.get("wallet_id") == wid)
    was = round(wallet["balance"], 6)
    b.whole("sale", rid)
    now = TokenLedger().ledgers[key]
    assert round(now["balance"] - was, 6) == 0.336 and round(now["total_consumed"], 6) == 0.0
    assert key not in before or round(now["balance"], 6) == before[key]


# ── review 2 ────────────────────────────────────────────────────────────
def test_g193_r2_a_postings_reversal_stopped_after_the_owners_share_is_finished_under_the_approval_it_had(biz):
    """Driven with two servers, one killed between the two books: the posting asked for a second approval while the Owner's share was
    gone, so a second decision of no would have left the two books apart."""
    from agentic_core.economy.ledger import VirtualLedger
    b = biz
    for how in ("killed", "not written"):
        acc, post = _cycle(b)
        ask = lambda url=f"/api/v1/economy/{b.v}/postings/{post['posting_id']}/reverse": b.c.post(url, headers=b.H["own"], json=WHY)  # noqa: E731
        if how == "killed":                              # what a process killed after the first book leaves
            cid = "cca-made-up"
            b.OP.reverse_entry(b.v, acc["id"], "accrual", cid)
        else:
            cid = ask().json()["cca_id"]
            b.approve(cid)
            with b.mp.context() as m:
                m.setattr(VirtualLedger, "reverse", lambda *a: (_ for _ in ()).throw(OSError("made up")))
                r = ask()
            assert r.status_code == 503 and "still covers what is missing" in r.json()["detail"], r.text
        assert b.OP.entry_of(b.v, acc["id"], "accrual")["reversed_by"], how
        done = ask().json()
        assert (done["state"], done.get("cca_id")) == ("reversed", cid), (how, done)
        assert sum(p.get("reverses") == post["posting_id"] for p in b.led()._data["postings"]) == 1
        assert b.OP._read()[b.v]["accrued"] == 0.0 and ask().status_code == 409


def test_g193_r2_a_reversal_refused_for_what_moved_meanwhile_gives_its_approval_back_and_does_not_say_it_began(biz):
    from agentic_core.api import change_control as cca
    from agentic_core.economy import book_reversals as BR
    b = biz
    acc, _post = _cycle(b)
    cid = b.held("accrual", acc["id"])
    b.approve(cid)
    act = BR.act

    def paid_first(*a):
        b.OP.payout(b.v, acc["amount_wst"], requested_by=b.N["own"], cca_id="cca-made-up")
        return act(*a)
    with b.mp.context() as m:
        m.setattr(BR, "act", paid_first)
        said = b.ask("accrual", acc["id"], 409)["detail"]
    assert "Reverse the payout first" in said and "the approval was given back" in said and "begun" not in said, said
    assert cca._load_change(cid)["status"] == "approved"


def test_g193_r2_the_administrator_is_told_whose_money_a_reversal_moves(biz):
    from agentic_core.api import change_control as cca
    b = biz
    acc, post = _cycle(b)
    said = lambda cid: cca._load_change(cid)["description"]  # noqa: E731
    r = b.c.post(f"/api/v1/economy/{b.v}/postings/{post['posting_id']}/reverse", headers=b.H["own"], json=WHY).json()
    assert "taken back from the Owner's account" in said(r["cca_id"])
    assert "taken back from the Owner's account" in said(b.held("accrual", acc["id"]))
    assert "the buyer's wallet is given it back" in said(b.held("sale", _sold(b, b.v)[0]))


def test_g193_r2_no_entitys_books_take_a_source_of_the_trusts():
    from agentic_core.economy import ledger, qep_trust
    assert set(qep_trust.SOURCES) <= set(ledger.QEP_TRUST_ROOTS)


# ── FU-3580 ───────────────────────────────────────────────────────────────────────────────────────────────────────────
#  each act of the representative's own, and the lock its permission is read again under
INSIDE = {
    "authority.py": {"register", "plan_function", "advance"}, "execute.py": {"plan", "move"}, "blueprint.py": {"propose", "approve"},
    "equivalence.py": {"propose", "decide"}, "reconcile.py": {"keep_run", "decide", "record_review"}, "cdc.py": {"resume"},
    "finance.py": {"_keep", "_extend"}, "products.py": {"_keep"}, "readers.py": {"map_person"},
}


def test_g193_each_act_of_the_representatives_own_reads_the_permission_inside_the_lock():
    for name, fns in INSIDE.items():
        tree = ast.parse((ROOT / "agentic_core" / "migration" / name).read_text(encoding="utf-8"))
        got = {f.name for f in tree.body if isinstance(f, ast.FunctionDef) for w in ast.walk(f) if isinstance(w, ast.With)
               and any(ast.unparse(i.context_expr).startswith("M.acting(") for i in w.items)}
        assert got == fns, (name, got ^ fns)


@pytest.mark.parametrize("gone", ["nothing", "the account", "the mandate"])
def test_g193_an_act_is_not_written_when_its_permission_ended_after_its_check(right, gone):
    """The permission ends between the act's own check and its lock: nothing is written. While it stands, each write is made with
    the mandate's and the accounts' stores shut to others."""
    from test_g38_migration5 import _blueprint
    from agentic_core.auth import core
    from agentic_core.migration import authority as AU, blueprint as BP, finance as F, products as PR
    r, M = right, right.M
    by, wrote, real = r.m.rep, [], M.acting
    AU.register(r.mid, "person", by=by)
    bp = _blueprint(r.mid)
    acts = [(AU, lambda i: AU.register(i, "supplier", by=by)), (AU, lambda i: AU.plan_function(i, "payroll", ["person"], by=by)),
            (r.X, lambda i: r.X.plan(i, [{"step_id": "s1", "autonomy": "A0"}], by=by)), (BP, lambda i: BP.propose(i, bp, by=by)),
            (F, lambda i: F._keep(i, {"import_id": "fin-1"}, by)), (PR, lambda i: PR._keep(i, "runs", {"id": "r-1"}, by))]

    def ends(mandate_id, *a):
        if gone == "the account":
            r.account("rep", suspended=True)
        elif gone == "the mandate":
            r.m.mp.setattr(M, "is_representative", lambda *_a: False)
        return real(mandate_id, *a)
    for mod in {m for m, _a in acts}:
        w = mod._write
        r.m.mp.setattr(mod, "_write", lambda i, doc, w=w: (wrote.append(_open_now(M._file(i), core._USER_STORE)), w(i, doc))[1])
    r.m.mp.setattr(M, "acting", ends)
    is_rep = M.is_representative
    for mod, act in acts:
        r.account("rep", suspended=False)
        r.m.mp.setattr(M, "is_representative", is_rep)
        n = len(wrote)
        if gone == "nothing":
            act(r.mid)
            assert wrote[n:] and not any(wrote[n:]), (mod.__name__, "a permission could end before the write", wrote[n:])
        else:
            with pytest.raises(ValueError) as e:
                act(r.mid)
            assert e.value.status == (403 if gone == "the account" else 404) and len(wrote) == n, (mod.__name__, e.value)


def test_g193_an_import_stops_at_the_record_where_the_blueprints_approval_ended(right, monkeypatch):
    from agentic_core.migration import assimilate as AS, blueprint as BP, staging as ST
    r, wrote = right, []
    for name, answer in (("_target", {"vsb_id": "v"}), ("_refusal", None), ("_admit", None), ("_after", None)):
        monkeypatch.setattr(AS, name, lambda *a, answer=answer, **k: answer)
    monkeypatch.setattr(ST, "require_validated", lambda i, ref: {"values": {}})
    monkeypatch.setattr(BP, "approved", lambda i: None if len(wrote) == 2 else {"digest": "made-up"})
    monkeypatch.setattr(AS, "_write_one", lambda t, i, o, ref, *a: wrote.append((ref, _open_now(BP._path(i)))))
    got = AS.batch(r.mid, "person", [f"up-{i}" for i in range(4)], by=r.m.rep)
    assert wrote == [("up-0", []), ("up-1", [])], (wrote, got)
    assert [x["source_ref"] for x in got["refused"]] == ["up-2", "up-3"] and "blueprint" in got["refused"][0]["why"]


def test_g193_the_loops_stop_a_seat_and_a_ratified_record_are_read_again_where_the_write_is(monkeypatch, tmp_path):
    from agentic_core.api import change_control as CC, commissions as cm, people as P
    from agentic_core.organism import loop_stop as LS
    from agentic_core.org import assignments as A, comms, design as D, standing_order as SO
    from agentic_core.auth import core
    #  (b) the loop is stopped between the first read and the lock; and the record is shut while it is read again
    said, shut = [False, True], []
    monkeypatch.setattr(LS, "record_path", lambda: tmp_path / "stop.json")
    monkeypatch.setattr(LS, "stopped", lambda: (shut.append(_open_now(tmp_path / "stop.json")), said.pop(0))[1])
    monkeypatch.setattr(SO, "live", lambda v: {"order_id": "so-1"})
    monkeypatch.setattr(SO, "_path", lambda v: tmp_path / "order.json")
    monkeypatch.setattr(cm, "read_all", lambda: pytest.fail("read past a stopped loop"))
    assert cm.start_on_standing_order("v-1", [{"cid": "c"}], {}) == ["the loop is stopped by the Owner, so no work starts"]
    assert shut[1] == []
    #  (c) the check's members are read again, with the seats and the accounts shut
    monkeypatch.setattr(P, "_seats_path", lambda: tmp_path / "seats.json")

    class Here:
        def __init__(self, vsb_id):
            self.shut = _open_now(tmp_path / "seats.json", core._USER_STORE)
    monkeypatch.setattr(comms, "Here", Here)
    before = Here("v-1")
    with A._seated("v-1", before) as now:
        assert now is not before and now.shut == []
    #  (d) the design's and the roster's record: read again under its own lock, refused there when it no longer stands
    cid = f"cca-{uuid.uuid4().hex[:8]}"
    file, seen = CC._cca_path(cid), []
    monkeypatch.setattr(D, "_activation_record", lambda *a: seen.append(_open_now(file)))
    with D._recorded("v-1", "seat", cid, D.ACTIVE, True):
        assert seen == [[]] and _open_now(file) == []
    reads = [{}, None]

    def ratified(*a):
        if reads.pop(0) is None:
            raise P.RosterRefused("the record no longer stands")
        return {}
    from agentic_core.api import swarm
    seat = swarm.catalogue()[0]["seat_id"]
    monkeypatch.setattr(P, "_ratified_record", ratified)
    monkeypatch.setattr(P, "_roster_move_refusal", lambda *a: None)
    monkeypatch.setattr(P, "_platform_roster_path", lambda: tmp_path / "roster.json")
    with pytest.raises(P.RosterRefused, match="no longer stands"):
        P.change_platform_roster(seat, next(iter(P.ROSTER_STATES)), cid)
    assert not (tmp_path / "roster.json").exists()
    held = {"act": "_recorded(", "change_terms": "_recorded("}
    for f in ast.parse((ROOT / "agentic_core/org/design.py").read_text(encoding="utf-8")).body:
        if getattr(f, "name", "") in held:
            assert any(isinstance(w, ast.With) and held[f.name] in ast.unparse(w.items[-1]) for w in ast.walk(f)), f.name


# ── FU-3640 ───────────────────────────────────────────────────────────────────────────────────────────────────────────
def test_g193_a_challenge_a_childrens_circle_feedback_and_a_palaces_place_stay_deleted(monkeypatch, tmp_path, journal):  # noqa: F811
    from agentic_core.api import qep_children as Q
    from agentic_core.religious_domain import circle as C
    from agentic_core.religious_domain.circle_extras import competitions as K
    from agentic_core.religious_domain.immersive import palace as L
    ann = {"username": "ann", "user_id": "u-ann"}
    run = lambda c: asyncio.run(c)  # noqa: E731
    monkeypatch.setattr(Q, "data_path", lambda *a: tmp_path.joinpath(*a))
    monkeypatch.setattr(Q, "_may_keep", lambda *a: None)
    monkeypatch.setattr(Q._qep, "_kept_only_after_opt_in", lambda *a: None)
    monkeypatch.setattr(Q, "_circle_view", lambda c: c)
    monkeypatch.setattr(Q, "_companion_view", lambda *a: a)
    p, read = Q._record_path("ann"), lambda: Q._load(Q._record_path("ann"))
    portion = Q.PractisedRequest(surah_number=1, from_ayah=1, to_ayah=2)
    for child in (1, 2):
        run(Q.children_challenge_practised(child, portion, ann))
        run(Q.children_companion_feedback(child, Q.CompanionFeedbackRequest(text="made up", rule=None), ann))
    run(Q.children_circle_make(Q.ChildrenCircleRequest(children=[1, 2, 3, 4, 5]), ann))
    _back([p], lambda: run(Q.children_challenge_remove(1, ann)), lambda s: bool((read().get("children") or {}).get(s)), "1", "2")
    _back([p], lambda: run(Q.children_companion_feedback_remove(2, ann, confirm=_words())),
          lambda s: bool((read().get("feedback") or {}).get(s)), "2", "1")
    _back([p], lambda: run(Q.children_circle_remove(ann)), lambda s: bool(read().get(s)), "circle", "children")
    #  one begun since the delete stands
    run(Q.children_challenge_practised(1, portion, ann))
    from agentic_core.auth import erase_person as EP
    EP.replay(via="g193")
    assert read()["children"]["1"], "what was begun after the delete was taken out"
    #  the learner's own challenge
    monkeypatch.setattr(C, "_path", lambda: tmp_path / "circle.json")
    monkeypatch.setattr(C, "_opted_in", lambda *a: None)
    bob = {"username": "bob", "user_id": "u-bob"}
    for u in (ann, bob):
        K.set_challenge(u, next(iter(K.CHALLENGE_FACTS)), next(iter(K.AGAINST)))
    _back([tmp_path / "circle.json"], lambda: K.stop_challenge(ann), lambda u: K.challenge_of(C._read(), u) is not None, ann, bob)
    #  one place of a palace
    monkeypatch.setattr(L, "_path", lambda: tmp_path / "palaces.json")
    monkeypatch.setattr(L, "_caller", lambda who: "ann")
    monkeypatch.setattr(L, "_answer", lambda rec, who: {})
    monkeypatch.setattr("agentic_core.religious_domain.api._kept_only_after_opt_in", lambda *a: None)
    run(L.palace_make(ann))
    pid, (one, two) = L._load()["palaces"]["ann"]["palace_id"], [x["locus_id"] for x in L.loci()][:2]

    class Req:
        async def stream(self):
            yield json.dumps({"surah": 1, "ayah_from": 1, "ayah_to": 2}).encode()
    for x in (one, two):
        run(L.palace_place(pid, x, Req(), ann))
    _back([tmp_path / "palaces.json"], lambda: run(L.palace_clear(pid, one, ann)),
          lambda x: x in L._load()["palaces"]["ann"]["placements"], one, two)
    assert "made up" not in journal.read_text(encoding="utf-8")


def _words():
    from agentic_core.api._irreversible import FEEDBACK_WORDS
    return FEEDBACK_WORDS
