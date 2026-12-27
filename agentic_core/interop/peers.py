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

COUNTERPARTY TRUST (W3305, AP-06, P17.6; merged round G19). A record carries `state`, one of STATES, each change
appended to `state_history` with who and why (nothing deleted; a record listed before G19 has no state and reads as
discovered):
  discovered -> assessed      a person (assess): the record and its screens read
  assessed -> approved        a person's exact approval protocol.peer_approve (W2111 item 10: MEDIUM), claimed by
                              ops/approvals.py claim_exact over the peer, its protocols and its operations: TRUST IS
                              SCOPED, and admit() refuses this peer anything the approval does not name
  approved -> operational     COMPUTED, never stored: approved, the outbound switch PEER_OUTBOUND exactly "true", its
                              PERMITTED_USE row admitted (none can be before P17.38, so nothing is operational in this
                              tree) and its health answered within HEALTH_WINDOW
  -> degraded                 COMPUTED AND KEPT: FAILS_TO_DEGRADE failures within FAIL_WINDOW (10 minutes); it never
                              recovers by itself: only a person's review moves it back to approved
  -> suspended                a person, or the scoped stop (stop.py)
  -> revoked                  a person (or peers revoke at the terminal); every record and key is kept
A model, a loop principal, a peer, the biobus or any machine is never a person here (capability_lifecycle's test,
decided_by_a_person, and approvals.MACHINE_NAMES). Degraded and suspended refuse new work; revoked refuses everything.
Every state is mapped onto OS-01's lifecycle (capability_lifecycle.PEER_LIFECYCLE).

PEER MATERIAL. What a peer says of itself (an Agent Card, an ACP initialize, a feed's text) is kept as data class
peer_material (agentic_core/ai/data_class.py): shown only fenced (data_class.peer_fenced), never trusted, never sent
onward and never given to a model; a peer's claimed name is a label, never an identity (its id is).

THE OWNER'S SIGNATURE (G84, FU-2924; the Owner's ruling of 2026-12-12 on FU-2453). A caller is admitted - a key it
signs with is found (key_lookup), or it is a listed MCP client (mcp_client_listed) - only while its record carries the
Owner's signature (owner_signature) over its ADMISSION: the canonical fields that let a caller in (ADMISSION_FIELDS: its
id, kind, protocols, entities, methods, listing account and sign-in mode, and each key's id, public key and expiry),
verified with owner_signing.verify_record against the pinned key (docs/OWNER_SIGNING_KEY.json). An edit of the ledger
outside the terminal (a key or a protocol added, an expiry moved) changes the admission, so the signature no longer
verifies and the caller is refused (fail closed, an additional refusal only). A revocation or a person's trust move
only narrows, so it needs no new signature; a key issued or rotated does (the Owner signs again: `peers sign-digest`,
`peers signature`). The signature is the Owner's, made on their laptop by the one key kept there; nothing here holds a
private key.

REVOCATION IS DURABLE (G94). Every revocation of a peer or of a key of it, whoever makes it (the terminal, a trust move,
a rotation, an erasure), is appended to the append-only record of interop/revocations.py BEFORE this ledger is written,
and every read here (rows(), _mutate()) puts the record's marks back on: an older copy of the ledger put back, or a mark
edited out of it, re-admits nobody. A record that is not whole (an emptied one too) makes nobody current; a peer or a
key can still be revoked, and a peer suspended, while it is so (_mutate's narrowing; G99's fix run).

