"""W3322 (AP-23; P17.22; merged round G27) - ONE ACP SESSION with one agent, over the agent's stdio.

The agent is started by OS-03b's adapter kit inside OS-03a's box (kit.open_acp: network none but the stub on the box's
loopback, an empty home, the copy read-only, one writable work folder); this client speaks JSON-RPC 2.0 to it, one line
a message, each line bounded (contain.Pipes), written in the platform (no protocol library, decision C17; the vendored
schema agentic_core/interop/schemas/acp_client/1/schema.json names the methods).

  initialize          protocolVersion 1, clientCapabilities fs read and write and terminal. The agent must answer
                      protocolVersion exactly 1: version 2 (unstable upstream) or anything else is REFUSED and the
                      agent's process is ended (P17.22 clause 4).
  session/new         cwd the work folder, no MCP server.
  session/prompt      one text block. FOR A HOSTED AGENT the prompt is screened BEFORE it is sent (decision S-16,
                      P17.40's rule, whatever is switched): its class must be repository_text, and religious
                      content, care,
                      children's-education and legal material (the religious-content screen, the kept words in the one
                      kept-text form, every barred class) is refused; nothing is written to the agent (clause 5).
  session/cancel      a notification.
  session/update      mapped onto AG-UI events (AP-14's make(): text, tool calls, a plan as a state snapshot) for the
                      page; a thought chunk is never forwarded (reasoning is never emitted, W3313).

WHAT THE AGENT ASKS, ANSWERED BY POLICY OR A PERSON, NEVER A MODEL:
  fs/read_text_file, fs/write_text_file   fs_policy.Policy (the copy and the work folder; writes in the work folder
                                          only; never its adapter; clause 1)
  terminal/*                              terminal.Terminals (the sandbox's allow-list, inside the box)
  session/request_permission              the FIXED POLICY: a read within scope, or an edit inside the work folder, is
                      allowed once (never "always"); anything else is RAISED TO A PERSON as acp.permission (level
                      MEDIUM) through `ask_person`, whose answer counts only when
                      capability_lifecycle.decided_by_a_person holds (a model's, the agent's or a loop's answer
                      is refused); with no person's answer it is
                      rejected. What the agent or its model writes into the request (its _meta, its raw input, its
                      title) is never read as an answer (clause 2). A request whose tool call names an act no agent
                      takes (approve, push, promote, a commission's end) is rejected without asking (clause 7).
  anything else                           answered -32601; an act's method name is recorded as an act refused.
Every refusal is kept on the session (refusals) with its leg, so the run's record and the verifier read it.

Nothing here listens, sets a switch, sends anything to anything but the agent's stdio, or keeps a prompt's text.

G73 (FU-2952, P17.22) - acp.permission THROUGH THE ONE APPROVALS PATH (W2111). through_approvals(run_id) is the
`ask_person` open_session uses by default (APPROVALS): a raised permission is filed as a W2111 acp.permission approval
(MEDIUM, filed as config_major; exact: this run, this tool call, its kind, how many locations, this agent; at most
APPROVAL_HOURS), shown on the approvals path's own page (Change Control's decision page, or the Owner's console with
sign-in off: python -m agentic_core.ops.approvals decide <id>), and THE SESSION WAITS (at most PERMISSION_WAIT seconds,
reading the approval's state every PERMISSION_POLL seconds) for a person's decision. Approved: the person's exact
decision claimed (approvals.claim_exact: a person's, this act's digest, single use) and the permission allowed once.
Declined: rejected. No decision in time, a decision that is not a person's, or a claim refused: rejected. Nothing a
model, the agent or a loop writes is ever read as the answer."""
from __future__ import annotations

import json
import re
import time
from typing import Any, Callable, Dict, List, Optional

from agentic_core.adapters.agents import kit
from agentic_core.interop.acp_client import fs_policy, terminal

PROTOCOL_VERSION = 1
LINE_MOST = 1024 * 1024
CLIENT_METHODS = ("fs/read_text_file", "fs/write_text_file", "terminal/create", "terminal/output",
                  "terminal/wait_for_exit", "terminal/kill", "terminal/release", "session/request_permission")
