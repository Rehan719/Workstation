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
