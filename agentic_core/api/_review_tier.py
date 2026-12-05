"""THE TIER OF REVIEW A TOOL HAS REACHED - said on every answer, and UNREVIEWED until a record exists.

OWNER RULING 2026-10-12 (the review cell, first clause): every tool states the HIGHEST of three tiers it has
reached - checked by rule, reviewed by Workstation's specialist agent, signed by a qualified person - and
nothing reads as a higher tier than its record shows; a tool with no record says UNREVIEWED.

THIS MODULE READS AND STATES. It writes no record: the review cell's door writes them (review_cell.py, the
administrator's), and a tool with no record that counts says UNREVIEWED. What is here is the one function every
answer passes through, and the rules by which a stored record does or does not count:

  - a record names the tool it is for, the tier it claims, and the date;
  - an agent's review counts only when it names its checklist and the sources it read, and the agent is
    CALIBRATED, read from a run of its own on the calibration set (W691, W1183), never from a mark - an
    uncalibrated agent's review is reported, labelled with its calibration, and does not raise the tier;
  - W921 (clause 2): and only when it is a whole record - the tool version it reviewed, each source read as a row of
    the register of sources with its page and the date it was read, and what it could not check;
  - W1195c (FU-1821): and only when the model and build it names are those of the run that calibrated the agent, and
    it is dated on or after that run - one that is not is kept, labelled with its own reason, and does not raise the
    tier; an answer at that tier says it was reviewed by Workstation's specialist agent and not by a qualified person,
    as the RELEASE ruling of 2026-10-12 asks of every answer at it;
  - a person's signature counts only when it carries a name, a credential AS STATED (this platform verifies no
    credential, and says so), what was reviewed, and a date on which it lapses that has not passed;
  - a record that does not meet its tier's rule is counted as not meeting it, never read down to a lower tier.

No tier, record or sentence here claims a professional's role for an agent.
"""
from __future__ import annotations

import datetime as _dt
from typing import Any, Dict, List, Optional

UNREVIEWED = "unreviewed"
CHECKED_BY_RULE = "checked_by_rule"
REVIEWED_BY_AGENT = "reviewed_by_workstation_agent"
SIGNED_BY_PERSON = "signed_by_a_qualified_person"
#  lowest to highest; a tool states the HIGHEST it has reached
ORDER = (UNREVIEWED, CHECKED_BY_RULE, REVIEWED_BY_AGENT, SIGNED_BY_PERSON)
LABEL = {
    UNREVIEWED: "Unreviewed",
    CHECKED_BY_RULE: "Checked by rule",
    REVIEWED_BY_AGENT: "Reviewed by Workstation's specialist agent",
    SIGNED_BY_PERSON: "Signed by a qualified person",
}
STORE = "review_tier_records.json"
NOT_VERIFIED = "this platform does not verify a person's credential; it records what the person stated"


def _path():
    #  resolved when called, never held as a module constant: the data root differs per test worker
    from agentic_core.config import data_path
    return data_path(STORE)


def _records() -> Optional[List[Dict[str, Any]]]:
    """Every stored record, [] when none has been written, None when the store exists and cannot be read."""
    p = _path()
    if not p.exists():
        return []
    try:
        from agentic_core.config import read_json_strict
        data = read_json_strict(p, list, expect=list)
    except Exception:                       # noqa: BLE001 - unreadable is reported as unreadable, below
        return None
    return [r for r in (data or []) if isinstance(r, dict)]


def _source_register() -> Optional[Dict[str, Dict[str, Any]]]:
    """The register of sources (docs/SOURCES.json) by id, or None when it cannot be read."""
    import json
    from pathlib import Path
    try:
        rows = json.loads((Path(__file__).resolve().parents[2] / "docs" / "SOURCES.json").read_text(encoding="utf-8"))["rows"]
        return {str(r["id"]): r for r in rows if isinstance(r, dict) and r.get("id")}
    except (OSError, ValueError, KeyError, TypeError):
        return None


