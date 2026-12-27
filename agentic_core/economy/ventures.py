"""
User-Project Investment Intelligence (§6) — the "seeding offspring" stage of the economic metabolism.

Competitively selects user projects/ventures for investment, not arbitrarily: candidates are scored on
outcome-success × value × benefit × feasibility × strategic-fit, ranked, and the §4 `user_projects` budget is
distributed to the top ventures — then tracked as **portfolio positions** so returns can recycle into the
waterfall (a compounding ecosystem).

Candidate ventures can be injected (the real user projects); a small curated DEMO set is the honest fallback
until real user-project ingestion is wired. All allocations are virtual/simulated WST.
"""
from __future__ import annotations

import json
import math
import time
import uuid
from typing import Any, Dict, List, Optional

from agentic_core.config import StoreUnavailable, data_path, read_json_strict, store_lock

_PORTFOLIO_STORE = data_path("economy_ventures_portfolio.json")

# Sample candidate ventures (DEMO — replaced by real user projects when injected). Metrics are 0..1.
_DEMO_VENTURES: List[Dict[str, Any]] = [
    {"id": "v_health_triage", "name": "Community health-triage assistant", "domain": "care",
     "outcome": 0.85, "value": 0.80, "benefit": 0.90, "feasibility": 0.78, "strategic_fit": 0.82},
    {"id": "v_legal_aid", "name": "Free legal-aid document drafter", "domain": "law",
     "outcome": 0.80, "value": 0.75, "benefit": 0.88, "feasibility": 0.82, "strategic_fit": 0.80},
    {"id": "v_edu_tutor", "name": "Adaptive tutor for under-resourced schools", "domain": "education",
     "outcome": 0.82, "value": 0.78, "benefit": 0.92, "feasibility": 0.75, "strategic_fit": 0.85},
    {"id": "v_halal_supply", "name": "Halal supply-chain verification", "domain": "religion",
     "outcome": 0.78, "value": 0.85, "benefit": 0.75, "feasibility": 0.80, "strategic_fit": 0.83},
    {"id": "v_green_logistics", "name": "Zero-waste last-mile logistics", "domain": "enterprise",
     "outcome": 0.76, "value": 0.82, "benefit": 0.80, "feasibility": 0.72, "strategic_fit": 0.78},
]

_METRICS = ("outcome", "value", "benefit", "feasibility", "strategic_fit")

# Deterministic stage → progression score (how far the venture has REALLY progressed).
_STAGE_SCORE = {"concept": 0.45, "prototype": 0.62, "build": 0.70, "development": 0.70,
                "commercialise": 0.85, "operational": 0.85}
# Beneficence-weighted domains (the Owner's §2 values: care for people first) — a documented POLICY
# weight over the real domain field, not an estimate.
_BENEFIT_DOMAINS = ("care", "education", "religion", "law", "charity", "health")


def _reads_every_record(user) -> bool:
    """W1704 - whether this reader's harvest is the federation view, cut as W442 cut it: no reader (the
    cycle's own path with sign-in off, or an entity whose record names no owner), sign-in off, or a reader who may
    read a record naming no one, which user_can_access gives an administrator only. Never raises: a rule that cannot
    be read reads as a person's view (their own records, read before the cut), never as everyone's."""
    if user is None:
        return True
    try:
        from agentic_core.auth.core import auth_enabled, user_can_access
        return (not auth_enabled()) or bool(user_can_access(user, None))
    except Exception:                                           # noqa: BLE001 - a person's view, never everyone's
        return False


