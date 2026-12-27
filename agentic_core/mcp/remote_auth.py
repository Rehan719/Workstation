"""G95 (FU-2325, P14.10; MCP-B03, W2916) - THE PLATFORM'S OWN SIGN-IN FOR A REMOTE MCP CLIENT: authorisation code with
PKCE S256, for clients the Owner listed in advance, and tokens bound to one person, one grant and one resource.

It is served only by agentic_core/mcp/remote.py's own app (never by agentic_core/app_mvp.py), behind that module's gate:
the switch MCP_HTTP, sign-in on, and the Owner's dated decision in docs/PERMITTED_USE.json (mcp_remote_host), each read
at every request. No outside identity provider takes part and nothing here connects outward.

THE FLOW
  authorize   response_type=code, a client of the Owner's one list (interop/peers.py: kind mcp_client), a redirect
              address EQUAL to one listed for that client, code_challenge_method exactly S256, this very resource, and
              the scope "person" or none. An unknown client or redirect address is answered here and never redirected
              to. Anything given twice is refused. The answer is one plain page: who asks, what it may read, and the
              person's own sign-in.
  consent     THE PERSON'S OWN ACT: their own password (grants.prove_person: one verification whatever the name) and,
              where the account has a second factor, its code; an account that must have one and has none is refused.
              Failures are counted with the sign-in route's own counts (auth/core.py), and every failure has one text.
              It makes no grant and widens none: it needs the person's own current grant of scope "person", which is
              made only at the platform machine's terminal with that person's own password (grants.make). So an
              administrator who signs in here gets their own records' scope and never another person's (clause 6);
              a form field naming anyone else is refused.
  token       the code (single use, CODE_SECONDS, only its sha256 held, in this process only) with the same client,
              the same redirect address, the same resource and the PKCE verifier. Any mismatch spends the code. A code
              sent again is refused AND the token issued from it is revoked.
  revoke      a client ends its own token; the answer is the same whatever was sent.

A TOKEN is random and says nothing. Its record is one of kind KIND in the ONE grant ledger (integration I6:
mcp/grants.json), so an erasure's one step reaches it; the ledger holds its sha256, never the token. It lasts at most
TOKEN_SECONDS and never past its grant; there is no refresh token: the person consents again. check() reads everything
again at every request: the record (not revoked, not expired, made for THIS resource, this sign-in mode and data root),
the client (still listed, not suspended), the person (there, not revoked, suspended, a child's or a loop's; the same
sign-in generation, so a password change or signing out everywhere ends it) and the grant (current, of scope person,
that person's). The platform's own sign-in tokens and API keys are not tokens here, and a token of this file is none
there. A token is never handed to the surface, a log or any other service (no passthrough)."""
from __future__ import annotations

import base64
import datetime
import hashlib
import hmac
import json
import re
import secrets
import threading
import time
from typing import Any, Callable, Dict, List, Optional, Tuple

KIND = "mcp_token"
PREFIX = "wsmcp_"
SCOPE = "person"
CODE_SECONDS = 60
ASK_SECONDS = 600
TOKEN_SECONDS = 3600
SPENT_KEPT = 4096
CODES_KEPT = 256
TOKENS_PER_PERSON = 5
TOKEN = re.compile(r"^wsmcp_[A-Za-z0-9_-]{43}\Z")
CHALLENGE = re.compile(r"^[A-Za-z0-9_-]{43}\Z")
VERIFIER = re.compile(r"^[A-Za-z0-9._~-]{43,128}\Z")
STATE = re.compile(r"^[\x21-\x7e]{1,512}\Z")
AUTHORIZE_FIELDS = ("response_type", "client_id", "redirect_uri", "code_challenge", "code_challenge_method", "resource",
                    "scope", "state")
CONSENT_FIELDS = ("ask", "username", "password", "code", "decision")
TOKEN_FIELDS = ("grant_type", "code", "redirect_uri", "client_id", "code_verifier", "resource")
REVOKE_FIELDS = ("token", "client_id", "token_type_hint")
NOT_LISTED = "refused: that client, or that redirect address for it, is not on the Owner's list"
ASK_GONE = "refused: this request to sign in has ended; start again from the client"
NOT_SIGNED_IN = ("refused: the name, the password or the second factor's code is not right, or this account may not use "
                 "remote access. Nothing was granted")
NO_GRANT = ("refused: this account has no current grant of its own records. A person makes one at the platform "
            "machine's own terminal, with their own password; nobody, an administrator included, makes it for them")
FORM = "refused: a field is missing, given twice or not one this form takes"


