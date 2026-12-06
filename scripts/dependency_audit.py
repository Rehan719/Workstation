"""W2706 - the workspace lock's npm audit, recorded and checked offline.

  python scripts/dependency_audit.py --write   (online) runs `npm audit --json` on the workspace root's lock (the
        workspace root, apps/workstation-superapp and packages/*), and writes docs/DEPENDENCY_AUDIT.json and the table
        in docs/DEPENDENCY_AUDIT.md. What a person wrote about an entry (what was done, whether its code is reachable,
        why it remains) is kept for the same package; a package that has left the audit is marked fixed with the
        versions the lock now holds. --audit-json FILE reads a saved `npm audit --json` instead of running npm.
  python scripts/dependency_audit.py --check   (offline: no network, no npm) reads the record and the lock, and exits
        1 when the lock is not the one the record audited (its packages and versions), when an open advisory has no
        recorded reason (a critical or high one in a runtime package above all), when an open entry's package is
        no longer in the lock or the lock no longer agrees on whether it is runtime, when the record holds fewer
        entries than its first audit counted, when a fixed advisory's vulnerable
        range holds a version the lock installs again, or when the md table is not the record's; exit 2 when it
        examined nothing (no record, an empty record, or a lock with no packages).

"Runtime" is the lock's own word: an installed package the lock does not mark dev (a production dependency of the
root or a workspace). Whether the built pages carry its code is said separately ("imported"), since a production
dependency nothing imports is installed by `npm ci` but is not in the bundle. The server image runs no Node.
The record is written in its own shape: json.dumps(record, indent=1, ensure_ascii=False) + a newline."""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import os
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
RECORD = "docs/DEPENDENCY_AUDIT.json"
MD = "docs/DEPENDENCY_AUDIT.md"
LOCK = "package-lock.json"
BEGIN = "<!-- dependency_audit:table (written by scripts/dependency_audit.py --write; do not edit by hand) -->"
END = "<!-- /dependency_audit:table -->"
SEVERITIES = ("critical", "high", "moderate", "low", "info")
NOTHING = "examined nothing"
#  the words a person writes for an entry, kept across --write for the same package (fix_said: what a person found
#  when npm's own fixAvailable claim does not hold)
HUMAN = ("done", "reachable", "reason", "fix_said")
#  the workspaces whose code the pages are built from: their imports name what the bundle can carry
PAGE_SOURCES = ("apps/workstation-superapp/src", "packages/shared", "packages/ui/src")
_IMPORT = re.compile(r"""(?:\bfrom\s+|\bimport\s*\(\s*|\bimport\s+|\brequire\s*\(\s*)['"]([^'"./][^'"]*)['"]""")


class Refused(Exception):
    pass


# ---- versions and ranges (npm's semver, enough for an advisory's range) -----------------------------------------

def _ver(v: str):
    m = re.match(r"^\s*v?(\d+)(?:\.(\d+|x|\*))?(?:\.(\d+|x|\*))?(?:-([0-9A-Za-z.-]+))?(?:\+\S*)?\s*$", v or "")
    if not m:
        raise Refused(f"not a version: {v!r}")
    nums = [int(x) if x and x.isdigit() else 0 for x in m.group(1, 2, 3)]
    pre = m.group(4)
    #  a release sorts after every prerelease of it
    pre_key = (1,) if not pre else (0,) + tuple((0, int(p), "") if p.isdigit() else (1, 0, p) for p in pre.split("."))
    return (nums[0], nums[1], nums[2], pre_key)


def _cmp_ok(version, op: str, bound: str) -> bool:
    b = _ver(bound)
    return {"<": version < b, "<=": version <= b, ">": version > b, ">=": version >= b, "=": version == b,
            "": version == b}[op]


def in_range(version: str, rng: str) -> bool:
    """Whether `version` lies in the npm range `rng` (comparators, hyphen ranges and ||)."""
    v = _ver(version)
    for alt in (rng or "").split("||"):
        alt = alt.strip()
        if alt in ("", "*"):
            return True
        hy = re.match(r"^(\S+)\s+-\s+(\S+)$", alt)
        if hy:
            if _cmp_ok(v, ">=", hy.group(1)) and _cmp_ok(v, "<=", hy.group(2)):
                return True
            continue
        parts = re.findall(r"(<=|>=|<|>|=)?\s*([0-9][^\s<>=]*)", alt)
        if parts and all(_cmp_ok(v, op, b) for op, b in parts):
            return True
    return False


