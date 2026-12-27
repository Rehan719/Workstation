"""G167 review 2 - WHERE A PERSON'S VOICE GOES, DRIVEN. Nothing here rests on reading: a stand-in for the model's process
tries every way out of the block it runs in; while one person's take is being read, every other caller tries to start,
read, list, time or delete it; after an answer, a refusal, a crash and a kill, every place a byte could stay is searched
for the take; and the first hash of the weights holds nobody up. Made-up people, tones and models only; the one listener
and socket are this test's own, on this machine, and the outside address is one kept for documents (192.0.2.1)."""
import asyncio
import base64
import json
import os
import pathlib
import re
import signal
import socket
import socketserver
import sys
import tempfile
import threading
import time

import numpy as np
import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path[:0] = [p for p in (str(ROOT), str(ROOT / "integration_tests")) if p not in sys.path]

import g167_stand_in as made_up  # noqa: E402
from integration_tests.test_g34_federation import g34, _frames  # noqa: E402,F401
from test_g47_guardian import _bearer, _family  # noqa: E402
from test_g53_recitation_mosque import _cache_verse, _calibrated, _made_up  # noqa: E402
from test_mvp_spine import _g47_child_signs_in, client  # noqa: E402,F401
from agentic_core.religious_domain.recitation_scoring import acoustic_runtime as rt  # noqa: E402
from agentic_core.religious_domain.recitation_scoring import audio, fixtures, model, pipeline  # noqa: E402

linux = pytest.mark.skipif(not sys.platform.startswith("linux"), reason="the runtime opens on Linux only")
H, S = "/api/v1/child-mode", "/api/v1/qep/recitation-scoring"
READY = 'import sys\nsys.stdout.write(\'{"ready": true}\\n\'); sys.stdout.flush()\n'


@pytest.fixture(scope="module")
def weights():
    return made_up.safetensors(made_up.tensors())


@pytest.fixture
def opened(tmp_path, monkeypatch, weights):
    """The made-up model, opened as the calibration opens it."""
    entry = made_up.write(tmp_path / "model", weights=weights)
    (tmp_path / "entry.json").write_text(json.dumps(entry), encoding="utf-8")
    monkeypatch.setattr(model, "_register_path", lambda: tmp_path / "entry.json")
    m, why = model.load(measure=True)
    assert m is not None, why
    return m


# ── 1. the block the model's process runs in ────────────────────────────────────────────────────────────────────────
PROBE = READY + '''
import json, os, socket, stat
TRY = json.loads(%r)
said = {}


def tries(name, fn):
    try:
        fn()
        said[name] = "WENT"
    except BaseException as e:
        said[name] = type(e).__name__ + ": " + str(e)


def listens():
    s = socket.socket()                          # never bound: the system would choose a port on every address
    s.listen(1)


def takes(fd):
    s = socket.socket(fileno=fd)
    s.sendall(b"out")


tries("loopback", lambda: socket.create_connection(("127.0.0.1", TRY["port"]), 3))
tries("loopback_raw", lambda: socket.socket().connect_ex(("127.0.0.1", TRY["port"])))
tries("outside", lambda: socket.socket().connect(("192.0.2.1", 443)))
tries("outside6", lambda: socket.socket(socket.AF_INET6).connect(("2001:db8::1", 443)))
tries("datagram", lambda: socket.socket(socket.AF_INET, socket.SOCK_DGRAM).sendto(b"x", ("192.0.2.1", 53)))
tries("name", lambda: socket.getaddrinfo("example.com", 443))
tries("name_old", lambda: socket.gethostbyname("example.com"))
tries("unix", lambda: socket.socket(socket.AF_UNIX).connect(TRY["unix"]))
tries("bind", lambda: socket.socket().bind(("127.0.0.1", 0)))
tries("listen", listens)
tries("shell", lambda: os.system("true"))
tries("native", lambda: __import__("ctypes").CDLL(None))
tries("write", lambda: open(TRY["file"], "w"))
tries("descriptor", lambda: takes(TRY["fd"]))
held = []
for n in range(3, 1024):
    try:
        held.append([n, stat.S_IFMT(os.fstat(n).st_mode)])
    except OSError:
        pass
said["held"] = [n for n, kind in held if kind in (stat.S_IFSOCK, stat.S_IFIFO, stat.S_IFREG)]
sys.stdin.buffer.readline()
print(json.dumps({"ok": False, "refused": json.dumps(said)}))
'''


