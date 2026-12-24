"""W3303 (AP-04, P17.4; merged round G19) - THE DELEGATION RECORD: attenuation, revocation, and a person at the root.

THE ONE LEDGER (integration I6). A delegation is a record of kind KIND ("protocol_delegation") in the one grant and
delegation ledger, agentic_core/mcp/grants.py's data_path("mcp", "grants.json"), written under its store_lock with an
atomic write; no second ledger exists (the design's delegations.jsonl is not made). A record is never deleted: revoking
stamps it, and an erasure of its principal's account marks it (grants.erase_person reads account_id on every record).

A record: {id ("dlg-" + 32 hex), kind, parent (None for a root), root, chain (the ids from the root to this one),
depth (a root is 1), principal ("platform" or "account:<id>"), account_id, holder ("agent:<name>", a peer id or an
entity id), scope {protocols, operations, entities, data_classes}, ceilings {budget_pence, work_units, depth_left,
fanout_left, deadline}, payload_digest (the RFC 8785 sha256 of the exact act it authorises), single_use, used_at,
used_key, expires_at (at most 24 hours), approval_id, made_at, signin_mode, revoked_at, revoked_by, revoked_why}.

A ROOT (issue_root) is ONE PERSON'S EXACT APPROVAL, protocol.delegate (W2111 item 10: MEDIUM, filed as config_major,
single use, at most 24 hours), claimed by ops/approvals.py claim_exact over the root's own words (root_args): the
principal, the holder, the scope, the ceilings, the digest and the expiry. A root with no approval is refused, the
principal "platform" included (decision C6, OD-P1 ruled no: no standing delegation is built). A root's principal is a
person's account (with sign-in on, the very person who approved it) or "platform" (the one person at the console with
sign-in off, or an administrator's approval with sign-in on); a model, a loop principal, the biobus or any machine
name, a peer, an MCP client, a child's account or an unknown name is never a principal.

A CHILD (issue) narrows its parent and never widens it: every list of its scope a subset of the parent's, every ceiling
at most the parent's, its deadline and expiry no later, its digest the same (one exact act), its holder on no link of the
chain (no cycle), its depth at most MAX_DEPTH (3), and its fan-out paid from the parent's remaining fan-out: a child
that may itself make k children costs its parent 1 + k, taken in the same locked write (two children cannot each take
the parent's whole fan-out). Only the parent's holder makes a child of it. No AI, peer or anyone widens a delegation,
re-delegates beyond it or extends an expiry: no function here does any of these.

GRANTS ARE NOT DELEGABLE (S-10). An entity in a scope is one the root's principal OWNS (owner_ids.is_owner, never may(),
never admin_reach): a customer business's entity is in scope only when it is bound to the principal's own account, so
an administrator's access grant (BM-03) never reaches a delegation; with "platform" as the principal no customer entity
is ever in scope. Children cannot be delegators or delegates: a child's account is never a principal, and an entity
bound to a child's account is never a holder.

CHECK AT EXECUTION (check): the whole chain read from the ledger at every call (never at enqueue only, never cached):
each link present, not revoked, not expired and before its deadline; the root's principal re-read; the effective scope
the intersection of every link's; the act's digest the delegation's exactly (a one-byte change is refused); the scoped
stop (stop.py). REVOCATION (revoke) stamps the record, bumps the revocation epoch and cancels at once every queued or
running N04 job whose chain holds it (jobs.cancel); a running job's next checkpoint or side effect reads the chain again
and is refused (measured in the guard: within 2 s).

Nothing here listens, connects, launches or reaches a model, and nothing here approves anything."""
from __future__ import annotations

import datetime
import re
import secrets
from typing import Any, Dict, Iterable, List, Optional, Tuple

KIND = "protocol_delegation"
ACTION = "protocol.delegate"
EXECUTOR = "interop.delegation"
MAX_DEPTH = 3
MAX_HOURS = 24
MAX_FANOUT = 16
PLATFORM = "platform"
PROTOCOLS = ("A2A", "AG_UI", "ACP_CLIENT", "ACP_COMMERCE", "AP2", "MCP")
SCOPE_KEYS = ("protocols", "operations", "entities", "data_classes")
CEILING_INTS = ("budget_pence", "work_units", "depth_left", "fanout_left")
DLG_ID = re.compile(r"^dlg-[0-9a-f]{32}\Z")
AGENT = re.compile(r"^agent:[a-z][a-z0-9_.-]{0,47}\Z")
PEER = re.compile(r"^peer-[0-9a-f]{32}\Z")
ENTITY = re.compile(r"^vsb-[0-9a-f]{10}\Z")
OPERATION = re.compile(r"^[a-z][a-z0-9_./-]{0,63}\Z")
ACCOUNT_LABEL = "account:"
DIGEST = re.compile(r"^[0-9a-f]{64}\Z")
NOT_DELEGABLE = ("refused: an entity is in a delegation's scope only when the root's principal owns it; a customer "
                 "business reached only through an administrator's access grant is never delegable (S-10)")


class Refused(ValueError):
    """A fixed sentence naming why; nothing was written (or, for a child, nothing was taken from its parent)."""


