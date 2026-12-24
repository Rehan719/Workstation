"""W3302 (AP-03, P17.3; merged round G13) - THE OWNER'S TERMINAL COMMANDS for the one list of outside callers.

  python -m agentic_core.interop peers add --label L --kind protocol_peer|mcp_client --protocols A2A[,AG_UI,...]
                                           [--entities vsb-..,..] [--methods m,..] [--account NAME]
  python -m agentic_core.interop peers list
  python -m agentic_core.interop peers revoke PEER_ID
  python -m agentic_core.interop key issue PEER_ID [--days N] [--rotate]   prints the private key ONCE; only the
                                                                           public key is kept
  python -m agentic_core.interop key revoke PEER_ID KEY_ID
  python -m agentic_core.interop listen --main-host H [--host H] [--port P] [--main-port P]
  python -m agentic_core.interop peers assess|review|suspend|retire PEER_ID      W3305 (G19): a person's trust move
  python -m agentic_core.interop peers endpoint PEER_ID https HOST PORT        the one endpoint a peer is reached at
  python -m agentic_core.interop peers sign-digest PEER_ID                     G84 (FU-2924): the digest of its admission,
                                                                           signed on the Owner's laptop
  python -m agentic_core.interop peers signature PEER_ID                       the signature typed back, verified against
                                                                           the pinned key before it is kept
  python -m agentic_core.interop stop all|peer:ID|protocol:NAME|entity:ID      W3304 (G19): the scoped stop
  python -m agentic_core.interop lift STOP_ID                                  the Owner lifts a stop
  python -m agentic_core.interop mesh identity [--make|--rotate]               W3311 (G94): this instance's own public key
  python -m agentic_core.interop mesh join PEER_ID PUBLIC_KEY [--days N] [--make-psk]
                                                                           another of the Owner's instances: its public
                                                                           key and the pre-shared key (asked for, never
                                                                           an argument; --make-psk prints one ONCE)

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
         "[--entities E[,E]] [--methods M[,M]] [--redirects R[,R]] [--origins O[,O]] [--account NAME] | peers list | peers revoke PEER_ID | key issue "
         "PEER_ID [--days N] [--rotate] | key revoke PEER_ID KEY_ID | listen --main-host H [--host H] [--port P] "
         "[--main-port P] | peers assess|review|suspend|retire PEER_ID | peers endpoint PEER_ID https HOST PORT | "
         "peers sign-digest PEER_ID | peers signature PEER_ID | "
         "stop SCOPE | lift STOP_ID | mesh identity [--make|--rotate] | mesh join PEER_ID PUBLIC_KEY [--days N] "
         "[--make-psk]")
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
                            account, _opt(rest, "--redirects") or "", _opt(rest, "--origins") or "")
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
    if sub in TRUST_MOVES and len(rest) == 1:
        if not _confirm(f"{sub} {rest[0]}"):
            print(REFUSE_PHRASE, file=sys.stderr)
            return 2
        by = {"decided_by_kind": "person", "decided_by": peers.MADE_BY}
        try:
            rec = peers.transition(rest[0], TRUST_MOVES[sub], by=by, why=f"the Owner's {sub} at the terminal")
        except peers.Refused as r:
            print("interop: " + str(r), file=sys.stderr)
            return 2
        print(f"{rec['id']} is {peers.state_of(rec)}; nothing was deleted")
        return 0
    if sub == "sign-digest" and len(rest) == 1:              # G84 (FU-2924)
        hit = [r for r in peers.rows() if r.get("id") == rest[0]]
        if not hit:
            print("interop: refused: no caller by that id", file=sys.stderr)
            return 2
        print(f"sign on your laptop: python -m agentic_core.owner_signing sign --key KEY --digest "
              f"{peers.admission_digest(hit[0])}")
        return 0
    if sub == "signature" and len(rest) == 1:                # G84 (FU-2924)
        try:
            said = input("The signature `sign` printed: ")
        except EOFError:
            said = ""
        try:
            peers.set_owner_signature(rest[0], said)
        except peers.Refused as r:
            print("interop: " + str(r), file=sys.stderr)
            return 2
        print("signed: the caller is admitted while its admission stays as signed")
        return 0
    if sub == "endpoint" and len(rest) == 4:
        if not _confirm(f"endpoint {rest[0]}"):
            print(REFUSE_PHRASE, file=sys.stderr)
            return 2
        try:
            peers.set_endpoint(rest[0], rest[1], rest[2], int(rest[3]) if rest[3].isdigit() else 0)
        except peers.Refused as r:
            print("interop: " + str(r), file=sys.stderr)
            return 2
        print("endpoint recorded: the peer is reached there only, never at an address its card names")
        return 0
    print(USAGE, file=sys.stderr)
    return 2


TRUST_MOVES = {"assess": "assessed", "review": "approved", "suspend": "suspended", "retire": "revoked"}


def _stop(args: List[str]) -> int:
    from agentic_core.interop import stop
    if len(args) != 1:
        print(USAGE, file=sys.stderr)
        return 2
    try:
        stop.parse(args[0])
    except stop.Refused as r:
        print("interop: " + str(r), file=sys.stderr)
        return 2
    out = stop.stop(args[0], by="the Owner at the terminal")
    print(f"stopped {args[0]} ({out['stop']['id']}): {len(out['revoked'])} delegation(s) revoked, "
          f"{len(out['cancelled'])} job(s) cancelled; only the Owner lifts it")
    return 0


def _lift(args: List[str]) -> int:
    from agentic_core.interop import stop
    if len(args) != 1:
        print(USAGE, file=sys.stderr)
        return 2
    if not _confirm(f"lift {args[0]}"):
        print(REFUSE_PHRASE, file=sys.stderr)
        return 2
    try:
        stop.lift(args[0], by="the Owner at the terminal")
    except stop.Refused as r:
        print("interop: " + str(r), file=sys.stderr)
        return 2
    print("lifted: what the stop revoked stays revoked; a person approves again")
    return 0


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
              "session, and never commit it. The caller is admitted only once you sign its admission again: "
              f"peers sign-digest {rest[0]}, then peers signature {rest[0]} (G84, FU-2924).")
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


def _mesh(args: List[str]) -> int:
    """W3311 (G94, P17.12): the private mesh's two commands. They configure; they switch nothing on (MESH_PRIVATE is the
    Owner's setting, P17.39) and send nothing."""
    from agentic_core.interop import mesh_private, peers
    sub, rest = (args[0], args[1:]) if args else ("", [])
    try:
        if sub == "identity" and rest in ([], ["--make"], ["--rotate"]):
            if rest:
                phrase = "make this instance's key" if rest == ["--make"] else "replace this instance's key"
                if not _confirm(phrase):
                    print(REFUSE_PHRASE, file=sys.stderr)
                    return 2
                mesh_private.make_identity(rotate=rest == ["--rotate"])
            me = mesh_private.identity()
            print(f"this instance is {me['key_id']}, public key {me['public_key']}. List it on the other instance: "
                  "mesh join PEER_ID PUBLIC_KEY. The private key stays on this machine and is never shown.")
            return 0
        if sub == "join" and len(rest) >= 2 and not rest[0].startswith("--") and not rest[1].startswith("--"):
            try:
                days = int(_opt(rest, "--days") or peers.MAX_KEY_DAYS)
            except ValueError:
                days = 0
            if not _confirm(f"join {rest[0]}"):
                print(REFUSE_PHRASE, file=sys.stderr)
                return 2
            made = "--make-psk" in rest
            if made:
                psk = mesh_private.new_psk()
            else:
                import getpass
                psk = getpass.getpass("The pre-shared key (not shown): ")
            mesh_private.join(rest[0], rest[1], psk, days)
            print(f"{rest[0]} is configured as a mesh peer. The private mesh is off until the Owner sets it on. "
                  "Its key changed, so it is admitted only once you sign its admission again: "
                  f"peers sign-digest {rest[0]}, then peers signature {rest[0]} (G84, FU-2924).")
            if made:
                print("The pre-shared key follows, ONCE: enter it on the other instance (mesh join, without "
                      "--make-psk). Carry it by your own means, never through an AI session, and never commit it.")
                print(psk)
            del psk
            return 0
    except (mesh_private.Refused, peers.Refused) as r:
        print("interop: " + str(r), file=sys.stderr)
        return 2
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
    if cmd == "mesh":
        return _mesh(rest)
    if cmd == "listen":
        return _listen(rest)
    if cmd == "stop":
        return _stop(rest)
    if cmd == "lift":
        return _lift(rest)
    print(USAGE, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
