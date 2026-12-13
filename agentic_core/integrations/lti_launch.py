"""LAUNCH FROM AN INSTITUTION'S LEARNING PLATFORM, HELD (G46: W1922, P6.12; hold H19; FU-2832).

P6.12, as written: "a launch-only standard integration per institution, behind a new switch off by default: no grade
passback, no learner data returned, adults only; on for review with a made-up institution (H19)". ACCEPT: "a launch
with no institution record, or with the switch off, is refused; no outbound call carries a learner record".

1. LAUNCH ONLY. The learning platform posts a signed launch message (an id token, the standard's resource-link launch)
   to POST /api/v1/qep/launch. This module verifies it and answers where the person lands: the institution's own
   space. It sends NOTHING anywhere: no grade passback, no roster read, no deep-linking answer, no learner data
   returned. The module makes no outbound call at all (test_g46_'s census: no network import here), so no outbound
   call can carry a learner record. Nothing in the message about the person (a name, an address, a role, a picture) is
   read, kept or answered; only the standard's own checks read the message.
2. HELD AND OFF. In this order, before anything is read: the switch SWITCH (off; never set in the tree; DEPLOYMENT.md),
   then hold H19 (the Owner's dated release, or one of the Owner's review accounts signed in: holds.is_open), then a
   child's account signed in is refused (adults only). Before the release, only a made-up institution's launch opens
   (an institution made with --made-up); a real institution's is answered HELD (G46 review 2).
3. VERIFIED, AND NEVER TWICE. The message's issuer and audience must name an institution's launch registration
   (religious_domain/institutions.py, made by the Owner's command; with none, refused 404). Its signature is verified
   with that registration's public key (no key is fetched), algorithm RS256 only; its expiry, issue time (at most
   MAX_AGE old, none in the future), deployment id and message type are checked; its nonce is kept used until the
   message expires, so a replayed launch is refused (409).
4. THE STORE: NONCES under the data root (each used nonce hashed, with when it may be forgotten), read whole and written
   whole by replace under its lock (W1517). It holds nothing about a person.
"""
from __future__ import annotations

import hashlib
import os
import time
from typing import Any, Dict, Optional

from fastapi import APIRouter, Form, HTTPException, Request

SWITCH = "QEP_LAUNCH_ENABLED"
HOLD_ID = "H19"
NONCES = "qep_launch_nonces.json"
MAX_AGE = 300
RESOURCE_LINK = "LtiResourceLinkRequest"
VERSION = "1.3.0"

OFF = ("Launch from an institution's learning platform is off (its switch, QEP_LAUNCH_ENABLED, is off by default). "
       "Nothing was read, kept or sent.")
HELD = ("Held: launch from an institution's learning platform is built and held (hold H19) from the public until the "
        "Owner's dated release, per institution; it opens only for the Owner's review accounts with a made-up "
        "institution. Nothing was read, kept or sent.")
CHILD_NEVER = ("This is a child's account: an institution's space is for adults only, so a launch never opens it for "
               "a child. Nothing was kept or sent.")
NO_INSTITUTION = ("No institution's launch registration names this learning platform, so the launch is refused. "
                  "Nothing was kept or sent.")
BAD = "The launch message could not be verified, so it is refused. Nothing was kept or sent."
REPLAYED = "This launch message was used already, so it is refused as a replay. Nothing was kept or sent."
LANDED = ("Launched: this is launch only. Nothing is sent back to your learning platform (no grade, no record of what "
          "you do here) and nothing about you in the launch message is kept. Sign in with your own account here to "
          "enter the institution's space.")


class Refusal(Exception):
    def __init__(self, status: int, detail: str):
        super().__init__(detail)
        self.status, self.detail = status, detail


def switch_on() -> bool:
    return os.getenv(SWITCH, "false").strip().lower() == "true"


def _released() -> bool:
    from agentic_core import holds
    try:
        return holds.released(HOLD_ID) is True
    except Exception:                       # noqa: BLE001 - a register not read whole releases nothing
        return False


def opens(user) -> bool:
    from agentic_core import holds
    return _released() or (isinstance(user, dict) and holds.is_open("H19", user))


def public_key(pem: str):
    """The registration's public key loaded, or ValueError (a key that does not load is never recorded)."""
    from cryptography.hazmat.primitives.asymmetric import rsa
    from cryptography.hazmat.primitives.serialization import load_pem_public_key
    try:
        key = load_pem_public_key(str(pem or "").encode("utf-8"))
    except Exception as exc:                # noqa: BLE001
        raise ValueError("the public key does not load as a PEM public key") from exc
    if not isinstance(key, rsa.RSAPublicKey) or key.key_size < 2048:
        raise ValueError("the public key must be an RSA key of 2048 bits or more")
    return key


def _claim(claims: Dict[str, Any], name: str) -> Any:
    """A claim of the standard's own namespace, found by its name's ending (".../lti/claim/<name>")."""
    hits = [v for k, v in claims.items() if isinstance(k, str) and k.endswith("/lti/claim/" + name)]
    return hits[0] if len(hits) == 1 else None


def _path():
    from agentic_core.config import data_path
    return data_path(NONCES)


