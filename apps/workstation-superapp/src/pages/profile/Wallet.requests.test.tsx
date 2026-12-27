// W1976f (F06, part 6) - the Wallet's allocation requests and portfolio, rendered against the fund routes' own answers
// on a fresh store with no model installed (Wallet.requests.fixture.json, captured by w1976f_wallet_capture.py: a
// made-up allocation requested for a made-up project and held at Change Control; decided by the install's one person
// with sign-in off and requested again, which applied it; then the fund store given a torn tail). A request is listed
// with its state and moves nothing (FU-794); an applied allocation says the governed record it came from (W672); a
// portfolio read from a store that could not be read whole says allocations are missing (W577).
import { render, screen, waitFor, within } from '@testing-library/react';
import axios from 'axios';
import React from 'react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from './Wallet.requests.fixture.json';
import { Wallet } from './Wallet';

type Answer = { status: number; body: any };
const c = captured as unknown as Record<string, any>;
const ST = '/api/v1/fund/status';
const PF = '/api/v1/fund/portfolio';

function serve(state: Record<string, Answer>) {
  vi.spyOn(axios, 'get').mockImplementation(async (url: string) => {
    const a = state[url] ?? { status: 404, body: { detail: `not served here: ${url}` } };
    return { status: a.status, data: a.body };
  });
  vi.spyOn(axios, 'post').mockImplementation(async (url: string) => ({ status: 404, data: { detail: `not served here: ${url}` } }));
}
const mount = () => render(<MemoryRouter><Wallet /></MemoryRouter>);

describe('Wallet: a held request, an applied allocation and a store not read whole (captured)', () => {
  afterEach(() => { vi.restoreAllMocks(); });

  it('a requested allocation is listed with its state, held and not applied', async () => {
    serve(c.after_held);
    mount();
    const q = c.after_held[PF].body.allocation_requests[0];
    await waitFor(() => expect(within(screen.getByTestId('wallet-allocation-requests')).getByTestId('wallet-allocation-request-state').textContent).toBe(q.state_label));
    expect(q.state).toBe('held');
    expect(within(screen.getByTestId('wallet-allocation-request')).getByText(`${q.amount.toLocaleString()} WST requested`)).toBeTruthy();
  });

  it('an applied allocation says the governed record it came from, in the fund\'s words', async () => {
    serve(c.after_applied);
    mount();
    const a = c.after_applied[PF].body.allocations.slice(-1)[0];
    await waitFor(() => expect(screen.getByTestId('wallet-allocation-governance').textContent).toBe(a.governance.basis));
  });

  it('a portfolio read from a fund store not read whole says allocations are missing, with the reason', async () => {
    serve(c.torn);
    mount();
    const p = c.torn[PF].body;
    await waitFor(() => expect(screen.getByTestId('wallet-allocations-incomplete').textContent?.replace(/\s+/g, ' ').trim()).toBe(
      'allocations are missing from this portfolio — the fund store could not be read whole'));
    expect(screen.getByTestId('wallet-allocations-incomplete').getAttribute('title')).toBe(p.allocations_basis || null);
  });

  it('G168 requests and reversals that could not be read are said, never as none, and an allocation is said to be held first', async () => {
    const s = JSON.parse(JSON.stringify(c.after_held));
    Object.assign(s[PF].body, { allocation_requests: null, allocation_requests_basis: 'made-up: the requests could not be read',
      reversal_requests: null, reversal_requests_basis: 'made-up: the reversals could not be read' });
    serve(s);
    mount();
    await waitFor(() => expect(screen.getByTestId('wallet-requests-unread').textContent).toBe('made-up: the requests could not be read'));
    await waitFor(() => expect(screen.getByTestId('wallet-reversals-unread').textContent).toBe('made-up: the reversals could not be read'));
    await waitFor(() => expect(screen.getByTestId('wallet-allocation-governed').textContent).toContain('held at Change Control for an explicit decision'));
  });
});
