"""Merged round G86 - agent protocols 4 (P17.11, P17.14, P17.16, P17.22).

One guard or more per row, each driving its ACCEPT as far as this round builds it:
  test_g86_fu2851_  the a2a.task runner and its feeder;
  test_g86_fu2881_  the agui.run runner, writing the run's events through log.append;
  test_g86_fu2882_  a route's text frames as TEXT_MESSAGE_* and its stages as STEP_*;
  test_g86_fu2999_  an ACP turn admitted through the one order under a person's delegation of that exact turn;
  test_g86_admit_   the registration each protocol job runs, read at the capability and appraisal steps.
Every switch stays off outside the test's own monkeypatch; every approval is decided at a faked console in tmp stores;
nothing connects outward (the fixtures' socket spies)."""
from __future__ import annotations

import ast
import asyncio
import json
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from integration_tests import test_g21_agui as G21  # noqa: E402
from integration_tests import test_g27_agents as G27  # noqa: E402
from integration_tests.test_g21_agui import g21  # noqa: E402,F401 - the fixtures and their helpers, reused
from integration_tests.test_g27_agents import g27  # noqa: E402,F401
from integration_tests.test_g32_a2a import g32, _client, _decide, _in_msg, _peer, _rpc, TTY  # noqa: E402,F401

ON = lambda s: True                                                                             # noqa: E731
KINDS = {"a2a.task": ("auto_a2a_task", "protocol_a2a_task", "A2A"),
         "agui.run": ("auto_agui_run", "protocol_agui_run", "AG_UI"),
         "acp.turn": ("auto_acp_turn", "protocol_acp_turn", "ACP_CLIENT")}


def _job(J, jid):
    return J.fold(J.read_rows())[jid]


def _no_model(mp):
    """Every native entry point spied: a peer's words reach none of them. Returns what was reached."""
    from agentic_core.ai import gateway as GW
    from agentic_core.ai.native import orchestrator as ORC
    reached = []
    for kind in GW.GOVERNED_KINDS:
        mp.setattr(ORC, kind, lambda *a, _k=kind, **k: reached.append(_k))
    return reached


def _task(M, c, peer, mid):
    """A peer's task taken in and approved by a person; NOT taken up."""
    r = _rpc(c, peer, "SendMessage", {"message": _in_msg(mid)})
    assert r.status_code == 200, r.text
    tid = r.json()["result"]["task"]["id"]
    with M["TK"]._locked() as d:
        _decide(M["A"], next(t for t in d["tasks"] if t["id"] == tid)["approval_id"])
    return tid


def _rec(M, tid):
    with M["TK"]._locked() as d:
        return dict(next(t for t in d["tasks"] if t["id"] == tid))


# ═══ the three kinds: a runner each, a switch each, a registration each ══════════════════════════════════════════

def test_g86_admit_each_protocol_job_has_a_runner_an_owners_switch_that_is_off_and_its_own_registration(g32):
    """L1 each kind has its runner and its own switch, off by default: with it off nothing is claimed or fed;
    L2 the registration it runs is on the fabric, is not usable outside development, and the act that names another,
    or whose registration is gone, or whose contract carries another class, is refused at the capability or appraisal
    step, at admission and again at every side effect; L3 a peer's two registrations are never offered to an MCP
    client."""
    M = g32
    AD, J, mp = M["AD"], M["J"], M["mp"]
    from agentic_core.api import instrument_cell as IC, resource_fabric as RF
    from agentic_core.mcp import exclusions as EX
    from agentic_core.organism import heartbeat as HB
    for kind, (switch, reg, proto) in KINDS.items():
        assert kind in J.RUNNERS and J.JOB_KINDS[kind]["switch"] == switch and J.PROTOCOL_KINDS[kind] == proto
        assert J._switch_on(switch) is False, switch
        assert AD.RUNS[kind] == reg and reg in RF._BY_ID and IC.contract(reg)["trust_class"] == "platform"
        assert RF._BY_ID[reg]["usable_in"] == ["development"], reg
    assert HB is not None and {"protocol_a2a_task", "protocol_agui_run"} <= EX.EXCLUDED
    fed = []
    mp.setitem(J.FEEDERS, "a2a.task", lambda: fed.append(1) or [])
    J.enqueue("a2a.task", commission_id="dlg-" + "0" * 32)
    out = asyncio.run(J.on_beat("wake", lambda s: False, {}))
    assert out["claimed"] == [] and out["enqueued"] == [] and fed == [], out
    #  L2
    op = {"job_kind": "acp.turn", "operation": "acp.turn", "data_class": "repository_text"}
    assert AD.capability_refusal({**op, "capability": "protocol_acp_turn"}) is None
    assert AD.appraisal_refusal({**op, "capability": "protocol_acp_turn"}) is None
    assert AD.run_registration(op) == "protocol_acp_turn" and AD.run_registration({**op, "ingress": "outbound"}) is None
    assert "another registration" in AD.capability_refusal({**op, "capability": "protocol_a2a_task"})
    assert "another data class" in AD.appraisal_refusal({**op, "capability": "protocol_acp_turn",
                                                        "data_class": "platform_metadata"})
    mp.setattr(RF, "_REGISTRY", [r for r in RF._REGISTRY if r["id"] != "protocol_acp_turn"])
    assert AD.capability_refusal({**op, "capability": "protocol_acp_turn"}) == "no fabric registration by that id"


