"""
Living Plan API — the self-updating, current-state-aware spine of the Design &
Development Action Plan (docs/WORKSTATION_IDBO_LIVING_PLAN.md).

This makes the plan *living*: `/state` introspects the running organism for a
grounded, never-stale current-state snapshot; `/plan` exposes the vision pillars,
phases, and an adherence scorecard so the Owner (and any agent) can monitor
understanding, progress, and vision-alignment programmatically.

  GET  /api/v1/plan          — vision pillars, phases (immediate/short/long), adherence scorecard
  GET  /api/v1/plan/state    — grounded current-state snapshot (auto-introspected, live)
  GET  /api/v1/plan/followups — the follow-up register: found-but-not-done work, scheduled in plan order (W462), and
                                the delivery plan's live state — PLAN NOW and the routes (W469)
"""
from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any, Dict, List

from fastapi import APIRouter, Depends
from agentic_core.auth.core import get_current_user   # W1077

router = APIRouter(prefix="/api/v1/plan", tags=["living-plan"])

_DOC = "docs/WORKSTATION_IDBO_LIVING_PLAN.md"

# Vision pillars + adherence (mirrors §7 of the living plan; the doc is source-of-truth,
# this exposes it queryably). status: strong | partial | not_yet
# Reconciled 2026-09-02 (W435). "Keep in lockstep" is no longer a comment asking nicely — the
# lockstep is ENFORCED by test_w435_plan_api_mirrors_the_doc_scorecard, which reads the doc's §7
# glyphs and fails on divergence. This mirror sat wrong for a day the moment the doc moved.
#
# Re-scored 2026-09-05 (W446) from VISION_FIDELITY_LEDGER.md v3 — a fresh six-region audit against a
# HEAD-booted backend, every finding refuted. Honestly DOWN: pillars 3, 5, 7, 8 and the Chief moved
# to "partial" because the audit found what a user meets first — the Living Organisation hub's
# DEFAULT tab is a detached Ollama roleplay outside the native fabric; every autonomy flag is OFF
# and stays OFF (genome generation 0, reflex arcs 0, immune defence uncalled); the GaaS gate covers
# 8 of 57 API modules and Change Control's tiers are prose; two biomimetic layers are vouched for by
# unwired files; the Chief is a values sentence plus recent instructions with 0 twin models. The
# doc's §7 rows carry the evidence; the delivery plan (FABLE_DELIVERY_PROMPT.md v11 rev 2) carries
# the work. These move back up only when the re-run audit says so.
_PILLARS: List[Dict[str, str]] = [
    # W434/W435/W446 — ◐: the journey runs end-to-end and discloses the floor (W436), but the
    # shipped VSB body presents floor scaffold as the enterprise's concept and the shared §10 gate
    # certifies it (ledger R2/R1); Mode 3 gates gate nothing; §4.6 Develop has no stage.
    {"pillar": "AI-mediated end-to-end Concept→Design→Delivery", "status": "partial"},
    {"pillar": "Generate a living Enterprise IDBO (VSB) for the user", "status": "strong"},
    # W446 — ◐: the full-hierarchy cascade is real, but the hub's default tab bypasses the fabric
    # (R3.0), review gates are advisory (R3.1), Board deliberation is API-only (R3.4).
    {"pillar": "VSB org (Board→AI CEO→C-Suite→CoE→BTO) curates work", "status": "partial"},
    # W446 — ◐ (R3.4/R3.8): founder_profile is a constant values string + the last five
    # instructions; /api/v1/twin/models holds 0 models; nothing invokes the Chief unprompted.
    {"pillar": ("Chief = the Owner's digital twin as a ROLE (apex, arms-length) — a standing charter "
                "plus the last instructions; no twin MODEL is trained (Mode 2 planned, P3.4)"),
     "status": "partial"},
    {"pillar": "Reconfigurable, combinable resource fabric — compositions run their REAL engines", "status": "strong"},
    # W446 — ◐ (R6.7/R4.6/R6.1/R6.5): autonomy flags default OFF and persist OFF; reflex arcs 0;
    # immune-reconfigure has no caller; the survival instinct keys off a non-depleting simulator.
    {"pillar": "One self-running, self-healing, self-improving organism", "status": "partial"},
    {"pillar": "Synthesis Lab — any/all content output types", "status": "partial"},
    # W446 — ◐ (R6.0/R3.2/R1.1/R1.3): GaaS gate on 8/57 modules; CCA tiers unenforced, no auth;
    # the Constitutional compliance row never reads the subject; a FAIL ships an unmarked export.
    {"pillar": "Constitutional governance throughout (gaas.v5 + UEG; governed economy)", "status": "partial"},
    # W446 — ◐ (R4.5/R4.6/R6.1): Cardiovascular = CPU-idle relabelled, Endocrine = an unimported
    # PID file (the W434 quality note vouching for them is itself the overclaim); reflex arcs
    # cannot fire; the §8→§12 survival instinct is a dead branch.
    {"pillar": "Biomimetic mediation (biology/biogeo-physical)", "status": "partial"},
    {"pillar": "Foundational values (integrity, halal, stewardship)", "status": "strong"},
]

