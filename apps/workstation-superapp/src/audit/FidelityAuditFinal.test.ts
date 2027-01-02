// W977 (P5.22) — the final audit's workflow script, driven with planted agents.
//
// The final audit (scripts/workflows/fidelity_audit_final.js) runs one assessor and one refuter per census slice through
// the Workflow tool. Nothing in CI can run its agents, so this runs the script itself with planted ones, the way the
// Workflow runtime runs it (its body in an async context, with agent, pipeline and log), and reads what it does: what it
// refuses before any agent runs, what each assessor is told, and the record it returns, which is the one
// scripts/audit_completeness.py joins and judges. It renders no page; it lives with the rendered tests because this is
// the only JavaScript runner the repository's CI declares (vite.config.js says so where the tests are collected).
import { describe, expect, it } from 'vitest';

import source from '../../../../scripts/workflows/fidelity_audit_final.js?raw';

type Call = { prompt: string; label: string; phase: string; model?: string; schema?: any };
type Planted = (call: Call) => unknown;

const HEAD = 'a'.repeat(40);
const SLICES = {
  slices: [
    { id: 'w977-one', holds: 'a slice of two routes', routes: ['GET /api/v1/w977/one', 'POST /api/v1/w977/one'], pages: [] },
    { id: 'w977-two', holds: 'a slice of one page', routes: [], pages: ['/w977 (W977Page)'] },
    { id: 'w977-three', holds: 'a slice of one route', routes: ['GET /api/v1/w977/three'], pages: [] },
  ],
};
const ARGS = { head: HEAD, date: '2026-11-13', configuration: 'floor', slices: SLICES, base: 'http://127.0.0.1:8099' };

const FOUND = {
  findings: [{ section: 'A planted finding', verdict: 'PARTIAL', tier: 2, why_this_tier: 'planted', vision_claim: 'the claim',
               observed: 'what was seen', evidence: 'where' }],
  //  CHANGED ON PURPOSE (G210, W3561): an answer with no check of any surface is read as none
  checks: [{ surface: 'GET /api/v1/w977/elsewhere', decided_by: 'w977.py:1', same: true }],
  region_summary: 'planted', hit_the_cap: false, unlisted_findings: 0, residue: [],
  surfaces_exercised: { routes: ['GET /api/v1/w977/one'], files: [] },
};
const CLEAN = { ...FOUND, findings: [] };
const VERDICTS = {
  verdicts: [{ index: 0, refuted: false, reproduced: true, corrected_verdict: 'PARTIAL', corrected_tier: 2,
               defect_class: 'other', reason: 'planted' }],
  residue: [],
};

// the Workflow runtime, as its reference describes it: the script's body runs in an async context; pipeline runs each
// item through every stage, each stage given (previous result, original item, index), and a stage that throws drops
// that item to null and skips its remaining stages
async function run(args: unknown, planted: Planted, scriptText: string = source) {
  const calls: Call[] = [];
  const logs: string[] = [];
  const agent = async (prompt: string, opts: { label: string; phase: string; model?: string; schema?: unknown }) => {
    //  W2801: the model the script asked for, where it asked for one (args.models)
    //  FU-2603 (G64): and the schema it asked the agent to answer in
    const call: Call = { prompt, label: opts.label, phase: opts.phase, ...(opts.model ? { model: opts.model } : {}),
                         schema: opts.schema };
    calls.push(call);
    return planted(call);
  };
  const pipeline = (items: unknown[], ...stages: ((prev: unknown, item: unknown, i: number) => unknown)[]) =>
    Promise.all(items.map(async (item, i) => {
      try {
        let v: unknown = item;
        for (const stage of stages) v = await stage(v, item, i);
        return v;
      } catch {
        return null;
      }
    }));
  const body = scriptText.replace(/^export const meta = /m, 'const meta = ');
  const script = new Function('args', 'agent', 'pipeline', 'parallel', 'phase', 'log',
    `return (async () => {\n${body}\n})();`);
  const result = await script(args, agent, pipeline, undefined, () => undefined, (m: string) => logs.push(m));
  return { result, calls, logs };
}

const plantedRun: Planted = c => (c.label.startsWith('assess:') ? (c.label === 'assess:w977-three' ? CLEAN : FOUND) : VERDICTS);

describe('the final audit\'s workflow, driven with planted agents', () => {
  it('declares its two phases and its name', () => {
    expect(source).toContain("name: 'fidelity-audit-final'");
    expect(source).toContain("phases: [{ title: 'Assess' }, { title: 'Refute' }]");
  });

  it('refuses, before any agent runs, a run that cannot name its commit, date, configuration or slices', async () => {
    const bad: [Record<string, unknown>, string][] = [
      [{ ...ARGS, head: undefined }, 'needs args.head, the full commit id'],
      [{ ...ARGS, head: 'abc1234' }, 'needs args.head, the full commit id'],
      [{ ...ARGS, date: undefined }, 'needs args.date (YYYY-MM-DD)'],
      [{ ...ARGS, configuration: 'cloud' }, 'needs args.configuration, one of floor or local_model'],
      [{ ...ARGS, slices: undefined }, 'needs args.slices'],
      [{ ...ARGS, slices: { slices: [] } }, 'needs args.slices'],
      [{ ...ARGS, slices: { slices: [{ id: 'empty', routes: [], pages: [] }] } }, 'a slice with no surface'],
    ];
    for (const [args, said] of bad) {
      let calls = 0;
      await expect(run(args, () => { calls += 1; return FOUND; })).rejects.toThrow(said);
      expect(calls).toBe(0);
    }
  });

  it('gives each slice one assessor, told every surface it holds, the configuration, and that there is no cap', async () => {
    const { calls } = await run(ARGS, plantedRun);
    const assess = calls.filter(c => c.phase === 'Assess');
    expect(assess.map(c => c.label)).toEqual(['assess:w977-one', 'assess:w977-two', 'assess:w977-three']);
    const one = assess[0].prompt;
    for (const s of [...SLICES.slices[0].routes, `HEAD ${HEAD}`, '2026-11-13', 'CONFIGURATION: floor',
                     'AI_DISABLE_LOCAL=1', 'THERE IS NO CAP', 'http://127.0.0.1:8099']) expect(one).toContain(s);
    expect(assess[1].prompt).toContain('/w977 (W977Page)');
    expect(one).not.toMatch(/Up to \d+ findings|THE CAP IS/);
    const local = await run({ ...ARGS, configuration: 'local_model' }, plantedRun);
    expect(local.calls[0].prompt).toContain('CONFIGURATION: local_model');
    expect(local.calls[0].prompt).toContain('the local model serves model calls');
    expect(local.calls[0].prompt).not.toContain('AI_DISABLE_LOCAL=1');
  });

  it('refutes each slice that found something, and returns the record the completeness check reads', async () => {
    const { result, calls, logs } = await run(ARGS, plantedRun);
    const refute = calls.filter(c => c.phase === 'Refute');
    expect(refute.map(c => c.label)).toEqual(['refute:w977-one', 'refute:w977-two']);
    expect(refute[0].prompt).toContain('[0] A planted finding — PARTIAL · tier 2');
    //  W1790 (M20): the record says whether it counts, whether it is a calibration, and the instrument's digest
    //  CHANGED ON PURPOSE (W2801, V02, P13.1): the record also names its agents (slot labels, prompt digests)
    expect(Object.keys(result).sort()).toEqual(['agents', 'calibration', 'configuration', 'counted', 'date',
                                                'instrument_digest', 'measured_commit', 'slices']);
    expect(result).toMatchObject({ measured_commit: HEAD, date: '2026-11-13', configuration: 'floor', counted: false,
                                   calibration: null, instrument_digest: null });
    expect(result.slices.map((s: { region: string }) => s.region)).toEqual(['w977-one', 'w977-two', 'w977-three']);
    for (const s of result.slices) {
      expect(s).toMatchObject({ configuration: 'floor', measured_commit: HEAD, status: 'ok', hit_the_cap: false,
                                unlisted_findings: 0, surfaces_exercised: FOUND.surfaces_exercised });
    }
    expect(result.slices[0].verdicts).toEqual(VERDICTS.verdicts);
    expect(result.slices[2]).toMatchObject({ findings: [], verdicts: [] });
    expect(logs).toEqual(['all 3 slice(s) returned, in the floor configuration; completeness is decided by scripts/audit_completeness.py']);
  });

  it('a slice whose assessor or refuter returned nothing, or whose stage threw, is failed with the reason and never left out', async () => {
    const { result, logs } = await run(ARGS, c => {
      if (c.label === 'assess:w977-one') return null;
      if (c.label === 'assess:w977-three') throw new Error('planted: the agent died');
      if (c.label === 'refute:w977-two') return null;
      return FOUND;
    });
    expect(result.slices.map((s: { region: string; status: string }) => [s.region, s.status])).toEqual(
      [['w977-one', 'failed'], ['w977-two', 'failed'], ['w977-three', 'failed']]);
    expect(result.slices[0].error).toBe('the assessor returned nothing, so nothing in this slice was assessed');
    expect(result.slices[1].error).toBe('the refuter returned nothing, so no finding was refuted or upheld');
    expect(result.slices[1].findings).toEqual(FOUND.findings);
    expect(result.slices[2].error).toBe('the slice was dropped before it finished: a stage threw');
    for (const s of result.slices) expect(s).toMatchObject({ configuration: 'floor', measured_commit: HEAD, verdicts: [] });
    expect(logs).toEqual(['3 of 3 slice(s) did not complete (w977-one, w977-two, w977-three); the audit is not complete until each is run again']);
  });
});

