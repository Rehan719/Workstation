"""THE PIPELINE, ON THIS MACHINE (W1951, P6.16 clause 2): a take and a passage in, findings out, nothing kept.

run(passage, samples, model): the model's per-frame probabilities, the forced alignment of the take to the passage's
units, the count measured from the take's own short vowels, then every detector of DETECTORS (one per scoped rule);
compose() puts each finding through scope.check_finding and refuses the result whole (OutOfScope) if one names a rule
the scope does not list. The result says, rule by rule, how many instances the verse holds and how many were checked;
it never adds them up into one mark, ranks or compares anyone, or says anything outside the scope; it carries the
scope's not-assessed list, whether each rule is calibrated (W1952's generated report), and the one label (W1953,
label.py), with its scope, confidence and sources; a teacher's review
is optional, a later spot-check, never a gate. No Arabic is in a result: a word is named by its number in the verse.
W1953 also builds THE CHILD'S FORM (child_status, child_view): the same scoring, calibrated and verified as an adult's,
in a child's words, showing a child only a rule the generated report calibrates, and keeping nothing.
"""
from __future__ import annotations

import numpy as np

from agentic_core.religious_domain.recitation_scoring import align, calibration, scope
from agentic_core.religious_domain.recitation_scoring import label as _label
from agentic_core.religious_domain.recitation_scoring.detectors import DETECTORS, Context, measure_count
from agentic_core.religious_domain.recitation_scoring.phonemes import CLASSES, Passage

#  W1952: whether a rule is calibrated is read from the generated report only (calibration.py); the result's rule lines
#  and its calibration part say, for this machine now, which rules (today none: the teachers' set is not supplied)
CALIBRATION_SAID = ("Whether each rule is calibrated is read only from the generated calibration report "
                    "(scripts/recitation_calibration.py), after the server computes its figures again from the set "
                    "marked by qualified teachers: a rule is calibrated when its agreement with those teachers meets "
                    "the threshold there, and only a calibrated rule's findings are ever shown to a learner. Until a "
                    "rule is calibrated, it is not assessed for anyone and nothing is said of it.")
