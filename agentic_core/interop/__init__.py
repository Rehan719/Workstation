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
  __main__.py      the Owner's terminal commands (peers add|list|revoke, key issue|revoke, listen).

Standing rules (FABLE, Phase 17): nothing here connects outward; nothing approves anything (a peer's scope is a
ceiling, never a standing permission: each act is a person's exact approval, once, for at most 24 hours, decision
C6); no real money in any protocol path (decision D4); no official protocol library is imported by the product (the
SDKs live only in their own pinned worker environments, locks/worker/, decision C17). Importing this package imports
nothing."""
