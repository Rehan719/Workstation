"""G176 - A COMPLAINT ABOUT HOW A PERSON'S DATA IS USED (FU-3489), and the fund said in plain words (FU-3488).

The routes are driven, the store and the accounts on the test's own files, sign-in on in this process only (monkeypatch),
every person, word and address made up. Nothing connects outward, and no entity is deleted.

Guards (test_g176_):
 open_to_anyone       a person with no account makes one and reads its outcome, sign-in on and off; signed in or not is not kept
 first_and_regulator  the urgent lines come before everything and are the tree's own; the regulator's page is the register's
 one_answer           a wrong reference, a wrong key, a missing complaint and text that is no key answer the same
 bounds               body, words, count by address, count by everyone, count kept; a refusal keeps nothing
 nothing_typed        no refusal, log line or evidence entry holds what was typed or the key; only the key's hash is kept
 administrators       every other caller is refused; a step at an old turn is refused; each step has who and when
 what_the_key_opens   no words, contact, note or administrator's name
 removal_and_erasure  typed back, journalled and replayed; an account's erasure takes out what named it, and nothing else
 sign_in_off          with sign-in off the list is nobody's to read, answer or remove from, and nothing names a complaint
 a_machine            an issued key and an AI tester's account are no administrator's session here, whoever's role they carry
 a_flood              strangers' flood, from many addresses, leaves the door open to a person who is signed in; answering
                      opens room; an IPv6 network is one address; another website cannot send one; an address is dropped
 in_no_bundle         no person's and no business's bundle holds a complaint, or says that there is one
 a_full_disk          nothing is kept or changed, and it says so; two at once are both kept
 erased_administrator the name and id go from the steps and answers, which stay
 waiting              it is counted in the administrators' waiting list, without its words
 fund_words           no page's words speak of investing without virtual, WST, practice or simulated beside them
"""
from __future__ import annotations

import json
import logging
import pathlib
import re
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "integration_tests"))

from test_mvp_spine import _w1905_setup, client  # noqa: E402,F401

AT = "/api/v1/support/data-complaints"
APP = ROOT / "apps" / "workstation-superapp" / "src"
WORDS = "g176 made-up words <script>alert(1)</script> about my data"
REACH = "g176-made-up@example.invalid"


@pytest.fixture
def fresh(monkeypatch, tmp_path):
    """An empty store and an empty counter, and the erasure journal on the test's own file."""
    from agentic_core.auth import core, erase_person
    from agentic_core.support import data_complaints as dc
    monkeypatch.setattr(dc, "_path", lambda: tmp_path / "data_complaints.json")
    monkeypatch.setattr(core, "_ATTEMPTS", {})
    monkeypatch.setattr(erase_person, "journal_paths", lambda: [tmp_path / "g176_journal.jsonl"])
    return dc


def _make(client, words=WORDS, contact=REACH, **kw):
    r = client.post(AT, json={"words": words, **({"contact": contact} if contact else {})}, **kw)
    assert r.status_code == 200, r.text[:300]
    return r.json()


def _read(client, m, **kw):
    return client.post(f"{AT}/read", json={"reference": m["reference"], "key": m["key"]}, **kw)


def test_g176_open_to_anyone_with_an_account_or_without(client, fresh, monkeypatch, tmp_path):
    from agentic_core.api import data_complaints as api
    off = client.get(f"{AT}/about").json()
    assert off["who_reads"] == api.WHO_READS_OFF and "cannot be opened" in off["who_reads"]
    assert _read(client, _make(client)).json()["state"] == "received"
    _mods, N, H, _pw = _w1905_setup(client, monkeypatch, tmp_path)
    assert client.get(f"{AT}/about").json()["who_reads"] == api.WHO_READS
    anon = _make(client)                                            # no token at all
    assert client.get("/api/v1/support/tickets").status_code == 401   # the neighbour it is not: an account's only
    seen = _read(client, anon).json()
    assert [s["did"] for s in seen["steps"]] == ["received"] and seen["steps"][0]["at"].endswith("Z")
    _make(client, headers=H["au"])
    rows = json.loads(fresh._path().read_text(encoding="utf-8"))
    assert len(rows) == 3 and all(set(r) == {"reference", "key_sha256", "received_at", "words", "contact", "state",
                                             "steps", "answers", "from_a_child"} for r in rows)
    #  the account of a person who was signed in is not kept, nor the address it came from
    assert N["au"] not in json.dumps(rows) and "testclient" not in json.dumps(rows)


