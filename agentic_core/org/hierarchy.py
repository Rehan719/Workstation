"""G113 (P18.7, "The hierarchy seen and operated") - THE ORGANISATION TREE, EACH ROLE'S PAGE AND THE COVERAGE VIEW, READ.

Read only. Nothing here writes, files, activates, runs or decides: it composes what G107-G112 and G132 already keep.

  tree(scope, vsb)        Owner -> Chief -> Board -> AI CEO -> C-suite -> centres (with their units) -> BTO (with its
                          units), for Workstation (scope "platform": its own roster, people.platform_roster_seats) or for
                          an entity (its organisation design now, design.current; an entity made before the designer
                          reads the catalogue's defaults, said so). The IVVA agency is drawn BESIDE the Board, on a line
                          of its own to the Owner and the Board (reporting_line "independent_assurance"), never under the
                          AI CEO; nothing in this answer can direct it.
  role(scope, vsb, seat)  one role's page: its record (remit, authority, the human-reserved acts), its state, its holder
                          (an AI seat, or a person with only the one engagement word, G132 - never a name or an account
                          id), its duties (G110b), its runs and drafts (G110a), its outcomes and lessons (G112), and the
                          owner's acts with what each needs (the existing Change Control path; this module starts none).
  coverage()              G107's measured matrix, docs/ORGANISATION_COVERAGE.json, as generated (never recomputed here).

EACH SEAT'S STATE IS SAID HONESTLY: "active", "latent", "pooled" or "retired" is the state the design or the roster
holds; a seat held active or pooled that nothing engages in the code (the catalogue's measured `executes`, "charter
only") is SHOWN "charter only", never active.
"""
from __future__ import annotations

import json
import pathlib
from typing import Any, Dict, List, Optional

ROOT = pathlib.Path(__file__).resolve().parents[2]
COVERAGE_FILE = "docs/ORGANISATION_COVERAGE.json"
PLATFORM = "platform"
ACTIVE, LATENT, POOLED, RETIRED, CHARTER_ONLY = "active", "latent", "pooled", "retired", "charter only"
SHOWN_STATES = (ACTIVE, LATENT, POOLED, CHARTER_ONLY, RETIRED)
DEFAULT_STATE = {"A": ACTIVE, "L": LATENT, "P": POOLED}
#  the levels of the line of command, top to bottom; IVVA is never one of them
LEVELS = (("owner", "Owner"), ("chief", "Chief"), ("board", "Board"), ("ceo", "AI CEO"), ("csuite", "C-suite"),
          ("coe", "Centres of excellence"), ("bto", "Business Transformation Office"))
LEVEL_OF_TIER = {"ceo": "ceo", "csuite": "csuite", "coe": "coe", "coe_unit": "coe", "bto": "bto", "bto_unit": "bto"}
IVVA_TIERS = ("ivva", "ivva_seat")
IVVA_LINE = "independent_assurance"
IVVA_SAID = ("The independent assurance agency stands beside the Board, outside the AI CEO's line: it reports to the "
             "Owner and the Board, its sponsor is the Director of Governance & Compliance, and it is read here only. "
             "Nothing on this page directs, re-scopes or silences it.")
#  G136c (FU-3217 (b)) - the tree's IVVA node reads IVVA's runs now, read only: Workstation's from the agency's own
#  status read (G119, agentic_core/ivva/agency.py status(), served as GET /api/v1/ivva/status), an entity's from its own
#  IVVA (G130, entity_ivva.entity_runs). Nothing here starts, re-scopes, silences or directs a run.
IVVA_RUNS_SAID = ("IVVA's runs, findings and readiness reports are shown on the tree's IVVA node as IVVA's own status read "
                  "holds them (G119, GET /api/v1/ivva/status; an entity's own IVVA, G130, for an entity): read only, and "
                  "nothing on this page directs a run.")
IVVA_RUNS_KEYS = ("read_from", "switch_on", "runs", "open_requests", "rows_filed", "readiness_reports", "read_only",
                  "directs", "said")
OWNER_SAID = {PLATFORM: "the Owner, a person", "entity": "the entity's owner, a person"}
CHARTER_ONLY_SAID = ("held {state}, but nothing in the code engages this seat (the catalogue's measured 'charter only'), "
                     "so it is shown charter only")
NO_DESIGN_SAID = ("this entity was made before the organisation designer (G109): the catalogue's default states are "
                  "shown, as its cascade reads them")
