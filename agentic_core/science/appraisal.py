"""W2319 (merged round G15; P10.13 clauses 2-3) - APPRAISAL IS A PERSON'S; A META-ANALYSIS IS COMPUTED.

THE FORMS. RoB 2, ROBINS-I and AMSTAR 2 are outside parties' tools. A tool's form OPENS only when its own terms were
read and recorded: its row in docs/SOURCES.json (TOOLS[...]["terms_row"]) has status "current", the page, the date it
was read and who read it. Until then form() refuses with TERMS_NOT_READ and nothing of the tool is shown or kept. A
form holds the tool's domains (RoB 2, ROBINS-I) or numbered items (AMSTAR 2, whose item words are entered from the
tool's own document when its terms are read), each with the tool's judgement words; a PERSON completes it for one
record of a review run (agentic_core/science/review.py), each answer with their supporting words. NO OVERALL SCORE IS
COMPOSED: no total, sum, mean, grade or overall judgement is computed here, and a form that brings one is refused. No
model appraises: every answer is a person's, and a model is refused.

GRADE is a table of a person's judgements per outcome (the certainty and the domains they judged), each row labelled
"entered by <account>"; nothing here rates the certainty.

THE META-ANALYSIS (meta_analysis) runs only through P10.18's engine (agentic_core/science/stats.py meta_analysis) on
numbers EXTRACTED with their spans (review.extract): every included record's effect and its variance or standard error
must be extracted with a span, or the pooled estimate is not computed and says what is missing ("not computed: ...").
No effect size, p-value, interval or heterogeneity figure is written by anything but the engine.
"""
from __future__ import annotations

import copy
import datetime
import json
import pathlib
from typing import Any, Dict, List, Optional

from agentic_core.science import evidence, review

ROOT = pathlib.Path(__file__).resolve().parents[2]
SOURCES = ROOT / "docs" / "SOURCES.json"
TOOLS: Dict[str, Dict[str, Any]] = {
    "rob2": {"name": "RoB 2", "terms_row": "rob2-tool-terms", "for": "a randomised trial's result",
             "domains": ["Bias arising from the randomization process",
                         "Bias due to deviations from intended interventions", "Bias due to missing outcome data",
                         "Bias in measurement of the outcome", "Bias in selection of the reported result"],
             "judgements": ["Low risk of bias", "Some concerns", "High risk of bias"]},
    "robins_i": {"name": "ROBINS-I", "terms_row": "robins-i-tool-terms", "for": "a non-randomised study's result",
                 "domains": ["Bias due to confounding", "Bias in selection of participants into the study",
                             "Bias in classification of interventions",
                             "Bias due to deviations from intended interventions", "Bias due to missing data",
                             "Bias in measurement of outcomes", "Bias in selection of the reported result"],
                 "judgements": ["Low", "Moderate", "Serious", "Critical", "No information"]},
    "amstar2": {"name": "AMSTAR 2", "terms_row": "amstar2-tool-terms", "for": "a systematic review",
                "domains": [f"item {i}" for i in range(1, 17)],
                "judgements": ["Yes", "Partial yes", "No", "No meta-analysis conducted"]},
}
GRADE_DOMAINS = ("risk_of_bias", "inconsistency", "indirectness", "imprecision", "publication_bias")
GRADE_CERTAINTY = ("high", "moderate", "low", "very low")
TERMS_NOT_READ = ("the {name} form does not open: its own terms (an outside party's) have not been read and recorded "
                  "(docs/SOURCES.json, row {row}, is {status})")
NO_OVERALL = ("no overall score, total, grade or overall judgement is composed here: each answer is the person's own, "
              "per domain")
_OVERALL_WORDS = ("overall", "total", "score", "sum", "mean", "grade")


class Refused(ValueError):
    pass


def _now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def terms_record(tool: str) -> Dict[str, Any]:
    """The tool's terms row, and whether it says the terms were read (status current, with page, date and reader)."""
    t = TOOLS.get(tool)
    if not t:
        raise Refused(f"the appraisal tools are {', '.join(TOOLS)}")
    try:
        rows = json.loads(SOURCES.read_text(encoding="utf-8"))["rows"]
        row = next(r for r in rows if r.get("id") == t["terms_row"])
    except Exception:                                   # noqa: BLE001 - a register not read opens no form
        return {"row": t["terms_row"], "status": "not found", "read": False}
    read = (row.get("status") == "current" and bool(row.get("page")) and bool(row.get("read_on"))
            and bool(row.get("read_by")))
    return {"row": t["terms_row"], "status": row.get("status"), "read": read, "page": row.get("page"),
            "read_on": row.get("read_on"), "read_by": row.get("read_by")}


def form(tool: str) -> Dict[str, Any]:
    """The tool's form, only when its terms were read and recorded."""
    rec = terms_record(tool)
    t = TOOLS[tool]
    if not rec["read"]:
        raise Refused(TERMS_NOT_READ.format(name=t["name"], row=rec["row"], status=rec["status"]))
    return {"tool": tool, "name": t["name"], "for": t["for"], "domains": t["domains"], "judgements": t["judgements"],
            "terms": rec, "no_overall": NO_OVERALL}


