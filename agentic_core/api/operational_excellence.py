"""
Operational Excellence — the learning loop over Workstation's OWN resources.

Records the real OUTCOME of every meaningful run (native swarm cascades, deliverable
production/regeneration, transformation orchestrations) — which OWNED resource served it,
how long it took, and whether it succeeded — then aggregates those outcomes into honest
per-resource RANKINGS (success rate, speed, in-house rate, recency). This is the feedback
substrate the platform learns from: resources that perform are surfaced and can be preferred.

Honest by construction: only real, recorded runs are aggregated — nothing is fabricated, and
an empty store reports zero (never invented numbers).

  POST /api/v1/operations/record      — record an outcome by hand: with sign-in on, an administrator's (W1707);
                                         the run paths record theirs in process, through record_outcome
  GET  /api/v1/operations/outcomes     — recent outcomes (?resource= / ?vsb_id= / ?kind=)
  GET  /api/v1/operations/rankings     — per-resource aggregates, ranked
  GET  /api/v1/operations/summary      — platform-wide operational summary
"""
from __future__ import annotations

import contextvars
import functools
import inspect
import json
import time
import uuid
from pathlib import Path
from agentic_core.config import atomic_write_json, data_path
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException
from agentic_core.auth.core import get_current_user   # W1075
from agentic_core.auth.core import require_admin      # W1681 (FU-1904) - the health baseline is an administrator's
from pydantic import BaseModel

router = APIRouter(prefix="/api/v1/operations", tags=["operational-excellence"])

_STORE = data_path("operations_outcomes.json")
_CAP = 2000

#  W847 (FU-1121) - ONLY THE OUTERMOST RUN OF A NEST SPENDS. Runs nest (an AI call around the orchestrator's
#  model_attempt for the same call; a deliverable around an AI call; a composition, swarm, cascade tier, board or
#  transformation run around model attempts), and each fed spend(), so the platform total counted the same seconds
#  more than once whenever a real model served. A span marks a nest; see record_outcome for what each run does.
_RUN_SPAN: "contextvars.ContextVar[Optional[Dict[str, Any]]]" = contextvars.ContextVar("w847_run_span", default=None)


def _span_new(kind: str) -> Dict[str, Any]:
    return {"id": f"span-{uuid.uuid4().hex[:8]}", "kind": kind, "parent": _open_span(_RUN_SPAN.get()),
            "recorded": False, "closed": False,
            "held_seconds": 0.0, "held_tokens": None, "held_answers": 0, "owner_id": None, "vsb_id": None,
            "held_usage": []}                    # W1784 - the model attempts inside, for the tally at the outermost


