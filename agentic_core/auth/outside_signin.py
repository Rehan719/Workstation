"""SIGN-IN WITH AN OUTSIDE IDENTITY PROVIDER, HELD (G46: P6.1 clause 2, W1900's unbuilt half; hold H10; FU-2821).

P6.1 CLAUSE 2, as written: "sign-in with an outside identity provider behind a new switch off by default, adults only,
the provider receiving sign-in alone (H10: built, held from the public, never opened by a review account, shown in a
test process with a stand-in provider)". Account recovery stays P4.1's: nothing here recovers, resets or makes an
account.

1. HELD TWICE. Every route answers 423 (HELD, saying what opens it) unless the switch SWITCH is "true" (never set in the
   tree; off by default, DEPLOYMENT.md) AND a provider is configured (the OIDC_ settings below) AND the Owner's dated
   release of H10 is in its register row (holds.released). H10 never opens for a review account (holds.NEVER_OPENS):
   sign-in happens before an account is known. The tests show it in their own process with a stand-in provider.
2. THE PROVIDER RECEIVES SIGN-IN ALONE. The authorisation request carries the client id, the redirect address, the
   scope "openid" and nothing else of ours but a fresh state, nonce and PKCE challenge; the token request carries the
   code, the redirect address, the client's own id and secret and the PKCE verifier. No learner record, name, address,
   account id or any other field is ever sent (the outbound census of test_g46_). One sender (Sender) makes the one
   outbound call, over https only, following no redirect, at most TOKEN_CAP bytes and TOKEN_SECONDS seconds; the
   loopback is allowed only through the tests' constructor parameter (loopback_for_tests), never by a setting.
3. THE DEFENCES. A state is single-use, kept hashed, and lasts STATE_SECONDS: an unknown, used or expired state is
   refused before any call is made (state replay). The id token is verified with the provider's public key file (no
   key is fetched), algorithm RS256 only, its issuer, audience (and authorised party), expiry and issue time checked;
   its nonce must be the state's own and is kept used until the token expires (nonce replay). The return address is a
   path on this site only (an open redirect is refused at the start). An account is found by the provider's issuer and
   subject ALONE, through a link the signed-in account made itself: an email claim is never read, so no account is
   linked or signed in to by an email address (linking by email alone is refused by construction).
4. ADULTS ONLY. A child's account (and a made-up child's review account), a reviewer's, a tester's, a revoked or
   suspended account and an administrator's are never linked or signed in to here; an account whose second factor is
   enrolled is answered with the second factor's own step (second_factor.needed_answer), as a password is.
5. ONE STORE: STORE under the data root (states, used nonces, links), read whole and written whole by replace under its
   lock (W1517). Its retention entry is in docs/RETENTION_REGISTER.json; the erasure takes the person's links out.
"""
from __future__ import annotations

import base64
import hashlib
import os
import re
import secrets
import time
import urllib.parse
from dataclasses import dataclass
from typing import Any, Dict, Optional

import httpx
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field

from agentic_core.auth.core import get_current_user

SWITCH = "OUTSIDE_SIGNIN_ENABLED"
HOLD_ID = "H10"
STORE = "outside_signin.json"
PARTS = ("states", "nonces", "links")
SETTINGS = ("OIDC_ISSUER", "OIDC_CLIENT_ID", "OIDC_CLIENT_SECRET", "OIDC_AUTHORIZE_URL", "OIDC_TOKEN_URL",
            "OIDC_REDIRECT_URI", "OIDC_PROVIDER_KEY_FILE")
STATE_SECONDS = 600
TOKEN_SECONDS = 10
TOKEN_CAP = 64 * 1024
LOOPBACK = ("127.0.0.1", "::1")
#  the ONLY fields the provider is ever sent, by request (test_g46_'s outbound census reads these)
AUTHORIZE_FIELDS = ("response_type", "client_id", "redirect_uri", "scope", "state", "nonce", "code_challenge",
                    "code_challenge_method")
TOKEN_FIELDS = ("grant_type", "code", "redirect_uri", "client_id", "client_secret", "code_verifier")
RETURN_TO = re.compile(r"^/(?![/\\])[A-Za-z0-9._~/-]{0,200}$")

HELD = ("Held: sign-in with an outside identity provider is built and held (hold H10) from the public and from every "
        "review account. It opens only when its switch (OUTSIDE_SIGNIN_ENABLED, off), a configured provider and the "
        "solicitor's reading all stand and the Owner records its dated release. Sign in with your name and password. "
        "Nothing was sent anywhere.")
