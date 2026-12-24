"""Merged round G73 - agent protocols 3 (P17.14, P17.21 part, P17.22, P17.37 part, P17.42 part).

One guard per row, each driving its ACCEPT as far as this round builds it:
  test_g73_fu2853_  A2A's stream written through AP-14's event writer (agui/log.py), no second log;
  test_g73_fu2912_  A2UI's fourteen components drawn through packages/ui primitives (the rules, the exports, the imports);
  test_g73_fu2840_  the chain's ceilings into the N04 job's limits and the spend ledger; ACP's run clearance row;
  test_g73_fu2952_  acp.permission raised to a person through the one approvals path, the session waiting for them;
  test_g73_fu2872_  every frame of the ACP agent face against the vendored ACP v1 schema; no model but the native slot;
  test_g73_fu2873_  the ACP agent face starts on its own PERMITTED_USE row;
  test_g73_fu2888_  commerce peers scoped to ACP_COMMERCE and the event's type, receive mounted on the listener.
Every switch stays off outside the test's own monkeypatch; nothing connects outward (the fixtures' socket spies)."""
from __future__ import annotations

import ast
import asyncio
import datetime
import io
import json
import pathlib
import re
import sys
import time

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from integration_tests.test_g32_a2a import (  # noqa: E402,F401 - the fixture and its helpers, reused
    g32, _approval, _client, _decide, _in, _in_msg, _peer, _rpc, _signed, _sse_ids, CLS, HOST, OWNER)
from integration_tests.test_g34_federation import g34, _acp_peer, _Agent, _acp_ready  # noqa: E402,F401


# ═══ FU-2853 (P17.14): the A2A stream through AP-14's writer ═════════════════════════════════════════════════════

def test_g73_fu2853_a2a_stream_events_are_written_through_the_agui_writer_and_resumed_from_it(g32):
    """L1 a task's streamed events (ids 1, 2, 3) are CUSTOM ws.a2a events of the task's own run in AP-14's durable log,
    under the peer's folder (a digest, never the id), the run ended at the terminal state; the task store keeps only the
    cursor (no "events" list: no second log); L2 resubscribe answers exactly the missed events from that log, a replay
    the same bytes; L3 a run no longer kept (swept past its period) refuses a resume (410), never a gap; L4 past the
    log's bound nothing more is written and the stream answers what was kept."""
    M = g32
    TK, ST = M["TK"], M["ST"]
    from agentic_core.interop.agui import events as E, log as L
    M["mp"].setenv("A2A_LISTEN", "true")
    c = _client()
    peer = _peer(M, operational=False)
    r = _rpc(c, peer, "SendStreamingMessage", {"message": _in_msg("m-73")})
    assert r.status_code == 200 and _sse_ids(r.text) == [1], r.text
    tid = json.loads(r.text.split("data: ", 1)[1])["result"]["task"]["id"]
    with TK._locked() as d:
        _decide(M["A"], d["tasks"][0]["approval_id"])
    TK.take_up(tid)
    TK.add_artifact(tid, {"artifactId": "a-1", "parts": [{"text": "three rows"}]}, CLS)
    assert _rpc(c, peer, "CancelTask", {"id": tid}).status_code == 200
    full = _rpc(c, peer, "SubscribeToTask", {"id": tid})
    assert _sse_ids(full.text) == [1, 2, 3], full.text
    #  L1
    assert "ws.a2a" in E.CUSTOM_NAMES
    with TK._locked() as d:
        rec = dict(next(t for t in d["tasks"] if t["id"] == tid))
    assert "events" not in rec and rec["event_next"] == 4 and rec.get("event_run"), rec
    owner = L.peer_owner(peer["id"])
    assert peer["id"] not in owner and owner.startswith("p-")
    evs = L.events(owner, rec["event_run"])
    a2a = [e["value"] for _i, e in evs if e["type"] == "CUSTOM" and e["name"] == "ws.a2a"]
    assert [v["n"] for v in a2a] == [1, 2, 3] and [v["kind"] for v in a2a] == ["task", "artifact", "status"], a2a
    assert evs[0][1]["type"] == "RUN_STARTED" and evs[-1][1]["type"] == "RUN_FINISHED"
    assert L.status(owner, rec["event_run"]) == "finished"
    assert L.header(owner, rec["event_run"])["data_class"] == "peer_material"
    #  L2
    again = _rpc(c, peer, "SubscribeToTask", {"id": tid}, headers={"Last-Event-ID": "1"})
    assert _sse_ids(again.text) == [2, 3]
    assert _rpc(c, peer, "SubscribeToTask", {"id": tid}, headers={"Last-Event-ID": "1"}).text == again.text
    #  L4 the log's bound: nothing more is written, the stream answers what was kept
    r2 = _rpc(c, peer, "SendStreamingMessage", {"message": _in_msg("m-74")})
    t2 = json.loads(r2.text.split("data: ", 1)[1])["result"]["task"]["id"]
    with TK._locked() as d:
        rec2 = dict(next(t for t in d["tasks"] if t["id"] == t2))
    M["mp"].setattr(L, "MAX_EVENTS", 2)
    with TK._locked() as d:
        x = next(t for t in d["tasks"] if t["id"] == t2)
        x["artifacts"] = [{"artifactId": "a-9", "parts": [{"text": "x"}]}]
        TK._save(d, x)
    ST.observe(t2)
    with TK._locked() as d:
        x = dict(next(t for t in d["tasks"] if t["id"] == t2))
    assert x["event_closed"] is True and x["event_next"] == rec2["event_next"], x
    assert _sse_ids(_rpc(c, peer, "SubscribeToTask", {"id": t2}).text) == [1]
    #  L3
    assert L.sweep(now=L._now() + datetime.timedelta(days=L.KEEP_DAYS + 1)) >= 1
    gone = _rpc(c, peer, "SubscribeToTask", {"id": tid}, headers={"Last-Event-ID": "1"})
    assert gone.status_code == 410 and gone.json()["error"]["message"] == ST.GONE
    src = (ROOT / "agentic_core/interop/a2a/stream.py").read_text(encoding="utf-8")
    assert 'rec.setdefault("events"' not in src and "L.append(" in src
    assert M["spy"] == []


