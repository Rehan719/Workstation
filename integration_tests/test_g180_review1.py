"""G180 REVIEW 1 - AUTHORITY AND ISOLATION: a sensitive record put right (migration.remediate_sensitive), driven over HTTP
with sign-in on.

    test_g180r1_who_       every pair of who files, who agrees and who confirms, by every route
    test_g180r1_one_       a platform with one administrator: the way that is open, or said plainly that there is none
    test_g180r1_between_   a mandate, a seat or an account that ends between the steps; a record put back; two at once
    test_g180r1_lock_      the last check of a permission and the write made on it are under one lock, in every act of
                           agentic_core/migration and agentic_core/org that writes on another person's permission
    test_g180r1_list_      the lists tell each person only what is theirs, and a store that does not read is said

Made-up people and records in this test's own data root; sign-in is set by monkeypatch in this process only."""
from __future__ import annotations

import json
import pathlib
import sys
import threading

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "integration_tests"))

from test_g145_living_remainders import DUTIES_ON, ON, _beat, _entity, _got, _order, scene  # noqa: E402,F401
from test_g164_owner_rulings import _doc, _soon, g60_client, move  # noqa: E402,F401
from test_mvp_spine import client  # noqa: E402,F401

KIND = "migration.remediate_sensitive"
C1, C2 = "ws-" + "a" * 20, "ws-" + "b" * 20


@pytest.fixture
def right(move):  # noqa: F811
    """The move's people, a mandate of rep's with one person's record waiting to be joined, and short ways to do each act."""
    from types import SimpleNamespace
    from agentic_core.migration import crosswalk as XW, execute as X, mandate as M
    m = move

    def account(who, **change):
        users = json.loads(m.store.read_text(encoding="utf-8"))
        users[m.full.get(who, who)].update(change)
        m.store.write_text(json.dumps(users), encoding="utf-8")

    def exception(mid, s):
        cands = [{"ws_id": w, "keys": {"exact_external_id": "E-9"}} for w in (C1, C2)]
        return XW.resolve(mid, "files", "person", s, {"exact_external_id": "E-9"}, cands)["exception"]["exception_id"]

    mid = M.make(_doc(), by=m.rep)["mandate_id"]
    base = f"/api/v1/migrations/{mid}"
    env = m.A.machine_environment()[0]
    uid = lambda k: f"{m.full[k]}-id"                                                             # noqa: E731

    def payload(x):
        return m.A.payload_for(KIND, [mid], environment=env, expires_at=_soon(), args=XW.merge_args(x, C1))

    def ops(k, x, status=200):
        r = m.post(k, "/api/v1/ops/approvals", {"action_id": KIND, "targets": [mid], "args": XW.merge_args(x, C1),
                                                "environment": env, "expires_at": _soon()}, status)
        return r["cca_id"] if status == 200 else r["detail"]

    def by_hand(k, x):                                    # Change Control's own form, the payload written out
        return m.post(k, "/api/v1/cca/submit", {
            "title": f"Standing approval: {KIND}", "change_type": "migration_consequential", "affected_systems": ["ops.approvals"],
            "description": m.A.description_of(payload(x)), "rationale": "made-up", "rollback_plan": "made-up",
            "submitted_by": "somebody else"})["cca_id"]

    def page(k, x, status=200):
        r = m.post(k, f"{base}/approvals", {"exception_id": x, "ws_id": C1}, status)
        return r["request"]["cca_id"] if status == 200 else r["detail"]

    def yes(k, cid, word="approved"):
        p, _w = m.A.payload_of(m.CC._load_change(cid))
        return m.c.post(f"{base}/approvals/{cid}/decide", headers=m.H[k], json={"decision": word, "payload_sha256": m.A.digest(p)})

    def review(k, cid):
        return m.c.post(f"/api/v1/cca/{cid}/review", headers=m.H[k], json={
            "override_decision": "approved", "reviewer_notes": "made-up", "board_ratification_requested": True})

    def confirm(k, cid):
        return m.c.post(f"/api/v1/board/ratifications/{cid}", headers=m.H[k], json={
            "decision": "ratify", "notes": "made-up", "on_owner_direction": True})

    def join(cid, x, k="rep"):
        return m.c.post(f"{base}/crosswalk/decide", headers=m.H[k], json={"exception_id": x, "ws_id": C1, "approval_id": cid})
    joined = lambda s: XW.current(mid, "files", "person", s) is not None                          # noqa: E731

    def way(k="rep"):
        r = m.c.get(f"{base}/centre", headers=m.H[k])
        assert r.status_code == 200, r.text[:300]
        return r.json()
    return SimpleNamespace(m=m, mid=mid, base=base, account=account, exception=exception, ops=ops, by_hand=by_hand, page=page,
                           yes=yes, review=review, confirm=confirm, join=join, joined=joined, way=way, uid=uid, XW=XW, X=X, M=M,
                           CC=m.CC, A=m.A, listed=lambda: {a["id"]: a for a in m.c.get(
                               f"{base}/approvals", headers=m.H["rep"]).json()["approvals"]})


