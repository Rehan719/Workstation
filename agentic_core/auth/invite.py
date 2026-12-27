"""W1671 (P4.1) - the smallest safe invite flow: an administrator invites a person, and the person sets their own
password from a single-use link.

The Owner's request of 2026-11-27: one outside reviewer is invited in early January 2027. An administrator creates
the account on the live site (Settings, "Invite a person"); the platform sends no email; the Owner copies the link
the page shows once into a message of their own; the person opens it and sets their own password, which no one else
sees; self-serve sign-up stays off. Two routes:

  POST /api/v1/auth/invite        - administrators only. Takes a name, an email address and a role (INVITE_ROLES)
                                    and creates an INVITED account under the email address: it has no password and
                                    cannot sign in. Answers ONCE with a single-use set-password link: a random
                                    token of TOKEN_BYTES bytes, URL-safe, in the link's fragment (#token=...), so a
                                    browser opening the link never sends it to the server and no access log holds
                                    it. Only the token's SHA-256 is stored, on the account's record, with the
                                    account's id and the moment LINK_TTL_HOURS ahead when it expires. Inviting the
                                    same email again, while its account is still invited, replaces the link it held:
                                    the old one no longer works.
  POST /api/v1/auth/set-password  - public: the link's page sends the token and the new password, twice. The password
                                    rules are set_password's (MIN_LENGTH characters, the same twice), with at most
                                    MAX_LENGTH, what the hasher takes, and text the hasher can encode (review 2), and
                                    they are read first, so what they say tells nothing about the token. A token is
                                    only ever URL-safe characters, and anything else is no token (review 2). The
                                    token's hash is compared with every stored one in constant time
                                    (hmac.compare_digest), then its expiry, that it is unused and that no one revoked
                                    the account's access (W1672's mark, REVOKED_MARK); the password is set, the link
                                    retired and every sign-in of the account ended, in one write under the users
                                    store's lock. Nothing is signed in: the person then signs in normally. A used,
                                    expired or unknown token, or one that is not a token at all, gets one plain
                                    refusal (LINK_REFUSED) that does not say which, and writes nothing.

With AUTH_ENABLED off both routes refuse: with sign-in off there is no account to invite a person into. The token,
the link and the password are never logged, never put in an exception or another answer, and never written to a
file: the store holds the hash. The account is read from and written to the users store whole, under its lock
(core._users_mutation, read_json_strict, core._save_users), so a store that cannot be read whole is never written.
The roles are W1672's to set: until it lands, an invitation's only role is "reviewer".

W1673 (the eleven tester roles, agentic_core/auth/testers.py): an invitation may also carry a tester role, one of the
eleven, and the synthetic mark of an AI tester's account, made up for a test. Either makes it a reviewer's invitation:
every tester is a reviewer account on W1672's floor, and the tester role grants nothing. An unknown tester role is
refused; the child learner's is refused unless this process runs inside a tester sandbox (testers.in_tester_sandbox,
read at the call: the sandbox's marker, its data roots and this users store), whatever ENVIRONMENT says, so no child
account is made on the live site; a synthetic account's address is a made-up one, at example.com, example.co.uk or
example.org. Every refusal is made before anything is written. The account record keeps both, and the one answer
says them; a person's invitation that carries neither is exactly as before. GET /api/v1/auth/tester-roles,
administrators only, lists the roles and which of them can be invited on this machine.
"""
from __future__ import annotations

import hashlib
import hmac
import re
import secrets
import time
import uuid
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, StrictBool, StrictStr

from agentic_core.auth import core
from agentic_core.auth import testers                 # W1673 - the tester roles
from agentic_core.auth.set_password import MIN_LENGTH

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])

INVITE_ROLES = ("reviewer",)          # W1672 sets the role list; until it lands an invitation is a reviewer's
INVITED = "invited"                   # an account's status from its invitation until its password is set
ACTIVE = "active"
LINK_FIELD = "set_password_link"      # on the account record: {"token_sha256", "account_id", "exp", ...}, never the token
TOKEN_BYTES = 32
LINK_TTL_HOURS = 72
LINK_TTL_S = LINK_TTL_HOURS * 3600
LINK_PATH = "/set-password#token="    # the page's own address goes before it; the token rides in the fragment
SET_BY_LINK = "set-by-invite-link"
SET_BY_RECOVERY_LINK = "set-by-recovery-link"     # W1711 - recover_account's link, on an active account
RECOVERY = "recovery"                             # W1711 - the purpose recover_account writes on such a link
_TOKEN_CHARS = (32, 256)              # what is hashed at all: shorter or longer is not a token this route issued
#  review 2 - secrets.token_urlsafe gives only these characters: anything else (a lone surrogate, which cannot be encoded
#  to be hashed, was a 500) is not a token this route issued, and gets the one refusal
_TOKEN_SHAPE = re.compile(r"[A-Za-z0-9_-]{%d,%d}" % _TOKEN_CHARS)
#  review 1 - W1672's revoke marks the account record (core.REVOKED, "access_revoked") and keeps the account, so a link
#  sent to an account whose access was revoked before its password was set would still have set it: any value but none
#  under this name stops the link, and an invitation is not made again over such an account
REVOKED_MARK = "access_revoked"
#  review 1 - the password hasher (passlib) takes no password longer than this: a longer one was a 500 from a live link
MAX_LENGTH = 4096
_NO_STORE = {"Cache-Control": "no-store", "Pragma": "no-cache"}

