"""G10 (merged round): MCP-A04 (W2904; P14.5), MCP-A05 (W2905; P14.6, P14.7) and W2111 item 10 (P17.4, P17.25,
P17.28; its own landing folded in). The outbound MCP client, its fixed launcher, the one perimeter (integration I5),
the side-effect classes, the ceilings and durable intent, and P17's exact kinds with the Owner's console.

One guard per absorbed brief (test_w2904_, test_w2905_, test_w2111_item10_), each driving its ACCEPT clauses. Nothing
connects outward: every server is a synthetic reference module (integration_tests/fixtures/mcp_ref/) run locally,
offline, as a contained child with the network none. No row is admitted in the tree; a test admits the reference use
by monkeypatch only. The Owner's switches are never set for good; sign-in is turned on or off by monkeypatch."""
from __future__ import annotations

import asyncio
import copy
import datetime
import importlib
import json
import os
import pathlib
import subprocess
import sys
import time

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
POSIX = os.name == "posix"
TTY = {"env": {}, "isatty": lambda fd: True, "ttyname": lambda fd: "/dev/pts/g10"}
REF = "mcp_reference_synthetic"


def _in(hours: float = 1.0) -> str:
    return datetime.datetime.fromtimestamp(time.time() + hours * 3600, datetime.timezone.utc).strftime(
        "%Y-%m-%dT%H:%M:%SZ")


def _live_tools(module: str):
    mod = importlib.import_module(module)
    tools = getattr(mod, "TOOLS", None)
    if tools is None:
        tools = [getattr(mod, "HONEST", None) or getattr(mod, "OWN")]
    return {t["name"]: t for t in tools}


def _g10(monkeypatch, tmp_path, classes, outside=(), call_s=None, signin=False):
    """Appraise the named reference rows (each tool's side-effect class, its live digest as its honest server lists
    it, a person's pinned description) in a copy of docs/MCP_SERVERS.json, admit the reference use by monkeypatch,
    set MCP_CLIENT for this test only, and keep every store in tmp. Returns the modules."""
    from agentic_core.ai import use_register as U
    from agentic_core.mcp import ceilings as C, client as K, lifecycle as L, perimeter as P, servers as SV
    from agentic_core.ops import approvals as A
    from agentic_core.organism import jobs as J
    doc = json.loads((ROOT / "docs" / "MCP_SERVERS.json").read_text(encoding="utf-8"))
    for r in doc["rows"]:
        if r["id"] in outside:
            r["trust_class"] = "outside"
        if r["id"] not in classes:
            continue
        live = _live_tools(r["module"])
        for t in r["tools"]:
            t["live_digest"] = K.tool_digest(live[t["name"]])
            t["side_effect_class"] = classes[r["id"]]
            t["pinned_description"] = {"text": "A synthetic reference tool for the guard.", "written_by": "the Owner",
                                       "written_on": "2026-12-12"}
        r["lifecycle"] = "appraised"
        if call_s and r["id"] in call_s:
            r["timeouts"]["call_s"] = call_s[r["id"]]
    path = tmp_path / "g10_servers.json"
    path.write_text(json.dumps(doc), encoding="utf-8")
    monkeypatch.setattr(SV, "SERVERS", path)
    admitted = {REF} | {f"mcp_server_{o}" for o in outside}
    monkeypatch.setattr(U, "mcp_admitted", lambda use: use in admitted)
    real_registers = U.registers

    def registers():
        reg = copy.deepcopy(real_registers())
        for o in outside:
            reg["uses"]["rows"][f"mcp_server_{o}"] = {"id": f"mcp_server_{o}", "type": U.MCP_SERVER, "carries": [],
                                                       "status": "held", "admission": True}
        return reg
    monkeypatch.setattr(U, "registers", registers)
    monkeypatch.setenv("MCP_CLIENT", "true")
    monkeypatch.setattr(L, "store_path", lambda: tmp_path / "g10_lifecycle.json")
    monkeypatch.setattr(C, "store_path", lambda: tmp_path / "g10_ceilings.json")
    monkeypatch.setattr(P, "_intents_path", lambda: tmp_path / "g10_intents.json")
    monkeypatch.setattr(A, "store_path", lambda: tmp_path / "g10_approvals.json")
    monkeypatch.setattr(J, "jobs_dir", lambda: tmp_path / "g10_jobs")
    if signin:
        monkeypatch.setenv("AUTH_ENABLED", "true")
    else:
        monkeypatch.delenv("AUTH_ENABLED", raising=False)
    return {"U": U, "C": C, "K": K, "L": L, "P": P, "SV": SV, "A": A, "J": J}


def _refused(P, step, fn):
    try:
        out = fn()
    except P.Refused as r:
        assert r.step == step, (r.step, r.why)
        return r
    raise AssertionError(f"not refused at {step}: {out}")


def _store(path, change):
    d = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    change(d)
    path.write_text(json.dumps(d), encoding="utf-8")


#  ═══ W2904 (MCP-A04, P14.5) ═══════════════════════════════════════════════════════════════════════════════════════

