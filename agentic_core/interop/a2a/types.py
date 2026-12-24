"""W3306 (AP-07, P17.7; merged round G26) - A2A 1.0's CORE TYPES, read and written here, bounded.

Written in this package from the published A2A 1.0 shapes (the Owner's decision C17 of 11 Dec, OD-P5 "no": no
official protocol library enters the product's lock; the SDK lives only in its own worker environment as a test
oracle, locks/worker/a2a.txt, installed at the Owner's sitting (1)). Nothing here imports a protocol library, connects,
listens or reaches a model.

THE SHAPES (A2A 1.0, its JSON form): a Message {messageId, role ROLE_USER | ROLE_AGENT, parts, contextId, taskId,
metadata, extensions, referenceTaskIds}; a Part holds EXACTLY ONE of text, raw (base64), url or data, with metadata,
filename and mediaType beside it; a Task {id, contextId, status {state TASK_STATE_*, timestamp, message}, artifacts,
history, metadata}; an Artifact {artifactId, name, description, parts, metadata}; an Agent Card (card.py builds ours;
agent_card() below reads a peer's). The error codes are the specification's (ERRORS).

TWO CHECKS, BOTH ALWAYS. (1) Ours, here: strict sizes, counts and depth (LIMITS), every field's type, ids by
pattern. (2) The vendored schema's (vendored_refusal): the A2A schema the Owner vendors at sitting (1) into
agentic_core/interop/schemas/a2a/<version>/, handed out by versions.schema() only when its sha256 is the register's.
Vendored at the Owner's sitting G (23 Dec 2026, version 1.0.1; read by G93): its inner references are resolved to its
own definitions, and the members the published shapes require are enforced beside it (REQUIRED: the bundle marks none).
Pending, missing or changed, everything that needs it refuses with the register's own sentence: the server then answers
nothing a peer sends (P17.7 ACCEPT 1: every message validated against the vendored schema).

UNKNOWN FIELDS: the specification's rule is that a receiver ignores a field it does not know. Here IGNORED means
DROPPED: an unknown field is never stored, echoed, forwarded or acted on (the normalised value holds the known fields
only). Two cases are REFUSED, not ignored, because ignoring them would change what is meant: a Part with no known
content member or with two (an unknown part kind, never accepted silently), and a role other than the two.

PARSING IS BOUNDED (loads): at most LIMITS["body_bytes"] bytes, nesting at most LIMITS["depth"], at most
LIMITS["members"] members in one object and LIMITS["items"] items in one array, LIMITS["nodes"] values in all, no
duplicate key, no NaN or Infinity, no number literal longer than 40 characters. No eval, no object construction from
the input: the standard JSON reader with these hooks only. A url in a Part, or any URL in a peer's card, is DATA: it is
never fetched (P17.5's S-6)."""
from __future__ import annotations

import base64
import binascii
import functools
import json
import re
import urllib.parse
from typing import Any, Dict, List, Optional, Tuple

PROTOCOL_VERSION = "1.0"
NAMESPACE = "A2A"
ROLES = ("ROLE_USER", "ROLE_AGENT")
STATES = ("TASK_STATE_SUBMITTED", "TASK_STATE_WORKING", "TASK_STATE_INPUT_REQUIRED", "TASK_STATE_AUTH_REQUIRED",
          "TASK_STATE_COMPLETED", "TASK_STATE_FAILED", "TASK_STATE_CANCELED", "TASK_STATE_REJECTED")
TERMINAL = ("TASK_STATE_COMPLETED", "TASK_STATE_FAILED", "TASK_STATE_CANCELED", "TASK_STATE_REJECTED")
PART_CONTENT = ("text", "raw", "url", "data")
LIMITS = {
    "body_bytes": 256 * 1024,      # one request's body (the listener's own cap is larger; this one binds A2A)
    "message_bytes": 128 * 1024,   # one message, as canonical JSON
    "artifact_bytes": 128 * 1024,  # one artifact, as canonical JSON
    "parts": 16,                   # parts in a message or an artifact
    "text": 32 * 1024,             # characters of one text part
    "raw": 64 * 1024,              # bytes of one raw part, decoded
    "data": 32 * 1024,             # one data part, as canonical JSON
    "metadata": 4 * 1024,          # one metadata object, as canonical JSON
    "url": 2048,                   # characters of a url (data, never fetched)
    "depth": 16,                   # nesting of the whole body
    "members": 64,                 # members of one object
    "items": 64,                   # items of one array
    "nodes": 4000,                 # values in the whole body
    "string": 64 * 1024,           # characters of any one string
    "number": 40,                  # characters of one number literal
    "extensions": 8,
    "reference_task_ids": 8,
    "artifacts": 16,
}
ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:\-]{0,127}\Z")
MEDIA_TYPE = re.compile(r"^[a-z0-9][a-z0-9!#$&^_.+\-]{0,62}/[a-z0-9][a-z0-9!#$&^_.+\-]{0,62}\Z")
FILENAME = re.compile(r"^[^\x00-\x1f/\\]{1,255}\Z")

