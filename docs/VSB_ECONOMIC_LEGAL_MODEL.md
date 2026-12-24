<!--
  VSB ECONOMIC & LEGAL MODEL — Workstation IDBO
  APPROVED BY THE OWNER (2026-06-20/21, re-approved 2026-06-29) AND BUILT as virtual/simulated WST —
  see the banner below. (Header corrected W446 — it had read "NOT YET IMPLEMENTED / AWAITING OWNER
  APPROVAL" for ten weeks after the build; the body's own "please approve / Open Q" lines were
  corrected W448 to cite the 2026-06-21 rulings.)
  Defines the VSB as a hybrid Waqf/Trust/Multinational profit-making, autonomously self-managing,
  legally-compliant economic entity; its profit-distribution waterfall; charitable-giving intelligence;
  and the legal-entity-type options users can select when generating their VSB.
  All financial flows are designed VIRTUAL/SIMULATED first — no real funds move without explicit
  Owner authorisation and a compliance gate. Status: APPROVED · BUILT (W215–W221, hardened W442) ·
  real-money rails remain Owner-gated (REAL_MONEY_ENABLED=False)
-->

# VSB Economic & Legal Model — Hybrid Waqf / Trust / Multinational

> **✅ APPROVED & BUILT (2026-06-20, virtual/simulated).** The Owner approved ("proceed"). Implemented as a *living biomimetic economic metabolism* (`agentic_core/economy/` + `/api/v1/economy/*`, frontend `/economy`), wired to the ATP metabolic system, nervous signals, gaas.v5 governance, and the Sovereign Evolution Office (self-tuning). Defaults below are live and adjustable. Real-money rails remain gated until explicitly authorised. This section is now both spec *and* record.
>
> **Safety principle (binding):** until you explicitly authorise real-money rails *and* a compliance review is passed, **every financial flow is a virtual/simulated ledger entry** (the existing Sovereign Capital Fund uses an internal WST unit). Simulated finance will never be represented as real, and no real funds will move.

---

## 1. Concept — what the VSB *is*, economically

Each generated VSB is a **living, autonomous economic entity** that earns, self-manages, and distributes value under governance — a **hybrid** of three forms:

- **Waqf (Islamic endowment):** a perpetual, irrevocable dedication of assets whose *usufruct* (income) flows to defined beneficiaries and charitable causes in perpetuity. Embeds the Owner's halal/beneficence values structurally.
- **Trust:** assets held and managed by a trustee (here, the AI governance under the Board/Chief) for beneficiaries (Owner, users, causes) under a deed of terms.
- **Global Multinational (profit-making):** a scalable commercial enterprise that earns revenue, can operate across jurisdictions, and reinvests for growth.

The VSB **autonomously and intelligently self-manages** its legally-compliant **accountancy, finance, and operations** on behalf of the Owner — under the Chief (your digital twin) → Board → AI CEO → CFO, with the **gaas.v5 constitutional gate** and **Change Control** governing material financial actions, and the **DCS append-only audit** preserving every entry.

## 2. Legal Entity Type — user selection at VSB generation

When a user generates their VSB (via Genesis `/establish` or the VSB spawn), they select its legal form. The chosen form configures governance, the distribution waterfall, and compliance templates.

| Option | Nature | Profit | Notes |
|---|---|---|---|
| **Sole Holder** | Individual-owned | To owner | Simplest; owner-centric distribution |
| **Ltd** (Private Limited) | Company, limited liability | Retained/distributed | Default commercial form |
| **PLC** (Public Limited) | Public company | Shareholder distributions | For scale/raising capital |
| **Trust** | Trustee-managed for beneficiaries | To beneficiaries | Deed-defined distribution |
| **Waqf** | Perpetual endowment | Usufruct to causes | Capital preserved; income to beneficiaries/charity |
| **Multinational** | Cross-jurisdiction group | Group distribution | Multi-entity, multi-jurisdiction |
| **Non-profit** | Mission-first, no profit distribution | Reinvested/donated | Surplus → mission |
| **Charity** | Registered charitable purpose | All to cause | Maximal charitable allocation |
| **Hybrid** | Any legally-permissible combination | Configurable | e.g. *Waqf-Ltd*: commercial earnings, endowment governance, charitable waterfall — **the recommended default for the Owner's vision** |

