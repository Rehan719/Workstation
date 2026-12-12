"""PHASE 16, BUSINESS MIGRATION AND PORTABILITY: the one new package (merged round G08: BM-01 W3129, BM-02 W3103,
BM-03 W3104 with the administrator's grant path; P16.1-P16.4 and P16.33).

  mandate.py     the migration mandate: versioned, append-only, made by the customer's signed-in representative
                 (P16.1); the synthetic-only rule and the gate a real source waits behind (P16.2, P16.26, C28)
  synthetic.py   the fixture maker's marker: a source is synthetic only when this install's key signed its marker
  tickets.py     the one-time upload ticket a body above the default cap needs (P16.1 clause 6)
  execute.py     execution under authority: the job kind migration.step, the dependency graph, A0-A2, the approval
                 and the approver's standing re-read at execution, upserts keyed by the crosswalk (P16.3)

Rules every module here keeps (the phase block in docs/FABLE_DELIVERY_PROMPT.md, P16 (a)-(m)):
  * AI proposes, a person approves; no module here decides, approves or widens anything for a person;
  * synthetic data only until the Owner's dated word (P16.26) and every condition before it (C28: a signed
    controller-processor contract, UK GDPR Art 28, among them); no real customer record is imported by any round;
  * no module here imports the AI gateway or the orchestrator, and nothing here sets a switch (the guards read every
    module under this folder);
  * nothing is deleted: a version, an event, a step and a ticket are appended or marked, never removed.
"""

SENTENCE = ("A digital representation of your business for planning and operation; not a company, a transfer of "
            "title, a novation or a change of directors; synthetic data only until the platform's operator says "
            "otherwise.")
OPERATOR_SENTENCE = "the application's access rules do not stop the platform's operator reading the server's files"