def test_g176_first_and_regulator_are_the_trees_own(client, fresh):
    from agentic_core.api import care
    a = client.get(f"{AT}/about").json()
    m = _make(client)
    for first in (a["first"], m["first"]):                           # whatever is typed, in the receipt as well
        assert first["said"].startswith(care.RISK_URGENT)
        assert {r["id"] for r in first["routes"]} == {"danger_from_a_person", "seriously_ill_or_injured", "mental_health_crisis"}
        assert care.childrens_route() in first["a_child"] and first["a_child_elsewhere"] == care.ni_at_risk("child at risk")
    row = next(r for r in json.loads((ROOT / "docs/SOURCES.json").read_text(encoding="utf-8"))["rows"] if r["id"] == "ico-duaa-2025")
    assert a["regulator"]["page"] == row["page"] and a["regulator"]["read_on"] == row["read_on"]
    #  no day, week or month is promised anywhere, and nothing says a message will be sent
    said = json.dumps([a["what_happens"], a["no_date"], a["kept"], a["who_reads"], a["contact_said"], a["regulator"]["said"], m["keep_these"]])
    assert not re.search(r"\b(\d+|one|two|three|few|working)\s+(calendar\s+)?(days?|weeks?|months?|hours?)\b", said, re.I), said
    assert "does not write to you" in said and "nobody has set one" in said


def test_g176_one_answer_for_wrong_and_missing(client, fresh, monkeypatch):
    from agentic_core.api import data_complaints as api
    monkeypatch.setattr(api, "READS_PER_ADDRESS", 100)
    m, other = _make(client), _make(client)
    tries = [(m["reference"], "x" * 43), (m["reference"], other["key"]), ("DC-ZZZZZ-ZZZZZ-ZZZZZ", m["key"]),
             ("DC-ZZZZZ-ZZZZZ-ZZZZZ", "x" * 43), ("no reference", "no key"), (None, None), (7, ["a"]), ("", ""),
             (m["reference"], fresh._read()[0]["key_sha256"]), ("\ud800", "\ud800")]
    got = {(r.status_code, r.text) for r in (client.post(f"{AT}/read", content=json.dumps({"reference": a, "key": b}),
                                                         headers={"Content-Type": "application/json"})
                                             for a, b in tries)}
    assert got == {(404, json.dumps({"detail": fresh.NO_SUCH}, separators=(",", ":")))}, got
    assert _read(client, m).status_code == 200
    #  a try is counted, right or wrong, and the count stops them before the store is read
    monkeypatch.setattr(api, "READS_PER_ADDRESS", 1)
    monkeypatch.setattr(fresh, "read_by_key", lambda *_a: pytest.fail("the store was read past the count"))
    assert _read(client, m).status_code == 429


def test_g176_bounds_on_size_and_rate(client, fresh, monkeypatch, tmp_path):
    from agentic_core import overload
    from agentic_core.api import data_complaints as api
    for body, status in (({"words": "short"}, 422), ({"words": "x" * (fresh.WORDS_MOST + 1)}, 422), ({}, 422), ([], 422),
                         ({"words": WORDS, "contact": "y" * (fresh.CONTACT_MOST + 1)}, 422), ({"words": WORDS, "name": "z"}, 422),
                         ({"words": 12345678901}, 422), ({"words": WORDS + "\x00"}, 422), ({"words": "x" * (api.BODY_MOST + 1)}, 413)):
        r = client.post(AT, json=body)
        assert r.status_code == status, (str(body)[:60], r.status_code)
    assert not fresh._path().exists()
    for _ in range(api.MADE_PER_ADDRESS):
        _make(client)
    r = client.post(AT, json={"words": WORDS})
    assert r.status_code == 429 and r.headers["retry-after"]
    #  from other addresses, everyone's count still stops it
    where = {"n": 0}

    def another(_scope):
        where["n"] += 1
        return f"address:made-up-{where['n']}"
    monkeypatch.setattr(overload, "caller_of", another)
    monkeypatch.setattr(api, "MADE_BY_EVERYONE", api.MADE_PER_ADDRESS + 2)
    assert [client.post(AT, json={"words": WORDS}).status_code for _ in range(3)] == [200, 200, 429]
    #  and at the most that is kept, it says so and keeps nothing; a removal opens room
    monkeypatch.setattr(api, "MADE_BY_EVERYONE", 1000)
    kept = len(fresh._read())
    monkeypatch.setattr(fresh, "KEPT_MOST", kept + fresh.KEPT_FOR_ACCOUNTS)
    r = client.post(AT, json={"words": WORDS})
    assert (r.status_code, r.json()["detail"]) == (503, fresh.FULL) and len(fresh._read()) == kept
    ref = fresh._read()[0]["reference"]
    H = _w1905_setup(client, monkeypatch, tmp_path)[2]
    assert client.post(f"{AT}/{ref}/remove", json={"confirm_reference": ref, "why": "made-up: asked for"}, headers=H["adm"]).status_code == 200
    assert client.post(AT, json={"words": WORDS}).status_code == 200