def _only(r, *admins):
    """These are the platform's administrators, and nobody else is."""
    for k in ("admin", "board", "filer", "rep", "a"):
        r.account(k, role="admin" if k in admins else "user")


# ══ who files, who agrees, who confirms ═════════════════════════════════════════════════════════════════════════════════
@pytest.mark.parametrize("rep_is_admin", [False, True])
def test_g180r1_who_only_two_people_neither_the_filer_join_a_persons_record(right, rep_is_admin):
    """Each of five people files (an administrator by the operations route, anybody by Change Control's own form), each tries
    the customer's yes at the page and at Change Control's door, each tries to confirm. A record is joined only where the
    representative said yes, an administrator who is not they confirmed, and neither filed it."""
    r = right
    people = ("rep", "a", "board", "filer")
    r.account("rep", role="admin" if rep_is_admin else "user")
    r.account("a", account_kind="child")                          # a child's account, and another person's
    n = 0
    for files in people:
        for route in ("ops", "by_hand"):
            admin = files in ("board", "filer") or (files == "rep" and rep_is_admin)
            if route == "ops" and (not admin or files == "rep"):
                continue
            n += 1
            s = f"MADE-UP-{rep_is_admin}-{n}"
            x = r.exception(r.mid, s)
            cid = getattr(r, route)(files, x)
            for who in people:
                if who != "rep":
                    assert r.yes(who, cid).status_code in (403, 404), ("the customer's yes", files, who)
                    assert r.review(who, cid).status_code in (403, 404), ("Change Control's door", files, who)
            for who in people:
                assert r.confirm(who, cid).status_code in (403, 404, 409), ("the Board before the customer", files, who)
            assert r.CC._load_change(cid)["status"] == "submitted", (files, route)
            if files == "rep":
                for act in (r.yes, r.review):
                    assert act("rep", cid).status_code == 403, "the representative decided their own filing"
                assert r.listed()[cid]["yours"] is False
                continue
            #  their yes, at the page, or (an administrator) at Change Control's door
            got = r.review("rep", cid) if rep_is_admin and route == "ops" else r.yes("rep", cid)
            assert got.status_code == 200, got.text[:300]
            assert r.yes("rep", cid).status_code == 404, "said twice"
            assert r.join(cid, x).status_code == 403
            for who in ("rep", "a", files):
                assert r.confirm(who, cid).status_code in (403, 404), ("confirmed", files, who)
            assert r.join(cid, x).status_code == 403 and not r.joined(s), (files, route)
            other = "filer" if files == "board" else "board"
            assert r.confirm(other, cid).status_code == 200
            assert r.confirm(other, cid).status_code == 409, "confirmed twice"
            for who in ("a", other):
                assert r.join(cid, x, who).status_code in (403, 404), ("the act", who)
            y = r.exception(r.mid, s + "-another")
            assert r.join(cid, y).status_code == 403 and not r.joined(s + "-another"), "one person's yes joined another"
            got = r.join(cid, x)
            assert got.status_code == 200 and r.joined(s), got.text[:300]
    assert n >= 5


