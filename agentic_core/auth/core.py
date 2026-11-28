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
import secrets
import time
import uuid
from pathlib import Path
from agentic_core.config import data_path
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from pydantic import BaseModel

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
    if _USER_STORE.exists():
        try:
            return json.loads(_USER_STORE.read_text())
        except Exception:
            pass
    return {}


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
    return _load_users().get(username)


def _create_default_admin() -> None:
    """Ensure an admin user exists; creates one if the store is empty.

    SECURITY: there is NO hardcoded default password. If ADMIN_PASSWORD is unset the admin is
    created with a RANDOM password (flagged `password_source: "random-unset"`); admin login then
    self-heals from the ADMIN_PASSWORD env var once the operator sets it (see login())."""
    if not _AUTH_DEPS_OK:
        return  # cannot hash without passlib; admin is created once deps are present
    with _users_mutation():                      # W369
        users = _load_users()
        if users:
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
    gen = payload.get("gen")
    if not isinstance(payload.get("chain"), str) or not isinstance(gen, int) or isinstance(gen, bool) or (
            payload.get("type") == "refresh" and not isinstance(payload.get("jti"), str)):
        return BEFORE_ENDING
    held = _token_gen(user)
    if held is None or gen != held:
        return ENDED_BY_PASSWORD
    if payload["chain"] not in _live_chains(user, time.time()):
        return SIGN_IN_ENDED
    return None


def _ended(why: str) -> HTTPException:
    return HTTPException(status_code=401, detail=why, headers={"WWW-Authenticate": "Bearer"})


def end_every_sign_in(user: dict) -> None:
    """W1503 (FU-1897) - ends every sign-in the account holds, on its record, which the caller writes whole under the
    store's lock: the generation is raised, so every token issued before is refused, and every chain is dropped."""
    user[TOKEN_GEN] = (_token_gen(user) or 0) + 1
    user[REFRESH_CHAINS] = {}


def _chain_exp(now: float) -> float:
    return now + max(_REFRESH_TTL, _ACCESS_TTL) * 60


def _start_chain(user: dict) -> tuple[str, str]:
    """W1503 - a new chain on the account record (the caller holds the store's lock and writes the record): its id
    and its first refresh token's id. Chains that ran out are dropped, and past CHAINS_KEPT the chain renewed longest
    ago is ended."""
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
    return chain, jti


def _pair(user: dict, chain: str, jti: str) -> "TokenResponse":
    """W1503 - a sign-in's two tokens: each carries the account's id and generation and its chain, the refresh token
    its own id too."""
    marks = {"gen": _token_gen(user), "chain": chain}
    access = _make_token({**_claims(user, "access"), **marks}, _ACCESS_TTL)          # W1198b - each carries the id
    refresh = _make_token({**_claims(user, "refresh"), **marks, "jti": jti}, _REFRESH_TTL)
    return TokenResponse(access_token=access, refresh_token=refresh, expires_in=_ACCESS_TTL * 60)

# ── Dependency: current user ──────────────────────────────────────────────────

API_KEY_MARK = "wstn_"
API_KEY_PREFIX_LEN = 12          # what `generate_api_key` stores as `key_prefix`


def _user_for_api_key(raw_key: str) -> dict | None:
    """The user an issued key belongs to, or None. The stored prefix only FINDS candidates; the stored hash is
    what admits. Every candidate is verified, so two keys sharing a prefix cannot admit the wrong person."""
    _require_auth_deps()
    prefix = raw_key[:API_KEY_PREFIX_LEN]
    for user in _load_users().values():
        if access_revoked(user):                     # W1672 - no key of a revoked account admits, marked or not
            continue
        for rec in (user.get("api_keys") or []):
            if not isinstance(rec, dict) or rec.get("key_prefix") != prefix or rec.get("revoked"):
                continue
            try:
                if _pwd_ctx.verify(raw_key, rec.get("hashed_key") or ""):
                    return user
            except Exception:          # noqa: BLE001 - an unreadable stored hash admits nobody
                continue
    return None


READ_ONLY_ROLE = "viewer"
READING_METHODS = ("GET", "HEAD", "OPTIONS")


