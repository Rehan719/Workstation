# Workstation

**AI-mediated workspace for moving ideas from concept to commercial output.**

Version: 1.0.0 | Status: working end-to-end across 4 Realms × 6 Domains, on the Owner's own machines only. Nothing is
public. Sign-in, self-serve sign-up, outside AI, real money and the sole-trader pack's server switch are off by default
(Owner policy), and the money is virtual.

---

## What it does

Workstation gives you an organised AI workspace structured as a living virtual company. You enter via an AI avatar/CEO, pick a **Realm** (Enterprise · Learning · Developing · Scholarship) and a **Domain** (Religion · Science · Education · Law · Employment · Care), and take a challenge through the **Genesis journey**:

```
Concept → Research → Model·Simulate·Rank → Design → Operations → Commercialise → a LIVING VSB enterprise
```

Every deliverable is produced **in-house first** on Workstation's own native AI fabric (owned models, orchestration, and structured engines — external providers are optional, never required), gated by an owned QMS + compliance screen, persisted, exportable, and — for an established enterprise — shipped as a version-controlled entity repository (docs + website + web app + mobile scaffold + board pack) that keeps living: autonomously operated, screened, and evolved under arms-length change control.

## The areas

- **The six domains** (`/domains`): Religion (with the Qur'an education platform at `/qep`), Science, Education,
  Law, Employment and Care. Each hub has its form tools; the Science hub has the tabs Discover, Review, Investigate,
  Explore, Manage and Verify.
- **Genesis and the entities** (`/genesis`, `/vsb`): a challenge taken from concept to a living virtual business,
  with its Board, its virtual economy, its organisation (channels, assignments, knowledge, meetings, communities and
  mentoring) and its support record.
- **Operations** (`/operations`, `/support`): route failures, incidents, diagnosis, snapshots and support.
- **Governance** (`/governance-hub`, `/change-control`): the audit trail, compliance and every approval, each decided
  by a person.
- **Resources** (`/resource-fabric`, `/native-ai`): the in-house AI, its registrations and the CPU lab.
- **The sole-trader pack** (`/sole-trader`): a bank export read into a ledger and a tax-year summary. It runs on the
  Owner's own install; a server serves it only if the Owner turns it on. It files nothing and is not advice.

## What you can do today

| Action | Where | Backend |
|---|---|---|
| Talk to AI CEO (chat + blueprint generation) | `/ceo`, `/creator` | Real — SSE streaming |
| Create and run a Project through its lifecycle | `/projects` | Real — file-persisted JSON |
| Generate Business Model, Tech Spec, Pitch Deck, etc. | `/factory` | Real — streaming AI |
| Run a domain simulation trace | `/reactor` | Real — streaming AI |
| Run a prompt evolution tournament | `/incubator` | Real — AI ranked variants |
| Upload documents → multi-format AI synthesis | `/synthesis` | Real — Report, Presentation, Business Model |
| Real-time system vitals (CPU, memory, projects) | Dashboard | Real — psutil + WebSocket |
| 25 domain form tools + iterative refine (QMS + compliance gated; the count is the tool registry's, W662) | `/religion` etc. | Real — in-house AI, honest provenance |
| Genesis journey → establish a living VSB enterprise | `/genesis` | Real — simulated candidates, shipped repo at birth |
| Entity economy (virtual WST), Board/Chief governance, marketplace | `/vsb`, `/economy` | Real computation — virtual currency only |

## What is not yet built / not enabled

- Multi-user mode is BUILT but OFF by default (`AUTH_ENABLED` — an Owner policy switch; `/login`
  is the front door, self-serve signup is separately gated by `SELF_SERVE_SIGNUP_ENABLED`)
- Real-money rails (the WST economy is **virtual/simulated only** — Stripe/KYC stay Owner-gated). Real money is off
  in code (`REAL_MONEY_ENABLED = False`), and outside AI is off unless `AI_ALLOW_EXTERNAL=true` and a key is set
- Held features: a feature that is built but not released to the public is held, and its page says so. Each hold is
  a row of `docs/HOLDS_REGISTER.json`. Live meetings, the Science review tabs, the read-only MCP server and the
  outbound MCP client are among them. Only the Owner sees held features, in the local preview (below)
- Simulated parts say so: Genesis's candidates are simulated, the economy is virtual, and migration sources are
  synthetic. A real customer's import waits for sign-in and the Owner's dated release
- Database (file-based atomic JSON persistence — functional, not queryable at scale)
- Native mobile app (entities ship a PWA scaffold, not a store app)
- Analytics, and alerting on a failing route: route failures are recorded, not alerted. Every route failure is
  recorded in the outcome ledger and the event chain and shown on the Operations page, and the platform sends
  nothing. An outage is alerted: since 2026-11-22 an uptime check from outside the release machine reads
  `/health` over HTTPS every five minutes and e-mails the Owner when it fails (`docs/DEPLOYMENT.md`, step 10)

## Run locally

### Prerequisites

- Python 3.12 and Node 20 (the versions CI uses)
- Nothing else is required — the platform runs on its own native AI fabric out of the box
- Optional: an Anthropic/OpenAI API key or [Ollama](https://ollama.com) (`ollama pull` the small local model you chose, then name it in OLLAMA_MODEL)
  for richer external-model output — never a dependency

### 1. Clone

```bash
git clone https://github.com/Rehan719/Workstation.git
cd Workstation
```

### 2. Configure environment

```bash
cp .env.example .env
# Optional: set ANTHROPIC_API_KEY / OPENAI_API_KEY for external-model output.
# Leave unset to run fully in-house on the native fabric.
```

On your own machine, change the copied line `ENVIRONMENT=production` to `ENVIRONMENT=development`: production is a
server's setting, and on a production machine what runs on the Owner's own install only (the Owner's archive and own
fields, the matter's clerk, the sole-trader pack) does not run. On Windows, `setup.ps1` makes the `.env` with
`development` for you. An `.env` you already have is yours to change.

### 3. Backend

```bash
pip install -r requirements.txt
uvicorn agentic_core.app_mvp:app --reload --port 8000
```

API docs: http://localhost:8000/docs

### 4. Frontend

```bash
npm ci                                               # at the repository root, from its one lock file
npm run dev --workspace=apps/workstation-superapp     # the dev server; it sends /api to :8000
```

App: http://localhost:5173

To build the pages as CI does (`dist/`, which the backend then serves from `/`):

```bash
npm ci
npm run build --workspace=apps/workstation-superapp
```

Do not run `npm install` inside the app's folder: it writes a second lock file and ignores the root's.

### 5. Verify it works

1. Open http://localhost:5173
2. Navigate to **Enterprise** realm
3. Click **Create Enterprise Project** → fill in title, click Save
4. Click **Run** on your project → a real AI document streams in (~20–40 seconds)
5. Click **Download** → `.txt` deliverable saved locally

Or go straight to `/factory` → New Production Line → Business Model → Produce.

The default appearance is light. A saved choice of dark is kept.

### 6. Run the tests

```bash
pip install pytest pytest-xdist==3.8.0
python -m pytest integration_tests -q -n 4                 # the backend suite, as CI runs it
npm run test --workspace=apps/workstation-superapp          # the frontend's rendered tests
```

The suite's conftest gives each run its own data folder and refuses to run against the real store. To run a few
tests by hand, point every store at a fresh empty folder first (`DATA_DIR`, `WORKSTATION_DATA_DIR`,
`WORKSTATION_UEG_PATH`, `LISTINGS_DIR`, `PROJECTS_DIR`) and set `AI_DISABLE_LOCAL=1`. `python scripts/followups.py
check` checks the register of open work.

### 7. The adviser demo (offline, on the Owner's laptop)

```bash
python scripts/demo_backend.py seed        # once: a made-up example in the demo's own store
python scripts/demo_backend.py check       # PASS or FAIL per item, then READY or NOT READY
python scripts/demo_backend.py             # the built pages and the platform on 127.0.0.1:8040
python scripts/demo_autopilot.py           # the walk-through in a browser window, about 7 minutes
```

The demo backend uses its own store (never the Owner's data), keeps sign-in off and sets none of the held switches;
it needs the built pages. `prepare` fetches, once and online, the text the Qur'an search and studio show. The
autopilot has seven stops of about a minute each; `--minutes N` sets the whole walk, `--search WORD` (or
`DEMO_SEARCH`) changes the search word (default "guidance"), and `--live` adds one short live step with the local
model. It needs Playwright for Python and its chromium, and opens no page off this machine.

### 8. The Owner's local preview

```bash
python -m agentic_core.preview check       # READY, or each reason it would refuse
python -m agentic_core.preview on          # type PREVIEW when asked; then open http://localhost:8050
```

Preview shows the Owner every built feature that is held from the public, with made-up people only, under a
PREVIEW banner. It is a command, not a setting: it lasts as long as its window, serves this machine only, uses its
own store, connects nowhere, and approves or releases nothing. It refuses to start on a server, in a container, over
a remote session, or while sign-in, sign-up, real money or outside AI is on. It shows the built pages, so build them
first (step 4).

## Deploy

**Frontend: Vercel is RETIRED (Owner, 2026-10-07).** Its config is archived at
`_archive/deployment/vercel/workstation-superapp.vercel.json`. The planned target is **Google Cloud Platform**
(free tier), with separate **development**, **beta** and **release** channels. The image is built: one container
serves the pages and the API together. It was booted in a dry run on 2026-11-20 (W1128): built in 206 seconds,
healthy 8.3 seconds after it started, at 253 MiB of memory under a 1 GiB cap. The project, its billing and the
deploy itself are the Owner's; see `docs/DEPLOYMENT.md`. Locally the frontend runs with `npm run dev` (the Vite
proxy sends /api to :8000), and `npm run build` produces the static `dist/`.

**Backend → Render** (an earlier path, kept; the plan's target is Google Cloud, above)

`render.yaml` is committed. Connect the repo in Render dashboard; no AI key is required (the backend serves on its native fabric). An `ANTHROPIC_API_KEY` / `OPENAI_API_KEY` is used only when `AI_ALLOW_EXTERNAL=true` — see `docs/DEPLOYMENT.md`.

## Architecture

```
agentic_core/          — FastAPI backend (the real code)
  app_mvp.py           — entrypoint; 1373 API operations (method+path; 1259 distinct paths, /api/ only — the SPA catch-all mounts only when the frontend is built), boots clean
  ai/                  — the NATIVE fabric: owned models, orchestration, swarm, memory, homeostasis
  ai/gateway.py        — in-house-first routing (native fabric → optional external providers)
  gaas/v5/             — constitutional interceptor engine + hash-chained UEG audit log
  organism/            — biomimetic systems: nervous, immune, self-healing, ATP,
                         heartbeat (continuous circadian autonomy)
  projects/api.py      — Project CRUD + SSE AI workflow + lifecycle
  api/genesis.py       — Concept → Design → Commercialisation journey orchestrator
  api/board.py         — Board of Directors (Chief = owner's digital twin, above the AI CEO)
  api/economy.py       — living VSB economic metabolism (virtual/simulated currency only)
  api/transformation.py — live vision → realisation → transformation engine
  api/forge.py · api/resource_fabric.py — digital-resource pipelines + reconfigurable resource fabric
  api/integration_surface.py — federates 18 frontend endpoints to real backend data
  synthesis/ · api/intelligence.py — multi-format synthesis + cognitive/MJM/Nexus engines
  preview/             — the Owner's local preview (a command, never a setting)
  science/ · lab/      — Science search, verification and reviews; the CPU lab
  ops/ · support/      — incidents, diagnosis, snapshots, verification and support
  migration/           — mandates, file and SQLite sources, staging, the authority register, the blueprint and assimilation
  org/ · live/         — the organisation: assignments, knowledge, meetings, mentoring
  mcp/ · assurance/    — the read-only MCP server and outbound perimeter; each entity's assurance profile

apps/workstation-superapp/  — Vite + React 18 + TypeScript frontend
  src/App.tsx          — 100 routes (the only file in src/ that defines any; recomputed by scripts/readme_figures.py)
  src/pages/           — Enterprise, Learner, Developer, Scholar realms
                         + domain hubs + all product pages
```

> Verified in CI on every push: backend boots clean; **4,060 integration tests collected** (counted by `pytest --collect-only` on 2026-12-26; collected, not passed: this count was not run here, and the last full run counted in this file passed 1,330 with 16 skipped, before W1192's commit on 2026-11-22; the whole suite runs on the build server on Linux on every push and pull request to main, and on Windows in a run a session starts before each merge, by the Owner's decision of 2026-11-28 (W1678; the steps are in `docs/DEPLOYMENT.md`, "Windows before each merge"); both are required for a merge, and the local full run is retired by the Owner's ruling of 2026-10-13; the figures above it are recomputed by `scripts/readme_figures.py` and asserted by the suite, so they cannot drift again — this one is dated because a test count is only true of a tree); production
> build (`tsc && vite build`) succeeds.

Data persists under `data/` as atomically-written JSON files. Each write holds an operating-system file lock
(`store_lock` in `agentic_core/config.py`). The system lets go of it if its holder dies, so a lock is never left
stale and never needs breaking.

## Approvals and access

- **Only a person approves.** No AI, model or machine rule approves or decides a change: its verdict is a
  recommendation, and a person decides. A loop cannot close a person's commission. With sign-in off, the Owner
  decides at the machine's own terminal (`python -m agentic_core.ops.approvals decide <id>`).
- **Ownership is checked by account id**, never by a name, so a reused or changed name reaches no one else's records.
- **Gates fail closed.** If a money or Board check cannot run, blocks, or gives an unclear answer, the act is refused
  and nothing is moved or recorded.
- **Children.** Children's features are held from the public. The named safeguarding lead is "the Owner".

## AI resources (in-house first)

Workstation's ★ critical mandate is that its AI is its **own reconfigurable resource** — models,
orchestration, and swarm are native, not API wrappers. The gateway routes:
1. **Native fabric** — owned models + the structured engine; always available, honest provenance
   (`served_by` on every response)
2. **External providers** (optional, labelled `is_external`) — Anthropic / OpenAI when a key is
   set, Ollama when running — enrichment, never a dependency

## Roadmap

The live, authoritative roadmap is the **Living Plan** (`docs/WORKSTATION_IDBO_LIVING_PLAN.md`, served at
`GET /api/v1/plan`). The delivery plan's status is generated on every register change, in the PLAN NOW block of
`docs/FABLE_DELIVERY_PROMPT.md`, and every open task is a row in `docs/FOLLOWUPS.json`. Each round's own record is
its commit message; `docs/AUTONOMOUS_PROGRESS.md` is the cycle log up to 2026-10-03, and the older `ACTION_PLAN.md`
is archived under `_archive/docs/`.

Where it stood on 2026-11-22, from that generated block: **97 of 119 plan items done.**

| Phase | Done | Left |
|---|---|---|
| P1 | 18 of 18 | 0 open |
| P2 Reach and disclosure | 39 of 41 | 2 open |
| P3 Capability | 30 of 32 | 2 open |
| P4 The Owner's switches | 3 of 6 | 3 open |
| P5 Commercialisation, rehearsed on virtual WST | 7 of 22 | 15 open |

The fourth phase is the Owner's six switches: sign-in, self-serve sign-up, external models, managed Postgres, the
production deploy and real money. Three of them, external models (P4.3), managed Postgres (P4.4) and real money
(P4.6), are done as dated boundaries in the vision's section 18, with their switches off and nothing deployed. By
the Owner's ruling of 2026-11-19 the switches proceed in order, each once its pre-flight is built and measured, with
AI agents standing in for invited people; the deploy, the external-model key and real money stay the Owner's, and
real money stays off until a compliance and KYC review by qualified people. The Owner has ruled since that sign-in
is switched on only on the Owner's own deployed machine, and that the invited stage opens only there, after one
solicitor's engagement has answered (2026-11-20, evening); that the release machine opens a port to the internet
only with its domain, HTTPS and sign-in on, and is reached through an SSH tunnel until then (2026-11-21); and that a
founder's own Chief, Board and budget figure is built and driven with sign-in on in a test process before the
invited stage, a drill deleting a made-up person's data is built now as its pre-flight, and an entity's people and
money records are built now, driven with sign-in on in a test process (2026-11-22). No round switches sign-in on in
the tree. The remaining work, re-measured on 2026-11-22, is 147.75–288.5 rounds (`docs/REMAINING_WORK_MEASURED.md`).
These figures are dated; the generated block is the current one. Phases 6 to 16 were chartered later; their counts
are on the same Done line.

Other records: `docs/HOLDS_REGISTER.json` (what is held and what releases it), `docs/CAPABILITY_CENSUS.json` (every
library, model and function), `docs/BEFORE_PUBLIC_RELEASE.json` (what must be true first), `docs/OWNER_SITTINGS.md`
(the Owner's two sittings) and `docs/RESUME_ON_MY_MACHINE.md` (the Owner's local notes).

## What's new (to 12 December 2026)

In plain words, what the merged rounds added. Held features stay held, and nothing is public.

- **Approvals and access:** only a person approves (W3000); every ownership check uses the account id (W3101,
  W3102); money and Board gates fail closed (W3201).
- **File lock:** stores are locked by the operating system, so a dead writer never leaves a stale lock.
- **G01, the Owner's local preview:** every held feature, with made-up people, on the Owner's laptop only.
- **G02, the final audit's tools:** withheld test cases, one calibration kit per area of harm, five gates worked out
  by rule, and a retest. The Owner's holdout commitment is still to be made.
- **G03, the entity's profile and a read-only MCP server:** each entity has its own assurance record from birth. The
  MCP server is built but does not start: no dated permission is recorded.
- **G04, one capability register:** the threat model, the software bill of materials, licences and each part's
  lifecycle, with the Owner's search and watch.
- **G05 and G15, Science 1 and 2:** search records, verification levels, calibration, statistics and modelling, then
  enquiry, the hub's tabs, review runs and systematic reviews. The hazard screen fails closed: until a qualified
  reviewer supplies its pattern file, Science drafting, search and model runs refuse.
- **G33, Science 4:** OpenAlex, PubMed, arXiv and ClinicalTrials.gov answer only from a copy the Owner obtained
  outside the platform and recorded, never a live connection; the Observatory watches a person's saved searches and
  offers changes as proposals they decide. The Science instrument's first two parts are built and held until the
  Owner's Gate-4 clearance.
- **G06, operations 1:** incidents, diagnosis, snapshots and one erasure journal.
- **G07, the improvement loop:** its verifier, reviewer, package and replay, in a sandbox. A person decides each
  change; the first whole exercise is the Owner's.
- **G08, G16 and G24, migration:** a customer's mandate and the administrator's grant path; file sources with hard
  limits, staging and quarantine; the authority register, the fidelity ledger and a SQLite source. Sources are
  synthetic only for now.
- **G30, the books:** an entity's calendar of what is owed and its funding records, entered by a person, and one
  read-only books view with every figure labelled virtual, declared or forecast. Workstation computes no tax and
  files nothing. A migration's finance import, bank statements and reconciliation keep amounts to the penny; only a
  person decides a match.
- **G09, the lab:** run accounting, a CPU lab with two isolated arms per run, agent environments and worker locks.
  Its calibration run is the Owner's.
- **G10, the outbound MCP perimeter:** one admission path for outside MCP servers. No server is admitted and the
  client's switch is off.
- **G11, Gate 4 and evidence:** an instrument is cleared only by the Owner's dated record; one evidence index.
- **G12, the design shell:** a slim header without the old mode selector, one dock for the assistant and history,
  pages on shared design tokens, and charts that say whether a figure is simulated, entered or measured.
- **G14, records and decisions:** edits refuse unknown fields, an act that cannot be undone asks for its name typed
  back, and a decision card recommends nothing.
- **G17 and G28, the organisation:** assignments, knowledge, live meetings (held), an AI drafter whose drafts a
  person sends, communities and mentoring under the children's safeguards, and a 3D viewer with a labelled
  placeholder.
- **G18, operations 2:** a fix is verified by a person who did not make it; entity support; a recovery rehearsal.
- **G20, models:** the native model pool by slot; a candidate is measured against the incumbent and promoted only
  by a person, citing two kept environment runs. No model name is in the code: the Owner names each slot's model.
- **The Owner's rulings of 11 and 12 December:** the safeguarding lead is "the Owner"; the Owner's two sittings
  are listed in `docs/OWNER_SITTINGS.md`; chromadb is removed from the dependencies.
- **Defaults and the demo:** light is the default appearance; the demo walk takes about 7 minutes and has
  `--search`; the frontend builds as CI does (`npm ci` at the root, then the workspace build).

## Licence

All rights reserved: nothing in this repository may be used, copied, modified or distributed without the Owner's written permission (`LICENSE`). Versions published before 2026-11-28 were released under the Apache License 2.0 and remain under it for those who obtained them.

---

*Previous session documentation has been moved to `_archive/`.*
