// Merged round G88 (FU-2971, FU-2841, FU-2854, FU-2974; P17.33) - the Collaboration tab's acts and reads, rendered
// against made-up answers in the routes' shapes. Each test waits for the server's words, in light and in dark: the stop
// is sent only with its scope typed back exactly and offers no lift; a peer's move is sent only with "<move> <peer id>"
// typed back; a refusal is said in the server's words; the Agent Card is read through the reviewers' route.
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { AskApproval, Centre, PausedSource, StateCharset } from './Centre';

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

// G99 (FU-3040, FU-3041, FU-3044; W3446) - the Command Centre's three acts for the mandate's representative.
describe('the representative\'s asks, charset and resume (G99)', () => {
  const MID = 'made-up-mandate';
  const P = { paused_id: 'ps-' + 'a'.repeat(24), kind: 'rest', source: { untrusted: '"crm"' }, object: { untrusted: '"<b>orders</b>"' },
    since: '2026-12-24T00:00:00Z', basis: 'the cursor went backwards (the newest value is below the checkpoint)' };
  for (const theme of ['light', 'dark']) {
    it(`an approval is asked for by the step's or the upload's id alone, and asking decides nothing (${theme})`, async () => {
      document.documentElement.dataset.appearance = theme;
      const url = `/api/v1/migrations/${MID}/approvals`;
      const sent = serve({ [`POST ${url}`]: [200, {}] });
      render(<><AskApproval mid={MID} of={{ step_id: 's-1' }} /><AskApproval mid={MID} of={{ item_id: 'up-1' }} /></>);
      fireEvent.click(screen.getByTestId('centre-ask-s-1'));
      await waitFor(() => expect(screen.getByTestId('centre-ask-said-s-1').textContent).toContain('nothing is decided by asking'));
      fireEvent.click(screen.getByTestId('centre-ask-up-1'));
      await waitFor(() => expect(screen.getByTestId('centre-ask-said-up-1').textContent).toContain('nothing is decided by asking'));
      expect(sent).toEqual([{ url, method: 'POST', body: { step_id: 's-1' } }, { url, method: 'POST', body: { item_id: 'up-1' } }]);
    });
  }

  it('a charset is sent only once typed, and a refusal is said in the server\'s words', async () => {
    const url = `/api/v1/migrations/${MID}/files/charset`;
    const sent = serve({ [`POST ${url}`]: [422, { detail: "made-up: the file's bytes are not text in euc-kr" }] });
    render(<StateCharset mid={MID} item="up-1" basis="2 record(s) read under a guessed charset wait for a person to state it" />);
    expect(screen.getByTestId('centre-charset-up-1').textContent).toContain('2 record(s)');
    const go = screen.getByRole('button', { name: 'State the charset' }) as HTMLButtonElement;
    expect(go.disabled).toBe(true);
    fireEvent.change(screen.getByLabelText('the charset of up-1'), { target: { value: ' euc-kr ' } });
    fireEvent.click(go);
    await waitFor(() => expect(screen.getByTestId('centre-charset-said-up-1').textContent).toContain('not text in euc-kr'));
    expect(sent).toEqual([{ url, method: 'POST', body: { item_id: 'up-1', charset: 'euc-kr' } }]);
  });

  it('a paused source says why, its names as text, and is resumed only with a reason typed', async () => {
    const url = `/api/v1/migrations/${MID}/sources/resume`;
    const sent = serve({ [`POST ${url}`]: [200, {}] });
    const { container } = render(<ul><PausedSource mid={MID} p={P} /></ul>);
    const row = screen.getByTestId(`centre-paused-${P.paused_id}`);
    expect(row.textContent).toContain('the cursor went backwards');
    expect(container.querySelector('b')).toBeNull();
    const go = screen.getByRole('button', { name: 'Resume this source' }) as HTMLButtonElement;
    expect(go.disabled).toBe(true);
    fireEvent.change(screen.getByLabelText('Why it may go on'), { target: { value: 'put back on purpose' } });
    fireEvent.click(go);
    await waitFor(() => expect(screen.getByTestId(`centre-paused-said-${P.paused_id}`).textContent).toContain('its checkpoint is kept'));
    expect(sent).toEqual([{ url, method: 'POST', body: { paused_id: P.paused_id, reason: 'put back on purpose' } }]);
  });
});
