"""G126 (P18.17, FU-3098, FU-3099) - SUPPLY-CHAIN CLOSURE AS CHECKS IVVA CAN RUN. Offline, read-only, started by a person.

The SBOM, the licence census and the dependency audit already exist (P13.22, W2807): the SBOM and the licence census
are the library rows of the ONE capability register (docs/CAPABILITY_CENSUS.json, scripts/capability_census.py
--check-supply), and the audit is docs/DEPENDENCY_AUDIT.json (scripts/dependency_audit.py --check). This file adds no
second register. It adds the one check that was missing, THE RELEASE IMAGE'S CONTENTS AGAINST THE SBOM, and names all
four as checks with one shape, so the IVVA rounds (G119a/b) can call them by name later:

  supply_chain.sbom                 the register's library rows are the locks' (capability_census.py --check-supply)
  supply_chain.dependency_audit     the audit is true of the lock, and the release list agrees with it
                                    (dependency_audit.py --check, with G126's register agreement)
  supply_chain.image_contents       what the release image installs and copies, read from the Dockerfile's last
                                    stage, .dockerignore and requirements.txt: every Python package it installs is an
                                    SBOM row of scope runtime at the same version, it installs nothing the SBOM lacks
                                    and no development package, it carries no Node package (only the built pages),
                                    and no file it copies is an answer file, a test, _archive, a fidelity run or
                                    secret-shaped
  supply_chain.release_register     docs/BEFORE_PUBLIC_RELEASE.json's advisory items against the audit (the same
                                    agreement dependency_audit.py --check runs, by itself)

Every check returns {"check", "ok", "problems", "examined"}; examined nothing is never ok. Nothing here schedules,
listens, connects outward, writes a register or decides anything: RUNS_BY is "a person" and SCHEDULED is False until a
round with the Owner's word wires a job kind (decision 5 of the wave-4 replan: the switch off until the Owner turns it
on). A finding is a finding for a person; no check closes, accepts or signs off anything.

  python scripts/supply_chain_checks.py                 # every check, one line each; exit 1 on a problem, 2 on none examined
  python scripts/supply_chain_checks.py --check NAME    # one check
  python scripts/supply_chain_checks.py --contents      # what the image carries, as JSON (an export, not tracked)
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import pathlib
import re
import subprocess
import sys
from typing import Any, Callable, Dict, List, Optional, Tuple

ROOT = pathlib.Path(__file__).resolve().parents[1]
DOCKERFILE = "Dockerfile"
DOCKERIGNORE = ".dockerignore"
REQUIREMENTS = "requirements.txt"
CENSUS = "docs/CAPABILITY_CENSUS.json"
RUNS_BY = "a person"          # started by hand; no trigger, timer or job kind runs these (G119 may wire one, off)
SCHEDULED = False
#  the image's last stage may take from the pages stage only the built pages: no Node package rides into it
PAGES_FROM = ("pages", "/build/apps/workstation-superapp/dist")
#  the refused classes of what the image copies, each a rule over a repository path (forward slashes)
TEST_DIRS = ("integration_tests/", "tests/")
SECRET_SHAPED = re.compile(r"(?:^|/)(?:\.env(?:\..*)?|id_rsa[^/]*|id_ed25519[^/]*|[^/]*\.(?:pem|key|p12|pfx|keystore|jks)"
                           r"|credentials[^/]*\.json|secrets?\.(?:json|ya?ml|toml|txt)|jwt_secret[^/]*)$", re.I)
_REQ = re.compile(r"^([A-Za-z0-9][A-Za-z0-9._-]*)(?:\[[^\]]*\])?==([^\s;]+)")


class Refused(Exception):
    pass


def _norm(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def _read(root: pathlib.Path, rel: str) -> str:
    try:
        return (root / rel).read_text(encoding="utf-8").replace("\r\n", "\n")
    except OSError as exc:
        raise Refused(f"{rel} could not be read ({exc.__class__.__name__}), so the image examined nothing") from None


def _answer_files(root: pathlib.Path) -> Tuple[str, ...]:
    """The audit's answer files, from their one tuple (scripts/tester_sandbox.py ANSWER_FILES): never a copy here."""
    spec = importlib.util.spec_from_file_location("_g126_tester_sandbox", root / "scripts" / "tester_sandbox.py")
    if spec is None or spec.loader is None:
        raise Refused("scripts/tester_sandbox.py could not be read, so the answer files are not known")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return tuple(str(a).rstrip("/") for a in mod.ANSWER_FILES)


