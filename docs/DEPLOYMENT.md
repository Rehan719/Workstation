# Deployment Runbook — Workstation IDBO

The architecture as configured: **FastAPI backend on Render** ([`render.yaml`](../render.yaml)). The Vite/React
frontend's Vercel deployment is **retired** (Owner, 2026-10-07; config archived), and **Google Cloud Platform**
with development / beta / release channels is the planned target (see "Frontend" below). CI ([`.github/workflows/spine.yml`](../.github/workflows/spine.yml))
boots the backend + runs the integration suite and builds the frontend on every push and pull request to `main`; the
suite on Windows runs before each merge, in a run a session starts by hand (see "Windows before each merge" below).

> Older guides under `_archive/docs/deployment/`, `_archive/docs/deployment_guide.md`, and `_archive/docs/DEPLOY_QEP.md` are kept
> for reference but this file is the current source of truth.

## AI posture — in-house-first (no external key required)

The platform runs on its **own native AI fabric** (`agentic_core/ai/native/`): an always-available
native structured-reasoning engine (the floor), plus a self-hosted local model (Ollama) when
present. **The backend boots and fully serves with no AI key at all.** External providers
(Anthropic/OpenAI) are *optional accelerants*, used only when `AI_ALLOW_EXTERNAL=true` **and** a key
is configured, and, for words a person typed, only when they ticked that request as OK to send. Provenance (`served_by`, `is_external`) is reported throughout, and the Operational
Excellence page (`/operations`) surfaces the in-house rate.

## The AI CEO on the release machine: its model and its records (the Owner's rulings of 2026-11-22)

The release machine holds no model, and its data disk starts empty, so the AI CEO chat (`/ceo`) has no model to
answer with and no record to be handed: it says that no AI model is connected, and its footer counts 0 directives
and 0 objectives (W1239). Two decisions were put to the Owner on 2026-11-22, each with a recommendation, and the
Owner answered in chat: "I want to go with your recommendations".

