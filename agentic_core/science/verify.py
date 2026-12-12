"""W2308 (merged round G05; P10.9 clauses 1-5) - A REFERENCE IS SHOWN ONLY AT THE LEVEL IT WAS VERIFIED TO.

Seven levels, each computed separately, each a value with its date and basis, and each said as words, never a grade:
  A identity          the DOI or PMID resolves at a provider (a lookup the caller passes; the default asks Crossref
                      through the one egress gate, so with retrieval off A reads "not checked: <why>");
  B bibliographic     title, venue, year, volume and pages compared after normalisation (NFKC, case folded, marks and
                      punctuation as spaces, whitespace collapsed); THE RULE: equal after normalisation is a match,
                      anything else a mismatch; a field either side lacks is missing. No similarity threshold is claimed;
  C availability      abstract, open-access full text and licence, as the record's rights say;
  D source fidelity   a quoted span occurs in the held text after Unicode (NFKC) and whitespace normalisation;
  E claim support     agentic_core/evidence/support.check (deterministic, first); an automated check is never run here
                      and is labelled "automated, uncalibrated" wherever one is, until P10.10's run says otherwise;
  F applicability     "not assessed" unless the person states population, intervention and outcome AND the span's
                      structured fields give them; then each compared by B's rule;
  G current validity  the record's status as the provider said it on the checked date (retraction, correction,
                      expression of concern, or none known to <provider> on <date>); never "not retracted".
A level not computed is absent: nothing is shown for it. withhold() removes from a model draft every reference whose A
resolved to nothing, every time it appears, and lists each with why; a sentence whose claim failed D or E is struck with
the reason, never silently kept.
"""
from __future__ import annotations

import datetime
import re
import unicodedata
from typing import Any, Callable, Dict, List, Optional

from agentic_core.evidence import support

LEVELS = {"A": "identity", "B": "bibliographic accuracy", "C": "availability", "D": "source fidelity",
          "E": "claim support", "F": "applicability", "G": "current validity"}
B_FIELDS = ("title", "venue", "year", "volume", "pages")
F_FIELDS = ("population", "intervention", "outcome")
B_RULE = "equal after normalisation (NFKC, case folded, marks and punctuation as spaces, whitespace collapsed)"
NEVER_SAID = ("verified", "not retracted")


def _today() -> str:
    return datetime.date.today().isoformat()


def _say_date(iso: Optional[str]) -> str:
    try:
        d = datetime.date.fromisoformat(str(iso)[:10])
        return f"{d.day} {d.strftime('%b')} {d.year}"
    except (TypeError, ValueError):
        return "an unrecorded date"


def norm(value: Any) -> str:
    s = unicodedata.normalize("NFKD", unicodedata.normalize("NFKC", str(value)).casefold())
    s = "".join(c for c in s if not unicodedata.combining(c))
    return re.sub(r"[\W_]+", " ", s).strip()


def _ws(value: Any) -> str:
    return re.sub(r"\s+", " ", unicodedata.normalize("NFKC", str(value))).strip()


def _level(code: str, outcome: str, said: str, basis: str, at: Optional[str] = None, **more: Any) -> Dict[str, Any]:
    return {"level": code, "name": LEVELS[code], "outcome": outcome, "said": said, "basis": basis, "at": at or _today(),
            **more}


def _val(source: Dict[str, Any], field: str) -> Any:
    v = source.get(field)
    return v.get("value") if isinstance(v, dict) and "value" in v else v


def _crossref_lookup(ref: Dict[str, Any]) -> Dict[str, Any]:
    from agentic_core.science.providers import crossref
    if not ref.get("doi"):
        return {"state": "not_searched", "said": "not searched: this check resolves a DOI only", "records": []}
    return crossref.by_doi(ref["doi"], data_class="person_entered")