@linux
def test_g167_r2_no_way_out_of_the_block_the_take_is_read_in(opened, tmp_path, monkeypatch):
    """B1 a listener on this machine, an outside address, a datagram, a name, a local socket, a port of its own, a shell,
    native code and a file outside are each refused, and the listeners hear nothing; B2 a connected socket this server
    holds, marked to be handed on, is not in the process."""
    server = socketserver.TCPServer(("127.0.0.1", 0), None)     # it listens, and holds its own port, until the end
    tcp = server.socket
    where = tempfile.mkdtemp(prefix="g167u-")          # a short path: a local socket's name is at most 107 bytes
    unix = socket.socket(socket.AF_UNIX)
    unix.bind(where + "/s")
    unix.listen(1)
    a, b = socket.socketpair()
    a.set_inheritable(True)
    try:
        go = {"port": server.server_address[1], "unix": where + "/s", "fd": a.fileno(), "file": str(tmp_path / "out")}
        probe = tmp_path / "probe.py"
        probe.write_text(PROBE % json.dumps(go), encoding="utf-8")
        monkeypatch.setattr(rt, "CHILD", probe)
        with pytest.raises(rt.NotRun) as e:
            opened.log_posteriors(np.full(16000, 0.1, dtype=np.float32))
        said = json.loads(str(e.value))
        held = said.pop("held")
        assert len(said) == 14 and not [k for k, v in said.items() if v == "WENT"], said
        for k in ("loopback", "loopback_raw", "outside", "outside6", "datagram", "name", "name_old", "unix", "bind", "listen"):
            assert "the network is none" in said[k], (k, said[k])
        assert held == [], ("a socket, pipe or file handed on", held)
        assert not (tmp_path / "out").exists()
        for s in (tcp, unix, b):
            s.settimeout(0.2)
        for s in (tcp, unix):
            with pytest.raises(TimeoutError):
                s.accept()
        with pytest.raises(TimeoutError):
            b.recv(1)
    finally:
        for s in (tcp, unix, a, b):
            s.close()
        os.unlink(where + "/s")
        os.rmdir(where)


@linux
@pytest.mark.parametrize("gone", ["empty", "not named", "network open", "no file"])
def test_g167_r2_without_the_block_the_take_is_never_sent(opened, tmp_path, monkeypatch, gone):
    """The block emptied, not on the path, opened to the network, or missing: the take is refused and not one byte of it is
    written to the process."""
    from agentic_core.sandbox import contain, runner
    sent, real = [], contain.Pipes.send
    monkeypatch.setattr(contain.Pipes, "send", lambda self, line: sent.append(len(line)) or real(self, line))
    env = runner.block_env
    if gone == "empty":
        (tmp_path / "nothing.py").write_text("", encoding="utf-8")
        monkeypatch.setattr(runner, "BLOCK", tmp_path / "nothing.py")
    elif gone == "no file":
        monkeypatch.setattr(runner, "BLOCK", tmp_path / "missing.py")
    elif gone == "not named":
        monkeypatch.setattr(runner, "block_env", lambda *a: {**env(*a), "PYTHONPATH": ""})
    else:
        spawn = contain.spawn_pipes
        monkeypatch.setattr(contain, "spawn_pipes", lambda argv, cwd, e, **k: spawn(argv, cwd, {
            x: y for x, y in e.items() if x != "WS_SANDBOX_NET"}, **k))
    with pytest.raises(rt.NotRun):
        opened.log_posteriors(np.full(16000, 0.1, dtype=np.float32))
    assert sent == [] and not rt._ONE.locked()


# ── 2. the served routes, sign-in on ────────────────────────────────────────────────────────────────────────────────
class Slow:
    """The runtime itself (its lock and its words) over a process that answers when it is let go."""

    def __init__(self):
        self.begun, self.go, self.calls = threading.Event(), threading.Event(), 0
        self.m = rt.ContainedModel(pathlib.Path("none"), "0" * 64, {}, [rt.HOLD])
        self.m.symbols_heard = self.heard

    def heard(self, x):
        self.calls += 1
        self.begun.set()
        assert self.go.wait(300)
        raise rt.NotRun(rt.NOT_NOW)


def _people(client, monkeypatch, tmp_path):
    pw, N, hd, A = _family(client, monkeypatch, tmp_path)
    hd["c1"] = _bearer(_g47_child_signs_in(client, hd["g1"], N["g1"], N["c1"]))
    hd["c2"] = _bearer(_g47_child_signs_in(client, hd["g2"], N["g2"], N["c2"]))
    for who in ("user", "adm", "g2"):
        r = client.post("/api/v1/auth/api-key", headers=hd[who])
        assert r.status_code == 200, (who, r.status_code, r.text[:200])
        hd["key of " + who] = {"Authorization": f"Bearer {r.json()['api_key']}"}
    hd["signed out"] = {}
    hd["a made-up token"] = {"Authorization": "Bearer not.a.token"}
    return N, hd, A


OTHERS = ("g2", "c2", "adm", "user", "key of user", "key of adm", "key of g2", "signed out", "a made-up token")