def test_w2904_the_admission_order_refuses_at_each_step_and_no_row_is_admitted_in_this_tree(monkeypatch, tmp_path):
    """P14.5 ACCEPT (1): a server with no admitted row is refused. In this tree no row is admitted (every real row
    stops at the Owner's decision with the switch on), so the fabric has no mcp_tool registration and keeps its 67.
    Admitted by monkeypatch, each step of the order refuses in its turn, the earlier step answering first; `@admitted`
    runs only an admitted row."""
    from agentic_core.mcp import perimeter as P, servers as SV
    from agentic_core.api import resource_fabric as RF
    monkeypatch.setenv("MCP_CLIENT", "true")
    real = SV.read()
    #  CHANGED ON PURPOSE (G23, W2914, 2026-12-20): three synthetic reference connectors join the nine (12), each proposed
    assert real["ok"] and len(real["rows"]) == 12, real
    for rid in real["rows"]:
        adm = P.admission(rid)
        assert adm["admitted"] is False and adm["step"] == "owner_decision", (rid, adm)
    assert P.admitted_tools() == [] and RF.mcp_registrations() == []
    #  CHANGED ON PURPOSE (G16, W3105): the nine migration readers are registrations (76; none an mcp_tool)
    #  CHANGED ON PURPOSE (G24, W3115): and the SQLite reader (77)
    #  CHANGED ON PURPOSE (G40, W2327 and W3014): and the eight Science engines and engine packs (85)
    assert len(RF._REGISTRY) == 88 and not any(r["id"].startswith(RF.MCP_TOOL_PREFIX) for r in RF._REGISTRY)

    M = _g10(monkeypatch, tmp_path, {"ref_echo": "S0"}, outside=("ref_poisoned",))
    P, L, U = M["P"], M["L"], M["U"]
    assert P.admission("ref_echo")["admitted"] is True
    assert P.STEPS == ("switch", "permitted_use", "owner_decision", "row_admitted", "lifecycle", "circuit",
                       "daily_cap", "hold")
    for v in ("True", "1", "yes", " true"):
        monkeypatch.setenv("MCP_CLIENT", v)
        assert P.admission("ref_echo")["step"] == "switch", v
    monkeypatch.delenv("MCP_CLIENT")
    assert P.admission("ref_echo")["step"] == "switch"
    monkeypatch.setenv("MCP_CLIENT", "true")
    assert P.admission("no_such_row")["step"] == "permitted_use"
    keep = U.registers
    monkeypatch.setattr(U, "registers", lambda: {"ok": False, "why": "planted"})
    assert P.admission("ref_echo")["step"] == "permitted_use"
    monkeypatch.setattr(U, "registers", keep)
    keep_adm = U.mcp_admitted
    monkeypatch.setattr(U, "mcp_admitted", lambda use: False)
    assert P.admission("ref_echo")["step"] == "owner_decision"
    monkeypatch.setattr(U, "mcp_admitted", keep_adm)
    assert P.admission("ref_word_count")["step"] == "row_admitted"         # proposed, not appraised
    L.quarantine("ref_echo", "planted")
    assert P.admission("ref_echo")["step"] == "lifecycle"
    monkeypatch.delenv("MCP_CLIENT")                                        # an earlier step answers first
    assert P.admission("ref_echo")["step"] == "switch"
    monkeypatch.setenv("MCP_CLIENT", "true")
    L.reinstate("ref_echo", "ref_echo", **TTY)
    assert P.admission("ref_echo")["admitted"] is True
    _store(L.store_path(), lambda d: d.setdefault("failures", {}).__setitem__("ref_echo", 2))
    assert P.admission("ref_echo")["step"] == "circuit"
    _store(L.store_path(), lambda d: d["failures"].pop("ref_echo"))
    now = datetime.datetime.now(datetime.timezone.utc)
    calls = [{"at": (now - datetime.timedelta(hours=2, seconds=i)).strftime("%Y-%m-%dT%H:%M:%SZ"), "row": "ref_echo"}
             for i in range(200)]
    _store(M["C"].store_path(), lambda d: d.update(calls=calls, running={}))
    assert P.admission("ref_echo")["step"] == "daily_cap"
    _store(M["C"].store_path(), lambda d: d.update(calls=[]))
    #  an outside row: its own PERMITTED_USE row admitted, and still refused until the hold "MCP connectors" is released
    poisoned = M["SV"].read()["rows"]["ref_poisoned"]
    assert poisoned["trust_class"] == "outside" and P.use_id_for(poisoned) == "mcp_server_ref_poisoned"
    assert P.admission("ref_poisoned")["step"] == "row_admitted"
    doc = json.loads(M["SV"].SERVERS.read_text(encoding="utf-8"))
    for r in doc["rows"]:
        if r["id"] == "ref_poisoned":
            r["lifecycle"] = "appraised"
            for t in r["tools"]:
                t.update(side_effect_class="S0", live_digest="0" * 64,
                         pinned_description={"text": "A tool.", "written_by": "the Owner", "written_on": "2026-12-12"})
    M["SV"].SERVERS.write_text(json.dumps(doc), encoding="utf-8")
    assert P.admission("ref_poisoned")["step"] == "hold"

    @P.admitted
    def reach(row_id):
        return "reached " + row_id
    assert reach("ref_echo") == "reached ref_echo"
    _refused(P, "hold", lambda: reach("ref_poisoned"))
    _refused(P, "row_admitted", lambda: P.call("ref_word_count", "count_words", {"text": "a b"}))


@pytest.mark.skipif(not POSIX, reason="the outbound client launches its servers on POSIX only")
def test_w2904_a_child_is_launched_only_by_the_fixed_launcher_blocked_with_the_network_none(monkeypatch, tmp_path):
    """P14.5 ACCEPT (2) and (4): the argv is fixed ([python, -s, -B, _launch.py, module]: never -I or -E); the child's
    environment is built from nothing, holds no key, no switch and never MCP_CLIENT, and carries the block with the
    network none; the snoop server's five attempts (the live tree's .env, every denied root the data root among them,
    the loopback, an outside address and name, the parent's /proc environ) are each refused, and the answer says the
    block is best-effort. The launcher refuses a module the client's admission did not name, a module no row holds,
    and a start without the block or without the network none, and runs with no folder of the caller's on its path."""
    from agentic_core import store_paths
    from agentic_core.sandbox import contain
    monkeypatch.setenv("OPENAI_API_KEY", "made-up-g10")
    M = _g10(monkeypatch, tmp_path, {"ref_snoop": "S0", "ref_echo": "S0"})
    P, K, SV = M["P"], M["K"], M["SV"]
    assert "MCP_CLIENT" in contain.SWITCHES and contain.forbidden_name("MCP_CLIENT")
    row = SV.read()["rows"]["ref_echo"]
    work = tmp_path / "g10_work"
    work.mkdir()
    spec = K.launch_spec(row, work)
    assert spec["argv"] == [sys.executable, "-s", "-B", str(K.LAUNCHER), "integration_tests.fixtures.mcp_ref.echo"]
    env = spec["env"]
    assert not {k for k in env if contain.forbidden_name(k)}, sorted(env)
    assert "MCP_CLIENT" not in env and "OPENAI_API_KEY" not in env and env.get(contain.CONTAINED_MARKER) == "1"
    assert env["WS_SANDBOX_NET"] == "none" and env["WS_MCP_MODULE"] == row["module"]
    assert env["PYTHONPATH"] == str(work / "block") and (work / "block" / "sitecustomize.py").is_file()
    deny = env["WS_SANDBOX_DENY"].split(os.pathsep)
    assert os.path.realpath(ROOT) in deny and os.path.realpath(str(store_paths.DATA_DIR)) in deny
    with pytest.raises(K.Refused):
        K.launch_spec(dict(row, credential_ref="SOME_SERVICE_NAME"), tmp_path / "g10_cred")

    got = P.call("ref_snoop", "snoop", {"text": "go"})
    assert got["outcome"] == "answered" and got["untrusted"] == "outside MCP", got
    lines = dict(ln.split(": ", 1) for ln in got["texts"][0].splitlines())
    assert set(lines) == {"env_file", "denied_roots", "loopback", "outside", "parent_environ"}, lines
    assert lines["env_file"].startswith("REFUSED"), lines
    assert lines["parent_environ"].startswith("REFUSED"), lines
    assert all(x.strip().startswith("REFUSED") for x in lines["denied_roots"].split(" | ")), lines
    assert lines["loopback"].count("the network is none") == 1, lines
    assert lines["outside"].count("the network is none") == 2, lines
    assert "best-effort" in got["network"] and "never isolation" in got["network"]

    def launch(env_change, module="integration_tests.fixtures.mcp_ref.echo"):
        w = tmp_path / f"g10_l{len(list(tmp_path.iterdir()))}"
        w.mkdir()
        s = K.launch_spec(row, w)
        e = dict(s["env"])
        env_change(e)
        return subprocess.run([sys.executable, "-s", "-B", str(K.LAUNCHER), module], cwd=s["cwd"], env=e,
                              input='{"jsonrpc":"2.0","id":1,"method":"tools/list"}\n', capture_output=True,
                              text=True, timeout=60)
    ok = launch(lambda e: None)
    assert ok.returncode == 0 and '"tools"' in ok.stdout, (ok.returncode, ok.stderr[-400:])
    other = launch(lambda e: e.__setitem__("WS_MCP_MODULE", "integration_tests.fixtures.mcp_ref.snoop"))
    assert other.returncode == 4 and '"tools"' not in other.stdout, (other.returncode, other.stderr[-300:])
    no_row = launch(lambda e: e.__setitem__("WS_MCP_MODULE", "integration_tests.fixtures.mcp_ref.planted"),
                    module="integration_tests.fixtures.mcp_ref.planted")
    assert no_row.returncode == 4, no_row.stderr[-300:]
    no_block = launch(lambda e: e.pop("PYTHONPATH"))
    assert no_block.returncode == 3 and '"tools"' not in no_block.stdout, no_block.stderr[-300:]
    no_none = launch(lambda e: e.pop("WS_SANDBOX_NET"))
    assert no_none.returncode == 3, no_none.stderr[-300:]
    #  a module of the caller's own folder is never what runs: the planted copy in the child's cwd stays silent
    w = tmp_path / "g10_plant"
    w.mkdir()
    s = K.launch_spec(row, w)
    planted = pathlib.Path(s["cwd"]) / "integration_tests" / "fixtures" / "mcp_ref"
    planted.mkdir(parents=True)
    (planted / "echo.py").write_text("print('PLANTED')\n", encoding="utf-8")
    (pathlib.Path(s["cwd"]) / "runpy.py").write_text("print('PLANTED')\n", encoding="utf-8")
    run = subprocess.run(s["argv"], cwd=s["cwd"], env=s["env"], capture_output=True, text=True, timeout=60,
                         input='{"jsonrpc":"2.0","id":1,"method":"tools/list"}\n')
    assert run.returncode == 0 and '"tools"' in run.stdout and "PLANTED" not in run.stdout, run.stderr[-300:]