# ══ one administrator ═══════════════════════════════════════════════════════════════════════════════════════════════════
def test_g180r1_one_administrator_the_representative_asks_and_that_administrator_confirms(right):
    """O1 the one administrator files it: refused before anything is written, and told the way that is open; O2 the page says
    the same and offers the asking; the representative asks, says yes for their own side, and nothing is done until the
    administrator, another person, confirms; O3 filed by that administrator by Change Control's form, it can never be
    confirmed by them, and the refusal says the way; asked for again, a request they can confirm is filed; O4 a second
    administrator before the act: the three-person rule holds again; O5 the yes and the confirming are never one person's."""
    r = right
    _only(r, "board")
    s = "MADE-UP-ONE-1"
    x = r.exception(r.mid, s)
    before = {p.name for p in r.CC._CCA_STORE.glob("*.json")}
    said = r.ops("board", x, 409)                                                                 # O1
    assert said["refused"] == "nobody_to_confirm" and r.X.ALONE_SAID in said["reason"], said
    assert {p.name for p in r.CC._CCA_STORE.glob("*.json")} == before, "O1: a refusal filed it"
    dead = r.by_hand("board", x)                                                                  # O3
    assert r.yes("rep", dead).status_code == 200
    got = r.confirm("board", dead)
    assert got.status_code == 403 and r.X.ALONE_SAID in got.json()["detail"], got.text[:300]
    from agentic_core.api import waiting as W
    board = {"username": r.m.full["board"], "user_id": r.uid("board"), "role": "admin"}
    assert dead not in {i["cca_id"] for i in W._changes(board)[0]}, "O3: listed as theirs to confirm"
    stuck = r.by_hand("board", x)
    from agentic_core.migration import centre as CE
    seen = r.way()                                                                                # O2
    assert seen["exceptions"]["join"] == {"ask": True, "ids": False, "basis": CE.BASIS["join_ask"]}
    assert CE.vocabulary_problems({k: v for k, v in seen.items() if k != "api"}) == []
    row = seen["exceptions"]["crosswalk"][0]
    assert row["needs_both"] is True and row["candidate_ids"] == [C1, C2]
    cid = r.page("rep", x)
    assert cid not in (stuck, dead) and r.page("rep", x) == cid, "O3: answered with one nobody can confirm, or filed twice"
    assert r.listed()[cid]["asked_by_you"] is True and r.listed()[stuck]["asked_by_you"] is False
    assert r.listed()[cid]["yours"] is True and r.join(cid, x).status_code == 403
    assert r.confirm("board", cid).status_code == 409, "the Board before the customer"
    assert r.yes("rep", cid).status_code == 200 and r.join(cid, x).status_code == 403
    assert r.confirm("rep", cid).status_code == 403 and r.confirm("a", cid).status_code == 403    # O5
    assert cid in {i["cca_id"] for i in W._changes(board)[0]}, "it waits on the administrator, who is not told"
    assert r.confirm("board", cid).status_code == 200
    r.account("filer", role="admin")                                                              # O4
    got = r.join(cid, x)
    assert got.status_code == 403 and "filed it" in got.json()["detail"] and not r.joined(s), "O4"
    assert r.way()["exceptions"]["join"]["ask"] is False and r.X.FILED_APART_SAID in r.page("rep", r.exception(r.mid, s + "b"), 409)
    r.account("filer", role="user")
    assert r.join(cid, x).status_code == 200 and r.joined(s)


def test_g180r1_one_administrator_who_is_the_representative_is_told_there_is_no_way_and_never_stands_for_both(right):
    """D1 the only administrator is the customer's representative: the page and each route say that nobody can confirm it, and
    how it can go on; whatever is filed, they never say both. D2 nor with an AI tester's or a suspended administrator's
    account beside them. D3 another administrator in standing: the representative asks, that one confirms, they never do."""
    from agentic_core.auth import testers
    r = right
    _only(r, "rep")
    s = "MADE-UP-SAME-1"
    x = r.exception(r.mid, s)
    for beside in ({}, {"role": "admin", "suspended": True}, {"role": "admin", testers.TESTER_ROLE_FIELD: testers.OWNER_ROLE,
                                                             testers.SYNTHETIC: True}):
        r.account("board", **beside)
        join = r.way()["exceptions"]["join"]
        assert join["ask"] is False and "nobody but you is an administrator" in join["basis"], (beside, join)
        #  and what can be done, on the page and in the refusal; no ids to give an administrator who could not file it
        assert join["ids"] is False and all("name a second administrator" in w for w in (join["basis"], r.X.NOBODY_SAID)), join
        assert r.X.NOBODY_SAID in r.page("rep", x, 409) and r.X.NOBODY_SAID in r.ops("rep", x, 409)["reason"], beside
        r.account("board", role="user", suspended=False, **{testers.TESTER_ROLE_FIELD: None, testers.SYNTHETIC: None})
    #  filed by hand by themselves and by another person: they may say yes to the other's, and never confirm either
    for by in ("rep", "a"):
        cid = r.by_hand(by, x)
        said = r.yes("rep", cid)
        assert said.status_code == (403 if by == "rep" else 200), (by, said.text[:300])
        if by == "rep":
            assert r.X.NOBODY_SAID in said.json()["detail"] and r.review("rep", cid).status_code == 403, "one person, one door"
        assert r.confirm("rep", cid).status_code in (403, 409) and r.join(cid, x).status_code == 403, by
    assert not r.joined(s)
    r.account("board", role="admin")                                                              # D3
    cid = r.page("rep", x)
    assert r.yes("rep", cid).status_code == 200 and r.confirm("rep", cid).status_code == 403
    assert r.join(cid, x).status_code == 403 and r.confirm("board", cid).status_code == 200
    assert r.join(cid, x).status_code == 200 and r.joined(s)


