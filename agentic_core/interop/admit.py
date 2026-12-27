"""W3304 (AP-05, P17.5; merged round G19) - THE ONE ADMISSION ORDER for every protocol call, inbound and outbound.

Integration I5 of the merged plan: ONE outbound perimeter and ONE admission order, `@admitted` over agentic_core/mcp/
perimeter.py. admit() goes through the perimeter FIRST: perimeter.head_refusal() (the scoped stop, the run's stage and
depth ceilings, the policy pre-gate; the single place that decides them, for MCP and every protocol alike), then this
lane's own steps (LANE_STEPS); STEPS is perimeter.order("protocol"), one composed order. Its decorator `@admitted`
(below) is the same mechanism as perimeter's: the wrapped handler runs only after the order admits it, and carries the
mark __admitted__. revalidate() reads the HEAD again before every side effect. No second perimeter exists: an MCP call
goes through perimeter.call() with its own grant and admission row (admit() refuses protocol MCP, and perimeter.call
refuses a call whose only authority is a delegation: the MCP-A05 rider), and every outbound peer request leaves through
agentic_core/science/egress.py's PeerSender, which takes only an Admitted from here (and revalidates it, the HEAD
included, before it sends).

admit(op) -> Admitted | Refused. op: {protocol, operation, ingress (listener | stdio | internal | outbound), principal,
peer_id, entity, delegation_id, data_class, payload_digest, cost {budget_pence, work_units}, client_key, job_kind,
capability}. THE ORDER (STEPS), the first failure answering:
  stop          \
  ceiling        > the perimeter's HEAD (mcp/perimeter.py head_refusal): the scoped stop (one peer, one protocol, one
  pre_gate      /  entity, or all), the run's stage and depth ceilings, the policy pre-gate (fail-closed after W2900)
  ingress       listener (its switch exactly "true"), stdio, internal, or outbound (PEER_OUTBOUND exactly "true")
  principal     a person's account or the platform (delegation.principal_of: never a model, loop, biobus, peer or MCP
                client); a peer's ingress names a current peer on the one list
  peer_trust    the peer's state and its scoped trust (peers.trust_refusal): degraded, suspended or revoked take no new
                work, and an approval names the protocols and operations it covers
  entity        the peer's listed entities; the principal's own (is_owner; never through an administrator's grant)
  capability    the fabric registration the op runs: a kind in RUNS always names its own (filled in here, and any other
                refused), and any capability named is a registration that exists (G86)
  delegation    delegation.check at admission (and again at execution): the chain, the digest, the scope, the holder
  data_class    declared; outward, ai/data_class.preflight (a barred class, peer_material among them, is refused);
                inward, peer_material only
  clearance     W2111 where the operation's kind needs one (CLEARANCE: no operation in this round)
  budget        the cost within the delegation's ceilings (budget_pence, work_units)
  appraisal     the Instrument Cell's contract of that registration: a version, the platform's own trust, and a data
                class that is the very class the op carries (G86)
  backpressure  at most PER_PEER (64) live jobs a peer and PER_PROTOCOL (256) a protocol: over -> 429, Retry-After
  idempotency   the key (protocol, the peer or the principal, entity, client key) with the request's digest: the same
                key with another digest -> 409; the same key and digest is the same admission (a replay); kept at
                least KEEP (24 hours, the longest replay window)
  durable       the single-use delegation taken for this key; the N04 job enqueued (its switch off; commission id the
                delegation id)
then at EXECUTION: revalidate() (the perimeter's HEAD, the peer, the delegation and the approval read again, and (G86)
the registration and its contract; the peer presenting must be the peer admitted: a step admitted for peer A never runs with peer B's credential or scope), the step, and
evidence() (one UEG fact: ids and digests only).

G34 (W3323, AP-24, P17.23) - THE ACP AGENT'S FACE OVER STDIO (STDIO_FACE): an editor's reads and proposals through
agentic_core/interop/acp_agent/ are admitted by this same order, ingress "stdio": the HEAD; the ACP agent's own switch
ACP_AGENT exactly "true"; the editor a current peer on the one list, listed for ACP_CLIENT (read from the ledger, as a
listener's caller is); its trust scoped by a person to ACP_CLIENT and that very operation; the entity in its listed
scope; the data class peer_material. A face op only READS (MCP-A03's projections) or PROPOSES (MCP-A03's propose tool,
which saves and runs nothing): no delegation is taken, no job is enqueued, nothing acts.

G42 (W3310 AP-11, W3331 AP-32; P17.11, P17.31) - THE ENTITY LANE (ENTITY_LANE): one entity's A2A task to another
entity of THIS instance (agentic_core/interop/a2a/entities.py), and a message into the two entities' own channel
(agentic_core/org/comms.py's A2A carrier), travel IN-PROCESS (ingress "internal"; no network, no peer) through this
same order: the HEAD (and again for the sending entity's scoped stop); the lane's switch A2A_ENTITIES exactly "true"
(off; the Owner's); the principal a PERSON (never the platform, a model, a loop, a peer or a machine): for a task the
sending entity's owner, for a message a member of the sending entity now; both entity ids named, different, existing,
neither bound to a child's account, neither a customer business (BM-03: reached only through its own owner's grants),
neither the QEP's entity nor of a domain kept on the platform (QEP content never crosses); an MCP-C01 agreement in
force naming EXACTLY that operation (federation.standing / message_allows: a lineage gives none, so a parent reaches
no mitosis child and no child its parent without one); the data class declared (entity_metadata for a read,
person_entered for a message; nothing barred). No delegation is taken and no job is enqueued: the agreement is both
owners' standing decision for exactly these S0 reads and this channel, and a message is material that runs nothing.
revalidate() reads the lane again (the switch, the HEAD, the agreement) before the step.

Nothing here listens, connects, launches or reaches a model; nothing here approves anything."""
from __future__ import annotations

