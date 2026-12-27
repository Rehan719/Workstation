"""Back up, verify and restore Workstation's file stores (W918, FU-742 part 1).

Every store is a file under one data root: WORKSTATION_DATA_DIR where it is set, otherwise DATA_DIR, otherwise the
repository's data/ folder (agentic_core/store_paths.py; W893). This tool reads that root the way the stores do, by
importing the same two modules, never by a path of its own.

    python scripts/backup_stores.py backup --to D:\\workstation-backups
    python scripts/backup_stores.py verify D:\\workstation-backups\\workstation-stores-<time>.zip
    python scripts/backup_stores.py restore D:\\workstation-backups\\workstation-stores-<time>.zip --into D:\\restored-data

Stop the backend first. A store written during the copy is copied as it was at that moment, and two stores that
change together can be caught between their writes.

backup writes one archive holding every file under the data root (but a child's kept recordings, LEFT_OUT) and a manifest of each file's size and SHA-256,
computed from the bytes written into the archive. It refuses, and writes nothing, when:
- the destination is inside the repository: the archive holds the stores, personal data among them, and data/ is
  never committed;
- the destination is inside the data root, where the next backup would contain this one;
- the data root holds no file: a backup of nothing is not a backup;
- a store is configured outside the data root (a second data root, WORKSTATION_UEG_PATH or PROJECTS_DIR): the
  archive would leave it out, so it is named instead.

THE FILES' TIMES ARE KEPT (G159). Several pages order what they list by each file's own time (Change Control's requests,
the AP2 page's among them, projects, listings), so the manifest holds each file's time of last change in nanoseconds,
and restore sets it once the file's bytes are checked. An archive made before this keeps the zip's own time, to two
seconds; restore sets that and says so. ON WINDOWS nothing more is needed on NTFS, which keeps a time to 100
nanoseconds; a folder on FAT or exFAT keeps two seconds or ten milliseconds, so two files changed closer together than
that may be listed either way round: restore onto NTFS. A time a disk refuses is said, and the bytes are still whole.

verify checks every file in an archive against its manifest: missing, extra and changed files are each named.

restore refuses a folder that is not empty, so nothing is ever overwritten. It checks the archive before it writes
anything, then checks every file it wrote against the manifest. The Owner's own records (agentic_core/owner_stores.py) are
put aside under a name nothing reads, and said (W3528): an older copy could undo a withdrawal made since the backup. The
stores that hold anyone else's no (agentic_core/older_copies.py: a withdrawn consent, a returned approval, an ended account, a
revoked key, an erased person) are taken from the live data folder where it is still there (FU-3551); where it is not, those
nothing opens without are put aside, child mode is closed, and the rest are named as older and not checked. Point DATA_DIR at the folder to use the restored
stores. Merged round G37 (BM-19, P16.22): an archive is UNTRUSTED until checked, so BM-04's decompression limits are
applied before a byte is read (agentic_core/migration/screens.py): no member whose path steps up (".."), is absolute,
names a drive or holds a NUL; no link and no folder member; no more members than the manifest lists; each member's
compression ratio bounded; its bytes counted as read, never more than its manifest row.

    python scripts/backup_stores.py restore-bundle <bundle.zip> --into <empty folder> --as <account name>
        [--entity vsb-...]

restore-bundle restores THIS INSTALLATION'S OWN SIGNED BUNDLE (agentic_core/migration/bundle.py: A08's snapshot
format) into an empty folder, by a person with authority under its mandate, into the same business only, with the
erasure journal replayed and the round trip checked (agentic_core/migration/restore.py). A bundle this installation did
not sign is refused here: it is imported only as a source under a mandate, through the screens and quarantine.

    python scripts/backup_stores.py find-recordings [<folder> ...]

find-recordings only looks (G167): it says which copies in the data root, or in the folders named, still hold a child's
kept recording from before backups and snapshots left them out: a snapshot, a bundle, a backup archive (an archive inside
one too), or a loose copy. It names each copy and how many recordings it holds, never a child or a recording. It opens
nothing of a recording, changes nothing and deletes nothing. A copy it cannot read is said, and is never "none found".

Nothing here schedules a backup, copies one off the machine, or deletes one. Exit codes: 0 done; 1 a check failed, or
find-recordings found one or could not read a copy; 2 refused: no archive written by backup, nothing written by restore."""
import argparse
import hashlib
import json
import os
import sys
import time
import zipfile
import zlib
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
MANIFEST = "MANIFEST.json"
PREFIX = "data/"
CHUNK = 1 << 20


