"""W3301 (AP-02, P17.2; merged round G13) - THE COMPATIBILITY REGISTER'S CHECK AND THE SCHEMAS' VENDORING.

    python scripts/protocol_register.py check
    python scripts/protocol_register.py vendor NS FILE --sha256 HEX --commit COMMIT --source-path PATH [--index N]
    python scripts/protocol_register.py vendor NS FILE --add NAME --sha256 HEX --commit COMMIT --source-path PATH

`check` reads docs/PROTOCOL_REGISTER.json whole (agentic_core/interop/versions.py) and fails (exit 1) on: a row that
is not whole; a vendored schema missing or whose sha256 is not the register's; a file under the schemas folder that
the register does not name; a model-name shape in a vendored file; a row's SDK environment under locks/worker/ that
is absent or not whole; a lock that names a package the register refuses; the MCP row not following P14's pin
(agentic_core/mcp/dispatch.py: MODERN pinned, LEGACY the floor); poetry.lock or requirements.txt naming an official
protocol library (decision C17: the libraries live only in their own environments). Pending schemas are listed, and
are not failures: everything that needs one refuses until the Owner vendors it.

`vendor` is THE OWNER'S ACT AT SITTING (1), at the Owner's own terminal (refused in a contained process, in an agent
session, and unless stdin, stdout and stderr are one terminal). The Owner copies the schema file out of the
project's own repository at a pinned commit and reads its sha256 there; this command copies FILE into the path the
register names, REFUSING it when its sha256 is not --sha256 (the file's bytes, CRLF read as LF), when it is not
JSON, when it is over 8 MB, or when it carries a model-name shape, and then writes sha256, commit, source_path and
the date into the register's row, under the OS file lock (config.store_lock). Nothing is fetched: no network, no
index, no download.

G22 (W3318, FU-2868) - A RELEASE OF SEVERAL FILES (A2UI 1.0's eleven): `vendor ... --add NAME` vendors one file of the
row's schema_release into its folder as NAME (one subfolder at most) and appends its entry, with every check above
for that file, and refuses: a row with no release; a release already holding every file it declares; a NAME that is
not a schema path under the folder, or that the register already names; a commit that is not the one the release's
other vendored files were copied from. Run once per file; `check` lists the release pending until it is whole."""
from __future__ import annotations

import argparse
import datetime
import json
import pathlib
import re
import sys
from typing import List, Optional

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
MOST = 8 * 1024 * 1024
#  the official protocol libraries (decision C17): never in the product's lock
LIBRARIES = ("a2a-sdk", "ag-ui-protocol", "agent-client-protocol", "a2ui-agent-sdk", "a2ui-a2a", "acp-sdk", "ap2",
             "agentic-commerce-protocol")


def _lock_packages(text: str) -> List[str]:
    return [m.group(1).lower() for m in re.finditer(r"(?m)^(?:#\s*(?:pending|wants):\s*)?([A-Za-z0-9][A-Za-z0-9_.\-]*)(?:==|\s*$)",
                                                    text)]


def problems(root: pathlib.Path = ROOT) -> List[str]:
    from agentic_core.interop import versions as V
    from agentic_core.lab import ext_runner
    try:
        rows = V.rows(root)
    except V.Refused as r:
        return [str(r)]
    out = V.verify(root)
    refused = {p.lower() for r in rows.values() for p in r["refused_packages"]}
    for ns, r in sorted(rows.items()):
        env = (r.get("sdk") or {}).get("environment") or ""
        m = re.match(r"^locks/worker/([a-z0-9_]+)\.txt", env)
        if m:
            p = root / "locks" / "worker" / f"{m.group(1)}.txt"
            try:
                ext_runner.read_lock(p)
            except (ValueError, OSError) as e:
                out.append(f"{ns}: its environment {env} is absent or not whole ({type(e).__name__})")
    folder = root / "locks" / "worker"
    for p in sorted(folder.glob("*.txt")) if folder.is_dir() else []:
        bad = sorted(set(_lock_packages(p.read_text(encoding="utf-8"))) & refused)
        if bad:
            out.append(f"locks/worker/{p.name} names a package the register refuses: {', '.join(bad)}")
    from agentic_core.mcp import dispatch
    mcp = rows.get("MCP")
    if not mcp or mcp["pinned_version"] != dispatch.MODERN or mcp["floor"] != dispatch.LEGACY or \
            sorted(mcp["accepted"]) != sorted({dispatch.MODERN, dispatch.LEGACY}):
        out.append("MCP: the register's row does not follow P14's pin (agentic_core/mcp/dispatch.py)")
    for lock in ("poetry.lock", "requirements.txt"):
        try:
            text = (root / lock).read_text(encoding="utf-8").lower()
        except OSError:
            out.append(f"{lock} could not be read")
            continue
        for lib in LIBRARIES:
            if re.search(r'(?m)^(?:name = "' + re.escape(lib) + r'"|' + re.escape(lib) + r'==)', text):
                out.append(f"{lock} names the official protocol library {lib} (decision C17: its own environment only)")
    return out


