"""A second factor at sign-in: an authenticator app's time-based codes (W1900, P6.1 clause 1; V01).

THE RULINGS. P6.1 clause 1 (the vision items, 29 Nov 2026): an authenticator-app second factor, opt-in for learners and
required for admin and scholar accounts, with recovery codes shown once and a lock-out path; no SMS or email (an outside
service); account recovery stays P4.1's (recover_account's link never clears a factor). Question 1 of the brief: a
security control is not a hold, so this is on for every account with sign-in on, the Owner's review accounts included.

HOW IT WORKS.
  - Enrolment (POST /api/v1/auth/second-factor/enrol, signed in): a secret of SECRET_BYTES random bytes is made and
    shown once, as base32 and as an otpauth address for the app; it is kept encrypted (Fernet, with second_factor.key
    beside the JWT secret: the platform's key) and pending. POST .../confirm with a right code from the app enrols it:
    RECOVERY_CODES recovery codes are made and shown once, only a slow salted hash of each kept (review 2: RECOVERY_BITS
    random bits each, PBKDF2-HMAC-SHA256 with the enrolment's own salt); every sign-in the account held is
    ended (core.end_every_sign_in), so the next sign-in asks for a code. The confirmation's answer holds no secret, and
    no route returns the secret or a recovery code after it.
  - Sign-in (core.login): an enrolled account's right password yields no token pair. It is answered 401 with
    "second factor needed" and a step token of STEP_TOKEN_MINUTES minutes that opens only POST .../verify (it is no
    access token: core.get_current_user and the request layer refuse any token whose type is not "access"). There, a
    right code yields the pair, its tokens marked as a sign-in whose second factor was verified (claim "sf"). A wrong
    code, a code already used in its time step (the last step used is kept), and a code outside one step either side
    are refused; past SIGNIN_FAILS_PER_NAME wrong codes for a name in core.ATTEMPT_WINDOW_S the next is answered 429
    before any code is checked, as the password's count does. A recovery code works once.
  - Required (core._refuse_until_second_factor): an administrator's account, or an account on the scholar roster
    (scholar_review.ROSTER_STORE, keyed by the account's name), with no enrolled factor is answered on every request,
    by token or by API key, only by the enrolment routes, GET /api/v1/auth/me and sign-out-everywhere. An API key is
    made only in a sign-in whose second factor was verified, for every account enrolled or required (core.generate_api_key).
  - The lock-out path: the Owner's command on the machine,

        sudo docker exec -it workstation python -m agentic_core.auth.second_factor reset NAME

    read as recover_account reads (the users store read whole before agentic_core.auth.core is imported, the name
    asked again), clears the account's factor and ends every sign-in it holds. An administrator may reset a
    non-administrator's factor from the admin console (agentic_core/api/qep_admin.py, an audited act); nobody resets
    an administrator's factor over HTTP.

STORE. second_factor.json beside the users store: per account id, the encrypted secret, whether it is pending, when it
was enrolled, the enrolment's random id (an API key made under it carries it), the last time step used, the recovery
codes' salt and hashes (each with when it was used). It names no person by name. The erasure
(agentic_core/retention.py) removes the account's entry.

THE KEY (review 2). second_factor.key beside the JWT secret (the data disk, never the repository: data/ is ignored),
made once with mode 0600 (on Windows the mode is not enforced and nothing fails), read by no route and never logged.
It is made only while the store holds no sealed secret; when it is missing, unreadable or does not open a secret, every
step that needs it is refused (503, KEY_UNREAD) and the factor still guards each enrolled account: nothing falls back
to the password alone. When the key exists and the store is missing, the store is taken as lost, not as empty
(STORE_GONE): no enrolled account is read as having no factor. ROTATION: the key file holds one key per line, newest
first (cryptography's MultiFernet: the first seals, any opens); the Owner's command

        python -m agentic_core.auth.second_factor rotate-key

makes a new key, re-seals every secret with it and then drops the old ones (a crash between the steps leaves a file
that opens both), and records the act in the admin console's history.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import os
import pathlib
import secrets
import struct
import sys
import time

STORE_NAME = "second_factor.json"
KEY_NAME = "second_factor.key"
SECRET_BYTES = 20                 # 160 bits, RFC 4226's recommendation
DIGITS = 6
STEP_SECONDS = 30
WINDOW_STEPS = 1                  # one step either side of now, and no further
RECOVERY_CODES = 10
RECOVERY_BITS = 80                # review 2: each recovery code is 80 random bits (20 hex digits), not 48
RECOVERY_KDF = "pbkdf2-sha256"    # review 2: kept as a slow salted hash, never a bare SHA-256
RECOVERY_ITERATIONS = 100_000
STEP_TOKEN_MINUTES = 5
STEP_KIND = "second_factor_step"  # the step token's type: never "access", so it is no bearer anywhere
PREFIX = "/api/v1/auth/second-factor"
ISSUER = "Workstation"
#  The required factor (A3) holds for every administrator's and scholar's account. The suite's older guards sign in as
#  an administrator with no factor; integration_tests/conftest.py turns this off for them by monkeypatch only, and
#  test_w1900_ runs with it on. Nothing in the tree sets it.
REQUIRED_ENFORCED = True

SECOND_FACTOR_NEEDED = ("Second factor needed: the password is right, and this account asks for a code from its "
                        "authenticator app (or one of its recovery codes) before it is signed in. Send the code with the "
                        "step token to " + PREFIX + "/verify within " + str(STEP_TOKEN_MINUTES) + " minutes.")
CODE_REFUSED = ("That code was not accepted: it is wrong, already used, or from outside the current time. Nothing was "
                "signed in.")
STEP_REFUSED = ("This step token is not one this platform can take (expired, ended or not a step token): sign in with "
                "the password again.")
ENROL_FIRST = ("Enrol a second factor first: {why} must have one before anything else is reached. Open Settings, "
               "Security, to enrol an authenticator app; until then only enrolment, your account's own details and "
               "signing out everywhere answer.")
ALREADY_ENROLLED = ("This account already has a second factor. It is not replaced or turned off from a page: the "
                    "platform's administrator can reset it (or the Owner, on the machine), and then you enrol again.")
NOT_PENDING = "There is no enrolment waiting for a code: start one first. Nothing was changed."
OFF_SAID = ("Sign-in is off on this platform (single-user mode), so there is no sign-in for a second factor to guard. "
            "Nothing was changed.")
PASSWORD_NEEDED = ("The account's password is asked for again before a second factor is enrolled, and the one sent is not "
                   "right (or none was sent). Nothing was changed: the enrolment still waits for its code and the "
                   "password.")
STORE_UNREAD = ("The second-factor store could not be read whole, so nothing was changed and no one was signed in: it "
                "is kept as it is, for an administrator to restore on the machine.")
#  review 2 - the key and the store fail closed: neither a missing key nor a lost store turns a factor off
KEY_UNREAD = ("The second factor's key (second_factor.key, beside the JWT secret) is missing, unreadable or does not "
              "open this account's secret, so nothing was changed and no one was signed in: the factor still guards "
              "the account. The Owner restores the key on the machine; it is never made again over a store that holds "
              "secrets.")
STORE_GONE = ("The second-factor store is missing while its key is present, so it is taken as lost, not as empty: "
              "nothing was changed and no one was signed in. The Owner restores it on the machine (if it is truly "
              "lost, an empty store, {}, written there means every factor is gone and each account enrols again).")
SHOWN_ONCE = ("Shown once: these recovery codes are not shown again, by any page or route. Each works once, in place "
              "of a code from the app. Keep them somewhere safe.")
API_KEY_NEEDS_FACTOR = ("An API key is made only in a sign-in whose second factor was verified: sign in again with a "
                        "code from your authenticator app, then make the key. Nothing was made.")
KEY_BEFORE_FACTOR = ("This API key was not made under this account's second factor (it was made before the factor "
                     "was enrolled, or under one since reset), so it admits nothing while the factor guards the account. "
                     "It is kept, not removed: sign in with a code from your authenticator app and make a new key.")
REQUIRED_WHY_ADMIN = "an administrator's account"
REQUIRED_WHY_SCHOLAR = "an account on the scholar roster"


# ── where things are ─────────────────────────────────────────────────────────────────────────────────────────────
def _users_path() -> pathlib.Path:
    """The users store: core's own when core is imported, else where core will put it (the command reads it before)."""
    core = sys.modules.get("agentic_core.auth.core")
    if core is not None:
        return pathlib.Path(core._USER_STORE)
    from agentic_core.config import data_path
    return pathlib.Path(data_path("users.json"))