A MESH PEER (G94, W3311, P17.12): another of the Owner's own instances. set_mesh() records its own public key and the
sealed pre-shared key (interop/mesh_private.py, reached from the terminal only), and trust_refusal() refuses it
everything while the private mesh is off (MESH_PRIVATE, P17.39's gate).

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
#  G73 (FU-2888, P17.42): ACP_COMMERCE, a commerce platform's peer whose signed webhooks the listener receives (inbound
#  only, COMMERCE_WEBHOOKS off); its trust names ACP_COMMERCE and each event type it may send (webhooks.receive)
PROTOCOLS = ("A2A", "AG_UI", "ACP_CLIENT", "MCP", "ACP_COMMERCE")
#  review 1 of G13: the namespaces a protocol LISTENER serves. A remote MCP client (peer_kind mcp_client, listed for
#  MCP only) and a caller listed for MCP alone are callers of MCP-B03's token door, never of a listener: a key issued
#  to one of them is refused there (listener_caller), so the one list never mixes MCP's callers into the listeners'
LISTENER_PROTOCOLS = ("A2A", "AG_UI", "ACP_CLIENT", "ACP_COMMERCE")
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
#  G95 (P14.10, OD-R3): where a remote MCP client is sent back to, and the web origins it calls from, each EXACT (no
#  pattern, query, fragment or user part): https, or http on a loopback literal only (never a name such as localhost)
_AT = r"(?:https://[a-z0-9](?:[a-z0-9.-]{0,251}[a-z0-9])?|http://(?:127\.0\.0\.1|\[::1\]))(?::[1-9][0-9]{0,4})?"
REDIRECT = re.compile(r"^" + _AT + r"/[A-Za-z0-9._~/-]{0,200}\Z")
ORIGIN = re.compile(r"^" + _AT + r"\Z")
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
    """Every peer record, revoked ones included, with every durable revocation on it (G94: revocations.py), whatever the
    ledger's own marks say. StoreUnavailable when the ledger or the revocation record cannot be read whole."""
    from agentic_core.interop import revocations
    marks = revocations.marks()
    return [revocations.overlay(r, marks) for r in _ledger().read() if r.get("kind") == KIND]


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
        account: Optional[Dict[str, Any]] = None, redirect_uris: Any = (), origins: Any = ()) -> Dict[str, Any]:
    """List one outside caller (the terminal's checks are the caller's: __main__ peers add). Refused: a label that is
    not a plain short name, a kind or protocol not offered, an entity the account does not own (the same rule as an
    entity grant: grants.scope_allowed, is_owner, never may()), and with sign-in on an account that is not an
    administrator. G95: a remote MCP client may be listed with the exact redirect addresses and origins it uses (without
    both, no token is ever issued to it); no other caller has either. The record carries no key: key issue makes one.
    Returns the record."""
    from agentic_core.auth import owner_ids
    from agentic_core.config import store_lock
    from agentic_core.interop import ledger_ends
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
    back = _list(redirect_uris, REDIRECT, "redirect address")
    froms = _list(origins, ORIGIN, "web origin")
    if peer_kind != "mcp_client" and (back or froms):
        raise Refused("refused: only a remote MCP client is listed with redirect addresses and origins")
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
           "revoked_at": None, **({"redirect_uris": back, "origins": froms} if back or froms else {})}
    p = grants.ledger_path()
    with store_lock(p):
        ledger = ledger_ends.load(p)
        ledger.append(rec)
        ledger_ends.save(p, ledger)
    return rec


def _mutate(peer_id: Any, change, *, narrowing: bool = False) -> Any:
    """One change to one peer, under the ledger's lock. narrowing=True is said only by a change that can but revoke or
    suspend: a damaged revocation record then does not keep a person from it (review 1's rule for a stop)."""
    from agentic_core.config import store_lock
    from agentic_core.interop import ledger_ends
    from agentic_core.interop import revocations
    if not isinstance(peer_id, str) or not PEER_ID.match(peer_id):
        raise Refused("refused: no caller by that id")
    grants = _ledger()
    p = grants.ledger_path()
    with store_lock(p):
        ledger = ledger_ends.load(p)
        hit = [r for r in ledger if isinstance(r, dict) and r.get("kind") == KIND and r.get("id") == peer_id]
        if not hit:
            raise Refused("refused: no caller by that id")
        #  G94: the durable marks first (a rolled-back record is revoked here too), and every revocation this change
        #  makes appended to the revocation record BEFORE the ledger says it
        #  G99 fix run: over a damaged record a narrowing change is marked in the ledger alone (nobody is current until
        #  the repair, and the next write after it appends the mark); every other change is refused, nothing written
        ledger_only = narrowing and revocations.damaged()
        if not ledger_only:
            revocations.overlay(hit[0], revocations.marks())
        out = change(hit[0])
        if not ledger_only:
            revocations.keep(ledger)
        ledger_ends.save(p, ledger, moving=peer_id)     # G99 (FU-3056): a held state, and the way out of it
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
    return _mutate(peer_id, change, narrowing=True)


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
        if r.get("mesh") is not None:
            raise Refused("refused: a mesh peer's key is the other instance's own (mesh join); none is issued here")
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
    return _mutate(peer_id, change, narrowing=True)


