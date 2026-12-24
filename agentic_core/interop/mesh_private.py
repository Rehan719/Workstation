"""W3311 (AP-12, P17.12; merged round G94) - THE PRIVATE MESH, OFF: the Owner's own instances speaking A2A to each other.

OPTION A'S FIRST STEP: configured peer URLs and a pre-shared key per peer. NEVER DISCOVERY: a mesh peer exists only
because the Owner listed it at this machine's terminal (python -m agentic_core.interop: peers add, peers assess, a
person's protocol.peer_approve, peers endpoint, mesh join). Nothing here looks for a peer, reads a card for an address,
or takes a peer from what another peer says (an AST guard).

THE SWITCH AND ITS GATE (P17.39): MESH_PRIVATE, exactly "true" (a protected setting, among contain.SWITCHES, OFF; the
Owner's). Setting it is not enough: gate_refusal() also refuses while no second instance's URL AND key are configured,
so the switch alone turns nothing on. No code, job, route or tracked file sets it. The gate is read by
peers.trust_refusal, so by the one admission order at admission and again before every side effect, inbound and
outbound alike: with it shut a mesh peer is refused everything, read-only calls among them.

A MESH PEER is a record on the one list (peers.py; no second list) that carries `mesh`: its pre-shared key SEALED
(AES-GCM under this machine's push key, a2a/push.seal, bound to the peer's id) and when it was set. Its URL is its
endpoint and its key its one current Ed25519 public key: the other instance's own.

THE INSTANCE'S KEY: data/keys/mesh_instance.key, the 32 raw private bytes of an Ed25519 key, mode 0600, made only by the
Owner's `mesh identity` command, never printed, answered, logged or copied into a snapshot (snapshots omit *.key). Its
id is read from its public bytes (key_id_of), so both sides name it the same and no private key ever travels. It
is replaced by `mesh identity --rotate`; a peer lists a key for at most 90 days (peers.MAX_KEY_DAYS).

EVERY REQUEST TO A MESH PEER IS SIGNED, in the one sender (science/egress.py PeerSender, the only caller of
sign_outbound), after the admission is revalidated and before any name is resolved, over the very bytes admitted:
  1. peer_auth.sign with the instance's key: the method, path, query, authority and the body's digest;
  2. PSK_HEADER: HMAC-SHA256 under the pre-shared key over that same signature base (its nonce, time and key id in it).
A request that cannot be signed (no instance key, no readable pre-shared key) is refused: never sent unsigned.
The other side (peer_auth.verify) asks a mesh peer for BOTH: an unsigned request, a wrong Ed25519 key or a wrong
pre-shared key gets the one fixed 401, before its rate or nonce is counted.

send(url, ...) is the mesh's door: the URL must be a listed mesh peer's own (its scheme, host and port, and the A2A
endpoint's path or none); any other is refused before anything is resolved. Then a2a/client.send in full: A2A_OUTBOUND,
PEER_OUTBOUND, the data class, the peer operational, a person's delegation bound to the exact bytes.

THE STATUS (GET /api/v1/mesh/status) stays "simulated" until a real peer answers: real() leaves out a loopback endpoint
(only the tests' sender reaches one) and answered() needs the gate open and the peer operational.

Nothing here listens, connects, approves or reaches a model."""
from __future__ import annotations

import base64
import hashlib
import hmac
import os
import secrets
import urllib.parse
from typing import Any, Dict, List, Mapping, Optional, Tuple

SWITCH = "MESH_PRIVATE"
KEY_FILE = ("keys", "mesh_instance.key")
KEY_BYTES = 32
PSK_BYTES = 32
PSK_HEADER = "X-WS-Mesh-PSK"
CONTEXT = b"ws-mesh-1\n"
RPC_PATH = "/interop/v1/a2a/rpc"
OFF = (f"refused: the private mesh is off ({SWITCH} is not \"true\"; the Owner sets it once a real second instance "
       f"exists, P17.39)")
CONTAINED = "refused: the private mesh is never on inside a contained process"
NO_SECOND = ("refused: no second instance is configured (the Owner records its URL and its key at the terminal, "
             "P17.39), so the private mesh stays off whatever its switch says")
UNLISTED = "refused: that URL is not a mesh peer's on the Owner's list; nothing was resolved or sent"
NO_IDENTITY = "refused: this instance has no key of its own (mesh identity, at the terminal); nothing is sent unsigned"
NO_PSK = "refused: the peer's pre-shared key could not be read; nothing is sent unsigned"


class Refused(ValueError):
    """A fixed sentence; never a key, an address or a path."""


# ── the switch and its gate ───────────────────────────────────────────────────────────────────────────────────────
def switch_refusal(environ: Optional[Mapping[str, str]] = None) -> Optional[str]:
    from agentic_core.sandbox import contain
    env = os.environ if environ is None else environ
    if str(env.get(SWITCH) or "") != "true":
        return OFF
    return CONTAINED if contain.contained(dict(env)) else None