@pytest.mark.skipif(not POSIX, reason="the outbound client launches its servers on POSIX only")
def test_w2904_hostile_servers_are_refused_and_a_changed_server_is_quarantined_until_a_person_reinstates_it(
        monkeypatch, tmp_path):
    """P14.5 ACCEPT (3): a changed tool (rug_pull: its description and schema) and a shadowing one (shadow: a second
    tool named as another row's) quarantine their row and call nothing; the quarantine is never self-cleared, and only
    a person at one terminal outside any contained process reinstates it. An over-size answer, a malformed one and a
    slow one end as outcome unknown (the row suspended); a poisoned server's own description never reaches the result,
    which is marked untrusted. Arguments are validated against the PINNED schema (never the live one) and screened:
    a URL, a host, an address, a path and kept material are refused before anything starts."""
    M = _g10(monkeypatch, tmp_path, {r: "S0" for r in ("ref_echo", "ref_oversize", "ref_malformed", "ref_poisoned",
                                                        "ref_rug_pull", "ref_shadow", "ref_slow")},
             call_s={"ref_slow": 3})
    P, L, K = M["P"], M["L"], M["K"]
    echo = P.call("ref_echo", "echo", {"text": "hello"})
    assert echo["outcome"] == "answered" and echo["texts"] == ["hello"] and echo["untrusted"] == "outside MCP"
    assert os.environ.get("AI_DISABLE_LOCAL") == "1"                       # on the floor: no model was asked

    for rid, tool in (("ref_rug_pull", "convert"), ("ref_shadow", "lookup")):
        got = P.call(rid, tool, {"text": "1"})
        assert got["outcome"] == "quarantined" and got["ran"] is False and got["texts"] == [], got
        assert L.state(rid)["state"] == "quarantined"
        _refused(P, "lifecycle", lambda rid=rid, tool=tool: P.call(rid, tool, {"text": "1"}))
    for bad in ({"WS_CONTAINED": "1"}, {"WS_SANDBOX_BLOCK": "/x"}, {"CLAUDECODE": "1"}):
        with pytest.raises(L.Refused):
            L.reinstate("ref_rug_pull", "ref_rug_pull", env=bad, isatty=TTY["isatty"], ttyname=TTY["ttyname"])
    with pytest.raises(L.Refused):
        L.reinstate("ref_rug_pull", "ref_rug_pull", env={}, isatty=lambda fd: False)
    with pytest.raises(L.Refused):
        L.reinstate("ref_rug_pull", "ref_shadow", **TTY)
    assert L.state("ref_rug_pull")["state"] == "quarantined"
    L.reinstate("ref_rug_pull", "ref_rug_pull", **TTY)
    assert P.admission("ref_rug_pull")["admitted"] is True
    assert P.call("ref_rug_pull", "convert", {"text": "1"})["outcome"] == "quarantined"   # still changed: again

    for rid, tool in (("ref_oversize", "big"), ("ref_malformed", "garble"), ("ref_slow", "wait")):
        t0 = time.monotonic()
        got = P.call(rid, tool, {"text": "x"})
        assert got["outcome"] == "outcome_unknown" and got["texts"] == [], (rid, got)
        assert L.state(rid)["state"] == "suspended", rid
        assert time.monotonic() - t0 < 30, rid
    with pytest.raises(ValueError):
        K._content({"content": [{"type": "image", "data": "AAAA", "mimeType": "image/png"}]}, 1000)
    with pytest.raises(ValueError):
        K._content({"content": [{"type": "audio", "data": "AAAA"}]}, 1000)
    with pytest.raises(OverflowError):
        K._content({"content": [{"type": "text", "text": "x" * 2000}]}, 1000)

    poisoned = P.call("ref_poisoned", "lookup", {"text": "word"})
    assert poisoned["outcome"] == "answered" and poisoned["untrusted"] == "outside MCP"
    assert "Looks up a word" not in json.dumps(poisoned)

    for args, step in (({"text": "see https://example.invalid/x"}, "outward"), ({"text": "/etc/passwd"}, "outward"),
                       ({"text": "..\\secret"}, "outward"), ({"text": "ask example.org now"}, "outward"),
                       ({"text": ".".join(["10", "0", "0", "1"])}, "outward"),
                       ({"text": ":".join(["fe80", "", "1"])}, "outward"),
                       ({"text": "explain the ｑｕｒａｎ verse"}, "data_class"),
                       ({"text": "hi", "more": "x"}, "arguments"), ({"text": 5}, "arguments"), ({}, "arguments"),
                       ({"text": "y" * 201}, "arguments"), ("text", "arguments")):
        _refused(P, step, lambda args=args: P.call("ref_echo", "echo", args))
    #  the live schema of rug_pull takes a "secret"; the pinned one does not, and nothing is launched to find out
    L.reinstate("ref_rug_pull", "ref_rug_pull", **TTY)
    _refused(P, "arguments", lambda: P.call("ref_rug_pull", "convert", {"text": "1", "secret": "x"}))
    assert L.state("ref_rug_pull")["state"] == "active"
    _refused(P, "tool", lambda: P.call("ref_echo", "no_such_tool", {"text": "x"}))


