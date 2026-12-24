// W1675b (P4.2, the testers' row; built in M05) — the persona pass's workflow script, driven with planted agents.
//
// scripts/workflows/persona_pass.js runs twenty AI tester agents (eleven until G103) through the Workflow tool, one per role. Nothing in CI
// can run its agents, so this runs the script itself with planted ones, the way the Workflow runtime runs it (its body
// in an async context, with agent, pipeline and log), as FidelityAuditFinal.test.ts does for the final audit: what it
// refuses before any agent runs, what each persona is told, and the record it returns, which W1676's findings read.
import { describe, expect, it } from 'vitest';

import source from '../../../../scripts/workflows/persona_pass.js?raw';

type Call = { prompt: string; label: string; phase: string };
type Planted = (call: Call) => unknown;

const HEAD = 'b'.repeat(40);
const IDS = ['teacher', 'adult-learner', 'child-learner', 'scholar', 'enterprise-participant', 'science-reviewer',
  'law-reviewer', 'care-reviewer', 'employment-reviewer', 'enterprise-founder', 'funder',
  'owner-administrator', 'developer', 'deployment-operations', 'commercial', 'prospective-customer', 'parent-guardian',
  'disabled-user', 'misuse-tester', 'support-moderation'];
const SANDBOX_ONLY = ['child-learner', 'owner-administrator', 'deployment-operations', 'parent-guardian', 'misuse-tester',
  'support-moderation'];
const persona = (id: string, i: number) => ({
  id, label: `Label ${id}`, stands_for: `stands for ${id}`, main_task: `the main task of ${id}`,
  areas: [['area', `/${id}`]], never: [`never line of ${id}`], questions: [],
  identity: { handle: `ai-tester-${id}`, display_name: `AI tester (${id})`, background: 'made up.' },
  task: { id: `${id}-main-task`, digest: 'd'.repeat(64) }, brief_digest: String(i).repeat(64).slice(0, 64),
  run: `run-${String(i).padStart(16, '0')}`, act: `python scripts/tester_act.py --root /sandbox --persona ${id}`,
});
const PERSONAS = { base: 'http://127.0.0.1:8123', root: '/sandbox', configuration: 'stand-in', pass: 1, sandbox: true,
  personas: IDS.map(persona) };
const ARGS = { base: 'http://127.0.0.1:8123', head: HEAD, date: '2026-12-01', pass: 1, configuration: 'stand-in',
  root: '/sandbox', personas: PERSONAS };

const ACTED = {
  main_task: { done: true, why: 'planted', steps: [1, 2] },
  observations: [
    { title: 'a planted finding', where: '/law', expected: 'x', happened: 'y', steps: [2], reason: 'wrong-figure',
      evidence: [{ step: 2, field: 'total', value: 3 }], suspected: 'money-wrong' },
    { title: 'a finding without evidence', where: '/law', expected: 'x', happened: 'y', steps: [3], reason: 'other',
      evidence: [] },
  ],
  feedback_ids: ['0123456789ab'], surfaces_exercised: { routes: ['GET /api/v1/law/tools'], pages: [] },
  hit_the_cap: false, unlisted: 0, residue: [],
};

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