def _use_nonce(nonce: str, until: float) -> None:
    from agentic_core.config import StoreUnavailable, atomic_write_json, read_json_strict, store_lock
    p = _path()
    p.parent.mkdir(parents=True, exist_ok=True)
    k = hashlib.sha256(nonce.encode("utf-8")).hexdigest()
    with store_lock(p):
        try:
            d = read_json_strict(p, lambda: {"nonces": []}, expect=dict)
        except StoreUnavailable:
            raise Refusal(503, "the launch store could not be read whole; nothing was kept") from None
        rows = d.get("nonces") if set(d) == {"nonces"} else None
        if not isinstance(rows, list):
            raise Refusal(503, "the launch store could not be read whole; nothing was kept")
        now = time.time()
        rows = [x for x in rows if isinstance(x, dict) and float(x.get("forget_after") or 0) > now]
        if any(x.get("nonce") == k for x in rows):
            raise Refusal(409, REPLAYED)
        rows.append({"nonce": k, "forget_after": until})
        atomic_write_json(p, {"nonces": rows})


def launch(id_token: str, user: Optional[dict]) -> Dict[str, Any]:
    from jose import jwt as _jwt
    from agentic_core.auth import core as _core
    from agentic_core.religious_domain import institutions as _in
    if not switch_on():
        raise Refusal(403, OFF)
    if not opens(user):
        raise Refusal(423, HELD)
    if isinstance(user, dict) and _core.is_child_account(user):
        raise Refusal(403, CHILD_NEVER)
    tok = str(id_token or "")
    if not 0 < len(tok) <= 16384:
        raise Refusal(401, BAD)
    try:
        header = _jwt.get_unverified_header(tok)
        loose = _jwt.get_unverified_claims(tok)
    except Exception:                       # noqa: BLE001
        raise Refusal(401, BAD) from None
    if header.get("alg") != "RS256":
        raise Refusal(401, BAD)
    aud = loose.get("aud")
    auds = aud if isinstance(aud, list) else [aud]
    found = None
    for a in auds:
        if isinstance(a, str) and isinstance(loose.get("iss"), str):
            try:
                found = _in.launch_registration(loose["iss"], a)
            except _in.Refusal as r:
                raise Refusal(r.status, r.detail) from None
            if found:
                break
    if found is None:
        raise Refusal(404, NO_INSTITUTION)
    reg, inst = found["registration"], found["institution"]
    #  G46 reviews 1 and 2 - before the Owner's dated release H19 opens for the Owner's review accounts (or the
    #  administrator) with a MADE-UP institution only (P6.12: "on for review with a made-up institution"; HELD says so):
    #  a real institution's launch is held before the signature is read, and no nonce is kept
    if not _released() and inst.get("made_up") is not True:
        raise Refusal(423, HELD)
    try:
        claims = _jwt.decode(tok, reg["public_key_pem"], algorithms=["RS256"], audience=reg["client_id"],
                             issuer=reg["issuer"], options={"verify_at_hash": False, "require_exp": True,
                                                            "require_iat": True, "require_aud": True,
                                                            "require_iss": True})
    except Exception:                       # noqa: BLE001 - any failure to verify launches nothing
        raise Refusal(401, BAD) from None
    now = time.time()
    iat = claims.get("iat")
    if not isinstance(iat, (int, float)) or iat > now + 60 or now - iat > MAX_AGE:
        raise Refusal(401, BAD)
    if isinstance(aud, list) and len(aud) > 1 and claims.get("azp") != reg["client_id"]:
        raise Refusal(401, BAD)
    if (_claim(claims, "deployment_id") != reg["deployment_id"] or _claim(claims, "message_type") != RESOURCE_LINK
            or _claim(claims, "version") != VERSION):
        raise Refusal(401, BAD)
    nonce = claims.get("nonce")
    if not isinstance(nonce, str) or not 0 < len(nonce) <= 255:
        raise Refusal(401, BAD)
    _use_nonce(nonce, float(claims["exp"]))
    return {"launched": True, "launch_only": True, "sent_back": "nothing",
            "institution": {"institution_id": inst["id"], "name": inst["name"], "made_up": inst.get("made_up") is True},
            "landing": f"/qep/institutions/{inst['id']}", "said": LANDED}


#  the route: the platform's form post. A bearer is read only to know whether one of the Owner's review accounts is
#  signed in (hold H19 opens for it); with none sent, nobody is signed in here and no session is made by a launch.
from agentic_core.religious_domain.roles import RoledRoute as _RoledRoute  # noqa: E402
router = APIRouter(prefix="/api/v1/qep", tags=["qep"], route_class=_RoledRoute)


@router.post("/launch")
async def qep_launch(request: Request, id_token: str = Form(..., max_length=16384)):
    from agentic_core.auth.core import get_current_user
    auth = request.headers.get("authorization") or ""
    user = await get_current_user(auth.split(" ", 1)[1].strip(), request) if auth.lower().startswith("bearer ") \
        else None
    try:
        return launch(id_token, user if isinstance(user, dict) else None)
    except Refusal as r:
        raise HTTPException(status_code=r.status, detail=r.detail)