NOT_IN_SET_SAID = "not in this entity's proportionate IVVA seat-set"
ACT_SAID = ("This page only starts an act: it files a Change Control request, and a person decides it there. A role "
            "becomes active only by its owner's act with that approved record; a machine, a loop principal or a "
            "service identity is refused, and an approval no person made activates nothing.")
#  G136c (FU-3217 (a)) - the Owner applies the ratified record from the role's page, a person at their own session
APPLY_PLATFORM_SAID = ("Once the record is approved by a person and ratified by the Board on the Owner's direction, the "
                       "Owner applies it here, typing the seat's id back (POST /api/v1/org/platform/roster/{seat_id}); "
                       "a machine, a service identity or an issued key is refused, and the record applies once.")


class NotFound(Exception):
    """A seat that is not in this scope's tree."""


def _shown(state: Optional[str], how: str) -> str:
    if state in (ACTIVE, POOLED) and how == CHARTER_ONLY:
        return CHARTER_ONLY
    return state or LATENT


def _level(seat: Dict[str, Any]) -> Optional[str]:
    if seat["tier"] in IVVA_TIERS:
        return None
    if seat["tier"] == "board":
        return "chief" if seat["seat_id"] == "chief" else "board"
    return LEVEL_OF_TIER.get(seat["tier"])