# ---- the lock ------------------------------------------------------------------------------------------------------

def read_lock(path: pathlib.Path) -> dict:
    try:
        lock = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        raise Refused(f"the lock could not be read ({path.name}: {e.__class__.__name__}), so it {NOTHING}")
    pkgs = lock.get("packages") or {}
    if not any(k.startswith("node_modules/") for k in pkgs):
        raise Refused(f"the lock lists no installed package, so the check {NOTHING}")
    return pkgs


def fingerprint(pkgs: dict) -> str:
    """The lock as installed: every package path and version (line endings and key order do not count)."""
    lines = sorted(f"{k}@{e.get('version', '')}" for k, e in pkgs.items() if k and not e.get("link"))
    return hashlib.sha256("\n".join(lines).encode("utf-8")).hexdigest()


def _name_of(path: str) -> str:
    return path.rsplit("node_modules/", 1)[-1]


def nodes_of(pkgs: dict, name: str) -> list:
    return sorted(k for k in pkgs if k.startswith("node_modules/") and _name_of(k) == name)


def _parent(path: str) -> str:
    i = path.rfind("/node_modules/")
    return path[:i] if i >= 0 else ""


def _resolve(pkgs: dict, frm: str, name: str):
    p = frm
    while True:
        cand = f"{p}/node_modules/{name}" if p else f"node_modules/{name}"
        if cand in pkgs:
            e = pkgs[cand]
            return e.get("resolved") if e.get("link") else cand
        if not p:
            return None
        p = _parent(p) if "/node_modules/" in p else ""


def chains(pkgs: dict) -> dict:
    """The shortest dependency chain from the root or a workspace to each installed package."""
    roots = [""] + [k for k, e in pkgs.items() if k and not k.startswith("node_modules/") and not e.get("link")]
    seen = {r: [r or "(root)"] for r in roots}
    queue = list(roots)
    while queue:
        cur = queue.pop(0)
        e = pkgs.get(cur, {})
        deps = {}
        for key in ("dependencies", "optionalDependencies") + (("devDependencies",) if cur in roots else ()):
            deps.update(e.get(key) or {})
        for dep in sorted(deps):
            to = _resolve(pkgs, cur, dep)
            if to and to not in seen and to in pkgs:
                seen[to] = seen[cur] + [_name_of(to) if to.startswith("node_modules/") or "/node_modules/" in to
                                        else to]
                queue.append(to)
    return seen


def imported_by_pages(root: pathlib.Path, pkgs: dict) -> set:
    """Packages whose code the pages can carry: what the pages' sources import (tests left out), and the
    production dependencies of those, as the lock resolves them. A wider set than the bundle (a Node-only
    adapter of a package the pages import is counted), never a narrower one."""
    names = set()
    for rel in PAGE_SOURCES:
        base = root / rel
        if not base.is_dir():
            continue
        for p in base.rglob("*"):
            if p.suffix not in (".ts", ".tsx", ".js", ".jsx", ".mjs") or "node_modules" in p.parts:
                continue
            if re.search(r"\.(test|spec)\.[jt]sx?$", p.name) or "__tests__" in p.parts:
                continue
            for spec in _IMPORT.findall(p.read_text(encoding="utf-8", errors="replace")):
                parts = spec.split("/")
                names.add("/".join(parts[:2]) if spec.startswith("@") else parts[0])
    start = [f"node_modules/{n}" for n in sorted(names) if f"node_modules/{n}" in pkgs]
    seen, queue = set(), list(start)
    while queue:
        cur = queue.pop()
        if cur in seen:
            continue
        seen.add(cur)
        e = pkgs.get(cur, {})
        if e.get("link"):
            continue
        for dep in sorted({**(e.get("dependencies") or {}), **(e.get("optionalDependencies") or {})}):
            to = _resolve(pkgs, cur, dep)
            if to and to in pkgs:
                queue.append(to)
    return {_name_of(k) for k in seen}


# ---- the audit -> the record -----------------------------------------------------------------------------------