def _clause2_missing(record: Dict[str, Any], today: _dt.date) -> Optional[str]:
    """W921 (P5.15 clause 2) - what an agent's review lacks of a whole record, or None when it lacks nothing."""
    if not str(record.get("tool_version") or "").strip():
        return "it does not say which version of the tool it reviewed"
    if not str(record.get("could_not_check") or "").strip():
        return "it does not say what it could not check (it says 'nothing' when that is so)"
    register = _source_register()
    if register is None:
        return "the register of sources (docs/SOURCES.json) could not be read, so no source it names can be checked"
    for s in record.get("sources_read") or []:
        if not isinstance(s, dict):
            return (f"the source {str(s)[:60]!r} is not recorded with the page read and the date it was read "
                    f"(a record from before clause 2 is not counted)")
        sid = str(s.get("source") or "").strip()
        if sid not in register:
            return f"the source {sid!r} is not a row of the register of sources (docs/SOURCES.json)"
        if not str(s.get("page") or "").strip():
            return f"the source {sid!r} does not say which page or section was read"
        read_on = _date(s.get("read_on"))
        if not read_on:
            return f"the source {sid!r} does not say on what date it was read"
        if read_on > today:
            return f"the source {sid!r} is dated {read_on.isoformat()}, after today"
        if register[sid].get("status") == "replaced":
            return (f"the source {sid!r} is marked replaced in the register (by {register[sid].get('replaced_by')}), "
                    f"so the review was made against a superseded text")
    return None


def _date(value) -> Optional[_dt.date]:
    try:
        return _dt.date.fromisoformat(str(value)[:10])
    except (TypeError, ValueError):
        return None


def counts(record: Dict[str, Any], today: Optional[_dt.date] = None) -> Dict[str, Any]:
    """Whether ONE record counts for the tier it claims, and why not when it does not."""
    today = today or _dt.datetime.now(_dt.timezone.utc).date()
    tier = record.get("tier")
    if tier not in ORDER[1:]:
        return {"counts": False, "why_not": f"it claims {tier!r}, which is not a tier"}
    if not _date(record.get("date")):
        return {"counts": False, "why_not": "it carries no date"}
    if tier == CHECKED_BY_RULE:
        if not str(record.get("rule") or "").strip() or not str(record.get("test") or "").strip():
            return {"counts": False, "why_not": "it names no rule and no test that runs it"}
    elif tier == REVIEWED_BY_AGENT:
        if not str(record.get("checklist") or "").strip() or not (record.get("sources_read") or []):
            return {"counts": False, "why_not": "it names no checklist or no source it read"}
        _short = _clause2_missing(record, today)                 # W921 (P5.15 clause 2) - a whole record, or none
        if _short:
            return {"counts": False, "why_not": _short}
        #  W691 - CALIBRATION IS MEASURED, NEVER TICKED. This used to read a flag on the record, which was
        #  whatever the person recording it set. It is now read from the agent's own recorded run on the
        #  discipline's calibration set, re-scored from that run's flags. A flag left on an older record is
        #  ignored.
        if not str(record.get("agent") or "").strip():
            return {"counts": False, "why_not": "it does not name the agent that reviewed"}
        from agentic_core.api._review_calibration import calibration_of, review_held_to_run
        cal = calibration_of(str(record["agent"]), str(record.get("discipline") or "care"))
        if not cal.get("calibrated"):
            return {"counts": False, "uncalibrated_agent_review": True, "calibration": cal,
                    "why_not": ("the agent that reviewed is not calibrated on planted defects and clean answers: "
                                + str(cal.get("why_not")))}
        #  W1195c (FU-1821) - A CALIBRATED NAME IS NOT ENOUGH: the review is held to the run that calibrated its agent,
        #  made by that run's model and build and dated on or after it. One that is not is kept, labelled with its own
        #  reason, and raises nothing, as an uncalibrated agent's is
        _apart = review_held_to_run(record, cal)
        if _apart:
            return {"counts": False, "not_held_to_run": True, "not_held_because": _apart, "calibration": cal,
                    "why_not": "the review is not held to the run that calibrated its agent: " + _apart}
        return {"counts": True, "why_not": None, "calibration": cal}
    elif tier == SIGNED_BY_PERSON:
        if not str(record.get("name") or "").strip() or not str(record.get("credential_as_stated") or "").strip():
            return {"counts": False, "why_not": "it carries no name or no credential as the person stated it"}
        if not str(record.get("reviewed") or "").strip():
            return {"counts": False, "why_not": "it does not say what was reviewed"}
        lapses = _date(record.get("lapses_on"))
        if not lapses:
            return {"counts": False, "why_not": "it carries no date on which it lapses"}
        if lapses < today:
            return {"counts": False, "why_not": f"it lapsed on {lapses.isoformat()}"}
    return {"counts": True, "why_not": None}


