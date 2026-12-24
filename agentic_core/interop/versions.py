"""W3301 (AP-02, P17.2; merged round G13) - THE COMPATIBILITY REGISTER'S READER: versions and vendored schemas.

docs/PROTOCOL_REGISTER.json holds one row per protocol namespace (A2A, AG_UI, A2UI, MCP, ACP_CLIENT, ACP_COMMERCE,
AP2, and the names this platform does not speak). Its rows are rows of THE ONE CAPABILITY REGISTER (integration I3):
scripts/capability_census.py reads them into docs/CAPABILITY_CENSUS.json as capabilities of kind "protocol", and no
second register of protocols exists. A person writes the register; scripts/protocol_register.py vendor (the Owner's
act at sitting (1)) is the only writer of a schema's sha256, and scripts/protocol_register.py check reads it whole.

negotiate(ns, offered) answers the pinned version or a fixed refusal. There is NO DOWNGRADE: a version below the
row's floor is refused with its own fixed answer, and any version the row does not list is refused. Nothing falls
back to a lower version.

G22 (W3318, FU-2868) - A RELEASE OF SEVERAL FILES. A protocol whose schema is published as several JSON files (A2UI 1.0
ships eleven) carries a `schema_release` on its row: {folder, source_repo, files_expected, note}. Each file of it is an
ordinary entry of schema_files under that folder (one subfolder at most), with its own source_path, commit, sha256 and
read date, written one by one by `scripts/protocol_register.py vendor NS FILE --add NAME ...` at the Owner's terminal
(the names are read from the release at the sitting, never guessed here). Every check of a single file holds for each
file of a release (its sha256, JSON only, no model-name shape, nothing unnamed under the folder), and a release adds
its own: no more files than it declares, no file outside its folder, one commit for every vendored file of it, and two
entries never name one path. A release is handed out only WHOLE: until every declared file is named and vendored the
namespace is pending (pending() lists what is missing) and schema() refuses each of its files.

schema(ns) hands out a vendored schema file ONLY when the file is present and the sha256 of its bytes (read with
CRLF as LF, so a Windows checkout's line endings do not change it) is the register's. A schema the register records
as pending (no sha256 yet: the Owner's sitting (1) has not vendored it), a file that is missing, and a file whose
sha256 differs are each refused with a fixed answer. Since the Owner's sitting G (23 Dec 2026) only MCP's is
pending; whatever needs a pending one refuses honestly until the Owner vendors it.

This module reads files only: it writes nothing, connects nowhere and imports no protocol library (the SDKs live
only in their own pinned worker environments, locks/worker/, decision C17 of 11 Dec)."""
from __future__ import annotations

import hashlib
import json
import pathlib
import re
from typing import Any, Dict, List, Optional, Tuple

ROOT = pathlib.Path(__file__).resolve().parents[2]
REGISTER_REL = "docs/PROTOCOL_REGISTER.json"
SCHEMAS_REL = "agentic_core/interop/schemas"
#  the internal legacy sketches of 2026-03 (W3300, AP-01): tracked records in this folder, hashed in place, never
#  vendored (the register names the two files; W3300's guard keeps their old names out of other files)
LEGACY_DIR = "packages/shared/schemas/"
LEGACY_FILE = re.compile(r"^packages/shared/schemas/[a-z0-9_]{1,40}\.json$")
STATUSES = ("built", "built_off", "not_built", "rejected", "retired_upstream", "legacy_internal")
#  a namespace this platform speaks or will speak: negotiate() answers its pin; the others are refused outright
SPOKEN = ("built", "built_off", "not_built")
NAMESPACE = re.compile(r"^[A-Z][A-Z0-9_]{1,40}$")
VERSION = re.compile(r"^[0-9][0-9A-Za-z.\-]{0,31}$")
SHA = re.compile(r"^[0-9a-f]{64}$")
COMMIT = re.compile(r"^[0-9a-f]{40}$")
SCHEMA_PATH = re.compile(r"^agentic_core/interop/schemas/[a-z0-9_]{1,40}/[0-9][0-9A-Za-z.\-]{0,31}/"
                         r"(?:[a-z0-9_\-]{1,40}/)?[a-z0-9_.\-]{1,80}\.json$")
