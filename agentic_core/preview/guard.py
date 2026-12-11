"""W3400 (G01; P6.21) - THE PREVIEW'S GUARD: when preview refuses to start, and the outbound block while it runs.

REFUSALS (refusals(): every one is said, none is fixed). Preview reads the Owner's switches and never changes one: it
refuses to start, saying why, while any of these holds, in this process's environment or in the repository's .env:
  * sign-in is configured for outside users: AUTH_ENABLED on, or an outside sign-in provider named (OIDC_, OAUTH_ or
    SAML_ settings);
  * self-serve sign-up is on (SELF_SERVE_SIGNUP or SELF_SERVE_SIGNUP_ENABLED);
  * real money is on (REAL_MONEY_ENABLED, in code or as a setting, or STRIPE_LIVE_ENABLED);
  * an outside AI provider is allowed (the external-provider switch);
  * the install is not the Owner's own local one: ENVIRONMENT names anything but a development word
    (holds.NOT_PRODUCTION; unset is the Owner's laptop), a CI or hosting marker is set, the machine role is the release
    machine's (or its data root is), the release machine's page origins are set, this runs in a container, or the
    address to serve on is not the loopback; and (review 1) this terminal is a remote login (SSH), a container manager
    or a cloud workspace says so, or the machine names itself a cloud server (its firmware's maker, Linux only); and
    (review 2) a Windows Remote Desktop session, or a cloud maker in Windows' copy of the firmware's names.
    Unsure is refused: the release machine's own host, reached over SSH with no ENVIRONMENT, is refused.
The launcher also refuses a preview store that is, holds or sits inside the Owner's real data (store_refusal), so
nothing written in preview reaches real users' data.

THE OUTBOUND BLOCK (install_outbound_block). An audit hook (sys.addaudithook: it cannot be removed from inside the
process) that, while preview is on, refuses before it happens every connection, datagram and name lookup that is not
this machine's (the loopback, and local sockets), every listening address but the loopback (review 1), and every
program a process would start (a child process could call
out where the hook does not reach). Each attempt is recorded in TRIED. On Windows, asyncio's connect, which raises no
audit event, is wrapped too. Review 2: a loopback NAME ("localhost") counts only when the hosts file points it at the
loopback; Windows' asyncio sendto and POSIX's fork_exec (multiprocessing's spawn) are wrapped; ctypes lookups of the C
functions that connect, look up or start a program (C_SYMBOLS) are refused; extension modules that do so in C
(NATIVE_NET: grpc, uvloop and the like) are not loaded in preview, and preview refuses to start if one already is.
While preview is off the hook answers nothing and stops nothing.
"""
from __future__ import annotations

import ast
import ipaddress
import os
import pathlib
import re
import sys
from typing import Any, Dict, List, Mapping, Optional

from agentic_core import preview as _pv

ROOT = pathlib.Path(__file__).resolve().parents[2]
ON_WORDS = ("1", "true", "yes", "on")
AI_EXTERNAL = "AI_ALLOW_" + "EXTERNAL"                  # the external-provider switch, read here and never set
SIGN_IN = "AUTH_ENABLED"
SIGN_UP = ("SELF_SERVE_SIGNUP", "SELF_SERVE_SIGNUP_ENABLED")
MONEY = ("REAL_MONEY_ENABLED", "STRIPE_LIVE_ENABLED")
OUTSIDE_SIGN_IN = ("OIDC_", "OAUTH_", "SAML_")
NOT_PRODUCTION = ("development", "dev", "local", "test", "testing")       # holds.NOT_PRODUCTION, read the same way
DEPLOYMENT_MARKERS = ("CI", "GITHUB_ACTIONS", "BUILDKITE", "GITLAB_CI", "RENDER", "RENDER_SERVICE_ID", "K_SERVICE",
                      "KUBERNETES_SERVICE_HOST", "FLY_APP_NAME", "DYNO", "RAILWAY_ENVIRONMENT",
                      #  review 1: a container manager's own mark, and the cloud workspaces (a server, port-forwarded)
                      "container", "CODESPACES", "GITPOD_WORKSPACE_ID", "CLOUD_SHELL", "AWS_EXECUTION_ENV",
                      "ECS_CONTAINER_METADATA_URI", "WEBSITE_SITE_NAME")
