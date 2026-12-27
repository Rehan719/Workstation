"""The Quran platform's admin console (W1900, P6.2 clause 1; V06): accounts and roles, a reversible suspension under the
administrator's name, the platform's settings, and an audit history of every administrator's act.

THE RULINGS. P6.2 clause 1 (the vision items, 29 Nov 2026) and V06: "ban" is read as SUSPEND, reversible and recorded
under the administrator's name; no entity is deleted; a learner's own deletion stays the learner's (built). W1672: a
reviewer's account tries the platform and never acts on another's account. Question 1 of the brief: suspension and the
audit history are security controls, on for every account, not held.

WHO. Every route asks who is calling. The administrator reads and acts. A reviewer's account neither reads nor acts:
the console holds other people's accounts and acts and a reviewer reads only its own (W1672), so the reads refuse it
with REVIEWER_READS_NOT, and each act is in core.REVIEWER_REFUSED, refused at the caller dependency with REVIEWER_REFUSAL.
A user's, a reader's (viewer) and a child's account are refused 403. With sign-in off (single-user mode) the reads say
sign-in is off and every act is refused (409): an act is made only under a signed-in administrator's name and id.

WHAT AN ACT IS. Each is one append-only line of admin_actions.jsonl beside the users store (who, on whom, what, before
and after, when), written under the users store's lock before the change itself is written, so no act is made that the
history does not hold. No route edits or removes a line. No secret, hash or recovery code is ever in a line.
  - a role change: user, viewer or reviewer; never to or from an administrator (an administrator is made on the machine),
    never on an account the Owner's review command made, a child's or a synthetic tester's (their role is the command's);
  - a suspension and its lifting: never of an administrator or of oneself; it ends every sign-in the account holds
    (core.end_every_sign_in) and removes nothing (the account, its keys and every record it made are kept); sign-in
    then answers core.SUSPENDED_SAID;
  - resetting a non-administrator's second factor (agentic_core/auth/second_factor.py): its factor cleared and every
    sign-in ended. Nobody resets an administrator's factor over HTTP: the Owner's command on the machine does;
  - a platform setting: one of SETTINGS' fixed keys, never one of the five switches, a hold's release or any key a tree
    default reads.
No route here removes an account or an entity: remove_account stays the Owner's command on the machine.
"""
from __future__ import annotations

import json
import pathlib
import time
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from agentic_core.auth.core import get_current_user, require_admin

#  Integration of W1900 (5 Dec 2026): a Quran platform route like every other (W1772, M14): each successful answer
#  says its content role, "platform" (the platform's own accounts, settings and history; no scripture or teaching)
from agentic_core.religious_domain.roles import RoledRoute as _RoledRoute  # noqa: E402
router = APIRouter(prefix="/api/v1/qep/admin", tags=["qep-admin"], route_class=_RoledRoute)

ACTIONS_NAME = "admin_actions.jsonl"
SETTINGS_STORE = "qep_platform_settings.json"
ERASED = "an erased account"
ACTS_SHOWN = 500
ASSIGNABLE_ROLES = ("user", "viewer", "reviewer")
INTERFACE_LANGUAGES = ("en",)                    # the interface languages the pages carry (src/locales)
SETTINGS = {
    "platform_name": {"kind": "text", "max": 80, "says": "the platform's name, as the console shows it"},
    "default_language": {"kind": "choice", "choices": INTERFACE_LANGUAGES,
                         "says": "the default interface language (each a language the pages carry)"},
    "notice": {"kind": "text", "max": 280, "says": "a notice line for the platform's administrator to keep"},
}

SIGN_IN_OFF = ("Sign-in is off on this platform (single-user mode), so the console has no accounts to act on: an act "
               "is made only under a signed-in administrator's name. Nothing was changed.")
