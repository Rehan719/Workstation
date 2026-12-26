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
from typing import Optional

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
        if (old.get(name) or {}).get("owner_accepted"):        # G04 (V11): the Owner's acceptance is kept too
            e["owner_accepted"] = old[name]["owner_accepted"]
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
    for k in ("owner_report", "python", LOCAL_SCAN, LICENCES_HERE):       # G04 (V11): the python side is its own write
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


# ════ G04 (V11 W2807, P13.22) - THE PYTHON SIDE, THE OWNER'S ACCEPTANCE AND THE RELEASE ITEMS ═════════════════════
#  python scripts/dependency_audit.py --write-pip --online   (the Owner's machine only) asks OSV (api.osv.dev, its
#        query batch) for the advisories on each package poetry.lock installs and PyPI (pypi.org, its JSON) for each
#        installed version's licence as declared, and writes the record's `python` section: what leaves the machine
#        is package names and versions, and nothing from the repository. --osv-json FILE and --pypi-json FILE read
#        saved answers instead (no network). It refuses in CI, on the release machine, in an agent session and
#        without --online.
#  python scripts/dependency_audit.py --accept --ecosystem npm|pypi --package NAME --advisory ID --reason WORDS
#        the Owner's dated acceptance of an advisory (typed again to confirm), the only writer of owner_accepted.
#        Refused in CI, on the release machine and in an agent session.
#  python scripts/dependency_audit.py --release-items        (offline) adds a docs/BEFORE_PUBLIC_RELEASE.json item for
#        each critical advisory that is open and not accepted by the Owner (narrowing only: an item is never removed
#        here; the Owner signs it off). --write and --write-pip do the same.
#  --check (offline) also: the python section's lock is poetry.lock's, its counts and reasons hold, each acceptance
#        is the script's, and every critical advisory open without the Owner's acceptance has its release item.
#        Before the Owner's first pip run the python side reads "not recorded: the Owner's step", which is not a fail.
PY_LOCK = "poetry.lock"
RELEASE_LIST = "docs/BEFORE_PUBLIC_RELEASE.json"
ACCEPTED_BY = "the Owner's command (scripts/dependency_audit.py --accept)"
OSV_URL = "https://api.osv.dev/v1/querybatch"
PYPI_URL = "https://pypi.org/pypi/{name}/{version}/json"
PIP_HOSTS = ("api.osv.dev", "pypi.org")
NOT_RECORDED = "not recorded: the Owner's step (sitting (1): scripts/dependency_audit.py --write-pip --online)"
def where_refused(online: bool, *, needs_online: bool = True) -> str | None:
    """Why an Owner's step is refused here, or None (agentic_core/capability_lifecycle.py owner_step_refused: CI, the
    release machine, an agent session, or no --online): one rule for the pip record, the acceptance and the search."""
    sys.path.insert(0, str(ROOT))
    from agentic_core.capability_lifecycle import owner_step_refused
    return owner_step_refused(online, needs_online=needs_online)


def py_lock(path: pathlib.Path) -> list:
    import tomllib
    try:
        pk = tomllib.loads(path.read_text(encoding="utf-8")).get("package") or []
    except (OSError, ValueError) as e:
        raise Refused(f"poetry.lock could not be read ({e.__class__.__name__}), so it {NOTHING}")
    if not pk:
        raise Refused(f"poetry.lock lists no package, so it {NOTHING}")
    return [{"name": re.sub(r"[-_.]+", "-", p["name"]).lower(), "version": str(p["version"]),
             "runtime": "main" in (p.get("groups") or [])} for p in pk]


def py_fingerprint(pk: list) -> str:
    return hashlib.sha256("\n".join(sorted(f"{p['name']}@{p['version']}" for p in pk)).encode()).hexdigest()


def _osv_severity(v: dict) -> str:
    """OSV's own word where the advisory database states one (GHSA's database_specific.severity); else unknown."""
    s = str(((v.get("database_specific") or {}).get("severity")) or "").lower()
    return {"critical": "critical", "high": "high", "moderate": "moderate", "medium": "moderate",
            "low": "low"}.get(s, "unknown")


def _fetch_json(url: str, body: dict | None = None) -> dict:
    import urllib.parse
    import urllib.request
    host = urllib.parse.urlsplit(url).hostname
    if host not in PIP_HOSTS:
        raise Refused(f"refused: {host} is not one of the pip record's hosts")

    class _NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *a, **k):
            raise Refused("refused: a redirect (nothing is followed off the fixed hosts)")
    opener = urllib.request.build_opener(_NoRedirect)
    req = urllib.request.Request(url, data=json.dumps(body).encode() if body is not None else None,
                                 headers={"Content-Type": "application/json", "User-Agent": "dependency-audit"})
    with opener.open(req, timeout=60) as r:
        raw = r.read(8 * 1024 * 1024 + 1)
    if len(raw) > 8 * 1024 * 1024:
        raise Refused("refused: an answer over 8 MB")
    return json.loads(raw)


