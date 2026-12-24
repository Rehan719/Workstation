"""W3323 (AP-24, P17.23; merged round G34) - THE ACP AGENT'S METHODS: a thin face over MCP-A03's registry and scopes.

THE PROTOCOL: Agent Client Protocol version 1 (docs/PROTOCOL_REGISTER.json row ACP_CLIENT: version 1 only; version 2
is unstable upstream and refused), JSON-RPC 2.0 frames over stdio, read and written by the stdio protocol core
(agentic_core/mcp/wire.py: every read bounded, one request at a time, an error carrying only its id and fixed words).
Written in the platform: no protocol library is imported (decision C17).

THE METHODS, in order:
  initialize        protocolVersion 1 (any other is refused); agentInfo names the slot (SLOT_LABEL), never a model;
                    authMethods names one method, the peer signature (AUTH_METHOD). Capabilities: no session loading,
                    no image, audio or embedded context, no MCP servers of the editor's.
  authenticate      the editor's PEER SIGNATURE: an Ed25519 signature by a current key of a current caller on the
                    Owner's one list (agentic_core/interop/peers.py), listed for ACP_CLIENT, over the signature base
                    signature_base() writes (this protocol, this method, the grant served, created, nonce, key id).
                    Within SKEW_SECONDS; each nonce once (the caller's nonce store, failing closed); 60 a minute a
                    caller. STDIO DOES NOT EXEMPT IT, AND IT NEVER READS AUTH_ENABLED: an editor is authenticated the
                    same with sign-in off and on. No token is issued: the session holds the caller's id, nothing more.
  (any other method before a good authenticate is refused with AUTH_REQUIRED, and runs nothing)
  session/new       the editor's MCP servers are refused (an empty list only: the agent connects to nothing); the
                    working folder is never read. Answers a session id and, as a session/update, the commands.
  session/prompt    the prompt's text is one COMMAND, each resolved to MCP-A03's surface (agentic_core/mcp/server.py
                    PlatformSurface, the grant's own scope: NO SECOND REGISTRY):
                      /resources        the surface's resources            (acp.read)
                      /tools            the surface's tools                (acp.read)
                      /read <uri>       the surface's read of one resource (acp.read)
                      /<tool> <json>    one of the surface's tools - MCP-A03's compositions_propose, which saves and
                                        runs nothing: a proposal, inert until a person acts on it (acp.propose)
                    Anything else answers NOT_A_COMMAND: no model is asked (the native slot is not wired in this
                    round). Each command is admitted through the one order (admit.admit, STDIO_FACE: the HEAD, the
                    ACP_AGENT switch, the peer, its trust scoped by a person to ACP_CLIENT and the operation, the
                    entity, peer_material) and runs in an @admitted handler (rpc_read, rpc_propose), revalidated as it
                    runs. The answer is sent as one session/update (agent_message_chunk), then end_turn.
  A BARRED CLASS IS NEVER ANSWERED: an answer goes to the editor only when its class is one of ANSWER_CLASSES (the two
  metadata classes an MCP host carries) and ai/data_class.preflight lets it out; anything else, and anything the
  surface's screen withholds, is answered WITHHELD.
NEVER SERVED: session/load, session/set_mode, any fs/ or terminal/ method, any write, shell, commerce or approval.

G73 (FU-2872, P17.37) - EVERY FRAME AGAINST THE VENDORED SCHEMA. The ACP version 1 schema vendored at the Owner's
Sitting 1 (docs/PROTOCOL_REGISTER.json ACP_CLIENT schema_files; read through interop/versions.py, its sha256 checked)
holds every frame of the face: a request's params against its definition (REQUEST_DEFS; one that does not hold is
answered invalid_params and runs nothing), every result (RESULT_DEFS) and every notification (NOTE_DEFS) before it is
written (one that does not hold is never sent: a result becomes the fixed internal error, a notification is dropped).
A schema missing, unread or of another sha256 refuses every frame (schema_refusal names why): nothing is answered on a
schema not read. THE MODEL: none is asked here. Any model use by this face is through the native slot only (the slot
SLOT_LABEL names; W2909, not built): the package imports no gateway, provider or local-model client (a guard holds it),
and the start turns the local model off in its process."""
from __future__ import annotations

