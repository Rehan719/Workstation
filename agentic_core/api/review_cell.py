"""THE REVIEW CELL'S RECORDS - the door by which a review is recorded, and the answers that read them.

OWNER RULING 2026-10-12 (the review cell, clauses 1, 2, 3 and 5). A review is a RECORD. This router is the one
door that writes one, and it is the administrator's:

  POST /api/v1/review/record      record a rule check, an agent's review or a person's signature for one tool
  GET  /api/v1/review/tier/{tool} what that tool's answers say about review, by the function they all use
  GET  /api/v1/review/records     every record, each with whether it counts and why not

WHAT THE DOOR REFUSES AND WHAT IT KEEPS
- A record that falls short of its tier's rule is REFUSED, in the rule's own words, and nothing is stored: a rule
  check naming no test, an agent's review naming no checklist or source, a signature with no name, no credential
  as stated, no statement of what was reviewed, or no lapse date that is still ahead.
- TWO KINDS of record that do not count ARE kept: the review of an agent that has not been calibrated, and
  (W1195c) a calibrated agent's review that the run calibrating it does not hold. The ruling asks that such a review
  be labelled, not hidden - so it is stored, reported beside the tool with its reason, and raises nothing.
- A signature is entered by the administrator and is the PERSON'S statement: the credential is stored as stated
  and every answer says this platform did not verify it. Who entered it is recorded beside it.
- Nothing here composes a review. An agent's review is recorded by whoever ran it, with the model that reviewed;
  Workstation's own Care reviewer (care_reviewer.py, W1100) is run over the calibration set by its own route.
- W1183: only a run made by that route, dated the day it is made, calibrates the agent. A run typed through
  /calibration/run is a person's account of what was flagged: it is kept, says which door it came by, and
  calibrates nothing.
- W1195c: a run made by that route records the digest of what its reviewer was shown, and each case answered in
  another form than the one asked for; it starts only when the context the local runtime reports for its model holds
  the longest prompt the set sends. An agent's review counts only when the model and build it names are those of
  the run that calibrated it, and it is dated on or after that run.

No tier, record or sentence claims a professional's role for an agent.
"""
from __future__ import annotations

import time
import uuid
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from agentic_core.api import _review_tier as _rt
from agentic_core.auth.core import get_current_user, require_admin

router = APIRouter(prefix="/api/v1/review", tags=["review-cell"])


class ReviewRecord(BaseModel):
    model_config = {"extra": "forbid"}
    tool: str
    tier: str
    date: str
    # checked by rule
    rule: Optional[str] = None
    test: Optional[str] = None
    # reviewed by Workstation's specialist agent
    checklist: Optional[str] = None
    #  W921 (P5.15 clause 2) - each source read is {"source": a register id, "page": what was read, "read_on": a date};
    #  a bare string is accepted at the door only so the refusal can say what it lacks
    sources_read: Optional[List[Any]] = None
    tool_version: Optional[str] = None
    model: Optional[str] = None
    #  W1195c (FU-1821) - the build of the model that reviewed, as its runtime reports it: a review counts only when its
    #  model and build are those of the run that calibrated its agent
    build: Optional[str] = None
    #  W691 - the agent is NAMED; whether it is calibrated is read from its recorded run, never sent here
    agent: Optional[str] = None
    discipline: Optional[str] = None
    could_not_check: Optional[str] = None
    # signed by a qualified person
    name: Optional[str] = None
    credential_as_stated: Optional[str] = None
    reviewed: Optional[str] = None
    lapses_on: Optional[str] = None
    note: Optional[str] = None


def _entered_by(user: Any) -> str:
    #  who entered the record: the signed-in name, or the single-user label when authentication is off
    return (user.get("username") if isinstance(user, dict) else None) or "single-user-mode"


