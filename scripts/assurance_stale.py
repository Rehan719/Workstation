"""W2814 (V13, P13.14; merged round G43) - REQUALIFICATION BY STALENESS: a changed file makes its slices' evidence stale.

    python scripts/assurance_stale.py map FILE [FILE ...]          # the slices each file touches (the table's reading)
    python scripts/assurance_stale.py mark --base COMMIT [--head REV] --by W####   # append a mark per product file
    python scripts/assurance_stale.py show [--commit COMMIT]       # the stale slices, for one evidence commit or all
    python scripts/assurance_stale.py --check                      # exit 1: the chain broken, a mark not whole

After the final audit, ANY product edit (a found-defect fix) marks the slices it touches stale, to be re-assessed
before any public release. The table is docs/AUDIT_STALENESS.json (its order: not product, no slice; a rule; a slice's
own router modules and page folders of docs/AUDIT_SLICES.json; else EVERY slice, fail closed). The marks are
docs/assurance/STALE_MARKS.json, appended and never edited, each with the sha256 of the mark before it. Gate D
(scripts/audit_gates.py gates) reads them: a configuration whose run measured a commit a mark names as its evidence
commit is not qualified, with the slices and the files. A new audit run on a later commit is the re-assessment.

NO SCHEDULED JOB (P13.14): a person runs `mark`; nothing here runs on a timer, sets a switch, sends anything, or reads
a calibration or holdout answer.
"""
from __future__ import annotations

import argparse
import datetime
import fnmatch
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

ROOT = Path(__file__).resolve().parents[1]
TABLE = ROOT / "docs" / "AUDIT_STALENESS.json"
SLICES = ROOT / "docs" / "AUDIT_SLICES.json"
MARKS = ROOT / "docs" / "assurance" / "STALE_MARKS.json"
GENESIS = "0" * 64
EVERY = "every"
MARK_KEYS = ("seq", "evidence_commit", "changed_commit", "file", "slices", "marked_on", "by", "prev")
_COMMIT = re.compile(r"^[0-9a-f]{40}$")
_BY = re.compile(r"^(?:W\d{3,5}|G\d{2}|the Owner)$")