def build_python(pk: list, osv: dict, pypi: dict, prev: dict | None, today: str, source: str) -> dict:
    """The python section from OSV's batch answer ({results: [{vulns: [...]}]}, one per package in pk's order) and
    PyPI's answers ({name@version: {info: {license, license_expression, classifiers}}})."""
    results = osv.get("results")
    if not isinstance(results, list) or len(results) != len(pk):
        raise Refused(f"OSV's answer holds no result per package, so it {NOTHING}")
    old = {e["package"]: e for e in (prev or {}).get("entries", [])}
    entries, licences = [], {}
    for p, res in zip(pk, results):
        key = f"{p['name']}@{p['version']}"
        info = ((pypi.get(key) or {}).get("info") or {}) if isinstance(pypi.get(key), dict) else {}
        words = (info.get("license_expression") or "").strip() or (info.get("license") or "").strip()
        if not words or len(words) > 120 or "\n" in words:      # G173 - a whole licence text is no name: the classifier's
            cls = sorted(c.split("::")[-1].strip() for c in info.get("classifiers") or []
                         if str(c).startswith("License ::") and "OSI Approved" not in c.split("::")[-1])
            words = " AND ".join(cls)
        if words and len(words) <= 120 and "\n" not in words:
            licences[key] = words          # by name@version: a licence read for one version is no other's
        vulns = [v for v in (res or {}).get("vulns") or [] if isinstance(v, dict)]
        if not vulns:
            continue
        advs = sorted(({"id": str(v.get("id")), "severity": _osv_severity(v),
                        "title": str(v.get("summary") or "")[:200],
                        "url": f"https://osv.dev/vulnerability/{v.get('id')}"} for v in vulns),
                      key=lambda a: (SEVERITIES.index(a["severity"]) if a["severity"] in SEVERITIES else 9, a["id"]))
        sev = advs[0]["severity"]
        e = {"package": p["name"], "severity": sev, "status": "open", "runtime": p["runtime"],
             "installed": p["version"], "advisories": advs}
        for k in HUMAN + ("owner_accepted",):
            if (old.get(p["name"]) or {}).get(k):
                e[k] = old[p["name"]][k]
            elif k in HUMAN:
                e[k] = ""
        entries.append(e)
    now = {e["package"] for e in entries}
    for name, o in sorted(old.items()):
        if name not in now:
            f = dict(o)
            if o.get("status") == "open":
                f["status"], f["fixed_on"] = "fixed", today
            entries.append(f)
    entries.sort(key=lambda e: (e["status"] != "open", SEVERITIES.index(e["severity"]) if e["severity"] in SEVERITIES
                                else 9, e["package"]))
    open_ = [e for e in entries if e["status"] == "open"]
    counts = {s: sum(1 for e in open_ if e["severity"] == s) for s in SEVERITIES + ("unknown",)}
    counts["total"] = len(open_)
    return {"about": ("poetry.lock's packages, asked of OSV for advisories and of PyPI for each installed version's "
                      "licence as declared, on the Owner's machine (--write-pip --online); --check reads it offline. "
                      "A severity OSV's database does not state is 'unknown', never guessed."),
            "audited_on": today, "source": source, "lock_fingerprint": py_fingerprint(pk),
            "first_audit": (prev or {}).get("first_audit") or {"on": today, "counts": counts},
            "counts": counts, "entries": entries, "licences": dict(sorted(licences.items()))}


def python_problems(record: dict, pk: list) -> list:
    py = record.get("python")
    if py is None:
        return []
    out = []
    if py.get("lock_fingerprint") != py_fingerprint(pk):
        out.append("python: poetry.lock is not the one the record audited: the Owner runs scripts/dependency_audit.py "
                   "--write-pip --online and records what it finds")
    names = {p["name"] for p in pk}
    for e in py.get("entries") or []:
        if e.get("status") == "open":
            if e.get("package") not in names:
                out.append(f"python {e.get('package')}: recorded open, but poetry.lock installs no copy of it")
            if not (e.get("reason") or "").strip() or not (e.get("reachable") or "").strip():
                out.append(f"python {e.get('package')}: an open advisory is neither fixed nor recorded with its "
                           "reason and its reachability")
        elif e.get("status") == "fixed" and not (e.get("done") or "").strip():
            out.append(f"python {e.get('package')}: a fixed entry does not say what was done")
    first_total = int(((py.get("first_audit") or {}).get("counts") or {}).get("total") or 0)
    if len(py.get("entries") or []) < first_total:
        out.append("python: the record holds fewer entries than its first audit counted: an entry was taken out")
    open_ = [e for e in py.get("entries") or [] if e.get("status") == "open"]
    c = py.get("counts") or {}
    if c.get("total") != len(open_):
        out.append("python: the record's counts are not its open entries'")
    return out


