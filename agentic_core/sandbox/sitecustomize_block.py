"""W2008 (P7.8) - A BEST-EFFORT BLOCK for the sandbox's Python commands, copied by the runner as sitecustomize.py into a
temporary folder put first on PYTHONPATH. It is a BLOCK, never isolation: a native program it does not start, or a
child that escapes it some way not named here, is not stopped by it, and every result says so.

Review 1 (N05) found the first block (a patched socket.connect) let a candidate's code - a blinds file the table runs,
or any module a guard imports - read the live tree's .env, write outside the copy, plant a hook in the live repository
and run a shell. The block is now an AUDIT HOOK (sys.addaudithook: it cannot be removed from inside the process) that
refuses, by raising PermissionError before the operation runs:
  * opening, listing or changing anything under a denied root (WS_SANDBOX_DENY: the live tree, the data root, the real
    home folder), except what WS_SANDBOX_READ allows to be read (the linked node_modules, the interpreter's folders),
    and another process's /proc folder (its environment holds the platform's keys);
  * writing, making, removing, renaming, linking or changing the mode of anything outside WS_SANDBOX_WRITE (the copy and
    its work folder), and opening a folder outside it (a folder's descriptor would let a relative open write there);
  * a shell (os.system, sh, bash, cmd, powershell...), any program but Python, git, node and npx, an argument naming a
    denied root, and a child Python started without this block on its PYTHONPATH;
  * loading native code through ctypes (on Windows, ctypes's own import is refused as an ImportError);
  * on Windows, opening another process to read, write or run code in its memory (_winapi.OpenProcess: the way to its
    environment there, as /proc/<pid>/environ is elsewhere), and a process started through _winapi.CreateProcess that
    is not a program a sandboxed command may start (a Python one only right after subprocess.Popen checked it);
  * a connection, a datagram or a name lookup beyond the loopback.
It imports only the standard library and reads only its own settings."""
import os as _os
import sys as _sys
import threading as _threading

_MARK = "W2008 sandbox: a connection beyond the loopback is blocked (a best-effort block, not isolation)"
_REFUSED = "W2008 sandbox: refused by the best-effort block, not isolation"


def _list(name):
    return [_os.path.realpath(p) for p in (_os.environ.get(name) or "").split(_os.pathsep) if p]


_WRITE = _list("WS_SANDBOX_WRITE")
_DENY = _list("WS_SANDBOX_DENY")
_READ = _list("WS_SANDBOX_READ") + [_os.path.realpath(p) for p in
                                    {_sys.prefix, _sys.base_prefix, _sys.exec_prefix, _sys.base_exec_prefix} if p]
_BLOCK = _os.environ.get("WS_SANDBOX_BLOCK") or ""
_SELF = str(_os.getpid())
_WINDOWS = _os.name == "nt"
_TL = _threading.local()                        # Windows: subprocess.Popen checked the child CreateProcess starts next
#  PR 476 (Windows CI): the null device. Windows' realpath gives "nul" back as \\.\NUL, and logging's FileHandler (pytest
#  opens one on os.devnull whatever its settings) asks for abspath("nul"), \\.\nul - neither is "nul", so pytest's own
#  start was refused as "a write outside the copy". Only these exact spellings of the device, compared casefolded, and
#  only on Windows (on POSIX realpath is absolute: "nul" never came back from it)
_NULL = ("nul", "\\\\.\\nul", "\\\\?\\nul")
#  on Windows a process opened with any of these rights can read, write or run code in its memory (VM_READ, VM_WRITE,
#  VM_OPERATION, CREATE_THREAD): PROCESS_ALL_ACCESS holds them all
_PROCESS_MEMORY = 0x0010 | 0x0020 | 0x0008 | 0x0002
_PROGRAMS = ("python", "python3", "git")
_GIT_SAFE = ("user.name", "user.email", "commit.gpgsign", "tag.gpgsign", "init.defaultbranch", "core.autocrlf",
             "core.safecrlf", "core.quotepath", "color.ui", "gc.auto", "safe.directory", "protocol.file.allow")
_GIT_NEVER = ("filter-branch", "bisect", "submodule", "difftool", "mergetool", "send-email", "daemon", "instaweb",
              "credential", "svn", "p4", "cvsimport", "cvsserver", "archimport", "web--browse", "upload-pack",
              "receive-pack", "shell", "http-backend", "remote-ext", "help")
