"""BUSINESS DEVELOPMENT RECORDS AND MEASURES (G108b, P18.2 part 2; rows FU-3184..FU-3188, placeholders).

Built on G108a's opportunities (agentic_core/org/bd.py): an opportunity IS a commission carrying a `bd` block. No second
CRM, no second pipeline and no new store: what this module adds is kept in the one commission store
(agentic_core/api/commissions.py), under its lock and its whole-file writer.

THE RECORDS (FU-3184), per opportunity, in its `bd` block's `records`, each entered by a PERSON (a machine 403):
    party        a made-up party only until the Owner rules on FU-2922 (customer, partner, supplier or other);
    interaction  a DRAFT of a meeting, call, message or visit a person may hold with a recorded party: sent false,
                 contacts 0; nothing here contacts anyone;
    evidence     what is known, with its SOURCE and its DATE (YYYY-MM-DD, not in the future);
    benchmark    a competitor's figure entered by a person, with its source and date (FU-3187): never fetched, nothing
                 outward; a person types what a source says.
THE DECISION is read, never stored apart: the person's typed-back authorisation standing on the path now
(bd.authorisation), with its reason; or withdrawn by a person; or "not decided".

THE MEASURES (FU-3185): the fifteen the mandate lists, computed ONLY from facts recorded here, each figure LABELLED one
of LABELS - actual (counted from the scope's own records), simulated (computed over made-up parties: every party is
made-up until FU-2922), assumed or forecast (a person's own typed figure, FU-3186) - or said "not measured" with no
figure where no fact is recorded. Nothing is invented: no money moves here (no revenue, cost, renewal or country is
recorded), so the money measures are not measured. No valuation, no investor figure, no pound figure of a model's.

THE PLANNING DOCUMENT (FU-3186; FU-3037's recommendation): THE PLATFORM GENERATES NO FORECAST FIGURE. A person may type
their own assumed (or forecast) figures into their own planning document; it is shown only to them, as "your
assumption", never in a listing, never on a public page, never exported to another person and never read by anything
the platform composes. Kept in the commission store under its own key ("bd_plans"), by the person's account id; erased
with them (commissions.erase_hook).

Deterministic: no model is called. Nothing decides, sends, pays or publishes.
"""
from __future__ import annotations

import datetime as _dt
import math
import re
import secrets
import time
from typing import Any, Dict, List, Optional

LABELS = ("actual", "forecast", "assumed", "simulated")
NOT_MEASURED = "not measured"
YOURS = "your assumption"
PLANS_KEY = "bd_plans"
RECORD_KINDS = ("party", "interaction", "evidence", "benchmark")
PARTY_KINDS = ("customer", "partner", "supplier", "other")
CHANNELS = ("meeting", "call", "message", "visit")
UNITS = ("count", "percent", "months", "amount")
RECORDS_MOST = 200
PLAN_MOST = 60
LOCAL = "the one person (sign-in off)"
_DAY = re.compile(r"\d{4}-\d{2}-\d{2}")

#  (measure id, title, how it is measured from the records, or None: no recorded fact can measure it here)
MEASURES: tuple = (
    ("qualified_opportunities", "Qualified opportunities", "count"),
    ("conversion", "Conversion", "percent"),
    ("acquisition_cost", "Acquisition cost", None),
    ("lifetime_value", "Lifetime value", None),
    ("retention", "Retention", None),
    ("churn", "Churn", None),
    ("revenue_per_customer", "Revenue per customer", None),
    ("recurring_revenue", "Recurring revenue", None),
    ("gross_margin", "Gross margin", None),
    ("payback", "Payback", None),
    ("pipeline_quality", "Pipeline quality", "percent"),
    ("adoption", "Adoption", "count"),
    ("outcomes", "Outcomes", "count"),
    ("partner_contribution", "Partner contribution", "percent"),
    ("international_performance", "International performance", None),
)
MEASURE_IDS = tuple(m[0] for m in MEASURES)
NO_FACT = ("not measured: no recorded fact measures it here - no money moves (no revenue, cost, renewal or country is "
           "recorded), and no figure is invented")
