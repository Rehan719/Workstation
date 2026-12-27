"""G80 (wave 3, "the checks themselves") - one guard each (test_fu<id>_). Nothing here flips a switch; the browser legs
run only where Playwright's Chromium is installed (they skip elsewhere), and every connection they make stays on this
machine.

    FU-3005 (P3.30)  the browser checks' own Chromium: its proxy is a closed port here, so it connects nowhere outside
    FU-2993 (P5.1)   the smoke, the appearance checks and the journey answer the Qur'an text routes from captures
    FU-3006 (P5.1)   a Python child a test starts is inside the suite's socket guard (a non-Python child is not: open)
    FU-2256 (P2.40)  the boot probe's answer is handed to the readers that mount after it: the session read once
    FU-2112 (P5.10)  each domain form's typed sentence is listed with the route behaviour it states, and driven
"""
from __future__ import annotations

import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import threading

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
SRC = ROOT / "apps/workstation-superapp/src"
sys.path.insert(0, str(ROOT))


def _read(p) -> str:
    return pathlib.Path(p).read_bytes().decode("utf-8").replace("\r\n", "\n")


def _cf(request):
    for p in request.config.pluginmanager.get_plugins():
        if hasattr(p, "SUITE_REFUSED_SOCKETS"):
            return p
    raise AssertionError("conftest's socket guard is not loaded")


def _node():
    return shutil.which("node")


# --------------------------------------------------------------------------------------------------------------------
#  FU-3005 (P3.30) - the browser checks' own Chromium connects nowhere outside this machine
# --------------------------------------------------------------------------------------------------------------------
CHECKS = ("browser_smoke.mjs", "appearance_smoke.mjs", "qep_journey.mjs")


def test_fu3005_the_three_checks_launch_chromium_with_its_proxy_closed_on_this_machine(tmp_path):
    """FU-3005 (P3.30). ACCEPT: the browser checks' Chromium opens no connection outward (its sign-in and
    component-update services, seen by W-OUT through the environment's proxy).
    L1 each of the three checks launches its browser through checkBrowserLaunch, and launches no other;
    L2 the options: the proxy is a closed port on this machine named on the command line (so the environment's proxy is
       never read), this machine's own names bypass it (the checked app is reached), the caller's own arguments are
       kept and the background services are switched off by name; CHROME_PATH still names another browser."""
    for name in CHECKS:
        code = _read(SCRIPTS / name)
        assert code.count("chromium.launch(") == 1, name
        assert "await chromium.launch(checkBrowserLaunch(" in code, name
        assert "await import('./check_browser_launch.mjs')" in code, name
    node = _node()
    if not node:
        pytest.skip("node is not installed here; the launch options are checked where it is")
    probe = tmp_path / "probe.mjs"
    probe.write_text(
        "const m = await import(process.argv[2]);\n"
        "console.log(JSON.stringify({plain: m.checkBrowserLaunch(), kept: m.checkBrowserLaunch({ args: ['--x-kept'] }),"
        " quiet: m.QUIET_ARGS, out: m.NO_WAY_OUT}));\n", encoding="utf-8")
    url = (SCRIPTS / "check_browser_launch.mjs").as_uri()
    env = {k: v for k, v in os.environ.items() if k != "CHROME_PATH"}
    r = subprocess.run([node, str(probe), url], capture_output=True, text=True, encoding="utf-8", timeout=60,
                       cwd=str(tmp_path), env=env)
    assert r.returncode == 0, r.stderr[-600:]
    got = json.loads(r.stdout)
    from conftest import SUITE_DEAD_PROXY
    assert got["out"] == SUITE_DEAD_PROXY == "http://127.0.0.1:47"
    for o in (got["plain"], got["kept"]):
        assert o["proxy"]["server"] == got["out"], o
        assert set(o["proxy"]["bypass"].split(",")) == {"localhost", "127.0.0.1", "[::1]"}, o
        assert all(a in o["args"] for a in got["quiet"]) and "executablePath" not in o, o
    assert "--disable-background-networking" in got["quiet"] and "--disable-component-update" in got["quiet"]
    assert got["kept"]["args"][0] == "--x-kept"
    r = subprocess.run([node, str(probe), url], capture_output=True, text=True, encoding="utf-8", timeout=60,
                       cwd=str(tmp_path), env=dict(env, CHROME_PATH="/a/browser"))
    assert json.loads(r.stdout)["plain"]["executablePath"] == "/a/browser"


class _Listener:
    """A loopback listener that writes down the first line of each request it is sent (a proxy that answers nothing).
    It holds its port from the moment it exists (the server names the port it bound; w1133o)."""

    def __init__(self):
        import socketserver
        seen = self.seen = []

        class _Note(socketserver.BaseRequestHandler):
            def handle(self):
                try:
                    self.request.settimeout(5)
                    seen.append(self.request.recv(2048).split(b"\r\n")[0].decode("latin-1"))
                except OSError:
                    pass
        self.srv = socketserver.ThreadingTCPServer(("127.0.0.1", 0), _Note)
        self.srv.daemon_threads = True
        self.port = self.srv.server_address[1]
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()

    def close(self):
        self.srv.shutdown()
        self.srv.server_close()


