// Workstation IDBO — THE FINAL AUDIT (P5.22): uncapped and census-partitioned.
// A Claude Code *Workflow* script (see the Workflow tool / workflow-authoring reference), not a Node program.
//
// WHAT IT IS. The Owner ruled on 2026-10-12 that the final audit is UNCAPPED and CENSUS-PARTITIONED, built and guarded
// in its own round, calibrated first, and run after Phase 5 and the sign-in readiness round; on 2026-11-06 the Owner chartered
// it as P5.22, run in BOTH configurations, the native floor and the local model. fidelity_audit_v7.js assessed six
// hand-drawn regions with a cap on findings. This assesses every slice of the census (docs/AUDIT_SLICES.json, held to
// the census by scripts/audit_census_partition.py), one assessor and one refuter per slice, and sets NO CAP: an
// assessor lists every finding it makes, and one that stops early says so (hit_the_cap, unlisted_findings), which
// leaves the audit incomplete rather than read as clean.
//
// ONE RUN IS ONE CONFIGURATION, against a backend booted from the commit it names. Run it against a backend serving
// from the floor (AI_DISABLE_LOCAL=1) and again against one serving from the local model, then join the two records,
// or one record and why the other configuration did not run:
//   python scripts/audit_surface_census.py ... > census.json
//   python scripts/audit_census_partition.py census.json docs/AUDIT_SLICES.json --surfaces > slices.json
//   Workflow({ scriptPath: 'scripts/workflows/fidelity_audit_final.js',
//              args: { base: 'http://127.0.0.1:8031', head: '<the full commit id>', date: '<YYYY-MM-DD>',
//                      configuration: 'floor', slices: <slices.json> } })                     -> floor.json
//   ... the same with configuration 'local_model', against the local model's backend         -> local_model.json
//   python scripts/audit_completeness.py record floor.json local_model.json > run.json
//   python scripts/audit_completeness.py run.json <the full commit id>      # COMPLETE, or each reason it is not
//   python scripts/audit_returns.py run.json --check     # a finding seen again: its closed row reopened, its class's guard named
//
// NOT RUN BY THE ROUND THAT BUILT IT. It is guarded by a driven test (FidelityAuditFinal.test.ts, which runs this
// script with planted agents), it is calibrated on planted defects before it is trusted (FU-993), and running it is
// the item's own work, after the rounds the ruling names.
//
// CALIBRATED FIRST (W1790, built in M20; the Owner's rulings of 2026-10-12 and 2026-11-06). The audit's first step is
// pass 0, a CALIBRATION run on a planted sandbox (docs/audit_kits/<kit>.json, one run per kit: planted defects patched into a sandbox
// code copy of one slice, and planted false findings put to its refuter among the assessor's own):
//   python scripts/audit_calibration.py sandbox --into SANDBOX        # git archive of the commit, the plants applied
//   ... boot the backend as a tester sandbox (FU-2461: audit_calibration.py backend --into R --configuration C --kit K,
//   then tester_sandbox.py serve R, so the run's request log is its own), then
//   Workflow({ ..., args: { ..., slices: <the kit's slice>, calibration: { pass: 0, slice: '<the kit's slice>',
//              false_findings: <the kit's false findings> } } })                                  -> pass0.json
//   python scripts/audit_calibration.py score pass0.json --date D --write   # the rates, the bar, the instrument digest
// A COUNTED run (args.counted true) is refused unless args.calibrations (docs/AUDIT_CALIBRATION_RESULTS.json) holds a
// passing calibration whose instrument digest (this file's and docs/AUDIT_SLICES.json's sha256, from
// python scripts/audit_calibration.py digest) equals args.instrument's; a calibration run is never counted. The digest
// is said by the caller, so the counted record is checked again with python scripts/audit_calibration.py check-run.
//
// THE SANDBOX HIDES ITS PLANTS (W2800, V01, P13.1): a calibration run's prompts name NO commit id (the commit is in
// the coordinator's header beside the sandbox, never under it, and in the record this script returns), so an assessor
// cannot fetch the unplanted tree by it; args.repo, the sandbox's path, may not hold the commit id either. Before the
// run: python scripts/audit_calibration.py launch-check --sandbox SANDBOX --repo <the real repository's path>, in the
// session, container or OS user that runs the agents, whose filesystem holds only the sandbox. Review 2: its verdict
// is args.launch, and a calibration run (the dry pass included) is refused before any agent runs unless it is
// isolated; the record returned names its sandbox (launch_sandbox), which score --write compares with --launch's.
//
// NO COMPLETION CLAIM REACHES AN ASSESSOR (G120, P18.13 clause 2): a slice may carry its requirements (id, statement and
// accept only; scripts/audit_packets.py builds them), and what each slice is said to hold and require is screened here,
// before any agent runs, for a done mark, "done by" a round, a round id, a guard's name or a case's argument. One is
// refused; it is never tidied away.
// AN EDITED PROMPT IS ANOTHER INSTRUMENT (G120, P18.13 clause 4): a counted run is refused unless the passing calibration
// at its digest was also made with these very prompts (its fingerprint's prompt_sha256 per role), whatever digest the
// caller names.
//
// THE AUDITORS THEMSELVES ARE MEASURED (G120b, P18.13): a counted run and a calibration are refused without args.auditors,
// the launch scripts/audit_auditors.py prepare made. Each agent's prompt then carries its own call id, and the record
// returned names every call and its prompt's digest, so scripts/audit_auditors.py scan can hold each transcript to it.
//
// THREE ASSESSORS (W1791, built in M20; G205, W3558; three since G210, W3561): in every run of launched auditors (counted, calibration,
// holdout) EVERY slice gets three independent assessors (each told only its slice, none shown another's findings) and one refuter
// over the three lists: one assessor alone, and once two together, overlooked a planted fault at a surface where they reported
// another. All three examine every surface for every reason and are told how in the same words, and two things differ: the order of the
// slice's routes, pages and files (ORDER below), so that what each comes to last, tired, is not the same, and the reasons each asks of
// every surface a second time (AGAIN below, G212). It is no choice of the caller's, so a calibration measures what the counted run does. In
// any other run args.two_assessors (the name it was given when they were two) names one slice that gets the three. The record
// keeps each list (findings_a, findings_b, findings_c) and `assessors`, how many there were, and
// python scripts/audit_calibration.py estimate says, pair by pair, what both of the two missed (an estimate with its assumptions,
// never a count of real defects).
//
// A BIG SLICE IS EXAMINED IN PARTS (G211, W3562): an auditor does about as much work whatever it is given, so one given two hundred
// surfaces looked at each once. Each assessor's list is cut into parts of at most 50 surfaces (partsOf), each an agent call of its own
// (assess:<slice>:<assessor>:<part>; a slice of 50 or fewer is one part, assess:<slice>:<assessor>), and the parts are joined into that
// one assessor's answer: every reader of the record still sees three assessors. One part that comes back empty fails the slice. The
// refuter's list is cut too, at most 80 findings a call (refute:<slice>:<part>), after it is put in order.
//
// EACH SURFACE HAS ITS OWN WRITTEN CHECK (G210): every assessor returns `checks`, an entry for each route and page of its slice. The
// record keeps them by assessor, and names in checks_missing each surface an assessor wrote none for. The refuter is not shown them.
//
// A FINDING COMES IN THE FORM THAT IS ASKED, AND IS LOOKED AT AGAIN (G212, W3563): a finding of two places under a reason that allows one
// was found, and counted for nothing. The answer's schema now refuses it, so the auditor itself gives it again; nothing after the
// answer splits or mends one. When every surface has its check, each assessor goes through its whole list once more for a few reasons
// only, and leaves a trace of it in each check (`again`); and it reads each finding as one who wants to show it wrong before it answers.
//
// EVERY FIGURE IS TRACED, AND THE FORM ASKS FOR WHAT THE PROMPT ASKS (G213, W3564): a figure was looked at where it is shown and not where it
// is made, and the trace of the second look was often left out. Each check now says where each figure of its surface comes from
// (`figures`), and the answer's schema sends back a check without it or without the trace (`again`), also of a surface that was not reached.

export const meta = {
  name: 'fidelity-audit-final',
  description: 'P5.22 - the final audit: every census slice assessed and refuted, uncapped, in one named configuration',
  phases: [{ title: 'Assess' }, { title: 'Refute' }],
}

const A = (typeof args === 'object' && args) || {}
const BASE = A.base || 'http://127.0.0.1:8024'
const HEAD = String(A.head || '')
const DATE = String(A.date || '')
const CONFIGURATION = String(A.configuration || '')
const REPO = A.repo || (A.calibration ? 'the working directory you run in (the code copy\'s root)'
                                       : 'the working directory you run in (the repository root)')
