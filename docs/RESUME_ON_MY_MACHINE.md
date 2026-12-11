# Resume on my machine — the one prompt to paste

When you want to continue locally, open Claude Code (Claude Opus 5.5) **in your local clone** (`~\Workstation`)
and paste the block below as your first message. Nothing else is needed.

Updated 2026-11-29 (W1131, W1164, W1184, W1187, W1188, W1190, W1191, W1192, W1193, W1193b, W1193c, W1199, W1193d, W1234, W1260, W1262, W1501, W1670, W1683, W1684, W1696, W1740, W1732). The cloud session works in 8-hour cycles into December, until the plan's
build items are closed and the final audit has run (2026-12-31 at the latest), and pushes to `main-l1fsqo`. While
it runs, the local session works on a branch of its own (step 1), so the two never push to the same branch.

---

```
Resume the Workstation delivery from where the cloud session stopped, autonomously and efficiently.

1. Sync first, and stash nothing blindly:
   git fetch --all --prune && git status --short
   While the cloud session's cycles run (into December, until the plan's build items are closed and the final
   audit has run; 2026-12-31 at the latest) it may still be pushing to main-l1fsqo, so do not push there: work on a
   branch of your own named local-owner (if it exists, check it out and merge origin/main-l1fsqo into it;
   otherwise create it from origin/main-l1fsqo), push that branch, and open its own pull request.
   Once the cycles have stopped: if the open pull request from main-l1fsqo (the one opened after PR #466 was
   merged on 2026-11-21) is merged,
   work on main (git checkout main && git pull); otherwise git checkout main-l1fsqo && git pull origin
   main-l1fsqo, and keep pushing there. Never push to main without me.
   The pull request this step means is PR #467 until it is merged: on the morning of 2026-11-22 I told the cloud
   session to merge it once W1193c has landed and CI is green, as I did for #463, #465 and #466, and then to open a
   fresh one for the build rounds, which this step means from then on.
2. Read, in this order: docs/REMAINING_WORK_MEASURED.md (every open item, measured 2026-11-22),
   docs/HANDOVER_W626.md section 3 (the round discipline - follow it exactly), then docs/FABLE_DELIVERY_PROMPT.md.
3. Set up once if needed: a Python 3.12 venv with
   pip install -r requirements.txt pytest pytest-xdist==3.8.0, then npm install at the repo root.
   Then, once: add the line LEGAL_MATTER_FOLDER=${USERPROFILE}\data\legal-matter to .env if it is not there
   (W1129: the legal matter's folder is named on this machine only, never in a committed file), and check it with
   python -c "from dotenv import load_dotenv; load_dotenv(); from agentic_core.legal import bundle; print(bundle.resolve_bundle_dir()['state'])"
   which prints configured_present. Until the line is there, no document in the folder is read.
4. Check for an unfinished round: if `git status` shows uncommitted changes, they are the last round's
   work in progress. Read `git diff`, finish it (its guard tests and blinds are in
   integration_tests/test_mvp_spine.py), run the full suite once, then commit and push.
5. First, the rows only this machine can do (slotted OWNER and listed in the plan's open decisions; each reads
   or changes what is on this machine, which the cloud session never sees). FU-1046, FU-1038, FU-1040 and
   FU-1005 were done here on 2026-11-20 (W1133l, W1133m), and are closed:
   (FU-1165's step here, to register my two ventures, Atmospheric Harvest Solutions and Aerius Energy Harvest, fresh
   in the new books and then name each in Settings, Protected enterprises, was done on 2026-11-28 and the row is
   closed (W1696): both are named, 2 of 2, and removing either is refused. The second's birth did not complete; as I
   ruled that morning, it is finished on the server after the first deploy, which is no step on this machine.)
   - FU-1831: as I ruled on the afternoon of 2026-11-21 and the evening of 2026-11-22, my second calibration run
     of the Care reviewer, made from this machine before 2027-01-10. What it waited on has landed: the reply form
     and the agent's digest (W1195c), the re-read of the set's sources (W1195d), and FU-1822, settled in W1732 (the
     reviewer is not shown the NEWS2 chart, and the cases that rely on the chart say they measure its recall).
     First read GET /api/v1/review/calibration/care-reviewer for the set as it stands, the days it can be run and
     the server's own date. Serve the reviewer with a larger local model of seven to eight billion parameters, such
     as the one I named that afternoon, if this machine has about 16 GB of memory. The local runtime must report a
     context for that model of at least what longest_prompt() gives for the set (W1195c; a run refused for its
     context says the figure): with Ollama, set OLLAMA_CONTEXT_LENGTH. Then run it through the agent's own door,
     POST /api/v1/review/calibration/agent-run, dated the day it is made; nothing made where no model serves is a
     run. Then python scripts/calibration_results.py export and check, run test_w1184, and commit
     docs/CARE_REVIEW_CALIBRATION_RESULTS.json on your branch and push it, whether or not it met the bar. The bar
     does not move: a run that does not meet it leaves the reviewer uncalibrated. Leave FU-1831 open: the cloud
     session closes it on the run's results, pass or fail.
   (FU-1840's step here was done on 2026-11-22 and the row is closed (W1234): the local session listed 38
   lessons from these notes, and I ratified 27 and did not ratify 11, each with its reason. The 27 are in the
   method, docs/DELIVERY_METHOD.json; the 11 and their reasons are at P5.14 in the plan.)
   (FU-1054's step here was done on 2026-11-21 and the row is closed (W1188): the run, cal-8c7430765c, was
   committed from this machine (c657e2a7) and merged in the cloud session at c76809a8. It left five cases
   unanswered, so it calibrates nothing, and it did not meet the bar; the reviewer stays uncalibrated. As I
   ruled that morning, the row closed on it all the same, and what it missed is FU-1831: the cloud session
   makes its three fixes, and the second run is made from this machine before 2027-01-10, with a larger local
   model, as I ruled that afternoon.)
   (FU-1286's step here was done on 2026-11-20 and the row is closed (W1180): venv/ was untracked (7afa4aa9), the
   folder kept on this disk, and merged in the cloud session at 07fb9817. The three one-off command permissions
   in .claude/settings.json that named my home folder were removed in the cloud session the same day, W1176.)
   (The two committed audit records under docs/fidelity_runs/ that carried text of a private kind were edited
   in the cloud session on 2026-11-20, as recommended and with your go-ahead; git history keeps the earlier
   text, as ruled on 2026-10-14.)
6. Then continue the plan: python scripts/followups.py priority | head -30 lists the open rows. No capped
   fidelity re-run is held before the final audit (P5.22): the Owner allowed one mid-way audit (W675) and ruled
   that the next is the final, uncapped one, after the fifth phase and the sign-in readiness round.
7. Ask me only for an Owner decision (anything marked OWNER, or anything touching real money, live Stripe,
   managed Postgres, production deploy, external AI keys, deleting an entity, or the AUTH/SIGNUP/AI_EXTERNAL/
   REAL_MONEY switches). Everything else: decide, build, verify, commit, push, and report briefly in chat.
```

---

## What the cloud session left (the short version)

- **All work is in git.** PR #462 (rounds W785–W1118) was merged into `main` on 2026-11-19, PR #463 (rounds
  W1119–W1175) on 2026-11-20, and PR #465 (rounds W1176–W1184) and PR #466 (rounds W1185–W1189) on 2026-11-21,
  each on your instruction or decision; the cloud session merged #463, #465 and #466, each with all six checks
  green. Later rounds are on `main-l1fsqo`, carried by the pull request opened after #466 was merged.
  PR #33 (opened 2026-03-12, before the plan) was closed unmerged on 2026-11-22, on your word; its branch is left.
  On the morning of 2026-11-22 you told the cloud session to merge the pull request opened after #466 was merged, PR
  #467, once W1193c has landed and CI is green, as it merged #463, #465 and #466, and then to open a fresh pull
  request for the build rounds, which carries the later rounds from then on.
