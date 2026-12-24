"""ATS's stop and its mode, for the administrator (W2101, P8.2). Mounted with the administrator's dependency.

  POST /api/v1/ops/ats/stop   ATS to OFF now, with who, when and why: no approval, nothing of Change Control read, the
                              UEG appended after (a failed append is reported and never blocks the stop). It takes a
                              reason and nothing else: a body naming a mode is refused (422), and no route raises it.
                              The stop is never held: a stop that waited on the holds register could not be relied on.
  GET  /api/v1/ops/ats/mode   the mode, who set it, when and why, and the sentence for each mode. Held from the public
                              (hold H39): with sign-in on, ON for the Owner's review accounts only.

There is no route that sets the mode: a raise is a Board-ratified Change Control change (agentic_core/ops/mode.py).

W2102 + W2103 (P8.3, P8.4; merged round A02) - what ATS can see, read and never acted on:
  GET /api/v1/ops/services    the capability census's service rows with their operations blocks, and each one's blast
                              radius computed now (agentic_core/ops/inventory.py); ?service=<id> answers one row.
  GET /api/v1/ops/ready       the readiness probes and the overall with its basis (agentic_core/ops/probes.py), run in
                              a thread with a time cap, and the last observations with the store's size. /health is
                              unchanged.
  Both read and write nothing, and are held from the public (hold H40): with sign-in on, ON for the Owner's review
  accounts only.
  GET /health/beat            (beat_router, mounted without the administrator's dependency) answers {"beat": "fresh"}
                              or {"beat": "stale"} and nothing else, only while the server setting OPS_BEAT_PATH is on;
                              off (the default, never set in the tree) it answers 404 as an unserved path does.

W2104 + W2105 (P8.5, P8.6; merged round A03) - what ATS tells, never acts on (agentic_core/ops/alerts.py, brief.py):
  GET  /api/v1/ops/alerts                     open and recent alerts (?alert_id=, ?day=), each with its four facts
                                              kept apart, each rule's false-alert rate, the day's budget and the cap.
  POST /api/v1/ops/alerts/{alert_id}/ack      {kind: "acted" | "not a problem"}, once.
  POST /api/v1/ops/alerts/{alert_id}/suppress {until, reason}: an expiry no later than 7 days is required.
  GET  /api/v1/ops/brief/latest, /brief/{day} the Owner's morning brief as written (writes nothing).
  Each is held with what ATS can see (A02's reads hold, found by its `what`).

W2111 (P8.10; merged round A06) - what runs unasked (agentic_core/ops/approvals.py), held the same way:
  GET  /api/v1/ops/approvals                  the actions and their tiers, the circuits, the refusals, the reserve.
  POST /api/v1/ops/approvals                  file a standing approval: a REQUEST in Change Control that only a
                                              person's explicit decision approves; a loop principal is refused.
  POST /api/v1/ops/circuits/{circuit_id}/close an administrator closes a circuit the retry-storm breaker opened.

G06 (merged round: A04 W2106 + W2107, A05 W2108 + W2109, A08 W2114 + W2115; P8.7, P8.8, P8.13, P8.14), held the same way:
  GET  /api/v1/ops/incidents                       open incidents, recent closed ones and the problems (?incident_id=
                                                   one, with its timeline across both chains and its latest diagnosis)
  POST /api/v1/ops/incidents/{incident_id}/transition  {to, expected_version, evidence}: compare-and-set; a person's
                                                   move (authorised needs a person's approved Change Control record)
  POST /api/v1/ops/incidents/{incident_id}/recovered   {evidence}: the "recovered" fact, kept apart from the state
  POST /api/v1/ops/incidents/{incident_id}/diagnose    {reproduce}: levels 1-4, deterministic (the native model is the
                                                   job kind ops.diagnose's, off); it moves the incident at most to
                                                   diagnosed and chooses no action
  POST /api/v1/ops/problems/{problem_id}/state     {to, expected_version, evidence}: a person's move of a problem
  GET  /api/v1/ops/snapshots                       each local snapshot's id, time, counts and verification; never a
                                                   path or a byte of a store (nothing in the snapshot folder is served)

G18 (merged round: A07 W2112 + W2113, A09 W2116 + W2117, A10 W2118 + W2119; P8.11, P8.12, P8.15, P8.16), held the
same way. An ENTITY's incidents are counts only here (agentic_core/ops/federation.py): GET /incidents lists an entity's
incident (and answers it by id, and lets it be moved) only under its owner's current consent and G08's admin_reach,
each read logged; otherwise an entity's incident is answered as an id naming nothing.
  POST /api/v1/ops/incidents/{incident_id}/verify  {kind: execution | closure, checks}: a person who neither proposed
                                                   nor ran it verifies it (agentic_core/ops/verify.py); never a model
  GET  /api/v1/ops/scorecard                       computed on read from the records; every figure with its
                                                   denominator or "not measured"; no target (agentic_core/ops/scorecard.py)
  GET  /api/v1/ops/knowledge                       the platform's known errors of every status; an entity's counted only
  POST /api/v1/ops/knowledge                       {incident_id, fields, review_days}: a candidate from a resolved
                                                   incident verified PASS
  POST /api/v1/ops/knowledge/{record_id}/{move}    accept (never by its proposer), reconfirm, deprecate: a person's
  GET  /api/v1/ops/problems/{problem_id}/package   the reproduction package (no code)
  POST /api/v1/ops/problems/{problem_id}/commission  the package filed as a commission of source "problem" with a
                                                   code_change Change Control record (HIGH); ATS writes no code
  POST /api/v1/ops/fixes                           {fix_incident, vsb_id, action_id}: a platform-verified fix offered to
                                                   ONE entity as a proposal (staged: one entity first)
  POST /api/v1/ops/fixes/{offer_id}/verify         {checks}: another person verifies the fix the entity applied
"""
from __future__ import annotations

