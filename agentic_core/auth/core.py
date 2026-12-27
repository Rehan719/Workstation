"""
IDBO Authentication — JWT tokens + API key support.

Design:
  - Single-user mode (default): no auth required — all endpoints open.
    This preserves backwards compatibility; existing integrations keep working.
  - Multi-user mode (AUTH_ENABLED=true): JWT Bearer tokens required on
    protected endpoints. An issued API key is accepted as the Bearer value: it is found by its
    stored prefix and admitted only when its stored hash verifies (W683). A key does not expire; its owner
    can revoke it, and a revoked key admits nobody.

JWT flow:
  POST /api/v1/auth/token       — username + password → access_token + refresh_token
  POST /api/v1/auth/refresh     — refresh_token → new access_token + new refresh_token; the one given is retired,
                                  and sent again it ends its sign-in (W1503)
  POST /api/v1/auth/register    — create a new user account
  GET  /api/v1/auth/me          — return current user info
  POST /api/v1/auth/api-key     — generate a long-lived API key for the caller
  GET  /api/v1/auth/users       — list users (admin only), each with whether its access is revoked
  POST /api/v1/auth/users/{username}/revoke — admin only: the account's access revoked in one step (W1672)
  POST /api/v1/auth/sign-out-everywhere — the caller ends every sign-in their account holds (W1710); API keys stay
  GET  /api/v1/auth/returns     — admin only: how many people came back, counted across people (W1710)
  /api/v1/auth/second-factor/*  — an authenticator app's codes at sign-in (W1900, agentic_core/auth/second_factor.py)

Roles: admin, user, viewer (reads only) and reviewer (W1672: an invited tester; not an administrator).

User store: data/users.json (file-based; SQLite migration is Phase 5b).
Passwords are bcrypt-hashed. Never stored in plaintext.

Environment variables:
  AUTH_ENABLED      — "true" to require auth (default: "false")
  JWT_SECRET        — signing secret (auto-generated and persisted if not set)
  JWT_ALGORITHM     — default "HS256"
  ACCESS_TOKEN_TTL  — minutes, default 60
  REFRESH_TOKEN_TTL — minutes, default 10080 (7 days)
"""
from __future__ import annotations

import contextlib
import json
import os
import re
import secrets
import time
import uuid
from pathlib import Path
from agentic_core.config import data_path
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from pydantic import BaseModel, Field

# Auth crypto deps (python-jose, passlib) are OPTIONAL. Auth is opt-in
# (AUTH_ENABLED=false by default), so a missing crypto dep must NEVER take the
# whole organism offline — degrade gracefully and surface a clear 503 only if an
# auth endpoint that needs crypto is actually called.
try:
    from jose import JWTError, jwt
    from passlib.context import CryptContext
    _AUTH_DEPS_OK = True
    _AUTH_DEPS_ERR = ""
except ModuleNotFoundError as _e:  # pragma: no cover - environment-dependent
    _AUTH_DEPS_OK = False
    _AUTH_DEPS_ERR = str(_e)

    class JWTError(Exception):  # type: ignore
        """Fallback when python-jose is unavailable."""

    jwt = None  # type: ignore
    CryptContext = None  # type: ignore


def _require_auth_deps() -> None:
    """Raise a clear 503 if an auth operation needs crypto deps that aren't installed."""
    if not _AUTH_DEPS_OK:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Auth crypto dependencies not installed ({_AUTH_DEPS_ERR}). "
                   "Run: pip install 'python-jose[cryptography]' 'passlib[bcrypt]'",
        )

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])

# ── Config ────────────────────────────────────────────────────────────────────

def auth_enabled() -> bool:
    """Read AUTH_ENABLED dynamically (not import-time) so tests and runtime reconfiguration see the
    live value. Default remains single-user mode (false)."""
    return os.getenv("AUTH_ENABLED", "false").lower() == "true"


# retained for backwards compatibility with any external reader; prefer auth_enabled()
_AUTH_ENABLED = auth_enabled()

_SECRET_FILE = data_path("jwt_secret.key")

def _get_jwt_secret() -> str:
    env_secret = os.getenv("JWT_SECRET", "")
    if env_secret:
        return env_secret
    if _SECRET_FILE.exists():
        return _SECRET_FILE.read_text().strip()
    secret = secrets.token_hex(32)
    _SECRET_FILE.parent.mkdir(parents=True, exist_ok=True)
    _SECRET_FILE.write_text(secret)
    return secret


_JWT_SECRET = _get_jwt_secret()
_ALGORITHM = os.getenv("JWT_ALGORITHM", "HS256")
_ACCESS_TTL = int(os.getenv("ACCESS_TOKEN_TTL", "60"))       # minutes
_REFRESH_TTL = int(os.getenv("REFRESH_TOKEN_TTL", "10080"))  # minutes

# ── Crypto ────────────────────────────────────────────────────────────────────

_pwd_ctx = CryptContext(schemes=["pbkdf2_sha256"], deprecated="auto") if _AUTH_DEPS_OK else None
_oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/token", auto_error=False)

# ── User store ────────────────────────────────────────────────────────────────

_USER_STORE = data_path("users.json")


def _load_users() -> dict[str, dict]:
    """THE TOLERANT READ, for readers that write nothing from it (W1710): a store that is missing or cannot be read
    is answered as {}. No writer reads with it: every function in this module that writes the store reads it with
    _load_users_strict() (test_w1710's census reads both, and every caller of this one elsewhere)."""
    if _USER_STORE.exists():
        try:
            return json.loads(_USER_STORE.read_text())
        except Exception:
            pass
    return {}


#  W1710 (FU-1834) - THE USERS STORE IS NEVER REPLACED. The tolerant read above answered {} for a store that is
#  missing, empty, not JSON or unreadable, and it was the write base of the bootstrap, register, signup, login's
#  self-heal and chain start, refresh, the API-key routes and the revoke route: an unreadable store was replaced by any
#  of them with one that held only what that call wrote. Every writer reads with this now. A store that exists and
#  cannot be read whole is never written: the route answers 503 with this sentence (no path, no contents), and with
#  sign-in on get_current_user refuses the same way, so no one is taken for signed out or unknown.
USERS_STORE_UNREAD = ("The users store could not be read whole, so nothing was changed: no account was made, signed "
                      "in, renewed or changed. It is kept as it is, for an administrator to restore on the machine.")


def _load_users_strict() -> dict[str, dict]:
    """W1710 - the users store read whole (read_json_strict, expect=dict): {} only for a store that does not exist;
    one that exists and cannot be read whole raises HTTPException(503, USERS_STORE_UNREAD)."""
    from agentic_core.config import StoreUnavailable, read_json_strict
    try:
        return read_json_strict(_USER_STORE, {}, expect=dict)
    except StoreUnavailable:
        raise HTTPException(status_code=503, detail=USERS_STORE_UNREAD) from None


def users_store_state() -> tuple[bool, str]:
    """W1710 - whether the users store reads whole now, and why not, in words with no path and no contents."""
    from agentic_core.config import StoreUnavailable, read_json_strict
    try:
        read_json_strict(_USER_STORE, {}, expect=dict)
        return True, "the users store reads whole"
    except StoreUnavailable as e:
        return False, f"the users store could not be read whole ({e.problem}); nothing writes over it"


def _save_users(users: dict[str, dict]) -> None:
    """W369 — ATOMIC write. This was a plain write_text: two concurrent writers left the users file
    truncated mid-JSON, and because _load_users() tolerates a decode error by returning {}, a torn
    write silently emptied the entire account store (and would let the admin bootstrap mint a fresh
    admin). Reproduced: 20 concurrent registrations -> JSONDecodeError, all accounts gone.
    Deliberately does NOT take store_lock — callers hold it around the read-modify-write, and
    store_lock is not reentrant."""
    from agentic_core.config import atomic_write_json
    _USER_STORE.parent.mkdir(parents=True, exist_ok=True)
    atomic_write_json(_USER_STORE, users)


@contextlib.contextmanager
def _users_mutation():
    """W369 — serialise a users read-modify-write across threads AND processes. Without it two
    concurrent registrations each loaded the same dict and wrote back their own copy, so one
    account was silently discarded."""
    from agentic_core.config import store_lock
    try:
        with store_lock(_USER_STORE):
            yield
    except TimeoutError:
        # Identity writes must never be silently dropped: surface it rather than pretend success.
        raise HTTPException(status_code=503,
                            detail="User store busy — please retry.") from None


def _get_user(username: str) -> dict | None:
    """The tolerant read of one account, for readers that write nothing (the request layer's profile, ventures.py)."""
    return _load_users().get(username)


def _get_user_strict(username: str) -> dict | None:
    """W1710 - one account, from the store read whole: 503 when it cannot be (sign-in fails closed)."""
    return _load_users_strict().get(username)


def _create_default_admin() -> None:
    """Ensure an admin user exists; creates one if the store is empty.

    SECURITY: there is NO hardcoded default password. If ADMIN_PASSWORD is unset the admin is
    created with a RANDOM password (flagged `password_source: "random-unset"`); admin login then
    self-heals from the ADMIN_PASSWORD env var once the operator sets it (see login())."""
    if not _AUTH_DEPS_OK:
        return  # cannot hash without passlib; admin is created once deps are present
    #  W1710 (FU-1834) - the admin is created only when the users store does not exist. A store that exists and cannot
    #  be read whole is left byte for byte, said once in the log with the reason (never its contents) and by GET
    #  /api/v1/auth/status; a store that reads whole and holds no admin is not written either (set_password over SSH is
    #  the way back). The import never raises: with sign-in off the platform starts and serves as before.
    import logging
    log = logging.getLogger("workstation.auth")
    try:
        if _USER_STORE.exists():
            ok, why = users_store_state()
            if not ok:
                log.warning("W1710: %s; the platform starts, and with sign-in on every sign-in is refused until it is "
                            "restored", why)
            elif not any(isinstance(u, dict) and u.get("role") == "admin" for u in _load_users_strict().values()):
                log.warning("W1710: the users store holds no administrator; it is not written (python -m "
                            "agentic_core.auth.set_password, on the machine, is the way back)")
            return
    except Exception as e:                       # noqa: BLE001 - the import never raises
        log.warning("W1710: the users store was not checked at boot (%s); nothing was written", e.__class__.__name__)
        return
    with _users_mutation():                      # W369
        users = _load_users_strict()
        if users or _USER_STORE.exists():
            return
        env_password = os.getenv("ADMIN_PASSWORD", "")
        admin_password = env_password or secrets.token_urlsafe(24)
        users["admin"] = {
            "user_id": str(uuid.uuid4()),
            "username": "admin",
            "hashed_password": _pwd_ctx.hash(admin_password),
            "password_source": "env" if env_password else "random-unset",
            "role": "admin",
            "created_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "api_keys": [],
        }
        _save_users(users)


# Create default admin on module import (idempotent)
_create_default_admin()

# ── Token helpers ─────────────────────────────────────────────────────────────

def _make_token(data: dict, ttl_minutes: int) -> str:
    _require_auth_deps()
    payload = {**data, "exp": time.time() + ttl_minutes * 60}
    return jwt.encode(payload, _JWT_SECRET, algorithm=_ALGORITHM)


def _decode_token(token: str) -> dict:
    _require_auth_deps()
    try:
        return jwt.decode(token, _JWT_SECRET, algorithms=[_ALGORITHM])
    except JWTError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Invalid or expired token: {exc}",
            headers={"WWW-Authenticate": "Bearer"},
        )


def _claims(user: dict, kind: str) -> dict:
    """W1198b - what a token carries: the account's name (sub), its user_id (uid) and its kind; an access token its
    role too. The uid binds the token to the account it was issued to (_same_account)."""
    claims = {"sub": user["username"], "uid": user.get("user_id"), "type": kind}
    if kind == "access":
        claims["role"] = user["role"]
    return claims


def _same_account(payload: dict, user: dict) -> bool:
    """W1198b - a token admits only the account it was issued to. It carries that account's user_id (uid), so a token
    issued before a removal is refused by an account later given the name, and a token with no uid, as every token
    before W1198b was, is refused, so whoever was signed in signs in again. An account with no user_id, which only a
    hand-made store holds, is matched by its missing id."""
    return "uid" in payload and payload["uid"] == user.get("user_id")


def _refuse_a_token_from_before_ids(payload: dict) -> None:
    """W1198b - a token with no uid was issued before tokens carried the account's id. It is refused before any
    account is looked up, so the answer says nothing about whether its name is held now, and on every request until
    it expires: whoever holds it signs in once more."""
    if "uid" not in payload:
        raise HTTPException(status_code=401, detail=("This sign-in was issued before tokens carried the account's "
                                                     "id: sign in again."), headers={"WWW-Authenticate": "Bearer"})


#  W1503 (FU-1897) - A SIGN-IN THAT CAN BE ENDED. Every sign-in is a chain: the sign-in route starts one, and each
#  refresh hands out the chain's next refresh token and retires the one it was given. The account record holds, read
#  and written whole under the store's lock, its token generation (TOKEN_GEN) and, for each live chain, the one
#  refresh token id that may still be used (REFRESH_CHAINS: chain id -> {"jti", "exp", "started_at", "renewed_at"}).
#  Every token carries the generation it was issued under and its chain, a refresh token its own id (jti) too. So a
#  refresh token is refused once used; sent again (a copy is in use: the person's, or one a thief holds) it ends its
#  chain, so neither it nor the token issued in its place renews again, and the chain's access tokens are refused
#  from their next request. A password change raises the generation and drops every chain (end_every_sign_in), so
#  every token issued before it is refused, access and refresh alike.
TOKEN_GEN = "token_gen"
REFRESH_CHAINS = "refresh_chains"
CHAINS_KEPT = 20                 # an account's live sign-ins; past this the one renewed longest ago is ended
BEFORE_ENDING = "This sign-in was issued before a sign-in could be ended: sign in again."
ENDED_BY_PASSWORD = "This sign-in was ended by a change of the account's password: sign in again."
SIGN_IN_ENDED = "This sign-in has ended: sign in again."
REPLAYED = ("This refresh token was already used, so the sign-in it belongs to is ended, wherever it was used: "
            "sign in again.")
