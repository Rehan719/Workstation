// W1825 (merged round M45, P5.10 clause 6) - the deliverables page says an entity's deliverable's price, or why it has
// none, in the state the one-tenant journey leaves.
//
// Mounted against the routes' own answers for one made-up entity taken on the floor from a stated problem to a sold and
// exported output (Deliverables.journey.fixture.json, captured by scripts/round_tools/captures/w1824_capture.py with
// sign-in on only by monkeypatch): the list and the deliverable as they read at the end, and the price route's answer
// MIDWAY (no cost declared: null, the cost named missing) and FINAL (recomputed from the declared cost).
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from './Deliverables.journey.fixture.json';
import { Deliverables } from './Deliverables';

type Reply = { status: number; body: unknown };
const one = captured.one;
const PRICE = `/api/v1/economy/price?vsb_id=${one.vsb_id}&deliverable_id=${one.id}`;

function serve(price: Reply) {
  const base: Record<string, Reply> = {
    '/api/v1/deliverables': { status: 200, body: captured.list }, '/api/v1/deliverables/types': { status: 200, body: captured.types },
    '/api/v1/deliverables/output-formats': { status: 200, body: captured.formats }, [`/api/v1/deliverables/${one.id}`]: { status: 200, body: one },
    [PRICE]: price,
  };
  vi.stubGlobal('fetch', vi.fn(async (url: string) => {
    const r = base[url] ?? { status: 404, body: { detail: `not served in this test: ${url}` } };
    return { ok: r.status < 400, status: r.status, statusText: '', json: async () => r.body };
  }));
}

async function openIt() {
  render(<Deliverables />);
  fireEvent.click(await screen.findByRole('button', { name: new RegExp(one.title) }));
}

describe('the deliverables page says the price, or why there is none, in the price route\'s words (W1825)', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    vi.restoreAllMocks();
  });

  it('midway: no price, and the reason the server gives (the cost is not declared)', async () => {
    serve(captured.price_midway);
    await openIt();
    const body = captured.price_midway.body as { price_wst: number | null; missing: { says: string }[] };
    expect(body.price_wst).toBeNull();
    await waitFor(() => expect(screen.getByTestId('deliverable-price').textContent).toBe(
      `Not priced: ${body.missing.map(m => m.says).join('; ')}.`));
    expect(screen.getByTestId('deliverable-price').textContent).toContain('no cost has been declared');
  });

  it('final: the price recomputed from the declared cost, with the server\'s basis', async () => {
    serve(captured.price_final);
    await openIt();
    const body = captured.price_final.body as { price_wst: number; currency: string; basis: string };
    await waitFor(() => expect(screen.getByTestId('deliverable-price').textContent).toBe(
      `Price: ${body.price_wst} ${body.currency}. ${body.basis}`));
  });
});
