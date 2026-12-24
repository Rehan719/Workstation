"""W2904 (MCP-A04, P14.5; merged round G10) - THE OUTBOUND CLIENT: one contained server process per call, spoken to
over its stdin and stdout, bounded at every read. It is reached ONLY through agentic_core/mcp/perimeter.py (the one
outbound perimeter and admission order, integration I5), which admits the row first; nothing here admits anything.

A CALL (call_tool):
  1. LAUNCH, CONTAINED (the design's B2): a fresh work folder; the block (sandbox/sitecustomize_block.py) copied into
     it as sitecustomize.py, as the loop's sandbox copies it; the environment is contain.scrubbed_env plus the block's
     settings from runner.block_env (W2008's own helper: the live tree, the data root, the real home and every data
     root denied; writes only in the work folder), with WS_SANDBOX_NET=none (every connection, bind, datagram and name
     lookup refused, the loopback included), WS_SANDBOX_READ widened to exactly what the launcher needs (its own file,
     docs/MCP_SERVERS.json and the row's module folder) and WS_MCP_MODULE naming the admitted module. No key, no switch
     (MCP_CLIENT among them: contain.SWITCHES) and no credential reaches it, but by contain.hand_credential (merged
     round G72, FU-2681): a row naming as credential_ref exactly its own machine variable (WS_MCP_CREDENTIAL_<ROW ID>)
     has that one value handed to its child alone as MCP_SERVER_CREDENTIAL, its name said in the result and its value
     withheld from the answer and the child's words; any other credential_ref is refused (none is admitted before the
     audit). argv is fixed: [python, -s, -B, agentic_core/mcp/_launch.py, <module>].
     POSIX only: on another system nothing is launched (the block's /proc and process-group limits are POSIX's).
  2. APPRAISAL ON EACH LAUNCH: tools/list is asked first. The live tool names must equal the row's pinned names, and
     each tool's sha256 over RFC 8785 JSON of {name, description, inputSchema} its pinned live_digest. Any difference
     quarantines the row (lifecycle.quarantine, under the store's lock, never self-cleared) and calls nothing. A
     server's own description is compared, never read into anything.
  3. tools/call, then the answer: one JSON-RPC 2.0 object with this call's id, read with the protocol core's strict
     parse rules (wire.py: depth, a key given twice, NaN, long integers), at most the row's result ceiling in bytes,
     content of text items only (an image, audio or any other item is refused). A frame the client does not read, a
     reply to another id, a batch, a line past the ceiling or no answer within the call's seconds ends the call.
  4. CERTAINTY: an end before tools/call was written is a failure (nothing was asked). Once it was written, any end
     but a well-formed answer is OUTCOME UNKNOWN: the server may have acted. The perimeter never retries it.
Every result carries NETWORK_SAID's best-effort words and the limits the envelope set (on Windows, WINDOWS_LIMITS).
Nothing here reaches a model; an answer is data, marked untrusted by the perimeter."""
from __future__ import annotations

import hashlib
import json
import os
import pathlib
import shutil
import tempfile
import time
import uuid
from typing import Any, Dict, List, Optional

ROOT = pathlib.Path(__file__).resolve().parents[2]
LAUNCHER = ROOT / "agentic_core" / "mcp" / "_launch.py"
REVISION = "2026-07-28"
META_VERSION = "io.modelcontextprotocol/protocolVersion"
#  merged round G85 (FU-3019, P14.9) - THE REQUEST ENVELOPE: every key the pinned 2026-07-28 types REQUIRE of a
#  request's params._meta (RequestMetaObject: the protocol version and the client's capabilities), and nothing they make
#  optional: no clientInfo (self-asserted, and it would name this machine's software), no log level, no progress token.
#  The capabilities are empty: this client offers the server nothing (no sampling, no roots, no elicitation).
#  integration_tests/test_g85_mcp_register.py holds ENVELOPE_KEYS equal to the oracle schemas' required list.
META_CAPABILITIES = "io.modelcontextprotocol/clientCapabilities"
ENVELOPE_KEYS = (META_VERSION, META_CAPABILITIES)


def envelope() -> Dict[str, Any]:
    """A fresh params._meta for one request: the revision and the (empty) client capabilities."""
    return {META_VERSION: REVISION, META_CAPABILITIES: {}}
NETWORK_SAID = ("the server ran under the sandbox's best-effort block with the network none (an audit hook from "
                "sitecustomize on PYTHONPATH: no connection, bind, datagram or name lookup, the loopback included; no "
                "read of the live tree, the data root, the real home or another process's /proc; no write outside its "
                "work folder; no shell): it is a block, never isolation, and native code it does not start is not "
                "stopped by it")
