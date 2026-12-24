"""W3308 (AP-09, P17.9; merged round G32) - THE A2A CLIENT, OFF: to admitted peers only, through the one sender.

THE SWITCH: A2A_OUTBOUND, exactly "true" (a protected setting, among contain.SWITCHES, off; the Owner's, P17.38).
Beside it the one outbound switch PEER_OUTBOUND (G19) must be exactly "true" too: the one admission order reads it.

send(peer_id, operation, body, *, delegation_id, data_class, client_key) sends ONE A2A request, refused unless, in
this order, each before anything is resolved or sent (P17.9 ACCEPT 2: "refused before DNS"):
  1. the data class is declared and is one this platform names, and it is NOT barred from leaving (ai/data_class.
     preflight: religious content, care, children's education, legal matters, peer material and the rest are never
     sent, whatever is switched: ACCEPT 1);
  2. A2A_OUTBOUND is exactly "true";
  3. the body is the request it says it is: a JSON-RPC 2.0 request naming the operation's A2A 1.0 method, a message
     declaring the same data class in its metadata (ws_data_class: "every message declares a data class") and never
     carrying peer material (the fence's mark);
  4. the peer is on the Owner's list and OPERATIONAL (a person's approval scoped to A2A and the operation, the switch,
     its PERMITTED_USE row admitted, its health answered: peers.state_of);
  5. admit() passes: THE ONE ADMISSION ORDER (G19), outbound, with a person's delegation bound to the sha256 of the
     exact body (decision C6: each act a person's, once).
Then the body leaves through G19's PeerSender ONLY (science/egress.py: the admission revalidated, a path on the peer
row's own endpoint, the DNS name resolved once and pinned, 4 MB and 30 s caps), and only those bytes.

REDIRECTS (FU-2842): EVERY redirect is refused, on the row or off it: PeerSender never follows a 3xx answer and
records the peer's failure. This client keeps that rule and does not follow even a redirect to the row's own scheme,
host and port (docs/PROTOCOL_REGISTER.json's A2A row says so).

THE ANSWER IS PEER MATERIAL (P17.9 ACCEPT 3): read bounded (types.loads; a stream by stream.parse), kept on the peer's
row as peer_material (peers.record_metadata, source "answer", the last ten, capped), and handed back fenced and
labelled: "instruction": False. Nothing here reads an answer as a decision: nothing files, decides or claims an
approval, writes a memory, starts a job or reaches a model from what a peer said (an AST guard holds that this
module, stream.py and push.py import none of those), and a peer's task state (input-required among them) is a fact
about the peer's task, never a question put to anyone here.

SIGNING (G94, W3311, FU-2876): this client signs nothing itself. A request to a MESH peer (another of the Owner's
instances) is signed by the one sender, over the admitted bytes, with the instance's key and the pre-shared key
(interop/mesh_private.py, P17.12), or refused; one to any other peer leaves unsigned, as before.

Nothing here listens, approves, pays, publishes or reaches a model; with the switches off nothing leaves."""
from __future__ import annotations

import hashlib
import os
import secrets
from typing import Any, Dict, List, Optional

from agentic_core.interop.a2a import types as T

SWITCH = "A2A_OUTBOUND"
PROTOCOL = "A2A"
#  this platform's operation names -> A2A 1.0's JSON-RPC method names (the server's jsonrpc.WIRE, read the other way)
METHODS = {"message/send": "SendMessage", "message/stream": "SendStreamingMessage", "tasks/get": "GetTask",
           "tasks/list": "ListTasks", "tasks/cancel": "CancelTask", "tasks/resubscribe": "SubscribeToTask",
           "push/set": "CreateTaskPushNotificationConfig"}
STREAMING = ("message/stream", "tasks/resubscribe")
CLASS_KEY = "ws_data_class"
TRACE_KEY = "ws_trace"
DEFAULT_PATH = "/"
REDIRECTS = "refused: every redirect from a peer is refused (on the row or off it); none is followed"
OFF = f"refused: the A2A client is off ({SWITCH} is not \"true\"; the Owner sets it); nothing was resolved or sent"


def _no(step: str, said: str, **more: Any) -> Dict[str, Any]:
    return {"ok": False, "kind": "refused", "step": step, "said": said, "data_class": None, "instruction": False,
            **more}


