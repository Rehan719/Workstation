"""W3309 (AP-10, P17.10; merged round G32) - A2A PUSH NOTIFICATIONS, OFF, TO THE LOOPBACK ONLY.

THE SWITCH: A2A_PUSH, exactly "true" (a protected setting, among contain.SWITCHES, off; the Owner's, P17.38). With it
off no configuration is accepted, nothing is pushed and the receiver is not mounted.

A PEER'S CONFIGURATION (A2A 1.0's CreateTaskPushNotificationConfig; this platform's operation push/set) is accepted
only for the peer's OWN task, and only to a receiver URL that IS the peer row's own endpoint (its scheme, host and port,
which the Owner recorded at the terminal: peers.set_endpoint; a card's URLs never change it) AND whose host is one of
the two loopback literals (admit.LOOPBACK: 127.0.0.1 or ::1; never a name such as localhost, never 127.0.0.2, never an
IPv4-mapped form). Any other URL is refused (P17.10 ACCEPT 1; FU-2843). The receiver's path is pinned at configuration.

EACH PUSH IS SIGNED: HMAC-SHA256 under a per-configuration key, over "<unix seconds>.<nonce>." and the exact body,
in three headers (TIME, NONCE, SIGNATURE) with the configuration's id (CONFIG). The key is made here (32 random
bytes), handed to the peer ONCE in the configuration's answer (its authentication credentials), and kept ENCRYPTED
(AES-GCM) under this machine's key in protected key storage: data/keys/a2a_push.key, 32 bytes, mode 0600, made on
first use, never exported, never in a snapshot (snapshots omit every *.key) and never hashed (the server must read it
to sign). A push is an OUTBOUND ACT like any other: deliver() sends only through G19's PeerSender, only under an
outbound admission of operation push/send (the one admission order: PEER_OUTBOUND, the peer operational, a person's
delegation bound to the sha256 of the exact body), and only those bytes. PeerSender reaches the loopback only when
the TESTS construct it with its loopback parameter (no setting or variable widens it), so in the product a push never
leaves. Retries stop at RETRY_CAP attempts; a refusal is never retried.

PUSHES TO THIS PLATFORM (when its client asked a peer to push): remember() keeps the key the peer handed back,
encrypted the same way; the receiver (server.push_route, mounted only while A2A_LISTEN and A2A_PUSH are both exactly
"true") is behind the peer signature (listener_app.peer_checked) and the one admission order, and inbound_refusal()
refuses an unsigned push, a signature that does not verify, a time outside WINDOW seconds and a nonce seen before
(a replay) (P17.10 ACCEPT 2). What a push carries is peer_material: kept fenced on the peer's row, never an
instruction, never to a model.

THE STORE: data/interop/a2a_push.json {"outbound": [...], "inbound": [...]}, read whole and replaced whole under
store_lock. It holds sealed keys, ids, paths and recent nonces: no person, no account, no host.

Nothing here listens, connects outward, approves or reaches a model."""
from __future__ import annotations

import base64
import datetime
import hashlib
import hmac
import os
import re
import secrets
import time
import urllib.parse
from typing import Any, Dict, List, Optional

SWITCH = "A2A_PUSH"
SET = "push/set"
SEND = "push/send"
RECEIVE = "push/receive"
STORE = ("interop", "a2a_push.json")
KEY_FILE = ("keys", "a2a_push.key")
KEY_BYTES = 32
WINDOW = 300
NONCE_KEEP = 1000
RETRY_CAP = 3
SCHEME = "ws-hmac-sha256"
TIME, NONCE, SIGNATURE, CONFIG = ("x-ws-push-time", "x-ws-push-nonce", "x-ws-push-signature", "x-ws-push-config")
NONCE_SHAPE = re.compile(r"^[A-Za-z0-9_-]{16,64}\Z")
CONFIG_ID = re.compile(r"^push-[0-9a-f]{32}\Z")
OFF = f"refused: push notifications are off ({SWITCH} is not \"true\"; the Owner sets it)"
UNSIGNED = "unauthenticated: a push is signed with its configuration's key, with a fresh time and nonce"


class Refused(Exception):
    def __init__(self, status: int, code: str, text: str) -> None:
        super().__init__(text)
        self.status, self.code, self.text = status, code, text