class Refused(Exception):
    """A fixed answer: the HTTP status, the OAuth error word and one fixed sentence. Never what was sent."""

    def __init__(self, status: int, error: str, said: str = "", redirect: Optional[Dict[str, Any]] = None,
                 retry_after: Optional[int] = None):
        super().__init__(said or error)
        self.status, self.error, self.said, self.redirect = status, error, said or error, redirect
        self.retry_after = retry_after


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8", "replace")).hexdigest()


def s256(verifier: str) -> str:
    return base64.urlsafe_b64encode(hashlib.sha256(verifier.encode("ascii")).digest()).decode("ascii").rstrip("=")


def fields(pairs: List[Tuple[str, str]], allowed: Tuple[str, ...]) -> Dict[str, str]:
    """The pairs as a dict: a name given twice, or one this step does not take, is refused."""
    out: Dict[str, str] = {}
    for k, v in pairs:
        if k in out or k not in allowed:
            raise Refused(400, "invalid_request", FORM)
        out[k] = v
    return out


# ── the client: the Owner's one list ─────────────────────────────────────────────────────────────────────────────────
def client(client_id: Any) -> Optional[Dict[str, Any]]:
    """A current remote MCP client by its id (peers.py, the one list), not suspended, degraded or stopped; else None."""
    from agentic_core.interop import peers, stop
    if not peers.mcp_client_listed(client_id):
        return None
    rec = peers.peer(client_id)
    if rec is None or peers.stored_state(rec) in ("suspended", "degraded", "revoked"):
        return None
    return None if stop.refusal(peer=client_id, protocol="MCP") else rec


# ── the person ───────────────────────────────────────────────────────────────────────────────────────────────────────
def person_refusal(acct: Any) -> Optional[str]:
    """Why this account may not use remote access now, or None (the account as the users store holds it now)."""
    from agentic_core.auth import core
    from agentic_core.mcp import grants
    if grants.person_refusal(acct) is not None:
        return NOT_SIGNED_IN
    if core.sign_in_refusal(acct) is not None or core.reviewer_access_refusal(acct, "/api/v1/mcp") is not None:
        return NOT_SIGNED_IN
    return None


def sign_in(username: Any, password: Any, code: Any, address: str) -> Dict[str, Any]:
    """The person proved by their own password and second factor, or Refused (one text whatever failed). No platform
    session is started. The failures count with the sign-in route's own, so neither door gives extra guesses."""
    from agentic_core.auth import core, second_factor
    from agentic_core.mcp import grants
    by_name = "signin:name:" + " ".join(str(username or "").split()).casefold()
    by_addr = "signin:addr:" + address
    wait = (core._attempt_wait(by_name, core.SIGNIN_FAILS_PER_NAME)
            or core._attempt_wait(by_addr, core.SIGNIN_FAILS_PER_ADDRESS))
    if wait:
        raise Refused(429, "temporarily_unavailable", f"too many failed sign-ins: try again in {wait} second(s)",
                      retry_after=wait)
    try:
        proof = grants.prove_person(username, password)
        acct = grants.account_named(username)
        if not grants._spend_proof(proof, acct) or acct is None or person_refusal(acct) is not None:
            raise grants.Refused(NOT_SIGNED_IN)
        if second_factor.enrolled(acct):
            if not second_factor.check(acct, str(code or "").strip()):
                raise grants.Refused(NOT_SIGNED_IN)
        elif second_factor.required(acct):
            raise grants.Refused(NOT_SIGNED_IN)
    except grants.Refused:
        core._attempt_count(by_name)
        core._attempt_count(by_addr)
        raise Refused(401, "access_denied", NOT_SIGNED_IN) from None
    core._ATTEMPTS.pop(by_name, None)
    return acct


def own_grant(acct: Any) -> Optional[Dict[str, Any]]:
    """This person's OWN current grant of scope person that lasts longest, or None. Never another account's, whoever
    asks: the account id is compared, and call_allowed re-reads the account."""
    from agentic_core.auth import owner_ids
    from agentic_core.mcp import grants
    uid = owner_ids.account_id_of(acct)
    if not uid:
        return None
    mine = [g for g in grants.read() if g.get("kind") == grants.KIND_MCP and g.get("scope") == grants.PERSON
            and g.get("account_id") == uid and grants.call_allowed(g)]
    return max(mine, key=lambda g: str(g.get("expires_at"))) if mine else None


