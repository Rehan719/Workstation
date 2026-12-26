"""G164 review 2 - THE OWNER'S RULINGS OF 26 DECEMBER 2026, WHEN THE PROCESS STOPS HALF WAY, AND WHAT IS THEN SAID.

    test_g164r2_p184_  a role's duty survives a stop between any two writes, runs once, and never holds its role for good
    test_g164r2_p94_   a repair cut off by a full disk is not told as made, and asked again it goes on
    test_g164r2_p1610_ an administrator's yes never takes the customer's request away; the Board reads whose yes it has
    test_g164r2_p1210_ Phase 12's completion record is stated clause by clause

Made-up people, entities and records in this test's own data root; sign-in is set by monkeypatch in this process only.
No switch is flipped, nothing connects outward."""
from __future__ import annotations

import asyncio
import json
import pathlib
import re
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "integration_tests"))

from test_g145_living_remainders import (DUTIES_ON, ON, _beat, _duty_rows, _entity, _got, _order, _run_all, _vsb,  # noqa: E402,F401
                                         scene)
from test_g164_owner_rulings import _doc, g60_client, move, order  # noqa: E402,F401
from test_mvp_spine import client  # noqa: E402,F401


class Killed(BaseException):
    """The process stopped here: nothing after it ran."""


def _jobs_of(jobs):
    return [j for j in jobs.fold(jobs.read_rows()).values() if j["kind"] == "entity.commission"]


# ══ P18.4 ═══════════════════════════════════════════════════════════════════════════════════════════════════════════════
def test_g164r2_p184_a_stop_between_the_writes_loses_no_duty_and_runs_none_twice(client, scene, monkeypatch):  # noqa: F811
    """K1 the process stops after the commissions moved and before the assignments name their run: the jobs it queued run
    nothing, and the next beat opens each duty again, once; K2 it stops after a commission kept its draft and before the
    assignment did: the same job, claimed again, puts that draft on the assignment, composed once; K3 it stops after the
    assignment was delivered and before the job was finished: the second claim runs nothing, and the page says executed,
    never "never executed"."""
    from agentic_core.ai.native import native_engine
    from agentic_core.api import commissions as cm
    from agentic_core.org import assignments as A, role_duties, role_run
    W, jobs = scene
    vid, own = _entity(client, W)
    _got(_order(client, own, vid, days=7))
    real = A._write

    def die(v, rows):
        if any(r.get("run") for r in rows):
            raise Killed()
        real(v, rows)
    with monkeypatch.context() as m:                                                            # K1
        m.setattr(A, "_write", die)
        try:
            _beat(jobs, DUTIES_ON)
        except BaseException:                           # noqa: BLE001 - the made-up stop
            pass
    rows = _duty_rows(vid)
    assert rows and not any(a.get("run") for a in rows.values())
    states = {a["commission_id"]: cm.read_all()["commissions"][a["commission_id"]]["state"] for a in rows.values()}
    assert set(states.values()) == {"in_progress"}, "the stop did not fall between the two writes"
    assert jobs.claim(["entity.commission"], switch_on=ON) is None, "K1: a job no assignment names ran"
    assert role_duties.any_due() is True
    said = json.loads(role_duties.scheduled())          # the beat's job run again, its lease over (jobs.py's own guards)
    assert said["opened"] == len(rows), ("K1", said)
    rows = _duty_rows(vid)
    assert all(a.get("run") for a in rows.values()), ("K1: lost", [s for s, a in rows.items() if not a.get("run")])
    c = cm.read_all()["commissions"][rows["cascade_coo"]["commission_id"]]
    assert c["history"][-1]["evidence"]["job_id"] == c["seat_run"]["job_id"] == rows["cascade_coo"]["run"]["job_id"]
    assert c["history"][-1]["evidence"]["in_place_of"] != c["seat_run"]["job_id"]

    first = jobs.claim(["entity.commission"], switch_on=ON)                                      # K2
    aid = first["payload"]["assignment_id"]

    def dies(v, rows):
        if any(r.get("assignment_id") == aid and r.get("state") == "delivered" for r in rows):
            raise Killed()
        real(v, rows)
    with monkeypatch.context() as m:
        m.setattr(A, "_write", dies)
        with pytest.raises(BaseException):
            asyncio.run(jobs.run(first))
    com = cm.read_all()["commissions"][first["commission_id"]]
    kept = com["entity_artefact"]["text"]
    one = next(a for a in A.read_all(vid) if a["assignment_id"] == aid)
    assert com["state"] == "delivered" and one["state"] == "open"
    from agentic_core.auth import entity_service as es
    composed = []
    gen = native_engine.generate
    monkeypatch.setattr(native_engine, "generate", lambda *a, **k: (composed.append(a[1] if len(a) > 1 else ""), gen(*a, **k))[1])
    with es.running_as(es.live(vid)):                                          # the lease over, the same job again
        role_run.run_job(first)
    one = next(a for a in A.read_all(vid) if a["assignment_id"] == aid)
    assert one["state"] == "delivered" and "entity_commission" not in composed, ("K2: composed again", composed)
    assert one["composed_note"] == kept[:2000] if "composed_note" in one else one["output"]["composed_note"] == kept[:2000]
    assert len([h for h in cm.read_all()["commissions"][first["commission_id"]]["history"] if h["to"] == "delivered"]) == 1

    with monkeypatch.context() as m:                                                            # K3
        m.setattr(jobs, "fold", lambda r, f=jobs.fold: {**f(r), first["id"]: {
            **f(r)[first["id"]], "state": "failed", "reason": role_run.job_refusal(first)}})
        assert "delivered" in role_run.job_refusal(first)
        assert role_run.status(one)["said"] == role_run.EXECUTED, "K3"
    _run_all_but(jobs, first["id"])
    assert all(a["state"] == "delivered" for a in _duty_rows(vid).values())
    assert role_duties.any_due() is False