- **The plan,** on 2026-11-20: 97 of 119 items done (P1 18/18 · P2 39/41 · P3 30/32 · P4 3/6 · P5 7/22). P2.40 and P2.41
  have every row closed, and close on the final audit. The current figures are the PLAN NOW block of
  `docs/FABLE_DELIVERY_PROMPT.md`.
- **Measured remaining work,** on 2026-11-22: about 147.75–288.5 rounds across the 22 items open, most of it in the
  fifth phase (105.75–213). Much of that phase is ruled to come after sign-in (P4.1), which is your switch, made in
  the release machine's own settings at its first deploy, together with its domain and HTTPS; the final audit runs
  after the fifth phase and the sign-in readiness round. By your rulings of 2026-11-22, P5.8 and P5.9 are to be
  built now, driven with sign-in on in a test process.
  Details per item in `docs/REMAINING_WORK_MEASURED.md`.
- **Owner rulings in force:** those recorded in the plan, including 2026-11-06 (five decisions taken as
  recommended), 2026-11-10 (decisions go with the recommendation; PR #461 merged), 2026-11-19 (twenty-two
  recommendations accepted; the six switches proceed in the ruled order, each once its pre-flight is built and
  measured; PR #462 merged), 2026-11-20 (that day's recommendations accepted, and that afternoon the ten
  decisions put to you, each taken as recommended; among them, the cycles run into December) and 2026-11-21
  (five decisions taken as recommended: PR #465 merged once green; how the Care reviewer's calibration run
  counts, when FU-1054 closes, and that a case flagged for its own reason and others is caught; P5.18
  clause 4's comparison of named finance products kept closed; and that afternoon, six more taken as
  recommended: the release machine to open a port to the internet only with its domain, HTTPS and sign-in on,
  the domain bought before the first deploy and sign-in your switch; your second calibration run, with a larger
  local model (seven to eight billion parameters if your machine has about 16 GB of memory), once the cloud
  session's three fixes have landed and before 2027-01-10; the Care review item to close when its clauses are
  built and its rows closed, calibrated or not; PR #466 merged by the cloud session once W1189's checks were
  green; the four test-runner faults whose cause was never found to close as not reproduced after twenty
  consecutive green CI runs; and your letters to be sent in the week from 21 November, the Quran platform item
  carrying into January if no written permission for recordings has come by 15 December).
- **Ruled on 2026-11-22:** twenty recommendations, each taken as recommended: revoking the W729 credentials that
  day, with no branch deleted or changed without your explicit word (FU-1837); an entity's people and its money
  (P5.8, P5.9) to be built now and driven with sign-in on in a test process, a person's own record of their week
  with no health field until a data protection impact assessment that you and the solicitor review, and invoices
  naming outside parties and real payroll held; the avatar and upload memory to be retired; a model to be made the
  serving default only with its licence read, with no override; the work budget's readers on the platform's total
  until a second person runs work; a founder's own Chief, Board and budget figure with sign-in on, for their own
  entities only; a deletion drill to be built now, the retention
  periods yours once the solicitor answers; the canvas amended on your word for the platform's fee and the owner's
  share, its earlier words kept (the vision's section 12 and the economic model's sections 4 and 7 were given
  dated records of your rulings of 2026-10-12, which that day's word did not cover); the solicitor's engagement to
  carry the licence, title and investment questions (FU-1817); the deferred measures and the canvas's first tests
  put on your list (FU-1839); a teacher shown both outputs at the end of an interview, labelled, and the first
  offer's gate evidenced at five recorded interviews and your recorded choice (FU-1818); the generation credit to
  be carried forward against later fees; no valuation material yet; PR #33 closed unmerged; a scholar or trusted
  institute asked for now (FU-1838); the lessons since W677 ratified in one sitting (FU-1840, step 5), the 8-hour
  cycles replacing the three-stretch rule and the six working rules going into the method; and the tajwid
  companion to be built and held, its examples said as not available until a recording source permits them. The
  standing answer for the outside "digital mitochondria" prompts is to be recorded with the assessment's next
  section (a later round). W1193 recorded that standing answer in section 35 of
  docs/INSTRUMENT_CELL_BRIEF_ASSESSMENT.md.
- **Ruled on the morning of 2026-11-22:** six recommendations put in the early hours and three put that morning,
  each taken as recommended: chromadb to be removed from the dependency list once the retired memory is removed, the
  same way the unused streamlit, plotly and pandas packages were taken out, with a full test run on a fresh install
  (round W1230, no longer held); the two legal-form descriptions to be reworded to say what each template models,
  the nine names kept and the old words kept in a dated note (round W1231, no longer held); the solicitor also to be
  asked in writing about retention and erasure, and you to approve a record of processing once the solicitor has
  answered (FU-1817), the deletion-drill rounds going ahead either way, every retention period marked "not decided:
  the Owner's"; the ratified canvas's credit line given a dated note for your carry-forward ruling, its old words
  kept; the business plan given the dated note the canvas was given for the platform's fee and the owner's share,
  saying the platform's 25% fee comes first and 20 parts in a hundred of what remains go to each entity's own owner,
  its old words kept; "after Phase 5" meaning after its build items close, so the final audit runs in December, the
  rows still waiting on you (the letters and the second Care calibration) listed in its record as open and carrying
  into January without holding it back (FU-1086); the three exchange lessons you already ratified to keep the
  section 27 counts their defects quote, as dated quotations of what was measured at the time, the section 27 totals
  staying in the assessment; PR #467 to be merged by the cloud session once W1193c has landed and CI is green, and a
  fresh pull request then opened for the build rounds; and, once you have revoked the leaked keys, the two earlier
  Stripe values among them, the stale branches that hold them listed for you to check, main, main-l1fsqo,
  local-owner and anything else you name kept, and none deleted without your explicit word (FU-1837). W1193c
  recorded each where the work reads it.
- **Ruled on the evening of 2026-11-22:** the decisions put in chat that evening, each taken as recommended, in your
  words "I want to go with all your recommendations, all items for me I will return to soon keep collating proceed
  with rest": a sale to post its declared cost, naming the receipt, unless that cost is already on the books (P5.2,
  whose sale piece builds to it); the Law page's partnership_deed template added to the solicitor engagement
  (FU-1817) as a written question, and kept held meanwhile; the second Care calibration run also to wait for
  FU-1822, settled first, in 0.5-1 round, before 2027-01-10; NICE's terms on quoting NG249 1.1.1 verbatim put to the
  solicitor (FU-1817), nothing changing now; the scholar letter (W1199): you fill the blanks and send it as drafted,
  your act, later; the full-clone credential history scan (W1208): you run it on a mirror clone and rotate any value
  not yet rotated, your act, later; the teacher-interview record format W1201 defines accepted, and it may be
  written into the notes template; and your own rows, which you will return to. W1193d recorded each where the work
  reads it; your acts stay on the list below, and none is closed.
- **Ruled on 2026-11-27:** nine recommendations, each taken as recommended, in your words "I want to go with your
  recommendations.": PR #469 merged now, your act, later rounds going in a new pull request (it was merged into main
  that day, f5379530); model C, "free to build, flat fee to operate", adopted as the launch hypothesis: the Quran
  platform, every Domain and the whole journey up to establishing an entity free, an established commercial entity
  that would pay £12 a month or £120 a year from its 4th operating month, charitable, non-distributing and paused
  entities nothing, AI work included up to a fair-use ceiling and then the floor, with no overage bills, no default
  profit share and no default generation fee, the 25% share and the £99 fee kept as superseded options, nothing
  charged until a named reviewer's pass, a solicitor's view, an accountant's view on VAT and your real-money switch,
  last, the price test comparing £8, £12 and £18 in interviews (FU-1839), and no retroactive change to the virtual
  fee postings already in ledgers; the external model a small one from the provider the gateway already supports
  (Anthropic), with a £20 monthly cap set at the provider and the platform's hourly cap kept, turned on only after
  W1242, W1242c and W1258 are deployed (FU-1943); religion and care on the floor even with the switch on, and
  education on the external model only when the person confirms the learners are adults and no child's data is
  entered, children's education staying on the floor; Retry 9's build-first hold adopted only for customer-facing
  contact (the teacher interviews, FU-1818; the Cambridge Muslim College letter, FU-1838; the price test, FU-1839;
  and any invitations) until the site passes a retest of your live walk-through, and not for the permission letters,
  sent that day, or the solicitor; the solicitor's engagement (FU-1817) started now, with two or three fixed-fee
  quotes to review the Law pages and the terms; this week, the live Google API key and the n8n key rotated, any
  leaked database password checked for reuse and changed where it is, and the openQuran archive's key revoked if you
  remember its provider (FU-1942); the restore drill (FU-1288) after the graceful shutdown (W1235) is deployed, at a
  quiet hour; and the TEST records on the live store kept until the retest, then removed or kept as a demo by you,
  the cloud session never deleting an entity. W1260 recorded each where the work reads it; your acts are on the list
  below, and nothing is charged.
