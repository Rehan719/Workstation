# DRAFT - not advice, not a professional's view

> DRAFT — prepared by the platform's AI for a qualified professional's review; not legal advice; not approved; not in force

## Processors and the data protection officer: questions (FU-3245; one of the six bodies of the solicitor's pack)

Written 2026-12-25 by round G137c on the Owner's ruling of that day, for the solicitor's review within the pack
[file: docs/assurance/outside_review/pack-solicitor.md]. It lists the outside parties the records show may touch a
person's data, and asks; it names no processor agreement: whether any exists is not stated in the records — for the professional to answer.

How to read it. Every statement about the platform cites the file it is read from, after the word file; every
statement about the law cites a dated row of docs/SOURCES.json, after the word row [file: docs/SOURCES.json]. Where
the records are silent: "not stated in the records — for the professional to answer". The jurisdiction is the UK.
Customers are adults only:
the eight holds the children's code row names (H01, H02, H03, H17, H21, H24, H58 and H63) are held at
launch (decision E1), and the launch is adults only (decision E2) [file: docs/REGULATORY_APPLICABILITY.json]
[file: docs/HOLDS_REGISTER.json].

## Standing notes (the 28 Nov rule, FU-1817 and FU-2752)

- The 28 Nov rule: no further outside letters until the product is complete [file: docs/FABLE_DELIVERY_PROMPT.md];
  the platform sends nothing [file: agentic_core/ivva/outside_review.py].
- FU-1817: where other people's data may be kept is a solicitor's question, answered before anyone else's data is
  stored there [file: docs/FOLLOWUPS.json].
- FU-2752: a row moves only by the Owner's dated record of the professional's answer [file: docs/FOLLOWUPS.json].

## The outside parties the records name

| Party (by kind) | What the records say | Read from |
|---|---|---|
| The hosting provider | the release machine runs in a United States region | docs/DEPLOYMENT.md |
| The hosting provider's logging agent | not set by the tree; whether it is on is for the Owner to confirm on the machine | docs/PRIVACY_FACTS.json |
| Outside model providers | a call leaves only with the Owner's switch on (off by default) and only with a data class that may leave; religious, care and health, children's education and legal-matter material never leave | agentic_core/app_mvp.py; agentic_core/ai/data_class.py |
| The recitation audio publisher | sees the device's network address when play is pressed; nothing is loaded before | docs/PRIVACY_FACTS.json |
| The maker of the person's browser | when a person presses the voice button, their browser may send the voice to its maker to be turned into words, and may send a reply's words to be read aloud; perhaps in another country; the page says so beside the control; both are closed on the faith, children's, care, law and safeguarding pages, for an entity of faith, care or law, and to a child | docs/PRIVACY_FACTS.json |
| The uptime check | reads the health page and e-mails the Owner when it fails; what else it carries: not stated in the records — for the professional to answer | docs/DEPLOYMENT.md |

Each row of the table is cited here as well: [file: docs/DEPLOYMENT.md] [file: docs/PRIVACY_FACTS.json]
[file: agentic_core/app_mvp.py] [file: agentic_core/ai/data_class.py]. Each outside provider's features, retention
and permitted uses are registered row by row [file: docs/PROVIDER_FEATURES.json].

## The data protection officer

- The records say: none appointed; the Owner is a sole trader; whether one is needed is a question for the solicitor
  [file: docs/compliance/DPIA_WELLBEING_DRAFT.md].
- The law as read: where a data protection officer is designated, their advice is sought on an impact assessment
  [row: uk-gdpr-article-35].

## Questions for the professional

1. Which of the parties above is a processor of the Owner's, and what terms with each must be in place before the
   first outside user.
2. Whether keeping other people's data in a United States region is a restricted transfer, and what it needs
   (FU-1817's question) [file: docs/FOLLOWUPS.json].
3. Whether the recitation audio publisher receiving a device's address on play makes it a recipient the privacy
   notice names, and how.
4. Whether the maker of a person's browser, which may receive their voice on a press, is a party the privacy notice
   names, and in what words, the platform having chosen neither the browser nor its maker.
5. Whether a data protection officer must be designated, given a sole trader processing religious belief and,
   when released, health data [file: docs/REGULATORY_APPLICABILITY.json].
6. Any terms with the hosting provider, their content and their date: not stated in the records — for the
   professional to answer.

## Source reads still needed

The UK GDPR's articles on processors, transfers and the data protection officer are not rows of
docs/SOURCES.json [file: docs/SOURCES.json]; Articles 9 and 35 are [row: uk-gdpr-article-9] [row: uk-gdpr-article-35]. The data protection
fee row's primary source was read whole on 2026-12-26 [row: dp-charges-regulations-2018]; the 2018 Act's provisions it
cites and the regulator's guidance on the fee are not read.
