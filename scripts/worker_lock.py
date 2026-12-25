"""W3012 (OS-04a, P15.13; merged round G09) - WRITE ONE WORKER ENVIRONMENT'S LOCK, ALONE.

    python scripts/worker_lock.py write LIB --modules M[,M] --packages P[,P] --for "ROUND (ITEM)" [--adapter PATH]
                                     [--site FOLDER]
    python scripts/worker_lock.py check

`write` makes locks/worker/LIB.txt (the one set of pinned worker environments, integration I4). For each package it
reads what is ALREADY PRESENT on this machine (importlib.metadata): its version and the sha256 of its installed
RECORD (the installed files' own manifest, which lists each file's hash); with --site (round G102), what is present in
that one folder instead (the environment's own site, WS_WORKER_ENVS/<lib>/site, where the installer put it), read
without putting it on this process's path. A package not present is recorded as
pending, and the lock's status is pending. NOTHING IS FETCHED: no index, no download, no install; the product's
lock (poetry.lock, requirements.txt) is never read, resolved with or written. The file is written under the OS file
lock (config.store_lock, held under the data root), UTF-8 with LF endings.

`check` reads every lock whole (agentic_core/lab/ext_runner.read_lock) and exits 1 naming any that is not."""
from __future__ import annotations

import argparse
import hashlib
import pathlib
import sys
from typing import List, Optional

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
LOCKS = ROOT / "locks" / "worker"


def present(package: str, site: Optional[str] = None) -> Optional[dict]:
    """{version, record_sha256} of an installed distribution, read only; None when it is not present. SITE (G102): read
    from that one folder only (its *.dist-info), never from this process's path."""
    import importlib.metadata as md
    if site:
        found = list(md.distributions(name=package, path=[str(site)]))
        if not found:
            return None
        dist = found[0]
    else:
        try:
            dist = md.distribution(package)
        except md.PackageNotFoundError:
            return None
    rec = dist.read_text("RECORD")
    if rec is None:
        return None
    return {"version": dist.version, "record_sha256": hashlib.sha256(rec.encode("utf-8")).hexdigest()}


def render(lib: str, modules: List[str], packages: List[str], for_: str, adapter: str = "",
           site: Optional[str] = None) -> str:
    found = {p: present(p, site) for p in packages}
    status = "pinned" if packages and all(found.values()) else "pending"
    lines = [f"# locks/worker/{lib}.txt - a worker environment of the one set (integration I4), written alone by",
             "# scripts/worker_lock.py from what is present on the machine; never resolved with the product's lock.",
             f"# status: {status}", f"# modules: {','.join(modules)}", f"# for: {for_}"]
    if adapter:
        lines.append(f"# adapter: {adapter}")
    if status == "pending":
        lines.append("# why: " + ", ".join(p for p, f in found.items() if not f) + " not present on the machine that "
                     "wrote this; a pin is written only for what is present, and nothing is fetched")
    for p in packages:
        f = found[p]
        lines.append(f"{p}=={f['version']} ; record-sha256={f['record_sha256']}" if f else f"# pending: {p}")
    return "\n".join(lines) + "\n"


def write(lib: str, modules: List[str], packages: List[str], for_: str, adapter: str = "",
          folder: pathlib.Path = LOCKS, site: Optional[str] = None) -> pathlib.Path:
    from agentic_core.config import data_path, store_lock
    from agentic_core.lab.ext_runner import NAME
    if not NAME.match(lib):
        raise SystemExit("a worker environment is named by lower-case letters, digits and _")
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{lib}.txt"
    #  the OS file lock, held on a path under the data root so no lock file is left beside the tracked locks
    with store_lock(data_path("lab", "worker_lock.json")):
        path.write_text(render(lib, modules, packages, for_, adapter, site), encoding="utf-8", newline="\n")
    return path


def check(folder: pathlib.Path = LOCKS) -> List[str]:
    from agentic_core.lab.ext_runner import read_lock
    bad = []
    for p in sorted(folder.glob("*.txt")):
        try:
            read_lock(p)
        except (ValueError, OSError) as e:
            bad.append(f"{p.name}: {e}")
    return bad


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    w = sub.add_parser("write")
    w.add_argument("lib")
    w.add_argument("--modules", required=True)
    w.add_argument("--packages", required=True)
    w.add_argument("--for", dest="for_", required=True)
    w.add_argument("--adapter", default="")
    w.add_argument("--site", default="")
    sub.add_parser("check")
    a = ap.parse_args(argv)
    if a.cmd == "write":
        p = write(a.lib, [m for m in a.modules.split(",") if m], [x for x in a.packages.split(",") if x], a.for_,
                  a.adapter, site=a.site or None)
        print(f"wrote {p.relative_to(ROOT).as_posix()}")
        return 0
    bad = check()
    print("\n".join(bad) if bad else "every worker lock is whole")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
