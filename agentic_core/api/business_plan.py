"""
Living Business-Plan management — for Workstation IDBO and every generated VSB.

The Chief (the Owner's digital twin as a ROLE — a standing charter, not a trained model) and the
Board own a LIVING business plan:
mission · vision · strategy · aims · objectives (each with KPI, timeline, owner-role,
progress, reviews). It is set, reviewed, and AI-generated (Chief-mediated), with the
Owner retaining control/governance/oversight. Scoped to "workstation" (the top-level
IDBO) or "vsb:{id}" (a generated VSB) — so users can do the same for their own entity.

  GET  /api/v1/business-plan?scope=workstation        — the living plan
  POST /api/v1/business-plan/set                       — set mission/vision/strategy/aims
  POST /api/v1/business-plan/objective                 — add a timelined, KPI'd objective
  POST /api/v1/business-plan/objective/{oid}/review    — review an objective's progress
  POST /api/v1/business-plan/generate                  — Chief-mediated AI plan generation/refresh
  GET  /api/v1/business-plan/progress?scope=...         — progress summary
  GET  /api/v1/business-plan/list                       — all plans
"""
from __future__ import annotations

import json
import time
import uuid
from pathlib import Path
from agentic_core.config import atomic_write_json, data_path
from typing import Any, Dict, List

from fastapi import APIRouter, HTTPException, Depends
from agentic_core.api._ai_provenance import reply_evidence as _reply_evidence   # W709
# W505 (P2.6) — owner scoping: the plan is ONE tenant's record, so the principal is stamped rather
# than taken from the request body. Both helpers are inert in single-user mode.
from agentic_core.auth.core import auth_enabled as _auth_enabled, get_current_user as _get_current_user
from agentic_core.auth.core import request_owner_id as _request_owner_id
from pydantic import BaseModel

from agentic_core.ai.gateway import gateway
from agentic_core.ai.forecast_rule import NO_FIGURES     # G165 (FU-3443)

router = APIRouter(prefix="/api/v1/business-plan", tags=["business-plan"])

_STORE = data_path("business_plans")


def _key(scope: str) -> str:
    """W488 (refutation) — the scope is a FILENAME, so it is reduced to one, not merely de-slashed.

    The old form replaced ':' and '/' and stopped there, which on Windows left a backslash live: a scope
    of '..\\..\\config' resolved outside business_plans/ entirely, so a read could serve another store's
    JSON as the Owner's plan and a write could overwrite it. Only letters, digits, '-' and '_' survive."""
    safe = "".join(c if (c.isalnum() or c in "-_") else "_" for c in str(scope or "")).strip("_")
    return safe[:120] or "workstation"


def _path(scope: str) -> Path:
    _STORE.mkdir(parents=True, exist_ok=True)
    return _STORE / f"{_key(scope)}.json"


def _load(scope: str) -> Dict[str, Any]:
    """W488 (sweep S3.10, C5) — THE OWNER'S PLAN IS READ WHOLE OR REFUSED, NEVER REPLACED.

    `_load` used to swallow JSONDecodeError and OSError and hand back a FRESH EMPTY plan. The page then
    showed no opening, '0 objectives' and 0%, and the very next write — an Add Objective, a +25%, an
    Owner edit, a Board directive — atomically overwrote the Owner's real plan with that empty one. A
    read that cannot be trusted must stop the write, not seed it. This is the same one strict read every
    other store in this repository uses since W472 (config.read_json_strict → StoreUnavailable), and the
    routes below answer 503 rather than serving or overwriting an emptiness they invented.
    """
    from agentic_core.config import read_json_strict
    return read_json_strict(_path(scope), lambda: _fresh(scope), expect=dict)


def _load_or_503(scope: str) -> Dict[str, Any]:
    """Every ROUTE reads through this: an unreadable plan is a 503 naming the file, never an empty plan
    served as the Owner's and never a write that replaces it."""
    from agentic_core.config import StoreUnavailable
    try:
        return _load(scope)
    except StoreUnavailable as e:
        #  W988 (FU-399 part 20) - the store's own sentence already ends "nothing was written"; the page showed it twice
        raise HTTPException(status_code=503, detail=(
            f"{e} — the business plan was NOT read. Fix or restore the file; "
            f"it is never replaced with an empty plan."))


def _fresh(scope: str) -> Dict[str, Any]:
    #  W812 (FU-1153) - a plan with no record belongs to the configured single-user owner, not a name in the code
    from agentic_core.config import single_user_owner as _suo812
    return {"scope": scope, "owner": _suo812()["owner_id"],
            # Chief-owned opening sections (the founder's idea, framed by the digital-twin Chief)
            "executive_summary": "", "concept": "", "vision": "",
            "mission": "", "strategy": "", "aims": [], "objectives": [], "updated_at": None}


#  W638 (FU-600) — what board.py's Chief-instruction fallback writes where a KPI would go. Named here so the
#  release gate can refuse to count it; a guard asserts board.py still carries this exact text.
_PLATFORM_KPI_PLACEHOLDER = "(KPI to be set by the Board)"


def parse_objective_lines(text: str, extra: Dict[str, Any] | None = None) -> List[Dict[str, Any]]:
    """Parse 'TITLE | KPI | TIMELINE | OWNER_ROLE' pipe-lines into living-plan objective dicts.
    Shared by the Chief's plan generation AND the Board's chief_instruct delegation (§5 apex
    closure): the same machine-readable objective format lands on the roadmap from either path.
    `extra` fields (e.g. directive_id) are stamped onto every parsed objective."""
    out: List[Dict[str, Any]] = []
    for line in (text or "").splitlines():
        if line.count("|") >= 3 and not line.strip().lower().startswith(("## ", "title")):
            parts = [p.strip() for p in line.split("|")]
            title = parts[0].lstrip("-•0123456789. ").strip()
            if not title:
                continue
            out.append({
                "id": f"obj-{uuid.uuid4().hex[:8]}", "title": title[:120],
                "kpi": parts[1][:120], "timeline": parts[2][:60],
                "owner_role": parts[3][:40] if len(parts) > 3 else "AI CEO",
                "progress_pct": 0, "status": "planned", "reviews": [],
                "created_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                **(extra or {}),
            })
    return out


