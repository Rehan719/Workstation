"""G164 - THE OWNER'S RULINGS OF 26 DECEMBER 2026, BUILT (P18.4, P9.4, P16.16 beside P16.25; P14.14, P12.10, P15.14).

    test_g164_p184_    a standing order whose whole file is put back is refused (FU-3074's witness adopted)
    test_g164_p94_     only the people in a damaged channel repair it; the others are told; it is recorded (FU-3068)
    test_g164_p1610_   the final switch-over and going live need the customer's representative AND the Board (FU-3454)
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
    assert not (comms._log_dir(EA, ids[0]) / "repairs.json").exists(), "a key's repair was made"
    r = client.post(f"{base}/{ids[0]}/repair", headers=H["a"], json={"confirm_last": 1})
    assert r.status_code == 200, r.text[:300]
    rows = {x["channel_id"]: x for x in client.get(base, headers=H["a"]).json()["channels"]}
    assert rows[ids[0]]["repaired"]["by"] == comms.OWNER_LABEL and rows[ids[0]]["repaired"]["last"] == 1, "L1"
    assert "repaired" not in rows[ids[1]], "L1"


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
