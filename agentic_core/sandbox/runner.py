"""W2008 (P7.8; merged round N05) - THE LOOP'S SANDBOX: the builder's hands, and nothing more.

run(spec, job_id=...) for a job of kind loop_sandbox_build (agentic_core/organism/jobs.py, through the fabric's runner):
  1. REFUSED unless this machine is a worker: WS_LOOP_WORKER=on AND it is not the release machine (deploy/gcp/startup.sh
     gives the platform WS_MACHINE_ROLE=release there; with no role at all, a data root at the release path, /app/data,
     is read as the release machine too). Read now, at every run.
  2. THE COPY: `git worktree add --detach` into a new folder under WS_SANDBOX_ROOT (a setting; default a folder in the
     temporary directory), at the commit the specification names; the folder's name carries the job id, so two jobs
     never share a copy; node_modules linked as the integration copies link them; the free disk checked first.
  3. THE CANDIDATE, as data, never run: either edits ({file, anchor, replacement}: each anchor occurring exactly once,
     an empty anchor making a new file) or a unified diff the runner parses itself (a rename, a mode change, a copy, a
     deletion, a binary hunk and a NUL are refused). Every path is normalised (no "..", no absolute path, no Windows
     separator, no link anywhere on its way: each is resolved and checked under the copy) and checked against the
     specification's allowlist and docs/PROTECTED_PATHS.json (read by Change Control's own reader, fail closed) - ALL
     before anything is written. Bytes are read and written: a CRLF file stays CRLF. A candidate adding a run of Arabic
     carrying marks (as scripts/quran_content_scan.py reads them) fails the job.
  4. THE COMMANDS: only those in agentic_core/sandbox/commands.json, each built here as an argv list from the table and
     arguments matching its patterns whole, run through agentic_core/sandbox/contain.py (no shell, an environment built
     from nothing, limits, a timeout, output capped while read); Python commands carry the best-effort socket block.
  5. THE RESULT: the copy's diff, each command's argv, exit, duration and capped output, and the SHA-256 of the
     candidate, the diff and each output. Then the copy is removed - git worktree remove --force, then the folder by
     its literal path - on success, failure, timeout and stop alike.
Never a shell, never git commit, push, merge, tag or remote, never the live tree, never a key in the environment.
A job's specification and result are kept with the job (data/jobs/sandbox/<job id>/spec.json, result.json).

W2010 (P7.10; merged round G07) - THE VERIFIER'S OWN FILES. run(..., placed=...) puts the package's guard (appended to
the copy's integration_tests/test_mvp_spine.py) and its blinds file (blinds_w<N>.py at the copy's root) into the copy
AFTER the candidate is applied and BEFORE any command: the verifier's act on a copy that is removed afterwards, never a
write of the candidate (a guard is a protected path, which a candidate never writes) and never the live tree. Both are
screened as a candidate is (the Arabic screen) and their SHA-256 kept in the result. A specification whose candidate is
null is the BASE run (the guard placed on the unchanged commit), allowed only with `placed`.

W3009 (P15.14; OS-03a; merged round G07) - A COMMAND MARKED "namespace" in the table runs inside the namespace layer
(agentic_core/sandbox/namespace.py: bubblewrap, the Owner's decision C20, the development machine only). It is refused
BEFORE any copy is made where the layer is not evaluable (Windows, the release machine, bubblewrap absent)."""
from __future__ import annotations

import asyncio
import hashlib
import json
import os
import pathlib
import re
import shutil
import stat
import tempfile
import threading
import time
from typing import Any, Callable, Dict, List, Optional, Tuple

from agentic_core.sandbox import contain

WORKER_SETTING = "WS_LOOP_WORKER"
ROLE_SETTING = "WS_MACHINE_ROLE"
ROOT_SETTING = "WS_SANDBOX_ROOT"
RELEASE_ROLE = "release"
RELEASE_DATA_ROOT = "/app/data"
TABLE = pathlib.Path(__file__).resolve().parent / "commands.json"
BLOCK = pathlib.Path(__file__).resolve().parent / "sitecustomize_block.py"
PLATFORM = pathlib.Path(__file__).resolve().parents[2]      # the platform's own scripts (the Arabic screen)
TREE = PLATFORM                                              # the repository a copy is made from
NETWORK_SAID = ("Python commands ran with a best-effort block (an audit hook from sitecustomize on PYTHONPATH: no "
                "connection, datagram or name lookup beyond the loopback, no read of the live tree, the data root, the "
                "real home or another process's /proc, no write outside the copy, no shell, no ctypes, git only "
                "without settings that run programs): it is a block, never isolation, and native code it does not "
                "start is not stopped by it")
METACHARACTERS = set(";&|`$<>(){}[]*?!~#\"'\\\n\r\t \x00%^")
JOB_ID = re.compile(r"^[A-Za-z0-9_-]{1,64}$")
COMMIT = re.compile(r"^[0-9a-f]{7,64}$")
DEFAULT_NEED_MB = 512
DEFAULT_SECONDS = 1800
GIT_ENV = {"GIT_TERMINAL_PROMPT": "0", "GIT_NO_LAZY_FETCH": "1", "GIT_CONFIG_NOSYSTEM": "1"}
MARKED_ARABIC = "the candidate adds a run of Arabic carrying marks (scripts/quran_content_scan.py's reading)"


class Refused(ValueError):
    """What the sandbox will not do, with the reason (for a candidate: before anything was written)."""


class Stopped(Exception):
    """The run was stopped (the Owner's stop, a job checkpoint, or the caller's)."""


def _sha(b: Any) -> str:
    return hashlib.sha256(b if isinstance(b, bytes) else str(b).encode("utf-8")).hexdigest()


