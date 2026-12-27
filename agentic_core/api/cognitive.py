"""
IDBO Cognitive Engines + MJM — HTTP Surface

W489 (sweep S2.0, C3) — SIX ENGINES EXIST AND RUN; THREE ARE DECLARED AND DO NOT.
This surface claimed nine cognitive engines, offered a nine-engine cascade, listed nine in its
registry and reported `engines_run: 9`. Six engine modules exist (aqal, hoshiyari, iman, inkashaf,
samajh, soch); the three "meta" engines (niyyah, tafakkur, tawazun) have no module at all — the
meta/ package is empty. The three meta engines are PLANNED work carried by the delivery plan under P3.13 — the claim was not
that they are unwanted, but that a plan is not a measurement: the cascade runs the six, MJM re-runs
the SAME six, so nine was never a count of anything that happened. The six themselves return fixed markers rather than
computing (see cascade_v16), which this surface now states rather than implying analysis.

Exposes the deep intelligence layer to the API:

  POST /api/v1/cognitive/cascade    — run the six-engine cascade on a problem
  POST /api/v1/cognitive/mjm        — run MJM Mushahida-Jaiza-Muaina lifecycle
  POST /api/v1/cognitive/engine     — run a single named engine
  GET  /api/v1/cognitive/engines    — list all available engines

The cascade and MJM are reached by the VSB spawn path. They are NOT a precondition of every AI
call: the four intelligence pipelines and the CEO surfaces call the gateway directly.
"""
from __future__ import annotations

import time
from typing import Any, Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from agentic_core.cognitive.cascade_v16 import UltimateCognitiveCascade
from agentic_core.mjm.mjm import MJMOrchestratorV4, ConsultationRequest
from agentic_core.api._ai_provenance import (reply_evidence as _reply_evidence)   # W727

router = APIRouter(prefix="/api/v1/cognitive", tags=["cognitive-engines"])

# Singletons — instantiated once, reused across requests
_cascade = UltimateCognitiveCascade()
_mjm = MJMOrchestratorV4()

_ENGINE_REGISTRY = {
    "aqal":      {"name": "Aqal", "function": "Rational analysis and structured reasoning", "layer": "foundational"},
    "hoshiyari": {"name": "Hoshiyari", "function": "Situational awareness and context sensing", "layer": "foundational"},
    "iman":      {"name": "Iman", "function": "Values alignment and ethical grounding", "layer": "foundational"},
    "inkashaf":  {"name": "Inkashaf", "function": "Discovery, pattern recognition, insight generation", "layer": "foundational"},
    "samajh":    {"name": "Samajh", "function": "Deep comprehension and sense-making", "layer": "foundational"},
    "soch":      {"name": "Soch", "function": "Reflective thinking and deliberation", "layer": "foundational"},
    # W524 (P3.13) — BUILT AND COMPUTING. agentic_core/cognitive/meta/ now holds all three modules, each
    # computing its named quantity or refusing with a stated basis. They remain OUT of the cascade because
    # they are regulative rather than analytic: the clearance chain consumes them (P3.14). So `engines_run`
    # on /cascade stays SIX after this change, and that is not a stale number - bumping it to nine would
    # report engines that did not run. The original W489 note is kept below because the reasoning it records
    # about counting is still what protects that number. They are REAL PLANNED WORK, not
    # an abandoned claim: the delivery plan builds them under P3.13 ("The three meta-regulative
    # engines — Tawazun, Niyyah, Tafakkur — refusal by default"). P3.12 is the neighbouring item and
    # is NOT where they are built: it carries the CONTRACT that must accept their names (FU-224) and
    # the six foundational engines. They stay listed for that reason,
    # marked as planned, and are never counted among the engines that ran.
    "niyyah":    {"name": "Niyyah", "function": "Intention alignment and purpose scoring", "layer": "meta",
                  "implemented": True, "status": "built-computes",
                  "note": "built by P3.13: computes its named quantity or refuses with a basis. NOT in the cascade - regulative, consumed by the clearance chain"},
    "tafakkur":  {"name": "Tafakkur", "function": "Deep contemplation over complex problems", "layer": "meta",
                  "implemented": True, "status": "built-computes",
                  "note": "built by P3.13: computes its named quantity or refuses with a basis. NOT in the cascade - regulative, consumed by the clearance chain"},
    # ── W528 (P3.16) — the AUXILIARY tier. Added here so this page lists the engines that exist: the
    #    registry registers twelve, and a page still listing nine would make the route truthfully report a
    #    disagreement with itself. Not in the cascade, so `engines_run` stays six.
    "tahqeeq":   {"name": "Tahqeeq", "function": "Output verification against supplied hard constraints",
                  "layer": "auxiliary", "status": "built-computes",
                  "note": "built by P3.16: gate 5 of the clearance chain. Verifies the constraints it is "
                          "given, or refuses - NOT in the cascade"},
    "mushawara": {"name": "Mushawara", "function": "Deliberative consensus counted across distinct engines",
                  "layer": "auxiliary", "status": "built-computes",
                  "note": "built by P3.16: gate 1 of the clearance chain. Abstentions are counted and are "
                          "never treated as agreement. NOT Mushahida, which is MJM's observation stage"},
    "mudrik":    {"name": "Mudrik", "function": "Bridge to the transformation surface (Change Control)",
                  "layer": "auxiliary", "status": "built-computes",
                  "note": "built by P3.16: shapes a handover from a CLEARED emission and refuses an "
                          "uncleared one. It shapes; it does not submit"},
    "tawazun":   {"name": "Tawazun", "function": "Balance and trade-off resolution", "layer": "meta",
                  "implemented": True, "status": "built-computes",
                  "note": "built by P3.13: computes its named quantity or refuses with a basis. NOT in the cascade - regulative, consumed by the clearance chain"},
}
for _e in _ENGINE_REGISTRY.values():
    _e.setdefault("implemented", True)
    _e.setdefault("status", "built")
    #  W667 (ledger v16 R4.2) - every row was stamped computes False, including the rows whose own status
    #  says they compute. The flag is read from the status the row declares.
    _e.setdefault("computes", _e.get("status") == "built-computes")