NOT_AN_ADMIN = "Admin access required."
REVIEWER_READS_NOT = ("A reviewer's account may not read or act from the admin console: it holds other people's accounts "
                      "and acts, and a reviewer's account reads only its own. Nothing was changed.")
NO_ACCOUNT = "No account is named {name!r}. Nothing was changed."
NOT_AN_ADMINS_ACT = ("An administrator's account is not {what} here: the Owner signs in with it, and acts on it on the "
                     "machine. Nothing was changed.")
NOT_ONESELF = "An administrator does not suspend their own account. Nothing was changed."
ROLE_REFUSED = ("{role!r} is not a role the console gives: it gives user, viewer or reviewer; an administrator is made on "
                "the machine. Nothing was changed.")
ROLE_IS_THE_COMMANDS = ("This account's role is the command's that made it (a review account, a made-up child's, a "
                        "synthetic tester's or a service identity's), so it is not changed here. Nothing was changed.")
NO_SUCH_SETTING = ("{key!r} is not a setting the console keeps. It keeps only: {keys}. The five switches, a hold's "
                   "release and every key a tree default reads are set on the machine, never here. Nothing was changed.")
BAD_VALUE = "That value is not one the setting takes ({why}). Nothing was changed."
HISTORY_UNWRITTEN = ("The admin actions history could not be written, so the act was not made: nothing was changed. "
                     "It is kept as it is, for an administrator to restore on the machine.")
KEPT_SAID = ("Nothing was removed: the account, its API keys and every record it made are kept, under its name. The "
             "suspension is reversible: lift it from the console.")


# ── the history ──────────────────────────────────────────────────────────────────────────────────────────────────
def _users_path() -> pathlib.Path:
    from agentic_core.auth import core
    return pathlib.Path(core._USER_STORE)


def actions_path() -> pathlib.Path:
    return _users_path().with_name(ACTIONS_NAME)


def _stamp() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def record(by: str, on: str, act: str, before: Any, after: Any) -> dict:
    """One append-only line: who, on whom, what, before and after, when. Raises OSError when it cannot be written."""
    import os
    from agentic_core.config import store_lock
    line = {"at": _stamp(), "by": str(by), "on": str(on), "act": str(act), "before": before, "after": after}
    p = actions_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    with store_lock(p):
        with open(p, "a", encoding="utf-8") as f:
            f.write(json.dumps(line, ensure_ascii=False, sort_keys=True) + "\n")
            f.flush()
            os.fsync(f.fileno())
    return line


def read_actions() -> tuple[List[dict], int]:
    """Every line of the history that reads whole, oldest first, and how many did not."""
    p = actions_path()
    if not p.exists():
        return [], 0
    out, bad = [], 0
    for raw in p.read_text(encoding="utf-8", errors="replace").splitlines():
        if not raw.strip():
            continue
        try:
            rec = json.loads(raw)
        except ValueError:
            bad += 1
            continue
        if isinstance(rec, dict):
            out.append(rec)
        else:
            bad += 1
    return out, bad


def erase_person(name: str) -> int:
    """agentic_core.retention.erase: on the subject's erasure its name is replaced by ERASED in every line (the act
    and its date kept). Returns how many lines named it."""
    import os
    from agentic_core.config import store_lock
    p = actions_path()
    if not p.exists():
        return 0
    with store_lock(p):
        lines = p.read_text(encoding="utf-8").splitlines()
        n, out = 0, []
        for raw in lines:
            try:
                rec = json.loads(raw)
            except ValueError:
                out.append(raw)
                continue
            if isinstance(rec, dict) and name in (rec.get("on"), rec.get("by")):
                n += 1
                rec = {**rec, **{k: ERASED for k in ("on", "by") if rec.get(k) == name}}
                raw = json.dumps(rec, ensure_ascii=False, sort_keys=True)
            out.append(raw)
        if n:
            tmp = p.with_suffix(p.suffix + ".tmp")
            tmp.write_text("".join(x + "\n" for x in out), encoding="utf-8")
            os.replace(tmp, p)
        return n


