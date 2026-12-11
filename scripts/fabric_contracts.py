"""W2901 (MCP-A01, P14.1) - THE FABRIC'S CONTRACTS, PINNED: each registration's contract_version beside its schema digest.

    python scripts/fabric_contracts.py                      # writes docs/FABRIC_CONTRACTS.json
    python scripts/fabric_contracts.py --out PATH           # writes PATH instead (a guard writes a temp file)
    python scripts/fabric_contracts.py --check [--against PATH]
        # renders it again in memory and compares it with the tracked file (or PATH): a schema digest that changed
        # under the same contract_version is refused by name (bump the version in resource_fabric._CONTRACT, then
        # render), and so is any other difference (a stale file)

WHAT IS PINNED: {id, contract_version, schema_digest} for every registration of agentic_core/api/resource_fabric.py's
_REGISTRY, read through agentic_core/api/instrument_cell.py's contract(). The schema digest is sha256 of the RFC 8785
(JCS) canonical JSON of {inputs, required, yields, persists}, JSON types only: a change to any of the four needs a new
version, and a change to a description, a name or a capability does not touch it (the registration digest, which covers
the whole registration, is not a version and is not read here).

A round that changes a fabric registration's inputs, required parameters, yields or persists re-renders this file
(python scripts/fabric_contracts.py) after bumping the registration's contract_version; a render refuses, and writes
nothing, while a digest differs from the one the file pins under the same version.

Importing the fabric builds nothing outward, but the modules are imported under a fresh root all the same (every
isolation variable pointed at a new empty temporary folder, deleted afterwards; the local model off). A registry that
holds nothing is refused ("examined nothing") and nothing is written."""
from __future__ import annotations

import argparse
import json
import os
import pathlib
import shutil
import sys
import tempfile
from typing import Any, Dict, List, Optional

ROOT = pathlib.Path(__file__).resolve().parents[1]
OUT = "docs/FABRIC_CONTRACTS.json"
ISOLATION = ("DATA_DIR", "WORKSTATION_DATA_DIR", "WORKSTATION_UEG_PATH", "PROJECTS_DIR", "SYNTHESIS_OUTPUT_DIR",
             "PROPOSALS_DIR", "LISTINGS_DIR")
NOTHING = "examined nothing"
ABOUT = ("W2901 (MCP-A01, P14.1): every Resource Fabric registration's contract_version beside its schema digest (sha256 "
         "of the RFC 8785 canonical JSON of inputs, required, yields and persists). Rendered by "
         "scripts/fabric_contracts.py from the registry and never typed by hand; --check refuses a schema digest that "
         "changed under the same contract_version. A description edit does not change a schema digest.")


class Refused(Exception):
    pass


def _modules():
    sys.path.insert(0, str(ROOT))
    from agentic_core.api import instrument_cell as ic
    from agentic_core.api import resource_fabric as fab
    return fab, ic


def render() -> Dict[str, Any]:
    """The pinned rows as the registry holds them now (the modules imported in this process)."""
    fab, ic = _modules()
    rows: List[Dict[str, Any]] = []
    for r in fab._REGISTRY:
        rid = r["id"]
        c = ic.contract(rid)
        v = c.get("contract_version")
        if not isinstance(v, int) or isinstance(v, bool) or v < 1:
            raise Refused(f"fabric_contracts: REFUSED - {rid} has no contract_version in resource_fabric._CONTRACT "
                          "(every registration carries one)")
        rows.append({"id": rid, "contract_version": v, "schema_digest": c["schema_digest"]})
    if not rows:
        raise Refused(f"fabric_contracts: REFUSED - {NOTHING}: the registry holds no registration, so there is "
                      "nothing to pin. That is not a pass.")
    return {"about": ABOUT, "canonical_form": "RFC 8785 (JCS), JSON types only; sha256 over its UTF-8 bytes",
            "schema_fields": list(ic.SCHEMA_FIELDS), "contracts": rows}


def dumps(doc: Dict[str, Any]) -> str:
    return json.dumps(doc, indent=1, ensure_ascii=False) + "\n"