def forms() -> List[Dict[str, Any]]:
    """Each tool: open, or why not (the page shows the reason, never the form)."""
    out = []
    for tool, t in TOOLS.items():
        rec = terms_record(tool)
        out.append({"tool": tool, "name": t["name"], "opens": rec["read"],
                    "said": None if rec["read"] else TERMS_NOT_READ.format(name=t["name"], row=rec["row"],
                                                                         status=rec["status"])})
    return out


def appraise(owner_id, rid, source_id: str, tool: str, answers: Dict[str, Any], by) -> Dict[str, Any]:
    """A person's completed form for one record: {domain: {judgement, support}}. No overall is composed or kept."""
    actor = review._person(by)
    f = form(tool)
    if not isinstance(answers, dict) or not answers:
        raise Refused("a form's answers are {domain: {judgement, support}}")
    for k, a in answers.items():
        if any(w in str(k).lower() for w in _OVERALL_WORDS) or k not in f["domains"]:
            raise Refused(f"{k!r} is not one of the form's domains; " + NO_OVERALL)
        if not isinstance(a, dict) or set(a) - {"judgement", "support"} or a.get("judgement") not in f["judgements"]:
            raise Refused(f"each answer is {{judgement: one of {', '.join(f['judgements'])}, support: words}}")

    def change(doc):
        r = review._find(doc, rid, actor)
        v = review._latest(r)
        review._frozen(v)
        if source_id not in v["records"]:
            raise Refused("that record is not in this run")
        entry = {"record": source_id, "tool": tool, "name": f["name"],
                 "answers": {k: {"judgement": a["judgement"], "support": str(a.get("support") or "")[:2000]}
                             for k, a in answers.items()},
                 "unanswered": [d for d in f["domains"] if d not in answers],
                 "entered_by": review._label(actor), "at": _now(), "terms_read": f["terms"]["read_on"],
                 "no_overall": NO_OVERALL}
        v["appraisals"].append(entry)
        r["updated_at"] = _now()
        return entry
    return evidence.mutate(owner_id, change)


def grade(owner_id, rid, outcome: str, judgements: Dict[str, Any], certainty: str, by) -> Dict[str, Any]:
    """One row of the GRADE table: a person's judgements for one outcome, labelled entered by them."""
    actor = review._person(by)
    if not isinstance(outcome, str) or not outcome.strip():
        raise Refused("a GRADE row names its outcome")
    if certainty not in GRADE_CERTAINTY:
        raise Refused(f"the certainty is the person's judgement: one of {', '.join(GRADE_CERTAINTY)}")
    if not isinstance(judgements, dict) or set(judgements) - set(GRADE_DOMAINS) or \
            not all(isinstance(x, str) for x in judgements.values()):
        raise Refused(f"the judgements are words for {', '.join(GRADE_DOMAINS)}")

    def change(doc):
        r = review._find(doc, rid, actor)
        v = review._latest(r)
        review._frozen(v)
        row = {"outcome": outcome.strip()[:300], "judgements": {k: str(x)[:1000] for k, x in judgements.items()},
               "certainty": certainty, "label": f"entered by {review._label(actor)}", "at": _now()}
        v["grade"].append(row)
        r["updated_at"] = _now()
        return row
    return evidence.mutate(owner_id, change)


def meta_analysis(owner_id, rid, effect_field: str, spread_field: str, by, *, spread: str = "variance",
                  model: str = "random_dl") -> Dict[str, Any]:
    """The pooled estimate through P10.18's engine from the included records' extracted numbers (each with its span),
    or "not computed: <what is missing>"."""
    actor = review._person(by)
    if spread not in ("variance", "se"):
        raise Refused("the spread is variance or se")
    r = review._find(evidence.read(owner_id), rid, actor)
    v = review._latest(r)
    review._not_blind(v, r)                             # review 1 (G15): the included list is a standing, so it waits
    included = [sid for sid in v["records"] if review.final(v, sid)["decision"] == "include"]
    missing, studies = [], []
    for sid in included:
        vals = v["extraction"].get(sid) or {}
        e, s = vals.get(effect_field), vals.get(spread_field)
        gaps = [f for f, x in ((effect_field, e), (spread_field, s)) if not x or x.get("value") is None
                or not x.get("span_id")]
        if gaps:
            missing.append(f"{sid}: {', '.join(gaps)} not extracted with a span")
            continue
        studies.append({"label": sid, "effect": e["value"], spread: s["value"], "origin": f"span:{e['span_id']}"})
    if not included:
        missing.append("no record is included")
    elif len(included) < 2 and not missing:
        missing.append("fewer than 2 included records")
    if missing:
        return {"computed": False, "said": "not computed: " + "; ".join(missing), "estimate": None}
    from agentic_core.science import stats
    try:
        got = stats.meta_analysis(copy.deepcopy(studies), model=model)
    except stats.Refused as exc:
        return {"computed": False, "said": f"not computed: {exc}", "estimate": None}
    return {"computed": True, "said": got["said"], "estimate": got, "from": "the numbers extracted with their spans"}