def _say(text: str) -> None:
    print(text, flush=True)


def _roots():
    """The data root as the stores resolve it: agentic_core.config.data_path and agentic_core/store_paths.py."""
    sys.path.insert(0, str(REPO))
    from agentic_core.config import data_path
    from agentic_core.store_paths import DATA_DIR
    return Path(data_path()).resolve(), Path(DATA_DIR).resolve()


def _inside(child: Path, parent: Path) -> bool:
    try:
        child.relative_to(parent)
        return True
    except ValueError:
        return False


def _outside_stores(root: Path, other: Path):
    """Every store configured outside the data root, with what it is."""
    out = []
    if other != root:
        out.append(("a second data root (agentic_core/store_paths.py)", other))
    for label, env in (("the tamper-evident trail (WORKSTATION_UEG_PATH)", "WORKSTATION_UEG_PATH"),
                       ("the projects store (PROJECTS_DIR)", "PROJECTS_DIR")):
        value = os.environ.get(env)
        if value and not _inside(Path(value).resolve(), root):
            out.append((label, Path(value).resolve()))
    return out


RATIO_MAX = 100                                       # migration/screens.py ZIP_RATIO_MAX (BM-04's limit)


def _unsafe(name: str):
    n = str(name).replace("\\", "/")
    if n.startswith("/") or n.startswith("//") or (len(n) > 1 and n[1] == ":"):
        return "an absolute or a drive path"
    if ".." in n.split("/"):
        return "a path that steps up (\"..\")"
    if "\x00" in n:
        return "a name holding a NUL"
    return None


def _bounds(z: zipfile.ZipFile, listed: dict):
    """G37 (BM-19) - the faults of an untrusted archive found before a byte of a member is read: a member count
    beyond the manifest's, an unsafe path, a link or a folder member, and a compression ratio beyond BM-04's limit.
    A member's bytes are then counted as read, never more than its manifest row says (a member that holds more is
    "changed since the backup")."""
    faults = []
    infos = z.infolist()
    if len(infos) > len(listed) + 1:
        faults.append(f"the archive holds {len(infos)} members; its manifest lists {len(listed)}")
    for i in infos:
        why = _unsafe(i.filename)
        if why:
            faults.append(f"a member with {why}: refused")
        if (i.external_attr >> 16) & 0o170000 == 0o120000:
            faults.append(f"a member that is a link: {i.filename[:80]}")
        if i.is_dir():
            faults.append(f"a member that is a folder: {i.filename[:80]}")
        if i.file_size > CHUNK and i.file_size > RATIO_MAX * max(1, i.compress_size):
            faults.append(f"a member compresses more than {RATIO_MAX} to 1 (a bomb): {i.filename[:80]}")
    return faults


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(CHUNK), b""):
            h.update(chunk)
    return h.hexdigest()


#  G167 review 2 - never in an archive, and said when left out: a child's kept recordings (child_accounts.RECORDINGS_DIR)
#  stay on this machine in the child's own folder, and the guardian's switch erases them at once; an archive could not
LEFT_OUT = "child_recordings"


ARCHIVES = (".zip", ".partial")                       # what backup and the bundles write, finished or not
MOST_NESTED = 3                                       # an old archive holds snapshots and bundles; none goes deeper


def _parts(name: str):
    return str(name).replace("\\", "/").split("/")


