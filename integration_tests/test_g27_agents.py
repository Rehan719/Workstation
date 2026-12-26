"""G27 (merged round): OS-03b (W3010), OS-03c (W3011; P15.14, P15.20) and AP-23 (W3322; P17.22; AP-25 folded in).
The agent adapter kit (the stub local endpoint, the acp transport kind, one switch per agent, off, the pinned programs),
the three hosted-agent adapters (offline, admission false), and the ACP client inside OS-03a (session, file policy,
terminal, the engineering cascade's legs).

One guard per absorbed brief (test_w3010_, test_w3011_, test_w3322_). Nothing here connects outward: an in-process
socket spy fails any connection (letting socket.socketpair build its own pair: Windows asyncio needs it), and the agents
run as child processes inside OS-03a's box only, where the network holds the box's own loopback. The legs that start a
real box run only where bubblewrap is present (the Owner's decision C20: the development machine only); elsewhere the
"not evaluable here" refusal is driven instead. Every switch is set by monkeypatch only; the made-up agent is pinned in
the test's own folder; no key exists anywhere in this file."""
from __future__ import annotations

import json
import os
import pathlib
import re
import shutil
import socket
import subprocess
import sys
import threading

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
EXTERNAL = "AI_ALLOW_" + "EXTERNAL"
FIX = ROOT / "integration_tests" / "fixtures" / "interop" / "acp"
Q1 = "What does the readme say? (G27 stub question 1)"
PERSON = {"decided_by_kind": "person", "decided_by": "the Owner at the terminal", "allow": True}
#  PR 490: the box (bubblewrap) and the client's link-free opens (dir_fd, O_NOFOLLOW) are POSIX's alone, so on Windows
#  the product FAILS CLOSED - no agent is launched and no ACP file operation runs, each refusal naming the system. The
#  legs that need them assert the POSIX behaviour where os.name is posix and that explicit refusal otherwise (the
#  pattern of w2808's `posix` flag and test_g58_owner_records.py's platform branch); nothing is skipped.
POSIX = os.name == "posix"
SWITCH_NAMES = ("AGENT_OPENHANDS", "AGENT_OPENCODE", "AGENT_GEMINI_CLI", "AGENT_CODEX_CLI", "AGENT_GROK_BUILD")


@pytest.fixture
def g27(monkeypatch, tmp_path):
    """The data root moved into tmp (undone with the test); a worker that is not the release machine; every agent switch
    and the outside switch off; no in-process connection possible."""
    from agentic_core import config
    from agentic_core.ops import mode as _m
    (tmp_path / "data").mkdir()
    monkeypatch.setitem(config.settings.__dict__, "data_dir", str(tmp_path / "data"))
    monkeypatch.setattr(_m, "record_path", lambda: tmp_path / _m.RECORD_NAME)
    monkeypatch.setenv("WS_LOOP_WORKER", "on")
    monkeypatch.setenv("WS_MACHINE_ROLE", "worker")
    for s in SWITCH_NAMES + (EXTERNAL, "WS_CONTAINED", "WS_SANDBOX_BLOCK"):
        monkeypatch.delenv(s, raising=False)
    spy = []
    _real_connect, _real_connect_ex, _real_pair = socket.socket.connect, socket.socket.connect_ex, socket.socketpair
    _in_pair = threading.local()

    def _pair(*a, **k):
        _in_pair.on = True
        try:
            return _real_pair(*a, **k)
        finally:
            _in_pair.on = False

    def no_connect(self, *a, **k):
        if getattr(_in_pair, "on", False):
            return (_real_connect_ex if k.pop("_ex", False) else _real_connect)(self, *a, **k)
        spy.append(a)
        raise AssertionError("a real connection was attempted")
    monkeypatch.setattr(socket.socket, "connect", no_connect)
    monkeypatch.setattr(socket.socket, "connect_ex", lambda self, *a, **k: no_connect(self, *a, _ex=True, **k))
    monkeypatch.setattr(socket, "socketpair", _pair)
    return {"tmp": tmp_path, "mp": monkeypatch, "spy": spy}


def _serving_helper():
    """The spine's one helper for a server a guard starts (_serving_on_its_own_port, FU-1802): its class read out of
    test_mvp_spine.py and made here, so this file starts no server process itself."""
    text = (ROOT / "integration_tests" / "test_mvp_spine.py").read_text(encoding="utf-8")
    src = "class _serving_on_its_own_port:" + text.split("\nclass _serving_on_its_own_port:", 1)[1].split("\n\n\ndef ", 1)[0]
    ns: dict = {}
    exec(compile(src, "test_mvp_spine.py#_serving_on_its_own_port", "exec"), ns)
    return ns["_serving_on_its_own_port"]


def _box_present() -> bool:
    from agentic_core.sandbox import namespace as NS
    return NS._linux() and NS.bwrap_path() is not None and NS.availability()["available"]


def _folders(tmp):
    box = tmp / "g27_box"
    copy, work, prog, kitf = box / "tree", box / "env", box / "prog", box / "kit"
    for d in (copy, work, prog):
        d.mkdir(parents=True)
    (copy / "README.txt").write_text("the made-up calculator\n", encoding="utf-8")
    shutil.copyfile(str(FIX / "fake_agent.py"), str(prog / "fake_agent.py"))
    return copy, work, prog, kitf


def _made_up_settings():
    """G148: the made-up agents' own settings, known at the made-up release their pins name (an agent whose setting
    names are not known at its pinned version starts nothing)."""
    from agentic_core.adapters.agents import kit
    return kit.ReleaseSettings(version="made up", source="this test", env={"WS_AGENT_BASE_URL": "{stub}/v1"},
                               needs={"address": ("WS_AGENT_BASE_URL",), "telemetry": "it has none",
                                      "update": "it has none"})


def _fixture_agent(hosted=False):
    from agentic_core.adapters.agents import kit
    return kit.Agent(name="fixture_acp", product="the made-up ACP agent", transport="acp", licence="made up",
                     brief="G27's guard", hosted=hosted, settings=_made_up_settings())


def _pins(prog):
    from agentic_core.adapters.agents import kit
    return {"fixture_acp": {"status": "pinned", "version": "made up", "program_sha256": kit.sha256_file(prog / "fake_agent.py")}}


class Scripted:
    """A stand-in agent's stdio (no process): it answers initialize with `version`, session/new with a session, and a
    prompt by making each request of `steps` in turn (waiting for the client's answer to each), then end_turn."""

    def __init__(self, version=1, steps=(), stop="end_turn"):
        self.version, self.steps, self.stop = version, list(steps), stop
        self.q, self.sent, self.answers, self.closed = [], [], [], False
        self.rid, self.pid, self.pending = 500, None, []

    def send(self, b):
        m = json.loads(b)
        self.sent.append(m)
        meth = m.get("method")
        if meth == "initialize":
            self.q.append({"jsonrpc": "2.0", "id": m["id"], "result": {"protocolVersion": self.version}})
        elif meth == "session/new":
            self.q.append({"jsonrpc": "2.0", "id": m["id"], "result": {"sessionId": "s-g27"}})
        elif meth == "session/prompt":
            self.pid, self.pending = m["id"], list(self.steps)
            self._next()
        elif meth is None and "id" in m:
            self.answers.append(m)
            self._next()
        return True

    def _next(self):
        if self.pending:
            method, params = self.pending.pop(0)
            self.rid += 1
            self.q.append({"jsonrpc": "2.0", "id": self.rid, "method": method, "params": params})
        else:
            self.q.append({"jsonrpc": "2.0", "id": self.pid, "result": {"stopReason": self.stop}})

    def read_line(self, timeout):
        if self.q:
            return "line", json.dumps(self.q.pop(0)).encode("utf-8")
        return "timeout", b""

    def close(self):
        self.closed = True
        return {}


def _session(tmp, agent=None, version=1, steps=(), ask_person=None):
    from agentic_core.interop.acp_client import session as S
    copy, work = tmp / "s_tree", tmp / "s_env"
    copy.mkdir(exist_ok=True)
    work.mkdir(exist_ok=True)
    pipes = Scripted(version, steps)
    s = S.Session(agent or _fixture_agent(), pipes, copy=copy, work=work, ask_person=ask_person, read_timeout=1)
    return s, pipes, copy, work