# ── the settings ─────────────────────────────────────────────────────────────────────────────────────────────────
def _settings_path():
    from agentic_core.config import data_path
    return data_path(SETTINGS_STORE)


def read_settings() -> dict:
    from agentic_core.config import StoreUnavailable, read_json_strict
    try:
        held = read_json_strict(_settings_path(), {}, expect=dict)
    except StoreUnavailable as exc:
        raise HTTPException(status_code=503, detail=f"The platform's settings could not be read whole ({exc.problem}); "
                                                    "nothing was changed.") from None
    return {k: held.get(k) for k in SETTINGS}


def _checked(key: str, value) -> str:
    spec = SETTINGS[key]
    if not isinstance(value, str):
        raise HTTPException(status_code=422, detail=BAD_VALUE.format(why="it takes text"))
    v = " ".join(value.split())
    if spec["kind"] == "choice":
        if v not in spec["choices"]:
            raise HTTPException(status_code=422, detail=BAD_VALUE.format(why="one of " + ", ".join(spec["choices"])))
    elif not v or len(v) > spec["max"]:
        raise HTTPException(status_code=422, detail=BAD_VALUE.format(why=f"text of 1 to {spec['max']} characters"))
    return v


# ── who is calling ───────────────────────────────────────────────────────────────────────────────────────────────
async def require_console_admin(user: dict | None = Depends(get_current_user)) -> dict | None:
    """The administrator only; None with sign-in off. A reviewer's account is refused the reads as well as the acts:
    the console holds other people's accounts and acts, and a reviewer reads only its own (W1672). Every other
    account is 403."""
    from agentic_core.auth import core
    if not core.auth_enabled():
        return None
    if core.is_reviewer(user):
        raise HTTPException(status_code=403, detail=REVIEWER_READS_NOT)
    if not isinstance(user, dict) or user.get("role") != "admin":
        raise HTTPException(status_code=403, detail=NOT_AN_ADMIN)
    return user


def _actor(admin) -> str:
    """The signed-in administrator's name: an act is refused without it (and with sign-in off)."""
    from agentic_core.auth import core
    if not core.auth_enabled():
        raise HTTPException(status_code=409, detail=SIGN_IN_OFF)
    if not isinstance(admin, dict) or not admin.get("username") or not admin.get("user_id") \
            or admin.get("role") != "admin":
        raise HTTPException(status_code=403, detail=NOT_AN_ADMIN)
    return str(admin["username"])


def _account_row(u: dict, factors: Optional[dict]) -> dict:
    from agentic_core.auth import core
    uid = u.get("user_id")
    held = (factors or {}).get(uid) if isinstance(uid, str) else None
    on = isinstance(held, dict) and not held.get("pending") and isinstance(held.get("secret"), str)
    from agentic_core.auth import second_factor as sf
    from agentic_core.auth import entity_service as _es111
    return {"username": u.get("username"), "role": u.get("role"),
            "review_kind": core._review_kind_of(u), "review_mode": u.get("review_mode") if core._review_kind_of(u)
            else None,
            "suspended": core.is_suspended(u), "suspended_at": u.get("suspended_at") if core.is_suspended(u) else None,
            "suspended_by": u.get("suspended_by") if core.is_suspended(u) else None,
            "access_revoked": core.access_revoked(u),
            "second_factor_enrolled": (None if factors is None else on),
            "second_factor_required": bool(sf.required(u)),
            "created_at": u.get("created_at"),
            #  G111 review 1 - a service identity is listed as one, never as a person (no key on any other row)
            **({"service_identity": _es111.said(u), "counted_as_person": False} if _es111.looks_like(u) else {})}


def _console_said(user) -> dict:
    return {"auth_enabled": True, "may_act": True,
            "said": ("The administrator's console: every act is recorded under your name in the history below, and a "
                     "suspension removes nothing.")}


