"""THE OWNER'S ONE SIGNING KEY: what it signs, how a reader verifies it, and the two commands the Owner runs on their
own laptop (merged round G58; FU-2710, the Owner's ruling of 2026-12-12 on FU-2453: "go with your recommendations").

ONE KEY, HELD ONLY ON THE OWNER'S LAPTOP. An Ed25519 key pair. Its private half is made on the Owner's laptop by
`new-key` below, kept there encrypted under a passphrase the Owner types (getpass, never echoed), and never enters the
repository, the platform's machine, a log or any AI session. Its public half is pinned in the tree, in PIN_FILE
(docs/OWNER_SIGNING_KEY.json), and changed only by a reviewed commit (docs/PROTECTED_PATHS.json names the file, so a
change record that touches it is CRITICAL). Until the Owner pins it (Sitting 1, FU-2453) the pin's state is "pending"
and nothing verifies: every reader that asks for a signature names nothing (fail closed, an additional refusal only).

WHAT IS SIGNED. A record of the Owner's (a release manifest, an outside document) is signed over its CANONICAL FIELDS:
every field the record carries but its time ("at"), its writer's name ("by") and the signature itself, as canonical
JSON (sorted keys, no spaces, ASCII), prefixed by DOMAIN so a signature over one kind of thing is never read as one
over another. The Owner signs the 64-hex digest of those bytes (signing_digest), which the platform's command shows
them and they type into `sign` on their laptop; `sign` answers the signature (128 hex), which they type back into the
command. A record is verified by verify_record(): the pinned key, the signature, the record's own canonical fields;
anything else - no pin, a pending pin, no signature, a malformed one, one by another key - is False.

THE COMMANDS ARE THE OWNER'S, OUTSIDE ANY AI SESSION (FU-2605's tripwire). Both refuse a process carrying an AI agent
session's markers (owners_terminal.in_an_ai_session) and a stdin that is not a terminal, before anything is read or
made; `new-key` refuses a folder inside the repository. They are a tripwire, not an authentication: what makes a
record the Owner's is the key on their laptop.

    python -m agentic_core.owner_signing new-key --into FOLDER_OUTSIDE_THE_REPOSITORY
    python -m agentic_core.owner_signing sign --key FOLDER_OUTSIDE_THE_REPOSITORY/owner_signing_key.pem --digest HEX

Nothing here connects anywhere, and no route imports the commands' half (main).
"""
from __future__ import annotations

import hashlib
import json
import pathlib
import sys
from typing import Any, Dict, Optional

REPO = pathlib.Path(__file__).resolve().parents[1]
PIN_FILE = REPO / "docs" / "OWNER_SIGNING_KEY.json"
ALGORITHM = "ed25519"
DOMAIN = b"workstation-owner-record-v1\n"
PENDING = "pending"
PINNED = "pinned"
KEY_FILE_NAME = "owner_signing_key.pem"
UNSIGNED_FIELDS = ("at", "by", "signature")
NOT_PINNED = ("the Owner's signing key is not pinned yet (docs/OWNER_SIGNING_KEY.json is pending until the Owner's "
              "Sitting 1, FU-2453), so no record of the Owner's verifies and none names anything")
_HEX = set("0123456789abcdef")


class Refused(Exception):
    """A command that is not run, and why."""


def _is_hex(v: Any, n: int) -> bool:
    return isinstance(v, str) and len(v) == n and set(v) <= _HEX


def read_pin(path: Optional[pathlib.Path] = None) -> Dict[str, Any]:
    """The pin file, read whole: {"state": "pending"|"pinned", "algorithm", "public_key": 64 hex or None, ...}.
    Raises ValueError for anything else (the caller verifies nothing)."""
    d = json.loads((path or PIN_FILE).read_text(encoding="utf-8"))
    if not isinstance(d, dict) or d.get("algorithm") != ALGORITHM or d.get("state") not in (PENDING, PINNED):
        raise ValueError("the pin file is not the Owner's signing key's pin")
    if d["state"] == PINNED and not _is_hex(d.get("public_key"), 64):
        raise ValueError("a pinned key is 64 hex digits")
    if d["state"] == PENDING and d.get("public_key") is not None:
        raise ValueError("a pending pin names no key")
    return d


def pinned_key() -> Optional[bytes]:
    """The pinned public key's 32 bytes, or None (pending, or a pin that does not read whole): fail closed."""
    try:
        d = read_pin()
    except (OSError, ValueError):
        return None
    return bytes.fromhex(d["public_key"]) if d["state"] == PINNED else None


def canonical(record: Dict[str, Any]) -> bytes:
    """The bytes a record's signature is over: DOMAIN, then its fields but UNSIGNED_FIELDS as canonical JSON."""
    body = {k: v for k, v in record.items() if k not in UNSIGNED_FIELDS}
    return DOMAIN + json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("ascii")


def signing_digest(record: Dict[str, Any]) -> str:
    """What the Owner signs on their laptop: the sha256 of the canonical bytes, 64 hex digits."""
    return hashlib.sha256(canonical(record)).hexdigest()


def _message(digest_hex: str) -> bytes:
    return DOMAIN + digest_hex.encode("ascii")


