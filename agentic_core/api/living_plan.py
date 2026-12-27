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

import asyncio
import concurrent.futures
import hashlib
import inspect
import json
import threading
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from fastapi import APIRouter, Depends
from fastapi.concurrency import run_in_threadpool
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse, Response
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
        "followups": await _followup_summary(),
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
        #  the coordinator's decision of 2026-12-27 - the platform's own directives are the administrators': a person's
        #  count is of the entities they may read
        from agentic_core.api.business_plan import platform_kept_from
        _rows181 = _board_load()
        if platform_kept_from(_u1077, "workstation"):
            _mine181 = {v.get("vsb_id") for v in vsbs}
            _rows181 = [r for r in _rows181 if r.get("business_plan_scope") in _mine181]
        state["board_directives"] = len(_rows181)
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
#
#  Round fu2994 (FU-2994) - what G83 left:
#  - THE KEY holds every file the answer is computed from: the priority weights (docs/PRIORITY.json) are the fourth;
#  - A COPY IS KEPT ONLY FOR THE BYTES IT WAS COMPUTED FROM: the files are looked at again after the computation, and an
#    answer they changed under is served to those who asked for it and never kept (kept under the digest taken before,
#    it would be served again if the old bytes came back);
#  - the files the open rows name are looked for again before a copy is served, so one leaving the tree is seen at once;
#  - (review) what those files were is taken BEFORE the computation and compared after it, as the plan files are, and a
#    caller joins a running computation only while nothing changed since it began;
#  - A FAILURE REACHES EVERY CALLER THAT WAITED FOR IT, at once: before, each waiter ran the failing work again in turn;
#    the next caller after it computes afresh;
#  - a waiter holds no thread and never the event loop (GET /api/v1/plan computed on the loop, so nothing else, /health
#    included, was answered meanwhile), and a caller that leaves cancels nobody's computation;
#  - THE BOUND: what is kept is the response's own bytes, one body per route (_READ_NAMES, two) of at most
#    READ_KEPT_MAX_BYTES each, shared by every caller and never copied per caller; a larger answer is served, not kept.
READ_CACHE_SECONDS = 600
READ_KEPT_MAX_BYTES = 32 * 1024 * 1024
_READ_NAMES = ("followups", "summary")
_READ_CACHE: Dict[str, Any] = {}              # name -> {digest, at, tree, body}: at most one per name
_READ_LOCKS: Dict[str, Any] = {}              # name:digest -> the Future of the computation running for it now
_READ_GUARD = threading.Lock()


def _plan_files(fu) -> Tuple[Path, ...]:
    """Every file the register's read is computed from."""
    from agentic_core import plan_priority as pp
    return (Path(fu.REGISTER), Path(fu.PROMPT), Path(fu.LIVING), Path(pp.config_path(fu.ROOT)))


def _plan_digest(fu) -> str:
    """The files' digest, read as bytes; raises as the read would (OSError, FileNotFoundError). The weights file may be
    absent (the built-in defaults serve), which is a state of its own."""
    h = hashlib.sha256()
    *docs, weights = _plan_files(fu)
    for path in docs:
        h.update(hashlib.sha256(path.read_bytes()).digest())
    try:
        h.update(hashlib.sha256(weights.read_bytes()).digest())
    except FileNotFoundError:
        h.update(b"no weights file")
    return h.hexdigest()


def _plan_stamp(fu) -> Tuple[Any, ...]:
    """What the files are on disk (inode, size, times). Never the key: only compared before and after one computation,
    so a file written and put back while it ran is seen although its digest is the same."""
    from agentic_core.config import file_identity          # G193 (FU-3570): through a descriptor
    out: List[Any] = []
    for path in _plan_files(fu):
        try:
            out.append(file_identity(path))
        except OSError:
            out.append(None)
    return tuple(out)


def _tree_seen(files: Tuple[str, ...], fu) -> Tuple[bool, ...]:
    return tuple((Path(fu.ROOT) / f).is_file() for f in files)


