"""W3310 (AP-11, P17.11; merged round G42) - ENTITIES AS A2A AGENTS WITHIN ONE INSTANCE.

EACH ENTITY'S INTERNAL AGENT CARD (card): its id, the skills it may be asked under an agreement (the S0 reads of its
MCP profile that an MCP-C01 agreement can name: entity.overview, entity.cascades), the protocol fields of its
mcp_profile (AP-33, the interop genome: namespaces allowed, outward false, listener false, derived_from, state) and the
ids and states of the agreements naming it now. In-process only: no URL, host, port, person, account, owner name,
model id or private record. It is read by the entity's owner (the caller's own route or terminal), never published:
publishing any card is P17.43, the Owner's.

AN ENTITY'S TASK TO ANOTHER (send): in-process, no network and no peer, through the ONE admission order
(agentic_core/interop/admit.py, its entity lane) with BOTH entity ids: the lane's switch A2A_ENTITIES (off), the
perimeter's HEAD, a person (the sending entity's owner) asking, an MCP-C01 agreement in force naming exactly that
operation (no agreement: refused; mitosis and every lineage give none, so a parent reaches no child's records and no
child its parent's), neither entity a child's, a customer business's (BM-03) or the QEP's. The answer is the provider
entity's own projection only (agentic_core/mcp/projections.py: entity_metadata; never another entity's records, never
the asking entity's), shaped as an A2A 1.0 Task whose artifact is the projection, marked material. Every act, answered
or refused, writes one UEG fact carrying both entities' ids, the operation, the agreement's id and the outcome (ids and
a digest only).

A CARD NAMES ONLY WHAT THE LANE ANSWERS (G159, FU-3456). "skills" lists a read only where another entity could be
answered it: an entity the lane never reaches (admit.entity_never_reached: a customer business's, a child's, the QEP's)
lists none, and "unreachable" says why. THE P16 RIDER: migration.status (MCP-A03's tool, merged round G41: ids, counts
and states only) is a customer business's OWNER'S OWN read, through the owner's own grant, so it is under "owner_reads"
and never a skill: no agreement can name it and no A2A task carries it.

Nothing here listens, connects, fetches, sends, enqueues a job or reaches a model; nothing decides or approves."""
from __future__ import annotations

import hashlib
import json
import os
import uuid
from typing import Any, Dict, List, Optional

from agentic_core.interop.a2a import types as T

PROTOCOL = "A2A"
SWITCH = "A2A_ENTITIES"
BINDING = "IN_PROCESS"
CARD_VERSION = "1"
#  the skills an entity's internal card may list: the S0 reads an MCP-C01 agreement can name
SKILLS = ("entity.overview", "entity.cascades")
RIDER = "migration.status"
UEG_TYPE = "interop.a2a.entity"


def _ae():
    from agentic_core.assurance import entity as ae
    return ae


def _entity(vsb_id: Any) -> Optional[Dict[str, Any]]:
    from agentic_core.mcp import grants
    return grants._entity(vsb_id) if isinstance(vsb_id, str) else None


def _rider_present() -> bool:
    from agentic_core.mcp import projections
    return callable(getattr(projections, "migration_status", None))


def card(vsb_id: Any) -> Dict[str, Any]:
    """The entity's internal Agent Card (ids, words and states only). Raises KeyError for an id naming no entity."""
    from agentic_core.auth import owner_ids
    from agentic_core.interop import admit
    from agentic_core.mcp import federation
    ent = _entity(vsb_id)
    if ent is None:
        raise KeyError("no entity by that id")
    prof = _ae().mcp_profile(ent)
    proto = dict(prof.get("protocol") or {})
    never = admit.entity_never_reached(vsb_id, ent)
    allowed = [s for s in SKILLS if s in (prof.get("projections_allowed") or [])] \
        if proto.get("namespaces_allowed") and not never else []
    skills = [{"id": s, "name": s, "description": "an S0 read of this entity, answered only under an agreement naming "
                                                  "it", "tags": ["entity_metadata"], "inputModes": ["application/json"],
               "outputModes": ["application/json"]} for s in allowed]
    own = [{"id": RIDER, "description": "the migration's state, read by this entity's own owner through their own grant; "
                                        "no agreement can name it and no A2A task carries it: ids, counts and states "
                                        "only"}] if owner_ids.is_customer_entity(vsb_id) and _rider_present() else []
    agreements = []
    for r in federation.rows():
        if vsb_id in (r.get("provider"), r.get("consumer")):
            agreements.append({"id": r.get("id"), "side": "provider" if r.get("provider") == vsb_id else "consumer",
                               "tools": list(r.get("tools") or []), "state": federation.state_of(r)})
    out = {"name": "Workstation entity", "entity": vsb_id, "version": CARD_VERSION,
           "description": ("An entity of this instance, reached in-process by another entity only under an agreement "
                           "both owners made; internal, never published."),
           "supportedInterfaces": [{"url": "in-process", "protocolBinding": BINDING,
                                    "protocolVersion": T.PROTOCOL_VERSION}],
           "capabilities": {"streaming": False, "pushNotifications": False, "extendedAgentCard": False},
           "skills": skills, "unreachable": never, "owner_reads": own, "protocol": proto, "agreements": agreements,
           "switch": {"name": SWITCH, "on": os.environ.get(SWITCH) == "true"}}
    bad = problems(out)
    if bad:
        raise ValueError("refused: the card would " + "; ".join(bad))
    return out