from typing import Any, Dict

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from agentic_core.api._strict_models import STRICT
from agentic_core.auth.core import auth_enabled, get_current_user, request_owner_id
from agentic_core.ops import mode as ats_mode

router = APIRouter(prefix="/api/v1/ops", tags=["ats-ops"])

HOLD_ID = "H39"
READS_HOLD_ID = "H40"         # W2102 + W2103 - the services and readiness reads: the register's next free id when
#  part 2 ran (it writes the id here if another round took H40 first); the row is found by its `what`, never by the id
READS_HOLD_WHAT = ("What ATS can see: the services it watches with their blast radius, and their readiness with the "
                   "last observations")
READ_CAP_SECONDS = 25.0
READS_HELD = ("Held from the public: what ATS can see (its services and their readiness) is built and ON for the "
              "Owner's review accounts only (their row of the holds register); this account is not one of those.")
BEAT_SETTING = "OPS_BEAT_PATH"
HELD = ("Held from the public: ATS's mode and its sentences are built and ON for the Owner's review accounts only (their "
        "row of the holds register); this account is not one of those. The stop is not held: POST "
        "/api/v1/ops/ats/stop, or python -m agentic_core.ops stop on the machine.")


class StopRequest(BaseModel):
    model_config = STRICT          # a reason and nothing else: a mode named here is refused, never read
    reason: str = Field("", max_length=500)


def _held(user: Any) -> None:
    from agentic_core import holds
    if auth_enabled() and not holds.is_open("H39", user if isinstance(user, dict) else None):
        raise HTTPException(status_code=423, detail=HELD)


@router.post("/ats/stop")
async def ats_stop(req: StopRequest = StopRequest(), user: dict | None = Depends(get_current_user)) -> Dict[str, Any]:
    """Stop ATS now. The administrator's (the router's mount); no approval; reads nothing of Change Control."""
    signed = auth_enabled() and isinstance(user, dict)
    who = (f"user:{request_owner_id(user)}" if signed else "the administrator (sign-in is off)")
    out = ats_mode.stop(who, req.reason, via="route")
    if not out["stopped"]:              # review 1 of A01 - a stop that did not land is never answered 200
        raise HTTPException(status_code=503, detail=out)
    out["ledger"] = await ats_mode.log_stop(out, request_owner_id(user) if signed else "ops.route", verified=signed)
    return out


def _reads_held(user: Any) -> None:
    from agentic_core import holds
    if auth_enabled() and not holds.is_open("H40", user if isinstance(user, dict) else None):
        raise HTTPException(status_code=423, detail=READS_HELD)


@router.get("/services")
def ops_services(service: str | None = None, user: dict | None = Depends(get_current_user)) -> Dict[str, Any]:
    """W2102 (P8.3) - the services ATS watches, each with its blast radius computed now. Reads; writes nothing."""
    _reads_held(user)
    from agentic_core.ops import inventory
    try:
        out = inventory.services(only=service)
    except inventory.Refused as r:
        raise HTTPException(status_code=503, detail=str(r)) from None
    if service and not out["services"]:
        raise HTTPException(status_code=404, detail=f"no service row is named {service[:120]!r}")
    return out


@router.get("/ready")
async def ops_ready(user: dict | None = Depends(get_current_user)) -> Dict[str, Any]:
    """W2103 (P8.4) - readiness: every probe and the overall with its basis, in a thread with a time cap (a strict
    read of a large store never runs on the event loop), and the last observations with the store's size."""
    _reads_held(user)
    import asyncio
    from agentic_core.ops import observations, probes
    try:
        out = await asyncio.wait_for(asyncio.to_thread(probes.ready), timeout=READ_CAP_SECONDS)
    except asyncio.TimeoutError:
        out = probes.timed_out(READ_CAP_SECONDS)
    out["observations"] = observations.read(limit=10)
    return out


@router.get("/ats/mode")
def ats_mode_status(user: dict | None = Depends(get_current_user)) -> Dict[str, Any]:
    """The ATS mode as the suspension record gives it; reads, writes nothing."""
    _held(user)
    st = ats_mode.read_mode()
    return {**st, "modes": list(ats_mode.MODES), "sentences": dict(ats_mode.MODE_SENTENCES),
            "actions_basis": ats_mode.ACTIONS_BASIS,      # review 1 of A01 - no ATS action is built yet
            "raise_basis": ats_mode.RAISE_BASIS, "stop_basis": ats_mode.STOP_BASIS,
            "record": ats_mode.RECORD_NAME}


