"""W3122 (BM-21, P16.24; merged round G41) - THE SIMULATION LAB'S MADE-UP BUSINESSES, written out.

    python fixtures/migration/make.py [--out DIR] [business ...]

writes each business (sole_trader, micro, sme, multi_site, group; all five when none is named) as its files and its
ground truth (ground_truth.json: every record's intended disposition and the values a reader must read back) under
DIR/<business>/ (DIR defaults to this folder). Every record is made up from a fixed seed by
agentic_core/migration/lab_scenarios.py make(): no person's or customer's record is read. The SME is kept in the tree
(fixtures/migration/sme/, shared with BM-22's reference migration); test_w3122_ holds it byte-identical to what this
writes. Nothing here reaches a model, connects or sets a switch."""
from __future__ import annotations

import argparse
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def write(business: str, out: pathlib.Path) -> pathlib.Path:
    from agentic_core.migration import lab_scenarios as L
    made = L.make(business)
    folder = out / business
    folder.mkdir(parents=True, exist_ok=True)
    for name, data in sorted(made["files"].items()):
        (folder / name).write_bytes(data)
    truth = {"business": business, "seed": made["seed"], "made_by": "fixtures/migration/make.py",
             "data": "synthetic", "records": made["truth"], "counts": L.counts(made["truth"])}
    (folder / "ground_truth.json").write_bytes((json.dumps(truth, indent=1, ensure_ascii=False) + "\n")
                                               .encode("utf-8"))
    return folder


def main(argv=None) -> int:
    from agentic_core.migration import lab_scenarios as L
    ap = argparse.ArgumentParser(description="write the simulation lab's made-up businesses")
    ap.add_argument("--out", default=str(pathlib.Path(__file__).resolve().parent))
    ap.add_argument("business", nargs="*", help="one or more of " + ", ".join(L.BUSINESSES))
    a = ap.parse_args(argv)
    bad = [b for b in a.business if b not in L.BUSINESSES]
    if bad:
        ap.error("not a business: " + ", ".join(bad))
    for b in a.business or L.BUSINESSES:
        print(write(b, pathlib.Path(a.out)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