def _in_archive(f, depth: int = 0):
    """(how many kept recordings an archive's list of members names, archives inside it included; what of it could not
    be read). Only names are read; an archive inside is opened for its own list."""
    found, unread = 0, 0
    try:
        with zipfile.ZipFile(f) as z:
            for i in z.infolist():
                if i.is_dir():
                    continue
                if LEFT_OUT in _parts(i.filename)[:-1]:
                    found += 1
                elif i.filename.lower().endswith(ARCHIVES):
                    if depth + 1 >= MOST_NESTED:
                        unread += 1
                        continue
                    try:
                        with z.open(i) as inner:
                            n, u = _in_archive(inner, depth + 1)
                    except (zipfile.BadZipFile, OSError, RuntimeError, NotImplementedError, ValueError, zlib.error):
                        n, u = 0, 1
                    found, unread = found + n, unread + u
    except (zipfile.BadZipFile, OSError, RuntimeError, NotImplementedError, ValueError, zlib.error):
        unread += 1
    return found, unread


def find_recordings(folders) -> int:
    """G167 - a dry run: which copies still hold a child's kept recording. Nothing is written, changed or deleted."""
    folders = [Path(p).resolve() for p in folders] or [_roots()[0]]
    missing = [str(p) for p in folders if not p.is_dir()]
    if missing:
        _say("REFUSED: not a folder: " + "; ".join(missing) + ". Nothing was looked at.")
        return 2
    held, unread, looked = 0, 0, 0
    for root in folders:
        loose, live, here = {}, 0, [0, 0]
        _say(f"looking in {root}")

        def cannot(exc):
            here[1] += 1
            _say(f"COULD NOT READ a folder: {getattr(exc, 'filename', '')}")
        for at, dirs, files in os.walk(root, onerror=cannot):
            dirs.sort()
            rel = Path(at).relative_to(root).parts
            if LEFT_OUT in rel:
                k = rel.index(LEFT_OUT)
                if k == 0:
                    live += len(files)                    # the data root's own folder: the recordings themselves
                elif files:
                    loose["/".join(rel[:k])] = loose.get("/".join(rel[:k]), 0) + len(files)
                continue
            for name in sorted(files):
                if not name.lower().endswith(ARCHIVES):
                    continue
                looked += 1
                n, u = _in_archive(Path(at) / name)
                said = "/".join(rel + (name,))
                if n:
                    here[0] += n
                    _say(f"HOLDS {n} kept recording(s) of children: archive {said}")
                if u:
                    here[1] += u
                    _say(f"COULD NOT READ all of the archive {said}: whether it holds one is not known")
        for where, n in sorted(loose.items()):
            here[0] += n
            _say(f"HOLDS {n} kept recording(s) of children: copy {where}")
        snaps = root / "ops_snapshots"
        looked += sum(1 for p in snaps.iterdir() if p.is_dir()) if snaps.is_dir() else 0
        if live:
            _say(f"not a copy: {live} recording(s) in this folder's own {LEFT_OUT}/, where a guardian's switch erases them")
        held, unread = held + here[0], unread + here[1]
    _say(f"looked at {looked} snapshot(s), bundle(s) and archive(s); copies hold {held} kept recording(s) of children; "
         f"{unread} could not be read. Nothing was changed or deleted.")
    return 1 if held or unread else 0


