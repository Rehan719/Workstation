"""MADE-UP AUDIO FOR BUILDING AND TESTING THE PIPELINE (W1951, P6.16 clause 3's fixtures; the Owner's question 55).

Never verse audio. Every take built here is a synthetic signal: each sound unit of a made-up passage rendered as a
tone at its class's own frequency (set-length vowels for madd, low-band energy for ghunnah, a closure and a release
burst for qalqalah), from units derived from made-up words of single letters the caller built with chr(). The builder
refuses a passage read from the platform's verse text (Passage.from_dataset), bytes, a file or an address of any kind:
it reads nothing, fetches nothing and writes nothing; no synthesised voice reads anything, and the reference-audio
publisher's recordings are never a fixture. StandIn is a made-up acoustic model that recognises exactly these tones,
for the guard and the tests; it is never loaded by the routes (model.load knows nothing of it).
"""
from __future__ import annotations

import numpy as np

from agentic_core.religious_domain.recitation_scoring import audio
from agentic_core.religious_domain.recitation_scoring.phonemes import CLASSES, CONSONANT, Passage

COUNT_MS, CONSONANT_MS, GAP_MS = 100, 60, 120
_TONED = [c for c in CLASSES if c not in ("sil", "n", "m")]
FREQ = {**{c: 600.0 + 80.0 * k for k, c in enumerate(_TONED)}, "n": 240.0, "m": 360.0}
FLOOR = 1.0
BETA = 4.0


class NotSynthetic(ValueError):
    """The builder was asked for something other than a synthetic signal from made-up units."""


def _tone(cls, ms, amp=0.5, rng=None):
    n = int(audio.RATE * ms / 1000)
    t = np.arange(n) / audio.RATE
    x = amp * np.sin(2 * np.pi * FREQ[cls] * t)
    return x + (rng.normal(0, 0.002, n) if rng is not None else 0.0)


def _quiet(ms, rng):
    return rng.normal(0, 0.002, int(audio.RATE * ms / 1000))


def take(passage: Passage, *, counts: dict | None = None, drop_words=(), swap: dict | None = None,
         add_after: dict | None = None, denasal=(), no_release=(), seed: int = 7) -> np.ndarray:
    """A synthetic take of a made-up passage. counts {unit index: counts} changes a unit's length; drop_words leaves
    words out; swap {unit index: class} renders another class; add_after {word: [classes]} adds sounds after a word;
    denasal and no_release take the nasal band or the release burst away from those units."""
    if not isinstance(passage, Passage):
        raise NotSynthetic("the builder renders made-up units only: it reads no audio, file or address")
    if passage.from_dataset:
        raise NotSynthetic("the builder never renders a verse: the passage was read from the platform's verse text")
    rng = np.random.default_rng(seed)
    counts, swap, add_after = dict(counts or {}), dict(swap or {}), dict(add_after or {})
    parts = [_quiet(GAP_MS, rng)]
    for i, u in enumerate(passage.units):
        if u.word in drop_words:
            nxt = passage.units[i + 1].word if i + 1 < len(passage.units) else None
            if nxt != u.word:
                parts.append(_quiet(GAP_MS, rng))
            continue
        cls = swap.get(i, u.cls)
        c = counts.get(i, u.counts)
        if u.kind == "v":
            parts.append(_tone(cls, COUNT_MS * c, rng=rng))
        elif u.rule == "qalqalah_sakin":
            parts.append(_tone(cls, 40, amp=0.05, rng=rng))
            if i not in no_release:
                parts.append(rng.uniform(-0.9, 0.9, int(audio.RATE * 0.005)))
            parts.append(_tone(cls, 15, amp=0.05, rng=rng))
        elif u.rule and u.rule.startswith("ghunnah"):
            seg = _tone(cls, COUNT_MS * c, amp=0.15 if i in denasal else 0.5, rng=rng)
            if i in denasal:
                t = np.arange(len(seg)) / audio.RATE
                seg = seg + 0.5 * np.sin(2 * np.pi * 3500.0 * t)
            parts.append(seg)
        else:
            parts.append(_tone(cls, CONSONANT_MS * c, rng=rng))
        nxt = passage.units[i + 1].word if i + 1 < len(passage.units) else None
        if nxt != u.word:
            for extra in add_after.get(u.word, ()):
                parts.append(_tone(extra, CONSONANT_MS, rng=rng))
                parts.append(_tone("a", COUNT_MS, rng=rng))
            parts.append(_quiet(GAP_MS, rng))
    return np.concatenate(parts).astype(np.float32)


def letter(cp: int, ms: int = CONSONANT_MS) -> np.ndarray:
    """One letter's synthetic tone: the letter named by its code point (a single letter the caller built with chr()),
    never a word, a verse or a voice."""
    if not isinstance(cp, int) or isinstance(cp, bool) or cp not in CONSONANT:
        raise NotSynthetic("a letter fixture is one letter, named by its code point")
    return _tone(CONSONANT[cp], ms, rng=np.random.default_rng(cp)).astype(np.float32)


class StandIn:
    """A made-up acoustic model that recognises the builder's tones (never loaded by a route)."""
    classes = CLASSES
    hop_ms = audio.HOP_MS

    def log_posteriors(self, samples):
        x = np.asarray(samples, dtype=np.float64)
        win, hop = int(audio.RATE * audio.WIN_MS / 1000), int(audio.RATE * audio.HOP_MS / 1000)
        n = max(1, 1 + (len(x) - win) // hop)
        frames = np.stack([x[i * hop:i * hop + win] for i in range(n)]) * np.hanning(win)
        spec = np.abs(np.fft.rfft(frames, axis=1))
        f = np.fft.rfftfreq(win, 1.0 / audio.RATE)
        mags = np.full((n, len(CLASSES)), FLOOR)
        for k, c in enumerate(CLASSES):
            if c in FREQ:
                near = np.abs(f - FREQ[c]) <= 20.0
                mags[:, k] = spec[:, near].max(axis=1)
        z = BETA * np.log(mags + 1e-9)
        z -= z.max(axis=1, keepdims=True)
        return z - np.log(np.exp(z).sum(axis=1, keepdims=True))