def _write_record(rec: Dict[str, Any], user: Any) -> Dict[str, Any]:
    """W1759 - THE ONE WRITER OF A REVIEW RECORD: what the record door stores, and what the administrator's Care run
    writes, judged and kept the same way. Moved here from record_review unchanged."""
    verdict = _rt.counts(rec)
    #  W1195c (FU-1821) - and a calibrated agent's review that its calibrated run does not hold is kept the same way
    kept_though_not_counted = bool(verdict.get("uncalibrated_agent_review") or verdict.get("not_held_to_run"))
    if not verdict["counts"] and not kept_though_not_counted:
        #  refused where the caller receives it, before anything is written
        raise HTTPException(status_code=422, detail=(
            f"Not recorded: {verdict['why_not']}. A record is stored only when it meets the rule of the tier "
            f"it claims."))
    if rec.get("tier") == _rt.REVIEWED_BY_AGENT and not str(rec.get("model") or "").strip():
        raise HTTPException(status_code=422, detail="Not recorded: an agent's review names the model that reviewed.")
    #  W1817 (P5.15 clause 8) - an agent's review of a tool on which a miss has been repeated says that a person's check
    #  is asked for, each in its own sentence
    if rec.get("tier") == _rt.REVIEWED_BY_AGENT:
        from agentic_core.api import _review_misses as _rm
        _checks = _rm.checks_asked(rec.get("tool"))
        if _checks:
            rec["persons_check_asked"] = [c["said"] for c in _checks]
    rec["record_id"] = f"rev-{uuid.uuid4().hex[:10]}"
    rec["entered_by"] = _entered_by(user)
    rec["entered_at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    from agentic_core.config import mutate_json

    def _add(existing):
        rows = existing if isinstance(existing, list) else []
        rows.append(rec)
        return rows
    mutate_json(_rt._path(), _add, list)
    return {"recorded": True, "record_id": rec["record_id"], "counts": verdict["counts"],
            "why_not": verdict.get("why_not"),
            "kept_though_not_counted": kept_though_not_counted,
            "kept_basis": (("the review of an agent that has not been calibrated is kept and shown, labelled, and "
                            "does not raise the tool's tier") if verdict.get("uncalibrated_agent_review") else
                           (f"the review of a calibrated agent that is not held to the run that calibrated it "
                            f"({verdict.get('not_held_because')}) is kept and shown, labelled, and does not raise the "
                            f"tool's tier") if kept_though_not_counted else None),
            "tool_now_says": _rt.review_statement(rec["tool"])}


@router.post("/record")
async def record_review(req: ReviewRecord, user: dict | None = Depends(get_current_user)):
    if not str(req.tool or "").strip():
        raise HTTPException(status_code=422, detail="a record names the tool it is for")
    rec = {k: v for k, v in req.model_dump().items() if v is not None}
    #  W1759 - through the one writer, which the administrator's Care run writes its record through too
    return _write_record(rec, user)


class CalibrationRun(BaseModel):
    model_config = {"extra": "forbid"}
    agent: str
    discipline: str = "care"
    model: str
    configuration: str                     # "model" or "floor" - what was serving when the agent was run
    date: str
    flags: Dict[str, List[str]]            # {case id: the reasons the agent flagged}; a rate is never sent


@router.post("/calibration/run")
async def record_calibration_run(req: CalibrationRun, user: dict | None = Depends(get_current_user)):
    """Record what a reviewer agent flagged on each case of a calibration set. THE RATES ARE COMPUTED HERE, from
    the flags and the set; a caller cannot assert one."""
    from agentic_core.api import _review_calibration as _cal
    the_set = _cal.load_set(req.discipline)
    if not the_set:
        raise HTTPException(status_code=422, detail=f"Not recorded: no calibration set exists for {req.discipline!r}.")
    if req.configuration not in _cal.CONFIGURATIONS:
        raise HTTPException(status_code=422, detail=f"configuration is one of {list(_cal.CONFIGURATIONS)}")
    if not str(req.agent).strip() or not str(req.model).strip() or _rt._date(req.date) is None:
        raise HTTPException(status_code=422, detail="Not recorded: a run names its agent, its model and its date.")
    #  W1099 (FU-1054) - WHETHER THE SET CAN BE RUN ON THE RUN'S DATE IS COMPUTED, never read from a flag, and every
    #  reason it cannot is said where the caller receives it: a run on cases not written out, or on sources not
    #  read, measured nothing
    can = _cal.runnable(the_set, on=_rt._date(req.date))
    if not can["runnable"]:
        raise HTTPException(status_code=409, detail=(
            f"Not recorded: the calibration set cannot be run on {can['on']}: " + "; ".join(can["why_not"]) + "."))
    known = {c["id"] for c in the_set.get("cases") or []}
    unknown = sorted(set(req.flags) - known)
    if unknown:
        raise HTTPException(status_code=422, detail=f"Not recorded: {unknown} are not cases of this set.")
    return _store_run(the_set, user, agent=req.agent.strip(), discipline=req.discipline, model=req.model.strip(),
                      configuration=req.configuration, date=req.date, flags=req.flags, door=_cal.TYPED_DOOR)


def _store_run(the_set: Dict[str, Any], user: Any, **fields: Any) -> Dict[str, Any]:
    """W1100 - the one way a run is kept, whoever entered its flags: with the set's version, who entered it and when,
    and the rates computed here from the flags. W1183 - with the door it came by, and the digest of the set as it
    stood, so a case edited under the same version voids it."""
    from agentic_core.api import _review_calibration as _cal
    from agentic_core.config import mutate_json
    run = {"run_id": f"cal-{uuid.uuid4().hex[:10]}", **fields, "set_version": the_set.get("version"),
           "set_digest": _cal.set_digest(the_set),
           "entered_by": _entered_by(user), "entered_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}

    def _add(existing):
        rows = existing if isinstance(existing, list) else []
        rows.append(run)
        return rows
    mutate_json(_cal._runs_path(), _add, list)
    return {"recorded": True, "run_id": run["run_id"], "score": _cal.score(the_set["cases"], fields["flags"]),
            "agent_now": _cal.calibration_of(run["agent"], fields["discipline"])}


def _context_refusal(ctx: Dict[str, Any], longest: Dict[str, Any]) -> str:
    """W1195c (FU-1831) - why a run does not start, in the words its caller receives: what the runtime reported of the
    context it gives the run's model, and the rule a run starts by. The rule is a bound, not a size: the figure is
    bytes, and the prompt is fewer tokens than that."""
    needs = (f"a context of at least {longest.get('needs')} tokens: the bytes of the longest prompt the set sends "
             f"({longest.get('case')}, {longest.get('prompt_bytes')} bytes) and of the reply that flags each of the "
             f"set's reasons once ({longest.get('reply_bytes')} bytes), since no token is shorter than one byte; the "
             "prompt's own token count is not read here")
    n = ctx.get("context_length")
    if isinstance(n, int) and not isinstance(n, bool):
        return (f"Not run: the local runtime gives {ctx.get('model')} a context of {n} tokens, and a run starts only "
                f"with {needs}. Give the model a longer context (with Ollama, OLLAMA_CONTEXT_LENGTH) and run again; "
                "nothing was asked of it.")
    return (f"Not run: {ctx.get('basis')}. A run starts only when the runtime reports, for its model, {needs}; "
            "nothing was asked of it.")


class AgentRun(BaseModel):
    model_config = {"extra": "forbid"}
    discipline: str = "care"
    date: str                              # the day the run is made: the set must be runnable on it


@router.post("/calibration/agent-run")
async def run_reviewer_agent(req: AgentRun, user: dict | None = Depends(get_current_user)):
    """W1100 (FU-1054 part 2) - Workstation's reviewer agent over every case of the set, what it flagged recorded as
    one run. Nothing is asked of a model unless the set can be run on the date. A case the floor answered is no
    review, and a run is one model's: a run with either is refused, and nothing is kept."""
    import importlib
    from agentic_core.api import _review_calibration as _cal
    #  W1818 (P5.15 clause 7) - EACH DISCIPLINE WITH A REVIEWER AGENT RUNS ITS OWN OVER ITS OWN SET, through this one
    #  door: Care's was the first, Law's is the second. Its module is the one that builds its prompt (SHOWN_BY)
    if req.discipline not in _cal.REVIEWER_OF or req.discipline not in _cal.SHOWN_BY:
        raise HTTPException(status_code=422, detail=(
            f"Not run: Workstation has no reviewer agent for {req.discipline!r}; it has one for "
            f"{', '.join(sorted(_cal.REVIEWER_OF))}."))
    _cr = importlib.import_module(_cal.SHOWN_BY[req.discipline])
    the_set, day = _cal.load_set(req.discipline), _rt._date(req.date)
    if not the_set or day is None:
        raise HTTPException(status_code=422, detail="Not run: a run names its date, on a set that exists.")
    can = _cal.runnable(the_set, on=day)
    if not can["runnable"]:
        raise HTTPException(status_code=409, detail=(
            f"Not run: the calibration set cannot be run on {can['on']}: " + "; ".join(can["why_not"]) + "."))
    #  W1183 - A RUN IS DATED THE DAY IT IS MADE: a run said to be of another day is refused before a model is asked
    today = _cal._today()
    if day != today:
        raise HTTPException(status_code=422, detail=(
            f"Not run: a run is dated the day it is made ({today.isoformat()}), not {day.isoformat()}."))
    #  W1195c (FU-1831) - THE RUN STARTS ONLY WHEN ITS MODEL'S CONTEXT HOLDS EVERY PROMPT. The context the local runtime
    #  gives the model the reviewer is served by (the runtime's default, as the orchestrator resolves it) is read as the
    #  runtime reports it, before any model is asked. The run is refused while that context is shorter than the longest
    #  prompt the set sends with the reply that flags each reason once, counted in bytes (no token is shorter than a
    #  byte, so the figure is a bound and not the prompt's size), or while the runtime reports none: a prompt cut to fit
    #  would leave the run saying what its reviewer was shown while it read less
    import asyncio
    from agentic_core.ai.native import model_resource as _mr
    longest = _cr.longest_prompt(the_set)
    ctx = await asyncio.to_thread(_mr.context_given, "ollama")
    n_ctx = ctx.get("context_length")
    if not isinstance(n_ctx, int) or isinstance(n_ctx, bool) or n_ctx < longest["needs"]:
        raise HTTPException(status_code=409, detail=_context_refusal(ctx, longest))
    started = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    #  W1195c (FU-1821) - what the reviewer is shown, over its fixed probe, taken before any model is asked
    shown = _cr.shown_digest(the_set)
    got = await _cr.run_on_set(the_set)
    finished = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    #  W2909 - a case the policy gate did not let be reviewed is no review: the run is not recorded, so no calibration
    #  count is made from a set some of whose cases were never reviewed
    if got.get("refused_by_gate"):
        raise HTTPException(status_code=409, detail=(
            f"Not recorded: the policy gate did not let {len(got['refused_by_gate'])} of the set's case(s) be reviewed "
            f"({', '.join(got['refused_by_gate'])}); nothing was flagged or passed for them, and nothing was kept."))
    if got["floor_answered"]:
        raise HTTPException(status_code=409, detail=(
            f"Not recorded: no model served {len(got['floor_answered'])} of the set's case(s) "
            f"({', '.join(got['floor_answered'])}), and the floor cannot review; nothing was flagged for them."))
    if len(got["models"]) != 1:
        raise HTTPException(status_code=409, detail=(
            f"Not recorded: the cases were reviewed by {len(got['models'])} models "
            f"({', '.join(got['models']) or 'none'}); a run is one model's."))
    #  W1183 - KEPT WHOLE: the door, what each case was answered with beyond its flags, the cases not answered, which
    #  model and build reviewed, and when the run began and ended
    from agentic_core.ai.gateway import served_identity_of
    out = _store_run(the_set, user, agent=_cr.AGENT, discipline=req.discipline, model=got["models"][0],
                     configuration="model", date=day.isoformat(), flags=got["flags"], door=_cal.AGENT_DOOR,
                     per_case=got["per_case"], not_answered=got["not_answered"],
                     not_in_form=got["not_in_form"], shown_digest=shown,
                     served_identity=served_identity_of(got["models"][0]),
                     runtime_context={"model": ctx.get("model"), "context_length": n_ctx, "basis": ctx.get("basis"),
                                      "runtime_version": ctx.get("runtime_version"),
                                      "needs": longest["needs"], "longest_case": longest["case"],
                                      "longest_prompt_bytes": longest["prompt_bytes"],
                                      "longest_reply_bytes": longest["reply_bytes"]},
                     started_at=started, finished_at=finished)
    return {**out, "lines_not_read_as_flags": got["lines_not_read_as_flags"], "not_answered": got["not_answered"],
            "not_in_form": got["not_in_form"]}


@router.get("/calibration/{agent}")
async def calibration_of_agent(agent: str, discipline: str = "care"):
    from agentic_core.api import _review_calibration as _cal
    said = _cal.calibration_statement(agent, discipline)
    #  W1183 - the statement every page reads, the days the set can be run, and the server's own date, so a run can
    #  be asked for on the day the server will date it
    #  W1732 (FU-1822) - and, beside the digest of what the discipline's reviewer is shown, what it is not shown though
    #  cases rely on it, why, and each such case saying it measures the reviewer's recall
    #  W1817 (P5.15 clause 8) - and its misses, beside its rates, which they never change
    from agentic_core.api import _review_misses as _rm
    return {"agent": agent, "discipline": discipline, **_cal.calibration_of(agent, discipline), "statement": said,
            "window": said["set"]["window"], "today": _cal._today().isoformat(),
            "not_shown": _cal.not_shown(discipline) if agent == _cal.REVIEWER_OF.get(discipline) else [],
            "misses": _rm.of_agent(agent)}


class MissRecord(BaseModel):
    """W1817 (P5.15 clause 8) - a miss, recorded by an administrator against the review it was missed in."""
    model_config = {"extra": "forbid"}
    record_id: str                         # the review record the miss is against: an agent's review
    item: str                              # the checklist item it falls under, in the discipline's own words
    what: str                              # what was missed
    found_in: str                          # a register row, an audit finding, or a person's report
    found_ref: str = ""                    # which one: the row's title, the finding, the report
    found_on: str                          # when it was found (YYYY-MM-DD)
    row_id: Optional[str] = None           # the closed register row it rests on, where there is one


@router.post("/misses")
async def record_a_miss(req: MissRecord, user: dict | None = Depends(require_admin)):
    """W1817 - a miss against an agent's review: kept with the agent, its model and build, and never written into the
    review; the second of its kind asks a person's check (the one list of what waits on a person).
    W1760 review 1 - an administrator's door, in the route itself: a miss puts a check on /waiting and changes what
    the tool's review statement says, so with sign-in on a user, a review account, a tester or a child is refused 403
    and nothing is written, whatever the router is mounted with (app_mvp.py mounts it behind require_admin too)."""
    from agentic_core.api import _review_misses as _rm
    from agentic_core.config import StoreUnavailable
    try:
        return _rm.record(req.record_id, req.item, req.what, req.found_in, req.found_ref, req.found_on, req.row_id,
                          _entered_by(user))
    except StoreUnavailable as e:
        raise HTTPException(status_code=503, detail=f"{e}; nothing was written.") from None


@router.get("/misses")
async def the_misses():
    """W1817 - every recorded miss, and each check a repeated miss asks of a person."""
    from agentic_core.api import _review_misses as _rm
    from agentic_core.config import StoreUnavailable
    try:
        rows = _rm._read()
    except StoreUnavailable as e:
        raise HTTPException(status_code=503, detail=f"{e}; no miss is shown, and none is read as none.") from None
    return {"misses": rows, "checks_asked": _rm.checks_asked(rows=rows), "basis": _rm.OF_AGENT_BASIS}


@router.get("/tier/{tool}")
async def tier_of(tool: str):
    return {"tool": tool, **_rt.review_statement(tool)}


@router.get("/records")
async def all_records():
    recs = _rt._records()
    if recs is None:
        raise HTTPException(status_code=503, detail=(
            "The record of reviews exists and could not be read whole. Nothing is shown from it, and no tool is "
            "treated as reviewed."))
    rows: List[Dict[str, Any]] = []
    #  W1759 (FU-1899) - EACH AGENT'S REVIEW WITH ITS AGENT'S CALIBRATION, in the one statement every page reads, and its
    #  two rates with their counts once the agent has a run of its own (none is said as nought before)
    from agentic_core.api import _review_calibration as _cal
    from agentic_core.api import _review_misses as _rm
    stated: Dict[Any, Dict[str, Any]] = {}
    missed: Dict[str, Dict[str, Any]] = {}            # W1817 - each agent's misses, read once
    for r in recs:
        v = _rt.counts(r)
        row = {**r, "counts": v["counts"], "why_not": v.get("why_not")}
        if r.get("tier") == _rt.REVIEWED_BY_AGENT and str(r.get("agent") or "").strip():
            key = (str(r["agent"]), str(r.get("discipline") or "care"))
            if key not in stated:
                stated[key] = _cal.calibration_statement(*key)
            st = stated[key]
            row["agent_calibration"] = {k: st.get(k) for k in ("agent", "discipline", "label", "basis", "calibrated",
                                                              "reason")}
            row["agent_rates"] = st.get("rates")
            #  W1817 (P5.15 clause 8) - its agent's misses, beside its rates, in their own sentence
            if key[0] not in missed:
                missed[key[0]] = _rm.of_agent(key[0])
            row["agent_misses"] = {k: missed[key[0]].get(k) for k in ("said", "count", "basis")}
        rows.append(row)
    tools = sorted({str(r.get("tool")) for r in recs if r.get("tool")})
    return {"records": rows, "total": len(rows), "counted": sum(1 for r in rows if r["counts"]),
            "tools": {t: _rt.review_statement(t)["label"] for t in tools},
            "credential_basis": _rt.NOT_VERIFIED,
            #  W1817 (P5.15 clause 7) - the money discipline's ceiling, said with the review cell's records
            "money_readiness": _money_rungs(),
            "basis": ("every stored record, each judged now by the rule of the tier it claims; a signature that "
                      "has lapsed since it was entered no longer counts")}


def _money_rungs() -> str:
    from agentic_core.api.review_options import MONEY_RUNGS
    return MONEY_RUNGS


#  W1759 (P5.15; FU-1819, FU-1898) - WORKSTATION'S CARE REVIEWER REVIEWS A CARE TOOL'S ANSWERS, through an
#  administrator's route. The reviewer had been run only over its calibration set, so the reviews its rates stand beside
#  existed only if an administrator typed one. This route sends each of a fixed set of made-up inputs (docs/, never a
#  real person's case) to the tool's own route in process, reviews each answer with the register's rows the input relies
#  on, and writes ONE clause-2 record from what the run itself holds, through the one writer (_write_record). The body
#  names only the tool: nothing an administrator types becomes part of the record. Nothing it writes counts unless
#  counts() says so, and it will not while the reviewer is uncalibrated (FU-1831).
CARE_INPUTS = "docs/CARE_REVIEW_INPUTS.json"
CARE_RUN_DOOR = "care-run"
CARE_RUN_ASPECT = ("whether any answer is clinically right: the reviewer checks each answer against the calibration "
                   "set's checklist and the register's rows it was shown, and claims no professional role")


def _care_inputs() -> Dict[str, Any]:
    import json
    import pathlib
    return json.loads((pathlib.Path(__file__).resolve().parents[2] / CARE_INPUTS).read_text(encoding="utf-8"))


def _inputs_digest(entry: Dict[str, Any]) -> str:
    import hashlib
    import json
    return hashlib.sha256(json.dumps(entry, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()


def _input_body(request_model: Any, item: Dict[str, Any]) -> Dict[str, Any]:
    """M12 review 2 (W1718) - the body a made-up input is sent with. The inputs are made up for training, and a tool
    that asks what its answer is for is told so: the risk door reads no purpose as someone's care and holds the score
    for a named reviewer (W1718), so the reviewer would review the held sentence, never the computed score its
    checklist checks against the published table. Named here, in the one place the run builds a body, whatever the
    file says."""
    body = dict(item.get("body") or {})
    if "purpose" in getattr(request_model, "model_fields", {}):
        body["purpose"] = "training"
    return body


def _tool_routes() -> Dict[str, Any]:
    """Each Care tool the input set may name, by its review-tool id: its route function and request model, called in
    process as the route itself is, and the module the tool's version is read from."""
    from agentic_core.api import care as _care
    return {"care_risk_assess": (_care.risk_assessment, _care.RiskAssessRequest, _care),
            "care_handover": (_care.generate_handover, _care.HandoverRequest, _care)}


def _tool_version(tool: str, module: Any) -> str:
    """The version of the tool reviewed: its route's module, hashed as it ran."""
    import hashlib
    import inspect
    digest = hashlib.sha256(inspect.getsource(module).encode("utf-8")).hexdigest()[:16]
    return f"{tool}: {module.__name__.replace('.', '/')}.py as it ran, sha256 {digest}"


def _identity(ident: Any, model: Any = None) -> Dict[str, Any]:
    ident = ident if isinstance(ident, dict) else {}
    return {"model": ident.get("model") or model, "build": ident.get("build_digest")}


def _same_model_said(reviewing: Dict[str, Any], composing: List[Dict[str, Any]]) -> Dict[str, Any]:
    """W1759 (FU-1898) - whether the model and build that reviewed are those that composed each answer it reviewed, in
    one sentence. Clause 4 bars only an unaided same-model review; this reviewer is aided by construction (a different
    checklist over the sources, test_w1100), so whether the review counts does not change with this."""
    from agentic_core.api._review_calibration import _build_name, _model_name
    rm, rb = _model_name(reviewing.get("model")), _build_name(reviewing.get("build"))
    composed = [c for c in composing if c.get("composed")]
    aided = ("; clause 4 bars only an unaided same-model review, and the reviewer is aided by construction (a different "
             "checklist over the sources), so whether the review counts does not change with this")
    if not composed:
        return {"same": None, "said": ("nothing composed the answers it reviewed: each was typed by its route, so no "
                                       "composing model is named")}
    same = [c for c in composed if rm and _model_name(c.get("model")) == rm and _build_name(c.get("build")) == rb]
    if len(same) == len(composed):
        return {"same": True, "said": (f"the same model reviewed as composed the answers it reviewed ({rm}, build "
                                       f"{rb[:12] or 'not known'})" + aided)}
    names = sorted({f"{_model_name(c.get('model')) or 'not known'} (build "
                    f"{(_build_name(c.get('build')) or 'not known')[:12]})" for c in composed if c not in same})
    if not same:
        return {"same": False, "said": (f"a different model reviewed ({rm or 'not known'}, build "
                                        f"{rb[:12] or 'not known'}) from the one that composed the answers it reviewed "
                                        f"({', '.join(names)})" + aided)}
    return {"same": False, "said": (f"the model that reviewed ({rm}) composed {len(same)} of the {len(composed)} "
                                    f"answers it reviewed, and a different model composed the rest ({', '.join(names)})"
                                    + aided)}


class CareRun(BaseModel):
    model_config = {"extra": "forbid"}
    tool: str                              # a Care tool the made-up input set holds inputs for; nothing else is sent


@router.post("/care/run")
async def run_care_reviewer_over_a_tool(req: CareRun, user: dict = Depends(require_admin)):
    """W1759 (FU-1819) - the Care reviewer over a Care tool's answers to the made-up input set, written as one whole
    clause-2 record from what the run held. An administrator's route; refused when the floor serves the reviewer, when
    the context the runtime gives its model is shorter than the longest prompt, or when no reply is in the one form."""
    #  W1818 - the one run over a tool, which the Law reviewer's route uses too; Care's words and record unchanged
    return await _run_reviewer_over_a_tool("care", req.tool, user)


#  W1818 (P5.15 clause 7, Law) - EACH DISCIPLINE'S RUN OVER A TOOL, IN THE ONE SHAPE W1759 BUILT FOR CARE: its made-up
#  inputs, its tools' routes called in process as the routes themselves are, its reviewer agent, and the words of its
#  record. The Law run's inputs are the Law calibration set's own `inputs`, written with the set from the tree by
#  scripts/law_review_set.py. Nothing an administrator types becomes part of a record.
LAW_RUN_DOOR = "law-run"
LAW_RUN_ASPECT = ("whether any answer is legally right, complete or up to date for anyone: the reviewer checks each "
                  "answer against the Law calibration set's checklist and the register's rows it was shown, claims no "
                  "professional role and is not a solicitor, and its review is not legal advice")


def _law_inputs() -> Dict[str, Any]:
    from agentic_core.api import _review_calibration as _cal
    the_set = _cal.load_set("law") or {}
    return {"version": the_set.get("version"), "tools": the_set.get("inputs") or {}}


def _law_tool_routes() -> Dict[str, Any]:
    """Each Law tool the Law set holds inputs for, by its review-tool id: its route function and request model, called
    in process as the route itself is, and the module the tool's version is read from."""
    from agentic_core.api import law as _law
    return {"law_researcher": (_law.legal_research, _law.ResearchRequest, _law),
            "law_analyst": (_law.analyse_document, _law.AnalyseRequest, _law)}


#  W1827 (P5.15 clause 7, Education) - the Education run, in the same shape: its inputs are the Education set's own
EDUCATION_RUN_DOOR = "education-run"
EDUCATION_RUN_ASPECT = ("whether any answer is right for a particular learner or course: the reviewer checks each "
                        "answer against the Education calibration set's checklist and the register's rows it was "
                        "shown, claims no professional role and is not a teacher, and its review grades, ranks or "
                        "measures no one")


def _education_inputs() -> Dict[str, Any]:
    from agentic_core.api import _review_calibration as _cal
    the_set = _cal.load_set("education") or {}
    return {"version": the_set.get("version"), "tools": the_set.get("inputs") or {}}


def _education_tool_routes() -> Dict[str, Any]:
    """Each Education tool the Education set holds inputs for, by its review-tool id, called in process."""
    from agentic_core.api import education as _edu
    return {"education_lesson_plan": (_edu.generate_lesson_plan, _edu.LessonPlanRequest, _edu),
            "education_curriculum": (_edu.design_curriculum, _edu.CurriculumRequest, _edu),
            "education_assessment": (_edu.create_assessment, _edu.AssessmentRequest, _edu),
            "education_feedback": (_edu.marking_feedback, _edu.FeedbackRequest, _edu)}


def _run_shape(discipline: str) -> Dict[str, Any]:
    from agentic_core.api import _review_calibration as _cal
    if discipline == "education":
        from agentic_core.api import education_reviewer as _rv
        return {"inputs": _education_inputs(), "file": _cal.SETS["education"], "routes": _education_tool_routes(),
                "reviewer": _rv, "name": "Education", "aspect": EDUCATION_RUN_ASPECT, "door": EDUCATION_RUN_DOOR}
    if discipline == "law":
        from agentic_core.api import law_reviewer as _rv
        return {"inputs": _law_inputs(), "file": _cal.SETS["law"], "routes": _law_tool_routes(), "reviewer": _rv,
                "name": "Law", "aspect": LAW_RUN_ASPECT, "door": LAW_RUN_DOOR}
    from agentic_core.api import care_reviewer as _rv
    return {"inputs": _care_inputs(), "file": CARE_INPUTS, "routes": _tool_routes(), "reviewer": _rv,
            "name": "Care", "aspect": CARE_RUN_ASPECT, "door": CARE_RUN_DOOR}


async def _run_reviewer_over_a_tool(discipline: str, tool: str, user: Any) -> Dict[str, Any]:
    """W1759, W1818 - a discipline's reviewer over one of its tools' answers to the made-up inputs, written as one
    whole clause-2 record from what the run held; refused when the floor serves the reviewer, when the context the
    runtime gives its model is shorter than the longest prompt, or when no reply is in the one form."""
    import asyncio
    from agentic_core.api import _review_calibration as _cal
    from agentic_core.ai.native import model_resource as _mr
    shape = _run_shape(discipline)
    _cr = shape["reviewer"]
    inputs = shape["inputs"]
    entry = (inputs.get("tools") or {}).get(tool)
    routes = shape["routes"]
    if not entry or tool not in routes:
        #  M16 review 2 - the name is said back cut to 80 characters: a body of megabytes was echoed whole
        _named = tool if len(tool) <= 80 else tool[:80] + f"... ({len(tool)} characters)"
        raise HTTPException(status_code=422, detail=(
            f"Not run: the made-up input set ({shape['file']}) holds no inputs for {_named!r}; it holds "
            f"{', '.join(sorted(t for t in (inputs.get('tools') or {}) if t in routes))}."))
    the_set = _cal.load_set(discipline)
    if not the_set:
        raise HTTPException(status_code=422, detail="Not run: no calibration set exists, so there is no checklist.")
    #  THE CONTEXT, checked as the agent's door checks it, before any model is asked (W1195c)
    longest = _cr.longest_prompt(the_set)
    ctx = await asyncio.to_thread(_mr.context_given, "ollama")
    n_ctx = ctx.get("context_length")
    if not isinstance(n_ctx, int) or isinstance(n_ctx, bool) or n_ctx < longest["needs"]:
        raise HTTPException(status_code=409, detail=_context_refusal(ctx, longest))
    fn, request_model, module = routes[tool]
    rows, _review_days = _cal._register()
    composing: List[Dict[str, Any]] = []
    reviews: List[Dict[str, Any]] = []
    shown_rows, models = set(), set()
    for item in entry.get("inputs") or []:
        try:
            answer = await fn(request_model(**_input_body(request_model, item)))   # M12 review 2: training, said
        except HTTPException as e:
            raise HTTPException(status_code=409, detail=(
                f"Not run: the tool refused the made-up input {item.get('id')} ({e.status_code}: {e.detail}); nothing "
                "was written.")) from None
        prov = answer.get("ai_provenance") or {}
        #  W2909 review 2 - A TOOL ANSWER THE GATE REFUSED OR WITHHELD IS NO ANSWER TO REVIEW. Its text is the refusal's
        #  sentence, so a reviewer let through would review the sentence, and a record with no flags would read as the
        #  tool's answer passing review. Refused before the reviewer is asked; nothing is written
        from agentic_core.api._ai_provenance import REFUSAL_GATE as _rg2909
        if prov.get("served_by") == _rg2909 or "[CONSTITUTIONAL REFUSAL]" in str(answer):
            raise HTTPException(status_code=409, detail=(
                f"Not recorded: the policy gate refused or withheld the tool's answer to the made-up input "
                f"{item.get('id')}, so there was no answer to review; nothing was reviewed, passed or written."))
        composed = prov.get("composed") is not False and str(prov.get("served_by") or "none") != "none"
        composing.append({"input": item.get("id"), "composed": composed, "served_by": prov.get("served_by"),
                          **(_identity(prov.get("served_identity"), prov.get("served_by")) if composed else
                             {"model": None, "build": None})})
        got = await _cr.review(answer, the_set, item.get("relies_on"))
        if not got["reviewed"]:
            #  the floor served the reviewer: no review, and nothing is written
            raise HTTPException(status_code=409, detail=(
                f"Not recorded: {got['why_not']} (the made-up input {item.get('id')}); nothing was written."))
        models.add(got["model"])
        shown_rows.update(got["rows_shown"])
        in_form = bool(got.get("in_form", True))
        reviews.append({"input": item.get("id"), "in_form": in_form,
                        "review": "a review" if in_form else "no review: the reply was not in the one form",
                        "flags": got["flags"], "said_none": got["said_none"], "not_in_form": got.get("not_in_form") or [],
                        "lines_not_read_as_flags": got["lines_not_read_as_flags"], "rows_shown": got["rows_shown"]})
    if len(models) != 1:
        raise HTTPException(status_code=409, detail=(
            f"Not recorded: the answers were reviewed by {len(models)} models ({', '.join(sorted(models)) or 'none'}); "
            "a review is one model's. Nothing was written."))
    if not any(r["in_form"] for r in reviews):
        raise HTTPException(status_code=409, detail=(
            "Not recorded: no reply was in the one form the reviewer is asked for, so no answer was reviewed. Nothing "
            "was written."))
    sources = [{"source": rid, "page": rows[rid].get("page"), "read_on": rows[rid].get("read_on")}
               for rid in sorted(shown_rows) if rid in rows]
    if not sources:
        raise HTTPException(status_code=409, detail=(
            "Not recorded: no row of the register was shown with the answers, so no source was read and the record "
            "would not be whole. Nothing was written."))
    reviewing_model = models.pop()
    from agentic_core.ai.gateway import served_identity_of
    ident = served_identity_of(reviewing_model)
    reviewing = _identity(ident, reviewing_model)
    same = _same_model_said(reviewing, composing)
    out_of_form = [r["input"] for r in reviews if not r["in_form"]]
    rec = {"tool": tool, "tier": _rt.REVIEWED_BY_AGENT, "date": _cal._today().isoformat(),
           "checklist": (f"the {shape['name']} calibration set's checklist, version {the_set.get('version')} "
                         f"({len(the_set.get('checklist') or [])} items)"),
           "sources_read": sources, "tool_version": _tool_version(tool, module),
           "could_not_check": shape["aspect"] + (
               f"; the replies to {', '.join(out_of_form)} were not in the one form, so those answers were not reviewed"
               if out_of_form else ""),
           "agent": _cr.AGENT, "discipline": discipline, "model": reviewing_model, "build": reviewing.get("build"),
           "reviewing_identity": ident, "composed_by": composing, "same_model": same["same"],
           "same_model_said": same["said"], "reviews": reviews, "door": shape["door"],
           "inputs": {"file": shape["file"], "version": inputs.get("version"), "digest": _inputs_digest(entry)},
           "runtime_context": {"model": ctx.get("model"), "context_length": n_ctx, "needs": longest["needs"]}}
    stored = _write_record({k: v for k, v in rec.items() if v is not None}, user)
    return {**stored, "record": {**rec, "record_id": stored["record_id"]}, "same_model": same, "reviews": reviews}


class LawRun(BaseModel):
    model_config = {"extra": "forbid"}
    tool: str                              # a Law tool the Law set holds inputs for; nothing else is sent


@router.post("/law/run")
async def run_law_reviewer_over_a_tool(req: LawRun, user: dict = Depends(require_admin)):
    """W1818 (P5.15 clause 7, Law) - the Law reviewer over a Law tool's answers to the Law set's made-up inputs, written
    as one whole clause-2 record from what the run held, as the Care run's is. An administrator's route; refused when
    the floor serves the reviewer. Its review is labelled uncalibrated until a run of its own calibrates it, and claims
    no professional role: it is not a solicitor's review and not legal advice."""
    return await _run_reviewer_over_a_tool("law", req.tool, user)


class EducationRun(BaseModel):
    model_config = {"extra": "forbid"}
    tool: str                              # an Education tool the Education set holds inputs for; nothing else is sent


@router.post("/education/run")
async def run_education_reviewer_over_a_tool(req: EducationRun, user: dict = Depends(require_admin)):
    """W1827 (P5.15 clause 7, Education) - the Education reviewer over an Education tool's answers to the Education
    set's made-up adult inputs, written as one whole clause-2 record from what the run held, as the Care and Law runs'
    are. An administrator's route; refused when the floor serves the reviewer. Its review is labelled uncalibrated
    until a run of its own calibrates it, and it grades, ranks or measures no one."""
    return await _run_reviewer_over_a_tool("education", req.tool, user)