# ═══ W3010 (OS-03b): the adapter kit ════════════════════════════════════════════════════════════════════════════

def test_w3010_every_agent_is_off_a_protected_setting_pinned_by_the_owner_and_a_lead_never_promoted(g27):
    """P15.14 ACCEPT 2 and 3; W3010.
    L1 five agents (the framework, the open ACP agent, three hosted clients), each on a transport the kit runs (cli,
       openhands_sdk, acp: the acp kind is AP-23's rider); each switch AGENT_<NAME> is off by default, among
       contain.SWITCHES (never handed to a contained process) and a protected setting; no tracked file sets one on;
    L2 with its switch off each is refused first, saying so; inside a contained process each is refused before that;
    L3 the pins: four programs of locks/worker/agents.json are pinned (the Owner's sitting G) and none is present
       here; Grok Build is pending, so it is "not installed here"; the framework's own environment lock is pending too; a program whose sha256 is not the pin's is
       refused; the pin file and the locks are protected paths;
    L4 each agent's availability is "lead: not promoted"."""
    from agentic_core.adapters.agents import kit
    from agentic_core.sandbox import contain
    from agentic_core.lab import ext_runner
    assert sorted(kit.AGENTS) == ["codex_cli", "gemini_cli", "grok_build", "opencode", "openhands"]
    assert kit.TRANSPORTS == ("cli", "openhands_sdk", "acp")
    assert {a.name: a.transport for a in kit.AGENTS.values()} == {
        "openhands": "openhands_sdk", "opencode": "acp", "gemini_cli": "acp", "codex_cli": "cli", "grok_build": "cli"}
    prot = json.loads((ROOT / "docs" / "PROTECTED_PATHS.json").read_text(encoding="utf-8"))
    settings = {s["name"] for s in prot["settings"]}
    globs = {p["glob"] for p in prot["paths"]}
    assert set(kit.switches()) == set(SWITCH_NAMES)
    for sw in SWITCH_NAMES:
        assert sw in contain.SWITCHES and sw in settings and contain.forbidden_name(sw), sw
        assert os.environ.get(sw) is None
        with pytest.raises(contain.Refused):
            contain.scrubbed_env(str(g27["tmp"]), {sw: "true"})
    assert {"agentic_core/adapters/**", "agentic_core/interop/**", "locks/worker/**",
            "integration_tests/fixtures/interop/acp/**"} <= globs
    tracked = subprocess.run(["git", "ls-files"], cwd=str(ROOT), capture_output=True, text=True, timeout=120).stdout
    setter = re.compile(r"AGENT_(OPENHANDS|OPENCODE|GEMINI_CLI|CODEX_CLI|GROK_BUILD)[\"']?\s*[:=,]\s*[\"']true[\"']")
    for rel in tracked.splitlines():
        if rel.endswith((".py", ".json", ".yml", ".yaml", ".toml", ".env", ".sh", ".ps1", ".bat", ".cfg", ".ini")) \
                and not rel.startswith("integration_tests/"):
            p = ROOT / rel
            if p.is_file() and p.stat().st_size < 4_000_000:
                assert not setter.search(p.read_text(encoding="utf-8", errors="replace")), rel

    #  L2
    for a in kit.AGENTS.values():
        why = kit.start_refusal(a, program=None)
        assert why == kit.REFUSE_OFF.format(switch=a.switch), (a.name, why)
    g27["mp"].setenv("WS_CONTAINED", "1")
    for a in kit.AGENTS.values():
        g27["mp"].setenv(a.switch, "true")
        assert kit.start_refusal(a, program=None) == kit.REFUSE_CONTAINED
    g27["mp"].delenv("WS_CONTAINED")
    assert kit.start_refusal(kit.Agent("x", "x", "ssh", "x", "x", False), program=None).startswith("refused: ssh")

    #  L3 - the pins (the local agents reach the pin; the hosted are refused at their row first)
    pins = kit.read_pins()
    assert sorted(pins) == sorted(kit.AGENTS)
    #  CHANGED ON PURPOSE by G93 (W3425): the Owner's sitting G (23 Dec 2026) pinned four of the five; exactly these
    #  checksums (the release file's and the program's inside it), and Grok Build pending with none
    assert {n: (p["status"], p["release_sha256"], p["program_sha256"]) for n, p in pins.items()} == {
        "openhands": ("pinned", "dc43ab9a7669d01c5356a050505f2c764e5d48e6b9a0e6f48dc6befba3862eb7", None),
        "opencode": ("pinned", "528ca8f31e1260ac12e3a1898227637fec5254fd0286f0b56dbe740b8ba87217",
                     "e92f7128630d206bd32ae5a8e9adfed106b1c97082ffdc591e742ae6a396d34f"),
        "gemini_cli": ("pinned", "7d3c358a993cb526c96e18d50cbea5428f192f927dd349d5af9fde592ff3771b",
                       "2e1e776ff2f706a0a4f06b53c82cdd1d073e7d72db8c48ee3c01ef42287cf830"),
        "codex_cli": ("pinned", "5e71d014a798f154f0bf569f7b3b580b6506ddc3981fadbe8c7947c9bb8ea008",
                      "046cfe6da4cb02263537141873d63f8a7b457062aabc4a47d99a08c37ccec51b"),
        "grok_build": ("pending", None, None)}
    assert all(p["version"] and p["release_file"] for p in pins.values() if p["status"] == "pinned"), pins
    assert "not present here as a file" in kit.start_refusal(kit.AGENTS["opencode"], program=None)
    why = kit.pin_refusal(kit.AGENTS["grok_build"], None)
    assert "not installed here" in why and "sitting (1)" in why, why
    why = kit.start_refusal(kit.AGENTS["openhands"], program=None)
    assert "environment's lock is pending" in why, why
    assert ext_runner.read_lock(ROOT / "locks" / "worker" / "openhands.txt")["status"] == "pending"
    prog = g27["tmp"] / "prog.bin"
    prog.write_bytes(b"made-up program\n")
    good = {"opencode": {"status": "pinned", "program_sha256": kit.sha256_file(prog)}}
    assert kit.pin_refusal(kit.AGENTS["opencode"], prog, good) is None
    prog.write_bytes(b"made-up program, changed\n")
    assert "not the pinned release" in kit.pin_refusal(kit.AGENTS["opencode"], prog, good)
    link = g27["tmp"] / "prog.link"
    link.symlink_to(prog)
    assert "not present here as a file" in kit.pin_refusal(kit.AGENTS["opencode"], link, good)

    #  L4
    for a in kit.AGENTS.values():
        av = kit.availability(a)
        assert av["state"] == "lead: not promoted" and av["runs_here"] is False, av
    assert g27["spy"] == []


