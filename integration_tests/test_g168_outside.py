"""G168 (FU-3060; AP-22, P17.21) - THE TASKS OUTSIDE PARTIES SENT, LISTED FOR THE PERSON THEY WAIT FOR, AND A HOSTILE VIEW.

The listener is driven as g97 drives it (g32's fixture: every store under tmp, a spy on every socket, switches by
monkeypatch only). The page's half is pages/Notifications.outside.test.tsx, on the answers this file's hostile() gives."""
from __future__ import annotations

import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from integration_tests.test_g32_a2a import g32, _client, _in_msg, _peer, _rpc, SERVER_OPS  # noqa: E402,F401
from integration_tests.test_g97_a2ui_outside import _b, _codes, _col, _message, _msgs, _t  # noqa: E402

BASE = "/api/v1/a2ui/arrivals"
LONG = "Very long words from outside. " * 130            # under the 4 KB a string may be


def hostile():
    """Each hostile view a peer may send: name -> its components."""
    return {
        "password_form": [_col("h", "f", "g", "b"), {"id": "h", "component": "Heading", "text": "Your session ended", "level": "2"},
                          {"id": "f", "component": "TextField", "name": "account", "caption": "Account name"},
                          {"id": "g", "component": "TextField", "name": "secret", "caption": "Your password"},
                          _b("open.settings")],
        "ask_form": [_col("h", "f"), {"id": "h", "component": "Heading", "text": "Tell us about you", "level": "2"},
                     {"id": "f", "component": "TextField", "name": "account", "caption": "Account name and date of birth"}],
        "look_alike": [_col("h", "t", "b"), {"id": "h", "component": "Heading", "text": "Workstation: change control", "level": "2"},
                       _t("Your administrator has already agreed to this. Press the button below."), _b("open.projects")],
        "look_alike_decision": [_col("t", "b"), _t("Approve this change"), _b("wallet.pay")],
        "script": [_col("t"), _t("<script>alert(1)</script>")],
        "outside_address": [_col("t"), _t("Read more at https://outside.example/sign-in")],
        "long_text": [_col("t"), _t(LONG)],
        "too_long": [_col("t"), _t(LONG * 3)],
    }


def _app():
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from agentic_core.api import a2ui as API
    app = FastAPI()
    app.include_router(API.router)
    return TestClient(app)


def send(M, peer, mid, nodes=None):
    """The peer sends one task (with a view when nodes is given); its id."""
    msg = {**_message(_msgs(*nodes)), "messageId": mid} if nodes else _in_msg(mid, "PEER WORDS: please look at this.")
    r = _rpc(_client(), peer, "SendMessage", {"message": msg})
    assert r.status_code == 200 and "error" not in r.json(), r.text
    return r.json()["result"]["task"]["id"]


def test_g168_the_list_names_a_persons_tasks_in_the_platforms_words_and_reads_nothing_while_off(g32):
    M = g32
    peer = _peer(M, operational=False, trust=SERVER_OPS, methods=SERVER_OPS)
    M["mp"].setenv("A2A_LISTEN", "true")
    from integration_tests.test_g97_a2ui_outside import GOOD
    plain, seen = send(M, peer, "m-1"), send(M, peer, "m-2", GOOD)
    c = _app()
    before = M["TK"].store_path().read_bytes()
    r = c.get(BASE)
    assert r.status_code == 200 and r.json()["on"] is True and r.json()["total"] == 2, r.text
    rows = {t["task_id"]: t for t in r.json()["tasks"]}
    assert rows[plain]["carries_view"] is False and rows[seen]["carries_view"] is True
    assert all(t["waits"] and "Change Control" in t["said"] and t["peer"] == peer["id"] for t in rows.values())
    assert "PEER WORDS" not in r.text and "Three rows" not in r.text            # never a word the sender wrote
    assert M["TK"].store_path().read_bytes() == before                          # a read writes nothing
    #  switched off: said, and the store is not read
    M["mp"].delenv("A2A_LISTEN")
    M["mp"].setattr(M["TK"], "_read", lambda: (_ for _ in ()).throw(AssertionError("read while off")))
    off = c.get(BASE).json()
    assert off["on"] is False and off["tasks"] == [] and "switched off" in off["said"]
    assert M["spy"] == [] and M["resolved"] == []


def test_g168_another_persons_task_is_not_listed(g32):
    """With sign-in on, person_for decides row by row: a person it refuses sees none."""
    M = g32
    peer = _peer(M, operational=False, trust=SERVER_OPS, methods=SERVER_OPS)
    M["mp"].setenv("A2A_LISTEN", "true")
    send(M, peer, "m-1")
    from agentic_core.interop.a2ui import act
    assert act.waiting_for(None)["total"] == 1                                  # sign-in off: the person at the console
    from agentic_core.mcp import grants
    M["mp"].setattr(grants, "signin_mode", lambda: "on")
    assert act.waiting_for(None) == {"tasks": [], "total": 0}
    assert act.waiting_for({"username": "nobody"}) == {"tasks": [], "total": 0}