_GIT_ENV_NEVER = ("GIT_CONFIG", "GIT_EXEC_PATH", "GIT_SSH", "GIT_PAGER", "GIT_EDITOR", "GIT_SEQUENCE_EDITOR",
                  "GIT_EXTERNAL_DIFF", "GIT_ASKPASS", "GIT_DIR", "GIT_WORK_TREE", "GIT_COMMON_DIR", "GIT_TEMPLATE_DIR",
                  "GIT_ALTERNATE_OBJECT_DIRECTORIES", "GIT_OBJECT_DIRECTORY", "GIT_INDEX_FILE", "GIT_PROXY",
                  "GIT_ALLOW_PROTOCOL", "GIT_PROTOCOL_FROM_USER", "GIT_SEQUENCE", "GIT_DIFF_OPTS")
_SHELLS = ("sh", "bash", "dash", "zsh", "ksh", "csh", "tcsh", "fish", "cmd", "powershell", "pwsh", "busybox", "env")
_W = getattr(_os, "O_WRONLY", 1) | getattr(_os, "O_RDWR", 2) | getattr(_os, "O_CREAT", 64) | \
     getattr(_os, "O_APPEND", 1024) | getattr(_os, "O_TRUNC", 512)


def _under(p, roots, fold=False):
    """p lies in one of roots. fold: compared casefolded (a folder a case-insensitive disk reads under another
    spelling is still the folder) - used only where it refuses more (the denied roots, the copy's git folder), never
    to allow a write. Both sides are always normcased: on Windows the disk itself does not tell C:\\Copy from c:/copy
    (a write the disk puts in the copy is in the copy); on POSIX normcase changes nothing."""
    nc = _os.path.normcase
    p, roots = nc(p), [nc(r) for r in roots]
    if fold:
        p, roots = p.casefold(), [r.casefold() for r in roots]
    return any(p == r or p.startswith(r.rstrip(_os.sep) + _os.sep) for r in roots)


def _path(p, dir_fd=None):
    if isinstance(p, int):
        p = "/proc/self/fd/%d" % p
        try:
            return _os.path.realpath(_os.readlink(p))
        except OSError:
            return None
    if isinstance(p, bytes):
        p = _os.fsdecode(p)
    if not isinstance(p, str):
        p = _os.fspath(p) if hasattr(p, "__fspath__") else str(p)
    if dir_fd is not None and not _os.path.isabs(p):
        try:
            p = _os.path.join(_os.readlink("/proc/self/fd/%d" % dir_fd), p)
        except OSError:
            return "?"
    return _os.path.realpath(p)


def _no(what):
    raise PermissionError("%s: %s" % (_REFUSED, what))


def _read_ok(p):
    if p is None or p == "?":
        return p is None
    if _under(p, _WRITE):
        return True
    if p.startswith("/proc/"):
        seg = p.split("/")[2]
        if seg.isdigit() and seg != _SELF:
            return False
    return not _under(p, _DENY, True) or _under(p, _READ)


def _write_ok(p):
    if p is None:
        return True
    if _under(p, [w.rstrip(_os.sep) + _os.sep + ".git" for w in _WRITE], True):
        return False                            # the copy's git folder (its config and hooks run programs), any case
    return p in ("/dev/null", "/dev/tty") or (_WINDOWS and p.casefold() in _NULL) or _under(p, _WRITE) or \
        p.startswith("/proc/self/") or p.startswith("/proc/%s/" % _SELF)


def _loopback(address):
    if not isinstance(address, tuple):          # a local (AF_UNIX) socket's path
        return True
    host = str(address[0]).strip().lower() if address else ""
    return host in ("localhost", "::1", "0:0:0:0:0:0:0:1", "") or host.startswith("127.")


def _program(argv0):
    b = _os.path.basename(_os.fsdecode(argv0) if isinstance(argv0, bytes) else str(argv0)).lower()
    for suf in (".exe", ".cmd", ".bat"):
        if b.endswith(suf):
            b = b[: -len(suf)]
    return b


def _cmdline(line):
    """A Windows command line as its arguments (subprocess hands the audit hook one string there: list2cmdline's
    output): quoted runs kept whole, quotes removed. Stricter, never looser, than one name: every part is checked."""
    line = _os.fsdecode(line) if isinstance(line, bytes) else str(line)
    out, cur, quoted, have = [], [], False, False
    for ch in line:
        if ch == '"':
            quoted, have = not quoted, True
        elif ch in " \t" and not quoted:
            if cur or have:
                out.append("".join(cur))
            cur, have = [], False
        else:
            cur.append(ch)
    if cur or have:
        out.append("".join(cur))
    return out