def _run_all_but(jobs, one):
    while True:
        j = jobs.claim(["entity.commission"], switch_on=ON)
        if j is None:
            return
        assert j["id"] != one
        out = asyncio.run(jobs.run(j))
        assert out["job"]["state"] == "done", out["job"].get("reason")


def test_g164r2_p184_a_duty_whose_run_ended_with_nothing_holds_its_role_in_its_own_period_only(client, scene, monkeypatch):  # noqa: F811
    """H1 the order withdrawn while its duties waited: none runs; in the same period none is run again; the next period's
    is due, whatever became of the last; H2 a job queue that cannot be read frees nothing; H3 a run still queued holds."""
    from agentic_core.org import comms, role_duties
    W, jobs = scene
    vid, own = _entity(client, W)
    _got(_order(client, own, vid, days=7))
    _beat(jobs, DUTIES_ON)

    def coo(at=None):
        with monkeypatch.context() as m:
            if at:
                m.setattr(role_duties, "period", lambda every, when=None: at)
            return next(r["state"] for r in role_duties.due(_vsb(vid), comms.Here(vid)) if r["seat_id"] == "cascade_coo")
    assert coo("2099-01") == "waiting", "H3"
    _got(_order(client, own, vid, given=False))
    assert jobs.claim(["entity.commission"], switch_on=ON) is None
    _got(_order(client, own, vid, days=7))
    n = len(_jobs_of(jobs))
    _beat(jobs, DUTIES_ON)
    assert len(_jobs_of(jobs)) == n and coo() == "filed", "H1: opened twice in its period"
    assert coo("2099-01") == "due", "H1: the role waits for good"
    with monkeypatch.context() as m:
        def unread():
            raise OSError("a made-up fault")
        m.setattr(jobs, "read_rows", unread)
        assert coo("2099-01") == "waiting", "H2"