def _save(plan: Dict[str, Any]) -> None:
    plan["updated_at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    atomic_write_json(_path(plan["scope"]), plan)


def parse_chief_draft(draft: str) -> tuple[Dict[str, str], str]:
    """W471 — the Chief's '## Section' blocks as {field: text}, and the PREAMBLE (every line before the
    first heading — the native floor's provenance marker and role line). The old parser dropped the
    preamble, so the floor's own disclosure never reached the plan."""
    sec_map = {"executive summary": "executive_summary", "concept": "concept", "vision": "vision",
               "mission": "mission", "strategy": "strategy"}
    cur = None
    seen_heading = False
    buf: Dict[str, List[str]] = {}
    pre: List[str] = []
    for line in (draft or "").splitlines():
        s = line.strip()
        head = None
        if s.startswith("#"):
            head = s.lstrip("#").strip()
        elif s.startswith("**") and s.endswith("**") and len(s) > 4:
            head = s.strip("*").strip()
        if head is not None:
            cur = sec_map.get(head.split("(")[0].strip().lower())   # an unmapped heading (Objectives) is skipped
            seen_heading = True
            continue
        if not seen_heading:
            if s:
                pre.append(s)
            continue
        if cur and s and "|" not in s:
            buf.setdefault(cur, []).append(s)
    return {f: " ".join(ls).strip()[:1200] for f, ls in buf.items()}, " ".join(pre).strip()[:600]


#  W593 (FU-427) — THE TIMELINE VOCABULARY, stated because a parser IS a decision about what counts as a
#  date. Anything not matched here is Unscheduled rather than guessed at. A bare year sorts at month 0,
#  ahead of that year's quarters: it is the less specific claim, and putting a vague phase after a precise
#  one would reorder work on how loosely it was written.
_MONTHS = {m: i for i, m in enumerate(
    ["january", "february", "march", "april", "may", "june",
     "july", "august", "september", "october", "november", "december"], start=1)}


def _phase_sort_key(timeline: str):
    """(year, month) for a timeline this module can place in time, else None."""
    import re as _re
    t = str(timeline or "").strip().lower()
    if not t:
        return None
    m = _re.search(r"\bq([1-4])\b", t)
    y = _re.search(r"\b(20\d\d)\b", t)
    if m and y:
        return (int(y.group(1)), (int(m.group(1)) - 1) * 3 + 1)
    m2 = _re.search(r"\b(20\d\d)-(0[1-9]|1[0-2])\b", t)
    if m2:
        return (int(m2.group(1)), int(m2.group(2)))
    for name, idx in _MONTHS.items():
        if (_re.search(r"\b" + name + r"\b", t) or _re.search(r"\b" + name[:3] + r"\b", t)) and y:
            return (int(y.group(1)), idx)
    if y and _re.fullmatch(r"\W*20\d\d\W*", t):
        return (int(y.group(1)), 0)
    return None


#  W647 (FU-662, ledger v14 R6) - THE GATE SAYS WHERE IT APPLIES. Its refusals told a founder to set a KPI
#  "before listing or exporting"; it is called from the two marketplace listing routes and from nowhere else,
#  so a ship and a repository download went through with no KPI set. The sentence now states its real scope.
#  Whether a ship SHOULD be gated on KPIs is a product decision nobody has taken; this is the wording only.
_KPI_GATE_SCOPE = ("This gate applies to a MARKETPLACE LISTING only: shipping the entity's repository and "
                   "public surfaces, downloading its archive, and delivering or settling a contract between "
                   "entities are not gated by it.")


#  W695 (OWNER RULING 2026-10-13) - THE THREE OBJECTIVES GIVEN AT ESTABLISHMENT ARE DRAFTS, AND A DRAFT DOES NOT
#  GATE. They were written by a template with no measure, no route lets a person set a measure on an objective
#  that exists, and the platform may not invent one - so every entity was refused a listing over three lines
#  nobody had written. A draft is left out of the count in both directions: it does not block a release and it
#  does not count as a measured objective either. Once it carries a measure it is an objective like any other.
#  review 1 of G14 (W1830): read from the one source, never typed again (a second copy here decided what is a draft)
from agentic_core import facts as _facts1830          # noqa: E402
SEEDED_DRAFT_TITLES = _facts1830.SEEDED_OBJECTIVES
SEEDED_DRAFT_SOURCE = "establish_seed"


def is_seeded_draft(o: dict) -> bool:
    """A template objective nobody has given a measure. The second leg recognises the ones seeded before the
    marker existed: a seeded title, no measure, and no source (a journey's own objective names its source)."""
    if str(o.get("kpi") or "").strip() not in ("", _PLATFORM_KPI_PLACEHOLDER):
        return False
    return o.get("draft") is True or (str(o.get("title") or "") in SEEDED_DRAFT_TITLES and not o.get("source"))


def kpi_release_gate(vsb_id: str) -> dict:
    """§17.5 (R5) — may this entity RELEASE? Shape-complete, and it names what is missing.

    The ruling's binding condition: REPORT WHAT IS MISSING, never a bare refusal. Three states, kept
    apart on purpose because they send a founder to three different places:

      · no plan / no objectives recorded  → nothing to measure against yet
      · objectives recorded, some with no KPI → those objectives, by title
      · every objective carries a KPI → released

    A KPI is "set" when the objective's `kpi` field holds non-whitespace text. That is deliberately a
    PRESENCE test and not a judgement about quality: this gate has no instrument for whether a KPI is a
    good one, and pretending otherwise would be the over-claim this phase exists to remove.
    """
    try:
        plan = _load(vsb_id)
    except Exception as _e:                                  # noqa: BLE001 — an unreadable plan is SAID
        return {"ok": False, "reason": "plan_unreadable", "objectives": 0, "missing": [],
                "detail": (f"the business plan for this entity could not be read "
                           f"({_e.__class__.__name__}), so whether its objectives carry KPIs is NOT "
                           f"KNOWN - which is not the same as their being absent")}
    _recorded = [o for o in (plan.get("objectives") or []) if isinstance(o, dict)]
    objectives = [o for o in _recorded if not is_seeded_draft(o)]
    _drafts = len(_recorded) - len(objectives)
    _drafts_said = ((f" {_drafts} draft objective(s) written by the establishment template are not counted: a "
                     f"draft carries no measure, so it neither blocks a release nor counts towards one.")
                    if _drafts else "")
    if not objectives:
        return {"ok": False, "reason": "no_objectives", "objectives": 0, "missing": [],
                "drafts_not_counted": _drafts,
                "detail": ("this entity has no business-plan objectives of its own recorded, so there is "
                           "nothing to measure a release against yet. Add an objective with a KPI on the "
                           "Business Plan before listing." + _drafts_said + " " + _KPI_GATE_SCOPE)}
    #  W638 (FU-600) — THE PLATFORM'S OWN "NOT SET YET" TEXT IS NOT A KPI. The Chief-instruction fallback
    #  writes this placeholder into the KPI position, and a non-empty test read it as a KPI: the gate released
    #  on a sentence saying no KPI existed. Still a presence test for anything a person wrote.
    missing = [{"id": str(o.get("id") or ""), "title": str(o.get("title") or "")[:90]}
               for o in objectives
               if str(o.get("kpi") or "").strip() in ("", _PLATFORM_KPI_PLACEHOLDER)]
    if missing:
        return {"ok": False, "reason": "kpi_not_set", "objectives": len(objectives), "missing": missing,
                "drafts_not_counted": _drafts,
                "detail": ("§17.5 gates release on measurable objectives. "
                           + f"{len(missing)} of {len(objectives)} objective(s) carry no KPI: "
                           + "; ".join(m["title"] or m["id"] for m in missing)
                           + ". Set a KPI on each before listing." + _drafts_said + " " + _KPI_GATE_SCOPE)}
    return {"ok": True, "reason": "kpi_set", "objectives": len(objectives), "missing": [],
            "drafts_not_counted": _drafts,
            "detail": (f"all {len(objectives)} objective(s) carry a KPI. This gate tests PRESENCE, not "
                       f"whether a KPI is a good one - no instrument here judges that." + _drafts_said)}


def _roadmap(plan: Dict[str, Any]) -> Dict[str, Any]:
    """LIVING roadmap — derived from the plan's objectives (the Chief delivers Aims/Mission/Objectives
    via Strategy AND a living Roadmap). Time-phases the objectives, computes per-phase + overall
    progress, the current phase and next milestone. Not persisted — recomputed each read so it stays
    live as objectives progress. Honest: built only from real objectives, never invented."""
    objs = plan.get("objectives", []) or []
    phases: Dict[str, list] = {}
    order: List[str] = []
    _unparsed: List[str] = []
    for o in objs:
        tl = (str(o.get("timeline") or "").strip() or "Unscheduled")
        #  W593 (FU-427, M1 R3.1, Owner ruling 2026-10-05) — A TIMELINE THAT DOES NOT PARSE IS NOT A PHASE.
        #  The order used to be first-appearance and `current` the first incomplete phase in ENTRY order, so
        #  objectives entered Q4 2026, "next review", Q1 2026 reported current_phase "Q4 2026" while the
        #  Q1 2026 objective sat at 0%. Everything unparseable — including the empty timeline, which already
        #  mapped here — goes into the single Unscheduled bucket, which is EXCLUDED from current/next and
        #  COUNTED, because excluding it silently would let the roadmap drop work.
        if tl != "Unscheduled" and _phase_sort_key(tl) is None:
            if tl not in _unparsed:
                _unparsed.append(tl)
            tl = "Unscheduled"
        if tl not in phases:
            phases[tl] = []
            order.append(tl)
        phases[tl].append(o)
    #  parseable phases in TIME order; Unscheduled always last
    order = sorted([t for t in order if t != "Unscheduled"],
                   key=lambda t: _phase_sort_key(t) or (9999, 99)) + \
            (["Unscheduled"] if "Unscheduled" in phases else [])
    phase_list = []
    for tl in order:
        items = phases[tl]
        prog = round(sum(int(i.get("progress_pct") or 0) for i in items) / len(items)) if items else 0
        complete = bool(items) and all((int(i.get("progress_pct") or 0) >= 100) or i.get("status") == "done" for i in items)
        phase_list.append({
            "timeline": tl,
            "progress_pct": prog,
            "complete": complete,
            "count": len(items),
            "objectives": [{"id": i.get("id"), "title": i.get("title"), "progress_pct": i.get("progress_pct", 0),
                            "status": i.get("status"), "kpi": i.get("kpi"), "owner_role": i.get("owner_role")} for i in items],
        })
    overall = round(sum(int(o.get("progress_pct") or 0) for o in objs) / len(objs)) if objs else 0
    #  UNSCHEDULED IS NEVER THE CURRENT PHASE: it is the bucket for objectives whose timeline nobody can
    #  place, so naming it "current" would answer a question about time with a non-answer.
    current = next((p for p in phase_list if not p["complete"] and p["timeline"] != "Unscheduled"), None)
    next_milestone = None
    if current:
        nm = next((o for o in current["objectives"] if int(o.get("progress_pct") or 0) < 100), None)
        if nm:
            next_milestone = {"phase": current["timeline"], "title": nm["title"], "progress_pct": nm.get("progress_pct", 0)}
    return {
        "living": True,
        "phases": phase_list,
        "phase_count": len(phase_list),
        "objective_count": len(objs),
        "overall_progress_pct": overall,
        "current_phase": current["timeline"] if current else None,
        "next_milestone": next_milestone,
        "unscheduled_count": len(phases.get("Unscheduled", []) or []),
        "unparsed_timelines": _unparsed,
        "note": ("Living roadmap derived from the plan's objectives — it updates as objectives progress. "
                 "PHASES ARE IN TIME ORDER, parsed from each objective's timeline (Q1 2026 / 2026 Q1, a "
                 "month and year, 2026-01, or a bare year). A timeline that does not parse is NOT a phase: "
                 "those objectives are listed under Unscheduled, which is excluded from current_phase and "
                 "next_milestone and counted in unscheduled_count — so the roadmap never drops them "
                 "silently, and never claims an unplaceable objective comes next."),
    }


def caller_may_reach(user: dict | None, scope: str) -> bool:
    """WHOSE PLAN IT IS. With authentication off, or for an administrator, every scope is reachable (the
    single-user behaviour, unchanged). Otherwise a scope is reachable only when it is an entity the caller
    owns. The platform's own plan (`workstation`) is the administrator's. A scope that is no entity at all is
    not reachable by an ordinary account: there is nobody it could belong to."""
    #  A handler called directly from code receives the framework's dependency marker in `user`, not a person
    #  (the trap change control documents at its own submit core). On a real request with authentication on the
    #  dependency always yields a person or refuses, so "not a dict" can only mean an in-process call.
    if not _auth_enabled() or not isinstance(user, dict):
        return True
    from agentic_core.auth import owner_ids as _oi3104     # W3104 - a customer entity's plan: its owner, not every admin
    if _oi3104.admin_reach(user, str(scope or ""), "record"):
        #  OWNER RULING 2026-12-27 - another person's entity's plan: may() says so to the asker's tick, which ends
        from agentic_core.org.membership import entity_record as _ent181
        _ent = None if str(scope or "") == "workstation" else _ent181(str(scope or ""))
        if _ent is not None:
            _oi3104.may(user, _ent)
        return True
    if str(scope or "") == "workstation":
        return False
    try:
        from agentic_core.api.vsb import _load_vsb
        from agentic_core.auth import owner_ids as _oi2703     # W2703 - an entity's owner is its account id
        entity = _load_vsb(scope)
    except Exception:                       # noqa: BLE001 - an entity that cannot be read is not shown to be theirs
        return False
    return bool(entity) and _oi2703.may(user, entity)


#  THE COORDINATOR'S DECISION OF 27 DECEMBER 2026, on the Owner's ruling of that day: the Owner's directives, instructions
#  and decisions and the platform's own plan (scope "workstation") reach the Owner and administrators only, on the
#  platform's own model too. Said in one sentence wherever an answer was made without them.
PLATFORM_KEPT = ("The platform's own plan and the Owner's directives, instructions and decisions are for the Owner and "
                 "administrators, so none of that was used here.")


def platform_kept_from(user: dict | None, scope: str) -> str | None:
    """PLATFORM_KEPT when `scope` is no entity's (the platform's own, or a name no entity has) and this caller may not reach
    it, else None. An entity's scope is its own route's to refuse. With sign-in on, nobody is not an administrator."""
    if not _auth_enabled():
        return None
    if isinstance(user, dict) and caller_may_reach(user, scope):
        return None
    if str(scope or "workstation") != "workstation":
        from agentic_core.org.membership import entity_record
        if entity_record(str(scope)) is not None:
            return None
    return PLATFORM_KEPT


def _plan_owner1900(scope) -> str | None:
    """W1900 (the tester-record key) - whose plan it is, for its label: the owner of the entity it is the plan of (None for none)."""
    try:
        from agentic_core.api.vsb import _load_vsb
        entity = _load_vsb(str(scope or ""))
    except Exception:                       # noqa: BLE001 - an entity that cannot be read gives no owner
        return None
    return entity.get("owner_id") if isinstance(entity, dict) else None


def _reach_or_404(user: dict | None, scope: str) -> None:
    """Refused as NOT FOUND, never as forbidden: a 403 would confirm that the plan exists."""
    if not caller_may_reach(user, scope):
        raise HTTPException(status_code=404, detail=f"No plan for {scope}.")
    if isinstance(user, dict) and str(scope or "") != "workstation":      # G186 review 1 - whose words the plan holds
        from agentic_core.api.vsb import entity_for_caller
        entity_for_caller(scope, user)


@router.get("")
async def get_plan(scope: str = "workstation", user: dict | None = Depends(_get_current_user)):
    _reach_or_404(user, scope)
    plan = _load_or_503(scope)
    plan["roadmap"] = _roadmap(plan)   # living, derived — integrated into the plan, not persisted
    return plan


@router.get("/roadmap")
async def get_roadmap(scope: str = "workstation", user: dict | None = Depends(_get_current_user)):
    """The Chief's living delivery roadmap for this scope (time-phased objectives + trajectory)."""
    _reach_or_404(user, scope)
    return _roadmap(_load_or_503(scope))


@router.get("/list")
async def list_plans(user: dict | None = Depends(_get_current_user)):
    _STORE.mkdir(parents=True, exist_ok=True)
    # W488 (refutation) — A PLAN THAT CANNOT BE READ IS LISTED AS UNREADABLE, NEVER DROPPED.
    # The refusal added above covers every scoped route; this one still did its own tolerant read inside
    # `except Exception: pass`, so a present-but-corrupt plan vanished from `plans` AND from `total` —
    # indistinguishable from never having existed, one function below a docstring promising otherwise.
    # A listing is a read-only surface, so it answers 200 with the row marked, and says how many rows
    # it could not read; the counts it reports are only over the plans it actually read.
    plans: List[Dict[str, Any]] = []
    unreadable: List[Dict[str, Any]] = []
    _owner1900: Dict[int, Dict[str, Any]] = {}       # W1900 (the tester-record key) - each readable plan's record, for its label
    for p in sorted(_STORE.glob("*.json")):
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
            if not isinstance(d, dict):
                raise ValueError(f"expected an object, got {type(d).__name__}")
            plans.append({"scope": d.get("scope"), "objectives": len(d.get("objectives", [])),
                          "updated_at": d.get("updated_at"), "readable": True})
            _owner1900[id(plans[-1])] = {**d, "owner_id": d.get("owner_id") or _plan_owner1900(d.get("scope"))}
        except Exception as e:
            row = {"scope": p.stem, "objectives": None, "updated_at": None, "readable": False,
                   "unreadable_reason": f"{type(e).__name__}: {e}",
                   "note": "this plan exists and could not be read whole; nothing was overwritten"}
            plans.append(row)
            unreadable.append(row)
    #  W688 - a person is listed only the plans they may reach; the counts are over what is listed
    plans = [r for r in plans if caller_may_reach(user, str(r.get("scope") or ""))]
    unreadable = [r for r in unreadable if caller_may_reach(user, str(r.get("scope") or ""))]
    from agentic_core.auth.core import labelled as _lb1900, tester_labels as _tl1900, testers_counted as _tc1900
    _labels1900 = _tl1900([_owner1900.get(id(r), {}) for r in plans])
    plans = _lb1900(plans, _labels1900)
    return {"plans": plans, "total": len(plans), **_tc1900(_labels1900), "readable_total": len(plans) - len(unreadable),
            "unreadable_total": len(unreadable),
            "counts_cover": "the plans listed as readable only" if unreadable else "every plan listed"}


_OPENING_FIELDS = ("executive_summary", "concept", "vision", "mission", "strategy")
_PENDING_MARK = "content pending the owned model"      # W450's pending-body marker (genesis._PENDING_BODY)


def _is_unset(value: Any) -> bool:
    """A field with nothing in it, or W450's pending marker — both are 'not yet composed'."""
    return not str(value or "").strip() or str(value).strip().startswith(_PENDING_MARK)


_CADENCE_DERIVED = "cadence_derived"                  # the stamp organism.cadence writes (CADENCE_DERIVED)


def _derived_by_cadence(plan: Dict[str, Any], field: str) -> bool:
    """W705 - the field holds a sentence the planning cadence derived by rule from stored state. Nobody
    composed it, so it is still pending composition and a model's text may replace it."""
    return ((plan.get("provenance") or {}).get("field_sources") or {}).get(field) == _CADENCE_DERIVED


def _awaits_composition(plan: Dict[str, Any], field: str) -> bool:
    return _is_unset(plan.get(field)) or _derived_by_cadence(plan, field)


def _pending_fields(plan: Dict[str, Any]) -> List[str]:
    """body_pending as the plan stands: the seeded pending list (Genesis names design/commercialisation/operations
    too) plus every opening field that is unset or only derived by the cadence — minus any the owner or a model
    has since filled."""
    seeded = [f for f in ((plan.get("provenance") or {}).get("body_pending") or []) if isinstance(f, str)]
    out = [f for f in seeded if f not in _OPENING_FIELDS or _awaits_composition(plan, f)]
    out += [f for f in _OPENING_FIELDS if _awaits_composition(plan, f) and f not in out]
    return out


class SetPlanRequest(BaseModel):
    scope: str = "workstation"
    owner: str = ""                  # W812 (FU-1153) - none named: the plan's own owner, else the configured one
    executive_summary: str = ""      # Chief-owned opening sections (the founder's idea, framed by the Chief)
    concept: str = ""
    vision: str = ""
    mission: str = ""
    strategy: str = ""
    aims: List[str] = []
    clear: List[str] = []            # W471 — fields the owner empties (a set of "" never cleared anything)


@router.post("/set")
async def set_plan(req: SetPlanRequest, user: dict | None = Depends(_get_current_user)):
    """Chief/Board set the plan's constitutional + strategic layers — the owner-edit surface (W471: wired
    from BusinessPlan.tsx; an owner's edit is recorded per field and lifts the field out of 'pending')."""
    _reach_or_404(user, req.scope)
    plan = _load_or_503(req.scope)
    # W505 (P2.6) — the owner is STAMPED, not claimed. This route rewrites the plan's executive summary,
    # vision, mission and strategy and re-stamped `owner` from the request body, with no auth dependency: any
    # authenticated caller could take over the Owner's plan. Inert in single-user mode (the caller's own label
    # is kept), server-side with auth on.
    #  W812 (FU-1153) - a request naming no owner leaves the plan's own; a plan with none takes the configured owner
    from agentic_core.config import single_user_owner as _suo812
    _owner = _request_owner_id(user, req.owner or plan.get("owner") or _suo812()["owner_id"])
    plan.update({"owner": _owner,
                 "owner_source": ("the authenticated principal (a client-supplied owner is not trusted while "
                                  "auth is enabled)" if _auth_enabled() else
                                  "the caller's own label — single-user mode has no principal to stamp" if req.owner
                                  else "the request named no owner, so the plan keeps the owner it has (a plan with "
                                       "none takes " + _suo812()["basis"] + ")")})
    ts = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    edits = plan.setdefault("owner_edits", {})
    # WHO edited, beside WHEN. The per-field trail recorded a timestamp and nothing about the principal, so
    # a plan could not show whose edit each field carries.
    by = plan.setdefault("owner_edits_by", {})
    for f in _OPENING_FIELDS:
        v = (getattr(req, f) or "").strip()
        if v and v.lower().startswith(_PENDING_MARK):
            raise HTTPException(status_code=422, detail=f"{f}: the floor's pending marker is not an owner's edit")
        if f in req.clear:
            if plan.get(f):                          # clearing what was there is an edit; clearing nothing is not
                plan[f] = ""
                edits[f] = ts
                by[f] = _owner
        elif v and v != (plan.get(f) or ""):         # (refutation) only a CHANGED value is an owner's edit
            plan[f] = v
            edits[f] = ts
            by[f] = _owner
    if req.aims:
        plan["aims"] = req.aims
    #  W644 (FU-628) - THE PLAN'S CONCEPT IS THE ENTITY'S CONCEPT. Editing the concept here lifted it out of
    #  the PLAN's pending list while the ENTITY kept saying it awaited the owned model. When this scope is a
    #  generated entity and the concept was set in THIS call, the entity is told by the same function the
    #  concept route uses. Best-effort: a plan edit is never lost to an entity that cannot be read.
    if edits.get("concept") == ts and not _is_unset(plan.get("concept")):
        try:
            from agentic_core.api import vsb as _vsb_mod
            _ent = _vsb_mod._load_vsb(req.scope)
            if _ent:
                _bp = _ent.get("genesis_blueprint") if isinstance(_ent.get("genesis_blueprint"), dict) else {}
                _ent["genesis_blueprint"] = dict(_bp, concept=plan["concept"])
                _ent["concept_source"] = "founder"
                _vsb_mod.founder_wrote_section(_ent, "concept", plan["concept"])
                _vsb_mod._save_vsb(_ent)
                _vsb_mod.mark_repo_stale(_ent["vsb_id"], "the Owner edited the plan's concept after this body was shipped")
        except Exception as _exc:
            plan["entity_sync_error"] = f"the entity record was not updated with this concept: {_exc.__class__.__name__}"
    prov = plan.get("provenance")
    if isinstance(prov, dict):
        prov["body_pending"] = _pending_fields(plan)
        #  W644 (FU-632, ledger v14 R2) - AN EDIT CHANGES WHO WROTE THE FIELD, AND THE PLAN SAYS SO. The
        #  provenance was stamped once, at establishment: a founder who then wrote their own concept still
        #  read "The concept field holds the platform's own pending-body text ... composed by nobody" on
        #  the page, the Board Pack and the shipped plan. Every opening field the Owner has edited is theirs;
        #  the rest stay what establishment recorded; the sentence is recomputed from the two lists.
        #  What establishment templated is kept as its own list, set once: the sentence is recomputed from it
        #  on EVERY edit, so clearing a field the Owner had written does not leave "the Owner wrote" behind.
        _birth = prov.setdefault("templated_at_establishment", list(prov.get("templated_fields") or []))
        _touched = [f for f in _OPENING_FIELDS if f in edits]
        _edited = [f for f in _touched if not _is_unset(plan.get(f))]
        _cleared = [f for f in _touched if f not in _edited]
        if _touched:
            _fs = dict(prov.get("field_sources") or {})
            for f in _edited:
                _fs[f] = "owner_supplied"
            for f in _cleared:
                _fs[f] = "cleared_by_owner"
            prov["field_sources"] = _fs
            _note_opening(prov)          # W655 - the list and the sentence are DERIVED, from every edit so far
    _save(plan)
    return plan


def _note_opening(prov: dict) -> None:
    """W655 - who wrote each opening field, said ONCE and derived from `field_sources`, for both writers.

    The sentence used to be composed inside the Owner-edit path from the fields touched in THAT edit, so a
    second edit forgot the first: the earlier field went back onto the template list while `field_sources`
    still called it the Owner's. And a model's write updated nothing. Mutates `prov`."""
    fs = prov.get("field_sources") or {}
    birth = prov.setdefault("templated_at_establishment", list(prov.get("templated_fields") or []))

    def _of(source: str) -> list:
        return [f for f in _OPENING_FIELDS if fs.get(f) == source]
    owner, cleared, model = _of("owner_supplied"), _of("cleared_by_owner"), _of("model_composed")
    derived = _of(_CADENCE_DERIVED)
    #  a field establishment templated is still a template only while nothing has written it since
    still = [f for f in birth if fs.get(f, "establish_template") == "establish_template"]
    prov["templated_fields"] = still
    gen = prov.get("generation") or {}
    prov["opening_written_by"] = (
        #  `owner_supplied` is stamped at establishment too (a field the request carried), so the sentence
        #  does not say every one of these was edited afterwards - only that a later edit is dated.
        (f"The Owner wrote: {', '.join(owner)} (supplied at establishment or edited since; each later "
         f"edit is dated in owner_edits). " if owner else "")
        + (f"Cleared by the Owner and now empty: {', '.join(cleared)}. " if cleared else "")
        + (f"Composed by a model ({gen.get('served_by') or 'not recorded'}"
           f"{', ' + str(gen.get('generated_at')) if gen.get('generated_at') else ''}), not by the Owner and "
           f"not a template: {', '.join(model)}. " if model else "")
        + (f"Derived by the planning cadence from the plan's stored state - a rule's sentence, composed by "
           f"nobody and still awaiting composition: {', '.join(derived)}. " if derived else "")
        + (f"Still code templates filled from the establish request, not the Chief and not a model: "
           f"{', '.join(still)}." if still else
           "No opening field is a code template any longer."))


class ObjectiveRequest(BaseModel):
    scope: str = "workstation"
    title: str
    kpi: str = ""
    timeline: str = ""               # e.g. "Q3 2026", "30 days"
    owner_role: str = "AI CEO"       # delegated tier


@router.post("/objective")
async def add_objective(req: ObjectiveRequest, user: dict | None = Depends(_get_current_user)):
    _reach_or_404(user, req.scope)
    plan = _load_or_503(req.scope)
    obj = {
        "id": f"obj-{uuid.uuid4().hex[:8]}",
        "title": req.title, "kpi": req.kpi, "timeline": req.timeline,
        "owner_role": req.owner_role, "progress_pct": 0, "status": "planned",
        "reviews": [], "created_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }
    plan["objectives"].append(obj)
    _save(plan)
    return obj


class ReviewRequest(BaseModel):
    scope: str = "workstation"
    progress_pct: int = 0
    note: str = ""
    status: str = "in_progress"      # planned | in_progress | done | blocked


@router.post("/objective/{oid}/review")
async def review_objective(oid: str, req: ReviewRequest, user: dict | None = Depends(_get_current_user)):
    _reach_or_404(user, req.scope)
    plan = _load_or_503(req.scope)
    for obj in plan["objectives"]:
        if obj["id"] == oid:
            obj["progress_pct"] = max(0, min(100, req.progress_pct))
            obj["status"] = req.status
            obj["reviews"].append({"at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                                   "progress_pct": obj["progress_pct"], "note": req.note,
                                   "status": req.status})
            _save(plan)
            return obj
    raise HTTPException(status_code=404, detail=f"Objective {oid} not found in {req.scope}.")


class OrchestrateRequest(BaseModel):
    scope: str = "workstation"


@router.post("/objective/{oid}/orchestrate")
async def orchestrate_objective(oid: str, req: OrchestrateRequest, user: dict | None = Depends(_get_current_user)):
    """The Chief delivers an objective via the autonomous in-house workflow TREE — grounded in the VSB +
    plan, governed (VBS QMS/DCMS · validation · minimax · swarm consensus · biomimetic signal) and sealed
    into the UEG provenance chain. The run is recorded as an auditable review on the objective."""
    _reach_or_404(user, req.scope)
    plan = _load_or_503(req.scope)
    obj = next((o for o in plan["objectives"] if o["id"] == oid), None)
    if not obj:
        raise HTTPException(status_code=404, detail=f"Objective {oid} not found in {req.scope}.")

    # W452 (P1.4) — when the scope is a VSB, its Mode 3 review gates are consulted BEFORE the tree
    # runs (outside the grounding try/except below, which swallows exceptions by design).
    try:
        from agentic_core.api.vsb import _load_vsb as _gate_load
        _gated_vsb = _gate_load(req.scope)
    except Exception:
        _gated_vsb = None
    if _gated_vsb:
        from agentic_core.api.vsb import _refuse_gated
        _refuse_gated(_gated_vsb, "orchestrate")

    # Ground the run in the live VSB entity (when the scope is a generated VSB) + the plan's strategy.
    grounding = ""
    try:
        from agentic_core.api.vsb import _load_vsb
        v = _load_vsb(req.scope)
        if v:
            grounding = (f"VSB: {v.get('name')} (domain {v.get('domain')}, stage {v.get('stage')}); "
                         f"mission: {str(v.get('challenge', ''))[:160]}. ")
    except Exception:
        pass
    goal = (f"Deliver this objective: {obj['title']}."
            + (f" KPI: {obj['kpi']}." if obj.get("kpi") else "")
            + (f" Timeline: {obj['timeline']}." if obj.get("timeline") else ""))
    context = grounding + (f"Plan mission: {str(plan.get('mission', ''))[:200]}. "
                           f"Strategy: {str(plan.get('strategy', ''))[:200]}.")

    from agentic_core.ai import gateway as _w2909_gateway
    from agentic_core.api.ueg import account_to_stamp
    #  W1705 - the run's ledger event carries the goal (the objective's title): written under the signed-in account
    #  W1753 (M27; W1508's row, part 1) - the run declares by the one rule over its scope's entity (a record that cannot be
    #  read keeps it on the platform) and what it sends (data_class.by_rule); the platform's own plan names no entity
    from agentic_core.ai import data_class as _dc1753
    from agentic_core.ai import forecast_rule as _fr3037
    #  G149 (FU-3037) - the objective's own words are the ask: the forecast-figure rule reads them at the one point
    with _dc1753.by_rule([_dc1753.entity_domain(req.scope)], goal, context), _fr3037.asking(
            obj["title"], obj.get("kpi"), obj.get("timeline")):
        #  W2909 - the tree goes through the gate
        tree = await _w2909_gateway.governed("orchestrate_tree", "business-plan-tree", goal, context=context,
                                             account=account_to_stamp(user if isinstance(user, dict) else None))
    #  W2909 - a tree the policy gate refused, or whose output it could not check, delivers nothing: no review is
    #  written onto the objective, its status does not move, and the reply says so
    if tree.get("refused") or tree.get("trusted") is False:
        return {"objective_id": oid, "goal": goal, "grounded_in": req.scope, "status": obj.get("status"),
                "status_advanced": False, "refused": True, "review_recorded": False,
                "final": tree.get("final"), "governance_checkpoint": tree.get("governance_checkpoint")}

    decision = (tree.get("decision") or {}).get("recommendation")
    consensus = (tree.get("consensus") or {}).get("choice")
    # W437: the signal payload's key is supra_threshold (the old `propagated` was deleted with the
    # fabricated latency it travelled with) — and a MISSING signal_response must record null, not a
    # confident False (a determination nothing computed)
    _signal = tree.get("signal_response") or {}
    supra = bool(_signal["supra_threshold"]) if "supra_threshold" in _signal else None

    # §5 loop closure (W266) — delivery MOVES the living plan: a GENUINELY governed successful run
    # (the real QMS gate passed) advances a 'planned' objective to 'in_progress'. Never auto-'done'
    # (completion stays an Owner decision); a failed/ungoverned run leaves the status untouched.
    qms_passed = (tree.get("governance") or {}).get("qms_passed") is True   # W449: None (not assessable) never advances
    status_advanced = False
    if qms_passed and obj.get("status") == "planned":
        obj["status"] = "in_progress"
        status_advanced = True

    review = {
        "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "progress_pct": obj.get("progress_pct", 0), "status": obj.get("status", "in_progress"),
        "note": (f"Chief workflow-tree delivery — decision={decision}, consensus={consensus}, "
                 f"signal={'not computed' if supra is None else 'supra-threshold' if supra else 'sub-threshold'}, "
                 f"nodes={tree.get('node_count')}"),
        "orchestration": {
            "decision": decision, "consensus": consensus,
            "qms_passed": (tree.get("governance") or {}).get("qms_passed"),
            "signal_supra_threshold": supra, "node_count": tree.get("node_count"),
            "ueg_hash": tree.get("ueg_hash"),
        },
    }
    obj.setdefault("reviews", []).append(review)
    _save(plan)

    try:
        from agentic_core.organism.biobus import biobus
        biobus.fire_signal("cognitive", "business_plan.orchestrate",
                           f"{req.scope}: Chief delivered '{obj['title'][:40]}' via tree ({decision})", 0.7)
    except Exception:
        pass

    return {"objective_id": oid, "goal": goal, "grounded_in": req.scope,
            "status": obj.get("status"), "status_advanced": status_advanced,
            # W490 (sweep S1.4, C7) — this whitelist STRIPPED the per-node served_by trace the
            # orchestrator builds, so no surface could say that every node of the "Chief workflow-tree"
            # was composed by the deterministic floor: the page showed `final` as a delivered decision
            # with nothing to distinguish it from model reasoning. The trace travels now (without each
            # node's output, which would bloat the payload), and so does any_external.
            "tree": {"node_count": tree.get("node_count"), "decision": tree.get("decision"),
                     "consensus": tree.get("consensus"), "governance": tree.get("governance"),
                     "validation": tree.get("validation"), "signal_response": tree.get("signal_response"),
                     "ueg_hash": tree.get("ueg_hash"), "final": tree.get("final"),
                     "nodes": [{"id": n.get("id"), "role": n.get("role"),
                                "served_by": n.get("served_by"), "is_external": n.get("is_external"),
                                **_reply_evidence(n.get("served_by"))}
                               for n in (tree.get("nodes") or [])],
                     "any_external": tree.get("any_external")}}


def _chief_grounding(scope: str, plan: Dict[str, Any]) -> str:
    """W627 (FU-525) - what the Chief drafts FROM. For a VSB that is the founder's own description, not
    Workstation's vision: every scope was handed the same fixed Workstation sentence, so a VSB's opening would
    have been drafted about the platform. The platform's own plan keeps the Owner's vision."""
    if scope == "workstation":
        return ("Owner vision: AI-mediate working for any user — Concept→Design→Delivery — generating living "
                "VSB IDBO entities; one self-running living organism.\n")
    ent: Dict[str, Any] = {}
    try:
        from agentic_core.api.vsb import _load_vsb
        ent = _load_vsb(scope) or {}
    except Exception:                                        # noqa: BLE001 - an unread entity is SAID below
        ent = {}
    lines = []
    for label, val in (("Founder's description", ent.get("problem") or ent.get("challenge")),
                       ("Founder's concept", ent.get("concept")), ("Design", ent.get("design")),
                       ("Commercialisation", ent.get("commercialisation"))):
        v = str(val or "").strip()
        if v:
            lines.append(f"{label}: {v[:600]}")
    for key, label in (("executive_summary", "Current executive summary"), ("concept", "Current concept")):
        v = str(plan.get(key) or "").strip()
        if v and _PENDING_MARK not in v:
            lines.append(f"{label}: {v[:400]}")
    if not lines:
        lines.append("Founder's description: NOT RECORDED for this entity - draft nothing that claims to "
                     "know what it is")
    return "\n".join(lines) + "\n"


class GenerateRequest(BaseModel):
    scope: str = "workstation"
    context: str = ""


@router.post("/generate")
async def generate_plan(req: GenerateRequest, user: dict | None = Depends(_get_current_user)):
    """Chief-mediated AI generation/refresh of the living business plan from org state + vision."""
    _reach_or_404(user, req.scope)
    #  W1744 (M18; FU-1906 part b) - THE SCREEN AT THIS DOOR, before anything is composed or stored
    from agentic_core.legal import specialist as _sp1744
    _sp1744.refuse_at_door("this business plan", "business_plan", ("the context", req.context))
    plan = _load_or_503(req.scope)
    # Ground in the live vision realisation where available.
    realisation = None
    try:
        from agentic_core.api.transformation import _realise
        realisation = _realise().get("overall_realisation")
    except Exception:
        pass
    prompt = (
        # W492 (refutation) - telling the model it IS a trained twin shapes text a user then reads
        "You are the Chief of the Board (the Owner's standing charter — you hold no trained model of "
        "them; represent only what the Owner has actually stated) drafting/refreshing the LIVING "
        f"business plan for scope '{req.scope}'.\n\n"
        + _chief_grounding(req.scope, plan)
        #  ledger v17 (FU-949) - the figure is API surface coverage (transformation.py names it so in `measure`);
        #  the Chief's model was handed it under a name that says the vision is that far delivered.
        + (f"API surface coverage (pillar routers mounted and stores non-empty; this is NOT delivery and "
           f"NOT a measure of how far the vision is delivered): {int(realisation*100)}%\n"
           if realisation is not None else "")
        #  W705 - the cadence's derived sentence was handed to the model as "Existing strategy", so the Chief
        #  was asked to refresh a strategy nobody had written. It is handed over as what it is.
        + ((f"A sentence the planning cadence derived from stored state (NOT a strategy anyone composed - do "
            f"not treat it as one): {plan.get('strategy','')[:300]}\n"
            if _derived_by_cadence(plan, "strategy") else
            f"Existing strategy: {plan.get('strategy','')[:300]}\n") if plan.get("strategy") else "")
        + (f"Owner context: {req.context}\n" if req.context else "")
        + "\nProduce these sections, each under its own '## ' heading:\n"
        "## Executive Summary (2-3 sentences)\n## Concept (2-3 sentences)\n## Vision (one line)\n"
        "## Mission (one line)\n## Strategy (3-4 sentences)\n"
        "## Objectives (4-6, each: TITLE | KPI | TIMELINE | OWNER_ROLE)"
        + NO_FIGURES
    )
    # W471 (P1.14, ledger R3.3) — the Chief's draft carries its PROVENANCE. On the native floor the "draft"
    # is prompt echo that ignores the founder's words (the floor keyed on the prompt's preamble), so nothing
    # is written to the plan from it: the floor's output is kept as chief_draft with its marker, the fields
    # stay pending the owned model, and the answer says so. A model-served draft fills EMPTY fields only —
    # never an owner's words on a refresh — and its preamble is kept as provenance, not dropped.
    # W488 (refutation) — augment=False here too. This is the SAME Chief-of-the-Board twin the round
    # fixed in board.py, twenty lines below the strict read it added — and this one PERSISTS its output
    # into the Owner's living plan (fields + objectives). With recall injected, another request's
    # content could be written into the plan as the founder's own words. The apex reads the Owner's
    # words and nothing else, on every path that speaks for the Chief.
    try:
        #  W687 (found by the build server) - this route now has a caller in scope, so the call says whose request
        #  it is; a call from code, with no person, is stamped as before
        _owner_id = _request_owner_id(user if isinstance(user, dict) else None)
        #  W1753 (M27; W1508's row, part 1) - THE PLAN DECLARES BY THE ONE RULE over its scope's entity and what it sends
        from agentic_core.ai import data_class as _dc1753
        with _dc1753.by_rule([_dc1753.entity_domain(req.scope)], prompt):
            meta = await gateway.query_meta(prompt, agent="business_plan_chief", augment=False, owner_id=_owner_id,
                                            user_text=(req.context or None))
    except Exception as e:
        meta = {**_reply_evidence(), "output": f"[business_plan_chief unavailable: {e}]", "served_by": "unavailable", "is_external": False}
    draft = str(meta.get("output") or "")
    sb = str(meta.get("served_by") or "native")
    sections, preamble = parse_chief_draft(draft)
    ts = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    written: List[str] = []
    added = 0
    if sb in ("native", "unavailable"):
        reason = ("structured floor — not model analysis; nothing was written to the plan (the fields stay "
                  "pending the owned model; the owner can set them)" if sb == "native"
                  else "the owned model was unavailable; nothing was written to the plan")
    else:
        for field, text in sections.items():
            if text and _awaits_composition(plan, field):    # empty, W450's marker, or the cadence's derived sentence — never an owner's words
                plan[field] = text
                written.append(field)
                (plan.get("owner_edits") or {}).pop(field, None)   # a model's text is not an owner's edit
        # Parse objectives from the draft (TITLE | KPI | TIMELINE | OWNER_ROLE lines) — shared helper
        # so the Board's chief_instruct delegation lands objectives the same way (§5 apex closure, W265).
        new_objs = parse_objective_lines(draft)
        plan["objectives"].extend(new_objs)
        added = len(new_objs)
        reason = "" if written or added else (
            "the owned model served a draft but nothing was written — no recognised section met a field still "
            "unset (edit or clear a field to let the model fill it)" if sections else
            "the owned model's draft carried no recognised '## Section' headings — nothing was written")
    plan["chief_draft"] = draft
    # (refutation) MERGE into the plan's provenance: Genesis' name_source and seeded pending list stay; the
    # opening's served_by describes who wrote what is on screen, so it moves only when this generation wrote
    prov = dict(plan.get("provenance") or {})
    prov["generation"] = {**_reply_evidence(sb), "served_by": sb, "any_external": bool(meta.get("is_external")), "generated_at": ts,
                          "preamble": preamble, "written": written, "objectives_added": added, "reason": reason}
    if written:
        prov["served_by"] = {sb: 1}
        prov["any_external"] = bool(meta.get("is_external"))
        #  W655 (FU-680) - A MODEL WROTE THESE, and the opening says so: neither a template nor the Owner's
        _fs = dict(prov.get("field_sources") or {})
        for f in written:
            if f in _OPENING_FIELDS:
                _fs[f] = "model_composed"
        prov["field_sources"] = _fs
        _note_opening(prov)
    prov["preamble"] = preamble                                # the floor's marker / the model's lead-in, kept
    prov["written"] = written
    prov["body_pending"] = _pending_fields(dict(plan, provenance=prov))
    plan["provenance"] = prov
    _save(plan)

    try:
        from agentic_core.organism.biobus import biobus
        biobus.fire_signal("cognitive", "business_plan.generate",
                           f"{req.scope}: +{added} objectives, {len(written)} field(s) written ({sb})", 0.7)
    except Exception:
        pass

    return {**_reply_evidence(sb), "scope": req.scope, "chief_draft": draft, "objectives_added": added, "written": written,
            "served_by": sb, "reason": reason, "provenance": plan["provenance"], "plan": plan}


@router.get("/progress")
async def progress(scope: str = "workstation", user: dict | None = Depends(_get_current_user)):
    _reach_or_404(user, scope)
    plan = _load_or_503(scope)
    objs = plan["objectives"]
    if not objs:
        return {"scope": scope, "objectives": 0, "overall_progress": 0, "by_status": {}}
    by_status: Dict[str, int] = {}
    for o in objs:
        by_status[o["status"]] = by_status.get(o["status"], 0) + 1
    overall = round(sum(o.get("progress_pct", 0) for o in objs) / len(objs), 1)
    return {"scope": scope, "objectives": len(objs), "overall_progress": overall,
            "by_status": by_status, "owner": plan.get("owner"),
            "objectives_detail": [{"id": o["id"], "title": o["title"], "kpi": o["kpi"],
                                   "timeline": o["timeline"], "owner_role": o["owner_role"],
                                   "progress_pct": o["progress_pct"], "status": o["status"]} for o in objs]}


# ══════════════════════════════════════════════════════════════════════════════════════════════════════════
#  W726 (OWNER RULING 2026-10-14) - ONE ACTION ENTERS THE OWNER'S RATIFIED PLAN. The Owner ratified a business
#  plan document; entering it section by section through the edit form is one long copy. This reads the
#  ratified document, shows exactly what would be entered, and enters it on one action of the Owner's - and
#  the record says that is what happened. It refuses while sign-in is off: with no principal, "who pressed
#  this" would be a label the caller typed.
# ══════════════════════════════════════════════════════════════════════════════════════════════════════════
_REPO_ROOT = Path(__file__).resolve().parents[2]
RATIFIED_SCOPE = "workstation"


def _may_enter_ratified(user: Any, shown: Dict[str, Any]) -> tuple:
    if shown.get("document_faults"):
        return False, "the document cannot be entered: " + "; ".join(shown["document_faults"])
    if not _auth_enabled():
        return False, ("sign-in is off, so nobody can be recorded as having entered this. Nothing is written "
                       "until sign-in is on")
    if not isinstance(user, dict) or user.get("role") != "admin":
        return False, "only the platform's administrator may enter the platform's own plan"
    return True, None


class EnterRatifiedRequest(BaseModel):
    sha256: str


@router.get("/ratified/preview")
def ratified_preview(user: dict | None = Depends(_get_current_user)):
    """What the Owner's ratified plan document would enter, field by field. Writes nothing."""
    from agentic_core.api import ratified_plan as _rp
    _reach_or_404(user, RATIFIED_SCOPE)
    shown = _rp.preview(_REPO_ROOT)
    can, why = _may_enter_ratified(user, shown)
    plan = _load_or_503(RATIFIED_SCOPE)
    stamp = plan.get("entered_from_ratified_document")
    edited = ([f for f in shown["fields"] if (plan.get(f) or "").strip() != shown["fields"][f].strip()]
              if isinstance(stamp, dict) and stamp.get("sha256") == shown["sha256"] else None)
    return {**shown, "scope": RATIFIED_SCOPE, "can_enter": can, "cannot_because": why,
            "already_entered": stamp,
            **({"edited_since": edited,
                "edited_since_basis": "fields whose text now differs from the document's, compared at this read"}
               if edited is not None else {})}


@router.post("/ratified/enter")
async def ratified_enter(req: EnterRatifiedRequest, user: dict | None = Depends(_get_current_user)):
    """Enter the ratified document into the platform's own plan, on one action of the Owner's."""
    from agentic_core.api import ratified_plan as _rp
    _reach_or_404(user, RATIFIED_SCOPE)
    shown = _rp.preview(_REPO_ROOT)
    can, why = _may_enter_ratified(user, shown)
    if not can:
        raise HTTPException(status_code=409, detail=f"Nothing was entered: {why}.")
    if req.sha256 != shown["sha256"]:
        raise HTTPException(status_code=409, detail=(
            "Nothing was entered: the document has changed since the preview you were shown. Read the "
            "preview again and confirm that one."))
    await set_plan(SetPlanRequest(scope=RATIFIED_SCOPE, owner=str(user.get("username") or ""),
                                  aims=list(shown["aims"]), **shown["fields"]), user)
    plan = _load_or_503(RATIFIED_SCOPE)
    have = {(o.get("title"), o.get("source")) for o in plan.get("objectives") or []}
    added = 0
    for o in shown["objectives"]:
        if (o["title"], o["source"]) in have:
            continue                                   # entering twice adds nothing twice
        plan.setdefault("objectives", []).append({
            "id": f"obj-{uuid.uuid4().hex[:8]}", "title": o["title"], "kpi": o["kpi"], "timeline": o["timeline"],
            "owner_role": o["owner_role"], "progress_pct": 0, "status": "planned", "reviews": [],
            "source": o["source"], "plan_item": o["plan_item"], "measure_as_ratified": o["measure_as_ratified"],
            "created_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())})
        added += 1
    ts = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    first = plan.get("entered_from_ratified_document") if isinstance(plan.get("entered_from_ratified_document"), dict) else None
    plan["entered_from_ratified_document"] = {
        "document": shown["document"], "sha256": shown["sha256"], "ratified_on": shown["ratified_on"],
        "changed_since_ratification": shown["changed_since"],
        #  W1193c: every change since ratification, oldest first, beside the latest (kept for its shape)
        "changes_since_ratification": shown["changes"],
        "entered_at": (first or {}).get("entered_at") if (first or {}).get("sha256") == shown["sha256"] else ts,
        "entered_by": plan.get("owner"), "by_verified": True,
        "basis": (f"ratified by the Owner on {shown['ratified_on']}; entered from that document by one action "
                  f"of the Owner's, on the Owner's instruction of 2026-10-14. The text was not typed field by "
                  f"field"),
        "not_entered": list(shown["not_entered"]), "canvas": shown["canvas"]}
    _save(plan)
    return {"entered": True, "objectives_added": added, "stamp": plan["entered_from_ratified_document"],
            "fields": {f: plan.get(f) for f in shown["fields"]}, "aims": plan.get("aims")}