FRAME_SLACK = 4096                       # an answer's frame may be this much larger than its content's ceiling


class Refused(ValueError):
    """Nothing was launched."""


def tool_digest(tool: Dict[str, Any]) -> str:
    """sha256 over RFC 8785 JSON of the tool as its server lists it: {name, description, inputSchema}."""
    from agentic_core.api.instrument_cell import jcs
    body = {"name": tool.get("name"), "description": tool.get("description"), "inputSchema": tool.get("inputSchema")}
    return hashlib.sha256(jcs(body).encode("utf-8")).hexdigest()


def _module_folder(module: str) -> pathlib.Path:
    return ROOT.joinpath(*module.split(".")[:-1])


def launch_spec(row: Dict[str, Any], work: pathlib.Path) -> Dict[str, Any]:
    """{argv, env, cwd} for the row's server, built as the module says (the guard reads it too)."""
    from agentic_core.sandbox import contain, runner
    #  merged round G72 (FU-2681, P14.13) - a row naming a credential is launched only through contain's one named rule
    #  (hand_credential): exactly its own credential, read by name from the machine, handed to this child alone
    cred = row.get("credential_ref")
    if cred is not None:
        try:
            contain.credential_name(row.get("id"))
        except contain.Refused as e:
            raise Refused(f"{e}; nothing was launched") from None
        if cred != contain.credential_name(row.get("id")):
            raise Refused(f"the row names a credential other than its own ({contain.credential_name(row.get('id'))}); "
                          "nothing was launched")
    block, cwd = work / "block", work / "cwd"
    block.mkdir()
    cwd.mkdir()
    shutil.copyfile(str(runner.BLOCK), str(block / "sitecustomize.py"))
    benv = runner.block_env(block, work, work, ROOT)
    reads = [p for p in benv["WS_SANDBOX_READ"].split(os.pathsep) if p]
    reads += [os.path.realpath(str(p)) for p in (LAUNCHER, ROOT / "docs" / "MCP_SERVERS.json",
                                                   _module_folder(row["module"]))]
    benv["WS_SANDBOX_READ"] = os.pathsep.join(reads)
    benv["WS_SANDBOX_NET"] = "none"
    benv["WS_MCP_MODULE"] = row["module"]
    env = contain.scrubbed_env(str(work), benv)
    handed = None
    if cred is not None:
        try:
            handed = contain.hand_credential(env, row_id=row.get("id"), credential_ref=cred)
        except contain.Refused as e:
            raise Refused(f"{e}; nothing was launched") from None
    argv = [contain.python(), "-s", "-B", str(LAUNCHER), row["module"]]
    return {"argv": argv, "env": env, "cwd": str(cwd), "credential": handed}


def _withheld(text: Any, spec: Optional[Dict[str, Any]]) -> Any:
    """FU-2681 - the handed credential's value never leaves the call: withheld from the child's answer and its words."""
    value = ((spec or {}).get("env") or {}).get("MCP_SERVER_CREDENTIAL") if (spec or {}).get("credential") else None
    if not value or not isinstance(text, str):
        return text
    return text.replace(value, "[a credential, withheld]")


def _reply(raw: bytes, want_id: int) -> Dict[str, Any]:
    """The answer to request want_id, read strictly, or ValueError naming why."""
    from agentic_core.mcp import wire
    if wire.depth_exceeds(raw):
        raise ValueError("an answer nested too deep")
    try:
        doc = json.loads(raw.decode("utf-8"), object_pairs_hook=wire._strict_object, parse_constant=wire._no_constant,
                         parse_float=wire._finite_float, parse_int=wire._bounded_int)
    except (wire.Refused, RecursionError, ValueError, UnicodeDecodeError):
        raise ValueError("a frame that is not JSON the client reads") from None
    if not isinstance(doc, dict):
        raise ValueError("a frame that is not one object (a batch is not read)")
    if doc.get("jsonrpc") != "2.0" or doc.get("id") != want_id or isinstance(doc.get("id"), bool):
        raise ValueError("a frame that is not the answer to this request")
    if ("result" in doc) == ("error" in doc):
        raise ValueError("an answer with neither or both of result and error")
    return doc