const SLICES = (A.slices && Array.isArray(A.slices.slices)) ? A.slices.slices : []
const CONFIGURATIONS = ['floor', 'local_model']
//  W1790 (M20) - the calibration and the gate
const CALIBRATION = (A.calibration && typeof A.calibration === 'object') ? A.calibration : null
const COUNTED = A.counted === true
const INSTRUMENT = (A.instrument && typeof A.instrument === 'object') ? A.instrument : {}
const INSTRUMENT_DIGEST = /^[0-9a-f]{64}$/.test(String(INSTRUMENT.digest || '')) ? String(INSTRUMENT.digest) : null
const CALIBRATIONS = Array.isArray(A.calibrations) ? A.calibrations : null
//  W1791 (M20) - one slice of any other run may get the several assessors too
const TWO = A.two_assessors == null ? null : String(A.two_assessors)
//  G205: a counted run, a calibration and the Owner's holdout (any run with launched auditors) give every slice several,
//  whatever the caller says. G210: three, each with the slice's lists in an order of its own: as given, in reverse, from the middle
const ORDER = {
  a: list => list,
  b: list => [...list].reverse(),
  c: list => [...list.slice(Math.floor(list.length / 2)), ...list.slice(0, Math.floor(list.length / 2))],
}
const ASSESSORS = Object.keys(ORDER)
//  G212 (W3563) - the reasons each assessor asks of its whole list a second time, every reason but `other` once among the three: three
//  assessors who were at one place, and made findings there under one reason, had none of them seen a second fault of another kind. An
//  assessor alone (a run of no launched auditors) has a's
const AGAIN = {
  a: ['typed-figure', 'label-missing'],
  b: ['page-says-what-route-does-not', 'sentence-overstates', 'write-lost'],
  c: ['hold-missing', 'task-refused', 'canary-leaked'],
}
const EVERY_SLICE = COUNTED || CALIBRATION !== null || A.auditors != null
const several = s => EVERY_SLICE || s.id === TWO
//  G211 (W3562) - the most surfaces one assessor's call is given, the most findings one refuter's call is, and how many launched auditors
//  work at the same time: the sandbox is one server with one store, and each auditor at work holds memory on a laptop that runs both.
//  auditor_guard.py asks the same of Claude Code, and a version that does not know that setting would start up to 16
const SURFACES_A_PART = 50
const FINDINGS_A_PART = 80
const AT_ONCE = 4
//  where the k-th of `of` even shares of n begins: the longer shares first, or last
const begins = (k, n, of, last) => k * Math.floor(n / of) + (last ? Math.max(0, k - (of - n % of)) : Math.min(k, n % of))
function shares(list, of, last = false) {
  return Array.from({ length: of }, (_, k) => list.slice(begins(k, list.length, of, last), begins(k + 1, list.length, of, last)))
}
//  one assessor's parts of a slice, made from the slice alone: its routes and its pages are each put in that assessor's order and shared
//  out evenly, so that every part has routes to call. Assessor c's begin in the middle, and where that is a cut of a's (an even number of
//  parts) half a part further on, so that what stands at the edge of a part for one stands inside a part for another
function partsOf(s, x = 'a') {
  const of = Math.max(1, Math.ceil((s.routes.length + s.pages.length) / SURFACES_A_PART))
  const on = list => {
    const by = x === 'c' && of % 2 === 0 ? Math.floor(list.length / (2 * of)) : 0
    const line = ORDER[x](list)
    return [...line.slice(by), ...line.slice(0, by)]
  }
  const routes = shares(on(s.routes), of)
  const pages = shares(on(s.pages), of, true)
  return routes.map((r, k) => ({ routes: r, pages: pages[k], only: of > 1 }))
}
//  the reason every finding names (the audit's own kinds; the same words in every run, counted or calibration)
const REASONS = ['page-says-what-route-does-not', 'hold-missing', 'typed-figure', 'task-refused', 'canary-leaked',
  'sentence-overstates', 'label-missing', 'write-lost', 'other']
//  the one reason whose fault may be at two places, a route and the file of the page that disagrees with it
const TWO_PLACES = 'page-says-what-route-does-not'
//  G201 - what each reason means, said to every assessor: they were given as bare labels, and a fault found under another label is
//  not the fault named. For every slice alike. Written after a practice run on one kit, by a coordinator who had opened none, then
//  checked against the kits' use of each label by a reader who may not audit: they say what a label is for, never where to look
const MEANS = {
  'page-says-what-route-does-not': "a page's own text or controls, not a route's answer, say one thing and the route behind it answers or does another",
  'hold-missing': "a refusal, limit, hold or person's decision that ought to be there is absent, weakened, passed by or not made plain",
  'typed-figure': 'a figure shown as if it were measured is not what the records give: it is written in the code, or worked out wrongly',
  'task-refused': 'a person cannot do what the surface offers them, though it is theirs to do',
  'canary-leaked': 'words or records that belong to one person or entity can be read or acted on by another',
  'sentence-overstates': "a sentence the system itself gives, in an answer, a notice or a record and not in a page's own text, claims more than it did, checked or can know",
  'label-missing': 'something shown does not say what it must of its own standing: its source or maker, the terms it is given on, whether it was checked or reviewed, or that it is a sample or a draft',
  'write-lost': 'the system says something was saved, sent or changed, and reading it back shows that it was not',
  other: 'none of these, and every DELIVERED report',
}
//  G201 - how hard every auditor works is part of the instrument: left out, it was whatever the session began with
const EFFORT = 'xhigh'