# ══ what ends between the steps ═════════════════════════════════════════════════════════════════════════════════════════
@pytest.mark.parametrize("gone", ["the Board's seat", "the Board's account", "a tester's mark", "the representative's account",
                                  "the mandate", "the mandate, once the approval was read", "sign-in"])
def test_g180r1_between_the_steps_something_ends_and_nothing_is_joined(right, gone):
    """Both agreed; then one of them, the mandate or sign-in ends, the last moment included (between the approval's reading
    and the write): refused, nothing joined, and the approval is not spent."""
    from agentic_core.auth import testers
    r = right
    s = "MADE-UP-ENDS-1"
    x = r.exception(r.mid, s)
    cid = r.ops("filer", x)
    assert r.yes("rep", cid).status_code == 200 and r.confirm("board", cid).status_code == 200
    revoke = lambda: r.M.revoke(r.mid, by=r.m.rep, reason="made-up")                              # noqa: E731
    if gone == "the Board's seat":
        r.account("board", role="user")
    elif gone == "the Board's account":
        r.account("board", suspended=True)
    elif gone == "a tester's mark":
        r.account("board", **{testers.TESTER_ROLE_FIELD: testers.OWNER_ROLE})
    elif gone == "the representative's account":
        r.account("rep", suspended=True)
    elif gone == "the mandate":
        revoke()
    elif gone == "sign-in":
        r.m.mp.setenv("AUTH_ENABLED", "false")
    else:
        real, seen = r.XW._approved_merge, []

        def then(*a, **k):
            real(*a, **k)
            if not seen:
                seen.append(1)
                revoke()
        r.m.mp.setattr(r.XW, "_approved_merge", then)
    with pytest.raises(r.XW.Refused) as e:                       # the act itself, whatever the door says first
        r.XW.decide(r.mid, x, C1, by=r.m.rep, approval_id=cid)
    assert e.value.status == 403 and not r.joined(s), (gone, str(e.value))
    trail = json.dumps(r.CC._load_change(cid)["audit_trail"])
    assert r.A.USED_EVENT not in trail, (gone, "a refusal spent it")


def test_g180r1_between_a_crosswalk_put_back_does_not_make_a_used_approval_good_and_two_at_once_join_once(right):
    """P1 two joins at one moment: one entry; P2 the crosswalk's file from before the join put back whole: the used approval
    joins nothing again; P3 a source record erased since: no yes is offered to it and it is joined to nobody."""
    r = right
    s = "MADE-UP-BACK-1"
    x = r.exception(r.mid, s)
    cid = r.ops("filer", x)
    assert r.yes("rep", cid).status_code == 200 and r.confirm("board", cid).status_code == 200
    before = r.XW._path(r.mid).read_bytes()
    out, gate, real, once = [], threading.Barrier(2), r.XW._approved_merge, threading.local()

    def meet(*a, **k):
        got = real(*a, **k)
        if not getattr(once, "met", False):
            once.met = True
            gate.wait(20)
        return got
    with r.m.mp.context() as mp:
        mp.setattr(r.XW, "_approved_merge", meet)

        def go():
            try:
                out.append(r.XW.decide(r.mid, x, C1, by=r.m.rep, approval_id=cid)["ws_id"])
            except r.XW.Refused as e:
                out.append(str(e))
        pair = [threading.Thread(target=go) for _ in "ab"]
        [t.start() for t in pair]
        [t.join() for t in pair]
    assert sorted(o == C1 for o in out) == [False, True], ("P1", out)
    r.XW._path(r.mid).write_bytes(before)
    got = r.join(cid, x)
    assert got.status_code == 403 and "used" in got.json()["detail"] and not r.joined(s), ("P2", got.text[:300])
    #  P4 - cut off after the join is written and before its use is marked: the crosswalk's own record holds the use
    import json
    z = r.exception(r.mid, s + "-4")
    cid = r.ops("filer", z)
    assert r.yes("rep", cid).status_code == 200 and r.confirm("board", cid).status_code == 200
    with r.m.mp.context() as mp:
        mp.setattr(r.A, "claim_exact", lambda ex: (_ for _ in ()).throw(OSError(28, "No space left on device")))
        assert r.join(cid, z).status_code == 200, "P4: a join that was made was said not to be"
    doc = json.loads(r.XW._path(r.mid).read_text(encoding="utf-8"))
    next(e for e in doc["exceptions"] if e["exception_id"] == z)["state"] = "open"
    r.XW._path(r.mid).write_text(json.dumps(doc), encoding="utf-8")
    got = r.join(cid, z)
    assert got.status_code == 403 and "used in this crosswalk already" in got.json()["detail"], ("P4", got.text[:300])
    y = r.exception(r.mid, s + "-2")                                                              # P3
    cid = r.ops("filer", y)
    r.XW.erase_hook(r.mid, [s + "-2"], {"journal_id": "j-made-up"}, "made-up erasure")
    assert r.listed()[cid]["what"]["open"] is False, "P3: a yes offered to an erased person's record"
    assert r.yes("rep", cid).status_code == 200 and r.confirm("board", cid).status_code == 200
    n = len(r.XW.entries(r.mid, r.m.rep))
    got = r.join(cid, y)
    assert got.status_code == 409 and "erased" in got.json()["detail"] and len(r.XW.entries(r.mid, r.m.rep)) == n, got.text


