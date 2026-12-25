# DRAFT - not advice, not a professional's view

## The outside-review pack for a QA signatory (pack-qa-signatory)

Prepared by IVVA's Outside Review Preparer; rendered by scripts/dossier.py; do not edit by hand. The platform sends nothing: only the Owner sends a pack, outside the platform, once, after Phase 18 is built, and only the Owner records its state. No AI has answered any question here.

- When: later: on the Owner's engagement of a QA signatory (H69 stays restricted)
- State: prepared
- Scope: 1 question(s): 0 regulatory row(s) and 1 hold(s) their answers unblock
- Measure (counts, never costs): 1 question(s), 0 row(s) and 1 hold(s) unblocked
- Fee: to be quoted
- Independence asked: a professional who had no part in building the platform answers in writing to the Owner; no AI answers any question
- Requested work: a written answer to each question, on what is established here; nothing more
- Retest: after the answer, IVVA prepares again at the exact commit, and the Owner records each question's outcome; the row or the hold moves only by the Owner's existing paths

## The questions, narrowest first by what they unblock

### 1. Q-H69-qa-signatory (hold condition; register: docs/HOLDS_REGISTER.json#H69)

What it is (the register's words):

> The GMP panel (HS-7): the QA roster, the GMP records and their signing, on the Science hub, for the administrator and the signatories bound on the roster

The part of the release condition (the register's words):

> the accounts bound on the QA roster read it; it opens for them on the Owner's engagement of a QA signatory

Asked: Given what is established here, what must a QA signatory see to give the part of H69's release condition quoted with this question (a professional's answer), and what remains to be done for it?

Not asked: what is established here: the hold's evidence by class and its state.

Unblocks: rows none; holds H69.

When: later: on the Owner's engagement of a QA signatory (H69 stays restricted).

Established in-house (classes are labels, never scores; below E4 is not independently verified):

| Class | Pointer | What it says |
|---|---|---|
| E0 | docs/HOLDS_REGISTER.json#H69 | the holds register says it is built and held from the public |
| E1 | agentic_core/api/science.py | the hold's check is read in its site (inspection at the commit) |
| E1 | docs/HOLD_READINESS.json#H69 | the hold is built and held from the public; its phase: restricted |

## Deficiencies

- Q-H69-qa-signatory: the part of the release condition quoted with the question

## What it cites (each bound by its sha256 at an exact commit by `python scripts/dossier.py pack pack-qa-signatory --commit SHA`)

- agentic_core/api/science.py
- docs/HOLDS_REGISTER.json
- docs/HOLD_READINESS.json
