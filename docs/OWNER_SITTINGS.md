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
| 3 | The MCP protocol test runs (OD-M3, moved to Sitting 1 by the ruling) | FU-2396 (closed by W3402; the act is this line) | Make a throwaway folder outside the clone, create a venv there and install the official SDK into it (`pip install mcp`), never into the clone's own venv. From the clone run `<throwaway folder>/venv/bin/python scripts/mcp_conformance.py record` on Linux with bubblewrap 0.8 or later installed and the worker setting on (`WS_LOOP_WORKER=on WS_MACHINE_ROLE=worker` before the command; on the Windows laptop: inside WSL's Ubuntu, with a clone on the Linux file system and the throwaway folder's venv made there too; since G77 the record runs only inside the namespace box, so a native Windows run is refused and says so, and G85 holds these words to that refusal), then, in the clone's own venv, `python scripts/mcp_conformance.py check`. Delete the throwaway folder afterwards | `docs/MCP_CONFORMANCE.json`, written by the script itself (recorded by "the Owner's run (script)", folder paths, user name and machine name replaced by placeholders, the SDK's MIT notice copied in); commit that one file. Until then the plan says "not recorded (the Owner's step)" | 20 min (OD-M3) |
| 4 | Create the one signing key, held only on the Owner's laptop: it signs the Owner's release manifests, outside documents and the lab's requests. Free, with no outside account | FU-2453; FU-2685 (G09) | No command for it is in the tree yet. FU-2710 (P2.40, a round's, registered by W3402) builds the signature check and its key command; that round names the exact command. The cloud session confirms before the sitting that it has landed | The key's public half, pinned in the tree by a reviewed commit; the private key never leaves the laptop and is never typed into an AI session. Tell the cloud session the date it was made and where its backup is kept, by kind only | 15 min (estimate) |
| 5 | Install Docling (approved by the ruling; G25 needs it). SimPy and OR-Tools wait for G40 (it built their engine packs: act 7 below); statsmodels and Pint wait until after launch (FU-2522) | FU-2687 (G09); FU-2763 (G25) | Install Docling (CPU only, no OCR extra) into its own worker environment, its site folder under `WS_WORKER_ENVS` (`docling/site`), never into the product's venv, lock or image, and place its layout files in `WS_WORKER_ENVS/docling/data` (nothing is downloaded at first use). Then, with that environment importable, `python scripts/worker_lock.py write docling --modules docling,docling_core,docling_parse,docling_ibm_models --packages docling,docling-core,docling-parse,docling-ibm-models --for "OS-06 (W3015; P15.17), G25" --adapter agentic_core/lab/workers/docling_worker.py` (a lock with no adapter is refused: nothing would answer) and `python scripts/worker_lock.py check` (G09's script); then run the G25 guard's `test_w3015_` on made-up PDFs. Promoting Docling over the plain reader stays a separate person's act (POST /api/v1/ingest/adapter/compare, then /adapter/promote) | `locks/worker/docling.txt`, pinned from what is present (version and the sha256 of its installed RECORD); `poetry.lock` and `requirements.txt` stay byte-identical | 15 min (estimate) |
| 6 | Vendor the protocol schemas and install the protocol SDK environments (merged round G13, P17.2; decision C17: the libraries stay out of the product's lock) | FU-2768 (G13) | For each schema `python scripts/protocol_register.py check` lists as pending: copy the file out of the project's own repository at a pinned commit (`docs/PROTOCOL_REGISTER.json` names each repository by owner and name), read its sha256 there, then at your own terminal `python scripts/protocol_register.py vendor NS FILE --sha256 HEX --commit COMMIT --source-path PATH` (it refuses a file whose sha256 is not that one, a file that is not JSON and a file with a model-name shape). Install each SDK into its own worker site under `WS_WORKER_ENVS` (`a2a`, `agui`, `acp`, `a2ui`; the versions are the register's), never into the product's venv, lock or image, and rewrite `locks/worker/a2a.txt`, `agui.txt`, `acp.txt` and `a2ui.txt` with `scripts/worker_lock.py write` (as for Docling); then `python scripts/worker_lock.py check` and `python scripts/protocol_register.py check`. Never install the package index's `ap2` or `agentic-commerce-protocol` (both third-party; the register refuses them). `locks/worker/mcp_types.txt` waits for the 2026-12-15 MCP revision (MCP-F01, FU-2769) | The vendored files under `agentic_core/interop/schemas/` and their sha256, commit and date in `docs/PROTOCOL_REGISTER.json`; the four locks pinned from what is present; `poetry.lock` and `requirements.txt` byte-identical. Commit those. Until then every schema is pending and everything that needs one refuses | 15 min (the design's estimate) |
| 7 | Install SimPy and OR-Tools on the development worker (G40's engine packs: the ruling of 12 December has them wait for G40, so this is the first sitting after it; if G40 has not landed on int-base by then, this act moves to Sitting 2) | FU-2687 (G09; G40) | Install each into its own worker environment, its site folder under `WS_WORKER_ENVS` (`simpy/site`, `ortools/site`), never into the product's venv, lock or image. Then, with each importable from its site folder, `python scripts/worker_lock.py write simpy --modules simpy --packages simpy --for "OS-05 (W3014; P15.16), G40" --adapter agentic_core/lab/workers/simpy_worker.py` and `python scripts/worker_lock.py write ortools --modules ortools --packages ortools --for "OS-05 (W3014; P15.16), G40" --adapter agentic_core/lab/workers/ortools_worker.py`, then `python scripts/worker_lock.py check`; then run the G40 guard's `test_w3014_` (the packs' named cases). SymPy is not installed or locked here: it stays a product package that live code does not import (FU-604, FU-2688) | `locks/worker/simpy.txt` and `locks/worker/ortools.txt`, pinned from what is present (version and the sha256 of its installed RECORD); `poetry.lock` and `requirements.txt` stay byte-identical. Until then each pack's primary engine answers "not installed" | 15 min (estimate) |
| 8 | If the Owner chooses (optional: it downloads each service's own release onto the Owner's machine, and the ruling that nothing new is installed before build complete is the Owner's to apply to it; if not chosen, it waits for Sitting 2 or later and both switches stay off): start the two separate services once, on the Owner's own machine, and run their adapters live against them (merged round G39, P15.18: the CRM, Twenty, and the ERP, ERPNext; act 7 is G40's). Both stay separate services: nothing of either is installed into the clone, its venv, its lock or its image | FU-2845 (G39) | Follow "Act 8, step by step" below, exactly (Windows with Docker Desktop; merged round G68 made the steps runnable: a live-only credential, a made-up-record loader and the comparison against the recordings). In short: run each service from its own project's release in its own containers on the Owner's own machine, every published port bound to 127.0.0.1, with made-up details only; make its API credential in the service and set it, with `SERVICE_TWENTY=true` (or `SERVICE_ERPNEXT=true`), in one terminal only; load the fixture maker's made-up records with `python scripts/service_load.py load`; run `python -m pytest integration_tests/test_g39_products.py -k live_owner -s` with `G39_LIVE_SERVICE=twenty` (or `erpnext`), which compares every endpoint against the recording; then remove everything. Never put a real customer's or person's record into either service. Production use of either waits on the Owner's licence choice at release (OD-O4) | Nothing is committed but, if the Owner wishes, the date, the release run and the result by kind ("read whole", or the lines the live test printed: endpoints, status codes and field names only), which the cloud session writes into FU-2845; or, where a service read whole and the Owner chose to keep it, the run record and the recording the maker rewrote from it (step 13 or 25). The switches and credentials stay off and out of every committed file | 45 min (estimate) |
| 9 | At the next laptop sitting (the second part of this sitting): install the local transcriber (ruled on 2026-12-04 under the Owner's standing instruction, recorded by G55): whisper.cpp with an MIT-licensed base or small model file. It is heard only inside the namespace box, so it is installed where the box runs (the development worker; on Windows the voice stays "not installed") | FU-2914 (G55) | Install whisper.cpp's command-line program on the worker and keep the model file in a folder of the Owner's choosing outside the repository; set `WS_WHISPER_MODEL` to the model file's path on that machine only (never in a committed file). Then `GET /api/v1/describe/engines` reads the transcriber as installed, and the AI CEO chat's "Speak to the AI CEO" is heard there and nowhere else | Nothing is committed: tell the cloud session the date and the model's size (base or small) by kind, so it can close FU-2914 | 15 min (estimate) |

### Act 8, step by step (Windows, Docker Desktop; merged round G68)

Optional, as the row says. About 45 minutes for each service. The CRM needs about 10 GB free on C:. The ERP needs about
25 GB free (its image unpacks to about 10 GB more than it downloads) and more than 8 GB of memory: on the Owner's laptop
(7.7 GB of memory) it waits for another machine, or a cloud worker with Docker (FU-2962; the sitting of 21 Dec 2026
stopped its download at 1.67 GB free). Everything runs on the
Owner's own machine, from the services' own repositories, never inside the clone. `DIR` is the scratch folder outside
the repository; `CLONE` is the clone. Each service is named by its repository's owner and name, as the protocol
register does; the Owner opens its releases page from there. Only made-up details are typed anywhere: every address at
example.invalid. If a screen named here is called something else in the release you run, use the nearest one and tell
the cloud session afterwards (the steps are from memory, like the adapters).

The CRM (Twenty, repository twentyhq/twenty):

THE RETRY AFTER SITTING E (23 Dec 2026): the load worked (9 records) and the live test read "differs" only by fields
Twenty v2.74.0 answers and the recording lacked, `pageInfo.hasPreviousPage`, and the two cursors (recorded null, live
text). Merged round G78 made the recording carry them (made-up values; the kinds of the new fields are from memory, so
step 10 may still name one under "kinds differ": tell the cloud session those lines). Sitting E's step 12 removed the
containers, volumes, images and folder, so the next retry starts at step 1 (pull the clone first).

THE RETRY AFTER SITTING D (22 Dec 2026; done at sitting E, above): the Owner kept Twenty stopped, with its workspace empty (demo records
removed), so the retry needs only a new key (sitting D's key is not kept anywhere). In `DIR\twenty` run
`docker compose up -d` (step 5; up to three runs while the server starts), make a new key (step 7), then do steps 8
to 12. Steps 1 to 4 and 6 are done already; step 9's check must still print `twenty: empty`. Sitting D's load was
refused (400 to the first company: the release has no company "employees" or person "city" field, and a phone's
country is "GB", not "+44"); merged round G75 fixed the made-up records, so pull the clone first.

1. On the repository's releases page, choose the newest release whose tag is `twenty/v...` (for example
   `twenty/v2.74.0`); the page's "Latest" label can sit on an `sdk/v...` tag, which is not the server, so go by the tag.
   Call the version part (for example `v2.74.0`) RELEASE. From that release's source archive, copy only
   `packages/twenty-docker/docker-compose.yml` and `packages/twenty-docker/.env.example` into `DIR\twenty`, and rename
   `.env.example` to `.env`.
2. In `DIR\twenty\.env`: set `TAG=RELEASE` (the release's own image) and `SERVER_URL=http://127.0.0.1:3000`. The
   release's secret is `ENCRYPTION_KEY` (its `.env.example` calls `APP_SECRET` legacy; give it a value too). Make every
   secret fresh and random without printing it, in PowerShell in `DIR\twenty`:
   `function New-Secret { $b = New-Object byte[] 32; [Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($b); -join ($b | ForEach-Object { $_.ToString('x2') }) }`
   then
   `foreach ($k in 'ENCRYPTION_KEY','APP_SECRET','PG_DATABASE_PASSWORD') { (Get-Content .env) -replace "^#?\s*$k=.*", "$k=$(New-Secret)" | Set-Content .env }`
   and `(Select-String -Path .env -Pattern '^(ENCRYPTION_KEY|APP_SECRET|PG_DATABASE_PASSWORD)=.+').Count` must print
   3 (it counts the lines; it shows no value). Never open `.env` on screen while sharing it.
3. In `DIR\twenty\docker-compose.yml`: give every published port the loopback address, so `"3000:3000"` becomes
   `"127.0.0.1:3000:3000"`; do the same to any other `ports:` line (the database and Redis normally publish none).
4. In PowerShell, in `DIR\twenty`: `docker compose config --format json > resolved.json`, then
   `python CLONE\scripts\service_load.py ports resolved.json`. It must print `ports: ok`. If it names a port, fix that
   line and repeat this step; do not start anything until it says ok.
5. `docker compose up -d --wait --wait-timeout 600`: it returns when every service is healthy (some minutes). If it
   ends "dependency failed to start: container ... is unhealthy" while the server is still starting (the sitting of
   21 Dec 2026 saw this), wait a minute and run `docker compose up -d` once more: it starts the worker once the server
   is healthy. Sitting D (22 Dec 2026) needed up to three runs of `docker compose up -d` while the server started; a
   longer `--wait-timeout` (for example 1200) does the same in one run. `docker compose ps` must show every service
   running.
6. In the browser open `http://127.0.0.1:3000` and sign up with made-up details only: email
   `ardelo.mockridge@example.invalid`, a password of your own, name Ardelo Mockridge, workspace "Samplewood Joinery Ltd
   (made up)".
   The demo records, before step 9's check: a new workspace comes with demo people, companies and opportunities (5, 5
   and 6 in v2.74.0). In Opportunities (a board view only in v2.74.0: select its cards there), then Companies, then
   People, select them all and delete them (a delete in
   Twenty is soft: the records go to the deleted view, which the loader does not read). The loader refuses a service
   holding a record the fixture maker did not make, and its refusal says to do this step.
7. The API key: in v2.74.0 the page is Settings > Developers > API (in other releases APIs & Webhooks, or under
   Developers once Advanced mode is turned on at the foot of the Settings menu). Create an API key named `g68-live`
   with the shortest expiry offered (15 days in v2.74.0: choose it), and copy the key it shows once. It is never written down, saved to a file or pasted into an AI session.
8. Open a new PowerShell window: the one terminal for this service. `cd CLONE`, activate the clone's venv, then
   `$env:SERVICE_TWENTY = "true"` and
   `$env:SERVICE_TWENTY_KEY = [System.Net.NetworkCredential]::new("", (Read-Host -AsSecureString "Twenty API key")).Password`
   and paste the key at the prompt (nothing shows). Both live only in this window; never set them with `setx` or in
   the system settings.
9. `python scripts\service_load.py check twenty` must print `twenty: empty`; then
   `python scripts\service_load.py load twenty` prints `twenty: loaded; 9 record(s) written`. It writes only the fixture
   maker's made-up companies and people, only to 127.0.0.1, and refuses (writing nothing) if the service holds anything
   else (then do step 6's demo records and check again). Each company's domain is an https address under example.com
   (reserved for examples); every person's address stays at example.invalid. If the service refuses a write (a 4xx),
   the loader stops and prints the error answer's field names, its codes when they hold no value of the record, and a
   message only when it names a field the loader knows (from the request it sent or the service's profile) and holds
   no value of the record (the others are counted as withheld): tell the cloud session those lines.
10. `$env:G39_LIVE_SERVICE = "twenty"`, then
    `python -m pytest integration_tests\test_g39_products.py -k live_owner -s -p no:cacheprovider`. It reads each
    endpoint the adapter calls and prints `twenty: read whole`, or each difference from the recording (endpoint, status
    code, field name and kind; never a value).
11. Tell the cloud session the date, RELEASE and the printed lines, by kind only.
12. Removal, in the same window: `Remove-Item Env:SERVICE_TWENTY, Env:SERVICE_TWENTY_KEY, Env:G39_LIVE_SERVICE, Env:G39_LIVE_RECORD, Env:G39_LIVE_RELEASE -ErrorAction SilentlyContinue`,
    then close the window. The release's compose file says `restart: always`, so its four containers start again
    with Docker Desktop: before stopping them (here, or to keep Twenty stopped for a retry with `docker compose stop`),
    in `DIR\twenty` run `docker update --restart=no $(docker compose ps -aq)`. Then, in `DIR\twenty`:
    `docker compose down --volumes --rmi all`, then delete `DIR\twenty`.
13. Only if it read whole and the Owner wishes to keep it (before step 12): `$env:G39_LIVE_RECORD = "on"`,
    `$env:G39_LIVE_RELEASE = "RELEASE"`, run step 10 again, then `python integration_tests\fixtures\migration\make.py write`.
    The run record and the recording the maker rewrote from it (its basis becomes "read from live-twenty-RELEASE on
    the date") go on a branch for the cloud session; nothing else is committed. A recording's basis is never edited by
    hand.

The ERP (ERPNext, repository frappe/frappe_docker). It needs about 25 GB free on C: and more than 8 GB of memory, so
on the Owner's laptop it waits for another machine or a cloud worker with Docker (FU-2962):

14. On the repository's releases page, choose the latest release (RELEASE) and copy only its `pwd.yml` into
    `DIR\erpnext`.
15. In `DIR\erpnext\pwd.yml`: the frontend's published port `"8080:8080"` becomes `"127.0.0.1:8080:8080"`, and any
    other `ports:` line likewise; in the create-site command, replace the `--admin-password` value with
    `${ERP_ADMIN_PASSWORD:?set it in this terminal}`, so the file holds no password and compose refuses to start
    without it. In the PowerShell window of steps 16 and 17, type it once:
    `$env:ERP_ADMIN_PASSWORD = [System.Net.NetworkCredential]::new("", (Read-Host -AsSecureString "ERPNext admin password")).Password`
    (nothing shows; a password of your own, kept in your password manager).
16. In `DIR\erpnext`: `docker compose -f pwd.yml -p erpnext config --format json > resolved.json`, then
    `python CLONE\scripts\service_load.py ports resolved.json`: it must print `ports: ok` before anything starts.
17. `docker compose -f pwd.yml -p erpnext up -d`; wait until `docker compose -p erpnext ps -a` shows create-site exited
    (some minutes).
18. In the browser open `http://127.0.0.1:8080`, sign in as Administrator with the password of step 15, and complete
    the setup wizard with made-up details only: language English, country United Kingdom, time zone Europe/London,
    currency GBP; the user Corvane Synthwick, `corvane.synthwick@example.com`; the company exactly
    "Fixtureby Foods Ltd (made up)", abbreviation `FFL`, chart of accounts Standard, the financial year it offers. Add no
    customer, supplier or item when it offers.
19. The API key and secret: open the User list, then Administrator, then its API Access section, and press
    Generate Keys. It shows the API Secret once; the API Key is shown in that section. Neither is written down or pasted into an
    AI session.
20. A new PowerShell window, the one terminal for this service: `cd CLONE`, activate the venv,
    `$env:SERVICE_ERPNEXT = "true"` and
    `$env:SERVICE_ERPNEXT_TOKEN = [System.Net.NetworkCredential]::new("", (Read-Host -AsSecureString "ERPNext <api key>:<api secret>")).Password`,
    typing the key, a colon and the secret at the prompt.
21. `python scripts\service_load.py check erpnext --port 8080` must print `erpnext: empty` (it refuses if the company is
    not exactly the made-up one or the chart lacks an account its journals name); then
    `python scripts\service_load.py load erpnext --port 8080` prints `erpnext: loaded; 8 record(s) written` (four made-up
    customers, four journal entries, submitted).
22. `$env:G39_LIVE_SERVICE = "erpnext"`, `$env:G39_LIVE_PORT = "8080"`, then
    `python -m pytest integration_tests\test_g39_products.py -k live_owner -s -p no:cacheprovider`: `erpnext: read whole`
    or each difference.
23. Tell the cloud session the date, RELEASE and the printed lines, by kind only.
24. Removal: `Remove-Item Env:SERVICE_ERPNEXT, Env:SERVICE_ERPNEXT_TOKEN, Env:G39_LIVE_SERVICE, Env:G39_LIVE_PORT, Env:G39_LIVE_RECORD, Env:G39_LIVE_RELEASE, Env:ERP_ADMIN_PASSWORD -ErrorAction SilentlyContinue`
    (in the window of steps 16 and 17 too),
    close the window, then in `DIR\erpnext`: `docker compose -f pwd.yml -p erpnext down --volumes --rmi all`, and delete
    `DIR\erpnext`.
25. Keeping a run that read whole is as step 13, with `live-erpnext`.

ACT 8 WAS RUN IN CI ON 26 DEC 2026 (G151, W3491) AND IS NO LONGER ASKED OF THE OWNER: both services started, were loaded
with made-up records and read whole on GitHub's runner; docs/ci_live_runs_2026-12-26.json keeps each one's lines. The
steps above stay as the way to repeat it by hand.

ACT 8 IN CI (merged round G100, on the Owner's word of 23 Dec 2026, "act 8 in CI ok"; FU-2845, FU-2962). The same
act runs on a throwaway GitHub runner instead of the Owner's machine: `.github/workflows/act8_live.yml`, started by
hand only (never on a push or a pull request). It starts Twenty (twenty/v2.74.0) and then ERPNext (v16.63.0, from
frappe_docker v5.0.0+f16) from each release's own images, pinned by digest in `.github/act8/`, with the one published
port of each on 127.0.0.1 and no container able to reach beyond the runner; makes every password and the API
credential inside the job (random, masked, never printed, removed at the end); does steps 6 and 7 (Twenty's made-up
workspace, one API key, the demo records removed) and 18 and 19 (ERPNext's setup wizard with step 18's made-up
details, Generate Keys) through each service's own API with `scripts/act8_ci.py`; then runs steps 9 and 10 (21 and 22)
with the repository's own loader and live test, and says only their lines (endpoints, status codes, field names,
kinds and counts) in the job's summary. Everything is removed at the end. No repository secret and no outside account
is used; no artifact is kept. GitHub offers a run started by hand only once the workflow is on `main`; then
`gh workflow run act8_live.yml --ref main` (or Actions, "Act 8 live", Run workflow). The rows stay open until a green
run's summary is read: FU-2845 closes on "twenty: read whole" and "erpnext: read whole"; FU-2962 on the ERPNext half
reaching its live test; FU-2955 on both loads completing ("loaded; 9 record(s) written", "loaded; 8 record(s)
written") and both reading whole; FU-2957 on a run's report as its ACCEPT says. The ERPNext half is the one this
laptop could not hold (about 14 GB of disk on the runner after its toolchains are removed; the summary says the
runner's disk and memory and warns when short). Steps 13 and 25 (keeping a run record) stay the Owner's, at a laptop.

Last, if the Owner wishes the disk back: Docker Desktop, Troubleshoot, Clean / Purge data.

A tip from sitting E (23 Dec 2026): removing the images did not shrink Docker's own disk file (still 5.39 GB; C: had
14.05 GB free before and 13.90 GB after). The file is compacted only by Docker Desktop's own clean-up (Troubleshoot,
Clean / Purge data, above), which removes every image, container and volume Docker holds; do it only when nothing
in Docker is wanted.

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
| 6 | Vendor the three protocol schemas the register's new forms take (merged round G85; the Owner's ruling of 23 Dec 2026, decision sheet A4, for MCP) | FU-2768, FU-2866, FU-2867, FU-2869 | Copy each file out of its project's own repository at the pinned commit into a folder outside the clone, read its sha256 there, then at your own terminal in the clone's venv. MCP: `python scripts/protocol_register.py vendor MCP <folder>/schema.json --sha256 ef70b61f99b6d2e5e3b46863822eab08dff6a45bedc7a08914e0e5b133f40203 --commit 5f5440bb26a62e2cf3440b92da5a667efa03b267 --source-path schema/2026-07-28/schema.json` (the file is schema/2026-07-28/schema.json at tag 2026-07-28 of modelcontextprotocol/modelcontextprotocol; the command stores it with its example values that carry model-name shapes removed and refuses if any shape is left), then `python scripts/protocol_register.py check --upstream <folder>/schema.json`. A2A: `python scripts/protocol_register.py vendor A2A <folder>/a2a.proto --index 1 --sha256 HEX --commit COMMIT --source-path PATH` (the release's a2a.proto at tag v1.0.1; the command writes a2a_from_proto.json, generated from it. a2a.json is the published bundle you vendored at sitting G and stays the record: G93's landing, W3425; FU-2867 checks the generated schema against it). ACP_COMMERCE: the checkout bundle was vendored at sitting G as schema.json; the release's six other files (cart, delegate_authentication, delegate_payment, discount, extension, feed) are still to vendor: since merged round G160 by the one block below (The published schemas, one act), which replaces this step; one by one, each with `python scripts/protocol_register.py vendor ACP_COMMERCE FILE --add NAME --sha256 HEX --commit COMMIT --source-path PATH` from the bundle's commit, once a round declares the seven-file release on the row again (FU-2869; the row names the one file until then). Then `python scripts/protocol_register.py check`. Delete the folder outside the clone afterwards (the published MCP file is never committed) | The stored files under `agentic_core/interop/schemas/` (mcp, a2a, acp_commerce) and `docs/PROTOCOL_REGISTER.json` (for MCP both the published file's sha256 and the stored file's, and the pointers of what was removed); commit those. Until then each of the three stays pending and everything that needs it refuses | 20 min (estimate) |

### The published schemas, one act (merged round G160; FU-2869, FU-3449, FU-3450; about 5 minutes)

What it does: it stores the published files two protocols' records already declare, by path, commit and sha256: Agentic
Commerce's seven (their examples of a made-up person, with names, addresses and card numbers, removed) and
AP2's six with the seven small types they refer to. Any other byte is refused, and a refusal stores nothing of that release.
It does FU-3449's own command too, so that one need not be typed. It switches nothing on, and sends nothing but its one commit to your own branch. Until you run it those files read as pending and nothing uses them.

In a plain PowerShell window, not inside an AI session (the command refuses there), in the clone, with its venv active and
the branch up to date. If activating the venv is refused because running scripts is disabled, type
`Set-ExecutionPolicy -Scope Process RemoteSigned` first: it lasts for that window alone. The block itself is pasted, not a
script file, so no policy stops it. Paste it whole.
It needs your own branch, with nothing uncommitted and its copy on GitHub the same. It stops at the first step that fails, says
why in one sentence beginning "stopped:", and puts back what it had changed, so it can be run again.

```powershell
& {
  $ErrorActionPreference = "Stop"
  $t = Join-Path $env:TEMP ("schemas-" + [guid]::NewGuid().ToString("N"))
  $mine = "docs/PROTOCOL_REGISTER.json", "agentic_core/interop/schemas"
  $start = $null
  function ok($why) { if ($LASTEXITCODE -ne 0) { throw $why } }
  function get-at($name, $repo, $commit) {
    $d = Join-Path $t $name
    git init -q $d; ok "git could not make a folder for the download."
    git -C $d fetch -q --depth 1 "https://github.com/$repo" $commit; ok "the download from github.com/$repo failed."
    git -C $d checkout -q --detach FETCH_HEAD; ok "the download from github.com/$repo could not be opened."
  }
  try {
    if (-not (Test-Path "docs/PROTOCOL_REGISTER.json")) { throw "this is not the clone's own folder. Go to it first (cd)." }
    python -c "import agentic_core.interop.versions"; ok "the clone's venv is not active in this window."
    $branch = git rev-parse --abbrev-ref HEAD; ok "git could not read the branch."
    if ($branch -in "main", "main-l1fsqo", "int-base", "HEAD") { throw "the branch here is $branch, not your own. Switch to your own branch first." }
    $edited = git status --porcelain --untracked-files=no; ok "git could not read what has changed."
    $added = git status --porcelain -- $mine; ok "git could not read what has changed."
    if ($edited -or $added) { throw "there are changes here that are not committed. Commit them or put them back first." }
    git fetch -q; ok "GitHub could not be reached."
    $start = git rev-parse HEAD; ok "git could not read the last commit."
    $there = git rev-parse "@{u}"; ok "this branch has no copy on GitHub yet. Push it first (git push -u origin $branch)."
    if ($start -ne $there) { throw "this branch and its copy on GitHub differ. Run git pull, then git push, first." }
    get-at "acp" "agentic-commerce-protocol/agentic-commerce-protocol" "17adf494cf8b4bcb41967a0386188b8103316d2f"
    get-at "ap2" "google-agentic-commerce/AP2" "b4587ac1d055888a73b4b21750973cffba961793"
    python scripts/protocol_register.py vendor-release ACP_COMMERCE (Join-Path $t "acp"); ok "the commerce files were refused."
    python scripts/protocol_register.py vendor-release AP2 (Join-Path $t "ap2"); ok "the AP2 files were refused."
    $up = "agentic_checkout", "cart", "delegate_authentication", "delegate_payment", "discount" | ForEach-Object { "--upstream"; Join-Path $t "acp/spec/2026-04-17/json-schema/schema.$_.json" }
    python scripts/protocol_register.py check @up; ok "the register's own check failed."
    $changed = git status --porcelain -- $mine; ok "git could not read what has changed."
    if ($changed) {
      git add -- $mine; ok "git could not add the files."
      git commit -q -m "Owner: the commerce release and the AP2 schemas vendored" -- $mine; ok "git could not commit the files."
      git push -q; ok "GitHub refused the push."
      Write-Host "done: the files are committed and pushed to $branch."
    } else { Write-Host "done: the files were already here, so there was nothing to commit." }
  } catch {
    $why = $_.Exception.Message; $bad = 0; $end = "Nothing was changed."
    if ($start) {
      git reset -q --soft $start; $bad += $LASTEXITCODE
      git restore -q --source $start --staged --worktree -- $mine; $bad += $LASTEXITCODE
      git clean -fdq -- "agentic_core/interop/schemas"; $bad += $LASTEXITCODE
      if ($bad -ne 0) { $end = "Putting it back failed too: show this window to the cloud session before anything else." }
    }
    Write-Host "stopped: $why $end"
  } finally { if (Test-Path $t) { Remove-Item -Recurse -Force $t } }
}
```

What you should see: five lines "removed ... example value(s)", twenty lines "vendored ...", then "ok - the compatibility
register is whole ... 0 pending", then "done: the files are committed and
pushed". Tell the cloud session it is done. What the landing does next: it closes the three
rows, reads the delegated payment token against its own file, and writes the census, the licence pack and the guides again. Tried by the building session as far as it may: the commands'
own code on a copy, with the real published files, and the refusal here; the PowerShell itself was not run
there. A guard runs it on Windows, in Windows PowerShell 5.1 and in PowerShell 7, on a made-up repository with made-up downloads
(test_g160_on_windows_); it first runs in the Windows run after this lands, so wait for that run to be green before you paste it.

## The Qur'an text file (P6.18, FU-2164; written by G167 on 26 December 2026; about 15 minutes, any day)

DONE on 26 December 2026 (G187): the file is in the tree and pinned, and the seven tests are changed. Nothing here is left
for you to run; the steps stay as the record of how it was done. What waits is a scholar's: how a verse 1 that opens with
the Basmala is named in a quote, and that this edition is the right one (FU-3540). Tanzil's answer is still awaited.
The file's notice also asks its users to look for a newer version at the publisher's site. Nothing on the platform does that
by itself: look there now and then in your browser. A newer version is a new file for you to choose, never a change to this one.

You chose this file on 4 December: Tanzil's Uthmani text, version 1.1 (`quran-uthmani.txt`, 1,396,684 bytes, 6,236 verse
lines and the publisher's notice, by that day's record). Your laptop session found it on 26 December, one copy, its
SHA-256 the recorded one. The command takes that exact file and no other, and only copies it: the original stays where it
is. Never type, paste or correct any of the text, and never open the file and save it: that can change it. If a step does
not go as written, stop there and tell the cloud session what you saw; nothing is lost by stopping.

1. In PowerShell, in the clone, with its venv active: `git status --short` must print nothing (if it prints a line, stop).
   `git fetch origin`
   `git switch -c quran-text-file origin/int-base`
   `Test-Path scripts\pin_quran_text.py` must say `True`. If it says `False`, the command has not landed yet: stop.
2. The file is in a folder of its own. Type this line as it is, double quotes included (PowerShell puts your own home
   folder in place of `$HOME`); the steps below use the short name it makes, so stay in this window:
   `$q = "$HOME\.workstation\datasets\quran-text\tanzil-uthmani-v1.1\quran-uthmani.txt"`
   `Test-Path $q` must say `True`. If it says `False`, stop; only if the file is really gone, see "If the file is gone".
3. Beside it is a note of where the file came from. Read it yourself, and tell the cloud session in your own words the
   date, the web address and which boxes were ticked for the download, or that the note does not say. A round writes that
   into docs/SOURCES.json and FU-2164. Leave out folder paths and names. Nothing is guessed here, and steps 4 to 7 do not
   wait for it.
4. `python scripts\pin_quran_text.py --check "$q"`
   It must say `this is the file the Owner chose, whole; nothing was written`.
   If it says `refused`, it lists the size, the number of verses, the line ends and whether the notice is there, and never a
   verse. Send those lines to the cloud session and stop. Never edit the file to make it pass.
5. Put it in:
   `python scripts\pin_quran_text.py "$q"`
   It must say `written unchanged to docs/quran/tanzil-uthmani-v1.1.txt and pinned`. If it says `refused`, stop.
   `git add docs/quran/tanzil-uthmani-v1.1.txt docs/SOURCES.json scripts/quran_content_scan.py`
   `git commit -m "The Qur'an text file the Owner chose on 4 December, pinned (FU-2164)"`
6. Check that git really holds the file: `git ls-files docs/quran` must print `docs/quran/tanzil-uthmani-v1.1.txt`. If it
   prints nothing, stop. Then check that git kept the same bytes. These two must print the same line of letters and digits:
   `git hash-object --no-filters "$q"`
   `git rev-parse HEAD:docs/quran/tanzil-uthmani-v1.1.txt`
   If they differ, do not push: stop.
7. `git push -u origin quran-text-file`, then tell the cloud session it is pushed. Do not merge it: its checks will be red,
   because seven tests (named on FU-2164) still expect no file. A round changes them, writes the guard that quotes the real file
   through a page's route, and lands it.

If the file is gone (the exception only): NOT CHECKED, the cloud session cannot open tanzil.net, so the names of the choices
here are from general knowledge of the page. In a browser open `https://tanzil.net/download/`. Quran text type: Uthmani.
Output file format: Text (with aya numbers), the one that writes each verse as surah number, bar, verse number, bar, text.
If either choice is not there under that name, or the page shows another version than 1.1, stop: do not pick the nearest
one. Boxes for pause marks and other signs: as your note says; if it does not say, as the page first shows them. Download,
set `$q` to the new file's path in double quotes, and go to step 4. A new download can be refused with nothing wrong in it
(the publisher may have changed its notice, or a box was ticked differently), and the command cannot tell that from a
changed verse. Then only your dated line can make the new one your file; a round enters its digest and says what differs,
in counts.

What the command checks: the file is byte for byte the one you recorded on 4 December (its SHA-256), so not one letter,
mark or line end differs; it holds 6,236 verses, each once; the publisher's notice is present. It then copies the same
bytes, enters the digest in two places, and reads the file back. If any of that fails, nothing is left written. It never
prints or records the folder the file came from.

What the file changes on the pages (G184): only the preview. You, the administrators, the review accounts and the
other accounts you made on this install (while public sign-up is off), and the one person on a machine with sign-in off, read
the Uthmani text from this file, word for word, with no other site asked for it. The file's digest is checked at each reading;
if it ever fails, the text is not shown and the page says why. Everybody else, and every child's account, reads one sentence in
its place: "The Arabic is here but is not shown until a scholar has confirmed this edition." No older copy and no other edition
stands in for it, on any page, in the search, in scoring or in the study notes. A learner's plan, review cards and record stay
theirs and still work: a due verse is reviewed from their own printed copy. That includes pages that showed a visitor an
older kept copy before. Chapter names, juz and page are not in the file: they come from copies already kept, or the page says
they are not here. The children's tools need their whole pack approved again, because where their text comes from has changed.

How it opens: run `python -m agentic_core.religious_domain.scholar_texts submit`, which puts one statement naming this file's
digest in the scholars' queue. A scholar on the roster, from their own account, can download the whole file there, with the
publisher's notice and terms in it, whether or not the pages show it to them yet; then they approve it or say no, and can come
back and say no later. From that day everybody
reads the text, each page says that a scholar confirmed the edition and when, and any other file closes it again. No AI, no
review account and no administrator's account can record it; on a machine with sign-in off you enter the scholar's own word, and
the page says it is attested, not verified.

How a screen draws it (FU-3541, FU-3621): one device drew a verse without its last letter, though the text behind it was right.
On 27 December 2026 you said yes to carrying the free font Scheherazade New, so the platform now draws verses with it. Wherever
a verse is drawn the page still says: "No scholar has yet looked at how this screen draws the letters and marks, so do not learn
or copy a verse from it without checking it against a printed copy." If the font does not load, the line says that the device may
not draw every letter or mark. The scholar reads the line above the decision, with one that says the file itself is confirmed, by
its fingerprint, and not what the screen shows. The same command puts a second question in the
scholars' queue, on the font file's own digest: whether the signs are drawn rightly (FU-3621). It is answered by itself: a yes to
it opens no text, and a yes to the file says nothing of the drawing.

What stays held afterwards: H23 (the study companion) and H34 (the AI quoting the Qur'an) both stay on, so no visitor sees
anything new. The command cannot say that the edition is the right one: a scholar still confirms it (FU-3540),
and approves the explanation sources, before any release. The text is used only as Tanzil allows: exact copies, credit to
the Tanzil Project with a link, its notice kept. Its licence page does not mention commercial use, its FAQ says "for
non-commercial purposes", and your question to Tanzil is not answered yet, so nothing that is sold may use the text until
it is.

## What the ruling of 12 December decided without a sitting

- FU-2641: a customer's emergency-access notice is always on and cannot be turned off; the Board's review window is 72
  hours. Building the always-on notice is a round's (FU-2711, P9.5).
- FU-2076: the Owner is the named safeguarding lead now (W3402 recorded it in the platform, by role); the act left is
  the lead's basic safeguarding training, after build complete and before invitations.
- FU-2208: fixed by W3402: a failed action in the avatar recirculation pre-flight reads as failed, never as repaired.
- FU-2620: not applicable: the Owner's laptop runs Windows; the namespace snoop runs in CI and the cloud.
- FU-2502 (the ruling of about 17:20 UTC): chromadb is removed from the dependencies (W3404); websockets and jsonschema
  are declared at the versions already locked. FU-2720 and FU-2716 were closed as already satisfied (W3403).