#  W1710 - how the last ending of every sign-in was asked for, when it was the person's own (sign-out-everywhere)
ENDED_HOW = "sign_ins_ended_how"
SIGNED_OUT_EVERYWHERE = "This sign-in was ended when the account signed out everywhere: sign in again."
#  W1957b (the Owner's local check, 5 Dec 2026): enrolling a second factor ends every sign-in the account held, and the
#  old sign-in said a password change had ended it; the enrolment now has its own reason and sentence
ENDED_BY_ENROLMENT = "second_factor_enrolled"
ENDED_BY_SECOND_FACTOR = "This sign-in was ended when a second factor was enrolled on the account: sign in again."
#  review 1 (W1957b): the other endings that are not a password change say their own reason too
ENDED_BY_FACTOR_RESET = "second_factor_reset"
ENDED_BY_RESET_SAID = ("This sign-in was ended when the account's second factor was reset: sign in again.")
ENDED_BY_RECOVERY = "recovery_link_issued"
ENDED_BY_RECOVERY_SAID = "This sign-in was ended when a recovery link was issued for the account: sign in again."
ENDED_BY_SUSPENSION = "suspended"
ENDED_BY_SUSPENSION_SAID = "This sign-in was ended when the account was suspended: sign in again."
ENDED_SAID = {"everywhere": SIGNED_OUT_EVERYWHERE, ENDED_BY_ENROLMENT: ENDED_BY_SECOND_FACTOR,
              ENDED_BY_FACTOR_RESET: ENDED_BY_RESET_SAID, ENDED_BY_RECOVERY: ENDED_BY_RECOVERY_SAID,
              ENDED_BY_SUSPENSION: ENDED_BY_SUSPENSION_SAID}


def _token_gen(user: dict):
    """W1503 - the account's token generation: 0 for an account that never had one, and None for a stored value that
    is not a whole number, which no token matches."""
    gen = user.get(TOKEN_GEN, 0)
    return gen if isinstance(gen, int) and not isinstance(gen, bool) and gen >= 0 else None


def _live_chains(user: dict, now: float) -> dict:
    """W1503 - the account's chains that have not run out: a chain lives as long as the last token issued in it."""
    held = user.get(REFRESH_CHAINS)
    if not isinstance(held, dict):
        return {}
    return {cid: rec for cid, rec in held.items()
            if isinstance(rec, dict) and isinstance(rec.get("jti"), str) and isinstance(rec.get("exp"), (int, float))
            and not isinstance(rec.get("exp"), bool) and rec["exp"] > now}


def _sign_in_ended(payload: dict, user: dict) -> str | None:
    """W1503 - why a token of this account admits no more, or None while its sign-in is live. Read after
    _same_account, so it speaks only of the account the token was issued to."""
    if access_revoked(user):                         # W1672 - a revoked account's tokens all end, with this reason
        return ACCESS_REVOKED
    if is_suspended(user):                           # W1900 - a suspended account's tokens all end, with its sentence
        return suspended_said(user)
    _why1950 = guardian_refusal(user)                # W1950 - review 2: a child's tokens end with its guardian's access
    if _why1950:
        return _why1950
    _why103 = owner_tester_refusal(user)             # review 1 of G103 - the Owner role's tokens end outside a sandbox
    if _why103:
        return _why103
    gen = payload.get("gen")
    if not isinstance(payload.get("chain"), str) or not isinstance(gen, int) or isinstance(gen, bool) or (
            payload.get("type") == "refresh" and not isinstance(payload.get("jti"), str)):
        return BEFORE_ENDING
    held = _token_gen(user)
    if held is None or gen != held:
        how = user.get(ENDED_HOW)                    # W1710; W1957b - the enrolment of a second factor says so
        return ENDED_SAID.get(how, ENDED_BY_PASSWORD) if isinstance(how, str) else ENDED_BY_PASSWORD
    if payload["chain"] not in _live_chains(user, time.time()):
        return SIGN_IN_ENDED
    return None


def _ended(why: str) -> HTTPException:
    return HTTPException(status_code=401, detail=why, headers={"WWW-Authenticate": "Bearer"})


def end_every_sign_in(user: dict, how: str | None = None) -> None:
    """W1503 (FU-1897) - ends every sign-in the account holds, on its record, which the caller writes whole under the
    store's lock: the generation is raised, so every token issued before is refused, and every chain is dropped.
    W1710: `how` is "everywhere" when the person asked (sign-out-everywhere), so a refused token says that; any other
    ending (a password set, access revoked) takes it off, and the token says a password change ended it.
    W1957b: `how` is ENDED_BY_ENROLMENT when a second factor was enrolled, and a refused token says that instead."""
    user[TOKEN_GEN] = (_token_gen(user) or 0) + 1
    user[REFRESH_CHAINS] = {}
    if how:
        user[ENDED_HOW] = how
    else:
        user.pop(ENDED_HOW, None)


def _chain_exp(now: float) -> float:
    return now + max(_REFRESH_TTL, _ACCESS_TTL) * 60


def _start_chain(user: dict) -> tuple[str, str]:
    """W1503 - a new chain on the account record (the caller holds the store's lock and writes the record): its id
    and its first refresh token's id. Chains that ran out are dropped, and past CHAINS_KEPT the chain renewed longest
    ago is ended."""
    _refuse_a_service_identity(user)              # G111 - no sign-in is ever started for a service identity
    now = time.time()
    if _token_gen(user) is None:                  # a generation no token can match: started again, every chain ended
        end_every_sign_in(user)
    chains = _live_chains(user, now)
    chain, jti = secrets.token_urlsafe(18), secrets.token_urlsafe(18)
    stamp = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    chains[chain] = {"jti": jti, "exp": _chain_exp(now), "started_at": stamp, "renewed_at": None}
    while len(chains) > CHAINS_KEPT:
        chains.pop(min(chains, key=lambda c: chains[c]["exp"]))
    user[REFRESH_CHAINS] = chains
    from agentic_core.auth import account_origin as _ao146      # G146 (FU-3134) - an unrecorded account is marked at
    _ao146.note_at_sign_in(user)                                 # its first sign-in, in this same write
    return chain, jti


def _refuse_a_service_identity(user) -> None:
    """G111 (P18.5; decision 12) - an entity's service identity and the ivva identity (agentic_core/auth/
    entity_service.py) have no password and no sign-in: no chain is started, no token issued and no token or key that
    names one is answered (403, the same sentence)."""
    from agentic_core.auth import entity_service as _es111
    if _es111.looks_like(user):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=_es111.SIGN_IN_REFUSED)


def _pair(user: dict, chain: str, jti: str, second_factor: bool = False) -> "TokenResponse":
    """W1503 - a sign-in's two tokens: each carries the account's id and generation and its chain, the refresh token
    its own id too. W1900: a sign-in whose second factor was verified marks both (claim "sf"), and a refresh carries
    the mark on; no other token carries the claim."""
    _refuse_a_service_identity(user)              # G111 - and no token is ever issued for one
    marks = {"gen": _token_gen(user), "chain": chain, **({"sf": True} if second_factor else {})}
    access = _make_token({**_claims(user, "access"), **marks}, _ACCESS_TTL)          # W1198b - each carries the id
    refresh = _make_token({**_claims(user, "refresh"), **marks, "jti": jti}, _REFRESH_TTL)
    return TokenResponse(access_token=access, refresh_token=refresh, expires_in=_ACCESS_TTL * 60)

# ── Dependency: current user ──────────────────────────────────────────────────

API_KEY_MARK = "wstn_"
API_KEY_PREFIX_LEN = 12          # what `generate_api_key` stores as `key_prefix`


def _user_for_api_key(raw_key: str) -> dict | None:
    """The user an issued key belongs to, or None. The stored prefix only FINDS candidates; the stored hash is
    what admits. Every candidate is verified, so two keys sharing a prefix cannot admit the wrong person.
    W1900 review 1: a suspended account's key, and a key not made under the account's second factor, admit no one
    (the request layer's profile reads this; get_current_user says why, through _user_and_key_for_api_key)."""
    user, rec = _user_and_key_for_api_key(raw_key)
    if user is None or is_suspended(user) or _key_factor_refusal(user, rec):
        return None
    return user


#  W1900 review 1 - AN API KEY IS BOUND TO THE SECOND FACTOR IT WAS MADE UNDER. generate_api_key marks a key made in a
#  verified sign-in with the id of the account's enrolment (API_KEY_FACTOR); while a factor guards the account, a key
#  that does not carry that enrolment's id (one made before the factor, or under a factor since reset) admits nothing.
#  The key is kept (W1710: keys are not sign-ins and are never removed here); a new one is made in a verified sign-in.
API_KEY_FACTOR = "second_factor_enrolment"


def _key_factor_refusal(user, rec) -> str | None:
    """Why this key of this account admits nothing for its second factor, or None (no factor enrolled: the required
    factor's own refusal, _refuse_until_second_factor, speaks for an account that must have one)."""
    from agentic_core.auth import second_factor as _sf1900
    try:
        entry = _sf1900.entry_of(user)
    except _sf1900.Unread:
        return _sf1900.STORE_UNREAD
    if entry is None:
        return None
    want = entry.get("id")
    if not isinstance(rec, dict) or not isinstance(want, str) or not want or rec.get(API_KEY_FACTOR) != want:
        return _sf1900.KEY_BEFORE_FACTOR
    return None


def enrol_first_refusal(user) -> str | None:
    """W1900 review 1 - outside a request (a socket's admission, a held sign-in judged again), where the path that
    _refuse_until_second_factor lets through cannot be asked: an account that must have a second factor and has none
    reaches nothing. None otherwise."""
    from agentic_core.auth import second_factor as _sf1900
    why = _sf1900.required(user)
    if not why:
        return None
    try:
        held = _sf1900.enrolled(user)
    except _sf1900.Unread:
        return _sf1900.STORE_UNREAD
    return None if held else _sf1900.ENROL_FIRST.format(why="this account, as " + why)


def _user_and_key_for_api_key(raw_key: str) -> tuple:
    """The account an issued key belongs to and the key's stored record, or (None, None)."""
    _require_auth_deps()
    prefix = raw_key[:API_KEY_PREFIX_LEN]
    for held_as, user in _load_users_strict().items():   # W1710 - an unreadable store admits no key
        if user.get("username", held_as) != held_as:    # G146 review 1 - a record written under one name that says it
            continue                                     # is another's (the administrator's) admits by no key
        if access_revoked(user):                     # W1672 - no key of a revoked account admits, marked or not
            continue
        for rec in (user.get("api_keys") or []):
            if not isinstance(rec, dict) or rec.get("key_prefix") != prefix or rec.get("revoked"):
                continue
            try:
                if _pwd_ctx.verify(raw_key, rec.get("hashed_key") or ""):
                    return user, rec
            except Exception:          # noqa: BLE001 - an unreadable stored hash admits nobody
                continue
    return None, None


READ_ONLY_ROLE = "viewer"
SIGN_OUT_EVERYWHERE_PATH = "/api/v1/auth/sign-out-everywhere"     # W1710
READING_METHODS = ("GET", "HEAD", "OPTIONS")


#  W1900 review 2 - a reader's own second factor: enrolling and confirming it change nothing of the platform's
SECOND_FACTOR_OWN_PATHS = ("/api/v1/auth/second-factor/enrol", "/api/v1/auth/second-factor/confirm")


def _refuse_a_write_by_a_reader(user: dict, request) -> None:
    """THE READ-ONLY ROLE, AT THE FLOOR. Every route that asks who is calling passes through the caller
    dependency, so the refusal lives here and no route has to remember it. A reader may read; anything that is
    not a reading method is refused before the handler runs. It covers exactly the routes that ask - which the
    perimeter check keeps at every route that is not declared public."""
    if request is None or not isinstance(user, dict) or user.get("role") != READ_ONLY_ROLE:
        return
    #  W1710 - ending one's own sign-ins changes nothing of the platform's: every role may (sign-out-everywhere)
    if str(getattr(getattr(request, "url", None), "path", "")) == SIGN_OUT_EVERYWHERE_PATH:
        return
    #  W1900 review 2 - nor does enrolling one's own second factor (it guards the reader's own sign-in): a reader on the
    #  scholar roster, who must have one, could otherwise never enrol and would reach nothing
    if str(getattr(getattr(request, "url", None), "path", "")) in SECOND_FACTOR_OWN_PATHS:
        return
    if str(getattr(request, "method", "GET")).upper() not in READING_METHODS:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=(
            "This account can read and cannot change anything: its role is read-only."))


#  W1672 - THE REVIEWER ROLE (the Owner's request of 2026-11-27, about 20:05: the first outside reviewer). A reviewer
#  signs in, uses and tries the product areas and leaves feedback. It is not an administrator, so require_admin and
#  every inline administrator check refuse it as they refuse any account that is not one, and user_can_access shows
#  it its own records only. Here, at the caller dependency every asking route passes through, it is refused what no
#  tester is given, by route template and method: moving money, real or virtual; the platform's settings and
#  switches; removing or restoring an entity; signing with the platform's attestation key; reading or writing the
#  platform's shared records (review 2). No route sets an outside AI key or a deploy setting (they are set on
#  the machine), so there is none to refuse. A record whose owner is a reviewer's account is marked (reviewer_mark),
#  and the account's access is revoked in one step (revoke_access): sign-in ends, every token and key is refused at
#  once, and the account and its records are kept.
REVIEWER_ROLE = "reviewer"
ROLES = ("admin", "user", READ_ONLY_ROLE, REVIEWER_ROLE)
REVIEWER_MARK = "owner_role"
REVIEWER_REFUSAL = ("A reviewer's account may not {what}: it is for trying the platform and leaving feedback. Nothing "
                    "was changed.")