_IMPLEMENTED = [e for e, i in _ENGINE_REGISTRY.items() if i["implemented"]]


@router.get("/engines")
async def list_engines():
    # W520 — THIS PAGE'S OWN LIST IS NOT EVIDENCE ABOUT THE ENGINES. `_ENGINE_REGISTRY` above is a table kept
    # by hand; the object a consumer actually resolves an engine through is CognitiveEngineRegistry. That is
    # not a hypothetical divergence: FU-221 was exactly this gap, with the registry holding ZERO engines while
    # this route reported six, for as long as nobody compared them. So the counts below are COMPUTED from the
    # table rather than written as literals, the registry is asked for its own report, and a disagreement
    # between the two is reported rather than resolved silently in favour of whichever is cheaper to read.
    from agentic_core.cognitive.registry import CognitiveEngineRegistry as _Reg

    _layers: dict[str, int] = {}
    _layers_impl: dict[str, int] = {}
    for _eid, _i in _ENGINE_REGISTRY.items():
        _layers[_i["layer"]] = _layers.get(_i["layer"], 0) + 1
        if _i["implemented"]:
            _layers_impl[_i["layer"]] = _layers_impl.get(_i["layer"], 0) + 1

    _rep = _Reg.report()
    _registered = _rep.get("registered") or []
    _disagree = sorted(set(_IMPLEMENTED) ^ set(_registered))

    return {
        "engines": [
            {**info, "engine_id": eid}
            for eid, info in _ENGINE_REGISTRY.items()
        ],
        "total": len(_ENGINE_REGISTRY),
        "implemented_total": len(_IMPLEMENTED),
        # W528 — the auxiliary tier is listed now, so the layer counts name three tiers
        "layers": {k: _layers.get(k, 0) for k in ("foundational", "meta", "auxiliary")},
        "layers_implemented": {k: _layers_impl.get(k, 0)
                               for k in ("foundational", "meta", "auxiliary")},
        "basis": (lambda _c: (
            f"{len(_IMPLEMENTED)} of the {len(_ENGINE_REGISTRY)} engines in this table exist as modules; "
            f"{_c} compute their named quantity or refuse with a stated basis, and the other "
            f"{len(_IMPLEMENTED) - _c} return a fixed marker rather than computing"))(
                sum(1 for _i in _ENGINE_REGISTRY.values() if _i.get("implemented") and _i.get("computes"))),
        # The registry's own answer, so this route stops being the only witness to its own claim.
        "registry": {
            "registered": _registered,
            "registered_count": len(_registered),
            "engine_type_declares": _rep.get("engine_type_declares"),
            "declared_but_absent": _rep.get("declared_but_absent") or [],
            "declared_but_absent_basis": _rep.get("declared_but_absent_basis") or {},
            "unavailable": _rep.get("unavailable") or {},
            "bootstrap_failed": _rep.get("bootstrap_failed"),
            "basis": _rep.get("basis"),
            # W523 (Owner ruling 2026-09-30) — the denominator is 23 in five tiers. This page's own table
            # lists NINE because it was written against the twelve-engine architecture's first two tiers,
            # so `total: 9` below is this table's size and NOT a claim about how many engines exist. The
            # two are different questions and the page now answers both rather than letting one stand in
            # for the other.
            "by_tier": _rep.get("by_tier") or {},
            "tiers_declared": _rep.get("tiers_declared") or [],
            "what_the_denominator_means": _rep.get("what_the_denominator_means"),
            "why_this_pages_total_is_smaller": (
                "`total` is the size of this page's hand-kept table (the foundational and meta tiers). "
                "`registry.engine_type_declares` is what the architecture declares across all five tiers. "
                "A reader comparing them is comparing a table to an architecture, not finding a defect"),
            "what_registration_does_not_mean": _rep.get("what_registration_does_not_mean"),
            "this_pages_list_agrees": not _disagree,
            "disagreement": _disagree,
            "disagreement_basis": (
                "this page's hand-kept table and the registry name different engines: "
                f"{_disagree}. Trust NEITHER count until they are reconciled — a consumer resolves engines "
                "through the registry, so the registry is what a caller will actually get"
                if _disagree else
                "this page's hand-kept table and the registry name the same engines"),
        },
    }