#  W2104 + W2105 (P8.5, P8.6; merged round A03) - ATS's alerts and the Owner's morning brief: the administrator's (the
#  router's mount) and held with what ATS can see (A02's reads hold, found by its `what`). Importing the alerts module
#  registers the kind "operations_alert" in the notification centre (its only emitter) and the synthetic sink (off).
from agentic_core.ops import alerts as _alerts2104  # noqa: E402
from agentic_core.ops import brief as _brief2105  # noqa: E402

NO_BRIEF = ("No morning brief has been written yet: the job ops.morning_brief writes one each UK day after the set time "
            "(OPS_BRIEF_AT, recommended 06:30 UK) once the Owner switches it on (auto_ops_morning_brief)")
NO_BRIEF_DAY = "No morning brief was written for {day}"


class AckRequest(BaseModel):
    model_config = STRICT          # the kind and nothing else
    kind: str = Field(..., max_length=20)


class SuppressRequest(BaseModel):
    model_config = STRICT          # an expiry and a reason; a suppression with no expiry is refused, never read as open
    until: str | None = Field(None, max_length=40)
    reason: str = Field("", max_length=300)


def _acting(user: Any) -> str:
    """Who acknowledged or suppressed: the signed-in account's id (never a name); with sign-in off, said so."""
    if auth_enabled() and isinstance(user, dict):
        return str(user.get("user_id") or "an account with no id")
    return "the administrator (sign-in is off)"


def _said(r: Exception) -> HTTPException:
    return HTTPException(status_code=getattr(r, "status", 503), detail=getattr(r, "detail", str(r)))


@router.get("/alerts")
def ops_alerts(alert_id: str | None = None, day: str | None = None,
               user: dict | None = Depends(get_current_user)) -> Dict[str, Any]:
    """W2104 (P8.5) - the open alerts and the recent ones (or one alert, or one UK day's), each with its four facts kept
    apart, each rule's false-alert rate, the day's budget against the cap. Reads; writes nothing."""
    _reads_held(user)
    try:
        if day is not None:
            _brief2105.check_day(day)
        return _alerts2104.listing(alert_id=alert_id, day=day)
    except _alerts2104.Refused as r:
        raise _said(r) from None


@router.post("/alerts/{alert_id}/ack")
def ops_alert_ack(alert_id: str, req: AckRequest, user: dict | None = Depends(get_current_user)) -> Dict[str, Any]:
    """W2104 - an administrator acknowledges an alert: "acted" or "not a problem", once."""
    _reads_held(user)
    try:
        return _alerts2104.acknowledge(alert_id, req.kind, _acting(user))
    except _alerts2104.Refused as r:
        raise _said(r) from None


@router.post("/alerts/{alert_id}/suppress")
def ops_alert_suppress(alert_id: str, req: SuppressRequest,
                       user: dict | None = Depends(get_current_user)) -> Dict[str, Any]:
    """W2104 - an administrator suppresses an alert's dedup key until an expiry no later than 7 days, with a reason;
    an open-ended suppression is refused (422)."""
    _reads_held(user)
    try:
        return _alerts2104.suppress(alert_id, req.until, req.reason, _acting(user))
    except _alerts2104.Refused as r:
        raise _said(r) from None


@router.get("/brief/latest")
def ops_brief_latest(user: dict | None = Depends(get_current_user)) -> Dict[str, Any]:
    """W2105 (P8.6) - the latest morning brief as it was written. Reads; writes nothing."""
    _reads_held(user)
    try:
        b = _brief2105.latest()
    except _alerts2104.Refused as r:
        raise _said(r) from None
    if b is None:
        #  after A03 (2026-12-06, PR 476's browser smoke): no brief yet is an answer, not a missing page - the panel asks
        #  this on every visit, and a 404 was logged by the browser as an error
        return {"brief": None, "said": NO_BRIEF}
    return b


@router.get("/brief/{day}")
def ops_brief_day(day: str, user: dict | None = Depends(get_current_user)) -> Dict[str, Any]:
    """W2105 - the morning brief of a UK day (YYYY-MM-DD) as it was written. Reads; writes nothing."""
    _reads_held(user)
    try:
        b = _brief2105.of_day(day)
    except _alerts2104.Refused as r:
        raise _said(r) from None
    if b is None:
        raise HTTPException(status_code=404, detail=NO_BRIEF_DAY.format(day=day))
    return b


#  W2111 (merged round A06, P8.10) - standing approvals, the recovery reserve and the circuits. The administrator's (the
#  router's mount), held with what ATS can see; a loop principal is refused by the rule's name. Filing a standing
#  approval files a REQUEST with Change Control: a person decides it there, and nothing here decides or runs anything.
from agentic_core.ops import approvals as _appr2111  # noqa: E402


class ApprovalRequest(BaseModel):
    model_config = STRICT
    action_id: str = Field(..., max_length=120)
    targets: Any = None
    environment: str = Field(..., max_length=20)
    expires_at: str = Field(..., max_length=40)
    single_use: bool = False
    bounds: Dict[str, Any] | None = None
    args: Dict[str, Any] | None = None
    rationale: str = Field("", max_length=500)


