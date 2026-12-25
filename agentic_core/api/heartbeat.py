"""
Organism Heartbeat API — observe and control the continuous-autonomy scheduler.

The heartbeat (agentic_core/organism/heartbeat.py) keeps the IDBO self-running:
a circadian rhythm pulsing the nervous system, checking homeostasis, ticking the
transformation engine, and UEG-logging every beat. Expensive AI cognition is
opt-in and paced.

  GET  /api/v1/heartbeat/status     — running state, beats, circadian phase, recent beats
  POST /api/v1/heartbeat/beat       — fire one beat now (cheap; for demo/manual control)
  POST /api/v1/heartbeat/start      — start the continuous rhythm
  POST /api/v1/heartbeat/stop       — stop it
  POST /api/v1/heartbeat/configure  — set cadence + opt-in autonomous AI cycles

W2006 + W2007 (P7.7, P7.12; merged round N04) - organism_router, mounted behind require_admin as this router is:
  GET  /api/v1/organism/jobs        the job queue: each job and its lease, a count by state, each kind's switch
  GET  /api/v1/organism/loop        the loop's stop: stopped or running, who (an account id), when and why
  POST /api/v1/organism/loop/stop   the Owner's stop of the loop, by an administrator; no route resumes it
"""
from __future__ import annotations

from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from agentic_core.api._strict_models import STRICT

from agentic_core.auth.core import get_current_user

#  W579 (FU-359) — THE MODULE, NOT THE ATTRIBUTE. `from ... import heartbeat` binds the singleton
#  OBJECT once at import, so when a test reloads agentic_core/organism/heartbeat.py (which re-runs
#  `heartbeat = OrganismHeartbeat()`) these routes keep the OLD object while the module attribute
#  points at a new one. Measured: after a reload the two references differ, and a flag written on the
#  module object reports False through /status. Three separate diagnoses have ended at that split.
#  Binding the module and resolving `.heartbeat` per call is what a singleton means, and in
#  production - where nothing reloads - the two forms are identical.
from agentic_core.organism import heartbeat as _hb_mod

router = APIRouter(prefix="/api/v1/heartbeat", tags=["organism-heartbeat"])


@router.get("/status")
async def status():
    return _hb_mod.heartbeat.status()


@router.post("/beat")
async def beat():
    """Fire a single heartbeat now (cheap — pulse + homeostasis + transformation tick + UEG)."""
    return await _hb_mod.heartbeat.beat()


@router.post("/start")
async def start():
    _hb_mod.heartbeat.start()
    #  W666 (ledger v16 R6.0) - the status word is read from the flag, never written beside it.
    _running = bool(_hb_mod.heartbeat.running)
    return {"running": _running, "status": "started" if _running else "not started",
            "status_basis": ("the heartbeat's running flag is set" if _running else
                             "start was called and the heartbeat's running flag is still clear")}


@router.post("/stop")
async def stop(user: dict | None = Depends(get_current_user)):
    _hb_mod.heartbeat.stop()
    #  W2006 (A02's found row, "The heartbeat's stop keeps no name") - who stopped it: the signed-in administrator's
    #  ACCOUNT ID (never a name), and when; readiness names them
    from agentic_core.organism.loop_stop import account_said
    _by = _hb_mod.heartbeat.record_stop(account_said(user if isinstance(user, dict) else None))
    return {"running": _hb_mod.heartbeat.running, "status": "stopped", "stopped_by": _by["by"],
            "stopped_at": _by["at"]}


