"""G164 - THE OWNER'S RULINGS OF 26 DECEMBER 2026, BUILT (P18.4, P9.4, P16.16 beside P16.25; P14.14, P12.10, P15.14).

    test_g164_p184_    a standing order whose whole file is put back is refused (FU-3074's witness adopted)
    test_g164_p94_     only the people in a damaged channel repair it; the others are told; it is recorded (FU-3068)
    test_g164_p1610_   the final switch-over and going live need the customer's representative AND the Board (FU-3454)
    test_g164_review1_ the ways round these found by review 1, each closed
    test_g164_records_ each ruling recorded with its date and words, each mark only where its clauses are met

Made-up people, entities and records in this test's own data root; sign-in is set by monkeypatch in this process only.
No switch is flipped, nothing connects outward."""
from __future__ import annotations

import json
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
APP = ROOT / "apps/workstation-superapp/src"
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "integration_tests"))


from test_g42_entities import EA, EB, _in_force, g42  # noqa: E402,F401
from test_g82_organisation3 import _cut_off, _doors  # noqa: E402
from test_g60_heavy_tools import _blueprint, _doc, _people, _w464, g60_client  # noqa: E402,F401
from test_g17_org import _got  # noqa: E402
from test_g110b_duties import _beat  # noqa: E402
from test_g135_every_role_does_its_duty import DUTIES_ON, ON, scene  # noqa: E402,F401
from test_g145_living_remainders import _duty_rows, _entity, _order  # noqa: E402
from test_mvp_spine import client  # noqa: E402,F401


def _read(rel: str) -> str:
    return (ROOT / rel).read_bytes().decode("utf-8").replace("\r\n", "\n")


# ══ P18.4: a standing order's whole file put back (FU-3074's one call) ══════════════════════════════════════════════════
@pytest.fixture
def order(monkeypatch, tmp_path):
    from agentic_core.config import settings
    from agentic_core.interop import witness
    from agentic_core.org import standing_order as SO
    monkeypatch.setitem(settings.__dict__, "data_dir", str(tmp_path / "data"))
    monkeypatch.setenv("DATA_DIR", str(tmp_path / "data"))
    monkeypatch.delenv(witness.SETTING, raising=False)
    monkeypatch.setattr(witness, "_SEEN", {})
    monkeypatch.setattr(SO, "person_refusal", lambda u: None)
    monkeypatch.setattr(SO, "giver_refusal", lambda v, g: None)
    here = type("Here", (), {"owner_id": "acct-made-up"})()
    return SO, witness, here, "vsb-" + "a" * 10, monkeypatch, tmp_path


def test_g164_p184_an_older_standing_order_put_back_whole_opens_nothing_and_is_not_written_over(order):
    """W1 given, withdrawn, and the file from before the withdrawal put back: no order stands, the page says the record
    was not read, and giving or withdrawing one is refused with nothing written, while the platform runs with no
    setting; W2 across a restart it is seen only with the witness folder on another disk; W3 the true file back, the
    owner gives an order again; W4 a file of before the witness (no revision) still reads, and its first write starts
    one; W5 the file taken away gives no order."""
    from agentic_core.config import StoreUnavailable
    SO, witness, here, v, mp, tmp = order
    me = here.owner_id
    far = tmp / "other_disk"
    far.mkdir()
    for folder in (None, far):
        if folder is not None:
            mp.setenv(witness.SETTING, str(folder))
        SO.give(v, me, here, {}, v, 7)
        assert SO.live(v) and SO.shown(v)["standing"], "W3"
        given = SO._path(v).read_bytes()
        SO.withdraw(v, me, here, {})
        assert SO.live(v) is None and SO.shown(v)["said"] == SO.SAID_NONE
        after = SO._path(v).read_bytes()
        SO._path(v).write_bytes(given)
        for restart in ((False,) if folder is None else (False, True)):
            if restart:
                witness._SEEN.clear()
            assert SO.live(v) is None, ("W1, W2: a withdrawn order came back", folder is not None, restart)
            assert SO.shown(v)["said"] == SO.SAID_UNREAD
            for act in (lambda: SO.give(v, me, here, {}, v, 7), lambda: SO.withdraw(v, me, here, {})):
                with pytest.raises(StoreUnavailable):
                    act()
            assert SO._path(v).read_bytes() == given, "W1: a refusal wrote"
        SO._path(v).write_bytes(after)
        assert SO.shown(v)["said"] == SO.SAID_NONE, "W3"
    revision = json.loads(after)["revision"]
    old = {k: x for k, x in json.loads(after).items() if k != "revision"}
    other = "vsb-" + "b" * 10
    SO._path(other).parent.mkdir(parents=True)
    SO._path(other).write_text(json.dumps(old), encoding="utf-8")
    assert SO.shown(other)["said"] == SO.SAID_NONE and revision == 4, "W4"
    SO.give(other, me, here, {}, other, 1)
    assert json.loads(SO._path(other).read_text(encoding="utf-8"))["revision"] == 1 and SO.live(other), "W4"
    SO._path(other).unlink()
    assert SO.live(other) is None and SO.shown(other)["said"] == SO.SAID_UNREAD, "W5"


def test_g164_p184_the_route_answers_503_for_a_record_put_back(monkeypatch):
    """The act's route says the refusal (503), never a failure with no cause (500)."""
    from fastapi import HTTPException
    from agentic_core.api import org
    from agentic_core.config import StoreUnavailable
    from agentic_core.org import standing_order as SO
    monkeypatch.setattr(org, "_owner_here", lambda *a, **k: ("vsb-x", {}, "acct", None))

    def broken(*a, **k):
        raise StoreUnavailable("standing_order.json", "older than what this platform last read of it")
    monkeypatch.setattr(SO, "give", broken)
    with pytest.raises(HTTPException) as e:
        org.duties_standing_order("vsb-x", org.StandingOrderIn(given=True, typed="vsb-x"), {})
    assert e.value.status_code == 503 and "No standing order stands" in e.value.detail


