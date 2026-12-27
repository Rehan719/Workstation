"""G166 review 1 (security and isolation): remote access driven over a real loopback socket with sign-in on, by two
made-up people who own a business each, and the protocol lab's listener when what started it is killed."""
from __future__ import annotations

import http.client
import json
import os
import pathlib
import signal
import subprocess
import sys
import textwrap
import time

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
for _p in (str(ROOT), str(ROOT / "integration_tests"), str(ROOT / "scripts")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from test_g166_open_rows import _listening  # noqa: E402

BUSINESS = {"a": "vsb-a1a1a1a1a1", "b": "vsb-b1b1b1b1b1"}


@pytest.fixture
def two(tmp_path, monkeypatch):
    """The listener, two people signed in, and a business of each one's own."""
    with _listening(tmp_path, monkeypatch) as (f, G95):
        folder = tmp_path / "data" / "vsb_entities"
        folder.mkdir()
        for who, vid in BUSINESS.items():
            (folder / f"{vid}.json").write_text(json.dumps({
                "vsb_id": vid, "name": f"Made-up business of {who}", "stage": "launch", "status": "operating",
                "created_at": "2026-12-01T00:00:00Z", "owner_id": f"g166-{who}", "owner_account_id": f"g166-{who}-id"}),
                encoding="utf-8")
        yield f, G95


def raw(f, method, path, headers, body=b""):
    """One request written by hand, so a header can be sent twice: (status, {header: value}, body)."""
    host, port = f.access.netloc.split(":")
    c = http.client.HTTPConnection(host, int(port), timeout=30)
    try:
        c.putrequest(method, path, skip_host=True, skip_accept_encoding=True)
        for k, v in headers:
            c.putheader(k, v)
        c.putheader("Content-Length", str(len(body)))
        c.endheaders(body)
        r = c.getresponse()
        return r.status, {k.lower(): v for k, v in r.getheaders()}, r.read()
    finally:
        c.close()


def test_g166r1_each_person_reads_their_own_business_and_a_stateless_request_gains_nothing(two):
    """I1 each person's reads name their own business and never the other's; the other's id, in a session or without one,
    is the one unknown answer, the same bytes as an id that names nothing; I2 another's session id beside a stateless
    request changes nothing, opens nothing and does not end or keep that session; DELETE of it is the 404 a made-up id
    gets; I3 a stateless request is refused whatever a session's is: no key, an ended key, a password changed, a grant
    revoked; I4 every answer that holds a record says private, and no answer is one a cache may keep."""
    f, G95 = two
    from agentic_core.auth import core
    from agentic_core.mcp import grants as G
    k = {w: f.token(w) for w in "ab"}
    sid = {w: f.handshake(k[w]) for w in "ab"}
    answers = []

    def both(who, uri):
        less = f.read(k[who], uri)
        held = f.post(k[who], {"jsonrpc": "2.0", "id": 7, "method": "resources/read", "params": {"uri": uri}},
                      Mcp_Session_Id=sid[who])
        answers.extend([less, held])
        return less, held
    for me, other in (("a", "b"), ("b", "a")):                                                                    # I1
        for r in both(me, "workstation://person/entities") + both(me, "workstation://person/grants") + both(
                me, f"workstation://entity/{BUSINESS[me]}/overview"):
            assert r.status_code == 200 and "result" in r.json() and BUSINESS[other] not in r.text
            assert f"g166-{other}" not in r.text and f"of {other}" not in r.text
        for part in ("overview", "cascades"):
            theirs = both(me, f"workstation://entity/{BUSINESS[other]}/{part}")
            nobody = both(me, f"workstation://entity/vsb-0000000000/{part}")
            assert [r.content for r in theirs] == [r.content for r in nobody] and "error" in theirs[0].json()
            assert [r.status_code for r in theirs] == [r.status_code for r in nobody]
    beside = f.read(k["b"], Mcp_Session_Id=sid["a"])                                                              # I2
    assert BUSINESS["b"] in beside.text and BUSINESS["a"] not in beside.text and "mcp-session-id" not in beside.headers
    gone = [f.http.delete("/mcp", headers={"Origin": G95.ORIGIN, "Authorization": f"Bearer {k['b']}",
                                           "Mcp-Session-Id": s}) for s in (sid["a"], "x" * 43)]
    assert [g.status_code for g in gone] == [404, 404] and gone[0].content == gone[1].content
    assert f.listed(k["a"], sid["a"]).status_code == 200
    for r in answers + [f.post(k["a"], G95.frame(m), MCP_Protocol_Version=G95.MODERN) for m in (                  # I4
            "tools/list", "resources/list")]:
        said = (r.json().get("result") or {}).get("cacheScope")
        assert said in (None, "private") and r.headers["cache-control"] == "no-store", r.text
    assert f.read(k["a"]).json()["result"]["cacheScope"] == "private"
    assert G.revoke(next(g["id"] for g in G.read() if g.get("kind") == G.KIND_MCP                                 # I3
                         and g.get("account_id") == "g166-a-id"))
    _signed_out_everywhere(core, "g166-b")
    for w in "ab":
        for r in (f.read(k[w]), f.read(k[w], Mcp_Session_Id=sid[w]), f.listed(k[w], sid[w])):
            assert r.status_code == 401 and BUSINESS[w] not in r.text, (w, r.text)
    assert f.read(None).status_code == 401 and f.read("wsmcp_" + "x" * 43).status_code == 401


def _signed_out_everywhere(core, name):
    users = json.loads(core._USER_STORE.read_text(encoding="utf-8"))
    users[name][core.TOKEN_GEN] = 1
    core._USER_STORE.write_text(json.dumps(users), encoding="utf-8")


def test_g166r1_no_answer_at_any_path_repeats_a_host_or_may_be_kept_by_a_cache(two):
    """N1 a path the listener does not have, a method it does not take and a path with a slash too many are refused in its
    own words: never kept by a cache, and never a redirect to the address the request's Host claims; N2 a header sent
    twice, a name in more than one line and a message that is hostile in shape each get a fixed refusal."""
    f, G95 = two
    evil = [("Host", "rebound.example")]
    for method, path in (("POST", "/mcp/"), ("GET", "/mcp/"), ("GET", "/mcp/authorize/"), ("GET", "/mcp"), ("PUT", "/mcp"),
                         ("GET", "/mcp/token"), ("GET", "/none"), ("GET", "/"), ("OPTIONS", "/mcp"), ("DELETE", "/mcp/token")):
        status, head, said = raw(f, method, path, evil)                                                           # N1
        assert status in (403, 404, 405) and "location" not in head, (method, path, status, head)
        assert head.get("cache-control") == "no-store" and b"rebound" not in said, (method, path, head)
        assert not any(h.startswith("access-control") for h in head)
    key = f.token("a")
    base = [("Host", f.access.netloc), ("Origin", G95.ORIGIN), ("Authorization", f"Bearer {key}"),
            ("Content-Type", "application/json")]
    own = json.dumps(G95.frame("resources/read", uri="workstation://person/entities")).encode()
    good = [("MCP-Protocol-Version", G95.MODERN), ("Mcp-Method", "resources/read"),
            ("Mcp-Name", "workstation://person/entities")]
    assert raw(f, "POST", "/mcp", base + good, own)[0] == 200
    for h, code in ((good[0], -32020), (good[1], -32020), (good[2], -32020)):                                     # N2
        status, _h, said = raw(f, "POST", "/mcp", base + good + [h], own)
        assert status == 400 and json.loads(said)["error"]["code"] == code, h
    for h in base:
        status, _h, said = raw(f, "POST", "/mcp", base + good + [h], own)
        assert status == 400 and BUSINESS["a"].encode() not in said, h
    for body in (b"[" + own + b"]", b"[" * 5000 + b"]" * 5000, b"\xff\xfe", b"null", b'{"a":1,"a":2}',
                 own.replace(b'"2.0"', b'"2.0", "jsonrpc": "2.0"')):
        status, _h, said = raw(f, "POST", "/mcp", base + good, body)
        assert status == 400 and BUSINESS["a"].encode() not in said, body[:40]


def test_g166r1_a_surface_that_does_not_say_is_private():
    """Every answer of a surface that says nothing of who may keep it is private; only the reference surface's fixed text
    says public, by its own word. Over stdio and HTTP alike: both answer through this dispatcher."""
    from agentic_core.mcp import dispatch as D, server, wire
    assert server.PlatformSurface.CACHE_SCOPE == "private"

    class Bare:
        tools, resources, read = (getattr(D.ReferenceSurface, n) for n in ("tools", "resources", "read"))
        TOOL, RESOURCE, TEXT = D.ReferenceSurface.TOOL, D.ReferenceSurface.RESOURCE, D.ReferenceSurface.TEXT
    meta = {D.META_VERSION: D.MODERN, D.META_CAPABILITIES: {}}
    for surface, want in ((Bare(), "private"), (D.ReferenceSurface(), "public")):
        for m, p in (("tools/list", {}), ("resources/list", {}), ("resources/read", {"uri": D.ReferenceSurface.RESOURCE["uri"]})):
            got = D.Dispatcher(surface).handle(wire.Frame("request", 1, m, {**p, "_meta": meta}), lambda: False)
            assert got["result"]["cacheScope"] == want, (surface, m)


def test_g166r1_one_persons_ended_sessions_never_keep_another_out(two):
    """The listener holds SESSIONS_KEPT sessions. A person who signs in again and again leaves behind sessions whose keys
    are ended (the oldest key past TOKENS_PER_PERSON is revoked); when the room is needed those go first, so another
    person is not refused for them. A session whose key still stands is never taken for another's."""
    f, _G95 = two
    from agentic_core.mcp import remote_auth as RA
    with pytest.MonkeyPatch.context() as mp:
        from agentic_core.mcp import remote as R
        mp.setattr(R, "SESSIONS_KEPT", 6)
        mp.setattr(RA, "TOKENS_PER_PERSON", 1)
        for _ in range(2):
            key = f.token("a")
            kept = [f.handshake(key) for _ in range(3)]
        theirs = f.token("b")
        sid = f.handshake(theirs)
        assert f.listed(theirs, sid).status_code == 200
        assert [f.listed(key, s).status_code for s in kept] == [200, 200, 200]


@pytest.mark.skipif(os.name == "nt", reason="the lab's child runs on POSIX only (it says so: NotRun)")
@pytest.mark.parametrize("how", ["SIGKILL", "SIGINT"])            # by name: Windows has no SIGKILL, and this file is read there
def test_g166r1_the_labs_listener_ends_with_what_started_it(tmp_path, how):
    """A run of the lab's listener killed while it is timed leaves no process and no port behind: its child sees the one
    that started it is gone and ends by itself. While it stands it listens on 127.0.0.1 and nowhere else."""
    (tmp_path / "arm/data").mkdir(parents=True)
    code = textwrap.dedent(f"""
        import pathlib, sys
        sys.path.insert(0, {str(ROOT)!r})
        from agentic_core.lab import drives
        drives._LISTENER_CHILD = drives._LISTENER_CHILD.replace("out = protocol_lab.measure(", "time.sleep(120)\\nout = protocol_lab.measure(")
        assert "time.sleep(120)" in drives._LISTENER_CHILD
        box = pathlib.Path({str(tmp_path / 'arm')!r})
        drives.protocol_lab({{"root": box, "code": pathlib.Path({str(ROOT)!r}), "data": box / "data",
                             "setting": "path=mcp_listener"}}, "e6" * 16, 0)
        """)
    env = {**os.environ, "DATA_DIR": str(tmp_path / "d"), "WORKSTATION_DATA_DIR": str(tmp_path / "d"), "AI_DISABLE_LOCAL": "1"}
    p = subprocess.Popen([sys.executable, "-c", code], env=env, cwd=str(ROOT), stderr=subprocess.DEVNULL)
    child = None
    try:
        end = time.monotonic() + 150
        while time.monotonic() < end and p.poll() is None and not (child and _ports(child)):
            child = child or _child_of(p.pid)
            time.sleep(0.1)
        held = _ports(child)
        assert held and {h for h, _ in held} == {"127.0.0.1"}
        stands = _sockets(held[0][1])
        assert stands
        time.sleep(1)
        p.send_signal(getattr(signal, how))
        p.wait(30)
        end = time.monotonic() + 15
        while time.monotonic() < end and (_alive(child) or stands & _sockets(held[0][1])):
            time.sleep(0.1)
        assert not _alive(child), "the listener outlived what started it"
        #  review 2: the very socket is gone, read by its inode; a connect() told nothing, since on a busy machine another
        #  process is given the freed port at once (seen on 2026-12-26)
        assert not stands & _sockets(held[0][1]), "the port is still held by the socket that was opened on it"
    finally:
        for pid in (p.pid, child):
            if pid and _alive(pid):
                os.kill(pid, signal.SIGKILL)
        p.wait(30)


def _stat(pid):
    try:
        return pathlib.Path(f"/proc/{pid}/stat").read_text(encoding="utf-8").rsplit(")", 1)[1].split()
    except OSError:
        return None


def _alive(pid):
    """Whether any thread of it still runs. G189: a process reads Z as soon as its FIRST thread has ended; another may run on
    for a moment, and its files, a port among them, are let go only when the last one ends (measured, on a busy machine)."""
    try:
        each = [_stat(f"{pid}/task/{t.name}") for t in pathlib.Path(f"/proc/{pid}/task").iterdir()]
    except OSError:
        return False
    return any(s and s[0] not in "ZX" for s in each)


def _child_of(pid):
    for d in pathlib.Path("/proc").iterdir():
        s = _stat(d.name) if d.name.isdigit() else None
        if s and s[1] == str(pid):
            try:
                if b"child.py" in (d / "cmdline").read_bytes():
                    return int(d.name)
            except OSError:
                pass
    return None


def _sockets(port):
    """The inodes of the sockets listening on PORT now, whoever's they are."""
    rows = [r.split() for r in pathlib.Path("/proc/net/tcp").read_text(encoding="utf-8").splitlines()[1:]]
    return {r[9] for r in rows if r[3] == "0A" and int(r[1].split(":")[1], 16) == port}


def _ports(pid):
    """The addresses a process listens on: [(host, port)]."""
    try:
        mine = set()
        for x in pathlib.Path(f"/proc/{pid}/fd").iterdir():
            try:                                        # a file it closed while this was read says nothing of its ports
                mine.add(os.readlink(x))
            except FileNotFoundError:
                pass
        rows = [r.split() for r in pathlib.Path(f"/proc/{pid}/net/tcp").read_text(encoding="utf-8").splitlines()[1:]]
        six = pathlib.Path(f"/proc/{pid}/net/tcp6")
        if six.exists():
            assert not [r for r in six.read_text(encoding="utf-8").splitlines()[1:]
                        if r.split()[3] == "0A" and f"socket:[{r.split()[9]}]" in mine]
    except OSError:
        return []
    return [(".".join(str(int(r[1][i:i + 2], 16)) for i in (6, 4, 2, 0)), int(r[1].split(":")[1], 16))
            for r in rows if r[3] == "0A" and f"socket:[{r[9]}]" in mine]