def test_g176_nothing_typed_is_repeated_or_logged(client, fresh, monkeypatch, caplog, tmp_path):
    from agentic_core.ueg.logger import VSBUEGLogger
    logged, real = [], VSBUEGLogger.log_event

    async def seen(self, *a, **k):
        logged.append((a, k))
        return await real(self, *a, **k)
    monkeypatch.setattr(VSBUEGLogger, "log_event", seen)
    H = _w1905_setup(client, monkeypatch, tmp_path)[2]
    caplog.set_level(logging.DEBUG)
    m = _make(client)
    _read(client, m)
    client.post(f"{AT}/{m['reference']}/look", json={"turn": 1, "note": "g176 a made-up note"}, headers=H["adm"])
    bad = client.post(AT, json={"words": WORDS + "\x00", "contact": REACH})
    odd = client.post(f"{AT}/{m['reference']}/answer", json={"turn": "g176 a made-up note", "outcome": "agreed"}, headers=H["adm"])
    assert "made-up" not in bad.text and odd.status_code == 422
    text = "\n".join(r.getMessage() for r in caplog.records) + repr(logged)
    for typed in ("g176 made-up words", REACH, m["key"], "g176 a made-up note"):
        assert typed not in text, typed
    kept = fresh._path().read_text(encoding="utf-8")
    import hashlib
    assert m["key"] not in kept and hashlib.sha256(m["key"].encode()).hexdigest() in kept
    for r in (client.get(f"{AT}", headers=H["adm"]), _read(client, m)):
        assert r.headers["cache-control"] == "no-store" and r.headers["content-type"].startswith("application/json")
    #  the module calls no evidence graph, no model and no mail: a stranger must not be able to fill or leak into one
    for rel in ("agentic_core/support/data_complaints.py", "agentic_core/api/data_complaints.py"):
        imports = " ".join(re.findall(r"^\s*(?:from|import) .*$", (ROOT / rel).read_text(encoding="utf-8"), re.M))
        assert not re.search(r"ueg|ledger|smtp|mail|requests|httpx|gateway|logging", imports, re.I), imports


def test_g176_administrators_only_each_step_at_its_turn(client, fresh, monkeypatch, tmp_path):
    _mods, N, H, _pw = _w1905_setup(client, monkeypatch, tmp_path)
    m = _make(client)
    ref = m["reference"]
    acts = [("GET", AT, None), ("POST", f"{AT}/{ref}/look", {"turn": 1, "note": "n"}),
            ("POST", f"{AT}/{ref}/answer", {"turn": 1, "outcome": "agreed", "answer": "a made-up answer"}),
            ("POST", f"{AT}/{ref}/remove", {"confirm_reference": ref})]
    before = fresh._path().read_bytes()
    for method, url, body in acts:
        for h, status in ((None, 401), (H["au"], 403), (H["rvw"], 403)):
            r = client.request(method, url, json=body, headers=h or {})
            assert r.status_code == status and ref not in r.text, (method, url, r.status_code)
    assert fresh._path().read_bytes() == before
    adm = H["adm"]
    one = client.get(AT, headers=adm).json()["complaints"][0]
    assert one["words"] == WORDS and one["contact"] == REACH and "key_sha256" not in one and one["turn"] == 1
    r = client.post(f"{AT}/{ref}/look", json={"turn": 1, "note": "read the log"}, headers=adm).json()
    assert r["state"] == "being looked into" and r["steps"][-1]["by"] == N["adm"] and r["steps"][-1]["by_account_id"]
    stale = client.post(f"{AT}/{ref}/answer", json={"turn": 1, "outcome": "agreed", "answer": "a made-up answer"}, headers=adm)
    assert (stale.status_code, stale.json()["detail"]) == (409, fresh.MOVED)
    for bad in ({"turn": 2, "outcome": "granted", "answer": "a made-up answer"}, {"turn": 2, "outcome": "agreed", "answer": " "}):
        assert client.post(f"{AT}/{ref}/answer", json=bad, headers=adm).status_code == 422
    for turn, outcome, words in ((2, "not_agreed", "the first made-up answer"), (3, "agreed", "the second made-up answer")):
        assert client.post(f"{AT}/{ref}/answer", json={"turn": turn, "outcome": outcome, "answer": words}, headers=adm).status_code == 200
    seen = _read(client, m).json()
    assert [(a["outcome"], a["answer"]) for a in seen["answers"]] == [
        (fresh.OUTCOMES["not_agreed"], "the first made-up answer"), (fresh.OUTCOMES["agreed"], "the second made-up answer")]
    assert client.get(AT, headers=adm).json()["waiting"] == 0
    assert client.get(AT, params={"show": "finished"}, headers=adm).json()["complaints"][0]["reference"] == ref


