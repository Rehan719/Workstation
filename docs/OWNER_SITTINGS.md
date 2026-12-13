# The Owner's two sittings: the checklists (W3402)

The Owner ruled on 2026-12-12, about 12:20 UK time, in the Owner's words "go with your recommendations" (OD-R6,
FU-2412, closed by W3402): two sittings at the Owner's own machine, about 2 hours each, with this checklist.

- **Sitting 1, about Tuesday 22 December**, before the SDK environments land on 24 December.
- **Sitting 2, about Friday 15 January**, at build complete, before the audit.

Every act below is the Owner's. No round or AI runs it, types its record or sees its secret. The commands are typed by
the Owner in a plain terminal at the Owner's own machine, not inside an AI session: several of them refuse a pipe or an
AI session on purpose. `DIR` stands for a scratch folder the Owner chooses outside the repository. Times are estimates
unless a ruling gave them. After each act, tell the cloud session what was done, by kind and date only (never a seed,
a key or a case), so it can close the act's row.

## Sitting 1, about Tuesday 22 December (about 2 hours)

The rows FU-2683, FU-2684, FU-2685 and FU-2687 came with merged round G09, which has since landed on int-base: the
rows are in the register and the lab commands below (`python -m agentic_core.lab run` and `env`,
`scripts/worker_lock.py`) are in the tree.

| # | Act | Row | What to run | What it records | About |
|---|-----|-----|-------------|-----------------|-------|
| 1 | The lab's calibration run E1, on the development worker only (never the release machine) | FU-2683 (G09) | `WS_LOOP_WORKER=on python -m agentic_core.lab run E1 --root DIR` | Its record, committed in place of `docs/lab_runs/E1.json`. The lab is called calibrated only if the baseline (the commit before W1761) lost an update in at least one trial and W1761 in none | 30 min (estimate) |
| 2 | The agent environments' live clean run, on the development worker, on the floor | FU-2684 (G09) | `python -m agentic_core.lab env all --root DIR` | Its record, every case with its denominator; an environment whose clean run fails becomes a register row naming it | 30 min (estimate) |
| 3 | The MCP protocol test runs (OD-M3, moved to Sitting 1 by the ruling) | FU-2396 (closed by W3402; the act is this line) | Make a throwaway folder outside the clone, create a venv there and install the official SDK into it (`pip install mcp`), never into the clone's own venv. From the clone run `<throwaway folder>/venv/bin/python scripts/mcp_conformance.py record` (on Windows `<throwaway folder>\venv\Scripts\python.exe scripts\mcp_conformance.py record`), then, in the clone's own venv, `python scripts/mcp_conformance.py check`. Delete the throwaway folder afterwards | `docs/MCP_CONFORMANCE.json`, written by the script itself (recorded by "the Owner's run (script)", folder paths, user name and machine name replaced by placeholders, the SDK's MIT notice copied in); commit that one file. Until then the plan says "not recorded (the Owner's step)" | 20 min (OD-M3) |
| 4 | Create the one signing key, held only on the Owner's laptop: it signs the Owner's release manifests, outside documents and the lab's requests. Free, with no outside account | FU-2453; FU-2685 (G09) | No command for it is in the tree yet. FU-2710 (P2.40, a round's, registered by W3402) builds the signature check and its key command; that round names the exact command. The cloud session confirms before the sitting that it has landed | The key's public half, pinned in the tree by a reviewed commit; the private key never leaves the laptop and is never typed into an AI session. Tell the cloud session the date it was made and where its backup is kept, by kind only | 15 min (estimate) |
| 5 | Install Docling (approved by the ruling; G25 needs it). SimPy and OR-Tools wait for G40; statsmodels and Pint wait until after launch (FU-2522) | FU-2687 (G09); FU-2763 (G25) | Install Docling (CPU only, no OCR extra) into its own worker environment, its site folder under `WS_WORKER_ENVS` (`docling/site`), never into the product's venv, lock or image, and place its layout files in `WS_WORKER_ENVS/docling/data` (nothing is downloaded at first use). Then, with that environment importable, `python scripts/worker_lock.py write docling --modules docling,docling_core,docling_parse,docling_ibm_models --packages docling,docling-core,docling-parse,docling-ibm-models --for "OS-06 (W3015; P15.17), G25" --adapter agentic_core/lab/workers/docling_worker.py` (a lock with no adapter is refused: nothing would answer) and `python scripts/worker_lock.py check` (G09's script); then run the G25 guard's `test_w3015_` on made-up PDFs. Promoting Docling over the plain reader stays a separate person's act (POST /api/v1/ingest/adapter/compare, then /adapter/promote) | `locks/worker/docling.txt`, pinned from what is present (version and the sha256 of its installed RECORD); `poetry.lock` and `requirements.txt` stay byte-identical | 15 min (estimate) |

