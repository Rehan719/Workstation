# G98 notes: the evaluation harness and the protocol lab

Base: `d48ff75deb880cbdb80ac13277fff0ae9f6d370e`. One commit. Rows: FU-2347 (P15.15, W3013) and FU-2801 (P17.34, W3334).

## Built, off
- **The harness** (`agentic_core/lab/harness.py`, adapter `agentic_core/lab/workers/inspect_worker.py`): a worker
  environment of its own (`locks/worker/inspect_ai.txt`, PENDING), switch `WORKER_INSPECT_AI` (off, protected), started by
  one `ext_runner.run` call and nothing else. It judges end states already made: the calibration plants, the environments
  beside the lab runner, and a review-cell set from the reviewer's own kept run. Its result is a lead's evidence.
- **The protocol lab** (`agentic_core/interop/protocol_lab.py`): E4 version drift, E5 a revision against the vendored
  schema, E6 native against protocol overhead, in the one experiment register. Rows and readings are kept as data; no
  weighted total is computed, kept or shown. Commands: `python -m agentic_core.lab overhead | revision | harness`.

## Departures
1. The library is not on the machine, so its lock is pending and the harness refuses. The guards run a stand-in of the few
   names the adapter calls. The adapter's calls were written from memory of the library and have NEVER met the real one:
   its first run is the Owner's act (FU-3860).
2. The harness may run while it is still a lead: evidence is needed before any promotion. It has its own `refusal()`.
3. The harness asks no model itself. The lab's runner makes the end states, on the floor or a named local slot.
4. `test_g60_heavy_tools.py` changed on purpose: the exact count of worker tools is 6 (was 5) and the exact switch set
   gains `WORKER_INSPECT_AI`. Both stay exact.
5. `test_mvp_spine.py`, w1673's list of modules holding the word "synthetic": `agentic_core/lab/harness.py` declared
   with its reason (a run record's `data`; no account's tester field is read), as `lab/runner.py` is.
6. `scripts/` is read-only in this run, so the census row comes from `service.WORKERS`, with no script changed.
7. E5's revisions are made up. The schemas of A2A, MCP and commerce are pending, and AP2 and A2UI have no single vendored file,
   so E5 names them as not run (FU-3861).
8. E6 covers the codec and checks in one process: no listener, sign-in, admission or network. No E6 run is tracked.
   Trial medians on this run's machine, not kept: native 1.552, MCP 29.183, A2A 115.273 microseconds a call.
9. No route was added, so no hold was used (H110 to H112 are free) and the protocol lab has no switch: it runs only on the
   Owner's command on a worker.

## New rows
FU-3860 (the Owner's: the adapter's first run), FU-3861 (releases of several files, pending schemas, the listener's
share of the overhead), FU-3862 (found here, not changed: `composition_recorded` passes when the answer and the row
both lack a run id). FU-3863 to FU-3879 are free.

## Tests
- Round: 17 passed. `test_no_committed_credentials.py`: 2 passed.
- Neighbours, first two batches: 267 passed, 1 skipped, 6 failed. The two batches ran at the same time by mistake, against
  the one-command rule. The 6 were run again alone, here and on an untouched export of the base: the same 6 fail on both.
- Neighbours, third batch (15 files) with w1673: 170 passed, 1 skipped.
- Spine, 95 register guards by selection: 93 passed, 1 skipped, 1 failed (w1673, a real miss of this round: departure
  5; it passes now). THE FULL SPINE WAS NOT RUN: the lane runs it.
- `WORKSTATION_SPINE_PYC_WARM_CHILD=1` was set for these runs (it skips the bytecode warm-up only).

## Red before this round (left as they are)
All six need the processor sandbox's own namespace, which this run's sandbox refuses:
`bwrap: Creating new namespace failed: nesting depth or /proc/sys/user/max_*_namespaces exceeded (ENOSPC)`.
- `test_g10_mcp_outbound.py::test_w2904_hostile_servers_...`
- `test_g27_agents.py::test_w3010_an_agent_runs_only_in_the_box_...`
- `test_g27_agents.py::test_w3010_the_made_up_agent_never_tries_a_way_out_...`
- `test_g27_agents.py::test_w3010_the_made_up_agents_escape_scenario_exits_at_once_on_the_host`
- `test_g27_agents.py::test_w3322_the_snoop_and_every_escape_...`
- `test_g72_mcp_sandbox.py::test_fu2622_vitest_runs_inside_the_box_...`

## A slip for the coordinator
The temporary folder is shared between the lanes. This run wrote `blinds.py` there at 06:16 UTC on 24 December over a file of
that name made at 03:34, most likely lane G93's blinds script. Its contents are lost; a stub saying so stands in its place.
`msg` and `reg.py` there also have creation times before this run's last writes and may have been another lane's.
