# DRAFT - not advice, not a professional's view

## The outside-review pack for a medical device regulatory professional (pack-medical-device)

Prepared by IVVA's Outside Review Preparer; rendered by scripts/dossier.py; do not edit by hand. The platform sends nothing: only the Owner sends a pack, outside the platform, once, after Phase 18 is built, and only the Owner records its state. No AI has answered any question here.

- When: later: only when a Care tool with a possible medical purpose is to go public
- State: prepared
- Scope: 1 question(s): 1 regulatory row(s) and 1 hold(s) their answers unblock
- Measure (counts, never costs): 1 question(s), 1 row(s) and 1 hold(s) unblocked
- Fee: to be quoted
- Independence asked: a professional who had no part in building the platform answers in writing to the Owner; no AI answers any question
- Requested work: a written answer to each question, on what is established here; nothing more
- Retest: after the answer, IVVA prepares again at the exact commit, and the Owner records each question's outcome; the row or the hold moves only by the Owner's existing paths

## The questions, narrowest first by what they unblock

### 1. Q-uk-care-intended-purpose (regulatory row; register: docs/REGULATORY_APPLICABILITY.json#uk-care-intended-purpose)

The activity (the register's words):

> Care's tools and any clinical score

The obligation class (the register's words):

> medical devices: whether software has a medical purpose (software as a medical device)

Asked: Given what is established here, does the obligation quoted with this question apply to the activity quoted with it (UK); and if it does, what must be in place before the 1 held feature(s) it touches open to the public?

Not asked: what is established here: the activity, the features it touches and the sources read.

Unblocks: rows uk-care-intended-purpose; holds H07.

When: later: only when a Care tool with a possible medical purpose is to go public.

Established in-house (classes are labels, never scores; below E4 is not independently verified):

| Class | Pointer | What it says |
|---|---|---|
| E0 | docs/REGULATORY_APPLICABILITY.json#uk-care-intended-purpose | the register states the activity, the jurisdiction and the obligation class to be asked about, and its status: unresolved |
| E0 | docs/SOURCES.json#mhra-software-ai-as-medical-device | a primary source read in-house on 2026-12-26 |
| E0 | docs/SOURCES.json#mhra-samd-intended-purpose | a primary source read in-house on 2026-12-26 |
| E0 | docs/SOURCES.json#uksi-2002-618-medical-devices-reg2 | a primary source read in-house on 2026-12-26 |
| E1 | docs/TOUCH_CENSUS.json#uk-care-intended-purpose | it touches 1 hold(s), by the holds' census facts (care) (scripts/touch_census.py, checked) |
| E1 | docs/HOLD_READINESS.json | the touched holds' highest evidence held: 1 at E1 |

## Deficiencies

- Q-uk-care-intended-purpose: a professional's answer

## What it cites (each bound by its sha256 at an exact commit by `python scripts/dossier.py pack pack-medical-device --commit SHA`)

- docs/HOLD_READINESS.json
- docs/REGULATORY_APPLICABILITY.json
- docs/SOURCES.json
- docs/TOUCH_CENSUS.json