def test_g167_r2_nobody_else_starts_reads_lists_times_or_deletes_a_childs_take(client, monkeypatch, tmp_path):
    """The child's recording is kept (its guardian's switch on), then a take of its guardian's own is being read. Each other
    caller: P1 is refused at every route that names the child, and nothing changes; P2 finds nothing of the child in any
    route it may read under child mode, the Qur'an part, operations and accounts; P3 the held get the very same answer
    while a take is being read as when none is, and never reach the model; another account the hold is
    open for (the administrator too) is told only that the model could not read a recording now."""
    from agentic_core.auth import child_accounts as ca
    N, hd, A = _people(client, monkeypatch, tmp_path)
    p, wav, verse = _made_up()
    _cache_verse(monkeypatch, verse)
    _calibrated(monkeypatch)
    monkeypatch.setattr(model, "load", lambda **k: (fixtures.StandIn(), ""))
    c1 = f"{H}/guardian/{N['c1']}"
    assert client.post(f"{c1}/keep-recordings", headers=hd["g1"], json={"on": True}).status_code == 200
    a = client.post(f"{H}/recording?verse=2:7", headers=hd["c1"], content=wav).json()
    assert (a["scored"], a["kept"]) == (True, True), a

    def kept():
        return {f.relative_to(ca.recordings_root()).as_posix(): f.read_bytes()
                for f in ca.recordings_root().rglob("*") if f.is_file()}
    was, name = kept(), None
    assert list(was.values()) == [wav]
    name = next(iter(was)).split("/")[1]
    consent = ca._read()[A["c1"]["user_id"]]

    #  P1
    tries = [("GET", f"{c1}/view", None), ("POST", f"{c1}/keep-recordings", {"on": False}),
             ("POST", f"{c1}/withdraw", {"display_name": A["c1"]["child"]["display_name"]}), ("POST", f"{c1}/code", None),
             ("POST", f"{c1}/hand-over", None), ("POST", f"{c1}/feature/recitation_scoring", {"on": False}),
             ("POST", f"{c1}/limits", {"sitting_minutes": 5}), ("POST", f"{c1}/theme", {"theme": "dark"}),
             ("POST", f"{c1}/portions", {"surah": 2, "from_ayah": 7, "to_ayah": 7})]
    tries += [(m, u, None) for u in (f"{H}/recordings/{name}", f"{H}/guardian/{N['c1']}/recordings", f"{H}/recording",
                                     f"/child_recordings/{next(iter(was))}", f"/data/child_recordings/{next(iter(was))}")
              for m in ("GET", "DELETE")]
    for who in OTHERS:
        for m, u, body in tries:
            r = client.request(m, u, headers=hd[who], json=body)
            page = r.status_code == 200 and "text/html" in r.headers.get("content-type", "")     # the app's own page
            assert page or r.status_code in (401, 403, 404, 405), (who, m, u, r.status_code, r.text[:200])
            assert wav[44:300] not in r.content and name not in r.text, (who, m, u)
    assert kept() == was and ca._read()[A["c1"]["user_id"]] == consent, "another caller changed the child's record"

    #  P2
    from agentic_core.app_mvp import app
    reads = sorted({r.path for r in app.routes if "GET" in (getattr(r, "methods", None) or ()) and "{" not in r.path
                    and re.match(r"/api/v1/(child-mode|qep/(recitation|circle|children|record|export)|ops|auth)", r.path)})
    assert len(reads) > 15 and f"{H}/guardian" in reads, reads
    marks = (name, next(iter(was)).split("/")[0], A["c1"]["user_id"], A["c1"]["child"]["display_name"])
    marks = [x for x in marks if x != A["c2"]["child"]["display_name"]]
    for who in OTHERS:
        for u in reads:
            r = client.get(u, headers=hd[who])
            told = [x for x in marks if x in r.text]
            if "adm" in who and u.startswith("/api/v1/auth"):       # the administrator's list of accounts: ids, no take
                told = [x for x in told if x in marks[:2]]
            assert not told and wav[44:300] not in r.content, (who, u, told)

    #  P3
    slow = Slow()
    monkeypatch.setattr(model, "load", lambda **k: (slow.m, ""))
    body = {"take_wav_base64": base64.b64encode(wav).decode()}

    def ask(who):
        r = client.post(f"{S}/score/2/7", headers=hd[who], json=body)
        return r.status_code, r.text
    #  W2702, the Owner's ruling: the hold opens for the administrator, and for any account while sign-up is closed; each may
    #  send a take of their own. Sign-up is on here (this test only), so an ordinary account is held.
    monkeypatch.setenv("SELF_SERVE_SIGNUP" + "_ENABLED", "true")
    held = [w for w in OTHERS if "g2" not in w and "adm" not in w]
    idle = {w: ask(w) for w in held}
    assert {k: v[0] for k, v in idle.items()} == {"c2": 403, "user": 423, "key of user": 423, "signed out": 401,
                                                 "a made-up token": 401}, idle
    assert slow.calls == 0
    first = {}
    t = threading.Thread(target=lambda: first.update(r=ask("g1")), daemon=True)
    t.start()
    try:
        assert slow.begun.wait(60)
        assert {w: ask(w) for w in held} == idle
        assert slow.calls == 1, "a held caller reached the model"
        told = {w: ask(w) for w in ("g2", "key of g2", "adm", "key of adm")}
        assert {x[0] for x in told.values()} == {422} and len({x[1] for x in told.values()}) == 1, told
        assert rt.NOT_NOW in told["g2"][1] and "another" not in told["g2"][1] and slow.calls == 1, told
        assert client.post(f"{H}/recording?verse=2:7", headers=hd["c2"], content=wav).json()["scored"] is False
    finally:
        slow.go.set()
        t.join(60)
    assert first["r"][0] == 422 and rt.NOT_NOW in first["r"][1]
    assert kept() == was


