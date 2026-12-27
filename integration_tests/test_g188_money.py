"""Review 1 of FU-9906 - NO RESTORE GIVES SPENT MONEY OR AN ENDED SEAT BACK, AND WHAT IT SAYS IS SO. A snapshot of one store, and
a backup of the whole folder, put back over a live folder that moved on, is gone, is damaged or is emptied; a crash in the
middle; and the blind of each rule. All of it is made up."""
import asyncio
import hashlib
import json
import os

import pytest

from test_g188_older_copies import OC, S, T0, T1, _put, root  # noqa: F401
from test_g188_owner_withdrawals import _cli

LEDGER, EVENTS, QUEUE, PAID, RUNS = ("economy/v-1_ledger.json", "revenue_events.json", "economy_pending_transfers.json",
                                     "economy_owner_payments.json", "people/pay_runs.json")
VENTURES, FUND, TRUST, SEATS = "economy_ventures_portfolio.json", "capital_fund.json", "qep_trust/ledger.json", "people/seats.json"
SOLE = "sole_trader_pack/ledger.json"


def _books(d, later):
    """The same books before and after: a cycle took what waited, a pay run was released, and money was paid, posted, allocated."""
    def rows(k, *n):
        return [{k: f"{k}-{i}", "amount": 5.0} for i in range(sum(n) if later else n[0])]
    _put(d, LEDGER, {"vsb_id": "v-1", "accounts": {"reserve_fund": 40.0 if later else 100.0}, "postings": rows("posting_id", 1, 1)})
    _put(d, EVENTS, [{"id": "rev-1", "vsb_id": "v-1", "kind": "revenue", "amount_wst": 100.0, "consumed": later}])
    _put(d, QUEUE, {"v-1": {"pending_wst": 0.0 if later else 30.0, "consumed_total_wst": 30.0 if later else 0.0, "transfers": []}})
    _put(d, VENTURES, {"v-1": {"pending_returns_wst": 0.0 if later else 7.0, "recycled_total_wst": 7.0 if later else 0.0}})
    _put(d, PAID, {"v-1": {"vsb_id": "v-1", "accrued": 9.0, "paid_out": 9.0 if later else 0.0, "entries": []}})
    _put(d, RUNS, {"v-1": {"run-1": {"run_id": "run-1", "status": "released" if later else "held", "total_wst": 60.0}}})
    _put(d, FUND, {"available": 10 if later else 90, "allocations": rows("allocation_id", 1, 1)})
    _put(d, TRUST, {"accounts": {}, "postings": rows("posting_id", 1, 2)})


JOINT = (LEDGER, EVENTS, QUEUE, VENTURES, PAID, RUNS, FUND, TRUST)


def _taken(d):
    """A verified snapshot of the folder: (its id, a restore of one of its stores)."""
    sid = S.take(by="g188 money")["snapshot"]
    assert S.verify(sid)["state"] == "verified"

    def back(rel, **k):
        sha = hashlib.sha256((S.folder() / sid / "files" / rel).read_bytes()).hexdigest()
        return S._do_restore(sid, rel, sha, "made-up", **k)
    return sid, back


def _quiet(monkeypatch):
    from agentic_core.auth import erase_person
    monkeypatch.setattr(erase_person, "restore_begun", lambda *a, **k: "made-up")
    monkeypatch.setattr(erase_person, "replay", lambda **k: {"replayed": 0})


def test_g188_n1_a_book_that_moved_money_since_is_not_put_back(root, monkeypatch):  # noqa: F811
    _quiet(monkeypatch)
    _books(root, False)
    sid, back = _taken(root)
    _books(root, True)
    was = {r: (root / r).read_bytes() for r in JOINT}
    for rel in JOINT:
        with pytest.raises(S.Refused, match="nothing was changed. The way out: "):
            back(rel)
        with pytest.raises(S.Refused, match="nothing was changed"):
            asyncio.run(S.file_restore(sid, rel, "made-up"))
        assert (root / rel).read_bytes() == was[rel], rel
    #  an event a cycle took and the store has dropped since is taken all the same
    _put(root, EVENTS, [{"id": "rev-2", "vsb_id": "v-1", "kind": "revenue", "amount_wst": 1.0, "consumed": False}])
    with pytest.raises(S.Refused, match="a cycle took an entry"):
        back(EVENTS)
    #  the blind: without the rule each is unspent again
    monkeypatch.setattr(S, "_moved_since", lambda *a: None)
    _books(root, True)
    for rel in (r for r in JOINT if r != RUNS):
        back(rel)
    assert json.loads((root / EVENTS).read_text())[0]["consumed"] is False
    assert json.loads((root / PAID).read_text())["v-1"]["paid_out"] == 0.0


