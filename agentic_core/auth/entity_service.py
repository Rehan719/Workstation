"""EACH ENTITY'S SERVICE IDENTITY, AND THE IVVA IDENTITY PER SCOPE (G111, P18.5; decision 12 of 24 Dec 2026).

ONE ACCOUNT PER ENTITY, IN THE ONE USERS STORE (agentic_core/auth/core.py's users.json; no second store). An entity's
work that no person does at the moment it runs (its jobs: agentic_core/organism/jobs.py IDENTITY_KINDS) runs AS its
service identity, an account of account_kind entity_service. Modelled on the loop's principals
(agentic_core/auth/loop_principals.py):
  - it is made only by the entity owner's act (POST /api/v1/org/{vsb_id}/service-identity, the owner typing the
    entity's id back, w1797's pattern) and, for Workstation itself (scope "platform"), by the Owner's command on the
    machine (python -m agentic_core.auth.entity_service make platform); no route a machine can call makes one, and
    there is one per entity (a second make is refused, a revoked one included: it is kept);
  - it has NO PASSWORD AND NO SIGN-IN: python -m agentic_core.auth.set_password refuses it, and core refuses to start a
    sign-in for it or to answer a token or key that names it (SIGN_IN_REFUSED), so no request is ever made as it;
  - it is NEVER A PERSON: never an administrator (its role is no administrator's), never counted as a person (the
    account list's people count, the people register's seats, a person's act such as a consent, an age check,
    erasure), and listed to administrators as "service identity: entity" (core's GET /api/v1/auth/users) and on the
    entity's organisation view, never as a seat (agentic_core/org/view.py);
  - it NEVER DECIDES, approves, ratifies, releases or administers: every deciding writer refuses it, and refuses
    any act made while a job runs as it (acting(); DECIDING_WRITERS names each), with DECIDE_REFUSAL;
  - REVOKING it (core.revoke_access: by the entity's owner, POST .../service-identity/revoke; by an administrator's
    revoke; by the Owner's command for Workstation's) stops the entity's jobs from their next claim; the account is
    kept, so what it did stays attributed to it.

AN ENTITY'S JOB carries the identity's account id (its payload's "as") and its entity ("vsb_id"). Before it is claimed
and again before it runs, job_refusal() reads the users store whole and checks that the account is this entity's
service identity and live: a job without one, naming another entity's, a person's or a revoked one, is refused and
ends failed with the reason. So an entity's work stops until its owner makes one.

THE IVVA IDENTITY (FU-3128; wave 4's IVVA, at arm's length): one per scope (the platform, or an entity), account_kind
ivva_service, role ivva, made the same way. It holds READ-ONLY grants (IVVA_GRANTS: the stores it may read, by name,
never a write) for its own scope only, and every approving writer refuses it as it refuses an entity's identity.

ISOLATION: may_read() answers whether a service identity may read a scope's store: its own scope only (an entity's
identity reads nothing of another entity; the platform's ivva reads the platform's stores, never an entity's).

Nothing here is a person's data: the account holds its kind, role, scope (an entity id or "platform"), the account
id of the owner who made it (or the Owner's command), when, and its revocation (docs/RETENTION_REGISTER.json).

    sudo docker exec -it workstation python -m agentic_core.auth.entity_service make platform [--ivva]
    sudo docker exec -it workstation python -m agentic_core.auth.entity_service list
    sudo docker exec -it workstation python -m agentic_core.auth.entity_service revoke platform [--ivva]
"""
from __future__ import annotations

import contextlib
import contextvars
import re
import sys
import time
import uuid
from typing import Any, Dict, Iterator, Optional, Tuple

