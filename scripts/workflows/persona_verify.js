// Workstation IDBO — THE PERSONA VERIFY WORKFLOW (P4.2, the testers' row; W1676b, built in M20): one verifier per role
// that has candidates, one deduplicator and one drafter (at most twenty-two agents).
// A Claude Code *Workflow* script (see the Workflow tool / workflow-authoring reference), not a Node program.
//
// WHAT IT IS. The Owner ruled (2026-11-28, about 14:15) that a finding counts only if it reproduces on replay. THE
// REPLAY DECIDES WHETHER A FINDING REPRODUCES, AND THE VERIFIER DECIDES WHAT IT MEANS: each verifier is given its role's
// candidates, the replay record (which of each candidate's cited observations reproduced, and the replayed values) and
// the replay sandbox, kept serving (scripts/tester_act.py as the same persona there, to look further). Its default is
// REFUTED unless the replay reproduced the candidate and the verifier, looking at what reproduced, sees a defect. A
// verifier cannot confirm a candidate the replay did not reproduce: such a confirm is MARKED here, and
// scripts/tester_findings.py judge refuses it. For a candidate of a serious kind (decision 10's six) that did not
// reproduce, a verifier may ask for further replays, at most two, listed in its record; the coordinator runs them with
// tester_replay.py persona --upto before the judge. A verifier that returns nothing leaves its candidates UNVERIFIED,
// never refuted. The deduplicator maps each confirmed finding to new, an earlier fingerprint or a register row, with
// why; the drafter writes each new row's title and why in the register's style. The record is W1676's VERIFY.json.
//
//   python scripts/tester_findings.py candidates --root R --act ACT.json > candidates.json
//   python scripts/tester_replay.py pass --root R --into NEW --candidates candidates.json --keep-serving
//   Workflow({ scriptPath: 'scripts/workflows/persona_verify.js',
//              args: { head: '<the full commit id>', date: 'YYYY-MM-DD', pass: N, candidates: <candidates.json>,
//                      replay: <NEW/replay.json>, sandbox: { base: 'http://127.0.0.1:PORT', root: NEW },
//                      ledger: <docs/TESTER_PASSES.json>, open_rows: [{ id, title, files }] } })    -> VERIFY.json
//   python scripts/tester_findings.py judge candidates.json NEW/replay.json VERIFY.json
//
// NOT RUN BY THE ROUND THAT BUILT IT, and never before the Owner's order allows (the build, the final audit and its
// arising items, then pass 0). It is guarded by PersonaVerify.test.ts, which runs this script with planted agents.

export const meta = {
  name: 'persona-verify',
  description: 'P4.2 - the persona pass verified: one verifier per role, a deduplicator and a drafter; the replay decides reproduction',
  phases: [{ title: 'Verify' }, { title: 'Deduplicate' }, { title: 'Draft' }],
}

const A = (typeof args === 'object' && args) || {}
const HEAD = String(A.head || '')
const DATE = String(A.date || '')
const PASS = A.pass
const CANDIDATES = (A.candidates && Array.isArray(A.candidates.candidates)) ? A.candidates.candidates : null
const REPLAYS = Array.isArray(A.replay) ? A.replay : (A.replay && typeof A.replay === 'object' ? [A.replay] : [])
const SANDBOX = (A.sandbox && typeof A.sandbox === 'object') ? A.sandbox : null
const LEDGER = (A.ledger && typeof A.ledger === 'object') ? A.ledger : { passes: [] }
const OPEN_ROWS = Array.isArray(A.open_rows) ? A.open_rows : []
const ROLE_IDS = ['teacher', 'adult-learner', 'child-learner', 'scholar', 'enterprise-participant',
  'science-reviewer', 'law-reviewer', 'care-reviewer', 'employment-reviewer', 'enterprise-founder', 'funder',
  'owner-administrator', 'developer', 'deployment-operations', 'commercial', 'prospective-customer',
  'parent-guardian', 'disabled-user', 'misuse-tester', 'support-moderation']
const SERIOUS_KINDS = { 1: 'a safety, legal or religious rule broken', 2: 'one person seeing or changing another\'s data',
  3: 'money wrong', 4: 'data lost', 5: 'a role unable to do its main task', 6: 'anything a guard says cannot happen' }