SEND_IT_YOURSELF = "Send this link from your own email. It works once and expires in 72 hours."
SHOWN_ONCE = ("This link is shown once, in this answer only. The platform sent no email and keeps only the link's "
              "SHA-256, with the account's id and when it expires.")
LINK_REFUSED = ("This link cannot be used. A link works once and for 72 hours: ask the person who sent it to you for "
                "a new one. Nothing was changed.")
NOTHING_TO_INVITE_INTO = ("Sign-in is off (single-user mode), so there is no account to invite a person into: nothing "
                          "was created. An invitation needs AUTH_ENABLED on.")
NO_ACCOUNT_TO_SET = ("Sign-in is off (single-user mode), so there is no account whose password a link could set: "
                     "nothing was changed.")
UNENCODABLE = ("The password holds a character that is not text (an unpaired surrogate), which cannot be stored: "
               "nothing was changed.")
NOT_A_REQUEST = ("Send the link's token and the new password, twice, as JSON (token, password, password_again): "
                 "nothing was changed.")
SIGNED_IN_NOTHING = ("Your password is set. Sign in with your email address and the new password: this page signed "
                     "nothing in, and the link no longer works.")
#  W1673 - the tester roles' refusals, each made before anything is written
TESTER_IS_A_REVIEWER = ("A tester's invitation, and a synthetic AI tester's, is a reviewer's: every tester is a reviewer "
                        "account, and its tester role grants nothing. Nothing was created.")
OWNER_TESTER_IS_AN_ADMIN = ("The Owner role's tester is a made-up administrator, invited as one (admin) and only inside a "
                            "tester sandbox. Nothing was created.")
OWNER_TESTER_IS_SYNTHETIC = ("The Owner role is an AI tester's alone, never a person's: its account is synthetic. Nothing "
                             "was created.")
NOT_A_TESTER_ROLE = "An invitation's tester role is one of: " + ", ".join(testers.ROLE_IDS) + ". Nothing was created."
SYNTHETIC_AT_EXAMPLE = ("A synthetic AI tester's address is a made-up one, at " + ", ".join(testers.EXAMPLE_DOMAINS[:-1])
                        + " or " + testers.EXAMPLE_DOMAINS[-1] + ": nothing was created.")
TESTERS_ARE_REVIEWERS = ("Every tester is a reviewer account with a tester role: the role names what the account tests "
                         "and grants nothing, and a synthetic AI tester's account and every record it makes are marked "
                         "AI-simulated.")
INVITABLE_HERE = "Invited as a reviewer in this role: the reviewer's floor holds, and the role grants nothing more."
CHILD_LEARNER_HERE = ("This machine runs inside a tester sandbox, so a child learner's account can be made here, inside "
                      "it, as a reviewer's.")
CHILD_LEARNER_NOT_HERE = ("A child learner's account exists only inside a tester sandbox, and this machine is not one, "
                          "so it cannot be invited here.")
#  G103 - the other sandbox-only roles, said the same way
SANDBOX_ROLE_HERE = "This machine runs inside a tester sandbox, so this role's account can be made here, inside it."
SANDBOX_ROLE_NOT_HERE = ("This role's account exists only inside a tester sandbox, and this machine is not one, so it "
                         "cannot be invited here.")
_EMAIL = re.compile(r"[A-Za-z0-9._%+'-]{1,64}@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,24}")


class InviteRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str
    email: str
    role: str
    #  W1673 - an AI tester's or a person's tester role (one of the eleven), and the mark of a synthetic AI tester
    tester_role: Optional[StrictStr] = None
    synthetic: StrictBool = False
    #  G58 (FU-2666) - a reviewer's access: how many days it lasts and the areas it reaches (defaults when not given)
    reviewer_days: Optional[int] = None
    reviewer_scope: Optional[list] = None


