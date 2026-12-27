"""W-OUT (FU-3360): NO TEST, AND NO BROWSER CHECK, CONNECTS OUTWARD.

A suite run was seen in a proxy log asking the Qur'an text provider four times, and the browser smoke and appearance
checks failed because the backend they started asked the same provider and answered 503. The fix is in the test harness
only; the product's provider call is unchanged.

L1 conftest refuses ANY socket this process opens to another machine, through any library (socket.socket.connect,
   connect_ex, sendto), as ConnectionRefusedError, records it, and fails the test that tried at its teardown even when
   the code under test swallowed the error.
L2 a proxy is a way out though it listens here: the environment's proxies point at a closed loopback port for the
   session, a child process inherits that, and a connect to a proxy address is refused like another machine's.
L3 this machine stays reachable: a loopback connect, socket.socketpair (Windows asyncio's self-pipe) and a Unix socket.
L4 a non-httpx client (urllib, which follows the environment's proxy) asking the provider reaches nothing and is
   recorded; the provider's own callers still take their source-down path.
L5 the browser smoke and the appearance checks answer every Qur'an text route a page asks from the app's own captured
   answers (placeholder words, no Qur'an text), each page's text request is covered, and nothing composed is served.
"""
from __future__ import annotations

import json
import os
import pathlib
import re
import shutil
import socket
import subprocess
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
PROVIDER = ("api.alquran" + ".cloud", 443)


def _cf(request):
    for p in request.config.pluginmanager.get_plugins():
        if hasattr(p, "SUITE_REFUSED_SOCKETS"):
            return p
    raise AssertionError("conftest's socket guard is not loaded")


def _take_mine(cf, request, since):
    """Read, then remove, this test's own refusals: the teardown guard must not fail the test that provoked them."""
    mine = [a for t, a in cf.SUITE_REFUSED_SOCKETS[since:] if t == request.node.nodeid]
    verdict = cf.socket_refusal_verdict(request.node.nodeid, since)
    del cf.SUITE_REFUSED_SOCKETS[since:]
    return mine, verdict


def test_wout_l1_a_socket_to_another_machine_is_refused_recorded_and_fails_the_test(request):
    cf = _cf(request)
    since = len(cf.SUITE_REFUSED_SOCKETS)
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        with pytest.raises(ConnectionRefusedError, match="opens no socket to another machine"):
            s.connect(PROVIDER)
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        with pytest.raises(ConnectionRefusedError):
            s.connect_ex(PROVIDER)
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        with pytest.raises(ConnectionRefusedError):
            s.sendto(b"x", PROVIDER)
    #  swallowed by the code under test, and still failed at teardown: the record names the test and the address
    try:
        socket.create_connection(PROVIDER, timeout=1)             # its name lookup is the attempt refused
    except OSError:
        pass
    mine, verdict = _take_mine(cf, request, since)
    assert len(mine) == 4 and all("alquran" in a for a in mine), mine
    assert verdict and "tried to open a socket to another machine (4 attempt(s))" in verdict, verdict
    assert cf.socket_refusal_verdict(request.node.nodeid, since) is None
    #  and the verdict is what every test's teardown applies
    import inspect
    fx = inspect.getsource(cf._this_test_opened_no_socket_to_another_machine)
    assert "socket_refusal_verdict(request.node.nodeid, before)" in fx and "pytest.fail(verdict" in fx, fx
    assert "@pytest.fixture(autouse=True)\ndef _this_test_opened_no_socket_to_another_machine" in inspect.getsource(cf)


def test_wout_l2_a_proxy_is_a_way_out_and_is_closed_for_the_session_and_its_children(request):
    cf = _cf(request)
    for k in ("HTTPS_PROXY", "HTTP_PROXY", "ALL_PROXY", "https_proxy", "http_proxy", "all_proxy"):
        assert os.environ.get(k) == cf.SUITE_DEAD_PROXY, (k, os.environ.get(k))
    child = subprocess.run([sys.executable, "-c", "import os; print(os.environ.get('HTTPS_PROXY'))"],
                           capture_output=True, text=True, timeout=60)
    assert child.stdout.strip() == cf.SUITE_DEAD_PROXY, child.stdout
    since = len(cf.SUITE_REFUSED_SOCKETS)
    with socket.socket() as s:
        with pytest.raises(ConnectionRefusedError, match="opens no socket to another machine"):
            s.connect(("127.0.0.1", 47))
    mine, _v = _take_mine(cf, request, since)
    assert mine == ["('127.0.0.1', 47)"], mine
    #  a proxy named in another form is matched as the same endpoint
    proxies = cf._proxy_addresses({"https_proxy": "http://localhost:39405"})
    assert not cf.socket_address_is_this_machine(socket.AF_INET, ("127.0.0.1", 39405), proxies)
    assert not cf.socket_address_is_this_machine(socket.AF_INET6, ("::1", 39405, 0, 0), proxies)
    assert cf.socket_address_is_this_machine(socket.AF_INET, ("127.0.0.1", 39406), proxies)