BAD_RETURN = "The return address must be a path on this site; nothing was started."
BAD_STATE = ("This sign-in's state is unknown, used already or expired, so it is refused and nothing was sent to the "
             "provider. Start again.")
BAD_TOKEN = "The provider's answer could not be verified, so no one is signed in. Nothing was kept."
REPLAYED = "This sign-in's nonce was used already, so it is refused as a replay. No one is signed in."
NOT_LINKED = ("No account here is linked to this outside sign-in. An account is linked only by its own holder, signed "
              "in, from their settings; never by an email address. No one is signed in.")
NOT_ADULT = ("Outside sign-in is for adults' own accounts only: a child's, a reviewer's, a tester's or an "
             "administrator's account is never linked or signed in to here. Nothing was changed.")
TAKEN = "That outside sign-in is linked to another account already; nothing was changed."
ONE_LINK = "This account is linked to an outside sign-in of that provider already; nothing was changed."
UNREACHED = "The provider could not be reached or answered unlike a provider; no one is signed in."
LINK_SAME = ("A link is finished only by the signed-in account that started it; nothing was sent to the provider and "
             "nothing was linked.")
CLOSED = ("This account cannot be signed in to (its access was revoked, it is suspended or it is not an adult's); "
          "nothing was changed.")


class Refusal(Exception):
    def __init__(self, status: int, detail: str):
        super().__init__(detail)
        self.status, self.detail = status, detail


# ── the provider and the switch ───────────────────────────────────────────────────────────────────────────────────
@dataclass(frozen=True)
class Provider:
    issuer: str
    client_id: str
    client_secret: str
    authorize_url: str
    token_url: str
    redirect_uri: str
    key_pem: str


def switch_on() -> bool:
    return os.getenv(SWITCH, "false").strip().lower() == "true"


def provider() -> Optional[Provider]:
    """The provider the OIDC_ settings configure, or None when any is missing or its key file cannot be read."""
    vals = {k: os.getenv(k, "").strip() for k in SETTINGS}
    if not all(vals.values()):
        return None
    try:
        with open(vals["OIDC_PROVIDER_KEY_FILE"], "r", encoding="utf-8") as fh:
            pem = fh.read()
    except OSError:
        return None
    return Provider(vals["OIDC_ISSUER"], vals["OIDC_CLIENT_ID"], vals["OIDC_CLIENT_SECRET"],
                    vals["OIDC_AUTHORIZE_URL"], vals["OIDC_TOKEN_URL"], vals["OIDC_REDIRECT_URI"], pem)


def _released() -> bool:
    from agentic_core import holds
    try:
        return holds.released(HOLD_ID)
    except Exception:                       # noqa: BLE001 - a register not read whole releases nothing
        return False


def opens(user=None) -> bool:
    """Open only with the switch on, a provider configured and the Owner's dated release of H10. holds.is_open is
    asked too, for the hold-site census: it is False for H10 for everyone, a review account included."""
    from agentic_core import holds
    return bool(switch_on() and provider() is not None and (holds.is_open("H10", user) or _released()))


def state_said() -> Dict[str, Any]:
    from agentic_core import holds
    try:
        row = holds.row(HOLD_ID)
    except Exception:                       # noqa: BLE001
        row = {}
    return {"held": not opens(None), "hold": HOLD_ID, "switch": SWITCH, "switch_on": switch_on(),
            "provider_configured": provider() is not None, "opens_when": row.get("opens_to_the_public_when"),
            "opens_for_review_accounts": False, "said": HELD if not opens(None) else "Outside sign-in is open."}


def _gate() -> Provider:
    if not opens(None):
        raise Refusal(423, HELD)
    p = provider()
    assert p is not None
    return p