# ══ review 1: the switch, the order or its giver taken away while work is running ══════════════════════════════════════
@pytest.mark.parametrize("gone", ["nothing", "the switch", "the order", "suspended", "the account"])
def test_g164_review1_work_running_when_the_switch_the_order_or_its_giver_goes_delivers_nothing(
        client, scene, monkeypatch, gone):                                                        # noqa: F811
    """R1 taken away while a duty composes (after its claim and its last check): neither the assignment nor its commission is
    delivered; with nothing taken away, both are. R2 a paused giver's order does not stand: nothing more is claimed on it,
    and it stands again once they are back."""
    import asyncio
    import threading
    from agentic_core.api import commissions as cm
    from agentic_core.auth import core
    from agentic_core.org import role_run, standing_order
    W, jobs = scene
    vid, own = _entity(client, W)
    monkeypatch.setattr(standing_order, "_path", lambda v: W["tmp"] / "org" / v / "standing_order.json")
    _got(_order(client, own, vid, days=7))
    _beat(jobs, DUTIES_ON)
    away, said = [], []
    monkeypatch.setattr(role_run, "duties_switch", lambda: not (gone == "the switch" and away))
    ann, real = W["N"]["ann_id"], core.is_suspended
    paused = lambda a: real(a) or (gone == "suspended" and bool(away) and isinstance(a, dict) and a.get("user_id") == ann)   # noqa: E731
    monkeypatch.setattr(core, "is_suspended", paused)
    compose = role_run.stages

    def meanwhile(*a, **k):
        out = compose(*a, **k)
        away.append(1)
        if gone == "the order":
            #  the owner's own request, in its own thread: this one runs as the entity's service identity
            t = threading.Thread(target=lambda: said.append(_order(client, own, vid, given=False).status_code))
            t.start()
            t.join()
            assert said == [200]
        elif gone == "the account":
            standing_order.erase(ann)
        return out
    monkeypatch.setattr(role_run, "stages", meanwhile)
    job = jobs.claim(["entity.commission"], switch_on=ON)
    out = asyncio.run(jobs.run(job))["job"]
    a = next(x for x in _duty_rows(vid).values() if x["run"]["job_id"] == job["id"])
    c = cm.read_all()["commissions"][a["commission_id"]]
    if gone == "nothing":
        assert (out["state"], a["state"], c["state"]) == ("done", "delivered", "delivered"), out
        return
    assert (out["state"], a["state"], a["output"], c["state"]) == ("failed", "open", None, "in_progress"), ("R1", gone, out)
    assert "nothing was delivered" in out["reason"], out
    if gone == "suspended":
        assert standing_order.live(vid) is None and "refused" in role_run.job_refusal(
            next(j for j in jobs.fold(jobs.read_rows()).values() if j["kind"] == "entity.commission" and j["state"] == "queued"))
        assert jobs.claim(["entity.commission"], switch_on=ON) is None, "R2"
        away.clear()
        assert standing_order.live(vid), "R2"


def test_g164_review1_an_older_order_put_back_never_refuses_an_erasure(order, monkeypatch):
    """E1 the erasure of any person goes on past it; E2 the giver's id leaves that copy too; E3 it is refused after as before."""
    from agentic_core.org import comms
    SO, witness, here, v, mp, tmp = order
    me = here.owner_id
    SO.give(v, me, here, {}, v, 7)
    given = SO._path(v).read_bytes()
    SO.withdraw(v, me, here, {})
    SO._path(v).write_bytes(given)
    monkeypatch.setattr(comms, "_entities_here", lambda: [SO._path(v).parent])
    assert SO.erase("acct-somebody-else") == 0 and SO._path(v).read_bytes() == given, "E1"
    assert SO.erase(me) == 1 and me not in SO._path(v).read_text(encoding="utf-8"), "E2"
    assert SO.live(v) is None and SO.shown(v)["said"] == SO.SAID_UNREAD, "E3"


# ══ P9.4: a damaged channel is repaired by the people in it ═════════════════════════════════════════════════════════════
def test_g164_p94_either_person_of_a_private_channel_repairs_it_and_the_owner_is_not_told_it_exists(monkeypatch, tmp_path):
    """C1 the entity's owner, who is not in a private channel between two members, is answered as for an id that names
    nothing, whatever they type, and nothing is written; C2 either person in it repairs it, the last number typed back;
    C3 the other reads when, by whom (a label, never an account id) and how much, never a word; C4 it is recorded with
    who did it; C5 their erasure takes their id and label out of the record and keeps that it was made."""
    from types import SimpleNamespace
    from agentic_core.org import comms
    org, own, b, c = tmp_path / "org", "acct-g164-owner", "acct-g164-b", "acct-g164-c"
    monkeypatch.setattr(comms, "_channels_path", lambda v: org / v / "channels.json")
    monkeypatch.setattr(comms, "_messages_path", lambda v, i: org / v / "messages" / f"{i}.json")
    here = SimpleNamespace(ids={own, b, c}, board=set(), owner_id=own, vsb={}, label=lambda a: f"label of {a[-1]}")
    v = "vsb-" + "d" * 10
    (org / v).mkdir(parents=True)
    for who in (b, c):
        ch = {"channel_id": "ch-" + who[-1] * 12, "kind": "direct", "members": [b, c]}
        ch["channel_id"] = ch["channel_id"].replace("b", "a")
        (org / v / "channels.json").write_text(json.dumps({"channels": [ch]}), encoding="utf-8")
        cid, folder = ch["channel_id"], org / v / "messages" / ch["channel_id"]
        _cut_off(comms, monkeypatch, lambda: comms.post(v, ch, b, here, "G164 private words", "k-1", None, False, []))
        before = {str(p): p.read_bytes() for p in folder.rglob("*.json")}
        said = set()
        for number, i in ((None, cid), (1, cid), (1, "ch-" + "0" * 12)):
            with pytest.raises(comms.NotYours) as e:
                comms.repair_channel(v, i, own, here, number)
            said.add(repr(e.value))
        assert len(said) == 1 and {str(p): p.read_bytes() for p in folder.rglob("*.json")} == before, "C1"
        assert comms.repair_channel(v, cid, who, here, 1)["messages"] == 1, "C2"
        log = comms.open_log(v, cid)
        shown = comms.repaired_shown(log.last_repair(), v)
        assert (shown["by"], shown["messages"], shown["last"]) == (f"label of {who[-1]}", 1, 1) and shown["at"], "C3"
        assert set(shown) == {"at", "by", "messages", "last"} and who not in json.dumps(shown), "C3"
        rep = json.loads((folder / "repairs.json").read_text(encoding="utf-8"))["repairs"]
        assert [r["by"] for r in rep] == [who] and "G164 private" not in json.dumps(rep), "C4"
        comms.erase_messages(who)
        kept = (folder / "repairs.json").read_text(encoding="utf-8")
        assert who not in kept and f"label of {who[-1]}" not in kept and len(json.loads(kept)["repairs"]) == 1, "C5"
        assert comms.repaired_shown(log.last_repair(), v)["by"] == comms.ERASED_LABEL, "C5"


