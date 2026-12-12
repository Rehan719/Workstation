"""W2010 (P7.10 clause 3; merged round G07, absorbing N06) - THE LOOP'S ROUND PACKAGE, in the session's round format,
for the chain to land as it lands a builder's. The product never lands it.

build(...) writes one folder per commission under data/jobs/loop_packages/<commission id>/ (the job store's folder; the
retention register names it):
  w<N>_apply.py      a standalone script (the standard library only) the chain runs at the root of a FRESH copy of the
                     tree: it checks every anchor first (each must occur once, or nothing is written), then applies the
                     candidate's edits, then PART 2 - the guard appended to integration_tests/test_mvp_spine.py and the
                     blinds file written. A second run is REFUSED (the guard is already there) and writes nothing.
  guard.py           the guard's source (part 2's text, kept apart for reading)
  blinds_w<N>.py     the blinds (scripts/round_tools/blinds.py's BLINDS)
  notes.md           what the commission asked, the verifier's checks, the reviewer's attacks (driven or not, why)
  message.txt        the commit message the chain uses, its last lines left for the chain's own attribution
  k_line.txt         the K line: the -k selection that runs the guard and its blinds (pytest -k and blinds.py -k)
  close_notes.json   the rows the package closes or registers, each with its tier (and its batch when low)
  package.json       the manifest: the commission, N, the verifier's verdict, the reviewer's recommendation, how many
                     of the chain's reviews it still needs, every file's SHA-256, landed: false
N is the next free number of the loop's reserved band W2950-W2999 (P7.11's CONSOLIDATED reservation of 2900-2999, less
the W2900-W2917 the MCP rounds took: S/plan/g07.notes.md). Nothing here runs git, commits, pushes or merges; the
package says which reviews it still needs (two for children, care, isolation, money, religious release) and that the
loop's own review counts as none of them."""
from __future__ import annotations

import hashlib
import json
import pathlib
import re
from typing import Any, Dict, List, Optional

BAND = (2950, 2999)
NUMBER = re.compile(r"\bW(29[5-9]\d)\b")


class Refused(ValueError):
    """A package that will not be written, with the reason; nothing was written."""


def _sha(b: Any) -> str:
    return hashlib.sha256(b if isinstance(b, bytes) else str(b).encode("utf-8")).hexdigest()


def packages_dir() -> pathlib.Path:
    from agentic_core.organism import jobs
    return jobs.jobs_dir() / "loop_packages"


def taken(root: Optional[pathlib.Path] = None) -> set:
    """The band's numbers already used: in the register, the plan, the spine and the packages written."""
    from agentic_core.sandbox import runner
    root = pathlib.Path(root or runner.TREE)
    used: set = set()
    for rel in ("docs/FOLLOWUPS.json", "docs/FABLE_DELIVERY_PROMPT.md", "integration_tests/test_mvp_spine.py"):
        try:
            used |= {int(n) for n in NUMBER.findall((root / rel).read_text(encoding="utf-8", errors="replace"))}
        except OSError:
            pass
    d = packages_dir()
    for m in (d.glob("*/package.json") if d.is_dir() else []):
        try:
            used.add(int(json.loads(m.read_text(encoding="utf-8"))["number"]))
        except (OSError, ValueError, KeyError, TypeError):
            pass
    return used


def next_number(root: Optional[pathlib.Path] = None) -> int:
    used = taken(root)
    for n in range(BAND[0], BAND[1] + 1):
        if n not in used:
            return n
    raise Refused("the loop's band W2950-W2999 is used up: the Owner names a new band")


_APPLY = '''"""W{n} - the loop's package for commission {cid}, applied by the chain (never by the product).
Run at the root of a FRESH copy of the tree: python w{n}_apply.py
Every anchor is checked first (each must occur exactly once), then the edits, then part 2 (the guard and the blinds).
A second run is refused and writes nothing."""
import json
import pathlib
import sys

EDITS = json.loads({edits!r})
GUARD = json.loads({guard!r})
GUARD_NAME = {gname!r}
BLINDS_PATH = {bpath!r}
BLINDS = json.loads({btext!r})
SPINE = "integration_tests/test_mvp_spine.py"


def main(root="."):
    root = pathlib.Path(root)
    spine = root / SPINE
    held = spine.read_text(encoding="utf-8") if spine.is_file() else ""
    if "def " + GUARD_NAME + "(" in held or (root / BLINDS_PATH).exists():
        print("REFUSED - this package is already applied here (its guard or its blinds file is present); nothing written")
        return 2
    planned = {{}}
    for e in EDITS:
        p = root / e["file"]
        text = planned.get(e["file"]) if e["file"] in planned else (p.read_text(encoding="utf-8") if p.is_file() else None)
        if e["anchor"] == "":
            if text is not None:
                print("REFUSED - " + e["file"] + " exists and an edit with no anchor makes it new; nothing written")
                return 2
            planned[e["file"]] = e["replacement"]
            continue
        if text is None or text.count(e["anchor"]) != 1:
            print("REFUSED - an anchor in " + e["file"] + " does not occur exactly once; nothing written")
            return 2
        planned[e["file"]] = text.replace(e["anchor"], e["replacement"])
    for rel, text in planned.items():
        q = root / rel
        q.parent.mkdir(parents=True, exist_ok=True)
        q.write_bytes(text.encode("utf-8"))
    spine.parent.mkdir(parents=True, exist_ok=True)
    held = spine.read_text(encoding="utf-8") if spine.is_file() else ""
    spine.write_bytes((held + ("" if held.endswith("\\n") or not held else "\\n") + "\\n" + GUARD).encode("utf-8"))
    (root / BLINDS_PATH).write_bytes(BLINDS.encode("utf-8"))
    print("APPLIED w{n}: " + str(len(planned)) + " file(s), the guard " + GUARD_NAME + " and " + BLINDS_PATH)
    return 0


if __name__ == "__main__":
    sys.exit(main(*(sys.argv[1:2])))
'''