REVIEWER_REFUSED = (
    ("move money, real or virtual (a payment, a payout, an allocation from the Capital Fund, a transfer, a settlement, "
     "a purchase, a contribution, a pay run, or a metabolic cycle, which pays into the shared Capital Fund)", (
        ("POST", "/api/v310/payments/create-session"),
        ("POST", "/api/v310/payments/payout"),
        ("POST", "/api/v1/economy/owner-payments/payout"),
        ("POST", "/api/v1/fund/allocate"),
        ("POST", "/api/v1/fund/allocations/{allocation_id}/reverse"),
        ("POST", "/api/v1/economy/transfer"),
        ("POST", "/api/v1/economy/transfers/{transfer_id}/complete"),
        ("POST", "/api/v1/economy/transfers/reconcile"),
        ("POST", "/api/v1/economy/contracts/{cid}/settle"),
        ("POST", "/api/v1/marketplace/listings/{listing_id}/purchase"),
        ("POST", "/api/v1/qep/contribute/zakat"),
        ("POST", "/api/v1/qep/contribute/sponsor-a-student"),
        #  review 1 - a cycle pays its entity's capital-fund share into the shared Capital Fund every entity draws on
        #  (probed: a reviewer's cycle of 100,000 WST raised the fund by 12,000), and its answer named every person's
        #  projects and entities, read as venture candidates for no one (the P5.1 row part 2 registers)
        ("POST", "/api/v1/economy/cycle"),
        #  M11 base fix (W1672's rule on W1801's routes) - a pay run posts an entity's reserve to its expense account
        #  (virtual WST). Composing one files a hold at Change Control for the Owner's decision, and a release posts its
        #  lines: both are moving money, refused to a reviewer as the fund's allocate and reverse are. H26 still opens
        #  the seats and the runs to a reviewer's review account to read; the Owner's own review accounts (role user)
        #  keep composing, and every run still waits for an administrator's decision at Change Control
        ("POST", "/api/v1/people/{vsb_id}/pay-runs"),
        ("POST", "/api/v1/people/{vsb_id}/pay-runs/{run_id}/release"),
        #  W1803 - a reversal posts a contra entry to an entity's books (virtual WST): moving money too
        ("POST", "/api/v1/economy/{vsb_id}/postings/{posting_id}/reverse"),
        ("POST", "/api/v1/economy/{vsb_id}/books/{book}/{entry_id}/reverse"),        # G193 (FU-3554)
        #  W1804 - an invoice is a bill between two entities, and its settlement a transfer between them (virtual WST)
        ("POST", "/api/v1/economy/invoices"),
        ("PUT", "/api/v1/economy/invoices/{invoice_id}"),        # a draft bill's lines changed
        ("POST", "/api/v1/economy/invoices/{invoice_id}/approve"),
        ("POST", "/api/v1/economy/invoices/{invoice_id}/settle"),
    )),
    ("change the platform's settings or switches", (
        ("POST", "/api/v1/organism/config/update"),
        ("POST", "/api/v1/organism/config/reset"),
        #  review 1 - implementing an approved change applies the configuration it carries, and a LOW change is approved at
        #  its filing once the health gate can decide, so this was the same act as config/update by another door. Both ask
        #  for an administrator for every setting since G186; a reviewer is refused here first, whatever the change carries
        ("POST", "/api/v1/cca/{cca_id}/implement"),
        #  review 1 - "Owner-invoked" by its own words: it changes which models the platform routes everyone's calls to
        ("POST", "/api/v1/operations/model-health/rebaseline"),
        #  review 2 - the other half of FU-1904: model_health scores the outcome rows a caller writes, so five failed
        #  model_attempt rows put the promoted model behind the floor for everyone; no page calls it
        ("POST", "/api/v1/operations/record"),
    )),
    #  W2202 (merged round R02, P9.3) - a seat's state is a membership's: who may act for an entity. Suspending, resuming
    #  or ending a person's fill is the entity owner's act, never a reviewer's (a reviewer's review account still fills
    #  its own entity's seats and reads them; the holder's own leave is theirs)
    ("change the state of a person's seat in an entity (suspend, resume or end their fill)", (
        ("PUT", "/api/v1/people/{vsb_id}/seats/{seat_id}/fill/state"),
    )),
    ("remove or restore an entity", (
        ("POST", "/api/v1/economy/living-vsbs/{vsb_id}/propose-removal"),
        ("POST", "/api/v1/economy/living-vsbs/{vsb_id}/propose-restore"),
    )),
    #  review 1 - the attestation key is the platform's: it signs the gate verdicts, and this route signed any payload
    #  for any account, so a tester could hand round a verdict the platform never gave, verified as the platform's
    ("sign with the platform's attestation key", (
        ("POST", "/api/v1/attestation/sign"),
    )),
    #  review 2 - THE PLATFORM'S SHARED RECORDS. Each of these reads or writes one store every account shares, unscoped:
    #  the agent hub's messages, agents and work-orders name who posted them and what they said; the two event ledgers
    #  carry every person's entity events (a cycle's revenue and split) and any event /ueg/log was given, under any
    #  actor; the scholars' queue and pack carry the Owner's proposed prompts; a run's used_well and what_was_formed are
    #  the Owner's own words, and any account could rewrite them. Probed with a user's and the Owner's canaries: each
    #  read answered a second account with them. Refused to a reviewer here (reads and writes alike); every other
    #  account keeps them (the P5.1 row part 2 registers)
    ("read or write the platform's shared records, which hold other people's and the Owner's (the agent hub, the "
     "event ledgers, the scholars' review queue and pack, and a run's Owner fields)", (
        ("GET", "/api/v1/hub/messages"),
        ("GET", "/api/v1/hub/stream"),
        ("GET", "/api/v1/hub/agents"),
        ("GET", "/api/v1/hub/handoffs"),
        ("POST", "/api/v1/hub/message"),
        ("POST", "/api/v1/hub/agents/register"),
        ("DELETE", "/api/v1/hub/agents/{agent_id}"),
        ("POST", "/api/v1/hub/claude-code-handoff"),
        ("POST", "/api/v1/hub/handoffs/{handoff_id}/status"),
        ("GET", "/api/v1/ueg/recent"),
        ("POST", "/api/v1/ueg/log"),
        ("GET", "/api/v1/gaas/ueg/events"),
        ("GET", "/api/v1/scholar-review/queue"),
        ("GET", "/api/v1/scholar-review/pack"),
        ("GET", "/api/v1/scholar-review/pack.md"),
        ("GET", "/api/v1/horizon/consumption"),
        ("POST", "/api/v1/horizon/consumption/owner-field"),
    )),
    #  W1900 (P6.2 clause 1) - the admin console's acts: a reviewer's account is refused the console's reads and acts on
    #  nobody's account (W1672: it never acts on another's account) and on none of the platform's settings
    ("act from the admin console on another person's account or on the platform's settings (a role, a suspension, a "
     "second factor's reset, a setting)", (
        ("POST", "/api/v1/qep/admin/accounts/{username}/role"),
        ("POST", "/api/v1/qep/admin/accounts/{username}/suspend"),
        ("POST", "/api/v1/qep/admin/accounts/{username}/unsuspend"),
        ("POST", "/api/v1/qep/admin/accounts/{username}/second-factor/reset"),
        ("POST", "/api/v1/qep/admin/settings"),
    )),
    #  W3325, W3326, W3328 (merged round G35; B-5) - AGENT COMMERCE: every money-moving P17 route, and every other write
    #  under /api/v1/interop/commerce and /api/v1/interop/ap2. A review account never pays, refunds, disputes or signs a
    #  payment mandate (virtual WST or synthetic); scripts/reviewer_money_census.py fails when a POST, PUT or DELETE there
    #  is neither here nor declared read-only (the routers' READ_ONLY)
    ("take part in agent commerce (a checkout made, changed, completed or cancelled, a refund, a dispute, or an AP2 "
     "payment mandate signed), in virtual WST or synthetic money", (
        ("POST", "/api/v1/interop/commerce/checkout_sessions"),
        ("POST", "/api/v1/interop/commerce/checkout_sessions/{checkout_session_id}"),
        ("POST", "/api/v1/interop/commerce/checkout_sessions/{checkout_session_id}/complete"),
        ("POST", "/api/v1/interop/commerce/checkout_sessions/{checkout_session_id}/cancel"),
        ("POST", "/api/v1/interop/commerce/orders/{order_id}/refunds"),
        ("POST", "/api/v1/interop/commerce/disputes"),
        ("POST", "/api/v1/interop/commerce/disputes/{dispute_id}/state"),
        ("POST", "/api/v1/interop/ap2/mandates/sign"),
        #  W3329 (merged round G36): a request to sign an open mandate, filed from the trusted surface
        ("POST", "/api/v1/interop/ap2/surface/requests"),
        ("POST", "/api/v1/interop/ap2/surface/flows"),              # G44a (FU-2969)
    )),
)
_REVIEWER_REFUSED_AT = {(m, p): what for what, routes in REVIEWER_REFUSED for m, p in routes}
#  review 1 - W1671's single-use set-password link (invite.LINK_FIELD), taken off the record at a revocation
INVITE_LINK = "set_password_link"
REVOKED = "access_revoked"
ACCESS_REVOKED = ("This account's access was revoked by the platform's administrator: it can no longer sign in, and "
                  "its sign-in tokens and keys are refused.")


def is_reviewer(user) -> bool:
    return isinstance(user, dict) and user.get("role") == REVIEWER_ROLE


def _refuse_what_a_reviewer_may_not(user: dict, request) -> None:
    """W1672 - the acts refused to a reviewer whatever the route's own checks say, read from the route the request
    matched (its template, so an id in the path changes nothing) and its method. A direct call from code passes no
    request, and nothing is judged."""
    if request is None or not is_reviewer(user):
        return
    route = (getattr(request, "scope", None) or {}).get("route")
    what = _REVIEWER_REFUSED_AT.get((str(getattr(request, "method", "")).upper(), getattr(route, "path", None)))
    if what:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=REVIEWER_REFUSAL.format(what=what))


#  merged round G58 (FU-2666; P13.17, the Owner's decision C18 of 11 Dec 2026) - AN OUTSIDE REVIEWER'S ACCESS EXPIRES
#  AND IS SCOPED. A reviewer's account (role reviewer: made by an administrator's register or invitation, or by the
#  Owner's review_accounts command) carries REVIEWER_ACCESS: when it expires (at most REVIEWER_DAYS_MOST days after it
#  was granted; REVIEWER_DAYS_DEFAULT when none is stated) and the areas it may reach (the first segment of an API path
#  after its version, e.g. "qep" for /api/v1/qep/...; "*" for every area a reviewer may try). Past the expiry, or on a
#  path outside the scope, every route answers as for no account (401, "Not authenticated"); sign-in is refused past
#  the expiry. A reviewer's account made before the record existed (none was made for an outside reviewer before G58:
#  decision F4) is given the default record at its first use after it (sign-in or a request): it carries an expiry and a
#  scope from then on, never none; a record that cannot be read or written answers as for no account (fail closed). The
#  account's own details, its sign-out and its renewal are always in scope. The Owner's revoke (W1672) still ends it at once. A made-up AI
#  tester's account (synthetic or ai_simulated: a tester sandbox's persona, W1673) is not an outside reviewer and is
#  not asked. A made-up child under a reviewer guardian carries its guardian's access (review_accounts).
REVIEWER_ACCESS = "reviewer_access"
REVIEWER_DAYS_DEFAULT = 30
REVIEWER_DAYS_MOST = 90
REVIEWER_EVERY_AREA = "*"
REVIEWER_AREA = re.compile(r"^(?:\*|[a-z0-9][a-z0-9_-]{0,39})$")
REVIEWER_ALWAYS = ("/api/v1/auth/me", SIGN_OUT_EVERYWHERE_PATH, "/api/v1/auth/refresh")
REVIEWER_EXPIRED = "This reviewer's access has expired; the platform's administrator may grant it again."


def reviewer_access_record(days=None, scope=None, by: str | None = None, now: float | None = None) -> dict:
    """FU-2666 - the access record a reviewer's account is made with: its expiry (DAYS, 1 to REVIEWER_DAYS_MOST; the
    default when None) and its scope (a list of areas; every area when None). Raises ValueError for anything else."""
    t = time.time() if now is None else float(now)
    d = REVIEWER_DAYS_DEFAULT if days is None else days
    if isinstance(d, bool) or not isinstance(d, int) or not 1 <= d <= REVIEWER_DAYS_MOST:
        raise ValueError(f"a reviewer's access lasts 1 to {REVIEWER_DAYS_MOST} days")
    areas = [REVIEWER_EVERY_AREA] if scope is None else scope
    if (not isinstance(areas, list) or not areas or len(areas) > 40
            or any(not isinstance(a, str) or not REVIEWER_AREA.match(a) for a in areas)):
        raise ValueError("a reviewer's scope is a list of areas (the API path's first segment, e.g. qep), or *")
    return {"granted_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(t)),
            "expires_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(t + d * 86400)),
            "scope": sorted(set(areas)), "granted_by": str(by or "-")[:80]}


def _outside_reviewer(user) -> bool:
    return is_reviewer(user) and user.get("synthetic") is not True and user.get("ai_simulated") is not True


def _area_of(path: str) -> str | None:
    #  G58 review 1 - an unversioned API path (/api/qep/analytics/..., /api/ai/query) is in the area of its first
    #  segment too: it answered no area, so a reviewer scoped to qep reached every such route
    m = re.match(r"^/api/(?:v[0-9]+/)?([^/]+)", str(path or ""))
    return m.group(1) if m else None


def reviewer_access_refusal(user, path: str | None = None, now: float | None = None) -> str | None:
    """FU-2666 - why a reviewer's account answers as no account now (its access record missing or malformed, expired,
    or PATH outside its scope), or None. Not a reviewer, or a made-up AI tester: None."""
    if not _outside_reviewer(user):
        return None
    rec = user.get(REVIEWER_ACCESS)
    exp = rec.get("expires_at") if isinstance(rec, dict) else None
    scope = rec.get("scope") if isinstance(rec, dict) else None
    if not (isinstance(exp, str) and isinstance(scope, list) and scope):
        return "a reviewer's account with no expiry and scope recorded"
    try:
        import calendar
        until = calendar.timegm(time.strptime(exp, "%Y-%m-%dT%H:%M:%SZ"))
    except (ValueError, OverflowError):
        return "a reviewer's account whose expiry cannot be read"
    if (time.time() if now is None else now) >= until:
        return REVIEWER_EXPIRED
    if path is None or path in REVIEWER_ALWAYS or REVIEWER_EVERY_AREA in scope:
        return None
    area = _area_of(path)
    if area not in scope:                       # G58 review 1 - a path in no area is outside a scoped reviewer's
        return "outside this reviewer's scope"
    return None


LEGACY_REVIEWER_GRANT = ("the platform, at the account's first use after expiry and scope were recorded (G58): the "
                         "default record")


def _given_a_record(user):
    """FU-2666 - a reviewer's account made before the record existed gets the default one (written whole under the
    users store's lock), and the account read again is answered; any other account is answered as it is."""
    if not _outside_reviewer(user) or REVIEWER_ACCESS in user:
        return user
    try:
        with _users_mutation():
            users = _load_users_strict()
            held = users.get(str(user.get("username") or ""))
            if not isinstance(held, dict) or held.get("user_id") != user.get("user_id"):
                return user
            if REVIEWER_ACCESS not in held:
                held[REVIEWER_ACCESS] = reviewer_access_record(by=LEGACY_REVIEWER_GRANT)
                _save_users(users)
            return held
    except Exception:                                   # noqa: BLE001 - not written: answered as no record (closed)
        return user


def _refuse_a_reviewer_outside_access(user, request) -> None:
    """FU-2666 - at the caller dependency: past its expiry or outside its scope, a reviewer is answered as no account."""
    path = str(getattr(getattr(request, "url", None), "path", "")) if request is not None else None
    if reviewer_access_refusal(user, path):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Not authenticated",
                            headers={"WWW-Authenticate": "Bearer"})


def _bound_owner_account(record):
    """W2703 review 2 - (True, the account) for a record bound to an account id (an entity's owner_account_id; the
    account is None for one bound to no account, or a store not read whole), read for its marks by that id, never by
    the name; (False, None) for a record that carries no binding (its owner is read by name, as before)."""
    from agentic_core.auth import owner_ids as _oi2703
    if isinstance(record, dict) and _oi2703.ENTITY_ACCOUNT in record:
        return True, _oi2703.account_by_id(record.get(_oi2703.ENTITY_ACCOUNT))
    return False, None