def is_mesh(row: Any) -> bool:
    return isinstance(row, dict) and row.get("mesh") is not None


def _whole(row: Any) -> bool:
    """A mesh peer the Owner configured with BOTH its URL and its key: an endpoint, a current public key, a sealed
    pre-shared key."""
    from agentic_core.interop import peers
    from agentic_core.science.egress import _endpoint_of
    if not is_mesh(row) or not isinstance(row["mesh"], dict) or not row["mesh"].get("sealed"):
        return False
    now = peers._now()
    live = [k for k in row.get("keys") or [] if isinstance(k, dict) and not k.get("revoked_at")
            and (peers._parse(k.get("expires_at")) or now) > now]
    return bool(live) and _endpoint_of(row) is not None


def configured() -> List[Dict[str, Any]]:
    """The current peers configured as mesh peers ([] when the list cannot be read whole)."""
    from agentic_core.interop import peers
    try:
        return [r for r in peers.rows() if _whole(r) and peers._current(r, peers._now())]
    except Exception:                                    # noqa: BLE001 - a list not read whole configures nobody
        return []


def gate_refusal(environ: Optional[Mapping[str, str]] = None) -> Optional[str]:
    """P17.39's gate: why the private mesh is off now, or None. The switch, then a second instance's URL and key."""
    why = switch_refusal(environ)
    if why:
        return why
    return None if configured() else NO_SECOND


def peer_refusal(row: Dict[str, Any]) -> Optional[str]:
    """Why this mesh peer may be used for nothing now, or None: the gate, then this peer's own URL and key."""
    return gate_refusal() or (None if _whole(row) else NO_SECOND)


def real() -> List[Dict[str, Any]]:
    """The configured mesh peers at an address other than this machine's loopback."""
    from agentic_core.interop.admit import LOOPBACK
    return [r for r in configured() if r["endpoint"]["host"] not in LOOPBACK]


def answered() -> List[str]:
    """The ids of the real mesh peers that are operational now (their health answered within the window), with the
    gate open; [] otherwise."""
    from agentic_core.interop import peers
    if gate_refusal():
        return []
    return [str(r["id"]) for r in real() if peers.state_of(r) == "operational"]


# ── the instance's own key ────────────────────────────────────────────────────────────────────────────────────────
def key_path():
    from agentic_core.config import data_path
    return data_path(*KEY_FILE)


def key_id_of(public: bytes) -> str:
    """A key's id read from its public bytes: the same on the instance that holds it and on the one that lists it."""
    return "key-" + hashlib.sha256(bytes(public)).hexdigest()[:16]


def _private():
    from cryptography.hazmat.primitives.asymmetric import ed25519
    p = key_path()
    if p.is_symlink() or not p.is_file():
        raise Refused(NO_IDENTITY)
    b = p.read_bytes()
    if len(b) != KEY_BYTES:
        raise Refused("refused: this instance's key is not whole; nothing is signed")
    return ed25519.Ed25519PrivateKey.from_private_bytes(b)


def _public(private: Any) -> bytes:
    from cryptography.hazmat.primitives import serialization
    return private.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)


def identity() -> Dict[str, str]:
    """This instance's key id and public key (Refused: it has none)."""
    from agentic_core.interop.peers import PUBLIC_PREFIX
    pub = _public(_private())
    return {"key_id": key_id_of(pub), "public_key": PUBLIC_PREFIX + base64.b64encode(pub).decode("ascii")}


def make_identity(rotate: bool = False) -> Dict[str, str]:
    """Make this instance's key (the Owner's terminal only: __main__ mesh identity). Refused when one exists, unless
    rotate, which replaces it: every peer then refuses this instance until its Owner lists the new one."""
    from cryptography.hazmat.primitives.asymmetric import ed25519
    p = key_path()
    if os.path.lexists(p) and (p.is_symlink() or not p.is_file()):
        raise Refused("refused: this instance's key is not a plain file")
    if p.exists() and not rotate:
        raise Refused("refused: this instance has a key; --rotate replaces it")
    p.parent.mkdir(parents=True, exist_ok=True)
    raw = secrets.token_bytes(KEY_BYTES)                  # an Ed25519 private key is 32 random bytes
    ed25519.Ed25519PrivateKey.from_private_bytes(raw)
    tmp = p.with_name(p.stem + "." + secrets.token_hex(6) + ".key")      # *.key too: never in a snapshot
    fd = os.open(str(tmp), os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0), 0o600)
    try:
        os.write(fd, raw)
        os.fsync(fd)
    finally:
        os.close(fd)
    os.replace(tmp, p)
    return identity()


# ── a peer's pre-shared key ───────────────────────────────────────────────────────────────────────────────────────
def new_psk() -> str:
    return base64.b64encode(secrets.token_bytes(PSK_BYTES)).decode("ascii")


