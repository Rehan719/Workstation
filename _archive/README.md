# `_archive/` — unwired code, set aside for a launch-ready codebase

This folder holds `agentic_core/*` and `core/*` modules that were **not wired into the live platform** —
i.e. **not reachable** (statically, lazily, or dynamically) from the running app (`agentic_core/app_mvp.py`)
or the integration suite (`integration_tests/test_mvp_spine.py`), as of 2026-06-24.

## Why
The repository had ~183 top-level backend dirs / ~1402 modules, of which only ~233 modules were actually
reachable from the live app + tests. The rest were mocks, stubs, aspirational scaffolds, alternate
entrypoints, or duplicated/legacy modules ("folders of mocks/stubs"). Per the Owner's directive to
deliver a **professionally-developed, launch-ready, commercially-ready** codebase, the unwired code was
moved here so the live tree contains (close to) only what is integrated and functional.

## How it was determined (safe + verifiable)
1. Built the **import-reachability closure** from the live entrypoints via AST (capturing top-level **and**
   lazy in-function imports + relative imports + dynamic-string imports).
2. Archived only **fully-unwired top-level dirs** (zero reachable modules). Partial dirs (≥1 reachable
   module) were kept intact.
3. Moved with `git mv` (full history preserved).
4. **Verified**: app boots, full integration suite green (174 pass / 0 fail), fabric self-check
   (`/api/v1/native-ai/selfcheck`) all_live, Spine CI green. One dir (`agentic_core/network`) was found to
   be **dynamically** imported by reachable code and was **restored** (kept live).

## Restoring something
Everything here is plain `git mv` — to bring a module back into the live tree:
`git mv _archive/agentic_core/<dir> agentic_core/<dir>` then re-run the suite. Nothing was deleted.

## Note
This was **Stage 1** (whole-dir archival). A later, more surgical Stage 2 may archive unreachable
**modules inside partially-wired dirs**. The real-vs-mock record of the integration sweep is in
`docs/AGENTIC_CORE_INTEGRATION_AUDIT.md`; the canonical vision/state docs are in `docs/`.

## Later moves: science_rules.json and the cognitive computing reactor (2026-12-05, W2300)

**What moved:** `configs/constitutional/science_rules.json` to `_archive/configs/constitutional/science_rules.json`, and
`agentic_core/reactor/science/cognitive_computing.py` to `_archive/agentic_core/reactor/science/cognitive_computing.py`,
both verbatim. The reactor factory's `science:cognitive_computing` branch is removed (the generic class serves that
name and answers NOT_IMPLEMENTED); a one-line comment stands at each old site.

**On whose ruling:** the Science designer's recommendation to the Owner (Science Q13: archive rather than repair),
built in round SC01 (P10.1 clause 4).

**Why:** nothing read either. The rules file named compliance rules (a GRADE matrix, a regulatory link, an ICH
alignment) that no code checked; the only reader of its folder's pattern is an unimported validator under
`products/`. The reactor class returned constants as findings (a fidelity of 0.992, `is_truth` True, a "RISING" trend)
and was reached only through the factory, whose own callers are the reactor registry and an archived demo script.
`configs/constitutional/law_rules.json` is not moved.

**To reverse it:** `git revert <the commit that added this entry>`.

## Later moves: config/ (2026-11-13, W897)

**What moved:** the Python half of the top-level `config/` folder, the last tree W877's measure found beside
agentic_core (FU-1168). Its one live module, `config/paths.py` (where the memory store, the interaction log and the
synthesis, ingestion, CEO and QEP stores live), moved into the live tree as `agentic_core/store_paths.py`, and its ten
importers now import it from there. `config/loader.py` and `config/database.py`, which nothing imports, and
`config/__init__.py` moved here as `_archive/config/`. The data files (`privacy_allow.json`, read at run time, and the
YAML) stay in `config/`, which is configuration, not a source tree.

**On whose ruling:** the same refusal (a) of 2026-09-30. Nothing was deleted.

## Later moves: src/ (2026-11-13, W896)

**What moved:** the top-level `src/` package, the second tree W877's measure found beside agentic_core (FU-1168). Of
its 24 tracked files the live code reached three, and only through `agentic_core/avatars/tools/tool_registry.py`:
`organs/openclaw_adapter.py`, `neural/event_bus.py` and `neural/event_types.py` moved into the live tree as
`agentic_core/avatars/tools/`, beside that importer. The other 21 moved here verbatim as `_archive/src/`: the bridges,
the evidence and ai_gateway modules, `core/audit.py`, the Streamlit dashboard, `ueg/`, two documents and a YAML. Three
of them import modules that no longer exist (the dashboard, `legacy_adapter.py`, `nematron_adapter.py`).