# ── the one sender ────────────────────────────────────────────────────────────────────────────────────────────────
class Sender:
    """The one outbound call: the token request to the provider's token address. transport: a test's httpx transport.
    loopback_for_tests: the ONLY way a loopback address is allowed, and only the tests pass it."""

    def __init__(self, transport: Optional[httpx.BaseTransport] = None, *, loopback_for_tests: bool = False):
        self._transport = transport
        self._loopback = loopback_for_tests is True

    def token(self, p: Provider, form: Dict[str, str]) -> Dict[str, Any]:
        if set(form) != set(TOKEN_FIELDS):
            raise Refusal(500, "refused: the provider is sent the token request's own fields only")
        u = urllib.parse.urlsplit(p.token_url)
        host = (u.hostname or "").strip("[]")
        if host in LOOPBACK or host == "localhost":
            if not self._loopback:
                raise Refusal(502, UNREACHED)
        elif u.scheme != "https":
            raise Refusal(502, UNREACHED)
        try:
            with httpx.Client(transport=self._transport, follow_redirects=False, trust_env=False, verify=True,
                              timeout=httpx.Timeout(TOKEN_SECONDS)) as client:
                with client.stream("POST", p.token_url, data=form,
                                   headers={"Accept": "application/json"}) as resp:
                    if resp.status_code != 200:
                        raise Refusal(502, UNREACHED)
                    got = bytearray()
                    for chunk in resp.iter_bytes():
                        got += chunk
                        if len(got) > TOKEN_CAP:
                            raise Refusal(502, UNREACHED)
        except httpx.HTTPError:
            raise Refusal(502, UNREACHED) from None
        import json as _json
        try:
            out = _json.loads(bytes(got).decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            raise Refusal(502, UNREACHED) from None
        if not isinstance(out, dict) or not isinstance(out.get("id_token"), str):
            raise Refusal(502, UNREACHED)
        return out


def sender() -> Sender:
    return Sender()


# ── the store ─────────────────────────────────────────────────────────────────────────────────────────────────────
def _path():
    from agentic_core.config import data_path
    return data_path(STORE)


def _empty() -> Dict[str, Any]:
    return {k: [] for k in PARTS}


def _read() -> Dict[str, Any]:
    from agentic_core.config import StoreUnavailable, read_json_strict
    try:
        d = read_json_strict(_path(), _empty, expect=dict)
    except StoreUnavailable:
        raise Refusal(503, "the outside sign-in store could not be read whole; nothing was done") from None
    if set(d) != set(PARTS) or not all(isinstance(d[k], list) and all(isinstance(x, dict) for x in d[k])
                                       for k in PARTS):
        raise Refusal(503, "the outside sign-in store could not be read whole; nothing was done")
    return d


def _change(fn):
    from agentic_core.config import atomic_write_json, store_lock
    p = _path()
    p.parent.mkdir(parents=True, exist_ok=True)
    with store_lock(p):
        d = _read()
        now = time.time()
        d["states"] = [s for s in d["states"] if float(s.get("expires") or 0) > now]
        d["nonces"] = [s for s in d["nonces"] if float(s.get("expires") or 0) > now]
        out = fn(d)
        atomic_write_json(p, d)
    return out


def _h(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


# ── the adult account ─────────────────────────────────────────────────────────────────────────────────────────────
def _adult_refusal(acct) -> Optional[str]:
    from agentic_core.auth import core as _core
    from agentic_core.auth import testers as _testers
    if not isinstance(acct, dict) or not acct.get("user_id"):
        return NOT_ADULT
    if (_core.is_child_account(acct) or _core.is_reviewer(acct) or acct.get("role") == "admin"
            or _testers.is_synthetic(acct) or _testers.tester_role_of(acct)
            or acct.get(_testers.TESTER_ROLE_FIELD) is not None or _core.review_account_kind(acct) == "child"):
        return NOT_ADULT
    if _core.access_revoked(acct) or _core.is_suspended(acct) or _core.guardian_refusal(acct, _core._get_user):
        return CLOSED
    return None


# ── 1. the start: a state, a nonce and a PKCE challenge, kept; the provider's address ─────────────────────────────
def start(return_to: Optional[str], purpose: str = "sign-in", user: Optional[dict] = None) -> Dict[str, Any]:
    p = _gate()
    back = return_to or "/"
    if not RETURN_TO.fullmatch(back) or ".." in back:
        raise Refusal(422, BAD_RETURN)
    who: Dict[str, Any] = {}
    if purpose == "link":
        why = _adult_refusal(user)
        if why:
            raise Refusal(403, why)
        who = {"account": user["username"], "account_id": user["user_id"]}
    state, nonce, verifier, bind = (secrets.token_urlsafe(32) for _ in range(4))
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")

    def run(d):
        d["states"].append({"state": _h(state), "bind": _h(bind), "nonce": nonce, "verifier": verifier,
                            "purpose": purpose, "return_to": back, "expires": time.time() + STATE_SECONDS, **who})
    _change(run)
    q = {"response_type": "code", "client_id": p.client_id, "redirect_uri": p.redirect_uri, "scope": "openid",
         "state": state, "nonce": nonce, "code_challenge": challenge, "code_challenge_method": "S256"}
    assert tuple(q) == AUTHORIZE_FIELDS
    return {"authorize_url": p.authorize_url + ("&" if "?" in p.authorize_url else "?") + urllib.parse.urlencode(q),
            "expires_in": STATE_SECONDS, "purpose": purpose}, bind


# ── 2. the callback: the state used once, the code exchanged, the id token verified, the nonce used once ─────────
def _take_state(state: str) -> Dict[str, Any]:
    def run(d):
        k = _h(str(state or ""))
        s = next((x for x in d["states"] if x.get("state") == k), None)
        if s is None:
            raise Refusal(400, BAD_STATE)
        d["states"].remove(s)                   # single use: taken before anything is sent
        return s
    return _change(run)


def verify_id_token(p: Provider, token: str, nonce: str) -> Dict[str, Any]:
    from jose import jwt as _jwt
    try:
        header = _jwt.get_unverified_header(token)
        if header.get("alg") != "RS256":
            raise Refusal(401, BAD_TOKEN)
        claims = _jwt.decode(token, p.key_pem, algorithms=["RS256"], audience=p.client_id, issuer=p.issuer,
                             options={"verify_at_hash": False, "require_exp": True, "require_iat": True,
                                      "require_aud": True, "require_iss": True, "require_sub": True})
    except Refusal:
        raise
    except Exception:                       # noqa: BLE001 - any failure to verify signs no one in
        raise Refusal(401, BAD_TOKEN) from None
    now = time.time()
    if not isinstance(claims.get("iat"), (int, float)) or claims["iat"] > now + 60 or claims["exp"] - claims["iat"] > 3600:
        raise Refusal(401, BAD_TOKEN)
    if "azp" in claims and claims["azp"] != p.client_id:
        raise Refusal(401, BAD_TOKEN)
    #  review 1 - a token for several audiences must name this client its authorised party (OIDC Core 3.1.3.7, as the
    #  launch does): a token the provider issued to another client that merely lists this one is refused
    aud = claims.get("aud")
    if isinstance(aud, list) and len(aud) > 1 and claims.get("azp") != p.client_id:
        raise Refusal(401, BAD_TOKEN)
    sub = claims.get("sub")
    if not isinstance(sub, str) or not 0 < len(sub) <= 255 or not isinstance(claims.get("nonce"), str) \
            or not secrets.compare_digest(claims["nonce"], nonce):
        raise Refusal(401, BAD_TOKEN)
    return claims


def _use_nonce(nonce: str, until: float) -> None:
    def run(d):
        k = _h(nonce)
        if any(x.get("nonce") == k for x in d["nonces"]):
            raise Refusal(409, REPLAYED)
        d["nonces"].append({"nonce": k, "expires": max(until, time.time() + STATE_SECONDS)})
    _change(run)


def callback(code: str, state: str, bind: Optional[str] = None, user: Optional[dict] = None,
             send: Optional[Sender] = None) -> Any:
    p = _gate()
    s = _take_state(state)
    if float(s.get("expires") or 0) <= time.time():
        raise Refusal(400, BAD_STATE)
    #  the state is bound to the browser that started it (a cookie of its own, kept hashed): a state carried to another
    #  browser (a forged sign-in or link) is refused before anything is sent to the provider
    if not isinstance(bind, str) or not secrets.compare_digest(_h(bind), str(s.get("bind") or "")):
        raise Refusal(400, BAD_STATE)
    if s.get("purpose") == "link" and not (isinstance(user, dict) and user.get("username") == s.get("account")
                                           and str(user.get("user_id")) == str(s.get("account_id"))):
        raise Refusal(403, LINK_SAME)
    if not isinstance(code, str) or not 0 < len(code) <= 2048:
        raise Refusal(400, BAD_TOKEN)
    form = {"grant_type": "authorization_code", "code": code, "redirect_uri": p.redirect_uri,
            "client_id": p.client_id, "client_secret": p.client_secret, "code_verifier": s["verifier"]}
    out = (send or sender()).token(p, form)
    claims = verify_id_token(p, out["id_token"], s["nonce"])
    _use_nonce(claims["nonce"], float(claims["exp"]))
    who = (p.issuer, claims["sub"])
    if s.get("purpose") == "link":
        return _link(s, who)
    return _sign_in(who, s.get("return_to") or "/")


def _link(s: Dict[str, Any], who) -> Dict[str, Any]:
    from agentic_core.auth import core as _core
    acct = _core._load_users_strict().get(str(s.get("account") or ""))
    if not isinstance(acct, dict) or str(acct.get("user_id")) != str(s.get("account_id")):
        raise Refusal(403, CLOSED)
    why = _adult_refusal(acct)
    if why:
        raise Refusal(403, why)

    def run(d):
        if any(x.get("issuer") == who[0] and x.get("subject") == _h(who[1]) for x in d["links"]):
            raise Refusal(409, TAKEN)
        if any(x.get("issuer") == who[0] and x.get("account_id") == acct["user_id"] for x in d["links"]):
            raise Refusal(409, ONE_LINK)
        d["links"].append({"issuer": who[0], "subject": _h(who[1]), "account": acct["username"],
                           "account_id": acct["user_id"], "linked_on": time.strftime("%Y-%m-%d", time.gmtime())})
    _change(run)
    return {"linked": True, "return_to": s.get("return_to") or "/",
            "said": "Your account is linked to this outside sign-in. Only you made this link; no email was read."}


def _sign_in(who, return_to: str) -> Any:
    from agentic_core.auth import core as _core
    from agentic_core.auth import second_factor as _sf
    link = next((x for x in _read()["links"] if x.get("issuer") == who[0] and x.get("subject") == _h(who[1])), None)
    if link is None:
        raise Refusal(404, NOT_LINKED)
    with _core._users_mutation():
        users = _core._load_users_strict()
        held = users.get(str(link.get("account") or ""))
        if not isinstance(held, dict) or str(held.get("user_id")) != str(link.get("account_id")):
            raise Refusal(404, NOT_LINKED)
        why = _adult_refusal(held)
        if why:
            raise Refusal(403, why)
        try:
            if _sf.enrolled(held):
                return _sf.needed_answer(held)
        except _sf.Unread as exc:
            raise Refusal(503, exc.said) from None
        chain, jti = _core._start_chain(held)
        _core._save_users(users)
    _core._sign_in_day(held)
    pair = _core._pair(held, chain, jti)
    return {**pair.model_dump(), "return_to": return_to, "signed_in_by": "outside sign-in (hold H10)"}


def unlink(user: dict) -> Dict[str, Any]:
    def run(d):
        before = len(d["links"])
        d["links"] = [x for x in d["links"] if not (x.get("account") == user.get("username")
                                                    and str(x.get("account_id")) == str(user.get("user_id")))]
        return before - len(d["links"])
    return {"unlinked": _change(run)}


def erase_hook(name, acct) -> int:
    """The erasure hook table's row (agentic_core/auth/erase_person.py HOOKS): erase_person by the account's name."""
    return erase_person(str(name or ""))


def erase_person(name: str) -> int:
    """The person's links and pending link states taken out (agentic_core/retention.py)."""
    if not _path().exists():
        return 0

    def run(d):
        n = 0
        for part in ("links", "states"):
            before = len(d[part])
            d[part] = [x for x in d[part] if x.get("account") != name]
            n += before - len(d[part])
        return n
    return _change(run)


# ── the routes ────────────────────────────────────────────────────────────────────────────────────────────────────
router = APIRouter(prefix="/api/v1/auth/outside", tags=["auth"])


def _do(fn, *args):
    try:
        return fn(*args)
    except Refusal as r:
        raise HTTPException(status_code=r.status, detail=r.detail)


class LinkIn(BaseModel):
    model_config = {"extra": "forbid"}
    return_to: Optional[str] = Field(None, max_length=201)


@router.get("/status")
async def outside_status():
    """Whether outside sign-in is held, and what opens it (it answers this with the switch off)."""
    return state_said()


BIND = "outside_signin_bind"


def _bound(request: Request, response: Response, answer_bind) -> Dict[str, Any]:
    answer, bind = answer_bind
    response.set_cookie(BIND, bind, max_age=STATE_SECONDS, httponly=True, samesite="lax",
                        secure=request.url.scheme == "https", path="/api/v1/auth/outside")
    return answer


@router.get("/start")
async def outside_start(request: Request, response: Response, return_to: Optional[str] = None):
    return _bound(request, response, _do(start, return_to, "sign-in", None))


@router.post("/link")
async def outside_link(request: Request, response: Response, body: LinkIn,
                       user: dict | None = Depends(get_current_user)):
    if not isinstance(user, dict):
        raise HTTPException(status_code=401, detail="Sign in first: a link is made only by the account's own holder.")
    return _bound(request, response, _do(start, body.return_to, "link", user))


@router.post("/unlink")
async def outside_unlink(user: dict | None = Depends(get_current_user)):
    if not isinstance(user, dict):
        raise HTTPException(status_code=401, detail="Sign in first.")
    _do(_gate)
    return _do(unlink, user)


async def _maybe_user(request: Request) -> Optional[dict]:
    """The signed-in caller when a bearer is sent (a link's callback); None when none is (a sign-in's)."""
    auth = request.headers.get("authorization") or ""
    if not auth.lower().startswith("bearer "):
        return None
    return await get_current_user(auth.split(" ", 1)[1].strip(), request)


@router.get("/callback")
async def outside_callback(request: Request, code: str = "", state: str = ""):
    user = await _maybe_user(request)
    return _do(callback, code, state, request.cookies.get(BIND), user, None)