def real_candidates(exclude_vsb: str = "", cap: int = 40,
                    user: Dict[str, Any] | None = None,
                    cut: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
    """Harvest REAL investment candidates from the platform's own stores — the user's projects and
    the living VSB offspring — with metrics derived DETERMINISTICALLY from observable state (stage,
    operational status, governance completeness, beneficence-weighted domain). No metric is invented:
    each is a documented policy function of live fields; `metrics_source` says so on every candidate.

    W1704 - THE READER'S VIEW IS APPLIED BEFORE THE CUT. Each store was cut to its first `cap` records and
    only then read through `user`, so with sign-in on other people's records crowded out the owner's own: the `cap`
    newest projects of every person, and the first `cap` entities on the living roster, which are the oldest; another
    account could push an owner's projects out by saving `cap` of its own. A reader who may read only some records (a
    person, by user_can_access) is now given up to `cap` of the projects and up to `cap` of the living entities they
    may read, in the stores' own order (projects newest first, the roster in its order), whatever stands before them;
    an entity record that cannot be read is passed over in that view (it names no owner a person may read) rather
    than ending the harvest. The federation view - no reader, sign-in off, or a reader who may read every record (an
    administrator) - is cut as it always was: the first `cap` of each store, in the same order. A dict passed as
    `cut` is filled with how many records the cut left out (cap, projects_left_out, living_entities_left_out, and
    read_before_the_cut: which view was cut); candidates_cut() says it in an answer, naming no record."""
    out: List[Dict[str, Any]] = []
    src = "derived deterministically from live stage/status/governance (documented policy weights, not estimates)"
    # W442 — under auth this list leaked EVERY tenant's project titles and living enterprises to
    # any caller (contradicting the W320 scoping one endpoint over); scope to what the requesting
    # user can access. No user (the cycle's internal path) keeps the federation view by design.
    #  W1695 (FU-1992) - the cycle now passes its entity's owner (cycle_reader below); no user is the federation
    #  view, kept for sign-in off and for an entity whose record names no owner
    def _visible(rec) -> bool:
        if user is None:
            return True
        try:
            from agentic_core.auth.core import auth_enabled
            from agentic_core.auth import owner_ids as _oi2707      # W2707 - a project's owner is its account id
            return (not auth_enabled()) or _oi2707.may_reach(user, rec, "owner_id" if getattr(
                rec, "owner_id", None) or not getattr(rec, "owner", None) else "owner")
        except Exception:
            return False

    def _visible_entity(ent, rec) -> bool:
        """W2703 - an entity by its owner's account id; a roster entry with no entity record by the account its
        roster owner's name is read as (owner_ids' rule for a record not yet bound)."""
        if user is None:
            return True
        try:
            from agentic_core.auth import owner_ids as _oi2703
            from agentic_core.auth.core import auth_enabled
            if not auth_enabled():
                return True
            return _oi2703.may(user, ent if ent else {"owner_id": (rec or {}).get("owner"),     # review 2 - as of
                                                      "created_at": (rec or {}).get("registered_at")})  # its registration
        except Exception:
            return False
    #  W1704 - the federation view is cut first, as before; a person's view is read first and cut after
    every = _reads_every_record(user)
    left_projects = left_living = 0
    unread_living = 0                        # W1751 (FU-2041) - entries or entity records that could not be read
    try:
        from agentic_core.projects.api import _all_projects
        _projects = _all_projects()
        if every and user is not None:
            #  review 2 of G08 (FU-2644) - an administrator's federation view holds a customer business's project only
            #  under a current grant, left out BEFORE the cut so it is neither scored nor counted as left out
            from agentic_core.auth import owner_ids as _oi2644
            _projects = _oi2644.listed_rows(user, _projects)
        if every:
            left_projects = max(0, len(_projects) - cap)
        _kept = 0
        for p in (_projects[:cap] if every else _projects):
            if not _visible(p):                                              # W2707 - the record, by its account id
                continue
            if _kept >= cap:                 # W1704 - a project of the reader's own past the cut: counted, not scored
                left_projects += 1
                continue
            _kept += 1
            stage = str(getattr(p, "stage", "") or "").lower()
            s = _STAGE_SCORE.get(stage, 0.5)
            domain = str(getattr(p, "domain", "") or getattr(p, "realm", "") or "").lower()
            has_outputs = bool(getattr(p, "outputs", None))
            out.append({
                "id": f"proj:{p.id}", "name": p.title, "domain": domain, "kind": "user_project",
                "outcome": s,
                "value": round(min(1.0, s + (0.10 if has_outputs else 0.0)), 2),
                "benefit": 0.70 if domain in _BENEFIT_DOMAINS else 0.55,
                "feasibility": round(min(1.0, s + (0.10 if has_outputs else 0.0)), 2),
                "strategic_fit": 0.55,
                "metrics_source": src,
            })
    except Exception:
        pass
    try:
        from agentic_core.economy.living_vsbs import _load as _living
        from agentic_core.api.vsb import _load_vsb

        def _row(vid, rec, ent):
            governed = bool(ent.get("board")) and bool(ent.get("economy"))
            cycles = int(rec.get("operating_cycles", 0) or 0)
            domain = str(rec.get("domain", "") or "").lower()
            base = 0.70 if cycles > 0 else 0.60   # genuinely operating vs newly living
            return {
                "id": f"vsb:{vid}", "name": rec.get("name") or vid, "domain": domain,
                "kind": "living_vsb_offspring",
                "outcome": base,
                "value": round(min(1.0, base + min(0.15, cycles * 0.01)), 2),
                "benefit": 0.70 if domain in _BENEFIT_DOMAINS else 0.55,
                "feasibility": round(min(1.0, base + (0.10 if governed else 0.0)), 2),
                "strategic_fit": round(0.65 + (0.10 if governed else 0.0), 2),
                "metrics_source": src,
            }
        _roster = list(_living().items())
        if every and user is not None:     # review 2 of G08 (FU-2644) - as the projects above, by the entity's id
            from agentic_core.auth import owner_ids as _oi2644
            _m2644: dict = {}
            _roster = [(v, r) for v, r in _roster if _oi2644.listed(user, v, _m2644)]
        if every:
            left_living = sum(1 for _vid, _rec in _roster[cap:] if _vid != exclude_vsb)
        _kept = 0
        for vid, rec in (_roster[:cap] if every else _roster):
            if vid == exclude_vsb:
                continue
            if every:                        # the federation view, read as before
                #  W1751 (FU-2041) - an entry or entity record that cannot be read is passed over and counted; the one
                #  try around the whole loop ended the harvest at it, so the entities after it were not scored
                try:
                    ent = _load_vsb(vid) or {}
                    if not _visible_entity(ent, rec):        # W2703
                        continue
                    row = _row(vid, rec, ent)
                except Exception:            # noqa: BLE001 - not read: counted, neither scored nor credited
                    unread_living += 1
                    continue
                out.append(row)
                continue
            #  W1704 - a person's view reads the roster past the first `cap`, so an entry or an entity record that
            #  cannot be read is passed over rather than ending the harvest: fewer of the reader's own, never another's
            try:
                ent = _load_vsb(vid) or {}
                if not _visible_entity(ent, rec):            # W2703
                    continue
                row = _row(vid, rec, ent)
            except Exception:                # noqa: BLE001 - not read: neither scored nor counted
                continue
            if _kept >= cap:                 # W1704 - an entity of the reader's own past the cut: counted, not scored
                left_living += 1
                continue
            _kept += 1
            out.append(row)
    except Exception:
        pass
    if isinstance(cut, dict):                # W1704 - how many records the cut left out of this harvest
        cut.update({"cap": cap, "read_before_the_cut": not every,
                    "projects_left_out": left_projects, "living_entities_left_out": left_living,
                    **({"living_entities_unread": unread_living} if unread_living else {})})
    return out


def candidates_cut(cut: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """W1704 - what the cut left out of a harvest, as an answer says it (the cycle's venture_investment and
    GET /api/v1/economy/ventures/candidates, with sign-in on): counts, naming no record. A person's view is read
    before it is cut, so its counts are of the owner's own records; the federation view's are of every person's,
    which only an administrator reads."""
    c = dict(cut or {})
    cap = c.get("cap")
    lp, ll = int(c.get("projects_left_out") or 0), int(c.get("living_entities_left_out") or 0)
    if c.get("read_before_the_cut"):
        basis = (f"read as this entity's owner may read them, then cut: up to {cap} of the projects (newest first) and "
                 f"up to {cap} of the living entities (in the roster's order) that the owner may read are scored, "
                 f"whatever other people's records stand before them in the stores; {lp} of the owner's projects and "
                 f"{ll} of the owner's living entities stood past that cut and were not scored")
    else:
        basis = (f"the federation view (every person's records, which only an administrator reads), cut as it "
                 f"always was: the first {cap} projects in the store (newest first) and the first {cap} entries on the "
                 f"living roster; {lp} project(s) and {ll} living entit(ies) stood past the cut and were not scored")
    #  W1751 (FU-2041) - how many roster entries or entity records could not be read: passed over, never scored
    un = int(c.get("living_entities_unread") or 0)
    basis += (f"; {un} living entit(ies) could not be read and were passed over, neither scored nor credited"
              if un else "")
    return {"cap": cap, "projects_left_out": lp, "living_entities_left_out": ll,
            **({"living_entities_unread": un} if un else {}), "basis": basis}


#  W1695 (FU-1992) - the reader of an entity whose record cannot be read: no one, so no person's record is scored
_READ_AS_NO_ONE = {"username": None, "role": None}


def cycle_reader(vsb_id: str) -> tuple:
    """W1695 (FU-1992) - WHOSE VIEW A CYCLE OF THIS ENTITY SCORES ITS VENTURE CANDIDATES IN: the entity's owner's.

    The cycle called real_candidates with no user: the federation view W442 kept for the cycle's own path, which has
    no request to scope by (the heartbeat's rotation runs it in the platform's own process) and which, with sign-in
    off, is the one person's whole platform. With sign-in on it scored every person's projects and living entities,
    named them in the cycle's answer and recorded them as positions in this entity's portfolio, which its owner reads
    (GET /api/v1/economy/ventures/portfolio), on the route and on the heartbeat's path alike. The reader is now the
    account of the owner the entity's record carries (owner_id: what W320's economy check lets run its cycle and read
    its portfolio), read as get_current_user reads an account, and the rule is user_can_access's, applied by
    real_candidates as W442 applies it to the candidates route: an owner reads their own records, an administrator
    every record.

    Returns (reader, basis). A reader of None is the federation view, kept where nothing it names is hidden from the
    entity's readers: with sign-in off (basis None: the cycle says nothing new and is as it was), and for an entity
    whose record names no owner, which with sign-in on only an administrator may cycle or read. An owner with no
    account in the store reads only what they own; an entity whose record cannot be read is read as no one's, so no
    person's records are scored and the curated demo set stands in. Never raises."""
    try:
        from agentic_core.auth.core import auth_enabled
        if not auth_enabled():
            return None, None
        from agentic_core.api.vsb import _load_vsb
        _ent2703 = _load_vsb(str(vsb_id)) or {}
        owner_id = _ent2703.get("owner_id")
    except Exception as exc:                                    # noqa: BLE001 - said, and no one's records read
        return dict(_READ_AS_NO_ONE), (
            f"whose entity this is could not be read ({type(exc).__name__}), so no person's projects or living "
            f"entities were scored, and the curated demo set stands in")
    if not owner_id:
        return None, ("this entity's record names no owner, so with sign-in on only an administrator may run its "
                      "cycle or read its portfolio, and an administrator reads every record: the candidates are every "
                      "person's, the federation view W442 kept for the cycle's own path")
    #  W2703 - the owner is the account the entity is bound to (its id), never whoever holds the name now: an entity
    #  bound to no account is read as no one's; one bound to a removed account reads only its own entities
    from agentic_core.auth import owner_ids as _oi2703
    _bound2703 = _oi2703.bound(_ent2703)
    if not _bound2703:
        return dict(_READ_AS_NO_ONE), (
            "this entity is bound to no account (no account is known to have made it), so it is read as no one's: no "
            "person's projects or living entities were scored, and the curated demo set stands in")
    account = _oi2703.account_by_id(_bound2703)
    return {"username": account.get("username") if isinstance(account, dict) else None, "user_id": _bound2703,
            "role": account.get("role") if isinstance(account, dict) else None}, (
        "read as this entity's owner may read them (user_can_access, the rule every owner-scoped read keeps): their "
        "own projects and living entities, and every person's only for an administrator. No project or entity its "
        "owner cannot read is scored, named here or recorded in its portfolio (W1695, FU-1992)")


#  W1695 - a harvest's cap when every record is read (the cycle scores at most real_candidates' 40)
_EVERY_RECORD = 10 ** 9


def _withheld_from_owner(vsb_id: str, ids) -> Optional[set]:
    """W1695 (FU-1992) - which of these position ids this entity's owner may not see named. Shown: the records the
    owner's own harvest reads (real_candidates through cycle_reader, uncut, so the rule is the one the stage applies)
    and the curated demo candidates. A record the stores no longer hold (a project its owner deleted, a record that
    cannot be read, an entity taken off the living roster) is in no harvest and names no owner that can be read, so
    it is read as user_can_access reads a record that names none: administrators only. So it is withheld from
    everyone else, and a store that cannot be read withholds more, never less. None when nothing is withheld: the
    federation view (cycle_reader), sign-in off among it."""
    reader, _basis = cycle_reader(vsb_id)
    if reader is None:
        return None
    own = {str(c.get("id")) for c in real_candidates(exclude_vsb=vsb_id, cap=_EVERY_RECORD, user=reader)}
    left = {str(i) for i in ids} - own - {str(v.get("id")) for v in _DEMO_VENTURES}
    try:
        from agentic_core.auth.core import user_can_access
        gone_readable = bool(left) and user_can_access(reader, None)
    except Exception:                                           # noqa: BLE001 - withheld, not shown on a guess
        gone_readable = False
    if not gone_readable:
        return left
    every = {str(c.get("id")) for c in real_candidates(exclude_vsb=vsb_id, cap=_EVERY_RECORD)}
    return left & every


class VentureIntelligence:
    """Scores and allocates the user-project investment budget from POLICY CONSTANTS, not measurements.

    W489 (sweep S2.12, C3) — this said "scores, ranks … for maximal outcome/value/benefit", and the
    surfaces called the result a ranking. The five inputs are eligibility constants keyed on a
    handful of booleans — whether a board exists, whether a cycle has run, which domain bucket the
    entity is in — so every governed, once-cycled VSB in the same bucket scores IDENTICALLY (0.6925),
    and the only continuous term moves the total by 0.0025 per operating cycle, capped at 0.0375.
    A figure that cannot distinguish two entities is not a ranking of them. The scoring is unchanged
    (it is a reasonable eligibility policy); what changes is that it is named for what it is, ties are
    reported rather than hidden by a stable sort, and the method string no longer says "×" for what
    is a weighted SUM."""

    def __init__(self, candidates: Optional[List[Dict[str, Any]]] = None):
        # accept real user projects; fall back to the curated demo set (honest: sample candidates)
        self.candidates = candidates if candidates else _DEMO_VENTURES
        self.using_demo = not bool(candidates)

    @staticmethod
    def _g(v: Dict[str, Any], k: str) -> float:
        try:
            return max(0.0, min(1.0, float(v.get(k, 0.5))))
        except (TypeError, ValueError):
            return 0.5

    def score(self, v: Dict[str, Any]) -> float:
        return round(self._g(v, "outcome") * 0.30 + self._g(v, "value") * 0.25
                     + self._g(v, "benefit") * 0.20 + self._g(v, "feasibility") * 0.15
                     + self._g(v, "strategic_fit") * 0.10, 4)

    def ranked(self, top: int = 5) -> List[Dict[str, Any]]:
        """Candidates by POLICY SCORE, descending. Each row says how many others share its score, so a
        reader can see that an order between equals is arbitrary (a stable sort keeps harvest order)."""
        scored = [{**v, "score": self.score(v)} for v in self.candidates]
        scored.sort(key=lambda x: x["score"], reverse=True)
        counts: Dict[float, int] = {}
        for s in scored:
            counts[s["score"]] = counts.get(s["score"], 0) + 1
        for s in scored:
            s["score_basis"] = "policy constants (stage/operating/governance/domain) — not a measurement"
            s["tied_with"] = counts[s["score"]] - 1
        return scored[:top]

    def allocate(self, budget: float, top: int = 5) -> Dict[str, Any]:
        """Distribute ``budget`` (WST, virtual) across the top ventures, weighted by score."""
        winners = self.ranked(top)
        weight_sum = sum(w["score"] for w in winners) or 1.0
        positions = []
        for w in winners:
            amount = round(max(0.0, budget) * (w["score"] / weight_sum), 2)
            positions.append({"id": w["id"], "name": w.get("name", w["id"]), "domain": w.get("domain", ""),
                              "score": w["score"], "amount_wst": amount,
                              # W506 (P2.7(7)) - carried on EVERY position, because a position travels
                              # away from this response and the statement has to travel with it
                              "funding_state": "recorded_unfunded",
                              "funding_basis": _UNFUNDED_BASIS})
        # W506 (P2.7(7)) - the RESIDUAL. Each share was rounded to 2dp independently, so the positions did
        # not sum to the budget: measured 100.0 -> 100.01 and 33.33 -> 33.32, a cent created and a cent
        # destroyed. Harmless while nothing is funded and real money the moment anything is, so it is fixed
        # now rather than left for whoever takes the funding arm. The residual lands on the largest position.
        _budget = round(max(0.0, budget), 2)
        _sum = round(sum(p["amount_wst"] for p in positions), 2)
        _residual = round(_budget - _sum, 2)
        if positions and _residual:
            _biggest = max(positions, key=lambda p: p["amount_wst"])
            _biggest["amount_wst"] = round(_biggest["amount_wst"] + _residual, 2)
            _biggest["absorbed_rounding_wst"] = _residual
        assert round(sum(p["amount_wst"] for p in positions), 2) == _budget or not positions, (
            "the positions do not sum to the budget after the residual correction")
        return {
            "budget_wst": round(max(0.0, budget), 2),
            # W489 — it is a weighted SUM of policy constants, and it was described as a product of
            # measurements. Both halves of that were wrong.
            "method": ("policy score: weighted sum of eligibility constants "
                       "(outcome .30 + value .25 + benefit .20 + feasibility .15 + strategic_fit .10)"),
            "method_basis": ("the five inputs are constants keyed on stage, whether a cycle has run, "
                             "whether the entity is governed, and its domain bucket — nothing is measured; "
                             "entities in the same bucket tie, and tied positions split the budget evenly"),
            "using_demo_candidates": self.using_demo,
            "positions": positions,
            # W506 (P2.7(7)) - "no real funds moved" was true and was not the thing a reader needed to
            # know: no VIRTUAL funds reach the investee either. The board pack rendered these positions with
            # named investees as if capital had been deployed.
            "disclaimer": "Virtual/simulated investment \u2014 no real funds moved.",
            "funding_state": "recorded_unfunded",
            "funding_basis": _UNFUNDED_BASIS,
        }


# ── Portfolio persistence (§6: tracked as portfolio positions; returns recycle into the waterfall) ─────────

# W506 (P2.7(7)) \u2014 ONE statement, so the API, the portfolio and the board pack cannot each word it
# differently (the W475 second-writer lesson applied to a disclosure).
_UNFUNDED_BASIS = (
    "recorded, unfunded — the investee is NOT credited. The position is the investor's own record of an allocation; no intake is queued for the named entity and its waterfall never receives this amount. Virtual WST throughout.")


def _load_portfolio() -> Dict[str, Any]:
    """W472 (register FU-052) — whole or StoreUnavailable. W442's tolerant load still read a corrupt file as {} when
    no prefix parsed, and record_positions then kept only the new position (holdings and pending returns lost)."""
    return read_json_strict(_PORTFOLIO_STORE, dict, expect=dict)


def _recycle_fields() -> dict:
    """W502 (FU-163) — what happens to a returned amount, from whether a cycle is coming."""
    try:
        from agentic_core.economy.living_vsbs import intake_note
        n = intake_note("this return")
        return {"recycles": n["note"], "autonomous_cycles": n["autonomous_cycles"]}
    except Exception:
        return {"recycles": ("this return is queued as intake revenue; whether a next metabolic cycle is "
                             "scheduled could not be determined here"),
                "autonomous_cycles": None}


def _save_portfolio(d: Dict[str, Any]) -> None:
    from agentic_core.config import atomic_write_json
    atomic_write_json(_PORTFOLIO_STORE, d)


def record_return(vsb_id: str, holding_id: str, amount: float, memo: str = "") -> Dict[str, Any]:
    """§6 'returns recycle into the waterfall': record a virtual RETURN on a real holding. The amount
    is tracked on the holding + queued as a PENDING return that the next metabolic cycle consumes as
    intake revenue — so returns genuinely re-enter the waterfall. Virtual WST only."""
    # W442 — the amount was caller-asserted and UNBOUNDED: inf survived max/round and a
    # 10^12-WST "return" on a 5-WST holding was accepted — money credited that was never
    # invested and never earned, entering the next cycle's waterfall (and, before the gate fix,
    # distributing ungated). Finite, positive, and capped at 10× the holding's invested capital.
    if not math.isfinite(float(amount)):
        raise ValueError("Return amount must be a finite number.")
    amount = round(float(amount), 2)
    if amount <= 0:
        raise ValueError("Return amount must be positive.")
    with store_lock(_PORTFOLIO_STORE):
        d = _load_portfolio()
        pf = d.get(vsb_id)
        if not pf or holding_id not in (pf.get("holdings") or {}):
            raise KeyError(f"No holding '{holding_id}' in {vsb_id}'s venture portfolio.")
        h = pf["holdings"][holding_id]
        invested = round(float(h.get("invested_wst", 0.0) or 0.0), 2)
        cap = round(10 * invested, 2)
        # W442 refuter catch: the cap was PER-CALL, so N calls of ≤10× each accumulated without
        # limit (10 × 500 WST on a 50-WST holding = 100× invested minted). CUMULATIVE now.
        already_returned = round(float(h.get("returned_wst", 0.0) or 0.0), 2)
        if invested <= 0 or (already_returned + amount) > cap:
            raise ValueError(
                f"Return {amount} WST refused: holding '{holding_id}' has {invested} WST invested "
                f"and {already_returned} WST already returned — cumulative caller-asserted returns "
                f"above 10× invested capital (cap {cap} WST) are money from nothing. Nothing "
                "measures venture returns; the bound is the honesty floor.")
        at = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        h["returned_wst"] = round(h.get("returned_wst", 0.0) + amount, 2)
        h["last_return_at"] = at
        pf["returns_total"] = round(pf.get("returns_total", 0.0) + amount, 2)
        pf["pending_returns_wst"] = round(pf.get("pending_returns_wst", 0.0) + amount, 2)
        pf["updated_at"] = at
        #  G193 (FU-3554) - each return is a row with an id of its own, so that a wrong one can be answered
        rid = f"ret-{uuid.uuid4().hex[:10]}"
        pf.setdefault("returns", []).append({"id": rid, "holding_id": holding_id, "amount_wst": amount, "at": at})
        d[vsb_id] = pf
        _save_portfolio(d)
    return {"vsb_id": vsb_id, "holding_id": holding_id, "returned_wst": amount, "return_id": rid,
            "holding_returned_total_wst": h["returned_wst"],
            "pending_returns_wst": pf["pending_returns_wst"],
            "amount_source": "caller_asserted (cumulative returns bounded at 10× invested; nothing measures returns)",
            # W502 (FU-163) — computed, not promised: autonomous cycles are OFF by default
            **_recycle_fields(),
            "memo": memo}


def peek_pending_returns(vsb_id: str) -> float:
    """W442 — READ-ONLY view of the queued returns, for the §3 materiality estimate (the gate
    must see what the cycle will consume, or stuffing this queue bypasses Change Control)."""
    try:
        pf = _load_portfolio().get(vsb_id) or {}
    except StoreUnavailable:
        return 0.0            # a READ-ONLY estimate; the drain itself (a writer) refuses on the same file
    return round(pf.get("pending_returns_wst", 0.0), 2)


def consume_pending_returns(vsb_id: str, max_amount: Optional[float] = None) -> float:
    """Drain the queued venture returns for a VSB — called by the metabolic cycle at intake so the
    returns enter THIS cycle's waterfall. Returns the consumed amount (0.0 when none pending).
    W463 — `max_amount` caps the drain at what the materiality gate measured; the remainder stays
    pending for the next cycle."""
    with store_lock(_PORTFOLIO_STORE):
        d = _load_portfolio()
        pf = d.get(vsb_id)
        if not pf:
            return 0.0
        pending = round(pf.get("pending_returns_wst", 0.0), 2)
        take = pending if max_amount is None else round(min(pending, max(0.0, float(max_amount))), 2)
        if take <= 0:
            return 0.0
        pf["pending_returns_wst"] = round(pending - take, 2)
        pf["recycled_total_wst"] = round(pf.get("recycled_total_wst", 0.0) + take, 2)
        d[vsb_id] = pf
        _save_portfolio(d)
    return take


def return_pending_returns(vsb_id: str, amount: float) -> None:
    """W467 (register FU-044) — give back venture returns a cycle drained (consume_pending_returns) when that cycle then
    wrote nothing to the ledger: they reached no books, so they wait for the next cycle."""
    amount = round(float(amount), 2)
    if amount <= 0:
        return
    with store_lock(_PORTFOLIO_STORE):
        d = _load_portfolio()
        pf = d.get(vsb_id)
        if not isinstance(pf, dict):
            raise KeyError(f"no venture portfolio for {vsb_id} to give {amount} WST of drained returns back to")
        pf["pending_returns_wst"] = round(pf.get("pending_returns_wst", 0.0) + amount, 2)
        pf["recycled_total_wst"] = round(max(0.0, pf.get("recycled_total_wst", 0.0) - amount), 2)
        d[vsb_id] = pf
        _save_portfolio(d)



# ── §12 THE REINVESTMENT SHARE (OWNER RULING 2026-09-29, FU-300) ───────────────────────────────────────────
#
# What fraction of the user_projects allocation actually reaches the investee. The Owner ruled this a SETTING
# whose default is the proportion already described: `user_projects` is a §4 waterfall stage with a
# per-template share (0.05-0.15), already adjustable per VSB, so THAT share is the Owner's proportion and
# this is only the question of whether it arrives. Default 1.0 - all of it does, which is what §6/§12 state.
#
# At 0.0 the behaviour is exactly what it was before this ruling: positions recorded, no investee credited,
# and the "recorded, unfunded" label W506 put on every figure is then the truthful one.
_FUNDING_SHARE_STORE_NAME = "economy_venture_funding_share.json"
_DEFAULT_FUNDING_SHARE = 1.0


def _share_store():
    from agentic_core.config import data_path
    return data_path(_FUNDING_SHARE_STORE_NAME)


def venture_funding_share(vsb_id: str) -> tuple:
    """(share, source) for this investor. Never raises: an unreadable store falls back to the DEFAULT and
    says so, because refusing to fund is a decision and this function is not where it should be taken."""
    from agentic_core.config import StoreUnavailable, read_json_strict
    try:
        d = read_json_strict(_share_store(), dict, expect=dict) if _share_store().exists() else {}
    except (StoreUnavailable, Exception):                       # noqa: B014 - any read problem, same answer
        return _DEFAULT_FUNDING_SHARE, ("the share store could not be read, so the default "
                                        f"{_DEFAULT_FUNDING_SHARE} applies")
    raw = d.get(vsb_id)
    if raw is None:
        return _DEFAULT_FUNDING_SHARE, f"the default ({_DEFAULT_FUNDING_SHARE}) - no override is set"
    try:
        v = max(0.0, min(1.0, float(raw)))
    except (TypeError, ValueError):
        return _DEFAULT_FUNDING_SHARE, f"the stored override {raw!r} is not a number, so the default applies"
    return v, "an Owner override for this entity"


def set_venture_funding_share(vsb_id: str, share: float) -> dict:
    """Persist the Owner's share for one entity, bounded to 0.0-1.0, under the store's own lock."""
    from agentic_core.config import StoreUnavailable, atomic_write_json, read_json_strict, store_lock
    v = max(0.0, min(1.0, float(share)))
    with store_lock(_share_store()):
        try:
            d = read_json_strict(_share_store(), dict, expect=dict) if _share_store().exists() else {}
        except StoreUnavailable as e:
            raise                                               # refuse rather than replace an unreadable store
        d[vsb_id] = v
        _share_store().parent.mkdir(parents=True, exist_ok=True)
        atomic_write_json(_share_store(), d)
    return {"vsb_id": vsb_id, "venture_funding_share": v,
            "basis": ("the fraction of this entity's user_projects allocation that reaches the investees. "
                      "The SIZE of that allocation is the user_projects waterfall stage, which is set "
                      "separately; this is only whether it arrives. 0.0 records positions and funds nobody.")}


def _is_live_vsb(candidate_id: str) -> bool:
    """Whether this position names a LIVE entity. A position can name a DEMO candidate, which is not an
    entity and must never be credited - crediting one would put WST into a namespace nothing tends."""
    try:
        from agentic_core.economy.living_vsbs import list_living
        rows = (list_living() or {}).get("living_vsbs") or []
        ids = {str(r.get("vsb_id")) for r in rows if isinstance(r, dict)}
    except Exception:
        return False                                            # cannot establish liveness -> do not credit
    cid = str(candidate_id or "")
    return cid in ids or cid.replace("vsb:", "") in ids

def record_positions(vsb_id: str, allocation: Dict[str, Any], round_id: str | None = None) -> None:
    """Track an allocation's positions in the VSB's venture portfolio (virtual; best-effort).

    W442 refuter catch: this was the THIRD writer on the portfolio store and the only unlocked
    one — every metabolic cycle calls it, so a heartbeat cycle racing a locked record_return
    still clobbered the just-written figures. Locking two of three writers serialises nothing."""
    positions = (allocation or {}).get("positions") or []
    if not positions:
        return
    with store_lock(_PORTFOLIO_STORE):
        _record_positions_locked(vsb_id, positions)

    # §12 (OWNER RULING 2026-09-29, FU-300) - THE INVESTEE IS CREDITED. Until this ruling the investor's
    # holdings were the only thing written and the named entity received nothing, so a position was a record
    # of an allocation that arrived nowhere. Credit-only: the investor's debit already happened as the
    # user_projects distribution, and a second one would be the W504 defect.
    #
    # OUTSIDE the portfolio lock on purpose - the credit takes the pending-transfers store's lock, and
    # holding both would fix a portfolio->pending order another path could deadlock against.
    share, share_source = venture_funding_share(vsb_id)
    # W507 (FU-300) - THE REF IDENTIFIES THE ALLOCATION, NOT THE CLOCK. A wall-clock stamp was wrong in
    # both directions, and driving it showed both: two allocations in the SAME second produced the same
    # ref and the second was skipped as a duplicate (measured - a 0.25 share credited 0.0), while a
    # retry a second later produced a new ref and would have credited twice. A caller that wants a
    # retry to be idempotent passes its own `round_id`; without one each call is a distinct investment,
    # which is what an unidentified allocation actually is.
    round_at = str(round_id) if round_id else uuid.uuid4().hex[:12]
    funded, unfunded = [], []
    #  W658 (Owner ruling 2026-10-10) - an UNREGISTERED investor is a simulation and credits no one. Asked once.
    try:
        from agentic_core.economy.living_vsbs import is_registered as _is_registered
        _investor_why = (None if _is_registered(vsb_id) else
                         f"the investor '{vsb_id}' is not a registered living entity: this allocation is a "
                         f"simulation's, and a simulation's funds are not credited to a registered entity")
    except Exception as _exc658:                             # an unreadable roster: nothing is credited on a guess
        _investor_why = (f"whether the investor '{vsb_id}' is registered could not be read "
                         f"({type(_exc658).__name__}), so nothing was credited")
    for p in positions:
        amount = round(float(p.get("amount_wst") or 0.0) * share, 2)
        pid = str(p.get("id") or "")
        if _investor_why:
            unfunded.append({"id": pid, "why": _investor_why})
            continue
        if share <= 0:
            unfunded.append({"id": pid, "why": f"the funding share is {share} ({share_source})"})
            continue
        if amount <= 0:
            unfunded.append({"id": pid, "why": "the share leaves nothing to credit at this position's size"})
            continue
        if not _is_live_vsb(pid):
            unfunded.append({"id": pid, "why": "this position does not name a live entity (a demo candidate "
                                               "is not an entity, and crediting one would put WST where "
                                               "nothing tends it)"})
            continue
        try:
            from agentic_core.economy.transfers import credit_venture_intake
            res = credit_venture_intake(pid.replace("vsb:", ""), amount,
                                        ref=f"venture:{vsb_id}:{pid}:{round_at}",
                                        memo=f"\u00a712 reinvestment from {vsb_id}")
            (funded if res.get("credited") else unfunded).append(
                {"id": pid, "amount_wst": amount, **({} if res.get("credited") else {"why": res.get("reason")})})
        except Exception as exc:                                # noqa: BLE001 - recorded, never swallowed
            unfunded.append({"id": pid, "why": f"the credit failed: {exc.__class__.__name__}: {exc}"})
    _record_funding_outcome(vsb_id, share, share_source, funded, unfunded)


def _record_funding_outcome(vsb_id: str, share: float, share_source: str, funded, unfunded) -> None:
    """Persist WHAT REACHED the investees beside what was allocated. FU-300.

    Two different facts, and before this ruling only the first existed: `invested_wst` is what the investor
    set aside, `funded_wst` is what arrived. They differ whenever the share is below 1.0 or a position names
    something that is not a live entity, and a reader who cannot see both cannot tell those cases apart.
    """
    from agentic_core.config import StoreUnavailable
    try:
        with store_lock(_PORTFOLIO_STORE):
            d = _load_portfolio()
            pf = d.get(vsb_id)
            if not isinstance(pf, dict):
                return
            pf["funding_share"] = share
            pf["funding_share_source"] = share_source
            pf["funded_total_wst"] = round(pf.get("funded_total_wst", 0.0)
                                           + sum(f.get("amount_wst", 0.0) for f in funded), 2)
            for f in funded:
                h = pf.get("holdings", {}).get(f["id"])
                if isinstance(h, dict):
                    h["funded_wst"] = round(h.get("funded_wst", 0.0) + f.get("amount_wst", 0.0), 2)
            pf["last_funding"] = {"funded": funded, "unfunded": unfunded, "share": share,
                                  "share_source": share_source}
            d[vsb_id] = pf
            _save_portfolio(d)
    except (StoreUnavailable, TimeoutError):
        # the credits ALREADY LANDED in the investees' queues; failing to record the summary must not
        # pretend they did not. The investee-side queue is the authority either way.
        import logging
        logging.getLogger("economy.ventures").warning(
            "venture funding summary not recorded for %s (the credits themselves landed in the investees' "
            "queues, which are the authority either way)", vsb_id)


class ReturnRefused(ValueError):
    def __init__(self, status: int, why: str):
        super().__init__(why)
        self.status = status


def returns_of(vsb_id: str) -> Dict[str, Any]:
    """The entity's returns that have an id, and what was recorded before returns had one: counted by holding, never guessed at."""
    pf = _load_portfolio().get(vsb_id) or {}
    rows = [r for r in pf.get("returns") or [] if isinstance(r, dict)]
    by = {r["reverses"]: r for r in rows if r.get("reverses")}
    known: Dict[str, float] = {}
    for r in rows:
        known[r["holding_id"]] = known.get(r["holding_id"], 0.0) + (-1 if r.get("reverses") else 1) * r["amount_wst"]
    old = {h: round(float(v.get("returned_wst") or 0.0) - known.get(h, 0.0), 2) for h, v in (pf.get("holdings") or {}).items()}
    old = {h: v for h, v in old.items() if v >= 0.005}
    return {"rows": [{**r, "reversed_by": (by.get(r["id"]) or {}).get("id"), "carried": (by.get(r["id"]) or {}).get("carried"),
                      "cca_id": (by.get(r["id"]) or {}).get("cca_id")} for r in rows if not r.get("reverses")], "old_holdings": old}


def reverse_return(vsb_id: str, return_id: str, cca_id: str) -> Dict[str, Any]:
    """ONE new row opposite to a return, naming it and the approval. What still waits for a cycle is taken off what waits; what a cycle
    took already is a cost in the entity's events, which the next cycle takes. Cut off between the two, it is finished when asked again."""
    from agentic_core.economy import revenue
    with store_lock(_PORTFOLIO_STORE):
        d = _load_portfolio()
        pf = d.get(vsb_id) or {}
        rows = pf.get("returns") or []
        r = next((x for x in rows if x.get("id") == return_id and not x.get("reverses")), None)
        if r is None:
            raise ReturnRefused(404, f"This entity's portfolio holds no return '{str(return_id)[:40]}'. Nothing was changed.")
        contra = next((x for x in rows if x.get("reverses") == return_id), None)
        if contra and contra.get("carried"):
            raise ReturnRefused(409, f"The return {return_id} was already reversed, by {contra['id']}. Nothing was changed.")
        if contra is None:
            amount, h = r["amount_wst"], pf["holdings"][r["holding_id"]]
            waits = min(amount, round(float(pf.get("pending_returns_wst") or 0.0), 2))
            taken = round(amount - waits, 2)
            h["returned_wst"] = round(h["returned_wst"] - amount, 2)
            pf["returns_total"] = round(pf["returns_total"] - amount, 2)
            pf["pending_returns_wst"] = round(pf["pending_returns_wst"] - waits, 2)
            contra = {"id": f"ret-{uuid.uuid4().hex[:10]}", "reverses": return_id, "holding_id": r["holding_id"],
                      "amount_wst": amount, "taken_wst": taken, "carried": taken < 0.005, "cca_id": cca_id,
                      "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
            rows.append(contra)
            _save_portfolio(d)
        if not contra["carried"]:
            revenue.answer_return(vsb_id, return_id, contra["taken_wst"], contra["cca_id"])
            contra["carried"] = True
            _save_portfolio(d)
    return dict(contra)


def _record_positions_locked(vsb_id: str, positions) -> None:
    d = _load_portfolio()
    pf = d.get(vsb_id) or {"vsb_id": vsb_id, "currency": "WST", "invested_total": 0.0, "holdings": {}}
    at = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    for p in positions:
        if p.get("amount_wst", 0) <= 0:
            continue
        h = pf["holdings"].get(p["id"]) or {"id": p["id"], "name": p["name"], "domain": p.get("domain", ""),
                                            "invested_wst": 0.0, "rounds": 0}
        h["invested_wst"] = round(h["invested_wst"] + p["amount_wst"], 2)
        h["rounds"] += 1
        h["last_round_at"] = at
        h["last_score"] = p.get("score")
        pf["holdings"][p["id"]] = h
        pf["invested_total"] = round(pf["invested_total"] + p["amount_wst"], 2)
    pf["positions_count"] = len(pf["holdings"])
    pf["updated_at"] = at
    d[vsb_id] = pf
    _save_portfolio(d)


def _funding_disclosure(pf: Dict[str, Any]) -> Dict[str, Any]:
    """The funding_state/basis pair, COMPUTED from what the last round actually funded. W507 (FU-300).

    W506 hard-coded "recorded_unfunded" because nothing could ever be funded. Now that the Owner has ruled
    the loop closed, asserting it would be false for a funded position - and deleting it would be false at
    share 0.0, which is still a supported setting. So it is derived.
    """
    share = pf.get("funding_share")
    funded_total = round(pf.get("funded_total_wst", 0.0) or 0.0, 2)
    last = pf.get("last_funding") or {}
    unfunded = last.get("unfunded") or []
    if funded_total <= 0:
        return {"funding_state": "recorded_unfunded",
                "funding_basis": (_UNFUNDED_BASIS if share in (None, 0, 0.0) else
                                  "recorded, unfunded - the share is above zero and nothing was credited; "
                                  "see last_funding.unfunded for the reason against each position")}
    if unfunded:
        return {"funding_state": "partly_funded",
                "funding_basis": (f"{funded_total} WST reached live investees; {len(unfunded)} position(s) "
                                  f"were not funded (see last_funding.unfunded). A position that names a demo "
                                  f"candidate is never credited, because it is not an entity.")}
    return {"funding_state": "funded",
            "funding_basis": (f"{funded_total} WST was queued as the named investees' intake at a funding "
                              f"share of {share}. It enters each investee's §4 waterfall when that entity's "
                              f"next metabolic cycle runs, which is not automatic unless it is being tended.")}


def portfolio(vsb_id: str) -> Dict[str, Any]:
    # W442 refuter catch: pending_returns_wst lived in the store but never in this response, so
    # the panel's headline badge read 0 forever — the exact invisibility W442 claimed to fix.
    try:
        pf = _load_portfolio().get(vsb_id)
    except StoreUnavailable as e:
        # W472 — never zero holdings for a portfolio that could not be read
        # W506 (pre-flight) - the funding state holds whether or not the store can be read: it is a fact
        # about what a position IS, not about this response. Omitting it here made a reader that always
        # reads it fall through to "not stated" on the one response that shows no figures anyway.
        return {"vsb_id": vsb_id, "currency": "WST", "unavailable": str(e), "holdings": [],
                "funding_state": "recorded_unfunded", "funding_basis": _UNFUNDED_BASIS,
                # W507 - None, not 0.0: this store could not be READ, so what was funded is UNKNOWN. A zero
                # here would be a figure, and the one thing this branch knows is that it has no figures.
                "funding_share": None, "funding_share_source": None,
                "funded_total_wst": None, "last_funding": None,
                "note": "the venture portfolio could not be read whole — no figures are shown and nothing is written "
                        "to it until it can be read (virtual)"}
    if not pf:
        return {"vsb_id": vsb_id, "currency": "WST", "invested_total": 0.0,
                "positions_count": 0, "holdings": [], "pending_returns_wst": 0.0,
                "returns_total": 0.0, "recycled_total_wst": 0.0,
                "funding_state": "recorded_unfunded", "funding_basis": _UNFUNDED_BASIS,
                # W507 (FU-300, pre-flight) - the funding figures are on EVERY branch. A caller that reads
                # funded_total_wst on a portfolio with no holdings got undefined, which reads as "unknown"
                # rather than "nothing has been funded because nothing has been allocated".
                "funding_share": None, "funding_share_source": None,
                "funded_total_wst": 0.0, "last_funding": None,
                "note": "No venture investments yet (virtual)."}
    holdings = sorted(pf["holdings"].values(), key=lambda h: h["invested_wst"], reverse=True)
    #  W1695 (FU-1992) - A POSITION IN A RECORD THIS ENTITY'S OWNER CANNOT READ IS NOT NAMED. The stage now scores only
    #  what the owner may read (cycle_reader); a position a cycle recorded before that, from every person's records,
    #  is kept in the store as written (it is the investor's own record of money it set aside) and answered here
    #  without its name or id: counted, with what was invested in it, beside the holdings. last_funding the same.
    #  A record no longer in the stores (deleted, unreadable, off the roster) is withheld too (_withheld_from_owner).
    last_funding, withheld_positions = pf.get("last_funding"), None
    _ids1695 = [h.get("id") for h in holdings] + [
        e.get("id") for _k in ("funded", "unfunded")
        for e in (last_funding.get(_k) if isinstance(last_funding, dict) and isinstance(last_funding.get(_k), list)
                  else [])
        if isinstance(e, dict)]
    _hidden1695 = _withheld_from_owner(vsb_id, _ids1695)
    if _hidden1695:
        _gone1695 = [h for h in holdings if str(h.get("id")) in _hidden1695]
        holdings = [h for h in holdings if str(h.get("id")) not in _hidden1695]
        _gone_lf1695 = 0
        if isinstance(last_funding, dict):
            last_funding = dict(last_funding)
            for _k in ("funded", "unfunded"):
                if isinstance(last_funding.get(_k), list):
                    _kept = [e for e in last_funding[_k]
                             if not (isinstance(e, dict) and str(e.get("id")) in _hidden1695)]
                    _gone_lf1695 += len(last_funding[_k]) - len(_kept)
                    last_funding[_k] = _kept
        if _gone1695 or _gone_lf1695:
            #  review 2: what reached them and what came back are said too, so every total reconciles with the
            #  holdings shown (invested_total, funded_total_wst and returns_total each count them)
            withheld_positions = {
                "holdings": len(_gone1695),
                "invested_wst": round(sum(float(h.get("invested_wst") or 0.0) for h in _gone1695), 2),
                "funded_wst": round(sum(float(h.get("funded_wst") or 0.0) for h in _gone1695), 2),
                "returned_wst": round(sum(float(h.get("returned_wst") or 0.0) for h in _gone1695), 2),
                "last_funding_entries": _gone_lf1695,
                "basis": ("positions recorded in projects or living entities this entity's owner cannot read (a "
                          "cycle before W1695 scored every person's records), or in records the stores no longer "
                          "hold: kept in the store as written, counted in invested_total, funded_total_wst, "
                          "returns_total and positions_count, and not named here")}
    return {"vsb_id": vsb_id, "currency": "WST", "invested_total": pf["invested_total"],
            "positions_count": pf.get("positions_count", len(holdings)), "holdings": holdings,
            # W507 (FU-300) - WHAT REACHED the investees, beside what was allocated. Two different facts:
            # `invested_total` is what the investor set aside, `funded_total_wst` is what arrived. They
            # differ whenever the share is below 1.0 or a position names something that is not a live
            # entity, and a reader who sees only the first cannot tell those cases apart. Written by
            # _record_funding_outcome; returned here, because a field the writer stores and the reader
            # drops is a fact rendered nowhere.
            "funding_share": pf.get("funding_share"),
            "funding_share_source": pf.get("funding_share_source"),
            "funded_total_wst": round(pf.get("funded_total_wst", 0.0), 2),
            "last_funding": last_funding,                       # W1695 - without what the owner cannot read
            # W506 (P2.7(7)) x W507 (FU-300) - the label is now COMPUTED from what actually happened
            # rather than asserted: at share 0.0 nothing is funded and "recorded, unfunded" is the true
            # statement; above it, positions that reached a live entity ARE funded and must not claim
            # otherwise. The per-position detail is in `last_funding`.
            **_funding_disclosure(pf),
            **({"withheld_positions": withheld_positions} if withheld_positions else {}),   # W1695 (FU-1992)
            "pending_returns_wst": round(pf.get("pending_returns_wst", 0.0), 2),
            "returns_total": round(pf.get("returns_total", 0.0), 2),
            "recycled_total_wst": round(pf.get("recycled_total_wst", 0.0), 2),
            "updated_at": pf.get("updated_at"),
            "note": "Virtual/simulated venture portfolio — no real funds moved."}
