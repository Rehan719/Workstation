"""W2328 (SC16, P10.25 clause 1; merged round G40) - THE QMS CHECKS SCIENCE: TWELVE CHECKS ON A SCIENCE DELIVERABLE, EACH
MET, UNMET OR NOT ASSESSED, NEVER A PASS BY DEFAULT, AND NONE OF THEM APPROVES ANYTHING.

run(deliverable) reads a Science deliverable's own record (an export's JSON, a dossier's version, a review's
deliverable, a run's manifest, in the shape SHAPE names) and answers each check of CHECKS with its outcome and basis:
  provenance        who or what made each part is recorded (the record's provenance block);
  identity          every reference is at level A ("identity resolved") or is listed withheld; one that is neither
                    makes this UNMET: identity (an invented reference cannot resolve, so it is caught here);
  claim_support     every claim shows its support state (P10.9's level E words, or "not checked");
  retractions       every reference whose current validity (level G) says retracted is surfaced in the deliverable;
  method            the method is stated;
  statistics        every statistic names its method (library and call);
  numerics          every numeric computation states its solver's status;
  units             the units were checked (the run's dimension check) where the deliverable computes anything;
  limits            the limits are stated;
  reproducibility   the reproducibility manifest is present (the run's manifest fields, or the export's version);
  human_approval    where the deliverable says a person's approval is required, that approval is recorded by a person
                    (never by a model or a machine);
  classification    the what_this_is classification is present.
A field the deliverable does not carry is NOT ASSESSED, never met: nothing passes by default. A check whose subject is
absent (no statistics in a deliverable that computes none) is not assessed with that said. The answer carries counts
only, never a verdict word: approves is False always. vbs/quality.assure_delivery attaches it to the quality record
(science=...); it records evidence and changes no gate, approval or status. No model reads or writes any of it."""
from __future__ import annotations

from typing import Any, Dict, List

CHECKS = ("provenance", "identity", "claim_support", "retractions", "method", "statistics", "numerics", "units",
          "limits", "reproducibility", "human_approval", "classification")
OUTCOMES = ("met", "unmet", "not_assessed")
SHAPE = {"what_this_is": "str", "provenance": "dict", "references": "[{id, levels: [{level, outcome}], withheld?}]",
         "claims": "[{text, support}]", "method": "str", "statistics": "[{method, library}]",
         "numerics": "[{solver_status}]", "units_checked": "bool", "limits": "[str] | str",
         "manifest": "dict", "approval_required": "bool", "approval": "{by_kind: person | model | machine, by, at}"}
NEVER_APPROVES = ("these checks record evidence about the deliverable; they approve, release or pass nothing, and a "
                  "person decides")
MANIFEST_FIELDS = ("code_revision", "dependency_lock_digest", "environment", "parameters", "outputs_digest")


def _r(name: str, outcome: str, basis: str) -> Dict[str, Any]:
    assert outcome in OUTCOMES
    return {"check": name, "outcome": outcome, "said": f"{outcome.replace('_', ' ')}: {name}", "basis": basis}


def _present(v: Any) -> bool:
    return v not in (None, "", [], {})


def _level(ref: Dict[str, Any], code: str) -> Dict[str, Any]:
    for x in ref.get("levels") or []:
        if isinstance(x, dict) and x.get("level") == code:
            return x
    return {}


def _provenance(d):
    p = d.get("provenance")
    if not _present(p):
        return _r("provenance", "not_assessed" if "provenance" not in d else "unmet",
                  "the deliverable carries no provenance block" if "provenance" in d else
                  "no provenance field: not assessed, never met by default")
    return _r("provenance", "met", "the record's provenance block is present")


def _identity(d):
    refs = d.get("references")
    if refs is None:
        return _r("identity", "not_assessed", "no references field: not assessed, never met by default")
    if not refs:
        return _r("identity", "not_assessed", "the deliverable cites no reference")
    bad = [str(r.get("id") or r.get("title") or "?") for r in refs if isinstance(r, dict)
           and not r.get("withheld") and _level(r, "A").get("outcome") != "resolved"]
    if bad:
        return _r("identity", "unmet", f"{len(bad)} reference(s) neither at level A (identity resolved) nor withheld: "
                                       + ", ".join(bad[:5]))
    return _r("identity", "met", f"each of {len(refs)} reference(s) is at level A or listed withheld")


