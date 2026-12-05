# DRAFT - FOR THE OWNER'S AND THE SOLICITOR'S REVIEW; NOT A COMPLETED ASSESSMENT

## Data protection impact assessment, organisational annex: monitoring and recording at work (P9.2, clause 1)

Drafted 2026-12-04 by round W2201 (inside merged round R01), for the Owner and the solicitor of the Owner's engagement
(FU-1817) to review, as a sibling of docs/compliance/DPIA_WELLBEING_DRAFT.md and under the same heading. It covers
what Phase 9 (an organisation's people, AI resources and communications, chartered 2026-12-04 in
docs/FABLE_DELIVERY_PROMPT.md) would keep about people at work: messages and their metadata, acknowledgements,
meeting records, recordings and transcripts, an AI reading channel messages and knowledge records, training
completion, seat terms, and channels between two entities. It is research written for a review, not legal advice,
and it decides nothing: every legal basis, condition, retention period and outcome below is a question. It follows
the seven steps of the ICO's guidance, in the ICO's order, as the wellbeing draft does [row: ico-dpia-how].

Nothing it describes is built yet, apart from what round W2200 built in the same merged round (each named where it
is used). Every control below is a brief that a later round builds, named once, with the guard that round is to
write; until that round lands, the control is a plan, not a fact. Every retention period is "not decided: the
Owner's, after the solicitor" (agentic_core/retention.py, NOT_DECIDED).

How it was read: the P9 block of docs/FABLE_DELIVERY_PROMPT.md (P9.1 to P9.15, read 2026-12-04), the wellbeing draft,
and the code named beside each fact. The ICO's guidance on monitoring workers and its guidance on employment records
were NOT READ here, and no statement below rests on them; whether and how they apply is the solicitor's (the
questions added to docs/business/FORMATION_WORKPACK.md by this round, 12 to 17).

## Step 1: the need for a DPIA

- What the law says, as the wellbeing draft read it: UK GDPR Article 35(1) requires an assessment before processing
  that is likely to result in a high risk to the rights and freedoms of natural persons, taking into account the
  nature, scope, context and purposes of the processing [row: uk-gdpr-article-35].
- Why this annex is drafted before anything is kept: Phase 9 would keep records of people at work (what they wrote,
  when they acknowledged a notice, what was said in a meeting, which training they finished, the terms on which they
  hold a seat), and the power between an organisation and the people working for it is not equal. The charter
  (P9.1, clause 3) records the Owner's view that at work an opt-in is not freely given. Whether the processing is
  likely to be high risk, and so whether a full assessment is required, is a question for the solicitor (question
  12), not decided here.

## Step 2: the processing

As Phase 9's charter plans it. None of these stores or routes exists yet (review 2 of round R01): each line
below says what a P9 round is to keep and how, not what is kept today, except the vitals socket, which is built.

- Who: an entity's owner (an account) and the people who hold its seats (accounts in appointed seats, P9.3); a
  person's record is kept only with sign-in on (the P9 standing rule, docs/FABLE_DELIVERY_PROMPT.md); no child
  account reaches any P9 route (outside CHILD_MODE_PREFIXES, agentic_core/auth/core.py).
- Messages and their metadata (P9.4): a message's body, its author's account id (stamped by the server), its
  channel, its order in the channel, every edited version, a removal tombstone; the recipient's own delivered and
  read markers, never shown to the sender. No typing indicator, presence or last-seen is kept.
- Acknowledgements (P9.4, clause 4; P9.5): a message or notice that asks for one shows the sender who pressed
  "acknowledge", a deliberate act; nothing else about reading is shown.
- Meeting records (P9.7): agenda, invitees, typed notes by a named note-taker, an AI draft of minutes from those
  notes only, the adopted minutes, decisions filed as Board or change-control records, action items as assignments,
  and a person's own "joined".
- Recordings and transcripts (P9.8): held. Capture answers "held: no recording policy is approved" for every account
  until the Owner releases its hold; the store is filled only by a machine command with synthetic signals.
- An AI reading channel messages and knowledge records (P9.6, P9.9): the messages of one channel it is asked about,
  or the entity's knowledge records, handed to the model gateway (agentic_core/ai/gateway.py) as material; its
  reply is posted labelled as AI-generated.
- Training completion (P9.10): a pathway's completion is a fact the person holds and shares with the entity's owner
  only by their own act.
- Seat terms (P9.3): an engagement kind from a closed list, a start date, a review-by date, an end date, and the
  entity owner's dated attestation that the person agreed to hold the seat ("attested by the entity's owner, not
  verified").