# ═══ FU-2851 (P17.11): the A2A runner ═════════════════════════════════════════════════════════════════════════════

def test_g86_fu2851_a_decided_task_is_taken_up_without_its_peer_run_and_ended_honestly(g32):
    """L1 with the switch on, the beat's feeder takes up a task a person decided (its peer asks nothing), once, and
    leaves an undecided one alone; L2 the runner asks a model only through the gateway, which refuses peer material: no
    model is reached, the task is FAILED with the platform's own notice as its artifact, the peer's words in neither,
    the job failed with why; L3 the job's limits are the chain's (10 work units, never the kind's 20) and no money is
    held or spent; L4 the task then no longer counts as one of its peer's waiting tasks."""
    M = g32
    TK, J, D, mp = M["TK"], M["J"], M["D"], M["mp"]
    mp.setenv("A2A_LISTEN", "true")
    reached = _no_model(mp)
    c, peer = _client(), _peer(M, operational=False)
    tid = _task(M, c, peer, "m-86")
    other = _rpc(c, peer, "SendMessage", {"message": _in_msg("m-86b")}).json()["result"]["task"]["id"]
    assert _rec(M, tid).get("job") is None
    assert J._feed("a2a.task", {}, None) == []                          # the feeder names no payload
    rec = _rec(M, tid)
    assert rec["job"] and rec["delegation"] and _rec(M, other).get("delegation") is None
    J._feed("a2a.task", {}, None)
    assert _rec(M, tid)["job"] == rec["job"] and len(J.fold(J.read_rows())) == 1
    job = J.claim(["a2a.task"], switch_on=ON)
    assert job["id"] == rec["job"] and job["limits"]["tool_calls"] == 10 < J.JOB_KINDS["a2a.task"]["limits"][
        "tool_calls"]
    from agentic_core.ai import spend_ledger as SL
    held = []
    mp.setattr(SL, "reserve", lambda *a, **k: held.append(a))
    asyncio.run(J.run(job))
    end, rec = _job(J, job["id"]), _rec(M, tid)
    assert end["state"] == "failed" and "peer_material" in end["reason"], end
    assert reached == [] and held == []
    assert rec["state"] == "failed" and rec["ended_at"] and [a["artifactId"] for a in rec["artifacts"]] == ["notice"]
    assert rec["artifacts"][0]["parts"] == [{"text": TK.NOT_ASKED}]
    seen = json.dumps(_rpc(c, peer, "GetTask", {"id": tid}).json())
    assert "TASK_STATE_FAILED" in seen and "Please look at this" not in seen and "peer_material" not in seen
    #  L4 and the settle leg: a task whose job ended without its runner is ended by the feeder
    with TK._locked() as d:
        _decide(M["A"], next(t for t in d["tasks"] if t["id"] == other)["approval_id"])
    TK.feed()
    J.cancel([_rec(M, other)["job"]], "test")
    TK.feed()
    assert _rec(M, other)["ended_at"], _rec(M, other)
    assert D.carried is not None and M["spy"] == []


