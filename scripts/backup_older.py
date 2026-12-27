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


#  what only ever closes, a line at a time: the archive's lines and the live folder's are both kept
ENDS = ("erasure_journal.jsonl", "interop/peer_revocations.jsonl", "mcp/grants.ends.jsonl", "safeguarding_queue.jsonl")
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


def _both(copy: Path, live: Path):
    """The archive's lines the live store lacks, then the live store's, written over the restored copy. (Whether every live
    line was read, a damaged one being left out; whether the live store lacked one of the archive's.)"""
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
    return whole, any(x not in seen for x in was)


def _reopened(rel: str, copy: Path, live: Path) -> bool:
    """Whether the live store holds in force what the archive's says was ended: opened again since, or an older copy whose
    files bear the day they were copied. The accounts one by one, so an account's name is never read as an end."""
    if rel != "users.json":
        return bool(SN.ended_since(live, copy))
    try:
        a, b = read_json_strict(live, None), read_json_strict(copy, None)
    except StoreUnavailable:
        return False
    return isinstance(a, dict) and isinstance(b, dict) and any(_ended_in(a[n], b[n]) for n in a if n in b)


def _lacks(rel: str, copy: Path, live: Path) -> bool:
    try:
        return OC.lacks(rel, read_json_strict(copy, None), read_json_strict(live, None))
    except (StoreUnavailable, OSError):
        return False


def _consents(copy: Path, live: Path, old: bool):
    """The guardians' consents of both, in the restored copy, so nobody's no is lost whichever is the older: (whether the live
    store lacked something of the archive's), None when either does not read whole."""
    try:
        was, now = read_json_strict(copy, None), read_json_strict(live, None)
    except (StoreUnavailable, OSError):
        return None
    if not isinstance(was, dict) or not isinstance(now, dict) or not now:
        return None
    first, then = (was, now) if old else (now, was)
    both = CA.both_said(first, {k: v for k, v in then.items() if k != CA.CLOSED_KEY})
    lacked = any(both.get(k) != now.get(k) for k in both if k != CA.CLOSED_KEY)
    if lacked or old:
        copy.write_bytes(json.dumps(both, indent=2).encode("utf-8"))
    return lacked


def _waiting(into: Path) -> bool:
    """Whether the consents say child mode is closed and a child's guardian has not been asked yet."""
    try:
        said, users = read_json_strict(into / CA.CONSENT_NAME, None), read_json_strict(into / "users.json", None)
    except (StoreUnavailable, OSError):
        return True
    shut = said.get(CA.CLOSED_KEY) if isinstance(said, dict) else None
    if not shut:
        return False
    asked = shut.get("asked") if isinstance(shut, dict) else None
    return any(isinstance(a, dict) and isinstance(a.get("child"), dict) and a.get("user_id") not in (asked or {})
               and not (said.get(a.get("user_id")) or {}).get("withdrawn_at") for a in (users or {}).values())


def _erased(root, into: Path):
    """The name and account id of each erased account on record, or None when that record cannot be read whole."""
    out = {}
    try:
        if not root or not (root / "erasure_journal.jsonl").is_file():
            return None
        for p in (root / "erasure_journal.jsonl", into / "erasure_journal.jsonl"):
            for ln in p.read_text(encoding="utf-8").splitlines() if p.is_file() else ():
                e = json.loads(ln) if ln.strip() else {}
                if e.get("event") == "erased":
                    out[str(e["user_id"])] = str(e["name"])
    except (OSError, ValueError, KeyError, AttributeError):
        return None
    return out


def _still_named(p: Path, erased: dict) -> int:
    """How many of the erased a file still names, by the account id, or by the name standing whole in quotes."""
    raw = p.read_bytes()
    return sum(1 for uid, name in erased.items() if uid.encode("utf-8") in raw
               or any(json.dumps(name, ensure_ascii=a).encode("utf-8") in raw for a in (True, False)))


def _deleted(rel: str, live: Path) -> bool:
    """Whether a file missing from the live folder is one a person's act deletes: one file for each thing (a business, a
    recording, a change), in a folder that is still there. A store that is one file for everybody is never deleted."""
    parts = rel.split("/")
    least = {"org": 3, "migrations": 3, "notifications": 2, "qep_circle_recordings": 2, "change_control": 2}.get(parts[0])
    return least is not None and len(parts) >= least and (live / parts[0]).is_dir()


