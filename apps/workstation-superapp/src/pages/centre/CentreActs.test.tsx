// Merged round G88 (FU-2971, FU-2841, FU-2854, FU-2974; P17.33) - the Collaboration tab's acts and reads, rendered
// against made-up answers in the routes' shapes. Each test waits for the server's words, in light and in dark: the stop
// is sent only with its scope typed back exactly and offers no lift; a peer's move is sent only with "<move> <peer id>"
// typed back; a refusal is said in the server's words; the Agent Card is read through the reviewers' route.
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { Centre } from './Centre';

const PEER = 'peer-' + '1'.repeat(32);
const fact = (state: string, value: boolean | null, basis: string) => ({ state, value, basis });
const COLLAB = {
  namespaces: [{ namespace: 'A2A', name: 'made-up A2A', status: 'built_off', states: { built: fact('true', true, 'made-up') } }],
  not_spoken: [],
  peers: { read: true, said: 'shown as text and never fetched', rows: [{ id: PEER, peer_kind: 'protocol_peer',
    label: { untrusted: '"Made-up peer"' }, protocols: ['A2A'], state: 'discovered', endpoint: null }] },
  delegations: { read: true, live: [] }, stops: { read: true, standing: [], said: 'made-up stop words' },
  coverage: { read: true, basis: 'made-up coverage basis', namespaces: [], rows: [] },
};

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

const at = (tab: string) => render(<MemoryRouter initialEntries={[`/centre?tab=${tab}`]}><Centre /></MemoryRouter>);

afterEach(() => { vi.unstubAllGlobals(); delete document.documentElement.dataset.appearance; });

describe('the Collaboration tab\'s acts (G88)', () => {
  for (const theme of ['light', 'dark']) {
    it(`a person's stop is sent only with the scope typed back, says the record and offers no lift (${theme})`, async () => {
      document.documentElement.dataset.appearance = theme;
      const sent = serve({
        'GET /api/v1/interop/centre': [200, COLLAB],
        'POST /api/v1/interop/centre/stop': [200, { stop: { id: 'stop-' + 'a'.repeat(16), scope: `peer:${PEER}`,
          made_at: '2026-12-23T00:00:00Z', made_by: 'account made-up' }, revoked: 0, cancelled: 0,
          said: 'made-up: only the Owner lifts a stop, at the terminal' }],
      });
      const { container } = at('collaboration');
      await waitFor(() => expect(screen.getByTestId('centre-stop-form').textContent).toContain('this page lifts none'));
      fireEvent.change(screen.getByTestId('centre-stop-value'), { target: { value: PEER } });
      const go = screen.getByTestId('centre-stop-send') as HTMLButtonElement;
      fireEvent.change(screen.getByTestId('centre-stop-typed'), { target: { value: `peer:${PEER}x` } });
      expect(go.disabled).toBe(true);
      fireEvent.change(screen.getByTestId('centre-stop-typed'), { target: { value: `peer:${PEER}` } });
      expect(go.disabled).toBe(false);
      fireEvent.click(go);
      await waitFor(() => expect(screen.getByTestId('centre-stop-said').textContent).toContain('only the Owner lifts a stop'));
      const post = sent.find(s => s.method === 'POST');
      expect(post).toEqual({ url: '/api/v1/interop/centre/stop', method: 'POST', body: { scope: `peer:${PEER}`, typed: `peer:${PEER}` } });
      expect(container.textContent).not.toMatch(/\blift (this|the) stop\b/i);
      expect(container.querySelector('[data-testid*="lift"]')).toBeNull();
    });

    it(`an administrator's peer move is sent with "<move> <peer id>" typed back; a refusal is said in its words (${theme})`, async () => {
      document.documentElement.dataset.appearance = theme;
      const sent = serve({
        'GET /api/v1/interop/centre': [200, COLLAB],
        [`POST /api/v1/interop/centre/peers/${PEER}/move`]: [403, { detail: "made-up: refused: with sign-in on, a peer's trust is decided by an administrator's own account" }],
      });
      at('collaboration');
      await waitFor(() => expect(screen.getByTestId('centre-peer-moves').textContent).toContain("an administrator's own decision"));
      fireEvent.change(screen.getByTestId('centre-peer-id'), { target: { value: PEER } });
      fireEvent.change(screen.getByTestId('centre-peer-move'), { target: { value: 'suspend' } });
      const go = screen.getByTestId('centre-peer-send') as HTMLButtonElement;
      expect(go.disabled).toBe(true);
      fireEvent.change(screen.getByTestId('centre-peer-typed'), { target: { value: `suspend ${PEER}` } });
      fireEvent.click(go);
      await waitFor(() => expect(screen.getByTestId('centre-peer-said').textContent).toContain("an administrator's own account"));
      expect(sent.filter(s => s.method === 'POST')).toEqual([{ url: `/api/v1/interop/centre/peers/${PEER}/move`, method: 'POST',
        body: { move: 'suspend', typed: `suspend ${PEER}` } }]);
    });
  }

  it('the Agent Card is read through the reviewers\' route and drawn as text', async () => {
    const sent = serve({ 'GET /api/v1/interop/centre': [200, COLLAB],
      'GET /api/v1/interop/centre/card': [200, { card: { name: 'made-up card', skills: [] }, said: 'made-up: internal only, read-only' }] });
    const { container } = at('collaboration');
    await waitFor(() => expect(screen.getByTestId('centre-card')).toBeTruthy());
    const d = screen.getByTestId('centre-card') as HTMLDetailsElement;
    d.open = true;
    fireEvent(d, new Event('toggle'));
    await waitFor(() => expect(screen.getByTestId('centre-card-said').textContent).toBe('made-up: internal only, read-only'));
    expect(sent.map(s => s.url)).toContain('/api/v1/interop/centre/card');
    expect(sent.map(s => s.url)).not.toContain('/api/v1/interop/a2a/card');
    expect(container.querySelector('a[href]')).toBeNull();
  });
});
