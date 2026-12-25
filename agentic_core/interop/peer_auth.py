"""W3302 (AP-03, P17.3; merged round G13) - THE PEER CHECK: an Ed25519 request signature, whatever AUTH_ENABLED says.

Every request to a protocol listener carries three headers, in the shape of RFC 9421 (HTTP Message Signatures) and
RFC 9530 (Content-Digest):

  Content-Digest:  sha-256=:<base64 of sha256(body)>:
  Signature-Input: sig1=("@method" "@path" "@query" "@authority" "content-digest");created=<unix seconds>;
                   nonce="<16 to 64 url-safe characters>";keyid="key-<16 hex>";alg="ed25519"
  Signature:       sig1=:<base64 of the Ed25519 signature over the signature base>:

The signature base is one line per component, then the parameters, exactly as signature_base() writes it; the query
is canonical (its pairs sorted, each percent-encoded one way), so a changed query, body, method, path or host fails.

verify() checks, in order: the headers parse; |now - created| <= 120 s; the key is a current key of a current caller
on the one list (peers.key_lookup: ids compared in constant time); the body's digest is the header's (compared in
constant time); the signature verifies; at most 60 requests a minute for the caller (over: 429); the nonce is unseen
within 600 s. The nonce store is per caller, under the data root (data_path("interop", "nonces", <peer id>.json)),
written under store_lock, and holds at most 100,000 nonces inside the window: A FULL STORE REFUSES (fails closed,
503); a nonce is dropped only once its 600 s have passed, never inside them. Every authentication failure answers
one fixed 401 text, whatever failed.

THE CHECK NEVER READS AUTH_ENABLED (nor any switch): a listener's caller is checked the same with sign-in off and on.
Nothing here writes or passes it.

authorize_peer() is separate (authentication is not authorisation): each dispatcher calls it after the body is
parsed, with the method, the entity and the task's owner. A caller's listed methods and entities are a ceiling;
anything outside them is 403, another caller's task is unknown (404), and ANY ACT is refused until a person approves
that one act (decision C6: no standing permissions; each act approved once, by a person, for at most 24 hours). G13
served only the read-only method that names the caller to itself; G26 (W3307) adds a protocol's proposals
(admit.PROPOSALS: A2A's message/send and message/stream propose a task that waits for a person; tasks/get, tasks/list
and tasks/cancel read or end the caller's own).

The server holds public keys only: it holds no secret that can sign as a caller. sign() is the caller's side: the tests
and the reference peers use it with a key the Owner's terminal printed, and in the product exactly one module calls it,
interop/mesh_private.py (G94, W3311, FU-2876), with THIS instance's own key, for the one sender's requests to a mesh peer.

G94 (P17.12): a MESH peer (another of the Owner's instances) proves two things: its Ed25519 signature, and the pre-shared
key's mark over the same signature base (mesh_private.psk_verified). Without the second it gets the same fixed 401, before
its rate or nonce is counted. Whether the mesh is on is the admission's question, never this check's."""
from __future__ import annotations

import base64
import datetime
import hashlib
import hmac
import re
import threading
import time
import urllib.parse
from typing import Any, Dict, List, Mapping, Optional, Tuple

SKEW_SECONDS = 120
NONCE_WINDOW = 600
NONCE_CAP = 100_000
RATE_PER_MINUTE = 60
COMPONENTS = ("@method", "@path", "@query", "@authority", "content-digest")
LABEL = "sig1"
UNAUTHENTICATED = "unauthenticated: a protocol request is signed with a current key of a caller on the Owner's list"
TOO_MANY = "too many requests: at most 60 a minute for one caller"
NONCES_FULL = ("refused: this caller's nonce store is full, and no nonce is dropped inside its window, so nothing is "
               "accepted until the oldest ones pass")
FORBIDDEN = "forbidden: outside this caller's listed methods or entities"
UNKNOWN = "unknown"
NEEDS_A_PERSON = ("refused: a caller's listed methods are a ceiling, never a standing permission: each act is a "
                  "person's exact approval, once, for at most 24 hours (decision C6), and no approval of a caller's "
                  "act is served before the round that builds that act")
#  the methods that name the caller to itself and change nothing: the only ones served without a person
READ_ONLY_METHODS = ("interop.peer",)
_INPUT = re.compile(r'^sig1=\("@method" "@path" "@query" "@authority" "content-digest"\)'
                    r';created=(\d{1,12});nonce="([A-Za-z0-9_\-]{16,64})";keyid="(key-[0-9a-f]{16})";alg="ed25519"\Z')