def test_g164_p94_a_channel_two_businesses_share_is_repaired_by_whoever_wrote_in_it(client, g42):  # noqa: F811
    """P1 the gate's order as the pair's other acts (401, 423, 404 for a third entity's member and for no agreement); P2
    the other entity's member who has written nothing, its owner, is refused (403) with nothing said of the record; an
    issued key is refused; P3 the one who wrote is asked for the last number (409), then repairs it; P4 the other side is
    told it was repaired by "a member of" the entity, never who; the one who switched the notice on is notified, if they
    wrote in it; P5 once they have written, the other side repairs it too; P6 it is recorded, and an erasure takes the
    repairer's id out."""
    from agentic_core import holds, notifications
    from agentic_core.auth import owner_ids
    from agentic_core.org import comms
    M, H = g42, _doors(client, g42)
    U = "/api/v1/org/{}/between/{}"
    url = U.format(EA, EB) + "/repair"
    real = holds.is_open
    assert client.post(url, json={}).status_code == 401 and client.post(url, headers=H["a"], json={}).status_code == 423, "P1"
    M["mp"].setattr(holds, "is_open", lambda h, u: True if h in ("H67", "H44") else real(h, u))
    M["mp"].setenv("A2A_ENTITIES", "true")
    none = [client.post(x, headers=H[w], json={"confirm_last": 1}) for x, w in (
        (url, "a"), (url, "c"), (U.format(EA, "vsb-0000000000") + "/repair", "a"))]
    assert {(r.status_code, r.text) for r in none} == {(404, none[0].text)}, "P1"
    _in_force(M, EB, EA, ["a2a.message"], "b", "a")
    say = lambda s, d, w, t: client.post(U.format(s, d), headers=H[w], json={"body": t, "idempotency_key": t.split()[0]})   # noqa: E731
    act = lambda s, d, w, n: client.post(U.format(s, d) + "/repair", headers=H[w], json={"confirm_last": n})     # noqa: E731
    look = lambda s, d, w: client.get(U.format(s, d), headers=H[w])                                              # noqa: E731
    assert say(EA, EB, "a", "G164-A words").status_code == 200
    log = next(iter(comms._pair_logs()))[1]
    ids = {k: f"{M['names'][k]}-id" for k in ("a", "b")}
    author = log.all_messages(log.head())[0]["author"]
    assert act(EA, EB, "a", 1).status_code == 409, "a whole channel is not repaired"

    def tear():
        log.head_path.write_bytes(b'{"seq": 1')
        assert look(EA, EB, "a").status_code == look(EB, EA, "b").status_code == 503
        return {str(p): p.read_bytes() for p in log.dir.rglob("*.json")}
    before = tear()
    for n in (None, 1):
        r = act(EB, EA, "b", n)
        assert r.status_code == 403 and r.json()["detail"] == comms.NOT_WRITTEN, ("P2", r.text[:200])
    with M["mp"].context() as m:
        m.setattr(owner_ids, "request_via_key", lambda: True)
        r = act(EA, EB, "a", 1)
        assert r.status_code in (401, 403) and r.json()["detail"] != comms.NOT_WRITTEN, ("P2: a key repaired it", r.text)
    assert client.post(url, headers=H["c"], json={"confirm_last": 1}).status_code == 404
    r = act(EA, EB, "a", None)
    assert r.status_code == 409 and "type back the last number, 1" in r.json()["detail"], "P3"
    assert {str(p): p.read_bytes() for p in log.dir.rglob("*.json")} == before, "P2, P3: a refusal wrote"
    r = act(EA, EB, "a", 1)
    assert r.status_code == 200 and r.json()["took"]["messages"] == 1 and "told" in r.json(), ("P3", r.text[:300])
    got = look(EB, EA, "b").json()
    assert [m["material"]["untrusted"] for m in got["messages"]] == ["G164-A words"]
    assert got["repaired"]["by"] == f"a member of {EA}" and author not in json.dumps(got["repaired"]), "P4"
    assert look(EA, EB, "a").json()["repaired"]["by"] == comms.OWNER_LABEL, "P4"
    assert say(EB, EA, "b", "G164-B words").status_code == 200
    both = {m["author"] for m in log.all_messages(log.head())}
    other = next(iter(both - {author}))
    for who in both:
        notifications.set_preferences(who, {"kinds": {"channel_repaired": True}})
    tear()
    assert act(EB, EA, "b", 2).status_code == 200, "P5"
    told = [n for n in notifications.fetch(author) if n.get("kind") == "channel_repaired"]
    assert len(told) == 1 and EB in json.dumps(told) and other not in json.dumps(told), ("P4: not told", told, ids)
    assert not [n for n in notifications.fetch(other) if n.get("kind") == "channel_repaired"], "P4: told their own act"
    rep = json.loads((log.dir / "repairs.json").read_text(encoding="utf-8"))["repairs"]
    assert [(r["by"], r["by_entity"]) for r in rep] == [(author, EA), (other, EB)], "P6"
    comms.erase_between(author)
    kept = "".join(p.read_text(encoding="utf-8") for p in comms._between_root().rglob("*.json"))
    assert author not in kept and other in kept and "G164-B words" in kept, "P6"


