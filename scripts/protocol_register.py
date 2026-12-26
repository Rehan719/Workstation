"""W3301 (AP-02, P17.2; merged round G13) - THE COMPATIBILITY REGISTER'S CHECK AND THE SCHEMAS' VENDORING.

    python scripts/protocol_register.py check
    python scripts/protocol_register.py vendor NS FILE --sha256 HEX --commit COMMIT --source-path PATH [--index N]
    python scripts/protocol_register.py vendor NS FILE --add NAME --sha256 HEX --commit COMMIT --source-path PATH
    python scripts/protocol_register.py vendor-release NS CHECKOUT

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
other vendored files were copied from. Run once per file; `check` lists the release pending until it is whole.

G85 (FU-2866, FU-2867) - A STORED FILE MADE FROM ANOTHER (agentic_core/interop/derive.py). MCP 2026-07-28: the Owner's
ruling of 23 Dec 2026 (decision sheet A4) pins the published schema by its sha256; `vendor MCP FILE ...` with that
file writes it with its example values that carry model-name shapes removed, records the published file's sha256
(upstream_sha256) beside the stored file's (sha256) and what was removed, and refuses if any shape is left: the
model-name rule is not loosened, and the published file is never written. `check --upstream FILE` re-derives the
stored file from the published one handed in. A2A 1.0.1: `vendor A2A a2a.proto ... --index 1` vendors the proto
(read whole by the standard-library reader agentic_core/interop/proto_schema.py) and writes a2a_from_proto.json,
generated from it by that pinned generator; check regenerates it every time. A generated file is never vendored by
hand. (G93's landing, W3425: a2a.json, index 0, is the published bundle the Owner vendored, not generated; FU-2867.)

G44b's review 1 (FU-3449) - A PUBLISHED FILE WHOSE EXAMPLES WRITE A PERSON. `vendor NS FILE ... --rule
personal_examples_removed/1`, on an entry vendored as published, stores the same published file (its sha256 must be the one the
entry records) with those example values removed and records both sha256 and each pointer, as MCP's. The Owner's act, as every
vendor is; `check` names each stored file that still writes an e-mail address and does not fail on it.
    python scripts/protocol_register.py vendor NS FILE --sha256 HEX --commit COMMIT --source-path PATH --rule RULE

G160 (FU-2869, FU-3449, FU-3450) - A RELEASE DECLARED FILE BY FILE (versions.py). `vendor-release NS CHECKOUT` is the same
act of the Owner's, refused in the same places, for every file of the release still pending: CHECKOUT is the publisher's
repository checked out at the declared commit, each file is read at its declared source_path, and all of them are read,
held to the declared sha256 and made (a made-up person's examples removed by --rule's own rule where the declaration
names it, a file already stored as published included) before one is written:
one refusal and nothing changes. A file already stored as declared is left alone, so running it twice is safe."""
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


def problems(root: pathlib.Path = ROOT, upstream: Optional[List[pathlib.Path]] = None) -> List[str]:
    from agentic_core.interop import versions as V
    from agentic_core.lab import ext_runner
    try:
        rows = V.rows(root)
    except V.Refused as r:
        return [str(r)]
    out = V.verify(root, upstream)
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


def addresses_kept(root: pathlib.Path = ROOT) -> List[str]:
    """FU-3449: every vendored file that writes an e-mail address (a publisher's example of a person)."""
    from agentic_core.interop import derive
    from agentic_core.interop import versions as V
    return [f["path"] for _ns, r in sorted(V.rows(root).items()) for f in r["schema_files"]
            if f["sha256"] is not None and (root / f["path"]).is_file()
            and derive.EMAIL.search((root / f["path"]).read_text(encoding="utf-8"))]


def _terminal(terminal_check=None) -> None:
    """The Owner's own terminal, or SystemExit (see the module)."""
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


