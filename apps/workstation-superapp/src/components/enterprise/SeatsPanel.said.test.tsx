// W1976g (F06, part 7) - an entity's seats say what they are in the server's sentences (W1800: the boundary, the basis
// and each fill's own sentence are drawn, and a vacant seat reads vacant), rendered against the seats route's own
// answer (SeatsPanel.fixture.json, captured by scripts/round_tools/captures/w2202_capture.py on a fresh store with
// made-up accounts, sign-in off).
import { render, screen, waitFor, within } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from './SeatsPanel.fixture.json';
import { SeatsPanel } from './SeatsPanel';

describe("SeatsPanel: the seats' sentences are the server's (captured)", () => {
  afterEach(() => { vi.unstubAllGlobals(); });

  it("draws the boundary and the basis as the route said them, and each seat's fill in the route's own sentence", async () => {
    const a = captured.signed_out;
    vi.stubGlobal('fetch', vi.fn(async () => ({ ok: true, status: 200, statusText: '', json: async () => a })));
    render(<SeatsPanel vsbId={captured.vsb_id} />);
    await waitFor(() => expect(screen.getByTestId('seats-boundary').textContent).toBe(a.boundary));
    expect(screen.getByTestId('seats-basis').textContent).toBe(a.basis);
    expect(a.basis).toBeTruthy();
    for (const s of a.seats) {
      expect(within(screen.getByTestId(`seat-${s.seat_id}`)).getByText(s.fill.said, { exact: false })).toBeTruthy();
    }
    expect(screen.getByTestId('seats-vacant-count').textContent).toBe(`${a.vacant} of ${a.seats.length} seats vacant`);
    expect(a.seats.filter(s => s.fill.kind === 'none').length).toBe(a.vacant);
  });
});