def seal_psk(peer_id: str, psk: Any) -> Dict[str, Any]:
    """The `mesh` mark of a peer's record: its pre-shared key sealed to that peer's id."""
    from agentic_core.interop import peers
    from agentic_core.interop.a2a import push
    try:
        raw = base64.b64decode(str(psk or "").strip(), validate=True)
    except ValueError:
        raw = b""
    if len(raw) != PSK_BYTES or len(set(raw)) < 8:
        raise Refused("refused: a pre-shared key is 32 random bytes in base64, the same on both instances")
    return {"sealed": push.seal(raw, "mesh:" + peer_id), "set_at": peers._stamp(peers._now())}


def _psk(row: Dict[str, Any]) -> bytes:
    from agentic_core.interop.a2a import push
    try:
        return push.unseal((row.get("mesh") or {}).get("sealed"), "mesh:" + str(row.get("id")))
    except Exception:                                    # noqa: BLE001 - whatever is wrong with it, it is not a key
        raise Refused(NO_PSK) from None


def _mac(psk: bytes, base: bytes) -> str:
    return "sha-256=:" + base64.b64encode(hmac.new(psk, CONTEXT + base, hashlib.sha256).digest()).decode("ascii") + ":"


def join(peer_id: Any, public_key: Any, psk: Any, days: Any = None) -> Dict[str, Any]:
    """The Owner, at the terminal, configures a listed peer as a mesh peer: the other instance's public key and the
    pre-shared key (peers.set_mesh writes the record). Refused: this instance's own key."""
    from agentic_core.interop import peers
    try:
        mine = identity()["public_key"]
    except Refused:
        mine = None
    if mine is not None and public_key == mine:
        raise Refused("refused: that is this instance's own key; a mesh peer is another instance")
    if not isinstance(peer_id, str) or not peers.PEER_ID.match(peer_id):
        raise Refused("refused: no caller by that id")
    return peers.set_mesh(peer_id, public_key, seal_psk(peer_id, psk), peers.MAX_KEY_DAYS if days is None else days)


# ── signing (the one sender's), and the other side's check (peer_auth.verify's) ──────────────────────────────────
def sign_outbound(row: Dict[str, Any], method: str, path: str, authority: str, body: bytes) -> Dict[str, str]:
    """The headers of one request to a mesh peer, over exactly these bytes. Refused: it cannot be signed."""
    from cryptography.hazmat.primitives import serialization
    from agentic_core.interop import peer_auth
    private = _private()
    psk = _psk(row)
    pem = private.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                serialization.NoEncryption()).decode("ascii")
    h = peer_auth.sign(pem, key_id_of(_public(private)), method, path, "", authority, bytes(body))
    base = peer_auth.signature_base(method, path, "", authority, h["Content-Digest"],
                                    h["Signature-Input"][len(peer_auth.LABEL) + 1:])
    h[PSK_HEADER] = _mac(psk, base)
    return h


def psk_verified(row: Dict[str, Any], base: bytes, presented: Any) -> bool:
    """Whether a mesh peer's request carries the pre-shared key's mark over its own signature base."""
    try:
        want = _mac(_psk(row), base)
    except Refused:
        return False
    return hmac.compare_digest(want.encode("ascii"), str(presented or "").encode("ascii", "replace"))


# ── the door ──────────────────────────────────────────────────────────────────────────────────────────────────────
def _endpoint(url: Any) -> Optional[Tuple[str, str, int]]:
    if not isinstance(url, str) or len(url) > 2048 or any(ord(c) < 0x21 or ord(c) > 0x7e for c in url) \
            or "?" in url or "#" in url or "\\" in url:
        return None
    try:
        u = urllib.parse.urlsplit(url)
        host, port = u.hostname, u.port
    except ValueError:
        return None
    if u.scheme not in ("http", "https") or not host or u.username is not None or u.password is not None \
            or u.path not in ("", "/", RPC_PATH):
        return None
    return u.scheme, host.lower(), port if port is not None else (443 if u.scheme == "https" else 80)


def peer_at(url: Any) -> Optional[str]:
    """The id of the one configured mesh peer whose own endpoint this URL is, else None (nothing is looked up)."""
    from agentic_core.science.egress import _endpoint_of
    ep = _endpoint(url)
    hit = [str(r["id"]) for r in configured() if ep is not None and _endpoint_of(r) == ep]
    return hit[0] if len(hit) == 1 else None


def send(url: Any, operation: str, raw: Any, *, delegation_id: Any, data_class: Any, client_key: Any,
         sender: Any = None, entity: Any = None, last_event_id: Optional[int] = None) -> Dict[str, Any]:
    """One A2A request to another of the Owner's instances, by its configured URL (see the module)."""
    from agentic_core.interop.a2a import client
    why = gate_refusal()
    if why:
        return client._no("mesh", why)
    pid = peer_at(url)
    if pid is None:
        return client._no("mesh", UNLISTED)
    return client.send(pid, operation, raw, delegation_id=delegation_id, data_class=data_class, client_key=client_key,
                       sender=sender, path=RPC_PATH, entity=entity, last_event_id=last_event_id)
