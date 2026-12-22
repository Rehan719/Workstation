"""W3313 (AP-14, P17.14; merged round G21) - THE AG-UI EVENTS, written here (decision C17: no protocol library in the
product's lock; the ag-ui-protocol SDK lives only in its own pinned worker environment, which no test installs).

The AG-UI 1.0 event families this platform emits (FAMILIES), each with its required fields (REQUIRED) and the fields it
may carry (OPTIONAL); make() builds one and refuses anything else:
  run        RUN_STARTED {threadId, runId, parentRunId?}  (a SUBAGENT's run is a RUN_STARTED naming its parentRunId)
             RUN_FINISHED {threadId, runId, result?, outcome?}  (1.0's outcome object: {type "success"}, or THE
             INTERRUPT OUTCOME {type "interrupt", interrupts [{id: the W2111 approval's id, reason}]}: the run pauses
             until a PERSON decides that approval; the landing of G21 moved it from a string and a separate interrupt
             field, which ag-ui-protocol 1.0.0 and the vendored 1.0 schema both refused)
             RUN_ERROR {message, code?}  (a cancel is a RUN_ERROR with code "stopped")
  step       STEP_STARTED, STEP_FINISHED {stepName}
  text       TEXT_MESSAGE_START {messageId, role}, TEXT_MESSAGE_CONTENT {messageId, delta}, TEXT_MESSAGE_END
  tool call  TOOL_CALL_START {toolCallId, toolCallName, parentMessageId?}, TOOL_CALL_ARGS {toolCallId, delta},
             TOOL_CALL_END {toolCallId}, TOOL_CALL_RESULT {messageId, toolCallId, content}
  state      STATE_SNAPSHOT {snapshot}, STATE_DELTA {delta: JSON Patch, S-4's rules (delta_refusal)},
             MESSAGES_SNAPSHOT {messages}
  activity   ACTIVITY_SNAPSHOT {messageId, activityType, content}
  custom     CUSTOM {name, value}: the name one of CUSTOM_NAMES (an allow-list)

REASONING IS NEVER EMITTED: the REASONING_* and THINKING_* families (and any family not listed) are refused by make()
and by the log's writer, which calls it; a model's thinking text is never forwarded (no field of any event is named
for it: THINKING_KEYS are refused inside a CUSTOM value too). RAW (an outside system's event, passed through) is not
emitted either: nothing outside is passed through.

STATE (S-4): the server is authoritative. A delta is JSON Patch limited to add, replace and remove; a path segment
__proto__, constructor or prototype is refused; every path lies inside the run's declared state schema (its top-level
keys); at most 64 KB, depth at most 8, at most 200 operations. apply_delta() applies a checked delta to a snapshot,
never a client's: no state a client sends is ever accepted as truth.

encode() writes one server-sent event: `id: N`, then `data: <the event as JSON>`. Importing this imports nothing."""
from __future__ import annotations

import copy
import json
import re
from typing import Any, Dict, List, Optional, Tuple

