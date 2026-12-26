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
W2907 (F1) found a child Python could start past it: -I, -E and -S skip sitecustomize or PYTHONPATH, so such a child
read the live tree's .env. It now also refuses, on every way to start a process (subprocess, os.exec*, os.spawn*,
os.posix_spawn, _posixsubprocess.fork_exec, which it wraps - every program on its list - and Windows' CreateProcess
command line):
  * a child Python given -I, -E or -S, alone or in a cluster (-IE, -Es), or options it cannot read as Python does;
    -s, -B, -u and -X still load this block and stay allowed;
  * a child Python whose PYTHONPATH does not start with this block, spelled as an absolute path (a sitecustomize ahead
    of it), or names a folder the sandbox can write after it (a module there is imported before the block loads), or
    whose PYTHONNOUSERSITE differs from this process's (a user site's .pth runs before sitecustomize), or that is told
    to find itself elsewhere (PYTHONHOME, PYTHONUSERBASE, a bytecode prefix); every child is checked against the
    settings read as the block loaded (never os.environ, which the sandboxed code can change), and
    os.putenv/os.unsetenv of the settings, PYTHONPATH and PYTHONNOUSERSITE are refused;
  * a program started from inside the copy or its work folder (an interpreter copied there with its own pyvenv.cfg);
  * any change to the block's own folder (the block emptied from inside), and an argument naming it.
