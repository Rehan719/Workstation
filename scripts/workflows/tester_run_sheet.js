// Workstation IDBO — THE CHAINED RUN SHEET (G103; P4.2, FU-1997; the Owner's order of 2026-12-23): the final audit and
// its fix round, then the tester passes, each with its fix round, until two in a row find nothing serious, then the live
// pass on the Owner's own go.
// A Claude Code *Workflow* script (see the Workflow tool / workflow-authoring reference), not a Node program.
//
// IT RUNS ONE WORKFLOW OF ONE STAGE, and only of the stage that is next. The stage is read from the register and the
// testers' ledger, never chosen here:
//   python scripts/tester_run_sheet.py next --json > next.json
//   Workflow({ scriptPath: 'scripts/workflows/tester_run_sheet.js',
//              args: { next: <next.json>, stage: 'tester-pass', workflow: 'scripts/workflows/persona_pass.js',
//                      with: { ...that workflow's own args } } })
// A stage that is not next, a workflow that is not that stage's, and every stage that is a person's or the Owner's are
// refused before any agent runs. The chain stops after each stage, because what follows is a fix round, which is people's
// work, or the Owner's own act: nothing here closes a row, records a pass or gives a go.
//
// The workflows it runs keep their own refusals (a calibration's isolation, the live gate); this adds the order.
// NOT RUN BY THE ROUND THAT BUILT IT. Guarded by integration_tests/test_g103_personas.py, which runs it with a planted
// workflow().

export const meta = {
  name: 'tester-run-sheet',
  description: 'P4.2 - the final audit, the tester passes and the live pass, one stage at a time, in the Owner\'s order',
  phases: [{ title: 'Stage' }],
}

const A = (typeof args === 'object' && args) || {}
const NEXT = (A.next && typeof A.next === 'object') ? A.next : {}
const STAGE = String(A.stage || '')
const WORKFLOW = String(A.workflow || '')
const WITH = (A.with && typeof A.with === 'object') ? A.with : null
const AUDIT = 'scripts/workflows/fidelity_audit_final.js'
const ACT = 'scripts/workflows/persona_pass.js'
const VERIFY = 'scripts/workflows/persona_verify.js'
const RUNS = { 'final-audit': [AUDIT], calibration: [ACT, VERIFY], 'tester-pass': [ACT, VERIFY], 'live-pass': [ACT, VERIFY] }
const PEOPLES = ['audit-fixes', 'pass-fixes', 'redeploy', 'owner-go', 'live-fixes']

if (NEXT.kind !== 'tester-run-sheet' || !NEXT.stage) {
  throw new Error('tester_run_sheet needs args.next, the answer of: python scripts/tester_run_sheet.py next --json')
}
if (PEOPLES.includes(NEXT.stage) || NEXT.by !== 'agents') {
  throw new Error(`tester_run_sheet runs nothing now: the next stage is ${NEXT.stage}, which is done by ${NEXT.by} (${NEXT.why})`)
}
if (Array.isArray(NEXT.held_by) && NEXT.held_by.length) {
  throw new Error(`tester_run_sheet runs nothing now: items of Phases 6 to 12 are open (${NEXT.held_by.join('; ')})`)
}
if (STAGE !== NEXT.stage) {
  throw new Error(`tester_run_sheet refuses ${STAGE || 'no stage'}: the next stage is ${NEXT.stage} (${NEXT.why})`)
}
if (!(RUNS[STAGE] || []).includes(WORKFLOW)) {
  throw new Error(`tester_run_sheet refuses ${WORKFLOW || 'no workflow'}: ${STAGE} runs ${(RUNS[STAGE] || []).join(', then ')}`)
}
if (!WITH) {
  throw new Error('tester_run_sheet needs args.with, the workflow\'s own args')
}
//  a tester workflow is told the pass and the site it runs on: neither may differ from the stage's
if (STAGE !== 'final-audit' && STAGE !== 'live-pass' && WITH.pass !== NEXT.pass) {
  throw new Error(`tester_run_sheet refuses pass ${WITH.pass}: the next is pass ${NEXT.pass}`)
}
if ((WITH.live === true) !== (STAGE === 'live-pass') && WORKFLOW === ACT) {
  throw new Error('tester_run_sheet refuses this: the live site is reached in the live-pass stage alone')
}

phase('Stage')
log(`${STAGE}: ${NEXT.what}`)
const record = await workflow({ scriptPath: WORKFLOW }, WITH)
return { stage: STAGE, workflow: WORKFLOW, why: NEXT.why, record, then: RUNS[STAGE].indexOf(WORKFLOW) < RUNS[STAGE].length - 1
  ? `the replay, then ${RUNS[STAGE][RUNS[STAGE].indexOf(WORKFLOW) + 1]}` : 'ask tester_run_sheet.py what is next' }
