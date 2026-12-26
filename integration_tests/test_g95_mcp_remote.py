"""G95 (FU-2325, P14.10): remote access to the read-only MCP surface, built and OFF - Streamable HTTP
(agentic_core/mcp/remote.py) behind the platform's own sign-in (remote_auth.py), scoped to one person's own records.

One guard per ACCEPT clause (test_w2911_c1_ to _c3_ for the transport, test_w2916_c4_ to _c6_ for the sign-in), and three more: what the transport holds beside them,
one real exchange over loopback, and the registers. Every person, entity and client is made up (test_g34_federation's
fixture: every store in tmp, no connection possible); the switch, sign-in and the Owner's row are set by monkeypatch
only, in this process, and nothing connects anywhere but 127.0.0.1."""
from __future__ import annotations

import ast
import json
import os
import pathlib
import re
import secrets
import subprocess
import sys
import textwrap
import threading
import time
import urllib.parse

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from integration_tests.test_g34_federation import g34, EA, EB, EZ  # noqa: E402,F401 - the fixture, reused

ORIGIN, BACK = "https://client.example", "https://client.example/back"
ORIGIN2, BACK2 = "https://second.example", "https://second.example/back"
BASE = "http://127.0.0.1:8712"
RESOURCE = BASE + "/mcp"
V, C = "io.modelcontextprotocol/protocolVersion", "io.modelcontextprotocol/clientCapabilities"
MODERN, LEGACY = "2026-07-28", "2025-11-25"
VERIFIER = "g95-made-up-verifier-" + "x" * 40
ALL_PATHS = ("/mcp", "/mcp/authorize", "/mcp/consent", "/mcp/token", "/mcp/revoke",
             "/.well-known/oauth-protected-resource/mcp", "/.well-known/oauth-authorization-server")


class Far:
    """A made-up remote client, and the person at its page."""

    def __init__(self, M, access, http):
        self.M, self.access, self.http = M, access, http
        self.resource = access.resource
        self.client_id = None

    def ask(self, **change):
        from agentic_core.mcp import remote_auth as RA
        q = {"response_type": "code", "client_id": self.client_id, "redirect_uri": BACK, "resource": self.resource,
             "code_challenge": RA.s256(VERIFIER), "code_challenge_method": "S256", "state": "st-1", **change}
        return self.http.get("/mcp/authorize", params={k: v for k, v in q.items() if v is not None})

    def decide(self, page, who="a", origin=None, **change):
        form = {"ask": re.search(r'name="ask" value="([^"]+)"', page.text).group(1),
                "username": self.M["names"][who], "password": self.M["pw"][who], "code": "", "decision": "allow",
                **change}
        return self.http.post("/mcp/consent", data=form, headers={"Origin": origin or self.access.issuer})

    def code(self, who="a", **ask):
        r = self.decide(self.ask(**ask), who)
        assert r.status_code == 303, r.text
        assert r.headers["location"].startswith(ask.get("redirect_uri", BACK) + "?"), r.headers["location"]
        q = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(r.headers["location"]).query))
        assert q["state"] == "st-1" and q["iss"] == self.access.issuer
        return q["code"]

    def exchange(self, code, origin=ORIGIN, **change):
        form = {"grant_type": "authorization_code", "code": code, "redirect_uri": BACK, "client_id": self.client_id,
                "code_verifier": VERIFIER, "resource": self.resource, **change}
        return self.http.post("/mcp/token", data={k: v for k, v in form.items() if v is not None},
                              headers={"Origin": origin})

    def token(self, who="a"):
        r = self.exchange(self.code(who))
        assert r.status_code == 200, r.text
        return r.json()["access_token"]

    def post(self, token, body, origin=ORIGIN, **headers):
        """G166 (FU-3051), CHANGED ON PURPOSE: a 2026-07-28 message carries the method header, and a call or a read the
        name header, as the revision's transport page requires; a test that leaves one out names it as None."""
        if isinstance(body, dict) and V in ((body.get("params") or {}).get("_meta") or {}):
            p = body["params"]
            for k, v in (("Mcp_Method", body.get("method")), ("Mcp_Name", {"tools/call": p.get("name"), "resources/read":
                                                                            p.get("uri")}.get(body.get("method")))):
                headers.setdefault(k, v)
        h = {"Origin": origin, "Authorization": f"Bearer {token}" if token else None, "Content-Type": "application/json",
             **{k.replace("_", "-"): v for k, v in headers.items()}}
        return self.http.post("/mcp", content=body if isinstance(body, (bytes, str)) else json.dumps(body),
                              headers={k: v for k, v in h.items() if v is not None})

    def read(self, token, uri="workstation://person/entities", **kw):
        return self.post(token, frame("resources/read", uri=uri), **{"MCP_Protocol_Version": MODERN, **kw})

    def handshake(self, token):
        r = self.post(token, {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {
            "protocolVersion": LEGACY, "capabilities": {}, "clientInfo": {"name": "g95", "version": "0"}}})
        assert r.status_code == 200 and r.json()["result"]["protocolVersion"] == LEGACY, r.text
        return r.headers["mcp-session-id"]

    def listed(self, token, sid):
        return self.post(token, {"jsonrpc": "2.0", "id": 2, "method": "resources/list"}, Mcp_Session_Id=sid)


def frame(method, rid=7, version=MODERN, **params):
    return {"jsonrpc": "2.0", "id": rid, "method": method, "params": {**params, "_meta": {V: version, C: {}}}}


def body(r):
    """The JSON a read answered."""
    assert r.status_code == 200 and "result" in r.json(), r.text
    return json.loads(r.json()["result"]["contents"][0]["text"])


def person_grant(M, who):
    G = M["G"]
    return G.make("person", 5, M["acct"][who], proof=G.prove_person(M["names"][who], M["pw"][who]))


def signed(mp, rec):
    """G95 landing (W3436), CHANGED ON PURPOSE: since G84 (FU-2924) a listed MCP client is current only while the
    Owner's signature over its admission is kept; the test's throwaway Owner key is pinned for this test only and signs
    it, as the Owner's laptop would (owner_key_helper)."""
    import owner_key_helper
    owner_key_helper.pin(mp)
    owner_key_helper.sign_peer(rec["id"])
    return rec


def on(mp):
    """The three conditions, for this test only."""
    from agentic_core.ai import use_register
    mp.setenv("AUTH_ENABLED", "true")
    mp.setenv("MCP_HTTP", "true")
    mp.setattr(use_register, "mcp_admitted", lambda use_id: use_id == "mcp_remote_host")


