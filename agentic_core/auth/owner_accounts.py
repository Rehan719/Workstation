"""G136a (FU-3135; P18.14, the un-held core under the gate) - THE OWNER'S OWN ACCOUNTS, BY THE OWNER'S DATED RECORD.

The core's gate (agentic_core/holds.py core_refusal) is not asked for the Owner's own account. Before this module the
gate knew the Owner's account only by the configured single-user owner's name (WORKSTATION_OWNER_ID, W864): with that
setting unset no name was the Owner's, so the Owner's second account was refused while the gate refuses. Now the
Owner's dated record names the Owner's own accounts, and the gate reads it beside the configured name:

    python -m agentic_core.owner_records owner-own-accounts release --account NAME=ACCOUNT_ID --account NAME \\
        --attest each_account_is_the_owners_own=yes:YYYY-MM-DD
    python -m agentic_core.owner_records owner-own-accounts withdraw --fingerprint DIGEST

Each entry is an account name and, for an account that exists, its account id. An existing account is the Owner's only
BY ITS ACCOUNT ID (an entry that carries one, equal to the account's own): a name given back to someone else later
(W1711) never inherits it. An entry with no id names an account the administrator is about to make (the register route
asks by name only then). The record is the Owner's command's alone (agentic_core/owner_records.py; no route, page,
tester, reviewer, AI account or job writes it), appended and never edited, a withdrawal a later record naming its
fingerprint; the newest release decides, and a withdrawn newest names no account (no older one revives). A store that
cannot be read whole, or any record in it that is not exactly what the command writes, names no account: the gate then
refuses as it did (fail closed). It can only make the gate NOT ask the Owner's own accounts: it releases, opens and
switches nothing, and names no one in a tracked file.
"""
from __future__ import annotations

import hashlib
import json
import re
from typing import Any, Dict, List, Optional

RECORD_KIND = "owner-own-accounts"
STORE = "owner_own_accounts.json"
FINGERPRINT = "accounts_digest"
ATTESTATIONS = {"each_account_is_the_owners_own": "each account named is the Owner's own, used by no one else"}
MOST = 8
_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._@+-]{0,127}")
_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9-]{7,63}")


def store_path():
    from agentic_core.config import data_path
    return data_path(STORE)


def fields(raw: Any) -> Dict[str, Any]:
    """The record's fields, checked whole (the command and this reader both ask it): {"accounts": [{"username",
    "user_id"}]}, one to MOST entries, each name once; user_id an account id or "" (an account not yet made)."""
    if not isinstance(raw, dict) or set(raw) != {"accounts"} or not isinstance(raw["accounts"], list):
        raise ValueError("a record of the Owner's own accounts carries exactly: accounts")
    acc = raw["accounts"]
    if not 1 <= len(acc) <= MOST:
        raise ValueError(f"it names one to {MOST} accounts")
    out = []
    for e in acc:
        if not (isinstance(e, dict) and set(e) == {"username", "user_id"} and isinstance(e["username"], str)
                and isinstance(e["user_id"], str) and _NAME.fullmatch(e["username"])
                and (e["user_id"] == "" or _ID.fullmatch(e["user_id"]))):
            raise ValueError("each account is {username: the account's name, user_id: its account id or \"\"}")
        out.append({"username": e["username"], "user_id": e["user_id"]})
    if len({e["username"] for e in out}) != len(out):
        raise ValueError("an account is named twice")
    return {"accounts": out}


def digest(f: Dict[str, Any]) -> str:
    canon = json.dumps(fields(f), sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(canon.encode("utf-8")).hexdigest()


def records() -> List[Dict[str, Any]]:
    """The store, read whole and checked record by record as the release manifests are (holds._owner_records: the
    kind, the writer, the time, the attestations, the fields whole, the store kept by the Owner's user); and each
    release's fingerprint its fields'. Anything else raises: the caller names no account."""
    from agentic_core import holds as H
    rows = H._owner_records(store_path(), RECORD_KIND, FINGERPRINT, fields, ATTESTATIONS)
    for r in rows:
        if r.get("action") == "release" and digest({"accounts": r.get("accounts")}) != r.get(FINGERPRINT):
            raise ValueError("a record whose fingerprint is not its fields'")
    return rows


def current(rows: Optional[List[Dict[str, Any]]] = None) -> Optional[Dict[str, Any]]:
    """The newest release, or None once it is withdrawn (no older one revives)."""
    rows = records() if rows is None else rows
    cur = None
    for r in rows:
        if r["action"] == "release":
            cur = r
        elif cur is not None and r[FINGERPRINT] == cur[FINGERPRINT]:
            cur = None
    return cur


def is_owners_own(username: Any, user_id: Any = None) -> bool:
    """Whether the Owner's current record names this account as the Owner's own: an existing account (its user_id
    given) only by an entry carrying that exact id; an account not yet made (user_id None) only by an entry with no
    id under exactly this name. Anything unknown or unreadable is False (the gate then asks, as before)."""
    try:
        cur = current()
        if cur is None:
            return False
        for e in cur["accounts"]:
            if e["username"] != str(username or ""):
                continue
            if user_id is None and e["user_id"] == "":
                return True
            if user_id is not None and e["user_id"] and e["user_id"] == str(user_id):
                return True
        return False
    except Exception:                       # noqa: BLE001 - fail closed
        return False
