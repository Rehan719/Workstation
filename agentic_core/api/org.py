"""AN ENTITY'S ORGANISATION VIEW, SERVED (W2203, merged round R02; P9.3 clauses 4-5).

    GET /api/v1/org/catalogue         G107: Workstation's one catalogue of seats, their records and its own roster
    GET /api/v1/org/{vsb_id}/view     the entity's seats and terms, its AI seats and what each can run, open
                                      assignments by seat, vacancies and service identities (agentic_core/org/view.py)
    POST /api/v1/org/{vsb_id}/service-identity          G111: the entity's owner makes its service identity (or its
                                                        ivva identity), typing the entity's id back
    POST /api/v1/org/{vsb_id}/service-identity/revoke   G111: the entity's owner revokes it, typing the id back; kept
    GET  /api/v1/org/{vsb_id}/design                   G109: the entity's organisation design now (org/design.py)
    POST /api/v1/org/{vsb_id}/design/roles/{seat_id}   G109: the owner activates, pools or makes a role latent
    POST /api/v1/org/{vsb_id}/design/reread            G109: the owner asks for a re-read; proposals only
    GET  /api/v1/org/{vsb_id}/bd                       G108a: business development's seventeen steps and opportunities
    POST /api/v1/org/{vsb_id}/bd                       G108a: a person opens an opportunity (a commission)
    POST /api/v1/org/{vsb_id}/bd/{commission_id}/move  G108a: one move of its path ("platform": the administrator's)
    GET  /api/v1/org/{vsb_id}/vitals                   G117: the entity's vital signs from its own records, each with
                                                       its source and setpoint (agentic_core/organism/vitals.py)
    POST /api/v1/org/{vsb_id}/vitals/setpoints         G117: the owner states one sign's target range, with a reason
    GET  /api/v1/org/coverage                          G113: the measured coverage matrix, as generated
    GET  /api/v1/org/{vsb_id}/tree                     G113: the organisation tree ("platform": the administrator's)
    GET  /api/v1/org/{vsb_id}/roles/{seat_id}          G113: one role's page (read only)
    GET  /api/v1/org/{vsb_id}/ivva                     G130: the entity's own IVVA, for its owner (read-only)
    POST /api/v1/org/{vsb_id}/ivva/start               G130: the entity's owner starts one of its checks
    POST /api/v1/org/{vsb_id}/ivva/switch              G130: the entity's owner sets its schedule, typing its id back
    POST /api/v1/org/{vsb_id}/ivva/requests/{request_id}   G130: the owner records a request sent, answered, recorded

MEMBERS ONLY (agentic_core/org/membership.py, W2202): the entity's owner and the holders of its appointed fills. Every
other caller - another entity's owner, a person whose fill ended, and an administrator who holds no seat in it - is
answered exactly as for an id that names no entity (404, the same words as GET /api/v1/people/{vsb_id}/seats gives),
never with a 403 that would say the entity exists. Then the hold: with sign-in on the view, which shows the seats of
hold H26, answers only the Owner's review accounts (agentic_core/api/people.py's gate_h26), every other account 423.
With sign-in off it answers the Owner, the single user.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException

from agentic_core.auth.core import get_current_user

router = APIRouter(prefix="/api/v1/org", tags=["organisation"])


@router.get("/catalogue")
async def organisation_catalogue(user: dict | None = Depends(get_current_user)):
    """G107 (P18.1; FU-3121) - WORKSTATION'S ONE CATALOGUE, READ ONLY: every seat with its record (remit, inputs and
    outputs, authority, reporting line, the seats it is kept apart from, the census ids it plays, its standing duties,
    default state and activation, what runs for it measured from the code) and the catalogue's own findings, and the
    platform's own roster (agentic_core/api/people.py platform_roster_seats). It names no person and writes nothing;
    with sign-in on it asks who is calling (get_current_user). The coverage matrix is docs/ORGANISATION_COVERAGE.json."""
    from agentic_core.api import people, swarm
    from agentic_core.config import StoreUnavailable
    seats = swarm.catalogue()
    try:
        roster = people.platform_roster_seats()
    except StoreUnavailable as e:
        raise HTTPException(status_code=503, detail=f"{e}. Nothing was written.")
    return {"scope": swarm.CATALOGUE_SCOPE, "seats": seats, "total": len(seats),
            "findings": swarm.check_catalogue(seats), "roster": roster,
            "human_reserved": list(swarm.HUMAN_RESERVED), "states": swarm.STATES,
            "coverage": "docs/ORGANISATION_COVERAGE.json (scripts/organisation_coverage.py renders it)",
            "basis": ("read from the registries that hold each seat (the Board, the C-suite, the centres, the BTO's "
                      "units and the IVVA agency, at arm's length); what runs for a seat is measured from the code "
                      "that engages it, and a seat nothing engages says 'charter only'. Every seat is an AI seat a "
                      "person may fill; none decides.")}


@router.get("/{vsb_id}/view")
async def organisation_view(vsb_id: str, user: dict | None = Depends(get_current_user)):
    """The organisation view, for a member of the entity only (404 to anyone else, as for no entity; then H26)."""
    from agentic_core.api import people
    from agentic_core.config import StoreUnavailable
    from agentic_core.org import membership, view
    u = user if isinstance(user, dict) else None
    vid = str(vsb_id)[:120]
    vsb = membership.entity_record(vid)
    try:
        member = vsb is not None and membership.is_member(u, vid)
    except StoreUnavailable as e:
        raise HTTPException(status_code=503, detail=f"{e}. Nothing was written.")
    if not member:
        raise HTTPException(status_code=404, detail=people.NOT_YOURS.format(vsb_id=str(vsb_id)[:80]))
    people.gate_h26(u)
    return view.view(vid, vsb, people._viewer(vsb, u))


#  ══ G111 (P18.5; FU-3124, FU-3126) - THE ENTITY OWNER'S ACT THAT MAKES (AND REVOKES) ITS SERVICE IDENTITY ═══════════
#  agentic_core/auth/entity_service.py: one per entity, in the one users store, no password and no sign-in, never a
#  person. Only the entity's owner, a person at their own session, typing the entity's id back (w1797's pattern);
#  anyone else is answered as for an id that names no entity (404). Workstation's own ("platform") is the Owner's
#  command on the machine, never this route. Nothing outward; no name, no secret.
from pydantic import BaseModel as _BM111, ConfigDict as _CD111   # noqa: E402
from typing import Literal as _Lit111                            # noqa: E402

SERVICE_IDENTITY_NOT_FOUND = "No entity was found by that id."


class ServiceIdentityIn(_BM111):
    model_config = _CD111(extra="forbid")
    kind: _Lit111["entity", "ivva"] = "entity"
    typed: str


def _service_identity_act(vsb_id: str, req: ServiceIdentityIn, user, act: str) -> dict:
    from agentic_core.auth import entity_service as es
    from agentic_core.config import StoreUnavailable
    u = user if isinstance(user, dict) else None
    vid = str(vsb_id)
    if not es.SCOPE_RE.fullmatch(vid):
        raise HTTPException(status_code=404, detail=SERVICE_IDENTITY_NOT_FOUND)
    why = es.owner_refusal(vid, u)
    if why == "not found" or (why and vid == es.PLATFORM):
        raise HTTPException(status_code=404, detail=SERVICE_IDENTITY_NOT_FOUND)
    if why:
        raise HTTPException(status_code=403, detail=why)
    if req.typed != vid:
        raise HTTPException(status_code=422, detail=("Type the entity's id back to confirm: what was typed is not "
                                                     "it. Nothing was changed."))
    kind = es.IVVA_KIND if req.kind == "ivva" else es.ENTITY_KIND
    from agentic_core.auth.owner_ids import account_id_of
    try:
        out, why = (es.make if act == "make" else es.revoke)(vid, kind, f"the entity's owner ({account_id_of(u) or 'the one person, sign-in off'})")
    except StoreUnavailable as e:
        raise HTTPException(status_code=503, detail=f"{e}. Nothing was written.")
    if why:
        raise HTTPException(status_code=409, detail=f"Refused: {why}. Nothing was changed.")
    if act == "make":
        return {"service_identity": {"said": es.SAID_AS[kind], "scope": vid, "made_at": out["made_at"],
                                     "password": False, "sign_in": False, "counted_as_person": False,
                                     **({"grants": out["grants"], "grants_are": "read only"}
                                        if kind == es.IVVA_KIND else {})},
                "said": f"Made: {es.SAID_AS[kind]}. No password, no sign-in, never a person; {es.DECIDE_RULE}."}
    return {"revoked": {"said": es.SAID_AS[kind], "scope": vid, "at": out["revoked_at"]},
            "said": "Revoked: the entity's jobs stop from their next claim. The account is kept, so what it did stays "
                    "attributed to it."}


@router.post("/{vsb_id}/service-identity")
async def make_service_identity(vsb_id: str, req: ServiceIdentityIn, user: dict | None = Depends(get_current_user)):
    """G111 (FU-3124) - the entity's owner makes its service identity (kind entity) or its ivva identity (kind ivva,
    grants that only read), typing the entity's id back. One per kind per entity: a second make is refused (409)."""
    return _service_identity_act(vsb_id, req, user, "make")


@router.post("/{vsb_id}/service-identity/revoke")
async def revoke_service_identity(vsb_id: str, req: ServiceIdentityIn, user: dict | None = Depends(get_current_user)):
    """G111 (FU-3126) - the entity's owner revokes it (core.revoke_access), typing the entity's id back; the entity's
    jobs stop from their next claim and the account is kept."""
    return _service_identity_act(vsb_id, req, user, "revoke")


#  ══ G109 (P18.3; FU-3142..FU-3148) - AN ENTITY'S ORGANISATION, DESIGNED FOR IT (agentic_core/org/design.py) ═════════
#  The design is read by whoever may reach the entity (entity_for_caller: its owner, or an administrator); every other
#  caller is answered exactly as for an id that names nothing (404). A role changes only by the entity's owner, a
#  person: a machine, a loop principal or a service identity is refused 403 once the entity is reached, anyone else
#  404. A move to active also needs the owner's approved vsb_evolution Change Control record naming it. A re-read
#  files proposals and applies nothing. The design names no person.
from pydantic import BaseModel as _BM109, ConfigDict as _CD109, Field as _F109   # noqa: E402


class DesignActIn(_BM109):
    model_config = _CD109(extra="forbid")
    to: str = _F109(..., max_length=12)
    #  G145 (FU-3217 (c)) - the seat's id typed back, read by the server too, not the page alone
    typed: str = _F109(..., max_length=64)
    #  G145 (FU-3175 (d)) - to "cadence" (with the duty's key) or "mandate": the role's new terms
    value: str | None = _F109(None, max_length=300)
    duty_key: str | None = _F109(None, max_length=80)
    reason: str = _F109(..., min_length=1, max_length=300)
    cca_id: str | None = _F109(None, max_length=40)
    #  G112 (FU-3173) - the filed proposal the owner applies: it needs its approved Change Control record, any state
    proposal_id: str | None = _F109(None, max_length=20)


class RereadIn(_BM109):
    model_config = _CD109(extra="forbid")
    change: str = _F109(..., min_length=1, max_length=160)


def _design_entity109(vsb_id: str, user):
    from agentic_core.api import people
    from agentic_core.api.vsb import entity_for_caller
    u = user if isinstance(user, dict) else None
    vsb = entity_for_caller(str(vsb_id)[:120], u)
    if not isinstance(vsb, dict):
        raise HTTPException(status_code=404, detail=people.NOT_YOURS.format(vsb_id=str(vsb_id)[:80]))
    return vsb, u