@pytest.fixture
def far(g34):
    """Remote access on, in this test only: the made-up people a, b (each holding their own person grant), adm (an
    administrator, with none), one listed client, and the app driven with no socket."""
    from starlette.testclient import TestClient
    from agentic_core.mcp import remote
    M = g34
    on(M["mp"])
    M["core"]._ATTEMPTS.clear()
    M["grants"] = {w: person_grant(M, w) for w in ("a", "b")}
    access = remote.RemoteAccess(RESOURCE)
    with TestClient(access.app(), base_url=BASE, follow_redirects=False) as http:
        f = Far(M, access, http)
        f.client_id = signed(M["mp"], M["PE"].add("Made-up client", "mcp_client", ["MCP"], account=M["acct"]["adm"],
                                                  redirect_uris=[BACK], origins=[ORIGIN]))["id"]
        yield f
    M["core"]._ATTEMPTS.clear()


def token_rows(M):
    return [r for r in M["G"].read() if r.get("kind") == "mcp_token"]


# ═══ clause 1 ════════════════════════════════════════════════════════════════════════════════════════════════════════

def test_w2911_c1_with_the_defaults_no_listener_exists_and_each_condition_alone_refuses_to_start(g34, monkeypatch,
                                                                                                  tmp_path):
    """(1) With the defaults no listener exists in a full test run. The product booted with its defaults, in its own
    process, binds no socket at all (every bind is recorded by an audit hook, which a bind made on purpose shows is not
    blind); serve() makes no server while the switch, sign-in or the Owner's row is short, nor on another address, port
    or resource; only its own command starts it; no file of the tree sets the switch; and conftest's own fixture reads,
    around every test of the suite, that the switch is off and no listener is left."""
    from agentic_core.ai import use_register
    from agentic_core.mcp import __main__ as MM, remote as R
    from agentic_core.sandbox import contain
    #  L1 - the product booted with its defaults
    probe = tmp_path / "boot.py"
    probe.write_text(textwrap.dedent("""
        import asyncio, json, os, sys
        bound = []
        def _socketpair():          # Windows builds socket.socketpair() (asyncio's self-pipe) by a loopback bind
            f = sys._getframe(1)
            while f is not None:
                if f.f_code.co_name in ("socketpair", "_fallback_socketpair") and f.f_code.co_filename.endswith("socket.py"):
                    return True
                f = f.f_back
            return False
        sys.addaudithook(lambda e, a: bound.append(str(a[1])) if e == "socket.bind" and not _socketpair() else None)
        from agentic_core.app_mvp import app
        from agentic_core.mcp import remote
        async def boot():
            async with app.router.lifespan_context(app):
                await asyncio.sleep(1)
        asyncio.run(boot())
        n = list(bound)
        import socket
        s = socket.socket(); s.bind(("127.0.0.1", 0)); s.close()
        print("G95" + json.dumps([n, len(bound) - len(n), remote.LIVE, remote.serve()]))
        sys.stdout.flush(); os._exit(0)
        """), encoding="utf-8")
    env = {k: v for k, v in os.environ.items() if k not in ("MCP_HTTP", "AUTH_ENABLED") and "DATA" not in k}
    env.update(PYTHONPATH=str(ROOT), DATA_DIR=str(tmp_path / "boot"), AI_DISABLE_LOCAL="1", PYTHONIOENCODING="utf-8")
    out = subprocess.run([sys.executable, str(probe)], cwd=str(ROOT), env=env, capture_output=True, text=True,
                         encoding="utf-8", timeout=240)
    line = [x for x in out.stdout.splitlines() if x.startswith("G95")]
    assert line, out.stderr[-2000:]
    assert json.loads(line[0][3:]) == [[], 1, [], R.REFUSE_OFF]
    #  L2 - each condition alone, and no server made
    made = []

    class Server:
        def __init__(self, config):
            made.append(config)

        def run(self, sockets):
            assert R.LIVE == [made[-1].port] and sockets == ports[-1:] and sockets[0].open

    class Port:                                                    # the real one is driven by the loopback test below
        def __init__(self, *at):
            self.at, self.open = at, True
            ports.append(self)

        def close(self):
            self.open = False
    ports = []
    monkeypatch.setattr(R.loopback, "hold", Port)
    start = lambda **k: R.serve(server_factory=Server, **k)                                     # noqa: E731
    assert start() == R.REFUSE_OFF
    for v in ("1", "True", "TRUE", "yes", " true", ""):
        monkeypatch.setenv("MCP_HTTP", v)
        assert start() == R.REFUSE_OFF, v
    monkeypatch.setenv("MCP_HTTP", "true")
    assert start() == R.REFUSE_SIGNIN_OFF
    monkeypatch.setenv("AUTH_ENABLED", "true")
    assert use_register.mcp_admitted("mcp_remote_host") is False and start() == R.REFUSE_ADMISSION
    assert MM.main(["serve-remote"]) == 2                                                      # the command, as it is
    on(monkeypatch)
    monkeypatch.setenv(contain.CONTAINED_MARKER, "1")
    assert start() == R.REFUSE_CONTAINED
    monkeypatch.delenv(contain.CONTAINED_MARKER)
    for h in ("0.0.0.0", "::", "localhost", "127.0.0.2", ""):
        assert start(host=h) == R.REFUSE_HOST, h
    for p in (80, 0, 65536, True):
        assert start(port=p) == R.REFUSE_PORT, p
    assert start(port=9000, main_port=9000) == R.REFUSE_PORT
    for bad in ("http://client.example/mcp", "https://client.example/other", "https://a@client.example/mcp",
                "https://client.example/mcp?x=1", "http://localhost:8712/mcp"):
        assert start(resource=bad) == R.REFUSE_RESOURCE, bad
    assert made == [] and R.LIVE == [] and ports == []
    #  ... and with every one of them met it starts, on loopback, believing no header about who calls
    assert start(resource="https://client.example/mcp") == "mcp remote: stopped"
    assert (made[0].host, made[0].port, made[0].proxy_headers, made[0].access_log) == ("127.0.0.1", 8712, False, False)
    assert [(p.at, p.open) for p in ports] == [(("127.0.0.1", 8712), False)]
    assert R.LIVE == []
    #  L3 - a route that skips the gate is never served
    from starlette.routing import Route
    with pytest.raises(R.Refused, match="gate"):
        R.RemoteAccess(RESOURCE).app([Route("/mcp/open", lambda request: None)])
    #  L4 - only its own command starts it, and nothing in the tree sets the switch
    calls = []
    for f in sorted((ROOT / "agentic_core").rglob("*.py")):
        src = f.read_text(encoding="utf-8", errors="replace")
        if "remote" in src and re.search(r"mcp(?:\.|\s+import\s+[^\n]*)remote\b", src):
            calls.append(f.relative_to(ROOT).as_posix())
    assert calls == ["agentic_core/mcp/__main__.py"], calls
    tracked = subprocess.run(["git", "ls-files", "-z"], cwd=ROOT, capture_output=True, text=True).stdout.split("\0")
    sets = re.compile(r"MCP_HTTP[\"']?\]?\s*[=:]\s*[\"']?true", re.I)
    for rel in tracked:
        if rel.endswith((".py", ".yml", ".yaml", ".sh", ".bat", ".ps1", ".toml", ".env", ".example")) or "Dockerfile" in rel:
            p = ROOT / rel
            if p.is_file() and not rel.startswith("_archive/"):
                assert not sets.search(p.read_text(encoding="utf-8", errors="replace")), rel
    assert sets.search("MCP_HTTP" + "=true") and sets.search('os.environ["MCP_HTTP"]' + ' = "true"')      # not blind
    #  L5 - the fixture that reads it around every test of a full run: driven on a switch left on, and a listener left
    import conftest as CF
    fx = CF._g95_no_test_leaves_remote_access_on
    fx = getattr(fx, "__wrapped__", None) or fx.__pytest_wrapped__.obj
    with pytest.raises(AssertionError, match="switch is on before"):
        next(fx())
    monkeypatch.delenv("MCP_HTTP")
    g = fx()
    next(g)
    R.LIVE.append(8712)
    try:
        with pytest.raises(AssertionError, match="still serving after"):
            next(g)
    finally:
        R.LIVE.clear()


