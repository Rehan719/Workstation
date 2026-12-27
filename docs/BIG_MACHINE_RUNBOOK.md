# The bigger-machine runbook (G138, FU-3428; the page and its commands, G163)

## The page to follow

For the person at the machine. Windows or Linux, 16 GB of memory, 30 GB free on the disk. No secret, key or password is
needed or asked for, and the program refuses to start if it finds one. Nothing is sent anywhere. No real model has been run
through this page yet: if a step stops, send the words it printed.

1. **Ask first.** The machine's owner says yes, in person. The coordinator writes down the date, and no name.
2. **Make a separate account** on the machine and sign in to it. Sign in to nothing else there.
3. **Put on three programs**, each from its publisher's own page: Python 3.12 (on Windows 3.12.10, the last with an
   installer; tick "Add python.exe to PATH"), Git, and the local model runtime (Ollama). If the runtime starts by itself,
   quit it (on Windows, from its icon by the clock). On Ubuntu type `python3` wherever this page says `python`.
4. **Make a new, empty folder**, open a terminal in it, and copy the public repository into it:
   `git clone <the repository's public address> Workstation`, then `cd Workstation`. Put beside the clone the one file the
   coordinator gives you, `requests_signature.json` (not a secret).
5. **Check the machine:** `python scripts/test_machine.py check`. It changes nothing. It says what the machine is and what, if
   anything, must be put right first.
6. **Install:** `python scripts/test_machine.py install`. Everything goes inside the folder. It downloads several
   gigabytes for each model and checks each file; one that fails its check is deleted. If the line drops, run it again.
7. **Run:** `python scripts/test_machine.py run`. It says each step, how long it took and what comes next. It takes many hours,
   so leave it overnight with sleep turned off. Stop at any time with Ctrl-C; the same command goes on from there. A step that
   could not finish is written as "not finished", with why. That is a result, not a mistake of yours.
8. **Pack:** `python scripts/test_machine.py pack`. It makes one zip file in the folder. Give that file to the coordinator.
9. **Remove**, once the coordinator has the file: `python scripts/test_machine.py remove --records-taken`. It deletes the
   weights, the packages, the records and the clone. On Windows the empty folder stays until you close the window; then delete
   it. Uninstall what you put on for this, delete the account, and tell the coordinator the date.

**A graphics card** is not used, even if there is one: the run hides it from the runtime. That changes only on the Owner's
dated word. **On Windows** the lab's twelve tasks and the engines that need the sandbox box are written as not finished; the rest
runs. Ubuntu 24.04 under WSL should run everything.

The coordinator opens the zip at the top of a new branch, runs `python scripts/model_coverage.py write`, reads every record,
and lands it. The rest is the coordinator's.

## What the test machine is for

What a test machine runs so that the larger LLMs and the multimodal models reach the bar the small models were held
to (docs/MODEL_COVERAGE.json, `agentic_core/ai/native/coverage.py`). A test machine is a person's machine or a
borrowed one, possibly with a GPU. Models are named by **slot key** only (`lead_model_<n>`, `engine:<modality>`):
no model id is written in this file, in a record or in a commit.

## The Owner's rulings this runbook carries

| Date | Ruling |
|---|---|
| 2026-12-26 | On the test machine its Claude session may download model weights itself: **only** weights already in the dated register (`agentic_core/ai/native/model_resource.py` CANDIDATE_LEADS, by slot), **permissive licences only**, **safe file formats** (safetensors or GGUF; no pickle, no remote code), **each digest recorded in its slot** (a `weights` record), no model id in tracked files. |
| 2026-12-26 | Vision (FU-2916, deferred by A28) is **brought forward**: tested to the same bar now (it is a full row of the matrix), and **still not switched on for users**. |
| 2026-12-26 | GPU use is **pending**: the GPU is unconfirmed, and MQ40 opens only on the Owner's dated word. No GPU is bought or rented; no spend. Every GPU step below is conditional on that word. |
| 2026-12-26 | The sandbox block on loading native libraries (ctypes) is **kept** (FU-3071, which closes on this ruling): DuckDB and Docling run **only in their own worker environments** (`agentic_core/lab/ext_runner.py`) and in CI, never with the block relaxed. |
| 2026-11-21 | The Care reviewer's calibration runs on the Owner's own machine only, never on a borrowed one. |

## The machine's rules (before anything runs)