describe('the persona pass\'s workflow, driven with planted agents (W1675b)', () => {
  it('declares its one phase and its name', () => {
    expect(source).toContain("name: 'persona-pass'");
    expect(source).toContain("phases: [{ title: 'Act' }]");
  });

  it('refuses, before any agent runs, a run without its commit, date, pass, configuration, sandbox or twenty roles', async () => {
    const bad: [Record<string, unknown>, string][] = [
      [{ ...ARGS, head: 'abc' }, 'needs args.head'],
      [{ ...ARGS, date: undefined }, 'needs args.date'],
      [{ ...ARGS, pass: -1 }, 'needs args.pass'],
      [{ ...ARGS, configuration: 'cloud' }, 'needs args.configuration'],
      [{ ...ARGS, base: 'https://example.com' }, 'loopback address'],
      [{ ...ARGS, personas: { ...PERSONAS, sandbox: false } }, 'tester sandbox only'],
      [{ ...ARGS, personas: { ...PERSONAS, personas: PERSONAS.personas.filter(p => p.id !== 'child-learner') } },
        'exactly the twenty tester roles'],
    ];
    for (const [args, said] of bad) {
      let calls = 0;
      await expect(run(args, () => { calls += 1; return ACTED; })).rejects.toThrow(said);
      expect(calls).toBe(0);
    }
  });

  it('gives each persona one agent, told to carry out its task spec first, the planted-faults sentence, the evidence rule and the never list', async () => {
    const { calls } = await run(ARGS, () => ACTED);
    expect(calls.map(c => c.label)).toEqual(IDS.map(id => `act:${id}`));
    expect(calls.map(c => c.label)).toContain('act:child-learner');
    for (const c of calls) {
      for (const s of ['FIRST, CARRY OUT YOUR ROLE\'S TASK SPEC',
        'Some runs carry made-up faults planted to measure testers; report what you find the same way in every run.',
        'EVERY FINDING CITES ITS EVIDENCE', 'never type, compose or translate Arabic', 'never move money',
        'YOUR FEEDBACK IS AI-SIMULATED', 'THE PAGE MAP IS SOURCE FILES, NOT A RENDERED PAGE', 'ACT ONLY THROUGH tester_act.py',
        HEAD, 'pass 1']) expect(c.prompt).toContain(s);
      expect(c.prompt).not.toMatch(/TESTER_CALIBRATION|TP\d\d|calibration set/);
    }
    expect(calls[0].prompt).toContain('never line of teacher');
    expect(calls[0].prompt).toContain('run-0000000000000000');
  });

  it('returns the record the findings read, marking an observation without evidence', async () => {
    const { result, logs } = await run(ARGS, () => ACTED);
    expect(Object.keys(result).sort()).toEqual(['blindness', 'configuration', 'date', 'head', 'pass', 'personas']);
    expect(result.personas.map((p: { persona: string }) => p.persona)).toEqual(IDS);
    const first = result.personas[0];
    expect(first).toMatchObject({ status: 'ok', run: 'run-0000000000000000', brief_digest: PERSONAS.personas[0].brief_digest });
    expect(first.observations[0]).toMatchObject({ evidenced: true, reason: 'wrong-figure' });
    expect(first.observations[1]).toMatchObject({ evidenced: false, marked: 'no evidence' });
    expect(logs).toEqual(['all 20 persona(s) returned, pass 1, stand-in; what counts is decided on replay']);
  });

  it('a persona that returns nothing, or whose stage throws, is recorded failed with the reason, never as clean', async () => {
    const { result, logs } = await run(ARGS, c => {
      if (c.label === 'act:scholar') return null;
      if (c.label === 'act:funder') throw new Error('planted: the agent died');
      return ACTED;
    });
    const by = Object.fromEntries(result.personas.map((p: { persona: string }) => [p.persona, p]));
    expect(by.scholar).toMatchObject({ status: 'failed', observations: [],
      error: 'the persona returned nothing, so nothing it did is recorded as clean' });
    expect(by.funder).toMatchObject({ status: 'failed', error: 'the persona was dropped before it finished: a stage threw' });
    expect(logs[0]).toContain('2 of 20 persona(s) did not complete (scholar, funder)');
  });
});

//  W1676b (M20) - THE LIVE MODE: the fourteen live personas (G103; ten before it) on the live site's https base, never the child learner, the live site's
//  words in every prompt; the sandbox mode as before
const LIVE_IDS = IDS.filter(id => !SANDBOX_ONLY.includes(id));
const LIVE_PERSONAS = { base: 'https://example.com', configuration: 'live', live: true, sandbox: false,
  personas: LIVE_IDS.map(persona) };
//  W2800 review 2 (FU-2433) - the testers' pass 0 and every recalibration run only on launch-check's isolated verdict
//  on their root, taken in the agents' account; their prompts name no commit id
const LAUNCH = { kind: 'w2800-launch-check', sandbox: '/sandbox', isolated: true, reasons: [] };
const CAL = { ...ARGS, pass: 0, personas: { ...PERSONAS, pass: 0, calibration: true }, launch: LAUNCH };