#  review 1 - a remote login: whoever typed the word is at another machine, and this one may be a server (the release
#  machine's own host runs the platform in a container, so it has no ENVIRONMENT and no container mark of its own)
REMOTE_LOGIN = ("SSH_CONNECTION", "SSH_CLIENT", "SSH_TTY")
#  review 2 - Windows' own name for a Remote Desktop session ("Console" at the machine's own keyboard): a Windows server
#  in a cloud is reached this way, with no SSH variable
REMOTE_DESKTOP = ("SESSIONNAME", "RDP-")
#  review 2 - Windows' copy of the firmware's names (the registry, read with no program started)
WIN_BIOS_KEY, WIN_BIOS_VALUES = r"HARDWARE\DESCRIPTION\System\BIOS", ("SystemManufacturer", "SystemProductName",
                                                                       "BIOSVendor")
#  review 1 - the firmware's own name for the machine (Linux): a cloud server's maker is never the Owner's laptop's
CLOUD_DMI = (pathlib.Path("/sys/class/dmi/id/sys_vendor"), pathlib.Path("/sys/class/dmi/id/product_name"),
             pathlib.Path("/sys/class/dmi/id/bios_vendor"))
CLOUD_MAKERS = ("google", "amazon ec2", "digitalocean", "openstack", "hetzner", "linode", "vultr", "scaleway",
                "alibaba cloud", "oraclecloud", "oracle cloud", "upcloud", "exoscale")
ROLE_SETTING, RELEASE_ROLE, RELEASE_DATA_ROOT = "WS_MACHINE_ROLE", "release", "/app/data"   # sandbox/runner.py's
PAGE_ORIGINS = "WORKSTATION_PAGE_ORIGINS"              # the release machine's startup script names them
CONTAINER_MARK = pathlib.Path("/.dockerenv")
PODMAN_MARK = pathlib.Path("/run/.containerenv")                                       # review 1: podman's own mark
MONEY_SOURCE = ROOT / "agentic_core" / "economy" / "owner_payments.py"
#  the Owner's real stores, by the settings that name them (scripts/demo_backend.py's OWNER_STORES)
OWNER_STORES = ("DATA_DIR", "WORKSTATION_DATA_DIR", "PROJECTS_DIR", "PROPOSALS_DIR", "SYNTHESIS_OUTPUT_DIR",
                "LISTINGS_DIR", "LEGAL_BUNDLE_DIR", "LEGAL_MATTER_FOLDER", "ACH_MESSAGES_DIR", "ACH_REGISTRY_DIR",
                "ACH_HANDOFFS_DIR")
