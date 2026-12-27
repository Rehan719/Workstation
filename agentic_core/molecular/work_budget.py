"""The work budget — measured in what is actually spent, and it can run down.

OWNER RULING 2026-09-30 (§18.1): the metabolic budget is measured in **wall-clock seconds and tokens**, the
things actually spent, because a figure may only carry the name of what it measured and "ATP" measures nothing.
This module is that budget. It is the honest instrument the ATP ratio was standing in for.

WHAT IT MEASURES, and what it refuses to measure
  · **seconds** — real. Every run path already records `duration_ms` into
    `api/operational_excellence.record_outcome`, and that one writer feeds this. So the figure comes from work
    the platform actually did, not from a coefficient.
  · **tokens** — counted where a model answers (W741). The producer existed all along and was thrown away:
    Ollama's final answer object carries `prompt_eval_count` and `eval_count`, and the local-model routes read
    only `response`. The native orchestrator's local route and the gateway's stream now read that count and
    hand it to `record_outcome(tokens=...)`, which passes it to `spend()` in the SAME call as the run's
    seconds, so a counted run is still one run. A run nothing counted (the deterministic floor runs no model;
    an external answer that names no usage) adds nothing, and `tokens_spent` stays None with a
    reason until something has counted, because zero would read as "no tokens were used" when the truth is
    "nobody counted".

WHY IT CAN DEPLETE, which the thing it replaces could not
  `atp_simulator` consumes `0.1 * load` against a production of `0.5 * efficiency`, so production always won and
  `atp_depletion_state()` computes `can_deplete = False`. Every threshold written against that term — the
  economy's reserve raise, the heartbeat's `self_recovery` and `metabolic_throttle` — was unreachable for the
  whole life of the process, and the UI already told viewers it never limits a run. A budget that cannot run down
  is not a budget. This one is a fraction of a stated capacity and reaches 1.0 when the capacity is spent.

IT SHIPS INERT. `enabled()` is False unless `WORKSTATION_WORK_BUDGET=true`. Off, no admission changes and
no throttle is reachable — the ruling requires that, because making `atp < 0.3` reachable switches on
behaviour that has never once fired and would cap all cognition to serial.
ON (W742), `gate()` is read by one consumer, which registers itself when it is imported: the native homeostasis
controller's admission. While the gate holds (the window's capacity is spent, or the store cannot be read
whole), the native workflow tree and the org cascade run their nodes one at a time; single model calls,
deliverables and every other AI door are not held, and no run is refused or deferred. `gates_anything` is
computed from the switch AND the readers loaded.

EACH ENTITY HAS ITS OWN FIGURE, AND THE PLATFORM DERIVES ITS CARRYING CAPACITY (S18.6, W743). A run that names
its owner - and its VSB, when it ran for one - is booked to them as well as to the platform total, and to no
other entity: a VSB's figure sits under the owner whose run named it, so no run is booked to a sibling's figure
or to another owner's, and one VSB id run by two owners is two entities. The runs that name an owner are an AI
call, a cascade tier, a deliverable and a fabric swarm run. An entity's capacity is an equal share of its
parent's among the parent's entities measured this window - derived, never set - and the least headroom on its
chain (the platform, its owner, its VSB) is reported. The carrying capacity is the stated capacity divided by
the mean measured spend per entity, computed on every read and stored nowhere. With the switch off these figures are
REPORTED, NOT ENFORCED: nothing is admitted or refused on any figure.

WHOSE FIGURE IT IS (W1765; OWNER RULING 2026-11-22, S18.1). Every reading of the energy figure and of the gate says
whose figure it read (`scope`): SCOPE_PLATFORM, the platform's total, or SCOPE_CHAIN, this run's chain (the platform,
its owner, its entity). With the switch off it is always the platform's total, and only that sentence is added. With
it on, admission and the energy figure read the platform's total while one person at most has run work this window
(the people counted from this budget's own records: the owners its spends were booked to), and once a second person
has, each run's own chain: the most-spent level of the platform, the run's owner and its entity, each against the
capacity _entity_view derives for it. A run's owner is the one its reader names, else the signed-in person whose
request it runs in; a run that names none has the platform level alone. Births and divisions read none of this: what
a birth reads is birth_reading(), which refuses nothing.
"""
from __future__ import annotations

import os
import time
from typing import Any, Dict, Optional