# ── the reads ────────────────────────────────────────────────────────────────────────────────────────────────────
@router.get("/accounts")
async def console_accounts(user: dict | None = Depends(require_console_admin)) -> Dict[str, Any]:
    """Every account: its name, role, review kind, suspended or not, second factor enrolled or not. No secret or hash."""
    from agentic_core.auth import core, second_factor as sf
    if user is None:
        return {"auth_enabled": False, "accounts": [], "may_act": False, "said": SIGN_IN_OFF}
    if not isinstance(user, dict):
        raise HTTPException(status_code=403, detail=NOT_AN_ADMIN)
    users = core._load_users_strict()
    try:
        factors = sf.read_store()
    except sf.Unread:
        factors = None
    rows = [_account_row(u, factors) for _n, u in sorted(users.items()) if isinstance(u, dict)]
    from agentic_core.auth import entity_service as _es111
    return {**_console_said(user), "accounts": rows, "total": len(rows),
            #  G111 review 1 - the people among them (core's GET /api/v1/auth/users counts them the same way)
            "people": sum(1 for u in users.values() if _es111.is_person(u)),
            "service_identities": sum(1 for u in users.values() if _es111.looks_like(u)),
            "assignable_roles": list(ASSIGNABLE_ROLES),
            **({"second_factor_store": sf.STORE_UNREAD} if factors is None else {})}


@router.get("/actions")
async def console_actions(user: dict | None = Depends(require_console_admin)) -> Dict[str, Any]:
    """The audit history of every administrator's act, newest first."""
    if user is None:
        return {"auth_enabled": False, "actions": [], "said": SIGN_IN_OFF}
    if not isinstance(user, dict):
        raise HTTPException(status_code=403, detail=NOT_AN_ADMIN)
    acts, bad = read_actions()
    acts = list(reversed(acts))
    return {**_console_said(user), "actions": acts[:ACTS_SHOWN], "total": len(acts), "unreadable_lines": bad,
            "basis": ("Append-only: each act is one line, written before the change itself; no route edits or removes "
                      "a line.")}


@router.get("/identity")
async def console_identity(user: dict | None = Depends(require_console_admin)) -> Dict[str, Any]:
    """G46 (W1901, P6.1 clauses 3-4) - each teacher's onboarding record (who named them and on what basis, in the
    Owner's words) and each institution's name, administrator and counts (no member's name). Reads only: a teacher is
    onboarded and an institution made by the Owner's own commands on the machine, never here."""
    from agentic_core.religious_domain import institutions as _in46, teachers as _te46
    if user is None:
        return {"auth_enabled": False, "teachers": [], "institutions": [], "said": SIGN_IN_OFF}
    if not isinstance(user, dict):
        raise HTTPException(status_code=403, detail=NOT_AN_ADMIN)
    try:
        teachers, insts = _te46.admin_list(), _in46.admin_list()
    except (_te46.Refusal, _in46.Refusal) as r:
        raise HTTPException(status_code=r.status, detail=r.detail)
    return {**_console_said(user), "teachers": teachers, "institutions": insts,
            "second_educator": _te46.second_educator(user),
            "basis": ("Reads only: a teacher's onboarding is recorded, and an institution made, by the Owner's own "
                      "commands on the machine; nothing here names, makes or removes either.")}


@router.get("/moderation")
async def console_moderation(user: dict | None = Depends(require_console_admin)) -> Dict[str, Any]:
    """G48 (W1902, P6.2 clause 2) - the roster of named moderators and how many cases, appeals and takedowns stand (no
    case's words). Reads only: a moderator is rostered by the Owner's own command on the machine, never here; the Owner,
    rostered, decides from the moderation queue under their own name."""
    from agentic_core.religious_domain import moderation as _mo48
    if user is None:
        return {"auth_enabled": False, "moderation": None, "said": SIGN_IN_OFF}
    if not isinstance(user, dict):
        raise HTTPException(status_code=403, detail=NOT_AN_ADMIN)
    try:
        summary = _mo48.admin_summary()
    except _mo48.Refusal as r:
        raise HTTPException(status_code=r.status, detail=r.detail)
    return {**_console_said(user), "moderation": summary,
            "you_moderate": _mo48.moderator_of(user) is not None}


