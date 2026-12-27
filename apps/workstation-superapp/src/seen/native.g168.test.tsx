// G168 (FU-3445, FU-2171) - WHAT THE NATIVE AI PAGE SAYS A PERSON ACTS ON: a model that is no longer what was promoted, a
// budget that holds, a gate that refused, a baseline reply not shown, and each list that could not be read.
// NativeAI.tsx rendered against its routes' kept answers (NativeAI.fixture.json and NativeAI.saved.fixture.json, captured
// from the routes), with the one field under test changed where a state could not be captured without a model.
import { act, fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { setTechnicalDetails } from '../components/TechnicalDetails';
import { NativeAI } from '../pages/developers/NativeAI';
import captured from '../pages/developers/NativeAI.fixture.json';
import saved from '../pages/developers/NativeAI.saved.fixture.json';
import { type Table, UNREAD, WHY, ok, serve } from './__tests__/answers';

const kept: Record<string, any> = { ...captured.answers, ...saved.answers };
const reads: Table = Object.fromEntries(Object.entries(kept).map(([k, a]) => [`GET ${k}`, a]));
const body = (url: string) => kept[url].body;
const BASELINE = '/api/v1/native-ai/baseline?limit=6';

describe('G168 the Native AI page says what does not hold, what refused and what could not be read', () => {
  afterEach(() => { vi.unstubAllGlobals(); act(() => { setTechnicalDetails(false); }); });

  it('G168 the budget, its use, and a promoted model that is no longer the one promoted', async () => {
    const h = body('/api/v1/native-ai/homeostasis');
    const l = body('/api/v1/native-ai/lifecycle');
    serve({ ...reads, 'GET /api/v1/native-ai/lifecycle': ok({ ...l, effective_default: 'made-up-model',
      promoted_default_state: { promoted: 'made-up-model', holds: false, basis: 'made-up: its build changed after the promotion' } }) });
    act(() => { setTechnicalDetails(true); });
    render(<NativeAI />);
    await waitFor(() => expect(screen.getByTestId('homeo-work-budget').textContent).toBe(`Work budget: ${h.work_budget.basis}`));
    await waitFor(() => expect(screen.getByTestId('native-work-budget-left').textContent).toBe(
      `work budget left: ${Math.round(h.organism.energy_ratio * 100)}% · read by nothing while the budget is off`));
    await waitFor(() => expect(screen.getByTestId('promoted-default-not-held').textContent).toBe(
      'Promoted made-up-model: made-up: its build changed after the promotion'));
  });

  it('G168 the installed models, the candidates, the evidence levels and the baseline each say why they were not read', async () => {
    //  one part of the captured answer is varied here, with a made-up value
    serve({ ...reads, ...Object.fromEntries(['/api/v1/native-ai/lifecycle/installed', '/api/v1/native-ai/lifecycle/candidates',
      '/api/v1/native-ai/evidence-levels', BASELINE].map(u => [`GET ${u}`, UNREAD])) });
    render(<NativeAI />);
    await waitFor(() => expect(screen.getByTestId('installed-models-error').textContent).toContain(WHY));
    await waitFor(() => expect(screen.getByTestId('model-candidates-error').textContent).toContain(WHY));
    await waitFor(() => expect(screen.getByTestId('evidence-levels-error').textContent).toContain(WHY));
    await waitFor(() => expect(screen.getByTestId('baseline-error').textContent).toContain(WHY));
  });

  it('G168 a baseline reply not shown says why, and a run the gate refused wears the refusal', async () => {
    const b = body(BASELINE);
    const [run, ...more] = b.runs;
    const cases = run.cases.map((c: any, i: number) => (i ? c : { ...c, reply_withheld: 'made-up: a held-out reply is not shown', reply_excerpt: null }));
    serve({ ...reads, [`GET ${BASELINE}`]: ok({ ...b, runs: [{ ...run, cases }, ...more] }),
      'POST /api/v1/native-ai/swarm': ok({ agent: 'made-up', stages: 0, trace: [], final: '', any_external: false,
        governance_checkpoint: { pre_allowed: false, recorded: false, refused_reason: 'made-up refusal' } }) });
    act(() => { setTechnicalDetails(true); });
    render(<NativeAI />);
    fireEvent.click((await screen.findAllByText('read the replies'))[0]);
    await waitFor(() => expect(screen.getByTestId('baseline-reply-withheld').textContent).toBe('made-up: a held-out reply is not shown'));
    fireEvent.click(await screen.findByRole('button', { name: /Run quick swarm/ }));
    const gate = await screen.findByTestId('governance-checkpoint');
    expect(gate.textContent).toBe('gate: refused · NOT recorded');
    expect(gate.getAttribute('title')).toBe('made-up refusal');
  });
});
