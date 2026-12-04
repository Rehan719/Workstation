"""THE RECORDING, READ ON THIS MACHINE (W1951, P6.16 clause 2): one take sent by the learner's own page, read whole in
memory, never written anywhere.

A take is 16-bit PCM WAV (the page converts its own recording; nothing else is read: no other format, no address, no
file name), one or two channels, 8-48 kHz, between MIN_SECONDS and MOST_SECONDS long. It is mixed to one channel and
resampled to RATE for the pipeline. Nothing about it is kept, logged or sent: the bytes and the samples live only
for the answer.
"""
from __future__ import annotations

import io
import wave

import numpy as np

RATE = 16000
MIN_SECONDS, MOST_SECONDS = 0.5, 120.0
HOP_MS, WIN_MS = 10, 25


class NotATake(ValueError):
    """The bytes are not a take this version reads (said in one sentence, never Python's own words)."""


def read_wav(raw: bytes) -> np.ndarray:
    """The take's samples at RATE, mono, float in [-1, 1]."""
    if not isinstance(raw, (bytes, bytearray)) or raw[:4] != b"RIFF" or raw[8:12] != b"WAVE":
        raise NotATake("the take is not a WAV recording")
    try:
        with wave.open(io.BytesIO(bytes(raw)), "rb") as w:
            ch, width, rate, n = w.getnchannels(), w.getsampwidth(), w.getframerate(), w.getnframes()
            if w.getcomptype() != "NONE" or width != 2 or ch not in (1, 2) or not 8000 <= rate <= 48000:
                raise NotATake("the take is not 16-bit PCM, one or two channels, at 8 to 48 kHz")
            if not MIN_SECONDS <= n / rate <= MOST_SECONDS:
                raise NotATake(f"the take is not between {MIN_SECONDS:g} and {MOST_SECONDS:g} seconds long")
            frames = w.readframes(n)
    except NotATake:
        raise
    except Exception:                                  # noqa: BLE001 - a header that does not read is said in one sentence
        raise NotATake("the take's WAV header does not read")
    x = np.frombuffer(frames[: len(frames) - len(frames) % (2 * ch)], dtype="<i2").astype(np.float32) / 32768.0
    if ch == 2:
        x = x.reshape(-1, 2).mean(axis=1)
    if rate != RATE:
        t_old = np.arange(len(x)) / rate
        t_new = np.arange(int(len(x) * RATE / rate)) / RATE
        x = np.interp(t_new, t_old, x).astype(np.float32)
    if len(x) < int(MIN_SECONDS * RATE) or not np.isfinite(x).all():
        raise NotATake("the take holds too little sound to read")
    return x


def to_wav(samples, rate: int = RATE) -> bytes:
    """Samples (float in [-1, 1]) as 16-bit PCM WAV bytes: the format a page sends (used by the made-up fixtures)."""
    buf = io.BytesIO()
    x = np.clip(np.asarray(samples, dtype=np.float64), -1.0, 1.0)
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes((x * 32767.0).astype("<i2").tobytes())
    return buf.getvalue()


def band_ratio(seg: np.ndarray, lo: float, hi: float, lo_all: float = 150.0, hi_all: float = 4000.0) -> float:
    """The share of the segment's energy between lo and hi Hz, out of lo_all to hi_all Hz."""
    if len(seg) < 64:
        return 0.0
    spec = np.abs(np.fft.rfft(seg * np.hanning(len(seg)))) ** 2
    f = np.fft.rfftfreq(len(seg), 1.0 / RATE)
    whole = spec[(f >= lo_all) & (f <= hi_all)].sum()
    return float(spec[(f >= lo) & (f <= hi)].sum() / whole) if whole > 0 else 0.0


def short_energy(seg: np.ndarray, ms: int = 5) -> np.ndarray:
    """Energy in consecutive windows of ms milliseconds."""
    n = max(1, int(RATE * ms / 1000))
    k = len(seg) // n
    if k == 0:
        return np.zeros(0)
    return (seg[: k * n].reshape(k, n) ** 2).mean(axis=1)