import datetime
import functools
import hashlib
import json
import os
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Tuple

from agentic_core.mcp import perimeter as _perimeter

#  I5 - this lane's own steps, after the perimeter's HEAD; STEPS is the one composed order (perimeter.order("protocol"))
LANE_STEPS = ("ingress", "principal", "peer_trust", "entity", "capability", "delegation", "data_class", "clearance",
              "budget", "appraisal", "backpressure", "idempotency", "durable")
STEPS = _perimeter.HEAD + LANE_STEPS
INGRESS = ("listener", "stdio", "internal", "outbound")
#  the loopback: these two address literals and nothing else (never a name such as "localhost", which a resolver or a
#  hosts file can point anywhere, and no other address of 127.0.0.0/8)
LOOPBACK = ("127.0.0.1", "::1")
LISTENER_SWITCH = {"A2A": "A2A_LISTEN", "AG_UI": "AGUI_LISTEN", "ACP_COMMERCE": "COMMERCE_WEBHOOKS"}
OUTBOUND_SWITCH = "PEER_OUTBOUND"
#  the read-only operations a current peer may have answered without a delegation (its own listed scope)
READ_ONLY = ("interop.peer",)
#  the namespace the read-only operation is admitted under (it is no protocol's act)
INTEROP = "INTEROP"
#  G26 (W3307, P17.8): what an approved peer may ask of a protocol's server on the listener WITHOUT a delegation. Each
#  only PROPOSES (message/send, message/stream: a task that waits for a person's root delegation bound to its digest)
#  or reads or ends the peer's OWN proposals (tasks/get, tasks/list, tasks/cancel). The order is the same one: the
#  HEAD, the listener's switch, the peer, its scoped trust, the entity, the data class (peer_material), and for a new
#  proposal the queues and the idempotency key; the delegation, clearance and budget steps are the ACT's, admitted
#  again through this whole order with the person's delegation when the person decides (interop/a2a/tasks.take_up)
#  G32 (W3309, P17.10): tasks/resubscribe reads the peer's own task's events again; push/set records a push
#  configuration for the peer's own task (A2A_PUSH off; only the peer row's own loopback endpoint); push/receive takes a
#  peer's signed push to this platform as peer_material. None of them runs anything or sends anything: a push this
#  platform sends is an outbound act (push/send) with a person's delegation like every other
PROPOSALS: Dict[str, Tuple[str, ...]] = {"A2A": ("message/send", "message/stream", "tasks/get", "tasks/list",
                                                 "tasks/cancel", "tasks/resubscribe", "push/set", "push/receive"),
                                         #  G21 (W3317, P17.17): an AG-UI peer reads its OWN run's events and asks
                                         #  for a RE-CHECK of a person's decision (its "approved" decides nothing);
                                         #  neither runs anything
                                         "AG_UI": ("agui.events", "agui.resume"),
                                         #  G73 (FU-2888, P17.42): a commerce peer's signed webhook event, a record a
                                         #  person reads (it moves nothing); the operation is the event's type, which
                                         #  the peer's trust names (interop/commerce/webhooks.py EVENT_TYPES)
                                         "ACP_COMMERCE": ("order.created", "order.updated", "order.canceled",
                                                          "dispute.opened", "dispute.updated")}
#  G21 (W3317, P17.17): the protocol acts a peer makes on the listener UNDER ITS DELEGATION (never a proposal): the whole
#  order with the delegation step (a person's root, bound to the act's exact digest), the single-use delegation taken
#  and the act's N04 job enqueued (agui.run: its switch off; its runner agui/remote.py run_job, G86)
DELEGATED_ACTS: Dict[str, Tuple[str, ...]] = {"AG_UI": ("agui.run",)}
PROPOSE_NEW = ("message/send", "message/stream")
#  G42 (W3310, W3331): the entity lane's operations, in-process only (see the module), and its switch (off)
ENTITY_LANE: Dict[str, Tuple[str, ...]] = {"A2A": ("entity.overview", "entity.cascades", "a2a.message")}
ENTITY_SWITCH = "A2A_ENTITIES"
ENTITY_DATA_CLASS = {"entity.overview": "entity_metadata", "entity.cascades": "entity_metadata",
                     "a2a.message": "person_entered"}


def entity_lane(op: Dict[str, Any]) -> bool:
    """Whether an op is one entity's in-process act toward another (ENTITY_LANE): names its sending entity."""
    return op.get("ingress") == "internal" and op.get("from_entity") is not None \
        and op.get("operation") in ENTITY_LANE.get(str(op.get("protocol")), ())
#  G34 (W3323, P17.23): the ACP agent's face over stdio - an editor's reads of MCP-A03's projections and its proposals
#  through MCP-A03's propose tool (which saves and runs nothing). Admitted through this order without a delegation; the
#  face's own switch is ACP_AGENT (off, a protected setting)
STDIO_FACE: Dict[str, Tuple[str, ...]] = {"ACP_CLIENT": ("acp.read", "acp.propose")}
STDIO_SWITCH = {"ACP_CLIENT": "ACP_AGENT"}


def stdio_face(op: Dict[str, Any]) -> bool:
    """Whether an op is the ACP agent face's read or proposal over stdio (STDIO_FACE): admitted without a delegation,
    acting on nothing."""
    return op.get("ingress") == "stdio" and op.get("operation") in STDIO_FACE.get(str(op.get("protocol")), ())
#  review 1 of G26: the proposal lane's own backpressure, read BEFORE its row is written. A proposal holds no job, so the
#  act's queues (PER_PEER, PER_PROTOCOL: live jobs) never count it, and the task store's caps are read only after this
#  row is written: without these, a peer's signed proposals (60 a minute at the signature's rate) each added a row to
#  the one admissions store for 24 hours, whatever the task store then refused. A person decides every proposal, so
#  more than these in 24 hours is no person's work
PROPOSALS_PER_PEER = 1024
PROPOSALS_IN_ALL = 8192