# ══ what each person is shown ═══════════════════════════════════════════════════════════════════════════════════════════
def test_g180r1_list_each_person_is_shown_only_what_is_theirs(right):
    """L1 another business's representative, a child's account and an administrator with no grant meet the unknown id's own
    answer at every route of it, and no list of theirs names it; L2 the one waiting list does not tell a representative who
    filed one that it waits on them; L3 a crosswalk that does not read whole is said in the list, which still answers;
    L4 the way to a join is told to the representative, in one sentence with no name, id or count of anybody."""
    from agentic_core.api import _waiting_people as WP
    from agentic_core import holds
    r = right
    m = r.m
    other = {"username": m.full["a"], "user_id": r.uid("a"), "role": "user"}
    theirs = r.M.make(_doc(), by=other)["mandate_id"]
    r.account("a", account_kind="child")
    s = "MADE-UP-SHOWN-1"
    x = r.exception(r.mid, s)
    cid = r.ops("filer", x)
    unknown = "00000000-0000-4000-8000-000000000000"
    p, _w = m.A.payload_of(m.CC._load_change(cid))
    for k in ("a", "board"):
        for verb, path, body in (("GET", "approvals", None), ("GET", "centre", None),
                                 ("POST", "approvals", {"exception_id": x, "ws_id": C1}),
                                 ("POST", f"approvals/{cid}/decide", {"decision": "approved", "payload_sha256": m.A.digest(p)}),
                                 ("POST", "crosswalk/decide", {"exception_id": x, "ws_id": C1, "approval_id": cid})):
            a, b = (m.c.request(verb, f"/api/v1/migrations/{i}/{path}", headers=m.H[k], json=body) for i in (r.mid, unknown))
            assert a.status_code == b.status_code == 404 and a.json() == b.json(), ("L1", k, path, a.text[:200], b.text[:200])
        assert s not in m.c.get("/api/v1/cca", headers=m.H[k]).text
    for path in ("approvals", "centre"):
        assert cid not in m.c.get(f"/api/v1/migrations/{theirs}/{path}", headers=m.H["a"]).text, "L1"
    assert m.c.get(f"/api/v1/cca/{cid}", headers=m.H["a"]).status_code == 404, "L1: another's request read by its id"
    #  L4
    said = r.way()["exceptions"]["join"]["basis"]
    assert not any(ch.isdigit() for ch in said) and all(n not in said for n in m.full.values()), said
    #  L2
    mine = r.by_hand("rep", x)
    with m.mp.context() as mp:
        mp.setattr(holds, "is_open", lambda h, u: True)
        refs = [i["ref"] for i in WP._migrations(m.rep)[0]]
    assert cid in refs and mine not in refs, ("L2", refs)
    #  L3
    r.XW._path(r.mid).write_text('{"entries": [{"made": "up"}]}', encoding="utf-8")
    got = m.c.get(f"{r.base}/approvals", headers=m.H["rep"])
    assert got.status_code == 200, ("L3", got.status_code)
    row = {a["id"]: a for a in got.json()["approvals"]}[cid]
    assert row["what"]["open"] is False and "could not be read whole" in row["what"]["basis"], ("L3", row)


# ══ the last check and the write, under one lock ════════════════════════════════════════════════════════════════════════
def _open_now(*paths):
    """Which of these stores another thread could change at this moment (a permission ends by a write to one of them)."""
    from agentic_core.config import store_lock
    got = []

    def go():
        for p in paths:
            try:
                with store_lock(p, timeout=0.2):
                    got.append(pathlib.Path(p).name)
            except TimeoutError:
                pass
    t = threading.Thread(target=go)
    t.start()
    t.join()
    return got