def test_g86_fu2851_every_side_effect_is_revalidated_and_the_ceilings_are_carried(g32):
    """L1 a delegation revoked after the job is leased, a peer stopped, or the registration gone: nothing is put on the
    task and the gateway is not asked; L2 a job whose limits are wider than its chain is refused before its first step;
    L3 two takers of one decided task issue one delegation; L4 an answer, had a model made one from peer material, is
    peer material and is withheld."""
    M = g32
    TK, J, D, AD, mp = M["TK"], M["J"], M["D"], M["AD"], M["mp"]
    mp.setenv("A2A_LISTEN", "true")
    asked = []

    async def answered(self, prompt, *a, **k):
        asked.append((prompt, DC._KEPT_HERE.get()))
        return {"output": "an answer made from the peer's words"}
    from agentic_core.ai import data_class as DC, gateway as GW
    c, peer = _client(), _peer(M, operational=False)
    real = GW.ModelGateway.query_meta

    def leased(mid):
        tid = _task(M, c, peer, mid)
        TK.feed()
        return tid, J.claim(["a2a.task"], switch_on=ON)
    #  L1 the chain: revoked without cancelling the lease, so only the runner's own reading can stop it
    tid, job = leased("m-1")
    mp.setattr(GW.ModelGateway, "query_meta", answered)
    D.revoke_where(lambda r: r["id"] == job["commission_id"], by="test", why="test", cancel=False)
    asyncio.run(J.run(job))
    assert _job(J, job["id"])["state"] == "failed" and asked == [] and _rec(M, tid)["artifacts"] == []
    #  L1 the registration: gone between the lease and the step
    tid, job = leased("m-2")
    from agentic_core.api import resource_fabric as RF
    kept = RF._REGISTRY
    mp.setattr(RF, "_REGISTRY", [r for r in kept if r["id"] != "protocol_a2a_task"])
    asyncio.run(J.run(job))
    mp.setattr(RF, "_REGISTRY", kept)
    assert "refused at capability" in _job(J, job["id"])["reason"] and asked == [], _job(J, job["id"])
    assert _rec(M, tid)["artifacts"] == []
    #  L2
    tid, job = leased("m-3")
    with pytest.raises(D.Refused) as no:
        D.carried({**job, "limits": {**job["limits"], "tool_calls": 11}})
    assert "wider than its delegation" in str(no.value)
    got = D.carried(job)
    assert got["tool_calls"] == 10 and got["spend_max"] is None and got["spend_why"], got
    asyncio.run(J.run({**job, "limits": {**job["limits"], "tool_calls": 11}}))
    assert asked == [] and _rec(M, tid)["state"] == "failed" and _rec(M, tid)["artifacts"] == []
    #  L4
    tid, job = leased("m-4")
    asyncio.run(J.run(job))
    assert len(asked) == 1 and asked[0][0].startswith(DC.PEER_FENCE_OPEN) and asked[0][1] == TK.KEPT_HERE
    assert _rec(M, tid)["artifacts"] == [] and _rec(M, tid)["state"] == "failed"
    assert TK.KEPT_ANSWER[:40] in _job(J, job["id"])["reason"]
    mp.setattr(GW.ModelGateway, "query_meta", real)
    #  L3
    tid = _task(M, c, peer, "m-5")
    issued, issue = [], D.issue_root

    def slow(**k):
        issued.append(1)
        assert TK.take_up(tid).get("delegation") is None               # the second taker, while the first is at it
        return issue(**k)
    mp.setattr(D, "issue_root", slow)
    assert TK.take_up(tid)["job"] and issued == [1] and _rec(M, tid)["state"] == "submitted"
    assert AD is not None and M["spy"] == []


# ═══ FU-2881 (P17.16): the AG-UI runner ═══════════════════════════════════════════════════════════════════════════

def _queued_run(M, c, peer, text, **extra):
    R = M["R"]
    dlg = G21._delegation(M, peer, R.run_digest("thread-g21", {"content": text}, G21.ENT))
    body = G21._input(text, **extra)
    r = G21._req(c, peer, "POST", "/interop/v1/agui/run", body, headers={"x-ws-delegation": dlg})
    assert r.status_code == 200, r.text
    return r.headers["x-ws-run-id"], dlg, body


def test_g86_fu2881_a_run_is_written_through_the_log_and_no_model_reads_the_peers_words(g21):
    """L1 the admitted run's job writes TEXT_MESSAGE_START, CONTENT, END and the run's ending through log.append, the text
    the platform's own fixed words, no model reached, the job failed with why; every event is AG-UI's own; the peer
    reads them; L2 the same request again is the same run and the same job; L3 a client's tool, and any tool this
    platform does not declare, names no TOOL_CALL (none is declared)."""
    M = g21
    L, R, J, mp = M["L"], M["R"], M["J"], M["mp"]
    mp.setenv("AGUI_LISTEN", "true")
    reached = _no_model(mp)
    c, peer = G21._listener(), G21._peer(M)
    text = "Please summarise the open orders."
    rid, dlg, body = _queued_run(M, c, peer, text)
    owner = L.peer_owner(peer["id"])
    again = G21._req(c, peer, "POST", "/interop/v1/agui/run", body, headers={"x-ws-delegation": dlg})
    assert again.status_code == 200 and again.headers["x-ws-run-id"] == rid and len(L.runs(owner)) == 1
    job = J.claim(["agui.run"], switch_on=ON)
    assert job["id"] == R.queued(owner, rid)["job"] and job["limits"]["tool_calls"] == 10
    n = L.last_id(owner, rid)
    asyncio.run(J.run(job))
    end = _job(J, job["id"])
    assert end["state"] == "failed" and "peer_material" in end["reason"], end
    new = [e for _i, e in L.events(owner, rid, n)]
    assert [e["type"] for e in new] == ["TEXT_MESSAGE_START", "TEXT_MESSAGE_CONTENT", "TEXT_MESSAGE_END", "RUN_ERROR"]
    assert new[1]["delta"] == R.NOT_ASKED and new[3]["code"] == "not_answered" and reached == []
    assert len({e["messageId"] for e in new[:3]}) == 1
    got = G21._sse(G21._req(c, peer, "GET", f"/interop/v1/agui/runs/{rid}/events",
                            headers={"Last-Event-ID": str(n)}).text)
    assert [e for _i, e in got] == new
    #  L3
    assert R.TOOLS == ()
    assert R.undeclared("TOOL_CALL_START", {"toolCallId": "c", "toolCallName": "client_tool"})
    assert not R.undeclared("TEXT_MESSAGE_START", {"messageId": "m"})
    fn = next(n for n in ast.walk(ast.parse((ROOT / "agentic_core/interop/agui/remote.py").read_text(encoding="utf-8")))
              if isinstance(n, ast.AsyncFunctionDef) and n.name == "run_job")
    writer = next(n for n in ast.walk(fn) if isinstance(n, ast.FunctionDef) and n.name == "write")
    assert "undeclared(kind, fields)" in ast.unparse(writer)
    assert ast.unparse(fn).count("L.append(") == ast.unparse(writer).count("L.append(") == 1     # its one writer
    assert M["spy"] == []