def backup(to: Path) -> int:
    root, other = _roots()
    to = to.resolve()
    if _inside(to, REPO):
        _say(f"REFUSED: {to} is inside the repository ({REPO}). The archive holds the stores, personal data among "
             f"them, and data/ is never committed. Choose a folder outside the repository. No archive was written.")
        return 2
    if _inside(to, root):
        _say(f"REFUSED: {to} is inside the data root ({root}), so the next backup would contain this one. Choose a "
             f"folder outside it. No archive was written.")
        return 2
    outside = _outside_stores(root, other)
    if outside:
        _say("REFUSED: these stores are configured outside the data root, and a backup of the root would leave them "
             "out: " + "; ".join(f"{label} at {path}" for label, path in outside)
             + f". Point them inside {root} (one data root, W893), or back them up on their own. No archive was written.")
        return 2
    held = sorted(p for p in root.rglob("*") if p.is_file()) if root.is_dir() else []
    files = [p for p in held if LEFT_OUT not in p.relative_to(root).parts]
    if not files:
        _say(f"REFUSED: examined nothing - the data root {root} holds no file, so there is nothing to back up. A "
             f"backup of nothing is not a backup. No archive was written.")
        return 2
    to.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
    out = to / f"workstation-stores-{stamp}.zip"
    n = 1
    while out.exists():
        n += 1
        out = to / f"workstation-stores-{stamp}-{n}.zip"
    partial = out.with_name(out.name + ".partial")
    entries = []
    with zipfile.ZipFile(partial, "w", compression=zipfile.ZIP_DEFLATED, allowZip64=True) as z:
        for p in files:
            rel = p.relative_to(root).as_posix()
            info = zipfile.ZipInfo.from_file(p, PREFIX + rel)
            info.compress_type = zipfile.ZIP_DEFLATED
            h, size = hashlib.sha256(), 0
            #  the manifest hashes the bytes written into the archive, read once, never a second read of the file
            with open(p, "rb") as src, z.open(info, "w", force_zip64=True) as dst:
                for chunk in iter(lambda: src.read(CHUNK), b""):
                    h.update(chunk)
                    dst.write(chunk)
                    size += len(chunk)
            entries.append({"path": rel, "bytes": size, "sha256": h.hexdigest(), "mtime_ns": p.stat().st_mtime_ns})
        manifest = {"tool": "scripts/backup_stores.py", "made_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                    "data_root": str(root), "file_count": len(entries),
                    "total_bytes": sum(e["bytes"] for e in entries), "files": entries,
                    "left_out": {"folder": LEFT_OUT, "files": len(held) - len(files)},
                    "note": ("every file under the data root but children's kept recordings, as read during the copy; stop the backend first. "
                             "Restore with: python scripts/backup_stores.py restore <this archive> --into <empty folder>")}
        z.writestr(MANIFEST, json.dumps(manifest, indent=1, ensure_ascii=False))
    os.replace(partial, out)
    _say(f"backed up {len(entries)} files ({manifest['total_bytes']} bytes) from {root} into {out}. Verify it with: "
         f"python scripts/backup_stores.py verify \"{out}\"")
    if len(held) != len(files):
        _say(f"left out: {len(held) - len(files)} kept recording(s) of children ({LEFT_OUT}/), which stay on this "
             f"machine only so that a guardian's switch erases them everywhere.")
    return 0


def _check(z: zipfile.ZipFile):
    """What is wrong with an archive against its own manifest, each fault named; [] when nothing is."""
    try:
        manifest = json.loads(z.read(MANIFEST).decode("utf-8"))
        listed = {PREFIX + e["path"]: e for e in manifest["files"]}
    except (KeyError, ValueError, TypeError) as exc:
        return None, [f"the archive's manifest cannot be read ({exc.__class__.__name__})"]
    held = {n for n in z.namelist() if n != MANIFEST}
    if not listed:                    # W919 - a check of an archive that lists no file examined nothing
        return manifest, ["examined nothing - the archive's manifest lists no file, so there is nothing to check"]
    bounds = _bounds(z, listed)       # G37 (BM-19): the limits, before any member is read
    if bounds:
        return manifest, bounds
    faults = [f"missing from the archive: {n[len(PREFIX):]}" for n in sorted(set(listed) - held)]
    faults += [f"in the archive and not in its manifest: {n}" for n in sorted(held - set(listed))]
    for name, e in sorted(listed.items()):
        if name not in held:
            continue
        h, size = hashlib.sha256(), 0
        try:
            with z.open(name) as f:
                for chunk in iter(lambda: f.read(CHUNK), b""):
                    h.update(chunk)
                    size += len(chunk)
                    if size > e["bytes"]:                # G37: counted as read, never more than declared
                        break
        except (zipfile.BadZipFile, OSError) as exc:
            faults.append(f"cannot be read from the archive: {e['path']} ({exc})")
            continue
        if h.hexdigest() != e["sha256"] or size != e["bytes"]:
            faults.append(f"changed since the backup: {e['path']}")
    return manifest, faults