def set_mesh(peer_id: Any, public_key: Any, mark: Dict[str, Any], days: Any) -> Dict[str, Any]:
    """G94 (W3311, P17.12) - the Owner, at the terminal, makes a listed peer a mesh peer: the OTHER instance's own public
    key (its id read from its bytes) becomes the peer's one current key, any other is revoked in the same write, and
    the sealed pre-shared key is kept (mesh_private.join makes the mark). Refused: a peer with no endpoint yet (its URL
    first), not an A2A protocol peer, a key that is no usable Ed25519 key, one revoked before, or one any other record
    carries. Listing the same current key again only replaces the pre-shared key; its expiry does not move.
    Batch 3 landing (G94 on G84): a join that lists a new key changes the peer's ADMISSION, so the Owner's signature no
    longer verifies and the peer is refused until the Owner signs it again (peers sign-digest, peers signature); the
    mesh's own gate (MESH_PRIVATE, P17.39) and its pre-shared key are asked for besides, never instead."""
    from agentic_core.interop import mesh_private, revocations
    if isinstance(days, bool) or not isinstance(days, int) or not 1 <= days <= MAX_KEY_DAYS:
        raise Refused(f"refused: a key lasts 1 to {MAX_KEY_DAYS} days")
    s = public_key if isinstance(public_key, str) and public_key.startswith(PUBLIC_PREFIX) else ""
    try:
        raw = base64.b64decode(s[len(PUBLIC_PREFIX):], validate=True)
    except ValueError:
        raw = b""
    if weak_public_key(raw):
        raise Refused("refused: that is no usable Ed25519 public key (ed25519:<base64>, as mesh identity prints it)")
    kid, fp = mesh_private.key_id_of(raw), revocations.key_digest(public_key)
    if fp in revocations.marks().pubs:
        raise Refused("refused: that key was revoked; the other instance makes a new one")
    for r in rows():
        for k in r.get("keys") or []:
            if isinstance(k, dict) and revocations.key_digest(k.get("public_key")) == fp and r.get("id") != peer_id:
                raise Refused("refused: another caller on the list has that key")
    now = _now()

    def change(r: Dict[str, Any]) -> Dict[str, Any]:
        if r.get("revoked_at"):
            raise Refused("refused: that caller is revoked")
        if r.get("peer_kind") != KIND or "A2A" not in (r.get("protocols") or []):
            raise Refused("refused: a mesh peer is a protocol peer listed for A2A")
        if not isinstance(r.get("endpoint"), dict):
            raise Refused("refused: record the peer's URL first (peers endpoint)")
        keys = r.setdefault("keys", [])
        held = None
        for k in keys:
            if not isinstance(k, dict) or k.get("revoked_at"):
                continue
            if revocations.key_digest(k.get("public_key")) == fp:
                held = k
            else:
                k["revoked_at"] = _stamp(now)
        if held is not None and (_parse(held.get("expires_at")) or now) <= now:
            raise Refused("refused: that key's days have passed; the other instance makes a new one")
        if held is None:
            keys.append({"key_id": kid, "public_key": PUBLIC_PREFIX + base64.b64encode(raw).decode("ascii"),
                         "made_at": _stamp(now), "expires_at": _stamp(now + datetime.timedelta(days=days)),
                         "revoked_at": None})
        r["mesh"] = dict(mark)
        return dict(r)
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
    if not owner_signed(r):                              # G84 (FU-2924): the Owner's signature over its admission
        return None
    pub = str(k.get("public_key") or "")
    if not pub.startswith(PUBLIC_PREFIX):
        return None
    try:
        raw = base64.b64decode(pub[len(PUBLIC_PREFIX):], validate=True)
    except ValueError:
        return None
    return (dict(r), raw) if len(raw) == 32 and not weak_public_key(raw) else None