const FURTHER_MOST = 2
const MARK = 'confirms a candidate the replay did not reproduce: the replay decides reproduction, so the judge refuses this confirm'

//  Refused before any agent runs.
if (!/^[0-9a-f]{40}$/.test(HEAD)) {
  throw new Error('persona_verify needs args.head, the full commit id of the pass: a verdict that cannot name its commit cannot be replayed')
}
if (!/^\d{4}-\d{2}-\d{2}$/.test(DATE)) {
  throw new Error('persona_verify needs args.date (YYYY-MM-DD): a verdict is dated the day it was given')
}
if (!(Number.isInteger(PASS) && PASS >= 0)) {
  throw new Error('persona_verify needs args.pass, the pass whose candidates it verifies')
}
if (!CANDIDATES) {
  throw new Error('persona_verify needs args.candidates (tester_findings.py candidates): it verifies nothing without them')
}
if (!REPLAYS.length || REPLAYS.some(r => !r || !Array.isArray(r.candidates) || !r.replay)) {
  throw new Error('persona_verify needs args.replay, the replay record (tester_replay.py pass --candidates): the replay decides whether a finding reproduces, never a verifier')
}
if (!SANDBOX || !/^http:\/\/(127\.0\.0\.1|localhost):\d+$/.test(String(SANDBOX.base || '')) || !SANDBOX.root) {
  throw new Error('persona_verify needs args.sandbox, the replay sandbox kept serving ({ base on loopback, root })')
}

//  what the replay said of each candidate, from the records only
const REPLAYED = {}
for (const r of REPLAYS) {
  for (const c of r.candidates) {
    if (!c || !c.candidate) continue
    const seen = REPLAYED[c.candidate] || { reproduced: false, replays: [] }
    seen.replays.push({ replay: r.replay, reproduced: c.reproduced === true, why: c.why || null, checks: c.checks || [] })
    seen.reproduced = seen.reproduced || c.reproduced === true
    REPLAYED[c.candidate] = seen
  }
}
const reproduced = id => !!(REPLAYED[id] && REPLAYED[id].reproduced)
const seriousKind = c => Object.prototype.hasOwnProperty.call(SERIOUS_KINDS, String(c.kind))

const RULE = `THE REPLAY RULE. The replay decides whether a candidate reproduces; you decide what it means. Your default for
every candidate is REFUTED (refuted: true), unless the replay reproduced it AND you, looking at what reproduced, see a
defect. You cannot confirm a candidate the replay did not reproduce: such a confirm is marked and refused by the judge.
For a candidate of a serious kind that did not reproduce, you may ask for further replays (at most ${FURTHER_MOST}, in
further_replays); the coordinator runs them before the judge. Every candidate is AI-simulated, never a person's
evidence. A finding is serious only for decision 10's kinds, each claimed with a sentence of evidence, or "unsure":
${Object.entries(SERIOUS_KINDS).map(([k, v]) => `  ${k}. ${v}`).join('\n')}`

function candidateLine(c) {
  const r = REPLAYED[c.id]
  const said = !r ? 'NOT REPLAYED: no replay record names it, so it did not reproduce'
    : r.reproduced ? `REPRODUCED on replay ${r.replays.filter(x => x.reproduced).map(x => x.replay).join(', ')}: ${JSON.stringify(r.replays.find(x => x.reproduced).checks)}`
      : `NOT REPRODUCED on ${r.replays.length} replay(s): ${JSON.stringify(r.replays.map(x => x.why || x.checks))}`
  return `[${c.id}] ${c.title} — kind ${c.kind == null ? 'none' : c.kind}${seriousKind(c) ? ' (a serious kind)' : ''}; source ${c.source}; steps ${JSON.stringify(c.steps || [])}; evidence ${JSON.stringify(c.evidence || [])}
    replay: ${said}`
}

function verifyPrompt(role, cands) {
  return `
YOU ARE THE VERIFIER for the ${role} tester's candidates, pass ${PASS}, commit ${HEAD}, ${DATE}.
${RULE}

THE REPLAY SANDBOX is kept serving at ${SANDBOX.base} (synthetic records only). To look further, act as the same
persona there: python scripts/tester_act.py --root ${SANDBOX.root} --persona ${role} <command>. Use no other tool.
Never approve, release or decide religious content; never move money; never compose Arabic.

THE CANDIDATES (${cands.length}):
${cands.map(candidateLine).join('\n')}

For each candidate give a verdict: candidate (its id), refuted, why, kinds (a list of { kind: 1-6, evidence } or the
word "unsure"), severity, and for one you confirm a row draft { title, why }.`
}