def class_refusal(data_class: Any, peer_id: Any = None) -> Optional[str]:
    """Why a message of this data class may never be sent to a peer (None: it may, if everything else holds)."""
    from agentic_core.ai import data_class as dc
    if not isinstance(data_class, str) or data_class not in dc.CLASSES:
        return "refused: every message declares a data class this platform names"
    pf = dc.preflight(f"peer:{peer_id}", data_class)
    if not pf.get("send"):
        return pf.get("why") or "refused: that data class is not sent"
    return None


def message(parts: List[Dict[str, Any]], *, data_class: str, context_id: Optional[str] = None,
            task_id: Optional[str] = None, message_id: Optional[str] = None) -> Dict[str, Any]:
    """An outgoing Message: this platform speaks as ROLE_USER to a peer's agent; its metadata declares its data class
    and carries ws_trace {origin: this instance's origin id, hops: 1} (the server's cycle check, S-1)."""
    from agentic_core.interop.a2a import tasks as TK
    m: Dict[str, Any] = {"messageId": message_id or ("msg-" + secrets.token_hex(16)), "role": T.ROLES[0],
                         "parts": parts,
                         "metadata": {CLASS_KEY: data_class, TRACE_KEY: {"origin": TK.origin_id(), "hops": 1}}}
    if context_id:
        m["contextId"] = context_id
    if task_id:
        m["taskId"] = task_id
    return T.message(m, inbound=False)


def body(operation: str, params: Dict[str, Any], rpc_id: Any = None) -> bytes:
    """The exact bytes of one JSON-RPC request (canonical JSON): what a person's delegation is bound to."""
    from agentic_core.ops import approvals
    if operation not in METHODS:
        raise T.Invalid("method_not_found", "not an operation this client sends")
    env = {"jsonrpc": "2.0", "id": rpc_id if rpc_id is not None else 1, "method": METHODS[operation],
           "params": params}
    return approvals.canonical(env).encode("utf-8")


def digest(raw: bytes) -> str:
    """The sha256 of the exact bytes (the delegation's and the admission's payload digest)."""
    return hashlib.sha256(bytes(raw)).hexdigest()


def _body_refusal(operation: str, raw: Any, data_class: str) -> Optional[str]:
    from agentic_core.ai import data_class as dc
    if not isinstance(raw, (bytes, bytearray)):
        return "refused: the client sends exact bytes"
    try:
        env = T.loads(bytes(raw))
    except T.Invalid:
        return "refused: the body is not a request this client reads"
    if not isinstance(env, dict) or env.get("jsonrpc") != "2.0" or env.get("method") != METHODS.get(operation):
        return "refused: the body is not a JSON-RPC request for that operation"
    if dc.peer_material_refusal(bytes(raw).decode("utf-8", "replace")):
        return "refused: peer material is never sent onward"
    if operation in ("message/send", "message/stream"):
        try:
            msg = T.message((env.get("params") or {}).get("message"), inbound=False)
        except T.Invalid:
            return "refused: the body's message is not a Message"
        if (msg.get("metadata") or {}).get(CLASS_KEY) != data_class:
            return "refused: every message declares its data class (ws_data_class), the one the send declares"
    return None