from agentic_core.config import atomic_write_json, data_path, read_json_reported, store_lock

# A stated capacity, per window, in the unit named. Not derived from anything measured yet — so it is
# declared here as an assumption rather than presented as a measurement, and the state() basis says so.
WINDOW_SECONDS = 6 * 3600.0            # the length of a circadian window in this platform's clock
CAPACITY_SECONDS = 3600.0              # one hour of real work per window
_ENV = "WORKSTATION_WORK_BUDGET"


def enabled() -> bool:
    """The ruling requires this ships inert. Off, the budget records and reports but gates nothing."""
    return os.getenv(_ENV, "false").strip().lower() == "true"


#  W742 (S18.1) - WHO READS THE GATE, registered by each reader when it loads. `gates_anything` is computed from
#  this and the switch rather than typed, so a process that never loads a reader reports that nothing gates there.
_CONSUMERS: Dict[str, str] = {}


def register_consumer(name: str, effect: str) -> None:
    """Called once, at import, by code that reads gate() and acts on `holds`."""
    _CONSUMERS[str(name)] = str(effect)


def _store():
    return data_path("work_budget.json")


def _blank() -> Dict[str, Any]:
    return {"window_started": time.time(), "seconds_spent": 0.0, "tokens_spent": None, "calls": 0}


def _load() -> tuple[Dict[str, Any], Optional[str]]:
    rec, why = read_json_reported(_store(), None)
    if not isinstance(rec, dict):
        return _blank(), why
    # a window that has expired starts a new one rather than accumulating for ever
    if time.time() - float(rec.get("window_started") or 0) > WINDOW_SECONDS:
        return _blank(), why
    return rec, why


def _book(rec: Dict[str, Any], owner_id: Optional[str], vsb_id: Optional[str], seconds: float) -> None:
    """S18.6 (W743) - book one spend to the entity that ran it (its owner, and its VSB under that owner) and to
    no other.

    The carrying capacity is derived from measured PER-ENTITY spend, so the budget keeps each entity's own figure
    beside the platform total. A VSB's figure sits UNDER the owner that ran the work: one owner's run is never
    booked to another owner's entity, and one VSB's spend is never booked to a sibling's. A run that names no
    owner is booked to the platform total alone - including one that names a VSB, because whose entity it is
    cannot be guessed - and that share is reported as unattributed, never apportioned to anyone. A spend of no
    seconds books nothing here, so every entity counted is one that spent. An entity map that is not a
    mapping is left as found (the platform total still books), never replaced by a reader's default; a
    figure inside it that is not a number fails the whole spend, as a malformed platform figure does, and
    every reader of the budget then reports it unreadable rather than show a figure.
    """
    s = max(0.0, float(seconds))
    if not owner_id or s <= 0:
        return
    owners = rec.setdefault("owners", {})
    owner = owners.setdefault(str(owner_id), {}) if isinstance(owners, dict) else None
    if not isinstance(owner, dict):
        return
    owner["seconds_spent"] = round(float(owner.get("seconds_spent") or 0.0) + s, 3)
    owner["calls"] = int(owner.get("calls") or 0) + 1
    if not vsb_id:
        return
    vsbs = owner.setdefault("vsbs", {})
    vsb = vsbs.setdefault(str(vsb_id), {}) if isinstance(vsbs, dict) else None
    if isinstance(vsb, dict):
        vsb["seconds_spent"] = round(float(vsb.get("seconds_spent") or 0.0) + s, 3)
        vsb["calls"] = int(vsb.get("calls") or 0) + 1