_SIG = re.compile(r"^sig1=:([A-Za-z0-9+/=]{1,200}):\Z")
_DIGEST = re.compile(r"^sha-256=:([A-Za-z0-9+/=]{44}):\Z")


class PeerRefused(Exception):
    """A request refused: its HTTP status and one fixed text."""

    def __init__(self, status: int, text: str) -> None:
        super().__init__(text)
        self.status = status
        self.text = text


def canonical_query(raw: str) -> str:
    """'?' and the pairs sorted, each name and value percent-encoded one way ('' -> '?')."""
    pairs = urllib.parse.parse_qsl(raw or "", keep_blank_values=True)
    #  review 1 of G13: sorted by NAME only (a stable sort), so one name's values keep their order: "a=1&a=2" and
    #  "a=2&a=1" are two requests to a handler that reads the last value, and so two signature bases
    return "?" + "&".join(urllib.parse.quote(k, safe="") + "=" + urllib.parse.quote(v, safe="")
                          for k, v in sorted(pairs, key=lambda kv: kv[0]))


def content_digest(body: bytes) -> str:
    return "sha-256=:" + base64.b64encode(hashlib.sha256(body or b"").digest()).decode("ascii") + ":"


def signature_params(created: int, nonce: str, key_id: str) -> str:
    return ('("' + '" "'.join(COMPONENTS) + f'");created={created};nonce="{nonce}";keyid="{key_id}";alg="ed25519"')


def signature_base(method: str, path: str, query: str, authority: str, digest: str, params: str) -> bytes:
    lines = [f'"@method": {method.upper()}', f'"@path": {path}', f'"@query": {canonical_query(query)}',
             f'"@authority": {authority.lower()}', f'"content-digest": {digest}', f'"@signature-params": {params}']
    return "\n".join(lines).encode("utf-8")


def sign(private_pem: str, key_id: str, method: str, path: str, query: str, authority: str, body: bytes = b"",
         created: Optional[int] = None, nonce: Optional[str] = None) -> Dict[str, str]:
    """The caller's side: the three headers for one request (tests, the reference peers and mesh_private.py)."""
    from cryptography.hazmat.primitives import serialization
    import secrets
    key = serialization.load_pem_private_key(private_pem.encode("ascii"), password=None)
    created = int(time.time()) if created is None else int(created)
    nonce = nonce or secrets.token_urlsafe(18)
    digest = content_digest(body)
    params = signature_params(created, nonce, key_id)
    sig = key.sign(signature_base(method, path, query, authority, digest, params))   # type: ignore[union-attr]
    return {"Content-Digest": digest, "Signature-Input": f"{LABEL}={params}",
            "Signature": f"{LABEL}=:" + base64.b64encode(sig).decode("ascii") + ":"}


# ── the rate: per caller, in this process ─────────────────────────────────────────────────────────────────────────
_RATE: Dict[str, List[float]] = {}
_RATE_LOCK = threading.Lock()


def _reset_rate() -> None:
    with _RATE_LOCK:
        _RATE.clear()


def _rate_ok(peer_id: str, now: float) -> bool:
    with _RATE_LOCK:
        hits = [t for t in _RATE.get(peer_id, []) if now - t < 60.0]
        if len(hits) >= RATE_PER_MINUTE:
            _RATE[peer_id] = hits
            return False
        hits.append(now)
        _RATE[peer_id] = hits
        return True


# ── the nonces: per caller, under the data root, fail closed ─────────────────────────────────────────────────────
def nonce_path(peer_id: str):
    from agentic_core.config import data_path
    from agentic_core.interop.peers import PEER_ID
    if not PEER_ID.match(peer_id):
        raise PeerRefused(401, UNAUTHENTICATED)
    return data_path("interop", "nonces", f"{peer_id}.json")


def _take_nonce(peer_id: str, nonce: str, now: float) -> None:
    from agentic_core.config import StoreUnavailable, atomic_write_json, read_json_strict, store_lock
    p = nonce_path(peer_id)
    p.parent.mkdir(parents=True, exist_ok=True)
    try:
        with store_lock(p):
            seen = read_json_strict(p, dict, expect=dict)
            live = {n: t for n, t in seen.items() if isinstance(t, (int, float)) and now - t < NONCE_WINDOW}
            if nonce in live:
                raise PeerRefused(401, UNAUTHENTICATED)
            if len(live) >= NONCE_CAP:
                raise PeerRefused(503, NONCES_FULL)
            live[nonce] = now
            atomic_write_json(p, live, indent=0)
    except (StoreUnavailable, TimeoutError, OSError):
        raise PeerRefused(503, NONCES_FULL) from None