# ── the token's record, in the one ledger ────────────────────────────────────────────────────────────────────────────
def _mark(match: Callable[[Dict[str, Any]], bool]) -> List[str]:
    """Stamp every matching unrevoked token record revoked (nothing is deleted); their ids."""
    from agentic_core.config import store_lock
    from agentic_core.interop import ledger_ends
    from agentic_core.mcp import grants
    p = grants.ledger_path()
    if not p.exists():
        return []
    with store_lock(p):
        rows = ledger_ends.load(p)
        hit = [r for r in rows if isinstance(r, dict) and r.get("kind") == KIND and not r.get("revoked_at") and match(r)]
        for r in hit:
            r["revoked_at"] = grants._stamp(grants._now())
        if hit:
            ledger_ends.save(p, rows)
    return [str(r.get("id")) for r in hit]


def end_every_token(audience: Optional[str] = None) -> int:
    """Remote access is off (or was found off): every token still current is revoked; with an audience, only those made
    for that resource. Read first, written only when there is one, so a refused request costs no write."""
    from agentic_core.mcp import grants

    def mine(r: Dict[str, Any]) -> bool:
        return audience is None or r.get("audience") == audience
    if not any(r.get("kind") == KIND and mine(r) and grants.state_word(r) == "current" for r in grants.read()):
        return 0
    return len(_mark(mine))


def issue(client_id: str, grant: Dict[str, Any], acct: Dict[str, Any], audience: str) -> Tuple[str, Dict[str, Any]]:
    """A token and its record. The person's oldest tokens past TOKENS_PER_PERSON are revoked in the same write."""
    from agentic_core.auth import core, owner_ids
    from agentic_core.config import store_lock
    from agentic_core.interop import ledger_ends
    from agentic_core.mcp import grants
    now = grants._now()
    until = min(now + datetime.timedelta(seconds=TOKEN_SECONDS), grants._parse(grant.get("expires_at")) or now)
    token = PREFIX + secrets.token_urlsafe(32)
    rec = {"id": "mtok-" + secrets.token_hex(8), "kind": KIND, "token_sha256": _sha(token), "client_id": client_id,
           "grant_id": grant["id"], "account_id": owner_ids.account_id_of(acct), "sign_in_generation":
           core._token_gen(acct), "scope": SCOPE, "audience": audience, "signin_mode": grants.signin_mode(),
           "data_root": grants.data_root(), "made_at": grants._stamp(now), "expires_at": grants._stamp(until),
           "made_at_terminal": False, "revoked_at": None}
    p = grants.ledger_path()
    with store_lock(p):
        rows = ledger_ends.load(p)
        live = [r for r in rows if isinstance(r, dict) and r.get("kind") == KIND
                and r.get("account_id") == rec["account_id"] and grants.state_word(r, now) == "current"]
        for r in sorted(live, key=lambda r: str(r.get("made_at")))[:max(0, len(live) - TOKENS_PER_PERSON + 1)]:
            r["revoked_at"] = rec["made_at"]
        rows.append(rec)
        ledger_ends.save(p, rows)
    return token, rec


def _bad(rec: Dict[str, Any], audience: str) -> Optional[str]:
    """Why a token's record admits nothing now, or None (the word is for the guards; no caller is told it)."""
    from agentic_core.auth import core, owner_ids
    from agentic_core.mcp import grants
    if grants.state_word(rec) != "current":
        return grants.state_word(rec)
    if not hmac.compare_digest(str(rec.get("audience")).encode("utf-8"), audience.encode("utf-8")):
        return "audience"
    if rec.get("scope") != SCOPE or grants.signin_mode() != "on" or rec.get("signin_mode") != "on" \
            or rec.get("data_root") != grants.data_root():
        return "another process's"
    if client(rec.get("client_id")) is None:
        return "client"
    acct = grants._account_by_id(rec.get("account_id"))
    if acct is None or person_refusal(acct) is not None:
        return "account"
    if core._token_gen(acct) is None or core._token_gen(acct) != rec.get("sign_in_generation"):
        return "sign-in ended"
    g = grants.current(rec.get("grant_id"))
    if g is None or g.get("scope") != grants.PERSON or g.get("account_id") != owner_ids.account_id_of(acct) \
            or not grants.call_allowed(g):
        return "grant"
    return None


