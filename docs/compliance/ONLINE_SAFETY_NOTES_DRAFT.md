# DRAFT - not advice, not a professional's view

> DRAFT — prepared by the platform's AI for a qualified professional's review; not legal advice; not approved; not in force

## Online safety notes (FU-3245; one of the six bodies of the solicitor's pack)

Written 2026-12-25 by round G137c on the Owner's ruling of that day, for the solicitor's review within the pack
[file: docs/assurance/outside_review/pack-solicitor.md]. It decides nothing: whether any feature is a user-to-user
service, and what must be in place before it opens, are the professional's questions.

How to read it. Every statement about the platform cites the file it is read from, after the word file; every
statement about the law cites a dated row of docs/SOURCES.json, after the word row [file: docs/SOURCES.json]. Where
the records are silent: "not stated in the records — for the professional to answer". The jurisdiction is the UK.
Customers are adults only: the children's tools, child accounts, the guardian link and a teacher's link to a child
are among the held features: the eight holds the children's code row names (H01, H02, H03, H17, H21, H24, H58 and H63) are held at
launch (decision E1), and the launch is adults only (decision E2) [file: docs/REGULATORY_APPLICABILITY.json]
[file: docs/HOLDS_REGISTER.json].

## Standing notes (the 28 Nov rule, FU-1817 and FU-2752)

- The 28 Nov rule: no further outside letters until the product is complete [file: docs/FABLE_DELIVERY_PROMPT.md];
  the platform sends nothing [file: agentic_core/ivva/outside_review.py].
- FU-1817: the one solicitor's engagement before anyone but the Owner is invited [file: docs/FOLLOWUPS.json].
- FU-2752: a row moves only by the Owner's dated record of the professional's answer [file: docs/FOLLOWUPS.json].

## What the records hold

- The register's row uk-osa-user-to-user: features where people share content with each other (circles,
  organisation channels, Ask a Scholar by people, forums); obligation class: an illegal-content risk assessment and a
  children's access assessment before such a feature opens; status unresolved; it touches 26 holds, all held at
  launch (decision B2) [file: docs/REGULATORY_APPLICABILITY.json].
- The source read so far: the regulator's page on AI chatbots, which says a chatbot that lets a person interact only
  with the chatbot and no other users, searches no multiple sites or databases and cannot generate pornographic
  content is not covered [row: ofcom-ai-chatbots].
- The held sharing features include organisation channels (H44), community boards (H64), community events (H65), two
  entities' own channel (H67), Ask a Scholar by people (H14) and AI Ask-a-Scholar drafts (H22); each opens only on the
  row resolved by a professional's answer, and no row is released to the public without the Owner's dated release
  in it [file: docs/HOLDS_REGISTER.json].
- Human moderation (H58) is held: it needs a roster of at least two people other than the Owner's own accounts, and
  the Owner's answer to who moderates at public release [file: docs/HOLDS_REGISTER.json]. The flag-only AI assist
  (H59) is held behind H58 [file: docs/HOLDS_REGISTER.json].
- The threat model names the boundaries person-person, moderation, moderation-assist and community boards
  [file: docs/THREAT_MODEL.json].
- The children's code row: standard 3 only is read (establish age with certainty fit for the risk, or apply the
  code's standards to everyone) [row: ico-childrens-code-3]; the adults-only launch applies the code's defaults to
  everyone (decision E2) [file: docs/REGULATORY_APPLICABILITY.json].

## Questions for the professional

1. Is any held sharing feature above a user-to-user service, and does an AI companion that only one person talks to
   fall outside, as the regulator's page reads [row: ofcom-ai-chatbots]?
2. For a feature that is in scope: what the illegal-content risk assessment and the children's access assessment
   must hold before it opens, given that customers are adults only.
3. Whether an adults-only service that applies the children's code's defaults to everyone needs an age check, and of
   what certainty [row: ico-childrens-code-3].
4. What a moderation roster must be before H58 opens: not stated in the records — for the professional to answer.

## Not stated in the records — for the professional to answer

- The size of any audience, and any reporting or record-keeping duty that follows from it.
- Whether a service with no outside users yet has any duty now.

## Source reads still needed

The one row of docs/SOURCES.json read on the online safety statute is the regulator's chatbot page; another row
names the statute and the regulator's codes only as not read [file: docs/SOURCES.json]: the statute's own text and the codes are not read. The other fourteen standards of the children's code are not read
[row: ico-childrens-code-3].
