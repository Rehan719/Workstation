"""W3302 (AP-03, P17.3; merged round G13) - THE ONE LIST OF APPROVED OUTSIDE CALLERS, and their keys.

THE ONE LIST (OD-P2b, decision C8 of 11 Dec: "one list at the Owner's terminal"). Every outside caller of a protocol
listener, and every remote MCP client MCP-B03 will issue a token to, is a record here and nowhere else: G10 built no
list of its own, and MCP-B03 asks mcp_client_listed() instead of keeping one.

THE ONE LEDGER (integration I6). A peer is a record of kind KIND ("protocol_peer") in the one grant and delegation
ledger, agentic_core/mcp/grants.py's data_path("mcp", "grants.json"), written under its store_lock with an atomic
write. No second store of callers exists. A record is never deleted: revoking it marks it, and an erasure of its
account marks it too (grants.erase_person reads account_id on every record).

A record: {id ("peer-" + 32 hex, server-made), kind, peer_kind ("protocol_peer" | "mcp_client"), label (screened),
protocols, entities (vsb ids, each owned by the account that listed it), methods, account_id, signin_mode, made_at,
made_at_terminal: true, made_by "the Owner at the terminal", note "who typed it is not verified by the application",
keys [{key_id, public_key "ed25519:<base64 of the 32 raw bytes>", made_at, expires_at (at most 90 days),
revoked_at}], revoked_at}.

KEYS. issue_key() makes an Ed25519 key pair, keeps ONLY the public key, and hands the private key back to its caller
once: the Owner's terminal command prints it once (agentic_core/interop/__main__.py). The server holds no secret
that can sign as a peer; a private key is never written, logged or answered by anything here. A key is rotated by
issuing a new one with rotate=True (the old ones are revoked in the same write) and revoked by revoke_key();
both only at the Owner's terminal. No product, tool or loop path imports the writers (a static guard); the terminal's
checks (a contained process, an agent session, stdin, stdout and stderr not one terminal, the typed confirmation) are
__main__'s, as grants.make's are mcp/__main__'s.

A PEER'S SCOPE IS A CEILING, NEVER A PERMISSION (decision C6: no standing permissions). Listing a peer, and its
methods, lets nothing happen by itself: every act a peer asks for is a person's exact approval, once, for at most 24
hours, which peer_auth.authorize_peer() refuses until the round that serves the act builds it.

Nothing here listens, connects, launches or reaches a model."""
from __future__ import annotations

import base64
import datetime
import hmac
import re
import secrets
from typing import Any, Dict, List, Optional, Tuple

KIND = "protocol_peer"
PEER_KINDS = ("protocol_peer", "mcp_client")
#  the namespaces a caller may be listed for (compatibility register rows that take an inbound caller)
PROTOCOLS = ("A2A", "AG_UI", "ACP_CLIENT", "MCP")
#  review 1 of G13: the namespaces a protocol LISTENER serves. A remote MCP client (peer_kind mcp_client, listed for
#  MCP only) and a caller listed for MCP alone are callers of MCP-B03's token door, never of a listener: a key issued
#  to one of them is refused there (listener_caller), so the one list never mixes MCP's callers into the listeners'
LISTENER_PROTOCOLS = ("A2A", "AG_UI", "ACP_CLIENT")
#  review 1 of G13: the Ed25519 points of small order (the y coordinate, the sign bit apart): a "public key" among
#  them verifies a forged signature (R the identity, S zero) for many messages, so key_lookup never answers one;
#  nor any encoding whose y is not below the field's prime (a non-canonical encoding)
_P25519 = 2 ** 255 - 19
_Y8 = 0x7a03ac9277fdc74ec6cc392cfa53202a0f67100d760b3cba4fd84d3d706a17c7
SMALL_ORDER_Y = frozenset({0, 1, _P25519 - 1, _Y8, _P25519 - _Y8})
MAX_KEY_DAYS = 90
MADE_BY = "the Owner at the terminal"
NOTE = "issued at the terminal; who typed it is not verified by the application"
PEER_ID = re.compile(r"^peer-[0-9a-f]{32}\Z")
KEY_ID = re.compile(r"^key-[0-9a-f]{16}\Z")
LABEL = re.compile(r"^[A-Za-z][A-Za-z0-9 ._-]{0,39}\Z")
METHOD = re.compile(r"^[a-z][a-z0-9_./-]{0,63}\Z")
ENTITY = re.compile(r"^vsb-[0-9a-f]{10}\Z")
PUBLIC_PREFIX = "ed25519:"
ID_SCREEN = re.compile(r"[@:/\\]|https?|www\.", re.I)