_PHASES: Dict[str, List[str]] = {
    "immediate": [
        "gaas.v5 constitutional engine (done)",
        "Genesis journey + /establish living VSB (done)",
        "Sovereign Evolution Office (done)",
        "Resource Fabric (done)",
        # W492 (refutation) - "(done)" was claimed for a twin that is not trained; the BOARD is done,
        # the twin model is not.
        "Board of Directors — Chief as the Owner's standing charter (done; no twin model trained)",
        "Living Plan + Plan API (done)",
    ],
    "short": [
        "Resource compositions executable — every composed resource runs its REAL engine (done, W199–W250)",
        "Synthesis Lab explicit multi-output selection — 15 output types (done)",
        "Scheduled autonomy — circadian heartbeat runs evolution + living-VSB economy (done; governed W249)",
        "Stream /establish through the full vsb/spawn cascade (SSE) (done, W255 — POST /api/v1/genesis/establish/stream)",
        "Absorb the v191 evolution fragment under the Sovereign Evolution Office (done, W261 — the /api/v191 mount stays as an unreached legacy namespace with no frontend caller; retire-or-keep is a scatter decision)",
    ],
    "long": [
        "Per-VSB living lifecycle — Board+Chief+economy+plan on every generated VSB (done, W248)",
        "Forge ⇄ Build-to-Order ⇄ Catalogue wired to the Resource Fabric (done, W246)",
        "Cross-VSB federation & marketplace (partial — in-instance contracts/transfers/marketplace live; cross-instance honestly simulated by Owner decision, vision §18-E)",
        "User isolation (the §17.5 invariant) on business routers (partial — open on the control perimeter: heartbeat, genome, organism-status, sovereign-evolution, board, change-control, business-plan, swarm; delivery plan P2.6)",
        "Digital-twin pre-validation in Change Control (HIGH/CRITICAL) (done, W253 — health-gate fallback when no twin model; P1.11)",
        "Persistence hardening (partial — store_lock + atomic writes across the ledger/revenue/transfer/fund/venture/UEG/living-registry stores, the registry's last unserialised writers closed in W463, the owner-payments store and the service-contract store (claimed settles under a persisted transfer id) in W465; DB Owner-gated), GaaS YAML genome activation",
        "The whole-vision delivery plan — FABLE_DELIVERY_PROMPT.md v11 rev 2: P1 truth → P2 reach/disclosure → P3 capability → P4 Owner switches",
    ],
}


@router.get("")
async def get_plan():
    strong = sum(1 for p in _PILLARS if p["status"] == "strong")
    return {
        "document": _DOC,
        "vision_pillars": _PILLARS,
        "adherence": {
            "strong": strong,
            "partial": sum(1 for p in _PILLARS if p["status"] == "partial"),
            "not_yet": sum(1 for p in _PILLARS if p["status"] == "not_yet"),
            "score": round(strong / len(_PILLARS), 2),
        },
        "phases": _PHASES,
        "followups": _followup_summary(),
        "governance_hierarchy": ["Owner", "Chief (the Owner's charter; twin model planned)", "Board of Directors",
                                 "AI CEO", "C-Suite", "CoE", "BTO", "Operational Delivery"],
        "note": "Source of truth is the markdown doc; GET /plan/state for live current-state.",
    }


