"""W2903 (MCP-A03, P14.3) - THE OWNER'S COMMANDS for the platform's read-only stdio server, at the platform machine's
own terminal. Nothing here listens on a port, connects outward, launches a process or reaches a model.

  python -m agentic_core.mcp serve --reference          the synthetic reference surface (dispatch.py): no store, no
                                                        grant; never combined with --grant
  python -m agentic_core.mcp serve --grant <id>         the platform's surface for one grant, ONLY when ALL hold:
                                                          1. stdin is not a terminal (an MCP host started it);
                                                          2. docs/PERMITTED_USE.json's row mcp_host_owner_machine
                                                             carries the Owner's dated decision and admission true
                                                             (it is false: OD-M2, ruled "not now" on 2026-12-11, C11);
                                                          3. the grant is current;
                                                          4. (S6) its sign-in mode and data root are this process's.
                                                        Then the local model is turned off in this process
                                                        (NO_MODEL): serving probes no model runtime.
                                                        Otherwise exit 2 with one fixed sentence on stderr.
  python -m agentic_core.mcp grant --scope platform|entity:<vsb_id> --days N [--account NAME]
                                                        made only at one terminal (stdin, stdout and stderr), never in
                                                        an agent session, the scope typed again (grants.py)
  python -m agentic_core.mcp revoke <id>                marks the grant revoked; nothing is deleted
  python -m agentic_core.mcp list                       the grants: id, scope, made, expires, revoked (no account)

stdout is guarded FIRST for serve (wire.guard_stdout), before the surface is imported."""
from __future__ import annotations

import os
import sys
from typing import Any, Callable, List, Optional

USAGE = ("usage: python -m agentic_core.mcp serve --reference | serve --grant ID | grant --scope platform|entity:VSB_ID "
         "--days N [--account NAME] | revoke ID | list")
HOST_ROW = "mcp_host_owner_machine"
REFUSE_TTY = "mcp: refused: serve is started by an MCP host over pipes, never at a terminal"
REFUSE_ADMISSION = ("mcp: refused: the Owner's dated decision does not admit an MCP host on this machine "
                    "(docs/PERMITTED_USE.json mcp_host_owner_machine, admission false)")
REFUSE_GRANT = "mcp: refused: no current grant by that id"
REFUSE_BOTH = "mcp: refused: --reference reads no store and no grant, so it is never combined with --grant"
#  set for the serving process before the surface is built: the deterministic floor answers, no runtime is probed
NO_MODEL = ("AI_DISABLE_LOCAL", "1")


def serve_refusal(grant_id: Any, stdin_isatty: bool) -> Any:
    """The grant to serve, or the fixed sentence that refuses serving (each start condition in order)."""
    if stdin_isatty:
        return REFUSE_TTY
    from agentic_core.ai import use_register
    if not use_register.mcp_admitted(HOST_ROW):
        return REFUSE_ADMISSION
    from agentic_core.mcp import grants
    g = grants.current(grant_id)
    if g is None:
        return REFUSE_GRANT
    return grants.start_mismatch(g) or g


def _serve(args: List[str], stdin: Any = None, isatty: Optional[Callable[[int], bool]] = None) -> int:
    from agentic_core.mcp import wire
    frames = wire.guard_stdout()
    if "--reference" in args and "--grant" in args:
        sys.stderr.write(REFUSE_BOTH + "\n")
        return 2
    if args == ["--reference"]:
        from agentic_core.mcp import dispatch
        return dispatch.session(sys.stdin.buffer, wire.FrameWriter(frames), dispatch.ReferenceSurface()).run()
    if len(args) != 2 or args[0] != "--grant":
        sys.stderr.write(USAGE + "\n")
        return 2
    tty = isatty or os.isatty
    got = serve_refusal(args[1], tty(0))
    if isinstance(got, str):
        sys.stderr.write(got + "\n")
        return 2
    #  review 1 of G03 - NOTHING OUTWARD: the surface reaches no model, so the local model is off in this process.
    #  Without it compositions_propose's availability (instrument_cell.select -> needs_check -> the model registry's
    #  select) probed the local model's runtime (OLLAMA_HOST, which may be another machine) while serving
    os.environ[NO_MODEL[0]] = NO_MODEL[1]
    from agentic_core.mcp import dispatch, server
    return dispatch.session(stdin if stdin is not None else sys.stdin.buffer, wire.FrameWriter(frames),
                            server.PlatformSurface(got)).run()


def _grant(args: List[str], ask: Callable[[str], str] = input) -> int:
    from agentic_core.mcp import grants
    scope = days = account = None
    it = iter(args)
    try:
        for a in it:
            if a == "--scope":
                scope = next(it)
            elif a == "--days":
                days = int(next(it))
            elif a == "--account":
                account = next(it)
            else:
                raise ValueError(a)
    except (StopIteration, ValueError):
        print(USAGE, file=sys.stderr)
        return 2
    why = grants.terminal_refusal()
    if why:
        print(why, file=sys.stderr)
        return 2
    try:
        grants.parse_scope(scope)
    except grants.Refused as r:
        print(str(r), file=sys.stderr)
        return 2
    acct = grants.account_named(account) if account else None
    if grants.signin_mode() == "on" and acct is None:
        print("refused: with sign-in on, --account names an account the users store holds", file=sys.stderr)
        return 2
    try:
        typed = ask(f"Grant {scope} for {days} days to an MCP host on this machine? It reads metadata only. Type the "
                    "scope again to grant it: ")
    except (EOFError, KeyboardInterrupt):
        typed = None
    if typed != scope:
        print("refused: the scope typed again is not the scope asked for", file=sys.stderr)
        return 2
    try:
        rec = grants.make(str(scope), days if isinstance(days, int) else 0, acct)
    except grants.Refused as r:
        print(str(r), file=sys.stderr)
        return 2
    print(f"granted {rec['id']}: {rec['scope']} until {rec['expires_at']}. Serving still needs the Owner's dated "
          f"decision in docs/PERMITTED_USE.json ({HOST_ROW}).")
    return 0


def main(argv: Optional[List[str]] = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    cmd, rest = (args[0], args[1:]) if args else ("", [])
    if cmd == "serve":
        return _serve(rest)
    if cmd == "grant":
        return _grant(rest)
    if cmd == "revoke" and len(rest) == 1:
        from agentic_core.mcp import grants
        ok = grants.revoke(rest[0])
        print("revoked" if ok else "refused: no unrevoked grant by that id", file=sys.stdout if ok else sys.stderr)
        return 0 if ok else 2
    if cmd == "list" and not rest:
        from agentic_core.mcp import grants
        for r in grants.read():
            print(f"{r.get('id')}  {r.get('kind')}  {r.get('scope')}  made {r.get('made_at')}  expires "
                  f"{r.get('expires_at')}  {'revoked ' + str(r.get('revoked_at')) if r.get('revoked_at') else ''}")
        return 0
    print(USAGE, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