def _ask(pipes, want_id: int, method: str, params: Dict[str, Any], deadline: float) -> Dict[str, Any]:
    frame = {"jsonrpc": "2.0", "id": want_id, "method": method,
             "params": dict(params, _meta=envelope())}
    if not pipes.send(json.dumps(frame, ensure_ascii=True, separators=(",", ":")).encode("ascii")):
        raise EOFError("the server stopped reading")
    while True:
        kind, raw = pipes.read_line(max(0.0, deadline - time.monotonic()))
        if kind == "timeout":
            raise TimeoutError("no answer within the call's seconds")
        if kind == "end":
            raise EOFError("the server ended without an answer")
        if kind == "over":
            raise OverflowError("an answer past the result ceiling")
        if raw.strip():
            return _reply(raw, want_id)


def _content(result: Any, cap: int) -> List[str]:
    if not isinstance(result, dict) or not isinstance(result.get("content"), list):
        raise ValueError("a result with no content list")
    texts, size = [], 0
    for item in result["content"]:
        if not (isinstance(item, dict) and item.get("type") == "text" and isinstance(item.get("text"), str)):
            raise ValueError("a content item that is not text (an image, audio or anything else is not read)")
        size += len(item["text"].encode("utf-8"))
        if size > cap:
            raise OverflowError("an answer past the result ceiling")
        texts.append(item["text"])
    return texts


#  W2913 (MCP-D01, P14.12; merged round G23) - A TASK: a tools/call augmented with {task: {ttl}} (the protocol's Tasks).
#  The server may answer at once (an ordinary result) or with a task it is working on ({task: {taskId, status}}); the
#  client then asks tasks/get until the status is completed, failed or cancelled, and reads the answer with tasks/result,
#  all within the call's seconds. Once tools/call was written, ANY end but a well-formed answer is OUTCOME UNKNOWN, as
#  for an ordinary call: never retried. A task id is read as an id ([A-Za-z0-9_-], at most 64), never echoed outward.
TASK_DONE = ("completed",)
TASK_ENDED = ("failed", "cancelled")
TASK_WORKING = ("working", "submitted", "input_required")
TASK_POLL_S = 0.05


def _task_id(v: Any) -> str:
    import re as _re
    if not isinstance(v, str) or not _re.fullmatch(r"[A-Za-z0-9_-]{1,64}", v):
        raise ValueError("a task id that is not an id")
    return v


def _task_answer(pipes, ans: Dict[str, Any], deadline: float) -> Dict[str, Any]:
    """The tools/call answer, or, for a task the server is working on, its result once it completed."""
    res = ans.get("result")
    if not (isinstance(res, dict) and isinstance(res.get("task"), dict)):
        return ans
    tid = _task_id(res["task"].get("taskId"))
    status, n = res["task"].get("status"), 10
    while status not in TASK_DONE:
        if status in TASK_ENDED:
            raise ValueError(f"the task ended {status}")
        if status not in TASK_WORKING:
            raise ValueError("a task status the client does not read")
        if time.monotonic() >= deadline:
            raise TimeoutError("the task did not complete within the call's seconds")
        time.sleep(TASK_POLL_S)
        n += 1
        got = _ask(pipes, n, "tasks/get", {"taskId": tid}, deadline)
        if "error" in got or not isinstance(got.get("result"), dict):
            raise ValueError("tasks/get did not answer with a task")
        if got["result"].get("taskId") != tid:
            raise ValueError("tasks/get answered for another task")
        status = got["result"].get("status")
    return _ask(pipes, n + 1, "tasks/result", {"taskId": tid}, deadline)


