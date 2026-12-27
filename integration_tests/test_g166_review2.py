"""G166 review 2 (completeness): remote access over a real loopback socket with sign-in on, two made-up people with a
business each: what a slow, a dropped, a malformed or an upgraded request gets; a flood of sign-ins; and two
listeners on one store. (What each journey says its driver does by itself: test_g166r2_ in test_g44a_journeys.py.)"""
from __future__ import annotations

import json
import logging
import pathlib
import random
import socket
import sys
import threading
import time

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
for _p in (str(ROOT), str(ROOT / "integration_tests"), str(ROOT / "scripts")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from test_g166_review1 import BUSINESS, two  # noqa: E402,F401 - the fixture, reused

OWN = "workstation://person/entities"


def opened(f):
    host, port = f.access.netloc.split(":")
    return socket.create_connection((host, int(port)), 60)


def answered(s):
    """Everything the listener sends until it closes or the answer is whole: (status, {header: value}, body)."""
    got = b""
    while b"\r\n\r\n" not in got:
        more = s.recv(65536)
        if not more:
            break
        got += more
    head, _, body = got.partition(b"\r\n\r\n")
    lines = head.decode("latin-1").split("\r\n")
    names = [ln.split(":", 1)[0].lower() for ln in lines[1:]]
    heads = {ln.split(":", 1)[0].lower(): ln.split(":", 1)[1].strip() for ln in lines[1:]}
    assert names.count("cache-control") <= 1, lines
    while len(body) < int(heads.get("content-length") or 0):
        more = s.recv(65536)
        if not more:
            break
        body += more
    return int(lines[0].split(" ")[1]), heads, body


def head_of(f, G95, key, length, method="POST", path="/mcp", more=()):
    rows = [f"{method} {path} HTTP/1.1", f"Host: {f.access.netloc}", f"Origin: {G95.ORIGIN}", f"Authorization: Bearer {key}",
            "Content-Type: application/json", f"MCP-Protocol-Version: {G95.MODERN}", "Mcp-Method: resources/read",
            f"Mcp-Name: {OWN}", f"Content-Length: {length}", *more]
    return ("\r\n".join(rows) + "\r\n\r\n").encode()


def test_g166r2_a_slow_body_is_gated_again_when_it_is_whole_and_one_that_never_ends_is_ended(two, monkeypatch, caplog):
    """B1 a request held open half sent while remote access is switched off is refused as any other when its body is whole,
    and what was open is closed; B2 a key revoked while the body was on its way admits nothing; B3 a body that does not
    end is answered 408, and its connection closed, after BODY_SECONDS; B4 a caller gone in the middle of its body leaves
    no error behind and the listener serves the next."""
    f, G95 = two
    from agentic_core.mcp import remote as R
    own = json.dumps(G95.frame("resources/read", uri=OWN)).encode()

    def held(key, between):
        with opened(f) as s:
            s.sendall(head_of(f, G95, key, len(own)) + own[:20])
            time.sleep(0.5)
            between()
            s.sendall(own[20:])
            return answered(s)
    a, b = f.token("a"), f.token("b")
    status, head, said = held(a, lambda: None)
    assert status == 200 and BUSINESS["a"].encode() in said and head["cache-control"] == "no-store"
    status, _h, said = held(b, lambda: f.http.post("/mcp/revoke", data={"token": b, "client_id": f.client_id},          # B2
                                                   headers={"Origin": G95.ORIGIN}))
    assert status == 401 and BUSINESS["b"].encode() not in said
    status, head, said = held(a, lambda: monkeypatch.setenv(R.SWITCH, "false"))                                        # B1
    assert status == 503 and BUSINESS["a"].encode() not in said and head["cache-control"] == "no-store"
    monkeypatch.setenv(R.SWITCH, "true")
    assert f.read(a).status_code == 401, "a key outlived the switch"
    monkeypatch.setattr(R, "BODY_SECONDS", 1.0, raising=False)                                                         # B3
    a = f.token("a")
    with opened(f) as s:
        s.settimeout(20)
        s.sendall(head_of(f, G95, a, len(own)) + own[:20])
        status, head, _said = answered(s)
        assert status == 408 and head["cache-control"] == "no-store" and head["connection"] == "close"
        assert s.recv(10) == b""
    caplog.clear()                                                                                                     # B4
    with caplog.at_level(logging.ERROR), opened(f) as s:
        s.sendall(head_of(f, G95, a, len(own)) + own[:20])
        time.sleep(0.3)
        s.close()
        time.sleep(0.7)
        assert f.read(a).status_code == 200
    assert [r for r in caplog.records if r.levelno >= logging.ERROR] == []


def test_g166r2_whatever_is_sent_is_answered_in_the_listeners_own_words_and_kept_by_no_cache(two):
    """W1 what is not HTTP, or asks to become a web socket, gets a fixed refusal that no cache may keep, as every other
    answer does; W2 HEAD, OPTIONS, a method in another case, a doubled or encoded slash and a whole address as the path reach
    no record, send nobody elsewhere and let no other site read; W3 a header a proxy would add changes neither who is
    asked nor what address is said; W4 a fault nobody foresaw is a fixed answer too, kept by no cache."""
    f, G95 = two
    a = f.token("a")
    own = json.dumps(G95.frame("resources/read", uri=OWN)).encode()

    def sent(raw):
        with opened(f) as s:
            s.sendall(raw)
            return answered(s)
    for raw in (b"\x16\x03\x01\x02\x00 not http\r\n\r\n", b"GET /mcp HTTP/9.9\r\n\r\n",                                    # W1
                b"POST /mcp HTTP/1.1\r\nContent-Length: x\r\n\r\n"):
        status, head, _said = sent(raw)
        #  uvicorn has two readers of HTTP and takes the one that is installed. httptools ends a version it does not know; h11,
        #  the only one a release has, hands it on, and the app refuses this GET as it does any other
        refused = (400, 405) if b"HTTP/9.9" in raw else (400,)
        assert status in refused and head.get("cache-control") == "no-store", (raw, status, head)
    up = ("Upgrade: websocket", "Connection: Upgrade", "Sec-WebSocket-Version: 13",
          "Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==")
    status, head, _said = sent(head_of(f, G95, a, 0, "GET", more=up))
    assert status == 405 and head.get("cache-control") == "no-store", (status, head)
    for method, path in (("HEAD", "/mcp"), ("OPTIONS", "/mcp"), ("OPTIONS", "/mcp/token"), ("post", "/mcp"),              # W2
                         ("POST", "//mcp"), ("POST", "/mcp//"), ("POST", "/mcp%2F"), ("POST", "/mcp/%2e%2e/mcp"),
                         ("POST", "/MCP"), ("POST", "/mcp%00"), ("POST", "/mcp;a=b"), ("POST", "http://rebound.example/none"),
                         ("GET", "//rebound.example/mcp/authorize/")):
        status, head, said = sent(head_of(f, G95, a, len(own), method, path) + own)
        assert status in (400, 404, 405) and "location" not in head, (method, path, status, head)
        assert head.get("cache-control") == "no-store" and BUSINESS["a"].encode() not in said, (method, path, head)
        assert not any(h.startswith("access-control") for h in head) and b"rebound" not in said
    proxy = ("X-Forwarded-Host: rebound.example", "X-Forwarded-For: 203.0.113.9", "X-Forwarded-Proto: https",             # W3
             "X-Forwarded-Prefix: /x", "Forwarded: host=rebound.example", "X-Original-URL: /mcp/token",
             "X-HTTP-Method-Override: DELETE")
    status, head, said = sent(head_of(f, G95, a, len(own), more=proxy) + own)
    assert status == 200 and BUSINESS["a"].encode() in said and head["cache-control"] == "no-store"
    status, head, said = sent(head_of(f, G95, "wsmcp_" + "x" * 43, len(own), more=proxy) + own)
    assert status == 401 and "rebound" not in json.dumps(head) and f.access.issuer in head["www-authenticate"]
    from agentic_core.mcp import remote as R

    def fault(_self):
        raise RuntimeError("a made-up fault")
    with pytest.MonkeyPatch.context() as mp:                                                                          # W4
        mp.setattr(R.RemoteAccess, "gate", fault)
        status, head, said = sent(head_of(f, G95, a, len(own)) + own)
    assert status == 500 and head.get("cache-control") == "no-store" and b"made-up fault" not in said


def test_g166r2_nobody_ends_another_persons_waiting_sign_in_or_live_session_by_asking_for_more(two, monkeypatch):
    """E1 the page a person is reading is not ended by a caller, signed in as nobody, who asks for the page again and again; it is
    decided once, and one changed by a letter is refused; E2 with the listener full of others' live sessions the next is told so
    (503, kept by no cache) and theirs all go on."""
    f, _G95 = two
    from agentic_core.mcp import remote as R, remote_auth as RA
    page = f.ask()
    for _ in range(90):
        assert f.ask().status_code == 200
    changed = page.text.replace('name="ask" value="', 'name="ask" value="A', 1)
    assert f.decide(type("P", (), {"text": changed}), "b").status_code == 400
    assert f.decide(page, "b").status_code == 303, "another caller's asking ended this person's sign-in"
    assert f.decide(page, "b").status_code == 400
    held, until = RA.SignIn(f.access.resource, f.access.issuer), time.time() + 60          # two answers sent together: one counts
    one, other = (held._sealed({"client_id": f.client_id, "until": until, "once": n}) for n in "xy")
    assert held.asked(one)["once"] == "x" and [held._decide(one, until), held._decide(one, until)] == [True, False]
    assert held.asked(other)["once"] == "y"
    held.close()                                                                           # and none outlives a closing
    for ask in (one, other):
        with pytest.raises(RA.Refused):
            held.asked(ask)
    monkeypatch.setattr(R, "SESSIONS_KEPT", 2)
    a, b = f.token("a"), f.token("b")
    kept = [f.handshake(a), f.handshake(a)]
    full = f.post(b, {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {
        "protocolVersion": "2025-11-25", "capabilities": {}, "clientInfo": {"name": "g166", "version": "0"}}})
    assert full.status_code == 503 and full.headers["cache-control"] == "no-store"
    assert [f.listed(a, s).status_code for s in kept] == [200, 200]


def test_g166r2_two_listeners_on_one_store_keep_to_their_own_keys(two):
    """T1 a second listener started on another port ends no key of the first's people; T2 neither takes the other's key;
    T3 a grant revoked ends the key at both; T4 a listener started again still ends every key an earlier one left."""
    import httpx
    import uvicorn
    f, G95 = two
    from agentic_core.mcp import grants as G, remote as R, remote_auth as RA
    a = f.token("a")
    held, said = [], []

    def factory(conf):
        held.append(uvicorn.Server(conf))
        held[-1].install_signal_handlers = lambda: None
        return held[-1]

    def start(port):
        del held[:], said[:]
        t = threading.Thread(target=lambda: said.append(R.serve(port=port, server_factory=factory)), daemon=True)
        t.start()
        end = time.monotonic() + 30
        while t.is_alive() and not (held and held[0].started) and time.monotonic() < end:
            time.sleep(0.02)
        return t

    def stop(t):
        if held:
            held[0].should_exit = True
        t.join(30)
        assert not t.is_alive()
    t = None
    for port in random.sample(range(30000, 32000), 20):
        t = start(port)
        if said != [R.REFUSE_BUSY]:
            break
    base = f"http://127.0.0.1:{port}"
    try:
        assert held and held[0].started, said
        assert f.read(a).status_code == 200, "a second listener's start ended the first's key"                         # T1
        with httpx.Client(base_url=base, follow_redirects=False, trust_env=False, timeout=60) as http:
            g = G95.Far(f.M, R.RemoteAccess(base + "/mcp"), http)
            g.client_id = f.client_id
            there = g.token("a")
            assert g.read(there).status_code == 200                                                                    # T2
            assert [g.read(a).status_code, f.read(there).status_code] == [401, 401]
            stays = g.token("b")
            for x in [r["id"] for r in G.read() if r.get("kind") == G.KIND_MCP and r.get("account_id") == "g166-a-id"]:
                G.revoke(x)
            assert [f.read(a).status_code, g.read(there).status_code, g.read(stays).status_code] == [401, 401, 200]    # T3
        stop(t)
        t = start(port)
        assert held and held[0].started, said
        assert RA.check(stays, base + "/mcp")[2] == "revoked"                                                          # T4
    finally:
        stop(t)


def test_g166r2_a_full_listener_refuses_the_next_and_lets_go_of_a_caller_who_says_nothing(two, monkeypatch):
    """F1 past CONNECTIONS_KEPT a connection is refused (503, kept by no cache) and a person already connected goes on; F2 one
    that sends nothing, half a head, or half a second request on a kept connection is ended after HEAD_SECONDS, and then
    there is room again; F3 a request whose head was in time is not ended for its work or its body."""
    f, G95 = two
    from agentic_core.mcp import remote as R
    a = f.token("a")
    own = json.dumps(G95.frame("resources/read", uri=OWN)).encode()
    whole = head_of(f, G95, a, len(own)) + own
    monkeypatch.setattr(R, "HEAD_SECONDS", 3.0, raising=False)
    with opened(f) as mine, opened(f) as silent, opened(f) as half, opened(f) as slow:
        #  G189: both are sent as they are opened. Sent after the four requests below, a busy machine had already ended them
        slow.sendall(whole[:-5])                                                                                      # F3
        half.sendall(whole[:40])                                                                                      # F2
        mine.sendall(whole)
        assert answered(mine)[0] == 200
        #  two, not three: on a slow machine silent and half may have been ended already, and mine and slow alone are full
        monkeypatch.setattr(R, "CONNECTIONS_KEPT", 2, raising=False)                                                  # F1
        with opened(f) as more:
            more.settimeout(20)
            status, head, _said = answered(more)
            assert status == 503 and head["cache-control"] == "no-store" and head["connection"] == "close"
        mine.sendall(whole)
        assert answered(mine)[0] == 200
        mine.sendall(whole[:40])
        for s in (silent, half, mine):
            s.settimeout(20)
            status, head, _said = answered(s)
            assert status == 408 and head["cache-control"] == "no-store" and s.recv(10) == b""
        time.sleep(1)
        slow.sendall(whole[-5:])
        assert answered(slow)[0] == 200
    f.http.close()
    time.sleep(0.5)
    with opened(f) as s:
        s.sendall(whole)
        assert answered(s)[0] == 200