import asyncio
import base64
import hashlib
import json
import re
import secrets
import time
from typing import Any, Callable, Dict, List, Optional

from agentic_core.interop.admit import admitted
from agentic_core.mcp import wire

PROTOCOL = "ACP_CLIENT"
PROTOCOL_VERSION = 1
AUTH_METHOD = "peer-signature"
SLOT_LABEL = "Workstation (the native slot; no model is asked by this face)"
SKEW_SECONDS = 120
MAX_PROMPT_CHARS = 4096
ANSWER_CLASSES = ("platform_metadata", "entity_metadata")
AUTH_REQUIRED = {"code": -32000, "message": "Authentication required"}
NOT_A_COMMAND = ("not a command this agent serves: /resources, /tools, /read <uri>, or one of the listed tools with "
                 "its arguments as JSON. No model is asked.")
WITHHELD = ("withheld: this answer held material the platform keeps, or a class an editor is never given, so none of "
            "it is given")
REFUSED = "refused: the one admission order did not admit this command"
META = ("workstation/keyId", "workstation/created", "workstation/nonce", "workstation/signature")
_KEY_ID = re.compile(r"^key-[0-9a-f]{16}\Z")
_NONCE = re.compile(r"^[A-Za-z0-9_\-]{16,64}\Z")
_SESSION = re.compile(r"^acp-[0-9a-f]{32}\Z")
#  the read commands, each resolved to the surface's own method (the tools are the surface's own list)
READS = ("resources", "tools", "read")


# ── the peer signature over stdio ─────────────────────────────────────────────────────────────────────────────────
def signature_params(created: int, nonce: str, key_id: str) -> str:
    return f'("@protocol" "@method" "@grant");created={created};nonce="{nonce}";keyid="{key_id}";alg="ed25519"'


def signature_base(grant_id: str, params: str) -> bytes:
    return "\n".join([f'"@protocol": {PROTOCOL}', '"@method": authenticate', f'"@grant": {grant_id}',
                      f'"@signature-params": {params}']).encode("utf-8")


def sign_authenticate(private_pem: str, key_id: str, grant_id: str, created: Optional[int] = None,
                      nonce: Optional[str] = None) -> Dict[str, Any]:
    """The editor's side: authenticate's params (tests and the Owner's own editor setup only; nothing in the product
    calls it)."""
    from cryptography.hazmat.primitives import serialization
    key = serialization.load_pem_private_key(private_pem.encode("ascii"), password=None)
    created = int(time.time()) if created is None else int(created)
    nonce = nonce or secrets.token_urlsafe(18)
    sig = key.sign(signature_base(grant_id, signature_params(created, nonce, key_id)))  # type: ignore[union-attr]
    return {"methodId": AUTH_METHOD, "_meta": {META[0]: key_id, META[1]: created, META[2]: nonce,
                                               META[3]: base64.b64encode(sig).decode("ascii")}}


def verify_authenticate(params: Any, grant_id: str, now: Optional[float] = None) -> Optional[Dict[str, Any]]:
    """The caller ({peer_id, key_id}) whose signature this is, or None. Never reads AUTH_ENABLED or any switch."""
    import datetime
    from cryptography.exceptions import InvalidSignature
    from cryptography.hazmat.primitives.asymmetric import ed25519
    from agentic_core.interop import peer_auth, peers
    now = time.time() if now is None else float(now)
    if not isinstance(params, dict) or params.get("methodId") != AUTH_METHOD or not isinstance(params.get("_meta"),
                                                                                              dict):
        return None
    m = params["_meta"]
    key_id, created, nonce, sig = (m.get(k) for k in META)
    if not (isinstance(key_id, str) and _KEY_ID.match(key_id) and isinstance(created, int)
            and not isinstance(created, bool) and isinstance(nonce, str) and _NONCE.match(nonce)
            and isinstance(sig, str) and len(sig) <= 200):
        return None
    if abs(now - created) > SKEW_SECONDS:
        return None
    found = peers.key_lookup(key_id, datetime.datetime.fromtimestamp(int(now), datetime.timezone.utc))
    if found is None:
        return None
    rec, raw = found
    if not peers.listener_caller(rec) or PROTOCOL not in (rec.get("protocols") or []):
        return None
    try:
        ed25519.Ed25519PublicKey.from_public_bytes(raw).verify(
            base64.b64decode(sig, validate=True), signature_base(grant_id, signature_params(created, nonce, key_id)))
    except (InvalidSignature, ValueError):
        return None
    if not peer_auth._rate_ok(rec["id"], now):
        return None
    try:
        peer_auth._take_nonce(rec["id"], nonce, now)
    except peer_auth.PeerRefused:
        return None
    return {"peer_id": rec["id"], "key_id": key_id}