def _design_owner109(vsb_id: str, user):
    from agentic_core.api import people
    from agentic_core.org import design
    vsb, u = _design_entity109(vsb_id, user)
    if design.is_machine(u):
        raise HTTPException(status_code=403, detail=design.MACHINE_REFUSED)
    people._owner_only(vsb, u)
    return vsb, u


def _design_answer109(vsb):
    from agentic_core.config import StoreUnavailable
    from agentic_core.org import design
    try:
        rec = design.current(vsb)
    except StoreUnavailable as e:
        raise HTTPException(status_code=503, detail=f"{e}. Nothing was written.")
    if rec is None:
        return {"vsb_id": vsb.get("vsb_id"), "designed": False,
                "basis": ("this entity was made before the organisation designer (G109): it reads as before, with "
                          "the AI CEO and the cascade's default officers")}
    return {"vsb_id": vsb.get("vsb_id"), "designed": True, "design": rec, "applies_nothing": design.APPLIES_NOTHING}


@router.get("/{vsb_id}/design")
async def organisation_design(vsb_id: str, user: dict | None = Depends(get_current_user)):
    """G109 - the entity's organisation design now: each role active, latent or pooled with its reason, the record's
    facets, the composed stages, the owner's acts and the open proposals. Reads; writes nothing."""
    vsb, _ = _design_entity109(vsb_id, user)
    return _design_answer109(vsb)


@router.post("/{vsb_id}/design/roles/{seat_id}")
async def organisation_design_act(vsb_id: str, seat_id: str, body: DesignActIn,
                                  user: dict | None = Depends(get_current_user)):
    """G109 (FU-3147) - the entity's owner moves one role to active (with its approved Change Control record), pooled
    or latent, with a reason; kept in the design's history, never deleted. G112 (FU-3173): naming a filed proposal,
    the move is that proposal's and needs its approved Change Control record whatever the state."""
    from agentic_core.config import StoreUnavailable
    from agentic_core.org import design
    vsb, u = _design_owner109(vsb_id, user)
    sid = str(seat_id)[:64]
    if body.typed != sid:
        raise HTTPException(status_code=422, detail=ROSTER_TYPED_REFUSED)
    try:
        if body.to in ("cadence", "mandate"):
            rec = design.change_terms(vsb, sid, body.to, body.value, body.reason, u, body.cca_id, body.duty_key,
                                      body.proposal_id)
        else:
            rec = design.act(vsb, sid, body.to, body.reason, u, body.cca_id, body.proposal_id)
    except design.Refused as e:
        raise HTTPException(status_code=e.status, detail=e.detail)
    except StoreUnavailable as e:
        raise HTTPException(status_code=503, detail=f"{e}. Nothing was written.")
    return {"recorded": rec, **_design_answer109(vsb)}


@router.post("/{vsb_id}/design/reread")
async def organisation_design_reread(vsb_id: str, body: RereadIn, user: dict | None = Depends(get_current_user)):
    """G109 (FU-3146) - the owner asks the designer to re-read the record on a change they name; it files proposals
    for the owner and applies nothing."""
    from agentic_core.config import StoreUnavailable
    from agentic_core.org import design
    vsb, _ = _design_owner109(vsb_id, user)
    try:
        filed = design.reread(vsb, body.change)
    except StoreUnavailable as e:
        raise HTTPException(status_code=503, detail=f"{e}. Nothing was written.")
    return {"proposed": filed, **_design_answer109(vsb)}



#  ══ G108a (P18.2 part 1; FU-3162..FU-3166) - BUSINESS DEVELOPMENT ON THE EXISTING COMMISSIONS (agentic_core/org/bd.py) ═
#  An opportunity is a commission carrying its seventeen steps. An entity's is seen and moved by its founder only (the
#  commission's own rule, commissions.founder_of); Workstation's ("platform") by an administrator only (with sign-in off,
#  the one person). Every other caller is answered exactly as for an id that names no entity (404). The owner's
#  authorisation is a person's typed-back act; a machine is refused 403. Nothing here contacts anyone outside.
class BdOpenIn(_BM109):
    model_config = _CD109(extra="forbid")
    what: str = _F109(..., min_length=1, max_length=500)
    evidence: str = _F109(..., min_length=1, max_length=500)
    customer_ids: list[str] = _F109(default_factory=list, max_length=20)
    parties: list[dict] = _F109(default_factory=list, max_length=20)


class BdMoveIn(_BM109):
    model_config = _CD109(extra="forbid")
    from_step: str = _F109(..., max_length=40)
    to: str = _F109(..., max_length=40)
    seat_id: str | None = _F109(None, max_length=64)
    evidence: str = _F109(..., min_length=1, max_length=500)
    typed: str | None = _F109(None, max_length=40)
    customer_ids: list[str] = _F109(default_factory=list, max_length=20)
    parties: list[dict] = _F109(default_factory=list, max_length=20)


def _bd_scope108(vsb_id: str, user):
    """(scope, entity or None, caller): Workstation's to an administrator; an entity's to its founder; else 404."""
    from agentic_core.api import commissions as cm
    from agentic_core.api import people
    from agentic_core.org import bd
    u = user if isinstance(user, dict) else None
    vid = str(vsb_id)[:120]
    if vid == bd.PLATFORM:
        if cm._admin(u):
            return bd.PLATFORM, None, u
        raise HTTPException(status_code=404, detail=people.NOT_YOURS.format(vsb_id=vid[:80]))
    from agentic_core.api.vsb import entity_for_caller
    vsb = entity_for_caller(vid, u)
    if not isinstance(vsb, dict) or not cm.founder_of(vid, u):
        raise HTTPException(status_code=404, detail=people.NOT_YOURS.format(vsb_id=vid[:80]))
    return vid, vsb, u


def _bd108(fn, *a, **k):
    from agentic_core.config import StoreUnavailable
    from agentic_core.org import bd
    try:
        return fn(*a, **k)
    except bd.Refused as e:
        raise HTTPException(status_code=e.status, detail=e.detail)
    except StoreUnavailable as e:
        raise HTTPException(status_code=503, detail=f"{e}. Nothing was written.")


@router.get("/{vsb_id}/bd")
async def business_development(vsb_id: str, user: dict | None = Depends(get_current_user)):
    """G108a - the seventeen steps with their lead seats, the CBDO's state here, the Board's oversight, the scope's
    opportunities and (for an entity) the path Genesis drafted. Reads; writes nothing."""
    from agentic_core.org import bd
    scope, vsb, _ = _bd_scope108(vsb_id, user)
    return _bd108(bd.listing, scope, vsb)


@router.post("/{vsb_id}/bd")
async def business_development_open(vsb_id: str, body: BdOpenIn, user: dict | None = Depends(get_current_user)):
    """G108a (FU-3163) - a person opens an opportunity: a commission at the first step, with its evidence."""
    from agentic_core.org import bd
    scope, vsb, u = _bd_scope108(vsb_id, user)
    c = _bd108(bd.open_opportunity, scope, vsb, body.what, body.evidence, u, body.customer_ids, body.parties)
    return {"opportunity": bd.shown(c), "said": bd.DRAFT_SAID}


@router.post("/{vsb_id}/bd/{commission_id}/move")
async def business_development_move(vsb_id: str, commission_id: str, body: BdMoveIn,
                                    user: dict | None = Depends(get_current_user)):
    """G108a (FU-3163..FU-3166) - one move of the path, by the step's lead seat or its officer, with its evidence; the
    owner's authorisation by a person typing the id back; nothing after it without it; drafts only."""
    from agentic_core.org import bd
    scope, vsb, u = _bd_scope108(vsb_id, user)
    return _bd108(bd.move, scope, vsb, str(commission_id)[:40], body.from_step, body.to, body.seat_id,
                  body.evidence, u, body.typed, body.customer_ids, body.parties)


#  ══ G108b (P18.2 part 2; FU-3184..FU-3188) - BUSINESS DEVELOPMENT RECORDS AND MEASURES (agentic_core/org/bd_measures.py)
#  On G108a's opportunities, in the one commission store: a person's records on an opportunity (made-up parties,
#  interactions as drafts, evidence and competitor benchmarks with their source and date); the fifteen measures computed
#  only from recorded facts, each figure labelled actual, forecast, assumed or simulated, or "not measured"; and the
#  caller's OWN planning document (a person's typed assumed or forecast figures, "your assumption", shown to them
#  alone). The same scope rule as G108a's: an entity's to its founder, "platform" to an administrator; others 404.
class BdRecordIn(_BM109):
    model_config = _CD109(extra="forbid")
    kind: str = _F109(..., max_length=20)
    name: str | None = _F109(None, max_length=200)
    party: str | None = _F109(None, max_length=20)
    made_up: bool | None = None
    with_: str | None = _F109(None, alias="with", max_length=20)
    channel: str | None = _F109(None, max_length=20)
    text: str | None = _F109(None, max_length=500)
    source: str | None = _F109(None, max_length=300)
    dated: str | None = _F109(None, max_length=10)
    competitor: str | None = _F109(None, max_length=200)
    measure: str | None = _F109(None, max_length=120)
    figure: float | None = None
    unit: str | None = _F109(None, max_length=20)


class BdPlanIn(_BM109):
    model_config = _CD109(extra="forbid")
    measure: str = _F109(..., max_length=40)
    figure: float
    unit: str = _F109(..., max_length=20)
    label: str = _F109(..., max_length=20)
    note: str | None = _F109(None, max_length=500)


@router.post("/{vsb_id}/bd/{commission_id}/records")
async def business_development_record(vsb_id: str, commission_id: str, body: BdRecordIn,
                                      user: dict | None = Depends(get_current_user)):
    """G108b (FU-3184, FU-3187) - a person records a made-up party, an interaction (a draft, never sent), evidence or a
    competitor's benchmark (each with its source and date; typed by a person, never fetched) on an opportunity."""
    from agentic_core.org import bd_measures as bm
    scope, _vsb, u = _bd_scope108(vsb_id, user)
    got = body.model_dump(by_alias=True, exclude={"kind"})
    return {"record": _bd108(bm.add_record, scope, str(commission_id)[:40], body.kind, got, u),
            "said": "recorded by a person; nothing was sent"}


@router.get("/{vsb_id}/bd/measures")
async def business_development_measures(vsb_id: str, user: dict | None = Depends(get_current_user)):
    """G108b (FU-3185, FU-3186) - the fifteen measures from recorded facts only, each figure labelled (or not
    measured), the scope's benchmarks, and the caller's own planning document ("your assumption"). Writes nothing."""
    from agentic_core.org import bd_measures as bm
    scope, _vsb, u = _bd_scope108(vsb_id, user)
    return _bd108(bm.measures, scope, u)


@router.post("/{vsb_id}/bd/plan")
async def business_development_plan(vsb_id: str, body: BdPlanIn, user: dict | None = Depends(get_current_user)):
    """G108b (FU-3186) - a person types their own assumed or forecast figure into their own planning document: shown
    only to them, as "your assumption"; the platform generates no forecast."""
    from agentic_core.org import bd_measures as bm
    scope, _vsb, u = _bd_scope108(vsb_id, user)
    return {"figure": _bd108(bm.add_plan_figure, scope, body.model_dump(), u), "said": bm.YOURS}


