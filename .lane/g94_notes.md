# G94, the private mesh: notes

Base: d48ff75deb880cbdb80ac13277fff0ae9f6d370e (the worktree's detached HEAD). Guards:
integration_tests/test_g94_private_mesh.py (15). Blinds: .lane/g94_blinds.md (42 of 42 red).

## Built

- FU-2780 (P17.12) and FU-2876: agentic_core/interop/mesh_private.py, off (MESH_PRIVATE); PeerSender signs; peer_auth.verify
  asks a mesh peer for the pre-shared key besides its Ed25519 signature.
- FU-3034 (P17.39's gate): the switch, then a second instance's URL and key; read by peers.trust_refusal, so by the one
  admission order and before every side effect, inbound and outbound.
- A peer's durable revocation: agentic_core/interop/revocations.py.
- Terminal: `interop mesh identity [--make|--rotate]`, `interop mesh join PEER_ID PUBLIC_KEY [--days N] [--make-psk]`.

## Departures, each to read

1. An existing test was changed on purpose: test_g13_'s static guard said no product module signs. FU-2876 asks for exactly
   that, so the guard now allows the one module (interop/mesh_private.py) and no other.
2. The instance's key pair is its own: the private key is made on the machine that uses it and only its public key travels
   (peers.set_mesh). G13's `key issue` prints a private key for the other side to carry; a mesh peer is refused one.
3. The pre-shared key is sealed under the machine's push key (a2a/push.py), not a second machine key.
4. /mesh/status gained no field (test_w3300_ holds its exact keys). Its posture sentence changes only once a real,
   configured peer is operational.
5. A mesh peer listed on this side is refused everything, a read-only call among them, while the gate is shut: so
   both instances need the switch on.
6. Neither item is marked done: the rows stay open, "BUILT ... to close at G94's landing". FU-3034's ACCEPT says P17.39 is
   then marked done; the landing does it.
7. The round's brief gives no W id; the chartered one (W3311) is used in the texts.
8. The tests drive the two instances in one process through an in-memory transport: no loopback socket is opened.

## Limits, said plainly

- The revocation record stops an edited or rolled-back peer ledger. It does not stop a person who can write the data disk
  from putting BOTH files back together; the chain holds no secret.
- Only peers' and their keys' revocations are durable: FU-4000 (new) carries grants, delegations, stops and suspensions.
- Switching the mesh on would not carry a request yet: no peer can be operational before P17.38's use row (FU-2844), nothing
  makes the health check, and a private address is not reachable (FU-4001, new).

## Red before this round, or because of where this ran

- test_g72_mcp_sandbox.py::test_fu2622_vitest_runs_inside_the_box_...: "bwrap: Creating new namespace failed: nesting depth or
  /proc/sys/user/max_*_namespaces exceeded (ENOSPC)". A bare `bwrap ... true` fails the same way here, with no project code:
  this run's own sandbox does not allow a nested namespace. Not run on the base; left as it is.

## Test runs

- pytest was run with -n 1, one command at a time. WORKSTATION_SPINE_PYC_WARM_CHILD=1 was set (conftest.py's own guard):
  bytecode is not written in this environment, so the spine's warm-up child warms nothing and cost over a minute a run.