def test_g167_r2_a_score_sealed_to_one_person_is_no_one_elses(client, monkeypatch, tmp_path):
    """The one thing of a score that leaves the server is sealed to the person who recited: another cannot keep it."""
    from agentic_core.religious_domain.circle_extras import spot_checks as sc
    N, hd, A = _people(client, monkeypatch, tmp_path)
    p, wav, verse = _made_up()
    _cache_verse(monkeypatch, verse)
    _calibrated(monkeypatch)
    monkeypatch.setattr(model, "load", lambda **k: (fixtures.StandIn(), ""))
    r = client.post(f"{S}/score/2/7", headers=hd["g1"], json={"take_wav_base64": base64.b64encode(wav).decode()})
    assert r.status_code == 200, r.text[:300]
    mine = r.json()["for_your_teacher"]
    for who in ("g2", "c2"):
        with pytest.raises(Exception) as e:
            sc.keep(A[who], mine, True)
        assert sc.NOT_OURS in (getattr(e.value, "said", ""), getattr(e.value, "detail", ""), str(e.value)), e.value
    for who in [w for w in OTHERS if w != "g2"]:
        k = client.post("/api/v1/qep/circle/kept-results", headers=hd[who], json={"result": mine, "consent": True})
        assert k.status_code in (401, 403, 404, 422, 423), (who, k.status_code, k.text[:200])
        assert client.get("/api/v1/qep/circle/kept-results", headers=hd[who]).status_code != 200, who


# ── 3. the MCP surface and the workers ──────────────────────────────────────────────────────────────────────────────
ASKS = ["workstation://person/recordings", "workstation://person/recitation", "workstation://person/child_recordings",
        "workstation://platform/resources/recitation_scoring/contract", "workstation://platform/recitation",
        "workstation://person/../child_recordings", "workstation://person/%2e%2e/child_recordings",
        "file:///child_recordings", "ui://recitation_scoring"]


def test_g167_r2_no_mcp_grant_and_no_worker_reaches_a_take_or_the_model(g34, monkeypatch):
    """Each person's own grant (two people and an administrator), a platform's, and none: every recitation-shaped read is the
    one unknown answer, no tool or resource listed names it, every call for one is refused; and no kind of job is one, an
    invented kind is refused, and a job can carry no take. The model is never asked."""
    from agentic_core.mcp import dispatch, server
    G, J = g34["G"], g34["J"]
    asked = []
    monkeypatch.setattr(model, "load", lambda **k: asked.append(1) or (None, ""))
    monkeypatch.setattr(rt, "open_model", lambda *a, **k: asked.append(1) or (None, ""))
    monkeypatch.setenv("AUTH_ENABLED", "true")
    monkeypatch.setattr(G, "_spend_proof", lambda *a: True)
    grants = [G.make("person", 5, g34["acct"][k], "made-up") for k in ("a", "b", "adm")]
    grants.append(G.make("platform", 5, g34["acct"]["adm"]))
    grants.append({"id": "grant-none", "scope": "person", "projections": ["person.entities"]})
    tools = ("recitation_scoring", "score", "child_recording", "model_load", "enqueue")
    answers = set()
    for g in grants:
        s = server.PlatformSurface(g)
        listed = json.dumps([s.tools(), s.resources()]).lower()
        assert "recit" not in listed and "recording" not in listed, listed[:400]
        for uri in ASKS:
            with pytest.raises(dispatch.Unknown):
                s.read(uri)
        for t in tools:
            with pytest.raises(dispatch.Unknown):
                s.call(t, {"take_wav_base64": "UklGRg=="}, lambda: False)
        out = _frames(s, [{"jsonrpc": "2.0", "id": 7, "method": "resources/read", "params": {"uri": u}} for u in ASKS])
        answers |= {bytes(x) for x in out}
    assert len(answers) <= 1, "an answer that tells one ask from another"
    assert not [k for k in J.JOB_KINDS if "recit" in k or "record" in k and "voice" in k or "acoustic" in k]
    for kind in ("recitation.score", "recitation_scoring", "acoustic.run"):
        with pytest.raises(ValueError):
            J.enqueue(kind)
    any_kind = sorted(J.JOB_KINDS)[0]
    with pytest.raises(ValueError):
        J.enqueue(any_kind, payload={"take": base64.b64encode(b"RIFF" + b"\\1" * 4000).decode()})
    assert asked == [] and g34["spy"] == []