# ---- the Dockerfile's last stage ---------------------------------------------------------------------------------

def _instructions(text: str) -> List[str]:
    """The Dockerfile's instructions, continuation lines joined and comments dropped."""
    out, cur = [], ""
    for ln in text.split("\n"):
        s = ln.strip()
        if not cur and (not s or s.startswith("#")):
            continue
        if cur and s.startswith("#"):
            continue
        cur = (cur + " " + s) if cur else s
        if cur.endswith("\\"):
            cur = cur[:-1].rstrip()
            continue
        out.append(cur)
        cur = ""
    if cur:
        out.append(cur)
    return out


def last_stage(text: str) -> List[str]:
    ins = _instructions(text)
    starts = [i for i, s in enumerate(ins) if s.upper().startswith("FROM ")]
    if not starts:
        raise Refused("the Dockerfile has no FROM, so the image examined nothing")
    return ins[starts[-1]:]


def copies(stage: List[str]) -> List[Dict[str, Any]]:
    """Each COPY of the stage: its --from (or None), its sources and its destination."""
    out = []
    for s in stage:
        if s.upper().startswith("ADD "):
            #  ADD fetches URLs and unpacks archives: what it puts in the image is not a list of tracked files
            raise Refused(f"an ADD this check does not read ({s[:80]}), so the image examined nothing")
        if not s.upper().startswith("COPY "):
            continue
        parts = s.split()[1:]
        frm = None
        while parts and parts[0].startswith("--"):
            if parts[0].startswith("--from="):
                frm = parts[0].split("=", 1)[1]
            parts = parts[1:]
        if len(parts) < 2 or parts[0].startswith("["):
            raise Refused(f"a COPY this check does not read ({s[:80]}), so the image examined nothing")
        #  G126 review: only a leading "./" goes (str.lstrip("./") also ate a dotfile's dot: .env read as env)
        srcs = [re.sub(r"^(?:\./|/)+", "", p).rstrip("/") or "." for p in parts[:-1]]
        if frm is None and any(re.search(r"[*?\[]", p) or p == ".." or p.startswith("../") for p in srcs):
            raise Refused(f"a COPY source this check does not read ({s[:80]}), so the image examined nothing")
        out.append({"from": frm, "sources": srcs, "dest": parts[-1]})
    return out


def floor_excluded(stage: List[str]) -> re.Pattern:
    """The pattern the last stage's grep -v -E leaves out of requirements.txt (the GPU stack: the floor)."""
    for s in stage:
        m = re.search(r"grep\s+-v\s+-E\s+'([^']+)'\s+requirements\.txt", s)
        if m:
            return re.compile(m.group(1))
    return re.compile(r"(?!)")       # no grep: every pin is installed