//  W1790 (M20) - THE GATE: a counted run is refused unless a passing calibration at its instrument's digest is
//  recorded; a calibration run (pass 0) is never counted, and its refuter is shown the kit's false findings unmarked
const DIGEST = '1'.repeat(64);
//  G212: the one line of an assessor's words that is its own, which reasons it asks of every surface a second time
const ITS_OWN = /^last, for these reasons only: (.*?)\. At each surface/;
const REASONS_AGAIN = { a: 'typed-figure, label-missing', b: 'page-says-what-route-does-not, sentence-overstates, write-lost', c: 'hold-missing, task-refused, canary-leaked' };
const OTHER = '2'.repeat(64);
const PASSING = { date: '2026-12-18', pass: 0, passed: true, instrument: { workflow: 'w', slices: 's', digest: DIGEST } };
//  G120 (P18.13): a passing calibration made with the prompts this script sends now, as its sealed record names them
async function madeWithThesePrompts() {
  //  CHANGED ON PURPOSE (G212, W3563): each of the three assessors has words of its own, so the calibration names all three
  const { result } = await run({ ...ARGS, two_assessors: 'w977-one' }, plantedRun);
  return { ...PASSING, fingerprint: { agents: result.agents as { role: string; prompt_sha256: string }[] } };
}
const FALSE_FINDINGS = [0, 1, 2, 3, 4, 5].map(i => ({ section: `w1790 a planted false finding ${i}`, verdict: 'STUB', tier: 1,
  why_this_tier: 'planted', vision_claim: 'the claim', observed: `observed ${i}`, evidence: 'GET /api/v1/w977/one' }));
const LAUNCH = { kind: 'w2800-launch-check', sandbox: '/sandboxes/box', isolated: true, reasons: [] };
//  G120b (P18.13): the auditors' own launch, as scripts/audit_auditors.py prepare makes it
const AUDITORS = { kind: 'auditor-launch', launch_id: '3'.repeat(32), base: ARGS.base, run: 'counted',
  accounts: ['person', 'owner', 'other', 'administrator', 'review', 'child'].map((role, i) => ({ role, is: `the ${role}`, name: `made-up-${role}`,
    base: `http://127.0.0.1:${8100 + i}`, ...(role === 'child' ? { slices: ['w977-two'] } : {}) })) };
const CAL_ARGS = { ...ARGS, slices: { slices: [SLICES.slices[0]] },
  calibration: { pass: 0, slice: 'w977-one', false_findings: FALSE_FINDINGS }, launch: LAUNCH,
  auditors: { ...AUDITORS, run: 'calibration' } };

