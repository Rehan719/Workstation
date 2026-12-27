"""G167 (P6.16 clause 2; FU-2163) - THE RUNTIME FOR AN ACOUSTIC MODEL OF THE KIND THAT NAMES A SOUND FOR EACH MOMENT.

model.load asks open_model() once the Owner's register entry on this machine is read and every digest holds. It loads
nothing by itself: the weights are read in the model's own contained process (_acoustic_child.py: the network none, an
environment built from nothing, CPU and memory limits), from safetensors only, once for each take, and that process checks
the very bytes it uses against the entry's SHA-256. A PyTorch pickle, a word-writing model, a network this version does
not know, or symbols it does not know give NO_RUNTIME: nothing is guessed. Nothing is downloaded and no model is chosen here.

HELD TWICE beyond the public hold: the Owner names the model (model.py), and the coverage gate (G138,
engine:speech_acoustic, by the weights' digest) lets no route use it until its row is complete, which waits for the
teachers' marked set (FU-2173). Only the calibration's own command opens it before that (measure=True), because the
calibration cannot be measured without it.

THE SYMBOLS. Such a model writes one of 43 signs, or "nothing new" (the CTC blank), about every 40 ms; the pipeline
wants, every 10 ms, a probability for each of phonemes.CLASSES. SYMBOLS maps each sign, by code point, to the class it
sounds as. "Nothing new" is not silence: where the take is quiet it counts as silence, and elsewhere the sound last
written is held. A step that long is coarse for a length: driven on made-up tones (a 20 ms step) a count of 100 ms was
measured as 80, and a right necessary madd was flagged as too long. So the madd and ghunnah rules cannot be trusted with
this kind of model as it is, and nothing here says how any rule does on a real take.

WHERE IT RUNS. Linux (and other POSIX) only: elsewhere no memory limit holds the process (contain.WINDOWS_LIMITS), so
the model is not opened (NOT_HERE).
"""
from __future__ import annotations

import base64
import json
import os
import pathlib
import shutil
import subprocess
import tempfile
import threading
import time
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

from agentic_core.religious_domain.recitation_scoring import audio, model as _model
from agentic_core.religious_domain.recitation_scoring.phonemes import CLASSES, CONSONANT

CHILD = pathlib.Path(__file__).resolve().parent / "_acoustic_child.py"
CONFIG, VOCAB = "config.json", "vocab.json"
KIND, LEVEL, BLANK = "multi_level_ctc", "phonemes", "[PAD]"
SECONDS, CPU_SECONDS, MEMORY_MB = 600, 1800, 12_288
NO_SOUND = 1e-3                                # review 2: a take whose loudest 25 ms is below this holds no reading
QUIET = 0.02                                   # of the take's loudest 25 ms: below it, "nothing new" is silence
HOLD, SILENCE = "hold", "sil"
RUNS_HERE = os.name == "posix"
#  each sign the model writes, by code point -> the class it sounds as (the long vowels are written as repeated signs)
SYMBOLS: Dict[int, str] = {
    **{cp: cls for cp, cls in CONSONANT.items() if cp != 0x0629}, 0x0621: "hamza",
    0x0627: "a", 0x06E6: "i", 0x06E5: "u",     # the long a, i and u
    0x064E: "a", 0x064F: "u", 0x0650: "i",     # the short ones
    0x06EA: "a", 0x0640: "a",                  # the inclined a, short and long (not assessed in version 1)
    0x0672: "hamza", 0x06BA: "n", 0x06FE: "m",  # the eased hamza; the hidden noon and meem
    0x0687: HOLD,                              # the bounce after a qalqalah letter: still that letter
    0x06DC: SILENCE,                           # the short pause without breath
    0x0619: "u",                               # the snatched u
}
_FIXED = {"model_type": KIND, "hidden_act": "swish", "position_embeddings_type": "relative_key",
          "feature_projection_input_dim": 160, "use_intermediate_ffn_before_adapter": False}
_SIZES = ("hidden_size", "num_hidden_layers", "num_attention_heads", "left_max_position_embeddings",
          "right_max_position_embeddings", "num_adapter_layers", "adapter_stride", "adapter_kernel_size")
_ONE = threading.Lock()                        # one take at a time on this machine: each process may take MEMORY_MB
HELD_BY_COVERAGE = ("Nothing was assessed: the speech model on this machine is held by the coverage gate until its row is "
                    "complete ({why}). Your take was read in memory and not kept.")
NOT_HERE = ("Nothing was assessed: the speech model runs only on a Linux machine, where its process can be held to a memory "
            "limit. Your take was read in memory and not kept.")


#  review 2: one sentence for a busy model and for one that gave no answer, so it never says that somebody else is reciting
NOT_NOW = "the speech model could not read a recording just now; try again in a few minutes"


