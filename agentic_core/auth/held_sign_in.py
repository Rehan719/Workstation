"""W1703 (FU-2017) - A LONG-LIVED CONNECTION ENDS WHEN THE SIGN-IN THAT OPENED IT DOES.

Every request is judged by its credential when it is made (get_current_user, agentic_core/auth/core.py). A connection
that stays open outlives that judgement: the agent hub's event stream (GET /api/v1/hub/stream), and the stream socket
FU-1896 is to give a sign-in (/api/v154/ws/streams). Before this round the hub's stream kept the account it was opened by
and not the credential, so an access token past its expiry, a sign-in ended by a replayed refresh token and a revoked
API key each left it fed (W1694's review 2).

held() records what a connection was opened with, and ended() says, each time it is asked, whether that credential
still admits, by the rules get_current_user applies to every request: an access token's expiry, the account it was
issued to (its id), its generation and its chain (W1198b, W1503, W1672); an API key's account and whether the key, found
by its id, is revoked. It answers None while the sign-in is live, and otherwise the sentence saying why it ended, which
the connection sends as it closes. The rules are core's own, called and never copied. Nothing secret is kept: a token's
claims (its account, generation, chain and expiry) and a key's id. With sign-in off there is no sign-in to hold, and
held() answers None.

FU-2017 names agentic_core/auth/core.py for this helper. Another round of the same wave edits core.py, so the helper is
its own module beside it, which FU-1896's socket can call as the hub's stream does: held() when the connection is
accepted, ended() on each frame it sends and at an interval while it sends none.
"""
from __future__ import annotations

import time
from typing import Any, Optional

from agentic_core.auth import core as _core

#  the bearer dependency get_current_user itself reads, so a route that takes both reads the header once
bearer = _core._oauth2_scheme

ACCESS_TOKEN = "access token"
API_KEY = "API key"
EXPIRED = ("The access token it was opened with has expired: open it again with a current one (refresh the sign-in, "
           "or sign in again).")
KEY_REVOKED = "The API key it was opened with was revoked, or is no longer the account's: it admits no one now."
ACCOUNT_GONE = ("The account it was opened by is no longer held under that name (it was removed, or another account "
                "now has the name): sign in again.")
_clock = time.time                 # the time a token's expiry is judged against (a guard moves it on)


def _key_id(raw: str, user: dict) -> Optional[str]:
    """The id of the account's key that `raw` is (the stored hash admits it, as _user_for_api_key reads it), or None."""
    prefix = raw[:_core.API_KEY_PREFIX_LEN]
    for rec in (user.get("api_keys") if isinstance(user.get("api_keys"), list) else []):
        if not isinstance(rec, dict) or rec.get("key_prefix") != prefix or rec.get("revoked"):
            continue
        try:
            if _core._pwd_ctx.verify(raw, rec.get("hashed_key") or ""):
                return rec.get("key_id") if isinstance(rec.get("key_id"), str) and rec.get("key_id") else None
        except Exception:          # noqa: BLE001 - an unreadable stored hash admits nobody, as at the floor
            continue
    return None


def held(token: Any, user: Any) -> Optional[dict]:
    """What a connection was opened with, kept to judge it again: for an access token its claims (the account's name
    and id, the generation, the chain and the expiry), for an API key the account's name and id and the key's id. None
    with sign-in off, or when no credential reached the caller (an in-process call that passed none)."""
    if not _core.auth_enabled() or not isinstance(token, str) or not token or not isinstance(user, dict):
        return None
    if token.startswith(_core.API_KEY_MARK):
        return {"kind": API_KEY, "sub": user.get("username"), "uid": user.get("user_id"),
                "key_id": _key_id(token, user)}
    try:
        claims = _core._decode_token(token)
    except Exception:              # noqa: BLE001 - admitted a moment ago, and expired since: its claims, signature checked
        try:
            claims = _core.jwt.decode(token, _core._JWT_SECRET, algorithms=[_core._ALGORITHM],
                                      options={"verify_exp": False})
        except Exception:          # noqa: BLE001 - nothing that can be read is held, and it ends at its first check
            claims = {}
    out = {"kind": ACCESS_TOKEN, "sub": claims.get("sub"), "gen": claims.get("gen"), "chain": claims.get("chain"),
           "exp": claims.get("exp")}
    if "uid" in claims:            # W1198b - a token is its account's by the id it carries (_same_account)
        out["uid"] = claims["uid"]
    return out


def ended(h: Any, accounts: Any, now: Optional[float] = None) -> Optional[str]:
    """None while the sign-in a connection holds (held()) still admits, judged against the accounts store as it is
    now; otherwise the sentence saying why it ended. Nothing held (sign-in off, or no credential) is judged here as
    live: the caller judges it by its account alone. An unreadable accounts store reads as none, so it ends."""
    if not isinstance(h, dict):
        return None
    acct = accounts.get(h.get("sub")) if isinstance(accounts, dict) and isinstance(h.get("sub"), str) else None
    if not isinstance(acct, dict) or not _core._same_account(h, acct):
        return ACCOUNT_GONE
    if _core.access_revoked(acct):
        return _core.ACCESS_REVOKED
    if _core.is_suspended(acct):                   # W1900 review 1 - a suspension ends a held key as well as a token
        return _core.suspended_said(acct)
    #  G58 review 1 (FU-2666) - a reviewer's access past its expiry (or a record that does not read) ends a held key or
    #  token as it refuses every request: a stream opened on day 29 with a key was fed past the expiry. An account with
    #  no record at all (one whose role became a reviewer's since; a reviewer's is given one when it opens the stream)
    #  is left to the floor's own judgement of the stream (W1672), which says why in its words
    if _core.REVIEWER_ACCESS in acct and _core.reviewer_access_refusal(acct):
        return _core.REVIEWER_EXPIRED
    _why1900 = _core.enrol_first_refusal(acct)     # W1900 review 1 - an account that must have a factor and has none
    if _why1900:
        return _why1900
    if h.get("kind") == API_KEY:
        keys = acct.get("api_keys") if isinstance(acct.get("api_keys"), list) else []
        rec = next((r for r in keys if isinstance(r, dict) and h.get("key_id")
                    and r.get("key_id") == h.get("key_id")), None)
        if rec is None or rec.get("revoked"):
            return KEY_REVOKED
        return _core._key_factor_refusal(acct, rec)    # W1900 review 1 - a key not made under the account's factor
    exp = h.get("exp")
    t = _clock() if now is None else now
    if not isinstance(exp, (int, float)) or isinstance(exp, bool) or t >= exp:
        return EXPIRED
    return _core._sign_in_ended({"type": "access", "chain": h.get("chain"), "gen": h.get("gen")}, acct)