def send(peer_id: Any, operation: str, raw: Any, *, delegation_id: Any, data_class: Any, client_key: Any,
         sender: Any = None, path: str = DEFAULT_PATH, entity: Any = None,
         last_event_id: Optional[int] = None) -> Dict[str, Any]:
    """One A2A request to a peer (see the module's order). The answer is peer_material, fenced; never an instruction."""
    from agentic_core.interop import admit as AD, peers
    from agentic_core.science import egress
    why = class_refusal(data_class, peer_id)                                         # 1: whatever is switched
    if why:
        return _no("data_class", why)
    if os.environ.get(SWITCH) != "true":                                             # 2
        return _no("switch", OFF)
    if operation not in METHODS:
        return _no("operation", "refused: not an operation this client sends")
    why = _body_refusal(operation, raw, data_class)                                   # 3
    if why:
        return _no("body", why)
    rec = peers.peer(peer_id)                                                         # 4
    if rec is None:
        return _no("peer", "refused: no current peer by that id on the Owner's list")
    st = peers.state_of(rec)
    if st != "operational":
        return _no("peer", f"refused: the peer is {st}, not operational (approved by a person, its use admitted, "
                           f"its health answered); nothing was resolved or sent")
    adm = AD.admit({"protocol": PROTOCOL, "operation": operation, "ingress": "outbound", "peer_id": peer_id,
                    "delegation_id": delegation_id, "data_class": data_class, "payload_digest": digest(bytes(raw)),
                    "client_key": client_key, "entity": entity, "cost": {"budget_pence": 0, "work_units": 1}})
    if isinstance(adm, AD.Refused):                                                    # 5
        return _no(adm.step, f"refused at {adm.step}: {adm.why}")
    snd = sender if sender is not None else egress.PeerSender()
    if not isinstance(snd, egress.PeerSender):
        return _no("sender", "refused: a request leaves only through the one peer sender")
    headers = {"A2A-Version": T.PROTOCOL_VERSION, "Content-Type": "application/json",
               "Accept": "text/event-stream" if operation in STREAMING else "application/json"}
    if last_event_id is not None:
        if isinstance(last_event_id, bool) or not isinstance(last_event_id, int) or last_event_id < 0:
            return _no("body", "refused: Last-Event-ID is a whole number")
        headers["Last-Event-ID"] = str(last_event_id)
    out = snd.send(adm, "POST", path, bytes(raw), headers)
    if out.get("status") is not None and 300 <= int(out["status"]) < 400:
        return _no("redirect", REDIRECTS, status=out["status"])
    if not out.get("ok"):
        return {"ok": False, "kind": out.get("kind"), "step": "sent", "said": out.get("said"),
                "status": out.get("status"), "data_class": "peer_material" if out.get("peer_material") else None,
                "instruction": False}
    return answer(peer_id, operation, out)


def answer(peer_id: Any, operation: str, out: Dict[str, Any]) -> Dict[str, Any]:
    """A peer's answer as this platform holds it: peer_material, kept on the peer's row, fenced, read bounded. Its
    content is returned under "peer_material" (data about the peer's side), never as anything to act on."""
    from agentic_core.ai import data_class as dc
    from agentic_core.interop import peers
    from agentic_core.interop.a2a import stream as ST
    raw = bytes(out.get("peer_material") or b"")
    text = raw.decode("utf-8", "replace")
    try:
        peers.record_metadata(peer_id, "answer", text)
    except Exception:                                   # noqa: BLE001 - a peer gone since: the answer is still fenced
        pass
    res: Dict[str, Any] = {"ok": True, "kind": "answered", "status": out.get("status"), "data_class": "peer_material",
                           "instruction": False, "fenced": dc.peer_fenced(text), "bytes": len(raw)}
    try:
        if operation in STREAMING:
            events, cut = ST.parse(raw)
            res["peer_material"] = {"events": events, "cut": cut, "resume_from": ST.resume_from(events)}
        else:
            res["peer_material"] = {"answer": T.loads(raw)}
    except T.Invalid as e:
        res.update(ok=False, kind="refused", said=f"refused: the peer's answer is not read ({e.text})")
        res.pop("peer_material", None)
    return res


def keep_push_key(peer_id: Any, task_id: Any, answered: Dict[str, Any]) -> Dict[str, Any]:
    """After a peer answered this client's push/set: the configuration's id and key kept (sealed) so the receiver can
    verify that peer's pushes (push.remember). Only those two values are read from the answer, as data."""
    from agentic_core.interop.a2a import push as PU
    a = ((answered.get("peer_material") or {}).get("answer") or {}) if answered.get("ok") else {}
    conf = ((a.get("result") or {}).get("pushNotificationConfig") or {}) if isinstance(a, dict) else {}
    auth = conf.get("authentication") if isinstance(conf, dict) else None
    if not isinstance(auth, dict) or auth.get("scheme") != PU.SCHEME:
        raise PU.Refused(400, "invalid_params", "the peer's answer names no push configuration this platform reads")
    return PU.remember(str(peer_id), str(task_id), conf.get("id"), auth.get("credentials"))
