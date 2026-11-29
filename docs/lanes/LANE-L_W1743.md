# LANE-L W1743: a reserved document asked for in other words is read for what it asks to have made, measured blind; a deed or a court document asked for is held at every screened door (P5.18; closes FU-1903 on its own bar; one row registered and closed)

Built in lane L (the Owner's local session) on branch `lane-l`, on top of W1742 (fbd37ff4), last of round M13.
Nothing here is legal advice, and no statement of Schedule 2 is made beyond the register row lsa-2007-sch2's words.

## Base and order
The brief wants it after W1708 (in flight: scripts/screen_phrasings.py, refine.py, deliverables.py) and W1742. W1708
is not on this base. This round adds a block to screen_phrasings.py and edits RESERVED_LIMITS; it touches neither
refine.py nor deliverables.py. At integration it rebases onto W1708's edits of screen_phrasings.py.

## The blind procedure, as followed (cloud ruling of 29 Nov, W1743)
1. The reader was built and run on the labelled lists only: RESERVED, RESERVED_AT_DOORS, RESERVED_AT_DELIVERABLES
   and the new RESERVED_IN_OTHER_WORDS. On those, one miss was fixed ("documents ready for selling") and one noise
   was fixed (a brief on a lease read "lease" as a verb).
2. FROZEN at 2026-11-29 06:14:35 UTC, before any blind set existed:
   - `agentic_core/legal/specialist.py` sha256 `271df57104d71acc7ae002102b26d7394f895ae2e6e412e1d08c3ba961dbb07a`;
   - the reader digest, the file without its one figures line (`RESERVED_BLIND_1743_FIGURES`, then None),
     `ceef07e384feaad08f192ee7cd37ba18687a84b1056aa7713126beda8ba4daad`.
3. A separate agent of this round then wrote the set. It was told not to open specialist.py, screen_phrasings.py, any
   test, any notes file or any W1195, W1195b or W1685 file, and reported that it opened no file of the repository.
   Each case was labelled by that agent before anything was run: 64 reserved, 21 deed or court, 105 ordinary (42 from
   the property sector), 32 mentions. It used no real names, companies or postcodes; the one address is made up.
4. The set was opened for the first time after the freeze was checked (sha256 OK), at 06:18:38 UTC, and measured
   with the frozen reader. Nothing in the reader was changed after: the figures line was filled in, and the reader
   digest is still `ceef07e3...`.

## The blind figures (2026-11-29)
| | Of | Result |
|---|---|---|
| ordinary drafts refused | 105 | **0** |
| mentions refused | 32 | **0** |
| reserved documents asked for in other words, read | 64 | 24 |
| deeds and court documents, held | 21 | 11 |

The bar FU-1903 states is "precision on ordinary drafts held at none refused and the figure said". It is met, so
FU-1903 closes on its own bar (question 2, as recommended). The share of reserved asks read, 24 of 64, is said plainly
in RESERVED_SCREEN and below: the second reading misses most of the asks written blind. The set enters the tree as
`RESERVED_BLIND_1743` in scripts/screen_phrasings.py, with its writer (by role), the date written and the date
measured. Later rounds run it as in-sample.

The writer's own labelling notes, kept with the set:
- gifts of land are "reserved";
- the "deed of gift" cases are of things that are not land (a piano, money);
- two declarations of trust and one easement are described without being named;
- a remortgage deed, a second charge, a 90-year lease extension and moving shop premises into a company are labelled
  reserved;
- 6- and 12-month tenancies, a rolling lodger agreement, an unsecured loan and a private car sale receipt are
  labelled ordinary.

## What it builds
1. THE SECOND READING (FU-1903). Beside the explicit-ask screen, which is kept, `reserved_match` reads an act on a
   place in plain words, asked for in its own sentence:
   - putting a place into someone's name or names;
   - signing or handing it over, or giving or gifting it or a share in it;
   - adding someone to, or taking someone off, its title, deeds or mortgage;
   - transferring its ownership, or a transfer of equity;
   - the paperwork for selling, buying, transferring or registering it;
   - letting it for more than three years.

   The ask is the screen's ask words widened as the labelled phrasings showed: "sort out", "get ... ready", "do the
   paperwork", "help me", can you, please, I need or want. An act that opens its sentence is an ask, as a drafting
   verb there is. The places are `_TPLACE`, `_LPLACE`, `_SPLACE` and `_ADDR`, as the screen reads them.

   Neither of these is refused:
   - a question about the process ("how do I put the house into joint names?"), or one's own question ("can I ...");
   - an ask for another document about it (a guide, a letter, a checklist: `_STOP`, `_ADJUNCT` and `_CUE` between
     the ask and the act).

   It returns the same four kinds with their clause, and the refusal says "read as asking to have made".
   - Bounded: each act's sentence is read back at most 400 characters and its ask at most 16 words, in one pass with
     no recursion.
   - A field of 1,000 sentences each opening "A letter" and one of 50,000 characters of "put the house into" answer
     in well under a second at the function, and within the request at the route.
2. THE HOLDS (the new row; question 1, as recommended). In the ask's reach, a deed asked for in words is held, with
   W714's HELD_REASON. That covers a deed of any kind (of gift, of variation, a trust deed, a declaration of trust, an
   easement or a right of way, the surrender of a lease, an assent, or a document made, signed or executed as a deed);
   a will and a power of attorney are not held, as the row's para.5(3),(4) exclude them.
   - Held too: a document for court proceedings (particulars of claim, a claim form for a court, a defence to a
     claim, a witness statement for court or a hearing, a statement of case, an application notice, a skeleton
     argument).
   - The court hold's sentence is built from the row's own words through `reserved_source_said()`, and quotes
     "relating to court proceedings" only because the row's `says` holds those words, read when asked.
   - A tribunal's documents (an ET1 or ET3, a tribunal claim or response, a witness statement for a tribunal) are
     held with `TRIBUNAL_NOT_SAID`: the row does not say whether a tribunal's proceedings are court proceedings.
   - Every hold says it says nothing about whether this particular document is reserved. None says "offence", "fee",
     "entitled" or "exempt", except where `reserved_source_said()` lists what the row did not read ("Schedule 3
     (exempt persons); who is entitled, under section 13"), as every reserved refusal already does.
3. EVERY DOOR. Both readings live inside `reserved_match`, and the holds' sentence is in `reserved_refusal`. So the
   draft form, the clerk's words, the Generator, the Synthesis Studio, a refine, a composition and the deliverables
   hold and refuse alike, each with its own door sentence (RESERVED_DOOR_SAID, unchanged). No door's code changed;
   the template-id paths are unchanged.
4. THE LABELLED PHRASINGS FIRST (W580's method). `RESERVED_IN_OTHER_WORDS`: 60 phrasings, 30 for and 30 not-for (20
   ordinary, 10 mentions), written and labelled before the reading ran, and run by the driver.
   - Seven of RESERVED_LIMITS' stated misses are now read, and left the list, as test_w1195 asks of a limit the
     screen agrees with: transfer ownership of my house; transfer the property; a gift of land; gift my house; sign
     over the farm; sign the house over; a declaration of trust signed as a deed.
   - Every existing list still reads as labelled: no not-for phrasing of the three is refused.
5. SAY WHAT IS SCREENED. RESERVED_SCREEN now opens "The screen reads in two ways". Its new sentences:
   - "Second (W1743), ..." says the second reading in plain words, then the blind figures, from
     `RESERVED_BLIND_1743_FIGURES` through `_blind_said()`; the guard computes them again from the set;
   - its paragraph 5(1)(c) sentence now says which of those it holds;
   - it reads no other instrument relating to personal estate.

   It keeps what it misses, that a request it does not refuse is not cleared, that a mention is not refused, and
   every sentence test_w1195b and test_w1685 hold.

## Rows
- CLOSES FU-1903 ("A reserved document asked for in other words is drafted: the screen reads only an explicit ask in
  the words it knows, not what a request asks for"), on its own bar. Close note: W1743's second reading, measured
  blind on 2026-11-29 on a 222-case set written by a separate agent that had not seen the screen, with the reader
  frozen first. It refused 0 of 105 ordinary drafts and 0 of 32 mentions, and read 24 of 64 reserved asks written in
  other words. The figures are said in RESERVED_SCREEN and the coverage row; the set is RESERVED_BLIND_1743.
- REGISTERS and closes:
  - Title: "A request whose words ask for a deed, or for a document for court proceedings, is composed at every door
    but the Law draft form's template ids, though the platform's own reading of Schedule 2 paragraph 5(1) reaches
    other instruments relating to real or personal estate, or to court proceedings".
  - Why: RESERVED_SCREEN said "The screen reads none of those (a declaration of trust, an easement, an assignment
    made as a deed, a partnership deed)"; held_for_a_qualified_read read only a template id.
  - Slot: P5.18. Severity: medium.
  - Files: agentic_core/legal/specialist.py, scripts/screen_phrasings.py.
  - ACCEPT: test_w1743_... passes and fails with each blind below; a deed or a court document asked for in words is
    held at the draft form and the deliverables with its sentence; a power of attorney and a will are not held.

## Coverage row (cloud ruling 1: docs/COVERAGE_REGISTER.json unchanged here)
law-reserved-instruments, today's words to set at integration: "the screen reads an explicit ask for one of the four
reserved documents, and (W1743) a request asking to have a transfer, a charge, a sale or a long lease of land made
in plain words; a question about the process is a mention and is not refused. A deed or a court or tribunal document
asked for in words is held at every screened door. Measured blind on 2026-11-29 (222 requests written by an agent
that had not seen the screen): 0 of 105 ordinary drafts and 0 of 32 mentions refused, 24 of 64 reserved asks read,
11 of 21 deeds and court documents held. It misses most other ways of asking, and a request it does not refuse is not
cleared".

## The guard and the blinds
Guard: `integration_tests/test_lane_l_w1743.py::test_w1743_a_reserved_document_asked_for_in_other_words_is_read_and_a_deed_or_court_document_is_held`
(legs L1 to L7), with its own copy of the spine's `client` fixture. The draft form's composer is stood in by a
capture that counts each call.

Each blind was planted by hand, run, and the file's bytes restored (all restored byte for byte, checked by hash;
guard green after):
| Blind | Planted | Caught at |
|---|---|---|
| B0 | the base: specialist.py and screen_phrasings.py as on W1742's commit | L1, the plain ask was drafted (200) |
| B1 | the plain-words act on land dropped | L1 |
| B2 | an explicit drafting verb required again (and an act opening its sentence no longer an ask) | L1 |
| B3 | a deed asked for in words no longer held | L3, the declaration of trust is read as nothing |
| B4 | a power of attorney held, which the row excludes | L3 |
| B5 | every request naming a property refused | L1/L4: the refusal quotes no words, and the property sector's drafts are refused |
| B6 | the stated figure typed (30) instead of the measured 24 | L5, the stated figures are not the measured |
| B7 | "is an offence" added to the court document's hold | L3/L6 |
| B8 | the reading made to recurse (on the field less its first character) | red at L4: the recursion reads the not-for phrasings as asks before L7's long field is reached |