def test_fu3005_driven_the_checks_browser_asks_another_machine_nothing_even_where_a_proxy_would_carry_it(tmp_path):
    """FU-3005, driven in Chromium where Playwright's browser is installed (skipped elsewhere): with the environment's
    proxy pointing at a listener here that would carry a request out, a page on this machine loads, and a page on
    another machine (a reserved name nobody serves) is refused at the closed port; the listener is sent nothing."""
    node = _node()
    if not node:
        pytest.skip("node is not installed here")
    page = _Listener()                      # the 'checked app': answers nothing, but must be reached directly
    proxy = _Listener()                     # what the environment's proxy would be
    probe = tmp_path / "drive.mjs"
    probe.write_text(
        "import { createRequire } from 'node:module';\n"
        "let chromium;\n"
        "try { ({ chromium } = createRequire(process.argv[2])('playwright')); } catch { process.exit(3); }\n"
        "const m = await import(process.argv[3]);\n"
        "let b;\n"
        "try { b = await chromium.launch(m.checkBrowserLaunch({ args: ['--disable-dev-shm-usage'] })); }\n"
        "catch (e) { console.error(String(e)); process.exit(/Executable doesn't exist|browserType.launch/.test(String(e)) ? 3 : 4); }\n"
        "const p = await b.newPage();\n"
        "const out = {};\n"
        "for (const [k, u] of [['here', process.argv[4]], ['out', 'https://g80-made-up.invalid/']]) {\n"
        "  try { await p.goto(u, { timeout: 8000 }); out[k] = 'loaded'; } catch (e) { out[k] = (String(e).match(/net::[A-Z_]+/) || [String(e).slice(0, 80)])[0]; }\n"
        "}\n"
        "await new Promise(r => setTimeout(r, 1500));\n"
        "await b.close();\n"
        "console.log(JSON.stringify(out));\n", encoding="utf-8")
    via = f"http://127.0.0.1:{proxy.port}"
    env = dict(os.environ, HTTPS_PROXY=via, HTTP_PROXY=via, https_proxy=via, http_proxy=via, ALL_PROXY=via, all_proxy=via,
               NO_PROXY="", no_proxy="")                  # Chromium reads all_proxy before the others
    try:
        r = subprocess.run([node, str(probe), (SCRIPTS / "browser_smoke.mjs").as_uri(),
                            (SCRIPTS / "check_browser_launch.mjs").as_uri(), f"http://127.0.0.1:{page.port}/"],
                           capture_output=True, text=True, encoding="utf-8", timeout=120, cwd=str(tmp_path), env=env)
    finally:
        page.close()
        proxy.close()
    if r.returncode == 3:
        pytest.skip("Playwright's Chromium is not installed here")
    assert r.returncode == 0, r.stderr[-600:]
    got = json.loads(r.stdout.strip().splitlines()[-1])
    assert got["out"] == "net::ERR_PROXY_CONNECTION_FAILED", got
    assert page.seen and all(s.startswith("GET / ") for s in page.seen), page.seen       # reached directly
    assert proxy.seen == [], proxy.seen


def test_fu3005_review1_a_checks_own_proxy_switch_is_refused_and_every_context_keeps_its_peers_here(tmp_path):
    """G80 review 1 (FU-3005). Playwright puts a caller's own arguments after its --proxy-server, and Chromium keeps
    the last: a check's '--proxy-server=...' sent the browser to the environment's proxy, which was sent its sign-in
    CONNECTs (measured). L1 checkBrowserLaunch refuses each proxy switch of the caller's and ignoreDefaultArgs (which
    drops the proxy switches); L2 each of the three checks wraps its browser in keepPeersHere right after the launch."""
    for name in CHECKS:
        code = _read(SCRIPTS / name)
        launch = re.search(r"const browser = await chromium\.launch\(checkBrowserLaunch\([^\n]*\);\n(.*)\n", code)
        assert launch and launch.group(1).startswith("keepPeersHere(browser);"), name
        assert "{ checkBrowserLaunch, keepPeersHere } = await import('./check_browser_launch.mjs')" in code, name
    node = _node()
    if not node:
        pytest.skip("node is not installed here")
    probe = tmp_path / "refuse.mjs"
    probe.write_text(
        "const m = await import(process.argv[2]);\n"
        "const out = {};\n"
        "for (const o of [{ args: ['--proxy-server=http://127.0.0.1:9'] }, { args: ['--proxy-bypass-list=*'] },\n"
        "  { args: ['--no-proxy-server'] }, { args: ['--proxy-pac-url=data:,'] }, { args: ['--proxy-auto-detect'] },\n"
        "  { ignoreDefaultArgs: true }, { ignoreDefaultArgs: ['--proxy-bypass-list=<-loopback>'] }, { args: ['--x-kept'] }]) {\n"
        "  try { m.checkBrowserLaunch(o); out[JSON.stringify(o)] = 'accepted'; } catch (e) { out[JSON.stringify(o)] = 'refused'; }\n"
        "}\n"
        "console.log(JSON.stringify(out));\n", encoding="utf-8")
    r = subprocess.run([node, str(probe), (SCRIPTS / "check_browser_launch.mjs").as_uri()], capture_output=True,
                       text=True, encoding="utf-8", timeout=60, cwd=str(tmp_path))
    assert r.returncode == 0, r.stderr[-600:]
    got = json.loads(r.stdout)
    assert got.pop('{"args":["--x-kept"]}') == "accepted"
    assert got and set(got.values()) == {"refused"}, got