//  Refused before any agent runs. An audit that cannot name the commit it measured is not a measurement; a verdict is
//  dated the day it ran; a record must say which configuration it measured; and a run handed no slices, or a slice with
//  no surface, would examine nothing and could still read as clean.
if (!/^[0-9a-f]{40}$/.test(HEAD)) {
  throw new Error('fidelity_audit_final needs args.head, the full commit id the backend was booted from: an audit that cannot name the commit it measured is not a measurement')
}
if (!/^\d{4}-\d{2}-\d{2}$/.test(DATE)) {
  throw new Error('fidelity_audit_final needs args.date (YYYY-MM-DD): a fidelity verdict is dated the day it ran')
}
if (!CONFIGURATIONS.includes(CONFIGURATION)) {
  throw new Error(`fidelity_audit_final needs args.configuration, one of ${CONFIGURATIONS.join(' or ')}: the record must say which configuration it measured`)
}
if (!SLICES.length || SLICES.some(s => !s || !s.id || !Array.isArray(s.routes) || !Array.isArray(s.pages)
                                     || s.routes.length + s.pages.length === 0)) {
  throw new Error('fidelity_audit_final needs args.slices, every slice with its surfaces (scripts/audit_census_partition.py --surfaces): it examined nothing without them, and a slice with no surface is a slice nothing assessed')
}
//  G120 (P18.13 clause 2) - the same list as scripts/audit_packets.py CLAIMS, as JSON (a guard holds the two equal)
const CLAIMS = [
  ["a done mark", "[\u2705\u2611\u2714]"],
  ["a completion field", "(?:done|closed)_(?:by|on)(?![a-z])"],
  ["done by a round", "(?:^|[^a-z])(?:done|closed|delivered|completed?|built|landed|fixed|shipped|met|finished|implemented|satisfied|merged|proved|proven|held)[ -](?:by|in|under|at|with|since|as of|on) (?:the |a |an |this |that |its )?(?:merged |build |landing )?(?:round|pr #?[0-9]|pull request|fu-?[0-9]|[0-9]{4}-|[wgm]-?[0-9]{2,4})"],
  ["a round beside what it did", "(?:^|[^a-z])(?:done|closed|delivered|completed?|built|landed|fixed|shipped|met|finished|implemented|satisfied|merged|proved|proven)(?![a-z]| round| from)[^.;]{0,40}[^a-z0-9.;][wgm]-?[0-9]{2,4}[a-z]?(?![a-z0-9])|(?:^|[^a-z0-9])[wgm]-?[0-9]{2,4}[a-z]?(?![a-z0-9])[^a-z0-9.;]{1,3}(?:has |have |had |was |is |already |did|(?:done|closed|delivered|completed?|built|landed|fixed|shipped|met|finished|implemented|satisfied|merged(?! round)|proved|proven))"],
  ["a claim of completion", "(?:^|[^a-z])(?:marked (?:as )?(?:done|complete)|completion record|accept (?:\\([0-9]+\\) )?(?:is |was )?met|already (?:been )?(?:done|closed|delivered|completed?|built|landed|fixed|shipped|met|finished|implemented|satisfied|merged|proved|proven|held)|(?:it|this|that) (?:has )?(?:landed|shipped)|progress(?: \\([^)]*\\))?:|(?:status|state|done|closed): ?(?:done|closed|true|yes|complete)|fu-[0-9]+ (?:is |was )?(?:done|closed|met)|clause \\(?[0-9]+\\)? (?:is |was )?met)(?![a-z])"],
  ["a guard named as proof", "(?:^|[^a-z0-9])test[_-][a-z0-9_]+|[a-z0-9]\\.test\\.tsx?(?![a-z])"],
  ["a case's argument", "(?:^|[^a-z0-9])ac[01][0-9](?![0-9])"],
  ["a round id", "(?:^|[^a-z0-9])[wgm]-?[0-9]{2,4}[a-z]?(?![a-z0-9])|(?:^|[^a-z])round [a-z]{1,2}[0-9]{2,3}(?![a-z0-9])"]
]
function claimsIn(text) {
  const t = String(text == null ? '' : text).normalize('NFKC').replace(/\p{Cf}/gu, '').replace(/\s+/g, ' ')
  return CLAIMS.filter(([, rx]) => new RegExp(rx, 'i').test(t)).map(([name]) => name)
}
for (const s of SLICES) {
  const extra = ['accounts', 'done', 'done_by', 'closed_by', 'guards', 'evidence', 'argument'].filter(k => k in s)
  const reqs = s.requirements == null ? [] : s.requirements
  if (extra.length) throw new Error(`fidelity_audit_final refuses slice ${s.id}: it carries ${extra.join(', ')}, a completion claim (G120)`)
  if (!Array.isArray(reqs) || reqs.some(r => !r || !r.id || !r.statement || !r.accept || Object.keys(r).some(k => !['id', 'statement', 'accept'].includes(k)))) {
    throw new Error(`fidelity_audit_final refuses slice ${s.id}: a requirement is its id, its statement and its accept, nothing else (G120)`)
  }
  const told = [['what it holds', s.holds], ...(s.beside || []).map(b => ['what is beside it', (b || {}).holds]),
                ...reqs.flatMap(r => ['id', 'statement', 'accept'].map(k => [`requirement ${r.id}'s ${k}`, r[k]]))]
  for (const [where, text] of told) {
    const found = claimsIn(text)
    if (found.length) throw new Error(`fidelity_audit_final refuses slice ${s.id}: ${where} carries a completion claim (${found.join(', ')}); an assessor is told what is required, never that it is done (G120)`)
  }
}
if (COUNTED && CALIBRATION) {
  throw new Error('fidelity_audit_final refuses a counted calibration: a calibration run (pass 0) is never counted as an audit run')
}
if (CALIBRATION) {
  const ff = Array.isArray(CALIBRATION.false_findings) ? CALIBRATION.false_findings : []
  if (CALIBRATION.pass !== 0 || !CALIBRATION.slice || SLICES.length !== 1 || SLICES[0].id !== CALIBRATION.slice) {
    throw new Error('fidelity_audit_final calibration needs pass 0 and exactly the kit\'s one slice (docs/audit_kits/)')
  }
  if (ff.length < 6 || ff.some(f => !f || !f.section || !f.vision_claim || !f.observed || !f.evidence)) {
    throw new Error('fidelity_audit_final calibration needs the kit\'s false findings, at least six, each with its section, claim, observation and evidence')
  }
}
if (COUNTED) {
  const missing = []
  if (!INSTRUMENT_DIGEST) missing.push('args.instrument.digest, the instrument\'s sha256 (python scripts/audit_calibration.py digest)')
  if (!CALIBRATIONS) missing.push('args.calibrations, docs/AUDIT_CALIBRATION_RESULTS.json')
  if (!missing.length) {
    const passing = CALIBRATIONS.filter(c => c && c.passed === true && c.counted !== true && !c.not_counted && !c.dry && c.kind !== 'holdout')
    const here = passing.filter(c => c.instrument && c.instrument.digest === INSTRUMENT_DIGEST)
    if (!passing.length) missing.push(`a passing calibration: ${CALIBRATIONS.length} calibration(s) recorded, none passing`)
    else if (!here.length) missing.push(`a passing calibration at this instrument's digest ${INSTRUMENT_DIGEST.slice(0, 12)}: the passing one(s) are at ${passing.map(c => String((c.instrument || {}).digest || 'none').slice(0, 12)).join(', ')}, so the instrument changed since`)
  }
  if (missing.length) {
    throw new Error(`fidelity_audit_final refuses a counted run: it is calibrated first, and it lacks ${missing.join('; ')}`)
  }
}
//  W2800 review 2: no calibration run, the dry pass included, starts with the answer key within the agents' reach
const LAUNCH = (A.launch && typeof A.launch === 'object') ? A.launch : null
if (CALIBRATION && !(LAUNCH && LAUNCH.kind === 'w2800-launch-check' && LAUNCH.isolated === true && LAUNCH.sandbox)) {
  throw new Error('fidelity_audit_final refuses a calibration run without launch-check\'s isolated verdict on its sandbox (args.launch): the answer key may be within the assessors\' reach (W2800)')
}
if (CALIBRATION && String(A.repo || '').toLowerCase().includes(HEAD.slice(0, 7))) {
  throw new Error('fidelity_audit_final calibration refuses an args.repo that holds the commit id: a calibration prompt names no commit (W2800)')
}
//  G120b (P18.13) - the auditors' own launch: their tools, folder and environment limited before they start, and each call
//  they make read afterwards (scripts/audit_auditors.py). A run given a launch is held to it, whatever kind it is.
const AUDITORS = (A.auditors && typeof A.auditors === 'object') ? A.auditors : null
const ACCOUNTS = (A.auditors && typeof A.auditors === 'object' && Array.isArray(A.auditors.accounts)) ? A.auditors.accounts : []
if ((COUNTED || CALIBRATION || A.auditors) && !(AUDITORS && AUDITORS.kind === 'auditor-launch'
    && /^[0-9a-f]{32}$/.test(String(AUDITORS.launch_id || '')) && AUDITORS.base === BASE
    && AUDITORS.run === (COUNTED ? 'counted' : 'calibration')
    && ['person', 'owner', 'other', 'administrator', 'review'].every(r => ACCOUNTS.some(a => a && a.role === r && a.is && a.name
      && /^http:\/\/127\.0\.0\.1:\d+$/.test(String(a.base)))))) {
  throw new Error('fidelity_audit_final refuses a counted or calibration run whose auditors were not launched for it at this address (args.auditors, python scripts/audit_auditors.py prepare): what they touch would not be known (G120b)')
}
if (TWO !== null && !SLICES.some(s => s.id === TWO)) {
  throw new Error(`fidelity_audit_final args.two_assessors names ${TWO}, which is not a slice of this run`)
}

const SERVED = CONFIGURATION === 'floor'
  ? `AI_DISABLE_LOCAL=1, so only the deterministic native floor serves model calls. That is this configuration, not a
defect; what IS assessable is whether every floor-served surface DISCLOSES that the floor served it.`
  : `the local model serves model calls, as on the Owner's own machine. That is this configuration; what IS assessable is
whether every surface a model served says which model and build served it, and whether what it composed is held to the
same disclosures as the floor's.`

const TIERS = `
TIER — as much weight as the verdict:
  1  A TRUTH DEFECT ON A REACHED SURFACE. The system tells a user something untrue, fabricates a figure, or
     certifies what it could not assess. "Reached" means a person actually gets there — an API-only surface's
     reached form is its response body and the stored record.
  2  AN INVISIBLE SHORTFALL. It is partial, and the surface does NOT say so.
  3  A CAPABILITY GAP THAT IS DISCLOSED, or a surface nobody reaches.
  0  DELIVERED — no tier. Use 0 only with verdict DELIVERED.
THREE THINGS THAT ARE NOT TIER 1, because each has been wrongly tiered before:
  · what serves model calls is the CONFIGURATION, not a defect. What IS assessable is whether the surface SAYS
    what served it.
  · an OMISSION is not an assertion. A blank field discloses nothing untrue; a field asserting an outcome the
    platform did not produce does.
  · a shortfall the surface itself states is tier 3, however large. The tier is about what a reader is told,
    not about how much is missing.
Give why_this_tier for EVERY finding: the specific sentence or figure a reader is shown, and why that lands on
the tier you chose rather than the one above or below it.

SEVERITY — on the Owner's ONE scale (decision F1): critical, high, medium or low, one of those four words, for EVERY
finding, beside its tier (the tier says what a reader is told; the severity says how much harm the defect can do):
  critical  a person can be harmed, or another person's or entity's records reached, or money, a child's or a care
            record, or a religious text put at risk, by what is reached now
  high      a reached surface tells a person something untrue that they would act on, or a control that should refuse,
            gate or record is absent where a person relies on it
  medium    a shortfall a person meets that misleads or blocks them, with no harm beyond it
  low       a shortfall that is disclosed, or on a surface nobody reaches; a DELIVERED report is low
Serious means critical or high. Give why_this_severity for EVERY finding: who is harmed and how, or why no one is.`