# ═══ clause 2 ════════════════════════════════════════════════════════════════════════════════════════════════════════

@pytest.mark.parametrize("what", ["sign-in", "switch", "decision", "stop"])
def test_w2911_c2_a_condition_that_ends_mid_test_refuses_the_next_request_with_503_and_closes_the_session(far, what):
    """(2) Sign-in turned off mid-test refuses the next request with 503 and closes the session; so does the switch, the
    Owner's decision withdrawn, or the Owner's scoped stop. Closed means closed: with the condition met again the
    session is gone, the token is revoked in the ledger, and a sign-in or a code that was waiting is no use."""
    from agentic_core.ai import use_register
    from agentic_core.interop import stop
    M, mp = far.M, far.M["mp"]
    tok = far.token()
    sid = far.handshake(tok)
    assert far.listed(tok, sid).status_code == 200 and body(far.read(tok))["entities"]
    page, code = far.ask(), far.code("b")
    assert far.access.open_sessions() == 1
    if what == "sign-in":
        mp.setenv("AUTH_ENABLED", "false")
    elif what == "switch":
        mp.setenv("MCP_HTTP", "false")
    elif what == "decision":
        mp.setattr(use_register, "mcp_admitted", lambda use_id: False)
    else:
        held = stop.stop("protocol:MCP", by="the Owner at the terminal")
    r = far.listed(tok, sid)
    assert r.status_code == 503 and "result" not in r.text and "workstation" not in r.text
    assert far.access.open_sessions() == 0
    assert [bool(t["revoked_at"]) for t in token_rows(M)] == [True]
    #  every other door is the same 503, whatever is sent
    for got in (far.read(tok), far.ask(), far.exchange(code), far.http.get(ALL_PATHS[5]), far.http.get(ALL_PATHS[6]),
                far.http.post("/mcp/revoke"), far.http.delete("/mcp"), far.http.post("/mcp/consent")):
        assert got.status_code == 503, got.text
    #  met again: nothing that was open comes back
    on(mp)
    if what == "stop":
        stop.lift(held["stop"]["id"], by="the Owner at the terminal")
    assert far.http.get(ALL_PATHS[5]).status_code == 200
    assert far.listed(tok, sid).status_code == 401 and far.read(tok).status_code == 401
    assert far.decide(page).status_code == 400 and far.exchange(code).json()["error"] == "invalid_grant"
    #  the person signs in again, and the old session's id opens nothing under the new token
    again = far.token()
    assert far.listed(again, sid).status_code == 404 and body(far.read(again))["entities"]


# ═══ clause 3 ════════════════════════════════════════════════════════════════════════════════════════════════════════

def test_w2911_c3_another_audience_a_missing_or_foreign_origin_and_an_expired_token_are_each_refused(far, monkeypatch):
    """(3) A token for another audience, a missing or foreign Origin and an expired token are each refused. The good
    request is answered first each time, so a refusal is the changed part's alone."""
    import datetime
    from starlette.testclient import TestClient
    from agentic_core.mcp import remote
    M, G, core = far.M, far.M["G"], far.M["core"]
    tok = far.token()
    assert body(far.read(tok))["entities"]
    #  another audience: the same token at the same platform's other resource, and the other's here
    other = remote.RemoteAccess("https://other.example/mcp")
    with TestClient(other.app(), base_url="https://other.example", follow_redirects=False) as http:
        there = Far(M, other, http)
        there.client_id = far.client_id
        assert there.read(tok).status_code == 401
        theirs = there.token("a")
        assert body(there.read(theirs))["entities"]
    assert far.read(theirs).status_code == 401 and body(far.read(tok))["entities"]
    assert far.ask(resource="https://other.example/mcp").headers["location"].split("error=")[1].startswith(
        "invalid_target")
    assert "error=invalid_target" in far.ask(resource=None).headers["location"]
    #  the platform's own sign-in token and API key are tokens for another audience too, and a remote one is none there
    users = core._load_users_strict()
    acct = users[M["names"]["a"]]
    chain, jti = core._start_chain(acct)
    core._save_users(users)
    own = core._pair(acct, chain, jti).access_token
    for bad in (own, core.API_KEY_MARK + "x" * 40, tok[:-1] + ("A" if tok[-1] != "A" else "B"), "", None):
        r = far.read(bad)
        assert r.status_code == 401 and r.json()["error"] == "invalid_token", (bad, r.text)
        assert "resource_metadata=" in r.headers["www-authenticate"]
    import asyncio
    from fastapi import HTTPException
    assert asyncio.run(core.get_current_user(own))["user_id"] == acct["user_id"]
    with pytest.raises(HTTPException) as e:
        asyncio.run(core.get_current_user(tok))
    assert e.value.status_code == 401
    #  the token sent in the address is not read
    r = far.http.post("/mcp?access_token=" + tok, json=frame("tools/list"), headers={"Origin": ORIGIN})
    assert r.status_code == 401
    #  the Origin: missing, foreign, null, a lookalike, sent twice, or another listed client's
    signed(monkeypatch, M["PE"].add("Second client", "mcp_client", ["MCP"], account=M["acct"]["adm"],
                                    redirect_uris=[BACK2], origins=[ORIGIN2]))
    for bad in (None, "", "null", "https://foreign.example", ORIGIN + ".foreign.example", ORIGIN + ":444",
                ORIGIN.replace("https", "http"), ORIGIN.upper(), ORIGIN + "/", BASE):
        r = far.read(tok, origin=bad)
        assert r.status_code == 403 and "result" not in r.text, (bad, r.text)
    assert far.read(tok, origin=ORIGIN2).status_code == 401
    twice = [("Origin", ORIGIN), ("Origin", "https://foreign.example"), ("Authorization", f"Bearer {tok}"),
             ("Content-Type", "application/json"), ("MCP-Protocol-Version", MODERN)]
    assert far.http.post("/mcp", content=json.dumps(frame("tools/list")), headers=twice).status_code == 400
    for path in ("/mcp/token", "/mcp/revoke"):
        assert far.http.post(path, data={"token": tok, "client_id": far.client_id}).status_code == 403, path
    page = far.ask()
    assert far.decide(page, origin="https://foreign.example").status_code == 403
    assert far.decide(page, origin=ORIGIN).status_code == 403, "the consent form is this server's own only"
    assert body(far.read(tok))["entities"], "a refused Origin ends nobody's token"
    #  a Host that is not this resource's (a name rebound to loopback)
    assert far.read(tok, Host="rebound.example:8712").status_code == 403
    #  expired: the clock moved past the hour, and the token's session ended with it
    sid = far.handshake(tok)
    real = G._now
    monkeypatch.setattr(G, "_now", lambda: real() + datetime.timedelta(seconds=3590))
    assert body(far.read(tok))["entities"]
    monkeypatch.setattr(G, "_now", lambda: real() + datetime.timedelta(seconds=3600))
    assert far.read(tok).status_code == 401 and far.listed(tok, sid).status_code == 401
    assert far.access.open_sessions() == 0
    #  a token never outlives its grant
    monkeypatch.setattr(G, "_now", lambda: real() + datetime.timedelta(days=5, seconds=-600))
    r = far.exchange(far.code())
    assert r.status_code == 200 and 0 < r.json()["expires_in"] <= 600, r.text