def verify(archive: Path) -> int:
    try:
        with zipfile.ZipFile(archive) as z:
            manifest, faults = _check(z)
    except (zipfile.BadZipFile, OSError) as exc:
        _say(f"FAILED: {archive} cannot be opened as an archive ({exc}).")
        return 1
    for f in faults:
        _say(f"FAILED: {f}")
    if faults:
        _say(f"{archive} does not match its manifest ({len(faults)} fault(s)). Do not restore from it.")
        return 1
    _say(f"verified {manifest['file_count']} files ({manifest['total_bytes']} bytes) in {archive} against its "
         f"manifest, made {manifest['made_at']} from {manifest['data_root']}.")
    return 0


def _set_times(rows, zipped: dict, into: Path, at=None):
    """Each restored file given the time it had (its row's mtime_ns; an older archive's own zip time). Returns how many
    rows held no time, and the files whose time could not be set."""
    old, refused = 0, []
    for e in rows:
        t = e.get("mtime_ns")
        try:
            if isinstance(t, bool) or not isinstance(t, int):
                old += 1
                t = int(time.mktime((*zipped[PREFIX + e["path"]], 0, 0, -1))) * 10 ** 9
            os.utime((at or {}).get(e["path"]) or into.joinpath(*e["path"].split("/")), ns=(t, t))
        except (OSError, OverflowError, ValueError):
            refused.append(e["path"])
    return old, refused


def _put_aside(manifest: dict, into: Path):
    """W3528 - the Owner's own records in an archive (agentic_core/owner_stores.py) and the name each is restored under. The
    latest record decides, so an older copy put back as it was could undo a withdrawal made since the backup: it is kept
    beside, under a name nothing reads. {the archive's path: the name it is restored under}."""
    _roots()
    from agentic_core import owner_stores
    live = owner_stores.names()
    stamp = "".join(c for c in str(manifest.get("made_at") or "") if c.isalnum())[:20] or "unknown-time"
    out = {}
    for e in manifest["files"]:
        #  the name as the disk will hold it: a step or a dot in a path, a trailing dot or the case never hides one
        name = into.joinpath(*e["path"].split("/")).resolve().name
        #  a lock beside a store holds no record
        if owner_stores.is_one(name, live) and FROM_BACKUP not in name and not name.casefold().endswith(".lock"):
            out[e["path"]] = e["path"].rstrip("/. ") + FROM_BACKUP + stamp
    return out


FROM_BACKUP = ".from-backup-"


def _whole(p: Path) -> bool:
    """Whether a live store reads whole: one that does not says nothing of what was ended in it."""
    from agentic_core.config import StoreUnavailable, read_json_strict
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