REQUIRED: Dict[str, Tuple[str, ...]] = {
    "RUN_STARTED": ("threadId", "runId"),
    "RUN_FINISHED": ("threadId", "runId"),
    "RUN_ERROR": ("message",),
    "STEP_STARTED": ("stepName",),
    "STEP_FINISHED": ("stepName",),
    "TEXT_MESSAGE_START": ("messageId", "role"),
    "TEXT_MESSAGE_CONTENT": ("messageId", "delta"),
    "TEXT_MESSAGE_END": ("messageId",),
    "TOOL_CALL_START": ("toolCallId", "toolCallName"),
    "TOOL_CALL_ARGS": ("toolCallId", "delta"),
    "TOOL_CALL_END": ("toolCallId",),
    "TOOL_CALL_RESULT": ("messageId", "toolCallId", "content"),
    "STATE_SNAPSHOT": ("snapshot",),
    "STATE_DELTA": ("delta",),
    "MESSAGES_SNAPSHOT": ("messages",),
    "ACTIVITY_SNAPSHOT": ("messageId", "activityType", "content"),
    "CUSTOM": ("name", "value"),
}
OPTIONAL: Dict[str, Tuple[str, ...]] = {
    "RUN_STARTED": ("parentRunId",),
    "RUN_FINISHED": ("result", "outcome"),
    "RUN_ERROR": ("code",),
    "TOOL_CALL_START": ("parentMessageId",),
    "TOOL_CALL_RESULT": ("role",),
}
FAMILIES = tuple(REQUIRED)
COMMON = ("timestamp",)
#  never emitted: a model's reasoning (decision of the design, W3313) and an outside system's raw events
REFUSED_PREFIXES = ("REASONING", "THINKING")
NOT_EMITTED = ("RAW",)
THINKING_KEYS = ("thinking", "reasoning", "reasoning_content", "thoughts", "thought")
#  CUSTOM's allow-list: ws.frame carries one frame of a route's own answer, as the route wrote it (its pages read it,
#  AP-16 projects the text onto the TEXT_MESSAGE family once no page reads the frames); ws.raw a frame that was not
#  JSON (the client shows it as an error event, never drops it); ws.interrupt and ws.resumed an interrupt's record
#  (the RUN_FINISHED interrupt outcome is the protocol's event); ws.queued a remote run waiting for its job's runner;
#  ws.a2a one event of an A2A task's stream (interop/a2a/stream.py writes through this writer: G73, FU-2853)
CUSTOM_NAMES = ("ws.frame", "ws.raw", "ws.interrupt", "ws.resumed", "ws.queued", "ws.a2a")
ROLES = ("assistant", "user", "system", "tool", "developer")
OUTCOMES = ("success", "interrupt")
TERMINAL = ("RUN_FINISHED", "RUN_ERROR")
#  S-4: the delta rules
DELTA_OPS = ("add", "replace", "remove")
FORBIDDEN_SEGMENTS = ("__proto__", "constructor", "prototype")
DELTA_BYTES = 64 * 1024
DELTA_DEPTH = 8
DELTA_OPS_MAX = 200
#  an event's own bound (a frame of a route's answer is at most this, encoded)
EVENT_BYTES = 1024 * 1024
ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}\Z")


class Refused(ValueError):
    """An event (or a delta) this platform never emits; nothing was written."""


def family_refusal(kind: Any) -> Optional[str]:
    """Why an event family is never emitted, or None."""
    if not isinstance(kind, str):
        return "refused: an event names its family"
    if kind.startswith(REFUSED_PREFIXES):
        return "refused: a model's reasoning is never emitted (W3313)"
    if kind in NOT_EMITTED:
        return "refused: an outside system's raw event is never passed through"
    if kind not in REQUIRED:
        return "refused: not an AG-UI 1.0 event family this platform emits"
    return None


def _thinking_in(v: Any, depth: int = 0) -> bool:
    if depth > 32:
        return True
    if isinstance(v, dict):
        return any((isinstance(k, str) and k.lower() in THINKING_KEYS) or _thinking_in(x, depth + 1)
                   for k, x in v.items())
    if isinstance(v, list):
        return any(_thinking_in(x, depth + 1) for x in v)
    return False