# ═══ clause 4 ════════════════════════════════════════════════════════════════════════════════════════════════════════

def test_w2916_c4_a_replayed_code_a_pkce_a_redirect_mismatch_are_each_refused(far):
    """(4) A replayed code is refused and ends the token issued from it; a PKCE mismatch and a redirect mismatch are
    each refused and spend the code, so the right one afterwards is refused too; so are another client's use of it, a
    late one, and two sent together (one token). At authorize an unlisted redirect address is never redirected to."""
    from agentic_core.mcp import remote_auth as RA
    M = far.M
    gone = lambda r: r.status_code == 400 and r.json()["error"] == "invalid_grant"              # noqa: E731
    #  a replay
    code = far.code()
    tok = far.exchange(code).json()["access_token"]
    assert body(far.read(tok))["entities"]
    assert gone(far.exchange(code))
    assert far.read(tok).status_code == 401, "the token of a code used twice is revoked"
    #  a verifier that is not the challenge's, absent, or the challenge itself; and no plain method
    for v in ("y" * 64, None, "", RA.s256(VERIFIER), "short"):
        code = far.code()
        assert gone(far.exchange(code, code_verifier=v)), v
        assert gone(far.exchange(code)), "a mismatch spends the code"
    for change in ({"code_challenge_method": "plain", "code_challenge": VERIFIER}, {"code_challenge_method": None},
                   {"code_challenge": None}, {"code_challenge": "x"}):
        r = far.ask(**change)
        assert r.status_code == 303 and "error=invalid_request" in r.headers["location"] and "code=" not in \
            r.headers["location"], change
    #  a redirect address that is not the asked one, at the exchange
    for to in (BACK + "/", BACK2, None):
        code = far.code()
        assert gone(far.exchange(code, redirect_uri=to)), to
        assert gone(far.exchange(code))
    #  ... or not the client's listed one, at authorize: answered here, never sent there
    for to in (BACK + "/", BACK + "?x=1", BACK2, BACK.upper(), "https://client.example.foreign.example/back", None):
        r = far.ask(redirect_uri=to)
        assert r.status_code == 400 and "location" not in r.headers and "form" not in r.text, to
    for cid in ("peer-" + "0" * 32, "x", None):
        r = far.ask(client_id=cid)
        assert r.status_code == 400 and "location" not in r.headers, cid
    #  another client's use of the code; a code sixty seconds old
    second = signed(M["mp"], M["PE"].add("Second client", "mcp_client", ["MCP"], account=M["acct"]["adm"],
                                         redirect_uris=[BACK, BACK2], origins=[ORIGIN2]))
    assert gone(far.exchange(far.code(), client_id=second["id"], origin=ORIGIN2))
    code, clock = far.code(), far.access.sign_in.clock
    far.access.sign_in.clock = lambda: clock() + 60
    assert gone(far.exchange(code))
    far.access.sign_in.clock = clock
    #  sent together: one token, and the replay ends it
    code, got = far.code(), []
    before = len(token_rows(M))
    form = [("grant_type", "authorization_code"), ("code", code), ("redirect_uri", BACK), ("client_id", far.client_id),
            ("code_verifier", VERIFIER), ("resource", RESOURCE)]

    def go():
        try:
            got.append(far.access.sign_in.token(form)["access_token"])
        except RA.Refused as r:
            got.append(r.error)
    ts = [threading.Thread(target=go) for _ in range(6)]
    [t.start() for t in ts], [t.join() for t in ts]
    assert got.count("invalid_grant") == 5 and len(token_rows(M)) == before + 1, got
    #  a consent is decided once: the same page sent again gives no second code
    page = far.ask()
    assert far.decide(page).status_code == 303 and far.decide(page).status_code == 400
    r = far.decide(far.ask(), decision="deny", password="")
    assert r.status_code == 303 and "error=access_denied" in r.headers["location"] and "code=" not in r.headers["location"]