# ═══ FU-2912 (P17.21): A2UI drawn through packages/ui ════════════════════════════════════════════════════════════

def test_g73_fu2912_every_catalogue_component_but_the_chart_is_drawn_through_a_packages_ui_primitive():
    """L1 every component of the rules but the chart names packages/ui:<Export> (the two rules files the same bytes);
    L2 each export is defined in packages/ui (primitives.tsx), exported by its index, and imported by the surface from
    @workstation/ui; L3 the surface draws no native control or element of its own any more (no <input>, <select>,
    <textarea>, <hr>, <img>, <ul>, <ol>, <h2>-<h4>, role="tab"); L4 the primitives keep the design tokens only (no hex
    colour, no position over the page, no markup from a string)."""
    rules = json.loads((ROOT / "agentic_core/interop/a2ui/rules.json").read_text(encoding="utf-8"))
    assert (ROOT / "packages/ui/src/a2ui_rules.json").read_bytes() == (
        ROOT / "agentic_core/interop/a2ui/rules.json").read_bytes()
    prim = (ROOT / "packages/ui/src/primitives.tsx").read_text(encoding="utf-8")
    index = (ROOT / "packages/ui/src/index.tsx").read_text(encoding="utf-8")
    surface = (ROOT / "apps/workstation-superapp/src/components/a2ui/A2UISurface.tsx").read_text(encoding="utf-8")
    imported = re.search(r"import \{([^}]*)\} from '@workstation/ui';", surface)
    assert imported, "the surface imports its primitives from @workstation/ui"
    names = {n.strip() for n in imported.group(1).split(",") if n.strip()}
    assert "export * from './primitives';" in index
    ui = 0
    for name, c in rules["components"].items():
        form, _, what = c["primitive"].partition(":")
        if name == "Chart":
            assert c["primitive"] == "app:ChartFrame"
            continue
        assert form == "packages/ui", (name, c["primitive"])
        ui += 1
        assert what in names, (name, what)
        if what != "Button":
            assert re.search(rf"export const {what}\b", prim), (name, what)
    assert ui == 15                                         # Button, and the fourteen FU-2912 moved
    code = re.sub(r"//[^\n]*", "", surface)
    for tag in ("<input", "<select", "<textarea", "<hr", "<img", "<ul", "<ol", "<h2", "<h3", "<h4", 'role="tab"',
                "<L ", "<H "):
        assert tag not in code, tag
    pcode = re.sub(r"//[^\n]*", "", prim)
    assert not re.search(r"#[0-9a-fA-F]{3,8}\b", pcode)
    for bad in ("dangerouslySetInnerHTML", "position: 'fixed'", "fixed inset", "createElement", "fetch("):
        assert bad not in pcode, bad