ADMISSION_KIND = "protocol-peer-admission"
ADMISSION_FIELDS = ("id", "kind", "peer_kind", "protocols", "entities", "methods", "account_id", "signin_mode")
KEY_ADMISSION_FIELDS = ("key_id", "public_key", "expires_at")


def admission(r: Dict[str, Any]) -> Dict[str, Any]:
    """G84 (FU-2924) - what the Owner's signature on a caller's record covers: the fields that admit it."""
    keys = [{f: k.get(f) for f in KEY_ADMISSION_FIELDS} for k in (r.get("keys") or []) if isinstance(k, dict)]
    return {"admission": ADMISSION_KIND, **{f: r.get(f) for f in ADMISSION_FIELDS}, "keys": keys}


def admission_digest(r: Dict[str, Any]) -> str:
    """The 64-hex digest the Owner signs on their laptop for this caller's admission (owner_signing.signing_digest)."""
    from agentic_core import owner_signing
    return owner_signing.signing_digest(admission(r))


def owner_signed(r: Any) -> bool:
    """Whether the record carries the Owner's signature, by the pinned key, over its admission as it stands now."""
    if not isinstance(r, dict):
        return False
    from agentic_core import owner_signing
    return owner_signing.verify_record({**admission(r), "signature": r.get("owner_signature")})


def set_owner_signature(peer_id: Any, signature: Any) -> Dict[str, Any]:
    """The Owner's signature over a caller's admission, typed back at the terminal (__main__ peers signature): verified
    against the pinned key before it is written; refused, nothing changed, when it does not verify."""
    sig = str(signature or "").strip().lower()

    def change(r: Dict[str, Any]) -> Dict[str, Any]:
        if not owner_signed({**r, "owner_signature": sig}):
            raise Refused("refused: the signature is not the Owner's pinned key's over this caller's admission as it "
                          "stands; nothing was changed")
        r["owner_signature"] = sig
        return dict(r)
    return _mutate(peer_id, change)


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
    return bool(r and r.get("peer_kind") == "mcp_client" and owner_signed(r))      # G84 (FU-2924)


def public_view(r: Dict[str, Any]) -> Dict[str, Any]:
    """What the terminal's list shows: ids, label, scope, dates and each key's id and dates (no key material)."""
    return {"id": r.get("id"), "peer_kind": r.get("peer_kind"), "label": r.get("label"),
            "protocols": r.get("protocols"), "entities": r.get("entities"), "methods": r.get("methods"),
            "made_at": r.get("made_at"), "revoked_at": r.get("revoked_at"), "state": state_of(r),
            "keys": [{"key_id": k.get("key_id"), "made_at": k.get("made_at"), "expires_at": k.get("expires_at"),
                      "revoked_at": k.get("revoked_at")} for k in r.get("keys") or [] if isinstance(k, dict)]}


# ── W3305 (AP-06, P17.6; merged round G19): the counterparty trust lifecycle ────────────────────────────────────────
STATES = ("discovered", "assessed", "approved", "operational", "degraded", "suspended", "revoked")
STORED = ("discovered", "assessed", "approved", "degraded", "suspended", "revoked")
APPROVE_ACTION = "protocol.peer_approve"
OUTBOUND_SWITCH = "PEER_OUTBOUND"
FAILS_TO_DEGRADE = 5
FAIL_WINDOW = datetime.timedelta(minutes=10)
HEALTH_WINDOW = datetime.timedelta(minutes=10)
WORKING = ("approved", "operational")
#  the moves a person makes (to: the states it may come from); approve is its own act (approve() below)
MOVES = {"assessed": ("discovered",), "approved": ("degraded", "suspended"), "suspended": ("discovered", "assessed",
         "approved", "degraded"), "revoked": ("discovered", "assessed", "approved", "degraded", "suspended")}
METADATA_KEEP = 10
METADATA_CAP = 8192