def acceptance_problems(record: dict) -> list:
    out = []
    for eco, entries in (("npm", record.get("entries") or []), ("pypi", (record.get("python") or {}).get("entries")
                                                                 or [])):
        for e in entries:
            acc = e.get("owner_accepted")
            if acc is None:
                continue
            ids = {a.get("id") for a in e.get("advisories") or []}
            if not isinstance(acc, dict) or acc.get("by") != ACCEPTED_BY:
                out.append(f"{eco} {e.get('package')}: owner_accepted is written only by the Owner's command "
                           f"({ACCEPTED_BY!r}); a hand-typed acceptance is refused")
            elif not set(acc.get("advisories") or []) or not set(acc.get("advisories") or []) <= ids:
                out.append(f"{eco} {e.get('package')}: owner_accepted names advisories the entry does not hold")
            elif not re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(acc.get("on") or "")):
                out.append(f"{eco} {e.get('package')}: owner_accepted carries no date")
    return out


def criticals_unaccepted(record: dict) -> list:
    """(ecosystem, package, [ids]) for each open entry with a critical advisory the Owner has not accepted."""
    out = []
    for eco, entries in (("npm", record.get("entries") or []), ("pypi", (record.get("python") or {}).get("entries")
                                                                 or [])):
        for e in entries:
            if e.get("status") != "open":
                continue
            crit = sorted(a.get("id") for a in e.get("advisories") or [] if a.get("severity") == "critical")
            accepted = set((e.get("owner_accepted") or {}).get("advisories") or []) \
                if (e.get("owner_accepted") or {}).get("by") == ACCEPTED_BY else set()
            left = [i for i in crit if i not in accepted]
            if left:
                out.append((eco, e.get("package"), left))
    return out


def release_item(eco: str, package: str, ids: list, entry: Optional[dict] = None) -> dict:
    """The item for one package's open critical advisories. With the record's entry, the item also says whether the
    package ships (scope: development only, or in the shipped product, as the record measured it) and the fix the
    record names (review 1 of G04): the Owner reads both before signing off or accepting."""
    e = entry or {}
    scope = ("not in the shipped product (the lock marks it a development package; the image that runs carries "
             "no Node): " + str(e.get("reachable") or "").strip() if e.get("runtime") is False else
             "in the shipped product (runtime)" if e.get("runtime") else "not measured")
    return {"what": f"a critical advisory open on the {eco} package {package}",
            "kind": "supply_chain",
            "where": f"{RECORD} ({'npm entries' if eco == 'npm' else 'python entries'}: {package})",
            "condition": ("the advisory fixed in the lock, or accepted by the Owner's dated record "
                          "(scripts/dependency_audit.py --accept); and then the Owner's sign-off of this item"),
            "holds": ("every hold: a dependency ships with the whole platform, so a feature released on its own "
                      "(OD-V11) waits on this item too"),
            "advisories": ids, "scope": scope,
            "fix": str(e.get("fix") or "not named by the record"), "built": True, "status": "open",
            "hold_ids": []}    # B1 (FU-2310): names no hold, so it gates every hold


def _entry(record: dict, eco: str, package: str) -> Optional[dict]:
    entries = record.get("entries") if eco == "npm" else (record.get("python") or {}).get("entries")
    return next((x for x in entries or [] if x.get("package") == package and x.get("status") == "open"), None)


def release_problems(record: dict, bpr: dict) -> list:
    items = {i.get("what") for i in bpr.get("items") or [] if isinstance(i, dict) and i.get("kind") == "supply_chain"}
    return [f"{eco} {pkg}: a critical advisory ({', '.join(ids)}) is open without the Owner's acceptance and "
            f"{RELEASE_LIST} holds no item for it: run scripts/dependency_audit.py --release-items"
            for eco, pkg, ids in criticals_unaccepted(record) if release_item(eco, pkg, ids)["what"] not in items]