def test_g86_fu2881_a_revoked_a_changed_and_a_stopped_run_writes_no_text_and_is_ended(g21):
    """L1 a delegation revoked after the lease: no text, the run ended RUN_ERROR in fixed words (never the reason); L2 a
    delegation revoked AFTER the model step: each event is revalidated, so still no text; L3 a run whose log no longer
    holds the message admitted is another act: refused by its digest; L4 a run whose job was cancelled is ended when it
    is next read; L5 an answer a model made from the peer's words is withheld."""
    M = g21
    L, R, J, D, mp = M["L"], M["R"], M["J"], M["D"], M["mp"]
    from agentic_core.interop.a2a import tasks as TK
    mp.setenv("AGUI_LISTEN", "true")
    c, peer = G21._listener(), G21._peer(M)
    owner = L.peer_owner(peer["id"])

    def leased(i):
        rid, _d, _b = _queued_run(M, c, peer, f"Question {i}.", runId=f"run-client-{i}")
        return rid, J.claim(["agui.run"], switch_on=ON)

    def types(rid):
        return [e["type"] for _i, e in L.events(owner, rid)]

    def revoke(job):
        D.revoke_where(lambda r: r["id"] == job["commission_id"], by="test", why="WHY-WORDS", cancel=False)
    rid, job = leased(1)
    revoke(job)
    asyncio.run(J.run(job))
    last = L.events(owner, rid)[-1][1]
    assert "TEXT_MESSAGE_START" not in types(rid) and last["type"] == "RUN_ERROR" and last["message"] == R.STOPPED
    #  L2 the checkpoint is held open, so admit.run's own reading is what refuses
    rid, job = leased(2)

    async def then_revoked(adm, text, agent):
        revoke(job)
        return {"ran": False, "why": "x"}
    real_ask, real_check = TK.ask_gateway, J.Checkpoint.__call__
    mp.setattr(TK, "ask_gateway", then_revoked)
    mp.setattr(J.Checkpoint, "__call__", lambda self, tokens=0, tool_calls=0: None)
    asyncio.run(J.run(job))
    assert "TEXT_MESSAGE_START" not in types(rid) and types(rid)[-1] == "RUN_ERROR"
    assert L.events(owner, rid)[-1][1]["message"] == "refused at revalidation"
    mp.setattr(J.Checkpoint, "__call__", real_check)
    mp.setattr(TK, "ask_gateway", real_ask)
    #  L3
    rid, job = leased(3)
    p = L._path(owner, rid)
    p.write_text(p.read_text(encoding="utf-8").replace("Question 3.", "Pay the invoice."), encoding="utf-8")
    asyncio.run(J.run(job))
    assert "TEXT_MESSAGE_START" not in types(rid) and "refused" in _job(J, job["id"])["reason"].lower()
    assert L.events(owner, rid)[-1][1]["message"] == "refused at idempotency"
    #  L4
    rid, _d, _b = _queued_run(M, c, peer, "Question 4.", runId="run-client-4")
    J.cancel([R.queued(owner, rid)["job"]], "test")
    out = G21._sse(G21._req(c, peer, "GET", f"/interop/v1/agui/runs/{rid}/events").text)
    assert out[-1][1]["type"] == "RUN_ERROR" and out[-1][1]["code"] == "job_ended"
    #  L5
    rid, job = leased(5)

    async def answered(adm, text, agent):
        return {"ran": True, "out": {"output": "ANSWER-WORDS"}}
    mp.setattr(TK, "ask_gateway", answered)
    asyncio.run(J.run(job))
    assert "ANSWER-WORDS" not in p.parent.joinpath(rid + ".jsonl").read_text(encoding="utf-8")
    assert L.events(owner, rid)[-1][1]["code"] == "withheld" and _job(J, job["id"])["state"] == "failed"


# ═══ FU-2882 (P17.16): the routes' text as TEXT_MESSAGE_*, their stages as STEP_* ═════════════════════════════════

STUDIO = [{"stage": "init", "synthesis_id": "s-1", "total_stages": 2},
          {"stage": "start", "stage_key": "problem", "stage_label": "Problem", "stage_num": 1},
          {"stage": "complete", "stage_key": "problem", "stage_label": "Problem", "content": "First.\nText.",
           "stage_num": 1, "served_by": "native"},
          {"stage": "start", "stage_key": "design", "stage_label": "Design", "stage_num": 2},
          {"stage": "complete", "stage_key": "design", "stage_label": "Design", "content": "Second.", "stage_num": 2},
          {"stage": "done", "synthesis_id": "s-1", "duration_ms": 5}]