COMMAND = "entity_service"                          # the account's made_by: only this module writes one
ENTITY_KIND = "entity_service"
IVVA_KIND = "ivva_service"
KINDS = (ENTITY_KIND, IVVA_KIND)
ROLE_OF = {ENTITY_KIND: "entity_service", IVVA_KIND: "ivva"}     # never "admin", never a person's role
PREFIX = {ENTITY_KIND: "svc-", IVVA_KIND: "ivva-"}
SAID_AS = {ENTITY_KIND: "service identity: entity", IVVA_KIND: "service identity: ivva"}
PLATFORM = "platform"                               # Workstation's own scope: made by the Owner's command only
SCOPE_RE = re.compile(r"[A-Za-z0-9_-]{1,80}")
#  the stores the ivva identity may READ in its own scope; it writes none (FU-3128)
IVVA_GRANTS = ("change_control", "commissions", "jobs", "assurance", "release_lists", "holds", "capability_census",
               "followups", "organisation_view")
OWNER_BY = "the Owner's command on the machine (entity_service)"

SIGN_IN_REFUSED = ("This account is a service identity (G111): it has no password and no sign-in, and no token or "
                   "key is ever issued for it. Nothing was issued.")
NO_PASSWORD = ("the account is a service identity (an entity's, or the ivva identity), which never has a password "
               "and that no person signs in to (G111)")
DECIDE_RULE = "a service identity never decides, approves, ratifies, releases or administers"
DECIDE_REFUSAL = ("Refused by the rule that " + DECIDE_RULE + " (G111, P18.5): a person decides. Nothing was "
                  "changed.")
NOT_A_PERSON = "a service identity is not a person"
NOT_A_SEAT = ("Field 'account_id' names a service identity (G111): a service identity is never a person in a seat. "
              "Nothing was changed.")
NOT_ERASED = ("the account is a service identity (G111), not a person: it is revoked, never erased, so what it did "
              "stays attributed to it")
NO_IDENTITY = ("this entity has no live service identity, so its work does not run: its owner makes one (G111). "
               "Nothing was queued.")
#  where every approving or deciding writer refuses a service identity: (what, the file, its function); the guard
#  walks this table
DECIDING_WRITERS = (
    ("Change Control's decisions, overrides, implementation and the Board's ratifications",
     "agentic_core/api/change_control.py", "refuse_loop_principal"),
    ("a standing approval's filing and the console's decision", "agentic_core/ops/approvals.py", "console_refusal"),
    ("a person's act: a consent, a mandate, a break-glass, a review",
     "agentic_core/auth/owner_ids.py", "person_refusal"),
    ("the Owner's records: every release, hold release and withdrawal", "agentic_core/owner_records.py", "record"),
    ("a scholar's decision", "agentic_core/api/scholar_review.py", "decide"),
)


# ── what an account is ─────────────────────────────────────────────────────────────────────────────────────────
def kind_of(user: Any) -> Optional[str]:
    """ENTITY_KIND or IVVA_KIND for a service identity this module made (read from the stored account: its kind, role,
    maker, scope and account id, never its name), else None."""
    if not isinstance(user, dict):
        return None
    k = user.get("account_kind")
    if (k in KINDS and user.get("role") == ROLE_OF[k] and user.get("made_by") == COMMAND
            and isinstance(user.get("vsb_id"), str) and SCOPE_RE.fullmatch(user["vsb_id"])
            and isinstance(user.get("user_id"), str) and bool(user.get("user_id"))):
        return k
    return None


def looks_like(user: Any) -> bool:
    """Whether an account claims a service identity's kind or role at all (a record changed by hand included): every
    refusal reads this wider test, so a half-made record is refused too, never let through as a person."""
    return isinstance(user, dict) and (user.get("account_kind") in KINDS or user.get("role") in ROLE_OF.values()
                                       or user.get("made_by") == COMMAND)


def is_service(user: Any) -> bool:
    return looks_like(user)


def is_entity_service(user: Any) -> bool:
    return kind_of(user) == ENTITY_KIND


def is_ivva(user: Any) -> bool:
    return kind_of(user) == IVVA_KIND


def scope_of(user: Any) -> Optional[str]:
    return user["vsb_id"] if kind_of(user) else None


def is_person(acct: Any) -> bool:
    """Whether an account in the users store is counted as a person: never a service identity, a loop principal or a
    machine's account kind."""
    if not isinstance(acct, dict) or looks_like(acct):
        return False
    from agentic_core.auth import loop_principals
    from agentic_core.auth.owner_ids import NOT_PERSON_KINDS
    return not (loop_principals.is_loop_principal(acct) or acct.get("role") == loop_principals.LOOP_ROLE
                or acct.get("account_kind") in NOT_PERSON_KINDS)


