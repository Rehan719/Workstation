"""W3326 (AP-27, P17.26; merged round G35) - SIGNED WEBHOOKS: INBOUND ONLY, AND OFF.

receive(peer_id, headers, body) verifies one inbound commerce event from a peer and records it. Nothing here sends a
webhook anywhere: there is no outbound sender (the design's outbound leg waits for an outside engagement, P17.41/42).
No route mounts it in the platform's app. G73 (FU-2888, P17.42) mounts it on the protocol listener (routes(): POST
/interop/v1/commerce/webhook, only while COMMERCE_WEBHOOKS is exactly "true"; the listener itself off), behind the peer
signature (listener_app.peer_checked) and the one admission order (@admitted: the listener's switch for ACP_COMMERCE,
the peer a listener's caller, its trust naming ACP_COMMERCE and the event's type, peer_material), revalidated before the
record is written (admit.run).

THE SWITCH: COMMERCE_WEBHOOKS, exactly "true" to receive; OFF (absent) by default and protected (PROTECTED_PATHS,
contain.SWITCHES). Off, every event is refused before anything is read.

THE CHECKS, in order, the first failure answering (nothing recorded on a refusal):
  the switch; the peer is a current peer on the one list (interop/peers.py) whose trust is not revoked, suspended or
  degraded, and the scoped stop does not hold it; (G73, FU-2888) a person's approval of the peer names ACP_COMMERCE
  and the event's type (peers.trust_refusal; read once the body is parsed, before anything is recorded); the peer has a webhook key; the timestamp is within 5 minutes of this
  machine's clock (either way); the signature is HMAC-SHA256 under the peer's key over "<id>.<timestamp>.<body>",
  compared in constant time; THE ID (a nonce) HAS NOT BEEN SEEN in the replay window (a replayed event is refused
  whatever else holds); the body is strict JSON (no float) {type, mode, order_id, data}; the order exists and its mode
  is the event's (S-14: a reference across modes is refused).

AN EVENT MOVES NOTHING: it is a record (its id, peer, type, mode and order, the instant) a person reads. It never
changes an order, a refund, a dispute or a balance.

THE KEYS (per peer, HMAC): made only at the Owner's terminal (set_key: grants.terminal_refusal), shown once, and kept
ENCRYPTED under data/keys/ (Fernet; the sealing key and the sealed keys each written 0600), never in a tracked file."""
from __future__ import annotations

import base64
import datetime
import hashlib
import hmac
import json
import os
import re
import secrets
from typing import Any, Dict, Mapping, Optional

from agentic_core.interop.admit import admitted
from agentic_core.interop.commerce import checkout, modes, types

SWITCH = "COMMERCE_WEBHOOKS"
WINDOW = datetime.timedelta(minutes=5)
KEEP_NONCES = datetime.timedelta(minutes=10)
EVENT_TYPES = ("order.created", "order.updated", "order.canceled", "dispute.opened", "dispute.updated")
NONCE = re.compile(r"^[A-Za-z0-9_-]{16,128}\Z")
KEY_FILE = ("keys", "commerce_webhooks.key")
SEALED_FILE = ("keys", "commerce_webhooks.json")
OFF = "refused: commerce webhooks are off (COMMERCE_WEBHOOKS is not exactly \"true\"); nothing was read"
REPLAYED = "refused: this event's id was seen already (a replay); nothing was recorded"
PROTOCOL = "ACP_COMMERCE"
ROUTE = "/interop/v1/commerce/webhook"


def _on() -> bool:
    return os.environ.get(SWITCH, "") == "true"


def _path(parts):
    from agentic_core.config import data_path
    return data_path(*parts)


def _write_0600(p, data: bytes) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(p.name + f".{secrets.token_hex(4)}.tmp")
    fd = os.open(str(tmp), os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0), 0o600)
    try:
        os.write(fd, data)
    finally:
        os.close(fd)
    os.replace(tmp, p)
    try:
        os.chmod(p, 0o600)
    except OSError:                                             # Windows: the ACL of data/ is the store's (W1517)
        pass


def _fernet():
    from cryptography.fernet import Fernet
    kp = _path(KEY_FILE)
    if not kp.exists():
        _write_0600(kp, Fernet.generate_key())
    return Fernet(kp.read_bytes().strip())


