"""G149 (FU-3006, P5.1): THE WHOLE TEST RUN, EVERY CHILD INCLUDED, IN A NETWORK THAT HOLDS THIS MACHINE'S LOOPBACK ONLY.

conftest.py checks the test process's own sockets, and _child_socket_guard those of a Python child that reads
PYTHONPATH. What neither could see was a child that is not Python (curl, node, a compiled program), a Python child
started with -I, -E or -S or with an environment of its own, and a socket opened below the socket module.

ON LINUX seal() moves the pytest process, before it starts anything, into a new network namespace whose one interface
is `lo`, brought up. A process started from there is in it too, whatever it is written in and however it is started, and
cannot leave it: there is no route to another machine, and a proxy that listens on the machine's own loopback is not
there either. Servers and clients inside the run reach each other on 127.0.0.1 and ::1 as before. xdist's workers are
children of the controller, which loads conftest first. As root the namespace is made alone; as an ordinary user it is
made inside a user namespace that maps only that user to itself, and the powers that gives over their own files are
given up again, so a test of a file nobody may read still meets one. The whole of it is tried in a throwaway fork first:
where the machine does not allow it nothing is changed, and state() says why.

ELSEWHERE (Windows, macOS, a Linux machine that refuses the namespace) nothing in a process can hold its children's
sockets: a firewall rule could, and it is the machine's, not the suite's. There conftest refuses to start a program whose
business is the network (NET_PROGRAMS) toward an address that is not this machine's. OPEN lists what stays outside, and
test_g149_safety.py holds this list, the refusal and, on Linux, that the run is sealed."""
import ctypes
import os
import re
import struct
import sys

NEWUSER, NEWNET = 0x10000000, 0x40000000
_STATE = {"sealed": False, "how": "not tried"}
NET_PROGRAMS = ("curl", "wget", "nc", "ncat", "netcat", "telnet", "ssh", "scp", "sftp", "ftp", "rsync")
OPEN = ("off Linux, or where the machine refuses the namespace: a program that is not Python and is not one of "
        "NET_PROGRAMS (node, a compiled program, a script of another shell)",
        "there too: a Python child started with -I, -E or -S, or with an environment that drops PYTHONPATH",
        "there too: a socket a Python child opens below the socket module",
        "a sealed run's child that tries and swallows the error reaches nothing, but the attempt is not counted against "
        "its test (the record is the Python guard's)",
        "a sealed run's child that is root and enters the network of another process of the machine on purpose (nsenter), or "
        "that asks a service through a unix socket file, which no network namespace holds")


def only_loopback():
    """Whether this thread's network holds no interface but lo."""
    try:
        with open("/proc/thread-self/net/dev", encoding="ascii") as f:
            names = [ln.split(":")[0].strip() for ln in f.read().splitlines()[2:] if ":" in ln]
    except OSError:
        return False
    return names == ["lo"]


def _lo_up():
    import fcntl
    import socket
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        got = fcntl.ioctl(s, 0x8913, struct.pack("16sH22x", b"lo", 0))
        flags = struct.unpack("16sH22x", got)[1]
        fcntl.ioctl(s, 0x8914, struct.pack("16sH22x", b"lo", flags | 1))


def _enter():
    libc = ctypes.CDLL(None, use_errno=True)
    if os.geteuid() == 0 and libc.unshare(NEWNET) == 0:
        _lo_up()
        return "a network namespace"
    uid, gid = os.geteuid(), os.getegid()
    if libc.unshare(NEWUSER | NEWNET) != 0:
        raise OSError(ctypes.get_errno(), "the machine does not allow a user and network namespace")
    for name, text in (("setgroups", "deny"), ("uid_map", f"{uid} {uid} 1"), ("gid_map", f"{gid} {gid} 1")):
        with open(f"/proc/self/{name}", "w", encoding="ascii") as f:
            f.write(text)
    _lo_up()
    if uid != 0:                  # the namespace's own powers over this user's files, given up
        head = (ctypes.c_uint32 * 2)(0x20080522, 0)
        if libc.capset(head, (ctypes.c_uint32 * 6)()) != 0:
            raise OSError(ctypes.get_errno(), "the namespace's powers could not be given up")
    return "a user and network namespace"


def _trial():
    """The whole of it in a throwaway child, a loopback connection included: None, or why not."""
    pid = os.fork()
    if pid == 0:
        code = 1
        try:
            import socket
            import socketserver
            _enter()
            with socketserver.TCPServer(("127.0.0.1", 0), socketserver.BaseRequestHandler) as srv, \
                    socket.create_connection(srv.server_address, timeout=5):
                code = 0 if only_loopback() else 2
        except BaseException:                      # noqa: BLE001 - the child only answers whether it worked
            code = 1
        finally:
            os._exit(code)
    got = os.waitstatus_to_exitcode(os.waitpid(pid, 0)[1])
    return None if got == 0 else f"this machine does not allow it (the trial ended {got})"


def seal():
    """Move this process, and so every child it starts, onto the loopback alone; state() says whether it did."""
    if not sys.platform.startswith("linux"):
        _STATE.update(sealed=False, how=f"no network namespace on {sys.platform}")
        return state()
    if only_loopback():
        _STATE.update(sealed=True, how="the run was started in a network of the loopback alone")
        return state()
    try:
        why = _trial()
        if why is None:
            _STATE.update(sealed=True, how=_enter())
        else:
            _STATE.update(sealed=False, how=why)
    except OSError as e:
        _STATE.update(sealed=False, how=f"this machine does not allow it ({type(e).__name__})")
    return state()


def state():
    return dict(_STATE)


def line():
    """The one line a run prints at its end (conftest's terminal summary, -q included), so its log alone says whether it was
    sealed, how, and as whom (root or an ordinary user, never a name)."""
    st = state()
    who = "" if not hasattr(os, "geteuid") else " as root" if os.geteuid() == 0 else " as an ordinary user"
    return f"network seal (FU-3006): {'SEALED' if st['sealed'] else 'NOT SEALED'}{who}, {sys.platform}: {st['how']}"


def net_program_refusal(args, is_this_machine):
    """Why a program whose business is the network may not be started with these arguments where the run is not sealed,
    or None. `is_this_machine(host)` answers for one host; a script or a program of another name is not read."""
    words = [args] if isinstance(args, (str, bytes)) else list(args or [])
    words = [os.fsdecode(w) if isinstance(w, (bytes, os.PathLike)) else str(w) for w in words]
    if len(words) == 1:
        words = words[0].split()
    if not words:
        return None
    name = re.split(r"[\\/]", words[0])[-1].lower()
    name = name[:-4] if name.endswith(".exe") else name
    if name not in NET_PROGRAMS:
        return None
    hosts = [m.group(1) for w in words[1:] for m in
             [re.search(r"^[a-z][a-z0-9+.-]*://(?:[^/@\s]*@)?(\[[0-9a-fA-F:.]+\]|[^/:\s?#]+)", w)] if m]
    if not hosts:                 # a bare host or an address, however the program takes it: any word that could be one
        hosts = [w.split("@")[-1].split(":")[0] for w in words[1:] if not w.startswith("-") and "." in w
                 and re.fullmatch(r"(?:[^@\s/]+@)?[A-Za-z0-9.-]+(?::\S*)?", w)]
    bad = [h for h in hosts if not is_this_machine(h)]
    return f"{name} toward {bad[0]!r}" if bad else None
