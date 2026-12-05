"""FORCED ALIGNMENT OF A TAKE TO THE PASSAGE'S SOUNDS (W1951, P6.16 clause 2), on this machine, in memory.

Given the acoustic model's per-frame log-probabilities over phonemes.CLASSES, force_align finds the most probable
monotonic path through the passage's units (each unit at least one frame, an optional silence between words and at
either end): each unit's frames are where the rule detectors look. free_decode reads the take without the passage
(the most probable class per frame, runs of at least MIN_RUN frames, silence left out), and compare_words sets that
against the passage's consonants word by word (an edit alignment), which is how a word omitted, added or substituted
is found. No model is called here: the probabilities are the model's, computed before.
"""
from __future__ import annotations

from typing import List, Tuple

import numpy as np

from agentic_core.religious_domain.recitation_scoring.phonemes import CLASSES, Passage

SIL = CLASSES.index("sil")
MIN_RUN = 2
NEG = -1e18


def _states(p: Passage) -> Tuple[List[int], List[int], List[bool]]:
    """(class index per state, unit index per state or -1, whether the state may be skipped): silences optional."""
    cls, unit, skip = [SIL], [-1], [True]
    for i, u in enumerate(p.units):
        if i and p.units[i - 1].word != u.word:
            cls.append(SIL), unit.append(-1), skip.append(True)
        cls.append(CLASSES.index(u.cls)), unit.append(i), skip.append(False)
    cls.append(SIL), unit.append(-1), skip.append(True)
    return cls, unit, skip


def force_align(logp: np.ndarray, p: Passage) -> List[Tuple[int, int]]:
    """[(first frame, last frame + 1)] for each unit of the passage, by Viterbi."""
    T = logp.shape[0]
    cls, unit, skip = _states(p)
    N = len(cls)
    if T < sum(1 for s in skip if not s):
        raise ValueError("the take is shorter than the passage's sounds")
    emit = logp[:, cls]                                # T x N
    score = np.full(N, NEG)
    score[0] = emit[0, 0]
    score[1] = emit[0, 1]
    back = np.zeros((T, N), dtype=np.int32)
    idx = np.arange(N)
    can_skip_into = np.array([False] + [skip[j - 1] for j in range(1, N)])
    for t in range(1, T):
        stay = score
        step = np.concatenate(([NEG], score[:-1]))
        jump = np.concatenate(([NEG, NEG], score[:-2]))
        jump = np.where(np.concatenate(([False], can_skip_into[1:])), jump, NEG)
        best = np.maximum(np.maximum(stay, step), jump)
        back[t] = np.where(best == stay, idx, np.where(best == step, idx - 1, idx - 2))
        score = best + emit[t]
    end = N - 1 if score[N - 1] >= score[N - 2] else N - 2
    path = np.empty(T, dtype=np.int32)
    s = end
    for t in range(T - 1, -1, -1):
        path[t] = s
        s = back[t, s]
    spans = [(0, 0)] * len(p.units)
    for st in range(N):
        if unit[st] < 0:
            continue
        frames = np.nonzero(path == st)[0]
        spans[unit[st]] = (int(frames[0]), int(frames[-1]) + 1) if len(frames) else (0, 0)
    return spans


def free_decode(logp: np.ndarray) -> List[Tuple[int, int, int]]:
    """[(class index, first frame, last frame + 1)]: the take read without the passage, silence left out."""
    best = logp.argmax(axis=1)
    out, start = [], 0
    for t in range(1, len(best) + 1):
        if t == len(best) or best[t] != best[start]:
            if t - start >= MIN_RUN and best[start] != SIL:
                out.append((int(best[start]), start, t))
            start = t
    merged = []
    for c, a, b in out:                                # a short run between two of the same class is one sound
        if merged and merged[-1][0] == c and a - merged[-1][2] < MIN_RUN:
            merged[-1] = (c, merged[-1][1], b)
        else:
            merged.append((c, a, b))
    return merged


def compare_words(p: Passage, heard: List[Tuple[int, int, int]]):
    """An edit alignment of the passage's consonants with the consonants heard: (omitted words, substituted words with
    the heard sound's frames, added runs as (the word they follow, first frame, last frame + 1))."""
    vowels = {CLASSES.index(v) for v in ("a", "i", "u")}
    want = [(CLASSES.index(u.cls), u.word) for u in p.units if u.kind == "c"]
    got = [h for h in heard if h[0] not in vowels]
    n, m = len(want), len(got)
    d = np.zeros((n + 1, m + 1), dtype=np.int32)
    d[:, 0] = np.arange(n + 1)
    d[0, :] = np.arange(m + 1)
    for i in range(1, n + 1):
        for j in range(1, m + 1):
            d[i, j] = min(d[i - 1, j] + 1, d[i, j - 1] + 1, d[i - 1, j - 1] + (want[i - 1][0] != got[j - 1][0]))
    ops, i, j = [], n, m
    while i or j:
        if i and j and d[i, j] == d[i - 1, j - 1] + (want[i - 1][0] != got[j - 1][0]):
            ops.append(("same" if want[i - 1][0] == got[j - 1][0] else "sub", i - 1, j - 1))
            i, j = i - 1, j - 1
        elif i and d[i, j] == d[i - 1, j] + 1:
            ops.append(("del", i - 1, None))
            i -= 1
        else:
            ops.append(("ins", None, j - 1))
            j -= 1
    ops.reverse()
    per_word = {}
    for op, wi, gj in ops:
        if wi is not None:
            per_word.setdefault(want[wi][1], []).append((op, gj))
    omitted = sorted(w for w, o in per_word.items() if all(k == "del" for k, _ in o))
    substituted = {w: [got[g][1:] for k, g in o if k == "sub"] for w, o in per_word.items()
                   if w not in omitted and any(k == "sub" for k, _ in o)}
    added, run, last_word = [], [], 0
    for op, wi, gj in ops + [("end", None, None)]:
        if op == "ins":
            run.append(got[gj])
            continue
        if len(run) >= 2:                              # one stray sound is not a word
            nxt = want[wi][1] if wi is not None else None
            if nxt is None or nxt != last_word:        # between two words, not inside one
                added.append((last_word, run[0][1], run[-1][2]))
            else:
                substituted.setdefault(last_word, []).append((run[0][1], run[-1][2]))
        run = []
        if wi is not None:
            last_word = want[wi][1]
    return omitted, substituted, added
