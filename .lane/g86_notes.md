# G86 notes (agent protocols 4)

Base: 864555ce (origin/int-base). New rows FU-3940 to FU-3943. No new hold (H119 to H121 unused).

## Departures

1. **FU-2882, one clause not built: the pages' form is not retired.** A request without the AG-UI header is still
   answered in the route's own frames; about a hundred spine guards and any direct reader ask for it. Registered FU-3940.
2. **FU-3003: P17.14's completion record is written, the item is not marked done.** The register's check refuses a DONE
   item with an open row on it, and this row must stay open to the landing. At the landing: close FU-3003, then
   `python scripts/followups.py done P17.14 W3313`.
3. **The spend ledger is read, not changed** (as the round's file list says). `spend_ledger.admit_call`, the gateway's way
   in, names no commission, so an outside call would not be held within a delegation's own budget. The runners read the
   cap (`delegation.carried`) and keep the peers' model step on the platform (`data_class.kept_here`). FU-3941.
4. **An answer made from peer material is declared peer_material**, so it is withheld. Today the gateway refuses first:
   every A2A run ends FAILED and every AG-UI run RUN_ERROR, each with the platform's fixed words. FU-3942.
5. **`cascade.run` no longer runs a turn.** It admits one and returns its job; `ask()` and `delegate()` are new. It has no
   caller in the product, before or after. The prompt and the session's opener wait in process memory (`_PENDING`, at
   most 50, on the retention list), never on disk, so another process's worker refuses the turn. FU-3943.
6. **`admit.py`: the registration is required only of an act this platform runs**, not of an outbound one. Found by
   test_g19_peers, whose outbound ops carry the job kind a2a.task; the code was changed, not the guards.
7. **`tasks.take_up` marks a task `taking_at`** before the person's single-use approval is claimed: the feeder and the
   peer's own read may now act at once, and the second claim would have failed a good task.
8. **Files outside the round's list:** `mcp/exclusions.py` (a peer's two registrations never offered to an MCP client),
   `retention.py` (the `_PENDING` row), registers and guards.

## Guards changed on purpose

- Registry count 85 -> 88: test_g09_lab (3), test_g10_mcp_outbound (3), test_g40_science5 (1).
- MCP exclusions 32 -> 34: spine, the exclusions guard.
- test_g21_agui: the reactor fixture and the drop leg read text from TEXT_MESSAGE_CONTENT; the drop leg has two events
  more (the message's start and end).
- test_g27_agents, test_w3322_ L2: the recorded turn runs as the admitted job acp.turn.

## Tests run (each with -n 1, one command at a time but for one slip: two neighbour batches overlapped briefly and both were discarded and rerun)

- Round: test_g86_protocols 10 passed.
- Neighbours, final tree: g19 21, g21 17, g26 19, g32 12, g73 8 passed; g27 8 passed, 4 failed (red on the base);
  g34, g35, g36, g42 rerun together on the final tree, passed.
- Neighbours, before the last small edits (admit.run_registration's outbound rule, the tool-call check in remote.py's
  writer, one retention sentence): g09 9, g13 16, g22 24, g31 5, g40 11, g64 9, g71 9 passed; g10 9 passed, 1 failed;
  g64b 10 passed, 1 failed; g72 7 passed, 3 failed; g77 11 passed, 1 failed (every one red on the base).
- Spine: NOT the full spine. 183 tests picked by what they read (jobs, fabric, retention, AG-UI, the registers): 180
  passed, 3 failed, each from this round, fixed and rerun green (two registry-size pins; `_PENDING`'s scope not said).
- lib/agui.test.ts: vitest is not installed here. Its 19 cases passed under Node 22's own TypeScript stripping with a
  small stand-in for vitest and lib/agui.ts's two imports stubbed; no type check was run.
- Register checks: followups render and check, capability census --check and --check-supply, fabric contracts, attack
  census (threat model), assurance graph, privacy facts, privacy check, protocol register: ok. The privacy check had no
  private marker list, so the Owner's own names were not looked for. Holds register and protected paths: not changed.
- WORKSTATION_SPINE_PYC_WARM_CHILD=1 was set for most runs: it skips conftest's bytecode warm-up of the spine, which
  this run cannot keep (no __pycache__ is written). No assertion is skipped by it.

## Red on the base before this round (seen on an export of 864555ce, left alone)

- test_g27_agents: test_w3010_an_agent_runs_only_in_the_box_, test_w3010_the_made_up_agent_never_tries_a_way_out_,
  test_w3010_the_made_up_agents_escape_scenario_, test_w3322_the_snoop_; test_g72: test_fu2440_, test_fu2441_,
  test_fu2622_; test_g77: test_fu3023_. The run is itself in a sandbox: "bwrap: Creating new namespace failed: nesting
  depth ... exceeded (ENOSPC)", "the agent's process ended", "a host process ... read as in the box".
- test_g10: test_w2904_ (`assert os.environ.get("AI_DISABLE_LOCAL") == "1"`: None). It passed once on the base in a
  mixed selection and failed there in three runs of its own file or alone.
- test_g64b_records: test_g64b_records_every_cited_guard_ (FU-3001 is done; the guard expects it open).

## A mistake outside the worktree

`$TMPDIR` is shared by the lane's runs. This run extracted the base 864555ce over `$TMPDIR/base`, a folder another run had
made at 05:39 (its node_modules link points to the g98-build worktree), and overwrote `$TMPDIR/o.txt` (made 01:49).
Every tracked file in `$TMPDIR/base` is now 864555ce's. Any "red on the base" that run reads from it after 08:41 is
against that commit, not its own base. Nothing was put back: its original commit is not known here.