def _older(manifest: dict, written: dict, into: Path):
    """FU-3551 - what the archive would undo of a person's no since the backup (agentic_core/older_copies.py): a withdrawn
    consent, a returned approval, an ended account, a revoked key, an erased person. The folder is restored already, each file
    checked. Where the data folder the archive was made from is still there, the live copy of such a store is put in its place
    and the archive's is kept beside it under another name, and so is any other JSON store in which something was ended since.
    Where it is not, nothing can tell. {"live": [...], "aside": [...], "alone": [...], "child": bool, "same": bool}.

    A CHILD (review 2 of G188). Child mode is closed until each guardian is asked wherever a store that says who may reach a
    child (OC.CHILD_STORES) cannot be held against a live copy that is whole and newer: no live folder, a live store gone or
    damaged, or a live folder that was itself put back from before the backup. What is only added to (OC.JOINED), and the
    guardians' consents, are joined, so neither copy's no is lost. An older copy of a child's facts is not kept beside: what
    was erased of a child would stay there, out of reach of every erasure."""
    root, _ = _roots()
    import shutil
    from agentic_core import older_copies as OC, owner_stores as OS
    from agentic_core.auth import child_accounts as CA
    from agentic_core.config import atomic_write_json
    from agentic_core.ops import snapshots as SN
    names = OS.names()
    stamp = FROM_BACKUP + ("".join(c for c in str(manifest.get("made_at") or "") if c.isalnum())[:20] or "unknown-time")
    try:
        same = root.is_dir() and Path(str(manifest.get("data_root"))).resolve() == root and any(root.iterdir())
    except OSError:
        same = False
    out = {"live": [], "aside": [], "alone": [], "child": False, "same": same, "recordings": 0, "root": root}

    def held(rel):
        base = rel.rsplit("/", 1)[-1]
        if OS.is_one(rel, names) or base.endswith((".lock", ".tmp")) or base.startswith(".") or FROM_BACKUP in base:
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

    def join(rel, was, now):
        """What the live store lacks of the archive's added to the copy just brought: True when it lacked something."""
        old, new = was.read_bytes(), now.read_bytes()
        if rel == CA.CONSENT_NAME:
            a, b = json.loads(old), json.loads(new)
            if not isinstance(a, dict) or not isinstance(b, dict):
                return True
            both = CA.both_said(b, {k: v for k, v in a.items() if k != CA.CLOSED_KEY})
            if both != b:
                atomic_write_json(now, both)
            return both != b
        have = set(new.splitlines())
        lacked = [ln for ln in old.splitlines() if ln.strip() and ln not in have]
        if lacked:
            seen = set(old.splitlines())
            _write_whole(now, b"\n".join([ln for ln in old.splitlines() if ln.strip()]
                                          + [ln for ln in new.splitlines() if ln.strip() and ln not in seen]) + b"\n")
        return bool(lacked)
    differs, unsure = not same, False
    for e in manifest["files"]:
        p, rel = written[e["path"]], OC.norm(e["path"])
        live = root.joinpath(*rel.split("/"))
        there = same and live.is_file()
        if there and _sha256(live) == e["sha256"]:
            continue
        differs = True
        if FROM_BACKUP in p.name:
            continue
        child = rel in OC.CHILD_STORES
        if there and (held(rel) and _whole(live) or SN.ended_since(p, live)):
            #  a live store last changed before the backup was made of a later one is the older of the two
            t = e.get("mtime_ns")
            older = isinstance(t, int) and live.stat().st_mtime_ns < t
            if child and (older or SN.ended_since(live, p)):
                unsure = True
            was = p.read_bytes() if rel in (*OC.JOINED, CA.CONSENT_NAME) else None
            aside(rel, p)
            bring(rel)
            if was is not None:
                kept = p.with_name(p.name + stamp)
                if join(rel, kept, p):
                    unsure = True
                    if rel in OC.JOINED:                # every line of it is in the joined copy
                        os.unlink(kept)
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
            if rel not in have and LEFT_OUT not in rel.split("/") and "ops_snapshots" not in rel.split("/") \
                    and q.is_file() and not q.is_symlink() and held(rel) and _whole(q):
                differs = True
                bring(rel)
    if differs and any(OC.norm(e["path"]) == "users.json" for e in manifest["files"]):
        from agentic_core.auth import erase_person as EP
        EP.restore_begun_in(into, "a backup")
        if not same or unsure or CA._closing_files(root):
            CA.close_child_mode(into, "a backup was restored")
            out["child"] = True
    if same and (root / LEFT_OUT).is_dir():
        out["recordings"] = sum(1 for q in (root / LEFT_OUT).rglob("*") if q.is_file())
    return out


def _write_whole(p: Path, raw: bytes) -> None:
    tmp = p.with_name("." + p.name + ".tmp")
    tmp.write_bytes(raw)
    os.replace(tmp, p)