def _no_loop2111(user: Any) -> None:
    """A loop principal is refused by the rule's name (W2005). Read from the account, not from Change Control: this
    module's stop reads nothing of Change Control (W2101)."""
    from agentic_core.auth.loop_principals import LOOP_REFUSAL, is_loop_principal
    if is_loop_principal(user if isinstance(user, dict) else None):
        raise HTTPException(status_code=403, detail=LOOP_REFUSAL)


def _refused2111(r: Exception) -> HTTPException:
    return HTTPException(status_code=getattr(r, "status", 409), detail={"refused": getattr(r, "code", "refused"),
                                                                        "reason": str(r)})


@router.get("/approvals")
def ops_approvals(user: dict | None = Depends(get_current_user)) -> Dict[str, Any]:
    """W2111 (P8.10) - the registered actions, their tiers, the circuits, the refusals and the reserve. Reads."""
    _reads_held(user)
    try:
        return _appr2111.listing()
    except _appr2111.Refused as r:
        raise _refused2111(r) from None


@router.post("/approvals")
async def ops_approval_file(req: ApprovalRequest, user: dict | None = Depends(get_current_user)) -> Dict[str, Any]:
    """W2111 - file a standing approval with Change Control (a request: a person approves it there)."""
    _reads_held(user)
    _no_loop2111(user)
    principal = request_owner_id(user) if auth_enabled() and isinstance(user, dict) else None
    try:
        p = _appr2111.payload_for(req.action_id, req.targets, environment=req.environment, expires_at=req.expires_at,
                                  single_use=req.single_use, bounds=req.bounds, args=req.args)
        return await _appr2111.file_approval(p, principal, rationale=req.rationale)
    except _appr2111.Refused as r:
        _appr2111._refusal(r.code, r.reason, req.action_id, None, req.targets)
        raise _refused2111(r) from None


@router.post("/circuits/{circuit_id}/close")
def ops_circuit_close(circuit_id: str, user: dict | None = Depends(get_current_user)) -> Dict[str, Any]:
    """W2111 - an administrator closes a circuit the retry-storm breaker opened."""
    _reads_held(user)
    _no_loop2111(user)
    try:
        return _appr2111.close_circuit(circuit_id, _acting(user))
    except _appr2111.Refused as r:
        raise _refused2111(r) from None


#  G06 (W2106-W2109, W2114) - incidents and problems, their diagnosis, and the snapshots' listing. The administrator's
#  (the router's mount), held with what ATS can see; a loop principal is refused every write by the rule's name.
from agentic_core.ops import incidents as _inc2106  # noqa: E402


class TransitionRequest(BaseModel):
    model_config = STRICT
    to: str = Field(..., max_length=40)
    expected_version: int
    evidence: list[str] = Field(default_factory=list, max_length=20)


class RecoveredRequest(BaseModel):
    model_config = STRICT
    evidence: list[str] = Field(..., min_length=1, max_length=20)


class DiagnoseRequest(BaseModel):
    model_config = STRICT
    reproduce: bool = True


def _person2106(user: Any) -> Dict[str, Any]:
    """Who moves a record from a route: the administrator, a person (by account id; with sign-in off, said so)."""
    return {"id": _acting(user), "person": True}


def _entity_gate2116(incident_id: str, user: Any, listing: bool = False) -> None:
    """G18 (W2116, W2117; P8.15 clause 3) - an entity's incident is the platform's to read or move only under its
    owner's current consent and admin_reach (logged); otherwise it is answered as an id naming nothing."""
    from agentic_core.ops import federation as _fed2117
    try:
        inc = _inc2106.get(incident_id)
    except _inc2106.Refused as r:
        raise _said(r) from None
    if inc is not None and inc.get("vsb_id") and not _fed2117.admin_may_read(user, inc):
        #  each route's own answer for an id naming no incident, byte for byte
        raise HTTPException(status_code=404, detail=(f"no incident {incident_id[:40]!r}" if listing else
                                                     f"no incident {str(incident_id)[:40]}"))


@router.get("/incidents")
def ops_incidents(incident_id: str | None = None, user: dict | None = Depends(get_current_user)) -> Dict[str, Any]:
    """W2106 (P8.7) - incidents and problems; one incident with its timeline and its latest diagnosis. Reads only.
    G18 (W2117) - an entity's incidents and problems are counts only (federation), unless its owner consented."""
    _reads_held(user)
    from agentic_core.ops import federation as _fed2117
    if incident_id:
        _entity_gate2116(incident_id, user, listing=True)
    try:
        out = _inc2106.listing(incident_id=incident_id)
        _all2117 = _inc2106.read_doc()
    except _inc2106.Refused as r:
        raise _said(r) from None
    out["incidents"] = _fed2117.platform_rows(user, out["incidents"])
    out["problems"] = [p for p in out["problems"] if not p.get("vsb_id") and p.get("scope") != "entity"]
    out["entities"] = _fed2117.counts(_all2117["incidents"])
    #  review 1 of G18 - the totals are the platform's own: a total holding an entity's incidents gave, by difference
    #  with the platform's rows, the count the federation suppresses
    out["counts"] = _inc2106.counts_of(_fed2117.platform_only(_all2117["incidents"]))
    if incident_id:
        if not out["incidents"]:
            raise HTTPException(status_code=404, detail=f"no incident {incident_id[:40]!r}")
        from agentic_core.ops import diagnosis as _dgn2108
        try:
            out["diagnosis"] = _dgn2108.latest_for(incident_id)
        except _dgn2108.Refused as r:
            out["diagnosis"] = {"said": r.detail}
    return out