def _sealed() -> Dict[str, Any]:
    from agentic_core.config import read_json_strict
    return read_json_strict(_path(SEALED_FILE), {}, dict)


def set_key(peer_id: Any, *, terminal_check=None) -> str:
    """The Owner's act at the terminal: a new webhook key for a current peer, returned ONCE (shown to the Owner, kept
    only sealed). Refused anywhere but one terminal, outside an agent session."""
    from agentic_core.config import store_lock
    from agentic_core.interop import peers
    from agentic_core.mcp import grants
    why = (terminal_check or grants.terminal_refusal)()
    if why:
        raise checkout.Refused(f"refused: {why}", 403)
    if peers.peer(peer_id) is None:
        raise checkout.Refused("refused: no current peer by that id", 404)
    secret = secrets.token_urlsafe(32)
    sp = _path(SEALED_FILE)
    sp.parent.mkdir(parents=True, exist_ok=True)
    with store_lock(sp):
        d = _sealed()
        d[peer_id] = {"sealed": _fernet().encrypt(secret.encode("ascii")).decode("ascii"), "made_at": checkout.stamp()}
        _write_0600(sp, json.dumps(d, indent=2, sort_keys=True).encode("utf-8"))
    return secret


def _key_of(peer_id: str) -> Optional[bytes]:
    row = _sealed().get(peer_id)
    if not isinstance(row, dict) or not isinstance(row.get("sealed"), str):
        return None
    try:
        return _fernet().decrypt(row["sealed"].encode("ascii"))
    except Exception:                                           # noqa: BLE001 - a key that does not open is no key
        return None


def signature(key: bytes, event_id: str, timestamp: str, body: bytes) -> str:
    mac = hmac.new(key, event_id.encode("ascii") + b"." + timestamp.encode("ascii") + b"." + body, hashlib.sha256)
    return "v1," + base64.b64encode(mac.digest()).decode("ascii")


def receive(peer_id: Any, headers: Mapping[str, str], body: bytes) -> Dict[str, Any]:
    """One inbound event verified and recorded, or Refused (nothing recorded)."""
    from agentic_core.interop import peers, stop
    if not _on():
        raise checkout.Refused(OFF, 503)
    h = {str(k).lower(): str(v) for k, v in (headers or {}).items()}
    r = peers.peer(peer_id)
    if r is None:
        raise checkout.Refused("refused: no current peer by that id", 403)
    if peers.state_of(r) in ("revoked", "suspended", "degraded"):
        raise checkout.Refused(f"refused: the peer is {peers.state_of(r)}", 403)
    why = stop.refusal(peer=peer_id, protocol=PROTOCOL)
    if why:
        raise checkout.Refused(why, 423)
    key = _key_of(peer_id)
    if key is None:
        raise checkout.Refused("refused: this peer has no webhook key (the Owner's act at the terminal)", 403)
    eid, ts, sig = h.get("webhook-id", ""), h.get("webhook-timestamp", ""), h.get("webhook-signature", "")
    if not NONCE.match(eid) or not re.fullmatch(r"[0-9]{1,12}", ts):
        raise checkout.Refused("refused: an event carries webhook-id and webhook-timestamp", 400)
    t = checkout.now()
    try:
        at = datetime.datetime.fromtimestamp(int(ts), datetime.timezone.utc)
    except (ValueError, OverflowError, OSError):             # review 1 of G35: a far instant is refused, not a crash
        raise checkout.Refused("refused: the event's timestamp is outside the 5-minute window", 401) from None
    from agentic_core.interop.commerce import safety         # G36 (W3330): the one set of checks
    if not safety.fresh(at, t, WINDOW):
        raise checkout.Refused("refused: the event's timestamp is outside the 5-minute window", 401)
    if not isinstance(body, (bytes, bytearray)):
        raise checkout.Refused("refused: the event's body is bytes", 400)
    if not safety.verify_hmac(key, eid.encode("ascii") + b"." + ts.encode("ascii") + b"." + bytes(body), sig):
        raise checkout.Refused("refused: the event's signature does not verify", 401)
    with checkout.lock():
        d = checkout.read()
        seen = d["webhook_nonces"]
        for n, row in list(seen.items()):
            a = checkout._parse((row or {}).get("at"))
            if a is None or t - a > KEEP_NONCES:
                del seen[n]
        nk = hashlib.sha256(f"{peer_id}\n{eid}".encode("utf-8")).hexdigest()
        if nk in seen:
            raise checkout.Refused(REPLAYED, 409)
        ev = types.parse_json(bytes(body))
        if not isinstance(ev, dict) or set(ev) - {"type", "mode", "order_id", "data"} or ev.get("type") not in EVENT_TYPES:
            raise checkout.Refused("refused: an event is {type, mode, order_id, data} of a known type", 422)
        why = peers.trust_refusal(peers.peer(peer_id), PROTOCOL, ev["type"])
        if why:
            raise checkout.Refused(why, 403)
        o = d["orders"].get(ev.get("order_id")) if isinstance(ev.get("order_id"), str) else None
        if not isinstance(o, dict):
            raise checkout.Refused("refused: no order has that id", 404)
        modes.same_mode(ev, o)
        rec = {"at": checkout.stamp(t), "peer": peer_id, "type": ev["type"], "mode": ev["mode"], "order_id": o["id"]}
        seen[nk] = rec
        checkout.write(d)
    return {**rec, "moved": "nothing: an event is a record a person reads", "compat": types.COMPAT}