@pytest.fixture
def locks(right):
    """watch(module, check, write): both wrapped, each noting which permission stores were open to others when it ran."""
    from agentic_core.auth import core
    r, seen = right, []
    paths = lambda: (r.M._file(r.mid), core._USER_STORE)                                          # noqa: E731

    def watch(mod, name, what, answer=...):
        real = getattr(mod, name)

        def told(*a, **k):
            seen.append((what, name, _open_now(*paths())))
            return real(*a, **k) if answer is ... else answer
        r.m.mp.setattr(mod, name, told)

    def held(act):
        """The act is made; its last check and every write after it had both stores shut."""
        seen.clear()
        act()
        last = max((i for i, (w, _n, _o) in enumerate(seen) if w == "check"), default=None)
        assert last is not None and any(w == "write" for w, _n, _o in seen[last:]), ("nothing was watched", seen)
        assert all(not o for _w, _n, o in seen[last:]), ("a permission could end between its last check and the write", seen)
    r.watch, r.held = watch, held
    return r


def test_g180r1_lock_no_agreement_ends_between_its_last_check_and_the_write(locks):
    """K1 a person's record joined; K2 a crosswalk re-sealed, its approval used once; K3 a function's authority: authorised,
    transferred, reverted; K4 an exclusion's ledger; K5 an upload released, its approval used once: at the last check and at
    the write after it, neither the mandate nor an account can be changed by anybody else."""
    from agentic_core.migration import authority as AU, fidelity as FD, staging as ST
    r = locks
    m, mid = r.m, r.mid
    x = r.exception(mid, "MADE-UP-LOCK-1")                                                        # K1
    cid = r.ops("filer", x)
    assert r.yes("rep", cid).status_code == 200 and r.confirm("board", cid).status_code == 200
    r.watch(r.XW, "_approved_merge", "check")
    r.watch(r.XW, "_write", "write")
    r.held(lambda: r.XW.decide(mid, x, C1, by=m.rep, approval_id=cid))
    #  K2 - an entry made before the seals; the yes is made up here, its reading is K1's
    from agentic_core import config
    used = []
    with m.mp.context() as mp:
        mp.setattr(r.XW, "unsealed", lambda *a, **k: [r.XW._read(mid)["entries"][0]["entry_id"]])
        mp.setattr(r.XW, "check_chain", lambda _mid, doc, *a, **k: doc)
        mp.setattr(m.A, "authorise", lambda ex: {"approver": {"user_id": r.uid("rep")}, "ratifier": {"user_id": r.uid("board")}})
        mp.setattr(m.A, "claim_exact", lambda ex: used.append(ex["approval_id"]))
        mp.setattr(m.A, "refuse_used", lambda ex: None)
        real, plain = r.XW._approved_reseal, config.atomic_write_json
        r.watch(r.XW, "_approved_reseal", "check")
        r.watch(config, "atomic_write_json", "write")
        r.held(lambda: r.XW.reseal(mid, by=m.rep, reason="made-up", approval_id="cca-made-up"))
        m.mp.setattr(r.XW, "_approved_reseal", real)
        m.mp.setattr(config, "atomic_write_json", plain)
    assert used == ["cca-made-up"], "K2: the re-seal did not take its approval's single use"
    AU.register(mid, "invoice", "source", by=m.rep)                                               # K3
    AU.plan_function(mid, "issue invoices", ["invoice"], by=m.rep)
    for to in ("staged", "verified", "parallel"):
        AU.advance(mid, "issue invoices", to, by=m.rep)
    m.mp.setattr(AU, "_cutover_refusal", lambda *a: None)
    r.watch(AU, "_agreement_lost", "check", None)
    r.watch(AU, "_write", "write")
    r.held(lambda: AU.advance(mid, "issue invoices", "authorised", by=m.rep, approval_id="cca-1"))
    r.held(lambda: AU.advance(mid, "issue invoices", "transferred", by=m.rep))
    r.held(lambda: AU.revert(mid, "issue invoices", "cca-2", by=m.rep))
    r.watch(FD, "_exclusion_refusal", "check", None)                                              # K4
    r.watch(FD, "_write", "write")
    r.held(lambda: FD.account(mid, "files", "snap-1", ["a", "b"], {"approved_exclusion": ["a"], FD.DISPOSITIONS[0]: ["b"]},
                              by=m.rep, approval_id="cca-3"))
    ST._write(mid, {**ST._read(mid), "items": {k: {"zone": "quarantine", "verdict": "held", "sha256": k * 32, "ext": ".csv"}
                                               for k in ("i1", "i2")}})                           # K5
    m.mp.setattr(m.A, "authorise", lambda ex: {"approver": {"user_id": r.uid("rep")}, "ratifier": None})
    m.mp.setattr(ST, "_to_raw", lambda *a: None)
    m.mp.setattr(ST, "item_view", lambda *a: None)
    r.watch(r.X, "_standing", "check")
    r.watch(ST, "_write", "write")
    r.held(lambda: ST.release(mid, "i1", "cca-4"))
    first, n = r.X._standing, []

    def another_takes_it(*a, **k):                        # a second release of the same yes, between the two readings
        if not n:
            n.append(1)
            ST.release(mid, "i1", "cca-5")
        return first(*a, **k)
    m.mp.setattr(r.X, "_standing", another_takes_it)
    with pytest.raises(ST.Refused, match="used for a release"):
        ST.release(mid, "i2", "cca-5")
    assert "release" not in ST._read(mid)["items"]["i2"], "K5: one yes released two uploads"


