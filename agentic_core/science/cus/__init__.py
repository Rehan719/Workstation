"""G33 (merged round; W2325, W2326, P10.22) - THE SCIENCE INSTRUMENT'S INCREMENTS 1-2, BUILT AND HELD BEHIND GATE 4.

Increment 1 is the Scale Navigator (scales.py): a sourced reference set of physical scales (docs/instruments/cus/
scales.json), each value read from its docs/SOURCES.json row with that row's licence, shown on a log axis with its unit,
grouped by dimension, with nothing joining one scale to another. Increment 2 is the Pattern Explorer (patterns.py): a
relationship as a declared model of the modelling engine (P10.19) with its variables, units, assumptions, domain of
validity, boundary conditions, references and limits; and the classical cases (undamped and damped oscillator, Kepler
two-body orbit, 1D heat diffusion, 1D wave; docs/instruments/cus/cases.json), each run through runs.py's contained child
(the sandbox block, the network none) at two step sizes against its recorded benchmark. The later increments the
design record lists are NOT built.

GATE 4 COMES FIRST (P10.22's ACCEPT: nothing here builds without the clearance; the guard reads it). Every function
here asks gate() before it reads, computes or answers anything: gate() reads agentic_core/science/instruments.py
cleared() for the instrument's design record as it is now, which only the Owner's dated clearance record, written by
their own command on the machine, makes true. No route, round, review, Board or AI clears it, and none has: until the
Owner's record, every surface of these increments answers the not-cleared sentence and shows no value, no case and no
result (the Owner's ruling of 12 Dec: no figure of the instrument is shown anywhere until then). No route path names
the instrument (instruments.routes_naming stays empty): its routes are /api/v1/science/instruments/navigator and
/api/v1/science/instruments/patterns.

Nothing here decides or approves; no model writes a value or a result."""
from __future__ import annotations

import json
import pathlib
from typing import Any, Dict

ROOT = pathlib.Path(__file__).resolve().parents[3]
FOLDER = ROOT / "docs" / "instruments" / "cus"
INSTRUMENT = "CUS"
NOT_CLEARED = ("design recorded; not cleared: its increments are built and held, and nothing of them runs or is shown "
               "until the Owner's Gate-4 clearance")


class NotCleared(Exception):
    """The instrument is not cleared: nothing is read, computed or answered."""

    def __init__(self) -> None:
        super().__init__(NOT_CLEARED)
        self.said = NOT_CLEARED


class Refused(ValueError):
    pass


def cleared() -> bool:
    from agentic_core.science import instruments
    return instruments.cleared(INSTRUMENT)


def gate() -> None:
    """Raises NotCleared unless the Owner's clearance record clears the design record as it is now."""
    if not cleared():
        raise NotCleared()


def read(name: str) -> Dict[str, Any]:
    """One of the increments' declared files, read whole (a file not read whole answers nothing)."""
    try:
        doc = json.loads((FOLDER / name).read_text(encoding="utf-8"))
    except (OSError, ValueError) as why:
        raise Refused(f"docs/instruments/cus/{name} could not be read whole ({type(why).__name__})") from None
    if not isinstance(doc, dict):
        raise Refused(f"docs/instruments/cus/{name} is not one JSON object")
    return doc
