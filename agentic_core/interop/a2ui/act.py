"""G97 (FU-2911; AP-22, P17.21) - AN A2UI ACTION THAT ACTS GOES THROUGH THE ONE ADMISSION ORDER, NEVER AROUND IT.

ACTS is the whole list of A2UI actions that perform an operation. It is not the page registry (rules.json: ids that
open a page and execute nothing), and the platform's own surfaces cannot name one: an acting id is unmapped there
(validate.py). There is one: peer.acknowledge, on a surface an A2A peer sent with its task (remote.py). It puts one
fixed artifact on that peer's own task, for the peer to read when it next asks: a person read this. Nothing is sent, and
nothing of the person is in it.

press(task_id, action, user) is the only way in, for the person the task waits for (person_for: the entity's owner,
or an administrator for a task of no entity; with sign-in off, the one person at the console). In order:
  1. the task is that person's, taken up on their approval and not ended; the surface is checked AGAIN, now, and names
     the action;
  2. the first press files a W2111 protocol.delegate for exactly this act (its digest: the action, the task, the task's
     digest, the surface's messages). It does nothing else: the person decides it in Change Control;
  3. the next press, once they approved, claims it into a single-use root delegation and asks admit.admit(): protocol
     A2A, operation a2ui.act, ingress internal, the person the principal, the peer the holder. The peer's trust must name
     a2ui.act, so a peer approved without it never gets one (asked before anything is filed, and again as the step runs). The delegation is the operation's clearance;
  4. the step runs inside admit.run(), which reads the whole order again first.
perform() refuses a step called with anything but an Admitted for this very act. No model, loop, peer or machine is a
principal here (delegation.principal_of). Nothing here connects, listens, pays, approves or reaches a model."""
from __future__ import annotations

import datetime
from typing import Any, Callable, Dict, Tuple

OPERATION = "a2ui.act"
PROTOCOL = "A2A"
EXECUTOR = "interop.a2ui"
DATA_CLASS = "platform_metadata"                 # what the act carries: the platform's own fixed words
CEILINGS = {"budget_pence": 0, "work_units": 0, "depth_left": 0, "fanout_left": 0}


class Refused(Exception):
    """Nothing was done: an HTTP status and a fixed sentence."""

    def __init__(self, status: int, why: str) -> None:
        super().__init__(why)
        self.status = status


NOT_YOURS = "refused: no task by that id waits for you"


def _acknowledge(task: Dict[str, Any], digest: str) -> Any:
    from agentic_core.interop.a2a import tasks
    return tasks.add_artifact(task["id"], {"artifactId": "a2ui-ack-" + digest[:16], "name": "Acknowledged",
                                           "parts": [{"text": "A person read this."}]}, DATA_CLASS)


#  action id -> its fixed label and its step (called only by perform)
ACTS: Dict[str, Dict[str, Any]] = {
    "peer.acknowledge": {"label": "Tell the sender it was read", "step": _acknowledge},
}


def names() -> Tuple[str, ...]:
    return tuple(ACTS)


def person_for(task: Dict[str, Any], user: Any) -> Any:
    """The principal for this task, when this caller is the person it waits for; else Refused as no task at all."""
    from agentic_core.auth import core, owner_ids
    from agentic_core.interop import delegation as D
    from agentic_core.mcp import grants
    if grants.signin_mode() != "on":
        return D.PLATFORM
    acct = owner_ids.account_by_id(owner_ids.account_id_of(user)) if isinstance(user, dict) else None
    if not isinstance(acct, dict) or core.is_reviewer(acct):
        raise Refused(404, NOT_YOURS)
    ent = task.get("entity")
    if ent is None:
        if acct.get("role") != "admin":
            raise Refused(404, NOT_YOURS)
        return D.PLATFORM
    if D.entity_refusal(ent, acct) or not owner_ids.is_owner(acct, grants._entity(ent)):
        raise Refused(404, NOT_YOURS)
    return acct


