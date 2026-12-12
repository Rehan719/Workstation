#!/usr/bin/env python3
"""W2309 (merged round G05; P10.10) - writes docs/SCIENCE_CALIBRATION.json from the labelled set in the data root
(agentic_core/science/calibration.py), or checks it.

    python scripts/science_calibrate.py            # generate (with no set: "uncalibrated")
    python scripts/science_calibrate.py --check    # exit 1 when the file is not what the set here gives
"""
from __future__ import annotations

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

from agentic_core.science import calibration  # noqa: E402


def main(argv) -> int:
    if "--check" in argv:
        probs = calibration.check()
        for p in probs:
            print("REFUSED -", p)
        return 1 if probs else 0
    body = calibration.generate()
    print(f"written {calibration.RESULT.relative_to(calibration.ROOT)}: {body['state']}, {body['size']} items")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