def person_refusal(by: Any, terminal_check: Any = None) -> Optional[str]:
    """Why `by` is not a person who may decide this now, or None. With sign-in on: an administrator's account (re-read
    now; never a loop principal or a child). With sign-in off: the Owner at the terminal (G03's terminal check)."""
    from agentic_core import capability_lifecycle as CL
    from agentic_core.auth import core, loop_principals, owner_ids
    from agentic_core.ops import approvals
    if not CL.decided_by_a_person(by):
        return "refused: only a person decides a peer's trust (a model, a loop, a peer or a machine never does)"
    name = str(by.get("decided_by"))
    if name in approvals.MACHINE_NAMES or PEER_ID.match(name) or name.startswith(("peer", "biobus", "loop", "model")):
        return "refused: only a person decides a peer's trust (a model, a loop, a peer or a machine never does)"
    if _ledger().signin_mode() == "on":
        acct = owner_ids.account_by_id(by.get("account_id"))
        if not (isinstance(acct, dict) and acct.get("role") == "admin") or loop_principals.is_loop_principal(acct) \
                or core.is_child_account(acct):
            return "refused: with sign-in on, a peer's trust is decided by an administrator's own account"
        return None
    why = (terminal_check or _ledger().terminal_refusal)()
    if why:
        return "refused: with sign-in off, a peer's trust is decided by the Owner at the terminal (" + str(why) + ")"
    return None


def _move(r: Dict[str, Any], to: str, by: str, why: str) -> None:
    frm = stored_state(r)
    r.setdefault("state_history", []).append({"at": _stamp(_now()), "from": frm, "to": to, "by": str(by)[:120],
                                              "why": str(why or "")[:200]})
    r["state"] = to


def stored_state(r: Dict[str, Any]) -> str:
    if r.get("revoked_at"):
        return "revoked"
    s = r.get("state")
    return s if s in STORED else "discovered"


def _recent(stamps: Any, window: datetime.timedelta, now: datetime.datetime) -> int:
    n = 0
    for s in stamps or []:
        t = _parse(s)
        if t is not None and now - window <= t <= now:
            n += 1
    return n


def operational_facts(r: Dict[str, Any], now: Optional[datetime.datetime] = None) -> Dict[str, Any]:
    """The three facts operational is computed from, each read now."""
    import os
    now = now or _now()
    h = _parse(r.get("health_at"))
    #  docs/PERMITTED_USE.json has no type for a protocol peer until P17.38 adds one (admission false until then), so
    #  this fact is False in this tree and nothing is operational: no peer is ever sent anything
    return {"switch": os.environ.get(OUTBOUND_SWITCH) == "true", "permitted_use": permitted_use_admitted(r),
            "health": h is not None and now - HEALTH_WINDOW <= h <= now}


def permitted_use_admitted(r: Dict[str, Any]) -> bool:
    """The peer's PERMITTED_USE row admitted with the Owner's dated decision: none can be before P17.38. G149 (FU-2844): the
    register now has the type that describes a peer (ai/use_register.py PROTOCOL_PEER, peer_row), and this still answers
    False for every peer, a described or an admitted one too: admitting one is the Owner's outside engagement after
    launch, and the round that carries it out reads the row here."""
    return False


def state_of(r: Dict[str, Any], now: Optional[datetime.datetime] = None) -> str:
    """The state now: the stored one, degraded when the failures say so (kept by record_failure), operational only
    when computed so."""
    now = now or _now()
    s = stored_state(r)
    if s in WORKING and _recent(r.get("failures"), FAIL_WINDOW, now) >= FAILS_TO_DEGRADE:
        return "degraded"
    if s == "approved" and all(operational_facts(r, now).values()):
        return "operational"
    return s