def test_fu3005_review1_driven_a_page_naming_a_stun_server_sends_it_nothing(tmp_path):
    """G80 review 1 (FU-3005), driven where Playwright's Chromium is installed (skipped elsewhere). WebRTC's UDP never
    goes through a proxy: a page that named a STUN server (an outside one, measured with strace: binding requests to the
    named addresses and a DNS query for the named host) was sent UDP straight from this machine. Here the STUN server a
    page names, in the constructor and in setConfiguration, is a UDP listener on this machine: through keepPeersHere it
    is sent nothing and each connection is left with no ICE server (red without keepPeersHere: 10 binding requests)."""
    node = _node()
    if not node:
        pytest.skip("node is not installed here")
    probe = tmp_path / "stun.mjs"
    probe.write_text(
        "import { createRequire } from 'node:module';\n"
        "import dgram from 'node:dgram';\n"
        "import http from 'node:http';\n"
        "let chromium;\n"
        "try { ({ chromium } = createRequire(process.argv[2])('playwright')); } catch { process.exit(3); }\n"
        "const m = await import(process.argv[3]);\n"
        "const udp = dgram.createSocket('udp4'); const seen = [];\n"
        "udp.on('message', (b) => seen.push(b.length));\n"
        "await new Promise((r) => udp.bind(0, '127.0.0.1', r));\n"
        "const stun = `stun:127.0.0.1:${udp.address().port}`;\n"
        "const srv = http.createServer((q, s) => { s.setHeader('content-type', 'text/html'); s.end(`<script>\n"
        "window.done = (async () => {\n"
        "  const a = new RTCPeerConnection({ iceServers: [{ urls: '${stun}' }] }); a.createDataChannel('a');\n"
        "  await a.setLocalDescription(await a.createOffer());\n"
        "  const b = new RTCPeerConnection(); b.setConfiguration({ iceServers: [{ urls: '${stun}' }] }); b.createDataChannel('b');\n"
        "  await b.setLocalDescription(await b.createOffer());\n"
        "  await new Promise((r) => setTimeout(r, 4000));\n"
        "  return [a.getConfiguration().iceServers.length, b.getConfiguration().iceServers.length];\n"
        "})();\n"
        "</script>`); });\n"
        "await new Promise((r) => srv.listen(0, '127.0.0.1', r));\n"
        "let b;\n"
        "try { b = await chromium.launch(m.checkBrowserLaunch({ args: ['--disable-dev-shm-usage'] })); }\n"
        "catch (e) { console.error(String(e)); process.exit(/Executable doesn't exist|browserType.launch/.test(String(e)) ? 3 : 4); }\n"
        "m.keepPeersHere(b);\n"
        "const p = await b.newPage();\n"
        "await p.goto(`http://127.0.0.1:${srv.address().port}/`);\n"
        "const servers = await p.evaluate(() => window.done);\n"
        "await new Promise((r) => setTimeout(r, 500));\n"
        "await b.close(); srv.close(); udp.close();\n"
        "console.log(JSON.stringify({ servers, stun: seen.length }));\n", encoding="utf-8")
    r = subprocess.run([node, str(probe), (SCRIPTS / "browser_smoke.mjs").as_uri(),
                        (SCRIPTS / "check_browser_launch.mjs").as_uri()],
                       capture_output=True, text=True, encoding="utf-8", timeout=120, cwd=str(tmp_path))
    if r.returncode == 3:
        pytest.skip("Playwright's Chromium is not installed here")
    assert r.returncode == 0, r.stderr[-600:]
    got = json.loads(r.stdout.strip().splitlines()[-1])
    assert got == {"servers": [0, 0], "stun": 0}, got


# --------------------------------------------------------------------------------------------------------------------
#  FU-2993 (P5.1) - the checks answer the Qur'an text routes from the app's captures
# --------------------------------------------------------------------------------------------------------------------
def test_fu2993_the_smoke_the_appearance_checks_and_the_journey_answer_the_text_routes_from_captures():
    """FU-2993 (P5.1). ACCEPT: the smoke and the appearance checks stand the Quran text source in (the captured answers,
    in the browser), so neither needs an outside host; driven green with no outside network; a guard that the scripts
    route the publisher's reads to the captures.
    L1 the smoke and the appearance checks stand the text routes in on their context before any page opens (W-OUT,
       FU-3360; its own guard test_wout_l5_ checks every route a page asks is answered and nothing is composed);
    L2 the journey answers every text route its own stand-ins do not from the same captures (it asked the backend for
       /qep/suwar on each width, and the backend asked the text source: G80 measured both CONNECTs), its own answers
       first, before anything goes to the backend; and it says how many it answered;
    L3 neither the smoke nor the appearance checks routes a text request to the backend itself."""
    smoke, look, journey = (_read(SCRIPTS / n) for n in CHECKS)
    #  CHANGED ON PURPOSE (G172, 2026-12-26): every context that goes to an address, by the one reading test_wout_l5_ uses
    #  (G171), not the first context alone: G144's planted page comes first, is given its HTML and asks no server
    from test_wout_no_outbound import contexts_not_stood_in
    for code, least in ((smoke, 1), (look, 3)):
        assert "await standInQuranText(ctx)" in code
        opened, bare = contexts_not_stood_in(code)
        assert opened >= least and bare == [], bare
    assert "const { capturedAnswers, answerFor } = await import('./qep_text_stood_in.mjs');" in journey
    handler = journey[journey.index("await page.route('**/api/**'"):]
    handler = handler[:handler.index("});")]
    i_own = handler.index("stoodIn(route.request().method(), u.pathname, u.search)")
    i_text = handler.index("answerFor(route.request().method(), u.pathname, TEXT)")
    i_back = handler.index("if (!a) return route.continue();")
    assert i_own < i_text < i_back, handler
    assert "textAnswered.length" in journey
    assert journey.index("const TEXT = capturedAnswers();") < journey.index("async function run(width)")