#  ══ G117 (P18.11; FU-3190..FU-3192) - AN ENTITY'S VITAL SIGNS FROM ITS OWN RECORDS (agentic_core/organism/vitals.py) ═
#  Read by whoever may reach the entity (G109's entity_for_caller: its owner, or an administrator who reaches it); every
#  other caller is answered exactly as for an id that names nothing (404). A setpoint is stated only by the entity's
#  owner, a person: a machine, a loop principal or a service identity 403 once the entity is reached. Reads the
#  entity's own records only; writes nothing but the owner's stated setpoint; decides and triggers nothing.
class SetpointIn(_BM109):
    model_config = _CD109(extra="forbid")
    sign: str = _F109(..., min_length=1, max_length=40)
    low: float | None = None
    high: float | None = None
    reason: str = _F109(..., min_length=1, max_length=300)


@router.get("/{vsb_id}/vitals")
async def organisation_vitals(vsb_id: str, user: dict | None = Depends(get_current_user)):
    """G117 (FU-3190, FU-3191) - the entity's vital signs, each from its own records with its source, "not measured"
    where no record measures it, its stated setpoint or "not set". Reads; writes nothing."""
    from agentic_core.organism import vitals
    vsb, _ = _design_entity109(vsb_id, user)
    return vitals.vitals(str(vsb.get("vsb_id")))


@router.post("/{vsb_id}/vitals/setpoints")
async def organisation_vitals_setpoint(vsb_id: str, body: SetpointIn, user: dict | None = Depends(get_current_user)):
    """G117 (FU-3191) - the entity's owner states one vital sign's target range (both ends nothing: "not set" again),
    with a reason; kept in the setpoints' history, never deleted, never inferred."""
    from agentic_core.config import StoreUnavailable
    from agentic_core.organism import vitals
    vsb, u = _design_owner109(vsb_id, user)
    try:
        rec = vitals.state_setpoint(vsb, body.sign, body.low, body.high, body.reason, u)
    except vitals.Refused as e:
        raise HTTPException(status_code=e.status, detail=e.detail)
    except StoreUnavailable as e:
        raise HTTPException(status_code=503, detail=f"{e}. Nothing was written.")
    return {"recorded": rec, **vitals.vitals(str(vsb.get("vsb_id")))}



#  ══ W2207 (merged round R04; P9.7) - AN ENTITY'S MEETINGS (agentic_core/org/meetings.py) ══════════════════════════════
#  /api/v1/org/{vsb_id}/meetings...: the channels' gate first (agentic_core/api/comms.py _gate: sign-in off 423, a child
#  403, a caller who is not a member of the entity now answered exactly as an id that names nothing, then the hold the
#  organisation's channels and messages are held by, since a meeting's chat is one of its channels); then a meeting the
#  caller does not read (not its organiser or an invitee; a board meeting: not on the Board) is answered the same way.
#  No field marks a meeting's decision: a proposed decision is filed through Change Control and its state is that
#  record's; minutes are a person's adoption of a draft, never an AI's.
from typing import List as _List2207, Optional as _Opt2207       # noqa: E402

from pydantic import BaseModel as _BM2207, ConfigDict as _CD2207, Field as _F2207   # noqa: E402


class MeetingIn(_BM2207):
    model_config = _CD2207(extra="forbid")
    title: str = _F2207(..., min_length=1, max_length=120)
    kind: str = _F2207("ordinary", max_length=20)
    starts_at: str = _F2207(..., max_length=25)
    minutes_length: int = _F2207(60, ge=5, le=600)
    invitees: _List2207[str] = _F2207(default_factory=list, max_length=50,
                                      description="seat ids held by appointed people, or \"owner\"")
    note_taker: _Opt2207[str] = _F2207(None, max_length=48)


class MeetingChangeIn(_BM2207):
    model_config = _CD2207(extra="forbid")          # no "decided" (or any other) field: refused 422
    title: _Opt2207[str] = _F2207(None, min_length=1, max_length=120)
    starts_at: _Opt2207[str] = _F2207(None, max_length=25)
    minutes_length: _Opt2207[int] = _F2207(None, ge=5, le=600)
    state: _Opt2207[str] = _F2207(None, max_length=20)


class RsvpIn(_BM2207):
    model_config = _CD2207(extra="forbid")
    answer: str = _F2207(..., max_length=20)


class AgendaLinkIn(_BM2207):
    model_config = _CD2207(extra="forbid")
    kind: str = _F2207(..., max_length=20)
    id: str = _F2207(..., min_length=1, max_length=120)


class AgendaItemIn(_BM2207):
    model_config = _CD2207(extra="forbid")
    title: str = _F2207(..., min_length=1, max_length=120)
    links: _List2207[AgendaLinkIn] = _F2207(default_factory=list, max_length=10)
    owner_seat: _Opt2207[str] = _F2207(None, max_length=48)


class NotesIn(_BM2207):
    model_config = _CD2207(extra="forbid")
    text: str = _F2207(..., min_length=1, max_length=8000)


class AdoptIn(_BM2207):
    model_config = _CD2207(extra="forbid")
    draft_id: str = _F2207(..., max_length=20)
    text: _Opt2207[str] = _F2207(None, max_length=20000)


class DecisionIn(_BM2207):
    model_config = _CD2207(extra="forbid")
    title: str = _F2207(..., min_length=1, max_length=120)
    change_type: str = _F2207(..., max_length=40)
    description: str = _F2207(..., min_length=1, max_length=4000)


def _meet(fn, *a, **kw):
    from agentic_core.api import comms as comms_api
    from agentic_core.org import meetings
    try:
        return fn(*a, **kw)
    except meetings.NotYours:
        raise HTTPException(status_code=404, detail=comms_api.NOT_FOUND)
    except meetings.Refused as e:
        raise HTTPException(status_code=e.status, detail=e.detail)


def _meeting_gate(vsb_id: str, user):
    from agentic_core.api import comms as comms_api
    return comms_api._gate(vsb_id, user if isinstance(user, dict) else None)


@router.get("/{vsb_id}/meetings")
def meetings_list(vsb_id: str, user: dict | None = Depends(get_current_user)):
    """The caller's meetings in this entity (its organiser, an invitee, or on its Board for a board meeting)."""
    from agentic_core.org import meetings
    vid, u, me, here = _meeting_gate(vsb_id, user)
    return {"vsb_id": vid, "meetings": _meet(meetings.mine, vid, me, here), "draft_label": meetings.DRAFT_LABEL}


@router.post("/{vsb_id}/meetings")
def meeting_make(vsb_id: str, body: MeetingIn, user: dict | None = Depends(get_current_user)):
    """A member calls a meeting naming invitees by seat (a board meeting: the owner, the Board invited); its chat is
    a channel made with it."""
    from agentic_core.org import meetings
    vid, u, me, here = _meeting_gate(vsb_id, user)
    m = _meet(meetings.create, vid, me, here, body.title, body.kind, body.starts_at, body.minutes_length,
              list(body.invitees), body.note_taker)
    return meetings.shown(m, vid, me, here)


@router.get("/{vsb_id}/meetings/{meeting_id}")
def meeting_read(vsb_id: str, meeting_id: str, user: dict | None = Depends(get_current_user)):
    from agentic_core.org import meetings
    vid, u, me, here = _meeting_gate(vsb_id, user)
    m = _meet(meetings.find, vid, str(meeting_id)[:20], me, here)
    return meetings.shown(m, vid, me, here)


@router.put("/{vsb_id}/meetings/{meeting_id}")
def meeting_change(vsb_id: str, meeting_id: str, body: MeetingChangeIn, user: dict | None = Depends(get_current_user)):
    """The organiser changes the title, start, length or state (held, cancelled); there is no other field."""
    from agentic_core.org import meetings
    vid, u, me, here = _meeting_gate(vsb_id, user)
    _meet(meetings.find, vid, str(meeting_id)[:20], me, here)
    fields = {k: v for k, v in body.model_dump().items() if v is not None}
    m = _meet(meetings.change, vid, str(meeting_id), me, here, fields)
    return meetings.shown(m, vid, me, here)


@router.put("/{vsb_id}/meetings/{meeting_id}/rsvp")
def meeting_rsvp(vsb_id: str, meeting_id: str, body: RsvpIn, user: dict | None = Depends(get_current_user)):
    """The caller's own answer (going, not going); the organiser sees counts only."""
    from agentic_core.org import meetings
    vid, u, me, here = _meeting_gate(vsb_id, user)
    _meet(meetings.find, vid, str(meeting_id)[:20], me, here)
    m = _meet(meetings.rsvp, vid, str(meeting_id), me, here, body.answer)
    return meetings.shown(m, vid, me, here)


@router.post("/{vsb_id}/meetings/{meeting_id}/joined")
def meeting_joined(vsb_id: str, meeting_id: str, user: dict | None = Depends(get_current_user)):
    """The caller's own "I joined" (no time kept); the organiser sees a count only."""
    from agentic_core.org import meetings
    vid, u, me, here = _meeting_gate(vsb_id, user)
    _meet(meetings.find, vid, str(meeting_id)[:20], me, here)
    m = _meet(meetings.joined, vid, str(meeting_id), me, here)
    return meetings.shown(m, vid, me, here)


@router.post("/{vsb_id}/meetings/{meeting_id}/agenda")
def meeting_agenda_add(vsb_id: str, meeting_id: str, body: AgendaItemIn, user: dict | None = Depends(get_current_user)):
    """The organiser adds an agenda item; its links render only where the reader may read the target."""
    from agentic_core.org import meetings
    vid, u, me, here = _meeting_gate(vsb_id, user)
    _meet(meetings.find, vid, str(meeting_id)[:20], me, here)
    _meet(meetings.add_item, vid, str(meeting_id), me, here, body.title,
          [lk.model_dump() for lk in body.links], body.owner_seat)
    return meetings.shown(_meet(meetings.find, vid, str(meeting_id), me, here), vid, me, here)


@router.put("/{vsb_id}/meetings/{meeting_id}/agenda/{item_id}/notes")
def meeting_notes(vsb_id: str, meeting_id: str, item_id: str, body: NotesIn,
                  user: dict | None = Depends(get_current_user)):
    """The named note-taker types an item's notes: a version appended, every version kept."""
    from agentic_core.org import meetings
    vid, u, me, here = _meeting_gate(vsb_id, user)
    _meet(meetings.find, vid, str(meeting_id)[:20], me, here)
    return _meet(meetings.type_notes, vid, str(meeting_id), str(item_id)[:20], me, here, body.text)


@router.post("/{vsb_id}/meetings/{meeting_id}/draft-minutes")
def meeting_draft(vsb_id: str, meeting_id: str, user: dict | None = Depends(get_current_user)):
    """An AI draft of the minutes, made by the platform's own engine from the typed notes only, labelled a draft."""
    from agentic_core.org import meetings
    vid, u, me, here = _meeting_gate(vsb_id, user)
    return _meet(meetings.draft, vid, str(meeting_id)[:20], me, here)


@router.post("/{vsb_id}/meetings/{meeting_id}/minutes/adopt")
def meeting_adopt(vsb_id: str, meeting_id: str, body: AdoptIn, user: dict | None = Depends(get_current_user)):
    """The organiser or the note-taker adopts minutes from a draft (editing them if they wish); an AI never does."""
    from agentic_core.org import meetings
    vid, u, me, here = _meeting_gate(vsb_id, user)
    _meet(meetings.find, vid, str(meeting_id)[:20], me, here)
    return _meet(meetings.adopt, vid, str(meeting_id), me, here, u, body.draft_id, body.text)


