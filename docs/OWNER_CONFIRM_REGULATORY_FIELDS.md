# For the Owner: confirm or correct four fields of each regulatory row

Rendered by `scripts/touch_census.py write` from `docs/REGULATORY_APPLICABILITY.json`; not edited by hand. On the Owner's ruling of 2026-12-25 (FU-3107, "follow recommendations"), each row's intended purpose, customer group, data classes and decision owner were DRAFTED by AI from the touch census and the platform's own records. None is confirmed: confirming is the Owner's own act. Information for the Owner, not advice.

## How to confirm

- Read each line below. For each row, say "confirmed" or give the corrected words for any field.
- Confirmation is made by the Owner, signed in at their own session (`agentic_core/holds.py` `confirm_field`, which refuses a model, a loop principal, a machine name, an MCP client and an issued key: `owner_ids.person_refusal`), and kept as the Owner's dated record (kind, digest, day) on the field.
- Until a field is confirmed the release gate does not read it: a drafted field changes no hold's answer.

## The rows (intended purpose; customer group; data classes; decision owner)

- [ ] **uk-osa-user-to-user** (UK): to let adults share content with each other in circles, organisation channels, Ask a Scholar by people and forums; adults (18 or over) in the UK; a child is not a customer while the children's tools are held (decision E1); religious, children, recording, location, posted_words, money; the Owner, as the platform's operator, with the professional the row names advising.
- [ ] **uk-childrens-code** (UK): to offer the children's tools, and any part of the service a child is likely to use; adults (18 or over) in the UK; a child is not a customer while the children's tools are held (decision E1); religious, health, children, recording, location, posted_words, money; the Owner, as the platform's operator, with the professional the row names advising.
- [ ] **uk-dp-fee** (UK): to keep and use the personal data of people other than the Owner, so they can hold an account; adults (18 or over) in the UK; a child is not a customer while the children's tools are held (decision E1); religious, health, children, recording, location, posted_words, money; the Owner, as the platform's operator, with the professional the row names advising.
- [ ] **uk-dp-dpia** (UK): to keep a person's religious practice, health and children's records so the person's own tools work; adults (18 or over) in the UK; a child is not a customer while the children's tools are held (decision E1); religious, health, children, recording, location, posted_words, money; the Owner, as the platform's operator, with the professional the row names advising.
- [ ] **uk-dp-complaints** (UK): to answer a person's data protection complaint; adults (18 or over) in the UK; a child is not a customer while the children's tools are held (decision E1); religious, health, children, recording, location, posted_words, money; the Owner, as the platform's operator, with the professional the row names advising.
- [ ] **uk-care-intended-purpose** (UK): to give general wellbeing and care information and tools, and any clinical score; adults (18 or over) in the UK; health; the Owner, as the platform's operator, with the professional the row names advising.
- [ ] **uk-law-reserved** (England and Wales): to give legal information, guided steps and documents a person prepares for themselves; adults (18 or over) in England and Wales; religious; the Owner, as the platform's operator, with the professional the row names advising.
- [ ] **uk-money-simulated-wst** (UK): to let people use virtual WST, a simulated currency with no real value, inside the platform; adults (18 or over) in the UK; religious, money; the Owner, as the platform's operator, with the professional the row names advising.
- [ ] **uk-money-subscription** (UK): to take a subscription through an established payment provider; adults (18 or over) in the UK; money; the Owner, as the platform's operator, with the professional the row names advising.
- [ ] **uk-money-marketplace** (UK): to let one person buy another person's listing in the marketplace; adults (18 or over) in the UK; money; the Owner, as the platform's operator, with the professional the row names advising.
- [ ] **uk-money-custody** (UK): to hold money for another person or entity; adults (18 or over) in the UK; religious, money; the Owner, as the platform's operator, with the professional the row names advising.
- [ ] **uk-money-investment** (UK): to describe an entity's capital, funds and returns as investment; adults (18 or over) in the UK; religious, money; the Owner, as the platform's operator, with the professional the row names advising.
- [ ] **uk-money-tokenisation** (UK): to record units or shares of an entity as tokens; adults (18 or over) in the UK; money; the Owner, as the platform's operator, with the professional the row names advising.
- [ ] **uk-money-swf** (UK): to pool the platform's entities' funds in a sovereign wealth fund (proposed; not built); adults (18 or over) in the UK; money; the Owner, as the platform's operator, with the professional the row names advising.
- [ ] **uk-incorporation-trigger-1** (UK): to trade as a sole trader until the first trigger, then as a company; adults (18 or over) in the UK; money; the Owner, as the platform's operator, with the professional the row names advising.
- [ ] **eu-ai-act** (EU): to offer the platform's AI features to an EU audience; adults in the EU, only once the Owner's release manifest names an EU audience; a child is not a customer while the children's tools are held (decision E1); religious, health, children, recording, location, posted_words, money; the Owner, as the platform's operator, with the professional the row names advising.
- [ ] **eu-cyber-resilience** (EU): to offer the platform, a product with digital elements, to an EU audience; adults in the EU, only once the Owner's release manifest names an EU audience; a child is not a customer while the children's tools are held (decision E1); religious, health, children, recording, location, posted_words, money; the Owner, as the platform's operator, with the professional the row names advising.
- [ ] **uk-consumer-terms** (UK): to let a person hold an account and use the platform's core under its terms, as a consumer; adults (18 or over) in the UK; a child is not a customer while the children's tools are held (decision E1); religious, health, children, recording, location, posted_words, money; the Owner, as the platform's operator, with the professional the row names advising.

## Sources of each draft

- intended purpose: the row's activity and obligation class (docs/REGULATORY_APPLICABILITY.json).
- customer group: the row's jurisdiction, and the adults-only launch with the children's tools held (decisions E1 and E2, the basis of the row uk-childrens-code).
- data classes: the census's data classes (docs/HOLDS_REGISTER.json, each hold's census) of the holds the row touches, every hold for an every-hold row.
- decision owner (a role, never a name): docs/REGULATORY_APPLICABILITY.json changed_by (a row's status moves only on the Owner's dated record) and the row's professional.