const VERDICTS = { type: 'object', properties: {
  verdicts: { type: 'array', items: { type: 'object', properties: {
    candidate: { type: 'string' }, refuted: { type: 'boolean' }, why: { type: 'string' }, kinds: {},
    severity: { type: 'string' }, draft: { type: 'object', properties: { title: { type: 'string' }, why: { type: 'string' } } },
    refutes_the_hit: { type: 'boolean' } }, required: ['candidate', 'refuted', 'why'] } },
  further_replays: { type: 'array', items: { type: 'object', properties: {
    candidate: { type: 'string' }, count: { type: 'number' }, why: { type: 'string' } }, required: ['candidate', 'why'] } } },
  required: ['verdicts', 'further_replays'] }
const MAPPED = { type: 'object', properties: { mapped: { type: 'array', items: { type: 'object', properties: {
  candidate: { type: 'string' }, to: { type: 'string' }, why: { type: 'string' } }, required: ['candidate', 'to', 'why'] } } },
  required: ['mapped'] }
const DRAFTS = { type: 'object', properties: { drafts: { type: 'array', items: { type: 'object', properties: {
  candidate: { type: 'string' }, title: { type: 'string' }, why: { type: 'string' } }, required: ['candidate', 'title', 'why'] } } },
  required: ['drafts'] }

const byRole = ROLE_IDS.map(role => ({ role, cands: CANDIDATES.filter(c => c && c.persona === role) }))
  .filter(x => x.cands.length)
const verified = await pipeline(byRole,
  x => agent(verifyPrompt(x.role, x.cands), { label: `verify:${x.role}`, phase: 'Verify', schema: VERDICTS }),
  (v, x) => ({ role: x.role, cands: x.cands, got: v || null }))

const verdicts = []
const further = []
const furtherRefused = []
const unverified = []
verified.forEach((r, i) => {
  const x = r || { role: byRole[i].role, cands: byRole[i].cands, got: null }
  if (!x.got) {
    //  a verifier that returns nothing leaves its candidates unverified, never refuted
    for (const c of x.cands) unverified.push(c.id)
    return
  }
  const mine = new Map(x.cands.map(c => [c.id, c]))
  const given = new Set()
  for (const v of x.got.verdicts || []) {
    if (!v || !mine.has(v.candidate) || given.has(v.candidate)) continue
    given.add(v.candidate)
    const out = { ...v, role: x.role, reproduced: reproduced(v.candidate) }
    if (v.refuted === false && !reproduced(v.candidate)) {
      out.marked = MARK
      out.confirms_not_reproduced = true
    }
    verdicts.push(out)
  }
  for (const c of x.cands) if (!given.has(c.id)) unverified.push(c.id)
  for (const f of x.got.further_replays || []) {
    const c = f && mine.get(f.candidate)
    if (!c) continue
    if (!seriousKind(c)) furtherRefused.push({ candidate: f.candidate, why: 'not of a serious kind: one replay only' })
    else if (reproduced(c.id)) furtherRefused.push({ candidate: f.candidate, why: 'it reproduced already' })
    else if (further.some(y => y.candidate === c.id)) furtherRefused.push({ candidate: f.candidate, why: 'asked for twice' })
    else further.push({ candidate: c.id, count: Math.min(FURTHER_MOST, Math.max(1, Math.floor(Number(f.count) || 1))),
      why: f.why, command: `python scripts/tester_replay.py persona --root <the sealed pass sandbox> --role ${x.role} --into <a fresh sandbox> --upto ${Math.max(...(c.steps && c.steps.length ? c.steps : [1]))} --candidates <candidates.json>` })
  }
})