def reviewer_mark(record):
    """W1672 - a record whose owner (owner_id) is a reviewer's account carries owner_role "reviewer", so it is told
    apart from a real user's. Read from the users store at the write, with sign-in on; a mark once written is kept.
    Returns the record, so a store writes reviewer_mark(record).
    W1673 - when that account is a synthetic AI tester's, the record also carries ai_simulated true and the account's
    tester role (agentic_core/auth/testers.py), read in the same one read of the users store; every other record is
    marked as before, and a person's carries no such key."""
    if isinstance(record, dict) and record.get(REVIEWER_MARK) != REVIEWER_ROLE and auth_enabled():
        by_id, acct = _bound_owner_account(record)      # W2703 review 2 - by the id an entity record is bound to
        if not by_id:
            owner = record.get("owner_id")
            acct = _load_users().get(owner) if isinstance(owner, str) and owner else None
        if is_reviewer(acct):
            record[REVIEWER_MARK] = REVIEWER_ROLE
            from agentic_core.auth import testers as _testers          # W1673
            if _testers.is_synthetic(acct):
                record[_testers.AI_SIMULATED] = True
                record[_testers.TESTER_ROLE_FIELD] = _testers.tester_role_of(acct)
        elif isinstance(acct, dict) and acct.get("synthetic"):         # G103 - the Owner role's made-up administrator
            from agentic_core.auth import testers as _testers
            record[_testers.AI_SIMULATED] = True
            record[_testers.TESTER_ROLE_FIELD] = _testers.tester_role_of(acct)
    return review_mark(record)                      # W1950 - a review account's record is marked as one too


#  W1950 (P6.20; the Owner's ruling of 28 Nov 2026 ~22:20 UK) - THE OWNER'S REVIEW ACCOUNTS. An account the Owner's
#  command on the machine made (agentic_core/auth/review_accounts.py) carries its kind ("owner-review", or "reviewer"
#  for a reviewer's), its maker and its mode (adult or child). Every hold opens for such an account and for no other
#  (agentic_core/holds.py); its kind is read here from the users store, by the signed-in account's name AND id, never
#  from what a request carries, and only with sign-in on. Records it makes carry review_mark and are left out of totals.
REVIEW_ACCOUNT_KINDS = ("owner-review", "reviewer")
REVIEW_MADE_BY = "review_accounts"
REVIEW_MARK = "review_account"
#  W1950 review 2 - a child review account has access only while its guardian is an active adult review account
CHILD_ACCESS_ENDED = ("Access ended: this is a made-up child's review account, and its guardian's account is no longer "
                      "an active adult review account (its access was revoked, or it was removed or changed), so the "
                      "child's access ended with it. Nothing else was changed: the Owner makes a guardian and a child "
                      "again with the command on the machine.")
#  W1958 (P6.19; 2026-11-29, the dated move of W1950's "still to come") - the child's own view is built
CHILD_VIEW = ("Child mode: this account sees the child's own screens in place of the adult app (W1958): the five "
              "children's tools, the learning features labelled as made by a computer, and tell someone on every page.")
CHILD_CONSENT_WITHDRAWN = ("Access ended: the guardian withdrew consent for this made-up child's review account, and its "
                           "records were erased.")
#  W1958 - CHILD MODE AT THE FLOOR: a child account reaches only its own screens and its own sign-in's routes. Every
#  route that asks who is calling passes the caller dependency, so a child is refused (403) everywhere else, and no
#  route where an adult it does not know could reach it (a board, an event, a message, peer questions) answers it.
CHILD_MODE_PREFIXES = ("/api/v1/child-mode/", "/api/v1/qep/children/")
CHILD_MODE_CALLS = (("GET", "/api/v1/auth/me"), ("POST", "/api/v1/auth/sign-out-everywhere"))
#  G193 (FU-3782) - what still answers a child whose practice record cannot be read: its page, which then holds the ways to get help and
#  the two things it may say about the platform (G194: a child whose record is damaged can complain about that), telling someone, and
#  the two calls above. Every other child route is refused, so child mode is not open to it
CHILD_ALWAYS = (*CHILD_MODE_CALLS, ("GET", "/api/v1/child-mode/home"), ("POST", "/api/v1/child-mode/tell-someone"),
                ("POST", "/api/v1/child-mode/moderation/tell-someone"),
                ("POST", "/api/v1/child-mode/my-information"), ("POST", "/api/v1/child-mode/my-information/answer"),
                ("POST", "/api/v1/child-mode/hard-to-use"))
CHILD_MODE_ONLY = ("This is a child's account in child mode: it reaches only the child's own screens, so this part of "
                   "the platform is closed to it.")


def is_child_account(user) -> bool:
    """W1958 - an account carrying child mode or a child record (whatever else it carries)."""
    return isinstance(user, dict) and (user.get("review_mode") == "child" or "child" in user)


#  M36 (W1814, W1815) - under the children's prefix, the routes a teacher runs for a circle or writes for a child are
#  never a child account's: the children's circle (a circle is a contact surface; test_w1958's census) and the
#  teacher's written feedback (the companion's rules, read with the grown-up, stay the child's)
import re as _re1814                                              # noqa: E402

CHILD_MODE_NEVER = _re1814.compile(r"^/api/v1/qep/children/(?:circle(?:/|$)|companion/[^/]+/feedback/?$)")


def child_may_call(method: str, path: str) -> bool:
    """W1958 - whether a child account may call this route: its own screens, /me and ending its own sign-ins."""
    p = str(path or "")
    if CHILD_MODE_NEVER.match(p):
        return False
    return p.startswith(CHILD_MODE_PREFIXES) or (str(method or "").upper(), p) in CHILD_MODE_CALLS


def _refuse_outside_child_mode(user, request) -> None:
    if request is None or not is_child_account(user):
        return
    if not child_may_call(getattr(request, "method", ""), getattr(getattr(request, "url", None), "path", "")):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=CHILD_MODE_ONLY)
    from agentic_core.auth import child_accounts as _ca193
    if (str(request.method).upper(), request.url.path) not in CHILD_ALWAYS and _ca193.record_unread(user):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=_ca193.RECORD_SHUT_CHILD)


def _signup_1958(acct) -> list:
    """W1958 - the guardian's sign-up notice of each feature, for /me (none when the consent store cannot be read)."""
    try:
        from agentic_core.auth import child_accounts as _ca1958
        return _ca1958.signup_notice(acct)
    except Exception:                       # noqa: BLE001 - /me answers; the guardian's page says the store's state
        return []


def guardian_refusal(acct, get=None) -> str | None:
    """W1950 review 2 - why a child review account has no access, or None. An account carrying a child record or child
    mode has access only while its guardian (the name AND id its child record carries) is an adult review account the
    Owner's command made, not revoked: revoking the guardian ends the child's access. Asked at sign-in (login), at
    every request (_sign_in_ended, the API-key branch of get_current_user) and by review_account_kind, so is_open too.
    `get` reads one account by name (default: the strict read, so a store not read whole refuses, 503)."""
    if not isinstance(acct, dict) or not (acct.get("review_mode") == "child" or "child" in acct):
        return None
    from agentic_core.auth import child_accounts as _ca1958
    #  W1958 - withdrawal ends the child's access (and erased its records); G188 - so does a consent that cannot be known
    return guardian_access_refusal(acct, get) or _ca1958.consent_refusal(acct.get("user_id"))


def guardian_access_refusal(acct, get=None) -> str | None:
    """guardian_refusal's first half: whether a child's guardian is still an active adult review account."""
    c = acct.get("child") if isinstance(acct.get("child"), dict) else {}
    g_name, g_id = c.get("guardian"), c.get("guardian_id")
    g = (get or _get_user_strict)(g_name) if isinstance(g_name, str) and g_name else None
    if (not isinstance(g, dict) or not isinstance(g_id, str) or not g_id or g.get("user_id") != g_id
            or access_revoked(g) or g.get("review_mode") != "adult" or _review_kind_of(g) is None):
        return CHILD_ACCESS_ENDED
    return None


def children_ended_said(users: dict, guardian) -> dict:
    """W1950 review 2 - what the revoke route adds when the account it revoked was a child review account's guardian:
    each such child, and the sentence that says its access ended too ({} for every other account)."""
    gid = guardian.get("user_id") if isinstance(guardian, dict) else None
    if not gid or not access_revoked(guardian):
        return {}
    kids = sorted(n for n, a in users.items() if isinstance(a, dict) and isinstance(a.get("child"), dict)
                  and a["child"].get("guardian_id") == gid and not access_revoked(a))
    if not kids:
        return {}
    return {"children_access_ended": kids,
            "children_said": ("This account was the guardian of the made-up child review account(s) "
                              f"{', '.join(kids)}: a child's access lasts only while its guardian's does, so their "
                              "access ended with this account's (each is kept; revoke-all revokes them too).")}


def _review_kind_of(acct) -> str | None:
    """The kind of a stored account the command made, or None: its kind, maker and mode, and the role its kind takes
    (a reviewer's is W1672's reviewer role, so it never approves anything; the Owner's adult and child are users)."""
    if (isinstance(acct, dict) and acct.get("account_kind") in REVIEW_ACCOUNT_KINDS
            and acct.get("review_made_by") == REVIEW_MADE_BY and acct.get("review_mode") in ("adult", "child")
            and acct.get("role") == (REVIEWER_ROLE if acct.get("account_kind") == "reviewer" else "user")):
        return acct["account_kind"]
    return None


def review_account_kind(user) -> str | None:
    """W1950 - the review kind of the signed-in account, or None: with sign-in off, for a person the users store does
    not hold under that name with that id, for one whose access was revoked, and for every account the Owner's command
    did not make (the administrator's included: it is the Owner's own and behaves as before)."""
    if not isinstance(user, dict) or not auth_enabled():
        return None
    name, uid = user.get("username"), user.get("user_id")
    if not isinstance(name, str) or not name or not isinstance(uid, str) or not uid:
        return None
    acct = _get_user(name)
    if not isinstance(acct, dict) or acct.get("user_id") != uid or access_revoked(acct):
        return None
    if guardian_refusal(acct, _get_user):         # review 2 - a child's access ends with its guardian's
        return None
    return _review_kind_of(acct)


def review_mark(record):
    """W1950 - a record whose owner (owner_id) is a review account carries review_account (its kind). Read from the
    users store at the write, with sign-in on; a mark once written is kept. Returns the record."""
    if isinstance(record, dict) and REVIEW_MARK not in record and auth_enabled():
        by_id, acct = _bound_owner_account(record)     # W2703 review 2 - by the bound id
        owner = record.get("owner_id")
        if not by_id and isinstance(owner, str) and owner:
            acct = _get_user(owner)
        kind = _review_kind_of(acct)
        if kind:
            record[REVIEW_MARK] = kind
    return record


def is_review_record(record, held=None) -> bool:
    """W1950 - whether a record is a review account's: its mark, or a name it is stamped with (REVIEWER_OWNER_FIELDS)
    that the review-accounts log says the command made (kept for good, so a revoked or removed review account's
    records stay told apart). `held` is that log's names, read once by a caller counting many records."""
    if not isinstance(record, dict):
        return False
    if record.get(REVIEW_MARK) in REVIEW_ACCOUNT_KINDS:
        return True
    if held is None:
        from agentic_core.auth import review_accounts as _ra1950
        held = _ra1950.logged_names()
    return any(isinstance(record.get(f), str) and record.get(f) in held for f in REVIEWER_OWNER_FIELDS)


def review_said(user) -> dict | None:
    """W1950 - what GET /me says of a review account (None for every other): the band, its mode, and for the child
    (child mode) the made-up child and its guardian; for an adult, the guardian's notice of each child made under it."""
    kind = review_account_kind(user)
    if not kind:
        return None
    from agentic_core.holds import BAND
    users = _load_users()
    acct = users.get(user["username"]) or {}
    if acct.get("review_mode") == "child":
        c = acct.get("child") if isinstance(acct.get("child"), dict) else {}
        return {"kind": kind, "mode": "child", "band": BAND, "child_view": CHILD_VIEW,    # W1958 - built
                "child": {"display_name": c.get("display_name"), "age_band": c.get("age_band"),
                          "guardian": c.get("guardian")},
                "said": (f"Child mode: a made-up child's review account ({c.get('display_name')}, age band "
                         f"{c.get('age_band')}), with {c.get('guardian')} as its guardian. Every feature built and held "
                         f"from the public is on for it; nothing is released. {CHILD_VIEW}")}
    notices = []
    for name, a in sorted(users.items()):
        c = a.get("child") if isinstance(a, dict) and isinstance(a.get("child"), dict) else None
        if c and c.get("guardian_id") == acct.get("user_id") and _review_kind_of(a) and not access_revoked(a):
            at = str((c.get("consent") or {}).get("at") or "")
            why = guardian_refusal(a, users.get)        # G188 - said beside the notice when the consent does not stand
            notices.append({"child": name, "display_name": c.get("display_name"), "age_band": c.get("age_band"),
                            "consent_at": at,
                            "said": (f"A child account, {c.get('display_name')} (a made-up child, age band "
                                     f"{c.get('age_band')}), was made with this account as its guardian on {at[:10]}; "
                                     f"the guardian's consent is recorded.{' ' + why if why else ''}"),
                            "signup": _signup_1958(a)})         # W1958 - what the guardian was told of each feature
    return {"kind": kind, "mode": "adult", "band": BAND, "guardian_notices": notices,
            "said": ("An adult learner's review account: every feature built and held from the public is on for it "
                     "as an adult learner would see it; nothing is released.")}


#  W1711 (FU-1991) - A REVIEWER'S RECORDS TOLD APART FOR GOOD. reviewer_mark marks the entity and feedback stores at
#  save; every other store request_owner_id stamps keeps the account's name only, and is_reviewer reads the users store,
#  which remove_account takes away. The names' history keeps a reviewer's name for good (made at register and at the
#  invitation; every reviewer the users store held taken in when it was first made), so a record is a reviewer's when it
#  carries the mark (owner_role "reviewer": business_plan.py's objectives use the key for a delegated tier, never with
#  this value) or when a name it is stamped with is in the history, or is a reviewer's account now.
REVIEWER_OWNER_FIELDS = ("owner_id", "owner", "creator_id", "submitted_by", "requested_by", "uploaded_by", "by")


def is_reviewer_record(record) -> bool:
    """W1711 - whether a record is a reviewer's: its own mark, or a name it is stamped with (REVIEWER_OWNER_FIELDS) held
    as a reviewer's in the names' history or by a reviewer's account now. A history that cannot be read whole raises
    (503): it is never read as empty."""
    if not isinstance(record, dict):
        return False
    if record.get(REVIEWER_MARK) == REVIEWER_ROLE:
        return True
    from agentic_core.auth import names as _names1711
    users = None
    for field in REVIEWER_OWNER_FIELDS:
        who = record.get(field)
        if not isinstance(who, str) or not who:
            continue
        if _names1711.is_reviewer_name(who):
            return True
        if users is None:
            users = _load_users()                   # the tolerant read: this writes nothing from it
        if is_reviewer(users.get(who)):
            return True
    return False


