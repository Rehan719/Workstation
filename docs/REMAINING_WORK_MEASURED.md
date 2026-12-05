# Remaining work, measured — 2026-11-22 (HEAD a4b96954)

Every open plan item, read against the code: what closes it, what exists, what is left, a size in rounds and what it
rests on, and what only the Owner can do. One round is one fix with its test (median about 1.3 hours, from git). A
size is an estimate with its basis, not a promise. The register (docs/FOLLOWUPS.json) and the plan
(docs/FABLE_DELIVERY_PROMPT.md) stay the source of truth; this page is a measurement of them, dated, and is
re-measured rather than edited when the work moves. It replaces the measurement of 2026-11-10 (HEAD fc9e9c76), which
put 32 open items at 214–392 rounds; ten of those items have closed since.

## Re-checked 2026-11-28 (W1799): every open item clause by clause, each clause left matched to the round that builds it

CHECKED 2026-11-28 (W1799, a records round inside merged round M01), read-only, at the integration copy of that
day (10132cb9, the branch with every queued round applied through W1703; W1708 landed on it after, at 853426c1,
and the lines W1708 touches are read on that tree), for the Owner's rulings of that day at
about 17:15 ("I want a complete product as per vision, so complete before audit"), 19:10 and 19:15: every open
item's remaining clause work is built before the final audit (P5.22), found low rows are built and not carried, and
the audit's gate stays every Phase 5 build item closed. Each of the 22 open items is re-read against its ACCEPT, its
rulings and its open rows in docs/FOLLOWUPS.json, and each clause, or each piece of an ACCEPT where an item does not
number its clauses, is given one verdict: MET_DRIVEN (a guard drives it), MET_TEXT_ONLY (met, held by a text check
only), PARTIAL, NOT_MET, OWNER_GATED (waits on an act of the Owner's) or OUTSIDE (waits on an outside party or a page).
Every clause not MET_DRIVEN names exactly one match after the arrow: a round (its brief W17xx, W18xx or W19xx, and the
merged round M01-M48 that builds it, from the merge pass of 28 November), an open row (its id), the audit (closes on
P5.22's record), or a wait (what, and since when). A verdict is read from the item, the measurement below and the
briefs, and is not driven here: the coordinator's critic re-checks the five weakest. The earlier measurements below
are kept byte for byte as they were made.

FINDINGS (for the coordinator, the same day):
- Four open rows have no brief and no merged round: FU-2033 (P3.30, the checkout's fixed outside address), FU-2034
  (P5.18, deliverables stored before W1685), FU-2037 (P4.2, the one rule's screens keep some ordinary adult and
  business words) and FU-2039 (P5.9, the 2026 to 2027 self-employment pages). Each is a low row of one file: about
  0.25-0.5 builder-days each, 1-2 in all (basis: one low row of one file under M03's triage rule, batched by file into
  a found-row round). None is registered here: each is already a row.
- Three open rows are closed by a round in flight, not by a brief of the merge: FU-2023, FU-2024 and FU-2025 (W1705).
  FU-2006, which W1708 was to close, is closed now that W1708 has landed. Five more, FU-2035, FU-2040, FU-2041 (W1751)
  and FU-2038, FU-2042 (W1752), are carried by those briefs as rows "the rounds in flight register".
- The vision's features no item charters (the Owner's choice of about 19:15) and the four features reversed at about
  20:45 have no plan item yet: they are briefed outside the merge (W1900-W1928, W1950-W1960) and a later round
  charters them as items. Until then no open item's clause carries them, so this check cannot match them to an item,
  but for P5.21's two lines on the children's accounts and features, matched to the rounds outside the merge.
- No brief's work is found already done on this copy: none of W1710-W1834 has landed on it.
- The week's rows (the 10:55 rule): 211 rows were registered from 2026-11-22 to 2026-11-28 (by their found date) and 91
  rows have been closed by rounds W1189 and later (by closed_by), W1708 included and this round's own row and close
  not; more rows were found than closed, so the Owner is told, with these numbers, in this round's message.
- Size beside the merge's: the merged rounds M01-M48 are 162.5-176 builder-days (middle 169); the four rows above add
  1-2; the review-access and vision rounds (W1900-W1960) are sized in their own overviews, not here.

### P2.40 — the fifteenth truth pass
- P2.22's six clauses for ledger v17's standing tier-1 rows (every row closed): MET_TEXT_ONLY -> the audit (closes on P5.22's record, edition 18's count)
- FU-970's empty state on the rendered Centres page (a scan-held page leg): PARTIAL -> W1771 (M39)

### P2.41 — the invisible shortfalls, tenth pass
- P2.23's ACCEPT for ledger v17's standing tier-2 rows (every row closed but one): MET_TEXT_ONLY -> the audit (closes on P5.22's record)
- the work budget's figure said to be the platform's wherever read: NOT_MET -> W1765 (M25)
- FU-969's and FU-1136's rendered legs: PARTIAL -> W1771 (M39)

### P3.30 — the disclosed gaps get an owner
- clause 1, the Quran platform's vision appendix re-stated: NOT_MET -> W1829 (M44)
- the genome ledger's shared dictionary: NOT_MET -> W1764 (M15)
- a closed stream or cancelled attempt records no outcome, and the runs listing's claim: NOT_MET -> W1762 (M25)
- the composition run's history row written by a read-modify-write: NOT_MET -> W1734 (M06)
- the topology repair that seals a repair it never made: NOT_MET -> W1731 (M06)
- the throttle's admission reads the platform's total: NOT_MET -> W1765 (M25)
- Change Control's digest and the regulators' reach: NOT_MET -> W1763 (M23)
- the document-control ledger's anchor, a failed save after a seal, the CHANGELOG write: NOT_MET -> W1735 (M08)
- the checkout's fixed outside address: NOT_MET -> FU-2033 (open; no brief yet: a finding above)
- v13's scan-only disclosures rendered at the surface: PARTIAL -> W1770 (M39)
- the item's own close: NOT_MET -> the audit (closes on P5.22's record)

### P3.32 — a model's behaviour is mapped before anything is said about its insides
- the fabric page's tier, the floor's note and a refusal drawn as in-house, and a form answer counted as a run: NOT_MET -> W1730 (M06)
- the floor's internal notes reaching person-facing answers: NOT_MET -> W1731 (M06)
- the configured model said as configured and unpromoted; the CEO's caller-supplied reasoning: NOT_MET -> W1766 (M19)
- the fair-use ceiling for an entity's external model work: NOT_MET -> W1784 (M34)
- the Native AI page, the unused vector store dropped, and the item's record: NOT_MET -> W1832 (M46)
- per-journey evaluation sets: OWNER_GATED -> wait: dropped for now by the Owner's decision 11 (2026-11-27), revisited when a local model is chosen

### P4.1 — sign-in on (the Owner's switch), after the authentication-readiness round
- the switch itself, at the deploy: OWNER_GATED -> wait: the Owner's switch on the release machine (ruled 2026-11-19)
- a users store that cannot be read, sign-in timing, sign-up counting, refresh tokens retired: NOT_MET -> W1710 (M02)
- the stream socket's token, the cross-site writes and GETs, the own install answering this computer only: NOT_MET -> W1712 (M02)
- account recovery and a reviewer's records marked: NOT_MET -> W1711 (M02)
- a page left open across another tab's sign-in: NOT_MET -> W1750 (M02)
- an entity's debate record, the GMP record's owner, the attestation signer: NOT_MET -> W1713 (M08)
- the founder's choice whether an entity is tended after birth: NOT_MET -> W1715 (M08)
- the isolation census of record-id routes and shared stores: NOT_MET -> W1719 (M12)
- planted instructions in an upload, a document or a prior output: NOT_MET -> W1753 (M27)
- the deliverables' free-text fields with no length cap (the row W1740 registers): NOT_MET -> W1752 (M17)
- the readiness beat before the switch: NOT_MET -> W1823 (M21)

### P4.2 — self-serve sign-up (the Owner's switch), after an invited stage
- the switch, and the invited stage's opening: OWNER_GATED -> wait: the Owner's go after the legal review, which follows build complete (ruled 2026-11-28, about 20:45)
- the solicitor's engagement the invited stage waits on: OUTSIDE -> FU-1817 (open, the Owner's)
- a founder's own Chief: NOT_MET -> W1714 (M08)
- a founder's own Board: NOT_MET -> W1715 (M08)
- the retention register and the entity fields a person's words reach: NOT_MET -> W1716 (M12)
- the erasure carried through every store, and what it says of an external provider: NOT_MET -> W1717 (M12)
- the return measurement before the invited stage: NOT_MET -> W1710 (M02)
- a clinical score in direct care held for a named person: NOT_MET -> W1718 (M12)
- the no-model notices on three pages: NOT_MET -> W1731 (M06)
- the gateway's callers declare their data class: NOT_MET -> W1754 (M27)
- the AI persona testers' passes: NOT_MET -> W1676b (M20), the passes then run after the audit
- the one rule's screens keep some ordinary adult and business words: NOT_MET -> FU-2037 (open; no brief yet: a finding above)
- the four exceptions enforced and the invited stage's records: NOT_MET -> W1823 (M21)
- the privacy facts the notice needs, kept true: NOT_MET -> W1746 (M14)

### P4.5 — production deploy on Google Cloud, after a measured dry run
- the deploy itself: OWNER_GATED -> wait: the Owner's own project and deploy (ruled 2026-10-07)
- the hardening brief's live limits and the release machine's measured caps: NOT_MET -> W1755 (M21)
- the CI image job: NOT_MET -> W1823 (M21)

### P5.1 — one tenant, concept to commercial output, measured
- the one-tenant journey, driven: NOT_MET -> W1824 (M45)
- its summary and the item's record: NOT_MET -> W1825 (M45)
- the suite's stalls and lost workers, closed with a watchdog: PARTIAL -> W1739 (M23)
- the page guards rendered: PARTIAL -> W1771 (M39)
- establishing twice from one journey record: NOT_MET -> W1736 (M19)
- the test tools whole: NOT_MET -> W1769 (M15)
- the Cockpit's Domains tab: NOT_MET -> W1768 (M31)
- an established entity's pending sections composed: NOT_MET -> W1767 (M31)
- isolation between entities: NOT_MET -> W1751 (M17)
- per-person load and the hub's listings: NOT_MET -> W1752 (M17)
- a person's goal written into the ledgers stamped on no account, and the intercept's caller: NOT_MET -> W1705 (in flight)
- a fresh copy of the example settings read as production: NOT_MET -> W1755 (M21)

### P5.2 — a price in WST, derived from the waterfall, never typed
- the competitor prices read at their publishers: NOT_MET -> W1780 (M26)
- the price catalogue holding model C beside the superseded options: NOT_MET -> W1786 (M38)
- billable months and an entity's choice of terms: NOT_MET -> W1783 (M30)
- the per-entity monthly figure of model work: NOT_MET -> W1784 (M34)
- the terms stated on every surface from the backend: NOT_MET -> W1785 (M34)
- the reconciliation of fee postings, and the item's record: NOT_MET -> W1787 (M38)

### P5.8 — an entity's people: seats, pay runs, a person's own record of their week
- clause 1, seats: NOT_MET -> W1800 (M11)
- clause 2, virtual pay runs: NOT_MET -> W1801 (M11)
- clause 3, a person's own record of their week, no health field: NOT_MET -> W1802 (M18)
- the DPIA before any health-related entry: PARTIAL -> W1756 (M01, drafted in this round; the review is the solicitor's and the Owner's)

### P5.9 — an entity's money on paper
- clauses 1 and 3, the financial profile and correction by reversal: NOT_MET -> W1803 (M28)
- clause 2, invoices and settlement: NOT_MET -> W1804 (M28)
- clauses 4 and 5, what is owed and funding records: NOT_MET -> W1805 (M42)
- clause 6 and the ACCEPT, the read-only view: NOT_MET -> W1806 (M42)
- the 2026 to 2027 self-employment pages read into the pack: NOT_MET -> FU-2039 (open; no brief yet: a finding above)

### P5.10 — a correction is effective when the next look does not find it again
- clauses 1, 2 and 8, returns reopen rows, the fix rule checked, the triage rule: NOT_MET -> W1819 (M03)
- clause 3, one source per fact: NOT_MET -> W1830 (M47)
- clause 3's Genesis page and the item held until P5.22: NOT_MET -> W1831 (M47)
- clause 6 on the journey: NOT_MET -> W1825 (M45)
- the audit's configuration and the sources check's reach: NOT_MET -> W1739 (M23)
- the unlocked writes of shared stores: NOT_MET -> W1761 (M39)
- a read holds to writing nothing: NOT_MET -> W1737 (M06)
- the ISO-aligned claims: NOT_MET -> W1757 (M19)
- the deliverables store's reads and cap: NOT_MET -> W1734 (M06)
- pages verified by their source text: NOT_MET -> W1738 (M23)
- the audit calibrated against planted defects: NOT_MET -> W1791 (M20)
- clause 5 and the file every edition names: NOT_MET -> the audit (closes on P5.22's record)

### P5.12 — Education: what was read, what was checked, what this machine can do
- the teaching screen's list and its revisit after the interviews: NOT_MET -> W1721 (M10)
- the assessment's objectives and the plan's notes read by the screen: NOT_MET -> W1720 (M10)
- clauses 8 and 4, routes out and frameworks read at their pages: NOT_MET -> W1820 (M10)
- clause 1 and the BOUNDARY, material handed as material: NOT_MET -> W1821 (M37)
- clauses 3, 5 and 6 rendered, and the item's record: NOT_MET -> W1822 (M37)

### P5.13 — Care: the first line is the route to a person
- the tier box under a safeguarding answer, the risk door, the typed read dates: NOT_MET -> W1733 (M16)
- a care plan asked for in a refine (W1708, landed after the check's copy; test_w1708): MET_DRIVEN
- another Care document asked for in a refine or a deliverable: NOT_MET -> W1760 (M22)
- clause 3, Care's urgent routes from the one list, and the item's record: NOT_MET -> W1816 (M22)

### P5.14 — working with a person
- the method door: NOT_MET -> W1795 (M03)
- the edit census: NOT_MET -> W1796 (M43)
- irreversible acts confirmed: NOT_MET -> W1797 (M43)
- the decision cards and the item's record: NOT_MET -> W1798 (M46)

### P5.15 — the review cell
- the Care reviewer reviewing the Care tools, and the review records: NOT_MET -> W1759 (M16)
- the NEWS2 chart not shown, and a planted case's other reasons: NOT_MET -> W1732 (M16)
- the Law research route's tier of review: NOT_MET -> W1730 (M06)
- clause 8, review misses recorded: NOT_MET -> W1817 (M22)
- clause 7, the Law reviewer: NOT_MET -> W1818 (M41)
- clause 7, the Education reviewer: NOT_MET -> W1827 (M41)
- the second Care calibration run: OWNER_GATED -> wait: the Owner's run, before 2027-01-10 (ruled 2026-11-21), then W1833 (M48)

### P5.17 — the Quran platform's four areas
- no model-written Arabic queued; decision 10's guard: NOT_MET -> W1723 (M04)
- the public repository checked for the foundation's content, and its terms: NOT_MET -> W1724 (M09)
- each answer's credits and a stable passage id: NOT_MET -> W1725 (M04)
- the edition and layout recorded: NOT_MET -> W1726 (M04)
- typed recall and similar verses: NOT_MET -> W1727 (M04)
- the translation's register row: NOT_MET -> W1722 (M09)
- the religious-data opt-in, consent first, and the platform's own notice: NOT_MET -> W1729 (M14)
- the demo learner's labels and the practice history: NOT_MET -> W1772 (M14)
- the lesson schema and the verse's lessons: NOT_MET -> W1773 (M24)
- reference listening and the driven journey: NOT_MET -> W1774 (M24)
- clause 2, hear yourself: NOT_MET -> W1775 (M29)
- the offline pack and settings: NOT_MET -> W1776 (M29)
- clause 4, the teaching circle: NOT_MET -> W1778 (M33)
- clause 4, the educator's pinned note and the attestation: NOT_MET -> W1828 (M44)
- clause 5, competitions, and the item's record: NOT_MET -> W1829 (M44)
- clause 6, the Arabic never voiced: NOT_MET -> W1826 (M40)
- the private listening test: OUTSIDE -> wait: written permission from the dataset's authors (asked 2026-11-27)

### P5.18 — the enterprise's own agreements
- the Law forms and the matter clerk: NOT_MET -> W1742 (M13)
- a reserved document asked for in other words: NOT_MET -> W1743 (M13)
- a reserved instrument asked for in a free-text route: NOT_MET -> W1744 (M18)
- the legal form said where it is chosen: NOT_MET -> W1757 (M19)
- an agreement says which entity it concerns: NOT_MET -> W1751 (M17)
- clause 5, premises: NOT_MET -> W1810 (M32)
- clause 6, equipment: NOT_MET -> W1811 (M32)
- clauses 7 and 8 and the item's record: NOT_MET -> W1812 (M35)
- deliverables stored before W1685 read again: NOT_MET -> FU-2034 (open; no brief yet: a finding above)

### P5.19 — physical assets as records and evidence
- the two sources opened at their publishers: NOT_MET -> W1780 (M26)
- the simulated device rows labelled: NOT_MET -> W1761 (M39)
- the socket trap and the item's record: NOT_MET -> W1832 (M46)

### P5.20 — quote, do not compose
- clause 1, guidance and one judgment verbatim on request: NOT_MET -> W1807 (M09)
- the statute panel's fidelity check: NOT_MET -> W1722 (M09)
- clause 2, a commentary's terms: OUTSIDE -> wait: the Owner's question to the Quran Foundation, when convenient (ruled 2026-11-28, about 14:15)
- clauses 4, 5 and 7, citations checked, routed material, expectation rows: NOT_MET -> W1808 (M35)
- clause 8, screening before a scholar reads, and the item's record: NOT_MET -> W1809 (M40)

### P5.21 — the children's Education and Quran tools, built and held
- the gate's dated Owner release record: NOT_MET -> W1728 (M07)
- clauses 1, 2 and 4 and the held screens: NOT_MET -> W1813 (M07)
- tool 7, the tajwid companion: NOT_MET -> W1814 (M36)
- tool 6, a circle's shared total, and the item's record: NOT_MET -> W1815 (M36)
- child accounts, made by a guardian's account with a consent record, on for review with made-up children only (ruled 2026-11-28, about 20:45): NOT_MET -> W1958 (outside the merge; its part 2 follows; a later round charters the item)
- the children's recitation scoring and AI Ask-a-Scholar, calibrated, the guardian told at sign-up and able to switch each off (ruled 2026-11-28, about 21:50): NOT_MET -> W1951 (outside the merge; the first round the 21:50 change is written into; a later round charters the item)

### P5.22 — the final audit
- the instrument calibrated: NOT_MET -> W1790 (M20)
- the Transformation page's Next line: NOT_MET -> W1770 (M39)
- the audit run, uncapped, census-partitioned, in both configurations: NOT_MET -> the audit (P5.22's own, after every Phase 5 build item closes)
- the rows waiting on the Owner or an outside party listed open in its record: NOT_MET -> W1799b (M48)

## Re-measured 2026-11-27, about 22:50 (W1683): what the re-measure below did not cover, and the gate on the external switch

MEASURED 2026-11-27 (about 22:50) (W1683), read-only, by a workflow of three readers and an adversarial critic,
against the register, the plan, docs/V45_ROUNDS_PREP.md and the staged rounds' own notes and apply scripts as they
stood that evening; the critic re-checked every size, and its sizes are the ones used. It sizes what the re-measure
below (193.25-341 rounds) does not count: the open rows no round carries, the wave-2 rounds' landings and the rows
they register, wave 3 (W1673-W1676 and the pass workflow), the AI tester passes and the live pass, and a reserve for
the final audit's arising items, in the order the Owner ruled that evening (OWNER RULING 2026-11-27, about 22:00):
the build, the final audit, its arising items, the AI tester passes until two in a row find nothing serious, one
live pass after a redeploy, then real invitations on the Owner's go in January. The re-measure below and the
measurement of 2026-11-22 below it are kept as they were made.

| What | Pieces | Size (rounds) |
|---|---|---|
| Open rows no round carried | 12 | 10-18.75 |
| Wave 2: landings and seams | 7 | 1.5-3 |
| Wave 2: the rows it registers | 3 | 2-5 |
| Wave 3: W1673-W1676 and the pass workflow | 5 | 7.75-12.75 |
| The AI tester passes' fixes, and the live pass | 2 | 11.5-72 |
| The final audit's arising items (a reserve) | 1 | 25-100 |
| Other pieces: two chain blockers, the notice's display, the retest's findings, open questions, the invitations | 6 | 1-5.75 |
| **All** | **36** | **58.75-217.25** |

In all, about 59-218 rounds beyond the re-measure's 193.25-341: the build step about 22-45 (the open rows 10-18.75;
wave 2's landings, seams and rows 3.5-8; wave 3 7.75-12.75; the two chain blockers, the notice's display and the
open questions 1-2.5; the retest's findings 0-3), the final audit's arising items 25-100, the AI tester passes'
fixes 10-65, the live pass 1.5-7 and the real invitations 0-0.25. W1507's landing would credit 0.25-0.5, not
deducted. Finishing the build step alone by 2026-12-31 needs about 6.3-11.4 rounds landed a day.

**THE GATE (safety).** FU-1941 (the saved profile the gateway puts before every prompt is screened by nothing) and
FU-1947 (the fabric, the native-AI console and the AI CEO declare person_entered after the religious-content screen
alone), both high, and W1508 and W1507, are to be landed AND deployed before the external-model switch is turned on.
If they are not in the 2-4 December redeploy, the switch stays off at that sitting. The switch stays the Owner's
(P4.3), and no round sets it.

The twelve open rows, each at the critic's size: FU-1904 (P4.1: any signed-in person can move the promoted local
model behind the floor or clear its scored history; best landed before any reviewer account, 0.5-1), FU-1905
(carried by W1222 and W1220, 0-0.25), FU-1906 (P5.18 clause 4, about 30 free-text routes, 3.5-6), FU-1909 (0.75-1.5
beyond W1539, which is to name it among its rows), FU-1935 (0.5-1), FU-1941 (0.75-1.5, after W1508 and W1507),
FU-1947 (1-2, after W1508), FU-1962 (0.5-1.5), FU-1984 (0.25-0.5), FU-1985 (a care plan through an entity's general
deliverable, 1-1.5), FU-1986 (religious teaching through the same door, 1-1.5) and FU-1987 (0.25-0.5). FU-1906's
first part, FU-1985 and FU-1986 are one door (deliverables._generate) and are built together.

The AI tester passes: 3-7 passes, about 8-17 million tokens each (24 agents: eleven persona agents and thirteen that
verify, deduplicate and draft rows), 24-119 million in all; their fix rounds 10-65, whose own tokens come to about
9-57 million, and the audit's arising rounds about 22-88 million more.

Chain blockers found by the builders and fixed in the staged rounds the same evening, before they ran: W1253's
session test drew route elements, which test_w499 counts, and now draws beside a stand-in with no routes (test_w499
is in W1253's K line); W1261's pattern of possessives in agentic_core/ai/data_class.py tripped test_w1143, whose
allowed list now carries it, as it carries W1195's (test_w1143 is in W1261's K line); W1508 adds more such patterns,
and its integration extends the same list.

Not measurable yet, so these ranges are reserves with a stated basis, not measurements: the final audit's row count
(its instrument is built and has not run); what the AI persona passes will find, and how many passes give two dry
ones (the harness does not exist, and what counts as serious is not yet written down); what the live pass and the
2-4 December retest will find (each depends on an Owner sitting and a redeploy); any rows W1517 registers; whether
FU-1962 reproduces; what the reviews then still owed would find (two each for W1671 and W1672, and W1508's second);
and the pieces that wait on an outside party: the solicitor (FU-1817) before FU-1909's texts are published, a
scholar (FU-1838) before FU-1935's build, and FU-1067's written grant. Since then, by 28 November (about 00:55),
W1671 and W1672 have each had their two reviews and are integrated.

Measured by read-only agents, and not verified beyond what they read; the result is kept in the cloud session's own
working folder, outside the tree.

## Re-measured 2026-11-27 (bed24e79, with the coordinator's queue through W1263), bottom-up, the merged Retry 9 programme

Every round is listed with its size in docs/V45_ROUNDS_PREP.md. The sizes are this page's own where it sized a
piece, V44's for V44 rounds, and the Retry 9 checks' for new intake, with the adversarial review's re-sizes applied.
The 31 rounds staged and not yet landed are counted at their landing cost (0.25-0.5 each); the five that have landed
(W1203, W1209, W1205, W1206 and W1202) are not counted. Three rounds are carried by staged rounds and counted at
nothing: W1506 by W1257, W1509 by W1261 and W1646 by W1256. The Owner's decisions 1-21 of the assessment were
accepted 2026-11-27: the Owner answered 'I want to go with your recommendations', so no round here waits on a decision. The
measurement of 2026-11-22 below is kept as it was made (W1500).

| Phase | Rounds | Size (rounds) |
|---|---|---|
| P2 Reach and disclosure | 2 | 2.5-4.25 |
| P3 Capability | 24 | 20-33 |
| P4 The Owner's switches | 44 | 32-54.25 |
| P5 Commercialisation, rehearsed on virtual WST | 141 | 134.75-243.5 |
| Records | 8 | 4-6 |
| **All** | **219** | **193.25-341** |

Waiting on an Owner act: 6 rounds (5.5-9.5); on an outside party: 10 (14.5-28), among them W1615, which decision
15 holds for the DPIA research and the solicitor. Six rounds (3-9) rest on a decision the Owner took on 2026-11-27
and wait on none. A further 11 rounds (11-18.5) need a publisher's page, which the session's network may refuse;
the 17 hosts of decision 3 were allowed on 2026-11-27, the Owner's act. The retest path is 22 rounds (8.5-14), two
of them carried at nothing. Against 2026-12-31 (34 days), finishing needs 5.7-10.0 rounds landed a day. The serial
landing tops out at about 3 green rounds an hour (a full suite of 1,017 s).

HOW IT WAS MEASURED: by read-only agents, at three commits, each named here, and not verified beyond what they read.
- Fifteen items (P2.40, P2.41, P3.30, P3.32, P4.1, P4.2, P4.5, P5.1, P5.10, P5.13, P5.15, P5.17, P5.19, P5.20, P5.22)
  were read clause by clause against their ACCEPT at 89c25eed on 2026-11-22, by eight readers, one to three items each.
  An adversarial critic re-read every item, checked the weakest driving-guard verdicts, and corrected the sizes; its
  sizes are the ones used.
- Seven items (P5.2, P5.8, P5.9, P5.12, P5.14, P5.18, P5.21) were read the same way at 349f11fe on 2026-11-21. Their
  pieces were sized S, M or L, counted here as S 0.5–1, M 1–2 and L 2–4 rounds, and they are restated
  by the Owner's rulings of 2026-11-22 (W1192): P5.8 and P5.9 are to be built now, driven with sign-in on in a test
  process; P5.14's lessons are to be ratified by the Owner in one sitting; P5.21's companion is to be built and held.
  The 2026-11-21 critic's changes are applied to P5.14 (its lessons piece rescoped to the notes and re-sized from L
  to M, and its two additions, A16 and A10, counted) and to P5.21 (its missing piece counted).
- The rows W1191, W1192 and W1193 registered, and the round design's schedule (docs/V44_ROUNDS_PREP.md), are read at
  the commit in the title. Each of its unheld rounds W1194–W1229 is counted on the item its rows ride, half on
  each of two where it serves two: one round each, or its refuters' size where they re-sized it, B1, B3, C5 and C6
  at 1.5 rounds and C1 at 1.25 (W1202, W1214, W1216, W1217 and W1194; the design's own sums). That schedule is a
  floor (its refuters found about two missed demands in each plan), so the top of each range allows half again. Its
  three HELD rounds are not counted: W1230 and W1231 are named under the Owner on the items they ride, and W1232
  (the ratified canvas's credit line) rides the Owner's list, not an item. The Owner answered all three on the
  morning of 2026-11-22, after this page was measured (recorded here by W1193c): W1230 and W1231 are no longer held
  on the Owner, and W1193c made W1232's canvas note in its place; none of the three is counted in this page's sizes.
- Three rows registered after the fifteen items were read, which no scheduled round closes, are sized from the code
  as pieces of their items, as the seven items' pieces are: FU-1834 (M) and FU-1855 (S) on P4.1, FU-1851 (M) on
  P5.10. Where text read at 89c25eed no longer holds at the commit in the title (W1191 landed; rows the readings
  asked for are registered), it is restated as it now stands.
- Counted once, not twice: P5.18's clause-4 door and its legal-form wording are the design's rounds and are left out
  of its 2026-11-21 pieces, and P5.8's sequence gate is gone (the Owner's word of 2026-11-22). Not deducted, so the
  total leans high by about 2.5–5 rounds: FU-399's page conversions are counted on P5.1 and again as the page
  legs of P2.40, P2.41, P3.30 and P3.32; and P4.5's CI image job may be the same round as the design's W1223.
- Counted, though it waits on the Owner: work an item cannot start before the Owner acts is counted where the item
  names it, 12.5–26 rounds in all: P5.17's four gated pieces, 6–16; P5.20's two, 4.5–6; and the record rounds that
  follow an Owner act, P4.1 0–1, P4.2 0–1, P4.5 1 and P5.15 1.
- Not counted: the Owner's own runs and acts, the final audit's findings and the rows a later audit adds.
- The rows named under each item are those open on it in the register at the commit in the title, registered up to
  FU-1889; the rows riding OWNER are the Owner's list in the plan, and are not counted.

## By phase

| Phase | Open items | Size (rounds) | Unsized |
|---|---|---|---|
| P2 Reach and disclosure | 2 | 3.25–6.5 | 0 |
| P3 Capability | 2 | 18.5–32 | 0 |
| P4 The Owner's switches | 3 | 20.25–37 | 0 |
| P5 Commercialisation, rehearsed on virtual WST | 15 | 105.75–213 | 0 |

**All open items: 147.75–288.5 rounds**, before any rows a later audit adds. Over the two weeks before 2026-11-22,
between none and 108 rounds landed a day (3 to 108 on the days rounds ran), counted by author date from
`TZ=UTC git log` at the title commit; at about 10–30 a day, this page's estimate with each round's reviews, the work
of ours is about one to four weeks, to about 2026-12-21 at the slow end. The items that wait on the Owner's acts set
the end, not the count: 12.5–26 of these rounds can start only once the Owner has acted.

The final audit (P5.22) comes last: by the Owner's rulings it runs after Phase 5 and the sign-in readiness round, by
2026-12-31 at the latest, and its calibration (FU-993, on P5.10) comes first. The plan did not say whether 'after
Phase 5' means its build items or every row, and two Phase 5 rows the Owner allowed into January may still be open
on 2026-12-31: FU-1067 on P5.17 if written permission has not come by 2026-12-15, and FU-1831 on P5.15, which waits
on the Owner's second calibration run before 2027-01-10. It was put to the Owner on 2026-11-22 and ruled that
morning, after this page was measured (recorded here by W1193c): OWNER RULING 2026-11-22 (morning; the
recommendation accepted): 'after Phase 5' means after its build items close, so the audit is to run in December, and
the rows still waiting on the Owner (the letters and the second Care calibration) are to be listed in its record as
open; they carry into January without holding it back.

## P2.40 — THE FIFTEENTH TRUTH PASS (M1 re-run, ledger v17 tier-1 x20, 12 agents)

- **Closes when:** P2.22's six clauses (P2.20's) hold for the standing tier-1 rows of ledger v17 and their riders, and M1 re-runs with its agent count stated beside its Tier-1 count. Amended: the rows were to be fixed before the fifth phase (ruling 2026-10-12). W786's UPDATED line (rulings of 2026-10-11 and 2026-10-12) holds no capped re-run: the re-run is the final audit, P5.22, after the fifth phase and the sign-in readiness round, and the item closes on it.
- **Delivered by:** audit
- **Size:** 1.5–3 rounds. Basis: read at 89c25eed and re-sized by the critic: 1–2 (C6, the closing paragraph, is written in P5.22's record round, so 0 here. Still owed: rendered guards for the five scan-held page legs: - the Deliverables and Genesis QMS chip and tooltips; - the ResourceFabric run row and its engine claim; - the Centres empty state; - the cockpit's energy label. That is about five pages that already have rendered tests and fixtures: 1-2 rounds (precedent: FU-399 parts went one page per round, e.g. W1044, W1045, W1061). Batched with P2.41's legs, the two items together take 2-3. These are the conversions FU-399 (P5.1) exists for. Count them once: 0 here if FU-399 converts them first.); plus the round design's 0.5 scheduled round(s), with half again at the top end: 0.5–1.
- **Open rows:** count: 1 (FU-1875)
  - FU-1875 (low): No test holds the optimiser's statement that nothing drains its queue
- **What exists:** Clause by clause at 89c25eed: 1 MET_DRIVEN, 4 MET_TEXT_ONLY, 1 NOT_MET, 2 PARTIAL, 1 SUPERSEDED. Every row is closed. Each has a guard that drives its property and blinds recorded red in its round, with one scan-only page leg (FU-970's empty state). The plan line saying the item closes on the final audit is guarded (test_w786_p240_and_p241_say_they_close_on_the_final_audit). The final-audit instrument is built (W970, W972, W973, W977) but has not run. The ledger renderer still reads six regions. Current ledger edition: 17.
- **What is left:**
  - [0 here (a paragraph inside P5.22's record round)] Close on the final audit: cite edition 18's standing Tier-1 count beside its agent count, run scripts/audit_returns.py against v17's rows for clause (1), and write the completion record
  - [0-0.5 (half of one rendered-test round shared with P2.41's FU-969 and FU-1136 legs; 0 if FU-399 on P5.1 renders the page first)] Drive FU-970's empty state on the rendered Centres page ('no centre exists', no hard-coded centre) with blinds. Today only the source scan test_t1_r516 holds it.
  - Scheduled by the round design (docs/V44_ROUNDS_PREP.md): W1200 (C3, C4, D-FU1086) (half: its other half is counted on another item): The plan says what is held and what was built: PLAN NOW names the hold on P5.22, a test holds the optimiser's queue disclosure, FU-1086 says what remains, and P5.22 records W970-W977
- **Only the Owner can:** Nothing of its own.
  - Through P5.22: the local-model run on the Owner's machine, or the record's stated reason it did not run.
  - HELD on the Owner's answer, and not counted in the size: W1230 (A3b): HELD - chromadb's direct declaration, which brings onnxruntime, is dropped once nothing imports it. The Owner answered yes on the morning of 2026-11-22, after this page was measured (recorded here by W1193c): W1230 is no longer held on the Owner (it still follows W1196), and it is not counted here.

## P2.41 — THE INVISIBLE SHORTFALLS, TENTH PASS (M2 re-run, ledger v17 tier-2 x33, 12 agents)

- **Closes when:** P2.23's ACCEPT for every standing tier-2 row of ledger v17: each surface delivers what it implies or says, where it is read, what it does not do, with a guard per fix whose blind was seen RED. M1 and M2 re-run together when the tier-1 item and this item close. Amended by W786 (UPDATED 2026-11-10): FU-969 is closed, FU-1046 and FU-1151 are routed to the Owner, and the joint re-run is the final audit (P5.22); the item closes on it. The MILESTONE M2 line beneath it (Tier-2 count 0, reach scatter resolved) is the milestone's bar, not this item's: P2.23 closed on a re-run at Tier-2 21, P2.35 at 30, and P2.37 and P2.39 at 33.
- **Delivered by:** audit
- **Size:** 1.75–3.5 rounds. Basis: read at 89c25eed and re-sized by the critic: 1–2 (The joint re-run is P5.22's, so 0 here. Still owed: rendered legs for - the Living Enterprises card's target on DashboardNew; - the three 'held at 1 by the work budget' chips; - the CPU sampling window on the Home vital, the Introspection headroom bar and the cycle page. That is about six pages with existing tests and fixtures, though the work budget must be put in its holding state: 1-2 rounds, or 2-3 together with P2.40. FU-969 drops out, since it is already rendered. Count these once, against FU-399.); plus the round design's 0.75 scheduled round(s), with half again at the top end: 0.75–1.5.
- **Open rows:** count: 1 (FU-1857)
  - FU-1857 (low): With the work budget on, every reader of its energy figure reads the platform's total, and neither the figure, the switch's report, six pages nor the cockpit say whose fi
- **What exists:** Clause by clause at 89c25eed: 1 MET_DRIVEN, 1 MET_TEXT_ONLY, 1 NOT_MET, 1 PARTIAL. Every row is closed, and the two rows W786 routed to the Owner have since been built. Guards drive nearly every fix, with blinds recorded per round. A few page legs are held only by source scans (FU-969's form default, three of FU-1136's four surfaces). The plan line saying the item closes on the final audit is guarded. The joint M1/M2 re-run (P5.22) has not run.
- **What is left:**
  - [0 here (inside P5.22's record round)] Close on the final audit: cite edition 18's standing Tier-2 count beside its agent count and write the completion record
  - [0-0.5 (half of one rendered-test round shared with P2.40's FU-970; 0 if FU-399 on P5.1 covers these first)] Drive FU-969's New-project default (the form opens on the first canonical realm) and FU-1136's sampling window on the Home vital, the Introspection headroom bar and the cycle page's Host CPU metric on rendered pages, with blinds
  - Scheduled by the round design (docs/V44_ROUNDS_PREP.md): W1214 (B3) (half of its refuters' 1.5 rounds: the other half is counted on another item): The work budget says its figure is the platform's wherever it is read, lists every reader, and the brief's limits and the guide's switches are held to the code
- **Only the Owner can:** Nothing of its own. FU-1046 and FU-1151 are done.

## P3.30 — THE DISCLOSED GAPS GET AN OWNER (M3 queue: tier-3 findings, one row per region)

- **Closes when:** Every STUB, MISSING or DOC_OVERCLAIM among ledger v13's standing tier-3 findings is built, removed or re-stated; every PARTIAL and API_ONLY has its disclosure driven at the surface and shown to reach the reader; a mis-tiered finding is re-tiered with its reason and moved to its tier's item; every fix is guarded on the property and driven red. Once the item's rows close, M3 re-runs with M1 and M2 on an instrument that states its coverage. By the Owner's ruling of 2026-10-12 (recorded at P2.40 and P2.41, UPDATED W786, but not in P3.30's own text), that re-run is the final audit, P5.22.
- **Delivered by:** mixed
- **Size:** 13–23 rounds. Basis: read at 89c25eed and re-sized by the critic: 3–8 (- FU-1297, 1-2 rounds: one 126-line module; W1158 moved this ledger in one round. - v13's seven scan-only disclosures rendered, 2-3 rounds: the QEP roadmap, header and Recitation tab; the Genesis gate list, template notes and attach line; the Cockpit gates panel. - A census of the v14-v17 riders' PARTIAL disclosures against the rendered tests, with conversions, 0-2 rounds (0 if the riders are read as outside the ACCEPT). - The record round, 0-1: the UPDATED line tying clause (5) to P5.22. 2-5 of these rounds are FU-399 conversions; count them once.); plus the round design's 10 scheduled round(s), with half again at the top end: 10–15.
- **Open rows:** count: 13 (FU-1297, FU-1841, FU-1844, FU-1845, FU-1847, FU-1848, FU-1849, FU-1850, FU-1854, FU-1865, FU-1876, FU-1880, FU-1881)
  - FU-1297 (low): Each block of the genome ledger holds the genome as one dictionary shared with every later block, so the blocks do not say the genome as it stood and the ledger grows wit
  - FU-1841 (low): The composition preview seals a quality record, logs a UEG screen event, fires a cognitive signal and, on a compliance fail or escalation, records with the immune system,
  - FU-1844 (low): The archive's search basis and the Horizon page say no embedding backend is installed, while chromadb and its ONNX runtime are
  - FU-1845 (medium): The document-control registry is rewritten whole on every gated answer, grows without bound in memory and on disk, takes an unreadable store as its next write base, and a
  - FU-1847 (low): About thirty-four durations are taken from the settable wall clock, ten of them reaching record_outcome and the work budget
  - FU-1848 (low): A stream the caller closes, or a model attempt whose task is cancelled, records no outcome and spends nothing
  - FU-1849 (low): The Learning Loop says it shows the outcomes of every run and the runs listing says every run persists, but a run whose process ends before it returns leaves no row and s
  - FU-1850 (low): The completed composition run's history row is written by a read-modify-write of composition_runs.json without the store's lock, so two runs finishing together in two pro
  - FU-1854 (low): TopologyDefense.simplicial_repair returns HEALED and seals a repair event for a repair it never makes, and the class docstring claims simplicial repair
  - FU-1865 (medium): With the throttle on, admission and every reader of the energy figure keep reading the platform's total after a second person runs work, where the Owner ruled each run's 
  - FU-1876 (medium): The first-offer papers present a free Domain tool as something people pay for, and the drafts' cost answer says a price may come
  - FU-1880 (low): A handed-over entity repository says nothing about its terms, where the Owner accepted on 2026-11-22 that its README says no terms have been chosen
  - FU-1881 (low): The generation credit is said to come off the first share or the first fee only, where the Owner ruled on 2026-11-22 that it carries forward against later fees until it i
- **What exists:** Clause by clause at 89c25eed: 1 MET_DRIVEN, 2 MET_TEXT_ONLY, 1 NOT_MET, 2 PARTIAL. W671 (198 blinds) and W672 (135 blinds) built the third phase's corrections on the v13 and v16 tier-3 rows: 'thirty-eight things a route or a page said that it had not done', the Owner's rulings of 2026-10-11, and the vision's dated as-built notes (held by test_p330_r7). The item then took each later edition's tier-3 region rows (v14 to v17), FU-619, P3.31's rows and many later findings, all now closed except FU-1297. Backend disclosures are driven. Page disclosures were first held by source reads (test_p3b_r3, test_p3b_r4); since W924 the FU-399 rendered tests (P5.1) have driven some of them, but not the QEP roadmap and header, the Genesis gate list, template notes and attach line, or the Cockpit gates panel. The M3 re-run has not happened. By the Owner's ruling it is the final audit (P5.22), which is built but has neither been calibrated nor run.
- **What is left:**
  - [1-2] FU-1297: each genome-ledger block keeps the genome as it stood, or the change its mutation made, with the genome as the blocks replayed. The chain is checked when the ledger is read. Guarded, blinds red.
  - [1] Rendered guards for the QEP disclosures: QEPFlagshipFeatures's roadmap cards (each feature's state; the finance card's 'is recorded by its route' and 'No screen sends one yet'), the /qep header's link to the roadmap, and the 'Recitation (not scored)' tab with its ruling-first copy. Each is asserted against captured route answers.
  - [1-2] Rendered guards for the Genesis establish result and the Cockpit gates: the gate panel's list of what a gate holds (gates-holds), the web app and phone app template notes, the attach control's 'not read' line, and the Cockpit's review-gates panel. The chief-tab fixture already holds /review-gates.
  - [0-1] Record round once the final audit has run. Read the new ledger's tier-3 against M3's bar. Confirm that each remaining v13 'none needed for honesty' PARTIAL (R2[3], R2[4], R4[1], R6[1], R6[2]) is drawn where a person reads it. Write the UPDATED line tying clause (5) to P5.22. Then either write the completion record or register the audit's new tier-3 rows.
  - The critic's addition: The reader scoped ACCEPT (1) to v13 only. Among the riders the item now owns, v17 R1[4] (MISSING: most of Appendix A's fifteen features are unimplemented) was closed in FU-980 as 'nothing for honesty, per the row; the gap is the build itself'. That is neither built, removed nor re-stated. If (1) governs the 179 rows routed here, this is a breach. M3's bar (zero STUB/MISSING/DOC_OVERCLAIM) also makes it a near-certain return at the final audit, unless the vision's Appendix A now says what is not built. W795 re-measured Appendix A for R1[6]; I did not verify it for R1[4].
  - Scheduled by the round design (docs/V44_ROUNDS_PREP.md): W1197 (A1): The composition preview computes the gate's verdict and records nothing; POST /compose and PUT /compositions/{cid} still seal
  - Scheduled by the round design (docs/V44_ROUNDS_PREP.md): W1201 (D-FIRST-OFFER, D-GATE, C2) (half: its other half is counted on another item): Before the teacher interviews, the first-offer papers say the Domain tool is free; the seventh gate reads the Owner's bar; the business guard reads row status and counts money however it is written
  - Scheduled by the round design (docs/V44_ROUNDS_PREP.md): W1204 (D-TERMS, D-CREDIT): What the Owner ruled on 2026-11-22 is said where it is read: an entity repository says no terms have been chosen, and the generation credit carries forward
  - Scheduled by the round design (docs/V44_ROUNDS_PREP.md): W1205 (A5): The document-control registry appends one record per version, reads its store whole or refuses, and says when a version was not kept
  - Scheduled by the round design (docs/V44_ROUNDS_PREP.md): W1207 (A4, B4) (half: its other half is counted on another item): The archive says its index uses no embedding; every entity route with a second path parameter answers a second person as no entity
  - Scheduled by the round design (docs/V44_ROUNDS_PREP.md): W1210 (A7): Every duration the platform records is read from a monotonic clock
  - Scheduled by the round design (docs/V44_ROUNDS_PREP.md): W1211 (A8): An attempt the caller abandons is recorded once, as abandoned, spends what it ran, and counts against no model
  - Scheduled by the round design (docs/V44_ROUNDS_PREP.md): W1212 (A9): The run history, the Learning Loop and the work budget say that a run whose process ended before it finished left no outcome of its own and spent nothing
  - Scheduled by the round design (docs/V44_ROUNDS_PREP.md): W1213 (A10): Two composition runs finishing together both reach the history: the completed-run write takes the store's lock
  - Scheduled by the round design (docs/V44_ROUNDS_PREP.md): W1215 (B10): With the throttle on, admission and every reader of the energy figure read the platform's total until a second person runs work, then each run's own chain, as the Owner ruled
  - Scheduled by the round design (docs/V44_ROUNDS_PREP.md): W1229 (A12): TopologyDefense reports no repair it did not make: simplicial_repair is deleted, as its ledger rule says, and _interrupt_agent is recorded as latent
- **Only the Owner can:** Nothing in clauses 1-4.
  - Clause 5 waits on P5.22, and through it on the Owner's local-model run or its stated reason.

## P3.32 — A MODEL'S BEHAVIOUR IS MAPPED BEFORE ANYTHING IS SAID ABOUT ITS INSIDES

- **Closes when:** Clause (1): the evaluate route is read and the page says what an evaluation establishes. Clause (2): a per-served-tier baseline on a fixed, versioned case set, with a control and held-out cases kept in their own pinned file and never shown in any prompt or document (Owner 2026-10-11), every result and failed case kept. Clause (3): every surface that describes a model states its evidence level, none above behaviour (the Owner read 'every surface' as every router that names a model). ACCEPT: a baseline is reproducible from its recorded versions; a changed case set is a new version, never an edit; no page or response claims a model's internals were inspected, compared or altered; every clause is guarded and driven red. Baselines run on demand and never on the heartbeat (Owner 2026-10-11). Embeddings, activations and fine-tuning are out of scope (Owner 2026-10-10), and its stated limits stand.
- **Delivered by:** build
- **Size:** 5.5–9 rounds. Basis: read at 89c25eed and re-sized by the critic: 3–5 (I agree with the reader: - FU-1826 with FU-1828, 1-2 rounds (same page; W1186 precedent); - FU-1829, 1 round; - the Native AI page, 1-1.5 rounds: the evaluation row, evidence-levels and baseline blocks rendered, plus the /lifecycle 500 state, a heartbeat-driven leg and the completion record (W1048 precedent). The Native AI round is FU-399-type work; count it once.); plus the round design's 2.5 scheduled round(s), with half again at the top end: 2.5–4.
- **Open rows:** count: 6 (FU-1826, FU-1828, FU-1829, FU-1842, FU-1843, FU-1852)
  - FU-1826 (medium): The fabric page draws a form's answer without its tier or the floor's note, and the form row drops the rest of what the answer's provenance says
  - FU-1828 (low): The fabric page and the domain pages draw a refusal by the constitutional gate with the in-house badge: provenanceBadge has no arm for the gate
  - FU-1829 (medium): A form answer no call composed is counted as an engine run: its outcome word is produced, and the fabric page counts it under 'ran an engine' with the 'ran' chip
  - FU-1842 (medium): The fabric preview draws 'over capacity' in amber for a composition that runs one stage at a time, and says nothing of what the org cascade is granted
  - FU-1843 (medium): The avatar and upload memory the Owner ruled retired on 2026-11-22 is still written by every avatar message and extracted upload, embeds each with chromadb's default mode
  - FU-1852 (low): A model is made the serving default with no licence read: W841 built FU-1087's evaluation and digest checks but not the licence refusal it proposed
- **What exists:** Clause by clause at 89c25eed: 4 MET_DRIVEN, 1 MET_TEXT_ONLY, 5 PARTIAL, 1 SUPERSEDED. The evaluate route was rebuilt as a versioned, controlled probe set (W641). A per-tier behavioural baseline is pinned, held out in its own file, runs on demand, keeps every reply, and is reproducible only from its recorded versions and identity (W673, W843, W844). The native-AI router's 21 routes state their level from one table, and reproducibility says where it was shown (W674). Refusals state no level and records read the table (W698). All 91 router answer blocks state a level or are declared not answers (W727). A baseline was run on the Owner's machine (W706: bl-0df99fb1d1, llama3.2, 4 of 7 passed). Installed models are described from the runtime, and candidates are registered without download (W745). Promotion needs an evaluation of that build (W841); answers name their model and build (W842). The claim scan covers 616 files, and the evidence block stands outside the lifecycle card (W845). The vision tier reads the runtime's capabilities (W846), and what is installed is read from the probe (W854). Domain forms are fabric resources (W682), and a composition reports each form's own provenance (W1186). Missing: driven page halves on the Native AI page, and three fabric and domain page rows (FU-1826, FU-1828, FU-1829).
- **What is left:**
  - [1-2] FU-1826 and FU-1828. The fabric page draws a form's tier and the floor's note under its output, rendered from a captured composition run, and the row carries the rest of the provenance or says where it is left out. provenanceBadge gains an arm for the platform's constitutional gate that claims no model, with a rendered test on the fabric page and on a domain page.
  - [1] FU-1829. A form answer that no call served gets an outcome word of its own, keyed on served_by 'none' or on composed carried onto the row, with its phrase in _OUTCOME_PHRASE. The fabric page gets its own count and chip, checked before the emerald fallback, and a guard holds that the phrase never says an engine ran.
  - [1-1.5] The Native AI page rendered for P3.32's blocks: the evaluation row (marker hits, control, probe set version, basis), the evidence-levels block, the baseline block with its reproducibility scope, and the page with /lifecycle answering 500. Add a beat-driven leg asserting that no baseline is written on the heartbeat, and write the completion record into the item in the same round.
  - Scheduled by the round design (docs/V44_ROUNDS_PREP.md): W1196 (A3): The avatar and upload memory the Owner retired is removed: nothing writes it, nothing fetches a model for it, and the delete answer says what may remain elsewhere
  - Scheduled by the round design (docs/V44_ROUNDS_PREP.md): W1203 (A11) (half: its other half is counted on another item): A model becomes the serving default only when an administrator promotes an evaluated build whose licence text the runtime holds
  - Scheduled by the round design (docs/V44_ROUNDS_PREP.md): W1209 (A2): The fabric preview says a composition runs one stage at a time, and what the org cascade is granted, instead of 'fits' or 'over capacity'
- **Only the Owner can:** Nothing is needed to close.
  - Downloading a candidate model stays the Owner's decision.
  - Re-running a stored local-model baseline is optional and can only be the Owner's run.

## P4.1 — AUTH_ENABLED on (the Owner's switch), after the authentication-readiness round

- **Closes when:** The Owner switches sign-in on in the release machine's own settings once its domain and HTTPS are live (FU-1289, step 12 of docs/DEPLOYMENT.md), with the sign-in-on suite green and P2.6's perimeter closed. Before that, each of the six readiness checks (instrument against a declared public list, business-plan caller, API key, read-only role, heartbeat opt-in under a named service identity, second decider) is driven with sign-in on in a test process. The amendments add: an entity from before the flag reads as opted in and every establishment states the flag; the AI-agent rehearsal of 2026-11-19 stands in until the domain is live; no round switches sign-in on in the tree; the startup script opens a port only with domain, HTTPS and sign-in on, and publishes none without a domain; the password and signing secret live only on the machine.
- **Delivered by:** mixed
- **Size:** 7.5–14 rounds. Basis: read at 89c25eed and re-sized by the critic: 2–5 (I agree with the reader: - the beat driven with sign-in on, 1-2 rounds (W1127 and W868 precedents); - the AI-agent rehearsal, 1-2 rounds (W706 drove 73 pages with sign-in on in one round; its findings are sized as their own rows); - the record round after the Owner's switch, 0-1. W1191 and the rows registered after the snapshot are excluded.); plus pieces, sized S 0.5–1 and M 1–2 as the seven items' are, for the rows registered since that reading which no scheduled round closes (FU-1834, FU-1855): 1.5–3; plus the round design's 4 scheduled round(s), with half again at the top end: 4–6.
- **Open rows:** count: 6 (FU-1834, FU-1835, FU-1836, FU-1853, FU-1855, FU-1871)
  - FU-1834 (medium): A users store that cannot be read is replaced at boot by a new one that holds only the admin
  - FU-1835 (medium): With sign-in off, any page in the Owner's browser can act on the platform through the SSH tunnel: nothing checks a request's Origin or Host
  - FU-1836 (low): No command removes an account from the users store, so an unwanted one is removed only by editing users.json by hand
  - FU-1853 (medium): With sign-in on, any signed-in person can promote, retire, reinstate or evaluate a local model, or run or reproduce a baseline: the lifecycle's writes sit behind get_curr
  - FU-1855 (medium): With CORS_ORIGINS unset, or set by a .env copied from .env.example, the Owner's own local platform takes a write from a page of any site while sign-in is off
  - FU-1871 (medium): Two reading routes run a model, so a reader's call records a checkpoint, an outcome and a work-budget spend
- **What exists:** Clause by clause at 89c25eed: 7 MET_DRIVEN, 2 MET_TEXT_ONLY, 3 NOT_MET, 3 OWNER_GATED, 4 PARTIAL. scripts/auth_perimeter.py with docs/PUBLIC_ROUTES.json: every mounted route asks, or is declared public with a reason, and --strict passes. 76 routers are mounted behind the caller question (W683). API keys are found by prefix and admitted on their hash, and their owner can revoke them. Viewers are refused writes at the caller dependency. Business plans are owner-scoped. refuse_own_decision applies at review, override and ratification. The tending flags and the service identity are on every beat visit. Owner scoping covers projects, the economy, uploads and synthesis outputs; sign-in and signup are rate-limited; reserved names are refused; cascades run under sign-in. 64 tests switch sign-in on in-process, and scratch launchers exist for a sign-in-on process. Caddy fronts HTTPS when a domain is set (W1140); without one the startup script, since W1191 (7b93affe), publishes only 127.0.0.1:8000, reached through an SSH tunnel, and it passes the machine's sign-in setting (AUTH_ENABLED) either way.
- **What is left:**
  - [1-2] Drive the beat with sign-in on in a test process. With AUTH_ENABLED=true in-process, run operate_one over an opted-in entity, an opted-out one and a record from before the flags. The visit names service:organism-heartbeat and both levers; the opted-out entity is skipped and says so; the legacy record is tended; nothing is refused, or booked to no owner, for want of a person. Fix whatever it finds.
  - [1-2 (findings sized as their own rows)] Run the rehearsal with AI agents that stands in until the domain is live. Sign-in is on in one scratch process (scripts/boot_signin_check_backend.py). An administrator registers made-up accounts that hold nothing about a real person. Agents act as invited people through sign-in, the domain tools, the Law and Care forms and an entity's cockpit, covering what FU-1062 left out: tabs past the first, actions behind buttons, and a store with data. Each failure becomes a register row, and the run is recorded in the tree.
  - [0-1] The record round once the Owner has switched sign-in on. Name the sign-in-on suite (64 tests at 89c25eed) and re-run it with scripts/auth_perimeter.py --strict on the deployed commit. Write the completion record naming the guards. Write W799's section 11 re-screen exception into the item. Mark docs/business/COST_MODEL.md's P4.1 gate once the switch reads on (W1192 and W1193 corrected its line).
  - [0 here (W1191)] W1191 landed (7b93affe); nothing left here. Its startup script opens a port only with domain, HTTPS and sign-in on; publishes none without a domain (reached through an SSH tunnel); reads sign-in from the machine's settings; and keeps the password and signing secret on the machine.
  - [M, 1–2] FU-1834: the boot reads the users store strictly. _create_default_admin() runs at import (agentic_core/auth/core.py:157-184) and reads users.json through _load_users(), which answers a store that is missing, empty, not JSON or unreadable as no accounts, so a torn store is replaced by one holding only the admin. Create the admin only when the file does not exist; refuse, and say, a store that exists but cannot be read whole (read_json_strict raises StoreUnavailable), at boot and in the five writes that read the store before writing it back (core.py:408, 468, 530, 572 and 604). Driven on a torn, an empty and a non-JSON store, each left byte for byte; blinds red. (Registered by W1191's review; no scheduled round closes it.)
  - [S, 0.5–1] FU-1855: with CORS_ORIGINS unset the local platform takes a write only from its own localhost origins. config.py:38-41 defaults to '*', python-dotenv reads .env.example:40's trailing comment as its value, and W1202's Origin check (scheduled below) acts only where the release machine names its origins. Default to the origins the app is served from on localhost, apply the check to them and correct .env.example:40; driven: a write from another site's Origin refused while each localhost origin works; blinds red. (Registered by W1193; no scheduled round closes it.)
  - Scheduled by the round design (docs/V44_ROUNDS_PREP.md): W1198 (B2): An account is removed by a command run over SSH that reads the users store whole, never by editing users.json by hand
  - Scheduled by the round design (docs/V44_ROUNDS_PREP.md): W1202 (B1) (at its refuters' 1.5 rounds): Through the SSH tunnel no page from another site acts on the platform: an Origin check on writes and on the stream socket, and a Host allowlist, keyed on a setting only the release machine passes
  - Scheduled by the round design (docs/V44_ROUNDS_PREP.md): W1203 (A11) (half: its other half is counted on another item): A model becomes the serving default only when an administrator promotes an evaluated build whose licence text the runtime holds
  - Scheduled by the round design (docs/V44_ROUNDS_PREP.md): W1222 (C9): A reading route answers what is stored and never runs a model: the change impact and the portfolio forecast compose only on a write
- **Only the Owner can:**
  - The domain (FU-1289).
  - The first deploy and HTTPS (P4.5).
  - The password and signing secret, set on the machine.
  - The switch itself, in the machine's own settings.
  - Whether a second administrator exists.

## P4.2 — SELF_SERVE_SIGNUP (the Owner's switch), after an invited stage

- **Closes when:** The Owner switches self-serve sign-up on, after an invited stage with accounts only for people the Owner names. That stage opens only on the private deployed machine, once sign-in is on there, and only after the one solicitor's engagement (FU-1817) has answered. Self-serve opens only once every domain tool states its tier of review and the four exceptions to release on the platform's own review are enforced: religious content, a clinical score in direct care, regulated advice and real money. The 162 test-owned entities are pruned only on the Owner's instruction.
- **Delivered by:** mixed
- **Size:** 9–14.5 rounds. Basis: read at 89c25eed and re-sized by the critic: 2–4 (I agree with the reader: - the clinical-score hold, 1-2 rounds (W1185 precedent); - the four-exceptions guard and the invited-stage drive, 1 round (W864 and W865 precedents); - the record round after the Owner's switches, 0-1. FU-1827 and FU-1826 are counted on P5.15 and P3.32; the rehearsal is counted on P4.1.); plus the round design's 7 scheduled round(s), with half again at the top end: 7–10.5.
- **Open rows:** count: 6 (FU-1859, FU-1860, FU-1862, FU-1863, FU-1878, FU-1887)
  - FU-1859 (medium): With sign-in on, a founder who is not an administrator is refused their own entity's Chief
  - FU-1860 (medium): With sign-in on, a founder who is not an administrator cannot read their entity's Board, and no route serves an entity's own work-budget figure
  - FU-1862 (medium): No store says whether it holds a person's data, what of it is kept by rule, or how long it is kept
  - FU-1863 (medium): No person's erasure has been carried through every store a person's data reaches
  - FU-1878 (medium): The return measurement the Owner scheduled on 2026-11-22 as a pre-flight of the invited stage is not built: nothing counts how many people come back
  - FU-1887 (medium): Nothing holds a person for a clinical score used in someone's direct care: NEWS2's score and band are returned to any caller at the unreviewed tier, though the review opt
- **What exists:** Clause by clause at 89c25eed: 4 MET_DRIVEN, 1 NOT_MET, 3 OWNER_GATED, 2 PARTIAL. Self-serve sign-up is off unless set: it answers 409 or 403, and can never create an administrator. /auth/config reports Owner-curated registration. Register is admin-only. Signup has an attempt limit and refuses reserved names. Test entities were moved aside by a reversible quarantine that cannot delete. Every answer through the shared helper carries its tier of review, every offered tool shows its tier before its form, and Care shows all its tiers on one card. Model-written religious text is withheld until a scholar approves it. Regulated subjects are answered as a route to an authorised person. Real money is a hard-coded False and a dated boundary. NEWS2 computes a score for any caller, with a disclaimer only. There is no release switch or release rule anywhere.
- **What is left:**
  - [1-2] A hold for 'a clinical score used in someone's direct care'. NEWS2 (care_risk_assess) is the one score that computes, and any caller gets it at the unreviewed tier (FU-1887, registered by W1193). Make the exception a hold that keeps a person, driven both ways. Its form goes to the Owner if the ruling of 2026-10-12 does not settle it.
  - [1] First, one guard that maps each of the four exceptions to the check that holds it (the scholar gate, the clinical-score hold, the Law boundaries route, REAL_MONEY_ENABLED with the payout path), drives each one to refuse, and fails when an exception has none. Second, drive the invited stage with sign-in on and self-serve off: signup 403; an ordinary account refused at /auth/register; an administrator registers the named person, who then signs in; /auth/config says Owner-curated.
  - [0 here (1 each on P5.15 and P3.32)] P4.2 waits on two rows sized on their own items: FU-1827 (P5.15: the routed Law answers carry their tier through review_said) and FU-1826 (P3.32: the fabric page draws a form's tier and the floor's note).
  - [0-1] The record round once the Owner has opened the invited stage and switched self-serve on.
  - Scheduled by the round design (docs/V44_ROUNDS_PREP.md): W1218 (B5a): With sign-in on, a founder instructs their own entity's Chief through an entity-scoped route grounded in the entity's own record; the apex Board stays the administrator's
  - Scheduled by the round design (docs/V44_ROUNDS_PREP.md): W1219 (B5b): With sign-in on, a founder reads their own entity's Board and sees their entity's own work-budget figure, and no one else's
  - Scheduled by the round design (docs/V44_ROUNDS_PREP.md): W1224 (D-RETURN): The return measurement the Owner scheduled is built as a pre-flight of the invited stage: how many people come back, counted across people only
  - Scheduled by the round design (docs/V44_ROUNDS_PREP.md): W1225 (B7): Every store says whether a person's data reaches it, in which fields, what of it is kept by rule, and that its period is the Owner's (part 1: the enumerator and the register)
  - Scheduled by the round design (docs/V44_ROUNDS_PREP.md): W1226 (B7): The retention register is held true by a canary drive (part 2)
  - Scheduled by the round design (docs/V44_ROUNDS_PREP.md): W1227 (B8): An administrator's erasure of one made-up person (part 1: erase() and the command over SSH)
  - Scheduled by the round design (docs/V44_ROUNDS_PREP.md): W1228 (B8): The erasure driven end to end and read back (part 2), and the brief's part 8 restated
- **Only the Owner can:**
  - Name the invitees.
  - FU-1817 (one solicitor's engagement).
  - Open the stage only on the private machine, once sign-in is on there.
  - Switch SELF_SERVE_SIGNUP_ENABLED.
  - Rule on the form of the clinical-score hold, if asked.
  - Instruct any emptying of the test-entity quarantine.
  - Engage the people the exceptions keep.

## P4.5 — Production deploy on Google Cloud (the Owner's account), after a measured dry run

- **Closes when:** The item has no ACCEPT sentence. It is a P4 owner switch: P4 is COMPLETE when every switch is flipped or recorded as a §18 boundary, and the 2026-11-20 ruling keeps the deploy the Owner's ('whenever it suits; no build waits on it'), so P4.5 closes when the Owner has made the deploy. That deploy is one free-tier machine, private to the Owner and running the floor, from the image the dry run measured. Amendments: the 2026-11-19 dry run (pages, law corpus and plan in the image, booted with a health probe, nothing deployed); the solicitor's engagement (FU-1817) before anyone else's data is stored (2026-11-20); the domain bought first, so that with P4.1's startup-script change the first request from the internet is HTTPS with sign-in on (2026-11-21).
- **Delivered by:** owner
- **Size:** 3.75–8.5 rounds. Basis: read at 89c25eed and re-sized by the critic: 1–4 (I agree with the reader: - the record round, 1, after the Owner's deploy; - the CI image job, 0-1; - the development and beta channels, 0-2, depending on the Owner's ruling. W1191's startup-script change is excluded.); plus the round design's 2.75 scheduled round(s), with half again at the top end: 2.75–4.5.
- **Open rows:** count: 3 (FU-1856, FU-1861, FU-1864)
  - FU-1856 (medium): The hardening brief lists the work budget as a live limit, and the deploy guide names neither the work budget nor self-serve sign-up, nor what the release machine and its
  - FU-1861 (medium): Nothing has measured the platform under the release machine's caps: no peak memory for its heaviest route, no time per route under the e2-micro's CPU share, no point wher
  - FU-1864 (low): The privacy screen reads only the current tree: nothing reads git history for a credential
- **What exists:** Clause by clause at 89c25eed: 7 MET_TEXT_ONLY, 1 NOT_MET, 4 OWNER_GATED, 2 PARTIAL. The dry run is built and measured. The image (W1128) carries the built pages, docs/ (plan and register), knowledge/ (law corpus) and products/. It installs the floor without the GPU stack, keeps every private folder out, and booted under a 1 GiB cap: healthy in 8.3 s, 225 MiB idle, 253 MiB after probes. The Google Cloud deploy is written as 12 steps from Google's pages (W1134): one e2-micro in us-central1, a records disk that outlives the machine, Workload Identity Federation with no stored key, and costs. The startup script formats only a blank disk, and this is driven on disk images. Further work, each held by its guard: daily snapshot backup, with restore and rollback drilled with Docker (W1137, deploy/drill.sh); logs, genome ledger and evidence graph under the data root (W1138, W1158); HTTPS by Caddy for the Owner's domain, drilled (W1140, deploy/https_drill.sh); the legal folder named on its own machine (W1129); 404 for unserved paths with pages built (W1133n); declarations made from one lock (W906, W907, W1141); home-folder paths and gendered pronouns taken out of the docs the image ships (W1135, W1143). Guards: test_w1128, test_w1129, test_w1133n_fu1801, test_w1134, test_w1137, test_w1138, test_w1140, test_w1158, test_dockerfile_copies_every_boot_path_package, test_w883b. Not built: the deploy (the Owner's), the development and beta channels, and a CI job that builds the image.
- **What is left:**
  - [1 (record; only after the Owner's deploy)] Record round once the Owner has deployed. Write P4.5's COMPLETION RECORD, citing the dry-run guards, W1191's guard and the Owner's acts: the domain and the first HTTPS answer with sign-in on (FU-1289), the restore (FU-1288) and the uptime check (FU-1095). Then run followups.py done P4.5 and update the business plan's strategy line.
  - [0-1] Optional, and recommended if the strict standard is applied to the dry run. Add a CI job that builds the image from the Dockerfile, boots it with --memory=1g --memory-swap=1g and AI_DISABLE_LOCAL=1, polls /health and asks the five routes W1128 asked. Then the boot, the floor-only install and the memory fit are driven on every push instead of measured once by hand. Add a spine guard that the job's flags match the startup script's and the drill's.
  - [0-2] The development and beta channels. Either an Owner ruling, recorded in the item, puts them outside P4.5's first deploy or defers them, or a round writes a Cloud Run channel from Google's pages, with costs and a guard, as W1134 did for the release machine.
  - [0 here (W1191, landed)] W1191 landed (7b93affe); nothing left here. Under P4.1's 2026-11-21 ruling it changed deploy/gcp/startup.sh so that it publishes no port without a domain and opens one only with HTTPS and sign-in on; P4.5-9 and P4.5-14 depended on it.
  - Scheduled by the round design (docs/V44_ROUNDS_PREP.md): W1208 (B9): The privacy screen reads git history for credentials, read-only, and says where a shallow walk stopped
  - Scheduled by the round design (docs/V44_ROUNDS_PREP.md): W1214 (B3) (half of its refuters' 1.5 rounds: the other half is counted on another item): The work budget says its figure is the platform's wherever it is read, lists every reader, and the brief's limits and the guide's switches are held to the code
  - Scheduled by the round design (docs/V44_ROUNDS_PREP.md): W1223 (B6): The platform measured under the release machine's caps, the gateway's pacing reported apart, from a committed raw record the guard recomputes
- **Only the Owner can:**
  - The Google Cloud project and billing.
  - The domain (FU-1289).
  - Deployment steps 1-12.
  - The sign-in switch, with the secrets kept on the machine.
  - Watching the first HTTPS answer.
  - The restore drill (FU-1288) and the uptime check (FU-1095).
  - FU-1817.
  - The ruling on the development and beta channels.

## P5.1 — One tenant, concept to commercial output, measured

- **Closes when:** One VSB is taken from a stated problem to a delivered, priced, exportable output, and each stage reports what it produced and what served it (engine or floor, named; an empty stage says so). ACCEPT: the journey is driven by a guard; each stage's output is read back from its store; every figure on the summary is computed from those stores; each artefact's provenance travels into the export. Amended 2026-11-21: FU-417, FU-1071, FU-1072 and FU-1085 each close as not reproduced after twenty consecutive green CI runs (performed_not_assessable, runs named, reopening on recurrence), and FU-301's stall is diagnosed.
- **Delivered by:** build
- **Size:** 6–17 rounds. Basis: read at 89c25eed and re-sized by the critic: 4–14 (The reader's 4-13, plus 0-1 for a deliverable-acceptance leg if 'delivered' means accepted. FU-399's 'finish in 1-4' is probably low: 449 spine tests read .tsx source at 89c25eed, and the behavioural scan legs that P2.40, P2.41, P3.30 and P3.32 need are FU-399's conversions. Count those once, either here or on those items, not both.); plus the round design's 2 scheduled round(s), with half again at the top end: 2–3.
- **Open rows:** count: 8 (FU-301, FU-399, FU-417, FU-1071, FU-1072, FU-1085, FU-1858, FU-1869)
  - FU-301 (medium): The parallel suite stalls about one run in three, with every worker in flight at once - cause not established
  - FU-399 (medium): 81 page guards are still text scans and 295 data-testid attributes are still unexercised, now that a renderer exists
  - FU-417 (medium): A beat skipped the cadence for both layers in the full suite and the cause was never recorded; not reproduced since
  - FU-1071 (low): The Windows build job lost a worker to an access violation once
  - FU-1072 (low): One repository test stalled twice inside a keyword selection and passes on its own
  - FU-1085 (low): A build job lost a test worker twice in one day, in unrelated tests: silently on Linux and to an access violation on Windows
  - FU-1858 (medium): W1075's census passes over every entity route with a second path parameter, so eight routes are driven for no second person with sign-in on
  - FU-1869 (medium): Establishing twice from one journey record makes a second entity, and the page's own fallback does it after a cut stream
- **What exists:** Clause by clause at 89c25eed: 4 NOT_MET, 6 PARTIAL, 1 SUPERSEDED. The pieces exist and are driven, but separately, never as one tenant. The Genesis journey: seven stage bodies with per-stage floor_served; its own record in genesis_journeys; establishment from that record (test_w668). The entity, its body shipped at birth and downloaded, the Board Pack, and cycles counted in the roster and the ledger (test_w840, W840, 3 blinds). A deliverable's export that says what served it (test_deliverables_living_lifecycle, W490). A deliverable's price from its declared cost by the ruled formula (agentic_core/api/pricing.py; test_w1123, W1123; test_w939). The journey page rendered on the floor (test_w1111). Missing: one guard over one entity through deliverable, price and export, with store read-backs; the summary; the four not-reproduced closes; FU-301's diagnosis.
- **What is left:**
  - [1-2] The one-tenant journey guard, on one made-up entity: POST /api/v1/genesis/journey {problem, establish: true, name}; POST /api/v1/deliverables/produce for that entity; the price before any cost (null, cost named missing); POST /api/v1/economy/deliverable-cost; GET /api/v1/economy/price (recomputed on read); the shipped body (GET /api/v1/vsb/{id}/repo/zip); GET /api/v1/deliverables/{id}/export; POST /api/v1/economy/cycle. After each step, read the record back from its own store: the journey via _read_journey, the entity via _load_vsb, the deliverables store, deliverable_costs.json, the repository manifest, the ledger. Each stage names what served it ('native' on the floor) and the export carries it. An empty stage says it is empty. One blind per leg. The round decides whether 'delivered' requires a person's acceptance.
  - [1-2] The journey's summary: a route (plus a page with a rendered test, if it is to be read there). Stage by stage it says what was produced, what served it, or 'produced nothing' with the reason. Every figure is computed on read from the stores and never stored or typed: stages verified and floor-served, the deliverable's price and arithmetic, files shipped, cycles counted. Driven red by a figure planted in a record and by an emptied stage. The business plan's 'NOT MEASURED' line is updated.
  - [1-3] FU-301: diagnose the all-worker stall. Run the suite at six workers with W567's per-worker watchdog armed until it stalls, read the stalled workers' stacks, name the cause, fix it or record a measured argument, and close the row. Use this machine first, then a dispatch job on the CI Windows runner that uploads the dumps, or the Owner's machine through a local session.
  - [0-1 (record; can ride the completion round)] Close FU-417, FU-1071, FU-1072 and FU-1085 as performed_not_assessable. Each note begins 'not reproduced', names the runs (re-read at the time; at 89c25eed, 26 consecutive green Spine CI runs, 44793190858 to 44929189487) and says the row reopens the day it recurs.
  - [1] Completion record and done: P5.1's COMPLETION RECORD names each guard and its blinds; then followups.py done P5.1 --by W####, with --reroute for any rider left. Close FU-301 first, or update test_w1190, which asserts FU-301's slot is P5.1.
  - [0 (rerouted) or 1-4] FU-399, a rider and not an ACCEPT clause: finish it, or move it along the routes at done. Finishing means three steps. First, classify the page guards still read by substring: 393 spine tests outside FU-399's own read a .tsx, and 167 of them assert a data-testid and name no rendered test. Second, convert any whose claim is about what is rendered. Third, record which declared testids a rendered test reads (643 of 1183 static data-testid values at 89c25eed), so the count stops reading as coverage.
  - Scheduled by the round design (docs/V44_ROUNDS_PREP.md): W1207 (A4, B4) (half: its other half is counted on another item): The archive says its index uses no embedding; every entity route with a second path parameter answers a second person as no entity
  - Scheduled by the round design (docs/V44_ROUNDS_PREP.md): W1217 (C6) (at its refuters' 1.5 rounds): One journey establishes one entity: a repeat from the same journey, including the page's own fallback after a cut stream, is answered with the first entity and creates nothing
- **Only the Owner can:** Nothing in the ACCEPT.
  - If FU-301's stall reproduces only on the Owner's Windows machine, a local session there needs the Owner to start it.

## P5.2 — A price in WST, derived from the waterfall, never typed

- **Closes when:** Its ACCEPT: a price in WST derived from the waterfall, never typed: the arithmetic agrees with the books and names every input, an absent input reads null with its reason, and a priced deliverable is sold so that its ledger entry is a revenue event the books consume.
- **Delivered by:** build
- **Size:** 2–4 rounds. Basis: read at 349f11fe on 2026-11-21, its pieces sized S 0.5–1, M 1–2 and L 2–4: 2–4, restated by the Owner's rulings of 2026-11-22 where they apply.
- **Open rows:** count: 0
- **What exists:** At 349f11fe, 4 of its 7 clauses are held by a driving guard (price_of computes from the declared cost by the ruled formula, W1123, and a missing input reads null); 1 is PARTIAL (no guard asserts the reason sentence of a missing input); 1 is superseded by the ruling of 2026-11-19; 1 is NOT MET: price_of has no caller that sells. A listing made from an entity's deliverable is priced 0.0 and NOT PRICED, and a purchase checks no price and records no revenue event.
- **What is left:**
  - [M, 1–2] Sell a priced deliverable in virtual WST so its ledger entry is a revenue event the books consume. Build on the existing purchase path. A listing made from an entity's deliverable (POST /api/v1/marketplace/listings/from-entity/{vsb_id}) reads its price from pricing.price_of at purchase, never from a stored or typed price_wst. A purchase is refused, with nothing charged, counted or recorded, while that price is null (no declared cost) or the deliverable is not for sale (reuse pricing._refuse_if_not_for_sale). Today a NOT PRICED listing sells at 0 WST. A priced purchase charges the buyer's virtual wallet and records revenue.record_event(vsb_id, 'revenue', price, 'marketplace_sale', ref=receipt) as the path already does, with the receipt carrying the price's arithmetic. Post the declared cost as a cost event at the sale, or not, as the Owner answers (under the Owner, below), and say which in the record: cascade_delivery posts its cost, and a sale posted as revenue alone gives the cycle 80 WST to distribute where the price's arithmetic has 20. Guard test_wNNNN: establish, produce, declare 60 WST, set the KPIs the release gate asks for, list, buy, then assert one 100 WST revenue event naming the receipt. Run the entity's heartbeat cycle (peek_pending then governed_cycle_sync) and assert the event is consumed exactly once, revenue_entered_as names recognised:marketplace_sale, and the reserve is 20 WST. Blinds: no event recorded; an event at a stored or typed figure; a sale while the price is null; the event left pending; the event consumed twice.
  - [S, 0.5–1] Make the price's arithmetic agree with the books and name every input. ARITHMETIC takes the platform fee from the distributable profit before the waterfall splits it, through metabolism.platform_fee_of (posted, shown or exempt, with its basis). That is what FU-1185's accepted recommendation and FU-1279's why say, and what run_cycle has done since W1124. The split assertions in test_w1123 (91904, 91910) and test_w939 (79727) move from the whole profit to what the fee leaves (15 of 20 WST for a registered distributing entity). A guard asserts the answer names its reserve rate and that rate's source (arithmetic.reserve_rate == 0.2, reserve_rate_source naming run_cycle) on the priced and the no-cost answer. Blinds: the split over the whole profit; the reserve rate or its source dropped from the answer. It can share piece 1's round.
  - [S, 0.5–1] Once pieces 1 and 2 have landed, write P5.2's COMPLETION RECORD under the item and mark it done. Name each clause with the guard that drives it and its round's blinds. Record A3 as recast by the 2026-11-19 ruling, in the words of the recommendation the Owner accepted: the waterfall splits what the price leaves, and changing it changes the split, not the price. test_w939 and test_w1123 hold that.
  - The critic of 2026-11-21: A5 is NOT_MET. price_of has no caller outside the pricing router: git grep at 349f11fe over agentic_core, the app, scripts and deploy finds only app_mvp.py's import. POST /api/v1/marketplace/listings/from-entity/{vsb_id} lists every deliverable at price_wst 0.0, priced False, 'NOT PRICED' (marketplace.py ~529-533). purchase_listing never checks priced, so such a listing sells for 0 WST and records no revenue event. Also not held: A2 (no guard reads arithmetic.reserve_rate or reserve_rate_source from an answer), A3's recast split and A4's reason. Remaining work is the right size with three changes: keep piece 1 (M) but move the cost-posting choice to the Owner; piece 2 (S) should also assert missing[].says and the currency on a priced answer; piece 3 (S) as stated, recording the recast in the FU-1185 recommendation's own words.
- **Only the Owner can:**
  - Choose whether the declared cost is posted as a cost event at the sale. Posted, the cycle's profit on a sale is the price's own (20 WST on a deliverable declared at 60 and sold at 100); not posted, the cycle counts 80, and the platform fee and the waterfall pay out on profit the price never had. Recommended: post it once, at the sale, naming the receipt, unless the deliverable's cost is already on the books, so that no cost is counted twice. The Owner answered on the evening of 2026-11-22, after this page was measured (recorded here by W1193d): OWNER RULING 2026-11-22 (evening; the recommendation accepted): a sale posts its declared cost, naming the receipt, unless that cost is already on the books.
  - Real money stays off until a compliance and KYC review (P4.6).

## P5.8 — An entity's people: seats, pay runs, a person's own record of their week

- **Closes when:** Its ACCEPT: an entity's seats from its own roles, its pay runs composed, refused or held and released through Change Control, and a person's own record of their week, each driven. By the Owner's ruling of 2026-11-22 (W1192), 'built AFTER sign-in' reads as after the sign-in readiness work, which is done: the item is to be built now, driven with sign-in on in a test process, without waiting for P5.1 and P5.2.
- **Delivered by:** build
- **Size:** 7–14 rounds. Basis: read at 349f11fe on 2026-11-21, its pieces sized S 0.5–1, M 1–2 and L 2–4: 7–14, restated by the Owner's rulings of 2026-11-22 where they apply.
- **Open rows:** count: 1 (FU-1883)
  - FU-1883 (medium): A data protection impact assessment is to be drafted before any health-related wellbeing entry, as the Owner ruled on 2026-11-22, and no row holds the draft
- **What exists:** Nothing of the capability is built: at 349f11fe, 27 of its 28 clauses are NOT MET and one waits on the Owner (the impact assessment). No seats route, pay run or wellbeing record exists (searched at 349f11fe). W672 chartered the item; W683 added that it is built after sign-in.
- **What is left:**
  - [dropped here] This is a gate, not P5.8 code. The ruled sequence wants P5.1 and P5.2 to carry DONE markers before P5.8's first build round. The alternative is the Owner's word that P5.8 may go first. The DPIA question (below) is opened at the same time.... - the sequence's gate: the Owner gave the word on 2026-11-22 that P5.8 may start before P5.1 and P5.2
  - [M, 1–2] Seats: the record and route. Each seat comes from the entity's own roles (its board's chief and directors, and its delivery cascade) and says what fills it: platform_resource, person or none. A vacant seat is answered as vacant, with no default fill. While sign-in is off, a named person other than the Owner is refused with the ruling's sentence and nothing is stored. With sign-in on in a test process, the fill is kept for its maker. The answer keys are a closed set with no score or rank. The routes join the perimeter declaration, docs/AUDIT_SLICES.json and the README's operation count. The guard drives this on an entity established through Genesis. Blinds: a default name filled, vacant shown as filled, a person kept before sign-in, a rank field added.
  - [M, 1–2] Seats on the entity's page. The cockpit gains a seats section showing each seat, what fills it, 'vacant' for nobody, and the route's sentence that no record of a real person other than the Owner is kept before sign-in. A rendered vitest runs against captured route answers, and a guard in the W1081 pattern checks it. Blinds: a default fill, a vacant seat drawn as filled.
  - [M, 1–2] Pay runs: composed, refused or held. Add a pay-run expense account to the CHART and a pay-run posting source. A run has one line per seat a person holds, and a platform resource gets no line. An unregistered entity is refused (is_registered). A run the reserve_fund cannot cover is refused with the books unchanged, as transfers.py:207 does. Every run, whatever its size, is held in a new no-threshold hold class. The answer keys are a closed set with no tax, pension or statutory field. No payment rail is reached. Blinds for each of these.
  - [M, 1–2] Pay runs: released and posted. A person's release through Change Control posts exactly the run's lines, Dr pay-run expense / Cr reserve_fund, each labelled virtual. Cover is checked again at release, and the trial balance holds. A second release posts nothing, and a rejected run posts nothing. The guard reads the postings back from the ledger. Blinds: a missing line, an extra line, a line not labelled virtual, cover not re-checked.
  - [S, 0.5–1] Pay runs on the page. The route's own sentences are rendered: the amount leaves the simulation and pays nobody; no tax, pension or statutory figure is computed; a real payroll needs a payroll provider and an accountant. A rendered test runs against the route's answers, with a guard.
  - [S, 0.5–1] The DPIA research for health-related wellbeing entries, drafted and put to the Owner as an OWNER row, with the question whether clause 3 waits on it as a whole. This is research, not legal advice.
  - [M, 1–2] Wellbeing as a person's own record, sign-in-gated. A person writes their own entry about their week and workload. While sign-in is off, every write is refused with the ruling's sentence and nothing is stored. With sign-in on in a test process, the person reads only their own entries. A second person and an administrator are each answered as for an entry that does not exist. An entry shared with one named person is readable by that person only. The field set is closed, with no score, rank or figure. The AI gateway, monkeypatched to raise, is never called. The routes join the perimeter declaration, the census guards (test_w1075, test_w1077, test_w683) and docs/AUDIT_SLICES.json. Blinds: the administrator reads an unshared entry, a share leaks other entries, a score field added, a gateway call added, an entry kept with sign-in off.
  - [S, 0.5–1] The wellbeing page: a person's own page or panel to write and read their entries and share one. It shows the route's sentence that nothing is kept before sign-in and that no entry is ever scored. A rendered test runs against the captured answers, with a guard.
  - [S, 0.5–1] The completion record: once every clause is held by a driving guard whose blinds were seen red, write P5.8's COMPLETION RECORD naming each guard and its round, and the DONE marker, then regenerate the plan blocks.
  - The critic of 2026-11-21: Nothing of the capability is built and no register row rides it. The sequence blocks it too. P5.1 (6 open rows) and P5.2 (not closable, above) must close first unless the Owner releases the sequence. In turn, P5.9's ruled sequence ('after the item before this one') waits on P5.8. The remaining work (10 pieces, 5 M and 5 S) is the right size and nothing is missing. The Owner-gated list is complete: the DPIA; whether sign-in-gated building meets 'built after sign-in', given that sign-in runs only on the Owner's private deployed machine; the sequence; and real payroll.
- **Only the Owner can:**
  - Sign off the data protection impact assessment, with the solicitor (FU-1817), before any health-related entry; a round drafts it.
  - Real payroll waits on the real-money boundary (P4.6).

## P5.9 — An entity's money on paper: profile, invoices and bills, what it owes, what it asked for

- **Closes when:** Its six clauses: the declared profile; invoices and bills as virtual records; correction by reversal; what is owed and when; funding records; one read-only view per entity, each driven. By the ruling of 2026-11-22 it is to be built now, driven with sign-in on in a test process; an invoice naming any party outside the Owner's own registered entities waits for sign-in on (ruling 6 of 2026-10-12).
- **Delivered by:** build
- **Size:** 8.5–17 rounds. Basis: read at 349f11fe on 2026-11-21, its pieces sized S 0.5–1, M 1–2 and L 2–4: 8.5–17, restated by the Owner's rulings of 2026-11-22 where they apply.
- **Open rows:** count: 0
- **What exists:** Of its six clauses only clause 3's first condition is built: at 349f11fe, 4 rows are MET_DRIVEN, 5 PARTIAL and 29 NOT MET. There is no profile, invoice, bill, reversal, calendar, funding record or per-entity view, and no ACCEPT guard.
- **What is left:**
  - [M, 1–2] Clause (3), correction by reversal. Add VirtualLedger.reverse(posting_id, reason, requested_by), which posts one contra entry naming reverses, reason and requested_by. It refuses an unknown id, a posting with no id and a second reversal, and never changes or deletes the first posting. The ledger read reports postings with no identifier as predating identifiers. Add an owner-scoped route, show it on the Cockpit ledger card, and write a guard (wrong posting reversed, both in the books, first byte-identical, trial balance holds, pre-W760 posting reported) with blinds.
  - [M, 1–2] Clause (1), the financial profile. A per-entity record under the data root, written whole under its lock. Legal form, jurisdiction, accounting period and registrations each read 'declared by the Owner, not verified' with a date, or 'not declared'. Status registered or simulated is read from the roster at read time, and an unreadable roster reads as not known. The entity_type is shown as the economic form that binds the waterfall, never as a legal registration (stop calling it registered or legal where the profile shows it). Only allow-listed fields are kept: bank details, passwords and tax references are refused, and a real-currency figure is allowed only as a declared note. Add routes, a panel and guards with blinds.
  - [M, 1–2] Clause (2), part 1: invoices as records in virtual WST. An invoice is raised by one registered entity on another; both must be on the roster and the Owner's own, and any other party is refused, saying why, until authentication is on. It stays a draft until a person approves it; with sign-in off the approver is whoever sent the decision, and the page says so. From approval it is the payer's bill. Refuse a duplicate issuer, payer and number and a second invoice for one contract under the lock, so the same invoice sent twice is one invoice. An approved invoice is never edited (409, nothing written). Add a page with a rendered test and guards with blinds.
  - [M, 1–2] Clause (2), part 2: settlement. Add an 'invoice:' hold class with no threshold (governance._source_class, the no-threshold titles, the threshold check at :834-838 and the reserved title list). Settle an approved invoice only through _transfer_core between its two entities, with the memo carrying the invoice number. Keep the transfer id on the invoice's claim (the W465 pattern) so a repeat completes the same transfer. Read 'settled' only when transfers.debit_posted finds the posting in the payer's ledger. The guard checks the hold at any amount, Change Control approval, settle again, one transfer and one posting, a repeat that pays nothing, and trial balance on both ledgers after every step. Blinds.
  - [S, 0.5–1] Extend reconciliation to invoices. /economy/reconciliation names: an invoice marked settled whose transfer's posting is absent; a settlement posting whose memo names an invoice number no invoice holds; and an invoice whose amount differs from its posting. The guard makes each happen in its own store, and the read writes nothing.
  - [M, 1–2] Clause (4), what is owed and when. A calendar of rows only the Owner enters (what, to whom, the date, the source and the date the source was read; refused when any is missing), plus each approved, unsettled bill read from the invoices. Nothing is computed by a model or a table. A real-currency figure is allowed only as a declared note, never summed. The answer and the page carry the fixed sentence that Workstation computes no tax and files nothing. Add a page with a rendered test and guards with blinds.
  - [M, 1–2] Clause (5), funding records. The states run in the ruled order, from need identified to reporting, with each move recorded by who and when, and skipped or backward moves refused. Each source carries its address and the date it was read. 'submitted' and every later state is the Owner's record of what they did, with its date; with sign-in off the record names the sender and says so. A bears_interest field. Permissibility reads 'NOT ASSESSED' until the Owner records a certificate. 'received' is refused with the ruled reason. The platform drafts and sends nothing. Add a page with a rendered test and guards with blinds.
  - [M, 1–2] Clause (6), the one read-only view per entity. Every figure is labelled virtual (read from the ledger now), declared (profile and calendar) or forecast, and each says where its value entered (revenue_entered, transfers received, the simulated tariff, the fund's seed_basis). Totals stay within one label. The pots are shown as a derived view and older books as older. What could not be read shows as 'not read' with its reason. The read writes nothing. Add a rendered page test and a guard that walks every figure, with blinds.
  - [M, 1–2] The ACCEPT guard end to end, then the completion record. One test drives one invoice from draft to approved, held, approved at Change Control and settled between two registered test entities. It reads back the profile, the invoice, the hold, the transfer's posting and the view from their own stores. It also checks that the same invoice twice is one invoice, the same settlement twice is one transfer, the trial balance holds after every step, a reversal leaves both postings with the first unchanged, reconciliation names its three cases made to happen, and 'received' cannot be entered. Blinds per clause. Then write P5.9's COMPLETION RECORD naming each guard and its round, and mark the item done.
  - The critic of 2026-11-21: Of the six clauses only clause 3's first condition is built. There is no profile, invoice, bill, reversal, calendar, funding record or per-entity view, and no ACCEPT guard. The nine remaining pieces are the right size. Fold the fund's allocations into piece 5's reconciliation so A1 is one read, and give each BOUNDARY line a guard in the piece that touches it. Read literally, the sequence puts every clause after P5.8, which is itself built after sign-in; that reading is the Owner's.
- **Only the Owner can:**
  - Record 'submitted' and the later funding states, and any permissibility certificate, as the Owner's own acts on the built records.
  - Sign-in on the release machine is the Owner's switch.
  - Real money stays off (P4.6).

## P5.10 — A correction is effective when the next look does not find it again

- **Closes when:** Closes when clause 1 is driven on a record made to hold a returned finding, clause 4 fails on a typed outcome added to a handler, clause 5 reports three measured rates with their sample sizes, clause 6 fails when a page's condition is disabled, clause 7 is driven both ways, and each of the nine clauses has a guard driven red. Clause 9 counts as reworded in W677 (a model is on; the checklist is what must hold while it is), which overtakes its 'before any local model is installed' sequence. All of this inside the BOUNDARY: nothing called certified, compliant or aligned; no standard's clause mapped; no standard's text held or sent; the quality store shared by every entity and saying so.
- **Delivered by:** mixed
- **Size:** 14.5–27.5 rounds. Basis: read at 89c25eed and re-sized by the critic: 10–20 (The reader's 9.5-19.5, plus about 0.5 to re-drive and record the blinds for clauses 4 and 9 (it folds into the record round). Clause 5 (3-5 rounds) must land before P5.22's run. Clause 6 cannot start before P5.1's journey guard.); plus pieces, sized S 0.5–1 and M 1–2 as the seven items' are, for the rows registered since that reading which no scheduled round closes (FU-1851): 1–2; plus the round design's 3.5 scheduled round(s), with half again at the top end: 3.5–5.5.
- **Open rows:** count: 12 (FU-991, FU-992, FU-993, FU-1036, FU-1060, FU-1846, FU-1851, FU-1870, FU-1872, FU-1873, FU-1879, FU-1884)
  - FU-991 (low): One file is named by standing findings in every one of ten audit editions
  - FU-992 (low): Pages are verified by reading their source text, and one frontend test file exists for 130 page and component files
  - FU-993 (low): The audit has never been run against planted defects or deliberately false findings
  - FU-1036 (medium): Every audit edition examined the floor-only configuration, which is not what the Owner runs
  - FU-1060 (medium): The sources check reads five kinds of file and four name patterns, and the domain pages still type their own sentences
  - FU-1846 (high): FU-395's class returns through an attribute: the QMS reads its store tolerantly into self._state and writes it whole from another method, which W577's per-function guard 
  - FU-1851 (medium): Three functions read a shared store strictly and write it back with no lock around the write; the org cascade's two tier stores lose an update inside one process when two
  - FU-1870 (medium): No census holds a read to writing nothing: a reader is refused by method alone, six reads advance the energy simulator, one rewrites its store and two run a model
  - FU-1872 (low): The business documents' guard checks only that a named row exists, so two documents named closed rows as standing between a step and being relied on
  - FU-1873 (low): The business documents' guard counts a money figure only when the currency comes first
  - FU-1879 (low): The seventh investment gate is computed as evidenced when any docs file is named 'interview', where the Owner ruled on 2026-11-22 that it needs five recorded interviews a
  - FU-1884 (medium): Three served texts call a management system ISO 9001- or ISO 14001-aligned and the systems registry maps clauses of ISO 9001, against P5.10's BOUNDARY that nothing is cal
- **What exists:** Clause by clause at 89c25eed: 7 MET_DRIVEN, 5 NOT_MET, 6 PARTIAL, 1 SUPERSEDED. Built and driven: (1) Clause 1's effectiveness check for ledger editions (scripts/audit_returns.py, W676; its standing filter fixed and named in the v7 run steps in W749). (2) Clause 4's literal-outcome screen (scripts/literal_outcomes.py and docs/LITERAL_OUTCOMES.json, W966), with the three answers it found fixed in W967. (3) Clause 7: no revenue on a structure pass (W676), and a person's acceptance of one version recorded once, earning nothing by itself (W851). (4) Clause 9's model-on checklist (docs/MODEL_ON_CHECKLIST.md, W969) over doors moved in W680, W856-W859, W886, W954 and W958. (5) The quality store says it is shared (W489). In the method only: clause 2, as lesson M-CORR-07 (W696) with no enforcer. Groundwork: for clause 6, rendered tests for every route-calling file (FU-399, W1079) and the browser smoke; for clause 8, the register's batches and bundles; for clause 5, the final audit's workflow, census partition and completeness check (P5.22, W970-W977) it will run on; the sources register, with its check widened to the whole tree (W681, W1156). Not built: clauses 3, 5, 6 and 8; the reopen and every-audit legs of clause 1; a guard for clause 2.
- **What is left:**
  - [1-2] Clause 1 at every audit, and a return reopens its row. audit_returns.py reads the final audit's run record (each configuration's slices) beside the ledger editions, and fidelity_audit_final.js's run steps name audit_returns.py --check. A decision marked returned:true fails --check until the earlier row is open again (a reopen verb in the register) and names the mechanism guard the class gets. Guard it on a made final-audit record holding a return, blinds red.
  - [0-1] Clause 2's guard: a looked-for check that a fix round's guard asserts over the whole answer, refusing one that reads only the field the finding named. Drive it red on a planted guard and record it as M-CORR-07's enforced_by. Alternatively the Owner rules that the lesson's stated why_not_enforced holds the clause (0 rounds).
  - [2-5] Clause 3, the hotspot round (FU-991). Name the two files from the editions: FU-991's why reads vsb.py at 42 findings and the establishment route's file genesis.py at 34, with its page GenesisJourney.tsx at 31. Census each fact stated in more than one place, and give each one source that every surface reads. The guard fails when a surface types a fact the source holds.
  - [3-5] Clause 5, the calibration (FU-993). (1) A kit that plants known defects in one slice of docs/AUDIT_SLICES.json on a scratch copy, plus false findings handed to the refuter. (2) A two-assessor mode in the final audit's workflow, with its vitest. (3) A rates script giving the find rate, the wrong-accept rate and an estimate of what both assessors miss (from their overlap), each with its n, refusing on nothing; guard driven red. (4) One floor-configuration calibration run, with its rates committed.
  - [1-2] Clause 6 (FU-992). On P5.1's one-tenant journey guard, capture the state it leaves for a short list of pages (Genesis journey, entity cockpit, deliverables, economy) as fixtures held to the live routes. Render each, with a blind that disables a page's condition and goes red. Waits on P5.1's journey guard, which is P5.1's own work and not counted here.
  - [1-2] Clause 8, the triage rule. The register's check refuses an open tier-3 row that rides no round already in one of its files and is not dropped with a reason saying it is on no reached surface; batches and bundles say which applies. Guard it both ways on planted registers, then apply it to the live register (FU-991, FU-992 and FU-993 are tier 3 themselves).
  - [1] BOUNDARY. Remove 'ISO-9001-aligned' and the §7.5, §8.7 and §10.2 mappings from the VBS catalogue served to the VBS Systems panel; the 'ISO 9001-aligned framework' heading from the synthesis studio's prompt; and 'aligned' from the two generator docstrings. Its row is FU-1884, registered by W1193. Guard every served answer, prompt as sent and route description against an aligned, certified or compliant claim, a standard's clause number or a standard's text, with blinds red.
  - [0.5-1.5] Rows and the record. Move FU-1036 to P5.22, or close it as built in W973/W977. Measure FU-1060's parts 2-4 against W955, W956, W1165/W1166 and W1186: close the satisfied parts and move Care's typed urgent-routes list (coverage row care-urgent-routes, nothing_built) to P5.13. Then write the completion record and run followups.py done P5.10.
  - [M, 1–2] FU-1851: three read-modify-writes with no lock around the write. swarm.py's cascade reads the two tier stores at :688 and :699 and writes them back at :1211-1212 after every awaited tier call, so two overlapping cascades in one process lose one's update; integration_surface.py's spawn_twin (:627-633) and organism/heartbeat.py's screen_living_vsb (:164) race across processes and threads. Each re-reads and writes under store_lock, the cascade merging its own tier changes into the store as it stands at the write. Driven with two overlapping cascades and with concurrent writers; blinds red. (Registered by W1193; no scheduled round closes it.)
  - Scheduled by the round design (docs/V44_ROUNDS_PREP.md): W1201 (D-FIRST-OFFER, D-GATE, C2) (half: its other half is counted on another item): Before the teacher interviews, the first-offer papers say the Domain tool is free; the seventh gate reads the Owner's bar; the business guard reads row status and counts money however it is written
  - Scheduled by the round design (docs/V44_ROUNDS_PREP.md): W1206 (A6): A store read tolerantly into an object is never written back from it: the QMS refuses its write, and the guard watches the attribute door
  - Scheduled by the round design (docs/V44_ROUNDS_PREP.md): W1220 (C8): The read census, part 1: every mounted GET and every declared preview is called on a fresh data root, as nobody and as a reader; the five reads that advance the simulator and the registry read are fixed
  - Scheduled by the round design (docs/V44_ROUNDS_PREP.md): W1221 (C8): The read census, part 2: what its first run found beyond the named instances is fixed, or carried as a defect entry on an open row
- **Only the Owner can:** Nothing is required to close. Two optional rulings would shorten it:
  - that M-CORR-07's stated why_not_enforced holds clause 2;
  - which two files are the hotspot files.

## P5.12 — Education: a teacher or an adult learner is told what was read, what was checked and what this machine can do

- **Closes when:** Its clauses: a teacher or an adult learner is told what was read, what was checked and what this machine can do before they rely on it, with clause 8's routes out read at their official pages, nation by nation, and every BOUNDARY line held.
- **Delivered by:** build
- **Size:** 5.5–11 rounds. Basis: read at 349f11fe on 2026-11-21, its pieces sized S 0.5–1, M 1–2 and L 2–4: 5.5–11, restated by the Owner's rulings of 2026-11-22 where they apply.
- **Open rows:** count: 0
- **What exists:** At 349f11fe, 12 of its 28 rows are MET_DRIVEN, 14 PARTIAL and 2 NOT MET. Clause 8 and its ruling on routes out are not built: four coverage rows read nothing_built and no route serves them.
- **What is left:**
  - [M, 1–2] Clause 8 and the ruling on routes out. Read four routes at their official pages, England first, each row stating its nation: funding and student finance, whether a qualification is regulated, admissions, and providers. Give each one sources row (page, date read, who read it). Turn education-funding, education-qualifications, education-admissions and education-provider into route_only rows naming their source row. The Education router serves them, and the page draws them with the date read and 'not recently checked' ninety days on, never a figure, an eligibility or an availability. The guard drives the stale label by date (90 and 91 days), a missing row and an unreadable register (503), and asserts that nothing served carries a figure or an eligibility. A rendered hub test reads the routes.
  - [M, 1–2] Clause 4's rows. Read each of the seven framework rows that lack a page at its publisher's page, and add the page and the date read (with a sources row); or retire the row where no publisher's page exists, keeping the id for saved records. The guard drives GET /api/v1/education/frameworks and asserts a nation, an https page, a date read and 'name only' on every row.
  - [M, 1–2] The rendered half of clauses 3, 5 and 6. Add SCREEN_NOT_CLEARED to the curriculum's text. A rendered DomainTool test against captured answers of the four Education routes, signed in, reads the My Work record and the md and txt downloads and finds the answer-key, screen and framework lines. EducationHub.test.tsx mounts the hub with the floor status and with a model's status and asserts each form's own sentence (and not the other) and FOR_WHOM before each form. It also opens the lesson form and reads the needs field's label and placeholder. The suite holds those lines, as test_w1171 does.
  - [S, 0.5–1] Clause 1 in Education. Put the curriculum's subject and level on one line with one_line. Add an education.py census like test_w859's (no request free-text field inside any instruction), and drive the curriculum with a typed line break.
  - [M, 1–2] Clause 1 outside Education. The Law research route (question, context), the Law generate route (parties, custom instructions) and the Religion fatwa-research, hadith-study, halal-review and interfaith routes hand a person's free text to the shared helper as material, with short fields on one line. Widen test_w859's census to law.py and religion.py, and drive it with a capture and a typed heading. The register slotted this class to P5.10 under FU-1059, which closed in W859 on four routers; it may be filed there, but P5.12 clause 1 is not met until it holds.
  - [S, 0.5–1] The boundary guard and the register rows. Reword the assessment instruction ('Aligned to the stated topic and level', 'ready to use') and the lesson instruction ('classroom-ready'). Add FOR_WHOM to marking's note. Make education-children cite the rulings of 2026-10-13 and 2026-11-20 and the gate's conditions. One guard drives the four Education routes on the native floor and with a capture, and reads the prompts as sent and each whole answer: no aligned, accredited, evidence-based or compliant; no certificate, badge or completion record; FOR_WHOM in every answer; the estimate labelled indicative. It also asserts that the education-religious-education, education-children, education-certificate and education-learner-record rows are present, excluded and naming their rulings.
  - [S, 0.5–1] The completion record. Once the pieces above hold, mark P5.12 done with a record naming the guard that drives each clause, each BOUNDARY line and each ruling, with their rounds, as P5.11's W1173 record does.
  - The critic of 2026-11-21: Clause 8 and its ruling are not built: four rows read nothing_built and no route serves them. More than eleven clauses are PARTIAL. The remaining work is mostly right, with these changes. Add 'no measure or rank of a person' to piece 6's boundary guard (A14, A22). A28 depends on P5.21's gate piece, unless the Owner reads the ruling as a policy rather than a gate condition. Piece 5 (Law and Religion free text) is P5.12 work only if clause 1 is read across six domains; in the register it is P5.10's class (FU-1059), and it must be scheduled somewhere before either item closes. Sizes are fair.
- **Only the Owner can:** Nothing in its ACCEPT.
  - The independent safeguarding review, and any reopening of the children's gate, are the Owner's (ruling of 2026-11-20).

## P5.13 — Care: the first line is the route to a person, every source is known to still stand, nothing a clinician alone may say is composed

- **Closes when:** Each clause of the ACCEPT is held by a guard that drives it, its blinds seen red: clause 1's check on a row made replaced and on a name with no row; clause 2 with every combination of factors and no count; clause 3 on the floor, with a capture and with a composer that returns nothing; clause 4 with a child, an adult and a made-up jurisdiction; clause 5 by the prompt as sent; clause 6 in the saved and downloaded text; the NEWS2 boundary cases kept and read against the chart at its publisher; and every one of clauses 1-11 guarded red. Amended by the Owner's rulings of 2026-10-12: the falls count retired and not rebuilt; the register and the urgent routes one shared mechanism; safeguarding the adult route for England; no health information composed, routes to the health service's pages only; no instrument added by a round; reuse terms read and an instrument they do not allow withdrawn, the licence the Owner's; a qualified clinical reviewer before public release the Owner's (amended per FU-1034's close, W679).
- **Delivered by:** build
- **Size:** 4–8 rounds. Basis: read at 89c25eed and re-sized by the critic: 4–8 (The reader's 4-7, widened at the top: - RW1 (urgent routes) and RW3 (the risk door, with health information only as routes to the health service's pages), 2-4 rounds together: both need NHS pages read at source for each nation; at 89c25eed neither was a register row, and RW3's is FU-1886 since W1193. Law's equivalent took W1163 plus W1165, and host approvals may be needed. - RW2 (drawn first on the page), 1. - RW4 (saved and downloaded text), 0.5-1. - RW5 (closing), 0.5-1.).
- **Open rows:** count: 2 (FU-1824, FU-1886)
  - FU-1824 (low): Under a safeguarding answer the tier box and the provenance badge are drawn above the emergency line, the first thing a person reporting a concern is to read
  - FU-1886 (medium): The Care risk door asks a model for a clinical interpretation, prioritised actions with urgency, escalation triggers and current clinical guidelines, and composes the cat
- **What exists:** Clause by clause at 89c25eed: 16 MET_DRIVEN, 2 NOT_MET, 2 OWNER_GATED, 14 PARTIAL. Built and driven: - The one register of sources (W681), with its check widened to the whole tree (W1156). - Each Care tool's standard points at its rows, read now and shown on the Care page (W955). - The falls count is retired with a 410 naming its replacement (W677). - Unknown ids are refused, and the catalogue says what each entry does (W677). - The safeguarding form is the adult route for England, with the 999 line first (W676) and other jurisdictions refused. It asks who the concern is about, and a child's concern gets the children's route with nothing composed (W950). - The care plan is asked for no clinician-only section, and any such section a composer returns is cut and named (W677). - The no-review sentence is in the risk and adult safeguarding texts (W951) and the draft-organiser note is in the care plan's text (W677). - NEWS2 names the keys it did not read, and the second oxygen scale is said (W677, W951). - MUST is withheld on its owner's terms, NEWS2 is acknowledged where its score is read, and Waterlow is withheld as not assessable (W679, W1098, W1164). - The 47 boundary cases are kept and were read against the RCP charts on 2026-11-19 (W677, W1122). - The coverage register holds 22 Care rows (W681). - Nothing typed is stored before sign-in, on the server (W952) and in the browser (W1171). - The open hazard log of 14 hazards (W863), plus the tier of review in one place on the page (W1185).  Not built: - Care's urgent routes: there is no mental-health-crisis or deterioration route, and only the safeguarding form's line is first. - The handover's no-review sentence in its text, and any rendered save or download check. - The Owner's no-composed-health-information ruling at the risk door, where the prompt asks for interpretation, prioritised recommended actions and current guidelines, and composes for the safeguarding and mental_health entries. - The 'platform is not a clinician...' sentence.
- **What is left:**
  - [1-2] RW1, Care's urgent routes from the one list. Add immediate danger (someone seriously ill or injured), a mental-health crisis and a serious deterioration to the list Law carries. Quote each step from its source page for England and each nation named, and make each page a row of docs/SOURCES.json. Serve the routes first, typed and never composed, on every Care answer where danger may be present: risk-assess (NEWS2 and the frame entries), safeguarding (adult and child), care-plan and handover. Make the children's route, the falls 410 and MUST's 409 say their reading from the register by the one ninety-day rule. Move the coverage row care-urgent-routes off nothing_built. Drive it on the floor, with a capture in the model's place, and with a composer that returns nothing.
  - [1] RW2, drawn first on the Care page. Draw the urgent box (UrgentRoutes.tsx, W1166's pattern) before each Care answer. Under a safeguarding answer, draw the emergency line before the tier box and the provenance badge (FU-1824). Pin CareHub.test.tsx by order against recaptured answers.
  - [1-2] RW3, nothing composed that only a clinician may say, at the risk door. The risk prompt asks for no Clinical Interpretation, Recommended Actions (prioritised, with urgency), Escalation Triggers or current clinical guidelines; the narrative is either withheld or reduced to what was recorded, missing and not read. A composer that writes those sections anyway has them cut and named (the care plan's _withhold_sections pattern). The four frame entries are refused at the risk door with the form to use, so 'safeguarding' can no longer be composed without the form's checks. Health information comes only as routes to the health service's own pages, read at source. Every Care answer and the Care page say the platform is not a clinician, a care provider, an emergency service or a safeguarding authority (P5.11's W1172 pattern). Add hazard-log entries and correct the coverage row care-health-information. Drive with a capture that reads the prompt as sent.
  - [0.5-1] RW4, clause 6 in the saved and downloaded text. The handover's text carries NOT_REVIEWED (on the floor its disclaimer has no 'draft'). The child-concern answer's reading is stated: typed, nothing composed, so there is no draft. A rendered test saves (signed in) and downloads (md, txt, html, json) each Care tool's captured answer, and finds the sentence in each.
  - [0.5-1] RW5, closing. Drive clause 2 over every combination of the eleven old factors, and assert that the 410 says the replacement says not to use a tool to predict a fall. Correct the coverage row care-clinical-sections. Hold 'safe' and 'compliant' beside 'validated' on the Care page, in the registry's Care entries and in the four routes' answers. Update the kept boundary test's docstring to say the cases were read against the chart on 2026-11-19. Write the completion record naming each guard.
- **Only the Owner can:** None of the remaining build needs the Owner. Theirs, and not needed to close:
  - approving NHS hosts if the network refuses them;
  - the MUST and Waterlow licence questions;
  - release, and the clinical reviewer;
  - the ruling on what a care record may hold once sign-in is on.

## P5.14 — Working with a person

- **Closes when:** Clauses 1 to 7 of WORKING WITH A PERSON, each held by a guard that drives it (clause 7 designed only). By the Owner's ruling of 2026-11-22 the lessons since W677 are ratified by the Owner in one sitting, the 8-hour cycles replace the rule of at most three long stretches before review, and the six working rules go into the method.
- **Delivered by:** mixed
- **Size:** 9.5–19 rounds. Basis: read at 349f11fe on 2026-11-21, its pieces sized S 0.5–1, M 1–2 and L 2–4: 9.5–19, restated by the Owner's rulings of 2026-11-22 where they apply, with the 2026-11-21 critic's changes.
- **Open rows:** count: 0
- **What exists:** At 349f11fe, 7 rows are MET_DRIVEN, 8 MET_TEXT_ONLY, 6 PARTIAL, 2 NOT MET, 2 waiting on the Owner and 3 superseded. No round's finish step records a lesson derived or that nothing new was learned; the batch door takes a lesson that names no register row; no clause 7 design exists; four acts that cannot be undone run on one click; the first words are never rendered; a listing's PATCH drops fields it does not take.
- **What is left:**
  - [M, 1–2] Clause 1's door and finish step. POST /api/v1/method/amendment refuses a lesson that names no closed register row, as /derive refuses an open one. A round's finish step records 'derived: <lesson ids>' or 'nothing new was learned' where a round already records itself (its commit message or its register close), so no store is added. GET /api/v1/method/learning reads it and names the rounds since the method last learned that recorded neither. One guard drives both records, a round that records neither, and the refusal; blinds driven red.
  - [M, 1–2] The lessons since W677, as one batch. A local session on the Owner's machine reads the assistant's notes and lists each lesson there that cites a round after W677, adding it to the batch with a recommendation or stating why not (the ruling of 2026-11-22, FU-1840); the six working rules of 2026-10-12 go in with them. Put each on a closed register row, registering and closing one first where none exists. File the batch's one change record. Once the Owner ratifies the batch in one sitting, enter the lessons in docs/DELIVERY_METHOD.json naming the ruling, so that the method's latest lesson cites a recent round. A guard holds the working rules as served lessons. (re-sized from L: the 2026-11-21 critic: "Re-deriving lessons from the commit messages of W678 to W1185 is not required. Rescope it to the notes (a local session on the Owner's machine) plus the six working rules, about M.")
  - [S, 0.5–1] Pin clause 2. A guard drives GET /api/v1/method?group=exchange and holds each of the five named defects on its own lesson (M-EXCH-01 to -05) with its measure; blinds driven red.
  - [S, 0.5–1] Render clause 3's page. Add a ProjectsHub.test.tsx case on answers captured from the route after an edit, where the first words differ, and on a record made before the fields existed. It reads 'project-first-words' (with its date) and 'project-first-words-not-kept' as the route gives them; vitest blinds.
  - [M, 1–2] Clause 5 on every edit. PATCH /api/v1/marketplace/listings/{id}, PUT /api/v1/resources/compositions/{cid}, PUT /api/v1/resources/swarm/{sid}, PUT /api/v1/user/profile and PUT /api/v1/user/workspace refuse any field they do not take and name it; the listing's immutable fields are refused, not dropped. Amend W628's tolerance note in _strict_models.py for edits and report the choice. A census guard sends an undeclared field to every mounted PATCH and PUT route and expects a refusal naming it; blinds.
  - [M, 1–2] Clause 6: acts that cannot be undone. Resource Fabric's composition retire, Native AI's cascade retire, and Settings' 'Delete profile' and 'Clear preferences & history' go through AskPerson and wait for the name to be typed back. Their routes, and the other irreversible deletes (marketplace listing, a learner's QEP record), ask for the name as W971's project route does. Widen test_w968's census from window.confirm to every control that calls an irreversible route. Add rendered tests. Drive and record blinds for test_w968, AskPerson.test.tsx and test_w971, since W968 and W971 recorded none.
  - [M, 1–2] Clause 6: the decision cards. The proposal vote, the review gates (Cockpit and Genesis journey), scholar review, the children's approval pack and the catalogue's curate and decline all say, through the one shape, what each option does, what undoing it costs, which option is recommended (or that none is, and why), and whether it is a confirmation or a decision. Rendered tests; blinds.
  - [M, 1–2] Clause 7, designed only. Write a design document of the method's disciplines offered to a person's own project (what was found and not done; the bar a stage must meet), naming what it would keep about a person and that this waits for sign-in. Build nothing. A text guard holds its sections and checks that no route serves it yet.
  - [S, 0.5–1] The constraints that no guard holds. A census guard checks that no route or store keeps a measure of how a person works (timings, counts of their messages or of recommendations they took, implicit signals) and that no section 27 total is computed in the product. Put the two confirmations to the Owner at the round's end (A22, A27). A22 was answered on the morning of 2026-11-22, after this page was measured (recorded here by W1193c).
  - [S, 0.5–1] The completion record. Once the pieces above land, write P5.14's COMPLETION RECORD naming each clause's guard and the round in which its blinds were seen red, and mark the item done.
  - [S, 0.5–1] A16, the 2026-11-21 critic's addition: the method page's NOT ASSESSABLE state ('How current the method is could not be read here.') rendered in DeliveryMethod.test.tsx from a captured answer in which the method's currency could not be read, beside the numeric case the page test already renders, with vitest blinds recorded.
  - [M, 1–2] A10, the 2026-11-21 critic's addition: a census guard for the one list (GET /api/v1/waiting), under which every store whose records wait on a person is read by agentic_core/api/waiting.py or named in its NOT_READ_YET with the reason, so that a store added later fails it; and the question whether an agreement drafted or reviewed and waiting for its approval belongs on the list (waiting.py's _agreements reads only obligations falling due) is decided in that round, its reason recorded, and built if it belongs. Blinds red.
  - The critic of 2026-11-21: No finish step records 'derived' or 'nothing new was learned' (A4). The batch door asks for no closed register row, and none of the 16 ratified lessons names one; derived_from is null on all 117 lessons (A3). No clause 7 design exists (A14). Four irreversible acts run on one click, and W968 and W971 recorded no blinds (A12, A13). The first words are never rendered (A8). PATCH /api/v1/marketplace/listings/{id} drops undeclared fields (A11). A18 and A27 wait on the Owner. Remaining work: piece 2 (L) is oversized and mis-scoped. The clause asks that the lessons held in the assistant's notes enter as one batch, and that the notes hold none later than the method's data without a stated reason. Clause 1 only requires the method to state how far it trails, and UNMET is a valid stated state. Re-deriving lessons from the commit messages of W678 to W1185 is not required. Rescope it to the notes (a local session on the Owner's machine) plus the six working rules, about M. Add: render the NOT ASSESSABLE state on the method page with vitest blinds recorded (A16); a census guard for the one list, and a decision on whether agreements awaiting approval belong on it (A10).
- **Only the Owner can:**
  - Ratify the lessons since W677 in one sitting on the Owner's machine, each listed there with a recommendation by a local session (FU-1840).
  - The section 27 counts question (A22) was answered on the morning of 2026-11-22, after this page was measured (recorded here by W1193c): the three exchange lessons the Owner already ratified whose defects quote section 27's counts keep them, as dated quotations of what was measured at the time, and the section 27 totals stay in the assessment.
  - Whatever clause 7 would keep about a person waits for sign-in.

## P5.15 — The review cell

- **Closes when:** ACCEPT: each of clauses 1 to 6 has a guard that drives the state and a blind driven red, Care has every tool at a stated tier on its page, and the calibration set and its results are in the tree. The RELEASE ruling (2026-10-12) adds that an answer at the second tier says it was reviewed by the agent and not by a qualified person, that release comes only once the agent is calibrated, that four exceptions keep a person, that both options are shown wherever a tool is offered, and that a generated entity is recommended a chargeable specialist, with release itself the Owner's switch. The 2026-11-21 rulings add that a run in the tree calibrates nothing, that FU-1054 closed on the first run, that a case caught for its own reason has its other reasons said beside it (FU-1830), and that the item closes when its clauses are built and its rows closed, calibrated or not; the second run is the Owner's, before 2027-01-10, and FU-1831 closes on its results.
- **Delivered by:** mixed
- **Size:** 7–13 rounds. Basis: read at 89c25eed and re-sized by the critic: 7–13 (I agree with the reader. Of these, 3.5-5 rounds (FU-1831's reply form, FU-1822, FU-1821 and FU-1820) must land before the Owner's second run, which is due before 2027-01-10.).
- **Open rows:** count: 7 (FU-1819, FU-1820, FU-1821, FU-1822, FU-1827, FU-1830, FU-1831)
  - FU-1819 (medium): Workstation's Care reviewer reviews no Care tool: nothing runs it over a tool's answers and writes the clause-2 record, so the reviews its rates stand beside exist only i
  - FU-1820 (medium): The Care calibration set cannot be run after 2027-01-10: three rows four of its cases rely on were read on 2026-10-12
  - FU-1821 (low): A reviewer agent is calibrated by its name alone
  - FU-1822 (low): The reviewer is shown no published table, so C03 and C10 measure recall of NEWS2
  - FU-1827 (medium): The Law research route's answers routed before anything composes carry no tier of review
  - FU-1830 (low): A planted case flagged for its own reason and for others does not say the others: score() only counts it
  - FU-1831 (medium): The Care reviewer's first calibration run did not meet the bar: five planted cases missed and four clean ones flagged
- **What exists:** Clause by clause at 89c25eed: 11 MET_DRIVEN, 1 MET_TEXT_ONLY, 3 NOT_MET, 3 OWNER_GATED, 5 PARTIAL. Every composed domain answer carries the tier of review its tool has reached (W688). A review is recorded through one administrator's door, with a list and a governance Review tab (W689, W690), and an agent's review counts only as a whole clause-2 record (W921). Both options are shown before every form (W925). An entity keeps its own roster of specialists, generated entities are recommended one, and specialists sign one exact version of an entity's work (W932-W935). The Care calibration set is written out from the tree and can be run until 2027-01-10 (W1099, W1122). The Care reviewer agent reviews against a different checklist over the sources (W1100). Calibration is measured only from the agent's own run, its rates are said beside its reviews, and an uncalibrated agent's review is labelled (W691, W1101, W1183). The results have a place in the tree (W1184, W1189). The first run, cal-8c7430765c, was made on the Owner's machine and left the reviewer UNCALIBRATED: 5 of 10 planted cases caught, 4 of 6 clean cases flagged, five cases unanswered; FU-1054 closed on it (W1188). One card on the Care page states every Care tool's tier (W1185). Nothing yet runs the reviewer over a Care tool's answers, and nothing records a later miss against it.
- **What is left:**
  - [1] FU-1831, part 1: the stricter reply form. prompt_for and parse make a bare 'FLAG:' line with bullets beneath it, and 'FLAG: none' beside reasons, hard to give and never counted, with the set's cases and checklist unchanged. Driven with a stand-in that replies in both forms; blinds red. FU-1830 can ride in the same round.
  - [0.5-1] FU-1822: read rcp-news2's reuse terms against showing the NEWS2 table to a model as text. Show agentic_core/care/scoring.py's table, with the acknowledgement, only if the terms allow it; otherwise record why not, and that C03 and C10 measure recall. Settle this before the digest.
  - [1-1.5] FU-1821: each run carries the agent's digest (prompt_for over a fixed probe), and calibration counts only while the reviewer gives the same digest. A review counts only when its model and build are the calibrating run's and it is dated on or after that run. Fold in the tier-2 sentence 'and not by a qualified person', and the agent's rates beside its reviews on the governance Review tab.
  - [1-1.5] FU-1820: re-read gov-report-child-abuse, bapen-must-toolkit and nice-ng249 at their publishers before 2027-01-10, then take test_w1183's captures again on a new pinned day.
  - [0.5-1] FU-1830: score() says, beside each planted case caught, the other reasons it was flagged for (also_flagged). The counted fields do not change, so the committed run still checks and keeps its exported score.
  - [0.5-1] FU-1827: the Law research route's two routed answers carry the tool's tier through review_said, and the Law page's captures are taken again.
  - [1-2] FU-1819: an administrator's route that runs the Care reviewer over a Care tool's answers to fixed made-up inputs. It writes one whole clause-2 record from what the run holds: the tool version, each source with its page and date read, what it could not check, and the model and build. It is refused when the floor serves, driven with a stand-in, and counts only once a run of the agent's own calibrates it.
  - [1-2] Clause 8, which has no row yet (register one): a miss found later is recorded against the agent that reviewed, enters the method through its own door, and a repeated miss becomes a check put to a person.
  - [1] After the Owner's second run: merge its committed results and close FU-1831 on them, pass or fail, as W1188 closed FU-1054.
  - [0.5-1] Completion: P5.15's COMPLETION RECORD naming each clause's guard, a guard that holds the record (as test_w1155 and test_w1173 do), test_w1184's 'not done' leg brought up to date, and the item marked done.
- **Only the Owner can:**
  - The second calibration run before 2027-01-10, with its results committed. The Owner ruled on the evening of 2026-11-22, after this page was measured (recorded here by W1193d): OWNER RULING 2026-11-22 (evening; the recommendation accepted): the second Care calibration run also waits for FU-1822, which is settled first, in 0.5-1 round, before 2027-01-10.
  - Release on the second tier.
  - Host approvals for FU-1820's re-reads, if refused.
  - Whether 'its clauses' includes clause 7's later disciplines.

## P5.17 — The Quran platform's four areas, each to a driven slice before the next

- **Closes when:** ACCEPT: each clause that is built has a coverage-register row naming the test that drives its journey, a guard and a blind driven red; no answer anywhere carries a score, a rank, a count of mistakes or a synthesised reading of the Arabic; every audio or data source in use has a register row whose terms permit the use. Amended by the OWNER RULING of 2026-11-21: the item does not close on a test that was not run - clause 3's private test (FU-1067) runs only on recordings whose terms were granted, and with no written permission by 2026-12-15 the item carries into January with FU-1067 open.
- **Delivered by:** mixed
- **Size:** 10–24.5 rounds. Basis: read at 89c25eed and re-sized by the critic: 9–23 (I agree with the reader's range. Only 3.5-6 rounds can be built now. The rest is gated on grants for lawful recordings, a named scholar and a real marking scheme. If those gates never open, the item cannot close at any size.); plus the round design's 1 scheduled round(s), with half again at the top end: 1–1.5.
- **Open rows:** count: 2 (FU-1067, FU-1889)
  - FU-1067 (low): The private test the Owner asked for before ruling on listening has not been run
  - FU-1889 (low): The Pickthall translation the Quran platform serves has no row in the register of sources: its public-domain basis is written only in the route's own code
- **What exists:** Clause by clause at 89c25eed: 11 MET_DRIVEN, 1 MET_TEXT_ONLY, 7 NOT_MET, 2 OWNER_GATED, 8 PARTIAL. Clause 1 is built and driven: a portion plan in three tracks with none proposed, hidden-verse practice, similar verses computed from the fetched text, and the card scheduler limited to trouble spots. Each has a journey row and a rendered panel (agentic_core/religious_domain/api.py, memorization/practice.py, HifzPractice.tsx, QEPStudio.tsx). Clause 2's listen slice exists: a named reciter fetched per request from the Quran Foundation, never stored, with words lit by the publisher's timing (quran_foundation.py, QEPStudio.tsx startListening). The route is driven; the page is source-scanned. The learner's record is the signed-in caller's own and can be exported and deleted (W848, W852). The ranking is retired (W685). The Quran sources are rows with what each permits, and a check keeps sources that permit nothing out of the code (W948). Three permission letters are drafted for the Owner. Typed recall exists, but its answer carries a percentage score. Not built: recording oneself and the pause prompt, the private listening test, teaching, competitions, and audio-first handling of the Arabic.
- **What is left:**
  - [1-2] Written recall says no figure and counts nothing. /api/v1/qep/tajweed/analyse returns the learner's words beside the fetched text with no similarity, percentage or missing-marker list, and the studio draws that. Rewrite the older guards that pin the figures. Add a census guard that drives every mounted /api/v1/qep route and fails on a score, accuracy, similarity, rank or mistake field. Add a coverage row for the typed-recall journey. If the Owner instead rules the similarity is not a score, this becomes 0.5 round to record the ruling and add the row.
  - [1] Render the listen journey: a QEPStudio.test.tsx case that clicks listen-reference against a captured audio-route answer (from a stand-in publisher) and a stand-in audio element. It checks that words light by the publisher's timing, that one verse plays and stops, and that a word-count mismatch says why. The qep-listen-follow row names the rendered test.
  - [1-2] The Arabic is never voiced by a synthesised voice. Sourced Arabic nodes on the three Quran pages are hidden from assistive technology, with a label pointing to the human recitation, plus per-word labels. The avatar's speakText and POST /api/v1/avatar/speak withhold Arabic script (composed_text.ARABIC_SCRIPT_RE). Guards: rendered checks on every Arabic node, a hook test that speechSynthesis never receives Arabic script, and a route test on /avatar/speak.
  - [0.5-1] A positive source check: every outside host the Quran code reaches must be a host of a register row whose permits is non-empty, so an unregistered host fails, with a blind. Add a guard on what the alquran.cloud fetches send. Can be folded into piece 1.
  - [2-3] GATED on the Owner's word or a named scholar: hear yourself. Record on the device (nothing uploaded), replay beside the reciter, keep or delete on the device. A pause is noticed by sound level alone (a threshold, no model), with a tap to see the next word. Revise test_w717's banned-word scan. The qep-hear-yourself row becomes a journey.
  - [1-3] GATED on a written grant for lawful recordings (FU-1188, FU-1283, ruling of 2026-11-21): FU-1067's private test. Clean-licence on-device models (Apache-2.0/MIT) run on the granted adult recordings, measuring how often the place is found and how often it would mislead, with limits stated. Numbers go into assessment section 30 and to the Owner, who rules. Whether the 2026-11-06 ruling 'download no model candidate for now' (FU-1130) reaches these speech models is the Owner's to say.
  - [2-6] GATED on a named scholar (2026-10-12), driven with sign-in on in a test process: teaching. A first slice is a circle with an enrolment code, an assigned portion and a facts-only teacher view. The full clause adds the shared recording kept on the Owner's machine (needs C2-record), the teacher's note pinned to the word, and the attestation under the teacher's name with scholar-reviewed wording. The qep-teacher-circle and qep-teacher-attestation rows become journeys.
  - [1-4] GATED, after teaching: competitions. A first slice is a personal challenge against one's own past for adults (W944's children's version is the precedent) and a circle's shared total. The judged event (organiser's criteria, named human judges, the platform adds up what judges entered, ranks nobody, no placings for children) follows once a real marking scheme is read. The qep-shared-total and qep-judged-event rows become journeys.
  - [0-1] The completion record and the item's done mark, citing every guard.
  - Scheduled by the round design (docs/V44_ROUNDS_PREP.md): W1199 (D-SCHOLAR-REQUEST): The request to a scholar or trusted institute is drafted for the Owner to send, naming everything withheld now
- **Only the Owner can:**
  - Send the letters (FU-1188, FU-1283); the grants are the publishers'.
  - Rule on the private test's numbers.
  - Say whether FU-1130's 'download no model' reaches the test's speech models.
  - Name a scholar, the teachers and a safeguarding lead.
  - Supply a marking scheme.
  - Obtain the foundation's approval for production audio.
  - Optionally, rule on whether the written-recall similarity is a 'score'.

## P5.18 — The enterprise's own agreements, as records that say only what is true of them

- **Closes when:** Its clauses 1 to 8: the enterprise's own agreements as records that say only what is true of them. Clause 4's reserved instruments are refused through the route a person uses (the round design's W1194 and W1195), and clause 1's legal form is said as a template wherever it is chosen or shown (W1216).
- **Delivered by:** build
- **Size:** 9.25–17 rounds. Basis: read at 349f11fe on 2026-11-21, its pieces sized S 0.5–1, M 1–2 and L 2–4: 5.5–11, restated by the Owner's rulings of 2026-11-22 where they apply; plus the round design's 3.75 scheduled round(s), with half again at the top end: 3.75–6.
- **Open rows:** count: 3 (FU-1866, FU-1867, FU-1868)
  - FU-1866 (medium): A reserved instrument is drafted under any template id the generator does not list
  - FU-1867 (medium): A reserved instrument asked for in a listed template's instructions or parties is drafted, and the clerk labels an artefact with any template id
  - FU-1868 (medium): Where a founder chooses or sees an entity's legal form, nothing says that no company is formed
- **What exists:** At 349f11fe, 5 rows are MET_DRIVEN, 6 PARTIAL and 2 NOT MET: clauses 1-3 and 7's records are built (W1080-W1086); clauses 5 and 6 are not; clause 8 carries a statement the register contradicts; clause 7's halves on following no instruction and sending nothing to an outside service are unguarded.
- **What is left:**
  - [dropped here] Clause 4 at the Law page's draft door (POST /api/v1/law/generate), before anything composes. Refuse and route the instruments that Schedule 2 reserves (register row lsa-2007-sch2, read 2026-11-20): a transfer or charge of land, a land-regis... - clause 4 at the draft door: the round design's W1194 and W1195 build it, counted there
  - [S, 0.5–1] Clause 8 in the built answers. Replace LAW_NOT_READ with a true sentence naming the execution rows read on 2026-11-20 in W1148 (companies-act-2006-s44, lpmpa-1989-s1, hmlr-practice-guide-8) and what was not read, still deciding no formality for anyone. Alternatively, state each formality from its row with that row and its date. Make HELD_REASON, and the new refusal, carry their register row and read date. Guard: drive the execution fact and the refusals, and fail on a statement whose row is missing, unread or stale. Update test_w1080's law_basis assertion, recapture AgreementsPanel.fixture.json (w1081_capture.py), and update the rendered case and the wording of the law-agreement-records row.
  - [S, 0.5–1] Drive clause 7. Plant an instruction in an agreement's text (to record it executed, to change a party, to send it somewhere). Drive every agreement route and /api/v1/waiting with the AI gateway's entry points and outbound HTTP replaced by recorders that fail the test if called. Assert nothing is called, no fact changes because of the text, and the text is kept verbatim with chars of chars. Add an import allow-list for agreements.py like test_w1082's for assets.py. Name the guard on law-agreement-obligations and see blinds red.
  - [dropped here] Entity forms outside the agreement records. Make GET /api/v1/economy/entity-types, POST /api/v1/economy/entity-form, the Genesis 'Legal / economic form' selector, the cockpit's 'Economic model' heading and the VSB economy page say that the ... - the entity forms outside the agreement records: the round design's W1216 builds it, counted there
  - [M, 1–2] Clause 5 records. On an agreement record, record the right to occupy as the document states it: licence or lease, term, break, repair, insurance, consent for use and alteration. Record each against the clause it was read from, with who and when, nothing inferred, and dates only as a person entered them. Read Part II of the Landlord and Tenant Act 1954 at legislation.gov.uk and enter it as a register row that names the Law Commission's review (lawcom-business-tenancies-renewal, read 2026-11-20); show it with the record. Kept only after sign-in, on made-up parties. Guard: drive the routes and see blinds red.
  - [M, 1–2] Clause 5 on the Law page. Render a panel against the routes' own answers, from a fixture captured on made-up parties. Add the coverage row (e.g. law-premises) driven by the records guard, and a wiring guard, with blinds red.
  - [M, 1–2] Clause 6 records. Record purchase, hire, lease, hire-purchase or a service subscription as the document states it; who owns, possesses, maintains and insures; and what is returned and when; each against its clause. Link it to P5.19's asset record where there is one. Never infer the accounting treatment from the supplier's label. Hand it, with the reporting regime as the person states it (row frc-frs-102-periodic-review-2024), to a named finance item; the plan names none, so register a row naming the target. Guard: drive the routes and see blinds red.
  - [M, 1–2] Clause 6 on the Law page. Render the panel against the routes' own answers from a captured fixture. Add the coverage row (e.g. law-equipment-arrangements) driven by the records guard, and a wiring guard, with blinds red.
  - [S, 0.5–1] Once the above have landed, write P5.18's COMPLETION RECORD in both plan documents, naming each clause's guards and rounds, and mark the item done. Add a guard that the record names a driving test for each clause.
  - The critic of 2026-11-21: Clauses 5 and 6 are not built. Clause 4's land instruments are not refused at the route a person uses. Clause 8 carries a statement the register contradicts. Clause 7's halves on following no instruction and sending nothing to an outside service are unguarded. Outside the agreement records, entity forms are called 'legal forms'. The nine remaining pieces are the right size and complete; fold the stale coverage row into piece 2.
  - Scheduled by the round design (docs/V44_ROUNDS_PREP.md): W1194 (C1) (at its refuters' 1.25 rounds): The Law draft form drafts only the templates it lists: any other id, a reserved instrument among them, is refused before anything is composed, and routed to where a solicitor can be found
  - Scheduled by the round design (docs/V44_ROUNDS_PREP.md): W1195 (C7): A reserved instrument asked for in a listed template's instructions or parties, or named as the clerk's template, is refused and routed; the Law page says which documents are reserved
  - Scheduled by the round design (docs/V44_ROUNDS_PREP.md): W1216 (C5) (at its refuters' 1.5 rounds): Wherever a founder chooses or sees an entity's legal form, the platform says in one wording that no company is formed, nothing is registered and no liability is limited
- **Only the Owner can:**
  - The qualified person's view before any public release (FU-1817).
  - Lifting the deed hold needs a qualified person's reading.
  - The answer on the two approved legal-form descriptions, on which W1231 was HELD: the Owner gave it on the morning of 2026-11-22, after this page was measured (recorded here by W1193c), and it was yes: the two to be reworded to say what each template models, the nine names kept and the old words kept in a dated note.
  - HELD on the Owner's answer, and not counted in the size: W1231 (C5b): HELD - the two approved legal-form descriptions say what each template models. Since the Owner's answer of the morning of 2026-11-22 W1231 is no longer held on the Owner (it still follows W1216), and it is not counted here.

## P5.19 — Physical assets as records and evidence - nothing connected, nothing controlled

- **Closes when:** ACCEPT: each built clause has a row in the coverage register naming the test that drives its journey, a guard and a blind driven red; no answer merges the six facts or shows a lease as permission to operate; and no route of this item opens a connection to anything outside the process. No ruling amends it; its row FU-1079 must close (or move) before the item can be marked done, and the BOUNDARY leaves any device connection to a separate, unscheduled ruling of the Owner's.
- **Delivered by:** build
- **Size:** 1.5–3 rounds. Basis: read at 89c25eed and re-sized by the critic: 1.5–3 (I agree with the reader: - FU-1079's reading round, 0.5-1.5; - the clause-4 guard with a socket trap, 0.5-1; - the completion record, 0.5, riding the clause-4 round.).
- **Open rows:** count: 2 (FU-1079, FU-1888)
  - FU-1079 (low): Two sources for the physical-assets item could not be opened at their publishers
  - FU-1888 (low): The simulated device rows carry no simulated label: GET /api/v290/iot/devices serves the retired frontier store's rows with only an id, a type and a status
- **What exists:** Clause by clause at 89c25eed: 5 MET_DRIVEN, 1 MET_TEXT_ONLY, 1 OWNER_GATED, 3 PARTIAL. agentic_core/api/assets.py (W1082, W1084) keeps asset records under /api/v1/assets, for a signed-in person only. Each asset is owned and possessed by party records and held under an agreement record. Its six facts are kept apart, each 'not evidenced' until a person attaches evidence with who, when and when it lapses; lapsed and withdrawn states are said. Where the asset would be used selects the register's rows for that use, and a footway is said to have no permitting source. Nothing is connected, commanded or judged. The Law page's AssetsPanel (W1083, W1084) is rendered against the routes' own answers. Coverage rows law-asset-evidence and law-asset-rules each name their driving test. The clause-3 rows were re-read whole at their publishers in W1148 and W1177. An asset's lapses feed P5.14's one list (W1087).
- **What is left:**
  - [0.5-1.5] FU-1079: read Regulation (EU) 2023/1230's application date at EUR-Lex and the four ISO robot-safety standards' current editions at iso.org. Enter each in the register as read, or as named_not_read saying what was not read and why. Add the ones that are a workplace robot's rules, and loler-1998, to the workplace rows. Extend test_w1084 and test_w711 to hold them, capture the panel's fixture again if the rows change, and close FU-1079.
  - [0.5-1] Clause 4's simulated-labels part (FU-1888, registered by W1193). Drive GET /api/v290/iot/devices over a planted legacy sessions store, and GET /api/v290/iot/telemetry/{id}. Each device row should say it is a frozen record with nothing connected, and the telemetry's simulated labels should be held. Drive every asset route under a socket trap, which makes P5.19-A3 driven. Blinds red.
  - [0.5] Completion: P5.19's COMPLETION RECORD naming each clause's guard, a guard that holds the record, and the item marked done. This can ride the clause-4 round.
- **Only the Owner can:**
  - Approving EUR-Lex and iso.org if the network refuses them.
  - Whether the platform ever connects to a device stays a separate ruling, not needed to close.

## P5.20 — Quote, do not compose - and what is composed is checked by the platform's own AI, which may refuse and never approves

- **Closes when:** ACCEPT: each built clause has a coverage-register row naming the test that drives its journey, a guard and a blind driven red; no answer presents an automated check as a person's review; a quoted passage that differs from its publisher's text by one character is refused; no work is shown whose terms are not a row; no judgment index exists without the licence row. No OWNER RULING or UPDATED line amends it. Its SEQUENCE puts clause 2 after each work's terms are read and clause 8 after a scholar is named.
- **Delivered by:** mixed
- **Size:** 11–17 rounds. Basis: read at 89c25eed and re-sized by the critic: 11–17 (I agree with the reader. The over-claim row's fix falls inside piece 1 (the strict clause-3 check), and the W964/W965 blind re-drive inside piece 7.).
- **Open rows:** count: 2 (FU-1081, FU-1885)
  - FU-1081 (medium): The terms on which a published commentary may be shown have not been read for any work
  - FU-1885 (medium): The statute panel's fidelity check says the text shown was compared character for character with the text read from the publisher, but it compares the parsed text with a 
- **What exists:** Clause by clause at 89c25eed: 2 MET_DRIVEN, 2 MET_TEXT_ONLY, 4 NOT_MET, 10 PARTIAL. One provision of an Act is fetched on request from legislation.gov.uk and shown as the publisher structured it, with publisher, address, version date, extent, the publisher's list of unapplied changes and the licence. It has a hash-based fidelity check, no model and no store (agentic_core/legal/statute.py; GET /api/v1/law/statute/...; StatutePanel.tsx). One page of where help is (agentic_core/api/where_help.py; WhereHelpIs.tsx on the support page) says how to find a qualified scholar, lists regulated and free legal help, and says how to complain about any answer through a claim raised under each of the 25 domain tools. An own-case Law question is routed to people before anything composes (own_case.py), and a religious-ruling request is refused at every AI door. The five expectations are rows naming code (expectations.py). Acts named in Law answers are withheld unless a held source holds them (authorities.py). Not built: official guidance or a judgment fetched on request; commentary; a fidelity check against the publisher's own text; a citation check beyond Acts; verbatim published material on routed answers; tests named on the expectation rows; screening before a scholar reads.
- **What is left:**
  - [1] Make clause 3 strict: each part shown must be found character for character, in order, in the publisher's own response with its mark-up removed, and the route refuses with its sentence when one is not, driven at the route with a planted parser fault. Add a writer scan of statute.py. Render the statute panel with a provision answer captured from the hand-made sample through a replaced network (word for word, publisher, address, date fetched, licence, fidelity basis), and with that refusal.
  - [1] Clause 1, official guidance on request: fetched from GOV.UK's content API for base paths that are register rows, shown word for word with publisher, address, date fetched and the OGL licence, under clause 3's check, with nothing stored but a read row. Add a coverage row.
  - [1-2] Clause 1, one judgment on request from Find Case Law, quoted word for word with publisher, address, date fetched and the Open Justice Licence, with nothing stored beyond a read row. Add A5's guard: while no licence row exists, the host is reached only by the one-judgment module, bulk feeds and search are refused, and no store of judgments exists.
  - [1-2] Widen clause 4: statutory instruments, regulations, codes of practice and neutral case citations are screened like Acts. Each is shown only when it resolves to a register row and to text fetched for it by the provision or judgment reader, and is otherwise withheld with the reason. Add a coverage row for the check and update law-research's stale 'today'.
  - [1-2] Complete clause 5: the routed own-case answer shows, word for word with source and read date, the published material held for the subject it names (the dated rules, checklists and routes already quoted from GOV.UK and legislation.gov.uk). The religious-ruling refusal links the one page's 'how to find a qualified scholar'. Add a coverage row. Whether any sourced text should accompany a refused religious-ruling request may need the Owner's word.
  - [1] Complete clause 7: each expectation row names the test that drives it, resolved against the suite, and a missing test reads NOT MET; each 'partly' row is driven or reads NOT MET. Read the LSB page and its two reports whole at the publisher. Add a dated row for the code not yet published, and a coverage row.
  - [0.5-1] Rows and census: enter the Pickthall translation's basis as a register row, and add a guard that every work shown (translation and Arabic editions, any commentary) is a row. Re-drive the W964 and W965 blinds and record them.
  - [2.5-3] GATED, clause 2: FU-1081. Read the Quran Foundation's terms for each commentary at the publisher; if the page is silent, the Owner asks the foundation. Then fetch the commentary on request and show it word for word beside the translation with author, work and source, only for a work whose terms are a row, under clause 3's check.
  - [2-3] GATED on a named scholar, clause 8: screening before a scholar reads. Sources are attached to a withheld item, flags are raised and the queue is ordered. It never approves, releases or changes the text, and each flag says it is automated and what it could not check.
  - [0-1] The completion record and the item's done mark.
- **Only the Owner can:**
  - Name a scholar; clause 8 waits on it.
  - Ask the foundation through the Owner's developer account if its terms page is silent on a commentary (FU-1081).
  - Optionally, make clauses 2 and 8 dated boundaries.
  - Say whether any sourced text should accompany a refused religious-ruling request.

## P5.21 — The children's Education and Quran tools, built and held, with one approval pack

- **Closes when:** The seven tools built and held behind one approval pack. By the Owner's ruling of 2026-11-22 the tajwid companion is to be built and held, each rule's example shown as 'not available' until a recitation source permits it, and the item closes when its tools are built, the companion's examples not waiting for it.
- **Delivered by:** build
- **Size:** 6.5–13 rounds. Basis: read at 349f11fe on 2026-11-21, its pieces sized S 0.5–1, M 1–2 and L 2–4: 6.5–13, restated by the Owner's rulings of 2026-11-22 where they apply, with the 2026-11-21 critic's changes.
- **Open rows:** count: 0
- **What exists:** At 349f11fe, 18 rows are MET_DRIVEN, 5 PARTIAL, 2 NOT MET and 1 MET_TEXT_ONLY. Five of the seven tools are built and held behind the approval pack (W739, W943-W947); a circle's shared total and the tajwid companion are not built; the closed gate of 2026-11-20 is held only by a scan of the plan text.
- **What is left:**
  - [M, 1–2] Make the gate hold the Owner's ruling of 2026-11-20. Give children_tools_open() a third condition, closed by default, which only a later Owner ruling recorded in a round can lift. Its held sentence names the ruling: the gate stays closed until P5.12's four learner-facing headings are built and an independent safeguarding review. New guard: with sign-in on and the current pack approved by a roster scholar's own account, every route under /api/v1/qep/children still answers 423 with that sentence before any fetch, and the pack's gate line says so. Blinds red. The guards that open the real gate (test_w739 l.67057, test_w944 l.80114, _w945_signed_in_and_open l.80198, test_w946 l.80320) then lift the third condition in their own process only.
  - [M, 1–2] Drive the rest of clauses 1 and 2 in one guard. (a) A decision 'return' with notes and section notes on the current hash reads 'returned', names the scholar, keeps the notes, and leaves the tools held. (b) Read the pack, then change one rule's text, one word of a tool's wording, and an existing learner text's body under the same key. Each change moves the fingerprint, reads changed_since_approval and holds every route, and a decision on the hash read before the change is refused. (c) pack.md carries a learner text's body and not a religion-research text. (d) The pack's card draws its own sections.learner_content, not only their count, with a rendered case and a recaptured fixture. (e) With sign-in on, a pack decision entered by an account that is not the scholar's is refused 403.
  - [M, 1–2] Tool 6, a circle's shared total, built and held. A signed-in teacher keeps a circle of numbered children only, never a name. Its shared total is the portions noted for the circle this week beside its earlier weeks, never one child's count (R4). Its CHILDREN_TOOLS entry (who runs it, what a child sees, steps, wording, no Arabic, routes) lands in the same change. Routes go under the prefix and the router gate, so test_w943's census finds them. The guard drives the tool through the real gate and asserts that no child's own count, rank or name is ever answered. Blinds red. If the circle must be P5.17 clause 4's enrolment-code circle, which is not built, that comes first and this grows to L.
  - [M, 1–2] Tool 7, the TAJWID COMPANION, part 1. Each tajwid rule is a person's text proposed into the review store, as W946 does for prompts: no Arabic typed in, nothing composed by the platform. A rule is shown only once a roster scholar has approved its exact text, and it names its transmission (Hafs from Asim). Each rule names a named reciter's example by its address in a source whose register row permits it. No source permits one today, so each example is said as not available and nothing is put in its place. No score or mark anywhere. The pack entry and routes land in the same change, held by the gate, with a guard and blinds.
  - [M, 1–2] Tool 7 part 2, which is the first children's tool screen. The learner records on the device and listens back beside the example; no route takes audio (R3). The teacher's written feedback is typed by a signed-in teacher, with where it is kept and for whom settled against R7. No machine score. A rendered test, plus a pytest that no route under the prefix takes audio and no answer carries a score. Blinds red. The examples stay unavailable until the Owner-gated source permits them.
  - [S, 0.5–1] Once the pieces above hold, write P5.21's COMPLETION RECORD naming each clause's guard and round, and mark the item done. Change test_w739's assertion that P5.21 is not done (test_mvp_spine.py l.67074, `assert "P5.21" in _items and not _items["P5.21"]["done"]`). Regenerate the plan-now and pace blocks.
  - [M, 1–2] Screens, held behind the gate, for the five built tools, each with a rendered test that holds its wording to the route's own answer (the 2026-11-21 critic's missing piece)
  - The critic of 2026-11-21: Two of the seven tools are not built: a circle's shared total, and the tajwid companion, which also waits on a recitation source only the Owner can secure (FU-1283). The closed gate of the 2026-11-20 ruling is held only by test_w1174's scan of the plan text; children_tools_open opens on sign-in plus approval. Return-with-notes, a decision on a genuinely stale hash, and a one-word change re-opening review are not driven. The six remaining pieces are the right size, but one is missing: screens, held behind the gate, for the five built tools, each with a rendered test that holds its wording to the pack's. The alternative is the Owner's reading that 'built and held' means routes only. Piece 1's third gate condition also closes P5.12's A28.
- **Only the Owner can:**
  - A recitation source whose terms permit the companion's examples (FU-1283).
  - A scholar or trusted institute (FU-1838).
  - Opening the tools: sign-in, a roster scholar's decision on the pack, and the independent safeguarding review after P5.12's four headings (ruling of 2026-11-20).

## P5.22 — The final audit - uncapped, census-partitioned, in both configurations

- **Closes when:** The Owner's ruling of 2026-10-12 gets an item that builds AND runs the audit. Its instrument is built, guarded and calibrated in its own round, with each of seven properties driven red by a planted fault: (1) every census surface in exactly one slice or the overlap stated; (2) the union of the slices equals the census; (3) no region capped; (4) a failed or empty region blocks completeness; (5) the measured commit reported; (6) earlier ledgers byte-identical; (7) both configurations ran, or the one that did not says why. It then runs after Phase 5 and the sign-in readiness round, in both configurations (the native floor and the local model).
- **Delivered by:** mixed
- **Size:** 3.5–8 rounds. Basis: read at 89c25eed and re-sized by the critic: 3–7 (- Renderer, 1-2 rounds: rebuilt from six regions to slices × two configurations, with the agent count, a refusal of an INCOMPLETE record, measured_commit taken from the record, and edition 18 pinned beside a whole v17. The local-model boot path and the instrument blinds fold into it (0-1). - Floor run, 1-2 rounds: 29 slices, up to 58 agents, uncapped. W629 needed a resume at 12 agents. - Record round, 1: join, COMPLETE check, render, pin, audit_returns, register the findings, close FU-1086 and FU-1036, and write P2.40's, P2.41's and P3.30's records. The reader's low of 2 (run, render and record in one round) is optimistic: the W621-W675 one-round precedents had a working renderer and 12 agents. Excluded: FU-993 (3-5 rounds, counted on P5.10), the Phase 5 items it waits on, and the fixes for whatever it finds.); plus the round design's 0.5 scheduled round(s), with half again at the top end: 0.5–1.
- **Open rows:** count: 2 (FU-1086, FU-1874)
  - FU-1086 (high): OWNER DECISION: the uncapped, census-partitioned final audit has no item that builds or runs it
  - FU-1874 (low): PLAN NOW names P2.40 as next and says neither that it closes only on the final audit nor that its rows can be worked now
- **What exists:** Its instrument is built: W970, W972, W973 and W977 (the census partition, the ledger blobs, the completeness rules and the final audit's workflow), with its guards; it has never run, and its calibration (FU-993, on P5.10) comes before its run. Clause by clause at 89c25eed: 7 MET_DRIVEN, 3 NOT_MET, 1 OWNER_GATED, 1 PARTIAL. Built and guarded, never run or calibrated. Census partition: docs/AUDIT_SLICES.json, 29 slices held to the live census by test_w970 at every suite run. Ledger edition pins: docs/LEDGER_BLOBS.json, editions 3-17. Completeness rules and record join: scripts/audit_completeness.py. Uncapped per-slice assessor and refuter workflow with a named configuration: scripts/workflows/fidelity_audit_final.js, driven with planted agents in FidelityAuditFinal.test.ts. Missing: a renderer that reads slices (render_fidelity_ledger.py is six-region); a local-model boot path (boot_audit_backend.py forces AI_DISABLE_LOCAL=1); recorded blinds for the five instrument guards; calibration (FU-993); both runs.
- **What is left:**
  - [1-2] Teach the ledger renderer the final audit's joined record. Read slices instead of R1-R6; read both configurations or the stated reason; take measured_commit from the record; state the agent count beside the Tier-1 and Tier-2 counts and each slice's coverage; refuse an INCOMPLETE record; write edition 18 with edition 17 kept whole and pinned. Guard driven red on planted records.
  - [0-1 (can fold into the renderer round)] Boot path for the local-model configuration. boot_audit_backend.py takes the configuration; for local_model it leaves AI_DISABLE_LOCAL unset and refuses unless /api/v1/native-ai/status says an owned model is serving.
  - [0-1 (can fold into the renderer round)] Drive and record blinds for the instrument's guards. test_w970, test_w972, test_w973, test_w977 and FidelityAuditFinal.test.ts recorded none in their rounds.
  - [3-5, counted under P5.10 (FU-993), NOT in this item's size; must land before the run] Calibration first (FU-993, P5.10 clause 5). Plant known defects in one slice's backend and false findings for its refuter; give one slice to two assessors; compute the find rate, the wrongly-accepted rate and the both-miss estimate with sample sizes, refusing an empty sample; run it and commit the rates.
  - [1-2] The floor-configuration run, after Phase 5's other items. Boot at the measured commit; census; partition --surfaces; the workflow over 29 slices (up to 58 agents); completeness. Re-run any failed slice.
  - [0 (the Owner's run, not a round of ours)] The local-model run, made on the Owner's machine, or the dated reason it did not run
  - [1 (may be the same round as the floor run when the local configuration's record or reason is already in hand)] Record round. Join the configurations; confirm COMPLETE; render and pin edition 18; run audit_returns.py against earlier editions; register the findings as rows (their fixes are other items' work); close FU-1086 and FU-1036; write P5.22's completion record and close P2.40 and P2.41 on the run.
  - Scheduled by the round design (docs/V44_ROUNDS_PREP.md): W1200 (C3, C4, D-FU1086) (half: its other half is counted on another item): The plan says what is held and what was built: PLAN NOW names the hold on P5.22, a test holds the optimiser's queue disclosure, FU-1086 says what remains, and P5.22 records W970-W977
- **Only the Owner can:**
  - The local-model configuration's run on the Owner's machine, or accepting the record's stated reason that it did not run.
  - A ruling if the 2026-12-31 deadline for the final audit arrives while Phase 5 rows the Owner allowed into January are still open: FU-1067 on P5.17 if written permission has not come by 2026-12-15, and FU-1831 on P5.15, which waits on the Owner's second calibration run before 2027-01-10. The plan did not say whether 'after Phase 5' means its build items or every row. It was put to the Owner on 2026-11-22 and ruled that morning, after this page was measured (recorded here by W1193c): OWNER RULING 2026-11-22 (morning; the recommendation accepted): 'after Phase 5' means after its build items close, so the audit is to run in December, and the rows still waiting on the Owner (the letters and the second Care calibration) are to be listed in its record as open; they carry into January without holding it back.
  - Possibly a word on the agent budget: up to 116 agents for both configurations.