def test_g176_what_the_key_opens_is_the_outcome_only(client, fresh, monkeypatch, tmp_path):
    _mods, N, H, _pw = _w1905_setup(client, monkeypatch, tmp_path)
    m = _make(client)
    client.post(f"{AT}/{m['reference']}/look", json={"turn": 1, "note": "g176 a made-up note"}, headers=H["adm"])
    client.post(f"{AT}/{m['reference']}/answer", json={"turn": 2, "outcome": "agreed", "answer": "a made-up answer"}, headers=H["adm"])
    r = _read(client, m)
    assert set(r.json()) == {"reference", "received_at", "state", "steps", "answers", "regulator", "no_date"}
    assert all(set(s) == {"did", "at"} for s in r.json()["steps"])
    for held in ("g176 made-up words", REACH, "g176 a made-up note", N["adm"]):
        assert held not in r.text, held


def test_g176_removal_and_erasure_take_the_words_out_and_keep_them_out(client, fresh, monkeypatch, tmp_path):
    from agentic_core.auth import erase_person as EP
    H = _w1905_setup(client, monkeypatch, tmp_path)[2]
    m = _make(client)
    before = fresh._path().read_bytes()
    r = client.post(f"{AT}/{m['reference']}/remove", json={"confirm_reference": "yes"}, headers=H["adm"])
    assert r.status_code == 409 and fresh._path().read_bytes() == before
    r = client.post(f"{AT}/{m['reference']}/remove", json={"confirm_reference": m["reference"], "why": "made-up: asked for"}, headers=H["adm"])
    assert r.status_code == 200 and r.json()["journal"].startswith("journalled"), r.text[:300]
    for held in ("g176 made-up words", REACH):
        assert held not in fresh._path().read_text(encoding="utf-8")
    assert _read(client, m).json()["state"] == "removed"             # the dated steps stay, for whoever holds the key
    #  a restore brings the words back; the replay takes them out again, and leaves the others
    fresh._path().write_bytes(before)
    out = EP.replay(via="g176")
    assert out["stopped"] is None and out["self_deletes_replayed"] == 1, out
    assert "g176 made-up words" not in fresh._path().read_text(encoding="utf-8")
    #  an account's erasure: its name, or an address that holds its email address; never a longer address or the words
    mine = [_make(client, contact=c)["reference"] for c in ("Made-Up-Person", f"write to {REACH.upper()}")]
    _ATT = __import__("agentic_core.auth.core", fromlist=["x"])._ATTEMPTS
    _ATT.clear()
    left = [_make(client, contact=c, words=w)["reference"] for c, w in (
        ("x" + REACH, WORDS), (REACH + ".more", WORDS), (None, f"about {REACH} and made-up-person"))]
    assert fresh.erase_hook("made-up-person", {"email": REACH}) == 2
    by = {x["reference"]: x["state"] for x in fresh._read()}
    assert {by[x] for x in mine} == {"removed"} and {by[x] for x in left} == {"received"}
    assert "data_complaints.json" in EP.HOOKS and "data_complaints.json" in EP.SELF_DELETE_HOOKS