PRIVATE_HOME = ".workstation"
BLOCKED = "W3400 preview: nothing leaves this machine in preview ({what} refused)"
PROXY_SETTINGS = ("HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "http_proxy", "https_proxy", "all_proxy")
TRIED: List[str] = []
_INSTALLED = {"hook": False}
_PROXY_PORTS: set = set()                  # a proxy on this machine's loopback would carry a request out: refused too


class Refused(RuntimeError):
    """Preview will not start; the reasons are in .reasons and nothing was started or changed."""

    def __init__(self, reasons: List[str]):
        super().__init__("; ".join(reasons))
        self.reasons = list(reasons)


def _plain_value(v: str) -> str:
    """Review 2 - one value as python-dotenv reads it: a quoted value is what is inside the quotes; an unquoted one ends
    at a comment (a '#' after whitespace), so `AUTH_ENABLED=true   # require sign-in` is on, as the platform reads it."""
    v = v.strip()
    if v[:1] in ("'", '"'):
        end = v.find(v[0], 1)
        return v[1:end] if end > 0 else v[1:]
    return re.split(r"\s+#", v, maxsplit=1)[0].strip()


def dotenv_values() -> Dict[str, str]:
    """The repository's .env as the platform would read it (values never printed); {} when there is none. Review 2:
    read by python-dotenv itself (the platform's own reader), so a value followed by a comment is read as the platform
    reads it; the plain reader below only when python-dotenv is not installed."""
    p = ROOT / ".env"
    if not p.is_file():
        return {}
    try:
        from dotenv import dotenv_values as _read
        return {str(k): ("" if v is None else str(v)) for k, v in _read(p, encoding="utf-8").items()}
    except ImportError:
        pass
    out: Dict[str, str] = {}
    for line in p.read_text(encoding="utf-8", errors="replace").splitlines():
        if "=" in line and not line.lstrip().startswith("#"):
            k, v = line.split("=", 1)
            out[k.strip().removeprefix("export ").strip()] = _plain_value(v)
    return out


def _on(values: Mapping[str, Any], key: str) -> bool:
    return str(values.get(key) or "").strip().lower() in ON_WORDS


def real_money_in_code() -> bool:
    """REAL_MONEY_ENABLED as the code says it: the loaded module's value when it is loaded, else read from its source
    (so the launcher reads it before any store is opened). A source that cannot be read counts as on (fail closed)."""
    mod = sys.modules.get("agentic_core.economy.owner_payments")
    if mod is not None:
        return getattr(mod, "REAL_MONEY_ENABLED", True) is not False
    try:
        tree = ast.parse(MONEY_SOURCE.read_text(encoding="utf-8"))
    except (OSError, SyntaxError, ValueError):
        return True
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "REAL_MONEY_ENABLED"
                                                for t in node.targets):
            return not (isinstance(node.value, ast.Constant) and node.value.value is False)
    return True


def loopback(host: Any) -> bool:
    """Whether a host is this machine: localhost or a loopback address (127.x.x.x, ::1). A name that only starts with
    "127." is another machine's."""
    if isinstance(host, bytes):
        host = host.decode("ascii", "replace")
    h = str(host or "").strip().lower().strip("[]")
    if h == "localhost":
        return True
    try:
        a = ipaddress.ip_address(h.split("%", 1)[0])
    except ValueError:
        return False
    #  review 2: ::ffff:127.0.0.1 (a dual-stack socket's name for the loopback) is the loopback; ::ffff:<other> is not
    mapped = getattr(a, "ipv4_mapped", None)
    return a.is_loopback or (mapped is not None and mapped.is_loopback)


def _windows_firmware() -> List[str]:
    """Review 2 - the firmware's names as Windows keeps them (WIN_BIOS_KEY); [] elsewhere or unreadable."""
    if sys.platform != "win32":
        return []
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, WIN_BIOS_KEY) as k:
            out = []
            for name in WIN_BIOS_VALUES:
                try:
                    out.append(str(winreg.QueryValueEx(k, name)[0]))
                except OSError:
                    continue
            return out
    except (ImportError, OSError):
        return []


def cloud_maker() -> str:
    """The cloud maker the firmware names (CLOUD_DMI on Linux; review 2: the registry's copy on Windows), or ''.
    Unreadable or absent (macOS) is ''. A laptop's own maker (Dell, Lenovo, HP, Microsoft's Surface, Apple) is none."""
    said_all = []
    for p in CLOUD_DMI:
        try:
            said_all.append(p.read_text(encoding="utf-8", errors="replace"))
        except OSError:
            continue
    for said in said_all + _windows_firmware():
        said = said.strip().lower()
        for m in CLOUD_MAKERS:
            if m in said:
                return m
    return ""


