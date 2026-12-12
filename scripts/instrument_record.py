"""W2324 (SC13, merged round G11; P10.21) - THE INSTRUMENT RECORDS: check them, show one, and file a design for Gate 4.

    python scripts/instrument_record.py check            # every record in docs/instruments/ read and checked; exit 1
    python scripts/instrument_record.py show CUS         # a design's status, digest, refused figures and route census
    python scripts/instrument_record.py file CUS         # files the design as a HIGH Change Control change (on the
                                                         # machine whose change store the Owner reads); prints its id

`file` writes ONE change record of type instrument_design (HIGH: a review's approval waits for Board ratification), its
title "[instrument] design record - NAME" and its description naming the record's digest. It is a filing, not an
approval: approving the change clears nothing. The clearance is the Owner's own dated record, written only by the
Owner's command (python -m agentic_core.owner_records instrument-clearance release ...), never by this script, a
route or an AI. Nothing here sends anything.

The format and the rules are agentic_core/science/instruments.py's; V09 (W2811) registers the platform's existing
instruments in the same folder (kind "registered"), and `check` reads those too.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from agentic_core.science import instruments as I  # noqa: E402


def show(name: str) -> dict:
    I.load_design(name)
    return {"instrument": name, "status": I.status(name), "cleared": I.cleared(name),
            "digest": I.design_digest(name), "figures_never_shown": I.figures_refused(name),
            "routes_naming_it": I.routes_naming(name), "surfaces_showing_a_refused_figure": I.surface_census(name)}


def file_change(name: str) -> dict:
    """The design's Gate 4 filing: one HIGH change, through Change Control's in-process core (submit_change)."""
    I.load_design(name)
    from agentic_core.api import change_control as cc
    req = cc.SubmitChangeRequest(title=I.change_title(name), change_type=I.CHANGE_TYPE,
                                 description=I.change_description(name),
                                 rationale="Gate 4 (P10.21, MQ9): the design record is reviewed as a HIGH change; the "
                                           "Owner's dated clearance record alone clears the instrument.",
                                 affected_systems=[f"the Science instrument {name} (its design record)"],
                                 rollback_plan="Withdraw the change; nothing is built by it.",
                                 submitted_by="instrument_record.py")
    got = asyncio.run(cc.submit_change(req))
    return {"change": got.get("cca_id"), "impact_tier": got.get("impact_tier"), "status": got.get("status")}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python scripts/instrument_record.py", description=__doc__.split("\n")[0])
    ap.add_argument("action", choices=("check", "show", "file"))
    ap.add_argument("name", nargs="?")
    a = ap.parse_args(argv)
    if a.action == "check":
        if not sorted(I.FOLDER.glob("*.json")):
            #  W749's census (the fix of PR 479's CI): a folder holding no record is not a folder of whole records
            print("REFUSING: docs/instruments/ holds no record, so the check examined nothing (not a pass)")
            return 2
        problems = I.check()
        for p in problems:
            print(p)
        print(f"{len(problems)} problem(s) in docs/instruments/" if problems else "docs/instruments/: every record whole")
        return 1 if problems else 0
    if not a.name:
        print("name the instrument (its record's file name, e.g. CUS)")
        return 2
    try:
        out = show(a.name) if a.action == "show" else file_change(a.name)
    except I.NotARecord as why:
        print(f"Refused: {why}")
        return 2
    print(json.dumps(out, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
