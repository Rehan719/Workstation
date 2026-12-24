"""Phase 17, the agent protocols (chartered by W3301, AP-02; merged round G13 with W3302, AP-03).

What this package holds after G13, and nothing else:
  versions.py      the compatibility register's reader (docs/PROTOCOL_REGISTER.json, rows of the one capability
                   register): negotiate() refuses an unknown or lower version with a fixed answer (no downgrade), and
                   schema() hands out a vendored schema only when its sha256 is the register's. Every schema is
                   pending until the Owner's sitting (1) vendors it, so everything that needs one refuses until then.
  peers.py         THE ONE LIST OF APPROVED OUTSIDE CALLERS (OD-P2b, decision C8): peer records of kind
                   "protocol_peer" in the one grant and delegation ledger (agentic_core/mcp/grants.py, integration I6),
                   each with its Ed25519 public keys. Made, rotated and revoked only at the Owner's terminal.
  peer_auth.py     the request signature check (the RFC 9421 shape over Ed25519): the server stores public keys only,
                   so it holds no secret that can sign as a peer; nonces fail closed; 60 requests a minute a peer.
  listener_app.py  the separate listener: its own ASGI app, never mounted in the platform's app, every route behind
                   the peer check. It never starts while sign-in is off (OD-P2a, decision C7) and is off at launch
                   (OD-P3, decision C13): its switches are off and protected.
  __main__.py      the Owner's terminal commands (peers add|list|revoke, key issue|revoke, listen; G19: peers
                   assess|review|suspend|retire|endpoint, stop, lift).
What merged round G19 adds (W3303-W3305; AP-04, AP-05, AP-06):
  delegation.py    the delegation record: records of kind "protocol_delegation" in the same one ledger (I6); a root
                   is one person's exact approval (protocol.delegate); children only narrow; revocation reaches
                   queued and running work at once.
  admit.py         THE ONE ADMISSION ORDER for every protocol call (I5, beside mcp/perimeter.py's admission for MCP,
                   never a second perimeter): admit(op) and the decorator @admitted on every handler here.
  stop.py          the scoped stop (one peer, one protocol, one entity, or all); only the Owner lifts it.
  translation.py   the translation matrix, rendered as docs/PROTOCOL_TRANSLATION.json: no row carries authority.
  peers.py         (G19) the counterparty trust lifecycle: discovered .. revoked, approval only by a person.
Every outbound request to a peer leaves through agentic_core/science/egress.py's PeerSender, admitted first.
What merged round G26 adds (W3306, W3307; AP-07, AP-08):
  a2a/             A2A 1.0: the core types and both bindings (JSON-RPC, HTTP+JSON), the internal Agent Card, and the
                   A2A server on the listener (A2A_LISTEN off), where a peer only proposes: each task waits for a
                   person's root delegation bound to its digest (a2a/__init__.py lists the files).
What merged round G21 adds (W3313, W3314, W3317; AP-14, AP-15, AP-18):
  agui/            AG-UI 1.0: the events, the per-owner run log with Last-Event-ID replay, the one adapter every
                   streaming route answers through, interrupts a person decides (W2111 agui.interrupt), and the remote
                   endpoint on the listener (AGUI_LISTEN off, loopback only) (agui/__init__.py lists the files).
What merged round G94 adds (W3311; AP-12):
  mesh_private.py  the private mesh between the Owner's own instances (MESH_PRIVATE off): configured URLs, the instance's
                   own Ed25519 key and a pre-shared key per peer, every request signed in the one sender, never discovery.
  revocations.py   the append-only record that keeps a peer's (and a key's) revocation whatever is put over the ledger.
  ledger_ends.py   the same for every other end in it: a grant's, a delegation's and an agreement's, a stop, and a
                   peer's suspended or degraded state (G99, FU-3056).

Standing rules (FABLE, Phase 17): nothing here connects outward; nothing approves anything (a peer's scope is a
ceiling, never a standing permission: each act is a person's exact approval, once, for at most 24 hours, decision
C6); no real money in any protocol path (decision D4); no official protocol library is imported by the product (the
SDKs live only in their own pinned worker environments, locks/worker/, decision C17). Importing this package imports
nothing."""
