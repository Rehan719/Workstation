# DRAFT - not advice, not a professional's view

> DRAFT — prepared by the platform's AI for a qualified professional's review; not legal advice; not approved; not in force

## The Law boundary (FU-3245; one of the six bodies of the solicitor's pack)

Written 2026-12-25 by round G137c on the Owner's ruling of that day, for the solicitor's review within the pack
[file: docs/assurance/outside_review/pack-solicitor.md]. It states where the records put the line between the Law
tools' legal information and the activities the law reserves, and asks whether the line holds. It decides nothing.

How to read it. Every statement about the platform cites the file it is read from, after the word file; every
statement about the law cites a dated row of docs/SOURCES.json, after the word row [file: docs/SOURCES.json]. Where
the records are silent: "not stated in the records — for the professional to answer". The jurisdiction is England
and Wales for the reserved activities, within the UK [file: docs/REGULATORY_APPLICABILITY.json]. Customers are
adults only: the eight holds the children's code row names (H01, H02, H03, H17, H21, H24, H58 and H63) are held at
launch (decision E1), and the launch is adults only (decision E2) [file: docs/REGULATORY_APPLICABILITY.json]
[file: docs/HOLDS_REGISTER.json].

## Standing notes (the 28 Nov rule, FU-1817 and FU-2752)

- The 28 Nov rule: no further outside letters until the product is complete; the legal review comes after build
  complete [file: docs/FABLE_DELIVERY_PROMPT.md]; the platform sends nothing
  [file: agentic_core/ivva/outside_review.py].
- FU-1817: a qualified person's view of the Law pages comes before any public release, within the one solicitor's
  engagement [file: docs/FOLLOWUPS.json].
- FU-2752: a row moves only by the Owner's dated record of the professional's answer [file: docs/FOLLOWUPS.json].

## What the records hold

- The register's row uk-law-reserved: Law's tools (legal information, guided steps and documents); obligation class:
  the six reserved legal activities; status unresolved; it touches H54 and the Law pages
  [file: docs/REGULATORY_APPLICABILITY.json].
- The law as read: six reserved legal activities (a right of audience, the conduct of litigation, reserved
  instrument activities, probate activities, notarial activities, the administration of oaths); legal advice or
  assistance is a legal activity and is not among the six [row: lsa-2007-s12] [row: lsa-2007-sch2].
- A subject that is regulated advice (immigration, a debt solution, a claim managed for someone) is answered with
  information and a route to an authorised person, never advice (the Owner's ruling of 2026-10-12); a question
  naming one is recognised by its words and nothing composes an answer to it [file: agentic_core/legal/boundaries.py].
- The live legal matter's folder is never sent to any outside service (the Owner's ruling of 2026-10-03)
  [file: agentic_core/ai/data_class.py].
- Rights and relationships guidance, as texts a scholar on the roster signs off one by one, is held (H54) [file: docs/HOLDS_REGISTER.json].
- Research, its page and both its reports read whole on 26 December 2026: the authors conclude that people expect a minimum accuracy, no consequential action without informed consent,
  some human oversight, access to redress and protection of personal data [row: lsb-ai-consumer-expectations-2026];
  the professional body's guide on generative AI says it is not legal advice [row: law-society-genai].

## Questions for the professional

1. Does any Law tool, as built (legal information, guided steps, documents), carry on a reserved legal activity, in
   particular a reserved instrument activity when a document is prepared [row: lsa-2007-sch2]?
2. Is the boundary for regulated advice (information and a route to an authorised person) drawn where the law
   needs it, and does any other subject belong on it [file: agentic_core/legal/boundaries.py]?
3. What the Law pages must say to a person before they rely on any information: not stated in the records — for the
   professional to answer.
4. Whether the Law pages' information, with no person reviewing each answer, needs any insurance or regulated
   person behind it: not stated in the records — for the professional to answer.

## Not stated in the records — for the professional to answer

- The Law pages' own words as a person will read them at release.
- Scotland's and Northern Ireland's rules: the reserved activities read are England and Wales only.

## Source reads still needed

The professional body's guide is read only to its introduction [row: law-society-genai]. Any amendment to section 12
not shown on the page read is not read [row: lsa-2007-s12].