@router.get("/counts")
async def console_counts(user: dict | None = Depends(require_console_admin)) -> Dict[str, Any]:
    """G48 (W1910, P6.5 clause 4) - the platform's counts: people who gave permission to be counted, never fewer than
    the minimum group size, review and demo accounts, children, testers and administrators never counted; no count
    names or ranks anyone and nothing here trains a model (religious_domain/counts.py)."""
    from agentic_core.religious_domain import circle as _ci48, counts as _co48, institutions as _in48
    if user is None:
        return {"auth_enabled": False, "counts": None, "said": SIGN_IN_OFF}
    if not isinstance(user, dict):
        raise HTTPException(status_code=403, detail=NOT_AN_ADMIN)
    try:
        got = _co48.platform_counts()
    except (_co48.Refusal, _ci48.Refusal, _in48.Refusal) as r:
        raise HTTPException(status_code=r.status, detail=r.detail)
    return {**_console_said(user), "counts": got}


@router.get("/settings")
async def console_settings(user: dict | None = Depends(require_console_admin)) -> Dict[str, Any]:
    """The platform's settings: a fixed list of keys, each with its value (None when not set)."""
    if user is None:
        return {"auth_enabled": False, "settings": [], "said": SIGN_IN_OFF}
    if not isinstance(user, dict):
        raise HTTPException(status_code=403, detail=NOT_AN_ADMIN)
    held = read_settings()
    return {**_console_said(user),
            "settings": [{"key": k, "value": held.get(k), "says": v["says"], "kind": v["kind"],
                          **({"choices": list(v["choices"])} if v["kind"] == "choice" else {"max": v["max"]})}
                         for k, v in SETTINGS.items()]}


# ── the acts ─────────────────────────────────────────────────────────────────────────────────────────────────────
class RoleRequest(BaseModel):
    role: str


class SettingRequest(BaseModel):
    key: str
    value: str


def _act_on_account(username: str, admin: dict, mutate):
    """Under the users store's lock: the account read whole, `mutate(acct, users)` -> (act, before, after, extra) or
    raises; the history's line written; then the store. Returns (acct, line, extra)."""
    from agentic_core.auth import core
    by = _actor(admin)
    with core._users_mutation():
        users = core._load_users_strict()
        acct = users.get(username)
        if not isinstance(acct, dict):
            raise HTTPException(status_code=404, detail=NO_ACCOUNT.format(name=username))
        act, before, after, extra, write = mutate(acct, users, by)
        if act is None:
            return acct, None, extra
        try:
            line = record(by, username, act, before, after)
        except OSError:
            raise HTTPException(status_code=503, detail=HISTORY_UNWRITTEN) from None
        then = extra.pop("then", None)                 # a change outside the users store, made once the line is
        if then:                                       # written
            then()
        if write:
            core._save_users(users)
    return acct, line, extra