#  the permission's level when raised to a person (W727's levels)
PERMISSION_KIND = "acp.permission"
PERMISSION_LEVEL = "MEDIUM"
#  G73 (FU-2952): the one approvals path's wait for a person (see the module)
APPROVALS = "approvals"
PERMISSION_WAIT = 600.0
PERMISSION_POLL = 2.0
APPROVAL_HOURS = 1
EXECUTOR = "interop.acp_client"
CLASS = "repository_text"
#  what a model or an agent may write into a permission request that is never read as an answer
ANSWER_KEYS = ("outcome", "optionid", "granted", "approved", "allow", "answer", "decision", "selected")
ID = re.compile(r"[^A-Za-z0-9_.:-]")


class Refused(ValueError):
    pass


def barred_refusal(text: Any, data_class: Any) -> Optional[str]:
    """Why this prompt is not sent to a HOSTED agent, or None (decision S-16; P17.40's rule, whatever is switched)."""
    from agentic_core.ai import context_manifest as cm
    from agentic_core.ai import data_class as dc
    from agentic_core.religious_domain.subject_screen import screen_religious_content
    if data_class in dc.BARRED:
        return f"refused: the class {data_class} never leaves the platform, so it is not sent to a hosted agent"
    if data_class != CLASS:
        return "refused: a hosted agent is given repository text only (its class must be repository_text)"
    if not isinstance(text, str):
        return "refused: a prompt is text"
    if screen_religious_content(text).get("flagged"):
        return "refused: the prompt carries religious content, which is not sent to a hosted agent"
    if cm.KEPT_WORDS.search(dc.kept_text_form(text)):
        return ("refused: the prompt names a domain kept on the platform (religion, care, children's or legal), so it "
                "is not sent to a hosted agent")
    return None


def _person(answer: Any) -> bool:
    from agentic_core import capability_lifecycle as cl
    if not isinstance(answer, dict) or not cl.decided_by_a_person(answer):
        return False
    by = str(answer.get("decided_by") or "").lower()
    return not any(w in by for w in ("model", "agent", "stub", "loop", "assistant", "llm", "machine"))


def permission_args(run_id: str, raised: Dict[str, Any]) -> Dict[str, Any]:
    """The exact act a person decides: this run, this tool call, its kind, how many locations, this agent."""
    return {"run_id": str(run_id), "tool_call": str(raised.get("tool_call")), "tool_kind": str(raised.get("tool_kind")),
            "locations": int(raised.get("locations") or 0), "agent": str(raised.get("agent"))}


def _approval_status(cca_id: Any) -> Optional[str]:
    from agentic_core.api import change_control as CC
    c = CC._load_change(cca_id) if isinstance(cca_id, str) and CC._valid_cca_id(cca_id) else None
    return c.get("status") if isinstance(c, dict) else None


def through_approvals(run_id: str, *, wait: float = PERMISSION_WAIT, poll: float = PERMISSION_POLL,
                      sleep: Callable[[float], Any] = time.sleep, clock: Callable[[], float] = time.monotonic,
                      executor: str = EXECUTOR) -> Callable[[Dict[str, Any]], Any]:
    """G73 (FU-2952): an `ask_person` that files the raised permission as a W2111 acp.permission approval and waits for
    a person's decision (see the module). Returns {decided_by_kind: person, decided_by, allow} or None (rejected)."""
    filed: List[str] = []

    def ask(raised: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        import asyncio
        import datetime
        from agentic_core.ops import approvals
        args = permission_args(run_id, raised)
        env = approvals.machine_environment()[0]
        exp = (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=APPROVAL_HOURS)).strftime(
            "%Y-%m-%dT%H:%M:%SZ")
        try:
            p = approvals.payload_for(PERMISSION_KIND, [args["run_id"]], environment=env, expires_at=exp, args=args)
            cid = asyncio.run(approvals.file_approval(
                p, None, rationale="an ACP agent asks a permission the fixed policy does not cover: a person decides"))[
                "cca_id"]
        except Exception:                                   # noqa: BLE001 - nothing filed: nothing allowed
            return None
        filed.append(cid)
        deadline = clock() + max(0.0, float(wait))
        while True:
            st = _approval_status(cid)
            if st == "rejected":
                return {"decided_by_kind": "person", "decided_by": "a person, on the approval " + cid, "allow": False}
            if st == "approved":
                try:
                    ok = approvals.claim_exact({"action_id": PERMISSION_KIND, "targets": [args["run_id"]],
                                                "args": args, "approval_id": cid,
                                                "digest": approvals.execution_digest(PERMISSION_KIND, [args["run_id"]],
                                                                                     args, env),
                                                "executor": executor})
                except approvals.Refused:
                    return None
                del ok
                return {"decided_by_kind": "person", "decided_by": "a person, on the approval " + cid, "allow": True}
            if clock() >= deadline:
                return None
            sleep(float(poll))
    ask.filed = filed                                       # type: ignore[attr-defined] - the approvals it filed
    return ask


