# DRAFT - not advice, not a professional's view

> DRAFT — prepared by the platform's AI for a qualified professional's review; not legal advice; not approved; not in force

## Consumer information: questions (FU-3245; one of the six bodies of the solicitor's pack)

Written 2026-12-25 by round G137c on the Owner's ruling of that day, for the solicitor's review within the pack
[file: docs/assurance/outside_review/pack-solicitor.md]. It states what the records say about the terms a person
accepts and asks what a trader must tell a consumer. Cancellation and refunds are declined until the solicitor
answers: this draft words no cancellation or refund term.

How to read it. Every statement about the platform cites the file it is read from, after the word file; every
statement about the law cites a dated row of docs/SOURCES.json, after the word row [file: docs/SOURCES.json]. Where
the records are silent: "not stated in the records — for the professional to answer". The jurisdiction is the UK.
Customers are adults only: child accounts are held (H24), and
the eight holds the children's code row names (H01, H02, H03, H17, H21, H24, H58 and H63) are held at
launch (decision E1), and the launch is adults only (decision E2) [file: docs/REGULATORY_APPLICABILITY.json]
[file: docs/HOLDS_REGISTER.json].

## Standing notes (the 28 Nov rule, FU-1817 and FU-2752)

- The 28 Nov rule: no further outside letters until the product is complete [file: docs/FABLE_DELIVERY_PROMPT.md];
  the platform sends nothing [file: agentic_core/ivva/outside_review.py].
- FU-1817: the one solicitor's engagement, whose scope includes the terms [file: docs/FOLLOWUPS.json].
- FU-2752: a row moves only by the Owner's dated record of the professional's answer [file: docs/FOLLOWUPS.json].

## What the records hold

- The register's row uk-consumer-terms: the terms a person accepts to hold an account and use the platform's core;
  obligation class: the fairness and transparency of a consumer contract's terms and what a trader tells a consumer
  before one is made; status unresolved [file: docs/REGULATORY_APPLICABILITY.json].
- The source read: Part 2 of the Consumer Rights Act 2015, on unfair terms; a term is unfair if, contrary to good
  faith, it causes a significant imbalance to the consumer's detriment, and an unfair term does not bind the consumer
  [row: cra-2015-part-2]. The Unfair Contract Terms Act 1977's Part I, which bars excluding liability for death or
  personal injury from negligence, no longer covers consumer contracts since 1 October 2016, as the row reads it
  [row: ucta-1977-part-1]; the Consumer Rights Act 2015 has its own rule: a trader cannot exclude or restrict
  liability for death or personal injury resulting from negligence [row: cra-2015-part-2].
- Read whole on 26 December 2026 by the Owner's laptop session, as facts only: what a trader tells a consumer before a
  distance contract, the 14-day right to cancel and the refund that follows [row: uksi-2013-3134-consumer-contracts];
  the rights in digital content supplied for a price [row: cra-2015-part-1-chapter-3]; and the subscription-contract law
  that comes into force on 1 January 2027 [row: uksi-2026-1365-dmcca-commencement-4]: the 2024 Act's chapter, with the
  contracts it leaves out and the notices it asks for [row: dmcca-2024-part-4-chapter-2], and the regulations on
  cancelling and refunds [row: uksi-2026-1275-subscription-contracts]. Nothing here says whether any of it applies to
  this product.
- No real money moves: real-money operation is held behind its own authorisation (H25)
  [file: docs/HOLDS_REGISTER.json]; the platform's currency is virtual and simulated, with no real value (row
  uk-money-simulated-wst) [file: docs/REGULATORY_APPLICABILITY.json]; a funding record never counts money as
  received while money is virtual, whatever any setting says, REAL_MONEY_ENABLED among them
  [file: agentic_core/economy/funding.py].
- Sign-up by the public is off by default; the switch is the Owner's [file: agentic_core/auth/core.py].
- The register's row uk-money-subscription: a subscription through an established payment provider; real-money
  operation and any real charge are off at launch (decision D1) [file: docs/REGULATORY_APPLICABILITY.json].
- The commercial terms stated from the backend (the pricing page, the estimator, an entity's terms) are held (H36)
  [file: docs/HOLDS_REGISTER.json].

## Questions for the professional

1. Is a free account, with no real charge, a consumer contract at all?
2. What a trader must tell a consumer before a contract is made, for the account as it will open: not stated in the
   records — for the professional to answer.
3. Cancellation and refunds: what the terms must say, and when. Declined in this draft until the solicitor answers.
4. Which terms of the platform's core, once drafted, need the fairness reading of Part 2 [row: cra-2015-part-2].
5. The trader's identity as the terms state it: the Owner trades as a sole trader until the first trigger (row
   uk-incorporation-trigger-1) [file: docs/REGULATORY_APPLICABILITY.json]; how the terms name the trader is for
   the professional.
6. The subscription-contract law, in the words its row holds [row: dmcca-2024-part-4-chapter-2]:

> Which of the platform's paid plans, free or lower-rate trials and renewals, if any, would be subscription contracts under section 254, and does anything in Schedule 22, or a customer acting in the course of business, change that?

7. And, in the words of the same row [row: dmcca-2024-part-4-chapter-2]:

> For contracts made online from 1 January 2027, what key and full information, final-step wording, reminder and cooling-off notices, way of ending and refund calculation would be needed, and which rules govern contracts made before that date?

## Not stated in the records — for the professional to answer

- The terms of use: the community boards' release waits for them to be published (H64)
  [file: docs/HOLDS_REGISTER.json]; their wording is for the professional to review once drafted.

## Source reads still needed

The government's guidance on the 2013 Regulations, the 2015 Act's chapters on goods and services, and any guidance on the
subscription chapter are not read [file: docs/SOURCES.json].