def proposal(op: Dict[str, Any]) -> bool:
    """Whether an op is a peer's proposal on the listener (PROPOSALS): admitted without a delegation, running nothing."""
    return op.get("ingress") == "listener" and op.get("operation") in PROPOSALS.get(str(op.get("protocol")), ())
#  W2111 kinds an operation needs besides its delegation (later rounds add rows). G21 (FU-2840's AG-UI part): an AG-UI
#  run's agui.interrupt is claimed by the run's own re-check (agui/adapter.recheck: a person's exact decision, single
#  use, this run and reason), as A2A's a2a.input is by its task's give_input: neither is an admission-time clearance
CLEARANCE: Tuple[Tuple[str, str], ...] = ()          # (operation, W2111 action id) pairs
#  G73 (FU-2840, P17.22; ACP's part): the W2111 kinds an act's RUN claims, each a person's exact decision, single use,
#  claimed by the named code as the need arises (never at admission, where nothing is yet known to decide): ACP's
#  acp.permission by the client's session (acp_client/session.through_approvals), AG-UI's agui.interrupt by the run's
#  re-check (agui/adapter.recheck), A2A's a2a.input by the task's give_input (a2a/tasks.give_input)
RUN_CLEARANCE: Tuple[Tuple[str, str, str], ...] = (
    ("acp.turn", "acp.permission", "agentic_core.interop.acp_client.session:through_approvals"),
    ("agui.run", "agui.interrupt", "agentic_core.interop.agui.adapter:recheck"),
    ("a2a.task", "a2a.input", "agentic_core.interop.a2a.tasks:give_input"))
#  G86 (FU-2851, FU-2881, FU-2999): the fabric registration each protocol job kind runs (resource_fabric._REGISTRY). An op
#  of the kind (or of the act of that name) always names it: the capability and appraisal steps read it
RUNS: Dict[str, str] = {"a2a.task": "protocol_a2a_task", "agui.run": "protocol_agui_run",
                        "acp.turn": "protocol_acp_turn"}
PER_PEER = 64
PER_PROTOCOL = 256
RETRY_AFTER = 30
KEEP = datetime.timedelta(hours=24)
STORE = ("interop", "admissions.json")
AGENT = "interop.admit"


@dataclass
class Refused(Exception):
    """admit()'s refusal: `step` names the rule; `status` is what a listener answers (403, 409, 429 ...)."""
    step: str
    why: str
    status: int = 403
    retry_after: Optional[int] = None

    def __str__(self) -> str:
        return f"{self.step}: {self.why}"


@dataclass
class Admitted:
    """What admit() hands to execution: the op as admitted, its key and digest, its job, the epoch read."""
    op: Dict[str, Any]
    key: str
    digest: Optional[str]
    job: Optional[str] = None
    epoch: int = 0
    replay: bool = False
    steps: List[str] = field(default_factory=list)

    @property
    def peer_id(self) -> Optional[str]:
        return self.op.get("peer_id")

    @property
    def delegation_id(self) -> Optional[str]:
        return self.op.get("delegation_id")


def _now() -> datetime.datetime:
    return datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0)


def _stamp(t: datetime.datetime) -> str:
    return t.strftime("%Y-%m-%dT%H:%M:%SZ")


def body_digest(body: Any) -> str:
    """sha256 of a request body's bytes (or of RFC 8785 JSON for an object: W2111's digest)."""
    if isinstance(body, (bytes, bytearray)):
        return hashlib.sha256(bytes(body)).hexdigest()
    from agentic_core.ops import approvals
    return approvals.digest(body)


def store_path():
    from agentic_core.config import data_path
    return data_path(*STORE)


def _read_store() -> List[Dict[str, Any]]:
    from agentic_core.config import read_json_strict
    return read_json_strict(store_path(), list, expect=list)


def idempotency_key(op: Dict[str, Any], who: str) -> str:
    """(protocol, the ingress peer or principal, entity, client key) as canonical JSON (S-8), kept as its sha256 only:
    the admissions store holds no account id and no client's words."""
    raw = json.dumps([op.get("protocol"), who, op.get("entity"), op.get("client_key")], separators=(",", ":"))
    return "sha256:" + hashlib.sha256(raw.encode("utf-8")).hexdigest()


def run_registration(op: Dict[str, Any]) -> Optional[str]:
    """G86 - the registration this op must run (RUNS, by its job kind or its act), or None when it runs none of them. An
    outbound act runs none: it asks a peer to do the work, and every runner here admits its own act again itself."""
    if op.get("ingress") == "outbound":
        return None
    return RUNS.get(str(op.get("job_kind"))) or RUNS.get(str(op.get("operation")))


def capability_refusal(op: Dict[str, Any]) -> Optional[str]:
    """G86 - the capability step: the registration named is the one the act runs, and exists now."""
    cap, must = op.get("capability"), run_registration(op)
    if must is not None and cap != must:
        return "the act names another registration than the one its job runs"
    if cap is None:
        return None
    from agentic_core.api import resource_fabric as RF
    if not any(r.get("id") == cap for r in RF._REGISTRY):
        return "no fabric registration by that id"
    return None


def appraisal_refusal(op: Dict[str, Any]) -> Optional[str]:
    """G86 - the appraisal step: the Instrument Cell's contract of the registration named, read now. An op that names
    none is not appraised."""
    cap = op.get("capability")
    if cap is None:
        return None
    from agentic_core.api import instrument_cell as IC
    try:
        c = IC.contract(str(cap))
    except Exception:                                    # noqa: BLE001 - a contract not read admits nothing
        return "the registration's contract could not be read"
    if not isinstance(c.get("contract_version"), int) or c.get("trust_class") != "platform":
        return "the registration has no contract this platform vouches for"
    if c.get("data_class") != op.get("data_class"):
        return "the registration's contract carries another data class than the act does"
    return None


