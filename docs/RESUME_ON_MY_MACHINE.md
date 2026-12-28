# Resume on my machine — the one prompt to paste

When you want to continue locally, open Claude Code (Claude Opus 5.5) **in your local clone** (`~\Workstation`)
and paste the block below as your first message. Nothing else is needed.

Updated 2026-12-12 (W1131, W1164, W1184, W1187, W1188, W1190, W1191, W1192, W1193, W1193b, W1193c, W1199, W1193d, W1234, W1260, W1262, W1501, W1670, W1683, W1684, W1696, W1740, W1732, W3401, W3402, W3403, W3404). The cloud session works in 8-hour cycles into December, until the plan's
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
   pip install -r requirements.txt pytest pytest-xdist==3.8.0, then npm ci at the repo root (never npm install
   inside apps/workstation-superapp: it writes a second lock file).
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
   - G04 (V11, OS-01b): my two sittings, which only this machine can run and which refuse in CI, on the release
     machine and inside an agent session, so I type them myself in a plain terminal, not through Claude Code.
     Sitting (1), about 21-23 December (FU-2412; your ruling of 12 December set Sitting 1 about 22 December and
     Sitting 2 about 15 January, docs/OWNER_SITTINGS.md): python scripts/dependency_audit.py --write-pip --online (OSV
     for advisories and PyPI for each installed Python package's licence; only package names and versions leave
     this machine), then a reason for each open advisory in docs/DEPENDENCY_AUDIT.json, or my acceptance of one
     with python scripts/dependency_audit.py --accept --ecosystem pypi --package NAME --advisory ID --reason
     "WORDS" (I type the id again); then, for each gap a library, agent or service round needs, python
     scripts/capability_watch.py search --online --gap FU-#### --kind library --function "FUNCTION"
     --candidates NAME (a model: --kind model --hub <the repository id>; the repository id stays in data/ and only its slot
     and keyed tag reach the register; the native pool's own models, FU-2748: --kind model --gap FU-2748 --function
     "small local model" --pool <each model's repository id, all in one command>). Sitting (2), about 4 January, then monthly and before any redeploy:
     python scripts/capability_watch.py watch --online --native-ai http://localhost:8000 (it raises register
     rows and changes nothing). After either: python scripts/capability_watch.py check and python
     scripts/dependency_audit.py --check, then commit the records on my branch and push.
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
  moved (FU-1943), and the provider's key expires on 2026-12-27 (FU-1946); replaced on 2026-12-23, the new key
  expiring on 1 January 2028 (FU-3035); and your wish for search, the UK domain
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
- **Ruled on 11 December, about 21:40:** in your words "I want to go with all your recommendations, ensure pre release
  to public everything is build complete product": every recommendation of the paper of open decisions put to you that
  day accepted, groups A to G with C30, C31, E13 and G7 added later, and every default confirmed except where that paper
  says otherwise (G1). Among them: an Owner-only local preview of the whole product; public release feature by
  feature (B1); a first launch for adults only with virtual money only (B2); the solicitor the only outside professional before
  launch (B3); a low-cost UK street address rented before public launch (B7); no fix approved by the immune reflex
  itself (C1); no real money at launch (D1); children's features held from the public, you named the safeguarding lead
  for review and preview (E1 to E3); text-exact religious features signed off by your own dated record if no scholar has
  answered (E5); and everything built before public release. W3401 recorded each where the work reads it: thirty-six
  rows closed, seven moved to the item that builds each, and the rows that still need an act of yours kept below with a
  dated line.