# ═══ FU-2840 (P17.22): ceilings into the job's limits and the spend ledger; ACP's run clearance ══════════════════

def _acp_root(M, *, budget=0, work_units=2, hours=1.0, holder="agent:fixture_acp", digest="a" * 64):
    A, D = M["A"], M["D"]
    exp = _in(hours)
    scope = {"protocols": ["ACP_CLIENT"], "operations": ["acp.turn"], "entities": [],
             "data_classes": ["repository_text"]}
    ceil = {"budget_pence": budget, "work_units": work_units, "depth_left": 0, "fanout_left": 0}
    args = D.root_args("platform", holder, D.norm_scope(scope), D.norm_ceilings(ceil, exp), digest, exp)
    cid = _approval(A, "protocol.delegate", [holder], args)
    return D.issue_root(principal="platform", holder=holder, scope=scope, ceilings=ceil, payload_digest=digest,
                        expires_at=exp, approval_id=cid)["id"]


def test_g73_fu2840_the_chains_ceilings_reach_the_jobs_limits_and_the_spend_ledger(g32):
    """L1 an ACP turn admitted under a person's delegation enqueues its acp.turn job with limits LOWERED to the chain:
    its work units the job's tool calls, its seconds no later than the deadline (never above the kind's own);
    L2 the spend ledger's maximum for a call commissioned by the delegation is the chain's budget in micro-units of
    pounds (pence x 10,000), nothing for a budget of nothing, refused across currencies or once revoked; reserve()
    reads it for every dlg- commission and only ever lowers the commission's maximum (the cap untouched);
    L3 ACP's run clearance row: acp.turn -> acp.permission, a registered EXACT MEDIUM kind, claimed by the session's
    through_approvals (as agui.interrupt and a2a.input are by theirs); CLEARANCE at admission stays empty."""
    M = g32
    AD, D, J = M["AD"], M["D"], M["J"]
    from agentic_core.ops import approvals
    did = _acp_root(M, work_units=2)
    op = {"protocol": "ACP_CLIENT", "operation": "acp.turn", "ingress": "internal", "principal": "platform",
          "delegation_id": did, "data_class": "repository_text", "payload_digest": "a" * 64, "client_key": "k-73",
          "cost": {"budget_pence": 0, "work_units": 1}, "job_kind": "acp.turn"}
    adm = AD.admit(op)
    assert isinstance(adm, AD.Admitted) and adm.job, adm
    job = next(j for j in J.listing(100)["jobs"] if j["id"] == adm.job)
    kind = J.JOB_KINDS["acp.turn"]["limits"]
    assert job["limits"]["tool_calls"] == 2 < kind["tool_calls"], job["limits"]
    assert 0 < job["limits"]["seconds"] <= min(kind["seconds"], 3600), job["limits"]
    lim = D.job_limits(_acp_root(M, work_units=500, hours=3, digest="b" * 64), "acp.turn")
    assert lim["tool_calls"] == kind["tool_calls"] and lim["seconds"] == kind["seconds"], lim
    #  L2
    d2 = _acp_root(M, budget=150, digest="c" * 64)
    assert D.spend_max(d2, "GBP") == 150 * 10_000
    assert D.spend_max(d2, "USD") == D.NO_CONVERSION
    assert D.spend_max(did, "GBP") == D.NO_BUDGET
    D.revoke(d2, by="the Owner at the terminal", why="test")
    assert D.spend_max(d2, "GBP").startswith("refused") and D.spend_max(d2, "GBP") != D.NO_BUDGET
    from agentic_core.ai import spend_ledger as SL
    assert SL.delegation_cap("cm-0000000000a1", "GBP", 7) == 7 and SL.delegation_cap(None, "GBP", None) is None
    d3 = _acp_root(M, budget=2, digest="d" * 64)
    assert SL.delegation_cap(d3, "GBP", None) == 20_000 and SL.delegation_cap(d3, "GBP", 5) == 5
    assert SL.delegation_cap(d3, "GBP", 10 ** 9) == 20_000
    for bad in (SL.delegation_cap(d3, "USD", None), SL.delegation_cap(did, "GBP", 10 ** 9)):
        assert isinstance(bad, SL.Refused), bad
    src = (ROOT / "agentic_core/ai/spend_ledger.py").read_text(encoding="utf-8")
    fn = next(n for n in ast.walk(ast.parse(src)) if isinstance(n, ast.FunctionDef) and n.name == "reserve")
    body = ast.get_source_segment(src, fn)
    calls = [n for n in ast.walk(fn) if isinstance(n, ast.Call) and getattr(n.func, "id", None) == "delegation_cap"]
    assert len(calls) == 1 and "commission_max = delegation_cap(commission," in body, "reserve reads the chain's cap"
    assert body.index("delegation_cap(") < body.index("if commission_max is not None:")
    #  L3
    assert AD.CLEARANCE == ()
    rows = {op_: (kind_, who) for op_, kind_, who in AD.RUN_CLEARANCE}
    assert rows["acp.turn"][0] == "acp.permission"
    for op_, (kind_, who) in rows.items():
        a = approvals.action(kind_)
        assert a["bound"] == "exact" and a["filed_as"] == "config_major", (kind_, a)
        mod, _, fname = who.partition(":")
        import importlib
        f = getattr(importlib.import_module(mod), fname)
        import inspect
        s = inspect.getsource(f)
        assert "claim_exact" in s, who
    from agentic_core.interop.acp_client import session as S
    assert S.PERMISSION_KIND == "acp.permission" and S.PERMISSION_LEVEL == "MEDIUM"


