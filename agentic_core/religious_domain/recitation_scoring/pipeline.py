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

from agentic_core.religious_domain.recitation_scoring import align, scope
from agentic_core.religious_domain.recitation_scoring.detectors import DETECTORS, Context, measure_count
from agentic_core.religious_domain.recitation_scoring.phonemes import CLASSES, Passage

CALIBRATION_SAID = ("No rule is calibrated: the calibration set marked by qualified teachers has not been supplied, so "
                    "no agreement with teachers has been measured and every confidence is the measure's own. The "
                    "calibration is built in a later round (W1952) and waits on the teachers' marked recordings.")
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


def run(passage: Passage, samples, model) -> dict:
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
                      "checked": checked, "findings": len(found), "calibrated": False,
                      **({"not_checked": NO_COUNT} if count is None and r["family"] in ("madd", "ghunnah") and held
                         else {})})
        findings += found
    out = compose(rules, findings)
    out.update(count_ms=None if count is None else round(count), calibrated=False, calibration_said=CALIBRATION_SAID,
               teacher_reviewed=False, teacher_said=TEACHER_SAID, kept=False, kept_said=KEPT_SAID,
               human_recitation_said=HUMAN_SAID, not_assessed=list(scope.NOT_ASSESSED),
               not_assessed_said=scope.NOT_ASSESSED_SAID, scope_version=scope.VERSION)
    return out