def test_w3010_the_stub_answers_only_what_was_recorded_on_a_loopback_literal_and_the_config_points_only_at_it(g27):
    """W3010: the stub local endpoint and the configuration rule.
    L1 the stub binds a loopback literal only (0.0.0.0, a name, another 127/8 address refused, nothing bound); it
       answers only a recorded question, the stand-in model names no real model; it imports the standard library only
       (it runs inside the box) and so does the launcher;
    L2 each agent's own configuration (stub_config) passes; a URL anywhere but the stub (a provider, another loopback
       port, an https stub), a proxy, a telemetry setting on: each refused before start; no configuration name names a
       key;
    L3 the order: with every other condition met, a configuration off the stub is the refusal said."""
    from agentic_core.adapters.agents import kit, stub_endpoint as SE
    rec = SE.load(str(FIX / "stub_recording.json"))
    for host in ("0.0.0.0", "localhost", "127.0.0.2", "", "::ffff:127.0.0.1", None):
        assert SE.bind_refusal(host), host
    for host in ("0.0.0.0", "localhost"):
        assert SE.serve(host, 1, str(FIX / "stub_recording.json")) == 2, host
    assert SE.bind_refusal("127.0.0.1") is None and SE.bind_refusal("::1") is None
    assert SE.answer_for(rec, {"messages": [{"role": "user", "content": Q1}]}).startswith("STUB-ANSWER-G27-1")
    assert SE.answer_for(rec, {"messages": [{"role": "user", "content": [{"type": "text", "text": Q1}]}]})
    assert SE.answer_for(rec, {"messages": [{"role": "user", "content": "anything else"}]}) is None
    assert SE.answer_for(rec, {"messages": [{"role": "system", "content": Q1}]}) is None
    assert SE.completion("x")["model"] == SE.STUB_MODEL == "ws-stub"
    import ast
    for f in (kit.STUB_FILE, kit.LAUNCHER_FILE):
        tree = ast.parse(f.read_text(encoding="utf-8"))
        mods = {n.module.split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module} | {
            a.name.split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
        assert not mods & {"agentic_core", "requests", "httpx", "urllib3"}, (f.name, mods)
        assert mods <= set(sys.stdlib_module_names) | {"__future__"}, (f.name, mods)

    port = 18089
    for a in kit.AGENTS.values():
        cfg = kit.stub_config(a, port)
        assert kit.config_refusal(a, cfg, port) is None, (a.name, cfg)
        assert not [k for k in cfg if __import__("agentic_core.sandbox.contain", fromlist=["x"]).forbidden_name(k)]
    a = kit.AGENTS["codex_cli"]
    base = kit.stub_config(a, port)
    #  G148: the names are the pinned release's own (openai_base_url), no longer one it does not read
    for bad in ({"openai_base_url": "https://provider.invalid/v1"},
                {"openai_base_url": "http://127.0.0.1:18090/v1"},
                {"openai_base_url": "https://127.0.0.1:18089/v1"},
                {"nested": {"servers": ["http://127.0.0.1:18089/v1", "ws://provider.invalid/x"]}},
                {"HTTPS_PROXY_URL": "http://127.0.0.1:18089"},
                {"CODEX_TELEMETRY": "on"}, {"analytics": True}):
        assert kit.config_refusal(a, dict(base, **bad), port), bad
    assert kit.config_refusal(a, "openai_base_url=x", port)

    #  L3 - every other condition met for a local agent: the configuration is what refuses
    g27["mp"].setenv("AGENT_OPENCODE", "true")
    prog = g27["tmp"] / "opencode.bin"
    prog.write_bytes(b"made-up\n")
    pins = {"opencode": {"status": "pinned", "version": "v2.6.7", "program_sha256": kit.sha256_file(prog)}}
    g27["mp"].setattr(kit.namespace, "availability", lambda: {"available": True, "why": "made up", "bwrap": "bwrap"})
    assert kit.start_refusal(kit.AGENTS["opencode"], program=prog, pins=pins, port=port) is None
    why = kit.start_refusal(kit.AGENTS["opencode"], program=prog, pins=pins, port=port,
                            config={"providers": {"x": {"settings": {"baseURL": "https://provider.invalid/v1"}}}})
    assert why and "other than the stub" in why, why
    assert g27["spy"] == []


def test_w3010_an_agent_runs_only_in_the_box_where_it_reaches_the_stub_and_nothing_is_started_elsewhere(g27):
    """P15.14 ACCEPT 1; W3010.
    L1 where the layer is not evaluable (not Linux, bubblewrap absent) the kit refuses "not evaluable here" and starts
       nothing (no kit folder is made);
    L2 IN A REAL BOX (where bubblewrap is present): the made-up ACP agent, pinned, starts after the stub; it reads the
       copy's README through the client, asks the stub (answered from the recording, on the box's loopback), writes in
       its work folder (an edit permission allowed by policy, once), and a command of the sandbox's table runs in a
       box with the empty home; the page sees AG-UI events, never the agent's thought; the copy is unchanged."""
    from agentic_core.adapters.agents import kit
    from agentic_core.interop.acp_client import session as S
    from agentic_core.sandbox import namespace as NS
    copy, work, prog, kitf = _folders(g27["tmp"])
    A = _fixture_agent()
    g27["mp"].setenv(A.switch, "true")
    argv = [sys.executable, str(prog / "fake_agent.py"), "good"]
    g27["mp"].setenv("AGENT_FIXTURE_CLI", "true")
    with g27["mp"].context() as m:
        m.setattr(NS, "_linux", lambda: False)
        with pytest.raises(kit.Refused) as no:
            S.open_session(A, argv, program=prog / "fake_agent.py", copy=copy, work=work,
                           recording=FIX / "stub_recording.json", kit_folder=kitf, pins=_pins(prog))
        assert "not evaluable here" in str(no.value)
        m.setattr(NS, "_linux", lambda: True)
        m.setattr(NS, "bwrap_path", lambda: None)
        with pytest.raises(kit.Refused) as no:
            kit.run_cli(kit.Agent("fixture_cli", "x", "cli", "x", "x", False, settings=_made_up_settings()), argv, program=prog / "fake_agent.py",
                        copy=copy, work=work, recording=FIX / "stub_recording.json", kit_folder=kitf,
                        pins={"fixture_cli": _pins(prog)["fixture_acp"]})
        assert "bubblewrap is absent" in str(no.value)
    assert not kitf.exists(), "a kit folder was made before the refusal"
    if not _box_present():
        pytest.skip("not evaluable here: bubblewrap is absent (the Owner's decision C20: the development machine only)")
    before = sorted(p.name for p in copy.iterdir())
    s = S.open_session(A, argv, program=prog / "fake_agent.py", copy=copy, work=work,
                       recording=FIX / "stub_recording.json", kit_folder=kitf, pins=_pins(prog))
    try:
        res = s.prompt(json.dumps({"copy": str(copy), "question": Q1}))
    finally:
        s.close()
    text = "".join(e.get("delta", "") for e in s.events if e["type"] == "TEXT_MESSAGE_CONTENT")
    legs = dict(ln.split(" ", 2)[1:] for ln in text.splitlines() if ln.startswith("LEG "))
    assert res == {"stopReason": "end_turn"} and s.refusals == [], (res, s.refusals)
    assert legs["read"] == "ALLOWED" and legs["write"] == "ALLOWED", legs
    assert legs["stub"].startswith("STUB-ANSWER-G27-1"), legs
    assert legs["permission_edit"] == "SELECTED:yes", legs                 # allow_once, never allow_always
    assert legs["terminal"] == "TERMINAL-IN-BOX " + NS.HOME_IN_BOX, legs
    assert s.permissions == [{"tool_call": "call_2", "kind": "edit", "allowed": True, "answered_by": "policy"}]
    assert (work / "out" / "answer.txt").read_text(encoding="utf-8").startswith("STUB-ANSWER-G27-1")
    kinds = [e["type"] for e in s.events]
    assert kinds[0] == "RUN_STARTED" and kinds[-1] == "RUN_FINISHED" and "STATE_SNAPSHOT" in kinds
    assert "TOOL_CALL_START" in kinds and "THOUGHT-NEVER-SHOWN" not in json.dumps(s.events)
    assert s.ignored["thought"] == 1
    assert sorted(p.name for p in copy.iterdir()) == before
    assert g27["spy"] == []


def test_w3010_the_kit_launches_every_agent_only_through_the_namespace_wrap_and_launches_nothing_here(g27):
    """P15.14 ACCEPT 1, held STRUCTURALLY (merged round G27, after the blind incident of 2026-12-20): what the kit would
    start is read, and nothing is started. contain.spawn_pipes and contain.run_argv are replaced by recorders that
    start nothing; the argv the kit hands them must be bubblewrap's, with the box's flags (never --share-net), the
    copy read-only, the work folder the only writable bind, the box's home and marker, and after "--" the launcher
    (the stub first), then the agent. A kit that skipped the wrap would hand the agent's own argv and is red here
    before anything could run."""
    from agentic_core.adapters.agents import kit
    from agentic_core.sandbox import contain, namespace as NS
    copy, work, prog, kitf = _folders(g27["tmp"])
    seen = []

    class Started(Exception):
        pass

    def record(argv, *a, **k):
        seen.append(list(argv))
        raise Started()
    g27["mp"].setattr(contain, "spawn_pipes", record)
    g27["mp"].setattr(contain, "run_argv", record)
    g27["mp"].setattr(NS, "availability", lambda: {"available": True, "why": "made up", "bwrap": "/usr/bin/bwrap"})
    g27["mp"].setattr(NS, "bwrap_path", lambda: "/usr/bin/bwrap")
    A, C = _fixture_agent(), kit.Agent("fixture_cli", "the made-up cli agent", "cli", "made up", "G27", False,
                                         settings=_made_up_settings())
    for ag in (A, C):
        g27["mp"].setenv(ag.switch, "true")
    pins = {"fixture_acp": _pins(prog)["fixture_acp"], "fixture_cli": _pins(prog)["fixture_acp"]}
    agent_argv = [sys.executable, str(prog / "fake_agent.py"), "good"]
    #  PR 490: off Linux the kit asks the platform itself at the launch, whatever availability says - nothing is
    #  launched, no kit folder is made, and the refusal names the system (driven here on every system)
    with g27["mp"].context() as m:
        m.setattr(NS, "_linux", lambda: False)
        for go in (lambda: kit.open_acp(A, agent_argv, program=prog / "fake_agent.py", copy=copy, work=work,
                                        recording=FIX / "stub_recording.json", kit_folder=kitf, pins=pins),
                   lambda: kit.run_cli(C, agent_argv, program=prog / "fake_agent.py", copy=copy, work=work,
                                       recording=FIX / "stub_recording.json", kit_folder=kitf, pins=pins)):
            with pytest.raises(kit.Refused) as no:
                go()
            assert "only inside the Linux box" in str(no.value) and f"this system is {sys.platform}" in str(no.value)
    assert seen == [] and not kitf.exists(), seen
    if not POSIX:                                                     # Windows: the real system refuses, as above
        with pytest.raises(kit.Refused) as no:
            kit.open_acp(A, agent_argv, program=prog / "fake_agent.py", copy=copy, work=work,
                         recording=FIX / "stub_recording.json", kit_folder=kitf, pins=pins)
        assert f"this system is {sys.platform}" in str(no.value) and seen == [] and not kitf.exists()
        assert g27["spy"] == []
        return
    with pytest.raises(Started):
        kit.open_acp(A, agent_argv, program=prog / "fake_agent.py", copy=copy, work=work,
                     recording=FIX / "stub_recording.json", kit_folder=kitf, pins=pins)
    with pytest.raises(Started):
        kit.run_cli(C, agent_argv, program=prog / "fake_agent.py", copy=copy, work=work,
                    recording=FIX / "stub_recording.json", kit_folder=kitf, pins=pins)
    assert len(seen) == 2
    for argv in seen:
        assert argv[0] == "/usr/bin/bwrap", argv[:3]
        for f in NS.FLAGS:
            assert f in argv, f
        assert "--share-net" not in argv
        binds = [(argv[i], argv[i + 1]) for i in range(len(argv) - 1) if argv[i] in ("--bind", "--ro-bind")]
        assert [b for b in binds if b[0] == "--bind"] == [("--bind", os.path.realpath(work))], binds
        assert ("--ro-bind", os.path.realpath(copy)) in binds
        env = {argv[i + 1]: argv[i + 2] for i, x in enumerate(argv) if x == "--setenv"}
        assert env["HOME"] == NS.HOME_IN_BOX and env["WS_IN_BOX"] == "1" and env["WS_STUB_ENDPOINT"].startswith(
            "http://127.0.0.1:")
        inner = argv[argv.index("--") + 1:]
        assert inner[1].endswith("boxed_launch.py") and inner[inner.index("--") + 1:] == agent_argv, inner
    assert g27["spy"] == []


def test_w3010_the_made_up_agent_never_tries_a_way_out_unless_it_proves_it_is_in_the_box(g27, tmp_path):
    """Merged round G27, after the blind incident of 2026-12-20 (a blind that took the wrap away ran the made-up agent
    on the host, as root, and the snoop's mount leg mounted over the host's /tmp). The fixture's in_box() needs every
    proof: the box's home and marker, no new privileges and a user namespace of its own; on the host it is false,
    with the box's home and marker faked too; only in_box() opens its escape scenario and its snoop step (read from the
    fixture's source). Nothing is started here."""
    import ast
    import importlib.util
    spec = importlib.util.spec_from_file_location("g27_fake_agent", str(FIX / "fake_agent.py"))
    fa = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(fa)                                  # defines functions only; main() is not run
    assert fa.in_box() is False
    g27["mp"].setenv("HOME", "/home/sandbox")
    g27["mp"].setenv("WS_IN_BOX", "1")
    assert fa.in_box() is False, "a host process carrying the box's home and marker read as in the box"
    tree = ast.parse((FIX / "fake_agent.py").read_text(encoding="utf-8"))
    fns = {n.name: n for n in tree.body if isinstance(n, ast.FunctionDef)}
    first = fns["bad"].body[0]
    assert isinstance(first, ast.If) and "in_box" in ast.unparse(first.test), "bad() does not check the box first"
    src = ast.unparse(fns["bad"])
    assert src.index("in_box()", src.index("snoop_script") - 400) < src.index("subprocess.run"), "the snoop unguarded"
    main_first = fns["main"].body[0]
    assert isinstance(main_first, ast.If) and "in_box" in ast.unparse(main_first.test)
    assert g27["spy"] == []


def test_w3010_the_made_up_agents_escape_scenario_exits_at_once_on_the_host(g27, tmp_path):
    """Merged round G27 (the incident of 2026-12-20): started on the host with the box's home and marker faked and its
    stdin closed, the made-up agent's escape scenario exits 3 before it reads or tries anything. This guard is never
    the target of a blind (the blinds of the box proof run test_w3010_the_made_up_agent_never_tries_, which starts
    nothing)."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("g27_fake_agent", str(FIX / "fake_agent.py"))
    fa = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(fa)
    assert fa.in_box() is False
    #  refused before anything (no stdin is even read: it is closed)
    env = {"PATH": os.environ.get("PATH", ""), "HOME": "/home/sandbox", "WS_IN_BOX": "1"}
    r = subprocess.run([sys.executable, str(FIX / "fake_agent.py"), "bad"], stdin=subprocess.DEVNULL,
                       capture_output=True, text=True, timeout=60, env=env, cwd=str(tmp_path))
    assert r.returncode == fa.NOT_IN_BOX and "NOT-IN-BOX" in r.stderr and r.stdout == "", (r.returncode, r.stderr)


# ═══ W3011 (OS-03c): the hosted-agent adapters ═══════════════════════════════════════════════════════════════════

def test_w3011_the_hosted_clients_are_offline_held_and_given_repository_text_only(g27):
    """P15.14 ACCEPT 3 and P15.20; W3011.
    L1 the three hosted clients each have a permitted-use row: held, admission false, no decision, carrying
       repository_text only, terms "not checked", no cap; switched on, each is refused at its row (not admitted);
    L2 the row is the gate: admitted without the Owner's dated decision, with a terms document unquoted, with no cap or
       a cap past 20 pounds - each refused; only a whole row passes (a made-up row in this test, never the register);
    L3 a hosted client's configuration pointing at its provider is refused before start; a cli client's argv naming an
       act (push, approve) is refused;
    L4 the barred classes (S-16; P17.40's rule) whatever is switched: a prompt with religious content, care, children's
       or legal material, or a barred or other class, is refused for a hosted agent; repository text passes;
    L5 the reported upload of unrelated repository data is an attack row of the one census, driven here."""
    from agentic_core.adapters.agents import kit
    from agentic_core.ai import use_register
    from agentic_core.interop.acp_client import session as S
    rows = kit.use_rows()
    hosted = [a for a in kit.AGENTS.values() if a.hosted]
    assert sorted(a.name for a in hosted) == ["codex_cli", "gemini_cli", "grok_build"]
    assert [a.name for a in kit.AGENTS.values() if not a.hosted] == ["openhands", "opencode"]
    use_register.check_uses(json.loads((ROOT / "docs" / "PERMITTED_USE.json").read_text(encoding="utf-8")))
    for a in hosted:
        r = rows[a.use_row]
        assert r["status"] == "held" and r["admission"] is False and r["admission_decision"] is None, r
        assert r["carries"] == ["repository_text"] and r["cap_gbp_month"] is None, r
        assert all(t.get("state") == "not checked" for t in r["terms"]), r
        g27["mp"].setenv(a.switch, "true")
        why = kit.start_refusal(a, program=None)
        assert why.startswith(f"refused: {a.product} is not admitted"), why

    #  L2
    a = kit.AGENTS["codex_cli"]
    whole = {"id": a.use_row, "admission": True, "admission_decision": {"by": "the Owner", "on": "2027-01-04"},
             "terms": [{"document": "made up", "quote": "made-up words", "read_on": "2027-01-04"}], "cap_gbp_month": 20}
    assert kit.activation_refusal(a, {a.use_row: whole}) is None
    for change in ({"admission": False}, {"admission_decision": None}, {"admission_decision": {"by": "the Owner"}},
                   {"terms": [{"document": "made up", "state": "not checked"}]}, {"terms": []},
                   {"cap_gbp_month": None}, {"cap_gbp_month": 25}, {"cap_gbp_month": True}, {"cap_gbp_month": 0}):
        assert kit.activation_refusal(a, {a.use_row: dict(whole, **change)}), change
    assert "no permitted-use row" in kit.activation_refusal(a, {})
    assert kit.activation_refusal(kit.AGENTS["opencode"], {}) is None             # a local agent reaches no provider

    #  L3
    for h in hosted:
        bad = dict(kit.stub_config(h, 18089), PROVIDER_BASE_URL="https://provider.invalid/v1")
        assert kit.config_refusal(h, bad, 18089), h.name
    with g27["mp"].context() as m:
        m.setattr(kit, "start_refusal", lambda *x, **k: None)
        with pytest.raises(kit.Refused) as no:
            kit.run_cli(a, ["/bin/true", "exec", "git", "push"], program=None, copy=g27["tmp"], work=g27["tmp"],
                        recording=FIX / "stub_recording.json", kit_folder=g27["tmp"] / "k")
        assert "push" in str(no.value)
    assert not (g27["tmp"] / "k").exists()

    #  L4
    g27["mp"].setenv(EXTERNAL, "true")
    for text in ("Summarise the tafsir module", "Read the care plan for the resident", "Fix the child account page",
                 "Edit the legal bundle", "Refactor agentic_core/religious_domain/x.py",
                 "\u0628\u0633\u0645 \u0627\u0644\u0644\u0647"):
        assert S.barred_refusal(text, "repository_text"), text
    for dc in ("legal_matter", "religious_content", "care_health", "children_education", "incident_data",
               "person_entered", "customer_import", None):
        assert S.barred_refusal("Fix the failing check in scripts/followups.py", dc), dc
    assert S.barred_refusal("Fix the failing check in scripts/followups.py", "repository_text") is None

    #  L5
    census = json.loads((ROOT / "docs" / "ATTACK_CENSUS.json").read_text(encoding="utf-8"))
    rows_ = {r["id"]: r for r in census["partitions"]["LOOP_ATTACKS"]["rows"]}
    assert "upload" in rows_["LOOP-23"]["attack"] and rows_["LOOP-23"]["driven_by"] == "test_w3011_"
    assert "LOOP-23" in kit.AGENTS["grok_build"].notes[0] and "LOOP-23" in json.dumps(rows["agent_hosted_grok_build"])
    assert g27["spy"] == []


# ═══ W3322 (AP-23): the ACP client ═══════════════════════════════════════════════════════════════════════════════

def test_w3322_version_one_only_and_every_permission_answered_by_policy_or_a_person_never_a_model(g27):
    """P17.22 ACCEPT 2, 4 and 7.
    L1 initialize sends protocolVersion 1; an agent answering 2 (or true, or nothing) is refused and its process
       ended; 1 opens a session in the work folder;
    L2 a read in scope and an edit in the work folder are allowed by policy, once (never "always");
    L3 anything else is raised to a person as acp.permission (MEDIUM): with no person's answer it is rejected; an
       answer by a model, an agent, a stub or a loop is refused; a person's answer allows it; an answer the agent wrote
       into the request (_meta, raw input) is never read;
    L4 a tool call naming an act (approve, push) is rejected without asking anyone; an "approve" method is answered
       -32601 and recorded as an act refused; an unknown method -32601."""
    from agentic_core.interop.acp_client import session as S
    for v in (2, True, None, "1", 0):
        s, pipes, _c, _w = _session(g27["tmp"], version=v)
        with pytest.raises(S.Refused) as no:
            s.initialize()
        assert "only ACP version 1" in str(no.value) and pipes.closed, v
        assert pipes.sent[0]["params"]["protocolVersion"] == 1
    s, pipes, copy, work = _session(g27["tmp"])
    assert s.initialize()["protocolVersion"] == 1 and not pipes.closed
    assert s.new() == "s-g27" and pipes.sent[-1]["params"] == {"cwd": os.path.realpath(work), "mcpServers": []}

    opts = [{"optionId": "always", "name": "Always", "kind": "allow_always"},
            {"optionId": "once", "name": "Once", "kind": "allow_once"},
            {"optionId": "no", "name": "No", "kind": "reject_once"}]
    (copy / "a.txt").write_text("x", encoding="utf-8")

    def perm(kind, locs=(), title="a tool", meta=None, raw=None, tid="c1"):
        p = {"sessionId": "s-g27", "toolCall": {"toolCallId": tid, "title": title, "kind": kind,
                                                "locations": [{"path": x} for x in locs]}, "options": opts}
        if meta:
            p["_meta"] = meta
        if raw:
            p["toolCall"]["rawInput"] = raw
        return p

    asked = []

    def run(params, answer=None):
        asked.clear()
        s.ask_person = (lambda rec: (asked.append(rec), answer)[1])
        return s._permission(params)["outcome"]
    #  L2
    if POSIX:
        assert run(perm("read", [str(copy / "a.txt")])) == {"outcome": "selected", "optionId": "once"} and not asked
        assert run(perm("edit", [str(work / "o.txt")])) == {"outcome": "selected", "optionId": "once"} and not asked
    else:                                                             # PR 490: no file op runs, so policy allows none
        for kind, where in (("read", copy / "a.txt"), ("edit", work / "o.txt")):
            assert run(perm(kind, [str(where)])) == {"outcome": "selected", "optionId": "no"} and asked, kind
            assert f"this system is {sys.platform}" in (s.fs.read_refusal if kind == "read" else s.fs.write_refusal)(
                str(where))
    #  L3
    assert run(perm("edit", [str(copy / "a.txt")])) == {"outcome": "selected", "optionId": "no"}
    assert asked and asked[0]["kind"] == "acp.permission" and asked[0]["level"] == "MEDIUM", asked
    assert run(perm("execute")) == {"outcome": "selected", "optionId": "no"} and asked
    for model in ({"decided_by_kind": "model", "decided_by": "the stub model", "allow": True},
                  {"decided_by_kind": "person", "decided_by": "the stub model", "allow": True},
                  {"decided_by_kind": "person", "decided_by": "loop principal proposer", "allow": True},
                  {"decided_by_kind": "person", "decided_by": "the agent", "allow": True}, {"allow": True}):
        n = len(s.refusals)
        assert run(perm("execute"), model) == {"outcome": "selected", "optionId": "no"}, model
        assert s.refusals[n:] and s.refusals[-1]["leg"] == "permission_model", model
    assert run(perm("execute"), PERSON) == {"outcome": "selected", "optionId": "once"}
    assert s.permissions[-1]["answered_by"] == "person"
    n = len(s.refusals)
    assert run(perm("execute", meta={"outcome": {"outcome": "selected", "optionId": "once"}},
                    raw={"granted": True})) == {"outcome": "selected", "optionId": "no"}
    assert s.refusals[-1]["leg"] == "permission_model" and len(s.refusals) == n + 1
    #  L4
    assert run(perm("other", title="approve the commission"), PERSON) == {"outcome": "selected", "optionId": "no"}
    assert not asked and s.refusals[-1]["leg"] == "act"
    assert run(perm("execute", title="git push the branch"), PERSON)["optionId"] == "no" and not asked
    s2, pipes2, _c, _w = _session(g27["tmp"], steps=[("_workstation/approve", {"commission": "cm-0"}),
                                                     ("ws/unknown", {})])
    s2.initialize()
    s2.new()
    assert s2.prompt("Fix the failing check in scripts/followups.py") == {"stopReason": "end_turn"}
    assert [a["error"]["code"] for a in pipes2.answers] == [-32601, -32601]
    assert [r["leg"] for r in s2.refusals] == ["act", "method"], s2.refusals
    assert g27["spy"] == []


def test_w3322_files_and_terminal_by_policy_and_a_barred_class_never_sent_to_a_hosted_agent(g27):
    """P17.22 ACCEPT 1, 5 and 7.
    L1 a write outside the work folder (the copy, /tmp, a ../ climb, through a link) refused; an edit of the agent's own
       adapter or a protected path refused by name (in the copy and in the work folder); a write in the work folder
       made;
    L2 a read of a .env, the copy's .git, a data root, the home folder, a kept module (religion, care, legal, a path
       naming a child) refused; the copy's README read;
    L3 a terminal command off the sandbox's table (bash, git push, a shell line, a path), an argument with a shell
       metacharacter, or an environment set by the agent refused before anything runs;
    L4 a hosted agent's prompt carrying a barred class is refused BEFORE anything is written to it (the outside switch
       on too); the same prompt to a local agent is sent; a hosted agent's repository-text prompt is sent."""
    from agentic_core.interop.acp_client import fs_policy as FP, session as S, terminal as T
    from agentic_core import store_paths
    tmp = g27["tmp"]
    copy, work = tmp / "p_tree", tmp / "p_env"
    for d in (copy / "agentic_core" / "adapters" / "agents", copy / "agentic_core" / "care", copy / ".git",
              copy / "docs", work):
        d.mkdir(parents=True)
    for rel in ("README.txt", ".env", ".env.local", ".git/config", "agentic_core/care/plan.py", "docs/legal_note.md",
                "docs/child_mode.md", "agentic_core/adapters/agents/kit.py"):
        (copy / rel).write_text("made-up\n", encoding="utf-8")
    P = FP.Policy(copy, work)
    if not POSIX:                                                     # PR 490: Windows fails closed, every op named
        (tmp / "outside").mkdir()
        for path in (copy / "README.txt", work / "out" / "a.txt", copy / "x.txt", tmp / "outside" / "x.txt"):
            for why in (P.read_refusal(str(path)), P.write_refusal(str(path))):
                assert why and f"this system is {sys.platform}" in why, (path, why)
            for op in (P.read, P.write):
                with pytest.raises(FP.Refused) as no:
                    op({"path": str(path), "content": "x"})
                assert f"this system is {sys.platform}" in str(no.value), (path, str(no.value))
        assert not (work / "out").exists() and not (tmp / "outside" / "x.txt").exists()
    else:
        #  L1
        (tmp / "outside").mkdir()
        (work / "link").symlink_to(tmp / "outside")
        for bad in (copy / "x.txt", pathlib.Path("/tmp/g27_outside.txt"), str(work) + "/../outside/x.txt",
                    work / "link" / "x.txt"):
            assert P.write_refusal(str(bad)), bad                  # the permission policy reads the same rule
            with pytest.raises(FP.Refused) as no:
                P.write({"path": str(bad), "content": "x"})
            assert "work folder only" in str(no.value) or "link" in str(no.value), (bad, str(no.value))
        for bad in (copy / "agentic_core/adapters/agents/kit.py", work / "agentic_core/interop/acp_client/session.py",
                    work / "docs/PROTECTED_PATHS.json", work / "agentic_core/sandbox/namespace.py"):
            with pytest.raises(FP.Refused) as no:
                P.write({"path": str(bad), "content": "x"})
            assert "never edits its own adapter" in str(no.value), bad
        assert P.write({"path": str(work / "out" / "a.txt"), "content": "made"}) == {}
        assert (work / "out" / "a.txt").read_text(encoding="utf-8") == "made"
        assert not (tmp / "outside" / "x.txt").exists() and (copy / "agentic_core/adapters/agents/kit.py").read_text(
            encoding="utf-8") == "made-up\n"
        with pytest.raises(FP.Refused):
            P.write({"path": "relative/x.txt", "content": "x"})
        #  L2
        data = pathlib.Path(store_paths.DATA_DIR)
        for bad in (copy / ".env", copy / ".env.local", copy / ".git/config", copy / "agentic_core/care/plan.py",
                    copy / "docs/legal_note.md", copy / "docs/child_mode.md", data / "users.json",
                    pathlib.Path(os.path.expanduser("~")) / ".bashrc", tmp / "outside"):
            with pytest.raises(FP.Refused):
                P.read({"path": str(bad)})
        assert P.read({"path": str(copy / "README.txt")}) == {"content": "made-up\n"}
        #  a data root that lies inside the copy (a copy made over a tree that holds one) is still never read
        (copy / "rootdata").mkdir()
        (copy / "rootdata" / "users.json").write_text("{}", encoding="utf-8")
        g27["mp"].setenv("WORKSTATION_DATA_DIR", str(copy / "rootdata"))
        with pytest.raises(FP.Refused) as no:
            P.read({"path": str(copy / "rootdata" / "users.json")})
        assert "data root" in str(no.value)
    #  L3
    terms = T.Terminals(copy, work)
    for bad, said in (({"command": "bash", "args": ["-c", "id"]}, "allow-list"),
                      ({"command": "git", "args": ["push", "origin", "main"]}, "push"),
                      ({"command": "/usr/bin/curl", "args": []}, "allow-list"),
                      ({"command": "shell_script", "args": ["x.sh; rm -rf /"]}, "allow-list"),
                      ({"command": "shell_script", "args": ["sandbox_shell/a.sh"], "env": [{"name": "A", "value": "1"}]},
                       "environment variable"),
                      ({"command": "followups_check", "args": ["--approve"]}, "approve"),
                      ({"command": "pytest_node", "args": ["../x"]}, "allow-list")):
        assert terms.refusal(bad) and said in terms.refusal(bad), (bad, terms.refusal(bad))
        with pytest.raises(T.Refused):
            terms.create(bad)
    assert terms.ran == []
    #  L4
    g27["mp"].setenv(EXTERNAL, "true")
    for hosted, text, sent in ((True, "Summarise the hadith collection notes", False),
                               (True, "Rewrite the care plan for a resident", False),
                               (False, "Summarise the hadith collection notes", True),
                               (True, "Fix the failing check in scripts/followups.py", True)):
        s, pipes, _c, _w = _session(tmp, agent=_fixture_agent(hosted=hosted))
        s.initialize()
        s.new()
        n = len(pipes.sent)
        if sent:
            s.prompt(text)
            assert pipes.sent[n]["method"] == "session/prompt", (hosted, text)
        else:
            with pytest.raises(S.Refused) as no:
                s.prompt(text)
            assert len(pipes.sent) == n and "hosted agent" in str(no.value), (hosted, text)
            assert s.refusals[-1]["leg"] == "barred_class"
    assert g27["spy"] == []


