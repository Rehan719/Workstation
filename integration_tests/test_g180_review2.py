"""G180 review 2 - THE PAGE, RECOVERY AND RECORDS of a sensitive record put right (P16.10, P16.25).

    test_g180r2_page_     what each person reads: what it does, that it is final, what a no does, what is ready; and the whole
                          move from pages: the asking, the ids it needs, the join both agreed to
    test_g180r2_recovery_ cut off at each write, a full disk, an unreadable store: never half done, never done twice, said, and
                          a way on; an older copy put back revives no withdrawn agreement
    test_g180r2_records_  each act dated, named and not rewritable; the approval's own words about undoing it are true

Made-up people and records in this test's own data root; sign-in is set by monkeypatch in this process only."""
from __future__ import annotations

import asyncio
import json
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "integration_tests"))

from test_g164_owner_rulings import _doc, _read, _soon, g60_client, move  # noqa: E402,F401
from test_mvp_spine import client  # noqa: E402,F401

KIND = "migration.remediate_sensitive"
C1, C2 = "ws-" + "a" * 20, "ws-" + "b" * 20


class Killed(BaseException):
    """The process ending at a line."""


@pytest.fixture
def two(move):                                                                                 # noqa: F811
    """A mandate, three people's records waiting to be joined, and each act as the pages send it."""
    from types import SimpleNamespace
    from agentic_core.migration import crosswalk as XW, mandate as M
    m = move
    mid = M.make(_doc(), by=m.rep)["mandate_id"]
    cands = [{"ws_id": w, "keys": {"exact_external_id": "E-9"}} for w in (C1, C2)]
    exc = [XW.resolve(mid, "files", "person", f"MADE-UP-{i}", {"exact_external_id": "E-9"}, cands)["exception"]["exception_id"]
           for i in range(3)]
    base = f"/api/v1/migrations/{mid}"

    def ask(x=0, ws=C1):
        return m.post("filer", "/api/v1/ops/approvals", {"action_id": KIND, "targets": [mid], "expires_at": _soon(),
                      "args": {"exception_id": exc[x], "ws_id": ws}, "environment": m.A.machine_environment()[0]})

    def say(r, status=200, word="approved"):
        return m.post("rep", f"{base}/approvals/{r['cca_id']}/decide", {"decision": word, "payload_sha256": r["payload_sha256"]}, status)

    def join(r, status=200, x=0, ws=C1):
        return m.post("rep", f"{base}/crosswalk/decide", {"exception_id": exc[x], "ws_id": ws, "approval_id": r["cca_id"]}, status)

    def rows(kind=None):
        got = m.c.get(f"{base}/centre", headers=m.H["rep"]).json()["approvals_waiting"]
        return [a for a in got if kind is None or a["kind"] == kind]

    def both(x=0, ws=C1):
        r = ask(x, ws)
        say(r)
        m.ratify("board", r["cca_id"])
        return r
    return SimpleNamespace(m=m, mid=mid, exc=exc, base=base, ask=ask, say=say, join=join, rows=rows, both=both, XW=XW, M=M)


