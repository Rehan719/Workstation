# DRAFT, not published: awaiting the Owner's approval; replaced by the solicitor-reviewed terms

**The first-sign-in notice for invited testers.** **DRAFT until the Owner ratifies it.** Written by W1670 (row FU-1990)
for the Owner's approval, from the Owner's request of 2026-11-27. It is the short notice an invited tester reads at
their first sign-in. Nothing shows it yet: no page, route or script of the platform reads this file, and it is shown
to no one until the Owner approves it, when a later round puts it on the first sign-in. The terms a solicitor has
reviewed (row FU-1817) replace it once they exist. The one line marked [CONFIRM] is settled by the Owner before
approving it. It names no person, no email address and no domain, and it says nothing about prices or charges.

## The notice, as an invited tester reads it

> **Before you start**
>
> This is an early version of the platform. Parts of it are unfinished, and things will change, break or be taken
> away while you use it. You have been invited to try it and to say what works and what does not.
>
> **AI answers can be wrong.** Much of what the platform writes is made by AI. It can be wrong, out of date or
> incomplete, even when it sounds sure. Check anything that matters before you rely on it. Nothing it writes is
> legal, medical, financial or other professional advice, and it does not replace a qualified person.
>
> **What is kept about you, and where**
>
> - Your account: your name and the email address you were invited at, your role, when the account was made, and a
>   scrambled form of your password that cannot be turned back into it. Your password itself is not kept.
> - What you enter: your questions and requests, what the platform writes back, and anything you make while signed
>   in.
> - Your feedback: what you send as feedback while signed in.
> - Where: on the platform's own server, a machine rented from Google Cloud in its us-central1 region, in the United
>   States, and in that server's daily backups, each kept for 14 days. Your browser also keeps your sign-in, and some
>   of your recent work, on your own device.
> - Who can read it: the platform's administrator can read everything kept on it, your entries and feedback
>   included. Other testers cannot see your records.
> - Outside AI: if the platform's outside AI model is switched on, the text of some of your requests is sent to that
>   model's provider so that it can write the answer. Requests about religion, care or children's education are
>   never sent. [CONFIRM: whether the outside model is on when this notice is published, and its provider's name;
>   while it is on, the sentence before this one is true only once the gap named under "What each line rests on"
>   is closed, and until then it is struck.]
>
> **Deleting your account**
>
> Email the person who invited you and ask for your account to be deleted. The platform's administrator removes it
> with a command on the server, and you can no longer sign in. That command removes your account only: what you
> entered and your feedback stay kept, under your account's name, unless you ask for them to be removed as well. Say
> so in the same email, and you will be told what was removed and what was kept. A copy can stay in the daily
> backups for up to 14 days after anything is removed.
>
> You can stop at any time. Questions go to the person who invited you, by email.

## What each line rests on

- Every statement below carries a label: [observed: file] is read in the file named; [owner-defined, 2026-11-27] is what the Owner asked for that day; [deferred: round] waits on a round not yet built, and is checked against it when that round lands. [observed]
- What the notice covers, an early version, AI answers that can be wrong and are not professional advice, what is kept and where, and how to ask for deletion, is the Owner's request, in plain words and with nothing about prices or charges. [owner-defined, 2026-11-27: the Owner's request of about 20:05, item 5]
- It is held unpublished until the Owner approves it, and the terms a solicitor has reviewed replace it once they exist (row FU-1817). [owner-defined, 2026-11-27]
- An account's own record holds its name, its role, when it was made, its API keys and a one-way hash of its password, never the password itself. [observed: `agentic_core/auth/core.py`]
- An administrator can read every record the platform keeps: with sign-in on, user_can_access lets an administrator see everything, and a record with no owner is the administrator's alone. [observed: `agentic_core/auth/core.py`]
- The email address is the one the Owner enters on the invite page, with the name and the role; that page is not built yet. [deferred: W1671 builds the invite page]
- Feedback, and a tester's records kept apart from other people's and marked as a reviewer's, come with the reviewer role, which is not built yet; until it lands, the line that other testers cannot see a tester's records is not yet true of a tester. [deferred: W1672 builds the reviewer role]
- The release machine is one Compute Engine machine in us-central1, its records on a data disk whose snapshots are taken daily, kept 14 days and stored in us-central1. [observed: `docs/DEPLOYMENT.md`, steps 5 and 7]
- The browser keeps the sign-in token, and a per-browser history and preferences, in its own local storage. [observed: `apps/workstation-superapp/src/lib/auth.ts`]
- The outside model is the Owner's switch; religion and care stay on the platform's own floor even with it on, and education leaves only when the person confirms the learners are adults and no child's data is entered. W1682 read the saved profile and the fabric's, the native-AI console's and the AI CEO's calls by the one rule (rows FU-1941 and FU-1947, which it closed), and W1697 read the two callers that had read only part of it, the Genesis journey outside its kept domains and the ticked Education forms, by the whole of it (row FU-1996, which it closed), so a care matter or a child the rule's screens find named in free text sent to them stays on the platform with the switch on. The screens can flag, never clear, and the line marked for the Owner to confirm is still the Owner's to settle. [owner-defined, 2026-11-27: ruling 4]
- The administrator's command removes the account and its API keys only; the person's records in the platform's other stores are not touched, and a removed name is given to no other person. [observed: `agentic_core/auth/remove_account.py`]
- No command yet removes a person's entries from every store their data reaches: only per-item deletes exist, and a person's erasure through every store is row FU-1863, not built yet. Until it is built, a request to remove the entries as well is carried out by hand, and the tester is told what was removed and what was kept. [observed: `docs/FOLLOWUPS.json`, row FU-1863]
- Retention and erasure go to the solicitor in writing, so what a removal does to a tester's entries may change with the terms. [owner-defined, 2026-11-22: the solicitor is asked in writing about retention and erasure]
- The Owner's steps for the day, the invitation included, are in `docs/OUTSIDE_REVIEWER_CHECKLIST.md`. [observed: `docs/OUTSIDE_REVIEWER_CHECKLIST.md`]
- Nothing reads this file: no page, route or script of the platform names it, and test_w1670 holds that. [observed: `integration_tests/test_mvp_spine.py`]
