"""G84 (FU-2924) - THE GUARDS' THROWAWAY OWNER KEY. An Ed25519 key made in the test process and never written; pinned
for one test only through that test's own monkeypatch (owner_signing.pinned_key), so the tree's pin
(docs/OWNER_SIGNING_KEY.json, FU-2453's) is never changed and no real key is read. sign_peer signs a caller's admission
as the Owner's laptop would (owner_signing.sign_digest over peers.admission_digest) and keeps it through the one writer
(peers.set_owner_signature), which verifies it against the pin first."""
from __future__ import annotations

from typing import Any

_KEY: Any = None


def key() -> Any:
    global _KEY
    if _KEY is None:
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
        _KEY = Ed25519PrivateKey.generate()
    return _KEY


def public(private: Any = None) -> bytes:
    from cryptography.hazmat.primitives import serialization
    return (private or key()).public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)


def pin(mp: Any, private: Any = None) -> bytes:
    """Pin the throwaway key (or PRIVATE's public half) for this test only."""
    from agentic_core import owner_signing
    pub = public(private)
    mp.setattr(owner_signing, "pinned_key", lambda: pub)
    return pub


def sign_digest(digest_hex: str, private: Any = None) -> str:
    from agentic_core import owner_signing
    return owner_signing.sign_digest(private or key(), digest_hex)


def sign_peer(peer_id: str, private: Any = None) -> str:
    """The caller's admission as it stands, signed by the throwaway key and kept (the pin must be the same key's)."""
    from agentic_core.interop import peers
    rec = next(r for r in peers.rows() if r.get("id") == peer_id)
    sig = sign_digest(peers.admission_digest(rec), private)
    peers.set_owner_signature(peer_id, sig)
    return sig