def installed_python(root: pathlib.Path, stage: List[str]) -> Dict[str, str]:
    """{normalised name: version} that the image's pip install puts in it (--no-deps: exactly what is listed)."""
    if not any("pip install" in s and "--no-deps" in s for s in stage):
        raise Refused("the last stage's pip install is not --no-deps, so what it installs is not the list alone")
    #  G126 review: every pip install of the stage installs the list and nothing else (a package named on the
    #  command line, an editable or a URL is not in requirements.txt, so the SBOM comparison would miss it)
    for s in stage:
        for seg in re.split(r"&&|\|\||;", s):
            m = re.search(r"\bpip3?\s+install\b(.*)", seg)
            if not m:
                continue
            toks, i, files = m.group(1).split(), 0, []
            while i < len(toks):
                t = toks[i]
                if t in ("-r", "--requirement") and i + 1 < len(toks):
                    files.append(toks[i + 1])
                    i += 2
                    continue
                if not t.startswith("-") or t in ("-e", "--editable", "-c", "--constraint", "-i", "--index-url",
                                                   "--extra-index-url", "-f", "--find-links"):
                    raise Refused(f"a pip install that is not the list alone ({seg.strip()[:80]}), so what the "
                                  f"image installs is not known")
                i += 1
            if files != ["requirements-floor.txt"]:
                raise Refused(f"a pip install of another list ({seg.strip()[:80]}), so what the image installs "
                              f"is not known")
    excl = floor_excluded(stage)
    out: Dict[str, str] = {}
    for ln in _read(root, REQUIREMENTS).split("\n"):
        ln = ln.split("#", 1)[0].strip()
        if not ln or ln.startswith("-"):
            continue
        m = _REQ.match(ln)
        if not m:
            raise Refused(f"a line of {REQUIREMENTS} is not a pin ({ln[:60]}), so what the image installs is not known")
        if excl.match(f"{m.group(1)}=={m.group(2)}"):
            continue
        out[_norm(m.group(1))] = m.group(2)
    return out


# ---- .dockerignore and the files the image copies ----------------------------------------------------------------

def _pattern(p: str) -> re.Pattern:
    rx, i = "", 0
    while i < len(p):
        if p.startswith("**/", i):
            rx += r"(?:.*/)?"
            i += 3
        elif p.startswith("**", i):
            rx += r".*"
            i += 2
        elif p[i] == "*":
            rx += r"[^/]*"
            i += 1
        elif p[i] == "?":
            rx += r"[^/]"
            i += 1
        else:
            rx += re.escape(p[i])
            i += 1
    return re.compile(rx + r"(?:/.*)?$")      # a matched folder leaves out everything under it


def ignore_rules(text: str) -> List[re.Pattern]:
    rules = []
    for ln in text.split("\n"):
        s = ln.strip()
        if not s or s.startswith("#"):
            continue
        if s.startswith("!"):
            raise Refused(f"{DOCKERIGNORE} holds an exception ({s}) this check does not read, so it examined nothing")
        rules.append(_pattern(s.strip("/")))
    return rules


def _tracked(root: pathlib.Path) -> List[str]:
    r = subprocess.run(["git", "ls-files", "-z"], cwd=root, capture_output=True, timeout=120)
    files = [f for f in r.stdout.decode("utf-8", "replace").split("\0") if f]
    if r.returncode != 0 or not files:
        raise Refused("git ls-files listed nothing, so the image examined nothing")
    return files


def image_files(root: pathlib.Path, stage: List[str], tracked: Optional[List[str]] = None) -> List[str]:
    """The tracked files the last stage copies from the build context, .dockerignore applied."""
    rules = ignore_rules(_read(root, DOCKERIGNORE))
    files = tracked if tracked is not None else _tracked(root)
    srcs = [s for c in copies(stage) if c["from"] is None for s in c["sources"]]
    for s in srcs:
        #  G126 review: a source no tracked file is under is one this check cannot see (the build would copy an
        #  untracked file, or stop): refused, never passed over
        if s != "." and not any(f == s or f.startswith(s + "/") for f in files):
            raise Refused(f"the image copies {s}, which no tracked file is, so the image examined nothing")
    out = []
    for f in files:
        if not any(f == s or f.startswith(s.rstrip("/") + "/") or s == "." for s in srcs):
            continue
        if any(r.match(f) for r in rules):
            continue
        out.append(f)
    return sorted(out)