#  W1900 (the tester-record rider; P4.2) - THE TESTER-RECORD KEY. is_reviewer_record told a tester's record apart, through its
#  mark or the names' history, and nothing read it: a count or page over the stores the reviewer-record mark covers (projects, plans,
#  deliverables, change requests, listings, uploads, syntheses) showed a tester's record as a person's. Each of those
#  lists and counts now asks tester_labels, which reads the users store and the names' history once for the whole list:
#  a tester's record carries TESTER_RECORD, which says whether it is AI-simulated (testers.AI_SIMULATED_LABEL, word for
#  word) and its tester role; a count says how many of what it counted are testers'. A record whose tester account is
#  no longer held is in doubt and is said AI-simulated, rather than taken for a person (testers.is_synthetic's rule). A
#  list holding no tester's record answers exactly as before.
TESTER_RECORD = "tester_record"
TESTER_RECORD_SAID = ("A tester's record: a reviewer's account made it while trying the platform, so it is not a real "
                      "user's evidence and is not counted as one.")
TESTER_RECORDS_SAID = ("{n} of these are testers' records (each says so, and whether it is AI-simulated): they are not "
                       "real users' evidence.")


def _tester_names() -> set:
    """The names' history's reviewers (keys), read once; empty when it cannot be read (the marks and the users store
    still tell a tester's record apart)."""
    try:
        from agentic_core.auth import names as _n1900
        held = _n1900.read() or {}
        return set((held.get("reviewers") or {}).keys())
    except Exception:                              # noqa: BLE001 - a list is never refused for the history
        return set()


def tester_labels(rows, users: dict | None = None, held: set | None = None) -> list:
    """W1900 - for each row (a record, or a model of one), what its TESTER_RECORD says, or None for every other."""
    from agentic_core.auth import names as _n1900, testers as _t1900
    users = _load_users() if users is None else users
    held = _tester_names() if held is None else held
    out = []
    for row in rows or []:
        rec = row.model_dump() if hasattr(row, "model_dump") else row
        if not isinstance(rec, dict):
            out.append(None)
            continue
        owners = [rec.get(f) for f in REVIEWER_OWNER_FIELDS if isinstance(rec.get(f), str) and rec.get(f)]
        accts = [users.get(o) for o in owners if isinstance(users.get(o), dict)]
        marked = rec.get(_t1900.AI_SIMULATED)
        simulated = (marked is not None and marked is not False) or any(_t1900.is_synthetic(a) for a in accts)
        tester = (simulated or rec.get(REVIEWER_MARK) == REVIEWER_ROLE or any(is_reviewer(a) for a in accts)
                  or any(_n1900.key(o) in held for o in owners))
        if not tester:
            out.append(None)
            continue
        if not accts:                              # its account is not held now: in doubt, said AI-simulated
            simulated = True
        role = next((_t1900.tester_role_of(a) for a in accts if _t1900.tester_role_of(a)), None) or (
            rec.get(_t1900.TESTER_ROLE_FIELD) if rec.get(_t1900.TESTER_ROLE_FIELD) in _t1900.ROLE_IDS else None)
        out.append({"ai_simulated": bool(simulated), "tester_role": role,
                    "said": _t1900.AI_SIMULATED_LABEL if simulated else TESTER_RECORD_SAID})
    return out


def labelled(rows, labels: list | None = None) -> list:
    """W1900 - the rows (dicts), each tester's carrying TESTER_RECORD; the same list when none is a tester's."""
    labels = tester_labels(rows) if labels is None else labels
    if not any(labels):
        return rows
    return [{**r, TESTER_RECORD: lab} if lab and isinstance(r, dict) else r for r, lab in zip(rows, labels)]


def labelled_models(rows, model=None):
    """W1900 - a route answering a list of models: the list as it was when no row is a tester's, and otherwise the
    same rows, each read through the route's model (`model`, for rows that are dicts) so it answers the model's fields
    and no other, encoded, each tester's carrying TESTER_RECORD (a JSONResponse)."""
    labels = tester_labels(rows)
    if not any(labels):
        return rows
    from fastapi.encoders import jsonable_encoder
    from fastapi.responses import JSONResponse
    items = [model.model_validate(r) if model is not None and isinstance(r, dict) else r for r in rows]
    return JSONResponse(content=[{**jsonable_encoder(r), **({TESTER_RECORD: lab} if lab else {})}
                                 for r, lab in zip(items, labels)])


def testers_counted(labels: list) -> dict:
    """W1900 - what a count adds when testers' records are among what it counted ({} when none is)."""
    n = sum(1 for x in labels if x)
    if not n:
        return {}
    return {"tester_records": n, "ai_simulated_records": sum(1 for x in labels if x and x["ai_simulated"]),
            "tester_records_said": TESTER_RECORDS_SAID.format(n=n)}


def access_revoked(user) -> bool:
    """W1672 - whether the account's access was revoked. Any value but none is read as revoked."""
    return isinstance(user, dict) and bool(user.get(REVOKED))


#  W1900 (P6.2 clause 1) - SUSPENSION, REVERSIBLE, UNDER THE ADMINISTRATOR'S NAME. The admin console
#  (agentic_core/api/qep_admin.py) marks an account suspended (suspended, suspended_by, suspended_at) and ends every
#  sign-in it holds; sign-in, every token and every API key of it are then refused with this sentence. Nothing is removed:
#  the account and every record it made stay, and unsuspending restores sign-in.
SUSPENDED = "suspended"
SUSPENDED_SAID = ("This account was suspended by the platform's administrator on {date}; reversible; nothing was "
                  "removed. Its sign-in, tokens and keys are refused until the administrator lifts the suspension.")


def is_suspended(user) -> bool:
    return isinstance(user, dict) and user.get(SUSPENDED) is True


def suspended_said(user) -> str:
    return SUSPENDED_SAID.format(date=str((user or {}).get("suspended_at") or "an unrecorded date")[:10])


def sign_in_refusal(held: dict, get=None) -> str | None:
    """Why an account whose password (or second factor) was right is not signed in, or None: its access revoked
    (W1672), its suspension (W1900), or a child's guardian's access ended (W1950)."""
    if access_revoked(held):
        return ACCESS_REVOKED
    if is_suspended(held):
        return suspended_said(held)
    if reviewer_access_refusal(held):                  # G58 (FU-2666) - a reviewer's access past its expiry
        return REVIEWER_EXPIRED
    return owner_tester_refusal(held) or guardian_refusal(held, get)


def owner_tester_refusal(held) -> str | None:
    """G103 - why the Owner role's made-up administrator is not signed in: always, outside a tester sandbox (this
    process's data roots and its users store read now), so a sandbox's store copied elsewhere admits none."""
    from agentic_core.auth import testers as _testers
    return _testers.owner_tester_refusal(held, _USER_STORE)


#  W1900 (P6.1 clause 1, A3) - AN ACCOUNT THAT MUST HAVE A SECOND FACTOR AND HAS NONE reaches only its enrolment, its
#  own details and ending its sign-ins (CHILD_MODE_ONLY's shape): an administrator's account and one on the scholar
#  roster (agentic_core/auth/second_factor.py required). Asked at the caller dependency for a token and an API key alike.
SECOND_FACTOR_CALLS = (("GET", "/api/v1/auth/me"), ("POST", SIGN_OUT_EVERYWHERE_PATH))


def _refuse_until_second_factor(user, request) -> None:
    if request is None or not isinstance(user, dict):
        return
    from agentic_core.auth import second_factor as _sf1900
    why = _sf1900.required(user)
    if not why:
        return
    path = str(getattr(getattr(request, "url", None), "path", ""))
    if path.startswith(_sf1900.PREFIX + "/") or (str(getattr(request, "method", "")).upper(), path) in \
            SECOND_FACTOR_CALLS:
        return
    try:
        held = _sf1900.enrolled(user)
    except _sf1900.Unread as _exc1900:
        raise HTTPException(status_code=503, detail=_exc1900.said) from None
    if not held:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=_sf1900.ENROL_FIRST.format(
            why="this account, as " + why))


def _refuse_an_unrecorded_account(user, request) -> None:
    """G146 (FU-3134) - an account no gated route made, and that is neither the Owner's, a review account nor the
    platform's own, is refused every route but its own details, its sign-out and its second factor while the core's gate
    refuses (agentic_core/auth/account_origin.py). A caller that passes no request (a stream socket) is refused too."""
    from agentic_core.auth import account_origin as _ao146, second_factor as _sf146
    if request is not None:
        path = str(getattr(getattr(request, "url", None), "path", ""))
        if path.startswith(_sf146.PREFIX + "/") or (str(getattr(request, "method", "")).upper(), path) in \
                SECOND_FACTOR_CALLS:
            return
    why = _ao146.refusal(user)
    if why:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=why)


def _mark_second_factor(request, verified: bool) -> None:
    """W1900 - whether this request's sign-in verified a second factor, for generate_api_key (never on the account)."""
    try:
        if request is not None:
            request.state.second_factor_verified = bool(verified)
    except Exception:                              # noqa: BLE001 - a request with no state marks nothing
        pass


def revoke_access(user: dict, by: str) -> dict:
    """W1672 - ACCESS REVOKED IN ONE STEP, on the account's record, which the caller writes whole under the store's
    lock: the record is marked revoked (when, and by whom), every sign-in it held is ended (end_every_sign_in: every
    token issued before is refused, access and refresh alike), every API key it held is marked revoked and an unused
    set-password link (W1671's, on an invited account) is taken off. Sign-in is refused from then on. The account is
    kept, and so is everything it made: its records stay its own and marked."""
    stamp = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    chains = len(_live_chains(user, time.time()))
    user[REVOKED] = {"at": stamp, "by": str(by or "-")}
    end_every_sign_in(user)
    #  review 1 - the link goes in the same write: W1671 refuses a revoked account's link as well, and neither is
    #  relied on alone
    link = user.pop(INVITE_LINK, None)
    keys = 0
    for rec in (user.get("api_keys") if isinstance(user.get("api_keys"), list) else []):
        if isinstance(rec, dict) and not rec.get("revoked"):
            rec["revoked"], rec["revoked_at"] = True, stamp
            keys += 1
    return {"revoked_at": stamp, "sign_ins_ended": chains, "api_keys_revoked": keys,
            "set_password_link_retired": link is not None}


async def get_current_user(token: Optional[str] = Depends(_oauth2_scheme), request: Request = None) -> dict | None:
    """
    Returns the current user dict, or None if auth is disabled.
    Raises 401 if auth is enabled and the token is missing or invalid.
    `request` is supplied by the framework on a real request; a direct call from code passes none, and then
    there is no method to judge and nothing is refused here.
    """
    if not auth_enabled():
        #  W3400 (P6.21) - the Owner's local preview (this process only, agentic_core/preview): the made-up person the
        #  Owner looks as (no account is made; none for the public view). Preview off: None, as before
        from agentic_core import preview as _pv3400
        return _pv3400.person()

    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated",
            headers={"WWW-Authenticate": "Bearer"},
        )

    #  AN ISSUED KEY AUTHENTICATES (the Owner's ruling for the readiness round). It has its own shape, so a
    #  signed token never reaches this branch and a key never reaches the token decoder.
    if token.startswith(API_KEY_MARK):
        user, _rec1900 = _user_and_key_for_api_key(token)   # W1710 - read whole: an unreadable store refuses (503)
        if not user:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="API key not recognised.",
                                headers={"WWW-Authenticate": "Bearer"})
        _refuse_a_service_identity(user)                # G111 - a key never names a service identity
        _why1950 = owner_tester_refusal(user) or guardian_refusal(user)   # review 1 of G103; W1950 - review 2: a child's keys end with its guardian's access
        if _why1950:
            raise _ended(_why1950)
        if is_child_account(user):                      # G47 (FU-2838) - a child never signs in with a key of its own
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=CHILD_SIGNS_IN_SAID)
        if is_suspended(user):                          # W1900 - a suspended account's keys are refused
            raise _ended(suspended_said(user))
        _why1900 = _key_factor_refusal(user, _rec1900)  # W1900 review 1 - a key not made under the account's factor
        if _why1900:
            raise _ended(_why1900)
        user = _given_a_record(user)                       # G58 (FU-2666) - an account made before the record
        _refuse_a_reviewer_outside_access(user, request)   # G58 (FU-2666) - expired or outside its scope: no account
        _refuse_a_write_by_a_reader(user, request)
        _refuse_what_a_reviewer_may_not(user, request)     # W1672
        _refuse_an_unrecorded_account(user, request)       # G146 (FU-3134) - an account no gated route made
        _refuse_outside_child_mode(user, request)          # W1958 - a child reaches only its own screens
        _refuse_until_second_factor(user, request)         # W1900 - an account that must have a factor enrols first
        _mark_second_factor(request, False)
        _note_loop_acting(user)                            # W2006 - the acting loop principal, for the whole request
        _note_request3104(request, True)                   # W3104 - the method, and that a key (not a session) signed in
        return user

    payload = _decode_token(token)
    if payload.get("type") != "access":
        #  W1198b - a refresh token is not a bearer: it would last REFRESH_TOKEN_TTL, not ACCESS_TOKEN_TTL
        raise HTTPException(status_code=401, detail="Not an access token.", headers={"WWW-Authenticate": "Bearer"})
    _refuse_a_token_from_before_ids(payload)         # W1198b - before any account is looked up

    sub = payload.get("sub")
    if not sub:
        raise HTTPException(status_code=401, detail="Token missing subject.")

    user = _get_user_strict(sub)                             # W1710 - fail closed on a store not read whole
    if not user or not _same_account(payload, user):        # W1198b - only the account it was issued to
        raise HTTPException(status_code=401, detail="User not found.")
    _refuse_a_service_identity(user)                         # G111 - nor a token
    _why1503 = _sign_in_ended(payload, user)                 # W1503 - its sign-in ended by a replay or a password change
    if _why1503:
        raise _ended(_why1503)

    user = _given_a_record(user)                           # G58 (FU-2666) - an account made before the record
    _refuse_a_reviewer_outside_access(user, request)       # G58 (FU-2666) - expired or outside its scope: no account
    _refuse_a_write_by_a_reader(user, request)
    _refuse_what_a_reviewer_may_not(user, request)         # W1672 - what no tester is given
    _refuse_an_unrecorded_account(user, request)           # G146 (FU-3134) - an account no gated route made
    _refuse_outside_child_mode(user, request)              # W1958 - a child reaches only its own screens
    _sitting_refusal_g47(user, payload, request)           # G47 (FU-2838, W1920) - a child's sitting and its limits
    _refuse_until_second_factor(user, request)             # W1900 - an account that must have a factor enrols first
    _mark_second_factor(request, payload.get("sf") is True)
    _note_loop_acting(user)                                # W2006 - the acting loop principal, for the whole request
    _note_request3104(request, False)                      # W3104 - the method (a break-glass grant reads only)
    return user