@router.get("/state")
async def get_state(user: dict | None = Depends(get_current_user)):
    """Grounded, auto-introspected snapshot of the live organism — so the plan never silently rots."""
    state: Dict[str, Any] = {"reconciled_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}

    try:
        #  W613 (FU-504) — len(app.routes) counted an included router as ONE route on FastAPI 0.142 (95 for 521)
        from agentic_core.route_inventory import mounted_paths
        _paths, state["api_routes_census"] = mounted_paths()
        state["api_routes"] = None if _paths is None else len(_paths)
    except Exception:
        pass
    try:
        from agentic_core.api.resource_fabric import _REGISTRY, _load_compositions
        state["resources"] = len(_REGISTRY)
        state["resource_compositions"] = len(_load_compositions())
    except Exception:
        pass
    try:
        from agentic_core.api.vsb import _list_vsbs
        from agentic_core.auth.core import user_can_access as _uca1077
        #  W1077 - the entities this caller may read: the five most recent were named whoever's they were
        _u1077 = user if isinstance(user, dict) else None
        from agentic_core.auth import owner_ids as _oi2703     # W2703 review 1 - an entity's owner is its account id
        vsbs = [v for v in _list_vsbs() if _oi2703.may(_u1077, v)]
        state["vsb_entities"] = len(vsbs)
        state["vsb_recent"] = [v.get("name") for v in vsbs[:5]]
    except Exception:
        pass
    try:
        from agentic_core.api.sovereign_evolution import _load_roadmap
        rm = _load_roadmap()
        state["last_evolution_cycle"] = rm.get("created_at")
        state["evolution_items_proceeding"] = rm.get("items_proceeding")
    except Exception:
        pass
    try:
        from agentic_core.api.board import _BOARD, _load as _board_load
        state["board_directors"] = len(_BOARD)
        state["board_directives"] = len(_board_load())
    except Exception:
        pass
    try:
        from agentic_core.organism.immune import immune
        imm = immune.status()
        from agentic_core.organism.immune import health_fields as _health_fields658
        state.update(_health_fields658(imm))     # W658 - the figure, its scope (W637's one home), what it rests on
        state["threat_level"] = imm.get("threat_level")
    except Exception:
        pass

    return state


def _files_not_checked_here(fu, reg) -> Dict[str, Any]:
    """W1502 - the files open rows name that this installation does not hold (the image ships no test suite, only
    part of scripts/ and no page source), so the register's check did not look for them here; said, so a check over
    fewer files is not read as a check over all of them."""
    files = sorted({f for r in fu._rows(reg) if r["status"] == "open" for f in r["files"] if fu.not_checked_here(f)})
    return {"files_not_checked_here": files,
            "files_not_checked_said": (f"This installation does not hold {len(files)} of the files the open rows "
                                       f"name, so whether each is still in the tree was not checked here. Wherever "
                                       f"the full tree is held, the check looks for them." if files else None)}


#  G83 (FU-2994, P4.5) - THE REGISTER'S READ, SERVED FROM ITS DIGEST. Under the release machine's sustained CPU share the
#  whole register's read (parse, check, schedule, forecast, batches, bundles) took over a minute, and a caller that gave
#  up left the one worker busy while the next callers queued behind a second and third copy of the same work. The answer
#  is a function of the three files it reads (the register, the delivery prompt and the living plan) and of the tree the
#  check looks in, so it is kept in this process keyed on the three files' SHA-256 digests (the bytes read, never their
#  dates) for at most READ_CACHE_SECONDS (a file the open rows name may leave the tree without a plan doc changing):
#  - a changed byte in any of the three is a new key, computed afresh (a write in progress included: the lockstep re-read
#    below is unchanged);
#  - ONE computation per key: a caller that arrives while it runs waits for that one (single flight), so a caller that
#    leaves does not leave copies of the work behind; the work it started finishes once and serves whoever asks next;
#  - every answer says whether it was served from the kept copy and when that copy was computed (`read`).
#  An answer that says the register is not available is never kept.
READ_CACHE_SECONDS = 600
_READ_CACHE: Dict[str, Any] = {}
_READ_LOCKS: Dict[str, Any] = {}
_READ_GUARD = __import__("threading").Lock()


def _plan_digest(fu) -> str:
    """The three files' digest, read as bytes; raises as the read would (OSError, FileNotFoundError)."""
    import hashlib
    h = hashlib.sha256()
    for path in (fu.REGISTER, fu.PROMPT, fu.LIVING):
        h.update(hashlib.sha256(Path(path).read_bytes()).digest())
    return h.hexdigest()


def _served(name: str, compute, fu) -> Dict[str, Any]:
    """COMPUTE's answer for the files as they are now, from the kept copy when their digest is the one it was
    computed on (and it is younger than READ_CACHE_SECONDS); one computation per name and digest at a time."""
    try:
        digest = _plan_digest(fu)
    except (OSError, ValueError):
        return compute()                      # the read says why, as it always has; nothing is kept
    #  what the read runs is part of the key too: a module attribute replaced (a test's stand-in, a reload) is another
    #  computation, never the copy the earlier one kept
    import hashlib
    digest = hashlib.sha256((digest + repr(sorted((k, id(v)) for k, v in vars(fu).items()))).encode()).hexdigest()
    key = f"{name}:{digest}"
    with _READ_GUARD:
        lock = _READ_LOCKS.setdefault(key, __import__("threading").Lock())
    with lock:
        now = time.monotonic()
        held = _READ_CACHE.get(name)
        if held and held["digest"] == digest and now - held["at"] < READ_CACHE_SECONDS:
            return {**held["answer"], "read": {"served_from": "the kept copy", "computed_at": held["computed_at"],
                                               "digest": digest[:16], "basis": READ_BASIS}}
        answer = compute()
        computed_at = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        if answer.get("available", True) is not False:
            with _READ_GUARD:
                _READ_CACHE[name] = {"digest": digest, "at": time.monotonic(), "computed_at": computed_at,
                                     "answer": answer}
                for k in [k for k in _READ_LOCKS if k.startswith(name + ":") and k != key]:
                    _READ_LOCKS.pop(k, None)
    return {**answer, "read": {"served_from": "computed now", "computed_at": computed_at, "digest": digest[:16],
                               "basis": READ_BASIS}}


READ_BASIS = ("computed from the register, the delivery prompt and the living plan as their bytes are now (their "
              "SHA-256 digest, the first 16 characters shown), and kept in this process for at most "
              f"{READ_CACHE_SECONDS} s: a changed byte in any of the three is read afresh")


@router.get("/followups")
def get_followups():
    """W462 — the follow-up register: every task a round found and did not do, slotted into the delivery
    plan and scheduled in the plan's own item order (docs/FOLLOWUPS.json; rules in
    agentic_core/plan_followups.py). `integrity` is the same check the suite enforces — a problem is
    reported here rather than hidden, and a register this code cannot read or check is reported too,
    never a 500. A plain `def`: the check runs `git ls-files`, which must not block the event loop. The
    image copies docs/ (the Dockerfile's COPY docs ./docs; .dockerignore leaves out only docs/fidelity_runs/), so a
    deployed backend reads the register; a plan doc missing from this server's files is said as unavailable,
    never as an empty register (W1240: this said the docs are not copied into the image).
    G83 (FU-2994): served from the copy kept for the three files' digest (_served); _followups_read below is the read
    itself, unchanged."""
    from agentic_core import plan_followups as fu
    return _served("followups", _followups_read, fu)


def _followups_read():
    """The register's read itself (W462 onward), as get_followups served it before G83."""
    from agentic_core import plan_followups as fu
    base = {"register": "docs/FOLLOWUPS.json"}
    try:
        prompt = fu.read_doc(fu.PROMPT)
        living = fu.read_doc(fu.LIVING)
        raw = fu.REGISTER.read_bytes()
    except FileNotFoundError as exc:
        return {**base, "available": False,
                "reason": f"{Path(str(exc.filename)).name if exc.filename else 'a plan doc'} is not readable here "
                          "(missing from this server's files)"}
    except OSError as exc:
        return {**base, "available": False,
                "reason": f"{Path(str(exc.filename)).name if exc.filename else 'a plan doc'} could not be read "
                          f"({exc.strerror or type(exc).__name__}) — it may be locked by another program; the next "
                          "read tries again"}
    except UnicodeDecodeError as exc:
        return {**base, "available": False,
                "reason": f"a plan doc is not valid UTF-8 (byte {exc.start}) — re-save it as UTF-8"}
    try:
        reg = fu.parse_register(raw)
    except ValueError as exc:
        return {**base, "available": False,
                "reason": f"docs/FOLLOWUPS.json is not valid JSON ({type(exc).__name__}: {str(exc)[:120]})"}
    try:
        problems = fu.check(reg, prompt, living)
        if problems and all(p in fu.LOCKSTEP for p in problems):
            # the CLI writes the docs, then the register: a read that fell between them sees two moments.
            # Read once more before reporting drift that may only be a write in progress.
            try:
                prompt, living, reg = fu.read_doc(fu.PROMPT), fu.read_doc(fu.LIVING), fu.parse_register(fu.REGISTER.read_bytes())
            except OSError as exc:
                return {**base, "available": False,
                        "reason": f"{Path(str(exc.filename)).name if exc.filename else 'a plan doc'} could not be "
                                  f"read ({exc.strerror or type(exc).__name__}) — the next read tries again"}
            problems = fu.check(reg, prompt, living)
        # W469 — the delivery plan's live state, derived on every call from the plan's items and the register
        # W486 — the PACE, derived on every call from the register's own record of which round closed
        # each row and which round found it. The Owner asked to be able to see where this is going
        # without asking; a forecast that cannot be justified reports itself not assessable and says why.
        try:
            _forecast = fu.forecast(reg, prompt)
        except Exception as _fe:
            _forecast = {"assessable": False,
                         "not_assessable_because": f"the forecast raised {type(_fe).__name__}"}
        # W487 — the batch: which ROUND to run next, grouped by the class one mechanism can close.
        try:
            _batches = fu.batches(reg, prompt)
        except Exception as _be:
            _batches = {"batches": [], "basis": f"the batch grouping raised {type(_be).__name__}"}
        # W501 (P2.17a) — the BUNDLE beside it: one file-connected subsystem cut by item, which is what
        # a round actually costs. A batch is one mechanism across its consumers; they answer different
        # questions and both are served, so a reader is not shown one and told it is the choice.
        try:
            _bundles = fu.bundles(reg, prompt)
        except Exception as _ue:
            _bundles = {"bundles": [], "ceiling": {},
                        "basis": f"the bundle grouping raised {type(_ue).__name__}"}
        return {**base, "available": True, **fu.schedule(reg, prompt), "plan": fu.plan_now(reg, prompt),
                "forecast": _forecast, "batches": _batches, "bundles": _bundles,
                "routes": fu._routes(reg), "integrity": {"ok": not problems, "problems": problems},
                **_files_not_checked_here(fu, reg)}
    except Exception as exc:   # a defect in the checker itself is still reported, never a 500
        return {**base, "available": False,
                "reason": f"the follow-up register could not be checked ({type(exc).__name__}: {str(exc)[:120]})"}


def _followup_summary() -> Dict[str, Any]:
    # GET /api/v1/plan must never fail because of the register — it only carries the counts
    #  G83 (FU-2994) - served from the copy kept for the three files' digest, as the register's read is
    try:
        from agentic_core import plan_followups as fu
        return _served("summary", _followup_summary_read, fu)
    except Exception as exc:
        return {"available": False, "reason": type(exc).__name__, "api": "/api/v1/plan/followups"}


def _followup_summary_read() -> Dict[str, Any]:
    try:
        from agentic_core import plan_followups as fu
        reg, prompt = fu.load(fu.REGISTER), fu.read_doc(fu.PROMPT)
        s = fu.schedule(reg, prompt)
        p = fu.plan_now(reg, prompt)
        try:
            f = fu.forecast(reg, prompt)
            _pace = {"rows_per_round": f["rate_used"]["closed_per_round"],
                     "rounds_projected_all": f["all_rows_rounds_projected"],
                     "rounds_projected_next": (f["next_item"] or {}).get("rounds_projected"),
                     "assessable": f["assessable"]}
        except Exception:
            _pace = {"assessable": False}
        return {**s["counts"], "next_plan_item": s["next_plan_item"],
                "plan_items_done": p["done"], "plan_items_total": p["total"],
                "pace": _pace, "api": "/api/v1/plan/followups"}
    except Exception as exc:
        return {"available": False, "reason": type(exc).__name__, "api": "/api/v1/plan/followups"}