def _claims(d):
    cl = d.get("claims")
    if cl is None:
        return _r("claim_support", "not_assessed", "no claims field: not assessed, never met by default")
    if not cl:
        return _r("claim_support", "not_assessed", "the deliverable makes no claim")
    bare = [c for c in cl if not isinstance(c, dict) or not _present(c.get("support"))]
    if bare:
        return _r("claim_support", "unmet", f"{len(bare)} claim(s) show no support state")
    return _r("claim_support", "met", f"each of {len(cl)} claim(s) shows its support state")


def _retractions(d):
    refs = d.get("references")
    if refs is None:
        return _r("retractions", "not_assessed", "no references field: not assessed, never met by default")
    retracted = [r for r in refs if isinstance(r, dict) and _level(r, "G").get("outcome") == "retracted"]
    checked = [r for r in refs if isinstance(r, dict) and _level(r, "G").get("outcome") not in (None, "not_checked")]
    if not checked:
        return _r("retractions", "not_assessed", "no reference's current validity (level G) was checked")
    hidden = [r for r in retracted if not r.get("retraction_surfaced")]
    if hidden:
        return _r("retractions", "unmet", f"{len(hidden)} retracted reference(s) not surfaced in the deliverable")
    return _r("retractions", "met", f"{len(retracted)} retracted reference(s), each surfaced" if retracted else
              "no checked reference is retracted")


def _said(d, key, name, what):
    v = d.get(key)
    if key not in d:
        return _r(name, "not_assessed", f"no {key} field: not assessed, never met by default")
    return _r(name, "met" if _present(v) else "unmet", f"{what} stated" if _present(v) else f"{what} not stated")


def _listed(d, key, name, field, what):
    v = d.get(key)
    if v is None:
        return _r(name, "not_assessed", f"no {key} field: not assessed, never met by default")
    if not v:
        return _r(name, "not_assessed", f"the deliverable has no {what}")
    bad = [x for x in v if not isinstance(x, dict) or not _present(x.get(field))]
    if bad:
        return _r(name, "unmet", f"{len(bad)} of {len(v)} {what} without its {field.replace('_', ' ')}")
    return _r(name, "met", f"each of {len(v)} {what} states its {field.replace('_', ' ')}")


def _units(d):
    if "units_checked" not in d:
        return _r("units", "not_assessed", "no units_checked field: not assessed, never met by default")
    if not (d.get("numerics") or d.get("statistics")):
        return _r("units", "not_assessed", "the deliverable computes nothing")
    return _r("units", "met" if d["units_checked"] is True else "unmet",
              "the units were checked before the computation" if d["units_checked"] is True else
              "the units were not checked")


def _manifest(d):
    m = d.get("manifest")
    if m is None:
        return _r("reproducibility", "not_assessed", "no manifest field: not assessed, never met by default")
    missing = [f for f in MANIFEST_FIELDS if not _present((m or {}).get(f))]
    if missing:
        return _r("reproducibility", "unmet", "the manifest lacks " + ", ".join(missing))
    return _r("reproducibility", "met", "the reproducibility manifest is present (" + ", ".join(MANIFEST_FIELDS) + ")")


def _approval(d):
    if "approval_required" not in d:
        return _r("human_approval", "not_assessed", "the deliverable does not say whether approval is required")
    if not d["approval_required"]:
        return _r("human_approval", "not_assessed", "the deliverable says no approval is required")
    a = d.get("approval") or {}
    if a.get("by_kind") != "person" or not a.get("by") or not a.get("at"):
        return _r("human_approval", "unmet", "approval is required and no person's approval is recorded (a model's "
                                             "or a machine's is not one)")
    return _r("human_approval", "met", "a person's approval is recorded with who and when")


def run(deliverable: Any) -> Dict[str, Any]:
    """The twelve checks on one Science deliverable's record. Never raises on a missing field: it is not assessed."""
    d = deliverable if isinstance(deliverable, dict) else {}
    res: List[Dict[str, Any]] = [
        _provenance(d), _identity(d), _claims(d), _retractions(d),
        _said(d, "method", "method", "the method"),
        _listed(d, "statistics", "statistics", "method", "statistics"),
        _listed(d, "numerics", "numerics", "solver_status", "numeric computations"),
        _units(d), _said(d, "limits", "limits", "the limits"), _manifest(d), _approval(d),
        _said(d, "what_this_is", "classification", "the what_this_is classification")]
    assert tuple(r["check"] for r in res) == CHECKS
    counts = {o: sum(1 for r in res if r["outcome"] == o) for o in OUTCOMES}
    return {"checks": res, "counts": counts, "approves": False, "said": NEVER_APPROVES,
            "unmet": [r["said"] for r in res if r["outcome"] == "unmet"]}