def test_g164_p94_the_other_readers_of_a_channel_read_that_it_was_repaired(client, g42):  # noqa: F811
    """L1 over HTTP: the list's row of a repaired channel says when, by whom and how much; a whole one says nothing; a
    key's repair is refused with nothing written."""
    from agentic_core import holds
    from agentic_core.auth import owner_ids
    from agentic_core.org import comms
    M, H = g42, _doors(client, g42)
    base = f"/api/v1/org/{EA}/channels"
    real = holds.is_open
    M["mp"].setattr(holds, "is_open", lambda h, u: True if h == "H44" else real(h, u))
    ids = [client.post(base, headers=H["a"], json={"kind": "announcements", "title": t}).json()["channel_id"]
           for t in ("made-up lost", "made-up whole")]
    here = comms.Here(EA)
    c = comms.find_channel(EA, ids[0], here.owner_id, here)
    _cut_off(comms, M["mp"], lambda: comms.post(EA, c, here.owner_id, here, "made-up words", "k-1", None, False, []))
    with M["mp"].context() as m:
        m.setattr(owner_ids, "request_via_key", lambda: True)
        assert client.post(f"{base}/{ids[0]}/repair", headers=H["a"], json={"confirm_last": 1}).status_code in (401, 403)
        m.undo()
        from agentic_core.auth import testers                      # review 1: nor an AI tester's account
        m.setattr(testers, "counts_as_decision", lambda a: False)
        assert client.post(f"{base}/{ids[0]}/repair", headers=H["a"], json={"confirm_last": 1}).status_code == 403
    assert not (comms._log_dir(EA, ids[0]) / "repairs.json").exists(), "a key's repair was made"
    r = client.post(f"{base}/{ids[0]}/repair", headers=H["a"], json={"confirm_last": 1})
    assert r.status_code == 200, r.text[:300]
    rows = {x["channel_id"]: x for x in client.get(base, headers=H["a"]).json()["channels"]}
    assert rows[ids[0]]["repaired"]["by"] == comms.OWNER_LABEL and rows[ids[0]]["repaired"]["last"] == 1, "L1"
    assert "repaired" not in rows[ids[1]], "L1"


def test_g164_review1_no_count_the_owner_reads_tells_them_of_a_private_channel(client, scene):   # noqa: F811
    """N1 two members make a private channel, write in it, add its AI, keep knowledge for it, then its record is damaged: every
    page of counts the entity's owner reads is byte for byte what it was; N2 one the owner is in is counted."""
    from agentic_core.org import comms
    W, _jobs = scene
    ea, H = W["ea"], W["H"]
    U = f"/api/v1/org/{ea}"
    #  made up: "bo" and "q" hold seats of ea; "ann" owns it
    see = lambda: {p: client.get(f"{U}/{p}", headers=H["ann"]).text for p in ("inheritance", "observations", "channels",     # noqa: E731
                                                                             "knowledge")}
    before = see()
    assert "inheritance" in before and json.loads(before["inheritance"])["stores"], before["inheritance"][:200]
    ch = _got(client.post(f"{U}/channels", headers=H["bo"], json={"kind": "direct", "members": ["cascade_cto"]}))["channel_id"]
    _got(client.post(f"{U}/channels/{ch}/messages", headers=H["bo"], json={"body": "private", "idempotency_key": "g164-n1"}))
    _got(client.post(f"{U}/knowledge", headers=H["bo"], json={"kind": "policy", "title": "private", "body": "private",
                                                              "review_by": "2020-01-01", "channel_id": ch}))
    assert see() == before, "N1"
    (comms._log_dir(ea, ch) / "head.json").write_bytes(b'{"seq": 1')
    assert see() == before, "N1: a damaged one is told"
    assert client.post(f"{U}/channels/{ch}/repair", headers=H["q"], json={"confirm_last": 1}).status_code == 200
    assert see() == before, "N1: its repair is told"
    _got(client.post(f"{U}/channels", headers=H["ann"], json={"kind": "direct", "members": ["dir_finance"]}))
    held = {r["store"]: r["records"] for r in json.loads(see()["inheritance"])["stores"]}
    was = {r["store"]: r["records"] for r in json.loads(before["inheritance"])["stores"]}
    assert held["channels and communities"] == was["channels and communities"] + 1, "N2"


def test_g164_p94_the_pages_offer_the_repair_to_the_people_in_the_channel(tmp_path):
    """The pages' own rules, in their source, and the rendered tests where node is installed."""
    pair = _read("apps/workstation-superapp/src/components/org/BetweenChannel.tsx")
    for need in ("onClick={() => askRepair(null)}", "onClick={() => askRepair(Number(repair.typed))}",
                 "disabled={repair.busy || !/^\\d+$/.test(repair.typed)}", "e.status === 503"):
        assert pair.count(need) == 1, need
    page = _read("apps/workstation-superapp/src/pages/Messages.tsx")
    assert "messages-repaired" in page and "Only the entity" not in page
    from test_mvp_spine import _m02_vitest
    for rel in ("pages/Messages.test.tsx", "components/org/BetweenChannel.test.tsx"):
        assert "G164" in _read("apps/workstation-superapp/src/" + rel), rel
        cases = _m02_vitest(ROOT, rel, "", tmp_path)
        if cases is not None:
            assert cases and set(cases.values()) == {"passed"}, (rel, cases)