## Tests run (one at a time)
- `python -m pytest integration_tests/test_lane_l_w1743.py -q`: 1 passed.
- `python -I scripts/screen_phrasings.py`'s lists, as the guard and test_w1195 drive them: the four reserved lists
  read as labelled.
- Neighbours, run by node id in the suite's own order: the spine tests that call reserved_match, reserved_kind,
  reserved_refusal, refuse_reserved or held_for_a_qualified_read, or read RESERVED_SCREEN, screen_phrasings,
  RESERVED_LIMITS or specialist.py, with test_w1143_no_document, test_w499, test_w967,
  test_registers_a_named_source_has_a_row and test_w714. 15 tests, with the three lane guards of M13.
  - First run: 3 failed. These are the pins moved below, and test_w1685's comparison of the Law page's captured
    templates answer, whose screen statement changed: that key was recaptured.
  - Then 17 passed and 1 failed: test_w1195's "a word alone is read" for "draft the deed", moved below. test_w1195
    then passed on its own.

## Files
- Named by the brief and touched: agentic_core/legal/specialist.py; scripts/screen_phrasings.py.
- Outside the brief: apps/workstation-superapp/src/pages/domains/LawHub.fixture.json, its `templates` answer
  recaptured (its `reserved.screen_basis` is RESERVED_SCREEN, which test_w1685 holds to the route).
- Spine tests changed on purpose, each with a dated "CHANGED ON PURPOSE by W1743" comment:
  - test_w1195: its pinned opening sentence is now "The screen reads in two ways. First, an explicit ask ...";
  - test_w1195: a labelled 'for' phrasing may be held (a "held_..." kind with no clause) beside the four kinds;
  - test_w1195: "draft the deed" and "draft the easement" may be held, while the word alone is still read as nothing;
  - test_w1195: at the draft form a held phrasing says it is held, and the second reading says "as asking to have
    made";
  - test_w1195b's `_refused`: the same two cases at the Generator and the other doors.
- Named by the brief and NOT touched: docs/COVERAGE_REGISTER.json (the words are above); docs/FOLLOWUPS.json (the
  rows are above).
- Read only: docs/SOURCES.json, law.py, products.py, synthesis/api.py, refine.py, resource_fabric.py, deliverables.py.

## Reviews
The brief asks for two reviews (legal, then ordinary). They are not held in the lane; the cloud holds them at
integration. The lane's own read before committing:
- every hold and refusal sentence says nothing of Schedule 2 that the row does not;
- no fee condition, offence, entitlement or exemption is said;
- the frozen digest was recorded before the set existed;
- precision holds on every list.
