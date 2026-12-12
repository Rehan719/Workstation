"""Whether this process is the Owner's act at their own terminal: the tripwires the Owner's commands share.

W2808 review 2 and G02 review 2. stdin (and, where the command prints a secret, stdout) is a terminal, never a pipe,
a script or a file; and the process carries no AI coding agent session's markers. A tripwire, not an authentication:
a process that removes the markers, or runs through a pseudo-terminal, passes (see agentic_core/owner_records.py).

This module only reads the process's streams and environment. It writes nothing and reads no store, so a tool that
asks this question (scripts/audit_gates.py) need not import the writer of the Owner's records (owner_records), which
uses the same checks under its own names.
"""
from __future__ import annotations

import os
import sys
from typing import Dict, Optional

#  Review 2 (G02) - the environment variables an AI coding agent's shell carries (Claude Code sets CLAUDECODE and
#  CLAUDE_CODE_ENTRYPOINT in every command it runs; AI_AGENT is the cross-vendor marker). A pseudo-terminal passes the
#  terminal check, so a command run from an agent's shell through one is refused by these instead.
AI_SESSION_MARKERS = ("CLAUDECODE", "CLAUDE_CODE_ENTRYPOINT", "AI_AGENT")
IN_AN_AI_SESSION = ("this is the Owner's act at their own terminal, and this process runs in an AI agent's session "
                    "(its environment names one), so nothing was read or written")


def typed_at_a_terminal() -> bool:
    """Whether stdin is a terminal (a person typing), not piped in by another program."""
    try:
        return bool(sys.stdin is not None and sys.stdin.isatty())
    except (AttributeError, ValueError, OSError):
        return False


def prints_to_a_terminal() -> bool:
    """Whether stdout is a terminal, never a pipe, a log or a file."""
    try:
        return bool(sys.stdout is not None and sys.stdout.isatty())
    except (AttributeError, ValueError, OSError):
        return False


def in_an_ai_session(environ: Optional[Dict[str, str]] = None) -> bool:
    """Whether this process carries an AI agent session's markers (AI_SESSION_MARKERS)."""
    env = os.environ if environ is None else environ
    return any(str(env.get(k) or "").strip() for k in AI_SESSION_MARKERS)