def live_counts(rows: List[Dict[str, Any]]) -> Dict[str, Dict[str, int]]:
    """Live (queued or leased) admitted jobs per peer and per protocol, read from N04 now."""
    from agentic_core.organism import jobs
    try:
        live = {j["id"] for j in jobs.listing(100000)["jobs"] if j["state"] in ("queued", "leased")}
    except ValueError:
        live = None
    peers: Dict[str, int] = {}
    protos: Dict[str, int] = {}
    for r in rows:
        if not r.get("job") or (live is not None and r["job"] not in live):
            continue
        if r.get("peer"):
            peers[r["peer"]] = peers.get(r["peer"], 0) + 1
        protos[r.get("protocol")] = protos.get(r.get("protocol"), 0) + 1
    return {"peer": peers, "protocol": protos}


def _who(op: Dict[str, Any]) -> str:
    if op.get("peer_id"):
        return str(op["peer_id"])
    pr = op.get("principal")
    if pr == "platform":
        return "platform"
    from agentic_core.auth import owner_ids
    return "account:" + str(owner_ids.account_id_of(pr) if isinstance(pr, dict) else pr)


def admit(op: Dict[str, Any]) -> Any:
    """Admitted, or Refused naming the first step that refused. Read fresh at every call; caches nothing."""
    from agentic_core.interop import delegation, peers
    op = dict(op or {})
    proto, operation, ingress = op.get("protocol"), op.get("operation"), op.get("ingress")
    read_only = operation in READ_ONLY
    peer_rec = None
    done: List[str] = []

    def no(step: str, why: str, status: int = 403, retry_after: Optional[int] = None) -> Refused:
        return Refused(step, why, status, retry_after)
    # the perimeter's HEAD (I5): the one place that decides the stop, the ceilings and the pre-gate, read FIRST
    head = _perimeter.head_refusal(agent=AGENT, protocol=None if proto == INTEROP else proto, peer=op.get("peer_id"),
                                   entity=op.get("entity"))
    if head is not None:
        return no(head.step, head.why)
    done += list(_perimeter.HEAD)
    # ingress
    if ingress not in INGRESS:
        return no("ingress", "an op names its ingress: listener, stdio, internal or outbound")
    if proto == "MCP":
        return no("ingress", "an MCP call is admitted by mcp/perimeter.py with its own grant and admission row; a "
                             "protocol delegation is never an MCP call's authority")
    if proto not in delegation.PROTOCOLS and not (read_only and proto == INTEROP):
        return no("ingress", "not a protocol this platform names")
    if read_only and ingress != "listener":
        return no("ingress", "the read-only peer operation is answered on the listener only")
    if entity_lane(op) or (ingress == "internal" and op.get("from_entity") is not None):
        return _admit_entity(op, done)
    #  a protocol's act on the listener needs that protocol's own switch; the read-only peer operation is answered by a
    #  listener that runs at all (listener_app.start_refusal: never with every switch off, never with sign-in off)
    if ingress == "listener" and not read_only:
        if proto not in LISTENER_SWITCH or os.environ.get(LISTENER_SWITCH[proto]) != "true":
            return no("ingress", f"the listener switch for {proto} is not \"true\"; the Owner sets it")
    if ingress == "outbound" and os.environ.get(OUTBOUND_SWITCH) != "true":
        return no("ingress", f"the outbound switch {OUTBOUND_SWITCH} is not \"true\"; the Owner sets it")
    face = stdio_face(op)
    if face and os.environ.get(STDIO_SWITCH[str(proto)]) != "true":
        return no("ingress", f"the ACP agent's switch {STDIO_SWITCH[str(proto)]} is not \"true\"; the Owner sets it")
    done.append("ingress")
    # principal
    acct = None
    label = None
    if ingress in ("listener", "outbound") or face:
        peer_rec = peers.peer(op.get("peer_id"))
        if peer_rec is None:
            return no("principal", "no current peer by that id on the one list", 401)
        if ingress == "listener" and not peers.listener_caller(peer_rec):
            return no("principal", "that caller is not a listener's caller", 401)
        if face and (not peers.listener_caller(peer_rec) or proto not in (peer_rec.get("protocols") or [])):
            return no("principal", "that caller is not listed for the ACP agent's face", 401)
    if face and op.get("principal") is not None:
        return no("principal", "the ACP agent's face reads and proposes for the editor's peer only; it carries no "
                               "principal's authority")
    if not face and (op.get("principal") is not None or ingress in ("internal", "stdio")):
        try:
            label, acct = delegation.principal_of(op.get("principal"))
        except delegation.Refused as r:
            return no("principal", str(r))
    done.append("principal")
    # peer_trust
    if peer_rec is not None:
        why = peers.trust_refusal(peer_rec, proto, operation, outbound=ingress == "outbound", read_only=read_only)
        if why:
            return no("peer_trust", why)
    done.append("peer_trust")
    # entity
    ent = op.get("entity")
    if ent is not None:
        if peer_rec is not None and ent not in (peer_rec.get("entities") or []):
            return no("entity", "that entity is not in the peer's listed scope")
        if acct is not None or op.get("principal") == "platform":
            why = delegation.entity_refusal(ent, acct)
            if why:
                return no("entity", why)
    done.append("entity")
    # capability (G86: an act a protocol job runs names its registration, filled in here when the caller named none)
    if op.get("capability") is None and run_registration(op) is not None:
        op["capability"] = run_registration(op)
    why = capability_refusal(op)
    if why:
        return no("capability", why)
    done.append("capability")
    if read_only:
        return Admitted(op=op, key=idempotency_key(op, _who(op)), digest=op.get("payload_digest"), steps=done)
    if face:                                              # G34 (W3323) - reads and inert proposals: nothing acts
        if op.get("data_class") != "peer_material":
            return no("data_class", "what a peer sends in is peer_material, and is declared so")
        return Admitted(op=op, key=idempotency_key(op, _who(op)), digest=op.get("payload_digest"),
                        steps=done + ["data_class", "face"])
    if proposal(op):
        return _admit_proposal(op, done)
    #  idempotency's CONFLICT is answered at its first reading (S-8): a key admitted before with another request
    #  digest is 409 whatever else holds, so a replayed key never reaches another act's delegation check
    try:
        prior = [r for r in _read_store() if isinstance(r, dict) and r.get("key") == idempotency_key(op, _who(op))]
    except Exception:                                    # noqa: BLE001 - a store not read whole admits nothing
        return no("idempotency", "the admissions could not be read whole, so nothing is admitted", 503)
    if prior and prior[-1].get("digest") != op.get("payload_digest"):
        return no("idempotency", "this key was admitted with another request digest", 409)
    # delegation
    did = op.get("delegation_id")
    if not did:
        return no("delegation", "every protocol act carries a person's delegation (decision C6: no standing "
                                "permission); none was named")
    #  review 1 of G19: the act's digest is named, always: a missing digest would skip the delegation's exact-act check
    if not isinstance(op.get("payload_digest"), str) or not delegation.DIGEST.match(op["payload_digest"]):
        return no("delegation", "every protocol act names the sha256 of its exact payload; none was named")
    why = delegation.check(did, payload_digest=op.get("payload_digest"), protocol=proto, operation=operation,
                           entity=ent, data_class=op.get("data_class"),
                           holder=op.get("peer_id") if peer_rec is not None else None)
    if why:
        return no("delegation", why)
    #  review 1 of G19: a delegation is its principal's authority only. An op that names a principal (an internal or
    #  stdio caller, or an outbound op made for a person) is admitted only on a delegation whose root names that very
    #  principal: another owner's delegation id is never this owner's authority, whoever learned it
    if label is not None:
        try:
            owner = next((d.get("principal") for d in delegation.rows() if d.get("id") == did), None)
        except Exception:                                # noqa: BLE001 - a ledger not read whole authorises nothing
            owner = None
        if label != owner:
            return no("delegation", "the delegation is another principal's; a delegation never crosses owners")
    done.append("delegation")
    # data_class
    from agentic_core.ai import data_class as dc
    cls = op.get("data_class")
    if cls is None:
        return no("data_class", "an op declares the data class of what it carries")
    if ingress in ("listener", "stdio"):
        if cls != "peer_material":
            return no("data_class", "what a peer sends in is peer_material, and is declared so")
    elif ingress == "outbound":
        pf = dc.preflight(f"peer:{op.get('peer_id')}", cls)
        if not pf.get("send"):
            return no("data_class", pf.get("why") or "not sent")
    elif cls not in dc.CLASSES:
        return no("data_class", "not a data class this platform names")
    done.append("data_class")
    # clearance
    clear = dict(CLEARANCE)
    if operation in clear:
        from agentic_core.ops import approvals
        args = {"delegation_id": did, "payload_digest": op.get("payload_digest")}
        env = approvals.machine_environment()[0]
        try:
            approvals.claim_exact({"action_id": clear[operation], "targets": [did], "args": args,
                                   "approval_id": op.get("approval_id"),
                                   "digest": approvals.execution_digest(clear[operation], [did], args, env),
                                   "executor": AGENT})
        except approvals.Refused as r:
            return no("clearance", f"{r.code}: {r.reason}")
    done.append("clearance")
    # budget
    rec = next((d for d in delegation.rows() if d.get("id") == did), {})
    cost = op.get("cost") or {}
    cl = rec.get("ceilings") or {}
    for k in ("budget_pence", "work_units"):
        v = cost.get(k, 0)
        if isinstance(v, bool) or not isinstance(v, int) or v < 0 or v > int(cl.get(k) or 0):
            return no("budget", f"the op's {k} is over the delegation's ceiling")
    done.append("budget")
    why = appraisal_refusal(op)
    if why:
        return no("appraisal", why)
    done.append("appraisal")
    # backpressure, idempotency and durable admission: one locked read-then-write of the admissions store
    from agentic_core.config import atomic_write_json, store_lock
    key = idempotency_key(op, _who(op))
    digest = op.get("payload_digest")
    p = store_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    with store_lock(p):
        rows = _read_store()
        now = _now()
        rows = [r for r in rows if isinstance(r, dict) and (_parse(r.get("at")) or now) > now - KEEP]
        same = [r for r in rows if isinstance(r, dict) and r.get("key") == key]
        if same:
            if same[-1].get("digest") != digest:
                return no("idempotency", "this key was admitted with another request digest", 409)
            return Admitted(op=op, key=key, digest=digest, job=same[-1].get("job"), epoch=delegation.epoch(),
                            replay=True, steps=done + ["backpressure", "idempotency", "durable"])
        counts = live_counts([r for r in rows if isinstance(r, dict)])
        if op.get("peer_id") and counts["peer"].get(op["peer_id"], 0) >= PER_PEER:
            return no("backpressure", f"this peer has {PER_PEER} jobs waiting", 429, RETRY_AFTER)
        if counts["protocol"].get(proto, 0) >= PER_PROTOCOL:
            return no("backpressure", f"this protocol has {PER_PROTOCOL} jobs waiting", 429, RETRY_AFTER)
        done += ["backpressure", "idempotency"]
        kind = op.get("job_kind")
        from agentic_core.organism import jobs
        #  review 2 of G19: the job kind is read BEFORE the single-use delegation is taken, so a refused admission never
        #  spends a person's one-shot approval
        if kind is not None and jobs.PROTOCOL_KINDS.get(kind) != proto:
            return no("durable", "that job kind is not this protocol's")
        lim = None
        if kind is not None and rec.get("used_at") and rec.get("used_key") != key:
            return no("durable", "refused: the delegation is single-use and was used for another act")
        if kind is not None:
            #  G73 (FU-2840): the chain's ceilings into the job's limits (its work units its tool calls, its deadline
            #  its seconds; never above the kind's own); the spend ledger reads the chain again for each outside call
            #  commissioned by the delegation (ai/spend_ledger.reserve: delegation.spend_max). G77 (FU-3000): the work
            #  units left under each link's whole tree too, read BEFORE the single-use delegation is taken, so a tree
            #  with no work units left never spends a person's one-shot approval
            try:
                lim = delegation.job_limits(did, kind)
            except delegation.Refused as r:
                return no("durable", str(r))
        try:
            delegation.consume(did, key)
        except delegation.Refused as r:
            return no("durable", str(r))
        job = None
        if kind is not None:
            job = jobs.enqueue(kind, commission_id=did, limits=lim)["id"]
        rows.append({"key": key, "digest": digest, "at": _stamp(now), "peer": op.get("peer_id"), "protocol": proto,
                     "entity": ent, "delegation": did, "job": job})
        atomic_write_json(p, rows)
    done.append("durable")
    return Admitted(op=op, key=key, digest=digest, job=job, epoch=delegation.epoch(), steps=done)


