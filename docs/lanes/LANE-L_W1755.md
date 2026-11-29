# LANE-L W1755: each machine reads the settings its documents say it reads: the Owner's own install, set up as README and setup.ps1 say, is not read as a production deployment while every deployment the tree configures still is; the hardening brief and the deploy guide state each limit and switch as the code has them; and a script measures the release machine's caps for the Owner's next deploy (P4.5, P5.1)

Built in lane L (the Owner's local session) on branch `lane-l2`, after W1804 (82270749), first of round L-M21.
Nothing here edits the Owner's `.env` or any machine. No deployment file changed: production stays production.
AUTH_ENABLED, SELF_SERVE_SIGNUP_ENABLED, AI_ALLOW_EXTERNAL and REAL_MONEY_ENABLED are named in the documents and set
nowhere.

## Base and order
The brief wants this after W1693, W1696, W1701, W1710, W1711, W1712, W1742 and W1746.
- All are on int-base d353613d, this branch's base. on_a_production_machine (W1701) is read as it stands.
- int-base has since moved to eb093106 (its test_w1672 and test_w1673 base fixes). By the cloud's word this round is
  not rebased onto it.

## What it builds
1. THE OWN INSTALL.
   - setup.ps1 makes `.env` from `.env.example` with its one `ENVIRONMENT=` line set to `development`. It writes UTF-8
     with no byte-order mark, and an `.env` that already exists is never changed. The script stays ASCII.
   - `.env.example` keeps `ENVIRONMENT=production`, a server's safe default (the brief's first choice), and says above
     the line what each value means: production for a server, development for the Owner's own machine, and what does
     not run on a production machine (the Owner's archive and own fields, the matter's clerk, the sole-trader pack).
   - README's Run locally says to change the copied line by hand, and that setup.ps1 does it on Windows.
   - Every deployment the tree configures is still read as production by on_a_production_machine: the Dockerfile,
     both compose files and render.yaml. startup.sh sets no ENVIRONMENT over its image's.
2. THE DOCUMENTS AS THE CODE HAS THEM.
   - The hardening brief's limits line names three limits, the gateway's with its figure (20 a minute unless
     `GATEWAY_RPM`). It says the work budget is off unless `WORKSTATION_WORK_BUDGET` is set to true, and that no
     deployment the tree configures sets it.
   - docs/DEPLOYMENT.md gains a section, "The release machine's settings, as the code reads them (W1755)". The guide's
     one settings table is the Render deployment's (Backend (Render), step 2), and the release machine had none, so
     this is a list of its own in the guide's bullet shape.
     - It has twelve entries: ENVIRONMENT, AUTH_ENABLED, SELF_SERVE_SIGNUP_ENABLED, WORKSTATION_WORK_BUDGET,
       AI_ALLOW_EXTERNAL, the two key names, CORS_ORIGINS, the page origins and served hosts, SITE_HOSTS and
       SITE_VERIFICATION, FORWARDED_ALLOW_IPS, GATEWAY_RPM and DATA_DIR.
     - Each entry names the file that sets the setting (or that nothing sets it) and the code that reads it.
   - The review runs (pack 3's M21 addition, with the Owner's word of 2026-11-29). The guide types no context-length
     figure.
     - It says that a reviewer agent's run needs the local model's context to be at least as long as the figure the
       run states, and that a shorter context refuses the run and names `OLLAMA_CONTEXT_LENGTH`.
     - It points to where the figure is printed: the refusal (`_context_refusal`, review_cell.py) and each run's
       record (`runtime_context`, `needs`). The figure is counted by `longest_prompt` (care_reviewer.py) from the set
       as it stands, and E-M41's second part measures and writes each reviewer's figure when it lands.
     - `.env.example` says the same in three comment lines beside the Ollama settings, with no figure.
3. THE CAPS SCRIPT (FU-1861, not closed). scripts/release_caps_measure.py is run by the Owner over SSH on the release
   machine, or against any running container.
   - It asks seven read routes five times each, recording each route's times and each status. It reads the
     container's memory from `docker stats` after every request; the record keeps the peak.
   - It asks the slowest of them with 1, 2, 4, 8 and 16 callers at once, until a request is refused (429 or 503),
     fails or times out.
   - It writes one dated record at the path given, and nothing else.
   - It asks only GET routes. It posts nothing, changes no setting, and starts, stops or restarts no container. No
     address, host or credential goes into the record.
   - THE PACING, APART. The gateway's wait record (FU-1141's) is kept in the server's own process, and no route serves
     it. So a run over HTTP says the pacing was not read, in PACING_NOT_READ's words, and never reports it as nothing.
     Where `measure()` is called in the platform's own process, as the guard calls it, the caller passes the gateway's
     record as its `pacing` reader, and the record keeps it apart from the routes' times. The registered row below is
     for the route the HTTP run lacks.

