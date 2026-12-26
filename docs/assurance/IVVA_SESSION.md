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
   and their ACCEPT text. A packet that would tell the assessor something is done is refused, there and in the workflow.
2. **The launcher's key, once, before the calibration.** In the coordinator's account,
   `python scripts/audit_auditors.py key` makes the pair on that machine and prints the public half and a digest. The Owner,
   on their own laptop and outside any AI session, runs
   `python -m agentic_core.owner_signing sign --key FOLDER/owner_signing_key.pem --digest DIGEST` and gives back the
   signature (128 hex digits); the Owner's own key never leaves the laptop. `{"key": ..., "signature": ...}` is then added
   to `launcher_keys` in `docs/assurance/ENVIRONMENTS.json`, by any commit: a key the Owner's pinned key did not sign counts
   for nothing. With none recorded, nothing is taken as E3, E4 or E5. The private half stays in the coordinator's data
   folder (mode 600), which the agents' account, a different user of the machine, may not read; the start refuses when it
   can. A machine that is replaced makes a new key, and the Owner signs that one too. It shows that the Owner accepted the
   key, and that a statement or a scan was not typed or changed by someone without it; not that the coordinator who holds it
   is honest.
3. **Environment and launch.** The sandbox is served in the agents' account, from a copy of `scripts/` and `agentic_core/`
   with no answer file in it (that account reads neither the repository nor, once it is closed, the sandbox's private
   header). `tester_sandbox.py serve` reads that header, so serve first; then give `ROOT.header` back to the coordinator's
   account (mode 700); then take launch-check's verdict in the agents' account. NOT SETTLED: `tester_sandbox.py` serves with
   sign-in on, while the workflow tells the auditors it is off and the guard lets no sign-in be sent, so nearly every route
   answers 401 (measured in review: 400 of 413). Settle how the auditors reach the routes before the dry pass 0; until then
   no run can exercise them. Then, in the coordinator's account,
   `python scripts/audit_auditors.py prepare ROOT CONFIGURATION LAUNCH.json --into DIR --base http://127.0.0.1:PORT
   --run counted|calibration|reproduction --args ARGS.json`. It measures the environment, signs `DIR/statement.json`
   and writes the auditors' limits. A holdout's run is launched as a calibration. Each launch is used once.
4. **Start.** In the account that runs the agents: `python3 -I DIR/guard.py start DIR/launch.json --login FOLDER --
   -p "Run the workflow at DIR/workflow.js with the args in DIR/args.json"`. The session gets a new environment (no key,
   token or proxy), the code copy as its folder, and only Read, Grep, Glob, Bash and that one workflow; the guard refuses
   a call before it runs. FOLDER holds the Claude Code sign-in, and that account writes it. An auditor
   cannot read it. When Claude Code is not in /usr/local/bin or /usr/bin, name its file with `--claude FILE`. The account
   reads DIR and writes only `DIR/agents`; the start refuses, saying why, when the guard's hook does not run there (the
   Python that prepared the launch must be one that account can run).
5. **Scan.** Seal the record, then in the coordinator's account
   `python scripts/audit_auditors.py scan SEALED.json DIR TRANSCRIPTS_FOLDER > SCAN.json`. It is clean (exit 0) or says why
   not, and "not known" is not clean. Do this on the dry pass 0 first: it is where a kind of line this version of Claude
   Code writes and the scan does not know shows itself, before anything is counted. Keep the transcripts
   (`verify SCAN.json TRANSCRIPTS_FOLDER` says whether they still are what was scanned); never commit them.
6. **Join.** `python scripts/audit_completeness.py record FLOOR.json --environment floor DIR/statement.json --auditors
   floor SCAN.json ...`. A counted record rooted in a working tree is refused; one that states no environment B, or
   carries no clean scan, is never complete. A calibration's `score --write` and a holdout's `score` take
   `--auditors SCAN.json` too.
7. **Reproduce.** `python scripts/audit_reproduce.py record RUN.json REPRO.json --environment DIR/statement.json
   --auditors SCAN.json`, both of the reproducer's own launch.
8. **Burn.** E5 waits for the Owner's own `holdout burn` command; IVVA and the coordinator never run it.
9. **Read in.** `python -m agentic_core.ivva.worker audit-intake` says what would be read, refused and invalidated;
   `--write` is the Owner's. An edited prompt, slice, kit, sandbox recipe or native floor makes the calibration not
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