def test_g73r1_fu2840_a_delegations_budget_is_its_whole_trees_not_each_commissions(g32, monkeypatch):
    """Review 1 of G73: a root of budget 100p with fan-out 2 makes two children of 100p each (a child is never MORE
    than its parent, but each is a commission of its own). A call of 100p under one child spends the root's whole
    budget: the same again under the other child, or under the root itself, is refused by reserve() (without the fix
    all three were admitted: 300p under a person's 100p). A commission that is not a delegation is untouched."""
    M = g32
    A, D = M["A"], M["D"]
    from agentic_core.ai import spend_ledger as SL, use_register, model_roles
    from agentic_core.organism import loop_stop
    holder, exp, dg = "agent:fixture_acp", _in(1.0), "f" * 64
    scope = {"protocols": ["ACP_CLIENT"], "operations": ["acp.turn"], "entities": [],
             "data_classes": ["repository_text"]}
    ceil = {"budget_pence": 100, "work_units": 2, "depth_left": 1, "fanout_left": 2}
    args = D.root_args("platform", holder, D.norm_scope(scope), D.norm_ceilings(ceil, exp), dg, exp)
    cid = _approval(A, "protocol.delegate", [holder], args)
    root = D.issue_root(principal="platform", holder=holder, scope=scope, ceilings=ceil, payload_digest=dg,
                        expires_at=exp, approval_id=cid)["id"]
    c1 = D.issue(root, "agent:kid_one", by=holder)["id"]
    c2 = D.issue(root, "agent:kid_two", by=holder)["id"]
    now = datetime.datetime.now(datetime.timezone.utc)
    rec = {"entered_at": SL.iso(now), "staleness_days": 30, "cycle_start_day": 1,
           "expiry": (now.date() + datetime.timedelta(days=30)).isoformat(), "purchased_balance_zero": "yes",
           "auto_reload_off": "yes", "bindings": {"runtime_small": {"model": "m", "row": "r"}}, "currency": "GBP",
           "ceiling": 10 ** 9, "amount": 10 ** 9}
    monkeypatch.setattr(SL, "read_record", lambda: {"ok": True, "record": rec})
    monkeypatch.setattr(SL, "price_row", lambda ref: {"ok": True, "row": {"role": "runtime_small",
                                                                           "provider": "anthropic", "currency": "GBP"}})
    monkeypatch.setattr(SL, "exposure", lambda *a, **k: 100 * D.MICRO_PER_PENNY)
    monkeypatch.setattr(use_register, "permitted", lambda *a, **k: True)
    monkeypatch.setattr(use_register, "feature_approved", lambda *a, **k: True)
    monkeypatch.setattr(model_roles, "model_for", lambda *a, **k: "m")
    monkeypatch.setattr(loop_stop, "refuses_use", lambda *a, **k: False)

    def res(c):
        return SL.reserve(c, "runtime_answer_for_a_person", "runtime_small", 1, 1, data_class="person_entered")
    got = [res(c) for c in (c1, c2, root)]
    assert isinstance(got[0], str) and got[0].startswith("r-"), got
    for bad in got[1:]:
        assert isinstance(bad, SL.Refused) and "delegation's budget" in str(bad), got
    assert isinstance(res(None), str), "a commission that is not a delegation is untouched"


