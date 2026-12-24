"""PHASE 16, BUSINESS MIGRATION AND PORTABILITY: the one new package (merged round G08: BM-01 W3129, BM-02 W3103,
BM-03 W3104 with the administrator's grant path; P16.1-P16.4 and P16.33).

  mandate.py     the migration mandate: versioned, append-only, made by the customer's signed-in representative
                 (P16.1); the synthetic-only rule and the gate a real source waits behind (P16.2, P16.26, C28)
  synthetic.py   the fixture maker's marker: a source is synthetic only when this install's key signed its marker
  tickets.py     the one-time upload ticket a body above the default cap needs (P16.1 clause 6)
  execute.py     execution under authority: the job kind migration.step, the dependency graph, A0-A2, the approval
                 and the approver's standing re-read at execution, upserts keyed by the crosswalk (P16.3)
  authority.py   the authority register: per object type the system of record and its fence (a stale fence refused),
                 per business function the eight transplantation states, a person's HIGH cutover with A08's verified
                 snapshot before it, and reversion that keeps every record made after cutover (merged round G24, P16.10)
  fidelity.py    the fidelity ledger: exactly one disposition per record, by identity, as keyed digests under the
                 per-mandate secret key (removed with the whole mandate); the ONE lineage record type (G24, P16.11)
  equivalence.py the capability equivalence matrix: a person's disposition per business function, REPLACE only with a
                 verified capability of the ONE capability register and run evidence; in function order (G24, P16.12)
  sources/sql.py the SQLite source: read only, untrusted, no stored code, bounded; polling cursors that pause on a
                 regression (G24, P16.17 in part)
  bundle.py      the bundle (A08's snapshot format: the ONE bundle format), an entity's or a person's, signed by this
                 installation, never a secret, streamed and resumable; exit with an appended state (G37, P16.21, P16.22)
  restore.py     an untrusted bundle read with bounds; this installation's own signed bundle restored into a fresh
                 root by a person with authority, the erasure journal replayed, the round trip checked (G37, P16.22)
  blueprint.py   the blueprint of an established business's migration: its digest binds its approvals and a change
                 voids them; modes and targets; discovery that reads the mandate's own sources only (G38, P16.13)
  assimilate.py  assimilation through the organisation: validated records written into the restricted customer
                 entity through each store's own writer, by a person under the mandate, after the authority register;
                 no credential, pay or performance field; the three views (G38, P16.14)

Rules every module here keeps (the phase block in docs/FABLE_DELIVERY_PROMPT.md, P16 (a)-(m)):
  * AI proposes, a person approves; no module here decides, approves or widens anything for a person;
  * synthetic data only until the Owner's dated word (P16.26) and every condition before it (C28: a signed
    controller-processor contract, UK GDPR Art 28, among them); no real customer record is imported by any round;
  * no module here imports the AI gateway or the orchestrator, and nothing here sets a switch (the guards read every
    module under this folder);
  * nothing is deleted: a version, an event, a step and a ticket are appended or marked, never removed;
  * THE KEY HOLDER'S LIMIT (merged round G89, FU-2746; accepted): a keyed digest or seal (fidelity.keyed, under the
    mandate's key on the server) of a short customer id can be matched by whoever holds the server's key, who already
    holds the records; the digests are never called anonymous. The one pay and performance refusal list is
    field_words.py (G89, FU-2847), read by products.py and org/imported_people.py.
"""

SENTENCE = ("A digital representation of your business for planning and operation; not a company, a transfer of "
            "title, a novation or a change of directors; synthetic data only until the platform's operator says "
            "otherwise.")
OPERATOR_SENTENCE = "the application's access rules do not stop the platform's operator reading the server's files"
