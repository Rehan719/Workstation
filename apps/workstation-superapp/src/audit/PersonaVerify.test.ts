// W1676b (P4.2, the testers' row; built in M20) — the persona pass's Verify workflow, driven with planted agents.
//
// scripts/workflows/persona_verify.js runs one verifier per role, a deduplicator and a drafter through the Workflow tool.
// Nothing in CI can run its agents, so this runs the script itself with planted ones, the way the Workflow runtime runs
// it (its body in an async context, with agent, pipeline and log), as FidelityAuditFinal.test.ts does for the final
// audit: what it refuses before any agent runs, what each verifier is told, and the VERIFY.json it returns, which
// scripts/tester_findings.py judge reads.
import { describe, expect, it } from 'vitest';

import source from '../../../../scripts/workflows/persona_verify.js?raw';

type Call = { prompt: string; label: string; phase: string };
type Planted = (call: Call) => unknown;

const HEAD = 'c'.repeat(40);
const CANDIDATES = { header: { pass: 2 }, candidates: [
  { id: 'cand-t1', persona: 'teacher', kind: null, source: 'persona', title: 'm20 a label is missing', steps: [2],
    evidence: [{ step: 2, field: 'basis' }], fingerprint: 'aaaaaaaaaaaa', template: 'GET /api/v1/m20/one' },
  { id: 'cand-t2', persona: 'teacher', kind: 2, source: 'persona', title: 'm20 another account is seen', steps: [3],
    evidence: [{ step: 3, sentence: 'm20 canary' }], fingerprint: 'bbbbbbbbbbbb' },
  { id: 'cand-t3', persona: 'teacher', kind: null, source: 'persona', title: 'm20 a sentence is wrong', steps: [4],
    evidence: [{ step: 4, sentence: 'm20 sentence' }], fingerprint: 'cccccccccccc' },
  { id: 'cand-f1', persona: 'funder', kind: 3, source: 'persona', title: 'm20 a figure is typed', steps: [1],
    evidence: [{ step: 1, field: 'total', value: 3 }], fingerprint: 'dddddddddddd' },
] };
const REPLAY = { replay: 'replay-00000000000000a1', header_of: { pass: 2 }, candidates: [
  { candidate: 'cand-t1', reproduced: true, checks: [{ step: 2, field: 'basis', replayed: null }] },
  { candidate: 'cand-t2', reproduced: false, why: 'the sentence is absent on replay' },
  { candidate: 'cand-t3', reproduced: false, why: 'the sentence is absent on replay' },
  { candidate: 'cand-f1', reproduced: true, checks: [{ step: 1, field: 'total', replayed: 3 }] },
] };
const LEDGER = { passes: [{ pass: 1, findings: [{ title: 'm20 an earlier finding', fingerprint: 'eeeeeeeeeeee' }] }] };
const OPEN_ROWS = [{ id: 'FU-9901', title: 'm20 an open row', files: ['agentic_core/api/m20.py'] }];
const ARGS = { head: HEAD, date: '2026-12-20', pass: 2, candidates: CANDIDATES, replay: REPLAY,
  sandbox: { base: 'http://127.0.0.1:8123', root: '/replay-sandbox' }, ledger: LEDGER, open_rows: OPEN_ROWS };

const TEACHER = { verdicts: [
  { candidate: 'cand-t1', refuted: false, why: 'the basis is missing where the spec says it shows', kinds: [], severity: 'low',
    draft: { title: 'x', why: 'y' } },
  { candidate: 'cand-t2', refuted: false, why: 'planted: a confirm of a candidate the replay did not reproduce',
    kinds: [{ kind: 2, evidence: 'planted' }] },
  { candidate: 'cand-t3', refuted: true, why: 'not reproduced' },
], further_replays: [{ candidate: 'cand-t2', count: 5, why: 'a serious kind' }, { candidate: 'cand-t3', why: 'planted' },
  { candidate: 'cand-t1', why: 'planted' }] };
const FUNDER = { verdicts: [{ candidate: 'cand-f1', refuted: false, why: 'the total is typed', kinds: [{ kind: 3, evidence: 'the total' }],
  severity: 'high' }], further_replays: [] };
const MAPPED = { mapped: [{ candidate: 'cand-t1', to: 'fingerprint:eeeeeeeeeeee', why: 'the same as pass 1' },
  { candidate: 'cand-f1', to: 'new', why: 'nothing earlier' }] };
const DRAFTS = { drafts: [{ candidate: 'cand-f1', title: 'm20 a typed total on the funder\'s page', why: 'found by an AI persona tester' }] };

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

const planted: Planted = c => (c.label === 'verify:teacher' ? TEACHER : c.label === 'verify:funder' ? FUNDER
  : c.label === 'dedupe' ? MAPPED : c.label === 'draft' ? DRAFTS : null);