def _now() -> datetime.datetime:
    return datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0)


def _stamp(t: datetime.datetime) -> str:
    return t.strftime("%Y-%m-%dT%H:%M:%SZ")


def _parse(s: Any) -> Optional[datetime.datetime]:
    try:
        return datetime.datetime.strptime(str(s), "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=datetime.timezone.utc)
    except ValueError:
        return None


def _ledger():
    from agentic_core.mcp import grants
    return grants


def rows() -> List[Dict[str, Any]]:
    """Every delegation record, revoked ones included (StoreUnavailable when the ledger cannot be read whole)."""
    return [r for r in _ledger().read() if r.get("kind") == KIND]


# ── who may be a principal, and who a holder ──────────────────────────────────────────────────────────────────────

def _not_a_principal(text: str) -> str:
    return f"refused: {text} is never a root's principal; only a person's account or the platform (a person's own " \
           f"approval) is"


def principal_of(principal: Any) -> Tuple[str, Optional[Dict[str, Any]]]:
    """(the principal's label, its account re-read now or None for the platform), or Refused."""
    from agentic_core.auth import core, loop_principals, owner_ids
    from agentic_core.ops import approvals
    if principal == PLATFORM:
        return PLATFORM, None
    if isinstance(principal, str):
        from agentic_core.model_tag import MODEL_ID
        if PEER.match(principal) or principal.startswith("peer"):
            raise Refused(_not_a_principal("a peer"))
        if principal.startswith(("grant-", "mcp")) or "mcp_client" in principal:
            raise Refused(_not_a_principal("an MCP client"))
        if principal in approvals.MACHINE_NAMES or principal.startswith(("biobus", "system", "loop")):
            raise Refused(_not_a_principal("the biobus, a loop or a machine"))
        if principal.startswith(("model", "ai:", "agent:")) or MODEL_ID.search(principal):
            raise Refused(_not_a_principal("a model or an agent"))
        raise Refused(_not_a_principal("a name"))
    if not isinstance(principal, dict):
        raise Refused(_not_a_principal("that"))
    if str(principal.get("kind") or "") in ("model", "ai", "agent", "peer", "mcp_client", "loop", "machine",
                                            "biobus"):
        raise Refused(_not_a_principal(f"a {principal.get('kind')}"))
    acct = owner_ids.account_by_id(owner_ids.account_id_of(principal))
    if not isinstance(acct, dict):
        raise Refused(_not_a_principal("an account that does not exist now"))
    if loop_principals.is_loop_principal(acct) or loop_principals.is_loop_principal(principal):
        raise Refused(_not_a_principal("a loop principal"))
    if core.is_child_account(acct) or core.is_child_account(principal):
        raise Refused("refused: a child's account is never a delegator or a delegate")
    return ACCOUNT_LABEL + str(owner_ids.account_id_of(acct) or owner_ids.account_id_of(principal)), acct


def _entity_bound_to_child(ent: Dict[str, Any]) -> bool:
    from agentic_core.auth import core, owner_ids
    acct = owner_ids.account_by_id(owner_ids.bound(ent))
    return isinstance(acct, dict) and core.is_child_account(acct)


def holder_refusal(holder: Any) -> Optional[str]:
    """Why this holder may not hold a delegation now, or None: an internal agent, a current peer, or an entity that is
    not a child's. An account (a person's, or a child's) is never a holder."""
    if not isinstance(holder, str):
        return "refused: a holder is an internal agent (agent:<name>), a peer id or an entity id"
    if AGENT.match(holder):
        return None
    if PEER.match(holder):
        from agentic_core.interop import peers
        return None if peers.peer(holder) is not None else "refused: that peer is not a current caller on the list"
    if ENTITY.match(holder):
        ent = _ledger()._entity(holder)
        if ent is None:
            return "refused: no entity by that id"
        if _entity_bound_to_child(ent):
            return "refused: a child's account is never a delegator or a delegate"
        return None
    return "refused: a holder is an internal agent (agent:<name>), a peer id or an entity id"


def entity_refusal(vid: Any, account: Optional[Dict[str, Any]]) -> Optional[str]:
    """S-10: why this entity may not be in a scope whose principal is this account (None for the platform), or None.
    Ownership only (is_owner, never may() or admin_reach); a customer business's entity only when bound to the
    principal's own account."""
    from agentic_core.auth import owner_ids
    if not isinstance(vid, str) or not ENTITY.match(vid):
        return "refused: an entity in a scope is an entity id"
    ent = _ledger()._entity(vid)
    if ent is None:
        return "refused: no entity by that id"
    if owner_ids.is_customer_entity(vid):
        own = owner_ids.account_id_of(account) if isinstance(account, dict) else None
        if not own or owner_ids.bound(ent) != own:
            return NOT_DELEGABLE
        return None
    if _ledger().signin_mode() == "on" and not owner_ids.is_owner(account, ent):
        return NOT_DELEGABLE
    if _entity_bound_to_child(ent):
        return "refused: a child's account is never a delegator or a delegate"
    return None


# ── the shapes ────────────────────────────────────────────────────────────────────────────────────────────────────

def _list(v: Any, pattern: "re.Pattern[str]", allowed: Optional[Iterable[str]] = None) -> List[str]:
    if not isinstance(v, (list, tuple)):
        raise Refused("refused: each part of a scope is a list")
    out = []
    for x in v:
        if not isinstance(x, str) or not pattern.match(x) or (allowed is not None and x not in allowed):
            raise Refused("refused: a scope names only protocols, operations, entities and data classes this platform "
                          "names")
        if x not in out:
            out.append(x)
    return sorted(out)


def norm_scope(scope: Any) -> Dict[str, List[str]]:
    from agentic_core.ai import data_class
    if not isinstance(scope, dict) or set(scope) - set(SCOPE_KEYS):
        raise Refused("refused: a scope is {protocols, operations, entities, data_classes}")
    return {"protocols": _list(scope.get("protocols") or [], re.compile(r"^[A-Z][A-Z0-9_]{1,20}\Z"), PROTOCOLS),
            "operations": _list(scope.get("operations") or [], OPERATION),
            "entities": _list(scope.get("entities") or [], ENTITY),
            "data_classes": _list(scope.get("data_classes") or [], re.compile(r"^[a-z_]{2,40}\Z"),
                                  tuple(data_class.CLASSES))}


def norm_ceilings(c: Any, expires_at: str) -> Dict[str, Any]:
    if not isinstance(c, dict) or set(c) - set(CEILING_INTS + ("deadline",)):
        raise Refused("refused: ceilings are {budget_pence, work_units, depth_left, fanout_left, deadline}")
    out: Dict[str, Any] = {}
    for k in CEILING_INTS:
        v = c.get(k, 0)
        if isinstance(v, bool) or not isinstance(v, int) or v < 0:
            raise Refused(f"refused: the ceiling {k} is a whole number")
        out[k] = v
    if out["depth_left"] > MAX_DEPTH - 1 or out["fanout_left"] > MAX_FANOUT:
        raise Refused(f"refused: a chain is at most {MAX_DEPTH} deep, and a fan-out at most {MAX_FANOUT}")
    dl = _parse(c.get("deadline", expires_at))
    exp = _parse(expires_at)
    if dl is None or exp is None or dl > exp:
        raise Refused("refused: a deadline is a UTC instant no later than the delegation's expiry")
    out["deadline"] = _stamp(dl)
    return out


def root_args(principal: str, holder: str, scope: Dict[str, Any], ceilings: Dict[str, Any], payload_digest: str,
              expires_at: str) -> Dict[str, Any]:
    """The args of the protocol.delegate approval a person decides, exactly: any difference at the claim is refused."""
    return {"principal": principal, "holder": holder, "scope": scope, "ceilings": ceilings,
            "payload_digest": payload_digest, "expires_at": expires_at, "single_use": True}


def _expiry(expires_at: Any, now: datetime.datetime) -> str:
    exp = _parse(expires_at)
    if exp is None or exp <= now or exp > now + datetime.timedelta(hours=MAX_HOURS):
        raise Refused(f"refused: a delegation expires within {MAX_HOURS} hours (nothing stands longer, OD-P1)")
    return _stamp(exp)


def _append(rec: Dict[str, Any]) -> Dict[str, Any]:
    from agentic_core.config import store_lock
    from agentic_core.interop import ledger_ends
    p = _ledger().ledger_path()
    with store_lock(p):
        led = ledger_ends.load(p)
        led.append(rec)
        ledger_ends.save(p, led)
    return dict(rec)


def issue_root(*, principal: Any, holder: Any, scope: Any, ceilings: Any, payload_digest: Any, expires_at: Any,
               approval_id: Any, executor: Any = EXECUTOR) -> Dict[str, Any]:
    """A root delegation, made only on a person's exact approval (protocol.delegate) of these very words. Refused
    (nothing written, the approval not spent) for any rule above; the approval's own refusals (not a person, not this
    act, used, expired, the executor the approver) come from ops/approvals.py claim_exact."""
    from agentic_core.ops import approvals
    if not isinstance(approval_id, str) or not approval_id.strip():
        raise Refused("refused: a root delegation carries a person's approval (protocol.delegate); none was given, so "
                      "nothing is delegated (the platform's own work included)")
    label, acct = principal_of(principal)
    grants = _ledger()
    on = grants.signin_mode() == "on"
    if not on and label != PLATFORM:
        raise Refused("refused: with sign-in off the principal is the platform: the one person, deciding at the "
                      "console")
    why = holder_refusal(holder)
    if why:
        raise Refused(why)
    if not isinstance(payload_digest, str) or not DIGEST.match(payload_digest):
        raise Refused("refused: a delegation names the sha256 of the exact act it authorises")
    now = _now()
    exp = _expiry(expires_at, now)
    sc = norm_scope(scope)
    cl = norm_ceilings(ceilings, exp)
    for vid in sc["entities"]:
        why = entity_refusal(vid, acct)
        if why:
            raise Refused(why)
    args = root_args(label, holder, sc, cl, payload_digest, exp)
    env = approvals.machine_environment()[0]
    try:
        ok = approvals.claim_exact({"action_id": ACTION, "targets": [holder], "args": args,
                                    "approval_id": approval_id,
                                    "digest": approvals.execution_digest(ACTION, [holder], args, env),
                                    "executor": executor})
    except approvals.Refused as r:
        raise Refused(f"refused: {r.code}: {r.reason}") from None
    approver = ok.get("approver") or {}
    if label != PLATFORM and approver.get("user_id") != label[len(ACCOUNT_LABEL):]:
        raise Refused("refused: a person's delegation is approved by that person; another's approval is not theirs "
                      "(the approval is spent and nothing was delegated)")
    rid = "dlg-" + secrets.token_hex(16)
    rec = {"id": rid, "kind": KIND, "parent": None, "root": rid, "chain": [rid], "depth": 1, "principal": label,
           "account_id": None if acct is None else label[len(ACCOUNT_LABEL):], "holder": holder, "scope": sc,
           "ceilings": cl, "payload_digest": payload_digest, "single_use": True, "used_at": None, "used_key": None,
           "expires_at": exp, "approval_id": approval_id, "approved_by": approver.get("user_id"),
           "made_at": _stamp(now), "signin_mode": grants.signin_mode(), "revoked_at": None, "revoked_by": None,
           "revoked_why": None}
    return _append(rec)


def _link_refusal(r: Optional[Dict[str, Any]], now: datetime.datetime) -> Optional[str]:
    if r is None or r.get("kind") != KIND:
        return "refused: a link of the delegation's chain is not in the ledger"
    if r.get("revoked_at"):
        return "refused: a link of the delegation's chain is revoked"
    exp, dl = _parse(r.get("expires_at")), _parse((r.get("ceilings") or {}).get("deadline"))
    if exp is None or exp <= now:
        return "refused: a link of the delegation's chain has expired"
    if dl is None or dl <= now:
        return "refused: a link of the delegation's chain is past its deadline"
    return None


def _chain(by_id: Dict[str, Dict[str, Any]], rec: Dict[str, Any]) -> List[Dict[str, Any]]:
    """The records from the root to `rec`, by following parent links (never trusting the record's own chain list)."""
    out = [rec]
    seen = {rec.get("id")}
    cur = rec
    while cur.get("parent") is not None:
        nxt = by_id.get(cur.get("parent"))
        if nxt is None or nxt.get("id") in seen or len(out) > MAX_DEPTH:
            raise Refused("refused: the delegation's chain cannot be read whole")
        seen.add(nxt.get("id"))
        out.append(nxt)
        cur = nxt
    out.reverse()
    if [r.get("id") for r in out] != list(rec.get("chain") or []):
        raise Refused("refused: the delegation's chain cannot be read whole")
    return out


def _subset(child: Dict[str, List[str]], parent: Dict[str, List[str]]) -> bool:
    return all(set(child.get(k) or []) <= set(parent.get(k) or []) for k in SCOPE_KEYS)


def issue(parent_id: Any, holder: Any, narrower: Any = None, *, by: Any, ceilings: Any = None,
          payload_digest: Any = None, expires_at: Any = None) -> Dict[str, Any]:
    """A child of `parent_id`, made by the parent's holder (`by`), narrower or equal and never wider. The fan-out it
    costs (1 + its own fan-out) is taken from the parent in the same locked write. Refused: nothing written."""
    from agentic_core.config import store_lock
    from agentic_core.interop import ledger_ends
    if not isinstance(parent_id, str) or not DLG_ID.match(parent_id):
        raise Refused("refused: no delegation by that id")
    why = holder_refusal(holder)
    if why:
        raise Refused(why)
    now = _now()
    p = _ledger().ledger_path()
    with store_lock(p):
        led = ledger_ends.load(p)
        by_id = {r.get("id"): r for r in led if isinstance(r, dict) and r.get("kind") == KIND}
        parent = by_id.get(parent_id)
        if parent is None:
            raise Refused("refused: no delegation by that id")
        chain = _chain(by_id, parent)
        for link in chain:
            why = _link_refusal(link, now)
            if why:
                raise Refused(why)
        if by != parent.get("holder"):
            raise Refused("refused: only a delegation's holder narrows it for another; nobody else re-delegates it")
        if holder in {link.get("holder") for link in chain} or holder == parent.get("principal"):
            raise Refused("refused: that holder is already on the chain (a cycle)")
        depth = int(parent.get("depth") or len(chain)) + 1
        pc = dict(parent.get("ceilings") or {})
        if depth > MAX_DEPTH or int(pc.get("depth_left") or 0) < 1:
            raise Refused(f"refused: a chain is at most {MAX_DEPTH} deep")
        sc = norm_scope(narrower if narrower is not None else parent.get("scope") or {})
        if not _subset(sc, parent.get("scope") or {}):
            raise Refused("refused: a child is never wider than its parent (a scope it names is not the parent's)")
        if payload_digest is not None and payload_digest != parent.get("payload_digest"):
            raise Refused("refused: a child authorises its parent's exact act; another digest is another act")
        pexp = _parse(parent.get("expires_at"))
        exp = _parse(expires_at) if expires_at is not None else pexp
        if exp is None or pexp is None or exp > pexp or exp <= now:
            raise Refused("refused: a child expires no later than its parent")
        want = dict(ceilings if ceilings is not None else {})
        want.setdefault("depth_left", int(pc.get("depth_left") or 0) - 1)
        want.setdefault("fanout_left", 0)
        want.setdefault("budget_pence", int(pc.get("budget_pence") or 0))
        want.setdefault("work_units", int(pc.get("work_units") or 0))
        want.setdefault("deadline", pc.get("deadline"))
        cl = norm_ceilings(want, _stamp(exp))
        pdl = _parse(pc.get("deadline"))
        if pdl is None or _parse(cl["deadline"]) > pdl:
            raise Refused("refused: a child's deadline is no later than its parent's")
        for k in ("budget_pence", "work_units"):
            if cl[k] > int(pc.get(k) or 0):
                raise Refused(f"refused: a child's {k} is at most its parent's")
        if cl["depth_left"] > int(pc.get("depth_left") or 0) - 1:
            raise Refused(f"refused: a chain is at most {MAX_DEPTH} deep")
        cost = 1 + cl["fanout_left"]
        if cost > int(pc.get("fanout_left") or 0):
            raise Refused("refused: the parent's remaining fan-out does not cover this child (a child that may make k "
                          "children costs its parent 1 + k)")
        pc["fanout_left"] = int(pc.get("fanout_left") or 0) - cost
        parent["ceilings"] = pc
        cid = "dlg-" + secrets.token_hex(16)
        rec = {"id": cid, "kind": KIND, "parent": parent_id, "root": parent.get("root"),
               "chain": list(parent.get("chain") or []) + [cid], "depth": depth, "principal": parent.get("principal"),
               "account_id": parent.get("account_id"), "holder": holder, "scope": sc, "ceilings": cl,
               "payload_digest": parent.get("payload_digest"), "single_use": True, "used_at": None, "used_key": None,
               "expires_at": _stamp(exp), "approval_id": None, "approved_by": None, "made_at": _stamp(now),
               "signin_mode": parent.get("signin_mode"), "revoked_at": None, "revoked_by": None, "revoked_why": None}
        led.append(rec)
        ledger_ends.save(p, led)
    return dict(rec)


# ── at execution ──────────────────────────────────────────────────────────────────────────────────────────────────

def effective_scope(chain: List[Dict[str, Any]]) -> Dict[str, List[str]]:
    """The intersection of every link's scope (the leaf's is already within it; this never trusts that)."""
    out = {k: set((chain[0].get("scope") or {}).get(k) or []) for k in SCOPE_KEYS}
    for link in chain[1:]:
        for k in SCOPE_KEYS:
            out[k] &= set((link.get("scope") or {}).get(k) or [])
    return {k: sorted(v) for k, v in out.items()}


def _root_refusal(root: Dict[str, Any]) -> Optional[str]:
    if not isinstance(root.get("approval_id"), str) or not root.get("approval_id"):
        return "refused: the chain's root carries no person's approval"
    if root.get("signin_mode") != _ledger().signin_mode():
        return "refused: the delegation was made with sign-in in another mode than this process's"
    pr = root.get("principal")
    if pr == PLATFORM:
        return None
    if not isinstance(pr, str) or not pr.startswith(ACCOUNT_LABEL):
        return "refused: the chain's root names no person"
    try:
        _label, acct = principal_of({"user_id": pr[len(ACCOUNT_LABEL):]})
    except Refused as r:
        return str(r)
    return None if acct is not None else "refused: the chain's root names no person"


def _holder_now_refusal(holder: Any) -> Optional[str]:
    """Reviews 1 and 2 of G19, one re-read: every link's holder (the delegation's own holder among them) is read again
    at every check, as the principal is, and so at every N04 checkpoint of the work it authorises. A peer no longer a
    current caller (revoked, or off the list), or suspended by a person, degraded or revoked in its trust, holds
    nothing now; an entity since bound to a child's account holds nothing (whichever ingress presents the
    delegation)."""
    if isinstance(holder, str) and PEER.match(holder):
        from agentic_core.interop import peers
        pr = peers.peer(holder)
        if pr is None:
            return "refused: a peer holding a link of the delegation's chain is no longer a current caller"
        s = peers.state_of(pr)
        if s in ("suspended", "degraded", "revoked"):
            return f"refused: a peer holding a link of the delegation's chain is {s}"
        return None
    return holder_refusal(holder)


def check(delegation_id: Any, *, payload_digest: Any = None, protocol: Any = None, operation: Any = None,
          entity: Any = None, data_class: Any = None, holder: Any = None,
          now: Optional[datetime.datetime] = None) -> Optional[str]:
    """None when this delegation authorises this act NOW; else the fixed refusal. The chain is read whole from the
    ledger at every call (a ledger not read whole authorises nothing)."""
    if not isinstance(delegation_id, str) or not DLG_ID.match(delegation_id):
        return "refused: no delegation by that id"
    now = now or _now()
    try:
        by_id = {r.get("id"): r for r in rows()}
    except Exception:                                    # noqa: BLE001 - a ledger not read whole authorises nothing
        return "refused: the ledger could not be read whole, so nothing is authorised"
    rec = by_id.get(delegation_id)
    if rec is None:
        return "refused: no delegation by that id"
    try:
        chain = _chain(by_id, rec)
    except Refused as r:
        return str(r)
    for link in chain:
        why = _link_refusal(link, now) or _holder_now_refusal(link.get("holder"))
        if why:
            return why
    why = _root_refusal(chain[0])
    if why:
        return why
    eff = effective_scope(chain)
    acct = None
    if chain[0].get("principal") != PLATFORM:
        from agentic_core.auth import owner_ids
        acct = owner_ids.account_by_id(str(chain[0].get("principal"))[len(ACCOUNT_LABEL):])
    for vid in eff["entities"]:
        why = entity_refusal(vid, acct)
        if why:
            return why
    if payload_digest is not None and payload_digest != rec.get("payload_digest"):
        return "refused: the act's digest is not the digest the delegation authorises (another act)"
    if holder is not None and holder != rec.get("holder"):
        return "refused: the delegation is held by another"
    for v, k in ((protocol, "protocols"), (operation, "operations"), (data_class, "data_classes")):
        if v is not None and v not in eff[k]:
            return f"refused: the delegation's scope does not name that ({k[:-1]})"
    if entity is not None and entity not in eff["entities"]:
        return "refused: the delegation's scope does not name that entity"
    from agentic_core.mcp import perimeter               # I5: the stop is read through the perimeter's head's step
    why = perimeter.stop_refusal(peer=rec.get("holder") if PEER.match(str(rec.get("holder") or "")) else None,
                                 protocol=protocol, entity=entity)
    if why:
        return why
    return None


# ── G73 (FU-2840, P17.22): the chain's ceilings into the N04 job's limits and the spend ledger ─────────────────────
#  one penny in the spend ledger's micro-units (1 pound = 1,000,000 micro-units): a whole-number product, no division
MICRO_PER_PENNY = 10_000
PENNY_CURRENCY = "GBP"
NO_CONVERSION = ("refused: the delegation's budget is in pence and the spend ledger's price table is in another "
                 "currency; nothing here converts a currency, so nothing is spent under the delegation")
NO_BUDGET = "refused: the delegation's budget is nothing, so no outside call is made under it"


def effective_ceilings(delegation_id: Any, now: Optional[datetime.datetime] = None) -> Dict[str, Any]:
    """The chain's ceilings read whole from the ledger now: the least of each link's budget_pence and work_units and
    the earliest deadline (a child never holds more than its parent). Refused when the delegation does not hold now."""
    why = check(delegation_id, now=now)
    if why:
        raise Refused(why)
    by_id = {r.get("id"): r for r in rows()}
    chain = _chain(by_id, by_id[delegation_id])
    out: Dict[str, Any] = {}
    for k in ("budget_pence", "work_units"):
        vals = [(link.get("ceilings") or {}).get(k) for link in chain]
        if any(isinstance(v, bool) or not isinstance(v, int) or v < 0 for v in vals):
            raise Refused("refused: a link of the delegation's chain carries no whole-number ceiling")
        out[k] = min(vals)
    dls = [_parse((link.get("ceilings") or {}).get("deadline")) for link in chain]
    if any(d is None for d in dls):
        raise Refused("refused: a link of the delegation's chain is past its deadline")
    out["deadline"] = _stamp(min(dls))                  # type: ignore[type-var]
    return out


def job_limits(delegation_id: Any, kind: str, now: Optional[datetime.datetime] = None) -> Dict[str, Any]:
    """The N04 job's limits under this delegation: the kind's own, lowered to the chain's ceilings (its work_units the
    job's tool calls; its seconds no later than the chain's earliest deadline). Never raised above the kind's."""
    from agentic_core.organism import jobs
    eff = effective_ceilings(delegation_id, now)
    base = dict(jobs.JOB_KINDS[kind]["limits"])
    t = now or _now()
    left = int((_parse(eff["deadline"]) - t).total_seconds())       # type: ignore[operator]
    out = {"tool_calls": min(int(base.get("tool_calls") or 0), eff["work_units"], _units_left(delegation_id, now)),
           "seconds": max(0, min(int(base.get("seconds") or 0), left))}
    return out


def carried(job: Dict[str, Any], now: Optional[datetime.datetime] = None) -> Dict[str, Any]:
    """G86 (FU-2851, FU-2881, FU-2999) - WHAT A PROTOCOL JOB'S RUNNER RUNS WITHIN, read before its first step: the job's
    own limits, which are inside its delegation's ceilings now (a job queued past the admission order, at its kind's
    limits, is refused), and the most the spend ledger would hold for a call its delegation commissions (spend_ledger.
    delegation_cap: micro-units, or None with the ledger's own reason). Refused when the chain no longer holds.
    Nothing is reserved or spent here, and the ledger's own ceilings (the 20 pound cap) are untouched."""
    from agentic_core.ai import spend_ledger
    did, lim = job.get("commission_id"), job.get("limits") or {}
    eff = effective_ceilings(did, now)
    calls = lim.get("tool_calls")
    if isinstance(calls, bool) or not isinstance(calls, int) or calls > eff["work_units"]:
        raise Refused("refused: the job's limits are wider than its delegation's work units, so it was not admitted "
                      "through the one order")
    cap = spend_ledger.delegation_cap(did, PENNY_CURRENCY, None)
    held = cap if isinstance(cap, int) and not isinstance(cap, bool) else None
    return {"tool_calls": calls, "seconds": lim.get("seconds"), "spend_max": held,
            "spend_why": None if held is not None else str(cap)}


def tree_work_units(delegation_id: Any, now: Optional[datetime.datetime] = None) -> List[Tuple[str, int, set]]:
    """G77 (FU-3000): WORK UNITS ARE THE TREE'S, AS THE BUDGET IS (tree_budgets, G73 review 1). For each link of this
    delegation's chain: (its id, its work_units, every delegation whose chain holds it, the link included). Refused when
    the chain does not hold now or the ledger cannot be read whole."""
    why = check(delegation_id, now=now)
    if why:
        raise Refused(why)
    recs = rows()
    by_id = {r.get("id"): r for r in recs}
    chain = _chain(by_id, by_id[delegation_id])
    out: List[Tuple[str, int, set]] = []
    for link in chain:
        w = (link.get("ceilings") or {}).get("work_units")
        if isinstance(w, bool) or not isinstance(w, int) or w < 0:
            raise Refused("refused: a link of the delegation's chain carries no whole-number ceiling")
        lid = link.get("id")
        out.append((lid, w, {r.get("id") for r in recs if lid in (r.get("chain") or [])} | {lid}))
    return out


def _units_left(delegation_id: Any, now: Optional[datetime.datetime] = None) -> int:
    """G77 (FU-3000): the work units a new job under this delegation may still be given: for each link of its chain, the
    link's work_units less the tool calls already given to every job commissioned anywhere in the link's tree (a job
    once given its units keeps them counted, whatever became of it, and after the store's roll moved its rows out:
    jobs.rolled_units, FU-3008); the least of these. Each link caps all work units
    under it, so sibling children together never use more than their parent's. Refused when nothing is left, or the
    job store cannot be read whole (nothing is admitted on a count not read)."""
    from agentic_core.organism import jobs
    links = tree_work_units(delegation_id, now)
    try:
        store = jobs.read_rows()
        given, rolled = list(jobs.fold(store).values()), jobs.rolled_units(store)
    except (OSError, ValueError) as exc:
        raise Refused(f"refused: the job store could not be read whole ({exc.__class__.__name__}), so no work units "
                      "are given") from None
    left = None
    for lid, units, members in links:
        used = sum(int((j.get("limits") or {}).get("tool_calls") or 0) for j in given
                   if j.get("commission_id") in members)
        used += sum(n for did, n in rolled.items() if did in members)     # G99 (FU-3008): the jobs a roll moved out
        if units and used >= units:                     # a link of no work units gives a job none, as before
            raise Refused(f"refused: the delegation's work units: {used} already given under {lid}'s tree, of {units}")
        left = max(0, units - used) if left is None else min(left, max(0, units - used))
    return int(left or 0)


def spend_max(delegation_id: Any, currency: Any, now: Optional[datetime.datetime] = None) -> Any:
    """For the spend ledger (ai/spend_ledger.reserve): the most an outside call commissioned by this delegation may hold,
    in the ledger's micro-units, or the fixed refusal (a str). The chain is read now; the budget is its least link's
    budget_pence; a ledger in another currency than pounds is refused (no conversion). The ledger's own ceilings (the
    Owner's period ceiling and balance: the 20 pound cap) still apply on top: this only ever lowers them."""
    try:
        eff = effective_ceilings(delegation_id, now)
    except Refused as r:
        return str(r)
    if eff["budget_pence"] <= 0:
        return NO_BUDGET
    if currency != PENNY_CURRENCY:
        return NO_CONVERSION
    return eff["budget_pence"] * MICRO_PER_PENNY


def tree_budgets(delegation_id: Any, now: Optional[datetime.datetime] = None) -> List[Tuple[str, int, set]]:
    """G73 review 1 (FU-2840): A BUDGET IS THE TREE'S, NOT EACH LEAF'S. A child may hold as much budget as its parent and
    a parent with fan-out makes several children, each a commission of its own: the spend ledger's per-commission sum
    alone lets the root's budget be spent once by each of them. For each link of this delegation's chain: (its id, its
    budget in micro-units of pounds, every delegation whose chain holds it, the link included). The spend ledger holds
    every call commissioned anywhere in a link's tree within that link's budget. Refused when the chain does not hold
    now or the ledger cannot be read whole."""
    why = check(delegation_id, now=now)
    if why:
        raise Refused(why)
    recs = rows()
    by_id = {r.get("id"): r for r in recs}
    chain = _chain(by_id, by_id[delegation_id])
    out: List[Tuple[str, int, set]] = []
    for link in chain:
        b = (link.get("ceilings") or {}).get("budget_pence")
        if isinstance(b, bool) or not isinstance(b, int) or b < 0:
            raise Refused("refused: a link of the delegation's chain carries no whole-number ceiling")
        lid = link.get("id")
        out.append((lid, b * MICRO_PER_PENNY, {r.get("id") for r in recs if lid in (r.get("chain") or [])} | {lid}))
    return out


def side_effect(delegation_id: Any, **act: Any) -> None:
    """Called before EVERY side-effecting step of a job: the chain read again; Refused when it no longer holds."""
    why = check(delegation_id, **act)
    if why:
        raise Refused(why)


def consume(delegation_id: Any, key: str) -> Dict[str, Any]:
    """A single-use delegation taken for one admission key (the same key again is the same admission, a replay);
    another key is refused. Under the ledger's lock."""
    from agentic_core.config import store_lock
    from agentic_core.interop import ledger_ends
    p = _ledger().ledger_path()
    with store_lock(p):
        led = ledger_ends.load(p)
        hit = [r for r in led if isinstance(r, dict) and r.get("kind") == KIND and r.get("id") == delegation_id]
        if not hit:
            raise Refused("refused: no delegation by that id")
        r = hit[0]
        if r.get("used_at"):
            if r.get("used_key") == key:
                return dict(r)
            raise Refused("refused: the delegation is single-use and was used for another act")
        r["used_at"], r["used_key"] = _stamp(_now()), str(key)[:400]
        ledger_ends.save(p, led)
        return dict(r)


def _bump_epoch(led: List[Any], why: str) -> int:
    from agentic_core.mcp import grants
    ep = [r for r in led if isinstance(r, dict) and r.get("kind") == grants.KIND_EPOCH]
    if not ep:
        ep = [{"id": "epoch", "kind": grants.KIND_EPOCH, "n": 0, "at": None, "why": None}]
        led.append(ep[0])
    ep[0]["n"] = int(ep[0].get("n") or 0) + 1
    ep[0]["at"], ep[0]["why"] = _stamp(_now()), str(why)[:200]
    return ep[0]["n"]


def epoch() -> int:
    """The revocation epoch now (0 when none was ever bumped; -1 when the ledger cannot be read whole)."""
    from agentic_core.mcp import grants
    try:
        led = grants.read()
    except Exception:                                    # noqa: BLE001
        return -1
    ep = [r for r in led if r.get("kind") == grants.KIND_EPOCH]
    return int(ep[0].get("n") or 0) if ep else 0


def revoke_where(match, *, by: str, why: str, cancel: bool = True) -> List[str]:
    """Stamp every live delegation `match(record)` names revoked (never deleted), bump the epoch once, and cancel the
    N04 jobs whose chain holds any of them. Returns the ids revoked."""
    from agentic_core.config import store_lock
    from agentic_core.interop import ledger_ends
    p = _ledger().ledger_path()
    hit: List[str] = []
    with store_lock(p):
        led = ledger_ends.load(p)
        t = _stamp(_now())
        for r in led:
            if isinstance(r, dict) and r.get("kind") == KIND and not r.get("revoked_at") and match(r):
                r["revoked_at"], r["revoked_by"], r["revoked_why"] = t, str(by)[:120], str(why)[:200]
                hit.append(r["id"])
        if hit:
            _bump_epoch(led, why)
            ledger_ends.save(p, led)
    if hit and cancel:
        cancel_jobs(hit, why)
    return hit


def revoke(delegation_id: Any, *, by: str, why: str = "revoked") -> Dict[str, Any]:
    """Revoke one delegation now (and so every descendant: their chains hold it). Anyone may narrow; nobody widens."""
    if not isinstance(delegation_id, str) or not DLG_ID.match(delegation_id):
        raise Refused("refused: no delegation by that id")
    hit = revoke_where(lambda r: r.get("id") == delegation_id, by=by, why=why)
    if not hit:
        raise Refused("refused: no live delegation by that id")
    return {"revoked": hit, "epoch": epoch()}


def _chains() -> Dict[str, List[str]]:
    try:
        return {r["id"]: list(r.get("chain") or []) for r in rows()}
    except Exception:                                    # noqa: BLE001
        return {}


def cancel_jobs(ids: Iterable[str], why: str, also: Any = None) -> List[str]:
    """Cancel every queued or running protocol job whose delegation's chain holds any of `ids` (and every one
    `also(job)` names). Returns the jobs cancelled."""
    from agentic_core.organism import jobs
    want = set(ids)
    chains = _chains()
    try:
        live = [j for j in jobs.listing(100000)["jobs"] if j["state"] in ("queued", "leased")
                and j["kind"] in jobs.PROTOCOL_KINDS]
    except ValueError:
        return []
    hit = [j["id"] for j in live if want & set(chains.get(str(j.get("commission_id") or ""), []))
           or (also is not None and also(j))]
    return jobs.cancel(hit, f"its delegation was revoked ({why})"[:200])


def job_refusal(job: Dict[str, Any]) -> Optional[str]:
    """For N04's checkpoint: why a protocol job may not take its next step, or None (its delegation and the stop for its
    protocol read now)."""
    from agentic_core.organism import jobs
    cid = str(job.get("commission_id") or "")
    why = check(cid, protocol=jobs.PROTOCOL_KINDS.get(str(job.get("kind"))))
    return None if why is None else f"stopped: {why}"[:300]