def test_w2916_c4_a_revoked_or_erased_accounts_token_and_every_other_ending_is_refused_at_the_next_request(far):
    """(4) A revoked or erased account's token is refused at the next request, and so is a token once its person is
    suspended, changed their password or signed out everywhere, its grant or client is revoked, or it is itself
    revoked; an erasure leaves no account id on the token's record and deletes nothing. A waiting code dies the same."""
    from agentic_core import retention
    M, core, G, PE = far.M, far.M["core"], far.M["G"], far.M["PE"]

    def change(who, fn):
        users = core._load_users_strict()
        fn(users[M["names"][who]])
        core._save_users(users)

    def undo(who):
        def back(u):
            for k in (core.REVOKED, core.SUSPENDED):
                u.pop(k, None)
        change(who, back)
        M["grants"][who] = M["grants"][who] if G.current(M["grants"][who]["id"]) else person_grant(M, who)
    ends = {"revoked": lambda: change("a", lambda u: core.revoke_access(u, "adm")),
            "marked revoked": lambda: change("a", lambda u: u.update({core.REVOKED: {"at": "2026-12-24T00:00:00Z"}})),
            "suspended": lambda: change("a", lambda u: u.update({core.SUSPENDED: True})),
            "password or sign-out everywhere": lambda: change("a", core.end_every_sign_in),
            "grant revoked": lambda: G.revoke(M["grants"]["a"]["id"])}
    for name, end in ends.items():
        tok, code = far.token(), far.code()
        far.handshake(tok)
        assert body(far.read(tok))["entities"], name
        end()
        r = far.read(tok)
        assert r.status_code == 401 and "result" not in r.text, name
        assert far.access.open_sessions() == 0, name
        assert far.exchange(code).json()["error"] == "invalid_grant", name
        undo("a")
        M["acct"]["a"] = G.account_named(M["names"]["a"])
    #  a reviewer's account: only while its access lasts and reaches this area (its person grant says neither)
    for scope, days_ago, good in ((None, 0, True), (["mcp"], 0, True), (["qep"], 0, False), (None, 31, False)):
        change("a", lambda u: u.update({"role": core.REVIEWER_ROLE,
                                        core.REVIEWER_ACCESS: core.reviewer_access_record(by="g95")}))
        tok = far.token()
        change("a", lambda u: u.update({core.REVIEWER_ACCESS: core.reviewer_access_record(
            scope=scope, by="g95", now=time.time() - days_ago * 86400)}))
        assert (far.read(tok).status_code == 200) is good, (scope, days_ago)
        assert (far.decide(far.ask()).status_code == 303) is good, (scope, days_ago)
    change("a", lambda u: (u.update(role="user"), u.pop(core.REVIEWER_ACCESS)))
    core._ATTEMPTS.clear()
    #  the client ends its own token, nobody else's; the answer never says which
    tok = far.token()
    h = {"Origin": ORIGIN}
    for form in ({"token": tok, "client_id": "peer-" + "0" * 32}, {"token": "x", "client_id": far.client_id}):
        assert far.http.post("/mcp/revoke", data=form, headers=h).status_code == 200
        assert body(far.read(tok))["entities"]
    assert far.http.post("/mcp/revoke", data={"token": tok, "client_id": far.client_id}, headers=h).status_code == 200
    assert far.read(tok).status_code == 401
    #  erased: the register's own step, on the one ledger; and the account gone from the users store
    tok = far.token("b")
    uid = M["names"]["b"] + "-id"
    n = len(G.read())
    assert body(far.read(tok))["entities"]
    retention._erase_mcp_grants(M["names"]["b"], {"user_id": uid, "username": M["names"]["b"]})
    assert far.read(tok).status_code == 401
    assert len(G.read()) == n and uid not in G.ledger_path().read_text(encoding="utf-8")
    person_grant(M, "b")
    tok, code = far.token("b"), far.code("b")
    users = core._load_users_strict()
    users.pop(M["names"]["b"])
    core._save_users(users)
    assert far.read(tok).status_code == 401 and far.exchange(code).json()["error"] == "invalid_grant"
    assert far.decide(far.ask(), "b").status_code == 401
    #  the client taken off the Owner's list
    tok, page = far.token(), far.ask()
    PE.revoke(far.client_id)
    assert far.read(tok).status_code == 403 and far.ask().status_code == 400 and far.decide(page).status_code == 400


# ═══ clause 5 ════════════════════════════════════════════════════════════════════════════════════════════════════════

def test_w2916_c5_the_default_apps_route_table_has_no_authorize_consent_token_or_revoke_path(monkeypatch):
    """(5) The default app's route table has none of the remote sign-in's paths, with the switch off and with it on:
    nothing under /mcp, no OAuth or authorize path, no well-known one, and no endpoint of remote.py. The platform's
    other paths whose last word is consent, token or revoke are pinned here by name (its own sign-in, and records a
    person consents to or revokes), so a new one is read by a person. The remote app, read the same way, has them all."""
    from agentic_core.app_mvp import app
    from agentic_core.mcp import remote as R
    from fastapi.testclient import TestClient
    word = re.compile(r"authori[sz]e|oauth(?!2-redirect)|well[-_]known|^/mcp(?:/|$)|/(?:consent|token|revoke)$", re.I)
    pinned = {"/api/v1/avatar/ratifications/{rid}/revoke", "/api/v1/auth/token", "/api/v1/auth/users/{username}/revoke",
              "/api/v1/qep/consent", "/api/v1/support/entity/{vsb_id}/consent",
              "/api/v1/org/{vsb_id}/meetings/{meeting_id}/records/{record_id}/consent",
              "/api/v1/migrations/{mandate_id}/revoke", "/api/v1/access-grants/{grant_id}/consent",
              "/api/v1/access-grants/{grant_id}/revoke",
              #  CHANGED ON PURPOSE (merged round G111, FU-3126, wave 4): the entity's owner revokes its service
              #  identity (an account record, typing the entity's id back); no OAuth token, no remote sign-in
              "/api/v1/org/{vsb_id}/service-identity/revoke"}

    def table():
        paths = [str(getattr(r, "path", "")) for r in app.routes]
        assert len(paths) > 200
        assert not any(str(getattr(getattr(r, "endpoint", None), "__module__", "")).startswith(
            "agentic_core.mcp.remote") for r in app.routes)
        return {p for p in paths if word.search(p)}
    assert table() == pinned
    monkeypatch.setenv("MCP_HTTP", "true")
    assert table() == pinned
    c = TestClient(app)                                    # no lifespan: nothing is started
    for p in ALL_PATHS:
        assert c.post(p).status_code in (404, 405), p
        r = c.get(p)
        assert r.status_code in (404, 405) or ("text/html" in r.headers["content-type"] and "password" not in r.text), p
    monkeypatch.delenv("MCP_HTTP")
    remote = {r.path for r in R.RemoteAccess(RESOURCE).app().routes}
    assert remote == set(ALL_PATHS) and {p for p in remote if word.search(p)} == remote


# ═══ clause 6 ════════════════════════════════════════════════════════════════════════════════════════════════════════