- **Reported on the afternoon of 2026-11-27,** by your local session (UK time): you sent three enquiries for
  fixed-fee quotes at 11:52 to 11:53 to three SRA-regulated firms, Lawdit Solicitors Limited (SRA 382025),
  LegalVision Law UK Ltd (SRA 837339) and Harper James Limited (SRA 612099), the solicitor's row open until a quote
  is accepted (FU-1817); you sent the Cambridge Muslim College letter at 11:53:59, your own act ahead of the hold on
  customer-facing contact, which no longer covers it, the row open until the College answers (FU-1838); the live
  Google API key was already deleted on 2026-11-22 and no n8n API key ever existed, n8n's own local encryption key
  blanked that day, while whether a leaked database password was reused stays unconfirmed and the openQuran archive
  key's provider is still unknown (FU-1942); the UK (.co.uk) domain was registered that day at a UK registrar, its
  first year free, renewing on 2027-11-27 at £22.99 a year before VAT with auto-renew on, its DNS records set but
  not yet settled, the .com's www name given no record, as you decided, the HTTPS front serving only the .com until
  W1250 is deployed, and the outage alert still checking one name; the external model was prepared ahead of the
  deploy, the provider's monthly limit at $26 (£20 at that day's mid-market rate), its key in a Secret Manager
  secret of one version and a service account of the machine's own holding step 13's four roles, the machine not yet
  moved (FU-1943), and the provider's key expires on 2026-12-27 (FU-1946); and your wish for search, the UK domain
  first in the UK and the .com elsewhere, is built by a later round (W1263). W1262 recorded each where the work
  reads it.
- **Ruled on the afternoon of 2026-11-27:** the three decisions of that afternoon and the twenty-one of the Retry 9
  assessment, each taken as recommended, in your words "I want to go with your recommendations.": a www record for
  the .com, which your local session added that day; one Search Console Domain property per domain, both verified
  that day; the Editor role taken off the default compute account once the machine has its own, if nothing else uses
  it (FU-1943); and the precaution the Owner accepted was taken on 2026-11-27 (FU-1942). The gates before anything
  is charged are five: a named reviewer's pass on what is generated; a solicitor's view on consumer status,
  subscription duties and the regulatory line; an accountant's view on VAT and the books; a scholar's view on the
  fee's form; and then the Owner's real-money switch, last. The operating fee is shown to administrators only until
  the retest, which the site passes when the retest-path rounds are landed and deployed and your walk finds none of
  findings 1 to 10 again; the terms open to new entities only, on the day round W1636 lands; and the solicitor's
  written questions gain the operating fee's duties, what erasure does to a living entity, the one sentence for
  invited founders, and agreement acceptance, cancellation and refunds (FU-1817). W1501 recorded each where the work
  reads it, and nothing is charged.
- **Asked and ruled on the evening of 2026-11-27, and ruled on 28 November:** you asked, about 21:20, for each of
  eleven roles (a teacher, an adult learner, a child learner, a scholar, an enterprise participant, a science, a
  law, a care and an employment reviewer, an enterprise founder, and a Foundation or funder) to be filled first by
  an AI persona tester, and ruled, about 22:00, the order: the build complete, the final audit run and landed, its
  arising items closed, only then the AI tester passes in a local sandbox until two in a row find nothing serious,
  then one live pass after a redeploy, then real invitations on your go in January; the first outside reviewer waits
  for the dry passes too, as the cloud session recommended under your standing instruction. Every persona's feedback
  is labelled AI-simulated and counts as no real person's evidence, and no child account exists on the live site.
  Measured that evening, about 22:50: about 59-218 rounds beyond the afternoon's re-measure, and a safety gate:
  FU-1941 and FU-1947, and W1508 and W1507, landed and deployed before the external switch is turned on, or it stays
  off at the 2-4 December sitting. On 28 November you accepted the costed plan for making the repository private,
  option A with a $20 cap, and said yes to the all-rights-reserved notice landing in the first push after 1
  December, your legal name only after the switch; your local session noted that you add the GitHub payment method
  on the switch day, just before step 4, and nothing changes on GitHub without your word. Your rulings R1 to R4:
  future versions all rights reserved; the trade mark filed in your own name after a free attorney session; going
  private, costed first; and sole trader first, with Self Assessment once trading income passes £1,000 in a tax year
  and a company only on the first trigger, no deed or TM16 until then. Compliance and IP work is done in-house, and
  your financial records, address, legal name and personal circumstances never enter a tracked file or a register
  row. Your two reports on the credentials row (your local session's of that evening, and the two priority sites
  deleted) settle both its points, and it closes in W1683's close step (FU-1942). W1683 recorded each where the work
  reads it, and nothing is filed or paid.
- **Ruled on 28 November, about 07:30, and reported that day:** the fourteen decisions and four defaults of the
  07:15 update, each taken as recommended, in your words "I want to go with your recommendations.": the
  all-rights-reserved licence in the next daily push, before 1 December; PR #470 merged on 1 December once every
  check is green; the private-repository switch on 2 to 4 December, once the slim CI is green on main, your payment
  method, the $20 budget with stop-usage and the visibility changed at a quiet hour, W1679 landing that day; the
  attorney session booked this week and the mark filed in your own name by about 19 December; one solicitor's
  engagement scoped to the Law pages, terms and privacy; the letters sent now; the external switch off until the
  Genesis journey's fix and W1682's fixes are deployed, then the key with the £20 cap, rotated before 27 December;
  the ICO fee before the outside reviewer, not needed for the AI testers; no Self Assessment action until trading
  income nears £1,000, with a check of your own first, kept privately; what counts as serious in the AI tester
  passes (P4.2); the sole-trader pack on your local install only; the outside reviewer about mid-January and the
  invitations late January to February, both after the dry passes and the shared records' fix; the teacher
  interviews in December; and the small items when convenient. Your local session reported that day: the four
  letters sent by you on 27 November by e-mail, no answer yet, so the two permission rows close as sent (FU-1188,
  FU-1283) and the scholar letter is that row's ask made (FU-1838), its roster empty until a scholar engages; the
  solicitors' written quotes asked for first and none yet, your second reply going on Monday 1 December (FU-1817); a
  trade mark booking e-mail sent at 10:28 UK time, its reply awaited (FU-2002); your two protected entities
  established and named on your local install, 2 of 2, removal refused, so FU-1165 closes, the second's birth not
  complete (FU-2032); the ICO fee not yet paid; and three facts read on GitHub's own documentation pages, now cited
  at the merge rule in docs/DEPLOYMENT.md. W1696 recorded each where the work reads it, and nothing is filed or
  paid.
- **Ruled on 28 November, about 10:55:** in your words "For build complete my preference is to close all open items
  and rows as much as possible before audit other than that I want to go with your recommendations.": build complete
  means closing all open items and rows as much as possible before the final audit, rows that need you, a deploy, an
  outside party or real use carried into it with a dated note, and you told with the numbers if a week finds more
  rows than it closes (the estimate: build complete about 15-22 December, the audit to early January, the outside
  reviewer about late January to early February, real invitations in February); care, health and children's material
  in an adult or business request kept on the platform, its reason said; your archive and your own fields on your
  local install only; the teaching screen's over-refusals accepted until the teacher interviews; religious teaching
  for another faith not composed, said plainly; your second protected entity's birth finished on the server after
  the first deploy (FU-2032); and the outside reviewer's role kept to its narrow floor. W1696 recorded each where
  the work reads it.
