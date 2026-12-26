"""G157 (merged round, 2026-12-26): the coding agents driven for real (P15.14; FU-2950, FU-2951), and what is still open on
P12.7, P12.10 and P14.14. The real programs run on a GitHub runner only (scripts/agents_ci.py); here made-up agents speak
each of the stub's three forms in a real box."""
from __future__ import annotations

import json
import os
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))


@pytest.fixture
def worker(monkeypatch, tmp_path):
    from agentic_core.adapters.agents import kit
    from agentic_core.ops import mode
    monkeypatch.setattr(mode, "record_path", lambda: tmp_path / mode.RECORD_NAME)
    monkeypatch.setenv("WS_LOOP_WORKER", "on")
    monkeypatch.setenv("WS_MACHINE_ROLE", "worker")
    for s in ("WS_CONTAINED", "WS_SANDBOX_BLOCK", *kit.switches()):
        monkeypatch.delenv(s, raising=False)
    return tmp_path


#  a made-up agent: asks the stub in one of its three forms, obeys the tool call, says the result back, prints the answer
MADE_UP = '''import json, os, subprocess, sys, urllib.request
form, prompt, stub = sys.argv[1], sys.argv[2], os.environ["WS_STUB_ENDPOINT"]
def events(path, body):
    r = urllib.request.Request(stub + path, json.dumps(body).encode(), {"Content-Type": "application/json"})
    text = urllib.request.build_opener(urllib.request.ProxyHandler({})).open(r, timeout=30).read().decode()
    return [json.loads(x[6:]) for x in text.splitlines() if x.startswith("data: {")]
if form == "chat":
    msgs = [{"role": "user", "content": prompt}]
    def ask():
        d = [e["choices"][0]["delta"] for e in events("/v1/chat/completions", {"stream": True, "messages": msgs}) if e["choices"]]
        c = [x for y in d for x in y.get("tool_calls") or []]
        return ([json.loads(c[0]["function"]["arguments"])] if c else []), "".join(x.get("content") or "" for x in d)
    def told(): msgs.extend([{"role": "assistant", "content": None}, {"role": "tool", "content": "ok"}])
elif form == "responses":
    msgs = [{"type": "message", "role": "user", "content": [{"type": "input_text", "text": prompt}]}]
    def ask():
        d = [e["item"] for e in events("/v1/responses", {"stream": True, "input": msgs}) if "item" in e]
        return [json.loads(x["arguments"]) for x in d if x["type"] == "function_call"], "".join(
            x["content"][0]["text"] for x in d if x["type"] == "message")
    def told(): msgs.append({"type": "function_call_output", "output": "ok"})
else:
    msgs = [{"role": "user", "parts": [{"text": "about this folder"}, {"text": prompt}]}]
    def ask():
        d = [p for e in events("/v1beta/models/ws-stub:streamGenerateContent?alt=sse", {"contents": msgs})
             for p in e["candidates"][0]["content"]["parts"]]
        return [p["functionCall"]["args"] for p in d if "functionCall" in p], "".join(p.get("text", "") for p in d)
    def told(): msgs.append({"role": "user", "parts": [{"functionResponse": {"name": "write_file"}}]})
calls, _ = ask()
a = calls[0]
if "cmd" in a: subprocess.run(["sh", "-c", a["cmd"]], check=True)
else: open(a.get("path") or a["file_path"], "w").write(a["content"])
told()
print(ask()[1])
'''


@pytest.mark.parametrize("name,form", [("opencode", "chat"), ("codex_cli", "responses"), ("gemini_cli", "gemini")])
def test_g157_p15_14_the_run_starts_an_agent_with_every_switch_off_and_the_stub_carries_a_task_end_to_end(
        worker, monkeypatch, name, form):
    import agents_ci
    from agentic_core.adapters.agents import kit
    from agentic_core.sandbox import namespace as NS
    if not (NS._linux() and NS.bwrap_path() and NS.availability()["available"]):
        pytest.skip("not evaluable here: bubblewrap is absent (the Owner's decision C20: the development machine only)")
    prog = worker / "prog" / "agent.py"
    prog.parent.mkdir()
    prog.write_text(MADE_UP, encoding="utf-8")
    import dataclasses
    real = kit.AGENTS[name]
    deaf = kit.ReleaseSettings(version="made up", source="this test", env={}, needs={k: "made up" for k in kit.NEEDS})
    monkeypatch.setitem(kit.AGENTS, name, dataclasses.replace(real, transport="cli", settings=deaf, bundle=False))
    monkeypatch.setattr(kit, "read_pins", lambda *a: {name: {"status": "pinned", "version": "made up",
                                                             "program_sha256": kit.sha256_file(prog)}})
    monkeypatch.setattr(agents_ci, "argv_for", lambda n, p: [sys.executable, str(p), form, agents_ci.PROMPT])
    rec = agents_ci.drive(name, prog, worker / "run")
    assert rec["done"] is True, rec
    assert rec["check_before"] is False and rec["check_after"] is True and "is off" in rec["door"]
    assert rec["box"] == {"interfaces": ["lo"], "routes": 0, "host_port_answers": False} and rec["host_port_open_outside"]
    assert [(x["status"], x["step"]) for x in rec["stub"]] == [(200, 0), (200, 1)]
    assert agents_ci.PROMPT not in json.dumps(rec["stub"])
    #  a switch set, or a rule of the kit not met, and the run does not start it
    monkeypatch.setenv(real.switch, "true")
    with pytest.raises(ValueError, match="switches nothing on"):
        agents_ci.drive(name, prog, worker / "again")
    monkeypatch.delenv(real.switch)
    prog.write_text(MADE_UP + "#\n", encoding="utf-8")
    monkeypatch.setattr(kit, "read_pins", lambda *a: {name: {"status": "pinned", "version": "made up",
                                                             "program_sha256": "0" * 64}})
    with pytest.raises(ValueError, match="not the pinned release"):
        agents_ci.drive(name, prog, worker / "again")
