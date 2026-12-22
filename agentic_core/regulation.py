"""G57 (Q01: W1960; P6.14 clause 3) - REGULATION THAT REGULATES, behind one switch that ships off.

Ledger v16 R4.15 and R6.13 found the organism's regulators regulating nothing real: an energy figure that cannot fall,
a circadian clock that reaches cognition but not the economy's metabolism, and six cycle setpoints that are
aspirations (no unit, so nothing is compared and nothing acts). P6.14 clause 3 asks for those rows re-measured, and the
ones still open closed. This module does both:

  * MEASURE (always, read only). `measure()` re-measures the three rows from the modules that own them, one read each:
    the organism bus (organism/biobus.py: whether the ATP simulator can fall, and the circadian phase), the native
    homeostasis (ai/native/homeostasis.py: whether its conserving posture is reachable), the cycles' surface
    (api/cycles.py: its one rule for whether a setpoint and a measurement can be compared) and the economy's
    metabolism (economy/metabolism.py: whether its cycle reads this module). Each row says closed or open, what was
    measured and how; nothing is stored.
  * REGULATE (only while the switch is on). With WORKSTATION_REGULATION holding the word true, an entity's money cycle
    (economy/metabolism.py run_cycle, virtual WST only) takes its reserve rate through `reserve()`:
      - the energy figure that CAN fall: the work budget's remaining share (molecular/work_budget.py, S18.1), read for
        this entity's chain. It acts only while the Owner's own work-budget switch is on too, as that ruling requires;
        this module never turns it on, and says which figure it read.
      - the circadian map reaching metabolism: CIRCADIAN_RESERVE, a stated map from the organism's circadian phase to
        a reserve added in that phase (more is kept back in the rest phases).
      - an enforced cycle setpoint: the water cycle (liquidity, the entity's own waterfall pots in virtual WST) has a
        STATED setpoint in the unit its binding measures (docs/REGULATION_SETPOINTS.json), so the deviation is real;
        below its tolerance the reserve is raised by the row's stated step. A cycle with no stated setpoint in its own
        unit is reported and not enforced.
    The reserve never passes RESERVE_CAP (the economy's own conserving cap), and every step is recorded on the cycle's
    outcome with its source. Nothing is paid, approved or decided: a reserve is a share kept back in the same virtual
    books, and the cycle is run by whoever ran it before.

Off (the default, and on every machine this repository configures), `reserve()` returns the rate it was given and says
the switch is off, so every cycle is exactly as before. The stated values (the circadian map and the water setpoint)
are stated defaults for review, not tuned from data, and the answer says so.
"""
from __future__ import annotations

import json
import os
import pathlib
from typing import Any, Dict, Optional, Tuple

SWITCH = "WORKSTATION_REGULATION"
ROOT = pathlib.Path(__file__).resolve().parents[1]
SETPOINTS = ROOT / "docs" / "REGULATION_SETPOINTS.json"
RESERVE_CAP = 0.6                       # the economy's own conserving cap (economy/metabolism.py run_cycle)

#  THE CIRCADIAN MAP: the organism's four phases (organism/biobus.py _circadian_cycle) and the reserve each adds.
#  Stated for review (G57, 2026-12-21), not tuned: the rest phases keep a little more back.
CIRCADIAN_RESERVE = {"ACTIVE_FOCUS": 0.0, "ACTIVE_REST": 0.02, "MAINTENANCE_FOCUS": 0.03, "MAINTENANCE_REST": 0.05}
CIRCADIAN_SAID = ("a stated map from the organism's circadian phase to a reserve added in that phase (G57's stated "
                  "default for review, not tuned from data)")
OFF_SAID = ("the regulation switch (WORKSTATION_REGULATION) is off, so the reserve rate was taken as given: no energy, "
            "circadian or setpoint step was applied")


def enabled() -> bool:
    """On only when the switch holds the word true (case and spaces aside); 1, yes and on are off."""
    return os.getenv(SWITCH, "").strip().lower() == "true"