def test_g176_a_store_that_cannot_be_read_shows_and_changes_nothing(client, fresh, monkeypatch, tmp_path):
    H = _w1905_setup(client, monkeypatch, tmp_path)[2]
    fresh._path().write_text("{not json", encoding="utf-8")
    for r in (client.get(AT, headers=H["adm"]), client.post(AT, json={"words": WORDS}), client.post(f"{AT}/read", json={"reference": "a", "key": "b"})):
        assert (r.status_code, r.json()["detail"]) == (503, fresh.UNREAD)
    assert fresh._path().read_text(encoding="utf-8") == "{not json"


def test_g176_sign_in_off_shows_and_changes_nothing(client, fresh):
    from agentic_core.api import data_complaints as api
    m = _make(client)
    before = fresh._path().read_bytes()
    for method, tail, body in (("GET", "", None), ("POST", f"/{m['reference']}/look", {"turn": 1}),
                               ("POST", f"/{m['reference']}/answer", {"turn": 1, "outcome": "agreed", "answer": "a made-up answer"}),
                               ("POST", f"/{m['reference']}/remove", {"confirm_reference": m["reference"], "why": "made-up: asked for"})):
        r = client.request(method, AT + tail, json=body)
        assert (r.status_code, r.json()["detail"]) == (409, api.SIGN_IN_OFF), (tail, r.text[:200])
    assert fresh._path().read_bytes() == before
    assert m["reference"] not in client.get("/api/v1/waiting").text
    assert _read(client, m).status_code == 200                       # the person's own key still opens the outcome


def test_g176_a_machine_with_an_administrators_role_reads_none(client, fresh, monkeypatch, tmp_path):
    _mods, N, H, _pw = _w1905_setup(client, monkeypatch, tmp_path)
    from agentic_core.auth import core
    m = _make(client)
    made = client.post("/api/v1/auth/api-key", json={"name": "g176"}, headers=H["adm"])
    assert made.status_code in (200, 201), made.text[:200]
    key = {"Authorization": f"Bearer {made.json()['api_key']}"}
    users = core._load_users()
    users[N["ait"]]["role"] = "admin"                                # an AI tester's account, given the role by hand
    core._save_users(users)
    for h in (key, H["ait"]):
        assert client.get(AT, headers=h).status_code == 403
        assert client.post(f"{AT}/{m['reference']}/look", json={"turn": 1}, headers=h).status_code == 403
        assert m["reference"] not in client.get("/api/v1/waiting", headers=h).text
    for who in ("ch", "tst", "rvw", "au"):                           # a child's, a tester's, a reviewer's, a member's account
        assert client.get(AT, headers=H[who]).status_code == 403, who
    assert client.get(AT, headers=H["adm"]).status_code == 200


def test_g176_a_flood_leaves_a_fair_way_in(client, fresh, monkeypatch, tmp_path):
    from agentic_core import overload
    from agentic_core.api import data_complaints as api
    from agentic_core.auth import core
    _mods, N, H, _pw = _w1905_setup(client, monkeypatch, tmp_path)
    #  another website can make a visitor's browser send a form or plain text, never this
    for kind in ("text/plain", "application/x-www-form-urlencoded", None):
        r = client.post(AT, content=json.dumps({"words": WORDS}), headers={"Content-Type": kind} if kind else {})
        assert r.status_code == 415 and not fresh._path().exists(), kind
    real, seen = overload.caller_of, {"n": 0}

    def strangers(scope):                                            # each stranger from an address of their own
        who = real(scope)
        seen["n"] += 1
        return who if who.startswith("account:") else f"address:made-up-{seen['n']}"
    monkeypatch.setattr(overload, "caller_of", strangers)
    monkeypatch.setattr(api, "MADE_BY_EVERYONE", 3)
    assert [client.post(AT, json={"words": WORDS}).status_code for _ in range(4)] == [200, 200, 200, 429]
    signed = client.post(AT, json={"words": WORDS}, headers=H["au"])
    assert signed.status_code == 200 and N["au"] not in fresh._path().read_text(encoding="utf-8")
    assert client.post(AT, json={"words": WORDS}, headers={"Authorization": "Bearer made.up.token"}).status_code == 429
    #  the places: strangers' run out first, a signed-in person's stay; answering one opens room and destroys nothing
    monkeypatch.setattr(api, "MADE_BY_EVERYONE", 1000)
    monkeypatch.setattr(fresh, "KEPT_MOST", 6)
    monkeypatch.setattr(fresh, "KEPT_FOR_ACCOUNTS", 2)
    assert client.post(AT, json={"words": WORDS}).status_code == 503
    assert client.post(AT, json={"words": WORDS}, headers=H["au"]).status_code == 200
    for ref in [r["reference"] for r in fresh._read()][:2]:
        assert client.post(f"{AT}/{ref}/answer", json={"turn": 1, "outcome": "agreed", "answer": "a made-up answer"},
                           headers=H["adm"]).status_code == 200
    assert client.post(AT, json={"words": WORDS}).status_code == 200
    #  one IPv6 network is one caller, a header about another address is not read, and a count that ran out is dropped
    monkeypatch.setattr(overload, "caller_of", real)
    assert len({overload.caller_of({"client": (f"2001:db8::{i}", 1), "headers": [(b"x-forwarded-for", b"192.0.2.%d" % i)]})
                for i in range(1, 6)}) == 1
    core._ATTEMPTS.clear()
    monkeypatch.setattr(fresh, "KEPT_MOST", 100)
    assert client.post(AT, json={"words": WORDS}).status_code == 200
    assert any("testclient" in k for k in core._ATTEMPTS)
    for k in list(core._ATTEMPTS):
        core._ATTEMPTS[k] = [t - core.ATTEMPT_WINDOW_S - 1 for t in core._ATTEMPTS[k]]
    core._attempt_wait("signin:addr:made-up", 5)                     # whoever is counted next, at any door
    assert not core._ATTEMPTS


