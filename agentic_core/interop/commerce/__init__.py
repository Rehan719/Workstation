"""Phase 17, Agentic Commerce (merged round G35: W3325, AP-26, P17.25; W3326, AP-27, P17.26).

  types.py     the 2026-04-17 specification's shapes, read strictly (no float; amounts integer minor units); the wire
               schema is vendored (G93 read its currency fields); nothing is serialised to it yet.
  modes.py     the four money modes: wst (inside this instance, through the marketplace's purchase), synthetic
               (fixtures), processor_sandbox (AP-28: no checkout is made in it) and real (ALWAYS refused); XWS and XTS
               in currency fields, never "WST"; the one float conversion into the ledger (to_ledger_wst).
  checkout.py  create, update, complete, cancel and get a checkout session for an entity acting as merchant; an agent
               prepares, only the buyer (a person) completes, with a person's exact commerce.checkout_wst; the store
               and the idempotency records.
  orders.py    order records from completed sessions.
  refunds.py   commerce.refund (HIGH), never above the captured amount; WST through the marketplace's own refund.
  disputes.py  records and states only: a dispute never moves money.
  feed.py      the entity's own active, priced listings, read now; no person's data.
  webhooks.py  inbound only, signed, replay-refused, and off (COMMERCE_WEBHOOKS).
The processor sandbox (merged round G97, AP-28, P17.27) is agentic_core/adapters/processor_sandbox.py: a processor's
test API answered from recorded fixtures only, under an explicit test key, off (PROCESSOR_SANDBOX); no route calls it.
The routes are agentic_core/api/agent_commerce.py; every POST is on the reviewer's floor (auth/core.py
REVIEWER_REFUSED), held by scripts/reviewer_money_census.py. Nothing here listens, connects or moves real money.
Importing this package imports nothing."""