#  G22 (FU-2868) - a release's folder, and its declared size
RELEASE_FOLDER = re.compile(r"^agentic_core/interop/schemas/[a-z0-9_]{1,40}/[0-9][0-9A-Za-z.\-]{0,31}/$")
RELEASE_KEYS = ("folder", "source_repo", "files_expected", "note")
RELEASE_MOST = 64
ROW_KEYS = ("namespace", "name", "status", "pinned_version", "accepted", "floor", "schema_files", "licence", "sdk",
            "refused_packages", "downgrade_policy", "our_modules", "activation_item", "note")
FILE_KEYS = ("path", "source_repo", "source_path", "commit", "sha256", "read_on")

REFUSE_REGISTER = "refused: the compatibility register could not be read whole, so no version is accepted"
REFUSE_NAMESPACE = "refused: not a protocol namespace of the compatibility register"
REFUSE_NOT_SPOKEN = ("refused: this namespace is not spoken here (rejected, retired upstream, or an internal legacy "
                     "name)")
REFUSE_LOWER = "refused: a version below the pinned floor is never accepted (no downgrade)"
REFUSE_UNKNOWN = "refused: not a version the compatibility register accepts for this namespace"
SCHEMA_PENDING = ("refused: this schema is pending: the Owner's sitting (1) vendors it from its pinned commit, and "
                  "until then nothing that needs it runs")
SCHEMA_MISSING = "refused: the vendored schema the register names is not present"
SCHEMA_MISMATCH = "refused: the vendored schema's sha256 is not the register's"
SCHEMA_NONE = "refused: the register names no schema file for this namespace"
SCHEMA_RELEASE_PENDING = ("refused: this schema is pending: its release is not yet whole (every file it declares named and "
                          "vendored at the Owner's sitting), and a release is handed out only whole")


class Refused(ValueError):
    """A fixed sentence; nothing was accepted or handed out."""


def sha256_lf(data: bytes) -> str:
    """The register's digest of a file: sha256 of its bytes with CRLF read as LF."""
    return hashlib.sha256(data.replace(b"\r\n", b"\n")).hexdigest()