# --------------------------------------------------------------------------------------------------------------------
#  FU-3006 (P5.1) - a Python child a test starts is inside the socket guard
# --------------------------------------------------------------------------------------------------------------------
_CHILD = r"""
import json, socket, sys
out = {}
def attempt(k, fn):
    try:
        fn(); out[k] = 'reached'
    except Exception as e:
        out[k] = type(e).__name__ + ': ' + str(e)[:120]
def dial(addr):
    s = socket.socket(); s.settimeout(3)
    try: s.connect(addr)
    finally: s.close()
attempt('outside', lambda: dial(('192.0.2.1', 443)))
attempt('name', lambda: socket.getaddrinfo('api.alquran' + '.cloud', 443))
attempt('proxy', lambda: dial(('127.0.0.1', 47)))
attempt('here', lambda: dial(('127.0.0.1', int(sys.argv[1]))))
out['guard'] = 'sitecustomize' in sys.modules and 'child process' in (sys.modules['sitecustomize'].__doc__ or '')
print(json.dumps(out))
"""


def test_fu3006_a_python_child_a_test_starts_is_refused_and_its_refusals_fail_the_test(request, tmp_path):
    """FU-3006 (P5.1), progressed; the row stays open for a child that is not Python. ACCEPT (the row's own words): a
    child process a test starts cannot connect outward directly or to the environment's proxy by its address.
    L1 the session puts the child guard's folder first on PYTHONPATH and names its record file and the refused proxies;
    L2 a Python child started with the session's environment: a connect to another machine, a lookup of another
       machine's name and a connect to the proxy's address are refused; a connect to this machine is not;
    L3 each refusal is written to the record, read back as this test's own attempts, and the per-test teardown counts
       them, so a test whose child tried fails (the verdict is the one a refusal in the test's own process earns)."""
    cf = _cf(request)
    #  L1
    assert os.environ["PYTHONPATH"].split(os.pathsep)[0] == cf.CHILD_GUARD_DIR
    assert (pathlib.Path(cf.CHILD_GUARD_DIR) / "sitecustomize.py").is_file()
    assert os.environ["WORKSTATION_SUITE_CHILD_RECORD"] == cf.CHILD_RECORD["path"]
    assert "this machine|47" in os.environ["WORKSTATION_SUITE_CHILD_PROXIES"].split(";")
    #  L2
    start = cf.child_record_end()
    here = _Listener()
    try:
        r = subprocess.run([sys.executable, "-c", _CHILD, str(here.port)], capture_output=True, text=True, timeout=60)
    finally:
        here.close()
    assert r.returncode == 0, r.stderr[-800:]
    got = json.loads(r.stdout.strip().splitlines()[-1])
    assert got["guard"] is True, got
    assert got["outside"].startswith("ConnectionRefusedError: a test's child process opens no socket"), got
    assert got["proxy"].startswith("ConnectionRefusedError: a test's child process opens no socket"), got
    assert got["name"].startswith("gaierror") and "looks up no other machine's name" in got["name"], got
    assert got["here"] == "reached", got
    #  L3
    seen, end = cf.child_refusals_since(start)
    assert end > start and len(seen) == 3, seen
    assert any("192.0.2.1" in s for s in seen) and any("alquran" in s for s in seen)
    assert any("'127.0.0.1', 47" in s for s in seen), seen
    since = len(cf.SUITE_REFUSED_SOCKETS)
    cf.SUITE_REFUSED_SOCKETS.extend((request.node.nodeid, a) for a in seen)
    verdict = cf.socket_refusal_verdict(request.node.nodeid, since)
    del cf.SUITE_REFUSED_SOCKETS[since:]
    assert verdict and "(3 attempt(s))" in verdict and "child: " in verdict, verdict
    import inspect
    fx = inspect.getsource(cf._this_test_opened_no_socket_to_another_machine)
    assert "child_from = child_record_end()" in fx
    assert "SUITE_REFUSED_SOCKETS.extend((request.node.nodeid, a) for a in child_refusals_since(child_from)[0])" in fx
    assert fx.index("child_refusals_since") < fx.index("socket_refusal_verdict(request.node.nodeid, before)")
    #  this test's own child refusals are taken back, so its teardown does not fail it for the attempts it provoked
    with open(cf.CHILD_RECORD["path"], "r+b") as f:
        f.truncate(start)


