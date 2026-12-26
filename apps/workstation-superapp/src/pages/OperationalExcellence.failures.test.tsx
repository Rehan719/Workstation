// W1976e (F06, part 5) - the Learning Loop page's recorded failures in each of the failures route's three states
// (W583, P3.25), rendered against the operations routes' own answers: an empty record and three made-up runs with no
// failure (OperationalExcellence.fixture.json, captured by w986_capture.py), and a record holding one failure a real
// route met (OperationalExcellence.failed.fixture.json, captured by w1976e_ops_capture.py: the model-health route broken
// in the capture's own process, as test_w583_ breaks it, so the handler answered 500 and recorded the failure).
import { render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from './OperationalExcellence.fixture.json';
import failed from './OperationalExcellence.failed.fixture.json';
import { OperationalExcellence } from './OperationalExcellence';

const URL = {
  summary: '/api/v1/operations/summary', rankings: '/api/v1/operations/rankings',
  outcomes: '/api/v1/operations/outcomes?limit=40', models: '/api/v1/operations/model-health',
  failures: '/api/v1/operations/failures?limit=20',
};
type Key = keyof typeof URL;

function serve(answers: Record<Key, unknown>) {
  vi.stubGlobal('fetch', vi.fn(async (url: string) => {
    const k = (Object.keys(URL) as Key[]).find(x => URL[x] === url);
    if (!k) return { ok: false, status: 404, statusText: '', json: async () => ({ detail: `not served in this test: ${url}` }) };
    return { ok: true, status: 200, statusText: '', json: async () => answers[k] };
  }));
}
const flat = (s: string | null | undefined) => (s ?? '').replace(/\s+/g, ' ').trim();

describe('OperationalExcellence (the Learning Loop), the recorded failures in each state the route answers', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('an empty ledger says nothing has been recorded at all, which is not a statement that nothing failed', async () => {
    serve({ summary: captured.summary_empty, rankings: captured.rankings_empty, outcomes: captured.outcomes_empty,
            models: captured.models_empty, failures: captured.failures_empty });
    render(<OperationalExcellence />);
    expect(captured.failures_empty.state).toBe('nothing_recorded_at_all');
    await waitFor(() => expect(flat(screen.getByTestId('ops-failures-nothing-recorded').textContent)).toBe(
      `Nothing has been recorded at all — the outcome ledger is empty, so this is NOT a statement that nothing has failed. ${captured.failures_empty.basis}`));
  });

  it('a ledger with runs and no failure says recording works and nothing reached the handler, from when', async () => {
    serve({ summary: captured.summary, rankings: captured.rankings, outcomes: captured.outcomes,
            models: captured.models, failures: captured.failures });
    render(<OperationalExcellence />);
    const f = captured.failures;
    expect(f.state).toBe('none_recorded');
    await waitFor(() => expect(flat(screen.getByTestId('ops-failures-none').textContent)).toBe(
      `No failure recorded across ${f.ledger_rows} outcome row(s) — recording is working and nothing reached the handler, `
      + `with the record starting ${f.recording_since}. ${f.basis}`));
  });

  it('a failure a route met is listed with its route, its class and when, and says its cause is not established', async () => {
    serve(failed as unknown as Record<Key, unknown>);
    render(<OperationalExcellence />);
    const f = failed.failures.failures[0];
    expect([failed.failures.state, f.cause_established]).toEqual(['failures_recorded', false]);
    await waitFor(() => expect(screen.getByTestId('ops-failure-no-cause').textContent?.trim()).toBe('cause not established'));
    const row = screen.getByTestId('ops-failure-no-cause').closest('div')!;
    expect(row.textContent).toContain(`${f.method} ${f.route}`);
    expect(row.textContent).toContain(f.failure_class);
    expect(row.parentElement?.textContent).toContain(f.basis);
    expect(screen.queryByTestId('ops-failures-none')).toBeNull();
    //  G168 (FU-3445)
    await waitFor(() => expect(screen.getByTestId('ops-not-finished').textContent).toContain('no composition run that started is left unfinished.'));
  });
});
