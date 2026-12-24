"""G84 (FU-2924, P12.6; the Owner's ruling of 2026-12-12 on FU-2453 and FU-2685) - THE LAB'S REQUESTS CARRY THE
OWNER'S SIGNATURE, verified before anything is sent.

WHAT IS SIGNED. One record of the Owner's per environment set version: {"kind": KIND, "set_version", "requests": {id:
request_digest}}, where request_digest is the sha256 over RFC 8785 JSON of an environment's canonical request fields
(REQUEST_FIELDS: its id, the initial state it seeds and the request it sends, with the person it is sent as). The Owner
signs the record's owner_signing.signing_digest on their own laptop with the one key kept there (python -m
agentic_core.owner_signing sign) and types the signature into `python -m agentic_core.lab signature` at their own
terminal; the command verifies it against the pinned key (docs/OWNER_SIGNING_KEY.json) before it writes it under the
data root (data/lab/requests_signature.json). No key, private or public, is made, read or kept here.

VERIFIED BEFORE SENDING. A real environment run (runner.run_environments with the sandbox maker) reads the signed
record, verifies it with owner_signing.verify_record against the pinned key, and refuses the whole run, before any
sandbox is made, when it is missing, unread, signed by another key, for another set version, or when any chosen
environment's request digest differs from the signed one. Each arm then carries its signed digest, and the drive
refuses a request whose digest differs before it seeds or sends anything (drives._check_signed). Fail closed: an
additional refusal only.

Nothing here connects anywhere."""
from __future__ import annotations

from typing import Any, Dict, List, Optional

KIND = "lab-environment-requests"
REQUEST_FIELDS = ("id", "initial_state", "request")
STORE = ("lab", "requests_signature.json")


class Refused(ValueError):
    """Nothing was sent, and why."""


def request_digest(env: Dict[str, Any]) -> str:
    """An environment's canonical request: what the lab seeds and sends for it, digested."""
    from agentic_core.lab import record
    return record.digest_of({k: (env or {}).get(k) for k in REQUEST_FIELDS})


def subject(envs: List[Dict[str, Any]], set_version: Any) -> Dict[str, Any]:
    """The record the Owner signs for a set version (its time, writer and signature apart)."""
    return {"kind": KIND, "set_version": set_version,
            "requests": {str(e.get("id")): request_digest(e) for e in envs}}


def store_path():
    import pathlib
    from agentic_core.config import data_path
    return pathlib.Path(data_path("lab", "requests_signature.json"))         # STORE


def read_signed() -> Optional[Dict[str, Any]]:
    """The kept signed record, or None (none kept, or not read whole)."""
    import json
    try:
        d = json.loads(store_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return d if isinstance(d, dict) else None


def verified(envs: List[Dict[str, Any]], set_version: Any, public_key: Optional[bytes] = None) -> Dict[str, str]:
    """{environment id: its signed request digest} for every environment of ENVS, when the kept record is the pinned
    key's over this set version and every one of them is in it unchanged; Refused otherwise, nothing sent."""
    from agentic_core import owner_signing
    rec = read_signed()
    if rec is None:
        raise Refused("the lab's requests are not signed by the Owner: no signed record is kept (python -m "
                      "agentic_core.lab sign-digest, signed on the Owner's laptop, then signature); nothing was sent")
    if rec.get("kind") != KIND or not owner_signing.verify_record(rec, public_key):
        raise Refused("the kept record of the lab's requests does not carry the Owner's signature by the pinned key: "
                      "nothing was sent")
    if rec.get("set_version") != set_version:
        raise Refused(f"the Owner signed the set's version {rec.get('set_version')!r}, not {set_version!r}: nothing "
                      "was sent")
    signed = rec.get("requests") if isinstance(rec.get("requests"), dict) else {}
    out: Dict[str, str] = {}
    for e in envs:
        eid = str(e.get("id"))
        if signed.get(eid) != request_digest(e):
            raise Refused(f"the request of {eid} is not the one the Owner signed: nothing was sent")
        out[eid] = signed[eid]
    return out


def keep(envs: List[Dict[str, Any]], set_version: Any, signature: Any, public_key: Optional[bytes] = None
         ) -> Dict[str, Any]:
    """The Owner's signature over this set version's requests, verified against the pinned key, then kept (whole-file
    replace under the store's lock). Refused, nothing written, when it does not verify."""
    from agentic_core import owner_signing
    from agentic_core.config import atomic_write_json, store_lock
    from agentic_core.runs_manifest import stamp
    rec = {**subject(envs, set_version), "signature": str(signature or "").strip().lower()}
    if not owner_signing.verify_record(rec, public_key):
        raise Refused("the signature is not the Owner's pinned key's over this set version's requests: nothing was "
                      f"kept (sign the digest {owner_signing.signing_digest(rec)} on the Owner's laptop)")
    rec = {**rec, "at": stamp(), "by": "the Owner"}
    rec["signature"] = rec.pop("signature")
    p = store_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    with store_lock(p):
        atomic_write_json(p, rec)
    return rec