def call_tool(row: Dict[str, Any], tool: str, arguments: Dict[str, Any], *, seconds: float,
              result_cap: int, task_ttl_ms: Optional[int] = None) -> Dict[str, Any]:
    """One call to an ADMITTED row's tool (the perimeter admitted it; this function admits nothing). Returns
    {outcome: answered | tool_error | failed | outcome_unknown | quarantined, sent, texts, bytes, seconds, why,
    result_sha256, network, limits, exit}. With task_ttl_ms (W2913), the call is made as a task."""
    from agentic_core.mcp import lifecycle
    from agentic_core.sandbox import contain
    if not contain.POSIX:
        raise Refused("the outbound client launches its servers on POSIX only: nothing was launched")
    pins = {t["name"]: t.get("live_digest") for t in row.get("tools") or []}
    work = pathlib.Path(tempfile.mkdtemp(prefix="mcp-call-"))
    out: Dict[str, Any] = {"outcome": "failed", "sent": False, "texts": [], "bytes": 0, "why": None,
                           "result_sha256": None, "network": NETWORK_SAID, "limits": None, "exit": None,
                           "row": row.get("id"), "tool": tool}
    pipes = None
    spec = None
    t0 = time.monotonic()
    deadline = t0 + float(seconds)
    try:
        spec = launch_spec(row, work)
        out["credential"] = spec.get("credential")                 # FU-2681: names only, never the value
        pipes = contain.spawn_pipes(spec["argv"], spec["cwd"], spec["env"], cap=int(result_cap) + FRAME_SLACK,
                                    cpu_seconds=max(5, int(seconds) + 5))
        out["limits"] = pipes.limits
        listed = _ask(pipes, 1, "tools/list", {}, deadline)
        tools = (listed.get("result") or {}).get("tools") if isinstance(listed.get("result"), dict) else None
        if not isinstance(tools, list) or not all(isinstance(t, dict) for t in tools):
            raise ValueError("a tools/list answer that is not a list of tools")
        live = {}
        for t in tools:
            if t.get("name") in live:
                raise ValueError("a tool listed twice")
            live[t.get("name")] = tool_digest(t)
        if set(live) != set(pins) or any(live[n] != pins[n] for n in pins):
            why = ("its server's live tools differ from the pinned names and digests (names "
                   + ("equal" if set(live) == set(pins) else "differ") + "): quarantined until a person reinstates it")
            lifecycle.quarantine(row["id"], why)
            out.update(outcome="quarantined", why=why)
            return out
        out["sent"] = True
        params = {"name": tool, "arguments": arguments}
        if task_ttl_ms is not None:
            params["task"] = {"ttl": int(task_ttl_ms)}
        ans = _ask(pipes, 2, "tools/call", params, deadline)
        if task_ttl_ms is not None and "error" not in ans:
            ans = _task_answer(pipes, ans, deadline)
        if "error" in ans:
            out.update(outcome="tool_error", why="the server answered with an error")
            return out
        texts = [_withheld(x, spec) for x in _content(ans["result"], int(result_cap))]
        blob = "\n".join(texts)
        out.update(outcome="tool_error" if ans["result"].get("isError") is True else "answered", texts=texts,
                   bytes=len(blob.encode("utf-8")),
                   result_sha256=hashlib.sha256(blob.encode("utf-8")).hexdigest())
        return out
    except (TimeoutError, EOFError, OverflowError, ValueError) as e:
        out.update(outcome="outcome_unknown" if out["sent"] else "failed", why=str(e)[:200])
        return out
    finally:
        if pipes is not None:
            end = pipes.close()
            out["exit"], out["limits"] = end["exit"], end["limits"]
            out["stderr_tail"] = _withheld(end["stderr"], spec)[-300:]   # the child's own words, a credential withheld
        out["seconds"] = round(time.monotonic() - t0, 3)
        shutil.rmtree(str(work), ignore_errors=True)


def new_token() -> str:
    return "call-" + uuid.uuid4().hex[:16]


def list_tools(row: Dict[str, Any], *, seconds: float, result_cap: int) -> Dict[str, Any]:
    """W2914 (MCP-E01, P14.13; merged round G23) - A FIRST CONTACT's listing: the row's server launched exactly as for a
    call (contained, the network none, the fixed launcher) and asked tools/list ONLY; nothing is called. Returns
    {ok, tools: {name: live_digest}, why}. The live descriptions are digested, never returned or read into anything:
    a person writes the pinned ones (agentic_core/mcp/connectors.py first_contact quarantines the row meanwhile)."""
    from agentic_core.sandbox import contain
    if not contain.POSIX:
        raise Refused("the outbound client launches its servers on POSIX only: nothing was launched")
    work = pathlib.Path(tempfile.mkdtemp(prefix="mcp-list-"))
    out: Dict[str, Any] = {"ok": False, "tools": {}, "why": None, "network": NETWORK_SAID}
    pipes = None
    try:
        spec = launch_spec(row, work)
        pipes = contain.spawn_pipes(spec["argv"], spec["cwd"], spec["env"], cap=int(result_cap) + FRAME_SLACK,
                                    cpu_seconds=max(5, int(seconds) + 5))
        listed = _ask(pipes, 1, "tools/list", {}, time.monotonic() + float(seconds))
        tools = (listed.get("result") or {}).get("tools") if isinstance(listed.get("result"), dict) else None
        if not isinstance(tools, list) or not all(isinstance(t, dict) for t in tools):
            raise ValueError("a tools/list answer that is not a list of tools")
        for t in tools:
            name = t.get("name")
            if not isinstance(name, str) or name in out["tools"]:
                raise ValueError("a tool listed twice, or without a name")
            out["tools"][name] = tool_digest(t)
        out["ok"] = True
        return out
    except (TimeoutError, EOFError, OverflowError, ValueError) as e:
        out["why"] = str(e)[:200]
        return out
    finally:
        if pipes is not None:
            pipes.close()
        shutil.rmtree(str(work), ignore_errors=True)
