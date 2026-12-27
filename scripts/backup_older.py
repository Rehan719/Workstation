"""WHAT A BACKUP'S RESTORE DOES FOR A PERSON'S NO (G188, FU-3551) - run by scripts/backup_stores.py restore, never by hand:

    python scripts/backup_older.py ASK.json ANSWER.json

ASK names the live data folder, the folder the archive was restored into, its manifest and where each file was written. It
writes only in the restored folder, and only reads the live one. It is a program of its own because the modules that know the
stores make files in their data folder as they load: it is run with a new empty one."""
from __future__ import annotations

import json
import os
import shutil
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "scripts"))

import backup_stores as BS  # noqa: E402
from agentic_core import older_copies as OC, owner_stores as OS  # noqa: E402
from agentic_core.auth import child_accounts as CA, erase_person as EP  # noqa: E402
from agentic_core.config import StoreUnavailable, read_json_strict  # noqa: E402
from agentic_core.ops import snapshots as SN  # noqa: E402


def _whole(p: Path) -> bool:
    """Whether a live store reads whole: one that does not says nothing of what was ended in it."""
    try:
        if p.suffix == ".json":
            read_json_strict(p, None)
        elif p.suffix == ".jsonl":
            for ln in p.read_text(encoding="utf-8").splitlines():
                if ln.strip():
                    json.loads(ln)
        return True
    except (StoreUnavailable, OSError, ValueError):
        return False


def judge(root: Path, manifest: dict, written: dict, into: Path) -> dict:
    """FU-3551 - what the archive would undo of a person's no since the backup (agentic_core/older_copies.py): a withdrawn
    consent, a returned approval, an ended account, a revoked key, an erased person. The folder is restored already, each file
    checked. Where the data folder the archive was made from is still there, the live copy of such a store is put in its place
    and the archive's is kept beside it under another name, and so is any other JSON store in which something was ended since.
    Where it is not, nothing can tell. A book of money the archive takes back over a later entry is named, with how many it
    loses (None: it cannot be told). {"live": [...], "aside": [...], "alone": [...], "child": the marker's name or "", "same": bool,
    "books": [[path, how many], ...]}."""
    names = OS.names()
    stamp = BS.FROM_BACKUP + ("".join(c for c in str(manifest.get("made_at") or "") if c.isalnum())[:20] or "unknown-time")
    try:
        same = root.is_dir() and Path(str(manifest.get("data_root"))).resolve() == root and any(root.iterdir())
    except OSError:
        same = False
    out = {"live": [], "aside": [], "alone": [], "child": "", "same": same, "books": []}

    def held(rel):
        base = rel.rsplit("/", 1)[-1]
        if OS.is_one(rel, names) or base.endswith((".lock", ".tmp")) or base.startswith(".") or BS.FROM_BACKUP in base:
            return False
        return SN.never_put_back(rel) or bool(SN.CREDENTIAL.search(base))

    def aside(rel, p):
        os.replace(p, p.with_name(p.name + stamp))
        out["aside"].append(rel + stamp)

    def bring(rel):
        p = into.joinpath(*rel.split("/"))
        p.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(root.joinpath(*rel.split("/")), p)
        out["live"].append(rel)
    differs = not same
    for e in manifest["files"]:
        p, rel = written[e["path"]], OC.norm(e["path"])
        live = root.joinpath(*rel.split("/"))
        there = same and live.is_file()
        if there and BS._sha256(live) == e["sha256"]:
            continue
        differs = True
        if BS.FROM_BACKUP in p.name:
            continue
        if OC.is_book(rel) and not p.name.endswith(".lock"):   # FU-9906: money goes back only with its later entries said
            n = SN.lost_since(p, live) if there else None
            if n != 0:
                out["books"].append([rel, n])
        if there and (held(rel) and _whole(live) or SN.ended_since(p, live)):
            aside(rel, p)
            bring(rel)
        elif held(rel) and (same and not live.exists() or (OC.row(rel) or ("", ""))[1] == OC.CLOSED):
            aside(rel, p)
        elif held(rel):
            out["alone"].append(rel)
    if same:
        have = {OC.norm(e["path"]) for e in manifest["files"]}
        for q in sorted(root.rglob("*")):
            rel = q.relative_to(root).as_posix()
            if rel not in have and BS.LEFT_OUT not in rel.split("/") and "ops_snapshots" not in rel.split("/") \
                    and q.is_file() and not q.is_symlink() and held(rel) and _whole(q):
                differs = True
                bring(rel)
    if differs and any(OC.norm(e["path"]) == "users.json" for e in manifest["files"]):
        EP.restore_begun_in(into, "a backup")
        if not same or CA.CONSENT_NAME in out["alone"]:
            (into / CA.OLDER_COPY).write_bytes(CA.OLDER_COPY_SAID.encode("utf-8"))
            out["child"] = CA.OLDER_COPY
    return out


def main(argv) -> int:
    ask = json.loads(Path(argv[0]).read_text(encoding="utf-8"))
    out = judge(Path(ask["root"]), ask["manifest"], {k: Path(v) for k, v in ask["written"].items()}, Path(ask["into"]))
    Path(argv[1]).write_bytes(json.dumps(out).encode("utf-8"))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