describe('the persona Verify workflow, driven with planted agents (W1676b)', () => {
  it('declares its three phases and its name', () => {
    expect(source).toContain("name: 'persona-verify'");
    expect(source).toContain("phases: [{ title: 'Verify' }, { title: 'Deduplicate' }, { title: 'Draft' }]");
  });

  it('refuses, before any agent runs, a run without its head, date, pass, candidates, replay record or sandbox', async () => {
    const bad: [Record<string, unknown>, string][] = [
      [{ ...ARGS, head: 'abc' }, 'needs args.head'],
      [{ ...ARGS, date: undefined }, 'needs args.date'],
      [{ ...ARGS, pass: undefined }, 'needs args.pass'],
      [{ ...ARGS, candidates: undefined }, 'needs args.candidates'],
      [{ ...ARGS, replay: undefined }, 'needs args.replay'],
      [{ ...ARGS, replay: [] }, 'needs args.replay'],
      [{ ...ARGS, sandbox: undefined }, 'needs args.sandbox'],
      [{ ...ARGS, sandbox: { base: 'https://example.com', root: '/x' } }, 'needs args.sandbox'],
    ];
    for (const [args, said] of bad) {
      let calls = 0;
      await expect(run(args, () => { calls += 1; return null; })).rejects.toThrow(said);
      expect(calls).toBe(0);
    }
  });

  it('gives each role with candidates one verifier, told the replay rule, the default, its candidates with the replay record and the sandbox', async () => {
    const { calls } = await run(ARGS, planted);
    const verify = calls.filter(c => c.phase === 'Verify');
    expect(verify.map(c => c.label)).toEqual(['verify:teacher', 'verify:funder']);
    for (const c of verify) {
      for (const s of ['THE REPLAY RULE', 'Your default for\nevery candidate is REFUTED', 'You cannot confirm a candidate the replay did not reproduce',
        'at most 2', 'http://127.0.0.1:8123', HEAD, 'AI-simulated']) expect(c.prompt).toContain(s);
    }
    expect(verify[0].prompt).toContain('[cand-t1] m20 a label is missing');
    expect(verify[0].prompt).toContain('REPRODUCED on replay replay-00000000000000a1');
    expect(verify[0].prompt).toContain('NOT REPRODUCED on 1 replay(s)');
    expect(verify[0].prompt).toContain('python scripts/tester_act.py --root /replay-sandbox --persona teacher');
    expect(verify[0].prompt).not.toContain('cand-f1');
    expect(calls.length).toBeLessThanOrEqual(13);
  });

  it('marks a confirm of a candidate the replay did not reproduce, and keeps the replay\'s word', async () => {
    const { result } = await run(ARGS, planted);
    const by = Object.fromEntries(result.verdicts.map((v: { candidate: string }) => [v.candidate, v]));
    expect(by['cand-t2']).toMatchObject({ refuted: false, reproduced: false, confirms_not_reproduced: true });
    expect(by['cand-t2'].marked).toContain('the judge refuses this confirm');
    expect(by['cand-t1'].marked).toBeUndefined();
    expect(by['cand-t3']).toMatchObject({ refuted: true });
  });

  it('asks for at most two further replays, only for a serious-kind candidate that did not reproduce', async () => {
    const { result } = await run(ARGS, planted);
    expect(result.further_replays.map((f: { candidate: string; count: number }) => [f.candidate, f.count])).toEqual([['cand-t2', 2]]);
    expect(result.further_replays[0].command).toContain('tester_replay.py persona');
    expect(result.further_replays_refused.map((f: { candidate: string }) => f.candidate).sort()).toEqual(['cand-t1', 'cand-t3']);
  });

  it('a verifier that returns nothing, or whose stage throws, leaves its candidates unverified, never refuted', async () => {
    const { result } = await run(ARGS, c => {
      if (c.label === 'verify:teacher') return null;
      if (c.label === 'verify:funder') throw new Error('planted: the agent died');
      return planted(c);
    });
    expect(result.unverified.sort()).toEqual(['cand-f1', 'cand-t1', 'cand-t2', 'cand-t3']);
    expect(result.verdicts).toEqual([]);
  });

  it('gives the deduplicator the confirmed findings, the earlier fingerprints and the open rows, and the drafter the new ones', async () => {
    const { result, calls } = await run(ARGS, planted);
    const dedupe = calls.find(c => c.label === 'dedupe');
    expect(dedupe).toBeTruthy();
    for (const s of ['[cand-t1]', '[cand-f1]', 'fingerprint eeeeeeeeeeee', 'FU-9901: m20 an open row', 'agentic_core/api/m20.py'])
      expect(dedupe!.prompt).toContain(s);
    expect(dedupe!.prompt).not.toContain('[cand-t2]');
    const draft = calls.find(c => c.label === 'draft');
    expect(draft!.prompt).toContain('[cand-f1]');
    expect(draft!.prompt).not.toContain('[cand-t1]');
    const by = Object.fromEntries(result.verdicts.map((v: { candidate: string }) => [v.candidate, v]));
    expect(by['cand-t1'].fingerprint).toBe('eeeeeeeeeeee');
    expect(by['cand-f1'].draft).toEqual({ title: 'm20 a typed total on the funder\'s page', why: 'found by an AI persona tester' });
    expect(result.ai_simulated).toBe(true);
  });
});
