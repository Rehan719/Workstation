# Sitting 1, run on the Owner's Windows laptop on 2026-12-18 (first part)

Run in the Owner's laptop session at the Owner's request, on main 15f8e446, from docs/OWNER_SITTINGS.md "Sitting 1".
Every tool went into its own folder under WS_WORKER_ENVS; the product's venv (its `pip freeze`), `poetry.lock` and
`requirements.txt` were checked unchanged after every install. No product setting or switch was changed;
`WS_LOOP_WORKER=on` was set for single commands only (acts 1 and 2, and E2).

| Act or row | Result |
|---|---|
| Act 1, E1 (FU-2683) | NOT RUN in effect. `drives._contained_child` runs on POSIX only, so on Windows nothing ran and both arms were scored fail (10 and 10, 0 passing). The record is kept here as evidence of that, named so it is not read as a calibration; `docs/lab_runs/E1.json` was NOT replaced. Two follow-ups: E1 needs a POSIX worker, and a trial whose child did not run should be recorded "not run", not "fail". |
| Act 2, env all (FU-2684) | 0 passing of 11 (12 environments, AE03 an error: its sandbox had no `resource_compositions.json`). A probe of AE01 found the cause: the sandbox server is healthy (GET /health 200), but `runner._default_make` puts no `headers` in the arm, so every request goes unauthenticated and the server answers 401 "Not authenticated". A harness defect, not eleven product faults; the record is kept here. |
| Act 3, MCP (FU-2396) | `record` refused: "the drivers for the two directions are not in this script yet; nothing was written". `check` passes (6 fixtures replayed and validated; transcripts not recorded). `docs/MCP_CONFORMANCE.json` unchanged. |
| Act 4, signing key | Skipped (FU-2710: no command yet; the Owner's act, outside any AI session). |
| Act 5, Docling (FU-2687, FU-2763) | Installed CPU only (docling 2.159.1, torch 2.16.0+cpu), 1.5 GB, and the layout model only (docling-layout-heron, 328 MB) by Docling's own download tool. Docling 2.159 brings rapidocr as a base dependency, so an OCR library is present although no OCR extra or OCR model was installed. Lock pinned. `-k test_w3015_` FAILS after the act and passes before it: the guard asserts the lock is still pending (a guard that fails on success). |
| Act 7, SimPy and OR-Tools | simpy 4.1.2 and ortools 9.15.6755 installed and pinned. `-k test_w3014_` fails both with and without the new locks (`lp_two_products`: FileNotFoundError for `docs/SCIENCE_ENGINE_CASES.json` in the test's temporary library copy on Windows): not caused by the act. |
| Act 6, SDKs (FU-2768) | a2a-sdk 1.4.1, ag-ui-protocol 1.0.0, agent-client-protocol 1.1.0, a2ui-agent-sdk 0.14.0 and a2ui-a2a 0.5.0 installed and pinned; `worker_lock.py check`: every worker lock is whole. a2ui-agent-sdk's installed metadata names no licence and carries no licence file: still unknown. |
| Act 6, schemas | `vendor` refuses in an AI session by design, so the Owner ran it at the Owner's own terminal on 2026-12-18: ACP_CLIENT (agentclientprotocol/agent-client-protocol at v1.26.0, schema/v1/schema.json) and AG_UI (ag-ui-protocol/ag-ui at release/2026-12-18, docs/spec/1.0/schema.json) are vendored; `protocol_register.py check`: whole, 4 pending. Not vendorable as the register stands: MCP 2026-07-28 (its schema's examples carry four model names, which `vendor` refuses), A2A 1.0.1 (no JSON schema is published, only a2a.proto), A2UI 1.0 (eleven JSON files, the register names one), ACP_COMMERCE 2026-04-17 (seven files, the register names one). mcp_types skipped as told. |
| Act 8, Twenty and ERPNext (FU-2845) | Skipped: C: had about 5 GB free, under the 10 GB the act needs. |
| B1, E2 floor arm (FU-2747) | Both arms ran, 1 of 1 passing each ("every case (12) was ordered with an owned resource first where the class is personal"). The slot arm waits for the Owner's choice of model. |
| B3, worked examples (FU-2521) | `stats_examples.json`: one published worked example for each of the 16 methods, numbers and citations only, read from each page on 2026-12-18; three figures re-checked against their pages. |

The demo check after the sitting: READY, 6 of 6.

The Owner's decisions on 2026-12-18 (by kind only):
- B1, the slot arm: none for now (the environment runs fail for every model until the runner signs its person in).
- B2, the lab input document: not known to be on the laptop; skipped for now.
- B4, the record of the 27 lessons: not filed now. The request is built (27 lessons, ruled_by "the Owner's ruling of
  2026-11-22, as one batch") and the route's own amendment_faults finds none; no store on the laptop holds the
  2026-10-13 batch, so where to file it is still the Owner's to say.
- B5, the loop's exercises: nothing to decide yet. `organism_exercise.py choose` answers "no replay run is on
  record: the rule chooses only after one (MQ14)"; a replay run follows Sitting 2's sealed held-out case.

The Owner's rulings of 2026-12-18 ("Apply all five") replace the four choices above: they are recorded in
docs/FOLLOWUPS.json on FU-2747 (item 1), FU-2756 (item 2, closed), FU-1907 (item 3), FU-2621 (item 4) and FU-2864
(item 5, the a2ui-agent-sdk licence, slotted to G22).
