"""G138 (FU-3428, FU-3429) - EMBEDDINGS AS A SLOT KIND: THE INTERFACE, ITS FLOOR, AND (G163) ITS RUNNER.

Before G138 the code named no embedding model at all (agentic_core/synthesis/knowledge_synthesis.py: "No embedding
model is wired"). This is the interface one sits behind, its floor and its runner:

  embed(texts)      {vectors, served_by, dimensions, coverage_gate, basis}. The floor is DETERMINISTIC AND LEXICAL: each
                    text's lower-cased word tokens, hashed (sha256) into DIMENSIONS buckets, counted and L2-normalised.
                    It reads no model and gives the same vector for the same text on every machine.
  similarity(a, b)  the cosine of two vectors (the floor's are unit length, so it is their dot product).
  runner_state()    G163 - the runner: a local program (RUNNER_PROGRAM, on the PATH) and the model file the machine's
                    setting names (WS_EMBEDDING_MODEL), read as GGUF by its first bytes, run ONLY in the namespace box
                    (agentic_core/describe/media.py boxed: a process of its own, the network none, no home, one writable
                    folder), as the transcriber is. Each missing part is said. Linux only: elsewhere the floor serves.
  retrieval(...)    G163 - the made-up retrieval set (retrieval_set.json) put to an embedder and to the floor. A query
                    counts only when its own document is STRICTLY the nearest, so an embedder that gives every text the
                    same vector finds nothing.

THE GATE. The runner is asked only when the coverage row engine:embeddings is complete for the very file in use
(agentic_core/ai/native/coverage.py admit, by the file's sha256) - its bar run on a test machine and a person's promotion -
or by that bar's own check (coverage.under_test). Whatever goes wrong, the floor serves the whole call and says why: one
answer never mixes two embedders. NOTHING IS WIRED TO A CONSUMER: no module imports this until the row is complete (a guard
holds that). Nothing here downloads a model, and the runner's program was not run here (no runtime is on the build's
machine): its options and its answer's shape are written from what is published of it, and the first test machine checks them.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import pathlib
import re
import shutil
import tempfile
from typing import Any, Callable, Dict, List, Optional

DIMENSIONS = 256
FLOOR = "floor:lexical-hash"
KEY = "engine:embeddings"
RUNNER_PROGRAM = "llama-embedding"
RUNNER_SETTING = "WS_EMBEDDING_MODEL"
RUN_SECONDS = 120.0
MOST_TEXTS = 256
TEXT_CHARS = 2000                         # the most of a text the runner is given (its basis says so)
MOST_DIMENSIONS = 8192
SET_PATH = pathlib.Path(__file__).resolve().parent / "retrieval_set.json"
_WORD = re.compile(r"[^\W_]+", re.UNICODE)


class NotRun(ValueError):
    """The runner gave no whole answer: why, in one sentence."""


def floor_vector(text: Any) -> List[float]:
    v = [0.0] * DIMENSIONS
    for w in _WORD.findall(str(text or "").lower()):
        h = int.from_bytes(hashlib.sha256(w.encode("utf-8")).digest()[:4], "big")
        v[h % DIMENSIONS] += 1.0
    n = math.sqrt(sum(x * x for x in v))
    return [x / n for x in v] if n else v


def similarity(a: List[float], b: List[float]) -> float:
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(x * x for x in b))
    if not na or not nb:
        return 0.0
    return sum(x * y for x, y in zip(a, b)) / (na * nb)


# ── the runner (G163, FU-3429) ─────────────────────────────────────────────────────────────────────────────────────
def runner_state() -> Dict[str, Any]:
    """{ready, said, exe, model}: whether an embedding model can be run here at all (the gate is asked apart)."""
    out: Dict[str, Any] = {"ready": False, "exe": None, "model": None}
    exe = shutil.which(RUNNER_PROGRAM)
    if not exe:
        return {**out, "said": f"no embedding runner is installed ({RUNNER_PROGRAM} is not on this machine)"}
    model = (os.environ.get(RUNNER_SETTING) or "").strip()
    if not model or not os.path.isfile(model):
        return {**out, "said": f"no embedding model file is on this machine ({RUNNER_SETTING} names none here)"}
    try:
        with open(model, "rb") as f:
            head = f.read(4)
    except OSError as e:
        return {**out, "said": f"the embedding model file could not be read ({e.__class__.__name__})"}
    if head != b"GGUF":
        return {**out, "said": "the embedding model file is not a GGUF file, and no other format is run here"}
    from agentic_core.sandbox import namespace
    box = namespace.availability()
    if not box["available"]:
        return {**out, "said": f"an embedding model is here, but the box it runs in is not: {box['why']}"}
    return {"ready": True, "exe": exe, "model": model, "said": "an embedding model, run in the namespace box with the "
                                                               "network none"}


def _one_line(text: Any) -> str:
    """A text as the runner is given it: one line (its texts are split by line), cut at TEXT_CHARS; never empty."""
    return " ".join(str(text or "").split())[:TEXT_CHARS] or "."


def _vectors(raw: str, want: int) -> List[List[float]]:
    """The runner's answer read strictly: `want` vectors, in order, of one length, every number finite, none all zero."""
    try:
        rows = json.loads(raw)["data"]
        got = {int(r["index"]): [float(x) for x in r["embedding"]] for r in rows}
    except (ValueError, KeyError, TypeError):
        raise NotRun("the embedding runner's answer was not the list of vectors asked for") from None
    if len(rows) != want or sorted(got) != list(range(want)):
        raise NotRun(f"the embedding runner gave {len(rows)} vector(s) for {want} text(s)")
    out = [got[i] for i in range(want)]
    if len({len(v) for v in out}) != 1 or not 1 <= len(out[0]) <= MOST_DIMENSIONS:
        raise NotRun("the embedding runner's vectors are not of one length")
    if any(not math.isfinite(x) for v in out for x in v) or any(not any(v) for v in out):
        raise NotRun("the embedding runner gave a vector that is empty or holds no finite number")
    return out