NO_FORECAST = ("the platform generates no forecast figure: a forecast or an assumption is a person's own, typed into "
               "their own planning document, shown only to them as \"your assumption\"")
PERSON_ONLY = "Only a person records business development records or planning figures. Nothing was written."
MADE_UP = ("A party is made-up only until the Owner rules on FU-2922: say made_up: true. Nothing was written.")
NEED_SOURCE = ("Evidence and a benchmark carry their source and their date (YYYY-MM-DD, not in the future). Nothing was "
               "written.")


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def _bd():
    from agentic_core.org import bd
    return bd


def _refuse(status: int, word: str, said: str):
    return _bd().Refused(status, word, said)


def _text(v: Any, need: bool = True) -> Optional[str]:
    return _bd()._text(v, need)


def _dated(v: Any) -> str:
    t = str(v or "").strip()
    if not _DAY.fullmatch(t):
        raise _refuse(422, "SOURCE_AND_DATE", NEED_SOURCE)
    try:
        day = _dt.date.fromisoformat(t)
    except ValueError:
        raise _refuse(422, "SOURCE_AND_DATE", NEED_SOURCE)
    if day > _dt.datetime.now(_dt.timezone.utc).date():
        raise _refuse(422, "SOURCE_AND_DATE", NEED_SOURCE)
    return t


def _figure(v: Any) -> float:
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(float(v)) or abs(float(v)) > 1e12:
        raise _refuse(422, "FIGURE", "A figure is a finite number. Nothing was written.")
    return float(v)


def _unit(v: Any) -> str:
    if v not in UNITS:
        raise _refuse(422, "UNIT", f"The unit is one of {', '.join(UNITS)}. Nothing was written.")
    return str(v)


def _key(user: Any) -> str:
    from agentic_core.auth.owner_ids import account_id_of
    return (account_id_of(user) if isinstance(user, dict) else None) or LOCAL


# ── the records (FU-3184, FU-3187) ──────────────────────────────────────────────────────────────────────────────────
def _record(kind: Any, body: Dict[str, Any], c: Dict[str, Any]) -> Dict[str, Any]:
    if kind not in RECORD_KINDS:
        raise _refuse(422, "KIND", f"A record is one of {', '.join(RECORD_KINDS)}. Nothing was written.")
    b = dict(body or {})
    if kind == "party":
        if b.get("made_up") is not True:
            raise _refuse(422, "REAL_PARTY", MADE_UP)
        if b.get("party") not in PARTY_KINDS:
            raise _refuse(422, "PARTY_KIND", f"A party is one of {', '.join(PARTY_KINDS)}. Nothing was written.")
        return {"name": _text(b.get("name")), "party": b["party"], "made_up": True}
    if kind == "interaction":
        recs = {r.get("id"): r for r in (c.get("bd") or {}).get("records") or [] if isinstance(r, dict)}
        p = recs.get(b.get("with"))
        if not p or p.get("kind") != "party":
            raise _refuse(422, "PARTY", "An interaction names a party recorded on this opportunity. Nothing was "
                                        "written.")
        if b.get("channel") not in CHANNELS:
            raise _refuse(422, "CHANNEL", f"An interaction is one of {', '.join(CHANNELS)}. Nothing was written.")
        bd = _bd()
        return {"with": p["id"], "channel": b["channel"], "text": _text(b.get("text")), "label": bd.DRAFT,
                "said": bd.DRAFT_SAID, "sent": False, "contacts": 0}
    if kind == "evidence":
        return {"text": _text(b.get("text")), "source": _need_source(b.get("source")), "dated": _dated(b.get("dated")),
                "basis": "entered by a person"}
    if b.get("measure") not in MEASURE_IDS:
        #  G108b review 1 - a benchmark is a competitor's figure for one of the fifteen measures: a free-text measure let
        #  a valuation (or an investor's figure) be typed in, labelled actual and shown (the Owner's ruling, 22 Nov)
        raise _refuse(422, "MEASURE", "A benchmark is for one of the fifteen measures; no valuation or investor "
                                      "figure is kept. Nothing was written.")
    return {"competitor": _text(b.get("competitor")), "measure": b["measure"],
            "figure": _figure(b.get("figure")), "unit": _unit(b.get("unit")), "source": _need_source(b.get("source")),
            "dated": _dated(b.get("dated")), "label": "actual",
            "basis": ("as its source reports it on its date, typed by a person; never fetched or checked here, and "
                      "nothing outward")}


