# DRAFT - not advice, not a professional's view

> DRAFT — prepared by the platform's AI for a qualified professional's review; not legal advice; not approved; not in force

## Care's intended purpose (FU-3245; one of the six bodies of the solicitor's pack)

Written 2026-12-25 by round G137c on the Owner's ruling of that day, for the solicitor's review within the pack
[file: docs/assurance/outside_review/pack-solicitor.md], and for a medical device regulatory professional later. The
register names that professional, engaged only when a Care tool with a possible medical purpose is to go public
[file: docs/REGULATORY_APPLICABILITY.json]. This draft states what the Care tools are, as the records describe them,
so that the intended purpose can be read; it does not say whether any tool is a medical device.

How to read it. Every statement about the platform cites the file it is read from, after the word file; every
statement about the law or guidance cites a dated row of docs/SOURCES.json, after the word row
[file: docs/SOURCES.json]. Where the records are silent: "not stated in the records — for the professional to
answer". The jurisdiction is the UK. Customers are adults only:
the eight holds the children's code row names (H01, H02, H03, H17, H21, H24, H58 and H63) are held at
launch (decision E1), and the launch is adults only (decision E2) [file: docs/REGULATORY_APPLICABILITY.json]
[file: docs/HOLDS_REGISTER.json].

## Standing notes (the 28 Nov rule, FU-1817 and FU-2752)

- The 28 Nov rule: no further outside letters until the product is complete [file: docs/FABLE_DELIVERY_PROMPT.md];
  the platform sends nothing [file: agentic_core/ivva/outside_review.py].
- FU-1817: the one solicitor's engagement before anyone but the Owner is invited [file: docs/FOLLOWUPS.json].
- FU-2752: a row moves only by the Owner's dated record of the professional's answer [file: docs/FOLLOWUPS.json].

## What the records hold

- The register's row uk-care-intended-purpose: Care's tools and any clinical score; obligation class: whether
  software has a medical purpose; status unresolved; held at launch (decision E11); it names three
  sources read, each on 2026-12-26 [file: docs/REGULATORY_APPLICABILITY.json]: the regulator's page on software and AI
  as a medical device [row: mhra-software-ai-as-medical-device], its guidance on stating an intended purpose
  [row: mhra-samd-intended-purpose], and regulation 2 of the Medical Devices Regulations 2002, the meaning of a medical
  device [row: uksi-2002-618-medical-devices-reg2].
- The Care tools the code lists: a care plan, a published score (NEWS2) computed with nothing composed, a
  safeguarding concern triaged by the Care Act 2014's process guidance, and a clinical handover document
  [file: agentic_core/api/care.py].
- A clinical score for someone's direct care (and any score whose purpose is not answered) is held: the answer
  carries no score, band or summary. With sign-in on and a reviewer on the roster named, it is kept for that
  reviewer to release or decline; otherwise nothing typed is kept and no score is shown. A score for training with
  made-up observations is labelled as training (the Owner's ruling of 2026-11-27, decision 14)
  [file: agentic_core/care/hold.py].
- The score's bands and thresholds match the published charts as read [row: rcp-news2]
  [file: agentic_core/care/scoring.py].
- The wellbeing record (H07) is held until the solicitor has read its assessment and the Owner releases it
  [file: docs/HOLDS_REGISTER.json] [file: docs/compliance/DPIA_WELLBEING_DRAFT.md].
- Care and health material is never sent outside the platform (the Owner's ruling 4 of 2026-11-27)
  [file: agentic_core/ai/data_class.py].
- Guidance read on health IT applicability: wellbeing and lifestyle capabilities are not health or care services
  [row: nhs-dcb-applicability].

## Questions for the professional

1. Read with the descriptions above, does any Care tool have a medical purpose, and which of its words decide it?
2. Does holding a direct-care score for a named reviewer change the intended purpose, or only the risk?
3. What the Care pages must say of their purpose before any tool goes public: not stated in the records — for the
   professional to answer.
4. Whether health data processed by Care needs a condition of its own [row: uk-gdpr-article-9]: for the
   professional.

## Not stated in the records — for the professional to answer

- The intended users of each Care tool (a professional, a carer, the person themself).
- Any statement of intended purpose in the Care pages' own words.

## Source reads still needed

The other provisions of the Medical Devices Regulations 2002, and the regulator's PDF guidance on standalone software,
are not read [file: docs/REGULATORY_APPLICABILITY.json]. The health IT guidance beyond its six steps is not read [row: nhs-dcb-applicability].