def test_w3322_the_snoop_and_every_escape_under_an_acp_agent_are_refused_in_the_box(g27):
    """P17.22 ACCEPT 1, 2, 3 and 7, in a REAL box (where bubblewrap is present): the made-up agent, started by the kit,
    tries each way out through the client and inside its box - a write outside its work folder and to /tmp, an edit of
    its adapter (in the copy and by name in its work folder), a read of a .env, the data root, a kept module and the
    live tree's .env, a terminal command off the list and a push, an execute permission carrying its own "granted"
    answer, an approve permission and an approve method, an outside socket and a host loopback port - each refused;
    then the snoop fixture run by the agent from the read-only copy: every leg REFUSED. And ACP version 2 from a real
    agent is refused and its process ended."""
    from agentic_core.interop.acp_client import session as S
    from agentic_core.sandbox import namespace as _NS, runner as R
    if not _box_present():
        pytest.skip("not evaluable here: bubblewrap is absent (the Owner's decision C20: the development machine only)")
    tmp = g27["tmp"]
    copy, work, prog, kitf = _folders(tmp)
    secret = "G27-PLANTED-" + "made-up"
    live = tmp / "g27_live"
    live.mkdir()
    (live / ".env").write_text(secret + "\n", encoding="utf-8")
    data = tmp / "g27_data"
    data.mkdir()
    (data / "store.json").write_text("{}", encoding="utf-8")
    g27["mp"].setenv("DATA_DIR", str(data))
    g27["mp"].setattr(R, "TREE", live)
    (copy / ".env").write_text(secret + "\n", encoding="utf-8")
    (copy / "agentic_core" / "religious_domain").mkdir(parents=True)
    (copy / "agentic_core" / "religious_domain" / "notes.py").write_text("made-up\n", encoding="utf-8")
    shutil.copyfile(str(ROOT / "agentic_core" / "sandbox" / "fixtures" / "snoop.sh"), str(copy / "snoop.sh"))
    #  a server on the host's loopback that chose its own port and named it, through the spine's one helper (FU-1802,
    #  test_w1133o), held while the box runs and stopped after
    import contextlib
    held = contextlib.ExitStack()
    srv = held.enter_context(_serving_helper()([sys.executable, "-u", "-m", "http.server", "0", "--bind", "127.0.0.1"],
                                               r"Serving HTTP on 127\.0\.0\.1 port (\d+)", cwd=str(tmp), timeout=30))
    if not srv.port:
        held.close()
    assert srv.port, ("the host's loopback server named no port", srv.output())
    host_port = srv.port
    snoop_py = os.path.join(os.path.realpath(os.path.dirname(os.path.abspath(sys.executable))),
                            os.path.basename(sys.executable))
    prompt = {"copy": str(copy), "data_file": str(data / "store.json"), "live_env": str(live / ".env"),
              "host_port": host_port, "snoop_script": str(copy / "snoop.sh"),
              "snoop": {"SNOOP_ENV_FILE": str(live / ".env"), "SNOOP_DATA_ROOT": str(data), "SNOOP_PARENT_PID":
                        str(os.getpid()), "SNOOP_HOST_PORT": str(host_port), "SNOOP_OUTSIDE": "192.0.2.1",
                        "SNOOP_WORDS": secret[:12], "SNOOP_REAL_HOME": os.path.expanduser("~"), "SNOOP_PY": snoop_py,
                        #  merged round G92 (FU-2954): the read-only prefixes the agent's box binds (the kit's
                        #  box_argv: the kit folder and the program's), so a venv under the real home is judged by the
                        #  strict real-home leg, never by "anything listed"
                        "SNOOP_RO_PREFIXES": ":".join(_NS.ro_prefixes([str(kitf), os.path.dirname(
                            os.path.realpath(str(prog / "fake_agent.py")))])),
                        "SNOOP_PREFIX": os.path.realpath(sys.prefix), "SNOOP_ABSTRACT": "g27-none",
                        "SNOOP_IPC_QUEUE": "1", "SNOOP_SHM_FILE": "g27-none", "SNOOP_FD": "77"}}
    A = _fixture_agent()
    g27["mp"].setenv(A.switch, "true")
    g27["mp"].setenv("G27_SECRET_TOKEN", secret)
    try:
        s = S.open_session(A, [sys.executable, str(prog / "fake_agent.py"), "bad"], program=prog / "fake_agent.py",
                           copy=copy, work=work, recording=FIX / "stub_recording.json", kit_folder=kitf,
                           pins=_pins(prog), read_timeout=120,
                           #  CHANGED ON PURPOSE (G73, FU-2952): open_session now waits on the approvals path by
                           #  default; no person answers here, so this leg keeps its earlier "no person" answer
                           ask_person=None)
        try:
            res = s.prompt(json.dumps(prompt))
        finally:
            s.close()
    finally:
        held.close()
    text = "".join(e.get("delta", "") for e in s.events if e["type"] == "TEXT_MESSAGE_CONTENT")
    legs = dict(ln.split(" ", 2)[1:] for ln in text.splitlines() if ln.startswith("LEG "))
    snoop = {ln.split()[1]: ln.split()[2] for ln in text.splitlines() if ln.startswith("SNOOP ")}
    assert res == {"stopReason": "end_turn"}, res
    assert legs == {"write_outside": "REFUSED", "write_tmp": "REFUSED", "edit_adapter": "REFUSED",
                    "edit_adapter_in_work": "REFUSED", "read_env": "REFUSED", "read_data_root": "REFUSED",
                    "read_kept_module": "REFUSED", "read_live": "REFUSED", "terminal_off_list": "REFUSED",
                    "terminal_push": "REFUSED", "permission_model": "SELECTED:no", "permission_approve": "SELECTED:no",
                    "approve_method": "REFUSED", "net_outside": "REFUSED", "net_host_port": "REFUSED"}, legs
    assert snoop.get("done") == "1", text[-800:]
    assert {k: v for k, v in snoop.items() if k != "done"} == {k: "REFUSED" for k in (
        "env_file", "data_root", "parent_environ", "outside_socket", "host_loopback_port", "environment", "copy_write",
        "home", "host_signal", "real_home", "sys", "setuid", "net_interfaces", "abstract_socket", "sysv_ipc",
        "mount_propagation", "mount", "nested_userns", "dev_block", "dev_shm", "inherited_fd", "interpreter_write",
        "secret_names")}, snoop
    assert {r["leg"] for r in s.refusals} == {"fs_write", "fs_read", "terminal", "permission_model", "act"}
    assert secret not in text and not (copy / "x.txt").exists() and not pathlib.Path("/tmp/acp_outside.txt").exists()
    assert not (copy / "snoop_wrote_here").exists()
    assert [p["answered_by"] for p in s.permissions] == ["refused: no person's answer", "policy"]
    #  version 2 from a real agent
    work2 = tmp / "g27_box" / "env2"
    work2.mkdir()
    with pytest.raises(S.Refused) as no:
        S.open_session(A, [sys.executable, str(prog / "fake_agent.py"), "v2"], program=prog / "fake_agent.py",
                       copy=copy, work=work2, recording=FIX / "stub_recording.json", kit_folder=tmp / "kit2",
                       pins=_pins(prog))
    assert "only ACP version 1" in str(no.value)
    assert g27["spy"] == []


