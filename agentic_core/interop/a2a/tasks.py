"""W3307 (AP-08, P17.8; merged round G26) - A2A TASKS: a peer's proposal, waiting for a person.

A PEER ONLY PROPOSES. A task a peer sends in (message/send, message/stream) is recorded here and WAITS: a W2111
protocol.delegate approval is filed for a person (the entity's owner with sign-in on; the Owner at the console with
it off), bound to the task's digest (the message as read and its entity). Nothing runs until that person approves.
Then take_up() claims the approval into a ROOT DELEGATION (interop/delegation.issue_root: the person's exact words)
and admits the task through THE ONE ADMISSION ORDER again, now with that delegation (admit.admit: the scoped stop,
the peer's trust, the entity, the chain, the data class, the budget, the queues, the idempotency key), which takes the
single-use delegation and enqueues the N04 job a2a.task (its switch auto_a2a_task the Owner's, off). Nothing a peer
sends approves, pays, publishes or changes a person's records; a rejected approval rejects the task.

STATE: the task's A2A state is read from its record and its N04 job (the translation matrix's lossless row): waiting
for the person or queued -> SUBMITTED; leased -> WORKING; done -> COMPLETED; cancelled -> CANCELED; failed or
abandoned -> FAILED; a person's rejection -> REJECTED; input asked -> INPUT_REQUIRED.

INPUT-REQUIRED is answered by a person only: require_input() files a W2111 a2a.input approval; give_input() claims a
person's decision of it (claim_exact: never a model's, a loop's, a machine's or a peer's). A peer's message naming
an input-required task is refused.

ISOLATION: a task belongs to ONE PEER and ONE ENTITY (or none). Every read is by (peer, id): another peer's task id is
answered exactly as an id that names no task (UNKNOWN), byte for byte. tasks/list lists the caller's own only.

LIMITS (S-1): a message's ws_trace {origin, hops} (metadata) carrying this instance's own origin id, or hops of 3 or
more, is refused (a cycle through peers); at most ORIGIN_CAP (30) new tasks a minute per peer and per declared
origin; at most PENDING_CAP (64) unended tasks per peer; a duplicate (peer, messageId) within 24 hours answers the
first task (and admit's idempotency answers 409 for the same id with another message). A root's ceilings (CEILINGS):
no spend (budget 0: the 20 pound cap untouched), depth 1, fan-out 0 (no child), the deadline its expiry.

PEER MATERIAL (P17.5 (f)): what a peer sent is kept here as class peer_material. It never leaves: no answer to any
peer echoes it (a task's view holds no history), nothing sends it onward, and it reaches no model (model_step goes
through the gateway, after W2909, which refuses peer material before any model: G19's rule until MCP-A06's fence).
An artifact this platform makes for a peer declares its data class, and a barred class is never put on a task.

THE RUNNER (G86, FU-2851): run_job(), the a2a.task kind's in agentic_core/organism/jobs.py, leased only while the Owner's
switch is on. On each beat with it on, feed() takes up every task a person has decided (without waiting for the peer to
ask) and settles each task whose job ended without it. A run: the job's limits inside its delegation's ceilings
(delegation.carried), then the model step, then the artifact, the chain read at each checkpoint, one work unit counted
for each step, and every step through admit.run or admit.revalidate, which reads the registration it runs
(admit.RUNS: protocol_a2a_task). A model is asked only through the gateway, which refuses peer material: the task then
FAILS, its artifact the platform's own fixed words saying that no model was asked. An answer made from peer material is
peer material itself (ANSWER_CLASS), so it is never put on a task either: nothing a run makes from a peer's words leaves
until the Owner rules what class such an answer carries.

THE STORE: one file under the data root (store_path(): interop/a2a_tasks.json), read whole and replaced whole under
store_lock (atomic_write_json): {"origin": this instance's origin id, "tasks": [...]}. It holds no account id: the
principal is read from the entity's binding when the person's decision is claimed."""
from __future__ import annotations

import datetime
import secrets
from typing import Any, Dict, List, Optional, Tuple

from agentic_core.interop.a2a import types as T