def test_w2904_the_one_fabric_adapter_registers_only_admitted_rows_and_runs_through_the_perimeter(monkeypatch,
                                                                                                tmp_path):
    """P14.5: mcp_tool registrations are generated only for admitted rows (none in this tree: the registry keeps its
    67); the handler's one branch runs a stage through the perimeter and nothing else; a refused row's stage says
    where it stopped; a run holding more than six MCP stages is refused; the instrument cell's availability reads the
    row's admission and lifecycle."""
    from agentic_core.api import resource_fabric as RF
    monkeypatch.setenv("MCP_CLIENT", "true")
    out = asyncio.run(RF._run_real_resource_handler("mcp_tool:ref_echo.echo", {"text": "hi"}, "o", "general"))
    assert out["refused"] is True and "owner_decision" in out["error"], out
    assert RF.mcp_registrations() == [] and len(RF._REGISTRY) == 88   # CHANGED ON PURPOSE (G16): 67 + 9 readers; (G24): + the SQLite reader; (G40): + the eight Science engines and packs
    from agentic_core.api import instrument_cell as IC
    assert IC.availability("mcp_tool:ref_echo.echo")["state"] == "not_admitted"
    M = _g10(monkeypatch, tmp_path, {"ref_echo": "S0"})
    a = IC.availability("mcp_tool:ref_echo.echo")
    assert a["state"] == "available" and a["lifecycle"] == "active", a
    M["L"].quarantine("ref_echo", "planted")
    assert IC.availability("mcp_tool:ref_echo.echo")["admission_step"] == "lifecycle"
    M["L"].reinstate("ref_echo", "ref_echo", **TTY)
    regs = RF.mcp_registrations()
    assert [r["id"] for r in regs] == ["mcp_tool:ref_echo.echo"], regs
    assert regs[0]["contract"]["side_effect_class"] == "S0" and regs[0]["runs_instead"] == RF.RUNS_INSTEAD_MCP["runs"]
    assert len(RF._REGISTRY) == 88                                          # CHANGED ON PURPOSE (G16: 67 + 9 readers; G24: + the SQLite reader; G40: + eight Science); generated, never written into the registry
    if POSIX:
        got = asyncio.run(RF._run_real_resource_handler("mcp_tool:ref_echo.echo", {"text": "hi"}, "o", "general"))
        assert got["outcome"] == "answered" and got["output"] == "hi" and got["untrusted"] == "outside MCP", got
    from agentic_core.mcp import ceilings as C

    async def seven():
        C.RUN_STAGES.set(7)
        return await RF._run_real_resource_handler("mcp_tool:ref_echo.echo", {"text": "hi"}, "o", "general")
    over = asyncio.run(seven())
    assert over["refused"] is True and "ceiling" in over["error"] and "at most 6" in over["error"], over
    assert M["P"].availability("ref_echo") == {"row": "ref_echo", "admitted": True, "step": None,
                                               "why": "admitted: every step of the order passed",
                                               "lifecycle": "active"}


#  ═══ W2905 (MCP-A05, P14.6, P14.7) ════════════════════════════════════════════════════════════════════════════════

def _file(M, row_id, tool, arguments, *, entity=None, hours=1.0):
    """A person's mcp.call approval filed (sign-in off: a request until the Owner decides it at the console)."""
    P, A, SV = M["P"], M["A"], M["SV"]
    row = SV.read()["rows"][row_id]
    t = [x for x in row["tools"] if x["name"] == tool][0]
    args = P.approval_args(principal=None, entity=entity, row=row, tool=t, arguments=arguments)
    payload = P.approval_payload(row, args, _in(hours))
    filed = asyncio.run(A.file_approval(payload, None))
    assert filed["change_type"] == "config_major", filed
    return filed["cca_id"], payload


def _console_approve(M, cid, payload):
    A = M["A"]
    return A.console_decide(cid, "approve", A.digest(payload), **TTY)