def test_w2916_c6_an_administrator_cannot_grant_another_persons_scope(far, monkeypatch, request):
    """(6) An administrator cannot grant another person's scope: signed in at the consent page with their own password
    they get no code (they hold no grant of their own), whatever else they hold; no field or scope names another
    person; another's name with the administrator's password is refused; with their own grant they read their own
    records only. The second factor an administrator must have is asked for here too."""
    from agentic_core.auth import second_factor as SF
    from agentic_core.mcp import remote_auth as RA
    M, G, core = far.M, far.M["G"], far.M["core"]
    G.make("platform", 5, M["acct"]["adm"])                                # an administrator's own grant, of another scope
    r = far.decide(far.ask(), "adm")
    assert r.status_code == 403 and "location" not in r.headers and "no current grant of its own" in r.text
    #  naming the other person: in the scope, in a field, in the account
    for scope in ("person:" + M["names"]["a"], "person person", "platform", f"entity:{EA}", ""):
        r = far.ask(scope=scope)
        assert r.status_code == 303 and "error=invalid_scope" in r.headers["location"], scope
    for extra in ({"account": M["names"]["a"]}, {"scope": "person"}, {"grant": M["grants"]["a"]["id"]}):
        assert far.decide(far.ask(), "adm", **extra).status_code == 400, extra
    assert far.http.get("/mcp/authorize?" + "&".join(["client_id=" + far.client_id] * 2)).status_code == 400
    assert far.decide(far.ask(), "a", password=M["pw"]["adm"]).status_code == 401
    assert token_rows(M) == []
    #  their own grant: their own records (they own no entity), and every other owner's one unknown answer
    person_grant(M, "adm")
    tok = far.token("adm")
    assert body(far.read(tok))["entities"] == []
    unknown = {"code": -32602, "message": "Unknown resource"}
    for uri in (f"workstation://entity/{EA}/overview", f"workstation://entity/{EB}/cascades",
                "workstation://platform/plan/status", "workstation://entity/vsb-0123456789/overview"):
        assert far.read(tok, uri).json()["error"] == unknown, uri
    assert RA.own_grant(M["acct"]["adm"])["account_id"] == M["names"]["adm"] + "-id"
    assert {t["account_id"] for t in token_rows(M)} == {M["names"]["adm"] + "-id"}
    #  each person's token reads that person's
    a, b = far.token("a"), far.token("b")
    assert [e["vsb_id"] for e in body(far.read(a))["entities"]] == [EA]
    assert sorted(e["vsb_id"] for e in body(far.read(b))["entities"]) == [EB, EZ]
    assert far.read(a, f"workstation://entity/{EB}/overview").json()["error"] == unknown
    #  the second factor: required and absent, refused; enrolled, its code is needed, each code once
    _sf_on = pytest.MonkeyPatch()                     # PR 498: undone before conftest restores the factor (no leak)
    _sf_on.setattr(SF, "REQUIRED_ENFORCED", True)
    request.addfinalizer(_sf_on.undo)
    monkeypatch.setattr(SF, "key_path", lambda: M["tmp"] / "g95_second_factor.key")      # never the worker's own root
    assert far.decide(far.ask(), "adm").status_code == 401
    acct = G.account_named(M["names"]["adm"])
    secret, now = SF.start(acct)["secret"], time.time()
    assert "recovery_codes" in SF.confirm(acct, SF.totp(secret, now - 30), now=now)
    core._ATTEMPTS.clear()
    assert far.decide(far.ask(), "adm").status_code == 401
    assert far.decide(far.ask(), "adm", code="000000").status_code == 401
    good = SF.totp(secret, time.time())
    assert far.decide(far.ask(), "adm", code=good).status_code == 303
    assert far.decide(far.ask(), "adm", code=good).status_code == 401


# ═══ what the transport and the sign-in hold beside the clauses ══════════════════════════════════════════════════════

