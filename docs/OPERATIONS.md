# Operational Manual

> **Historical (Jules-era) fragment — not a description of the running system.** None of the three mechanisms it listed exists at HEAD: nothing monitors a mesh for treaty violations (the Council Judiciary's route, `POST /api/council/judge/disputes`, was ARCHIVED in W669 and is not mounted, so nothing rules on a dispute either); `_archive/products/capital_fund/treasury/defi_yield_aggregator.py` (`TreasuryYieldManager`; archived with its package on 2026-10-12) is imported by nothing and `defi_yield_aggregator_enabled` is `false` — the economy is virtual WST only and nothing is placed in any external protocol; no `RECOVERY_REQUEST` message exists (the Gossipsub references are log-only stubs).

For current operations see [DEPLOYMENT.md](DEPLOYMENT.md). For economy governance see [VSB_ECONOMIC_LEGAL_MODEL.md](VSB_ECONOMIC_LEGAL_MODEL.md) §8 (Change Control for material financial actions); the materiality threshold is `ECONOMY_MATERIALITY_WST` (default 250,000 virtual WST) in `agentic_core/economy/governance.py`.

## The final audit's local-model configuration, on the Owner's machine (W1791, M20; P5.22)

The final audit runs in both configurations, the native floor and the local model, or says why one did not run (ruled 2026-11-06). The local model's run is the Owner's local session's, on the Owner's own machine, in the audit week, with the machine otherwise idle (about half a day for the slices):

1. In the Owner's local session, with the local runtime running and the Owner's own `OLLAMA_MODEL` and `OLLAMA_URL` (or `OLLAMA_BASE_URL`, on loopback) in the environment — no model name is typed anywhere: `python scripts/boot_audit_backend.py --configuration local_model`. It boots a scratch store with the local model as the gateway's default, asks one answer of `POST /api/v1/avatar/chat`, and prints the base URL, the commit and the model that served it; if the floor served it, it stops the backend and says so.
2. Run `scripts/workflows/fidelity_audit_final.js` with `configuration: 'local_model'` against that base, as its header says (the counted run needs each of the eight kits passed, in this configuration, and current: `python scripts/audit_calibration.py currency --ready --configuration local_model`).
3. Join it with the floor's record: `python scripts/audit_completeness.py record floor.json local_model.json` (or `--not-run local_model "<why>"` when it could not run), then `python scripts/render_fidelity_ledger.py edition18 run.json <the ledger> <commit> <date> slices.json`.

## Before the first real customer's records (P16.26)

Nobody but the Owner does this, and nothing in the platform does it by itself. Until it is done, a source that the
fixture maker did not mark is refused.

1. Read that the three isolation rows are closed: `python scripts/followups.py list` shows none of FU-2088, FU-2185 and
   FU-2644 open.
2. Have sign-in on, a written contract between controller and processor signed with that customer, the assessment draft
   (`docs/compliance/DPIA_MIGRATION_DRAFT.md`) read by the solicitor, and a professional's review of the finance import.
3. At the Owner's own terminal: `python -m agentic_core.owner_records customer-import-release release`. It asks for each
   condition and its day, and refuses an agent's session and a pipe.
4. To stop: withdraw the release with the same command, or let a customer revoke their own mandate. Work already queued
   stops at its next step.

The guide for the customer's representative is `docs/business/MIGRATION_GUIDE.md`.