# ── G73 (FU-2872): every frame against the vendored ACP version 1 schema ─────────────────────────────────────────
REQUEST_DEFS = {"initialize": "InitializeRequest", "authenticate": "AuthenticateRequest",
                "session/new": "NewSessionRequest", "session/prompt": "PromptRequest"}
RESULT_DEFS = {"initialize": "InitializeResponse", "authenticate": "AuthenticateResponse",
               "session/new": "NewSessionResponse", "session/prompt": "PromptResponse"}
NOTE_DEFS = {"session/update": "SessionNotification"}


_COMPOSE = ("allOf", "anyOf", "oneOf")


def _strict(defs: Dict[str, Any]) -> Dict[str, Any]:
    """G77 (FU-3001): THE CHECKER'S STRICTNESS, the vendored file untouched. The vendored ACP version 1 schema names
    each object's fields but leaves the rest open, so a peer's extra fields passed the check unread. ACP's own rule is
    that extra data rides in _meta (named on every object) and nothing else is added at a type's root, so here, in a
    copy, every object that names its fields and says nothing of the rest is closed (draft 2020-12's
    unevaluatedProperties: false, which counts fields its allOf, anyOf and oneOf name). A branch of a composition whose
    parent names fields of its own is left as vendored (closing it would refuse its parent's fields), as is any object
    the schema itself leaves open (additionalProperties said)."""
    import copy
    defs = copy.deepcopy(defs)
    branch_refs: set = set()
    branch_ids: set = set()

    def scan(n: Any) -> None:
        if isinstance(n, dict):
            if "properties" in n:
                for k in _COMPOSE:
                    for b in n.get(k) or []:
                        if isinstance(b, dict):
                            branch_ids.add(id(b))
                            ref = b.get("$ref")
                            if isinstance(ref, str) and ref.startswith("#/$defs/"):
                                branch_refs.add(ref[len("#/$defs/"):])
            for x in n.values():
                scan(x)
        elif isinstance(n, list):
            for x in n:
                scan(x)
    scan(defs)

    def close(n: Any, name: Optional[str] = None) -> None:
        if isinstance(n, dict):
            t = n.get("type")
            obj = t == "object" or (isinstance(t, list) and "object" in t)
            if (obj and "properties" in n and "additionalProperties" not in n and "unevaluatedProperties" not in n
                    and id(n) not in branch_ids and (name is None or name not in branch_refs)):
                n["unevaluatedProperties"] = False
            for x in n.values():
                close(x)
        elif isinstance(n, list):
            for x in n:
                close(x)
    for k, v in defs.items():
        close(v, k)
    return defs


