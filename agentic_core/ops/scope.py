"""AN ENTITY'S SUPPORT IS ITS OWN (W2116, P8.15 clause 1; merged round G18, absorbing A09).

A ticket, incident, problem, verification or knowledge record carrying a vsb_id is that entity's. Who reads it:
  * the entity's OWNER, by account id (agentic_core/auth/owner_ids.is_owner: an administrator only when they own it);
  * the platform's administrators ONLY through federation (agentic_core/ops/federation.py): counts of (service kind,
    failure class) with no text, no person and no entity id; one incident's records only while the entity owner's dated
    consent for it is current AND G08's admin_reach holds for the entity (a customer business needs the access grant
    its owner gave: agentic_core/auth/access_grants.py), each read logged on the consent;
  * nobody else. Another entity's owner, a member, a reviewer, a loop principal and an administrator without consent
    are answered exactly as an id naming nothing (the same status and body: NOT_FOUND below).
A record with no vsb_id is the platform's, decided by its own route as before. With sign-in off there is one person,
who owns every entity (as owner_ids.is_owner says).
"""
from __future__ import annotations

from typing import Any, Dict, Optional

NOT_FOUND = "VSB {vsb_id} not found."
NOT_FOUND_RECORD = "no {kind} {rid}"


class NotFound(Exception):
    """Answered as an id that names nothing (404, the same body)."""

    def __init__(self, detail: str):
        super().__init__(detail)
        self.status = 404
        self.detail = detail


def entity_of(rec: Any) -> Optional[str]:
    v = rec.get("vsb_id") if isinstance(rec, dict) else None
    return v if isinstance(v, str) and v else None


def load_entity(vsb_id: Any) -> Optional[Dict[str, Any]]:
    if not isinstance(vsb_id, str) or not vsb_id or len(vsb_id) > 200:
        return None
    try:
        from agentic_core.api.vsb import _load_vsb
        ent = _load_vsb(vsb_id)
    except (OSError, ValueError):
        return None
    except Exception:                                   # noqa: BLE001 - an entity that cannot be read is none
        return None
    return ent if isinstance(ent, dict) else None


def owns(user: Any, vsb_id: Any) -> bool:
    """Whether this caller is the entity's owner (by account id). An entity that does not exist is owned by nobody."""
    ent = load_entity(vsb_id)
    if ent is None:
        return False
    from agentic_core.auth import owner_ids
    if user is not None and not isinstance(user, dict):
        return False
    return bool(owner_ids.is_owner(user, ent))


def owner_entity(user: Any, vsb_id: Any) -> Dict[str, Any]:
    """The entity, for its owner; NotFound (the unknown id's answer) for everyone else."""
    ent = load_entity(vsb_id)
    if ent is None or not owns(user, vsb_id):
        raise NotFound(NOT_FOUND.format(vsb_id=str(vsb_id)[:200]))
    return ent


def may_read(user: Any, rec: Any, kind: str = "incident") -> bool:
    """Whether this caller reads this entity-scoped record: its entity's owner; an administrator only for an incident
    under a current consent and admin_reach (logged by federation.admin_read). A record of no entity: False here (the
    platform's own route decides it)."""
    vid = entity_of(rec)
    if vid is None:
        return False
    if owns(user, vid):
        return True
    if kind != "incident":
        return False
    from agentic_core.ops import federation
    return federation.admin_may_read(user, rec)