def refused_files(files: List[str], answer: Tuple[str, ...]) -> List[Tuple[str, str]]:
    out = []
    for f in files:
        if any(f == a or f.startswith(a + "/") for a in answer):
            out.append(("an answer file", f))
        elif f.startswith("_archive/") or "/_archive/" in f:
            out.append(("_archive", f))
        elif f.startswith("docs/fidelity_runs/") or "/fidelity_runs/" in f:
            out.append(("a fidelity run", f))
        elif f.startswith(TEST_DIRS) or re.search(r"(?:^|/)(?:test_[^/]*\.py|[^/]*_test\.py|conftest\.py)$", f):
            out.append(("a test", f))
        elif SECRET_SHAPED.search(f):
            out.append(("secret-shaped", f))
    return out


# ---- the SBOM (the register's library rows) ----------------------------------------------------------------------

def sbom_rows(root: pathlib.Path) -> List[Dict[str, Any]]:
    try:
        census = json.loads(_read(root, CENSUS))
    except ValueError:
        raise Refused(f"{CENSUS} does not read as JSON, so the SBOM examined nothing") from None
    rows = [r for r in census.get("capabilities") or [] if isinstance(r, dict) and r.get("kind") == "library"]
    if not rows:
        raise Refused(f"{CENSUS} holds no library row, so the SBOM examined nothing")
    return rows


def contents(root: pathlib.Path = ROOT, tracked: Optional[List[str]] = None) -> Dict[str, Any]:
    stage = last_stage(_read(root, DOCKERFILE))
    cps = copies(stage)
    files = image_files(root, stage, tracked)
    return {"python": installed_python(root, stage),
            "from_other_stages": [{"from": c["from"], "sources": c["sources"]} for c in cps if c["from"]],
            "files": len(files), "refused": refused_files(files, _answer_files(root)),
            "floor_left_out": floor_excluded(stage).pattern}


def image_contents(root: pathlib.Path = ROOT, tracked: Optional[List[str]] = None) -> Dict[str, Any]:
    """The release image against the SBOM: what is in it, and nothing else."""
    name = "supply_chain.image_contents"
    try:
        c = contents(root, tracked)
        rows = sbom_rows(root)
    except Refused as r:
        return {"check": name, "ok": False, "problems": [str(r)], "examined": {}}
    py = {r["id"].split(":", 2)[2]: r for r in rows if r.get("ecosystem") == "pypi"}
    probs: List[str] = []
    for pkg, ver in sorted(c["python"].items()):
        r = py.get(pkg)
        if r is None:
            probs.append(f"the image installs {pkg} {ver}, and the SBOM ({CENSUS}) holds no row for it")
        elif ver not in (r.get("versions") or []):
            probs.append(f"the image installs {pkg} {ver}, and the SBOM holds {', '.join(r.get('versions') or [])}")
        elif r.get("scope") != "runtime":
            probs.append(f"the image installs {pkg} {ver}, which the SBOM holds as {r.get('scope')} only")
    left = re.compile(c["floor_left_out"])
    for pkg, r in sorted(py.items()):
        if r.get("scope") == "runtime" and pkg not in c["python"] and not any(
                left.match(f"{pkg}=={v}") for v in r.get("versions") or []):
            probs.append(f"the SBOM holds {pkg} as runtime, and the image neither installs it nor leaves it out by "
                         f"the floor's rule: {REQUIREMENTS} and the lock disagree")
    for f in c["from_other_stages"]:
        if (f["from"], tuple(f["sources"])) != (PAGES_FROM[0], (PAGES_FROM[1].lstrip("/"),)):
            probs.append(f"the image takes {', '.join(f['sources'])} from the stage {f['from']}: only the built pages "
                         f"({PAGES_FROM[1]}) may come from another stage, so no Node package is in it")
    for cls, f in c["refused"]:
        probs.append(f"the image copies {f} ({cls}): leave it out in {DOCKERIGNORE}")
    examined = {"python_packages": len(c["python"]), "files": c["files"],
                "sbom_rows": len(rows), "from_other_stages": len(c["from_other_stages"])}
    if not c["python"] or not c["files"]:
        probs.append("the image examined nothing (no package or no file)")
    return {"check": name, "ok": not probs, "problems": probs, "examined": examined}