def setpoints() -> Dict[str, Any]:
    """The stated setpoints, read whole from docs/REGULATION_SETPOINTS.json (read only). A file not read whole states
    no setpoint, so nothing is enforced and the answer says why."""
    try:
        raw = json.loads(SETPOINTS.read_text(encoding="utf-8"))
        rows = raw["setpoints"]
        if not isinstance(rows, dict):
            raise ValueError("setpoints is not an object")
        return {"rows": rows, "said": ""}
    except (OSError, ValueError, KeyError, TypeError) as exc:
        return {"rows": {}, "said": f"the stated setpoints could not be read whole ({exc.__class__.__name__}), so none "
                                    f"is enforced"}


def _phase() -> str:
    from agentic_core.organism import biobus
    return biobus._circadian_cycle()


def cycle_setpoints(vsb_id: Optional[str] = None) -> list:
    """Each cycle, its stated setpoint (or none), whether the setpoint and the measurement can be compared (the cycles'
    surface's own rule, api/cycles.comparability), the deviation where they can, and whether it is enforced now."""
    from agentic_core.api.cycles import comparability
    from agentic_core.biomimicry.cycles import bindings
    stated, on = setpoints(), enabled()
    out = []
    for name, b in bindings.read_all(vsb_id).items():
        row = stated["rows"].get(name) if isinstance(stated["rows"].get(name), dict) else None
        assessable = bool(b.get("assessable"))
        unit = (row or {}).get("unit")
        ok, why = comparability(assessable, unit, b.get("unit"))
        item: Dict[str, Any] = {"cycle": name, "subject": b.get("subject"), "assessable": assessable,
                                "measured_unit": b.get("unit"), "stated": row is not None}
        if row is None:
            item.update(enforced=False, said=("no setpoint is stated for this cycle in its own unit, so it is reported "
                                              "and not enforced" + (f" ({stated['said']})" if stated["said"] else "")))
        elif not ok:
            item.update(setpoint=row.get("setpoint"), unit=unit, enforced=False,
                        said=f"its stated setpoint is not enforced: {why}")
        else:
            sp, tol = float(row["setpoint"]), float(row.get("tolerance") or 0.0)
            value = float(b["value"])
            dev = (value - sp) / sp if sp else 0.0
            below = dev < -tol
            item.update(setpoint=sp, unit=unit, tolerance=tol, value=value, deviation=round(dev, 6), below=below,
                        stated_by=row.get("stated_by"), acts=row.get("acts"), reserve_step=row.get("reserve_step"),
                        enforced=on,
                        said=(f"{value} against the stated setpoint {sp} {unit} (tolerance {tol}): "
                              + ("below it" if below else "within it or above")
                              + ("; enforced on the entity's money cycle" if on else f"; not enforced: {OFF_SAID}")))
        out.append(item)
    return out


def reserve(vsb_id: str, reserve_rate: float, owner_id: Optional[str] = None) -> Tuple[float, Dict[str, Any]]:
    """The reserve rate an entity's money cycle applies, and the record of every step. Off: the rate as given."""
    rate = float(reserve_rate)
    if not enabled():
        return rate, {"switch": SWITCH, "on": False, "applied": [], "rate_in": rate, "rate_out": rate,
                      "said": OFF_SAID}
    steps = []
    #  1. the energy figure that can fall (the work budget's remaining share, for this entity's chain). The cycle's own
    #  energy step (economy/metabolism.py: below 0.3 it adds 0.15) is already in the rate it passes here, so it is
    #  recorded, never added twice
    from agentic_core.molecular import work_budget
    e = work_budget.energy(owner_id, vsb_id)
    steps.append({"step": "energy", "add": 0.0, "ratio": e.get("ratio"), "acts": bool(e.get("acts")),
                  "from": ("the cycle's own energy step, already in the rate given: the work budget's remaining share "
                           "for this entity's chain" if e.get("acts") else
                           "not read: the work budget's own switch (WORKSTATION_WORK_BUDGET) is off, and this module "
                           "never turns it on")})
    #  2. the circadian map reaching metabolism
    phase = _phase()
    add = float(CIRCADIAN_RESERVE.get(phase, 0.0))
    steps.append({"step": "circadian", "phase": phase, "add": add, "from": CIRCADIAN_SAID})
    #  3. the enforced setpoints
    for c in cycle_setpoints(vsb_id):
        if c.get("enforced") and c.get("below"):
            steps.append({"step": f"setpoint:{c['cycle']}", "add": float(c.get("reserve_step") or 0.0),
                          "from": c["said"]})
    total = sum(float(s.get("add") or 0.0) for s in steps)
    out = round(min(RESERVE_CAP, rate + total), 3) if total > 0 else rate
    return out, {"switch": SWITCH, "on": True, "applied": steps, "rate_in": rate, "rate_out": out,
                 "capped": rate + total > RESERVE_CAP,
                 "said": (f"the reserve rate {rate} became {out}: each step and its source is listed; the cap is "
                          f"{RESERVE_CAP}. A reserve is a share kept back in the entity's own virtual books")}


