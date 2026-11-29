# DRAFT, not published: the Quran platform's religious-data opt-in, awaiting the Owner and the solicitor

**DRAFT until the Owner ratifies it.**

**The words a signed-in learner opts in to before the Quran platform keeps anything about their practice.** Written by
W1729 (merged round M14, row FU-1930) for the Owner and the solicitor, on the Owner's ruling of 2026-11-22 (consent and
privacy first). It is held: it is not a Privacy Policy or Terms of Use, it claims no legal sufficiency, and no person
can opt in to it until the Owner approves it by a dated record written on the machine
(`python -m agentic_core.owner_records qep-optin-wording release`), after the solicitor's advice. The one exception is
the Owner's own review accounts (hold H08 in docs/HOLDS_REGISTER.json, the Owner's ruling of 2026-11-28): they may opt
in to this draft, marked as such, so the Owner can see the feature. The platform reads the words between the two
markers below and shows them as they are; a change to one letter changes the fingerprint, so an earlier opt-in no
longer stands and the person is asked again. It names no person, address or domain.

<!-- the wording begins -->
Before the Quran platform keeps anything about your practice

What is kept. With your agreement, the platform keeps your memorisation record under your account: the verses you
mark as trouble spots and their review dates, each review you record, the portions you set for new lesson, recent
revision and old revision, the points a recorded review earns, and the facts of your practice (a verse opened, a verse
revealed, a verse returned to, a trouble spot reviewed). It keeps no recording of your voice, no score or grade of
your recitation, and no figure from a written-recall check.

Why it asks first. What you memorise and practise is religious data. It is kept only if you agree, and only to show
you your own plan, your own reviews and your own progress.

Who can see it. You, while signed in. It is not shown to other learners, it is not used to rank anyone, and it is not
sent to any other company. The platform's administrator can reach the server it is kept on.

Listening to a reference recitation. When you press play, your browser fetches the recitation from the Quran
Foundation's audio service, which sees the network address of your device. Nothing is loaded before you press play,
and the platform sends the Quran Foundation nothing else about you.

Withdrawing and deleting. You can withdraw at any time: from then on nothing more is kept, and what was kept stays
yours to download or delete. Deleting removes your memorisation record from the platform at once; copies in the
server's daily backups end within 14 days. A dated note that you agreed or withdrew, holding only your account's key,
the dates and the fingerprint of these words, is kept as the record of your choice.

Without agreeing you can still read the Qur'an's text and its translation, practise a hidden verse, look at similar
verses and check a written recollection: none of these keeps anything about you.
<!-- the wording ends -->

## For the Owner and the solicitor

- Whether the dated note of an opt-in and a withdrawal is kept after a person deletes their record (it holds only the
  account's key, the dates and the wording's fingerprint) is put to the solicitor (W1729's question 4); until then it
  is kept. [deferred]
- The 14 days is the daily snapshot the deployment guide sets (docs/DEPLOYMENT.md step 5), inside the publisher's 90. [observed]
- The sentence on listening follows the measured facts in docs/PRIVACY_FACTS.json (W1746): the audio is fetched by the
  browser from the publisher's address when the person presses play; it is not proxied through the platform. [observed]
