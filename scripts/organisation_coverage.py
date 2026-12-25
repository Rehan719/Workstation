"""G107 (P18.1; FU-3118) - THE FUNCTION-AND-ROLE COVERAGE MATRIX, GENERATED, never hand-kept.

    python scripts/organisation_coverage.py            # writes docs/ORGANISATION_COVERAGE.json
    python scripts/organisation_coverage.py --check    # renders it again in memory; exit 1 on a finding

WHAT IS READ (module constants and tracked files only; nothing under data/ is a source):
  the functions   agentic_core/api/swarm.py FUNCTIONS: each row's function, its owner seats, the code in the tree it
                  names, its default state and activation, and its ruling (EXCL: excluded by a ruling; H: reserved to
                  a person)
  the seats       agentic_core/api/swarm.py catalogue(): the one catalogue, with what runs for each seat measured from
                  the code that engages it (executes_now)
  the census      docs/CAPABILITY_CENSUS.json: the rows each named file or folder owns

THE "NOW" CODE OF A ROW is computed, never typed: EXCL (a ruling excludes it), H (reserved to a person), SEAT+RUN (an
owner seat runs on a path in the census), SEAT (an owner seat exists and the capability is in the tree, but nothing runs
for it: its owners advise on request or are charter only), GAP (an owner seat exists and nothing of the capability is in
the tree). A function no seat owns is a finding, not a code.

--check IS RED on a stale file (it differs from what its sources render now), on an unowned function, on an owner that
is no seat, on an EXCL row without its ruling, and on any finding of the catalogue's own check (swarm.check_catalogue).
"""
from __future__ import annotations

import argparse
import json
import os
import pathlib
import sys
from typing import Any, Dict, List, Tuple

ROOT = pathlib.Path(__file__).resolve().parents[1]
OUT = "docs/ORGANISATION_COVERAGE.json"
CODES = {"SEAT+RUN": "an owner seat runs on a path in the census, and the capability is in the tree",
         "SEAT": "an owner seat exists and the capability is in the tree; nothing runs for it",
         "GAP": "an owner seat exists; nothing of the capability is in the tree",
         "EXCL": "excluded by a ruling",
         "H": "reserved to a person; no AI seat decides it"}


def _census() -> Dict[str, Any]:
    return json.loads((ROOT / "docs/CAPABILITY_CENSUS.json").read_text(encoding="utf-8"))


def _owned_by(path: str, caps: List[Dict[str, Any]]) -> int:
    """How many census rows the file or folder owns (an owner is a dotted module or a tracked path)."""
    p = path.rstrip("/")
    n = 0
    for c in caps:
        o = str(c.get("owner") or "")
        if c.get("kind") in ("library", "role"):          # a seat's own row is the catalogue's, not the code's
            continue
        as_path = o if "/" in o else o.replace(".", "/") + ".py"
        if as_path == p or as_path.startswith(p + "/") or (p.endswith(".py") and as_path == p):
            n += 1
    return n