## Rows it would close or register (the cloud registers and closes at integration, by title)
- Closes (registered by W1701's part 2, P5.1, medium): "A .env copied from .env.example, as README.md's Run locally
  and setup.ps1 make it, names ENVIRONMENT production, so the Owner's own install is read as a production deployment
  and refuses what runs on it only".
  - ACCEPT: the W1755 guard's L1 and L2 green, and its blinds B1 and B2 red.
  - Close note: W1755. The Owner's own `.env`, made before this round, still says production: the Owner changes the
    one line to `ENVIRONMENT=development` (below).
- Closes FU-1856 (P4.5, medium): "The hardening brief lists the work budget as a live limit, and the deploy guide names
  neither the work budget nor self-serve sign-up, nor what the release machine and its image set".
  - ACCEPT: the W1755 guard's L3 green, and its blinds B3, B4, B6 and B7 red.
  - Close note: W1755.
- Builds for and does not close FU-1861 (P4.5, medium): "Nothing has measured the platform under the release machine's
  caps: ...".
  - Its dated note: 2026-11-29, scripts/release_caps_measure.py is built and driven by the guard (L4) against the
    suite's client with a stand-in for docker stats. The row closes on the record of the Owner's own run at the next
    deploy (about 15 minutes over SSH). Until then it is an audit note.
- Registers (P4.5, low): "No route serves the AI gateway's wait record, so a caps run over HTTP reports the gateway's
  pacing as not read and cannot separate it from a route's time".
  - Files: agentic_core/ai/gateway.py (the wait record); scripts/release_caps_measure.py (its `pacing` reader).
  - ACCEPT: an administrator's read route serves the wait record; the script reads it over HTTP, and its record keeps
    the pacing apart from the routes' times.

## The Owner's step (said, never done here)
Your own `.env` was made before this round, so it still says `ENVIRONMENT=production`. Change that one line to
`ENVIRONMENT=development` yourself. On a production machine, your archive, your own fields, the matter's clerk and the
sole-trader pack do not run. Nothing in this round reads or edits your `.env`.

## Choices the brief left open, and how they are built
- `.env.example` keeps production (the brief's first choice), with both values explained above the line. A commented
  line would leave a hand copy with no ENVIRONMENT, and that is read as not production too (`on_a_production_machine`
  reads production or prod). So the safe default for a server stays written down.
- The set-up's step is run by the guard under pwsh when pwsh is present, with a text leg otherwise. It ran under pwsh
  here.
- The caps script's routes are seven read routes that answer without sign-in and write nothing. The census's heavier
  routes post, sign in or call a model, and the script must change nothing.

## The guard and the blinds
Guard: `integration_tests/test_lane_l_w1755.py::test_w1755_each_machine_reads_the_settings_its_documents_say_and_the_own_install_is_not_read_as_production`
(L1 to L4), with its own copy of the spine's `client` fixture.
- L1 runs setup.ps1's .env step under pwsh in a folder of the test's own. on_a_production_machine() with the .env it
  made answers False, and an .env already there is left as it was.
- L2 reads every deployment file the tree configures as production.
- L3 reads the guide's list against the code: each named setting is read by code, and each `--env` startup.sh passes
  is named. It also checks the brief's limits line, `.env.example` and README. The review runs' paragraph is held
  to type no figure: the Care figure is computed and looked for in four forms. It must point to where the figure is
  printed, and the refusal it points to is driven to print the figure and name `OLLAMA_CONTEXT_LENGTH`.
- L4 drives the caps script against the suite's client, with a stand-in for docker stats, and reads its source for
  any writer or request beyond its one record and GETs.

Blinds (`blinds_w1755.py` in the session's scratchpad): each plants one fault, runs the guard, and restores every
file's bytes. Every file's sha256 was checked equal afterwards, and the guard was green once restored. The brief's
five are B1 to B5. B0 and B6 to B12 are this round's own.

| Blind | What is planted | Guard |
|---|---|---|
| B0 | the five documents and the set-up as on W1804's commit, the caps script taken away (the base) | RED: the set-up writes production |
| B1 | the set-up writes production (L1) | RED: ('pwsh', 'production') |
| B2 | the image set to development (L2) | RED: the image is not production |
| B3 | SELF_SERVE_SIGNUP_ENABLED dropped from the guide (L3) | RED: the guide leaves it out |
| B4 | the work budget said again to be a live limit (L3) | RED: the brief lists it as a live limit |
| B5 | the caps script writes a file beside its record (L4) | RED: the script wrote another file |
| B6 | the guide names a setting no code reads (L3) | RED: a setting no code reads |
| B7 | startup.sh passes a setting the guide does not name (L3) | RED: a setting the guide does not name |
| B8 | the guide types a context figure again (L3) | RED: the guide types a context figure |
| B9 | the guide no longer names OLLAMA_CONTEXT_LENGTH (L3) | RED: it does not point to where the figure is printed |
| B10 | the refusal stops printing the figure (`_context_refusal`) (L3) | RED: the refusal lacks the figure |
| B11 | a care run's record stops keeping the figure (L3) | RED: the record no longer keeps it |
| B12 | `.env.example` types a context figure (L3) | RED: the example types a figure |

## Tests run (one at a time, each on a scratch store)
- The guard: 1 passed (red on the base, B0).
- The brief's neighbours and every reader of the files this round touches, by node id in the suite's order (86, with
  the guard). They include test_w1143_no_document, test_w499, test_w1701_, test_w1692_, test_w1198_, test_w1128_,
  test_w1202_, test_w1258_, test_w1693_ and test_w1696_.
  - 79 passed, 8 failed.
  - test_w919_fu742: it pinned the set-up's `Copy-Item ".env.example" ".env"` line, which W1755 replaces on purpose.
    It now reads the step's own read of `.env.example` and its write of `.env`. Rerun: passed.
  - test_w1130, test_w1501, test_w1696 and test_w1746 fail on a clean int-base worktree at d353613d too, with the
    same messages. The first three are register states: no Done line in the plan's status, FU-1887 done, P5.18
    done. test_w1746's measured count of page code files reads 194 there against the file's 192.
    - On this branch that count reads 197: W1803 and W1804's three panels. W1755 adds no page code.
    - eb093106 does not re-measure the facts file, so it is the cloud's at integration.
  - test_w1672, test_w1673 and test_w1675 are the reds already on int-base (LANE-L_W1803.md). By the cloud's word,
    the first two are fixed on eb093106 and the third is the Windows folder mode, not a product fault.
- After the guide's paragraph lost its figures (the Owner's word), the 44 readers of DEPLOYMENT.md and setup.ps1 were
  run again with the guard.
  - 40 passed, 5 failed: test_w1130, test_w1501, test_w1672 and test_w1696 (above), and the guard.
  - The guard had been collected with its new `.env.example` check before the note it reads was written. Rerun after
    the note: passed.
- The 15 readers of `.env.example`, after its note: 11 passed, 4 failed. All four are the reds already on int-base
  (test_w1501, test_w1673, test_w1675 and test_w1696, above).
- README.md: `scripts/readme_figures.py --check` ok (no route was added; 724 operations over 678 paths).

## Files
- Named by the brief and touched:
  - .env.example (the ENVIRONMENT explanation; the review runs' note);
  - setup.ps1 (ASCII and LF kept);
  - README.md (Run locally only; CRLF kept);
  - docs/DEPLOYMENT.md (the new section, before "Payments & money safety");
  - docs/business/PRODUCTION_HARDENING_BRIEF.md (the limits line);
  - scripts/release_caps_measure.py (new);
  - integration_tests/test_mvp_spine.py (test_w919's pin, dated).
- Read and not edited: Dockerfile, deploy/gcp/startup.sh, both compose files, render.yaml,
  agentic_core/api/sole_trader.py, agentic_core/config.py, agentic_core/api/review_cell.py and
  agentic_core/api/care_reviewer.py.

## Reviews
Two: security and release first (no deployment can be read as the own install; the script cannot change a machine),
then records (each sentence of the two documents against the code). They are not held in the lane; the cloud holds
them at integration.

## Open questions for the Owner (the brief's), as built
1. The local set-up writes development, and `.env.example` keeps production as a server's default with the choice
   explained. RECOMMENDED: yes, as built. Your own `.env` needs its one line changed by you (above).
2. The caps measurement is yours to run over SSH at the next deploy, about 15 minutes:
   `python scripts/release_caps_measure.py --base-url http://127.0.0.1:8000 --container workstation --out
   release_caps_<date>.json`. FU-1861 closes on its record. RECOMMENDED: yes; until then it is an audit note.