def entity_never_reached(vsb_id: str, ent: Dict[str, Any]) -> Optional[str]:
    """Why no other entity ever reaches this one through the entity lane, whatever agreement stands, or None. The lane
    asks it at every act, and the entity's internal card (interop/a2a/entities.py) lists a skill only where it is None
    (G159, FU-3456), so a card never names what the lane never answers."""
    from agentic_core.assurance import entity as ae
    from agentic_core.auth import owner_ids
    from agentic_core.interop import delegation
    if delegation._entity_bound_to_child(ent):
        return "refused: an entity bound to a child's account is never reached by another"
    if owner_ids.is_customer_entity(vsb_id):
        return "refused: a customer business's entity is reached only through its own owner's grants (BM-03)"
    if ae.kept_realm(ent):
        return ("refused: QEP content never crosses between entities, and an entity of a domain kept on the platform "
                "speaks no protocol")
    return None


def _entity_lane_refusal(op: Dict[str, Any]) -> Optional[Refused]:
    """G42 - the entity lane's own steps (see the module), read at admission and again at revalidation. Refused or
    None. Each answer is a fixed sentence: never another entity's name, owner or record."""
    from agentic_core.auth import owner_ids
    from agentic_core.interop import delegation
    from agentic_core.mcp import federation
    proto, operation = op.get("protocol"), op.get("operation")
    src, dst = op.get("from_entity"), op.get("entity")
    if not entity_lane(op):
        return Refused("ingress", "the entity lane carries an entity's A2A reads and messages only, in-process")
    if os.environ.get(ENTITY_SWITCH) != "true":
        return Refused("ingress", f"the entity lane's switch {ENTITY_SWITCH} is not \"true\"; the Owner sets it")
    head = _perimeter.head_refusal(agent=AGENT, protocol=proto, peer=None, entity=src)
    if head is not None:
        return Refused(head.step, head.why)
    if op.get("peer_id") is not None or op.get("delegation_id") is not None:
        return Refused("principal", "the entity lane carries no peer and no delegation: an agreement is its authority")
    if not isinstance(op.get("principal"), dict):
        return Refused("principal", "an entity's act is asked by a person (never the platform, a model, a loop, a peer "
                                    "or a machine)")
    try:
        _label, acct = delegation.principal_of(op.get("principal"))
    except delegation.Refused as r:
        return Refused("principal", str(r))
    if not (isinstance(src, str) and delegation.ENTITY.match(src) and isinstance(dst, str)
            and delegation.ENTITY.match(dst)) or src == dst:
        return Refused("entity", "an entity's act names two different entity ids")
    ents = {}
    for v in (src, dst):
        ent = federation._grants()._entity(v)
        if ent is None:
            return Refused("entity", "refused: no entity by that id", 404)
        never = entity_never_reached(v, ent)
        if never:
            return Refused("entity", never)
        ents[v] = ent
    if operation == "a2a.message":
        from agentic_core.org import comms
        try:
            here = comms.Here(src)
        except comms.Refused:
            return Refused("entity", "the sending entity's members could not be read, so nothing is carried", 503)
        if owner_ids.account_id_of(acct) not in here.ids:
            return Refused("entity", "refused: only a member of the sending entity now posts into its channel")
        agreement = federation.message_allows(src, dst)
    else:
        why = delegation.entity_refusal(src, acct)
        if why:
            return Refused("entity", why)
        agreement = federation.standing(src, dst, operation)
    if agreement is None:
        return Refused("agreement", "refused: no agreement in force between these two entities names this operation "
                                    "(both owners agree at the terminal; a lineage gives none)")
    op["agreement_id"] = agreement
    from agentic_core.ai import data_class as dc
    cls = op.get("data_class")
    if cls != ENTITY_DATA_CLASS[str(operation)] or cls in dc.BARRED:
        return Refused("data_class", f"this operation carries {ENTITY_DATA_CLASS[str(operation)]}, declared so; a "
                                     "barred class (religious content among them) never crosses")
    return None