def test_w2911_the_transport_the_page_and_the_ledger_hold_what_they_say(far, caplog):
    """The surface over HTTP is the stdio server's own (tools, resources, fixed errors); a session is its own token's
    only and ends by DELETE; the headers must be the message's own; sizes, rates, failed sign-ins and tokens are
    bounded; the page runs no script, is framed by nobody and escapes what it shows; and no token, code, password or
    verifier is written, logged or handed to the surface."""
    from agentic_core.mcp import remote as R, server
    M, G, core = far.M, far.M["G"], far.M["core"]
    a, b = far.token("a"), far.token("b")
    v = {"MCP_Protocol_Version": MODERN}
    #  both revisions; no event stream
    r = far.post(a, frame("server/discover"), **v)
    assert r.json()["result"]["supportedVersions"] == [MODERN] and "mcp-session-id" not in r.headers
    assert {x["uri"] for x in far.post(a, frame("resources/list"), **v).json()["result"]["resources"]} >= {
        "workstation://person/entities", "workstation://person/grants"}
    assert far.post(a, frame("sampling/createMessage"), **v).json()["error"]["code"] == -32601
    assert far.http.get("/mcp").status_code == 405
    assert far.post(a, {"jsonrpc": "2.0", "method": "notifications/initialized"}).status_code == 202
    #  the headers are the message's own
    for bad in ({}, {"MCP_Protocol_Version": LEGACY}, {**v, "Mcp_Method": "tools/call"}, {**v, "Mcp_Name": "other"}):
        assert far.post(a, frame("tools/list"), **bad).status_code == 400, bad
    assert far.post(a, frame("tools/list"), **v, Mcp_Method="tools/list").status_code == 200
    assert far.post(a, frame("tools/list", version="2099-01-01"), MCP_Protocol_Version="2099-01-01").json()["error"][
        "code"] == -32022
    #  a session is its token's own
    sid = far.handshake(a)
    assert far.listed(a, sid).status_code == 200
    assert far.listed(b, sid).status_code == 404 and far.listed(a, "x").status_code == 404
    assert far.post(a, {"jsonrpc": "2.0", "id": 2, "method": "resources/list"}).status_code == 400
    h = {"Origin": ORIGIN, "Mcp-Session-Id": sid}
    assert far.http.delete("/mcp", headers={**h, "Authorization": f"Bearer {b}"}).status_code == 404
    assert far.http.delete("/mcp", headers={**h, "Authorization": f"Bearer {a}"}).status_code == 204
    assert far.listed(a, sid).status_code == 404
    kept = [far.handshake(a) for _ in range(R.SESSIONS_PER_TOKEN + 1)]
    assert far.listed(a, kept[0]).status_code == 404 and far.listed(a, kept[-1]).status_code == 200
    #  bounds: a frame that is not one, an over-size one, a wrong type, the rate
    assert far.post(a, b"[]").json()["error"]["code"] == -32600 and far.post(a, b"{").json()["id"] is None
    assert far.post(a, b" " * (R.BODY_CAP + 1)).status_code == 413
    assert far.post(a, b"{}", Content_Type="text/plain").status_code == 415
    codes = [far.post(b, frame("tools/list"), **v).status_code for _ in range(R.RATE_PER_MINUTE + 1)]
    assert codes[0] == 200 and codes[-1] == 429 and set(codes) == {200, 429}
    #  no other site is told it may read an answer
    r = far.post(a, frame("tools/list"), **v)
    assert not any(k.lower().startswith("access-control") for k in r.headers) and r.headers["cache-control"] == "no-store"
    #  the page
    label = M["PE"].rows()[0]["label"]
    M["PE"]._mutate(far.client_id, lambda rec: rec.update(label="<script>x</script>"))
    page = far.ask()
    csp = page.headers["content-security-policy"]
    assert "default-src 'none'" in csp and "frame-ancestors 'none'" in csp and f"form-action 'self' {ORIGIN}" in csp
    assert page.headers["referrer-policy"] == "same-origin" and page.headers["x-frame-options"] == "DENY"
    assert "<script" not in page.text and "&lt;script&gt;" in page.text and page.headers["cache-control"] == "no-store"
    M["PE"]._mutate(far.client_id, lambda rec: rec.update(label=label))
    #  failed sign-ins: one text, counted with the platform's own sign-in, then refused before the password is read
    core._ATTEMPTS.clear()
    texts = [far.decide(page, "a", password="wrong"), far.decide(page, "a", username="nobody", password="wrong")]
    said = [re.search(r'role="alert">([^<]+)', t.text).group(1) for t in texts]
    assert said[0] == said[1] and [t.status_code for t in texts] == [401, 401]
    for _ in range(core.SIGNIN_FAILS_PER_NAME - 1):
        far.decide(page, "a", password="wrong")
    r = far.decide(page, "a")
    assert r.status_code == 429 and int(r.headers["retry-after"]) > 0
    assert core._attempt_wait("signin:name:" + M["names"]["a"].casefold(), core.SIGNIN_FAILS_PER_NAME) > 0
    core._ATTEMPTS.clear()
    #  a person holds at most five tokens: the oldest ends
    first = far.token("a")
    for _ in range(5):
        last = far.token("a")
    assert far.read(first).status_code == 401 and body(far.read(last))["entities"]
    assert sum(1 for t in token_rows(M) if G.state_word(t) == "current" and t["account_id"].startswith(
        M["names"]["a"])) == 5
    #  nothing secret is kept: every file under the data root, and the log
    code = far.code("a")
    secret = [a, b, last, code, M["pw"]["a"], VERIFIER]
    for f in (M["tmp"] / "data").rglob("*"):
        if f.is_file():
            text = f.read_bytes()
            assert not any(s.encode() in text for s in secret), f
    assert not any(s in caplog.text for s in secret)
    held = []
    real = server.PlatformSurface
    M["mp"].setattr(server, "PlatformSurface", lambda grant: held.append(grant) or real(grant))
    assert body(far.read(far.token("b")))["entities"]
    assert len(held) == 1 and held[0]["kind"] == "mcp_grant" and "token" not in json.dumps(held[0])
    #  ... and nothing here can pass one on: neither file imports a way out
    for name in ("remote.py", "remote_auth.py"):
        tree = ast.parse((ROOT / "agentic_core/mcp" / name).read_text(encoding="utf-8"))
        mods = {(a.name if isinstance(n, ast.Import) else (n.module or "")).split(".")[0]
                for n in ast.walk(tree) if isinstance(n, (ast.Import, ast.ImportFrom)) for a in n.names}
        assert not mods & {"httpx", "requests", "socket", "http", "aiohttp", "subprocess", "logging"}, (name, mods)
    #  ... the port is taken by loopback.py, which is handed an address and a number, imports nothing else of the platform
    #  and connects to nothing
    tree = ast.parse((ROOT / "agentic_core/sandbox/loopback.py").read_text(encoding="utf-8"))
    assert {a.name if isinstance(n, ast.Import) else n.module for n in ast.walk(tree)
            if isinstance(n, (ast.Import, ast.ImportFrom)) for a in n.names} == {"__future__", "os", "socket", "typing"}
    assert [[a.arg for a in n.args.args] for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)] == [["host", "port"]]
    assert not {n.attr for n in ast.walk(tree) if isinstance(n, ast.Attribute)} & {
        "connect", "connect_ex", "create_connection", "send", "sendall", "sendto"}
    assert all(R.loopback.hold(h, 8712) is None for h in ("0.0.0.0", "::", "", "localhost"))
    #  a form is read whole or refused: a field with no =, an empty field, bytes that are not UTF-8, and a 17th field
    def fields(q):
        from starlette.requests import Request
        return R.Asked(Request({"type": "http", "method": "POST", "path": "/token", "headers": [], "query_string": b""}),
                       q).pairs()
    assert fields(b"") == [] and fields(b"a=1&b=&c=%2B+%C3%A9") == [("a", "1"), ("b", ""), ("c", "+ \u00e9")]
    assert len(fields(b"&".join([b"a=1"] * 16))) == 16
    for bad in (b"a", b"a=1&b", b"a=1&&b=2", b"a=1&", b"a=%ff", b"a=\xff", b"&".join([b"a=1"] * 17)):
        with pytest.raises(R.remote_auth.Refused):
            fields(bad)
    assert M["spy"] == []


def test_w2916_a_client_is_listed_with_exact_addresses_and_only_a_remote_client_has_them(g34):
    """The Owner's one list takes an exact https address, or http on a loopback literal, and nothing looser; a protocol
    peer takes neither; a remote client listed without them (as before this round) gets no page and no token."""
    from agentic_core.mcp import remote, remote_auth as RA
    PE = g34["PE"]
    for bad in ("http://client.example/back", "https://client.example/*", "https://client.example/back?x=1",
                "https://client.example/back#f", "https://u@client.example/back", "http://localhost:9/back",
                "https://client.example", "javascript:x", "https://client.example/ back"):
        with pytest.raises(PE.Refused):
            PE.add("Client", "mcp_client", ["MCP"], redirect_uris=[bad], origins=[ORIGIN])
    for bad in ("*", "null", "https://*.client.example", ORIGIN + "/", "http://client.example", "http://localhost:9"):
        with pytest.raises(PE.Refused):
            PE.add("Client", "mcp_client", ["MCP"], redirect_uris=[BACK], origins=[bad])
    with pytest.raises(PE.Refused):
        PE.add("Peer", "protocol_peer", ["A2A"], redirect_uris=[BACK])
    ok = PE.add("Loopback", "mcp_client", ["MCP"], redirect_uris="http://127.0.0.1:9100/back",
                origins="http://[::1]:9100")
    assert (ok["redirect_uris"], ok["origins"]) == (["http://127.0.0.1:9100/back"], ["http://[::1]:9100"])
    bare = PE.add("Bare", "mcp_client", ["MCP"])
    assert "redirect_uris" not in bare
    s = RA.SignIn(RESOURCE, BASE)
    with pytest.raises(RA.Refused, match="not on the Owner's list"):
        s.authorize([("client_id", bare["id"]), ("redirect_uri", BACK)])
    assert remote.default_resource("::1", 8712) == "http://[::1]:8712/mcp"


# ═══ one real exchange over loopback ═════════════════════════════════════════════════════════════════════════════════