class ConfigureRequest(BaseModel):
    interval_seconds: Optional[int] = None
    auto_evolve: Optional[bool] = None      # opt-in: run AI evolution cycles autonomously
    auto_economy: Optional[bool] = None     # opt-in: run economy cycles autonomously
    auto_align: Optional[bool] = None       # opt-in: route vision gaps to tiers each beat (cheap)
    auto_compliance: Optional[bool] = None  # opt-in (§11, W288): re-screen living VSBs on the beat
    auto_ship: Optional[bool] = None        # opt-in (§13, W319): re-ship STALE repos on the beat
    auto_metabolic: Optional[bool] = None   # FU-367 (W609): run the recirculation loop on the beat (runtime only)
    metabolic_every: Optional[int] = None   # every N beats
    circadian_to_atp: Optional[bool] = None # FU-308 (W622): the circadian map reaches ATP (runtime only, default off)
    auto_loop: Optional[bool] = None        # W2006 (P7.7): the loop's job kinds (off by default, persisted)
    job_switches: Optional[Dict[str, bool]] = None   # W2006 (P7.7): any other job kind's switch, by its name


#  W656 (ledger v15 R3.0; Owner ruling 2026-10-10) - what a configure call can change, and so what is recorded
_LEVERS = ("interval_seconds", "auto_evolve", "auto_economy", "auto_align", "auto_compliance", "auto_ship",
           "auto_metabolic", "metabolic_every", "circadian_to_atp", "auto_loop", "job_switches")


#  Wave 4 batch E landing (W3468) - the job switches wave 4 landed, each turned ON only by the Owner, a person at
#  their own session (G119a review 1's rule for auto_ivva): G110b's standing duties, the organisation's observation
#  that G112's growth re-reads ride, G119a's IVVA and G119b's IVVA cadence. A wave that lands a switch adds it here;
#  test_g119a_landing_ lists them
PERSON_ONLY_SWITCHES = ("auto_role_duties", "auto_organisation_observation", "auto_ivva", "auto_ivva_cadence")


@router.post("/configure")
async def configure(req: ConfigureRequest, user: dict | None = Depends(get_current_user)):
    """Set the cadence and the autonomy levers. The levers are the Owner's own switches and are set directly,
    with no Change Control gate (Owner ruling 2026-10-10). EVERY CHANGE IS WRITTEN TO THE AUDIT LOG: which
    lever, from what, to what, and who - a lever that lets the organism act unprompted used to be switched
    with nothing anywhere recording that it had been."""
    hb = _hb_mod.heartbeat
    #  G119a review 1 (P18.12; decision 6) - IVVA's switch is turned ON only by the Owner, a person at their own session:
    #  never an issued key, a loop principal, a service identity or a job running as one (as POST /api/v1/ivva/start
    #  refuses them). Turning it off is anyone's who may configure. Nothing of a refused call is applied.
    #  Wave 4 batch E landing (W3468) - the same for every switch wave 4 landed (PERSON_ONLY_SWITCHES),
    #  G119b's cadence switch auto_ivva_cadence among them (IVVA's triggers file only while switches a person set are on)
    _on = sorted(k for k in PERSON_ONLY_SWITCHES if (req.job_switches or {}).get(k) is True)
    if _on:
        from agentic_core.auth import owner_ids as _oi119
        if _oi119.person_refusal(user):
            raise HTTPException(status_code=403, detail=(
                f"Refused: {', '.join(_on)} is turned on only by the Owner, a person at their own session - never "
                "an issued key, a loop principal, a service identity or a job running as one (G119a). Nothing was "
                "changed."))
    _before = {k: (dict(getattr(hb, k)) if isinstance(getattr(hb, k, None), dict) else getattr(hb, k, None))
               for k in _LEVERS}
    try:
        hb.configure(req.interval_seconds, req.auto_evolve, req.auto_economy,
                     req.auto_align, auto_compliance=req.auto_compliance,
                     auto_ship=req.auto_ship, auto_metabolic=req.auto_metabolic,
                     metabolic_every=req.metabolic_every, circadian_to_atp=req.circadian_to_atp,
                     auto_loop=req.auto_loop, job_switches=req.job_switches)
    except ValueError as _bad2006:     # W2006 - a switch no job kind registers: nothing of this call is applied
        raise HTTPException(status_code=422, detail=str(_bad2006)) from None
    _changes = [{"lever": k, "from": _before[k], "to": getattr(hb, k, None)}
                for k in _LEVERS if _before[k] != getattr(hb, k, None)]
    _recorded, _why_not = None, None
    if _changes:
        _by = (user or {}).get("username") if isinstance(user, dict) else None
        try:
            from agentic_core.gaas.v5 import UEGLogger
            UEGLogger().log({"type": "heartbeat.lever_changed", "changes": _changes,
                             "by": _by or "not identified (authentication is off)",
                             "basis": "set directly - the Owner's own switches carry no Change Control gate "
                                      "(Owner ruling 2026-10-10); this entry is the record of the change"})
            _recorded = True
        except Exception as _exc:                    # the lever is the Owner's: it is set whatever the log does
            _recorded, _why_not = False, f"{type(_exc).__name__}: {str(_exc)[:120]}"
    out = hb.status()
    out["lever_changes"] = _changes
    out["lever_changes_recorded"] = _recorded          # None: nothing changed, so there was nothing to record
    if _why_not:
        out["lever_changes_not_recorded_reason"] = (f"NOT RECORDED: the change was made and the audit log could "
                                                    f"not be written ({_why_not})")
    return out