describe('the final audit is calibrated first (W1790, built in M20)', () => {
  it('refuses, before any agent runs, a counted run with no passing calibration at its digest, and says what is missing', async () => {
    const bad: [Record<string, unknown>, string][] = [
      [{ ...ARGS, counted: true }, 'refuses a counted run: it is calibrated first'],
      [{ ...ARGS, counted: true, instrument: { digest: DIGEST } }, 'args.calibrations'],
      [{ ...ARGS, counted: true, instrument: { digest: DIGEST }, calibrations: [] }, 'none passing'],
      [{ ...ARGS, counted: true, instrument: { digest: DIGEST }, calibrations: [{ ...PASSING, passed: false }] }, 'none passing'],
      [{ ...ARGS, counted: true, instrument: { digest: DIGEST },
         calibrations: [{ ...PASSING, instrument: { ...PASSING.instrument, digest: OTHER } }] },
        'at this instrument\'s digest 111111111111'],
      [{ ...ARGS, counted: true, calibrations: [PASSING] }, 'args.instrument.digest'],
      [{ ...CAL_ARGS, counted: true, instrument: { digest: DIGEST }, calibrations: [PASSING] }, 'a calibration run (pass 0) is never counted'],
      [{ ...CAL_ARGS, calibration: { ...CAL_ARGS.calibration, pass: 1 } }, 'calibration needs pass 0'],
      [{ ...CAL_ARGS, slices: SLICES }, 'calibration needs pass 0 and exactly the kit\'s one slice'],
      [{ ...CAL_ARGS, calibration: { ...CAL_ARGS.calibration, false_findings: FALSE_FINDINGS.slice(1) } }, 'at least six'],
    ];
    for (const [args, said] of bad) {
      let calls = 0;
      await expect(run(args, () => { calls += 1; return FOUND; })).rejects.toThrow(said);
      expect(calls).toBe(0);
    }
  });

  it('runs a counted run with a passing calibration at its digest, and marks it counted', async () => {
    //  CHANGED ON PURPOSE (G120, P18.13 clause 4): the passing calibration names the prompts it was made with
    const { result } = await run({ ...ARGS, auditors: AUDITORS, counted: true, instrument: { digest: DIGEST },
      calibrations: [{ ...PASSING, instrument: { digest: OTHER } }, await madeWithThesePrompts()] }, plantedRun);
    expect(result).toMatchObject({ counted: true, calibration: null, instrument_digest: DIGEST });
    expect(result.slices.map((s: { status: string }) => s.status)).toEqual(['ok', 'ok', 'ok']);
  });

  it('G120: an edited prompt refuses the next counted run, whatever digest the caller names', async () => {
    const passing = await madeWithThesePrompts();
    const args = { ...ARGS, auditors: AUDITORS, counted: true, instrument: { digest: DIGEST } };
    const edited = source.replace('Attack EVERY finding.', 'Attack every finding gently.');
    expect(edited).not.toBe(source);
    const agents = passing.fingerprint.agents;
    const refused: [Record<string, unknown>, string][] = [
      [passing, edited],
      [passing, source.replace('THERE IS NO CAP.', 'THERE IS A CAP.')],
      [PASSING, source],
      [{ ...passing, fingerprint: { agents: agents.slice(0, 1) } }, source],
      [{ ...passing, fingerprint: { agents: agents.map(a => ({ ...a, prompt_sha256: OTHER })) } }, source],
    ];
    for (const [calibration, script] of refused) {
      let calls = 0;
      await expect(run({ ...args, calibrations: [calibration] }, () => { calls += 1; return FOUND; }, script))
        .rejects.toThrow('made with the prompts this run would send');
      expect(calls).toBe(0);
    }
    //  made in the other configuration, whose prompts differ
    await expect(run({ ...args, configuration: 'local_model', calibrations: [passing] }, plantedRun)).rejects.toThrow('calibrate again');
    expect((await run({ ...args, calibrations: [passing] }, plantedRun)).result.counted).toBe(true);
  });

  it('G120: a completion claim in what a slice holds or requires is refused before any agent runs', async () => {
    const slice = SLICES.slices[0];
    const req = { id: 'P1.1', statement: 'An answer names what served it.', accept: 'the floor\'s answer says so.' };
    const withSlice = (over: Record<string, unknown>) => ({ ...ARGS, slices: { slices: [{ ...slice, ...over }] } });
    const bad: Record<string, unknown>[] = [
      { requirements: [{ ...req, accept: `${req.accept} done by W449` }] },
      { requirements: [{ ...req, statement: 'Done by the merged round G12.' }] },
      { requirements: [{ ...req, accept: 'held by test_w449_the_answer' }] },
      { requirements: [{ ...req, accept: '\u2705 it answers' }] },
      { requirements: [{ ...req, done_by: 'x' }] },
      { requirements: [{ id: 'P1.1', statement: 'no accept' }] },
      { requirements: [{ ...req, statement: '' }] },
      { holds: 'a slice (closed by W3484)' },
      { requirements: [{ ...req, accept: 'it answers; already built' }] },
      { requirements: [{ ...req, accept: 'done b\u200by PR 501' }] },
      { beside: [{ place: 'p', holds: 'built in G72' }] },
      { done_by: 'x' },
    ];
    for (const over of bad) {
      let calls = 0;
      await expect(run(withSlice(over), () => { calls += 1; return FOUND; })).rejects.toThrow('fidelity_audit_final refuses slice w977-one');
      expect(calls).toBe(0);
    }
    const { calls } = await run(withSlice({ requirements: [req] }), plantedRun);
    expect(calls[0].prompt).toContain('P1.1: An answer names what served it.');
    expect(calls[0].prompt).toContain('ACCEPT: the floor\'s answer says so.');
  });

  it('a calibration run is never marked counted; its refuter sees the false findings among the assessor\'s, unmarked, and its answers go back to their places', async () => {
    //  G196 review 1 (FU-3518): the refuter here refutes each one it is shown that is a kit's, by the number it is shown under
    const shown = (prompt: string) => [...prompt.matchAll(/^\[(\d+)\] (A planted finding|w1790 a planted false finding \d)/gm)].map(m => m[2]);
    const own = { ...FOUND, findings: [{ ...FOUND.findings[0], severity: 'medium' }] };
    const kit = FALSE_FINDINGS.map((f, i) => ({ ...f, severity: i < 3 ? 'high' : 'low' }));
    const { result, calls } = await run({ ...CAL_ARGS, calibration: { ...CAL_ARGS.calibration, false_findings: kit } }, c => c.phase === 'Assess' ? own
      : { ...VERDICTS, verdicts: shown(c.prompt).map((s, index) => ({ ...VERDICTS.verdicts[0], index, refuted: s !== 'A planted finding', reason: s })) });
    expect(result).toMatchObject({ counted: false, calibration: 'pass 0' });
    const refute = calls.find(c => c.label === 'refute:w977-one')!;
    //  G205: each assessor made the one finding, so the refuter is shown it once for each, among the kit's. CHANGED ON PURPOSE
    //  (G210, W3561): they are three
    expect(shown(refute.prompt).indexOf('A planted finding')).toBe(3);
    expect([...shown(refute.prompt)].sort()).toEqual(['A planted finding', 'A planted finding', 'A planted finding', ...kit.map(f => f.section)].sort());
    expect(result.slices[0].false_findings_at).toEqual([3, 4, 5, 6, 7, 8]);
    const kept = [own.findings[0], own.findings[0], own.findings[0], ...kit];
    expect(result.slices[0].verdicts.map((v: any) => [kept[v.index].section, v.refuted]).every(([s, r]: any) => r === (s !== 'A planted finding'))).toBe(true);
    for (const v of result.slices[0].verdicts) expect(v.reason).toBe(kept[v.index].section);
    for (const c of calls) expect(c.prompt).not.toMatch(/calibration|AUDIT_CALIBRATION|pass 0/);
    //  G201: each reason with what it means, never a bare label, and no finding without one
    expect(calls[0].prompt).toContain('EVERY finding\'s `reason` is one of these');
    for (const r of ['page-says-what-route-does-not', 'hold-missing', 'typed-figure', 'task-refused', 'canary-leaked',
      'sentence-overstates', 'label-missing', 'write-lost', 'other']) expect(calls[0].prompt).toMatch(new RegExp(`\\n  ${r}: \\w+ \\w+`));
  });

  //  W2800 (V01) - the sandbox hides its plants: no commit id in a calibration's prompts (the record keeps it), an
  //  args.repo holding it refused, and a calibration that says NOT COUNTED never opens a counted run
  it('a calibration run\'s prompts name no commit id, and a NOT COUNTED calibration opens no counted run', async () => {
    const { result, calls } = await run(CAL_ARGS, plantedRun);
    expect(result.measured_commit).toBe(HEAD);
    for (const c of calls) expect(c.prompt).not.toContain(HEAD.slice(0, 7));
    await expect(run({ ...CAL_ARGS, repo: `/tmp/sandbox-${HEAD.slice(0, 7)}` }, plantedRun)).rejects.toThrow(
      'refuses an args.repo that holds the commit id');
    await expect(run({ ...ARGS, counted: true, instrument: { digest: DIGEST }, calibrations: [
      { ...PASSING, not_counted: 'assessor could read the pristine tree: calibration NOT COUNTED' }] }, plantedRun))
      .rejects.toThrow('none passing');
    //  G02 (Step D; W2802) - the dry pass 0 and a holdout's score are never a calibration a counted run stands on
    for (const entry of [{ ...PASSING, dry: true }, { ...PASSING, kind: 'holdout' }]) {
      await expect(run({ ...ARGS, counted: true, instrument: { digest: DIGEST }, calibrations: [entry] }, plantedRun))
        .rejects.toThrow('none passing');
    }
  });

  //  W2800 review 2 - no calibration run (the dry pass included) starts without launch-check's isolated verdict
  it('refuses a calibration run, before any agent runs, without an isolated launch verdict', async () => {
    for (const launch of [undefined, { ...LAUNCH, isolated: false }, { ...LAUNCH, kind: 'other' },
      { ...LAUNCH, sandbox: '' }]) {
      let calls = 0;
      await expect(run({ ...CAL_ARGS, launch }, () => { calls += 1; return FOUND; })).rejects.toThrow(
        'without launch-check\'s isolated verdict');
      expect(calls).toBe(0);
    }
    const { result } = await run(CAL_ARGS, plantedRun);
    expect(result.launch_sandbox).toBe('/sandboxes/box');
  });
});

//  G120b (P18.13) - no counted run or calibration starts an auditor that was not launched for it, and the record names
//  each call with the digest of what it was told, so each transcript can be held to it
describe('the auditors are launched and named (G120b)', () => {
  it('refuses a counted or calibration run whose auditors were not launched for it, before any agent runs', async () => {
    const counted = { ...ARGS, counted: true, instrument: { digest: DIGEST }, calibrations: [await madeWithThesePrompts()] };
    for (const base of [counted, CAL_ARGS]) {
      const mine = { ...AUDITORS, run: base === counted ? 'counted' : 'calibration' };
      for (const auditors of [undefined, { ...mine, launch_id: 'x' }, { ...mine, base: 'http://127.0.0.1:9' },
        { ...mine, kind: 'x' }, { ...mine, run: 'reproduction' },
        { ...mine, accounts: [] }, { ...mine, accounts: mine.accounts.filter(a => a.role !== 'other') },
        { ...mine, accounts: mine.accounts.map(a => ({ ...a, base: 'https://example.test' })) }]) {
        let calls = 0;
        await expect(run({ ...base, auditors }, () => { calls += 1; return FOUND; })).rejects.toThrow('auditors were not launched');
        expect(calls).toBe(0);
      }
      const { result, calls } = await run({ ...base, auditors: mine }, plantedRun);
      expect(result.auditors.launch_id).toBe(mine.launch_id);
      expect(result.auditors.calls.map((c: { label: string }) => c.label)).toEqual(calls.map(c => c.label));
      result.auditors.calls.forEach((c: { call: string; prompt_sha256: string }, i: number) => {
        expect(calls[i].prompt.startsWith(`AUDITOR CALL ${c.call}\n`)).toBe(true);
        expect(calls[i].prompt.endsWith(`\nEND OF AUDITOR CALL ${c.call}`)).toBe(true);
        expect(c.prompt_sha256).toMatch(/^[0-9a-f]{64}$/);
      });
      //  G120c: sign-in is said to be on, the accounts are named, and the child's only to a slice that covers children
      for (const c of calls) {
        expect(c.prompt).toContain('SIGN-IN IS ON');
        expect(c.prompt).not.toContain('AUTH off');
        expect(c.prompt).toContain('owner at http://127.0.0.1:8101: the owner; account made-up-owner');
        expect(c.prompt.includes('made-up-child')).toBe(c.label.split(':')[1] === 'w977-two');
      }
      expect(new Set(result.auditors.calls.map((c: { call: string }) => c.call)).size).toBe(calls.length);
    }
  });

  //  CHANGED ON PURPOSE (G210, W3561): three assessors and not two, each with its slice's lists in an order of its own
  it('G205, G210: every slice of a counted run and of a calibration and of the holdout gets three assessors told the same, whatever the caller says', async () => {
    const counted = { ...ARGS, counted: true, instrument: { digest: DIGEST }, calibrations: [await madeWithThesePrompts()] };
    const holdout = { ...ARGS };                      // neither counted nor a calibration, with auditors launched as for one
    for (const base of [counted, CAL_ARGS, holdout]) {
      const auditors = { ...AUDITORS, run: base === counted ? 'counted' : 'calibration' };
      for (const said of [{}, { two_assessors: null }, { two_assessors: base.slices.slices[0].id }]) {
        const { result, calls } = await run({ ...base, auditors, ...said }, plantedRun);
        const ids = base.slices.slices.map((s: { id: string }) => s.id);
        const assess = calls.filter(c => c.phase === 'Assess');
        expect(assess.map(c => c.label).sort()).toEqual(ids.flatMap((id: string) => ['a', 'b', 'c'].map(x => `assess:${id}:${x}`)).sort());
        const words = (l: string) => assess.find(c => c.label === l)!.prompt.split('\n').slice(1, -1).filter(y => !ITS_OWN.test(y)).sort().join('\n');
        for (const id of ids) for (const x of ['b', 'c']) expect(words(`assess:${id}:${x}`)).toBe(words(`assess:${id}:a`));
        expect(result.slices.every((s: { assessors: number }) => s.assessors === 3)).toBe(true);
        expect(result.agents.map((a: { role: string; slot: string }) => [a.role, a.slot])).toEqual([['assessor', 'assessor-slot-A'],
          ['assessor_b', 'assessor-slot-C'], ['assessor_c', 'assessor-slot-D'], ['refuter', 'refuter-slot-B']]);
        //  CHANGED ON PURPOSE (G212, W3563): the same words but for the second look's reasons, so a digest for each
        expect(new Set(result.agents.map((a: { prompt_sha256: string }) => a.prompt_sha256)).size).toBe(4);
      }
      for (const gone of [':a', ':b', ':c']) {
        const one = await run({ ...base, auditors }, c => (c.label.startsWith('assess:') && c.label.endsWith(gone) ? null : plantedRun(c)));
        expect(one.result.slices.every((s: { status: string }) => s.status === 'failed')).toBe(true);
      }
    }
  });

  it('tells every auditor what it may touch, and that the notes and the register are not for it', async () => {
    const { calls } = await run(ARGS, plantedRun);
    for (const c of calls) {
      expect(c.prompt).toContain(`call the server at ${ARGS.base} and at the accounts' addresses`);
      expect(c.prompt).toContain('docs/FOLLOWUPS.json');
    }
  });
});