CEO = [{"content": "One ", "done": False}, {"content": "two.", "done": False},
       {"content": "", "done": True, "served_by": "native", "is_external": False}]
REACTOR = [{"token": "Line one.\\nLine "}, {"token": "two."}, {"done": True, "run_id": "r-1"}]


def joined(evs):
    """The route's own frames put back from the events, as lib/agui.ts does: text in its shape, a held stage's text back
    in its place."""
    out, held = [], {}
    for ev in evs:
        if ev["type"] == "CUSTOM" and ev["name"] == "ws.frame":
            c = ev["value"].get("content")
            if isinstance(c, dict) and set(c) == {"ws_text"}:
                held[c["ws_text"]] = dict(ev["value"], content="")
            else:
                out.append(ev["value"])
        elif ev["type"] == "TEXT_MESSAGE_CONTENT":
            if ev["messageId"] in held:
                held[ev["messageId"]]["content"] += ev["delta"]
            else:
                out.append({"text": ev["delta"]})
        elif ev["type"] == "TEXT_MESSAGE_END" and ev["messageId"] in held:
            out.append(held.pop(ev["messageId"]))
    assert held == {}
    return out


def _projected(M, frames, fail=False):
    L, AA = M["L"], M["AA"]

    async def go():
        async def gen():
            for f in frames:
                yield f"data: {json.dumps(f)}\n\n"
            if fail:
                raise RuntimeError("x")
        h = AA.start("local", gen(), route="/fixture")
        async for _p in AA.read_run("local", h["run_id"], 0):
            pass
        return h["run_id"]
    return [e for _i, e in L.events("local", asyncio.run(go()))]


def test_g86_fu2882_a_routes_text_is_text_messages_and_its_stages_are_steps_the_same_text(g21):
    """L1 the reactor's and the assistant's text pieces are one message each: START, a CONTENT per piece, END, the text
    the same (a line's end put back), sent once, never also as a frame; L2 the studio's stages are STEP_STARTED and
    STEP_FINISHED in pairs, one open at a time, each stage's text a message inside its step, its frame naming that
    message; L3 the frames joined again are the route's own, in order; L4 a frame that carries more than text is left
    whole; every message and step is closed before the run ends, and a failed run ends RUN_ERROR."""
    M = g21
    AA = M["AA"]
    evs = _projected(M, REACTOR)
    assert [e["type"] for e in evs] == ["RUN_STARTED", "TEXT_MESSAGE_START", "TEXT_MESSAGE_CONTENT",
                                        "TEXT_MESSAGE_CONTENT", "TEXT_MESSAGE_END", "CUSTOM", "RUN_FINISHED"]
    assert "".join(e["delta"] for e in evs if e["type"] == "TEXT_MESSAGE_CONTENT") == "Line one.\nLine two."
    assert not any("token" in (e.get("value") or {}) for e in evs)
    evs = _projected(M, CEO)
    assert joined(evs) == [{"text": "One "}, {"text": "two."}, CEO[2]]
    assert [e["type"] for e in evs].count("TEXT_MESSAGE_START") == 1
    evs = _projected(M, STUDIO)
    steps = [(e["type"][5:], e["stepName"]) for e in evs if e["type"].startswith("STEP_")]
    assert steps == [("STARTED", "init"), ("FINISHED", "init"), ("STARTED", "problem"), ("FINISHED", "problem"),
                     ("STARTED", "design"), ("FINISHED", "design")], steps
    assert joined(evs) == STUDIO
    raw = json.dumps(evs)
    assert raw.count("Second.") == 1
    t = [e["type"] for e in evs]
    at = next(i for i, e in enumerate(evs) if e.get("delta") == "Second.")
    assert "STEP_FINISHED" in t[at:] and t[at - 1] == "TEXT_MESSAGE_START" and t[at + 1] == "TEXT_MESSAGE_END"
    #  L4
    whole = [{"token": "a", "served_by": "native"}, {"content": "b", "done": False, "cost": 1}, {"token": 3}]
    assert [e["value"] for e in _projected(M, whole) if e["type"] == "CUSTOM"] == whole
    evs = _projected(M, [{"stage": "build_start"}, {"token": "a"}])
    assert [e["type"] for e in evs][-4:] == ["TEXT_MESSAGE_CONTENT", "TEXT_MESSAGE_END", "STEP_FINISHED",
                                             "RUN_FINISHED"]
    assert _projected(M, REACTOR, fail=True)[-1]["type"] == "RUN_ERROR"
    #  a piece too large for one event is withheld whole, with no message left half open
    evs = _projected(M, [{"token": "ok"}, {"token": "x" * (1024 * 1024)}, {"token": "after"}])
    opened = [e["messageId"] for e in evs if e["type"] == "TEXT_MESSAGE_START"]
    assert opened == [e["messageId"] for e in evs if e["type"] == "TEXT_MESSAGE_END"] and len(opened) == 2
    assert any(e.get("name") == "ws.raw" for e in evs)
    evs = _projected(M, [{"token": "x" * (1024 * 1024)}, {"token": "after"}])      # and none ended that never began
    opened = [e["messageId"] for e in evs if e["type"] == "TEXT_MESSAGE_START"]
    assert opened == [e["messageId"] for e in evs if e["type"] == "TEXT_MESSAGE_END"] and len(opened) == 1
    assert AA.WS_TEXT == "ws_text"