def level_a(ref: Dict[str, Any], lookup: Optional[Callable[[Dict[str, Any]], Dict[str, Any]]] = None) -> Dict[str, Any]:
    """{level A, outcome resolved | did_not_resolve | not_checked, record?}."""
    got = (lookup or _crossref_lookup)(ref)
    basis = "a lookup of the reference's DOI or PMID at a provider"
    if got.get("state") != "searched":
        return _level("A", "not_checked", f"identity not checked: {got.get('said')}", basis)
    recs = got.get("records") or []
    if not recs:
        return _level("A", "did_not_resolve", "identity did not resolve: no provider record for this reference", basis)
    #  review 1 (G05): resolved only by a record that carries the reference's own DOI or PMID; a record for another
    #  identifier is not this reference, and one that names none cannot be compared
    want = {k: str(ref[k]).strip().casefold() for k in ("doi", "pmid") if ref.get(k)}
    named = False
    for r in recs:
        ids = ((r.get("source") or {}).get("ids") or {}) if isinstance(r, dict) else {}
        have = {k: str(ids[k]).strip().casefold() for k in ("doi", "pmid") if ids.get(k)}
        named = named or bool(have)
        if any(have.get(k) == v for k, v in want.items()):
            return _level("A", "resolved", "identity resolved", basis, record=r)
    if not named:
        return _level("A", "not_checked", "identity not checked: the provider's record names no DOI or PMID to "
                      "compare", basis)
    return _level("A", "did_not_resolve", "identity did not resolve: the provider's record is for another identifier",
                  basis)


def level_b(ref: Dict[str, Any], source: Dict[str, Any]) -> Dict[str, Any]:
    """Each field match / mismatch / missing by B_RULE."""
    fields = {}
    for f in B_FIELDS:
        mine = ref.get(f)
        theirs = _val(source, f)
        if f == "year" and theirs is None:
            dates = source.get("dates") or {}
            for k in ("published_print", "published_online", "posted"):
                d = dates.get(k)
                if isinstance(d, dict) and d.get("value"):
                    theirs = str(d["value"])[:4]
                    break
        if mine in (None, "") or theirs in (None, ""):
            fields[f] = "missing"
        else:
            fields[f] = "match" if norm(mine) == norm(theirs) else "mismatch"
    bad = [f for f, v in fields.items() if v == "mismatch"]
    if bad:
        said = "; ".join(f"mismatch: {f}" for f in bad)
        outcome = "mismatch"
    elif all(v == "missing" for v in fields.values()):
        said, outcome = "bibliographic details not compared: none given on both sides", "missing"
    else:
        said = "bibliographic details match" + ("" if all(v == "match" for v in fields.values()) else
                                                " (" + ", ".join(f"{f} missing" for f, v in fields.items()
                                                                if v == "missing") + ")")
        outcome = "match"
    return _level("B", outcome, said, B_RULE, fields=fields)


def level_c(source: Dict[str, Any]) -> Dict[str, Any]:
    r = source.get("rights") or {}
    parts = []
    parts.append("abstract available" if r.get("abstract_available") is True else
                 "no abstract available" if r.get("abstract_available") is False else "abstract availability not said")
    parts.append("open-access full text" if r.get("full_text_available") is True else
                 "no open-access full text" if r.get("full_text_available") is False else
                 "full-text availability not said")
    parts.append(f"licence {r['licence_url']}" if r.get("licence_url") else "no licence given")
    return _level("C", "said", "; ".join(parts), f"the record's rights as {r.get('said_by') or 'its source'} gave them")


def level_d(quote: str, held_text: Optional[str]) -> Dict[str, Any]:
    basis = "the quote occurs in the held text after Unicode (NFKC) and whitespace normalisation"
    if held_text is None:
        return _level("D", "not_checked", "source fidelity not checked: the source's text is not held here", basis)
    if not _ws(quote):                                  # review 1 (G05): an empty quote is in every text
        return _level("D", "not_checked", "source fidelity not checked: no quoted words were given", basis)
    ok = _ws(quote) in _ws(held_text)
    return _level("D", "match" if ok else "mismatch", "the quoted words are in the source" if ok else
                  "mismatch: the quoted words are not in the source's held text", basis)


def level_e(claim: str, span_text: Optional[str]) -> Dict[str, Any]:
    if span_text is None:
        return _level("E", "not_checked", "claim support not checked: the span's text is not held here",
                      "agentic_core/evidence/support.check")
    got = support.check(claim, span_text)
    return _level("E", got["outcome"], got["said"], "agentic_core/evidence/support.check: " + got["limit"],
                  checks=got["checks"], automated={"run": False, "label": support.AUTOMATED_LABEL})