class Refused(ValueError):
    """A fixed sentence naming why; never a name, a key or a path."""


def _now() -> datetime.datetime:
    return datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0)


def _stamp(t: datetime.datetime) -> str:
    return t.strftime("%Y-%m-%dT%H:%M:%SZ")


def _parse(s: Any) -> Optional[datetime.datetime]:
    try:
        return datetime.datetime.strptime(str(s), "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=datetime.timezone.utc)
    except ValueError:
        return None


def _ledger():
    from agentic_core.mcp import grants
    return grants


def rows() -> List[Dict[str, Any]]:
    """Every peer record, revoked ones included (StoreUnavailable when the ledger cannot be read whole)."""
    return [r for r in _ledger().read() if r.get("kind") == KIND]


def _list(value: Any, pattern: "re.Pattern[str]", what: str, allowed: Optional[Tuple[str, ...]] = None,
          empty_ok: bool = True) -> List[str]:
    if isinstance(value, str):
        value = [v.strip() for v in value.split(",") if v.strip()]
    if not isinstance(value, (list, tuple)) or (not value and not empty_ok):
        raise Refused(f"refused: {what} is a list" + ("" if empty_ok else " of at least one"))
    out: List[str] = []
    for v in value:
        if not isinstance(v, str) or not pattern.match(v) or (allowed is not None and v not in allowed):
            raise Refused(f"refused: not a {what} this list takes")
        if v not in out:
            out.append(v)
    return sorted(out)


def add(label: Any, peer_kind: Any, protocols: Any, entities: Any = (), methods: Any = (),
        account: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """List one outside caller (the terminal's checks are the caller's: __main__ peers add). Refused: a label that is
    not a plain short name, a kind or protocol not offered, an entity the account does not own (the same rule as an
    entity grant: grants.scope_allowed, is_owner, never may()), and with sign-in on an account that is not an
    administrator. The record carries no key: key issue makes one. Returns the record."""
    from agentic_core.auth import owner_ids
    from agentic_core.config import atomic_write_json, read_json_strict, store_lock
    grants = _ledger()
    if not isinstance(label, str) or not LABEL.match(label) or ID_SCREEN.search(label):
        raise Refused("refused: a label is a plain name of 1 to 40 letters, digits, spaces, dots, dashes or "
                      "underscores (no address, host or path)")
    if peer_kind not in PEER_KINDS:
        raise Refused(f"refused: a caller is one of {', '.join(PEER_KINDS)}")
    protos = _list(protocols, re.compile(r"^[A-Z][A-Z_0-9]{1,20}\Z"), "protocol", PROTOCOLS, empty_ok=False)
    if peer_kind == "mcp_client" and protos != ["MCP"]:
        raise Refused("refused: a remote MCP client is listed for MCP only")
    ents = _list(entities, ENTITY, "entity id")
    meths = _list(methods, METHOD, "method name")
    on = grants.signin_mode() == "on"
    if on and not (isinstance(account, dict) and account.get("role") == "admin"):
        raise Refused("refused: with sign-in on, a caller is listed by an administrator's account named at the "
                      "terminal")
    for vid in ents:
        why = grants.scope_allowed("entity", vid, account)
        if why:
            raise Refused("refused: an entity is in a caller's scope only when the listing account owns it")
    rec = {"id": "peer-" + secrets.token_hex(16), "kind": KIND, "peer_kind": peer_kind, "label": label,
           "protocols": protos, "entities": ents, "methods": meths,
           "account_id": owner_ids.account_id_of(account) if on else None, "signin_mode": grants.signin_mode(),
           "made_at": _stamp(_now()), "made_at_terminal": True, "made_by": MADE_BY, "note": NOTE, "keys": [],
           "revoked_at": None}
    p = grants.ledger_path()
    with store_lock(p):
        ledger = read_json_strict(p, list, expect=list)
        ledger.append(rec)
        atomic_write_json(p, ledger)
    return rec


def _mutate(peer_id: Any, change) -> Any:
    from agentic_core.config import atomic_write_json, read_json_strict, store_lock
    if not isinstance(peer_id, str) or not PEER_ID.match(peer_id):
        raise Refused("refused: no caller by that id")
    grants = _ledger()
    p = grants.ledger_path()
    with store_lock(p):
        ledger = read_json_strict(p, list, expect=list)
        hit = [r for r in ledger if isinstance(r, dict) and r.get("kind") == KIND and r.get("id") == peer_id]
        if not hit:
            raise Refused("refused: no caller by that id")
        out = change(hit[0])
        atomic_write_json(p, ledger)
    return out


def revoke(peer_id: Any) -> Dict[str, Any]:
    """Mark the caller and every key of it revoked (never deleted). The next request it signs is refused."""
    def change(r: Dict[str, Any]) -> Dict[str, Any]:
        if r.get("revoked_at"):
            raise Refused("refused: that caller is already revoked")
        t = _stamp(_now())
        r["revoked_at"] = t
        for k in r.get("keys") or []:
            if isinstance(k, dict) and not k.get("revoked_at"):
                k["revoked_at"] = t
        return dict(r)
    return _mutate(peer_id, change)


def issue_key(peer_id: Any, days: Any = MAX_KEY_DAYS, rotate: bool = False) -> Tuple[Dict[str, Any], str]:
    """Make an Ed25519 key pair for a listed caller. Only the public key is written; the private key (PKCS#8 PEM) is
    returned to the caller ONCE and kept nowhere. rotate=True revokes the caller's other keys in the same write.
    Refused: a revoked caller, days out of 1..MAX_KEY_DAYS."""
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric import ed25519
    if isinstance(days, bool) or not isinstance(days, int) or not 1 <= days <= MAX_KEY_DAYS:
        raise Refused(f"refused: a key lasts 1 to {MAX_KEY_DAYS} days")
    private = ed25519.Ed25519PrivateKey.generate()
    public = private.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    now = _now()
    key = {"key_id": "key-" + secrets.token_hex(8), "public_key": PUBLIC_PREFIX + base64.b64encode(public).decode(),
           "made_at": _stamp(now), "expires_at": _stamp(now + datetime.timedelta(days=days)), "revoked_at": None}

    def change(r: Dict[str, Any]) -> Dict[str, Any]:
        if r.get("revoked_at"):
            raise Refused("refused: that caller is revoked; list it again to issue a key")
        keys = r.setdefault("keys", [])
        if rotate:
            for k in keys:
                if isinstance(k, dict) and not k.get("revoked_at"):
                    k["revoked_at"] = key["made_at"]
        keys.append(key)
        return dict(key)
    out = _mutate(peer_id, change)
    pem = private.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                serialization.NoEncryption()).decode("ascii")
    del private
    return out, pem


def revoke_key(peer_id: Any, key_id: Any) -> Dict[str, Any]:
    """Mark one key of a caller revoked (never deleted)."""
    if not isinstance(key_id, str) or not KEY_ID.match(key_id):
        raise Refused("refused: no such key")

    def change(r: Dict[str, Any]) -> Dict[str, Any]:
        for k in r.get("keys") or []:
            if isinstance(k, dict) and k.get("key_id") == key_id:
                if k.get("revoked_at"):
                    raise Refused("refused: that key is already revoked")
                k["revoked_at"] = _stamp(_now())
                return dict(k)
        raise Refused("refused: no such key")
    return _mutate(peer_id, change)


def _current(r: Dict[str, Any], now: datetime.datetime) -> bool:
    if r.get("revoked_at") or r.get("kind") != KIND or not PEER_ID.match(str(r.get("id") or "")):
        return False
    grants = _ledger()
    if r.get("signin_mode") != grants.signin_mode():               # listed in another sign-in mode: not this caller
        return False
    if grants.signin_mode() == "on":                               # the listing account re-read at every request
        acct = grants._account_by_id(r.get("account_id"))
        if not (isinstance(acct, dict) and acct.get("role") == "admin"):
            return False
    return True


def key_lookup(key_id: Any, now: Optional[datetime.datetime] = None) -> Optional[Tuple[Dict[str, Any], bytes]]:
    """(the caller's record, the 32 raw public-key bytes) for a current key of a current caller, else None. Every key
    id in the ledger is compared in constant time (hmac.compare_digest), with no early exit, so the time taken does not
    say how much of an id matched. A ledger not read whole finds nothing."""
    if not isinstance(key_id, str) or not KEY_ID.match(key_id):
        return None
    now = now or _now()
    try:
        recs = rows()
    except Exception:                                    # noqa: BLE001 - a ledger not read whole lists nobody
        return None
    want = key_id.encode("ascii")
    found: Optional[Tuple[Dict[str, Any], Dict[str, Any]]] = None
    for r in recs:
        for k in r.get("keys") or []:
            if not isinstance(k, dict):
                continue
            if hmac.compare_digest(str(k.get("key_id") or "").encode("ascii", "replace"), want) and found is None:
                found = (r, k)
    if found is None:
        return None
    r, k = found
    exp = _parse(k.get("expires_at"))
    if not _current(r, now) or k.get("revoked_at") or exp is None or exp <= now:
        return None
    pub = str(k.get("public_key") or "")
    if not pub.startswith(PUBLIC_PREFIX):
        return None
    try:
        raw = base64.b64decode(pub[len(PUBLIC_PREFIX):], validate=True)
    except ValueError:
        return None
    return (dict(r), raw) if len(raw) == 32 and not weak_public_key(raw) else None


def weak_public_key(raw: Any) -> bool:
    """review 1 of G13: True for bytes that are no usable Ed25519 public key: not 32 bytes, a y coordinate not below
    the prime (non-canonical), or a point of small order (SMALL_ORDER_Y), which would verify forged signatures."""
    if not isinstance(raw, (bytes, bytearray)) or len(raw) != 32:
        return True
    y = int.from_bytes(bytes(raw), "little") & ((1 << 255) - 1)
    return y >= _P25519 or y in SMALL_ORDER_Y


def listener_caller(r: Any) -> bool:
    """review 1 of G13: a caller a protocol listener may answer: a protocol_peer listed for at least one namespace a
    listener serves (never a remote MCP client, nor a caller listed for MCP alone)."""
    return (isinstance(r, dict) and r.get("peer_kind") == KIND
            and bool(set(r.get("protocols") or []) & set(LISTENER_PROTOCOLS)))


def peer(peer_id: Any) -> Optional[Dict[str, Any]]:
    """A current caller's record by its id, else None."""
    if not isinstance(peer_id, str) or not PEER_ID.match(peer_id):
        return None
    try:
        recs = rows()
    except Exception:                                    # noqa: BLE001
        return None
    for r in recs:
        if r.get("id") == peer_id:
            return dict(r) if _current(r, _now()) else None
    return None


def mcp_client_listed(peer_id: Any) -> bool:
    """For MCP-B03 (decision C9): a remote MCP client gets a platform-issued token only when it is a current record of
    peer_kind mcp_client on this one list. B03 keeps no list of its own."""
    r = peer(peer_id)
    return bool(r and r.get("peer_kind") == "mcp_client")


def public_view(r: Dict[str, Any]) -> Dict[str, Any]:
    """What the terminal's list shows: ids, label, scope, dates and each key's id and dates (no key material)."""
    return {"id": r.get("id"), "peer_kind": r.get("peer_kind"), "label": r.get("label"),
            "protocols": r.get("protocols"), "entities": r.get("entities"), "methods": r.get("methods"),
            "made_at": r.get("made_at"), "revoked_at": r.get("revoked_at"),
            "keys": [{"key_id": k.get("key_id"), "made_at": k.get("made_at"), "expires_at": k.get("expires_at"),
                      "revoked_at": k.get("revoked_at")} for k in r.get("keys") or [] if isinstance(k, dict)]}