def _refuse_a_write_by_a_reader(user: dict, request) -> None:
    """THE READ-ONLY ROLE, AT THE FLOOR. Every route that asks who is calling passes through the caller
    dependency, so the refusal lives here and no route has to remember it. A reader may read; anything that is
    not a reading method is refused before the handler runs. It covers exactly the routes that ask - which the
    perimeter check keeps at every route that is not declared public."""
    if request is None or not isinstance(user, dict) or user.get("role") != READ_ONLY_ROLE:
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
     "a purchase, a contribution, or a metabolic cycle, which pays into the shared Capital Fund)", (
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
    )),
    ("change the platform's settings or switches", (
        ("POST", "/api/v1/organism/config/update"),
        ("POST", "/api/v1/organism/config/reset"),
        #  review 1 - implementing an approved change applies the configuration it carries: a key no live consumer
        #  reads is any account's to implement, and a LOW change is approved at its filing once the health gate can
        #  decide, so this was the same act as config/update by another door
        ("POST", "/api/v1/cca/{cca_id}/implement"),
        #  review 1 - "Owner-invoked" by its own words: it changes which models the platform routes everyone's calls to
        ("POST", "/api/v1/operations/model-health/rebaseline"),
        #  review 2 - the other half of FU-1904: model_health scores the outcome rows a caller writes, so five failed
        #  model_attempt rows put the promoted model behind the floor for everyone; no page calls it
        ("POST", "/api/v1/operations/record"),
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


def reviewer_mark(record):
    """W1672 - a record whose owner (owner_id) is a reviewer's account carries owner_role "reviewer", so it is told
    apart from a real user's. Read from the users store at the write, with sign-in on; a mark once written is kept.
    Returns the record, so a store writes reviewer_mark(record)."""
    if isinstance(record, dict) and record.get(REVIEWER_MARK) != REVIEWER_ROLE and auth_enabled():
        owner = record.get("owner_id")
        if isinstance(owner, str) and owner and is_reviewer(_load_users().get(owner)):
            record[REVIEWER_MARK] = REVIEWER_ROLE
    return record


def access_revoked(user) -> bool:
    """W1672 - whether the account's access was revoked. Any value but none is read as revoked."""
    return isinstance(user, dict) and bool(user.get(REVOKED))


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
        return None

    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated",
            headers={"WWW-Authenticate": "Bearer"},
        )

    #  AN ISSUED KEY AUTHENTICATES (the Owner's ruling for the readiness round). It has its own shape, so a
    #  signed token never reaches this branch and a key never reaches the token decoder.
    if token.startswith(API_KEY_MARK):
        user = _user_for_api_key(token)
        if not user:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="API key not recognised.",
                                headers={"WWW-Authenticate": "Bearer"})
        _refuse_a_write_by_a_reader(user, request)
        _refuse_what_a_reviewer_may_not(user, request)     # W1672
        return user

    payload = _decode_token(token)
    if payload.get("type") != "access":
        #  W1198b - a refresh token is not a bearer: it would last REFRESH_TOKEN_TTL, not ACCESS_TOKEN_TTL
        raise HTTPException(status_code=401, detail="Not an access token.", headers={"WWW-Authenticate": "Bearer"})
    _refuse_a_token_from_before_ids(payload)         # W1198b - before any account is looked up

    sub = payload.get("sub")
    if not sub:
        raise HTTPException(status_code=401, detail="Token missing subject.")

    user = _get_user(sub)
    if not user or not _same_account(payload, user):        # W1198b - only the account it was issued to
        raise HTTPException(status_code=401, detail="User not found.")
    _why1503 = _sign_in_ended(payload, user)                 # W1503 - its sign-in ended by a replay or a password change
    if _why1503:
        raise _ended(_why1503)

    _refuse_a_write_by_a_reader(user, request)
    _refuse_what_a_reviewer_may_not(user, request)         # W1672 - what no tester is given
    return user


async def require_admin(user: dict | None = Depends(get_current_user)) -> dict:
    if not auth_enabled():
        return {"username": "admin", "role": "admin"}
    if not user or user.get("role") != "admin":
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
    if user.get("role") == "admin":
        return True
    return bool(owner_id) and owner_id == user.get("username")


# ── API models ────────────────────────────────────────────────────────────────

class RegisterRequest(BaseModel):
    username: str
    password: str
    role: str = "user"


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


def _attempt_wait(key: str, limit: int) -> int:
    """Seconds until `key` may try again, or 0 when it is under its limit within the window."""
    now = time.monotonic()
    stamps = [t for t in _ATTEMPTS.get(key, []) if now - t < ATTEMPT_WINDOW_S]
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
    user = _get_user(form.username)
    # Self-heal: an admin created with a random password (ADMIN_PASSWORD was unset at bootstrap)
    # adopts the env password once the operator sets it — no hardcoded default ever exists.
    if (user and user.get("username") == "admin" and user.get("password_source") == "random-unset"):
        env_pw = os.getenv("ADMIN_PASSWORD", "")
        if env_pw:
            with _users_mutation():                      # W369
                users = _load_users()
                users["admin"]["hashed_password"] = _pwd_ctx.hash(env_pw)
                users["admin"]["password_source"] = "env"
                end_every_sign_in(users["admin"])        # W1503 - a password change ends every sign-in
                _save_users(users)
                user = users["admin"]
    if not user or not _pwd_ctx.verify(form.password, user["hashed_password"]):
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
        users = _load_users()
        held = users.get(form.username)
        if not isinstance(held, dict) or held.get("user_id") != user.get("user_id") \
                or held.get("hashed_password") != user.get("hashed_password"):
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Incorrect username or password.",
                                headers={"WWW-Authenticate": "Bearer"})
        if access_revoked(held):                      # W1672 - a revoked account is never signed in to
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=ACCESS_REVOKED)
        chain, jti = _start_chain(held)
        _save_users(users)
    return _pair(held, chain, jti)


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
        users = _load_users()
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
    return _pair(user, payload["chain"], jti)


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
def _reserved_name_refusal(username: str, *, admin_register: bool) -> str | None:
    from agentic_core.config import SINGLE_USER_LABEL, single_user_owner
    name = " ".join(str(username or "").split()).casefold()
    if name == SINGLE_USER_LABEL.casefold():
        return (f"'{SINGLE_USER_LABEL}' is the label records made while sign-in was off carry, so an account under it "
                f"would be shown every one of them: it cannot be an account's name. Nothing was created.")
    if name == SIGN_IN_OFF_ASKER:                # W1706 - at every path, the administrator's register too
        return ASKER_REFUSED
    owner = str(single_user_owner().get("owner_id") or "").casefold()
    if not admin_register and owner and name == owner:
        return ("that is the name records made while sign-in was off are owned under (this deployment's single-user "
                "owner), so an account under it would be shown every one of them. Only the Owner's own account, "
                "created by an admin, may hold it. Nothing was created.")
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