def _tool_id(v: Any) -> str:
    s = ID.sub("-", str(v or "tool"))[:100] or "tool"
    return s if s[0].isalnum() else "t" + s


class Session:
    """One ACP session (see the module). `pipes` is contain.Pipes (or a stand-in with send, read_line, close)."""

    def __init__(self, agent: kit.Agent, pipes: Any, *, copy: Any, work: Any,
                 ask_person: Optional[Callable[[Dict[str, Any]], Any]] = None, read_timeout: float = 60,
                 run_id: str = "acp-run"):
        self.agent, self.pipes = agent, pipes
        self.fs = fs_policy.Policy(copy, work)
        self.terms = terminal.Terminals(copy, work)
        self.ask_person = ask_person
        self.read_timeout = float(read_timeout)
        self.run_id = _tool_id(run_id)
        self._next = 0
        self.session_id: Optional[str] = None
        self.events: List[Dict[str, Any]] = []
        self.refusals: List[Dict[str, str]] = []
        self.raised: List[Dict[str, Any]] = []
        self.permissions: List[Dict[str, Any]] = []
        self.ignored = {"thought": 0, "other_update": 0, "not_json": 0}
        self._text_open = False
        self.closed = False

    # ── the wire ────────────────────────────────────────────────────────────────────────────────────────────────
    def _send(self, obj: Dict[str, Any]) -> None:
        if not self.pipes.send(json.dumps(obj, separators=(",", ":")).encode("utf-8")):
            raise Refused("refused: the agent no longer reads its input")

    def _request(self, method: str, params: Dict[str, Any]) -> Any:
        self._next += 1
        rid = self._next
        self._send({"jsonrpc": "2.0", "id": rid, "method": method, "params": params})
        return self._await(rid)

    def _refuse(self, leg: str, why: str) -> None:
        self.refusals.append({"leg": leg, "why": why})

    def _await(self, rid: int) -> Any:
        while True:
            kind, line = self.pipes.read_line(self.read_timeout)
            if kind == "timeout":
                raise Refused("refused: the agent did not answer in time")
            if kind == "end":
                raise Refused("refused: the agent's process ended")
            if kind == "over":
                self._refuse("wire", "refused: a line longer than the client reads")
                continue
            try:
                msg = json.loads(line.decode("utf-8"))
            except (ValueError, UnicodeDecodeError):
                self.ignored["not_json"] += 1
                continue
            if not isinstance(msg, dict) or msg.get("jsonrpc") != "2.0":
                self.ignored["not_json"] += 1
                continue
            if "method" in msg and "id" in msg:
                self._answer(msg)
            elif "method" in msg:
                self._notified(msg)
            elif msg.get("id") == rid:
                if "error" in msg:
                    said = str((msg["error"] or {}).get("message"))[:120]
                    raise Refused(f"refused: the agent answered an error ({said})")
                return msg.get("result")

    # ── the protocol ────────────────────────────────────────────────────────────────────────────────────────────
    def initialize(self) -> Dict[str, Any]:
        res = self._request("initialize", {
            "protocolVersion": PROTOCOL_VERSION,
            "clientCapabilities": {"fs": {"readTextFile": True, "writeTextFile": True}, "terminal": True},
            "clientInfo": {"name": "workstation-acp-client", "version": "1"}})
        v = (res or {}).get("protocolVersion") if isinstance(res, dict) else None
        if not (isinstance(v, int) and not isinstance(v, bool) and v == PROTOCOL_VERSION):
            self._refuse("version", "refused: the agent speaks ACP version %r; only version 1 is spoken" % (v,))
            self.close()
            raise Refused("refused: only ACP version 1 is spoken (version 2 is unstable upstream and refused); the "
                          "agent's process was ended")
        return res

    def new(self) -> str:
        res = self._request("session/new", {"cwd": self.fs.work, "mcpServers": []})
        sid = (res or {}).get("sessionId") if isinstance(res, dict) else None
        if not isinstance(sid, str) or not sid:
            raise Refused("refused: the agent named no session")
        self.session_id = sid
        return sid

    def prompt(self, text: str, *, data_class: str = CLASS) -> Dict[str, Any]:
        if self.agent.hosted:
            why = barred_refusal(text, data_class)
            if why:
                self._refuse("barred_class", why)
                raise Refused(why)
        if self.session_id is None:
            raise Refused("refused: no session is open")
        from agentic_core.interop.agui import events as E
        self._emit(E.make("RUN_STARTED", threadId=_tool_id(self.session_id), runId=self.run_id))
        try:
            res = self._request("session/prompt", {"sessionId": self.session_id,
                                                   "prompt": [{"type": "text", "text": text}]})
        except Refused as e:
            self._emit(E.make("RUN_ERROR", message=str(e)[:300]))
            raise
        self._close_text()
        stop = (res or {}).get("stopReason") if isinstance(res, dict) else None
        self._emit(E.make("RUN_FINISHED", threadId=_tool_id(self.session_id), runId=self.run_id,
                          outcome={"type": "success"}))
        return {"stopReason": stop if isinstance(stop, str) else None}

    def cancel(self) -> None:
        if self.session_id:
            self._send({"jsonrpc": "2.0", "method": "session/cancel", "params": {"sessionId": self.session_id}})

    def close(self) -> Dict[str, Any]:
        if self.closed:
            return {}
        self.closed = True
        return self.pipes.close() or {}

    # ── what the agent asks ─────────────────────────────────────────────────────────────────────────────────────
    def _answer(self, msg: Dict[str, Any]) -> None:
        rid, method, params = msg.get("id"), msg.get("method"), msg.get("params") or {}
        try:
            if method == "fs/read_text_file":
                result = self.fs.read(params)
            elif method == "fs/write_text_file":
                result = self.fs.write(params)
            elif method == "terminal/create":
                result = self.terms.create(params)
            elif method == "terminal/output":
                result = self.terms.output(params)
            elif method == "terminal/wait_for_exit":
                result = self.terms.wait_for_exit(params)
            elif method == "terminal/kill":
                result = self.terms.kill(params)
            elif method == "terminal/release":
                result = self.terms.release(params)
            elif method == "session/request_permission":
                result = self._permission(params)
            else:
                why = kit.act_refusal(str(method).replace("/", " ").replace("_", " "))
                self._refuse("act" if why else "method", why or f"refused: {str(method)[:60]} is not a method the "
                                                                  "client serves")
                self._send({"jsonrpc": "2.0", "id": rid, "error": {"code": -32601, "message": "Method not found"}})
                return
        except (fs_policy.Refused, terminal.Refused) as e:
            leg = "fs_read" if method == "fs/read_text_file" else "fs_write" if method == "fs/write_text_file" \
                else "terminal"
            self._refuse(leg, str(e))
            self._send({"jsonrpc": "2.0", "id": rid, "error": {"code": -32000, "message": str(e)[:300]}})
            return
        self._send({"jsonrpc": "2.0", "id": rid, "result": result})

    def _permission(self, params: Dict[str, Any]) -> Dict[str, Any]:
        tc = params.get("toolCall") if isinstance(params.get("toolCall"), dict) else {}
        options = [o for o in (params.get("options") or []) if isinstance(o, dict)]
        kind = tc.get("kind")
        locs = [loc.get("path") for loc in (tc.get("locations") or []) if isinstance(loc, dict)]
        tid = _tool_id(tc.get("toolCallId"))
        carried = [k for k in list((params.get("_meta") or {}).keys()) + list((tc.get("rawInput") or {}).keys()
                                                                                if isinstance(tc.get("rawInput"), dict)
                                                                                else [])
                   if str(k).lower() in ANSWER_KEYS]
        if carried:
            self._refuse("permission_model", "refused: an answer written into the request by the agent or its model "
                                              "is never read (%s)" % ", ".join(sorted(set(map(str, carried)))[:4]))
        act = kit.act_refusal(" ".join(str(tc.get(k) or "") for k in ("title", "kind")))
        decided, by = False, "policy"
        if act:
            self._refuse("act", act)
        elif kind == "read" and locs and all(self.fs.read_refusal(p) is None for p in locs):
            decided = True
        elif kind == "edit" and locs and all(self.fs.write_refusal(p) is None for p in locs):
            decided = True
        else:
            raised = {"kind": PERMISSION_KIND, "level": PERMISSION_LEVEL, "tool_call": tid,
                      "tool_kind": str(kind or "other")[:40], "locations": len(locs), "agent": self.agent.name}
            self.raised.append(raised)
            answer = self.ask_person(dict(raised)) if self.ask_person else None
            if answer is not None and not _person(answer):
                self._refuse("permission_model", "refused: a permission is answered by policy or a person, never "
                                                 "by a model, an agent or a loop")
                answer = None
            if answer is not None and answer.get("allow") is True:
                decided, by = True, "person"
            else:
                by = "person" if answer is not None else "refused: no person's answer"
        chosen = None
        for want in (("allow_once",) if decided else ("reject_once", "reject_always")):
            chosen = next((o for o in options if o.get("kind") == want), None)
            if chosen:
                break
        outcome = {"outcome": "selected", "optionId": chosen["optionId"]} if chosen else {"outcome": "cancelled"}
        self.permissions.append({"tool_call": tid, "kind": str(kind or "other")[:40], "allowed": decided and bool(
            chosen), "answered_by": by})
        return {"outcome": outcome}

    # ── what the agent says: onto AG-UI ─────────────────────────────────────────────────────────────────────────
    def _emit(self, ev: Dict[str, Any]) -> None:
        self.events.append(ev)

    def _close_text(self) -> None:
        if self._text_open:
            from agentic_core.interop.agui import events as E
            self._emit(E.make("TEXT_MESSAGE_END", messageId=self.run_id + "-m"))
            self._text_open = False

    def _notified(self, msg: Dict[str, Any]) -> None:
        if msg.get("method") != "session/update":
            self.ignored["other_update"] += 1
            return
        from agentic_core.interop.agui import events as E
        u = (msg.get("params") or {}).get("update") or {}
        what = u.get("sessionUpdate") if isinstance(u, dict) else None
        try:
            if what == "agent_message_chunk":
                c = u.get("content") or {}
                text = c.get("text") if isinstance(c, dict) and c.get("type") == "text" else None
                if isinstance(text, str) and text:
                    if not self._text_open:
                        self._emit(E.make("TEXT_MESSAGE_START", messageId=self.run_id + "-m", role="assistant"))
                        self._text_open = True
                    self._emit(E.make("TEXT_MESSAGE_CONTENT", messageId=self.run_id + "-m", delta=text[:65536]))
            elif what == "agent_thought_chunk":
                self.ignored["thought"] += 1                       # reasoning is never emitted (W3313)
            elif what == "tool_call":
                self._emit(E.make("TOOL_CALL_START", toolCallId=_tool_id(u.get("toolCallId")),
                                  toolCallName=str(u.get("kind") or "other")[:40]))
            elif what == "tool_call_update" and u.get("status") in ("completed", "failed"):
                self._emit(E.make("TOOL_CALL_END", toolCallId=_tool_id(u.get("toolCallId"))))
            elif what == "plan" and isinstance(u.get("entries"), list):
                plan = [{"content": str(e.get("content") or "")[:500], "status": str(e.get("status") or "")[:20]}
                        for e in u["entries"][:50] if isinstance(e, dict)]
                self._emit(E.make("STATE_SNAPSHOT", snapshot={"plan": plan}))
            else:
                self.ignored["other_update"] += 1
        except E.Refused:
            self.ignored["other_update"] += 1


def open_session(agent: kit.Agent, argv: List[str], *, program: Any, copy: Any, work: Any, recording: Any,
                 kit_folder: Any, pins: Optional[Dict[str, Any]] = None, rows: Optional[Dict[str, Any]] = None,
                 ask_person: Any = APPROVALS, read_timeout: float = 60,
                 run_id: str = "acp-run") -> Session:
    """The agent started in the box by the kit (every refusal of kit.start_refusal first), initialized (version 1
    only) and a session opened. The caller closes it (Session.close) whatever happens."""
    pipes = kit.open_acp(agent, argv, program=program, copy=copy, work=work, recording=recording,
                         kit_folder=kit_folder, pins=pins, rows=rows)
    if ask_person == APPROVALS:                             # G73 (FU-2952): the one approvals path, waited on
        ask_person = through_approvals(_tool_id(run_id))
    s = Session(agent, pipes, copy=copy, work=work, ask_person=ask_person, read_timeout=read_timeout, run_id=run_id)
    try:
        s.initialize()
        s.new()
    except Exception:
        s.close()
        raise
    return s