def _entries(p: Path):
    """How many entries a book the archive does not hold has, or None when it does not read whole."""
    try:
        d = read_json_strict(p, None)
    except (StoreUnavailable, OSError):
        return None
    return OC.lost_by(type(d)(), d) if isinstance(d, (dict, list)) else None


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
    A CHILD (review 2). Child mode is closed until each guardian is asked wherever a store that says who may reach a child
    (OC.CHILD_STORES) cannot be held against a live copy that is whole and newer. The guardians' consents are joined, as what
    only ever closes is, so neither copy's no is lost. An older copy of a child's facts is not kept beside: what was erased of
    a child would stay there, out of reach of every erasure.
    A book of money the archive takes back over a later entry is named, with how many it loses (FU-9906; None: it cannot be
    told, for the live book is not there, not whole, or in a folder no account proves to be this installation's).
    {"live": [...], "aside": [...], "alone": [...], "reopened": [...], "child": whether child mode is closed, "marker": whether
    the file that closes it has to stay, "from": the live folder or "", "stale": bool, "recordings": children's recordings left
    in the live folder, "erased": how many erased accounts are on record (None: not told), "holding": {a file put aside: how
    many of them it still names}, "books": [[path, how many], ...], "two_days": [book, ...],
    "lacked": [...], "more": those of them whose live copy also holds a decision the archive does not}.
    G193 (FU-3553): a live copy of a store that is only added to which lacks a decision the archive holds is an older copy, though its
    file bears a later day, or was cut: it is not taken, and "lacked" names it. The rest of the live folder is judged by its own times,
    and not called older for it.
    Review 1 of FU-9906 - the books that share entries (OC.JOINT) are taken from one place: where a pay run or another of them ended
    since is the live folder's, so are the rest that read whole there; "two_days" names each that is not. A book the live folder
    alone holds is named too."""
    names = OS.names()
    stamp = BS.FROM_BACKUP + ("".join(c for c in str(manifest.get("made_at") or "") if c.isalnum())[:20] or "unknown-time")
    root, proven = _live_folder(root, manifest, into)
    out = {"live": [], "aside": [], "alone": [], "reopened": [], "child": False, "marker": False,
           "from": str(root) if root else "", "stale": False, "recordings": 0, "erased": None, "holding": {}, "books": [], "two_days": [], "lacked": [], "more": []}
    unsure = False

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
        loses = (SN.lost_since(p, live) if there and proven else None) if OC.is_book(rel) and not p.name.endswith(".lock") else 0
        mine, t = held(rel), e.get("mtime_ns")
        old = there and isinstance(t, int) and live.stat().st_mtime_ns < t
        out["stale"] = out["stale"] or (mine and old)
        if there and mine and not old and _lacks(rel, p, live):
            out["lacked"].append(rel)
            if _lacks(rel, live, p):                            # review 2: a later no may stand there alone
                out["more"].append(rel)
            old = unsure = True                                 # this store alone
        child = rel in OC.CHILD_STORES
        opened = there and mine and _reopened(rel, p, live)
        if opened:
            out["reopened"].append(rel)
            unsure = unsure or child
        if there and rel in ENDS:
            out["live"].append(rel)
            whole, lacked = _both(p, live)
            if not whole:
                out["alone"].append(rel)
            unsure = unsure or rel in OC.JOINED and (lacked or not whole)
        elif there and rel == CA.CONSENT_NAME:
            lacked = _consents(p, live, old)
            if lacked is False and not old:             # nothing in the older copy that the live one does not say
                aside(rel, p)
                bring(rel)
            else:
                out["alone" if lacked is None else "live"].append(rel)
                unsure = True
        #  a users store's keys are names, and an account named "closed" is not a closed one
        #  a joint book of a folder no account proves to be this installation's stays the archive's, with the rest of them
        elif there and rel not in out["lacked"] and (rel != "users.json" and (proven or not OC.is_joint(rel)) and SN.ended_since(p, live)
                        and not (old and SN.ended_since(live, p))
                        or mine and not old and _whole(live, rel) and (not opened or rel == "users.json")):
            aside(rel, p)
            bring(rel)
        elif mine and ((OC.row(rel) or ("", ""))[1] == OC.CLOSED or proven and not there and _deleted(rel, root)):
            aside(rel, p)
        elif mine:
            if rel not in out["lacked"]:                        # that one was held against the live copy, and has its own words
                out["alone"].append(rel)
            unsure = unsure or child
        if loses != 0 and rel not in out["live"]:           # the archive's book stands, not the live one
            out["books"].append([rel, loses])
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
            elif rel not in have and OC.is_book(rel) and not SN.passing(q.name) and q.is_file():
                differs = True                          # a book begun since the backup: named, never passed over
                out["books"].append([rel, _entries(q) if proven else None])
    if any(OC.is_joint(rel) for rel in out["live"]):
        at = {OC.norm(e["path"]): e for e in manifest["files"]}
        for rel, n in list(out["books"]):
            if not OC.is_joint(rel):
                continue
            q, e = root.joinpath(*rel.split("/")), at.get(rel)
            t = (e or {}).get("mtime_ns")
            if proven and q.is_file() and _whole(q, rel) and not (isinstance(t, int) and q.stat().st_mtime_ns < t):
                if e:
                    aside(rel, written[e["path"]])
                bring(rel)
                out["books"].remove([rel, n])
            else:
                out["two_days"].append(rel)
    listed = {OC.norm(e["path"]).casefold() for e in manifest["files"]}
    if differs and listed & {"users.json", "child_consent.json"}:
        EP.restore_begun_in(into, "a backup")
        #  a file that closed child mode in the live folder or in the archive closes it here too
        shut = root and CA._closing_files(root) or any(n.startswith(CA.OLDER_COPY) for n in listed)
        if not root or out["stale"] or unsure or shut:
            out["child"], out["marker"] = True, not CA.close_child_mode(into, "a backup was restored")
        elif _waiting(into):                            # closed by an earlier restore: the answers given since stand
            out["child"] = True
    if root and (root / BS.LEFT_OUT).is_dir():
        out["recordings"] = sum(1 for q in (root / BS.LEFT_OUT).rglob("*") if q.is_file())
    erased = _erased(root, into)
    if erased is not None:
        out["erased"] = len(erased)
        kept = {p.relative_to(into).as_posix(): p for p in into.rglob("*") if p.is_file() and BS.FROM_BACKUP in p.name}
        out["holding"] = {rel: n for rel, p in kept.items() for n in [_still_named(p, erased)] if n}
    return out


def main(argv) -> int:
    ask = json.loads(Path(argv[0]).read_text(encoding="utf-8"))
    out = judge(Path(ask["root"]), ask["manifest"], {k: Path(v) for k, v in ask["written"].items()}, Path(ask["into"]))
    Path(argv[1]).write_bytes(json.dumps(out).encode("utf-8"))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