# ── 1. who may run it ────────────────────────────────────────────────────────────────────────────────────────────
def availability() -> Dict[str, Any]:
    """Whether this machine may run the sandbox, read NOW: {available, why}."""
    if (os.environ.get(WORKER_SETTING) or "").strip().lower() != "on":
        return {"available": False, "why": f"this machine is not a worker ({WORKER_SETTING} is not on)"}
    role = (os.environ.get(ROLE_SETTING) or "").strip().lower()
    if role == RELEASE_ROLE:
        return {"available": False, "why": f"this is the release machine ({ROLE_SETTING}={RELEASE_ROLE}): nothing heavy "
                                           "runs there"}
    if not role:
        from agentic_core import store_paths
        if pathlib.PurePosixPath(str(store_paths.DATA_DIR).replace("\\", "/")) == pathlib.PurePosixPath(RELEASE_DATA_ROOT):
            return {"available": False, "why": f"no machine role is set and the data root is the release machine's "
                                               f"({RELEASE_DATA_ROOT}), so this is read as the release machine"}
    return {"available": True, "why": f"a worker ({WORKER_SETTING}=on) and not the release machine (role "
                                      f"{role or 'not set'})"}


def refuse_unless_worker() -> None:
    a = availability()
    if not a["available"]:
        raise Refused("the sandbox runs only on a worker: " + a["why"])


# ── 4. the table ─────────────────────────────────────────────────────────────────────────────────────────────────
def table() -> Dict[str, Dict[str, Any]]:
    return json.loads(TABLE.read_text(encoding="utf-8"))["commands"]


def build_argv(name: Any, args: Any) -> Dict[str, Any]:
    """The argv list for a table command and its arguments, validated whole; Refused otherwise."""
    t = table()
    if not isinstance(name, str) or name not in t:
        raise Refused(f"the command {str(name)[:60]!r} is not in the sandbox's table")
    c = t[name]
    if not isinstance(args, list) or not all(isinstance(a, str) for a in args):
        raise Refused(f"{name}: its arguments are not a list of text")
    spec = c["args"]
    if not spec["min"] <= len(args) <= spec["max"]:
        raise Refused(f"{name}: it takes {spec['min']} to {spec['max']} argument(s), not {len(args)}")
    for i, a in enumerate(args):
        if set(a) & METACHARACTERS:
            raise Refused(f"{name}: argument {i + 1} carries a shell metacharacter")
        pat = spec["shape"][i] if "shape" in spec else spec["pattern"]
        if not re.fullmatch(pat, a):
            raise Refused(f"{name}: argument {i + 1} does not match the table's pattern")
    argv: List[str] = []
    for part in c["argv"]:
        if part == "{args}":
            argv.extend(args)
        elif part == "{python}":
            argv.append(contain.python())
        else:
            argv.append(part)
    #  N05 review 2 - each command's own limits, from the table (its limits_basis says why each is what it is)
    return {"name": name, "argv": argv, "cwd": c["cwd"], "timeout": int(c["timeout"]),
            "network_block": bool(c["network_block"]), "cpu_seconds": int(c["cpu_seconds"]),
            "address_mb": int(c["address_mb"]), "namespace": bool(c.get("namespace"))}


# ── 3. the candidate ─────────────────────────────────────────────────────────────────────────────────────────────
def norm_path(p: Any) -> str:
    """A candidate's path as a POSIX path relative to the copy, or Refused: no NUL, no absolute path, no drive, no
    Windows separator, no ".." segment."""
    if not isinstance(p, str) or not p.strip():
        raise Refused("a candidate names an empty path")
    if "\0" in p:
        raise Refused("a candidate's path carries a NUL")
    if "\\" in p:
        raise Refused(f"a candidate's path carries a Windows separator: {p[:80]!r}")
    if p.startswith("/") or re.match(r"^[A-Za-z]:", p):
        raise Refused(f"a candidate names an absolute path: {p[:80]!r}")
    parts = [s for s in p.split("/") if s not in ("", ".")]
    if any(s == ".." for s in parts) or not parts:
        raise Refused(f"a candidate's path climbs out with '..': {p[:80]!r}")
    #  review 1 (N05): a segment Windows reads as another name (a trailing dot or space, a stream after ':', an 8.3
    #  short name) and the copy's own git folder are refused - a write to .git would point git (the runner's and a
    #  test's) at another repository or run a hook
    for s in parts:
        if ":" in s or s != s.rstrip(". ") or "~" in s:
            raise Refused(f"a candidate's path carries a segment Windows reads as another name: {p[:80]!r}")
        if s.casefold() == ".git":
            raise Refused(f"a candidate's path names the copy's git folder: {p[:80]!r}")
    return "/".join(parts)


def tracked_links(copy: pathlib.Path, work: str) -> frozenset:
    """PR 476 (Windows CI): the paths the copy's commit tracks as links (mode 120000), as git reads its index, casefolded
    (a case-insensitive disk reaches them under any spelling; folding only refuses more). A
    checkout with core.symlinks off (Git for Windows' default) writes a link as a plain file holding its target, which
    the disk then never shows as a link; the commit still says it is one."""
    got = _git(copy, work, "ls-files", "-s", "-z", cwd=copy)
    if got["exit"] != 0:
        raise Refused(f"the copy's links could not be read: {got['stderr'][-200:]}")
    return frozenset(e.split("\t", 1)[1].casefold() for e in got["stdout"].split("\0")
                     if e.startswith("120000 ") and "\t" in e)


def _inside(copy: pathlib.Path, rel: str, links: frozenset = frozenset()) -> pathlib.Path:
    """The file a relative path names in the copy, refused when it, or any folder on its way, is a link (on the disk,
    or tracked as one: tracked_links), or when it resolves outside the copy."""
    base = pathlib.Path(os.path.realpath(copy))
    q = base
    segs = rel.split("/")
    for i, seg in enumerate(segs):
        q = q / seg
        if os.path.islink(q) or getattr(os.path, "isjunction", lambda _q: False)(q) or \
                "/".join(segs[:i + 1]).casefold() in links:     # a Windows junction; a link checked out as a file
            raise Refused(f"a candidate's path passes through a link: {rel[:80]!r}")
    real = os.path.realpath(q)
    if not (real == str(base) or real.startswith(str(base) + os.sep)):
        raise Refused(f"a candidate's path resolves outside the copy: {rel[:80]!r}")
    return q