Each option ships as a **template** (governance + compliance + distribution defaults). The app presents these as selectable, with the **Waqf-Ltd Hybrid** as the suggested default.

> **Recorded 2026-11-29 (W1757, merged round M19), the words above kept:** by the Owner's ruling of 2026-11-22 (FU-1868), the two template descriptions the platform serves say what each template models, and the nine names are kept. The Ltd template's "Default commercial company, limited liability." now reads "A template modelled on a private limited company's profit split", and the Charity template's "Registered charitable purpose; maximal charitable allocation." now reads "A template modelled on a charity's allocation: maximal charitable allocation" (agentic_core/economy/entities.py). Where a form is chosen or shown (the Economy page, Genesis's form step and its establishment summary, the Cockpit's identity block and the Spawn Studio), the page draws one sentence from the server, entities.NO_COMPANY_FORMED: an entity here is a record on this platform; choosing a template forms no company, charity or other legal person, registers nothing and files nothing; a real one is formed only through the official registers, by its founder. The table above is the approved design as it was written, not a statement of what the platform forms.

## 3. Autonomous, Compliant Self-Management

- **Accountancy:** double-entry virtual ledger per VSB (extends the Sovereign Capital Fund / WST unit); chart of accounts; period close; statements (P&L, balance, cash-flow) generated by the CFO agent.
- **Compliance:** jurisdiction-aware rule pack (taxes, filing, charity/Waqf rules) — *configured to the ruled jurisdiction — UK/London (Owner decision 2026-06-21, UNDERSTANDING §9.3)*; every distribution passes the gaas.v5 gate; material actions — a distribution cycle whose estimated distributable profit, or an inter-VSB transfer whose amount, is at or above `ECONOMY_MATERIALITY_WST` (default 250,000 WST) — are held for the Owner's decision (filed as a CRITICAL-tier `economy_material` Change Control request — the Owner's ruling of 2026-09-14, W464: only the Owner's explicit decision releases or refuses one).
- **Operations:** revenue recognition from delivered products/services; cost tracking; reserve management — all autonomous, all audited (DCS append-only).
- **Reporting:** a live financial **Board Pack** assembled on demand for the Owner; adherence to the ≤5-minute staleness invariant.

## 4. Profit-Distribution Waterfall (the heart of the model)

Net profit (after legally-required reserves) flows through an ordered, configurable waterfall. **Defaults below — approved by the Owner 2026-06-21 (UNDERSTANDING §9.1); adjustable per VSB within template bounds (W215).** Percentages are of *distributable profit* after Stage 0.

| # | Stage | Default | Purpose |
|---|---|---|---|
| **0** | **Legal & operating reserves** | off-the-top | Tax, compliance, operating costs, prudential reserve — legally first |
| **1** | **Owner payment** | **20%** | Adjustable payment to you (the repo owner) — your share of success |
| **2** | **Self-investment** | **30%** | Growth, resourcing, continual development of capabilities/utility/productivity (for self, users, developers, owner) |
| **3** | **Capital Investment Fund** | **20%** | Into the VSB's own Sovereign Capital Fund (compounding endowment capital) |
| **4** | **User-project investment** | **15%** | Competitively-selected user projects with high outcome/value/benefit potential |
| **5** | **Charitable giving (Sadaqah/Waqf)** | **15%** | Intelligently-selected causes by real-world urgency/gravity for maximal relief |

All proportions are **adjustable by the Owner** (via the Chief/Board) and **bounded by the entity template** (e.g. a Charity form forces Stage 5 high; a Waqf preserves capital so Stage 3 is endowment). Every cycle's split is logged to the UEG.

