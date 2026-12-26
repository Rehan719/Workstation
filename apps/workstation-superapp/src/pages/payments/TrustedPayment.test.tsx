// W3329 (AP-30, P17.29; merged round G36) - the trusted payment surface rendered against GET
// /api/v1/interop/ap2/surface's answers written in its shape (agentic_core/interop/ap2/flows.py view()): fixed words
// plus ids, one amount formatter, and the decision taken here only with sign-in on (through Change Control's review
// route); with sign-in off the page decides nothing and names the Owner's console. Made-up ids only.
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { TrustedPayment, amountText, WORDS } from './TrustedPayment';

const DIGEST = 'a'.repeat(64);
function req(status: string) {
  return { cca_id: 'CCA-G36-1', status, kind: 'OpenCheckoutMandate', merchant: 'vsb-0123456789', person: 'platform',
    mode: 'synthetic', currency: 'XTS', limit_minor: 1250, items: ['x-1', 'x-2'], payee: null,
    expires_at: 1767225600, claims_digest: DIGEST, payload_sha256: 'b'.repeat(64),
    claims: { type: 'OpenCheckoutMandate', person: 'platform' } };
}

function serve(surface: unknown) {
  const posts: Array<{ url: string; body: unknown }> = [];
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: { method?: string; body?: string }) => {
    if (init?.method === 'POST') {
      posts.push({ url, body: JSON.parse(init.body ?? 'null') });
      return { ok: true, status: 200, statusText: '', json: async () => ({}) };
    }
    const r = url === '/api/v1/interop/ap2/surface' ? { status: 200, body: surface }
      : { status: 404, body: { detail: `not served in this test: ${url}` } };
    return { ok: r.status < 400, status: r.status, statusText: '', json: async () => r.body };
  }));
  return posts;
}

const page = () => render(<MemoryRouter initialEntries={['/payments/trusted']}><TrustedPayment /></MemoryRouter>);

describe('TrustedPayment (G36, W3329)', () => {
  afterEach(() => { vi.unstubAllGlobals(); });

  it('formats every amount with one function, in minor units', () => {
    expect(amountText(1250, 'XTS')).toBe('12.50 XTS');
    expect(amountText(7, 'XTS')).toBe('0.07 XTS');
    expect(amountText(1.5, 'XTS')).toBe('-');
  });

  it('with sign-in off decides nothing and names the console', async () => {
    const posts = serve({ signin_on: false, decides_here: false, mode: 'synthetic',
      console: ['python -m agentic_core.ops.approvals decide <cca_id>'], requests: [req('awaiting_decision')] });
    page();
    await waitFor(() => expect(screen.getByTestId('trusted-console').textContent).toContain(WORDS.console));
    expect(screen.getByTestId('trusted-amount').textContent).toBe('12.50 XTS');
    expect(screen.getByTestId('trusted-digest').textContent).toBe(DIGEST);
    expect(screen.queryByText(WORDS.decide)).toBeNull();
    expect(screen.queryByText(WORDS.refuse)).toBeNull();
    expect(posts).toEqual([]);
  });

  it("with sign-in on takes a person's decision through Change Control's review route", async () => {
    const posts = serve({ signin_on: true, decides_here: true, mode: 'synthetic', console: [],
      requests: [req('awaiting_decision')] });
    page();
    await waitFor(() => expect(screen.getByText(WORDS.decide)).toBeTruthy());
    fireEvent.click(screen.getByText(WORDS.decide));
    await waitFor(() => expect(posts.length).toBe(1));
    expect(posts[0].url).toBe('/api/v1/cca/CCA-G36-1/review');
    expect(posts[0].body).toMatchObject({ override_decision: 'approved', board_ratification_requested: true });
  });

  it('signs an approved and ratified request through the signing route', async () => {
    const posts = serve({ signin_on: true, decides_here: true, mode: 'synthetic', console: [],
      requests: [req('ready_to_sign')] });
    page();
    await waitFor(() => expect(screen.getByText(WORDS.sign)).toBeTruthy());
    fireEvent.click(screen.getByText(WORDS.sign));
    await waitFor(() => expect(posts.length).toBe(1));
    expect(posts[0].url).toBe('/api/v1/interop/ap2/mandates/sign');
    expect(posts[0].body).toMatchObject({ approval_id: 'CCA-G36-1' });
    await waitFor(() => expect(screen.getByText(WORDS.signed)).toBeTruthy());
  });

  // G44a (FU-2969): the flow over the person's own kept mandate, by the request's id; and with sign-in off no act at all
  for (const [word, present] of [[WORDS.complete, true], [WORDS.agent, false]] as const) {
    it(`asks for the flow by the request's id alone (${present ? 'the person' : 'the simulated agent'})`, async () => {
      const posts = serve({ signin_on: true, decides_here: true, mode: 'synthetic', console: [], requests: [req('signed')] });
      page();
      await waitFor(() => expect(screen.getByText(word)).toBeTruthy());
      fireEvent.click(screen.getByText(word));
      await waitFor(() => expect(screen.getByText(WORDS.completed)).toBeTruthy());
      expect(posts).toEqual([{ url: '/api/v1/interop/ap2/surface/flows',
        body: { approval_id: 'CCA-G36-1', idempotency_key: 'CCA-G36-1', present } }]);
    });
  }

  it('with sign-in off draws no control that signs or completes', async () => {
    serve({ signin_on: false, decides_here: false, mode: 'synthetic', console: ['made-up command'],
      requests: [req('ready_to_sign'), { ...req('signed'), cca_id: 'CCA-G36-2' }] });
    page();
    await waitFor(() => expect(screen.getByTestId('trusted-console')).toBeTruthy());
    for (const w of [WORDS.sign, WORDS.complete, WORDS.agent]) expect(screen.queryByText(w)).toBeNull();
  });
});