def test_g176_a_complaint_is_in_no_bundle(client, fresh, tmp_path):
    from agentic_core.migration import bundle as B
    root = tmp_path / "files"
    root.mkdir()
    (root / "data_complaints.json").write_text(json.dumps([
        {"reference": "DC-AAAAA-AAAAA-AAAAA", "words": WORDS, "contact": who, "state": "being looked into", "answers": [],
         "steps": [{"did": "being looked into", "at": "2026-12-26T00:00:00Z", "by": "g176-admin", "by_account_id": "uid-g176"}]}
        for who in ("g176-named", "vsb-0123456789", None)]), encoding="utf-8")
    said = []
    for uid, name in (("uid-g176", "g176-admin"), ("uid-other", "g176-named")):
        left = {}
        parts = B.person_partitions(root, uid, [name], (set(), set()), left, {})
        assert "made-up" not in json.dumps([list(p) for p in parts.values()])
        said.append([o for o in left.values() if o["path"] == "complaints about how data is used"])
    assert B.LEFT_OUT["complaints"][3] == ("data_complaints.json",) and said[0] == said[1] and said[0][0]["count"] == 0           # said to both alike
    assert not B.person_rules("data_complaints.json") and not B.entity_store("data_complaints.json")


def test_g176_a_full_disk_and_two_at_once(client, fresh, monkeypatch):
    from concurrent.futures import ThreadPoolExecutor
    from agentic_core import config
    _make(client)
    before, real = fresh._path().read_bytes(), config.atomic_write_json

    def full(*_a, **_k):
        raise OSError(28, "No space left on device")
    monkeypatch.setattr(config, "atomic_write_json", full)
    r = client.post(AT, json={"words": WORDS})
    assert (r.status_code, r.json()["detail"]) == (503, fresh.NOT_WRITTEN) and fresh._path().read_bytes() == before
    monkeypatch.setattr(config, "atomic_write_json", real)
    with ThreadPoolExecutor(8) as ex:
        refs = {m["reference"] for m in ex.map(lambda _i: fresh.make(WORDS), range(16))}
    assert len(refs) == 16 and len(fresh._read()) == 17
    ref = sorted(refs)[0]

    def step(i):
        try:
            return fresh.answer(ref, 1, "agreed", f"a made-up answer {i}", "a", "b")["state"]
        except fresh.Refused as exc:
            return exc.status
    with ThreadPoolExecutor(8) as ex:
        assert sorted(map(str, ex.map(step, range(8)))) == ["409"] * 7 + ["answered"]


def test_g176_an_erased_administrators_name_goes_and_the_steps_stay(client, fresh):
    m = _make(client, contact=None)
    fresh.answer(m["reference"], 1, "agreed", "a made-up answer", "g176-admin", "uid-g176")
    assert fresh.erase_hook("g176-admin", {"user_id": "uid-of-another"}) == 0   # the same name, another account
    assert fresh.erase_hook("g176-admin", {"user_id": "uid-g176"}) == 1
    row = fresh._read()[0]
    assert "g176-admin" not in json.dumps(row) and "uid-g176" not in json.dumps(row)
    assert [s["did"] for s in row["steps"]] == ["received", "answered"] and row["words"] == WORDS and row["answers"][0]["answer"]