def test_g86_fu2882_every_routes_text_frame_is_one_the_projection_reads_and_the_client_joins_it():
    """L1 every frame a streaming route writes with a `token` key is exactly {"token": ...}, so no route's text is left
    out of the projection unseen; L2 lib/stream.ts is gone and the client reads TEXT_MESSAGE_CONTENT and END and holds a
    frame that names its text (the vitest cases in agui.test.ts drive it)."""
    n = 0
    for mod in ("agentic_core/api/products.py", "agentic_core/api/v310/business.py", "agentic_core/projects/api.py",
                "agentic_core/synthesis/api.py"):
        src = (ROOT / mod).read_text(encoding="utf-8")
        for ln in src.splitlines():
            if "yield f" in ln and "token" in ln and "data:" in ln:
                n += 1
                assert "{\"token\": {json.dumps(safe)}}" in ln.replace("{{", "{").replace("}}}", "}}") or \
                    "json.dumps({'token': safe})" in ln, (mod, ln)
    assert n >= 5, n
    lib = ROOT / "apps/workstation-superapp/src/lib"
    ts = (lib / "agui.ts").read_text(encoding="utf-8")
    assert not (lib / "stream.ts").exists()
    for want in ("case 'TEXT_MESSAGE_CONTENT':", "case 'TEXT_MESSAGE_END':", "ws_text", "releaseAll();"):
        assert want in ts, want
    cases = (lib / "agui.test.ts").read_text(encoding="utf-8")
    assert "G86" in cases and "TEXT_MESSAGE_CONTENT" in cases and "ws_text" in cases


# ═══ FU-2999 (P17.22): the ACP turn ═══════════════════════════════════════════════════════════════════════════════

CM_ID = "cm-0000000000a1"


@pytest.fixture
def acp(g27):  # noqa: F811
    """G27's fixture, with a commission in progress, tmp approvals and jobs, sign-in off and a faked console."""
    from agentic_core.api import commissions as CM
    from agentic_core.interop import admit as AD, delegation as D
    from agentic_core.interop.acp_client import cascade as C, session as S
    from agentic_core.mcp import grants as G
    from agentic_core.ops import approvals as A
    from agentic_core.organism import jobs as J
    mp, tmp = g27["mp"], g27["tmp"]
    cms = {CM_ID: {"id": CM_ID, "scope": "platform", "state": "in_progress", "source": {"kind": "incident", "ref": "x"}}}
    mp.setattr(CM, "read_all", lambda: {"commissions": cms, "cycle_log": []})
    mp.setenv("AUTH_ENABLED", "false")
    mp.setattr(G, "terminal_refusal", lambda *a, **k: None)
    mp.setattr(A, "store_path", lambda: tmp / "g86_approvals.json")
    mp.setattr(J, "jobs_dir", lambda: tmp / "g86_jobs")
    (tmp / "g86_jobs").mkdir()
    mp.setattr(C, "_PENDING", {})
    opened = []

    def opener(steps=lambda t: [], person=None):
        def _open():
            t = tmp / f"t{len(opened)}"
            t.mkdir()
            s, _pipes, _c, _w = G27._session(t, steps=steps(t), ask_person=person)
            opened.append(s)
            s.initialize()
            s.new()
            return s
        return _open
    return {**g27, "C": C, "S": S, "D": D, "AD": AD, "A": A, "J": J, "cms": cms, "opened": opened, "opener": opener,
            "agent": G27._fixture_agent()}


def _delegated(M, words, agent=None, decide=True, **kw):
    asked = asyncio.run(M["C"].ask(CM_ID, agent or M["agent"], words, **kw))
    if decide:
        _decide(M["A"], asked["approval_id"])
    return M["C"].delegate(asked)


