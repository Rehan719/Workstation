# The method, offered to a person's own project (designed only)

W1798 (merged round G14; P5.14 clause 7). **DESIGNED ONLY.** Nothing in this file is built, and no route serves it.
test_g14_records holds these sections. It also holds that no route serves this design, and that nothing in the
product records how a person works (clause 8).

## 1. What would be offered
These are the platform's own working disciplines, offered to a person for a project of their own:
- **What was found and not done.** When the person notices a problem and does not fix it then, it becomes a line on
  the project's own list. The line says what was found, where, when, and why it was left. This is the follow-up
  register's discipline (docs/FOLLOWUPS.json), applied to one person's project.
- **The bar a stage must meet.** Before a stage is called done, the person writes down what "done" means for that
  stage. The stage then reads done only when each part of that bar is met and shown. This is the delivery method's
  discipline (docs/DELIVERY_METHOD.json), applied to one stage of one project.
- **The decision, put once.** A decision the project needs from its owner is put in the one shape
  (components/AskPerson.tsx). The question says what differs between the options, what undoing each costs, and
  whether it is a confirmation or a decision.

## 2. What it would keep about a person
It would keep only what the person writes into their own project:
- their list of what was found and not done;
- the bar they set for each stage;
- the decisions they recorded.

Each item would be kept on the project's own record, with its time. Nothing would be inferred from how the person
writes, how quickly they answer, or what they choose. **This waits for sign-in.** Until a person is signed in, the
platform cannot know whose project a record is, so nothing here may be kept.

## 3. What it would never keep
It would never keep a measure of how a person works: no timings, no counts of their messages or edits, no record of
which recommendations they took, and no signal drawn from their behaviour (clause 8). The section 27 totals of the
assessment stay in the assessment (the Owner's ruling of 2026-10-12). No part of the product computes them.

## 4. Before anything is built
These must be in place first:
- sign-in switched on by the Owner (P4.1);
- a retention period for the three kinds of record in section 2 (docs/RETENTION_REGISTER.json);
- the Owner's decision to build it, recorded as a decision, not taken from this design.