# ══ P16.10, P16.25: a customer's switch-over and going live - both must agree ══════════════════════════════════════════
@pytest.fixture
def move(g60_client, monkeypatch, tmp_path):                                                  # noqa: F811
    """A made-up customer's representative (an ORDINARY account), two administrators and a mandate, sign-in on; the
    Centre's hold open as for a review account; no snapshot of this machine's stores is taken here (test_w3108_ does)."""
    from types import SimpleNamespace
    from agentic_core import holds
    from agentic_core.api import change_control as CC, migrations as MA
    from agentic_core.migration import authority as AU
    from agentic_core.ops import approvals as A
    c = g60_client
    monkeypatch.setattr(A, "store_path", lambda: tmp_path / "g164_approvals.json")
    monkeypatch.setenv(A.CAP_SETTING, "60")
    _w464(monkeypatch, CC)
    full, sign_in = _people(c, monkeypatch, tmp_path, "g164", users=("rep", "a"), admins=("board", "filer"))
    H = {k: sign_in(k) for k in ("rep", "a", "board", "filer")}
    real = holds.is_open
    monkeypatch.setattr(holds, "is_open", lambda h, u: True if h == MA.CENTRE_HOLD else real(h, u))
    monkeypatch.setattr(AU, "_snapshot_before", lambda *a: {"snapshot": "made-up", "verified_at": "", "state": "verified"})
    rep = {"username": full["rep"], "user_id": f"{full['rep']}-id", "role": "user"}

    def post(k, url, body, status=200):
        r = c.post(url, headers=H.get(k, k) if isinstance(k, str) else k, json=body)
        assert r.status_code == status, (url, body, r.status_code, r.text[:400])
        return r.json()

    def ratify(k, cid, status=200, decision="ratify"):
        return post(k, f"/api/v1/board/ratifications/{cid}", {"decision": decision, "notes": "made-up",
                                                             "on_owner_direction": True}, status)

    def override(k, cid):
        return post(k, f"/api/v1/cca/{cid}/review", {"override_decision": "approved", "reviewer_notes": "made-up",
                                                     "board_ratification_requested": True})

    def key(k):
        return {"Authorization": "Bearer " + post(k, "/api/v1/auth/api-key", {})["api_key"]}
    return SimpleNamespace(c=c, H=H, full=full, rep=rep, post=post, ratify=ratify, override=override, key=key, mp=monkeypatch,
                           CC=CC, A=A, AU=AU, store=tmp_path / "g164_users.json")


def _agree(m, base, ask, act):
    """Each way ONE side, or nobody in standing, tries to stand for both, each refused at the act; then both agree. ask()
    is the representative's own request, act(cid, status) the act itself. The agreed request's id."""
    CC = m.CC
    decide = lambda k, r, status=200, word="approved", dig=None: m.post(                                     # noqa: E731
        k, f"{base}/approvals/{r['cca_id']}/decide", {"decision": word, "payload_sha256": dig or r["payload_sha256"]}, status)
    r = ask()
    assert r["filed"] is True and r["tier"] == "high" and ask()["cca_id"] == r["cca_id"], "asked twice, filed twice"
    act(r["cca_id"], 403)                                          # M1 asked for, decided by nobody
    m.ratify("board", r["cca_id"], 409)                            # M2 the Board alone, before the customer's yes
    #  M3 two administrators, neither the representative: refused at Change Control (G164 review 2, CHANGED ON PURPOSE: it
    #  was taken there and refused only at the act), and at the act still, for a record approved without that refusal
    assert "representative" in m.post("filer", f"/api/v1/cca/{r['cca_id']}/review", {
        "override_decision": "approved", "reviewer_notes": "made-up", "board_ratification_requested": True}, 403)["detail"]
    with m.mp.context() as mp:
        mp.setattr(CC, "refuse_for_the_customer", lambda c, u: None)
        m.override("filer", r["cca_id"])
    m.ratify("board", r["cca_id"])
    assert "representative" in act(r["cca_id"], 403)["detail"], "M3: an administrator stood for the customer"
    r = ask()
    decide("a", r, 404)                                            # M4 another person meets the unknown id
    decide("board", r, 404)
    decide(m.key("rep"), r, 403)                                   # M5 the representative's own key says no yes
    decide("rep", r, 409, dig="0" * 64)
    assert CC._load_change(r["cca_id"])["status"] == "submitted", "M4, M5: a refusal decided it"
    got = decide("rep", r)["decision"]
    assert got["waits_for_the_board"] is True, "M6: the customer's yes was taken for both"
    act(r["cca_id"], 403)                                          # M6 the customer alone
    waits = m.c.get(f"{base}/approvals", headers=m.H["rep"]).json()["approvals"]
    assert [(w["kind"], w["yours"]) for w in waits if w["id"] == r["cca_id"]] == [("half", False)], ("M6", waits)
    from fastapi import HTTPException
    from agentic_core.auth import owner_ids
    with m.mp.context() as mp:                                     # M5 again, at Change Control's own door
        mp.setattr(owner_ids, "request_via_key", lambda: True)
        with pytest.raises(HTTPException) as e:
            CC.representative_decision(r["cca_id"], "rejected", r["payload_sha256"], m.rep, base.rsplit("/", 1)[1])
        assert e.value.status_code == 403 and e.value.detail == owner_ids.PERSON_ONLY, ("M5", e.value.detail)
    m.ratify("rep", r["cca_id"], 403)                              # M7 the representative is not the Board
    m.ratify(m.key("board"), r["cca_id"], 403)                     # M8 an administrator's key confirms nothing
    act(r["cca_id"], 403)
    m.ratify("board", r["cca_id"])
    return r["cca_id"]