def said(acct: Any) -> Optional[str]:
    k = kind_of(acct)
    return f"{SAID_AS[k]} ({acct['vsb_id']})" if k else ("service identity" if looks_like(acct) else None)


# ── acting as one, for a job ───────────────────────────────────────────────────────────────────────────────────
_ACTING: contextvars.ContextVar = contextvars.ContextVar("acting_service_identity", default=None)


def acting() -> Optional[Dict[str, str]]:
    """{kind, scope, account_id} of the service identity this task runs as (a job's), or None."""
    return _ACTING.get()


@contextlib.contextmanager
def running_as(acct: Dict[str, Any]) -> Iterator[None]:
    tok = _ACTING.set({"kind": acct.get("account_kind"), "scope": acct.get("vsb_id"),
                       "account_id": acct.get("user_id")})
    try:
        yield
    finally:
        _ACTING.reset(tok)


def refusal(user: Any = None) -> Optional[str]:
    """DECIDE_REFUSAL when this caller is a service identity, or a job runs as one now; else None."""
    if looks_like(user) or acting() is not None:
        return DECIDE_REFUSAL
    return None


def refuse(user: Any = None) -> None:
    """The same refusal as a 403, for a route or a writer that raises HTTPException."""
    if refusal(user):
        from fastapi import HTTPException
        raise HTTPException(status_code=403, detail=DECIDE_REFUSAL)


# ── isolation and the ivva identity's grants ────────────────────────────────────────────────────────────────────
def may_read(user: Any, store: str, scope: Any) -> bool:
    """Whether a service identity may read this store of this scope: its own scope only; the ivva identity only the
    stores IVVA_GRANTS names. Anything that is not a service identity is not answered here (False)."""
    k = kind_of(user)
    if k is None or access_revoked(user) or not isinstance(scope, str) or scope != user["vsb_id"]:
        return False
    if k == IVVA_KIND:
        return store in tuple(user.get("grants") or ()) and store in IVVA_GRANTS
    return True


def may_write(user: Any, store: str, scope: Any) -> bool:
    """The ivva identity writes nothing; an entity's identity writes only through its own jobs, in its own scope."""
    return kind_of(user) == ENTITY_KIND and not access_revoked(user) and scope == user["vsb_id"] and \
        store == "commissions" and acting() is not None and acting().get("account_id") == user["user_id"]


def access_revoked(acct: Any) -> bool:
    from agentic_core.auth import core
    return core.access_revoked(acct)


# ── the store ──────────────────────────────────────────────────────────────────────────────────────────────────
def find(users: Dict[str, Any], scope: str, kind: str = ENTITY_KIND) -> Tuple[Optional[str], Optional[dict]]:
    """The account of this kind for this scope, by its stored fields: the live one when one is held, else the last
    one made (revoked); or (None, None). G114 (FU-3130): a scope may keep several revoked ones, never two live."""
    held = [(name, acct) for name, acct in users.items() if kind_of(acct) == kind and acct.get("vsb_id") == scope]
    live_ = [x for x in held if not access_revoked(x[1])]
    if live_:
        return live_[0]
    return held[-1] if held else (None, None)


def _read_strict() -> Dict[str, Any]:
    from agentic_core.auth import core
    return core._load_users_strict()


def live(scope: str, kind: str = ENTITY_KIND, users: Optional[Dict[str, Any]] = None) -> Optional[dict]:
    """The scope's live identity of this kind, read from the store whole, or None."""
    _n, acct = find(users if users is not None else _read_strict(), scope, kind)
    return acct if acct is not None and not access_revoked(acct) else None