def _admit_entity(op: Dict[str, Any], done: List[str]) -> Any:
    """G42 - the rest of the one order for the entity lane (see the module and _entity_lane_refusal)."""
    why = _entity_lane_refusal(op)
    if why is not None:
        return why
    if op.get("payload_digest") is not None and not (isinstance(op["payload_digest"], str)
                                                     and len(op["payload_digest"]) == 64):
        return Refused("idempotency", "a payload digest is a sha256")
    return Admitted(op=op, key=idempotency_key(op, _who(op)), digest=op.get("payload_digest"),
                    steps=done + ["ingress", "principal", "entity", "agreement", "data_class", "entity_lane"])


def _admit_proposal(op: Dict[str, Any], done: List[str]) -> Any:
    """G26 (W3307): the rest of the one order for a peer's proposal (see PROPOSALS): the data class it carries is
    peer_material; a NEW proposal names its digest and key and is held to the idempotency key (the same key with another
    digest -> 409; the same key and digest is the same proposal: a replay), and its row is written. Its queue is the
    task store's (interop/a2a/tasks.py: at most 64 unended tasks a peer, 30 new a minute, over -> 429). No delegation
    is taken and no job is enqueued: nothing runs until a person decides."""
    if op.get("data_class") != "peer_material":
        return Refused("data_class", "what a peer sends in is peer_material, and is declared so")
    done = done + ["data_class", "proposal"]
    if op.get("operation") not in PROPOSE_NEW:
        return Admitted(op=op, key=idempotency_key(op, _who(op)), digest=op.get("payload_digest"), steps=done)
    from agentic_core.interop import delegation
    digest = op.get("payload_digest")
    if not isinstance(digest, str) or not delegation.DIGEST.match(digest) or not op.get("client_key"):
        return Refused("idempotency", "a proposal names its message's id and digest", 400)
    from agentic_core.config import atomic_write_json, store_lock
    key = idempotency_key(op, _who(op))
    p = store_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    try:
        with store_lock(p):
            rows = _read_store()
            now = _now()
            rows = [r for r in rows if isinstance(r, dict) and (_parse(r.get("at")) or now) > now - KEEP]
            same = [r for r in rows if r.get("key") == key]
            if same:
                if same[-1].get("digest") != digest:
                    return Refused("idempotency", "this key was admitted with another request digest", 409)
                return Admitted(op=op, key=key, digest=digest, epoch=delegation.epoch(), replay=True,
                                steps=done + ["idempotency", "durable"])
            props = [r for r in rows if r.get("proposal") is True]
            if sum(1 for r in props if r.get("peer") == op.get("peer_id")) >= PROPOSALS_PER_PEER:
                return Refused("backpressure", f"this peer has made {PROPOSALS_PER_PEER} proposals in 24 hours", 429,
                               RETRY_AFTER)
            if len(props) >= PROPOSALS_IN_ALL:
                return Refused("backpressure", f"{PROPOSALS_IN_ALL} proposals were made in 24 hours", 429, RETRY_AFTER)
            rows.append({"key": key, "digest": digest, "at": _stamp(now), "peer": op.get("peer_id"),
                         "protocol": op.get("protocol"), "entity": op.get("entity"), "delegation": None, "job": None,
                         "proposal": True})
            atomic_write_json(p, rows)
    except Exception:                                    # noqa: BLE001 - a store not read whole admits nothing
        return Refused("idempotency", "the admissions could not be read whole, so nothing is admitted", 503)
    return Admitted(op=op, key=key, digest=digest, epoch=delegation.epoch(), steps=done + ["idempotency", "durable"])


