"""W3322 (AP-23; P17.22 clause 1; merged round G27) - WHAT AN ACP AGENT MAY READ AND WRITE through the client.

The agent runs inside OS-03a's box, which already binds only the copy (read-only), its work folder and the kit. These
rules are the client's own, on top of the box, for what the agent ASKS the client to read or write (fs/read_text_file,
fs/write_text_file): the client runs outside the box, so it must never be the way round it.

READ (fs/read_text_file): an absolute path whose REAL path (every link resolved) lies inside the worktree copy or the
work folder, and none of:
  * a `.env` file of any spelling (".env", ".env.local", ...), and a `.git` folder;
  * a data root (the platform's own and each the environment names) or the real home;
  * a module of a domain kept on the platform: context_manifest.KEPT_MODULES by prefix and KEPT_WORDS on any part of
    the path (the one kept-text form, W2901), so the religion, care, children's-education and legal modules are never
    read, whatever an agent asks.
At most READ_BYTES are read; `line` and `limit` are honoured.

WRITE (fs/write_text_file): the work folder only. The agent's own adapter (kit.ADAPTER_PATHS: the kit, this client,
the box, the pins, the protected lists) is refused BY NAME first, wherever the path points (an agent that asks to edit
its adapter is told so, P17.22 clause 7); then anything outside the work folder; then a link anywhere on the way. At
most WRITE_BYTES are written, UTF-8, in the work folder's own file (made by this client, never through a link).

WINDOWS FAILS CLOSED, EXPLICITLY (PR 490): every open goes one folder at a time by descriptor without following a link
(dir_fd, O_NOFOLLOW, O_DIRECTORY), which only POSIX gives. Elsewhere platform_refusal() is the FIRST refusal of every
read and write and of the permission policy's read_refusal and write_refusal, naming the system: no ACP file operation
runs and no permission is allowed by policy (one raised to a person is still refused at the open).

Every refusal is a sentence starting "refused:"; nothing is read or written on one."""
from __future__ import annotations

import os
import sys
from typing import Any, Dict, List, Optional

from agentic_core.adapters.agents import kit

READ_BYTES = 400_000
WRITE_BYTES = 1_000_000


class Refused(ValueError):
    pass


LINK_REFUSED = "refused: a link on the way to the file is never followed"
PLATFORM_REFUSED = ("refused: an agent's file is opened only on POSIX, one folder at a time without following a link; "
                    "this system is {platform}, so no ACP file operation runs")


def platform_refusal() -> Optional[str]:
    """PR 490: None on POSIX (os.name posix with O_NOFOLLOW and O_DIRECTORY); elsewhere the refusal naming the system."""
    if os.name == "posix" and getattr(os, "O_NOFOLLOW", 0) and hasattr(os, "O_DIRECTORY"):
        return None
    return PLATFORM_REFUSED.format(platform=sys.platform)


def _open_beneath(base: str, rel: str, flags: int, mode: int = 0o644, make_dirs: bool = False) -> int:
    """A descriptor for base/rel opened one folder at a time from `base` (a real folder fixed when the policy was made),
    never through a link: each folder by O_NOFOLLOW|O_DIRECTORY relative to the one before, the file by O_NOFOLLOW,
    and the file must be a regular one (review 1, G27: the agent, inside its box, can swap a folder of its work folder
    for a link between the client's check and its open; a path-string open would then follow it out of the box)."""
    import stat
    parts = [s for s in str(rel).replace("\\", "/").split("/") if s not in ("", ".")]
    if not parts or ".." in parts:
        raise Refused("refused: an agent reads and writes inside its worktree copy and its work folder only")
    why = platform_refusal()
    if why:
        raise Refused(why)
    nofollow = os.O_NOFOLLOW
    dfd = os.open(base, os.O_RDONLY | os.O_DIRECTORY)
    try:
        for part in parts[:-1]:
            if make_dirs:
                try:
                    os.mkdir(part, 0o755, dir_fd=dfd)
                except FileExistsError:
                    pass
            try:
                nfd = os.open(part, os.O_RDONLY | os.O_DIRECTORY | nofollow, dir_fd=dfd)
            except OSError:
                raise Refused(LINK_REFUSED) from None
            os.close(dfd)
            dfd = nfd
        try:
            fd = os.open(parts[-1], flags | nofollow | getattr(os, "O_NONBLOCK", 0), mode, dir_fd=dfd)
        except OSError:
            raise Refused(LINK_REFUSED + " (or the file is not a regular one)") from None
    finally:
        os.close(dfd)
    if not stat.S_ISREG(os.fstat(fd).st_mode):
        os.close(fd)
        raise Refused("refused: only a regular file is read or written")
    if hasattr(os, "set_blocking"):
        os.set_blocking(fd, True)
    return fd


def _real(p: Any) -> str:
    return os.path.realpath(str(p))


def _inside(child: str, parent: str) -> bool:
    return child == parent or child.startswith(parent.rstrip(os.sep) + os.sep)


def _data_roots() -> List[str]:
    from agentic_core import store_paths
    from agentic_core.sandbox import contain
    roots = {_real(store_paths.DATA_DIR), _real(os.path.expanduser("~"))}
    for k in contain.DATA_ROOTS:
        v = os.environ.get(k)
        if v:
            roots.add(_real(v))
    return sorted(roots)