def spend(seconds: float = 0.0, tokens: Optional[int] = None, *,
          owner_id: Optional[str] = None, vsb_id: Optional[str] = None,
          answers: Optional[int] = None) -> None:
    """Record work actually done. Never raises into a caller — accounting is not the work.

    Written under `store_lock` + `atomic_write_json`: this is a shared store, and the concurrency class that
    cost three data-loss incidents applies here as much as anywhere.
    """
    try:
        if seconds <= 0 and tokens is None:
            return
        with store_lock(_store()):
            rec, _why = _load()
            if _why:
                # W577 (FU-395) — the TENTH write path of this class, found by the guard rather than by
                # me. `_load` already returns its reason and `spend` discarded it, then wrote `rec` back:
                # a partial read loses accumulated spend, and persisting the lower total UNDERSTATES
                # consumption, which makes the budget look more available than it is. Accounting never
                # raises into a caller (that contract stands), so this does not refuse - it declines to
                # WRITE, which is the part that would have made the loss permanent, and says so.
                import logging as _lg577
                _lg577.getLogger("molecular.work_budget").error(
                    "a spend of %.3fs/%s tokens was NOT recorded: the budget store could not be read "
                    "whole (%s), and writing back the recoverable part would have discarded spend "
                    "already accumulated and understated consumption", float(seconds), tokens, _why)
                return
            rec["seconds_spent"] = round(float(rec.get("seconds_spent") or 0.0) + max(0.0, float(seconds)), 3)
            #  W741 (S18.1) - a count is a MEASUREMENT even when it is 0, so the test is `is not None`
            #  (a truthiness test dropped a counted zero and left "nobody counted"). How many spends carried a
            #  count is kept beside the total, because a total over some runs is not a total over all of them.
            if tokens is not None:
                rec["tokens_spent"] = int(rec.get("tokens_spent") or 0) + int(tokens)
                #  W847 (FU-1121) - one spend can carry several counted answers: the outermost run of a nest
                #  spends once with every count inside it, and says how many it carries
                rec["token_calls"] = int(rec.get("token_calls") or 0) + (max(1, int(answers)) if answers else 1)
            rec["calls"] = int(rec.get("calls") or 0) + 1
            from agentic_core.made_files import named_has_ended
            if named_has_ended(owner_id):               # FU-9911 - erased while the run went on: its name does not come back
                owner_id = None
            _book(rec, owner_id, vsb_id, seconds)       # S18.6 (W743) - the entity that ran it, and no other
            atomic_write_json(_store(), rec)
    except Exception:                                  # noqa: BLE001 — accounting never breaks a run
        return


def _owners(rec: Dict[str, Any]) -> Dict[str, Dict[str, Any]]:
    """The per-owner figures; a malformed map reads as none, and a reader never repairs it."""
    o = rec.get("owners")
    return {k: v for k, v in o.items() if isinstance(v, dict)} if isinstance(o, dict) else {}


def _vsbs(owner: Dict[str, Any]) -> Dict[str, Dict[str, Any]]:
    v = owner.get("vsbs")
    return {k: x for k, x in v.items() if isinstance(x, dict)} if isinstance(v, dict) else {}


def _secs(figure: Dict[str, Any]) -> float:
    return float(figure.get("seconds_spent") or 0.0)


#  S18.6 (W743) - what an entity's own figures are FOR, said once wherever they are reported. gate() reads the
#  platform total, so an entity's own figure holds nothing back; leg 7 of the W743 guard drives gate() against an
#  entity with no headroom of its own, so this sentence cannot outlive the code it describes.
_ENTITY_GATE_NOTE = ("reported, not enforced: the S18.1 gate (gate()) reads the platform total, not an "
                     "entity's own figure")

#  W1765 (OWNER RULING 2026-11-22, S18.1) - WHOSE FIGURE IT IS, said by every reading of the energy figure and the gate
SCOPE_PLATFORM = "the platform's total"
SCOPE_CHAIN = "this run's chain: platform, owner, entity"


def _persons(rec: Dict[str, Any]) -> int:
    """How many people have run work this window, counted from this budget's own records: the owners its spends were
    booked to (W743). A run that named no owner is no one's, so it counts no person."""
    return len(_owners(rec))


def _reads_chain(rec: Dict[str, Any]) -> bool:
    """True when admission and the energy figure read each run's own chain: the switch on and a second person counted."""
    return enabled() and _persons(rec) >= 2


def _entity_gate_note(rec: Dict[str, Any]) -> str:
    """What reads an entity's own figure, computed on this read. Off, the note W743 wrote (nothing is enforced). On, the
    S18.1 gate reads the platform total until a second person has run work this window, then each run's own chain."""
    if not enabled():
        return _ENTITY_GATE_NOTE
    if not _reads_chain(rec):
        return ("reported, not enforced: the work budget is switched on and one person at most has run work this "
                "window, so the S18.1 gate (gate()) reads the platform total; once a second person has, it reads each "
                "run's own chain (the platform, its owner, its entity), as the Owner ruled on 2026-11-22")
    return ("enforced at admission: the work budget is switched on and two or more people have run work this window, "
            "so the S18.1 gate (gate()) reads each run's own chain (the platform, its owner, its entity), as the Owner "
            "ruled on 2026-11-22, and holds a run on its chain's most-spent level. An entity's own level is read where "
            "admission is told the run's entity: admission's callers name the run's owner and entity (W2501: the "
            "orchestrator's tree and cascade, deliverables' produce, the fabric's runs and the swarm's two runs), and "
            "a run that names none is held on the platform and the signed-in person's level")