def level_f(stated: Optional[Dict[str, Any]], span_fields: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    basis = "population, intervention and outcome stated by the person, compared with the span's fields by " + B_RULE
    if not stated or not all(stated.get(k) for k in F_FIELDS) or not span_fields:
        return _level("F", "not_assessed", "applicability not assessed", basis)
    fields = {k: ("match" if span_fields.get(k) and norm(stated[k]) == norm(span_fields[k]) else
                  "missing" if not span_fields.get(k) else "mismatch") for k in F_FIELDS}
    bad = [k for k, v in fields.items() if v != "match"]
    return _level("F", "match" if not bad else "mismatch",
                  "applicability: the stated population, intervention and outcome match the span's" if not bad else
                  "; ".join(f"{fields[k]}: {k}" for k in bad), basis, fields=fields)


def level_g(source: Dict[str, Any]) -> Dict[str, Any]:
    st = source.get("status") or {}
    state, by, at = st.get("state"), st.get("said_by"), st.get("checked_at")
    basis = "the notices the provider gave on the checked date"
    words = {"retracted": "retracted", "corrected": "a correction", "expression_of_concern": "an expression of concern"}
    if state in words:
        return _level("G", state, f"{words[state]} known to {by or 'the provider'} on {_say_date(at)} (notice "
                      f"{st.get('notice_id') or 'not given'})", basis, at=str(at)[:10] if at else None)
    #  review 2 (G05): "none known" is said only with who said it and when; without both it is not a check
    if state == "none_known" and (not by or _say_date(at) == "an unrecorded date"):
        return _level("G", "not_checked", "current validity not checked: the record does not say who checked or "
                      "when", basis)
    if state == "none_known":
        return _level("G", "none_known", f"no retraction, correction or expression of concern known to {by} on "
                      f"{_say_date(at)}", basis, at=str(at)[:10] if at else None)
    return _level("G", "not_checked", "current validity not checked", basis)


def reference(ref: Dict[str, Any], *, lookup=None, quote: Optional[str] = None, held_text: Optional[str] = None,
              claim: Optional[str] = None, span_text: Optional[str] = None, stated=None, span_fields=None) -> Dict[str, Any]:
    """Every level that can be computed for one reference; a level that cannot is not shown."""
    a = level_a(ref, lookup)
    out = {"reference": {k: ref.get(k) for k in ("doi", "pmid") if ref.get(k)}, "levels": [a]}
    rec = a.get("record")
    if rec:
        src = rec.get("source") or {}
        out["levels"] += [level_b(ref, src), level_c(src), level_g(src)]
    if quote is not None:
        out["levels"].append(level_d(quote, held_text))
    if claim is not None:
        out["levels"].append(level_e(claim, span_text))
    if stated is not None:
        out["levels"].append(level_f(stated, span_fields))
    out["levels"] = sorted(out["levels"], key=lambda x: x["level"])
    for lv in out["levels"]:
        lv.pop("record", None)
    out["words"] = [lv["said"] for lv in out["levels"]]
    return out


def _ref_pattern(ref: Dict[str, Any]) -> Optional[re.Pattern]:
    if ref.get("doi"):
        #  review 1 (G05): never a prefix of a longer DOI ("…/x.99" inside "…/x.9999")
        return re.compile(r"(?i)(?:https?://(?:dx\.)?doi\.org/|doi:\s*)?" + re.escape(str(ref["doi"]))
                          + r"(?![\w/\-]|\.\w)\.?")
    if ref.get("pmid"):
        return re.compile(r"(?i)PMID:?\s*" + re.escape(str(ref["pmid"])) + r"\b")
    return None


def withhold(draft: str, checked: List[Dict[str, Any]]) -> Dict[str, Any]:
    """A model draft with every reference whose A did not resolve removed wherever it appears, and listed with why;
    a sentence whose D or E failed shown struck with the reason (never silently kept)."""
    text, withheld, struck = str(draft), [], []
    for c in checked:
        a = next((lv for lv in c["levels"] if lv["level"] == "A"), None)
        if a and a["outcome"] == "did_not_resolve":
            pat = _ref_pattern(c["reference"])
            if pat:
                text, n = pat.subn("[reference withheld: it did not resolve at a provider]", text)
                withheld.append({**c["reference"], "why": a["said"], "times": n})
        for lv in c["levels"]:
            if lv["level"] in ("D", "E") and lv["outcome"] in ("mismatch", "inconsistent") and c.get("sentence"):
                s = c["sentence"]
                if s in text:
                    text = text.replace(s, f"~~{s}~~ [struck: {lv['said']}]")
                    struck.append({"sentence": s, "why": lv["said"]})
    return {"text": text, "withheld": withheld, "struck": struck}