def _say_older(o: dict, into: Path) -> None:
    if o["live"]:
        _say(f"FROM THE LIVE FOLDER, not the archive: {len(o['live'])} store(s) in which something may have been ended, withdrawn "
             "or refused since the backup: " + ", ".join(sorted(o["live"])[:40]) + (" and more" if len(o["live"]) > 40 else "") + ".")
    if o["aside"]:
        _say(f"PUT ASIDE: {len(o['aside'])} older copies, kept under names nothing reads: "
             + ", ".join(sorted(o["aside"])[:40]) + (" and more" if len(o["aside"]) > 40 else "") + ".")
    if o["alone"]:
        _say(f"OLDER, AND NOT CHECKED: {len(o['alone'])} store(s) could not be held against a live copy: "
             + ", ".join(sorted(o["alone"])[:40]) + (" and more" if len(o["alone"]) > 40 else "") + ". What a person ended since "
             "the backup stands again: before anyone is let in, end again each account and key ended since, erase again each "
             "person erased since, and set again each stop. A mirror of the erasure journal (ERASURE_JOURNAL_MIRROR) does "
             "the erasing by itself at the first start.")
    if o["child"]:
        from agentic_core.auth.child_accounts import ASK_COMMAND
        use = f'$env:DATA_DIR = "{into}"' if os.name == "nt" else f'export DATA_DIR="{into}"'
        _say("CHILD MODE IS CLOSED: a guardian may have said no since the backup, and this copy cannot know. No child can sign in, "
             "be recorded or be read about until you have asked each guardian yourself. What to do: 1. open a "
             f"terminal in the platform's folder and type: {use}   2. In the same terminal type: {ASK_COMMAND} ask-guardians   It "
             "lists each child and its guardian. 3. Ask each guardian, then type the line it shows for their answer. Each answer opens or "
             "ends one child's account and no other.")
    if o["recordings"]:
        _say(f"CHILDREN'S RECORDINGS LEFT BEHIND: {o['recordings']} file(s) are still in {o['root'] / LEFT_OUT}. They are not in "
             "the restored folder, and once you use that folder a guardian's switch no longer erases them. When you no longer need "
             "the old data folder, delete that one yourself.")


def restore(archive: Path, into: Path) -> int:
    into = into.resolve()
    if into.exists() and (not into.is_dir() or any(into.iterdir())):
        _say(f"REFUSED: {into} is not empty, and a restore never overwrites anything. Restore into an empty or new "
             f"folder. Nothing was written.")
        return 2
    try:
        with zipfile.ZipFile(archive) as z:
            zipped = {i.filename: i.date_time for i in z.infolist()}
            manifest, faults = _check(z)
            if faults:
                for f in faults:
                    _say(f"FAILED: {f}")
                _say(f"{archive} does not match its manifest, so nothing was restored.")
                return 1
            aside = _put_aside(manifest, into)
            at = {e["path"]: into.joinpath(*aside.get(e["path"], e["path"]).split("/")) for e in manifest["files"]}
            for e in manifest["files"]:
                target = at[e["path"]]
                if not _inside(target.resolve(), into):
                    _say(f"FAILED: {e['path']} would be written outside {into}, so nothing more was restored.")
                    return 1
                target.parent.mkdir(parents=True, exist_ok=True)
                with z.open(PREFIX + e["path"]) as src, open(target, "wb") as dst:
                    for chunk in iter(lambda: src.read(CHUNK), b""):
                        dst.write(chunk)
    except (zipfile.BadZipFile, OSError) as exc:
        _say(f"FAILED: {archive} cannot be read ({exc}).")
        return 1
    #  every file written is read back and checked against the manifest
    wrong = [e["path"] for e in manifest["files"]
             if _sha256(at[e["path"]]) != e["sha256"]]
    for w in wrong:
        _say(f"FAILED: restored, and does not match the manifest: {w}")
    if wrong:
        return 1
    old, refused = _set_times(manifest["files"], zipped, into, at)
    if old:
        _say(f"this archive was made before backups kept each file's time: {old} file(s) were given the zip's own, to two "
             f"seconds, so two changed closer together than that may be listed either way round.")
    for r in refused:
        _say(f"NOT SET: the time of {r}: a page that orders by it may list it out of its order. Its bytes are whole.")
    older = _older(manifest, at, into)
    _say(f"restored {manifest['file_count']} files ({manifest['total_bytes']} bytes) into {into}, each checked against "
         f"the manifest. To use them, stop the backend, set DATA_DIR to {into}, and start it again.")
    if aside:
        _say(f"PUT ASIDE: {len(aside)} file(s) of the Owner's own records: " + ", ".join(sorted(aside.values())) + ". This "
             "copy is older than a withdrawal the Owner may have made since, so nothing reads it, and what those records "
             "opened stays shut. The Owner gives each again (python -m agentic_core.owner_records), or, if nothing was "
             "withdrawn since the backup, takes the added end off the file's name while the backend is stopped.")
    _say_older(older, into)
    return 0