def test_wout_review2_windows_proactor_loop_dials_are_refused_too(request):
    """Windows' asyncio loop connects through ConnectEx and sends through WSASendTo, not socket.connect/sendto: its
    entry points are checked as well. Driven here with a stand-in completion port, so it holds on every system."""
    import asyncio
    import asyncio.proactor_events as pe
    cf = _cf(request)
    since = len(cf.SUITE_REFUSED_SOCKETS)
    dialled = []

    class _Port:
        async def connect(self, sock, address):
            dialled.append(address)

        async def sendto(self, sock, data, flags, address):
            dialled.append(address)

    loop = object.__new__(pe.BaseProactorEventLoop)
    loop._debug, loop._proactor = False, _Port()

    async def drive():
        with socket.socket() as s:
            with pytest.raises(ConnectionRefusedError, match="opens no socket to another machine"):
                await pe.BaseProactorEventLoop.sock_connect(loop, s, ("192.0.2.1", 443))
            await pe.BaseProactorEventLoop.sock_connect(loop, s, ("127.0.0.1", 1))
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            with pytest.raises(ConnectionRefusedError):
                await pe.BaseProactorEventLoop.sock_sendto(loop, s, b"x", ("192.0.2.1", 53))
    asyncio.run(drive())
    mine, verdict = _take_mine(cf, request, since)
    assert dialled == [("127.0.0.1", 1)], dialled
    assert len(mine) == 2 and verdict, mine


def test_wout_l3_this_machine_stays_reachable(request):
    cf = _cf(request)
    since = len(cf.SUITE_REFUSED_SOCKETS)
    #  a connect to this machine reaches the machine itself: on a port nothing serves, the system's own refusal, not
    #  the guard's (no port is read from a socket and handed on: w1133o)
    for host in ("127.0.0.1", "localhost"):
        with socket.socket() as c:
            c.settimeout(5)
            try:
                c.connect((host, 1))
            except OSError as e:
                assert "opens no socket to another machine" not in str(e), e
    a, b = socket.socketpair()
    a.sendall(b"ok")
    assert b.recv(2) == b"ok"
    a.close()
    b.close()
    assert cf.socket_address_is_this_machine(socket.AF_INET, ("localhost", 80))
    assert cf.socket_address_is_this_machine(socket.AF_INET6, ("::1", 80, 0, 0))
    assert cf.socket_address_is_this_machine(socket.AF_INET6, ("::ffff:127.0.0.1", 80, 0, 0))
    assert not cf.socket_address_is_this_machine(socket.AF_INET, ("example" + ".org", 80))
    if hasattr(socket, "AF_UNIX"):
        assert cf.socket_address_is_this_machine(socket.AF_UNIX, "/a/local/socket")
    assert cf.SUITE_REFUSED_SOCKETS[since:] == []


def test_wout_l4_a_non_httpx_client_reaches_nothing_and_the_provider_fails_closed(request, monkeypatch, tmp_path):
    import asyncio
    import urllib.request
    from agentic_core.religious_domain import api as rd
    cf = _cf(request)
    since = len(cf.SUITE_REFUSED_SOCKETS)
    with pytest.raises(OSError):
        urllib.request.urlopen(f"{rd._QURAN_API}/surah", timeout=2)          # through the environment's proxy
    mine, verdict = _take_mine(cf, request, since)
    assert mine and verdict, "urllib went somewhere this guard did not see"
    monkeypatch.setattr(rd, "_QURAN_CACHE", tmp_path)
    monkeypatch.setenv("QURAN_TEXT_FETCH", "true")      # G156 (on purpose): off, the provider is not even tried
    #  CHANGED ON PURPOSE (G184): the Owner's file answers before any provider, and nothing is asked; with no file pinned the
    #  provider is tried, as here
    asked, ask = [], rd._read_answer

    async def seen(url, *a, **k):
        asked.append(url)
        return await ask(url, *a, **k)
    monkeypatch.setattr(rd, "_read_answer", seen)
    asyncio.run(rd.fetch_ayah_arabic(2, 1))
    assert asked == [] and cf.SUITE_REFUSED_SOCKETS[since:] == [] and list(tmp_path.iterdir()) == [], "a text of the file asked outside"
    monkeypatch.setattr(rd._pinned, "pinned", lambda: False)
    monkeypatch.setattr(rd, "_NO_TEXT_SINCE", {})
    assert asyncio.run(rd.fetch_ayah_arabic(2, 1)) is None
    assert len(asked) == 1 and asked[0].startswith(rd._QURAN_API), ("the provider was not tried", asked)
    assert list(tmp_path.iterdir()) == []
    assert cf.SUITE_REFUSED_SOCKETS[since:] == []


