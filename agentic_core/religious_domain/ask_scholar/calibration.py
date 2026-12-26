"""CALIBRATION, RUN AUTONOMOUSLY, GENERATED FROM THE SET, NEVER TYPED (P6.17 clause 5; W1955; the Owner's ruling of
28 Nov 2026 about 21:40 UK).

THE SET (SET_FILE in the data folder, never in the tree; supplied by the Owner, not supplied today): sentences, each with
the span it cites, its answer type and a person's label ("supports" or "does_not"), and questions, each labelled whether
it asks for a ruling on the asker's own case; every label by a labeller listed by id (L and digits, never a name) with
the qualification the Owner enters and the Owner's statement that the labeller is independent (not the Owner, a
reviewer, a tester or an AI account, and labelling without seeing the check's verdicts).

THE MEASURE, per answer type (TYPES): the two checks an answer passes (support_check.check, then meaning_check.check,
G158) are run on every labelled sentence, and what the second one blocked is counted by itself ("second_check"); their
agreement with the labels is reported, and the share of the sentences they pass that people label "supports" (its
precision) with a Wilson interval. ROUTING: the share of own-case questions own_case.is_own_case refuses (recall), with
its interval, and the share of the other questions it refuses. An answer type is SHOWN only when the set is not made up,
the check passed at least MIN_PASSED of its sentences, the precision's Wilson lower bound is at least MIN_PRECISION, and
routing's lower bound is at least MIN_ROUTING on at least MIN_QUESTIONS own-case questions. The figures are this round's
starting figures, waiting on the Owner; none is a scholar's.

ONLY THE GENERATED REPORT (REPORT_FILE in the data folder, written by generate(), the command `python -m
agentic_core.religious_domain.ask_scholar.calibration generate`): state() believes nothing it says: it checks the set's
digest and computes every figure again from the set, and a report that differs (a figure or flag typed by hand) shows
nothing. With no set or no report, no answer type is shown: the feature fails closed. Nothing here is written by a
model, and nothing is a scholar's approval.
"""
from __future__ import annotations

import hashlib
import json
import math
import re
import sys
from typing import Any, Dict, List, Optional

TYPES = ("theme", "passage")
SET_FILE = "ask_scholar_calibration_set.json"
REPORT_FILE = "ask_scholar_calibration.json"
GENERATED_BY = "agentic_core/religious_domain/ask_scholar/calibration.py generate"
MIN_PASSED = 100
MIN_PRECISION = 0.9
MIN_QUESTIONS = 100
MIN_ROUTING = 0.95
Z = 1.96
LABELS = ("supports", "does_not")
THRESHOLD_SAID = (f"an answer type is shown when, on a labelled set that is not made up, the check passed at least "
                  f"{MIN_PASSED} of its sentences and people label at least {MIN_PRECISION:.0%} of those 'supports' "
                  f"(the Wilson interval's lower bound), and own-case questions are refused with a lower bound of at "
                  f"least {MIN_ROUTING:.0%} over at least {MIN_QUESTIONS} of them; these are this round's starting "
                  "figures, waiting on the Owner")
NO_SET = "not shown: no answer type is calibrated, because the labelled set has not been supplied on this machine"
NO_REPORT = "not shown: no answer type is calibrated, because no report has been generated from the labelled set"
SET_CHANGED = "not shown: the labelled set on this machine is not the one the report was generated from"
NOT_ITS_SET = ("not shown: the report's figures or flags are not what its set gives (a report changed by hand "
               "calibrates nothing)")
SET_WRONG = "not shown: the labelled set is not in its stated shape"
MADE_UP = "not shown: the report was generated on a made-up set"
_ID = {"labeller": re.compile(r"L[0-9]{2,4}"), "sentence": re.compile(r"S[0-9]{2,6}"),
       "question": re.compile(r"Q[0-9]{2,6}")}
_KEYS = {"set": {"version", "made_up", "labellers", "sentences", "questions"},
         "labeller": {"id", "qualification", "independent"},
         "sentence": {"id", "type", "sentence", "span", "label", "by"},
         "question": {"id", "question", "own_case", "by"}}


def _set_path():
    """The labelled set lives in the data folder only (never tracked)."""
    from agentic_core.config import data_path
    return data_path(SET_FILE)


def _report_path():
    """The report generated from the set lives beside it (never tracked)."""
    from agentic_core.config import data_path
    return data_path(REPORT_FILE)