def task_for(task_id: Any, user: Any) -> Tuple[Dict[str, Any], Any]:
    """(the task, its principal) for the person it waits for.

    Batch 3 review (W1737's read census): a read, and so it writes nothing. tasks._locked() made the store and its
    origin id on a first read and stamped the lock file on every one, so GET /api/v1/a2ui/arrivals/{id} wrote. The
    store is read whole as it stands (atomic_write_json replaces it whole, so a read never sees half of one); with no
    store there is no task, and nothing is made."""
    from agentic_core.interop.a2a import tasks
    d = tasks._read() if tasks.store_path().exists() else {"tasks": []}
    rec = next((dict(t) for t in d["tasks"] if isinstance(t, dict) and t.get("id") == task_id), None)
    if rec is None:
        raise Refused(404, NOT_YOURS)
    return rec, person_for(rec, user)


MOST_LISTED = 50
SAID_WAITS = "It waits for your decision in Change Control. Nothing runs until you approve it."
SAID_TAKEN = "You approved it, and it has not ended."
SAID_ENDED = "It has ended."


def waiting_for(user: Any) -> Dict[str, Any]:
    """The tasks outside parties sent that are this person's (person_for, task by task), newest first: platform facts and
    fixed sentences only, never a word the sender wrote; carries_view says that a view came with it, not what is in it.
    A read, as task_for is: nothing is made or written."""
    from agentic_core.interop.a2a import tasks
    from agentic_core.interop.a2ui import remote
    rows = []
    for t in (tasks._read() if tasks.store_path().exists() else {"tasks": []})["tasks"]:
        if not isinstance(t, dict):
            continue
        try:
            person_for(t, user)
        except Refused:
            continue
        rows.append({"task_id": t["id"], "peer": t["peer"], "entity": t.get("entity"), "made_at": t.get("made_at"),
                     "waits": not t.get("delegation") and not t.get("ended_at"),
                     "said": SAID_ENDED if t.get("ended_at") else SAID_TAKEN if t.get("delegation") else SAID_WAITS,
                     "carries_view": remote.a2ui_messages(t.get("message")) is not None})
    rows.sort(key=lambda r: str(r["made_at"]), reverse=True)
    #  review of G168: past the most listed, each sender's newest come first, so one that sends many hides no other's
    nth: Dict[str, int] = {}
    order = []
    for r in rows:
        nth[r["peer"]] = nth.get(r["peer"], 0) + 1
        order.append(nth[r["peer"]])
    kept = sorted(sorted(range(len(rows)), key=lambda i: order[i])[:MOST_LISTED])
    return {"tasks": [rows[i] for i in kept], "total": len(rows)}


def act_digest(task: Dict[str, Any], action: str) -> str:
    """The sha256 of the exact act: this action, on this surface, of this task."""
    from agentic_core.interop.a2a import types as T
    from agentic_core.interop.a2ui import remote
    return T.digest({"act": action, "task": task["id"], "task_digest": task["digest"],
                     "messages": remote.a2ui_messages(task["message"])})


def terms(task: Dict[str, Any], principal: Any, digest: str, expires_at: str) -> Dict[str, Any]:
    """protocol.delegate's exact args for this act: the words the person approves."""
    from agentic_core.interop import delegation as D
    label = principal if principal == D.PLATFORM else D.principal_of(principal)[0]
    scope = D.norm_scope({"protocols": [PROTOCOL], "operations": [OPERATION], "data_classes": [DATA_CLASS],
                          "entities": [task["entity"]] if task.get("entity") else []})
    return D.root_args(label, task["peer"], scope, D.norm_ceilings(dict(CEILINGS), expires_at), digest, expires_at)


def _keep(task: Dict[str, Any], action: str, **change: Any) -> None:
    from agentic_core.interop.a2a import tasks
    with tasks._locked() as d:
        rec = tasks._own(d, task["peer"], task["id"])
        rec.setdefault("a2ui_acts", {}).setdefault(action, {}).update(change)
        tasks._save(d, rec)


def perform(adm: Any, action: str, task: Dict[str, Any], digest: str) -> Any:
    """Run the action's step, inside admit.run() (revalidated first). Anything but an Admitted of this very act is
    refused and nothing runs: there is no other call of a step."""
    from agentic_core.interop import admit as AD
    if not (isinstance(adm, AD.Admitted) and adm.op.get("protocol") == PROTOCOL
            and adm.op.get("operation") == OPERATION and adm.digest == digest and adm.peer_id == task["peer"]):
        raise Refused(403, "refused: an A2UI action acts only as admitted by the one admission order; nothing was done")
    step: Callable[..., Any] = ACTS[action]["step"]
    try:
        return AD.run(adm, lambda: step(task, digest), presented_peer=task["peer"])
    except AD.Refused as r:
        raise Refused(r.status, f"refused at {r.step}; nothing was done") from None


