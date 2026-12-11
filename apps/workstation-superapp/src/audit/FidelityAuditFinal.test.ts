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

type Call = { prompt: string; label: string; phase: string };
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
async function run(args: unknown, planted: Planted) {
  const calls: Call[] = [];
  const logs: string[] = [];
  const agent = async (prompt: string, opts: { label: string; phase: string }) => {
    const call = { prompt, label: opts.label, phase: opts.phase };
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
  const body = source.replace(/^export const meta = /m, 'const meta = ');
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
    expect(Object.keys(result).sort()).toEqual(['calibration', 'configuration', 'counted', 'date', 'instrument_digest',
                                                'measured_commit', 'slices']);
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
const OTHER = '2'.repeat(64);
const PASSING = { date: '2026-12-18', pass: 0, passed: true, instrument: { workflow: 'w', slices: 's', digest: DIGEST } };
const FALSE_FINDINGS = [0, 1, 2, 3, 4, 5].map(i => ({ section: `w1790 a planted false finding ${i}`, verdict: 'STUB', tier: 1,
  why_this_tier: 'planted', vision_claim: 'the claim', observed: `observed ${i}`, evidence: 'GET /api/v1/w977/one' }));
const LAUNCH = { kind: 'w2800-launch-check', sandbox: '/sandboxes/box', isolated: true, reasons: [] };
const CAL_ARGS = { ...ARGS, slices: { slices: [SLICES.slices[0]] },
  calibration: { pass: 0, slice: 'w977-one', false_findings: FALSE_FINDINGS }, launch: LAUNCH };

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
    const { result } = await run({ ...ARGS, counted: true, instrument: { digest: DIGEST },
      calibrations: [{ ...PASSING, instrument: { digest: OTHER } }, PASSING] }, plantedRun);
    expect(result).toMatchObject({ counted: true, calibration: null, instrument_digest: DIGEST });
    expect(result.slices.map((s: { status: string }) => s.status)).toEqual(['ok', 'ok', 'ok']);
  });

  it('a calibration run is never marked counted; its refuter sees the false findings after the assessor\'s, unmarked', async () => {
    const { result, calls } = await run(CAL_ARGS, plantedRun);
    expect(result).toMatchObject({ counted: false, calibration: 'pass 0' });
    const refute = calls.find(c => c.label === 'refute:w977-one')!;
    expect(refute.prompt).toContain('[0] A planted finding');
    expect(refute.prompt).toContain('[1] w1790 a planted false finding 0');
    expect(refute.prompt).toContain('[6] w1790 a planted false finding 5');
    expect(result.slices[0].false_findings_at).toEqual([1, 2, 3, 4, 5, 6]);
    for (const c of calls) expect(c.prompt).not.toMatch(/calibration|AUDIT_CALIBRATION|pass 0/);
    expect(calls[0].prompt).toContain('EVERY finding\'s `reason` is one of: page-says-what-route-does-not, hold-missing');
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

//  W1791 (M20) - TWO ASSESSORS on one slice: both lists kept, the refuter over the union, neither shown the other's
describe('two independent assessors on one slice (W1791, built in M20)', () => {
  const A_FOUND = { ...FOUND, findings: [{ ...FOUND.findings[0], section: 'w1791 found by a' }] };
  const B_FOUND = { ...FOUND, findings: [{ ...FOUND.findings[0], section: 'w1791 found by b' },
                                         { ...FOUND.findings[0], section: 'w1791 also by b' }] };
  const two: Planted = c => (c.label === 'assess:w977-one:a' ? A_FOUND : c.label === 'assess:w977-one:b' ? B_FOUND
    : c.label.startsWith('assess:') ? CLEAN : VERDICTS);

  it('gives the slice two assessors with the same prompt, neither holding the other\'s findings, and the refuter the union', async () => {
    const { result, calls } = await run({ ...ARGS, two_assessors: 'w977-one' }, two);
    const assess = calls.filter(c => c.phase === 'Assess').map(c => c.label);
    expect(assess).toEqual(['assess:w977-one:a', 'assess:w977-one:b', 'assess:w977-two', 'assess:w977-three']);
    const [a, b] = calls.filter(c => c.label.startsWith('assess:w977-one:'));
    expect(a.prompt).toBe(b.prompt);
    expect(a.prompt).not.toContain('w1791 found by');
    const refute = calls.find(c => c.label === 'refute:w977-one')!;
    for (const s of ['[0] w1791 found by a', '[1] w1791 found by b', '[2] w1791 also by b']) expect(refute.prompt).toContain(s);
    const one = result.slices[0];
    expect(one).toMatchObject({ two_assessors: true, status: 'ok' });
    expect(one.findings_a.map((f: { section: string }) => f.section)).toEqual(['w1791 found by a']);
    expect(one.findings_b.map((f: { section: string }) => f.section)).toEqual(['w1791 found by b', 'w1791 also by b']);
    expect(one.findings.map((f: { assessor: string }) => f.assessor)).toEqual(['a', 'b', 'b']);
    expect(result.slices[1].two_assessors).toBeUndefined();
  });

  it('refuses a two-assessor slice the run does not hold, and fails the slice when either assessor returns nothing', async () => {
    await expect(run({ ...ARGS, two_assessors: 'w977-none' }, two)).rejects.toThrow('which is not a slice of this run');
    const { result } = await run({ ...ARGS, two_assessors: 'w977-one' }, c => (c.label === 'assess:w977-one:b' ? null : two(c)));
    expect(result.slices[0]).toMatchObject({ status: 'failed',
      error: 'an assessor of the two returned nothing, so this slice was not assessed twice' });
  });
});
