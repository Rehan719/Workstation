"""THE PIPELINE, ON THIS MACHINE (W1951, P6.16 clause 2): a take and a passage in, findings out, nothing kept.

run(passage, samples, model): the model's per-frame probabilities, the forced alignment of the take to the passage's
units, the count measured from the take's own short vowels, then every detector of DETECTORS (one per scoped rule);
compose() puts each finding through scope.check_finding and refuses the result whole (OutOfScope) if one names a rule
the scope does not list. The result says, rule by rule, how many instances the verse holds and how many were checked;
it never adds them up into one mark, ranks or compares anyone, or says anything outside the scope; it carries the
scope's not-assessed list, that no rule is calibrated (W1952 builds the teachers' calibration), and that no teacher
has reviewed it (W1953 builds the teacher's review: until then a finding is a draft to be checked with a teacher,
never something to rely on). No Arabic is in a result: a word is named by its number in the verse.
"""
from __future__ import annotations

import numpy as np

from agentic_core.religious_domain.recitation_scoring import align, calibration, scope
from agentic_core.religious_domain.recitation_scoring.detectors import DETECTORS, Context, measure_count
from agentic_core.religious_domain.recitation_scoring.phonemes import CLASSES, Passage

#  W1952: whether a rule is calibrated is read from the generated report only (calibration.py); the result's rule lines
#  and its calibration part say, for this machine now, which rules (today none: the teachers' set is not supplied)
CALIBRATION_SAID = ("Whether each rule is calibrated is read only from the generated calibration report "
                    "(scripts/recitation_calibration.py), after the server computes its figures again from the set "
                    "marked by qualified teachers: a rule is calibrated when its agreement with those teachers meets "
                    "the threshold there, and only a calibrated rule's findings are ever shown to a learner. Until a "
                    "rule is calibrated, its confidence is the measure's own.")
TEACHER_SAID = ("Draft: no teacher has reviewed these findings. Do not rely on them; check your recitation with a "
                "qualified teacher. A teacher's review of every finding before a learner relies on it is built in a "
                "later round (W1953).")
KEPT_SAID = ("Nothing of your take or of these findings is kept: the take was read in memory on this machine, scored "
             "there and let go when this answer was made.")
HUMAN_SAID = ("Only your own recitation, recorded on this page, is scored: never a synthesised voice and never a "
              "published reciter's recording.")
NO_COUNT = ("too few short vowels in this take to measure a count, so the lengths of madd and ghunnah were not "
            "checked")


def compose(rules: list, findings: list) -> dict:
    """The result's findings part, every finding through the scope's gate."""
    for f in findings:
        scope.check_finding(f)
    return {"rules": rules, "findings": sorted(findings, key=lambda f: (f["from_ms"], f["rule"]))}


def learner_view(result: dict) -> dict:
    """W1952: what a learner may be shown of a result - only the rules the generated calibration report calibrates,
    and only their calibrated findings. Review accounts see the whole draft; no route serves a learner today (held).
    Review 2: each rule is asked of the report again here (a result kept from before the report changed, or put
    together by hand, cannot carry a rule to a learner)."""
    keep = {r["rule"] for r in result["rules"] if r.get("calibrated") is True and r.get("shown_to_a_learner") is True
            and calibration.is_calibrated(r["rule"])}
    return {**result, "rules": [r for r in result["rules"] if r["rule"] in keep],
            "findings": [f for f in result["findings"] if f["rule"] in keep and f["calibrated"] is True]}


def instance_verdicts(passage: Passage, spans, hop_ms, count, findings, compared) -> list:
    """W1952: the pipeline's verdict on each instance of the verse, keyed as a teacher marks one (rule, word number,
    which instance of the rule in that word), for the calibration report: checked, flagged, the finding's confidence
    and the instance's reading. No audio and no time is kept."""
    omitted, out, nth = set(compared[0]), [], {}
    for ui in passage.instances:
        u = passage.units[ui]
        nth[(u.rule, u.word)] = nth.get((u.rule, u.word), 0) + 1
        a_ms, b_ms = int(round(spans[ui][0] * hop_ms)), int(round(spans[ui][1] * hop_ms))
        hit = [f for f in findings if f["rule"] == u.rule and f["word"] == u.word and f["from_ms"] <= b_ms
               and f["to_ms"] >= a_ms]
        out.append({"rule": u.rule, "word": u.word, "nth": nth[(u.rule, u.word)],
                    "checked": u.word not in omitted and (count is not None or u.rule == "qalqalah_sakin"),
                    "flagged": bool(hit), "confidence": max((f["confidence"] for f in hit), default=0.0),
                    "reading": u.reading})
    for rid, first in (("word_omitted", 1), ("word_substituted", 1), ("word_added", 0)):
        for w in range(first, passage.words + 1):
            hit = [f for f in findings if f["rule"] == rid and f["word"] == w]
            out.append({"rule": rid, "word": w, "nth": 1, "checked": True, "flagged": bool(hit),
                        "confidence": max((f["confidence"] for f in hit), default=0.0), "reading": None})
    return out


def run(passage: Passage, samples, model, instances_out: list | None = None) -> dict:
    if tuple(model.classes) != CLASSES:
        raise ValueError("the acoustic model does not answer for this version's sound classes")
    logp = np.asarray(model.log_posteriors(samples), dtype=np.float64)
    spans = align.force_align(logp, passage)
    heard = align.free_decode(logp)
    count = measure_count(spans, passage, model.hop_ms)
    ctx = Context(passage=passage, samples=np.asarray(samples), logp=logp, spans=spans, heard=heard,
                  hop_ms=int(model.hop_ms), count_ms=count, compared=align.compare_words(passage, heard))
    rules, findings = [], []
    for rid in scope.RULES:
        checked, found = DETECTORS[rid](ctx)
        held = sum(1 for i in passage.instances if passage.units[i].rule == rid)
        r = scope.RULES[rid]
        rules.append({"rule": rid, "label": r["label"], "family": r["family"],
                      "instances": held if r["family"] != "words" else passage.words,
                      "checked": checked, "findings": len(found), "calibrated": calibration.is_calibrated(rid),
                      "calibration_said": calibration.rule_said(rid),
                      "shown_to_a_learner": calibration.is_calibrated(rid),
                      "for_the_scholar": sum(1 for i in passage.instances if passage.units[i].rule == rid
                                             and passage.units[i].reading in calibration.FOR_THE_SCHOLAR),
                      **({"not_checked": NO_COUNT} if count is None and r["family"] in ("madd", "ghunnah") and held
                         else {})})
        findings += found
    out = compose(rules, findings)
    if instances_out is not None:
        instances_out.extend(instance_verdicts(passage, spans, model.hop_ms, count, findings, ctx.compared))
    out.update(count_ms=None if count is None else round(count),
               calibrated=bool(rules) and all(r["calibrated"] for r in rules), calibration_said=CALIBRATION_SAID,
               calibration=calibration.summary(),
               teacher_reviewed=False, teacher_said=TEACHER_SAID, kept=False, kept_said=KEPT_SAID,
               human_recitation_said=HUMAN_SAID, not_assessed=list(scope.NOT_ASSESSED),
               not_assessed_said=scope.NOT_ASSESSED_SAID, scope_version=scope.VERSION)
    return out