@router.post("/incidents/{incident_id}/transition")
def ops_incident_transition(incident_id: str, req: TransitionRequest,
                            user: dict | None = Depends(get_current_user)) -> Dict[str, Any]:
    """W2106 - a person moves an incident, compare-and-set on its version."""
    _reads_held(user)
    _no_loop2111(user)
    _entity_gate2116(incident_id, user)
    try:
        return _inc2106.transition(incident_id, req.to, req.expected_version, _person2106(user), req.evidence)
    except _inc2106.Refused as r:
        raise _said(r) from None


@router.post("/incidents/{incident_id}/recovered")
def ops_incident_recovered(incident_id: str, req: RecoveredRequest,
                           user: dict | None = Depends(get_current_user)) -> Dict[str, Any]:
    """W2106 - the "recovered" fact with its evidence (a fact: it resolves nothing)."""
    _reads_held(user)
    _no_loop2111(user)
    _entity_gate2116(incident_id, user)
    try:
        return _inc2106.record_recovered(incident_id, req.evidence, _person2106(user))
    except _inc2106.Refused as r:
        raise _said(r) from None


@router.post("/incidents/{incident_id}/diagnose")
async def ops_incident_diagnose(incident_id: str, req: DiagnoseRequest = DiagnoseRequest(),
                                user: dict | None = Depends(get_current_user)) -> Dict[str, Any]:
    """W2108 (P8.8) - a deterministic diagnosis (levels 1-4) in a thread; no model from this route."""
    _reads_held(user)
    _no_loop2111(user)
    _entity_gate2116(incident_id, user)
    import asyncio
    from agentic_core.ops import diagnosis as _dgn2108
    try:
        return await asyncio.to_thread(_dgn2108.diagnose, incident_id, _person2106(user), req.reproduce, False)
    except (_dgn2108.Refused, _inc2106.Refused) as r:
        raise _said(r) from None


def _fed2133(rec: Any) -> bool:
    from agentic_core.ops import federation as _fed2117
    return _fed2117.is_entity(rec)


@router.post("/problems/{problem_id}/state")
def ops_problem_state(problem_id: str, req: TransitionRequest,
                      user: dict | None = Depends(get_current_user)) -> Dict[str, Any]:
    """W2106 - a person moves a problem; a fix in the tree reads "fixed in tree, not deployed" until the Owner's
    recorded deploy."""
    _reads_held(user)
    _no_loop2111(user)
    try:
        #  review 1 of G18 (P8.15) - an entity's problem is its owner's: never moved (nor its record answered) from the
        #  platform's route; answered as a problem id naming nothing, byte for byte
        if any(p.get("id") == problem_id and _fed2133(p) for p in _inc2106.read_doc()["problems"]):
            raise HTTPException(status_code=404, detail=f"no problem {str(problem_id)[:40]}")
        return _inc2106.problem_state(problem_id, req.to, req.expected_version, _person2106(user), req.evidence)
    except _inc2106.Refused as r:
        raise _said(r) from None


@router.get("/snapshots")
def ops_snapshot_listing(user: dict | None = Depends(get_current_user)) -> Dict[str, Any]:
    """W2114 (P8.13) - the local snapshots: ids, times, counts and verification only. Reads only."""
    _reads_held(user)
    from agentic_core.ops import snapshots as _snp2114
    return _snp2114.listing()


#  G18 (W2112, W2113, W2116, W2117) - verification by another, the scorecard, knowledge, problems to commissions and
#  fix offers. The administrator's (the router's mount), held with what ATS can see; a loop principal is refused every
#  write by the rule's name, and every act names a person (agentic_core/ops/verify.py person_refusal).
class VerifyRequest(BaseModel):
    model_config = STRICT
    kind: str = Field(..., max_length=20)
    checks: Dict[str, Any] = Field(default_factory=dict)


class KnowledgeRequest(BaseModel):
    model_config = STRICT
    incident_id: str = Field(..., max_length=40)
    fields: Dict[str, str] = Field(default_factory=dict)
    review_days: int = 90


class FixOfferRequest(BaseModel):
    model_config = STRICT
    fix_incident: str = Field(..., max_length=40)
    vsb_id: str = Field(..., max_length=200)
    action_id: str = Field(..., max_length=60)


class FixVerifyRequest(BaseModel):
    model_config = STRICT
    checks: Dict[str, Any] = Field(default_factory=dict)


def _who2112(user: Any) -> Any:
    """The person an act is recorded for: the signed-in account; with sign-in off, the one administrator."""
    return user if isinstance(user, dict) else None