def _note_request3104(request, via_key: bool) -> None:
    """W3104 (G08, BM-03) - this request's method and whether an issued key authenticated it, for owner_ids.admin_reach
    (a break-glass grant reaches a read only) and person_refusal (a grant, a consent and a mandate are a person's acts
    at a signed-in session, never a key's)."""
    from agentic_core.auth import owner_ids as _oi3104
    _oi3104.note_request(getattr(request, "method", None), via_key)


def _note_loop_acting(user) -> None:
    """W2006 (N04; N03 review 1) - a loop principal's request is stamped as its for the whole request, so every
    in-process filing it makes is loop-made (agentic_core/auth/loop_principals.py acting())."""
    from agentic_core.auth.loop_principals import note_acting
    note_acting(user)


async def require_admin(user: dict | None = Depends(get_current_user)) -> dict:
    if not auth_enabled():
        return {"username": "admin", "role": "admin"}
    if not isinstance(user, dict) or user.get("role") != "admin":
        raise HTTPException(status_code=403, detail="Admin access required.")
    return user


# ── Owner scoping (the §17.5 user-isolation invariant) ───────────────────────

def request_owner_id(user: dict | None, requested: str = "default") -> str:
    """The owner id to STAMP onto records a request creates. Single-user mode → the caller-supplied
    id (back-compat). With auth enabled → ALWAYS the authenticated username (server-side; a client
    cannot claim another owner)."""
    if auth_enabled() and user:
        return user.get("username") or "default"
    return requested or "default"


def entity_owner_stamp(user: dict | None, requested: str | None = None) -> dict:
    """W753 (FU-1048; the Owner's ruling of 2026-10-14) - THE OWNER A NEW ENTITY RECORD CARRIES, and how it was
    decided: {"owner_id", "owner_stamped": True, "owner_stamp_basis"}, written onto the record by every door that
    makes an entity. With sign-in on nothing changes: request_owner_id's stamp, the signed-in person. With it off,
    an owner the request named is kept (the suite names its own, which the quarantine rule reads), and a request
    that named none, or sent the old single-user label, gets the configured single-user owner, never the label.
    ENTITY DOORS ONLY: profiles and workspaces keep calling request_owner_id, so the Owner's saved profile stays
    under the key it has always had."""
    from agentic_core.config import SINGLE_USER_LABEL, single_user_owner
    named = str(requested or "").strip()
    if auth_enabled():
        return {"owner_id": request_owner_id(user, named or SINGLE_USER_LABEL), "owner_stamped": True,
                "owner_stamp_basis": ("the signed-in person who made it" if user else
                                      "sign-in is on and no person was on this call, so the owner the request "
                                      "carried (the old label when it carried none)")}
    if named and named != SINGLE_USER_LABEL:
        return {"owner_id": named, "owner_stamped": True,
                "owner_stamp_basis": "named by the request that made it (sign-in is off)"}
    so = single_user_owner()
    return {"owner_id": so["owner_id"], "owner_stamped": True, "owner_stamp_basis": so["basis"]}


def user_can_access(user: dict | None, owner_id: str | None) -> bool:
    """Owner-scoping read/mutate check. Single-user mode → always allowed (back-compat). With auth
    enabled: admins see everything; otherwise the record's owner must be the authenticated user —
    legacy/unowned records (no owner_id) are admin-only, never leaked to other tenants."""
    if not auth_enabled() or user is None:
        return True
    from agentic_core.auth import owner_ids as _oi3104       # W3104 - the one helper (no entity is named here)
    mine = bool(owner_id) and owner_id == user.get("username")
    if _oi3104.admin_reach(user, None, "record"):
        if not mine:                                     # OWNER RULING 2026-12-27 - somebody else's words come in with it,
            from agentic_core.ai import persons_mark     # and the asker's own tick does not cover them
            persons_mark.others_words()
        return True
    return mine


# ── API models ────────────────────────────────────────────────────────────────

class RegisterRequest(BaseModel):
    username: str
    password: str
    role: str = "user"
    #  W1711 (FU-1891) - an administrator gives a removed name back to the same person returning, and only so
    returning_person: bool = False
    #  G58 (FU-2666) - a reviewer's access: how many days it lasts and the areas it reaches (defaults when not given)
    reviewer_days: Optional[int] = None
    reviewer_scope: Optional[list] = None


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int


class RefreshRequest(BaseModel):
    refresh_token: str

# ── Endpoints ─────────────────────────────────────────────────────────────────

#  W865 (FU-1089) - A LIMIT ON ATTEMPTS. A failed sign-in counts against the name tried and the address it came from;
#  past either limit within the window the next attempt is answered 429, before any password is checked. Signup counts
#  the accounts created from an address. Kept in this process's memory: a restart clears the counts and each worker counts its own. The address
#  is the connection's peer: a forwarded-for header is not trusted, because anyone can write one.
SIGNIN_FAILS_PER_NAME = 5
SIGNIN_FAILS_PER_ADDRESS = 20
SIGNUPS_PER_ADDRESS = 5
ATTEMPT_WINDOW_S = 15 * 60
_ATTEMPTS: dict = {}


def _attempt_address(request: Request | None) -> str:
    return str(getattr(getattr(request, "client", None), "host", None) or "unknown")


def _attempt_sweep(now: float) -> None:
    """G176 review 1 - a name or an address is held no longer than its count: every one whose last try is past the window
    is dropped, whoever is counted next. It was kept until a restart, though the privacy facts said the window."""
    for k, stamps in list(_ATTEMPTS.items()):
        if stamps and now - stamps[-1] >= ATTEMPT_WINDOW_S:
            _ATTEMPTS.pop(k, None)


def _attempt_wait(key: str, limit: int) -> int:
    """Seconds until `key` may try again, or 0 when it is under its limit within the window."""
    now = time.monotonic()
    _attempt_sweep(now)
    stamps = [t for t in _ATTEMPTS.get(key, []) if now - t < ATTEMPT_WINDOW_S]
    if stamps:
        _ATTEMPTS[key] = stamps
    if len(stamps) < limit:
        return 0
    return max(1, int(ATTEMPT_WINDOW_S - (now - stamps[-limit])) + 1)


def _attempt_count(key: str) -> None:
    _ATTEMPTS.setdefault(key, []).append(time.monotonic())


def _too_many(what: str, wait: int) -> HTTPException:
    return HTTPException(status_code=429, headers={"Retry-After": str(wait)}, detail=(
        f"Too many {what}: try again in {wait} second(s). Nothing was checked or created. The count is kept "
        f"for {ATTEMPT_WINDOW_S // 60} minutes."))


@router.post("/token", response_model=TokenResponse)
async def login(request: Request, form: OAuth2PasswordRequestForm = Depends()):
    _require_auth_deps()
    _name865 = "signin:name:" + " ".join(str(form.username or "").split()).casefold()
    _addr865 = "signin:addr:" + _attempt_address(request)
    _wait865 = (_attempt_wait(_name865, SIGNIN_FAILS_PER_NAME)
                or _attempt_wait(_addr865, SIGNIN_FAILS_PER_ADDRESS))
    if _wait865:
        raise _too_many("failed sign-ins for this name or from this address", _wait865)
    user = _get_user_strict(form.username)        # W1710 - read whole, or 503 and nothing checked
    # Self-heal: an admin created with a random password (ADMIN_PASSWORD was unset at bootstrap)
    # adopts the env password once the operator sets it — no hardcoded default ever exists.
    if (user and user.get("username") == "admin" and user.get("password_source") == "random-unset"):
        env_pw = os.getenv("ADMIN_PASSWORD", "")
        if env_pw:
            with _users_mutation():                      # W369
                users = _load_users_strict()
                users["admin"]["hashed_password"] = _pwd_ctx.hash(env_pw)
                users["admin"]["password_source"] = "env"
                end_every_sign_in(users["admin"])        # W1503 - a password change ends every sign-in
                _save_users(users)
                user = users["admin"]
    #  W1710 (FU-1894) - ONE VERIFICATION, WHATEVER THE NAME. A name no account holds was answered before any hash was
    #  checked, so a refusal's timing said which names are held. passlib's verify(secret, None) runs its dummy
    #  verification and answers False, so the unknown name and an invited account (no password yet) verify against None
    #  rather than skip: every refused sign-in runs exactly one verification.
    _held1710 = user.get("hashed_password") if isinstance(user, dict) else None
    _ok1710 = _pwd_ctx.verify(form.password, _held1710 if isinstance(_held1710, str) else None)
    if not user or not _ok1710:
        _attempt_count(_name865)
        _attempt_count(_addr865)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    _ATTEMPTS.pop(_name865, None)                 # W865 - a successful sign-in clears its name's count
    #  W1503 (FU-1897) - the sign-in starts a chain on the account record: read again, whole, under the store's lock,
    #  and written with it; an account changed since its password was checked is not signed in to
    with _users_mutation():
        users = _load_users_strict()
        held = users.get(form.username)
        if not isinstance(held, dict) or held.get("user_id") != user.get("user_id") \
                or held.get("hashed_password") != user.get("hashed_password"):
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Incorrect username or password.",
                                headers={"WWW-Authenticate": "Bearer"})
        if access_revoked(held):                      # W1672 - a revoked account is never signed in to
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=ACCESS_REVOKED)
        if is_suspended(held):                        # W1900 - nor a suspended one (reversible; nothing removed)
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=suspended_said(held))
        if _outside_reviewer(held) and REVIEWER_ACCESS not in held:     # G58 (FU-2666) - made before the record
            held[REVIEWER_ACCESS] = reviewer_access_record(by=LEGACY_REVIEWER_GRANT)
        if reviewer_access_refusal(held):             # G58 (FU-2666) - nor a reviewer past its access's expiry
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=REVIEWER_EXPIRED)
        _why1950 = owner_tester_refusal(held) or guardian_refusal(held, users.get)  # G103; W1950 - review 2: nor a child whose guardian's access ended
        if _why1950:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=_why1950)
        if is_child_account(held):                    # G47 (FU-2838) - nor any child: never a password of its own
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=CHILD_SIGNS_IN_SAID)
        #  W1900 (P6.1 clause 1) - an enrolled account's password alone yields no pair: a step token that opens only
        #  the second factor's verify route (agentic_core/auth/second_factor.py)
        from agentic_core.auth import second_factor as _sf1900
        try:
            _enrolled1900 = auth_enabled() and _sf1900.enrolled(held)    # A9 - with sign-in off, as before
        except _sf1900.Unread as _exc1900:
            raise HTTPException(status_code=503, detail=_exc1900.said) from None
        if _enrolled1900:
            return _sf1900.needed_answer(held)
        chain, jti = _start_chain(held)
        _save_users(users)
    _sign_in_day(held)                            # W1710 - the day, once; a failure to record it refuses nothing
    return _pair(held, chain, jti)


#  G47 (FU-2838, P6.19 clause 1) - A CHILD SIGNS IN ONLY THROUGH ITS GUARDIAN. The password route above and an issued
#  key refuse every child account (CHILD_SIGNS_IN_SAID); child_pair is the one place a child's sign-in is made, called
#  from the guardian's hand-over (agentic_core/api/child_mode.py, the guardian's own session on the device) and from
#  the one route here for the guardian's one-time code. Each starts a sitting (child_accounts.start_sitting) that
#  get_current_user asks of every request the child's token makes (_sitting_refusal_g47): a chain no guardian path
#  started is refused, and so is a sitting past the guardian's limits (child mode's /me and ending its sign-ins still
#  answer). Failed codes are counted per address as failed sign-ins are (CHILD_CODE_FAILS_PER_ADDRESS).
CHILD_SIGNS_IN_SAID = ("A child signs in only through its guardian's device session or a one-time code its guardian "
                       "issues, never with a password or a key of its own.")
CHILD_CODE_FAILS_PER_ADDRESS = 10
CHILD_CODE_PATH = "/api/v1/auth/child-code"


def _sitting_refusal_g47(user, payload: dict, request) -> None:
    #  the account's own record, read here (a child mode record or a child record): every child account's token
    if not (isinstance(user, dict) and (user.get("review_mode") == "child" or isinstance(user.get("child"), dict))):
        return
    from agentic_core.auth import child_accounts as _ca47
    why = _ca47.sitting_refusal(user, payload.get("chain"), getattr(getattr(request, "url", None), "path", ""))
    if why == _ca47.NOT_A_SITTING:
        raise _ended(why)
    if why:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=why)


def child_pair(acct: dict, via: str) -> "TokenResponse":
    """The one place a child's sign-in is made (G47): the child's account read again, whole, under the store's lock,
    checked as at every request (its guardian, its consent, its hold), a chain started and a sitting begun."""
    from agentic_core.auth import child_accounts as _ca47
    if via not in ("code", "device"):
        raise ValueError("a child signs in through the guardian's device session or the guardian's code")
    with _users_mutation():
        users = _load_users_strict()
        held = users.get(acct.get("username")) if isinstance(acct, dict) else None
        if (not isinstance(held, dict) or held.get("user_id") != acct.get("user_id") or not is_child_account(held)
                or access_revoked(held) or is_suspended(held)):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=_ca47.CODE_REFUSED)
        why = guardian_refusal(held, users.get)
        if why:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=why)
        chain, jti = _start_chain(held)
        _save_users(users)
    _ca47.start_sitting(held, chain, via)
    return _pair(held, chain, jti)


class ChildCodeRequest(BaseModel):
    model_config = {"extra": "forbid"}
    code: str = Field(..., min_length=1, max_length=40)


@router.post("/child-code", response_model=TokenResponse)
async def child_code_sign_in(req: ChildCodeRequest, request: Request):
    """A child signs in with the one-time code its guardian issued (G47, FU-2838): single-use, short-lived, bound to
    that child; failed codes are counted per address. With sign-in off there is no child account (404)."""
    _require_auth_deps()
    if not auth_enabled():
        raise HTTPException(status_code=404, detail="With sign-in off there is no child account.")
    from agentic_core.auth import child_accounts as _ca47
    addr = "childcode:addr:" + _attempt_address(request)
    wait = _attempt_wait(addr, CHILD_CODE_FAILS_PER_ADDRESS)
    if wait:
        raise _too_many("codes that did not work from this address", wait)
    try:
        acct = _ca47.take_code(req.code)
    except _ca47.NotChildMode as exc:
        _attempt_count(addr)
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from None
    except (OSError, ValueError):
        raise HTTPException(status_code=503, detail="The codes could not be read whole, so no one was signed in.") \
            from None
    return child_pair(acct, "code")