def _fix_words(fa) -> str:
    if fa is True:
        return "yes, within the declared ranges (npm audit fix, without --force)"
    if isinstance(fa, dict):
        major = " (a major version: breaking)" if fa.get("isSemVerMajor") else ""
        return f"only through {fa.get('name')}@{fa.get('version')}{major}"
    return "none published"


def build(audit: dict, pkgs: dict, root: pathlib.Path, prev: dict | None, today: str, source: str) -> dict:
    vulns = audit.get("vulnerabilities")
    meta = (audit.get("metadata") or {}).get("vulnerabilities")
    if not isinstance(vulns, dict) or not isinstance(meta, dict):
        raise Refused(f"the audit's answer holds no vulnerabilities table, so it {NOTHING}")
    ch = chains(pkgs)
    pages = imported_by_pages(root, pkgs)
    old = {e["package"]: e for e in (prev or {}).get("entries", [])}
    entries = []
    for name in sorted(vulns):
        v = vulns[name]
        nodes = [n for n in v.get("nodes", []) if n in pkgs] or nodes_of(pkgs, name)
        own = [{"id": (x.get("url") or "").rsplit("/", 1)[-1] or str(x.get("source")), "severity": x.get("severity"),
                "range": x.get("range"), "title": x.get("title"), "url": x.get("url")}
               for x in v.get("via", []) if isinstance(x, dict)]
        through = sorted({x for x in v.get("via", []) if isinstance(x, str)})
        runtime = any(not pkgs.get(n, {}).get("dev") for n in nodes)
        #  the path shown is a runtime node's when there is one: that is the one that matters
        first = next((n for n in nodes if not pkgs.get(n, {}).get("dev")), nodes[0] if nodes else "")
        e = {"package": name, "severity": v.get("severity"), "status": "open",
             "runtime": runtime, "imported": name in pages,
             "kind": ("in the pages' imports (shipped in the built pages, or a dependency of a package they import)"
                      if name in pages else
                      "runtime: a production dependency nothing in the pages imports (installed by npm ci, not in "
                      "the built pages)" if runtime else "development only (build, test)"),
             "path": " > ".join(ch.get(first, [first])) if first else "",
             "installed": {n: pkgs[n].get("version") for n in nodes},
             "advisories": sorted(own, key=lambda a: (SEVERITIES.index(a["severity"]) if a["severity"] in SEVERITIES
                                                      else 9, a["id"])),
             "through": through, "fix": _fix_words(v.get("fixAvailable"))}
        for k in HUMAN:
            e[k] = (old.get(name) or {}).get(k, "")
        entries.append(e)
    now = {e["package"] for e in entries}
    for name, o in sorted(old.items()):
        if name in now:
            continue
        f = dict(o)
        f["status"] = "fixed"
        f.setdefault("fixed_on", today)
        if o.get("status") == "open":
            f["fixed_on"] = today
        f["installed"] = {n: pkgs[n].get("version") for n in nodes_of(pkgs, name)}
        entries.append(f)
    entries.sort(key=lambda e: (e["status"] != "open", SEVERITIES.index(e["severity"]) if e["severity"] in SEVERITIES
                                else 9, e["package"]))
    counts = {k: int(meta.get(k, 0)) for k in SEVERITIES[::-1]} | {"total": int(meta.get("total", 0))}
    record = {
        "about": ("The workspace lock's npm audit (the root package-lock.json: the workspace root, "
                  "apps/workstation-superapp and packages/*). Written by scripts/dependency_audit.py --write (online); "
                  "--check reads it and the lock offline. runtime: a package the lock does not mark dev; imported: the "
                  "pages' sources import it, or a package they import depends on it."),
        "audited_on": today,
        "source": source,
        "lock_fingerprint": fingerprint(pkgs),
        "first_audit": (prev or {}).get("first_audit") or {"on": today, "counts": counts},
        "counts": counts,
        "entries": entries,
    }
    for k in ("owner_report",):
        if (prev or {}).get(k):
            record[k] = prev[k]
    return record


def dumps(record: dict) -> str:
    return json.dumps(record, indent=1, ensure_ascii=False) + "\n"


def _cell(s) -> str:
    return " ".join(str(s or "").split()).replace("|", "\\|")