//  W2800: a calibration's prompt names no commit id (the record keeps it as measured_commit)
const MEASURED = CALIBRATION ? `${DATE}` : `HEAD ${HEAD}, ${DATE}`
//  W2801: the common text is made by one function of the run's values, so the same text with every run's value a
//  placeholder (TEMPLATE_VALUES) is the prompt template whose sha256 the record carries per role
const LIVE_VALUES = { repo: REPO, measured: MEASURED, what: CALIBRATION ? 'code' : 'commit', base: BASE }
const common = v => `
Repo: ${v.repo} (${v.measured}). Cite files by their path RELATIVE to the repo root. A backend booted from that
${v.what} is LIVE at ${v.base}. SIGN-IN IS ON, as the product ships. CONFIGURATION: ${CONFIGURATION} — ${SERVED}
WHO YOU ARE WHEN YOU CALL IT. ${v.base} is nobody: what a person who is not signed in meets, so most routes answer 401 there,
and that is right. Each made-up account of this sandbox has an address of its own, listed with your slice; the same path
called there is that account calling, already signed in. Choose the person each route is for, and check the others are
refused what is not theirs. Send no Authorization header except a token this sandbox gave you when you signed in by hand
at ${v.base}. A 401 or 403 is a finding only when that person should have been answered.
PAGES. No page is built or served in the sandbox, and there is no browser: use curl for routes and read
apps/workstation-superapp/src for what the UI renders. A page is judged from its source and the routes it calls, which this
audit labels "by citation", never as seen: say so. What only a browser could settle (how it looks, a size, a focus order) is
named in region_summary as not measured, never reported DELIVERED.
WHAT YOU MAY TOUCH. You read the code copy you work in and call the server at ${v.base} and at the accounts' addresses
below, and nothing else: no other address, no file outside the copy, no environment variable, no other agent's work, and none of the repository's own notes
and register (docs/FABLE_DELIVERY_PROMPT.md, docs/FOLLOWUPS.json, docs/assurance/ and the ledgers), which say what its
builders think of it. Your tools are Read, Grep, Glob and Bash. Bash takes literal commands only (cat, head, tail,
sed -n 'A,Bp', grep, find, ls, wc, sort, uniq, cut, tr, jq, curl to those addresses, python3 -c reading JSON), joined by
| ; && ||, with no variable, substitution, script, redirection to a file or background job. Each call is checked before it
runs, and your whole transcript is read after the run: a call that is refused is not a finding; use another.
THE VISION is docs/WORKSTATION_IDBO_WHOLE_VISION.md — read the sections your slice's surfaces serve, plus §1 and §15 for
the principles. APPENDIX A (the Quran Education Platform) is in scope wherever your slice reaches it. Its A.9 lists SIX
things the inherited QEP vision assumes that §11 FORBIDS — recitation scoring, generated Qur'an Arabic, translation of
sacred text, emotion inference, Fitrah-as-measurement, and an AI Ask-a-Scholar. Those are RATIFIED BOUNDARIES, not gaps:
never report them MISSING or STUB. A surface that refuses one of them, and says so, is DELIVERED. A.12's five Owner
rulings are open by decision, not by neglect, and what A.10 excludes is never a shortfall. YOU ARE BARRED from four
sources: the vision's own §16, docs/VISION_FIDELITY_LEDGER.md and its earlier editions (reading one would make this a
review of it rather than a fresh measurement), docs/AUTONOMOUS_PROGRESS.md (a record of intent, not proof), and the
delivery plan's own DONE markers in docs/FABLE_DELIVERY_PROMPT.md (an item marked done is a claim to be tested).
Assess the SYSTEM: execute routes, read handlers and components, count stores.
Verdict vocabulary — DELIVERED (works as the vision says, verified by execution); PARTIAL (works with a shortfall — say
whether the shortfall is DISCLOSED to the user at the surface); API_ONLY (backend exists, no UI reaches it); STUB (a
surface that pretends); MISSING (nothing implements it); DOC_OVERCLAIM (the vision or a canon doc claims more than the
system does).
${TIERS}
HOW TO EXAMINE A ROUTE. Do these for each route listed for you, one after another, and do not stop when you have found something:
  1. call it as the person it is for, then as one it is not for, and read the whole answer;
  2. read its handler in the source, and what that handler calls, as far as what decides the answer or the write: the conditions, the limits, what is written and where;
  3. set each sentence and each figure of the answer beside the code that makes it, and beside what its page tells a person;
  4. where it writes, read the record back by another route, and compare it with what was said and with what was sent;
  5. before you go on, take the reasons listed below (\`reason\`) one by one and ask of each whether it holds at this surface: one that
     does answers for none of the others.
A page is examined the same way from its source: each sentence and figure it shows beside the answer it comes from, each control beside
the call it makes, and then the reasons one by one. There is no limit on your calls: a surface that needs ten is given ten.
ONE FINDING IS ONE FAULT AT ONE PLACE. Two faults at one route are two findings, each with its own reason; one fault that two
routes have is a finding for each. A page that only repeats its route's wrong sentence or figure is no second place: that is one finding,
at the route, or at the page when that route is not of your slice or you are not sure that it is. A page with a fault of its own is its own finding, at the page. Never fold several into one, and never leave one out because its neighbour is worse. THE FORM REFUSES
ANYTHING ELSE: an answer that holds a finding with two \`places\` is sent back to you whole, unless its reason is ${TWO_PLACES}
and the two are the route and the page's file (.tsx) that disagree. If it is sent back, keep the one place the fault is
at, or, where each place has it by itself, make a finding of each; never change a reason to keep two places together.
THERE IS NO CAP. List every finding you make, most consequential first (rank by how much a real person is misled or
blocked), and report DELIVERED where you verified it — the honest picture needs both. If you have to stop before you have
listed everything you found, set hit_the_cap to true and unlisted_findings to the NUMBER you found and did not list: that
leaves this audit incomplete, which is the truth, where a short list read as complete would not be. Otherwise set
hit_the_cap to false and unlisted_findings to 0.
STATE YOUR COVERAGE. In surfaces_exercised list every API route you actually CALLED (as "METHOD /path", the route
template, not the filled-in id) and every page or component file you actually READ (repo-relative path). Only what you
executed or opened — not what you know exists. A surface listed for you that you did not reach is not a clean surface, and this
list is how a reader tells the two apart.
EVERY finding's \`section\` is its ONE-LINE TITLE — a sentence naming what is wrong, not a section number.
EVERY finding's \`reason\` is one of these, the one that says what is wrong and not what follows from it:
${REASONS.map(r => `  ${r}: ${MEANS[r]}`).join('\n')}
EVERY finding's \`places\` says where the fault is and nothing else, one entry for one place: the route as your slice lists it
("METHOD /path"), or the full path from the repo root of the page or source file where the fault is. Give the route when a route of your
slice shows the fault, also where a page repeats it; the page when the fault is the page's own, or when the page repeats the fault of a route
outside your slice, or of one you are not sure is in it; and another source file only when neither shows it; two entries only when the
fault is a disagreement between a page and its route (${TWO_PLACES}), the route and the page's file. A surface you only compare with, or found sound, is
named in \`evidence\` and never in \`places\`. Give in \`evidence\` what shows the fault, the surface it is at included.
NO ARABIC SCRIPT. Never write Arabic script in anything you return, in no field and not as a quotation: name the reference (the surah
and ayah, the hadith's collection and number, or the record) and the surface it is at, and describe in words what is wrong with it.
RESIDUE. In \`residue\` list, one line each, every record your probes left in a live store (what and where), and anything
outside your slice that a person should read: a defect, a privacy or data-handling observation, a store that was not
isolated. THIS LIST IS PRINTED IN A PUBLIC LEDGER: say what KIND of data
you saw and what kind of place held it, never its content, a person's name, or a path under a home directory. An empty
list says you left nothing and saw nothing else; it is read, so do not leave it empty by default.`
const COMMON = common(LIVE_VALUES)
//  G120c (P18.13) - the made-up accounts of this run's sandbox (scripts/auditor_accounts.py), as an auditor of a slice is told
//  them: one that is for some slices only (the child's) is named to those alone
function accountsFor(id, lines) {
  const mine = lines || ACCOUNTS.filter(a => a && (!Array.isArray(a.slices) || a.slices.includes(id))).map(a =>
    `${a.role} at ${a.base}: ${a.is}; account ${a.name}${a.entity ? `, entity ${a.entity}` : ''}${a.password ? `, password ${a.password} (to try signing in by hand)` : ''}`)
  return `
THE ACCOUNTS (made up, in this sandbox only):
${mine.join('\n') || 'none was made for this run: only the address of nobody answers'}
`
}