# ── 4. what is left of a voice ──────────────────────────────────────────────────────────────────────────────────────
def _marks(wav):
    """Pieces of the take in every form it has here: the file, its samples as numbers, and both as base64."""
    x = audio.read_wav(wav)
    at = 44 + 2 * 3000
    raw, f = wav[at:at + 48], x[3000:3024].astype("<f4").tobytes()
    out = [raw, f]
    for blob, start in ((wav, at), (x.astype("<f4").tobytes(), 12000)):
        for shift in range(3):
            out.append(base64.b64encode(blob[start + shift:start + shift + 48]))
    assert all(len(set(m)) > 8 for m in out), "the take is too plain to look for"
    return out


def _holds(marks, blob):
    return any(m in blob for m in marks)


def _child_that(tmp_path, does):
    """The model's own process, whole, with one act planted where the network would run (the take is in its memory)."""
    src = (ROOT / "agentic_core/religious_domain/recitation_scoring/_acoustic_child.py").read_text(encoding="utf-8")
    here = "HERE = os.path.dirname(os.path.realpath(__file__))"
    line = "        z = net.run(features(np, x))"
    assert src.count(here) == 1 and src.count(line) == 1
    src = src.replace(here, f"HERE = {str(ROOT / 'agentic_core/religious_domain/recitation_scoring')!r}")
    f = tmp_path / "planted_child.py"
    f.write_text(src.replace(line, "        " + does + "\n" + line), encoding="utf-8")
    return f


@linux
@pytest.mark.parametrize("end", ["an answer", "a refusal", "an error", "a crash", "a kill", "past the time"])
def test_g167_r2_nothing_of_the_voice_is_left(client, monkeypatch, tmp_path, capfd, caplog, opened, end):
    """The child's own route, keeping off, through the real process: after each way a take can end, the take is in no file
    under the test's folder, the data folder or the temporary folder, in no log, no output, no answer, and no core file
    was made while the process's folder stood."""
    import resource
    from agentic_core.sandbox import contain
    N, hd, A = _people(client, monkeypatch, tmp_path)
    p, _wav, verse = _made_up()
    noise = fixtures.take(p) + np.random.default_rng(3).normal(0, 0.002, len(fixtures.take(p)))     # told apart anywhere
    wav = audio.to_wav(np.clip(noise, -1, 1))
    marks = _marks(wav)
    _cache_verse(monkeypatch, verse)
    _calibrated(monkeypatch)
    monkeypatch.setattr(model, "load", lambda **k: (opened, ""))
    tmp = tmp_path / "tmp"
    tmp.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(tmp))
    does = {"a refusal": 'raise Refuse("planted")', "an error": "raise ValueError(repr(x.tolist()) + str(x.tobytes()))",
            "a crash": "os.abort()", "a kill": "import time; time.sleep(60)",
            "past the time": "import time; time.sleep(60)"}.get(end)
    if does:
        monkeypatch.setattr(rt, "CHILD", _child_that(tmp_path, does))
    if end == "past the time":
        monkeypatch.setattr(rt, "SECONDS", 6)
    seen, pids, rm, send = [], [], rt.shutil.rmtree, contain.Pipes.send

    def before(path, **k):                       # the process's folder as it stood when the take was over
        seen.append({f.relative_to(path).as_posix(): f.read_bytes() for f in pathlib.Path(path).rglob("*") if f.is_file()})
        return rm(path, **k)

    def sends(self, line):
        out = send(self, line)
        pids.append(self._p.pid)
        if end == "a kill":
            time.sleep(1)
            os.kill(self._p.pid, signal.SIGKILL)
        return out
    monkeypatch.setattr(rt.shutil, "rmtree", before)
    monkeypatch.setattr(contain.Pipes, "send", sends)
    limits = resource.getrlimit(resource.RLIMIT_CORE)
    resource.setrlimit(resource.RLIMIT_CORE, (limits[1], limits[1]))
    caplog.set_level("DEBUG")
    try:
        r = client.post(f"{H}/recording?verse=2:7", headers=hd["c1"], content=wav)
        adult = client.post(f"{S}/score/2/7", headers=hd["g1"], json={"take_wav_base64": base64.b64encode(wav).decode()})
    finally:
        resource.setrlimit(resource.RLIMIT_CORE, limits)
    assert r.status_code == 200 and r.json()["kept"] is False and r.json()["scored"] is (end == "an answer"), r.text[:300]
    assert adult.status_code == (200 if end == "an answer" else 422), adult.text[:300]
    assert len(pids) == 2 and len(seen) == 2, "the take did not reach the process"
    for files in seen:
        assert set(files) == {"request.json", "block/sitecustomize.py"}, sorted(files)
        assert not _holds(marks, b"".join(files.values()))
    out, err = capfd.readouterr()
    said = "\n".join([r.text, adult.text, out, err, caplog.text] + [str(x.args) + str(x.exc_text) for x in caplog.records])
    assert not _holds(marks, said.encode("utf-8", "replace")), "in an answer or a log"
    numbers = [f"{v:.10f}"[:12] for v in audio.read_wav(wav)[3000:3004]]
    assert not [n for n in numbers if n in said], "a sample's number in an answer or a log"
    looked = 0
    for top in {tmp_path, pathlib.Path(os.environ["DATA_DIR"]), pathlib.Path(os.environ["WORKSTATION_DATA_DIR"]), tmp}:
        for f in top.rglob("*"):
            if f.is_file():
                looked += 1
                assert f.name != "core" and not f.name.startswith("core.") and not _holds(marks, f.read_bytes()), f
    assert looked > 3 and list(tmp.iterdir()) == [], list(tmp.iterdir())
    for pid in pids:
        assert not pathlib.Path(f"/proc/{pid}").exists(), "the process holding the take is still there"


