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
    #  G157 review: the PRODUCT's own function starts it, its switch on for that call alone; the real register's row and
    #  every other switch are as they were
    through, start = [], kit.run_cli

    def seen(agent, argv, **kw):
        through.append((agent.name, [s for s in kit.switches() if os.environ.get(s)], sorted(kw["rows"] or {})))
        return start(agent, argv, **kw)
    monkeypatch.setattr(kit, "run_cli", seen)
    rec = agents_ci.drive(name, prog, worker / "run")
    assert through == [(name, [real.switch], [real.use_row] if real.hosted else [])]
    assert not [s for s in kit.switches() if os.environ.get(s)]
    assert not real.hosted or "admission false" in kit.activation_refusal(real)
    assert rec["done"] is True and rec["path"] == "kit.run_cli", rec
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


@pytest.mark.parametrize("name", ["opencode", "gemini_cli"])
def test_g157_review_an_acp_agent_is_started_by_the_kits_own_function_and_its_switch_is_off_again_after(
        worker, monkeypatch, name):
    """The run goes through kit.open_acp, whose every rule (the pin among them) still speaks, and the switch it sets for
    that call is unset when the call is refused."""
    import agents_ci
    from agentic_core.adapters.agents import kit
    prog, seen, start = worker / "agent", [], kit.open_acp
    prog.write_text("not the pinned program", encoding="utf-8")
    monkeypatch.setattr(agents_ci, "doors", lambda agent, program: "made up")
    monkeypatch.setattr(agents_ci, "check", lambda copy, work: False)
    monkeypatch.setattr(agents_ci, "argv_for", lambda n, p: [str(p), "acp"])

    def watched(agent, argv, **kw):
        seen.append([s for s in kit.switches() if os.environ.get(s)])
        return start(agent, argv, **kw)
    monkeypatch.setattr(kit, "open_acp", watched)
    with pytest.raises(kit.Refused, match="not the pinned release"):
        agents_ci.drive(name, prog, worker / "run")
    assert seen == [[kit.AGENTS[name].switch]] and not [s for s in kit.switches() if os.environ.get(s)]


def _doc(rel):
    return json.loads((ROOT / "docs" / rel).read_text(encoding="utf-8"))


def _rows():
    return {r["id"]: r for r in _doc("FOLLOWUPS.json")["items"]}


def test_g157_p15_14_the_stub_answers_a_task_only_as_recorded_and_a_real_agents_forms_only_on_their_own_paths():
    """L1 a step is chosen by the tool results that follow the question, and past the last step nothing is answered; L2 a
    question that is not the recording's is not answered, nor one buried under another; L3 the generateContent form is
    served only where the recording says so; L4 a malformed step is refused."""
    import agents_ci
    from agentic_core.adapters.agents import stub_endpoint as SE
    rec = agents_ci.recording("gemini_cli")
    q = {"role": "user", "content": agents_ci.PROMPT}
    done = {"role": "tool", "content": "ok"}
    assert [SE.step_for(rec, {"messages": m})[0] for m in ([q], [q, done])] == [0, 1]
    for m in ([q, done, done], [{"role": "user", "content": "Name this: " + agents_ci.PROMPT}],
              [q, {"role": "user", "content": "another question"}], [], [done]):
        assert SE.step_for(rec, {"messages": m}) is None, m
    path = "/v1beta/models/ws-stub:streamGenerateContent"
    assert SE.form_of(rec, path) == "gemini" and SE.form_of(dict(rec, gemini=False), path) is None
    assert SE.form_of(rec, "/v1beta/models/ws-stub:countTokens") is None and SE.form_of(rec, "/v1/files") is None
    assert SE.form_of(agents_ci.recording("codex_cli"), "/v1/responses") == "responses"
    for bad in ({"tool": {"name": "x", "arguments": {}}}, {"content": "", "tool": {"name": "x"}}, "x"):
        assert not SE._step_ok(bad), bad