def _forked_dial(q):
    import socket
    s = socket.socket()
    s.settimeout(3)
    try:
        s.connect(("192.0.2.7", 443))
        q.put("reached")
    except OSError as e:
        q.put(type(e).__name__)                     # swallowed, as a library's retry loop would
    finally:
        s.close()


def test_fu3006_review1_a_forked_childs_refusal_and_a_childs_reverse_lookup_are_counted(request):
    """G80 review 1 (FU-3006). L1 a multiprocessing 'fork' child carries the parent's guard (refused) but appended the
    refusal to its own copy of the list, so its swallowed attempt failed no test: it is now in the record file and read
    back as the test's own; L2 a Python child's reverse lookup of another machine's address (a DNS query out) was let
    through by the child guard (the parent's refuses it): now refused and recorded; this machine's address is not."""
    import multiprocessing
    cf = _cf(request)
    start = cf.child_record_end()
    #  L1 needs a 'fork' child, which exists only where the platform forks (not on Windows: PR 498); L2 runs everywhere
    forks = "fork" in multiprocessing.get_all_start_methods()
    if forks:
        ctx = multiprocessing.get_context("fork")
        q = ctx.Queue()
        p = ctx.Process(target=_forked_dial, args=(q,))
        p.start()
        p.join(60)
        assert q.get(timeout=10) == "ConnectionRefusedError"
    child = (
        "import json, socket\n"
        "out = {}\n"
        "for k, fn in [('addr', lambda: socket.gethostbyaddr('192.0.2.9')),\n"
        "              ('info', lambda: socket.getnameinfo(('192.0.2.10', 80), 0)),\n"
        "              ('here', lambda: socket.getnameinfo(('127.0.0.1', 80), socket.NI_NUMERICHOST))]:\n"
        "    try:\n"
        "        fn(); out[k] = 'asked'\n"
        "    except Exception as e:\n"
        "        out[k] = type(e).__name__ + ': ' + str(e)[:80]\n"
        "print(json.dumps(out))\n")
    r = subprocess.run([sys.executable, "-c", child], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr[-800:]
    got = json.loads(r.stdout.strip().splitlines()[-1])
    assert got["addr"].startswith("herror") and "no other machine's address" in got["addr"], got
    assert got["info"].startswith("herror") and "no other machine's address" in got["info"], got
    assert got["here"] == "asked", got
    seen, _end = cf.child_refusals_since(start)
    assert (not forks) or any("192.0.2.7" in x for x in seen), seen
    assert any("192.0.2.9" in x for x in seen) and any("192.0.2.10" in x for x in seen), seen
    #  this test's own provoked refusals are taken back, so its teardown does not fail it
    with open(cf.CHILD_RECORD["path"], "r+b") as f:
        f.truncate(start)


def test_fu3006_the_child_guard_hands_over_to_the_sitecustomize_it_stands_in_front_of(tmp_path):
    """FU-3006: the interpreter's own sitecustomize (or any after it on the path) still runs in a guarded child, and a
    child started outside the session's record (no WORKSTATION_SUITE_CHILD_RECORD) is left as it was."""
    later = tmp_path / "later"
    later.mkdir()
    (later / "sitecustomize.py").write_text("import builtins\nbuiltins.G80_LATER_RAN = True\n", encoding="utf-8")
    env = dict(os.environ)
    env["PYTHONPATH"] = os.pathsep.join([env["PYTHONPATH"].split(os.pathsep)[0], str(later)])
    code = ("import builtins, socket, sys; print(getattr(builtins, 'G80_LATER_RAN', False), "
            "getattr(socket.socket.connect, '__module__', 'built-in'))")
    r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=60, env=env)
    assert r.returncode == 0 and r.stdout.split() == ["True", "sitecustomize"], (r.stdout, r.stderr[-400:])
    env.pop("WORKSTATION_SUITE_CHILD_RECORD")
    r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=60, env=env)
    assert r.returncode == 0 and r.stdout.split()[0] == "True" and r.stdout.split()[1] != "sitecustomize", r.stdout