class CascadeRequest(BaseModel):
    problem: str
    domain: str = "general"
    context: str = ""
    include_mjm: bool = True
    #  W1925 (G55) - a stage-2 model of the plan's stated assumptions, worked out before any commitment
    model: Optional[dict] = None


@router.post("/cascade")
async def run_cascade(req: CascadeRequest):
    """
    Run the six-engine cognitive cascade on a problem statement (the three meta engines are planned
    under P3.13 and cannot run; each of the six returns a fixed marker rather than computing).
    Optionally follows with MJM lifecycle for meta-judgement.
    Returns structured analysis from each engine stage.
    """
    from agentic_core import help_first as _hf3610      # G190 (FU-3610) - help in place of a reading of such words
    _hf3610.refuse(("the problem", req.problem))
    problem_input = {
        "problem": req.problem,
        "domain": req.domain,
        "context": req.context,
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }

    started = time.monotonic()

    try:
        cascade_result = await _cascade.execute_cascade(problem_input)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Cascade failed: {e}")

    mjm_result = None
    if req.include_mjm:
        try:
            mjm_result = await _mjm.run_lifecycle(cascade_result)
        except Exception as e:
            mjm_result = {"error": str(e), "status": "mjm_failed_cascade_ok"}

    elapsed = round(time.monotonic() - started, 3)

    return {
        "problem": req.problem,
        "domain": req.domain,
        "cascade": cascade_result,
        "mjm": mjm_result,
        # W531 (FU-322) — COUNTED from the cascade's own record of which engines completed, not written as
        # a literal. W489 was right that MJM adds no engines (mjm.jaiza re-runs the SAME cascade), and that
        # reasoning is what protects the number; but the number itself was a 6 that would not have moved if
        # four engines had run.
        "engines_run": len((cascade_result or {}).get("engines_ran") or []),
        "engines_ran": (cascade_result or {}).get("engines_ran") or [],
        "engines_run_is_counted": True,
        "engines_run_basis": (
            "counted from the engines the cascade recorded as completed"
            + (" — MJM re-ran the same cascade, it does not add engines" if req.include_mjm else "")
            + ("; the cascade reported no engine list, so this count is 0 and means NOT RECORDED rather "
               "than none ran" if not ((cascade_result or {}).get("engines_ran")) else "")),
        "engines_compute": False,
        #  W1925 (G55; P6.14 clause 1) - the cascade's "model before commit": modelled figures, labelled, nothing committed
        "model_before_commit": (await _cascade.model_before_commit(req.model)) if req.model is not None else None,
        "elapsed_seconds": elapsed,
        "status": "complete",
    }


