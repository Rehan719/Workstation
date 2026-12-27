"""
Native Orchestrator — Workstation's OWN AI control plane.

Not a thin gateway: this OWNS routing, in-house-first selection, graceful degradation,
biomimetic mediation (fires nervous signals), and bespoke agent-cascade ("swarm")
composition — over the Model Resource Registry. External providers are optional
accelerants (flag-gated); a local owned model (Ollama) is used when present; and the
native structured engine is the always-available floor. Every result reports `served_by`.
"""
from __future__ import annotations

import asyncio
import os
import time
from typing import Any, Dict, List, Optional

from agentic_core.ai.native.engine import native_engine
from agentic_core.ai.native.model_resource import registry
from agentic_core.ai.native.homeostasis import homeostasis
from agentic_core.ai import persons_mark as _pm181    # OWNER RULING 2026-12-27 - the person's own tick, per request
from agentic_core.ai import data_class as _dc899      # W899 (FU-610) - the class of what an external call carries


def _fire(signal_type: str, source: str, msg: str, intensity: float = 0.5) -> None:
    try:
        from agentic_core.organism.biobus import biobus
        biobus.fire_signal(signal_type, source, msg[:80], intensity)
    except Exception:
        pass


class ResourceSkipped(RuntimeError):
    """W458 (P1.10, ledger 1.10 · R4.8) — a resource that was NOT attempted: disabled by
    configuration (AI_DISABLE_LOCAL), refused by the hourly external spend policy, or unknown to
    the fabric. It is a SKIP, like a circuit-open skip — never a model failure: no learning-loop
    row, no immune threat, no breaker failure. Before this, one `model=local` call on a
    deterministic deployment recorded an ollama FAILURE, dropped immune health by 0.1, counted a
    breaker failure, and made /native-ai/status report `real_model` while the floor served."""

    def __init__(self, name: str, reason: str) -> None:
        super().__init__(f"{name}: {reason}")
        self.name = name
        self.reason = reason


class DataClassRefused(ResourceSkipped):
    """W899 (FU-610) - an external call refused BEFORE TRANSMISSION for the class of what it carries: it declared
    none, or a class this platform does not name, or a barred one, or it read the legal matter. A skip, like the
    hourly cap's: nothing was sent, so nothing is recorded against the provider."""


def _dc_send899(provider: str, prompt: str) -> None:
    """W899 (FU-610) - refuse before the provider's client is built when the call's material may not leave.
    G181 (FU-2943) - and the whole prompt that would leave is read: one the platform cannot place as ordinary stays.
    OWNER RULING 2026-12-27 - and words a person typed stay without that person's own tick on this request."""
    _pf = _dc899.preflight(provider, sends=prompt)
    if not _pf["send"]:
        raise DataClassRefused(provider, _pf["why"])


def _record_model(name: str, success: bool, t0: float, tokens: Optional[int] = None,
                  ended: Optional[str] = None) -> None:
    """Record a real per-model-resource attempt (kind=model_attempt) so the orchestrator can
    LEARN which owned/external models actually perform. Best-effort, non-critical.

    W741 (OWNER RULING S18.1) - `tokens` is the count the serving model's own server reported for this
    attempt, or None when nothing counted. It travels in the SAME record as the attempt's duration, so the
    work budget receives seconds and tokens in one spend and a counted attempt is still one run."""
    try:
        from agentic_core.api.operational_excellence import record_outcome
        record_outcome("model_attempt", f"model:{name}", served_by=name,
                       is_external=name in ("anthropic", "openai"),
                       duration_ms=int((time.monotonic() - t0) * 1000), success=success,
                       tokens=tokens, ended=ended)       # W1762 - how it ended, when it did not finish
    except Exception:
        pass


class CountedText(str):
    """W741 (OWNER RULING S18.1) - a model's text CARRYING the token count its own server reported.

    `_run_model` returns `str`, and its substitutes (the suite's fakes, any resource that does not count) return
    plain text. So the count travels ON the text rather than changing the return type: plain text has no count
    and reads as None, which is exactly what it is. `complete()` hands its callers a plain `str` (the W738
    Arabic rule rebuilds every served output as text), so this type does not travel further than the reply's
    two count fields."""
    model_tokens: Optional[int] = None
    model_tokens_basis: Optional[str] = None


FLOOR_TOKENS_BASIS = ("NOT COUNTED - the deterministic floor served this and runs no model, so there are no "
                      "tokens to count; null, never 0")
REFUSED_TOKENS_BASIS = "NOT COUNTED - the request was refused before any model ran; null, never 0"

#  W844 (FU-1091) - THE OPTIONS this platform sends the local runtime with a generation: none. One constant, read by
#  both requests to the runtime and by the record a baseline keeps, so the record cannot say other than what was
#  sent. Empty means the runtime's own defaults apply - and the record names the runtime and its version.
LOCAL_REQUEST_OPTIONS: Dict[str, Any] = {}


def ollama_counted(text: str, final: Optional[Dict[str, Any]]) -> CountedText:
    """`text`, carrying the tokens Ollama reported in its FINAL object (the one with `done: true`).

    The count is prompt_eval_count + eval_count, summing only the fields the server actually sent, and the
    basis names them: a prompt Ollama served from its cache can report fewer prompt tokens, or none, because
    they were not evaluated again, and that is what was spent. No final object read (the stream ended early, or
    its last line could not be parsed), or a final object naming neither field, is None: not counted, never 0."""
    out = CountedText(text)
    fields = [k for k in ("prompt_eval_count", "eval_count")
              if type((final or {}).get(k)) is int and final[k] >= 0]
    if fields:
        out.model_tokens = sum(final[k] for k in fields)
        out.model_tokens_basis = (f"measured - {out.model_tokens} token(s) the local model reported in its "
                                  f"final answer object ({' + '.join(fields)})")
    else:
        out.model_tokens_basis = ("NOT COUNTED - " + ("no final object was read from the local model's stream"
                                                      if final is None else
                                                      "the local model's final object named no token count")
                                  + "; null, never 0")
    return out


#  W870 (FU-1100) - THE TWO EXTERNAL ACCELERANTS' ANSWERS CARRY THE USAGE THEIR OWN SERVERS REPORTED, and both were
#  dropped. Anthropic names input_tokens and output_tokens; OpenAI names prompt_tokens and completion_tokens.
EXTERNAL_USAGE_FIELDS: Dict[str, tuple] = {"anthropic": ("input_tokens", "output_tokens"),
                                           "openai": ("prompt_tokens", "completion_tokens")}


def external_counted(text: str, usage: Any, provider: str) -> CountedText:
    """`text`, carrying the tokens an external accelerant's server reported in its answer's usage object. The count
    sums only the fields the usage actually carries, and the basis names them. An answer naming neither field, or
    carrying no usage at all, is None: not counted, never 0."""
    out = CountedText(text)

    def _field(k):
        v = usage.get(k) if isinstance(usage, dict) else getattr(usage, k, None)
        return v if type(v) is int and v >= 0 else None
    fields = [k for k in EXTERNAL_USAGE_FIELDS.get(provider, ()) if _field(k) is not None]
    if fields:
        out.model_tokens = sum(_field(k) for k in fields)
        out.model_tokens_basis = (f"measured - {out.model_tokens} token(s) {provider} reported in its answer's "
                                  f"usage ({' + '.join(fields)})")
    else:
        out.model_tokens_basis = (f"NOT COUNTED - {provider}'s answer "
                                  + ("carried no usage" if usage is None else "named no token count in its usage")
                                  + "; null, never 0")
    return out


def _breaker_open(name: str) -> bool:
    """§6×§8 (W278) — consult the organism's self-healing circuit breaker before spending a
    timeout on a model that keeps failing. Fail-open: no organism → no skip."""
    try:
        from agentic_core.organism.self_healing import self_healer
        return bool(self_healer.is_open(f"model:{name}"))
    except Exception:
        return False


def _organism_report(name: str, success: bool) -> None:
    """§6×§8 (W278) — the native path re-joins the living organism: a model failure raises immune
    threat AND trips the self-healing circuit breaker (the legacy cascade had this; the native path
    had silently dropped it); a success heals the breaker. Best-effort, never raises."""
    try:
        from agentic_core.organism.self_healing import self_healer
        (self_healer.record_success if success else self_healer.record_failure)(f"model:{name}")
    except Exception:
        pass
    if success:
        #  W658 - a call that SUCCEEDED was never seen by the immune system; a failure records itself below
        try:
            from agentic_core.organism.immune import immune
            immune.observe(f"model:{name}")
        except Exception:
            pass
    if not success:
        try:
            from agentic_core.organism.immune import immune
            immune.record(f"model:{name}", "ai_failure")
        except Exception:
            pass


# W458 — the floor serve must be RECORDED (without a row, a stale ollama success stays "the most
# recent successful completion" forever and /native-ai/status keeps claiming a real model). But
# record_outcome() is a whole-store read-modify-rewrite: on the floor path, which answers in ~2 ms,
# writing one row per call made a completion ~26x slower and blocked the event loop for the write.
# The row is therefore THROTTLED: the first floor serve in a process always records, then at most
# one row per _FLOOR_RECORD_EVERY_S. Status is explicitly history ("not a live probe"), so a bounded
# lag is honest; the throttle is a module global so a test can set it to 0.
_FLOOR_RECORD_EVERY_S = 60.0
_last_floor_record_at: Optional[float] = None


def _record_floor_serve(t0: float) -> bool:
    """Record the native floor serve, throttled. Returns True when a row was written."""
    global _last_floor_record_at
    now = time.monotonic()
    if _last_floor_record_at is not None and (now - _last_floor_record_at) < _FLOOR_RECORD_EVERY_S:
        return False
    _last_floor_record_at = now
    _record_model("native", True, t0)
    return True


def _observe_floor_serve() -> None:
    """W658 - EVERY floor-served call is an observation, not only the throttled ones that write a model row: the
    count answers "was anything seen", and a throttle would make a busy floor-only platform read as silent."""
    try:
        from agentic_core.organism.immune import immune
        immune.observe("model:native")
    except Exception:
        pass


_DEMOTE_BELOW_FLOOR_RATE = 0.25   # W380 — only an effectively-dead model goes behind the floor
_PROBATION_AFTER_S = 600   # a deprioritised model earns ONE fresh try after this long untried


LOCAL_BUDGET_CEILING_S = 180.0     # the most a single local generation may take
LOCAL_BUDGET_FLOOR_S = 180.0       # ...and the least — see why below