# --------------------------------------------------------------------------------------------------------------------
#  FU-2256 (P2.40) - the session read once on the first screen
# --------------------------------------------------------------------------------------------------------------------
def test_fu2256_the_boot_probes_answer_is_handed_to_the_readers_that_mount_after_it(tmp_path):
    """FU-2256 (P2.40). ACCEPT: before sign-in nothing that needs a signed-in session is asked and nothing reconnects;
    the session read once. G62b left /auth/me asked twice at 375px: the boot probe's read was answered before the
    shell's identity hook mounted, and nothing was kept after an answer.
    L1 the probe keeps its settled answer for the token it asked about (never 'unknown'), and whoami and sessionBody
       hand it to a reader of that token before asking;
    L2 it is forgotten when who is signed in changes ('ws:identity', another tab's 'storage') and after PROBE_KEPT_MS;
    L3 no other reader's answer is kept (G62's rule stands for them);
    V  lib/probeAnswer.g80.test.tsx (5). Measured by G80 in Chromium against the built SPA, /auth/me answered 401
       page-side, 12 s on /login: /auth/me asked once at 375px and at 1280px in both themes, and no appearance hold,
       avatar status or socket."""
    auth = _read(SRC / "lib/auth.ts")
    who = auth[auth.index("export async function whoami()"):]
    who = who[:who.index("\n}\n")]
    assert who.index("const kept = _probeAnswerFor(held);") < who.index("fetch('/api/v1/auth/me')")
    assert "finally { if (_whoOut === out) _whoOut = null; }" in who            # L3: whoami itself keeps nothing
    body = auth[auth.index("export async function sessionBody()"):]
    body = body[:body.index("\n}\n")]
    assert body.index("const kept = _probeAnswerFor(held);") < body.index("whoami()")
    probe = auth[auth.index("export async function sendSignedOutToLogin()"):]
    probe = probe[:probe.index("\n}\n")]
    assert "  const who = await whoami();" in probe                          # as test_w1233_ reads it
    assert "if (seen && getToken() === asked) _keepProbeAnswer(asked, who, seen);" in probe
    assert "})().then(w => { _seenOf.set(w, seen); return w; });" in who
    keep = auth[auth.index("function _keepProbeAnswer("):]
    keep = keep[:keep.index("\n}\n")]
    assert "if (who.mode === 'unknown') return;" in keep
    assert "window.addEventListener('ws:identity', forgetProbeAnswer);" in keep
    assert "window.addEventListener('storage', forgetProbeAnswer);" in keep
    take = auth[auth.index("function _probeAnswerFor("):]
    take = take[:take.index("\n}\n")]
    assert "k.token !== held || Date.now() - k.at > PROBE_KEPT_MS" in take
    assert re.search(r"export const PROBE_KEPT_MS = 15_000;", auth)
    assert auth.count("_keepProbeAnswer(") == 2                                   # defined, and called by the probe only
    sys.path.insert(0, str(ROOT / "integration_tests"))
    from test_mvp_spine import _m02_vitest
    cases = _m02_vitest(ROOT, "lib/probeAnswer.g80.test.tsx", "", tmp_path)
    if cases is not None:
        assert len(cases) == 5 and set(cases.values()) == {"passed"}, cases


# --------------------------------------------------------------------------------------------------------------------
#  FU-2112 (P5.10) - each domain form's typed sentence, listed with the route behaviour it states, and driven
# --------------------------------------------------------------------------------------------------------------------
def _in_house(b):
    p = b.get("ai_provenance") or {}
    return p.get("is_external") is False


def _withheld(b, *names):
    w = " ".join(b.get("sections_withheld") or [])
    return all(n in w for n in names)


def _says(b, *words):
    t = json.dumps(b).lower()
    return all(w.lower() in t for w in words)


