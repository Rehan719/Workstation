"""G138 (FU-3428) - THE MODEL COVERAGE MATRIX, WRITTEN AND CHECKED.

    python scripts/model_coverage.py write     # docs/MODEL_COVERAGE.json from the records (agentic_core/ai/native/coverage.py)
    python scripts/model_coverage.py --check   # exit 1 with each problem: a typed or stale cell, a REGRESSION (a cell met
                                               # in the copy and not met now) or a refused coverage record

The copy is the rendering of the records, never edited by hand: every cell is derived from the dated slot register, the
capability census, the kept environment runs, the reviewer calibration results, the capacity files and the coverage
records a test machine writes (docs/model_coverage/, docs/BIG_MACHINE_RUNBOOK.md). IVVA's check `model_coverage`
(agentic_core/ivva/checks.py) runs --check on every change. Nothing here runs, downloads or promotes a model.
"""
from __future__ import annotations

import json
import os
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from agentic_core.ai.native import coverage as cov  # noqa: E402


def problems(path: pathlib.Path = cov.MATRIX_PATH) -> list:
    try:
        committed = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        committed = None
    fresh = cov.matrix()
    out = cov.check(committed, fresh)
    out += [f"coverage record {r['file']} not counted: {r['why']}" for r in fresh["records_refused"]]
    return out


def main(argv=None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if args[:1] == ["write"]:
        tmp = cov.MATRIX_PATH.with_name(cov.MATRIX_PATH.name + ".tmp")
        tmp.write_bytes(cov.render(cov.matrix()).encode("utf-8"))
        os.replace(tmp, cov.MATRIX_PATH)
        print(f"wrote {cov.MATRIX_PATH.relative_to(ROOT).as_posix()}")
        return 0
    if args[:1] == ["--check"]:
        if not cov.matrix()["rows"]:
            #  W749 - a check that read no slot and no engine examined nothing: refused, never a pass
            print("examined nothing: the slot register and the engine rows gave no row to check")
            return 2
        probs = problems()
        for p in probs:
            print(p)
        print(f"{len(probs)} problem(s)")
        return 1 if probs else 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main())