def check_path(rel: str, allow: List[str]) -> None:
    """The allowlist and the protected register, for one normalised path; Refused otherwise."""
    if rel not in allow:
        raise Refused(f"{rel} is not among the files the commission declared")
    from agentic_core.api import change_control as _cc
    named = _cc.protected_named({"affected_systems": [rel]})
    if named is None:
        raise Refused(f"{rel}: the protected-path register could not be read whole, so nothing is written (fail closed)")
    if named:
        raise Refused(f"{rel} is a protected path ({', '.join(named)}): the sandbox never writes one")


_DIFF_REFUSED = (("rename from", "a rename"), ("rename to", "a rename"), ("copy from", "a copy"), ("copy to", "a copy"),
                 ("old mode", "a mode change"), ("new mode", "a mode change"), ("deleted file mode", "a deletion"),
                 ("new file mode", None), ("similarity index", "a rename"), ("Binary files", "a binary hunk"),
                 ("GIT binary patch", "a binary hunk"), ("\\ No newline at end of file", "a hunk without a final line end"))


def parse_diff(text: Any) -> Dict[str, List[Dict[str, Any]]]:
    """A unified diff as {path: [hunk]}, each hunk {old_start, old: [lines], new: [lines]}; Refused for anything but
    plain text hunks on paths written the same before and after (a new file from /dev/null is allowed)."""
    if not isinstance(text, str) or not text.strip():
        raise Refused("the candidate's diff is empty")
    if "\0" in text:
        raise Refused("the candidate's diff carries a NUL")
    out: Dict[str, List[Dict[str, Any]]] = {}
    lines = text.split("\n")
    i, cur = 0, None
    while i < len(lines):
        ln = lines[i].rstrip("\r")
        for word, what in _DIFF_REFUSED:
            if ln.startswith(word) and what:
                raise Refused(f"the candidate's diff carries {what}, which the sandbox does not apply")
        if ln.startswith("--- "):
            if i + 1 >= len(lines) or not lines[i + 1].startswith("+++ "):
                raise Refused("the candidate's diff has a '---' line with no '+++' line after it")
            a, b = ln[4:].split("\t")[0].strip(), lines[i + 1].rstrip("\r")[4:].split("\t")[0].strip()
            if b == "/dev/null":
                raise Refused("the candidate's diff deletes a file, which the sandbox never does")
            b = b[2:] if b.startswith("b/") else b
            if a != "/dev/null":
                a = a[2:] if a.startswith("a/") else a
                if a != b:
                    raise Refused("the candidate's diff names a file under two names (a rename)")
            cur = b
            out.setdefault(cur, [])
            if a == "/dev/null":
                out[cur].append({"new_file": True})
            i += 2
            continue
        m = re.match(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@", ln)
        if m:
            if cur is None:
                raise Refused("the candidate's diff has a hunk before any file")
            n_old = int(m.group(2)) if m.group(2) is not None else 1
            n_new = int(m.group(4)) if m.group(4) is not None else 1
            old, new = [], []
            i += 1
            while (len(old) < n_old or len(new) < n_new) and i < len(lines):
                h = lines[i].rstrip("\r")
                if h.startswith("\\"):
                    raise Refused("the candidate's diff carries a hunk without a final line end")
                tag, body = (h[:1], h[1:]) if h else (" ", "")
                if tag == " ":
                    old.append(body)
                    new.append(body)
                elif tag == "-":
                    old.append(body)
                elif tag == "+":
                    new.append(body)
                else:
                    raise Refused("the candidate's diff has a hunk line that is not context, removal or addition")
                i += 1
            if len(old) != n_old or len(new) != n_new:
                raise Refused("the candidate's diff has a hunk shorter than its header says")
            out[cur].append({"old_start": int(m.group(1)), "old": old, "new": new})
            continue
        i += 1
    if not out:
        raise Refused("the candidate's diff names no file")
    return out


def _eol(raw: bytes) -> str:
    crlf, lf = raw.count(b"\r\n"), raw.count(b"\n")
    if crlf and crlf != lf:
        raise Refused("a file the candidate edits mixes CRLF and LF line endings")
    return "\r\n" if crlf else "\n"


def _apply_hunks(raw: Optional[bytes], hunks: List[Dict[str, Any]], rel: str) -> bytes:
    if raw is None:
        if not hunks or not hunks[0].get("new_file"):
            raise Refused(f"{rel} is not in the copy, and the diff does not make it new")
        body = [ln for h in hunks[1:] for ln in h["new"]]
        return ("\n".join(body) + "\n").encode("utf-8")
    if hunks and hunks[0].get("new_file"):
        raise Refused(f"{rel} is already in the copy, and the diff makes it new")
    eol = _eol(raw)
    text = raw.decode("utf-8")
    have = text.split(eol)
    final = have and have[-1] == ""
    if final:
        have = have[:-1]
    shift = 0
    for h in hunks:
        at = h["old_start"] - 1 + shift if h["old"] else h["old_start"] + shift
        if have[at:at + len(h["old"])] != h["old"]:
            raise Refused(f"{rel}: a hunk's context is not found where the diff says")
        have[at:at + len(h["old"])] = h["new"]
        shift += len(h["new"]) - len(h["old"])
    return (eol.join(have) + (eol if final else "")).encode("utf-8")


def added_text(candidate: Dict[str, Any]) -> str:
    """What the candidate adds, as text (for the Arabic screen)."""
    if candidate.get("format") == "edits":
        return "\n".join(str(e.get("replacement", "")) for e in candidate.get("edits") or [] if isinstance(e, dict))
    return "\n".join(ln[1:] for ln in str(candidate.get("diff") or "").split("\n")
                     if ln.startswith("+") and not ln.startswith("+++"))


def _quran_scan():
    """scripts/quran_content_scan.py, loaded by the tree's one script loader (W1251; NotHeld where it is not held)."""
    from agentic_core.api.registers import _script
    return _script("quran_content_scan")


def plan(copy: pathlib.Path, candidate: Any, allow: List[str], links: frozenset = frozenset()) -> Dict[str, bytes]:
    """Every file the candidate writes, with its new bytes - computed and checked whole BEFORE anything is written."""
    if not isinstance(candidate, dict) or candidate.get("format") not in ("edits", "diff"):
        raise Refused("the candidate is neither edits nor a unified diff")
    try:
        if _quran_scan().phrases(added_text(candidate)):
            raise Refused(MARKED_ARABIC)
    except Refused:
        raise
    except Exception as e:                       # noqa: BLE001 - a screen that cannot run lets nothing through
        raise Refused(f"the Arabic screen could not run ({e.__class__.__name__}), so nothing is written")
    allow = sorted({norm_path(a) for a in allow})
    by_file: Dict[str, Any] = {}
    if candidate["format"] == "edits":
        edits = candidate.get("edits")
        if not isinstance(edits, list) or not edits:
            raise Refused("the candidate's edits are not a list of edits")
        for e in edits:
            if not isinstance(e, dict) or set(e) != {"file", "anchor", "replacement"} or not all(
                    isinstance(e[k], str) for k in e):
                raise Refused("an edit is not {file, anchor, replacement}, each text")
            by_file.setdefault(norm_path(e["file"]), []).append(e)
    else:
        for path, hunks in parse_diff(candidate.get("diff")).items():
            by_file[norm_path(path)] = hunks
    targets = {rel: _inside(copy, rel, links) for rel in by_file}
    for rel in by_file:                          # the allowlist and the protected register, for every path, first
        check_path(rel, allow)
    out: Dict[str, bytes] = {}
    for rel, what in by_file.items():
        q = targets[rel]
        raw = q.read_bytes() if q.is_file() else None
        if q.exists() and not q.is_file():
            raise Refused(f"{rel} is not a file in the copy")
        if candidate["format"] == "diff":
            out[rel] = _apply_hunks(raw, what, rel)
            continue
        text, eol = (raw.decode("utf-8"), _eol(raw)) if raw is not None else (None, "\n")
        for e in what:
            if e["anchor"] == "":
                if text is not None:
                    raise Refused(f"{rel}: an edit with no anchor makes a new file, and the file is there")
                text = e["replacement"]
                continue
            if text is None:
                raise Refused(f"{rel} is not in the copy")
            a, r = e["anchor"].replace("\r\n", "\n").replace("\n", eol), e["replacement"].replace("\r\n", "\n").replace("\n", eol)
            n = text.count(a)
            if n != 1:
                raise Refused(f"{rel}: an anchor occurs {n} times, not once")
            text = text.replace(a, r)
        out[rel] = text.encode("utf-8")
    return out


# ── 2. the copy ──────────────────────────────────────────────────────────────────────────────────────────────────
def sandbox_root() -> pathlib.Path:
    v = os.environ.get(ROOT_SETTING)
    root = pathlib.Path(v) if v else pathlib.Path(tempfile.gettempdir()) / "ws-sandbox"
    root.mkdir(parents=True, exist_ok=True)
    return root


def _git(tree: pathlib.Path, work: str, *args: str, cwd: Optional[pathlib.Path] = None, timeout: int = 300) -> Dict[str, Any]:
    env = contain.scrubbed_env(work, GIT_ENV)
    return contain.run_argv(["git", *args], str(cwd or tree), env, timeout, cpu_seconds=timeout, address_mb=0)


def worktree_digest(copy: pathlib.Path, work: str) -> str:
    """The copy's working state as one SHA-256: its status (untracked files too) and its diff from HEAD."""
    st = _git(copy, work, "status", "--porcelain=v1", "--untracked-files=all", cwd=copy)
    df = _git(copy, work, "diff", "--no-color", "--no-ext-diff", "HEAD", cwd=copy)
    return _sha(st["stdout"] + "\0" + df["stdout"])


def _remove(tree: pathlib.Path, folder: pathlib.Path, work: str) -> bool:
    """The copy removed: its links taken out (never followed), git worktree remove --force, then the folder by its
    literal path; the worktree list pruned. True when nothing is left."""
    copy = folder / "tree"
    for rel in ("node_modules", "apps/workstation-superapp/node_modules"):
        q = copy / rel
        if os.path.islink(q):
            os.unlink(q)
    #  review 1 (N05): the copy is a repository of its own (see _make_copy), so removing it touches nothing of the
    #  live repository: the folder by its literal path - after every process still working in it, or still carrying
    #  this run's block (a child that started a session of its own outlives the process-group kill), is killed
    sweep(folder)

    def _writable(fn, path, _exc):
        #  PR 476 (Windows CI): git writes its object files read-only, and Windows refuses to delete a read-only
        #  file, so the copy stayed behind. The file's read-only flag is cleared (never through a link) and the
        #  delete tried once more; anything still refused is left for the check below to report
        try:
            if not os.path.islink(path):
                os.chmod(path, stat.S_IWRITE | stat.S_IREAD)
            fn(path)
        except OSError:
            pass
    for _ in range(3):
        if not folder.exists():
            break
        shutil.rmtree(str(folder), onexc=_writable)
        if folder.exists():
            time.sleep(0.5)                      # Windows: a just-ended child can hold a handle for a moment
    return not folder.exists()


def sweep(folder: pathlib.Path) -> int:
    """review 1 (N05), POSIX: kill every process (of any session) whose working folder lies in this run's folder or
    whose environment names this run's block; returns how many. Windows: nothing (its timeout kills the child only)."""
    if os.name != "posix" or not os.path.isdir("/proc"):
        return 0
    import signal
    base = _real(folder)
    mark = ("WS_SANDBOX_BLOCK=" + _real(folder / "block")).encode()
    n = 0
    for pid in os.listdir("/proc"):
        if not pid.isdigit() or int(pid) == os.getpid():
            continue
        try:
            cwd = os.path.realpath(f"/proc/{pid}/cwd")
            hit = cwd == base or cwd.startswith(base + os.sep)
            if not hit:
                with open(f"/proc/{pid}/environ", "rb") as f:
                    hit = mark in f.read().split(b"\0")
        except OSError:
            continue
        if hit:
            try:
                os.kill(int(pid), signal.SIGKILL)
                n += 1
            except OSError:
                pass
    return n


def _make_copy(tree: pathlib.Path, copy: pathlib.Path, commit: str, work: str) -> None:
    """The copy: review 1 (N05) - a repository OF ITS OWN (git clone --shared --no-checkout, its origin removed, then
    a detached checkout of the commit), never a worktree of the live repository. A worktree shares the live
    repository's refs, config and hooks, so a sandboxed test running git there (git branch -f, git config
    core.hooksPath) changed the live repository - a hook planted there runs on the Owner's next git command. The
    shared clone only READS the live repository's objects (objects/info/alternates); git never writes there."""
    made = _git(tree, work, "clone", "--quiet", "--shared", "--no-checkout", "--no-hardlinks", str(tree), str(copy))
    if made["exit"] != 0:
        raise Refused(f"the copy could not be made: {made['stderr'][-200:]}")
    _git(copy, work, "remote", "remove", "origin", cwd=copy)
    out = _git(copy, work, "checkout", "--quiet", "--detach", commit, cwd=copy)
    if out["exit"] != 0:
        raise Refused(f"the copy could not be made at {commit}: {out['stderr'][-200:]}")


def live_git_state(tree: pathlib.Path) -> str:
    """review 1 (N05): one SHA-256 of the live repository's git control files - HEAD, config, packed-refs, every
    loose ref, hook and info file, and the worktrees list - read as bytes. A run that changes it fails, named: a
    backstop for a child that escaped the Python block. Its folder is git's own answer (rev-parse --git-common-dir, which
    runs no hook); "unread" where git cannot say (the image holds no git: the sandbox never runs there)."""
    import subprocess
    try:
        r = subprocess.run(["git", "rev-parse", "--path-format=absolute", "--git-common-dir"], cwd=str(tree), shell=False,
                           capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60,
                           env={"PATH": os.environ.get("PATH") or os.defpath, "GIT_CONFIG_NOSYSTEM": "1",
                                "GIT_TERMINAL_PROMPT": "0"})
        g = pathlib.Path(r.stdout.strip()) if r.returncode == 0 and r.stdout.strip() else None
    except (OSError, subprocess.SubprocessError):
        g = None
    if g is None or not g.is_dir():
        return "unread"
    h = hashlib.sha256()
    for name in ("HEAD", "config", "packed-refs"):
        q = g / name
        h.update(name.encode() + b"\0" + (q.read_bytes() if q.is_file() else b"-") + b"\0")
    for sub in ("refs", "hooks", "info", "worktrees"):
        base = g / sub
        for dp, dn, fn in sorted(os.walk(base)) if base.is_dir() else []:
            dn.sort()
            for f in sorted(fn):
                q = pathlib.Path(dp) / f
                try:
                    h.update(str(q.relative_to(g)).encode() + b"\0" + q.read_bytes() + b"\0")
                except OSError:
                    h.update(str(q).encode() + b"\0?")
    return h.hexdigest()


def _real(p: Any) -> str:
    return os.path.realpath(str(p))


def _denied_roots(tree: pathlib.Path) -> List[str]:
    """review 1 (N05): what a sandboxed process never reads: the live repository (the tree the copy is made from and
    this platform's own), the data root, and the real home folder (the private markers, any key file) - each by its
    real path. The copy and the work folder are allowed whatever these say."""
    from agentic_core import store_paths
    out = [_real(tree), _real(PLATFORM), _real(store_paths.DATA_DIR), _real(os.path.expanduser("~"))]
    for name in contain.DATA_ROOTS:
        if os.environ.get(name):
            out.append(_real(os.environ[name]))
    return sorted(set(out))


def _readable(tree: pathlib.Path) -> List[str]:
    """Under a denied root, what a sandboxed process may still read: the linked node_modules folders (the copy's
    links lead there) and the interpreter's own folders."""
    import sys as _sys
    out = _modules(tree)
    out += [_real(p) for p in {_sys.prefix, _sys.base_prefix, _sys.exec_prefix, _sys.base_exec_prefix} if p]
    return sorted(set(out))


def _modules(tree: pathlib.Path) -> List[str]:
    return [_real(tree / rel) for rel in ("node_modules", "apps/workstation-superapp/node_modules") if (tree / rel).exists()]


def _block_env(block: pathlib.Path, copy: pathlib.Path, folder: pathlib.Path, tree: pathlib.Path) -> Dict[str, str]:
    """The settings the Python block reads (sitecustomize_block.py): where it may write, what it never reads."""
    return {"PYTHONPATH": str(block), "WS_SANDBOX_WRITE": os.pathsep.join([_real(copy), _real(folder)]),
            "WS_SANDBOX_DENY": os.pathsep.join(_denied_roots(tree)),
            "WS_SANDBOX_READ": os.pathsep.join(_readable(tree)), "WS_SANDBOX_BLOCK": _real(block),
            #  W2907 (F1): no user site - its .pth files (under HOME, which the command may write) run before
            #  sitecustomize; the block refuses a child Python that changes this
            "PYTHONNOUSERSITE": "1"}


def block_env(block: pathlib.Path, copy: pathlib.Path, folder: pathlib.Path, tree: pathlib.Path) -> Dict[str, str]:
    """W2904 (MCP-A04) - _block_env made importable for the outbound MCP client's launcher, unchanged: the one helper
    that builds the block's settings, so the client's children are blocked as the loop's commands are."""
    return _block_env(block, copy, folder, tree)


#  review 1 (N05): the table's commands that would run a candidate's code with no block at all. vitest runs the
#  candidate's TypeScript in Node, where the Python block does not reach: a planted test read the platform's keys
#  from /proc/<parent>/environ and the live tree's .env. Node's permission model (22.x) disables the native modules
#  vitest needs (ERR_DLOPEN_DISABLED, tried 2026-12-06), so the command is HELD here - refused before any copy is made -
#  until the worker runs the sandbox inside an operating-system boundary (a container or a user namespace). tsc reads
#  files and runs none of the candidate's code, and stays.
#  merged round G72 (FU-2622, P15.14) - the boundary is built (W3009's namespace layer), so vitest_file is no longer held
#  here: the table marks it "namespace", and it runs ONLY inside the box (node_modules and Node's own folder bound
#  read-only, box_reads), refused before any copy is made where the layer is not evaluable (_validate). Nothing is held
#  now; the table's other commands are unchanged.
HELD_COMMANDS = __import__("types").MappingProxyType({})     # nothing held; read-only, never a store
NODE_COMMANDS = ("vitest_file",)


def node_prefix() -> Optional[str]:
    """Node's own install folder (the folder above the bin holding `node`), by its real path, or None."""
    n = shutil.which("node")
    if not n:
        return None
    return os.path.dirname(os.path.dirname(os.path.realpath(n)))


def box_reads(name: str, tree: pathlib.Path) -> List[str]:
    """FU-2622 - what a command in the box reads beside the copy, read-only: for a Node command, the tree's linked
    node_modules folders (the copy's links lead there) and Node's own folder; for every other command, nothing. Refused
    where Node is not on this machine."""
    if name not in NODE_COMMANDS:
        return []
    pre = node_prefix()
    if not pre:
        raise Refused(f"{name} needs Node, which is not on this machine's PATH")
    return sorted(set(_modules(tree)) | {pre})


#  merged round G85 (FU-3021, P15.14) - THE WORKSPACE PACKAGES IN THE BOX. node_modules/@workstation/<name> is a link
#  into the tree's packages/<name>; the box binds the live node_modules read-only but never the live tree, so a test
#  importing a workspace package did not resolve. box_packages shows the COPY's packages/<name> (the candidate's own,
#  never the live tree's) read-only at each link's target (namespace.wrap copy_at). A link that leads anywhere but the
#  tree's own packages/ folder, or to a package the copy does not hold, is shown nothing (it stays unresolved).
WORKSPACE_SCOPE = "@workstation"


def box_packages(name: str, tree: pathlib.Path, copy: pathlib.Path) -> List[tuple]:
    """FU-3021 - for a Node command, [(the copy's packages/<name>, the link's target)] for each workspace package link
    of the tree's node_modules; for every other command, nothing."""
    if name not in NODE_COMMANDS:
        return []
    base, packages = _real(tree), os.path.join(_real(tree), "packages")
    out = set()
    for m in _modules(tree):
        scope = pathlib.Path(m) / WORKSPACE_SCOPE
        if not scope.is_dir():
            continue
        for link in sorted(scope.iterdir()):
            if not link.is_symlink():
                continue
            target = os.path.realpath(str(link))
            if os.path.dirname(target) != packages:
                continue                                 # only the tree's own packages/<name>, one level down
            mine = pathlib.Path(copy) / os.path.relpath(target, base)
            if mine.is_dir() and not mine.is_symlink() and _real(mine).startswith(_real(copy) + os.sep):
                out.add((str(mine), target))
    return sorted(out)


VITE_TEMP = ".vite-temp"


def box_writes(name: str, tree: pathlib.Path, work: pathlib.Path) -> List[tuple]:
    """FU-2622 - for a Node command, the one place inside the read-only node_modules a tool must write: vite bundles the
    app's config into node_modules/.vite-temp before vitest starts. A folder of the WORK folder is shown there, writable
    (namespace.wrap work_at); the live node_modules gains only that empty folder as its mount point, never a file."""
    if name not in NODE_COMMANDS:
        return []
    out = []
    for m in _modules(tree)[:1]:                         # the root node_modules: vite's nearest from the copy's config
        point = pathlib.Path(m) / VITE_TEMP
        point.mkdir(exist_ok=True)
        mine = pathlib.Path(work) / "vite-temp"
        mine.mkdir(exist_ok=True)
        out.append((str(mine), str(point)))
    return out


#  W2010 (G07) - the verifier's two files: the guard is appended to the spine's one file, the blinds file sits at the root
GUARD_FILE = "integration_tests/test_mvp_spine.py"
BLINDS_NAME = re.compile(r"^blinds_w\d+[a-z]?\.py$")
GUARD_NAME = re.compile(r"^def (test_w\d+[a-z]?_\w+)\(", re.M)


def check_placed(placed: Any) -> Dict[str, Any]:
    """W2010 - the verifier's guard and blinds, validated whole before any copy: {guard: text defining at least one
    test_w<N>_ function and nothing at the top of the file that runs on import but definitions, blinds: {path, text}}.
    Refused otherwise. Screened as a candidate is."""
    if not isinstance(placed, dict) or set(placed) - {"guard", "blinds"} or not isinstance(placed.get("guard"), str):
        raise Refused("the verifier's files are not {guard, blinds}")
    guard = placed["guard"]
    if "\0" in guard or not GUARD_NAME.search(guard):
        raise Refused("the verifier's guard defines no test_w<N>_ function")
    import ast
    try:
        tree_ = ast.parse(guard)
    except SyntaxError:
        raise Refused("the verifier's guard is not Python") from None
    if any(not isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Expr)) or
           (isinstance(n, ast.Expr) and not isinstance(n.value, ast.Constant)) for n in tree_.body):
        raise Refused("the verifier's guard runs something at import: only functions (and a docstring) are placed")
    out: Dict[str, Any] = {"guard": guard, "guard_sha256": _sha(guard)}
    b = placed.get("blinds")
    if b is not None:
        if not isinstance(b, dict) or set(b) != {"path", "text"} or not all(isinstance(b[k], str) for k in b):
            raise Refused("the verifier's blinds are not {path, text}")
        if not BLINDS_NAME.fullmatch(b["path"]):
            raise Refused("the verifier's blinds file is not blinds_w<N>.py at the copy's root")
        if "\0" in b["text"] or "BLINDS" not in b["text"]:
            raise Refused("the verifier's blinds file defines no BLINDS")
        out["blinds"] = {"path": b["path"], "text": b["text"], "sha256": _sha(b["text"])}
    try:
        if _quran_scan().phrases(guard + "\n" + (b or {}).get("text", "")):
            raise Refused(MARKED_ARABIC.replace("the candidate", "the verifier's files"))
    except Refused:
        raise
    except Exception as e:                       # noqa: BLE001 - a screen that cannot run lets nothing through
        raise Refused(f"the Arabic screen could not run ({e.__class__.__name__}), so nothing is written")
    return out