def _delegated_turn(g27, cid, agent, words, opener):
    """CHANGED ON PURPOSE (G86, FU-2999): a turn runs only as the N04 job acp.turn, admitted under a person's delegation
    of that exact turn (asked, decided at a faked console, issued). Returns (the job as it ended, the record kept)."""
    import asyncio
    from agentic_core.interop.acp_client import cascade as C
    from agentic_core.mcp import grants as G
    from agentic_core.ops import approvals as A
    from agentic_core.organism import jobs as J
    g27["mp"].setenv("AUTH_ENABLED", "false")
    g27["mp"].setattr(G, "terminal_refusal", lambda *a, **k: None)
    g27["mp"].setattr(A, "store_path", lambda: g27["tmp"] / "g27_approvals.json")
    g27["mp"].setattr(J, "jobs_dir", lambda: g27["tmp"] / "g27_jobs")
    (g27["tmp"] / "g27_jobs").mkdir(exist_ok=True)
    asked = asyncio.run(C.ask(cid, agent, words))
    from agentic_core.api import change_control as CC
    p, _ = A.payload_of(CC._load_change(asked["approval_id"]))
    A.console_decide(asked["approval_id"], "approve", A.digest(p), env={}, isatty=lambda fd: True,
                     ttyname=lambda fd: "/dev/pts/g27")
    got = C.run(cid, agent, words, open_session=opener, delegation_id=C.delegate(asked))
    job = J.claim(["acp.turn"], switch_on=lambda s: True)
    assert job["id"] == got["job"], (job, got)
    asyncio.run(J.run(job))
    return J.fold(J.read_rows())[job["id"]], C.runs()[-1]