**The model (OWNER RULING 2026-11-22).** The AI CEO is to use an external small model, with the Owner's own key and
a spend cap the Owner sets at the provider. The chat is ready for it (W1239, W1241), and nothing that runs changes
until the Owner acts:
- The chat asks the gateway for an external model, and declares what it sends as `person_entered`: the question
  typed, with the Board's directives, the business plan and the plan's open items composed around it
  (`agentic_core/ai/data_class.py`). That class is not barred, so the class check lets the call go. A call that
  carries a record of the religion, care or education domain, or text the religious-content screen flags,
  declares nothing and stays on the platform whatever the switch says (W1239, the Owner's ruling 4 of 2026-11-27).
  The C-Suite meeting the chat calls, on a question that names a meeting or a debate, hands each of its six
  officers that question and no record; it declares nothing in the chat of an entity of those domains, or on a
  question the screen flags, as that chat's own call does, and each of its calls that may go out takes the class
  check and the hourly cap.
- A call that may go to an external model carries no recalled interaction. The chat recalls earlier interactions
  only while its call cannot go out (the switch off, no provider's key set, or nothing declared), since what it
  would recall was stored from earlier calls, those kept on the platform among them. Nor is such a call handed the
  C-Suite's minuted debate: the chat is handed it only while the switch is off or no provider's key is set, since
  the meeting log is one for every scope and every person, and holds the minutes of meetings kept on the platform.
- The gateway sends it to a provider only when the external-AI switch, `AI_ALLOW_EXTERNAL`, is on and that
  provider's key is set in the platform's environment. The switch is off by default, and nothing in this repository
  turns it on of itself: on the release machine the startup script turns it on only when the machine's own
  metadata does (W1258, below). Turning it on is the Owner's act, as setting the key, choosing the model and
  setting the spend cap at the provider are. This platform does not read the provider's cap; it keeps its own
  hourly cap on external calls (W869), which is not the Owner's spend cap.
- Since the Owner's ruling of 27 December 2026 ("Yes, tick each request", below) a message goes to the external model only
  when the person ticked that message as OK to send. A message with no tick is answered on the platform.
  The six officers of the C-Suite meeting are work the person did not see, so their calls stay on the platform.
- Until then the chat answers with its notice, and says the Owner has chosen this way.
- BUILT IN W1258: `deploy/gcp/startup.sh` turns the switch on, and passes the provider's key, only when the
  machine's own metadata turns the external model on and the key is read at boot from Secret Manager; otherwise
  the platform starts with the switch off. The key is kept out of the repository, the metadata and the logs, and
  step 13 of the Google Cloud deploy lists what the Owner sets.

**The records (OWNER RULING 2026-11-22).** The Board's directives and the workstation business plan held on the
Owner's machine are copied to the release machine's data disk. The startup script mounts that disk at
`/mnt/disks/data` and starts the platform with it as the container's `/app/data`, owned by the image's user, uid
1000 (step 7). The platform keeps the directives in `board_directives.json` and the business plan for the
workstation scope in `business_plans/workstation.json`, both under that folder. On the Owner's machine, from the
folder that holds the platform, where gcloud is signed in as the Owner:

```bash
gcloud compute scp data/board_directives.json data/business_plans/workstation.json workstation:/tmp/ \
    --zone=us-central1-a
gcloud compute ssh workstation --zone=us-central1-a
```

Then, in that SSH session on the release machine. A file the release machine already holds is kept beside the
copy first, so nothing it held is lost:

```bash
for f in board_directives.json business_plans/workstation.json; do
    [ -e "/mnt/disks/data/$f" ] && sudo cp -a "/mnt/disks/data/$f" "/mnt/disks/data/$f.before-copy"
done
sudo mkdir -p /mnt/disks/data/business_plans
sudo cp /tmp/board_directives.json /mnt/disks/data/board_directives.json
sudo cp /tmp/workstation.json /mnt/disks/data/business_plans/workstation.json
sudo chown 1000:1000 /mnt/disks/data/board_directives.json /mnt/disks/data/business_plans \
    /mnt/disks/data/business_plans/workstation.json
rm /tmp/board_directives.json /tmp/workstation.json
docker restart workstation
```

THE CHECK: open the AI CEO chat and ask anything. The chip under the reply reads "handed N directives · M
objectives", and N and M are the counts the same files give on the Owner's machine for the workstation scope,
where they were 0 and 0 before. The copy is in the next daily snapshot of the data disk (step 5). The `gcloud
compute scp` form is the one its own `--help` gives (an instance's file is named `INSTANCE:FILE`); Google's page
for it was not read in this round, and the copy is not yet driven on the release machine.

## Backend (Render)

1. Connect the repo; Render reads `render.yaml` (Blueprint) — Python web service,
   `pip install -r requirements.txt`, `uvicorn agentic_core.app_mvp:app`, health check `/health`.
2. Set env vars (most have safe defaults in `render.yaml`):

   | Var | Default | Notes |
   |-----|---------|-------|
   | `AI_ALLOW_EXTERNAL` | `false` | Keep `false` for pure in-house. Set `true` only to allow external accelerants. |
   | `ANTHROPIC_API_KEY` / `OPENAI_API_KEY` | unset | Optional. Only used when `AI_ALLOW_EXTERNAL=true`. OpenAI also enables avatar voice/vision. |
   | `OLLAMA_URL` | unset | Optional self-hosted model; absent → native floor. |
   | `OLLAMA_MODEL` | unset | The local model's runtime tag, named on this machine only; no default name is in code (W2507), so unset and with none promoted the native floor serves. The pool by slot: `GET /api/v1/native-ai/pool`. |
   | `AI_DISABLE_LOCAL` | unset | Set `1` to skip the local model and always use the native floor (fast/deterministic). |
   | `CORS_ORIGINS` | — | Your frontend origin(s), e.g. `https://<app>.vercel.app`. |
   | `AUTH_ENABLED` / `JWT_SECRET` / `ADMIN_PASSWORD` | `false` / auto / — | Set before a public launch. |
   | `DATA_DIR` | `data` | **All** persistent stores resolve through `config.data_path()` and honour `DATA_DIR` (locked by `test_data_dir_configurable`). Point it at a Render disk / mounted volume so data survives redeploys. Default (`data/`) is unchanged. |
   | `SOLE_TRADER_PACK_ENABLED` | off (unset) | The Owner's sole-trader pack (`/api/v1/sole-trader/...`, `docs/SOLE_TRADER_PACK.md`): read at each call, and on only when it holds the word true (case and spaces aside; `1`, `yes` and `on` are off), and then for the administrator alone, with sign-in on. With sign-in off on a production machine (`ENVIRONMENT` production or prod) the pack answers 404 whatever this says; on the Owner's own install with sign-in off it is not read. Set nowhere in this repository: by the Owner's ruling of 2026-11-28 (decision 11) the pack runs on the Owner's own install and is off on the public server unless the Owner turns it on. |
   | `OUTSIDE_SIGNIN_ENABLED` | off (unset) | G46 (P6.1 clause 2; hold H10): sign-in with an outside identity provider (`agentic_core/auth/outside_signin.py`), on only when it holds the word true and the provider's `OIDC_ISSUER`, `OIDC_CLIENT_ID`, `OIDC_CLIENT_SECRET`, `OIDC_AUTHORIZE_URL`, `OIDC_TOKEN_URL`, `OIDC_REDIRECT_URI` and `OIDC_PROVIDER_KEY_FILE` are all set AND the Owner's dated release of H10 is in its register row; never opened for a review account. Adults only; the provider receives sign-in alone. Set nowhere in this repository; any `OIDC_` setting makes the Owner's local preview refuse to start. |
   | `QEP_LAUNCH_ENABLED` | off (unset) | G46 (P6.12; hold H19): launch from an institution's learning platform (`POST /api/v1/qep/launch`, `agentic_core/integrations/lti_launch.py`), launch only (no grade passback, no learner data returned, no outbound call), on only when it holds the word true and hold H19 opens (the Owner's dated release, or one of the Owner's review accounts with a made-up institution). Each institution's launch registration is recorded by the Owner's command (`python -m agentic_core.religious_domain.institutions launch-key`). Set nowhere in this repository. |
   | `WORKSTATION_REGULATION` | off (unset) | G57 (P6.14 clause 3): the regulation (`agentic_core/regulation.py`). On only when it holds the word true: an entity's money cycle (virtual WST) keeps more in reserve in the circadian rest phases and while its liquidity is below the water cycle's stated setpoint (`docs/REGULATION_SETPOINTS.json`), each step recorded on the cycle, capped at 0.6. It never sets `WORKSTATION_WORK_BUDGET`, which stays the Owner's. Off, every cycle is as before. Set nowhere in this repository. |

3. **Payments are virtual/simulated by default and safe.** See the safety section below — do **not**
   set a live Stripe key.

## Docker / self-host (any container host) — COST-FREE by default

A production [`Dockerfile`](../Dockerfile) (+ [`.dockerignore`](../.dockerignore)) and
[`docker-compose.yml`](../docker-compose.yml) ship the **live backend, the pages it serves, and what its routes read**
(the pages are built inside the image; `_archive/`, the tests and every private folder are excluded; W1128).
In-house-first, file persistence on a local volume, no paid services:

```bash
docker compose up --build        # backend on :8000, persistent local volume — $0
```

The image runs `uvicorn agentic_core.app_mvp:app` as a non-root user with a `/health` healthcheck and
`DATA_DIR=/app/data` (mount a volume there for durable data). The app keeps its records in files and reads no
database: the Owner deferred managed Postgres (plan item P4.4) on 2026-10-12 until a measured need exists, so
the Postgres service kept commented in `docker-compose.yml` would hold nothing if started (W1147).

## Single-service option (backend serves the SPA)

If the frontend is **built** into `apps/workstation-superapp/dist`, the backend automatically serves it
from `/` (and falls back to the SPA shell for client routes), so the API + UI share one origin — handy
for the local dev preview and for a single-container deploy. **Fully optional**: when no `dist` exists
(CI, or the split deploy with the frontend on Vercel) the backend stays API-only and this is skipped.
`/api/*`, `/health`, and `/docs` always take precedence over the SPA fallback.

```
npm ci                                                 # at the repository root, from its one lock file
npm run build --workspace=apps/workstation-superapp    # produce dist/
uvicorn agentic_core.app_mvp:app --port 8000       # GET / now serves the app
```

## Cost summary (what is / isn't chargeable)

**$0 by default:** local/Docker run, in-house native AI + self-hosted Ollama, file persistence, Stripe
**test** mode. **Costs money only when YOU enable it on your own account:** hosting the backend
(Render/any host; on Google Cloud about $3.65 a month for the release machine's address, costed below), a
managed Postgres, an external AI key (per-token), Stripe **live** mode (real money +
fees). Nothing chargeable is triggered autonomously.

## Frontend — Vercel RETIRED; Google Cloud planned (Owner, 2026-10-07)

- **Vercel is retired.** The Vercel project still attached to the GitHub repo points at `src/qep_frontend`, a
  folder that no longer exists, which is why its check has failed on every commit since 2026-08-30. The repo's
  `vercel.json` is archived at `_archive/deployment/vercel/workstation-superapp.vercel.json`. **The Owner deleted the
  Vercel project on 2026-10-07**, so no further Vercel checks run. Optionally, remove the Vercel GitHub app from the
  repository as well (GitHub → Settings → Integrations).
- **Planned target: Google Cloud Platform (free tier)**, with three channels:
  - **development**: every push to the working branch;
  - **beta**: a tag or a `beta` branch;
  - **release**: `main` after a reviewed merge.

  The shape chosen and costed, with its steps, is "The Google Cloud deploy, step by step" below (W1134). The
  release channel runs on one free-tier machine with its records on a disk of their own, because the platform
  keeps its records as files and Cloud Run's storage volumes do not lock them; Cloud Run stays a candidate for
  development and beta. Deploys from GitHub sign in by Workload Identity Federation (no stored keys). The
  project and the deploy are the Owner's.
- Build: `npm ci` at the repository root, then `npm run build --workspace=apps/workstation-superapp` → `dist` (Vite).

## The dry run (P4.5), measured on 2026-11-20 (W1128)

OWNER RULING 2026-11-19: the dry run is taken now; nothing is deployed and no account is touched. The image was
built from this tree and booted on a round's machine, with the memory a free-tier machine has (a 1 GiB cap).

- What it carries: the pages, built in a stage of its own the way CI builds them; the plan and the register
  (`docs/`), the law corpus (`knowledge/`) and the product catalogue (`products/`), which routes read; and every
  private folder left out of the build context.
- What it installs: the pinned set without the GPU learning stack (torch, torchsde, triton and 18 CUDA libraries),
  because the first deploy runs the floor only; the three modules that use torch guard its import. No system
  package: every pin has a prebuilt wheel but docopt, which is pure Python.
- Built in 206 seconds; the image is 2.28 GB.
- Booted: healthy 8.3 seconds after it started, with 225 MiB of memory at idle and 253 MiB after the probes, under
  the 1 GiB cap. The tree's own boot, with torch loaded, measured 711 MB.
- Asked: `/` served the pages; `/health`, `/api/v1/plan`, `/api/v1/plan/followups`, `/api/v1/catalog/products`
  and `/api/v1/law/bundle` answered 200 from the files the image carries.
- Held since W1823 by the CI job `release-image` (its own workflow, `.github/workflows/release_image.yml`, "Release
  image"), on each pull request to `main` that touches the Dockerfile, a `startup.sh`, the requirements, `deploy/`
  or the CI files, and when started by hand: it builds this image and boots it with the same cap, no swap beyond it
  and the floor only, then asks these five routes and `/api/v1/care/tools`.
  Since W1742 a production machine answers the clerk's bundle route 404 (the legal matter is kept on the Owner's
  own install), so the job expects 404 there and 200 from the others (changed 2026-12-04).

How it was built here: this environment reaches the internet only through an egress proxy that re-signs TLS and
refuses the Debian package mirror. The image installs no system package, so the mirror is not needed; the two base
images were local copies that trust the proxy's certificate, and the build ran on the host network with the proxy
passed in. The Dockerfile is the one committed here, unchanged.

Found by the dry run: the legal matter's folder is set in `agentic_core/legal/matter.json` as a path on the
Owner's own Windows machine, so the image carries the path and `/api/v1/law/bundle` answers with it (FU-1282).

Closed by W1129: the folder is named on the machine that holds it, by `LEGAL_MATTER_FOLDER` in that machine's own
`.env`, which the image leaves out. The committed file names none, and the route answers with the folder's state
and the setting that named it, never its path.

Done since (FU-603): W1134 wrote the next section, with the secrets pattern with no stored keys, the records' disk
kept apart from the machine, the cost labels and the costs; W1137 made the backup a daily snapshot and drilled the
restore and the rollback on this machine. The project, the billing and the deploy itself stay the Owner's.

## The Google Cloud deploy, step by step (P4.5), read at Google's pages on 2026-11-20 (W1134)

OWNER RULING 2026-11-20: the exact Google Cloud deploy steps are written here. The project, its billing and the
deploy itself stay the Owner's. When this was written, nothing here had been run against a Google account; the
release machine has since been deployed, and steps 10 and 12 were done by 2026-11-22 (each says so).
Each command is copied from the
Google page its step names, in the form that page gives it. A value in capitals (PROJECT_ID, PROJECT_NUMBER,
BILLING_ACCOUNT, BUCKET_NAME, TAG and the like) is the Owner's to fill in. Where no page read here settles a point,
the step says so.

THE PAGES, each read on 2026-11-20 (in brackets, the date the page gives as last updated, or that it shows
none):
- [free] https://docs.cloud.google.com/free/docs/free-cloud-features (2026-11-13)
- [vm] https://docs.cloud.google.com/sdk/gcloud/reference/compute/instances/create (2026-11-10)
- [cos] https://docs.cloud.google.com/container-optimized-os/docs/how-to/create-configure-instance (2026-11-10)
- [cos-run] https://docs.cloud.google.com/container-optimized-os/docs/how-to/run-container-instance (2026-11-10)
- [containers] https://docs.cloud.google.com/compute/docs/containers (2026-11-10)
- [migrate] https://docs.cloud.google.com/compute/docs/containers/migrate-containers (2026-11-10)
- [startup] https://docs.cloud.google.com/compute/docs/instances/startup-scripts/linux (2026-11-10)
- [metadata] https://docs.cloud.google.com/compute/docs/metadata/querying-metadata (2026-11-10)
- [mount] https://docs.cloud.google.com/compute/docs/disks/format-mount-disk-linux (2026-11-10)
- [firewall] https://docs.cloud.google.com/firewall/docs/using-firewalls (2026-11-10)
- [registry] https://docs.cloud.google.com/artifact-registry/docs/docker/store-docker-container-images (2026-11-10)
- [registry-pricing] https://cloud.google.com/artifact-registry/pricing (no date shown)
- [network-pricing] https://cloud.google.com/vpc/network-pricing (no date shown)
- [run-volumes] https://docs.cloud.google.com/run/docs/configuring/services/cloud-storage-volume-mounts (2026-11-19)
- [snapshots] https://docs.cloud.google.com/compute/docs/disks/scheduled-snapshots (2026-11-10)
- [disk-pricing] https://cloud.google.com/compute/disks-image-pricing (no date shown)
- [disks-create] https://docs.cloud.google.com/sdk/gcloud/reference/compute/disks/create (2026-09-29)
- [detach-disk] https://docs.cloud.google.com/sdk/gcloud/reference/compute/instances/detach-disk (2026-05-27)
- [attach-disk] https://docs.cloud.google.com/sdk/gcloud/reference/compute/instances/attach-disk (2026-07-21)
- [vm-stop] https://docs.cloud.google.com/sdk/gcloud/reference/compute/instances/stop (2026-08-11)
- [vm-start] https://docs.cloud.google.com/sdk/gcloud/reference/compute/instances/start (2026-07-21)
- [budget-cli] https://docs.cloud.google.com/sdk/gcloud/reference/billing/budgets/create (2026-05-27)
- [budgets] https://docs.cloud.google.com/billing/docs/how-to/budgets (2026-11-10)
- [uptime] https://docs.cloud.google.com/monitoring/uptime-checks (2026-11-20)
- [wif] https://docs.cloud.google.com/iam/docs/workload-identity-federation-with-deployment-pipelines (2026-11-17)
- [static-promote] https://docs.cloud.google.com/vpc/docs/reserve-static-external-ip-address (2026-11-12)
- [managed-certs] https://docs.cloud.google.com/load-balancing/docs/ssl-certificates/google-managed-certs (2026-11-10)
- [cos-fs] https://docs.cloud.google.com/container-optimized-os/docs/concepts/disks-and-filesystem (2026-11-10)
- [caddy-image] https://hub.docker.com/_/caddy (2026-11-16)
- [caddy-https] https://raw.githubusercontent.com/caddyserver/website/master/src/docs/markdown/automatic-https.md (no date shown)
- [caddy-proxy] https://raw.githubusercontent.com/caddyserver/website/master/src/docs/markdown/quick-starts/reverse-proxy.md (no date shown)
- [caddy-headers] https://raw.githubusercontent.com/caddyserver/website/master/src/docs/markdown/caddyfile/directives/reverse_proxy.md (no date shown)
- [le-challenges] https://raw.githubusercontent.com/letsencrypt/website/main/content/en/docs/challenge-types.md (2026-02-12)
- [caddy-cli] https://raw.githubusercontent.com/caddyserver/website/master/src/docs/markdown/command-line.md (no date shown)
- [caddy-sites] https://raw.githubusercontent.com/caddyserver/website/master/src/docs/markdown/caddyfile/concepts.md (no date shown)
- [sm-enable] https://docs.cloud.google.com/secret-manager/docs/configuring-secret-manager (2026-11-12)
- [sm-create] https://docs.cloud.google.com/sdk/gcloud/reference/secrets/create (2026-07-28)
- [sm-grant] https://docs.cloud.google.com/sdk/gcloud/reference/secrets/add-iam-policy-binding (2026-05-27)
- [sm-roles] https://docs.cloud.google.com/secret-manager/docs/access-control (2026-11-10)
- [sm-access] https://docs.cloud.google.com/secret-manager/docs/reference/rest/v1/projects.secrets.versions/access (2025-05-14)
- [sm-payload] https://docs.cloud.google.com/secret-manager/docs/reference/rest/v1/SecretPayload (2025-05-14)
- [vm-token] https://docs.cloud.google.com/compute/docs/access/authenticate-workloads (2026-11-10)
- [vm-scopes] https://docs.cloud.google.com/compute/docs/instances/change-service-account (2026-11-10)
- [vm-sa] https://docs.cloud.google.com/sdk/gcloud/reference/compute/instances/set-service-account (2026-05-27)
- [sa-default] https://docs.cloud.google.com/compute/docs/access/service-accounts (2026-11-18)
- [sa-create] https://docs.cloud.google.com/sdk/gcloud/reference/iam/service-accounts/create (2026-05-27)
- [sa-users] https://docs.cloud.google.com/compute/docs/access/create-enable-service-accounts-for-instances (2026-11-10)
- [proj-iam] https://docs.cloud.google.com/sdk/gcloud/reference/projects/add-iam-policy-binding (2026-05-27)
- [ar-repo-iam] https://docs.cloud.google.com/sdk/gcloud/reference/artifacts/repositories/add-iam-policy-binding (2026-10-27)
- [ar-access] https://docs.cloud.google.com/artifact-registry/docs/access-control (2026-11-10)
- [logging-roles] https://docs.cloud.google.com/logging/docs/access-control (2026-11-25)
- [monitoring-roles] https://docs.cloud.google.com/monitoring/access-control (2026-11-23)
- [dcg] https://raw.githubusercontent.com/GoogleCloudPlatform/docker-credential-gcr/master/README.md (no date shown)
- [sa-wait] https://docs.cloud.google.com/iam/docs/service-accounts-create (2026-11-17)

[caddy-https], [caddy-proxy], [caddy-headers] and [le-challenges], for step 12 (W1140), are the sources
caddyserver.com and letsencrypt.org are built from, read there because this environment's network refuses both
sites; the image's page is Docker Hub's. The last two, for step 12's several names (W1250), were read the same way,
on 2026-11-27. [sm-enable] to [sa-wait], for step 13 (W1258), were read on 2026-11-27: Google's pages there, and the
credential helper's README from the source it is published from.

THE SHAPE, AND WHY
- One e2-micro machine in us-central1 runs the release channel. The free tier gives one non-preemptible e2-micro a
  month in us-west1, us-central1 or us-east1, and 30 GB-months of standard persistent disk [free].
- The platform keeps its records as files under DATA_DIR, so they live on a 20 GB disk of their own beside a 10 GB
  boot disk: 30 GB together, the free tier's whole allowance. The data disk is created with auto-delete=no, because
  a disk created with a machine is deleted with it by default [vm]; deleting or replacing the machine leaves the
  records where they are.
- Not Cloud Run for the release channel. A Cloud Storage volume there "does not provide concurrency control for
  multiple writes (file locking) to the same file": the last write wins and all previous writes are lost, and it is
  "not a fully POSIX-compliant file system" [run-volumes]. Cloud Run stays a candidate for a development or beta
  channel whose records may be lost.
- The machine runs Container-Optimized OS, from the image project cos-cloud [cos]. It starts the image with docker
  run from a startup script, because the container startup agent that once did that is deprecated [containers]; the
  script follows the migration page's own example [migrate].

WHAT IT COSTS, read at the pricing pages (the arithmetic is this round's, over a 730-hour month)
- The machine and its two disks: inside the free tier [free].
- The machine's public IPv4 address: $0.005 an hour on a standard machine, and the free tier covers one hour a
  month [network-pricing], so about $3.65 a month. It is this shape's one recurring charge.
- The registry: free up to 0.5 GiB a month, then $0.000136986 per GiB-hour, about $0.10 per GiB-month
  [registry-pricing]. The image is 2.28 GB as built (W1128) and the registry stores it compressed, so one image costs
  at most about $0.16 a month; the stored size is read from the repository after the first push.
- The daily snapshots of the data disk: standard snapshot storage is $0.05 per GB a month in us-central1, and a
  snapshot after the first holds only what changed [disk-pricing]. The records are small, so this is cents a month;
  the figure is read from the bill after the first week. While a restored disk and the old one both exist, the
  standard disk space past the free 30 GB-months is $0.000054795 per GiB-hour [disk-pricing].
- Data sent out: 1 GB a month is free from North America [free]. The rate after that was read on 2026-12-04 (W2201)
  and is in "Real time and media" below; the uptime check's own price was not read.
- In all, about $3.65 to $3.85 a month before data sent out and the snapshots' cents. The budget alert in step 1
  watches the bill.

**Real time and media (P9.2, W2201; read and measured on 2026-12-04).**
- The release machine's data sent out: 1 GB a month from North America to all region destinations (excluding China
  and Australia) is free [row: gcp-free-tier-data-out]. After it, Premium Tier (Google's default tier) charges $0.12
  per GiB, from 1 to 1,024 GiB a month, for data sent to North America or to Europe, in the table the pricing page
  served beside its region selector at Iowa (us-central1), where the release machine runs [row:
  gcp-network-pricing-data-out]. Whether the page's table is the one for every source region was not read.
- Today's one WebSocket, the vitals socket (/api/v154/ws/streams) (the agent hub's event stream and the answers
  streamed as server-sent events were not measured), measured in a test process on 2026-12-04
  with one listener (the test client; the message text counted in bytes as the server sent it, which the client
  reports with no frame): one message every 5 seconds (the loop's sleep in agentic_core/app_mvp.py); 291 bytes a
  message with sign-in off (measured); 451 bytes a message to a signed-in listener (measured; since W2200 it
  carries the listener's own counts and the sentence saying why no socket count is shown). One tab left open with
  sign-in off is sent 720 such messages an hour: 209,520 bytes an hour by the measured message size (measured
  figure, times 720), about 0.15 GB over a 730-hour month, inside the free 1 GB for up to six such tabs
  [row: gcp-free-tier-data-out]. A signed-in tab is sent 324,720 bytes an hour (the measured 451 bytes, times 720),
  about 0.24 GB over a 730-hour month, inside the free 1 GB for up to four such tabs (measured figure, times 720 and
  730) [row: gcp-free-tier-data-out]. Not counted: the WebSocket frame, TCP and TLS overhead, which no run here measured.
- The deferred development and beta channel, if it runs on Cloud Run: "a Cloud Run instance that has any open
  WebSocket connection is considered active, so CPU is allocated and the service is billed as instance-based
  billing" [row: gcp-cloud-run-websockets], where request-based billing charges only while an instance starts, shuts
  down or processes a request [row: gcp-cloud-run-pricing-billable-time]. A socket is a request there and is cut at
  the request timeout: 5 minutes by default, up to 60 minutes [row: gcp-cloud-run-request-timeout], so a page that
  holds the vitals socket open keeps an instance billed while it is open and must reconnect at least hourly.
- Media: no media relay or media server is hosted (P9.8; the Owner's answer of 4 Dec), so no media figure is stated
  here; a relay's bytes were not read.

THE STEPS, run from the Workstation folder with gcloud signed in as the Owner

The domain comes first: it "is bought before the first deploy" (P4.5, the Owner's ruling of 2026-11-21 as W1190
recorded it), and the machine is told it at step 12, together with sign-in (W1191).

**Step 1. A budget alert, before anything else** [budget-cli] [budgets]

```bash
gcloud billing budgets create --billing-account=BILLING_ACCOUNT --display-name="workstation" \
    --budget-amount=10USD --filter-projects=projects/PROJECT_ID \
    --threshold-rule=percent=0.50 --threshold-rule=percent=0.90 --threshold-rule=percent=1.00
```

The amount is the Owner's; 10 USD is about three times the bill above. An alert warns and stops nothing: "Setting an
alerts-only budget doesn't automatically cap Google Cloud or Google Maps Platform usage or spending" [budgets]. That
page points to a spend cap budget where a service supports one; the spend cap page was not read here.

**Step 2. Each service's API, once** [registry]

The registry page's first step is to enable its service's API in the project, if it is not already enabled; the
project's creator holds the permission to do so through the Owner role [registry]. Each service the steps use is
enabled the same way, once: Compute Engine, Artifact Registry, Cloud Storage, Cloud Monitoring and Cloud Billing's
budgets.

**Step 3. The registry, in the machine's region** [registry] [registry-pricing]

```bash
gcloud artifacts repositories create workstation --repository-format=docker \
    --location=us-central1 --description="Workstation images" --project=PROJECT_ID
gcloud auth configure-docker us-central1-docker.pkg.dev
```

The pricing page's own advice is to keep a repository in the region its machines run in, "so that there are no
cross-region data transfer costs" [registry-pricing].

**Step 4. Build the release and push it** [registry]

```bash
docker build --build-arg WORKSTATION_BUILD_COMMIT=$(git rev-parse HEAD) -t workstation:TAG .
docker tag workstation:TAG us-central1-docker.pkg.dev/PROJECT_ID/workstation/workstation:TAG
docker push us-central1-docker.pkg.dev/PROJECT_ID/workstation/workstation:TAG
```

The image is built from this tree's Dockerfile, as the dry run built it; the tag and the push are the page's. TAG is
the commit's short hash (`git rev-parse --short HEAD`), so a release names the code it carries, and every earlier
release stays in the repository to roll back to. G58 (FU-2452): the build argument WORKSTATION_BUILD_COMMIT gives the
image the full commit it is built from; the Owner's release manifest names nothing unless it names that commit and the
running configuration's fingerprint (`python -m agentic_core.owner_records release-manifest show` prints both). An
image built without it releases nothing (fail closed).

**The Owner's signing key (G58, FU-2710; the Owner's Sitting 1, FU-2453).** On the Owner's laptop only, outside any AI
session: `python -m agentic_core.owner_signing new-key --into FOLDER_OUTSIDE_THE_REPOSITORY` makes the one key (the
private half encrypted under a passphrase, never in the repository or on the platform machine) and prints its public
half, which is pinned in docs/OWNER_SIGNING_KEY.json by a reviewed commit. Each release manifest and outside document is
then signed there: the platform's command shows a digest, `python -m agentic_core.owner_signing sign --key KEY --digest
HEX` prints the signature, and it is typed back into the command. Until the key is pinned no manifest or document is
read, so nothing is released to the public.

**Step 5. The backup: a daily snapshot of the data disk, kept 14 days** [snapshots] [disk-pricing]

```bash
gcloud compute resource-policies create snapshot-schedule workstation-daily --region=us-central1 \
    --description="Workstation records, daily" --max-retention-days=14 --start-time=03:00 --daily-schedule \
    --on-source-disk-delete=keep-auto-snapshots --storage-location=us-central1
```

Google takes the snapshots; nothing runs on the machine and nothing holds a key. The page's daily example takes
its flags this way, starting at a UTC time, and keep-auto-snapshots keeps the snapshots if the disk itself is
deleted [snapshots]; its example stores them in the US multi-region, and us-central1 keeps them beside the disk at
the rate the pricing page gives for it [disk-pricing]. The schedule is attached to the data disk once step 7 has
made it. Each snapshot is taken while the platform runs; an application-consistent snapshot is on a page not read
here.

**Step 6. The firewall rule: ports 80 and 443, to the machine tagged workstation** [firewall] [migrate]

Run at step 12, just before the machine is given its domain (W1191): until then nothing needs it: the tunnel is
SSH, and while the rule does not exist the network admits neither port from outside.

```bash
gcloud compute firewall-rules create workstation-http --network=default --direction=ingress --action=allow \
    --target-tags=workstation --source-ranges=0.0.0.0/0 --rules=tcp:80,tcp:443
```

Container-Optimized OS denies incoming traffic by default, so the startup script opens the machine's own firewall
with the migration page's two rules [migrate]; this rule is what lets ports 80 and 443 in from outside, and the
network's other rules are unchanged. Ports 80 and 443 are answered once step 12 has given the machine its domain
and turned sign-in on.

**Step 7. The machine, its kept data disk and its startup script** [vm] [cos] [startup] [mount] [metadata] [cos-run]

```bash
gcloud compute instances create workstation --zone=us-central1-a --machine-type=e2-micro \
    --image-family=cos-stable --image-project=cos-cloud \
    --boot-disk-size=10GB --boot-disk-type=pd-standard \
    --create-disk=name=workstation-data,device-name=workstation-data,size=20GB,type=pd-standard,auto-delete=no \
    --metadata=image-tag=TAG --metadata-from-file=startup-script=deploy/gcp/startup.sh \
    --tags=workstation --labels=app=workstation,channel=release --deletion-protection
```

The flags are the reference's [vm]; an image family starts the machine from the family's latest image, and
cos-stable is the Container-Optimized OS family the OS's own page lists [cos]. `deploy/gcp/startup.sh` is committed
beside this file and keeps Unix line endings on every checkout (`.gitattributes`), since the machine runs it with
bash. Compute Engine runs it as root at every boot [startup]. It formats the data disk only if the disk is blank,
mounts it at /mnt/disks/data with the mount page's commands [mount], opens the host firewall, reads the project and
the image's tag from the machine's metadata server [metadata], signs the registry in with `docker-credential-gcr`,
which the OS carries [cos-run], and starts the platform with its records on the data disk, on the machine's own
127.0.0.1:8000 only: until step 12 the startup script publishes no public port (W1191). Its disk step was driven
in this round on disk images: a blank disk is formatted once, a formatted one is kept byte for byte, and a disk
holding anything else, a short one or a missing one is refused, untouched, and the platform is not started
(test_w1134). The labels are the cost labels: a budget can be narrowed to them with --filter-labels [budget-cli].
The pull needs Artifact Registry Reader on the repository and a scope that reads storage [ar-access], read in
W1258; step 13 gives the machine an account of its own holding that role. If the pull is refused, that grant is
what is missing. The script's output is read on the machine with
`sudo journalctl -u google-startup-scripts.service` [startup]. Then the data disk takes step 5's schedule
[snapshots]:

```bash
gcloud compute disks add-resource-policies workstation-data --resource-policies=workstation-daily \
    --zone=us-central1-a
```

UNTIL STEP 12 THE PLATFORM IS THE OWNER'S ALONE (W1191): without a domain the startup script publishes no public
port, so the platform is reached only over SSH from the Owner's own computer, signed in to gcloud. First a plain
SSH session, with no tunnel yet:

```bash
gcloud compute ssh workstation --zone=us-central1-a
```

THE SECRETS stay on the machine: never in the repository, the metadata, an environment variable left set or a log
(W1191). The password is never kept in a file of its own; the signing secret's own file is on the data disk.
- The secret that signs sign-in tokens is generated at the platform's first boot and kept on the data disk
  (`jwt_secret.key` under DATA_DIR, `agentic_core/auth/core.py`). Nothing sets it, and the snapshots of step 5
  keep it with the records.
- The first account, admin, is made with a random password no one is told. In that session, before sign-in is
  turned on, the Owner sets its password once:

```bash
sudo docker exec -it workstation python -m agentic_core.auth.set_password admin
```

  The password is read twice without being shown, refused when the two differ or it is shorter than 12
  characters, and only its hash is stored, in the users store on the data disk
  (`agentic_core/auth/set_password.py`). A users store that is not there, or cannot be read whole, is refused and
  left as it was. The login then no longer takes ADMIN_PASSWORD for admin, so that variable is never set on the
  machine.

SIGN-IN, RIGHT AFTER (recommended, W1191): sign-in is the Owner's switch, the machine's own metadata key
auth-enabled, and nothing that deploys the machine turns it on (P4.1). Turned on right after the password is set,
before any tunnel is opened, it holds through the tunnel as it will at step 12:

```bash
gcloud compute instances add-metadata workstation --zone=us-central1-a --metadata=auth-enabled=true
sudo google_metadata_script_runner startup
```

The first runs where gcloud is and the second in the SSH session, as in step 8; the script then starts the
platform with sign-in on, still on the machine's own 127.0.0.1:8000 only. This is earlier than P4.1's ruling of
2026-11-20, which has sign-in switched on once the domain and HTTPS are live, and the Owner accepted it on
2026-11-21 (P4.1): the Owner may sign in through the tunnel before the domain, and no one else signs in until
step 12. Through the tunnel the password crosses the internet only inside SSH.

THEN THE TUNNEL, for the browser:

```bash
gcloud compute ssh workstation --zone=us-central1-a -- -L 8800:127.0.0.1:8000
```

and then http://localhost:8800 in the browser, for as long as that session stays open. NOT READ HERE: gcloud's ssh
reference; the command hands ssh its own `-L`, which forwards the computer's port 8800 to the machine's
127.0.0.1:8000, after `--`. Port 8800, not 8000: the Owner's computer serves its own local platform on 8000
(`docker compose up`, above), and ssh opens the session even when it cannot take the port, so localhost:8000
would be the local platform and not the release machine's. While the tunnel is open and sign-in is off, anything
on the Owner's computer that opens the forwarded port acts as the platform's administrator. The setting the script
gives the platform here (CORS_ORIGINS) stops a page from another site reading the platform's ordinary answers; it
does not stop the page's request. Since W1202 the platform also refuses a write or a stream socket from a page of
any other origin, and any request whose host name is not localhost, 127.0.0.1 or the machine's domain, so a page in
the browser cannot act through the tunnel either, by a host name rebound to 127.0.0.1 on the Owner's computer
included. The script turns that check on with a setting the release machine alone is given: the tunnel's two origins
in WORKSTATION_PAGE_ORIGINS, http://localhost:8800 and http://127.0.0.1:8800, so the page works opened either way,
and behind the front the domain's, with the domain in WORKSTATION_SERVED_HOSTS. On every other machine, the Owner's
own local platform included, the same check runs as its local default since W1712 (FU-1855): a page of localhost,
127.0.0.1 or [::1], on any port, acts there, and a page of any other site does not; a program is served as before. A
page of another site cannot have the browser read the platform's API by an image or a fetch either. A link followed
from another site still opens, and its read still runs, though the page cannot read the answer; since W1712 no read
composes or writes (FU-1905): GET /api/v1/qep/adaptation/registry answers the registry and saves nothing, GET
/api/v1/intelligence/forecasts answers the stored forecast, which a POST composes, and GET /api/v1/cca/impact/CCA_ID
answers the change's stored assessment, which a POST to /api/v1/cca/CCA_ID/impact composes. A program on the computer
still acts, since it sends no Origin, which is why sign-in is turned on right after the password. With sign-in on,
every route except those docs/PUBLIC_ROUTES.json makes public on purpose acts only on a request that carries a
token, which a page from another site does not hold. A program can still send failed sign-ins, and five for one name
block that name's sign-in for up to 15 minutes (FU-1835). With sign-in on, the stream socket answers only a page
that offers a live sign-in's access token (W1712, FU-1896).

**Step 8. A release, and a rollback, are the same two commands** [startup] [vm]

```bash
gcloud compute instances add-metadata workstation --zone=us-central1-a --metadata=image-tag=TAG
sudo google_metadata_script_runner startup
```

The first runs where gcloud is and sets the tag the platform starts from. The second runs on the machine (SSH from
the console) and re-runs the startup script, the page's way to re-run one [startup]; the script pulls the image
first, and leaves the running platform as it was if the pull fails. A rollback is the same with the previous tag.
The page shows add-metadata with --metadata-from-file; the --metadata form is the one create takes [vm]. Drilled on
this machine (below).

**Step 9. A restore, from the latest snapshot** [vm-stop] [disks-create] [detach-disk] [attach-disk] [vm-start]

```bash
gcloud compute instances stop workstation --zone=us-central1-a
gcloud compute disks create workstation-data-restored --source-snapshot=SNAPSHOT --type=pd-standard \
    --zone=us-central1-a
gcloud compute instances detach-disk workstation --device-name=workstation-data --zone=us-central1-a
gcloud compute instances attach-disk workstation --disk=workstation-data-restored --device-name=workstation-data \
    --zone=us-central1-a
gcloud compute instances start workstation --zone=us-central1-a
```

The machine is stopped first: the detach reference warns that "detaching a disk without first unmounting it may
result in incomplete I/O operations and data corruption" [detach-disk]. SNAPSHOT is the latest of the schedule's,
and the disk made from it keeps the device name the startup script looks for, so at the next boot the script finds
its file system and keeps it. The old disk is deleted once the restored one has been read; until then the two
together are past the free 30 GB-months [disk-pricing]. Drilled on this machine (below).
At the first start on the restored disk the platform replays its erasure journal before it serves (W2114). The journal on that
disk is as old as the disk, so a person erased after the snapshot was taken is erased again only where the server setting
ERASURE_JOURNAL_MIRROR names a copy of the journal off the data disk (unset until the Owner sets it, FU-2541); without it
nothing on the disk tells who they were, and each has to be erased again by hand before anyone is let in. THE OWNER'S OWN RECORDS come back as old as the disk (W3528): a release,
clearance or sign-off withdrawn since the snapshot stands again, and nothing on a restored disk can tell. So before the
platform is opened to anyone, the Owner reads each kind (`python -m agentic_core.owner_records KIND show`) and withdraws
again what was withdrawn since. The platform's own snapshots, a business's bundle and
`scripts/backup_stores.py restore` never bring one back. EVERYONE ELSE'S NO is as old as the disk too (FU-3551,
`agentic_core/older_copies.py`): an account ended, a key revoked, a consent withdrawn or an approval returned since the
snapshot stands again, except what is kept off the disk (the erasure journal's mirror; the witness folder of the grants,
revocations and standing orders). So before the start run
`python -m agentic_core.auth.review_accounts close-child-mode`, which closes child mode to every child; ask each guardian, and
record each answer as `ask-guardians` of the same command shows (each answer opens or ends one child's account and no other);
then end again what was ended since. `scripts/backup_stores.py restore` leaves older copies beside the restored stores, under
names that hold `.from-backup-`. They may hold people erased since, no erasure reaches them, and nothing deletes them by itself.
Read what the restore printed: it gives each file's exact name and, where the live folder's erasure journal reads whole, how
many erased accounts each still names (never who). Open each, take only what is still needed, then delete the file; the archive
holds the same people, so delete it too once it is not needed. A store put back from one of the platform's own snapshots leaves the
live one beside it in the same way, under a name that holds `.before-restore-`: read it, then delete it. It is the only copy of
what was replaced, so the platform never deletes it, at 7 days or later. The platform's own snapshots are each kept 7 days, and at most
seven at once: one past its days is removed at the server's start or within about an hour while its heartbeat runs, whether or not a
new one is taken, and never while the server is off. After more than 3 days off, or a clock that was set, none is removed for its
age for a day, so set a wrong clock right within that day. With the daily snapshot off none is left after 7 days, and a damaged store
is then recovered only from a backup: the disk's snapshot (step 5), or an archive of `scripts/backup_stores.py`. The erasure's report
counts all of these. A restore of either kind also says of each book of money how
many later entries it lacks, or that it cannot be told. The restore drill and the heartbeat-stop drill for the release
machine, with their one-page runbook, are in docs/OPS_LIVE_DRILLS.md (FU-1288, FU-2541).

**Step 10. The uptime check and its alert, from outside the machine (FU-1095)** [uptime]

Set up once step 12 is done (W1191): until then the machine publishes no public port, so a check from outside
sees nothing. In the console: Monitoring, Uptime checks, Create uptime check; protocol HTTPS, resource type URL,
the domain as the host and /health as the path, since Caddy answers plain HTTP with a redirect. Then, in the
page's words: "To be notified when an uptime check fails, create an alerting policy and configure notification
channels for that policy"; the channel is the Owner's e-mail.
By default a notification is sent when at least two regions report the check failing for at least a minute [uptime].
Then the drill FU-1095 asks for, with the Owner watching: on the machine, `docker stop workstation`; see the e-mail
arrive; `docker start workstation`; see the alert clear.

SET UP AND DRIVEN, 2026-11-22 (FU-1095, closed W1234): the uptime check reads https://DOMAIN/health every five
minutes from five regions, with the certificate checked, and an alerting policy e-mails the Owner; both were set
up that day from the cloud session. The Owner drove the drill: the platform was stopped at 19:57:18 UTC, the alert
e-mail came at 20:10, the platform was started at 20:11:44, the e-mail that the alert had cleared came at 20:16,
and /health answered 200 after.

`docker stop workstation` in that drill ended the container with exit 137: it was killed when Docker's ten
seconds ran out, because the image's CMD ran uvicorn under `sh -c` and sh, as PID 1, passed the SIGTERM on to
nothing. Since W1235 the CMD execs uvicorn, so uvicorn is PID 1 and shuts down on SIGTERM. Not yet run on the
machine: at the next deploy, `docker stop workstation` should end with exit 0, within seconds (`docker inspect
--format '{{.State.ExitCode}}' workstation` says which). A request still running at ten seconds is still
killed.

ONE NAME CHECKED, REPORTED 2026-11-27 (W1262): the uptime check and its alert still read the .com alone; the UK
(.co.uk) domain, registered that day, has no check of its own. The front serves it only once W1250 is deployed and
its DNS has settled (step 12).

**Step 11. Later: deploys from GitHub, with no stored key** [wif]

The first deploys are run by the Owner by hand, signed in as the Owner. When a workflow deploys, it signs in through
a workload identity pool and holds no key:

```bash
gcloud iam workload-identity-pools create github --location="global" \
    --description="GitHub Actions" --display-name="GitHub Actions"
gcloud iam workload-identity-pools providers create-oidc workstation --location="global" \
    --workload-identity-pool="github" --issuer-uri="https://token.actions.githubusercontent.com/" \
    --attribute-mapping="google.subject=assertion.sub,attribute.repository_id=assertion.repository_id,attribute.ref=assertion.ref" \
    --attribute-condition="assertion.repository_id=='REPOSITORY_ID' && assertion.ref=='refs/heads/main'"
gcloud iam service-accounts add-iam-policy-binding SERVICE_ACCOUNT_EMAIL --role=roles/iam.workloadIdentityUser \
    --member="principalSet://iam.googleapis.com/projects/PROJECT_NUMBER/locations/global/workloadIdentityPools/github/attribute.repository_id/REPOSITORY_ID"
```

The condition names the repository by its number, not its name: the page warns that the name fields "increase the
chances of cybersquatting and typosquatting attacks" and says to use the numeric `*_id` fields, "which are unique and
can't be reused" [wif]. Only main, the release channel, may deploy. The workflow's job asks for `id-token: write` and
`contents: read`, and signs in with the step `uses: 'google-github-actions/auth@v1'`, given
`workload_identity_provider` and `service_account` [wif]. NOT READ HERE: the roles the deploying service account
needs, and whether a later version of that action is current.

**Step 12. HTTPS, before anyone signs in other than the Owner: a fixed address, the Owner's domain, and Caddy in front (FU-1284)**
[static-promote] [network-pricing] [caddy-https] [caddy-proxy] [caddy-headers] [caddy-image] [le-challenges]
[cos-fs] [managed-certs]

As steps 1 to 11 leave it, the machine publishes no public port: the platform listens on the machine's own
127.0.0.1 only, and the Owner reaches it through the SSH tunnel of step 7 (W1191). Nothing a person types crosses
the internet unencrypted, and but for the Owner, through that tunnel once step 7 has turned sign-in on (the
Owner's ruling of 2026-11-21, late evening), no person signs in (P4.1) until this step is done and the domain
answers over HTTPS. A publicly trusted certificate is for a domain: a host name qualifies only if it is "not an
IP address" [caddy-https]. The domain is the Owner's: it was registered on 2026-11-22 (FU-1289, closed W1234).
The UK (.co.uk) domain was registered on 2026-11-27 (W1262): what is set for it, and what is not yet, is at the end
of this step.

First the machine's address is made its own. The address step 7 gave the machine is ephemeral, and the domain must
keep pointing at it. Promoting it keeps it, and "does not cause Google Cloud to drop packets sent to the VM"
[static-promote]:

```bash
gcloud compute addresses create workstation-ip --addresses=EXTERNAL_IP --region=us-central1
```

EXTERNAL_IP is the machine's address, as the console's IP addresses page lists it, where the same promotion is a
menu item [static-promote]. The price does not change: a static or ephemeral address in use on a standard machine
is $0.005 an hour, and a static one is in use "whether the instance is running or stopped"; one reserved and
attached to nothing is $0.01 an hour [network-pricing].

Then, at the domain's DNS provider, an A record naming EXTERNAL_IP for each name the machine will serve: the domain
may be several names (W1250), and each needs its own A record pointing at this static address before Caddy can
obtain that name's certificate. Caddy obtains a certificate when
"your domain's A/AAAA records point to your server", "ports `80` and `443` are open externally" and its data
directory "is writeable and persistent" [caddy-https]. Create step 6's rule now: from here on Caddy needs both
ports, port 80 for the certificate's challenge.

Before the domain is set, the accounts are checked (W1191). GET /api/v1/auth/users lists them, admin-only once
sign-in is on; on the machine the same accounts are printed from the users store itself, each with its role and
the time it was made, never its password's hash, with no sign-in and nothing typed:

```bash
sudo docker exec workstation python -c "import json; [print(n, u.get('role'), u.get('created_at', '-')) for n, u in sorted(json.load(open('/app/data/users.json')).items())]"
```

It prints admin's line, and one for each account the Owner made. Any account the Owner did not make is a reason to
stop, and one made before sign-in was turned on is the kind to distrust: while sign-in was off, the tunnel's port
acted as the administrator for whatever reached it. Then the domain is not set. The data disk is restored from a
snapshot taken before that
account (step 9; the snapshots are daily, so on the first day there may be none), or, before any record matters,
the platform starts again on a blank data disk; and what reached the forwarded port is found before a tunnel is
opened again.

An account the Owner made and no longer wants is removed with a command, never by editing users.json by hand
(W1198). It is not for an account the Owner did not make: whatever made that one may have done more than make an
account, so the data disk is restored, as above. The command is run on the machine, NAME being the account's name:

```bash
sudo docker exec -it workstation python -m agentic_core.auth.remove_account NAME
```

It shows the account's role, when it was made and how many API keys it holds, and asks for the name again. It
removes the account only when the two names match. It refuses the admin account and a name the store does not hold.
It refuses a users store that is not there, cannot be read whole or holds no admin account. It takes the account and
its API keys out of the users store, and nothing else: the person's records in the platform's other stores are not
touched.

The account's sign-in tokens are refused from their next request. A sign-in token carries the account's id (W1198b),
so a token issued before the removal is refused by any account given the name later. Since W1711 a removed name is
refused to anyone else, in any case or spacing (the command records it beside the users store): the person's records
in the platform's other stores stay under that name. Only an administrator gives it back, to the same person, by
registering the account again with returning_person set, and the person's earlier records come back with it. Then the
accounts are checked again, as above. A users store the command refuses as not
read whole, unreadable or another user's is not edited. Since W1710 the platform's boot never writes over a users store
it cannot read: it leaves it as it is and says so (in its log and at GET /api/v1/auth/status), and with sign-in on
every sign-in is refused until the data disk is restored (step 9).

A person who has lost their password is recovered with a command on the machine (W1711), never by email:

```bash
sudo docker exec -it workstation python -m agentic_core.auth.recover_account NAME
```

It shows the account and asks for its name again; it refuses a name no account holds, the admin account (whose way is
set_password, as above), an invited account (invite it again), an account whose access was revoked and a users store
it cannot read whole. It ends every sign-in the account holds at once and prints, once, a single-use link: the
platform sends no email, and the Owner passes it on. The link works once, for 72 hours, and sets the password the
person chooses on the set-password page; the account's API keys are not touched.

An invited account whose access is to end, a reviewer's (W1672), is revoked in one step and kept: on the Accounts page,
with "Revoke access", or with a command on the machine:

```bash
sudo docker exec -it workstation python -m agentic_core.auth.revoke_access NAME
```

It shows the account as remove_account does and asks for the name again. From its write the account cannot sign in,
and every sign-in token and API key it held is refused from its next request. It refuses an administrator's account
and every store remove_account refuses. The account and its records stay, marked as a reviewer's; removing the account
itself is remove_account's.

The Owner's review accounts (W1950, the Owner's ruling of 2026-11-28): besides the admin account, which is not
changed, the Owner makes an adult learner's account and a made-up child's account with a command on the machine, and
signs in with each to see every feature built and held from the public as that kind of user would. Nothing is
released: every other account, and every visitor, sees the platform as before; no switch or default changes, and
REAL_MONEY_ENABLED stays off (money is seen in virtual WST).

```bash
sudo docker exec -it workstation python -m agentic_core.auth.review_accounts make-adult ADULT
sudo docker exec -it workstation python -m agentic_core.auth.review_accounts make-child CHILD --guardian ADULT
sudo docker exec -it workstation python -m agentic_core.auth.review_accounts list
sudo docker exec -it workstation python -m agentic_core.auth.review_accounts revoke-all
```

Each make asks for a name again and for the password twice, without showing it; no password is given on the command
line, and none is kept anywhere but as its hash in the users store. ADULT and CHILD are names the Owner chooses. The
child is a made-up child under 13 (an invented display name, an age band, no birth date) with the adult account as
its guardian and the guardian's consent recorded; it is shown in child mode, and the adult account shows the
guardian's notice of it. A reviewer's adult account is made with `make-adult NAME --reviewer` (it never approves
anything) and a reviewer's child under it as above. revoke-all revokes every one of these accounts in one write and
keeps their records; each account made and each revoke-all is a line of the review-accounts log beside the users
store, and each use of a hold is counted once a day. The holds are listed in docs/HOLDS_REGISTER.json; sign-in with an
outside identity provider (H10) and real money (H25) never open for these accounts. Every approval is still asked for:
a scholar's, a teacher's review of a score, a qualified person's review of a clinical score and the Owner's dated
releases. Records these accounts make are marked and left out of totals.

Then, with the admin's password set (step 7), the machine is told its domain and that sign-in is on, together, and
its startup script is run again as in step 8:

```bash
gcloud compute instances add-metadata workstation --zone=us-central1-a --metadata=domain=DOMAIN,auth-enabled=true
sudo google_metadata_script_runner startup
```

DOMAIN is one name, or several (W1250): a .com and a .co.uk, for instance, are then served alike, each over HTTPS
with a certificate of its own, and neither redirects to the other. On this command line several names are
separated by spaces, with the value in quotes, as in `--metadata=domain="example.com example.co.uk",auth-enabled=true`:
gcloud reads a comma as the start of the next key ("a list of one or more comma-separated items", `gcloud topic
escaping`, read on 2026-11-27). The script takes commas or spaces between the names, and a name given twice once.

The script refuses a domain that is not a host name, an IP address included, and a domain without sign-in on
(auth-enabled=true): nothing public starts, and the running platform is left as it was. With several names, one
name that is not a host name refuses them all, and the log names it. Sign-in is turned on by
the machine's own metadata, the Owner's switch (the Owner's ruling of 2026-11-21), never by what deploys the
machine (W1191); turned on at step 7, it is set again here with the domain. Otherwise it starts the platform, with
sign-in on, on a private Docker network with no port of its own, believing a forwarded
client address only from Caddy's fixed address, and given every name's HTTPS origin, comma-separated, as
CORS_ORIGINS and as its request guard's page origins, with every name, comma-separated, as the guard's served hosts
(WORKSTATION_PAGE_ORIGINS and WORKSTATION_SERVED_HOSTS, step 7); and it starts Caddy, the official image pinned by
its digest [caddy-image], on ports 80 and 443 in
front of it, from a Caddyfile the script writes at every start to /var/lib/workstation/Caddyfile and mounts
read-only: one site whose address lists every name, and `reverse_proxy workstation:8000` [caddy-proxy]
[caddy-sites]. A name is listed once, since in a Caddyfile "An address must be unique" [caddy-sites]. Until W1250
it was Caddy's one-command reverse proxy, `caddy reverse-proxy --from DOMAIN --to workstation:8000`, which takes one
name; the Caddyfile keeps the two things that command set beyond the proxy, the admin API off ("This command
disables the admin API" [caddy-cli]) and no copy of the configuration saved. Caddy obtains each name's certificate
from a public certificate authority, keeps them renewed and redirects HTTP to HTTPS itself, each name to itself
[caddy-https]. Let's Encrypt's HTTP-01
challenge "can only be done on port 80" [le-challenges], which is why step 6 admits port 80 as well as 443. The
reverse proxy "sets or augments the `X-Forwarded-For` header field" and by default ignores the values a request
brings for it, "to prevent spoofing" [caddy-headers]: that page is the Caddyfile's own reverse_proxy directive, and
the Caddyfile adds no trusted proxy, so the platform still sees the client's address only through Caddy's fixed
address. Caddy keeps its certificates in a Docker volume on the boot
disk: its data directory "must not be treated as a cache" [caddy-image], and on this OS /var/lib/docker is
stateful, for the lifetime of the boot disk, as is the rest of /var [cos-fs]. A new machine obtains a new certificate.

A sign-in on one name does not carry to the other. The pages keep the sign-in token in the browser's own storage
for the site they were loaded from (apps/workstation-superapp/src/lib/auth.ts), and a browser keeps that storage,
as it keeps cookies, for each host apart: a person signs in again on the other name.

SEARCH, ON EACH NAME (W1263). The Owner's rule (their report of 2026-11-27): the .co.uk is the site for the UK and
the .com the site for everywhere else, the same site on both, and no page names the other name as its canonical.
The startup script gives the platform behind the front the domain's names as SITE_HOSTS, comma-separated, and for a
request under one of them the platform (agentic_core/site_hosts.py):
- puts in the head of every page it serves a `<link rel="canonical">` naming that page, its query left off, on the
  name it was served from; and, with a .uk name and one other, hreflang alternates naming the same page on each name:
  a name ending in .uk is `hreflang="en-GB"`, any other name `hreflang="en"` and also `x-default`. For the sign-in
  page opened on example.co.uk, with the domain example.co.uk and example.com:

      <link rel="canonical" href="https://example.co.uk/login" />
      <link rel="alternate" hreflang="en-GB" href="https://example.co.uk/login" />
      <link rel="alternate" hreflang="en" href="https://example.com/login" />
      <link rel="alternate" hreflang="x-default" href="https://example.com/login" />

  Opened on example.com, the canonical is https://example.com/login and the alternates are the same;
- answers https://NAME/sitemap.xml with that name's public pages, each with the same alternates, and
  https://NAME/robots.txt with `Allow: /` for every crawler and that sitemap. The public pages are listed in one
  place, PUBLIC_PAGES in agentic_core/site_hosts.py. A public name has sign-in on (W1191), and with sign-in on a
  signed-out visitor who opens any page but /login is sent to /login as the page boots (W1233): /login is the one
  page a signed-out visitor, a crawler among them, reaches, and the one listed. A page made for signed-out visitors
  is added there.
A request under any other host is served exactly as before: no canonical, no alternate, the built page byte for byte,
and /sitemap.xml and /robots.txt answered as before. The host a request names is never written back; only a listed
name is. Two names that would claim one hreflang (two names not ending in .uk, or two that do) get no alternate, and
the platform's log says so; one name alone has none.

Search Console takes each name as a property of its own. A Domain property is verified by a DNS TXT record, which
Search Console gives and the Owner adds at the domain's DNS provider beside the A record: it needs nothing on the
machine, and the Owner may prefer it. A URL-prefix property may be verified by an HTML tag instead: the token Search
Console gives for a name goes in the machine's metadata key site-verification as NAME=TOKEN, the pairs separated by
spaces, and the startup script is run again as above:

```bash
gcloud compute instances add-metadata workstation --zone=us-central1-a --metadata=site-verification="example.co.uk=TOKEN example.com=TOKEN"
sudo google_metadata_script_runner startup
```

The platform then serves `<meta name="google-site-verification" content="TOKEN" />` in the head of every page on
that name. gcloud keeps the second `=` in the value: it splits a pair at its first `=` (ArgDict, in gcloud's own
calliope/arg_parsers.py, read in Google Cloud SDK 570.0.0 on 2026-11-27). The key is unset by default, and then no
such tag is served; a value the platform cannot read whole (a name the domain does not hold, a name given twice, a
token with anything but letters, digits, `-` and `_`) serves none, and its log says which entry, by its place. The
key is read only with a domain, and a key the metadata lists but does not hand over stops the script, as the other
keys do. Each name's sitemap is submitted in that name's property, and is found from its robots.txt as well.

NOT READ HERE: Google's own pages on these (consolidating duplicate addresses with a canonical, localized versions
and hreflang, building a sitemap, writing a robots.txt, and Search Console's ownership verification) were refused by
this environment's network on 2026-11-27, so none is quoted: the forms above are written as those pages are known
to give them, not as read that day, and are to be checked against the pages before the Owner relies on them.

Then step 10: the uptime check over HTTPS on the domain, and its drill (FU-1095).

DONE ON THE RELEASE MACHINE, 2026-11-22 (FU-1289, closed W1234): the Owner's domain is registered and renews on
2027-11-22, and its A record names the machine's fixed address; the machine answers on it over HTTPS with a Let's
Encrypt certificate, with sign-in on.

THE OTHER WAY, NOT TAKEN: a global external Application Load Balancer with a Google-managed certificate
[managed-certs] needs a domain too, and its forwarding rule alone is $0.025 an hour, about $18.25 a month
[network-pricing], against nothing more on the machine.

DRILLED ON THIS MACHINE, 2026-11-20 (W1137): run again in W1138 on an image with FU-1287's change. The image
built from the current tree (workstation:w1138) and the one built from W1128's tree (workstation:9dfc0f37), each
started with the flags `deploy/gcp/startup.sh` gives the release machine and the free tier's 1 GiB of memory, on
Docker volumes standing in for the data disk.
- The current release came up healthy in 7.4 seconds and wrote a made-up project. After
  the writes, `docker diff` showed the container had changed nothing outside the volume and `/tmp`: the records, and
  everything else the platform wrote in the drill, are on the volume. The first drill found `/app/logs/autonomy`, where the
  autonomy pipelines keep what they write, beside the code, and matplotlib's font cache under `/home/app`
  (FU-1287); W1138 put the logs folder on the data root and the cache under `/tmp`.
- RESTORE: the volume was copied whole (3669 bytes compressed) and restored onto a fresh volume in
  0.6 seconds; the 13 files on the copy are byte-identical to the
  original, owned by the image's user. The current release on the copy came up in
  7.3 seconds and read the project back (HTTP 200).
- ROLLBACK: the previous release, started on the same records, came up in 7.3 seconds,
  read the project (HTTP 200) and listed it; the current release, started again, came up in
  7.3 seconds and read it (HTTP 200).
- On Google Cloud the copy is the snapshot of step 5 and the fresh volume is step 9's restored disk; the first
  restore from a real snapshot is driven at the deploy, with the Owner watching (FU-1288).

AN ENTITY ESTABLISHED, DRILLED ON THIS MACHINE, 2026-11-20 (W1158): the drill establishes an entity through Genesis
as well, and reads it back on the restored copy, on the previous release and forward again. Run on workstation:w1138
and workstation:9dfc0f37 with the flags above:
- After the writes, `docker diff` showed the container had changed nothing outside the volume and `/tmp`: the
  entity's records are on the volume with the project's.
- The restored copy read the entity back (HTTP 200), the previous release read it (HTTP 200), and the current
  release read it again (HTTP 200).
- No genome ledger was written, on the volume or beside the code. The spawn door is the one route that writes it,
  and it answers 410 on a release (W695); Genesis holds an entity's genome spec in the registry's memory (FU-1294).

HTTPS, DRILLED ON THIS MACHINE, 2026-11-20 (W1140): the startup script's own front (`start_front`, sourced from
`deploy/gcp/startup.sh` by `deploy/https_drill.sh`), started for workstation.localhost, a name Caddy certifies from
its own local authority: a public authority certifies only a domain, which is the Owner's. Ports 80 and 443 of this
machine were used, as the release machine uses them, with the image built in W1138 (workstation:w1138).
- The front came up healthy in 8.0 seconds. HTTPS answered 200, with a
  certificate issued by Caddy Local Authority - ECC Intermediate; plain HTTP was answered 308 https://workstation.localhost/health; and
  the platform had no port of its own.
- Caddy held its fixed address, 172.30.0.2, and Docker gave the platform 172.30.0.128, from the
  network's top half. The platform's log gave the request's address as 172.30.0.1, the address Caddy saw
  it come from, and gave 172.30.0.1 again for a request that wrote its own
  X-Forwarded-For of 203.0.113.7.
- Started on the same network without the setting, the platform gave Caddy's own address,
  172.30.0.2, for the same request: without it, the sign-in limits, which count failed
  attempts by the address they come from, would count every person as one address.
- On Google Cloud the name is the Owner's domain and the authority a public one; the first certificate is obtained
  at the deploy, with the Owner watching (FU-1289).

TWO NAMES, DRILLED ON THIS MACHINE, 2026-11-27 (W1250): `deploy/https_drill.sh` again, now for two names at once,
workstation.localhost and workstation-two.localhost, handed to the front as the metadata may hand them, separated by
a comma; with the image built in W1138 (workstation:w1138) and Caddy at its pinned digest, on ports 80 and 443 of
this machine. That run was on the tree before W1202: neither the image nor the script carried the request guard, so
the drill's writes from a page on each name, added since, were not taken; test_w1250 drives the guard on the
settings a start for two names gives the platform.
- First the front was told workstation.localhost and 203.0.113.7. It refused, its log saying that the domain holds
  203.0.113.7, which is not a host name; no container was started, no network made and no Caddyfile written.
- Then both names. Caddy ran `caddy run --config /etc/caddy/Caddyfile --adapter caddyfile` on the Caddyfile the
  script wrote: one site, `workstation.localhost, workstation-two.localhost`, with `reverse_proxy workstation:8000`.
  The front came up healthy in 64.3 seconds, on a machine busy with other work. Each name answered HTTPS with 200, not
  a redirect to the other, with a certificate of its own, issued by Caddy Local Authority - ECC Intermediate and
  naming that name alone; plain HTTP was answered 308 https://workstation.localhost/health on the first name and 308
  https://workstation-two.localhost/health on the second; and the platform had no port of its own.
- The platform was given CORS_ORIGINS=https://workstation.localhost,https://workstation-two.localhost, and answered a
  preflight from each name's origin by allowing that origin.
- Caddy held 172.30.0.2 and the platform was given 172.30.0.128. For a request on either name, and for one that
  wrote its own X-Forwarded-For of 203.0.113.7, the platform's log gave 172.30.0.1, the address Caddy saw; started
  without the setting, it gave Caddy's own 172.30.0.2.

THE UK (.co.uk) DOMAIN, REPORTED 2026-11-27 (W1262, from the Owner's local session, UK time):
- Registered that day at a UK registrar, its first year free; it renews on 2027-11-27 at £22.99 a year before VAT
  (about £27.59 with it, per the account's renewals page), with auto-renew on.
- At its DNS host the registrar's nameservers were kept, and the parking records were replaced by an A record for
  the name and one for its www name, each naming the release machine's static address; the mail records were left as
  they were, and nothing forwards. The records were NOT SETTLED when reported: the registrar's own nameservers still
  gave the old parking address for about half of their answers, and the registrar allows 24 to 48 hours. They are
  checked again then, and a support ticket is opened with the registrar if the answers are still mixed after 48
  hours.
- The .com is unchanged: its name resolves to the release machine, and its www name has no DNS record, the Owner's
  decision.
- The HTTPS front serves only the .com until W1250 is deployed; the UK domain's names are given to it, and their
  certificates obtained, only after its DNS has settled. Step 10's uptime check still checks one name, the .com.
- The Owner's wish for search: the UK domain first in the UK and the .com elsewhere, the same site on both: each
  page with a self-referencing canonical on its own host, and no canonical across the two; hreflang on both, each
  pointing at the other (en-GB on the UK domain; en and x-default on the .com); one sitemap per host, listing the
  alternates; and one Search Console property per domain, verified by the Owner at each DNS host, or by a tag or
  file the app serves. A later round (W1263) builds it; it had not landed when this was recorded.

RULED 2026-11-27, IN THE AFTERNOON (W1501; the Owner's decisions a1 and a2, the recommendations accepted):
- The .com's www name is given an A record at its DNS host, DNS only, naming the release machine's static address.
  The Owner's local session reported it added that day at 12:22:30 UK time, the .com's apex record unchanged, and a
  public resolver giving the new answer 14 seconds later. HTTPS on the www name waits until the front is given that
  name.
- Search Console: one Domain property per domain, each verified by a DNS TXT record at that domain's DNS host. The
  local session reported both added and verified that day; one DNS host's offer to let Search Console sign in to it
  and write the record itself was declined, no sitemap was submitted, and the verification token is not recorded
  here.

**Step 13. The external model, only when the Owner turns it on: its key in Secret Manager, never in the tree or the metadata (W1258)**
[sm-enable] [sm-create] [sm-grant] [sm-roles] [sm-access] [sm-payload] [vm-token] [vm-scopes] [vm-sa] [sa-default]
[sa-create] [sa-users] [sa-wait] [proj-iam] [ar-repo-iam] [ar-access] [logging-roles] [monitoring-roles] [dcg] [vm]

The platform answers from its own models; it uses an external provider only with AI_ALLOW_EXTERNAL on and the
provider's key set. On the release machine both come from the Owner. The machine's own metadata turns the external
model on (key ai-allow-external, read as auth-enabled is: true or false, unset is false, and anything else is refused
and nothing starts), and names whose key it is (ai-key-provider: anthropic or openai, anything else refused) and the
Secret Manager secret that holds it (ai-key-secret). The key is never in the tree or in the metadata, and the
startup script writes it to no file. At every start with the external model on, the startup script asks the
metadata server for the access token of the machine's own service account [vm-token], then reads the secret's
latest version, `GET
https://secretmanager.googleapis.com/v1/projects/PROJECT_ID/secrets/SECRET_ID/versions/latest:access`, where latest
"is an alias to the most recently created SecretVersion" and the answer's `payload.data` is the key, "A
base64-encoded string" [sm-access] [sm-payload]. The platform is given the key in its environment, by name, and the
script never prints, logs or traces it. Docker keeps a container's environment with its settings, so the key is in
the platform's container settings under /var/lib/docker, on the boot disk, where root alone reads them, and
`sudo docker inspect workstation` shows it (measured with Docker 29.9.2 in W1258's review): whoever is root on the
machine can read it there, as they can read the secret itself with the machine's token. Step 5's snapshots are of
the data disk alone and never hold it. A secret that cannot be read starts the platform with the external model
off, and the log says why: an access-denied answer is one, whether the account lacks the role, the machine lacks
the scope or the API is not enabled.

What the Owner sets, once. Two APIs: Secret Manager's [sm-enable], and IAM's, which creating the account below needs
first ("Enable the IAM API, if it is not already enabled" [sa-wait]) and step 2 does not enable. Then the secret,
holding the key alone: `--data-file=-` has the
command "read the secret data from stdin" [sm-create], from what is typed or pasted and then ended, in bash with
Enter and Ctrl-D, so the key is never in a file (NOT READ HERE: how PowerShell or the Command Prompt end it; Ctrl-Z
and then Enter is the usual way). The startup script drops the line ending Enter leaves after the key, a newline or
a carriage return and a newline, and refuses a key of more than one line:

```bash
gcloud services enable secretmanager.googleapis.com iam.googleapis.com
gcloud secrets create SECRET_ID --data-file=-
```

The machine's own service account. Step 7 attaches the project's default service account [vm], which "might
automatically be granted the Editor role" [sa-default] (on the release machine's project it holds it, read with
gcloud on 2026-11-27), with the default access scopes [vm]. Those scopes leave Secret Manager out: reading a secret
"Requires the following OAuth scope: https://www.googleapis.com/auth/cloud-platform" [sm-access]. With that scope
the machine's token carries every role its account holds, to anything on the machine that reaches the metadata
server, so the release machine moves to an account of its own, workstation-vm, holding only what it uses: Artifact
Registry Reader on the repository, to "View and get artifacts" [ar-access]; Logs Writer, to "write log entries"
[logging-roles]; Monitoring Metric Writer, "for service accounts and agents" [monitoring-roles]; and the Secret
Manager Secret Accessor role on the one secret, where it gives access to "only that secret" [sm-roles]. Its address
is workstation-vm@PROJECT_ID.iam.gserviceaccount.com [sa-users] [sa-create] [ar-repo-iam] [proj-iam] [sm-grant]:

```bash
gcloud iam service-accounts create workstation-vm --display-name="Workstation release machine"
```

Then a minute's wait before its roles: "After you create a service account, you might need to wait for 60 seconds or
more before you use the service account" [sa-wait], and a grant made to it sooner can fail; one that fails so is run
again after the wait. Google's page lists what the one who does this needs: Compute Instance Admin (v1), Create
Service Accounts and Project IAM Admin on the project, and Service Account User on the account to attach it
[sa-users]. If gcloud refuses one of these commands for want of a permission, that role is what is missing.

```bash
gcloud artifacts repositories add-iam-policy-binding workstation --location=us-central1 --member="serviceAccount:workstation-vm@PROJECT_ID.iam.gserviceaccount.com" --role="roles/artifactregistry.reader"
gcloud projects add-iam-policy-binding PROJECT_ID --member="serviceAccount:workstation-vm@PROJECT_ID.iam.gserviceaccount.com" --role="roles/logging.logWriter"
gcloud projects add-iam-policy-binding PROJECT_ID --member="serviceAccount:workstation-vm@PROJECT_ID.iam.gserviceaccount.com" --role="roles/monitoring.metricWriter"
gcloud secrets add-iam-policy-binding SECRET_ID --member="serviceAccount:workstation-vm@PROJECT_ID.iam.gserviceaccount.com" --role="roles/secretmanager.secretAccessor"
```

Then the machine is moved onto that account, with the cloud-platform scope, which the set-service-account page
advises, with "only the required IAM roles" on the account [vm-sa]. "To change a VM's service account and access
scopes, you must first stop the VM" [vm-scopes]: the platform is down until the machine starts again, and the
startup script runs at that boot.

```bash
gcloud compute instances stop workstation --zone=us-central1-a
gcloud compute instances set-service-account workstation --zone=us-central1-a --service-account=workstation-vm@PROJECT_ID.iam.gserviceaccount.com --scopes=cloud-platform
gcloud compute instances start workstation --zone=us-central1-a
```

The image is pulled as before, now as that account. The startup script's `docker-credential-gcr`, "On Google
Compute Engine", "fetches the credentials of the _service account_ associated with the VM from the metadata server"
[dcg]. A machine that pulls "must have both Artifact Registry permissions and storage access scope configured", and
cloud-platform is one of the scopes that page gives for Docker [ar-access]: the reader role on the repository and
that scope are all the pull needs. NOT READ HERE: whether the platform's container reaches the metadata server.

First, while `python scripts/organism_preflight.py --role runtime_small` names FU-3770 or FU-3774 as unmet, the external model is
not turned on.

Then the three metadata keys, PROVIDER being anthropic or openai and SECRET_ID the secret's name, never the key (a
value that begins as both providers' keys begin is refused without being logged), and the startup script run again
as in step 8:

```bash
gcloud compute instances add-metadata workstation --zone=us-central1-a --metadata=ai-key-provider=PROVIDER,ai-key-secret=SECRET_ID,ai-allow-external=true
sudo google_metadata_script_runner startup
```

The log then says that the external model is on, naming the key's variable and the secret, never the key. With
ai-allow-external set to false, or removed, the external model is off from the next start.

SCHOLARLY RETRIEVAL (W2304, P10.5) is a separate setting, not the external model: reading published records (titles,
dates, identifiers, retraction and correction notices and, where a provider's terms allow, abstracts) from the
scholarly providers listed in docs/SCHOLARLY_PROVIDERS.json. It is off unless the Owner turns it on at the machine,
with the metadata key scholarly-retrieval (read as ai-allow-external is: true or false, unset is false, and anything
else stops the startup script), set as the other keys are and the startup script run again as in step 8:
`gcloud compute instances add-metadata workstation --zone=us-central1-a --metadata=scholarly-retrieval=true`.

Turning it on opens nothing to the public. A provider is reached only once
docs/PERMITTED_USE.json holds the Owner's dated decision for it and its terms row in docs/SOURCES.json is read and
current. SINCE 26 DECEMBER 2026 BOTH PROVIDERS HAVE BOTH (Crossref and Europe PMC), so only this setting and the hazard
screen (which holds every search until a qualified reviewer's pattern file is installed and pinned:
agentic_core/science/hazard.py) keep a search on this machine: with the setting on and the screen configured, a review
account's search is sent to them. Using Europe PMC's service accepts its
Privacy Notice, which says it records the asking machine's internet address and usage. No abstract from either is shown or
kept, and Europe PMC's records are shown with credit and not kept (docs/SOURCES.json; FU-3439). Only the administrator and the Owner's review
accounts reach it (the hold "scholarly retrieval and the Science Discover and Verify tabs"). It never turns the
external model on, nor the external model it. The first providers need no key; a provider that needs one has its
key read from Secret Manager at boot, as the external model's is, never from the tree. GET
/api/v1/science/retrieval/status says what is admitted and why. With scholarly-retrieval set to false, or removed,
it is off from the next start.

THE RUNTIME MODEL (W2002, P7.2): with ai-allow-external true, the metadata also names the runtime model, key
ai-model-runtime-small, its value the model's name as the provider gives it, written here as MODEL_NAME (this guide and
every file in the tree name no model, and the platform has no default). Absent, empty or not a model's name, the
startup script stops and says so, as it does for ai-key-provider; read, the platform is given it as
WS_MODEL_RUNTIME_SMALL. It is set as the other keys are, with the external model on:
`gcloud compute instances add-metadata workstation --zone=us-central1-a --metadata=ai-model-runtime-small=MODEL_NAME`

An outside call is then admitted only in money too (W2003, P7.3): the Owner enters the balance record on the machine,
`sudo docker exec workstation python -m agentic_core.ai.balance_record set ...` (the amount and expiry read from the
provider's Console, the two attestations, the period's ceiling, and the runtime role bound to an entered row of
docs/PROVIDER_PRICES.json). With no record, a stale one, or no price row entered for the role, every call is a skip
and the floor answers; the provider's own monthly spend limit stays as set. AS SHIPPED, NO RUNTIME CALL IS ADMITTED:
the table's runtime_small rows are "not entered" and "not checked" until the Owner names the runtime model and a
round enters its row, read from the provider's pricing page with its date, as a new pinned version; so the binding
is refused and every runtime call is a skip until then. The record holds amounts, dates, the two attestations and
the bindings, never a card or account detail.

One machine writes the ledger (data/spend/ledger.jsonl): a reservation whose process this machine cannot see is
counted as uncertain, so a ledger shared by two machines or containers would over-count; give each its own data
folder. A crash in the middle of a write can leave a torn last line, and then nothing is admitted until the Owner
runs `sudo docker exec workstation python -m agentic_core.ai.spend_ledger repair`, which moves that line, byte for
byte, into a dated file beside the ledger and records the move (nothing is deleted).

PREPARED BY THE OWNER AHEAD OF THE DEPLOY, REPORTED 2026-11-27 (W1262): the Secret Manager API enabled; the secret
created, holding the key in one version, its value pasted by the Owner and never read by the session; the provider's
monthly spend limit set (FU-1943's note gives it); and the service account of the machine's own created, with
Artifact Registry Reader, Logs Writer and Monitoring Metric Writer as roles on the project (above, the reader role
is granted on the repository alone) and the Secret Manager Secret Accessor role on that secret alone. The machine is
NOT yet moved onto it: its account, scopes and metadata were not touched, and wait for W1242, W1242c and W1258 to be
deployed. The provider's key EXPIRES on 2026-12-27: before then a new key is made at the provider and added to the
secret as a new version, which the startup script reads at the next start (FU-1946).
REPLACED 2026-12-23 (G78, the Owner's report): a new key, expiring on 1 January 2028, is version 2 of the secret
(enabled, created 2026-12-23); version 1 is disabled, and the Owner reports the old keys deleted at the provider. The
new key has not yet been used for a real call: the machine's metadata holds no ai- settings, so it does not read the
secret today, and it still runs on the project's default compute service account, not its own (FU-1943). The next
key change is due before 1 January 2028 (FU-3035; the Owner's reminder: 15 December 2027).

RULED 2026-11-27, IN THE AFTERNOON (W1501; the Owner's decision a3, the recommendation accepted): once the machine
is moved onto its own service account, the Editor role is removed from the project's default compute service account
if nothing else uses it, which is checked first. Until then the default account keeps the role, as read above.

### The external model, as ruled on 2026-11-27

A small Anthropic model, on the Owner's own key, with a £20 monthly spend cap set at the provider; the platform's
hourly external cap stays (the Owner's ruling 3 of the morning of 2026-11-27, W1260). It is turned on only after
W1242, W1242c and W1258 are deployed, and only by the Owner, as step 13 above sets out: the key goes only into
Secret Manager, never into chat or a file; the machine reads it at boot; and the Owner sets the three metadata keys.
The tree's default stays off. Religious content and health or care material never leave the platform, and Education
leaves only on the person's adult-learner confirmation (ruling 4; W1261 built the confirmation, and the afternoon's
decision 7 writes the bars into the register of barred classes, round W1508). Proposed by the round design, not
ruled: the £20 cap is shared by every entity and the AI CEO, so a fair-use ceiling that cannot be read sends the
work to the floor (round W1635).

**Before the external model is turned on: measure the screen (G181, 2026-12-26).** The bars above hold for what the platform
recognises, and it does not recognise everything. On 2026-12-26 an independent reviewer's made-up texts about somebody's
health or childhood were not recognised in 52 of 75 cases by the word lists. Since then a call may leave only when the
platform can place the whole prompt as ordinary (`agentic_core/ai/placed_text.py`): no word for people ("I", "we", "they", a
mother), and no word missing from its list of ordinary words (most names, another language, a rare word). On the builder's
own sample of that day 15 of 40 plain statements still got past, and 10 of 40 ordinary requests were kept in. So
the switch stays off until somebody other than the builder has measured the screen on a sample its builder never saw, and the
figure has been put to the Owner. What is kept from an outside model is answered on the platform and is not refused. The doors that
already refused a text naming care or health (a scholarly search, an MCP call, an organisation's AI) read the longer list of
care words too, whether the switch is on or off, so they refuse some texts they took before.

**Measured on a sample its builder never saw (G181 review 1, 2026-12-27).** The reviewer, another AI session, wrote 100 private
and 100 ordinary made-up texts before opening the rule, its lists or the builder's texts, and drove them through the general
query, its stream and the avatar with a stand-in for the outside client: 8 of 100 private texts would have left (73 of 100 past
the word lists alone), and 50 of 100 ordinary ones were kept in. What left was short and plain ("positive test", "fired today",
a late period, a drink-driving arrest). It is a small sample by an AI session, not by people.

**Measured again on the rule with the tick box, on a new sample (FU-3770, 2026-12-27).** Another AI session, which had built and reviewed
none of it, wrote 80 private and 80 ordinary made-up texts as people in the UK might type them, and sealed them before it opened the
rule, its lists or any earlier sample. Each went through the general query's own code with the switch off, no key set and nothing sent, and
the check that both places ask before an outside client is built was asked about the finished prompt.
- **Private: 2 of 80 would have been let past** (2.5%; 56 of 80 past the word lists alone): one gave a bank sort code and account number,
  one said that one of a firm's drivers had failed a drugs test. Both are short, use ordinary words and hold no word for the writer.
- **Ordinary: 53 of 80 were held** (66%), such as "How do I bleed a radiator" (for "I"), "What does APR mean" and "how does jury service work"
  (for a word not on the list), and "Explain the five pillars of Islam" (religion stays by rule). What is held is answered on the platform.

The tick box stands behind the rule: a text the rule lets past still goes nowhere unless the person ticked that request, so a miss is
not by itself a leak. Nor is the tick a second reading: a person who ticks such a text sends it. Limits: one author wrote and labelled
all the texts, an AI session and not people, so its habits are in them; 80 of each is few (by chance alone, 2 of 80 fits a true rate from
about 1% to 9%); one way in was driven, not the stream or the avatar; with no saved profile. The rule was not changed for it. The sample is
kept out of the repository and is spent: a later change to the rule needs a new one. Its sha256:
`3aa39bae39d39858c2eff455add357412867b69620aa6fdd71f6b0e50d6669ec`.
Both measurements are put to the Owner, who decides; no answer is recorded here.

**Two kinds mended after the second blind measurement (W3544, 2026-12-27).** What it found past the rule was a bank sort code
and account number, and a firm's driver with a failed drugs test. The rule now keeps, ticked or not, bank details (a UK sort code, an account
number by its words, an IBAN, a payment card number whose check digit is right) and "one of our drivers" and the like with a matter of
health, conduct, drugs or discipline near it. No better rate is claimed: the sample is spent, and a new one is needed to measure
again. Not caught: a sort code written with hyphens that could also be a date and stands with no account number and no word for
either; a bare account number with no word for it. Each page now also says why an answer stayed (FU-3774), while the switch is on.

**What must be closed first (G181 review 2, 2026-12-27).** Two rows of the register: FU-3770 (the figures above, put to the
Owner; closed 2026-12-27) and FU-3774 (each page that shows an AI answer says why a request stayed on the platform; closed 2026-12-27, W3544). The
pre-flight for the role that answers people (`python scripts/organism_preflight.py --role runtime_small`) is red while either is
open. It is a check for whoever turns the model on: the running platform does not read it, so it stops nothing by itself.

**Each request is ticked by the person who types it (OWNER RULING 2026-12-27).** Asked "Should text that people type go to an
outside AI only when they tick that request as OK to send?", the Owner said: "Yes, tick each request". It changes that part of
the ruling of 2026-11-22; all else of it stands. With the switch on, a page whose request could go to the outside model
shows one box beside the button, unticked each time, that says what would be sent and to whom, and that the platform
answers without it. Where the Owner has named two providers it names both, as the second is tried when the first fails. The box is not shown when no send is possible, and a child's account is never offered it. After the
answer the page says whether anything left. A caller of the API gives the tick as one header on that request,
`X-Workstation-Send-Outside: this-request` and a new id of 32 to 64 hexadecimal characters; an id counts once. An issued key
cannot give it. Without it the API answers from inside, never with an error for want of a tick, and each such answer says in the header
`X-Workstation-Outside` whether anything left, and why not. (Composing an entity's pending section never
keeps the built-in frame, so there, as before, the answer is 409, says that no model was asked, and says what the founder can do.) A tick is never enough by itself: everything above still
holds. By the coordinator's decision of the same day (on the ruling, and not the Owner's words), a request in which nobody typed
anything, such as the platform's own readings read back to a model, goes outside only on the person's tick as well, and work
with no person behind it (a job, a schedule) stays inside. The ids already used are kept in the running process, not on disk: the platform runs as one process, and a restart
forgets them.

**What the AI CEO and a cascade are told of the platform's own records (the coordinator's decision of 27 December 2026, on the
Owner's ruling of that day).** With sign-in on, the Owner's directives, instructions and decisions and the platform's own plan
reach the Owner and administrators only, on the platform's own model as on an outside one. Anybody else's CEO chat or cascade
that is no entity's is answered without them and says so. An entity's own records are read as before. The notes a cascade
leaves for the next follow the same line: the platform's are the Owner's and administrators', an entity's come from its own
earlier runs, and anybody else's cascade of the platform leaves none. A platform run keeps the account id of the person who
asked for it, with its proposed offerings: it is listed to that person and administrators only, it goes when that account is
erased, and it is in that person's download. An older run says nobody's id and is the administrators'. The sovereign directives' titles are the
administrators', and so is acting on the alignment (`POST /api/v1/cognition/align` with `execute`).

## The release machine's settings, as the code reads them (W1755)

What the release machine (`deploy/gcp/startup.sh`) and its image (`Dockerfile`) set, and what they leave unset, each
with the file that sets it and the code that reads it. A guard (test_lane_l_w1755) reads this list against the code
and against the variables `startup.sh` passes. This guide names these settings; it sets none of them.

- `ENVIRONMENT`: the image sets `production` (`Dockerfile`), as both compose files and `render.yaml` do. Read by
  `agentic_core/config.py` and by `on_a_production_machine` (`agentic_core/api/sole_trader.py`). Every deployment the
  tree configures is read as production. The Owner's own install is set up as `development` (`setup.ps1`, and README's
  Run locally for a copy made by hand).
- `AUTH_ENABLED`: `startup.sh` passes the machine metadata's value. Read by `agentic_core/auth/core.py` and
  `agentic_core/config.py`. Unset, sign-in is off.
- `SELF_SERVE_SIGNUP_ENABLED`: left unset by the image and by `startup.sh`, so self-serve sign-up is off. Read by
  `agentic_core/auth/core.py`. Switched on, it still opens nothing while the release gate refuses the core (G123,
  P18.14 clause 4): sign-up, and every account an administrator makes or invites for someone other than the Owner
  that is not a review account, answer 403 until each row of `docs/REGULATORY_APPLICABILITY.json` that touches the
  core is resolved by a professional's answer, its release item is signed off, and the Owner's current release
  manifest names the core (`agentic_core/holds.py` core_gate, asked through release_gate). The gate only refuses;
  the Owner's own account, the review accounts and the local preview are unaffected.
- `WORKSTATION_WORK_BUDGET`: left unset by the image and by `startup.sh`, so the work budget reports and enforces
  nothing. Read by `agentic_core/molecular/work_budget.py`.
- `WORKSTATION_REGULATION`: left unset by the image and by `startup.sh`, so the regulation applies no step to a money
  cycle (G57, P6.14 clause 3). Read by `agentic_core/regulation.py`.
- `AI_ALLOW_EXTERNAL`: the image sets `false`. `startup.sh` passes `false`, or `true` with the key when the metadata
  turns external models on (step 12). Read by `agentic_core/ai/native/model_resource.py`, `agentic_core/app_mvp.py` and
  `agentic_core/avatars/api.py`.
- `ANTHROPIC_API_KEY` / `OPENAI_API_KEY`: `startup.sh` passes the one the metadata names, by name alone, only when
  external models are on. Otherwise both are unset. Read by the gateway's providers (`agentic_core/ai/`).
- `WS_MODEL_RUNTIME_SMALL`: `startup.sh` passes the metadata's ai-model-runtime-small only when external models are
  on, and stops when it is absent (step 13, W2002). Otherwise unset, and no outside call is made. Read by
  `agentic_core/ai/model_roles.py`, at each call; no file in the tree names a model, and there is no default.
- `WS_MACHINE_ROLE`: `startup.sh` passes `release` (W2008), so the loop's sandbox never runs on the release machine.
  Read by `agentic_core/sandbox/runner.py`, which also reads a machine with no role and the release data root
  (`/app/data`) as the release machine. A worker sets it otherwise, with `WS_LOOP_WORKER` on.
- `SCHOLARLY_RETRIEVAL`: left unset by the image; `startup.sh` passes `false`, or `true` when the metadata's
  scholarly-retrieval turns it on (W2304). Read by `agentic_core/science/egress.py` alone, at each call.
- `QURAN_TEXT_FETCH`: left unset by the image; `startup.sh` passes `false`, or `true` when the metadata's
  quran-text-fetch turns it on (G156). Whether the platform asks the Qur'an text's publisher (alquran.cloud, the register
  row alquran-cloud-terms) for a chapter, a verse or a translation of the meanings that a page shows and the machine
  does not keep yet. OFF BY DEFAULT, which CHANGES what a machine does that has none of this set: every text already in
  its `quran_cache` goes on being shown; a text that is not is no longer fetched when a page opens, and the page says
  it is not available here yet. A fresh installation keeps none, so with this off it shows none of the Qur'an. An answer
  that is not the whole text asked for is refused, not kept. To let it fetch, the Owner sets it: on the server
  `gcloud compute instances add-metadata workstation --metadata=quran-text-fetch=true` and a restart; on a laptop
  QURAN_TEXT_FETCH=true in that machine's own environment. On, each text is asked for once and kept, a text that did not
  come is not asked for again for up to an hour, and the request carries a chapter or verse number and an edition's
  name, nothing about a person. Read by `agentic_core/religious_domain/api.py` alone, at each call.
- `SOURCE_FETCH`: left unset by the image and by `startup.sh`, so it is off. The Owner sets it, on the development
  worker or the server only, to run the fetch of the kept selection of Hisn al-Muslim (G65:
  `python -m agentic_core.religious_domain.worship.hisn_fetch --as <account>`), which is also admitted only on the
  Owner's dated decision in `docs/PERMITTED_USE.json`. Read by `agentic_core/science/egress.py` alone, at each call.
  Its key, SUNNAH_API_KEY (the variable the source's operating row in `docs/SCHOLARLY_PROVIDERS.json` names), is the
  Owner's key for the sunnah.com API, in that machine's secret store only (never the tree, a file or chat); the gate
  reads it at the call and sends it in its header to the source's hosts only, never logged, kept or said.
  G66 (the Owner's laptop sitting of 2026-12-20): the Owner's dated decision admitting the source is recorded by the
  Owner's own command at their own terminal, never by hand or by a helper outside the repository:
  `python scripts/source_admission.py show retrieval_sunnah_hisn`, then
  `python scripts/source_admission.py admit retrieval_sunnah_hisn` (it shows the row, asks the source's name to be
  typed again, and writes only `admission` true and `admission_decision` {by the Owner, on today} in
  `docs/PERMITTED_USE.json`; it never reads or writes the key), and
  `python scripts/source_admission.py withdraw retrieval_sunnah_hisn` to withdraw it (admission false, dated). It refuses
  in an AI agent's session and when its input is not typed at a terminal. G93: the same command, by the same rules,
  takes a scholarly source that has an operating row (`admit retrieval_crossref`, `admit retrieval_europe_pmc`); that
  sends nothing by itself (SCHOLARLY_RETRIEVAL, the source's terms row and the hold still stand). The selector
  (`python scripts/hisn_select.py --as <account>`, WS_LOOP_WORKER=on and SOURCE_FETCH=true for that one run) reads the
  list of topics in pages of 100. G67 (the same sitting, its second failure): Hisn al-Muslim is ONE book holding 132
  chapters, and the topics are those chapters; its entries are 1 to 267 and 75a. THE FIRST STEP OF THE OWNER'S NEXT
  RETRY is the structure-only probe, under the same gate (the admission, SOURCE_FETCH=true, WS_LOOP_WORKER=on):
  `python scripts/hisn_select.py --probe --as <account>`. It asks the list of books once, the book's chapters (two
  pages) and the first page of its entries, each counted against the same day's caps, and prints ONLY structure
  (counts, numbers, key names, each page's total, limit, previous and next, and which expected-shape checks PASS or
  FAIL); it prints no text of any entry and no title, and writes nothing. Only when every check passes, the run
  (`python scripts/hisn_select.py --as <account>`) reads the one book (G67b, the same day's third finding: the list of
  books also holds an introduction with no entries, numberOfHadith 0 with start and end 0, which is ignored and
  reported by the probe; exactly one book with entries is taken, book 1, numberOfHadith 268 over 1 to 267 with 75a;
  a second book with entries, none, or an introduction of any other shape still refuses), its chapters in pages of
  100 and its entries in
  pages of 100 (each entry's chapter from its chapterId; the text passes through in transit only and is never kept),
  then chooses and fetches as before. The day's caps: the list of books 3, the chapters' pages 6, the entries' pages
  7 (a probe, a run and one retry), an entry 150; 166 of the provider's 200. G69 (the sitting of 21 Dec 2026, retry 3:
  the first entries page was larger than the row's 200000 bytes): the entries' operation carries its own size cap,
  2000000 bytes (every other operation keeps 200000), and the probe prints a FAIL line for any step the gate refuses.
  When a check FAILS, the probe's output
  (structure only) is brought to a round; nothing else is tried that day. The admission command writes the file in its
  own convention (indent 1, LF, one final newline) on Windows too, so `git diff` shows the admission fields only.
  Afterwards the decision is committed through a round, or the file restored as shipped
  (`git checkout docs/PERMITTED_USE.json`).
- `CORS_ORIGINS`: `startup.sh` passes the domain's origins. Read by `agentic_core/config.py`.
- `WORKSTATION_PAGE_ORIGINS` / `WORKSTATION_SERVED_HOSTS`: `startup.sh` passes the domain's origins and its names
  (step 7). Read by `agentic_core/request_guard.py`.
- `SITE_HOSTS` / `SITE_VERIFICATION`: `startup.sh` passes the domain's names and the metadata's verification pairs.
  Read by `agentic_core/site_hosts.py`.
- `FORWARDED_ALLOW_IPS`: `startup.sh` passes the front's address. Read by uvicorn and by
  `agentic_core/privacy_facts.py`.
- `GATEWAY_RPM`: left unset by the image and by `startup.sh`, so the AI gateway paces calls at 20 a minute. Read by
  `agentic_core/config.py`.
- `DATA_DIR`: the image sets `/app/data`, the mounted disk. Read by `agentic_core/config.py`.

A reviewer agent's run (the Care reviewer's now; the Law and Education reviewers' once lane E's round E-M41 is
integrated) needs the local runtime to give its model a context at least as long as the figure that run states. A
shorter context refuses the run, and the refusal names `OLLAMA_CONTEXT_LENGTH`, the local runtime's own setting, which
the platform does not read. The figure is printed in that refusal (`_context_refusal` in
`agentic_core/api/review_cell.py`) and kept in each run's record, under `runtime_context` as `needs`. It is the bytes of
the longest prompt the run's set sends and of its reply, counted from the set as it stands (`longest_prompt` in
`agentic_core/api/care_reviewer.py`), so it moves when the set or the register moves; E-M41's second part measures each
reviewer's figure and writes it down when it lands. This guide types no figure.

## The Owner's activation runbook (W2015, P7.15): the steps in order, the pre-flight, and the first live run

This runbook describes the Owner's steps before the platform uses the outside model, and what checks them. It sets
nothing: no switch, setting, record or hold is changed by reading it, by the pre-flight or by any round. Each step is
the Owner's own act, in this order:

1. Eligibility and role: at the provider's Console, the Owner's account is eligible for the role it is given, and the
   Owner holds the Console role that may create keys and set limits.
2. The linked organisation: the key is made in the organisation linked to this platform's records.
3. A workspace of its own per purpose (the development worker's loop; the release machine's runtime role), each with
   its own monthly spend limit set at the provider.
4. Auto-reload off and the purchased balance zero, read in the Console and attested in the balance record (step 7).
5. The key in the secret store only (never in chat, a file or the tree); the machine reads it at boot, and it is
   rotated before it expires (FU-1946).
6. The role's model setting: `WS_MODEL_DEVELOPMENT_PRINCIPAL` on the development worker, `WS_MODEL_RUNTIME_SMALL` on
   the release machine (W2002; no file names a model and there is no default). The deprecated aliases are read for
   one release only (FU-2231).
7. The balance record entered: `python -m agentic_core.ai.balance_record set ...` with the amount and expiry read from
   the Console, the two attestations, and the role bound to an entered price row (W2003).
8. The ceiling set: the period's `--ceiling` in the same record (0, the default, admits nothing).

THE PRE-FLIGHT: `python scripts/organism_preflight.py [--role development_principal|runtime_small]`, run on the
machine that will make the calls. It checks the local side: the external switch read as on, the key present and of the
provider's key shape (presence and shape only: no part of the key is ever printed, logged or stored), the provider
order, the role's model named (said as named, never by its name), the effort, the balance record whole, fresh, attested,
with a ceiling, an unexpired balance and the role bound to an entered row, the ledger readable (read only, nothing
repaired), the permitted-use and provider-feature registers read whole with the role's use permitted and its quoted
terms read within the sources' review window, for the role that answers people the two rows of the register to close first
(FU-3770 and FU-3774, G181), and the stop proved on a copy of the suspension record. It then prints
the steps only the Console shows, which it cannot check. Any check unmet: it says REFUSED, exits 1 and sets nothing.
It connects to nothing.

THE FIRST LIVE RUN (P7.15 clause 3, the Owner's act): replay cases only (`python scripts/replay_run.py --role live
... --max-exposure AMOUNT`), with a maximum exposure the Owner sets. It cannot start while the pre-flight is red, nor
without the maximum exposure; and in this tree it is refused even then, because the live run is the Owner's act and no
round wires a live client (P7.15 HELD; carried into the audit's record with a dated note if not done by then). After
it, the ledger is reconciled against the Console's figure for the run's window, which the Owner reads and types:
`python -m agentic_core.ai.balance_record reconcile-window AMOUNT --from START --to END --from-console`; the difference
is recorded (data/spend/reconciliations.jsonl) whatever it is, and changes no admission. Any expansion beyond replay
cases is only on the Owner's word.

THE ONE ACTIVATION AND RELEASE LIST: the activation items (kind "activation") are rows of
docs/BEFORE_PUBLIC_RELEASE.json beside every other item before public release; there is no second list. Each stays
open until the Owner's dated record; this runbook signs off nothing.

THE GATEWAY'S PACING OVER HTTP (FU-2132): `GET /api/v1/organism/gateway-pacing`, an administrator's read, serves the AI
gateway's wait record, so `scripts/release_caps_measure.py` reads it before and after a run and keeps the pacing apart
from every route's time.

THE CAPPED RUN (G63b, FU-1861), 2026-12-22: `scripts/release_caps_measure.py` was run against the platform held to the
release machine's caps on a round's machine, not the release machine, and its record is kept whole in
`docs/release_caps_2026-12-22.json`. The round's machine has no Docker daemon, so the tree's own process (uvicorn and
every child, the floor only: AI_DISABLE_LOCAL=1, no torch installed, a fresh data root, sign-in off, GATEWAY_RPM unset
so 20 a minute) was started inside control groups (cgroup v1) holding 1 GiB of memory, no swap beyond it, and
0.25 of one CPU, the e2-micro's sustained share: Google's machine-types page (read 2026-12-22) says the e2-micro "sustains 2
vCPUs, each for 12.5% of CPU time totaling 25% CPU time", and each vCPU may burst to 100% for short periods. The caps
in the record are read from the groups, never typed (`--cgroup` and `--cpu-cgroup`; without them the script reads
`docker stats` as before). Because the release machine may burst and the round's machine was shared with other work
(load about 18 on 4 CPUs), every time here is an upper bound on the release machine's, not its measure.
- Asked 5 times each, with a request timeout of 120 s (`--timeout 120`; the default 30 s gave up on the register's
  read every time): the seven light reads answered in hundredths of a second; `/api/v1/plan` in a median of
  14.407 s; `/api/v1/plan/followups` (the whole register, several MB) in a median of 72.3302 s, slowest
  78.4294 s: the heaviest read, and the one the ramp asked.
- Memory: 461.3 MiB at the most after a request, 465.4 MiB at the most over the whole run with boot, under the
  1 GiB cap; no OOM kill.
- Where it refuses work: refused or failed with 4 callers at once (4 of 4), on the register's read (each of the four ran past 120 s).
- The gateway's pacing, apart: 0 calls through the gateway during the run, 0.0 s slept (read routes make
  no model call), at a limit of 20 a minute.
A request the script stops waiting for is still worked by the server, so the closing read of the pacing record waits
until `/health` answers. To repeat it as root on Linux: make a memory group and a CPU group (v1: memory.limit_in_bytes
and memory.memsw.limit_in_bytes 1073741824, cpu.cfs_quota_us 25000 over cpu.cfs_period_us 100000; v2: memory.max,
memory.swap.max 0, cpu.max "25000 100000"), write the launching shell's process id into each group's cgroup.procs, start
uvicorn from that shell, and run the script with `--cgroup` and `--cpu-cgroup` naming the two groups. The release
machine itself is still the Owner's run (the production brief's part 7 done line).

THE RELEASE IMAGE UNDER ITS CAPS (G151, FU-1861), 2026-12-26: the image itself, built from the Dockerfile in the same job, was
run by a real Docker daemon on GitHub's runner, not the release machine, held to 1 GiB of memory, no swap and 0.25 of one
CPU (the caps read from the container's own control group; a run not held to them is refused). Job `heavy-caps` of
`heavy_tools_live.yml`, started by hand; the record is `docs/release_caps_2026-12-26.json`. The processor is the runner's,
so the times are the runner's; the memory is the image's.
- `/health` answered 35 s after the start. Every route was asked 5 times and answered each time: the seven light reads
  in thousandths of a second; `/api/v1/plan` in a median of 0.0822 s, its first read 1.9119 s;
  `/api/v1/plan/followups`, the heaviest, in a median of 0.0858 s, its first read 7.8228 s.
- Memory: 328.4 MiB at the most while the heaviest route was asked; 653.5 MiB at the most over the whole run, boot and
  ramp included; no OOM kill.
- Where it refuses work: nowhere up to 1,024 callers at once. It answered every one and turned none away; they waited: the
  slowest of 16 callers 0.9964 s, the slowest of 1,024 callers 63.3398 s (FU-3436: no limit answers "busy"). The ramp asked
  the register's read ALREADY COMPUTED, so it shows the queue and not many computations at once; a first read met by many
  callers was not ramped here (FU-3131), and more than 1,024 callers were not tried.
- The gateway's pacing, apart: 0 calls through the gateway, 0.0 s slept.

THE PLAN'S TWO READS, MEASURED AGAIN (round fu2994, FU-2994), 2026-12-24: on a round's machine, not the release machine,
with the instrument's own reading and ramp; the record is `docs/release_caps_2026-12-24.json` (the build, and under
`before_the_build` the round's base measured the same way minutes earlier; the 22 December record is untouched). No control
group could be made in that run, so no kernel cap was held: the platform's process was let run 25 ms of every 100 ms, a
stand-in for 0.25 of one CPU, and memory was not capped or read. The times are not comparable figure for figure with
the 22 December run (that machine was busy with other work); before and after are comparable with each other.
- The register's read once computed, asked 5 times: a median of 0.5995 s before, 0.095 s after. The ramp's
  16 callers at once: the slowest 9.7725 s before, 0.9034 s after; neither run was refused at any step.
- The FIRST read of a server just started, asked by 4 callers at once, all answered from one computation: the
  register's read took 37.2985 s before and 38.4327 s after, the plan's 6.7359 s and 7.6204 s. The build does not make the
  computation itself shorter: whoever asks first after a start, a changed plan file or ten minutes waits for it (FU-3131).
- `/health` asked while the plan's first read ran: one answer in 6.7347 s before (the computation held the event loop, so
  nothing else was answered), the slowest of 13 answers 0.19 s after.

WHEN THE PLATFORM IS BUSY (G155, FU-3436), 2026-12-26: the queue before every route is bounded (agentic_core/overload.py,
where every limit and its basis stand together). Past 64 requests in hand a caller is answered 503 with Retry-After and a
sentence saying that nothing was started; one caller holds at most half; at most 7 requests that change or compose
something are worked at once, and one past them waits for up to 30 s first. The 64 is a quarter or less of what the sum of the
kept record's own times allows (`docs/release_caps_2026-12-26.json`: the two heaviest reads' first answers, 7.8 s and 1.9 s,
and 0.062 s for each caller of a read already computed). The 7 is not measured: the record holds no request that changes
or composes anything, so it is the cautious figure, taken as if each cost what the heaviest measured read did. The
release machine's own processor has not been measured, nor has any mixture of heavy requests. The pages and
their files, the health checks, where help is, telling someone, signing out, and every stop are always answered.
Everyone not signed in holds at most 48 of the 64 and 4 of the 7 together, from however many addresses, so the last places
stay for the people signed in. A caller who holds some places is given one more only while more are free than it holds, and
the last eight go to callers with nothing in hand (G162, FU-3476): two accounts used together hold at most 48 of the 64,
three 56, and eleven could still hold them all. A request whose own body does not come within 5 s gives its place up until it has come. A
caller not signed in is counted by the connection's address: on this machine that is the address the front saw, since
`FORWARDED_ALLOW_IPS` names the front alone; behind a proxy nobody named, all of them are one caller (FU-3472). A page sends
a call answered so again by itself, at most twice, after the time the answer names, and says the sentence if it is still
busy (src/lib/busy.ts).
MET BY A DRIVE (G195, FU-3436), 2026-12-27: held to the caps, the platform refused nobody. Many of its reads work on the
server's own loop, so each ended before the next was counted: 1,024 callers were all let in, and `/health` waited 10 s behind
128. Requests are now counted as they arrive and started one at a time, so the callers past the limit are told within moments
and `/health` waits for one request, never for the line. One request that works for 8 s still holds everybody for 8 s. Job
`heavy-caps` now also finds where the image refuses, for one person, for many and for changes, with `/health` asked
meanwhile; then a second container, its shares lifted (`.github/heavy/caps_server.py`), works several heavy requests together, what
WRITES_AT_ONCE is to be set from. In both, `GATEWAY_RPM` is lifted, so the work is measured and not the gateway's pace.
RUN ON GITHUB'S RUNNER, not the release machine, the same day (`docs/release_caps_2026-12-27.json`, `docs/release_caps_busy_2026-12-27.json`
and `docs/release_caps_together_2026-12-27.json`): told busy from 33 requests at once by one person, 49 by many not signed in,
65 with the shares lifted, each with 10 s to try again, `/health` answering every time. Changes by people not signed in are told
busy from somewhere between 9 and 16 at once, after waiting 30 s. The 7 changes at once is now measured, and stays 7: the
reason stands beside it in agentic_core/overload.py. As shipped, the gateway's own pace is met first (FU-3661).

CAPACITY AS AN IVVA CHECK (G127, P18.17 clause 4; FU-3226, FU-3227), 2026-12-25: the capped run is now IVVA's check
`capacity` (agentic_core/ivva/capacity.py; class E3, seat ivva_release_readiness), started only by the Owner
(POST /api/v1/ivva/start {"kind": "check", "check": "capacity"}, then the worker, `python -m agentic_core.ivva.worker`),
or run directly: `python -m agentic_core.ivva.capacity --out docs/capacity_<date>.json` (as root on Linux). It reuses
`scripts/release_caps_measure.py` and adds the drill: it makes a memory group of 1 GiB with no swap beyond it and a CPU
group of 0.25 of one CPU, starts the tree's own uvicorn on the local loopback address inside them in a fresh temporary data root (the
floor only), asks four callers at once on the first read of the register and of the plan, runs the instrument (the
routes five times each, the ramp 1/2/4/8/16), starts the server again and asks one caller alone on each first read,
then removes the groups and the root. Where no group can be made nothing is measured, and it says so. Its figures are
THIS MACHINE's, never the release machine's: every record says so, and the release machine's own run stays the Owner's.
The record `docs/capacity_2026-12-25.json` (a round's machine; real kernel caps, cgroup v1, read back 1024 MiB and 0.25;
no OOM kill; memory at most 339.8 MiB; the working tree of G127 on its base):
- the register's read once computed: a median of 0.0675 s; 16 callers at once not refused, the slowest 1.1476 s;
- the first read of a server just started: four callers at once 48.09 to 48.11 s (one computation), one caller alone
  48.59 s; the plan's 11.41 s and 9.11 s; /health answered all 86 asks meanwhile, the slowest 0.35 s;
- every bound G127 stated held (the kept copy within 2 s; 16 callers, none refused, within 10 s; one computation; four
  within twice one; every first-read caller answered before the 120 s timeout). They are G127's own: FU-2994's ACCEPT
  asks for "a stated bound" and names none, so the verdict does not judge it met, and FU-2994 stays open with FU-3131
  until a person states the register read's bound. The first read's 48 s is reported, not hidden.
The first read shortened twice since, each measured by this same run on a round's machine under the same caps (never the
release machine): G136b, 14.17 to 14.25 s for four callers and 16.24 s alone (`docs/capacity_2026-12-25_g136b.json`); G147,
14.40 to 14.42 s and 13.83 s before its change (`docs/capacity_2026-12-26_g147_before.json`), 3.92 to 3.94 s and 3.75 s after
(`docs/capacity_2026-12-26_g147.json`; the plan's 2.27 to 2.28 s before, 0.84 s after). G147 stated no bound.

THE OWNER'S BOUND ON THE REGISTER'S FIRST READ (FU-3434), 2026-12-26: "set the bound at 10 seconds". It is kept as the
Owner's dated word in docs/FOLLOWUPS.json (owner_words, P18.17); the capacity check reads it there and nowhere else
(agentic_core/ivva/capacity.py owner_bound), judges the slowest caller of the first read by it, and judges nothing met
where no word is recorded. Measured again by the review of G147, three whole runs one after another on a round's machine
under the same caps, never the release machine (`docs/capacity_2026-12-26_g147r_1.json`, `_2`, `_3`):
- four callers at once on a server just started: 4.43, 4.22 and 3.37 s for the slowest; one caller alone 3.11, 2.76 and
  3.09 s; once computed, a median of 0.034 to 0.073 s; 16 callers at once, the slowest 0.91 s; no OOM kill; memory at most 355.9 MiB;
- after a changed plan file, four callers at once: 4.12, 4.33 and 4.62 s for the slowest
  (`docs/capacity_2026-12-26_g147r_changed_file.json`, with a further start each time: 3.55, 3.61 and 3.55 s);
- the machine was busy: 4 CPUs, load averages of 8 to 12 (each record keeps its own), with other rounds' test runs, census
  scripts and page tests running beside it.
Every figure is within the bound. The release machine's own run is still the Owner's (FU-1861).

ONE ENTITY GENERATED UNDER THE CAPS, AND IVVA'S JOB LIMITS SET FROM WHAT WAS MEASURED (G153, P18.17; FU-3435), 2026-12-26:
the capacity check now also starts a fresh server in the same groups and generates one made-up entity end to end
(its journey run, so that every stage from concept to commercialisation is generated and none handed in; the entity
established from it, its app's archetype confirmed, then its website, web app, phone app and repository), then asks the four
writes at once. `python -m agentic_core.ivva.capacity --jobs --out docs/capacity_<date>.json` also measures IVVA's own jobs,
each kind's real work in a child inside the same groups. The record `docs/capacity_2026-12-26_w3503.json` (a round's
machine under real kernel caps, 1024 MiB and 0.25 of one CPU read back; never the release machine; the machine was busy:
4 CPUs, load averages 0.55 before and 0.13 after, so less busy than in the earlier runs):
- the entity finished: 9.1 s for the seven steps (the journey 2.98 s, established 3.42, website 1.01, web app 0.50, phone app
  0.47, repository 0.62, both apps on their archetype's kit); a memory peak of 255.3 MiB; no OOM kill; nothing refused, the four
  writes at once included (the slowest 2.51 s). The earlier runs are kept beside it (`_g153`, `_g153r`, `_w3494`). No model was asked: the native floor wrote it. What a model would change: the journey's
  stages and the website's words are asked of it, one answer after another, each allowed up to 180 s, so seconds become minutes; and a
  model on the machine needs memory of its own beyond the 1 GiB. Neither is in this figure;
- IVVA's jobs, the slowest of each kind over all four kept runs:
  a check 352.3 s (supply_chain_dependency_audit, with the read-only copy a re-verification makes: this run), a request
  1.5 s, an ingest 0.1 s, an entity's own check 2.4 s, the cadence 0.3 s. G120's check of the
  audit's calibrations is new in this run: it took 0.4 s and examined nothing, since no passing calibration is recorded yet.
Each kind's time limit is its slowest figure times 2, up to the next whole minute, in one place
(agentic_core/ivva/job_limits.py, which names the records): 720 s for a check (900 at first, then 660) and 60 s for each of the others
(120 before). A job at its limit fails as "seconds" and its run
says "not finished", with the limit and any row it had filed; it is started again by a person or its trigger. Another
record joins the list and only a slower figure changes a limit; a guard holds them equal.

COST PER ENTITY AND FAIR USE, IN UNITS (G127 with G129 merged; FU-3228..FU-3231): agentic_core/economy/units.py measures
an entity's cost in units (tokens and model calls by provider class from the one tally, its jobs, its stored bytes) and
never in pounds unless a person recorded a dated source price in `docs/UNIT_PRICES.json` (empty: no price is recorded).
Fair use: an entity's included outside-model work a UTC month (units.ALLOWANCE, 100 calls and 250,000 tokens, UNRULED:
the Owner rules them, FU-3231); past it, with the Owner's outside-model switch on, its own work falls back to the native
floor with the sentence; nothing is billed, nothing owed, nothing blocked. IVVA's check `entity_units` reads both.

## The Owner's acts at the first deploy of the finished build (G101)

Each is the Owner's own dated act on the release machine at the first deploy of the finished build; no round, script or
AI takes it, and nothing here sets a switch.

1. THE CHOSEN DUAS' TEXTS, FETCHED BY THE SERVER ITSELF (FU-2992; the Owner's ruling of 23 Dec 2026: all as
   recommended, decision sheet A18). The 150 references the Owner chose (`docs/HISN_SELECTION.json`, sitting D of
   2026-12-22) are in the tree; their texts are on the Owner's laptop only. At the first deploy, on the server: the
   Owner's key for the source in the server's secret store as SUNNAH_API_KEY (never the tree, a file or chat); the
   Owner's dated admission typed at the server's own terminal,
   `python scripts/source_admission.py admit retrieval_sunnah_hisn` (the laptop's admission commit, a43fb700 on the
   branch owner-duas-dec, stays there until this deploy and is not merged before it); SOURCE_FETCH=true for that one
   run only; then `python -m agentic_core.religious_domain.worship.hisn_fetch --as <the Owner's account>`, which
   fetches only the chosen entries, by reference, into the server's data store (never the repository). Afterwards
   SOURCE_FETCH is unset again. The result is recorded on FU-2992 by count only (no text), with the date. Review
   accounts then see each entry labelled "awaiting scholar approval"; THE PUBLIC SEES NOTHING until a scholar on the
   roster confirms the selection and approves each entry's exact text (FU-2991, H09, unchanged).

## The Owner's local preview (W3400, P6.21): a command on the laptop, never a setting

`python -m agentic_core.preview on` shows the Owner, on their own laptop only, every built feature held from the public
(the children's, guardian and recording screens included, with made-up people only) under a PREVIEW banner. It is not a
setting and no deployment can turn it on: the Owner types a word at an interactive terminal, and it lasts as long as
that window. It refuses to start on any machine this guide configures (`ENVIRONMENT` production, a container, CI, the
release machine's role, data root or page origins, its host over SSH or Remote Desktop, a cloud machine) and wherever `AUTH_ENABLED`, self-serve sign-up, real money or the
external-provider switch is on, or an outside sign-in provider is named; it reads those switches and sets none. It
serves this machine's loopback address only, uses its own store of made-up people (`PREVIEW_STORE`, else
`.workstation_preview` in the home folder), refuses every outside connection and program start, and releases nothing.
Nothing here changes for a deploy.

The adviser demo is laptop-only too: `python scripts/demo_backend.py` serves the built pages and the platform on
127.0.0.1:8040 from its own store of made-up records, with sign-in off and no held switch set, and
`python scripts/demo_autopilot.py` walks it in a browser window in about 7 minutes. Neither is part of a deploy.

## The job store's switches added in G59: each off until the Owner turns it on

These are the job kinds' switches (`agentic_core/organism/jobs.py` JOB_KINDS), set in the heartbeat's job switches,
never in the environment. Each is off by default, and no round turns one on.

- `auto_notifications_digest` (job kind `notifications.digest`, FU-2278): each person's collected notices are gathered
  into their digest at their time by the job; while it is on, opening the notices only reads them. Off, the first read
  after a person's digest time gathers it, as before.
- `auto_entity_commission` (job kind `entity.commission`, FU-2623): an entity's commission, enqueued by its founder,
  is composed on the native floor over the entity's own records and delivered as a draft; never an outside model,
  never code.
- `auto_organisation_observation` (job kind `organisation_observation`, FU-2717): the AI CEO's observations, counted
  for each entity once a UK day; it stops with the loop's suspension record. From G112
  (FU-3172) the same run re-reads each designed entity and files the designer's proposals (a role change read from its
  seats' outcomes, or a latent role whose condition is met): proposals only, each applied by nobody but the entity's
  owner with a person's approved Change Control record. Each proposal is also proposed as a commission of its scope for a
  person to decide (G145, FU-3175); no job works on one.
- `auto_role_duties` (job kind `org.role_duties`, G110b, FU-3167): each active role's recurring duties that are due,
  filed as assignments of their entity, and each standing IVVA finding filed to the role that owns it. It accepts nothing.
  A person opens each, by hand or by the standing order their organisation's owner gives in person for its standing
  duties (G145: POST /api/v1/org/{vsb_id}/duties/standing-order, the id typed back, at most 92 days, withdrawable; none by
  default; read again at each job's claim); the named person accepts or returns each draft. Off, nothing is filed or
  opened by itself, order or no order, and work already opened on an order waits unclaimed; work running on an order when
  the switch, the order or its giver goes ends as failed and delivers nothing.
- `auto_ivva` (job kinds `ivva.check`, `ivva.request`, `ivva.ingest`, G119a, FU-3200): IVVA's runs, each started
  by the Owner (POST /api/v1/ivva/start) and run as the platform's ivva identity, read-only; nothing schedules one.
  They run only by the Owner's command on a development machine (`python -m agentic_core.ivva.worker [--once]`);
  the server's beat never claims one.
  Off, a started run waits queued and the agency's status says so. The ivva identity is made by the Owner's command
  (`python -m agentic_core.auth.entity_service make platform --ivva`).
- `auto_ivva` also arms IVVA's triggers (G119b, FU-3204, FU-3205; decision 5): on a change, the Owner's landing
  command (`python -m agentic_core.ivva.worker triggers --since <old HEAD>`) FILES one slice check for each slice a
  landed commit touched that IVVA has checked; on a fix, it FILES the re-verification of each row IVVA found that the
  owning role closed as fixed, against the commit that fixed it. Each only files a check (a run record and its one job);
  off, nothing files itself. A trigger never files a request for a verification session: the Owner starts one.
- `auto_ivva_cadence` (job kind `ivva.cadence`, G119b, FU-3206): IVVA's cadence, behind auto_ivva as well; with both on
  the beat enqueues one cadence every `IVVA_CADENCE` days (7 by default), which the Owner's worker claims and which only
  files each registered whole-repository check as a run. Off (the default), nothing is filed on a schedule.
- `auto_ops_diagnose` (job kind `ops.diagnose`, FU-2540): with it on, the beat enqueues one native diagnosis for each
  open incident whose diagnosis reads "cause not established".
- `auto_ops_recover` (job kind `ops.recover`, W2110): a typed recovery action a job names, run only under a person's
  standing approval (`agentic_core/ops/run.py`).

The immune reflex's defences are held for a person (FU-2476, the Owner's decision C1): the Owner approves the UK day's
held list at their own terminal with `python -m agentic_core.ops.immune_approvals approve-day` (sign-in off; with
sign-in on, a person decides each on Change Control's decision page).

## The migration's heavy tools added in G60: five switches, each off until the Owner turns it on

Each heavy tool is a separate service on a loopback address, or a library in its own pinned worker environment, and
nothing of any of them is in the product's image, venv or locks (merged round G60, P16.34-P16.38). Installing a
runtime (Java for the change-capture and text services, the process-mining service's image, the two pinned
environments) and starting a service are the Owner's acts at a Sitting; no round installs, downloads or starts one.
Each switch is a protected setting, among `contain.SWITCHES` (never handed to a contained process), read as exactly
`true` and nothing else, and off by default; with it off the tool's recorded fixtures are the only thing read.

- `SERVICE_CDC` (P16.34): the database change-capture service (Debezium on Kafka Connect, Java), reached at
  127.0.0.1 or ::1 only. The connector's configuration is checked before any change is read: a loopback reference
  database of made-up records, `read.only` true, and its password only through a configuration provider, never in
  clear (the database's credentials never pass through the product). Captured changes land in staging through the
  screens, as a polled cursor's would.
- `SERVICE_TIKA` (P16.35): the document text-extraction service (the Apache Tika server, Java), loopback only; a file
  is sent only after the migration screens passed it (or a person released it), as its screened bytes.
- `SERVICE_PM4PY` (P16.36): the process-mining service (PM4Py, AGPL), loopback only, never imported, linked or copied;
  synthetic event logs only. Production use waits on the Owner's licence choice at release (OD-O4).
- `WORKER_OPENLINEAGE` (P16.37): the lineage-event library's own environment (`locks/worker/openlineage.txt`,
  pending), started only for an offline evaluation of the ledger's own lineage export, and only once a person has
  promoted its lead; nothing is emitted to any outside host.
- `WORKER_DUCKDB` (P16.38): the fast-profiling library's own environment (`locks/worker/duckdb.txt`, pending),
  started only on a copy of a staged file, and only once a person has promoted its lead; it never writes a zone.

## Migration pulls (G96): one switch, off until the Owner's word

A pull reads a customer's records where they live: a paged REST API, an SFTP folder, or a PostgreSQL or MySQL/MariaDB
database (`agentic_core/migration/sources/remote.py`). Every pull leaves through one gate,
`agentic_core/adapters/pull.py`, and nothing else under `agentic_core/migration/` opens a connection (P16.17, P16.18,
P16.27).

- `MIGRATION_PULL_ENABLED`: left unset by the image and by `startup.sh`, so it is off, and every pull is refused before
  anything is opened, the loopback included. It is a protected setting, among `contain.SWITCHES`, read as exactly
  `true` and nothing else. Switching it on is the Owner's word (P16.27), never a round's.
- `MIGRATION_OWN_NETWORKS` (G149, FU-3073): unset, so no private address is opened, whatever a mandate says of the
  customer's own network. The operator allows one with an entry `<mandate id>|<host>|<private block>` (comma-separated):
  that mandate, that host and addresses inside that block only, read again at every hop and every request.
- The hosts a pull may open are the mandate's own: the `hosts` each source of the mandate names, written by its
  representative. A redirect or a next page to a host off that list is refused. In a test, and in a contained process,
  only `127.0.0.1` or `::1` is opened.
- A source names its credential only (`credential_ref`, of the form `MIGRATION_SECRET_<NAME>`); the value lives in the
  machine's secret store, is read at the call, is sent to the first host only, and is never kept or logged.
- `MIGRATION_CREDENTIALS_FOR` (G195, FU-3530): unset, so no credential is sent. The operator says whose each one is with an
  entry `<mandate id>|<host>|MIGRATION_SECRET_<NAME>` (comma-separated); any other mandate or host naming it is refused.
- The representative starts a pull with `POST /api/v1/migrations/{mandate_id}/sources/pull` (`source_id`, `kind`, `config`,
  and `object` for a database table only: a folder or an address is read whole). What came is landed in the mandate's raw zone as one file, each record
  with its own reference; the checkpoint moves only once that file is there. No page offers it yet (FU-3660).
- The SFTP client and the PostgreSQL and MySQL/MariaDB drivers are not in the product's image, venv or lock: each
  would run in its own environment behind the worker runner, installed at a Sitting (FU-3042). Until then those pulls
  are refused after admission, saying so.

## An older copy of the ledger put back (G149, FU-3074)

- `INTEROP_WITNESS_DIR`: unset. The length and last hash of the ledger's append-only records (every ended grant, stop and
  revoked peer) are held in the running process's memory, so an older copy put back while the platform runs is refused.
  ONE PUT BACK WHILE THE PLATFORM IS STOPPED IS NOT SEEN unless this names a folder on another disk than `DATA_DIR`. A hand
  that reaches both disks, or empties that folder, is not seen either. The Centre page (Stops standing) says which of these holds now.
- An organisation's standing order for its roles' duties (`org/<id>/standing_order.json`, G164) is witnessed the same way:
  an older copy put back over a withdrawal opens nothing. While the platform runs this needs no setting; across a restart it
  needs this folder. Put the newest copy back; if there is none, the order is given again once its witness file is removed
  while the platform is stopped.
- A normal restart, an update, a restore from the platform's own backup (which never puts these files back) and a move of the
  whole `DATA_DIR` to another machine, with or without the witness folder, all open as before.
- WHEN IT REFUSES ("older than what this platform last read of it"), every stop stands and no grant is current. What to do:
  1. Stop the platform. Put the newest copies of `mcp/grants.json`, `mcp/grants.ends.jsonl` and
     `interop/peer_revocations.jsonl` back under `DATA_DIR`, and start it again.
  2. If there is no newer copy (a disk restored from an older image): read what was ended or stopped since that copy, then,
     with the platform stopped, take the two files whose names end `.witness.json` out of the witness folder and start it. The
     older record is then taken as it stands, so end again every grant, stop and peer that was ended since.

## The evaluation harness added in G98: one switch, off until the Owner turns it on

- `WORKER_INSPECT_AI` (P15.15): the evaluation harness's own environment (`locks/worker/inspect_ai.txt`, pending: the
  library is not on the machine, and installing and pinning it is the Owner's act at a Sitting). A protected setting,
  among `contain.SWITCHES`, read as exactly `true` and nothing else. With it on and the lock pinned,
  `python -m agentic_core.lab harness calibration` (or `env:<set>`, `review:<discipline>`) runs on a development worker
  only: through `ext_runner`, in its own process with the network none, over end states the platform already recorded.
  Its result is a lead's evidence, never a promotion.

The protocol lab (P17.34) has no switch: `python -m agentic_core.lab run E4` (E5, E6), `overhead` and `revision` are the
Owner's commands on a development worker, and no route or job runs them.

## Payments & money safety (READ BEFORE LAUNCH)

The payments rails (`agentic_core/api/v310/payments.py`) operate in modes
`simulation → test → live_gated → live`. **Live charges require ALL THREE: `REAL_MONEY_ENABLED = True` in code (`agentic_core/economy/owner_payments.py` — a reviewed code change, currently `False`), a `sk_live_` key, AND
`STRIPE_LIVE_ENABLED=true`** — otherwise the code refuses to move real money. While the constant is `False`, a live key reports `live_gated` whatever the env switches say.

- Keep money **virtual/simulated**: leave `STRIPE_SECRET_KEY` unset (or a `sk_test_` test key) and
  **do not** set `STRIPE_LIVE_ENABLED`.
- ⚠️ **Security finding:** a real `sk_live_` key currently lives in the local (gitignored, untracked)
  `.env` and is auto-loaded at boot. The payments code correctly *gates* it (refuses to charge), but
  the recommendation stands: **swap the local `.env` to a `sk_test_` key.** Never commit `.env` (it
  is gitignored), never set `STRIPE_LIVE_ENABLED`, and never deploy the live key to Render.

### The fee postings reconciled, read only (W1786)

Model C is in force for new entities from the day round W1786 states (the Owner's decision 4 of 2026-11-27): the
date is v2's `effective_from` in `agentic_core/economy/price_catalogue.json`, and v1 is closed to new entities from the
same day while it stays in force for every entity made under it. To check that every virtual platform-fee posting
matches the rule of the price version it names, run on the server, as often as wanted:

    python scripts/pricing_reconcile.py --data-root "$DATA_DIR"          # add --json for the whole answer

It writes nothing. For each fee posting it recomputes the fee from that cycle's recorded intake, costs and reserve
under the posting's own version (a posting from before postings named their terms is read as v1-ruled-2026 and said
so), and lists any posting that differs (an amount altered by hand), any posting or entity whose terms cannot be
resolved (never guessed), and any posting made under other terms than the entity's at the time. Exit 0: everything
reconciles; 1: something is listed for a person to read; 2: it examined nothing or could not read the catalogue.
Nothing is repaired: a listed posting is a person's to look into. Money stays virtual.

## The read-only MCP server: built, held, and only on the platform machine (W2903, MCP-A03)

`python -m agentic_core.mcp serve --grant ID` serves the platform's metadata (its resources and contracts, the plan's
item ids, and one entity's overview and cascades) over stdin and stdout to an MCP host the Owner runs on the same
machine. It opens no port and connects nowhere. It refuses to start unless docs/PERMITTED_USE.json's row
`mcp_host_owner_machine` carries the Owner's dated decision and admission true; it is false (OD-M2, ruled "not now",
11 Dec 2026), so today it never starts. A grant is made at the platform machine's own terminal
(`python -m agentic_core.mcp grant --scope platform|entity:<vsb_id> --days N`, at most 30 days): an entity scope only
by the entity's owner, never by an administrator for someone else's entity; a platform scope only by an administrator
(or the one person, with sign-in off); no person scope. The grant records the sign-in mode and a digest of the data
root, and serving refuses a mismatch. **Honest limit:** a terminal check cannot prove a person. A grant has the same
standing as the Owner's other terminal records. **Owners other than the Owner** get no MCP before Phase B: a grant
needs the platform machine's terminal and the entity's ownership. Nothing about a person, and no children's, care,
religious, legal or money material, is ever answered: those forms and resources are excluded, and every answer is
screened before it is written.

## Remote access to the read-only MCP server: built and OFF (G95, P14.10)

`python -m agentic_core.mcp serve-remote [--port N] [--resource ADDRESS]` serves the same read-only surface over HTTP
to an MCP client a signed-in person allows, for that person's own records only. It is a process of its own on a
loopback port of its own (8712 unless told otherwise); the platform's own app has none of its paths. It refuses to
start, binding nothing, unless all three hold: the switch MCP_HTTP is on, sign-in is on, and docs/PERMITTED_USE.json's
row `mcp_remote_host` carries the Owner's dated decision. None holds today, and each is the Owner's alone. The three are
read again at every request: the moment one ends, the next request gets 503, every session closes and every token is
revoked.

What the Owner does once it is allowed: list the client at the terminal with the exact address it is sent back to and
the origin it calls from (`python -m agentic_core.interop peers add --label L --kind mcp_client --protocols MCP
--redirects R --origins O`), and put a TLS proxy in front, naming its public address with `--resource`. Each person
first makes their own grant at the platform machine's terminal (`grant --scope person`), then signs in at the consent
page with their own password and second factor. A token lasts an hour at most and is not renewed. To end access: revoke
the grant, revoke the client, sign out everywhere, or stop MCP (`python -m agentic_core.interop stop protocol:MCP`).

**Honest limits:** behind a proxy every caller has the proxy's address, so the count of failed sign-ins per address is
shared by all of them (the count per name is not). What a client reads leaves the platform for that client's own model.
Its transport has not been read against the published revision nor driven by the official client (FU-3051): do both
before the switch is ever turned on.

## Watching the deploy: an outage is alerted, route failures are recorded

Every route failure is recorded in the outcome ledger (`agentic_core/api/operational_excellence.py`) and in the
event chain, and shown on the Operations page (`/operations`). The platform sends no failure to anyone. What
reaches the Owner is an outage, through the smallest addition for the first deploy, set up and driven on
2026-11-22 (step 10; FU-1095, closed W1234):

1. An uptime check on `/health` from OUTSIDE the machine, in your own cloud account beside the billing alert,
   e-mailing you when it fails. A boot failure cannot report itself, so the check must not run on the machine it
   watches.
2. Name it in the deploy dry run. Drive it once at the deploy, with you watching: stop the service, see the alert
   arrive, start the service, see it clear. Driven on 2026-11-22 (step 10).
3. `/health` returns a fixed body, so the check sees only a process that is dead or unreachable. A process that is
   up and failing its routes still answers it; those failures are read on the Operations page.

The check, its address and its e-mail are yours to set up: this platform sends nothing.

## Verify before deploy

```bash
python -c "import agentic_core.app_mvp"                       # backend imports/boots
python -m pytest integration_tests -q                         # integration suite (its conftest isolates the stores; AI_DISABLE_LOCAL=1 → fast)
npm ci && npm run build --workspace=apps/workstation-superapp   # frontend tsc + vite build, as CI
```

CI (`spine.yml`) runs on every push to `main` and every pull request to `main`: the backend boot and suite on
Linux, the import check, the browser smoke, and the frontend build and rendered tests. Require it green before
promoting a deploy.
The browser-smoke job also measures the appearance (W2403): `scripts/appearance_smoke.mjs` loads each deep route of
the smoke in dark and in light at 375 and 1280 pixels and says which of its checks ran and passed (the appearance,
page-level overflow, text contrast, the 12px floor, the focus ring, motion under reduced motion, console errors); it
uploads screenshots of the failing combinations only when a check fails, kept 3 days, and nothing on a green run.

### Windows before each merge (W1678, 2026-11-28)

The Owner's rulings of 2026-10-12 and 2026-10-13 made the suite on Windows (the job "Backend on Windows") required
for a merge to `main`. On 2026-11-28 the Owner accepted option A of the private-repo plan and its decision 2: the
suite runs on Windows on demand, before each merge, and not on every push or nightly (a nightly run would test
`main`, not the branch being merged). Once the repository is private, Actions minutes are paid, and a Windows minute
costs more than a Linux one. So Backend on Windows runs only in a run started by hand with `windows` true, and a
merge to `main` follows these steps:

1. The session that asks for the merge starts Spine CI on the branch to be merged with `windows` true:
   `gh workflow run spine.yml --ref <branch> -f windows=true`, or on GitHub: Actions, Spine CI, Run workflow, with
   that branch chosen and "windows" ticked.
2. The merge waits until that run has finished with every job green, Backend on Windows among them.
3. Only the commit that run tested is merged. A commit pushed to the branch after it needs a new run.
4. A pull request's own runs show Backend on Windows as skipped. A skipped job is not a pass, and no merge rests on
   it.

The suite runs in two parts at the same time on each system (G192, W3537, 2026-12-27): "(1)" and "(2)" after the job's
name. Each test is in exactly one part, by a hash of its name (`--suite-part` in `integration_tests/conftest.py`), so a
part that is green is half an answer and the merge waits for both. A test that fails is named in the log when it fails
("FAILED NOW" and its name), so a part that its time limit ends still says which tests failed. By hand,
`python -m pytest integration_tests -q --suite-part 1/2` runs the first; without the option the whole suite runs.

GitHub offers a run started by hand only once the workflow on `main` carries the `workflow_dispatch` trigger, so the
merge that first brings this workflow to `main` cannot be preceded by such a run. For that merge, the session starts
the run on `main` with `windows` true straight after the merge, and the next merge waits until it is green.

Runs are grouped by workflow and ref: a pull request's runs are one group, and a run started by hand on its branch
is another. A newer push to a pull request cancels its run still in progress; a run on
`main`, or one started by hand, is never cancelled once it has started. Every job has a time limit
(`timeout-minutes` in every workflow), so a hung job stops at its limit, not at GitHub's 6 hours. The limits were set
from the job times measured on the public runners in November; once the repository is private, the session reads
the first runs' job times against them. `documentation_sync.yml` runs weekly, on Sundays, and when started by hand,
and on no push. `release_image.yml` (W1823, integrated in M21) runs on no push: only on a pull request to `main`
that touches the image or what deploys it, and when started by hand, since a build and boot of the image costs
Actions minutes. `act8_live.yml` (G100, on the Owner's word of 2026-12-23, "act 8 in CI ok") runs only when started
by hand, never on a push or a pull request: it runs act 8 of `docs/OWNER_SITTINGS.md` (the two separate services,
Twenty and ERPNext, from their releases' pinned images at 127.0.0.1 only, with made-up records) and says only the
loader's and the live test's lines in its summary; once it is on `main`, `gh workflow run act8_live.yml --ref main`.
`heavy_tools_live.yml` (G102, on the Owner's ruling of 2026-12-23, decision sheet A2 and A3) runs the same way, only
when started by hand: seven jobs, each tool in its own environment on its own runner (the Tika server and Debezium on
Kafka Connect from their projects' pinned images at 127.0.0.1 only, PM4Py behind the kit's small service in its own
hash-pinned environment, and Docling, the lineage library and DuckDB each in its own hash-pinned worker folder with
the network none: the lineage library under the sandbox block; DuckDB and Docling, which load native code the block
refuses, held by the operating system instead, in CI only, on the Owner's ruling of 26 Dec 2026, "Keep the block"; and,
since G151, the release image under 1 GiB and 0.25 of one CPU), on made-up records, never touching the product's lock; it says only
`scripts/heavy_ci.py`'s lines in its summary; once it is on `main`, `gh workflow run heavy_tools_live.yml --ref main`.

Read on 2026-11-28 by the Owner's local session, on GitHub's own documentation pages, and cited here (W1696): a run
started by hand is offered only once the workflow's `workflow_dispatch` trigger is on the default branch (`gh` can
start it on another branch with `--ref`); a concurrency group cancels the waiting run for the newest (the report's
words: queue: single; queue: max up to 100); and GitHub Free includes $12 a month of compute for private
repositories, as money and not minutes, a Linux 2-core minute at $0.006 and a Windows 2-core minute at $0.010. The
first is why the merge that first brings this workflow to `main` cannot be preceded by a run started by hand; the
second is why only the newest waiting run is kept, as the Owner accepted for `main` on 2026-11-28; the third is why
a Windows minute costs more than a Linux one.