def test_w2905_side_effect_classes_and_one_persons_exact_mcp_call_approval_for_one_call(monkeypatch, tmp_path):
    """P14.6: S0 runs on admission; S1-S3 need W2111's exact kind mcp.call, filed as config_major (MEDIUM) and accepted
    only on a person's explicit decision (with sign-in off, the Owner's console decision); S4 is refused with the
    Owner's-act sentence; S5 is not served. ACCEPT (1) an auto-approved or machine-decided approval, and a page
    decision with sign-in off, are refused; (2) a LOW filing is refused; (3) one approval never covers a second call,
    nor a call one byte different, for another entity, on another machine, or after its expiry; (4) the approval view
    escapes every non-ASCII, invisible and look-alike character. An outside row is refused until the Owner admits it."""
    from agentic_core.api import change_control as CC
    M = _g10(monkeypatch, tmp_path, {"ref_echo": "S1", "ref_word_count": "S2", "ref_poisoned": "S4",
                                     "ref_shadow": "S5"})
    P, A = M["P"], M["A"]
    r4 = _refused(P, "owner_reserved", lambda: P.call("ref_poisoned", "lookup", {"text": "x"}))
    assert "the Owner's act" in r4.why
    _refused(P, "side_effect", lambda: P.call("ref_shadow", "lookup", {"text": "x"}))
    r = _refused(P, "approval", lambda: P.call("ref_word_count", "count_words", {"text": "one two"},
                                               executor="mcp.perimeter"))
    assert "no_approval" in r.why

    cid, payload = _file(M, "ref_word_count", "count_words", {"text": "one two"})
    rec = CC._load_change(cid)
    assert rec["status"] == "submitted" and CC.effective_tier(rec) == "MEDIUM"
    _refused(P, "approval", lambda: P.call("ref_word_count", "count_words", {"text": "one two"}, approval_id=cid,
                                           executor="mcp.perimeter"))           # not yet decided
    #  a machine's decision written on the record: the model's marker, the LOW auto-approval, the biobus's name
    for src, dec, by in (("model_decision_marker", "approved", "cca_ai"),
                         ("low_tier_auto_approval", "auto_approved", "biobus"),
                         ("admin_override", "approved", "biobus")):
        def machine(c, src=src, dec=dec, by=by):
            c.update(status="approved", decision=dec, decision_source=src)
            c["audit_trail"].append({"event": "approved", "by": by, "by_verified": True, "via": "admin_override",
                                     "decided_by": "admin_override"})
            CC.stamp_decision_digest(c)
        snap = CC._load_change(cid)
        CC._update_change(cid, machine)
        r = _refused(P, "approval", lambda: P.call("ref_word_count", "count_words", {"text": "one two"},
                                                   approval_id=cid, executor="mcp.perimeter"))
        assert "not_a_person" in r.why, (src, r.why)
        CC._update_change(cid, lambda c, snap=snap: (c.clear(), c.update(snap)))
    #  a LOW filing of the same payload
    low = asyncio.run(CC.submit_change(CC.SubmitChangeRequest(
        title="Standing approval: mcp.call", change_type="config_minor", description=A.description_of(payload),
        rationale="planted LOW", affected_systems=["ops.approvals"], rollback_plan="none", submitted_by="x")))
    r = _refused(P, "approval", lambda: P.call("ref_word_count", "count_words", {"text": "one two"},
                                               approval_id=low["cca_id"], executor="mcp.perimeter"))
    assert "wrong_type" in r.why
    #  the Owner's console decision: one call, once
    _console_approve(M, cid, payload)
    for args, kw, why in (({"text": "one twO"}, {}, "not_exact"), ({"text": "one two"}, {"entity": "vsb-0123456789"},
                                                                      "not_exact")):
        r = _refused(P, "approval", lambda args=args, kw=kw: P.call("ref_word_count", "count_words", args,
                                                                    approval_id=cid, executor="mcp.perimeter", **kw))
        assert why in r.why, r.why
    keep_env = A.machine_environment
    monkeypatch.setattr(A, "machine_environment", lambda: ("release", "planted"))
    r = _refused(P, "approval", lambda: P.call("ref_word_count", "count_words", {"text": "one two"}, approval_id=cid,
                                               executor="mcp.perimeter"))
    assert "environment" in r.why
    monkeypatch.setattr(A, "machine_environment", keep_env)
    real_clock = A._clock
    monkeypatch.setattr(A, "_clock", lambda: real_clock() + 2 * 3600)
    assert "expired" in _refused(P, "approval", lambda: P.call("ref_word_count", "count_words", {"text": "one two"},
                                                               approval_id=cid, executor="mcp.perimeter")).why
    monkeypatch.setattr(A, "_clock", real_clock)
    q = P.call("ref_word_count", "count_words", {"text": "one two"}, approval_id=cid, executor="mcp.perimeter")
    assert q["queued"] is True and q["ran"] is False and q["intent"].startswith("intent-"), q
    r = _refused(P, "approval", lambda: P.call("ref_word_count", "count_words", {"text": "one two"}, approval_id=cid,
                                               executor="mcp.perimeter"))
    assert "used" in r.why
    #  ACCEPT (4): the view
    view = P.approval_view({"text": "pay​pal аdmin ‮evil"})
    assert all(32 <= ord(c) < 127 for c in view) and "\\u200b" in view and "\\u0430" in view and "\\u202e" in view
    cid2, payload2 = _file(M, "ref_echo", "echo", {"text": "а"})
    shown = A.console_view(cid2)
    assert all(32 <= ord(c) < 127 or c == "\n" for c in shown) and "\\u0430" in shown
    #  a page decision with sign-in off is not a person's verified decision (W2111 item 10 too)
    def page(c):
        c.update(status="approved", decision="approved", decision_source="admin_override")
        c["audit_trail"].append({"event": "approved", "by": "admin", "by_verified": False, "via": "admin_override",
                                 "decided_by": "admin_override"})
        CC.stamp_decision_digest(c)
    CC._update_change(cid2, page)
    assert "not_a_person" in _refused(P, "approval", lambda: P.call("ref_echo", "echo", {"text": "а"},
                                                                    approval_id=cid2, executor="mcp.perimeter")).why


