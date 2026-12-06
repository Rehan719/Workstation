"""
Realms API v2 — real discovery from the project store.

GET  /api/realms/v2/discover   — list distinct realms from live projects
POST /api/realms/v2/create     — persist a realm config and return its ID
"""
from __future__ import annotations

import json
import os
import time
import uuid
from pathlib import Path
from agentic_core.config import atomic_write_json, data_path       # W1517: atomic_write_json
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from agentic_core.auth.core import get_current_user

#  W2703 (F07; F04 review 2) - A REALM IS ITS MAKER'S. Decided by the repository's isolation rule (a person's record is
#  theirs; a catalogue is public only by design, and nothing here is a catalogue: a realm is what one person made, and
#  the realms named on projects are those people's projects): a realm records its maker (MAKER, the signed-in account's
#  id; none with sign-in off) and, with sign-in on, its creator is the signed-in account's name, never one the request
#  carried. Discovery lists only the realms the caller may reach (their own; an administrator every one; with sign-in
#  off every one, as before) and the realms named on the caller's own projects only. A realm made before W2703 names no
#  maker and is the administrator's only; a record that cannot be read is said only to an administrator.
MAKER = "maker_account_id"
NO_ACCOUNT_READ = ("No realm was made: whose account this is could not be read, so the realms it would be kept among "
                   "are not known. Nothing was written.")


def _own_file(user) -> str:
    """W2703 review 1 - where a signed-in person's realm files are kept: under a prefix made from their account id
    (a digest, so no id is written in a file name), so the id they name is read within their own realms only and
    another person's realm id is answered exactly as an id that names none. An administrator, and sign-in off, keep
    realms under the ids as named, as before."""
    import hashlib
    from agentic_core.auth import owner_ids as _oi2703
    from agentic_core.auth.core import auth_enabled
    if not auth_enabled() or not isinstance(user, dict) or user.get("role") == "admin":
        return ""
    uid = _oi2703.account_id_of(user)
    if not uid:
        raise HTTPException(status_code=503, detail=NO_ACCOUNT_READ)
    return "acct-" + hashlib.sha256(uid.encode("utf-8")).hexdigest()[:16] + "--"

router = APIRouter(prefix="/realms/v2", tags=["Sovereign Realms 2.0"])

_REALMS_DIR = Path((os.getenv("PROJECTS_DIR") or str(data_path("projects")))).parent / "realms"
_REALMS_DIR.mkdir(parents=True, exist_ok=True)


class GovernanceRules(BaseModel):
    membership_type: str = "Public"
    posting_rights: str = "Everyone"
    voting_mechanism: str = "SimpleMajority"
    roles: List[str] = ["Admin", "Moderator", "Member"]
    custom_constitution_stub: Optional[str] = None


class RealmV2(BaseModel):
    id: str = ""
    name: str
    creator_id: str = "sovereign"
    description: str = ""
    template: str = "general"
    governance: GovernanceRules = GovernanceRules()
    ai_assistant_id: Optional[str] = "ceo-default"
    member_count: int = 1