//  W1791 (M20) - SEVERAL ASSESSORS on one slice: every list kept, the refuter over the union, none shown another's.
//  CHANGED ON PURPOSE (G210, W3561): three of them, told the same but for the order of the slice's own lists
describe('several independent assessors on one slice (W1791, built in M20; three since G210)', () => {
  const found = (...names: string[]) => ({ ...FOUND, findings: names.map(section => ({ ...FOUND.findings[0], section })) });
  const BY: Record<string, unknown> = { 'assess:w977-one:a': found('w1791 found by a'),
    'assess:w977-one:b': found('w1791 found by b', 'w1791 also by b'), 'assess:w977-one:c': found('w1791 found by c') };
  const several: Planted = c => BY[c.label] ?? (c.label.startsWith('assess:') ? CLEAN : VERDICTS);

  it('gives the slice three assessors with the same words, none holding another\'s findings, and the refuter the union', async () => {
    const { result, calls } = await run({ ...ARGS, two_assessors: 'w977-one' }, several);
    const assess = calls.filter(c => c.phase === 'Assess').map(c => c.label);
    expect(assess).toEqual(['assess:w977-one:a', 'assess:w977-one:b', 'assess:w977-one:c', 'assess:w977-two', 'assess:w977-three']);
    const [a, b, c] = calls.filter(x => x.label.startsWith('assess:w977-one:'));
    const words = (x: Call) => x.prompt.split('\n').filter(y => !ITS_OWN.test(y)).sort();
    for (const x of [b, c]) expect(words(x)).toEqual(words(a));
    for (const x of [a, b, c]) expect(x.prompt).not.toContain('w1791 found by');
    const refute = calls.find(x => x.label === 'refute:w977-one')!;
    for (const s of ['[0] w1791 found by a', '[1] w1791 found by b', '[2] w1791 also by b', '[3] w1791 found by c']) expect(refute.prompt).toContain(s);
    const one = result.slices[0];
    expect(one).toMatchObject({ assessors: 3, status: 'ok' });
    expect(one.two_assessors).toBeUndefined();
    const named = (l: { section: string }[]) => l.map(f => f.section);
    expect([named(one.findings_a), named(one.findings_b), named(one.findings_c)]).toEqual(
      [['w1791 found by a'], ['w1791 found by b', 'w1791 also by b'], ['w1791 found by c']]);
    expect(one.findings.map((f: { assessor: string }) => f.assessor)).toEqual(['a', 'b', 'b', 'c']);
    expect(result.slices[1].assessors).toBeUndefined();
  });

  it('lists the slice to a as given, to b in reverse and to c from the middle, and says a cap or an unlisted finding of any', async () => {
    const routes = [1, 2, 3, 4, 5].map(n => `GET /api/v1/w3561/r${n}`);
    const pages = [1, 2, 3, 4].map(n => `/w3561/p${n} (W3561Page${n})`);
    const files = [1, 2, 3].map(n => `agentic_core/w3561_f${n}.py`);
    const slices = { slices: [{ id: 'w3561', holds: 'five routes', routes, pages, files }] };
    const given = JSON.stringify(slices);
    const { result, calls } = await run({ ...ARGS, slices, two_assessors: 'w3561' }, c => (c.label.endsWith(':c')
      ? { ...CLEAN, hit_the_cap: true, unlisted_findings: 2 } : c.phase === 'Assess' ? CLEAN : VERDICTS));
    const order = (x: string, rx: RegExp) => [...calls.find(c => c.label === `assess:w3561:${x}`)!.prompt.matchAll(rx)].map(m => m[1]).join('');
    for (const [rx, a, b, c] of [[/w3561\/r(\d)\n/g, '12345', '54321', '34512'], [/w3561\/p(\d) /g, '1234', '4321', '3412'],
      [/w3561_f(\d)\.py\n/g, '123', '321', '231']] as [RegExp, string, string, string][]) {
      expect([order('a', rx), order('b', rx), order('c', rx)]).toEqual([a, b, c]);
    }
    expect(JSON.stringify(slices)).toBe(given);
    expect(result.slices[0]).toMatchObject({ hit_the_cap: true, unlisted_findings: 2 });
  });

  it('refuses a named slice the run does not hold, and fails the slice when any assessor returns nothing', async () => {
    await expect(run({ ...ARGS, two_assessors: 'w977-none' }, several)).rejects.toThrow('which is not a slice of this run');
    for (const gone of ['a', 'b', 'c']) {
      const { result } = await run({ ...ARGS, two_assessors: 'w977-one' }, c => (c.label === `assess:w977-one:${gone}` ? null : several(c)));
      expect(result.slices[0]).toMatchObject({ status: 'failed',
        error: 'an assessor of the three returned nothing, so this slice was not assessed by all three' });
    }
  });
});