def local_model_budget_s() -> float:
    """W375 — how long a LOCAL (owned) model may take for one completion.

    This used to be `2 x avg-of-all-recorded-runs` with a 25s floor, which was self-reinforcing: a
    budget that is too small produces fast timeouts, those timeouts are recorded as failures, the
    average drops, and the next budget is smaller still. Measured live on this machine: ollama's
    all-row average was 17.5s -> a 35s budget, while a real substantive generation takes ~98s
    isolated and >120s under app load. Every substantial call was killed, the success rate fell to
    15%, the owned model was demoted below the deterministic floor, and users received template
    text while /native-ai/status still reported a healthy real model serving.

    So a local model now gets the FULL allowed window. Two things make that safe rather than
    reckless: a dead or hung server still fails fast (the per-chunk read timeout fires when nothing
    is streaming, so the full window only elapses while tokens are actually arriving), and the
    circuit breaker skips models already known to be failing.

    The honest cost is latency — real owned-model output can take minutes on commodity hardware,
    where the floor answers in seconds with far thinner content. That is the §6 trade the vision
    asks for: the owned model must genuinely serve.
    """
    budget = LOCAL_BUDGET_FLOOR_S
    try:
        from agentic_core.api.operational_excellence import model_health
        h = (model_health() or {}).get("ollama") or {}
        # sized from SUCCESSFUL latencies only — never from an average containing the timeouts it
        # caused, which is what created the spiral
        p90 = float(h.get("success_p90_ms") or 0) / 1000.0
        if h.get("success_runs", 0) >= 3 and p90 > 0:
            budget = min(LOCAL_BUDGET_CEILING_S, max(LOCAL_BUDGET_FLOOR_S, 1.5 * p90))
    except Exception:
        pass
    return budget


def _reorder_by_health(order: List[str]) -> List[str]:
    """Adapt selection to real recorded performance — the §6 learning loop CLOSED (W275):
    - POSITIVE selection: candidates ahead of the native floor are ordered by their measured
      RECENCY-WINDOWED score (success rate, then speed) once they have ≥3 windowed runs — the
      best-performing owned model is genuinely preferred, not merely the not-yet-failed one.
      Unmeasured models keep their registry position (exploration beats permanent ignorance).
    - Demotion is windowed, not all-time: a model is moved AFTER the native floor only on a
      clearly-poor RECENT record — one bad hour doesn't condemn it forever.
    - PROBATION RETURN: a demoted model untried for _PROBATION_AFTER_S earns one fresh attempt
      (kept in its slot), so exile is never permanent — recovery is measurable.
    Native is NEVER deprioritised; with no recorded data the order is unchanged. Honest: every
    signal is a real recorded row (attempts + measured QMS quality), nothing invented."""
    try:
        from agentic_core.api.operational_excellence import model_health
        health = model_health()
    except Exception:
        return order

    def _age_s(name: str) -> float:
        import calendar
        h = health.get(name) or {}
        try:
            # rows are stamped in UTC — parse as UTC (timegm), NOT local (mktime), or every fresh
            # row looks a timezone-offset old and probation triggers immediately
            return max(0.0, time.time() - calendar.timegm(time.strptime(h.get("last_at", ""),
                                                                        "%Y-%m-%dT%H:%M:%SZ")))
        except (ValueError, OverflowError):
            return float("inf")

    def poor(name: str) -> bool:
        h = health.get(name)
        # W380 — the native floor is a FALLBACK, not a rival. Ordering a model *after* it means the
        # model is never attempted, because the floor always answers; so demotion must mean
        # "effectively dead", not merely "imperfect". The old 0.6 threshold demoted a local model
        # measured at 58.8% success (10 of 17) — it missed by 1.2 points and therefore served
        # NOTHING, while the §6 mandate says the owned model must genuinely serve. Every failure is
        # caught by the floor anyway, so the real cost of trying is latency, not a broken response.
        floor_rival = _DEMOTE_BELOW_FLOOR_RATE
        if not (h and h.get("window_runs", 0) >= 5 and h["success_rate"] < floor_rival):
            return False
        return _age_s(name) < _PROBATION_AFTER_S      # long-untried → probation try, not exile

    good = [n for n in order if n == "native" or not poor(n)]
    bad = [n for n in order if n != "native" and poor(n)]

    # positive selection among the measured candidates AHEAD of the native floor
    if "native" in good:
        _floor = good.index("native")
        head, tail = good[:_floor], good[_floor:]
    else:
        head, tail = good, []

    def _score(name: str):
        h = health.get(name) or {}
        if h.get("window_runs", 0) >= 3:
            return (0, -h["success_rate"], h.get("avg_ms", 0))   # measured: best rate, then fastest
        return (1, 0, 0)                                          # unmeasured: keep registry order
    head.sort(key=_score)
    return head + tail + bad


def _external_before_floor(order: List[str]) -> List[str]:
    """W1242 (OWNER RULING 2026-11-22) - WITH NO IN-HOUSE MODEL REACHABLE, AN ALLOWED EXTERNAL IS TRIED BEFORE THE FLOOR.

    The registry lists an external accelerant only with the Owner's switch on and its key set, after the floor, and
    the floor always answers, so under the ruling of 2026-11-06 (W755) a call that did not ask (prefer_external)
    never reached one. When no in-house model is reachable for this call - none is listed (local disabled, or the
    runtime not answering with a model) or every listed one's breaker is open - the externals move to just before the
    floor. With one reachable the order stands: the in-house model is tried first and the floor answers when it
    fails. The class check (W899) and the hourly cap (W335) still run on every external attempt, in _run_model.
    OWNER RULING 2026-12-27 (FU-3771) - and so does the person's own tick for this request: without it the attempt is
    passed over with why, and the floor answers (ai/persons_mark.py)."""
    ext = [n for n in order if n in ("anthropic", "openai")]
    if not ext or "native" not in order:
        return order
    local = [n for n in order if n == "ollama" or n.startswith("ollama:")]
    if any(not _breaker_open(n) for n in local):
        return order
    rest = [n for n in order if n not in ext]
    at = rest.index("native")
    return rest[:at] + ext + rest[at:]


_EXTERNAL_RESOURCES = ("anthropic", "openai")


def _reachable_in_house(order: List[str]) -> List[str]:
    """W1507 - the in-house models of `order` that are reachable for this call: listed, and their breaker closed, the
    reading _external_before_floor uses. The registry lists the local model only while its runtime answers."""
    return [n for n in order if (n == "ollama" or n.startswith("ollama:")) and not _breaker_open(n)]


def _in_house_first(order: List[str]) -> List[str]:
    """W1507 - NO EXTERNAL IS TRIED AHEAD OF AN IN-HOUSE MODEL THAT IS REACHABLE, WHATEVER THE CALLER ASKS.

    The registry lists the externals after the local model (model_resource.select), and the recorded health then sorts
    what stands ahead of the floor by its record (W275, W380), so an external measured better than the local model, or
    measured while the local model was not, would be tried first for a caller that asked (prefer_external), ahead of a
    running in-house model. Here an external that stands ahead of both the floor and a reachable in-house model is
    moved to just behind the last such model, the externals keeping their order among themselves; nothing else moves.
    An external already behind every reachable in-house model, or behind the floor (which always answers, so it is
    never reached), stays where it is, so the order of a call that does not ask is unchanged, and with no in-house
    model reachable nothing moves: W1242's external before the floor stands."""
    reach = _reachable_in_house(order)
    if not reach:
        return order
    last = max(order.index(n) for n in reach)
    floor_at = order.index("native") if "native" in order else len(order)
    ahead = [n for n in order[:min(last, floor_at)] if n in _EXTERNAL_RESOURCES]
    if not ahead:
        return order
    rest = [n for n in order if n not in ahead]
    at = rest.index(order[last]) + 1
    return rest[:at] + ahead + rest[at:]


def _external_ask(prefer: str, order: List[str]) -> Dict[str, Any]:
    """W1507 - WHAT AN ANSWER SAYS WHEN ITS CALLER ASKED FOR AN EXTERNAL MODEL (prefer_external): the order the call was
    given, whether an in-house model was reachable, and why the order stands as it does. It is read when the order is
    made, before anything in it is tried; what served, and what was tried, are the answer's served_by and
    resources_tried, and the class check on each external is its data_class."""
    ext = [n for n in order if n in _EXTERNAL_RESOURCES]
    reach = _reachable_in_house(order)
    floor_at = order.index("native") if "native" in order else len(order)
    none_may = "no external model may be used now (the Owner's switch is off, or no key is set)"
    #  a tier is named exactly as _complete reads one; any other value (unknown ones included) ran the auto order
    named = prefer in ("native", "local") or prefer.startswith("ollama:") or prefer.startswith("local:")
    if named:
        why = (f"it also named the tier {prefer!r}, so its order holds that tier and the floor and no external model")
    elif reach and min(order.index(n) for n in reach) > floor_at:
        why = (f"an in-house model is reachable ({', '.join(reach)}) and its recorded health puts it behind the floor "
               "(W380), so the floor answers; an external model is never put ahead of a reachable in-house model, so "
               "none is tried before the floor either")
    elif reach:
        why = (f"an in-house model is reachable ({', '.join(reach)}), so it is tried first whatever the call asks; "
               + (f"the external model it asked for ({', '.join(ext)}) comes after it and before the floor, for a call "
                  "that declares a class that may leave and that the person ticked as OK to send" if ext else f"{none_may}, so the floor follows it"))
    elif ext:
        why = (f"no in-house model is reachable, so the external model it asked for ({', '.join(ext)}) is tried before "
               "the floor, for a call that declares a class that may leave (W1242, the Owner's ruling of 2026-11-22) and "
               "that the person ticked as OK to send (the Owner's ruling of 27 December 2026)")
    else:
        why = f"no in-house model is reachable and {none_may}, so the floor answers"
    return {"asked": True, "order": list(order), "in_house_reachable": bool(reach),
            "basis": f"this call asked for an external model (prefer_external): {why} (W1507)"}


def _external_budget_left() -> bool:
    """W1242c - whether the hourly external cap (W335) has room now. Read only: nothing is counted against it."""
    cap = int(os.getenv("EXTERNAL_MAX_CALLS_PER_HOUR", "60"))
    now = time.time()
    return len([t for t in NativeOrchestrator._external_calls if now - t < 3600]) < cap