def vendor(ns: str, file: pathlib.Path, sha: str, commit: str, source_path: str, index: int = 0,
           root: pathlib.Path = ROOT, terminal_check=None, add: Optional[str] = None) -> str:
    """Copy one schema into place and record it. Returns the path written; SystemExit with a fixed sentence when
    refused (nothing written then)."""
    from agentic_core.config import data_path, store_lock
    from agentic_core.interop import versions as V
    if terminal_check is None:
        from agentic_core.mcp.grants import terminal_refusal
        from agentic_core.owners_terminal import IN_AN_AI_SESSION, in_an_ai_session
        from agentic_core.sandbox import contain

        def terminal_check():
            if contain.contained():
                return "refused: never inside a contained process"
            if in_an_ai_session():
                return "refused: " + IN_AN_AI_SESSION
            return terminal_refusal()
    why = terminal_check()
    if why:
        raise SystemExit("protocol_register: " + why)
    if not (isinstance(sha, str) and V.SHA.match(sha)) or not (isinstance(commit, str) and V.COMMIT.match(commit)):
        raise SystemExit("protocol_register: refused: --sha256 is 64 lower-case hex digits and --commit a full commit id")
    if not isinstance(source_path, str) or not re.match(r"^[A-Za-z0-9_./\-]{1,200}$", source_path) or ".." in source_path:
        raise SystemExit("protocol_register: refused: --source-path is the file's path inside its repository")
    try:
        data = pathlib.Path(file).read_bytes()
    except OSError:
        raise SystemExit("protocol_register: refused: the file could not be read") from None
    if len(data) > MOST:
        raise SystemExit("protocol_register: refused: a schema over 8 MB is not vendored")
    if not V._same(V.sha256_lf(data), sha):
        raise SystemExit("protocol_register: refused: the file's sha256 is not the one given; nothing was written")
    try:
        text = data.decode("utf-8")
        json.loads(text)
    except (UnicodeDecodeError, ValueError):
        raise SystemExit("protocol_register: refused: a vendored schema is JSON (UTF-8)") from None
    if V.model_names_in(text):
        raise SystemExit("protocol_register: refused: the file carries a model-name shape; it is never vendored")
    reg_path = root / V.REGISTER_REL
    with store_lock(data_path("interop", "protocol_register.json")):
        reg = V.read_register(root)
        row = next((r for r in reg["rows"] if r["namespace"] == ns), None)
        if add is not None:
            entry = _release_entry(row, add, commit, reg)
        elif row is None or not 0 <= index < len(row["schema_files"]):
            raise SystemExit("protocol_register: refused: the register names no such schema")
        else:
            entry = row["schema_files"][index]
        if not V.SCHEMA_PATH.match(entry["path"]):
            raise SystemExit("protocol_register: refused: only a schema under the schemas folder is vendored")
        target = root / entry["path"]
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data.replace(b"\r\n", b"\n"))
        entry.update({"sha256": sha, "commit": commit, "source_path": source_path,
                      "read_on": datetime.date.today().isoformat()})
        if add is not None:
            row["schema_files"].append(entry)
        reg_path.write_bytes((json.dumps(reg, indent=2, ensure_ascii=False) + "\n").encode("utf-8"))
    return entry["path"]


def _release_entry(row, name: str, commit: str, reg=None) -> dict:
    """A new entry for one file of a row's release (see the module). SystemExit with a fixed sentence when refused;
    nothing is written then."""
    from agentic_core.interop import versions as V
    rel = (row or {}).get("schema_release")
    if row is None or not isinstance(rel, dict):
        raise SystemExit("protocol_register: refused: --add is for a namespace whose register row declares a release")
    files = row["schema_files"]
    if len(files) >= rel["files_expected"]:
        raise SystemExit("protocol_register: refused: the release already names every file it declares")
    path = rel["folder"] + str(name)
    if not isinstance(name, str) or ".." in name or name.startswith("/") or not V.SCHEMA_PATH.match(path):
        raise SystemExit("protocol_register: refused: NAME is the file's name in the release's folder (lower-case, "
                         ".json, one subfolder at most)")
    #  review 1 of G22: a path any row names (not only this one's) is never taken
    named = {f.get("path") for r in ((reg or {}).get("rows") or [row]) for f in (r.get("schema_files") or [])}
    if path in named or any(f["path"] == path for f in files):
        raise SystemExit("protocol_register: refused: the register already names that file")
    done = {f["commit"] for f in files if f["sha256"] is not None}
    if done and commit not in done:
        raise SystemExit("protocol_register: refused: every file of a release is copied from one commit")
    return {"path": path, "source_repo": rel["source_repo"], "source_path": None, "commit": None, "sha256": None,
            "read_on": None}


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("check")
    v = sub.add_parser("vendor")
    v.add_argument("ns")
    v.add_argument("file")
    v.add_argument("--sha256", required=True)
    v.add_argument("--commit", required=True)
    v.add_argument("--source-path", required=True)
    v.add_argument("--index", type=int, default=0)
    v.add_argument("--add", default=None, help="a file of the row's release, by its name in the release's folder")
    a = ap.parse_args(argv)
    if a.cmd == "vendor":
        path = vendor(a.ns, pathlib.Path(a.file), a.sha256, a.commit, a.source_path, a.index, add=a.add)
        print(f"vendored {path}; run check, then commit the file and docs/PROTOCOL_REGISTER.json")
        return 0
    from agentic_core.interop import versions as V
    bad = problems()
    pend = V.pending() if not bad or not bad[0].startswith(V.REFUSE_REGISTER) else []
    for ns, p in pend:
        print(f"pending (the Owner's sitting (1)): {ns} {p}")
    if bad:
        print("FAIL - " + "; ".join(bad))
        return 1
    print(f"ok - the compatibility register is whole: every recorded schema is what it says; {len(pend)} pending")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
