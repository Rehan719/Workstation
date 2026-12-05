// W1825 (merged round M45, P5.10 clause 6) - the economy page, opened on the entity the one-tenant journey left, runs
// a cycle on what the entity recorded and says the sale it took, naming its receipt.
//
// Mounted against every read the page makes for the entity after its deliverable was sold through the marketplace
// (VSBEconomy.journey.fixture.json, captured by scripts/round_tools/captures/w1824_capture.py with sign-in on only by
// monkeypatch), and the cycle route's answer for a cycle run with no figure stated, which took the sale's revenue and
// cost events once. The person chooses to run on what was recorded; no figure is sent.
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from './VSBEconomy.journey.fixture.json';
import { VSBEconomy } from './VSBEconomy';

type Answer = { status: number; body: unknown };
const answers = captured.answers as Record<string, Answer>;

function serve() {
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
    const a = url === '/api/v1/economy/cycle' && init?.method === 'POST' ? captured.cycle : answers[url];
    if (!a) return { ok: false, status: 404, statusText: 'Not Found', json: async () => ({ detail: `not served here: ${url}` }) };
    return { ok: a.status < 400, status: a.status, statusText: '', json: async () => a.body };
  }));
}

describe('the economy page runs a cycle on what the entity recorded and names the sale\'s receipt (W1825)', () => {
  afterEach(() => {
    vi.restoreAllMocks();
    vi.unstubAllGlobals();
  });

  it('sends no figure, and says in the server\'s words what the cycle took, naming the receipt', async () => {
    serve();
    render(<MemoryRouter initialEntries={[`/economy?vsb=${captured.vsb_id}`]}><VSBEconomy /></MemoryRouter>);
    fireEvent.click(await screen.findByTestId('cycle-from-recorded'));
    fireEvent.click(screen.getByText('Run Metabolic Cycle'));
    const intake = (captured.cycle.body as { intake: { said: string; events: { receipt_id: string }[] } }).intake;
    await waitFor(() => expect(screen.getByTestId('cycle-intake-said').textContent).toBe(intake.said));
    expect(intake.said).toContain(intake.events[0].receipt_id);
    const sent = vi.mocked(fetch).mock.calls.filter(([u, i]) => u === '/api/v1/economy/cycle' && i?.method === 'POST')
      .map(([, i]) => JSON.parse(String(i?.body)));
    expect(sent).toEqual([{ vsb_id: captured.vsb_id, entity_type: 'waqf_ltd_hybrid' }]);
  });
});
