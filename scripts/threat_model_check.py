"""G04 (V11 W2806, P13.22 ACCEPT 4; integration I19) - THE THREAT MODEL INDEXES THE ATTACK CENSUS.

    python scripts/threat_model_check.py        (offline) exit 1 on a problem, 2 when it examined nothing

docs/THREAT_MODEL.json holds one row per trust boundary. Each names its attack-census legs, as row ids of one partition
of docs/ATTACK_CENSUS.json (integration I1: the ONE attack census, built from G07 on), or says "untested". The threat
model writes no attack row of its own. The check refuses:
  - a boundary with neither legs nor "untested" (an empty list, a missing field, any other word);
  - a leg that does not resolve to a row of its partition (the census or the partition absent counts: a leg cited
    before its partition is built is a claim nobody can check);
  - "untested" where the partition now holds rows (the census landed: cite its legs, or name in untested_because why
    none of them tests this boundary);
  - a partition the plan does not name; a guard prefix no test in integration_tests defines;
  - a crosswalk that claims conformity (the words "compliant", "conforms", "certified" or "meets").
THE CENSUS ITSELF (merged round G44, second half: AP-37, W3336, P17.36 clause 1; BM-22, W3123, P16.25 clause 1), once it
says it is closed: census_problems() refuses
  - a planned partition absent or empty, or one the plan does not name;
  - a row without its id, boundary, attack, what holds it or its guard; an id written twice;
  - a row whose guard (driven_by, or the test and the file its seen_red names) does not exist in the tree;
  - a row of PROTOCOL_ATTACKS or MIGRATION_ATTACKS with no seen_red (the one test that went red when that row's
    protection was taken out, and the file it was taken out of), or that no boundary here cites;
  - a second census (docs/*_ATTACKS.json).
Nothing is fetched; nothing is written."""
from __future__ import annotations

import json
import pathlib
import re
import sys
from typing import Any, Dict, List, Optional

ROOT = pathlib.Path(__file__).resolve().parents[1]
MODEL = "docs/THREAT_MODEL.json"
UNTESTED = "untested"
NOTHING = "examined nothing"
CLAIMS = re.compile(r"\b(?:complian\w*|conform\w*|certif\w*|meets)\b", re.I)


def _census_rows(census: Optional[Dict[str, Any]], partition: str) -> Optional[set]:
    """The row ids of one partition, or None when the census or the partition is not there. The census's shape:
    {"partitions": {NAME: {"rows": [{"id": ...}, ...]}}}."""
    if not isinstance(census, dict):
        return None
    part = (census.get("partitions") or {}).get(partition)
    if not isinstance(part, dict) or not isinstance(part.get("rows"), list):
        return None
    return {str(r.get("id")) for r in part["rows"] if isinstance(r, dict) and r.get("id")}


def _test_names(root: pathlib.Path) -> List[str]:
    names: List[str] = []
    for p in sorted((root / "integration_tests").glob("test_*.py")):
        names += re.findall(r"^def (test_\w+)", p.read_text(encoding="utf-8", errors="replace"), re.M)
    return names


def problems(model: Any, census: Optional[Dict[str, Any]], tests: List[str]) -> List[str]:
    if not isinstance(model, dict) or not isinstance(model.get("boundaries"), list) or not model["boundaries"]:
        return [f"the threat model holds no boundary, so the check {NOTHING}"]
    planned = model.get("partitions_planned") or {}
    out: List[str] = []
    seen = set()
    for b in model["boundaries"]:
        bid = str(b.get("id") or "?")
        if bid in seen:
            out.append(f"{bid}: a boundary is written twice")
        seen.add(bid)
        ac = b.get("attack_census") if isinstance(b.get("attack_census"), dict) else None
        if ac is None:
            out.append(f"{bid}: names no attack-census partition and no legs, and does not say untested")
            continue
        part, legs = ac.get("partition"), ac.get("legs")
        if part not in planned:
            out.append(f"{bid}: the partition {part!r} is not one the plan names")
        rows = _census_rows(census, str(part))
        if legs == UNTESTED:
            if rows and not str(ac.get("untested_because") or "").strip():
                out.append(f"{bid}: says untested, but {part} now holds {len(rows)} leg(s): cite the legs that test "
                           "it, or say in untested_because why none does")
        elif isinstance(legs, list) and legs and all(isinstance(x, str) for x in legs):
            if rows is None:
                out.append(f"{bid}: cites {len(legs)} leg(s) of {part}, which the attack census does not hold yet: a "
                           "leg is cited only once its row exists")
            else:
                gone = [x for x in legs if x not in rows]
                if gone:
                    out.append(f"{bid}: the leg(s) {', '.join(gone)} are not rows of {part}")
        else:
            out.append(f"{bid}: legs must be the row ids of {part}, or the word {UNTESTED!r}")
        for g in b.get("guards") or []:
            if not any(t.startswith(g) for t in tests):
                out.append(f"{bid}: the guard {g!r} names no test in integration_tests")
        for c in b.get("crosswalk") or []:
            if CLAIMS.search(str(c)):
                out.append(f"{bid}: the crosswalk {c!r} claims conformity; a mapping is not conformity")
    return out