# ═══ FU-2952 (P17.22): acp.permission through the one approvals path ═════════════════════════════════════════════

def test_g73_fu2952_a_raised_permission_waits_for_a_persons_w2111_decision_and_nothing_else_answers_it(g32, tmp_path):
    """L1 a permission the policy does not cover is filed as a W2111 acp.permission approval (exact: this run, tool
    call, kind, locations, agent) and the session WAITS: while undecided it reads the approval again, and with no
    decision in time it is rejected; L2 a person's approval (the Owner at the console) is claimed exactly once and the
    permission is allowed once; the same approval never allows a second act; L3 a person's decline rejects it;
    L4 open_session's default asker is the approvals path."""
    M = g32
    A = M["A"]
    from integration_tests.test_g27_agents import _session
    from agentic_core.interop.acp_client import session as S
    from agentic_core.api import change_control as CC
    opts = [{"optionId": "once", "name": "Once", "kind": "allow_once"},
            {"optionId": "no", "name": "No", "kind": "reject_once"}]

    def perm(tid):
        return {"sessionId": "s-g27", "toolCall": {"toolCallId": tid, "title": "run the checks", "kind": "execute",
                                                   "locations": []}, "options": opts}

    def decide(decision):
        def sleep(_s):
            cid = s.ask_person.filed[-1]
            p, _ = A.payload_of(CC._load_change(cid))
            A.console_decide(cid, decision, A.digest(p), env={}, isatty=lambda fd: True,
                             ttyname=lambda fd: "/dev/pts/g73")
            polls.append(cid)
        return sleep
    #  L1 no decision in time
    s, _p, _c, _w = _session(tmp_path)
    clock = iter(range(0, 10_000, 10))
    polls = []
    s.ask_person = S.through_approvals("acp-run", wait=25, poll=1, sleep=lambda x: polls.append(x),
                                       clock=lambda: next(clock))
    assert s._permission(perm("c1"))["outcome"] == {"outcome": "selected", "optionId": "no"}
    assert len(polls) == 2 and len(s.ask_person.filed) == 1, (polls, s.raised)
    ch = CC._load_change(s.ask_person.filed[-1])
    pl, _ = A.payload_of(ch)
    assert pl["action_id"] == "acp.permission" and pl["args"]["tool_call"] == "c1" and pl["args"]["run_id"] == \
        "acp-run", pl
    assert s.permissions[-1]["answered_by"].startswith("refused"), s.permissions
    #  L2 a person approves while the session waits
    polls = []
    s.ask_person = S.through_approvals("acp-run", wait=60, poll=1, sleep=decide("approve"))
    assert s._permission(perm("c2"))["outcome"] == {"outcome": "selected", "optionId": "once"}
    assert s.permissions[-1] == {"tool_call": "c2", "kind": "execute", "allowed": True, "answered_by": "person"}
    used = s.ask_person.filed[-1]
    args = S.permission_args("acp-run", s.raised[-1])
    env = A.machine_environment()[0]
    with pytest.raises(A.Refused):
        A.claim_exact({"action_id": "acp.permission", "targets": ["acp-run"], "args": args, "approval_id": used,
                       "digest": A.execution_digest("acp.permission", ["acp-run"], args, env),
                       "executor": S.EXECUTOR})
    #  L3 a person declines
    s.ask_person = S.through_approvals("acp-run", wait=60, poll=1, sleep=decide("reject"))
    assert s._permission(perm("c3"))["outcome"] == {"outcome": "selected", "optionId": "no"}
    assert s.permissions[-1]["allowed"] is False and s.permissions[-1]["answered_by"] == "person"
    #  L4
    import inspect
    assert inspect.signature(S.open_session).parameters["ask_person"].default == S.APPROVALS
    src = inspect.getsource(S.open_session)
    assert "through_approvals(" in src