def transition(peer_id: Any, to: Any, *, by: Any, why: str, terminal_check: Any = None) -> Dict[str, Any]:
    """A person's move of a peer (assess, review back to approved, suspend, revoke). Refused: not a person, a move not in
    MOVES (approval is approve()'s; degraded and operational are computed)."""
    if to not in MOVES:
        raise Refused("refused: a person moves a peer to assessed, approved (a review), suspended or revoked; approval "
                      "is protocol.peer_approve, and operational and degraded are computed")
    who = person_refusal(by, terminal_check)
    if who:
        raise Refused(who)

    def change(r: Dict[str, Any]) -> Dict[str, Any]:
        frm = state_of(r)
        frm = "approved" if frm == "operational" else frm           # operational is approved, computed further
        if frm not in MOVES[to] or (to == "approved" and not r.get("trust")):
            raise Refused(f"refused: a peer that is {frm} is not moved to {to}")
        #  the history names the role, never a person's name (an administrator's id is not kept in it)
        _move(r, to, "the Owner at the terminal" if _ledger().signin_mode() == "off" else "an administrator", why)
        if to == "approved":
            r["failures"] = []
        if to == "revoked" and not r.get("revoked_at"):
            t = _stamp(_now())
            r["revoked_at"] = t
            for k in r.get("keys") or []:
                if isinstance(k, dict) and not k.get("revoked_at"):
                    k["revoked_at"] = t
        return dict(r)
    return _mutate(peer_id, change, narrowing=to in ("suspended", "revoked"))


def approve(peer_id: Any, *, approval_id: Any, protocols: Any, operations: Any,
            executor: Any = "interop.peers") -> Dict[str, Any]:
    """assessed -> approved, on a person's exact approval protocol.peer_approve (MEDIUM) of this peer, these protocols
    and these operations (the trust's scope). Refused otherwise; nothing changed."""
    from agentic_core.ops import approvals
    protos = _list(protocols, re.compile(r"^[A-Z][A-Z_0-9]{1,20}\Z"), "protocol", PROTOCOLS, empty_ok=False)
    ops = _list(operations, METHOD, "method name", empty_ok=False)
    r = None
    try:
        r = [x for x in rows() if x.get("id") == peer_id]
    except Exception:                                   # noqa: BLE001
        r = None
    if not r or state_of(r[0]) != "assessed":
        raise Refused("refused: a peer is approved from assessed only (a person assesses it first)")
    args = {"peer_id": peer_id, "protocols": protos, "operations": ops}
    env = approvals.machine_environment()[0]
    try:
        ok = approvals.claim_exact({"action_id": APPROVE_ACTION, "targets": [peer_id], "args": args,
                                    "approval_id": approval_id,
                                    "digest": approvals.execution_digest(APPROVE_ACTION, [peer_id], args, env),
                                    "executor": executor})
    except approvals.Refused as x:
        raise Refused(f"refused: {x.code}: {x.reason}") from None
    who = (ok.get("approver") or {})

    def change(rec: Dict[str, Any]) -> Dict[str, Any]:
        if state_of(rec) != "assessed":
            raise Refused("refused: a peer is approved from assessed only")
        _move(rec, "approved", "a person's approval", f"protocol.peer_approve {approval_id}")
        rec["trust"] = {"protocols": protos, "operations": ops, "approval_id": approval_id, "at": _stamp(_now())}
        rec["approved_by"] = who.get("user_id")             # an account id (grants.NAMED_BY_ID: erasure marks it)
        rec["failures"] = []
        return dict(rec)
    return _mutate(peer_id, change)


def record_failure(peer_id: Any) -> Dict[str, Any]:
    """One failed exchange with a peer; FAILS_TO_DEGRADE within FAIL_WINDOW moves a working peer to degraded, kept until
    a person's review."""
    def change(r: Dict[str, Any]) -> Dict[str, Any]:
        now = _now()
        f = [x for x in (r.get("failures") or []) if isinstance(x, str)][-19:] + [_stamp(now)]
        r["failures"] = f
        if stored_state(r) in WORKING and _recent(f, FAIL_WINDOW, now) >= FAILS_TO_DEGRADE:
            _move(r, "degraded", "the failure count", f"{FAILS_TO_DEGRADE} failures within 10 minutes")
        return dict(r)
    return _mutate(peer_id, change)


