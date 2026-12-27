"""THE ACOUSTIC MODEL (W1951, P6.16 clause 2; the Owner's question 54): open-licensed, self-hosted, on this machine.

The model that turns a take into per-frame probabilities over phonemes.CLASSES is named by its register row,
docs/SOURCES.json ROW. Until the Owner names a model, a person reads its licence and enters the row as current with
what its terms permit (and the setup step fetches its files to this machine and checks their digests, when the licence
forbids their being checked into the tree), no model is loaded and every take is answered "not assessed" (503) with
NOT_NAMED; once it is named, acoustic_runtime.py (G167) opens a model that gives a sound for each moment, from
safetensors only; any other kind or format is answered NO_RUNTIME. The reference-audio publisher's content is never a
model's input, reference or test data (its terms forbid using its content on a model: X19), and nothing here reaches
the network: no download, no outside service.

An AcousticModel has: classes (phonemes.CLASSES, in order), hop_ms (the frame step), and log_posteriors(samples)
-> an array of frames x classes. The made-up model the guard and the rendered tests use is fixtures.StandIn, never
loaded here.
"""
from __future__ import annotations

import hashlib
import json
import os
import pathlib
import re
import stat
import threading
from typing import Optional, Protocol, Tuple

ROW = "recitation-acoustic-model"
#  W1952 (the Owner's answer to OQ19, 4 Dec 2026: yes, one open-licensed speech model, its licence read first,
#  installed on the development machine only, by the Owner's local session). The slot is filled on that machine by the
#  Owner's register entry in the data folder (REGISTER_FILE, written by scripts/recitation_model_setting.py): the
#  model's name, licence page and what the licence permits as the Owner read them, the weights file's path and SHA-256,
#  the manifest (the model's files' SHA-256 list) and its SHA-256, and the weights' format. No tracked file names the
#  model or holds its digest. Before anything could load, every digest is checked here; a file missing or different is
#  DIGEST_MISMATCH. Nothing here loads the weights: acoustic_runtime.py's own process does (G167), from safetensors
#  only; a pickle needs a one-time conversion first (torch.load with weights_only=True), never an arbitrary unpickle.
#  Nothing here downloads or installs anything; CI loads only the guard's made-up stand-in.
REGISTER_FILE = "recitation_model.json"
_HEX = re.compile(r"[0-9a-f]{64}")
#  review 2: bounds, so no file named in the entry or the manifest can hang the check (a pipe, a device, a file larger
#  than any speech model run on a CPU, a manifest that never ends)
MAX_FILE_BYTES = 8 * 1024 ** 3
MAX_MANIFEST_BYTES = 1024 * 1024
MAX_LISTED = 10000
#  Windows' device names (a listed "nul" or "con.txt" opens a device there, not a file)
_DEVICE = re.compile(r"(?i)(con|prn|aux|nul|conin\$|conout\$|com[0-9\u00b9\u00b2\u00b3]|lpt[0-9\u00b9\u00b2\u00b3])(\..*)?")
NOT_NAMED = ("Nothing was assessed: no acoustic model is installed on this machine. The model is chosen by the Owner "
             "(open-licensed and run here, never an outside service), and its register row is not yet read. Your take "
             "was read in memory and not kept.")
NO_RUNTIME = ("Nothing was assessed: this platform has no runtime for the speech model the register names (it runs only "
              "a model that names a sound for each moment, kept as safetensors). Your take was read in memory and not kept.")
ROW_UNREAD = ("Nothing was assessed: the register of sources could not be read, so no model's licence is known. Your "
              "take was read in memory and not kept.")


DIGEST_MISMATCH = ("Nothing was assessed: a file of the speech model on this machine is missing, or is not the file "
                   "whose SHA-256 the Owner's register entry holds, so nothing was loaded. Your take was read in memory "
                   "and not kept.")
_verified: dict = {"key": None}
#  G167 review 2: two callers at the same first moment share one hash of the weights: the second waits, then finds the key
_hashing = threading.Lock()


class AcousticModel(Protocol):
    classes: tuple
    hop_ms: int

    def log_posteriors(self, samples): ...