# ═══ FU-2872 (P17.37): the ACP agent face against the vendored schema ════════════════════════════════════════════

def test_g73_fu2872_every_frame_of_the_acp_face_is_held_to_the_vendored_v1_schema(g34):
    """L1 a whole session (initialize, authenticate, session/new, a command) answers only frames the vendored schema
    holds, none dropped; L2 a request whose params the schema does not hold is answered invalid_params and runs
    nothing; L3 a result or a notification the schema does not hold is never written (the fixed internal error, the
    notification dropped); L4 a schema not vendored or of another sha256 refuses every frame; L5 no model: the face's
    package imports no gateway, provider or local-model client."""
    M = g34
    from agentic_core.interop import versions
    from agentic_core.interop.acp_agent import handlers as H
    from agentic_core.mcp import wire
    a, sid, g, pid, kid, pem = _acp_ready(M)
    a.prompt(sid, "/tools")
    out = [json.loads(x) for x in a.out.getvalue().splitlines()]
    assert a.agent.writer.dropped == 0
    for f in out:
        if "method" in f:
            assert H.schema_refusal(H.NOTE_DEFS[f["method"]], f["params"]) is None, f
    assert H.schema_refusal("InitializeResponse", out[0]["result"]) is None
    #  L2
    before = len(a.agent.sessions)
    got = a.ask("session/new", {"cwd": 7, "mcpServers": []})
    assert got[0]["error"]["code"] == wire.ERRORS["invalid_params"][0] and len(a.agent.sessions) == before
    #  L3
    real = H.Agent._handle
    M["mp"].setattr(H.Agent, "_handle", lambda self, f, c: wire.result(f.id, {"sessionId": 5}) if
                    f.method == "session/new" else real(self, f, c))
    assert a.ask("session/new", {"cwd": "/x", "mcpServers": []})[0]["error"]["code"] == wire.ERRORS["internal"][0]
    M["mp"].setattr(H.Agent, "_handle", real)
    a.agent.writer.send({"jsonrpc": "2.0", "method": "session/update", "params": {"sessionId": sid, "update": {
        "sessionUpdate": "not_an_update"}}})
    assert a.agent.writer.dropped == 1
    #  L4
    M["mp"].setattr(versions, "schema", lambda ns, root=None, index=0: (_ for _ in ()).throw(
        versions.Refused("refused: the schema is pending")))
    assert H.schema_refusal("InitializeRequest", {"protocolVersion": 1}) is not None
    assert "error" in a.ask("initialize", {"protocolVersion": 1})[0]
    #  L5
    pkg = ROOT / "agentic_core/interop/acp_agent"
    for f in pkg.glob("*.py"):
        tree = ast.parse(f.read_text(encoding="utf-8"))
        mods = {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module} | \
            {a_.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a_ in n.names}
        assert not {m for m in mods if re.search(r"gateway|provider|ollama|anthropic|openai|local_model|orchestrator",
                                                 m)}, (f.name, mods)
    assert "native slot" in H.SLOT_LABEL