def table(record: dict) -> str:
    c = record["counts"]
    f = record["first_audit"]["counts"]
    lines = [BEGIN, "",
             f"Audited on {record['audited_on']} ({_cell(record['source'])}). First audit ({record['first_audit']['on']}): "
             f"{f['total']} vulnerable packages ({f['critical']} critical, {f['high']} high, {f['moderate']} moderate, "
             f"{f['low']} low). Now: {c['total']} ({c['critical']} critical, {c['high']} high, {c['moderate']} "
             f"moderate, {c['low']} low).", "",
             "| Package | Severity | Status | Runtime or development | Path | Advisories | Fix available | Reachable in "
             "how we use it | Done, or why it remains |",
             "|---|---|---|---|---|---|---|---|---|"]
    for e in record["entries"]:
        adv = "; ".join(f"{a['id']} ({a['severity']}, {a['range']})" for a in e.get("advisories", []))
        if e.get("through"):
            adv = (adv + "; " if adv else "") + "through " + ", ".join(e["through"])
        installed = ", ".join(sorted(set(v for v in e.get("installed", {}).values() if v)))
        fix = e["fix"] + (f" ({e['fix_said']})" if e.get("fix_said") else "")
        status = e["status"] + (f" ({e['fixed_on']})" if e["status"] == "fixed" and e.get("fixed_on") else "")
        what = e.get("done") if e["status"] == "fixed" else e.get("reason")
        lines.append("| " + " | ".join(_cell(x) for x in (
            f"{e['package']} {installed}".strip(), e["severity"], status, e["kind"], e["path"], adv, fix,
            e.get("reachable"), what)) + " |")
    lines += ["", END]
    return "\n".join(lines)


def put_table(md_text: str, record: dict) -> str:
    if md_text.count(BEGIN) != 1 or md_text.count(END) != 1:
        raise Refused(f"{MD} does not hold the table's two markers once each")
    head, rest = md_text.split(BEGIN, 1)
    _, tail = rest.split(END, 1)
    nl = "\r\n" if "\r\n" in md_text else "\n"
    return head + table(record).replace("\n", nl) + tail


# ---- the check ---------------------------------------------------------------------------------------------------

def problems(record: dict, pkgs: dict, md_text: str | None) -> list:
    """What makes the record not a true account of this lock. Empty when it is."""
    if not isinstance(record, dict) or not record.get("entries") or not record.get("first_audit"):
        raise Refused(f"the record holds no audited entry, so the check {NOTHING}")
    out = []
    if record.get("lock_fingerprint") != fingerprint(pkgs):
        out.append("the lock is not the one the record audited: run scripts/dependency_audit.py --write (online) "
                   "and record what it finds")
    for e in record["entries"]:
        name, sev = e.get("package"), e.get("severity")
        if e.get("status") == "open":
            #  review 1: the lock's own word on runtime, not the record's (a package moved from devDependencies to
            #  dependencies keeps its path and version, so the fingerprint alone would not see it)
            held = nodes_of(pkgs, name)
            if not held:
                out.append(f"{name}: recorded open, but the lock installs no copy of it: run "
                           f"scripts/dependency_audit.py --write (online)")
            elif any(not pkgs[n].get("dev") for n in held) != bool(e.get("runtime")):
                out.append(f"{name}: the record says runtime={bool(e.get('runtime'))}, but the lock says otherwise: "
                           f"run scripts/dependency_audit.py --write (online) and record its reason again")
            if not (e.get("reason") or "").strip() or not (e.get("reachable") or "").strip():
                weight = "a critical or high RUNTIME advisory" if (e.get("runtime") and sev in ("critical", "high")) \
                    else "an open advisory"
                out.append(f"{name}: {weight} is neither fixed nor recorded with its reason and its reachability")
        elif e.get("status") == "fixed":
            if not (e.get("done") or "").strip():
                out.append(f"{name}: a fixed entry does not say what was done")
            for node in nodes_of(pkgs, name):
                ver = pkgs[node].get("version")
                for a in e.get("advisories", []):
                    if ver and a.get("range") and in_range(ver, a["range"]):
                        out.append(f"{name}: {a.get('id')} was recorded fixed, but the lock installs {ver} at "
                                   f"{node}, inside its range {a['range']}")
        else:
            out.append(f"{name}: an entry whose status is neither open nor fixed ({e.get('status')!r})")
    #  review 1: --write keeps every package it has ever recorded (one that leaves the audit is marked fixed), so a
    #  record holding fewer entries than its first audit counted has had one taken out by hand
    first_total = int(((record.get("first_audit") or {}).get("counts") or {}).get("total") or 0)
    if len(record["entries"]) < first_total:
        out.append(f"the record holds {len(record['entries'])} entries, fewer than the {first_total} its first audit "
                   f"counted: an entry was taken out of it")
    open_ = [e for e in record["entries"] if e.get("status") == "open"]
    c = record.get("counts") or {}
    if c.get("total") != len(open_) or any(
            c.get(s, 0) != sum(1 for e in open_ if e.get("severity") == s) for s in SEVERITIES):
        out.append("the record's counts are not its open entries'")
    if md_text is not None:
        try:
            if put_table(md_text, record) != md_text:
                out.append(f"{MD}'s table is not the record's: run scripts/dependency_audit.py --write")
        except Refused as r:
            out.append(str(r))
    return out