def said_short(got: Dict[str, Any]) -> str:
    """One line for a header: the counts and the unmet checks (never a verdict word)."""
    c = got["counts"]
    return (f"met {c['met']}, unmet {c['unmet']}, not assessed {c['not_assessed']}"
            + (f" ({'; '.join(got['unmet'])})" if got["unmet"] else "") + "; these checks approve nothing")


# ── a Science deliverable's record, read from the caller's own store ─────────────────────────────────────────────
def _words_levels(words: List[str]) -> List[Dict[str, Any]]:
    """Level outcomes read back from a dossier's recorded words (only the two this module asks about)."""
    out = []
    for w in words or []:
        w = str(w)
        if w == "identity resolved":
            out.append({"level": "A", "outcome": "resolved"})
        elif w.startswith("retracted known to"):
            out.append({"level": "G", "outcome": "retracted"})
        elif w.startswith("no retraction, correction or expression of concern known"):
            out.append({"level": "G", "outcome": "none_known"})
    return out


def of_record(owner_id, vsb_id, record_id: str) -> Dict[str, Any]:
    """The deliverable shape (SHAPE) of one of the caller's Science records (an enquiry, a dossier or a run), read in
    their own store and scope through exports.model (another's id: evidence.Unknown). Fields a record does not carry
    are left out, so their checks read not assessed."""
    from agentic_core.science import evidence, exports
    m = exports.model(owner_id, vsb_id, record_id)
    doc = evidence.read(owner_id)
    d: Dict[str, Any] = {"what_this_is": m["header"][0],
                         "provenance": {"version": m["version"], "evidence_cutoff": m["cutoff"], "kind": m["kind"]}}
    if m["kind"] == "enquiry":
        e = (doc.get("enquiries") or {}).get(record_id) or {}
        ans = e.get("answer") or {}
        refs = []
        for v in ans.get("verified") or []:
            lv = [x for x in v.get("levels") or [] if isinstance(x, dict)]
            refs.append({"id": v.get("source_id"), "levels": lv,
                         "retraction_surfaced": any(x.get("level") == "G" and x.get("said") for x in lv)})
        d["references"] = refs
        d["claims"] = [{"text": s.get("sentence"), "support": ([x.get("outcome") for x in s.get("levels") or []
                                                                if x.get("level") == "E"] or ["not checked"])[0]}
                       for s in (ans.get("synthesis") or {}).get("sentences") or []]
        d["method"] = f"an enquiry in its {e.get('mode')} mode ({len(e.get('stages') or [])} recorded stages)"
        d["limits"] = [f"{k}: {v}" for k, v in (e.get("limits") or {}).items()]
    elif m["kind"] == "dossier":
        r = (doc.get("dossiers") or {}).get(record_id) or {}
        v = (r.get("versions") or [{}])[-1]
        parts = v.get("parts") or {}
        words: Dict[str, List[str]] = {}
        for x in (parts.get("evidence") or {}).get("source_levels") or []:
            words.setdefault(str(x.get("source_id")), []).extend(x.get("levels") or [])
        refs = []
        for f in parts.get("foundations") or []:
            lv = _words_levels(words.get(str(f.get("source_id")), []))
            refs.append({"id": f.get("source_id"), "levels": lv,
                         "retraction_surfaced": f.get("status") == "retracted" or
                         any(x["outcome"] == "retracted" for x in lv)})
        d["references"] = refs
        d["claims"] = [{"text": c.get("text"), "support": (c.get("verification") or {}).get("E") or
                        (c.get("verification") or {}).get("support")} for c in
                       (parts.get("evidence") or {}).get("claims") or []]
        d["method"] = f"a dossier of type {r.get('type')}, assembled from the person's own records"
    elif m["kind"] == "run":
        rec = (doc.get("runs") or {}).get(record_id) or {}
        solver = rec.get("solver") or {}
        kind = rec.get("kind")
        d["method"] = f"a {kind} run ({solver.get('name') or solver.get('library') or 'not said'})"
        d["manifest"] = {k: rec.get(k) for k in MANIFEST_FIELDS}
        if kind == "stats":
            d["statistics"] = [{"method": solver.get("name"), "library": solver.get("library")}]
            d["numerics"] = []
        else:
            d["numerics"] = [{"solver_status": solver.get("status") or solver.get("message") or
                              (rec.get("outcome") if rec.get("outcome") == "completed" and solver else None)}]
            d["statistics"] = []
        d["units_checked"] = kind in ("model", "engine") and rec.get("outcome") == "completed"
        a = rec.get("assumptions") or {}
        d["limits"] = (a.get("limits") if isinstance(a, dict) and a.get("limits") else
                       (rec.get("envelope") or {}).get("said"))
    return d