@router.post("/{vsb_id}/meetings/{meeting_id}/agenda/{item_id}/decisions")
async def meeting_decision(vsb_id: str, meeting_id: str, item_id: str, body: DecisionIn,
                           user: dict | None = Depends(get_current_user)):
    """A proposed decision is FILED through Change Control with the entity's id and the item's reference; the answer is
    the record's live state, or "not filed: {reason}" in Change Control's words."""
    from agentic_core.api import comms as comms_api
    from agentic_core.org import meetings
    vid, u, me, here = _meeting_gate(vsb_id, user)
    _meet(meetings.find, vid, str(meeting_id)[:20], me, here)
    try:
        return await meetings.propose(vid, str(meeting_id), str(item_id)[:20], me, here, u, body.title,
                                      body.change_type, body.description)
    except meetings.NotYours:
        raise HTTPException(status_code=404, detail=comms_api.NOT_FOUND)
    except meetings.Refused as e:
        raise HTTPException(status_code=e.status, detail=e.detail)


#  ══ G17 (merged round absorbing R05, R08 and R09: W2208, W2209, W2213, W2214, W2215; FU-2275) ══════════════════════════
#  Every route below asks the organisation's channels' gate first (agentic_core/api/comms.py _gate: sign-in off 423, a
#  child's account 403, a caller who is not a member of the entity now answered exactly as an id that names nothing, then
#  the hold H44), then the record's own readers (each answered as for an id that names nothing otherwise). The live
#  routes and a meeting's records then ask the live sessions' hold (H15). No route here deletes anything, and no AI
#  approves, decides, checks or accepts anything.
HELD_LIVE = ("Held: live meetings and their recording and transcription store are built and held from the public until "
             "a recording policy, its review and the Owner's dated release. They are open only to the Owner's review "
             "accounts (hold H15), and this account is not one of them. Nothing was read or written.")


def _g17(fn, *a, **kw):
    """One mapping of the organisation's refusals: an id the caller does not read is the channels' NOT_FOUND."""
    from agentic_core.api import comms as comms_api
    from agentic_core.live import rooms
    from agentic_core.org import (ai_participant, assignments, envelope, knowledge, meeting_store, meetings,
                                  observations)
    nf = (meetings.NotYours, assignments.NotYours, knowledge.NotYours, meeting_store.NotYours, ai_participant.NotYours)
    refused = (meetings.Refused, assignments.Refused, knowledge.Refused, meeting_store.Refused, ai_participant.Refused,
               observations.Refused, envelope.Refused, rooms.Refused)
    try:
        return fn(*a, **kw)
    except nf:
        raise HTTPException(status_code=404, detail=comms_api.NOT_FOUND)
    except refused as e:
        raise HTTPException(status_code=e.status, detail=e.detail)


async def _g17_async(coro_fn, *a, **kw):
    from agentic_core.api import comms as comms_api
    from agentic_core.org import ai_participant, assignments, envelope, knowledge
    try:
        return await coro_fn(*a, **kw)
    except (assignments.NotYours, knowledge.NotYours, ai_participant.NotYours):
        raise HTTPException(status_code=404, detail=comms_api.NOT_FOUND)
    except (assignments.Refused, knowledge.Refused, ai_participant.Refused, envelope.Refused) as e:
        raise HTTPException(status_code=e.status, detail=e.detail)


def _hold_live(u) -> None:
    from agentic_core import holds
    if not holds.is_open("H15", u):
        raise HTTPException(status_code=423, detail=HELD_LIVE)


# ── W2208 - assignments (and FU-2275, a meeting's actions) ────────────────────────────────────────────────────────────
class EvidenceIn(_BM2207):
    model_config = _CD2207(extra="forbid")
    kind: str = _F2207(..., max_length=20)
    id: str = _F2207(..., min_length=1, max_length=120)


class AssignmentFields(_BM2207):
    model_config = _CD2207(extra="forbid")
    objective: str = _F2207(..., min_length=1, max_length=400)
    expected_output: str = _F2207(..., min_length=1, max_length=400)
    acceptance_criterion: str = _F2207(..., min_length=1, max_length=400)
    review_seat: str = _F2207(..., max_length=48)
    owner_word: _Opt2207[str] = _F2207(None, max_length=400)
    cca_id: _Opt2207[str] = _F2207(None, max_length=60)
    ic_spec_digest: _Opt2207[str] = _F2207(None, max_length=64)
    dependencies: _List2207[str] = _F2207(default_factory=list, max_length=10)
    uncertainty: _Opt2207[str] = _F2207(None, max_length=400)
    due: _Opt2207[str] = _F2207(None, max_length=10)


class AssignmentIn(AssignmentFields):
    responsible_seat: str = _F2207(..., max_length=48)
    evidence: _List2207[EvidenceIn] = _F2207(default_factory=list, max_length=10)


class OutputIn(_BM2207):
    model_config = _CD2207(extra="forbid")
    text: str = _F2207(..., min_length=1, max_length=8000)


class CheckIn(_BM2207):
    model_config = _CD2207(extra="forbid")
    met: bool
    note: str = _F2207(..., min_length=1, max_length=400)


class FailIn(_BM2207):
    model_config = _CD2207(extra="forbid")
    error: str = _F2207(..., min_length=1, max_length=400)


def _org_gate(vsb_id: str, user):
    """G135 (FU-3253) - the gate of an organisation's assignments and duties: an entity's (its members, _meeting_gate);
    Workstation's own ("platform") to an administrator, a person, only - anyone else as for an id that names nothing."""
    from agentic_core.org import platform_org
    if str(vsb_id) != platform_org.PLATFORM:
        return _meeting_gate(vsb_id, user)
    from agentic_core.api import comms as comms_api
    u = comms_api._caller(user if isinstance(user, dict) else None)
    if platform_org.person_refusal(u):
        raise HTTPException(status_code=404, detail=comms_api.NOT_FOUND)
    comms_api._hold(u)
    me = str(u["user_id"])
    return platform_org.PLATFORM, u, me, platform_org.Here(me)


def _a_shown(a, vid, me, here):
    from agentic_core.org import assignments
    return _g17(assignments.shown, a, vid, me, here)


@router.get("/{vsb_id}/assignments")
def assignments_list(vsb_id: str, user: dict | None = Depends(get_current_user)):
    """The assignments this caller reads (the owner, its maker, the person responsible, the person reviewing)."""
    from agentic_core.org import assignments
    vid, u, me, here = _org_gate(vsb_id, user)
    return {"vsb_id": vid, "assignments": [_a_shown(a, vid, me, here) for a in _g17(assignments.mine, vid, me, here)],
            "draft_label": assignments.AI_DRAFT_LABEL}


@router.post("/{vsb_id}/assignments")
def assignment_make(vsb_id: str, body: AssignmentIn, user: dict | None = Depends(get_current_user)):
    """A member makes an assignment on the owner's word or an approved Change Control record of this entity."""
    from agentic_core.org import assignments
    vid, u, me, here = _org_gate(vsb_id, user)
    f = body.model_dump()
    f["evidence"] = [dict(x) for x in f.get("evidence") or []]
    a = _g17(assignments.create, vid, me, here, **f)
    return _a_shown(a, vid, me, here)


@router.get("/{vsb_id}/assignments/{assignment_id}")
def assignment_read(vsb_id: str, assignment_id: str, user: dict | None = Depends(get_current_user)):
    from agentic_core.org import assignments
    vid, u, me, here = _org_gate(vsb_id, user)
    return _a_shown(_g17(assignments.find, vid, str(assignment_id)[:20], me, here), vid, me, here)


@router.post("/{vsb_id}/assignments/{assignment_id}/output")
def assignment_output(vsb_id: str, assignment_id: str, body: OutputIn, user: dict | None = Depends(get_current_user)):
    """The person who holds the responsible seat hands in the output."""
    from agentic_core.org import assignments
    vid, u, me, here = _meeting_gate(vsb_id, user)
    _g17(assignments.find, vid, str(assignment_id)[:20], me, here)
    return _a_shown(_g17(assignments.deliver, vid, str(assignment_id), me, here, body.text), vid, me, here)


@router.post("/{vsb_id}/assignments/{assignment_id}/ai-draft")
async def assignment_ai_draft(vsb_id: str, assignment_id: str, user: dict | None = Depends(get_current_user)):
    """An AI seat's output: the organisation's AI drafts it, labelled a draft until the named person checks it."""
    import asyncio
    from agentic_core.org import assignments
    vid, u, me, here = await asyncio.to_thread(_meeting_gate, vsb_id, user)
    a = await _g17_async(assignments.ai_draft, vid, str(assignment_id)[:20], me, here)
    return _a_shown(a, vid, me, here)


@router.post("/{vsb_id}/assignments/{assignment_id}/check")
def assignment_check(vsb_id: str, assignment_id: str, body: CheckIn, user: dict | None = Depends(get_current_user)):
    """The named reviewer's check against the criterion: met accepts it; not met keeps it open. Never an AI's."""
    from agentic_core.org import assignments
    vid, u, me, here = _org_gate(vsb_id, user)
    _g17(assignments.find, vid, str(assignment_id)[:20], me, here)
    return _a_shown(_g17(assignments.check, vid, str(assignment_id), me, here, u, body.met, body.note), vid, me, here)


@router.post("/{vsb_id}/assignments/{assignment_id}/failed")
def assignment_failed(vsb_id: str, assignment_id: str, body: FailIn, user: dict | None = Depends(get_current_user)):
    """A failed execution, recorded as failed with its error (never as done)."""
    from agentic_core.org import assignments
    vid, u, me, here = _org_gate(vsb_id, user)
    _g17(assignments.find, vid, str(assignment_id)[:20], me, here)
    return _a_shown(_g17(assignments.fail, vid, str(assignment_id), me, here, body.error), vid, me, here)


#  ══ G110a (P18.4; FU-3149..FU-3153) - AN AI SEAT'S ASSIGNMENT RUNS: THE OWNER OPENS THE WORK ═══════════════════════
#  agentic_core/org/role_run.py: the entity's owner (a person; a machine or a service identity 403) opens an AI seat's
#  open assignment. The seat's bounds are read now - its state (latent, or pooled beyond its bounds, runs nothing), its
#  permission (the act within its authority; each capability it needs one it plays, executable and permitted by its
#  Instrument Cell contract) and its budget (tokens, per run and per day; never money). Admitted: its commission is
#  authorised as the entity's Board and moved to in_progress naming ONE job of the existing kind entity.commission,
#  carrying the entity's service identity (G111). The job runs only while the Owner's switch is on (off by default).
class OpenWorkIn(_BM2207):
    model_config = _CD2207(extra="forbid")
    act: str = _F2207(..., min_length=1, max_length=20)
    uses: _List2207[str] = _F2207(..., min_length=1, max_length=4)
    budget_tokens: int = _F2207(..., ge=1, le=1_000_000)
    #  G108b (FU-3188): the business development step this work moves, if any: {commission_id, from_step, to}
    bd_step: dict | None = None


@router.post("/{vsb_id}/assignments/{assignment_id}/run")
def assignment_open_work(vsb_id: str, assignment_id: str, body: OpenWorkIn,
                         user: dict | None = Depends(get_current_user)):
    """G110a (FU-3150) - the entity's owner opens an AI seat's assignment's work: admitted within the seat's permission
    and budget, one entity.commission job is queued, running as the entity's service identity. Decides nothing."""
    from agentic_core.org import assignments, role_run
    vid, u, me, here = _org_gate(vsb_id, user)
    _g17(assignments.find, vid, str(assignment_id)[:20], me, here)
    try:
        got = role_run.open_work(here.vsb or {}, str(assignment_id)[:20], me, here, u, body.act,
                                 [str(x)[:120] for x in body.uses], body.budget_tokens, body.bd_step)
    except role_run.Refused as e:
        raise HTTPException(status_code=e.status, detail=e.detail)
    except assignments.NotYours:
        from agentic_core.api import comms as comms_api
        raise HTTPException(status_code=404, detail=comms_api.NOT_FOUND)
    a = _g17(assignments.find, vid, str(assignment_id)[:20], me, here)
    return {"assignment": _a_shown(a, vid, me, here), "status": got["status"], "bounds": got["bounds"]}