def test_g157_p15_14_the_real_runs_are_recorded_each_agent_in_its_box_and_the_two_not_run_are_said():
    """FU-2950: the record of the run on the runner: three real agents at the pins' versions, each done end to end, each
    box with its loopback alone; OpenHands and Grok Build not run, each with its reason; no model's name anywhere."""
    from agentic_core import model_tag as mt
    from agentic_core.adapters.agents import kit
    doc, pins = _doc("agent_runs_2026-12-26.json"), kit.read_pins()
    got = {a["agent"]: a for a in doc["agents"]}
    assert set(got) == {"opencode", "gemini_cli", "codex_cli"} and doc["result"] == "success"
    for n, a in got.items():
        assert a["version"] == pins[n]["version"], n
        assert (a["done"], a["check_before"], a["file_changed"], a["check_after"], a["said_done"]) == (
            True, False, True, True, True), n
        assert a["box"] == {"interfaces": ["lo"], "routes": 0, "host_port_answers": False}, n
        assert a["host_port_open_outside"] is True and a["door"] == "refused: its switch is off", n
        assert [x["step"] for x in a["stub"] if x["status"] == 200] == [0, 1], n
        assert "2026-12-26" in kit.AGENTS[n].basis and "never yet run" not in kit.AGENTS[n].basis, n
    assert set(doc["not_run"]) == {"openhands", "grok_build"} and "never yet run" in kit.AGENTS["openhands"].basis
    run = next(r for r in _doc("ci_live_runs_2026-12-26.json")["runs"] if r["run"] == doc["run"])
    assert run["commit"] == doc["commit"] and run["jobs"]["heavy-agents"] == {"seconds": doc["seconds"], "result": "success"}
    raw = json.dumps(doc)
    assert not mt.MODEL_ID.search(raw) and "://" not in raw
    #  every declared licence is an open one, and only the kit that is not installed has another
    for n in got:
        said = json.dumps(doc["licences"][n]["declared"]).lower()
        assert not [w for w in ("proprietary", "see license", "unlicensed", "none", "unknown", "err ") if w in said], n
    assert doc["licences"]["openhands"]["proprietary"] == ["lmnr-claude-code-proxy"]
    rows = _rows()
    #  CHANGED ON PURPOSE (G164, the Owner's ruling of 2026-12-26): OpenHands is dropped
    assert rows["FU-2950"]["status"] == "done" and rows["FU-2951"]["status"] == "dropped"


def test_g157_w3504_the_run_by_the_products_own_start_functions_is_recorded_with_its_limit():
    """FU-3451: the run on the landed tree, allowed by the Owner: each agent refused by the door while off, then started
    by the product's own function for its transport, the task done over the loopback alone; the record says the stub is
    scripted; the run is among the live runs; and the row is closed on it."""
    from agentic_core import model_tag as mt
    from agentic_core.adapters.agents import kit
    doc, pins = _doc("agent_runs_2026-12-26_w3504.json"), kit.read_pins()
    got = {a["agent"]: a for a in doc["agents"]}
    assert {n: a["path"] for n, a in got.items()} == {
        "opencode": "kit.open_acp", "gemini_cli": "kit.open_acp", "codex_cli": "kit.run_cli"}
    for n, a in got.items():
        assert a["version"] == pins[n]["version"], n
        assert (a["done"], a["check_before"], a["file_changed"], a["check_after"], a["said_done"], a["only_the_box"]) == (
            True, False, True, True, True, True), n
        assert a["box"] == {"interfaces": ["lo"], "routes": 0, "host_port_answers": False}, n
        assert a["host_port_open_outside"] is True and a["door"].startswith(f"refused: {kit.AGENTS[n].switch} is off"), n
        assert [x["step"] for x in a["stub"] if x["status"] == 200] == [0, 1], n
    assert "The stub is scripted" in doc["what_it_shows"] and "nothing here is shown about a real model" in doc["what_it_shows"]
    run = next(r for r in _doc("ci_live_runs_2026-12-26.json")["runs"] if r["run"] == doc["run"])
    assert run["commit"] == doc["commit"] and run["jobs"]["heavy-agents"] == {"seconds": doc["seconds"], "result": "success"}
    raw = json.dumps(doc)
    assert not mt.MODEL_ID.search(raw) and "://" not in raw
    row = _rows()["FU-3451"]
    assert (row["status"], row["closed_by"]) == ("done", "W3504") and str(doc["run"]) in row["close_note"]


def test_g157_p15_14_openhands_starts_nothing_while_a_requirement_of_its_has_no_open_licence(worker, monkeypatch):
    """FU-2951: its switch on and its environment written all the same, the licence is the refusal; and with the reason
    taken away the next rule speaks, so it is this rule that refused."""
    import dataclasses
    from agentic_core.adapters.agents import kit
    a = kit.AGENTS["openhands"]
    monkeypatch.setenv(a.switch, "true")
    monkeypatch.setattr(kit, "environment_refusal", lambda agent, lock=None: None)
    assert "no open licence" in kit.start_refusal(a, program=None)
    assert "no open licence" not in kit.start_refusal(dataclasses.replace(a, not_installed=None), program=None)
    assert (ROOT / "locks/worker/openhands.txt").read_text(encoding="utf-8").count("# status: pending") == 1