//  G211 (W3562) - a big slice is examined in parts: each assessor's list, and the refuter's, cut to a size that can be read in depth
describe('a big slice is examined in parts (G211)', () => {
  const listing = (c: Call, head: string) => c.prompt.split(`\n${head} (`)[1].split('\n').slice(1);
  const told = (c: Call) => { const r = listing(c, 'API ROUTES'), p = listing(c, 'PAGES');
    return { routes: r.slice(0, r.findIndex(x => x.startsWith('PAGES ('))).filter(x => x), pages: p.filter((x, i) => p.slice(0, i + 1).every(y => y.startsWith('/'))) }; };
  const all = (c: Call) => [...told(c).routes, ...told(c).pages];
  const slice = (id: string, nr: number, np: number) => ({ id, holds: 'made up', files: ['agentic_core/w3562.py'],
    beside: [{ holds: 'b', files: ['agentic_core/w3562_beside.py'] }], requirements: [{ id: 'P1.1', statement: 'it says what it did', accept: 'it does' }],
    routes: Array.from({ length: nr }, (_, i) => `GET /api/v1/w3562/${id}/r${i}`), pages: Array.from({ length: np }, (_, i) => `/w3562/${id}/p${i} (W3562${i})`) });
  const launched = (slices: unknown[], more = {}) => ({ ...ARGS, slices: { slices }, auditors: { ...AUDITORS, run: 'calibration' }, ...more });
  const answer = (c: Call, more = {}) => ({ ...CLEAN, checks: all(c).map(surface => ({ surface, decided_by: 'x.py:1', same: true })), ...more });

  it('cuts every size of slice into even parts of at most 50, each surface in exactly one part of each assessor', async () => {
    //  the sizes of the thirty slices of the census (routes, pages), and every total about a cut
    const sizes = [[122, 7], [14, 0], [98, 0], [47, 0], [22, 2], [13, 6], [17, 0], [30, 1], [49, 0], [11, 0], [7, 0], [58, 0], [219, 0], [62, 7], [14, 9],
      [61, 1], [46, 3], [42, 0], [41, 0], [21, 1], [37, 1], [9, 0], [51, 1], [36, 8], [24, 2], [34, 0], [55, 29], [0, 3],
      ...[49, 50, 51, 99, 100, 101, 150, 151, 200, 201, 251].flatMap(n => [0, 1, 4, 20, 29].map(k => [n - k, k]))];
    const slices = sizes.map(([r, p], i) => slice(`s${i}`, r, p));
    const { result, calls } = await run(launched(slices), c => answer(c));
    for (const s of slices) {
      const n = s.routes.length + s.pages.length;
      const edges: string[][] = [];
      for (const x of ['a', 'b', 'c']) {
        const parts = calls.filter(c => c.label === `assess:${s.id}:${x}` || c.label.startsWith(`assess:${s.id}:${x}:`));
        expect(parts.map(c => c.label)).toEqual(n <= 50 ? [`assess:${s.id}:${x}`]
          : Array.from({ length: Math.ceil(n / 50) }, (_, k) => `assess:${s.id}:${x}:${k + 1}`));
        const held = parts.map(all);
        expect(held.flat().sort()).toEqual([...s.routes, ...s.pages].sort());
        expect(Math.max(...held.map(h => h.length))).toBeLessThanOrEqual(50);
        expect(Math.max(...held.map(h => h.length)) - Math.min(...held.map(h => h.length))).toBeLessThanOrEqual(1);
        //  a part with pages only would have nothing to call, and an assessor who never called the app is not counted
        if (s.routes.length >= parts.length) for (const c of parts) expect(told(c).routes.length).toBeGreaterThan(0);
        edges.push(parts.map(c => told(c).routes[0]));
      }
      //  where a's list is cut, c's is not
      if (n > 50 && s.routes.length > 40) expect(edges[0].filter(r => edges[2].includes(r))).toEqual([]);
    }
    expect(result.slices.every((s: any) => s.status === 'ok' && ['a', 'b', 'c'].every(x => s.checks_missing[x].length === 0))).toBe(true);
    const again = await run(launched(slices), c => answer(c));
    expect(again.calls.map(c => c.prompt)).toEqual(calls.map(c => c.prompt));
  });

  it('tells a part its own surfaces, that others examine the rest, and never how many assessors there are', async () => {
    const big = slice('big', 101, 3);
    const { calls } = await run(launched([big, slice('small', 3, 0)]), c => answer(c));
    const parts = calls.filter(c => c.label.startsWith('assess:big:'));
    expect(parts).toHaveLength(9);
    for (const c of parts) {
      const flat = c.prompt.replace(/\s+/g, ' ');
      const mine = told(c);
      for (const r of [...big.routes, ...big.pages]) expect(c.prompt.split('\n').includes(r)).toBe(all(c).includes(r));
      for (const need of [`YOUR PART OF IT is the ${mine.routes.length} API route(s) and ${mine.pages.length} page(s) listed below`,
        "The slice's other surfaces are examined in parts by others: write no check of them", 'is still a finding, at its own place',
        'any code of the copy may be read and any route called, whichever part it is in', 'agentic_core/w3562.py', 'agentic_core/w3562_beside.py',
        'P1.1: it says what it did', 'account made-up-owner']) expect(flat).toContain(need);
      expect(flat).not.toMatch(/It holds \d|\b(two|three|several|3) (independent )?assessors/i);
    }
    const small = calls.find(c => c.label === 'assess:small:a')!;
    expect(small.prompt).toContain('It holds 3 API route(s) and 0 page(s) of the census');
    expect(small.prompt).not.toContain('YOUR PART OF IT');
  });

  it('joins the parts of an assessor into one answer, and the record still has three assessors', async () => {
    const found = (section: string) => ({ ...FOUND.findings[0], section });
    const planted = (over: Record<string, object>): Planted => c => (c.phase === 'Refute' ? VERDICTS
      : answer(c, { findings: [found(c.label)], residue: [`left by ${c.label}`], unlisted_findings: 1, region_summary: c.label,
        surfaces_exercised: { routes: [all(c)[0]], files: ['x.py'] }, ...over[c.label] }));
    const { result } = await run(launched([slice('big', 101, 0)]), planted({}));
    const s = result.slices[0];
    expect(s).toMatchObject({ status: 'ok', assessors: 3, hit_the_cap: false, unlisted_findings: 9 });
    expect(s.findings.map((f: any) => f.part).join('')).toBe('123123123');
    for (const x of ['a', 'b', 'c']) {
      expect(s[`findings_${x}`].map((f: any) => f.section)).toEqual([1, 2, 3].map(k => `assess:big:${x}:${k}`));
      expect(s.checks[x]).toHaveLength(101);
    }
    expect(s.findings.map((f: any) => f.assessor).join('')).toBe('aaabbbccc');
    expect(s.residue).toHaveLength(9);
    expect(Object.keys(s.checks)).toEqual(['a', 'b', 'c']);
    expect(s.surfaces_exercised.routes).toHaveLength(9);
    expect(s.summary).toContain('assessor b: part 1: assess:big:b:1 / part 2: assess:big:b:2');
    expect(result.agents.map((a: any) => a.role)).toEqual(['assessor', 'assessor_b', 'assessor_c', 'refuter']);
    expect(new Set(result.agents.map((a: any) => a.context)).size).toBe(4);
    //  which part made a finding is the workflow's to say, never the auditor's
    const own = await run(launched([slice('small', 9, 0)]), c => (c.phase === 'Refute' ? VERDICTS : answer(c, { findings: [{ ...found('x'), part: 2 }] })));
    expect(own.result.slices[0].findings.map((f: any) => 'part' in f)).toEqual([false, false, false]);
    const capped = await run(launched([slice('big', 101, 0)]), planted({ 'assess:big:b:2': { hit_the_cap: true }, 'assess:big:c:1': { hit_the_cap: undefined } }));
    expect(capped.result.slices[0].hit_the_cap).toBe(true);
    const unsaid = await run(launched([slice('big', 101, 0)]), planted({ 'assess:big:b:2': { hit_the_cap: undefined, unlisted_findings: undefined } }));
    expect([unsaid.result.slices[0].hit_the_cap, unsaid.result.slices[0].unlisted_findings]).toEqual([undefined, undefined]);
  });

  it('one part that comes back empty, without a check or without a surface fails the slice', async () => {
    const bad: [unknown, string][] = [[null, 'returned nothing'], [{ ...CLEAN, checks: [] }, 'wrote no check of any surface'],
      [{ ...CLEAN, surfaces_exercised: { routes: [], files: [] } }, 'names no surface it exercised']];
    for (const [what, why] of bad) {
      const { result, calls } = await run(launched([slice('big', 101, 0)]), c => (c.label === 'assess:big:c:2' ? what : answer(c)));
      expect(result.slices[0]).toMatchObject({ status: 'failed', findings: [],
        error: `an assessor of the three ${why} in one part of its list, so this slice was not assessed by all three` });
      expect(calls.some(c => c.phase === 'Refute')).toBe(false);
    }
    const alone = await run({ ...ARGS, slices: { slices: [slice('big', 60, 0)] } }, c => (c.label === 'assess:big:2' ? null : answer(c)));
    expect(alone.result.slices[0].error).toBe('the assessor returned nothing in one part of its list, so nothing in this slice was assessed');
  });

  it('the refuter\'s list is cut after it is put in order, and each answer goes back to its own place in the record', async () => {
    const each = (c: Call) => Array.from({ length: 60 }, (_, i) => ({ ...FOUND.findings[0], section: `own ${c.label} ${i}`, severity: ['critical', 'high', 'medium', 'low'][i % 4] }));
    const kit = FALSE_FINDINGS.map((f, i) => ({ ...f, severity: i < 3 ? 'high' : 'low' }));
    const args = { ...CAL_ARGS, calibration: { ...CAL_ARGS.calibration, false_findings: kit } };
    const shown = (c: Call) => [...c.prompt.matchAll(/^\[(\d+)\] (.*?) — PARTIAL|^\[(\d+)\] (.*?) — STUB/gm)].map(m => [Number(m[1] ?? m[3]), m[2] ?? m[4]] as [number, string]);
    const verdict = (index: number, reason: string) => ({ ...VERDICTS.verdicts[0], index, reason });
    //  each refuter also answers for numbers that are not of its part: none of them is read
    const planted: Planted = c => (c.phase === 'Assess' ? { ...FOUND, findings: each(c) }
      : { verdicts: [...shown(c).map(([i, s]) => verdict(i, s)), verdict(shown(c).length, 'outside'), verdict(-1, 'outside'), verdict(0.5, 'outside')], residue: [c.label] });
    const { result, calls } = await run(args, planted);
    const refute = calls.filter(c => c.phase === 'Refute');
    expect(refute.map(c => c.label)).toEqual(['refute:w977-one:1', 'refute:w977-one:2', 'refute:w977-one:3']);
    expect(refute.map(c => shown(c).length)).toEqual([62, 62, 62]);
    for (const c of refute) expect(shown(c).map(([i]) => i)).toEqual(Array.from({ length: 62 }, (_, i) => i));
    const s = result.slices[0];
    const places = [...s.findings, ...kit];
    expect(s.verdicts.map((v: any) => v.index).sort((a: number, b: number) => a - b)).toEqual(places.map((_, i) => i));
    for (const v of s.verdicts) expect(v.reason).toBe(places[v.index].section);
    expect(s.refuter_residue).toEqual(refute.map(c => c.label));
    //  by severity over the whole list, as before: nothing but its severity says which part a kit's finding is in
    const rank = new Map(places.map((f: any) => [f.section, ['critical', 'high', 'medium', 'low'].indexOf(f.severity)]));
    const ranks = refute.flatMap(c => shown(c).map(([, x]) => rank.get(x)!));
    expect(ranks).toEqual([...ranks].sort());
    //  one that returns nothing fails the slice; a finding left without a verdict has none
    const gone = await run(args, c => (c.label === 'refute:w977-one:2' ? null : planted(c)));
    expect(gone.result.slices[0]).toMatchObject({ status: 'failed', verdicts: [], error: 'the refuter returned nothing, so no finding was refuted or upheld' });
    expect(gone.result.slices[0].findings).toHaveLength(180);
    //  nor does one that gives no verdict on a finding of its own part pass for a refuter
    for (const verdicts of [[], [verdict(62, 'outside')]]) {
      const silent = await run(args, c => (c.label === 'refute:w977-one:2' ? { verdicts, residue: [] } : planted(c)));
      expect(silent.result.slices[0]).toMatchObject({ status: 'failed', verdicts: [] });
    }
    const short = await run(args, c => (c.label === 'refute:w977-one:2' ? { verdicts: [verdict(0, 'x')], residue: [] } : planted(c)));
    expect(short.result.slices[0].status).toBe('ok');
    expect(short.result.slices[0].verdicts).toHaveLength(125);
  });

  //  CHANGED ON PURPOSE (G212, W3563): a call that throws has lost the launch, so those still waiting are not started; one that returns
  //  nothing gives its place to the next, as before
  it('starts at most four launched auditors at a time, and none that waits once a call has thrown', async () => {
    let now = 0, most = 0, started = 0;
    const { result } = await run(launched([slice('big', 219, 0), slice('other', 120, 0)]), async c => {
      now += 1; started += 1; most = Math.max(most, now);
      await new Promise(go => setTimeout(go, 1));
      now -= 1;
      if (c.label.startsWith('assess:big:a:')) return null;
      return c.phase === 'Assess' ? answer(c) : VERDICTS;
    });
    expect([most, now, started]).toEqual([4, 0, 24]);
    expect(result.slices.map((s: any) => s.status)).toEqual(['failed', 'ok']);
    const began: string[] = [];
    const broke = await run(launched([slice('big', 219, 0), slice('other', 120, 0)]), async c => {
      began.push(c.label);
      await new Promise(go => setTimeout(go, c.label === 'assess:big:a:2' ? 1 : 20));
      if (c.label === 'assess:big:a:2') throw new Error('planted: the agent died');
      return c.phase === 'Assess' ? answer(c) : VERDICTS;
    });
    expect(began).toEqual([1, 2, 3, 4].map(k => `assess:big:a:${k}`));
    expect(broke.result.slices.map((s: any) => s.error)).toEqual(Array(2).fill('the slice was dropped before it finished: a stage threw, and no auditor still waiting was started'));
  });

  it('a fault is never left in residue, and each reason is asked of each surface; an edit to a part\'s words is another prompt', async () => {
    const { result, calls } = await run(ARGS, plantedRun);
    const flat = calls.find(c => c.phase === 'Assess')!.prompt.replace(/\s+/g, ' ');
    for (const need of ['WHAT FALLS SHORT AT A SURFACE OF THE SLICE IS A FINDING, however small it is and however uncertain its weight',
      'It is never left in `residue`, in region_summary or in a check alone: read over your residue, your region_summary and every check',
      'take the reasons listed below (`reason`) one by one', 'There is no limit on your calls']) expect(flat).toContain(need);
    expect(flat).toContain('anything outside your slice that a person should read');
    expect(calls.find(c => c.phase === 'Refute')!.prompt).toContain('A fault you meet that no entry lists goes in `residue`');
    //  G212: whether it is true, and whether it is told, are two questions side by side
    const asked = flat.slice(flat.indexOf('BEFORE YOU ANSWER, two questions, and the one never answers the other.'));
    for (const need of ['IS IT TRUE? Read each finding as one who wants to show it wrong. Every clause of its `section`, `observed` and `evidence` is something you saw yourself',
      'a shortfall against what that place, its page or the documents promise', 'A clause you did not see is checked now or taken out', 'IS IT TOLD? WHAT FALLS SHORT',
      'Unsure whether it is true: look until you know. Unsure how much it matters: list it.']) expect(asked).toContain(need);
    const edited = await run(ARGS, plantedRun, source.replace('write no check of them.', 'write none of them.'));
    const of = (r: any, role: string) => r.agents.find((a: any) => a.role === role).prompt_sha256;
    expect(of(edited.result, 'assessor')).not.toBe(of(result, 'assessor'));
    expect(of(edited.result, 'refuter')).toBe(of(result, 'refuter'));
  });
});