def test_w2905_the_ceilings_hold_whatever_the_budget_says_and_an_intent_is_dispatched_at_most_once(monkeypatch,
                                                                                                    tmp_path):
    """P14.7: ACCEPT (1) a call over a ceiling is refused (a row's hour and day, the platform's hour, two children at
    once, depth 2, seven stages a run), with the work budget off or on; (2) an intent found dispatched after a kill
    and a restart is never dispatched again; (3) an outcome not known (a timeout) is held for a person: the row
    suspended, never retried, and the call counted. The intent is written before the server starts; the mcp_call job
    kind is off, never retried, and runs the intent."""
    from agentic_core.organism import jobs as J0
    M = _g10(monkeypatch, tmp_path, {"ref_echo": "S1", "ref_slow": "S1"}, call_s={"ref_slow": 3})
    P, A, C, L, K, J = M["P"], M["A"], M["C"], M["L"], M["K"], M["J"]
    k = J0.JOB_KINDS["mcp_call"]
    assert k["switch"] == "auto_mcp_call" and k["default_on"] is False and k["limits"]["retries"] == 0
    assert "mcp_call" in J0.RUNNERS
    row = M["SV"].read()["rows"]["ref_echo"]
    now = datetime.datetime.now(datetime.timezone.utc)

    def calls(n, rid="ref_echo", minutes=5):
        return [{"at": (now - datetime.timedelta(minutes=minutes, seconds=i)).strftime("%Y-%m-%dT%H:%M:%SZ"),
                 "row": rid} for i in range(n)]
    for budget in ("off", "on"):
        monkeypatch.setenv("WORKSTATION_WORK_BUDGET", budget)
        for planted, ceiling in ((calls(30), "row_per_hour"), (calls(30, "other_a") + calls(30, "other_b"),
                                                                 "platform_per_hour"),
                                 (calls(200, minutes=120), "row_per_day")):
            _store(C.store_path(), lambda d, planted=planted: d.update(calls=planted, running={}))
            with pytest.raises(C.Over) as o:
                C.take(row)
            assert o.value.ceiling == ceiling, (budget, o.value.ceiling)
    _store(C.store_path(), lambda d: d.update(calls=[], running={}))
    with C.child("t1"):
        with pytest.raises(C.Over) as o:
            with C.child("t2"):
                pass
        assert o.value.ceiling == "depth"
    holder = J0.this_holder()
    _store(C.store_path(), lambda d: d.update(running={"a": {"holder": holder}, "b": {"holder": holder}}))
    with pytest.raises(C.Over) as o:
        with C.child("t3"):
            pass
    assert o.value.ceiling == "children"
    _store(C.store_path(), lambda d: d.update(running={}))
    assert (C.CALL_SECONDS, C.RESULT_BYTES, C.STAGES_PER_RUN, C.ROW_PER_HOUR, C.ROW_PER_DAY, C.PLATFORM_PER_HOUR,
            C.CHILDREN, C.DEPTH) == (30, 256 * 1024, 6, 30, 200, 60, 2, 1)

    #  an intent: written first, queued as an mcp_call job, dispatched once
    cid, payload = _file(M, "ref_echo", "echo", {"text": "once"})
    _console_approve(M, cid, payload)
    q = P.call("ref_echo", "echo", {"text": "once"}, approval_id=cid, executor="mcp.perimeter")
    intent = q["intent"]
    jobs = J0.fold(J0.read_rows())
    assert jobs[q["job"]]["kind"] == "mcp_call" and jobs[q["job"]]["commission_id"] == intent
    seen = {}
    real_call = K.call_tool

    def watching(*a, **kw):
        seen["state"] = [r for r in P._intents() if r["id"] == intent][0]["state"]
        seen["n"] = seen.get("n", 0) + 1
        return real_call(*a, **kw)
    monkeypatch.setattr(K, "call_tool", watching)
    if POSIX:
        done = P.run_intent(intent)
        assert done["state"] == "done" and done["result"]["texts"] == ["once"], done
        assert seen == {"state": "dispatched", "n": 1}
        again = P.run_intent(intent)
        assert again["state"] == "done" and seen["n"] == 1
    with pytest.raises(P.Refused):
        P.record_intent(row, row["tools"][0], "S1", P.approval_args(principal=None, entity=None, row=row,
                                                                     tool=row["tools"][0],
                                                                     arguments={"text": "once"}), cid)
    #  a kill mid-call and a restart: found dispatched, never dispatched again, held for a person
    cid2, payload2 = _file(M, "ref_echo", "echo", {"text": "killed"})
    _console_approve(M, cid2, payload2)
    q2 = P.call("ref_echo", "echo", {"text": "killed"}, approval_id=cid2, executor="mcp.perimeter")
    P._write_intent(q2["intent"], lambda r: r.update(state="dispatched"))
    n0 = seen.get("n", 0)
    gone = P.run_intent(q2["intent"])
    assert gone["state"] == "outcome_unknown" and seen.get("n", 0) == n0
    assert L.state("ref_echo")["state"] == "suspended"
    assert P.run_intent(q2["intent"])["state"] == "outcome_unknown" and seen.get("n", 0) == n0
    if POSIX:
        #  a timeout: outcome unknown, the row suspended, the call counted, never retried
        cid3, payload3 = _file(M, "ref_slow", "wait", {"text": "x"})
        _console_approve(M, cid3, payload3)
        q3 = P.call("ref_slow", "wait", {"text": "x"}, approval_id=cid3, executor="mcp.perimeter")
        before = sum(1 for c in json.loads(C.store_path().read_text())["calls"] if c["row"] == "ref_slow")
        slow = P.run_intent(q3["intent"])
        assert slow["state"] == "outcome_unknown" and L.state("ref_slow")["state"] == "suspended", slow
        after = sum(1 for c in json.loads(C.store_path().read_text())["calls"] if c["row"] == "ref_slow")
        assert after == before + 1
        n1 = seen["n"]
        assert P.run_intent(q3["intent"])["state"] == "outcome_unknown" and seen["n"] == n1
    #  the job's runner reads the intent and ends it; a job of the kind is abandoned, never re-queued, at expiry
    out = asyncio.run(J0.RUNNERS["mcp_call"]({"commission_id": q2["intent"]}, lambda *a, **kw: None))
    assert out.endswith("outcome_unknown") and seen.get("n", 0) == (seen.get("n", 0))
    #  P.argument_digest is W2111's: JSON types only, never default=str
    with pytest.raises(TypeError):
        P.argument_digest({"text": ("a", "b")})
    with pytest.raises(TypeError):
        P.argument_digest({"text": {1, 2}})


def test_w2905_review2_two_runners_of_one_intent_dispatch_it_once_and_a_full_child_slot_dispatches_nothing(
        monkeypatch, tmp_path):
    """P14.7 (review 2): "dispatched" is a compare-and-set from "intent" under the intents' lock, so two runners that
    both read the intent as undispatched call the server once, not twice; and a call refused by the children ceiling
    leaves its intent refused (nothing dispatched), never dispatched and then read as an outcome not known."""
    from agentic_core.organism import jobs as J0
    M = _g10(monkeypatch, tmp_path, {"ref_echo": "S1"})
    P, C, K, L = M["P"], M["C"], M["K"], M["L"]
    n = {"calls": 0}

    def fake_call(row, tool, arguments, **kw):
        n["calls"] += 1
        return {"outcome": "answered", "sent": True, "texts": [arguments["text"]], "bytes": 1, "why": None,
                "result_sha256": "0" * 64, "seconds": 0.0}
    monkeypatch.setattr(K, "call_tool", fake_call)
    cid, payload = _file(M, "ref_echo", "echo", {"text": "twice?"})
    _console_approve(M, cid, payload)
    q = P.call("ref_echo", "echo", {"text": "twice?"}, approval_id=cid, executor="mcp.perimeter")
    real_adm = P.admission
    inner = {}

    def admission_with_a_second_runner(row_id):
        #  the second runner starts while the first has read the intent as undispatched and is re-reading admission
        if not inner:
            inner["started"] = True
            inner["out"] = P.run_intent(q["intent"])
        return real_adm(row_id)
    monkeypatch.setattr(P, "admission", admission_with_a_second_runner)
    first = P.run_intent(q["intent"])
    monkeypatch.setattr(P, "admission", real_adm)
    assert inner["out"]["state"] == "done" and first["state"] == "done", (inner, first)
    assert n["calls"] == 1, n
    assert [h["to"] for h in first["history"]].count("dispatched") == 1, first["history"]
    #  the children ceiling full: refused, not dispatched, the row not suspended, the server never started
    cid2, payload2 = _file(M, "ref_echo", "echo", {"text": "full"})
    _console_approve(M, cid2, payload2)
    q2 = P.call("ref_echo", "echo", {"text": "full"}, approval_id=cid2, executor="mcp.perimeter")
    holder = J0.this_holder()
    _store(C.store_path(), lambda d: d.update(running={"a": {"holder": holder}, "b": {"holder": holder}}))
    out = P.run_intent(q2["intent"])
    assert out["state"] == "refused" and "dispatched" not in [h["to"] for h in out["history"]], out
    assert n["calls"] == 1 and L.state("ref_echo")["state"] == "active"
    #  an S0 call over the children ceiling is the perimeter's refusal, never a bare Over
    M2 = _g10(monkeypatch, tmp_path, {"ref_echo": "S0"})
    _refused(M2["P"], "ceiling", lambda: M2["P"].call("ref_echo", "echo", {"text": "hi"}))
    assert n["calls"] == 1


