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
