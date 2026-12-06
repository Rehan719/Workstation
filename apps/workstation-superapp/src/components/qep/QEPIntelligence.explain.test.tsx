// W1976e (F06, part 5) - the Quran platform's intelligence layer: what each input of an SM-2 explanation did, as the
// engine's branch read it, rendered against the explanation route's own answers (QEPIntelligence.fixture.json, captured
// by w1072_capture.py: the panel's default inputs, which advance the schedule, and the same inputs with a failed recall,
// which reset it). Ledger v17 R1.2 (test_t1_r12): on a reset the interval and the repetitions are discarded, so their
// rows say "not used" and no weight; only the inputs the branch read show their contribution.
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { bodyDetail } from '../../lib/api';
import captured from './QEPIntelligence.fixture.json';
import QEPIntelligence from './QEPIntelligence';

type Answer = { status: number; body: unknown };
const REGISTRY = '/api/v1/qep/adaptation/registry';
const AUDIT = '/api/v1/qep/compliance/audit';
const XAI = '/api/v1/qep/xai/explanations?';
const asked = (inputs: Record<string, number>) => new URLSearchParams(Object.entries(inputs).map(([k, v]) => [k, String(v)])).toString();
const EXPLAINED: Record<string, Answer> = {
  [asked(captured.xai_ask)]: captured.xai,
  [asked(captured.xai_other_ask)]: captured.xai_other,
  [asked(captured.xai_out_of_range_ask)]: captured.xai_out_of_range,
};
const SEED = captured.registry.body.adaptations[0].pattern;

//  each route as it answered; each read of the registry or the audit takes the next answer in its list (the last one
//  stays), and each proposal the next in `weights`
function serve(plan: { registry?: Answer[]; audit?: Answer[]; weights?: Answer[]; adapt?: Answer } = {}) {
  const lists = {
    registry: [...(plan.registry ?? [captured.registry, captured.registry_after])],
    audit: [...(plan.audit ?? [captured.audit, captured.audit_after])],
    weights: [...(plan.weights ?? [captured.weights_proposed])],
  };
  const next = (list: Answer[]) => (list.length > 1 ? list.shift()! : list[0]);
  const sent: { url: string; body?: unknown }[] = [];
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
    sent.push({ url, body: init?.body ? JSON.parse(String(init.body)) : undefined });
    let a: Answer | undefined;
    if (url === REGISTRY) a = next(lists.registry);
    else if (url === AUDIT) a = next(lists.audit);
    else if (url.startsWith(XAI)) a = EXPLAINED[url.slice(XAI.length)];
    else if (url === '/api/v1/qep/recommendation/update') a = next(lists.weights);
    else if (url === '/api/v1/qep/adaptation/execute') a = plan.adapt ?? captured.blueprint;
    a = a ?? { status: 404, body: { detail: `not served here: ${url}` } };
    const body = a.body;
    return { ok: a.status < 400, status: a.status, statusText: '', json: async () => body } as unknown as Response;
  }));
  return sent;
}


const set = (label: string, value: string | number) => fireEvent.change(screen.getByLabelText(label), { target: { value: String(value) } });
const press = (name: string) => fireEvent.click(screen.getByRole('button', { name }));
type Row = { feature: string; value: number; rationale: string; used_by_engine: boolean; contribution: number };
//  what each row of the explanation says: the input and its value, the rationale, and the weight or "not used"
const rows = () => Array.from(screen.getByTestId('xai-explanations').children).map(r => Array.from(r.children).map(c => c.textContent));
const said = (b: { explanations: Row[] }) => b.explanations.map(c => [
  `${c.feature} = ${c.value}`, c.rationale, c.used_by_engine === false ? 'not used' : `+${c.contribution}`]);

describe('QEPIntelligence, an explanation\'s rows, rendered against the route\'s own answers', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('a reset says the inputs its branch discarded are not used, and shows a weight only for what it read', async () => {
    serve();
    render(<QEPIntelligence />);
    expect(captured.xai_other_ask.last_quality).toBe(1);
    set('last_quality', captured.xai_other_ask.last_quality);
    press('Explain');
    const b = captured.xai_other.body as { decision: string; explanations: Row[] };
    expect(b.decision).toBe('reset');
    await waitFor(() => expect(rows()).toEqual(said(b)));
    const byFeature = Object.fromEntries(rows().map(r => [String(r[0]).split(' = ')[0], r]));
    expect(byFeature.interval_days[2]).toBe('not used');
    expect(byFeature.interval_days[1]).toContain('was discarded');
    expect(byFeature.repetition[2]).toBe('not used');
    expect(rows().filter(r => r[2] !== 'not used').map(r => String(r[0]).split(' = ')[0])).toEqual(['last_quality']);
  });

  it('an advance shows each input\'s weight, the interval anchoring the next step', async () => {
    serve();
    render(<QEPIntelligence />);
    press('Explain');
    const b = captured.xai.body as { decision: string; explanations: Row[] };
    expect(b.decision).toBe('advance');
    await waitFor(() => expect(rows()).toEqual(said(b)));
    expect(rows().some(r => r[2] === 'not used')).toBe(false);
    expect(rows().find(r => String(r[0]).startsWith('interval_days'))![1]).toContain('anchors the next spacing step');
  });
});