#  the JSON-RPC 2.0 codes and A2A 1.0's own (its section on errors), and this server's refusals
ERRORS = {
    "parse": -32700, "invalid_request": -32600, "method_not_found": -32601, "invalid_params": -32602,
    "internal": -32603,
    "task_not_found": -32001, "task_not_cancelable": -32002, "push_not_supported": -32003,
    "unsupported_operation": -32004, "content_type_not_supported": -32005, "invalid_agent_response": -32006,
    "extended_card_not_configured": -32007, "extension_support_required": -32008, "version_not_supported": -32009,
    #  this server's: the request was read and refused by the one admission order or the dispatcher (the HTTP status
    #  carries 401, 403, 409 or 429); in the implementation-defined range JSON-RPC reserves
    "refused": -32050,
}
UNKNOWN_TASK = "Task not found"


class Invalid(ValueError):
    """A request or value refused: its A2A or JSON-RPC code, an HTTP status, and a fixed text (never the input)."""

    def __init__(self, code: str, text: str, status: int = 400) -> None:
        super().__init__(text)
        self.code = code
        self.text = text
        self.status = status


# ── bounded JSON ────────────────────────────────────────────────────────────────────────────────────────────────────
_STRINGS = re.compile(r'"(?:[^"\\]|\\.)*"', re.S)
#  review 1 of G26: a lone UTF-16 surrogate (JSON's "\ud800" escape read alone) is no character: it cannot be
#  encoded, digested or answered, so a body holding one is not JSON here (before: an unhandled error, a 500)
_SURROGATE = re.compile("[\ud800-\udfff]")
_BRACKETS = re.compile(r"[\[\]{}]")


def _depth(text: str) -> int:
    deepest = depth = 0
    for m in _BRACKETS.finditer(_STRINGS.sub('""', text)):
        depth += 1 if m.group(0) in "[{" else -1
        deepest = max(deepest, depth)
    return deepest


def _no_constant(name: str) -> Any:
    raise Invalid("parse", "not JSON: NaN and Infinity are not JSON numbers")


def _number(kind):
    def read(s: str) -> Any:
        if len(s) > LIMITS["number"]:
            raise Invalid("parse", "a number is too long")
        return kind(s)
    return read


def _pairs(pairs: List[Tuple[str, Any]]) -> Dict[str, Any]:
    if len(pairs) > LIMITS["members"]:
        raise Invalid("invalid_request", "an object has too many members")
    out: Dict[str, Any] = {}
    for k, v in pairs:
        if k in out:
            raise Invalid("parse", "an object names one member twice")
        out[k] = v
    return out


def _walk(v: Any, count: List[int]) -> None:
    count[0] += 1
    if count[0] > LIMITS["nodes"]:
        raise Invalid("invalid_request", "the body holds too many values")
    if isinstance(v, str):
        if len(v) > LIMITS["string"]:
            raise Invalid("invalid_request", "a string is too long")
        if _SURROGATE.search(v):
            raise Invalid("parse", "not JSON: a string holds a lone surrogate")
    elif isinstance(v, list):
        if len(v) > LIMITS["items"]:
            raise Invalid("invalid_request", "an array has too many items")
        for x in v:
            _walk(x, count)
    elif isinstance(v, dict):
        for k, x in v.items():
            if len(k) > 128:
                raise Invalid("invalid_request", "a member's name is too long")
            if _SURROGATE.search(k):
                raise Invalid("parse", "not JSON: a member's name holds a lone surrogate")
            _walk(x, count)