@router.post("/refresh", response_model=TokenResponse)
async def refresh(req: RefreshRequest):
    payload = _decode_token(req.refresh_token)
    if payload.get("type") != "refresh":
        raise HTTPException(status_code=400, detail="Not a refresh token.")
    _refuse_a_token_from_before_ids(payload)         # W1198b - the refresh token's too
    username = payload.get("sub")
    #  W1503 (FU-1897) - A REFRESH TOKEN IS RETIRED ON USE: the account's record is read, checked and written whole
    #  under the store's lock, so of two uses of one token only the first is answered
    with _users_mutation():
        users = _load_users_strict()
        user = users.get(username) if isinstance(username, str) else None
        if not isinstance(user, dict) or not _same_account(payload, user):   # W1198b - its account's alone
            raise HTTPException(status_code=401, detail="User not found.")
        why = _sign_in_ended(payload, user)
        if why:
            raise _ended(why)
        chains = _live_chains(user, time.time())
        chain = chains.get(payload["chain"])
        if chain is None:                             # it ran out between the two readings of the clock
            raise _ended(SIGN_IN_ENDED)
        if chain["jti"] != payload["jti"]:
            #  a retired refresh token sent again: a copy is in use, so the chain is ended for whoever holds it
            chains.pop(payload["chain"])
            user[REFRESH_CHAINS] = chains
            _save_users(users)
            raise _ended(REPLAYED)
        jti = secrets.token_urlsafe(18)
        chain.update(jti=jti, exp=_chain_exp(time.time()),
                     renewed_at=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()))
        user[REFRESH_CHAINS] = chains
        _save_users(users)
    _sign_in_day(user)                            # W1710 - a renewal is a sign-in day too
    return _pair(user, payload["chain"], jti, second_factor=payload.get("sf") is True)     # W1900 - the mark carried on


def _sign_in_day(user) -> None:
    """W1710 (FU-1878) - the day this account signed in or renewed, recorded once a day by its account id, only with
    sign-in on; never raises (agentic_core/auth/sign_in_days.py)."""
    if not auth_enabled() or not isinstance(user, dict):
        return
    if review_account_kind(user):                 # W1950 - a review account is left out of the returns count
        return
    try:
        from agentic_core.auth import sign_in_days
        sign_in_days.record(user.get("user_id"))
    except Exception:                             # noqa: BLE001 - a day not recorded never refuses a sign-in
        pass


#  W1706 - AND THE NAME A RECORD MADE WITH SIGN-IN OFF GIVES WHOEVER ASKED. With sign-in off no account is signed in,
#  and a support ticket's asker, a rating's or a confirmation's giver, a reflection tag's and an Owner field's setter
#  are recorded under the name "anonymous" (agentic_core/api/support.py, horizon.py). user_can_access compares a
#  record's owner with the username, so an account under that name would be shown, as its own, every ticket asked while
#  sign-in was off as waiting on it, and could confirm them. The name is refused as an account's, in any case or
#  spacing, beside W864's label, at every path: register (the administrator's too), signup and the invitation call
#  _reserved_name_refusal, and the SSH command that sets an account's password (agentic_core/auth/set_password.py) asks
#  reserved_name_held. An account that already holds such a name, as records write it, is kept, not deleted, and said:
#  the administrator's account listing (GET /users) marks it, name_reserved, which the Accounts page shows beside it.
#  One under the name written another way is refused at creation but shown none of those records, so it is not marked.
SIGN_IN_OFF_ASKER = "anonymous"
ASKER_REFUSED = (f"'{SIGN_IN_OFF_ASKER}' is the name records made while sign-in was off give whoever asked, rated or "
                 f"confirmed with no account signed in (a support ticket's asker among them), so an account under it "
                 f"would be shown those records as its own: it cannot be an account's name. Nothing was created.")
_NOTHING_CREATED = ". Nothing was created."      # review 2 - with the reason's own full stop: the sentence adds one
NAME_HELD_SAID = ("{why}. This account holds that name and is kept, not deleted: until its access is revoked or it is "
                  "removed (python -m agentic_core.auth.remove_account NAME, on the machine), it is shown the records "
                  "made under that name as its own.")


#  W864 (FU-1152) - NAMES NO PERSON MAY HOLD. Records made while sign-in was off are owned under the label 'default'
#  (older ones) or the configured single-user owner (W753), and user_can_access compares a record's owner with the
#  username: an account under either name would be shown every such record. The label is refused at register and
#  signup; the configured owner's name is refused at signup and allowed only at the admin register route, where the
#  Owner creates their own account.
def _reserved_name_refusal(username: str, *, admin_register: bool, returning: bool = False) -> str | None:
    from agentic_core.config import SINGLE_USER_LABEL, single_user_owner
    name = " ".join(str(username or "").split()).casefold()
    if name == SINGLE_USER_LABEL.casefold():
        return (f"'{SINGLE_USER_LABEL}' is the label records made while sign-in was off carry, so an account under it "
                f"would be shown every one of them: it cannot be an account's name. Nothing was created.")
    if name == SIGN_IN_OFF_ASKER:                # W1706 - at every path, the administrator's register too
        return ASKER_REFUSED
    from agentic_core.auth import names as _names_key
    if _names_key.is_a_key(username):            # at every path: a name that is a key made from another account's
        return _names_key.A_KEY_REFUSED
    owner = str(single_user_owner().get("owner_id") or "").casefold()
    if not admin_register and owner and name == owner:
        return ("that is the name records made while sign-in was off are owned under (this deployment's single-user "
                "owner), so an account under it would be shown every one of them. Only the Owner's own account, "
                "created by an admin, may hold it. Nothing was created.")
    #  W1711 (FU-1891) - A REMOVED NAME GOES TO NO ONE ELSE. The person's records stay under it after remove_account,
    #  so an account given it was shown them: the names' history (agentic_core/auth/names.py) keeps every removed name,
    #  refused here at signup and at the invitation always, and at the administrator's register unless the account is
    #  for the same person returning (RegisterRequest.returning_person). Matched by the same key as above (blanks
    #  collapsed, case folded). A history that cannot be read whole refuses (503), never read as empty.
    if not (admin_register and returning):
        from agentic_core.auth import names as _names1711
        if _names1711.removed_record(username) is not None:
            return _names1711.REMOVED_REFUSED
    return None


def reserved_name_held(username) -> str | None:
    """W1706 - why an account's name is one records made while sign-in was off are owned under, exactly as they write
    it (W864's label, the sign-in-off asker), so the account is shown them as its own; or None. user_can_access compares
    a record's owner with the username as it is written: an account under the name written another way (its case, a
    blank) is shown none of them, so it is not one here, though no account may be given such a name now. The configured
    single-user owner's name is not one: the Owner's own account, made by an administrator, holds it."""
    from agentic_core.config import SINGLE_USER_LABEL
    if str(username or "") not in (SINGLE_USER_LABEL, SIGN_IN_OFF_ASKER):    # review 1 - as records write it
        return None
    why = _reserved_name_refusal(str(username), admin_register=True)
    return why[:-len(_NOTHING_CREATED)] if why and why.endswith(_NOTHING_CREATED) else why


def _name_held_said(username, twins=()) -> dict:
    """W1706 - the account listing's mark on an account under a name no account may hold, or nothing at all. TWINS: the names, as
    a Windows disk reads them, that more than one account holds; none can be made now, and one made before is said."""
    why = reserved_name_held(username)
    if twins and not why:
        from agentic_core.auth import names as _names_tw
        if _names_tw.one_file(username) in twins:
            return {"name_shared": _names_tw.TWIN_HELD}      # a mark of its own: this name may be held, beside no twin
    return {"name_reserved": NAME_HELD_SAID.format(why=why)} if why else {}


@router.post("/register")
async def register(req: RegisterRequest, _admin: dict = Depends(require_admin)):
    """Register a new user. Admin only."""
    _require_auth_deps()
    _why864 = _reserved_name_refusal(req.username, admin_register=True,
                                     returning=bool(req.returning_person))     # W1711
    if _why864:
        raise HTTPException(status_code=409, detail=_why864)
    #  W2703 - the removed account's id, read before the name is given back: its entities move to the new account
    _gone2703 = None
    if req.returning_person:
        from agentic_core.auth import names as _names2703
        _gone2703 = (_names2703.removed_record(req.username) or {}).get("user_id")
    _access2666 = None
    if req.role == REVIEWER_ROLE:                # G58 (FU-2666) - a reviewer's access expires and is scoped
        try:
            _access2666 = reviewer_access_record(req.reviewer_days, req.reviewer_scope,
                                                 by=(_admin or {}).get("username") if isinstance(_admin, dict) else None)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=f"{exc}; nothing was created.") from None
    elif req.reviewer_days is not None or req.reviewer_scope is not None:
        raise HTTPException(status_code=422, detail="Only a reviewer's account takes an expiry and a scope; nothing "
                                                    "was created.")
    #  G123 (P18.14 clause 4) - an account for someone other than the Owner, not a reviewer's, opens the un-held core:
    #  it reads the release gate and is refused while the core's rows are open (it can only refuse)
    _core123 = core_gate_refusal(review=req.role == REVIEWER_ROLE, owner_own=is_owners_own_name(req.username))
    if _core123:
        raise HTTPException(status_code=403, detail=_core123)
    with _users_mutation():                      # W369
        users = _load_users_strict()             # W1710 - never written over a store not read whole
        if req.username in users:
            raise HTTPException(status_code=409, detail=f"Username '{req.username}' already exists.")
        from agentic_core.auth import names as _names_tw
        if _names_tw.twin(users, req.username):
            raise HTTPException(status_code=409, detail=_names_tw.TWIN_REFUSED)
        users[req.username] = {
            "user_id": str(uuid.uuid4()),
            "username": req.username,
            "hashed_password": _pwd_ctx.hash(req.password),
            "role": req.role if req.role in ROLES else "user",          # W1672 - a reviewer too
            "created_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "api_keys": [],
            **({REVIEWER_ACCESS: _access2666} if _access2666 else {}),
        }
        from agentic_core.auth import account_origin as _ao146       # G146 (FU-3134) - the route that made it
        _ao146.stamp(users[req.username], "register", gate_asked=req.role != REVIEWER_ROLE)
        _save_users(users)
    #  W1711 - in one write of the names' history: the name given back (taken off the removed list) when the account
    #  is for the person returning, and kept as a reviewer's when it is one
    from agentic_core.auth import names as _names1711
    _made = users[req.username]
    _given = _names1711.after_register(req.username, _made["user_id"], _made["role"], bool(req.returning_person),
                                       users)
    if _given and _gone2703:              # W2703 - the person's entities come back with the name, by account id
        from agentic_core.auth import owner_ids as _oi2703
        _oi2703.given_back(_gone2703, _made["user_id"])
    return {"status": "created", "username": req.username, "role": _made["role"],
            **({REVIEWER_ACCESS: _made[REVIEWER_ACCESS]} if REVIEWER_ACCESS in _made else {}),
            **({"given_back": _names1711.GIVEN_BACK} if _given else {})}


#  W2702 review 1 - the field an account made by self-serve sign-up carries (holds.is_open: such an account is the
#  public's, so a religious delivery never opens for it, even once sign-up is closed again)
SELF_SERVE_MARK = "self_serve_signup"


def is_owners_own_name(username, user_id=None) -> bool:
    """G123 - whether an account under this name is the Owner's own: the configured single-user owner's name (W864:
    the one name only the Owner's own account, made by an admin, may hold), written exactly as configured. G136a
    (FU-3135) - or an account the Owner's dated record names as the Owner's own (agentic_core/auth/owner_accounts.py):
    an existing account (its `user_id` given) by its account id only, one about to be made by its exact name."""
    from agentic_core.auth import owner_accounts as _oa136
    if _oa136.is_owners_own(username, user_id):
        return True
    from agentic_core.config import single_user_owner
    who = single_user_owner()
    if who.get("source") != "configured":        # the role word names no one: no name is the Owner's by it
        return False
    owner = str(who.get("owner_id") or "")
    #  review 1 - the name exactly as configured: W864's folded match is a REFUSAL of others; as an exemption it let
    #  "Owner" (or " owner ") through the gate as a second, ordinary account beside the Owner's own "owner"
    return bool(owner) and str(username or "") == owner


def core_gate_refusal(*, review: bool, owner_own: bool = False) -> str:
    """G123 - the un-held core's gate (agentic_core/holds.py core_refusal, which reads release_gate()): the 403's words,
    or "" when the account is a review account, the Owner's own, or the gate is clear. It only ever refuses."""
    from agentic_core import holds as _holds123
    return _holds123.core_refusal(review=review, owner_own=owner_own)


def self_serve_signup_enabled() -> bool:
    """§14 (W297) — self-serve signup is an OWNER POLICY, not a default: the mechanism exists,
    the switch stays with the Owner (SELF_SERVE_SIGNUP_ENABLED=true). Off by default."""
    return os.getenv("SELF_SERVE_SIGNUP_ENABLED", "false").lower() == "true"


@router.get("/config")
async def auth_config():
    """The auth surface's honest public configuration — what the front door may truthfully offer.
    (No secrets: just which modes are on, so the UI never renders signup theatre.)"""
    return {"auth_enabled": auth_enabled(),
            "self_serve_signup_enabled": self_serve_signup_enabled(),
            "registration": ("self-serve (Owner-enabled)" if self_serve_signup_enabled()
                             else "Owner-curated (admin creates accounts)")}


class SignupRequest(BaseModel):
    username: str
    password: str