#  G126 (P18.17, FU-3098) - THE TWO REGISTERS AGREE, OR SAY WHY NOT. An advisory the record marks fixed keeps its
#  release item open (only the Owner's dated sign-off changes an item's status); the item carries the record's fix as
#  FIXED_IN_TREE (its date and evidence, and that it waits on the Owner), so neither register disagrees silently
FIXED_IN_TREE = "fixed_in_tree"
AWAITING = "fixed in the tree, awaiting the Owner's sign-off"
_ITEM_WHAT = re.compile(r"^a critical advisory open on the (npm|pypi) package (\S+)$")


def _any_entry(record: dict, eco: str, package: str) -> Optional[dict]:
    entries = record.get("entries") if eco == "npm" else (record.get("python") or {}).get("entries")
    return next((x for x in entries or [] if isinstance(x, dict) and x.get("package") == package), None)


def fixed_in_tree_note(entry: dict) -> dict:
    """What an advisory's release item says once the record marks its package fixed: the date, the record's own
    evidence, and that the item waits on the Owner's sign-off (it is never closed here)."""
    return {"state": AWAITING, "on": str(entry.get("fixed_on") or ""),
            "evidence": f"{RECORD} (npm entries: {entry.get('package')}, status fixed on {entry.get('fixed_on')}): "
                        + str(entry.get("done") or "").strip()[:400]}


def register_agreement_problems(record: dict, bpr: dict) -> list:
    """Where docs/BEFORE_PUBLIC_RELEASE.json's advisory items and this record disagree without saying so: a fixed
    package whose open item does not carry FIXED_IN_TREE with the record's date, an item that says fixed while the
    record holds the package open, an item marked fixed whose status is not open (a sign-off is the Owner's own
    record), or an item naming a package the record does not hold."""
    out = []
    for it in bpr.get("items") or []:
        if not isinstance(it, dict) or it.get("kind") != "supply_chain":
            continue
        m = _ITEM_WHAT.match(str(it.get("what") or ""))
        if not m:
            continue
        eco, pkg = m.group(1), m.group(2)
        e = _any_entry(record, eco, pkg)
        note = it.get(FIXED_IN_TREE)
        if e is None:
            if (eco == "npm") or record.get("python") is not None:
                out.append(f"{eco} {pkg}: {RELEASE_LIST} holds an item for it, and {RECORD} records no such package")
            continue
        if e.get("status") == "fixed":
            if it.get("status") == "signed off":
                continue
            if not isinstance(note, dict) or note.get("state") != AWAITING or note.get("on") != e.get("fixed_on") \
                    or RECORD not in str(note.get("evidence") or ""):
                out.append(f"{eco} {pkg}: {RECORD} records it fixed on {e.get('fixed_on')}, and its item in "
                           f"{RELEASE_LIST} does not say so ({FIXED_IN_TREE}: {AWAITING!r}, that date and the "
                           f"record's evidence)")
            elif it.get("status") != "open":
                out.append(f"{eco} {pkg}: its item is marked {AWAITING!r} with status {it.get('status')!r}: only the "
                           f"Owner's dated sign-off changes it")
        elif note is not None:
            out.append(f"{eco} {pkg}: its item in {RELEASE_LIST} says {FIXED_IN_TREE}, and {RECORD} holds the "
                       f"package {e.get('status')!r}")
    return out


def add_release_items(record: dict, bpr_path: pathlib.Path) -> int:
    """Appends the missing items (narrowing only: none is removed or changed). Returns how many were added."""
    text = bpr_path.read_text(encoding="utf-8")
    bpr = json.loads(text)
    have = {i.get("what") for i in bpr.get("items") or [] if isinstance(i, dict)}
    added = 0
    for eco, pkg, ids in criticals_unaccepted(record):
        it = release_item(eco, pkg, ids, _entry(record, eco, pkg))
        if it["what"] not in have:
            bpr["items"].append(it)
            have.add(it["what"])
            added += 1
    if added:
        bpr_path.write_bytes((json.dumps(bpr, indent=1, ensure_ascii=False) + "\n").encode("utf-8"))
    return added


#  G137a (FU-3102) - THE PYTHON LOCAL SCAN, ONE SOURCE (G136a's rule). The record's `python_local_scan` (a dated local
#  pip-audit of the image's floor, NOT the Owner's record: `python` stays the Owner's step) is the one source of what the
#  Python advisories in the release image are: the local-scan table in docs/DEPENDENCY_AUDIT.md and the release list's
#  item for them are rendered from it here (--local-scan writes both, offline), and --check is red when either says
#  something else, or when poetry.lock holds a package at another version than the scan's `after`. The item's own status
#  is never changed here: only the Owner's dated sign-off moves it.
LOCAL_SCAN = "python_local_scan"
SCAN_MARK, SCAN_END = "<!-- g137a:python-local-scan (written by scripts/dependency_audit.py --local-scan; do not edit by hand) -->", \
    "<!-- /g137a:python-local-scan -->"