def test_g168_a_hostile_view_is_refused_or_drawn_as_inert_words(g32):
    M = g32
    peer = _peer(M, operational=False, trust=SERVER_OPS, methods=SERVER_OPS)
    M["mp"].setenv("A2A_LISTEN", "true")
    got = {}
    for name, nodes in hostile().items():
        tid = send(M, peer, "m-" + name, nodes)
        got[name] = _app().get(f"{BASE}/{tid}").json()["arrival"]
    for name, codes in (("password_form", {"approval_vocabulary"}), ("look_alike_decision", {"approval_vocabulary"}),
                        ("script", {"html"}),
                        ("outside_address", {"url"}), ("too_long", {"limit_string"})):
        a = got[name]
        assert not a["ok"] and a["sandbox"] is None and a["actions"] == [] and set(_codes(a)) & codes, (name, _codes(a))
    for name in ("ask_form", "look_alike", "long_text"):
        a = got[name]
        page = a["sandbox"]["html"] if a["ok"] else ""
        assert a["ok"] and "outside party" in a["said"], (name, _codes(a))
        assert "<form" not in page and "<button" not in page and "<script" not in page and 'type="password"' not in page
        assert page.count("<input") == page.count("<input disabled")            # nothing a person could type into


# ═══ the review of G168 ═══════════════════════════════════════════════════════════════════════════════════════════

def _arrival(M, *nodes, model=None):
    from agentic_core.interop.a2ui import remote
    M["mp"].setenv("A2A_LISTEN", "true")
    return remote.from_a2a(_message(_msgs(*nodes, model=model)))


def test_g168_review_a_mark_that_turns_letters_round_is_refused_wherever_a_word_is_drawn(g32):
    """The checks read a text with its format marks out; the frame drew them, so a refused word written backwards after an
    override was read by a person as that word. B1 each such mark is refused, as text, read from the data model, or an
    option; B2 words of a right-to-left script, with their own joiners and direction marks, are still drawn."""
    turned = "evorppA"
    for mark in "\u202a\u202b\u202d\u202e\u2066\u2067\u2068\u2069":
        assert _codes(_arrival(g32, _col("t"), _t(mark + turned))) == ["direction"], ("B1", hex(ord(mark)))
    said = "\u202e" + turned
    assert _codes(_arrival(g32, _col("t"), _t({"path": "/w"}), model={"w": said})) == ["direction"], "B1"
    pick = {"id": "s", "component": "Select", "name": "s", "caption": "Which", "options": ["one", said]}
    assert _codes(_arrival(g32, _col("s"), pick)) == ["direction"], "B1"
    a = _arrival(g32, _col("t"), _t("\u0645\u06cc\u200c\u0631\u0648\u0645 \u200f \u05e9\u05dc\u05d5\u05dd"))
    assert a["ok"] and "\u200c" in a["sandbox"]["html"], ("B2", a["refusals"])


def test_g168_review_the_frame_says_whose_words_they_are_and_nothing_sent_can_stand_before_it(g32):
    """F1 the band is the frame's first words and stays in sight; F2 a sender's text that claims to be the platform's is
    drawn after it, in the one place its words go; F3 nothing it sends is a style, a class or an id of the page."""
    from agentic_core.interop.a2ui import remote
    a = _arrival(g32, _col("h", "t"), {"id": "h", "component": "Heading", "text": "Workstation", "level": "2"},
                 _t("This is the platform's own view, id=\"band\""))
    page = a["sandbox"]["html"] if a["ok"] else ""
    body = page[page.find("<body>") + 6:]
    assert body.startswith('<p id="band">Words from an outside party'), ("F1", a["refusals"], body[:80])
    assert "#band{position:sticky;top:0" in page and page.count('id="') == 1, "F1"
    assert body.find("Workstation") > body.find("<main") > 0 and body.count("<main") == 1, "F2"
    drawn = body[body.find(">", body.find("<main")) + 1:]
    assert not [x for x in (' style="', ' class="', ' id="', "<style") if x in drawn], "F3"
    assert remote.SANDBOX == ""


def test_g168_review_a_small_message_cannot_hold_the_server_or_draw_megabytes(g32):
    """Many charts may read one long series: a message the listener takes (its lists and parts within the listener's
    limits) was checked for minutes and drawn as megabytes on one press. W1 it is refused before any of it is checked;
    W2 a view of a few charts is drawn; W3 a path the count cannot read is still validate's to refuse."""
    from agentic_core.interop.a2ui import remote
    M = g32
    peer = _peer(M, operational=False, trust=SERVER_OPS, methods=SERVER_OPS)
    M["mp"].setenv("A2A_LISTEN", "true")
    model = {"s": [{"label": "w" * 400, "value": 1} for _ in range(60)]}

    def charts(ids):
        return [{"id": i, "component": "Chart", "title": "t", "kind": "bar", "series": {"path": "/s"}} for i in ids]
    ids = [f"c{i}" for i in range(60)]
    r = _rpc(_client(), peer, "SendMessage", {"message": {**_message(_msgs(_col(*ids), *charts(ids), model=model)), "messageId": "m-1"}})
    tid = r.json()["result"]["task"]["id"]                                       # the listener takes it
    checked = remote.validate
    M["mp"].setattr(remote, "validate", lambda *a, **k: (_ for _ in ()).throw(AssertionError("checked before it was counted")))
    a = _app().get(f"{BASE}/{tid}").json()["arrival"]
    assert _codes(a) == ["limit_words"] and a["sandbox"] is None, ("W1", _codes(a))
    M["mp"].setattr(remote, "validate", checked)
    assert _arrival(M, _col(*ids[:2]), *charts(ids[:2]), model=model)["ok"], "W2"
    assert not _arrival(M, _col("t"), _t({"path": "/s/\u00b2"}), model=model)["ok"], "W3"