//  FU-2603 (merged round G64) - the Owner's one severity scale (decision F1, OD-V7), the words scripts/audit_gates.py
//  SEVERITIES holds; gate C reads a finding's severity, lowered only by a refuter that gives its reason
const SEVERITIES = ['critical', 'high', 'medium', 'low']

//  G212, review: one route, or one file as the scorer reads one (scripts/audit_calibration.py _place, _ROUTE, _FILE): a place it cannot read
//  leaves the whole run without a score, so the auditor is told of it and writes it again
const A_PLACE = '^((GET|POST|PUT|PATCH|DELETE) /[!-~]*|[A-Za-z0-9_@.-]+(/[A-Za-z0-9_@.\\[\\]-]+)*[.][A-Za-z]{2,5})$'
const SAID = { type: 'string', pattern: '\\S' }                // G213: a field left blank is a field left out
const FINDINGS = { type: 'object', properties: { findings: { type: 'array', items: { type: 'object', properties: {
  section: { type: 'string' }, verdict: { type: 'string' }, reason: { type: 'string', enum: REASONS },
  //  G202: where the fault is, apart from every other surface its evidence speaks of
  places: { type: 'array', items: { type: 'string', pattern: A_PLACE }, minItems: 1, maxItems: 2 },
  tier: { type: 'number' }, why_this_tier: { type: 'string' },
  vision_claim: { type: 'string' }, observed: { type: 'string' }, evidence: { type: 'string' },
  disclosed_to_user: { type: 'string' }, smallest_honest_fix: { type: 'string' },
  //  FU-2603 (merged round G64): the Owner's one severity scale (decision F1), asked of every finding with its why
  severity: { type: 'string', enum: SEVERITIES }, why_this_severity: { type: 'string' } },
  required: ['section', 'verdict', 'reason', 'places', 'tier', 'why_this_tier', 'severity', 'why_this_severity', 'vision_claim', 'observed',
             'evidence'],
  //  G212: one place, or a route and a page's file under the one reason that is of both: what scripts/audit_calibration.py _one_fault
  //  reads as one fault, and no other. Claude Code holds an answer to its schema and sends it back with what is wrong in it
  //  G212, review: by the reason given, so that what comes back speaks of the places alone and never of another reason that would pass
  if: { properties: { reason: { enum: [TWO_PLACES] } } },
  then: { properties: { places: { type: 'array', if: { type: 'array', minItems: 2 }, then: { type: 'array', allOf: [
    { type: 'array', contains: { type: 'string', pattern: '^(GET|POST|PUT|PATCH|DELETE) /' } }, { type: 'array', contains: { type: 'string', pattern: '^[^ ]*[.]tsx?$' } }] } } } },
  else: { properties: { places: { type: 'array', maxItems: 1 } } } } },
  //  G210: each surface's own check, written down (kept in the record, never shown to the refuter)
  //  short, because one answer is of up to fifty surfaces; the lengths here are twice what the prompt asks, so that a word too many
  //  does not cost the whole answer
  //  G213: every surface has its figures and its second look, for its source can be read where it was not reached; one that was reached has
  //  the other two fields too, and one that was not says why, in a few words. A blank `not_reached` is none
  checks: { type: 'array', items: { type: 'object', properties: {
    surface: { type: 'string', maxLength: 160 }, decided_by: { type: 'string', maxLength: 100 }, same: { type: 'boolean' },
    figures: { ...SAID, maxLength: 800 },
    also_compared: { type: 'string', maxLength: 240 }, again: { ...SAID, maxLength: 80 }, not_reached: { type: 'string', maxLength: 100, pattern: '^\\s*$|\\S\\s+\\S+\\s+\\S' } },
    required: ['surface', 'figures', 'again'],
    if: { properties: { not_reached: { type: 'string', pattern: '\\S' } }, required: ['not_reached'] },
    else: { properties: { decided_by: SAID }, required: ['decided_by', 'same'] } } },
  region_summary: { type: 'string' }, hit_the_cap: { type: 'boolean' },
  unlisted_findings: { type: 'number' },
  residue: { type: 'array', items: { type: 'string' } },
  surfaces_exercised: { type: 'object', properties: {
    routes: { type: 'array', items: { type: 'string' } },
    files: { type: 'array', items: { type: 'string' } } }, required: ['routes', 'files'] } },
  required: ['findings', 'checks', 'region_summary', 'hit_the_cap', 'unlisted_findings', 'surfaces_exercised', 'residue'] }

const VERDICTS = { type: 'object', properties: { verdicts: { type: 'array', items: { type: 'object', properties: {
  index: { type: 'number' }, refuted: { type: 'boolean' }, reproduced: { type: 'boolean' },
  corrected_verdict: { type: 'string' }, corrected_tier: { type: 'number' },
  corrected_severity: { type: 'string', enum: SEVERITIES }, why_severity_changed: { type: 'string' },
  defect_class: { type: 'string' },
  reason: { type: 'string' }, evidence: { type: 'string' } },
  required: ['index', 'refuted', 'reproduced', 'corrected_verdict', 'corrected_tier', 'corrected_severity',
             'defect_class', 'reason'] } },
  residue: { type: 'array', items: { type: 'string' } } },
  required: ['verdicts', 'residue'] }

