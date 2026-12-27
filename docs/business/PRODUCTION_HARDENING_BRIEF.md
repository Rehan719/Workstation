# Production hardening brief — the outside help a production deployment would need

**DRAFT until the Owner ratifies it.** Written for plan item P5.7 (row FU-812). It scopes the work in separable parts,
so that each can be given to whoever is best placed to do it. Each part says what exists in this tree now, what
evidence would show the part done, and how to choose who does it. No supplier is named: a name enters only after it
has been checked against the criteria in the last section. Nothing here is legal advice, and nothing here deploys
anything. The deploy itself is plan item P4.5, and the switch is the Owner's.

## How to read this brief

- Every statement carries a label: [observed] is read from this tree on 2026-11-13; [inference] is reasoned from what was observed; [deferred] waits on a plan item or a decision; [owner decision] is the Owner's to make. [observed]
- A part is done when its evidence exists and a person other than its author has read it. A part is not done because a supplier says so. [inference]

## 1. Review

- The code is reviewed by its own suite on every push and pull request to main: `.github/workflows/spine.yml` runs the integration suite on Linux, the production build, a browser smoke and an import check, and runs the integration suite on Windows before each merge, in a run a session starts by hand (W1678, `docs/DEPLOYMENT.md`). [observed]
- Two instruments check the perimeter and the tree for private data: `scripts/auth_perimeter.py` lists every route and what guards it, and `scripts/privacy_check.py` searches the tree for private-kind text. `integration_tests/test_no_committed_credentials.py` fails on a committed key. [observed]
- No person outside this project has reviewed the code, its security or its data handling. [observed]
- Done looks like this: a written review of one stated commit, covering authentication, authorisation, input handling, the AI boundary and data at rest, where each finding becomes a register row and is closed or accepted by the Owner in writing. [inference]

## 2. Reproducible deployment

- `requirements.txt` is exported from the lock, and the lock is made from `pyproject.toml`, so CI and a deploy install the same versions (W906). A fresh environment built only from it ran the whole suite (W907). [observed]
- The production image serves the pages and carries the plan, the law corpus and the product catalogue. It was built from this tree and booted in a dry run under a 1 GiB memory cap (W1128, 2026-11-20; recorded in `docs/DEPLOYMENT.md`). The Google Cloud deploy is written step by step with no stored key, and its backup, restore and rollback were drilled on this machine (W1134, W1137, 2026-11-20; recorded in `docs/DEPLOYMENT.md`). Run again on an image with the logs folder on the data root, the drill found nothing written outside the data disk and `/tmp` (W1138, recorded in `docs/DEPLOYMENT.md`). HTTPS is the deploy's step 12, Caddy in front of the platform, drilled on this machine (W1140); it needs a domain, which the Owner registered on 2026-11-22 (FU-1289, closed in W1234), and the deploy itself is the Owner's. [observed]
- Done looks like this: an image built from a clean checkout of one commit serves `GET /health` and the pages, a dry run of the deploy steps in `docs/DEPLOYMENT.md` is recorded with its output, and a second person repeats it from the document alone. [inference]

## 3. Secrets and access

- Keys are read from the environment and never committed, and the suite fails on a committed credential. External AI providers stay off unless the Owner switches them on. [observed]
- Sign-in is built and off: switching it on is plan item P4.1, the Owner's. Until it is on, the deployment has no per-person access control. [observed]
- Done looks like this: every secret held in the host's own secret store and read at start, a rotation carried out once and recorded, administrator access limited to named people, and sign-in on with its suite green. [deferred]

## 4. Dependencies

- Every dependency is declared once, in `pyproject.toml`. The nineteen the Owner approved for removal are gone (W907), and so are the three more that nothing live reached, which the Owner ruled on 2026-11-19 should go (W1141), and the three database packages held for P4.4, which the Owner deferred on 2026-10-12 (W1147); `docs/DEPENDENCY_VERDICTS.md` gives each its verdict. [observed]
- No vulnerability scan has been run on the lock. [observed]
- Done looks like this: a scan of the lock with every finding triaged in writing (fixed, not reachable, or accepted by the Owner), repeated on each dependency change. [inference]

## 5. Backup and restore, demonstrated

- Every store is a file under one data root (`agentic_core/store_paths.py`). `scripts/backup_stores.py` writes one archive of the data root with a SHA-256 manifest, checks an archive against it, and restores into an empty folder, checking every file it wrote. Its guard runs that round trip in the suite on Linux and on the Windows CI job. [observed]
- The deploy takes a daily snapshot of the data disk, kept 14 days, and its restore is a step of its own (steps 5 and 9 of the Google Cloud deploy in `docs/DEPLOYMENT.md`, W1137, 2026-11-20). The restore was drilled on this machine with Docker: the records were copied whole onto a fresh volume in a timed run, every file byte-identical, and the release started on the copy read them back. No snapshot has been taken, since nothing is deployed, and the first restore from a real snapshot is the Owner's, at the deploy (row FU-1288). [observed]
- There is no database. Managed Postgres is plan item P4.4, which the Owner deferred on 2026-10-12 and recorded as a boundary until a measured need exists: the file store with its locks is what runs, and the packages held for it were removed (W1147). No migration or rollback is built, since no switch to a database is to be taken. [observed]
- Done looks like this: a backup taken on a schedule, a restore onto a clean machine timed and recorded, and the suite run against the restored data. A backup that has never been restored is not counted. [inference]

