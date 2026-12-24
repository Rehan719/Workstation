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
  python -m agentic_core.mcp grant --scope platform|entity:<vsb_id>|person --days N [--account NAME]
                                                        made only at one terminal (stdin, stdout and stderr), never in
                                                        an agent session, the scope typed again (grants.py); a person
                                                        scope (W2917) also asks that person's own password, unshown
  python -m agentic_core.mcp revoke <id>                marks the grant revoked; nothing is deleted
  python -m agentic_core.mcp list                       the grants: id, scope, made, expires, revoked (no account)
  W2912 (MCP-C01): AGREEMENTS BETWEEN ENTITIES, each side's owner's own decision at this terminal (federation.py)
  python -m agentic_core.mcp agree --provider VSB --consumer VSB --tools entity.overview[,entity.cascades] --days N
        --side provider|consumer [--account NAME]       one side's owner proposes and decides for their side
  python -m agentic_core.mcp decide <agr-id> --side provider|consumer [--account NAME]
                                                        the other side's owner decides; only then is it in force
  python -m agentic_core.mcp agreement-revoke <agr-id> [--account NAME]
                                                        either side's owner revokes it, at once; nothing is deleted
  python -m agentic_core.mcp agreements                 ids, entities, tools, dates and state words (no account)
  W2913 (MCP-D01): python -m agentic_core.mcp task-start <intent-id> [--account NAME]
                                                        a person starts a recorded MCP task (tasks.py), once, at this
                                                        terminal; it queues one mcp_task job (its switch the Owner's)
  W3332 (AP-33, merged round G42): python -m agentic_core.mcp genome-migrate [--apply]
                                                        existing entities given the profile's protocol fields: a dry
                                                        run (ids it would append to) unless --apply, which runs only at
                                                        this terminal; run twice it changes nothing the second time
  G95 (MCP-B02, MCP-B03): python -m agentic_core.mcp serve-remote [--host H] [--port N] [--main-port N] [--resource R]
                                                        the read-only surface over HTTP for one signed-in person's
                                                        client, on loopback only (remote.py). It refuses to start
                                                        while the switch MCP_HTTP is off, sign-in is off, or the
                                                        row mcp_remote_host lacks the Owner's dated decision
  With sign-in on, --account names the deciding owner, whose own password is asked (unshown); with sign-in off, the
  one person at the terminal decides. Each act types its agreement's words again before anything is written.

stdout is guarded FIRST for serve (wire.guard_stdout), before the surface is imported."""
from __future__ import annotations

import os
import sys
from typing import Any, Callable, List, Optional

USAGE = ("usage: python -m agentic_core.mcp serve --reference | serve --grant ID | grant --scope "
         "platform|entity:VSB_ID|person --days N [--account NAME] | revoke ID | list | agree --provider VSB "
         "--consumer VSB --tools T[,T] --days N --side provider|consumer [--account NAME] | decide AGR --side "
         "provider|consumer [--account NAME] | agreement-revoke AGR [--account NAME] | agreements | task-start INTENT [--account NAME] | genome-migrate [--apply] | "
         "serve-remote [--host H] [--port N] [--main-port N] [--resource R]")
HOST_ROW = "mcp_host_owner_machine"
REFUSE_TTY = "mcp: refused: serve is started by an MCP host over pipes, never at a terminal"
REFUSE_ADMISSION = ("mcp: refused: the Owner's dated decision does not admit an MCP host on this machine "
                    "(docs/PERMITTED_USE.json mcp_host_owner_machine, admission false)")
REFUSE_GRANT = "mcp: refused: no current grant by that id"
REFUSE_BOTH = "mcp: refused: --reference reads no store and no grant, so it is never combined with --grant"
#  set for the serving process before the surface is built: the deterministic floor answers, no runtime is probed
NO_MODEL = ("AI_DISABLE_LOCAL", "1")


def serve_refusal(grant_id: Any, stdin_isatty: bool, host_row: str = HOST_ROW, refuse_admission: str = REFUSE_ADMISSION) -> Any:
    """The grant to serve, or the fixed sentence that refuses serving (each start condition in order). G73 (FU-2873):
    the ACP agent face names its own PERMITTED_USE row (host_row) and its own refusal; MCP-A03's serve reads HOST_ROW."""
    if stdin_isatty:
        return REFUSE_TTY
    from agentic_core.ai import use_register
    if not use_register.mcp_admitted(host_row):
        return refuse_admission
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


def _secret(prompt: str) -> str:
    import getpass
    return getpass.getpass(prompt)


def _grant(args: List[str], ask: Callable[[str], str] = input, secret: Callable[[str], str] = _secret) -> int:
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
    proof = None
    if scope == grants.PERSON:                            # W2917 - the person's own password, never another's
        if acct is None:
            print(grants.PERSON_ONLY, file=sys.stderr)
            return 2
        try:
            proof = grants.prove_person(account, secret("That person's own password (not shown): "))
        except (grants.Refused, EOFError, KeyboardInterrupt):
            print(grants.NOT_PROVEN, file=sys.stderr)
            return 2
    try:
        rec = grants.make(str(scope), days if isinstance(days, int) else 0, acct, proof=proof)
    except grants.Refused as r:
        print(str(r), file=sys.stderr)
        return 2
    print(f"granted {rec['id']}: {rec['scope']} until {rec['expires_at']}. Serving still needs the Owner's dated "
          f"decision in docs/PERMITTED_USE.json ({HOST_ROW}).")
    return 0


# ── W2912 (MCP-C01): agreements, each side's owner's own decision at this terminal ───────────────────────────────
def _opts(args: List[str], flags: tuple) -> Optional[dict]:
    out: dict = {}
    it = iter(args)
    try:
        for a in it:
            if a not in flags or a in out:
                return None
            out[a] = next(it)
    except StopIteration:
        return None
    return out


def _decider(account: Optional[str], secret: Callable[[str], str]) -> Any:
    """{decided_by_kind: person, ...} for the deciding person, or the fixed refusal sentence: with sign-in on, the named
    owner proves themselves by their own password (unshown); with sign-in off, the one person at the terminal."""
    from agentic_core.auth import owner_ids
    from agentic_core.mcp import grants
    why = grants.terminal_refusal()
    if why:
        return why
    if grants.signin_mode() == "off":
        return {"decided_by_kind": "person", "decided_by": "the Owner at the terminal", "account_id": None}
    if not account:
        return "refused: with sign-in on, --account names the deciding owner"
    try:
        grants._spend_proof(grants.prove_person(account, secret("Your own password (not shown): ")),
                            grants.account_named(account))
    except (grants.Refused, EOFError, KeyboardInterrupt):
        return grants.NOT_PROVEN
    acct = grants.account_named(account)
    return {"decided_by_kind": "person", "decided_by": "an entity's owner at the terminal",
            "account_id": owner_ids.account_id_of(acct)}


def _agreements(cmd: str, rest: List[str], ask: Callable[[str], str] = input,
                secret: Callable[[str], str] = _secret) -> int:
    from agentic_core.mcp import federation
    if cmd == "agreements" and not rest:
        for r in federation.rows():
            v = federation.public_view(r)
            print(f"{v['id']}  {v['provider']} -> {v['consumer']}  {','.join(v['tools'])}  made {v['made_at']}  "
                  f"expires {v['expires_at']}  decided {','.join(v['decided']) or 'none'}  {v['state']}")
        return 0
    if cmd == "agree":
        o = _opts(rest, ("--provider", "--consumer", "--tools", "--days", "--side", "--account"))
        if o is None or not all(k in o for k in ("--provider", "--consumer", "--tools", "--days", "--side")):
            print(USAGE, file=sys.stderr)
            return 2
        words = f"{o['--provider']} opens {o['--tools']} to {o['--consumer']}"
    elif cmd == "decide" and rest:
        o = _opts(rest[1:], ("--side", "--account"))
        if o is None or "--side" not in o:
            print(USAGE, file=sys.stderr)
            return 2
        words = rest[0]
    elif cmd == "agreement-revoke" and rest:
        o = _opts(rest[1:], ("--account",))
        if o is None:
            print(USAGE, file=sys.stderr)
            return 2
        words = rest[0]
    else:
        print(USAGE, file=sys.stderr)
        return 2
    by = _decider(o.get("--account"), secret)
    if isinstance(by, str):
        print(by, file=sys.stderr)
        return 2
    try:
        typed = ask(f"Type again to record your own decision for this agreement ({words}): ")
    except (EOFError, KeyboardInterrupt):
        typed = None
    if typed != words:
        print("refused: what was typed again is not the agreement asked for", file=sys.stderr)
        return 2
    try:
        if cmd == "agree":
            try:
                days = int(o["--days"])
            except ValueError:
                days = 0
            rec = federation.propose(o["--provider"], o["--consumer"], o["--tools"].split(","), days,
                                     side=o["--side"], by=by)
            print(f"proposed {rec['id']}: in force only when the other side's owner decides too")
        elif cmd == "decide":
            rec = federation.decide(rest[0], o["--side"], by=by)
            print(f"decided {rec['id']}: {federation.state_of(rec)}")
        else:
            rec = federation.revoke(rest[0], by=by)
            print(f"revoked {rec['id']}: refused from its next call")
    except federation.Refused as r:
        print(str(r), file=sys.stderr)
        return 2
    return 0


def _task_start(intent_id: str, account: Optional[str]) -> int:
    """W2913 (MCP-D01, merged round G23) - a PERSON starts a recorded MCP task (tasks.start): at this terminal, never in
    an agent session; with sign-in on, the named person's own password is asked (unshown)."""
    import getpass
    from agentic_core.mcp import grants, tasks
    password = getpass.getpass("your password (not shown): ") if grants.signin_mode() == "on" else None
    try:
        out = tasks.start(intent_id, account_name=account, password=password)
    except tasks.Refused as r:
        print(str(r), file=sys.stderr)
        return 2
    print(f"started {out['intent']} as job {out['job']}: {out['said']}")
    return 0


def _genome_migrate(apply: bool) -> int:
    """W3332 (G42): the dry run by default; --apply only at the platform machine's terminal. Ids and counts only."""
    from agentic_core.assurance import entity as ae
    from agentic_core.mcp import grants
    if apply:
        why = grants.terminal_refusal()
        if why:
            print(f"mcp: refused: the genome migration is applied at the platform machine's terminal ({why})",
                  file=sys.stderr)
            return 2
    out = ae.genome_migration(apply=apply)
    ids = out.get("appended" if apply else "would_append") or []
    print(("appended to " if apply else "dry run: would append to ") + f"{len(ids)} entities; {out['current']} "
          f"current; {len(out['unreadable'])} not read whole")
    for v in ids:
        print(v)
    return 0


def _serve_remote(args: List[str]) -> int:
    """G95 (P14.10): agentic_core/mcp/remote.py serve(), every refusal its own; nothing is bound when it refuses."""
    from agentic_core.mcp import remote
    o = _opts(args, ("--host", "--port", "--main-port", "--resource"))
    try:
        ports = {k: int(o[k]) for k in ("--port", "--main-port") if k in o} if o is not None else {}
    except ValueError:
        o = None
    if o is None:
        print(USAGE, file=sys.stderr)
        return 2
    said = remote.serve(o.get("--host"), ports.get("--port"), ports.get("--main-port"), o.get("--resource"))
    print(said, file=sys.stderr)
    return 2 if ": refused: " in said else 0


def main(argv: Optional[List[str]] = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    cmd, rest = (args[0], args[1:]) if args else ("", [])
    if cmd == "serve":
        return _serve(rest)
    if cmd == "serve-remote":
        return _serve_remote(rest)
    if cmd == "grant":
        return _grant(rest)
    if cmd == "revoke" and len(rest) == 1:
        from agentic_core.mcp import grants
        ok = grants.revoke(rest[0])
        print("revoked" if ok else "refused: no unrevoked grant by that id", file=sys.stdout if ok else sys.stderr)
        return 0 if ok else 2
    if cmd in ("agree", "decide", "agreement-revoke", "agreements"):
        return _agreements(cmd, rest)
    if cmd == "task-start" and rest and len(rest) in (1, 3) and (len(rest) == 1 or rest[1] == "--account"):
        return _task_start(rest[0], rest[2] if len(rest) == 3 else None)
    if cmd == "genome-migrate" and rest in ([], ["--apply"]):
        return _genome_migrate(bool(rest))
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