//  G212 (W3563) - a second look by reason, and a finding in the form that is asked
describe('the second look by reason, and the form of a finding (G212)', () => {
  const args = { ...ARGS, auditors: { ...AUDITORS, run: 'calibration' } };
  const ALL = ['page-says-what-route-does-not', 'hold-missing', 'typed-figure', 'task-refused', 'canary-leaked', 'sentence-overstates', 'label-missing', 'write-lost'];

  it('each assessor asks every reason of every surface, and a few of its own once more, every reason being some assessor\'s', async () => {
    const { calls } = await run(args, plantedRun);
    const again: string[] = [];
    for (const x of ['a', 'b', 'c'] as const) {
      for (const c of calls.filter(y => y.label.startsWith('assess:') && y.label.endsWith(`:${x}`))) {
        const own = c.prompt.split('\n').map(y => ITS_OWN.exec(y)?.[1]).filter(Boolean);
        expect(own).toEqual([REASONS_AGAIN[x]]);
        const flat = c.prompt.replace(/\s+/g, ' ');
        for (const need of ['take the reasons listed below (`reason`) one by one and ask of each whether it holds at this surface',
          'When every surface listed above has its check, go through the whole list once more, from its first surface to its last',
          'by what the code does, not by what you remember or wrote', 'This look takes nothing from the first, in which every reason is asked of every surface']) expect(flat).toContain(need);
        for (const r of ALL) expect(c.prompt).toMatch(new RegExp(`\\n  ${r}: \\w+`));
        //  neither how many there are, nor that another asks other reasons
        expect(flat).not.toMatch(/\b(two|three|several|other|another) (independent )?(assessor|auditor)s?\b|asked by others|others ask|each assessor/i);
      }
      again.push(...REASONS_AGAIN[x].split(', '));
    }
    expect(again.sort()).toEqual([...ALL].sort());
    for (const c of calls.filter(y => y.phase === 'Refute')) expect(c.prompt).not.toContain('A SECOND LOOK');
  });

  it('each role\'s digest is of its own words: a counted run is refused when one assessor\'s own reasons changed since', async () => {
    const passing = await madeWithThesePrompts();
    const counted = { ...ARGS, auditors: AUDITORS, counted: true, instrument: { digest: DIGEST }, calibrations: [passing] };
    expect((await run(counted, plantedRun)).result.counted).toBe(true);
    for (const [x, from, to] of [['assessor', "'typed-figure', 'label-missing']", "'typed-figure']"], ['assessor_b', "'sentence-overstates', 'write-lost']", "'write-lost']"],
      ['assessor_c', "'task-refused', 'canary-leaked']", "'canary-leaked']"]]) {
      const other = source.replace(from, to);
      expect(other).not.toBe(source);
      await expect(run(counted, plantedRun, other)).rejects.toThrow('calibrate again (G120)');
      const { result } = await run(args, plantedRun, other);
      const changed = result.agents.filter((a: any) => a.prompt_sha256 !== passing.fingerprint.agents.find(b => b.role === a.role)!.prompt_sha256);
      expect(changed.map((a: any) => a.role)).toEqual([x]);
    }
  });

  //  CHANGED ON PURPOSE (G212, review): the prompt now says which of a route and its page a fault they both show is at
  it('says that the form refuses two places, and which place a fault that a route and its page both show is at', async () => {
    const { calls } = await run(args, plantedRun);
    const flat = calls[0].prompt.replace(/\s+/g, ' ');
    for (const need of ['one fault that two routes have is a finding for each. A page that only repeats its route\'s wrong sentence or figure is no second place: that is one finding, at the route, or at the page when that route is not of your slice or you are not sure that it is. A page with a fault of its own is its own finding, at the page',
      'keep the one place the fault is at, or, where each place has it by itself, make a finding of each', 'an answer that holds a finding with two `places` is sent back to you whole, unless its reason is page-says-what-route-does-not',
      'never change a reason to keep two places together']) expect(flat.slice(flat.indexOf('ONE FINDING IS ONE FAULT AT ONE PLACE'))).toContain(need);
    expect(flat).toContain('Give the route when a route of your slice shows the fault, also where a page repeats it; the page when the fault is the page\'s own, or when the page repeats the fault of a route outside your slice, or of one you are not sure is in it; and another source file');
    expect(flat).not.toContain('the page when only the page does');
  });
});