def test_g164_p1610_an_ordinary_representative_and_the_board_cut_a_function_over_and_neither_does_alone(move):
    """The Owner's ruling of 26 December 2026, "Both must agree", driven over HTTP with an ORDINARY representative: a
    cutover forward and its return, each only once both agreed (M1 to M8: _agree). M9 a cutover is not asked for from a
    state it could not follow; M10 the administrator who filed it does not confirm it for the Board; M11 a no from the
    customer, or from the Board, ends it; M12 a Board person suspended since no longer counts; M13 with sign-in off one
    person is never both; M14 a representative who is an administrator too says yes for the customer and never confirms for
    the Board, however many administrators there are."""
    from agentic_core.auth import core
    from agentic_core.migration import execute as X, mandate as M
    m, CC, A = move, move.CC, move.A
    mid = M.make(_doc(), by=m.rep)["mandate_id"]
    base, fn = f"/api/v1/migrations/{mid}", "issue invoices"
    m.post("rep", f"{base}/authority/register", {"object_type": "invoice"})
    m.post("rep", f"{base}/authority/plan", {"function": fn, "object_types": ["invoice"]})
    ask = lambda d, status=200: m.post("rep", f"{base}/approvals", {"function": fn, "direction": d}, status)     # noqa: E731
    go = lambda to, cid=None, status=200: m.post("rep", f"{base}/authority/advance", {                          # noqa: E731
        "function": fn, "to": to, **({"approval_id": cid} if cid else {})}, status)
    ask("forward", 409)                                                                        # M9
    for to in ("staged", "verified", "parallel"):
        go(to)
    ask("revert", 409)
    m.post("rep", f"{base}/approvals", {"function": "no such function", "direction": "forward"}, 404)
    ok = _agree(m, base, lambda: ask("forward").get("request"), lambda cid, s: go("authorised", cid, s))
    with m.mp.context() as mp:                                                                  # M12
        mp.setattr(core, "is_suspended", lambda a: isinstance(a, dict) and a.get("username") == m.full["board"])
        assert "no longer on the Board" in go("authorised", ok, 403)["detail"]
    with m.mp.context() as mp:                                                                  # M13
        mp.setenv("AUTH_ENABLED", "false")
        assert X._standing(M.current(mid), {"user_id": "one"}, {"user_id": "two"}, "migration.cutover") == X.BOTH_SAID
    assert go("authorised", ok)["authority"]["state"] == "authorised"
    assert go("transferred")["authority"]["state"] == "transferred"

    def filed(by):
        args = m.AU.cutover_args(mid, fn, "revert")
        r = m.post(by, "/api/v1/ops/approvals", {"action_id": "migration.cutover", "targets": [mid], "args": args,
                                                 "environment": A.machine_environment()[0], "expires_at": _soon()})
        return {"cca_id": r["cca_id"], "payload_sha256": r["payload_sha256"]}
    decide = lambda k, r, w: m.post(k, f"{base}/approvals/{r['cca_id']}/decide", {                              # noqa: E731
        "decision": w, "payload_sha256": r["payload_sha256"]})
    back = lambda cid, status: m.post("rep", f"{base}/authority/revert", {"function": fn, "approval_id": cid}, status)   # noqa: E731
    r = filed("filer")                                                                          # M10
    decide("rep", r, "approved")
    m.ratify("filer", r["cca_id"], 403)
    back(r["cca_id"], 403)
    m.ratify("board", r["cca_id"], decision="refuse")                                           # M11
    back(r["cca_id"], 403)
    r = ask("revert")["request"]
    decide("rep", r, "rejected")
    m.ratify("board", r["cca_id"], 409)
    back(r["cca_id"], 403)
    users = json.loads(m.store.read_text(encoding="utf-8"))                                     # M14
    users[m.full["rep"]]["role"] = "admin"
    m.store.write_text(json.dumps(users), encoding="utf-8")
    r = ask("revert")["request"]
    decide("rep", r, "approved")
    with m.mp.context() as mp:
        mp.setattr(CC, "admins_counted", lambda: 1)
        assert "both must agree" in m.ratify("rep", r["cca_id"], 403)["detail"], "M14"
    back(r["cca_id"], 403)
    users[m.full["rep"]]["role"] = "user"
    m.store.write_text(json.dumps(users), encoding="utf-8")
    m.ratify("board", r["cca_id"])
    assert back(r["cca_id"], 200)["authority"]["state"] == "parallel"
    #  CHANGED ON PURPOSE (G180, FU-3497; the coordinator's decision of 26 Dec 2026): putting a sensitive record right needs
    #  both too (test_g180_fu9180_ drives it), so every HIGH migration kind does
    assert X.AGREED_KINDS == X.HIGH_KINDS and CC.representative_decides(X.HIGH_KINDS[2], "migration_consequential") == "HIGH"