def render() -> Tuple[Dict[str, Any], List[str]]:
    """The matrix and its findings."""
    sys.path.insert(0, str(ROOT))
    os.environ.setdefault("AI_DISABLE_LOCAL", "1")
    from agentic_core.api import swarm
    census = _census()
    caps = [c for c in census.get("capabilities") or [] if isinstance(c, dict)]
    seats = swarm.catalogue()
    by_id = {s["seat_id"]: s for s in seats}
    findings = list(swarm.check_catalogue(seats, {c.get("id") for c in caps}))
    rows: List[Dict[str, Any]] = []
    owned_any: set = set()
    for n, name, group, owners, code, default, activation, ruling in swarm.FUNCTIONS:
        ruling = ruling or None
        excl = bool(ruling) and str(ruling).startswith("EXCL")
        reserved = bool(ruling) and str(ruling).startswith("H")
        if excl and not str(ruling).partition(":")[2].strip():
            findings.append(f"function {n} ({name}): an EXCL row without its ruling")
        if not owners and not excl and not reserved:
            findings.append(f"function {n} ({name}): no seat owns it")
        if excl and owners:
            findings.append(f"function {n} ({name}): excluded by a ruling, yet a seat owns it")
        for o in owners:
            if o not in by_id:
                findings.append(f"function {n} ({name}): its owner {o} is no seat of the catalogue")
        held = [by_id[o] for o in owners if o in by_id]
        owned_any.update(o for o in owners)
        code_rows = [{"path": p, "exists": (ROOT / p).exists(), "census_rows": _owned_by(p, caps)} for p in code]
        built = any(c["exists"] for c in code_rows)
        running = [s for s in held if s["executes"]["runs"]] if built else []
        if excl:
            now = "EXCL"
        elif reserved:
            now = "H"
        elif held and not built:
            now = "GAP"
        elif running:
            now = "SEAT+RUN"
        elif held:
            now = "SEAT"
        else:
            now = "unowned"
        how = (running[0]["executes"] if running else
               next((s["executes"] for s in held if s["executes"]["how"] == "advises on request"), None) or
               (held[0]["executes"] if held else None))
        rows.append({
            "n": n, "function": name, "group": group,
            "owners": [{"seat_id": s["seat_id"], "title": s["title"], "tier": s["tier"],
                        "executes": s["executes"]["how"]} for s in held],
            "code": code_rows, "capability": "in the tree" if built else "none in the tree",
            "now": now, "executes": ({"how": how["how"], "path": how["path"]} if how else None),
            "default_state": default, "activation": activation, "ruling": ruling,
        })
    summary: Dict[str, int] = {}
    for r in rows:
        summary[r["now"]] = summary.get(r["now"], 0) + 1
    doc = {
        "about": ("G107 (P18.1): every function of the organisation, its owner seats in Workstation's one catalogue "
                  "(agentic_core/api/swarm.py) and what exists in the tree for it today, measured from the code and "
                  "the capability census. Generated by scripts/organisation_coverage.py and never typed by hand; "
                  "--check renders it again and is red on a stale file, an unowned function and an EXCL row without "
                  "its ruling. A count is a count of rows, never a score."),
        "codes": CODES,
        "states": swarm.STATES,
        "human_reserved": list(swarm.HUMAN_RESERVED),
        "functions": rows,
        "summary": dict(sorted(summary.items())),
        "seats": len(seats),
        "seats_owning_no_function": sorted(s["seat_id"] for s in seats
                                           if s["seat_id"] not in owned_any and s["tier"] not in ("ivva_seat",)),
    }
    return doc, findings


def _text(doc: Dict[str, Any]) -> str:
    return json.dumps(doc, indent=1, ensure_ascii=False) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--against", default=None, help="compare with this file instead of the tracked one")
    a = ap.parse_args(argv)
    doc, findings = render()
    if not doc["functions"] or not doc["seats"]:
        print("organisation_coverage: REFUSED - examined nothing: no function row or no seat was read, so there is no "
              "matrix to write or check. That is not a pass.")
        return 2
    target = pathlib.Path(a.against) if a.against else ROOT / OUT
    if a.check:
        held = target.read_text(encoding="utf-8") if target.is_file() else None
        if held != _text(doc):
            findings.append(f"{OUT} is stale: it is not what its sources render now (run scripts/organisation_coverage.py)")
        for f in findings:
            print("FAIL -", f)
        if findings:
            return 1
        print(f"ok - {OUT} is what its sources render now: {len(doc['functions'])} functions, {doc['seats']} seats")
        return 0
    if findings:
        for f in findings:
            print("FAIL -", f)
        return 1
    target.write_text(_text(doc), encoding="utf-8", newline="\n")
    print(f"wrote {target.relative_to(ROOT) if target.is_relative_to(ROOT) else target}: {len(doc['functions'])} functions")
    return 0


if __name__ == "__main__":
    sys.exit(main())