STORE = ("interop", "a2a_tasks.json")
ORIGIN_CAP = 30
PENDING_CAP = 64
TOTAL_CAP = 20000
DUPLICATE_WINDOW = datetime.timedelta(hours=24)
MAX_HOPS = 3
OPERATION = "message/send"
EXECUTOR = "interop.a2a"
CEILINGS = {"budget_pence": 0, "work_units": 10, "depth_left": 1, "fanout_left": 0}
APPROVAL_HOURS = 23
JOB_KIND = "a2a.task"
TRACE_KEY = "ws_trace"
#  G86 (FU-2851) - the runner's own words and classes
NOTICE_CLASS = "platform_metadata"
ANSWER_CLASS = "peer_material"
NOT_ASKED = ("This task was approved by a person and run. Its material comes from outside this platform, and no model on "
             "this platform was asked to read it, so there is no answer.")
KEPT_ANSWER = "an answer made from a peer's material carries its class, which never leaves this platform"
KEPT_HERE = "G86 - a protocol job's model step is kept on the platform: no outside model is asked for a peer"
TAKING_SECONDS = 120
WAITING = "waiting for a person's decision; nothing runs until a person approves this exact task"


class Refused(Exception):
    """A task act refused: an HTTP status, an A2A code and a fixed text."""

    def __init__(self, status: int, code: str, text: str) -> None:
        super().__init__(text)
        self.status, self.code, self.text = status, code, text


UNKNOWN = Refused(404, "task_not_found", T.UNKNOWN_TASK)


def _now() -> datetime.datetime:
    return datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0)


def _stamp(t: datetime.datetime) -> str:
    return t.strftime("%Y-%m-%dT%H:%M:%SZ")