def verify_digest(digest_hex: str, signature_hex: Any, public_key: Optional[bytes] = None) -> bool:
    """Whether SIGNATURE is the pinned key's (or PUBLIC_KEY's) over the digest. Anything malformed is False."""
    key = pinned_key() if public_key is None else public_key
    if key is None or not _is_hex(digest_hex, 64) or not _is_hex(signature_hex, 128):
        return False
    try:
        from cryptography.exceptions import InvalidSignature
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
        Ed25519PublicKey.from_public_bytes(key).verify(bytes.fromhex(signature_hex), _message(digest_hex))
        return True
    except (InvalidSignature, ValueError, TypeError):
        return False
    except Exception:                                       # noqa: BLE001 - a library that cannot verify: False
        return False


def verify_record(record: Any, public_key: Optional[bytes] = None) -> bool:
    """FU-2710 - whether a record carries the Owner's signature over its canonical fields, by the pinned key."""
    if not isinstance(record, dict):
        return False
    return verify_digest(signing_digest(record), record.get("signature"), public_key)


def sign_digest(private_key: Any, digest_hex: str) -> str:
    """The signature (128 hex) of a digest by a private key object. Used by `sign` on the Owner's laptop and by the
    guards with a throwaway key they make themselves; the platform never holds a private key."""
    if not _is_hex(digest_hex, 64):
        raise Refused("the digest is the 64 hex digits the platform's command showed")
    return private_key.sign(_message(digest_hex)).hex()


# ── the Owner's two commands, on their laptop, outside any AI session ─────────────────────────────────────────────────

def _owners_act_only() -> None:
    """FU-2605 - refused in an AI agent's session and anywhere stdin is not a terminal, before anything is read."""
    from agentic_core import owners_terminal as ot
    if ot.in_an_ai_session():
        raise Refused(ot.IN_AN_AI_SESSION)
    if not ot.typed_at_a_terminal():
        raise Refused("this is the Owner's act at their own terminal: stdin is not a terminal (a pipe or a script), so "
                      "nothing was read or made")


def _outside_repo(path: Any) -> pathlib.Path:
    p = pathlib.Path(path).expanduser().resolve()
    if p == REPO or REPO in p.parents:
        raise Refused("the key's folder is outside the repository: the private key never enters it")
    return p


def new_key(into: Any, out=print) -> Dict[str, str]:
    """Make the one key pair on the Owner's laptop: the private half written encrypted (a passphrase typed twice by
    getpass) to INTO/owner_signing_key.pem, 0600, never overwritten; the public half printed with the pin to commit."""
    import getpass
    import os
    folder = _outside_repo(into)
    _owners_act_only()
    target = folder / KEY_FILE_NAME
    if target.exists():
        raise Refused("a key is already kept there: one key only (a new key is a new pin, by a reviewed commit)")
    first = getpass.getpass("A passphrase for the key (not shown): ")
    if len(first) < 12 or getpass.getpass("The passphrase again: ") != first:
        raise Refused("the passphrase is at least 12 characters, typed the same twice")
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    key = Ed25519PrivateKey.generate()
    pem = key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                            serialization.BestAvailableEncryption(first.encode("utf-8")))
    folder.mkdir(parents=True, exist_ok=True)
    fd = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "wb") as fh:
        fh.write(pem)
    pub = key.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw).hex()
    out(f"Kept: {target} (encrypted; back it up as you decided; never paste it anywhere).")
    out("The public key, for docs/OWNER_SIGNING_KEY.json by a reviewed commit:")
    out(json.dumps({"state": PINNED, "algorithm": ALGORITHM, "public_key": pub}, indent=1))
    return {"public_key": pub, "kept": str(target)}


def sign(key_file: Any, digest_hex: str, out=print) -> str:
    """Sign one digest with the Owner's key (the passphrase by getpass); prints the 128-hex signature only."""
    import getpass
    _owners_act_only()
    digest_hex = str(digest_hex or "").strip().lower()
    if not _is_hex(digest_hex, 64):
        raise Refused("the digest is the 64 hex digits the platform's command showed")
    from cryptography.hazmat.primitives import serialization
    try:
        data = pathlib.Path(key_file).read_bytes()
        key = serialization.load_pem_private_key(data, getpass.getpass("The key's passphrase (not shown): ")
                                                 .encode("utf-8"))
    except (OSError, ValueError, TypeError):
        raise Refused("the key could not be opened (its file, or the passphrase)") from None
    sig = sign_digest(key, digest_hex)
    out(sig)
    return sig


def main(argv=None) -> int:
    import argparse
    ap = argparse.ArgumentParser(prog="python -m agentic_core.owner_signing",
                                 description="The Owner's one signing key, on the Owner's laptop only.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    n = sub.add_parser("new-key")
    n.add_argument("--into", required=True)
    s = sub.add_parser("sign")
    s.add_argument("--key", required=True)
    s.add_argument("--digest", required=True)
    args = ap.parse_args(argv)
    try:
        if args.cmd == "new-key":
            new_key(args.into)
        else:
            sign(args.key, args.digest)
    except Refused as why:
        print(f"Refused, and nothing was made: {why}.")
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
