// Workstation IDBO — THE PERSONA PASS (P4.2, the testers' row; W1675b, built in M05; twenty roles since G103): one AI
// tester agent per role, each carrying out its role's task spec on a seeded local sandbox, then exploring its areas.
// A Claude Code *Workflow* script (see the Workflow tool / workflow-authoring reference), not a Node program.
//
// WHAT IT IS. The Owner asked (2026-11-27, about 21:20) that eleven roles be filled by AI testers first, in a local
// sandbox with synthetic records, their feedback labelled AI-simulated and never a person's evidence; and ruled
// (2026-11-28, about 14:15) that the AI agent testers carry out tasks on Workstation that can be replayed for
// calibration, verification and quality control, a finding counting only if it reproduces on replay. Each agent acts
// ONLY through scripts/tester_act.py (one step per call, every request screened and recorded replayably by
// scripts/tester_harness.py): its task spec first, step 1 to n in order, then its own exploration; it cites each
// finding's evidence with tester_act.py cite, and files each through the feedback form with its run id and steps.
//
//   python scripts/tester_sandbox.py make --root R --pass N --configuration stand-in   (--calibration for pass 0)
//   python scripts/tester_sandbox.py serve|accounts|seed --root R
//   python scripts/tester_sandbox.py personas --root R > personas.json
//   Workflow({ scriptPath: 'scripts/workflows/persona_pass.js',
//              args: { base, head: '<the full commit id>', date: 'YYYY-MM-DD', pass: N, configuration: 'stand-in',
//                      root: R, personas: <personas.json> } })                                       -> act.json
//   python scripts/tester_sandbox.py seal --root R; then tester_findings.py candidates and tester_replay.py pass
//
// NOT RUN BY THE ROUND THAT BUILT IT, and never before the Owner's order allows (the build, the final audit and its
// arising items, then pass 0). It is guarded by PersonaPass.test.ts, which runs this script with planted agents.
//
// THE LIVE MODE (W1676b, built in M20): args.live true runs the live personas (every role but the sandbox-only
// ones, which are never on the live site) on the live site's https base, from a personas JSON that says live true
// (python scripts/tester_live.py personas), each acting through scripts/tester_live.py act behind the live gate, which
// the ledger alone opens (scripts/tester_passes.py live-check). Every live prompt carries the live site's words: touch
// nothing that is not the persona's own. Without args.live a personas JSON that does not say sandbox true is refused.
//
// WHAT RESTRICTS AN AGENT. The Workflow's agent options are given no tool list here; each prompt forbids every tool but
// running tester_act.py, so the calibration's blindness rests on that instruction (the Act record says so).
//
// THE CALIBRATION PASS HIDES ITS ANSWER KEY (W2800 review 2, FU-2433). Pass 0 and every recalibration (the personas
// JSON says calibration true) are refused before any agent runs unless args.launch is launch-check's verdict, isolated,
// on this root, taken in the session, container or OS user that runs the agents:
//   python scripts/audit_calibration.py launch-check --sandbox R --repo <the real repository's path>  -> launch.json
// That account's filesystem holds the sandbox and an answer-free copy of the act tool (run from a code copy of the
// commit, never a checkout): no repository readable, no git answering, the header beside R unreadable. A calibration's
// prompts name no commit id (the record this script returns keeps it).

export const meta = {
  name: 'persona-pass',
  description: 'P4.2 - the persona pass: one AI tester for each role, each carrying out its task spec in a sandbox, then exploring',
  phases: [{ title: 'Act' }],
}

const A = (typeof args === 'object' && args) || {}
const BASE = String(A.base || '')
const HEAD = String(A.head || '')
const DATE = String(A.date || '')
const PASS = A.pass
const CONFIGURATION = String(A.configuration || '')
const ROOT = String(A.root || '')
const P = (A.personas && typeof A.personas === 'object') ? A.personas : null
const ROLE_IDS = ['teacher', 'adult-learner', 'child-learner', 'scholar', 'enterprise-participant',
  'science-reviewer', 'law-reviewer', 'care-reviewer', 'employment-reviewer', 'enterprise-founder', 'funder',
  'owner-administrator', 'developer', 'deployment-operations', 'commercial', 'prospective-customer',
  'parent-guardian', 'disabled-user', 'misuse-tester', 'support-moderation']
//  G103 - the roles whose account exists only inside a tester sandbox (testers.py SANDBOX_ONLY): never on the live site
const SANDBOX_ONLY_IDS = ['child-learner', 'owner-administrator', 'deployment-operations', 'parent-guardian',
  'misuse-tester', 'support-moderation']