def test_g86_fu2999_a_turn_runs_only_on_a_persons_delegation_of_that_exact_turn(acp):
    """L1 no delegation, a person not asked yet, another prompt's, another commission's and another agent's: nothing is
    queued, nothing opened; L2 a person's delegation of this exact turn queues the job acp.turn naming the registration
    protocol_acp_turn, and still opens nothing; L3 the prompt's words are in no file; L4 the same turn again is the
    same job, and a spent delegation runs no second turn; L5 the runner runs it once and records it, not promoted."""
    M = acp
    C, D, J, AD = M["C"], M["D"], M["J"], M["AD"]
    A, words = M["agent"], "G86-WORDS: tidy the made-up module"
    good = M["opener"]()
    for bad in (None, "dlg-" + "0" * 32):
        with pytest.raises(C.Refused):
            C.run(CM_ID, A, words, open_session=good, delegation_id=bad)
    with pytest.raises(C.Refused):
        _delegated(M, words, decide=False)                             # filed, and no person has decided it
    did = _delegated(M, words)
    M["cms"]["cm-0000000000a2"] = {**M["cms"][CM_ID], "id": "cm-0000000000a2"}
    from agentic_core.adapters.agents import kit
    other = kit.Agent(name="other_acp", product="x", transport="acp", licence="x", brief="x", hosted=False)
    for cid, agent, text in ((CM_ID, A, words + "."), ("cm-0000000000a2", A, words), (CM_ID, other, words)):
        with pytest.raises(C.Refused):
            C.run(cid, agent, text, open_session=good, delegation_id=did)
    #  another agent's delegation, though its digest is this very turn's
    real_terms = C.terms
    M["mp"].setattr(C, "terms", lambda *a, **k: {**real_terms(*a, **k), "holder": "agent:other_acp"})
    theirs = _delegated(M, words)
    M["mp"].setattr(C, "terms", real_terms)
    with pytest.raises(C.Refused) as no:
        C.run(CM_ID, A, words, open_session=good, delegation_id=theirs)
    assert "held by this agent" in str(no.value)
    assert J.fold(J.read_rows()) == {} and M["opened"] == [] and C._PENDING == {}
    #  L2
    ops, real = [], AD.admit
    M["mp"].setattr(AD, "admit", lambda op: ops.append(real(op)) or ops[-1])
    got = C.run(CM_ID, A, words, open_session=good, delegation_id=did)
    assert ops[-1].op["capability"] == "protocol_acp_turn" and {"capability", "appraisal"} <= set(ops[-1].steps)
    assert ops[-1].op["ingress"] == "internal" and M["opened"] == [] and got["replay"] is False
    #  the admission in hand: refused at the next side effect once its registration is gone
    from agentic_core.api import resource_fabric as RF
    assert AD.revalidate(ops[-1]) is None
    kept = RF._REGISTRY
    M["mp"].setattr(RF, "_REGISTRY", [r for r in kept if r["id"] != "protocol_acp_turn"])
    assert "no fabric registration" in AD.revalidate(ops[-1]).why
    M["mp"].setattr(RF, "_REGISTRY", kept)
    #  L3
    for p in M["tmp"].rglob("*"):
        assert not p.is_file() or b"G86-WORDS" not in p.read_bytes(), p
    #  L4
    assert C.run(CM_ID, A, words, open_session=good, delegation_id=did) == {"job": got["job"], "replay": True}
    assert J.claim(["acp.turn"], switch_on=lambda s: False) is None
    job = J.claim(["acp.turn"], switch_on=ON)
    asyncio.run(J.run(job))
    end, rec = _job(J, job["id"]), C.runs()[-1]
    assert end["state"] == "done", end
    assert rec["promoted"] is False and rec["state"] == C.STATE and rec["commission_id"] == CM_ID
    assert len(M["opened"]) == 1 and M["opened"][0].pipes.closed and C._PENDING == {}
    assert C.run(CM_ID, A, words, open_session=good, delegation_id=did)["job"] == got["job"]
    assert C._PENDING == {} and len(M["opened"]) == 1 and len(J.fold(J.read_rows())) == 1
    assert D is not None and M["spy"] == []


