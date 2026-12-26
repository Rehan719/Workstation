"""G138 (FU-3428, FU-3429) - EMBEDDINGS AS A SLOT KIND: THE INTERFACE AND ITS FLOOR.

Before G138 the code named no embedding model at all (agentic_core/synthesis/knowledge_synthesis.py: "No embedding
model is wired"). This is the interface one would sit behind, and its floor:

  embed(texts)      {vectors, served_by, dimensions, coverage_gate, basis}. The floor is DETERMINISTIC AND LEXICAL: each
                    text's lower-cased word tokens, hashed (sha256) into DIMENSIONS buckets, counted and L2-normalised.
                    It reads no model and gives the same vector for the same text on every machine.
  similarity(a, b)  the cosine of two vectors (the floor's are unit length, so it is their dot product).

An embedding model is used only when the coverage row engine:embeddings is complete (agentic_core/ai/native/
coverage.py admit); no runner for one is built yet (FU-3429), so even then the floor serves and says why. NOTHING IS
WIRED TO A CONSUMER: no module imports this until the row is complete (a guard holds that).
"""
from __future__ import annotations

import hashlib
import math
import re
from typing import Any, Dict, List

DIMENSIONS = 256
FLOOR = "floor:lexical-hash"
_WORD = re.compile(r"[^\W_]+", re.UNICODE)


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


def embed(texts: List[Any]) -> Dict[str, Any]:
    from agentic_core.ai.native import coverage
    gate = coverage.admit("engine:embeddings", "embeddings")
    why = (gate["why"] if not gate["admitted"] else
           "the row is complete, but no embedding runner is built yet (FU-3429), so the floor serves")
    return {"vectors": [floor_vector(t) for t in (texts or [])], "served_by": FLOOR, "dimensions": DIMENSIONS,
            "coverage_gate": {"admitted": False, "why": why},
            "basis": ("the deterministic lexical floor: hashed word counts, L2-normalised; no model was read. " + why)}
