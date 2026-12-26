// W1976f (F06, part 6) - the service contracts list says where each contract is in its lifecycle, rendered against the
// contract routes' own answers on a fresh store with no model installed (ServiceContracts.lifecycle.fixture.json,
// captured by w1976f_contracts_capture.py: two made-up entities; one contract accepted and delivered on the floor, the
// list read through its own route handler while that delivery ran; one accepted and then cancelled by the client; one
// left offered). A delivery in progress is said (W502); a withdrawn contract says who withdrew it and from what (W502);
// a delivery says no KPI check was made on it, with the route's basis (W672).
import { render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from './ServiceContracts.lifecycle.fixture.json';
import { ServiceContracts } from './ServiceContracts';

type Answer = { status: number; body: any };
const c = captured as unknown as Record<string, any>;

function serve(list: Answer) {
  vi.stubGlobal('fetch', vi.fn(async (url: string) => {
    const r: Answer = url === '/api/v1/economy/contracts' ? list : { status: 404, body: { detail: `not served in this test: ${url}` } };
    return { ok: r.status < 400, status: r.status, statusText: '', json: async () => r.body };
  }));
}
const mount = () => render(<ServiceContracts entities={c.entities} />);

describe('ServiceContracts: a delivery in progress, a withdrawal and a delivery with no KPI check (captured)', () => {
  afterEach(() => { vi.unstubAllGlobals(); });

  it('a contract whose delivery is running says the delivery is in progress', async () => {
    serve(c.during);
    mount();
    const row = c.during.body.contracts.find((x: any) => x.id === c.delivered_id);
    expect(row.delivering.since).toBeTruthy();
    await waitFor(() => expect(screen.getAllByTestId('contract-delivering')).toHaveLength(1));
    expect(screen.getByTestId('contract-delivering').textContent).toBe('delivery in progress');
  });

  it('a cancelled contract says who withdrew it and from what, and a delivery says no KPI check was made on it', async () => {
    serve(c.contracts);
    mount();
    const rows = c.contracts.body.contracts;
    const gone = rows.find((x: any) => x.id === c.cancelled_id);
    await waitFor(() => expect(screen.getAllByTestId('contract-withdrawn')).toHaveLength(1));
    expect(screen.getByTestId('contract-withdrawn').textContent).toBe(`${gone.status} by the ${gone.withdrawn.by} — from ${gone.withdrawn.from_status}`);
    const done = rows.find((x: any) => x.id === c.delivered_id);
    await waitFor(() => expect(screen.getByTestId('contract-kpi-gate').textContent).toBe('no KPI check on this delivery'));
    expect(screen.getByTestId('contract-kpi-gate').getAttribute('title')).toBe(done.delivery.kpi_gate.basis);
    expect(screen.queryByTestId('contract-delivering')).toBeNull();
  });

  it('a contract held because its brief carries the text says so and why, and no other does (G165, FU-3441)', async () => {
    const body = structuredClone(c.contracts.body);
    const said = 'Held: made-up words from the server. The record is kept as it was made.';
    body.contracts[0].not_for_sale = { held: true, said };
    serve({ status: 200, body });
    mount();
    await waitFor(() => expect(screen.getAllByTestId('contract-not-for-sale')).toHaveLength(1));
    expect(screen.getByTestId('contract-not-for-sale').textContent).toBe(said);
  });
});