def _place(copy: pathlib.Path, placed: Dict[str, Any], links: frozenset) -> None:
    """W2010 - the verifier's files written into the copy (never through a link; the copy only)."""
    q = _inside(copy, GUARD_FILE, links)
    raw = q.read_bytes() if q.is_file() else b""
    eol = _eol(raw) if raw else "\n"
    add = placed["guard"].replace("\r\n", "\n").replace("\n", eol).encode("utf-8")
    q.parent.mkdir(parents=True, exist_ok=True)
    q.write_bytes(raw + (b"" if not raw or raw.endswith(eol.encode()) else eol.encode()) + eol.encode() + add)
    if placed.get("blinds"):
        b = _inside(copy, placed["blinds"]["path"], links)
        if b.exists():
            raise Refused("the copy already holds a file by the blinds file's name")
        b.write_bytes(placed["blinds"]["text"].encode("utf-8"))


def _validate(spec: Any, placed: Any = None) -> Dict[str, Any]:
    if not isinstance(spec, dict):
        raise Refused("the specification is not an object")
    commit = spec.get("commit")
    if not isinstance(commit, str) or not COMMIT.fullmatch(commit):
        raise Refused("the specification names no commit (7 to 64 hexadecimal characters)")
    allow = spec.get("allow")
    if not isinstance(allow, list) or not allow or not all(isinstance(a, str) for a in allow):
        raise Refused("the specification declares no files (allow)")
    cmds = spec.get("commands") or []
    if not isinstance(cmds, list):
        raise Refused("the specification's commands are not a list")
    built = []
    for c in cmds:
        if not isinstance(c, dict) or set(c) - {"name", "args"}:
            raise Refused("a command is not {name, args}")
        if c.get("name") in HELD_COMMANDS:
            raise Refused(f"{c.get('name')} is held: {HELD_COMMANDS[c.get('name')]}")
        b = build_argv(c.get("name"), c.get("args") or [])
        if b["namespace"]:
            #  W3009 (OS-03a) - refused before any copy is made where the namespace layer is not evaluable
            from agentic_core.sandbox import namespace as _ns3009
            a = _ns3009.availability()
            if not a["available"]:
                raise Refused(f"{b['name']} runs only inside the namespace layer: {a['why']}")
        built.append(b)
    if spec.get("candidate") is None and placed is None:
        raise Refused("the specification carries no candidate (a base run is the verifier's, with its guard placed)")
    return {"commit": commit, "allow": allow, "commands": built, "candidate": spec.get("candidate"),
            "seconds": int(spec.get("seconds") or DEFAULT_SECONDS), "disk_mb": int(spec.get("disk_mb") or DEFAULT_NEED_MB)}