class MJMRequest(BaseModel):
    query: str
    context: dict = {}


@router.post("/mjm")
async def run_mjm(req: MJMRequest):
    """
    Run MJM (Mushahida-Jaiza-Muaina) lifecycle:
    Observe → Analyse → Act. Returns the lifecycle's answer with what it did and did not assess.

    P3.30 (ledger v16 R4.14) - this route answered 500 on EVERY call. The consultation contract requires an
    `engine` and the request was built without one, OUTSIDE the try, so the contract's own refusal was raised
    where nothing could turn it into an answer. The engine is named here ('mjm': a lifecycle, which the
    contract accepts by that name) and the request is built inside the try. No compliance score is returned:
    the lifecycle computes none (P3.12), and the response says so beside the confidence it does not have.
    """
    from agentic_core import help_first as _hf3610      # G190 (FU-3610) - help in place of a reading of such words
    _hf3610.refuse(("the query", req.query))
    try:
        consultation = ConsultationRequest(engine="mjm", query=req.query, context=req.context)
        response = await _mjm.consult(consultation)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"MJM consultation failed: {type(e).__name__}: {e}")

    return {**_reply_evidence(response.served_by), 
        "query": req.query,
        "engine": response.engine,
        "answer": response.answer,
        "confidence": response.confidence,
        #  P3.30 (R4.14) - carried from the lifecycle's own response, never retyped here: why there is no
        #  confidence, what served the answer, and what the constitutional screen did (None = not assessed)
        "confidence_basis": response.confidence_basis,
        "served_by": response.served_by,
        "is_external": response.is_external,
        "constitutional_validation": {
            "passed": response.constitutional_validation.passed,
            "basis": response.constitutional_validation.basis,
        },
        "reasoning_trace": response.reasoning_trace,
        "status": "complete",
    }


class SingleEngineRequest(BaseModel):
    engine_id: str
    input: Any
    domain: str = "general"
    # W524 (P3.13) — ADDED, not repurposed. The meta engines take named inputs (objectives and candidates,
    # signatures and a quorum, a baseline and a current state) and `input` already means six different
    # things to the six cascade engines' six method signatures. A new need gets a new field.
    context: dict = {}