SEEN_RED_IN = ("PROTOCOL_ATTACKS", "MIGRATION_ATTACKS")


def census_problems(model: Any, census: Any, tests: List[str], root: pathlib.Path = ROOT) -> List[str]:
    """Every way a CLOSED attack census is not whole ([] for one that does not say it is closed: problems() reads it)."""
    if not isinstance(census, dict) or not isinstance(census.get("closed"), dict):
        return []
    parts = census.get("partitions") if isinstance(census.get("partitions"), dict) else {}
    planned = set((model or {}).get("partitions_planned") or {})
    out = [f"the closed census holds no {p}, which the plan names" for p in sorted(planned - set(parts))]
    out += [f"the census holds {p}, which the plan does not name" for p in sorted(set(parts) - planned)]
    cited = {x for b in (model or {}).get("boundaries") or [] if isinstance((b.get("attack_census") or {}).get("legs"), list)
             for x in b["attack_census"]["legs"]}
    seen, names = set(), set(tests)
    for p, part in parts.items():
        rows = part.get("rows") if isinstance(part, dict) else None
        if not isinstance(rows, list) or not rows:
            out.append(f"{p} holds no row")
            continue
        for r in rows:
            rid = str(r.get("id") or "?")
            if rid in seen:
                out.append(f"{rid}: written twice")
            seen.add(rid)
            lacks = [k for k in ("id", "boundary", "attack", "held", "driven_by") if not str(r.get(k) or "").strip()]
            if lacks:
                out.append(f"{rid}: says no {', '.join(lacks)}")
                continue
            if not any(t.startswith(r["driven_by"]) for t in names):
                out.append(f"{rid}: its guard {r['driven_by']!r} names no test in integration_tests")
            red = r.get("seen_red")
            if p in SEEN_RED_IN:
                if not isinstance(red, dict):
                    out.append(f"{rid}: no test is named that went red with its protection taken out")
                elif rid not in cited:
                    out.append(f"{rid}: no boundary of the threat model cites it")
            if isinstance(red, dict):
                if red.get("test") not in names or not str(red.get("test")).startswith(r["driven_by"]):
                    out.append(f"{rid}: the test seen red ({red.get('test')!r}) is not a test of its guard")
                if not (root / str(red.get("protection") or "?")).is_file():
                    out.append(f"{rid}: its protection {red.get('protection')!r} is not a file of the tree")
    out += [f"{f.name} is a second attack census" for f in sorted((root / "docs").glob("*_ATTACKS.json"))]
    return out


def main(argv: Optional[List[str]] = None) -> int:
    try:
        model = json.loads((ROOT / MODEL).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        print(f"threat model: REFUSED - {MODEL} could not be read ({exc.__class__.__name__}): {NOTHING}")
        return 2
    try:
        census = json.loads((ROOT / str(model.get("census"))).read_text(encoding="utf-8"))
    except (OSError, ValueError, TypeError):
        census = None
    names = _test_names(ROOT)
    found = problems(model, census, names)
    if not (found and found[0].endswith(NOTHING)):
        found += census_problems(model, census, names)
    if found and found[0].endswith(NOTHING):
        print("threat model: REFUSED - " + found[0])
        return 2
    if found:
        print("threat model: FAIL")
        for p in found:
            print("  " + p)
        return 1
    tested = sum(1 for b in model["boundaries"] if b["attack_census"]["legs"] != UNTESTED)
    if isinstance((census or {}).get("closed"), dict):
        n = {p: len(v["rows"]) for p, v in census["partitions"].items()}
        print(f"attack census: closed - {sum(n.values())} attacks in {len(n)} partitions, each naming a guard that exists")
    print(f"threat model: ok - {len(model['boundaries'])} trust boundaries; {tested} cite attack-census legs, "
          f"{len(model['boundaries']) - tested} say untested" + ("" if census else
                                                                 " (the attack census is not built yet: G07 first)"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