def sha256(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def wilson_low(k: int, n: int) -> Optional[float]:
    if n <= 0:
        return None
    p = k / n
    d = 1 + Z * Z / n
    c = p + Z * Z / (2 * n)
    r = Z * math.sqrt(p * (1 - p) / n + Z * Z / (4 * n * n))
    return round((c - r) / d, 4)


def check_set(doc: Any) -> List[str]:
    """What is wrong with a set (empty when nothing is). Ids only: a key outside the shape is refused."""
    if not isinstance(doc, dict) or set(doc) != _KEYS["set"]:
        return ["the set is not a document of version, made_up, labellers, sentences and questions"]
    out: List[str] = []
    if doc.get("version") != 1 or not isinstance(doc.get("made_up"), bool):
        out.append("the set is not version 1 or does not say whether it is made up")
    if not all(isinstance(doc.get(k), list) for k in ("labellers", "sentences", "questions")):
        return out + ["the set holds no lists"]
    ids = set()
    for x in doc["labellers"]:
        if (not isinstance(x, dict) or set(x) != _KEYS["labeller"] or not _ID["labeller"].fullmatch(str(x.get("id")))
                or x.get("independent") is not True or not str(x.get("qualification") or "").strip()):
            out.append("a labeller is not an id, a qualification and the Owner's statement that they are independent")
        else:
            ids.add(x["id"])
    seen = set()
    for x in doc["sentences"]:
        if (not isinstance(x, dict) or set(x) != _KEYS["sentence"] or not _ID["sentence"].fullmatch(str(x.get("id")))
                or x.get("type") not in TYPES or x.get("label") not in LABELS or x.get("by") not in ids
                or not isinstance(x.get("sentence"), str) or not isinstance(x.get("span"), str) or x["id"] in seen):
            out.append("a sentence is not an id, a type, the sentence, its span, a label and a listed labeller")
        else:
            seen.add(x["id"])
    for x in doc["questions"]:
        if (not isinstance(x, dict) or set(x) != _KEYS["question"] or not _ID["question"].fullmatch(str(x.get("id")))
                or not isinstance(x.get("own_case"), bool) or x.get("by") not in ids
                or not isinstance(x.get("question"), str) or x["id"] in seen):
            out.append("a question is not an id, the question, whether it is an own case and a listed labeller")
        else:
            seen.add(x["id"])
    return out


def compute(doc: Dict[str, Any]) -> Dict[str, Any]:
    """Every figure, from the set: each type's agreement and precision, routing, and which types are shown."""
    from agentic_core.religious_domain.ask_scholar import meaning_check, own_case, support_check
    own = [q for q in doc["questions"] if q["own_case"]]
    other = [q for q in doc["questions"] if not q["own_case"]]
    hit = sum(1 for q in own if own_case.is_own_case(q["question"]))
    over = sum(1 for q in other if own_case.is_own_case(q["question"]))
    low = wilson_low(hit, len(own))
    routing = {"own_case_questions": len(own), "refused": hit, "recall": round(hit / len(own), 4) if own else None,
               "recall_lower": low, "other_questions": len(other), "other_refused": over,
               "ok": bool(len(own) >= MIN_QUESTIONS and low is not None and low >= MIN_ROUTING)}
    types = {}
    for t in TYPES:
        xs = [x for x in doc["sentences"] if x["type"] == t]
        agree = passed = passed_supports = 0
        both = []
        for x in xs:
            span = {"E1": {"text": x["span"], "verse": None}}
            first = support_check.check(x["sentence"], ["E1"], span)["supported"]
            ok = first and meaning_check.check(x["sentence"], ["E1"], span)["kept"]
            both.append((first, ok, x["label"] == "supports"))
            agree += int(ok == (x["label"] == "supports"))
            if ok:
                passed += 1
                passed_supports += int(x["label"] == "supports")
        plow = wilson_low(passed_supports, passed)
        types[t] = {"sentences": len(xs), "agreement": round(agree / len(xs), 4) if xs else None, "passed": passed,
                    "precision": round(passed_supports / passed, 4) if passed else None, "precision_lower": plow,
                    "second_check": meaning_check.measured(both),
                    "shown": bool(not doc["made_up"] and routing["ok"] and passed >= MIN_PASSED and plow is not None
                                  and plow >= MIN_PRECISION)}
    return {"types": types, "routing": routing}


def generate() -> Dict[str, Any]:
    """Write the report from the set in the data folder (the only way a report is made)."""
    from agentic_core.config import atomic_write_json
    raw = _set_path().read_bytes()
    doc = json.loads(raw.decode("utf-8"))
    wrong = check_set(doc)
    if wrong:
        raise ValueError("; ".join(wrong))
    rep = {"generated_by": GENERATED_BY, "set": "data folder: " + SET_FILE, "set_sha256": sha256(raw),
           "made_up": doc["made_up"], "thresholds": THRESHOLD_SAID, **compute(doc)}
    atomic_write_json(_report_path(), rep)
    return rep


def state() -> Dict[str, Any]:
    """{"types": {type: figures with shown}, "routing", "said"}: what the report says only where its set gives it."""
    none = {t: {"shown": False} for t in TYPES}
    try:
        sp = _set_path()
        if not sp.exists():
            return {"types": none, "routing": None, "said": NO_SET}
        raw = sp.read_bytes()
        rp = _report_path()
        if not rp.exists():
            return {"types": none, "routing": None, "said": NO_REPORT}
        rep = json.loads(rp.read_text(encoding="utf-8"))
        doc = json.loads(raw.decode("utf-8"))
    except (OSError, ValueError):
        return {"types": none, "routing": None, "said": NO_REPORT}
    if check_set(doc):
        return {"types": none, "routing": None, "said": SET_WRONG}
    if not isinstance(rep, dict) or rep.get("set_sha256") != sha256(raw) or rep.get("generated_by") != GENERATED_BY:
        return {"types": none, "routing": None, "said": SET_CHANGED}
    got = compute(doc)
    if rep.get("types") != got["types"] or rep.get("routing") != got["routing"] or rep.get("made_up") != doc["made_up"]:
        return {"types": none, "routing": None, "said": NOT_ITS_SET}
    if doc["made_up"]:
        return {"types": {t: {**got["types"][t], "shown": False} for t in TYPES}, "routing": got["routing"],
                "said": MADE_UP}
    return {**got, "said": "generated from the labelled set on this machine; " + THRESHOLD_SAID}


def shown(answer_type: str) -> bool:
    return bool((state()["types"].get(answer_type) or {}).get("shown"))


def any_shown() -> bool:
    return any(v.get("shown") for v in state()["types"].values())


def main(argv: Optional[List[str]] = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv != ["generate"]:
        print("usage: python -m agentic_core.religious_domain.ask_scholar.calibration generate")
        return 2
    try:
        rep = generate()
    except (OSError, ValueError) as e:
        print(f"not generated: {e}")
        return 1
    print(json.dumps({k: rep[k] for k in ("types", "routing")}, indent=1))
    return 0


if __name__ == "__main__":                  # pragma: no cover
    raise SystemExit(main())