def _now_stamp(t: float) -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(t))


def _digest(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _store_whole() -> dict:
    """The users store read whole, under the caller's hold on its lock: one that cannot be read whole is never taken
    as empty, so nothing is written over it."""
    from agentic_core.config import StoreUnavailable, read_json_strict
    try:
        users = read_json_strict(core._USER_STORE, None, dict)
    except StoreUnavailable:
        raise HTTPException(status_code=503, detail=("The users store could not be read whole, so nothing was "
                                                     "changed.")) from None
    if users is None:
        raise HTTPException(status_code=503, detail="There is no users store yet, so nothing was changed.")
    return users


def _is_invited(acct) -> bool:
    """An account made by an invitation whose password has not been set, and whose access no one has revoked (review
    1, W1672's mark): it cannot sign in, and only such an account's link works."""
    if not (isinstance(acct, dict) and acct.get("status") == INVITED and acct.get("hashed_password") is None):
        return False
    return not acct.get(REVOKED_MARK)


def _held_link(users: dict, token):
    """The (name, account) whose live, unused link this token is, or None, said the same way whatever the reason.
    Every stored hash is compared, each in constant time; then the link's expiry, that it is the account's own (its
    account id) and that the account is still waiting to set its password."""
    if not isinstance(token, str) or not (_TOKEN_CHARS[0] <= len(token) <= _TOKEN_CHARS[1]) \
            or not _TOKEN_SHAPE.fullmatch(token):
        return None
    given = _digest(token).encode("ascii")
    hit = None
    for name, acct in users.items():
        rec = acct.get(LINK_FIELD) if isinstance(acct, dict) else None
        held = rec.get("token_sha256") if isinstance(rec, dict) else None
        if isinstance(held, str) and hmac.compare_digest(held.encode("utf-8"), given) and hit is None:
            hit = (name, acct, rec)
    if hit is None:
        return None
    name, acct, rec = hit
    exp = rec.get("exp")
    if not isinstance(exp, (int, float)) or isinstance(exp, bool) or exp <= time.time():
        return None
    if rec.get("account_id") != acct.get("user_id") or not (_is_invited(acct) or _is_recovering(acct, rec)):
        return None
    return name, acct


def _is_recovering(acct, rec) -> bool:
    """W1711 (FU-1931) - an active account given a recovery link over SSH (agentic_core/auth/recover_account.py): it
    holds a password, its access is not revoked, it is not the admin (set_password is the admin's way), and the link
    says it is recovery's."""
    return (isinstance(acct, dict) and isinstance(rec, dict) and rec.get("purpose") == RECOVERY
            and isinstance(acct.get("hashed_password"), str) and not acct.get(REVOKED_MARK)
            and acct.get("role") != "admin" and acct.get("username") != "admin")


def _refused(status: int, detail: str) -> HTTPException:
    return HTTPException(status_code=status, detail=detail)


@router.post("/invite")
async def invite(req: InviteRequest, admin: dict = Depends(core.require_admin)):
    """W1671 - an administrator invites a person: an invited account under their email address, and its single-use
    set-password link, answered once."""
    if not core.auth_enabled():
        raise _refused(409, NOTHING_TO_INVITE_INTO)
    core._require_auth_deps()
    name = " ".join(str(req.name).split())
    email = str(req.email).strip().lower()
    role = str(req.role).strip()
    if not 1 <= len(name) <= 100 or any(ord(c) < 32 or ord(c) == 127 for c in name):
        raise _refused(422, "A name of 1 to 100 characters is needed: nothing was created.")
    if len(email) > 254 or not _EMAIL.fullmatch(email):
        raise _refused(422, "That is not an email address this page takes: nothing was created.")
    #  W1673 - a tester role and the synthetic mark, each checked before anything is written; an invitation that
    #  carries neither is a person's, as before
    tester_role = None if req.tester_role is None else req.tester_role.strip()
    synthetic = req.synthetic is True
    marked = tester_role is not None or synthetic
    #  G103 - the one exception is the Owner role: a made-up administrator, synthetic always, in a sandbox alone. An
    #  administrator's account in any other tester role, and the Owner role under any other account role, are refused
    owner_tester = tester_role == testers.OWNER_ROLE
    if marked and role != (testers.account_role(tester_role) if owner_tester else core.REVIEWER_ROLE):
        raise _refused(422, OWNER_TESTER_IS_AN_ADMIN if owner_tester else TESTER_IS_A_REVIEWER)
    if tester_role is not None and tester_role not in testers.ROLE_IDS:
        raise _refused(422, NOT_A_TESTER_ROLE)
    if owner_tester and not synthetic:
        raise _refused(422, OWNER_TESTER_IS_SYNTHETIC)
    if synthetic and not testers.example_address(email):
        raise _refused(422, SYNTHETIC_AT_EXAMPLE)
    #  the child learner's account only inside a tester sandbox, whatever ENVIRONMENT says: the sandbox's marker, its
    #  data roots and the users store this invitation would write to are read now
    if tester_role in testers.SANDBOX_ONLY and not testers.in_tester_sandbox(core._USER_STORE):
        raise _refused(409, testers.sandbox_only_said(tester_role))
    if role not in INVITE_ROLES and not owner_tester:
        raise _refused(422, f"An invitation's role is one of: {', '.join(INVITE_ROLES)}. Nothing was created.")
    why = core._reserved_name_refusal(email, admin_register=False)
    if why:
        raise _refused(409, why)
    #  G123 (P18.14 clause 4) - an invitation that is neither a reviewer's nor a made-up tester's opens the un-held core
    #  to a person: it reads the release gate and is refused while the core's rows are open (it can only refuse)
    why = core.core_gate_refusal(review=role == core.REVIEWER_ROLE or synthetic)
    if why:
        raise _refused(403, why)
    access = None
    if role == core.REVIEWER_ROLE and not synthetic:     # G58 (FU-2666) - an outside reviewer's expiry and scope
        try:
            access = core.reviewer_access_record(req.reviewer_days, req.reviewer_scope,
                                                 by=admin.get("username") if isinstance(admin, dict) else None)
        except ValueError as exc:
            raise _refused(422, f"{exc}; nothing was created.") from None
    elif req.reviewer_days is not None or req.reviewer_scope is not None:
        raise _refused(422, "Only an outside reviewer's invitation takes an expiry and a scope; nothing was created.")
    token = secrets.token_urlsafe(TOKEN_BYTES)
    now = time.time()
    exp = now + LINK_TTL_S
    with core._users_mutation():
        users = _store_whole()
        from agentic_core.auth import names
        if names.twin(users, email):
            raise _refused(409, "An account already holds this email address written another way: nothing was "
                                "changed.")
        acct = users.get(email)
        replaced = False
        if acct is not None:
            if not _is_invited(acct):
                raise _refused(409, "An account already holds this email address and is not one waiting to set its "
                                    "password: nothing was changed.")
            replaced = isinstance(acct.get(LINK_FIELD), dict)
        else:
            acct = {"user_id": str(uuid.uuid4()), "username": email, "email": email, "hashed_password": None,
                    "status": INVITED, "created_at": _now_stamp(now), "api_keys": []}
            users[email] = acct
        acct.update(display_name=name, role=role, invited_at=_now_stamp(now),
                    invited_by=(admin.get("username") if isinstance(admin, dict) else None))
        if access is not None:                           # G58 (FU-2666)
            acct[core.REVIEWER_ACCESS] = access
        else:
            acct.pop(core.REVIEWER_ACCESS, None)
        #  W1673 - the tester role and the synthetic mark, kept on the account; an invitation again as a person takes
        #  them off (nothing is kept under an account before its password is set)
        if marked:
            acct[testers.TESTER_ROLE_FIELD], acct[testers.SYNTHETIC] = tester_role, synthetic
        else:
            acct.pop(testers.TESTER_ROLE_FIELD, None)
            acct.pop(testers.SYNTHETIC, None)
        acct[LINK_FIELD] = {"token_sha256": _digest(token), "account_id": acct["user_id"], "exp": exp,
                            "issued_at": _now_stamp(now), "expires_at": _now_stamp(exp)}
        from agentic_core.auth import account_origin     # G146 (FU-3134) - the route that made it, and whether the
        account_origin.stamp(acct, "invitation",         # core's gate was asked for it (not a reviewer's or a tester's)
                             gate_asked=not (role == core.REVIEWER_ROLE or synthetic))
        core._save_users(users)
    if role == core.REVIEWER_ROLE:                         # W1711 - a reviewer's name kept in the names' history
        from agentic_core.auth import names
        names.record_reviewer(email, acct["user_id"], users)
    answer = {
        "status": INVITED, "username": email, "name": name, "role": role, "replaced_an_unused_link": replaced,
        "link": LINK_PATH + token, "expires_at": _now_stamp(exp), "expires_in_hours": LINK_TTL_HOURS,
        "said": SEND_IT_YOURSELF, "shown_once": SHOWN_ONCE, "email_sent": False,
        "signed_in": "The account has no password and cannot sign in until the person sets one from the link."}
    if marked:                    # W1673 - the tester role and the synthetic mark, said in the one answer
        answer.update({testers.TESTER_ROLE_FIELD: tester_role, testers.SYNTHETIC: synthetic})
    return JSONResponse(headers=_NO_STORE, content=answer)


@router.post("/set-password")
async def set_password_from_link(request: Request):
    """W1671 - the public half: the person the link was sent to sets their own password. Nothing is signed in."""
    if not core.auth_enabled():
        raise _refused(409, NO_ACCOUNT_TO_SET)
    core._require_auth_deps()
    try:
        body = await request.json()
    except Exception:                    # noqa: BLE001 - a body that is not JSON is refused in a sentence, never echoed
        body = None
    if not isinstance(body, dict):
        raise _refused(422, NOT_A_REQUEST)
    token, password, again = body.get("token"), body.get("password"), body.get("password_again")
    if not isinstance(password, str) or not isinstance(again, str):
        raise _refused(422, NOT_A_REQUEST)
    #  the password rules first: what they say tells nothing about the token
    if len(password) < MIN_LENGTH:
        raise _refused(422, f"The password is shorter than {MIN_LENGTH} characters: nothing was changed.")
    if len(password) > MAX_LENGTH:
        raise _refused(422, f"The password is longer than {MAX_LENGTH} characters: nothing was changed.")
    if again != password:
        raise _refused(422, "The two passwords differ: nothing was changed.")
    #  review 2 - a lone surrogate cannot be encoded for the hasher: it was a 500 from a live link and a refusal from an
    #  unknown one, so the answer told which the token was
    try:
        password.encode("utf-8")
    except UnicodeEncodeError:
        raise _refused(422, UNENCODABLE) from None
    found = _held_link(core._load_users(), token)
    if found is None:
        raise _refused(400, LINK_REFUSED)
    hashed = core._pwd_ctx.hash(password)
    with core._users_mutation():
        users = _store_whole()
        held = _held_link(users, token)                  # again, whole, under the store's lock: used once only
        if held is None or held[0] != found[0]:
            raise _refused(400, LINK_REFUSED)
        username, acct = held
        _recovery = (acct.get(LINK_FIELD) or {}).get("purpose") == RECOVERY     # W1711
        acct["hashed_password"] = hashed
        acct["password_source"] = SET_BY_RECOVERY_LINK if _recovery else SET_BY_LINK
        acct["password_set_at"] = _now_stamp(time.time())
        acct["status"] = ACTIVE
        acct.pop(LINK_FIELD, None)                       # the link is retired in the same write
        core.end_every_sign_in(acct)                     # W1503 - a password change ends every sign-in
        try:
            core._save_users(users)
        except OSError:
            raise _refused(503, "The password could not be saved, so nothing was changed and the link still works: "
                                "try again later.") from None
    return JSONResponse(headers=_NO_STORE, content={"status": "password set", "username": username,
                                                    "signed_in": False, "said": SIGNED_IN_NOTHING})


def _basis(role_id: str, can: bool) -> str:
    if role_id == "child-learner":
        return CHILD_LEARNER_HERE if can else CHILD_LEARNER_NOT_HERE
    if role_id in testers.SANDBOX_ONLY:
        return SANDBOX_ROLE_HERE if can else SANDBOX_ROLE_NOT_HERE
    return INVITABLE_HERE


@router.get("/tester-roles")
async def list_tester_roles(_admin: dict = Depends(core.require_admin)):
    """W1673 - THE TESTER ROLES (twenty since G103), for the invite page (administrators only): each role's label, who it stands
    for, its main task, whether it may run on the live site, and whether it can be invited on this machine (a sandbox-only
    role's only inside a tester sandbox, read now). With sign-in off there is no account to invite a person into."""
    if not core.auth_enabled():
        raise _refused(409, NOTHING_TO_INVITE_INTO)
    here = testers.in_tester_sandbox(core._USER_STORE)
    roles = []
    for r in testers.TESTER_ROLES:
        can = testers.invitable_here(r["id"], here)
        roles.append({"id": r["id"], "label": r["label"], "stands_for": r["stands_for"], "main_task": r["main_task"],
                      "live": r["live"], "invitable_here": can,
                      "account": r["account"], "invitable_basis": _basis(r["id"], can)})
    return {"roles": roles, "in_a_tester_sandbox": here, "invite_role": core.REVIEWER_ROLE,
            "ai_simulated_label": testers.AI_SIMULATED_LABEL, "basis": TESTERS_ARE_REVIEWERS}