def run(spec: Any, *, job_id: str, tree: Optional[pathlib.Path] = None, stop: Optional[threading.Event] = None,
        check: Optional[Callable[[], None]] = None, placed: Any = None) -> Dict[str, Any]:
    """One sandboxed build (the module's five steps). Returns the result; the copy is gone whatever happened. W2010:
    `placed` is the verifier's guard and blinds (check_placed), written after the candidate."""
    t0 = time.monotonic()
    refuse_unless_worker()
    if not isinstance(job_id, str) or not JOB_ID.fullmatch(job_id):
        raise Refused("the job id is not a plain id")
    s = _validate(spec, placed)
    put = check_placed(placed) if placed is not None else None
    tree = pathlib.Path(tree or TREE)
    root = sandbox_root()
    free = shutil.disk_usage(str(root)).free // (1024 * 1024)
    if free < s["disk_mb"]:
        raise Refused(f"the sandbox needs {s['disk_mb']} MB free and {free} MB is free")
    folder = pathlib.Path(tempfile.mkdtemp(prefix=f"ws-sbx-{job_id}-", dir=str(root)))
    work = str(folder / "env")
    os.mkdir(work)
    copy = folder / "tree"
    result: Dict[str, Any] = {"job_id": job_id, "commit": s["commit"], "state": "failed", "reason": None,
                              "candidate_sha256": _sha(json.dumps(s["candidate"], sort_keys=True, ensure_ascii=False)),
                              "commands": [], "network": NETWORK_SAID, "copy": None}

    #  review 1 (N05): the Owner's stop and the job's checkpoint reach a command WHILE it runs (before, they were
    #  read only between commands, so a 30-minute command ran on after the stop): a watcher calls the checkpoint every
    #  two seconds and, on the caller's stop or a refusal from the checkpoint, sets `halt`, which kills the command
    halt, said, done_w = threading.Event(), [], threading.Event()

    def _watch() -> None:
        while not done_w.wait(2.0):
            if stop is not None and stop.is_set():
                said.append("stopped")
            elif check is not None:
                try:
                    check()
                except Exception as e:           # noqa: BLE001 - the checkpoint's refusal is the stop's reason
                    said.append(str(getattr(e, "reason", e)) or "stopped")
            if said:
                halt.set()
                return
    if stop is not None or check is not None:
        threading.Thread(target=_watch, daemon=True).start()

    def _halt() -> None:
        if stop is not None and stop.is_set():
            raise Stopped("stopped")
        if check is not None:
            check()
        if time.monotonic() - t0 > s["seconds"]:
            raise TimeoutError("its seconds")
    try:
        live_before = live_git_state(tree)
        _make_copy(tree, copy, s["commit"], work)
        for rel in ("node_modules", "apps/workstation-superapp/node_modules"):
            src, dst = tree / rel, copy / rel
            if src.exists() and dst.parent.is_dir() and not os.path.lexists(dst):
                os.symlink(os.path.realpath(src), dst, target_is_directory=True)
        result["copy"] = str(copy)
        before = worktree_digest(copy, work)
        result["tree_before"] = before
        try:
            links = tracked_links(copy, work)
            writes = plan(copy, s["candidate"], s["allow"], links) if s["candidate"] is not None else {}
        except Refused as e:
            result.update(state="refused", reason=str(e), tree_after=worktree_digest(copy, work))
            return result
        for rel, b in writes.items():
            q = _inside(copy, rel, links)
            q.parent.mkdir(parents=True, exist_ok=True)
            q.write_bytes(b)
        new = [rel for rel in writes if _git(copy, work, "ls-files", "--error-unmatch", "--", rel, cwd=copy)["exit"] != 0]
        if new:
            _git(copy, work, "add", "-N", "--", *new, cwd=copy)       # intent to add, in the copy's own index only
        diff = _git(copy, work, "diff", "--no-color", "--no-ext-diff", "HEAD", cwd=copy)
        result.update(diff=diff["stdout"], diff_cut=diff["stdout_cut"], diff_sha256=_sha(diff["stdout"]),
                      tree_after=worktree_digest(copy, work))
        if put is not None:
            #  W2010 - the verifier's guard and blinds, after the candidate's diff is read (they are not the candidate's)
            _place(copy, put, links)
            result["placed"] = {"guard_sha256": put["guard_sha256"],
                                "blinds": ({"path": put["blinds"]["path"], "sha256": put["blinds"]["sha256"]}
                                           if put.get("blinds") else None)}
        block = folder / "block"
        block.mkdir()
        shutil.copyfile(str(BLOCK), str(block / "sitecustomize.py"))
        failed = None
        for c in s["commands"]:
            _halt()
            left = max(1.0, s["seconds"] - (time.monotonic() - t0))
            env = contain.scrubbed_env(work, _block_env(block, copy, folder, tree) if c["network_block"] else None)
            argv = c["argv"]
            if c["namespace"]:
                #  W3009 (OS-03a) - inside the namespace layer: the copy read-only, the work folder the only write
                from agentic_core.sandbox import namespace as _ns3009
                argv = _ns3009.wrap(c["argv"], copy=copy, work=pathlib.Path(work), env=env, cwd=copy / c["cwd"],
                                    tree=tree, extra_ro=box_reads(c["name"], tree),   # FU-2622 (merged round G72)
                                    work_at=box_writes(c["name"], tree, pathlib.Path(work)),
                                    copy_at=box_packages(c["name"], tree, copy),     # FU-3021 (merged round G85)
                                    own_hosts=c["name"] in NODE_COMMANDS)
            r = contain.run_argv(argv, str(copy / c["cwd"]), env, min(c["timeout"], left), stop=halt,
                                 cpu_seconds=c["cpu_seconds"], address_mb=c["address_mb"])
            r.update(name=c["name"], stdout_sha256=_sha(r["stdout"]), stderr_sha256=_sha(r["stderr"]))
            result["commands"].append(r)
            if r["stopped"]:
                raise Stopped(said[0] if said else "stopped")
            if r["timed_out"]:
                raise TimeoutError(f"the command {c['name']} ran past its timeout")
            if r["exit"] != 0 and failed is None:
                failed = f"the command {c['name']} exited {r['exit']}"
        if live_git_state(tree) != live_before:
            failed = ("the live repository's git control files changed during the run (refs, config, hooks): a "
                      "sandboxed process reached beyond the copy; the Owner should read them")
        result.update(state="failed" if failed else "done", reason=failed)
        return result
    except Stopped as e:
        result.update(state="stopped", reason=str(e))
        return result
    except TimeoutError as e:
        result.update(state="timed_out", reason=str(e) or "its seconds")
        return result
    except (Refused, contain.Refused) as e:
        result.update(state="refused", reason=str(e))
        return result
    except Exception as e:                       # noqa: BLE001 - a stop raised by the job's checkpoint is said as one
        if e.__class__.__name__ == "JobStopped":
            result.update(state="stopped", reason=str(getattr(e, "reason", e)))
            return result
        raise
    finally:
        done_w.set()
        result["copy_removed"] = _remove(tree, folder, work)
        result["seconds"] = round(time.monotonic() - t0, 3)