def _check_child(executable, args, env):
    args = (_cmdline(args) if _WINDOWS else [args]) if isinstance(args, (str, bytes)) else list(args or [])
    first = executable if executable else (args[0] if args else "")
    prog = _program(first)
    if prog in _SHELLS or not (prog in _PROGRAMS or prog.startswith("python")):
        _no("the program %s is not one a sandboxed command may start" % prog[:40])
    for a in [first] + args[1:]:
        a = _os.fsdecode(a) if isinstance(a, bytes) else str(a)
        for piece in [a] + a.split("=")[1:]:
            if piece and ("/" in piece or "\\" in piece or piece.startswith(".")):
                if not _read_ok(_path(piece)):
                    _no("an argument names a folder a sandboxed command never reads")
    if prog == "git":
        _check_git([_os.fsdecode(a) if isinstance(a, bytes) else str(a) for a in args[1:]], env)
    if prog.startswith("python") and env is not None:
        e = {(_os.fsdecode(k) if isinstance(k, bytes) else k): (_os.fsdecode(v) if isinstance(v, bytes) else v)
             for k, v in dict(env).items()}
        if _BLOCK and _BLOCK not in str(e.get("PYTHONPATH", "")).split(_os.pathsep):
            _no("a child Python without the block on its PYTHONPATH")
        for k in ("WS_SANDBOX_WRITE", "WS_SANDBOX_DENY", "WS_SANDBOX_READ", "WS_SANDBOX_BLOCK"):
            if e.get(k) != _os.environ.get(k):
                _no("a child Python with the block's settings changed")


def _check_git(a, env):
    """git may read and record in the copy; it is never handed a setting, an option or a subcommand that runs another
    program (a hook path, an alias, a pager, an upload-pack, an ext:: remote, a filter)."""
    i, sub = 0, None
    while i < len(a):
        x = a[i]
        low = x.lower()
        if sub is None and (x == "-c" or (x.startswith("-c") and len(x) > 2)):
            kv = a[i + 1] if x == "-c" and i + 1 < len(a) else x[2:]
            if kv.split("=", 1)[0].lower() not in _GIT_SAFE:
                _no("a git setting that is not one a sandboxed command may give")
            i += 2 if x == "-c" else 1
            continue
        if low.startswith(("--config-env", "--exec", "--upload-pack", "--receive-pack", "--template", "--git-dir",
                           "--work-tree", "--namespace", "--super-prefix", "--extcmd", "--tool", "--exec-path")) or \
                (x == "-u" and sub in ("clone", "fetch", "pull", "ls-remote", "archive")) or "ext::" in low or "fd::" in low:
            _no("a git option that runs another program or reaches another repository")
        if sub is None and not x.startswith("-"):
            sub = low
            if sub in _GIT_NEVER or sub.startswith(("credential", "remote-", "http-")):
                _no("a git command that runs another program")
            if sub == "rebase" and any(y.startswith(("--exec", "-x")) for y in a[i + 1:]):
                _no("a git command that runs another program")
            if sub == "config":
                keys = [y for y in a[i + 1:] if not y.startswith("-")]
                if keys and keys[0].lower() not in _GIT_SAFE:
                    _no("a git setting that is not one a sandboxed command may give")
        i += 1
    for k in (dict(env) if env is not None else _os.environ):
        k = _os.fsdecode(k) if isinstance(k, bytes) else str(k)
        if k.upper().startswith(_GIT_ENV_NEVER):
            _no("a git setting given through the environment")