- **Ruled on 28 November, about 14:15:** in your words "Owner decisions I want to go with your recommendations, also
  for testers I want AI Agent reviewers to be carrying out tasks on Workstation that you can replicate for calibration
  for verification and QC of Workstations functionality": the practice passes count as the two clean passes, and what
  a real model writes is judged in the live pass, at most 100 answers; the eleven main tasks as drafted; the consent
  wording approved for made-up tester accounts only, by one command of yours; a festival, "God" or "Muhammad" read as
  teaching only with its story or faith, revisited after the teacher interviews; the Care tool asking what a clinical
  score is for, no answer counting as care; the NEWS2 chart not shown to the reviewing model and no licence asked; the
  old test-stall item closed as not reproduced, with a watchdog in CI; the page-test clean-up closed after about three
  more rounds, the rest one low item; your own install answering this computer only, a setting adding a device; the
  seventeen smaller details and the outside readings going ahead. The AI agent testers carry out real tasks, each run
  replayable for calibration, verification and quality control, and a finding counts only if it reproduces on replay.
  W1740 recorded each where the work reads it.
- **Ruled on 28 November, from about 15:35 to 22:20:** about 15:35, the legal review moved to the new year (documents
  by Friday 8 January 2027), the outside reviewer and the invitations after it; about 17:00, the eight-hour cycles
  extended to 28 February 2027, in your words "Yes to; 28 Feb 2027, at the same steady pace, so the work carries
  straight on"; about 17:15, in your words "I want a complete product as per vision, so complete before audit"; about
  19:10, every plan item built in full before the audit and the whole vision realised; about 19:15, the vision's
  features no item charters built before the audit too; about 19:25, much bigger rounds; about 19:45, speed first, two
  reviews only where a miss could harm or leak and one for records, legal wording, documents, pages and tests; about
  20:45, no further letters until the product is complete and the legal review after build complete, every built
  feature on for you and named reviewers, nothing public, and recitation scoring, AI Ask-a-Scholar, AI with Qur'an
  Arabic and child accounts built and calibrated, not excluded; about 21:40, on your question, recitation scoring and
  AI Ask-a-Scholar labelled AI generated and calibrated autonomously against trusted sources, as recommended unless
  you say otherwise; about 21:50, children given those two too, guardians informed at sign-up; about 22:20, three
  accounts of yours (the administrator, an adult learner and a made-up child learner) in place of a grants system.
  W1740 recorded each where the work reads it.