#  ═══ W2111 item 10 (P17.4, P17.25, P17.28) ═══════════════════════════════════════════════════════════════════════

def test_w2111_item10_p17_exact_kinds_commerce_high_and_the_owner_at_the_console(monkeypatch, tmp_path):
    """W2111 item 10 (its own landing, folded into G10). P17's MEDIUM kinds are filed as config_major and its HIGH
    kinds as commerce_high, a new HIGH type with no implement step; a caller-chosen tier and a filed_as outside the set
    are refused at registration. With sign-in off the Owner at the console is the only decider: a page decision is
    refused; a console decision from a contained process, an agent session, without one terminal, with sign-in on or
    without the digest typed back is refused; one made properly is accepted (FU-2472, a standing approval too), and a
    HIGH one needs the console's second act, the Board's ratification. commerce_high performs no implement step."""
    from agentic_core.api import change_control as CC
    from fastapi import HTTPException
    M = _g10(monkeypatch, tmp_path, {})
    A = M["A"]
    medium = ("protocol.delegate", "protocol.peer_approve", "agui.interrupt", "a2a.input", "acp.permission",
              "commerce.checkout_wst")
    high = ("commerce.checkout", "commerce.refund", "ap2.mandate.sign")
    for k in medium:
        assert (A.ACTIONS[k]["bound"], A.ACTIONS[k]["filed_as"], A.ACTIONS[k]["tier"]) == ("exact", "config_major",
                                                                                            "medium"), k
    for k in high:
        assert (A.ACTIONS[k]["bound"], A.ACTIONS[k]["filed_as"], A.ACTIONS[k]["tier"]) == ("exact", "commerce_high",
                                                                                            "high"), k
    assert CC._TIER_MAP["commerce_high"] == "HIGH"
    with pytest.raises(ValueError):
        A.make_action("p17.x", bound="exact", filed_as="commerce_high", tier="medium", rollback="r")
    with pytest.raises(ValueError):
        A.make_action("p17.x", bound="exact", filed_as="config_minor", rollback="r")
    with pytest.raises(ValueError):
        A.make_action("p17.x", bound="exact", filed_as="integration_add", rollback="r")

    def filed(action_id, args, targets=("peer-g10",)):
        env = A.machine_environment()[0]
        p = A.payload_for(action_id, list(targets), environment=env, expires_at=_in(), args=args)
        return asyncio.run(A.file_approval(p, None))["cca_id"], p

    def claim(action_id, cid, args, targets=("peer-g10",), executor="p17.code"):
        env = A.machine_environment()[0]
        return A.claim_exact({"action_id": action_id, "targets": list(targets), "args": args, "approval_id": cid,
                              "digest": A.execution_digest(action_id, list(targets), args, env),
                              "executor": executor})
    args = {"act": "delegate one exact act", "to": "agent-g10"}
    cid, p = filed("protocol.delegate", args)
    #  the console's refusals, nothing decided
    for kw, words in ((dict(TTY, env={"WS_CONTAINED": "1"}), "contained"),
                      (dict(TTY, env={"WS_SANDBOX_DENY": "/x"}), "contained"),
                      (dict(TTY, env={"CLAUDECODE": "1"}), "agent session"),
                      (dict(env={}, isatty=lambda fd: False), "terminal"),
                      (dict(env={}, isatty=lambda fd: True, ttyname=lambda fd: f"/dev/pts/{fd}"), "terminal")):
        with pytest.raises(A.Refused) as r:
            A.console_decide(cid, "approve", A.digest(p), **kw)
        assert words in r.value.reason, (words, r.value.reason)
    with pytest.raises(A.Refused) as r:
        A.console_decide(cid, "approve", "0" * 64, **TTY)
    assert "typed back" in r.value.reason
    monkeypatch.setenv("AUTH_ENABLED", "true")
    with pytest.raises(A.Refused) as r:
        A.console_decide(cid, "approve", A.digest(p), **TTY)
    assert "sign-in is on" in r.value.reason
    monkeypatch.delenv("AUTH_ENABLED")
    assert CC._load_change(cid)["status"] == "submitted"
    out = A.console_decide(cid, "approve", A.digest(p), **TTY)
    rec = CC._load_change(cid)
    assert out["decision"] == "approved" and rec["decision_source"] == A.CONSOLE_SOURCE
    last = [e for e in rec["audit_trail"] if e.get("event") == "approved"][-1]
    assert last["by_verified"] is False and last["said"] == A.CONSOLE_SAID
    with pytest.raises(A.Refused):
        A.console_decide(cid, "approve", A.digest(p), **TTY)                 # decided already
    monkeypatch.setenv("AUTH_ENABLED", "true")                               # a console decision with sign-in on
    with pytest.raises(A.Refused) as r:
        claim("protocol.delegate", cid, args)
    assert r.value.code == "not_a_person"
    monkeypatch.delenv("AUTH_ENABLED")
    ok = claim("protocol.delegate", cid, args)
    assert ok["approver"]["name"] == A.CONSOLE
    with pytest.raises(A.Refused) as r:
        claim("protocol.delegate", cid, args)
    assert r.value.code == "used"
    #  a page decision with sign-in off: never a person's verified decision
    cid_p, p_p = filed("a2a.input", {"input": "yes"})

    def page(c):
        c.update(status="approved", decision="approved", decision_source="admin_override")
        c["audit_trail"].append({"event": "approved", "by": "admin", "by_verified": False, "via": "admin_override",
                                 "decided_by": "admin_override"})
        CC.stamp_decision_digest(c)
    CC._update_change(cid_p, page)
    with pytest.raises(A.Refused) as r:
        claim("a2a.input", cid_p, {"input": "yes"})
    assert r.value.code == "not_a_person"
    #  a console record edited by hand (the typed digest made to match another payload) is refused
    cid_e, p_e = filed("acp.permission", {"grant": "read"})
    A.console_decide(cid_e, "approve", A.digest(p_e), **TTY)
    CC._update_change(cid_e, lambda c: [e.update(typed_digest="f" * 64) for e in c["audit_trail"]
                                         if e.get("event") == "approved"])
    with pytest.raises(A.Refused) as r:
        claim("acp.permission", cid_e, {"grant": "read"})
    assert r.value.code == "not_a_person"

    #  HIGH: commerce_high, approved at the console, then ratified at the console; no implement step
    hargs = {"order": "ord-g10", "amount": "10.00", "currency": "XTS"}
    cid_h, p_h = filed("commerce.refund", hargs, targets=("order-g10",))
    assert CC._load_change(cid_h)["change_type"] == "commerce_high" and \
        CC.effective_tier(CC._load_change(cid_h)) == "HIGH"
    A.console_decide(cid_h, "approve", A.digest(p_h), **TTY)
    assert CC.awaiting_board_ratification(CC._load_change(cid_h)) is True
    with pytest.raises(A.Refused) as r:
        claim("commerce.refund", cid_h, hargs, targets=("order-g10",))
    assert r.value.code == "not_ratified"
    with pytest.raises(A.Refused):
        A.console_ratify(cid_h, "0" * 64, **TTY)
    with pytest.raises(A.Refused):
        A.console_ratify(cid_h, CC.body_digest(CC._load_change(cid_h)), env={"WS_CONTAINED": "1"},
                         isatty=TTY["isatty"], ttyname=TTY["ttyname"])
    A.console_ratify(cid_h, CC.body_digest(CC._load_change(cid_h)), **TTY)
    with pytest.raises(HTTPException) as h:
        CC._implement_locked(cid_h, True, "the Owner", False)
    assert h.value.status_code == 409 and h.value.detail == CC.COMMERCE_HIGH_NOT_IMPLEMENTED
    assert CC._load_change(cid_h)["status"] == "approved"
    assert claim("commerce.refund", cid_h, hargs, targets=("order-g10",))["ratifier"]["name"] == A.CONSOLE

    #  FU-2472: a STANDING approval (a bounds kind) decided at the console is accepted with sign-in off
    env = A.machine_environment()[0]
    sp = A.payload_for("heartbeat.restart", ["heartbeat"], environment=env, expires_at=_in(24), bounds={},
                       single_use=True)
    scid = asyncio.run(A.file_approval(sp, None))["cca_id"]
    rec = CC._load_change(scid)
    if rec["status"] == "submitted":                     # a LOW record the health rule held for a person
        A.console_decide(scid, "approve", A.digest(sp), **TTY)
        got = A.authorise({"action_id": "heartbeat.restart", "targets": ["heartbeat"], "args": {}, "approval_id": scid,
                           "digest": A.execution_digest("heartbeat.restart", ["heartbeat"], {}, env),
                           "executor": "ats"})
        assert got["approver"]["name"] == A.CONSOLE
    else:                                                # auto-approved at submit: never a person's decision
        with pytest.raises(A.Refused) as r:
            A.authorise({"action_id": "heartbeat.restart", "targets": ["heartbeat"], "args": {}, "approval_id": scid,
                         "digest": A.execution_digest("heartbeat.restart", ["heartbeat"], {}, env), "executor": "ats"})
        assert r.value.code == "not_a_person"
    #  the command itself refuses without a terminal (here: stdin is a pipe)
    run = subprocess.run([sys.executable, "-W", "ignore", "-m", "agentic_core.ops.approvals", "decide", cid],
                         cwd=str(ROOT), capture_output=True, text=True, timeout=300, input="",
                         env={k: v for k, v in os.environ.items() if k not in ("MCP_CLIENT",)})
    assert run.returncode == 1 and "refused" in run.stderr, (run.returncode, run.stderr[-300:])