- Channels between two entities (P9.4, clause 6): only with both entity owners' recorded agreement, and held.
- Today's one WebSocket: the vitals socket (agentic_core/app_mvp.py). Since round W2200 it sends each listener, with
  sign-in on, its own account's project counts and no count of other people's sockets. The signed-in self-report
  route (/api/v1/biometrics/status) still answers how many sockets are open; that is an open row found by review 1
  of round R01. Other streams (the agent hub's events, answers streamed as they are written) are not P9's and are
  not described here.

## Step 3: consultation

- Not done. The people whose records these would be (seat holders) have not been asked, and there is no one to ask
  yet: nothing is released, and no real organisation uses Phase 9. Whether the Owner should consult the people who
  will hold seats, or their representatives, before anything is kept is a question for the solicitor (question 12).
- The solicitor of the Owner's engagement (FU-1817) is to review this draft after build complete, as the Owner ruled
  on 28 Nov (the legal review follows build complete).

## Step 4: necessity and proportionality

- The charter's own limits, as written in P9.1 to P9.15: nothing about a person is scored or ranked; no read
  receipt, presence or last-seen exists; an administrator is not a reader of messages; recordings are held; training
  progress belongs to the person; a seat holds only the fields P9.3 names.
- Not decided: which legal basis each kind of record would rest on, whether a condition for any special-category
  data could arise (a message may carry health or religious content its writer chose to write), and how long each
  store keeps what it keeps. Each is the Owner's, after the solicitor (questions 13 and 17).

## Step 5: the risks

Each risk names the measure (Step 6) that is to answer it, by the plan item and the guard its round is to write, and
what that measure leaves open. The likelihood and severity are the drafter's judgement, labelled so, for the Owner
and the solicitor to replace.

- R1 Messages and their metadata used to watch a person (who writes how often, how fast they reply, when they are
  online). Measure: P9.4's channels (guard test_w2204_) with P9.1's censuses (_dignity_bindings and
  _no_person_metadata, guard test_w2200_, built). Leaves open: an entity owner can still read every message in a
  channel they are a member of, and could count by hand; the census refuses names and keys, not a person counting.
  Drafter's judgement: likelihood possible, severity significant.
- R2 Acknowledgements read as attendance or obedience. Measure: P9.4 clause 4 and P9.5 (guards test_w2204_ and
  test_w2205_): an acknowledgement is a deliberate act, shown only where a message asks for one; no automatic read
  marker reaches the sender. Leaves open: an owner who asks for acknowledgement on every message builds a register
  of who pressed it. Drafter's judgement: likelihood possible, severity moderate.
- R3 Meeting records quoting a person, kept after the person leaves or asks to be erased. Measure: P9.7 (guards
  test_w2207_ and test_w2208_) and P9.8 clause 6: erasure reaches a person's turns and every derived item; an adopted
  minute keeps "a participant" in their place. Leaves open: whether an adopted minute may be kept at all once a
  person has asked for erasure (question 15). Drafter's judgement: likelihood probable over time, severity moderate.
- R4 Recordings and transcripts made without every participant's free agreement. Measure: P9.8 (guards test_w2213_
  and test_w2214_): capture held for every account until the Owner releases it; when released, transcription only
  with every participant's opt-in for that meeting, on the platform's own machine. Leaves open: whether consent at
  work can be the basis for recording at all, and what the alternatives are (question 13). Drafter's judgement:
  likelihood remote while held, severity significant.
- R5 An AI reading messages or knowledge records and acting on, or exposing, what it read. Measure: P9.6 and P9.9
  (guards test_w2206_ and test_w2209_): the AI reads only the channel it is asked about, holds no tool that changes a
  record, and is never a member; revocation removes a withdrawn record from search and every cached answer; the
  gateway's rules apply (an outside model only where the Owner's switch and the data class allow, which no tracked
  file sets). Leaves open: what an outside provider keeps if the Owner ever turns external use on; whether people
  must be told before an AI reads their messages (question 12). Drafter's judgement: likelihood possible, severity
  significant.
- R6 Training completion used to judge or rank a person. Measure: P9.10 (guard test_w2210_): completion is the
  person's, shared with the owner only by their own act; no certificate, score or ranking. Leaves open: whether an
  employer may require a record of training it must show it gave (question 14). Drafter's judgement: likelihood
  possible, severity moderate.
- R7 Seat terms growing into a personnel file. Measure: P9.3 (guards test_w2202_ and test_w2203_): any field beyond
  the closed list is refused by name; an ended seat ends every read. Leaves open: the owner's attestation is not
  verified, and a dispute over what was agreed has only that attestation. Drafter's judgement: likelihood possible,
  severity moderate.
