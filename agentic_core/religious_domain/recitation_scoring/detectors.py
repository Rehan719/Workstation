"""ONE DETECTOR PER RULE OF SCOPE v1 (W1951, P6.16 clause 2).

Each detector reads the aligned take (Context) and returns (instances it checked, findings). A finding names its rule,
the verse's word by number, a time span in milliseconds, a confidence in [0, 1] and calibrated False: in version 1 no
rule is calibrated against qualified teachers' marks (they are not supplied: W1952 builds the calibration), so a
confidence is the measure's own distance from its threshold times the acoustic model's certainty, never agreement
with a teacher. DETECTORS is checked against the scope at import: a detector for a rule the scope does not list, or
a scoped rule with no detector, stops the module loading. The thresholds below are the platform's starting values,
named here so W1952 replaces them from the teachers' marks; none is a teacher's.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Dict, List, Tuple

import numpy as np

from agentic_core.religious_domain.recitation_scoring import audio, calibration, scope
from agentic_core.religious_domain.recitation_scoring.phonemes import CLASSES, Passage

#  starting values (not calibrated)
NASAL_BAND = (150.0, 500.0)          # Hz: where a nasal murmur's energy sits
NASAL_SHARE = 0.5                    # the share of energy in that band below which no nasal sound is heard
BURST_RISE = 6.0                     # a release: a 5 ms window this many times the closure's energy, after it
MIN_SHORT_VOWELS = 3                 # fewer short vowels than this, and no count can be measured from the take
NOT_CALIBRATED = scope.NOT_CALIBRATED       # the gate checks every finding's sentence ends with it (review 1)


@dataclass
class Context:
    passage: Passage
    samples: np.ndarray
    logp: np.ndarray                 # T x len(CLASSES), the model's log-probabilities
    spans: List[Tuple[int, int]]     # per unit, frames
    heard: list                      # free_decode's runs
    hop_ms: int
    count_ms: float | None           # one count, measured from this take's short vowels; None when it cannot be
    compared: tuple = ((), {}, [])   # compare_words's answer: words not heard are not checked for their rules


def _spf(ctx) -> int:
    return int(ctx.hop_ms * audio.RATE // 1000)


def _ms(ctx, frame):
    return int(round(frame * ctx.hop_ms))


def _p(ctx, ui) -> float:
    """The model's mean probability of the unit's own class over its frames."""
    a, b = ctx.spans[ui]
    if b <= a:
        return 0.0
    return float(np.exp(ctx.logp[a:b, CLASSES.index(ctx.passage.units[ui].cls)]).mean())


def _finding(rule, word, a_ms, b_ms, conf, said, reading=None):
    """W1952: calibrated only where the generated report calibrates the rule and the instance's reading is not one the
    scholar has still to confirm; then the confidence is its reliability bin's observed share and the sentence ends
    with the agreement measured, in place of NOT_CALIBRATED."""
    c = float(min(1.0, max(0.0, conf)))
    cal = reading not in calibration.FOR_THE_SCHOLAR and calibration.is_calibrated(rule)
    if cal:
        c = calibration.confidence_for(rule, c)
        said = said[:-len(NOT_CALIBRATED) - 1] + calibration.said_for(rule) + "."
    return scope.check_finding({"rule": rule, "word": int(word), "from_ms": int(a_ms), "to_ms": max(int(a_ms), int(b_ms)),
                                "confidence": round(c, 2), "calibrated": bool(cal), "said": said})


def measure_count(ctx_spans, passage, hop_ms) -> float | None:
    #  W1952: a word's last short vowel where the reciter may stop (a pause sign, the verse's end) is not a basis: a
    #  reciter who stops drops it, and its frame would pull the count down (W1951's review 2, left for W1952)
    short = [(b - a) * hop_ms for (a, b), u in zip(ctx_spans, passage.units)
             if u.kind == "v" and u.counts == 1.0 and b > a and u.reading != calibration.MAY_DROP]
    return float(np.median(short)) if len(short) >= MIN_SHORT_VOWELS else None


def _length_rule(rule_id):
    r = scope.rule(rule_id)
    lo, hi = r["accepted_counts"]

    def detect(ctx: Context):
        found, checked = [], 0
        for ui in ctx.passage.instances:
            u = ctx.passage.units[ui]
            if u.rule != rule_id or ctx.count_ms is None or u.word in ctx.compared[0]:
                continue
            checked += 1
            a, b = ctx.spans[ui]
            counts = (b - a) * ctx.hop_ms / ctx.count_ms
            off = lo - counts if counts < lo else counts - hi if counts > hi else 0.0
            extra = ""
            if r["family"] == "ghunnah":
                share = audio.band_ratio(ctx.samples[a * _spf(ctx):b * _spf(ctx)], *NASAL_BAND)
                if share < NASAL_SHARE:
                    off = max(off, (NASAL_SHARE - share) / NASAL_SHARE)
                    extra = f"; the nasal sound measured {share:.2f} of the energy, below {NASAL_SHARE}"
            if off > 0:
                said = (f"{r['label']}: held for about {counts:.1f} counts, where {lo:g} to {hi:g} are accepted"
                        f"{extra}. {NOT_CALIBRATED}.")
                found.append(_finding(rule_id, u.word, _ms(ctx, a), _ms(ctx, b), min(1.0, off) * _p(ctx, ui), said,
                                    reading=u.reading))
        return checked, found
    return detect


def _qalqalah(ctx: Context):
    found, checked = [], 0
    for ui in ctx.passage.instances:
        u = ctx.passage.units[ui]
        if u.rule != "qalqalah_sakin" or u.word in ctx.compared[0]:
            continue
        checked += 1
        a, b = ctx.spans[ui]
        seg = ctx.samples[a * _spf(ctx):min(len(ctx.samples), (b + 1) * _spf(ctx))]   # the letter and one frame after
        e = audio.short_energy(seg)
        rise = 0.0
        for k in range(2, len(e)):                     # a release: a peak over the closure before it, which falls back
            closure = float(np.median(e[:k])) + 1e-12
            after = float(e[k + 1:k + 3].mean()) if k + 1 < len(e) else 0.0
            if e[k] > 3.0 * after:
                rise = max(rise, float(e[k] / closure))
        if rise < BURST_RISE:
            said = (f"{scope.rule('qalqalah_sakin')['label']}: no release heard after the letter's closure (the peak "
                    f"measured {rise:.1f} times the closure, below {BURST_RISE:g}). {NOT_CALIBRATED}.")
            found.append(_finding("qalqalah_sakin", u.word, _ms(ctx, a), _ms(ctx, b),
                                  (1.0 - rise / BURST_RISE) * _p(ctx, ui), said, reading=u.reading))
    return checked, found


def _word_spans(ctx):
    out = {}
    for (a, b), u in zip(ctx.spans, ctx.passage.units):
        s = out.setdefault(u.word, [a, b])
        s[0], s[1] = min(s[0], a), max(s[1], b)
    return out


def _words(kind):
    def detect(ctx: Context):
        omitted, substituted, added = ctx.compared
        spans = _word_spans(ctx)
        words = sorted(spans)
        found = []
        if kind == "word_omitted":
            for w in omitted:
                a, b = spans[w]
                ui = [i for i, u in enumerate(ctx.passage.units) if u.word == w]
                conf = 1.0 - float(np.mean([_p(ctx, i) for i in ui]))
                found.append(_finding(kind, w, _ms(ctx, a), _ms(ctx, b), conf,
                                      f"word {w} of the verse was not heard. {NOT_CALIBRATED}."))
        elif kind == "word_substituted":
            for w, runs in sorted(substituted.items()):
                a, b = runs[0]
                conf = float(np.exp(ctx.logp[a:b].max(axis=1)).mean()) if b > a else 0.0
                found.append(_finding(kind, w, _ms(ctx, a), _ms(ctx, b), conf,
                                      f"word {w} of the verse was heard with a letter sound the verse does not give "
                                      f"there. {NOT_CALIBRATED}."))
        else:
            for w, a, b in added:
                conf = float(np.exp(ctx.logp[a:b].max(axis=1)).mean()) if b > a else 0.0
                where = f"after word {w}" if w else "before the first word"
                found.append(_finding(kind, w, _ms(ctx, a), _ms(ctx, b), conf,
                                      f"sounds were heard {where} that the verse does not hold. {NOT_CALIBRATED}."))
        return len(words), found
    return detect


DETECTORS: Dict[str, Callable[[Context], tuple]] = {
    "word_omitted": _words("word_omitted"),
    "word_added": _words("word_added"),
    "word_substituted": _words("word_substituted"),
    "madd_natural": _length_rule("madd_natural"),
    "madd_connected": _length_rule("madd_connected"),
    "madd_separated": _length_rule("madd_separated"),
    "madd_necessary": _length_rule("madd_necessary"),
    "ghunnah_shaddah": _length_rule("ghunnah_shaddah"),
    "ghunnah_ikhfa": _length_rule("ghunnah_ikhfa"),
    "ghunnah_idgham": _length_rule("ghunnah_idgham"),
    "qalqalah_sakin": _qalqalah,
}
if set(DETECTORS) != set(scope.RULES):
    raise scope.OutOfScope("the detectors are not one per rule of the stated scope: "
                           f"{sorted(set(DETECTORS) ^ set(scope.RULES))}")
