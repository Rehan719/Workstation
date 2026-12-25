# DRAFT - not advice, not a professional's view

## The outside-review pack for teachers (pack-teachers)

Prepared by IVVA's Outside Review Preparer; rendered by scripts/dossier.py; do not edit by hand. The platform sends nothing: only the Owner sends a pack, outside the platform, once, after Phase 18 is built, and only the Owner records its state. No AI has answered any question here.

- When: later: when the Owner engages them
- State: prepared
- Scope: 2 question(s): 0 regulatory row(s) and 2 hold(s) their answers unblock
- Measure (counts, never costs): 2 question(s), 0 row(s) and 2 hold(s) unblocked
- Fee: to be quoted
- Independence asked: a professional who had no part in building the platform answers in writing to the Owner; no AI answers any question
- Requested work: a written answer to each question, on what is established here; nothing more
- Retest: after the answer, IVVA prepares again at the exact commit, and the Owner records each question's outcome; the row or the hold moves only by the Owner's existing paths

## The questions, narrowest first by what they unblock

### 1. Q-H21-teachers (hold condition; register: docs/HOLDS_REGISTER.json#H21)

What it is (the register's words):

> recitation scores

The part of the release condition (the register's words):

> teachers' calibration set

Asked: Given what is established here, what must teachers see to give the part of H21's release condition quoted with this question (a named reviewer's review), and what remains to be done for it?

Not asked: what is established here: the hold's evidence by class and its state.

Unblocks: rows none; holds H21.

When: later: when the Owner engages them.

Established in-house (classes are labels, never scores; below E4 is not independently verified):

| Class | Pointer | What it says |
|---|---|---|
| E0 | docs/HOLDS_REGISTER.json#H21 | the holds register says it is built and held from the public |
| E1 | agentic_core/religious_domain/recitation_scoring/__init__.py | the hold's check is read in its site (inspection at the commit) |
| E1 | docs/HOLD_READINESS.json#H21 | the hold is built and held from the public; its phase: held |

### 2. Q-H24-teachers (hold condition; register: docs/HOLDS_REGISTER.json#H24)

What it is (the register's words):

> child accounts (under 13)

The part of the release condition (the register's words):

> vetted teachers

Asked: Given what is established here, what must teachers see to give the part of H24's release condition quoted with this question (a named reviewer's review), and what remains to be done for it?

Not asked: what is established here: the hold's evidence by class and its state.

Unblocks: rows none; holds H24.

When: later: when the Owner engages them.

Established in-house (classes are labels, never scores; below E4 is not independently verified):

| Class | Pointer | What it says |
|---|---|---|
| E0 | docs/HOLDS_REGISTER.json#H24 | the holds register says it is built and held from the public |
| E1 | agentic_core/auth/review_accounts.py | the hold's check is read in its site (inspection at the commit) |
| E1 | docs/HOLD_READINESS.json#H24 | the hold is built and held from the public; its phase: held |

## Deficiencies

- Q-H21-teachers: the part of the release condition quoted with the question
- Q-H24-teachers: the part of the release condition quoted with the question

## What it cites (each bound by its sha256 at an exact commit by `python scripts/dossier.py pack pack-teachers --commit SHA`)

- agentic_core/auth/review_accounts.py
- agentic_core/religious_domain/recitation_scoring/__init__.py
- docs/HOLDS_REGISTER.json
- docs/HOLD_READINESS.json
