// Merged round G88 (FU-2942, FU-2941) - Change Control's day list and a lever's rollback, rendered against made-up
// answers in the routes' shapes; each test waits for the server's words, in light and in dark.
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { ImmuneDayList, LeverRollback } from './ImmuneDayList';

const DIGEST = 'ab'.repeat(32);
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

describe('the day list and a lever\'s rollback (G88)', () => {
  for (const theme of ['light', 'dark']) {
    it(`the day's list is approved in one act only with its digest typed back; another administrator's refusal is said (${theme})`, async () => {
      document.documentElement.dataset.appearance = theme;
      const sent = serve({
        'GET /api/v1/cca/immune-day': [200, { day: '2026-12-23', digest: DIGEST, said: 'made-up: the Owner approves this list in one act',
          held: [{ cca_id: 'cca-g88-1', threat: 'HIGH', lever: 'organism.metabolic_throttle', value: true, tier: 'MEDIUM', filed: '2026-12-23T00:00:00Z' }] }],
        'POST /api/v1/cca/immune-day/approve': [403, { detail: 'made-up: refused: the Owner\'s own signed-in account only' }],
      });
      render(<ImmuneDayList />);
      await waitFor(() => expect(screen.getByTestId('cca-immune-day-digest').textContent).toBe(DIGEST));
      const go = screen.getByTestId('cca-immune-day-approve') as HTMLButtonElement;
      expect(go.disabled).toBe(true);
      fireEvent.change(screen.getByTestId('cca-immune-day-typed'), { target: { value: DIGEST } });
      fireEvent.click(go);
      await waitFor(() => expect(screen.getByTestId('cca-immune-day-said').textContent).toContain("the Owner's own signed-in account only"));
      expect(sent.find(s => s.method === 'POST')?.body).toEqual({ day: '2026-12-23', ids: ['cca-g88-1'], digest: DIGEST });
    });
  }

  it('a lever\'s rollback says the run and its outcome', async () => {
    serve({ 'POST /api/v1/ops/recover/lever/cca-g88-2/rollback': [200, { run: { id: 'run-made-up', rollback: { outcome: 'succeeded' } },
      said: 'made-up: organism.metabolic_throttle read back as False' }] });
    render(<LeverRollback />);
    fireEvent.change(screen.getByTestId('cca-lever-rollback-id'), { target: { value: 'cca-g88-2' } });
    fireEvent.click(screen.getByTestId('cca-lever-rollback-send'));
    await waitFor(() => expect(screen.getByTestId('cca-lever-rollback-said').textContent).toContain('run-made-up: the rollback succeeded'));
  });
});