@router.post("/signup")
async def self_serve_signup(req: SignupRequest, request: Request = None):
    """§14 (W297) — PUBLIC self-serve signup, active ONLY when the Owner enables
    SELF_SERVE_SIGNUP_ENABLED (403 otherwise — never silently open). Always creates role 'user'
    (self-serve can never mint admins); auth must also be enabled for signup to be meaningful."""
    if not auth_enabled():
        raise HTTPException(status_code=409,
                            detail="Auth is disabled (single-user mode) — signup is meaningless until "
                                   "the Owner enables AUTH_ENABLED.")
    if not self_serve_signup_enabled():
        raise HTTPException(status_code=403,
                            detail="Self-serve signup is not enabled — accounts are Owner-curated. "
                                   "Ask the Owner for access.")
    #  G123 (P18.14 clause 4) - the switch alone no longer opens the core: sign-up reads the release gate, and is
    #  refused while the core's rows are open, whatever SELF_SERVE_SIGNUP_ENABLED says (never the Owner's, never a
    #  reviewer's: a self-serve account is the public's)
    _core123 = core_gate_refusal(review=False)
    if _core123:
        raise HTTPException(status_code=403, detail=_core123)
    _require_auth_deps()
    #  W865 (FU-1089) - signup counts the accounts created from an address: mass creation is what a limit stops
    _addr_su865 = "signup:addr:" + _attempt_address(request)
    _wait_su865 = _attempt_wait(_addr_su865, SIGNUPS_PER_ADDRESS)
    if _wait_su865:
        raise _too_many("accounts created from this address", _wait_su865)
    if len(req.username.strip()) < 3 or len(req.password) < 8:
        raise HTTPException(status_code=422,
                            detail="Username must be ≥3 chars and password ≥8 chars.")
    _why864 = _reserved_name_refusal(req.username, admin_register=False)
    if _why864:
        from agentic_core.auth.names import REMOVED_REFUSED as _removed1711
        if _why864 == _removed1711:              # W1711 - it says a name was held, so it counts as W1710's 409 does
            _attempt_count(_addr_su865)
        raise HTTPException(status_code=409, detail=_why864)
    if req.username != req.username.strip():
        #  W1198b - filed under itself, such a name signed in as the account of the stripped name
        raise HTTPException(status_code=422, detail="A name cannot begin or end with a blank: nothing was "
                                                    "created.")
    with _users_mutation():                      # W369
        users = _load_users_strict()             # W1710 - never written over a store not read whole
        if req.username in users:
            #  W1710 (FU-1895) - a signup refused as already existing counts toward the address's limit, as an account
            #  made does: names cannot be probed past it (no other refusal counts: a 422, the reserved names' 409, 403
            #  off, 409 sign-in off)
            _attempt_count(_addr_su865)
            raise HTTPException(status_code=409, detail=f"Username '{req.username}' already exists.")
        #  W1711, review 2 - the removed names asked again under the users store's lock: remove_account records the
        #  name under this lock before it deletes the account, so a signup checked above, before a removal that ran
        #  while it waited for the lock, would otherwise take the name the removal had just listed
        from agentic_core.auth import names as _names_r2
        if _names_r2.removed_record(req.username) is not None:
            _attempt_count(_addr_su865)
            raise HTTPException(status_code=409, detail=_names_r2.REMOVED_REFUSED)
        if _names_r2.twin(users, req.username):
            _attempt_count(_addr_su865)          # it says a name is held, as the 409 above does
            raise HTTPException(status_code=409, detail=_names_r2.TWIN_REFUSED)
        users[req.username] = {
            "user_id": str(uuid.uuid4()),
            "username": req.username.strip(),
            "hashed_password": _pwd_ctx.hash(req.password),
            "role": "user",                     # NEVER admin via self-serve
            SELF_SERVE_MARK: True,              # W2702 review 1 - the public's account: opens nothing delivered for review
            "created_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "api_keys": [],
        }
        from agentic_core.auth import account_origin as _ao146       # G146 (FU-3134) - the route that made it
        _ao146.stamp(users[req.username], "sign-up", gate_asked=True)
        _save_users(users)
    _attempt_count(_addr_su865)                  # W865 - an account was created from this address
    try:
        from agentic_core.gaas.v5 import UEGLogger
        UEGLogger().log({"type": "auth.self_serve_signup", "username": req.username.strip()})
    except Exception:
        pass
    return {"status": "created", "username": req.username.strip(), "role": "user"}


@router.get("/me")
async def me(current_user: dict | None = Depends(get_current_user)):
    if not auth_enabled():
        return {"auth_enabled": False, "message": "Single-user mode — no auth required."}
    if not isinstance(current_user, dict):           # W1673 (test_w868) - a call from code passes no person
        raise HTTPException(status_code=401, detail="Not authenticated")
    from agentic_core.auth import testers as _testers  # W1673
    review = review_said(current_user)            # W1950 - a review account only; every other answers as before
    return {
        "user_id": current_user["user_id"],
        "username": current_user["username"],
        "role": current_user["role"],
        "created_at": current_user["created_at"],
        "api_keys_count": len(current_user.get("api_keys", [])),
        #  W1673 - the account's tester role (one of the eleven, or none) and whether it is a synthetic AI tester's
        "tester_role": _testers.tester_role_of(current_user),
        "synthetic": _testers.is_synthetic(current_user),
        **({"review_account": review} if review else {}),
        #  G162 (FU-3475) - to an administrator at their own session: that they are the safeguarding lead, or that none is known
        **({"safeguarding": _sg} if (_sg := _safeguarding_said(current_user)) else {}),
        #  W1900 - whether a second factor guards this account and whether it must (no secret, no code)
        "second_factor": _second_factor_said(current_user),
    }


def _safeguarding_said(user):
    from agentic_core.auth import child_accounts as _ca162
    return _ca162.said_to_an_admin(user)


def _second_factor_said(user) -> dict:
    from agentic_core.auth import second_factor as _sf1900
    why = _sf1900.required(user)
    try:
        on = _sf1900.enrolled(user)
    except _sf1900.Unread:
        return {"enrolled": None, "required": bool(why), "required_why": why, "said": _sf1900.STORE_UNREAD}
    return {"enrolled": on, "required": bool(why), "required_why": why}


@router.post("/api-key")
async def generate_api_key(current_user: dict | None = Depends(get_current_user), request: Request = None):
    """Generate a long-lived API key for the current user. Stored as a hash."""
    if not auth_enabled():
        return {"message": "Auth disabled — API keys not required in single-user mode."}
    if not isinstance(current_user, dict) or not current_user.get("username"):
        raise HTTPException(status_code=401, detail="Not authenticated", headers={"WWW-Authenticate": "Bearer"})
    #  W1900 (A3) - an account enrolled in, or required to have, a second factor makes a key only in a sign-in whose
    #  factor was verified: a key is never a way round the code
    from agentic_core.auth import second_factor as _sf1900
    try:
        _guarded1900 = bool(_sf1900.required(current_user)) or _sf1900.enrolled(current_user)
    except _sf1900.Unread as _exc1900:
        raise HTTPException(status_code=503, detail=_exc1900.said) from None
    if _guarded1900 and getattr(getattr(request, "state", None), "second_factor_verified", False) is not True:
        raise HTTPException(status_code=403, detail=_sf1900.API_KEY_NEEDS_FACTOR)

    raw_key = f"{API_KEY_MARK}{secrets.token_hex(24)}"
    with _users_mutation():                      # W369
        users = _load_users_strict()
        user = users.get(current_user["username"])
        if not user:
            raise HTTPException(status_code=404, detail="User not found.")

        key_record = {
            "key_id": uuid.uuid4().hex[:8],
            "key_prefix": raw_key[:API_KEY_PREFIX_LEN],
            "hashed_key": _pwd_ctx.hash(raw_key),
            "created_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        }
        if _guarded1900:                         # W1900 review 1 - made under the account's enrolment, bound to it
            try:
                _entry1900 = _sf1900.entry_of(user)
            except _sf1900.Unread as _exc1900:
                raise HTTPException(status_code=503, detail=_exc1900.said) from None
            if not _entry1900 or not _entry1900.get("id"):
                raise HTTPException(status_code=403, detail=_sf1900.API_KEY_NEEDS_FACTOR)
            key_record[API_KEY_FACTOR] = _entry1900["id"]
        user.setdefault("api_keys", []).append(key_record)
        users[current_user["username"]] = user
        _save_users(users)

    return {
        "api_key": raw_key,
        "key_id": key_record["key_id"],
        "note": "Store this key securely — it will not be shown again.",
        "accepted": True,
        "accepted_basis": ("send it as the bearer value. It is accepted wherever a signed token is, as the same "
                           "person with the same role; it does not expire. Revoke it with DELETE /api/v1/auth/api-key/{key_id}."),
    }


@router.delete("/api-key/{key_id}")
async def revoke_api_key(key_id: str, current_user: dict | None = Depends(get_current_user)):
    """Revoke one of the caller's OWN keys. The record is kept and marked, so the key's history stays readable;
    a revoked key admits nobody from that moment."""
    if not auth_enabled():
        return {"message": "Auth disabled — API keys not required in single-user mode."}
    with _users_mutation():
        users = _load_users_strict()
        user = users.get(current_user["username"])
        rec = next((r for r in ((user or {}).get("api_keys") or [])
                    if isinstance(r, dict) and r.get("key_id") == key_id), None)
        if rec is None:
            #  another person's key id is answered exactly as one that does not exist
            raise HTTPException(status_code=404, detail="No such key.")
        if not rec.get("revoked"):
            rec["revoked"] = True
            rec["revoked_at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
            users[current_user["username"]] = user
            _save_users(users)
    return {"key_id": key_id, "revoked": True, "revoked_at": rec.get("revoked_at")}


@router.get("/users")
async def list_users(_admin: dict = Depends(require_admin)):
    """List all users. Admin only."""
    from agentic_core.auth import entity_service as _es111
    from agentic_core.auth import testers as _testers  # W1673
    users = _load_users_strict()                 # W1710 - an unreadable store is said, never listed as empty
    from collections import Counter
    from agentic_core.auth import names as _names_tw
    _twins = {k for k, n in Counter(_names_tw.one_file(n) for n in users).items() if n > 1}
    return {
        "users": [
            {
                "username": u["username"],
                "role": u["role"],
                "created_at": u.get("created_at", ""),
                "api_keys_count": len(u.get("api_keys", [])),
                #  W1672 - whether the account's access was revoked, and when
                "access_revoked": access_revoked(u),
                "revoked_at": (u.get(REVOKED) or {}).get("at") if isinstance(u.get(REVOKED), dict) else None,
                #  W1673 - its tester role (one of the eleven, or none) and whether it is a synthetic AI tester's
                "tester_role": _testers.tester_role_of(u),
                "synthetic": _testers.is_synthetic(u),
                #  W1950 - review 2: a review account is said as one in the list (its kind and mode), no key on any other
                **({"review_account": f"{_review_kind_of(u)} {u.get('review_mode')}"} if _review_kind_of(u) else {}),
                #  W1706 - an account under a name no account may hold is said, and kept (no key on any other)
                **_name_held_said(u["username"], _twins),
                #  W1900 - a suspended account is said as one (no key on any other)
                **({"suspended": True, "suspended_at": u.get("suspended_at")} if is_suspended(u) else {}),
                #  G111 - a service identity is listed as one (its kind and scope), and never counted as a person
                **({"service_identity": _es111.said(u), "counted_as_person": False} if _es111.looks_like(u) else {}),
            }
            for u in users.values()
        ],
        "total": len(users),
        #  G111 (P18.5; decision 12) - the people among them: no service identity, loop principal or machine's account
        "people": sum(1 for u in users.values() if _es111.is_person(u)),
        "service_identities": sum(1 for u in users.values() if _es111.looks_like(u)),
    }


@router.post("/users/{username}/revoke")
async def revoke_account_access(username: str, admin: dict = Depends(require_admin)):
    """W1672 - REVOKE ACCESS, IN ONE STEP. Admin only. Under the store's lock the account's record is read whole,
    marked revoked, its every sign-in ended and its every API key marked revoked, and written (revoke_access): from
    that write it cannot sign in and every token and key it held is refused. The account and its records are kept.
    An administrator's access is never revoked here, and an account already revoked is said as such, nothing
    written. The answer carries no token. The same over SSH: python -m agentic_core.auth.revoke_access NAME."""
    with _users_mutation():
        users = _load_users_strict()
        acct = users.get(username)
        if not isinstance(acct, dict):
            raise HTTPException(status_code=404, detail=f"No account is named {username!r}. Nothing was changed.")
        if acct.get("role") == "admin":
            raise HTTPException(status_code=409, detail=(
                "An administrator's access is not revoked here: the Owner signs in with an administrator's account. "
                "Nothing was changed."))
        already = access_revoked(acct)
        done = None if already else revoke_access(acct, (admin or {}).get("username") or "admin")
        if done:
            _save_users(users)
    held = acct.get(REVOKED) if isinstance(acct.get(REVOKED), dict) else {}
    return {"username": username, "role": acct.get("role"), "access_revoked": True, "already_revoked": already,
            "revoked_at": held.get("at"), "revoked_by": held.get("by"),
            "sign_ins_ended": (done or {}).get("sign_ins_ended", 0), "api_keys_revoked": (done or {}).get(
                "api_keys_revoked", 0),
            "kept": ("The account is kept, and so is everything it made, under its name and, for a reviewer, marked as "
                     "a reviewer's. To remove the account itself: python -m agentic_core.auth.remove_account NAME, on "
                     "the machine."),
            **children_ended_said(users, acct)}           # W1950 - review 2: the guardian's children said


@router.get("/status")
async def auth_status():
    """Auth system status — safe to call without credentials. It says the mode and whether the sign-in parts
    are installed; it reads no account and gives no count of them (W693)."""
    return {
        "auth_enabled": auth_enabled(),
        "mode": "multi-user" if auth_enabled() else "single-user",
        "algorithm": _ALGORITHM,
        "access_token_ttl_minutes": _ACCESS_TTL,
        "crypto_deps_installed": _AUTH_DEPS_OK,
        #  W1710 (FU-1834) - whether the users store reads whole: a store that cannot be is said, never replaced
        **dict(zip(("users_store_readable", "users_store_basis"), users_store_state())),
    }


#  W1710 (FU-1897, its last leg) - A PERSON ENDS EVERY SIGN-IN THEIR ACCOUNT HOLDS. W1503 built the generation and
#  end_every_sign_in; no route ended a person's sign-ins on request. This one does, for the caller's own account only,
#  under the users store's lock with the strict read and one write: every access and refresh token the account held is
#  refused from its next request, the caller's own included. The account's API keys are not sign-ins and stay (each has
#  its own revoke). With sign-in off: 409, nothing written. Every role may (a reviewer or a reader ends their own).
SIGN_OUT_OFF = ("Sign-in is off on this platform (single-user mode), so there is no sign-in to end. Nothing was "
                "changed.")


@router.post("/sign-out-everywhere")
async def sign_out_everywhere(current_user: dict | None = Depends(get_current_user)):
    """W1710 - end every sign-in the caller's account holds; its API keys stay."""
    if not auth_enabled():
        raise HTTPException(status_code=409, detail=SIGN_OUT_OFF)
    if not isinstance(current_user, dict) or not current_user.get("username"):
        raise HTTPException(status_code=401, detail="Not authenticated", headers={"WWW-Authenticate": "Bearer"})
    with _users_mutation():
        users = _load_users_strict()
        user = users.get(current_user["username"])
        if not isinstance(user, dict) or user.get("user_id") != current_user.get("user_id"):
            raise HTTPException(status_code=401, detail="User not found.")
        ended = len(_live_chains(user, time.time()))
        end_every_sign_in(user, how="everywhere")
        kept = sum(1 for k in (user.get("api_keys") if isinstance(user.get("api_keys"), list) else [])
                   if isinstance(k, dict) and not k.get("revoked"))
        _save_users(users)
    return {"ended": ended, "api_keys_kept": kept,
            "said": (f"Every sign-in this account held is ended ({ended}): each of its tokens, this one's included, is "
                     f"refused from its next request, so sign in again. Its API keys are not sign-ins and are kept "
                     f"({kept}); revoke one with DELETE /api/v1/auth/api-key/KEY_ID."),
            "other_accounts": "No other account's sign-ins were touched."}


@router.get("/returns")
async def returns_counted(_admin: dict = Depends(require_admin), window_days: int = 30):
    """W1710 (FU-1878) - how many people came back, counted across people only, from the sign-in days (admin only)."""
    from agentic_core.auth import sign_in_days
    if not auth_enabled():
        return sign_in_days.not_measured()
    return sign_in_days.counts(window_days)