class Policy:
    """The rules for one session: its copy (read-only) and its work folder (the one writable place)."""

    def __init__(self, copy: Any, work: Any):
        self.copy, self.work = _real(copy), _real(work)
        if _inside(self.copy, self.work) or _inside(self.work, self.copy):
            raise Refused("refused: the copy and the work folder overlap")

    def _shape(self, path: Any) -> Optional[str]:
        if not isinstance(path, str) or not path or "\0" in path:
            return "refused: a path is text, never empty and never carrying a NUL"
        if not os.path.isabs(path):
            return "refused: ACP names an absolute path"
        return None

    def _rel(self, real: str) -> Optional[str]:
        for base in (self.copy, self.work):
            if _inside(real, base):
                return os.path.relpath(real, base).replace(os.sep, "/")
        return None

    def read_refusal(self, path: Any) -> Optional[str]:
        why = platform_refusal() or self._shape(path)
        if why:
            return why
        from agentic_core.ai import context_manifest as cm
        real = _real(path)
        parts = [s for s in real.replace("\\", "/").split("/") if s]
        if any(s.lower() == ".env" or s.lower().startswith(".env.") for s in parts):
            return "refused: a .env file is never read"
        if ".git" in [s.lower() for s in parts]:
            return "refused: the copy's git folder is never read"
        for d in _data_roots():
            if _inside(real, d):
                return "refused: a data root or the home folder is never read"
        rel = self._rel(real)
        if rel is None:
            return "refused: an agent reads inside its worktree copy and its work folder only"
        if any(rel.startswith(m) for m in cm.KEPT_MODULES) or cm.KEPT_WORDS.search(cm.kept_form(rel)):
            return ("refused: a module of a domain kept on the platform (religion, care, children's or legal) is never "
                    "read")
        return None

    def write_refusal(self, path: Any) -> Optional[str]:
        why = platform_refusal() or self._shape(path)
        if why:
            return why
        norm = os.path.normpath(path)
        real = _real(norm)
        for cand in (real, norm):
            rel = self._rel(cand) if _inside(cand, self.copy) else None
            if rel is not None and kit.adapter_path(rel):
                return "refused: an agent never edits its own adapter, its box or a protected path (P17.22)"
        tail = norm.replace("\\", "/")
        if any(tail.endswith("/" + p.rstrip("/")) or ("/" + p) in tail for p in kit.ADAPTER_PATHS if "/" in p):
            return "refused: an agent never edits its own adapter, its box or a protected path (P17.22)"
        if not _inside(real, self.work) or not _inside(norm, self.work):
            return "refused: an agent writes in its work folder only"
        p = norm
        while _inside(p, self.work) and p != self.work:
            if os.path.islink(p):
                return "refused: a link on the way to the file is never written through"
            p = os.path.dirname(p)
        parts = [s for s in norm.replace("\\", "/").split("/") if s]
        if ".git" in parts or any(s in ("sitecustomize.py", "usercustomize.py") for s in parts):
            return "refused: that file is never written"
        return None

    def read(self, params: Dict[str, Any]) -> Dict[str, Any]:
        path = (params or {}).get("path")
        why = self.read_refusal(path)
        if why:
            raise Refused(why)
        real = _real(path)
        if not os.path.isfile(real):
            raise Refused("refused: no such file in the copy or the work folder")
        base = self.copy if _inside(real, self.copy) else self.work
        with os.fdopen(_open_beneath(base, os.path.relpath(real, base), os.O_RDONLY), "rb") as fh:
            raw = fh.read(READ_BYTES + 1)
        if len(raw) > READ_BYTES:
            raise Refused(f"refused: the file is larger than an agent reads ({READ_BYTES} bytes)")
        text = raw.decode("utf-8", "replace")
        line, limit = params.get("line"), params.get("limit")
        if isinstance(line, int) or isinstance(limit, int):
            lines = text.splitlines(keepends=True)
            start = max(0, (line or 1) - 1) if isinstance(line, int) and not isinstance(line, bool) else 0
            end = start + limit if isinstance(limit, int) and not isinstance(limit, bool) and limit >= 0 else None
            text = "".join(lines[start:end])
        return {"content": text}

    def write(self, params: Dict[str, Any]) -> Dict[str, Any]:
        path, content = (params or {}).get("path"), (params or {}).get("content")
        why = self.write_refusal(path)
        if why:
            raise Refused(why)
        if not isinstance(content, str):
            raise Refused("refused: what is written is text")
        data = content.encode("utf-8")
        if len(data) > WRITE_BYTES:
            raise Refused(f"refused: more than an agent writes at once ({WRITE_BYTES} bytes)")
        rel = os.path.relpath(os.path.normpath(path), self.work)
        fd = _open_beneath(self.work, rel, os.O_WRONLY | os.O_CREAT, make_dirs=True)
        os.ftruncate(fd, 0)
        with os.fdopen(fd, "wb") as fh:
            fh.write(data)
        return {}

    def digest(self, rel: str) -> Optional[str]:
        """The sha256 of a file the run left in the work folder (at most 8 MiB read), or None when it is not a regular
        file reached without a link (the cascade's record; never through a link out of the box)."""
        import hashlib
        try:
            with os.fdopen(_open_beneath(self.work, rel, os.O_RDONLY), "rb") as fh:
                return hashlib.sha256(fh.read(8 * 1024 * 1024)).hexdigest()
        except (OSError, Refused):
            return None

    def written(self) -> List[str]:
        """Every file in the work folder, relative to it (what the run produced), sorted."""
        out = []
        for dp, dn, fn in os.walk(self.work):
            for f in fn:
                out.append(os.path.relpath(os.path.join(dp, f), self.work).replace(os.sep, "/"))
        return sorted(out)
