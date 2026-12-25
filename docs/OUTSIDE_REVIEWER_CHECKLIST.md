# The day you invite the first outside reviewer: a checklist

For you, the Owner, for one day in early January 2027, after the final audit (row FU-1990, W1670, from your request of
2026-11-27). One page. It names no person, no email address and no domain: you enter those yourself, on the live
site and in your own mail, and none of them is written in the repository, a chat or a log.

**The hold stands until you say go.** No invitation is sent, and no account is made for anyone but you, until you
tell the cloud session to go, in January. No round sends an invitation, and the platform sends no email.

## Before the day: each of these is already true

First, the reviewer's own access (FU-2666, built): the account you make carries an expiry and a scope; past either,
every route answers as for no account, and your revoke ends it at once. Then the dossier: `python scripts/dossier.py
render` writes the questions and packs (docs/assurance/REVIEW_REQUESTS.md; the reviewer's pack,
docs/assurance/outside_review/pack-named-reviewer.md), `check` holds them, and only you send one, outside the platform.

1. Your live retest has passed. The November live-test gaps are fixed first (the silent sign-out, W1253; the
   sidebar's Sign in, W1237; the Care page's 503, W1251; a model serving real answers, W1242, W1242c and W1258 with
   your own steps for the external model; a refresh token retired on use, W1503), then you walk the site again. The
   cloud session tells you when it passes.
2. The invite page (W1671) and the reviewer role (W1672) are live on the release machine: both rounds have landed,
   and the release that carries them is deployed (docs/DEPLOYMENT.md, step 8).
3. The final audit has run (P5.22), so its result can go in the reply.
4. You have read the first-sign-in notice, a draft in docs/business/INVITED_TESTER_NOTICE_DRAFT.md. Nothing shows it
   to anyone. It is published only on your word, and then a later round puts it on the first sign-in; the terms a
   solicitor has reviewed replace it once they exist.
5. The solicitor. You accepted on 2026-11-20 that no one but you is invited until the solicitor's engagement has
   answered (FU-1817); where another person's data may be kept is one of its questions (P4.5). If the review is
   still in progress on the day, the invitation waits for it, unless you say, when you say go, that this one goes
   ahead of it; the record then carries your word.
6. The invited stage. P4.2 puts accounts for people you name behind two pre-flights that rounds build: a person's
   erasure through every store, drilled on made-up accounts (FU-1863), and the return measurement (FU-1878).
   Whether one outside reviewer is that stage is yours to say when you say go; if it is, the invitation waits for
   both rows to close.

## On the day

1. Open the reply saved in your mail and settle its four [CONFIRM] lines, each to what is true that day:
   - the UK (.co.uk) site is live: it opens over HTTPS on its own name (docs/DEPLOYMENT.md, step 12);
   - the final audit's result, as P5.22's record in the plan gives it;
   - the November live-test gaps fixed and retested: your retest, above;
   - the solicitor's review, done or in progress (FU-1817).
   A line that is not true that day is rewritten to say what is, or the reply waits.
2. Send the reply from your own email. It offers no account: that waits for their yes.
3. When they reply yes:
   - sign in to the live site as administrator;
   - open the invite page (W1671);
   - create their account: their name, their email address and the reviewer role, never administrator;
   - copy the single-use link the page shows: it works once and is valid for 72 hours;
   - send it from your own email, in a message you write; never paste it into a chat, a file or the repository;
   - they open it and set their own password, which you never see.
4. If the link runs out unused, make a new one on the same page.
5. Tell the cloud session the date the account was made, never their name or email address.

## Later: taking the access away

Revoking the reviewer is one step, on the page W1672 builds; their records stay, marked as a reviewer's. To delete
the account itself, the administrator's command removes it on the machine, over SSH (docs/DEPLOYMENT.md, step 12).
It removes the account only: their records in the platform's other stores stay, so the name is given to no one else.

## What stays as it is

Self-serve sign-up stays off. Even switched on, it is refused while the release gate refuses the core (G123), as is
an account you make or invite for anyone but you that is not a reviewer's; the reviewer's is a review account, which
that gate does not ask. The reviewer reaches no administrator page, no other person's records, no Owner
record, no entity deletion, no real money or payment, no switch and no outside key. Nothing in this checklist turns
a switch on.