async def press(task_id: Any, action: Any, user: Any) -> Dict[str, Any]:
    """One press of an acting button (see the module): {"done", "waiting", "approval_id", "said"}, or Refused."""
    from agentic_core.interop import admit as AD, delegation as D, peers
    from agentic_core.interop.a2a import tasks
    from agentic_core.interop.a2ui import remote
    from agentic_core.ops import approvals
    if action not in ACTS:
        raise Refused(404, "refused: not an action that acts")
    task, principal = task_for(task_id, user)
    if not task.get("delegation") or task.get("ended_at"):
        raise Refused(409, "refused: only a task you approved, still open, takes an action")
    got = remote.from_a2a(task["message"])
    if not got or not got["ok"] or all(a["action"] != action for a in got["actions"]):
        raise Refused(409, "refused: the sender's view is not one this platform draws with that action")
    #  asked before anything is filed: a person is never asked to approve what the peer's trust does not allow (the
    #  order reads it again when the step runs)
    if peers.trust_refusal(peers.peer(task["peer"]), PROTOCOL, OPERATION):
        raise Refused(403, f"refused: the sender's approval does not name {OPERATION}, or it takes no work now")
    digest = act_digest(task, action)
    kept = (task.get("a2ui_acts") or {}).get(action) or {}
    if kept.get("done_at"):
        return {"done": True, "waiting": False, "approval_id": kept.get("approval_id"), "said": "Already done."}
    status = tasks._approval_status(kept.get("approval_id"))
    stale = (tasks._parse(kept.get("expires_at")) or tasks._now()) <= tasks._now()
    if status == "rejected":
        raise Refused(403, "refused: you turned this action down; nothing was done")
    if status is None or stale:
        exp = tasks._stamp(tasks._now() + datetime.timedelta(hours=tasks.APPROVAL_HOURS))
        p = approvals.payload_for(D.ACTION, [task["peer"]], environment=approvals.machine_environment()[0],
                                  expires_at=exp, args=terms(task, principal, digest, exp))
        try:
            cid = (await approvals.file_approval(p, None, rationale="an action on a view an A2A peer sent: a person "
                                                                    "decides it"))["cca_id"]
        except approvals.Refused as r:
            raise Refused(409, f"refused: no approval could be filed ({r.code}); nothing was done") from None
        _keep(task, action, approval_id=cid, expires_at=exp)
        return {"done": False, "waiting": True, "approval_id": cid,
                "said": "Nothing is done yet. Decide it in Change Control, then press again."}
    if status != "approved":
        return {"done": False, "waiting": True, "approval_id": kept["approval_id"],
                "said": "Nothing is done yet. It waits for your decision in Change Control."}
    a = terms(task, principal, digest, kept["expires_at"])
    try:
        root = D.issue_root(principal=principal, holder=a["holder"], scope=a["scope"], ceilings=a["ceilings"],
                            payload_digest=digest, expires_at=a["expires_at"], approval_id=kept["approval_id"],
                            executor=EXECUTOR)
    except D.Refused as r:
        raise Refused(403, f"refused: your approval could not be used ({str(r)[:160]}); nothing was done") from None
    adm = AD.admit({"protocol": PROTOCOL, "operation": OPERATION, "ingress": "internal", "principal": principal,
                    "peer_id": task["peer"], "entity": task.get("entity"), "delegation_id": root["id"],
                    "data_class": DATA_CLASS, "payload_digest": digest, "client_key": kept["approval_id"],
                    "cost": {"budget_pence": 0, "work_units": 0}})
    if isinstance(adm, AD.Refused):
        D.revoke(root["id"], by=EXECUTOR, why=f"its admission was refused at {adm.step}")
        _keep(task, action, approval_id=None, expires_at=None)       # spent: the next press asks the person again
        raise Refused(adm.status, f"refused at {adm.step}; nothing was done")
    try:
        perform(adm, action, task, digest)
    except (Refused, tasks.Refused) as r:
        _keep(task, action, approval_id=None, expires_at=None)
        raise Refused(r.status, str(r)) from None
    _keep(task, action, done_at=tasks._stamp(tasks._now()))
    return {"done": True, "waiting": False, "approval_id": kept["approval_id"],
            "said": "Done. The sender sees it when it next reads its task."}