def next_to_serve(order: Optional[List[str]] = None) -> Dict[str, Any]:
    """W1242c - WHAT THE QUERY PATH SERVES NEXT, BY WHAT A CALL DECLARES, read from the registry's order now; nothing is
    called. The order is _complete's for a call that does not ask (prefer_external): the registry's, by recorded
    health (W380), then with the allowed externals before the floor when no in-house model is reachable (W1242). A
    resource whose breaker is open is passed over, as _complete passes it; an external is passed over when the hourly
    cap is full. A call that declares no class is never sent out (W899), so its externals are passed over too.
    The stream path reads its own breaker for the local model ("ollama"), so on it the answer can differ."""
    base = list(order) if order is not None else registry.select()
    ordered = _reorder_by_health(base)
    declared_order = _external_before_floor(ordered)

    def _first(seq: List[str], may_leave: bool) -> str:
        for n in seq:
            if n == "native":
                return n
            if n in ("anthropic", "openai"):
                if may_leave and not _breaker_open(n) and _external_budget_left():
                    return n
                continue
            if not _breaker_open(n):
                return n
        return "native"

    d, u = _first(declared_order, True), _first(ordered, False)
    if d in ("anthropic", "openai"):
        d_why = (f"{d} is tried first: the Owner's external-AI switch is on, its key is set and no in-house model is "
                 "reachable (W1242, the Owner's ruling of 2026-11-22), inside the hourly cap on external calls, "
                 "and only for a request the person ticked as OK to send (the Owner's ruling of 27 December 2026); the "
                 "deterministic floor answers every other request, and this one if it fails")
    elif d == "native":
        d_why = ("the deterministic floor serves it: no in-house model is reachable, and no external provider may be "
                 "used now (the switch is off, no key is set, its breaker is open or the hourly cap is full)")
    else:
        d_why = f"{d} is tried first: an in-house model is reachable, and it is tried before any external provider"
    u_why = ((f"{u} is tried first: an in-house model is reachable" if u != "native" else
              "the deterministic floor serves it: no in-house model is reachable")
             + ", and a call that declares no class is never sent outside the platform")
    return {"declared_class": {"resource": d, "is_model": d != "native",
                               "basis": "a call that declares a class that may leave (ai/data_class.py): " + d_why},
            "no_class": {"resource": u, "is_model": u != "native",
                         "basis": "a call that declares no class: " + u_why},
            "order_declared_class": declared_order, "order_no_class": [n for n in ordered
                                                                       if n not in ("anthropic", "openai")],
            "basis": ("read now from the registry's order, the recorded health, the breakers and the hourly cap, on the "
                      "query path; nothing was called, so a resource listed here can still fail, and then the next "
                      "one, and last the floor, answers")}


# ── W506 (P2.8(1)) — which EXTRA branches a goal or concept calls for ─────────────────────────
#
# These rules were inline in `_plan_tree` and the Genesis journey, which runs six FIXED stages, could not
# reach them - so a concept never changed the work done on it. They are here, at module level, so the swarm
# tree and the journey apply ONE set: a copy in each would drift the first time either was edited (W475).
#
# Each rule names the keywords that select it, and `derived_branches` returns the ones that MATCHED, so a
# caller can tell a reader why their goal grew a risk branch and another's did not. A derived set that cannot
# say what derived it is indistinguishable from an arbitrary one.
DERIVED_BRANCH_RULES = (
    {"id": "implementation", "role": "delivery planner",
     "task": "Produce a concrete, sequenced implementation plan with milestones.",
     "keywords": ("build", "implement", "deliver", "ship", "develop", "create", "launch", "make")},
    {"id": "risk", "role": "risk & assurance",
     "task": "Identify risks, compliance/assurance needs, and concrete mitigations.",
     "keywords": ("risk", "complian", "legal", "safe", "secur", "govern", "ethic", "halal", "assur")},
    {"id": "economics", "role": "economics analyst",
     "task": "Assess costs, value, and economic viability.",
     "keywords": ("cost", "budget", "econom", "price", "fund", "invest", "revenue", "profit")},
)


def derived_branches(text: str) -> list:
    """The extra branches `text` calls for, each with the keywords that selected it. W506 (P2.8(1)).

    Order follows DERIVED_BRANCH_RULES, so the same text always yields the same sequence - a set that
    reordered itself between two runs would look like a different decomposition of the same goal.
    """
    t = (text or "").lower()
    out = []
    for rule in DERIVED_BRANCH_RULES:
        hits = [k for k in rule["keywords"] if k in t]
        if hits:
            out.append({"id": rule["id"], "role": rule["role"], "task": rule["task"],
                        "matched": hits,
                        "basis": (f"derived from the text: it contains "
                                  f"{', '.join(repr(h) for h in hits)}")})
    return out


def _ungated(kind: str, agent: str) -> Optional[Dict[str, Any]]:
    """W2909 - an entry called outside a run the gateway admitted (agentic_core/ai/gateway.py: governed, or admit and
    run_admitted) is refused here, in the entry's own shape, and chained as a policy_gate_halt. Calls nested in an
    admitted run (a swarm's stages, an ensemble's members, a tree's nodes) inherit its mark and are not refused."""
    from agentic_core.ai import gateway as _gw2909
    if _gw2909.gate_consulted():
        return None
    return _gw2909.ungated_refusal(kind, agent)