def _tree_stamp(files: Tuple[str, ...], fu) -> Tuple[Any, ...]:
    """What each named file is on disk, compared as _plan_stamp is: one that left and came back is seen too."""
    from agentic_core.config import file_identity
    out: List[Any] = []
    for f in files:
        try:
            out.append(file_identity(Path(fu.ROOT) / f))
        except (OSError, ValueError):
            out.append(None)
    return tuple(out)


def _named_files(name: str, fu) -> Tuple[str, ...]:
    """The files the register's open rows name (the read's check looks for each in the tree); none for the counts alone,
    and none for a register that cannot be read as one (the read says so)."""
    if name != "followups":
        return ()
    try:
        return tuple(sorted({f for r in fu._rows(fu.load(fu.REGISTER)) if r["status"] == "open" for f in r["files"]}))
    except Exception:                         # noqa: BLE001 - the read itself reports it
        return ()


def _seen_now(files: Tuple[str, ...], fu) -> Tuple[Any, ...]:
    return files, _plan_stamp(fu), _tree_stamp(files, fu)


def _key(fu) -> str:
    """The files' digest and what the read runs: a module attribute replaced (a test's stand-in, a reload) is another
    computation, never the copy the earlier one kept."""
    return hashlib.sha256((_plan_digest(fu) + repr(sorted((k, id(v)) for k, v in vars(fu).items()))).encode()).hexdigest()


def _body(answer: Dict[str, Any], plain: bool = False, **read: Any) -> bytes:
    """The response's bytes, as FastAPI writes a plain dict. PLAIN: the answer has been through jsonable_encoder already."""
    made = jsonable_encoder if not plain else (lambda x: x)
    return JSONResponse(made({**answer, "read": {**read, "basis": READ_BASIS}} if read else answer)).body


def _look(name: str, fu) -> Tuple[Optional[bytes], Optional[str], Any, bool]:
    """(the kept body, the digest, the computation to wait for, whether this caller runs it) for the files as they are
    now. No digest: a file could not be read, and the read itself says why."""
    try:
        digest = _key(fu)
    except (OSError, ValueError):
        return None, None, None, True
    held = _READ_CACHE.get(name)
    if held and held["digest"] == digest and time.monotonic() - held["at"] < READ_CACHE_SECONDS \
            and _tree_seen(held["tree"][0], fu) == held["tree"][1]:
        return held["body"], digest, None, False
    key = f"{name}:{digest}"
    with _READ_GUARD:
        running = _READ_LOCKS.get(key)
    #  one that began before a change (a named file left, or bytes changed and came back) answers those who asked before
    #  it; what it began from is not yet said while it is still being taken, which is before the read itself begins
    seen = getattr(running, "seen", None)
    if running is not None and (seen is None or _seen_now(seen[0], fu) == seen):
        return None, digest, running, False
    with _READ_GUARD:
        #  one began or ended between the looks above and here: look again
        again = _READ_LOCKS.get(key) is not running or _READ_CACHE.get(name) is not held
        if not again:
            flight = _READ_LOCKS[key] = concurrent.futures.Future()
            #  running, so a waiter that is cancelled cannot cancel it for the others (asyncio.wrap_future passes a
            #  cancel on, and only a computation not yet running takes it)
            flight.set_running_or_notify_cancel()
    return _look(name, fu) if again else (None, digest, flight, True)