def problems(c: Any) -> List[str]:
    """What an entity's internal card may never carry: a model id, a host or address, an outward or listening claim, a
    skill outside SKILLS (what an agreement can name)."""
    from agentic_core.interop.a2a import card as _card
    from agentic_core.model_tag import MODEL_ID
    text = json.dumps(c, ensure_ascii=False)
    out = []
    if MODEL_ID.search(text):
        out.append("name a model id")
    if _card._HOSTISH.search(text):
        out.append("name a host or an address")
    proto = c.get("protocol") if isinstance(c, dict) else None
    if isinstance(proto, dict) and (proto.get("outward") is not False or proto.get("listener") is not False):
        out.append("claim an outward namespace or a listener")
    for s in (c.get("skills") or []) if isinstance(c, dict) else []:
        if s.get("id") not in SKILLS:
            out.append("list a skill an agreement cannot name")
            break
    return out


def ueg(from_entity: Any, to_entity: Any, operation: Any, agreement: Any, outcome: str,
        digest: Optional[str] = None) -> None:
    """One UEG fact of an entity's act toward another: both ids, the operation, the agreement, the outcome (ids and a
    digest only; never a body, a name or an account). A fact not written never stops or sends anything."""
    try:
        from agentic_core.gaas.v5 import UEGLogger
        UEGLogger().log({"type": UEG_TYPE, "protocol": PROTOCOL, "from_entity": str(from_entity)[:40],
                         "to_entity": str(to_entity)[:40], "operation": str(operation)[:40],
                         "agreement": str(agreement)[:40] if agreement else None,
                         "payload_sha256": digest, "outcome": str(outcome)[:60]})
    except Exception:                                   # noqa: BLE001
        pass


def qep_screen(body: Any, data_class: Any = None) -> bool:
    """G42 (W3331): whether a message may NOT cross between entities: a declared religious_content class, or a body the
    one rule keeps as religious content (ai/data_class.why_kept: the deterministic religious-content screen; no model).
    A screen that cannot run refuses."""
    if data_class == "religious_content":
        return True
    try:
        from agentic_core.ai import data_class as dc
        why = dc.why_kept(None, str(body))
    except Exception:                                   # noqa: BLE001 - what cannot be screened never crosses
        return True
    return bool(why and why.get("by") == "religious_content")


def _digest(v: Any) -> str:
    return hashlib.sha256(json.dumps(v, sort_keys=True, ensure_ascii=True).encode("utf-8")).hexdigest()


def _answer(operation: str, provider: str) -> Dict[str, Any]:
    from agentic_core.mcp import projections
    if operation == "entity.overview":
        return projections.entity_overview(_entity(provider) or {})
    return projections.entity_cascades(provider)


def send(from_entity: Any, to_entity: Any, operation: Any, *, principal: Any) -> Dict[str, Any]:
    """One entity's task to another, in-process (see the module). Returns an A2A Task: COMPLETED with the provider's
    projection as its one artifact, or REJECTED with the admission's step and sentence (nothing read). Never raises
    for a refusal."""
    from agentic_core.interop import admit
    task_id = "etask-" + uuid.uuid4().hex[:16]
    request = {"operation": str(operation), "from_entity": from_entity, "to_entity": to_entity}
    op = {"protocol": PROTOCOL, "operation": operation, "ingress": "internal", "principal": principal,
          "from_entity": from_entity, "entity": to_entity, "data_class": "entity_metadata",
          "payload_digest": _digest(request)}
    adm = admit.admit(op)
    meta = {"from_entity": from_entity, "to_entity": to_entity, "operation": operation}

    def rejected(r: Any) -> Dict[str, Any]:
        ueg(from_entity, to_entity, operation, None, "refused:" + str(getattr(r, "step", "refused")), op["payload_digest"])
        return {"id": task_id, "contextId": task_id, "kind": "task",
                "status": {"state": "TASK_STATE_REJECTED",
                           "message": {"role": "ROLE_AGENT", "messageId": task_id + "-r",
                                       "parts": [{"text": f"{getattr(r, 'step', '')}: {getattr(r, 'why', '')}"}]}},
                "artifacts": [], "metadata": meta}
    if not isinstance(adm, admit.Admitted):
        return rejected(adm)
    try:
        answer = admit.run(adm, lambda: _answer(str(operation), str(to_entity)))
    except admit.Refused as r:
        return rejected(r)
    agreement = adm.op.get("agreement_id")
    ueg(from_entity, to_entity, operation, agreement, "answered", adm.digest)
    return {"id": task_id, "contextId": task_id, "kind": "task", "status": {"state": "TASK_STATE_COMPLETED"},
            "artifacts": [{"artifactId": task_id + "-a", "name": str(operation),
                           "parts": [{"data": answer, "mediaType": "application/json"}],
                           "metadata": {"data_class": "entity_metadata", "material": True}}],
            "metadata": {**meta, "agreement": agreement}}