def switch_refusal(environ: Any = None) -> Optional[str]:
    env = os.environ if environ is None else environ
    return None if str(env.get(SWITCH) or "") == "true" else OFF


def _now() -> int:
    return int(time.time())


def _stamp() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


# ── the machine key and the sealed per-configuration keys ─────────────────────────────────────────────────────────
def key_path():
    from agentic_core.config import data_path
    return data_path(*KEY_FILE)


def machine_key() -> bytes:
    """This machine's push key: 32 random bytes in data/keys/a2a_push.key, mode 0600, made on first use."""
    p = key_path()
    if p.is_file() and not p.is_symlink():
        b = p.read_bytes()
        if len(b) != KEY_BYTES:
            raise Refused(503, "refused", "refused: this machine's push key is not whole; nothing is signed")
        return b
    if os.path.lexists(p):
        raise Refused(503, "refused", "refused: this machine's push key is not a plain file")
    p.parent.mkdir(parents=True, exist_ok=True)
    try:
        fd = os.open(str(p), os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0), 0o600)
    except FileExistsError:
        return machine_key()
    try:
        os.write(fd, secrets.token_bytes(KEY_BYTES))
        os.fsync(fd)
    finally:
        os.close(fd)
    return machine_key()


def seal(key: bytes, label: str) -> str:
    """A per-configuration key encrypted (AES-GCM) under the machine key, bound to its configuration's id."""
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    n = secrets.token_bytes(12)
    return base64.b64encode(n + AESGCM(machine_key()).encrypt(n, bytes(key), label.encode("utf-8"))).decode("ascii")


def unseal(sealed: Any, label: str) -> bytes:
    from cryptography.exceptions import InvalidTag
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    try:
        raw = base64.b64decode(str(sealed), validate=True)
        return AESGCM(machine_key()).decrypt(raw[:12], raw[12:], label.encode("utf-8"))
    except (InvalidTag, ValueError):
        raise Refused(503, "refused", "refused: a push configuration's key could not be read") from None


# ── the store ─────────────────────────────────────────────────────────────────────────────────────────────────────
def store_path():
    from agentic_core.config import data_path
    return data_path(*STORE)


class _locked:
    def __enter__(self) -> Dict[str, Any]:
        from agentic_core.config import read_json_strict, store_lock
        p = store_path()
        p.parent.mkdir(parents=True, exist_ok=True)
        self._lock = store_lock(p)
        self._lock.__enter__()
        try:
            d = read_json_strict(p, dict, expect=dict)
        except Exception:
            self._lock.__exit__(None, None, None)
            raise
        d.setdefault("outbound", [])
        d.setdefault("inbound", [])
        self.d = d
        return d

    def __exit__(self, *exc: Any) -> bool:
        self._lock.__exit__(*exc)
        return False


def _write(d: Dict[str, Any]) -> None:
    from agentic_core.config import atomic_write_json
    atomic_write_json(store_path(), d)


# ── a peer's configuration: the URL is the row's own loopback endpoint, or refused ────────────────────────────────
def target_refusal(row: Any, url: Any) -> Optional[str]:
    """None when `url` is the peer row's own endpoint at a loopback literal; else a fixed sentence (FU-2843)."""
    from agentic_core.interop.admit import LOOPBACK
    from agentic_core.science.egress import _PEER_PATH, _endpoint_of
    if not isinstance(url, str) or len(url) > 2048 or any(ord(c) < 0x21 for c in url):
        return "refused: a push receiver is a URL"
    try:
        u = urllib.parse.urlsplit(url)
        host = u.hostname
        port = u.port
    except ValueError:
        return "refused: a push receiver is a URL"
    if u.scheme not in ("http", "https") or u.username is not None or u.password is not None or u.query \
            or u.fragment or host is None:
        return "refused: a push receiver is http(s)://host:port/path, with no user, query or fragment"
    port = port or (443 if u.scheme == "https" else 80)
    if host not in LOOPBACK:
        return "refused: a push goes to the loopback literal 127.0.0.1 or ::1 only (never a name, another address " \
               "or an IPv4-mapped form)"
    ep = _endpoint_of(row)
    if ep is None or (u.scheme, host, port) != ep:
        return "refused: a push receiver is the peer row's own endpoint; any other URL is refused"
    if not _PEER_PATH.fullmatch(u.path or "/"):
        return "refused: a push receiver's path is a plain path"
    return None