#  (page, route, the sentence's opening words, a body the form sends, [(the clause the sentence states, the check)])
#  Driven with no model serving (AI_DISABLE_LOCAL=1, as the suite runs): a clause that says what a model's answer would
#  do is held where the floor's answer states it too, and otherwise by the route's own refusal or label
SENTENCES = [
    ("CareHub", "/api/v1/care/care-plan", "Describe the person and their needs",
     {"patient_profile": {"age band": "adult (made up)"}, "care_needs": ["mobility support"]},
     [("in-house", _in_house),
      ("It is a draft, not a care plan", lambda b: b["draft"] is True),
      ("an organiser of what you supply (goals, interventions, review schedule)",
       lambda b: "## My Goals" in b["care_plan"] and b["not_written_here"])]),
    ("CareHub", "/api/v1/care/risk-assess", "Enter the observations",
     {"tool": "news2", "purpose": "training", "patient_data": {"respiration_rate": 18, "spo2": 97, "on_oxygen": False,
                                                                "systolic_bp": 120, "pulse": 70, "consciousness": "A",
                                                                "temperature": 37}},
     [("the NEWS2 score is computed in-house from the published chart", lambda b: b["tool"] == "news2"
       and "Royal College of Physicians" in b["score"]["table"] and _in_house(b)),
      ("shown after the urgent routes and the 999 line", lambda b: list(b)[:2] == ["danger_first", "urgent"]
       and "999" in b["danger_first"]),
      ("nothing is composed and nothing interprets it", lambda b: b["composed"] is False
       and b["ai_provenance"]["served_by"] == "none"),
      ("A decision aid - clinical judgement by a qualified professional is required",
       lambda b: _says(b["disclaimer"], "decision aid", "qualified professional"))]),
    ("CareHub", "/api/v1/care/safeguarding", "Describe a safeguarding concern",
     {"concern_about": "an adult", "concern": "made up concern"},
     [("in-house", _in_house),
      ("under the Care Act 2014", lambda b: b["jurisdiction"] == "England (Care Act 2014)"),
      ("Process guidance only - if anyone is in immediate danger, call 999",
       lambda b: "999" in b["danger_first"] and _says(b["disclaimer"], "process guidance"))]),
    ("CareHub", "/api/v1/care/handover", "Compose a structured clinical handover",
     {"patient_summary": "made up", "current_situation": "stable", "handover_type": "SBAR"},
     [("in-house", _in_house), ("using the SBAR/ISBAR framework", lambda b: b["handover_type"] == "SBAR")]),
    ("EmploymentHub", "/api/v1/employment/cv", "Tailor your CV to a target role",
     {"target_role": "analyst", "experience": "two years (made up)", "skills": ["excel"]},
     [("in-house", _in_house), ("to a target role", lambda b: b["target_role"] == "analyst" and b["cv"])]),
    ("EmploymentHub", "/api/v1/employment/cover-letter", "Draft a focused, tailored cover letter",
     {"target_role": "analyst", "company": "Made Up Ltd"},
     [("in-house", _in_house), ("tailored", lambda b: b["company"] == "Made Up Ltd" and b["cover_letter"])]),
    ("EmploymentHub", "/api/v1/employment/application", "Paste the person specification and your experience",
     {"target_role": "analyst", "person_spec": "x", "experience": "x", "questions": ["why?"]},
     [("in-house", _in_house),
      ("answers your form questions", lambda b: b["questions_asked"] == 1 and "questions_answered" in b),
      ("never inventing experience", lambda b: b["questions_answered"] is None
       and b["questions_answered_basis"].startswith("NOT ANSWERED"))]),
    ("EmploymentHub", "/api/v1/employment/interview-prep", "Prepare for an interview",
     {"target_role": "analyst", "competencies": ["teamwork"]},
     [("in-house", _in_house), ("likely questions", lambda b: "Likely Questions" in b["prep"])]),
    ("EmploymentHub", "/api/v1/employment/career-path", "Map a development roadmap",
     {"current_role": "a", "target_role": "b", "experience_years": 2},
     [("in-house", _in_house), ("from your current to your target role",
                                 lambda b: (b["current_role"], b["target_role"]) == ("a", "b") and b["roadmap"])]),
    ("EmploymentHub", "/api/v1/employment/salary-negotiation", "Build a compensation strategy",
     {"target_role": "analyst", "location": "Leeds"},
     [("in-house", _in_house), ("market positioning", lambda b: "Market Positioning" in b["plan"]),
      ("Reasoned guidance, not live salary data", lambda b: _says(b["disclaimer"], "not live salary data"))]),
    ("LawHub", "/api/v1/law/research", "General information about the law on a question",
     {"question": "made up question about a lease"},
     [("where to get help from a person", lambda b: bool(b["help_from_a_person"])),
      ("Not legal advice", lambda b: _says(b["disclaimer"], "not legal advice")),
      ("With a model serving, an AI model writes the answer", lambda b: _says(b["disclaimer"], "not by a model"))]),
    ("LawHub", "/api/v1/law/generate", "Pick a template",
     {"template_id": "nda", "parties": {"party_a": "A (made up)", "party_b": "B (made up)"}},
     [("a first draft from the template", lambda b: b["template_id"] == "nda" and b["document"]),
      ("a solicitor must review before anyone relies on it", lambda b: _says(b["disclaimer"], "qualified solicitor"))]),
    ("LawHub", "/api/v1/law/analyse", "Paste a contract or other legal document",
     {"document_text": "made up clause"},
     [("lists questions to take to a solicitor", lambda b: bool(b["help_from_a_person"])),
      ("Not legal advice", lambda b: _says(b["disclaimer"], "not legal advice"))]),
    ("ReligionHub", "/api/v1/religion/fatwa-research", "Pose a question of Islamic jurisprudence",
     {"question": "made up question"},
     [("in-house, and never a fatwa", lambda b: _in_house(b) and _says(b["disclaimer"], "not a fatwa")),
      ("the primary sources, the school's position and the legal reasoning are WITHHELD",
       lambda b: _withheld(b, "Primary Sources", "School", "Legal Reasoning")),
      ("the run says so on its face", lambda b: "NO jurisprudential research happened" in b["floor_note"])]),
    ("ReligionHub", "/api/v1/religion/quran-tafsir", "Read a passage by its chapter and verse numbers",
     {"surah": 1, "ayah_start": 2},
     [("The Arabic is RETRIEVED from an authorised source and never generated",
       #  CHANGED ON PURPOSE (merged round G184): the Owner's file is read, so the verse is there, under that file's name
       lambda b: bool(b["arabic_text"]) and b["arabic_source"].startswith("the Tanzil Project's text, from the file kept")
       and "never AI-generated" in b["arabic_source"]),
      #  CHANGED ON PURPOSE (G184, W3543): the page promised study notes by the platform's AI, until the Owner's ruling of 27 December 2026
      ("No AI here writes commentary on a verse", lambda b: b["refused"] is True and b["ai_provenance"]["composed"] is False
       and _says(b["tafsir"], "no AI here explains or interprets a verse")),
      ("ask a qualified scholar or teacher", lambda b: _says(b["disclaimer"], "not a scholarly tafsir", "qualified teacher"))]),
    ("ReligionHub", "/api/v1/religion/halal-review", "Describe a product and this screens your declared ingredients",
     {"product_name": "x", "product_description": "x", "ingredients": ["water", "gelatin"], "target_markets": ["UK"]},
     [("in-house, deterministic", lambda b: _in_house(b) and "deterministic" in b["ingredient_screen"]["basis"]),
      ("It flags; it never clears", lambda b: b["ingredient_screen"]["verdict"] is None
       and [f["ingredient"] for f in b["ingredient_screen"]["flagged"]] == ["gelatin"]),
      ("it is not certification", lambda b: _says(b["disclaimer"], "does not constitute certification")),
      ("some sections are withheld rather than guessed, and the result says which",
       lambda b: _withheld(b, "Halal Status Assessment"))]),
    ("ReligionHub", "/api/v1/religion/hadith-study", "Enter a hadith (text or reference)",
     {"hadith": "made up"},
     [("research only, never a ruling", _in_house),
      ("the identification, matn, isnad, GRADING and sharh are WITHHELD",
       lambda b: _withheld(b, "Identification", "Matn", "Chain", "Grading", "Sharh")),
      ("Any grading must be confirmed against an authenticated collection",
       lambda b: _says(b["disclaimer"], "authenticated collection"))]),
    ("ScienceHub", "/api/v1/science/hypothesis", "Pose a research question - you get candidate hypotheses",
     {"research_question": "made up?", "domain": "biology", "num_hypotheses": 2},
     [("Any feasibility or novelty figure in the text is the composing model's own estimate",
       lambda b: "nothing here measures either" in b["novelty_basis"]),
      ("What served the answer is shown with it", lambda b: b["ai_provenance"]["served_by"]
       and "native floor" in b["what_this_is"])]),
    ("ScienceHub", "/api/v1/science/experiment-design", "State a hypothesis",
     {"hypothesis": "made up", "methodology": "experimental", "domain": "biology"},
     [("a draft study design composed by the model (or the floor)", lambda b: "study design draft" in b["what_this_is"]),
      ("seen through the methodology you choose", lambda b: b["methodology"] == "experimental"),
      ("No study is run or checked here", lambda b: b["sources_retrieved"] == 0)]),
    ("ScienceHub", "/api/v1/science/literature", "Pose a research question - you get a themed outline",
     {"research_question": "made up?", "domain": "biology"},
     [("in-house", _in_house), ("no search or review is run here",
                                 lambda b: b["sources_retrieved"] == 0 and "no search or review was run" in b["what_this_is"])]),
    ("ScienceHub", "/api/v1/science/synthesise", "Pose a research question - you get a structured draft",
     {"research_question": "made up?", "domain": "biology", "methodology": "experimental"},
     [("in-house", _in_house), ("with no sources retrieved", lambda b: b["sources_retrieved"] == 0),
      ("seen through the methodology you choose as a lens", lambda b: b["methodology_label"].startswith("lens:"))]),
]