def test_g164r2_p184_a_full_disk_leaves_the_order_as_it_was_and_says_so(order):  # noqa: F811
    """F1 a withdrawal the disk refuses says the order still stands and until when, and it does; an order it refuses says
    none stands; F2 an order written whose witness could not be is taken back: the giver is told none is given, and none
    stands later, when the witness can be written; F3 a file put back refuses nobody's erasure, and nothing stands on it."""
    from agentic_core import config
    SO, witness, here, v, mp, tmp = order
    me = here.owner_id

    def full(*a, **k):
        raise OSError(28, "No space left on device")

    def refused(act):
        with pytest.raises(SO.Refused) as e:
            act()
        assert e.value.status == 503
        return e.value.detail
    with mp.context() as m:
        m.setattr(config, "atomic_write_json", full)
        assert "no standing order stands" in refused(lambda: SO.give(v, me, here, {}, v, 7)), "F1"
    assert SO.live(v) is None
    o = SO.give(v, me, here, {}, v, 7)
    with mp.context() as m:
        m.setattr(config, "atomic_write_json", full)
        said = refused(lambda: SO.withdraw(v, me, here, {}))
    assert "still stands until " + o["until"] in said and SO.live(v)["order_id"] == o["order_id"], ("F1", said)
    SO.withdraw(v, me, here, {})

    far = tmp / "witness_disk"                                                                  # F2
    far.mkdir()
    mp.setenv(witness.SETTING, str(far))
    assert SO.live(v) is None
    with mp.context() as m:
        m.setattr(witness, "_write", lambda *a: (_ for _ in ()).throw(witness.Broken("its witness could not be written")))
        assert "no standing order is given" in refused(lambda: SO.give(v, me, here, {}, v, 7)), "F2"
    for restart in (False, True):
        if restart:
            witness._SEEN.clear()
        assert SO.live(v) is None and SO.shown(v)["said"] == SO.SAID_NONE, ("F2: it stood later", restart)

    SO.give(v, me, here, {}, v, 7)                                                              # F3
    given = SO._path(v).read_bytes()
    SO.withdraw(v, me, here, {})
    SO._path(v).write_bytes(given)
    from agentic_core.org import comms
    mp.setattr(comms, "_entities_here", lambda: [SO._path(v).parent])
    assert SO.erase(me) >= 1 and me not in SO._path(v).read_text(encoding="utf-8"), "F3"
    assert SO.live(v) is None and SO.shown(v)["said"] == SO.SAID_UNREAD, "F3: an erasure made it stand"


# ══ P9.4 ════════════════════════════════════════════════════════════════════════════════════════════════════════════════
@pytest.mark.parametrize("what", ["head", "keys"])
def test_g164r2_p94_a_repair_cut_off_by_a_full_disk_is_not_told_and_goes_on(monkeypatch, tmp_path, what):
    """D1 the disk refuses a write half way: the refusal says the repair was not finished (never "nothing was changed"),
    nobody is told it was made, and every message is as it was; D2 asked again it is made, told once with who and when,
    and nothing is posted twice; D3 a repair whose last mark alone was lost is told, as the channel is whole."""
    from types import SimpleNamespace
    from agentic_core.org import comms
    org, b, c = tmp_path / "org", "acct-g164r2-b", "acct-g164r2-c"
    monkeypatch.setattr(comms, "_channels_path", lambda v: org / v / "channels.json")
    monkeypatch.setattr(comms, "_messages_path", lambda v, i: org / v / "messages" / f"{i}.json")
    here = SimpleNamespace(ids={b, c}, board=set(), owner_id=None, vsb={}, label=lambda a: f"label of {a[-1]}")
    v, ch = "vsb-" + "d" * 10, {"channel_id": "ch-" + "a" * 12, "kind": "direct", "members": [b, c]}
    (org / v).mkdir(parents=True)
    (org / v / "channels.json").write_text(json.dumps({"channels": [ch]}), encoding="utf-8")
    comms.post(v, ch, b, here, "made-up one", "k-1", None, False, [])
    comms.post(v, ch, c, here, "made-up two", "k-2", None, False, [])
    log = comms.open_log(v, ch["channel_id"])
    segs = lambda: [p.read_bytes() for p in sorted((log.dir / "seg").glob("*.json"))]            # noqa: E731
    was = segs()
    torn = log.head_path if what == "head" else sorted((log.dir / "keys").glob("*.json"))[0]
    torn.write_bytes(b'{"seq": 2')
    real = comms._write

    def full(p, d):
        if p == torn:
            raise comms.Refused(503, f"{p.name} could not be written (OSError); nothing was changed.")
        real(p, d)
    with monkeypatch.context() as m:                                                            # D1
        m.setattr(comms, "_write", full)
        with pytest.raises(comms.Refused) as e:
            comms.repair_channel(v, ch["channel_id"], c, here, 2)
    assert e.value.status == 503 and "was not finished" in e.value.detail and "nothing was changed" not in e.value.detail
    assert log.last_repair() is None and segs() == was, "D1: told a repair that was not made"
    assert comms.repair_channel(v, ch["channel_id"], b, here, 2)["last"] == 2                   # D2
    assert log.last_repair()["by"] == b and segs() == was
    for who, words, key in ((b, "made-up one", "k-1"), (c, "made-up two", "k-2")):
        comms.post(v, ch, who, here, words, key, None, False, [])
    assert [m["body"] for m in log.all_messages(log.head())] == ["made-up one", "made-up two"], "D2: stored twice"
    rep = json.loads((log.dir / log.REPAIRS).read_text(encoding="utf-8"))                       # D3
    assert [r["finished"] for r in rep["repairs"]] == [False, True]
    rep["repairs"][-1]["finished"] = False
    (log.dir / log.REPAIRS).write_text(json.dumps(rep), encoding="utf-8")
    assert log.last_repair()["by"] == b, "D3"