#  ══ G110b (P18.4 part 2; FU-3167..) - STANDING DUTIES AND THE AGENT HUB, FED INTO THE ONE PATH ═══════════════════════
#  agentic_core/org/role_duties.py: each active role's recurring duties (the catalogue's records) read for the entity
#  now - due, filed, waiting (with why) or not active - and the Owner's switch auto_role_duties (OFF by default). The
#  entity's owner (a person) files a due duty by hand as an assignment, whatever the switch says; it runs only when a
#  person opens it (the route above). An Agent Hub work-order the owner can read becomes an assignment of the entity the
#  same way: the hub runs nothing, and a filed work-order's status is its assignment's.
def _owner_here(vsb_id: str, user, platform: bool = False):
    from agentic_core.auth import entity_service as es
    from agentic_core.org import design as _design
    #  G135 (FU-3253) - the duties' routes read Workstation's own too (an administrator's); the hub's never
    vid, u, me, here = _org_gate(vsb_id, user) if platform else _meeting_gate(vsb_id, user)
    if _design.is_machine(u) or es.looks_like(u) or es.acting() is not None:
        raise HTTPException(status_code=403, detail=("A machine, a loop principal or a service identity never files "
                                                     "work: a person does. Nothing was written."))
    if me != here.owner_id:
        raise HTTPException(status_code=403, detail="Only the entity's owner, a person, does this. Nothing was written.")
    return vid, u, me, here


@router.get("/{vsb_id}/duties")
def duties_read(vsb_id: str, user: dict | None = Depends(get_current_user)):
    """G110b - the entity's owner reads each active role's recurring duties now (due, filed, waiting or not active)
    and the Owner's switch. Reads only."""
    from agentic_core.org import assignments, design, ivva_findings, learning, platform_org, role_duties, standing_order
    vid, u, me, here = _owner_here(vsb_id, user, platform=True)
    rows = _g17(assignments.read_all, vid)
    kinds = assignments.seat_kinds(vid, here)
    props = (platform_org.proposals() if vid == platform_org.PLATFORM else
             (design.current(here.vsb or {}) or {}).get("proposals") or [])
    #  G145 (FU-3255) - what the organisation-at-work page shows beside the duties: the standing order, the roles' work
    #  counted, the open role proposals with the record each needs, and IVVA's findings with the role that owns each
    return {"vsb_id": vid, "duties": _g17(role_duties.due, here.vsb or {}, here, rows, kinds=kinds),
            "switch": role_duties.switch_said(), "standing_order": standing_order.shown(vid),
            "scorecard": _g17(learning.scorecard, vid), "ivva_findings": _g17(ivva_findings.shown, vid, rows, kinds),
            "proposals": [{k: p.get(k) for k in ("proposal_id", "seat_id", "propose", "duty_key", "why", "evidence", "at",
                                                 "needs", "commission_id")} for p in props
                          if p.get("state") == "proposed"]}


#  ══ G145 (P18.4 clauses 1 and 6) - THE OWNER'S STANDING ORDER, AND AN IVVA FINDING GIVEN TO THE ROLE THAT OWNS IT ════════
#  Each is the organisation's owner's own act (an administrator's for Workstation's own), a person at their own session: a
#  machine, an issued key, a service identity or an AI tester's account is refused, another person as for an id that
#  names nothing. The order lets the beat open the standing duties it covers, and accepts nothing; the finding's
#  assignment is work for a role and writes nothing of IVVA's, starts no run and closes no finding.
class StandingOrderIn(_BM2207):
    model_config = _CD2207(extra="forbid")
    given: bool
    typed: str = _F2207(..., max_length=120)
    days: int = _F2207(31, ge=1, le=92)


@router.post("/{vsb_id}/duties/standing-order")
def duties_standing_order(vsb_id: str, body: StandingOrderIn, user: dict | None = Depends(get_current_user)):
    """G145 - the organisation's owner gives (typed back, dated) or withdraws the standing order for its duties."""
    from agentic_core.config import StoreUnavailable
    from agentic_core.org import standing_order
    vid, u, me, here = _owner_here(vsb_id, user, platform=True)
    try:
        if body.typed != vid:
            raise standing_order.Refused(422, standing_order.TYPED)
        if body.given:
            standing_order.give(vid, me, here, u, body.typed, body.days)
        else:
            standing_order.withdraw(vid, me, here, u)
    except standing_order.Refused as e:
        raise HTTPException(status_code=e.status, detail=e.detail)
    except StoreUnavailable as e:                       # G164: an older copy put back, or a record not read whole
        raise HTTPException(status_code=503, detail=f"{e}. No standing order stands.")
    return {"vsb_id": vid, "standing_order": standing_order.shown(vid)}


class FindingAssignIn(_BM2207):
    model_config = _CD2207(extra="forbid")
    key: str = _F2207(..., pattern=r"^[0-9a-f]{16}$")


@router.post("/{vsb_id}/duties/ivva-finding")
def ivva_finding_assign(vsb_id: str, body: FindingAssignIn, user: dict | None = Depends(get_current_user)):
    """G145 - the organisation's owner gives one standing IVVA finding to the role that owns it, as an assignment. IVVA's
    records are read only: the finding stands until IVVA's own later run no longer finds it."""
    from agentic_core.org import ivva_findings
    vid, u, me, here = _owner_here(vsb_id, user, platform=True)
    a = _g17(ivva_findings.file, vid, body.key, me, here, u)
    return {"assignment": _a_shown(a, vid, me, here), "opened": False, "closes_it": "only IVVA's later run of the check"}


class DutyFileIn(_BM2207):
    model_config = _CD2207(extra="forbid")
    duty_key: str = _F2207(..., min_length=3, max_length=80)


@router.post("/{vsb_id}/duties/file")
def duty_file(vsb_id: str, body: DutyFileIn, user: dict | None = Depends(get_current_user)):
    """G110b - the entity's owner files one due duty by hand as an assignment (its commission proposed). Opens
    nothing: the work runs when a person opens it."""
    from agentic_core.org import role_duties
    vid, u, me, here = _owner_here(vsb_id, user, platform=True)
    a = _g17(role_duties.file, here.vsb or {}, body.duty_key, me, here, u)
    return {"assignment": _a_shown(a, vid, me, here), "opened": False,
            "said": "Filed: a person opens its work; the review seat the catalogue names accepts or returns it."}


class HubAssignIn(_BM2207):
    model_config = _CD2207(extra="forbid")
    handoff_id: str = _F2207(..., min_length=1, max_length=64)
    responsible_seat: str = _F2207(..., min_length=1, max_length=48)
    review_seat: str = _F2207(..., min_length=1, max_length=48)
    expected_output: str = _F2207(..., min_length=1, max_length=400)
    acceptance_criterion: str = _F2207(..., min_length=1, max_length=400)
    owner_word: str = _F2207(..., min_length=1, max_length=400)


@router.post("/{vsb_id}/hub-handoffs/assign")
def hub_handoff_assign(vsb_id: str, body: HubAssignIn, user: dict | None = Depends(get_current_user)):
    """G110b (draft row 4165) - the entity's owner files an Agent Hub work-order they can read as an assignment of the entity:
    the work-order's title is its objective (its description is never composed from), and the work-order links it.
    The hub executes nothing; the work runs only when a person opens the assignment."""
    from agentic_core.api import agent_hub
    from agentic_core.org import assignments
    vid, u, me, here = _owner_here(vsb_id, user)
    rec = agent_hub.handoff_for(body.handoff_id, u)
    if rec is None:
        raise HTTPException(status_code=404, detail="No work-order was found by that id.")
    if rec.get("assignment"):
        raise HTTPException(status_code=409, detail="This work-order was filed as an assignment already. Nothing was "
                                                    "written.")
    a = _g17(assignments.create, vid, me, here, objective=str(rec.get("task_title") or "")[:400],
             responsible_seat=body.responsible_seat, expected_output=body.expected_output,
             acceptance_criterion=body.acceptance_criterion, review_seat=body.review_seat, owner_word=body.owner_word,
             from_hub={"handoff_id": str(rec.get("handoff_id"))})
    agent_hub.link_assignment(str(rec.get("handoff_id")), u, vid, a["assignment_id"])
    return {"assignment": _a_shown(a, vid, me, here), "opened": False,
            "said": "Filed: the work-order's work is this assignment's; the hub runs nothing."}


@router.post("/{vsb_id}/meetings/{meeting_id}/agenda/{item_id}/actions")
def meeting_action(vsb_id: str, meeting_id: str, item_id: str, body: AssignmentFields,
                   user: dict | None = Depends(get_current_user)):
    """FU-2275 - an action on an agenda item: an assignment made with the item's reference and its owner seat."""
    from agentic_core.org import meetings
    vid, u, me, here = _meeting_gate(vsb_id, user)
    _g17(meetings.find, vid, str(meeting_id)[:20], me, here)
    a = _g17(meetings.add_action, vid, str(meeting_id), str(item_id)[:20], me, here, body.model_dump())
    return _a_shown(a, vid, me, here)


# ── W2209 - the entity's knowledge ─────────────────────────────────────────────────────────────────────────────────────
class SourceIn(_BM2207):
    model_config = _CD2207(extra="forbid")
    kind: str = _F2207(..., max_length=10)
    id: _Opt2207[str] = _F2207(None, max_length=120)


class RecordIn(_BM2207):
    model_config = _CD2207(extra="forbid")
    kind: str = _F2207(..., max_length=20)
    title: str = _F2207(..., min_length=1, max_length=120)
    body: str = _F2207(..., min_length=1, max_length=20000)
    review_by: str = _F2207(..., max_length=10)
    channel_id: _Opt2207[str] = _F2207(None, max_length=40)
    source: _Opt2207[SourceIn] = None


class VersionIn(_BM2207):
    model_config = _CD2207(extra="forbid")
    body: str = _F2207(..., min_length=1, max_length=20000)


class QuestionIn(_BM2207):
    model_config = _CD2207(extra="forbid")
    question: str = _F2207(..., min_length=1, max_length=400)


@router.get("/{vsb_id}/knowledge")
def knowledge_list(vsb_id: str, q: str = "", user: dict | None = Depends(get_current_user)):
    """The records this caller reads now; with q, the lexical search inside the caller's membership."""
    from agentic_core.org import knowledge
    vid, u, me, here = _meeting_gate(vsb_id, user)
    if q.strip():
        hits = _g17(knowledge.search, vid, me, here, q[:400])
        return {"vsb_id": vid, "q": q[:400], "records": [knowledge.shown(r, here, me, full=False) for r in hits],
                "search": "lexical: whole words of the title and the latest version; no vector index"}
    return {"vsb_id": vid, "records": _g17(knowledge.mine, vid, me, here)}


@router.post("/{vsb_id}/knowledge")
def knowledge_make(vsb_id: str, body: RecordIn, user: dict | None = Depends(get_current_user)):
    from agentic_core.org import knowledge
    vid, u, me, here = _meeting_gate(vsb_id, user)
    r = _g17(knowledge.create, vid, me, here, body.kind, body.title, body.body, body.review_by, body.channel_id,
             body.source.model_dump() if body.source else None)
    return knowledge.shown(r, here, me)


