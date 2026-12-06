// W1976f (F06, part 6) - the Support page's satisfaction record and its claims panel, rendered against what their routes
// answered on a fresh store (Support.claims.fixture.json, captured by w1976f_support_capture.py): before any rating the
// record says it is not measured, in the server's sentence and with no number (W584); after one made-up rating of 4,
// given on the page's own button, it draws the mean of what was given; the claims panel says how many are open of how
// many (W942), and a made-up claim raised against a made-up deliverable on its own form is said as raised, with the
// count read again. Every answer is the route's, served in the order the page asks; sign-in off.
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import axios from 'axios';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from './Support.claims.fixture.json';
import { Support } from './Support';

type Answer = { status: number; body: any; request?: any };
const before = captured.before as unknown as Record<string, Answer>;
const after = captured.after as unknown as Record<string, Answer>;
const rate = captured.rate as unknown as Answer;
const claim = captured.claim as unknown as Answer;

function serve() {
  const sent: { url: string; body: unknown }[] = [];
  let rated = false;
  let raised = false;
  const now = (url: string) => ((url.endsWith('/satisfaction') ? rated : raised) && after[url]) || before[url];
  vi.spyOn(axios, 'get').mockImplementation(async (url: string) => {
    const a = now(url) ?? { status: 404, body: { detail: `not served here: ${url}` } };
    return { status: a.status, data: a.body };
  });
  vi.spyOn(axios, 'post').mockImplementation(async (url: string, body?: unknown) => {
    sent.push({ url, body });
    if (url === '/api/v1/support/satisfaction') { rated = true; return { status: rate.status, data: rate.body }; }
    return { status: 404, data: { detail: `not served here: ${url}` } };
  });
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
    const method = String(init?.method ?? 'GET').toUpperCase();
    let a: Answer | undefined;
    if (method === 'POST' && url === '/api/v1/support/claims') {
      sent.push({ url, body: JSON.parse(String(init?.body)) });
      raised = true;
      a = claim;
    } else if (method === 'GET') a = now(url);
    a = a ?? { status: 404, body: { detail: `not served here: ${method} ${url}` } };
    return new Response(JSON.stringify(a.body), { status: a.status, headers: { 'Content-Type': 'application/json' } });
  }));
  return sent;
}

describe('Support: the satisfaction record and the claims panel, on captured answers', () => {
  afterEach(() => { vi.restoreAllMocks(); vi.unstubAllGlobals(); });

  it('says the satisfaction is not measured before any rating, and the mean of what was given after one', async () => {
    const sent = serve();
    render(<Support />);
    const sat0 = before['/api/v1/support/satisfaction'].body;
    await waitFor(() => expect(screen.getByTestId('support-satisfaction-not-measured').textContent).toBe(sat0.basis));
    expect(sat0.state).toBe('not_measured');
    expect(screen.queryByTestId('support-satisfaction-mean')).toBeNull();
    fireEvent.click(screen.getByTestId(`support-rate-${rate.request.rating}`));
    const sat1 = after['/api/v1/support/satisfaction'].body;
    await waitFor(() => expect(screen.getByTestId('support-satisfaction-mean').textContent).toBe(`${sat1.mean} from ${sat1.count} rating(s)`));
    expect([sat1.mean, sat1.count]).toEqual([4, 1]);
    expect(screen.queryByTestId('support-satisfaction-not-measured')).toBeNull();
    expect(sent[0]).toEqual({ url: '/api/v1/support/satisfaction', body: rate.request });
  });

  it('says how many claims are open of how many, and a claim raised on its form is said as raised and counted', async () => {
    const sent = serve();
    render(<Support />);
    const c0 = before['/api/v1/support/claims'].body;
    await waitFor(() => expect(screen.getByTestId('claims-open').textContent).toBe(`${c0.open} open of ${c0.claims.length}`));
    expect(c0.claims.length).toBe(0);
    fireEvent.change(screen.getByLabelText('Deliverable the claim is about'), { target: { value: claim.request.artefact_id } });
    fireEvent.change(screen.getByLabelText('What is wrong'), { target: { value: claim.request.what_is_wrong } });
    fireEvent.click(screen.getByRole('button', { name: 'Raise a claim' }));
    await waitFor(() => expect(screen.getByTestId('claims-done').textContent).toBe(`Raised: ${claim.body.claim_id} — ${claim.body.state}.`));
    const c1 = after['/api/v1/support/claims'].body;
    await waitFor(() => expect(screen.getByTestId('claims-open').textContent).toBe(`${c1.open} open of ${c1.claims.length}`));
    expect([c1.open, c1.claims.length]).toEqual([1, 1]);
    expect(sent).toEqual([{ url: '/api/v1/support/claims', body: claim.request }]);
  });
});