def make(scope: str, kind: str = ENTITY_KIND, by: str = OWNER_BY) -> Tuple[Optional[dict], Optional[str]]:
    """The scope's identity of this kind, made in one write under the store's lock: (account, None) or (None, why).
    Refused when the scope is not an id, a live one is held already (one per scope), or a name it would take is any
    other account's. G114 (FU-3130): where the scope's identity was revoked, a NEW one is made under a new name and
    account id, naming the one it replaces; the revoked account is kept as it is and never re-activated, so what it
    did stays attributed to it."""
    from agentic_core.auth import core
    if kind not in KINDS:
        return None, f"the kind is one of {', '.join(KINDS)}"
    if not isinstance(scope, str) or not SCOPE_RE.fullmatch(scope):
        return None, "the scope is an entity's id or platform"
    name = PREFIX[kind] + scope
    with core._users_mutation():
        users = core._load_users_strict()
        held_name, held = find(users, scope, kind)
        if held is not None and not access_revoked(held):
            return None, (f"this scope's {SAID_AS[kind]} is held already: there is one per scope (one live; a "
                          "revoked one is kept beside it)")
        before = [a for a in users.values() if kind_of(a) == kind and a.get("vsb_id") == scope]
        if before:                                      # FU-3130: a new account; the revoked ones are kept untouched
            name = f"{name}-{len(before) + 1}"
        if any(str(k).casefold() == name.casefold() for k in users):
            return None, "an account that is not this scope's service identity already holds its name"
        acct = {"username": name, "user_id": str(uuid.uuid4()), "role": ROLE_OF[kind], "account_kind": kind,
                "vsb_id": scope, "made_by": COMMAND, "made_by_account": str(by or "-")[:80],
                "made_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "service_identity": True,
                "counted_as_person": False}
        if before:
            acct["replaces"] = str(before[-1].get("user_id") or "")
        if kind == IVVA_KIND:
            acct["grants"] = list(IVVA_GRANTS)
            acct["grants_are"] = "read only"
        users[name] = acct
        core._save_users(users)
    return dict(acct), None


def revoke(scope: str, kind: str = ENTITY_KIND, by: str = OWNER_BY) -> Tuple[Optional[dict], Optional[str]]:
    """The scope's live identity revoked in one write (core.revoke_access); the account is kept."""
    from agentic_core.auth import core
    with core._users_mutation():
        users = core._load_users_strict()
        _n, acct = find(users, scope, kind)
        if acct is None:
            return None, f"this scope holds no {SAID_AS.get(kind, 'service identity')}"
        if access_revoked(acct):
            return None, "its access is revoked already; the account is kept"
        out = core.revoke_access(acct, str(by or "-")[:80])
        core._save_users(users)
    return out, None


ERASED = "an erased account"


def erase_hook(name: str, acct: Any) -> int:
    """G111 review 1 - the erasure's row (erase_person.HOOKS["g111_service_identities"]): the service identity is
    never erased (it is not a person), but the account id of the person who made or revoked it is, at that person's
    erasure: each service identity's maker and revocation that name the erased account's id say "an erased account"
    instead; the identity, its scope and its revocation are kept. How many records changed."""
    from agentic_core.auth import core
    uid = str((acct or {}).get("user_id") or "") if isinstance(acct, dict) else ""
    if not uid:
        return 0
    n = 0
    with core._users_mutation():
        users = core._load_users_strict()
        for rec in users.values():
            if not looks_like(rec):
                continue
            hit = False
            if uid in str(rec.get("made_by_account") or ""):
                rec["made_by_account"] = str(rec["made_by_account"]).replace(uid, ERASED)
                hit = True
            rv = rec.get(core.REVOKED)
            if isinstance(rv, dict) and uid in str(rv.get("by") or ""):
                rv["by"] = str(rv["by"]).replace(uid, ERASED)
                hit = True
            n += hit
        if n:
            core._save_users(users)
    return n