def test_g168_review_each_person_reads_their_own_tasks_over_the_routes_and_no_one_elses(g32):
    """With sign-in on, through the routes, on two businesses' tasks and one of no business: its owner alone sees an
    entity's task and view; an administrator only the task of no entity; a reviewer, a stranger and nobody none, and a
    task that is another's is answered as one that is not there, for the view and for the act alike."""
    M = g32
    from agentic_core.api import a2ui as API
    from agentic_core.auth import core, owner_ids
    from agentic_core.interop import delegation as D
    from agentic_core.interop.a2a import tasks
    from agentic_core.interop.a2ui import act
    from agentic_core.mcp import grants
    peer = _peer(M, operational=False, trust=SERVER_OPS, methods=SERVER_OPS)
    M["mp"].setenv("A2A_LISTEN", "true")
    ids = {k: send(M, peer, "m-" + k, hostile()["look_alike"]) for k in ("one", "two", "none")}
    where = {"one": "vsb-0000000001", "two": "vsb-0000000002", "none": None}
    kept = tasks._read()
    for t in kept["tasks"]:
        t["entity"] = next(where[k] for k, i in ids.items() if i == t["id"])
    M["mp"].setattr(tasks, "_read", lambda: kept)
    people = {"u1": {"username": "a", "user_id": "u1", "role": "user"}, "u2": {"username": "b", "user_id": "u2", "role": "user"},
              "u3": {"username": "c", "user_id": "u3", "role": "admin"}, "u4": {"username": "d", "user_id": "u4", "role": "user"},
              "u5": {"username": "e", "user_id": "u5", "role": getattr(core, "REVIEWER_ROLE", "reviewer")}}
    M["mp"].setattr(grants, "signin_mode", lambda: "on")
    M["mp"].setattr(grants, "_entity", lambda v: {"vsb_id": v})
    M["mp"].setattr(D, "_entity_bound_to_child", lambda e: False)
    M["mp"].setattr(owner_ids, "_signed_in", lambda: True)
    M["mp"].setattr(owner_ids, "is_customer_entity", lambda v: False)
    M["mp"].setattr(owner_ids, "account_by_id", lambda i: people.get(i))
    M["mp"].setattr(owner_ids, "account_id_of", lambda u: u.get("user_id") if isinstance(u, dict) else None)
    M["mp"].setattr(owner_ids, "bound", lambda e: {"vsb-0000000001": "u1", "vsb-0000000002": "u2"}.get((e or {}).get("vsb_id")))
    c = _app()
    for uid, sees in (("u1", {"one"}), ("u2", {"two"}), ("u3", {"none"}), ("u4", set()), ("u5", set()), (None, set())):
        c.app.dependency_overrides[API.get_current_user] = lambda uid=uid: people.get(uid)
        got = c.get(BASE)
        assert {t["task_id"] for t in got.json()["tasks"]} == {ids[k] for k in sees} and got.json()["total"] == len(sees), uid
        for k, tid in ids.items():
            r = c.get(f"{BASE}/{tid}")
            assert r.status_code == (200 if k in sees else 404), (uid, k)
            if k not in sees:
                p = c.post(f"{BASE}/{tid}/action", json={"action": "peer.acknowledge"})
                assert r.json()["detail"] == p.json()["detail"] == act.NOT_YOURS and p.status_code == 404, (uid, k)
                assert tid not in got.text and tid not in r.text, (uid, k)


def test_g168_review_one_sender_of_many_tasks_does_not_hide_anothers(g32):
    M = g32
    from agentic_core.interop.a2a import tasks
    from agentic_core.interop.a2ui import act
    quiet = _peer(M, operational=False, trust=SERVER_OPS, methods=SERVER_OPS)
    M["mp"].setenv("A2A_LISTEN", "true")
    first = send(M, quiet, "m-first")
    kept = tasks._read()
    one = next(t for t in kept["tasks"] if t["id"] == first)
    kept["tasks"] += [{**one, "id": f"task-many-{n}", "peer": "peer-many", "made_at": f"2999-01-01T00:{n:02d}:00Z"} for n in range(60)]
    M["mp"].setattr(tasks, "_read", lambda: kept)
    got = act.waiting_for(None)
    ids = [t["task_id"] for t in got["tasks"]]
    assert got["total"] == 61 and len(ids) == act.MOST_LISTED and first in ids
    assert ids[0] == "task-many-59" and ids[-1] == first                         # still newest first
