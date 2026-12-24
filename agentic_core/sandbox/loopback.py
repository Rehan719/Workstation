"""G95 (FU-2325): one loopback port, taken and held for a listener that is about to serve on it. It is given an address
and a number, never a token, a request or a record, and takes no address but this machine's own. It is not in
agentic_core/mcp/ because no module there may open a socket (test_w2902_); that guard names agentic_core/mcp/remote.py
as the one listener and the only importer of this module, so being outside the package widens nothing."""
from __future__ import annotations

import os
import socket
from typing import Optional

HOSTS = ("127.0.0.1", "::1")


def hold(host: str, port: int) -> Optional[socket.socket]:
    """The port, bound and listening from here on, or None when it cannot be had."""
    if host not in HOSTS:
        return None
    s = socket.socket(socket.AF_INET6 if ":" in host else socket.AF_INET, socket.SOCK_STREAM)
    try:
        if os.name == "posix":        # elsewhere this option would let two listeners share one port
            s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        s.bind((host, port))
        s.listen()
    except OSError:
        s.close()
        return None
    return s