def build(*, commission: Dict[str, Any], candidate: Dict[str, Any], guard_source: str, guard_name: str,
          blinds_text: str, verification: Dict[str, Any], review: Dict[str, Any],
          rows: Optional[List[Dict[str, Any]]] = None, number: Optional[int] = None,
          root: Optional[pathlib.Path] = None) -> Dict[str, Any]:
    """Write the package (see the module) and return its manifest. Refused for a candidate that is not anchored edits,
    a guard the source does not define, or a package already written for the commission."""
    cid = str(commission.get("id") or "")
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", cid):
        raise Refused("the package names no commission")
    if not isinstance(candidate, dict) or candidate.get("format") != "edits" or not candidate.get("edits"):
        raise Refused("a package carries anchored edits (the session's apply format), not a diff")
    if f"def {guard_name}(" not in guard_source or not re.fullmatch(r"test_w\d+[a-z]?_\w+", guard_name):
        raise Refused("the guard's source does not define the guard it names")
    n = int(number or next_number(root))
    if not BAND[0] <= n <= BAND[1]:
        raise Refused("a loop package's number lies in the band W2950-W2999")
    d = packages_dir() / cid
    if (d / "package.json").exists():
        raise Refused(f"a package for {cid} is already written; a new one is a new commission")
    edits = [{"file": e["file"], "anchor": e["anchor"], "replacement": e["replacement"]} for e in candidate["edits"]]
    bpath = f"blinds_w{n}.py"
    prefix = re.match(r"(test_w\d+[a-z]?_)", guard_name).group(1)
    weight = review.get("weight")
    findings = list(review.get("findings") or [])
    checks = verification.get("checks") or []
    files: Dict[str, str] = {
        f"w{n}_apply.py": _APPLY.format(n=n, cid=cid, edits=json.dumps(edits, ensure_ascii=False),
                                        guard=json.dumps(guard_source, ensure_ascii=False), gname=guard_name,
                                        bpath=bpath, btext=json.dumps(blinds_text, ensure_ascii=False)),
        "guard.py": guard_source,
        bpath: blinds_text,
        "k_line.txt": f"-k {prefix}\n",
        "notes.md": "\n".join(
            [f"# W{n}: the loop's package for commission {cid}", "",
             f"Asked: {str((commission.get('need') or {}).get('what') or '')[:400]}", "",
             "## The verifier's checks (met, unmet or not assessed)"] +
            [f"- {c['check']}: {c['state']} ({c['basis']})" for c in checks] +
            ["", "## The loop reviewer's attacks (a recommendation only; it counts as none of the chain's reviews)"] +
            [f"- {a['id']}: {a['state']}" + (f" - found: {'; '.join(a.get('found') or []) or 'nothing'}"
                                              if a["state"] == "driven" else f" - {a.get('reason')}")
             for a in review.get("attacks") or []] +
            ["", f"Reviews the chain still needs: {review.get('reviews_needed')} (weight {weight}), and the Owner's "
                 "decision. Nothing here was landed by the product."]) + "\n",
        "message.txt": (f"W{n}: {str((commission.get('need') or {}).get('what') or 'the commission')[:60]} "
                        f"(the loop's package for {cid})\n\nVerifier: {verification.get('verdict')}. Loop reviewer: "
                        f"{review.get('recommendation')} ({len(findings)} finding(s)); it counts as none of the "
                        f"chain's {review.get('reviews_needed')} review(s).\n"),
        "close_notes.json": json.dumps({"commission": cid, "rows": rows or []}, indent=1, ensure_ascii=False) + "\n",
    }
    ready = verification.get("verdict") == "met" and not findings
    manifest = {"commission": cid, "number": n, "files": {k: _sha(v) for k, v in sorted(files.items())},
                "verification": verification.get("verdict"), "review": review.get("recommendation"),
                "findings": findings, "reviews_needed": review.get("reviews_needed"), "loop_review_counts": False,
                "ready_for_the_chain": ready, "landed": False,
                "said": ("the chain lands a package only after its own guard, blinds, session reviews and CI and the "
                         "Owner's decision; the product never runs git, commits, pushes or merges")}
    d.mkdir(parents=True, exist_ok=False)
    for k, v in files.items():
        (d / k).write_bytes(v.encode("utf-8"))
    (d / "package.json").write_bytes((json.dumps(manifest, indent=1, ensure_ascii=False) + "\n").encode("utf-8"))
    return dict(manifest, folder=str(d))
