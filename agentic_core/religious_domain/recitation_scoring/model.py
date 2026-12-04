"""THE ACOUSTIC MODEL (W1951, P6.16 clause 2; the Owner's question 54): open-licensed, self-hosted, on this machine.

The model that turns a take into per-frame probabilities over phonemes.CLASSES is named by its register row,
docs/SOURCES.json ROW. Until the Owner names a model, a person reads its licence and enters the row as current with
what its terms permit (and the setup step fetches its files to this machine and checks their digests, when the licence
forbids their being checked into the tree), no model is loaded and every take is answered "not assessed" (503) with
NOT_NAMED; once the row is current, the runtime that reads the named model's files is the round after the naming's
(its format is not known before), so the answer is NO_RUNTIME. The reference-audio publisher's content is never a
model's input, reference or test data (its terms forbid using its content on a model: X19), and nothing here reaches
the network: no download, no outside service.

An AcousticModel has: classes (phonemes.CLASSES, in order), hop_ms (the frame step), and log_posteriors(samples)
-> an array of frames x classes. The made-up model the guard and the rendered tests use is fixtures.StandIn, never
loaded here.
"""
from __future__ import annotations

from typing import Optional, Protocol, Tuple

ROW = "recitation-acoustic-model"
NOT_NAMED = ("Nothing was assessed: no acoustic model is installed on this machine. The model is chosen by the Owner "
             "(open-licensed and run here, never an outside service), and its register row is not yet read. Your take "
             "was read in memory and not kept.")
NO_RUNTIME = ("Nothing was assessed: the acoustic model the register names has no runtime on this machine yet (it is "
              "added in the round after the model is named). Your take was read in memory and not kept.")
ROW_UNREAD = ("Nothing was assessed: the register of sources could not be read, so no model's licence is known. Your "
              "take was read in memory and not kept.")


class AcousticModel(Protocol):
    classes: tuple
    hop_ms: int

    def log_posteriors(self, samples): ...


def load() -> Tuple[Optional[AcousticModel], str]:
    """(the model, why) or (None, why not): see the module's words."""
    from agentic_core.religious_domain import passages as _passages
    rows = _passages.register_rows()
    if rows is None:
        return None, ROW_UNREAD
    row = rows.get(ROW) or {}
    if row.get("status") != "current" or not row.get("permits"):
        return None, NOT_NAMED
    return None, NO_RUNTIME


def said() -> dict:
    """What the scope answer says of the model."""
    m, why = load()
    return {"row": ROW, "installed": m is not None, "said": why if m is None else "an acoustic model is installed"}