def contexts_not_stood_in(text):
    """How many browser contexts a check's script opens, and the start of each that goes to an address before the Qur'an
    text routes are stood in on it. G171: read context by context, since G144 put a planted page first that is given its
    HTML and asks no server. G172: the one reading, used by test_g80_checks.py's test_fu2993_ too."""
    parts = text.split("browser.newContext(")[1:]
    return len(parts), [p[:80] for p in parts if ".goto(" in p and
                        "standInQuranText(ctx)" not in p.split("await ctx.newPage()", 1)[0]]


def test_wout_l5_the_browser_checks_answer_the_text_routes_from_captures(tmp_path):
    smoke = (ROOT / "scripts" / "browser_smoke.mjs").read_text(encoding="utf-8")
    look = (ROOT / "scripts" / "appearance_smoke.mjs").read_text(encoding="utf-8")
    stood = (ROOT / "scripts" / "qep_text_stood_in.mjs").read_text(encoding="utf-8")
    assert "await standInQuranText(ctx)" in smoke and "await standInQuranText(ctx);" in look
    assert smoke.index("standInQuranText(ctx)") < smoke.index("await ctx.newPage()")
    n, bare = contexts_not_stood_in(look)
    assert n >= 3 and bare == [], bare
    assert contexts_not_stood_in(look.replace("    await standInQuranText(ctx);\n", "", 1))[1], "the check reads nothing"
    #  every Qur'an text route the pages ask is one the stand-in answers
    src = ROOT / "apps" / "workstation-superapp" / "src"
    asked = set()
    for p in list(src.rglob("*.tsx")) + list(src.rglob("*.ts")):
        if ".test." in p.name:
            continue
        body = p.read_text(encoding="utf-8")
        asked.update(m.group(0) for m in re.finditer(r"/api/v1/qep/(suwar|surah|ayah|translation)\b[^'\"`]*", body))
    text_asks = {a for a in asked if not re.search(r"translation/(status|translate|editions)", a)}
    assert {"/api/v1/qep/suwar", "/api/v1/qep/ayah/${COACH_AYAH.surah}/${COACH_AYAH.ayah}"} <= text_asks, sorted(asked)
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed here; the stand-in's answers are checked where it is")
    probe = tmp_path / "probe.mjs"
    probe.write_text(
        "const m = await import(process.argv[2]);\n"
        "const a = m.capturedAnswers();\n"
        "const paths = ['/api/v1/qep/suwar', '/api/v1/qep/surah/1', '/api/v1/qep/ayah/2/1', '/api/v1/qep/ayah/1/2',\n"
        "  '/api/v1/qep/translation/1/2', '/api/v1/qep/ayah/9/9', '/api/v1/qep/surah/7',\n"
        "  '/api/v1/qep/translation/status',\n"
        "  '/api/v1/qep/hifz/progress/x', '/api/v1/qep/consent'];\n"
        "const out = {};\n"
        "for (const p of paths) out[p] = m.answerFor('GET', p, a);\n"
        "out.post = m.answerFor('POST', '/api/v1/qep/suwar', a);\n"
        "console.log(JSON.stringify(out));\n", encoding="utf-8")
    url = (ROOT / "scripts" / "qep_text_stood_in.mjs").as_uri()
    r = subprocess.run([node, str(probe), url], capture_output=True, text=True, encoding="utf-8", timeout=60,
                       cwd=str(tmp_path))     # node writes UTF-8; Windows would read it with its code page
    assert r.returncode == 0, r.stderr[-600:]
    got = json.loads(r.stdout)
    studio = json.loads((src / "components" / "QEPStudio.fixture.json").read_text(encoding="utf-8"))
    hub = json.loads((src / "pages" / "domains" / "QEPReligionHub.fixture.json").read_text(encoding="utf-8"))
    assert got["/api/v1/qep/suwar"] == studio["suwar"] and got["/api/v1/qep/surah/1"] == studio["surah_1"]
    assert got["/api/v1/qep/ayah/2/1"] == hub["verse"] and got["/api/v1/qep/ayah/1/2"] == studio["ayah_1_2"]
    assert got["/api/v1/qep/translation/1/2"] == studio["translation_1_2"]
    #  a reference no capture holds: the captured "source not reached" answer, never something made up here
    assert got["/api/v1/qep/ayah/9/9"] == hub["unavailable"] == got["/api/v1/qep/surah/7"]
    assert hub["unavailable"]["status"] == 503
    for p in ("/api/v1/qep/translation/status", "/api/v1/qep/hifz/progress/x", "/api/v1/qep/consent"):
        assert got[p] is None, p                                  # the backend's own, not stood in
    assert got["post"] is None
    #  the stand-in composes nothing: no Arabic letter in it, and every answer it serves comes from a capture file
    assert not re.search(r"[\u0600-\u06FF]", stood)
    served = [v for k, v in got.items() if v]
    captured = list(studio.values()) + list(hub.values())
    assert all(v in captured for v in served)