def _published(file: pathlib.Path, sha: str) -> tuple:
    """A published file's (bytes, text), held to its sha256; SystemExit with a fixed sentence when refused."""
    from agentic_core.interop import versions as V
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
    except UnicodeDecodeError:
        raise SystemExit("protocol_register: refused: a vendored schema is JSON (UTF-8)") from None
    return data, text


def vendor(ns: str, file: pathlib.Path, sha: str, commit: str, source_path: str, index: int = 0,
           root: pathlib.Path = ROOT, terminal_check=None, add: Optional[str] = None,
           rule: Optional[str] = None) -> str:
    """Copy one schema into place and record it. Returns the path written; SystemExit with a fixed sentence when
    refused (nothing written then)."""
    from agentic_core.config import data_path, store_lock
    from agentic_core.interop import versions as V
    _terminal(terminal_check)
    if not (isinstance(sha, str) and V.SHA.match(sha)) or not (isinstance(commit, str) and V.COMMIT.match(commit)):
        raise SystemExit("protocol_register: refused: --sha256 is 64 lower-case hex digits and --commit a full commit id")
    if not isinstance(source_path, str) or not re.match(r"^[A-Za-z0-9_./\-]{1,200}$", source_path) or ".." in source_path:
        raise SystemExit("protocol_register: refused: --source-path is the file's path inside its repository")
    data, text = _published(file, sha)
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
        if add is None and rule is None and "declared" in (row.get("schema_release") or {}):
            raise SystemExit("protocol_register: refused: this release is declared file by file: vendor-release, or --add NAME")
        if not V.SCHEMA_PATH.match(entry["path"]):
            raise SystemExit("protocol_register: refused: only a schema under the schemas folder is vendored")
        if add is not None:
            _as_declared(row, add, entry, sha, commit, source_path)
        if rule is not None:
            _take_rule(entry, rule, sha, commit, source_path)
        #  G85 (FU-2866, FU-2867): what is written is decided by the entry's form, every refusal before any write
        writes = _made(row, entry, data, text, sha, commit, source_path, root)
        for path, body in writes:
            target = root / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(body)
        if add is not None:
            row["schema_files"].append(entry)
        reg_path.write_bytes((json.dumps(reg, indent=2, ensure_ascii=False) + "\n").encode("utf-8"))
    return entry["path"]


def _as_declared(row: dict, name: str, entry: dict, sha: str, commit: str, source_path: str) -> None:
    """G160 - one file of a declared release: exactly the published file, commit and path declared, and the entry given the
    rule its declaration names. A release without a declaration: nothing to hold it to."""
    d = row["schema_release"].get("declared")
    if d is None:
        return
    f = next((x for x in d["files"] if x["name"] == name), None)
    if f is None or (sha, commit, source_path) != (f["sha256"], d["commit"], f["source_path"]):
        raise SystemExit("protocol_register: refused: not the published file, commit and path this release declares under "
                         "that name; nothing was written")
    if f["rule"]:
        entry["derived_from"] = {"rule": f["rule"], "upstream_sha256": f["sha256"], "removed": None, "ruling": d["ruling"]}


def vendor_release(ns: str, checkout: pathlib.Path, root: pathlib.Path = ROOT, terminal_check=None) -> List[str]:
    """G160 - every pending file of a declared release, from the publisher's repository checked out at the declared
    commit (see the module). All or none. Returns the paths written; [] when nothing is pending."""
    from agentic_core.config import data_path, store_lock
    from agentic_core.interop import versions as V
    _terminal(terminal_check)
    with store_lock(data_path("interop", "protocol_register.json")):
        reg = V.read_register(root)
        row = next((r for r in reg["rows"] if r["namespace"] == ns), None)
        if row is None or "declared" not in (row.get("schema_release") or {}):
            raise SystemExit("protocol_register: refused: no release of that namespace is declared file by file")
        d, folder, writes = row["schema_release"]["declared"], row["schema_release"]["folder"], []
        for f, _why in V.declared_left(row):
            data, text = _published(pathlib.Path(checkout) / f["source_path"], f["sha256"])
            entry = next((e for e in row["schema_files"] if e["path"] == folder + f["name"]), None)
            if entry is None:
                entry = _release_entry(row, f["name"], d["commit"], reg)
                row["schema_files"].append(entry)
                _as_declared(row, f["name"], entry, f["sha256"], d["commit"], f["source_path"])
            elif entry["sha256"] is not None:                # stored as published: --rule's own act (FU-3449)
                _take_rule(entry, f["rule"], f["sha256"], d["commit"], f["source_path"])
            writes += _made(row, entry, data, text, f["sha256"], d["commit"], f["source_path"], root)
        for path, body in writes:
            (root / path).parent.mkdir(parents=True, exist_ok=True)
            (root / path).write_bytes(body)
        if writes:
            (root / V.REGISTER_REL).write_bytes((json.dumps(reg, indent=2, ensure_ascii=False) + "\n").encode("utf-8"))
    return [p for p, _b in writes]