# ── W2006 + W2007 (P7.7, P7.12): the job queue and the loop's stop, an administrator's (app_mvp's mount) ──────────
organism_router = APIRouter(prefix="/api/v1/organism", tags=["organism-jobs"])


@organism_router.get("/jobs")
async def organism_jobs(user: dict | None = Depends(get_current_user)) -> Dict[str, Any]:
    """The job queue: each job and its lease, newest first, and a count by state; each kind with its switch as it
    decides a claim now. Reads only. 503 when the store cannot be read whole."""
    from agentic_core.organism import jobs as _jobs, loop_stop as _ls
    user = user if isinstance(user, dict) else None
    try:
        out = _jobs.listing()
    except (OSError, ValueError) as exc:
        #  N04's review: a ValueError's words are the store's own (a torn line, or the cap and the Owner's roll), no path
        said = str(exc)[:300] if isinstance(exc, ValueError) else exc.__class__.__name__
        raise HTTPException(status_code=503, detail=(f"The job store could not be read whole ({said}), so nothing "
                                                     f"was read.")) from None
    hb = _hb_mod.heartbeat
    out["kinds"] = {k: {"switch": v["switch"], "switch_on": hb.job_switch(v["switch"]), "loop": v["loop"],
                        "recovery": v["recovery"], "phases": list(v["phases"]), "limits": v["limits"],
                        "runner_registered": k in _jobs.RUNNERS, "what": v["what"]}
                    for k, v in _jobs.JOB_KINDS.items()}
    out["per_beat"] = _jobs.per_beat()
    out["loop_stopped"] = _ls.stopped()
    out["basis"] = ("the job store read whole (data/jobs/jobs.jsonl, append-only); a job of a kind whose switch is "
                    "off is never claimed, and no loop job while the loop is stopped")
    return out


class LoopStopRequest(BaseModel):
    model_config = STRICT              # a reason and nothing else
    reason: str = Field("", max_length=500)


@organism_router.get("/loop")
async def organism_loop(user: dict | None = Depends(get_current_user)) -> Dict[str, Any]:
    """The loop's stop as the suspension record says it. Reads only."""
    from agentic_core.organism import loop_stop as _ls
    user = user if isinstance(user, dict) else None
    return {**_ls.read(), "resume": _ls.NO_RESUME_ROUTE}


@organism_router.post("/loop/stop")
async def organism_loop_stop(req: LoopStopRequest = LoopStopRequest(),
                             user: dict | None = Depends(get_current_user)) -> Dict[str, Any]:
    """The Owner's stop of the loop, made by an administrator (the router's mount): no approval, nothing read but
    the suspension record. Who: the administrator's account id. No route resumes it."""
    from agentic_core.organism import loop_stop as _ls
    out = _ls.stop(_ls.account_said(user if isinstance(user, dict) else None), req.reason, via="route")
    if not out["stopped"]:
        raise HTTPException(status_code=503, detail=out)
    return out