def test_g176_waiting_counts_it_without_its_words(client, fresh, monkeypatch, tmp_path):
    H = _w1905_setup(client, monkeypatch, tmp_path)[2]
    m = _make(client)
    assert m["reference"] not in client.get("/api/v1/waiting", headers=H["au"]).text
    r = client.get("/api/v1/waiting", headers=H["adm"])
    assert r.status_code == 200, r.text[:200]
    assert m["reference"] in r.text and "g176 made-up words" not in r.text and REACH not in r.text


# ── FU-3488 ─────────────────────────────────────────────────────────────────────────────────────────────────────────
#  lines that speak of investing with neither word beside them, each with why it invites nobody. An exact list
LEFT = {
    ("pages/enterprise/EconomyOperations.tsx", "the investment candidates"): "names the list in a failed read's sentence, under a "
                                                                              "heading that says virtual WST",
    ("lib/api.ts", "the investee is not credited"): "says the funding was recorded and nobody was credited",
    ("lib/api.ts", "whether the investee was credited"): "says nothing here shows that anybody was credited",
    ("pages/enterprise/VSBEconomy.tsx", "self_investment"): "an account's id and its name in the entity's books, on a page whose "
                                                            "heading says all flows are virtual",
    ("pages/enterprise/EconomyOperations.tsx", "Every holding with its invested capital"): "the same paragraph ends: Virtual WST",
}
BESIDE = re.compile(r"\b(virtual|WST|practice|simulat\w+)\b|_wst\b", re.I)


def _speaks_of_investing(rel_text):
    out = []
    for rel, text in rel_text:
        body = re.sub(r"/\*.*?\*/", lambda x: "\n" * x.group().count("\n"), text, flags=re.S)
        for line in body.splitlines():
            line = re.sub(r"(?<!:)//.*$", "", line)
            if re.search(r"invest(?!igat)", line, re.I) and not BESIDE.search(line):
                out.append((rel, line.strip()))
    return out


def test_g176_fund_words_say_practice_or_virtual():
    files = [(p.relative_to(APP).as_posix(), p.read_text(encoding="utf-8")) for p in sorted(APP.rglob("*.ts*"))
             if ".test." not in p.name]
    files += [(p.relative_to(ROOT).as_posix(), p.read_text(encoding="utf-8")) for p in sorted((APP / "locales").glob("*.json"))]
    assert len(files) > 200
    found = _speaks_of_investing(files)
    loose = [f for f in found if not any(f[0] == rel and part in f[1] for rel, part in LEFT)]
    assert not loose, f"words that speak of investing with neither virtual nor practice beside them: {loose}"
    unused = [k for k in LEFT if not any(f[0] == k[0] and k[1] in f[1] for f in found)]
    assert not unused, f"listed and no longer there: {unused}"
    #  the two this row named, driven through the same reader
    assert len(_speaks_of_investing([("x", "description: 'Investment allocation & reporting',"), ("x", "Global Investment Civilisation"),
                                     ("x", "Practice money (virtual WST) you invest")])) == 2
    from agentic_core.avatars import api as av
    assert "virtual WST only" in av.DOMAIN_PROMPTS["capital"] and "Never invite" in av.DOMAIN_PROMPTS["capital"]


def test_g176_the_page_is_linked_where_data_is_spoken_of():
    for rel in ("pages/Settings.tsx", "pages/support/Support.tsx", "pages/Login.tsx", "components/qep/CommunityLinks.tsx"):
        assert '<DataComplaintLink to="/data-complaint" />' in (APP / rel).read_text(encoding="utf-8"), rel
    page = (APP / "pages/DataComplaint.tsx").read_text(encoding="utf-8")
    inbox = (APP / "components/DataComplaintsInbox.tsx").read_text(encoding="utf-8")
    for text in (page, inbox):
        code = re.sub(r"^\s*//.*$", "", text, flags=re.M)
        assert "dangerouslySetInnerHTML" not in code and "innerHTML" not in code
        assert "localStorage" not in code and "sessionStorage" not in code