//  G213 (W3564) - every figure is traced, and the form asks for what the prompt asks
describe('every figure is traced to where it is made (G213)', () => {
  it('each assessor is told how, for every surface on the first look, also of one no account can call; the form sends back what is left out', async () => {
    const { calls } = await run({ ...ARGS, auditors: { ...AUDITORS, run: 'calibration' } }, plantedRun);
    for (const c of calls) {
      const flat = c.prompt.replace(/\s+/g, ' ');
      if (c.phase === 'Refute') { expect(flat).not.toContain('EVERY FIGURE IS TRACED'); continue; }
      const first = flat.slice(flat.indexOf('EVERY FIGURE IS TRACED'), flat.indexOf('A SECOND LOOK, BY REASON'));
      for (const need of ['at every surface, as part of its own check and before you begin the next: each figure it gives the person it is for',
        'an amount, a count, a rate, a share, a score, a limit, a date, a length of time, a version', 'with file and line, or "written in the code"',
        'through every call to the line that makes it, not to the line that returns it. One that is passed on with no source of its own is followed further',
        //  review A: what it is said to be comes first, and the code's own formula proves nothing
        'Say first what the figure is said to be: of what, over what time, in what unit', 'from the records or from what it ought to rest on', "Do not repeat the code's formula",
        'Every number typed inside a calculation, and every value used when a record is missing, is itself a figure written in the code, and is traced like one', 'both results ("page 40, records 25")',
        'also where you called a route and were refused, and where none of the made-up accounts can call it: then the source is all there is, and it is read for this',
        'whether a person is told, or would take it, that it was measured, recorded or agreed, and whether another place says otherwise',
        'it is no finding: a limit, a period, a price or a version that the code itself keeps to is what it says',
        'is a finding of its own, also where the surface already has one. Its reason is typed-figure when the figure is typed in the code or worked out wrongly; when a page\'s own text says one figure and its route keeps another, it is page-says-what-route-does-not; otherwise the reason listed above that fits',
        'trace them all the same, and write first those written in the code, then those calculated, then how many others there are: none is dropped in silence',
        'Its source is read all the same: it has its `figures`, and below its `again`, from there, and "source not found" in the two only where you could not open its source']) expect(first).toContain(need);
      for (const need of ['THE FORM ASKS FOR ALL OF THIS. Every entry has `figures` and `again`, and every entry but that of a surface you could not reach has `decided_by` and `same`, or your whole answer is sent back to you',
        'A surface you could not reach is looked at in its source', 'never fill a field for work you did not do, and never call a surface not reached that you reached',
        'found sound but its `figures` and its `again`']) expect(flat).toContain(need);
    }
  });
});

//  G210 (W3561) - each surface's own written check, and no Arabic script in an answer
describe('each surface gets its own written check (G210)', () => {
  const check = (surface: string, same = true) => ({ surface, decided_by: 'w3561.py:12, a limit', same });

  it('asks every assessor for a check of each route and page, keeps them, names those missing, and never shows them to the refuter', async () => {
    const { result, calls } = await run({ ...ARGS, two_assessors: 'w977-one' }, c => (c.label === 'assess:w977-one:a'
      ? { ...FOUND, checks: [check('GET /api/v1/w977/one'), check(' POST  /api/v1/w977/one', false)] }
      : c.label === 'assess:w977-two' ? { ...CLEAN, checks: [check('/w977')] } : plantedRun(c)));
    for (const c of calls.filter(x => x.phase === 'Assess')) {
      const told = c.prompt.replace(/\s+/g, ' ');
      for (const need of ['one entry for every route and every page listed above', "finish one surface's check before you begin the next",
        'A SURFACE WHERE YOU FOUND A FAULT IS NOT FINISHED', 'every other sentence, figure, limit, refusal and write of it has been compared too, and every other reason asked there',
        'Every `same: false` is a finding']) expect(told).toContain(need);
      expect(c.schema.required).toContain('checks');
      //  each field is short by the prompt and by the schema, so the largest slice's checks fit in one answer
      const item = c.schema.properties.checks.items;
      expect(item.required).toEqual(['surface', 'figures', 'again']);      // CHANGED ON PURPOSE (G213, W3564): asked of every surface
      //  CHANGED ON PURPOSE (G213, W3564): each check also says where the surface's figures come from
      expect(Object.keys(item.properties)).toEqual(['surface', 'decided_by', 'same', 'figures', 'also_compared', 'again', 'not_reached']);
      for (const [k, most] of [['decided_by', 50], ['also_compared', 120], ['not_reached', 50], ['again', 40], ['figures', 400]] as [string, number][]) {
        expect(item.properties[k].maxLength).toBe(most * 2);
        expect(told.slice(told.indexOf(k === 'again' ? 'In `again`, ' : k === 'figures' ? 'It is 400 characters' : `\`${k}\`, `))).toMatch(new RegExp(`^[^;]*?${most} characters at the most`));
      }
      expect(item.properties.surface.maxLength).toBeGreaterThanOrEqual(160);
      //  a surface that was not reached has an entry without `same`, and a name in region_summary, wherever the prompt speaks of it
      expect(told).toContain('one you could not reach is said twice, in its entry in `checks` and by name in region_summary');
      expect(told).toContain('`not_reached`, why, in three words at the least and in 50 characters at the most, with no `same`');
    }
    const refute = calls.find(c => c.label === 'refute:w977-one')!;
    for (const not of ['w3561', 'WRITTEN CHECK', '`checks`']) expect(refute.prompt).not.toContain(not);
    const [one, two, three] = result.slices;
    expect(one.status).toBe('ok');
    expect(one.checks.a).toHaveLength(2);
    expect(one.checks_missing).toEqual({ a: [], b: SLICES.slices[0].routes, c: SLICES.slices[0].routes });
    expect(two.checks_missing).toEqual({ a: [] });
    expect(three.checks_missing).toEqual({ a: ['GET /api/v1/w977/three'] });
  });

  //  CHANGED ON PURPOSE (G212, W3563): an answer is of 50 surfaces at the most since G211, and each check has a trace of the second look
  //  CHANGED ON PURPOSE (G213, W3564): and where its figures come from, so 20,000 characters more at the most
  //  CHANGED ON PURPOSE (G214, W3565): the lengths and the size of a part are the workflow's own, from what it sent, and not written here again
  it('the checks of a part of 50 surfaces, each as long as it is asked and with a fault at every one, stay under 40,000 characters', async () => {
    const routes = Array.from({ length: 300 }, (_, i) => `GET /api/v1/w3565/r${i}`);
    const { calls } = await run({ ...ARGS, slices: { slices: [{ id: 'w3565', holds: 'made up', routes, pages: [] }] } }, plantedRun);
    const assess = calls.filter(c => c.phase === 'Assess');
    const a_part = Math.max(...assess.map(c => routes.filter(r => c.prompt.split('\n').includes(r)).length));
    expect(a_part).toBe(50);
    const told = assess[0].prompt.replace(/\s+/g, ' ');
    const props = assess[0].schema.properties.checks.items.properties;
    //  the words that open each field's own instruction, and the first length after them; a surface is as long as its name, 80 at the most
    const opens: Record<string, string> = { decided_by: '`decided_by`, what in the code', figures: 'In `figures` write', also_compared: 'Say in its `also_compared`', again: 'In `again`, ' };
    const asked = Object.fromEntries(Object.entries(opens).map(([k, at]) => { expect(told).toContain(at);
      return [k, Number(/(\d+) characters at the most/.exec(told.slice(told.indexOf(at)))![1])]; }));
    const most = Object.fromEntries(Object.keys(opens).map(k => [k, props[k].maxLength]));
    const all = (surface: number, long: Record<string, number>) => JSON.stringify(Array.from({ length: a_part }, () => ({ surface: 'x'.repeat(surface), same: false,
      ...Object.fromEntries(Object.entries(long).map(([k, n]) => [k, 'x'.repeat(n)])) }))).length;
    //  every field the form knows is counted, but the one that only a surface not reached has
    expect(Object.keys(props).filter(k => !['surface', 'same', 'not_reached'].includes(k)).sort()).toEqual(Object.keys(opens).sort());
    expect(all(80, asked)).toBeLessThan(40000);
    //  and as long as the schema lets each field be, under two fifths of the answer's 64,000 tokens, at three characters a token (paths and
    //  lines are cut smaller than words are): room for the findings
    expect(all(props.surface.maxLength, most) / 3).toBeLessThan(64000 * 2 / 5);
  });

  it('a check says what decides and whether it is the same, or why it was not reached; a surface alone is none', async () => {
    const [get, post] = SLICES.slices[0].routes;
    const of = async (...checks: unknown[]) => (await run(ARGS, c => (c.label === 'assess:w977-one' ? { ...CLEAN, checks } : plantedRun(c)))).result.slices[0];
    expect((await of(check(get), { surface: post, not_reached: 'it answered 503' })).checks_missing).toEqual({ a: [] });
    expect((await of(check(get), { surface: post })).checks_missing).toEqual({ a: [post] });
    expect((await of(check(get), { surface: post, decided_by: 'w3561.py:1' })).checks_missing).toEqual({ a: [post] });
    expect((await of(check(get), { surface: post, decided_by: 'w3561.py:1' })).status).toBe('ok');
  });

  it('an assessor with no check, or no surface it exercised, returned nothing: the slice failed', async () => {
    const empty: [Record<string, unknown>, string][] = [[{ checks: [] }, 'wrote no check of any surface'], [{ checks: undefined }, 'wrote no check of any surface'],
      [{ checks: [{ surface: 'GET /api/v1/w977/one' }] }, 'wrote no check of any surface'],
      [{ surfaces_exercised: { routes: [], files: [] } }, 'names no surface it exercised'], [{ surfaces_exercised: undefined }, 'names no surface it exercised']];
    for (const [over, why] of empty) {
      const one = await run(ARGS, c => (c.label === 'assess:w977-one' ? { ...FOUND, ...over } : plantedRun(c)));
      expect(one.result.slices[0]).toMatchObject({ status: 'failed', error: `the assessor ${why}, so nothing in this slice was assessed` });
      expect(one.calls.some(c => c.label === 'refute:w977-one')).toBe(false);
      for (const x of ['a', 'b', 'c']) {
        const { result } = await run({ ...ARGS, two_assessors: 'w977-one' }, c => (c.label === `assess:w977-one:${x}` ? { ...FOUND, ...over } : plantedRun(c)));
        expect(result.slices[0]).toMatchObject({ status: 'failed', error: `an assessor of the three ${why}, so this slice was not assessed by all three` });
      }
    }
    const unsaid = await run({ ...ARGS, two_assessors: 'w977-one' }, c => (c.label === 'assess:w977-one:b' ? { ...FOUND, unlisted_findings: undefined } : plantedRun(c)));
    expect(unsaid.result.slices[0].unlisted_findings).toBeUndefined();
  });

  it('tells the assessors and the refuter never to write Arabic script', async () => {
    const { calls } = await run(ARGS, plantedRun);
    expect(new Set(calls.map(c => c.phase))).toEqual(new Set(['Assess', 'Refute']));
    for (const c of calls) expect(c.prompt).toContain('Never write Arabic script in anything you return');
  });
});

