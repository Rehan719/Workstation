"""W3010 (OS-03b; P15.14; merged round G27) - THE BOX'S LAUNCHER: inside the namespace layer's box, start the stub
local endpoint on the box's own loopback, wait until it answers, then become the agent.

STANDALONE (standard library only): it runs inside the box, where the platform's tree is never bound; the kit copies it
into the read-only kit folder with the stub and its recording (kit.prepare_kit).

    python boxed_launch.py --stub STUB.py --recording REC.json --port N -- AGENT_ARGV...

  * The stub is started as a child with no stdin and no stdout (the agent's stdio is the client's conversation, never
    the stub's), on 127.0.0.1 and the port the box names (WS_STUB_PORT, namespace.stub_port()).
  * If the stub does not answer within READY_SECONDS, nothing else is started: exit 3 with one line on stderr.
  * Then the launcher REPLACES itself with the agent (os.execv): the agent is the box's main process, so it ends
    with the box, and the stub with it (the box's own process namespace ends when its first process does).
Nothing here reads a key, opens a socket off the box's loopback, or writes a file."""
from __future__ import annotations

import os
import socket
import subprocess
import sys
import time

READY_SECONDS = 15


def _answers(port: int) -> bool:
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.settimeout(0.5)
    try:
        s.connect(("127.0.0.1", port))
        return True
    except OSError:
        return False
    finally:
        s.close()


def main(argv) -> int:
    if "--" not in argv:
        sys.stderr.write("refused: the launcher takes its agent's argv after --\n")
        return 2
    i = argv.index("--")
    own, agent = argv[:i], argv[i + 1:]
    opts = dict(zip(own[0::2], own[1::2]))
    if not agent or not {"--stub", "--recording", "--port"} <= set(opts):
        sys.stderr.write("refused: the launcher needs --stub, --recording, --port and the agent's argv\n")
        return 2
    port = int(opts["--port"])
    subprocess.Popen([sys.executable, opts["--stub"], "--host", "127.0.0.1", "--port", str(port),
                      "--recording", opts["--recording"]], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                     stderr=subprocess.DEVNULL, close_fds=True)
    t0 = time.monotonic()
    while not _answers(port):
        if time.monotonic() - t0 > READY_SECONDS:
            sys.stderr.write("refused: the stub endpoint did not answer on the box's loopback; the agent was not "
                             "started\n")
            return 3
        time.sleep(0.05)
    sys.stderr.flush()
    os.execv(agent[0], agent)
    return 0                                                  # not reached


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