# ══ P16.10 ══════════════════════════════════════════════════════════════════════════════════════════════════════════════
def test_g164r2_p1610_an_administrators_yes_never_takes_the_customers_request_away(move):  # noqa: F811
    """A1 an administrator who is not the representative cannot approve a cutover: refused in words that say who must, and
    the request goes on waiting on the representative's page; A2 they may still reject one; A3 the Board's queue says whose
    yes it has and that both must agree; A5 the one waiting list tells each their own half; A4 another customer, a representative too, reads and decides nothing of it."""
    from agentic_core.migration import mandate as M
    m, CC = move, move.CC
    mid = M.make(_doc(), by=m.rep)["mandate_id"]
    base, fn = f"/api/v1/migrations/{mid}", "issue invoices"
    m.post("rep", f"{base}/authority/register", {"object_type": "invoice"})
    m.post("rep", f"{base}/authority/plan", {"function": fn, "object_types": ["invoice"]})
    for to in ("staged", "verified", "parallel"):
        m.post("rep", f"{base}/authority/advance", {"function": fn, "to": to})
    ask = lambda: m.post("rep", f"{base}/approvals", {"function": fn, "direction": "forward"})["request"]        # noqa: E731
    waits = lambda: [w["id"] for w in m.c.get(f"{base}/approvals", headers=m.H["rep"]).json()["approvals"]       # noqa: E731
                     if w.get("yours")]
    r = ask()
    for extra in ({"board_ratification_requested": True}, {"owner_decision_acknowledged": True}):
        got = m.post("board", f"/api/v1/cca/{r['cca_id']}/review", {"override_decision": "approved",
                                                                    "reviewer_notes": "made-up", **extra}, 403)
        assert "representative" in got["detail"] and "Nothing was changed" in got["detail"], ("A1", got)
    assert CC._load_change(r["cca_id"])["status"] == "submitted" and waits() == [r["cca_id"]], "A1: it left their page"
    from agentic_core.api import _waiting_people as WP, waiting as W                             # A5 (the join)
    from agentic_core import holds
    with m.mp.context() as mp:
        mp.setattr(holds, "is_open", lambda h, u: True)
        listed = [i["ref"] for i in WP._migrations(m.rep)[0]]
    assert r["cca_id"] in listed, ("A5: the one waiting list does not tell the representative", listed)
    admin = {"username": m.full["board"], "user_id": f"{m.full['board']}-id", "role": "admin"}
    on_admin = lambda: {i["cca_id"]: i["kind"] for i in W._changes(admin)[0]}                    # noqa: E731
    assert r["cca_id"] not in on_admin(), "A5: it tells an administrator that the customer's half waits on them"
    other = {"username": m.full["a"], "user_id": f"{m.full['a']}-id", "role": "user"}           # A4
    theirs = f"/api/v1/migrations/{M.make(_doc(), by=other)['mandate_id']}"
    assert m.c.get(f"{base}/approvals", headers=m.H["a"]).status_code == 404
    for url in (base, theirs):
        m.post("a", f"{url}/approvals/{r['cca_id']}/decide", {"decision": "approved", "payload_sha256": r["payload_sha256"]}, 404)
    m.post("a", f"{base}/authority/advance", {"function": fn, "to": "authorised", "approval_id": r["cca_id"]}, 404)
    assert r["cca_id"] not in m.c.get(f"{theirs}/approvals", headers=m.H["a"]).text, "A4"
    m.post("rep", f"{base}/approvals/{r['cca_id']}/decide", {"decision": "approved", "payload_sha256": r["payload_sha256"]})
    row = next(x for x in m.c.get("/api/v1/board/ratifications", headers=m.H["board"]).json()["pending"]
               if x["cca_id"] == r["cca_id"])
    assert row["decision_source"] == CC.REPRESENTATIVE_SOURCE and "both must agree" in row["both_must_agree"], "A3"
    assert on_admin()[r["cca_id"]] == "ratification", "A5: the Board's half is not on the list"
    m.ratify("board", r["cca_id"], decision="refuse")
    r = ask()                                                                                   # A2
    m.post("board", f"/api/v1/cca/{r['cca_id']}/review", {"override_decision": "rejected", "reviewer_notes": "made-up",
                                                          "owner_decision_acknowledged": True})
    assert CC._load_change(r["cca_id"])["status"] == "rejected"


