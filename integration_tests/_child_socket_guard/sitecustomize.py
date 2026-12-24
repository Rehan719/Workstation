"""G80 (FU-3006, P5.1): A PYTHON CHILD A TEST STARTS IS INSIDE THE SUITE'S SOCKET GUARD.

W-OUT's guard (integration_tests/conftest.py, _no_test_opens_a_socket_to_another_machine) patches the test process's
own socket calls; a child process a test started was outside it: a `python -c` child connected to the environment's
proxy by an address written into it, or straight to another machine. For the test session conftest puts this folder
first on PYTHONPATH, so every Python child started with the session's environment imports this file at start-up and
checks its own sockets the same way:
  - a connect, connect_ex, sendto or sendmsg to an address that is not this machine's (the loopback range, ::1,
    localhost, a local Unix socket), or to a refused proxy's address (the proxies the session started with, and the
    dead proxy it points the environment at), is refused as ConnectionRefusedError;
  - a name lookup of another machine's name is refused as unresolvable;
  - each refusal is written as one line to the record file the session names (WORKSTATION_SUITE_CHILD_RECORD), and the
    test that was running when it was written FAILS at its teardown, as a refusal in the test's own process does.
It does nothing without WORKSTATION_SUITE_CHILD_RECORD in the environment, so a child of anything else is unchanged;
and it then hands over to the sitecustomize it stands in front of (the interpreter's own, if any).
NOT COVERED (FU-3006's remainder, said so): a child that is not Python (curl, node, a compiled program), and a Python
child started with -I, -E or -S or with an environment that drops PYTHONPATH, and a socket a Python child opens below the
socket module (the _socket module itself, a C extension's own sockets); those need an OS-level network namespace or
firewall for the test run.
"""
import os as _os

_RECORD = _os.environ.get("WORKSTATION_SUITE_CHILD_RECORD") or ""


def _install():
    import ipaddress
    import json
    import socket as _so
    import sys

    def endpoint(host, port):
        host = str(host).lower().strip("[]")
        try:
            ip = ipaddress.ip_address(host.split("%")[0])
            mapped = getattr(ip, "ipv4_mapped", None)
            here = ip.is_loopback or (mapped is not None and mapped.is_loopback)
        except ValueError:
            here = host == "localhost"
        return ("this machine" if here else host), (int(port) if port is not None else None)

    refused = set()
    for item in (_os.environ.get("WORKSTATION_SUITE_CHILD_PROXIES") or "").split(";"):
        host, _sep, port = item.rpartition("|")
        if host and port.isdigit():
            refused.add(endpoint(host, port))

    def this_machine(family, address):
        if getattr(_so, "AF_UNIX", None) is not None and family == _so.AF_UNIX:
            return True
        if not isinstance(address, tuple) or not address:
            return False
        if endpoint(address[0], address[1] if len(address) > 1 else None) in refused:
            return False
        host = str(address[0]).lower().strip("[]")
        if host == "localhost":
            return True
        try:
            ip = ipaddress.ip_address(host.split("%")[0])
        except ValueError:
            return False
        mapped = getattr(ip, "ipv4_mapped", None)
        return bool(ip.is_loopback or (mapped is not None and mapped.is_loopback))

    def record(what):
        try:
            with open(_RECORD, "a", encoding="utf-8") as f:
                f.write(json.dumps({"pid": _os.getpid(), "address": what}) + "\n")
        except OSError:
            pass

    def check(sock, address):
        if this_machine(sock.family, address):
            return
        record(repr(address))
        raise ConnectionRefusedError(f"a test's child process opens no socket to another machine: {address!r} was "
                                     f"refused")

    real = {n: getattr(_so.socket, n) for n in ("connect", "connect_ex", "sendto", "sendmsg") if hasattr(_so.socket, n)}

    def connect(self, address):
        check(self, address)
        return real["connect"](self, address)

    def connect_ex(self, address):
        check(self, address)
        return real["connect_ex"](self, address)

    def sendto(self, data, *rest):
        if rest:
            check(self, rest[-1])
        return real["sendto"](self, data, *rest)

    def sendmsg(self, buffers, *rest):
        if len(rest) >= 3 and rest[2] is not None:
            check(self, rest[2])
        return real["sendmsg"](self, buffers, *rest)
    _so.socket.connect, _so.socket.connect_ex, _so.socket.sendto = connect, connect_ex, sendto
    if "sendmsg" in real:
        _so.socket.sendmsg = sendmsg

    own_names = {"localhost", "", (_so.gethostname() or "").lower()}
    real_getaddrinfo, real_gethostbyname, real_gethostbyname_ex = _so.getaddrinfo, _so.gethostbyname, _so.gethostbyname_ex

    def name_check(host, port=None):
        if host is None or isinstance(host, (bytes, bytearray)) and not host:
            return
        name = (host.decode("ascii", "replace") if isinstance(host, (bytes, bytearray)) else str(host)).lower()
        if name in own_names or name.endswith(".localhost"):
            return
        try:
            ipaddress.ip_address(name.strip("[]").split("%")[0])
            return                                   # a numeric address: no lookup; its connect is checked
        except ValueError:
            pass
        record(repr((name, port)))
        raise _so.gaierror(_so.EAI_NONAME, f"a test's child process looks up no other machine's name: {name!r} was "
                                           f"refused")

    def getaddrinfo(host, port, family=0, type=0, proto=0, flags=0):
        name_check(host, port)
        return real_getaddrinfo(host, port, family, type, proto, flags)

    def gethostbyname(host):
        name_check(host)
        return real_gethostbyname(host)

    def gethostbyname_ex(host):
        name_check(host)
        return real_gethostbyname_ex(host)
    _so.getaddrinfo, _so.gethostbyname, _so.gethostbyname_ex = getaddrinfo, gethostbyname, gethostbyname_ex

    #  G80 review 1 - a reverse lookup of another machine's address asks the resolver too (the parent's guard refuses
    #  it; a child's was let through)
    real_gethostbyaddr, real_getnameinfo = _so.gethostbyaddr, _so.getnameinfo

    def reverse_check(addr):
        name = str(addr).lower().strip("[]")
        try:
            ipaddress.ip_address(name.split("%")[0])
        except ValueError:
            return name_check(addr)
        if this_machine(None, (name, 0)):
            return
        record(repr((name, None)))
        raise _so.herror(1, f"a test's child process looks up no other machine's address: {name!r} was refused")

    def gethostbyaddr(addr):
        reverse_check(addr)
        return real_gethostbyaddr(addr)

    def getnameinfo(sockaddr, flags):
        if not flags & _so.NI_NUMERICHOST:
            reverse_check(sockaddr[0])
        return real_getnameinfo(sockaddr, flags)
    _so.gethostbyaddr, _so.getnameinfo = gethostbyaddr, getnameinfo
    sys.modules.setdefault("_workstation_suite_child_guard", sys.modules.get(__name__))


def _hand_over():
    #  the sitecustomize this one stands in front of (the interpreter's own), run as it would have been
    import importlib.machinery
    import importlib.util
    import sys
    here = _os.path.dirname(_os.path.abspath(__file__))
    rest = [p for p in sys.path if _os.path.abspath(p or _os.curdir) != here]
    spec = importlib.machinery.PathFinder.find_spec("sitecustomize", rest)
    if spec is None or not spec.origin or _os.path.abspath(spec.origin) == _os.path.abspath(__file__):
        return
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)


if _RECORD:
    _install()
_hand_over()