- R8 Channels between two entities making two controllers of one conversation. Measure: P9.4 clause 6 and P9.14
  (guard test_w2216_): built only with both owners' recorded agreement and held; a new entity inherits no data.
  Leaves open: who answers a person's request about a message kept in a shared channel (question 16). Drafter's
  judgement: likelihood remote while held, severity moderate.
- R9 The AI CEO, or any summary, observing a person rather than the work. Measure: P9.13 (guard test_w2215_): counts
  only, no message body or per-person metadata read, never an act on a person. Leaves open: a count over a team of
  two is a count about a person; P9.1 clause 3's minimum group size is to be applied by each round that shows a
  count. Drafter's judgement: likelihood possible, severity moderate.
- R10 A surface showing what is not there, or another person's presence (the vitals socket's count of open sockets,
  the header's permanent unread dot). Measure: built by round W2200, guard test_w2200_; the rest of the platform's
  readings that count every person's records stay an open row (found in review 2 of round F03). Leaves open: those
  readings until their round lands. Drafter's judgement: likelihood probable before W2200, severity minor.

## Step 6: the measures

Each P9 brief, named once, with the guard its round is to write (none of these guards is in the tree yet; a later
round's completion line in docs/FABLE_DELIVERY_PROMPT.md cites it when it lands) and the risks above it answers.

- W2202 (P9.3, seat terms; guard test_w2202_): the closed list of seat fields, the attestation said as attested and
  not verified. Answers R7.
- W2203 (P9.3, membership and the organisation view; guard test_w2203_): members read at each request; an ended
  seat ends every read and stream. Answers R1, R7.
- W2204 (P9.4, channels and messages; guard test_w2204_): members only, an administrator answered as for no
  channel, the recipient's markers the recipient's own, no presence, no body in any log. Answers R1, R2, R8.
- W2205 (P9.5, the notification centre; guard test_w2205_): in-app only, every kind off until the person turns it
  on, a fact and a link with no message body. Answers R2.
- W2206 (P9.6, an AI in a channel; guard test_w2206_): reads only the channel it is asked about, labelled, changes
  nothing. Answers R5.
- W2207 (P9.7, meetings; guard test_w2207_): typed notes, an AI draft that stays a draft until a named member adopts
  it. Answers R3.
- W2208 (P9.7, decisions and assignments; guard test_w2208_): no decision except through the Board or change
  control; acceptance a person's recorded check. Answers R3.
- W2209 (P9.9, the entity's knowledge; guard test_w2209_): search inside membership, revocation reaching every
  derived item. Answers R5.
- W2210 (P9.10, communities, mentoring, challenges and pathways; guard test_w2210_): nobody graded; progress the
  person's. Answers R6.
- W2211 (P9.11, the virtual headquarters; guard test_w2211_): navigation only; keeps no record of who visits a room.
  Answers none of the risks above; listed so no P9 brief is left out.
- W2212 (P9.12, the 3D viewer; guard test_w2212_): models and SOP text only; keeps no record of a person. Answers
  none of the risks above; listed so no P9 brief is left out.
- W2213 (P9.8, the live core and live meetings; guard test_w2213_): no media relay hosted; connectivity kept as
  counts, no person named. Answers R4.
- W2214 (P9.8, the recording and transcript store; guard test_w2214_): held; per-participant consent records; each
  item's expiry "not decided: the Owner's". Answers R3, R4.
- W2215 (P9.13, the AI CEO; guard test_w2215_): counts only, proposals only. Answers R9.
- W2216 (P9.14, a new entity's inheritance, and channels between entities if the Owner's answer allows; guard
  test_w2216_): no data inherited; a shared channel only with both owners' agreement, held. Answers R8.
- W2217 (P9.15, the journey and the matrix; guard test_w2217_): every matrix row a guard leg or a named refusal.
  Answers every risk, by checking the others.

## Step 7: sign-off and outcomes

- Measures approved by: (left blank for the Owner).
- Residual risks approved by: (left blank for the Owner).
- The solicitor's advice: (left blank; questions 12 to 17 of docs/business/FORMATION_WORKPACK.md, for the engagement
  (FU-1817), after build complete).
- Retention periods: not decided: the Owner's, after the solicitor.
- This annex to be read again when: a P9 round lands and its guard replaces a planned measure above with a built
  one; the Owner releases any hold; the ICO publishes the DPIA guidance its page says is under review [row: ico-dpia-how].