> **Recorded 2026-11-22 (W1192), the words above kept:** by the Owner's rulings of 2026-10-12 (P5.16 clause 3; P5.9, the payee is the entity's owner record), each generated entity pays the platform 25% of its profit first, for updates and maintenance, after Stage 0; the stages above split what remains, and the first share (Stage 1's 20%, the table's "payment to you (the repo owner)") goes to each entity's own owner.
>
> **Recorded 2026-12-24 (G106), the words above kept:** by the Owner's ruling of 2026-11-27 (model C, "free to build, flat fee to operate": its OWNER RULING line in `docs/business/COST_MODEL.md`), the platform's terms for a new entity are the price catalogue's version `v2-free-build-flat-operate`, operative for new entities since 2026-12-04 (`agentic_core/economy/price_catalogue.py`, its PINS, W1786); an entity already under `v1-ruled-2026` stays under it. The platform's share of each entity's profit taken first, recorded above, and the once-only generation fee are superseded options, kept and not deleted. No figure or formula here is changed by this note, and nothing is charged: the real-money switch stays off.

## 5. Charitable-Giving Intelligence (Stage 5)

Donations are **intelligently allocated**, not arbitrary:
- **Live signal ingestion:** reputable humanitarian/disaster/needs data feeds *(ruled 2026-06-21 — UNDERSTANDING §9.5; the live-signals seam is Owner-gated)*.
- **Categorisation & scoring:** each candidate cause scored on **urgency × gravity × reach × marginal-impact-of-funds × trust/effectiveness**, then ranked.
- **Allocation:** the charitable budget is distributed to top-ranked causes for **maximal outcome impact, value, and relief**, with diversification and anti-fraud checks.
- **Ethics:** halal-compliant causes; Owner-set inclusions/exclusions honoured; full transparency (every grant auditable).
- **Governance:** allocations pass the gaas.v5 gate; large grants route to Change Control; the Board's Director of Finance + Director of Governance oversee.

## 6. User-Project Investment (Stage 4)
- Users' projects/VSBs are **competitively selected** on potential **outcome success, value, and benefit** (an AI scoring + ranking analogous to the charity engine, but for ventures).
- Investments are tracked as portfolio positions in the Capital Fund; returns recycle into the waterfall — a virtuous, compounding ecosystem.