def _take_rule(entry: dict, rule: str, sha: str, commit: str, source_path: str) -> None:
    """G44b's review 1 (FU-3449): an entry vendored as published takes the rule that removes a made-up person's examples.
    The file handed in must be the very one the entry records. In memory only; SystemExit when refused."""
    from agentic_core.interop import derive
    from agentic_core.interop import versions as V
    if rule != derive.PERSONAL_REMOVED:
        raise SystemExit(f"protocol_register: refused: --rule is {derive.PERSONAL_REMOVED}; the others are the register's")
    if "derived_from" in entry or entry.get("sha256") is None:
        raise SystemExit("protocol_register: refused: --rule is for an entry vendored as it was published")
    if not V._same(sha, entry["sha256"]) or (commit, source_path) != (entry["commit"], entry["source_path"]):
        raise SystemExit("protocol_register: refused: this is not the published file the entry records (its sha256, commit "
                         "and path); nothing was written")
    entry["derived_from"] = {"rule": rule, "upstream_sha256": sha, "removed": None,
                             "ruling": "the Owner's vendor act at their own terminal, "
                                       f"{datetime.date.today().isoformat()} (FU-3449)"}


def _made(row, entry: dict, data: bytes, text: str, sha: str, commit: str, source_path: str,
          root: pathlib.Path = ROOT) -> List[tuple]:
    """The files one vendor writes, [(path, bytes)], with the register's entries updated in memory; SystemExit with a
    fixed sentence (nothing written) when refused. A plain entry: the file itself, which is JSON and carries no
    model-name shape. G85 (FU-2866) an examples_removed entry: the published file must be the one the Owner's ruling
    pins; the stored file is the rule's output (agentic_core/interop/derive.py), refused if any model-name shape is
    left; the published file itself is never written. G85 (FU-2867) a .proto entry: read whole by the standard-library
    reader, with no model-name shape; each entry generated from it is regenerated by the pinned generator and written
    with it. A generated entry is never vendored by hand."""
    from agentic_core.interop import derive, proto_schema
    from agentic_core.interop import versions as V
    today = datetime.date.today().isoformat()
    d = entry.get("derived_from") or {}
    if d.get("rule") == proto_schema.RULE:
        raise SystemExit("protocol_register: refused: this file is generated from " + str(d.get("from")) + "; vendor "
                         "that file (--index of its entry) and this one is made from it")
    if d.get("rule") in derive.REMOVALS:
        if not V._same(sha, d["upstream_sha256"]):
            raise SystemExit("protocol_register: refused: the published file is not the one the ruling pins (its "
                             "upstream_sha256); nothing was written")
        try:
            body, removed = derive.REMOVALS[d["rule"]](data)
        except derive.DeriveRefused as e:
            raise SystemExit("protocol_register: " + str(e)) from None
        entry.update({"sha256": V.sha256_lf(body), "commit": commit, "source_path": source_path, "read_on": today})
        d["removed"] = removed
        print(f"removed {len(removed)} example value(s) ({d['rule']}); the published file's sha256 "
              f"{sha} and the stored file's {entry['sha256']} are both recorded")
        return [(entry["path"], body)]
    if V.model_names_in(text):
        raise SystemExit("protocol_register: refused: the file carries a model-name shape; it is never vendored")
    if entry["path"].endswith(".proto"):
        try:
            proto_schema.parse(text.replace("\r\n", "\n"))
        except proto_schema.ProtoRefused as e:
            raise SystemExit("protocol_register: " + str(e)) from None
        out = [(entry["path"], data.replace(b"\r\n", b"\n"))]
        gen_sha = V.sha256_lf((root / V.GENERATOR_REL).read_bytes())
        for g in (row or {}).get("schema_files") or []:
            gd = g.get("derived_from") or {}
            if gd.get("rule") != proto_schema.RULE or gd.get("from") != entry["path"]:
                continue
            if not V._same(gen_sha, gd["generator_sha256"]):
                raise SystemExit("protocol_register: refused: the generator's sha256 is not the one the register pins; "
                                 "nothing was written")
            made = proto_schema.json_schema(text.replace("\r\n", "\n"))
            if V.model_names_in(made.decode("utf-8")):
                raise SystemExit("protocol_register: refused: the generated schema carries a model-name shape")
            g.update({"sha256": V.sha256_lf(made), "commit": commit, "source_path": source_path, "read_on": today})
            out.append((g["path"], made))
        entry.update({"sha256": sha, "commit": commit, "source_path": source_path, "read_on": today})
        return out
    try:
        json.loads(text)
    except ValueError:
        raise SystemExit("protocol_register: refused: a vendored schema is JSON (UTF-8)") from None
    entry.update({"sha256": sha, "commit": commit, "source_path": source_path, "read_on": today})
    return [(entry["path"], data.replace(b"\r\n", b"\n"))]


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
    if not isinstance(name, str) or ".." in name or name.startswith("/") or not V.SCHEMA_PATH.match(path) or \
            not name.endswith(".json"):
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
    c = sub.add_parser("check")
    c.add_argument("--upstream", action="append", default=[],
                   help="G85: a published file an examples_removed entry pins, to re-derive the stored file from")
    v = sub.add_parser("vendor")
    v.add_argument("ns")
    v.add_argument("file")
    v.add_argument("--sha256", required=True)
    v.add_argument("--commit", required=True)
    v.add_argument("--source-path", required=True)
    v.add_argument("--index", type=int, default=0)
    v.add_argument("--add", default=None, help="a file of the row's release, by its name in the release's folder")
    v.add_argument("--rule", default=None, help="FU-3449: take a made-up person's examples out of a file already vendored")
    r = sub.add_parser("vendor-release")
    r.add_argument("ns")
    r.add_argument("checkout", help="the publisher's repository, checked out at the declared commit")
    a = ap.parse_args(argv)
    if a.cmd == "vendor-release":
        done = vendor_release(a.ns, pathlib.Path(a.checkout))
        print("\n".join(f"vendored {p}" for p in done) or f"nothing of {a.ns} is pending; nothing was written")
        return 0
    if a.cmd == "vendor":
        path = vendor(a.ns, pathlib.Path(a.file), a.sha256, a.commit, a.source_path, a.index, add=a.add,
                      rule=a.rule)
        print(f"vendored {path}; run check, then commit the file and docs/PROTOCOL_REGISTER.json")
        return 0
    from agentic_core.interop import versions as V
    bad = problems(upstream=[pathlib.Path(u) for u in a.upstream])
    pend = V.pending() if not bad or not bad[0].startswith(V.REFUSE_REGISTER) else []
    for rel in ([] if bad else addresses_kept()):
        print(f"to do (the Owner's vendor --rule, FU-3449): {rel} still writes a made-up person's e-mail address")
    for ns, p in pend:
        print(f"pending (the Owner's sitting (1)): {ns} {p}")
    if bad:
        print("FAIL - " + "; ".join(bad))
        return 1
    print(f"ok - the compatibility register is whole: every recorded schema is what it says; {len(pend)} pending")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