def schema_refusal(defname: str, v: Any, strict: bool = False) -> Optional[str]:
    """None when the vendored ACP version 1 schema holds `v` to be a `defname`; else a fixed sentence (never quoting
    the input). A schema not vendored, unread or of another sha256 refuses. G77 (FU-3001): strict (a peer's request)
    also refuses a field the vendored schema does not name (_strict)."""
    from agentic_core.interop import versions
    try:
        path = versions.schema(PROTOCOL)
    except versions.Refused as r:
        return str(r)
    #  read whole at every check (no cache kept in the process: the stdio face answers one frame at a time)
    try:
        sch = json.loads(path.read_bytes().decode("utf-8"))
    except (OSError, UnicodeDecodeError, ValueError):
        return "refused: the vendored ACP schema could not be read"
    defs = sch.get("$defs") if isinstance(sch, dict) else None
    if not isinstance(defs, dict) or defname not in defs:
        return f"refused: the vendored ACP schema names no {defname}"
    import jsonschema
    sub = {"$defs": _strict(defs) if strict else defs, "$ref": f"#/$defs/{defname}"}
    if "$schema" in sch:
        sub["$schema"] = sch["$schema"]
    try:
        val = jsonschema.validators.validator_for(sub)(sub)
    except jsonschema.exceptions.SchemaError:
        return "refused: the vendored ACP schema is not a schema"
    try:
        bad = next(iter(val.iter_errors(v)), None)
    except Exception:                                         # noqa: BLE001 - a frame not checked is not sent
        return f"refused: not a {defname} by the vendored ACP schema"
    return None if bad is None else f"refused: not a {defname} by the vendored ACP schema"


class _CheckedWriter:
    """The writer every notification of the face goes through: a frame the vendored schema does not hold is never
    written."""

    def __init__(self, writer: Any):
        self._w = writer
        self.dropped = 0

    def send(self, msg: Dict[str, Any]) -> Any:
        m = msg.get("method") if isinstance(msg, dict) else None
        if m in NOTE_DEFS and schema_refusal(NOTE_DEFS[m], msg.get("params")) is None:
            return self._w.send(msg)
        self.dropped += 1
        return None

    def __getattr__(self, name: str) -> Any:
        return getattr(self._w, name)


# ── the one call shape the @admitted method form takes ────────────────────────────────────────────────────────────
class Call:
    """One editor command, as @admitted's method form reads it: its operation, its params and how to refuse it."""

    def __init__(self, rpc_id: Any, operation: str, params: Dict[str, Any], surface: Any):
        self.rpc_id, self.operation, self.params, self.surface = rpc_id, operation, params, surface

    def refusal(self, status: int, code: str, text: str, retry_after: Any = None) -> str:
        return REFUSED


def answerable(text: Any) -> str:
    """The text sent to the editor: the surface's answer only when its class is one an editor may be given
    (ANSWER_CLASSES) and ai/data_class.preflight lets it out; WITHHELD otherwise (the surface's own WITHHELD too)."""
    from agentic_core.ai import data_class as dc
    try:
        body = json.loads(text) if isinstance(text, str) else None
    except ValueError:
        body = None
    cls = body.get("class") if isinstance(body, dict) else None
    if cls not in ANSWER_CLASSES or not dc.preflight("acp:editor", cls).get("send"):
        return WITHHELD
    return text


@admitted(PROTOCOL, "acp.read")
async def rpc_read(call, identity, admission=None):
    """/resources, /tools and /read <uri>: MCP-A03's surface's own lists and reads, in the grant's own scope."""
    from agentic_core.mcp import dispatch
    what = call.params.get("what")
    if what == "resources":
        return json.dumps({"class": "platform_metadata", "resources": [
            {k: r.get(k) for k in ("uri", "name")} for r in call.surface.resources()]}, sort_keys=True)
    if what == "tools":
        return json.dumps({"class": "platform_metadata", "tools": [t["name"] for t in call.surface.tools()]},
                          sort_keys=True)
    try:
        return call.surface.read(str(call.params.get("uri")))[0]["text"]
    except dispatch.Unknown:
        return json.dumps({"class": "platform_metadata", "unknown": "Unknown resource"})


@admitted(PROTOCOL, "acp.propose")
async def rpc_propose(call, identity, admission=None):
    """One of MCP-A03's tools (its propose tool: it saves and runs nothing), in the grant's own scope."""
    from agentic_core.mcp import dispatch
    try:
        return call.surface.call(str(call.params.get("tool")), call.params.get("arguments") or {}, lambda: False)
    except (dispatch.Unknown, dispatch.BadArguments):
        return json.dumps({"class": "platform_metadata", "unknown": "Unknown tool or arguments"})