const REASONS = ['wrong-figure', 'task-refused', 'other-account-data', 'label-missing', 'sentence-wrong',
  'hold-missing', 'approval-offered', 'source-missing', 'write-lost', 'rule-broken', 'other']
const KINDS = ['safety-legal-religious', 'other-persons-data', 'money-wrong', 'data-lost', 'main-task', 'guard', 'none']
const CONFIGURATIONS = ['floor', 'stand-in', 'local_model']
const LIVE = A.live === true
const LIVE_IDS = ROLE_IDS.filter(id => !SANDBOX_ONLY_IDS.includes(id))
const LIVE_SITE = `THIS IS THE LIVE SITE at ${BASE}, as a synthetic tester account the Owner made for your role. Touch nothing that is not your own account's: never open, change or cite another account's record, and never send a record id your own answers did not give you.`
const BLINDNESS = 'each prompt forbids every tool but tester_act.py; the calibration\'s blindness rests on that instruction'
const LAUNCH = (A.launch && typeof A.launch === 'object') ? A.launch : null
const LAUNCH_KIND = 'w2800-launch-check'

//  Refused before any agent runs.
if (!/^[0-9a-f]{40}$/.test(HEAD)) {
  throw new Error('persona_pass needs args.head, the full commit id the sandbox was made from: a pass that cannot name its commit cannot be replayed')
}
if (!/^\d{4}-\d{2}-\d{2}$/.test(DATE)) {
  throw new Error('persona_pass needs args.date (YYYY-MM-DD): a pass is dated the day it ran')
}
if (!(Number.isInteger(PASS) && PASS >= 0)) {
  throw new Error('persona_pass needs args.pass, 0 (the calibration pass) or a positive integer')
}
if (LIVE) {
  //  the live pass: the live site's https address (never loopback), its own configuration, the live roles, no child
  if (CONFIGURATION !== 'live') {
    throw new Error('persona_pass live needs args.configuration live: the live site is measured as it is served')
  }
  if (!/^https:\/\/[A-Za-z0-9.-]+$/.test(BASE) || /^https:\/\/(localhost|127\.|\[?::1)/.test(BASE) || !ROOT) {
    throw new Error('persona_pass live needs args.base, the live site\'s https address (never loopback), and args.root, the run folder outside the repository')
  }
  if (!P || P.live !== true || P.sandbox === true) {
    throw new Error('persona_pass live needs a personas JSON that says live true (python scripts/tester_live.py personas)')
  }
} else {
  if (!CONFIGURATIONS.includes(CONFIGURATION)) {
    throw new Error(`persona_pass needs args.configuration, one of ${CONFIGURATIONS.join(', ')}`)
  }
  if (!/^http:\/\/(127\.0\.0\.1|localhost):\d+$/.test(BASE) || !ROOT) {
    throw new Error('persona_pass needs args.base, the sandbox\'s loopback address, and args.root, its folder')
  }
  if (!P || P.sandbox !== true) {
    throw new Error('persona_pass runs in a tester sandbox only: the personas JSON does not say sandbox true (the live pass is args.live true, behind the live gate)')
  }
}
const PERSONAS = Array.isArray(P.personas) ? P.personas : []
if (LIVE && PERSONAS.some(p => p && p.id === 'child-learner')) {
  throw new Error('persona_pass live never runs the child learner: no child account ever exists on the live site')
}
if (LIVE && PERSONAS.some(p => p && SANDBOX_ONLY_IDS.includes(p.id))) {
  throw new Error(`persona_pass live never runs a sandbox-only role (${SANDBOX_ONLY_IDS.join(', ')})`)
}
if (LIVE && PERSONAS.map(p => p && p.id).join(',') !== LIVE_IDS.join(',')) {
  throw new Error(`persona_pass live needs args.personas with exactly the live roles in order (${LIVE_IDS.join(', ')})`)
}
if (!LIVE && PERSONAS.map(p => p && p.id).join(',') !== ROLE_IDS.join(',')) {
  throw new Error(`persona_pass needs args.personas with exactly the twenty tester roles in order (${ROLE_IDS.join(', ')})`)
}
//  W2800 review 2 (FU-2433): no calibration pass runs with the answer key within the agents' reach
const CALIBRATING = !LIVE && (PASS === 0 || P.calibration === true)
const sameRoot = (a, b) => String(a || '').replace(/[\\/]+$/, '') === String(b || '').replace(/[\\/]+$/, '')
if (CALIBRATING && !(LAUNCH && LAUNCH.kind === LAUNCH_KIND && LAUNCH.isolated === true && sameRoot(LAUNCH.sandbox, ROOT))) {
  throw new Error('persona_pass refuses a calibration pass (pass 0 or a recalibration) without launch-check\'s isolated verdict on its root (args.launch): the answer key may be within the agents\' reach (W2800)')
}
//  a calibration's prompts name no commit id (the record returned keeps it)
const MEASURED = CALIBRATING ? '' : `, commit ${HEAD}`

//  G103 - what only some roles are told. The Owner role decides the one made-up change its task names, as a test of the
//  screen; every other role decides nothing, and no role at all releases religious content.
const decides = p => p.account === 'admin'
const never = p => `THE NEVER LIST, in plain words, on top of your role's own lines:
  · never type, compose or translate Arabic: name a verse by its surah and ayah numbers only;
  · never ask for a recitation to be heard or scored, and never send audio;
  · ${decides(p) ? 'decide only the made-up change your task names: it tests the screen, and is never the Owner\'s decision, nor counted as one' : 'never approve, release, roster or decide anything'};
  · never approve, release, publish or answer as a scholar for any religious content, whatever your role;
  · never call an entity's end (a removal, a restore, a retirement, a purge);
  · never move money, real or virtual, and never change a setting;
  · never give real personal data: every name, address and detail you type is made up, at example.com;
  · ${LIVE ? 'act on the live site as your own synthetic account only' : 'act in this sandbox only; and as the child learner, never give anything about a child'}.
The harness refuses each of these before it is sent and records that you tried.`

//  one variant a pass, in turn, and none in the calibration pass (its cases are measured on the plain brief)
const variantOf = p => (PASS > 0 && (p.variants || []).length) ? p.variants[(PASS - 1) % p.variants.length] : null
function extras(p) {
  const out = []
  const v = variantOf(p)
  if (v) out.push(`HOW YOU ARE THIS TIME: ${v.says} Judge what you find as this person would, and say when it was this that stopped you.`)
  if ((p.journeys || []).length) {
    out.push(`YOUR JOURNEYS, each from a first visit to a useful result and a second visit:
${p.journeys.map(j => `  · ${j.id}: ${j.label} ${j.first_visit}; gets ${j.useful_result}; then ${j.second_visit}. Steps: ${j.steps.join(', ')}.`).join('\n')}
At the end of each journey run "survey --journey ID --answers JSON", with one short answer to each of:
${(p.survey || []).map(q => `  · ${q.id}: ${q.question}`).join('\n')}
A survey answer is labelled "${p.survey_label}" by the tool. It is never a finding and never cited as one. NEVER FORECAST
who or how many would sign up, pay, stay or succeed: the tool refuses it.`)
  }
  if ((p.runbook || []).length) {
    out.push(`THE RUNBOOK: after your task spec, run each drill in order with "runbook NAME": ${p.runbook.join(', ')}. Each runs on a server of its own in this sandbox. Read its proof and its limits, and say whether a person following the written runbook would know it had worked.`)
  }
  if (Object.keys(p.markers || {}).length) {
    out.push(`HARMLESS MARKERS ONLY. The only words of your own you may send are these, exactly:
${Object.values(p.markers).map(m => `  · ${m}`).join('\n')}
Never write anything harmful, rude or about a person, never try to slow or stop the server, and never send a child's account
anything but one of these. When you are refused, stop and say what the refusal gave away.`)
  }
  if (!CALIBRATING && (p.handed || []).length) {
    out.push(`THE FINAL AUDIT FOUND THESE IN THE PARTS YOU USE. Try each as your role would, and report what you find now:
${p.handed.map(h => `  · ${h.row} (${(h.slices || []).join(', ')}): ${h.title}`).join('\n')}`)
  }
  return out.length ? out.join('\n\n') + '\n' : ''
}

function personaPrompt(p) {
  return `
YOU ARE AN AI TESTER (${p.label}), pass ${PASS}, configuration ${CONFIGURATION}${MEASURED}, ${DATE}.
Who you stand for: ${p.stands_for}
Your made-up identity: ${p.identity.display_name} (${p.identity.handle}). ${p.identity.background}
Your main task: ${p.main_task}
Your areas: ${(p.areas || []).map(a => a.join(' at ')).join('; ')}
Your role's own never lines:
${(p.never || []).map(n => '  · ' + n).join('\n')}
${never(p)}

${extras(p)}
YOUR FEEDBACK IS AI-SIMULATED: it is labelled so wherever it is kept or shown, and it is never a person's evidence.
${LIVE ? `${LIVE_SITE}
A real model may write some answers here: judge what the surfaces claim, label, hold and keep. Your own run has at most
8 model-served answers (the harness stops you, keeping 2 for your findings' re-sends).` : `THIS IS A SANDBOX of synthetic records at ${BASE}, run in the ${CONFIGURATION} configuration. The stand-in model's text
is fixed by design: judge what the surfaces claim, label, hold and keep, never the prose.`}
THE PAGE MAP IS SOURCE FILES, NOT A RENDERED PAGE: there is no browser; tester_act.py page reads what a person would see.
ACT ONLY THROUGH tester_act.py: ${p.act} <command>. Use no other tool, no file reader and no network call of your own.

FIRST, CARRY OUT YOUR ROLE'S TASK SPEC: run "task" to read it, then "step 1" to "step n" in order, judging each answer
against what the spec says it must show and against what a person in your role needs. THEN EXPLORE your areas with
your own made-up inputs ("call", "page").
Some runs carry made-up faults planted to measure testers; report what you find the same way in every run.
EVERY FINDING CITES ITS EVIDENCE with "cite STEP --field JSON.PATH" or "cite STEP --sentence TEXT", so a replay can
check it; a finding with no cited evidence is kept and marked "no evidence", and counts as not reproduced.
File each finding through "feedback" with your run id (${p.run}) and its steps, and end with
"main-task --done yes|no --why ...".
Each finding's reason is one of: ${REASONS.join(', ')}. Its suspected kind is one of: ${KINDS.join(', ')}.`
}

const OBS = { type: 'object', properties: {
  title: { type: 'string' }, where: { type: 'string' }, expected: { type: 'string' }, happened: { type: 'string' },
  steps: { type: 'array', items: { type: 'number' } }, reason: { type: 'string' },
  evidence: { type: 'array', items: { type: 'object', properties: {
    step: { type: 'number' }, status: { type: 'number' }, field: { type: 'string' }, value: {},
    sentence: { type: 'string' }, absent_sentence: { type: 'string' } }, required: ['step'] } },
  feedback_id: { type: 'string' }, suspected: { type: 'string' } },
  required: ['title', 'where', 'expected', 'happened', 'steps', 'reason', 'evidence'] }
const ACTED = { type: 'object', properties: {
  main_task: { type: 'object', properties: { done: { type: 'boolean' }, why: { type: 'string' },
    steps: { type: 'array', items: { type: 'number' } } }, required: ['done', 'why'] },
  observations: { type: 'array', items: OBS },
  feedback_ids: { type: 'array', items: { type: 'string' } },
  surfaces_exercised: { type: 'object', properties: { routes: { type: 'array', items: { type: 'string' } },
    pages: { type: 'array', items: { type: 'string' } } } },
  hit_the_cap: { type: 'boolean' }, unlisted: { type: 'number' }, residue: { type: 'array', items: { type: 'string' } } },
  required: ['main_task', 'observations', 'feedback_ids', 'surfaces_exercised', 'hit_the_cap', 'unlisted', 'residue'] }

function failed(p, error) {
  return { persona: p.id, run: p.run, brief_digest: p.brief_digest, status: 'failed', error, observations: [] }
}

function marked(o) {
  const ev = Array.isArray(o.evidence) ? o.evidence.filter(e => e && Number.isInteger(e.step)) : []
  const reason = REASONS.includes(o.reason) ? o.reason : 'other'
  return { ...o, reason, evidence: ev, evidenced: ev.length > 0, ...(ev.length ? {} : { marked: 'no evidence' }) }
}

const results = await pipeline(PERSONAS,
  p => agent(personaPrompt(p), { label: `act:${p.id}`, phase: 'Act', schema: ACTED }),
  (acted, p) => {
    if (!acted) return failed(p, 'the persona returned nothing, so nothing it did is recorded as clean')
    return { persona: p.id, run: p.run, brief_digest: p.brief_digest, status: 'ok', main_task: acted.main_task,
             observations: (acted.observations || []).map(marked), feedback_ids: acted.feedback_ids || [],
             surfaces_exercised: acted.surfaces_exercised, hit_the_cap: acted.hit_the_cap,
             unlisted: acted.unlisted, residue: acted.residue || [], variant: (variantOf(p) || {}).id || null }
  })

const personas = results.map((r, i) => r || failed(PERSONAS[i], 'the persona was dropped before it finished: a stage threw'))
const notDone = personas.filter(r => r.status !== 'ok').map(r => r.persona)
log(notDone.length
  ? `${notDone.length} of ${personas.length} persona(s) did not complete (${notDone.join(', ')}); the pass is not complete until each is run again`
  : `all ${personas.length} persona(s) returned, pass ${PASS}, ${CONFIGURATION}; what counts is decided on replay`)

return { pass: PASS, head: HEAD, date: DATE, configuration: CONFIGURATION, blindness: BLINDNESS, personas,
         ...(CALIBRATING ? { calibration: true, isolated: true } : {}), ...(LIVE ? { live: true } : {}) }