SCAN_ITEM = "the Python advisories a local scan leaves open in the release image"
SCAN_WORDS = ("advisories", "scope", "fix", "audit_status")


def local_scan_md(scan: dict) -> str:
    c = scan["counts"]
    L = [SCAN_MARK, "",
         f"A local scan of {scan['scanned_on']} ({scan['round']}; not the Owner's record): {scan['tool']}. "
         f"Before: {c['before']['advisories']} advisories in {c['before']['packages']} packages; after: "
         f"{c['after']['advisories']} in {c['after']['packages']}. On the Owner's word: {scan['owner_word']}.", "",
         "| Package | Before | After | Advisories before | Left open | Row | Done, or why it stays |",
         "|---|---|---|---|---|---|---|"]
    for e in scan["packages"]:
        L.append(f"| {e['package']} | {e['before']} | {e['after']} | {e['advisories_before']} | "
                 f"{', '.join(e['advisories_after']) or 'none'} | {e.get('row') or '-'} | {_cell(e['done'])} |")
    return "\n".join(L + ["", SCAN_END])


def put_local_scan(md_text: str, scan: dict) -> str:
    if SCAN_MARK in md_text:
        i, j = md_text.index(SCAN_MARK), md_text.index(SCAN_END) + len(SCAN_END)
        return md_text[:i] + local_scan_md(scan) + md_text[j:]
    k = md_text.index("## A local scan, 24 Dec 2026")        # above G126's dated scan, which stays as it was
    return (md_text[:k] + f"## The Python advisories in the release image: a local scan ({scan['round']}; not the "
            f"Owner's record)\n\n" + local_scan_md(scan) + "\n\n" + md_text[k:])


def local_scan_item(scan: dict) -> dict:
    """The release list's item for the advisories the scan leaves open, every word the scan's own."""
    left = [e for e in scan["packages"] if e["advisories_after"]]
    return {"what": SCAN_ITEM, "kind": "supply_chain",
            "where": f"{RECORD} ({LOCAL_SCAN}: {', '.join(e['package'] for e in left)})",
            "condition": ("each advisory fixed by a version change in the lock on the Owner's word, or accepted by the "
                          "Owner's dated record (scripts/dependency_audit.py --accept, once the Owner's Python record "
                          "is written: sitting (1)); and then the Owner's sign-off of this item"),
            "holds": ("every hold: a dependency ships with the whole platform, so a feature released on its own "
                      "(OD-V11) waits on this item too"),
            "advisories": [i for e in left for i in e["advisories_after"]],
            "scope": "in the shipped product (the release image): " + "; ".join(
                f"{e['package']} {e['after']} ({e.get('row')})" for e in left),
            "fix": "; ".join(f"{e['package']}: {e['done']}" for e in left),
            "audit_status": f"open (a local scan of {scan['scanned_on']}, {scan['round']}; not the Owner's record)",
            "built": True, "status": "open", "hold_ids": []}


def local_scan_problems(record: dict, md_text: str | None, bpr: dict | None, pk: list | None) -> list:
    scan = record.get(LOCAL_SCAN)
    if scan is None:
        return []
    out = []
    pk_v = {p["name"]: p["version"] for p in pk or []}
    for e in scan.get("packages") or []:
        if pk is not None and pk_v.get(e["package"]) != e["after"]:
            out.append(f"{e['package']}: the local scan says {e['after']}, poetry.lock holds {pk_v.get(e['package'])}: "
                       f"scan the image's floor again and record it")
        if e["advisories_after"] and not e.get("row"):
            out.append(f"{e['package']}: advisories left open with no row")
    c = scan.get("counts") or {}
    if c.get("after") != {"advisories": sum(len(e["advisories_after"]) for e in scan["packages"]),
                          "packages": sum(1 for e in scan["packages"] if e["advisories_after"])}:
        out.append("the local scan's counts are not its packages'")
    if md_text is not None and put_local_scan(md_text, scan) != md_text:
        out.append(f"{MD}'s local-scan table is not the record's {LOCAL_SCAN}: run scripts/dependency_audit.py "
                   f"--local-scan")
    if bpr is not None:
        it = next((i for i in bpr.get("items") or [] if isinstance(i, dict) and i.get("what") == SCAN_ITEM), None)
        want = local_scan_item(scan)
        if it is None and want["advisories"]:
            out.append(f"{RELEASE_LIST} holds no item for the advisories the local scan leaves open: run "
                       f"scripts/dependency_audit.py --local-scan")
        elif it is not None and it.get("status") != "signed off" and any(
                it.get(k) != want[k] for k in SCAN_WORDS + ("where",)):
            out.append(f"{RELEASE_LIST}'s item {SCAN_ITEM!r} does not carry the local scan's words: run "
                       f"scripts/dependency_audit.py --local-scan")
    return out


