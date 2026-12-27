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
from agentic_core.migration.restore import _ended_in  # noqa: E402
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
    Where it is not, nothing can tell. {"live": [...], "aside": [...], "alone": [...], "child": whether child mode is closed,
    "marker": whether the file that closes it has to stay, "same": bool, "recordings": children's recordings left in the live
    folder}.

    A CHILD (review 2 of G188). Child mode is closed until each guardian is asked wherever a store that says who may reach a
    child (OC.CHILD_STORES) cannot be held against a live copy that is whole and newer: no live folder, a live store gone or
    damaged, or a live folder that was itself put back from before the backup. What is only added to (OC.JOINED), and the
    guardians' consents, are joined, so neither copy's no is lost. An older copy of a child's facts is not kept beside: what
    was erased of a child would stay there, out of reach of every erasure."""
    names = OS.names()
    stamp = BS.FROM_BACKUP + ("".join(c for c in str(manifest.get("made_at") or "") if c.isalnum())[:20] or "unknown-time")
    try:
        same = root.is_dir() and Path(str(manifest.get("data_root"))).resolve() == root and any(root.iterdir())
    except OSError:
        same = False
    out = {"live": [], "aside": [], "alone": [], "child": False, "marker": False, "same": same, "recordings": 0}

    def held(rel):
        base = rel.rsplit("/", 1)[-1]
        if OS.is_one(rel, names) or base.endswith((".lock", ".tmp")) or base.startswith(".") or BS.FROM_BACKUP in base:
            return False
        return SN.never_put_back(rel) or bool(SN.CREDENTIAL.search(base))

    def aside(rel, p):
        if rel == CA.FACTS_NAME:
            os.unlink(p)
            return
        os.replace(p, p.with_name(p.name + stamp))
        out["aside"].append(rel + stamp)

    def bring(rel):
        p = into.joinpath(*rel.split("/"))
        p.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(root.joinpath(*rel.split("/")), p)
        out["live"].append(rel)
    differs, unsure = not same, False
    for e in manifest["files"]:
        p, rel = written[e["path"]], OC.norm(e["path"])
        live = root.joinpath(*rel.split("/"))
        there = same and live.is_file()
        if there and BS._sha256(live) == e["sha256"]:
            continue
        differs = True
        if BS.FROM_BACKUP in p.name:
            continue
        child = rel in OC.CHILD_STORES
        if there and (held(rel) and _whole(live) or SN.ended_since(p, live)):
            unsure = unsure or child and _live_is_older(live, p, e.get("mtime_ns"))
            was = p.read_bytes()
            aside(rel, p)
            bring(rel)
            if rel in (*OC.JOINED, CA.CONSENT_NAME) and _join(rel, was, p):
                unsure = True
                if rel in OC.JOINED:                    # every line of the older copy is in the joined one
                    os.unlink(p.with_name(p.name + stamp))
                    out["aside"].remove(rel + stamp)
        elif held(rel) and (same and not live.exists() and rel not in OC.LOST_NOT_ENDED
                            or (OC.row(rel) or ("", ""))[1] == OC.CLOSED):
            aside(rel, p)
            unsure = unsure or child
        elif held(rel):
            out["alone"].append(rel)
            unsure = unsure or child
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
    #  a file that closed child mode in the live folder or in the archive closes it here too
    files = same and CA._closing_files(root) or [e for e in manifest["files"]
                                                 if OC.norm(e["path"]).casefold().startswith(CA.OLDER_COPY)]
    if files or unsure or not same:
        out["child"], out["marker"] = True, not CA.close_child_mode(into, "a backup was restored")
    if same and (root / BS.LEFT_OUT).is_dir():
        out["recordings"] = sum(1 for q in (root / BS.LEFT_OUT).rglob("*") if q.is_file())
    return out


def _live_is_older(live: Path, copy: Path, changed) -> bool:
    """Whether the live store is the older of the two: last changed before the archive's was, or holding in force what the
    archive's says was ended (the accounts one by one, so an account's name is never read as an end)."""
    if isinstance(changed, int) and live.stat().st_mtime_ns < changed:
        return True
    a, b = read_json_strict(live, None), read_json_strict(copy, None)
    if live.name == "users.json" and isinstance(a, dict) and isinstance(b, dict):
        return any(_ended_in(a[n], b[n]) for n in a if n in b)
    return bool(_ended_in(a, b))


def _join(rel: str, was: bytes, now: Path) -> bool:
    """What the live store lacks of the archive's, added to the copy just brought: whether it lacked something."""
    if rel == CA.CONSENT_NAME:
        a, b = json.loads(was), json.loads(now.read_bytes())
        if not isinstance(a, dict) or not isinstance(b, dict):
            return True
        both = CA.both_said(b, {k: v for k, v in a.items() if k != CA.CLOSED_KEY})
        if both != b:
            _write(now, json.dumps(both, indent=2).encode("utf-8"))
        return both != b
    old = [ln for ln in was.split(b"\n") if ln.strip()]
    new = [ln for ln in now.read_bytes().split(b"\n") if ln.strip()]
    if set(old) <= set(new):
        return False
    _write(now, b"\n".join(old + [ln for ln in new if ln not in set(old)]) + b"\n")
    return True


def _write(p: Path, raw: bytes) -> None:
    tmp = p.with_name(f".{p.name}.joined.tmp")
    tmp.write_bytes(raw)
    os.replace(tmp, p)


def main(argv) -> int:
    ask = json.loads(Path(argv[0]).read_text(encoding="utf-8"))
    out = judge(Path(ask["root"]), ask["manifest"], {k: Path(v) for k, v in ask["written"].items()}, Path(ask["into"]))
    Path(argv[1]).write_bytes(json.dumps(out).encode("utf-8"))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