def loads(raw: Any) -> Any:
    """A request body read as JSON, bounded (the module's rules); Invalid otherwise. Never evaluates anything."""
    if not isinstance(raw, (bytes, bytearray)):
        raise Invalid("parse", "not JSON")
    if len(raw) > LIMITS["body_bytes"]:
        raise Invalid("invalid_request", "the body is too large", 413)
    try:
        text = bytes(raw).decode("utf-8")
    except UnicodeDecodeError:
        raise Invalid("parse", "not JSON: the body is not UTF-8") from None
    if _depth(text) > LIMITS["depth"]:
        raise Invalid("invalid_request", "the body is nested too deeply")
    try:
        v = json.loads(text, object_pairs_hook=_pairs, parse_constant=_no_constant, parse_int=_number(int),
                       parse_float=_number(float))
    except Invalid:
        raise
    except (ValueError, RecursionError):
        raise Invalid("parse", "not JSON") from None
    _walk(v, [0])
    return v


def size(v: Any) -> int:
    """The bytes of a value as canonical JSON (RFC 8785, W2111's form)."""
    from agentic_core.ops import approvals
    return len(approvals.canonical(v).encode("utf-8"))


def digest(v: Any) -> str:
    """The sha256 of a value as canonical JSON: the digest a person's approval of a task is bound to."""
    from agentic_core.ops import approvals
    return approvals.digest(v)


# ── field readers ─────────────────────────────────────────────────────────────────────────────────────────────────
def _obj(v: Any, what: str) -> Dict[str, Any]:
    if not isinstance(v, dict):
        raise Invalid("invalid_params", f"{what} is an object")
    return v


def _id(v: Any, what: str) -> str:
    if not isinstance(v, str) or not ID.match(v):
        raise Invalid("invalid_params", f"{what} is an id of 1 to 128 letters, digits, dots, colons, dashes or "
                                        f"underscores")
    return v


def _opt_id(d: Dict[str, Any], key: str, what: str) -> Optional[str]:
    return None if d.get(key) is None else _id(d[key], what)


def _metadata(v: Any, what: str = "metadata") -> Optional[Dict[str, Any]]:
    if v is None:
        return None
    _obj(v, what)
    if size(v) > LIMITS["metadata"]:
        raise Invalid("invalid_params", f"{what} is too large")
    return v


def _text(v: Any, cap: int, what: str) -> str:
    if not isinstance(v, str) or len(v) > cap:
        raise Invalid("invalid_params", f"{what} is a string of at most {cap} characters")
    return v