# ── G73 (FU-2888, P17.42): mounted on the protocol listener, behind the peer signature and the admission order ──────
class _Call:
    """The webhook's parsed request for @admitted: its operation is the event's type (read, nothing run)."""
    entity = None
    job_kind = None

    def __init__(self, operation: Optional[str], client_key: Optional[str], digest: Optional[str],
                 error: Optional[str] = None) -> None:
        self.operation, self.client_key, self.digest, self.error = operation, client_key, digest, error

    def error_answer(self, error: str):
        from starlette.responses import JSONResponse
        return JSONResponse({"detail": error}, status_code=400)

    def refusal(self, status: int, code: str, text: str, retry_after: Optional[int] = None):
        from starlette.responses import JSONResponse
        headers = {"Retry-After": str(retry_after)} if retry_after else None
        return JSONResponse({"detail": text}, status_code=status, headers=headers)


def parse_call(req: Any, body: bytes) -> _Call:
    """The event's type read from its body (strict JSON, bounded by the listener), so the admission order is asked for
    exactly that operation. Anything else is answered 400 and nothing is admitted."""
    from agentic_core.interop.admit import body_digest
    try:
        ev = types.parse_json(bytes(body or b""))
    except Exception:                                           # noqa: BLE001 - not an event: nothing admitted
        ev = None
    t = ev.get("type") if isinstance(ev, dict) else None
    if t not in EVENT_TYPES:
        return _Call(None, None, None, error="refused: an event is {type, mode, order_id, data} of a known type")
    return _Call(t, req.headers.get("webhook-id"), body_digest(bytes(body)))


@admitted(PROTOCOL, parse_call)
async def webhook_route(request, identity, body, admission=None, call=None):
    """POST /interop/v1/commerce/webhook: admitted, then revalidated and received (a record; nothing moves)."""
    from starlette.responses import JSONResponse
    from agentic_core.interop import admit as AD
    pid = (identity or {}).get("peer_id")
    try:
        rec = AD.run(admission, lambda: receive(pid, dict(request.headers), bytes(body)), presented_peer=pid)
    except AD.Refused as r:
        return JSONResponse({"detail": f"refused at {r.step}"}, status_code=r.status)
    except checkout.Refused as r:
        return JSONResponse({"detail": str(r)}, status_code=r.status)
    except modes.Refused as r:
        return JSONResponse({"detail": str(r)}, status_code=422)
    return JSONResponse(rec)


def routes(environ: Any = None) -> list:
    """The webhook's route for the listener app: NONE unless COMMERCE_WEBHOOKS is exactly "true"."""
    env = os.environ if environ is None else environ
    if str(env.get(SWITCH) or "") != "true":
        return []
    from starlette.routing import Route
    from agentic_core.interop.listener_app import peer_checked
    return [Route(ROUTE, peer_checked(webhook_route), methods=["POST"])]