class NotRun(ValueError):
    """The model's process gave no answer for this take (said in one sentence; nothing was scored)."""


def _network(raw: bytes) -> Optional[dict]:
    """The settings the child needs, or None when they are not of the one kind of network it computes."""
    try:
        c = json.loads(raw.decode("utf-8"))
        if any(c.get(k) != v for k, v in _FIXED.items()) or c.get("adapter_act") not in ("relu", "swish") \
                or type(c.get("add_adapter")) is not bool or c.get("output_hidden_size") != c.get("hidden_size") \
                or any(type(c.get(k)) is not int or not 0 <= c[k] <= 65536 for k in _SIZES) \
                or c["num_attention_heads"] < 1 or c["hidden_size"] % c["num_attention_heads"] or c["adapter_stride"] < 1 \
                or c.get("pad_token_id") != 0:
            return None
        return {**{k: c[k] for k in _SIZES}, "add_adapter": c["add_adapter"], "adapter_act": c["adapter_act"],
                "layer_norm_eps": float(c["layer_norm_eps"]), "symbols": int(c["level_to_vocab_size"][LEVEL])}
    except (ValueError, KeyError, TypeError, AttributeError):
        return None


def symbol_classes(raw: bytes, count: int) -> Optional[List[str]]:
    """The class (or HOLD, SILENCE) of each number the model answers with, in order; None when the vocabulary is not
    whole, holds a sign SYMBOLS does not know, or leaves a class with no sign."""
    try:
        v = json.loads(raw.decode("utf-8"))[LEVEL]
        by = {n: s for s, n in v.items()}
        if any(type(n) is not int for n in by) or sorted(by) != list(range(count)) or len(v) != count or by[0] != BLANK:
            return None
        out = [HOLD] + [SYMBOLS[ord(by[n])] for n in range(1, count)]
    except (ValueError, KeyError, TypeError, AttributeError):
        return None
    return out if set(CLASSES) - {SILENCE} <= set(out) else None