@router.get("/{vsb_id}/knowledge/{record_id}")
def knowledge_read(vsb_id: str, record_id: str, user: dict | None = Depends(get_current_user)):
    from agentic_core.org import knowledge
    vid, u, me, here = _meeting_gate(vsb_id, user)
    return knowledge.shown(_g17(knowledge.find, vid, str(record_id)[:20], me, here), here, me)


@router.put("/{vsb_id}/knowledge/{record_id}")
def knowledge_version(vsb_id: str, record_id: str, body: VersionIn, user: dict | None = Depends(get_current_user)):
    """The author writes a new version; every version is kept."""
    from agentic_core.org import knowledge
    vid, u, me, here = _meeting_gate(vsb_id, user)
    return knowledge.shown(_g17(knowledge.revise, vid, str(record_id)[:20], me, here, body.body), here, me)


@router.post("/{vsb_id}/knowledge/{record_id}/withdraw")
def knowledge_withdraw(vsb_id: str, record_id: str, user: dict | None = Depends(get_current_user)):
    """The author or the owner withdraws a record: out of search and out of every cached answer derived from it."""
    from agentic_core.org import knowledge
    vid, u, me, here = _meeting_gate(vsb_id, user)
    r = _g17(knowledge.withdraw, vid, str(record_id)[:20], me, here)
    return {"record_id": r["record_id"], "state": r["state"]}


@router.post("/{vsb_id}/knowledge-answers")
async def knowledge_answer(vsb_id: str, body: QuestionIn, user: dict | None = Depends(get_current_user)):
    """The organisation's AI answers over the records this caller reads; every sentence says what it rests on."""
    import asyncio
    from agentic_core.org import knowledge
    vid, u, me, here = await asyncio.to_thread(_meeting_gate, vsb_id, user)
    return await _g17_async(knowledge.answer, vid, me, here, body.question)


@router.get("/{vsb_id}/knowledge-answers/{derived_id}")
def knowledge_cached(vsb_id: str, derived_id: str, user: dict | None = Depends(get_current_user)):
    """A cached answer, served only while every record it rests on is active and open to this caller."""
    from agentic_core.org import knowledge
    vid, u, me, here = _meeting_gate(vsb_id, user)
    return _g17(knowledge.cached, vid, str(derived_id)[:20], me, here)


# ── W2213 - a meeting joined live; W2214 - its records, held ─────────────────────────────────────────────────────────
class SignalIn(_BM2207):
    model_config = _CD2207(extra="forbid")
    to_peer: str = _F2207(..., max_length=20)
    kind: str = _F2207(..., max_length=12)
    payload: str = _F2207("", max_length=16000)


class OutcomeIn(_BM2207):
    model_config = _CD2207(extra="forbid")
    outcome: str = _F2207(..., max_length=12)


class ConsentIn(_BM2207):
    model_config = _CD2207(extra="forbid")
    state: str = _F2207(..., max_length=12)


def _live(vsb_id, meeting_id, user):
    from agentic_core.org import meetings
    vid, u, me, here = _meeting_gate(vsb_id, user)
    m = _g17(meetings.find, vid, str(meeting_id)[:20], me, here)
    _hold_live(u)
    return vid, u, me, here, m


@router.get("/{vsb_id}/meetings/{meeting_id}/live")
def live_state(vsb_id: str, meeting_id: str, user: dict | None = Depends(get_current_user)):
    """The live room as counts: how many joined, the mesh cap, the relay's answer (none is hosted)."""
    from agentic_core.org import live_meetings
    vid, u, me, here, m = _live(vsb_id, meeting_id, user)
    return live_meetings.state(vid, m["meeting_id"])


@router.post("/{vsb_id}/meetings/{meeting_id}/live/join")
def live_join(vsb_id: str, meeting_id: str, user: dict | None = Depends(get_current_user)):
    """An invitee joins: audio first, video optional, browser to browser, host candidates only, no relay."""
    from agentic_core.org import live_meetings
    vid, u, me, here, m = _live(vsb_id, meeting_id, user)
    return _g17(live_meetings.join, vid, m, me, u)


@router.post("/{vsb_id}/meetings/{meeting_id}/live/signal")
def live_signal(vsb_id: str, meeting_id: str, body: SignalIn, user: dict | None = Depends(get_current_user)):
    from agentic_core.org import live_meetings
    vid, u, me, here, m = _live(vsb_id, meeting_id, user)
    return _g17(live_meetings.signal, vid, m["meeting_id"], me, body.to_peer, body.kind, body.payload)


@router.get("/{vsb_id}/meetings/{meeting_id}/live/signals")
def live_signals(vsb_id: str, meeting_id: str, user: dict | None = Depends(get_current_user)):
    from agentic_core.org import live_meetings
    vid, u, me, here, m = _live(vsb_id, meeting_id, user)
    return _g17(live_meetings.take, vid, m["meeting_id"], me)


@router.post("/{vsb_id}/meetings/{meeting_id}/live/leave")
def live_leave(vsb_id: str, meeting_id: str, user: dict | None = Depends(get_current_user)):
    from agentic_core.org import live_meetings
    vid, u, me, here, m = _live(vsb_id, meeting_id, user)
    return _g17(live_meetings.leave, vid, m["meeting_id"], me)


@router.post("/{vsb_id}/meetings/{meeting_id}/live/connectivity")
def live_connectivity(vsb_id: str, meeting_id: str, body: OutcomeIn, user: dict | None = Depends(get_current_user)):
    """One pair's outcome (connected or failed), counted with no person named."""
    from agentic_core.org import live_meetings
    vid, u, me, here, m = _live(vsb_id, meeting_id, user)
    return _g17(live_meetings.report, vid, m["meeting_id"], me, body.outcome)


#  FU-2718 (merged round G52) - the meeting reuses W1917's screen share and whiteboard routes behind _live's gate chain
from agentic_core.live import share_routes as _share_routes  # noqa: E402
_share_routes.mount(router, "/{vsb_id}/meetings/{meeting_id}/live", lambda rq, u: _live_meetings_shared(rq, u))


def _live_meetings_shared(rq, u):
    from agentic_core.org import live_meetings
    return live_meetings.shared(rq, u)


@router.get("/{vsb_id}/meetings/{meeting_id}/records")
def records_read(vsb_id: str, meeting_id: str, user: dict | None = Depends(get_current_user)):
    """The meeting's recordings, transcripts and summaries (synthetic only), each with its expiry and consents."""
    from agentic_core.org import meeting_store
    vid, u, me, here, m = _live(vsb_id, meeting_id, user)
    return _g17(meeting_store.records, vid, m["meeting_id"], me, here)


@router.post("/{vsb_id}/meetings/{meeting_id}/records/capture")
def records_capture(vsb_id: str, meeting_id: str, user: dict | None = Depends(get_current_user)):
    """Recording: held for every account (no recording policy is approved)."""
    from agentic_core.org import meeting_store
    _live(vsb_id, meeting_id, user)
    return _g17(meeting_store.capture)


@router.post("/{vsb_id}/meetings/{meeting_id}/records/transcribe")
def records_transcribe(vsb_id: str, meeting_id: str, user: dict | None = Depends(get_current_user)):
    """Transcription: held with capture, for every account."""
    from agentic_core.org import meeting_store
    _live(vsb_id, meeting_id, user)
    return _g17(meeting_store.capture)


@router.post("/{vsb_id}/meetings/{meeting_id}/records/{record_id}/consent")
def records_consent(vsb_id: str, meeting_id: str, record_id: str, body: ConsentIn,
                    user: dict | None = Depends(get_current_user)):
    """A participant's own consent on an item of their part."""
    from agentic_core.org import meeting_store
    vid, u, me, here, m = _live(vsb_id, meeting_id, user)
    it = _g17(meeting_store.consent, vid, m["meeting_id"], str(record_id)[:20], me, body.state)
    return meeting_store.item_shown(it, me, here)


@router.post("/{vsb_id}/meetings/{meeting_id}/records/{record_id}/remove")
def records_remove(vsb_id: str, meeting_id: str, record_id: str, user: dict | None = Depends(get_current_user)):
    """A participant removes their own part (kept as removed; every summary derived from it blanked with it)."""
    from agentic_core.org import meeting_store
    vid, u, me, here, m = _live(vsb_id, meeting_id, user)
    it = _g17(meeting_store.remove_mine, vid, m["meeting_id"], str(record_id)[:20], me)
    return meeting_store.item_shown(it, me, here)


# ── W2215 - the AI CEO's observations ─────────────────────────────────────────────────────────────────────────────────
class ProposeIn(_BM2207):
    model_config = _CD2207(extra="forbid")
    kind: str = _F2207(..., max_length=40)


class ActIn(_BM2207):
    model_config = _CD2207(extra="forbid")
    act: str = _F2207(..., max_length=40)


def _owner_gate(vsb_id, user):
    from agentic_core.api import comms as comms_api
    vid, u, me, here = _meeting_gate(vsb_id, user)
    if me != here.owner_id:
        raise HTTPException(status_code=404, detail=comms_api.NOT_FOUND)
    return vid, u, me, here


@router.get("/{vsb_id}/observations")
def observations_read(vsb_id: str, user: dict | None = Depends(get_current_user)):
    """The AI CEO's observations, in counts, to the entity's owner (who decides a proposal)."""
    from agentic_core.org import observations
    vid, u, me, here = _owner_gate(vsb_id, user)
    return _g17(observations.observe, vid, here)


@router.post("/{vsb_id}/observations/propose")
def observations_propose(vsb_id: str, body: ProposeIn, user: dict | None = Depends(get_current_user)):
    """An observation filed as a commission of kind "organisation", for a person to decide; nothing else changes."""
    from agentic_core.org import observations
    vid, u, me, here = _owner_gate(vsb_id, user)
    return _g17(observations.propose, vid, here, me, body.kind)


@router.post("/{vsb_id}/observations/act")
def observations_act(vsb_id: str, body: ActIn, user: dict | None = Depends(get_current_user)):
    """Any act on a person asked of the AI CEO is refused, with the reason."""
    from agentic_core.org import observations
    _owner_gate(vsb_id, user)
    return _g17(observations.refuse, body.act)


#  ══ G28 (merged round "Organisation 2": R06 W2210 + W2211, R07 W2212, R10 W2216 + W2217 and the W2810 line) ═══════════
#  Communities, mentoring, challenges and pathways (P9.10) and the inheritance census (P9.14). Every route asks the
#  organisation's channels' gate first (agentic_core/api/comms.py _gate: sign-in off 423, A CHILD'S ACCOUNT 403 - a child
#  never reaches mentoring or any of these - a caller who is not a member of the entity now answered exactly as an id
#  that names nothing, then the hold H44), then the record's own readers (each answered as for an id that names nothing
#  otherwise). Every body is a closed model (extra="forbid"): a planted score, rating, grade or rank field is refused 422,
#  and no answer carries one. No route deletes anything, and no AI mentors, judges, decides or acts as the adult.
class CommunityIn(_BM2207):
    model_config = _CD2207(extra="forbid")
    title: str = _F2207(..., min_length=1, max_length=120)


class OfferIn(_BM2207):
    model_config = _CD2207(extra="forbid")
    expertise: str = _F2207(..., min_length=1, max_length=400)


class AskIn(_BM2207):
    model_config = _CD2207(extra="forbid")
    offer_id: str = _F2207(..., min_length=1, max_length=20)


