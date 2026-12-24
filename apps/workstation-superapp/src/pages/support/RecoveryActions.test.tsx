// Merged round G88 (FU-2941, P8.9) - the support page's recovery actions, rendered against made-up answers in the
// routes' shapes; each test waits for the server's words, in light and in dark.
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { RecoveryActions } from './RecoveryActions';

type Sent = { url: string; method: string; body: unknown };
function serve(routes: Record<string, [number, object]>) {
  const sent: Sent[] = [];
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
    sent.push({ url, method: init?.method || 'GET', body: init?.body ? JSON.parse(String(init.body)) : undefined });
    const [status, body] = routes[`${init?.method || 'GET'} ${url}`] || [404, { detail: 'made-up: no such route' }];
    return { ok: status < 400, status, statusText: '', json: async () => body } as unknown as Response;
  }));
  return sent;
}
afterEach(() => { vi.unstubAllGlobals(); delete document.documentElement.dataset.appearance; });
const RUN = { id: 'run-made-up', action_id: 'circuit.reset', targets: ['made-up-service'], state: 'failed', at: '2026-12-23T00:00:00Z',
  rollback: { ran: true, outcome: 'succeeded', at: '2026-12-23T00:00:01Z' }, verified: { verified: null, said: 'made-up: not verified yet' } };

function opened() {
  render(<RecoveryActions />);
  const d = screen.getByTestId('recovery-actions') as HTMLDetailsElement;
  d.open = true;
  fireEvent(d, new Event('toggle'));
}

describe('the recovery actions (G88)', () => {
  for (const theme of ['light', 'dark']) {
    it(`a typed action is queued naming its standing approval, and a run's rollback is verified by checks (${theme})`, async () => {
      document.documentElement.dataset.appearance = theme;
      const sent = serve({
        'GET /api/v1/ops/recover': [200, { jobs: [], runs: [RUN], said: 'made-up: never by its executor' }],
        'POST /api/v1/ops/recover': [200, { job: 'job-made-up', said: 'made-up: queued; it runs only while its switch is on' }],
        'POST /api/v1/ops/recover/runs/run-made-up/verify': [403, { detail: 'made-up: refused: this account ran what is verified' }],
      });
      opened();
      await waitFor(() => expect(screen.getByTestId('recovery-runs').textContent).toContain('made-up: not verified yet'));
      fireEvent.change(screen.getByTestId('recovery-action_id'), { target: { value: 'circuit.reset' } });
      fireEvent.change(screen.getByTestId('recovery-target'), { target: { value: 'made-up-service' } });
      fireEvent.change(screen.getByTestId('recovery-approval_id'), { target: { value: 'cca-made-up' } });
      fireEvent.click(screen.getByTestId('recovery-queue'));
      await waitFor(() => expect(screen.getByTestId('recovery-said').textContent).toContain('runs only while its switch is on'));
      expect(sent.find(s => s.method === 'POST')?.body).toEqual({ action_id: 'circuit.reset', target: 'made-up-service', approval_id: 'cca-made-up', args: {} });
      fireEvent.click(screen.getByTestId('recovery-verify-send-run-made-up'));
      await waitFor(() => expect(screen.getByTestId('recovery-verify-said-run-made-up').textContent).toContain('this account ran what is verified'));
    });
  }

  it('an account that is not an administrator\'s is answered in the server\'s words', async () => {
    serve({ 'GET /api/v1/ops/recover': [403, { detail: 'Made-up: admin access required.' }] });
    opened();
    await waitFor(() => expect(screen.getByTestId('recovery-unread').textContent).toContain('admin access required'));
  });
});