## 7. Owner Payments (Stage 1)
- An **adjustable** proportion of profit accrues to you, on a schedule you set (e.g. monthly), as **virtual ledger credits** by default.
- **Recorded 2026-11-22 (W1192), the words above kept:** by the Owner's rulings of 2026-10-12 (P5.16 clause 3; P5.9, the payee is the entity's owner record), the proportion above is paid from what remains after the platform's 25% of each generated entity's profit, taken first, and it accrues to each entity's own owner.
- **Recorded 2026-12-24 (G106), the words above kept:** under model C (the Owner's ruling of 2026-11-27, `docs/business/COST_MODEL.md`) and the price catalogue's `v2-free-build-flat-operate` (operative for new entities since 2026-12-04), a new entity carries no default platform share of its profit, so the proportion above is read from what remains after Stage 0 alone for such an entity; the platform's share is a superseded option, kept. Every payment stays virtual.
- **Real-money payout** (bank/processor) is **out of scope until you explicitly authorise it** and a compliance/KYC review is passed (ruled 2026-06-21 — UNDERSTANDING §9.2, §9.6: virtual WST now, Stripe later). The design keeps a clean seam so real rails can be added later behind that gate.
- **The owner-payments store (as built, W465 — `agentic_core/economy/owner_payments.py`, register FU-016).** Every accrual and payout changes the store under its lock with an atomic write, and the payout's balance check runs inside that lock, so two payouts cannot both spend one balance. Reading an account writes nothing. A store that cannot be read whole (not valid UTF-8, not JSON, the wrong shape) is refused, never read as empty and overwritten: `GET /api/v1/economy/owner-payments` and the payout answer 503 ("no payout was recorded"), and the board pack reports the owner section `available: false`. A cycle whose owner accrual fails says so in its report (`owner_accrual`: `accrued: false`, the error, and `ueg_logged` — whether the `economy.owner_accrual_failed` event landed); the Owner's balance is then short by that amount, and nothing re-applies it yet (registered). The page shows a refusal as a refusal, never as 0 WST.

## 8. Governance & Controls
- **Hierarchy:** Owner → Chief (your digital twin) → Board (Director of Finance, Director of Governance) → AI CEO → CFO.
- **gaas.v5 gate** on every distribution; **Change Control** for material/critical financial actions; **DCS append-only** ledger; **arms-length agency** (operational agents cannot rewrite the distribution policy — only the Board, on your direction, can).
- **Materiality approvals (as built, W463 — `agentic_core/economy/governance.py`).** A distribution cycle whose estimated distributable (declared or recognised revenue plus pending venture returns and inter-VSB receipts, less costs and reserves at the reserve rate), or an inter-VSB transfer (a contract settlement included) whose amount, is at or above `ECONOMY_MATERIALITY_WST` (default 250,000 WST — virtual only) does not run: the economy files a Change Control hold (CRITICAL tier — the Owner's ruling of 2026-09-14, W464; it fell to MEDIUM by the tier map's default until then) identified by what filed it (`change_type` `economy_material`, `submitted_by` `economy:<api|heartbeat|transfer>`, the VSB, and for a transfer its counterparty). `POST /api/v1/cca/submit` refuses that type and the hold titles (422). Below the threshold the action proceeds without a hold; a gate error on a material amount holds.
  - **Who decides (W464, FU-014).** Only the Owner's explicit decision: `override_decision` with `admin_decision_for_critical: true` (with auth on, an admin principal) — the Governance hub's Sovereign Sanctum sends exactly that. A review records a recommendation and holds it (`hold_reason` `critical_requires_admin_decision`); no §17.5 pre-validation is run for an economy hold (its implement path never reads one). A record is decided under its effective tier, so a hold filed as MEDIUM before the ruling is decided as CRITICAL too. The gate releases only an approval recorded as the Owner's explicit decision (`decision_source` `admin_override`): an approval a review made before the ruling — or one with no decision recorded — releases nothing; the next request withdraws it, saying why, and asks again as a fresh CRITICAL hold, and `POST /api/v1/cca/{id}/implement` can retire it. Rejections a review made before the ruling still stand (refusing is the restrictive side) and say what made them.
  - **One live record per action.** The gate's decisions for one (VSB, action kind, counterparty), and any give-back, run under one per-action lock. While a hold is `submitted` its amount is re-estimated as the intake changes; once `under_review` it is not, and the review is refused (409) when the `expected_est_distributable_wst` it sends differs from the hold, or when the amount moved during the review.
  - **What an approval releases.** One action, spent once (the record becomes `implemented` when spent): a transfer of at most the approved amount to the same counterparty; an API cycle on at most the revenue it declared, at least the costs it declared and at most the returns/receipts it was filed with; a heartbeat cycle on exactly the recognised events it was filed for that are still pending. A cycle's release is re-estimated at the request's reserve rate; no release exceeds the approved amount, and none is a release of nothing. Intake that arrives later waits for the next cycle. `POST /api/v1/cca/{id}/implement` refuses an approved economy hold the gate can still release (409) and retires one that can never be released as `withdrawn` (admin only when auth is enabled).
  - **Give-back.** When the spent action never ran (the gaas.v5 gate blocked it before it started, or a failed transfer's sender ledger shows no debit), exactly that spend is restored to `approved`, under the same lock — and not when a newer record for the action has been approved, spent, rejected, taken under review, or is a hold that approval could not release. A spend counts as the approved action having run only once the action writes a `released_action_ran` marker on the record (a cycle as it starts; a transfer once its debit has posted). A cycle that raised after it started, or a transfer whose debit posted or cannot be ruled out, keeps the approval spent and says so in the UEG.
  - **Rejection.** A rejection refuses exactly the action it was filed for (status `rejected_by_change_control`, carrying `rejected_by`) while it is the newest decided record for that action (a spend included). While no approved action is known to have run since the rejection, a changed action — or the same action while a spend is unmarked — is filed as a new hold with `follows_rejection`, so the Owner sees the earlier refusal. (Before W464 that link was what kept a review from deciding such a hold; every hold is CRITICAL now, so it is information.) The Governance hub's Sanctum lists every material hold with the other CRITICAL changes under "Awaiting an explicit decision", with the amount. Every Change Control decision on a hold made since W464 — the Owner's approval or rejection, and a retirement through `/implement` — is also written to the UEG (`cca.change_approved` / `cca.change_rejected` / `cca.change_retired`, FU-013); the gate's own withdrawals (superseded, unreleasable, or an approval not the Owner's) reach it as `economy.materiality_hold_withdrawn`.
  - **Service-contract settlements (as built, W465 — `agentic_core/api/economy.py`, register FU-015/FU-024).** A settle first claims the contract under its store lock, with a transfer id persisted on the claim; a second settle while a claim is live is refused (409, nothing paid). A retry after a crash reuses that id and asks the client's ledger first: a debit already posted is completed (the provider's missing credit is queued once — each receiver keeps an untrimmed list of the ids it was credited), never paid again. Every contract change re-reads the store inside the lock and writes atomically, so a delivery whose cascade ran for minutes can no longer write an old copy over a settlement made meanwhile; the 500-row cap drops only settled contracts; an unreadable store is refused (503), never read as empty. An unpaid settlement is recorded as what it was — `held` for the Owner, `rejected` (by whom), `blocked` by the gaas gate, `gate_error`, `decided_concurrently` or `unknown` — the contract stays `delivered`, and only a hold is flagged `held`. A blocked answer mentions a handed-back approval only when one was spent. The pending-transfers store is read strictly by every writer, before any debit — the document and every receiver record's shape — so an unreadable queue refuses a transfer (503) instead of replacing every receiver's queue.
  - **Stranded transfers (as built, W466 — `agentic_core/economy/transfers.py`, register FU-023).** A transfer debits the sender, then queues the receiver's credit; a debit now carries its transfer and an open receiver leg, closed once the receiver's queue holds the id. A transfer whose credit never landed (the receiver's queue busy or unwritable on the request and its retry) is answered 503 naming the transfer id — never a bare 500 a retry would pay again — and is completed once by a replay that can never debit: from the transfer panel's **Complete** button (the page lists the sender's open legs from the ledger, so it survives a reload), `POST /api/v1/economy/transfers/{id}/complete` (the sender's owner), `POST /api/v1/economy/transfers/reconcile` (platform), or the heartbeat every fifth beat while autonomous economy is on. A payment a live settlement is completing is left to that settlement; a transfer the receiver already holds is only closed; debits made before W466 are never completed (whether they were credited cannot be proven). A sender whose ledger cannot be read whole posts no new transfer (503, nothing debited); the page lists a sender's open legs from the ledger — never payments a live settlement is completing or credits that already landed — and keeps Transfer locked until that check has read the ledger.
  - **Recognised revenue is distributed once (as built, W467 — `agentic_core/economy/governance.py`, `revenue.py`, `metabolism.py`; register FU-022, FU-043, FU-044).** The heartbeat's governed cycle consumes the recognised events it was gated on under a token *before* it runs (`economy.cycle_intake_consumed`), and runs on exactly the events it consumed — re-gated if another cycle took some first. A cycle's first ledger write is one atomic save: when the cycle raises before it lands, its events, the inter-VSB receipts and venture returns it drained, and the Owner's approval are all given back; when it lands, the events stay consumed and a spent approval stays spent (it may have partly posted). Either way `economy.cycle_raised` records what came back. The API cycle counts its approval as run only once it writes, too. The revenue-events store is read strictly by every writer and by the gate's peek — an unreadable store is refused, never overwritten — and its 2,000-row cap drops only consumed, settled events. A consume whose process stopped before its first write is given back by the stranded-consume pass (every fifth beat with autonomous economy on; `economy.cycle_intake_reconciled`).
  - **The books are refused, never replaced (as built, W468 — `agentic_core/economy/ledger.py`, `transfers.py`, `governance.py`, `living_vsbs.py`, `api/economy.py`; register FU-041).** A VSB ledger is read by one strict reader: a file that does not exist is new books, and a file that exists is read whole — finite balances and amounts, balanced postings, closes within the postings — or refused (`LedgerUnavailable`). It is never answered with empty books or a valid prefix, which one posting used to save over the real ones. Every write re-reads under the store lock and saves nothing on a refusal, and the writer keeps the reader's shape: a posting that would overflow a balance is refused (`LedgerWriteRefused`). A cycle on an unreadable ledger is refused before any gate — no hold filed, no approval spent, nothing drained — with a 503 (or a 409 for a refused write) from the API and `ledger_unavailable` on the heartbeat, recorded once per outage on the UEG. The close, ledger and board-pack routes answer 503, and a transfer from an unreadable sender debits nothing. A heartbeat visit that raises still advances the rotation and shows on the living roster; its hold keeps a standing Change Control decision and follows the ledger as it reads now. Cycle revenue and costs are bounded at 1e15 WST. There is no in-product repair of an unreadable ledger yet (FU-056).
- **Transparency:** live financial Board Pack + UEG audit trail; you can inspect or adjust any proportion at any time.

## 9. Implementation Plan (approved 2026-06-21; built W215–W221, hardened through W442 — kept as the record of the plan)
1. **`agentic_core/economy/` module:** virtual double-entry ledger + chart of accounts per VSB (extends Capital Fund).
2. **Entity-type templates:** the 9 forms in §2 as config (governance + compliance + distribution defaults), selectable at VSB generation; wire into Genesis `/establish` + VSB spawn + the frontend generation UI.
3. **Distribution engine:** the §4 waterfall as a scheduled, governed cycle (gaas + Change Control gated), logging splits to the UEG.
4. **Charity-intelligence engine:** §5 ingestion → scoring → allocation (sources per the 2026-06-21 ruling).
5. **User-project investment engine:** §6 competitive selection + portfolio tracking.
6. **Owner payments ledger:** §7 virtual accruals; real-money seam left disabled.
7. **Financial Board Pack + dashboards:** owner-facing reporting + controls (adjust proportions via the Chief/Board).
8. **Compliance pack:** jurisdiction rules per your answer to §9.3; full audit.
9. **Verification:** unit + integration tests; simulated end-to-end profit cycle; tsc; honest "simulated, not real money" labelling throughout.

## 10. Ethics & Safeguards (binding)
- **Halal/Waqf integrity:** capital preservation where the form requires it; ethical causes only; beneficence by design.
- **Honesty:** simulated finance is always labelled simulated; no real funds move without explicit authorisation + compliance gate.
- **Owner sovereignty:** you can adjust, pause, or override any flow at any time via the Chief/Board.
- **Auditability:** every entry append-only and reviewable.

---

> **Status (corrected W446):** this design was approved and built (virtual/simulated WST; the Owner's 2026-06-21 decisions — proportions, jurisdiction UK/London, default entity type Waqf-Ltd Hybrid, the four causes and the 100%-donation-only screen — are in effect; see `WORKSTATION_IDBO_UNDERSTANDING.md` §9 and vision §12's recorded block). Real-money rails, Stripe and any live payment path stay behind the Owner's explicit authorisation and a compliance/KYC review.