@router.post("/incidents/{incident_id}/verify")
def ops_incident_verify(incident_id: str, req: VerifyRequest,
                        user: dict | None = Depends(get_current_user)) -> Dict[str, Any]:
    """W2112 (P8.11) - a person who neither proposed nor ran it verifies an execution or a closure."""
    _reads_held(user)
    _no_loop2111(user)
    _entity_gate2116(incident_id, user)
    from agentic_core.ops import verify as _vrf2112
    try:
        return _vrf2112.verify_incident(incident_id, req.kind, req.checks, _who2112(user))
    except (_vrf2112.Refused, _inc2106.Refused) as r:
        raise _said(r) from None


@router.get("/scorecard")
def ops_scorecard(user: dict | None = Depends(get_current_user)) -> Dict[str, Any]:
    """W2112 (P8.11 clause 3) - the scorecard, computed now from the records. Reads; writes nothing."""
    _reads_held(user)
    from agentic_core.ops import scorecard as _sc2112
    try:
        return _sc2112.compute()
    except _inc2106.Refused as r:
        raise _said(r) from None


@router.get("/knowledge")
def ops_knowledge(user: dict | None = Depends(get_current_user)) -> Dict[str, Any]:
    """W2113 (P8.12) - the platform's known errors, every status; an entity's counted only. Reads."""
    _reads_held(user)
    from agentic_core.ops import knowledge as _kn2113
    try:
        return _kn2113.for_admin()
    except _kn2113.Refused as r:
        raise _said(r) from None


@router.post("/knowledge")
def ops_knowledge_propose(req: KnowledgeRequest, user: dict | None = Depends(get_current_user)) -> Dict[str, Any]:
    """W2113 - a candidate known error from a resolved incident whose closure verification reads PASS."""
    _reads_held(user)
    _no_loop2111(user)
    _entity_gate2116(req.incident_id, user)
    from agentic_core.ops import knowledge as _kn2113
    try:
        return _kn2113.propose(req.incident_id, dict(req.fields), _who2112(user), req.review_days)
    except (_kn2113.Refused, _inc2106.Refused) as r:
        raise _said(r) from None


@router.post("/knowledge/{record_id}/{move}")
def ops_knowledge_move(record_id: str, move: str, user: dict | None = Depends(get_current_user)) -> Dict[str, Any]:
    """W2113 - accept (another person than its proposer), reconfirm or deprecate a platform known error."""
    _reads_held(user)
    _no_loop2111(user)
    from agentic_core.ops import knowledge as _kn2113
    fn = {"accept": _kn2113.accept, "reconfirm": _kn2113.reconfirm, "deprecate": _kn2113.deprecate}.get(move)
    try:
        rec = next((r for r in _kn2113._read()["records"] if r.get("id") == record_id), None)
        if fn is None or rec is None or rec.get("scope") == "entity":
            raise HTTPException(status_code=404, detail=f"no knowledge record {record_id[:40]!r}")
        return _kn2113.served(fn(record_id, _who2112(user)))
    except _kn2113.Refused as r:
        raise _said(r) from None


@router.get("/problems/{problem_id}/package")
def ops_problem_package(problem_id: str, user: dict | None = Depends(get_current_user)) -> Dict[str, Any]:
    """W2113 - one problem's reproduction package (a reproduction, no code). Reads."""
    _reads_held(user)
    from agentic_core.ops import problems as _prb2113
    try:
        p = _prb2113.problem(problem_id)
        if _fed2133(p):
            raise HTTPException(status_code=404, detail=f"no problem {problem_id[:40]}")
        return _prb2113.package(problem_id)
    except (_prb2113.Refused, _inc2106.Refused) as r:
        raise _said(r) from None


@router.post("/problems/{problem_id}/commission")
async def ops_problem_commission(problem_id: str, user: dict | None = Depends(get_current_user)) -> Dict[str, Any]:
    """W2113 - file the problem's package as a commission of source "problem" (code_change, HIGH)."""
    _reads_held(user)
    _no_loop2111(user)
    from agentic_core.api import commissions as _cm2113
    from agentic_core.ops import commission_bridge as _cb2113
    from agentic_core.ops import problems as _prb2113
    try:
        if _fed2133(_prb2113.problem(problem_id)):
            raise HTTPException(status_code=404, detail=f"no problem {problem_id[:40]}")
        return await _cb2113.file(problem_id, _acting(user))
    except (_prb2113.Refused, _inc2106.Refused) as r:
        raise _said(r) from None
    except _cm2113.Refused as r:
        raise r.http() from None


@router.post("/fixes")
def ops_fix_offer(req: FixOfferRequest, user: dict | None = Depends(get_current_user)) -> Dict[str, Any]:
    """W2117 (P8.15 clause 4) - a platform-verified fix offered to ONE entity as a proposal (staged)."""
    _reads_held(user)
    _no_loop2111(user)
    from agentic_core.ops import actions as _act2116
    from agentic_core.ops import scope as _scp2116
    try:
        return _act2116.offer(_who2112(user), req.fix_incident, req.vsb_id, req.action_id)
    except (_act2116.Refused, _scp2116.NotFound, _inc2106.Refused) as r:
        raise _said(r) from None


