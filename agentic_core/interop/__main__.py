"""W3302 (AP-03, P17.3; merged round G13) - THE OWNER'S TERMINAL COMMANDS for the one list of outside callers.

  python -m agentic_core.interop peers add --label L --kind protocol_peer|mcp_client --protocols A2A[,AG_UI,...]
                                           [--entities vsb-..,..] [--methods m,..] [--account NAME]
  python -m agentic_core.interop peers list
  python -m agentic_core.interop peers revoke PEER_ID
  python -m agentic_core.interop key issue PEER_ID [--days N] [--rotate]   prints the private key ONCE; only the
                                                                           public key is kept
  python -m agentic_core.interop key revoke PEER_ID KEY_ID
  python -m agentic_core.interop listen --main-host H [--host H] [--port P] [--main-port P]

Every command refuses inside a contained process (contain.contained), inside an agent session, and unless stdin,
stdout and stderr are one terminal (G03's grants.terminal_refusal, reused); every command that changes the list
asks for a typed confirmation phrase. The record says "issued at the terminal; who typed it is not verified by the
application": a terminal check cannot prove a person (docs/DEPLOYMENT.md's honest limit). listen starts the separate
listener only through listener_app.serve, which refuses while sign-in is off and while every listener switch is off.

Nothing here connects outward, and nothing approves anything: listing a caller gives it no standing permission."""
from __future__ import annotations

import sys
from typing import Callable, List, Optional

USAGE = ("usage: python -m agentic_core.interop peers add --label L --kind protocol_peer|mcp_client --protocols P[,P] "
         "[--entities E[,E]] [--methods M[,M]] [--account NAME] | peers list | peers revoke PEER_ID | key issue "
         "PEER_ID [--days N] [--rotate] | key revoke PEER_ID KEY_ID | listen --main-host H [--host H] [--port P] "
         "[--main-port P]")
REFUSE_CONTAINED = "interop: refused: the Owner's commands never run inside a contained process"
REFUSE_PHRASE = "interop: refused: the confirmation phrase was not typed as shown; nothing was changed"


def _refusal() -> Optional[str]:
    from agentic_core.mcp.grants import terminal_refusal
    from agentic_core.owners_terminal import IN_AN_AI_SESSION, in_an_ai_session
    from agentic_core.sandbox import contain
    if contain.contained():
        return REFUSE_CONTAINED
    if in_an_ai_session():
        return "interop: refused: " + IN_AN_AI_SESSION
    why = terminal_refusal()
    return ("interop: " + why) if why else None


def _confirm(phrase: str, read: Optional[Callable[[str], str]] = None) -> bool:
    try:
        return (read or input)(f'Type "{phrase}" to confirm: ').strip() == phrase
    except EOFError:
        return False


def _opt(args: List[str], name: str) -> Optional[str]:
    if name in args:
        i = args.index(name)
        if i + 1 < len(args):
            return args[i + 1]
    return None


def _peers(args: List[str]) -> int:
    from agentic_core.interop import peers
    sub, rest = (args[0], args[1:]) if args else ("", [])
    if sub == "list" and not rest:
        for r in peers.rows():
            v = peers.public_view(r)
            keys = "; ".join(f"{k['key_id']} expires {k['expires_at']}" + (f" revoked {k['revoked_at']}"
                                                                           if k["revoked_at"] else "")
                             for k in v["keys"]) or "no key"
            print(f"{v['id']}  {v['peer_kind']}  {v['label']}  {','.join(v['protocols'] or [])}  "
                  f"entities {len(v['entities'] or [])}  methods {','.join(v['methods'] or []) or 'none'}  "
                  f"{'revoked ' + str(v['revoked_at']) if v['revoked_at'] else 'listed'}  keys: {keys}")
        return 0
    if sub == "add":
        label, kind, protos = _opt(rest, "--label"), _opt(rest, "--kind"), _opt(rest, "--protocols")
        account = None
        if _opt(rest, "--account"):
            from agentic_core.mcp import grants
            account = grants.account_named(_opt(rest, "--account"))
        if not _confirm(f"list {label}"):
            print(REFUSE_PHRASE, file=sys.stderr)
            return 2
        try:
            rec = peers.add(label, kind, protos or "", _opt(rest, "--entities") or "", _opt(rest, "--methods") or "",
                            account)
        except peers.Refused as r:
            print("interop: " + str(r), file=sys.stderr)
            return 2
        print(f"listed {rec['id']} ({rec['peer_kind']}). It has no key yet: key issue {rec['id']}. Its methods are "
              "a ceiling, never a permission.")
        return 0
    if sub == "revoke" and len(rest) == 1:
        if not _confirm(f"revoke {rest[0]}"):
            print(REFUSE_PHRASE, file=sys.stderr)
            return 2
        try:
            peers.revoke(rest[0])
        except peers.Refused as r:
            print("interop: " + str(r), file=sys.stderr)
            return 2
        print("revoked: its next request is refused; nothing was deleted")
        return 0
    print(USAGE, file=sys.stderr)
    return 2


def _key(args: List[str]) -> int:
    from agentic_core.interop import peers
    sub, rest = (args[0], args[1:]) if args else ("", [])
    if sub == "issue" and rest and not rest[0].startswith("--"):
        try:
            days = int(_opt(rest, "--days") or peers.MAX_KEY_DAYS)
        except ValueError:
            days = 0
        if not _confirm(f"issue a key for {rest[0]}"):
            print(REFUSE_PHRASE, file=sys.stderr)
            return 2
        try:
            key, pem = peers.issue_key(rest[0], days, rotate="--rotate" in rest)
        except peers.Refused as r:
            print("interop: " + str(r), file=sys.stderr)
            return 2
        print(f"key {key['key_id']} for {rest[0]}, expires {key['expires_at']}. The private key follows, ONCE: it "
              "is kept nowhere on this machine. Give it to the caller by your own means, never through an AI "
              "session, and never commit it.")
        sys.stdout.write(pem)
        sys.stdout.flush()
        del pem
        return 0
    if sub == "revoke" and len(rest) == 2:
        if not _confirm(f"revoke {rest[1]}"):
            print(REFUSE_PHRASE, file=sys.stderr)
            return 2
        try:
            peers.revoke_key(rest[0], rest[1])
        except peers.Refused as r:
            print("interop: " + str(r), file=sys.stderr)
            return 2
        print("key revoked: a request signed with it is refused from now on")
        return 0
    print(USAGE, file=sys.stderr)
    return 2


def _listen(args: List[str]) -> int:
    from agentic_core.interop import listener_app
    try:
        port = int(_opt(args, "--port")) if _opt(args, "--port") else None
        main_port = int(_opt(args, "--main-port")) if _opt(args, "--main-port") else None
    except ValueError:
        print(listener_app.REFUSE_PORT, file=sys.stderr)
        return 2
    said = listener_app.serve(host=_opt(args, "--host"), port=port, main_host=_opt(args, "--main-host"),
                              main_port=main_port)
    print(said, file=sys.stderr)
    return 0 if said == "listener: stopped" else 2


def main(argv: Optional[List[str]] = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    why = _refusal()
    if why:
        print(why, file=sys.stderr)
        return 2
    cmd, rest = (args[0], args[1:]) if args else ("", [])
    if cmd == "peers":
        return _peers(rest)
    if cmd == "key":
        return _key(rest)
    if cmd == "listen":
        return _listen(rest)
    print(USAGE, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