def part(v: Any) -> Dict[str, Any]:
    """One Part: exactly one content member (text, raw, url or data), else refused (an unknown part kind is never
    accepted silently); its metadata, filename and mediaType beside it; anything else dropped."""
    p = _obj(v, "a part")
    have = [k for k in PART_CONTENT if k in p and p[k] is not None]
    if len(have) != 1:
        raise Invalid("invalid_params", "a part holds exactly one of text, raw, url or data (an unknown part kind is "
                                        "refused)")
    k = have[0]
    out: Dict[str, Any] = {}
    if k == "text":
        out["text"] = _text(p["text"], LIMITS["text"], "a text part")
    elif k == "raw":
        s = _text(p["raw"], (LIMITS["raw"] * 4) // 3 + 4, "a raw part")
        try:
            if len(base64.b64decode(s, validate=True)) > LIMITS["raw"]:
                raise Invalid("invalid_params", "a raw part is too large")
        except (binascii.Error, ValueError):
            raise Invalid("invalid_params", "a raw part is base64") from None
        out["raw"] = s
    elif k == "url":
        u = _text(p["url"], LIMITS["url"], "a url part")
        if any(ord(c) < 0x21 for c in u):
            raise Invalid("invalid_params", "a url part holds no space or control character")
        out["url"] = u                                  # data only: never fetched (P17.5, S-6)
    else:
        if size(p["data"]) > LIMITS["data"]:
            raise Invalid("invalid_params", "a data part is too large")
        out["data"] = p["data"]
    if p.get("mediaType") is not None:
        if not isinstance(p["mediaType"], str) or not MEDIA_TYPE.match(p["mediaType"]):
            raise Invalid("invalid_params", "a part's mediaType is type/subtype")
        out["mediaType"] = p["mediaType"]
    if p.get("filename") is not None:
        if not isinstance(p["filename"], str) or not FILENAME.match(p["filename"]):
            raise Invalid("invalid_params", "a part's filename is a plain name")
        out["filename"] = p["filename"]
    md = _metadata(p.get("metadata"), "a part's metadata")
    if md is not None:
        out["metadata"] = md
    return out


def _parts(v: Any, what: str) -> List[Dict[str, Any]]:
    if not isinstance(v, list) or not 1 <= len(v) <= LIMITS["parts"]:
        raise Invalid("invalid_params", f"{what} has 1 to {LIMITS['parts']} parts")
    return [part(x) for x in v]


def message(v: Any, *, inbound: bool = True) -> Dict[str, Any]:
    """One Message, normalised (known fields only). Inbound, the role is ROLE_USER: a peer never speaks as this
    platform's agent."""
    m = _obj(v, "the message")
    out: Dict[str, Any] = {"messageId": _id(m.get("messageId"), "messageId")}
    #  a message's speaker (A2A's "role" member: the caller or an agent), never an account's role
    speaker = m.get("role")
    if speaker not in ROLES:
        raise Invalid("invalid_params", "a message's role is ROLE_USER or ROLE_AGENT")
    if inbound and speaker != ROLES[0]:
        raise Invalid("invalid_params", "a message sent in is the caller's own (ROLE_USER)")
    out["role"] = speaker
    out["parts"] = _parts(m.get("parts"), "a message")
    for k, what in (("contextId", "contextId"), ("taskId", "taskId")):
        x = _opt_id(m, k, what)
        if x is not None:
            out[k] = x
    md = _metadata(m.get("metadata"))
    if md is not None:
        out["metadata"] = md
    if m.get("extensions") is not None:
        ex = m["extensions"]
        if not isinstance(ex, list) or len(ex) > LIMITS["extensions"]:
            raise Invalid("invalid_params", f"extensions lists at most {LIMITS['extensions']} names")
        out["extensions"] = [_text(x, 256, "an extension's name") for x in ex]
    if m.get("referenceTaskIds") is not None:
        rt = m["referenceTaskIds"]
        if not isinstance(rt, list) or len(rt) > LIMITS["reference_task_ids"]:
            raise Invalid("invalid_params", "referenceTaskIds lists a few task ids")
        out["referenceTaskIds"] = [_id(x, "a referenced task id") for x in rt]
    if size(out) > LIMITS["message_bytes"]:
        raise Invalid("invalid_params", "the message is too large", 413)
    return out


def artifact(v: Any) -> Dict[str, Any]:
    """One Artifact, normalised."""
    a = _obj(v, "an artifact")
    out: Dict[str, Any] = {"artifactId": _id(a.get("artifactId"), "artifactId"), "parts": _parts(a.get("parts"),
                                                                                                "an artifact")}
    for k, cap in (("name", 200), ("description", 2000)):
        if a.get(k) is not None:
            out[k] = _text(a[k], cap, f"an artifact's {k}")
    md = _metadata(a.get("metadata"))
    if md is not None:
        out["metadata"] = md
    if size(out) > LIMITS["artifact_bytes"]:
        raise Invalid("invalid_params", "the artifact is too large", 413)
    return out


def _int(v: Any, lo: int, hi: int, what: str) -> int:
    if isinstance(v, bool) or not isinstance(v, int) or not lo <= v <= hi:
        raise Invalid("invalid_params", f"{what} is a whole number from {lo} to {hi}")
    return v


def send_params(v: Any) -> Dict[str, Any]:
    """SendMessageRequest's params: {message, configuration, metadata}. A push configuration is refused (push is
    AP-10's, merged round G32): never stored, never called."""
    p = _obj(v, "params")
    out: Dict[str, Any] = {"message": message(p.get("message"))}
    c = p.get("configuration")
    if c is not None:
        _obj(c, "configuration")
        if c.get("pushNotificationConfig") is not None or c.get("taskPushNotificationConfig") is not None:
            raise Invalid("push_not_supported", "push notifications are not served", 400)
        conf: Dict[str, Any] = {}
        if c.get("acceptedOutputModes") is not None:
            am = c["acceptedOutputModes"]
            if not isinstance(am, list) or len(am) > 16 or not all(isinstance(x, str) and MEDIA_TYPE.match(x)
                                                                    for x in am):
                raise Invalid("invalid_params", "acceptedOutputModes lists media types")
            conf["acceptedOutputModes"] = am
        if c.get("historyLength") is not None:
            conf["historyLength"] = _int(c["historyLength"], 0, 100, "historyLength")
        for b in ("blocking", "returnImmediately"):
            if c.get(b) is not None:
                if not isinstance(c[b], bool):
                    raise Invalid("invalid_params", f"{b} is true or false")
                conf[b] = c[b]
        out["configuration"] = conf
    md = _metadata(p.get("metadata"))
    if md is not None:
        out["metadata"] = md
    return out


def task_params(v: Any) -> Dict[str, Any]:
    """GetTaskRequest's and CancelTaskRequest's params: {id, historyLength, metadata}. An id of any other shape is
    simply not a task here (the unknown-task answer), never an error that tells it apart."""
    p = _obj(v, "params")
    tid = p.get("id")
    if not isinstance(tid, str) or not 1 <= len(tid) <= 128:
        raise Invalid("invalid_params", "id is a task's id")
    out: Dict[str, Any] = {"id": tid}
    if p.get("historyLength") is not None:
        out["historyLength"] = _int(p["historyLength"], 0, 100, "historyLength")
    md = _metadata(p.get("metadata"))
    if md is not None:
        out["metadata"] = md
    return out


def push_params(v: Any) -> Dict[str, Any]:
    """G32 (W3309, P17.10) - CreateTaskPushNotificationConfig's params, read as {taskId, url}: the
    vendored 1.0 schema's flat TaskPushNotificationConfig (G93, FU-2852; G32 had read the 0.3 form, the url nested under
    pushNotificationConfig, which is refused now). The URL is DATA here: push.configure() accepts only the peer row's own loopback endpoint. A token or authentication the caller
    offers is dropped: the key is made here, never the caller's."""
    p = _obj(v, "params")
    out: Dict[str, Any] = {"taskId": _id(p.get("taskId"), "taskId")}
    u = _text(p.get("url"), LIMITS["url"], "a push receiver's url")
    if any(ord(ch) < 0x21 for ch in u):
        raise Invalid("invalid_params", "a url holds no space or control character")
    out["url"] = u
    return out


def list_params(v: Any) -> Dict[str, Any]:
    """ListTasksRequest's params: {contextId, status, pageSize (1 to 50), pageToken}."""
    p = _obj(v if v is not None else {}, "params")
    out: Dict[str, Any] = {"pageSize": 50 if p.get("pageSize") is None else _int(p["pageSize"], 1, 50, "pageSize")}
    if p.get("contextId") is not None:
        out["contextId"] = _id(p["contextId"], "contextId")
    if p.get("status") is not None:
        if p["status"] not in STATES:
            raise Invalid("invalid_params", "status is a task state")
        out["status"] = p["status"]
    if p.get("pageToken") not in (None, ""):
        t = p["pageToken"]
        if not isinstance(t, str) or not re.match(r"^[0-9]{1,6}\Z", t):
            raise Invalid("invalid_params", "pageToken is the token a listing gave")
        out["pageToken"] = t
    return out


def agent_card(v: Any) -> Dict[str, Any]:
    """A PEER'S Agent Card read (P17.6: its text is peer_material, fenced, never trusted). Its URLs are DATA: kept
    as text, never fetched, and never the endpoint (the peer row's is). Known fields only; sizes bounded."""
    c = _obj(v, "an agent card")
    out: Dict[str, Any] = {"name": _text(c.get("name"), 200, "a card's name")}
    for k, cap in (("description", 4000), ("version", 64), ("protocolVersion", 32)):
        if c.get(k) is not None:
            out[k] = _text(c[k], cap, f"a card's {k}")
    if c.get("supportedInterfaces") is not None:
        si = c["supportedInterfaces"]
        if not isinstance(si, list) or len(si) > 8:
            raise Invalid("invalid_params", "a card lists a few interfaces")
        out["supportedInterfaces"] = [{"url_as_data": _text(_obj(i, "an interface").get("url"), LIMITS["url"],
                                                            "an interface's url"),
                                       "protocolBinding": _text(i.get("protocolBinding"), 32, "a binding")}
                                      for i in si]
    if c.get("skills") is not None:
        sk = c["skills"]
        if not isinstance(sk, list) or len(sk) > 32:
            raise Invalid("invalid_params", "a card lists at most 32 skills")
        out["skills"] = [{"id": _text(_obj(s, "a skill").get("id"), 128, "a skill's id"),
                          "name": _text(s.get("name"), 200, "a skill's name")} for s in sk]
    if c.get("signatures") is not None:
        sg = c["signatures"]
        if not isinstance(sg, list) or len(sg) > 4:
            raise Invalid("invalid_params", "a card carries a few signatures")
        out["signatures"] = [{"protected": _text(_obj(s, "a signature").get("protected"), 2048, "a protected header"),
                              "signature": _text(s.get("signature"), 512, "a signature")} for s in sg]
    return out


# ── the vendored schema's check ───────────────────────────────────────────────────────────────────────────────────
DEFS = ("Message", "Part", "Task", "Artifact", "AgentCard", "SendMessageRequest",
        #  G32 (W3309): a stream's update events and a push configuration
        "TaskStatusUpdateEvent", "TaskArtifactUpdateEvent", "TaskPushNotificationConfig")


#  G93 (W3425): the name the published 1.0 bundle gives a definition, where it is not ours (its titles have spaces)
TITLES = {"AgentCard": "Agent Card", "SendMessageRequest": "Send Message Request",
          "TaskStatusUpdateEvent": "Task Status Update Event",
          "TaskArtifactUpdateEvent": "Task Artifact Update Event",
          "TaskPushNotificationConfig": "Task Push Notification Config", "TaskStatus": "Task Status"}
#  the bundle's inner references name files (lf.a2a.v1.Part.jsonschema.json) that are its own definitions: each
#  definition is registered under its file's name, and nothing is ever fetched
_GOOGLE = ("Struct", "Timestamp", "Value")
_FILE_REF = "{package}.{name}.jsonschema.json"

#  THE REQUIRED FIELDS of the published A2A 1.0 shapes. The bundle marks none (it is generated from the proto, where an
#  absent field reads as its default), so {} would read as a Message: these are enforced here, beside the schema.
#  {definition: (its required members, {member: the definition it holds, or a list of them})}
REQUIRED: Dict[str, Tuple[Tuple[str, ...], Dict[str, str]]] = {
    "Message": (("messageId", "role", "parts"), {"parts": "Part"}),
    "Part": ((), {}),                                       # exactly one content member: _shape_problem
    "Artifact": (("artifactId", "parts"), {"parts": "Part"}),
    "TaskStatus": (("state",), {"message": "Message"}),
    "Task": (("id", "status"), {"status": "TaskStatus", "artifacts": "Artifact", "history": "Message"}),
    "AgentCard": (("name", "description", "supportedInterfaces", "version", "capabilities", "defaultInputModes",
                   "defaultOutputModes", "skills"), {}),
    "SendMessageRequest": (("message",), {"message": "Message"}),
    "TaskStatusUpdateEvent": (("taskId", "contextId", "status"), {"status": "TaskStatus"}),
    "TaskArtifactUpdateEvent": (("taskId", "contextId", "artifact"), {"artifact": "Artifact"}),
    "TaskPushNotificationConfig": (("url",), {}),
}
#  a required member that may be an empty list or object: a card with no skill, or with no capability on
MAY_BE_EMPTY = ("skills", "capabilities")
UNREADABLE = "refused: the vendored A2A schema could not be read"
UNRESOLVED = "refused: the vendored A2A schema names a definition it does not hold"


def _shape_problem(defname: str, v: Any, at: Tuple[Any, ...] = ()) -> Optional[Tuple[Any, ...]]:
    """Where `v` lacks what the published 1.0 `defname` requires (a path), or None. A value of another type is the
    schema's to refuse, and is refused here too: nothing that is not an object holds a required member."""
    if not isinstance(v, dict):
        return at
    needs, holds = REQUIRED[defname]
    for k in needs:
        x = v.get(k)
        if x is None or (x in ("", [], {}) and k not in MAY_BE_EMPTY):
            return at + (k,)
    if defname == "Part" and sum(1 for k in PART_CONTENT if k in v and (k == "data" or v[k] is not None)) != 1:
        return at
    if defname == "Message" and v["role"] not in ROLES:     # the bundle also takes ROLE_UNSPECIFIED and any number
        return at + ("role",)
    if defname == "TaskStatus" and v["state"] not in STATES:
        return at + ("state",)
    for k, inner in holds.items():
        x = v.get(k)
        if x is None:
            continue
        for i, one in enumerate(x) if isinstance(x, list) else ((None, x),):
            bad = _shape_problem(inner, one, at + ((k,) if i is None else (k, i)))
            if bad is not None:
                return bad
    return None


def _file_refs(v: Any) -> List[str]:
    """Every $ref in a schema that is not a pointer inside it."""
    if isinstance(v, dict):
        own = [v["$ref"]] if isinstance(v.get("$ref"), str) and not v["$ref"].startswith("#") else []
        return own + [r for x in v.values() for r in _file_refs(x)]
    return [r for x in v for r in _file_refs(x)] if isinstance(v, list) else []


@functools.lru_cache(maxsize=4)
def _bundle(raw: bytes) -> Tuple[Dict[str, Any], str, Any]:
    """(the schema, its definitions' key, a registry of its definitions under their file names), read from the vendored
    bytes and nothing else. ValueError(a fixed sentence) for bytes that are no bundle, or one whose references do not
    all resolve inside it. The registry holds no retriever: an unknown reference is an error, never a fetch."""
    import referencing
    from referencing.jsonschema import DRAFT202012
    try:
        sch = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        raise ValueError(UNREADABLE) from None
    if not isinstance(sch, dict):
        raise ValueError(UNREADABLE)
    key = "$defs" if isinstance(sch.get("$defs"), dict) else "definitions"
    defs = sch.get(key)
    if not isinstance(defs, dict):
        raise ValueError(UNREADABLE)
    files: Dict[str, Any] = {}
    for name, d in defs.items():
        joined = name.replace(" ", "")
        uri = _FILE_REF.format(package="google.protobuf" if joined in _GOOGLE else "lf.a2a.v1", name=joined)
        if uri in files:
            raise ValueError("refused: the vendored A2A schema names one definition twice")
        files[uri] = referencing.Resource.from_contents(d, default_specification=DRAFT202012)
    if any(r not in files for r in _file_refs(defs)):
        raise ValueError(UNRESOLVED)
    return sch, key, referencing.Registry().with_resources(files.items())


def vendored_refusal(defname: str, v: Any, root: Any = None) -> Optional[str]:
    """None when the vendored A2A schema holds `v` to be a `defname` AND `v` has the members the published 1.0 shape
    requires (REQUIRED: the bundle marks none); else a fixed sentence. A schema still pending, missing or of another
    sha256 refuses with the register's own sentence, and one with a reference that does not resolve inside the vendored
    file refuses too (G93): nothing is accepted on a schema not read whole, nothing is fetched, and no error of the
    schema's escapes. The sentence never quotes the input."""
    from agentic_core.interop import versions
    try:
        path = versions.schema(NAMESPACE, root)
    except versions.Refused as r:
        return str(r)
    import jsonschema
    import referencing.exceptions
    try:
        sch, key, registry = _bundle(path.read_bytes())
    except OSError:
        return UNREADABLE
    except ValueError as e:
        return str(e)
    defs = sch[key]
    name = TITLES.get(defname, defname)
    name = name if name in defs else defname
    if defname not in REQUIRED or name not in defs:
        return f"refused: the vendored A2A schema names no {defname}"
    sub = {key: defs, "$ref": f"#/{key}/{urllib.parse.quote(name)}"}
    if "$schema" in sch:
        sub["$schema"] = sch["$schema"]
    try:
        cls = jsonschema.validators.validator_for(sub)
        errs = sorted(cls(sub, registry=registry).iter_errors(v), key=lambda e: [str(x) for x in e.absolute_path])
    except referencing.exceptions.Unresolvable:
        return UNRESOLVED
    except (jsonschema.exceptions.SchemaError, jsonschema.exceptions.UnknownType, re.error):
        return "refused: the vendored A2A schema is not a schema"
    at = tuple(errs[0].absolute_path) if errs else _shape_problem(defname, v)
    if at is not None:
        where = "/".join(str(x) for x in list(at)[:6] if isinstance(x, (int,)) or
                         (isinstance(x, str) and ID.match(x)))
        return f"refused: not a {defname} by the vendored A2A schema (at /{where})"
    return None