@router.post("/accounts/{username}/role")
async def console_set_role(username: str, req: RoleRequest, admin: dict = Depends(require_admin)) -> Dict[str, Any]:
    """An audited role change: user, viewer or reviewer, never to or from an administrator."""
    from agentic_core.auth import core, testers
    if not isinstance(admin, dict):
        raise HTTPException(status_code=403, detail=NOT_AN_ADMIN)
    if req.role not in ASSIGNABLE_ROLES:
        raise HTTPException(status_code=409, detail=ROLE_REFUSED.format(role=req.role))

    def mutate(acct, users, by):
        if acct.get("role") == "admin":
            raise HTTPException(status_code=409, detail=NOT_AN_ADMINS_ACT.format(what="given another role"))
        if core._review_kind_of(acct) or core.is_child_account(acct) or testers.is_synthetic(acct):
            raise HTTPException(status_code=409, detail=ROLE_IS_THE_COMMANDS)
        from agentic_core.auth import entity_service as _es111
        if _es111.looks_like(acct):      # G111 review 1 - a service identity is never given a person's role
            raise HTTPException(status_code=409, detail=ROLE_IS_THE_COMMANDS)
        was = acct.get("role")
        from agentic_core.auth import account_origin
        #  G146 review 1 - a reviewer's account with no record of how it was made: this named act is its record
        unsaid = was == req.role == core.REVIEWER_ROLE and account_origin.unrecorded(acct)
        if was == req.role and not unsaid:
            return None, was, was, {"already": True}, False
        #  G123 review 1 - a reviewer's account made an ordinary one is an account for someone other than the Owner
        #  made past the core's gate (register and invite let a reviewer's through): it reads the same gate
        if was == core.REVIEWER_ROLE and not unsaid:
            why = core.core_gate_refusal(review=False, owner_own=core.is_owners_own_name(
                username, user_id=acct.get("user_id")))     # G136a (FU-3135) - an existing account: by its id
            if why:
                raise HTTPException(status_code=403, detail=why)
            #  G146 (FU-3134) - made an ordinary account through the gate
            account_origin.stamp(acct, "role change", gate_asked=True)
        if req.role == core.REVIEWER_ROLE:           # G146 review 1 - made a reviewer's: the gate was not asked for it
            account_origin.stamp(acct, "role change", gate_asked=False)
        acct["role"] = req.role
        return "role changed", {"role": was}, {"role": req.role}, {"already": False}, True
    acct, line, extra = _act_on_account(username, admin, mutate)
    if line and req.role == core.REVIEWER_ROLE:          # W1711 - a reviewer's name is kept as one for good
        from agentic_core.auth import names
        names.record_reviewer(username, acct.get("user_id"))
    return {"username": username, "role": acct.get("role"), "already": extra.get("already", False), "recorded": line}


@router.post("/accounts/{username}/suspend")
async def console_suspend(username: str, admin: dict = Depends(require_admin)) -> Dict[str, Any]:
    """Suspend an account: reversible, under the administrator's name; every sign-in ended; nothing removed."""
    from agentic_core.auth import core
    if not isinstance(admin, dict):
        raise HTTPException(status_code=403, detail=NOT_AN_ADMIN)

    def mutate(acct, users, by):
        if acct.get("role") == "admin":
            raise HTTPException(status_code=409, detail=NOT_AN_ADMINS_ACT.format(what="suspended"))
        if acct.get("user_id") == admin.get("user_id"):
            raise HTTPException(status_code=409, detail=NOT_ONESELF)
        if core.is_suspended(acct):
            return None, None, None, {"already": True, "ended": 0}, False
        ended = len(core._live_chains(acct, time.time()))
        stamp = _stamp()
        acct.update({core.SUSPENDED: True, "suspended_by": by, "suspended_at": stamp})
        core.end_every_sign_in(acct, how=core.ENDED_BY_SUSPENSION)   # W1957b review 1 - said once it is lifted
        return ("suspended", {"suspended": False}, {"suspended": True, "suspended_at": stamp},
                {"already": False, "ended": ended}, True)
    acct, line, extra = _act_on_account(username, admin, mutate)
    return {"username": username, "suspended": True, "already_suspended": extra["already"],
            "suspended_by": acct.get("suspended_by"), "suspended_at": acct.get("suspended_at"),
            "sign_ins_ended": extra["ended"], "kept": KEPT_SAID, "recorded": line,
            "sign_in_now_says": core.suspended_said(acct)}