def _need_source(v: Any) -> str:
    t = " ".join(str(v or "").split())
    if not t:
        raise _refuse(422, "SOURCE_AND_DATE", NEED_SOURCE)
    return _text(t)


def add_record(scope: str, cid: str, kind: Any, body: Dict[str, Any], user: Any) -> Dict[str, Any]:
    """A person records a party, an interaction (a draft), evidence or a benchmark on the scope's opportunity."""
    from agentic_core.api import commissions as cm
    from agentic_core.config import store_lock
    bd = _bd()
    if bd._is_machine(user):
        raise _refuse(403, "PERSON_ONLY", PERSON_ONLY)
    with store_lock(cm._store()):
        d = cm.read_all()
        c = d["commissions"].get(str(cid))
        if not isinstance(c, dict) or c.get("scope") != scope or not isinstance(c.get("bd"), dict):
            raise _refuse(404, "NOT_FOUND", cm.NOT_FOUND)
        if c["bd"].get("step") == bd.WITHDRAWN:
            raise _refuse(409, "WITHDRAWN", "The opportunity was withdrawn; it is kept, and takes no more records. "
                                            "Nothing was written.")
        recs = c["bd"].setdefault("records", [])
        if len(recs) >= RECORDS_MOST:
            raise _refuse(409, "FULL", f"An opportunity keeps at most {RECORDS_MOST} records. Nothing was written.")
        from agentic_core.auth.owner_ids import account_id_of
        rec = {"id": "r-" + secrets.token_hex(5), "kind": kind, **_record(kind, body, c), "at": _now(),
               "by": bd._who(scope), "person": True,
               "principal_id": account_id_of(user) if isinstance(user, dict) else None}
        recs.append(rec)
        cm._write(d)
    return rec


def decision(c: Dict[str, Any]) -> Dict[str, Any]:
    """The decision at the owner's authorisation, read from the path now (never a stored field)."""
    bd = _bd()
    a = bd.authorisation(c)
    if a:
        return {"state": "authorised by a person", "at": a.get("at"), "reason": a.get("evidence"),
                "typed_back": True, "binds": a.get("binds")}
    if (c.get("bd") or {}).get("step") == bd.WITHDRAWN:
        return {"state": "withdrawn by a person"}
    return {"state": "not decided: no person's authorisation stands on the path now"}


def records_of(c: Dict[str, Any]) -> Dict[str, Any]:
    recs = [r for r in (c.get("bd") or {}).get("records") or [] if isinstance(r, dict)]

    def of(k: str) -> List[Dict[str, Any]]:
        return [r for r in recs if r.get("kind") == k]
    return {"parties": of("party"), "interactions": of("interaction"), "evidence": of("evidence"),
            "benchmarks": of("benchmark"), "decision": decision(c)}


# ── the measures (FU-3185) ──────────────────────────────────────────────────────────────────────────────────────────
def _opps(scope: str) -> List[Dict[str, Any]]:
    from agentic_core.api import commissions as cm
    return [c for c in cm.read_all()["commissions"].values()
            if isinstance(c, dict) and c.get("scope") == scope and isinstance(c.get("bd"), dict)]