def _problems_of_row(row: Any) -> List[str]:
    if not isinstance(row, dict):
        return ["a row is not an object"]
    out: List[str] = []
    ns = row.get("namespace")
    if not isinstance(ns, str) or not NAMESPACE.match(ns):
        return ["a row's namespace is not a register name"]
    missing = [k for k in ROW_KEYS if k not in row]
    if missing:
        out.append(f"{ns}: the row lacks {', '.join(missing)}")
    if row.get("status") not in STATUSES:
        out.append(f"{ns}: status is one of {', '.join(STATUSES)}")
    spoken = row.get("status") in SPOKEN
    pin, acc, floor = row.get("pinned_version"), row.get("accepted"), row.get("floor")
    if spoken:
        if not (isinstance(pin, str) and VERSION.match(pin)):
            out.append(f"{ns}: a spoken namespace has a pinned version")
        if not (isinstance(acc, list) and acc and all(isinstance(v, str) and VERSION.match(v) for v in acc)
                and pin in acc):
            out.append(f"{ns}: accepted lists its versions, the pin among them")
        if not (isinstance(floor, str) and _key(floor) is not None):
            out.append(f"{ns}: a spoken namespace has a floor")
        elif isinstance(acc, list) and any(_key(v) is None or _key(v) < _key(floor) for v in acc if isinstance(v, str)):
            out.append(f"{ns}: an accepted version is below the floor")
    elif acc not in ([], None) or pin is not None:
        out.append(f"{ns}: a namespace not spoken here pins and accepts nothing")
    files = row.get("schema_files")
    if not isinstance(files, list):
        out.append(f"{ns}: schema_files is a list")
        files = []
    for f in files:
        if not isinstance(f, dict) or any(k not in f for k in FILE_KEYS):
            out.append(f"{ns}: a schema file names {', '.join(FILE_KEYS)}")
            continue
        p = f.get("path")
        if not (isinstance(p, str) and (SCHEMA_PATH.match(p) or LEGACY_FILE.match(p))):
            out.append(f"{ns}: a schema file lives under {SCHEMAS_REL}/<ns>/<version>/ (or is a legacy record)")
        if f.get("sha256") is not None and not (isinstance(f["sha256"], str) and SHA.match(f["sha256"])):
            out.append(f"{ns}: a schema's sha256 is 64 lower-case hex digits, or null while pending")
        if f.get("commit") is not None and not (isinstance(f["commit"], str) and COMMIT.match(f["commit"])):
            out.append(f"{ns}: a schema's commit is a full 40-digit commit id, or null while pending")
        if not LEGACY_FILE.match(str(p)) and f.get("sha256") is not None and f.get("commit") is None:
            out.append(f"{ns}: a vendored schema names the commit it was copied from")
    rel = row.get("schema_release")
    if rel is not None:
        if not isinstance(rel, dict) or any(k not in rel for k in RELEASE_KEYS) or any(k not in RELEASE_KEYS for k in rel):
            out.append(f"{ns}: a schema release names {', '.join(RELEASE_KEYS)} and nothing else")
        else:
            n = rel.get("files_expected")
            if not (isinstance(rel.get("folder"), str) and RELEASE_FOLDER.match(rel["folder"])
                    and rel["folder"].split("/")[3] == str(ns).lower()):
                #  review 1 of G22: the namespace's own folder, never another's
                out.append(f"{ns}: a release's folder is {SCHEMAS_REL}/<ns>/<version>/")
            if not (isinstance(n, int) and not isinstance(n, bool) and 2 <= n <= RELEASE_MOST):
                out.append(f"{ns}: a release declares how many files it has (2 to {RELEASE_MOST})")
            elif len(files) > n:
                out.append(f"{ns}: the release names more files than it declares")
            folder = str(rel.get("folder"))
            if any(isinstance(f, dict) and not str(f.get("path", "")).startswith(folder) for f in files):
                out.append(f"{ns}: a file of a release lies under its folder")
            commits = {f.get("commit") for f in files if isinstance(f, dict) and f.get("sha256") is not None}
            if len(commits) > 1:
                out.append(f"{ns}: every vendored file of a release is copied from one commit")
    paths = [f.get("path") for f in files if isinstance(f, dict)]
    if len(set(paths)) != len(paths):
        out.append(f"{ns}: two schema entries name one path")
    if not isinstance(row.get("refused_packages"), list):
        out.append(f"{ns}: refused_packages is a list")
    return out


def read_register(root: Optional[pathlib.Path] = None) -> Dict[str, Any]:
    """The register read whole and checked; Refused(REFUSE_REGISTER) when it cannot be."""
    base = pathlib.Path(root or ROOT)
    try:
        reg = json.loads((base / REGISTER_REL).read_bytes().decode("utf-8"))
    except (OSError, UnicodeDecodeError, ValueError):
        raise Refused(REFUSE_REGISTER) from None
    rows = reg.get("rows") if isinstance(reg, dict) else None
    if not isinstance(rows, list) or not rows:
        raise Refused(REFUSE_REGISTER)
    problems = [p for r in rows for p in _problems_of_row(r)]
    names = [r.get("namespace") for r in rows if isinstance(r, dict)]
    if len(set(names)) != len(names):
        problems.append("two rows name one namespace")
    #  review 1 of G22: two entries never name one path in ANY two rows (a release's file in another namespace's place
    #  would be written over that namespace's vendored schema)
    every = [str(f.get("path")) for r in rows if isinstance(r, dict) and isinstance(r.get("schema_files"), list)
             for f in r["schema_files"] if isinstance(f, dict)]
    if len(set(every)) != len(every):
        problems.append("two schema entries name one path")
    if problems:
        raise Refused(REFUSE_REGISTER + ": " + "; ".join(problems[:5]))
    return reg


def rows(root: Optional[pathlib.Path] = None) -> Dict[str, Dict[str, Any]]:
    return {r["namespace"]: r for r in read_register(root)["rows"]}