def test_g180r2_page_each_person_reads_what_it_does_that_it_is_final_what_a_no_does_and_what_is_ready(two):
    """The representative: the ids to give whoever asks, what it does, final, a no, how far it is, then the join itself once
    both agreed (it left the list when the Board confirmed it), and nothing once it is done. The Board: the same in words,
    with no name of the customer's. A no by either ends the request and leaves the record open."""
    from agentic_core.migration import centre as CE
    t, m = two, two.m
    seen = m.c.get(f"{t.base}/centre", headers=m.H["rep"]).json()
    x = next(x for x in seen["exceptions"]["crosswalk"] if x["exception_id"] == t.exc[0])
    assert x["candidate_ids"] == [C1, C2] and x["candidates"] == 2
    r = t.ask()
    row = next(a for a in t.rows("change") if a["id"] == r["cca_id"])
    assert "cannot be undone here" in row["what"]["final"] and "says no nothing changes" in row["what"]["no"]
    assert "lapses at 20" in row["until"] and row["what"]["existing"] == []
    t.say(r)
    half = next(a for a in t.rows("half") if a["id"] == r["cca_id"])
    assert "cannot be undone here" in half["what"]["final"] and t.rows("agreed") == []
    q = next(p for p in m.c.get("/api/v1/board/ratifications", headers=m.H["board"]).json()["pending"] if p["cca_id"] == r["cca_id"])
    for need in (t.exc[0], C1, "cannot be undone here", "If you refuse, nothing changes", "nothing is done until the customer's"):
        assert need in q["would_do"], (need, q["would_do"])
    assert "MADE-UP-" not in json.dumps(q), "the Board's queue carries the customer's record"
    note = m.ratify("board", r["cca_id"])["note"]
    assert "carried out on the Command Centre" in note and "implemented" not in note, note
    ready = t.rows("agreed")
    assert [a["id"] for a in ready] == [r["cca_id"]] and ready[0]["what"]["ws_id"] == C1 and "until you carry it out" in ready[0]["basis"]
    seen = m.c.get(f"{t.base}/centre", headers=m.H["rep"]).json()
    assert CE.vocabulary_problems({k: v for k, v in seen.items() if k != "api"}) == []
    #  marking it implemented on Change Control's page used the agreement up and joined nothing
    assert "Command Centre" in m.post("filer", f"/api/v1/cca/{r['cca_id']}/implement", {}, 409)["detail"]
    t.join(r)
    assert t.rows("agreed") == [], "a join already made is offered again"
    #  the next one names what the existing record is already; a no by either ends it
    for who in ("rep", "board"):
        n = t.ask(1)
        row = next(a for a in t.rows("change") if a["id"] == n["cca_id"])
        assert [e["source_id"]["untrusted"] for e in row["what"]["existing"]] == ['"MADE-UP-0"']
        if who == "board":
            t.say(n)
            m.ratify("board", n["cca_id"], decision="refuse")
        else:
            t.say(n, word="rejected")
        assert n["cca_id"] not in [a["id"] for a in t.rows()], who
        t.join(n, 403, x=1)
    assert next(x for x in t.XW.exceptions(t.mid, m.rep) if x["exception_id"] == t.exc[1])["state"] == "open"
    #  lapsed, it is offered no longer
    late = t.both(1)
    assert [a["id"] for a in t.rows("agreed")] == [late["cca_id"]]
    with m.mp.context() as mp:
        real = m.A._clock
        mp.setattr(m.A, "_clock", lambda: real() + 25 * 3600)
        assert t.rows("agreed") == []


@pytest.mark.parametrize("cut", ["before the yes", "after the yes", "before the join", "after the join"])
def test_g180r2_recovery_a_kill_at_each_write_leaves_it_undone_or_done_and_a_way_on(two, cut):
    """Each act is one whole-file write. Ended just before it: nothing is changed and the same press goes on. Ended just after
    it, before the ledger or the answer: it is done, the page read again says so, and a second press does nothing."""
    from agentic_core import config
    t, m = two, two.m
    r = t.ask() if "yes" in cut else t.both()
    real, name = config.atomic_write_json, (r["cca_id"] if "yes" in cut else t.XW._path(t.mid).name)
    hit = []

    def dies(p, d, *a, **k):
        if name in str(p) and not hit:
            hit.append(str(p))
            if cut.startswith("after"):
                real(p, d, *a, **k)
            raise Killed()
        return real(p, d, *a, **k)
    from agentic_core.api import migrations as MA
    #  the route's own function, not the test's client: a Killed is no Exception, so nothing between here and the write may
    #  tidy up after it, as nothing does after a kill
    act = MA.decide_approval(t.mid, r["cca_id"], {"decision": "approved", "payload_sha256": r["payload_sha256"]}, m.rep) \
        if "yes" in cut else \
        MA.decide_exception(t.mid, {"exception_id": t.exc[0], "ws_id": C1, "approval_id": r["cca_id"]}, m.rep)
    with m.mp.context() as mp:
        mp.setattr(config, "atomic_write_json", dies)
        with pytest.raises(Killed):
            asyncio.run(act)
    assert hit, "the write was never reached"
    kinds = [a["kind"] for a in t.rows() if a["id"] == r["cca_id"]]
    if cut == "before the yes":
        assert kinds == ["change"]
        t.say(r)
    elif cut == "after the yes":
        assert kinds == ["half"]
        t.say(r, 404)
    if "yes" in cut:
        m.ratify("board", r["cca_id"])
        t.join(r)
    else:
        assert kinds == (["agreed"] if cut == "before the join" else [])
        t.join(r, 200 if cut == "before the join" else 422)
    mine = [e for e in t.XW.entries(t.mid, m.rep) if e["source_id"] == "MADE-UP-0"]
    x = next(x for x in t.XW.exceptions(t.mid, m.rep) if x["exception_id"] == t.exc[0])
    assert len(mine) == 1 and x["state"] == "decided" and x["decision"]["entry_id"] == mine[0]["entry_id"], cut


