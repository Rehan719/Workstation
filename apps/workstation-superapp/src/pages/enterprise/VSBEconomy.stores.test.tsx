// W1976e (F06, part 5) - the VSB Economy page when one of the living entities' two stores cannot be read whole, rendered
// against the routes' own answers: every read as VSBEconomy.fixture.json holds it (w1047_capture.py), and the living
// entities' route as VSBEconomy.stores.fixture.json holds it (w1976e_economy_capture.py: one made-up entity registered
// and screened, then the living roster, and then the compliance history, given a torn tail, as W472 breaks a store).
// W472 (P1.15): a roster or a compliance history that could not be read whole is said, never an empty list. And a
// cycle run by the page's own button on the apex, as the cycle route answered it once the owner-payments store had been
// torn (the same capture), the page's other reads before and after the cycle as VSBEconomy.fee.fixture.json holds them
// (w1125_capture.py): W465, an owner share distributed and not recorded is said, with the store's reason.
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from './VSBEconomy.fixture.json';
import stores from './VSBEconomy.stores.fixture.json';
import fee from './VSBEconomy.fee.fixture.json';
import { VSBEconomy } from './VSBEconomy';

type Answer = { status: number; body: unknown };
const answers = captured.answers as Record<string, Answer>;
const LIVING = '/api/v1/economy/living-vsbs';

function serve(living: Answer) {
  vi.stubGlobal('fetch', vi.fn(async (url: string) => {
    const a = url === LIVING ? living : answers[url];
    if (!a) return { ok: false, status: 404, statusText: 'Not Found', json: async () => ({ detail: `not served here: ${url}` }) };
    return { ok: a.status < 400, status: a.status, statusText: '', json: async () => a.body };
  }));
}

describe('VSBEconomy, a living store that could not be read whole, rendered against the routes\' own answers', () => {
  afterEach(() => {
    vi.restoreAllMocks();
    vi.unstubAllGlobals();
  });

  it('a roster that could not be read whole is said as unavailable, with the route\'s reason, never as no entity', async () => {
    serve(stores.roster_torn);
    render(<MemoryRouter><VSBEconomy /></MemoryRouter>);
    const why = stores.roster_torn.body.roster_unavailable;
    expect(stores.roster_torn.body.living_vsbs).toEqual([]);
    await waitFor(() => expect(screen.getByTestId('roster-unavailable').textContent).toBe('Living roster unavailable'));
    expect(screen.getByTestId('roster-unavailable').nextElementSibling?.textContent).toBe(
      `${why}. No entity is tended and nothing is written to the roster until it can be read whole.`);
  });

  it('a compliance history that could not be read whole says each entity\'s standing is unknown, not clean', async () => {
    serve(stores.history_torn);
    render(<MemoryRouter><VSBEconomy /></MemoryRouter>);
    const why = stores.history_torn.body.history_unavailable;
    expect(stores.history_torn.body.living_vsbs.length).toBeGreaterThan(0);
    await waitFor(() => expect(screen.getByTestId('history-unavailable').textContent).toBe(
      `Compliance history unavailable — ${why}. Each entity's standing is unknown, not clean; no cycle runs until it can be read whole.`));
    expect(screen.queryByTestId('roster-unavailable')).toBeNull();
  });

  it('a cycle whose owner share was not recorded says so, the amount, the store\'s reason and that the ledger has it', async () => {
    type Answer = { status: number; body: any };
    const apex = fee.apex as unknown as { opening: Record<string, Answer>; after: Record<string, Answer>; cycle: { request: unknown } };
    const cyc = stores.cycle_accrual_failed;
    expect(cyc.request).toEqual(apex.cycle.request);
    const acc = cyc.body.cycle.owner_accrual;
    expect([acc.accrued, acc.ueg_logged]).toEqual([false, true]);
    let ran = false;
    vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
      let a: Answer | undefined;
      if (url === '/api/v1/economy/cycle' && init?.method === 'POST') { ran = true; a = cyc; }
      else a = (ran ? apex.after[url] : undefined) ?? apex.opening[url];
      if (!a) return { ok: false, status: 404, statusText: 'Not Found', json: async () => ({ detail: `not served here: ${url}` }) };
      const got = a;
      return { ok: got.status < 400, status: got.status, statusText: '', json: async () => got.body };
    }));
    render(<MemoryRouter><VSBEconomy /></MemoryRouter>);
    fireEvent.click(await screen.findByRole('button', { name: /Run Metabolic Cycle/ }));
    await waitFor(() => expect(screen.getByTestId('owner-accrual-failed').textContent?.replace(/\s+/g, ' ').trim()).toBe(
      `The owner share of ${acc.amount_wst.toLocaleString()} WST was distributed but NOT recorded in Owner Payments `
      + `(${acc.error}) — your balance is short by this amount (logged on the constitutional ledger).`));
  });
});
