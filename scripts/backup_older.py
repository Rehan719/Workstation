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


#  what only ever closes, a line at a time: the archive's lines and the live folder's are both kept
ENDS = ("erasure_journal.jsonl", "interop/peer_revocations.jsonl", "mcp/grants.ends.jsonl")
STOPS = ("lab/STOP", "organism_suspension.json")
#  a store that never empties by itself: an empty one was damaged
NEVER_EMPTY = ("users.json", "names_history.json")


def _whole(p: Path, rel: str = "") -> bool:
    """Whether a live store reads whole: one that does not says nothing of what was ended in it."""
    try:
        if p.suffix == ".json":
            return bool(read_json_strict(p, None)) or rel.casefold() not in NEVER_EMPTY
        if p.suffix == ".jsonl":
            for ln in p.read_text(encoding="utf-8").splitlines():
                if ln.strip():
                    json.loads(ln)
        return True
    except (StoreUnavailable, OSError, ValueError):
        return False


def _ids(p: Path) -> set:
    """The account ids of a users store; empty when it is not there, not whole, or holds none."""
    try:
        d = read_json_strict(p, None)
    except (StoreUnavailable, OSError):
        return set()
    return {str(a["user_id"]) for a in d.values() if isinstance(a, dict) and a.get("user_id")} if isinstance(d, dict) else set()


def _live_folder(root: Path, manifest: dict, into: Path):
    """(the live data folder, whether its accounts prove it): the folder in use (DATA_DIR), or the one the archive was made
    from, that holds an account of the archive's. A folder holding only other accounts is another installation's (a machine set
    up again at the same path): it says nothing of these people. Where no account can tell, the path the archive names is
    taken, and nothing missing from it is read as deleted. (None, False) when there is none."""
    try:
        named = Path(str(manifest.get("data_root"))).resolve()
    except (OSError, ValueError, RuntimeError):
        named = None
    was, unknown = _ids(into / "users.json"), None
    for p in dict.fromkeys(x for x in (root, named) if x is not None):
        if p == into or not p.is_dir() or not any(p.iterdir()):     # one that is there and cannot be read raises
            continue
        now = _ids(p / "users.json")
        if was & now:
            return p, True
        if p == named and not (was and now):
            unknown = p
    return unknown, False


def _both(copy: Path, live: Path) -> bool:
    """The archive's lines the live store lacks, then the live store's, written over the restored copy. True when every live
    line was read; a damaged one is left out."""
    def lines(p):
        out, whole = [], True
        for ln in p.read_text(encoding="utf-8", errors="replace").splitlines():
            if ln.strip():
                try:
                    json.loads(ln)
                    out.append(ln)
                except ValueError:
                    whole = False
        return out, whole
    (was, _), (now, whole) = lines(copy), lines(live)
    seen = set(now)
    copy.write_text("".join(ln + "\n" for ln in [x for x in was if x not in seen] + now), encoding="utf-8", newline="\n")
    return whole


def _deleted(rel: str, live: Path) -> bool:
    """Whether a file missing from the live folder is one a person's act deletes: one file for each thing (a business, a
    recording, a change), in a folder that is still there. A store that is one file for everybody is never deleted."""
    parts = rel.split("/")
    least = {"org": 3, "migrations": 3, "notifications": 2, "qep_circle_recordings": 2, "change_control": 2}.get(parts[0])
    return least is not None and len(parts) >= least and (live / parts[0]).is_dir()


def _files(root: Path, into: Path) -> list:
    """Every file of the live folder. A folder that cannot be read raises: what was ended in it would go unseen."""
    def cannot(exc):
        raise exc
    out = []
    for at, dirs, names in os.walk(root, onerror=cannot):
        dirs[:] = [d for d in dirs if d not in (BS.LEFT_OUT, "ops_snapshots") and Path(at, d) != into]
        out += [Path(at, n) for n in names]
    return sorted(out)


def judge(root: Path, manifest: dict, written: dict, into: Path) -> dict:
    """FU-3551 - what the archive would undo of a person's no since the backup (agentic_core/older_copies.py): a withdrawn
    consent, a returned approval, an ended account, a revoked key, an erased person. The folder is restored already, each file
    checked. Where the live data folder is still there (_live_folder), the live copy of such a store is put in its place and
    the archive's is kept beside it under another name, and so is any other JSON store in which something was ended since.
    Review 1 of G188: a live store that is missing, damaged or OLDER than the archive's (the folder was itself put back from
    an older copy) never takes the place of the archive's, which may hold the no; what only ever closes is kept from both.
    A book of money the archive takes back over a later entry is named, with how many it loses (FU-9906; None: it cannot be
    told, for the live book is not there, not whole, or in a folder no account proves to be this installation's).
    {"live": [...], "aside": [...], "alone": [...], "child": the marker's name or "", "from": the live folder or None, "stale": bool,
    "books": [[path, how many], ...]}."""
    names = OS.names()
    stamp = BS.FROM_BACKUP + ("".join(c for c in str(manifest.get("made_at") or "") if c.isalnum())[:20] or "unknown-time")
    root, proven = _live_folder(root, manifest, into)
    out = {"live": [], "aside": [], "alone": [], "child": "", "from": str(root) if root else "", "stale": False, "books": []}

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
    differs = root is None
    for e in manifest["files"]:
        p, rel = written[e["path"]], OC.norm(e["path"])
        live = root.joinpath(*rel.split("/")) if root else None
        there = live is not None and live.is_file()
        if there and BS._sha256(live) == e["sha256"]:
            continue
        differs = True
        if BS.FROM_BACKUP in p.name:
            continue
        if OC.is_book(rel) and not p.name.endswith(".lock"):
            n = SN.lost_since(p, live) if there and proven else None
            if n != 0:
                out["books"].append([rel, n])
        mine, t = held(rel), e.get("mtime_ns")
        old = there and isinstance(t, int) and live.stat().st_mtime_ns < t
        out["stale"] = out["stale"] or (mine and old)
        if there and rel in ENDS:
            out["live"].append(rel)
            if not _both(p, live):
                out["alone"].append(rel)
        #  a users store's keys are names, and an account named "closed" is not a closed one
        elif there and (rel != "users.json" and SN.ended_since(p, live) and not (old and SN.ended_since(live, p))
                        or mine and not old and _whole(live, rel)):
            aside(rel, p)
            bring(rel)
        elif mine and ((OC.row(rel) or ("", ""))[1] == OC.CLOSED or proven and not there and _deleted(rel, root)):
            aside(rel, p)
        elif mine:
            out["alone"].append(rel)
    if root:
        have = {OC.norm(e["path"]) for e in manifest["files"]}
        for q in _files(root, into):
            rel = q.relative_to(root).as_posix()
            #  an older live folder may still hold what was ended before the backup: only what closes is taken from it
            if rel not in have and BS.LEFT_OUT not in rel.split("/") and "ops_snapshots" not in rel.split("/") \
                    and q.is_file() and not q.is_symlink() and held(rel) and _whole(q, rel) \
                    and (not out["stale"] or rel in ENDS + STOPS):
                differs = True
                bring(rel)
    listed = {OC.norm(e["path"]).casefold() for e in manifest["files"]}
    if differs and listed & {"users.json", "child_consent.json"}:
        EP.restore_begun_in(into, "a backup")
        if not root or out["stale"] or CA.CONSENT_NAME in out["alone"]:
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