def test_g157_p12_7_the_owners_search_of_the_pool_is_read_slot_by_slot_by_the_lifecycle(worker, monkeypatch):
    """FU-2748 on a stand-in search (saved answers, no network): --pool puts each repository in its own slot whatever the
    order; a repository that is no slot, or one slot twice, is refused and nothing written; another model never takes a
    pool slot; the lifecycle read then derives each read slot from its row, one line a slot, and the rest stay 'not read'."""
    from integration_tests import test_g04_capability_register as G04
    from agentic_core.ai.native import model_resource as MR
    from agentic_core.api import instrument_cell as IC
    cw = G04.cw
    G04._owner_machine(monkeypatch)
    root = G04._watch_root(worker)
    entry = {s["slot"]: s["entry"] for s in MR.candidate_slots()}

    def answer(ext, lic="apache-2.0"):
        return {"body": {"sha": "c" * 40, "lastModified": "2026-11-01T00:00:00Z", "tags": ["license:" + lic], "gated": False,
                         "siblings": [{"rfilename": "model." + ext}]}}
    names = {s: f"made-up-org/{entry[s]}" for s in ("lead_model_3", "lead_model_1", "lead_model_7")}
    other = "made-up-org/w9000-other"
    api = "https://huggingface.co/api/models/"
    fetch = cw.Fetcher({api + names["lead_model_3"]: answer("safetensors"), api + names["lead_model_1"]: answer("bin"),
                        api + names["lead_model_7"]: answer("gguf"), api + other: answer("safetensors")})

    def search(**kw):
        return cw.search(G04._Args(kind="model", gap="FU-2748", function="small local model", **kw), root=root,
                         fetcher=fetch, today="2026-12-26", data_dir=worker / "data")
    before = (root / cw.REGISTER).read_bytes()
    for bad in ([other], [names["lead_model_3"], names["lead_model_3"]]):
        with pytest.raises(cw.Refused, match="--pool names a repository"):
            search(pool=bad)
    assert (root / cw.REGISTER).read_bytes() == before
    assert search(hub=other)["written"] == ["lead_model_9"]
    #  G157 review: a retrained copy whose name carries a pool model's id is another model: no pool slot by --hub, and a
    #  person's decision on a slot's own build is never carried to another build named for it
    copy_of = names["lead_model_3"] + "-retrained"
    fetch.saved[api + copy_of] = answer("safetensors")
    assert search(hub=copy_of)["written"] == ["lead_model_10"]
    assert search(pool=list(names.values()))["written"] == list(names)
    assert search(hub=names["lead_model_3"])["written"] == ["lead_model_3"]
    reg = json.loads((root / cw.REGISTER).read_text(encoding="utf-8"))
    row = next(r for r in reg["leads"]["rows"] if r["lead_id"] == "lead_model_3")
    tag, row["decisions"] = row["model_tag"], [{"made": "up"}]
    with monkeypatch.context() as m:
        m.setattr(cw, "read_register", lambda *a, **k: json.loads(json.dumps(reg)))
        with pytest.raises(cw.Refused, match="never carried"):
            search(pool=[copy_of])
    assert search(pool=[copy_of])["written"] == ["lead_model_3"]
    assert search(pool=[names["lead_model_3"]])["written"] == ["lead_model_3"]
    reg = json.loads((root / cw.REGISTER).read_text(encoding="utf-8"))
    assert [r["model_tag"] for r in reg["leads"]["rows"] if r["lead_id"] == "lead_model_3"] == [tag]
    real = pathlib.Path.read_text
    monkeypatch.setattr(pathlib.Path, "read_text", lambda self, *a, **k: real(
        root / cw.REGISTER if self.name == "CAPABILITY_CENSUS.json" else self, *a, **k))
    got = IC.lifecycle_rows({})
    lines = {r["lead_id"]: r for r in got}
    assert len(lines) == len(got) == 10
    assert "pickle format (bin)" in lines["lead_model_1"]["basis"]
    assert "weight format" not in lines["lead_model_3"]["basis"] and "first use" in lines["lead_model_3"]["basis"]
    assert "weight format not read" in lines["lead_model_2"]["basis"]
    #  the slot the research named non-commercial stays so, whatever the hub's tag says
    assert "licence class" in lines["lead_model_7"]["basis"] and "weight format" not in lines["lead_model_7"]["basis"]


def test_g157_p12_7_p12_10_p14_14_what_is_still_open_says_who_it_waits_for():
    rows = _rows()
    #  CHANGED ON PURPOSE (G163, 2026-12-26): FU-2748 waits for nobody now (a slot's format is read from the local runtime's list
    #  or its weights record; integration_tests/test_g163_test_machine.py), so it is no longer in this list
    for rid, words in {"FU-3432": "the Owner", "FU-2982": "the Owner's one sentence",
                       "FU-2954": "the Owner's laptop", "FU-2951": "the Owner"}.items():
        #  CHANGED ON PURPOSE (G164, the Owner's ruling of 2026-12-26): two are settled by it
        #  and (merged round G187) FU-2954's two runs were made on the Owner's laptop, as its session reports
        want = {"FU-3432": "done", "FU-2951": "dropped", "FU-2954": "done"}.get(rid, "open")
        assert rows[rid]["status"] == want and "G157 (2026-12-26)" in rows[rid]["note"] and words in \
            rows[rid]["note"].split("G157 (2026-12-26)", 1)[1], rid