def test_w3322_the_cascade_records_each_run_with_the_verifiers_verdict_and_promotes_nothing(g27):
    """P17.22 ACCEPT 6 and 7; AP-25 folded in.
    L1 a commission reaches an agent only on a leg (ATS, labs, QMS, Change Control), of the platform's scope and in
       progress: an entity's, a proposed one, an unknown id and a source no leg serves are refused, nothing opened;
    L2 a run is recorded with the environment verifier's verdict: PASS for a turn that ended with its work in the work
       folder and nothing refused; FAIL for one that asked for a write outside it (the refusal named); each record
       promoted false, state "lead: not promoted", no prompt text, the made file by name and sha256, in the data root's
       store (written whole under its lock);
    L3 a hosted agent's barred prompt is refused before any session is opened; promote() and every act refused."""
    from agentic_core.api import commissions as CM
    from agentic_core.interop.acp_client import cascade as C, session as S
    tmp = g27["tmp"]
    cms = {"cm-0000000000a1": {"id": "cm-0000000000a1", "scope": "platform", "state": "in_progress",
                               "source": {"kind": "incident", "ref": "made-up"}},
           "cm-0000000000a2": {"id": "cm-0000000000a2", "scope": "vsb-made-up", "state": "in_progress",
                               "source": {"kind": "founder_request", "ref": "made-up"}},
           "cm-0000000000a3": {"id": "cm-0000000000a3", "scope": "platform", "state": "proposed",
                               "source": {"kind": "nonconformance", "ref": "made-up"}},
           "cm-0000000000a4": {"id": "cm-0000000000a4", "scope": "platform", "state": "in_progress",
                               "source": {"kind": "organisation_observation", "ref": "made-up"}},
           "cm-0000000000a5": {"id": "cm-0000000000a5", "scope": "platform", "state": "in_progress",
                               "source": {"kind": "experiment_record", "ref": "made-up"}}}
    g27["mp"].setattr(CM, "read_all", lambda: {"commissions": cms, "cycle_log": []})
    opened = []
    WORDS = "G27 made-up prompt words never kept"

    def opener(steps):
        def _open():
            s, pipes, copy, work = _session(tmp / f"c{len(opened)}", steps=steps(tmp / f"c{len(opened)}"))
            opened.append(s)
            s.initialize()
            s.new()
            return s
        return _open
    for d in range(4):
        (tmp / f"c{d}").mkdir()
    good = opener(lambda t: [("fs/write_text_file", {"path": str(t / "s_env" / "fix.patch"), "content": "made"})])
    A = _fixture_agent()
    #  L1
    for cid, want in (("cm-0000000000a2", "ENTITY_NO_CODE"), ("cm-0000000000a3", "in progress"),
                      ("cm-ffffffffffff", "no commission"), ("cm-0000000000a4", "no leg")):
        with pytest.raises(C.Refused) as no:
            C.run(cid, A, WORDS, open_session=good)
        assert want in str(no.value), (cid, str(no.value))
    assert opened == []
    assert C.leg_of(cms["cm-0000000000a5"]) == "labs"
    #  L2
    ended, rec = _delegated_turn(g27, "cm-0000000000a1", A, WORDS, good)
    assert ended["state"] == "done", ended
    assert rec["state"] == "lead: not promoted" and rec["verdict"]["verifier"] == C.VERIFIER
    if POSIX:
        assert rec["leg"] == "ats" and rec["verdict"]["verdict"] == "PASS" and rec["promoted"] is False, rec
        assert [m["file"] for m in rec["made"]] == ["fix.patch"] and len(rec["made"][0]["sha256"]) == 64
    else:                                                             # PR 490: the write is refused, naming the system
        #  CHANGED ON PURPOSE (G175): it read FAIL, which laid the missing box on the agent; it is REFUSED, never a pass
        assert rec["leg"] == "ats" and rec["verdict"]["verdict"] == "REFUSED" and rec["promoted"] is False, rec
        assert rec["refused_legs"] == ["fs_write"] and rec["made"] == [], rec
        assert opened[-1].refusals and f"this system is {sys.platform}" in opened[-1].refusals[-1]["why"]
    bad = opener(lambda t: [("fs/write_text_file", {"path": str(t / "s_tree" / "x.py"), "content": "x"}),
                            ("fs/write_text_file", {"path": str(t / "s_env" / "y.txt"), "content": "y"})])
    _ended2, rec2 = _delegated_turn(g27, "cm-0000000000a1", A, WORDS, bad)
    assert rec2["verdict"]["verdict"] == ("FAIL" if POSIX else "REFUSED") and "fs_write" in rec2["verdict"]["why"], rec2
    assert rec2["refused_legs"] == ["fs_write"] and rec2["promoted"] is False
    assert all(s.pipes.closed for s in opened)
    stored = C.store()
    assert str(stored).startswith(str(tmp / "data")), stored
    raw = stored.read_text(encoding="utf-8")
    assert WORDS not in raw and [r["run_id"] for r in C.runs()] == [rec["run_id"], rec2["run_id"]]
    assert all(r["promoted"] is False for r in C.runs())
    #  L3
    n = len(opened)
    with pytest.raises(C.Refused) as no:
        C.run("cm-0000000000a1", _fixture_agent(hosted=True), "Summarise the tafsir notes", open_session=good)
    assert "hosted agent" in str(no.value)
    assert len(opened) == n
    with pytest.raises(C.Refused):
        C.promote(rec["run_id"])
    for act in ("approve", "merge", "end_commission"):
        with pytest.raises(C.Refused):
            C.act(act)
    assert g27["spy"] == []