def _key(version: str) -> Optional[Tuple[int, ...]]:
    """A version as numbers for the floor's comparison ("1.0.1" -> (1, 0, 1); "2026-07-28" -> (2026, 7, 28)), or None
    for anything else. Trailing zeros do not count: "1" and "1.0" are one version."""
    if not isinstance(version, str) or not re.match(r"^\d+(?:[.\-]\d+){0,3}$", version):
        return None
    parts = [int(x) for x in re.split(r"[.\-]", version)]
    while len(parts) > 1 and parts[-1] == 0:
        parts.pop()
    return tuple(parts)


def negotiate(ns: Any, offered: Any, root: Optional[pathlib.Path] = None) -> Dict[str, Any]:
    """{"ok": True, "version": the pin} for an accepted version, else {"ok": False, "refusal": a fixed sentence}.
    Never a fallback: an offer below the floor is refused (REFUSE_LOWER), and so is any other version not listed."""
    try:
        reg = rows(root)
    except Refused:
        return {"ok": False, "refusal": REFUSE_REGISTER}
    row = reg.get(ns) if isinstance(ns, str) else None
    if row is None:
        return {"ok": False, "refusal": REFUSE_NAMESPACE}
    if row["status"] not in SPOKEN:
        return {"ok": False, "refusal": REFUSE_NOT_SPOKEN}
    if not isinstance(offered, str) or not VERSION.match(offered):
        return {"ok": False, "refusal": REFUSE_UNKNOWN}
    k, floor = _key(offered), _key(row["floor"])
    if k is not None and floor is not None and k < floor:
        return {"ok": False, "refusal": REFUSE_LOWER}
    if offered not in row["accepted"]:
        return {"ok": False, "refusal": REFUSE_UNKNOWN}
    return {"ok": True, "version": row["pinned_version"], "offered": offered}


def implemented(root: Optional[pathlib.Path] = None) -> List[str]:
    """The namespaces the register marks built (on and serving): what /backbone/register and /backbone/health may
    call implemented. Empty when the register cannot be read: nothing is claimed then."""
    try:
        return sorted(ns for ns, r in rows(root).items() if r["status"] == "built")
    except Refused:
        return []


def _inside(base: pathlib.Path, rel: str) -> Optional[pathlib.Path]:
    p = (base / rel)
    try:
        real = pathlib.Path(p).resolve()
        real.relative_to(base.resolve())
    except (OSError, ValueError):
        return None
    return real


def schema(ns: Any, root: Optional[pathlib.Path] = None, index: int = 0) -> pathlib.Path:
    """The vendored schema file of this namespace, checked against the register's sha256. Refused: pending, missing,
    a mismatch, or a namespace that names no file."""
    base = pathlib.Path(root or ROOT)
    reg = rows(base)
    row = reg.get(ns) if isinstance(ns, str) else None
    if row is None:
        raise Refused(REFUSE_NAMESPACE)
    files = row["schema_files"]
    if row.get("schema_release") is not None and not release_whole(row):
        raise Refused(SCHEMA_RELEASE_PENDING)
    if not files or not 0 <= index < len(files):
        raise Refused(SCHEMA_NONE)
    return _checked(base, files[index])


def _checked(base: pathlib.Path, f: Dict[str, Any]) -> pathlib.Path:
    """One file of the register, checked by itself: pending, missing or of another sha256 refused."""
    if f["sha256"] is None:
        raise Refused(SCHEMA_PENDING)
    real = _inside(base, f["path"])
    if real is None or not real.is_file():
        raise Refused(SCHEMA_MISSING)
    if not _same(sha256_lf(real.read_bytes()), f["sha256"]):
        raise Refused(SCHEMA_MISMATCH)
    return real


def _same(a: str, b: str) -> bool:
    import hmac
    return hmac.compare_digest(str(a).encode("ascii", "replace"), str(b).encode("ascii", "replace"))


def model_names_in(text: str) -> List[str]:
    """Model-name shapes in a text (P15.4's list, agentic_core/model_tag.py): a vendored file carries none."""
    from agentic_core.model_tag import MODEL_ID
    return sorted({m.group(0) for m in MODEL_ID.finditer(text)})


