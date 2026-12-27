// W1976f (F06, part 6) - the VSB Economy page when a payout and a cycle are held for a person's decision, and when the
// payout requests could not be read, rendered against the economy routes' own answers on a fresh store
// (VSBEconomy.held.fixture.json, captured by w1976f_economy_capture.py: a made-up entity established through Genesis,
// 100 WST accrued to its account as not simulated, as test_pay_ plants one; the page's opening reads; a made-up payout
// request of 40 WST, held at Change Control; a cycle on a revenue twice the materiality line, held for the Owner's own
// decision; and the owner payments read with the Change Control list made to fail in the capture's own process). The
// page is opened on the entity by its id, as its address names one, and each action is sent by the page's own controls.
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import React from 'react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from './VSBEconomy.held.fixture.json';
import { VSBEconomy } from './VSBEconomy';

type Answer = { status: number; body: any; request?: any };
const c = captured as unknown as Record<string, any>;
const V = c.vsb_id as string;
const PAY = `/api/v1/economy/owner-payments?vsb_id=${V}`;

//  each GET as captured: on opening, then after each action the page's re-reads as the route answered them after it
function serve(o: { pay?: Answer } = {}) {
  const sent: { url: string; body: unknown }[] = [];
  let after: Record<string, Answer> = {};
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
    const method = String(init?.method ?? 'GET').toUpperCase();
    let a: Answer | undefined;
    if (method === 'POST') {
      sent.push({ url, body: JSON.parse(String(init?.body)) });
      if (url === '/api/v1/economy/owner-payments/payout') { a = c.payout; after = c.after_payout; }
      else if (url === '/api/v1/economy/cycle') { a = c.cycle_held; after = c.after_cycle; }
    } else a = (url === PAY && o.pay) || after[url] || c.opening[url];
    a = a ?? { status: 404, body: { detail: `not served in this test: ${method} ${url}` } };
    const got = a;
    return { ok: got.status < 400, status: got.status, statusText: '', json: async () => got.body };
  }));
  return sent;
}
const mount = () => render(<MemoryRouter initialEntries={[`/economy?vsb=${V}`]}><VSBEconomy /></MemoryRouter>);

describe('VSBEconomy: a held payout, a held cycle and unread payout requests (captured)', () => {
  afterEach(() => { vi.unstubAllGlobals(); });

  it('a payout request is held, not paid, in the gate\'s words, and listed with its state', async () => {
    const sent = serve();
    mount();
    fireEvent.change(await screen.findByLabelText('Virtual payout amount'), { target: { value: String(c.payout.request.amount) } });
    fireEvent.click(screen.getByRole('button', { name: /Request virtual payout/ }));
    const p = c.payout.body;
    await waitFor(() => expect(screen.getByTestId('owner-payout-held').textContent).toBe(
      `Held — NOT PAID. ${p.governance?.basis ?? p.status_label}`));
    const q = c.after_payout[PAY].body.payout_requests[0];
    await waitFor(() => expect(screen.getByTestId('owner-payout-request-state').textContent).toBe(q.state_label));
    expect(q.state).toBe('held');
    expect(screen.getByTestId('owner-payout-requests').textContent).toContain(`change ${q.cca_id} · not decided`);
    expect(within(screen.getByTestId('owner-payout-request')).getByText(`${q.amount_wst.toLocaleString()} WST requested`)).toBeTruthy();
    expect(sent).toEqual([{ url: '/api/v1/economy/owner-payments/payout', body: c.payout.request }]);
  });

  it('payout requests that could not be read are said, with the reason, never as none', async () => {
    serve({ pay: c.pay_unread });
    mount();
    await waitFor(() => expect(screen.getByTestId('owner-payout-requests-unread').textContent).toBe(
      c.pay_unread.body.payout_requests_basis));
    expect(c.pay_unread.body.payout_requests).toBeNull();
    expect(screen.queryByTestId('owner-payout-requests')).toBeNull();
  });

  it('a cycle above the materiality line is held, and sent to the Owner\'s own decision in the Sovereign Sanctum', async () => {
    const sent = serve();
    mount();
    const ask = c.cycle_held.request;
    const field = (label: string) => screen.getByText(label).parentElement!.querySelector('input') as HTMLInputElement;
    await screen.findByRole('button', { name: /Run Metabolic Cycle/ });
    fireEvent.change(field('Revenue (WST, virtual)'), { target: { value: String(ask.revenue) } });
    fireEvent.click(screen.getByRole('button', { name: /Run Metabolic Cycle/ }));
    const g = c.cycle_held.body.governance;
    expect([c.cycle_held.body.cycle, g.status]).toEqual([null, 'held_for_change_control']);
    await waitFor(() => expect(screen.getByTestId('hold-held-sanctum').textContent).toBe(
      `Change request: ${g.cca_id} — a material distribution is decided only by your explicit decision: decide it in the `
      + 'Governance hub\'s Sovereign Sanctum, then run the cycle again.'));
    expect(sent.map(s => s.body)).toEqual([ask]);
  });
});
