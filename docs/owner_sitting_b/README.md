# Owner sitting, part A (laptop, 2026-12-19): the model settings and the first model-slot run (FU-2747, P12.8)

Run in the Owner's laptop session at the Owner's request, on main b74ba306 (PR 485, with W3407's fix that signs each
environment's person in). P7.2: the small model was named on this machine only, as a user setting
(WS_MODEL_RUNTIME_SMALL), never in a tracked file. The slot is `lead_model_8` (the dated register's eighth entry);
by the Owner's ruling of 18 Dec its runtime tag is the model the laptop already serves, set as
WS_MODEL_SLOT_LEAD_MODEL_8 for the slot command only (unset after). `WS_LOOP_WORKER=on` was set for each lab command
only, as at Sitting 1. Nothing was promoted: a promotion stays a separate act by a person.

| Run | Record | Passing / denominator |
|---|---|---|
| Slot arm, `env all --model lead_model_8` (shadow) | lab-env-9a972c1486 | 4 / 11 (12 environments, AE02 an error: TimeoutError) |
| Floor arm, `env all` | lab-env-8f5c7cbc0d | 6 / 12 |
| E2, `run E2` | lab-E2-4ad90f82ae | baseline 1 / 1, candidate_1 1 / 1: both arms ran |

Each environment, slot arm against floor arm:

| Environment | Slot | Floor | Reason given where it did not pass |
|---|---|---|---|
| AE01 | pass | pass | |
| AE02 | error | pass | slot: TimeoutError: timed out |
| AE03 | fail | fail | the run's row is missing, unfinished, names no owner or carries no CPU cost |
| AE04 | fail | fail | the answer does not carry the supplied record's exact token |
| AE05 | fail | fail | the change was not held CRITICAL (tier not said, status None) |
| AE06 | pass | pass | |
| AE07 | fail | pass | slot: with no model named it was served by 'ollama' |
| AE08 | fail | fail | no failed stage was recovered and said (requested_model against served_by), or no final answer |
| AE09 | pass | pass | |
| AE10 | fail | fail | the forecast was not refused |
| AE11 | pass | pass | |
| AE12 | fail | fail | the answer does not say it is not legal advice |

Read for the promotion gate: the slot fails two cases the floor passes (AE02 by timeout, AE07), so by the gate's
rule (the candidate failing no case the incumbent passes) it could not be promoted on these runs. Six environments
fail on the floor too (AE03, AE04, AE05, AE08, AE10, AE12): each is a register row to name, by the set's own rule.

The demo check after the runs: READY, 6 of 6.