def _compute(name: str, compute, fu, digest: Optional[str], flight) -> bytes:
    """Run the one computation, keep its answer where it may be kept, and hand it, or its failure, to every waiter."""
    if digest is None:
        return _body(compute())
    try:
        seen = _seen_now(_named_files(name, fu), fu)
        there = _tree_seen(seen[0], fu)
        flight.seen = seen
        answer = compute()
        said = {"computed_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "digest": digest[:16]}
        answer = jsonable_encoder(answer)             # G147 (FU-3131): once, for the two bodies written from it
        body = waiters = _body(answer, plain=True, served_from="computed now", **said)
        if answer.get("available", True) is not False:
            waiters = _body(answer, plain=True, served_from="the kept copy", **said)
            entry = {"digest": digest, "at": time.monotonic(), "tree": (seen[0], there), "body": waiters}
            if name in _READ_NAMES and len(waiters) <= READ_KEPT_MAX_BYTES and _unchanged(fu, seen, digest):
                with _READ_GUARD:
                    _READ_CACHE[name] = entry
    except BaseException as exc:
        _end(name, digest, flight)
        #  the waiters get the failure itself; a stop of this thread alone (not an Exception) is said as one, and so is a
        #  StopIteration, which asyncio refuses to hand to a waiter (review: they waited for ever)
        as_it_is = isinstance(exc, Exception) and not isinstance(exc, StopIteration)
        flight.set_exception(exc if as_it_is else RuntimeError(f"the read was stopped ({type(exc).__name__})"))
        raise
    _end(name, digest, flight)
    flight.set_result(waiters)
    return body


def _unchanged(fu, seen: Tuple[Any, ...], digest: str) -> bool:
    """Whether the files are what they were when the computation began, and those the DIGEST it was asked under is of."""
    try:
        return _seen_now(seen[0], fu) == seen and _key(fu) == digest
    except (OSError, ValueError):
        return False


def _end(name: str, digest: str, flight) -> None:
    with _READ_GUARD:
        if _READ_LOCKS.get(f"{name}:{digest}") is flight:
            _READ_LOCKS.pop(f"{name}:{digest}", None)


def _answer(name: str, compute, fu) -> Tuple[Optional[bytes], Any]:
    """(the body, None), or (None, the computation to wait for). Looking and computing are one call on one thread: a
    caller cancelled between the two would leave a computation announced and never run, and its waiters hanging."""
    kept, digest, flight, mine = _look(name, fu)
    if kept is not None:
        return kept, None
    return (_compute(name, compute, fu, digest, flight), None) if mine else (None, flight)


def _served(name: str, compute, fu) -> bytes:
    """COMPUTE's answer as the response's bytes, for the files as they are now: the kept copy when it is theirs, else
    the one computation running for them, else that computation run here. For a caller on a thread."""
    body, flight = _answer(name, compute, fu)
    return body if flight is None else flight.result()


async def _served_to(name: str, compute, fu) -> bytes:
    """_served for a route: the work on a worker thread, the waiting on none."""
    body, flight = await run_in_threadpool(_answer, name, compute, fu)
    return body if flight is None else await asyncio.wrap_future(flight)


READ_BASIS = ("computed from the register, the delivery prompt and the living plan as their bytes are now (their "
              "SHA-256 digest, the first 16 characters shown), and kept in this process for at most "
              f"{READ_CACHE_SECONDS} s: a changed byte in any of the three is read afresh")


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
    return json.loads(_served("followups", _followups_read, fu))


@router.get("/followups", name="get_followups", description=inspect.getdoc(get_followups))
async def _followups_route():
    #  round fu2994 - the route sends the kept bytes themselves: encoding several MB again for each caller is work too
    from agentic_core import plan_followups as fu
    return Response(await _served_to("followups", _followups_read, fu), media_type="application/json")


def _followups_read():
    """The register's read itself (W462 onward), as get_followups served it before G83. G147 (FU-3131): one read, each
    part of the plan derived once in it (plan_followups.one_read); nothing derived outlives it."""
    from agentic_core import plan_followups as fu
    with fu.one_read():
        return _followups_derived(fu)


def _followups_derived(fu):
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


async def _followup_summary() -> Dict[str, Any]:
    # GET /api/v1/plan must never fail because of the register — it only carries the counts
    #  G83 (FU-2994) - served from the copy kept for the three files' digest, as the register's read is
    try:
        from agentic_core import plan_followups as fu
        return json.loads(await _served_to("summary", _followup_summary_read, fu))
    except Exception as exc:
        return {"available": False, "reason": type(exc).__name__, "api": "/api/v1/plan/followups"}


def _followup_summary_read() -> Dict[str, Any]:
    from agentic_core import plan_followups as fu
    with fu.one_read():                               # G147 (FU-3131), as the register's read
        return _followup_summary_derived(fu)


def _followup_summary_derived(fu) -> Dict[str, Any]:
    try:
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