def check(token: Any, audience: str) -> Tuple[Optional[Dict[str, Any]], Optional[Dict[str, Any]], Optional[str]]:
    """(the token's record, its grant, None) when it admits now; else (the record if there is one, None, why). Every
    record's digest is compared in constant time, with no early exit. A ledger not read whole admits nothing."""
    from agentic_core.mcp import grants
    if not isinstance(token, str) or not TOKEN.match(token):
        return None, None, "not a token of this resource"
    want, found = _sha(token).encode("ascii"), None
    try:
        for r in grants.read():
            if r.get("kind") == KIND and hmac.compare_digest(
                    str(r.get("token_sha256") or "").encode("ascii", "replace"), want):
                found = r
        if found is None:
            return None, None, "unknown"
        why = _bad(found, audience)
        return (found, None, why) if why else (found, grants.current(found["grant_id"]), None)
    except Exception as exc:                               # noqa: BLE001 - a store not read whole admits nothing
        return found, None, exc.__class__.__name__


# ── the flow, held in this process only ──────────────────────────────────────────────────────────────────────────────
class SignIn:
    """The requests waiting for a person and the codes not yet spent, short-lived and never written. A waiting request is
    kept by nobody but the page: it is sealed with this process's own key, so a caller who asks for the page again and
    again, signed in as nobody, takes no other person's place (review 2 of G166: the oldest of 64 was dropped). What is
    kept is the digest of each decided one, so that it is decided once."""

    def __init__(self, resource: str, issuer: str, clock: Callable[[], float] = time.time):
        self.resource, self.issuer, self.clock = resource, issuer, clock
        self._key = secrets.token_bytes(32)
        self._spent: Dict[str, Dict[str, Any]] = {}
        self._codes: Dict[str, Dict[str, Any]] = {}
        self._lock = threading.Lock()

    def close(self) -> None:
        with self._lock:
            self._key = secrets.token_bytes(32)            # every waiting request ends with the key it was sealed with
            self._spent.clear()
            self._codes.clear()

    def _put(self, held: Dict[str, Dict[str, Any]], key: str, rec: Dict[str, Any], most: int) -> None:
        now = self.clock()
        for k in [k for k, r in held.items() if r["until"] <= now]:
            held.pop(k)
        while len(held) >= most:
            held.pop(next(iter(held)))                     # the oldest: a dict keeps the order made
        held[key] = rec

    def authorize(self, pairs: List[Tuple[str, str]]) -> Dict[str, Any]:
        """The request a person is asked about: {ask, client, redirect_uri}. Until the client and its redirect address
        are both the Owner's listed ones, nothing is redirected."""
        p = fields(pairs, AUTHORIZE_FIELDS)
        rec = client(p.get("client_id"))
        to = p.get("redirect_uri")
        if rec is None or not to or to not in (rec.get("redirect_uris") or []):
            raise Refused(400, "invalid_request", NOT_LISTED)
        state = p.get("state")
        if state is not None and not STATE.match(state):
            raise Refused(400, "invalid_request", FORM)
        back = {"uri": to, "state": state}
        if p.get("response_type") != "code":
            raise Refused(400, "unsupported_response_type", redirect=back)
        if p.get("code_challenge_method") != "S256" or not CHALLENGE.match(p.get("code_challenge") or ""):
            raise Refused(400, "invalid_request", redirect=back)
        if p.get("resource") != self.resource:
            raise Refused(400, "invalid_target", redirect=back)
        if p.get("scope") not in (None, SCOPE):            # another person's, an entity's or the platform's
            raise Refused(400, "invalid_scope", redirect=back)
        ask = self._sealed({"client_id": rec["id"], "redirect_uri": to, "state": state, "challenge": p["code_challenge"],
                            "until": self.clock() + ASK_SECONDS, "once": secrets.token_urlsafe(16)})
        return {"ask": ask, "client": rec, "redirect_uri": to}

    def _mac(self, text: str) -> str:
        return hmac.new(self._key, text.encode("utf-8", "replace"), hashlib.sha256).hexdigest()

    def _sealed(self, a: Dict[str, Any]) -> str:
        text = base64.urlsafe_b64encode(json.dumps(a).encode("utf-8")).decode("ascii").rstrip("=")
        return f"{text}.{self._mac(text)}"

    def _decide(self, ask: str, until: float) -> bool:
        """Under the lock: this request is decided now, and was not before."""
        if _sha(ask) in self._spent:
            return False
        self._put(self._spent, _sha(ask), {"until": until}, SPENT_KEPT)
        return True

    def asked(self, ask: Any) -> Dict[str, Any]:
        """The request sealed in ASK, whole and undecided, or Refused."""
        text, _, mac = str(ask or "").partition(".")
        a = None
        if hmac.compare_digest(mac.encode("utf-8", "replace"), self._mac(text).encode("ascii")):
            a = json.loads(base64.urlsafe_b64decode(text + "=" * (-len(text) % 4)))
        with self._lock:
            if _sha(str(ask or "")) in self._spent:
                a = None
        if a is None or a["until"] <= self.clock() or client(a["client_id"]) is None:
            raise Refused(400, "invalid_request", ASK_GONE)
        return a

    def consent(self, pairs: List[Tuple[str, str]], address: str) -> Dict[str, Any]:
        """The person's own decision: {uri, state, code} to send back, or Refused (access_denied when they said no)."""
        from agentic_core.auth import core, owner_ids
        p = fields(pairs, CONSENT_FIELDS)
        a = self.asked(p.get("ask"))
        back = {"uri": a["redirect_uri"], "state": a["state"]}
        if p.get("decision") not in ("allow", "deny"):
            raise Refused(400, "invalid_request", FORM)
        if p["decision"] == "deny":
            with self._lock:
                self._decide(p["ask"], a["until"])
            raise Refused(400, "access_denied", redirect=back)
        acct = sign_in(p.get("username"), p.get("password"), p.get("code"), address)
        grant = own_grant(acct)
        if grant is None:
            raise Refused(403, "access_denied", NO_GRANT)
        code = secrets.token_urlsafe(32)
        with self._lock:
            #  decided once, whatever arrives together; and not after close() ended it while the password was read
            if not hmac.compare_digest(p["ask"].partition(".")[2], self._mac(p["ask"].partition(".")[0])) \
                    or not self._decide(p["ask"], a["until"]):
                raise Refused(400, "invalid_request", ASK_GONE)
            self._put(self._codes, _sha(code), {
                "client_id": a["client_id"], "redirect_uri": a["redirect_uri"], "challenge": a["challenge"],
                "grant_id": grant["id"], "account_id": owner_ids.account_id_of(acct),
                "generation": core._token_gen(acct), "good_until": self.clock() + CODE_SECONDS, "used": False,
                #  a spent code is remembered as long as its token may live, so that a replay is seen and ends it
                "token_id": None, "until": self.clock() + TOKEN_SECONDS + CODE_SECONDS}, CODES_KEPT)
        return {**back, "code": code}

    def token(self, pairs: List[Tuple[str, str]]) -> Dict[str, Any]:
        """The code's one exchange. Every failure is invalid_grant and spends the code; a replay also ends its token."""
        from agentic_core.auth import core
        from agentic_core.mcp import grants
        p = fields(pairs, TOKEN_FIELDS)
        if p.get("grant_type") != "authorization_code":
            raise Refused(400, "unsupported_grant_type")
        with self._lock:                                   # held through the issue: two sent together are one and a replay
            c = self._codes.get(_sha(p.get("code") or ""))
            if c is None:
                raise Refused(400, "invalid_grant")
            if c["used"]:
                tid = c["token_id"]
                if tid:
                    _mark(lambda r: r.get("id") == tid)
                raise Refused(400, "invalid_grant")
            c["used"] = True
            verifier = p.get("code_verifier") or ""
            if c["good_until"] <= self.clock() or p.get("client_id") != c["client_id"] \
                    or client(c["client_id"]) is None or p.get("redirect_uri") != c["redirect_uri"] \
                    or not VERIFIER.match(verifier) or not hmac.compare_digest(s256(verifier), c["challenge"]):
                raise Refused(400, "invalid_grant")
            if p.get("resource") != self.resource:
                raise Refused(400, "invalid_target")
            acct, grant = grants._account_by_id(c["account_id"]), grants.current(c["grant_id"])
            if acct is None or person_refusal(acct) is not None or core._token_gen(acct) != c["generation"] \
                    or grant is None or grant.get("account_id") != c["account_id"] or not grants.call_allowed(grant):
                raise Refused(400, "invalid_grant")
            token, rec = issue(c["client_id"], grant, acct, self.resource)
            c["token_id"] = rec["id"]
        left = int((grants._parse(rec["expires_at"]) - grants._parse(rec["made_at"])).total_seconds())
        return {"access_token": token, "token_type": "Bearer", "expires_in": left, "scope": SCOPE}

    def revoke(self, pairs: List[Tuple[str, str]]) -> List[str]:
        """A client ends its own token: the ids ended ([] says nothing to the caller)."""
        p = fields(pairs, REVOKE_FIELDS)
        tok, cid = p.get("token") or "", p.get("client_id")
        if not cid or not TOKEN.match(tok):
            return []
        want = _sha(tok)
        return _mark(lambda r: r.get("client_id") == cid and hmac.compare_digest(str(r.get("token_sha256")), want))