def test_g188_n1_a_cycle_does_not_take_the_same_money_twice(root, monkeypatch):  # noqa: F811
    """By the platform's own functions: an event recorded, a snapshot, a cycle that takes it, a restore."""
    from agentic_core.economy import revenue as RV
    _quiet(monkeypatch)
    monkeypatch.setattr(RV, "_STORE", root / EVENTS)
    ev = RV.record_event("v-1", "revenue", 100.0, "made up")
    _, back = _taken(root)
    assert RV.consume_events("v-1", [ev["id"]])["revenue"] == 100.0
    with pytest.raises(S.Refused, match="a cycle took an entry that waited"):
        back(EVENTS)
    assert RV.peek_pending("v-1")["revenue"] == 0.0
    monkeypatch.setattr(S, "_moved_since", lambda *a: None)
    back(EVENTS)
    assert RV.consume_events("v-1", RV.peek_pending("v-1")["ids"])["revenue"] == 100.0, "the blind did not see it taken twice"


@pytest.mark.parametrize("state", ["gone", "damaged", "emptied"])
def test_g188_n1_a_lost_book_comes_back_and_names_the_books_that_went_on(root, monkeypatch, state):  # noqa: F811
    _quiet(monkeypatch)
    _books(root, False)
    sid, back = _taken(root)
    asked = {}

    async def filed(payload, principal, rationale):
        asked["said"] = rationale
    from agentic_core.ops import approvals
    monkeypatch.setattr(approvals, "file_approval", filed)
    copy = (root / EVENTS).read_bytes()
    _books(root, True)
    if state == "gone":
        (root / EVENTS).unlink()
    else:
        (root / EVENTS).write_text("{" if state == "damaged" else "[]", encoding="utf-8")
    asyncio.run(S.file_restore(sid, EVENTS, "made-up"))
    out = back(EVENTS)
    assert (root / EVENTS).read_bytes() == copy and out["entries_lost"] is None
    for said in (asked["said"], out["said"]):
        assert "cannot be told" in said and "is empty" in said and f"MONEY: {len(JOINT) - 1} other books" in said, said
        assert LEDGER in said and "counted again" in said, said
    assert S.manifest(sid)["restorations"][-1]["other_books_changed"] == len(JOINT) - 1
    #  a book that shares no entry, and books nothing happened to, are told apart
    _books(root, False)
    assert S._others_moved(S.manifest(sid), EVENTS) == [] and S._others_moved(S.manifest(sid), SOLE) == []


def test_g188_n1_what_comes_back_is_said_and_is_part_of_the_approval(root, monkeypatch):  # noqa: F811
    _quiet(monkeypatch)
    _put(root, SOLE, {"lines": [], "entries": [{"entry_id": "e-1"}, {"entry_id": "e-2"}]})
    sid, back = _taken(root)
    _put(root, SOLE, {"lines": [], "entries": [{"entry_id": "e-1"}]})
    args = S._restore_args(S.manifest(sid), SOLE)
    assert (args["entries_lost"], args["entries_back"]) == (0, 1), args
    with pytest.raises(S.Refused, match="took an entry, or lost one, after its restore was approved"):
        back(SOLE, approved_loss=0, approved_back=0)
    out = back(SOLE, approved_loss=0, approved_back=1)
    assert "1 that it does not hold now" in out["said"], out["said"]


