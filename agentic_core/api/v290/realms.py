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

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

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
async def create_realm_v2(realm: RealmV2) -> dict:
    #  W1517 (FU-1920) - A REALM ID NAMES ONE FILE IN THE REALMS FOLDER: an id that would name a file anywhere else
    #  (a separator, or a step up) is refused before anything is written, whether or not that file exists
    asked = _REALMS_DIR / f"{realm.id}.json"
    if realm.id and (asked.name != f"{realm.id}.json" or asked.parent != _REALMS_DIR):
        raise HTTPException(status_code=422, detail=("A realm id is a plain name: this one names a file outside the "
                                                     "realms folder, so nothing was written."))
    #  F04 (W1974; found by test_w1719_'s id recipe) - an id that already names a realm is never written over: another
    #  person's realm is left as it was, and the new realm takes a fresh id
    realm_id = realm.id if realm.id and not asked.exists() else uuid.uuid4().hex
    path = _REALMS_DIR / f"{realm_id}.json"
    payload = {
        **realm.model_dump(),
        "id": realm_id,
        "created_at": time.time(),
    }
    #  W1517 (FU-1920) - written whole by replace (atomic_write_json: a temporary file in the same folder, flushed
    #  and fsynced, then os.replace); write_text emptied the file first, so a kill mid-write left it truncated
    atomic_write_json(path, payload)
    return {"status": "realm_instantiated", "id": realm_id, "governance_active": True}


@router.get("/discover")
async def discover_realms_v2() -> list:
    """
    Return persisted realms merged with the distinct realms visible
    in the live project store.
    """
    realms: list[dict] = []

    # Load user-created realm configs
    for f in sorted(_REALMS_DIR.glob("*.json")):
        try:
            data = json.loads(f.read_text())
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
            realms.append({"id": f.stem, "unreadable": True, "error": type(exc).__name__,
                           "basis": ("this realm's record could not be read whole, so its name, members and "
                                     "governance are not known and it is not listed as a realm")})

    # Augment with project-store realms not already listed
    try:
        from agentic_core.projects.api import _all_projects
        seen_names = {str(r["name"]).lower() for r in realms if "name" in r}     # W1517: an unread record has none
        for p in _all_projects():
            key = p.realm.lower()
            if key and key not in seen_names:
                seen_names.add(key)
                realms.append({
                    "id":          f"realm-{key}",
                    "name":        p.realm.title(),
                    "creator":     "system",
                    "description": f"Auto-discovered from {len([x for x in _all_projects() if x.realm.lower() == key])} projects.",
                    "members":     1,
                    "governance":  "Meritocratic",
                })
    except Exception:
        pass

    return realms