def write_local_scan(record: dict, md_p: pathlib.Path, bpr_p: pathlib.Path) -> None:
    """Renders the MD table and the release item from the record (the item's status is never touched)."""
    scan = record[LOCAL_SCAN]
    md_p.write_bytes(put_local_scan(md_p.read_bytes().decode("utf-8"), scan).encode("utf-8"))
    bpr = json.loads(bpr_p.read_text(encoding="utf-8"))
    want = local_scan_item(scan)
    it = next((i for i in bpr["items"] if isinstance(i, dict) and i.get("what") == SCAN_ITEM), None)
    if it is None:
        bpr["items"].append(want)
    else:
        for k in SCAN_WORDS + ("where",):
            it[k] = want[k]
    bpr_p.write_bytes((json.dumps(bpr, indent=1, ensure_ascii=False) + "\n").encode("utf-8"))


#  W3486 (landing G137a) - THE LICENCES READ HERE, NOT BY THE OWNER. The Owner's record (`python`) reads a licence for
#  one version; when the lock moves a package past that version its word no longer applies. Until the Owner's next
#  --write-pip, the moved package's licence is read from the installed package's own metadata (--read-licences SITE,
#  offline, the site-packages of an environment built from the lock) into this section, apart from the Owner's and saying
#  so. The Owner's word wins wherever it covers the locked version, and --write-pip drops what it has replaced. The
#  section says nothing about advisories and never makes the Owner's record the new lock's.
LICENCES_HERE = "python_licences_read_here"


#  G173 (FU-3105) - a locked package the Owner's record names no licence for is explained here, one entry each: why, and
#  what its own metadata says. It explains and never declares: the census keeps the package as unknown.
LICENCES_UNREAD = "python_licences_unread"


def licences_unread_problems(record: dict, pk: list) -> list:
    """The locked packages with no licence and no reason, and the reasons kept for a package that needs none."""
    if record.get("python") is None:
        return []
    said = record["python"].get("licences") or {}
    here = (record.get(LICENCES_HERE) or {}).get("licences") or {}
    sec = record.get(LICENCES_UNREAD) or {}
    why = sec.get("packages") or {}
    need = {k for k in (f"{p['name']}@{p['version']}" for p in pk) if k not in said and k not in here}
    out = [f"python {k}: the lock's package has no licence and no entry says why it is unknown ({LICENCES_UNREAD})"
           for k in sorted(need) if not str((why.get(k) or {}).get("why") or "").strip()]
    out += [f"python {k}: said to have no licence read, but it has one or the lock does not hold it: take the entry out of "
            f"{LICENCES_UNREAD}" for k in sorted(set(why) - need)]
    if why and "NOT BY THE OWNER" not in str(sec.get("about")):
        out.append("the reasons for the licences not read do not say that they are not the Owner's")
    return out


def moved_past(record: dict, pk: list) -> list:
    """The locked packages whose licence the Owner's record read at another version only."""
    said = (record.get("python") or {}).get("licences") or {}
    names = {k.rsplit("@", 1)[0] for k in said}
    return [p for p in pk if p["name"] in names and f"{p['name']}@{p['version']}" not in said]


def read_licences(record: dict, pk: list, site: pathlib.Path, today: str) -> dict:
    from importlib import metadata
    found = {re.sub(r"[-_.]+", "-", d.metadata["Name"]).lower(): d
             for d in metadata.distributions(path=[str(site)]) if d.metadata["Name"]}
    out = {}
    for p in moved_past(record, pk):
        d = found.get(p["name"])
        if d is None or d.version != p["version"]:
            raise Refused(f"{p['name']}: the environment holds {d.version if d else 'no copy'} and the lock "
                          f"{p['version']}: read an environment built from the lock")
        for field in ("License-Expression", "License"):
            words = (d.metadata.get(field) or "").strip()
            if words and len(words) <= 120 and "\n" not in words:
                out[f"{p['name']}@{p['version']}"] = {"licence": words, "field": field}
                break
    if not out:
        raise Refused(f"no locked package has moved past the Owner's record, so this {NOTHING}")
    return {"about": ("READ IN A DELIVERY ROUND, NOT BY THE OWNER: the licence of each package the lock moved past the "
                      "version the Owner's record read, as the installed package's own metadata declares it. The "
                      "Owner's next --write-pip --online replaces it. It says nothing about advisories."),
            "read_on": today, "source": ("each installed package's own dist-info METADATA, in an environment built from "
                                         "the lock's hashed floor (.github/heavy/floor.requirements.txt)"),
            "licences": dict(sorted(out.items()))}