def test_wout_l6_the_other_ways_out_review1(request):
    """Review 1: a UDP datagram by sendmsg, the other name and address lookups, and a loopback proxy written another
    way (127.0.0.2, ::ffff:127.0.0.1) are refused and recorded like the rest; this machine's own lookups still pass."""
    cf = _cf(request)
    since = len(cf.SUITE_REFUSED_SOCKETS)
    out = ("192.0.2.1", 53)                                     # TEST-NET-1: an address that is nobody's
    if hasattr(socket.socket, "sendmsg"):
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            with pytest.raises(ConnectionRefusedError, match="opens no socket to another machine"):
                s.sendmsg([b"x"], [], 0, out)
    with pytest.raises(socket.gaierror, match="looks up no other machine's name"):
        socket.gethostbyname_ex(PROVIDER[0])
    with pytest.raises(socket.herror, match="looks up no other machine's address"):
        socket.gethostbyaddr(out[0])
    with pytest.raises(socket.herror, match="looks up no other machine's address"):
        socket.getnameinfo(out, 0)
    mine, verdict = _take_mine(cf, request, since)
    assert len(mine) == (4 if hasattr(socket.socket, "sendmsg") else 3) and verdict, mine
    #  this machine's own lookups pass (socket.getfqdn() reverse-looks-up the host's own name)
    socket.getnameinfo(("127.0.0.1", 80), socket.NI_NUMERICHOST)
    socket.getnameinfo(out, socket.NI_NUMERICHOST | socket.NI_NUMERICSERV)   # numeric: no lookup made
    socket.getfqdn()
    assert cf.SUITE_REFUSED_SOCKETS[since:] == []
    proxies = cf._proxy_addresses({"https_proxy": "http://127.0.0.1:39405"})
    for spelled in (("127.0.0.2", 39405), ("::ffff:127.0.0.1", 39405, 0, 0), ("[::1]", 39405)):
        fam = socket.AF_INET6 if ":" in spelled[0] else socket.AF_INET
        assert not cf.socket_address_is_this_machine(fam, spelled, proxies), spelled
    assert cf.socket_address_is_this_machine(socket.AF_INET6, ("::ffff:127.0.0.1", 39406, 0, 0), proxies)


def test_g171_a_port_of_the_environments_proxy_is_never_the_free_port_a_test_is_given(request):
    """G171 - the run's own network does not show it the environment's proxy, so the proxy's port was free there and a
    test's own server was once given it: the guard then refused that server as the proxy. The session's guard holds each
    such port, on both loopback addresses, bound and never listening; another host's proxy is nothing to hold."""
    cf = _cf(request)
    #  a port nobody holds, found by holding it: never read from a socket and handed on (test_w1133o_)
    port, held = next(((p, h) for p in range(20171, 20271)
                       if (h := cf.hold_proxy_ports(cf._proxy_addresses({"HTTPS_PROXY": f"http://127.0.0.1:{p}"})))), (0, []))
    try:
        assert held, "nothing was held"
        #  http.server asks for the port with SO_REUSEADDR, which on Windows means another thing
        for reuse in ((0,) if sys.platform == "win32" else (0, 1)):
            with socket.socket() as t:
                t.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, reuse)
                with pytest.raises(OSError):
                    t.bind(("127.0.0.1", port))
        with socket.socket() as t:
            assert t.connect_ex(("127.0.0.1", port)) != 0, "a held port must not answer"
    finally:
        for h in held:
            h.close()
    assert cf.hold_proxy_ports(cf._proxy_addresses({"HTTPS_PROXY": "http://proxy.invalid:8080"})) == []
    #  and the session's own guard did it for the environment this run was started in
    if cf._net_seal.state()["sealed"]:
        for host, p in sorted(cf.SESSION_PROXIES, key=str):
            if host == "this machine" and p and p >= 1024:
                with socket.socket() as t, pytest.raises(OSError):
                    t.bind(("127.0.0.1", p))