def make(kind: str, **fields: Any) -> Dict[str, Any]:
    """One event of `kind` with exactly its fields, or Refused."""
    why = family_refusal(kind)
    if why:
        raise Refused(why)
    need = REQUIRED[kind]
    allowed = set(need) | set(OPTIONAL.get(kind, ())) | set(COMMON)
    extra = set(fields) - allowed
    if extra:
        raise Refused(f"refused: {kind} carries no field {sorted(extra)[0]}")
    for k in need:
        if fields.get(k) is None:
            raise Refused(f"refused: {kind} needs {k}")
    for k in ("threadId", "runId", "parentRunId", "messageId", "toolCallId"):
        if k in fields and fields[k] is not None and (not isinstance(fields[k], str) or not ID.match(fields[k])):
            raise Refused(f"refused: {k} is an id")
    if kind == "TEXT_MESSAGE_START" and fields["role"] not in ROLES:
        raise Refused("refused: not a message role")
    if kind in ("TEXT_MESSAGE_CONTENT", "TOOL_CALL_ARGS") and (not isinstance(fields["delta"], str)
                                                                or not fields["delta"]):
        raise Refused(f"refused: {kind}'s delta is text, never empty")
    if kind == "RUN_ERROR" and not isinstance(fields["message"], str):
        raise Refused("refused: an error's message is text")
    if kind == "RUN_FINISHED":
        oc = fields.get("outcome")
        if oc is not None:
            if not isinstance(oc, dict) or oc.get("type") not in OUTCOMES:
                raise Refused("refused: not a run's outcome (1.0: an object naming its type)")
            if oc["type"] == "success" and set(oc) != {"type"}:
                raise Refused("refused: a success outcome carries nothing else")
            if oc["type"] == "interrupt":
                its = oc.get("interrupts")
                if set(oc) != {"type", "interrupts"} or not isinstance(its, list) or len(its) != 1 or any(
                        not isinstance(it, dict) or set(it) - {"id", "reason"} or not isinstance(it.get("id"), str)
                        or not isinstance(it.get("reason", ""), str) for it in its):
                    raise Refused("refused: an interrupt outcome names one interrupt {id, reason}: the id of a "
                                  "person's W2111 approval")
    if kind == "CUSTOM":
        if fields["name"] not in CUSTOM_NAMES:
            raise Refused("refused: a custom event's name is on the allow-list")
        if _thinking_in(fields["value"]):
            raise Refused("refused: a model's reasoning is never emitted (W3313)")
    if kind == "STATE_DELTA":
        why = delta_refusal(fields["delta"], None)
        if why:
            raise Refused(why)
    if kind == "STATE_SNAPSHOT" and not isinstance(fields["snapshot"], dict):
        raise Refused("refused: a state snapshot is an object")
    if kind == "MESSAGES_SNAPSHOT":
        ms = fields["messages"]
        if not isinstance(ms, list) or any(not isinstance(m, dict) or m.get("role") not in ROLES for m in ms):
            raise Refused("refused: a messages snapshot is a list of messages with their roles")
    ev = {"type": kind}
    ev.update({k: v for k, v in fields.items() if v is not None})
    try:
        raw = json.dumps(ev, separators=(",", ":"), ensure_ascii=False, allow_nan=False)
    except (TypeError, ValueError):
        raise Refused("refused: an event is JSON") from None
    if len(raw.encode("utf-8")) > EVENT_BYTES:
        raise Refused("refused: an event is at most 1 MB")
    return ev


def check(ev: Any) -> Dict[str, Any]:
    """An event read back (from the log, or from a fixture) checked again as make() would build it."""
    if not isinstance(ev, dict):
        raise Refused("refused: an event is an object")
    body = {k: v for k, v in ev.items() if k != "type"}
    return make(ev.get("type"), **body)


# ── S-4: state deltas ───────────────────────────────────────────────────────────────────────────────────────────────
def _segments(path: Any) -> Optional[List[str]]:
    """A JSON Pointer's segments (RFC 6901), or None for one that is not a pointer."""
    if not isinstance(path, str) or not path.startswith("/"):
        return None
    out = []
    for s in path[1:].split("/"):
        if re.search(r"~[^01]|~\Z", s):
            return None
        out.append(s.replace("~1", "/").replace("~0", "~"))
    return out


def _depth(v: Any, d: int = 0) -> int:
    if d > DELTA_DEPTH + 1:
        return d
    if isinstance(v, dict):
        return max([d + 1] + [_depth(x, d + 1) for x in v.values()])
    if isinstance(v, list):
        return max([d + 1] + [_depth(x, d + 1) for x in v])
    return d