def _open_span(sp: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """The nearest span that is still open. Work started inside a span can outlive it (a task created there runs on):
    a closed span spends nothing more, so what that work does goes to the next open span out, or is spent."""
    while sp is not None and sp.get("closed"):
        sp = sp.get("parent")
    return sp


def _span_hold(sp: Dict[str, Any], seconds: float, tokens: Optional[int], owner_id, vsb_id,
               answers: Optional[int] = None, usage: Optional[List[Dict[str, Any]]] = None) -> None:
    """What an inner run did, held by the span around it rather than spent. `answers` is how many counted model
    answers `tokens` sums (one, unless a span handed up several)."""
    sp["held_seconds"] = round(float(sp.get("held_seconds") or 0.0) + max(0.0, float(seconds or 0.0)), 3)
    if tokens is not None:
        sp["held_tokens"] = int(sp.get("held_tokens") or 0) + int(tokens)
        sp["held_answers"] = int(sp.get("held_answers") or 0) + (int(answers) if answers else 1)
    if owner_id and not sp.get("owner_id"):
        sp["owner_id"], sp["vsb_id"] = owner_id, vsb_id
    if usage:
        sp.setdefault("held_usage", []).extend(usage)       # W1784 - counted once, where the nest spends


def _tally1784(owner_id, vsb_id, usage: Optional[List[Dict[str, Any]]]) -> None:
    """W1784 (P5.2; FU-1975) - THE TALLY, FED HERE AND NOWHERE ELSE: what the model attempts of a run cost, added to its
    entity's month and class (economy/usage.py, under that store's lock), where the work budget is spent, so an
    attempt is counted once. Never raises: accounting is not the work."""
    if not usage:
        return
    try:
        from agentic_core.economy import usage as _usage1784
        _usage1784.add(owner_id, vsb_id, usage)
    except Exception:                                    # noqa: BLE001 - accounting never breaks a run
        pass


def _span_close(sp: Dict[str, Any]) -> None:
    """The run that opened the span recorded nothing (it raised, or records no outcome of its kind): what its inner
    runs held is handed to the span around it, or spent here when there is none - never lost."""
    if sp.get("recorded") or not (sp.get("held_seconds") or sp.get("held_tokens") is not None
                                  or sp.get("held_usage")):
        return
    _up = _open_span(sp.get("parent"))
    if _up is not None:
        _span_hold(_up, sp.get("held_seconds") or 0.0, sp.get("held_tokens"), sp.get("owner_id"), sp.get("vsb_id"),
                   answers=sp.get("held_answers") or None, usage=sp.get("held_usage"))
        return
    _tally1784(sp.get("owner_id"), sp.get("vsb_id"), sp.get("held_usage"))      # W1784
    try:
        from agentic_core.molecular import work_budget as _wb
        _wb.spend(seconds=float(sp.get("held_seconds") or 0.0), tokens=sp.get("held_tokens"),
                  owner_id=sp.get("owner_id"), vsb_id=sp.get("vsb_id"), answers=sp.get("held_answers") or None)
    except Exception:                                    # noqa: BLE001 - accounting is not the work
        pass


class run_span:
    """`with run_span("deliverable"):` around a run that records one outcome of that kind. Never raises into the run
    it marks; set and reset in the same context, so concurrent requests never see each other's span."""

    def __init__(self, kind: str):
        self.kind = kind

    def __enter__(self) -> Dict[str, Any]:
        self.sp = _span_new(self.kind)
        self._tok = _RUN_SPAN.set(self.sp)
        return self.sp

    def __exit__(self, *_exc) -> bool:
        try:
            _RUN_SPAN.reset(self._tok)
        finally:
            self.sp["closed"] = True
            _span_close(self.sp)
        return False


def spans_run(kind: str):
    """The decorator form of run_span, for a route or a helper, async or not."""
    def _deco(fn):
        if inspect.iscoroutinefunction(fn):
            @functools.wraps(fn)
            async def _aw(*a, **k):
                with run_span(kind):
                    return await fn(*a, **k)
            return _aw

        @functools.wraps(fn)
        def _w(*a, **k):
            with run_span(kind):
                return fn(*a, **k)
        return _w
    return _deco


def _load() -> List[Dict[str, Any]]:
    """The record, for READING. W895 - through read_json_strict, the reader the writer uses, so a file the OS will
    not hand over for a moment (a sharing violation on Windows, just after a replace) is retried rather than read
    as no rows. A store that cannot be read whole is still answered as no rows: nothing that lists it goes down."""
    from agentic_core.config import StoreUnavailable, read_json_strict
    try:
        rows = read_json_strict(_STORE, [], expect=list)
    except StoreUnavailable:
        return []
    return rows


def _save(rows: List[Dict[str, Any]]) -> None:
    _STORE.parent.mkdir(parents=True, exist_ok=True)
    #  W1681 (FU-1904, review 1) - the platform's own rows and a caller's are each kept within their own cap
    atomic_write_json(_STORE, _within_caps(rows))


#  W1762 (P3.30) - HOW AN ATTEMPT ENDED when it did not finish: its task was cancelled, or the caller closed the stream
#  it was reading. Such an attempt is recorded and spent as a finished one is, and it is neither a success nor a
#  failure of the model: model_health and last_successful_server leave it out (is_ended)
ENDED = ("cancelled", "closed by the caller")
ENDED_TOKENS = "not counted: the attempt ended before its server reported a count; null, never 0"
#  what the Learning Loop shows, said by the server (the page draws this sentence and types none of its own)
SHOWS = ("The recorded outcomes of the runs on Workstation's own resources (swarm cascades, deliverables, "
         "transformations, compositions), aggregated per resource: what ran, what produced output and, only where a "
         "quality gate assessed it, what passed. A model attempt that was cancelled, or whose stream its caller closed, "
         "is recorded with how it ended and judges no model. A composition run is recorded when it starts: one whose "
         "process ended before it returned is listed below as started and not finished, and has no outcome here. "
         "Empty until runs happen; never fabricated.")


def is_ended(row: Any) -> bool:
    """W1762 - whether a row is an attempt that ended before it finished (ENDED): it scores no model."""
    return isinstance(row, dict) and row.get("ended") in ENDED


def is_caller_reported(row: Any) -> bool:
    """W1681 (FU-1904) - whether a row is a caller's claim: written through POST /operations/record, which stamps it
    reported_by "caller" (W672), and not a run this platform recorded about itself. Such a row is kept and listed as
    caller-reported; it scores no model (model_health) and names no server that served (last_successful_server). A row
    that carries no reported_by was recorded before rows said who reported them, and is read as the platform's, as it
    always was."""
    return isinstance(row, dict) and row.get("reported_by") == "caller"


#  W1681 (FU-1904, review 1) - HOW MANY OF A CALLER'S ROWS THE STORE KEEPS, apart from the platform's own _CAP. One cap
#  over both let a caller push the platform's rows out: with sign-in on, any signed-in person could write rows of any
#  kind through POST /operations/record until the platform's oldest fell out of the store, which cleared a model's
#  scored history with no administrator's baseline, or, cut to just past its older successes, put the promoted local
#  model behind the floor on its own recent failures.
_CALLER_CAP = 500


def _within_caps(rows: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """W1681 (FU-1904, review 1) - the last _CAP rows the platform recorded about its own runs and, apart from them, the
    last _CALLER_CAP rows a caller wrote, in the order they were written. A caller's row only ever pushes out an older
    caller's row, and the platform's only an older one of the platform's, so no number of a caller's rows clears or
    trims what the platform recorded."""
    own = [i for i, r in enumerate(rows) if not is_caller_reported(r)][-_CAP:]
    theirs = [i for i, r in enumerate(rows) if is_caller_reported(r)][-_CALLER_CAP:]
    keep = set(own) | set(theirs)
    return [r for i, r in enumerate(rows) if i in keep]


def _request_id2103():
    """W2103 (P8.4) - this request's id, or None outside a request or on any failure to read it."""
    try:
        from agentic_core.ops.observations import current_request_id
        return current_request_id()
    except Exception:                                    # noqa: BLE001 - recording never fails a run
        return None


def record_outcome(kind: str, resource: str, *, served_by: str = "native",
                   is_external: bool = False, duration_ms: int = 0, success: bool = True,
                   quality_gate: Optional[bool] = None,
                   ref: Optional[str] = None, vsb_id: Optional[str] = None,
                   run_id: Optional[str] = None,
                   served_by_all: Optional[List[str]] = None,
                   reported_by: str = "platform",
                   tokens: Optional[int] = None,
                   owner_id: Optional[str] = None,
                   ended: Optional[str] = None) -> Dict[str, Any]:
    """Append one real run outcome. Reusable in-process (the run paths call this best-effort)
    and via the /record endpoint. Never raises into a caller — recording is non-critical.

    §7 (W495, FU-125, S7.3) — every caller passed `success=bool(output)`, i.e. "the run returned some
    text". The deterministic floor ALWAYS returns text, so the recorded success could not come out
    false: the Learning Loop showed "Success rate 100%" over 119 rows and every ranked resource at an
    emerald 100%, and deliverables whose QMS gate said NOT ASSESSABLE counted as successes. Producing
    output and passing a quality gate are different facts, so both are stored:

      produced          — the run returned something (this is what `success` has always meant here)
      success           — kept AS the call outcome, because it is what every existing reader means by
                          it: model_health() scores a model on it, the orchestrator's
                          _reorder_by_health routes on that score, and /api/v1/native-ai/status
                          reports `mode_measured` from it. Re-pointing this field at a gate verdict
                          (the first attempt at this fix) silently made every model attempt unassessed,
                          so model health became unmeasurable and the status route read "unmeasured".
                          A field's meaning belongs to its readers, not to the newest writer.
      quality_gate      — True / False / None: what a gate said, or that none assessed it
      quality_verdict   — the three-state QUALITY outcome: the gate's verdict, or None for
                          "nothing assessed this run". THIS is what the Learning Loop's success RATE is
                          computed from, because "the run returned text" is not a quality judgement.

    A rate computed over rows whose `quality_verdict` is None is a rate over a population nothing
    measured, so `summary()` and `_rankings()` count assessed rows only and say how many they left out.
    """
    # OWNER RULING 2026-09-30 (18.1) - the work budget is measured in wall-clock seconds actually
    # spent, and this is the ONE place every run path already reports its duration. Feeding it here
    # makes the budget measure real work; without a producer it would be a declared capability nothing
    # reaches. Best-effort: accounting never breaks the work it accounts for.
    #  W742 (S18.1) - ONLY THE PLATFORM'S OWN RUNS ARE SPENT. A duration a caller reports over /record is a claim,
    #  not work this platform did (W672 stamps that row reported_by="caller"), and with the S18.1 gate built a
    #  claim large enough to exhaust the budget would serialise the native workflow tree and the org cascade
    #  once the switch is on.
    _spend = "not spent: a caller's reported duration is a claim, not work this platform did"
    try:
        if reported_by != "caller":
            from agentic_core.molecular import work_budget as _wb
            #  W1784 (P5.2; FU-1975) - a model attempt is also a piece of the month's tally (its served_by, tokens and
            #  instant; a Domain or QEP call none), held and added exactly where its seconds are spent
            try:
                from agentic_core.economy import usage as _usage1784
                _u1784 = _usage1784.piece(kind, resource, served_by, is_external, tokens)
            except Exception:                            # noqa: BLE001 - accounting never breaks a run
                _u1784 = []
            #  W741 (S18.1) - `tokens` is what the serving model reported for THIS run, in the same spend as
            #  its seconds, so a counted run is one call and not two. None means nothing counted.
            #  S18.6 (W743) - and to the entity that ran it, so each entity has its own figure and the carrying
            #  capacity is derived from measured per-entity spend. `owner_id` is FORWARDED, never written to the
            #  outcome row below (that row is read by every reader of the learning loop); a run that names no
            #  owner is booked to the platform total alone, and a caller's /record duration is not spent at all.
            #  W847 (FU-1121) - only the outermost run of a nest spends
            _secs = max(0, int(duration_ms)) / 1000.0
            _sp = _open_span(_RUN_SPAN.get())
            if _sp is not None and _sp["kind"] == kind and not _sp["recorded"]:
                #  the run the span marks: its own duration covers what ran inside it; it brings what they counted
                _sp["recorded"] = True
                _tk = tokens if _sp["held_tokens"] is None else int(tokens or 0) + int(_sp["held_tokens"])
                _an = (1 if tokens is not None else 0) + int(_sp.get("held_answers") or 0)
                _ow, _vs = (owner_id, vsb_id) if owner_id else (_sp["owner_id"], _sp["vsb_id"])
                _up = _open_span(_sp["parent"])
                _uu = list(_sp.get("held_usage") or []) + _u1784                # W1784
                if _up is not None:
                    _span_hold(_up, _secs, _tk, _ow, _vs, answers=_an or None, usage=_uu)
                    _spend = f"held by the {_up['kind']} run around it, which spends the whole"
                else:
                    _wb.spend(seconds=_secs, tokens=_tk, owner_id=_ow, vsb_id=_vs, answers=_an or None)
                    _tally1784(_ow, _vs, _uu)                                     # W1784
                    _spend = "spent: the outermost run of its nest, its own duration covering what ran inside it"
            elif _sp is not None:
                _span_hold(_sp, _secs, tokens, owner_id, vsb_id, usage=_u1784)
                _spend = f"held by the {_sp['kind']} run around it, which spends the whole"
            else:
                _wb.spend(seconds=_secs, tokens=tokens, owner_id=owner_id, vsb_id=vsb_id)
                _tally1784(owner_id, vsb_id, _u1784)                              # W1784
                _spend = "spent: no run around it"
    except Exception:                                    # noqa: BLE001
        pass
    _produced = bool(success)
    _verdict = None if quality_gate is None else bool(quality_gate)
    outcome = {
        "id": f"op-{uuid.uuid4().hex[:8]}",
        "kind": kind,
        "resource": resource,
        "served_by": served_by,
        #  W672 (ledger v16 R4.7) - WHO SAID what served this run: the platform's own run path, or a caller
        #  over the public route. `served_by` and `is_external` keep their meaning for their readers (model
        #  health, the router, the in-house rate); this is added beside them. Two values only.
        "reported_by": "caller" if reported_by == "caller" else "platform",
        "is_external": bool(is_external),
        "duration_ms": int(duration_ms),
        "produced": _produced,
        "quality_gate": _verdict,
        # the CALL outcome — model_health() and the orchestrator's routing read this
        "success": _produced,
        # None means "no gate assessed this run" — never a pass, and never counted as one
        "quality_verdict": _verdict,
        "success_basis": ((f"ENDED - {ended}: the attempt did not finish, so it is neither a success nor a failure "
                           "of the model; its time and any count were spent as a finished attempt's are")
                          if ended in ENDED else
                          "the quality gate passed" if _verdict is True else
                          "the quality gate failed" if _verdict is False else
                          "NOT ASSESSED — no quality gate evaluated this run; it produced "
                          + ("output" if _produced else "nothing")),
        #  W2103 (P8.4) - a route failure carries its request's id (minted by the server, never a client's), so its
        #  ledger row, its chain line and its 500 answer can be joined
        **({"request_id": _request_id2103()} if kind == "route_failure" and _request_id2103() else {}),
        #  W1762 (P3.30) - how an attempt ended when it did not finish, and what of its count is known
        **({"ended": ended, "tokens_counted": tokens,
            **({"tokens_basis": ENDED_TOKENS} if tokens is None else {})} if ended in ENDED else {}),
        "ref": ref,
        "vsb_id": vsb_id,
        # W509 (FU-009) — the run this row came from, so an outcome can be cited by whatever produced it.
        # None means the caller recorded no run identity, which is different from a run with no id.
        "run_id": run_id,
        # W509 (FU-009) — EVERY server that took part, because `served_by` above names only one and a
        # multi-stage run is not served by one thing. model_health() and the router read `served_by`, so
        # that field keeps its meaning (M-EXEC-04) and this one is added beside it. None means the caller
        # did not say; a single-server run lists that one server.
        "served_by_all": sorted(set(served_by_all)) if served_by_all else None,
        #  W847 (FU-1121) - whether this run's seconds reached the work budget, or the run around it spent them
        "budget": _spend,
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        **_typed_by(resource),
    }
    #  W757 (FU-1104) - the writer reads STRICTLY and under the store's lock (W728's rule): an unreadable store is
    #  not empty, so it is kept byte for byte and this outcome is not written, rather than replaced by one row
    try:
        from agentic_core.config import read_json_strict as _strict, store_lock as _lock
        with _lock(_STORE):
            rows = _strict(_STORE, [], expect=list)
            rows.append(outcome)
            _save(rows)
    except Exception:
        pass
    #  W554 (P2.11) — THE HORIZON SEAM'S SECOND HALF, placed here because this is the one function the
    #  run paths already call: thirteen call sites across the gateway, the orchestrator, the board, the
    #  swarm, deliverables, resource_fabric and transformation, plus the /record endpoint. Hooking the
    #  function reaches all of them; hooking the call sites would have reached the ones I remembered.
    #  It OBSERVES AND RECORDS AND DOES NOT GATE, and it never raises: this function's own contract is
    #  that recording is non-critical, and an observer that could break a caller would be worse than no
    #  observer. `model_attempt` is deliberately NOT observed — see membrane.NOT_OBSERVED_KINDS.
    try:
        from agentic_core.horizon import membrane as _membrane
        #  FU-9911 - the seam's record names nobody, so a label a person typed is said there as every reader is shown it
        _membrane.observe_outcome(kind, _shown_as(resource), served_by=served_by, success=_produced)
    except Exception:                            # noqa: BLE001 — guards the import; the seam counts its own
        pass
    return outcome


def _rankings(rows: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    agg: Dict[str, Dict[str, Any]] = {}
    for r in rows:
        key = r.get("resource", "unknown")
        a = agg.setdefault(key, {"resource": key, "kind": r.get("kind"), "runs": 0, "successes": 0,
                                 "assessed": 0, "produced": 0,
                                 "total_ms": 0, "in_house": 0, "last_seen": ""})
        a["runs"] += 1
        # W495 (FU-125, S7.3) — the RATE is computed from the three-state quality verdict, never from
        # "the run returned text": the floor always returns text, so the old rate could not come out
        # below 1.0. A rate over rows nothing assessed is a rate over a population nothing measured,
        # so only assessed rows enter it. Legacy rows carry no `quality_verdict` key and are therefore
        # unassessed, which is the truth about them: no gate verdict was ever recorded.
        _v = r.get("quality_verdict")
        if _v is not None:
            a["assessed"] += 1
            a["successes"] += 1 if _v else 0
        if r.get("produced", r.get("success")):
            a["produced"] += 1
        a["total_ms"] += int(r.get("duration_ms", 0))
        a["in_house"] += 0 if r.get("is_external") else 1
        a["last_seen"] = max(a["last_seen"], r.get("created_at", ""))
    out = []
    for a in agg.values():
        runs = a["runs"] or 1
        out.append({
            "resource": a["resource"], "kind": a["kind"], "runs": a["runs"],
            # None when no run of this resource was ever gate-assessed: the page must not draw a bar
            "success_rate": (round(a["successes"] / a["assessed"], 3) if a["assessed"] else None),
            "assessed_runs": a["assessed"],
            "unassessed_runs": a["runs"] - a["assessed"],
            "produced_rate": round(a["produced"] / runs, 3),
            "success_basis": (
                f"{a['successes']} of {a['assessed']} gate-assessed run(s) passed"
                if a["assessed"] else
                f"NOT ASSESSED — no quality gate evaluated any of this resource's {a['runs']} run(s); "
                f"{a['produced']} produced output, which is not the same thing"),
            "avg_duration_ms": round(a["total_ms"] / runs),
            "in_house_rate": round(a["in_house"] / runs, 3),
            "last_seen": a["last_seen"],
        })
    # best operational performers first: success, then in-house, then speed, then volume
    # W495 — success_rate is None for a resource nothing assessed; an unassessed resource sorts below
    # every assessed one rather than crashing the comparison or ranking as a zero
    out.sort(key=lambda x: (x["success_rate"] is not None, x["success_rate"] or 0.0,
                            x["in_house_rate"], -x["avg_duration_ms"], x["runs"]), reverse=True)
    return out


_BASELINE_STORE = data_path("model_health_baselines.json")


def _load_baselines(strict: bool = False) -> tuple[Dict[str, Dict[str, Any]], str | None]:
    """The declared health baselines and WHY they could not be read whole, as `(data, reason)`.

    W577 (FU-395) — `strict=True` is for `set_health_baseline`, which writes this store back. A
    tolerant read returns the store's first complete JSON value and discards the rest, so declaring
    one model's baseline would have silently DELETED every other model's — and a deleted baseline
    does not fail, it just starts scoring a model on history that predates the fix the baseline was
    declared for. A writer refuses.

    W577 (FU-298) — the reason reaches `model_health`'s readers, because a baseline that could not be
    read does not make a model unscored; it makes it scored on rows that should not have counted, and
    nothing on the surface said which.
    """
    from agentic_core.config import read_json_reported, read_json_strict
    if strict:
        return (read_json_strict(_BASELINE_STORE, {}, expect=dict) or {}), None
    data, why = read_json_reported(_BASELINE_STORE, {})
    return (data if isinstance(data, dict) else {}), why


def set_health_baseline(model: str, reason: str, at: str | None = None) -> Dict[str, Any]:
    """§6 (W378) — declare that a model's recorded history predates a FIX and should no longer
    score it.

    Why this exists: W375 found the owned model was being throttled into failure by a budget
    derived from its own timeouts. Fixing that did not clear the damage — the model's recorded
    success rate (14.8%) still demoted it below the deterministic floor, so users kept receiving
    thin template output for hours while probation healed it one attempt per ten minutes.

    Deleting those rows would erase evidence. Instead the rows are KEPT and a baseline timestamp is
    recorded with an explicit reason; `model_health` scores only rows at or after it. The full
    history remains readable, the decision is attributable, and the action is UEG-logged.
    """
    import time as _t
    from agentic_core.config import atomic_write_json as _awj, store_lock as _lock
    reason = (reason or "").strip()
    if not reason:
        raise ValueError("a reason is required — a baseline reset must say what changed")
    stamp = at or _t.strftime("%Y-%m-%dT%H:%M:%SZ", _t.gmtime())
    with _lock(_BASELINE_STORE):
        data, _ = _load_baselines(strict=True)       # W577 (FU-395) — a writer refuses
        data[model] = {"since": stamp, "reason": reason[:400],
                       "set_at": _t.strftime("%Y-%m-%dT%H:%M:%SZ", _t.gmtime())}
        _awj(_BASELINE_STORE, data)
    try:
        from agentic_core.gaas.v5 import UEGLogger
        UEGLogger().log({"type": "ai.model_health_rebaselined", "model": model,
                         "since": stamp, "reason": reason[:200]})
    except Exception:
        pass
    return data[model]


def model_health(window: int = 40) -> Dict[str, Dict[str, Any]]:
    """Per-model-resource health from recorded attempts, keyed by the model name (served_by).
    The native orchestrator uses this to ADAPT selection. Honest: only real recorded rows.
    W275 — the score is RECENCY-WINDOWED (the last `window` attempts per model, so one bad hour
    doesn't condemn a model forever and old glory doesn't mask decay), carries `last_at` (enabling
    probation retries), and folds in measured QUALITY rows (kind="model_quality" — e.g. the QMS
    verdict of a cascade the model served) alongside raw attempt success."""
    # W378 — rows recorded BEFORE a declared baseline are preserved but do not score the model
    # (they measured a since-fixed defect). Nothing is deleted; see set_health_baseline.
    baselines, _bl_why = _load_baselines()
    rows_by_model: Dict[str, list] = {}
    for r in _load():
        if r.get("kind") not in ("model_attempt", "model_quality"):
            continue
        #  W1681 (FU-1904) - ONLY THE PLATFORM'S OWN RECORDED ROWS SCORE A MODEL. A row a caller wrote through POST
        #  /operations/record scored here as if the platform had run it, so with sign-in on any signed-in person could
        #  write five failed attempts and put the promoted local model behind the floor for everyone. This reverses
        #  W672's designed behaviour ("a caller-reported attempt still scores a model's health") on purpose: the row
        #  is kept and listed as caller-reported, and it moves no model.
        if is_caller_reported(r) or is_ended(r):         # W1762 - an attempt that ended judges no model
            continue
        name = r.get("served_by", "")
        since = (baselines.get(name) or {}).get("since")
        if since and (r.get("created_at") or "") < since:
            continue
        rows_by_model.setdefault(name, []).append(r)
    out: Dict[str, Dict[str, Any]] = {}
    for name, rows in rows_by_model.items():
        recent = rows[-max(1, int(window)):]
        succ = sum(1 for r in recent if r.get("success"))
        total_ms = sum(int(r.get("duration_ms", 0)) for r in recent)
        # W375 — SUCCESS-only latency, exposed separately. `avg_ms` averages every row INCLUDING
        # timeouts, so using it to size a timeout budget is self-defeating: a budget that is too
        # small produces fast failures, those failures pull the average down, and the next budget
        # is smaller still. Measured live: ollama's all-row avg was 17.5s while a real generation
        # needs ~98s, so the derived budget (2x avg = 35s) killed every substantial completion and
        # drove the success rate to 15%.
        ok_ms = sorted(int(r.get("duration_ms", 0)) for r in recent if r.get("success"))
        p90 = ok_ms[min(len(ok_ms) - 1, int(round(0.9 * (len(ok_ms) - 1))))] if ok_ms else 0
        out[name] = {
            "runs": len(rows),                                    # all-time volume (context)
            "window_runs": len(recent),
            "success_rate": round(succ / len(recent), 3),         # WINDOWED — the score that routes
            "avg_ms": round(total_ms / len(recent)) if recent else 0,
            "success_runs": len(ok_ms),
            "success_avg_ms": round(sum(ok_ms) / len(ok_ms)) if ok_ms else 0,
            "success_p90_ms": p90,                                # what a budget must actually allow
            "last_at": max((r.get("created_at") or "" for r in recent), default=""),
        }
        # W577 (FU-298) — the reason rides on EACH MODEL'S ROW, never at the top level: this mapping
        # is keyed by model name and `board.py` reads `len(model_health())` as a resource count, so a
        # top-level key would have become a phantom model resource. A declared baseline that could not
        # be read does not leave a model unscored - it scores it on rows that should not have counted,
        # which moves `success_rate` in the direction of the defect the baseline was declared for.
        if _bl_why:
            # W577 — the pre-flight flagged a separate `baseline_store_incomplete` key as reaching no
            # surface. Rather than add a second render for the raw reason, or delete a true statement,
            # the reason is folded INTO the basis the page already shows in the chip's title. One key,
            # one surface, and the attribution is not lost.
            out[name]["success_rate_is_incomplete"] = True
            out[name]["success_rate_basis"] = (
                "a declared baseline could not be read, so rows this model should NOT be scored on "
                "may be counted here and the rate may read WORSE than the truth — " + str(_bl_why))
    return out


def last_successful_server() -> Dict[str, Any]:
    """W458 (P1.10, ledger 1.10 · R4.7) — the most recent recorded completion that actually
    SERVED (success=True). `model_health()` aggregates per model and cannot say whether the newest
    row was a failure, so /native-ai/status had taken a failed `served_by=ollama` attempt as "ollama
    served last" and reported `real_model` while the floor served every byte.

    This is a HISTORY question — "what served last" — so, unlike the scoring aggregate, it does NOT
    apply the health baselines: a baseline says an old row must not SCORE a model, not that the serve
    never happened (applying it made a rebaseline of `native` resurrect a stale real-model success as
    "served last" while the floor was serving every byte). A row with no `served_by` attributes the
    serve to nobody and is skipped rather than reported as an unnamed real model.

    Returns {"served_by", "at", "attempts_since"} — `attempts_since` counts the failed ATTEMPTS
    (kind="model_attempt") recorded after that success; a measured-quality row is a verdict on work
    already served, never an attempt that failed."""
    failed_after = 0
    for r in reversed(_load()):
        if r.get("kind") not in ("model_attempt", "model_quality"):
            continue
        #  W1681 (FU-1904) - a caller's row says nothing about what served: a caller's success is not the last server
        #  that served, and a caller's failure is not an attempt since it
        if is_caller_reported(r) or is_ended(r):         # W1762 - nor names the last server that served
            continue
        name = (r.get("served_by") or "").strip()
        if not name:
            continue
        if r.get("success"):
            return {"served_by": name, "at": r.get("created_at"), "attempts_since": failed_after}
        if r.get("kind") == "model_attempt":
            failed_after += 1
    return {"served_by": None, "at": None, "attempts_since": failed_after}


class RecordRequest(BaseModel):
    kind: str
    resource: str
    served_by: str = "native"
    is_external: bool = False
    duration_ms: int = 0
    success: bool = True
    ref: Optional[str] = None
    vsb_id: Optional[str] = None


@router.post("/record")
async def record(req: RecordRequest, user: dict | None = Depends(get_current_user),
                 admin: dict = Depends(require_admin)):
    """Record an outcome by hand. W1707 - AN ADMINISTRATOR'S, through require_admin.

    It took a row of any kind, resource and outcome from any signed-in account, stamped reported_by "caller" (W672),
    and four readers read every row alike: GET /failures listed and counted a caller's route_failure row as an
    unhandled exception the platform recorded; GET /degradation built its windows from it; board.py's
    _live_intelligence and _director_grounding put it in the Chief's directive and the finance director's figure; and
    swarm.py's measured block, which each appraisal of an org cascade judges against, counted a row naming a cascade
    tier. So with sign-in on any signed-in person could write failures the platform never had and runs it never made,
    read as the platform's own. No page and no code calls this route: the platform writes its own rows in process,
    through record_outcome. With sign-in on an account that is not an administrator's is refused 403 before anything
    is written, so the rows in the store are the platform's own and an administrator's, which every reader of the store
    counts as the platform's own. With sign-in off the one person is the Owner, and require_admin answers as their
    administrator, as it does on every administrator's route, so the route is as it was.

    The row is still stamped reported_by "caller", so what an administrator says served a run scores no model (W1681).
    A row already in the store says who wrote it: reported_by "platform" is the platform's code (record_outcome stamps
    every in-process row so; only this route passes "caller"), "caller" is this route and is read as an
    administrator's, whoever wrote it before W1707, and a row with no reported_by was recorded before W672 and is read
    as the platform's (W1681).
    """
    #  W1075 - an outcome filed against another person's entity by whoever named its id
    from agentic_core.api.vsb import names_anothers_entity
    if names_anothers_entity(req.vsb_id, user):
        raise HTTPException(status_code=404, detail=(
            f"No entity {req.vsb_id} was found, so no outcome was recorded against it."))
    return record_outcome(req.kind, req.resource, served_by=req.served_by, is_external=req.is_external,
                          duration_ms=req.duration_ms, success=req.success, ref=req.ref, vsb_id=req.vsb_id,
                          reported_by="caller")


def _not_anothers(rows: List[Dict[str, Any]], user: dict | None) -> List[Dict[str, Any]]:
    """W1077 - the rows that name no entity of another person's (each entity named is read once). W1075 drew the
    outcomes from this; the rankings and the summary counted every entity's rows for whoever asked."""
    from agentic_core.api.vsb import names_anothers_entity
    theirs = {v for v in {r.get("vsb_id") for r in rows} if v and names_anothers_entity(v, user)}
    rows = [r for r in rows if r.get("vsb_id") not in theirs] if theirs else rows
    rows = [{k: v for k, v in r.items() if k != "named_by"} if "named_by" in r else r for r in rows]
    from agentic_core.ai.words_owner import platform_records_open
    if platform_records_open(user):                      # an administrator, by the one rule; and with sign-in off
        return rows
    said = {x: _shown_as(x) for x in {str(r.get("resource") or "") for r in rows}}
    return [r if said[str(r.get("resource") or "")] == str(r.get("resource") or "") else
            {**r, "resource": said[str(r.get("resource") or "")]} for r in rows]


def _typed_by(resource: Any) -> Dict[str, str]:
    """FU-9911 - WHOSE WORDS A TYPED LABEL IS: the signed-in person whose request this is, kept on the row and answered to nobody,
    so their erasure takes the words out (agentic_core/person_rows.py); {} for a name of the platform's own, for its own
    work and with sign-in off."""
    from agentic_core.api import _ai_provenance as _ap
    from agentic_core.auth.core import auth_enabled
    try:
        who = _ap.request_user() if auth_enabled() and _shown_as(str(resource)) != str(resource) else ""
    except Exception:                                    # noqa: BLE001 - recording never breaks a run
        return {}
    return {"named_by": str(who)} if who else {}


def _shown_as(resource: str) -> str:
    """G186 (FU-3517), review 1 - a resource as every signed-in person is shown it. Some resources are recorded under words
    a person typed (a Centre of Excellence they asked for, a type of document, the name of a composition or a swarm, an
    avatar's context), and the rankings and the outcomes listed them to everyone. A name of the platform's own is shown;
    a typed one is said to be one, its words left to an administrator."""
    from agentic_core.api.deliverables import _TYPES
    from agentic_core.api.swarm import _AGENTS
    from agentic_core.avatars.api import DOMAIN_PROMPTS
    roles = {k.lower() for k in _AGENTS}
    for start, known in (("agent:cascade_coe_", roles), ("agent:swarm_", roles),
                         ("deliverable:", set(_TYPES)), ("agent:deliverable:", set(_TYPES)),
                         ("stream:deliverable:", set(_TYPES)), ("composition:", set()), ("swarm:", set()),
                         ("agent:avatar:", set(DOMAIN_PROMPTS)), ("stream:avatar:", set(DOMAIN_PROMPTS))):
        if resource.startswith(start) and resource[len(start):] not in known and resource[len(start):].lower() not in known:
            return start + "(named by a person)"
    return resource


@router.get("/outcomes")
async def outcomes(resource: Optional[str] = None, vsb_id: Optional[str] = None,
                   kind: Optional[str] = None, limit: int = 100,
                   user: dict | None = Depends(get_current_user)):
    rows = _load()
    #  W1075 - an outcome recorded against another person's entity is not listed: every entity's were listed to
    #  whoever asked, and to whoever named the entity's id. Each entity named is read once.
    rows = _not_anothers(rows, user)
    if kind:
        rows = [r for r in rows if r.get("kind") == kind]
    else:
        rows = [r for r in rows if r.get("kind") != "model_attempt"]   # infra-level; hidden by default
    if resource:
        rows = [r for r in rows if r.get("resource") == resource]
    if vsb_id:
        rows = [r for r in rows if r.get("vsb_id") == vsb_id]
    return {"outcomes": rows[-limit:][::-1], "total": len(rows)}


@router.get("/degradation")
async def degradation(resource: Optional[str] = None, cycles: int = 3, window: int = 5):
    """Real performance-degradation detection over the learning loop's recorded telemetry, via the OWNED
    agentic_core/self_improvement.PerformanceDegradationDetector: buckets recent outcomes into `cycles`
    windows (avg latency + success-rate each) and flags a >12.7% latency rise OR >9.3% accuracy drop.
    Real arithmetic over real recorded runs — not a guess."""
    cycles = max(3, int(cycles))
    # W458 — model-learning rows are INFRA telemetry (one per AI call, always success on the floor,
    # sub-millisecond). Counted in the unfiltered window they displace the business telemetry this
    # detector exists to measure and the verdict becomes noise — a false "healthy" in one run and a
    # false "degraded" in the next. /outcomes, /rankings and /summary already exclude them; this
    # window did not, and W458's own floor-serve recording widened the exposure.
    _infra = ("model_attempt", "model_quality")
    rows = [r for r in _load()
            if (r.get("resource") == resource if resource else r.get("kind") not in _infra)]
    recent = rows[-(cycles * max(1, int(window))):]
    telemetry: List[Dict[str, float]] = []
    if len(recent) >= cycles:
        size = len(recent) // cycles
        for i in range(cycles):
            chunk = recent[i * size:(i + 1) * size] if i < cycles - 1 else recent[i * size:]
            if not chunk:
                continue
            lat = sum(int(c.get("duration_ms", 0)) for c in chunk) / len(chunk)
            acc = sum(1 for c in chunk if c.get("success")) / len(chunk)
            telemetry.append({"latency": max(1.0, lat), "accuracy": acc})  # guard div-by-zero in detector

    score = 0.0
    lat_change = acc_change = None
    if len(telemetry) >= 3:
        from agentic_core.self_improvement.degradation_detector import PerformanceDegradationDetector
        score = float(PerformanceDegradationDetector().detect(telemetry))
        lat_change = round(telemetry[-1]["latency"] / telemetry[0]["latency"] - 1.0, 4)
        acc_change = round(telemetry[0]["accuracy"] - telemetry[-1]["accuracy"], 4)
    return {"degraded": score >= 1.0, "score": score, "cycles_built": len(telemetry),
            "latency_change": lat_change, "accuracy_change": acc_change,
            #  W670 (ledger v16 R4.6) - what "accuracy" is here. The key keeps its name because the detector's
            #  thresholds are written against it; the basis says what the figure is computed from.
            "accuracy_basis": ("the share of runs in each window that RETURNED OUTPUT - no quality gate's "
                               "verdict is read here, so this is a produced-rate change and not a change in "
                               "how often an answer was right"),
            "thresholds": {"latency_rise": 0.127, "accuracy_drop": 0.093},
            "samples": len(recent), "resource": resource or "all",
            "method": "PerformanceDegradationDetector (owned self_improvement)"}


def rankings_basis(rows: List[Dict[str, Any]]) -> Dict[str, Any]:
    """W873 (FU-1039, ruled) - WHAT THE RANKING RANKS, from the rows it ranks. A resource is ordered by its gate pass
    rate where a gate assessed it, then by in-house rate, speed and volume; where nothing assessed it, its place says
    how it ran and that it produced output, not how good the output was."""
    assessed = sum(1 for r in rows if r.get("quality_verdict") is not None)
    return {"rows": len(rows), "assessed_rows": assessed,
            "basis": (f"{assessed} of {len(rows)} recorded run(s) carry a quality gate's verdict. Resources are "
                      f"ordered by their gate pass rate where a gate assessed them, then by how much ran in-house, "
                      f"speed and volume. A resource no gate assessed is ranked by how it ran and that it produced "
                      f"output, which is not how good its output was."
                      if assessed else
                      f"None of {len(rows)} recorded run(s) carries a quality gate's verdict, so this ranks what "
                      f"produced output - by how much ran in-house, speed and volume - and not how good any output "
                      f"was.")}


@router.get("/rankings")
async def rankings(user: dict | None = Depends(get_current_user)):
    _rows873 = [r for r in _not_anothers(_load(), user) if r.get("kind") != "model_attempt"]   # W1077
    return {"rankings": _rankings(_rows873), **rankings_basis(_rows873)}      # W873 (FU-1039)


class RebaselineRequest(BaseModel):
    model: str
    reason: str


@router.post("/model-health/rebaseline")
async def rebaseline_model_health(req: RebaselineRequest, admin: dict = Depends(require_admin)):
    """§6 (W378) — declare that a model's recorded history predates a FIX, so it stops scoring it.

    W1681 (FU-1904) - AN ADMINISTRATOR'S, through require_admin. It asked for nothing of its own, behind the router's
    get_current_user only, so with sign-in on any signed-in person could clear a model's scored history and change
    which model serves everyone. With sign-in off the one person is the Owner, and require_admin answers as their
    administrator, as it does on every administrator's route.

    Owner-invoked and deliberately explicit: a `reason` is REQUIRED, the prior rows are KEPT (this
    records a baseline timestamp, it does not delete evidence), and the action is logged to the
    tamper-evident UEG ledger. Use it when recorded failures measured a defect that has since been
    fixed — otherwise a model stays demoted below the deterministic floor long after it works again,
    and users keep receiving thin output.
    """
    try:
        rec = set_health_baseline(req.model, req.reason)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None
    return {"model": req.model, "baseline": rec, "history": "preserved (excluded from scoring only)",
            "health_now": model_health().get(req.model, {})}


@router.get("/failures")
async def recent_failures(limit: int = 20):
    """W583 (P3.25) — the failures the platform recorded, with the basis of the count itself.

    THE EMPTY CASE IS THREE STATES, NOT TWO, and the item's bar names the reason: "nothing recorded" must
    read as its own state and never as health. No failures over a ledger holding 400 rows says recording
    works and nothing broke; no failures over an EMPTY ledger says nothing about reliability whatsoever,
    and rendering both as a green zero would be the defect this platform spends its rounds removing.

    AND NO CAUSE IS INVENTED HERE EITHER. The handler records the exception CLASS, the route and the time,
    because those are known; `cause_established` is False on every row, and this route carries that
    forward rather than quietly presenting a class name as a diagnosis.
    """
    rows = [r for r in _load() if r.get("kind") == "route_failure"]
    total_ledger = len(_load())
    recent = list(reversed(rows[-max(1, min(int(limit), 200)):]))
    out = []
    for r in recent:
        _ref = str(r.get("ref") or "")
        _method, _, _cls = _ref.partition(" ")
        out.append({
            "route": r.get("resource"),
            "method": _method or None,
            "failure_class": _cls or None,
            "at": r.get("created_at"),
            "cause_established": False,
            "basis": (f"an unhandled {_cls or 'exception'} reached the application boundary on "
                      f"{_method or 'a request'} {r.get('resource')}; the class, the route and the time "
                      f"are recorded and the cause is NOT established"),
        })
    if rows:
        state = "failures_recorded"
        basis = (f"{len(rows)} recorded failure(s) out of {total_ledger} outcome row(s); each names its "
                 f"route, its exception class and when, and none claims a cause")
    elif total_ledger:
        state = "none_recorded"
        basis = (f"no failure has been recorded across {total_ledger} outcome row(s), so recording is "
                 f"working and nothing reached the handler - this IS a statement about reliability")
    else:
        state = "nothing_recorded_at_all"
        basis = ("the outcome ledger is EMPTY, so no failure has been recorded because NOTHING has been "
                 "recorded. This says nothing about reliability and must not be read as health")
    return {"failures": out, "total_failures": len(rows), "ledger_rows": total_ledger,
            "state": state, "basis": basis,
            "recording_since": (_load()[0].get("created_at") if total_ledger else None)}


@router.get("/model-health")
async def model_health_view():
    """The fabric's LEARNING surface: per-model track records and which models the native
    orchestrator is currently deprioritising (moved below the always-available native floor)."""
    # W458 — the badge follows the rule that actually ROUTES (orchestrator._reorder_by_health:
    # windowed runs and the W380 floor rate), not a stale stricter copy of it
    from agentic_core.ai.native.orchestrator import _DEMOTE_BELOW_FLOOR_RATE
    h = model_health()
    #  W1681 (FU-1904) - the rows a caller wrote are kept and score nothing: how many there are is said here, beside
    #  the models they no longer move
    _claimed = sum(1 for r in _load() if r.get("kind") in ("model_attempt", "model_quality") and is_caller_reported(r))
    models = [{"name": name, **stats,
               "deprioritised": (name != "native" and stats["window_runs"] >= 5
                                 and stats["success_rate"] < _DEMOTE_BELOW_FLOOR_RATE)}
              for name, stats in sorted(h.items(), key=lambda kv: kv[1]["runs"], reverse=True)]
    return {
        "models": models,
        "total_attempts": sum(m["runs"] for m in models),
        "caller_reported_rows": _claimed,
        "caller_reported_basis": (
            f"{_claimed} model attempt or measured-quality row(s) were written through POST /operations/record. What "
            f"served each, and whether it succeeded, is the caller's claim and not something this platform observed, "
            f"so they are kept, listed among the outcomes of their kind stamped reported_by caller, and counted for no "
            f"model here or in the router's score (W1681)." if _claimed else
            "No model attempt or measured-quality row was written through POST /operations/record: every row counted "
            "here is one the platform recorded about its own runs."),
        "rule": ("A non-native model is flagged here when its windowed runs >= 5 and windowed "
                 f"success_rate < {_DEMOTE_BELOW_FLOOR_RATE} — the router's own demotion test "
                 "(orchestrator._reorder_by_health). The router additionally grants a demoted model one "
                 "probation retry after 10 minutes untried, which this flag does not model: while that "
                 "retry is pending the router is trying the model although the flag still reads "
                 "'deprioritised'. Rows counted are recorded attempts AND measured-quality verdicts "
                 "(kind=model_attempt / model_quality, the same window the router scores); a resource "
                 "disabled by configuration or refused by the spend policy is never attempted, so it is "
                 "skipped and recorded nowhere. Only the rows the platform recorded about its own runs are "
                 "counted: a row written through POST /operations/record is the caller's claim, kept and listed as "
                 "caller-reported, and counted for no model (W1681)."),
    }


#  W855 (FU-1142) - the day the suite's store was isolated (W394). Suite runs before it wrote into the real store.
SUITE_ISOLATED_ON = "2026-08-31"


def _before_isolation(rows: List[Dict[str, Any]]) -> Dict[str, Any]:
    """W855 (FU-1142; decided on the recommendation under the Owner's standing instruction of 2026-11-10) - the rows
    recorded before the suite's store was isolated STAY: real floor outcomes of that period, nothing marks which were
    test runs, and the store keeps only the newest rows, so they leave as new outcomes arrive. How many are read is said."""
    n = len(rows)
    pre = sum(1 for r in rows if r.get("created_at") and str(r["created_at"]) < SUITE_ISOLATED_ON)
    undated = sum(1 for r in rows if not r.get("created_at"))
    basis = ((f"{pre} of the {n} row(s) read here were recorded before {SUITE_ISOLATED_ON}, when the test suite's "
              f"store was isolated (W394). Suite runs before then wrote into this store, and nothing on a row marks "
              f"which were test runs, so they are counted with the rest. They stay by decision (FU-1142) and leave as "
              f"newer outcomes are recorded.") if pre else
             f"None of the {n} row(s) read here was recorded before {SUITE_ISOLATED_ON}, when the test suite's store "
             f"was isolated (W394).")
    if undated:
        basis += f" {undated} row(s) carry no date, so when they were recorded is not known."
    return {"rows_before_suite_isolation": pre, "rows_undated": undated, "rows_before_suite_isolation_basis": basis}


def _not_finished1762(user: dict | None) -> Dict[str, Any]:
    """W1762 - the composition runs that started and did not finish (their process ended before they returned), the
    caller's own as the runs listing scopes them; read, never written."""
    try:
        from agentic_core.api import resource_fabric as _rf
        rows, why = _rf._composition_runs_read()
        rows = [r for r in (rows or []) if isinstance(r, dict) and _rf.run_state(r) == _rf.RUN_NOT_FINISHED
                and _rf._oi2707.may_reach(user if isinstance(user, dict) else None, r)]   # W2707 - by the account id
    except Exception as e:                          # noqa: BLE001 - said in its place, never read as none
        return {"read": False, "count": None, "runs": [],
                "said": f"the composition runs could not be read ({e.__class__.__name__}), so none is shown"}
    if why:
        return {"read": False, "count": None, "runs": [], "said": f"the composition runs could not be read whole: {why}"}
    return {"read": True, "count": len(rows),
            "runs": [{k: r.get(k) for k in ("run_id", "name", "composition_id", "started_at")}
                     | {"state": _rf.RUN_NOT_FINISHED} for r in rows[-10:]],
            "said": (f"{len(rows)} composition run(s) started and did not finish: the process ended before they "
                     "returned, so no outcome of theirs is above" if rows else
                     "no composition run that started is left unfinished")}


@router.get("/summary")
async def summary(user: dict | None = Depends(get_current_user)):
    rows = [r for r in _not_anothers(_load(), user) if r.get("kind") != "model_attempt"]   # W1077
    n = len(rows)
    # W495 (FU-125, S7.3) — this divided "rows that returned text" by "all rows", which on the
    # deterministic floor is 1.0 by construction and was shown as "Success rate 100%".
    # the QUALITY verdict decides the rate; `success` here is still the call outcome (see
    # record_outcome's docstring: its readers are model_health and the orchestrator's routing)
    assessed = [r for r in rows if r.get("quality_verdict") is not None]
    successes = sum(1 for r in assessed if r.get("quality_verdict"))
    produced = sum(1 for r in rows if r.get("produced", r.get("success")))
    in_house = sum(1 for r in rows if not r.get("is_external"))
    #  W672 (ledger v16 R4.7) - the in-house rate counted rows a caller wrote over the route beside rows
    #  the platform recorded about its own runs, and said nothing. The rate keeps its population (a page
    #  and a ranking read it); these say how much of it is a caller's claim, and give the rate without it.
    _claimed = [r for r in rows if r.get("reported_by") == "caller"]
    _own = [r for r in rows if r.get("reported_by") != "caller"]
    _unstamped = sum(1 for r in rows if "reported_by" not in r)
    ranks = _rankings(rows)
    return {
        #  W1762 (P3.30) - what this shows, and the composition runs that started and did not finish
        "shows": SHOWS,
        "not_finished": _not_finished1762(user),
        "total_runs": n,
        "assessed_runs": len(assessed),
        "unassessed_runs": n - len(assessed),
        "success_rate": (round(successes / len(assessed), 3) if assessed else None),
        "success_rate_basis": (
            f"{successes} of {len(assessed)} gate-assessed run(s) passed"
            if assessed else
            f"NOT ASSESSED — no quality gate evaluated any of these {n} run(s). {produced} returned "
            f"output, which the deterministic floor always does, so it is not a success measure."),
        #  W986 (FU-399 part 18) - A RATE OVER NO RUN IS NOT MEASURED. Both were 0.0 with nothing recorded, and the
        #  Learning Loop printed "In-house rate 0%" over an empty record. None, as success_rate is with nothing assessed.
        "produced_rate": round(produced / n, 3) if n else None,
        "in_house_rate": round(in_house / n, 3) if n else None,
        "caller_reported_runs": len(_claimed),
        "in_house_rate_excluding_caller_reported": (
            round(sum(1 for r in _own if not r.get("is_external")) / len(_own), 3) if _own else None),
        #  W986 - with no run recorded there is no rate, and nothing about rows to say
        "in_house_rate_basis": "No run is recorded, so there is no in-house rate." if not n else (
            f"{in_house} of {n} row(s) are not marked external. "
            + (f"{len(_claimed)} of the {n} were written through POST /operations/record: what served them, "
               f"and whether that was external, is the CALLER'S claim and not something this platform observed. "
               if _claimed else "None of them was written through POST /operations/record. ")
            + (f"{_unstamped} row(s) carry no reported_by: they were recorded before rows said who reported "
               f"them, so that is not known, and they are counted with the platform's own."
               if _unstamped else "Every row says who reported it.")),
        "distinct_resources": len(ranks),
        #  W666 (ledger v16 R4.1) - the first row of the ranking was named "top" even when every recorded
        #  run of it had failed. Only a resource that produced output is named; otherwise none is.
        "top_resource": next((r["resource"] for r in ranks if (r.get("produced_rate") or 0) > 0), None),
        "kinds": sorted({r.get("kind") for r in rows if r.get("kind")}),
        **_before_isolation(rows),
    }
