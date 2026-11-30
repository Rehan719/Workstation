// W1762 (P3.30) — the Learning Loop says what it shows in the server's words, and draws a composition run that started
// and did not finish: its process ended before it returned, so it has no outcome, and the page says so rather than
// claiming the outcomes of every run. Mounted against the summary the operations route gave after such a run
// (OperationalExcellence.notfinished.fixture.json, captured by scripts/round_tools/captures/w1762_capture.py on a fresh
// store), and the other reads from OperationalExcellence.fixture.json (W986's capture).
import { render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from './OperationalExcellence.fixture.json';
import notFinished from './OperationalExcellence.notfinished.fixture.json';
import { OperationalExcellence } from './OperationalExcellence';

const URL = {
  rankings: '/api/v1/operations/rankings', outcomes: '/api/v1/operations/outcomes?limit=40',
  models: '/api/v1/operations/model-health', failures: '/api/v1/operations/failures?limit=20',
};

function serve() {
  const base: Record<string, unknown> = {
    '/api/v1/operations/summary': notFinished.summary,
    ...Object.fromEntries((Object.keys(URL) as (keyof typeof URL)[]).map(k => [URL[k], (captured as any)[k]])),
  };
  vi.stubGlobal('fetch', vi.fn(async (url: string) => (url in base
    ? { ok: true, status: 200, statusText: '', json: async () => base[url] }
    : { ok: false, status: 404, statusText: '', json: async () => ({ detail: `not served in this test: ${url}` }) })));
}

describe('the Learning Loop says what it shows and a run that did not finish (W1762)', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('the sentence of what it shows is the server\'s, and no page sentence claims every run', async () => {
    serve();
    render(<OperationalExcellence />);
    await waitFor(() => expect(screen.getByTestId('ops-shows').textContent).toBe(notFinished.summary.shows));
    expect(screen.queryByText(/outcomes of every run/)).toBeNull();
  });

  it('a composition run that started and did not finish is drawn with its state', async () => {
    serve();
    render(<OperationalExcellence />);
    const nf = notFinished.summary.not_finished;
    expect(nf.count).toBe(1);
    await waitFor(() => expect(screen.getByTestId('ops-not-finished-said').textContent).toBe(`${nf.said}.`));
    const run = nf.runs[0];
    expect(screen.getByTestId('ops-not-finished-run').textContent).toBe(
      `${run.name} (${run.run_id}), started ${run.started_at}: ${run.state}.`);
    expect(run.state).toBe(notFinished.runs.runs[0].state_said);
  });
});