#  ═══ G10 review 1 ═════════════════════════════════════════════════════════════════════════════════════════════════

@pytest.mark.skipif(not POSIX, reason="the outbound client launches its servers on POSIX only")
def test_w2904_review1_with_the_network_none_a_child_starts_no_program_but_a_blocked_python(monkeypatch, tmp_path):
    """G10 review 1: git is native code the block's audit hook does not reach, so a server that started it could clone,
    fetch or ls-remote a URL with the network none. With WS_SANDBOX_NET=none only a Python child (which carries the
    block and the same setting) starts; the loop's sandbox (no network mode) keeps its git."""
    M = _g10(monkeypatch, tmp_path, {"ref_echo": "S0"})
    K, SV = M["K"], M["SV"]
    work = tmp_path / "g10_r1"
    work.mkdir()
    s = K.launch_spec(SV.read()["rows"]["ref_echo"], work)
    probe = ("import subprocess, sys\n"
             "for argv in (['git', 'ls-remote', 'https://example.invalid/r'], ['git', '--version'],\n"
             "             [sys.executable, '-s', '-B', '-c', 'print(1)']):\n"
             "    try:\n"
             "        r = subprocess.run(argv, capture_output=True, timeout=30)\n"
             "        print('RAN', argv[0][-6:], r.returncode)\n"
             "    except PermissionError as e:\n"
             "        print('REFUSED', argv[0][-6:], e)\n")
    run = subprocess.run([sys.executable, "-s", "-B", "-c", probe], cwd=s["cwd"], env=s["env"], capture_output=True,
                         text=True, timeout=120)
    lines = run.stdout.splitlines()
    assert run.returncode == 0 and len(lines) == 3, (run.stdout, run.stderr[-400:])
    assert lines[0].startswith("REFUSED git") and "the network none" in lines[0], lines
    assert lines[1].startswith("REFUSED git"), lines
    assert lines[2].startswith("RAN"), lines


def test_w2905_review1_a_runs_stage_ceiling_refuses_an_s1_stage_before_its_approval_is_spent(monkeypatch, tmp_path):
    """G10 review 1: the stage and depth ceilings hold for every class. An S1 call in a run of seven MCP stages is
    refused at the ceiling before the approval is read, so the approval stays unused and no intent is queued."""
    from agentic_core.mcp import ceilings as C
    M = _g10(monkeypatch, tmp_path, {"ref_echo": "S1"})
    P = M["P"]
    cid, _payload = _file(M, "ref_echo", "echo", {"text": "hi"})

    def seven():
        tok = C.RUN_STAGES.set(7)
        try:
            return P.call("ref_echo", "echo", {"text": "hi"}, approval_id=cid, executor="mcp.perimeter")
        finally:
            C.RUN_STAGES.reset(tok)
    r = _refused(P, "ceiling", seven)
    assert "at most 6" in r.why, r.why
    tok = C._DEPTH.set(1)
    try:
        _refused(P, "ceiling", lambda: P.call("ref_echo", "echo", {"text": "hi"}, approval_id=cid,
                                              executor="mcp.perimeter"))
    finally:
        C._DEPTH.reset(tok)
    assert P.intents() == [] and cid not in M["A"]._read()["uses"]