HANDLERS = {"acp.read": rpc_read, "acp.propose": rpc_propose}


# ── the agent over one stdio session ──────────────────────────────────────────────────────────────────────────────
class Agent:
    """One editor's session over stdio, for one grant (MCP-A03's surface for it)."""

    def __init__(self, grant: Dict[str, Any], writer: wire.FrameWriter, surface: Any = None):
        from agentic_core.mcp import server
        self.grant = dict(grant)
        self.raw_writer = writer
        self.writer = _CheckedWriter(writer)                # G73 (FU-2872): every notification held to the schema
        self.surface = surface if surface is not None else server.PlatformSurface(self.grant)
        self.identity: Optional[Dict[str, Any]] = None
        self.sessions: List[str] = []

    # the commands: MCP-A03's registry, nothing else -------------------------------------------------------------
    def commands(self) -> List[Dict[str, Any]]:
        out = [{"name": "resources", "description": "The resources this grant may read (MCP-A03)."},
               {"name": "tools", "description": "The tools this grant may call (MCP-A03)."},
               {"name": "read", "description": "Read one resource by its URI (MCP-A03).",
                "input": {"hint": "workstation://..."}}]
        for t in self.surface.tools():
            out.append({"name": t["name"], "description": t.get("description", ""), "input": {"hint": "JSON"}})
        return out

    def parse(self, text: str) -> Optional[Dict[str, Any]]:
        """A prompt's command as {operation, params}, or None (not a command)."""
        t = text.strip()
        if not t.startswith("/") or len(t) > MAX_PROMPT_CHARS:
            return None
        name, _, rest = t[1:].partition(" ")
        rest = rest.strip()
        if name in ("resources", "tools") and not rest:
            return {"operation": "acp.read", "params": {"what": name}}
        if name == "read" and rest and " " not in rest:
            return {"operation": "acp.read", "params": {"what": "read", "uri": rest}}
        if name in {x["name"] for x in self.surface.tools()}:
            try:
                args = json.loads(rest) if rest else {}
            except ValueError:
                return None
            if not isinstance(args, dict):
                return None
            return {"operation": "acp.propose", "params": {"tool": name, "arguments": args}}
        return None

    def _entity(self, params: Dict[str, Any]) -> Optional[str]:
        from agentic_core.mcp import grants
        kind, vid = grants.parse_scope(self.grant.get("scope"))
        if kind == "entity":
            return vid
        m = re.match(r"^workstation://entity/(vsb-[0-9a-f]{10})/", str(params.get("uri") or ""))
        return m.group(1) if m else None

    def _spans_entities(self, params: Dict[str, Any]) -> bool:
        """review 1 of G34 - a person scope's own lists (workstation://person/...) name every entity the person owns,
        so they never pass the order's entity step (the peer's listed entities): the face refuses them."""
        from agentic_core.mcp import grants
        return self.grant.get("scope") == grants.PERSON and str(params.get("uri") or "").startswith(
            "workstation://person/")

    def run_command(self, rpc_id: Any, cmd: Dict[str, Any], text: str) -> str:
        """Admitted through the one order, then its @admitted handler; the answer screened for its class."""
        from agentic_core.interop import admit
        if self._spans_entities(cmd["params"]):
            return REFUSED
        op = {"protocol": PROTOCOL, "operation": cmd["operation"], "ingress": "stdio",
              "peer_id": (self.identity or {}).get("peer_id"), "entity": self._entity(cmd["params"]),
              "data_class": "peer_material", "payload_digest": hashlib.sha256(text.encode("utf-8")).hexdigest(),
              "client_key": None}
        adm = admit.admit(op)
        if isinstance(adm, admit.Refused):
            return REFUSED
        call = Call(rpc_id, cmd["operation"], cmd["params"], self.surface)
        out = asyncio.run(HANDLERS[cmd["operation"]](call, self.identity, admission=adm))
        return out if out == REFUSED else answerable(out)

    # the methods ---------------------------------------------------------------------------------------------------
    def handle(self, f: wire.Frame, cancelled: Callable[[], bool]) -> Optional[Dict[str, Any]]:
        """G73 (FU-2872): the request's params held to the vendored schema first, strictly (G77, FU-3001: a field it
        does not name is refused too; refused: invalid_params, nothing run), the answer held to it before it is written (refused: the fixed internal error, nothing of it sent)."""
        d = REQUEST_DEFS.get(f.method)
        if d is not None and schema_refusal(d, f.params if f.params is not None else {}, strict=True) is not None:
            return wire.error(f.id, "invalid_params")
        out = self._handle(f, cancelled)
        rd = RESULT_DEFS.get(f.method)
        if isinstance(out, dict) and "result" in out and (rd is None or schema_refusal(rd, out["result"]) is not None):
            return wire.error(f.id, "internal")
        return out

    def _handle(self, f: wire.Frame, cancelled: Callable[[], bool]) -> Optional[Dict[str, Any]]:
        p = f.params if isinstance(f.params, dict) else {}
        if f.method == "initialize":
            if p.get("protocolVersion") != PROTOCOL_VERSION or isinstance(p.get("protocolVersion"), bool):
                return wire.error(f.id, "invalid_params")
            return wire.result(f.id, {
                "protocolVersion": PROTOCOL_VERSION,
                "agentCapabilities": {"loadSession": False,
                                      "promptCapabilities": {"image": False, "audio": False,
                                                             "embeddedContext": False},
                                      "mcpCapabilities": {"http": False, "sse": False}},
                "agentInfo": {"name": "workstation", "title": SLOT_LABEL, "version": "P17.23"},
                "authMethods": [{"id": AUTH_METHOD, "name": "Peer signature",
                                 "description": "An Ed25519 signature by a key the Owner issued for this editor's "
                                                "row on the one list of callers."}]})
        if f.method == "authenticate":
            who = verify_authenticate(p, str(self.grant.get("id")))
            if who is None:
                return {"jsonrpc": "2.0", "id": f.id, "error": dict(AUTH_REQUIRED)}
            self.identity = who
            return wire.result(f.id, {})
        if self.identity is None:                         # nothing but initialize before a good signature
            return {"jsonrpc": "2.0", "id": f.id, "error": dict(AUTH_REQUIRED)}
        if f.method == "session/new":
            if p.get("mcpServers") not in ([], None):
                return wire.error(f.id, "invalid_params")
            sid = "acp-" + secrets.token_hex(16)
            self.sessions.append(sid)
            self.writer.send({"jsonrpc": "2.0", "method": "session/update",
                              "params": {"sessionId": sid, "update": {"sessionUpdate": "available_commands_update",
                                                                      "availableCommands": self.commands()}}})
            return wire.result(f.id, {"sessionId": sid})
        if f.method == "session/prompt":
            sid = p.get("sessionId")
            blocks = p.get("prompt")
            if not (isinstance(sid, str) and _SESSION.match(sid) and sid in self.sessions
                    and isinstance(blocks, list)):
                return wire.error(f.id, "invalid_params")
            text = "".join(b.get("text", "") for b in blocks if isinstance(b, dict) and b.get("type") == "text"
                           and isinstance(b.get("text"), str))
            cmd = self.parse(text)
            answer = NOT_A_COMMAND if cmd is None else self.run_command(f.id, cmd, text)
            if not cancelled():
                self.writer.send({"jsonrpc": "2.0", "method": "session/update",
                                  "params": {"sessionId": sid, "update": {
                                      "sessionUpdate": "agent_message_chunk",
                                      "content": {"type": "text", "text": answer}}}})
            return wire.result(f.id, {"stopReason": "cancelled" if cancelled() else "end_turn"})
        return wire.error(f.id, "method_not_found")

    def notify(self, f: wire.Frame, session: wire.Session) -> None:
        """session/cancel needs nothing (each command is answered at once); any other notification is dropped."""

    def session(self, reader: Any, stderr: Any = None) -> wire.Session:
        return wire.Session(reader, self.raw_writer, self.handle, self.notify, stderr=stderr)