def _typed_sentences():
    """Each DomainTool's description on the five pages, as the page types it (tags and expressions taken out)."""
    out = []
    for page in ("CareHub", "EmploymentHub", "LawHub", "ReligionHub", "ScienceHub"):
        src = _read(SRC / f"pages/domains/{page}.tsx")
        for m in re.finditer(r"<DomainTool\b(.*?)\n\s*/>", src, re.S):
            blk = m.group(1)
            ep = re.search(r'endpoint="([^"]+)"', blk).group(1)
            d = re.search(r"description=\{<>(.*?)</>\}", blk, re.S)
            t = re.sub(r"\{[^{}]*(\{[^{}]*\}[^{}]*)*\}", " ", d.group(1)) if d else ""
            t = re.sub(r"<[^>]+>", "", t).replace("&amp;", "&").replace("\u2014", "-")
            out.append((page, ep, re.sub(r"\s+", " ", t).strip()))
    return out


def test_fu2112_each_domain_forms_typed_sentence_is_listed_with_the_route_behaviour_it_states_and_driven():
    """FU-2112 (P5.10). ACCEPT (its second form): each typed sentence is listed with the route behaviour it states, and
    a guard drives the route against it.
    L1 the list is every DomainTool on the five pages that type a sentence, one entry each, and no other (a form added,
       or a sentence rewritten so it no longer opens as listed, fails here until it is listed);
    L2 each clause the list holds is words of its sentence;
    L3 each route is driven with what its form sends, and each clause's check holds on the route's answer."""
    from fastapi.testclient import TestClient
    from agentic_core.app_mvp import app
    typed = _typed_sentences()
    assert len(typed) == len(SENTENCES) == 21, len(typed)
    for (page, ep, text), (lpage, lep, opening, _body, clauses) in zip(typed, SENTENCES):
        assert (page, ep) == (lpage, lep), (page, ep, lpage, lep)
        assert text.startswith(opening), (ep, text[:80])
        for clause, _chk in clauses:
            assert clause in text, (ep, clause)
    c = TestClient(app)
    failed = []
    for page, ep, _o, body, clauses in SENTENCES:
        r = c.post(ep, json=body)
        assert r.status_code == 200, (ep, r.status_code, r.text[:300])
        b = r.json()
        for clause, chk in clauses:
            try:
                ok = chk(b)
            except (KeyError, TypeError, IndexError) as e:
                ok = False
                clause = f"{clause} ({type(e).__name__}: {e})"
            if not ok:
                failed.append((page, ep, clause))
    assert failed == [], failed