def load(measure: bool = False) -> Tuple[Optional[AcousticModel], str]:
    """(the model, why) or (None, why not): see the module's words. measure=True is the calibration command's alone
    (G167): it opens the model past the coverage gate, never past the Owner's naming or a digest."""
    from agentic_core.religious_domain import passages as _passages
    rows = _passages.register_rows()
    if rows is None:
        return None, ROW_UNREAD
    row = rows.get(ROW) or {}
    entry = _entry()
    read_here = bool(entry) and entry.get("licence_read_by") == "owner" and bool(str(entry.get("permits") or "").strip())
    if not ((row.get("status") == "current" and row.get("permits")) or read_here):
        return None, NOT_NAMED
    if not entry:
        return None, NO_RUNTIME
    with _hashing:
        files = _held_files(entry)
    if files is None:
        return None, DIGEST_MISMATCH
    #  G167 - the files are the ones the Owner read: acoustic_runtime opens the one kind of model it can run, from
    #  safetensors only and in its own contained process, or says NO_RUNTIME
    from agentic_core.religious_domain.recitation_scoring import acoustic_runtime
    return acoustic_runtime.open_model(entry, files, measure)


def _register_path() -> pathlib.Path:
    from agentic_core.config import settings
    return pathlib.Path(settings.data_dir) / REGISTER_FILE


def _entry() -> Optional[dict]:
    """The Owner's register entry on this machine (OQ19): None when there is none, {} when it cannot be read."""
    p = _register_path()
    if not p.exists():
        return None
    try:
        d = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return d if isinstance(d, dict) else {}


def _identity(st) -> tuple:
    return (st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns)


def _identity_now(path: pathlib.Path) -> Optional[tuple]:
    """The identity of the file at path, through a descriptor opened as _hash_regular opens it, so the two can be compared.
    G189: never os.stat(path). On Windows that gives the time a file was MADE as st_ctime, and os.fstat the time it was
    CHANGED: the two agreed only for a file made and written at one instant, so a real model was hashed at every call."""
    flags = os.O_RDONLY | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_BINARY", 0)
    try:
        fd = os.open(path, flags)
    except (OSError, ValueError):
        return None
    try:
        return _identity(os.fstat(fd))
    except OSError:
        return None
    finally:
        os.close(fd)


def _hash_regular(path: pathlib.Path, cap: Optional[int] = None) -> Optional[Tuple[str, tuple]]:
    """Review 2: (SHA-256, the file's identity) of a REGULAR file no larger than cap, hashed through the one
    descriptor whose identity is taken (open without following a last link and without waiting on a pipe, then fstat):
    a pipe, a device, a directory, a link swapped in after the path was resolved, a file over the cap, or a file
    changed while it was read gives None. Never hangs on what a path names."""
    cap = MAX_FILE_BYTES if cap is None else cap
    flags = os.O_RDONLY | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_BINARY", 0)
    try:
        fd = os.open(path, flags)
    except (OSError, ValueError):
        return None
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode) or st.st_size > cap:
            return None
        h, n = hashlib.sha256(), 0
        while True:
            block = os.read(fd, 1 << 20)
            if not block:
                break
            n += len(block)
            if n > cap:
                return None
            h.update(block)
        if _identity(os.fstat(fd)) != _identity(st):
            return None
        return h.hexdigest(), _identity(st)
    except OSError:
        return None
    finally:
        os.close(fd)


def read_regular(path: pathlib.Path, cap: int) -> Optional[bytes]:
    """Review 2: the bytes of a REGULAR file no larger than cap, through the descriptor checked (as _hash_regular);
    None otherwise (a pipe, a device or a link swapped in is never read, so nothing hangs)."""
    flags = os.O_RDONLY | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_BINARY", 0)
    try:
        fd = os.open(path, flags)
    except (OSError, ValueError):
        return None
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode) or st.st_size > cap:
            return None
        parts, n = [], 0
        while True:
            block = os.read(fd, 1 << 20)
            if not block:
                break
            n += len(block)
            if n > cap:
                return None
            parts.append(block)
        return b"".join(parts)
    except OSError:
        return None
    finally:
        os.close(fd)


def _sha256(path: pathlib.Path) -> Optional[str]:
    got = _hash_regular(path)
    return got[0] if got else None


def _tree() -> pathlib.Path:
    return pathlib.Path(__file__).resolve().parents[3]


def inside_the_tree(p: pathlib.Path) -> bool:
    """Review 2: whether p lies in the repository: resolved through every link (a symlinked parent included), and
    compared by the folders' identity as well as by name, so a filesystem that ignores letter case (macOS, Windows)
    cannot hide the repository under another spelling. A path that cannot be resolved counts as inside (refused)."""
    try:
        real = pathlib.Path(os.path.abspath(p)).resolve()
    except (OSError, RuntimeError, ValueError):
        return True
    here = _tree()
    if real == here or here in real.parents:
        return True
    norm = os.path.normcase(str(here)).casefold()
    if any(os.path.normcase(str(q)).casefold() == norm for q in (real, *real.parents)):
        return True
    try:
        mine = os.stat(here)
    except OSError:
        return True
    for q in (real, *real.parents):
        try:
            if os.path.samestat(os.stat(q), mine):
                return True
        except OSError:
            continue
    return False


