// W1832 (merged round G14; P3.32) - the evaluation row of the Native AI page, rendered against the routes' own answers
// (NativeAI.fixture.json, as captured) with one made-up evaluation record added to the lifecycle's list, edited here
// and said: no local model is installed where the capture ran, so the captured list holds none. The row says the marker
// hits out of the probes, whether the control passed, the probe set's version and the record's basis (a hit is not
// correctness), as the record holds them, and nothing beyond behaviour.
import { render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from './NativeAI.fixture.json';
import saved from './NativeAI.saved.fixture.json';
import { NativeAI } from './NativeAI';

type Answer = { status: number; body: unknown };
const answers = { ...captured.answers, ...saved.answers } as Record<string, Answer>;
const reply = (a: Answer) => ({ ok: a.status < 400, status: a.status, statusText: '', json: async () => a.body });

const EVALUATION = {
  model: 'w1832-made-up-model', can_serve: true, score: 0.5, at: '2026-12-12T00:00:00Z', marker_hits: 2, probes_total: 3,
  control: { marker_absent: true }, probe_set: { version: '2', digest: 'w1832-made-up-digest' },
  basis: 'w1832 made up: a marker hit is not correctness',
};

describe('NativeAI: an evaluation is said as what it measured (P3.32)', () => {
  afterEach(() => { vi.restoreAllMocks(); vi.unstubAllGlobals(); });

  it('the evaluation row gives the marker hits, the control, the probe set version and the basis, as recorded', async () => {
    const lc = JSON.parse(JSON.stringify(answers['/api/v1/native-ai/lifecycle'])) as { status: number; body: { evaluations: unknown[] } };
    lc.body.evaluations = [EVALUATION];
    vi.stubGlobal('fetch', vi.fn(async (url: string, init?: { method?: string }) => {
      if ((init?.method ?? 'GET') !== 'GET') return reply({ status: 404, body: { detail: 'not sent here' } });
      const a = url === '/api/v1/native-ai/lifecycle' ? lc : answers[url];
      return a ? reply(a) : reply({ status: 404, body: { detail: `not served here: ${url}` } });
    }));
    render(<NativeAI />);
    await waitFor(() => expect(screen.getAllByTestId('lifecycle-evaluation')).toHaveLength(1));
    const row = screen.getByTestId('lifecycle-evaluation').textContent ?? '';
    expect(row).toContain('w1832-made-up-model · marker hits 2 of 3 · control passed · probe set v2');
    expect(row).toContain(EVALUATION.basis);
    expect(row).toContain(EVALUATION.at);
    expect(row).not.toMatch(/activation|weights?\b/i);   // the row is behaviour only (P3.32 clause 3)
  });
});