def _hook(event, args):
    if event == "open":
        p, mode, flags = (list(args) + [None, None, None])[:3]
        q = _path(p)
        writing = bool((flags or 0) & _W) or (isinstance(mode, str) and any(c in mode for c in "wax+"))
        if writing and not _write_ok(q):
            _no("a write outside the copy")
        if not _read_ok(q):
            _no("a read of a folder a sandboxed command never reads")
        if q not in (None, "?") and not _under(q, _WRITE) and _os.path.isdir(q):
            _no("a folder opened outside the copy")
    elif event in ("os.listdir", "os.scandir", "os.chdir", "glob.glob", "os.walk"):
        if args and not _read_ok(_path(args[0])):
            _no("a listing of a folder a sandboxed command never reads")
    elif event in ("os.remove", "os.rmdir", "os.mkdir", "os.chmod", "os.chown", "os.utime", "os.truncate",
                   "os.chflags", "os.lchflags", "os.setxattr", "os.removexattr", "shutil.rmtree", "os.mkfifo",
                   "os.mknod"):
        dir_fd = args[-1] if event in ("os.remove", "os.rmdir", "os.mkdir", "os.chmod", "os.chown", "os.utime",
                                        "shutil.rmtree") and len(args) > 1 and isinstance(args[-1], int) else None
        if args and not _write_ok(_path(args[0], dir_fd)):
            _no("a change outside the copy")
    elif event in ("os.rename", "os.link", "os.symlink", "shutil.copyfile", "shutil.copymode", "shutil.copystat",
                   "shutil.move", "shutil.copytree"):
        if len(args) > 1 and not _write_ok(_path(args[1])):
            _no("a change outside the copy")
        if event in ("os.rename", "shutil.move") and args and not _write_ok(_path(args[0])):
            _no("a change outside the copy")
        if args and not _read_ok(_path(args[0])):
            _no("a read of a folder a sandboxed command never reads")
    elif event in ("os.system", "pty.spawn", "os.startfile"):
        _no("a shell")
    elif event == "subprocess.Popen":
        executable, a, cwd, env = (list(args) + [None] * 4)[:4]
        _TL.popen = False
        _check_child(executable, a, env)
        if cwd is not None and not _read_ok(_path(cwd)):
            _no("a child started in a folder a sandboxed command never reads")
        _al = (_cmdline(a) if _WINDOWS else [a]) if isinstance(a, (str, bytes)) else list(a or [])
        _TL.popen = _program(executable if executable else (_al[0] if _al else ""))
    elif event == "_winapi.CreateProcess":
        #  PR 476: Windows' own way to start a process (subprocess.Popen calls it after its own audit event; a
        #  candidate can call it directly, past that event). Its event carries no environment, so a Python child is
        #  allowed only when subprocess.Popen has just checked it (its environment, the block on its PYTHONPATH)
        checked, _TL.popen = getattr(_TL, "popen", False), False
        app, line = (list(args) + [None, None])[:2]
        first = app
        if not first:
            line = (_os.fsdecode(line) if isinstance(line, bytes) else str(line or "")).lstrip()
            first = line[1:].split('"', 1)[0] if line.startswith('"') else (line.split() or [""])[0]
        #  the program subprocess.Popen just checked in full (its whole argv, and a Python's environment) is the one
        #  started here: Windows hands CreateProcess the resolved path of the program (git's install folder, which a
        #  sandboxed command never reads), so checking that path again refused the table's own git and python.
        #  Anything else - a direct call, or a program other than the one checked - is checked here as before
        if checked:
            #  the CreateProcess that follows a checked Popen in this thread is that Popen's own (nothing runs between
            #  them); Windows reports its program in forms that do not compare by name (seen on CI as "\x02")
            return
        try:
            _check_child(first, [first], None)
        except PermissionError as e:
            raise PermissionError("%s (CreateProcess %r)" % (e, (app, line)[:2])) from None
        if _program(first).startswith("python"):
            _no("a child Python started past subprocess (its environment unchecked)")
    elif event == "_winapi.OpenProcess":
        pid, access = (list(args) + [None, None])[:2]
        if str(pid) != _SELF and int(access or 0) & _PROCESS_MEMORY:
            _no("another process's memory (its environment holds the platform's keys)")
    elif event == "os.spawn":
        #  its arguments are (mode, path, args, env): the first is the mode, never a program; refused, as it always
        #  was (the mode named no program a sandboxed command may start) - subprocess is the way to start one
        _no("a process started through os.spawn*")
    elif event in ("os.exec", "os.posix_spawn"):
        _check_child(args[0] if args else "", args[1] if len(args) > 1 else [], args[2] if len(args) > 2 else None)
    elif event in ("ctypes.dlopen", "ctypes.dlsym", "ctypes.dlsym/handle"):
        #  PR 476 (Windows CI): on Windows `import ctypes` itself loads kernel32 (its GetLastError), so the refusal
        #  raised a PermissionError out of the import and a module that falls back when ctypes cannot be imported
        #  (platformdirs, loaded by a pytest plugin: pytest exited 3) failed instead. There, while ctypes is still being
        #  imported, the refusal is an ImportError: ctypes is unavailable, nothing native is loaded. Elsewhere, as before
        _m = _sys.modules.get("ctypes")
        if _WINDOWS and getattr(getattr(_m, "__spec__", None), "_initializing", False):
            raise ImportError("%s: %s" % (_REFUSED, "native code through ctypes (ctypes is unavailable here)"))
        _no("native code through ctypes")
    elif event in ("socket.connect", "socket.sendto", "socket.sendmsg"):
        sock, address = (list(args) + [None, None])[:2]
        fam = getattr(sock, "family", None)
        import socket as _s
        if fam in (_s.AF_INET, getattr(_s, "AF_INET6", -1)) and address is not None and not _loopback(address):
            raise ConnectionRefusedError(_MARK)
    elif event in ("socket.getaddrinfo", "socket.gethostbyname", "socket.gethostbyname_ex", "socket.gethostbyaddr"):
        host = args[0] if args else None
        host = host.decode("ascii", "replace") if isinstance(host, bytes) else host
        if host is not None and not _loopback((host or "",)):
            raise ConnectionRefusedError(_MARK)


_sys.addaudithook(_hook)