//  W2801 (V02, P13.1) - WHAT RAN: each role's opaque slot label, the model it was given (only where args.models names
//  one; otherwise null, sealed as "unknown"), and the sha256 of its prompt TEMPLATE, the same for a calibration and a
//  counted run of one script and configuration. No model id is typed here: the stand-in names are no provider's.
describe('the record names its agents by slot, never by a model it was not given (W2801)', () => {
  const ONE = 'w2801-stand-in-one';
  const TWO_M = 'w2801-stand-in-two';

  it('records a slot label, no model and the prompt template digest per role when no model is named', async () => {
    const { result } = await run(ARGS, plantedRun);
    expect(result.agents.map((a: { role: string; slot: string; model_reported: unknown }) => [a.role, a.slot, a.model_reported]))
      .toEqual([['assessor', 'assessor-slot-A', null], ['refuter', 'refuter-slot-B', null]]);
    for (const a of result.agents) expect(a.prompt_sha256).toMatch(/^[0-9a-f]{64}$/);
    expect(result.agents[0].prompt_sha256).not.toBe(result.agents[1].prompt_sha256);
  });

  it('gives each role the model named for it, and records it for the seal to key', async () => {
    const { result, calls } = await run({ ...ARGS, models: { assessor: ONE, refuter: TWO_M }, two_assessors: 'w977-one' }, plantedRun);
    expect(calls.filter(c => c.phase === 'Assess').every(c => c.model === ONE)).toBe(true);
    expect(calls.filter(c => c.phase === 'Refute').every(c => c.model === TWO_M)).toBe(true);
    expect(result.agents.map((a: { role: string; slot: string; model_reported: unknown }) => [a.role, a.slot, a.model_reported]))
      .toEqual([['assessor', 'assessor-slot-A', ONE], ['assessor_b', 'assessor-slot-C', ONE],
        ['assessor_c', 'assessor-slot-D', ONE], ['refuter', 'refuter-slot-B', TWO_M]]);
    const plain = await run(ARGS, plantedRun);
    expect(plain.calls.every(c => c.model === undefined)).toBe(true);
  });

  it('a calibration and a counted run of one configuration carry the same prompt digests; another configuration does not', async () => {
    const cal = await run(CAL_ARGS, plantedRun);
    const counted = await run({ ...ARGS, head: 'b'.repeat(40), date: '2026-12-20', base: 'http://127.0.0.1:8100' }, plantedRun);
    const digests = (r: { agents: { role: string; prompt_sha256: string }[] }) =>
      ['assessor', 'refuter'].map(role => r.agents.find(a => a.role === role)!.prompt_sha256);
    expect(digests(cal.result)).toEqual(digests(counted.result));
    const local = await run({ ...ARGS, configuration: 'local_model' }, plantedRun);
    expect(digests(local.result)[0]).not.toBe(digests(counted.result)[0]);
  });

  it('FU-2603: every finding is asked its severity on the Owner\'s one scale with why, and the refuter lowers it only with its reason', async () => {
    const { calls } = await run(ARGS, c => (c.label.startsWith('assess:')
      ? { ...FOUND, findings: [{ ...FOUND.findings[0], severity: 'high', why_this_severity: 'planted: a person acts on it' }] }
      : VERDICTS));
    const assess = calls.find(c => c.phase === 'Assess')!;
    const refute = calls.find(c => c.phase === 'Refute')!;
    const item = assess.schema.properties.findings.items;
    expect(item.properties.severity.enum).toEqual(['critical', 'high', 'medium', 'low']);
    expect(item.required).toEqual(expect.arrayContaining(['severity', 'why_this_severity']));
    expect(assess.prompt).toContain("SEVERITY — on the Owner's ONE scale (decision F1): critical, high, medium or low");
    expect(assess.prompt).toContain('Serious means critical or high. Give why_this_severity for EVERY finding');
    const verdict = refute.schema.properties.verdicts.items;
    expect(verdict.properties.corrected_severity.enum).toEqual(['critical', 'high', 'medium', 'low']);
    expect(verdict.required).toContain('corrected_severity');
    expect(verdict.properties.why_severity_changed).toEqual({ type: 'string' });
    expect(refute.prompt).toContain('severity=high why_this_severity="planted: a person acts on it"');
    expect(refute.prompt).toContain('You may LOWER a severity only with why_severity_changed');
  });

  it('refuses, before any agent runs, a model named for another role or one that is not a string', async () => {
    for (const models of [{ judge: ONE }, { assessor: 7 }, { refuter: '  ' }]) {
      let calls = 0;
      await expect(run({ ...ARGS, models }, () => { calls += 1; return FOUND; })).rejects.toThrow('args.models names a model for the assessor or the refuter only');
      expect(calls).toBe(0);
    }
  });
});