def _script(root: pathlib.Path, name: str, script: str, args: List[str]) -> Dict[str, Any]:
    r = subprocess.run([sys.executable, str(root / "scripts" / script), *args], cwd=root, capture_output=True,
                       text=True, timeout=300)
    lines = [ln for ln in (r.stdout + r.stderr).splitlines() if ln.strip()]
    return {"check": name, "ok": r.returncode == 0,
            "problems": [] if r.returncode == 0 else (lines[-20:] or [f"exit {r.returncode}"]),
            "examined": {"exit": r.returncode, "said": (lines[-1] if lines else "")[:300]}}


def sbom(root: pathlib.Path = ROOT) -> Dict[str, Any]:
    return _script(root, "supply_chain.sbom", "capability_census.py", ["--check-supply"])


def dependency_audit(root: pathlib.Path = ROOT) -> Dict[str, Any]:
    return _script(root, "supply_chain.dependency_audit", "dependency_audit.py", ["--check", "--root", str(root)])


def release_register(root: pathlib.Path = ROOT) -> Dict[str, Any]:
    name = "supply_chain.release_register"
    spec = importlib.util.spec_from_file_location("_g126_dependency_audit", root / "scripts" / "dependency_audit.py")
    da = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(da)
    try:
        record = json.loads(_read(root, da.RECORD))
        bpr = json.loads(_read(root, da.RELEASE_LIST))
    except (Refused, ValueError) as exc:
        return {"check": name, "ok": False, "problems": [str(exc)], "examined": {}}
    items = [i for i in bpr.get("items") or [] if isinstance(i, dict) and da._ITEM_WHAT.match(str(i.get("what")))]
    probs = da.register_agreement_problems(record, bpr)
    if not items:
        probs.append("the release list holds no advisory item, so the agreement examined nothing")
    return {"check": name, "ok": not probs, "problems": probs,
            "examined": {"advisory_items": len(items),
                         "fixed_in_tree": sum(1 for i in items if isinstance(i.get(da.FIXED_IN_TREE), dict))}}


#  THE CHECKS, by name: what an IVVA round calls (each takes the repository root, returns the one shape)
CHECKS: Dict[str, Callable[..., Dict[str, Any]]] = {
    "supply_chain.sbom": sbom,
    "supply_chain.dependency_audit": dependency_audit,
    "supply_chain.image_contents": image_contents,
    "supply_chain.release_register": release_register,
}


def run(name: str, root: pathlib.Path = ROOT) -> Dict[str, Any]:
    if name not in CHECKS:
        raise KeyError(f"no supply-chain check {name!r}; the checks are {', '.join(CHECKS)}")
    return CHECKS[name](root)


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="the supply-chain checks IVVA can run (G126, offline)")
    ap.add_argument("--check", default=None, choices=sorted(CHECKS))
    ap.add_argument("--contents", action="store_true")
    ap.add_argument("--root", default=str(ROOT))
    a = ap.parse_args(argv)
    root = pathlib.Path(a.root)
    if a.contents:
        try:
            print(json.dumps(contents(root), indent=1))
        except Refused as r:
            print(f"supply chain: REFUSED - {r}")
            return 2
        return 0
    results = [run(a.check, root)] if a.check else [run(n, root) for n in CHECKS]
    for res in results:
        print(f"{res['check']}: {'ok' if res['ok'] else 'FAIL'} {json.dumps(res['examined'])}")
        for p in res["problems"]:
            print("  " + p)
    if any(not r["examined"] for r in results):
        return 2
    return 0 if all(r["ok"] for r in results) else 1


if __name__ == "__main__":
    sys.exit(main())
