// W1976f (F06, part 6) - the Learning Loop's record says what its rows are, rendered against the operations routes'
// own answers (OperationalExcellence.history.fixture.json, captured by w1976f_ops_capture.py: three made-up runs
// recorded through the platform's own writer, one of them dated before the suite's isolation by an edit of that row in
// the capture's own store, said here; one made-up row sent through POST /operations/record, a caller's claim; a
// made-up model's two failed attempts with the baseline store written torn). How many rows predate the isolation is
// the server's sentence (W855); the caller's row is marked as the caller's (W672); and the model's rate says it may read
// worse than the truth, with why (W577).
import { render, screen, waitFor, within } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from './OperationalExcellence.history.fixture.json';
import { OperationalExcellence } from './OperationalExcellence';

const URL: Record<string, string> = {
  summary: '/api/v1/operations/summary', rankings: '/api/v1/operations/rankings',
  outcomes: '/api/v1/operations/outcomes?limit=40', models: '/api/v1/operations/model-health',
  failures: '/api/v1/operations/failures?limit=20',
};
const c = captured as unknown as Record<string, any>;

function serve() {
  vi.stubGlobal('fetch', vi.fn(async (url: string) => {
    const k = Object.keys(URL).find(x => URL[x] === url);
    if (!k) return { ok: false, status: 404, statusText: '', json: async () => ({ detail: `not served in this test: ${url}` }) };
    return { ok: true, status: 200, statusText: '', json: async () => c[k] };
  }));
}
const flat = (s: string | null | undefined) => (s ?? '').replace(/\s+/g, ' ').trim();

describe('OperationalExcellence: what the record\'s rows are (captured)', () => {
  afterEach(() => { vi.unstubAllGlobals(); });

  it('says how many of the rows it reads predate the suite\'s isolation, in the server\'s sentence', async () => {
    serve();
    render(<OperationalExcellence />);
    await waitFor(() => expect(flat(screen.getByTestId('ops-before-isolation').textContent)).toBe(
      flat(c.summary.rows_before_suite_isolation_basis)));
    expect(c.summary.rows_before_suite_isolation).toBe(1);
  });

  it('marks the row a caller wrote as caller-reported, and no row the platform recorded', async () => {
    serve();
    render(<OperationalExcellence />);
    await waitFor(() => expect(screen.getAllByTestId('outcome-caller-reported')).toHaveLength(
      c.outcomes.outcomes.filter((o: any) => o.reported_by === 'caller').length));
    expect(screen.getByTestId('outcome-caller-reported').textContent).toBe('caller-reported');
    expect(c.outcomes.outcomes.filter((o: any) => o.reported_by === 'caller').map((o: any) => o.resource)).toEqual(['w1976f-made-up-claimed']);
  });

  it('a model scored while its declared baseline could not be read says its rate may read worse than the truth', async () => {
    serve();
    render(<OperationalExcellence />);
    const m = c.models.models[0];
    await waitFor(() => expect(screen.getByTestId('model-rate-incomplete').textContent).toBe('may read worse than the truth'));
    expect(screen.getByTestId('model-rate-incomplete').getAttribute('title')).toBe(m.success_rate_basis);
    expect(within(screen.getByTestId('model-rate-incomplete').closest('tr') as HTMLElement).getByText(m.name)).toBeTruthy();
  });
});
