"""W3328 (AP-29, P17.28; merged round G35) - TRUST ROOTS: STAND-IN TEST ROOTS ONLY, and the keys they certify.

NO REAL TRUST ROOT IS ACCEPTED. A real credential provider's or network's root is P17.44, an outside engagement, and
nothing here takes one: REAL_ROOTS is empty, and accept_root() refuses every key it is handed. The only roots are
STAND-IN TEST ROOTS, each made on this machine by make_test_root() under data/interop/ap2/test_roots/ (untracked:
data/ is ignored, and the guard scans the tracked files for key material), each LABELLED TEST_ROOT_LABEL in its file
and in every certificate it signs, so no one mistakes one for an anchor.

A PERSON'S KEY (person_key): one P-256 key per person, made on first use under data/interop/ap2/keys/ (0600), named by
the sha-256 of the person's label (never a name), used only by the trusted surface's signing route (agentic_core/api/ap2_surface.py).
A person's key is certified by the test root (certify: a JWS typ "ap2-key-cert+jwt" naming the person's label and the
key's JWK), and only a PERSON is ever certified: an agent, a model, a loop, a peer or a machine name is refused.

THE CLOSER'S KEY (closer_key): the deterministic signer's own key (closer.py), the key every open mandate binds as its
cnf; it is never a person's and never an agent's.

Nothing here connects, fetches a root, or reads a switch."""
from __future__ import annotations

import hashlib
import json
import os
import secrets
from typing import Any, Dict, Optional

from agentic_core.interop.ap2 import sdjwt

TEST_ROOT_LABEL = ("STAND-IN TEST ROOT: made on this machine for tests and simulation; NOT a trust anchor. Real roots "
                   "are P17.44 (an outside engagement), and none is accepted here")
REAL_ROOTS: tuple = ()
CERT_TYP = "ap2-key-cert+jwt"
ROOTS_DIR = ("interop", "ap2", "test_roots")
KEYS_DIR = ("interop", "ap2", "keys")
CERT_DAYS = 1
NOT_A_PERSON = "refused: only a person's key is certified (never an agent's, a model's, a loop's, a peer's or a machine's)"


class Refused(ValueError):
    """A fixed sentence."""


def _dir(parts):
    from agentic_core.config import data_path
    p = data_path(*parts)
    p.mkdir(parents=True, exist_ok=True)
    return p


def _write_0600(p, data: bytes) -> None:
    tmp = p.with_name(p.name + f".{secrets.token_hex(4)}.tmp")
    fd = os.open(str(tmp), os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0), 0o600)
    try:
        os.write(fd, data)
    finally:
        os.close(fd)
    os.replace(tmp, p)
    try:
        os.chmod(p, 0o600)
    except OSError:                                             # Windows: data/'s ACL is the store's (W1517)
        pass


def _pem(key) -> bytes:
    from cryptography.hazmat.primitives import serialization
    return key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                             serialization.NoEncryption())


def _load_pem(p):
    from cryptography.hazmat.primitives import serialization
    return serialization.load_pem_private_key(p.read_bytes(), password=None)


def _key_file(parts, name: str):
    from agentic_core.config import store_lock
    d = _dir(parts)
    p = d / name
    with store_lock(p):
        if not p.exists():
            _write_0600(p, _pem(sdjwt.new_key()))
        return _load_pem(p)


def accept_root(_jwk: Any) -> None:
    """A real root is never accepted here (P17.44): refused, whatever it is."""
    raise Refused("refused: no real trust root is accepted; P17.44 (an outside engagement) names any, and only "
                  "stand-in test roots exist here")


def make_test_root() -> Dict[str, Any]:
    """This machine's stand-in test root (made once per data root), with its label."""
    from agentic_core.config import store_lock
    d = _dir(ROOTS_DIR)
    meta = d / "root.json"
    key = _key_file(ROOTS_DIR, "root.pem")
    with store_lock(meta):
        if not meta.exists():
            _write_0600(meta, json.dumps({"label": TEST_ROOT_LABEL, "jwk": sdjwt.public_jwk(key)},
                                         indent=2).encode("utf-8"))
    return {"label": TEST_ROOT_LABEL, "jwk": sdjwt.public_jwk(key), "key": key}


def test_root_public() -> Any:
    """The test root's public key, only when its file carries the label; else Refused."""
    from agentic_core.config import data_path
    meta = data_path(*ROOTS_DIR, "root.json")
    try:
        row = json.loads(meta.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raise Refused("refused: no stand-in test root is made on this machine") from None
    if not isinstance(row, dict) or row.get("label") != TEST_ROOT_LABEL:
        raise Refused("refused: the root's file does not carry the stand-in label, so it is not a root here")
    return sdjwt.key_of_jwk(row.get("jwk"))


def _person_label(label: Any) -> str:
    if not isinstance(label, str) or not (label == "platform" or label.startswith("account:")) or len(label) > 120:
        raise Refused(NOT_A_PERSON)
    return label


def person_key_name(label: Any) -> str:
    """The file name of a person's signing key: the sha-256 of their label (G36: the erasure removes it by this)."""
    return "person-" + hashlib.sha256(_person_label(label).encode("utf-8")).hexdigest()[:32] + ".pem"


def person_key(label: Any):
    """A person's signing key (made on first use, 0600), named by the sha-256 of the label."""
    return _key_file(KEYS_DIR, person_key_name(label))


def forget_person_key(label: Any) -> bool:
    """G36 (FU-2887) - the erasure of a person: their signing key removed, so nothing is signed in their name again
    (mandates already signed stay verifiable by their certificate until they expire). True when one was removed."""
    p = _dir(KEYS_DIR) / person_key_name(label)
    if p.exists():
        p.unlink()
        return True
    return False


def closer_key():
    return _key_file(KEYS_DIR, "closer.pem")


def certify(label: Any, now: int) -> str:
    """The test root's statement that this person's key is theirs (a JWS, labelled, one day)."""
    lab = _person_label(label)
    root = make_test_root()
    return sdjwt.jws(root["key"], {"alg": "ES256", "typ": CERT_TYP},
                     {"sub": lab, "jwk": sdjwt.public_jwk(person_key(lab)), "iat": int(now),
                      "exp": int(now) + CERT_DAYS * 86400, "root_label": TEST_ROOT_LABEL})


def certified_key(cert: Any, now: int) -> Dict[str, Any]:
    """(the person's label and public key) from a certificate the stand-in test root signed; Refused otherwise."""
    if not isinstance(cert, str):
        raise Refused("refused: a mandate carries its signer's key certificate")
    try:
        c = sdjwt.read_jws(cert, test_root_public(), CERT_TYP)
    except sdjwt.Refused as r:
        raise Refused(str(r)) from None
    if c.get("root_label") != TEST_ROOT_LABEL or type(c.get("exp")) is not int or c["exp"] <= now:
        raise Refused("refused: the key certificate is not the stand-in root's, or it has expired")
    _person_label(c.get("sub"))
    return {"sub": c["sub"], "pub": sdjwt.key_of_jwk(c.get("jwk")), "jwk": c.get("jwk")}


def closer_jwk() -> Dict[str, str]:
    return sdjwt.public_jwk(closer_key())


def same_key(a: Optional[Dict[str, str]], b: Optional[Dict[str, str]]) -> bool:
    return isinstance(a, dict) and isinstance(b, dict) and sdjwt.thumbprint(a) == sdjwt.thumbprint(b)