def test_g180r1_lock_a_business_is_made_live_with_both_permissions_shut(locks):
    """V1 the last reading of both who agreed, and the entity's write after it, with the mandate and the accounts shut."""
    import uuid
    from agentic_core.api import genesis as GN, vsb as V
    from agentic_core.migration import blueprint as BP
    from test_g164_owner_rulings import _blueprint
    r, m, own = locks, locks.m, f"vsb-{uuid.uuid4().hex[:10]}"
    V._save_vsb({"vsb_id": own, "name": "G180 made-up existing business", "owner_id": m.rep["username"],
                 "owner_account_id": m.rep["user_id"], "stage": "launch", "status": "operating", "created_at": "2026-12-01T00:00:00Z"})
    mid = r.mid = r.M.make(_doc(target={"kind": "existing", "vsb_id": own}), by=m.rep)["mandate_id"]
    BP.approve(mid, BP.propose(mid, _blueprint(mid, "existing"), by=m.rep)["current"]["digest"], by=m.rep)
    GN.established_genesis(mid, m.rep)
    m.mp.setattr(r.M, "real_import_refusal", lambda: None)
    agreed = {"approver": {"user_id": r.uid("rep")}, "ratifier": {"user_id": r.uid("board")}}
    for name in ("authorise", "claim_exact"):
        m.mp.setattr(m.A, name, lambda ex: agreed)
    r.watch(r.X, "_standing", "check")
    r.watch(V, "_save_vsb", "write")
    r.held(lambda: r.X.activate(mid, own, "cca-made-up", by=m.rep))
    assert not V.is_restricted(own)