def licences_here_problems(record: dict, pk: list) -> list:
    here = record.get(LICENCES_HERE)
    if here is None:
        return []
    locked = {f"{p['name']}@{p['version']}" for p in pk}
    out = [f"{k}: a licence read here is for a version poetry.lock does not hold: run scripts/dependency_audit.py "
           f"--read-licences again" for k in here.get("licences") or {} if k not in locked]
    if "NOT BY THE OWNER" not in str(here.get("about")):
        out.append("the licences read here do not say that they are not the Owner's")
    return out


def accept(record: dict, eco: str, package: str, advisory: str, reason: str, today: str, typed: str) -> dict:
    """The Owner's acceptance of one advisory, recorded on its entry; refused unless the id is typed again."""
    #  G119a (P18.12) - never inside an IVVA run (it prepares, it never accepts), nor while a job runs as a service
    #  identity (G111's rule)
    import os as _os119
    if _os119.environ.get("WORKSTATION_IVVA_RUN"):
        raise Refused("refused: IVVA never accepts an advisory; the Owner does (G119a). Nothing was written")
    try:
        from agentic_core.auth import entity_service as _es119
        if _es119.refusal(None):
            raise Refused("refused: " + _es119.DECIDE_REFUSAL)
    except ImportError:
        pass
    if typed.strip() != advisory:
        raise Refused("refused: the advisory id typed again does not match; nothing was written")
    if not reason.strip():
        raise Refused("refused: an acceptance carries the Owner's reason")
    entries = record.get("entries") if eco == "npm" else (record.get("python") or {}).get("entries")
    e = next((x for x in entries or [] if x.get("package") == package and x.get("status") == "open"), None)
    if e is None or advisory not in {a.get("id") for a in e.get("advisories") or []}:
        raise Refused(f"refused: no open {eco} entry {package} holds {advisory}")
    acc = e.get("owner_accepted") if isinstance(e.get("owner_accepted"), dict) else {}
    e["owner_accepted"] = {"advisories": sorted(set(acc.get("advisories") or []) | {advisory}), "on": today,
                           "by": ACCEPTED_BY, "reason": reason.strip()[:400]}
    return record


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
    g.add_argument("--write-pip", action="store_true", help="(online, the Owner's machine) the python side")
    g.add_argument("--accept", action="store_true", help="the Owner's dated acceptance of one advisory")
    g.add_argument("--release-items", action="store_true", help="(offline) add the missing release items")
    g.add_argument("--local-scan", action="store_true",
                   help="(offline) render the local-scan table and its release item from the record (G137a)")
    g.add_argument("--read-licences", default=None, metavar="SITE_PACKAGES",
                   help="(offline) read the licence of each package the lock moved past the Owner's record (W3486)")
    ap.add_argument("--online", action="store_true")
    ap.add_argument("--osv-json", default=None, help="a saved OSV query-batch answer (instead of asking OSV)")
    ap.add_argument("--pypi-json", default=None, help="saved PyPI answers, {name@version: answer}")
    ap.add_argument("--ecosystem", choices=("npm", "pypi"), default=None)
    ap.add_argument("--package", default=None)
    ap.add_argument("--advisory", default=None)
    ap.add_argument("--reason", default="")
    ap.add_argument("--bpr", default=None)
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
    bpr_p = pathlib.Path(a.bpr) if a.bpr else root / RELEASE_LIST
    today_ = a.date or datetime.datetime.now(datetime.timezone.utc).date().isoformat()
    try:
        if a.write_pip or a.accept or a.release_items:
            return _g04_main(a, root, rec_p, bpr_p, today_)
        if a.local_scan:
            write_local_scan(json.loads(rec_p.read_text(encoding="utf-8")), md_p, bpr_p)
            print(f"dependency audit: the local-scan table and its release item rendered from {RECORD}")
            return 0
        if a.read_licences:
            record = json.loads(rec_p.read_text(encoding="utf-8"))
            record[LICENCES_HERE] = read_licences(record, py_lock(root / PY_LOCK), pathlib.Path(a.read_licences), today_)
            rec_p.write_bytes(dumps(record).encode("utf-8"))
            print(f"dependency audit: {len(record[LICENCES_HERE]['licences'])} licence(s) read here, not by the Owner")
            return 0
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
            if bpr_p.is_file():
                add_release_items(record, bpr_p)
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
        #  G04 (V11): the python side, the Owner's acceptances and the release items
        found += python_problems(record, py_lock(root / PY_LOCK)) if record.get("python") is not None else []
        found += acceptance_problems(record)
        try:
            bpr = json.loads(bpr_p.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            raise Refused(f"{RELEASE_LIST} could not be read, so whether each critical advisory has its release item "
                          f"is not known: that is not a pass")
        found += release_problems(record, bpr)
        found += register_agreement_problems(record, bpr)
        found += local_scan_problems(record, md_text, bpr, py_lock(root / PY_LOCK))
        found += licences_here_problems(record, py_lock(root / PY_LOCK))
        found += licences_unread_problems(record, py_lock(root / PY_LOCK))
    except Refused as r:
        print(f"dependency audit: {r}")
        return 2
    if found:
        print("dependency audit: FAIL")
        for p in found:
            print("  " + p)
        return 1
    c = record["counts"]
    py = record.get("python")
    print("dependency audit: python side " + (NOT_RECORDED if py is None else
          f"ok - poetry.lock is the one audited on {py['audited_on']}; {py['counts']['total']} open"))
    print(f"dependency audit: ok - the lock is the one audited on {record['audited_on']}; {c['total']} open "
          f"({c['critical']} critical, {c['high']} high), each recorded with its reason; "
          f"{sum(1 for e in record['entries'] if e['status'] == 'fixed')} fixed and still out of range")
    return 0


def _g04_main(a, root: pathlib.Path, rec_p: pathlib.Path, bpr_p: pathlib.Path, today: str) -> int:
    if not rec_p.is_file():
        raise Refused(f"there is no record ({RECORD}), so it {NOTHING}")
    record = json.loads(rec_p.read_text(encoding="utf-8"))
    if a.release_items:
        n = add_release_items(record, bpr_p)
        print(f"dependency audit: {n} release item(s) added to {RELEASE_LIST} (none removed)")
        return 0
    if a.accept:
        why = where_refused(True, needs_online=False)
        if why:
            print(f"dependency audit: {why}")
            return 2
        if not (a.ecosystem and a.package and a.advisory):
            print("dependency audit: --accept needs --ecosystem, --package and --advisory")
            return 2
        typed = input(f"Type the advisory id again to accept {a.advisory} on {a.ecosystem} {a.package}: ")
        accept(record, a.ecosystem, a.package, a.advisory, a.reason, today, typed)
        rec_p.write_bytes(dumps(record).encode("utf-8"))
        print(f"dependency audit: the Owner's acceptance of {a.advisory} recorded on {a.ecosystem} {a.package}")
        return 0
    saved = bool(a.osv_json)
    why = None if saved else where_refused(a.online)
    if why:
        print(f"dependency audit: {why}")
        return 2
    pk = py_lock(root / PY_LOCK)
    if saved:
        osv = json.loads(pathlib.Path(a.osv_json).read_text(encoding="utf-8"))
        pypi = json.loads(pathlib.Path(a.pypi_json).read_text(encoding="utf-8")) if a.pypi_json else {}
        source = "saved OSV and PyPI answers for this lock"
    else:
        osv = _fetch_json(OSV_URL, {"queries": [{"package": {"name": p["name"], "ecosystem": "PyPI"},
                                                 "version": p["version"]} for p in pk]})
        pypi = {}
        for p in pk:
            try:
                pypi[f"{p['name']}@{p['version']}"] = _fetch_json(PYPI_URL.format(**p))
            except Exception as exc:                    # noqa: BLE001 - a licence not read is unknown, said
                print(f"  PyPI did not answer for {p['name']} {p['version']} ({exc.__class__.__name__}): unknown")
        source = "OSV's query batch and PyPI's JSON for this lock, on the Owner's machine"
    record["python"] = build_python(pk, osv, pypi, record.get("python"), today, source)
    here = (record.get(LICENCES_HERE) or {}).get("licences") or {}
    for k in [k for k in here if k in record["python"]["licences"]]:       # the Owner's word replaces it (W3486)
        del here[k]
    if LICENCES_HERE in record and not here:
        del record[LICENCES_HERE]
    unread = (record.get(LICENCES_UNREAD) or {}).get("packages") or {}
    locked = {f"{p['name']}@{p['version']}" for p in pk}
    for k in [k for k in unread if k in record["python"]["licences"] or k not in locked]:      # G173: answered, or gone
        del unread[k]
    rec_p.write_bytes(dumps(record).encode("utf-8"))
    added = add_release_items(record, bpr_p) if bpr_p.is_file() else 0
    print(f"dependency audit: wrote the python side: {record['python']['counts']['total']} open; "
          f"{added} release item(s) added")
    for p in python_problems(record, pk):
        print("  to record: " + p)
    return 0


if __name__ == "__main__":
    sys.exit(main())