def test_g188_n1_no_restore_seats_a_person_who_does_not_hold_the_seat_now(root, monkeypatch):  # noqa: F811
    """The seat went from one person to another and to nobody, or an erasure shortened its past: the past's length says nothing."""
    _quiet(monkeypatch)

    def seat(who, at, state="appointed", past=()):
        return {"kind": "person", "account_id": who, "entered_at": at, "state": state, "past": list(past)}
    a, b = seat("uid-a", T0, "ended"), seat("uid-b", T0, "ended")
    _put(root, SEATS, {"v-1": {"s-1": seat("uid-c", T0, past=[a, b])}})
    _, back = _taken(root)
    copy = (root / SEATS).read_bytes()
    since = {"another holds it, and an erasure shortened its past": seat("uid-d", T1, past=[seat("uid-c", T0, "ended")]),
             "the same person, seated again later": seat("uid-c", T1, past=[a]),
             "ended": seat("uid-c", T0, "ended"), "suspended": seat("uid-c", T0, "suspended", [a, b])}
    for what, now in since.items():
        _put(root, SEATS, {"v-1": {"s-1": now}})
        with pytest.raises(S.Refused, match="nothing was changed"):
            back(SEATS)
    #  a seat that was lost, and a store that was, come back
    for lost in ({"v-1": {"s-2": seat("uid-e", T0)}}, {}):
        _put(root, SEATS, lost)
        back(SEATS)
        assert (root / SEATS).read_bytes() == copy
    monkeypatch.setattr(OC, "held_again", lambda *a: None)
    _put(root, SEATS, {"v-1": {"s-1": next(iter(since.values()))}})
    back(SEATS)
    assert (root / SEATS).read_bytes() == copy, "the blind did not see a person seated again"


def test_g188_n1_a_crash_leaves_the_live_book_and_a_no_said_meanwhile_stands(root, monkeypatch):  # noqa: F811
    _quiet(monkeypatch)
    _put(root, SOLE, {"lines": [], "entries": [{"entry_id": "e-1"}]})
    sid, back = _taken(root)
    _put(root, SOLE, {"lines": [], "entries": [{"entry_id": "e-1"}, {"entry_id": "e-2"}]})
    live = (root / SOLE).read_bytes()
    real = os.replace

    def killed(a, b, *k, **kw):
        if str(b) == str(root / SOLE):
            assert (root / SOLE).read_bytes() == live, "the live book was away: a server started now reads a new, empty one"
            raise KeyboardInterrupt
        return real(a, b, *k, **kw)
    for no_links in (False, True):
        with monkeypatch.context() as m:
            m.setattr(S.os, "replace", killed)
            if no_links:
                m.setattr(S.os, "link", lambda *a: (_ for _ in ()).throw(OSError("no second names")))
            with pytest.raises(KeyboardInterrupt):
                back(SOLE)
        assert (root / SOLE).read_bytes() == live
    #  two restores in one second keep both live files
    monkeypatch.setattr(S.time, "strftime", lambda *a: "20261227T000000Z")
    first = back(SOLE)["kept_beside"]
    _put(root, SOLE, {"lines": [], "entries": [{"entry_id": "e-3"}]})
    second = back(SOLE)["kept_beside"]
    assert first != second and ((root / SOLE).parent / first).read_bytes() == live
    monkeypatch.undo()


def test_g188_n1_a_no_said_between_the_look_and_the_swap_is_seen(root, monkeypatch):  # noqa: F811
    from agentic_core.auth import erase_person
    _quiet(monkeypatch)
    _put(root, "made_up_plain.json", [1])
    _put(root, "agreements.json", [{"id": "a-1", "state": "active"}])
    _, back = _taken(root)

    def meanwhile(*a, **k):
        _put(root, "agreements.json", [{"id": "a-1", "state": "withdrawn"}])
    monkeypatch.setattr(erase_person, "restore_begun", meanwhile)
    with pytest.raises(S.Refused, match="nothing was changed"):
        back("agreements.json")
    assert "withdrawn" in (root / "agreements.json").read_text()