def review_statement(tool: str, today: Optional[_dt.date] = None) -> Dict[str, Any]:
    """What an answer says about the review its tool has reached. One function, for every tool."""
    recs = _records()
    if recs is None:
        #  the store is there and unreadable: the tier is NOT KNOWN, which is not the same as unreviewed - and
        #  it is never read as reviewed
        return {"tier": UNREVIEWED, "label": LABEL[UNREVIEWED], "known": False,
                "basis": ("the record of reviews could not be read, so no review can be shown for this tool; "
                          "it is treated as unreviewed"),
                "records_counted": 0, "records_not_counted": 0}
    mine = [r for r in recs if str(r.get("tool") or "") == str(tool or "")]
    judged = [(r, counts(r, today)) for r in mine]
    good = [r for r, v in judged if v["counts"]]
    not_counted = [{"tier": r.get("tier"), "why_not": v["why_not"]} for r, v in judged if not v["counts"]]
    tier = max((r["tier"] for r in good), key=ORDER.index, default=UNREVIEWED)
    out: Dict[str, Any] = {
        "tier": tier, "label": LABEL[tier], "known": True,
        "records_counted": len(good), "records_not_counted": len(not_counted),
        "of_tiers": [LABEL[t] for t in ORDER[1:]],
    }
    #  W1195c (FU-1821) - each calibrated agent's review that the run calibrating it does not hold, with its own reason
    _apart = list(dict.fromkeys((str(_r.get("agent")), str(v.get("not_held_because"))) for _r, v in judged
                                if v.get("not_held_to_run")))
    if tier == UNREVIEWED:
        #  W1101 - a tool whose records do not count has a record: what is true of it is that none of them counts
        out["basis"] = (f"no review of this tool {'counts' if not_counted else 'is recorded'}: no rule check, no "
                        "review by a calibrated agent"
                        #  W1195c - one exists that its run does not hold, so the sentence says which there is none of
                        + (" that is held to the run that calibrated it" if _apart else "")
                        + " and no qualified person's signature. Treat what it returns as unreviewed"
                        + (f". {len(not_counted)} record(s) exist and do not count" if not_counted else ""))
    else:
        top = max((r for r in good if r["tier"] == tier), key=lambda r: str(r.get("date")))
        out["basis"] = (f"the highest tier a record supports: {LABEL[tier].lower()}, dated {str(top.get('date'))[:10]}"
                        + (f", by {top['name']} ({top['credential_as_stated']} - as stated; {NOT_VERIFIED})"
                           + f", until {str(top['lapses_on'])[:10]}" if tier == SIGNED_BY_PERSON else "")
                        #  W1195c (the RELEASE ruling of 2026-10-12, P5.15) - every answer at the second tier says
                        #  who reviewed it and who did not
                        + ("; it was reviewed by Workstation's specialist agent and not by a qualified person"
                           if tier == REVIEWED_BY_AGENT else ""))
    #  W1183 (P5.15 clause 3) - EACH AGENT THAT REVIEWED THIS TOOL, WITH ITS CALIBRATION, in the one statement the
    #  options panel reads too; and the two rates WITH their counts beside the review that set the tier: the rates of
    #  the agent whose record counts, never of whichever agent's record came last
    from agentic_core.api._review_calibration import calibration_statement
    _agents = sorted({(str(r.get("agent")), str(r.get("discipline") or "care")) for r in mine
                      if r.get("tier") == REVIEWED_BY_AGENT and str(r.get("agent") or "").strip()})
    stated = {a: calibration_statement(*a) for a in _agents}
    if stated:
        out["agent_calibrations"] = [stated[a] for a in _agents]
    if tier == REVIEWED_BY_AGENT:
        counted = (str(top.get("agent")), str(top.get("discipline") or "care"))
        st = stated.get(counted) or calibration_statement(*counted)
        cal = next((v.get("calibration") or {} for r, v in judged if r is top), {})
        if st.get("rates"):
            out["agent_rates"] = {"agent": st["agent"], "calibrated": st["calibrated"],
                                  "caught": cal.get("caught"), "planted_cases": cal.get("planted_cases"),
                                  "false_alarms": cal.get("false_alarms"), "clean_cases": cal.get("clean_cases"),
                                  "basis": cal.get("rates_basis"), "bar": cal.get("bar")}
        #  the rates travel IN the sentence every page and download already shows, not only beside it
        out["basis"] += (f"; the reviewing agent's calibration ({st['agent']}): {st['basis']}"
                         + (f" ({st['rates']['basis']})" if st.get("rates") else ""))
    #  W1759 (FU-1898) - WHETHER THE MODEL THAT REVIEWED IS THE MODEL THAT COMPOSED, said for each agent's review that
    #  records it (the administrator's Care run writes it from what the run held), in the sentence every answer of the
    #  tool already says. Counting is unchanged: clause 4 bars only an unaided same-model review, and the reviewer is
    #  aided by construction
    _same = [(str(r.get("agent")), str(r.get("date"))[:10], str(r.get("same_model_said")))
             for r in mine if r.get("tier") == REVIEWED_BY_AGENT and str(r.get("same_model_said") or "").strip()]
    if _same:
        out["same_model"] = [{"agent": a, "date": d, "said": s} for a, d, s in _same]
        #  M16 review 1 - the sentence every answer carries says each agent's latest such review, so the basis does not
        #  grow by a sentence with every run (`same_model` above keeps them all)
        _latest = {a: (a, d, s) for a, d, s in _same}
        out["basis"] += "; " + "; ".join(f"{a}'s latest review, of {d}: {s}" for a, d, s in _latest.values())
    if not_counted:
        out["not_counted"] = not_counted[:5]
        _uncal = sorted({str(_r.get("agent")) for _r, v in judged if v.get("uncalibrated_agent_review")})
        if _uncal:
            #  W1195c (FU-1821) - an agent whose run was held to another prompt, or to none recorded, is not
            #  calibrated for the reviewer as it is now, which is not the same as never calibrated
            _now = sorted({str(_r.get("agent")) for _r, v in judged if v.get("uncalibrated_agent_review")
                           and (v.get("calibration") or {}).get("reason") in ("shown_changed", "shown_not_recorded")})
            _never = [a for a in _uncal if a not in _now]
            out["uncalibrated_agent_review"] = (
                "an agent's review of this tool exists and does not raise its tier: " + "; ".join(
                    ([", ".join(_never) + (" has" if len(_never) == 1 else " have") + " not been calibrated"]
                     if _never else [])
                    + ([", ".join(_now) + (" is" if len(_now) == 1 else " are")
                        + " not calibrated for the reviewer as it is now"] if _now else [])))
            #  W1101 (P5.15 clause 3) - LABELLED where it is read: in the sentence every answer, saved text and
            #  options panel already says, as the reviewing agent's rates are
            out["basis"] += "; " + out["uncalibrated_agent_review"]
            #  W1183 - and each such agent's calibration as the options panel says it: why it is not calibrated, and
            #  its two rates with their counts once it has a run of its own. Keyed by agent AND discipline: an agent
            #  calibrated in one discipline whose record in another does not count is said for that one only
            _pairs = {(str(_r.get("agent")), str(_r.get("discipline") or "care")) for _r, v in judged
                      if v.get("uncalibrated_agent_review")}
            for a, d in _agents:
                if (a, d) in _pairs:
                    s = stated[(a, d)]
                    out["basis"] += (f"; {a}'s calibration: {s['basis']}"
                                     + (f" ({s['rates']['basis']})" if s.get("rates") else ""))
        #  W1195c (FU-1821) - A CALIBRATED AGENT'S REVIEW THAT ITS CALIBRATED RUN DOES NOT HOLD: made by another model or
        #  build, before that run, or under a run that names no build. Said with its own reason, and never as an
        #  uncalibrated agent's
        if _apart:
            out["review_not_held_to_run"] = (
                "an agent's review of this tool exists and does not raise its tier: "
                + "; ".join(f"{a}'s review is not held to the run that calibrated it ({why})" for a, why in _apart))
            out["basis"] += "; " + out["review_not_held_to_run"]
    #  W1817 (P5.15 clause 8) - a miss repeated on this tool asks a person's check, said with the tool's tier; a miss
    #  never changes the tier, and a store that cannot be read is said, never read as no check
    try:
        from agentic_core.api import _review_misses as _rm
        _checks = _rm.checks_asked(tool)
    except Exception as e:                    # noqa: BLE001
        out["persons_check_said"] = f"whether a person's check is asked for could not be read ({e.__class__.__name__})"
    else:
        if _checks:
            out["persons_check_asked"] = [c["said"] for c in _checks]
    return out
