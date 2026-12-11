# The release machine's two drills (W2115, P8.14; merged round G06)

Two drills cannot run in a sandbox: they need the release machine itself. Both are the Owner's, at the next deploy
sitting (the Owner's ruling MQ10 of 4 Dec 2026). Every other drill of docs/OPS_DRILLS.json runs in a tester sandbox
(`python scripts/ops_drill.py run --root R`, R made by `python scripts/tester_sandbox.py make`), and its times are the
figures that run measured, with its date and the machine's kind; none is a target.

## 1. The restore drill (FU-1288)

1. On the Owner's computer, with the SSH tunnel of docs/DEPLOYMENT.md step 7 open, note the platform's state: sign in,
   open the Operations page, note the latest incident's id and the readiness overall.
2. Follow docs/DEPLOYMENT.md step 9 onto a SCRATCH disk made from the latest daily snapshot (step 5): never the live
   disk's name until the scratch disk has been read.
3. Start the machine on the scratch disk. The platform's start replays the erasure journal before it serves; the log
   says "erasure journal: replayed: N journalled erasure(s) ...". If instead every request but /health answers 503
   naming the erasure journal, the replay did not finish whole (a journal line that is not whole, an erasure that
   stopped): nothing is served until it does. Mend what the log names on the machine (never by deleting a store), then
   run `python -m agentic_core.ops replay-journal`; the hold lifts when that replay finishes whole (review 2 of G06).
4. Read GET /api/v1/ops/ready: the stores read whole, both chains verify. Write down the time from the start command to
   the first ready answer, the date and the machine's kind. That is the measured figure; it is not a target.
5. Put the live disk back as step 9 says, and delete the scratch disk once read.

## 2. The heartbeat-stop drill (FU-2541)

1. Signed in as the administrator, POST /api/v1/heartbeat/stop.
2. Read GET /api/v1/ops/ready every minute: the heartbeat probe reads disabled, then stale after three intervals.
   Write down the minutes to "stale".
3. POST /api/v1/heartbeat/start (or restart the service). Read GET /api/v1/ops/ready until the heartbeat reads
   healthy, and write down the minutes.
4. The incident the stale probe opened (if ATS was not stopped) is moved by the Owner to resolved once the probe
   reads healthy: the recovered fact first, then the Owner's own confirmation.

At the same sitting (FU-2541): switch the job kind ops.snapshot on (its switch auto_ops_snapshot) if the Owner wants the
daily local snapshot, and set ERASURE_JOURNAL_MIRROR to a path off the data disk, so a restore of the whole disk cannot
take the journal's newest lines with it. A local snapshot is not a backup: it sits on the same disk.