Not on the ruling's list for Sitting 1, and unchanged by it: the dependency check and capability search of the local
notes' step 5 (G04), `docs/RESUME_ON_MY_MACHINE.md`.

## Sitting 2, about Friday 15 January, at build complete (about 2 hours)

Act 1 comes before act 2: the held-out replay case is sealed under the holdout commitment's seed.

| # | Act | Row | What to run | What it records | About |
|---|-----|-----|-------------|-----------------|-------|
| 1 | The holdout commitment the final audit is checked against (decision F2 of 11 Dec) | FU-2601 | At the Owner's own terminal: `python -m agentic_core.owner_records holdout new --k 1`. Keep the printed recovery sheet (the seed and the commitment's digest) in the Owner's password manager. Optionally write the review-cell case file and seal it with `python -m agentic_core.owner_records holdout seal-cases --cases CASES.json` | `docs/AUDIT_HOLDOUT_COMMITMENTS.json`, committed before the commit the audit measures. A lost seed only voids its commitment: make a new one | 15 min (estimate) |
| 2 | The replay's held-out case, written and sealed by the Owner | FU-2669 | Write one case of `docs/REPLAY_SET.json`'s shape with `"held_out": true`, a fixed defect the Owner chooses that no AI session was shown, in a file outside the repository. Then `python -m agentic_core.owner_records holdout seal-cases --purpose replay --cases FILE`, and on the development worker `python -m agentic_core.owner_records holdout replay --cases FILE.sealed --hypothesis H --baseline B --control C` | Only the case's digests in `docs/REPLAY_SET.json` (commit that); the replay prints its measures only. The plain file is removed by the command | 30 min (estimate) |
| 3 | The loop's first whole exercise, on the development worker | FU-2621 | After a replay run is on record: `python scripts/organism_exercise.py choose` (names the row and why); `python scripts/organism_exercise.py show <exercise id>` reads an exercise's record. The Owner decides its Change Control record (a HIGH code change); the second exercise (the reviewer's attack list) is a CRITICAL change the Owner decides | The exercise's record with every transition and its evidence; the Owner's dated decision on its Change Control record; the package is landed by the chain, not by the sitting; the second exercise's before and after measure, whichever way it moved | 30 min (estimate) |
| 4 | Whether CUS is cleared at Gate 4 | FU-2660 | Read `docs/instruments/CUS.json` and `docs/instruments/CUS_CLAIMS.json` whole. To clear it: `python scripts/instrument_record.py file CUS` (the HIGH filing; its approval clears nothing), then at the Owner's own terminal `python -m agentic_core.owner_records instrument-clearance release --instrument CUS --change <the change id>` with the two attestations. Or say it stays not cleared | The Owner's dated clearance record bound to the design record's digest and that filing; or the Owner's dated word that it stays not cleared. Default if nothing is said: not cleared | 20 min (estimate) |
| 5 | Three acts on the release machine: the daily local snapshot, the erasure journal's mirror, and the heartbeat-stop drill | FU-2541 | The switch `auto_ops_snapshot` (job kind `ops.snapshot`) on or left off; `ERASURE_JOURNAL_MIRROR` set on the release machine to a path off the data disk (or left unset, knowing a disk restore may lose the journal's newest lines); the heartbeat-stop drill of `docs/OPS_LIVE_DRILLS.md` section 2 (POST `/api/v1/heartbeat/stop`, read GET `/api/v1/ops/ready` every minute until stale, POST `/api/v1/heartbeat/start`, read until healthy) | The Owner's dated word on the switch and the mirror; the drill's measured minutes to stale and back to healthy, with the date, written into `docs/OPS_LIVE_DRILLS.md` | 25 min (estimate) |

## What the ruling of 12 December decided without a sitting

- FU-2641: a customer's emergency-access notice is always on and cannot be turned off; the Board's review window is 72
  hours. Building the always-on notice is a round's (FU-2711, P9.5).
- FU-2076: the Owner is the named safeguarding lead now (W3402 recorded it in the platform, by role); the act left is
  the lead's basic safeguarding training, after build complete and before invitations.
- FU-2208: fixed by W3402: a failed action in the avatar recirculation pre-flight reads as failed, never as repaired.
- FU-2620: not applicable: the Owner's laptop runs Windows; the namespace snoop runs in CI and the cloud.
- FU-2502 (the ruling of about 17:20 UTC): chromadb is removed from the dependencies (W3404); websockets and jsonschema
  are declared at the versions already locked. FU-2720 and FU-2716 were closed as already satisfied (W3403).