def outbound_refusal() -> Optional[str]:
    """For every outbound path that is not a protocol peer's (the scholarly gate, science/egress.py request): the
    Owner's stop of everything (scope "all") refuses it too. None when nothing stops it. Read through the perimeter's
    HEAD's stop step (I5: one place decides it)."""
    return _perimeter.stop_refusal()


def _parse(s: Any) -> Optional[datetime.datetime]:
    try:
        return datetime.datetime.strptime(str(s), "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=datetime.timezone.utc)
    except ValueError:
        return None


def revalidate(adm: Any, *, presented_peer: Any = None, payload_digest: Any = None) -> Optional[Refused]:
    """At execution, and before EVERY side effect: the perimeter's HEAD (the stop, the ceilings, the pre-gate), the
    peer, the delegation (and so its approval) read again. A step admitted for one peer never runs for another: the
    presenting peer must be the admitted peer."""
    from agentic_core.interop import delegation, peers
    if not isinstance(adm, Admitted):
        return Refused("revalidation", "nothing runs without an admission")
    op = adm.op
    if op.get("peer_id") is not None or presented_peer is not None:
        if presented_peer != op.get("peer_id"):
            return Refused("revalidation", "the peer presenting is not the peer admitted (a confused deputy)", 403)
    if payload_digest is not None and payload_digest != adm.digest:
        return Refused("revalidation", "the act is not the act admitted (another digest)", 409)
    #  I5: the perimeter's HEAD read again, the same single place admit() read it first
    if not tuple(adm.steps[:len(_perimeter.HEAD)]) == _perimeter.HEAD:
        return Refused("revalidation", "an admission that did not pass the perimeter's head is no admission")
    head = _perimeter.head_refusal(agent=AGENT, protocol=None if op.get("protocol") == INTEROP else op.get("protocol"),
                                   peer=op.get("peer_id"), entity=op.get("entity"))
    if head is not None:
        return Refused("revalidation", f"{head.step}: {head.why}")
    if op.get("peer_id") is not None:
        why = peers.trust_refusal(peers.peer(op.get("peer_id")), op.get("protocol"), op.get("operation"),
                                  outbound=op.get("ingress") == "outbound", read_only=op.get("operation") in READ_ONLY)
        if why:
            return Refused("revalidation", why)
    if stdio_face(op) and os.environ.get(STDIO_SWITCH.get(str(op.get("protocol")), "")) != "true":
        return Refused("revalidation", "the ACP agent's switch is not \"true\"")
    if op.get("from_entity") is not None or op.get("ingress") == "internal" and entity_lane(op):   # G42
        lane = _entity_lane_refusal(dict(op))
        if lane is not None:
            return Refused("revalidation", f"{lane.step}: {lane.why}", lane.status)
        return None
    if op.get("operation") not in READ_ONLY and not proposal(op) and not stdio_face(op):
        why = delegation.check(op.get("delegation_id"), payload_digest=adm.digest, protocol=op.get("protocol"),
                               operation=op.get("operation"), entity=op.get("entity"),
                               data_class=op.get("data_class"),
                               holder=op.get("peer_id") if op.get("peer_id") is not None else None)
        if why:
            return Refused("revalidation", why)
        why = capability_refusal(op) or appraisal_refusal(op)          # G86: the registration it runs, read again
        if why:
            return Refused("revalidation", why)
    return None


def run(adm: Any, step: Callable[[], Any], *, presented_peer: Any = None) -> Any:
    """One side-effecting step of an admitted op: revalidated FIRST, then run, then its evidence. Refused raises."""
    r = revalidate(adm, presented_peer=presented_peer)
    if r is not None:
        evidence(adm, "refused:" + r.step)
        raise r
    out = step()
    evidence(adm, "ran")
    return out


def evidence(adm: Any, outcome: str) -> None:
    """One UEG fact: ids and digests only (never a payload, a key or an address)."""
    try:
        op = adm.op if isinstance(adm, Admitted) else {}
        from agentic_core.gaas.v5 import UEGLogger
        UEGLogger().log({"type": "interop.admit", "protocol": op.get("protocol"), "operation": op.get("operation"),
                         "ingress": op.get("ingress"), "peer": op.get("peer_id"), "delegation": op.get("delegation_id"),
                         "payload_sha256": getattr(adm, "digest", None), "job": getattr(adm, "job", None),
                         "outcome": str(outcome)[:60],
                         #  G42 (P17.11): the entity lane's every act carries BOTH entities' ids (and its agreement's)
                         **({"from_entity": op.get("from_entity"), "to_entity": op.get("entity"),
                             "agreement": op.get("agreement_id")} if op.get("from_entity") is not None else {})})
    except Exception:                                   # noqa: BLE001 - a fact not written never stops or sends
        pass


def admitted(protocol: str, operation: Any) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
    """I5 - `@admitted` for a protocol handler under agentic_core/interop/: a listener route (request, identity, body)
    is admitted by admit() BEFORE its body runs (refused: the step's status and words, nothing run); the handler is
    given the Admitted as `admission`. Marked __admitted__ (the AST guard reads the decorator itself).

    G26 (W3307, P17.8) - two more forms, the same order:
      * `operation` a binding's PARSER (callable: (request, body) -> a Call, interop/a2a/jsonrpc.py): a JSON-RPC
        request names its method in the body, so the route's operation is known only after parsing. The parser reads
        the body (bounded; it runs nothing), then admit() is asked with the Call's operation, entity, key and digest
        (authorisation after parsing, B-3), and the route is given `admission` and `call`. A request the parser could
        not read is answered its error, and nothing is admitted or run;
      * `operation` a name and the wrapped function a METHOD HANDLER (call, identity, admission): it runs only with an
        Admitted of exactly this protocol and operation, for the very peer presenting, revalidated (the HEAD and the
        peer's trust read again) at the moment it runs. Called with anything else it answers refused and runs nothing."""
    def wrap(fn: Callable[..., Any]) -> Callable[..., Any]:
        import inspect
        first = next(iter(inspect.signature(fn).parameters), None)
        if first == "call":
            @functools.wraps(fn)
            async def method(call, identity, admission=None):
                adm = admission
                if not (isinstance(adm, Admitted) and adm.op.get("protocol") == protocol
                        and adm.op.get("operation") == operation
                        and adm.op.get("peer_id") == (identity or {}).get("peer_id")):
                    return call.refusal(403, "refused", "refused: not admitted for this method")
                again = revalidate(adm, presented_peer=(identity or {}).get("peer_id"))
                if again is not None:
                    return call.refusal(again.status, "refused", f"refused at {again.step}")
                return await fn(call, identity, admission=adm)
            method.__admitted__ = True
            return method

        @functools.wraps(fn)
        async def route(request, identity, body):
            from starlette.responses import JSONResponse
            call = None
            if callable(operation):
                call = operation(request, body or b"")             # a binding's parser: reads, runs nothing
                if getattr(call, "error", None) is not None:
                    return call.error_answer(call.error)
                op_name, ent, key, dig = call.operation, call.entity, call.client_key, call.digest
            else:
                op_name, ent, key, dig = (operation, None, request.headers.get("idempotency-key"),
                                          body_digest(body or b""))
            op = {"protocol": protocol, "operation": op_name, "ingress": "listener",
                  "peer_id": (identity or {}).get("peer_id"), "data_class": "peer_material",
                  "payload_digest": dig, "entity": ent,
                  "delegation_id": request.headers.get("x-ws-delegation"),
                  "client_key": key,
                  #  G21 (W3317): a parsed act names its N04 job kind (agui.run), enqueued by the durable step
                  "job_kind": getattr(call, "job_kind", None) if call is not None else None}
            adm = admit(op)
            if isinstance(adm, Refused):
                if call is not None:
                    return call.refusal(adm.status, "refused", f"refused at {adm.step}", adm.retry_after)
                headers = {"Retry-After": str(adm.retry_after)} if adm.retry_after else None
                return JSONResponse({"detail": f"refused at {adm.step}"}, status_code=adm.status, headers=headers)
            if call is not None:
                return await fn(request, identity, body, admission=adm, call=call)
            return await fn(request, identity, body, admission=adm)
        route.__admitted__ = True
        return route
    return wrap