def _reached(c: Dict[str, Any], step: str) -> bool:
    """The opportunity's path went forward to this step (read from its history, never the step field alone)."""
    return any(isinstance(h, dict) and h.get("to") == step and h.get("kind") in ("forward", "open")
               for h in (c.get("bd") or {}).get("history") or [])


def _parties(c: Dict[str, Any]) -> List[Dict[str, Any]]:
    out = [r for r in (c.get("bd") or {}).get("records") or [] if isinstance(r, dict) and r.get("kind") == "party"]
    for h in (c.get("bd") or {}).get("history") or []:
        out += [dict(p, party=p.get("party", "customer")) for p in (h or {}).get("parties") or [] if isinstance(p, dict)]
    return out


def _pct(n: int, of: int) -> float:
    return round(100.0 * n / of, 1)


def _measure(mid: str, title: str, unit: Optional[str], opps: List[Dict[str, Any]]) -> Dict[str, Any]:
    row: Dict[str, Any] = {"measure": mid, "title": title}
    bd = _bd()
    n = len(opps)
    if unit is None:
        return {**row, "label": NOT_MEASURED, "figure": None, "basis": NO_FACT}
    if not n:
        return {**row, "label": NOT_MEASURED, "figure": None,
                "basis": "not measured: no opportunity is recorded in this scope yet"}
    if mid == "qualified_opportunities":
        k = sum(1 for c in opps if _reached(c, "value_proposition"))
        return {**row, "label": "actual", "figure": k, "unit": unit, "facts": n,
                "basis": "counted: the scope's opportunities whose path went past problem and demand validation"}
    if mid == "conversion":
        k = sum(1 for c in opps if _reached(c, "acquisition") and bd.authorisation(c) is not None)
        return {**row, "label": "actual", "figure": _pct(k, n), "unit": unit, "facts": n,
                "basis": "counted: of the scope's opportunities, the share a person authorised that reached "
                         "acquisition (drafts only; nothing was sent)"}
    if mid == "pipeline_quality":
        k = sum(1 for c in opps if any(r.get("kind") == "evidence" for r in (c.get("bd") or {}).get("records") or []
                                       if isinstance(r, dict)))
        return {**row, "label": "actual", "figure": _pct(k, n), "unit": unit, "facts": n,
                "basis": "counted: the share of the scope's opportunities holding evidence with its source and date"}
    if mid == "outcomes":
        k = sum(1 for c in opps if _reached(c, "feedback"))
        return {**row, "label": "actual", "figure": k, "unit": unit, "facts": n,
                "basis": "counted: the scope's opportunities whose path reached feedback"}
    parties = [(c, p) for c in opps for p in _parties(c)]
    if not parties:
        return {**row, "label": NOT_MEASURED, "figure": None,
                "basis": "not measured: no party is recorded on the scope's opportunities"}
    if mid == "adoption":
        k = sum(1 for c, p in parties if _reached(c, "onboarding_delivery") and p.get("party") == "customer")
        return {**row, "label": "simulated", "figure": k, "unit": unit, "facts": len(parties),
                "basis": "counted over made-up parties (FU-2922): customer parties on opportunities that reached "
                         "onboarding and delivery; a simulation, not a measurement of anyone"}
    with_partner = sum(1 for c in opps if any(p.get("party") == "partner" for p in _parties(c)))
    if not with_partner:
        return {**row, "label": NOT_MEASURED, "figure": None,
                "basis": "not measured: no partner party is recorded on the scope's opportunities"}
    return {**row, "label": "simulated", "figure": _pct(with_partner, n), "unit": unit, "facts": n,
            "basis": "counted over made-up parties (FU-2922): the share of opportunities naming a partner; a "
                     "simulation, not a measurement of anyone"}