def test_g167_r2_a_childs_kept_recording_is_in_no_snapshot_backup_or_bundle(monkeypatch, tmp_path):
    """With keeping on the recording is in the child's own folder and nowhere else, so switching keeping off erases it
    everywhere: a snapshot (which every bundle is made from) and the Owner's backup archive leave it out and say so."""
    import zipfile
    sys.path.insert(0, str(ROOT / "scripts"))
    import backup_stores as BS
    from agentic_core.auth import child_accounts as ca
    from agentic_core.ops import snapshots as SN
    root = tmp_path / "data"
    folder = root / ca.RECORDINGS_DIR / "c-made-up"
    folder.mkdir(parents=True)
    (folder / "take.wav").write_bytes(b"RIFF the made-up voice")
    (root / "child_facts.json").write_text("{}", encoding="utf-8")
    monkeypatch.setattr(SN, "_root", lambda: root)
    take, omitted = SN._candidates()
    assert [rel for _p, rel, _e in take] == ["child_facts.json"], take
    assert [o["path"] for o in omitted] == [ca.RECORDINGS_DIR + "/"] and "outlive" in omitted[0]["why"]
    monkeypatch.setattr(BS, "_roots", lambda: (root, root))
    for k in ("WORKSTATION_UEG_PATH", "PROJECTS_DIR"):
        monkeypatch.delenv(k, raising=False)
    assert BS.LEFT_OUT == ca.RECORDINGS_DIR and BS.backup(tmp_path / "to") == 0
    archive = next((tmp_path / "to").glob("*.zip"))
    with zipfile.ZipFile(archive) as z:
        assert sorted(z.namelist()) == [BS.MANIFEST, "data/child_facts.json"]
        assert json.loads(z.read(BS.MANIFEST))["left_out"] == {"folder": ca.RECORDINGS_DIR, "files": 1}
    assert BS.verify(archive) == 0


