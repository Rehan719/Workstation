"""IVVA'S EVIDENCE WORDS (G119a, P18.12): the classes E0-E7 (labels, never scores; scripts/evidence_index.py CLASSES),
the exact commit a finding or a record measured, and what an outcome below E4 says: "not independently verified"."""
from __future__ import annotations

import re

COMMIT = re.compile(r"[0-9a-f]{40}")
CLASSES = ("E0", "E1", "E2", "E3", "E4", "E5", "E6", "E7")
INDEPENDENT_FROM = "E4"                    # at or above: reproduced, calibrated, outside review, certification
NOT_INDEPENDENT = "not independently verified"


def verified_word(cls: str) -> str:
    return "independently verified" if cls in CLASSES and cls >= INDEPENDENT_FROM else NOT_INDEPENDENT