def entity_gate(owner_id: Optional[str] = None) -> Dict[str, Any]:
    """For a route that serves an entity's own figure: whether it is enforced now, and the note that says so."""
    rec, _why = _load()
    return {"enforced": _reads_chain(rec), "note": _entity_gate_note(rec)}


def _request_owner() -> Optional[str]:
    """The signed-in person whose request this runs in (the identity W619 stamps on a run that names no owner)."""
    try:
        from agentic_core.api._ai_provenance import request_user
        return request_user() or None
    except Exception:                                  # noqa: BLE001 - no request, no person
        return None


def _reading(rec: Dict[str, Any], why: Optional[str], owner_id: Optional[str],
             vsb_id: Optional[str]) -> Dict[str, Any]:
    """W1765 - the share of capacity spent that admission and the energy figure read, and whose it is.

    Off, or with one person at most counted this window: the platform's total. On with a second person counted: the
    most-spent level of this run's own chain (the platform, its owner, its entity), each level's share being its own
    spend over the capacity _entity_view derives for it, so a run reads no more room than any level above it has."""
    spent = float(rec.get("seconds_spent") or 0.0)
    persons = _persons(rec)
    if not _reads_chain(rec):
        who = "no person has" if persons == 0 else "one person has"
        return {"scope": SCOPE_PLATFORM, "persons_measured": persons, "bound_by": ["platform"], "levels": None,
                "owner_id": None, "vsb_id": None,
                "fraction": min(1.0, spent / CAPACITY_SECONDS) if CAPACITY_SECONDS else 0.0,
                "scope_said": (SCOPE_PLATFORM + ": the seconds every person's runs spent this window, against the "
                               "platform's stated capacity; "
                               + ("the work budget is switched off, so nothing is admitted or refused on it"
                                  if not enabled() else
                                  f"the work budget is switched on and {who} run work this window (the people are "
                                  "the owners this budget booked), so admission and this figure read the platform's "
                                  "total until a second person does, as the Owner ruled on 2026-11-22"))}
    owner = owner_id or _request_owner()
    view = _entity_view(rec, why, owner, vsb_id if owner else None)
    shares = [(r["level"], min(1.0, r["seconds_spent"] / r["capacity_seconds"]) if r["capacity_seconds"] else 1.0)
              for r in view["levels"]]
    most = max(f for _l, f in shares)
    bound = [lv for lv, f in shares if f == most]
    chain = ("the platform level alone, since the run named no owner and no person is signed in to its request"
             if not owner else "the platform, its owner" + (" and its entity" if vsb_id else
                                                              " (it named no entity)"))
    return {"scope": SCOPE_CHAIN, "persons_measured": persons, "bound_by": bound, "levels": view["levels"],
            "owner_id": owner, "vsb_id": vsb_id if owner else None, "fraction": most,
            "scope_said": (SCOPE_CHAIN + f": {persons} people have run work this window (the people are the owners "
                           "this budget booked), so as the Owner ruled on 2026-11-22 admission and this figure read "
                           f"the most-spent level of this run's own chain, {chain}; the level that binds is "
                           + " and ".join(bound))}


def _per_entity(rec: Dict[str, Any]) -> Dict[tuple, float]:
    """Each entity's seconds this window, keyed (owner, VSB). An entity is a VSB under the owner whose runs named
    it, so one VSB id run by two owners is two entities - the same rows entity_states lists. Only entities that
    spent are counted."""
    per: Dict[tuple, float] = {}
    for okey, owner in _owners(rec).items():
        for vid, fig in _vsbs(owner).items():
            if _secs(fig) > 0:
                per[(okey, vid)] = _secs(fig)
    return per