@router.post("/create")
async def create_realm_v2(realm: RealmV2, user: dict | None = Depends(get_current_user)) -> dict:
    #  W1517 (FU-1920) - A REALM ID NAMES ONE FILE IN THE REALMS FOLDER: an id that would name a file anywhere else
    #  (a separator, or a step up) is refused before anything is written, whether or not that file exists
    asked = _REALMS_DIR / f"{realm.id}.json"
    if realm.id and (asked.name != f"{realm.id}.json" or asked.parent != _REALMS_DIR):
        raise HTTPException(status_code=422, detail=("A realm id is a plain name: this one names a file outside the "
                                                     "realms folder, so nothing was written."))
    #  F04 (W1974; found by test_w1719_'s id recipe) - an id that already names a realm is never written over: another
    #  person's realm is left as it was, and the new realm takes a fresh id
    #  W2703 review 1 - a signed-in person's realms are kept in files of their own (_own_file): the id they name is read
    #  within their own realms, so another person's realm id is answered exactly as an id that names none (the asked id,
    #  a realm of their own) and nothing of the other person's changes; a fresh id only for an id they hold themselves
    _own2703 = _own_file(user if isinstance(user, dict) else None)
    if realm.id:
        asked = _REALMS_DIR / f"{_own2703}{realm.id}.json"
    realm_id = realm.id if realm.id and not asked.exists() else uuid.uuid4().hex
    path = _REALMS_DIR / f"{_own2703}{realm_id}.json"
    payload = {
        **realm.model_dump(),
        "id": realm_id,
        "created_at": time.time(),
    }
    #  W2703 - its maker, by account id; with sign-in on its creator is the signed-in account's name
    from agentic_core.auth import owner_ids as _oi2703
    from agentic_core.auth.core import auth_enabled
    _u2703 = user if isinstance(user, dict) else None
    if auth_enabled() and _u2703:
        payload["creator_id"] = str(_u2703.get("username") or "")
    payload[MAKER] = _oi2703.maker_of(_u2703)
    #  W1517 (FU-1920) - written whole by replace (atomic_write_json: a temporary file in the same folder, flushed
    #  and fsynced, then os.replace); write_text emptied the file first, so a kill mid-write left it truncated
    atomic_write_json(path, payload)
    return {"status": "realm_instantiated", "id": realm_id, "governance_active": True}


@router.get("/discover")
async def discover_realms_v2(user: dict | None = Depends(get_current_user)) -> list:
    """
    Return persisted realms merged with the distinct realms visible
    in the live project store. W2703: only what the caller may reach (see MAKER's words).
    """
    from agentic_core.auth import owner_ids as _oi2703
    from agentic_core.auth.core import user_can_access
    _u2703 = user if isinstance(user, dict) else None
    everyone = _oi2703.may_record(_u2703, None)              # sign-in off, or an administrator
    realms: list[dict] = []

    # Load user-created realm configs
    for f in sorted(_REALMS_DIR.glob("*.json")):
        try:
            data = json.loads(f.read_text())
            if not _oi2703.may_record(_u2703, data.get(MAKER)):      # W2703 - another person's realm is not listed
                continue
            realms.append({
                "id":          data["id"],
                "name":        data.get("name", data["id"]),
                "creator":     data.get("creator_id", "sovereign"),
                "description": data.get("description", ""),
                "members":     data.get("member_count", 1),
                "governance":  data.get("governance", {}).get("voting_mechanism", "SimpleMajority"),
            })
        except Exception as exc:
            #  W1517 (FU-1920) - A REALM RECORD THAT CANNOT BE READ IS SAID IN ITS PLACE, never passed over in silence
            #  W2703 - whose it is cannot be read, so it is said only to an administrator (and with sign-in off)
            if not everyone:
                continue
            realms.append({"id": f.stem, "unreadable": True, "error": type(exc).__name__,
                           "basis": ("this realm's record could not be read whole, so its name, members and "
                                     "governance are not known and it is not listed as a realm")})

    # Augment with project-store realms not already listed
    try:
        from agentic_core.projects.api import _all_projects
        seen_names = {str(r["name"]).lower() for r in realms if "name" in r}     # W1517: an unread record has none
        #  W2703 - the caller's own projects only (an administrator's, and sign-in off: every project, as before)
        from agentic_core.auth import owner_ids as _oi2707          # W2707 - a project's owner is its account id
        mine = [p for p in _all_projects() if _oi2707.may_reach(_u2703, p)]
        for p in mine:
            key = p.realm.lower()
            if key and key not in seen_names:
                seen_names.add(key)
                realms.append({
                    "id":          f"realm-{key}",
                    "name":        p.realm.title(),
                    "creator":     "system",
                    "description": f"Auto-discovered from {len([x for x in mine if x.realm.lower() == key])} projects.",
                    "members":     1,
                    "governance":  "Meritocratic",
                })
    except Exception:
        pass

    return realms