def configure(peer_id: str, task_id: Any, url: Any) -> Dict[str, Any]:
    """push/set: a peer's configuration for its own task; Refused otherwise. The answer carries the key ONCE."""
    from agentic_core.interop import peers
    from agentic_core.interop.a2a import tasks as TK
    off = switch_refusal()
    if off:
        raise Refused(400, "push_not_supported", off)
    with TK._locked() as d:
        TK._own(d, peer_id, task_id)                     # another peer's task, or none: the unknown-task answer
    why = target_refusal(peers.peer(peer_id), url)
    if why:
        raise Refused(403, "refused", why)
    path = urllib.parse.urlsplit(url).path or "/"
    from agentic_core.science.egress import _endpoint_of
    ep = list(_endpoint_of(peers.peer(peer_id)))
    cid = "push-" + secrets.token_hex(16)
    key = secrets.token_bytes(KEY_BYTES)
    with _locked() as s:
        s["outbound"] = [c for c in s["outbound"] if not (c.get("peer") == peer_id and c.get("task") == task_id)]
        s["outbound"].append({"id": cid, "peer": peer_id, "task": task_id, "path": path, "endpoint": ep, "sealed": seal(key, cid),
                              "made_at": _stamp(), "attempts": 0, "delivered": 0})
        _write(s)
    #  G93 (FU-2852): the flat TaskPushNotificationConfig of the vendored 1.0 schema
    return {"taskId": task_id, "id": cid, "url": url,
            "authentication": {"scheme": SCHEME, "credentials": base64.b64encode(key).decode("ascii")}}


def signature(key: bytes, ts: int, nonce: str, body: bytes) -> str:
    return hmac.new(key, f"{ts}.{nonce}.".encode("ascii") + bytes(body), hashlib.sha256).hexdigest()


def headers_for(config_id: str, key: bytes, body: bytes, *, ts: Optional[int] = None,
                nonce: Optional[str] = None) -> Dict[str, str]:
    t = _now() if ts is None else ts
    n = nonce or secrets.token_urlsafe(18)
    return {CONFIG: config_id, TIME: str(t), NONCE: n, SIGNATURE: signature(key, t, n, body),
            "Content-Type": "application/json"}


def deliver(adm: Any, config_id: str, body: bytes, *, sender: Any = None) -> Dict[str, Any]:
    """One push of exactly the admitted bytes to the configuration's receiver, through G19's PeerSender, signed, at
    most RETRY_CAP attempts (a refusal is never retried). Refused when the switch is off, the admission is not this
    configuration's push, or the sender is not the one sender."""
    from agentic_core.interop import admit as AD
    from agentic_core.science import egress
    off = switch_refusal()
    if off:
        return {"ok": False, "kind": "refused", "said": off, "attempts": 0}
    if not isinstance(adm, AD.Admitted) or adm.op.get("protocol") != "A2A" or adm.op.get("operation") != SEND \
            or adm.op.get("ingress") != "outbound":
        return {"ok": False, "kind": "refused", "said": "refused: a push is sent only under its own outbound "
                                                         "admission (push/send)", "attempts": 0}
    snd = sender if sender is not None else egress.PeerSender()
    if not isinstance(snd, egress.PeerSender):
        return {"ok": False, "kind": "refused", "said": "refused: a push leaves only through the one peer sender",
                "attempts": 0}
    with _locked() as s:
        conf = next((c for c in s["outbound"] if c.get("id") == config_id), None)
    if conf is None or conf.get("peer") != adm.peer_id:
        return {"ok": False, "kind": "refused", "said": "refused: no such push configuration for that peer",
                "attempts": 0}
    #  review 1 of G32: the receiver is held at SEND time too. The configuration was accepted for the peer row's own
    #  loopback endpoint; a row whose endpoint has since changed (to another port, or to a public name) is refused
    #  here, so a push never follows the row anywhere but the loopback endpoint it was configured for (FU-2843)
    from agentic_core.interop import peers
    from agentic_core.science.egress import _endpoint_of
    now_ep = _endpoint_of(peers.peer(adm.peer_id))
    if now_ep is None or now_ep[1] not in AD.LOOPBACK or list(now_ep) != list(conf.get("endpoint") or []):
        return {"ok": False, "kind": "refused", "said": "refused: a push goes only to the loopback endpoint it was "
                                                         "configured for; the peer row's endpoint is not that",
                "attempts": 0}
    key = unseal(conf["sealed"], config_id)
    out: Dict[str, Any] = {}
    attempts = 0
    while attempts < RETRY_CAP:
        attempts += 1
        out = snd.send(adm, "POST", conf["path"], bytes(body), headers_for(config_id, key, bytes(body)))
        if out.get("ok") or out.get("kind") == "refused":
            break
    with _locked() as s:
        for c in s["outbound"]:
            if c.get("id") == config_id:
                c["attempts"] = int(c.get("attempts") or 0) + attempts
                c["delivered"] = int(c.get("delivered") or 0) + (1 if out.get("ok") else 0)
        _write(s)
    out = {k: v for k, v in out.items() if k not in ("peer_material",)}
    out["attempts"] = attempts
    return out