def record_health(peer_id: Any) -> Dict[str, Any]:
    """A health exchange answered (one of operational's three facts)."""
    def change(r: Dict[str, Any]) -> Dict[str, Any]:
        r["health_at"] = _stamp(_now())
        return dict(r)
    return _mutate(peer_id, change)


def trust_refusal(r: Optional[Dict[str, Any]], protocol: Any, operation: Any, *, outbound: bool = False,
                  read_only: bool = False) -> Optional[str]:
    """For admit(): why this peer may not be used for this protocol and operation now, or None. Trust is scoped: the
    approval names the protocols and operations."""
    if r is None:
        return "refused: no current peer by that id"
    s = state_of(r)
    if s in ("revoked", "suspended", "degraded"):
        return f"refused: the peer is {s}; it takes no new work until a person reviews it"
    if r.get("mesh") is not None:                        # G94 (P17.39's gate): a mesh peer, whatever the call
        from agentic_core.interop import mesh_private
        why = mesh_private.peer_refusal(r)
        if why:
            return why
    if read_only:
        return None
    if outbound and s != "operational":
        return f"refused: the peer is {s}, not operational (approved, its switch on, its use admitted, its health " \
               f"answered)"
    if s not in WORKING:
        return f"refused: the peer is {s}; only a person's protocol.peer_approve makes it approved"
    t = r.get("trust") or {}
    if protocol not in (t.get("protocols") or []) or operation not in (t.get("operations") or []):
        return "refused: the peer's approval does not name that protocol and operation (trust is scoped)"
    return None


def record_metadata(peer_id: Any, source: Any, text: Any) -> Dict[str, Any]:
    """Keep what a peer says of itself as peer_material (never trusted, never sent onward, never to a model)."""
    if source not in ("agent_card", "acp_initialize", "feed", "answer"):
        raise Refused("refused: peer metadata is an agent_card, an acp_initialize, a feed or an answer")

    def change(r: Dict[str, Any]) -> Dict[str, Any]:
        m = [x for x in (r.get("metadata") or []) if isinstance(x, dict)][-(METADATA_KEEP - 1):]
        m.append({"source": source, "data_class": "peer_material", "at": _stamp(_now()),
                  "text": str(text if text is not None else "")[:METADATA_CAP]})
        r["metadata"] = m
        return dict(r)
    return _mutate(peer_id, change)


def metadata_view(r: Dict[str, Any]) -> Dict[str, Any]:
    """What a person sees of a peer: its id (its identity), its label (the Owner's), and what the peer says of itself,
    each FENCED as peer_material (the claimed name among it: a label, never an identity)."""
    from agentic_core.ai import data_class
    return {"id": r.get("id"), "label": r.get("label"), "state": state_of(r), "identity": "the peer id",
            "data_class": "peer_material",
            "said_by_the_peer": [{"source": m.get("source"), "at": m.get("at"),
                                  "fenced": data_class.peer_fenced(m.get("text"))}
                                 for m in r.get("metadata") or [] if isinstance(m, dict)]}


def set_endpoint(peer_id: Any, scheme: Any, host: Any, port: Any) -> Dict[str, Any]:
    """The Owner, at the terminal, records the one endpoint a peer is reached at (scheme, host, port): https at a DNS
    name, or a loopback literal (which only the tests' sender reaches). A card's URLs never change it."""
    from agentic_core.interop.admit import LOOPBACK
    from agentic_core.science.egress import dns_name
    h = str(host or "").lower()
    if isinstance(port, bool) or not isinstance(port, int) or not 1 <= port <= 65535:
        raise Refused("refused: a port is 1 to 65535")
    if not ((scheme == "https" and dns_name(h)) or (scheme in ("https", "http") and h in LOOPBACK)):
        raise Refused("refused: a peer's endpoint is https at a DNS name (no address literal but the loopback's)")

    def change(r: Dict[str, Any]) -> Dict[str, Any]:
        if r.get("revoked_at"):
            raise Refused("refused: that caller is revoked")
        r["endpoint"] = {"scheme": scheme, "host": h, "port": port, "set_at": _stamp(_now()), "set_by": MADE_BY}
        return dict(r)
    return _mutate(peer_id, change)
