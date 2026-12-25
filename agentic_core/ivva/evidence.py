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


#  G136b (FU-3211; P18.13, the Owner's ruling of 24 Dec 2026) - THE HONEST MODEL LINE. Every IVVA record (a run, a
#  finding's row and QMS record, a prepared request, a re-verification, an audit-intake entry) says in one line which
#  kind of model served it, or that none did; never a model id and never a vendor's name. Every check, request and intake
#  IVVA runs today is fixed rules (a repository script's check mode, the worker's own reading, a digest or a hash), so
#  each says none; a record a model served would say its kind ("the platform's native model", "a local model", "an
#  outside model"), never which.
MODEL_KINDS = ("none", "the platform's native model", "a local model", "an outside model")
MODEL_NONE = "model: none - fixed rules (a script's check, the worker's own reading or a digest); no model served it"
MODEL_KEY = "model"


def model_line(kind: str = "none") -> str:
    """The one line for a record served by this kind of model (one of MODEL_KINDS); never an id."""
    if kind not in MODEL_KINDS:
        raise ValueError("a model line names a kind of model (one of MODEL_KINDS), never a model id")
    return MODEL_NONE if kind == "none" else f"model: {kind} (its kind only; no model id is recorded)"


def model_line_problem(line: object) -> str:
    """'' when the line is an honest model line; else why not (absent, not a kind, or a model id's shape)."""
    if not isinstance(line, str) or not line.startswith("model: "):
        return "the record carries no model line"
    from agentic_core.model_tag import MODEL_ID
    if MODEL_ID.search(line):
        return "the model line names a model id"
    if line != MODEL_NONE and not any(line.startswith(f"model: {k} (") for k in MODEL_KINDS[1:]):
        return "the model line names no kind of model"
    return ""


#  G136b review - the audit's own records (a counted run, a reproduction, a calibration's result, a tester pass) are
#  made by the audit's agents (scripts/workflows/: the assessor, the refuter, the reproducer), a model outside the
#  product; IVVA only reads them in by fixed rules. So an entry or an ingest naming one of them says an outside model
#  made it, never "none" (FU-3211's ACCEPT: an honest line); every other record kind keeps MODEL_NONE.
AGENT_MADE = ("fidelity_run_record", "reproduction", "calibration_result", "tester_pass_record")
MODEL_AGENTS = ("model: an outside model (the audit's agents made the record, outside the product; IVVA read it in by "
                "fixed rules; its kind only, no model id)")


def model_line_for_record(record_kind: object) -> str:
    """The honest line for an evidence record taken in: an outside model for what the audit's agents made, else none."""
    return MODEL_AGENTS if record_kind in AGENT_MADE else MODEL_NONE