def test_g180r2_recovery_a_full_disk_and_an_unreadable_store_change_nothing_and_are_said(two):
    """The person was answered "the cause is not established" and could not know whether the join was made."""
    from agentic_core import config
    t, m = two, two.m
    real = config.atomic_write_json

    def full(on):
        def write(p, d, *a, **k):
            if on in str(p):
                raise OSError(28, "No space left on device")
            return real(p, d, *a, **k)
        return write
    r = t.ask()
    with m.mp.context() as mp:
        mp.setattr(config, "atomic_write_json", full(r["cca_id"]))
        assert "nothing was changed" in t.say(r, 503)["detail"]
    t.say(r)
    m.ratify("board", r["cca_id"])
    path = t.XW._path(t.mid)
    before = path.read_bytes()
    with m.mp.context() as mp:
        mp.setattr(config, "atomic_write_json", full(path.name))
        assert "no agreement was used up" in t.join(r, 503)["detail"]
    assert path.read_bytes() == before
    path.write_bytes(before[:-9])
    assert "nothing was changed" in t.join(r, 503)["detail"]
    path.write_bytes(before)
    t.join(r)
    assert len([e for e in t.XW.entries(t.mid, m.rep) if e["source_id"] == "MADE-UP-0"]) == 1


def test_g180r2_recovery_an_older_copy_put_back_revives_no_withdrawn_agreement(two):
    """Both agreed, then the customer withdrew the mandate it stood on; the older copy of the mandate put back: nothing is
    joined and no yes is taken. The newest copy back again: still withdrawn. A request the Board refused, put back as it
    was filed, needs both again."""
    t, m = two, two.m
    #  a record put back as it was before its two answers holds neither
    old = m.CC._cca_path(t.ask(1)["cca_id"])
    asked = old.read_bytes()
    n = {"cca_id": old.stem, "payload_sha256": m.A.digest(m.A.payload_of(json.loads(asked))[0])}
    t.say(n)
    m.ratify("board", n["cca_id"], decision="refuse")
    old.write_bytes(asked)
    t.join(n, 403, x=1)
    m.ratify("board", n["cca_id"], 409)
    #  the mandate
    r, later = t.both(), t.ask(2)
    p = t.M._file(t.mid)
    before = p.read_bytes()
    t.M.revoke(t.mid, by=m.rep, reason="made-up: withdrawn")
    t.join(r, 403)
    newest = p.read_bytes()
    p.write_bytes(before)
    assert t.M.lapsed(t.M.current(t.mid)) is None, "the copy put back is a whole, current mandate"
    assert "older copy" in t.join(r, 403)["detail"]
    assert "older copy" in t.say(later, 409)["detail"]
    p.write_bytes(newest)
    assert t.M.put_back(t.mid) is None
    t.join(r, 403)
    assert t.XW.entries(t.mid, m.rep) == []


def test_g180r2_records_each_act_is_dated_named_and_not_rewritable_and_says_truly_that_it_is_final(two):
    t, m = two, two.m
    r = t.both()
    c = m.CC._load_change(r["cca_id"])
    trail = {e["event"]: e for e in c["audit_trail"]}
    assert c["owner_account_id"] == f"{m.full['filer']}-id" and c["submitted_at"]
    assert trail["approved"]["user_id"] == m.rep["user_id"] and trail["approved"]["ts"]
    assert c["board_ratification"]["by"] == m.full["board"] and c["board_ratification"]["at"]
    #  the words each side decided on
    assert "not taken apart again" in c["rollback_plan"] and "restored" not in c["rollback_plan"]
    #  rewritten after the two answers, it holds nothing
    path = m.CC._cca_path(r["cca_id"])
    kept = path.read_bytes()
    path.write_bytes(kept.replace(C1.encode(), C2.encode()))
    t.join(r, 403, ws=C2)
    path.write_bytes(kept)
    e = t.join(r)["entry"]
    assert e["at"] and e["approval_id"] == r["cca_id"] and e["by"]["account_id"] == m.rep["user_id"], e
    doc = json.loads(t.XW._path(t.mid).read_text(encoding="utf-8"))
    doc["entries"][0]["by"] = {"account_id": "someone-else"}
    t.XW._path(t.mid).write_text(json.dumps(doc), encoding="utf-8")
    with pytest.raises(t.XW.Rewritten):
        t.XW.entries(t.mid, m.rep)


def test_g180r2_page_the_asking_and_the_two_presses_are_rendered(tmp_path):
    """The Change Control page's form, the Board's row and the Command Centre's questions, by their own rendered tests."""
    from test_mvp_spine import _m02_vitest
    for rel in ("pages/enterprise/PutRightRequest.test.tsx", "pages/centre/Centre.test.tsx", "pages/centre/AuthorityRegister.test.tsx",
                "pages/enterprise/BoardOfDirectors.test.tsx"):
        cases = _m02_vitest(ROOT, rel, "", tmp_path)
        if cases is not None:
            assert cases and set(cases.values()) == {"passed"}, (rel, cases)
    assert "<PutRightRequest " in _read("apps/workstation-superapp/src/pages/enterprise/ChangeControlAgency.tsx")