@pytest.mark.parametrize("gone", ["the Board's seat", "the mandate", "the representative", "an AI tester"])
def test_g164_review1_authority_moves_only_while_both_who_agreed_still_stand(move, gone):
    """The switch-over itself is the move to "transferred", which may come long after "authorised": T1 one of the two gone
    since, nothing moves; T2 gone while the snapshot is taken, nothing moves, forward or back; T3 both are asked again and
    the new agreement, no other, moves it."""
    from agentic_core.auth import core
    from agentic_core.migration import mandate as M
    m = move
    mid = M.make(_doc(), by=m.rep)["mandate_id"]
    base, fn = f"/api/v1/migrations/{mid}", "issue invoices"
    m.post("rep", f"{base}/authority/register", {"object_type": "invoice"})
    m.post("rep", f"{base}/authority/plan", {"function": fn, "object_types": ["invoice"]})
    go = lambda to, cid=None, status=200: m.post("rep", f"{base}/authority/advance", {                          # noqa: E731
        "function": fn, "to": to, **({"approval_id": cid} if cid else {})}, status)
    for to in ("staged", "verified", "parallel"):
        go(to)

    def both(direction):
        r = m.post("rep", f"{base}/approvals", {"function": fn, "direction": direction})["request"]
        m.post("rep", f"{base}/approvals/{r['cca_id']}/decide", {"decision": "approved", "payload_sha256": r["payload_sha256"]})
        m.ratify("board", r["cca_id"])
        return r["cca_id"]
    away = []
    suspended, lapsed, account = core.is_suspended, M.lapsed, m.full["board" if gone == "the Board's seat" else "rep"]
    from agentic_core.auth import testers
    counts = testers.counts_as_decision
    m.mp.setattr(testers, "counts_as_decision", lambda a: counts(a) and not (
        away and gone == "an AI tester" and isinstance(a, dict) and a.get("username") == m.full["board"]))
    m.mp.setattr(core, "is_suspended", lambda a: suspended(a) or (
        bool(away) and gone in ("the Board's seat", "the representative") and isinstance(a, dict) and a.get("username") == account))
    m.mp.setattr(M, "lapsed", lambda rec: "the mandate is revoked" if away and gone == "the mandate" else lapsed(rec))
    #  the representative's own sign-in is not what is tested here: the acts are made at the library's door
    held = lambda: m.AU.holder(mid, "invoice")["system_of_record"]                                               # noqa: E731
    move_now = lambda cid=None: m.AU.advance(mid, fn, "transferred", by=m.rep, approval_id=cid)                  # noqa: E731

    def refused(act):
        with pytest.raises(m.AU.Refused) as e:
            act()
        assert e.value.status == 403, e.value
    if gone == "the mandate":                          # T0 a representative who is an administrator, by their own decision
        users = json.loads(m.store.read_text(encoding="utf-8"))
        users[m.full["rep"]]["role"] = "admin"
        m.store.write_text(json.dumps(users), encoding="utf-8")
        cid = m.post("filer", "/api/v1/ops/approvals", {
            "action_id": "migration.cutover", "targets": [mid], "args": m.AU.cutover_args(mid, fn, "forward"),
            "environment": m.A.machine_environment()[0], "expires_at": _soon()})["cca_id"]
        m.override("rep", cid)
        m.ratify("board", cid)
        away.append(1)
        refused(lambda: m.AU.advance(mid, fn, "authorised", by=m.rep, approval_id=cid))
        away.clear()
        users[m.full["rep"]]["role"] = "user"
        m.store.write_text(json.dumps(users), encoding="utf-8")
    first = both("forward")
    go("authorised", first)
    away.append(1)
    refused(move_now)                                                                           # T1
    snap = m.AU._snapshot_before
    away.clear()
    m.mp.setattr(m.AU, "_snapshot_before", lambda *a: (away.append(1), snap(*a))[1])
    refused(move_now)                                                                           # T2
    assert held() == "source"
    m.mp.setattr(m.AU, "_snapshot_before", snap)
    away.clear()
    m.post("rep", f"{base}/approvals", {"function": fn, "direction": "forward"}, 409)           # both stand: not asked twice
    if gone == "the Board's seat":                                                              # T3
        users = json.loads(m.store.read_text(encoding="utf-8"))
        users[m.full["board"]]["role"] = "user"
        m.store.write_text(json.dumps(users), encoding="utf-8")
        go("transferred", None, 403)
        r = m.post("rep", f"{base}/approvals", {"function": fn, "direction": "forward"})["request"]
        go("transferred", r["cca_id"], 403)
        m.post("rep", f"{base}/approvals/{r['cca_id']}/decide", {"decision": "approved", "payload_sha256": r["payload_sha256"]})
        go("transferred", r["cca_id"], 403)
        m.ratify("filer", r["cca_id"])
        go("transferred", r["cca_id"])
        assert held() == "workstation"
        users[m.full["board"]]["role"] = "admin"
        m.store.write_text(json.dumps(users), encoding="utf-8")
    else:
        go("transferred")
    back = both("revert")
    m.mp.setattr(m.AU, "_snapshot_before", lambda *a: (away.append(1), snap(*a))[1])
    refused(lambda: m.AU.revert(mid, fn, back, by=m.rep))                                       # T2
    assert held() == "workstation"
    away.clear()
    m.mp.setattr(m.AU, "_snapshot_before", snap)
    m.post("rep", f"{base}/authority/revert", {"function": fn, "approval_id": back})
    assert held() == "source"


def _soon() -> str:
    import datetime
    return (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=2)).strftime("%Y-%m-%dT%H:%M:%SZ")


def test_g164_p1625_an_ordinary_representative_and_the_board_make_a_business_live_and_neither_does_alone(move):
    """The same ruling at the activation of a restricted business: asked for on the mandate's page by its id alone, both
    agree (M1 to M8), and only after the Owner's customer-import release; another mandate's business is not found."""
    import uuid
    from agentic_core.api import genesis as GN, vsb as V
    from agentic_core.migration import blueprint as BP, mandate as M
    m = move
    own = f"vsb-{uuid.uuid4().hex[:10]}"
    V._save_vsb({"vsb_id": own, "name": "G164 made-up existing business", "owner_id": m.rep["username"],
                 "owner_account_id": m.rep["user_id"], "stage": "launch", "status": "operating",
                 "created_at": "2026-12-01T00:00:00Z"})
    mid = M.make(_doc(target={"kind": "existing", "vsb_id": own}), by=m.rep)["mandate_id"]
    base = f"/api/v1/migrations/{mid}"
    BP.approve(mid, BP.propose(mid, _blueprint(mid, "existing"), by=m.rep)["current"]["digest"], by=m.rep)
    GN.established_genesis(mid, m.rep)
    act = lambda cid, s: m.post("rep", "/api/v1/genesis/established/activate", {                                 # noqa: E731
        "mandate_id": mid, "vsb_id": own, "approval_id": cid}, s)
    ask = lambda: m.post("rep", f"{base}/approvals", {"vsb_id": own})["request"]                                 # noqa: E731
    m.post("rep", f"{base}/approvals", {"vsb_id": "vsb-0000000000"}, 404)
    assert M.real_import_refusal() is not None
    act(ask()["cca_id"], 409)                                      # before the Owner's release, whatever is approved
    #  asked again under the same id below: a request that waits is never filed twice
    waiting = ask()
    assert waiting["filed"] is False
    m.CC._update_change(waiting["cca_id"], lambda c: c.update({"status": "rejected", "decision": "rejected"}))
    m.mp.setattr(M, "real_import_refusal", lambda: None)
    ok = _agree(m, base, ask, act)
    assert V.is_restricted(own), "a refusal lifted the restriction"
    got = act(ok, 200)
    assert got["restricted"] is False and got["status"] == "operating" and not V.is_restricted(own)
    assert got["activation"]["approver"] == m.rep["user_id"] and got["activation"]["ratified_by"] == f"{m.full['board']}-id"
    m.post("rep", f"{base}/approvals", {"vsb_id": own}, 409)