def _name_held_said(username) -> dict:
    """W1706 - the account listing's mark on an account under a name no account may hold, or nothing at all."""
    why = reserved_name_held(username)
    return {"name_reserved": NAME_HELD_SAID.format(why=why)} if why else {}


@router.post("/register")
async def register(req: RegisterRequest, _admin: dict = Depends(require_admin)):
    """Register a new user. Admin only."""
    _require_auth_deps()
    _why864 = _reserved_name_refusal(req.username, admin_register=True)
    if _why864:
        raise HTTPException(status_code=409, detail=_why864)
    with _users_mutation():                      # W369
        users = _load_users()
        if req.username in users:
            raise HTTPException(status_code=409, detail=f"Username '{req.username}' already exists.")
        users[req.username] = {
            "user_id": str(uuid.uuid4()),
            "username": req.username,
            "hashed_password": _pwd_ctx.hash(req.password),
            "role": req.role if req.role in ROLES else "user",          # W1672 - a reviewer too
            "created_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "api_keys": [],
        }
        _save_users(users)
    return {"status": "created", "username": req.username, "role": users[req.username]["role"]}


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
        raise HTTPException(status_code=409, detail=_why864)
    if req.username != req.username.strip():
        #  W1198b - filed under itself, such a name signed in as the account of the stripped name
        raise HTTPException(status_code=422, detail="A name cannot begin or end with a blank: nothing was "
                                                    "created.")
    with _users_mutation():                      # W369
        users = _load_users()
        if req.username in users:
            raise HTTPException(status_code=409, detail=f"Username '{req.username}' already exists.")
        users[req.username] = {
            "user_id": str(uuid.uuid4()),
            "username": req.username.strip(),
            "hashed_password": _pwd_ctx.hash(req.password),
            "role": "user",                     # NEVER admin via self-serve
            "created_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "api_keys": [],
        }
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
    return {
        "user_id": current_user["user_id"],
        "username": current_user["username"],
        "role": current_user["role"],
        "created_at": current_user["created_at"],
        "api_keys_count": len(current_user.get("api_keys", [])),
    }


@router.post("/api-key")
async def generate_api_key(current_user: dict | None = Depends(get_current_user)):
    """Generate a long-lived API key for the current user. Stored as a hash."""
    if not auth_enabled():
        return {"message": "Auth disabled — API keys not required in single-user mode."}

    raw_key = f"{API_KEY_MARK}{secrets.token_hex(24)}"
    with _users_mutation():                      # W369
        users = _load_users()
        user = users.get(current_user["username"])
        if not user:
            raise HTTPException(status_code=404, detail="User not found.")

        key_record = {
            "key_id": uuid.uuid4().hex[:8],
            "key_prefix": raw_key[:API_KEY_PREFIX_LEN],
            "hashed_key": _pwd_ctx.hash(raw_key),
            "created_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        }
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
        users = _load_users()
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
    users = _load_users()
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
                #  W1706 - an account under a name no account may hold is said, and kept (no key on any other)
                **_name_held_said(u["username"]),
            }
            for u in users.values()
        ],
        "total": len(users),
    }


@router.post("/users/{username}/revoke")
async def revoke_account_access(username: str, admin: dict = Depends(require_admin)):
    """W1672 - REVOKE ACCESS, IN ONE STEP. Admin only. Under the store's lock the account's record is read whole,
    marked revoked, its every sign-in ended and its every API key marked revoked, and written (revoke_access): from
    that write it cannot sign in and every token and key it held is refused. The account and its records are kept.
    An administrator's access is never revoked here, and an account already revoked is said as such, nothing
    written. The answer carries no token. The same over SSH: python -m agentic_core.auth.revoke_access NAME."""
    with _users_mutation():
        users = _load_users()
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
                     "the machine.")}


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
    }