def _entities_summary(rec: Dict[str, Any], spent: float) -> Dict[str, Any]:
    """How much of the platform's spend named the owner it ran for - as counts only, because this record is
    platform-wide and names no owner and no entity (each one's own figures are entity_state's)."""
    attributed = sum(_secs(o) for o in _owners(rec).values())
    return {"owners_measured": len(_owners(rec)), "entities_measured": len(_per_entity(rec)),
            "attributed_seconds": round(attributed, 3),
            "unattributed_seconds": round(max(0.0, spent - attributed), 3),
            "basis": (f"{attributed:.1f}s of the {spent:.1f}s recorded this window came from runs that named the "
                      "owner they ran for; the rest named none, so it counts in the platform total and is "
                      "apportioned to no one. These figures are " + _entity_gate_note(rec))}


def _carrying_capacity(rec: Dict[str, Any]) -> Dict[str, Any]:
    """S18.6 - how many entities the stated capacity carries at the per-entity demand MEASURED this window.

    DERIVED on every read and stored nowhere, so it moves when the budget moves; nothing sets it. An entity here
    is a VSB under the owner whose runs named it. With no run attributed to an entity this window the demand is
    unmeasured, and the capacity is None with that reason - never a number.
    """
    per = _per_entity(rec)
    if not per:
        return {"entities": None, "entities_measured": 0, "mean_seconds_per_entity": None, "over_capacity": None,
                "basis": ("UNMEASURED - no run this window was attributed to an entity, so no per-entity demand "
                          "is measured and no carrying capacity is derived; it is never set by hand")}
    n = len(per)
    mean = sum(per.values()) / n
    k = int(CAPACITY_SECONDS // mean)
    return {"entities": k, "entities_measured": n, "mean_seconds_per_entity": round(mean, 3),
            "over_capacity": n > k,
            "basis": (f"DERIVED, never set: the stated {CAPACITY_SECONDS:.0f}s per window divided by {mean:.1f}s, "
                      f"the mean recorded spend of the {n} entit{'y' if n == 1 else 'ies'} whose runs were "
                      f"attributed this window, carries {k}. It moves whenever the budget or the measured demand "
                      "moves; spend that named no entity is not in the mean, and the capacity it divides is a "
                      "STATED ASSUMPTION (capacity_basis). It is " + _entity_gate_note(rec))}


def birth_reading() -> Dict[str, Any]:
    """FU-1116 (W839) - what the derived carrying capacity says at a birth: read, recorded on the birth, and never
    acted on. Whether a birth may be refused over capacity is the Owner's decision, so nothing refuses on it, and the
    S18.1 switch (WORKSTATION_WORK_BUDGET) does not reach births. A budget that cannot be read whole is said."""
    rec, why = _load()
    if why:
        cap = {"entities": None, "entities_measured": None, "over_capacity": None,
               "basis": f"the work budget could not be read whole ({why}), so no capacity was derived at this birth"}
    else:
        cap = _carrying_capacity(rec)
    return {"consulted": True, "enforced": False,
            "carrying_capacity": cap.get("entities"), "entities_measured": cap.get("entities_measured"),
            "over_capacity": cap.get("over_capacity"), "capacity_basis": cap.get("basis"),
            "basis": ("the derived carrying capacity, read at this birth and recorded on it. Nothing is refused over "
                      "it: whether a birth may be refused over capacity is the Owner's decision, and the S18.1 "
                      "switch does not reach births")}


def _entity_view(rec: Dict[str, Any], why: Optional[str], owner_id: Optional[str],
                 vsb_id: Optional[str]) -> Dict[str, Any]:
    owners = _owners(rec)
    levels = [("platform", CAPACITY_SECONDS, float(rec.get("seconds_spent") or 0.0))]
    n_owners = n_vsbs = 0
    if owner_id:
        n_owners = len(set(owners) | {str(owner_id)})
        owner_cap = CAPACITY_SECONDS / n_owners
        own = owners.get(str(owner_id)) or {}
        levels.append(("owner", owner_cap, _secs(own)))
        if vsb_id:
            vsbs = _vsbs(own)
            n_vsbs = len(set(vsbs) | {str(vsb_id)})
            levels.append(("vsb", owner_cap / n_vsbs, _secs(vsbs.get(str(vsb_id)) or {})))
    rows = [{"level": name, "capacity_seconds": round(cap, 3), "seconds_spent": round(used, 3),
             "headroom_seconds": round(max(0.0, cap - used), 3)} for name, cap, used in levels]
    least = min(r["headroom_seconds"] for r in rows)
    return {"owner_id": owner_id, "vsb_id": vsb_id if owner_id else None,
            "unit": "wall-clock seconds of recorded run time",
            "levels": rows,
            "least_headroom_seconds": least,
            "bound_by": [r["level"] for r in rows if r["headroom_seconds"] == least],
            "capacity_basis": (
                f"DERIVED, never set: the stated {CAPACITY_SECONDS:.0f}s per window"
                + (f", shared equally among the {n_owners} owner(s) measured this window (this one counted)"
                   if n_owners else "; no owner was named, so only the platform level applies")
                + (f", then among this owner's {n_vsbs} entit{'y' if n_vsbs == 1 else 'ies'} measured this "
                   "window (this one counted)" if n_vsbs else "")
                + ". The least headroom on the chain is reported, every level at that least is named, and a "
                  "sibling's spend never enters an entity's own level. It is " + _entity_gate_note(rec)),
            "store_incomplete": why}


def entity_state(owner_id: Optional[str] = None, vsb_id: Optional[str] = None) -> Dict[str, Any]:
    """ONE entity's own figures beside the platform's: what it spent, its derived capacity, and the LEAST headroom
    on its chain (the platform, its owner, its VSB), so no entity shows more room than a level above it, while a
    sibling's spend never reduces its own level. What reads it is said in capacity_basis (_entity_gate_note)."""
    rec, why = _load()
    return _entity_view(rec, why, owner_id, vsb_id)


def entity_states(limit: int = 5) -> list:
    """The entities measured this window (the rows _per_entity counts), busiest first, each as entity_state
    reports it - for the admin-only organism status. The platform-wide state() names no one."""
    rec, why = _load()
    ranked = sorted(((s, okey, vid) for (okey, vid), s in _per_entity(rec).items()), reverse=True)
    return [_entity_view(rec, why, okey, vid) for _used, okey, vid in ranked[:max(0, int(limit))]]


def state() -> Dict[str, Any]:
    """The budget, with every figure named for what it measures."""
    rec, why = _load()
    spent = float(rec.get("seconds_spent") or 0.0)
    fraction = min(1.0, spent / CAPACITY_SECONDS) if CAPACITY_SECONDS else 0.0
    tokens = rec.get("tokens_spent")
    return {
        "unit": "wall-clock seconds of recorded run time",
        "enabled": enabled(),
        "capacity_seconds": CAPACITY_SECONDS,
        "seconds_spent": round(spent, 3),
        "fraction_spent": round(fraction, 4),
        #  W775 (FU-1102) - S18.1 rules both units; the fraction is SECONDS ALONE, said where it is read
        "capacity_tokens": None,
        "fraction_basis": ("seconds_spent / capacity_seconds, SECONDS ALONE: tokens are recorded beside it but no "
                           "token capacity is stated, so tokens do not enter the fraction and cannot hold "
                           "anything"),
        "calls_recorded": int(rec.get("calls") or 0),
        "window_seconds": WINDOW_SECONDS,
        "window_started": rec.get("window_started"),
        "tokens_spent": tokens,
        #  W741 (S18.1) - how many spends carried a count; the total covers THOSE model answers only
        "tokens_counted_calls": int(rec.get("token_calls") or 0),
        "tokens_basis": (f"measured - {tokens} token(s) reported by the serving model itself, over "
                         f"{int(rec.get('token_calls') or 0)} counted model answer(s) this window; "
                         f"{int(rec.get('calls') or 0)} spend(s) were recorded in all, which is not a count of "
                         "answers: since W847 a nest spends once, with every model answer inside it, and a run "
                         "nothing counted adds no tokens (the deterministic floor runs no model, and an external "
                         "accelerant's answer is counted from the usage it reports, since W870, or not at all when "
                         "it names none)"
                         if tokens is not None else
                         "NOT RECORDED — no run this window reported a token count (a count comes only from a "
                         "model's own answer; the deterministic floor runs no model), so this is null rather "
                         "than 0; zero would read as 'no tokens were used' when nobody counted"),
        "capacity_basis": (f"{CAPACITY_SECONDS:.0f} seconds per {WINDOW_SECONDS / 3600:.0f}-hour window is a "
                           "STATED ASSUMPTION, not a measurement — nothing here has yet measured what this "
                           "platform's sustainable rate is"),
        #  W742 (S18.1) - true only with the switch on AND a reader of the gate loaded in this process
        "gates_anything": enabled() and bool(_CONSUMERS),
        "consumers": dict(_CONSUMERS),
        "holding_reason": _hold_reason(fraction, why),
        "gate_basis": _gate_basis(fraction, why, rec),
        #  W1765 (OWNER RULING 2026-11-22) - whose figures these are, and whose admission reads now
        "scope": SCOPE_PLATFORM,
        "scope_said": (SCOPE_PLATFORM + ": this report is platform-wide and names no one; "
                       + _reading(rec, why, None, None)["scope_said"].split(": ", 1)[1]
                       if not _reads_chain(rec) else
                       SCOPE_PLATFORM + ": this report is platform-wide and names no one; admission and the energy "
                       "figure read " + SCOPE_CHAIN + ", since a second person has run work this window"),
        "admission_reads": SCOPE_CHAIN if _reads_chain(rec) else SCOPE_PLATFORM,
        "persons_measured": _persons(rec),
        #  W742 - what the figure is a sum OF, said where the gate reads it
        "spend_basis": ("the sum of the run durations the platform recorded, each nest counted once (W847): a run "
                        "recorded inside a marked run (a model attempt inside the AI call that made it; an AI call "
                        "inside a deliverable, a composition, a swarm, a cascade tier, the board or a "
                        "transformation) is held by the outermost run, which spends its own duration with the "
                        "tokens its inner runs counted. A run made where the mark does not reach (a worker thread "
                        "started without it) can still be counted at two levels. Durations a caller reported "
                        "through /api/v1/operations/record are not counted. A model attempt that was cancelled, or "
                        "whose stream its caller closed, is spent as a finished one is, with the tokens counted so "
                        "far or none where its server reported none (W1762). A run whose process ended before it "
                        "returned spent nothing here; the composition runs listing says it started and did not "
                        "finish"),
        "basis": (f"{spent:.1f}s of a stated {CAPACITY_SECONDS:.0f}s capacity is recorded spent this window, "
                  f"from {int(rec.get('calls') or 0)} run(s) whose duration was measured — and "
                  + _gate_basis(fraction, why, rec)),
        #  S18.6 (W743) - derived on this read from the per-entity figures, as COUNTS: this record is platform-wide,
        #  so it names no owner and no entity (entity_state reports one entity's own)
        "entities": _entities_summary(rec, spent),
        "carrying_capacity": _carrying_capacity(rec),
        "store_incomplete": why,
    }


def energy(owner_id: Optional[str] = None, vsb_id: Optional[str] = None) -> Dict[str, Any]:
    """W900 (FU-1112, S18.1) - THE ENERGY RATIO, DERIVED FROM WHAT IS SPENT: the share of this window's stated
    capacity that is left, 1.0 when the window opens and 0.0 when the capacity is spent. `acts` says whether the
    Owner's setting is on: only then do the energy thresholds read this figure (energy_term), which is the ruling's
    inert setting - switching the budget on is what makes those thresholds reachable.
    W1765 (OWNER RULING 2026-11-22) - `scope` says whose figure it is: the platform's total, or, with the switch on and
    a second person counted this window, the run's own chain (owner_id and vsb_id, else the signed-in person)."""
    rec, why = _load()
    spent = float(rec.get("seconds_spent") or 0.0)
    r = _reading(rec, why, owner_id, vsb_id)
    fraction = r["fraction"]
    acts = enabled()
    if r["scope"] == SCOPE_CHAIN:
        _of = (f"1 - the share spent of the most-spent level of this run's chain ({' and '.join(r['bound_by'])}), "
               "each level's capacity derived from the stated capacity this window (a stated assumption)")
    else:
        _of = (f"1 - {spent:.1f}s spent / {CAPACITY_SECONDS:.0f}s stated capacity this window (the capacity "
               "is a stated assumption)")
    return {"ratio": round(max(0.0, 1.0 - fraction), 4), "acts": acts,
            "unit": "the share of this window's stated capacity left, in wall-clock seconds",
            "scope": r["scope"], "scope_said": r["scope_said"], "bound_by": r["bound_by"],
            "persons_measured": r["persons_measured"],
            "basis": (_of
                      + (f"; the record could not be read whole ({why})" if why else "")
                      + ("; the work budget is switched on, so the energy thresholds and the composite's metabolic "
                         "term read this figure" if acts else
                         "; the work budget is switched off (WORKSTATION_WORK_BUDGET), so nothing reads this "
                         "figure: the energy thresholds read the ATP simulator, which cannot fall, and stay inert "
                         "as ruled")),
            "store_incomplete": why}


def energy_term(simulated: Optional[float], reading: Optional[Dict[str, Any]] = None) -> tuple:
    """W900 (FU-1112, S18.1) - the figure an energy threshold reads, and where it came from: the work budget's
    remaining share while the budget is switched on, and the ATP simulator's figure while it is off."""
    e = reading if reading is not None else energy()
    if e.get("acts") and e.get("ratio") is not None:
        return float(e["ratio"]), "work_budget"
    return simulated, "atp_simulator"


def _hold_reason(fraction: float, why: Optional[str]) -> Optional[str]:
    """Why the S18.1 throttle holds right now, or None. Off, it never holds."""
    if not enabled():
        return None
    if why:
        return (f"the budget store could not be read whole ({why}); an unreadable budget is not an "
                "available one, so the throttle holds")
    if fraction >= 1.0:
        return (f"the stated capacity of {CAPACITY_SECONDS:.0f}s for this {WINDOW_SECONDS / 3600:.0f}-hour "
                "window is recorded spent")
    return None


def _gate_basis(fraction: float, why: Optional[str], rec: Optional[Dict[str, Any]] = None) -> str:
    """What the gate does in THIS process, computed from the switch, the registered readers and the figure."""
    if not enabled():
        return f"it GATES NOTHING: the budget ships inert until {_ENV}=true, per the Owner's ruling"
    if not _CONSUMERS:
        return f"{_ENV} is on, but no reader of the gate is loaded in this process, so it gates nothing here"
    readers = "; ".join(f"{k} ({v})" for k, v in sorted(_CONSUMERS.items()))
    held = _hold_reason(fraction, why)
    _chain = rec is not None and _reads_chain(rec)
    return (f"it GATES: {readers}. "
            + (f"It is HOLDING now: {held}" if held else
               "It is not holding the platform: its capacity is not yet spent" if _chain else
               "It is not holding: the capacity is not yet spent")
            + (". A second person has run work this window, so admission reads each run's own chain (the platform, "
               "its owner, its entity), as the Owner ruled on 2026-11-22: a run whose chain has a level spent is "
               "held while the platform has room" if _chain else ""))


def gate(owner_id: Optional[str] = None, vsb_id: Optional[str] = None) -> Dict[str, Any]:
    """THE S18.1 THROTTLE (W742), read where cognition is admitted. `holds` is True only with the switch on and
    the window's capacity spent, or the store unreadable. Never raises into a caller: if the budget cannot be
    read at all while the switch is on, it holds and says why.
    W1765 (OWNER RULING 2026-11-22) - with the switch on and a second person counted this window, the capacity read is
    the run's own chain's (owner_id and vsb_id, else the signed-in person): it holds when any level of it is spent.
    `scope` says which was read."""
    try:
        st = state()
        rec, why = _load()
        r = _reading(rec, why, owner_id, vsb_id)
    except Exception as exc:                           # noqa: BLE001 - said, never substituted
        on = enabled()
        why = f"the work budget could not be read ({exc.__class__.__name__}: {exc})"
        return {"enabled": on, "holds": on,
                "reason": (why + "; an unreadable budget is not an available one, so the throttle holds")
                if on else None,
                "basis": why}
    reason = st["holding_reason"]
    if reason is None and r["scope"] == SCOPE_CHAIN and r["fraction"] >= 1.0:
        reason = (f"the {' and '.join(r['bound_by'])} level of this run's chain is recorded spent this window, and a "
                  "second person has run work, so admission reads the run's own chain (the Owner's ruling of "
                  "2026-11-22)")
    if reason is not None:
        __import__("agentic_core.ops.intake", fromlist=["note"]).note("work_budget", "work_budget", "window_spent")  # W2107
    return {"enabled": st["enabled"], "holds": reason is not None,
            "reason": reason, "fraction_spent": st["fraction_spent"],
            "scope": r["scope"], "scope_said": r["scope_said"], "bound_by": r["bound_by"],
            "persons_measured": r["persons_measured"],
            "chain_fraction_spent": round(r["fraction"], 4) if r["scope"] == SCOPE_CHAIN else None,
            "basis": st["basis"], "spend_basis": st["spend_basis"]}