def _run_npm_audit(root: pathlib.Path) -> dict:
    import subprocess  # only --write runs npm; --check never does
    npm = "npm.cmd" if os.name == "nt" else "npm"
    r = subprocess.run([npm, "audit", "--json"], cwd=root, capture_output=True, text=True, timeout=600)
    try:
        return json.loads(r.stdout)
    except ValueError:
        raise Refused(f"npm audit gave no answer that reads as JSON (exit {r.returncode}), so it {NOTHING}")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--write", action="store_true")
    g.add_argument("--check", action="store_true")
    ap.add_argument("--root", default=str(ROOT))
    ap.add_argument("--record", default=None)
    ap.add_argument("--lock", default=None)
    ap.add_argument("--md", default=None)
    ap.add_argument("--audit-json", default=None, help="a saved `npm audit --json` (instead of running npm)")
    ap.add_argument("--date", default=None)
    a = ap.parse_args(argv)
    root = pathlib.Path(a.root)
    rec_p = pathlib.Path(a.record) if a.record else root / RECORD
    lock_p = pathlib.Path(a.lock) if a.lock else root / LOCK
    md_p = pathlib.Path(a.md) if a.md else root / MD
    try:
        pkgs = read_lock(lock_p)
        if a.write:
            prev = json.loads(rec_p.read_text(encoding="utf-8")) if rec_p.is_file() else None
            if a.audit_json:
                audit, source = json.loads(pathlib.Path(a.audit_json).read_text(encoding="utf-8")), \
                    "a saved npm audit --json of this lock"
            else:
                audit, source = _run_npm_audit(root), "npm audit --json on the workspace root's lock"
            today = a.date or datetime.datetime.now(datetime.timezone.utc).date().isoformat()
            record = build(audit, pkgs, root, prev, today, source)
            md_text = md_p.read_bytes().decode("utf-8") if md_p.is_file() else None
            rec_p.write_bytes(dumps(record).encode("utf-8"))
            if md_text is not None:
                md_p.write_bytes(put_table(md_text, record).encode("utf-8"))
            left = problems(record, pkgs, None)
            print(f"wrote {rec_p.name}: {record['counts']['total']} open, "
                  f"{sum(1 for e in record['entries'] if e['status'] == 'fixed')} fixed")
            for p in left:
                print("  to record: " + p)
            return 0
        if not rec_p.is_file():
            raise Refused(f"there is no record ({RECORD}), so the check {NOTHING}")
        record = json.loads(rec_p.read_text(encoding="utf-8"))
        md_text = md_p.read_bytes().decode("utf-8") if md_p.is_file() else ""
        found = problems(record, pkgs, md_text)
    except Refused as r:
        print(f"dependency audit: {r}")
        return 2
    if found:
        print("dependency audit: FAIL")
        for p in found:
            print("  " + p)
        return 1
    c = record["counts"]
    print(f"dependency audit: ok - the lock is the one audited on {record['audited_on']}; {c['total']} open "
          f"({c['critical']} critical, {c['high']} high), each recorded with its reason; "
          f"{sum(1 for e in record['entries'] if e['status'] == 'fixed')} fixed and still out of range")
    return 0


if __name__ == "__main__":
    sys.exit(main())