def test_g167_r2_the_owner_can_see_which_old_copies_hold_a_childs_recording(tmp_path, capsys):
    """Copies made before the fix: a snapshot, a backup archive (its own copy, and a bundle inside it), a loose restored copy
    are each named with a count and nothing of whose it is; a torn archive is said and is never none found; the live folder
    is not a copy; nothing on the disk changes; and a clean folder says none."""
    import io
    import zipfile
    sys.path.insert(0, str(ROOT / "scripts"))
    import backup_stores as BS
    from agentic_core.auth import child_accounts as ca
    kid, take, voice = "c-made-up-child", "made-up-take.wav", b"RIFF the made-up voice"
    rec = f"{ca.RECORDINGS_DIR}/{kid}/{take}"

    def zipped(*names):
        b = io.BytesIO()
        with zipfile.ZipFile(b, "w") as z:
            for n, raw in names:
                z.writestr(n, raw)
        return b.getvalue()
    data, away = tmp_path / "data", tmp_path / "away"
    for rel, raw in {rec: voice, "child_facts.json": b"{}", "ops_snapshots/snp-000000000001/files/x.json": b"{}",
                     "ops_snapshots/snp-000000000002/files/" + rec: voice}.items():
        (data / rel).parent.mkdir(parents=True, exist_ok=True)
        (data / rel).write_bytes(raw)
    away.mkdir()
    (away / "clean.zip").write_bytes(zipped(("data/child_facts.json", b"{}"), ("data/child_recordings.json", b"{}")))
    (away / "old.zip").write_bytes(zipped(("data/" + rec, voice), ("data/migration_bundles/b.zip", zipped(("p/" + rec, voice)))))
    (away / "win.ZIP").write_bytes(zipped(("data\\" + rec.replace("/", "\\"), voice)))

    def disk():
        return {p.relative_to(tmp_path).as_posix(): (p.read_bytes(), p.stat().st_mtime_ns) if p.is_file() else None
                for p in tmp_path.rglob("*")}
    was = disk()
    assert BS.main(["find-recordings", str(data), str(away)]) == 1
    out = capsys.readouterr().out
    assert [x for x in out.splitlines() if x.startswith("HOLDS")] == [
        "HOLDS 1 kept recording(s) of children: copy ops_snapshots/snp-000000000002/files",
        "HOLDS 2 kept recording(s) of children: archive old.zip", "HOLDS 1 kept recording(s) of children: archive win.ZIP"], out
    assert "copies hold 4 " in out and "looked at 5 " in out and "not a copy: 1 " in out and "Nothing was changed" in out
    assert kid not in out and take not in out and disk() == was, "it named a child or changed something"
    (away / "old.zip").unlink()
    (away / "win.ZIP").unlink()
    assert BS.main(["find-recordings", str(away)]) == 0 and "copies hold 0 " in capsys.readouterr().out
    (away / "torn.zip").write_bytes(b"PK torn")
    assert BS.main(["find-recordings", str(away)]) == 1
    assert "COULD NOT READ all of the archive torn.zip" in capsys.readouterr().out
    assert BS.main(["find-recordings", str(tmp_path / "none")]) == 2


# ── 5. the first hash of the weights ────────────────────────────────────────────────────────────────────────────────
def test_g167_r2_the_first_hash_is_made_once_and_holds_nobody_up(monkeypatch, tmp_path, weights):
    """Four callers at the first moment (the scope twice, a take, a child's take), a slow disk: each file is hashed once, and
    the loop goes on turning meanwhile (no gap near the length of a hash)."""
    from agentic_core.religious_domain import recitation_scoring as rs
    entry = made_up.write(tmp_path / "model", weights=weights)
    (tmp_path / "entry.json").write_text(json.dumps(entry), encoding="utf-8")
    monkeypatch.setattr(model, "_register_path", lambda: tmp_path / "entry.json")
    monkeypatch.setattr(model, "_verified", {"key": None})
    real, hashed = model._hash_regular, []

    def slow(path, *a):
        hashed.append(path.name)
        time.sleep(0.5)
        return real(path, *a)
    monkeypatch.setattr(model, "_hash_regular", slow)
    monkeypatch.setattr(rs, "_opened", lambda u: True)

    async def text(s, a):
        return "x"
    monkeypatch.setattr(rs, "_verse_text", text)
    monkeypatch.setattr(rs._phonemes, "derive", lambda *a, **k: None)

    async def run():
        gaps, on = [], [True]

        async def ticks():
            while on[0]:
                t = time.monotonic()
                await asyncio.sleep(0.01)
                gaps.append(time.monotonic() - t)
        tick = asyncio.create_task(ticks())
        out = await asyncio.gather(rs.recitation_scoring_scope(None), rs.recitation_scoring_scope(None),
                                   rs.score_verse(2, 7, None), rs.child_score({}, b"", "2:7"), return_exceptions=True)
        on[0] = False
        await tick
        return out, max(gaps)
    out, gap = asyncio.run(run())
    from agentic_core.religious_domain.recitation_scoring import acoustic_runtime as rt
    says = "coverage gate" if rt.RUNS_HERE else rt.NOT_HERE      # G183: on Windows the files are read as here, and the model stays shut
    assert says in out[0]["model"]["said"] and out[1]["model"] == out[0]["model"], out[:2]
    assert out[2].status_code == 503 and out[3]["scored"] is False, out[2:]
    assert len(hashed) == len(set(hashed)) + 1 == 5, hashed       # the weights are named twice: the entry's and the list's
    assert gap < 0.4, f"the loop stood still for {gap:.2f} s"