def _read(path: Path) -> Dict[str, Any]:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _canon(x: Any) -> bytes:
    return json.dumps(x, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8")


def mark_digest(m: Dict[str, Any]) -> str:
    return hashlib.sha256(_canon(m)).hexdigest()


def _module_file(module: str) -> List[str]:
    base = module.replace(".", "/")
    return [base + ".py", base + "/"]


def slices_for(path: str, table: Optional[Dict[str, Any]] = None, slices: Optional[Dict[str, Any]] = None) -> Any:
    """[] for a file that is not product; EVERY or a sorted list of slice ids otherwise (fail closed: a product file
    nothing names marks every slice)."""
    table = _read(TABLE) if table is None else table
    slices = _read(SLICES) if slices is None else slices
    p = str(path).replace("\\", "/")
    p = p[2:] if p.startswith("./") else p
    product = table.get("product") or []
    if not any(p == x or (x.endswith("/") and p.startswith(x)) for x in product):
        return []
    for rule in table.get("rules") or []:
        if fnmatch.fnmatch(p, rule["glob"]):
            return EVERY if rule["slices"] == EVERY else sorted(rule["slices"])
    hit = set()
    root = str(table.get("pages_root") or "")
    for s in slices.get("slices") or []:
        for mod in s.get("modules") or []:
            f, d = _module_file(mod)
            if p == f or p.startswith(d):
                hit.add(s["id"])
        for pg in s.get("pages") or []:
            if pg == "inline":
                continue
            folder = root + pg[2:] + "/" if pg.startswith("./") else root + pg + "/"
            rest = p[len(folder):] if p.startswith(folder) else None
            #  './pages' holds the files directly in pages/, not its subfolders (each a slice's own)
            if rest is not None and (pg != "./pages" or "/" not in rest):
                hit.add(s["id"])
    return sorted(hit) if hit else EVERY


def load(path: Path = MARKS) -> Dict[str, Any]:
    return _read(path)


def check(doc: Dict[str, Any]) -> List[str]:
    out, prev = [], GENESIS
    for i, m in enumerate(doc.get("marks") or []):
        if not isinstance(m, dict) or tuple(sorted(m)) != tuple(sorted(MARK_KEYS)):
            out.append(f"mark {i}: not exactly {', '.join(MARK_KEYS)}")
            continue
        if m["seq"] != i:
            out.append(f"mark {i}: its seq is {m['seq']}")
        if m["prev"] != prev:
            out.append(f"mark {i}: the chain is broken (prev is not the digest of the mark before it)")
        if not (_COMMIT.match(str(m["evidence_commit"])) and _COMMIT.match(str(m["changed_commit"]))):
            out.append(f"mark {i}: a commit is not a full commit id")
        if not (m["slices"] == EVERY or (isinstance(m["slices"], list) and m["slices"])):
            out.append(f"mark {i}: names no slice")
        if not _BY.match(str(m["by"])):
            out.append(f"mark {i}: by is not a round or the Owner")
        prev = mark_digest(m)
    return out


def append(doc: Dict[str, Any], evidence_commit: str, changed_commit: str, file: str, slices: Any, by: str,
           on: Optional[str] = None) -> Dict[str, Any]:
    marks = doc.setdefault("marks", [])
    prev = mark_digest(marks[-1]) if marks else GENESIS
    m = {"seq": len(marks), "evidence_commit": evidence_commit, "changed_commit": changed_commit, "file": file,
         "slices": slices, "marked_on": on or datetime.date.today().isoformat(), "by": by, "prev": prev}
    marks.append(m)
    return m


def stale(doc: Dict[str, Any], commit: Optional[str] = None,
          all_slices: Optional[List[str]] = None) -> Dict[str, List[Dict[str, Any]]]:
    """{slice: [marks]} for the marks whose evidence commit is `commit` (every mark when None); EVERY expands to the
    slices given (or stays under "every")."""
    out: Dict[str, List[Dict[str, Any]]] = {}
    for m in doc.get("marks") or []:
        if commit is not None and m.get("evidence_commit") != commit:
            continue
        names = (all_slices or [EVERY]) if m.get("slices") == EVERY else list(m.get("slices") or [])
        for s in names:
            out.setdefault(s, []).append(m)
    return out


def stale_refusals(commit: Optional[str], declared: List[str], doc: Optional[Dict[str, Any]] = None) -> List[str]:
    """Gate D's reasons (P13.14 ACCEPT 2): each declared slice whose evidence on `commit` a mark makes stale. A marks
    file that cannot be read whole refuses (fail closed)."""
    try:
        doc = load() if doc is None else doc
        broken = check(doc)
    except (OSError, ValueError) as exc:
        return [f"the stale marks could not be read whole ({exc.__class__.__name__}): no slice is taken as current"]
    if broken:
        return ["the stale marks are not whole: " + broken[0]]
    got = stale(doc, str(commit or ""), list(declared))
    return [f"the evidence of slice {s} on {str(commit)[:12]} is stale: "
            + ", ".join(sorted({f"{m['file']} changed in {m['changed_commit'][:12]} (mark {m['seq']})"
                                for m in got[s]}))
            + "; it is re-assessed before any public release" for s in declared if s in got]


def changed_files(base: str, head: str = "HEAD", repo: Path = ROOT) -> List[str]:
    r = subprocess.run(["git", "diff", "--name-only", f"{base}..{head}"], cwd=repo, capture_output=True, text=True,
                       timeout=120)
    if r.returncode != 0:
        raise ValueError(f"git could not read the diff {base[:12]}..{head}")
    return [x for x in r.stdout.split("\n") if x.strip()]


def _rev(rev: str, repo: Path = ROOT) -> str:
    r = subprocess.run(["git", "rev-parse", "--verify", "--quiet", f"{rev}^{{commit}}"], cwd=repo,
                       capture_output=True, text=True, timeout=60)
    if r.returncode != 0 or not _COMMIT.match(r.stdout.strip()):
        raise ValueError(f"{rev} is not a commit of this repository")
    return r.stdout.strip()


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="staleness marks after any product change (W2814)")
    ap.add_argument("cmd", nargs="?", default="check", choices=["map", "mark", "show", "check"])
    ap.add_argument("files", nargs="*")
    ap.add_argument("--base")
    ap.add_argument("--head", default="HEAD")
    ap.add_argument("--by")
    ap.add_argument("--commit")
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args(argv)
    try:
        if a.check or a.cmd == "check":
            doc = load()
            bad = check(doc)
            for b in bad:
                print(f"PROBLEM - {b}")
            print("ok" if not bad else f"{len(bad)} problem(s)")
            return 1 if bad else 0
        if a.cmd == "map":
            if not a.files:
                print("examined nothing: no file was named")
                return 2
            print(json.dumps({f: slices_for(f) for f in a.files}, indent=1))
            return 0
        if a.cmd == "show":
            print(json.dumps({k: [m["seq"] for m in v] for k, v in stale(load(), a.commit).items()}, indent=1))
            return 0
        if not (a.base and a.by and _BY.match(a.by)):
            print("REFUSED: mark needs --base COMMIT and --by (a round, W#### or G##, or the Owner)")
            return 2
        base, head = _rev(a.base), _rev(a.head)
        files = changed_files(base, head)
        doc = load()
        n = 0
        for f in files:
            sl = slices_for(f)
            if sl:
                append(doc, base, head, f, sl, a.by)
                n += 1
        if n:
            MARKS.write_text(json.dumps(doc, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
        print(f"{len(files)} file(s) changed; {n} product file(s) marked their slices stale")
        return 0
    except ValueError as exc:
        print(f"REFUSED: {exc}")
        return 2


if __name__ == "__main__":
    sys.exit(main())