def test_g86_fu2999_every_side_effect_of_a_turn_is_revalidated_and_counted(acp):
    """L1 a revocation mid-turn: the write after it is not made, the session is closed, the run is recorded, the job
    failed; L2 the chain's work units are the turn's: the open, the prompt and one write are three, the fourth act is
    refused; L3 a commission no longer in progress when the job runs opens nothing; L4 a job whose prompt is not held
    here is refused; L5 a permission is still a person's or the policy's, never a model's (the agent's own "allow" is
    refused); L6 a turn past its seconds has its session closed and does nothing more."""
    M = acp
    C, D, J, AD, S = M["C"], M["D"], M["J"], M["AD"], M["S"]
    A = M["agent"]

    def write(t, name):
        return "fs/write_text_file", {"path": str(t / "s_env" / name), "content": "made"}

    def turn(words, opener, **kw):
        did = _delegated(M, words, **kw)
        C.run(CM_ID, A, words, open_session=opener, delegation_id=did)
        return did, J.claim(["acp.turn"], switch_on=ON)

    def made(i):
        return sorted(p.name for p in (M["tmp"] / f"t{i}" / "s_env").iterdir())
    #  L1: the first write revokes; the job's own checkpoint is held open, so the admission's reading is what refuses
    did, job = turn("one", M["opener"](lambda t: [write(t, "a"), write(t, "b")]))
    from agentic_core.interop.acp_client import fs_policy
    real_write, real_check = fs_policy.Policy.write, J.Checkpoint.__call__

    def once(self, params):
        try:
            return real_write(self, params)
        finally:                                     # PR 490: on Windows the write itself is refused; revoked either way
            D.revoke_where(lambda r: r["id"] == did, by="test", why="test", cancel=False)
    M["mp"].setattr(fs_policy.Policy, "write", once)
    M["mp"].setattr(J.Checkpoint, "__call__", lambda self, tokens=0, tool_calls=0: None)
    asyncio.run(J.run(job))
    M["mp"].setattr(fs_policy.Policy, "write", real_write)
    M["mp"].setattr(J.Checkpoint, "__call__", real_check)
    #  PR 490: on POSIX the first write is made; on Windows it is refused naming the system (no ACP file operation runs
    #  there), and either way the second is refused by the revoked admission, never reaching the file policy
    first = ["a"] if G27.POSIX else []
    assert made(0) == first and _job(J, job["id"])["state"] == "failed" and M["opened"][0].pipes.closed
    if not G27.POSIX:
        assert [r["leg"] for r in M["opened"][0].refusals] == ["fs_write"], M["opened"][0].refusals
        assert f"this system is {sys.platform}" in M["opened"][0].refusals[0]["why"]
    assert C.runs()[-1]["verdict"]["verdict"] == "FAIL" and C.runs()[-1]["error"]
    #  L2
    _d, job = turn("two", M["opener"](lambda t: [write(t, "a"), write(t, "b")]), work_units=3)
    assert job["limits"]["tool_calls"] == 3
    asyncio.run(J.run(job))
    assert made(1) == first and _job(J, job["id"])["reason"] == "tool_calls", _job(J, job["id"])
    #  L3
    _d, job = turn("three", M["opener"]())
    M["cms"][CM_ID]["state"] = "proposed"
    asyncio.run(J.run(job))
    M["cms"][CM_ID]["state"] = "in_progress"
    assert len(M["opened"]) == 2 and "in progress" in _job(J, job["id"])["reason"]
    #  L4
    _d, job = turn("four", M["opener"]())
    C._PENDING.clear()
    asyncio.run(J.run(job))
    assert len(M["opened"]) == 2 and "not held" in _job(J, job["id"])["reason"]
    #  L5
    ask = ("session/request_permission", {"toolCall": {"toolCallId": "t1", "kind": "execute", "title": "run it"},
                                          "options": [{"optionId": "y", "kind": "allow_once"},
                                                      {"optionId": "n", "kind": "reject_once"}],
                                          "_meta": {"allow": True}})
    _d, job = turn("five", M["opener"](lambda t: [ask], person=lambda raised: {
        "allow": True, "decided_by_kind": "person", "decided_by": "the agent's model"}))
    asyncio.run(J.run(job))
    assert M["opened"][-1].permissions[-1]["allowed"] is False
    assert C.runs()[-1]["refused_legs"] == ["permission_model"], C.runs()[-1]
    #  L6
    import time

    def slow(t):
        time.sleep(1.2)
        return [write(t, "late")]
    _d, job = turn("six", M["opener"](slow))
    job = {**job, "limits": {**job["limits"], "seconds": 0.3}}

    async def go():
        await J.run(job)
        await asyncio.sleep(1.5)                                       # the thread's turn ends by itself, refused
    asyncio.run(go())
    assert _job(J, job["id"])["reason"] == "seconds" and made(len(M["opened"]) - 1) == []
    assert M["opened"][-1].pipes.closed and AD is not None and S is not None and M["spy"] == []


def test_g86_fu2999_no_other_path_starts_a_turn_and_a_hosted_agents_barred_prompt_is_refused_first(acp):
    """L1 the only caller of a session's prompt in the tree is the admitted turn; L2 a hosted agent's barred prompt is
    refused before a person is asked, before a delegation and before a job; L3 the prompt's place in memory is on the
    retention register, bounded, and an expired turn is dropped."""
    M = acp
    C, J = M["C"], M["J"]
    calls = []
    for p in (ROOT / "agentic_core").rglob("*.py"):
        src = p.read_text(encoding="utf-8")
        if "acp_client" not in src and "acp_client" not in p.as_posix():
            continue
        for n in ast.walk(ast.parse(src)):
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr == "prompt":
                calls.append(p.relative_to(ROOT).as_posix())
    assert calls == ["agentic_core/interop/acp_client/cascade.py"], calls
    hosted = G27._fixture_agent(hosted=True)
    for go in (lambda: asyncio.run(C.ask(CM_ID, hosted, "Summarise the tafsir notes")),
               lambda: C.run(CM_ID, hosted, "Summarise the tafsir notes", open_session=M["opener"]())):
        with pytest.raises(C.Refused) as no:
            go()
        assert "hosted agent" in str(no.value)
    assert M["opened"] == [] and J.fold(J.read_rows()) == {}
    from agentic_core import retention
    assert retention.PROCESS_MEMORY["agentic_core/interop/acp_client/cascade.py:_PENDING"]
    C._hold({"delegation_id": "old", "expires_at": "2026-01-01T00:00:00Z"})
    for i in range(C.PENDING_MOST + 3):
        C._hold({"delegation_id": f"d{i}", "expires_at": "2099-01-01T00:00:00Z"})
    assert "old" not in C._PENDING and len(C._PENDING) == C.PENDING_MOST