- **Still yours:**
  - Merge the open pull request from `main-l1fsqo` when you are ready, or ask the cloud session to merge it
    once green, as you did for PR #463, PR #465 and PR #466.
    On the morning of 2026-11-22 you told it to merge PR #467 once W1193c has landed and CI is green; the fresh pull
    request it then opens carries the build rounds.
    On 2026-11-27 you ruled that PR #469 be merged now, your act; it was merged into main that day (f5379530), and
    later rounds go in a new pull request.
    As you ruled on 2026-11-28 (decision 2, W1696): PR #470 is merged on 1 December once every check is green; the
    hold lifts then.
  - The row in step 5: FU-1831, a step there (W1732). FU-1165's step was done on 2026-11-28 and the row is closed (W1696).
  - One line in `.env` on your machine for the legal matter's folder (step 3 of the prompt), if the local
    session has not added it.
  - At the first deploy, restoring the data disk once from its snapshot, watching (FU-1288).
    As you ruled on 2026-11-27, it is made after W1235 (the graceful shutdown) is deployed, at a quiet hour.
    As you ruled on 2026-11-28 (decision 14, W1696): a small item, at the first deploy.
  - At the first deploy, setting the admin password on the release machine and switching sign-in on in its own
    settings (P4.1; the setting W1191 adds), so that it answers from its first boot with its domain, HTTPS and
    sign-in on; the password and the signing secret stay on the machine, never in the repository. Since W1191 the
    domain and sign-in are set together (docs/DEPLOYMENT.md, step 12).
  - Your second calibration run of the Care reviewer, on your machine with a larger local model (seven to eight
    billion parameters, such as llama3.1:8b, if your machine has about 16 GB of memory), when the cloud session
    says its three fixes have landed, and before 2027-01-10 (FU-1831, P5.15).
    As you ruled on the evening of 2026-11-22, it also waits for FU-1822 (whether the reviewer may be shown the
    NEWS2 table), settled first, in 0.5-1 round, before 2027-01-10.
    As you ruled at about 14:15 that day (item 6, W1740): the NEWS2 chart is not shown to the reviewing model and no
    licence is asked, which settles that row's question first (FU-1822); the second run goes ahead on the set as it
    stands, before 2027-01-10. W1732 built that ruling: the reviewer is not shown the chart, since the college's
    terms allow it only unmodified and in colour, and the cases that rely on it say they measure its recall. The
    run's step is in step 5 of the prompt.
  - What no round takes (ruling of 2026-11-19): the deploy on your Google Cloud project, the external-model key,
    and real money, which stays off until a compliance and KYC review by qualified people. On the evening of
    2026-11-20 you recorded outside models and real money as dated boundaries (P4.3, P4.6), so P4 completes
    without either being switched on.
  - One solicitor's engagement before anyone but you is invited (FU-1817): the Law pages before any public
    release, and where other people's data may be kept. As you ruled on 2026-11-22, it also carries written
    questions on the project's licence and title and on the investment-side perimeter, and is to review with you
    the data protection impact assessment to be drafted before any health-related wellbeing entry.
    As you ruled on the morning of 2026-11-22, the solicitor is also to be asked in writing about retention and
    erasure, and you are to approve a record of processing once the solicitor has answered; the deletion-drill
    rounds go ahead either way, with every retention period marked "not decided: the Owner's".
    As you ruled on the evening of 2026-11-22, two more written questions go to it: the Law page's partnership_deed
    template, which stays held meanwhile, and NICE's terms on quoting NG249 1.1.1 verbatim, with nothing changing
    now.
    As you ruled on 2026-11-27, it starts now, with two or three fixed-fee quotes to review the Law pages and the
    terms; the hold on customer-facing contact does not apply to it.
    You sent three enquiries for fixed-fee quotes on 2026-11-27, at 11:52 to 11:53, to Lawdit Solicitors Limited
    (SRA 382025), LegalVision Law UK Ltd (SRA 837339) and Harper James Limited (SRA 612099); the row stays open
    until a quote is accepted.
    As you ruled on 2026-11-28 (decision 5, W1696): one engagement scoped to the Law pages, terms and privacy,
    before anyone but you is invited; two or three fixed-fee quotes; the AI-code ownership (CDPA s.9(3)) and licence
    questions only at little or no extra cost. Your local session reported that day: two of the firms asked for a
    call and you asked for written quotes first; your second reply goes on Monday 1 December; written quotes
    received: none. The row stays open.
    As you ruled at about 14:15 that day (item 3, W1740): the opt-in wording is approved by you after the solicitor,
    and the question whether a learner's dated consent may be kept, without content, after they delete their record is
    asked within this engagement.
    As you directed at about 15:35 that day (W1740): the legal review moves to the new year, the documents together by
    Friday 8 January 2027; you sent the acceptance that afternoon. As you ruled at about 20:45 that day (W1740): no
    further letters until the product is complete; the legal review follows build complete, and you tell the solicitor
    nearer the time.
  - Five to eight short interviews with teachers or tutors before the first offer is chosen (FU-1818). Each ends
    by showing both outputs, labelled, as you ruled on 2026-11-22.
    As you accepted on the evening of 2026-11-22, the interview record format W1201 defines is accepted, and it may
    be written into the notes template.
    As you ruled on 2026-11-27, the interviews are customer-facing contact, held until the site passes a retest of
    your live walk-through.
    As you ruled on 2026-11-28 (decision 13, W1696): the interviews start in December.
    As you ruled at about 10:55 that day (decision 4, W1696): the teaching screen's over-refusals are accepted for
    now, and revisited with what these interviews say.
    As you ruled at about 14:15 that day (item 4, W1740): a festival, "God" or "Muhammad" triggers the teaching screen
    only with its story or faith, revisited after these interviews.
  - Filing the record of the 27 lessons you ratified on 2026-11-22 on the store that holds Change Control, through
    POST /api/v1/method/amendment (FU-1907).
    As you ruled on 2026-11-28 (decision 14, W1696): when convenient. Your local session reported that day that it
    waits until PR #470 is merged into main (1 December) and local-owner takes main, since the batch is on
    main-l1fsqo, and is then filed.
  - Running the credential history scan (W1208) on a full mirror clone on this machine, as you accepted on the
    evening of 2026-11-22, and rotating any value it names that is not yet rotated; your act, later. It stays yours
    after the credentials' row closed on your word, and so does checking the stale branches the cloud session lists
    as holding the leaked values: none is deleted without your explicit word.
  - Asking a scholar or a trusted institute to review what the religious tools hold back for one (FU-1838), as you
    ruled on 2026-11-22.
  - Sending the request to a scholar or a trusted institute, drafted in `docs/letters/SCHOLAR_REVIEW_REQUEST.md`
    (FU-1838): it names no one, so fill in whom it goes to and your name and address, read it through, and
    send it from your own address.
    As you accepted on the evening of 2026-11-22, you fill the blanks and send it as drafted; that is your act,
    later.
    As you ruled on 2026-11-27, the letter to Cambridge Muslim College stays held, as customer-facing contact, until
    the site passes a retest of your live walk-through.
    You sent it on 2026-11-27 at 11:53:59, your own act ahead of that hold, which no longer covers it; the row stays
    open until the College answers.
  - A scholar's reading of the Arabic phrases the content scan holds unclassified (FU-2146, W1970): there is nothing
    to rule now; it waits on the scholar the letter above asks for, and no tester or AI reads them.
    As you ruled on 2026-11-28 (decision 6, W1696): send now; it was sent on 27 November, and your local session
    reported no answer yet that day; the roster stays empty until a scholar engages, and the row stays open.
  - Naming the acoustic model recitation scoring aligns a take with (FU-2163, W1951): open-licensed, run on
    this machine and never an outside service, and never trained, tuned or tested on the reference
    recitations' publisher's content (question 54). Until it is named and its licence is read and entered
    in the register of sources, every real take is answered "not assessed"; the teachers' marked
    recordings (W1952) and a scholar's reading of the scope's wording (question 53) wait on the people you
    name.
  - Supplying the recitations marked by qualified teachers (FU-2173, W1952): the set in the data folder
    (recitation_calibration_set.json, never committed), recordings kept off the
    repository, each with its reciter's consent record, at least two teachers with the qualification you
    enter for each, and each rule instance marked by two or more of them; then
    `python scripts/recitation_calibration.py generate --audio-dir <the recordings' folder>` and `check` on
    this machine. Until then no rule is calibrated and no finding may reach a learner.
  - After the first deploy, the channel test and the price test the canvas names first, each your act; the same
    row carries three measures the metrics document defers, not yet scheduled (FU-1839).
  - The price test (FU-1839), as you ruled on 2026-11-27: model C is the launch hypothesis, and the test compares
    £8, £12 and £18, in interviews; it is customer-facing contact, held until the site passes a retest of your live
    walk-through.
    As you ruled on 2026-11-28 (decision 14, W1696): a small item, after the deploy.
  - Creating the external model's key at the provider and setting a monthly spend cap of £20 there, once W1242,
    W1242c and W1258 are deployed (FU-1943), as you ruled on 2026-11-27: a small model from the provider the gateway
    already supports (Anthropic), the platform's hourly cap kept. The key is held only where the release machine
    reads it, never in chat or a file, and the switch stays yours; the cloud session gives the exact names and
    values then.
    Done ahead of the deploy on 2026-11-27: the monthly limit at $26 (£20), the key in a Secret Manager secret of
    one version, and a service account of the machine's own with step 13's four roles; moving the machine onto it
    and the three metadata keys wait for the deploy.
    As you ruled on 2026-11-28 (decision 7, W1696): the external switch stays off until FU-1996 is fixed and W1682's
    safety fixes (FU-1941, FU-1947) are deployed; then the key with the £20 cap.
  - The TEST records on the live store, kept until the retest of your live walk-through, as you ruled on 2026-11-27;
    after it you remove them or keep them as a demo. The cloud session never deletes an entity.
  - Before 2026-12-27, when the external model's key expires: a new key at the provider, added to its Secret Manager
    secret as a new version, never in chat or a file (FU-1946). Tell the cloud session the date, never the value.
    As you ruled on 2026-11-28 (decision 7, W1696): rotated before 27 December.
  - Re-checking the UK (.co.uk) domain's DNS once 24 to 48 hours have passed since 2026-11-27, and opening a support
    ticket with the registrar if its own nameservers still give mixed answers after 48 hours.
  - In early January 2027, after the final audit: inviting the first outside reviewer (FU-1990). The day's steps are
    in `docs/OUTSIDE_REVIEWER_CHECKLIST.md`: the four [CONFIRM] lines of the reply saved in your mail, then, once
    they reply yes, their account on the invite page (W1671) with the reviewer role (W1672), and the single-use
    link, valid 72 hours, sent from your own email. The first-sign-in notice is a draft for your approval
    (`docs/business/INVITED_TESTER_NOTICE_DRAFT.md`). Invitations stay held until you say go.
    As you ruled on 2026-11-27 (about 22:00), with the cloud session's recommendation: it also waits for two AI
    tester passes in a row that find nothing serious. From 28 November, it also waits for the ICO data protection
    fee, paid before the first outside user, and the reviewer gets the live site only.
    As you ruled on 2026-11-28 (decision 12, W1696): it waits for the dry AI tester passes and the fix of the shared
    records (FU-1994), about mid-January; and, decision 8, for the ICO fee.
    As you ruled at about 10:55 that day (decisions 7 and 1, W1696): the reviewer's role keeps its narrow floor,
    with no agent hub or internal ledgers, even for their own records; the estimate puts the invitation about late
    January to early February.
    As you directed at about 15:35 that day (W1740): the outside reviewer comes only after the legal review, which
    since about 20:45 follows build complete.
  - In January 2027, once two AI tester passes in a row have found nothing serious and the live pass has run after
    the redeploy: your go for the first real invitations to the eleven roles (FU-1998). Until you say go, no round
    sends one.
    As you ruled on 2026-11-28 (decision 12, W1696): the invitations wait for the dry AI passes and the fix of the
    shared records (FU-1994): late January to February.
    As you ruled at about 10:55 that day (decision 1, W1696): the estimate puts the real invitations in February.
    As you ruled at about 14:15 that day (W1740): the passes count only calibrated testers and findings that reproduce
    on replay; for the live pass, ten made-up tester accounts made from your machine, their passwords never in the
    repository or chat, a made-up word you are given kept in a record of your own, the accounts revoked after it. As
    you directed at about 15:35 that day (W1740): every outside invitation waits until after the legal review. As you
    ruled at about 20:45 that day (W1740): the invitations wait until after the legal review, which follows build
    complete; nothing is released to the public meanwhile.
  - Before the first outside user, the first outside reviewer included: paying the ICO data protection fee
    (FU-1999), yourself, on the ICO's own page. Tell the cloud session the date, never a reference.
    As you ruled on 2026-11-28 (decision 8, W1696): £47 by direct debit, before the outside reviewer; not needed for
    the AI testers. Not yet paid, as your local session reported that day.
    As your local session reported at about 15:36 that day (W1740): a question to the ICO fee team was sent;
    registration waits for its reply.
  - Once trading income passes £1,000 in a tax year: registering for Self Assessment (FU-2000), yourself, with HMRC;
    a company is formed instead on the first trigger (R4). Tell the cloud session the date, never the reference.
    As you ruled on 2026-11-28 (decision 9, W1696): no action until trading income nears £1,000 in a tax year; a
    check of your own first, kept privately.
  - Filing the UK word mark IDBO in your own name, in classes 9, 35, 41 and 42, after a free 30-minute attorney
    session (FU-2002), and searching the register again two days before (FU-2003), as you ruled on 2026-11-28. The
    steps are in `docs/business/NAME_AND_BRAND_SCREEN.md`, section 4, and the draft specification is
    `docs/business/TRADE_MARK_SPECIFICATION_DRAFT.md`; the application number stays outside the repository.
    As you ruled on 2026-11-28 (decision 4, W1696): the free session booked this week (a reminder on 3 December),
    with the ten questions; the filing by about 19 December (£385), the search two days before. Your local session
    reported that day a booking e-mail sent at 10:28 UK time to a CITMA-directory firm, its reply awaited, and a
    second firm's draft kept unsent as a backup.
  - On the server after the first deploy: finishing the birth of your second protected entity, where a larger model
    can serve its design, commercialisation and operations stages (FU-2032), as you ruled on 2026-11-28 (W1696); it
    stays named and protected, and no entity is deleted.
  - Once round W1729 lands: one command of yours approving the draft consent wording for made-up tester accounts only,
    so the AI passes can run, as you ruled at about 14:15 on 28 November (item 3, W1740).
  - When convenient: asking the Quran Foundation, through your developer account, whether a commentary may be shown
    word for word; nothing is shown meanwhile, as you ruled at about 14:15 on 28 November (W1740).
  - Once round W1950 lands: making your three accounts by your command, the existing administrator, an adult learner
    and a made-up child learner with your adult account as guardian, as you ruled at about 22:20 on 28 November
    (W1740); reviewers later get the same kinds by the same command.
  - Naming the safeguarding lead (FU-2076, W1958): until you name one (your question 50's list), a child's
    "tell someone" message is kept in the queue and read by the administrator, and the child's page says so
    and shows the urgent routes. Recommended: name the lead before any real child is admitted.
  - Supplying the licensed Quran text file for the AI's quotes (FU-2164, W1956): until it is in the tree and pinned,
    every Arabic quote an AI makes is withheld; the scholar you engage confirms its edition. No tester or AI supplies it.
  - Choosing what the recirculation pre-flight says when an action fails (FU-2208, W2101): today it hands back
    the simulated Regulator's "repaired" answer; keep the call and have it say not repaired, or let the
    failure stand. It runs only when the heartbeat's recirculation loop is switched on.
  - Supplying a licensed or authored 3D model for the articulation view (FU-2217, W1918): until it is supplied with
    its own row in docs/SOURCES.json, the view draws an authored placeholder figure, labelled as one. No tester or
    AI supplies it.
  - Answering HQ2 (FU-2220, W2202): whether a seat's person fill may carry an engagement kind, start,
    review-by and end dates and your dated attestation that the person agreed; until you say yes in words a
    seat keeps a display label and an account id only, with its state. Recommended: yes, after the
    solicitor's view (HQ9).
  - Choosing the scholarly providers (FU-2297, W2304): which providers the platform may read published records
    from, each with your dated decision. Recommended: Crossref and Europe PMC first, four more next,
    scraping and licensed indexes never. Nothing is sent until you decide and turn it on at the machine.
  - Reading the two providers' terms (FU-2298, W2304): Crossref's and Europe PMC's terms pages and API
    documentation were not read (the round's environment refused their hosts); until they are, nothing
    is admitted.
  - Deciding OD-V0 (FU-2299, W2822), from the assurance mandate (Phase 13): Adopt the assurance phase (P13) in its
    lean form: seven rounds and a small addition to the audit's opening round before the final audit, six rounds of
    scripts and documents after it, the rest of the mandate kept as a list of ideas for later. Recommended: yes, as
    designed. Default if you say nothing: this split (W2822 charters Phase 13 on it). Needed by: before the first
    round (V01, about 8 December), which may start on the default.
  - Deciding OD-V1 (FU-2300, W2822), from the assurance mandate (Phase 13): Who holds the hidden test cases
    (holdouts) that the audit is checked against. Recommended: the Owner holds them: a secret made by one command at
    the Owner's own terminal, never typed into or seen by an AI session, kept in the Owner's password manager with a
    printed recovery sheet; the repository keeps only a fingerprint of it; the Owner runs the hidden test at the
    audit's opening, once per configuration; afterwards the set is used up and may be revealed; a lost secret is
    replaced before the audit at no other cost. Optional extra: a second, hand-written hidden set. Default if you
    say nothing: Owner-held seeded holdouts only, used up after the audit. Needed by: before the audit's opening
    (about early January).
  - Deciding OD-V2 (FU-2301, W2822), from the assurance mandate (Phase 13): What to do with the mandate's reserve of
    about £10,000 (£10,183 with contingency) and its professional fee ranges. Recommended: treat them as another
    model's unsourced estimates (the check found no source for any of them): not plan figures, nothing budgeted from
    them; once the product is complete, get two or three fixed-fee quotes from each professional the Owner chooses.
    Default if you say nothing: nothing committed. Needed by: after the audit.
  - Deciding OD-V3 (FU-2302, W2822), from the assurance mandate (Phase 13): Which outside professionals, and in what
    order. Recommended: every one is an outside engagement that waits for the Owner: nothing is sent and no one is
    engaged until the product is complete, unless the Owner rules an exception; then the solicitor first (pack about
    27 January, as planned), a safeguarding reviewer before children's features open beyond review accounts, a
    penetration test after the redeploy and before any public audience, others only when their feature is about to
    go public. Dossiers are prepared after the audit and sent by no one but the Owner. Default if you say nothing:
    the solicitor only, as already planned, after build complete. Needed by: after the audit.
  - Deciding OD-V4 (FU-2303, W2822), from the assurance mandate (Phase 13): Whether to offer this assurance work as
    a paid service to others. Recommended: not now: people could rely on it as professional assurance, with
    negligence and misrepresentation risk. Default if you say nothing: not planned. Needed by: no date.
  - Deciding OD-V5 (FU-2304, W2822), from the assurance mandate (Phase 13): Whether to apply for Cyber Essentials at
    the government's 75% discount (gov.uk, 3 November 2026: as little as £80 and no more than £125 plus VAT for a
    small business not certified in the last four years), available until March 2027 or until the funding runs out.
    Recommended: applying is an outside engagement, so it waits for build complete unless the Owner rules an
    exception; decide just after build complete (about 6-7 January), which still meets the March deadline in the
    middle case; rule an exception now only to guard against the funding running out early or if the slow case
    appears; check the exact date on gov.uk before deciding. Default if you say nothing: not applied. Needed by:
    before the discount ends (March 2027, or earlier if the funding runs out).
  - Deciding OD-V6 (FU-2305, W2822), from the assurance mandate (Phase 13): Whether to add developer scanning tools
    (Hypothesis, Bandit, Semgrep and similar). Recommended: none added; the Python dependency check is run online on
    the Owner's machine and checked offline, the same pattern as the npm audit (W2706). Default if you say nothing:
    none added. Needed by: no date.
  - Deciding OD-V7 (FU-2306, W2822), from the assurance mandate (Phase 13): One severity scale for the audit's
    findings (gate C) and the AI testers' "serious". Recommended: critical (harm, a leak, money, a child, religious
    content), high (a promised function wrong), medium, low; "serious" means critical or high. Default if you say
    nothing: the proposed scale. Needed by: before the gates round (V05, W2805) lands, about mid-December.
  - Deciding OD-V8 (FU-2307, W2822), from the assurance mandate (Phase 13): Whether a different AI model is used for
    the checker that challenges the audit's findings. Recommended: use one only where the audit tool offers one;
    otherwise the record says plainly "same model: errors may be shared". Default if you say nothing: record only.
    Needed by: no date.
  - Deciding OD-V9 (FU-2308, W2822), from the assurance mandate (Phase 13): What level of assurance to claim at a
    first public release. Recommended: automated checks plus separated AI agents (said to share one model's blind
    spots), plus whichever professionals the Owner has engaged, within their scope; never a certification the
    product does not hold. Default if you say nothing: as recommended. Needed by: at release.
  - Deciding OD-V10 (FU-2309, W2822), from the assurance mandate (Phase 13): The first outside reviewer's invitation
    in early 2027. Recommended: it stays conditional: after the audit, its arising items, the AI tester passes and
    the reproduction bundle (V12). Default if you say nothing: conditional. Needed by: after the AI tester passes.
  - Deciding OD-V11 (FU-2310, W2822), from the assurance mandate (Phase 13): Whether a later public release may be
    decided feature by feature (an unsigned item on one feature not blocking another). Recommended: not now: the
    current rule (any unsigned item blocks public release) stands; revisit at the first public release. Default if
    you say nothing: the current all-or-nothing rule. Needed by: at release.
  - Deciding OD-M0 (FU-2394, W3024), from the MCP mandate (Phase 14): Add Phase 14 for MCP, now with everything built
    before the audit as the Owner's rulings of 6 December (about 17:45 and 18:05) apply it: the core and phases B-F
    built and tested locally, every activation off. Recommended: yes, as designed and as those rulings apply it; the
    other model's 75-day programme is not adopted. Default if you say nothing: as chartered (W3024 charters Phase 14
    on it). Needed by: before the read-only server round (MCP-A03, about mid-December).
  - Deciding OD-M2 (FU-2395, W3024), from the MCP mandate (Phase 14): Let the Owner's own AI desktop app read the
    Workstation through MCP, on the Owner's own machine only (platform facts and the Owner's entities' facts; never
    people's words, religion, care, children's or legal material). Recommended: admit it when the Owner wants to use
    it, by recording the dated permission row mcp_host_owner_machine and then making a grant at the Owner's own
    terminal. Default if you say nothing: not admitted: built and tested, it refuses to start. Needed by: any time;
    the Owner's dated row.
  - Deciding OD-M3 (FU-2396, W3024), from the MCP mandate (Phase 14): Record the protocol test runs: about 20 minutes
    on the Owner's own machine at sitting (2), after round B04; the official MCP package is installed into a throwaway
    folder outside the project and run locally; folder paths, user name and machine name are replaced by placeholders
    before anything is saved. Recommended: do it at sitting (2), about Monday 4 January. Default if you say nothing:
    not recorded: the plan says not recorded (the Owner's step) and never claims it passed. Needed by: before the last
    round before the audit (M48, early January).
    How, once MCP-A03 and MCP-A04 have landed (W2902 built the tool; until then it says which round each direction
    waits for and writes nothing): make a throwaway folder outside the clone, create a venv there and install the
    official SDK into it (`pip install mcp`), never into the clone's own venv (the tool refuses to run from the
    clone's venv, and refuses if `mcp` is importable there). Then, from the clone, run that folder's python:
    `<throwaway folder>/venv/bin/python scripts/mcp_conformance.py record` (on Windows
    `<throwaway folder>\venv\Scripts\python.exe scripts\mcp_conformance.py record`). It talks to the Workstation over
    stdio only, nothing is sent anywhere, and before saving it replaces your folder paths, user name, machine name and
    timestamps with placeholders, re-scans the result with the privacy screen and refuses to save if anything
    remains. It writes docs/MCP_CONFORMANCE.json itself (recorded by "the Owner's run (script)", with the SDK's MIT
    notice). Then, in the clone's own venv, `python scripts/mcp_conformance.py check`, and commit that one file on your
    branch. Delete the throwaway folder afterwards.
  - Deciding OD-M5 (FU-2397, W3024), from the MCP mandate (Phase 14): Entities sharing tools with each other through
    federation agreements. Recommended: the mechanism is built before the audit (MCP-C01) and none is made; each
    agreement needs both owners' decisions, with the Owner's HQ12 answer as precedent. Default if you say nothing:
    none made. Needed by: with HQ12.
  - Deciding OD-M6 (FU-2398, W3024), from the MCP mandate (Phase 14): Remote MCP (over the internet, with sign-in).
    Recommended: built before the audit with its listener off; switched on only after sign-in is on in a deployment
    (the Owner's switch) and a penetration test before any public audience. Default if you say nothing: off. Needed
    by: at the redeploy.
  - Deciding OD-M7 (FU-2399, W3024), from the MCP mandate (Phase 14): Named connectors (for example a code host, an
    office suite or a mail service). Recommended: each is an outside engagement (an account and its terms) that waits
    for the Owner: after completion, one at a time, chosen by the Owner; until then the connector kit works against
    local reference servers only. Default if you say nothing: none made. Needed by: after completion.
  - Deciding OD-M8 (FU-2400, W3024), from the MCP mandate (Phase 14): Listing the Workstation in the public MCP
    registry. Recommended: an outward communication: only after completion and the Owner's go; the entry is prepared
    and never sent. Default if you say nothing: not listed. Needed by: after completion.
  - Deciding OD-M9 (FU-2401, W3024), from the MCP mandate (Phase 14): An AI suggesting an MCP server or tool.
    Recommended: recorded as a suggestion only: admitting a server is always the Owner's dated row, and approving a
    call always a person's decision, never a machine's. Default if you say nothing: as recommended. Needed by: no
    date.
  - Deciding OD-O0 (FU-2402, W3024), from the continual-update mandate (Phase 15): Adopt Phase 15 as the
    continual-update process, all of it built before the audit. Recommended: yes, as amended: eight rounds plus one
    fix, about 80 builder-days, as the Owner's 17:50 and 18:05 rulings asked. Default if you say nothing: as designed
    (W3024 charters Phase 15 on it). Needed by: before the first lifecycle round (OS-01a, about Wednesday 16
    December).
  - Deciding OD-O1 (FU-2403, W3024), from the continual-update mandate (Phase 15): Only a person approves a high-risk
    change. Recommended: a reviewing model's approval, and the platform-health rule's verdict, on a high-risk or
    critical change are recorded only as recommendations; the Board ratifies only a person's approval (the fix W3000).
    Default if you say nothing: as recommended. Needed by: w3000.
  - Deciding OD-O5 (FU-2404, W3024), from the continual-update mandate (Phase 15): The Owner's search and watch
    sittings. Recommended: two sittings (OD-R6), then the watch monthly and before any redeploy; a project counts as
    stale after 18 months with no release (a named setting). Default if you say nothing: as recommended. Needed by:
    about Monday 21 December.
  - Deciding OD-O6 (FU-2405, W3024), from the continual-update mandate (Phase 15): Confirm the corrections to the
    other model's directive. Recommended: recitation scoring stays as the Owner ruled (P6.16, P6.18); choices are made
    by comparison against what is in use, never by a weighted score; the merging and training mechanisms are built
    (18:05) and outside-model output is never used as training data. Default if you say nothing: as recommended.
    Needed by: no date.
  - Deciding OD-O7 (FU-2406, W3024), from the continual-update mandate (Phase 15): Two declared packages are installed
    but used by no code; two others the check named come in with other packages and must stay. Recommended: removing
    the two is the Owner's word; until then each is a row only. Default if you say nothing: rows only. Needed by: no
    date.
  - Deciding OD-O8 (FU-2407, W3024), from the continual-update mandate (Phase 15): A loop's verified mark on work a
    person commissioned. Recommended: held as verified by the loop, waiting for a person to accept it: no machine
    closes a person's work. Default if you say nothing: held for a person. Needed by: w3000.
  - Deciding OD-R0 (FU-2408, W3024), from the build-before-audit re-plan (Phases 14 and 15): Whether build work
    includes the assurance scripts and registers that do not need the audit (V08a-V13) and every MCP phase's code with
    its switch off. Recommended: yes, as the re-plan classifies them. Default if you say nothing: as classified.
    Needed by: now (V11 may start about Monday 14 December).
  - Deciding OD-R1 (FU-2409, W3024), from the build-before-audit re-plan (Phases 14 and 15): MCP's official library
    (this carries OD-M1). Recommended: switch to the official MCP library in round B01, before the audit, so its
    changes are tested before the audit and not after. Default if you say nothing: yes. Needed by: before B01 (about
    Thursday 17 December).
  - Deciding OD-R2 (FU-2410, W3024), from the build-before-audit re-plan (Phases 14 and 15): Which MCP protocol
    revision (this carries OD-M4). Recommended: move to the 15 December revision before the audit if it is published
    by about Monday 21 December; otherwise build on the July 2026 revision and record not published. Default if you
    say nothing: as recommended. Needed by: about Monday 21 December.
  - Deciding OD-R3 (FU-2411, W3024), from the build-before-audit re-plan (Phases 14 and 15): How remote AI apps sign
    in. Recommended: with a token the platform issues, only for apps the Owner lists in advance; the sign-in pages
    exist only while the Owner has remote access switched on. Default if you say nothing: as recommended. Needed by:
    before B03 (about Tuesday 22 December).
  - Deciding OD-R6 (FU-2412, W3024), from the build-before-audit re-plan (Phases 14 and 15): Two sittings: (1) about
    Monday 21 - Wednesday 23 December, about 1.5 hours: the Python dependency check, the capability search for every
    lead the library, agent and service rounds need, and fetching pinned agent programs and layout files with their
    checksums; (2) about Monday 4 January, about 1 hour: the capability watch and the MCP protocol test recordings.
    Recommended: both, as described; no AI can type the record of either sitting. Default if you say nothing: each
    recorded not recorded: the Owner's step, if not done; a library, agent or service round cannot start before
    sitting (1) writes its lead row. Needed by: (1) about Monday 21 December; (2) about Monday 4 January.
  - Deciding OD-B2 (FU-2413, W3024), from the business migration mandate (Phase 16): May the Owner's own real business
    records be imported on the Owner's single-person install before completion. Recommended: not before completion:
    made-up data only until the Owner switches sign-in on and records the Owner's word; then the Owner's own install
    may take the Owner's own records, like the sole-trader pack. Default if you say nothing: made-up data only. Needed
    by: after completion.
  - Deciding OD-B3 (FU-2414, W3024), from the business migration mandate (Phase 16): Should the platform itself pull
    records from other systems (databases, web services, file servers). Recommended: build it switched off (one
    protected switch), tested only against stand-ins on this machine; switching it on is new outbound access and the
    Owner's decision after completion. Default if you say nothing: built, off. Needed by: after completion.
  - Deciding OD-B5 (FU-2415, W3024), from the business migration mandate (Phase 16): A database for large imports.
    Recommended: no: imports go into the existing file stores in batches; a measured need reopens it (P4.4, OD-N3).
    Default if you say nothing: not built. Needed by: no date.
  - Deciding OD-B8 (FU-2416, W3024), from the business migration mandate (Phase 16): Is migration a priced service,
    and is it the main way customers arrive. Recommended: not priced until release; estimated and actual effort
    recorded side by side, never a price or a free promise; the commercial positioning is the Owner's. Default if you
    say nothing: not priced. Needed by: at release.
  - Deciding OD-B9 (FU-2417, W3024), from the business migration mandate (Phase 16): Which kinds of database the
    platform can read. Recommended: sQLite, PostgreSQL and MySQL or MariaDB built (permissive driver licences, each in
    its own environment, licences read at sitting (1)); SQL Server, Oracle and MongoDB recorded as candidates only.
    Default if you say nothing: as recommended. Needed by: the Owner's sitting (1), about Monday 21 December.
  - Deciding OD-B10 (FU-2418, W3024), from the business migration mandate (Phase 16): A downloadable migration program
    for customers' own computers. Recommended: not before completion: it needs a code-signing certificate (a purchase,
    which the 23:00 ruling leaves the Owner's), and an unsigned program should not be offered; customers upload files
    meanwhile. Default if you say nothing: not built. Needed by: after completion.
  - Deciding OD-B11 (FU-2419, W3024), from the business migration mandate (Phase 16): The Owner's optional live check
    of the database and file-server readers. Recommended: about 30 minutes at the Owner's own machine: local test
    databases and a local file server with test data; nothing leaves the machine; folder paths and names scrubbed.
    Default if you say nothing: not recorded: the Owner's step. Needed by: about Friday 8 - Sunday 10 January (before
    M48).
  - Deciding OD-B12 (FU-2420, W3024), from the business migration mandate (Phase 16): What must be true before a real
    customer's records are imported (a list of conditions, not a question). Recommended: sign-in on; FU-2185 and
    FU-2088 confirmed closed; a signed controller-processor contract and the data protection impact assessment read by
    the solicitor; a professional's review for finance; the Owner's dated record. Default if you say nothing: as
    listed. Needed by: after completion.
  - Deciding FU-2424 (W3102 review 2): a record that states no time, in a store many people write (the week
    entries, the holds, the rosters, the GMP records, the fund, a change), is no one's since W3102, so its real owner
    has no way in. Whether an administrator may bind one named record to one account with a typed reason (kept in
    the admin actions history, never by machine; a week entry only on its writer's own word), and whether the W2707
    migration may still bind an untimed hold by its file's time. Default if you say nothing: such records stay no
    one's (kept, never deleted).
  - Deciding FU-2453 (W2808 review 2): your release manifests and outside documents are proved yours only by this
    machine (a fingerprint typed at a terminal, the platform's own user, a store no one else can write), not by a
    signature. Whether each record carries your signature by a key kept off the machine (no outside service), its
    public half pinned in the tree and changed only by a reviewed commit, the reader naming nothing whose signature
    does not verify; and where that key is kept and how it is backed up. Default if you say nothing: no signature;
    the machine's checks stand.
- **Settled on 2026-11-20:** the five places that named your Windows home folder (FU-1286, closed W1180), each
  as you accepted that day: `venv/` was untracked on your machine (7afa4aa9, merged into `main-l1fsqo` at
  07fb9817), the folder kept on your disk; the three permissions in `.claude/settings.json` were removed in the
  cloud session (W1176); the pinned fidelity ledgers and `_archive/` stay as they are; and the audit record
  (docs/fidelity_runs/ledger_v14_W639_375c5ffb.json) was edited in the cloud session on 2026-11-20, on your
  go-ahead naming it (W1175).
- **Settled on 2026-11-21:** the Care reviewer's first calibration run (FU-1054, closed W1188), made on your
  machine through the agent's own door with the local model (llama3.2): run cal-8c7430765c left five cases
  unanswered, caught 5 of 10 planted cases and raised 4 false alarms in 6 clean ones, so it calibrates nothing
  and the reviewer is uncalibrated. It was committed (c657e2a7) and merged at c76809a8, and what it missed is
  FU-1831.
- **Settled on 2026-11-22:** five rows, each closed in W1234 from your reports that day: the uptime check on
  `/health` from outside the release machine, set up that day, and its drill with you watching (FU-1095); the
  domain, registered and pointed at the machine's fixed address, with HTTPS and sign-in on (FU-1289); your decisions
  on the 38 lessons a local session listed from this machine's notes, 27 ratified and now in the method and 11 not,
  each with its reason at P5.14 (FU-1840); and the Quran Foundation's developer terms and privacy packet read whole,
  the existing pre-production account kept (FU-1882); and the credentials W729 redacted, closed on your word
  (FU-1837), with two left unconfirmed: whether the leaked database passwords were used elsewhere, and the openQuran
  archive's key; if either password may be in use elsewhere, change it there.
- **Settled on 2026-11-27:** the credentials of ruling 7 (FU-1942, closed W1683), from your reports that day: the
  Google API key and the n8n key needed nothing more; that evening you made the reuse check and the changes
  yourself, your local session reading the screen only, and the two priority sites still flagged were deleted; and
  the openQuran archive key's provider is almost certainly OpenAI or Google Cloud, at both of which every key of
  that period is dead, so nothing is left to revoke. The credential history scan (W1208) and the stale branches stay
  yours.
- **Settled on 2026-11-28:** three rows, each closed in W1696 from your local session's reports that day: the two
  permission letters (FU-1188) and the audio dataset's request (FU-1283), sent by you on 2026-11-27, no answer yet,
  and nothing used until a written answer grants it; and your two protected entities, established and named on your
  local install, 2 of 2, removal refused (FU-1165), the second's birth still to be finished on the server after the
  first deploy (FU-2032, open).