**On whose ruling:** the same refusal (a) of 2026-09-30 as below. Nothing was deleted.

## Later moves: core/ (2026-11-12, W877)

**What moved:** the rest of the top-level `core/` package. Its one live module,
`core/transcendent_subsystems/tfel.py` (the thermodynamic free-energy ledger), moved into the live tree as
`agentic_core/transcendent_subsystems/tfel.py`, and its two importers (`agentic_core/api/minimisation.py` and
`agentic_core/avatars/core/recirculation_orchestrator.py`) now import it from there. `core/identity.py`, which
imports two modules this archive already holds (`nemoclaw_runtime`, `hardware_abstraction`) and so could not be
imported at all, and `core/__init__.py` moved here beside the rest of `_archive/core/`.

**On whose ruling:** the Owner's refusal (a) of 2026-09-30, ratified: NO PARALLEL SOURCE TREE beside agentic_core,
one organism, one home. The Stage 1 archive above kept `core/` because one module in it was reachable; it was never
moved after that. Nothing was deleted.

## Later moves: products/capital_fund (2026-10-12)

**What moved:** the whole Python package `products/capital_fund/` (41 tracked files, its tree kept) to
`_archive/products/capital_fund/`. One file of the same package, `immune/capital_immune.py`, was already here
(moved in W637).

**On whose ruling:** the Owner's, 2026-10-12 (W673): archived as a reversible move after a reachability check.

**Why:** nothing live imported it - not `agentic_core/`, not `scripts/`, not `agentic_core/app_mvp.py`; the only
importers were legs of the integration suite, which now read the archived text instead. It held a latent
live-payment path: `adapters/stripe_gateway.py` calls the provider's charge and payout operations and reads no
real-money switch. And two adapters returned fixed answers: `adapters/institutional_banking.py` a bank account
with status "VERIFIED", `adapters/mainnet_settlement.py` a settlement with status "SUCCESS".

**What it is not:** the fund the platform serves. That is `agentic_core/api/capital_fund.py` (routes under
`/api/v1/fund`), which never imported this package and was not touched. The catalogue lists that card from its
route (`SERVED_WITHOUT_DIRECTORY` in `agentic_core/catalog/api.py`), no longer from a directory of this name.

**To reverse it:** `git revert <the commit that added this entry>` restores the package, the catalogue line and
the test legs together. To move the files back by hand (leaving the W637 file where it is):

```
git ls-files _archive/products/capital_fund | grep -v '^_archive/products/capital_fund/immune/capital_immune.py$' | while read f; do mkdir -p "$(dirname "${f#_archive/}")"; git mv "$f" "${f#_archive/}"; done
```

then restore the driven test legs from the history of `integration_tests/test_mvp_spine.py` (they import the
package, which the text legs that replaced them do not), and do not expose the Stripe adapter to any route
before it consults `REAL_MONEY_ENABLED` the way `agentic_core/api/v310/payments.py` does.

## Later moves: gateway._call (2026-10-16)

**What moved:** two methods of `ModelGateway` in `agentic_core/ai/gateway.py` — `_call`, the legacy external-first
cascade (Anthropic, then OpenAI, then a local Ollama model), and `_preferred_provider`, which only `_call` read — to
`_archive/agentic_core/ai/gateway_legacy_call.py`, verbatim, inside a class shell. The live file keeps a comment where
`_call` stood.

**On whose ruling:** no ruling names this move. It follows principle 10 of the Owner's standing principles
(`docs/WORKSTATION_IDBO_WHOLE_VISION.md` §15: what is not wired to vision realisation is archived, never deleted)
and ledger v8's residual lead on R4.7: "Archive the dead `_call` cascade and correct the class docstring". W744.

**Why:** nothing called it: a whole-tree search for the method, for its name as a string and for `_preferred_provider`
found the definition, `query_meta`'s docstring, two comments, unrelated test-local names and the ledgers that had
recorded it as dead (v3, v5, v8, v9, v15, v16, with their `docs/fidelity_runs` copies). It read neither
`AI_ALLOW_EXTERNAL` nor the orchestrator's hourly external cap. Its failure records were the only writer of the
immune kind `timeout`, which left `RECORDED_KINDS` with it; a live model timeout is recorded by the orchestrator as
`ai_failure`.

**To reverse it:** `git revert <the commit that added this entry>`; by hand, see the header of the archived file.