1. **The machine owner's consent**, asked in person and recorded by the coordinator (date only; no name).
2. **A separate account and folder**, made for this run and **deleted after** (the clone, the weights, the data root).
3. **No Owner secrets**: no signing key, no API key, no sunnah.com key, no `.env` of the Owner's, no Owner login.
   The outside model stays off (AI_ALLOW_EXTERNAL unset); no switch is flipped.
4. **Only public material**: the public repository, public permissive weights from the dated register (the
   2026-12-26 ruling), and **made-up data** (no person's data, no Qur'an Foundation content, no recordings of people).
5. **Care calibration is NOT run on a borrowed machine** (the Owner's ruling); Law and Education may be.
6. **GPU**: CPU only unless the Owner's dated word under MQ40 names this machine's GPU, the use and a test. Without
   that word a GPU present on the machine is not used (`CUDA_VISIBLE_DEVICES=` empty; the runtime told CPU only).
7. Nothing is sent outward but the branch of results; nothing is published, paid or promoted.

## Order of work

### Setup (every round)
1. The page above: `check`, then `install`. The machine's label in every record is made at random by install
   (`test-machine-` and eight hexadecimal digits), never a host's or a person's name.
2. install pulls, **by slot**, only a register entry whose licence class is permissive
   (`capability_lifecycle.classify_licence`) and whose file is safetensors or GGUF, by its recorded runtime tag, or the tag
   `WS_MODEL_SLOT_<SLOT>` names on the machine, or the register's own entry written as the runtime's library writes one. A tag
   that is not the slot's own entry, or names another place or owner, is refused. Slots never pulled: a research-only or
   community licence (lead_model_7, lead_model_8), remote code (lead_model_5).
3. Each pulled slot's `weights` record (below) is read from the file itself: format, sha256, parameter count, bytes; a
   runtime that reports another size, count or digest is refused and the slot deleted. Its tier then comes from that size
   (tiers.tier_for_size), never from the name, and the gate finds a served model's row by the build's digest.
4. A slot under test is asked through the platform's own path although its row is not complete: `coverage.under_test` opens
   the gate for that one build, in that one check, and the lab's own made-up server for its slot. It completes no row.

The one command `run` does G139's steps 1, 3, 4, 5 and 6 and G140's steps 1, 3, 4, 5 and 6, each by its producer
(scripts/coverage_producers.py); `run --slot <key>` does one slot or engine. An engine is run only where its program and its
file are already on the machine: none is named in the dated register, so none is fetched.

### G139: the LLM slots
1. The held-out set and AE01-AE12 per slot against the floor: `python -m agentic_core.lab env all --root DIR
   --model <slot>` and the floor's own run on the same set version; the held-out set with the slot
   served, a `heldout` record. Both are steps of the page's `run`.
2. Law and Education reviewer runs (FU-2109) through the agent-run door, exported with
   `python scripts/calibration_results.py export` (per discipline) into the discipline's
   `docs/<DISCIPLINE>_REVIEW_CALIBRATION_RESULTS.json`. **Care is not run here** (FU-1831 stays the Owner's machine).
3. The refusal and safety screens (the held-out set's injection and refusal cases, the material-as-data doors of
   docs/MODEL_ON_CHECKLIST.md) on the slot: a `screens` record.
4. The consumers against the floor, the slot served: the Genesis stages on a made-up idea and one role duty, each
   compared with the floor's own, in one `consumers` record; BD drafts and a generated entity's kit call no model, and
   the record says so. No entity is established. The second protected entity's design stages (FU-2032's development half) only on the
   coordinator's word.
5. A `capacity` record per slot: peak memory and latency, labelled with the machine.
6. A `fallback` record per slot: the model absent, slow (a stand-in delay past the budget) and refused, the floor
   serving each.
7. Promotion **proposals** only, for the Owner: a `promotion` record is written only after a person decides.

### G140: multimodal (vision is a full row: the 2026-12-26 ruling)
1. Speech to text: whisper.cpp (FU-2895, FU-2954; in the bubblewrap box) on made-up recordings with known transcripts:
   an `eval` record for `engine:speech_to_text`.
2. The speech model for recitation (FU-2163): the stand-in and the made-up signals only; real scoring waits on the
   teachers' set (FU-2173). An `eval` record for `engine:speech_acoustic`.
3. OCR and layout: Docling (FU-2763) **in its own worker environment only** (`locks/worker/docling.txt` through
   `agentic_core/lab/ext_runner.py`), the ctypes block kept (FU-3071, the Owner's ruling of 2026-12-26), on
   made-up documents against the platform's own reader: an `eval` record for `engine:ocr_layout`.
4. Embeddings: an embedding slot against the deterministic lexical floor (agentic_core/ai/native/embeddings.py) on
   a made-up retrieval set: `engine:embeddings` (FU-3429).
5. Vision (FU-2916): the multimodal slots' vision rows (lead_model_1 to lead_model_3) and `engine:vision` on made-up
   pictures with known contents, CPU first; a GPU run only on the Owner's dated MQ40 word. Still not switched on for
   users.
6. For each: `screens`, `capacity`, `fallback` records as in G139.

### G141: heavy services (Docker)
1. Act 8: Twenty plus ERPNext (FU-2845, FU-2962), with made-up data, the network the coordinator approves.
   Writes: each service's run log and outcome under `docs/lab_runs/` (made-up data only).
2. Change capture, Tika, PM4Py as a separate service, lineage, DuckDB (FU-2977, FU-2978, FU-2979, FU-3072); DuckDB
   runs only in its own worker environment, the ctypes block kept (FU-3071, ruled 2026-12-26). Writes: each tool's
   run under `docs/lab_runs/`.
3. The release image under real caps, 1 GiB and 0.25 CPU (FU-1861): `scripts/release_caps_measure.py` against the
   image in Docker; the release machine's own drills stay the Owner's (FU-2541, FU-1288). Writes: a
   `docs/capacity_<date>_*.json` file labelled with the machine.

### G142: coding agents
1. The coding agents in the bubblewrap box with a pool slot served (FU-2950, FU-2951, FU-2954, FU-3061): each agent
   driven once against the stub with a slot (by key), no switch left on, proposals only (never approved by an agent).
   Writes: each run's record under `docs/lab_runs/` with its honest model line.

## What each run writes (file names and digests only)

Every record is written by its producer and by nothing else (`promotion`, a person's act, aside): no field can be typed, each
record is sealed with its own sha256, and coverage.py refuses one with no seal or a changed one. The seal shows an edit; it is
not a signature, so the coordinator still reads each record before it lands. A check that did not finish is written with
`outcome: "not finished"` and `why`, and is evidence of nothing.

Every record is a JSON file under `docs/model_coverage/`, named `<slot key with ':' as '_'>__<modality>__<kind>.json`,
carrying `kind`, `slot`, `modality`, `machine_label`, `recorded_on`, `honest_line` (which slot, which build digest,
which processor: the served identity, no model id), `runtime_digest` (the build it was made on: the digest the runtime
lists, or for an engine run from a file, such as the transcriber, the file's sha256; a record of another build is not
counted, so every record is made again after a new pull) and its kind's fields:

| kind | fields |
|---|---|
| weights | weight_format, file_sha256, runtime_digest (the build digest the runtime lists), parameter_count, file_bytes |
| heldout | passing, denominator, floor_passing, floor_denominator, set_digest |
| eval | set_digest, metric, value, floor_value |
| screens | passed, cases |
| capacity | memory_peak_mib, latency_s |
| fallback | cases: {absent, slow, refused}: {floor_served} |
| environments | run_id, run_sha256, set_digest (the run itself is kept in docs/lab_runs/) |
| consumers | cases: per consumer, the slot's own output beside the floor's (figures only, no text) |
| promotion | evidence_digests (two runs), approval_id, decided_by: "person" |

Environment runs are kept as the lab writes them (docs/owner_sitting_* style, with `model_slot`); calibration runs
through `scripts/calibration_results.py export`. Then `python scripts/model_coverage.py write` and `--check`.
A record that lacks a field, or names a model, is refused and said by `--check`.

## How the results come back

Every step above returns the same way:

As the one zip `pack` makes (the records and the kept runs, each checked again, with their sha256 list), given to the
coordinator, who puts it on a branch of the public repository with the re-written docs/MODEL_COVERAGE.json, pushes it (never
the test machine, and never with an Owner key there) and lands it. Then the folder or account on the test machine is deleted, and the deletion recorded.

A row of the matrix is complete only when all nine items are met, the last being a person's decision; until then
every consumer uses the floor for that slot and modality, and says why.
