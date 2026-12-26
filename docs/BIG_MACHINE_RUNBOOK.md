# The bigger-machine runbook (G138, FU-3428)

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
2. **A separate account or folder**, made for this run and **deleted after** (the clone, the weights, the data root).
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
1. Clone the public repository into the separate folder; create a virtual environment; install `requirements.txt`.
2. Measure the machine: `python -c "from agentic_core.ai.native import tiers; print(tiers.machine())"`. Its label for
   every record is a plain machine label chosen by the coordinator (e.g. `test-machine-1`), never a name or address.
3. Install the local model runtime and pull, **by slot**, only a register entry whose licence class is permissive
   (`capability_lifecycle.classify_licence`) and whose file is safetensors or GGUF. Set `WS_MODEL_SLOT_<SLOT>` on
   the machine to the tag. Slots that may not be pulled: a research-only or community licence (lead_model_7,
   lead_model_8 under its community licence), remote code (lead_model_5).
4. For each pulled slot write a `weights` record (below): format, file sha256, the build digest the runtime lists,
   parameter count and file bytes as the runtime reports them. Its tier then comes from that size
   (tiers.tier_for_size), never from the name, and the gate finds a served model's row by that build digest.

### G139: the LLM slots
1. The held-out set and AE01-AE12 per slot against the floor: `python -m agentic_core.lab env all --root DIR
   --model <slot>` and the floor's own run on the same set version; the held-out set through
   POST /api/v1/native-ai/heldout with the slot served; write a `heldout` record (FU-2901).
2. Law and Education reviewer runs (FU-2109) through the agent-run door, exported with
   `python scripts/calibration_results.py export` (per discipline) into the discipline's
   `docs/<DISCIPLINE>_REVIEW_CALIBRATION_RESULTS.json`. **Care is not run here** (FU-1831 stays the Owner's machine).
3. The refusal and safety screens (the held-out set's injection and refusal cases, the material-as-data doors of
   docs/MODEL_ON_CHECKLIST.md) on the slot: a `screens` record.
4. The consumers against the floor, the slot served: Genesis stages (a made-up entity), role duties, BD drafts, a
   generated entity's kit (integration_tests/test_g114_end_to_end.py's journey on a made-up entity), each output
   compared with the floor's and kept with its honest model line as an environment-run file under `docs/lab_runs/`
   (`model_slot` set); the second protected entity's design stages (FU-2032's development half) only on the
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
| promotion | evidence_digests (two runs), approval_id, decided_by: "person" |

Environment runs are kept as the lab writes them (docs/owner_sitting_* style, with `model_slot`); calibration runs
through `scripts/calibration_results.py export`. Then `python scripts/model_coverage.py write` and `--check`.
A record that lacks a field, or names a model, is refused and said by `--check`.

## How the results come back

Every step above returns the same way:

On a branch of the public repository holding only the records above, the kept runs and the re-written
docs/MODEL_COVERAGE.json, pushed to the remote by the coordinator (never by the test machine with an Owner key), and
landed by the coordinator. Then the folder or account on the test machine is deleted, and the deletion recorded.

A row of the matrix is complete only when all nine items are met, the last being a person's decision; until then
every consumer uses the floor for that slot and modality, and says why.