def _states(scope: str, vsb: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """(state by seat, the seats left out with why, designed, basis) for this scope now."""
    from agentic_core.api import people, swarm
    if scope == PLATFORM:
        st = {}
        for r in people.platform_roster_seats():
            st[r["seat_id"]] = RETIRED if r["state"] == RETIRED else DEFAULT_STATE.get(r["state"], LATENT)
        return {"state": st, "left_out": {}, "designed": None,
                "basis": "Workstation's own roster now (the one catalogue with its recorded roster changes, G107)"}
    from agentic_core.org import design
    rec = design.current(vsb) if isinstance(vsb, dict) else None
    if rec is None:
        return {"state": {s["seat_id"]: DEFAULT_STATE.get(s.get("default_state"), LATENT) for s in swarm.catalogue()},
                "left_out": {}, "designed": False, "basis": NO_DESIGN_SAID}
    st = {r["seat_id"]: r["state"] for r in rec.get("roles") or [] if isinstance(r, dict)}
    out = {x["seat_id"]: NOT_IN_SET_SAID for x in rec.get("not_in_set") or [] if isinstance(x, dict)}
    return {"state": st, "left_out": out, "designed": True,
            "basis": "the entity's organisation design now (G109): its birth design with its owner's acts applied"}


def _node(seat: Dict[str, Any], state: Optional[str]) -> Dict[str, Any]:
    how = (seat.get("executes") or {}).get("how") or CHARTER_ONLY
    shown = _shown(state, how)
    n = {"seat_id": seat["seat_id"], "title": seat["title"], "tier": seat["tier"], "parent": seat.get("parent"),
         "reporting_line": seat.get("reporting_line"), "state": state, "shown": shown, "runs": how}
    if shown == CHARTER_ONLY:
        n["shown_because"] = CHARTER_ONLY_SAID.format(state=state)
    return n


def tree(scope: str, vsb: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """The organisation tree of Workstation (scope "platform") or of an entity, by level, with IVVA beside the Board."""
    from agentic_core.api import swarm
    seats = swarm.catalogue()
    now = _states(scope, vsb)
    levels: List[Dict[str, Any]] = [{"level": k, "label": label, "nodes": []} for k, label in LEVELS]
    by_level = {lv["level"]: lv for lv in levels}
    by_level["owner"]["nodes"].append({"seat_id": None, "title": "Owner", "tier": "owner", "parent": None,
                                       "said": OWNER_SAID[PLATFORM if scope == PLATFORM else "entity"],
                                       "state": None, "shown": "a person", "runs": "a person; no AI seat"})
    ivva: List[Dict[str, Any]] = []
    counts = {s: 0 for s in SHOWN_STATES}
    left_out = []
    for s in seats:
        sid = s["seat_id"]
        if sid in now["left_out"]:
            left_out.append({"seat_id": sid, "title": s["title"], "why": now["left_out"][sid]})
            continue
        if sid not in now["state"]:
            continue
        node = _node(s, now["state"][sid])
        counts[node["shown"]] = counts.get(node["shown"], 0) + 1
        lv = _level(s)
        if lv is None:
            ivva.append(node)
        else:
            by_level[lv]["nodes"].append(node)
    agency = next((n for n in ivva if n["tier"] == "ivva"), None)
    return {
        "scope": scope if scope == PLATFORM else (vsb or {}).get("vsb_id"),
        "designed": now["designed"], "basis": now["basis"], "levels": levels,
        "beside_the_board": {"agency": agency, "seats": [n for n in ivva if n["tier"] == "ivva_seat"],
                             "line": IVVA_LINE, "reports_to": ["owner", "board"], "sponsor": "dir_governance",
                             "read_only": True, "directs": False, "said": IVVA_SAID, "runs": IVVA_RUNS_SAID,
                             "ivva_runs": ivva_runs(scope, vsb)},
        "left_out": left_out, "counts": counts, "states": list(SHOWN_STATES),
        "applies_nothing": "this tree reads; it changes no role",
    }


def ivva_runs(scope: str, vsb: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """G136c (FU-3217 (b)) - IVVA's runs for the tree's IVVA node, read only: Workstation's from the agency's status read
    (G119), an entity's from its own IVVA (G130). A read that fails is said, never guessed; no act is offered."""
    base = {"read_only": True, "directs": False, "said": IVVA_RUNS_SAID}
    try:
        if scope == PLATFORM:
            from agentic_core.ivva import agency
            st = agency.status()
            runs = [{"check": k, "state": (v or {}).get("state"), "finished_at": (v or {}).get("finished_at"),
                     "said": (v or {}).get("said")} for k, v in sorted((st.get("last_runs_by_check") or {}).items())]
            from agentic_core.ivva import readiness
            try:
                rep = readiness.report()
                reports = [{"read_from": "GET /api/v1/ivva/readiness (G122)", "counts": rep.get("counts"),
                            "information_only": True, "acts": []}]
            except readiness.NotRead as e:
                reports = [{"read_from": "GET /api/v1/ivva/readiness (G122)", "said": str(e)}]
            return {"read_from": "GET /api/v1/ivva/status (G119)", "switch_on": bool((st.get("switch") or {}).get("on")),
                    "runs": runs, "open_requests": len(st.get("open_requests") or []),
                    "rows_filed": list(st.get("rows_filed") or []),
                    "readiness_reports": list(st.get("readiness_reports") or []) + reports, **base}
        from agentic_core.ivva import entity_ivva
        vid = str((vsb or {}).get("vsb_id") or "")
        runs = [{"check": r.get("check"), "state": r.get("state"), "finished_at": r.get("finished_at"),
                 "said": r.get("said")} for r in entity_ivva.entity_runs(vid)][-20:]
        return {"read_from": "this entity's own IVVA (G130)", "switch_on": bool(entity_ivva.switch_state(vid).get("on")),
                "runs": runs, "open_requests": sum(1 for r in entity_ivva.entity_runs(vid, entity_ivva.REQUEST_KIND)
                                                   if r.get("state") == "prepared"),
                "rows_filed": [], "readiness_reports": [], **base}
    except Exception as e:                              # noqa: BLE001 - said, never guessed
        return {"read_from": None, "switch_on": None, "runs": [], "open_requests": 0, "rows_filed": [],
                "readiness_reports": [], **base,
                "said": f"IVVA's runs could not be read ({type(e).__name__}), so none is shown. " + IVVA_RUNS_SAID}


# ── one role's page ─────────────────────────────────────────────────────────────────────────────────────────────────

def _holder(scope: str, vsb: Optional[Dict[str, Any]], seat: Dict[str, Any], state: Optional[str]) -> Dict[str, Any]:
    """Who holds the seat: an AI seat, or a person with only their one engagement word (G132). Never a name, a label
    or an account id."""
    from agentic_core.api import people
    sid = seat["seat_id"]
    if seat["tier"] in IVVA_TIERS:
        return {"kind": "ai", "said": "an AI seat of the assurance agency; a person may fill it, and none approves"}
    if scope == PLATFORM:
        row = next((r for r in people.platform_roster_seats() if r["seat_id"] == sid), None)
        h = (row or {}).get("holder") or sid
        return {"kind": "ai", "said": ("an AI seat" if h == sid else
                                       f"an AI seat: the AI that holds {h} holds this seat too (one AI, several seats)")}
    vid = str((vsb or {}).get("vsb_id") or "")
    fills = people._read(people._seats_path()).get(vid) or {}
    f = fills.get(sid)
    if people.state_of(f) in (people.APPOINTED, people.SUSPENDED) and isinstance(f, dict) and f.get("kind") == "person":
        word = people._engagement_of(f)
        return {"kind": "person", "engagement": word or "not stated", "state": people.state_of(f),
                "said": f"a person ({word or 'engagement not stated'})"}
    if state == POOLED:
        return {"kind": "ai", "said": "a pooled AI seat: one AI seat covers this role with others, on request"}
    if state == LATENT:
        return {"kind": "none", "said": "no one: a latent role holds no seat and runs nothing"}
    return {"kind": "ai", "said": "an AI seat (a platform resource); a person may fill it"}


def _runs(vid: str, sid: str) -> List[Dict[str, Any]]:
    """The seat's assignments with their runs, drafts and outcomes, projected without any person's words of identity."""
    from agentic_core.org import assignments as A
    from agentic_core.org import learning
    out = []
    for a in A.read_all(vid):
        if a.get("responsible_seat") != sid:
            continue
        o = a.get("output") if isinstance(a.get("output"), dict) else None
        run = A._run_status(a) if isinstance(a.get("run"), dict) else None
        out.append({
            "assignment_id": a.get("assignment_id"), "objective": a.get("objective"), "state": a.get("state"),
            "from_duty": bool(a.get("from_duty")), "run": ({"said": run.get("said"), "job_state": run.get("job_state")}
                                                           if isinstance(run, dict) else None),
            "draft": ({"draft": bool(o.get("draft")), "label": A.AI_DRAFT_LABEL if o.get("draft")
                       else "handed in by the person responsible", "at": o.get("at")} if o else None),
            "checks": [{"met": c.get("met"), "at": c.get("at")} for c in a.get("checks") or [] if isinstance(c, dict)],
            "outcomes": [{"kind": x.get("kind"), "evidence_class": x.get("evidence_class"), "at": x.get("at"),
                          "independent": (x.get("independent") or {}).get("said")}
                         for x in (learning.of_assignment(vid, a["assignment_id"]) if run else [])],
        })
    return out


def _duties(scope: str, vsb: Optional[Dict[str, Any]], seat: Dict[str, Any]) -> Dict[str, Any]:
    from agentic_core.org import comms, platform_org, role_duties
    #  G145 (FU-3255) - Workstation's own duties are read as an entity's are (G135 files them), never "files none"
    rec = platform_org.record() if scope == PLATFORM else (vsb or {})
    vid = str(rec.get("vsb_id") or "")
    try:
        here = platform_org.switch_here() if scope == PLATFORM else comms.Here(vid)
        rows = [r for r in role_duties.due(rec, here) if r.get("seat_id") == seat["seat_id"]]
    except Exception as e:                              # noqa: BLE001 - said, never guessed
        return {"rows": [], "basis": f"the duties could not be read ({type(e).__name__})"}
    return {"rows": [{k: r.get(k) for k in ("duty_key", "duty", "every", "period", "output", "acceptance", "state",
                                            "why", "assignment_id")} for r in rows],
            "basis": "each recurring duty read for this organisation now: due, filed, waiting (with why) or not active (G110b)"}


def role(scope: str, vsb: Optional[Dict[str, Any]], seat_id: str) -> Dict[str, Any]:
    """One role's page. Raises NotFound for a seat not in this scope's tree."""
    from agentic_core.api import swarm
    seat = next((s for s in swarm.catalogue() if s["seat_id"] == seat_id), None)
    if seat is None:
        raise NotFound(seat_id)
    now = _states(scope, vsb)
    if seat_id in now["left_out"] or seat_id not in now["state"]:
        raise NotFound(seat_id)
    node = _node(seat, now["state"][seat_id])
    is_ivva = seat["tier"] in IVVA_TIERS
    vid = PLATFORM if scope == PLATFORM else str((vsb or {}).get("vsb_id") or "")
    from agentic_core.org import knowledge, learning, role_terms
    runs = _runs(vid, seat_id)
    outcomes = [{"kind": o.get("kind"), "assignment_id": o.get("assignment_id"),
                 "evidence_class": o.get("evidence_class"), "at": o.get("at"),
                 "independent": (o.get("independent") or {}).get("said")}
                for o in learning.outcomes(vid) if o.get("seat_id") == seat_id]
    lessons = knowledge.lessons_for(vid, seat_id)
    runs_basis = ("this seat's assignments in this organisation, with each run's honest status and its draft (G110a); "
                  "a draft is a draft until the named person checks it")
    card = learning.scorecard(vid)
    terms = role_terms.now(vid)
    acts = [] if is_ivva or seat["tier"] == "board" else _acts(scope, seat_id, node["state"])
    return {
        "scope": PLATFORM if scope == PLATFORM else vid, "seat_id": seat_id, "title": seat["title"],
        "tier": seat["tier"], "node": node, "state_basis": now["basis"],
        "record": {k: seat.get(k) for k in ("remit", "inputs", "outputs", "authority", "parent", "reporting_line",
                                            "sponsor", "delivers_through", "segregated_from", "plays", "activation",
                                            "fill", "oversees")},
        "human_reserved": list(swarm.HUMAN_RESERVED), "holder": _holder(scope, vsb, seat, node["state"]),
        "duties": _duties(scope, vsb, seat),
        "runs": runs, "runs_basis": runs_basis if not is_ivva else IVVA_RUNS_SAID,
        "outcomes": outcomes, "lessons": lessons,
        #  G145 (FU-3175 (a), (d)) - the role's work counted, and its terms as its owner decided them (none: the
        #  catalogue's)
        "scorecard": {"row": next((r for r in card["seats"] if r["seat_id"] == seat_id), None), "said": card["said"]},
        "terms": {"mandate": terms["mandate"].get(seat_id),
                  "cadence": {k: v for k, v in terms["cadence"].items() if k.startswith(f"{seat_id}#")}},
        "lessons_basis": ("a returned draft's reason kept as material for this seat's next run, never instructions "
                          "(G112); this entity's own store only"),
        "acts": acts, "acts_said": ACT_SAID if acts else ("No act is offered here: " + (
            "IVVA is read only; nothing on this page directs it" if is_ivva else
            "the Board is the entity's own record, composed at birth" if scope != PLATFORM else
            "the Board's seats change only through Change Control at the Board's tier")),
        "read_only": is_ivva,
    }


def _acts(scope: str, seat_id: str, state: Optional[str]) -> List[Dict[str, Any]]:
    """The owner's acts on this role, each with the Change Control record it needs. This module starts none."""
    if scope == PLATFORM:
        #  G145 (FU-3217 (d), FU-3256) - the three states as an entity's role has, beside retire and restore
        ops = ["restore"] if state == RETIRED else [x for x in (ACTIVE, POOLED, LATENT) if x != state] + ["retire"]
        return [{"act": op, "change_type": "platform_roster", "tier": "HIGH",
                 "names": f"platform_roster:{seat_id}:{op}",
                 "needs": "a person's approval, then the Board's ratification on the Owner's direction",
                 "applied_by": APPLY_PLATFORM_SAID, **({"held_with": True} if op == POOLED else {})} for op in ops]
    out = []
    for to in (ACTIVE, POOLED, LATENT):
        if to == state:
            continue
        out.append({"act": to, "change_type": "vsb_evolution", "tier": "MEDIUM",
                    "names": f"organisation_design:{seat_id}:{to}",
                    "needs": ("the entity's approved Change Control record, decided by a person" if to == ACTIVE else
                              "the owner's reason (G109); a record is filed for it too, so the change is on file"),
                    "applied_by": "POST /api/v1/org/{vsb_id}/design/roles/{seat_id} by the entity's owner"})
    return out


# ── the coverage view ───────────────────────────────────────────────────────────────────────────────────────────────

def coverage(root: pathlib.Path = ROOT) -> Dict[str, Any]:
    """G107's measured matrix as it was generated, with the filters the page offers (tier, state, code)."""
    doc = json.loads((root / COVERAGE_FILE).read_text(encoding="utf-8"))
    rows = []
    for f in doc.get("functions") or []:
        if isinstance(f, dict):
            tiers = sorted({str(o.get("tier")) for o in f.get("owners") or [] if isinstance(o, dict) and o.get("tier")})
            rows.append({**f, "state": DEFAULT_STATE.get(f.get("default_state"), "not stated"), "tiers": tiers})
    return {"about": doc.get("about"), "codes": doc.get("codes"), "states": doc.get("states"),
            "summary": doc.get("summary"), "functions": rows, "total": len(rows),
            "filters": {"tier": sorted({t for f in rows for t in f["tiers"]}),
                        "state": sorted({f["state"] for f in rows}),
                        "now": sorted({str(f.get("now")) for f in rows})},
            "source": COVERAGE_FILE + " (scripts/organisation_coverage.py renders it; never typed here)"}
