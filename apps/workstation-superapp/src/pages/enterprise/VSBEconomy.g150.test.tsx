// G150 (FU-2171, FU-399) - what a person whose money it is sees on the VSB Economy page when something went wrong or
// waits on them, rendered against the economy routes' own answers on a fresh store (Seen.g150.fixture.json, captured by
// g150_seen_capture.py: a made-up entity; a cycle that lost money; the board pack after a transfer out of the reserve;
// a payout approved and not yet paid; a waterfall kept from before the bound; and the living entities after a visit
// that raised). Virtual WST; nothing real moves. Each claim was held only by a scan of the page's source.
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import React from 'react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from '../Seen.g150.fixture.json';
import { VSBEconomy } from './VSBEconomy';

type Answer = { status: number; body: any; request?: any };
const e = (captured as any).economy as Record<string, any>;
const V = e.vsb_id as string;
const T = 'entity_type=waqf_ltd_hybrid';
const PAY = `/api/v1/economy/owner-payments?vsb_id=${V}`;
const PACK = `/api/v1/economy/board-pack?vsb_id=${V}&${T}`;
const FALL = `/api/v1/economy/waterfall?vsb_id=${V}&${T}`;
const LIVING = '/api/v1/economy/living-vsbs';

function serve(over: Record<string, Answer> = {}) {
  const sent: { url: string; body: any }[] = [];
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
    const post = String(init?.method ?? 'GET').toUpperCase() === 'POST';
    if (post) sent.push({ url, body: JSON.parse(String(init?.body)) });
    const a = (post ? (url === '/api/v1/economy/cycle' ? e.loss : undefined) : over[url] ?? e.opening[url])
      ?? { status: 404, body: { detail: `not served in this test: ${url}` } };
    return { ok: a.status < 400, status: a.status, statusText: '', json: async () => a.body };
  }));
  return sent;
}
const mount = () => render(<MemoryRouter initialEntries={[`/economy?vsb=${V}`]}><VSBEconomy /></MemoryRouter>);

describe('VSBEconomy: what a person whose money it is sees (captured)', () => {
  afterEach(() => { vi.unstubAllGlobals(); });

  it('a cycle that lost money says the shortfall and what it rests on', async () => {
    const sent = serve();
    mount();
    fireEvent.change(await screen.findByLabelText('Revenue (WST, virtual)'), { target: { value: String(e.loss.request.revenue) } });
    fireEvent.change(screen.getByLabelText('Costs (WST, virtual)'), { target: { value: String(e.loss.request.costs) } });
    fireEvent.click(await screen.findByRole('button', { name: /Run Metabolic Cycle/ }));
    const cy = e.loss.body.cycle;
    await waitFor(() => expect(screen.getByTestId('cycle-shortfall').textContent).toBe(
      `Cycle result ${cy.cycle_result_wst.toLocaleString()} WST — ${cy.cycle_result_basis}`));
    expect(cy.cycle_result_wst).toBeLessThan(0);
    expect(sent.map(s => [s.body.revenue, s.body.costs])).toEqual([[1000, 4000]]);
  });

  it('a reserve that was paid out of says what the fund holds now beside the cumulative figure, and why they differ', async () => {
    serve({ [PACK]: e.pack_split });
    mount();
    const pl = e.pack_split.body.profit_and_loss;
    await waitFor(() => expect(screen.getByTestId('pack-reserve-split').textContent!.replace(/\s+/g, ' ').trim()).toBe(
      `The reserve fund holds ${pl.reserve_fund_live_wst.toLocaleString()} WST now. The cumulative figure above is `
      + `${pl.total_reserves_wst.toLocaleString()} WST: ${pl.total_reserves_wst_basis}.`));
    expect(pl.reserve_fund_live_wst).toBe(pl.total_reserves_wst - e.transfer.request.amount);
  });

  it('a reserve nothing was paid out of prints no second figure', async () => {
    serve();
    mount();
    await screen.findByRole('button', { name: /Run Metabolic Cycle/ });
    await waitFor(() => expect(screen.getByText('Revenue (cumulative)')).toBeTruthy());
    expect(screen.queryByTestId('pack-reserve-split')).toBeNull();
  });

  it('a payout approved and not yet paid says so, and offers to put its amount back in the request box, sending nothing', async () => {
    const sent = serve({ [PAY]: e.pay_approved });
    mount();
    const q = e.pay_approved.body.payout_requests[0];
    await waitFor(() => expect(screen.getByTestId('owner-payout-request-state').textContent).toBe(q.state_label));
    const box = screen.getByLabelText('Virtual payout amount') as HTMLInputElement;
    expect(Number(box.value)).not.toBe(q.amount_wst);
    const put = screen.getByTestId('owner-payout-request-refill');
    expect(put.textContent!.trim()).toBe(`put ${q.amount_wst.toLocaleString()} WST in the request box`);
    fireEvent.click(put);
    await waitFor(() => expect(Number(box.value)).toBe(q.amount_wst));
    expect(sent).toEqual([]);
  });

  it('a waterfall kept from before the bound says it is out of bound, with each rule it breaks', async () => {
    serve({ [FALL]: e.out_of_bound });
    mount();
    const w = e.out_of_bound.body;
    const box = await screen.findByTestId('waterfall-out-of-bound');
    expect(Array.from(box.querySelectorAll('p')).map(p => p.textContent)).toEqual([
      `This waterfall is out of bound. ${w.out_of_bound_basis}`, ...w.out_of_bound]);
    expect(w.out_of_bound.length).toBeGreaterThan(1);
  });

  it('a living entity whose last visit raised says the visit failed, and one that was not does not', async () => {
    serve({ [LIVING]: e.living_failed });
    mount();
    const failed = await screen.findAllByTestId('living-visit-error');
    const rows = e.living_failed.body.living_vsbs.filter((v: any) => v.economy_held?.last_visit_error);
    expect(rows.length).toBeGreaterThan(0);
    expect(rows.length).toBeLessThan(e.living_failed.body.living_vsbs.length);
    expect(failed.map(f => f.textContent!.trim())).toEqual(rows.map(() => 'last visit failed'));
    expect(failed[0].getAttribute('title')).toBe(`The last heartbeat visit raised: ${rows[0].economy_held.last_visit_error}`);
    expect(within(failed[0].closest('div')!).queryAllByTestId('living-visit-error')).toHaveLength(1);
  });
});
