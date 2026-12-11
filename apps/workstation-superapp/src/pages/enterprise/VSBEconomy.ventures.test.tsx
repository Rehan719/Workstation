// W1976g (F06, part 7) - a venture figure says on its face whether the investee was credited, in the server's words
// (W506: the portfolio panel's invested total and the board pack's venture figure each carry the funding label,
// rendered beside the figure, with the server's basis as its fuller statement). The page is mounted against what its
// routes answered on a fresh store (VSBEconomy.fee.fixture.json, captured by w1125_capture.py): the apex's opening reads,
// its cycle run by the page's own button with the page's defaults, and the board pack read again after it (positions
// recorded, 1,050 virtual WST invested, nothing credited). Virtual WST; nothing is charged.
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from './VSBEconomy.fee.fixture.json';
import { VSBEconomy } from './VSBEconomy';

type Answer = { status: number; body: any; request?: unknown };
type Case = { vsb_id: string; opening: Record<string, Answer>; cycle: Answer; after: Record<string, Answer> };
const apex = captured.apex as unknown as Case;
const PACK = '/api/v1/economy/board-pack?vsb_id=workstation-idbo&entity_type=waqf_ltd_hybrid';
const PORTFOLIO = '/api/v1/economy/ventures/portfolio?vsb_id=workstation-idbo';

function serve(c: Case) {
  let ran = false;
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
    let a: Answer | undefined;
    if (url === '/api/v1/economy/cycle' && init?.method === 'POST') { ran = true; a = c.cycle; }
    else a = (ran ? c.after[url] : undefined) ?? c.opening[url];
    if (!a) return { ok: false, status: 404, statusText: 'Not Found', json: async () => ({ detail: `not served here: ${url}` }) };
    const got = a;
    return { ok: got.status < 400, status: got.status, statusText: '', json: async () => got.body };
  }));
}

describe('VSBEconomy: every venture figure says whether its investee was credited (captured)', () => {
  afterEach(() => { vi.restoreAllMocks(); vi.unstubAllGlobals(); });

  it('the portfolio total and the board pack\'s venture figure each carry the funding label beside the figure, in the server\'s words', async () => {
    serve(apex);
    render(<MemoryRouter><VSBEconomy /></MemoryRouter>);
    const pf = apex.opening[PORTFOLIO].body;
    expect(pf.funding_state).toBe('recorded_unfunded');
    await waitFor(() => expect(screen.getByTestId('portfolio-funding-label').textContent).toBe(' (recorded, unfunded)'));
    const total = screen.getByTestId('portfolio-funding-label').parentElement as HTMLElement;
    expect(total.textContent).toContain(`invested ${(pf.invested_total ?? 0).toLocaleString()} WST`);
    expect(total.getAttribute('title')).toBe(pf.funding_basis);
    fireEvent.click(await screen.findByRole('button', { name: /Run Metabolic Cycle/ }));
    const vp = apex.after[PACK].body.venture_portfolio;
    expect([vp.funding_state, vp.invested_total_wst > 0]).toEqual(['recorded_unfunded', true]);
    //  the figure is the line above the label (a WST total and the position count), read once the pack has been read again
    await waitFor(() => expect(screen.getByTestId('pack-venture-funding').previousElementSibling?.textContent).toBe(
      `${vp.invested_total_wst.toLocaleString()} WST · ${vp.positions ?? 0} positions`));
    expect(screen.getByTestId('pack-venture-funding').textContent).toBe('recorded, unfunded');
    expect(screen.getByTestId('pack-venture-funding').getAttribute('title')).toBe(vp.funding_basis);
  });
});