def refusals(env: Optional[Mapping[str, Any]] = None, dotenv: Optional[Mapping[str, Any]] = None,
             host: str = "127.0.0.1") -> List[str]:
    """Every reason preview may not start here, in a fixed order; [] when it may. Reads only; changes nothing."""
    env = os.environ if env is None else env
    dotenv = dotenv_values() if dotenv is None else dotenv
    out: List[str] = []
    places = (("this process's environment", env), ("the repository's .env", dotenv))
    for where, values in places:
        if _on(values, SIGN_IN):
            out.append(f"sign-in is on ({SIGN_IN} in {where}): preview runs only with sign-in off, for the Owner alone")
        named = sorted(k for k in values if str(values.get(k) or "").strip()
                       and any(str(k).upper().startswith(p) for p in OUTSIDE_SIGN_IN))
        if named:
            out.append(f"an outside sign-in provider is configured ({len(named)} setting(s) in {where}): preview "
                       f"runs only with no outside users")
        for key in SIGN_UP:
            if _on(values, key):
                out.append(f"self-serve sign-up is on ({key} in {where}): preview runs only with sign-up off")
        for key in MONEY:
            if _on(values, key):
                out.append(f"real money is on ({key} in {where}): preview runs only with real money off")
        if _on(values, AI_EXTERNAL):
            out.append(f"an outside AI provider is allowed (the external-provider switch in {where}): preview runs "
                       f"only with outside AI off")
    if real_money_in_code():
        out.append("real money is on in code (REAL_MONEY_ENABLED in agentic_core/economy/owner_payments.py): preview "
                   "runs only with real money off")
    for where, values in places:
        raw = values.get("ENVIRONMENT")
        if raw is not None and str(raw).strip().lower() not in NOT_PRODUCTION:
            out.append(f"ENVIRONMENT in {where} does not name a development machine: preview runs only on the "
                       f"Owner's own laptop")
    for key in DEPLOYMENT_MARKERS:
        if str(env.get(key) or "").strip():
            out.append(f"{key} is set: this is a build or hosting machine, not the Owner's own laptop")
    for key in REMOTE_LOGIN:
        if str(env.get(key) or "").strip():
            out.append(f"this is a remote login ({key} is set): preview starts only at the Owner's own laptop's "
                       f"keyboard, never over SSH")
            break
    var, prefix = REMOTE_DESKTOP
    if str(env.get(var) or "").strip().upper().startswith(prefix):
        out.append("this is a Remote Desktop session (SESSIONNAME): preview starts only at the Owner's own laptop's "
                   "keyboard, never over a remote login")
    maker = cloud_maker()
    if maker:
        out.append(f"this machine names itself a cloud server ({maker}): preview runs only on the Owner's own laptop")
    for where, values in places:
        if str(values.get(ROLE_SETTING) or "").strip().lower() == RELEASE_ROLE:
            out.append(f"this is the release machine ({ROLE_SETTING} in {where}): preview runs only on the Owner's "
                       f"own laptop")
        if str(values.get(PAGE_ORIGINS) or "").strip():
            out.append(f"the release machine's page origins are set ({PAGE_ORIGINS} in {where}): preview runs only "
                       f"on the Owner's own laptop")
        for key in ("DATA_DIR", "WORKSTATION_DATA_DIR"):
            if str(values.get(key) or "").replace("\\", "/").rstrip("/") == RELEASE_DATA_ROOT:
                out.append(f"the data root is the release machine's ({key} in {where}): preview runs only on the "
                           f"Owner's own laptop")
    try:
        in_container = CONTAINER_MARK.exists() or PODMAN_MARK.exists()
    except OSError:
        in_container = True
    if in_container:
        out.append("this runs in a container (a deployment image), not on the Owner's own laptop")
    if not loopback(host):
        out.append("the address to serve on is not this machine's loopback: preview is served on 127.0.0.1 only")
    return out


def _real(p: Any) -> pathlib.Path:
    return pathlib.Path(os.path.realpath(os.path.expanduser(str(p))))


def _overlaps(a: pathlib.Path, b: pathlib.Path) -> bool:
    return a == b or a in b.parents or b in a.parents