@router.post("/fixes/{offer_id}/verify")
def ops_fix_verify(offer_id: str, req: FixVerifyRequest, user: dict | None = Depends(get_current_user)) -> Dict[str, Any]:
    """W2117 - another person than the one who applied it verifies an entity's fix."""
    _reads_held(user)
    _no_loop2111(user)
    from agentic_core.ops import actions as _act2116
    from agentic_core.ops import scope as _scp2116
    from agentic_core.ops import verify as _vrf2112
    try:
        return _act2116.verify_fix(_who2112(user), offer_id, req.checks)
    except (_act2116.Refused, _scp2116.NotFound, _vrf2112.Refused) as r:
        raise _said(r) from None


from fastapi.routing import APIRoute as _APIRoute2103  # noqa: E402


#  W2103 (P8.4; ATS question 7) - the beat path, for a second uptime check the Owner may point at it. Mounted with no
#  dependency: it says one of two words and nothing else, and only while OPS_BEAT_PATH is on (the Owner's server
#  setting; never set in the tree). Off, it answers exactly as an unserved path does, for every method: its route
#  matches nothing then (A02's review: a route that matched the path answered a POST or HEAD 405, which said the
#  path exists).
def _beat_on() -> bool:
    import os
    return (os.environ.get(BEAT_SETTING) or "").strip().lower() in ("1", "true", "on", "yes")


class _BeatRoute(_APIRoute2103):
    """Matches only a GET, and only while OPS_BEAT_PATH is on; otherwise the path is unserved: the router's own 404."""

    def matches(self, scope):
        from starlette.routing import Match
        if scope.get("type") != "http" or scope.get("method") != "GET" or not _beat_on():
            return Match.NONE, {}
        return super().matches(scope)


beat_router = APIRouter(tags=["ats-ops"], route_class=_BeatRoute)


@beat_router.get("/health/beat")
def health_beat() -> Dict[str, str]:
    if not _beat_on():                      # the second wall: the route matches nothing while it is off
        raise HTTPException(status_code=404, detail="Not Found")
    from agentic_core.ops import probes
    try:
        fresh = probes.heartbeat()[0]["state"] == "healthy"
    except Exception:                       # noqa: BLE001 - unread is never fresh
        fresh = False
    return {"beat": "fresh" if fresh else "stale"}


#  ── merged round G88 (FU-2941; P8.9): A PERSON STARTS A TYPED RECOVERY ACTION AND VERIFIES ITS ROLLBACK ─────────────
#  The administrator's (the router's mount), held with what ATS can see (H40) and with the one Centre page's acts
#  (H66); a person's act each (owner_ids.person_refusal: never a loop principal, an issued key, a model or a machine):
#  POST /api/v1/ops/recover                    {action_id, target, args, approval_id, digest}: the typed action checked
#                                              as run() checks it before anything (typed, run here, the registry guard,
#                                              a known target, typed arguments), then ENQUEUED as one ops.recover job
#                                              naming the standing approval; the job runs only while its switch
#                                              (auto_ops_recover) is on, through run(), whose gate needs that person's
#                                              approval: nothing runs here
#  GET  /api/v1/ops/recover                    the recovery jobs queued and the runs with their rollback and whether a
#                                              person verified it (ids, words and instants; no person's words)
#  POST /api/v1/ops/recover/lever/{cca_id}/rollback  lever.set's rollback: the lever a Change Control change set goes
#                                              back to its recorded prior value (run.rollback_lever), an
#                                              administrator's act, recorded under their account id
#  POST /api/v1/ops/recover/runs/{run_id}/verify     {checks}: a person who neither asked for nor ran it verifies the
#                                              rollback (verify.record, subject "rollback")
class RecoverRequest(BaseModel):
    model_config = STRICT
    action_id: str = Field(..., max_length=60)
    target: str = Field(..., max_length=120)
    args: Dict[str, Any] = Field(default_factory=dict)
    approval_id: str = Field(..., min_length=1, max_length=80)
    digest: str | None = Field(None, max_length=80)


class RollbackVerifyRequest(BaseModel):
    model_config = STRICT
    checks: Dict[str, Any] = Field(default_factory=dict)


def _act_g88(user: Any) -> None:
    """A person's act (a machine is refused first), then held (H40, H66), as the Centre's acts are."""
    _no_loop2111(user)
    from agentic_core import holds
    from agentic_core.auth import owner_ids
    why = owner_ids.person_refusal(user)
    if why:
        raise HTTPException(status_code=403, detail=why)
    _reads_held(user)
    if not holds.is_open("H66", user if isinstance(user, dict) else None):
        raise HTTPException(status_code=423, detail="held: the one Centre page's acts are shown to the review accounts "
                                                    "only while its hold stands (docs/HOLDS_REGISTER.json)")