class NativeOrchestrator:
    """In-house-first orchestration over owned + local + (optional) external model resources."""

    async def complete(self, prompt: str, agent: str = "assistant",
                       timeout: float = 30.0, prefer_external: bool = False,
                       prefer: str = "auto", user_text: Optional[str] = None,
                       language: Optional[str] = None, data_class: Optional[str] = None) -> Dict[str, Any]:
        _refused2909 = _ungated("complete", agent)          # W2909 - no gate consulted, no model
        if _refused2909 is not None:
            return _refused2909
        #  W899 (FU-610) - `data_class` declares what the prompt carries (None keeps a declaration the caller is
        #  inside). An external resource is sent it only for a declared class that is not barred, and the reply
        #  says what was declared and what each check decided
        _checks899: List[Dict[str, Any]] = []
        _order1507: Dict[str, Any] = {}       # W1507 - a call that asks for an external: the order it was given
        #  W1956 (P6.18 clause 1) - for the Owner's review accounts (the hold of agentic_core/ai/quran_arabic_gate.py),
        #  the model is asked to quote the Qur'an by reference only; for every other account the prompt is as it was
        from agentic_core.ai import quran_arabic_gate as _qag1956
        prompt = _qag1956.instructed(prompt)
        from agentic_core.ai import model_roles as _mr2002
        #  W2002/W2003 - each outside provider this call considered (its role, model named or not, money), collected
        with _dc899.declared(data_class), _mr2002.collecting() as _calls2002:
            res = await self._complete(prompt, agent=agent, timeout=timeout, prefer_external=prefer_external,
                                       prefer=prefer, user_text=user_text, _dc_checks=_checks899,
                                       _order_note=_order1507)
            res["data_class"] = _dc899.provenance(data_class, _checks899, bool(res.get("is_external")))
            res["outside_call"] = list(_calls2002)
        #  W1507 - a call that asked for an external model is told where the in-house model stood in its order: first
        #  whenever one was reachable, whatever it asked. A refusal made no order, so it carries none
        if _order1507:
            res["prefer_external"] = _order1507
        #  W738 - the Arabic rule, once, on whatever served (refusals carry no composed text). W1956 (P6.18 clause 2): with
        #  the Qur'an Arabic gate before it for the Owner's review accounts (quran_arabic_gate.ruled; exactly W738's rule
        #  for every other account)
        if not res.get("refused"):
            from agentic_core.religious_domain.composed_text import apply_arabic_rule
            _out1956, _rec1956 = _qag1956.gate_if_open(res.get("output"), agent)
            res["output"], res["arabic"] = apply_arabic_rule(_out1956, language)
            if _rec1956 is not None:
                res["arabic"] = {**res["arabic"], "quran_gate": _rec1956}
            #  G184 (W3543, its review) - a model's words about a verse are not handed on (religious_domain/verse_commentary.py)
            if not str(res.get("served_by") or "native").startswith("native"):
                from agentic_core.religious_domain import verse_commentary as _vc184
                res["output"] = _vc184.ruled(res["output"], agent)
        return res

    async def _complete(self, prompt: str, agent: str = "assistant",
                        timeout: float = 30.0, prefer_external: bool = False,
                        prefer: str = "auto", user_text: Optional[str] = None,
                        _dc_checks: Optional[List[Dict[str, Any]]] = None,
                        _order_note: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        #  W640 - `user_text` is the caller's statement of which words the PERSON wrote. Only the floor
        #  reads it (a served model is given the whole prompt and nothing is duplicated into it); without
        #  it the floor attributes nothing to the person.
        #  W734 (FU-932) - the faith ruling screen, for the routes that call the orchestrator directly (the
        #  console, products, the fabric, the C-Suite). The gateway screens before it reaches here.
        #  W2909 review 2 - the private path refuses too: the static guard reads `._complete(` calls, and this holds
        #  for a call it cannot read (a reflected name, a bound method handed on)
        _refused2909r2 = _ungated("complete", agent)
        if _refused2909r2 is not None:
            return _refused2909r2
        from agentic_core.religious_domain.composed_text import faith_ruling_refusal
        _faith = faith_ruling_refusal(user_text, "request")
        if _faith:
            return {"output": f"[CONSTITUTIONAL REFUSAL] {_faith['message']}", "served_by": "constitutional_policy_gate",
                    "is_external": False, "resources_tried": [], "refused": True, "faith_refusal": _faith,
                    "model_tokens": None, "model_tokens_basis": REFUSED_TOKENS_BASIS}   # W741 (S18.1)
        # §6/§7 user design control over WHICH owned tier serves:
        #   "auto"   — in-house-first selection (local model → native floor → opt-in external)
        #   "native" — force the deterministic native FLOOR (fast · free · reproducible)
        #   "local"  — require the local owned model (Ollama), falling back to the floor if it is unavailable
        if prefer == "native":
            order = ["native"]
        elif prefer == "local":
            order = ["ollama", "native"]   # require the local model first; floor only as graceful fallback
        elif prefer.startswith("ollama:") or prefer.startswith("local:"):
            # route to a SPECIFIC owned local model by name (floor fallback if it cannot serve)
            order = [f"ollama:{prefer.split(':', 1)[1]}", "native"]
        else:
            #  FU-2187 (merged round G59; P3.32) - the local runtime's model list is read OFF THE EVENT LOOP: select()
            #  may read it (a blocking call, up to UP_CHECK_TIMEOUT_S while the runtime hangs), so it runs in a worker
            #  thread and no other request waits on the up-check
            order = _reorder_by_health(await asyncio.to_thread(
                lambda: registry.select(prefer_external=prefer_external)))
            if not prefer_external:                # W1242 (OWNER RULING 2026-11-22) - no in-house model: external next
                order = _external_before_floor(order)
            #  W1507 - the recorded health sorts what stands ahead of the floor by its record, which could put an
            #  external a caller asked for ahead of an in-house model that is up; it never stands ahead of one
            order = _in_house_first(order)
        #  G29 review 1 (W3007, P15.10) - AN ENTITY'S WORK REACHES ONLY A MODEL ITS LICENCE SCOPE ALLOWS, whatever the
        #  caller prefers: for a run carrying an entity (the run's chain, server-side) every resource outside the scope
        #  is taken out of the order before anything is tried - an outside model always, a local one whose class is not
        #  commercial-use - and the floor stays. An unread chain keeps the floor alone (capability_scope.scoped_order)
        from agentic_core import capability_scope as _cs3007
        order, _out_of_scope3007 = _cs3007.scoped_order(order)
        if _order_note is not None and prefer_external:    # W1507 - read before anything in the order is tried
            _order_note.update(_external_ask(prefer, order))
            if _out_of_scope3007:
                _order_note["licence_scope"] = {
                    "taken_out": list(_out_of_scope3007), "scope": _cs3007.LICENCE_SCOPE,
                    "basis": "the run is an entity's: a resource outside its licence scope is never tried, whatever "
                             "the call asks (OS-02b, W3007, P15.10)"}
        tried: List[str] = [f"{n} (outside the entity's licence scope, skipped)" for n in _out_of_scope3007]
        _fire("cognitive", f"native.{agent}", f"orchestrate: {prompt[:60]}", 0.5)
        for name in order:
            if name != "native" and _breaker_open(name):
                tried.append(f"{name} (circuit-open, skipped)")   # §6×§8 (W278) — honest skip
                continue
            tried.append(name)
            if name == "native":
                _t0 = time.monotonic()
                out = native_engine.generate(prompt, agent, user_text=user_text)
                _observe_floor_serve()     # W658 - seen, whether or not the throttled row below is written
                _record_floor_serve(_t0)   # W458 — the floor serve is RECORDED (throttled), so status can follow it
                _fire("motor", f"native.{agent}", "served by native engine", 0.4)
                return {"output": out, "served_by": "native", "is_external": False, "resources_tried": tried,
                        "model_tokens": None, "model_tokens_basis": FLOOR_TOKENS_BASIS}   # W741 (S18.1)
            _t = time.monotonic()
            try:
                # §6 (W353) — the OUTER bound must not undercut the owned model's own adaptive
                # budget: for a local (ollama) route, _run_model self-bounds by the W323 budget
                # (≤180s), so the outer guard is set generously above it (a hard backstop, not the
                # governing cap). The 30s clamp here was the real self-inflicted ceiling — it fired
                # before the budget could act, failed every substantial completion, and the
                # resulting false failures demoted a healthy owned model below the floor.
                _is_local = (name == "ollama" or name.startswith("ollama:"))
                _outer = 200.0 if _is_local else timeout
                out = await asyncio.wait_for(self._run_model(name, prompt), _outer)
                #  W741 (S18.1) - the count the model's server reported travels ON the text; plain text (a
                #  resource that does not count, or a substitute) has none, and that reads as null, never 0
                _mt = getattr(out, "model_tokens", None)
                _mt_basis = (getattr(out, "model_tokens_basis", None)
                             or f"NOT COUNTED - {name} served this and this platform reads no token count from "
                                "it; null, never 0")
                if out and out.strip():
                    if name in ("anthropic", "openai") and _dc_checks is not None:   # W899 (FU-610) - what was sent
                        #  it was sent, so its checks had passed (_dc_send899, before the client was built)
                        _dc_checks.append({"provider": name, "send": True,
                                           "why": f"sent: the call declared {_dc899.current()}, which is not barred"})
                    _record_model(name, True, _t, tokens=_mt)    # learned: this model performed
                    _organism_report(name, True)         # §6×§8 (W278) — breaker heals on success
                    _fire("motor", f"native.{agent}", f"served by {name}", 0.5)
                    return {"output": out, "served_by": name,
                            "is_external": name in ("anthropic", "openai"), "resources_tried": tried,
                            "model_tokens": _mt, "model_tokens_basis": _mt_basis}
                _record_model(name, False, _t, tokens=_mt)   # empty output = failure; its count was still spent
                _organism_report(name, False)            # §6×§8 (W278) — raises immune + breaker
            except ResourceSkipped as sk:
                if name in _dc899.OUTSIDE_MODELS:
                    _pm181.stayed(sk.reason)             # what the page says of an ask that was not sent
                # W458 — not attempted ≠ failed: annotate like the circuit-open skip, record NOTHING
                tried[-1] = f"{name} ({sk.reason}, skipped)"
                if isinstance(sk, DataClassRefused) and _dc_checks is not None:      # W899 (FU-610)
                    _dc_checks.append({"provider": name, "send": False, "why": sk.reason})
                continue
            except (asyncio.CancelledError, GeneratorExit) as _ended1762:
                #  W1762 (P3.30) - an attempt whose task is cancelled (or whose caller is closed) is recorded with how
                #  it ended and spent as a finished one, judges no model and opens no breaker; the cancellation is
                #  re-raised, so it still cancels
                _record_model(name, False, _t,
                              ended="cancelled" if isinstance(_ended1762, asyncio.CancelledError) else
                              "closed by the caller")
                raise
            except Exception as _e2708:
                _record_model(name, False, _t)           # error/timeout = failure
                _organism_report(name, False)
                #  W2708 - the local model was there and ran out of time: said so, not "no AI model is connected"
                if (name == "ollama" or name.startswith("ollama:")) and "Timeout" in type(_e2708).__name__:
                    from agentic_core.ai.native.model_resource import note_local_unanswered as _nlu2708
                    _nlu2708()
                continue
        # the native floor guarantees we never reach here, but be safe:
        out = native_engine.generate(prompt, agent, user_text=user_text)
        _observe_floor_serve()     # W658 - the last-resort floor return is a call seen, like the first
        return {"output": out, "served_by": "native", "is_external": False, "resources_tried": tried,
                "model_tokens": None, "model_tokens_basis": FLOOR_TOKENS_BASIS}   # W741 (S18.1)

    async def ensemble(self, prompt: str, agent: str = "ensemble", models: Optional[List[str]] = None,
                       synthesize: bool = True, timeout: float = 30.0,
                       user_text: Optional[str] = None) -> Dict[str, Any]:
        """§6 — run a prompt across MULTIPLE owned models in parallel, then synthesise a consensus. Owned
        orchestration as a composable resource. Defaults to the discovered local models (each routed by name)
        plus the native floor; every member reports which owned resource served it."""
        _refused2909 = _ungated("ensemble", agent)          # W2909 - no gate consulted, no model
        if _refused2909 is not None:
            return {**_refused2909, "prompt": (prompt or "")[:200]}
        if not models:
            # W276 — default orchestration draws on the ACTIVE estate (discovered minus retired)
            from agentic_core.ai.native.model_resource import active_local_models
            lm = await asyncio.to_thread(active_local_models)         # FU-2187 - off the event loop
            models = ([f"ollama:{m}" for m in lm] + ["native"]) if lm else ["native"]
        models = [m for m in models if m][:5]
        _fire("cognitive", f"native.{agent}", f"ensemble across {len(models)} owned models", 0.6)
        results = await asyncio.gather(
            #  W803 (FU-983 R4[7]) - the person's words travel with each member, so the floor states their subject
            *[self.complete(prompt, agent=f"{agent}-{i}", prefer=m, timeout=timeout, user_text=user_text)
              for i, m in enumerate(models)],
            return_exceptions=True)
        members: List[Dict[str, Any]] = []
        for m, r in zip(models, results):
            if isinstance(r, Exception):
                members.append({"model": m, "error": str(r)[:160]})
            else:
                members.append({"model": m, "served_by": r.get("served_by"),
                                "is_external": r.get("is_external", False), "output": r.get("output", ""),
                                #  W655 (ledger v15 R4.1) - what was tried for THIS member, as /complete reports it
                                "resources_tried": r.get("resources_tried")})
        synthesis = None
        produced = [x for x in members if x.get("output")]
        #  W655 (R4.1) - A CONSENSUS NEEDS TWO DIFFERENT SERVERS. With no model serving, every member is the
        #  same deterministic engine: one answer given N times, and a third copy was labelled "Consensus".
        _servers = sorted({str(x.get("served_by")) for x in produced})
        #  W759 (FU-1093) - AND THE FLOOR IS NOT A SECOND MIND. With one model running, its member and the
        #  deterministic floor were two 'servers', so one model wrote a consensus of itself and a frame. A consensus
        #  needs two different MODEL servers; the floor's answer is kept as a member but does not make one.
        _model_servers = [s for s in _servers if not s.startswith("native")]
        if synthesize and len(produced) > 1 and len(_model_servers) > 1:
            combined = "\n\n".join(f"[{x['model']} · served by {x.get('served_by')}]:\n{x['output'][:800]}" for x in produced)
            syn = await self.complete(
                "You are an ensemble synthesiser. Given these model outputs for the SAME prompt, produce the "
                "single best consensus answer — combine strengths, resolve disagreements, and note any genuine "
                f"divergence.\n\nPrompt: {prompt}\n\nMODEL OUTPUTS:\n{combined}\n\n"
                "## Consensus Answer\n## Notable Agreement / Disagreement", agent=f"{agent}-synth",
                prefer="auto", timeout=timeout)
            synthesis = {"output": syn.get("output", ""), "served_by": syn.get("served_by")}
        #  W642 (FU-646, ledger v14 R4) - THE METHOD IS COMPUTED FROM WHAT RAN. It named a consensus synthesis
        #  on every response, including one member with nothing to synthesise.
        if synthesis is not None:
            method = f"parallel ensemble across {len(members)} owned model(s) → consensus synthesis"
        elif synthesize and len(produced) > 1 and len(_model_servers) == 1 and len(_servers) > 1:
            method = (f"{len(produced)} member(s) answered but only ONE model served ({_model_servers[0]}); the other "
                      f"answer is the deterministic floor's frame, which is not a second view, so no consensus was "
                      f"synthesised")
        elif synthesize and len(produced) > 1 and len(_servers) <= 1:
            method = (f"{len(produced)} member(s) were requested and ONE resource served all of them "
                      f"({_servers[0] if _servers else 'none'}): one answer given {len(produced)} times, so no "
                      f"consensus was synthesised")
        elif not synthesize:
            method = f"parallel ensemble across {len(members)} owned model(s); no synthesis was requested"
        else:
            method = (f"{len(produced)} of {len(members)} member(s) produced output; a synthesis needs two, "
                      f"so none ran and there is no consensus")
        return {"prompt": prompt[:200], "models_run": models, "members": members, "synthesis": synthesis,
                "models_run_basis": "the models REQUESTED; `distinct_servers` says what actually served",
                "distinct_servers": _servers,
                "method": method}

    async def _run_model(self, name: str, prompt: str) -> str:
        #  W2909 review 2 - THE ONE PLACE A MODEL IS ASKED (the local runtime, and the outside one through
        #  _run_outside2002) refuses outside an admitted run, whoever reached it: no model runs, the halt is chained
        if _ungated("model", name) is not None:
            raise ResourceSkipped(name, "refused: no policy gate was consulted for this call")
        if name == "ollama" or name.startswith("ollama:"):
            # AI_DISABLE_LOCAL=1 means NO local inference at all (deterministic deployments / the test suite),
            # even for a directly-named model route — fall through to the native floor.
            if os.getenv("AI_DISABLE_LOCAL", "").lower() in ("1", "true", "yes"):
                raise ResourceSkipped(name, "disabled by config")   # W458 — a skip, not a failure
            import json as _json
            import httpx
            # "ollama" → the default model; "ollama:<name>" → that specific owned local model.
            # W276 — the default local model honours the PROMOTED lifecycle default (persisted),
            # falling back to the OLLAMA_MODEL env; explicit ollama:<name> stays the user's choice.
            # W492 (FU-183) — an ATTEMPT may use the configured name even when nothing is installed
            # (the call simply fails); only a surface reporting what SERVES must say the floor.
            from agentic_core.ai.native.model_resource import (effective_default_local,
                                                              configured_default_local)
            model = (name.split(":", 1)[1] if ":" in name
                     else (effective_default_local() or configured_default_local()))
            #  W2507 (O04, P12.7; merged round G20) - no default local name is in code: with none promoted,
            #  OLLAMA_MODEL unset and (fix481e) no model installed to choose from, no model is named, so nothing is
            #  asked of the runtime (a skip, the floor serves)
            if not model:
                raise ResourceSkipped(name, "no local model is named: none is promoted, OLLAMA_MODEL is unset and the "
                                            "local runtime lists no model to choose")
            #  G138 (FU-3428) - THE COVERAGE GATE: a model larger than the reflex_routing band is used only when its
            #  slot's coverage row is complete (agentic_core/ai/native/coverage.py); otherwise a skip, the floor
            #  serves and the record (resources_tried) says why. A small model keeps its status from before G138
            from agentic_core.ai.native import coverage as _cov138
            _g138 = _cov138.admit_local(model)
            if not _g138["admitted"]:
                raise ResourceSkipped(name, f"held by the coverage gate: {_g138['why']}")
            from agentic_core.religious_domain import verse_commentary as _vc184
            prompt = _vc184.told(prompt)        # G184 (W3543, its review) - every model, in one sentence; the floor is none
            url = os.getenv("OLLAMA_URL", "http://localhost:11434/api/generate")
            # §6 (W323) — the owned model can actually SERVE: the old read=25.0 hard cap was a
            # self-inflicted ceiling (real warm node generation measured ~72s), so the owned model
            # was demoted on every substantial cascade prompt. STREAMING applies the read timeout
            # PER CHUNK (a healthy generation keeps emitting), and the WHOLE attempt is bounded by
            # an ADAPTIVE budget from the learning loop's real measured latency (2× recent avg,
            # floor 25s, ceiling 180s; a generous 90s while unmeasured) — demotion now reflects
            # real inability, never the cap.
            # W375 — the budget is sized from SUCCESSFUL latencies, never from an average that
            # includes the timeouts it caused. The old formula (2 x avg-of-all-rows, floor 25s) was
            # self-reinforcing: measured live, ollama's all-row avg was 17.5s -> a 35s budget, while
            # a real generation needs ~98s. Every substantial call was killed at 35s, each kill was
            # recorded as a failure, and the average sank further — success rate 15%, the owned
            # model demoted below the floor, and users served template text while /native-ai/status
            # still reported a healthy real model. The floor is now 120s for a LOCAL model because
            # the code's own cold-load note (20-30s to first token) makes 25s unattainable by
            # construction; the 180s ceiling and the 200s outer bound are unchanged.
            # This whole branch IS the local route (guarded by `name == "ollama" or
            # name.startswith("ollama:")` above), so the local floor applies unconditionally. An
            # earlier version tested `model`, which by then holds the BARE model name (the tag alone)
            # — never prefixed — so the local floor silently never applied and the budget stayed at
            # 1.5x p90 ~= 35s. The elapsed time gave it away: exactly the old ceiling.
            budget = local_model_budget_s()
            # §6 (W353) — the per-chunk read timeout must survive a COLD model load (first token
            # can take 20-30s while the model loads into memory), otherwise the first substantial
            # call after idle false-fails and starts poisoning the health score. 60s per-chunk;
            # the adaptive budget still bounds the whole attempt.
            # W379 — 60s per-chunk was still too tight for a COLD load on this hardware: a journey-scale
            # prompt produced no first token inside it, so the stream timed out at ~66s and every
            # stage fell to the floor (measured: 11/11 journey stages served by the floor while the
            # budget was correctly 180s). The whole attempt is already bounded by that budget, so
            # this only needs to detect a genuinely dead stream — not to police total duration.
            to = httpx.Timeout(connect=5.0, read=120.0, write=5.0, pool=5.0)

            async def _stream_generate() -> str:
                chunks: List[str] = []
                final: Optional[Dict[str, Any]] = None     # W741 - Ollama's last object carries its count
                async with httpx.AsyncClient(timeout=to) as client:
                    async with client.stream("POST", url, json={"model": model, "prompt": prompt,
                                                                "stream": True,
                                                                **({"options": dict(LOCAL_REQUEST_OPTIONS)}
                                                                   if LOCAL_REQUEST_OPTIONS else {})}) as r:
                        async for line in r.aiter_lines():
                            if not line.strip():
                                continue
                            try:
                                j = _json.loads(line)
                            except Exception:
                                continue
                            chunks.append(j.get("response", ""))
                            if j.get("done"):
                                final = j
                                break
                return ollama_counted("".join(chunks), final)

            return await asyncio.wait_for(_stream_generate(), timeout=budget)
        if name in ("anthropic", "openai"):
            return await self._run_outside2002(name, prompt)   # W2002/W2003 - the role's model, admitted in money
        raise ResourceSkipped(name, "unknown resource")   # W458 — nothing was attempted

    async def _run_outside2002(self, name: str, prompt: str) -> str:
        """W2002 (P7.2) and W2003 (P7.3) - ONE OUTSIDE CALL. The class of what it carries first (W899); then the model
        the Owner's setting names for the runtime role (agentic_core/ai/model_roles.py: none named, or two providers'
        keys and no order, is a skip, never a provider's failure); then the call admitted once in money
        (spend_ledger.admit_call, before the client is built: a refusal is a skip, the floor serves); then the hourly
        cap (W335; a refusal releases the reservation). Sent, it is settled from the usage its server reports (uncertain
        without one), and the call evidence (model_roles.note) says each step. No model is named in this file."""
        prompt = _pm181.outside_text(prompt)             # OWNER RULING 2026-12-27 - without what earlier requests said
        _dc_send899(name, prompt)                        # W899 (FU-610) - the class of what it carries, first
        #  G184 (W3543, its review) - the platform's own sentence, after the reading of what the person's words are
        from agentic_core.religious_domain import verse_commentary as _vc184
        prompt = _vc184.told(prompt)
        from agentic_core.ai import model_roles as _mr2002, spend_ledger as _sl2003
        max_out = int(os.getenv("GATEWAY_MAX_TOKENS", "4096"))
        adm = _sl2003.admit_call(name, prompt, max_output=max_out)
        _mr2002.note(adm["evidence"])
        if not adm["send"]:
            raise ResourceSkipped(name, adm["why"])
        try:
            self._external_budget_check(name)          # §6 (W335) — spend guard on the REAL spend path
        except ResourceSkipped as sk:
            _sl2003.close_call(adm, sent=False, reason=sk.reason)
            raise
        sent = False
        try:
            if name == "anthropic":
                import anthropic
                client = anthropic.AsyncAnthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))
                sent = True
                _pm181.went(name)
                msg = await client.messages.create(model=adm["model"], max_tokens=max_out,
                                                   messages=[{"role": "user", "content": prompt}])
                text, usage, reported = msg.content[0].text, getattr(msg, "usage", None), getattr(msg, "model", None)
            else:
                from openai import AsyncOpenAI
                client = AsyncOpenAI(api_key=os.getenv("OPENAI_API_KEY"))
                sent = True
                _pm181.went(name)
                comp = await client.chat.completions.create(model=adm["model"], timeout=25, max_tokens=max_out,
                                                            messages=[{"role": "user", "content": prompt}])
                text = comp.choices[0].message.content or ""
                usage, reported = getattr(comp, "usage", None), getattr(comp, "model", None)
        except BaseException as exc:
            _sl2003.close_call(adm, None, sent=sent,
                               reason=f"nothing was sent: the client could not be built ({type(exc).__name__})")
            raise
        _sl2003.close_call(adm, usage, sent=True, reported_model=reported)     # W2003 - settled, exactly or uncertain
        return external_counted(text, usage, name)   # W870

    _external_calls: List[float] = []   # timestamps of external attempts (sliding hour window)
    _budget_logged_at: float = 0.0

    def _external_budget_check(self, provider: str) -> None:
        """§6 (W335) — an enabled external key is no longer UNBOUNDED: the audit found the
        anti-runaway guard (GATEWAY_RPM) never covered the branch where external spend actually
        happens. A sliding-hour cap (EXTERNAL_MAX_CALLS_PER_HOUR, default 60) bounds external
        attempts; on breach the call is refused (raises → the cascade falls to the owned floor)
        and the breach is UEG-logged once per window. Virtual-cost honesty: this bounds CALLS —
        per-token spend caps stay an Owner configuration decision."""
        cap = int(os.getenv("EXTERNAL_MAX_CALLS_PER_HOUR", "60"))
        now = time.time()
        cls = type(self)
        cls._external_calls = [t for t in cls._external_calls if now - t < 3600]
        if len(cls._external_calls) >= cap:
            if now - cls._budget_logged_at > 300:
                cls._budget_logged_at = now
                try:
                    from agentic_core.gaas.v5 import UEGLogger
                    UEGLogger().log({"type": "ai.external_budget_breach", "provider": provider,
                                     "cap_per_hour": cap, "attempts_in_window": len(cls._external_calls),
                                     "note": "external call refused — serving falls to the owned floor"})
                except Exception:
                    pass
            # W458 — a spend-policy refusal is a SKIP, not the provider failing
            raise ResourceSkipped(provider, f"hourly external budget reached ({cap}/hour)")
        cls._external_calls.append(now)

    def _immune_threat(self) -> str:
        """Current immune threat level — the living organism's self-protection signal."""
        try:
            from agentic_core.organism.immune import immune
            return immune.status().get("threat_level", "NOMINAL")
        except Exception:
            return "NOMINAL"

    # §6↔§7 "the fabric is the bus": the swarm can autonomously SELECT fabric resources for
    # decomposed goals — restricted to LIGHT, BOUNDED, side-effect-free handlers (readings, checks,
    # single completions). Cognition-heavy engines (the staged PI pipelines, cascades) stay
    # human-composed — the tree must not silently multiply its own cost.
    _TREE_FABRIC_ALLOWED = (
        "compliance", "products_catalogue", "capital_fund", "resource_optimizer",
        "federation_mesh", "omnimedia", "immune", "self_healing", "metabolic",
        "circadian", "genome", "digital_twin",
    )

    def _match_fabric_resource(self, text: str) -> Optional[tuple]:
        """Deterministic capability match: score each ALLOWED fabric resource by how many of its
        registry capability/name words (≥5 chars) appear in the node's task text. ≥2 hits → a match
        (returns (resource_id, hits)); below → None. No AI, no guessing — the match reason is the
        word overlap itself."""
        import re as _re
        try:
            from agentic_core.api.resource_fabric import _BY_ID
        except Exception:
            return None
        low = f" {(text or '').lower()} "
        best_hits, best_rid = 0, None
        for rid in self._TREE_FABRIC_ALLOWED:
            r = _BY_ID.get(rid)
            if not r:
                continue
            words = set()
            for cap in (r.get("capabilities") or []):
                words.update(_re.findall(r"[a-z]{5,}", str(cap).lower()))
            words.update(_re.findall(r"[a-z]{5,}", str(r.get("name", "")).lower()))
            hits = sum(1 for w in words if w in low)
            if hits > best_hits:
                best_hits, best_rid = hits, rid
        return (best_rid, best_hits) if best_rid and best_hits >= 2 else None

    def _plan_tree(self, goal: str) -> List[Dict[str, Any]]:
        """Autonomously decompose a goal into a workflow TREE (DAG): a framing node, several
        investigation branches that run in PARALLEL (adapted to the goal's content), a synthesis that
        depends on all branches, and a critical review. Honest: a principled analytical decomposition —
        real dependency structure + real per-node in-house reasoning; the branch set adapts to the goal."""
        g = (goal or "").lower()
        nodes: List[Dict[str, Any]] = [
            {"id": "frame", "role": "framing analyst", "depends_on": [],
             "task": f"Frame the goal precisely: scope, success criteria, and the key questions to resolve. Goal: {goal}"},
        ]
        branches: List[tuple] = [
            ("research", "research analyst", "Gather the key facts, prior art, and constraints relevant to the goal."),
            ("design", "solution designer", "Design the approach and the main options to achieve the goal."),
        ]
        # W506 (P2.8(1)) — the rules moved to `derived_branches` at module level, because the Genesis
        # journey needs the SAME ones and a second copy of a keyword list drifts the first time either is
        # edited. This is the only place they are applied to a swarm tree.
        for _d in derived_branches(goal):
            branches.append((_d["id"], _d["role"], _d["task"]))
        for bid, role, task in branches:
            nodes.append({"id": bid, "role": role, "depends_on": ["frame"], "task": task})
        nodes.append({"id": "synthesise", "role": "chief synthesiser", "depends_on": [b[0] for b in branches],
                      "task": "Synthesise the branch outputs into one coherent recommendation/plan for the goal."})
        nodes.append({"id": "review", "role": "critical reviewer", "depends_on": ["synthesise"],
                      "task": "Critically review the synthesis: gaps, risks, and a clear go/no-go with next actions."})
        return nodes

    async def _plan_tree_adaptive(self, goal: str, timeout: float) -> tuple:
        """§6 (W283) — the swarm's OWN intelligence plans the decomposition when a REAL owned model
        is available; the deterministic keyword template remains the honest floor. Returns
        (nodes, planner) with planner ∈ {"swarm_planned", "deterministic_template"} — never a
        fabricated 'AI-planned' label when the floor served, and any structural defect in the
        model's plan (multiple roots, unknown/forward deps, <3 nodes) falls back deterministically."""
        import os as _os
        from agentic_core.ai.native.model_resource import ollama_up, external_allowed
        can_plan = await asyncio.to_thread(ollama_up) or (external_allowed() and   # FU-2187 - off the event loop
                                   (_os.getenv("ANTHROPIC_API_KEY") or _os.getenv("OPENAI_API_KEY")))
        if not can_plan:
            return self._plan_tree(goal), "deterministic_template"
        try:
            res = await self.complete(
                "Decompose this goal into a workflow tree of 4-7 nodes. Reply ONLY with lines in "
                "this exact format:\nid | role | task | comma-separated-dependency-ids (or '-' for none)\n"
                "Rules: ids are single lowercase words; exactly ONE root node with no dependencies; "
                "every other node depends only on EARLIER ids; the LAST node synthesises the branches.\n"
                f"Goal: {goal}", agent="tree-planner", timeout=timeout)
            if res.get("served_by") == "native":
                return self._plan_tree(goal), "deterministic_template"   # the floor cannot genuinely plan
            nodes: List[Dict[str, Any]] = []
            ids: set = set()
            for ln in (res.get("output") or "").splitlines():
                parts = [p.strip() for p in ln.split("|")]
                if len(parts) != 4 or not parts[0] or " " in parts[0]:
                    continue
                nid = parts[0][:24].lower()
                deps = ([] if parts[3] in ("-", "") else
                        [d.strip().lower() for d in parts[3].split(",") if d.strip()])
                if nid in ids or any(d not in ids for d in deps):
                    continue                       # duplicate/forward/unknown dep → drop the line
                nodes.append({"id": nid, "role": parts[1][:60], "task": parts[2][:300],
                              "depends_on": deps})
                ids.add(nid)
                if len(nodes) >= 8:
                    break
            roots = [n for n in nodes if not n["depends_on"]]
            if len(nodes) >= 3 and len(roots) == 1 and nodes[-1]["depends_on"]:
                return nodes, "swarm_planned"      # a valid, genuinely model-planned DAG
        except Exception:
            pass
        return self._plan_tree(goal), "deterministic_template"

    async def orchestrate_tree(self, goal: str, context: str = "", max_parallel: int = 4,
                               prefer_external: bool = False, timeout: float = 30.0,
                               user_text: Optional[str] = None, account: Optional[str] = None) -> Dict[str, Any]:
        """Plan + run an autonomous workflow TREE for a goal — the living-organism cascade: the goal is
        decomposed into a dependency tree, executed IN-HOUSE-FIRST per node with PARALLEL branches,
        biomimetically mediated (immune-throttled parallelism + biobus nervous signals + the learning
        loop via complete()). Every node reports which OWNED resource served it; never fabricated.
        W1705 - `account`: the signed-in account the run is for, as the route read it (agentic_core/api/ueg.py,
        account_to_stamp); the run's ledger event, which carries the goal, is written under it."""
        _refused2909 = _ungated("orchestrate_tree", "tree")  # W2909 - no gate consulted, no model
        if _refused2909 is not None:
            return {**_refused2909, "goal": goal}
        nodes, planner = await self._plan_tree_adaptive(goal, timeout)
        by_id = {n["id"]: n for n in nodes}
        threat = self._immune_threat()
        # BIOMIMETIC HOMEOSTASIS (§8 → §6): admit cognitive work as a function of the living-organism state
        # (immune threat and the measured-health recommendation; the ATP term is a simulator that cannot lower
        # the cap on the current model) and of the S18.1 work budget behind its switch; and FEED the cognitive
        # demand back into the ATP simulator. Fail-CLOSED (W742): an organism that cannot be read admits 1.
        #  W2501 (P12.2, FU-2139) - the run's chain (molecular/run_cost.run_for, set by the fabric's run) is passed
        _own2501, _vsb2501 = __import__("agentic_core.molecular.run_cost", fromlist=["chain"]).chain()
        homeo = homeostasis.assess(demand_nodes=len(nodes), requested_parallel=max_parallel,
                                   owner_id=_own2501, vsb_id=_vsb2501)
        max_parallel = max(1, int(homeo["max_parallel"]))
        _fire("cognitive", "native.tree", f"plan {len(nodes)} nodes ({homeo['posture']}): {goal[:48]}", 0.6)

        results: Dict[str, Dict[str, Any]] = {}
        fabric_drawn: set = set()   # each fabric resource is drawn ONCE per run (downstream nodes
                                    # inherit its genuine result through the dependency context)

        async def run_node(nid: str) -> tuple:
            n = by_id[nid]
            dep_ctx = "\n\n".join(f"[{d}] {results[d]['output'][:600]}" for d in n["depends_on"] if d in results)
            # W505 (P2.1) — THE LITERAL "\n". These two blocks were written inside f-string
            # EXPRESSIONS with a doubled backslash before the n, and in a normal string literal that is
            # a backslash followed by the letter n, not a newline. Measured: the node's prompt ran the
            # context, the goal and the upstream inputs together on ONE line with the escape visible as
            # text (the exact before/after is in W505's commit message, where no guard reads it), so
            # `_field` (which takes .splitlines()[0]) swallowed everything after a label, and `_sections`
            # could not see a header that was never on its own line. Built as plain statements instead:
            # a backslash in an f-string expression is what produced this, and is only legal from 3.12.
            ctx_block = f"Overall context:\n{context[:600]}\n\n" if context else ""
            dep_block = f"Inputs from upstream nodes:\n{dep_ctx}\n\n" if dep_ctx else ""
            prompt = (
                f"You are the '{n['role']}' agent in Workstation's native swarm, executing node '{nid}' "
                f"of an autonomously-planned workflow tree.\n"
                + ctx_block
                + f"Overall goal: {goal}\n"
                + dep_block
                + f"Your task: {n['task']}\n\n## {nid} output"
            )
            #  W803 (FU-983 R4[7]) - each node carries the goal the person typed, so a floor node states its subject
            res = await self.complete(prompt, agent=f"tree:{nid}", timeout=timeout, prefer_external=prefer_external,
                                      user_text=user_text)
            # §6↔§7 — when a fabric resource genuinely matches this node's task, ALSO invoke its REAL
            # handler in-process and fold the genuine result into the node (honest provenance: resource
            # id + the kind the handler is + the endpoint serving the same logic + the word-overlap
            # score). Fail-soft: a fabric error never breaks the node.
            match = self._match_fabric_resource(f"{n['task']} {goal}")
            if match and match[0] not in fabric_drawn:
                rid, hits = match
                fabric_drawn.add(rid)
                try:
                    from agentic_core.api.resource_fabric import _run_real_resource
                    fr = await _run_real_resource(rid, {}, goal, "general")
                    if fr and not fr.get("error"):
                        # W491 (FU-159) — the node says which KIND of resource it drew: most of the
                        # tree-eligible ones only read state that was already there, and appending
                        # "ran <endpoint>" to the node output claimed a facility run for each of them.
                        res["fabric"] = {"resource": rid, "kind": fr.get("kind"),
                                         "kind_phrase": fr.get("kind_phrase"),
                                         "endpoint": fr.get("endpoint"), "match_hits": hits}
                        res["output"] = (res.get("output", "") +
                                         f"\n\n[fabric:{rid} — {fr.get('kind_phrase')}] " +
                                         str(fr.get("output", ""))[:400])
                        _fire("motor", "native.tree", f"node {nid} drew fabric resource {rid}", 0.5)
                except Exception:
                    pass
            return nid, res

        levels: List[List[str]] = []
        done: set = set()
        any_external = False
        while len(done) < len(nodes):
            ready = [n["id"] for n in nodes if n["id"] not in done and all(d in done for d in n["depends_on"])]
            if not ready:
                break  # dependency-cycle guard (the planner never produces one)
            levels.append(ready)
            for i in range(0, len(ready), max_parallel):       # bounded parallelism within the level
                chunk = ready[i:i + max_parallel]
                for nid, res in await asyncio.gather(*[run_node(x) for x in chunk]):
                    results[nid] = res
                    any_external = any_external or bool(res.get("is_external"))
                    done.add(nid)
                    _fire("motor", "native.tree", f"node {nid} served by {res['served_by']}", 0.4)

        final = (results.get("review") or results.get("synthesise") or {}).get("output", "")
        order = [n["id"] for n in nodes]

        # VBS GOVERNANCE (in-house integration): the OWNED VBS Quality + Document-Control systems govern
        # the in-house AI's output — a real ISO-aligned quality gate on the synthesis + a real SHA3-512
        # versioned commit to the document-control ledger. Best-effort: never breaks the orchestration.
        governance: Dict[str, Any] = None
        try:
            from agentic_core.vbs.registry import qms, dcms
            coverage_proxy = min(1.0, len(final.strip()) / 600.0)   # substantive synthesis ≈ "covered"
            # W449 (ledger 1.1's sibling) — a length proxy cannot fail on ≥600-char floor output; when every
            # node was floor-served the verdict is None ("not assessable"), never a pass.
            _all_floor = bool(results) and all((r or {}).get("served_by") == "native" for r in results.values())
            qms_passed = None if _all_floor else await qms.run_quality_gates(
                {"coverage": coverage_proxy, "stubs_found": not final.strip()})
            #  W1205 (FU-1845) - the seal has its own try: the DCMS ledger now refuses a commit it cannot keep and
            #  lets a failed write raise, which would drop the whole governance, the QMS verdict with it. The
            #  verdict is kept, and the record says the seal was not kept, and why.
            from agentic_core.config import StoreUnavailable as _SU1205
            _dcms_why = None
            try:
                dcms_hash = await dcms.commit_artifact(f"tree:{(goal or '')[:48]}",
                                                       {"goal": goal, "final": final[:2000], "nodes": len(nodes)},
                                                       "native.tree")
            except (_SU1205, OSError) as _dc_exc:
                dcms_hash = None
                _dcms_why = ("not kept: the tree's record could not be written to the document-control ledger "
                             f"({type(_dc_exc).__name__}: "
                             f"{str(getattr(_dc_exc, 'problem', _dc_exc)).split('; to repair it')[0][:600]})")
            governance = {"governed_by": "VBS QMS + DCMS (owned, real)",
                          "qms_passed": (None if _all_floor else bool(qms_passed)),
                          "qms_basis": ("not assessable — every node floor-served; the length proxy cannot fail"
                                        if _all_floor else "QMS gate on the synthesis length/stub proxies"),
                          "qms_coverage_proxy": round(coverage_proxy, 3),
                          "dcms_hash": dcms_hash, "dcms_algo": "sha3_512",
                          "dcms_version": (len(dcms.registry.get(f"tree:{(goal or '')[:48]}", []))
                                           if dcms_hash else None),
                          **({"dcms_basis": _dcms_why} if _dcms_why else {})}
            _fire("reflex", "native.tree",
                  f"VBS governance: qms={'not assessable' if _all_floor else 'pass' if qms_passed else 'fail'}", 0.4)
        except Exception:
            governance = None

        # VALIDATION (owned): a REAL difflib check — did the synthesis genuinely INTEGRATE the branches,
        # or just near-copy one? (difflib SequenceMatcher excels at near-duplication detection.) High
        # overlap with a single branch ⇒ not a real synthesis; moderate/low ⇒ genuine integration.
        validation: Dict[str, Any] = None
        try:
            from agentic_core.validation.accuracy_validator import AccuracyValidator
            av = AccuracyValidator(target_accuracy=0.85)
            overlaps = []
            for n in nodes:
                if n["depends_on"] == ["frame"] and n["id"] in results:
                    bo = results[n["id"]]["output"]
                    if bo.strip() and final.strip():
                        overlaps.append(float(av.validate_output(final, bo, task_type="SEMANTIC")["confidence"]))
            # §7 (W494, FU-135) — the abstain rule this run already applies to the QMS gate, the
            # minimax decision and the consensus was NOT applied here, so a difflib threshold over
            # floor TEMPLATE text emitted integrated:true and the page painted it emerald. When every
            # branch is the same scaffold, a low overlap measures the scaffold's variation, not a
            # synthesis. Same flag, same rule: floor-served branches are not assessable.
            _vf = bool(results) and all((r or {}).get("served_by") == "native" for r in results.values())
            if overlaps:
                max_ov = max(overlaps)
                validation = {"max_branch_overlap": round(max_ov, 3),
                              "integrated": (None if _vf else bool(max_ov < 0.85)),
                              "branches_checked": len(overlaps),
                              "integrated_basis": (
                                  "NOT ASSESSABLE — every branch was floor-served, so each output is "
                                  "the same deterministic scaffold; an overlap measured over templates "
                                  "says nothing about whether the branches were integrated"
                                  if _vf else
                                  "measured: the synthesis overlaps its closest branch by "
                                  f"{round(max_ov * 100)}%, below the 85% near-copy threshold"
                                  if max_ov < 0.85 else
                                  "measured: the synthesis near-copies one branch "
                                  f"({round(max_ov * 100)}% overlap, at or above the 85% threshold)"),
                              "method": "difflib SequenceMatcher (owned validation)"}
        except Exception:
            validation = None

        # MINIMAX DECISION (owned cognition): a REAL maximin decision over {proceed · refine · hold} under
        # worst-case stressors, grounded in the run's ACTUAL signals (QMS gate, immune threat, in-house,
        # coverage). The in-house AI uses an owned decision algorithm — not LLM text — to recommend.
        decision: Dict[str, Any] = None
        try:
            from agentic_core.cognition.minimax_optimizer import MinimaxOptimizer
            qms_ok = bool(governance) and governance.get("qms_passed") is not False   # W449: None ≠ failed
            cov = float((governance or {}).get("qms_coverage_proxy", 0.5))
            st = {"qms_passed": qms_ok, "immune": threat, "in_house": (not any_external), "coverage": cov}

            def _util(state: Dict[str, Any], action: str, stressor: str) -> float:
                base = {"proceed": 0.92, "refine": 0.84, "hold": 0.78}.get(action, 0.70)
                if not state["qms_passed"]:
                    base -= 0.15 if action == "proceed" else 0.05
                if state["immune"] != "NOMINAL":
                    base -= 0.12 if action == "proceed" else 0.04
                if not state["in_house"]:
                    base -= 0.05
                base += (state["coverage"] - 0.5) * 0.10
                sens = {"proceed": 0.30, "refine": 0.18, "hold": 0.10}.get(action, 0.20)
                smag = {"hypoxia": 1.0, "oxidative_burst": 0.8, "high_load": 0.6, "thermal_stress": 0.5}.get(stressor, 0.5)
                return max(0.0, base - sens * smag * 0.4)

            mm = MinimaxOptimizer(threshold=0.8)
            res = mm.evaluate_strategy(st, ["proceed", "refine", "hold"], _util)
            decision = {"recommendation": res["selected_action"], "consistency": round(float(res["consistency_score"]), 3),
                        "worst_case_utility": round(float(res["worst_case_utility"]), 3),
                        "method": "minimax adversarial (owned cognition)",
                        "stressors": ["hypoxia", "oxidative_burst", "high_load", "thermal_stress"]}
            _fire("cognitive", "native.tree", f"minimax decision: {res['selected_action']}", 0.5)
        except Exception:
            decision = None
        # W475 (ledger v4 R4.1) — a gate that could not assess is not a signal: the minimax is not fed an
        # unassessable proxy and recommends nothing; the consensus voter abstains (as the QMS voter already did).
        if decision is not None and (governance or {}).get("qms_passed") is None:
            decision = {"recommendation": None, "consistency": None, "worst_case_utility": None,
                        "method": decision.get("method"), "stressors": decision.get("stressors"),
                        "basis": "not assessable — the QMS gate could not assess this run (every node floor-served); "
                                 "no decision is made on an unassessable proxy"}

        # SWARM CONSENSUS (owned): the tree's INDEPENDENT owned checks VOTE — do they agree? Real
        # threshold consensus (agentic_core/swarm.ConsensusEngine) over the QMS · validation · minimax ·
        # immune signals. Consensus "proceed" ⇒ the independent governance/decision layers concur.
        consensus: Dict[str, Any] = None
        try:
            from agentic_core.swarm.conflict_resolution import ConsensusEngine
            # W449 (refuter F4) — a not-assessable QMS verdict is NOT a "caution" vote: the voter
            # ABSTAINS and the threshold is taken over the voters that actually voted.
            _qv = (governance or {}).get("qms_passed")
            voters = {
                "qms": "proceed" if _qv is True else "caution" if _qv is False else "abstain",
                # W494 — `integrated` is now three-state, and `None` is not a caution: it is an
                # abstention. A voter that could not assess does not vote.
                # W494 (refutation) — but `None` is not this consensus engine's abstention either: the
                # convention in the same dict is the STRING "abstain", which `_cast` and `abstained`
                # test for. `None != "abstain"`, so the voter was still counted in len(_cast) and still
                # diluted proceed_fraction exactly as the old "caution" vote did — the numbers were
                # unchanged from before the fix. It speaks the convention now.
                "validation": ("abstain" if (validation or {}).get("integrated") is None else
                               "proceed" if (validation or {}).get("integrated") else "caution"),
                "minimax": ("proceed" if (decision or {}).get("recommendation") == "proceed"
                            else "abstain" if (decision or {}).get("recommendation") is None else "caution"),
                "immune": "proceed" if threat == "NOMINAL" else "caution",
            }
            ce = ConsensusEngine(threshold=0.66)
            _cast = {v: c for v, c in voters.items() if c != "abstain"}
            for voter, choice in _cast.items():
                ce.record_vote("tree", voter, choice)
            agreed = ce.check_consensus("tree", len(_cast)) if _cast else None
            proceed_votes = sum(1 for c in _cast.values() if c == "proceed")
            consensus = {"reached": agreed is not None, "choice": agreed, "threshold": ce.threshold,
                         "votes": voters, "abstained": [v for v, c in voters.items() if c == "abstain"],
                         "proceed_fraction": round(proceed_votes / len(_cast), 3) if _cast else 0.0,
                         "method": "threshold consensus (owned swarm)"}
            if _qv is None:
                # W475 (refutation, ledger v4 R4.1) — the two voters left (validation, immune) are content-independent:
                # on a run the gate could not assess they cannot certify 'proceed'
                consensus.update({"reached": False, "choice": None, "proceed_fraction": None,
                                  "basis": "not assessable — the QMS gate could not assess this run; the remaining "
                                           "voters do not read the content"})
            _fire("cognitive", "native.tree", f"swarm consensus: {consensus.get('choice') or 'none'}", 0.4)
        except Exception:
            consensus = None

        # BIOMIMETIC SIGNAL TRANSDUCTION (owned): a Hill saturation transform of the run's consensus
        # strength. W437 — the old surface reported `latency_s` (nothing was timed; a constant formula
        # wearing a unit) and a `frequency` that provably never entered the result; both deleted, and
        # supra_threshold is stated for what it is: proceed_fraction >= K50.
        signal_response: Dict[str, Any] = None
        try:
            from agentic_core.signaling.empirical_transduction import EmpiricalSignalTransduction
            # W437 refuter catch: the old `(consensus or {}).get(..., 0.5)` fabricated the input when
            # consensus failed — 0.5 >= K50 reported "supra-threshold" for a run whose consensus was
            # never computed. No consensus → no signal_response, honestly absent.
            if consensus is None or consensus.get("proceed_fraction") is None:
                raise ValueError("consensus unavailable or not assessable — signal transduction has no input")
            strength = float(consensus["proceed_fraction"])
            casc = EmpiricalSignalTransduction(hill=4.5).transform(strength)
            act = float(casc["activation"])
            signal_response = {"input_strength": round(strength, 3), "activation": round(act, 4),
                               "supra_threshold": bool(casc["supra_threshold"]), "k50": casc["k50"],
                               "hill": casc["hill"], "basis": casc["basis"],
                               "method": "Hill saturation transform (owned signaling)"}
            _fire("sensory", "native.tree", f"signal transduction activation={act:.2f}", 0.4)
        except Exception:
            signal_response = None

        # UEG PROVENANCE (owned ledger): record this run to the real hash-chained SHA3-512 log (a linear chain)
        # audit ledger — the in-house AI's actions get verifiable, tamper-evident provenance. Best-effort.
        ueg_hash = None
        try:
            from agentic_core.ueg.registry import ueg_ledger
            #  W1705 - WHOSE RUN IT IS. A run for a signed-in account is written under it, stamped actor_verified, its
            #  own label kept as actor_process, so GET /api/v1/ueg/recent lists the goal back to that person and to an
            #  administrator only; a run for no account (sign-in off, or a caller holding none) is written as before
            ueg_hash = await ueg_ledger.log_event("native.tree.run", {
                "goal": (goal or "")[:200],
                "node_count": len(nodes),
                "parallel_levels": sum(1 for lv in levels if len(lv) > 1),
                "immune_threat": threat,
                "any_external": any_external,
                "qms_passed": (governance or {}).get("qms_passed"),
                "decision": (decision or {}).get("recommendation"),
            }, **({"actor": account, "actor_verified": True, "actor_process": "native.tree"} if account
                  else {"actor": "native.tree"}))
        except Exception:
            ueg_hash = None

        return {
            "goal": goal,
            "posture": "in-house-first",
            "tree": [{"id": n["id"], "role": n["role"], "depends_on": n["depends_on"]} for n in nodes],
            "levels": levels,
            "node_count": len(nodes),
            "parallel_levels": sum(1 for lv in levels if len(lv) > 1),
            "max_parallel": max_parallel,
            "immune_threat": threat,
            "homeostasis": homeo,   # §8→§6: how the living organism modulated this cognition (+ ATP expended)
            "governance": governance,
            "validation": validation,
            "decision": decision,
            "consensus": consensus,
            "signal_response": signal_response,
            "ueg_hash": ueg_hash,
            "ueg_ledger": ("hash-chained SHA3-512 log (owned; a linear chain - each event carries its parent's hash, so re-hashing verifies it; no Merkle tree is built)") if ueg_hash else None,
            "fabric_resources_drawn": sorted({(results[nid].get("fabric") or {}).get("resource")
                                              for nid in order if nid in results and results[nid].get("fabric")}
                                             - {None}),
            # §6 (W283) — WHO planned the decomposition: "swarm_planned" only when a real owned
            # model produced a valid DAG; otherwise the honest deterministic template.
            "planner": planner,
            "nodes": [{"id": nid, "role": by_id[nid]["role"], "depends_on": by_id[nid]["depends_on"],
                       "served_by": results[nid]["served_by"], "is_external": results[nid]["is_external"],
                       "data_class": results[nid].get("data_class"),     # W899 (FU-610) - declared, and decided
                       **({"prefer_external": results[nid]["prefer_external"]}    # W1507 - where in-house stood
                          if results[nid].get("prefer_external") else {}),
                       "fabric": results[nid].get("fabric"),
                       "output": results[nid]["output"]} for nid in order if nid in results],
            "final": final,
            "any_external": any_external,
        }

    async def swarm(self, agent: str, stages: List[Dict[str, str]],
                    context: str = "", prefer_external: bool = False,
                    timeout: float = 30.0, user_text: Optional[str] = None) -> Dict[str, Any]:
        """Run a bespoke agent-cascade tree: each stage = {role, instruction}. Each stage is
        completed in-house-first and feeds the next — a reconfigurable, reusable swarm resource.
        `timeout` bounds each stage's model attempt (a slow local model falls to the native floor)."""
        _refused2909 = _ungated("swarm", agent)             # W2909 - no gate consulted, no model
        if _refused2909 is not None:
            return _refused2909
        trace: List[Dict[str, Any]] = []
        carry = context
        external_used = False
        # §8→§6: a bespoke swarm cascade is cognitive work too — register its demand with the homeostatic
        # controller so it EXPENDS metabolic ATP (the cascade runs sequentially, so concurrency isn't capped,
        # but the metabolic loop + posture still apply). Best-effort; never blocks the cascade.
        #  W2501 (P12.2, FU-2139) - the run's chain (molecular/run_cost.run_for, set by the fabric's run) is passed
        _own2501, _vsb2501 = __import__("agentic_core.molecular.run_cost", fromlist=["chain"]).chain()
        homeo = homeostasis.assess(demand_nodes=len(stages), requested_parallel=1, owner_id=_own2501, vsb_id=_vsb2501)
        for i, stage in enumerate(stages):
            role = stage.get("role", f"agent_{i+1}")
            instruction = stage.get("instruction", "")
            # §6×§7 (W282) — per-STAGE owned-model routing: a bespoke cascade stage may name the
            # owned resource that serves it ("native" | "local" | "ollama:<name>"); unset → auto
            # in-house-first. The trace records what was requested vs what genuinely served.
            requested = str(stage.get("model") or "auto")
            #  W637 (FU-593) — COMPOSED OUTSIDE THE F-STRING. Inside an f-string's braces a doubled
            #  backslash-n is a backslash and an n, not a newline, so this emitted the literal two characters
            #  and the carried banner never sat on a line of its own: the engine's anchored strip could not
            #  match it and the floor reported the platform's own banner words as the request's terms.
            prior = ("Prior context:\n" + carry[:1200] + "\n\n") if carry else ""
            prompt = (f"You are the '{role}' agent in Workstation's native swarm.\n"
                      f"{prior}"
                      f"Task: {instruction}\n\n## {role} output")
            #  W640 - every stage is about the same thing the person asked for; `context` is NOT passed as
            #  theirs, because a caller may compose it (grounding, a saved cascade's own text)
            res = await self.complete(prompt, agent=f"{agent}:{role}", timeout=timeout,
                                      prefer_external=prefer_external, prefer=requested,
                                      user_text=user_text)
            external_used = external_used or res.get("is_external", False)
            carry = res["output"]
            trace.append({"step": i + 1, "role": role, "served_by": res["served_by"],
                          **({"requested_model": requested} if requested != "auto" else {}),
                          "data_class": res.get("data_class"),     # W899 (FU-610) - declared, and decided
                          **({"prefer_external": res["prefer_external"]}    # W1507 - where in-house stood
                             if res.get("prefer_external") else {}),
                          "output": res["output"]})
        return {"agent": agent, "stages": len(stages), "trace": trace,
                "final": carry, "any_external": external_used, "homeostasis": homeo}


orchestrator = NativeOrchestrator()