# ── pushes to this platform ───────────────────────────────────────────────────────────────────────────────────────
def remember(peer_id: str, task_id: str, config_id: Any, credentials: Any) -> Dict[str, Any]:
    """Keep the key a peer handed back for its pushes to this platform (sealed), for inbound_refusal()."""
    if not isinstance(config_id, str) or not re.match(r"^[A-Za-z0-9][A-Za-z0-9._:\-]{0,127}\Z", config_id):
        raise Refused(400, "invalid_params", "a push configuration's id is an id")
    try:
        key = base64.b64decode(str(credentials), validate=True)
    except ValueError:
        raise Refused(400, "invalid_params", "a push configuration's key is base64") from None
    if len(key) != KEY_BYTES:
        raise Refused(400, "invalid_params", "a push configuration's key is 32 bytes")
    with _locked() as s:
        s["inbound"] = [c for c in s["inbound"] if not (c.get("peer") == peer_id and c.get("id") == config_id)]
        rec = {"id": config_id, "peer": peer_id, "task": task_id, "sealed": seal(key, "in:" + config_id),
               "made_at": _stamp(), "nonces": []}
        s["inbound"].append(rec)
        _write(s)
    return {"id": config_id, "peer": peer_id, "task": task_id}


def inbound_refusal(peer_id: Any, body: bytes, headers: Any) -> Optional[str]:
    """None when an inbound push is signed under a configuration this platform kept for that very peer, its time is
    within WINDOW seconds and its nonce is new (then the nonce is kept); else the one fixed sentence."""
    h = {str(k).lower(): str(v) for k, v in (headers or {}).items()}
    cid, ts, nonce, sig = h.get(CONFIG), h.get(TIME), h.get(NONCE), h.get(SIGNATURE)
    if not (cid and ts and nonce and sig) or not ts.isdigit() or len(ts) > 12 or not NONCE_SHAPE.match(nonce) \
            or not re.match(r"^[0-9a-f]{64}\Z", sig):
        return UNSIGNED
    now = _now()
    if abs(now - int(ts)) > WINDOW:
        return UNSIGNED
    with _locked() as s:
        conf = next((c for c in s["inbound"] if c.get("id") == cid and c.get("peer") == peer_id), None)
        if conf is None:
            return UNSIGNED
        key = unseal(conf["sealed"], "in:" + cid)
        if not hmac.compare_digest(signature(key, int(ts), nonce, bytes(body or b"")), sig):
            return UNSIGNED
        seen = [x for x in conf.get("nonces") or [] if isinstance(x, list) and len(x) == 2
                and now - int(x[1]) <= WINDOW]
        if any(hmac.compare_digest(str(x[0]), nonce) for x in seen):
            return UNSIGNED
        if len(seen) >= NONCE_KEEP:
            return "refused: this configuration's recent pushes are at their cap; nothing is taken until they pass"
        seen.append([nonce, int(ts)])
        conf["nonces"] = seen
        _write(s)
    return None


def configs(peer_id: Any = None) -> List[Dict[str, Any]]:
    """What a person may see of the configurations: ids, peers, tasks, paths and counts (never a key)."""
    with _locked() as s:
        rows = [dict(c, direction="outbound") for c in s["outbound"]] + [dict(c, direction="inbound")
                                                                         for c in s["inbound"]]
    return [{k: c.get(k) for k in ("id", "direction", "peer", "task", "path", "made_at", "attempts", "delivered")}
            for c in rows if peer_id is None or c.get("peer") == peer_id]