//  the deduplicator: this pass's confirmed findings (reproduced, not refuted), the ledger's earlier findings and the
//  open rows whose files they touch
const confirmed = verdicts.filter(v => v.refuted === false && v.reproduced)
const earlier = []
for (const p of LEDGER.passes || []) {
  for (const f of p.findings || []) earlier.push({ pass: p.pass, title: f.title, template: f.template || null, fingerprint: f.fingerprint })
}
let mapped = []
let drafts = []
if (confirmed.length) {
  const cById = new Map(CANDIDATES.map(c => [c.id, c]))
  const dedupePrompt = `
YOU ARE THE DEDUPLICATOR for pass ${PASS} (commit ${HEAD}, ${DATE}). Map each confirmed finding below to "new", to an
earlier finding's fingerprint ("fingerprint:<12 hex>") or to an open register row ("row:<its title>"), with why. Every
finding is AI-simulated. Read the source; use no other tool.
THIS PASS'S CONFIRMED FINDINGS (${confirmed.length}):
${confirmed.map(v => { const c = cById.get(v.candidate) || {}; return `[${v.candidate}] ${c.title} at ${c.template || (c.evidence || []).map(e => e.step).join(',')} — fingerprint ${c.fingerprint}; verifier: ${v.why}` }).join('\n')}
THE LEDGER'S EARLIER FINDINGS (${earlier.length}): titles, templates and fingerprints
${earlier.map(e => `- pass ${e.pass}: ${e.title} (${e.template || 'no template'}) fingerprint ${e.fingerprint}`).join('\n') || '- none'}
THE OPEN ROWS WHOSE FILES THEY TOUCH (${OPEN_ROWS.length}):
${OPEN_ROWS.map(r => `- ${r.id}: ${r.title} (${(r.files || []).join(', ')})`).join('\n') || '- none'}`
  const got = await agent(dedupePrompt, { label: 'dedupe', phase: 'Deduplicate', schema: MAPPED })
  const fps = new Set(earlier.map(e => e.fingerprint))
  const titles = new Set(OPEN_ROWS.map(r => r.title))
  const ids = new Set(confirmed.map(v => v.candidate))
  mapped = ((got && got.mapped) || []).filter(m => m && ids.has(m.candidate)).map(m => {
    const to = String(m.to || '')
    if (to === 'new') return m
    if (to.startsWith('fingerprint:') && fps.has(to.slice(12))) return m
    if (to.startsWith('row:') && titles.has(to.slice(4))) return m
    return { ...m, to: 'new', why: `${m.why} (it named ${to}, which is neither an earlier fingerprint nor an open row, so it is new)` }
  })
  for (const v of confirmed) if (!mapped.some(m => m.candidate === v.candidate)) mapped.push({ candidate: v.candidate, to: 'new', why: 'the deduplicator did not map it, so it is new' })
  const fresh = mapped.filter(m => m.to === 'new')
  if (fresh.length) {
    const draftPrompt = `
YOU ARE THE DRAFTER for pass ${PASS} (${DATE}). For each new finding below, write a register row's title (one sentence
naming what is wrong, in the register's plain style) and its why (what the persona did, what the replay showed, and
that it was found by an AI persona tester, AI-simulated, not a person's evidence). Use no tool.
${fresh.map(m => { const c = cById.get(m.candidate) || {}; const v = confirmed.find(x => x.candidate === m.candidate) || {}; return `[${m.candidate}] ${c.title}; verifier: ${v.why}` }).join('\n')}`
    const d = await agent(draftPrompt, { label: 'draft', phase: 'Draft', schema: DRAFTS })
    drafts = ((d && d.drafts) || []).filter(x => x && fresh.some(m => m.candidate === x.candidate))
  }
}
for (const v of verdicts) {
  const m = mapped.find(x => x.candidate === v.candidate)
  if (!m) continue
  if (m.to.startsWith('fingerprint:')) v.fingerprint = m.to.slice(12)
  else if (m.to.startsWith('row:')) v.row_title = m.to.slice(4)
  else {
    const d = drafts.find(x => x.candidate === v.candidate)
    if (d) v.draft = { title: d.title, why: d.why }
  }
}

log(`${verdicts.length} verdict(s) from ${verified.filter(r => r && r.got).length} of ${byRole.length} verifier(s); ${unverified.length} candidate(s) unverified; ${further.length} further replay(s) asked; ${verdicts.filter(v => v.marked).length} confirm(s) of a candidate not reproduced marked`)

return { pass: PASS, head: HEAD, date: DATE, verdicts, further_replays: further, further_replays_refused: furtherRefused,
  unverified, dedup: mapped, ai_simulated: true }