def test_g164_p184_a_seats_stage_asked_for_a_forecast_figure_reaches_no_floor(monkeypatch):
    """The seat's stages compose on the floor itself, past the gateway: the forecast rule is read first (FU-3037)."""
    from agentic_core.ai import forecast_rule as FR
    from agentic_core.ai.native import native_engine
    from agentic_core.org import role_run as RR
    reached = []
    monkeypatch.setattr(type(native_engine), "generate", lambda self, *a, **k: reached.append("floor") or "made up")
    with pytest.raises(ValueError, match=FR.SAID[:40]):
        RR.stages([{"id": "made-up"}], "the seat", {"objective": "Forecast next year's revenue as a figure"})
    assert reached == []
    assert RR.stages([{"id": "made-up"}], "the seat", {"objective": "Write up last week's visits"})[0]["text"] == "made up"


# ══ the day's records ═════════════════════════════════════════════════════════════════════════════════════════════════
def test_g164_records_each_ruling_is_on_its_item_with_its_date_and_words_and_a_mark_only_where_its_clauses_are_met():
    """The Owner's rulings of 26 Dec 2026, read back from the plan, the register and the records they settle: P14.14 and
    P12.10 are marked, with no open row; the next protocol revision's row stays open, after launch, where it does not
    hold the audit; P15.14 is marked once its last row's run was made (G187)."""
    from agentic_core import plan_followups as fu
    fable, reg = _read("docs/FABLE_DELIVERY_PROMPT.md"), json.loads(_read("docs/FOLLOWUPS.json"))
    done = {i["slot"]: i["done"] for i in fu.plan_items(fable)}
    text = {k: " ".join(v.split()) for k, v in fu._item_blocks(fu.delivery_plan_body(fable)).items()}
    rows = {r["id"]: r for r in reg["items"]}
    on = lambda slot: sorted(r["id"] for r in reg["items"] if r["slot"] == slot and r["status"] == "open")  # noqa: E731
    said = {"P18.4": "Switch + owner's order", "P9.4": "Yes, only people in it", "P16.10": "Both must agree",
            "P14.14": "Agree to all four", "P12.10": "Agree to all four", "P15.14": "Agree to all four"}
    for slot, words in said.items():
        assert "OWNER RULING 2026-12-26" in text[slot] and f'"{words}"' in text[slot], slot
    for slot in ("P18.4", "P9.4", "P14.14", "P12.10"):
        assert done[slot] and on(slot) == [] and "COMPLETION RECORD" in text[slot], slot
    #  (a) the move is built after launch, on an item that holds the audit by another brief only
    assert rows["FU-2982"]["status"] == "open" and rows["FU-2982"]["slot"] == "P14.10" and not done["P14.10"]
    assert not [r for r in fu.audit_gate_refusals(fable, reg) if r.startswith(("P14.10 ", "P14.14 ", "P12.10 "))]
    watch = next(r for r in _doc_json("PROTOCOL_REGISTER.json")["rows"] if r["namespace"] == "MCP")["revision_watch"]
    assert watch["state"] == "not published" and "after launch" in watch["after_launch"]
    #  (c) the three options the record holds, none adopted, and no further list asked for
    acc = " ".join(_read("docs/ACCELERATION_OPTIONS.md").split())
    assert "no further list needed" in acc and "completes this row" not in acc
    #  (b) and what is left on P15.14
    #  CHANGED ON PURPOSE (merged round G187): that run was made on the Owner's laptop, so the item is marked, on its record
    assert rows["FU-2951"]["status"] == "dropped" and done["P15.14"] and on("P15.14") == []
    assert rows["FU-2954"]["status"] == "done" and "COMPLETION RECORD (merged round G187" in text["P15.14"]


def test_g164_records_the_dropped_coding_agent_starts_nothing_even_with_its_licence_and_environment_met(monkeypatch):
    """Its switch on, its environment written, its licence and its pin met, on this process only: the ruling refuses it;
    with the ruling taken away the next rule speaks, so it is this rule that refused. No other agent is dropped."""
    import dataclasses
    from agentic_core.adapters.agents import kit
    a = dataclasses.replace(kit.AGENTS["openhands"], not_installed=None)
    monkeypatch.setenv(a.switch, "true")
    monkeypatch.setattr(kit, "environment_refusal", lambda agent, lock=None: None)
    monkeypatch.setattr(kit, "pin_refusal", lambda agent, program, pins=None: "the next rule")
    assert "26 December 2026" in kit.start_refusal(a, program=None)
    assert kit.start_refusal(dataclasses.replace(a, dropped=None), program=None) == "the next rule"
    assert [n for n, x in kit.AGENTS.items() if x.dropped] == ["openhands"]


def _doc_json(name: str):
    return json.loads(_read("docs/" + name))