def store_path() -> pathlib.Path:
    return _users_path().with_name(STORE_NAME)


def key_path() -> pathlib.Path:
    from agentic_core.auth import core
    return pathlib.Path(core._SECRET_FILE).with_name(KEY_NAME)


def _now_stamp(t: float | None = None) -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() if t is None else t))


# ── the codes (RFC 4226 / RFC 6238, hmac and hashlib only) ───────────────────────────────────────────────────────
def hotp(secret: bytes, counter: int) -> str:
    mac = hmac.new(secret, struct.pack(">Q", int(counter)), hashlib.sha1).digest()
    o = mac[-1] & 0x0F
    n = (struct.unpack(">I", mac[o:o + 4])[0] & 0x7FFFFFFF) % (10 ** DIGITS)
    return f"{n:0{DIGITS}d}"


def _b32decode(text: str) -> bytes:
    s = "".join(str(text or "").split()).upper()
    return base64.b32decode(s + "=" * (-len(s) % 8))


def totp(secret_b32: str, at: float | None = None) -> str:
    """The code an authenticator app shows for this secret at this time (the tests make theirs with it)."""
    return hotp(_b32decode(secret_b32), int((time.time() if at is None else at) // STEP_SECONDS))


def _step_matched(secret: bytes, code: str, last_step: int, now: float) -> int | None:
    """The time step a code is right for, within one step either side of now and later than the last one used; or
    None. Every candidate step is compared, in constant time, whatever matched first."""
    code = "".join(str(code or "").split())
    if len(code) != DIGITS or not code.isdigit():
        code = "x" * DIGITS                       # compared all the same: the refusal takes the same work
    here = int(now // STEP_SECONDS)
    found = None
    for step in range(here - WINDOW_STEPS, here + WINDOW_STEPS + 1):
        if hmac.compare_digest(hotp(secret, step), code) and step > last_step and found is None:
            found = step
    return found


def _norm_recovery(code) -> str:
    return "".join(ch for ch in str(code or "").lower() if ch.isalnum())


def _recovery_hash(code, salt: str, iterations: int = RECOVERY_ITERATIONS) -> str:
    """review 2 - a recovery code's kept form: PBKDF2-HMAC-SHA256 with the enrolment's own salt (a leaked store gives
    no table across accounts, and each guess costs RECOVERY_ITERATIONS rounds over RECOVERY_BITS random bits)."""
    return hashlib.pbkdf2_hmac("sha256", _norm_recovery(code).encode("utf-8"), bytes.fromhex(salt),
                               int(iterations)).hex()


def _new_recovery_code() -> str:
    raw = secrets.token_hex(RECOVERY_BITS // 8)
    return "-".join(raw[i:i + 5] for i in range(0, len(raw), 5))


# ── the key and the secret's encryption ─────────────────────────────────────────────────────────────────────────
class Unread(Exception):
    """The store exists and could not be read whole (or, review 2, its key could not be used: `said` says which)."""
    said = STORE_UNREAD


class KeyUnread(Unread):
    said = KEY_UNREAD


class StoreGone(Unread):
    said = STORE_GONE


def _sealed_any(doc) -> bool:
    return any(isinstance(e, dict) and isinstance(e.get("secret"), str) for e in (doc or {}).values())


def _key_lines(p) -> list:
    """The key file's keys, newest first (one per line). Raises KeyUnread."""
    try:
        text = pathlib.Path(p).read_text(encoding="ascii")
    except (OSError, UnicodeDecodeError):
        raise KeyUnread() from None
    keys = [ln.strip().encode("ascii") for ln in text.splitlines() if ln.strip()]
    if not keys:
        raise KeyUnread()
    return keys


def _write_key(p, keys: list) -> None:
    """The key file written whole (0600 where the platform keeps modes; on Windows the mode is not enforced)."""
    p = pathlib.Path(p)
    tmp = p.with_name(p.name + ".tmp")
    try:
        tmp.unlink()
    except OSError:
        pass
    fd = os.open(str(tmp), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w", encoding="ascii") as f:
        f.write("".join(k.decode("ascii") + "\n" for k in keys))
        f.flush()
        os.fsync(f.fileno())
    os.replace(str(tmp), str(p))


def _fernet(doc: dict | None = None):
    """The key file as a MultiFernet (the first key seals, any opens). review 2: a missing key is made only for a
    store that holds no sealed secret (`doc`, read under the store's lock by the enrolment); otherwise, and when the
    file cannot be read or holds no key, KeyUnread: a lost key is never replaced silently."""
    from cryptography.fernet import Fernet, MultiFernet
    from agentic_core.config import store_lock
    p = key_path()
    if not p.exists():
        if doc is None or _sealed_any(doc):
            raise KeyUnread()
        p.parent.mkdir(parents=True, exist_ok=True)
        if not store_path().exists():          # the store first: a key never stands beside no store (STORE_GONE)
            _write_store({})
        with store_lock(p):
            if not p.exists():
                _write_key(p, [Fernet.generate_key()])
    try:
        return MultiFernet([Fernet(k) for k in _key_lines(p)])
    except (ValueError, TypeError):
        raise KeyUnread() from None


def _seal(secret: bytes, doc: dict | None = None) -> str:
    return _fernet(doc).encrypt(secret).decode("ascii")


def _open(sealed: str) -> bytes:
    from cryptography.fernet import InvalidToken
    try:
        return _fernet().decrypt(str(sealed).encode("ascii"))
    except InvalidToken:
        raise KeyUnread() from None


# ── the store ────────────────────────────────────────────────────────────────────────────────────────────────────
def read_store() -> dict:
    from agentic_core.config import StoreUnavailable, read_json_strict
    p = store_path()
    if not p.exists():
        #  review 2 - a store missing beside its key is lost, not empty: no enrolled account is read as unguarded
        try:
            gone = key_path().exists()
        except Exception:                          # noqa: BLE001 - core not importable yet: nothing to compare with
            gone = False
        if gone:
            raise StoreGone()
        return {}
    try:
        return read_json_strict(p, {}, expect=dict)
    except StoreUnavailable:
        raise Unread() from None


def _write_store(doc: dict) -> None:
    from agentic_core.config import atomic_write_json
    p = store_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    atomic_write_json(p, doc)


def _locked():
    from agentic_core.config import store_lock
    return store_lock(store_path())


def _uid(user) -> str | None:
    uid = user.get("user_id") if isinstance(user, dict) else None
    return uid if isinstance(uid, str) and uid else None


def entry_of(user, doc: dict | None = None) -> dict | None:
    """The account's enrolled factor, or None (a pending enrolment is not one). Raises Unread."""
    uid = _uid(user)
    if not uid:
        return None
    e = (read_store() if doc is None else doc).get(uid)
    return e if isinstance(e, dict) and not e.get("pending") and isinstance(e.get("secret"), str) else None


def enrolled(user) -> bool:
    return entry_of(user) is not None


def required(user) -> str | None:
    """Why this account must have a second factor (an administrator's, or one on the scholar roster), or None."""
    if not REQUIRED_ENFORCED or not isinstance(user, dict):
        return None
    if user.get("role") == "admin":
        return REQUIRED_WHY_ADMIN
    name = user.get("username")
    if isinstance(name, str) and name:
        try:
            from agentic_core.api import scholar_review
            if isinstance(scholar_review.roster().get(name), dict):
                return REQUIRED_WHY_SCHOLAR
        except Exception:                          # noqa: BLE001 - a roster not read is not read as empty: required
            return REQUIRED_WHY_SCHOLAR
    return None


def status_of(user) -> dict:
    """What the account's own Security panel says: enrolled or not, required or not, codes left (a count only)."""
    doc = read_store()
    uid = _uid(user)
    e = doc.get(uid) if uid else None
    e = e if isinstance(e, dict) else None
    on = bool(e and not e.get("pending") and isinstance(e.get("secret"), str))
    why = required(user)
    left = sum(1 for r in (e or {}).get("recovery") or [] if isinstance(r, dict) and not r.get("used_at")) if on else 0
    return {"enrolled": on, "pending": bool(e and e.get("pending")), "required": bool(why), "required_why": why,
            "enrolled_at": (e or {}).get("enrolled_at") if on else None, "recovery_codes_left": left,
            "said": ((f"A second factor guards this account's sign-in (enrolled {(e or {}).get('enrolled_at', '')[:10]}); "
                      f"{left} recovery code(s) unused. Recovery codes are never shown again.") if on else
                     (ENROL_FIRST.format(why="this account, as " + why) if why else
                      "No second factor: a sign-in asks for the password only. Enrolling one is your choice."))}


def start(user) -> dict:
    """A new pending enrolment: the secret shown once (base32 and the app's otpauth address), kept encrypted."""
    uid = _uid(user)
    secret = secrets.token_bytes(SECRET_BYTES)
    b32 = base64.b32encode(secret).decode("ascii").rstrip("=")
    with _locked():
        doc = read_store()
        if entry_of(user, doc) is not None:
            return {"refused": ALREADY_ENROLLED}
        doc[uid] = {"secret": _seal(secret, doc), "pending": True, "started_at": _now_stamp(), "last_step": -1,
                    "recovery": []}
        _write_store(doc)
    from urllib.parse import quote
    label = quote(f"{ISSUER}:{user.get('username')}")
    return {"secret": b32, "otpauth_uri": (f"otpauth://totp/{label}?secret={b32}&issuer={quote(ISSUER)}"
                                            f"&algorithm=SHA1&digits={DIGITS}&period={STEP_SECONDS}"),
            "digits": DIGITS, "period_seconds": STEP_SECONDS,
            "said": ("Shown once: add this secret to your authenticator app (scan the address or type the secret), then "
                     "send the code the app shows to confirm. It is kept encrypted and never shown again; until you "
                     "confirm, sign-in is unchanged. Once you confirm, an API key made before admits nothing while the "
                     "factor guards this account (it is kept): make a new one after signing in with a code.")}


def confirm(user, code, now: float | None = None) -> dict:
    """A right code from the app enrols the pending factor: RECOVERY_CODES codes made, shown once, kept hashed."""
    uid = _uid(user)
    with _locked():
        doc = read_store()
        e = doc.get(uid) if uid else None
        if not isinstance(e, dict) or not e.get("pending"):
            return {"refused": ALREADY_ENROLLED if entry_of(user, doc) else NOT_PENDING, "status": 409}
        step = _step_matched(_open(e["secret"]), code, int(e.get("last_step", -1)), time.time() if now is None else now)
        if step is None:
            return {"refused": CODE_REFUSED, "status": 401}
        codes = [_new_recovery_code() for _ in range(RECOVERY_CODES)]
        salt = secrets.token_hex(16)
        #  review 1 - each enrolment its own id: an API key is made under it (core.API_KEY_FACTOR) and admits the
        #  account only while it is the account's factor, so a key made before (or under a factor since reset) does not
        doc[uid] = {"secret": e["secret"], "pending": False, "enrolled_at": _now_stamp(), "last_step": step,
                    "id": secrets.token_hex(16),
                    "recovery_kdf": {"name": RECOVERY_KDF, "iterations": RECOVERY_ITERATIONS, "salt": salt},
                    "recovery": [{"hash": _recovery_hash(c, salt), "used_at": None} for c in codes]}
        _write_store(doc)
    return {"recovery_codes": codes}


def check(user, code=None, recovery_code=None, now: float | None = None) -> str | None:
    """Whether a code (or a recovery code) is right for the enrolled factor: "code" or "recovery" when it is, the step
    or the recovery code then used up, in the same write; None when it is not."""
    uid = _uid(user)
    with _locked():
        doc = read_store()
        e = entry_of(user, doc)
        if e is None:
            return None
        if recovery_code:
            kdf = e.get("recovery_kdf") if isinstance(e.get("recovery_kdf"), dict) else {}
            if kdf.get("name") != RECOVERY_KDF or not isinstance(kdf.get("salt"), str):
                return None                             # review 2 - no kept form this module reads: nothing matches
            try:
                want = _recovery_hash(recovery_code, kdf["salt"], int(kdf.get("iterations") or RECOVERY_ITERATIONS))
            except (ValueError, TypeError):
                return None
            hit = None
            for r in e.get("recovery") or []:          # every stored hash compared, in constant time
                if isinstance(r, dict) and hmac.compare_digest(str(r.get("hash", "")), want) and not r.get("used_at"):
                    hit = hit or r
            if hit is None:
                return None
            hit["used_at"] = _now_stamp()
            doc[uid] = e
            _write_store(doc)
            return "recovery"
        step = _step_matched(_open(e["secret"]), code, int(e.get("last_step", -1)), time.time() if now is None else now)
        if step is None:
            return None
        e["last_step"] = step
        doc[uid] = e
        _write_store(doc)
        return "code"


def clear(user_id) -> bool:
    """The account's factor taken off (the reset): True when there was one or a pending one."""
    if not isinstance(user_id, str) or not user_id:
        return False
    with _locked():
        doc = read_store()
        if user_id not in doc:
            return False
        del doc[user_id]
        _write_store(doc)
        return True


def erase(user_id) -> int:
    """agentic_core.retention.erase: the account's entry removed (1), or 0 when it held none."""
    if not store_path().exists():
        return 0
    return 1 if clear(user_id) else 0


# ── the step token ───────────────────────────────────────────────────────────────────────────────────────────────
def step_token(user: dict) -> str:
    from agentic_core.auth import core
    return core._make_token({"sub": user["username"], "uid": user.get("user_id"), "type": STEP_KIND,
                             "gen": core._token_gen(user), "jti": secrets.token_urlsafe(12)}, STEP_TOKEN_MINUTES)


def needed_answer(user: dict):
    """What core.login answers an enrolled account's right password with: 401, no pair, a step token."""
    from fastapi.responses import JSONResponse
    return JSONResponse(status_code=401, headers={"WWW-Authenticate": "Bearer"}, content={
        "detail": SECOND_FACTOR_NEEDED, "second_factor_needed": True, "step_token": step_token(user),
        "step_token_minutes": STEP_TOKEN_MINUTES})


from pydantic import BaseModel  # noqa: E402 - the routes' bodies (module level, so their annotations resolve)
#  Integration of W1900 (5 Dec 2026): Request at module level too. With `from __future__ import annotations` FastAPI
#  resolves a route's annotations from this module's globals; imported inside build_router only, `request: Request`
#  stayed a forward reference, so /confirm and /verify took `request` as an unresolved query parameter (None): every
#  caller's wrong codes counted under one address, "unknown", and app.openapi() failed (test_w613_, test_w1757_).
from fastapi import Request  # noqa: E402


class CodeRequest(BaseModel):
    code: str


class ConfirmRequest(BaseModel):
    code: str
    password: str = ""


class VerifyRequest(BaseModel):
    step_token: str
    code: str = ""
    recovery_code: str = ""


# ── the routes (built on first mount, so this module imports without agentic_core.auth.core: the reset command reads
#    the users store before core is imported) ──────────────────────────────────────────────────────────────────────
def build_router():
    from fastapi import APIRouter, Depends, HTTPException
    from agentic_core.auth import core

    router = APIRouter(prefix=PREFIX, tags=["auth"])

    def _off():
        if not core.auth_enabled():
            raise HTTPException(status_code=409, detail=OFF_SAID)

    def _me(current_user):
        if not isinstance(current_user, dict) or not current_user.get("username"):
            raise HTTPException(status_code=401, detail="Not authenticated", headers={"WWW-Authenticate": "Bearer"})
        return current_user

    @router.get("/status")
    async def second_factor_status(current_user: dict | None = Depends(core.get_current_user)):
        """The caller's own second factor: enrolled or not, required or not, recovery codes left (a count only)."""
        if not core.auth_enabled():
            return {"auth_enabled": False, "enrolled": False, "required": False, "said": OFF_SAID}
        if not isinstance(current_user, dict):
            raise HTTPException(status_code=401, detail="Not authenticated")
        try:
            return {"auth_enabled": True, **status_of(_me(current_user))}
        except Unread as exc:
            raise HTTPException(status_code=503, detail=exc.said) from None

    @router.post("/enrol")
    async def second_factor_enrol(current_user: dict | None = Depends(core.get_current_user)):
        """Start an enrolment: the secret is shown here once, for the authenticator app."""
        _off()
        if not isinstance(current_user, dict):
            raise HTTPException(status_code=401, detail="Not authenticated")
        try:
            out = start(_me(current_user))
        except Unread as exc:
            raise HTTPException(status_code=503, detail=exc.said) from None
        if out.get("refused"):
            raise HTTPException(status_code=409, detail=out["refused"])
        return out

    @router.post("/confirm")
    async def second_factor_confirm(req: ConfirmRequest, request: Request = None,
                                    current_user: dict | None = Depends(core.get_current_user)):
        """A right code and the account's password enrol the factor: recovery codes shown once, every sign-in ended.
        No secret in the answer."""
        _off()
        if not isinstance(current_user, dict):
            raise HTTPException(status_code=401, detail="Not authenticated")
        me = _me(current_user)
        #  review 1 - THE PASSWORD ASKED AGAIN. Enrolling ends every sign-in and puts a code in front of the next one, so
        #  a session alone (a copied token, an unlocked screen) must not enrol a factor of its holder's choosing and
        #  lock the person out (an administrator's way back is only the machine). Wrong passwords count against the
        #  sign-in's own limits, under its own keys, so this is no way round them.
        name_key = "signin:name:" + " ".join(str(me["username"]).split()).casefold()
        addr_key = "signin:addr:" + core._attempt_address(request)
        wait = (core._attempt_wait(name_key, core.SIGNIN_FAILS_PER_NAME)
                or core._attempt_wait(addr_key, core.SIGNIN_FAILS_PER_ADDRESS))
        if wait:
            raise core._too_many("failed sign-ins for this name or from this address", wait)
        acct_now = core._get_user_strict(me["username"])
        held_hash = acct_now.get("hashed_password") if isinstance(acct_now, dict) and \
            acct_now.get("user_id") == me.get("user_id") else None
        if not core._pwd_ctx.verify(req.password or "", held_hash if isinstance(held_hash, str) else None):
            core._attempt_count(name_key)
            core._attempt_count(addr_key)
            raise HTTPException(status_code=401, detail=PASSWORD_NEEDED)
        try:
            out = confirm(me, req.code)
        except Unread as exc:
            raise HTTPException(status_code=503, detail=exc.said) from None
        if out.get("refused"):
            raise HTTPException(status_code=out.get("status", 409), detail=out["refused"])
        with core._users_mutation():
            users = core._load_users_strict()
            acct = users.get(me["username"])
            if isinstance(acct, dict) and acct.get("user_id") == me.get("user_id"):
                core.end_every_sign_in(acct, how=core.ENDED_BY_ENROLMENT)   # W1957b - the old sign-in says why
                core._save_users(users)
        return {"enrolled": True, "recovery_codes": out["recovery_codes"], "shown_once": SHOWN_ONCE,
                "said": ("A second factor now guards this account. Every sign-in it held is ended, this one's included: "
                         "sign in again, with the password and then a code from the app. An API key made before admits "
                         "nothing now (it is kept): make a new one once signed in with a code.")}

    @router.post("/verify")
    async def second_factor_verify(req: VerifyRequest, request: Request = None):
        """The sign-in's second step: the step token and a right code (or an unused recovery code) yield the pair."""
        core._require_auth_deps()
        _off()
        payload = core._decode_token(req.step_token) if req.step_token else {}
        if payload.get("type") != STEP_KIND or not isinstance(payload.get("sub"), str):
            raise HTTPException(status_code=401, detail=STEP_REFUSED, headers={"WWW-Authenticate": "Bearer"})
        name = payload["sub"]
        name_key = "second_factor:name:" + " ".join(name.split()).casefold()
        addr_key = "second_factor:addr:" + core._attempt_address(request)
        wait = (core._attempt_wait(name_key, core.SIGNIN_FAILS_PER_NAME)
                or core._attempt_wait(addr_key, core.SIGNIN_FAILS_PER_ADDRESS))
        if wait:
            raise core._too_many("wrong second-factor codes for this name or from this address", wait)
        user = core._get_user_strict(name)
        if (not isinstance(user, dict) or not core._same_account(payload, user)
                or payload.get("gen") != core._token_gen(user)):
            raise HTTPException(status_code=401, detail=STEP_REFUSED, headers={"WWW-Authenticate": "Bearer"})
        try:
            how = check(user, code=req.code, recovery_code=req.recovery_code or None)
        except Unread as exc:
            raise HTTPException(status_code=503, detail=exc.said) from None
        if how is None:
            core._attempt_count(name_key)
            core._attempt_count(addr_key)
            raise HTTPException(status_code=401, detail=CODE_REFUSED, headers={"WWW-Authenticate": "Bearer"})
        core._ATTEMPTS.pop(name_key, None)
        with core._users_mutation():
            users = core._load_users_strict()
            held = users.get(name)
            if not isinstance(held, dict) or held.get("user_id") != user.get("user_id") \
                    or core._token_gen(held) != payload.get("gen"):
                raise HTTPException(status_code=401, detail=STEP_REFUSED, headers={"WWW-Authenticate": "Bearer"})
            why = core.sign_in_refusal(held, users.get)
            if why:
                raise HTTPException(status_code=403, detail=why)
            chain, jti = core._start_chain(held)
            core._save_users(users)
        core._sign_in_day(held)
        return core._pair(held, chain, jti, second_factor=True)

    return router


# ── the Owner's command on the machine ───────────────────────────────────────────────────────────────────────────
def _refuse(why: str) -> int:
    print(f"refused: {why}, so nothing was changed", file=sys.stderr)
    return 1


def _readable(store, username: str):
    """The users store read whole and the account in it, or None and why not."""
    from agentic_core.config import StoreUnavailable, read_json_strict
    try:
        users = read_json_strict(store, None, dict)
    except StoreUnavailable as exc:
        return None, None, f"the users store could not be read whole ({exc.problem})"
    if users is None:
        return None, None, "there is no users store on this data disk"
    acct = users.get(username)
    if not isinstance(acct, dict):
        return None, None, "no account is named that"
    return users, acct, None


def reset(username: str, shown=None, by: str = "the Owner, on the machine"):
    """Under the users store's lock: the account's factor cleared and every sign-in it holds ended. Returns (the
    account, whether a factor was held, None) or (None, None, why), nothing written then."""
    from fastapi import HTTPException
    from agentic_core.auth import core
    try:
        with core._users_mutation():
            users, acct, why = _readable(core._USER_STORE, username)
            if why:
                return None, None, why
            if shown is not None and acct.get("user_id") != shown.get("user_id"):
                return None, None, "a different account now holds the name: run the command again"
            try:
                had = clear(acct.get("user_id"))
            except Unread:
                return None, None, "the second-factor store could not be read whole (or is missing beside its key)"
            core.end_every_sign_in(acct, how=core.ENDED_BY_FACTOR_RESET)   # W1957b review 1 - says why
            core._save_users(users)
    except HTTPException as exc:
        return None, None, f"the users store stayed locked by another writer ({exc.detail})"
    except OSError as exc:
        return None, None, f"a store could not be written ({exc.__class__.__name__})"
    return acct, had, _noted(by, username, "second factor reset", {"enrolled": had}, {"enrolled": False})


def _noted(by, on, act, before, after) -> None:
    """The act's line in the admin console's history; when it cannot be written the act stands and the command says
    so (review 2: never silently missing from the history)."""
    try:
        from agentic_core.api import qep_admin
        qep_admin.record(by, on, act, before, after)
    except Exception:                              # noqa: BLE001 - the act stands; the history's state is its own
        print("note: the admin actions history could not be written, so this act is not in it: add it by hand on "
              "the machine (when, who, on whom, what)", file=sys.stderr)
    return None


def rotate_key(by: str = "the Owner, on the machine"):
    """review 2 - THE KEY ROTATED: a new key made, every sealed secret re-sealed with it, then the old keys dropped.
    Under the store's lock; nothing is written when any secret does not open. Returns (secrets re-sealed, None) or
    (None, why)."""
    from cryptography.fernet import Fernet, InvalidToken, MultiFernet
    p = key_path()
    with _locked():
        try:
            doc = read_store()
            old = _key_lines(p)
        except Unread as exc:
            return None, exc.said
        new = Fernet.generate_key()
        both = MultiFernet([Fernet(k) for k in [new] + old])
        out, n = {}, 0
        for uid, e in doc.items():
            if isinstance(e, dict) and isinstance(e.get("secret"), str):
                try:
                    e = {**e, "secret": both.rotate(e["secret"].encode("ascii")).decode("ascii")}
                except (InvalidToken, ValueError):
                    return None, "a secret in the store does not open with the key file's keys"
                n += 1
            out[uid] = e
        _write_key(p, [new] + old)                 # both first: a crash here leaves a file that opens either
        _write_store(out)
        _write_key(p, [new])
    _noted(by, "the platform", "second factor key rotated", {"secrets": n}, {"secrets": n})
    return n, None


def main(argv=None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if len(args) == 3 and args[1] == "--":
        args = [args[0], args[2]]
    if args == ["rotate-key"]:
        try:
            typed = input("Type rotate-key again to make a new second-factor key and re-seal every secret with it: ")
        except (EOFError, KeyboardInterrupt):
            return _refuse("rotate-key was not typed again")
        if typed != "rotate-key":
            return _refuse("rotate-key was not typed again")
        n, why = rotate_key()
        if why:
            return _refuse(why)
        print(f"The second factor's key is rotated: {n} secret(s) re-sealed with the new key, the old key dropped. The "
              f"act is in the admin console's history.")
        return 0
    if len(args) != 2 or args[0] != "reset" or not args[1].strip() or args[1].startswith("-"):
        print("usage: python -m agentic_core.auth.second_factor reset [--] USERNAME (its second factor cleared and every "
              "sign-in ended; its name is asked for again before anything is changed), or rotate-key (a new key, "
              "every secret re-sealed with it)", file=sys.stderr)
        return 2
    username = args[1]
    #  the store, read strictly, before core is imported (recover_account's reading)
    _users, acct, why = _readable(_users_path(), username)
    if why:
        return _refuse(why)
    try:
        typed = input(f"{username}: role {acct.get('role', '-')}, made {acct.get('created_at', '-')}. Type its name "
                      "again to clear its second factor and end every sign-in it holds: ")
    except (EOFError, KeyboardInterrupt):
        return _refuse("the name was not typed again")
    if typed != username:
        return _refuse("the name typed again is not the account's")
    acct, had, why = reset(username, shown=acct)
    if why:
        return _refuse(why)
    print(f"{username}'s second factor is cleared ({'it had one' if had else 'it had none'}) and every sign-in it held "
          f"is ended. At its next sign-in the password alone signs in; "
          f"{'it must enrol again before anything else answers' if required(acct) else 'enrolling again is its choice'}. "
          f"The act is in the admin console's history.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