@router.post("/recover")
def ops_recover_enqueue(req: RecoverRequest, user: dict | None = Depends(get_current_user)) -> Dict[str, Any]:
    """FU-2941: a typed recovery action enqueued by its id, target and typed arguments, naming the standing approval."""
    _act_g88(user)
    from agentic_core.ops import actions as _act, run as _run
    from agentic_core.ops import verify as _vrf
    from agentic_core.organism import jobs as _jobs
    try:
        decl = _act.typed(req.action_id)
        if req.action_id in _run.NOT_RUN_HERE or not decl.get("runs"):
            raise HTTPException(status_code=409, detail=_run.NOT_RUN_HERE.get(req.action_id,
                                                                               f"{req.action_id} is not run here"))
        why = _act.target_refusal(req.target) or _run._target_known(decl, req.target)
        if why:
            raise HTTPException(status_code=403, detail=why if why.startswith("refused") else
                                f"refused: {why}; nothing was queued")
        args = _act.check_args(decl, req.args)
    except _act.Refused as r:
        raise HTTPException(status_code=r.status, detail=r.detail) from None
    payload = {"action_id": req.action_id, "target": req.target, "args": args, "approval_id": req.approval_id,
               "digest": req.digest, "requested_by": _vrf.actor(user)[:120]}
    try:
        job = _jobs.enqueue("ops.recover", payload=payload)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=f"refused: {str(e)[:160]}; nothing was queued") from None
    return {"job": job.get("job"), "state": job.get("state"), "action_id": req.action_id, "target": req.target,
            "approval_id": req.approval_id,
            "said": ("queued: it runs only while the job kind ops.recover is switched on (auto_ops_recover, the Owner's, "
                     "off by default), through the one runner, whose gate needs the standing approval named; its run "
                     "and its rollback are listed here")}


def _run_row_g88(r: Dict[str, Any]) -> Dict[str, Any]:
    from agentic_core.ops import run as _run
    rb = r.get("rollback") or {}
    return {"id": r.get("id"), "action_id": r.get("action_id"), "targets": list(r.get("targets") or []),
            "state": r.get("state"), "at": r.get("at"), "approval_id": r.get("approval_id"),
            "rollback": {"ran": rb.get("ran"), "outcome": rb.get("outcome"), "at": rb.get("at")},
            "verified": _run.rollback_verified(str(r.get("id"))) if rb.get("ran") else None}


@router.get("/recover")
def ops_recover_listing(user: dict | None = Depends(get_current_user)) -> Dict[str, Any]:
    """FU-2941: the recovery jobs and the runs, each with its rollback and its verification. Reads."""
    _reads_held(user)
    from agentic_core.ops import run as _run
    from agentic_core.organism import jobs as _jobs
    try:
        runs = _run.runs()
    except _run.Refused as r:
        raise HTTPException(status_code=r.status, detail=r.reason) from None
    try:
        queued = [{"job": j.get("job"), "state": j.get("state"), "at": j.get("at"),
                   "action_id": (j.get("payload") or {}).get("action_id"),
                   "target": (j.get("payload") or {}).get("target")}
                  for j in _jobs.listing()["jobs"] if j.get("kind") == "ops.recover"]
    except ValueError:
        queued = None
    return {"jobs": queued, "runs": [_run_row_g88(r) for r in reversed(runs[-50:])],
            "said": "a rollback is verified by a person who neither asked for nor ran it; never by its executor"}


@router.post("/recover/lever/{cca_id}/rollback")
def ops_recover_lever_rollback(cca_id: str, user: dict | None = Depends(get_current_user)) -> Dict[str, Any]:
    """FU-2941: lever.set's rollback, an administrator's act on the change, recorded under their account id."""
    _act_g88(user)
    from agentic_core.ops import run as _run
    from agentic_core.ops import verify as _vrf
    if not isinstance(cca_id, str) or len(cca_id) > 80:
        raise HTTPException(status_code=404, detail="no change by that id")
    try:
        rec = _run.rollback_lever(cca_id, _vrf.actor(user))
    except _run.Refused as r:
        raise HTTPException(status_code=r.status, detail=r.reason) from None
    return {"run": _run_row_g88(rec), "said": rec["rollback"].get("said")}


@router.post("/recover/runs/{run_id}/verify")
def ops_recover_verify(run_id: str, req: RollbackVerifyRequest,
                       user: dict | None = Depends(get_current_user)) -> Dict[str, Any]:
    """FU-2941: a person other than its executor (and other than who asked for it) verifies a run's rollback."""
    _act_g88(user)
    from agentic_core.ops import run as _run
    from agentic_core.ops import verify as _vrf
    try:
        rec = _run.get(str(run_id)[:80])
    except _run.Refused as r:
        raise HTTPException(status_code=r.status, detail=r.reason) from None
    if not isinstance(rec, dict):
        raise HTTPException(status_code=404, detail="no run by that id")
    if not (rec.get("rollback") or {}).get("ran"):
        raise HTTPException(status_code=409, detail="refused: no rollback ran for this run, so there is nothing to "
                                                    "verify; nothing was written")
    ex = {str(x) for x in (rec.get("executor"),) if x}
    asked = {str(x) for x in (rec.get("requested_by"),) if x}
    try:
        v = _vrf.record("rollback", rec["id"], req.checks, _who2112(user), not_by={"executed": ex, "proposed": asked})
    except _vrf.Refused as r:
        raise _said(r) from None
    return {"verification": v["id"], "outcome": v["outcome"], "said": v["said"]}