def problems(pinned: Any, now: Dict[str, Any]) -> List[str]:
    """Why the pinned file is not what the registry holds now; empty when it is. A digest changed under the same
    version is named first: it is the one difference a re-render alone must not hide."""
    out: List[str] = []
    rows = pinned.get("contracts") if isinstance(pinned, dict) else None
    if not isinstance(rows, list):
        return ["the pinned file holds no list of contracts"]
    held = {r.get("id"): r for r in rows if isinstance(r, dict)}
    for r in now["contracts"]:
        p = held.get(r["id"])
        if p is None:
            out.append(f"{r['id']}: not pinned (render the file)")
            continue
        pv = p.get("contract_version")
        if pv == r["contract_version"] and p.get("schema_digest") != r["schema_digest"]:
            out.insert(0, f"{r['id']}: its schema (inputs, required, yields or persists) changed under the same "
                          f"contract_version {pv}: bump its version in resource_fabric._CONTRACT, then render")
        elif not isinstance(pv, int) or r["contract_version"] < pv:
            out.append(f"{r['id']}: its contract_version went from {pv} to {r['contract_version']}; a version never "
                       "goes back")
        elif r["contract_version"] > pv:
            out.append(f"{r['id']}: its contract_version is now {r['contract_version']} (pinned {pv}): render the file")
    gone = sorted(set(held) - {r["id"] for r in now["contracts"]}, key=str)
    for g in gone:
        out.append(f"{g}: pinned, and no longer registered (render the file)")
    if not out and dumps(pinned) != dumps(now):
        out.append("the file is not what the registry renders now (render it; never edit it by hand)")
    return out


def _isolate() -> pathlib.Path:
    root = pathlib.Path(tempfile.mkdtemp(prefix="fabric-contracts-"))
    for k in ISOLATION:
        os.environ[k] = str(root if k == "DATA_DIR" else root / k.lower())
    os.environ["AI_DISABLE_LOCAL"] = "1"
    return root


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="the fabric's pinned contracts (W2901, P14.1)")
    ap.add_argument("--out", default=OUT)
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--against", default=OUT)
    a = ap.parse_args(argv)
    tmp = None if "agentic_core.api.resource_fabric" in sys.modules else _isolate()
    try:
        try:
            now = render()
        except Refused as r:
            print(str(r), file=sys.stderr)
            return 2
    finally:
        if tmp is not None:
            shutil.rmtree(tmp, ignore_errors=True)
    if a.check:
        target = pathlib.Path(a.against)
        target = target if target.is_absolute() else ROOT / target
        try:
            pinned = json.loads(target.read_bytes().decode("utf-8"))
        except (OSError, UnicodeDecodeError, ValueError) as exc:
            print(f"fabric_contracts: REFUSED - {a.against} could not be read ({type(exc).__name__}); that is not a "
                  "pass", file=sys.stderr)
            return 2
        found = problems(pinned, now)
        if found:
            print(f"FAIL - {a.against}: " + "; ".join(found[:5]) + (f" (and {len(found) - 5} more)" if len(found) > 5
                                                                        else ""))
            return 1
        print(f"ok - {a.against} pins the {len(now['contracts'])} contracts the registry holds now")
        return 0
    out = pathlib.Path(a.out)
    out = out if out.is_absolute() else ROOT / out
    #  W2901 review: a render never writes over the evidence --check reads. A schema digest changed under the version
    #  the file already pins is refused here too, so re-rendering cannot hide a schema change that kept its version.
    if out.exists():
        try:
            before = json.loads(out.read_bytes().decode("utf-8"))
        except (OSError, UnicodeDecodeError, ValueError):
            before = None
        same = [p for p in (problems(before, now) if before is not None else [])
                if "changed under the same contract_version" in p]
        if same:
            print(f"fabric_contracts: REFUSED - {a.out} not written: " + "; ".join(same[:5]), file=sys.stderr)
            return 1
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(dumps(now).encode("utf-8"))
    print(f"fabric_contracts: wrote {a.out}: {len(now['contracts'])} contracts")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