def test_g188_n1_a_backup_takes_the_books_that_share_entries_from_one_place(root, tmp_path):  # noqa: F811
    _put(root, "users.json", {"ann": {"username": "ann", "user_id": "uid-ann"}})
    _books(root, False)
    _put(root, SOLE, {"lines": [], "entries": [{"entry_id": "e-1"}]})
    assert _cli("backup", "--to", tmp_path / "out", d=root).returncode == 0
    archive = next((tmp_path / "out").iterdir())
    _books(root, True)
    _put(root, SOLE, {"lines": [], "entries": [{"entry_id": "e-1"}, {"entry_id": "e-2"}]})
    _put(root, "economy/v-2_ledger.json", {"postings": [{"posting_id": "p-9"}]})
    got = _cli("restore", archive, "--into", tmp_path / "one", d=root)
    assert got.returncode == 0, got.stdout + got.stderr
    #  a pay run released since is the live folder's: so is every book that shares its entries, the one begun since too
    for rel in (*JOINT, "economy/v-2_ledger.json"):
        assert (tmp_path / "one" / rel).read_bytes() == (root / rel).read_bytes(), (rel, got.stdout)
    assert f"{SOLE} (1)" in got.stdout and "MONEY FROM TWO DAYS" not in got.stdout, got.stdout
    #  one of them does not read whole there: the archive's stands, and the two days are said
    (root / LEDGER).write_text("{", encoding="utf-8")
    got = _cli("restore", archive, "--into", tmp_path / "two", d=root)
    assert got.returncode == 0 and "MONEY FROM TWO DAYS" in got.stdout.replace("\n", " "), got.stdout + got.stderr
    assert LEDGER in got.stdout.split("MONEY FROM TWO DAYS", 1)[1].splitlines()[0]
    #  nothing brought any of them: all are the archive's, each named, and the one begun since with them
    _books(root, True)
    _put(root, RUNS, json.loads((tmp_path / "two" / RUNS).read_text()) | {"v-1": {"run-1": {"run_id": "run-1", "status": "held", "total_wst": 60.0}}})
    got = _cli("restore", archive, "--into", tmp_path / "three", d=root)
    assert got.returncode == 0 and "economy/v-2_ledger.json (1)" in got.stdout and f"{LEDGER} (2)" in got.stdout, got.stdout
    assert json.loads((tmp_path / "three" / EVENTS).read_text())[0]["consumed"] is False


def test_g188_n1_a_restore_that_stops_says_whether_anything_was_changed(root, monkeypatch):  # noqa: F811
    from agentic_core.auth import erase_person
    from agentic_core.ops import approvals
    _quiet(monkeypatch)
    _put(root, SOLE, {"lines": [], "entries": [{"entry_id": "e-1"}]})
    sid, _ = _taken(root)
    _put(root, SOLE, {"lines": [], "entries": [{"entry_id": "e-1"}, {"entry_id": "e-2"}]})
    live = (root / SOLE).read_bytes()

    async def execute(*a, perform=None, **k):              # the approval itself is test_w2114's
        try:
            return {"ok": True, "result": perform()}
        except Exception as e:                             # noqa: BLE001 - as approvals.execute answers one
            return {"ok": False, "error": f"{type(e).__name__}: {e}"}
    monkeypatch.setattr(approvals, "execute", execute)
    monkeypatch.setattr(approvals, "_executor_keys", lambda who: {"made-up"})

    def said():
        with pytest.raises(S.Refused) as r:
            asyncio.run(S.restore_store(sid, SOLE, "cca-0123456789", {"username": "made-up"}))
        return r.value

    def one_more(*a, **k):
        _put(root, SOLE, {"lines": [], "entries": [{"entry_id": f"e-{n}"} for n in range(1, 4)]})
    with monkeypatch.context() as m:                       # an entry came in after the approval was used
        m.setattr(erase_person, "restore_begun", one_more)
        r = said()
        assert r.status == 409 and "Nothing was changed" in r.detail and "kept beside" not in r.detail, r.detail
    _put(root, SOLE, live.decode())
    with monkeypatch.context() as m:                       # the disk is full
        m.setattr(S.shutil, "copyfile", lambda *a: (_ for _ in ()).throw(OSError("made up: no space")))
        r = said()
        assert "nothing was changed: the live store is as it was" in r.detail and (root / SOLE).read_bytes() == live, r.detail
    monkeypatch.setattr(erase_person, "replay", lambda **k: (_ for _ in ()).throw(OSError("made up")))
    r = said()
    kept = next((root / SOLE).parent.glob("*.before-restore-*"))
    assert "WAS put back" in r.detail and kept.name in r.detail and "start the server again" in r.detail, r.detail
    assert kept.read_bytes() == live != (root / SOLE).read_bytes()