@router.post("/engine")
async def run_single_engine(req: SingleEngineRequest):
    """Run a single named cognitive engine on an input."""
    eid = req.engine_id.lower()
    if eid not in _ENGINE_REGISTRY:
        raise HTTPException(
            status_code=400,
            detail=f"Unknown engine '{eid}'. Available: {list(_ENGINE_REGISTRY.keys())}"
        )
    from agentic_core import help_first as _hf3610      # G190 (FU-3610) - help in place of a reading of such words
    _hf3610.refuse(("the input", req.input), ("the context", req.context))

    # W489 — a PLANNED engine is answered as planned, not as a missing thing. It is named in the
    # registry because the design names it and the delivery plan builds it under P3.13; a bare 404
    # ("not in cascade") told the caller nothing about which of those it was.
    if not _ENGINE_REGISTRY[eid].get("implemented", True):
        # W524 — NO LONGER REACHABLE as the table stands: all nine entries are implemented since P3.13
        # built the meta tier. Kept because the table may regain an unbuilt entry (the auxiliary tier is
        # P3.16, the MJM tier and the BME terms are later), and rewritten because it used to say the meta
        # layer was unbuilt — a false message in a dead branch is a trap for whoever makes it live again.
        return {"engine_id": eid, "status": "planned", "ran": False, "result": None, "answer": None,
                "note": ("This engine is declared in the registry table and marked NOT implemented, so "
                         "nothing ran. Nine of the architecture's twenty-three engines are declared here; "
                         "the auxiliary tier is built by P3.16 and the BME terms by P3.17.")}

    engine_obj = getattr(_cascade, eid, None)
    if engine_obj is None:
        # W524 (P3.13) — REGISTERED BUT NOT ON THE CASCADE. The meta engines compute and are registered,
        # and they are deliberately absent from the cascade because they are regulative rather than
        # analytic. Before this branch, marking them implemented made this route answer 404 for a built
        # engine — worse than the planned response it replaced, because planned was at least true.
        try:
            from agentic_core.cognitive.registry import CognitiveEngineRegistry as _Reg
            from agentic_core.cognitive.registry import EngineType as _ET
            _eng = _Reg.get(_ET(eid))
        except Exception as exc:                          # noqa: BLE001 — the reason is returned, not hidden
            raise HTTPException(
                status_code=404,
                detail=(f"Engine '{eid}' is not on the cascade and could not be resolved from the "
                        f"registry: {exc}"))
        from agentic_core.consultation.interface import ConsultationRequest as _CReq
        _res = await _eng.consult(_CReq(engine=eid, query=str(req.input),
                                        domain=req.domain, context=req.context or {}))
        return {**_reply_evidence(_res.served_by), 
            "engine_id": eid,
            "status": "ran",
            "ran": True,
            "answer": _res.answer,
            "result": _res.metadata,
            # the provenance travels, as it does on every other output surface in this repository
            "served_by": _res.served_by,
            "is_external": _res.is_external,
            "confidence": _res.confidence,
            "confidence_basis": _res.confidence_basis,
            "assessable": bool((_res.metadata or {}).get("assessable")),
            "note": ("a registered engine that is not on the cascade ran through the registry and "
                     "computed its named quantity, or refused with a stated basis"),
            "not_on_the_cascade": (
                "this engine is registered and it RAN, but it is not part of /cascade: the meta layer is "
                "regulative and is consumed by the constitutional clearance chain, which is why "
                "`engines_run` on /cascade is six rather than nine"),
        }

    # Map engine → its primary method
    _METHOD_MAP = {
        "aqal":      ("reason", {"goals": req.input}, {}),
        "hoshiyari": ("detect_anomalies", req.input, None),
        "iman":      ("validate_values", req.input, None),
        "inkashaf":  ("unveil_patterns", req.input, None),
        "samajh":    ("comprehend", req.input, None),
        "soch":      ("reflect", str(req.input), None),
    }

    if eid not in _METHOD_MAP:
        # W524 — ALSO NO LONGER REACHABLE: a meta engine is caught one check earlier by the
        # not-on-the-cascade branch, and every cascade engine has a method-map entry. Its old text called
        # the meta layer unbuilt, which P3.13 made false. What its condition would now mean is stated.
        return {"engine_id": eid, "status": "unmapped", "ran": False, "result": None, "answer": None,
                "note": ("This engine is on the cascade but no method is mapped for it here, so nothing "
                         "ran. That is a wiring gap in this route rather than a missing engine.")}

    method_name, arg1, arg2 = _METHOD_MAP[eid]
    method = getattr(engine_obj, method_name)
    try:
        if arg2 is not None:
            result = await method(arg1, arg2)
        else:
            result = await method(arg1)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Engine {eid} failed: {e}")

    return {
        "engine_id": eid,
        "engine_name": _ENGINE_REGISTRY[eid]["name"],
        "input": str(req.input)[:200],
        "result": result,
        "status": "complete",
        # W524 — the four returns of this route disagreed about which keys exist, so a caller reading `ran`
        # got undefined on this path. Every branch now carries ran, result, answer and note.
        "ran": True,
        "answer": None,
        #  W730 - two of the six now return NOT ASSESSED and no figure; the note says which this one did
        "note": (("a cascade engine ran its mapped method. It has no instrument for its quantity, so it returned "
                  "NOT ASSESSED and no figure rather than a fixed one")
                 if isinstance(result, dict) and result.get("status") == "NOT_ASSESSED" else
                 ("a cascade engine ran its mapped method. It returns a fixed marker rather than computing "
                  "(P3.12): the six foundational engines have no path to a model (FU-275)")),
    }