describe('the calibration pass hides its answer key (W2800 review 2)', () => {
  it('refuses pass 0 and a recalibration, before any agent runs, without an isolated verdict on its root', async () => {
    const bad = [{ ...CAL, launch: undefined }, { ...CAL, launch: { ...LAUNCH, isolated: false } },
      { ...CAL, launch: { ...LAUNCH, kind: 'other' } }, { ...CAL, launch: { ...LAUNCH, sandbox: '/elsewhere' } },
      { ...ARGS, personas: { ...PERSONAS, calibration: true } }];
    for (const args of bad) {
      let calls = 0;
      await expect(run(args, () => { calls += 1; return ACTED; })).rejects.toThrow('without launch-check\'s isolated verdict');
      expect(calls).toBe(0);
    }
  });

  it('runs a calibration pass on an isolated verdict, and its prompts name no commit id', async () => {
    const { result, calls } = await run(CAL, () => ACTED);
    expect(result).toMatchObject({ head: HEAD, calibration: true, isolated: true });
    for (const c of calls) expect(c.prompt).not.toContain(HEAD.slice(0, 7));
    const plain = await run(ARGS, () => ACTED);
    expect(plain.calls[0].prompt).toContain(`commit ${HEAD}`);
  });
});

const LIVE_ARGS = { base: 'https://example.com', head: HEAD, date: '2027-01-04', pass: 0, configuration: 'live',
  root: '/live-run', personas: LIVE_PERSONAS, live: true };

describe('the persona pass\'s live mode (W1676b, built in M20)', () => {
  it('runs the fourteen live personas, each told it is on the live site and to touch nothing that is not its own', async () => {
    const { result, calls } = await run(LIVE_ARGS, () => ACTED);
    expect(calls.map(c => c.label)).toEqual(LIVE_IDS.map(id => `act:${id}`));
    for (const id of SANDBOX_ONLY) expect(calls.map(c => c.label)).not.toContain(`act:${id}`);
    for (const c of calls) {
      for (const s of ['THIS IS THE LIVE SITE at https://example.com', 'Touch nothing that is not your own account\'s',
        'never send a record id your own answers did not give you', 'at most\n8 model-served answers',
        'act on the live site as your own synthetic account only', 'YOUR FEEDBACK IS AI-SIMULATED']) expect(c.prompt).toContain(s);
      expect(c.prompt).not.toContain('THIS IS A SANDBOX');
    }
    expect(result.live).toBe(true);
    expect(result.personas.map((p: { persona: string }) => p.persona)).toEqual(LIVE_IDS);
  });

  it('refuses, before any agent runs, the child learner, a loopback or http base, a sandbox personas JSON or a sandbox-only role', async () => {
    const bad: [Record<string, unknown>, string][] = [
      [{ ...LIVE_ARGS, personas: { ...LIVE_PERSONAS, personas: IDS.map(persona) } }, 'never runs the child learner'],
      [{ ...LIVE_ARGS, personas: { ...LIVE_PERSONAS, personas: [...LIVE_IDS.map(persona), persona('child-learner', 2)] } },
        'never runs the child learner'],
      [{ ...LIVE_ARGS, base: 'http://example.com' }, 'https address (never loopback)'],
      [{ ...LIVE_ARGS, base: 'https://127.0.0.1' }, 'https address (never loopback)'],
      [{ ...LIVE_ARGS, base: 'https://localhost' }, 'https address (never loopback)'],
      [{ ...LIVE_ARGS, configuration: 'stand-in' }, 'needs args.configuration live'],
      [{ ...LIVE_ARGS, personas: { ...LIVE_PERSONAS, live: false } }, 'says live true'],
      [{ ...LIVE_ARGS, personas: { ...LIVE_PERSONAS, sandbox: true } }, 'says live true'],
      [{ ...LIVE_ARGS, personas: { ...LIVE_PERSONAS, personas: LIVE_IDS.slice(1).map(persona) } }, 'exactly the live roles in order'],
      ...SANDBOX_ONLY.filter(id => id !== 'child-learner').map((id): [Record<string, unknown>, string] =>
        [{ ...LIVE_ARGS, personas: { ...LIVE_PERSONAS, personas: [...LIVE_IDS.map(persona), persona(id, 3)] } },
          'never runs a sandbox-only role']),
      [{ ...ARGS, base: 'https://example.com' }, 'loopback address'],
      [{ ...ARGS, personas: LIVE_PERSONAS }, 'tester sandbox only'],
    ];
    for (const [args, said] of bad) {
      let calls = 0;
      await expect(run(args, () => { calls += 1; return ACTED; })).rejects.toThrow(said);
      expect(calls).toBe(0);
    }
  });
});