@router.post("/accounts/{username}/unsuspend")
async def console_unsuspend(username: str, admin: dict = Depends(require_admin)) -> Dict[str, Any]:
    """Lift a suspension: sign-in is restored (the account signs in again); the history keeps both acts."""
    from agentic_core.auth import core
    if not isinstance(admin, dict):
        raise HTTPException(status_code=403, detail=NOT_AN_ADMIN)

    def mutate(acct, users, by):
        if not core.is_suspended(acct):
            return None, None, None, {"already": True}, False
        acct.update({core.SUSPENDED: False, "unsuspended_by": by, "unsuspended_at": _stamp()})
        return "suspension lifted", {"suspended": True}, {"suspended": False}, {"already": False}, True
    acct, line, extra = _act_on_account(username, admin, mutate)
    return {"username": username, "suspended": False, "already_not_suspended": extra["already"], "recorded": line,
            "said": "The suspension is lifted: the account signs in again as before."}


@router.post("/accounts/{username}/second-factor/reset")
async def console_reset_second_factor(username: str, admin: dict = Depends(require_admin)) -> Dict[str, Any]:
    """Reset a non-administrator's second factor (an audited act): cleared, every sign-in ended."""
    from agentic_core.auth import core, second_factor as sf
    if not isinstance(admin, dict):
        raise HTTPException(status_code=403, detail=NOT_AN_ADMIN)

    def mutate(acct, users, by):
        if acct.get("role") == "admin":
            raise HTTPException(status_code=409, detail=(
                "Nobody resets an administrator's second factor over HTTP: the Owner does it on the machine (python -m "
                "agentic_core.auth.second_factor reset NAME). Nothing was changed."))
        try:
            had = sf.entry_of(acct) is not None
        except sf.Unread:
            raise HTTPException(status_code=503, detail=sf.STORE_UNREAD) from None

        def then():
            try:
                sf.clear(acct.get("user_id"))
            except sf.Unread:
                raise HTTPException(status_code=503, detail=sf.STORE_UNREAD) from None
        core.end_every_sign_in(acct, how=core.ENDED_BY_FACTOR_RESET)   # W1957b review 1 - says why
        return "second factor reset", {"enrolled": had}, {"enrolled": False}, {"had": had, "then": then}, True
    acct, line, extra = _act_on_account(username, admin, mutate)
    return {"username": username, "second_factor_enrolled": False, "had_one": extra["had"], "recorded": line,
            "said": ("Its second factor is cleared and every sign-in it held is ended: at its next sign-in the password "
                     "alone signs in, and it may enrol again (it must, first, if its account requires one).")}


@router.post("/settings")
async def console_set_setting(req: SettingRequest, admin: dict = Depends(require_admin)) -> Dict[str, Any]:
    """Change one of the platform's settings (a fixed list of keys); audited."""
    from agentic_core.config import atomic_write_json, read_json_strict, store_lock
    if not isinstance(admin, dict):
        raise HTTPException(status_code=403, detail=NOT_AN_ADMIN)
    by = _actor(admin)
    if req.key not in SETTINGS:
        raise HTTPException(status_code=422, detail=NO_SUCH_SETTING.format(key=req.key, keys=", ".join(SETTINGS)))
    value = _checked(req.key, req.value)
    p = _settings_path()
    with store_lock(p):
        read_settings()                                # 503 on a store not read whole: never written over
        held = read_json_strict(p, {}, expect=dict)
        before = held.get(req.key)
        if before == value:
            return {"key": req.key, "value": value, "already": True, "recorded": None}
        try:
            line = record(by, "the platform", "setting changed", {req.key: before}, {req.key: value})
        except OSError:
            raise HTTPException(status_code=503, detail=HISTORY_UNWRITTEN) from None
        held[req.key] = value
        pathlib.Path(p).parent.mkdir(parents=True, exist_ok=True)
        atomic_write_json(p, held)
    return {"key": req.key, "value": value, "already": False, "recorded": line}