def delta_refusal(delta: Any, schema_keys: Optional[Tuple[str, ...]]) -> Optional[str]:
    """Why a state delta is refused (S-4), or None: JSON Patch with add, replace and remove only; no segment
    __proto__, constructor or prototype; every path inside the run's declared state schema (its top-level keys, when
    given); at most 64 KB, depth at most 8, at most 200 operations."""
    if not isinstance(delta, list):
        return "refused: a state delta is a JSON Patch (a list of operations)"
    if len(delta) > DELTA_OPS_MAX:
        return f"refused: a state delta holds at most {DELTA_OPS_MAX} operations"
    try:
        size = len(json.dumps(delta, separators=(",", ":"), allow_nan=False).encode("utf-8"))
    except (TypeError, ValueError):
        return "refused: a state delta is JSON"
    if size > DELTA_BYTES:
        return "refused: a state delta is at most 64 KB"
    for op in delta:
        if not isinstance(op, dict) or op.get("op") not in DELTA_OPS:
            return "refused: a state delta's operations are add, replace and remove only"
        if set(op) - {"op", "path", "value"} or (op["op"] != "remove") != ("value" in op):
            return "refused: an operation is {op, path, value} (no value for remove)"
        segs = _segments(op.get("path"))
        if not segs or segs == [""]:
            return "refused: an operation's path is a JSON Pointer below the state's root"
        if any(s in FORBIDDEN_SEGMENTS for s in segs):
            return "refused: a path segment __proto__, constructor or prototype is never written"
        if len(segs) > DELTA_DEPTH or ("value" in op and len(segs) + _depth(op["value"]) > DELTA_DEPTH):
            return f"refused: a state is at most {DELTA_DEPTH} deep"
        if schema_keys is not None and segs[0] not in schema_keys:
            return "refused: the path is outside the run's declared state schema"
    return None


def apply_delta(snapshot: Dict[str, Any], delta: List[Dict[str, Any]],
                schema_keys: Optional[Tuple[str, ...]]) -> Dict[str, Any]:
    """A NEW state: `delta` (checked by delta_refusal first) applied to the server's own `snapshot`. Refused: nothing
    changed (the snapshot given is never touched)."""
    why = delta_refusal(delta, schema_keys)
    if why:
        raise Refused(why)
    doc = copy.deepcopy(snapshot)
    for op in delta:
        segs = _segments(op["path"]) or []
        cur: Any = doc
        for s in segs[:-1]:
            if isinstance(cur, dict) and s in cur:
                cur = cur[s]
            elif isinstance(cur, list) and s.isdigit() and int(s) < len(cur):
                cur = cur[int(s)]
            else:
                raise Refused("refused: the path names nothing in the state")
        last = segs[-1]
        if isinstance(cur, dict):
            if op["op"] != "add" and last not in cur:
                raise Refused("refused: the path names nothing in the state")
            if op["op"] == "remove":
                del cur[last]
            else:
                cur[last] = copy.deepcopy(op["value"])
        elif isinstance(cur, list):
            if last == "-" and op["op"] == "add":
                cur.append(copy.deepcopy(op["value"]))
                continue
            if not last.isdigit() or int(last) > len(cur) or (op["op"] != "add" and int(last) >= len(cur)):
                raise Refused("refused: the path names nothing in the state")
            i = int(last)
            if op["op"] == "add":
                cur.insert(i, copy.deepcopy(op["value"]))
            elif op["op"] == "replace":
                cur[i] = copy.deepcopy(op["value"])
            else:
                del cur[i]
        else:
            raise Refused("refused: the path names nothing in the state")
    if _depth(doc) > DELTA_DEPTH + 1:
        raise Refused(f"refused: a state is at most {DELTA_DEPTH} deep")
    return doc


def encode(ev: Dict[str, Any], event_id: Optional[int]) -> str:
    """One server-sent event: its id line (when it has one) and its data line."""
    data = json.dumps(ev, separators=(",", ":"), ensure_ascii=False)
    return (f"id: {event_id}\n" if event_id is not None else "") + f"data: {data}\n\n"