def owner_refusal(vsb_id: str, user: Any) -> Optional[str]:
    """Why this caller may not make or revoke an entity's identity, or None: only the entity's owner, a person at
    their own session (never a machine, a loop principal, a key, nor a service identity)."""
    from agentic_core.api import vsb as _vsb
    from agentic_core.auth import loop_principals, owner_ids
    if vsb_id == PLATFORM:
        return "Workstation's own identity is made by the Owner's command on the machine, never by a route"
    if refusal(user) or loop_principals.acting() is not None:
        return DECIDE_REFUSAL
    why = owner_ids.person_refusal(user)
    if why:
        return why
    try:
        ent = _vsb._load_vsb(str(vsb_id))
    except (OSError, ValueError):
        ent = None
    if not ent or not owner_ids.is_owner(user, ent):
        return "not found"
    return None


# ── an entity's job ────────────────────────────────────────────────────────────────────────────────────────────
def job_payload(vsb_id: str) -> Dict[str, str]:
    """What an entity's job carries: its entity and its live identity's account id. Raises ValueError (NO_IDENTITY)
    when the entity has none."""
    acct = live(vsb_id)
    if acct is None:
        raise ValueError(NO_IDENTITY)
    return {"vsb_id": vsb_id, "as": acct["user_id"]}


def job_refusal(job: Dict[str, Any]) -> Tuple[Optional[str], Optional[dict]]:
    """(why, None) when this entity's job may not run as the identity it carries, else (None, the account): the
    account it names must be the entity's own service identity, live, read from the store whole now."""
    p = job.get("payload") if isinstance(job, dict) else None
    if not isinstance(p, dict) or not p.get("as") or not p.get("vsb_id"):
        return "refused: the job carries no service identity (G111), so it does not run", None
    try:
        users = _read_strict()
    except Exception:                                   # noqa: BLE001 - a store not read whole runs nothing
        return "refused: the users store could not be read whole, so the job's identity is not checked", None
    acct = next((a for a in users.values() if isinstance(a, dict) and a.get("user_id") == p["as"]), None)
    if acct is None:
        return "refused: the job's identity names no account", None
    if kind_of(acct) != ENTITY_KIND:
        return ("refused: the job's identity is not an entity's service identity (a person's or another kind of "
                "account): it does not run"), None
    if acct.get("vsb_id") != p["vsb_id"]:
        return "refused: the job's identity is another entity's: it does not run", None
    if access_revoked(acct):
        return "refused: the job's service identity was revoked: it does not run", None
    return None, acct


# ── the Owner's command ────────────────────────────────────────────────────────────────────────────────────────
USAGE = ("usage: python -m agentic_core.auth.entity_service make platform [--ivva] | list | "
         "revoke platform [--ivva]")


def listing(users: Dict[str, Any]) -> list:
    rows = []
    for name, acct in sorted(users.items()):
        if kind_of(acct):
            rows.append(f"{name}: {said(acct)}, made {acct.get('made_at')}"
                        + (", ACCESS REVOKED" if access_revoked(acct) else ""))
    return rows


def main(argv=None) -> int:
    from agentic_core.auth.review_accounts import _ask, _refuse, _store, _whole
    args = list(sys.argv[1:] if argv is None else argv)
    ivva = "--ivva" in args
    args = [a for a in args if a != "--ivva"]
    if not args or args[0] not in ("make", "list", "revoke") or (args[0] == "list") != (len(args) == 1) \
            or (args[0] != "list" and (len(args) != 2 or args[1] != PLATFORM)):
        print(USAGE, file=sys.stderr)
        return 2
    users, why = _whole(_store())          # read strictly before core is imported (its import can write the store)
    if why:
        return _refuse(why)
    if args[0] == "list":
        rows = listing(users)
        print("\n".join(rows) if rows else "No service identity is held.")
        return 0
    kind = IVVA_KIND if ivva else ENTITY_KIND
    why = _ask(f"Type {args[0]} to {args[0]} Workstation's {SAID_AS[kind]}: ", args[0])
    if why:
        return _refuse(why)
    done, why = (make if args[0] == "make" else revoke)(PLATFORM, kind, OWNER_BY)
    if why:
        return _refuse(why)
    print(f"{'Made' if args[0] == 'make' else 'Revoked'} Workstation's {SAID_AS[kind]}: no password, no sign-in, "
          f"never a person. {DECIDE_RULE[0].upper() + DECIDE_RULE[1:]}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