# ═══ FU-2873 (P17.37): a PERMITTED_USE row of the face's own ═════════════════════════════════════════════════════

def test_g73_fu2873_the_acp_face_starts_on_its_own_permitted_use_row_not_mcp_a03s(g34):
    """L1 docs/PERMITTED_USE.json holds acp_editor_host_owner_machine: an MCP host on the Owner's machine carrying the
    two metadata classes only, held, admission false; the register reads whole with it; L2 with MCP-A03's row admitted
    and the face's not, the face refuses to start (its own sentence); with the face's admitted and MCP-A03's not, it
    starts; MCP-A03's serve still reads its own row only."""
    M = g34
    mp = M["mp"]
    from agentic_core.ai import use_register
    from agentic_core.interop.acp_agent import __main__ as AM
    from agentic_core.mcp import __main__ as MM, wire
    rows = {r["id"]: r for r in json.loads((ROOT / "docs/PERMITTED_USE.json").read_text(encoding="utf-8"))["rows"]}
    r = rows[AM.HOST_ROW]
    assert AM.HOST_ROW == "acp_editor_host_owner_machine" != MM.HOST_ROW
    assert (r["type"], r["carries"], r["status"], r["admission"]) == (
        "MCP host on the Owner's machine", ["platform_metadata", "entity_metadata"], "held", False), r
    use_register._CACHE.clear()
    assert use_register.registers()["ok"] and use_register.mcp_admitted(AM.HOST_ROW) is False
    sent = io.BytesIO()
    mp.setattr(wire, "guard_stdout", lambda: sent)
    err = io.StringIO()
    mp.setattr(sys, "stderr", err)
    mp.setenv("ACP_AGENT", "true")
    g = M["G"].make("platform", 3, None)
    mp.setattr(use_register, "mcp_admitted", lambda use_id: use_id == MM.HOST_ROW)
    assert AM.main(["--grant", g["id"]], stdin=io.BytesIO(b""), isatty=lambda fd: False) == 2
    assert AM.REFUSE_ADMISSION in err.getvalue() and sent.getvalue() == b""
    assert MM.serve_refusal(g["id"], False) != MM.REFUSE_ADMISSION
    mp.setattr(use_register, "mcp_admitted", lambda use_id: use_id == AM.HOST_ROW)
    assert MM.serve_refusal(g["id"], False) == MM.REFUSE_ADMISSION
    init = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": 1}})
    assert AM.main(["--grant", g["id"]], stdin=io.BytesIO(init.encode() + b"\n"), isatty=lambda fd: False) == 0
    assert json.loads(sent.getvalue().splitlines()[0])["result"]["protocolVersion"] == 1
    mp.setattr(sys, "stderr", sys.__stderr__)


# ═══ FU-2888 (P17.42): commerce peers scoped, receive on the listener ════════════════════════════════════════════

def _webhook_body(M):
    from agentic_core.interop.commerce import checkout as C
    with C.lock():
        d = C.read()
        oid = "ord-g73"
        d["orders"][oid] = {"id": oid, "mode": "synthetic"}
        C.write(d)
    return oid


def _commerce_peer(M, operations=("order.updated",), approve=True, label="Shop A"):
    PE, A = M["PE"], M["A"]
    rec = PE.add(label, "protocol_peer", ["ACP_COMMERCE"], [], [], None)
    key, pem = PE.issue_key(rec["id"], 5)
    import owner_key_helper                             # G84 (FU-2924): the Owner signs its admission (a throwaway
    owner_key_helper.pin(M["mp"])                       # key pinned for this test only)
    owner_key_helper.sign_peer(rec["id"])
    if approve:
        PE.transition(rec["id"], "assessed", by=OWNER, why="read")
        args = {"peer_id": rec["id"], "protocols": ["ACP_COMMERCE"], "operations": sorted(operations)}
        cid = _approval(A, "protocol.peer_approve", [rec["id"]], args)
        PE.approve(rec["id"], approval_id=cid, protocols=["ACP_COMMERCE"], operations=list(operations))
    return {"id": rec["id"], "key": key["key_id"], "pem": pem}