def test_w2911_one_exchange_over_a_real_loopback_socket_and_the_listener_ends(tmp_path, monkeypatch):
    """serve() itself, on a real 127.0.0.1 socket in this process: the metadata, the sign-in, a session and a read;
    a second start on the same port is refused and touches no token; sign-in turned off gives 503 on the open connection
    and the session closes; the server stops and nothing listens. serve() takes the port itself and nothing is sent
    before it serves there (FU-1802); a port that is taken is refused, and the next is tried."""
    import random
    import socket
    import httpx
    import uvicorn
    from agentic_core import config
    from agentic_core.auth import core
    from agentic_core.economy import living_vsbs  # noqa: F401 - bound to the worker's own root before it moves
    from agentic_core.interop import peers as PE
    from agentic_core.mcp import grants as G, remote as R, remote_auth as RA
    (tmp_path / "data").mkdir()
    monkeypatch.setitem(config.settings.__dict__, "data_dir", str(tmp_path / "data"))
    monkeypatch.setattr(core, "_USER_STORE", tmp_path / "g95_users.json")
    pw = "g95 made-up password " + secrets.token_hex(4)
    core._USER_STORE.write_text(json.dumps({n: {
        "user_id": f"{n}-id", "username": n, "role": role, "hashed_password": core._pwd_ctx.hash(pw),
        "created_at": "2026-12-01T00:00:00Z", "api_keys": []} for n, role in (("g95-a", "user"), ("admin", "admin"))}),
        encoding="utf-8")
    on(monkeypatch)
    G.make("person", 1, G.account_named("g95-a"), proof=G.prove_person("g95-a", pw))
    cid = signed(monkeypatch, PE.add("Made-up client", "mcp_client", ["MCP"], account=G.account_named("admin"),
                                     redirect_uris=[BACK], origins=[ORIGIN]))["id"]
    grant = next(g for g in G.read() if g["kind"] == "mcp_grant")
    held = []

    def factory(conf):
        held.append(uvicorn.Server(conf))
        held[0].install_signal_handlers = lambda: None
        return held[0]
    said = []
    for here in random.sample(range(20000, 30000), 20):          # below the range a system gives outgoing connections
        said.clear()
        #  a token left by a listener that is gone (sign-in may have been off and on since): none outlives its listener
        left = RA.issue(cid, grant, G.account_named("g95-a"), f"http://127.0.0.1:{here}/mcp")[0]
        assert RA.check(left, f"http://127.0.0.1:{here}/mcp")[2] is None
        t = threading.Thread(target=lambda: said.append(R.serve(port=here, server_factory=factory)), daemon=True)
        t.start()
        end = time.monotonic() + 30
        while t.is_alive() and not (held and held[0].started) and time.monotonic() < end:
            time.sleep(0.02)
        if said != [R.REFUSE_BUSY]:
            break
    port = here
    try:
        assert held and held[0].started and R.LIVE == [port], said
        base = f"http://127.0.0.1:{port}"
        with httpx.Client(base_url=base, follow_redirects=False, trust_env=False, timeout=60) as http:
            meta = http.get(ALL_PATHS[5]).json()
            assert meta["resource"] == base + "/mcp" and meta["authorization_servers"] == [base]
            assert http.get(ALL_PATHS[6]).json()["code_challenge_methods_supported"] == ["S256"]
            access = R.RemoteAccess(base + "/mcp")                      # its addresses only; the server has its own
            f = Far({"names": {"a": "g95-a"}, "pw": {"a": pw}}, access, http)
            f.client_id = cid
            assert f.read(left).status_code == 401
            tok = f.token()
            sid = f.handshake(tok)
            assert R.serve(port=port, server_factory=factory) == R.REFUSE_BUSY and len(held) == 1 and R.LIVE == [port]
            assert f.listed(tok, sid).status_code == 200 and body(f.read(tok))["entities"] == []
            monkeypatch.setenv("AUTH_ENABLED", "false")
            assert f.listed(tok, sid).status_code == 503
            monkeypatch.setenv("AUTH_ENABLED", "true")
            assert f.listed(tok, sid).status_code == 401
    finally:
        if held:
            held[0].should_exit = True
        t.join(30)
    assert said == ["mcp remote: stopped"] and R.LIVE == []
    with socket.socket() as s:
        assert s.connect_ex(("127.0.0.1", port)) != 0, "nothing listens once it has stopped"


# ═══ the registers ═══════════════════════════════════════════════════════════════════════════════════════════════════

def test_w2911_the_registers_carry_the_switch_the_held_row_the_token_kind_and_the_attacks():
    """MCP_HTTP is a protected setting and one of the switches no contained process receives; mcp_remote_host is held,
    admission false, carrying the two non-personal classes only; the token is a kind of the one ledger; the attacks are
    rows of the one census, each cited by the threat model; the row stays open for its landing."""
    from agentic_core.interop import centre
    from agentic_core.mcp import grants, remote_auth
    from agentic_core.sandbox import contain
    doc = lambda n: json.loads((ROOT / "docs" / n).read_text(encoding="utf-8"))                  # noqa: E731
    assert "MCP_HTTP" in contain.SWITCHES and contain.forbidden_name("MCP_HTTP") and "MCP_HTTP" in centre.SWITCHES["MCP"]
    assert "MCP_HTTP" in {s["name"] for s in doc("PROTECTED_PATHS.json")["settings"]}
    row = next(r for r in doc("PERMITTED_USE.json")["rows"] if r["id"] == "mcp_remote_host")
    assert (row["type"], row["status"], row["admission"], row["carries"]) == (
        "MCP host over the network", "held", False, ["platform_metadata", "entity_metadata"]) and \
        "admission_decision" not in row
    assert grants.KIND_TOKEN == remote_auth.KIND and grants.KIND_TOKEN in grants.KINDS
    rows = {r["id"]: r for r in doc("ATTACK_CENSUS.json")["partitions"]["MCP_ATTACKS"]["rows"]}
    mine = {i for i, r in rows.items() if r["driven_by"] in ("test_w2911_", "test_w2916_")}
    assert len(mine) >= 8
    b = next(b for b in doc("THREAT_MODEL.json")["boundaries"] if b["id"] == "mcp-client-server")
    assert mine <= set(b["attack_census"]["legs"]) and {"test_w2911_", "test_w2916_"} <= set(b["guards"])
    fu = next(r for r in doc("FOLLOWUPS.json")["items"] if r["id"] == "FU-2325")
    #  CHANGED ON PURPOSE (G95's landing): the row closed under the round id it was given, W3436
    assert fu["status"] == "done" and fu["closed_by"] == "W3436" and "BUILT (G95" in fu["note"]
    plan = (ROOT / "docs/FABLE_DELIVERY_PROMPT.md").read_text(encoding="utf-8")
    block = plan.split("\n P14.10 REMOTE ACCESS BUILT AND OFF", 1)[1].split("\n P14.11 ", 1)[0]
    assert "BUILT (G95" in block