def measure(vsb_id: Optional[str] = None) -> Dict[str, Any]:
    """P6.14 clause 3: the regulation rows re-measured, each closed or open with what was measured. Read only."""
    from agentic_core.organism import biobus
    from agentic_core.ai.native.homeostasis import homeostasis
    from agentic_core.molecular import work_budget
    from agentic_core.economy import metabolism
    import inspect
    dep = biobus.atp_depletion_state()
    try:
        org = homeostasis.snapshot().get("organism") or {}
    except Exception as exc:                            # noqa: BLE001 - said, never substituted
        org = {"read": f"not read ({exc.__class__.__name__})"}
    e = work_budget.energy(None, vsb_id)
    on = enabled()
    energy_can_fall = bool(e.get("acts")) or bool(dep.get("can_deplete"))
    _src = inspect.getsource(metabolism.EconomicMetabolism.run_cycle)
    wired = "_reg57.reserve(" in _src
    energy_wired = "_wb901.energy(" in _src                  # the cycle's own energy step (W901)
    cyc = cycle_setpoints(vsb_id)
    enforced = [c["cycle"] for c in cyc if c.get("enforced")]
    stated = [c["cycle"] for c in cyc if c.get("stated")]
    rows = [
        {"id": "energy", "claim": "an energy figure that can fall",
         "closed": energy_wired, "acting_now": energy_can_fall,
         "measured": {"atp_can_fall": dep.get("can_deplete"), "work_budget_acts": bool(e.get("acts")),
                      "conserving_posture_reachable": org.get("conserving_posture_reachable")},
         "said": ("the work budget's remaining share is the energy figure that can fall (seconds actually spent); it "
                  "acts while the Owner's WORKSTATION_WORK_BUDGET is on, and is "
                  + ("on here" if e.get("acts") else "off here, so the ATP simulator (which cannot fall) is read")
                  + "; this module reads it on the money cycle while the regulation switch is on")},
        {"id": "circadian_metabolism", "claim": "the circadian map reaching metabolism",
         "closed": wired, "acting_now": wired and on,
         "measured": {"phase": _phase(), "map": dict(CIRCADIAN_RESERVE), "metabolism_reads_it": wired,
                      "switch_on": on},
         "said": ("the economy's money cycle takes its reserve through this module's circadian map"
                  + ("" if on else "; built and wired, and off until the regulation switch is on"))},
        {"id": "cycle_setpoints", "claim": "enforced cycle setpoints",
         "closed": wired and bool(stated), "acting_now": bool(enforced),
         "measured": {"stated": stated, "enforced": enforced, "cycles": len(cyc)},
         "said": (f"{len(stated)} of {len(cyc)} cycles have a setpoint stated in the unit their binding measures "
                  f"({', '.join(stated) or 'none'}); "
                  + (f"enforced now: {', '.join(enforced)}" if enforced else
                     "none is enforced now (the regulation switch is off, or no stated cycle is measured here)"))},
    ]
    return {"switch": {"name": SWITCH, "on": on}, "rows": rows,
            "said": ("P6.14 clause 3 re-measured at request time from the modules that own each figure; nothing here "
                     "is stored. A row is closed when its path is built and wired; acting_now says whether its switch "
                     "is on here (both ship off). The stated values are defaults for review, not tuned.")}