def _outside(p: pathlib.Path) -> Optional[pathlib.Path]:
    """Review 1: a model file is named by an absolute path and resolves (through any link) outside the repository;
    otherwise None. Review 2: outside by identity too (inside_the_tree)."""
    if not p.is_absolute():
        return None
    try:
        real = p.resolve()
    except (OSError, RuntimeError, ValueError):
        return None
    return None if inside_the_tree(real) else real


def _listed(manifest: pathlib.Path, raw: Optional[bytes] = None) -> Optional[list]:
    """The files the manifest lists ("<sha256>  <name>" lines, beside it), as [(path, sha256)]; None when a line is not
    in that shape, a name climbs out of the manifest's folder or carries a drive or root (on any system), a file
    resolves inside the repository, or the manifest lists nothing."""
    if raw is None:
        raw = read_regular(manifest, MAX_MANIFEST_BYTES)      # review 2: a regular file, bounded
    try:
        text = raw.decode("utf-8") if raw is not None else None
    except UnicodeDecodeError:
        return None
    if text is None:
        return None
    out = []
    for line in text.splitlines():
        if not line.strip():
            continue
        parts = line.split(None, 1)
        if len(parts) != 2 or not _HEX.fullmatch(parts[0].lower()):
            return None
        name = parts[1].lstrip("*").strip()
        pw, pp = pathlib.PureWindowsPath(name), pathlib.PurePosixPath(name)
        if not name or pw.anchor or pp.anchor or ".." in pw.parts or ".." in pp.parts:
            return None
        #  review 2: no Windows stream (a colon) or device name ("nul", "con.txt"), on any system
        if ":" in name or any(_DEVICE.fullmatch(x.rstrip(" .")) for x in pw.parts):
            return None
        if len(out) >= MAX_LISTED:
            return None
        listed = _outside(manifest.parent / name)
        if listed is None:
            return None
        out.append((listed, parts[0].lower()))
    return out or None


def _digests_hold(entry: dict) -> bool:
    return _held_files(entry) is not None


def _held_files(entry: dict) -> Optional[list]:
    """The weights file, the manifest and every file the manifest lists ("<sha256>  <name>" lines, beside it) are the
    files whose SHA-256 the entry holds; checked again whenever any of those files' size or time changed (review 1:
    the manifest is required, and every listed file is in the key, not only the weights and the manifest). Returns the
    files the manifest lists, or None. G167 review 2: the manifest is read once, and the list is made from the bytes
    that were hashed: it was read again afterwards, so another list put there meanwhile named the settings files."""
    w, wd = entry.get("weights"), entry.get("weights_sha256")
    m, md = entry.get("manifest"), entry.get("manifest_sha256")
    if not (isinstance(w, str) and isinstance(wd, str) and _HEX.fullmatch(wd)
            and isinstance(m, str) and isinstance(md, str) and _HEX.fullmatch(md)):
        return None
    wp, mp = _outside(pathlib.Path(w)), _outside(pathlib.Path(m))
    if wp is None or mp is None:
        return None
    raw = read_regular(mp, MAX_MANIFEST_BYTES)
    if raw is None or hashlib.sha256(raw).hexdigest() != md:
        return None
    listed = _listed(mp, raw)
    if listed is None:
        return None
    files = [(wp, wd), (mp, md)] + listed
    #  review 2: the key is each file's identity (device, inode, size, modified and CHANGED time, the last of which no
    #  one can set back), taken from the descriptor that was hashed; a file swapped, touched back or replaced through a
    #  link after the check is hashed again. The runtime (the next round) must load from bytes it has itself checked
    #  against these digests, never by reopening a path after this check (the window between check and load).
    key = tuple((p.as_posix(), d, _identity_now(p)) for p, d in files)
    if _verified["key"] == key:
        return listed
    seen = []
    for p, d in files:
        got = _hash_regular(p)
        if got is None or got[0] != d:
            return None
        seen.append((p.as_posix(), d, got[1]))
    _verified["key"] = tuple(seen)
    return listed


def said(measure: bool = False) -> dict:
    """What the scope answer says of the model (measure: load's)."""
    m, why = load(measure=True) if measure else load()
    return {"row": ROW, "installed": m is not None, "said": why if m is None else "an acoustic model is installed"}