- **Ruled on 12 December, about 12:20:** in your words "go with your recommendations": the recommendations put to you
  in chat that day for the decisions waiting on you accepted. Two sittings at your own machine, about 2 hours each,
  with the checklist in docs/OWNER_SITTINGS.md: Sitting 1 about Tuesday 22 December, Sitting 2 at build complete about
  Friday 15 January, before the audit (OD-R6); the MCP protocol test runs at Sitting 1 (OD-M3); a customer's
  emergency-access notice always on, the Board's window 72 hours; one signing key held only on your laptop, set up at
  Sitting 1; Docling approved for install at Sitting 1, SimPy and OR-Tools at G40, statsmodels and Pint after launch;
  you the named safeguarding lead now, training after build complete and before invitations. W3402 recorded each,
  fixed FU-2208 and closed FU-2620 as not applicable.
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
  - At the first deploy, the server fetching the 150 chosen duas' texts itself, for review accounts only (FU-2992;
    your ruling of 23 Dec 2026: all as recommended, decision sheet A18): the steps are in docs/DEPLOYMENT.md, "The
    Owner's acts at the first deploy of the finished build". The public sees nothing until a scholar approves each
    entry (FU-2991).
  - At the first deploy, filing the record of the 27 lessons you ratified on 2026-11-22 on the server's store, which
    holds Change Control (FU-1907; your ruling of 2026-12-18, item 3). The request is already built and passes the
    route's own checks.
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
    Tried at your laptop sitting F on 2026-12-23 and stopped there: the laptop has 8 GB of memory and no model of
    seven to eight billion parameters, so no run was made. It needs a machine with about 16 GB, before 2027-01-10
    (G92).
  - Whether to admit a published commentary (tafsir) of the Quran Foundation's (FU-1081): read on 2026-12-23, no
    licence for any particular commentary was found; nothing is shown until you admit one (G92).
  - Real customers after launch (FU-2922): ruled on 2026-12-23, "yes to all four (on the recommendation)"; until
    sign-in is on, an entity's customers stay made-up only (G92).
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
    As you ruled on 11 December (decision B3, W3401): the solicitor only before launch: one fixed-fee review (£500 +
    VAT, accepted on 28 November) of the privacy notice, the terms, the Law pages and a short look at the data
    protection impact assessment, sent once at build complete; every other outside check is deferred with its trigger.
    Under D1 nothing is charged until the same review has covered the terms' 14-day cancellation right and the
    subscription rules. Sending the documents and the engagement are the Owner's acts; the row stays open.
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
    As you ruled on 11 December (decision B6, W3401): the teacher interviews are deferred until after launch; their
    trigger: before a paid teaching offer is chosen. The interviews are the Owner's act after launch; the row stays
    open.
  - Filing the record of the 27 lessons you ratified on 2026-11-22 on the store that holds Change Control, through
    POST /api/v1/method/amendment (FU-1907).
    As you ruled on 2026-11-28 (decision 14, W1696): when convenient. Your local session reported that day that it
    waits until PR #470 is merged into main (1 December) and local-owner takes main, since the batch is on
    main-l1fsqo, and is then filed.
    As you ruled on 11 December (decision G5, W3401): yes: the batch is filed at the next laptop sitting, about 5
    minutes. The filing is the Owner's act; the row stays open until it is filed.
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
    As you ruled on 11 December (decision E4 and E5, W3401): at build complete the scholar is asked for a short launch
    list first: confirm the Qur'an edition and review the fixed wording of the religious features chosen for launch;
    the full list of 20 items follows after launch. If no scholar has answered by launch, the Owner may sign off
    text-exact features (the verbatim licensed text, its search and the memorisation tools) by the Owner's own dated
    record, and AI-written religious features stay held until a scholar signs them off (E5 amends the 5 December rule
    that the scholar's list gates every religious item). Asking the scholar is the Owner's act; the row stays open
    until a scholar engages.
  - A scholar's reading of the Arabic phrases the content scan holds unclassified (FU-2146, W1970): there is nothing
    to rule now; it waits on the scholar the letter above asks for, and no tester or AI reads them.
    As you ruled on 2026-11-28 (decision 6, W1696): send now; it was sent on 27 November, and your local session
    reported no answer yet that day; the roster stays empty until a scholar engages, and the row stays open.
    As you ruled on 11 December (decision E9, W3401): deferred to the scholar's full list after launch; the scan keeps
    failing closed and no AI classifies scripture. The reading waits on the scholar the Owner engages; the row stays
    open.
  - Supplying the recitations marked by qualified teachers (FU-2173, W1952): the set in the data folder
    (recitation_calibration_set.json, never committed), recordings kept off the
    repository, each with its reciter's consent record, at least two teachers with the qualification you
    enter for each, and each rule instance marked by two or more of them; then
    `python scripts/recitation_calibration.py generate --audio-dir <the recordings' folder>` and `check` on
    this machine. Until then no rule is calibrated and no finding may reach a learner.
    As you ruled on 11 December (decision E8, W3401): deferred: recitation scores stay held from the public; the
    trigger is two qualified, independent teachers engaged after launch. Scoring is seen in preview, not calibrated.
    Supplying the marked set is the Owner's act; the row stays open.
  - After the first deploy, the channel test and the price test the canvas names first, each your act; the same
    row carries three measures the metrics document defers, not yet scheduled (FU-1839).
  - The price test (FU-1839), as you ruled on 2026-11-27: model C is the launch hypothesis, and the test compares
    £8, £12 and £18, in interviews; it is customer-facing contact, held until the site passes a retest of your live
    walk-through.
    As you ruled on 2026-11-28 (decision 14, W1696): a small item, after the deploy.
    As you ruled on 11 December (decision D3, W3401): the price and channel tests are deferred until after launch,
    with the first real users; their trigger: before the first real charge. Each test is the Owner's act after launch;
    the row stays open.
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
  - FU-3035 (W3419): before 1 January 2028, when the external model's key made on 2026-12-23 expires (your reminder:
    15 December 2027): a new key at the provider, added to its Secret Manager secret as a new version, never in chat
    or a file; disable the previous version and delete the old key. Tell the cloud session the date, never the value.
    Default if you do nothing: the key expires and the external model (off today) could not be turned on.
    The key of 27 December was replaced on 2026-12-23 (closed): version 2 enabled, version 1 disabled; the
    new key has not yet been used for a real call.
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
    As you ruled on 11 December (decision F4, W3401): the first outside reviewer is invited only after the audit, its
    arising items and two dry AI tester passes, with sign-in on and the data protection fee paid (OD-V10 as
    recommended). The invitation is the Owner's act; the row stays open.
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
    As you ruled on 11 December (decision E3, W3401): the Owner is named the safeguarding lead now, on the Owner's own
    word, for the review and preview stage (made-up children only); before children's features go public, the lead
    takes a recognised safeguarding course and the appropriate background check (part of E1's trigger). Naming the
    lead in the platform is the Owner's act; the row stays open until it is recorded.
    As you ruled on 12 December (W3402): you are the named safeguarding lead now, recorded in the platform by role (a
    child's "tell someone" message still reaches you); basic safeguarding training after build complete, before
    invitations. The training is yours; the row stays open until it is done.
  - Supplying a licensed or authored 3D model for the articulation view (FU-2217, W1918): until it is supplied with
    its own row in docs/SOURCES.json, the view draws an authored placeholder figure, labelled as one. No tester or
    AI supplies it.
    As you ruled on 11 December (decision E10, W3401): the labelled placeholder is kept and a licensed 3D model is
    deferred. Supplying a model is the Owner's act, later; the row stays open.
  - The signing key (FU-2453, W2808 review 2): your release manifests and outside documents are proved yours only by this
    machine (a fingerprint typed at a terminal, the platform's own user, a store no one else can write), not by a
    signature. Whether each record carries your signature by a key kept off the machine (no outside service), its
    public half pinned in the tree and changed only by a reviewed commit, the reader naming nothing whose signature
    does not verify; and where that key is kept and how it is backed up. Default if you say nothing: no signature;
    the machine's checks stand.
    As you ruled on 12 December (W3402): one signing key, held only on your laptop, signs your release manifests,
    outside documents and the lab's requests (with FU-2685, which comes with G09); you set it up at Sitting 1, free,
    with no outside account (docs/OWNER_SITTINGS.md). Checking the signatures is a round's (FU-2710, P2.40).
    Done at your sitting of 20 December: you made the key with your own `new-key`, and G67 pinned its public half in
    docs/OWNER_SIGNING_KEY.json. Still yours: the backup (not made yet: copy the key's folder to a USB stick when one
    is available, then confirm it); the row closes then.
  - Making the holdout commitment (FU-2601, merged round G02, W2802), as you ruled on 11 December (decision F2): at
    your own terminal, `python -m agentic_core.owner_records holdout new --k 1`; keep the printed recovery sheet (the
    seed and the commitment's digest) in your password manager, never in a file of the repository or an AI session;
    then commit `docs/AUDIT_HOLDOUT_COMMITMENTS.json` before the commit the final audit measures. The command refuses
    a pipe, so only you can run it. A lost seed only voids its commitment: make a new one. Optionally write the
    review-cell case file and seal it with `holdout seal-cases`. The holdout run and score open the audit (W2819).
  - Deciding whether CUS is cleared at Gate 4 (FU-2660, merged round G11, W2324): read docs/instruments/CUS.json and
    docs/instruments/CUS_CLAIMS.json whole. To clear it, on the machine run `python scripts/instrument_record.py file
    CUS` (the HIGH Change Control filing; its approval clears nothing), then at your own terminal `python -m
    agentic_core.owner_records instrument-clearance release --instrument CUS --change <the change id>` with the two
    attestations. Or say it stays not cleared. Default if you say nothing: not cleared; no AI or review clears it.
  - After public release, five assurance proposals to say yes or no to (merged round G11, W2812): the status vector
    (FU-2661), entity manifests and dossiers (FU-2662), a cost register file (FU-2663), formal methods (FU-2664), and
    standards crosswalks beyond headings (FU-2665). Not asked before then; nothing is built until you say.
  - Switching the outside model on, when you choose (FU-2751, merged round G43, W2015): follow the eight steps of
    "The Owner's activation runbook" in docs/DEPLOYMENT.md in order, then run `python scripts/organism_preflight.py`
    on the machine that will make the calls. It checks and sets nothing, never prints the key, and lists the steps
    only the provider's Console shows. The first live run (replay cases only, within a maximum exposure you set) is
    refused until you say go: a round then wires it, you run it, and `python -m agentic_core.ai.balance_record
    reconcile-window` records the difference against the Console. Or say the outside model stays off for the release.
  - The regulatory applicability register (FU-2752, merged round G43, W2809): seventeen questions in
    docs/REGULATORY_APPLICABILITY.json, every one unresolved; most fall within the one solicitor's review. It is
    information, not advice. A row moves only by your dated record of the professional's answer, and each open row
    keeps an item open on the list before public release. `python scripts/owner_briefing.py render --out FILE` makes
    a plain briefing of what is open, from the registers.
  - Renting a low-cost UK street (virtual office) address before public launch (FU-2475, W3401), as you ruled on 11
    December (decision B7): for the website, the privacy notice and business letters; the PO Box stays for post and
    your home address stays off the website. You choose, sign up, pay and pass the identity check; the address goes in
    no tracked file before it is on the site.
  - Installing the hazard screen's pattern file (FU-2520, G05 W2307): obtain a pattern file in the format of
    docs/SCIENCE_HAZARD_SCREEN.json from a qualified outside source, place it unchanged in the data folder at
    science/hazard_screen/patterns.json, and record its sha256, version, the source's kind and the date in that
    register. Until then every Science draft, search, scholarly request and model run says it is not available
    until the screen is configured by a qualified reviewer. No round or AI writes the file.
  - The statistics methods' published worked examples (FU-2521, G05 W2316): not read, as the round had no
    outbound access; allow the chosen references' hosts for one session of a round, or supply the pages.
  - statsmodels and Pint (FU-2522, G05 W2316 and W2317): whether they are added after launch. Until then REML
    is not offered and the modelling engine's units are its own SI table.
    As you ruled on 12 December (W3402): they are added after launch; until build complete no new science library is
    added except Docling, approved for install at Sitting 1; SimPy and OR-Tools wait for G40 (FU-2687, with G09).
  - At the next deploy sitting, FU-2541 (G06: W2114, W2115): whether the daily local snapshot runs (switch
    auto_ops_snapshot; not a backup: the same disk); ERASURE_JOURNAL_MIRROR set on the release machine to a path off
    the data disk; and the heartbeat-stop drill of docs/OPS_LIVE_DRILLS.md, its minutes written there with the date.
    Default if you say nothing: the switch off, the mirror unset, the drill unrun.
  - FU-2727 (G15, W2319): the appraisal tools' terms (RoB 2, ROBINS-I, AMSTAR 2) are not read, so no appraisal form
    opens; read each tool's terms and enter its docs/SOURCES.json row (page, date, reader, permits), or allow its
    publisher's host for one session of a round. Default if you say nothing: the forms stay shut and say why.
  - FU-2738 (G33, W2322): the second providers answer only from a copy you obtain outside the platform and record
    (owner_records science-held-source); read each provider's terms and enter its docs/SOURCES.json row. Default if
    you say nothing: none is admitted, and a held abstract is never stored.
  - FU-2764 (G25, W2320): the thirteen dossier types stand as built; you may rename them later (only you hold the
    original thirteen). Default if you say nothing: they stay.
  - FU-2768 (G13, W3301): at Sitting 1, vendor the protocol schemas (`python scripts/protocol_register.py vendor NS
    FILE --sha256 HEX --commit COMMIT --source-path PATH`, then `check`) and install the four SDK environments into
    their own worker sites, re-pinning each lock with `scripts/worker_lock.py`. Default if you say nothing: every
    schema stays pending and everything that needs one refuses.
  - FU-2868 (G22, W3318): at a sitting, vendor A2UI 1.0's eleven schema files one by one (`python
    scripts/protocol_register.py vendor A2UI FILE --add NAME --sha256 HEX --commit COMMIT --source-path PATH`, NAME
    its name in agentic_core/interop/schemas/a2ui/1.0/, every file from one commit), then `check`. Default if you say
    nothing: A2UI's schema stays pending; the surfaces keep to the catalogue's own rules.
  - FU-2910 (G22, W3318): a2ui-agent-sdk 0.14.0 publishes no licence, so G22 removed its pin (and a2ui-a2a's, which
    needs it), as you ruled on 18 December. Re-pin it at a sitting only if a release publishes a licence. Default if
    you say nothing: no A2UI SDK is installed, and the hand-written stand-in is the only reader.
  - FU-3061 (G98, W3013): at a sitting, if you choose, pin the evaluation harness's own environment
    (`scripts/worker_lock.py`); a round then runs its calibration once. Default if you say nothing: the lock stays
    pending and the harness is never started.
  - FU-3071 (G102, 24 Dec 2026): the sandbox block refuses native code through ctypes, which DuckDB 2.0.1 and Torch
    (under Docling) load at their own import, so neither worker environment starts under the block on Linux. Decide
    whether a pinned worker environment's own library may load it, or whether these two tools stay out. Default if you
    say nothing: the block is unchanged and the CI run's DuckDB and Docling jobs stay red.
  - FU-3102 (G126, 24 Dec 2026): a local Python scan names 158 advisories in 19 pinned packages (18 in the release
    image). Your Python dependency record of 26 Dec 2026 (sitting I) is this lock's: 10 packages fixed, 8 still open, each
    with its reason (docs/DEPENDENCY_AUDIT.json). Nothing to run now.
  - FU-3480 and FU-3481 (G173, 26 Dec 2026): four packages outside the release image hold an advisory with a fix: black,
    pygments, pytest and torch. Recommended: allow one lock change for them; torch's new release also lets setuptools
    take its fix (FU-3427). Default if you say nothing: they stay as recorded and nothing in the lock moves.
  - FU-3424, FU-3425, FU-3426, FU-3427 (G137a, your word of 25 Dec 2026): eleven release-image packages moved to their
    fixed releases; five advisories stay in four packages: ecdsa, python-jose and one of pillow's have no fixed release,
    and setuptools' fix is held back by torch (outside the image). Fix or accept each by your dated record, then sign off
    the release list's item for them. Default if you say nothing: the five stay open and the item gates every hold.
  - FU-3449 (W3498, G44b's review 1): one command at your own terminal takes the made-up person's name, e-mail addresses
    and telephone number out of the published commerce schema kept here (scripts/protocol_register.py vendor --rule); the
    exact command is in the row. Or rule that a publisher's own samples may stay.
  - FU-2869, FU-3450 (G160): one block of commands at your own terminal stores the commerce release's seven published files
    and AP2's published files, and does FU-3449's command with them (docs/OWNER_SITTINGS.md, "The published schemas, one
    act"; about 5 minutes). Nothing waits for it to run: until then those files read as pending and nothing uses them.
  - FU-3438 and FU-3439 (G152, your reading sitting of 26 Dec 2026): the Tanzil Project was asked on 26 December,
    as the laptop session reports, whether its Quran text may be used where a platform also charges; send its answer when it
    comes (until then the text stays in the free tools, and a price is refused to typed text found to carry it; the check
    does not see fewer than five words with no sign or credit of the source, a verse this platform holds no copy of, words
    mixed with others, or text in a picture or a recording, so those are for a person to keep out). May Europe PMC's metadata be
    kept: for the solicitor or the provider (until then it is shown with credit and not kept).
    Default if you say nothing: both stay as they are said here.
  - FU-3522 (G174): the IAU's two resolution files carry no licence words and its site does not say whether its licence
    covers them, so the five scale values that rest on them are withheld, cleared or not. Ask the IAU, and keep its answer.
    Default if you say nothing: they stay withheld.
  - FU-3523 (G174): the rest of the Companies Act a new company meets (its name, its yearly statement, its register of who
    controls it, directors' duties) is not read; read it at a sitting before trigger 1. Default if you say nothing: it
    stays unread and says so.
  - FU-3115 (G133, 24 Dec 2026): 31 archived files flagged as personal or confidential, by path only, in
    docs/ARCHIVE_CLASSIFICATION.md; say of each whether it stays or goes to your private store
    (`scripts/move_to_private_store.py`). Default if you say nothing: each stays where it is.
  - The list before public release's two npm advisory items (tinypool, vitest) now carry the dependency audit's own
    words (both fixed on 23 Dec; G136a). Read them and sign each off. Default if you say nothing: both stay open.
  - FU-3136 (G123, 25 Dec 2026): an ordinary account for someone else, and sign-up, are refused while the core's
    regulatory rows are open. Before the first real invitation, record each row's professional answer and a release
    manifest naming the core. Default if you say nothing: only your own and the review accounts can be made.
  - FU-3437 (G146, 26 Dec 2026): an account record typed by hand on the server's disk under the administrator's or
    the configured owner's name still passes the core's gate. Someone who can write there already controls the machine.
    Say that this is a stated limit, or ask for the names to be bound to an account id kept elsewhere. Default if you
    say nothing: it stays a stated limit, and the row stays open.
  - FU-3107 (G146, 26 Dec 2026): each regulatory row's four drafted fields wait for you. With sign-in on, open
    Change Control, "A regulatory row's drafted fields", and confirm each as shown or correct it; or mark
    docs/OWNER_CONFIRM_REGULATORY_FIELDS.md. Default if you say nothing: they stay drafts, and the gate reads none.
  - FU-3485 (G170 and G178, 26 Dec 2026): six rules had no row among the regulatory rows (what is kept on a
    person's device and marketing messages, data sent abroad, EU rules for an EU audience, reporting sellers to the
    tax authority, gifts, accessibility). Under your standing ruling all six are now drafted as rows, none confirmed.
    Say if any should go or be split. Default if you say nothing: they stay as drafts, and the row stays open.
  - FU-3560 (G185, 26 Dec 2026): no trial of the platform by disabled people is recorded. Before the public release, ask
    three to five people who use the web differently to do three real tasks each, and pay them for their time. A page now
    says what is known to be hard and takes a report from anyone. Default if you say nothing: the page says that no trial
    is recorded, and the row stays open.
  - FU-3561 (G185, G194, 27 Dec 2026): a signed-in child can now, on their own screens and in a child's words, complain about
    what is known of them, say what is hard to use, and read what the device remembers, with the ways to get help first.
    Only the safeguarding lead reads what a child writes there, never another administrator. Before the children's hold
    opens, say whether that is how you want it. Default if you say nothing: it stays as built, the lead alone reads it,
    the children's tools stay held, and the row stays open.
  - FU-3477 (G162, G194, 27 Dec 2026): the safeguarding lead is told above every page that a concern waits and for how
    long, but a lead who is not signed in is told nothing, however long it waits. Say whether anything is sent to them
    away from the platform (an email, a text message or a call), and through which service. Default if you say nothing:
    nothing is sent, and the row stays open.
  - FU-3593 (G176, G194, 27 Dec 2026): a removal of a complaint now says why, and the person who complained reads it. Name
    the second person who must agree when the complaint is about the administrator who answers it (FU-3590 asks who that
    is). Default if you say nothing: any administrator answers and removes, dated, named and with a reason, and the row
    stays open.
  - FU-3486 (G170, 26 Dec 2026): confirming the drafted fields takes 96 confirmations, one at a time. A quicker way is
    proposed, not built: each different wording shown once with the rows it stands on, and a dated record kept for
    each field. Say yes or no. Default if you say nothing: you confirm one at a time, as now.
  - FU-3590 (G176, 26 Dec 2026): anyone can now complain about how their data is used (/data-complaint). Say how long
    a complaint and its answer are kept; who answers one that is about you, when you are the only administrator; and
    ask the solicitor whether a receipt or an outcome is due within a time. Default if you say nothing: all are kept,
    any administrator answers, the page says no day is set, and the row stays open.
  - From G146 (26 Dec 2026): with sign-in on, an account written into the users store by hand, or made before that
    round, other than admin, a review account or the configured owner's name, may use none of the platform's tools
    while the core's gate refuses. Name your own with the owner-own-accounts command the refusal prints. Default if
    you say nothing: such an account stays kept and refused.
  - FU-3231 (G127, 25 Dec 2026): fair use in units - an entity's included outside-model work a month is set at 100
    calls and 250,000 tokens (`agentic_core/economy/units.py` ALLOWANCE), unruled; past it the entity's own work falls
    back to the native floor, never billed. Rule the two figures. Default if you say nothing: they stay as set, unruled.
  - FU-2750, FU-2846, FU-3010, FU-3011 (P16.25, 26 Dec 2026): before any real customer's file is read (P16.26), one real
    export of each finance and named product, so its profile is checked against it. Send the kind only: the column names,
    no rows. The QuickBooks Online profile is known not to match (its export is an Excel file with other column names),
    and Sage's probably does not. Default if you say nothing: the profiles stay marked unchecked, and none is relied on
    for a real customer.
  - FU-3611 (G190, 27 Dec 2026): a person who types that they want to die, are being hurt or are in danger is now shown
    999 and the reviewed crisis route first, wherever they type. The numbers are the ones you reviewed; the few sentences
    around them are the platform's own, and each says it is a draft. Ask a qualified person to read them, and to say
    whether it is right that a conversation then gives help and nothing else; the row has every sentence. Default if you
    say nothing: they stay as built, marked as a draft.
  - FU-3820 (G186, 26 Dec 2026): how long to keep an older prompt with nobody's name on it. Every prompt is now kept under
    the name of the person who sent it, and an erasure reaches it; what was kept before with no name may hold anyone's
    words, so an erasure cannot reach it, and says so. Give the number of days. Recommended: 30, as an AG-UI run (the
    same kind of record) is kept. Default if you say nothing: nothing ages them out, and every erasure and every
    person's own file goes on saying that they may hold the person's words.
  - FU-3822 (G186, 26 Dec 2026): what a person takes once they are no longer a child. While they are one, their records
    go to their own guardian alone, and that ends with the guardian's link. Nothing on the platform turns a child's
    account into an adult's yet, so nobody waits on this. Say whether the grown person takes their own old records.
    Recommended: yes. Default if you say nothing: those records are in nobody's file. (Settled 27 Dec 2026, as recommended:
    a guardian's file says recordings the child chose to keep are never in it, and not whether there are any.)
  - FU-3830 (27 Dec 2026): whether the words of a change request a person filed go when that person is erased. Today
    their name and account are taken off it and the title, reasons and plan they typed stay, and the erasure, the
    register and the person's own file say so. Recommended: take the words out of a request that was refused or still
    waits, and keep those of one that was approved for as long as the change it made is in use. Default if you say
    nothing: the words stay, and each place goes on saying so.
  - FU-2109 (28 Dec 2026): the Law and Education reviewers can be tested only with a local model on your machine that can
    hold a long text at once (20,782 tokens for Law, 16,847 for Education). Your laptop has no such model, so nothing was
    measured. It joins the check of the graphics card on the bigger machine. Default if you say nothing: both reviewers
    stay untested and no figure of theirs is relied on.
  - FU-3042 (G96, your word of 23 Dec 2026): at a sitting, if you choose, pin the SFTP client's and the PostgreSQL
    and MySQL/MariaDB drivers' own environments (`scripts/worker_lock.py`); a round then registers each adapter
    behind the worker runner. Default if you say nothing: no driver is installed and those pulls are refused.
  - FU-3012 and FU-3015 (G76, the reads of 22 Dec 2026): prayer-time differences for a scholar, never changed by AI:
    Canada 13 and 13 (the Fiqh Council of North America; the platform has 15 and 15), and Umm al-Qura's Isha in
    Ramadan 120 minutes (secondary sites; the platform has 90). Default if you say nothing: no parameter changes.
  - FU-3097 (G106, decision 9 of 24 Dec 2026): G133 has listed every archived file with its class in
    docs/ARCHIVE_CLASSIFICATION.md (a class is a reading of names, not a proof that a file is dead); decide whether
    the unused ones move to your sibling folder "Workstation archived". The move is yours, at your terminal, with
    its SHA-256 manifest (`scripts/archive_classify.py --manifest`), and history is not rewritten. Default if you
    say nothing: nothing moves, and the audit is not held.
  - FU-2855 (G50, W1913; G65): the duas come from a kept selection of Hisn al-Muslim (the sunnah.com source row is
    current); it closes when a scholar on the roster approves the entries' exact texts. Default if you say nothing: no
    dua is shown, and the page says why.
  - FU-2883 (G65): before the duas' public release (no further questions to sunnah.com until then), ask the sunnah.com
    API maintainer who translated the English and who holds its rights. Meanwhile review accounts see the English; the
    public sees the Arabic and the reference only until it is answered or you rule. Ask too whether the whole
    collection may be stored: if yes, the selection's cap is lifted from 150 to all 268.
  - FU-2884 (G65 rider): at your next laptop sitting, run `python scripts/hisn_select.py --as <your account>` on the
    development worker (WS_LOOP_WORKER=on, SUNNAH_API_KEY in its environment, SOURCE_FETCH=true for that one run, the
    fetch admitted by your dated decision in docs/PERMITTED_USE.json); commit the references it writes after review.
    G66 (after the sitting of 2026-12-20 refused the 100-topic page): record that decision with your own command at
    your terminal, `python scripts/source_admission.py admit retrieval_sunnah_hisn` (it asks you to type the name
    again; `withdraw` undoes it), not a helper; the selector now reads the topics in two pages of 100.
    G67 (after the second refusal that day: the source is ONE book of 132 chapters, entries 1 to 267 and 75a): FIRST
    run the structure-only probe, `python scripts/hisn_select.py --probe --as <your account>` (same settings; it prints
    counts, numbers, key names and PASS/FAIL checks only, no text, and writes nothing); only if every check passes,
    run the selector. If a check fails, bring the probe's output to a round.
    It covers all 132 topics (the daily essentials up to 3 each, at most 150 of 268). The selection is adopted by
    your rulings of 2026-12-18; a scholar confirms it before the public release. Default if
    you say nothing: the selection stays empty and no dua is shown.
    G74 (your sitting of 22 Dec 2026, retry 4 done): your selection landed, 150 references, references only; the
    texts are on your laptop only. Your admission commit was not taken: whether it lands is yours to decide.
  - FU-2991 (G74): before the duas' public release, a scholar on the roster confirms your selection and approves each
    entry's exact text (H09). Default if you say nothing: the public is shown no dua.
  - FU-2992 (G74): whether, and when, the live server fetches the selected texts itself. Default if you say nothing:
    nothing is fetched there and the server shows no dua.
  - FU-3511 (G156): whether a machine may ask the Qur'an text's publisher for a chapter or verse that it does not keep
    yet (QURAN_TEXT_FETCH). On this laptop too: set it to true in the laptop's own environment, and for the run of
    scripts/demo_backend.py prepare. Default if you say nothing: it is off; the texts already kept are shown, and the
    page says that any other is not available here yet. A fresh installation keeps none, so it shows none of the Qur'an.
  - FU-2856 (G50, W1912 and W1913): the reflection prompts, the Fitrah aid's aspect list (from a named scholar), the
    topics of ayat and the guidance texts are empty; name the sources and the scholar. Default if you say nothing:
    each list says it is empty.
  - FU-2145 (G158, 26 Dec 2026): name the source of the memorisation method; a person reads it and enters each tip
    word for word (docs/SCHOLAR_TEXTS.json), you sign each, and a rostered scholar approves it. Default if you say
    nothing: no tip is shown and the page says why.
  - FU-2857 (G158, 26 Dec 2026): a person reads four bodies' own pages for their prayer-time figures (Muslim World
    League, Egypt, Umm al-Qura, Karachi) and a scholar confirms the list. Default if you say nothing: the numbers
    stay as they are and the page says they are not yet checked.
  - FU-2895 (G158, 26 Dec 2026): approve a recording policy and rule on a speech engine, then enter both in
    docs/RECORDING_POLICY.json. Default if you say nothing: nothing is transcribed for anyone.
  - FU-2933 (G158, 26 Dec 2026): engage a scholar who approves a list of phrases that ask for a ruling. Default if
    you say nothing: this platform's own list is used, and a post that may ask for one waits for a named moderator.
  - FU-3070 (G158, 26 Dec 2026): say whether a given name that is also a surah's ("Yusuf"), standing alone, is kept
    on the platform; and somebody who knows the spellings reads them. Default if you say nothing: a name standing
    alone is not flagged.
  - FU-3468 (G158, 26 Dec 2026): a person puts on a headset once and looks at the practice model from Headquarters,
    Studios. Default if you say nothing: VR stays offered where a device supports it, checked with a stand-in only.
  - FU-3492 (G167, 26 Dec 2026): Model A is free to use under its own licence, but it was made from 22 reciters'
    recordings taken from three websites, and nothing shows that the reciters or their publishers agreed. Do you name
    it for use on our own machine all the same, ask the solicitor first, or wait for a model whose recordings are
    cleared? Recommended: wait for a model whose recordings are cleared, and put the rights question to the solicitor
    meanwhile; recordings from two other sources are already kept out here for want of written permission. Default if
    you say nothing: no model is named and no recitation is assessed.
  - FU-3493 (G167, 26 Dec 2026): Should the recitation rules be checked by computer against openly licensed
    recitations with mistakes put in, as P6.16 says, or only against recordings marked by two qualified, independent
    teachers, as your decision E8 says? Recommended: only the two teachers, as E8 says; recordings with mistakes put
    in by computer may help the builders in development, and never let a rule be shown. Default if you say nothing:
    they wait for the teachers and no rule is shown.
  - FU-3494 (G167, 26 Dec 2026): Must AI Ask-a-Scholar's example sentences be labelled by independent people, as the
    check is built now, or may you or someone on the team label them, as P6.17's own words leave open? Recommended:
    independent people, as built now; sentences you or the team label may help in development, and never let an answer
    type be shown. Default if you say nothing: it waits for independent people and no answer type is shown.
  - FU-3540 (G187, 26 Dec 2026): in the Qur'an text file you put in, the Basmala (the words said before a chapter)
    stands on the same line as verse 1 in 112 chapters. Ask a scholar three things and give us the answers with the date.
    (1) When someone quotes those words there, are they called verse 1, and does counting the verse's words start with
    them or after them? (2) The file has small signs that stand alone between words (for pausing, for a quarter of a part,
    for prostration): may each be counted with the word beside it, and never as a word? (3) Is this edition, Tanzil's
    Uthmani text, version 1.1, the right one to show people? Default if you say nothing: such a quote stays withheld and
    says why, and no visitor is shown the text from the file.
  - FU-3074 (built by G149; G193, 27 Dec 2026): if someone with access to the platform's disk puts back an old copy of
    the records of ended permissions while the platform is stopped, it can notice only when a second record is kept on
    another disk. On the machine you will use, name a folder on another disk in INTEROP_WITNESS_DIR (or tell us which).
    Default if you say nothing: this is noticed only while the platform is running, and it says so.
  - FU-3621 (G191, 27 Dec 2026): will you ask a scholar to look at verses drawn with the font you said yes to, before any release? The
    questions: is each sign the right shape and on the right letter; above all, is the sukun right as drawn, open to the
    left, or should it open down; do the small signs that stand close together still read rightly? Default if you say
    nothing: the text stays in preview, and each page says that no scholar has looked at how it is drawn.
  - FU-2861 (G46, W1922): a launch from an institution's learning platform signs no one in; rule whether it may (a
    link only by the account's holder signed in). Default if you say nothing: a launch signs no one in.
  - FU-2863 (G46, W1901): a teacher's onboarding is a second command after naming the circle's educator; rule whether
    they become one. Default if you say nothing: two commands.
  - FU-2891 (G48, W1910): a teacher's "common returns" are read as assignments marked done, by passage; confirm or
    name another reading. Default if you say nothing: that reading.
  - FU-2892 (G48, W1904): the Bahasa dictionary is empty; name translators and a reviewer. Default if you say nothing:
    Bahasa shows English, coverage stated as none.
  - FU-2893 (G48, W1910): rule whether counts are a dated snapshot or carry noise. Default if you say nothing:
    rounding and the minimum group size only.
  - FU-2913 (G55, W1923): the web page fetched by its address is built off; rule whether DESCRIBE_WEB_FETCH is turned
    on, and where. Default if you say nothing: off; a saved page is attached instead.
  - FU-2916 (G55, W1923): name and install a licensed local vision model for a video's pictures. Default if you say
    nothing: the pictures stay said as not read.
    Ruled on 2026-12-04 under your standing instruction (recorded by G55): FU-2913 off until public release, a
    privacy-facts row first; the transcriber your install, done at the laptop sitting of 2026-12-20 (whisper.cpp, the
    MIT base.en model, WS_WHISPER_MODEL; closed, recorded by G66); FU-2916 not read for now, Florence-2 (MIT) a later candidate.
  - FU-2297 (G93, W3425; your decision of 23 December to admit Crossref and Europe PMC): at your next sitting, at your
    own terminal, run `python scripts/source_admission.py admit retrieval_crossref` and `python
    scripts/source_admission.py admit retrieval_europe_pmc` (each asks you to type the name again; `withdraw` undoes
    it). Default if you say nothing: neither is admitted. An admission alone sends nothing.
  - FU-2932 (G51, W1914): publish the terms of use and privacy notice (drafted and reviewed by a solicitor) and record
    your sign-off. Default if you say nothing: the community's links say they are not yet published.
  - FU-2940 (G53, W1919): the historical settings and the virtual mosque carry no narrative; name the sources, have
    a person enter each paragraph from them, and have a rostered scholar approve each form. Default if you say
    nothing: every setting stays withheld.
  - FU-2949 (G27, W3010, W3011): at sitting (1), fetch the five agent programs' pinned releases and record each
    version, sha256 and date in locks/worker/agents.json, and write the framework's lock with scripts/worker_lock.py.
    Your sitting G (23 December) pinned four; OpenHands is dropped by your ruling of
    26 December 2026. Left: Grok Build alone (no release to pin).
    Default if you say nothing: every agent stays "not installed here"; a pin switches nothing on.
  - FU-2958, FU-2959, FU-2960 (LIC2, your licence check of 21 December): the Quranic Arabic Corpus morphology
    (GNU GPL) needs a solicitor's advice before use; EveryAyah needs written permission from each reciter or
    publisher; Archnet (non-commercial) needs written permission if wanted. Default if you say nothing: none is
    used; nothing is released.
  - FU-2996 (G54, W1955): supply the labelled calibration set for AI Ask-a-Scholar in the data folder and generate
    its report (`python -m agentic_core.religious_domain.ask_scholar.calibration generate`); confirm its thresholds.
    Default if you say nothing: no answer type is shown.
  - FU-3036 (G84, FU-2924): a lab environment run now sends only requests you signed. Run `python -m
    agentic_core.lab sign-digest`, sign the digest with `python -m agentic_core.owner_signing sign`, type it into
    `python -m agentic_core.lab signature`; then run `env all` on a worker on the floor and on one slot, each kept as a
    new run under docs/lab_runs/. Default if you do nothing: every environment run is refused before any sandbox.
  - FU-3038 (G84, FU-2924): a caller on the approved-callers list is admitted only while you have signed its
    admission; for any caller listed before G84, `python -m agentic_core.interop peers sign-digest PEER_ID`, sign it
    and type it into `peers signature PEER_ID`, or say none is listed. Default if you do nothing: it is refused.
  - FU-3048 (G103): the Science reviewer among the AI testers cannot do its main task until a qualified reviewer sets
    up the hazard screen. Have that done first, or rule that its composing steps are left out of the passes until then.
    Default if you say nothing: the screen stays closed and that role's task counts as not done.
  - FU-3428 (G138; moved here by G163, 2026-12-26): arrange the test machine (a borrowed one, 16 GB; its owner says yes in
    person), follow the one page that opens docs/BIG_MACHINE_RUNBOOK.md, and decide each promotion yourself. Give its
    coordinator data/lab/requests_signature.json from this laptop. Default if you say nothing: no larger model and no
    picture, speech or embedding model is used, and the floor or the small models serve.
  - FU-3429 (G138; moved here by G163): name an embedding model for the dated register (none is there; its runner is built
    and held). Default if you say nothing: the word-count floor serves and no page uses embeddings.
  - FU-3483 (G163): rule whether the transcriber's own file container may be used beside GGUF and safetensors. Default if
    you say nothing: it may not, so the transcriber's coverage row stays incomplete and it is held.
  - FU-3531 (G195): rule on P17.34's words that nothing in the lab listens. One trial, run only at your command, starts a
    listener on this machine's own address inside its own sandbox and ends it with the trial. Default if you say nothing:
    the trial is not run and P17.34 is not marked.
  - The two sittings (docs/OWNER_SITTINGS.md, W3402), as you ruled on 12 December: Sitting 1 about Tuesday 22
    December (the E1 lab run, FU-2683, and the agent environments' live run, FU-2684, G09 having landed; the MCP protocol
    test runs, OD-M3; the signing key, FU-2453; installing Docling, FU-2687), and Sitting 2 at build complete, about
    Friday 15 January (FU-2601, FU-2669, FU-2621, FU-2660 and FU-2541). The checklist gives each act's commands, what
    it records and about how long it takes.
  - The loop's first whole exercise (FU-2621, G07 W2012), on the development worker: `python
    scripts/organism_exercise.py choose` names the row after a replay run; you decide its Change Control record and
    the chain lands its package; the second exercise (the reviewer's attack list) is a CRITICAL change you decide.
  - The replay's held-out case (FU-2669, G07 W2011; review 2): no held-out case is in the repository.
    With your holdout commitment made (FU-2601), write one case of docs/REPLAY_SET.json's shape with "held_out": true
    in a file outside the repository, then at your own terminal: `python -m agentic_core.owner_records holdout
    seal-cases --purpose replay --cases FILE` (asks your seed; seals it; removes the plain file; records only its
    digests in docs/REPLAY_SET.json - commit that), and on the development worker `... holdout replay --cases
    FILE.sealed --hypothesis H --baseline B --control C`. Never paste the case or the seed into an AI session.
  - The lab's calibration run E1 (FU-2683, G09 W2503), on the development worker only: `WS_LOOP_WORKER=on python -m
    agentic_core.lab run E1 --root DIR` (one tester sandbox per arm, synthetic data); commit its record in place of
    docs/lab_runs/E1.json. Calibrated only if the commit before W1761 lost an update and W1761 did not.
  - The agent environments' live run (FU-2684, G09 W2506), on the development worker, on the floor: `python -m
    agentic_core.lab env all --root DIR`; its record keeps every case with its denominator.
  - A local model's environment runs and E2 (FU-2747, G20 W2508), on the development worker: set
    `WS_MODEL_SLOT_LEAD_MODEL_<n>` to the slot's tag on that machine (the model installed by you), then `python -m
    agentic_core.lab env all --root DIR --model lead_model_<n>`, the floor's `... env all --root DIR` and `python -m
    agentic_core.lab run E2 --root DIR`. A promotion, if you choose one, cites both runs and your capability.promote
    approval (decided at the console with sign-in off: `python -m agentic_core.ops.approvals decide <cca_id>`).
  - Two tests of the sandbox's box that need Node, in the Ubuntu under WSL (FU-2954, G173): your run of 26 December
    2026 passed 20 and skipped these two. In the clone, with its Python environment active:

        sudo apt-get install -y nodejs npm && python -m pytest integration_tests/test_g72_mcp_sandbox.py -k fu2622 -rs

    Wanted: 2 passed, none skipped.
    (Done on 26 December 2026, as the laptop session reports: 2 passed, none skipped; kept here for a later run.)
  - (Done on 26 December 2026: it finished in 94.6 seconds of its 120, one run; kept here for a later measurement.)
    AE02 measured once on the slot it timed out on (FU-3423, G153), in PowerShell, on the development worker. The lab
    sends only what you signed, and your signature is in the data folder of the clone you signed in
    (data\lab\requests_signature.json): run it from that clone; from a new checkout first point `$env:DATA_DIR` at that
    clone's data folder, or the run refuses and sends nothing. The local model's runtime must be running, with no other work
    on the machine. With the clone's own Python environment active:

        $env:WS_LOOP_WORKER = "on"
        $env:WS_MODEL_SLOT_LEAD_MODEL_8 = "<the tag you used at the last sitting>"
        python -m agentic_core.lab env AE02 --root "$env:TEMP\ws-ae02" --model lead_model_8 --wait 1800

    It takes up to 35 minutes and never reads as a pass once past 120 seconds. Read the line under "not_finished":
    - "it finished in N ... 0 failed": the model is slow and nothing hangs; N seconds is the measure for a new cap.
    - "it finished in N ... 1 failed" (or more): one answer was cut off or broke and the built-in floor wrote that part, so N is not the
      model's own time for the whole case; the seconds listed are the answers it did finish.
    - "not finished in 1800 seconds: no model answer finished by then, 0 failed": nothing came back at all: it hangs, a
      defect for a round. With 1 or more failed, answers were tried and cut off.
    - "not finished in 1800 seconds: K model answer(s) finished": too slow for this case on this machine.
    - "not_finished" empty and "passing" 1: it finished inside its 120 seconds this time.
    The record is kept in the lab's runs either way: hand it to a round. The cap is in the set you signed, so
    changing it is a new version and a new signature.
  - The lab input's own thirty acceptance scenarios (FU-2756, G29 W2509): read them beside docs/OSEL_SCENARIOS.json
    and say where they differ; the thirty there were taken from P12's clauses because the input is not in the tree.
  - Whether SimPy, OR-Tools and Docling are installed on the development worker, each in its own worker environment
    (FU-2687, G09 W3012). Their locks in locks/worker/ stay pending until then; no round fetches a package.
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
- **Settled on 2026-12-11:** on your ruling of that day (about 21:40), W3401 closed thirty-five decision rows on your
  word (FU-2299, FU-2300, FU-2301, FU-2302, FU-2303, FU-2304, FU-2305, FU-2306, FU-2307, FU-2308, FU-2309, FU-2394,
  FU-2395, FU-2397, FU-2398, FU-2399, FU-2400, FU-2401, FU-2402, FU-2403, FU-2404, FU-2405, FU-2407, FU-2408, FU-2409,
  FU-2410, FU-2411, FU-2413, FU-2414, FU-2415, FU-2416, FU-2417, FU-2418, FU-2419, FU-2420) and HQ2 (FU-2220) on your
  ruling of 4 December (G6); and moved seven to the item that builds each (FU-2163 to P6.16; FU-2164 to P6.18; FU-2297
  to P10.5; FU-2298 to P10.6; FU-2310 to P13.5; FU-2406 to P15.5; FU-2424 to P4.1). Two rows were registered: the street
  address (FU-2475, yours) and the immune reflex's held fixes (FU-2476, P7.6, a round's).
- **Settled on 2026-12-12:** on your ruling of that day (about 12:20), W3402 closed OD-R6 (FU-2412), OD-M3 (FU-2396)
  and the emergency-access notice's question (FU-2641) on your word, FU-2208 as fixed (a failed action reads as failed,
  never as repaired), and FU-2620 as not applicable (your laptop runs Windows; the namespace snoop runs in CI and the
  cloud). Two rows were registered, each a round's: checking the signing key's signatures (FU-2710, P2.40) and the
  always-on emergency-access notice (FU-2711, P9.5). Later that day, on your word "go with your recommendations"
  (about 17:00 and 17:20 UTC), W3403 closed FU-2720 and FU-2716 as already satisfied, and W3404 removed chromadb from the
  dependencies (FU-2502, closed), declaring websockets and jsonschema at the versions already locked.
- **Settled on 2026-12-27:** whether a typed text goes to an outside AI model only when the person marks that one request
  (FU-3771, closed W3536). Asked "Should text that people type go to an outside AI only when they tick that request as OK
  to send?", you said: "Yes, tick each request". It is built, the outside model stays off until you turn it on, and
  docs/DEPLOYMENT.md says what the box does.

---

## Seeing everything users could see: the Owner's local preview (W3400)

From the repository folder on your laptop, with the backend's virtual environment active:

    npm ci && npm run build --workspace=apps/workstation-superapp   # once, and after each update: preview shows
                                                                    # the built pages
    python -m agentic_core.preview check     # says READY, or each reason it would refuse
    python -m agentic_core.preview on        # type PREVIEW when asked; then open http://localhost:8050

Every built feature held from the public is shown, the children's and guardian screens with a made-up child, each
page under a PREVIEW banner whose buttons switch between you, an adult learner, the made-up child and the public.
Nothing is released or approved, nothing leaves the laptop, and it writes only to its own folder of made-up people.
Close the window or press Ctrl+C to turn it off; your normal backend is unchanged. It refuses to start while sign-in,
sign-up, real money or outside AI is on, or over SSH or Remote Desktop, in a container or on a cloud machine,
and says which. Type the address yourself: preview refuses a link from another site, and keeps no offline copy.

## The adviser demo on your laptop (W2700, W2705)

From the repository folder, with the pages built as above:

    python scripts/demo_backend.py seed      # once: the made-up example, in the demo's own store
    python scripts/demo_backend.py remember-model TAG   # once: the tag of the small local model the demo uses
    python scripts/demo_backend.py prepare   # online, once: the Qur'an text the search and studio show
    python scripts/demo_backend.py check     # READY, or which item failed
    python scripts/demo_backend.py           # serves the demo on http://127.0.0.1:8040
    python scripts/demo_autopilot.py         # the seven stops, about 7 minutes

`--minutes N` sets the whole walk, `--search WORD` (or DEMO_SEARCH) changes the search word (default "guidance"),
and `--live` adds one short live step with the local model: not on the day unless the check timed the model fast.
The demo never reads your real data, keeps sign-in off and sets none of the held switches. The small model is
read from your machine, never from the repository (G63): the role setting WS_MODEL_RUNTIME_SMALL, else the tag
`remember-model` kept in the demo's own store; DEMO_MODEL still overrides both for one run.

## Deciding an approval while sign-in is off: the console (W2111 item 10, merged round G10)

With sign-in off no page decision counts as a person's, so an approval that ATS, an outbound MCP call (P14.6) or an
agent-protocol act (P17) waits on is decided by you at the platform machine's own terminal, never in an agent session:

    python -m agentic_core.ops.approvals decide <cca_id>    # shows the payload, escaped; type approve or reject,
                                                            # then the payload's sha256 back
    python -m agentic_core.ops.approvals ratify <cca_id>    # a HIGH record only (commerce, a refund, a mandate):
                                                            # the Board's ratification, as you direct it

Each refuses with sign-in on (decide on Change Control's page then), inside a contained process or an agent session,
or unless stdin, stdout and stderr are one terminal. The record says "decided at the console; who typed it is not
verified by the application". Nothing is decided for you: no AI and no machine path reaches these commands.

An outbound MCP row whose server changed is quarantined, and one whose call ended without a known outcome is suspended;
neither ever clears itself. After you have looked at it:

    python -m agentic_core.mcp.lifecycle show <row_id>
    python -m agentic_core.mcp.lifecycle reinstate <row_id>   # type the row id again

No row is admitted in this build (docs/PERMITTED_USE.json, admission false), the client's switch MCP_CLIENT is off, and
the mcp_call job's switch (auto_mcp_call) is off: as you ruled on 11 December (C10, C13, C15), a server is admitted only
by your dated row, remote MCP is off at launch, and no named connector exists before launch.
