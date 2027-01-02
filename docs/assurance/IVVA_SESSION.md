# The IVVA verification session (G119b, P18.12 part 2; FU-3207)

The Owner's decision 7 of 24 Dec 2026: IVVA asks for a separate verification session as a request the Owner starts.
It never starts one by itself, and a session never verifies work it built.

1. **The request.** The Owner starts an IVVA request (`POST /api/v1/ivva/start`, kind `request`). It names what to check
   (the registered checks or the slices), the exact commit (40 hexadecimal characters) and a packet of tracked files.
   The packet carries requirements and their ACCEPT clauses only. A packet that lists an answer file (a calibration's
   answer key or holdout) or a completion claim (builders' notes, blinds, reviews, the register, the plan's generated
   status, a fidelity run's verdicts) is refused. A trigger never files a request.
2. **Preparation.** The Owner's worker prepares the request on a development machine. It records the packet's digest
   and the digests of the sessions that built the work, read from the trailers of the commit and of the last commit
   to touch each packet file. Only digests are kept. If the request names the builder's session as its verifier, it
   is refused. If the builders cannot be read, no session may be recorded for it.
3. **The session.** The Owner starts a separate session on a read-only copy of the named commit. That session has no
   plan notes, reviews or builder notes, and only the request's packet. It runs the named checks, seals its record and
   returns the record's sha256 digest. The Owner then records the start
   (`python -m agentic_core.ivva.worker session-started <run> <session id>`). That record is refused when the session is
   one that built the work, and refused under an IVVA run, a service identity or a machine.
4. **The return.** The sealed record is taken back by its digest (`ivva.ingest`). Its class is kept only when its record
   kind may carry it. An outcome below E4 says "not independently verified". IVVA records evidence and decides nothing.
   A sealed counted run (E3), reproduction (E4) or calibration (E5) names its `pointer`, the audit's own record in the
   tree, and is taken back only when the evidence index would take that record.

## The audit's own runs (G120, P18.13)

G45's counted run, reproduction and calibration are IVVA's first counted use, run by the separate IVVA session. The
environments are in `docs/assurance/ENVIRONMENTS.json`: A is any working tree, B the tester sandbox a counted run is taken
on, C the reproducer's own fresh sandbox.

1. **Slices.** `python scripts/audit_census_partition.py CENSUS.json --surfaces` hands each slice with its requirements
   and their ACCEPT text. `python scripts/audit_auditors.py args --run RUN --date D --slices SLICES.json --into ARGS.json`
   (`--kit KIT` for a calibration, `--packet PACKET.json` for a reproduction) makes one run's arguments and shows none of
   them: nobody opens a kit to type them. A packet that would tell the assessor something is done is refused, there and in the workflow.
2. **The launcher's key, once, before the calibration.** In the coordinator's account,
   `python scripts/audit_auditors.py key` makes the pair on that machine and prints the public half and a digest. The Owner,
   on their own laptop and outside any AI session, runs
   `python -m agentic_core.owner_signing sign --key FOLDER/owner_signing_key.pem --digest DIGEST` and gives back the
   signature (128 hex digits); the Owner's own key never leaves the laptop. `{"key": ..., "signature": ...}` is then added
   to `launcher_keys` in `docs/assurance/ENVIRONMENTS.json`, by any commit: a key the Owner's pinned key did not sign counts
   for nothing. With none recorded, nothing is taken as E3, E4 or E5. The private half stays in the coordinator's data
   folder (mode 600), which is not in the auditors' box; the start refuses when they could read it. A machine that is replaced makes a new key, and the Owner signs that one too. It shows that the Owner accepted the
   key, and that a statement or a scan was not typed or changed by someone without it; not that the coordinator who holds it
   is honest.
3. **Environment and launch.** `python scripts/audit_calibration.py backend --into ROOT --configuration CONFIGURATION`
   makes the sandbox (`--kit KIT` for a calibration alone), a new one for each launch, ROOT and DIR in folders
   named R1, R2 and L1, L2 (the auditors are told both paths, so `prepare` takes no other name); then
   `python scripts/audit_auditors.py serve ROOT` (the sandbox's server in a
   root of its own: an auditor signed in as its administrator must not reach the repository through it), then
   `python scripts/audit_auditors.py prepare ROOT CONFIGURATION --into DIR --run counted|calibration|reproduction
   --args ARGS.json`. It takes launch-check's verdict inside the box the auditors will run in, measures the environment,
   signs `DIR/statement.json` and writes the auditors' limits. Sign-in stays on, as the product ships: the launcher makes
   throwaway accounts in this sandbox (an ordinary person, an entity's owner, an unrelated second owner, the
   administrator, a review account, and a made-up child where a slice covers children), each reached at a loopback address
   of its own that adds its sign-in. The auditors' prompt names them; the kept record holds them by digest. A holdout's run
   is launched as a calibration. Each launch is used once.
4. **Start.** `python scripts/audit_auditors.py start DIR --login FOLDER --claude FILE`: with no prompt given it asks for the
   launch's one workflow, which carries its own arguments (G200). It is a NEW session, never agents of the coordinator's own: those are
   the same process and user, nothing can be kept from them, and nothing of theirs counts. It runs in a root of its own
   (bubblewrap) that holds the system, the code copy read only and the launch: not the repository, the plants' header, the
   key, the passwords or another session's files. It gets a new environment (no key, token or proxy) and only Read, Grep,
   Glob, Bash and that one workflow; the guard refuses a call before it runs. FOLDER holds a Claude Code sign-in that a
   PERSON makes for it: a new folder is not signed in, and no session may pass its own on. On a machine without
   bubblewrap, use a separate account of the machine instead: serve and take launch-check there (`--launch LAUNCH.json`),
   give that account DIR to read and `DIR/agents` to write, and run `python3 -I DIR/guard.py start DIR/launch.json --login
   FOLDER` in it. The start says why when it refuses,
   and a refused start does not use the launch up, nor does a folder nobody is signed in in; one that began does.
   Pages: no page is built in the sandbox and an auditor has no browser and runs no test. That is the audit's method
   (P13.5's gate B: a page counts by citation, labelled E1, or by the browser smoke the repository already has): the
   prompt says so, and what only a browser could settle is reported as not measured, never as delivered.
5. **Close.** `python scripts/audit_auditors.py close DIR` when the session has ended: the accounts' door shut, the server
   stopped, the sandbox sealed, the passwords removed. It says closed only when nothing answers any more. A scan of a
   launch still open is not clean. The transcripts lie in FOLDER, under `projects`: after the scan the person who signed
   in there copies them out if they are kept, ends the sign-in (`claude auth logout`, with CLAUDE_CONFIG_DIR that folder)
   and deletes the folder. No tool here does it: the sign-in is theirs.
   **The record** is what Claude Code itself kept of the run, never what the session's answer says:
   `python scripts/audit_auditors.py record DIR --login FOLDER > RECORD.json`, which names the transcripts' folder too. It
   refuses when the run did not begin, did not end, was run twice or ran another script (G200).
6. **Scan.** Seal the record, then in the coordinator's account
   `python scripts/audit_auditors.py scan SEALED.json DIR TRANSCRIPTS_FOLDER > SCAN.json`. It is clean (exit 0) or says why
   not, and "not known" is not clean. Do this on the dry pass 0 first: it is where a kind of line this version of Claude
   Code writes and the scan does not know shows itself, before anything is counted. Keep the transcripts
   (`verify SCAN.json TRANSCRIPTS_FOLDER` says whether they still are what was scanned); never commit them.
7. **Join.** `python scripts/audit_completeness.py record FLOOR.json --environment floor DIR/statement.json --auditors
   floor SCAN.json ...`. A counted record rooted in a working tree is refused; one that states no environment B, or
   carries no clean scan, is never complete. A calibration's `score --write` and a holdout's `score` take
   `--auditors SCAN.json` too, and a calibration's `--launch DIR/launch-check.json`, the verdict `prepare` took in the box.
   A finding at a clean case is let off only when two readers, each alone in a sandbox of their own, and the run's refuter hold it
   true: `python scripts/audit_calibration.py alarms SEALED.json --kit KIT > ALARMS.json` is what both are given, and
   `score --judged READING READING` takes their answers. Each reader's sandbox is made without `--kit`, served as any other, and given
   its accounts by `python scripts/auditor_accounts.py open ROOT DIR`; `close ROOT DIR` ends it. Some rows of ALARMS.json are known to
   be false. The command prints how many and never which, and no reader is told. A reader who holds one true is not taken, and then nothing is let off (G210).
8. **Reproduce.** `python scripts/audit_reproduce.py packet RUN.json --into PACKET.json`, then steps 3 to 6 on a new sandbox
   with `--run reproduction` (its args: head, date and the packet), then
   `python scripts/audit_reproduce.py record RUN.json REPRO.json --environment DIR/statement.json
   --auditors SCAN.json`, both of the reproducer's own launch.
9. **Burn.** E5 waits for the Owner's own `holdout burn` command; IVVA and the coordinator never run it.
10. **Read in.** `python -m agentic_core.ivva.worker audit-intake` says what would be read, refused and invalidated;
   `--write` is the Owner's. Every slice has three assessors and one refuter over their three lists (G210). A slice of more than
   50 surfaces is examined in parts: each assessor's list is cut into calls of at most 50 surfaces, and the refuter's into calls of at most 80 findings, and they
   are joined, so the record still has three assessors. `seal` prints how many calls there were, and by assessor how many surfaces have no check, were not
   reached, or are said to be not the same with no finding there (G211). A finding of two places, unless it is a page and its route that disagree, is
   sent back to the auditor by the answer's own form, and nothing after the answer mends one. When every surface has its check, each assessor goes through its whole list once more
   for two or three reasons of its own and leaves a trace in each check; `seal` counts the surfaces with none. So each assessor's prompt has a digest of its own (G212).
   Each check also says where every figure the surface gives a person comes from, also of a surface that was not reached, whose source is read all the same, and a check
   with a field left out is sent back to the auditor; `seal` counts the surfaces with no word on their figures. The edition says, for each kit, how many calibration runs it took, how many did not pass, and how
   often the instructions, the kit and the scorer's rules were changed between them (G213), up to the audit's own launch (G214).
   A counted run waits
   until each of the eight kits has passed and is current, the latest run of a kit deciding (`python scripts/audit_calibration.py
   currency --ready`, a line for each). An edited prompt, slice, kit, sandbox recipe or native floor makes the calibration not
   current (`python scripts/audit_calibration.py currency`): the next counted run is refused and what rested on it is
   stale until a person calibrates again.

## Re-citing a guard's record (P18.13 clause 5)

Each assurance case cites the record of one guard, by that test's own text. A round that edits, renames or removes one of
those tests turns its case red ("its evidence record ... does not resolve"). After its blind is seen red again, the round:

1. `python scripts/evidence_index.py verify --by G## --write` appends the invalidation of the old record.
2. `python scripts/evidence_index.py add --record-kind guard --pointer integration_tests/FILE.py#TEST_NAME --class E2
   --says "WHAT IT HOLDS" --by G##` prints the new entry's id (`ev-...`).
3. Put that id in place of the old one in the case's evidence row of kind `record` in `docs/ASSURANCE_CASES.json`.
4. `python scripts/assurance_graph.py`, then `python scripts/assurance_graph.py --check`.

The index is a chain: when two branches each added entries, keep the landed branch's file and repeat steps 1 to 4 on it.