def run_model(texts: List[Any], state: Optional[Dict[str, Any]] = None, seconds: Optional[float] = None
              ) -> List[List[float]]:
    """The model's vectors for these texts, from one process in the box; NotRun with why when it gave no whole answer."""
    st = state or runner_state()
    if not st["ready"]:
        raise NotRun(st["said"])
    if not texts or len(texts) > MOST_TEXTS:
        raise NotRun(f"one call embeds 1 to {MOST_TEXTS} texts")
    from agentic_core.describe import media
    from agentic_core.sandbox import contain, namespace
    secs = float(RUN_SECONDS if seconds is None else seconds)
    work = pathlib.Path(tempfile.mkdtemp(prefix="embed-"))
    try:
        (work / "out").mkdir()
        given = work / "out" / "texts.txt"
        given.write_text("\n".join(_one_line(t) for t in texts), encoding="utf-8")       # closed before the box reads it
        model = os.path.realpath(st["model"])
        r = media.boxed([st["exe"], "-m", model, "-f", str(given), "--embd-normalize", "2", "--embd-output-format",
                         "json"], work, ro=[os.path.dirname(model), os.path.dirname(os.path.realpath(st["exe"]))],
                        seconds=secs, cpu=int(secs) + 1, cap=32 * 1024 * 1024)
        if r["timed_out"]:
            raise NotRun("the embedding runner did not answer in time")
        if r["exit"] != 0:
            raise NotRun(f"the embedding runner did not finish (exit {r['exit']})")
        return _vectors(str(r.get("stdout") or ""), len(texts))
    except (media.Refused, contain.Refused, namespace.Refused, OSError) as e:
        raise NotRun(f"the box did not run the embedding runner ({getattr(e, 'reason', None) or e})") from None
    finally:
        shutil.rmtree(str(work), ignore_errors=True)


def embed(texts: List[Any]) -> Dict[str, Any]:
    from agentic_core.ai.native import coverage
    texts = list(texts or [])
    gate = coverage.admit(KEY, "embeddings")
    if gate["admitted"]:
        st = runner_state()
        #  only the very file the row was made on: another file is another model
        gate = (coverage.admit(KEY, "embeddings", build=coverage.file_digest(st["model"])) if st["ready"] else
                {"admitted": False, "why": st["said"]})
        if gate["admitted"] and texts:
            try:
                v = run_model(texts, st)
                return {"vectors": v, "served_by": KEY, "dimensions": len(v[0]), "coverage_gate": gate,
                        "basis": (f"{st['said']}; each text read as one line, its first {TEXT_CHARS} characters")}
            except NotRun as e:
                gate = {"admitted": False, "why": f"{e}, so the floor serves the whole call"}
    why = gate["why"]
    return {"vectors": [floor_vector(t) for t in texts], "served_by": FLOOR, "dimensions": DIMENSIONS,
            "coverage_gate": {"admitted": False, "why": why},
            "basis": ("the deterministic lexical floor: hashed word counts, L2-normalised; no model was read. " + why)}


# ── the made-up retrieval set (G163, FU-3429) ──────────────────────────────────────────────────────────────────────
def retrieval_set() -> Dict[str, Any]:
    d = json.loads(SET_PATH.read_text(encoding="utf-8"))
    ids = [x["id"] for x in d["documents"]]
    if len(set(ids)) != len(ids) or not d["queries"] or any(q["answer"] not in ids for q in d["queries"]):
        raise ValueError("the retrieval set is not whole: every query answers to one document of the set")
    return {**d, "digest": hashlib.sha256(json.dumps([d["documents"], d["queries"]], sort_keys=True).encode("utf-8"))
            .hexdigest()}


def found(vectors: List[List[float]], held: Dict[str, Any]) -> int:
    """How many queries find their own document STRICTLY nearest; `vectors` are the documents', then the queries'."""
    n, hits = len(held["documents"]), 0
    for q, v in zip(held["queries"], vectors[n:]):
        near = sorted(((similarity(v, d), doc["id"]) for d, doc in zip(vectors[:n], held["documents"])), reverse=True)
        hits += near[0][1] == q["answer"] and near[0][0] > near[1][0] + 1e-9
    return hits


def retrieval(embedder: Callable[[List[str]], List[List[float]]]) -> Dict[str, Any]:
    """{found, floor_found, of, set_digest}: the made-up set put to an embedder and to the floor."""
    held = retrieval_set()
    texts = [d["text"] for d in held["documents"]] + [q["text"] for q in held["queries"]]
    return {"found": found(embedder(texts), held), "floor_found": found([floor_vector(t) for t in texts], held),
            "of": len(held["queries"]), "set_digest": held["digest"]}