def store_refusal(store: Any, env: Optional[Mapping[str, Any]] = None,
                  dotenv: Optional[Mapping[str, Any]] = None) -> str:
    """Why this folder may not be the preview store, or ''. It must be a folder of its own: not the home folder or a
    drive's root, not in the repository, and not, holding or inside any real store this machine names."""
    env = os.environ if env is None else env
    dotenv = dotenv_values() if dotenv is None else dotenv
    s = _real(store)
    home = _real(pathlib.Path.home())
    if s == home or s in home.parents or s == pathlib.Path(s.anchor):
        return "the preview store is the home folder, holds it, or is a drive's root; name a folder of its own"
    owner = [("the repository's data folder", ROOT / "data"),
             ("the Owner's private folder in the home folder", pathlib.Path.home() / PRIVATE_HOME)]
    for where, values in (("this process's environment", env), ("the repository's .env", dotenv)):
        for key in OWNER_STORES:
            v = str(values.get(key) or "").strip()
            if v:
                owner.append((f"{key} in {where}", pathlib.Path(v)))
    for what, path in owner:
        for p in ((path,) if path.is_absolute() or str(path).startswith("~") else (path, ROOT / path)):
            if _overlaps(s, _real(p)):
                return f"the preview store is, holds or sits inside a real store ({what})"
    if _overlaps(s, _real(ROOT)):
        return "the preview store is inside the repository (or holds it); it must be a folder outside it"
    return ""


# ── the outbound block ────────────────────────────────────────────────────────────────────────────────────────────────
_ADDRESS_EVENTS = ("socket.connect", "socket.sendto", "socket.sendmsg")
_BIND_EVENTS = ("socket.bind",)            # review 1: a listener on any address but the loopback would serve the LAN
_NAME_EVENTS = ("socket.getaddrinfo", "socket.gethostbyname", "socket.gethostbyname_ex", "socket.gethostbyaddr",
                "socket.getnameinfo")
_PROGRAM_EVENTS = ("subprocess.Popen", "os.system", "os.exec", "os.spawn", "os.posix_spawn", "os.startfile",
                   "pty.spawn", "_winapi.CreateProcess",         # review 1: Windows' own, callable past Popen's event
                   "_posixsubprocess.fork_exec")    # review 2: multiprocessing's spawn and forkserver (macOS's default)
#  review 2 - a C function looked up through ctypes runs below every audit event: the ones that start a program, open a
#  connection or look a name up are refused by name (libc and Windows' own), so a library cannot go round the block
_C_SYMBOL_EVENTS = ("ctypes.dlsym", "ctypes.dlsym/handle")
C_SYMBOLS = frozenset((
    "system", "popen", "execv", "execve", "execvp", "execvpe", "execl", "execle", "execlp", "fexecve", "fork", "vfork",
    "clone", "posix_spawn", "posix_spawnp", "connect", "sendto", "sendmsg", "sendmmsg", "getaddrinfo",
    "gethostbyname", "gethostbyname2", "gethostbyname_r", "gethostbyname2_r", "gethostbyaddr", "getnameinfo",
    "res_query", "res_search", "res_nquery", "res_nsearch", "res_send", "curl_easy_perform", "curl_multi_perform",
    "CreateProcessA", "CreateProcessW", "CreateProcessAsUserA", "CreateProcessAsUserW", "CreateProcessWithLogonW",
    "CreateProcessWithTokenW", "ShellExecuteA", "ShellExecuteW", "ShellExecuteExA", "ShellExecuteExW", "WinExec",
    "WSAConnect", "WSAConnectByNameA", "WSAConnectByNameW", "WSASendTo", "GetAddrInfoW", "GetAddrInfoExA",
    "GetAddrInfoExW", "DnsQuery_A", "DnsQuery_W", "DnsQueryEx", "InternetOpenA", "InternetOpenW", "InternetOpenUrlA",
    "InternetOpenUrlW", "InternetConnectA", "InternetConnectW", "WinHttpOpen", "WinHttpConnect",
    "URLDownloadToFileA", "URLDownloadToFileW"))
#  review 2 - extension modules that open sockets, look names up or start programs in C, where no audit event is raised
#  (grpc is installed beside the platform): in preview they are not imported (ImportError, as if absent)
NATIVE_NET = frozenset(("grpc", "uvloop", "pycares", "aiodns", "pycurl", "curl_cffi", "zmq", "psycopg2", "psycopg_c",
                        "MySQLdb", "pyodbc", "pymssql", "ldap", "gevent", "_xxsubinterpreters", "_interpreters"))