# ══ P12.10 ══════════════════════════════════════════════════════════════════════════════════════════════════════════════
def test_g164r2_p1210_phase_12s_completion_record_is_stated_clause_by_clause():
    """P12.10 clause (3), "states per clause": every numbered clause of P12.1 to P12.10, as the plan numbers them, has its
    row under the five headings; none is production-activated; each guard named is a test or a page's test in the tree."""
    doc = (ROOT / "docs/ACCELERATION_OPTIONS.md").read_text(encoding="utf-8")
    plan = (ROOT / "docs/FABLE_DELIVERY_PROMPT.md").read_text(encoding="utf-8").replace("\r\n", "\n")
    want = []
    for n in range(1, 11):
        item = plan[re.search(rf"^ P12\.{n} ", plan, re.M).start():]
        clauses = item[item.index("CLAUSES:"):item.index("ACCEPT:")]
        k = 1
        while re.search(rf"\({k}\)", clauses):
            want.append((f"P12.{n}", str(k)))
            k += 1
    rows = [[c.strip() for c in ln.strip("|").split("|")] for ln in doc.splitlines() if re.match(r"^\| \(\d\) of P12\.\d+ ", ln)]
    assert [(re.match(r"\((\d)\) of (P12\.\d+)$", r[0]).group(2), r[0][1]) for r in rows] == want
    rows_now = {r["id"]: r["status"] for r in json.loads((ROOT / "docs/FOLLOWUPS.json").read_text(encoding="utf-8"))["items"]}
    said_open = [f for ln in doc.splitlines() if ln.startswith("|") for f in re.findall(r"FU-\d+", ln) if re.search(r"\bopen\b", ln)]
    assert all(rows_now[f] == "open" for f in said_open), ("a row said to be open is closed", said_open)
    tree = "".join(p.read_text(encoding="utf-8") for p in (ROOT / "integration_tests").glob("test_*.py"))
    for r in rows:
        assert len(r) == 6 and all(r) and r[5].startswith("no"), r[:2]
        named = re.findall(r"test_[a-z0-9_]+", r[3])
        assert named and all(f"def {t}" in tree for t in named), (r[0], named)