#  W1953 (P6.16 clause 4; merged round G53): a teacher's review is optional, a later spot-check, never a gate before the
#  learner sees a result; every result carries the one label (label.py) with its scope, confidence and sources
TEACHER_SAID = (_label.LABEL + ". Do not rely on them alone; check your recitation with "
                "a qualified teacher. A teacher's review is optional, a later spot-check, not a gate before you see "
                "this.")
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
    and only their calibrated findings. G167 review 2: every answer a route gives goes through here, a review account's too
    (score_verse, child_view): a rule that is not calibrated is shown to nobody, and assessed_said says it was not
    assessed, never that nothing was found.
    Review 2: each rule is asked of the report again here (a result kept from before the report changed, or put
    together by hand, cannot carry a rule to a learner)."""
    keep = {r["rule"] for r in result["rules"] if r.get("calibrated") is True and r.get("shown_to_a_learner") is True
            and calibration.is_calibrated(r["rule"])}
    out = {**result, "rules": [r for r in result["rules"] if r["rule"] in keep],
           "findings": [f for f in result["findings"] if f["rule"] in keep and f["calibrated"] is True]}
    out["calibrated"] = bool(out["rules"]) and all(r["calibrated"] for r in out["rules"])
    out["assessed_here"] = [r["rule"] for r in out["rules"] if r["checked"] > 0]
    out["assessed_said"] = assessed_said(out["rules"], bool(out["findings"]))
    out["ai_label"] = _label.block([r["rule"] for r in out["rules"]])    # W1953 - the label of what is shown
    return out


NOTHING_ASSESSED = ("Not assessed: no rule has yet been measured against qualified teachers' marks, so nothing is said of "
                    "this recitation, for or against.")


def assessed_said(rules: list, found: bool) -> str:
    """G167 review 2 - the sentence beside a result's findings: which rules were assessed here, and that the rest were not.
    It never says that nothing was found of a rule that was not assessed."""
    if not rules:
        return NOTHING_ASSESSED
    named = {r["rule"]: r for r in rules}
    did = [r["label"] for r in rules if r["checked"] > 0]
    not_here = [r["label"] for r in rules if not r["checked"] > 0]
    never = [r["label"] for k, r in scope.RULES.items() if k not in named]
    out = []
    if did:
        out.append("Assessed here: " + "; ".join(did) + "." + ("" if found else " Nothing was flagged for these."))
    if not_here:
        out.append("Not assessed, because nothing of them could be checked in this take: " + "; ".join(not_here) + ".")
    if never:
        out.append("Not assessed, because not measured against qualified teachers' marks: " + "; ".join(never) + ".")
    return " ".join(out)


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
               not_assessed_said=scope.NOT_ASSESSED_SAID, scope_version=scope.VERSION,
               ai_label=_label.block())             # W1953 - the one label, with its scope, confidence and sources
    scope.refuse_a_rank(out)                       # W1953 - never a rank or a comparison
    return out


#  ── W1953 (P6.16 clause 5; merged round G53) - THE CHILD'S FORM ─────────────────────────────────────────────────────
#  The same pipeline as an adult's, calibrated and verified as an adult's: a child is shown only what learner_view
#  shows (a rule the generated calibration report calibrates), in a child's words, under the label in a child's words.
#  It answers honestly when it cannot: the acoustic model not installed, or no rule calibrated, and then nothing is
#  read further. Nothing of a child's recording or of its tips is kept here; keeping is the guardian's choice, and with
#  the guardian's switch on child_accounts keeps the scored recording itself, never its tips (merged round G77).
CHILD_NOT_READY = ("The computer helper that listens to your reading is not set up on this computer yet, so it gave "
                   "no tips. Your recording was not kept.")
CHILD_NOT_CALIBRATED = ("The computer helper has not been checked against real teachers yet, so it gives no tips. "
                        "Your recording was not kept.")
CHILD_NONE = "The computer helper has no tips for you this time. Your recording was not kept."
CHILD_KEPT_SAID = "Your recording was not kept: it was checked on this platform's own computer and then thrown away."
GUARDIAN_NOT_READY = ("Built (W1953), and not yet working on this machine: the acoustic model it needs is not installed "
                      "(the Owner's choice), so nothing is checked for your child and your child is told so. The label "
                      "and your switch are in place.")
GUARDIAN_NOT_CALIBRATED = ("Built (W1953), and showing your child nothing yet: no rule is calibrated against qualified "
                           "teachers' marks, and a rule that is not calibrated is never shown to a child. The label and "
                           "your switch are in place.")
CHILD_TIPS = {"words": "Word {word}: check this word again with your teacher.",
              "madd": "Word {word}: check how long you held the long sound, with your teacher.",
              "ghunnah": "Word {word}: check the humming sound here, with your teacher.",
              "qalqalah": "Word {word}: check the little bounce on the letter here, with your teacher."}


def child_status() -> dict:
    """Whether the child's form can give a tip on this machine now, and what the child and the guardian are told."""
    from agentic_core.religious_domain.recitation_scoring import model as _model
    m, _why = _model.load()
    if m is None:
        return {"ready": False, "child_said": CHILD_NOT_READY, "guardian_said": GUARDIAN_NOT_READY}
    if not any(calibration.is_calibrated(r) for r in scope.RULES):
        return {"ready": False, "child_said": CHILD_NOT_CALIBRATED, "guardian_said": GUARDIAN_NOT_CALIBRATED}
    return {"ready": True, "child_said": "", "guardian_said": "built"}


def child_view(result: dict) -> dict:
    """What a child is shown of a result: only the calibrated rules' findings (learner_view), each as a tip in a
    child's words naming the word by its number; no confidence figure, no count, no mark."""
    shown = learner_view(result)
    tips = [CHILD_TIPS[scope.RULES[f["rule"]]["family"]].format(word=f["word"]) for f in shown["findings"]]
    out = {"tips": tips, "said": "" if tips else CHILD_NONE, "label": _label.CHILD_LABEL, "kept_said": CHILD_KEPT_SAID,
           "ai_label": _label.block([r["rule"] for r in shown["rules"]], child=True)}
    scope.refuse_a_rank(out)
    return out