def test_g73_fu2888_a_commerce_webhook_is_received_only_from_a_peer_trusted_for_acp_commerce_and_its_event(g32):
    """L1 ACP_COMMERCE is on the one list's namespaces (a listener's caller's); L2 receive refuses a current peer whose
    trust does not name ACP_COMMERCE and the event's type (nothing recorded), and takes one that does; L3 the listener
    mounts POST /interop/v1/commerce/webhook only while COMMERCE_WEBHOOKS is exactly "true"; there it answers only a
    signed request (the peer signature), admitted by the one order (refused at peer_trust for an event type the trust
    does not name), then the webhook's own HMAC, and records the event (a replay refused)."""
    M = g32
    from agentic_core.interop import peers as PE, listener_app
    from agentic_core.interop.commerce import checkout as C, webhooks as W
    from starlette.testclient import TestClient
    assert "ACP_COMMERCE" in PE.PROTOCOLS and "ACP_COMMERCE" in PE.LISTENER_PROTOCOLS
    assert M["AD"].LISTENER_SWITCH["ACP_COMMERCE"] == W.SWITCH
    assert set(M["AD"].PROPOSALS["ACP_COMMERCE"]) == set(W.EVENT_TYPES)
    oid = _webhook_body(M)
    body = json.dumps({"type": "order.updated", "mode": "synthetic", "order_id": oid, "data": {}}).encode()
    a2a_only = _peer(M, operational=False, label="Peer X", port=8719)
    shop = _commerce_peer(M)
    keys = {p["id"]: W.set_key(p["id"], terminal_check=lambda: None).encode() for p in (a2a_only, shop)}

    def hdr(pid, eid, b=body):
        ts = str(int(time.time()))
        return {"webhook-id": eid, "webhook-timestamp": ts, "webhook-signature": W.signature(keys[pid], eid, ts, b)}
    #  L3 off: no route
    assert W.routes() == [] and not any(getattr(r, "path", "") == W.ROUTE for r in listener_app.build_app().routes)
    M["mp"].setenv("COMMERCE_WEBHOOKS", "true")
    #  L2
    with pytest.raises(C.Refused, match="trust is scoped|not name"):
        W.receive(a2a_only["id"], hdr(a2a_only["id"], "evt_" + "x" * 20), body)
    assert not C.read()["webhook_nonces"]
    #  L3 on
    app = listener_app.build_app()
    assert any(getattr(r, "path", "") == W.ROUTE for r in app.routes)
    c = TestClient(app, base_url="http://" + HOST)
    unsigned = c.post(W.ROUTE, content=body, headers=hdr(shop["id"], "evt_" + "u" * 20))
    assert unsigned.status_code == 401 and not C.read()["webhook_nonces"]
    dispute = json.dumps({"type": "dispute.opened", "mode": "synthetic", "order_id": oid, "data": {}}).encode()
    no = _signed(c, shop, "POST", W.ROUTE, dispute, hdr(shop["id"], "evt_" + "d" * 20, dispute))
    assert no.status_code == 403 and no.json()["detail"] == "refused at peer_trust", no.text
    ok = _signed(c, shop, "POST", W.ROUTE, body, hdr(shop["id"], "evt_" + "o" * 20))
    assert ok.status_code == 200 and ok.json()["moved"].startswith("nothing"), ok.text
    again = _signed(c, shop, "POST", W.ROUTE, body, hdr(shop["id"], "evt_" + "o" * 20))
    assert again.status_code == 409
    assert len(C.read()["webhook_nonces"]) == 1
    rec = W.receive(shop["id"], hdr(shop["id"], "evt_" + "p" * 20), body)
    assert rec["peer"] == shop["id"] and rec["type"] == "order.updated"
    assert M["spy"] == []