def unlabelled(x: Any, path: str = "$") -> List[str]:
    """Every figure in what is shown that carries no label of LABELS (an empty list when each is labelled)."""
    found: List[str] = []
    if isinstance(x, dict):
        if "figure" in x and x["figure"] is not None and x.get("label") not in LABELS:
            found.append(path)
        for k, v in x.items():
            found += unlabelled(v, f"{path}.{k}")
    elif isinstance(x, list):
        for i, v in enumerate(x):
            found += unlabelled(v, f"{path}[{i}]")
    return found


def measures(scope: str, user: Any) -> Dict[str, Any]:
    """The fifteen measures over the scope's recorded facts, its benchmarks, and the caller's OWN planning document."""
    opps = _opps(scope)
    rows = [_measure(mid, title, unit, opps) for mid, title, unit in MEASURES]
    marks = [dict(r, opportunity=c.get("id")) for c in opps for r in (c.get("bd") or {}).get("records") or []
             if isinstance(r, dict) and r.get("kind") == "benchmark"]
    out = {"scope": scope, "measures": rows, "benchmarks": marks, "labels": list(LABELS), "not_measured": NO_FACT,
           "forecasts": NO_FORECAST, "your_plan": plan_of(scope, user),
           "no_money": "no money moves and no valuation is made: no figure here values the business or asks for funding",
           "served_by": _bd().SERVED_BY}
    bad = unlabelled(out)
    if bad:                                              # never shown: a figure must say what it is
        raise _refuse(500, "UNLABELLED", f"A figure carries no label ({bad[0]}). Nothing was shown.")
    return out


# ── the planning document (FU-3186): a person's own, shown only to them ─────────────────────────────────────────────
def plan_of(scope: str, user: Any) -> Dict[str, Any]:
    from agentic_core.api import commissions as cm
    doc = ((cm.read_all().get(PLANS_KEY) or {}).get(scope) or {}).get(_key(user)) or {}
    rows = [dict(r, said=YOURS) for r in doc.get("figures") or [] if isinstance(r, dict)]
    return {"figures": rows, "said": YOURS, "public": False, "exported": False,
            "seen_by": "you only: never in a listing, a public page, an export to others or anything composed"}


def add_plan_figure(scope: str, body: Dict[str, Any], user: Any) -> Dict[str, Any]:
    """A person types their own assumed (or forecast) figure into their own planning document."""
    from agentic_core.api import commissions as cm
    from agentic_core.config import store_lock
    if _bd()._is_machine(user):
        raise _refuse(403, "PERSON_ONLY", PERSON_ONLY)
    b = dict(body or {})
    if b.get("measure") not in MEASURE_IDS:
        raise _refuse(422, "MEASURE", "The figure is for one of the fifteen measures. Nothing was written.")
    if b.get("label") not in ("assumed", "forecast"):
        raise _refuse(422, "LABEL", "A figure a person types is assumed or forecast: their own. Nothing was written.")
    row = {"id": "p-" + secrets.token_hex(5), "measure": b["measure"], "figure": _figure(b.get("figure")),
           "unit": _unit(b.get("unit")), "label": b["label"], "note": _text(b.get("note"), need=False),
           "typed_by_a_person": True, "at": _now()}
    with store_lock(cm._store()):
        d = cm.read_all()
        mine = d.setdefault(PLANS_KEY, {}).setdefault(scope, {}).setdefault(_key(user), {"figures": []})
        if len(mine.setdefault("figures", [])) >= PLAN_MOST:
            raise _refuse(409, "FULL", f"A planning document keeps at most {PLAN_MOST} figures. Nothing was written.")
        mine["figures"].append(row)
        cm._write(d)
    return dict(row, said=YOURS)


def erase_plans(d: Dict[str, Any], keys: set) -> bool:
    """The erasure's step (commissions.erase_hook): a person's planning documents, every scope, are emptied (their
    figures are their own words); the entity and its opportunities stay."""
    changed = False
    for docs in (d.get(PLANS_KEY) or {}).values():
        for k in [k for k in list(docs) if k in keys]:
            docs[k] = {"figures": [], "erased": True}
            changed = True
    return changed