def _parse(s: Any) -> Optional[datetime.datetime]:
    try:
        return datetime.datetime.strptime(str(s), "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=datetime.timezone.utc)
    except ValueError:
        return None


def store_path():
    from agentic_core.config import data_path
    return data_path(*STORE)


def _read() -> Dict[str, Any]:
    from agentic_core.config import read_json_strict
    d = read_json_strict(store_path(), dict, expect=dict)
    d.setdefault("tasks", [])
    return d


def _write(d: Dict[str, Any]) -> None:
    from agentic_core.config import atomic_write_json
    atomic_write_json(store_path(), d)


class _locked:
    """The store read whole under its lock; written whole (atomic replace) when changed."""

    def __enter__(self) -> Dict[str, Any]:
        from agentic_core.config import store_lock
        p = store_path()
        p.parent.mkdir(parents=True, exist_ok=True)
        self._lock = store_lock(p)
        self._lock.__enter__()
        try:
            self.d = _read()
        except Exception:
            self._lock.__exit__(None, None, None)
            raise
        if not self.d.get("origin"):
            self.d["origin"] = "origin-" + secrets.token_hex(16)
            _write(self.d)
        return self.d

    def __exit__(self, *exc: Any) -> bool:
        self._lock.__exit__(*exc)
        return False


def origin_id() -> str:
    """This instance's origin id (made once, kept in the store): what its own outbound messages carry in ws_trace."""
    with _locked() as d:
        return str(d["origin"])


def _own(d: Dict[str, Any], peer_id: Any, task_id: Any) -> Dict[str, Any]:
    for t in d["tasks"]:
        if t.get("id") == task_id and t.get("peer") == peer_id:
            return t
    raise UNKNOWN


def _save(d: Dict[str, Any], rec: Dict[str, Any]) -> None:
    for i, t in enumerate(d["tasks"]):
        if t.get("id") == rec["id"]:
            d["tasks"][i] = rec
    _write(d)


# ── the A2A view ──────────────────────────────────────────────────────────────────────────────────────────────────
def _job(job_id: Any) -> Optional[Dict[str, Any]]:
    if not job_id:
        return None
    from agentic_core.organism import jobs
    try:
        return next((j for j in jobs.listing(100000)["jobs"] if j["id"] == job_id), None)
    except ValueError:
        return None


def state_of(rec: Dict[str, Any]) -> str:
    """The task's A2A state, from its record and its N04 job (the translation matrix's lossless row)."""
    s = rec.get("state")
    if s == "rejected":
        return "TASK_STATE_REJECTED"
    if s == "canceled":
        return "TASK_STATE_CANCELED"
    if s == "failed":
        return "TASK_STATE_FAILED"
    if s == "input_required":
        return "TASK_STATE_INPUT_REQUIRED"
    j = _job(rec.get("job"))
    if j is None:
        return "TASK_STATE_SUBMITTED"
    from agentic_core.organism import jobs
    if j["state"] == "leased":
        return "TASK_STATE_WORKING"
    if j["state"] == "done":
        return "TASK_STATE_COMPLETED"
    if j["state"] in ("failed", "abandoned"):
        return ("TASK_STATE_CANCELED" if str(j.get("reason") or "").startswith(jobs.CANCELLED)
                else "TASK_STATE_FAILED")
    return "TASK_STATE_SUBMITTED"


def view(rec: Dict[str, Any]) -> Dict[str, Any]:
    """The Task a peer is answered with: id, contextId, status, the artifacts this platform made for it. Never the
    peer's own message (peer material is never echoed) and never a person, an account or a host."""
    st = state_of(rec)
    out: Dict[str, Any] = {"id": rec["id"], "contextId": rec["context_id"],
                           "status": {"state": st, "timestamp": rec.get("changed_at") or rec.get("made_at")},
                           "artifacts": list(rec.get("artifacts") or [])}
    if st == "TASK_STATE_SUBMITTED" and not rec.get("delegation"):
        out["metadata"] = {"ws_waiting_for": "a person"}
    return out


# ── intake: a peer's proposal ─────────────────────────────────────────────────────────────────────────────────────
def _trace(message: Dict[str, Any]) -> Tuple[Optional[str], int]:
    tr = (message.get("metadata") or {}).get(TRACE_KEY)
    if tr is None:
        return None, 0
    if not isinstance(tr, dict):
        raise Refused(400, "invalid_params", "ws_trace is {origin, hops}")
    origin, hops = tr.get("origin"), tr.get("hops", 0)
    if origin is not None and (not isinstance(origin, str) or not T.ID.match(origin)):
        raise Refused(400, "invalid_params", "ws_trace's origin is an id")
    if isinstance(hops, bool) or not isinstance(hops, int) or hops < 0:
        raise Refused(400, "invalid_params", "ws_trace's hops is a whole number")
    return origin, hops


def _recent(d: Dict[str, Any], now: datetime.datetime, key: str, value: Any) -> int:
    since = now - datetime.timedelta(seconds=60)
    return sum(1 for t in d["tasks"] if t.get(key) == value and (_parse(t.get("made_at")) or now) > since)


def intake(peer_id: str, call: Any) -> Tuple[Dict[str, Any], bool]:
    """Record a peer's proposed task (its message as read), or answer the first task for a duplicate. (record,
    made). Refused for a cycle, too many hops, a rate or queue over its cap, or a message naming a task."""
    msg = call.params["message"]
    origin, hops = _trace(msg)
    now = _now()
    with _locked() as d:
        for t in d["tasks"]:
            if t.get("peer") == peer_id and t.get("message_id") == msg["messageId"] \
                    and (_parse(t.get("made_at")) or now) > now - DUPLICATE_WINDOW:
                #  review 2 of G26: the same id with ANOTHER message (another text, or another entity, which admit's
                #  key holds apart) is 409 (S-8), never the first task
                if t.get("digest") != call.digest:
                    raise Refused(409, "refused", "this message id was taken in with another message")
                return dict(t), False
        if msg.get("taskId") is not None:
            t = next((x for x in d["tasks"] if x.get("id") == msg["taskId"] and x.get("peer") == peer_id), None)
            if t is None:
                raise UNKNOWN
            if t.get("state") == "input_required":
                raise Refused(403, "refused", "refused: a task's requested input is given by a person (W2111 "
                                              "a2a.input), never by a peer")
            raise Refused(400, "unsupported_operation", "a further message on a task is not served: each task is "
                                                        "one proposal a person decides")
        if origin is not None and origin == d["origin"]:
            raise Refused(403, "refused", "refused: this message carries this instance's own origin (a cycle through "
                                          "peers)")
        if hops >= MAX_HOPS:
            raise Refused(403, "refused", f"refused: this message has passed {MAX_HOPS} or more hops")
        if _recent(d, now, "peer", peer_id) >= ORIGIN_CAP or (origin is not None and
                                                              _recent(d, now, "origin", origin) >= ORIGIN_CAP):
            raise Refused(429, "refused", f"too many tasks: at most {ORIGIN_CAP} a minute from one origin")
        if sum(1 for t in d["tasks"] if t.get("peer") == peer_id and not t.get("ended_at")) >= PENDING_CAP:
            raise Refused(429, "refused", f"too many tasks waiting: at most {PENDING_CAP} for one peer")
        if len(d["tasks"]) >= TOTAL_CAP:
            raise Refused(503, "refused", "the task store is full; nothing new is taken")
        rec = {"id": "task-" + secrets.token_hex(16), "peer": peer_id, "entity": call.entity,
               "context_id": msg.get("contextId") or ("ctx-" + secrets.token_hex(16)),
               "message_id": msg["messageId"], "digest": call.digest, "message": msg,
               "data_class": "peer_material", "origin": origin, "hops": hops, "state": "submitted",
               "approval_id": None, "approval_expires_at": None, "delegation": None, "job": None, "artifacts": [],
               "input": None, "made_at": _stamp(now), "changed_at": _stamp(now), "ended_at": None, "why": None}
        d["tasks"].append(rec)
        _write(d)
    return dict(rec), True


def _principal(entity: Any) -> Any:
    """The root's principal for a task: with sign-in off the platform (the Owner at the console); with it on, the
    account the entity is bound to (that person decides), or the platform (an administrator) for no entity."""
    from agentic_core.mcp import grants
    if entity is None or grants.signin_mode() != "on":
        return "platform"
    from agentic_core.auth import owner_ids
    ent = grants._entity(entity)
    acct = owner_ids.account_by_id(owner_ids.bound(ent)) if ent else None
    if not isinstance(acct, dict):
        raise Refused(403, "refused", "refused: the entity is bound to no person's account to decide this task")
    return acct


def terms(rec: Dict[str, Any], expires_at: str) -> Tuple[Any, Dict[str, Any]]:
    """(the principal, protocol.delegate's exact args) for this task: the person approves these words."""
    from agentic_core.interop import delegation as D
    principal = _principal(rec.get("entity"))
    label = principal if principal == "platform" else D.principal_of(principal)[0]
    scope = D.norm_scope({"protocols": ["A2A"], "operations": [OPERATION],
                          "entities": [rec["entity"]] if rec.get("entity") else [],
                          "data_classes": ["peer_material"]})
    ceilings = D.norm_ceilings(dict(CEILINGS), expires_at)
    return principal, D.root_args(label, rec["peer"], scope, ceilings, rec["digest"], expires_at)


async def file_for_a_person(task_id: str) -> Dict[str, Any]:
    """File the person's protocol.delegate approval for a task just taken in (a REQUEST: nothing runs on it)."""
    from agentic_core.ops import approvals
    exp = _stamp(_now() + datetime.timedelta(hours=APPROVAL_HOURS))
    with _locked() as d:
        rec = next((t for t in d["tasks"] if t.get("id") == task_id), None)
        if rec is None or rec.get("approval_id") or rec.get("state") != "submitted":
            return dict(rec or {})
        snapshot = dict(rec)
    try:
        _principal_v, args = terms(snapshot, exp)
        env = approvals.machine_environment()[0]
        p = approvals.payload_for("protocol.delegate", [snapshot["peer"]], environment=env, expires_at=exp, args=args)
        cid = (await approvals.file_approval(p, None, rationale="an A2A task a peer proposed: a person decides it"))[
            "cca_id"]
        why = None
    except (approvals.Refused, Refused) as r:
        cid, why = None, getattr(r, "reason", None) or getattr(r, "text", None) or "refused"
    with _locked() as d:
        rec = _own(d, snapshot["peer"], task_id)
        if cid:
            rec["approval_id"], rec["approval_expires_at"] = cid, exp
        else:
            rec["state"], rec["ended_at"], rec["why"] = "failed", _stamp(_now()), \
                f"no person's approval could be filed ({str(why)[:120]}); nothing runs"
        rec["changed_at"] = _stamp(_now())
        _save(d, rec)
        return dict(rec)


def _approval_status(cca_id: Any) -> Optional[str]:
    from agentic_core.api import change_control as CC
    c = CC._load_change(cca_id) if isinstance(cca_id, str) and CC._valid_cca_id(cca_id) else None
    return c.get("status") if isinstance(c, dict) else None


def _op(rec: Dict[str, Any], principal: Any) -> Dict[str, Any]:
    return {"protocol": "A2A", "operation": OPERATION, "ingress": "internal", "principal": principal,
            "peer_id": rec["peer"], "entity": rec.get("entity"), "delegation_id": rec.get("delegation"),
            "data_class": "peer_material", "payload_digest": rec["digest"], "client_key": rec["id"],
            "job_kind": JOB_KIND, "cost": {"budget_pence": 0, "work_units": 0}}


def take_up(task_id: str) -> Dict[str, Any]:
    """Act on the PERSON'S decision of a waiting task, if they have made one: rejected -> the task is rejected; approved
    -> the root delegation is issued on their exact approval and the task is admitted through the one order with it
    (the single-use delegation taken, the N04 job enqueued). Undecided -> nothing changes. Returns the record."""
    from agentic_core.interop import admit as AD, delegation as D
    with _locked() as d:
        rec = next((t for t in d["tasks"] if t.get("id") == task_id), None)
        if rec is None:
            raise UNKNOWN
        if rec.get("state") != "submitted" or rec.get("delegation") or not rec.get("approval_id"):
            return dict(rec)
        status = _approval_status(rec["approval_id"])
        if status == "rejected":
            rec["state"], rec["ended_at"], rec["changed_at"] = "rejected", _stamp(_now()), _stamp(_now())
            rec["why"] = "a person rejected it"
            _save(d, rec)
            return dict(rec)
        if status != "approved":
            return dict(rec)
        #  G86: a person's approval is single-use, and two readers may now act on it at once (the job's feeder and the
        #  peer's own read): the first marks the task as being taken up, and the second leaves it alone. A mark older
        #  than TAKING_SECONDS is a taker that died; the next one tries, and a spent approval then fails the task
        taking = _parse(rec.get("taking_at"))
        if taking is not None and _now() - taking < datetime.timedelta(seconds=TAKING_SECONDS):
            return dict(rec)
        rec["taking_at"] = _stamp(_now())
        _save(d, rec)
        snapshot = dict(rec)
    principal, args = terms(snapshot, snapshot["approval_expires_at"])
    try:
        root = D.issue_root(principal=principal, holder=args["holder"], scope=args["scope"],
                            ceilings=args["ceilings"], payload_digest=args["payload_digest"],
                            expires_at=args["expires_at"], approval_id=snapshot["approval_id"], executor=EXECUTOR)
    except D.Refused as r:
        return _fail(task_id, f"the person's approval could not be claimed ({str(r)[:160]})")
    with _locked() as d:
        rec = _own(d, snapshot["peer"], task_id)
        rec["delegation"], rec["changed_at"] = root["id"], _stamp(_now())
        _save(d, rec)
    adm = AD.admit(_op({**snapshot, "delegation": root["id"]}, principal))
    if isinstance(adm, AD.Refused):
        D.revoke(root["id"], by=EXECUTOR, why=f"its admission was refused at {adm.step}")
        return _fail(task_id, f"refused at {adm.step}")
    with _locked() as d:
        rec = _own(d, snapshot["peer"], task_id)
        rec["job"], rec["changed_at"] = adm.job, _stamp(_now())
        _save(d, rec)
        return dict(rec)


def _fail(task_id: str, why: str) -> Dict[str, Any]:
    with _locked() as d:
        rec = next(t for t in d["tasks"] if t.get("id") == task_id)
        if not rec.get("ended_at"):
            rec["state"], rec["ended_at"], rec["changed_at"], rec["why"] = ("failed", _stamp(_now()),
                                                                            _stamp(_now()), why[:200])
            _save(d, rec)
        return dict(rec)


# ── a peer's reads and its cancel ─────────────────────────────────────────────────────────────────────────────────
def get(peer_id: str, task_id: Any) -> Dict[str, Any]:
    """The caller's own task (the person's decision acted on first); another's, or none, is UNKNOWN."""
    with _locked() as d:
        rec = _own(d, peer_id, task_id)
    return take_up(rec["id"])


def listing(peer_id: str, params: Dict[str, Any]) -> Dict[str, Any]:
    """The caller's own tasks only, newest first, a page at a time."""
    with _locked() as d:
        mine = [dict(t) for t in d["tasks"] if t.get("peer") == peer_id]
    mine = [take_up(t["id"]) for t in reversed(mine)]
    if params.get("contextId"):
        mine = [t for t in mine if t.get("context_id") == params["contextId"]]
    if params.get("status"):
        mine = [t for t in mine if state_of(t) == params["status"]]
    start = int(params.get("pageToken") or 0)
    size = params["pageSize"]
    page = mine[start:start + size]
    nxt = str(start + size) if start + size < len(mine) else ""
    return {"tasks": [view(t) for t in page], "nextPageToken": nxt, "pageSize": size, "totalSize": len(mine)}


def cancel(peer_id: str, task_id: Any, *, by: str = "the peer's cancel") -> Dict[str, Any]:
    """End the caller's own task: its N04 job cancelled, its delegation revoked (both only narrow). A task already
    ended is not cancelable."""
    from agentic_core.interop import delegation as D
    from agentic_core.organism import jobs
    with _locked() as d:
        rec = _own(d, peer_id, task_id)
        if rec.get("ended_at") or state_of(rec) in T.TERMINAL:
            raise Refused(400, "task_not_cancelable", "the task has ended and cannot be cancelled")
        rec["state"], rec["ended_at"], rec["changed_at"], rec["why"] = ("canceled", _stamp(_now()), _stamp(_now()),
                                                                        by[:80])
        _save(d, rec)
    if rec.get("job"):
        jobs.cancel([rec["job"]], by)
    if rec.get("delegation"):
        try:
            D.revoke(rec["delegation"], by=EXECUTOR, why=by)
        except D.Refused:
            pass                                          # already revoked: it authorises nothing either way
    return rec


# ── the work's own steps (a runner's, each admitted and revalidated) ────────────────────────────────────────────
def admission(task_id: str) -> Any:
    """The task's admission read again (the same key and digest: admit's replay), or admit.Refused."""
    from agentic_core.interop import admit as AD
    with _locked() as d:
        rec = next((t for t in d["tasks"] if t.get("id") == task_id), None)
    if rec is None or not rec.get("delegation"):
        return AD.Refused("delegation", "the task has no person's delegation yet")
    return AD.admit(_op(rec, _principal(rec.get("entity"))))


def add_artifact(task_id: str, value: Any, data_class: str) -> Dict[str, Any]:
    """Put an artifact this platform made on a task, for its peer: its data class declared, and refused when barred
    from leaving (data_class.preflight: religion, care and health, children's education, legal, peer material ...);
    revalidated through the one order first (admit.run)."""
    from agentic_core.ai import data_class as dc
    from agentic_core.interop import admit as AD
    art = T.artifact(value)
    adm = admission(task_id)
    if isinstance(adm, AD.Refused):
        raise Refused(adm.status, "refused", f"refused at {adm.step}")
    pf = dc.preflight(f"peer:{adm.peer_id}", data_class)
    if not pf.get("send"):
        raise Refused(403, "refused", "refused: that data class never leaves this platform")

    def put() -> Dict[str, Any]:
        with _locked() as d:
            rec = _own(d, adm.peer_id, task_id)
            if len(rec["artifacts"]) >= T.LIMITS["artifacts"]:
                raise Refused(413, "refused", "a task holds at most 16 artifacts")
            rec["artifacts"].append({**art, "metadata": {**(art.get("metadata") or {}), "ws_data_class": data_class}})
            rec["changed_at"] = _stamp(_now())
            _save(d, rec)
            return dict(rec)
    out = AD.run(adm, put, presented_peer=adm.peer_id)
    #  G32 (W3309): the task's event log names the artifact as it is put (a stream's order is the order of the acts)
    from agentic_core.interop.a2a import stream as ST
    return ST.observe(task_id) or out


async def model_step(task_id: str, text: str, agent: str = "a2a.task") -> Dict[str, Any]:
    """A step of a task that would ask a model: ONLY through the gateway (after W2909: its pre-gate, the run, its
    post-gate), the task's material fenced as peer_material (the fence's mark rides the text), the one per-domain rule
    read at the call (data_class.by_rule), no recall, revalidated first. In this tree the gateway refuses peer material
    before any model (G19), so no model is reached."""
    from agentic_core.interop import admit as AD
    adm = admission(task_id)
    if isinstance(adm, AD.Refused):
        return {"ran": False, "why": f"refused at {adm.step}"}
    return await ask_gateway(adm, text, agent)


async def ask_gateway(adm: Any, text: str, agent: str) -> Dict[str, Any]:
    """The one model step of an admitted peer act (A2A's task, and G86's AG-UI run): see model_step. Kept on the platform
    whatever is switched (kept_here), so no outside call is made, and none is held in the spend ledger, for a peer."""
    from agentic_core.ai import data_class as dc
    from agentic_core.ai.gateway import gateway
    from agentic_core.interop import admit as AD
    r = AD.revalidate(adm, presented_peer=adm.peer_id)
    if r is not None:
        return {"ran": False, "why": f"refused at {r.step}"}
    from agentic_core.ai import forecast_rule as _fr3037
    fenced = dc.peer_fenced(text)                          # the fence's mark rides the text: the gateway reads it
    try:
        #  the one per-domain rule at the call (by_rule), no recall, and no person's typed text: the peer wrote it
        #  G149 (FU-3037) - what the peer asks is read by the forecast-figure rule at the gateway's one point
        with dc.kept_here(KEPT_HERE), dc.by_rule([], fenced), _fr3037.asking(text):
            out = await gateway.query_meta(fenced, agent=agent, augment=False, user_text=None)
    except dc.PeerMaterialRefused as e:
        AD.evidence(adm, "model_refused:peer_material")
        return {"ran": False, "why": str(e)}
    return {"ran": True, "out": out}


# ── G86 (FU-2851): the a2a.task job's runner and its feeder ─────────────────────────────────────────────────────────
def feed() -> List[Dict[str, Any]]:
    """On a beat, with the Owner's switch on: every task a person has decided is taken up (rejected, or admitted with
    their delegation, which enqueues its job), and each task whose job ended without it is ended. Names no payload: a
    task's job is enqueued by the one admission order only."""
    with _locked() as d:
        ids = [t["id"] for t in d["tasks"] if t.get("state") == "submitted" and not t.get("ended_at")]
    for tid in ids:
        try:
            _settle(take_up(tid))
        except Exception:                                # noqa: BLE001 - one task not read never holds up the others
            continue
    return []


def _settle(rec: Dict[str, Any]) -> None:
    """End a task whose job ended without its runner saying so (cancelled, abandoned, stopped): the task then stops
    counting as one of its peer's waiting tasks, and its stream says how it ended."""
    if rec.get("ended_at") or not rec.get("job"):
        return
    j = _job(rec["job"])
    if j is None or j["state"] in ("queued", "leased"):
        return
    from agentic_core.interop.a2a import stream as ST
    if j["state"] == "done":
        _ended(rec["id"])
    else:
        _fail(rec["id"], "its job ended: " + str(j.get("reason") or "no reason given"))
    ST.observe(rec["id"])


def _ended(task_id: str) -> None:
    with _locked() as d:
        rec = next(t for t in d["tasks"] if t.get("id") == task_id)
        if not rec.get("ended_at"):
            rec["ended_at"] = rec["changed_at"] = _stamp(_now())
            _save(d, rec)


def _text(rec: Dict[str, Any]) -> str:
    """The task's message as text (its text parts): given to the gateway only, fenced as peer material."""
    return "\n".join(str(p.get("text")) for p in (rec.get("message") or {}).get("parts") or []
                     if isinstance(p, dict) and isinstance(p.get("text"), str))


async def run_job(job: Dict[str, Any], check: Any) -> str:
    """The a2a.task runner (see the module): one admitted task, found by the delegation its job names. Any failure ends
    the task as FAILED and is the job's failure; nothing is retried here."""
    from agentic_core.interop import delegation as D
    from agentic_core.interop.a2a import stream as ST
    with _locked() as d:
        rec = next((dict(t) for t in d["tasks"] if t.get("delegation")
                    and t.get("delegation") == job.get("commission_id")), None)
    if rec is None or rec.get("job") not in (None, job.get("id")):
        raise Refused(409, "refused", "no task names this job")
    tid = rec["id"]
    try:
        check()
        D.carried(job)
        if rec.get("state") != "submitted" or rec.get("ended_at"):
            raise Refused(409, "refused", "the task has ended or waits for a person")
        ST.observe(tid)
        #  G190 (FU-3610) - help first, for the person behind the peer (agentic_core/help_first.py): the platform's own
        #  reviewed words, nothing made from the peer's; where they say it plainly, nothing else is asked or answered
        from agentic_core import help_first
        helped, only = help_first.beside_text(_text(rec))
        if helped:
            add_artifact(tid, {"artifactId": "help", "name": "help first", "parts": [{"text": helped}]}, NOTICE_CLASS)
        if only:
            _ended(tid)
            return f"{tid}: answered"
        check(tool_calls=1)
        out = await model_step(tid, _text(rec))
        check(tool_calls=1)
        if not out["ran"]:
            add_artifact(tid, {"artifactId": "notice", "name": "not answered", "parts": [{"text": NOT_ASKED}]},
                         NOTICE_CLASS)
            raise Refused(403, "refused", str(out["why"]))
        answer = str((out.get("out") or {}).get("output") or "")
        try:
            add_artifact(tid, {"artifactId": "answer", "name": "answer", "parts": [{"text": answer}]}, ANSWER_CLASS)
        except Refused:
            raise Refused(403, "refused", KEPT_ANSWER) from None
        _ended(tid)
        return f"{tid}: answered"
    except BaseException as e:                            # a stop, a limit or the process ending is an ending too
        _fail(tid, str(getattr(e, "text", None) or getattr(e, "reason", None) or e.__class__.__name__))
        ST.observe(tid)
        raise


# ── input-required: a person's answer only ──────────────────────────────────────────────────────────────────────
def input_args(rec: Dict[str, Any], question: str) -> Dict[str, Any]:
    return {"task_id": rec["id"], "task_digest": rec["digest"], "question_sha256": T.digest(question)}


async def require_input(task_id: str, question: str) -> Dict[str, Any]:
    """The work asks for input: the task moves to INPUT_REQUIRED and a W2111 a2a.input approval is filed for a
    person (the entity's owner; the Owner at the console with sign-in off). The question is this platform's own."""
    from agentic_core.ops import approvals
    with _locked() as d:
        rec = next((t for t in d["tasks"] if t.get("id") == task_id), None)
        if rec is None:
            raise UNKNOWN
        if not rec.get("delegation") or rec.get("ended_at"):
            raise Refused(409, "refused", "only a task a person admitted, still running, asks for input")
        snapshot = dict(rec)
    exp = _stamp(_now() + datetime.timedelta(hours=APPROVAL_HOURS))
    env = approvals.machine_environment()[0]
    args = input_args(snapshot, question)
    p = approvals.payload_for("a2a.input", [task_id], environment=env, expires_at=exp, args=args)
    cid = (await approvals.file_approval(p, None, rationale="an A2A task asks for input: a person gives it"))["cca_id"]
    with _locked() as d:
        rec = _own(d, snapshot["peer"], task_id)
        rec["state"], rec["changed_at"] = "input_required", _stamp(_now())
        rec["input"] = {"approval_id": cid, "question": str(question)[:2000], "answer": None}
        _save(d, rec)
        return dict(rec)


def give_input(task_id: str, *, approval_id: Any, answer: str, executor: str = EXECUTOR) -> Dict[str, Any]:
    """A PERSON'S answer to an input-required task: their a2a.input approval claimed exactly (a person's decision,
    this task, this question; single use); never a peer's, a model's, a loop's or a machine's."""
    from agentic_core.ops import approvals
    with _locked() as d:
        rec = next((t for t in d["tasks"] if t.get("id") == task_id), None)
        if rec is None or rec.get("state") != "input_required" or not rec.get("input"):
            raise Refused(409, "refused", "the task is not waiting for input")
        snapshot = dict(rec)
    if approval_id != snapshot["input"]["approval_id"]:
        raise Refused(403, "refused", "refused: the input is given on the task's own a2a.input approval")
    args = input_args(snapshot, snapshot["input"]["question"])
    env = approvals.machine_environment()[0]
    try:
        approvals.claim_exact({"action_id": "a2a.input", "targets": [task_id], "args": args,
                               "approval_id": approval_id,
                               "digest": approvals.execution_digest("a2a.input", [task_id], args, env),
                               "executor": executor})
    except approvals.Refused as r:
        raise Refused(403, "refused", f"refused: {r.code}: {r.reason}") from None
    with _locked() as d:
        rec = _own(d, snapshot["peer"], task_id)
        rec["state"], rec["changed_at"] = "submitted", _stamp(_now())
        rec["input"] = {**rec["input"], "answer": str(answer)[:4000], "answered_at": _stamp(_now()),
                        "answer_data_class": "person_entered"}
        _save(d, rec)
        return dict(rec)