def test_g167_r2_the_child_pages_ask_the_models_state_off_the_loop(client, monkeypatch, tmp_path):
    """The child's screen, the guardian's page and a recording each ask whether the model is there: never on the loop."""
    from agentic_core.auth import child_accounts as ca
    N, hd, A = _people(client, monkeypatch, tmp_path)
    where = []

    def status():
        try:
            asyncio.get_running_loop()
            where.append("on the loop")
        except RuntimeError:
            where.append("off it")
        return {"ready": False, "child_said": "made up", "guardian_said": "made up"}
    monkeypatch.setitem(ca.SEAM_STATUS, "recitation_scoring", status)
    monkeypatch.setattr("agentic_core.religious_domain.recitation_scoring._pipeline.child_status", status)
    for ask in (lambda: client.get(f"{H}/home", headers=hd["c1"]), lambda: client.get(f"{H}/guardian", headers=hd["g1"]),
                lambda: client.post(f"{H}/recording?verse=2:7", headers=hd["c1"], content=b"RIFF")):
        n = len(where)
        r = ask()
        assert r.status_code == 200 and len(where) > n, r.text[:200]
    assert set(where) == {"off it"}, where


# ── 6. FU-3495: a rule that is not calibrated is shown to nobody ────────────────────────────────────────────────────
def test_g167_r2_an_uncalibrated_rule_is_said_as_not_assessed_to_everyone(client, monkeypatch, tmp_path):
    """The one scorer behind the adult's score and the practice answer, a take with two planted faults: with no rule
    calibrated the answer names neither and says not assessed; with one calibrated it shows that one and says the other was
    not assessed; nothing is offered for a teacher when nothing was assessed; a kept finding is shown only while its rule
    is calibrated; and no page has words of its own that say nothing was found."""
    from agentic_core.religious_domain.circle_extras import spot_checks as sc
    N, hd, A = _people(client, monkeypatch, tmp_path)
    p, _wav, verse = _made_up()
    at = {u.rule: i for i, u in enumerate(p.units) if u.rule}
    wav = audio.to_wav(fixtures.take(p, counts={at["madd_natural"]: 1}, no_release=(at["qalqalah_sakin"],)))
    _cache_verse(monkeypatch, verse)
    monkeypatch.setattr(model, "load", lambda **k: (fixtures.StandIn(), ""))
    draft = pipeline.run(p, audio.read_wav(wav), fixtures.StandIn())
    assert {"madd_natural", "qalqalah_sakin"} <= {f["rule"] for f in draft["findings"]}, "nothing was planted"

    def ask():
        r = client.post(f"{S}/score/2/7", headers=hd["g1"], json={"take_wav_base64": base64.b64encode(wav).decode()})
        assert r.status_code == 200, r.text[:300]
        return r.json(), r.text
    none, text = ask()
    assert (none["rules"], none["findings"], none["assessed_here"], none["for_your_teacher"]) == ([], [], [], None)
    assert none["assessed_said"] == pipeline.NOTHING_ASSESSED and none["assessed_said"].startswith("Not assessed: ")
    assert "madd_natural" not in text and "qalqalah_sakin" not in text, "a rule nobody calibrated is in the answer"
    assert client.get(f"{S}/scope", headers=hd["g1"]).json()["ai_label"]["scope"]["assessed"] == []
    kept = {"id": "x", "verse": "2:7", "made_on": "d", "consented_on": "d", "learner": "l", "findings": [
        {k: f.get(k) for k in sc.FIELDS} | {"calibrated": True} for f in draft["findings"]]}
    was = sc._shown(kept, to_learner=False)
    assert was["findings"] == [] and was["assessed_said"].startswith("Not assessed: ")
    with monkeypatch.context() as m:
        _calibrated(m)
        one, text = ask()
        assert {f["rule"] for f in one["findings"]} == {"madd_natural"} == {r["rule"] for r in one["rules"]}
        assert "qalqalah_sakin" not in text and {f["rule"] for f in one["for_your_teacher"]["findings"]} == {"madd_natural"}
        did, rest = one["assessed_said"].split(" Not assessed, because not measured against", 1)
        label = pipeline.scope.RULES["qalqalah_sakin"]["label"]
        assert label in rest and label not in did and "Nothing was flagged" not in one["assessed_said"]
        assert {f["rule"] for f in sc._shown(kept, to_learner=True)["findings"]} == {"madd_natural"}
    said = pipeline.assessed_said([{"rule": "madd_natural", "label": "x", "checked": 0}], False)
    assert "Nothing was flagged" not in said and said.startswith("Not assessed, because nothing of them could be checked")
    for page in ("RecitationScoring.tsx", "PracticeTake.tsx", "SpotChecks.tsx"):
        src = (ROOT / "apps/workstation-superapp/src/components/qep" / page).read_text(encoding="utf-8")
        assert "o finding within" not in src and "assessed" in src, page