def _resolves_to_loopback(host: Any) -> bool:
    """Review 2 - a loopback NAME ("localhost") given to connect, sendto or bind is looked up below Python (in the
    hosts file, which can point it anywhere): it counts as the loopback only when every address it names is one."""
    if not loopback(host):
        return False
    h = host.decode("ascii", "replace") if isinstance(host, bytes) else str(host)
    try:
        ipaddress.ip_address(h.strip().strip("[]").split("%", 1)[0])
        return True                                       # an address, not a name: nothing is looked up
    except ValueError:
        pass
    import socket as _s
    try:
        got = _s.getaddrinfo(h, None)
    except OSError:
        return False
    return bool(got) and all(loopback(a[4][0]) for a in got)


def outbound_refusal(event: str, args: tuple) -> str:
    """What an audit event would send off this machine, or '' (a local socket, the loopback, no address)."""
    if event == "import":
        name = str(args[0] if args else "")
        return f"loading {name}, which connects below Python" if name.split(".", 1)[0] in NATIVE_NET else ""
    if event in _C_SYMBOL_EVENTS:
        name = args[1] if len(args) > 1 else None
        return f"the C function {name}" if isinstance(name, str) and name in C_SYMBOLS else ""
    if event in _BIND_EVENTS:
        sock = args[0] if args else None
        address = args[1] if len(args) > 1 else None
        import socket as _s
        if address is None or getattr(sock, "family", None) not in (_s.AF_INET, _s.AF_INET6):
            return ""                       # a local socket (AF_UNIX) or the kernel's own (netlink): no listener
        host = address[0] if isinstance(address, tuple) and address else address
        return "" if _resolves_to_loopback(host) else f"listening on {str(host)[:80] or 'every address'}"
    if event in _ADDRESS_EVENTS:
        sock = args[0] if args else None
        address = args[1] if len(args) > 1 else None
        if address is None:
            return ""
        import socket as _s
        if getattr(_s, "AF_UNIX", None) is not None and getattr(sock, "family", None) == _s.AF_UNIX:
            return ""
        host = address[0] if isinstance(address, tuple) and address else address
        if not _resolves_to_loopback(host):
            return f"a connection to {str(host)[:80]}"
        port = address[1] if isinstance(address, tuple) and len(address) > 1 else None
        return f"a connection through the proxy on port {port}" if port in _PROXY_PORTS else ""
    if event in _NAME_EVENTS:
        host = args[0] if args else None
        if host is None:
            return ""
        if event == "socket.getnameinfo" and isinstance(host, tuple):
            host = host[0] if host else None
        return "" if loopback(host) else f"a name lookup of {str(host)[:80]}"
    if event in _PROGRAM_EVENTS:
        return "starting a program"
    return ""


def _hook(event: str, args: tuple) -> None:
    if not _pv.active():
        return
    what = outbound_refusal(event, args)
    if what:
        TRIED.append(what)
        if event == "import":                 # review 2: as if not installed, so a library's own fallback is taken
            raise ImportError(BLOCKED.format(what=what), name=str(args[0]))
        raise PermissionError(BLOCKED.format(what=what))


def install_outbound_block() -> None:
    """The hook, once per process (it stays; it refuses only while preview is on)."""
    if _INSTALLED["hook"]:
        return
    sys.addaudithook(_hook)
    if sys.platform == "win32":                     # asyncio's connect and sendto there raise no audit event
        try:
            import asyncio.windows_events as we
            plain, plain_sendto = we.IocpProactor.connect, we.IocpProactor.sendto

            def iocp_connect(self, conn, address):
                _hook("socket.connect", (conn, address))
                return plain(self, conn, address)

            def iocp_sendto(self, conn, buf, flags=0, addr=None):      # review 2: a datagram to an address
                if addr is not None:
                    _hook("socket.sendto", (conn, addr))
                return plain_sendto(self, conn, buf, flags, addr)
            we.IocpProactor.connect = iocp_connect
            we.IocpProactor.sendto = iocp_sendto
        except Exception:                                    # noqa: BLE001 - no proactor: nothing to wrap
            pass
    else:
        #  review 2: multiprocessing starts its spawn and forkserver children through this, with no audit event
        try:
            import _posixsubprocess as ps
            plain_fork_exec = ps.fork_exec

            def fork_exec(*a, **k):
                _hook("_posixsubprocess.fork_exec", ())
                return plain_fork_exec(*a, **k)
            ps.fork_exec = fork_exec
        except Exception:                                    # noqa: BLE001 - none here: nothing to wrap
            pass
    _INSTALLED["hook"] = True