def to_classes(logp: np.ndarray, classes: List[str], samples: np.ndarray, frames: int) -> np.ndarray:
    """frames x CLASSES, log-probabilities each 10 ms, from the model's answer (a row about every 40 ms)."""
    p = np.exp(np.asarray(logp, dtype=np.float64))
    said, hold = np.zeros((len(p), len(CLASSES))), np.zeros(len(p))
    for k, c in enumerate(classes):
        if c == HOLD:
            hold += p[:, k]
        else:
            said[:, CLASSES.index(c)] += p[:, k]
    step = audio.RATE * audio.HOP_MS // 1000
    x = np.asarray(samples, dtype=np.float64)
    loud = np.array([np.sqrt((x[i * step:i * step + step * 5 // 2] ** 2).mean()) for i in range(frames)])
    quiet = loud < QUIET * max(float(loud.max()), 1e-6)
    row = np.minimum(np.arange(frames) * len(p) // frames, len(p) - 1)
    out, before = np.zeros((frames, len(CLASSES))), np.zeros(len(CLASSES))
    before[CLASSES.index(SILENCE)] = 1.0
    sil = np.array(before)
    for t in range(frames):
        now = said[row[t]] + hold[row[t]] * (sil if quiet[t] else before)
        out[t] = before = now / now.sum()
    out = 0.999 * out + 0.001 / len(CLASSES)     # no class is ever impossible: the alignment needs a path
    return np.log(out)


class ContainedModel:
    """The pipeline's AcousticModel over the contained process: one process for each take, nothing kept between."""
    classes = CLASSES
    hop_ms = audio.HOP_MS

    def __init__(self, weights: pathlib.Path, sha256: str, network: dict, symbols: List[str]):
        self._weights, self._sha, self._net, self._symbols = weights, sha256, network, symbols

    def log_posteriors(self, samples) -> np.ndarray:
        x = np.asarray(samples, dtype="<f4")
        frames = 1 + (len(x) - 400) // 160
        if x.ndim != 1 or frames < 4:
            raise NotRun("the take is too short for the model")
        if not _ONE.acquire(blocking=False):
            raise NotRun(NOT_NOW)
        try:
            if not np.isfinite(x).all():
                raise NotRun("the take is not whole")
            #  review 2: a muted microphone is not a reading with every word left out: no finding is made of silence
            loudest = max(float((x[i:i + 400].astype(np.float64) ** 2).mean()) for i in range(0, len(x) - 399, 160))
            if loudest < NO_SOUND ** 2:
                raise NotRun("the take holds no sound")
            return to_classes(self.symbols_heard(x), self._symbols, x, frames)
        finally:
            _ONE.release()

    def symbols_heard(self, x: np.ndarray) -> np.ndarray:
        """The model's own answer: a row about every 40 ms, a log-probability for each of its symbols."""
        from agentic_core.sandbox import contain, runner
        work = pipes = None
        try:
            work = pathlib.Path(tempfile.mkdtemp(prefix="recitation-model-"))
            block, cwd = work / "block", work / "cwd"
            block.mkdir()
            cwd.mkdir()
            shutil.copyfile(str(runner.BLOCK), str(block / "sitecustomize.py"))
            req = work / "request.json"
            #  a fresh temporary folder of this call alone: no other reader, so no whole-file replace is needed
            req.write_bytes(json.dumps({"weights": str(self._weights), "sha256": self._sha, "network": self._net,
                                        "most": _model.MAX_FILE_BYTES}).encode("utf-8"))
            benv = runner.block_env(block, work, work, _model._tree())
            reads = [p for p in benv["WS_SANDBOX_READ"].split(os.pathsep) if p]
            reads += [os.path.realpath(str(CHILD)), os.path.realpath(str(self._weights))]
            benv.update({"WS_SANDBOX_READ": os.pathsep.join(reads), "WS_SANDBOX_NET": "none"})
            pipes = contain.spawn_pipes([contain.python(), "-s", "-B", str(CHILD), str(req)], str(cwd),
                                        contain.scrubbed_env(str(work), benv), cpu_seconds=CPU_SECONDS,
                                        address_mb=MEMORY_MB, cap=16 * 1024 * 1024)
            #  review 2: the take is sent only once the process says it is ready: it says so after it found the block
            #  loaded, gave up its core file and checked the weights. With the block missing it ends first, sent nothing
            until = time.monotonic() + SECONDS
            kind, line = pipes.read_line(SECONDS)
            if (kind, line.strip()) != ("line", b'{"ready": true}'):
                return self._read(kind, line)
            #  sent from a thread of its own. A process that never reads would hold the write for ever, past
            #  SECONDS and with _ONE kept; now the wait ends, close() kills the process and the write ends with it
            threading.Thread(target=pipes.send, args=(base64.b64encode(x.tobytes()),), daemon=True).start()
            kind, line = pipes.read_line(max(0.0, until - time.monotonic()))
        except (contain.Refused, OSError, subprocess.SubprocessError):     # review 2: a full disk, a limit it may not set
            raise NotRun(NOT_NOW) from None
        finally:
            if pipes is not None:
                pipes.close()
            if work is not None:
                shutil.rmtree(str(work), ignore_errors=True)
        return self._read(kind, line)

    def _read(self, kind: str, line: bytes) -> np.ndarray:
        try:
            got: Any = json.loads(line) if kind == "line" else None
        except ValueError:
            got = None
        if not isinstance(got, dict):
            raise NotRun(NOT_NOW)
        if got.get("ok") is not True:
            raise NotRun(str(got.get("refused") or "the speech model refused"))
        z = np.frombuffer(base64.b64decode(got["logp"]), dtype="<f4")
        if got.get("symbols") != len(self._symbols) or z.size != got["frames"] * got["symbols"] or not np.isfinite(z).all():
            raise NotRun("the speech model's answer is not in the shape asked for")
        return z.reshape(got["frames"], got["symbols"])


def open_model(entry: dict, listed: List[Tuple[pathlib.Path, str]], measure: bool = False
               ) -> Tuple[Optional[ContainedModel], str]:
    """(the model, "") or (None, why not). Called by model.load after every digest held; the settings and the
    vocabulary are read here from bytes checked again against the manifest's own digests."""
    if entry.get("format") != "safetensors":
        return None, _model.NO_RUNTIME
    weights = _model._outside(pathlib.Path(entry["weights"]))
    beside = {p.name: (p, d) for p, d in listed if weights is not None and p.parent == weights.parent}
    raw: Dict[str, bytes] = {}
    for name in (CONFIG, VOCAB):
        if name not in beside:
            return None, _model.NO_RUNTIME
        got = _model.read_regular(beside[name][0], _model.MAX_MANIFEST_BYTES)
        if got is None or _model.hashlib.sha256(got).hexdigest() != beside[name][1]:
            return None, _model.DIGEST_MISMATCH
        raw[name] = got
    net = _network(raw[CONFIG])
    symbols = symbol_classes(raw[VOCAB], net["symbols"]) if net else None
    if net is None or symbols is None:
        return None, _model.NO_RUNTIME
    if not RUNS_HERE:
        return None, NOT_HERE
    if not measure:
        from agentic_core.ai.native import coverage
        gate = coverage.admit("engine:speech_acoustic", "speech_acoustic", build=entry["weights_sha256"])
        if not gate["admitted"]:
            return None, HELD_BY_COVERAGE.format(why=gate["why"])
    return ContainedModel(weights, entry["weights_sha256"], net, symbols), ""
