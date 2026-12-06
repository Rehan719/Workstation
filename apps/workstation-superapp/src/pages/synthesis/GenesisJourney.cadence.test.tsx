// W1976g (F06, part 7) - the Board Pack says, on each layer's chip, the basis the pack gives that layer, so a refresh
// of the strategic layer (its id, time and the trigger that fired it) reaches a reader (W585). Rendered against the
// routes' own answers on a fresh store with no model installed (GenesisJourney.cadence.fixture.json, captured by
// w1976g_cadence_capture.py: a made-up idea's journey on the native floor; the entity established in a second step with a
// made-up name and the founder's second confirmation; its strategic layer refreshed once by a made-up signal through the
// cadence's own writer, in the capture's process; then the Board Pack assembled for it). The establish stream is refused
// here, so the page takes the blocking establish, as it does on any stream failure.
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import React from 'react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from './GenesisJourney.cadence.fixture.json';
import { GenesisJourney } from './GenesisJourney';

const c = captured as unknown as Record<string, any>;

function serve() {
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
    const reply = (status: number, body: unknown) => ({ ok: status < 400, status, json: async () => body, clone() { return this; } });
    if (url === '/api/v1/genesis/journey' && init?.method === 'POST') return reply(200, c.journey);
    if (url === '/api/v1/economy/entity-types') return reply(200, c.entity_types);
    if (url === '/api/v1/genesis/price') return reply(200, c.price);
    if (url === '/api/v1/genesis/establish/stream') return reply(503, { detail: 'the establish stream is not served here' });
    if (url === '/api/v1/genesis/establish' && init?.method === 'POST') return reply(200, c.establish);
    if (url === `/api/v1/vsb/${c.establish.vsb_id}/board-pack` && init?.method === 'POST') return reply(200, c.pack);
    return reply(200, {});
  }));
}

describe('GenesisJourney: each Board Pack layer carries its basis, and a refresh reaches it (captured)', () => {
  afterEach(() => { vi.unstubAllGlobals(); localStorage.clear(); });

  it('the strategic layer\'s chip carries the refresh it was assembled from, and every layer its own basis', async () => {
    serve();
    render(<MemoryRouter><GenesisJourney /></MemoryRouter>);
    fireEvent.change(screen.getByPlaceholderText(/Describe the problem to solve/), { target: { value: c.request.problem } });
    fireEvent.click(screen.getByRole('button', { name: c.request.domain }));
    fireEvent.click(screen.getByText('Launch Genesis Journey'));
    await screen.findByTestId(`rail-state-${1}`);
    fireEvent.change(screen.getByLabelText('Name for the enterprise'), { target: { value: 'W1976g made up: Repair Cafe' } });
    fireEvent.click(screen.getByRole('checkbox', { name: 'I understand that no AI model wrote any of this, and I want to establish the enterprise anyway' }));
    fireEvent.click(screen.getByText('Establish VSB IDBO Entity'));
    fireEvent.click(await screen.findByRole('button', { name: /Assemble Board Pack/ }));
    const ls = c.pack.layers_state as Record<string, { holds?: string; basis?: string }>;
    await waitFor(() => expect(within(screen.getByTestId('pack-layer-chips')).getByText(`strategic: ${ls.strategic.holds ?? 'not stated'}`)).toBeTruthy());
    const chips = within(screen.getByTestId('pack-layer-chips'));
    expect(Object.keys(ls).sort()).toEqual(['action_plan', 'constitutional', 'operational', 'strategic']);
    for (const [k, v] of Object.entries(ls)) {
      expect(chips.getByText(`${k}: ${v.holds ?? 'not stated'}`).getAttribute('title')).toBe(v.basis || 'no basis is recorded for this layer');
    }
    const strategic = chips.getByText(`strategic: ${ls.strategic.holds ?? 'not stated'}`).getAttribute('title') ?? '';
    expect(strategic).toContain(c.refresh.id);
    expect(strategic).toContain('fired on signal');
  });
});
