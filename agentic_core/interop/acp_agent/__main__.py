"""W3323 (AP-24, P17.23; merged round G34) - python -m agentic_core.interop.acp_agent --grant <id>: THE ACP AGENT, OFF.

An editor on the Owner's machine starts it over stdio (never at a terminal). It starts ONLY when ALL hold, in order,
and otherwise exits 2 with one fixed sentence on stderr:
  1. ACP_AGENT is exactly "true" (a protected setting, among contain.SWITCHES; off at launch: P17.37 is the Owner's);
  2. stdin is not a terminal, and MCP-A03's own start conditions hold (agentic_core/mcp/__main__.py serve_refusal)
     on the face's OWN row (G73, FU-2873): the PERMITTED_USE row acp_editor_host_owner_machine admits an editor host
     with the Owner's dated decision (admission is false: so today it never starts; MCP-A03's row
     mcp_host_owner_machine admits nothing here), and the grant is current, of this sign-in mode and this data root.
Then the local model is turned off in this process (it asks no model), and one session runs over stdin and the
guarded stdout until the end of input. It never listens on a port, connects outward or issues a token: stdio only.
stdout is guarded FIRST (wire.guard_stdout), before anything else is imported."""
from __future__ import annotations

import os
import sys
from typing import Any, Callable, List, Optional

SWITCH = "ACP_AGENT"
OFF = "acp_agent: refused: the ACP agent is off (ACP_AGENT is not \"true\"; only the Owner switches it on, P17.37)"
USAGE = "usage: python -m agentic_core.interop.acp_agent --grant ID"
HOST_ROW = "acp_editor_host_owner_machine"
REFUSE_ADMISSION = ("acp_agent: refused: the Owner's dated decision does not admit an editor host on this machine "
                    "(docs/PERMITTED_USE.json acp_editor_host_owner_machine, admission false)")


def main(argv: Optional[List[str]] = None, stdin: Any = None, isatty: Optional[Callable[[int], bool]] = None) -> int:
    from agentic_core.mcp import wire
    frames = wire.guard_stdout()
    if os.environ.get(SWITCH) != "true":
        sys.stderr.write(OFF + "\n")
        return 2
    args = list(sys.argv[1:] if argv is None else argv)
    if len(args) != 2 or args[0] != "--grant":
        sys.stderr.write(USAGE + "\n")
        return 2
    from agentic_core.mcp import __main__ as mcp_main
    got = mcp_main.serve_refusal(args[1], (isatty or os.isatty)(0), HOST_ROW, REFUSE_ADMISSION)
    if isinstance(got, str):
        sys.stderr.write(got.replace("mcp: ", "acp_agent: ", 1) + "\n")
        return 2
    os.environ[mcp_main.NO_MODEL[0]] = mcp_main.NO_MODEL[1]      # it asks no model: none is probed while serving
    from agentic_core.interop.acp_agent import handlers
    agent = handlers.Agent(got, wire.FrameWriter(frames))
    return agent.session(stdin if stdin is not None else sys.stdin.buffer).run()


if __name__ == "__main__":
    sys.exit(main())