# ── the job's record and the job runner ──────────────────────────────────────────────────────────────────────────
def job_folder(job_id: str) -> pathlib.Path:
    from agentic_core.organism import jobs
    if not JOB_ID.fullmatch(str(job_id)):
        raise Refused("the job id is not a plain id")
    return jobs.jobs_dir() / "sandbox" / str(job_id)


def keep_spec(job_id: str, spec: Dict[str, Any]) -> pathlib.Path:
    """The specification kept with its job (validated first; written once)."""
    _validate(spec)
    d = job_folder(job_id)
    d.mkdir(parents=True, exist_ok=True)
    p = d / "spec.json"
    if p.exists():
        raise Refused("this job already has its specification")
    p.write_bytes((json.dumps(spec, indent=1, ensure_ascii=False) + "\n").encode("utf-8"))
    return p


async def run_job(job: Dict[str, Any], check: Callable[[], None]) -> str:
    """jobs.py's runner for loop_sandbox_build: the job's kept specification run in a thread; on the job's timeout or
    the process stopping, the run is stopped and its copy removed before this returns."""
    from agentic_core.organism import jobs
    d = job_folder(job["id"])
    try:
        spec = json.loads((d / "spec.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raise jobs.JobStopped("no build specification is kept with this job")
    stop = threading.Event()
    fut = asyncio.ensure_future(asyncio.to_thread(run, spec, job_id=job["id"], stop=stop, check=check))
    try:
        result = await asyncio.shield(fut)
    except asyncio.CancelledError:
        stop.set()
        try:
            await asyncio.wait_for(asyncio.shield(fut), timeout=120)
        except BaseException:                    # noqa: BLE001 - the stop is the answer; the copy is removed by run
            pass
        raise
    except Refused as e:
        raise jobs.JobStopped(f"refused by the sandbox: {e}")
    raw = (json.dumps(result, indent=1, ensure_ascii=False) + "\n").encode("utf-8")
    tmp = d / "result.json.tmp"
    tmp.write_bytes(raw)
    os.replace(tmp, d / "result.json")
    if result["state"] == "stopped" and result.get("reason") == jobs.STOPPED:
        raise jobs.JobStopped(jobs.STOPPED)              # N05 review 2 - the Owner's stop, said as the queue says it
    if result["state"] != "done":
        raise jobs.JobStopped(f"the sandbox's build {result['state']}: {str(result.get('reason'))[:200]}")
    return f"sandbox result sha256 {_sha(raw)[:16]} (done)"