def loop_refusal() -> str:
    """Review 1 - why the running event loop cannot be watched by the outbound block, or ''. uvloop (which uvicorn
    picks by itself when it is installed) connects, looks names up and starts programs in libuv, below Python, and
    raises no audit event, so under it the block would refuse nothing an async handler does. Python's own loop only."""
    import asyncio
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        return ""
    mod = type(loop).__module__ or ""
    return "" if mod.split(".", 1)[0] == "asyncio" else f"the event loop is {mod}'s, which the outbound block cannot see"


def proxy_ports(env: Mapping[str, Any]) -> set:
    """The ports of every proxy setting that names this machine (a loopback proxy forwards a request off it)."""
    from urllib.parse import urlsplit
    out = set()
    for k in PROXY_SETTINGS:
        v = str(env.get(k) or "").strip()
        if not v:
            continue
        try:
            u = urlsplit(v if "//" in v else "//" + v)
            if loopback(u.hostname) and u.port:
                out.add(u.port)
        except ValueError:
            continue
    return out


# ── on and off ────────────────────────────────────────────────────────────────────────────────────────────────────────
def system_proxy_ports() -> set:
    """Review 1 - the ports of the proxies Python's own clients would use with no setting in the environment: urllib's
    getproxies() reads the environment and then the system's settings (macOS's network settings, Windows' registry),
    which httpx and requests both follow. A loopback one carries a request out as surely as a setting does."""
    try:
        import urllib.request
        got = urllib.request.getproxies()
        return set().union(*(proxy_ports({"all_proxy": v}) for v in got.values() if isinstance(v, str)))
    except Exception:                                    # noqa: BLE001 - none read: the environment's are still kept
        return set()


def activate(view: str = _pv.DEFAULT_VIEW, host: str = "127.0.0.1", env: Optional[Mapping[str, Any]] = None,
             dotenv: Optional[Mapping[str, Any]] = None, proxies: Optional[Mapping[str, Any]] = None) -> Dict[str, Any]:
    """Preview on in this process: every refusal read again first (Refused, nothing changed, if any holds), then the
    outbound block installed, then the state set. Called by the launcher only (and by the tests, monkeypatched)."""
    if view not in _pv.VIEWS:
        raise Refused([f"the view is one of {', '.join(_pv.VIEWS)}"])
    why = refusals(env=env, dotenv=dotenv, host=host)
    loaded = sorted(m for m in NATIVE_NET if m in sys.modules and sys.modules[m] is not None)
    if loaded:                                  # review 2: loaded before the block, it would not be asked again
        why.append(f"{', '.join(loaded)} is loaded already, and connects below what preview can refuse")
    if why:
        raise Refused(why)
    install_outbound_block()
    _PROXY_PORTS.clear()
    #  review 1: the proxies the launcher took out of the environment (`proxies`, read before they were taken out:
    #  they were read after, so none was ever refused), the environment's, and the system's own settings
    _PROXY_PORTS.update(proxy_ports(os.environ if env is None else env), proxy_ports(proxies or {}),
                        system_proxy_ports())
    _pv._set(True, view)
    return _pv.state()


def deactivate() -> Dict[str, Any]:
    """Preview off: every answer is today's again (nothing else was changed, so nothing else is undone)."""
    _pv._set(False, None)
    return _pv.state()