W2904 (MCP-A04, merged round G10): WS_SANDBOX_NET=none, a mode the outbound MCP client's children run under (unset
for every other command, whose block is unchanged): EVERY connection, bind, datagram and name lookup is refused, and
(G167 review 2) no internet socket is made at all, so nothing can listen either,
the loopback and a local (AF_UNIX) socket included. Read once as the block loads, frozen like the other settings,
and a child Python must carry the same value.
It imports only the standard library and reads only its own settings."""
import os as _os
import sys as _sys
import threading as _threading

_MARK = "W2008 sandbox: a connection beyond the loopback is blocked (a best-effort block, not isolation)"
_REFUSED = "W2008 sandbox: refused by the best-effort block, not isolation"


#  W2907 (weak spot 1): the block's own settings, read ONCE as it loads. Code inside the sandbox can change os.environ
#  (and through it the environment its children inherit), so neither the block's own path checks nor a child's check
#  ever read os.environ again: a child's environment is compared with this snapshot, and os.putenv/os.unsetenv of these
#  keys (os.environ's way to the real environment) are refused
_SETTINGS = ("WS_SANDBOX_WRITE", "WS_SANDBOX_READ", "WS_SANDBOX_DENY", "WS_SANDBOX_BLOCK", "PYTHONNOUSERSITE",
             "WS_SANDBOX_NET")
_SNAP = {k: _os.environ.get(k) for k in _SETTINGS + ("PYTHONPATH",)}
_FROZEN = frozenset(k.upper() if _os.name == "nt" else k for k in _SNAP)


def _list(name):
    return [_os.path.realpath(p) for p in (_SNAP.get(name) or "").split(_os.pathsep) if p]


_WRITE = _list("WS_SANDBOX_WRITE")
_DENY = _list("WS_SANDBOX_DENY")
_READ = _list("WS_SANDBOX_READ") + [_os.path.realpath(p) for p in
                                    {_sys.prefix, _sys.base_prefix, _sys.exec_prefix, _sys.base_exec_prefix} if p]
_BLOCK = _SNAP["WS_SANDBOX_BLOCK"] or ""
#  W2904 - the network mode: "none" refuses every connection, bind, datagram and name lookup, the loopback included
_NET_NONE = (_SNAP.get("WS_SANDBOX_NET") or "").strip().lower() == "none"
_NET_MARK = "W2904 sandbox: the network is none here (every connection, bind and lookup is refused; a block, not isolation)"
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
    if _BLOCK and p != "?" and (_under(p, [_BLOCK], True) or _under(_BLOCK, [p], True)):
        return False                            # W2907: the block's own folder (emptied, it would block nothing)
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


#  W2907 (F1): the interpreter's own options. Each short option Python knows, by what it does to this block: the ones that
#  skip it (-I: no PYTHONPATH, no user site; -E: no PYTHON* variable, so no PYTHONPATH; -S: no site, so no
#  sitecustomize), the ones that take a value (the value is never read as an option) and the ones that end the options
#  (-c, -m: what follows is the program's). -s (no user site) still imports sitecustomize from PYTHONPATH: allowed
_PY_SKIP = "IES"
_PY_VALUE = "WX"
_PY_END = "cm"
_PY_PLAIN = "bBdhiOPqRsuvVx?"
_PY_LONG = ("--help", "--version", "--help-env", "--help-xoptions", "--help-all")
#  a variable that moves where the child Python finds itself or its site folders (a prefix the block then reads as its
#  own, a user site whose .pth runs before sitecustomize, cached bytecode in place of the block's): never handed on
_PY_ENV_NEVER = ("PYTHONHOME", "PYTHONUSERBASE", "PYTHONEXECUTABLE", "PYTHONPLATLIBDIR", "PYTHONPYCACHEPREFIX",
                 "__PYVENV_LAUNCHER__")


def _text(a):
    """An argument as text; anything that is not text, bytes or a path cannot be read, so it is refused."""
    if isinstance(a, bytes):
        return _os.fsdecode(a)
    if isinstance(a, str):
        return a
    if hasattr(a, "__fspath__"):
        return _text(_os.fspath(a))
    _no("an argument that cannot be read")


def _split_line(line):
    """A Windows command line split the way the C runtime splits it (quotes group, backslashes before a quote halve);
    an unclosed quote cannot be read the same way twice, so it is refused."""
    out, cur, i, quoted, started = [], [], 0, False, False
    while i < len(line):
        ch = line[i]
        if ch == "\\":
            n = 0
            while i < len(line) and line[i] == "\\":
                n, i = n + 1, i + 1
            if i < len(line) and line[i] == '"':
                cur.append("\\" * (n // 2))
                if n % 2:
                    cur.append('"')
                    i += 1
            else:
                cur.append("\\" * n)
            started = True
            continue
        if ch == '"':
            quoted, started = not quoted, True
        elif ch in " \t" and not quoted:
            if started:
                out.append("".join(cur))
            cur, started = [], False
        else:
            cur.append(ch)
            started = True
        i += 1
    if quoted:
        _no("a command line that cannot be read")
    if started:
        out.append("".join(cur))
    return out


def _python_options(args):
    """W2907: refuse a child Python whose options skip this block (-I, -E, -S, alone or in any cluster such as -IE or
    -Es), or that cannot be read as Python reads them. Options end at the script, '-', '--', -c or -m."""
    i = 0
    while i < len(args):
        a = args[i]
        if a in ("-", "--") or not a.startswith("-"):
            return
        if a.startswith("--"):
            if a == "--check-hash-based-pycs" and i + 1 < len(args):
                i += 2
                continue
            if a.startswith("--check-hash-based-pycs="):
                i += 1
                continue
            if a not in _PY_LONG:
                _no("a child Python option that cannot be read")
            i += 1
            continue
        j = 1
        while j < len(a):
            ch = a[j]
            if ch in _PY_SKIP:
                _no("a child Python started past the block (an option that skips sitecustomize or PYTHONPATH)")
            if ch in _PY_END:
                if j + 1 == len(a) and i + 1 >= len(args):
                    _no("a child Python option that cannot be read")
                return
            if ch in _PY_VALUE:
                value = a[j + 1:]
                if not value:
                    if i + 1 >= len(args):
                        _no("a child Python option that cannot be read")
                    i += 1
                    value = args[i]
                if ch == "X" and value.split("=", 1)[0].strip().lower() == "pycache_prefix":
                    _no("a child Python reading its bytecode from elsewhere")
                break
            if ch not in _PY_PLAIN:
                _no("a child Python option that cannot be read")
            j += 1
        i += 1


def _reaches_write(p):
    """p, or a folder on the way to it, resolves into the copy or its work folder (where the sandbox can write)."""
    q = _os.path.normpath(p)
    while True:
        if _under(_os.path.realpath(q), _WRITE, True):
            return True
        parent = _os.path.dirname(q)
        if parent == q:
            return False
        q = parent


def _python_env(e):
    """W2907 (F1): a child Python's environment keeps the block first on its PYTHONPATH (a sitecustomize ahead of it
    would be imported instead), the block's settings and this process's PYTHONNOUSERSITE (a user site's .pth runs
    before sitecustomize), and never moves where the interpreter finds itself."""
    raw = dict(e)
    e = {(_text(k).upper() if _WINDOWS else _text(k)): _text(v) for k, v in raw.items()}
    if len(e) != len(raw):
        #  review 2: a name given twice (str and bytes, or two cases on Windows) reaches the child twice, and the child
        #  reads the first while this check would read the last
        _no("a child Python with a setting given twice")
    if _BLOCK:
        parts = str(e.get("PYTHONPATH", "")).split(_os.pathsep)
        first, given = parts[0], (_SNAP.get("PYTHONPATH") or "").split(_os.pathsep)[0]
        #  review 1: the block spelled as the runner gave it or as its real path, never a relative path (read from the
        #  parent's folder here, from the child's own folder there) or a link the sandbox could point elsewhere later
        nc = lambda x: _os.path.normcase(_os.path.normpath(x))
        if not first or not _os.path.isabs(first) or nc(first) not in (nc(_BLOCK), nc(given or _BLOCK)) or \
                _os.path.normcase(_os.path.realpath(first)) != _os.path.normcase(_BLOCK):
            _no("a child Python without the block first on its PYTHONPATH")
        #  review 1: a later entry the sandbox can write is searched before the standard library, and Python imports
        #  from it before site runs the block (encodings; site itself under -X frozen_modules=off): refused, as are an
        #  empty or relative entry (the child's own folder)
        for x in parts[1:]:
            if not x or not _os.path.isabs(x) or _reaches_write(x):
                _no("a child Python with a folder the sandbox can write on its PYTHONPATH")
    for k in _SETTINGS:
        if e.get(k) != _SNAP[k]:
            _no("a child Python with the block's settings changed")
    if any(k.upper() in _PY_ENV_NEVER for k in e):
        _no("a child Python told to find itself or its site folders elsewhere")


def _where(prog_arg, env, cwd):
    """W2907: the paths the program would be started from - as named and as resolved - so a program inside the copy (an
    interpreter copied or linked there, with its own pyvenv.cfg or site folder) is seen whatever its name."""
    base = _path(cwd) if cwd is not None else _os.getcwd()
    if not base or base == "?":
        base = _os.getcwd()
    if _os.sep in prog_arg or (_os.altsep and _os.altsep in prog_arg):
        found = [_os.path.join(base, prog_arg)]
    else:
        #  review 2: a bare name is run from the child's folder by os.execv, os.posix_spawn and fork_exec (no search),
        #  and os.posix_spawnp searches this process's PATH, not the child's: every place it could be started from is
        #  checked, not only the first file on the child's PATH
        search = [env.get("PATH")] if isinstance(env, dict) and env.get("PATH") is not None else []
        search = _os.pathsep.join(search + [_os.environ.get("PATH", _os.defpath)])
        found = [_os.path.join(base, d or ".", prog_arg) if not _os.path.isabs(d or ".") else _os.path.join(d, prog_arg)
                 for d in str(search).split(_os.pathsep)]
        found.insert(0, _os.path.join(base, prog_arg))
        if _WINDOWS:
            found = [f + x for f in found for x in ("", ".exe")]
        found = [f for f in found if _os.path.isfile(f)]
    return [p for f in found for p in (_os.path.normpath(_os.path.abspath(f)), _os.path.realpath(f))]


def _check_child(executable, args, env, cwd=None):
    """env None: the child inherits this process's environment, so that is what is checked; env False: not known
    here (Windows' CreateProcess, after subprocess.Popen checked it)."""
    line = None
    if isinstance(args, (str, bytes)):
        line = _text(args)
        #  PR 476: on Windows subprocess hands the hook one command line (list2cmdline's): its arguments, every one
        #  checked; elsewhere a string is one program name (its options are still read from the split line below)
        args = _split_line(line) if _WINDOWS else [line]
    args = [_text(a) for a in list(args or [])]
    first = _text(executable) if executable else (args[0] if args else "")
    prog = _program(first)
    if prog in _SHELLS or not (prog in _PROGRAMS or prog.startswith("python")):
        _no("the program %s is not one a sandboxed command may start" % prog[:40])
    #  G10 review 1 - with the network none only a Python child (which carries this block and the same WS_SANDBOX_NET)
    #  may start: git is native code this hook does not reach, and its clone, fetch or ls-remote of a URL connects out
    if _NET_NONE and not prog.startswith("python"):
        _no("the program %s with the network none (only a Python child, blocked as this one is)" % prog[:40])
    #  W2907: a program started from inside the copy or its work folder (an interpreter copied there) is refused
    if first and any(_under(p, _WRITE) for p in _where(first, env, cwd)):
        _no("a program started from inside the copy")
    for a in [first] + args[1:]:
        for piece in [a] + a.split("=")[1:]:
            if piece and ("/" in piece or "\\" in piece or piece.startswith(".")):
                q = _path(piece)
                if not _read_ok(q):
                    _no("an argument names a folder a sandboxed command never reads")
                if _BLOCK and q and q != "?" and (_under(q, [_BLOCK]) or _under(_BLOCK, [q])):
                    _no("an argument names the block's own folder")
    if prog == "git":
        _check_git(args[1:], env if env is not False else None)
    if prog.startswith("python"):
        _python_options(_split_line(line)[1:] if line is not None else args[1:])
        if env is not False:
            _python_env(_os.environ if env is None else env)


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
    if event in ("os.putenv", "os.unsetenv"):
        #  W2907 (weak spot 1): the block's settings, PYTHONPATH and PYTHONNOUSERSITE are never changed from inside
        k = _os.fsdecode(args[0]) if args and isinstance(args[0], bytes) else str(args[0] if args else "")
        if (k.upper() if _WINDOWS else k) in _FROZEN:
            _no("a change to the block's own settings")
        #  review 2: os.putenv changes what an inheriting child gets without changing os.environ, which is what an
        #  inheriting child is checked against: a variable that moves where a child Python finds itself is never set
        if event == "os.putenv" and k.upper() in _PY_ENV_NEVER:
            _no("a child Python told to find itself or its site folders elsewhere")
    elif event == "open":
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
        _check_child(executable, a, env, cwd)
        if cwd is not None and not _read_ok(_path(cwd)):
            _no("a child started in a folder a sandboxed command never reads")
        _al = (_split_line(_text(a)) if _WINDOWS else [a]) if isinstance(a, (str, bytes)) else list(a or [])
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
        #  Anything else - a direct call - is checked here as before, with W2907's option test on the command line (its
        #  environment is not in this event: env False)
        if checked:
            #  the CreateProcess that follows a checked Popen in this thread is that Popen's own (nothing runs between
            #  them); Windows reports its program in forms that do not compare by name (seen on CI as "\x02")
            return
        try:
            _check_child(first, _split_line(line) if not app else [first], False)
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
    elif event == "_posixsubprocess.fork_exec":
        #  W2907: raised by the wrapper below (the C function raises no event of its own)
        argv, programs, cwd, env = (list(args) + [None] * 4)[:4]
        if env is not None:
            pairs = [_text(x).split("=", 1) for x in env if "=" in _text(x)]
            env = dict(pairs)
            if len(env) != len(pairs):
                #  review 2: a name given twice: the child's getenv reads the first, this dict the last
                _no("a child with a setting given twice")
        #  review 1: fork_exec tries every program on its list in turn (one it cannot run is passed over), so each
        #  that exists - or could be made, inside the copy - is checked, not only the first file: a non-executable
        #  "git" ahead of a Python started that Python unchecked
        progs = [_text(x) for x in (programs or [])]
        base = _path(cwd) if cwd is not None else None
        base = base if base and base != "?" else _os.getcwd()
        progs = [x for x in progs if _os.path.exists(_os.path.join(base, x)) or
                 _reaches_write(_os.path.join(base, x))] or [progs[0] if progs else ""]
        for prog_ in progs:
            _check_child(prog_, argv, env, cwd)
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
        if _NET_NONE:
            raise ConnectionRefusedError(_NET_MARK)
        sock, address = (list(args) + [None, None])[:2]
        fam = getattr(sock, "family", None)
        import socket as _s
        if fam in (_s.AF_INET, getattr(_s, "AF_INET6", -1)) and address is not None and not _loopback(address):
            raise ConnectionRefusedError(_MARK)
    elif event == "socket.__new__":
        #  G167 review 2 - a socket that is listened on without being bound raises no other event: the system chooses a port
        #  on every address, and the outside could then call in. With the network none, only a local (AF_UNIX) socket is made
        #  (asyncio's own pair); -1 is the raw module's "not said", which means an internet socket, so it is refused too.
        if _NET_NONE and args[1] != 1:
            raise ConnectionRefusedError(_NET_MARK)
    elif event in ("socket.bind", "socket.getnameinfo"):
        if _NET_NONE:
            raise ConnectionRefusedError(_NET_MARK)
    elif event in ("socket.getaddrinfo", "socket.gethostbyname", "socket.gethostbyname_ex", "socket.gethostbyaddr"):
        if _NET_NONE:
            raise ConnectionRefusedError(_NET_MARK)
        host = args[0] if args else None
        host = host.decode("ascii", "replace") if isinstance(host, bytes) else host
        if host is not None and not _loopback((host or "",)):
            raise ConnectionRefusedError(_MARK)


def _wrap_fork_exec():
    """W2907: _posixsubprocess.fork_exec starts a program with no audit event (subprocess.Popen raises its own first,
    but Popen._execute_child or fork_exec itself can be called past it). Every reference this process holds to it is
    wrapped so the same checks run; a fresh copy of the module is refused, whether it is built into the interpreter
    (_imp.create_builtin) or a shared library beside it (_imp.create_dynamic). Best effort: native code or
    introspection reaching the original is not stopped by it. Review of PR 478: the two create functions are guarded
    on every system (Windows has no _posixsubprocess, and a library the sandbox wrote is native code there too)."""
    import _imp
    try:
        import _posixsubprocess as _px
    except ImportError:
        _px = None
    real = getattr(_px, "fork_exec", None)
    _fresh = ("_posixsubprocess", "_imp")

    def fork_exec(*a, **k):
        _sys.audit("_posixsubprocess.fork_exec", a[0] if a else None, a[1] if len(a) > 1 else None,
                   a[4] if len(a) > 4 else None, a[5] if len(a) > 5 else None)
        return real(*a, **k)

    class _Spec(object):
        __slots__ = ("name", "origin")

    def _checked(spec, dynamic):
        #  PR 478 (Linux CI): the runner's Python (python.org's build) ships _posixsubprocess as a shared library in
        #  lib-dynload, not built in, so importlib.util.module_from_spec made its fresh copy through create_dynamic,
        #  which nothing wrapped: its fork_exec was the original and started a -I Python unchecked. The name and the
        #  file are read once, as plain text, and only those are handed on - a spec whose name changes between this
        #  check and the C function's own read (or a str subclass) cannot pass one name and load another; the name's
        #  last part is the one a shared library's init function is found by
        name, origin = getattr(spec, "name", None), getattr(spec, "origin", None)
        name = str.__str__(name) if isinstance(name, str) else name
        origin = str.__str__(origin) if isinstance(origin, str) else origin
        #  review of PR 478: the C side cuts the name and the file at a NUL (the init function is looked up as
        #  "PyInit_%s" of the name's C string), so "_posixsubprocess\0x" passed the check and loaded _posixsubprocess:
        #  a NUL in either is refused
        if not isinstance(name, str) or "\0" in name or (isinstance(origin, str) and "\0" in origin) or \
                name.rpartition(".")[2] in _fresh or name in _fresh:
            _no("a fresh copy of the module that starts processes")
        #  review of PR 478: a shared library the sandbox can write (one copied from the interpreter's own and its
        #  init function renamed, or one made there) is native code, as ctypes is: refused
        if dynamic and (not isinstance(origin, str) or _reaches_write(_os.path.abspath(origin))):
            _no("native code from a library the sandbox can write")
        clean = _Spec()
        clean.name, clean.origin = name, origin
        return clean

    def _guard(real_create, dynamic):
        def create(spec, *a, **k):
            return real_create(_checked(spec, dynamic), *a, **k)
        return create
    _imp.create_builtin = _guard(_imp.create_builtin, False)
    if getattr(_imp, "create_dynamic", None) is not None:
        _imp.create_dynamic = _guard(_imp.create_dynamic, True)
    if _px is None:
        return
    _px.fork_exec = fork_exec
    _sp = _sys.modules.get("subprocess")
    if _sp is not None and getattr(_sp, "_fork_exec", None) is real:
        _sp._fork_exec = fork_exec


_wrap_fork_exec()
_sys.addaudithook(_hook)