## 6. Monitoring and incident response

- Every route failure is recorded and shown on the Operations page (`GET /api/v1/operations/failures`), and the platform sends none to anyone. An outage reaches the Owner: since 2026-11-22 an uptime check from outside the release machine e-mails the Owner when `/health` fails, and it was driven once that day (FU-1095, closed in W1234). [observed]
- Done looks like this: the uptime check driven once (the service stopped, the alert received, the service started, the alert cleared), and a written incident procedure saying who is told, how and within what time, rehearsed once. [deferred]

## 7. Limits

- The app limits itself in three places: calls through the AI gateway (a governed rate: 20 a minute unless `GATEWAY_RPM` is set), sign-in attempts per name and per address, and external AI calls per hour. [observed] The work budget is off unless `WORKSTATION_WORK_BUDGET` is set to true: until then it reports what it would admit and enforces nothing (`agentic_core/molecular/work_budget.py`), and no deployment the tree configures sets it. [observed]
- The app's memory has been measured only on a round's machine, under the release machine's 1 GiB cap: 225 MiB at idle and 253 MiB after the dry run's probes (W1128, recorded in `docs/DEPLOYMENT.md`). Nothing has measured its response times, or its memory, on the machine it would run on. Since 2026-12-22 a run held to that machine's caps (1 GiB of memory and the e2-micro's sustained CPU share, on a round's machine, not the release machine) is kept in `docs/release_caps_2026-12-22.json` and read in `docs/DEPLOYMENT.md` (THE CAPPED RUN): the whole register's read is the heaviest route, and the platform refused work at 4 callers at once on it. That refusal is no longer the state: on 2026-12-26 the release image itself, held to the same caps on GitHub's runner (still not the release machine), refused none of up to 1,024 callers at once on that read once computed, the slowest waiting 63.3 s, with memory at most 653.5 MiB (`docs/release_caps_2026-12-26.json`; FU-3436). [observed]
- Done looks like this: a load test of stated shape against the target machine, with its peak memory, its slowest routes and the point where it refuses work, recorded with the commit it ran on. [inference]

## 8. Privacy and retention

- A learner's record can be exported (`GET /api/v1/qep/learner/{uid}/export`) and deleted (`DELETE /api/v1/qep/learner/{uid}`). A call to an external AI says what class of data it carries, and a legal matter never leaves (`agentic_core/ai/data_class.py`). [observed]
- Every store the platform writes under its data root is listed in `docs/RETENTION_REGISTER.json`, found by a walk of the code (`agentic_core/retention.py`) and held complete by a test: each entry says whether a made-up person's data reached it in a drive on made-up accounts, the fields where it appeared, and how an erasure treats it, erased by its key or kept by rule with the reason. [observed]
- No store has a stated retention period: every period in the register reads "not decided: the Owner's", as the Owner ruled on 2026-11-22 (plan item P4.2), until the solicitor's engagement answers (row FU-1817). [observed]
- A deletion request was driven end to end on made-up accounts and read back: an administrator's command over SSH (`agentic_core/auth/erase_person.py`) erases one person from every store the register marks erasable, keeps every entity record they own whole (the Owner's decision 19 of 2026-11-27), the ledger postings and the UEG chain, and reports what it kept and why, with no part of the person's name. No real person's data is held, and the command is not run on a real person before the Owner's instruction. [observed]
- A prompt sent to an external provider is beyond the platform's reach, and the erasure says so; one store's rows written by a deliverable's model call carry no owner, so an erasure by key does not reach them, and that is registered to be fixed. [observed]
- Done looks like this: a retention period for each store with its reason, a deletion request driven end to end and read back, and a record of processing the Owner has approved. [owner decision]

## 9. Rollback and shutdown

- `docs/DEPLOYMENT.md` has a rollback step: step 8 gives the machine the previous release's tag and runs its startup script again (W1134). The rollback was drilled on this machine with Docker: the previous release, started on the current release's records, read them, and the current release, started again, read them too (W1137, 2026-11-20). No rollback has been carried out on a running deployment, since nothing is deployed, and no shutdown step is written. [observed]
- Done looks like this: a return to the previous release carried out once on a running deployment, and a shutdown that keeps the data root carried out once, each recorded with the time it took. [inference]

## 10. Handover

- The working state of the project is written down: `docs/HANDOVER_W626.md` for the round discipline, the register of open rows, and the plan with its items. [observed]
- Done looks like this: a person who has not worked on the project deploys it from the documents alone, and every question they had to ask becomes a sentence in the documents. [inference]

## Choosing who does each part

- Independence: whoever reviews a part did not build it. The review in part 1 and the restore in part 5 are the two where this matters most. [inference]
- Evidence of the same work done before, read from the supplier's own published material and checked, not taken from a sales conversation. [inference]
- A written deliverable per part, against this brief's own "done looks like this", owned by the Owner. [inference]
- Data protection terms in place before any access to the data root, and access removed when the part is done. [owner decision]
- Which parts are bought and which are done in-house, and in what order, is the Owner's call. [owner decision]