class PairActIn(_BM2207):
    """One act on a mentoring pair: accept (the mentor), end (either), write (the mentee: kind plan|note, text, shared),
    share / unshare / remove (the mentee, an item_id), feedback (the mentor: words). Nothing else."""
    model_config = _CD2207(extra="forbid")
    act: str = _F2207(..., max_length=20)
    kind: _Opt2207[str] = _F2207(None, max_length=10)
    text: _Opt2207[str] = _F2207(None, max_length=4000)
    shared: bool = False
    item_id: _Opt2207[str] = _F2207(None, max_length=20)
    words: _Opt2207[str] = _F2207(None, max_length=4000)


class ChallengeIn(_BM2207):
    model_config = _CD2207(extra="forbid")
    title: str = _F2207(..., min_length=1, max_length=120)
    criteria: _List2207[str] = _F2207(..., min_length=1, max_length=10)
    judges: _List2207[str] = _F2207(..., min_length=1, max_length=10, description="seat ids held by people, or \"owner\"")


class ChallengeActIn(_BM2207):
    """One act on a challenge: link (kind knowledge|channel, id), judge (words: a named judge), milestone (team, name)."""
    model_config = _CD2207(extra="forbid")
    act: str = _F2207(..., max_length=20)
    kind: _Opt2207[str] = _F2207(None, max_length=20)
    id: _Opt2207[str] = _F2207(None, max_length=120)
    words: _Opt2207[str] = _F2207(None, max_length=4000)
    team: _Opt2207[str] = _F2207(None, max_length=60)
    milestone: _Opt2207[str] = _F2207(None, max_length=60)


class StepIn(_BM2207):
    model_config = _CD2207(extra="forbid")
    kind: str = _F2207(..., max_length=20)
    id: str = _F2207(..., min_length=1, max_length=120)


class PathwayIn(_BM2207):
    model_config = _CD2207(extra="forbid")
    title: str = _F2207(..., min_length=1, max_length=120)
    steps: _List2207[StepIn] = _F2207(..., min_length=1, max_length=50)


class PathwayActIn(_BM2207):
    """The person's own act on their progress: done (a step's index), share, unshare."""
    model_config = _CD2207(extra="forbid")
    act: str = _F2207(..., max_length=20)
    step: _Opt2207[int] = _F2207(None, ge=0, le=49)


def _g28(fn, *a, **kw):
    """One mapping of this round's refusals: an id the caller does not read is the channels' NOT_FOUND."""
    from agentic_core.api import comms as comms_api
    from agentic_core.org import challenges, comms, mentoring, pathways
    nf = (mentoring.NotYours, challenges.NotYours, pathways.NotYours, comms.NotYours)
    refused = (mentoring.Refused, challenges.Refused, pathways.Refused, comms.Refused)
    try:
        return fn(*a, **kw)
    except nf:
        raise HTTPException(status_code=404, detail=comms_api.NOT_FOUND)
    except refused as e:
        raise HTTPException(status_code=e.status, detail=e.detail)


def _unknown_act(act: str, known) -> None:
    if act not in known:
        raise HTTPException(status_code=422, detail=f"act is one of {', '.join(known)}; nothing was written")


# ── W2210 - communities (a channel kind joined and left by the person's own act) ───────────────────────────────────
@router.get("/{vsb_id}/communities")
def communities_list(vsb_id: str, user: dict | None = Depends(get_current_user)):
    """The entity's open communities, each with whether the caller joined; what is said in one is its members' only."""
    from agentic_core.org import comms
    vid, u, me, here = _meeting_gate(vsb_id, user)
    return {"vsb_id": vid, "communities": _g28(comms.communities, vid, me, here), "who": comms.COMMUNITY_WHO}


@router.post("/{vsb_id}/communities")
def community_make(vsb_id: str, body: CommunityIn, user: dict | None = Depends(get_current_user)):
    """A member makes a community; they are its first member, and nobody else is added by them."""
    from agentic_core.org import comms
    vid, u, me, here = _meeting_gate(vsb_id, user)
    c = _g28(comms.create_channel, vid, me, here, comms.COMMUNITY, body.title, [], [])
    return {"channel_id": c["channel_id"], "title": c["title"], "joined": True}


@router.post("/{vsb_id}/communities/{channel_id}/join")
def community_join(vsb_id: str, channel_id: str, user: dict | None = Depends(get_current_user)):
    from agentic_core.org import comms
    vid, u, me, here = _meeting_gate(vsb_id, user)
    return _g28(comms.join_community, vid, str(channel_id)[:40], me, here)


@router.post("/{vsb_id}/communities/{channel_id}/leave")
def community_leave(vsb_id: str, channel_id: str, user: dict | None = Depends(get_current_user)):
    from agentic_core.org import comms
    vid, u, me, here = _meeting_gate(vsb_id, user)
    return _g28(comms.leave_community, vid, str(channel_id)[:40], me, here)


# ── W2210 - mentoring ────────────────────────────────────────────────────────────────────────────────────────────────
@router.get("/{vsb_id}/mentoring")
def mentoring_read(vsb_id: str, user: dict | None = Depends(get_current_user)):
    """The open offers (expertise declared, not verified) and the caller's own pairs."""
    from agentic_core.org import mentoring
    vid, u, me, here = _meeting_gate(vsb_id, user)
    return {"vsb_id": vid, **_g28(mentoring.overview, vid, me, here)}


@router.post("/{vsb_id}/mentoring/offers")
def mentoring_offer(vsb_id: str, body: OfferIn, user: dict | None = Depends(get_current_user)):
    from agentic_core.org import mentoring
    vid, u, me, here = _meeting_gate(vsb_id, user)
    return _g28(mentoring.offer, vid, me, here, u, body.expertise)


@router.post("/{vsb_id}/mentoring/offers/{offer_id}/withdraw")
def mentoring_withdraw(vsb_id: str, offer_id: str, user: dict | None = Depends(get_current_user)):
    from agentic_core.org import mentoring
    vid, u, me, here = _meeting_gate(vsb_id, user)
    return _g28(mentoring.withdraw_offer, vid, str(offer_id)[:20], me, here)


@router.post("/{vsb_id}/mentoring/pairs")
def mentoring_ask(vsb_id: str, body: AskIn, user: dict | None = Depends(get_current_user)):
    """The mentee's opt-in: a request to an offer's maker (active only once the mentor accepts)."""
    from agentic_core.org import mentoring
    vid, u, me, here = _meeting_gate(vsb_id, user)
    return _g28(mentoring.ask, vid, body.offer_id, me, here, u)


@router.get("/{vsb_id}/mentoring/pairs/{pair_id}")
def mentoring_pair(vsb_id: str, pair_id: str, user: dict | None = Depends(get_current_user)):
    """A pair, to its mentee (everything) or its mentor (what the mentee shares); anyone else as for no pair."""
    from agentic_core.org import mentoring
    vid, u, me, here = _meeting_gate(vsb_id, user)
    return _g28(mentoring.read_pair, vid, str(pair_id)[:20], me, here)


@router.post("/{vsb_id}/mentoring/pairs/{pair_id}/acts")
def mentoring_act(vsb_id: str, pair_id: str, body: PairActIn, user: dict | None = Depends(get_current_user)):
    from agentic_core.org import mentoring
    vid, u, me, here = _meeting_gate(vsb_id, user)
    pid = str(pair_id)[:20]
    _unknown_act(body.act, ("accept", "end", "write", "share", "unshare", "remove", "feedback"))
    if body.act == "accept":
        return _g28(mentoring.accept, vid, pid, me, here, u)
    if body.act == "end":
        return _g28(mentoring.end, vid, pid, me, here, u)
    if body.act == "write":
        return _g28(mentoring.write_item, vid, pid, me, here, u, body.kind or "", body.text or "", body.shared)
    if body.act in ("share", "unshare"):
        return _g28(mentoring.share_item, vid, pid, str(body.item_id or ""), me, here, u, body.act == "share")
    if body.act == "remove":
        return _g28(mentoring.remove_item, vid, pid, str(body.item_id or ""), me, here, u)
    return _g28(mentoring.feedback, vid, pid, me, here, u, body.words or "")


# ── W2210 - challenges ──────────────────────────────────────────────────────────────────────────────────────────────
@router.get("/{vsb_id}/challenges")
def challenges_list(vsb_id: str, user: dict | None = Depends(get_current_user)):
    from agentic_core.org import challenges
    vid, u, me, here = _meeting_gate(vsb_id, user)
    return {"vsb_id": vid, "challenges": _g28(challenges.all_of, vid, me, here), "ranking": challenges.NO_RANKING}


@router.post("/{vsb_id}/challenges")
def challenge_make(vsb_id: str, body: ChallengeIn, user: dict | None = Depends(get_current_user)):
    from agentic_core.org import challenges
    vid, u, me, here = _meeting_gate(vsb_id, user)
    return _g28(challenges.create, vid, me, here, u, body.title, list(body.criteria), list(body.judges))


@router.get("/{vsb_id}/challenges/{challenge_id}")
def challenge_read(vsb_id: str, challenge_id: str, user: dict | None = Depends(get_current_user)):
    from agentic_core.org import challenges
    vid, u, me, here = _meeting_gate(vsb_id, user)
    return _g28(challenges.read, vid, str(challenge_id)[:20], me, here)


@router.post("/{vsb_id}/challenges/{challenge_id}/acts")
def challenge_act(vsb_id: str, challenge_id: str, body: ChallengeActIn, user: dict | None = Depends(get_current_user)):
    from agentic_core.org import challenges
    vid, u, me, here = _meeting_gate(vsb_id, user)
    cid = str(challenge_id)[:20]
    _unknown_act(body.act, ("link", "judge", "milestone"))
    if body.act == "link":
        return _g28(challenges.link, vid, cid, me, here, u, body.kind or "", body.id or "")
    if body.act == "judge":
        return _g28(challenges.judge, vid, cid, me, here, u, body.words or "")
    return _g28(challenges.milestone, vid, cid, me, here, u, body.team or "", body.milestone or "")


# ── W2210 - pathways ────────────────────────────────────────────────────────────────────────────────────────────────
@router.get("/{vsb_id}/pathways")
def pathways_list(vsb_id: str, user: dict | None = Depends(get_current_user)):
    from agentic_core.org import pathways
    vid, u, me, here = _meeting_gate(vsb_id, user)
    return {"vsb_id": vid, "pathways": _g28(pathways.all_of, vid, me, here), "is": pathways.NOT_A_CERTIFICATE}


@router.post("/{vsb_id}/pathways")
def pathway_make(vsb_id: str, body: PathwayIn, user: dict | None = Depends(get_current_user)):
    from agentic_core.org import pathways
    vid, u, me, here = _meeting_gate(vsb_id, user)
    return _g28(pathways.create, vid, me, here, body.title, [s.model_dump() for s in body.steps])


@router.post("/{vsb_id}/pathways/{pathway_id}/acts")
def pathway_act(vsb_id: str, pathway_id: str, body: PathwayActIn, user: dict | None = Depends(get_current_user)):
    """The person's own act on their own progress: a step done, or their progress shared with the entity's owner
    (share) or taken back (unshare)."""
    from agentic_core.org import pathways
    vid, u, me, here = _meeting_gate(vsb_id, user)
    pid = str(pathway_id)[:20]
    _unknown_act(body.act, ("done", "share", "unshare"))
    if body.act == "done":
        return _g28(pathways.complete, vid, pid, me, here, body.step if body.step is not None else -1)
    return _g28(pathways.share, vid, pid, me, here, body.act == "share")


@router.get("/{vsb_id}/pathways/{pathway_id}/progress")
def pathway_progress(vsb_id: str, pathway_id: str, user: dict | None = Depends(get_current_user)):
    """The caller's own progress; to the entity's owner also what each person shares now, and nothing else."""
    from agentic_core.org import pathways
    vid, u, me, here = _meeting_gate(vsb_id, user)
    return _g28(pathways.progress, vid, str(pathway_id)[:20], me, here)