def _header(headers: Mapping[str, str], name: str) -> Optional[str]:
    for k, v in headers.items():
        if str(k).lower() == name.lower():
            return str(v)
    return None


def verify(method: str, path: str, query: str, authority: str, body: bytes, headers: Mapping[str, str],
           now: Optional[float] = None) -> Dict[str, Any]:
    """The caller this request is signed by ({peer_id, key_id, peer}), or PeerRefused (401 for every authentication
    failure, 429 over the rate, 503 for a full or unreadable nonce store). Reads no switch."""
    from cryptography.exceptions import InvalidSignature
    from cryptography.hazmat.primitives.asymmetric import ed25519
    from agentic_core.interop import peers
    now = time.time() if now is None else float(now)
    si, sg, cd = (_header(headers, "Signature-Input"), _header(headers, "Signature"), _header(headers, "Content-Digest"))
    m_in = _INPUT.match(si or "")
    m_sig = _SIG.match(sg or "")
    m_dig = _DIGEST.match(cd or "")
    if not (m_in and m_sig and m_dig):
        raise PeerRefused(401, UNAUTHENTICATED)
    created, nonce, key_id = int(m_in.group(1)), m_in.group(2), m_in.group(3)
    if abs(now - created) > SKEW_SECONDS:
        raise PeerRefused(401, UNAUTHENTICATED)
    found = peers.key_lookup(key_id, datetime.datetime.fromtimestamp(int(now), datetime.timezone.utc))
    if found is None:
        raise PeerRefused(401, UNAUTHENTICATED)
    rec, raw = found
    if not peers.listener_caller(rec):                   # review 1 of G13: an MCP caller is never a listener's
        raise PeerRefused(401, UNAUTHENTICATED)
    if not hmac.compare_digest(content_digest(body).encode("ascii"), (cd or "").encode("ascii", "replace")):
        raise PeerRefused(401, UNAUTHENTICATED)
    try:
        sig = base64.b64decode(m_sig.group(1), validate=True)
        params = signature_params(created, nonce, key_id)
        base = signature_base(method, path, query, authority, cd or "", params)
        ed25519.Ed25519PublicKey.from_public_bytes(raw).verify(sig, base)
    except (InvalidSignature, ValueError):
        raise PeerRefused(401, UNAUTHENTICATED) from None
    if rec.get("mesh") is not None:                      # G94: a mesh peer's pre-shared key too
        from agentic_core.interop import mesh_private
        if not mesh_private.psk_verified(rec, base, _header(headers, mesh_private.PSK_HEADER)):
            raise PeerRefused(401, UNAUTHENTICATED)
    if not _rate_ok(rec["id"], now):
        raise PeerRefused(429, TOO_MANY)
    _take_nonce(rec["id"], nonce, now)
    return {"peer_id": rec["id"], "key_id": key_id, "peer": rec}


def authorize_peer(identity: Mapping[str, Any], method: Any, entity: Any = None,
                   task_owner: Any = None) -> Optional[Tuple[int, str]]:
    """None when this caller may have this method answered now; else (status, fixed text). Called by a dispatcher
    after the body is parsed. The caller's record is read again (a revocation since verify() counts)."""
    from agentic_core.interop import peers
    from agentic_core.mcp import grants
    rec = peers.peer(identity.get("peer_id")) if isinstance(identity, Mapping) else None
    if rec is None or not peers.listener_caller(rec):
        return (401, UNAUTHENTICATED)
    if task_owner is not None and task_owner != rec["id"]:
        return (404, UNKNOWN)
    if not isinstance(method, str) or method not in (rec.get("methods") or []):
        return (403, FORBIDDEN)
    if entity is not None:
        if not isinstance(entity, str) or entity not in (rec.get("entities") or []):
            return (403, FORBIDDEN)
        acct = grants._account_by_id(rec.get("account_id")) if grants.signin_mode() == "on" else None
        if grants.scope_allowed("entity", entity, acct):
            return (403, FORBIDDEN)
    #  G26 (W3307, P17.8): a listed method that only PROPOSES a task for a person, or reads or ends the caller's own
    #  (admit.PROPOSALS), is served: the act itself still waits for a person's delegation bound to its digest
    from agentic_core.interop.admit import DELEGATED_ACTS, PROPOSALS
    #  G21 (W3317, P17.17): an act made under a person's delegation (admit.DELEGATED_ACTS: agui.run) is served once the
    #  one order has admitted it WITH that delegation (bound to its exact digest); without one it never got here
    if method not in READ_ONLY_METHODS and not any(method in ops for ops in PROPOSALS.values()) \
            and not any(method in ops for ops in DELEGATED_ACTS.values()):
        return (403, NEEDS_A_PERSON)
    return None