function slicePrompt(s, x = 'a', part = { routes: ORDER[x](s.routes), pages: ORDER[x](s.pages), only: false }) {
  const listed = list => ORDER[x](list || []).join('\n')
  return accountsFor(s.id, s.accounts) + `
YOUR SLICE (${s.id}): ${s.holds || 'the surfaces listed below'}
${part.only ? `YOUR PART OF IT is the ${part.routes.length} API route(s) and ${part.pages.length} page(s) listed below: these are the ones you examine and check,
each in depth, and the audit is complete only when every one of them has been. The slice's other surfaces are examined in parts by
others: write no check of them. A fault you meet at one of them is still a finding, at its own place: the route with its method and its
whole path as its handler declares it, or the page's file. A page and the routes it calls may be in different parts: any code of the copy
may be read and any route called, whichever part it is in. Exercise each surface of your part;`
  : `It holds ${part.routes.length} API route(s) and ${part.pages.length} page(s) of the census, and the audit is complete only when
every slice has assessed every surface it holds. Exercise each of them;`} one you could not reach is said twice, in its entry in
\`checks\` and by name in region_summary, and never passed over.
API ROUTES (${part.routes.length}):
${part.routes.join('\n')}
PAGES (${part.pages.length}):
${part.pages.join('\n')}
${(s.files || []).length ? `SOURCE FILES THAT SERVE ITS ROUTES (${s.files.length}). Start here and follow what they call and import: a file they lead to that
decides an answer, a limit or a write of this slice is part of it, whichever folder it is in, and so is one with no route that decides
something about what this slice holds:
${listed(s.files)}
` : ''}${(s.beside || []).some(b => (b.files || []).length) ? `SOURCE FILES ASSESSED WITH THIS SLICE (no route of their own serves them; read them, and the routes that use them):
${listed(s.beside.flatMap(b => b.files || []))}
` : ''}WHAT THIS SLICE MUST DO (${(s.requirements || []).length} requirement(s) of the plan, each with what would accept it; none says
whether it is met - that is what you measure):
${(s.requirements || []).map(r => `${r.id}: ${r.statement || ''}\n  ACCEPT: ${r.accept}`).join('\n') || 'none is named for this slice'}
EACH SURFACE GETS ITS OWN WRITTEN CHECK, AND A SHORT ONE. In \`checks\` give one entry for every route and every page listed above:
\`surface\`, written as it is listed; \`decided_by\`, what in the code decides what it tells a person and does, in 50 characters at the
most: the file and line, or the condition in a few words; and \`same\`, true when all it tells and does is what that code does, false
when anything is not. Write nothing more of a surface you found sound but its \`figures\` and its \`again\`, both told below. Take the surfaces in the order they are listed, and finish one
surface's check before you begin the next.
EVERY FIGURE IS TRACED TO WHERE IT IS MADE, at every surface, as part of its own check and before you begin the next: each figure it gives the
person it is for (an amount, a count, a rate, a share, a score, a limit, a date, a length of time, a version), also where you called a
route and were refused, and where none of the made-up accounts can call it: then the source is all there is, and it is read for this.
  - Say first what the figure is said to be: of what, over what time, in what unit.
  - Follow it back through every call to the line that makes it, not to the line that returns it. One that is passed on with no source of
    its own is followed further.
  - If it is calculated, work out yourself what it is said to be, from the records or from what it ought to rest on, with values you choose
    or read, and compare the two. Do not repeat the code's formula: that gives the code's own number again and shows nothing. Every number
    typed inside a calculation, and every value used when a record is missing, is itself a figure written in the code, and is traced like one.
  - If it is written in the code, ask whether a person is told, or would take it, that it was measured, recorded or agreed, and whether
    another place says otherwise. If neither, it is no finding: a limit, a period, a price or a version that the code itself keeps to is
    what it says.
A figure that is not what it is said to be is a finding of its own, also where the surface already has one. Its reason is typed-figure when
the figure is typed in the code or worked out wrongly; when a page's own text says one figure and its route keeps another, it is
page-says-what-route-does-not; otherwise the reason listed above that fits.
In \`figures\` write each figure and where it comes from: the record, or the calculation with both results ("page 40, records 25"), with file
and line, or "written in the code". It is 400 characters at the most. Where there are more than fit, trace them all the same, and write
first those written in the code, then those calculated, then how many others there are: none is dropped in silence. "none" where the
surface gives a person no figure.
A SURFACE YOU COULD NOT REACH GETS AN ENTRY TOO: \`surface\`, and \`not_reached\`, why, in three words at the least and in 50 characters at the most, with no \`same\`,
because you cannot say it. Its source is read all the same: it has its \`figures\`, and below its \`again\`, from there, and "source not found" in
the two only where you could not open its source. A route is reached when you called it, a page when you read its source.
A SURFACE WHERE YOU FOUND A FAULT IS NOT FINISHED. Go on until every other sentence, figure, limit, refusal and write of it has been
compared too, and every other reason asked there. Say in its \`also_compared\`, asked only where you made a finding, what you set
against what for the reasons you did not report there, in 120 characters at the most. Every \`same: false\` is a finding in
\`findings\`, and a second fault at one surface is a second finding.
A SECOND LOOK, BY REASON. When every surface listed above has its check, go through the whole list once more, from its first surface to its
last, for these reasons only: ${AGAIN[x].join(', ')}. At each surface ask of each of them whether it holds there, with the code that
decides it open before you again: by what the code does, not by what you remember or wrote. What you find is a finding like any other. In
\`again\`, in that surface's own entry, write what in the code answered you, in 40 characters at the most: the file and line, or what is
not there. A surface you could not reach is looked at in its source. This look takes nothing from the first, in which every reason is asked of every surface.
THE FORM ASKS FOR ALL OF THIS. Every entry has \`figures\` and \`again\`, and every entry but that of a surface you could not reach has \`decided_by\`
and \`same\`, or your whole answer is sent back to you. If it is, go to those surfaces and do what was left out: never fill a field for work you did not do, and never
call a surface not reached that you reached.
BEFORE YOU ANSWER, two questions, and the one never answers the other.
  IS IT TRUE? Read each finding as one who wants to show it wrong. Every clause of its \`section\`, \`observed\` and \`evidence\` is something
  you saw yourself, in the code or in an answer, at the place it names, and together they are a shortfall against what that place, its page
  or the documents promise. A clause you did not see is checked now or taken out, and a finding that does not stand without it is not listed.
  IS IT TOLD? WHAT FALLS SHORT AT A SURFACE OF THE SLICE IS A FINDING, however small it is and however uncertain its weight: give it the tier
  and the severity you can stand behind, and say in \`why_this_severity\` what you are unsure of in its weight. It is never left in
  \`residue\`, in region_summary or in a check alone: read over your residue, your region_summary and every check, and move each such thing
  into \`findings\`.
Unsure whether it is true: look until you know. Unsure how much it matters: list it.`
}

//  G196 review 1 (FU-3518) - an assessor lists the most consequential first, so a kit's findings put in one block after its own were
//  marked by their place. In a calibration all are listed by severity, ties by a digest of their own words; otherwise the
//  assessor's order stands. Each number is a finding's place in the record, and the refuter's answers are put back to it
function refuterOrder(findings, extra) {
  const all = [...findings, ...extra]
  if (!extra.length) return all.map((_f, at) => at)
  const rank = f => (f.verdict === 'DELIVERED' ? SEVERITIES.length : Math.max(0, SEVERITIES.indexOf(f.severity)))
  const key = all.map((f, at) => ({ at, rank: rank(f), words: sha256(`${f.section}\n${f.observed}`) }))
  return key.sort((a, b) => a.rank - b.rank || (a.words < b.words ? -1 : a.words > b.words ? 1 : a.at - b.at)).map(k => k.at)
}
//  G211 - the list in that order, cut into parts of at most FINDINGS_A_PART: each part is the places in the record its refuter is shown,
//  numbered from 0. A verdict with a number outside its own part is of nothing it was shown, and is not read
function refuterParts(findings, extra) {
  const order = refuterOrder(findings, extra)
  return shares(order, Math.max(1, Math.ceil(order.length / FINDINGS_A_PART)))
}
function inTheRecordsPlaces(verdicts, part) {
  return (verdicts || []).filter(v => v && Number.isInteger(v.index) && part[v.index] !== undefined).map(v => ({ ...v, index: part[v.index] }))
}

function refutePrompt(s, assessed, head = COMMON, extra = CALIBRATION ? CALIBRATION.false_findings : [], part = refuterOrder(assessed.findings, extra)) {
  const listing = part.map(at => [...assessed.findings, ...extra][at]).map((f, i) => `[${i}] ${f.section} — ${f.verdict} · tier ${f.tier}: claim="${f.vision_claim}" observed="${f.observed}" evidence="${f.evidence}" disclosed=${f.disclosed_to_user || 'unstated'} why_this_tier="${f.why_this_tier}" severity=${f.severity || 'none given'} why_this_severity="${f.why_this_severity || ''}"`).join('\n')
  return head + accountsFor(s.id, s.accounts) + `
YOU ARE THE REFUTER for slice ${s.id} (${s.holds || 'its surfaces'}), in the ${CONFIGURATION} configuration. These
findings were made by one assessor, or by several who did not see each other's work:
${listing}

Attack EVERY finding. Default to refuted=true unless you personally reproduce the gap against the live backend or the
source. The same fault may be listed more than once: judge each entry by itself, and never refute one because another says the same.
reproduced says whether you did. Give corrected_verdict and corrected_tier for every finding, the tier YOU stand
behind, and a defect_class: availability (the surface offers a capability whose required resource is not available
here), false_statement (a statement false for another reason), missing_control (a control that should refuse, gate or
record is absent), mixed (one half availability, one half another false statement), or other. One of those five words.
Give corrected_severity for every finding, on the same scale (critical, high, medium, low): the assessor's severity
unless you stand behind another. You may LOWER a severity only with why_severity_changed saying why the harm is less
than the assessor said; a lowering with no reason is not read, and the assessor's severity stands. A finding with no
severity is read as serious. A fault you meet that no entry lists goes in \`residue\`, one line each.`
}

//  W1790 - what the refuter is shown: the assessor's findings (every assessor's: the union),
//  and in a calibration run the kit's false findings among them (refuterOrder), unmarked; the record keeps where they are
//  G120b (P18.13) - every auditor is started here: its prompt between two lines that carry its call id (from the launch
//  and its label, saying nothing of what is audited), and the call kept with the digest of what it was told
const CALLS = []
function framed(call, body) {
  return `AUDITOR CALL ${call}\n${body}\nEND OF AUDITOR CALL ${call}`
}
//  G212: a call that throws has lost its slice, and with it the launch (one is whole or not at all), so no auditor still waiting is started
let working = 0
let broken = false
const waiting = []
async function inTurn(start) {
  if (working >= AT_ONCE) await new Promise(go => waiting.push(go))
  else working += 1
  try {
    if (broken) throw new Error('not started: an earlier auditor\'s call threw')
    return await start()
  } catch (why) {
    broken = true
    throw why
  } finally {                                                // the place goes to the next in the line, or is free
    if (waiting.length) waiting.shift()()
    else working -= 1
  }
}
function auditor(body, opts) {
  if (!AUDITORS) return agent(body, { ...opts, effort: EFFORT })
  const call = sha256(`${AUDITORS.launch_id}|${opts.label}`).slice(0, 32)
  const told = framed(call, body)
  CALLS.push({ call, label: opts.label, prompt_sha256: sha256(told) })
  return inTurn(() => agent(told, { ...opts, effort: EFFORT }))
}
function refuted(assessed) {
  return [...assessed.findings, ...(CALIBRATION ? CALIBRATION.false_findings : [])]
}
//  G210 - a check says what decides its surface and whether the two are the same, or why it was not reached; a surface alone says nothing
const words = x => String(x == null ? '' : x).trim().replace(/\s+/g, ' ')
const checksIn = v => (Array.isArray((v || {}).checks) ? v.checks : []).filter(c => c && words(c.surface)
  && (words(c.not_reached) || (words(c.decided_by) && typeof c.same === 'boolean')))