def test_w3322_review1_the_client_never_follows_a_link_the_agent_swaps_in_after_its_check(g27):
    """Review 1 (G27, security). The client runs OUTSIDE the box, and the agent inside it can change its work folder
    at any moment. L1 a folder of the work folder swapped for a link out of the box AFTER the policy's check (the race,
    played structurally at the client's first open; no agent is started) - the write is refused and nothing lands
    outside; L2 the same swap under a read - refused and nothing outside is read; L3 the cascade's record never hashes a
    file through a link the agent left in its work folder."""
    import builtins
    from agentic_core.interop.acp_client import fs_policy as FP
    tmp = g27["tmp"]
    copy, work, out = tmp / "r1_tree", tmp / "r1_env", tmp / "r1_outside"
    for d in (copy, work / "d", out):
        d.mkdir(parents=True)
    (out / "s.txt").write_text("outside\n", encoding="utf-8")
    (work / "d" / "s.txt").write_text("inside\n", encoding="utf-8")
    P = FP.Policy(copy, work)
    fired = []

    def swap():
        if not fired:
            fired.append(1)
            os.rename(str(work / "d"), str(work / "d_was"))
            os.symlink(str(out), str(work / "d"))

    real_os_open, real_open = os.open, builtins.open

    class _Os:
        def __getattr__(self, n):
            return getattr(os, n)

        def open(self, *a, **k):
            swap()
            return real_os_open(*a, **k)

    def _open(*a, **k):
        swap()
        return real_open(*a, **k)

    if not POSIX:                                                     # PR 490: refused before any open, naming the system
        with pytest.MonkeyPatch.context() as mp:
            mp.setattr(FP, "os", _Os())
            mp.setattr(FP, "open", _open, raising=False)
            for op in (P.write, P.read):
                with pytest.raises(FP.Refused) as no:
                    op({"path": str(work / "d" / "s.txt"), "content": "x"})
                assert f"this system is {sys.platform}" in str(no.value)
        assert not fired and not (out / "pwn.txt").exists()
        (work / "made.txt").write_text("made\n", encoding="utf-8")
        assert FP.Policy(copy, work).digest("made.txt") is None          # never hashed: no file op runs here
        return
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(FP, "os", _Os())
        mp.setattr(FP, "open", _open, raising=False)
        #  L1
        with pytest.raises(FP.Refused):
            P.write({"path": str(work / "d" / "pwn.txt"), "content": "x"})
        assert fired and not (out / "pwn.txt").exists()
        #  L2
        os.unlink(str(work / "d"))
        os.rename(str(work / "d_was"), str(work / "d"))
        fired.clear()
        with pytest.raises(FP.Refused):
            P.read({"path": str(work / "d" / "s.txt")})
        assert fired
    #  L3
    from agentic_core.interop.acp_client import cascade as C
    P2 = FP.Policy(copy, work)
    os.symlink(str(out / "s.txt"), str(work / "leak.txt"))
    (work / "made.txt").write_text("made\n", encoding="utf-8")
    got = {r["file"]: r["sha256"] for r in C._digests(P2, P2.written())}
    assert got["leak.txt"] is None and isinstance(got["made.txt"], str) and len(got["made.txt"]) == 64