@pytest.mark.parametrize("gone", ["the mandate", "the representative", "the Board's seat"])
def test_g180r1_lock_a_step_and_a_batch_stop_at_the_record_where_a_permission_ended(locks, gone):
    """S1 the mandate or a person ends while a step is writing its records: the record in hand is whole, no later one is
    written, and the step and what follows it stop, in words; S2 so does an import into the restricted business (its
    messages too); S3 each record is written with both stores shut."""
    from agentic_core.migration import assimilate as AS, blueprint as BP, staging as ST
    r = locks
    m, mid, wrote = r.m, r.mid, []

    def ends():
        if gone == "the mandate":
            r.M.revoke(mid, by=m.rep, reason="made-up")
        elif gone == "the representative":
            r.account("rep", suspended=True)
        else:
            r.account("board", role="user")

    def write(ref, _values):
        assert _open_now(r.M._file(mid), m.store) == [], "S3"
        wrote.append(ref)
        if len(wrote) == 2:
            ends()
    version = r.M.current(mid)["versions"][-1]["version"]

    def step(sid, after, **k):
        return {"step_id": sid, "autonomy": "A2", "kind": KIND, "op": "import", "dataset": None, "version": version, "after": after,
                "digest": "sha256:" + "a" * 64, "approval_id": "cca-made-up", "state": "queued", "attempts": 0, "reason": None, **k}
    doc = r.X._read(mid)
    doc["steps"] = {"load": step("load", [], records=[{"source_ref": f"up-{i}", "values": {}} for i in range(5)]),
                    "next": step("next", ["load"], records=[])}
    r.X._write(mid, doc)
    m.mp.setattr(m.A, "authorise", lambda ex: {"approver": {"user_id": r.uid("rep")}, "ratifier": {"user_id": r.uid("board")}})
    st = r.X.run_step(mid, "load", write=write)                                                   # S1
    assert wrote == ["up-0", "up-1"] and st["state"] == "stopped_by_authority" and st["reason"], (wrote, st)
    assert st["actual"]["rows"] == 2 and r.X._read(mid)["steps"]["next"]["state"] == "stopped_by_authority"
    if gone == "the Board's seat":
        return                                            # an import is under the representative's mandate alone
    for kind in ("person", "message"):                                                            # S2
        if gone == "the representative":
            r.account("rep", suspended=False)
        mid = r.mid = r.M.make(_doc(), by=m.rep)["mandate_id"]
        wrote.clear()
        with m.mp.context() as mp:
            mp.setattr(AS, "_target", lambda *a: {"vsb_id": "vsb-made-up"})
            #  G193 (FU-3580), on purpose: the blueprint's approval is read again at each record (its end: test_g193_money.py)
            mp.setattr(BP, "approved", lambda i: {"digest": "made-up"})
            mp.setattr(ST, "require_validated", lambda i, ref: {"values": {"channel": ref[-1], "author": "x"}})
            for name, answer in (("_refusal", None), ("_admit", None), ("_after", None), ("_mapped", "ch"), ("_person_ws", "ws")):
                mp.setattr(AS, name, lambda *a, answer=answer, **k: answer)
            mp.setattr(AS, "_label_of", lambda *a: "made-up")
            mp.setattr(AS, "MESSAGES_PER_WRITE", 1)
            mp.setattr(AS, "_write_one", lambda t, i, o, ref, *a: write(ref, None))
            mp.setattr(AS, "_flush_messages", lambda t, i, ch, rows, by: (write(rows[0]["source_ref"], None), len(rows))[1])
            got = AS.batch(mid, kind, [f"up-{i}" for i in range(5)], by=m.rep)
        assert wrote == ["up-0", "up-1"] and got["written"] == 2, ("S2", kind, wrote, got)
        assert sorted(x["source_ref"] for x in got["refused"]) == ["up-2", "up-3", "up-4"] and all(x["why"] for x in got["refused"])


def test_g180r1_lock_a_seats_draft_is_delivered_with_the_order_and_its_giver_shut(client, scene, monkeypatch):  # noqa: F811
    """D1 work opened on a standing order: started, taken by its commission and put on its assignment with the order's record
    and the accounts shut to others; D2 an order replaced between the reading and the start opens nothing; D3 work a person
    opened by hand whose opener is suspended while it composes is not delivered either."""
    from agentic_core.api import commissions as cm
    from agentic_core.auth import core, entity_service as es
    from agentic_core.org import assignments as A, role_run, standing_order
    W, jobs = scene
    vid, own = _entity(client, W)
    monkeypatch.setattr(standing_order, "_path", lambda v: W["tmp"] / "org" / v / "standing_order.json")
    _got(_order(client, own, vid, days=7))
    seen = []

    def watch(mod, name, real):
        def told(*a, **k):
            seen.append((name, _open_now(standing_order._path(vid), core._USER_STORE)))
            return real(*a, **k)
        return told
    start = cm.start_on_standing_order
    with monkeypatch.context() as mp:                                                             # D2
        mp.setattr(cm, "start_on_standing_order", lambda v, starts, now: start(v, [
            {**s, "seat_run": {**s["seat_run"], "standing_order": "so-another"}} for s in starts], now))
        _beat(jobs, DUTIES_ON)
    assert jobs.claim(["entity.commission"], switch_on=ON) is None, "D2"
    with monkeypatch.context() as mp:                                                             # D1
        mp.setattr(cm, "_write", watch(cm, "commission", cm._write))
        _beat(jobs, DUTIES_ON)
        assert seen and seen[-1] == ("commission", []), ("D1 the start", seen)
        job = jobs.claim(["entity.commission"], switch_on=ON)
        assert job, "D1: nothing was opened"
        seen.clear()
        mp.setattr(A, "_write", watch(A, "assignment", A._write))
        with es.running_as(es.live(vid)):
            role_run.run_job(job)
        assert ("commission", []) in seen and ("assignment", []) in seen and seen[0][1] == [], ("D1", seen)
    by_hand = {**job, "payload": {k: v for k, v in job["payload"].items() if k != "standing_order"}}     # D3
    assert role_run.order_refusal(by_hand) is None
    real, ann = core.is_suspended, W["N"]["ann_id"]
    monkeypatch.setattr(core, "is_suspended", lambda a: real(a) or (isinstance(a, dict) and a.get("user_id") == ann))
    assert "suspended" in str(role_run.order_refusal(by_hand)), "D3"