def release_whole(row: Dict[str, Any]) -> bool:
    """Whether a row's release has every declared file named and vendored (a row without a release: True)."""
    rel = row.get("schema_release")
    if rel is None:
        return True
    files = row["schema_files"]
    return len(files) == rel["files_expected"] and all(f["sha256"] is not None for f in files)


def pending(root: Optional[pathlib.Path] = None) -> List[Tuple[str, str]]:
    """(namespace, path) of every schema still pending the Owner's sitting (1); for a release, each named file not yet
    vendored, and its folder with the count of files not yet named."""
    out = []
    for ns, r in sorted(rows(root).items()):
        out += [(ns, f["path"]) for f in r["schema_files"] if f["sha256"] is None]
        rel = r.get("schema_release")
        if rel is not None and len(r["schema_files"]) < rel["files_expected"]:
            missing = rel["files_expected"] - len(r["schema_files"])
            out.append((ns, f"{rel['folder']} ({missing} of the release's {rel['files_expected']} files not yet named "
                            "and vendored)"))
    return out


def release_state(ns: Any, root: Optional[pathlib.Path] = None) -> Dict[str, Any]:
    """A namespace's schema as a whole: {"state": "whole" | "pending" | "refused" | "none", "files", "expected",
    "paths" (when whole), "why"}. Whole only when every file is present with the register's sha256."""
    base = pathlib.Path(root or ROOT)
    try:
        row = rows(base).get(ns) if isinstance(ns, str) else None
    except Refused as r:
        return {"state": "refused", "why": str(r)}
    if row is None:
        return {"state": "refused", "why": REFUSE_NAMESPACE}
    rel = row.get("schema_release")
    files = row["schema_files"]
    expected = rel["files_expected"] if rel is not None else len(files)
    said = {"files": sum(1 for f in files if f["sha256"] is not None), "expected": expected}
    if not files and rel is None:
        return {"state": "none", "why": SCHEMA_NONE, **said}
    if not release_whole(row) or any(f["sha256"] is None for f in files):
        return {"state": "pending", "why": SCHEMA_RELEASE_PENDING if rel is not None else SCHEMA_PENDING, **said}
    try:
        paths = [schema(ns, base, i).relative_to(base.resolve()).as_posix() for i in range(len(files))]
    except Refused as r:
        return {"state": "refused", "why": str(r), **said}
    return {"state": "whole", "paths": paths, **said}


def verify(root: Optional[pathlib.Path] = None) -> List[str]:
    """Every problem with the vendored schemas: a recorded file missing or of another sha256, a file under the
    schemas folder the register does not name, a model-name shape in a vendored file. Pending files are not problems
    (they are listed by pending()); [] when every recorded file is what the register says."""
    base = pathlib.Path(root or ROOT)
    try:
        reg = rows(base)
    except Refused as r:
        return [str(r)]
    out: List[str] = []
    named = set()
    for ns, r in sorted(reg.items()):
        for i, f in enumerate(r["schema_files"]):
            named.add(f["path"])
            if f["sha256"] is None:
                continue
            try:
                p = _checked(base, f)
            except Refused as e:
                out.append(f"{ns} {f['path']}: {e}")
                continue
            raw = p.read_bytes()
            try:                                        # G22 (FU-2868): a vendored file is JSON, each one checked
                json.loads(raw.decode("utf-8"))
            except (UnicodeDecodeError, ValueError):
                out.append(f"{ns} {f['path']}: a vendored file is JSON (UTF-8)")
            found = model_names_in(raw.decode("utf-8", "replace"))
            if found:
                out.append(f"{ns} {f['path']}: a vendored file carries a model-name shape ({len(found)} found)")
    folder = base / SCHEMAS_REL
    if folder.is_dir():
        for p in sorted(folder.rglob("*")):
            if p.is_file() and p.name not in (".gitkeep", "README.md"):
                rel = p.relative_to(base).as_posix()
                if rel not in named:
                    out.append(f"{rel}: a file under the schemas folder that the register does not name")
    return out