def main(argv=None) -> int:
    try:
        sys.stdout.reconfigure(errors="backslashreplace")
    except (AttributeError, ValueError):
        pass
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("backup", help="write one archive of every file under the data root")
    b.add_argument("--to", required=True, type=Path, help="a folder outside the repository and the data root")
    v = sub.add_parser("verify", help="check an archive against its manifest")
    v.add_argument("archive", type=Path)
    r = sub.add_parser("restore", help="restore an archive into an empty folder")
    r.add_argument("archive", type=Path)
    r.add_argument("--into", required=True, type=Path, help="an empty or new folder")
    rb = sub.add_parser("restore-bundle", help="restore this installation's own signed bundle into an empty folder")
    rb.add_argument("bundle", type=Path)
    rb.add_argument("--into", required=True, type=Path, help="an empty or new folder outside the data root")
    rb.add_argument("--as", dest="person", required=True, help="the account name of the person restoring")
    rb.add_argument("--entity", default=None, help="the business the bundle is restored into (its vsb- id)")
    fr = sub.add_parser("find-recordings", help="say which copies still hold a child's kept recording; changes nothing")
    fr.add_argument("folder", nargs="*", type=Path, help="a data folder or a folder of backups (the data root if none)")
    a = ap.parse_args(argv)
    if a.cmd == "backup":
        return backup(a.to)
    if a.cmd == "verify":
        return verify(a.archive)
    if a.cmd == "find-recordings":
        return find_recordings(a.folder)
    if a.cmd == "restore-bundle":
        return restore_bundle(a.bundle, a.into, a.person, a.entity)
    return restore(a.archive, a.into)


def restore_bundle(bundle: Path, into: Path, person: str, entity) -> int:
    """G37 (BM-19, P16.22) - this installation's own signed bundle, through agentic_core/migration/restore.py."""
    _roots()
    from agentic_core.auth import core
    from agentic_core.migration import restore as R
    users = core._load_users() or {}
    acct = users.get(person)
    if not isinstance(acct, dict):
        _say("REFUSED: no account holds that name, so no person with authority can be told. Nothing was written.")
        return 2
    by = {"username": person, "user_id": acct.get("user_id"), "role": acct.get("role")}
    try:
        out = R.restore(bundle, into, by=by, entity=entity)
    except R.Refused as exc:
        _say(f"REFUSED: {exc}. Nothing live was written.")
        return 2
    _say(f"restored {out['rows']} rows of bundle {out['bundle']} into {out['restored_into']}; round trip: "
         f"{out['round_trip']}; {out['said']}.")
    for line in out["lacks"] + out["left_out"]:
        _say(f"NOT IN IT: {line}.")
    return 0 if out["round_trip"] == "equal on canonical forms" else 1


if __name__ == "__main__":
    sys.exit(main())