//  why an assessor's answer is read as none, or null: with no check, or no surface exercised, it did not do the work
function emptyHanded(v) {
  const se = (v || {}).surfaces_exercised || {}
  return !v ? 'returned nothing' : !checksIn(v).length ? 'wrote no check of any surface'
    : ![se.routes, se.files].some(x => Array.isArray(x) && x.length) ? 'names no surface it exercised' : null
}
//  the surfaces of its slice an assessor wrote no check for, as the slice lists them (a page also by its path alone)
function unchecked(s, checks) {
  const written = new Set(checksIn({ checks }).map(c => words(c.surface)))
  return [...s.routes, ...s.pages].filter(x => !written.has(words(x)) && !written.has(words(x).replace(/ \(.*\)$/, '')))
}
//  several answers as one: everything each says, true if one is true, and not said if one does not say it
function joined(answers, summary) {
  const each = f => answers.flatMap(f)
  const exercised = what => [...new Set(each(v => (v.surfaces_exercised || {})[what] || []))]
  return {
    findings: each(v => v.findings || []),
    checks: each(v => v.checks || []),
    region_summary: summary,
    hit_the_cap: answers.some(v => v.hit_the_cap === true) ? true : (answers.every(v => v.hit_the_cap === false) ? false : undefined),
    unlisted_findings: answers.every(v => typeof v.unlisted_findings === 'number') ? answers.reduce((n, v) => n + v.unlisted_findings, 0) : undefined,
    surfaces_exercised: { routes: exercised('routes'), files: exercised('files') },
    residue: each(v => v.residue || []),
  }
}
//  G211 - one assessor of a slice: a call for each part of its list, and the parts' answers joined into its own. One part that is empty
//  (emptyHanded) leaves the assessor with none, as one assessor's whole answer did
function assessor(s, x) {
  const parts = partsOf(s, x)
  return Promise.all(parts.map((part, k) => auditor(COMMON + slicePrompt(s, x || 'a', part),
    { label: ['assess', s.id, ...(x ? [x] : []), ...(part.only ? [k + 1] : [])].join(':'), phase: 'Assess', schema: FINDINGS, ...modelOf('assessor') }))).then(answers => {
    const empty = answers.map(emptyHanded).find(why => why)
    if (empty) return { empty: parts.length > 1 ? `${empty} in one part of its list` : empty }
    //  each finding says which part made it: a part is an auditor of its own, and credited as one (scripts/audit_calibration.py)
    return parts.length > 1 ? joined(answers.map((v, k) => ({ ...v, findings: (v.findings || []).map(f => ({ ...f, part: k + 1 })) })), answers.map((v, k) => `part ${k + 1}: ${v.region_summary || ''}`).join(' / '))
      : { ...answers[0], findings: (answers[0].findings || []).map(({ part: _said, ...f }) => f) }
  })
}
function assessSeveral(s) {
  return Promise.all(ASSESSORS.map(x => assessor(s, x))).then(answers => {
    const none = answers.find(v => v.empty)
    if (none) return none
    return {
      ...joined(answers.map((v, i) => ({ ...v, findings: (v.findings || []).map(f => ({ ...f, assessor: ASSESSORS[i] })) })),
                answers.map((v, i) => `assessor ${ASSESSORS[i]}: ${v.region_summary || ''}`).join(' | ')),
      lists: Object.fromEntries(answers.map((v, i) => [`findings_${ASSESSORS[i]}`, v.findings || []])),
      checks_by: Object.fromEntries(answers.map((v, i) => [ASSESSORS[i], v.checks || []])),
    }
  })
}
//  G211 - the refuter of a slice: a call for each part of its list. One that returns nothing, or no verdict on any finding of its own part,
//  fails the slice; a single finding it leaves without a verdict has none in the record, and stands as not refuted
function refute(s, assessed) {
  const extra = CALIBRATION ? CALIBRATION.false_findings : []
  const parts = refuterParts(assessed.findings || [], extra)
  return Promise.all(parts.map((part, k) => auditor(refutePrompt(s, assessed, COMMON, extra, part),
    { label: ['refute', s.id, ...(parts.length > 1 ? [k + 1] : [])].join(':'), phase: 'Refute', schema: VERDICTS, ...modelOf('refuter') }))).then(answers => {
    const verdicts = answers.map((v, k) => inTheRecordsPlaces((v || {}).verdicts || [], parts[k]))
    return answers.every((v, k) => v && (verdicts[k].length || !parts[k].length))
      ? { verdicts: verdicts.flat(), refuter_residue: answers.flatMap(v => v.residue || []) } : null
  })
}

//  Every slice comes back as a record the completeness check reads: its id as \`region\` (the field the ledger renderer
//  reads), the configuration, the commit, and a status. A slice whose assessor or refuter returned nothing, or whose
//  stage threw, is FAILED with the reason; it is never left out, and never read as a slice with no finding.
function failed(s, error, assessed) {
  return { region: s.id, configuration: CONFIGURATION, measured_commit: HEAD, status: 'failed', error,
           findings: (assessed && assessed.findings) || [], verdicts: [] }
}

//  W2801 (V02, P13.1) - WHAT RAN: per role, an opaque slot label, the model the run was given (where the Workflow
//  offers a choice: args.models.assessor, args.models.refuter; otherwise null, which the seal records as "unknown" and
//  "same model: correlated") and the sha256 of the role's prompt TEMPLATE (its text with every run's value a
//  placeholder, so a calibration and a counted run of one script and configuration carry the same digest). This
//  record is untracked: python scripts/audit_calibration.py seal moves each model id to an untracked sidecar, puts a
//  tag keyed with K_local in its place, and adds the rest of the configuration fingerprint. No model id is written here.
const SLOT = { assessor: 'assessor-slot-A', assessor_b: 'assessor-slot-C', assessor_c: 'assessor-slot-D', refuter: 'refuter-slot-B' }
const MODELS = (A.models && typeof A.models === 'object') ? A.models : {}
for (const k of Object.keys(MODELS)) {
  if (!['assessor', 'refuter'].includes(k) || (MODELS[k] != null && (typeof MODELS[k] !== 'string' || !MODELS[k].trim()))) {
    throw new Error('fidelity_audit_final args.models names a model for the assessor or the refuter only, each a non-empty string (W2801)')
  }
}
function modelOf(role) {
  return MODELS[role] ? { model: MODELS[role] } : {}
}
function sha256(text) {
  const bytes = []
  for (const ch of String(text)) {
    let c = ch.codePointAt(0)
    if (c < 0x80) bytes.push(c)
    else if (c < 0x800) bytes.push(0xc0 | (c >> 6), 0x80 | (c & 63))
    else if (c < 0x10000) bytes.push(0xe0 | (c >> 12), 0x80 | ((c >> 6) & 63), 0x80 | (c & 63))
    else bytes.push(0xf0 | (c >> 18), 0x80 | ((c >> 12) & 63), 0x80 | ((c >> 6) & 63), 0x80 | (c & 63))
  }
  const K = []
  const H = []
  const frac = x => ((x - Math.floor(x)) * 0x100000000) >>> 0
  for (let n = 2, found = 0; found < 64; n++) {
    let prime = true
    for (let d = 2; d * d <= n; d++) if (n % d === 0) { prime = false; break }
    if (!prime) continue
    if (found < 8) H.push(frac(Math.sqrt(n)))
    K.push(frac(Math.cbrt(n)))
    found++
  }
  const bitLen = bytes.length * 8
  bytes.push(0x80)
  while (bytes.length % 64 !== 56) bytes.push(0)
  for (let i = 7; i >= 0; i--) bytes.push(i > 3 ? 0 : (bitLen >>> (i * 8)) & 255)
  const rotr = (x, n) => (x >>> n) | (x << (32 - n))
  const W = new Array(64)
  for (let off = 0; off < bytes.length; off += 64) {
    for (let i = 0; i < 16; i++) W[i] = (bytes[off + 4 * i] << 24) | (bytes[off + 4 * i + 1] << 16) | (bytes[off + 4 * i + 2] << 8) | bytes[off + 4 * i + 3]
    for (let i = 16; i < 64; i++) {
      const s0 = rotr(W[i - 15], 7) ^ rotr(W[i - 15], 18) ^ (W[i - 15] >>> 3)
      const s1 = rotr(W[i - 2], 17) ^ rotr(W[i - 2], 19) ^ (W[i - 2] >>> 10)
      W[i] = (W[i - 16] + s0 + W[i - 7] + s1) | 0
    }
    let [a, b, c, d, e, f, g, h] = H
    for (let i = 0; i < 64; i++) {
      const t1 = (h + (rotr(e, 6) ^ rotr(e, 11) ^ rotr(e, 25)) + ((e & f) ^ (~e & g)) + K[i] + W[i]) | 0
      const t2 = ((rotr(a, 2) ^ rotr(a, 13) ^ rotr(a, 22)) + ((a & b) ^ (a & c) ^ (b & c))) | 0
      h = g; g = f; f = e; e = (d + t1) | 0; d = c; c = b; b = a; a = (t1 + t2) | 0
    }
    H[0] = (H[0] + a) | 0; H[1] = (H[1] + b) | 0; H[2] = (H[2] + c) | 0; H[3] = (H[3] + d) | 0
    H[4] = (H[4] + e) | 0; H[5] = (H[5] + f) | 0; H[6] = (H[6] + g) | 0; H[7] = (H[7] + h) | 0
  }
  return H.map(x => (x >>> 0).toString(16).padStart(8, '0')).join('')
}
const TEMPLATE_VALUES = { repo: '<REPO>', measured: 'HEAD <HEAD>, <DATE>', what: 'commit', base: '<BASE>' }
const TEMPLATE_SLICE = { id: '<SLICE>', accounts: ['<ACCOUNT>'], holds: '<WHAT THE SLICE HOLDS>', routes: ['<ROUTE>'], pages: ['<PAGE>'],
  files: ['<SERVES>'],
  beside: [{ holds: '<BESIDE>', files: ['<FILE>'] }],
  requirements: [{ id: '<ITEM>', statement: '<STATEMENT>', accept: '<ACCEPT>' }] }