# ── W2216 - what the entity inherited: the census, to its owner ─────────────────────────────────────────────────────
@router.get("/{vsb_id}/inheritance")
def inheritance(vsb_id: str, user: dict | None = Depends(get_current_user)):
    """The entity's records in every P9 store and N07's scope, as counts; what it inherits (code) and never inherits."""
    from agentic_core.org import genesis_hook
    vid, u, me, here = _owner_gate(vsb_id, user)
    return genesis_hook.census(vid, me, here)


#  ══ G113 (P18.7; FU-3213..FU-3216) - THE HIERARCHY SEEN: THE TREE, EACH ROLE'S PAGE, THE COVERAGE VIEW (READ ONLY) ═══
#  agentic_core/org/hierarchy.py composes what G107-G112 and G132 keep; nothing here writes. Workstation's own tree
#  ("platform") answers an administrator only (with sign-in off, the one person, the Owner); an entity's answers its
#  owner only (by account id). Every other caller - another entity's owner, an administrator who does not own it, a
#  member who is not the owner - is answered exactly as for an id that names no entity (404). Then, with sign-in on,
#  the hold of the entity's people and things (H26), since a role's page says who holds the seat. A child's account is
#  refused before any of this (core.child_may_call). The owner's acts are the existing Change Control path's: the page
#  files a request (POST /api/v1/cca/submit) and applies an approved record through the design route above; no route
#  here starts, approves or applies anything.
def _hierarchy_scope113(vsb_id: str, user):
    """(scope, entity or None): Workstation's to an administrator; an entity's to its owner; else 404."""
    from agentic_core.api import commissions as cm
    from agentic_core.api import people
    from agentic_core.org import hierarchy
    u = user if isinstance(user, dict) else None
    vid = str(vsb_id)[:120]
    if vid == hierarchy.PLATFORM:
        if cm._admin(u):
            return hierarchy.PLATFORM, None
        raise HTTPException(status_code=404, detail=people.NOT_YOURS.format(vsb_id=vid[:80]))
    from agentic_core.api.vsb import entity_for_caller
    vsb = entity_for_caller(vid, u)
    if not isinstance(vsb, dict):
        raise HTTPException(status_code=404, detail=people.NOT_YOURS.format(vsb_id=vid[:80]))
    people._owner_only(vsb, u)
    people.gate_h26(u)
    return vid, vsb


def _hierarchy113(fn, *a):
    from agentic_core.config import StoreUnavailable
    try:
        return fn(*a)
    except StoreUnavailable as e:
        raise HTTPException(status_code=503, detail=f"{e}. Nothing was written.")


# ══ G130 (P18.18; FU-3232..FU-3239) - EACH ENTITY'S OWN IVVA (agentic_core/ivva/entity_ivva.py) ══════════════════════
#  Its owner only, a person at their own session: anyone else is answered as for an id that names no entity (404), a
#  machine, a loop principal or a service identity that reached it 403. Nothing here is sent, decided or released.
from typing import Any as _Any130, Dict as _Dict130   # noqa: E402

from fastapi import Body as _Body130   # noqa: E402


def _g130(fn, *args):
    from agentic_core.config import StoreUnavailable
    from agentic_core.ivva import entity_ivva as E
    try:
        return fn(*args)
    except E.Refused as e:
        raise HTTPException(status_code=e.status, detail=e.detail)
    except StoreUnavailable as e:
        raise HTTPException(status_code=503, detail=f"{e}. Nothing was written.")


@router.get("/coverage")
async def organisation_coverage_view(user: dict | None = Depends(get_current_user)):
    """G113 (FU-3215) - G107's measured coverage matrix as generated (docs/ORGANISATION_COVERAGE.json), with the
    filters the page offers. Reads; it recomputes nothing and writes nothing; with sign-in on it asks who is calling."""
    from agentic_core.org import hierarchy
    try:
        return hierarchy.coverage()
    except (OSError, ValueError) as e:
        raise HTTPException(status_code=503, detail=(f"The coverage matrix could not be read ({type(e).__name__}); "
                                                     "scripts/organisation_coverage.py renders it. Nothing was written."))


@router.get("/{vsb_id}/tree")
async def organisation_tree(vsb_id: str, user: dict | None = Depends(get_current_user)):
    """G113 (FU-3213) - the organisation tree, Owner to the BTO, each seat's state said honestly, and the IVVA agency
    beside the Board on its own line, read only. "platform" is Workstation's own (an administrator's)."""
    from agentic_core.org import hierarchy
    scope, vsb = _hierarchy_scope113(vsb_id, user)
    return _hierarchy113(hierarchy.tree, scope, vsb)


@router.get("/{vsb_id}/roles/{seat_id}")
async def organisation_role(vsb_id: str, seat_id: str, user: dict | None = Depends(get_current_user)):
    """G113 (FU-3214) - one role's page: its record, state, holder (an AI seat, or a person by their one engagement
    word only), duties, runs and drafts, outcomes and lessons, and the owner's acts with the record each needs."""
    from agentic_core.org import hierarchy
    scope, vsb = _hierarchy_scope113(vsb_id, user)
    try:
        return _hierarchy113(hierarchy.role, scope, vsb, str(seat_id)[:64])
    except hierarchy.NotFound:
        raise HTTPException(status_code=404, detail=f"No role '{str(seat_id)[:64]}' is in this organisation's tree.")


#  ══ G136c (P18.7; FU-3217 (a)) - WORKSTATION'S ROSTER CHANGE APPLIED FROM THE ROLE'S PAGE, BY A PERSON ══════════════
#  The one applying writer stays people.change_platform_roster, with its ratified platform_roster record (HIGH, a
#  person's approval, the Board's ratification on the Owner's direction, naming exactly this change): this route only
#  lets the Owner, a person at their own session, ask it to apply that record, typing the seat's id back. Anyone but an
#  administrator is answered as for Workstation's tree (404); a machine, a loop principal, a service identity, a job
#  running as one, or a request made with an issued key (an administrator's key included, G114 review 1) is refused
#  403 before anything is read; a child's account is refused before any of this (core.child_may_call). The record is
#  applied once; nothing activates by itself, and the page never approves or ratifies.
from pydantic import BaseModel as _BM136c, ConfigDict as _CD136c, Field as _F136c   # noqa: E402

ROSTER_TYPED_REFUSED = "Type the seat's id back to confirm: what was typed is not it. Nothing was written."


def _roster_refusals():
    from agentic_core.api import people
    from agentic_core.org import platform_org
    return people.RosterRefused, platform_org.Refused


class RosterApplyIn(_BM136c):
    model_config = _CD136c(extra="forbid")
    #  G145 (FU-3217 (d), FU-3256, FU-3175 (d)) - and the three states, a cadence and a mandate's wording
    op: _Lit111["retire", "restore", "hold_with", "active", "pooled", "latent", "cadence", "mandate"]
    cca_id: str = _F136c(..., min_length=1, max_length=40)
    holder: str | None = _F136c(None, max_length=64)
    typed: str = _F136c(..., max_length=64)
    value: str | None = _F136c(None, max_length=300)
    duty_key: str | None = _F136c(None, max_length=80)
    proposal_id: str | None = _F136c(None, max_length=20)     # G145 (FU-3255) - the loop's proposal the Owner applies


@router.post("/platform/roster/{seat_id}")
async def apply_platform_roster(seat_id: str, body: RosterApplyIn, user: dict | None = Depends(get_current_user)):
    """G136c (FU-3217 (a)) - the Owner applies one ratified platform_roster record to Workstation's own roster."""
    from agentic_core.api import people
    from agentic_core.auth import entity_service as es, loop_principals, owner_ids
    from agentic_core.config import StoreUnavailable
    from agentic_core.org import hierarchy
    _hierarchy_scope113(hierarchy.PLATFORM, user)              # an administrator, else 404 as for the tree
    u = user if isinstance(user, dict) else None
    if es.refusal(u) or loop_principals.acting() is not None:
        raise HTTPException(status_code=403, detail=es.DECIDE_REFUSAL)
    why = owner_ids.person_refusal(u)
    if why:
        raise HTTPException(status_code=403, detail=why)
    from agentic_core.auth import testers
    if not testers.counts_as_decision(u):              # G136c review 1 - an AI tester's account is no person (G103)
        raise HTTPException(status_code=403, detail=owner_ids.PERSON_ONLY)
    sid = str(seat_id)[:64]
    if body.typed != sid:
        raise HTTPException(status_code=422, detail=ROSTER_TYPED_REFUSED)
    try:
        if body.proposal_id is not None:
            from agentic_core.org import platform_org
            op = next((str(p.get("propose")).partition(":")[0] for p in platform_org.proposals()
                       if p.get("proposal_id") == body.proposal_id), None)
            if op != body.op:
                raise platform_org.Refused(409, platform_org.NOT_OPEN)
            rec = platform_org.apply(body.proposal_id, body.cca_id, u, value=body.value, seat_id=sid)
        else:
            rec = people.change_platform_roster(sid, body.op, body.cca_id, body.holder, value=body.value,
                                                duty_key=body.duty_key,
                                                by="the Owner, a person at their own session")
    except _roster_refusals() as e:
        raise HTTPException(status_code=409, detail=str(e))
    except StoreUnavailable as e:
        raise HTTPException(status_code=503, detail=f"{e}. Nothing was written.")
    return {"applied": rec, "said": (f"Applied with record {rec['cca_id']}: {sid} {body.op}"
                                     f"{' ' + str(body.holder) if body.op in ('hold_with', 'pooled') else ''}. The roster reads "
                                     "this change from now on; the record applies once.")}


@router.get("/{vsb_id}/ivva")
def entity_ivva_card(vsb_id: str, user: dict | None = Depends(get_current_user)):
    """The entity's own IVVA for its owner: its seat-set, records, switch, runs, its evidence (E0-E3, labelled), its
    holds by construction, what may apply and its prepared review requests. Read-only; it changes nothing."""
    from agentic_core.ivva import entity_ivva as E
    return _g130(E.card, str(vsb_id)[:120], user)


@router.post("/{vsb_id}/ivva/start")
def entity_ivva_start(vsb_id: str, body: _Dict130[str, _Any130] = _Body130(...),
                      user: dict | None = Depends(get_current_user)):
    """The entity's owner starts one of its checks ({"check": ...}); queued, run as its own ivva identity."""
    from agentic_core.ivva import entity_ivva as E
    return _g130(E.start, str(vsb_id)[:120], user, body)


@router.post("/{vsb_id}/ivva/switch")
def entity_ivva_switch(vsb_id: str, body: _Dict130[str, _Any130] = _Body130(...),
                       user: dict | None = Depends(get_current_user)):
    """The entity's owner, in person, turns its schedule on or off ({"on": bool, "typed": its id}); OFF by default."""
    from agentic_core.ivva import entity_ivva as E
    return _g130(E.set_switch, str(vsb_id)[:120], user, body)


@router.post("/{vsb_id}/ivva/requests/{request_id}")
def entity_ivva_request_act(vsb_id: str, request_id: str, body: _Dict130[str, _Any130] = _Body130(...),
                            user: dict | None = Depends(get_current_user)):
    """The entity's owner records that they sent a prepared request themselves, that it was answered (the answer's
    sha256), or that the answer is recorded ({"state": ...}). Workstation sends nothing."""
    from agentic_core.ivva import entity_ivva as E
    return _g130(E.request_act, str(vsb_id)[:120], str(request_id)[:40], user, body)