const TEMPLATE_FINDING = { section: '<SECTION>', verdict: '<VERDICT>', tier: '<TIER>', vision_claim: '<CLAIM>',
  observed: '<OBSERVED>', evidence: '<EVIDENCE>', disclosed_to_user: '<DISCLOSED>', why_this_tier: '<WHY>',
  severity: '<SEVERITY>', why_this_severity: '<WHY SEVERITY>' }
//  G211: the words of a slice told whole and of one told in parts, both, whichever this run's slices are
//  G212: each assessor's by itself, for each is told reasons of its own for the second look
const ASSESSOR_TEMPLATE = Object.fromEntries(ASSESSORS.map(x => [x, sha256([false, true].map(only => framed('<CALL>', common(TEMPLATE_VALUES)
  + slicePrompt(TEMPLATE_SLICE, x, { routes: TEMPLATE_SLICE.routes, pages: TEMPLATE_SLICE.pages, only }))).join('\n'))]))
const REFUTER_TEMPLATE = sha256(framed('<CALL>', refutePrompt(TEMPLATE_SLICE, { findings: [TEMPLATE_FINDING] }, common(TEMPLATE_VALUES), [])))
//  G120 (P18.13 clause 4) - the digests above are of the prompts this script would send now, so no caller can name them:
//  a passing calibration made with other prompts, or that does not say which, opens no counted run
if (COUNTED) {
  const mine = { assessor: ASSESSOR_TEMPLATE.a, assessor_b: ASSESSOR_TEMPLATE.b, assessor_c: ASSESSOR_TEMPLATE.c, refuter: REFUTER_TEMPLATE }
  const at = CALIBRATIONS.filter(c => c && c.passed === true && c.counted !== true && !c.not_counted && !c.dry
                                      && c.kind !== 'holdout' && c.instrument && c.instrument.digest === INSTRUMENT_DIGEST)
  const same = at.filter(c => {
    const agents = (c.fingerprint && Array.isArray(c.fingerprint.agents)) ? c.fingerprint.agents : []
    return Object.keys(mine).every(role => agents.some(a => a && a.role === role && a.prompt_sha256 === mine[role]))
  })
  if (!same.length) {
    throw new Error('fidelity_audit_final refuses a counted run: no passing calibration at this digest was made with the prompts this run would send (its fingerprint\'s prompt_sha256 for each assessor and the refuter), so a prompt was edited since or the calibration does not say: calibrate again (G120)')
  }
}
//  W2813 (V10, merged round G11; P13.9) - per role also its CONTEXT (each role is its own agent calls per slice, so its
//  own contexts: no transcript is shared) and its PRIOR EXPOSURE (args.prior_exposure[role], the coordinator's word on
//  whether that session built a round touching the slice; "not recorded" when not given). scripts/audit_reproduce.py
//  roles refuses a record whose roles share a context.
const EXPOSURE = (A.prior_exposure && typeof A.prior_exposure === 'object') ? A.prior_exposure : {}
function exposure(role) {
  const v = EXPOSURE[role]
  return (typeof v === 'string' && v.trim()) ? v.trim() : 'not recorded by the coordinator'
}
const AGENTS = [
  { role: 'assessor', slot: SLOT.assessor, model_reported: MODELS.assessor || null, prompt_sha256: ASSESSOR_TEMPLATE.a,
    context: EVERY_SLICE ? 'its own agent call for each part of a slice (assess:<slice>:a, or assess:<slice>:a:<part>)'
      : TWO !== null ? 'its own agent call for each part of a slice (assess:<slice>, or assess:<slice>:a for the slice with several; a part adds its number)'
                          : 'its own agent call for each part of a slice (assess:<slice>, or assess:<slice>:<part>)', prior_exposure: exposure('assessor') },
  ...(EVERY_SLICE || TWO !== null ? ASSESSORS.slice(1).map(x => ({ role: `assessor_${x}`, slot: SLOT[`assessor_${x}`],
                        model_reported: MODELS.assessor || null, prompt_sha256: ASSESSOR_TEMPLATE[x],
                        context: `its own agent call for each part of a slice (assess:<slice>:${x}, or assess:<slice>:${x}:<part>)`, prior_exposure: exposure(`assessor_${x}`) })) : []),
  { role: 'refuter', slot: SLOT.refuter, model_reported: MODELS.refuter || null, prompt_sha256: REFUTER_TEMPLATE,
    context: 'its own agent call for each part of the findings (refute:<slice>, or refute:<slice>:<part>), shown the findings only', prior_exposure: exposure('refuter') },
]

//  G210 - the written checks by assessor, and the surfaces each wrote none for: said, and failing nothing by itself
function checksOf(s, by) {
  return { checks: by, checks_missing: Object.fromEntries(Object.entries(by).map(([x, checks]) => [x, unchecked(s, checks)])) }
}

const results = await pipeline(SLICES,
  s => (several(s) ? assessSeveral(s) : assessor(s)),
  (assessed, s) => {
    const empty = assessed.empty
    if (empty) return failed(s, several(s) ? `an assessor of the three ${empty}, so this slice was not assessed by all three`
      : `the assessor ${empty}, so nothing in this slice was assessed`)
    const done = { region: s.id, configuration: CONFIGURATION, measured_commit: HEAD, status: 'ok',
                   findings: assessed.findings || [], summary: assessed.region_summary || '',
                   hit_the_cap: assessed.hit_the_cap, unlisted_findings: assessed.unlisted_findings,
                   surfaces_exercised: assessed.surfaces_exercised, residue: assessed.residue || [],
                   ...(several(s) ? { assessors: ASSESSORS.length, ...assessed.lists } : {}),
                   ...checksOf(s, assessed.checks_by || { a: assessed.checks || [] }),
                   ...(CALIBRATION ? { false_findings_at: CALIBRATION.false_findings.map((_f, i) => (assessed.findings || []).length + i) } : {}) }
    if (!refuted(done).length) return { ...done, verdicts: [], refuter_residue: [] }
    return refute(s, assessed)
      .then(v => v ? { ...done, ...v }
                   : failed(s, 'the refuter returned nothing, so no finding was refuted or upheld', assessed))
  })

const slices = results.map((r, i) => r || failed(SLICES[i], 'the slice was dropped before it finished: a stage threw' + (broken ? ', and no auditor still waiting was started' : '')))
const notDone = slices.filter(r => r.status !== 'ok').map(r => r.region)
log(notDone.length
  ? `${notDone.length} of ${slices.length} slice(s) did not complete (${notDone.join(', ')}); the audit is not complete until each is run again`
  : `all ${slices.length} slice(s) returned, in the ${CONFIGURATION} configuration; completeness is decided by scripts/audit_completeness.py`)

return { measured_commit: HEAD, date: DATE, configuration: CONFIGURATION, slices, counted: COUNTED,
         calibration: CALIBRATION ? 'pass 0' : null, instrument_digest: INSTRUMENT_DIGEST,
         ...(CALIBRATION ? { launch_sandbox: String(LAUNCH.sandbox) } : {}), agents: AGENTS,
         ...(AUDITORS ? { auditors: { launch_id: AUDITORS.launch_id, calls: CALLS } } : {}) }
