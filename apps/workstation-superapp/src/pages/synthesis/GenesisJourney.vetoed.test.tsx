// W1976e (F06, part 5) - a Genesis journey whose every candidate the section 11 screen vetoed (W485, FU-097) says that
// no approach was selected and nothing can be established, and offers nothing to establish. Rendered against the journey
// route's own answer (GenesisJourney.vetoed.fixture.json, captured by w1976e_journey_capture.py: W485's made-up idea,
// asked as this page asks it, on a fresh store with no model installed); the entity types and the price, which the page
// reads beside it, as GenesisJourney.gates.fixture.json holds them (w1738_capture.py, w1824_recapture.py).
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';

import vetoed from './GenesisJourney.vetoed.fixture.json';
import gates from './GenesisJourney.gates.fixture.json';
import { GenesisJourney } from './GenesisJourney';

// eslint-disable-next-line @typescript-eslint/no-explicit-any
const reply = (status: number, body: unknown): any => ({ ok: status < 400, status, statusText: status < 400 ? 'OK' : 'Not Found',
  json: async () => JSON.parse(JSON.stringify(body)) });

function serve() {
  const posted: unknown[] = [];
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
    if (url === '/api/v1/genesis/journey' && init?.method === 'POST') { posted.push(JSON.parse(String(init.body))); return reply(200, vetoed.journey); }
    if (url === '/api/v1/economy/entity-types') return reply(200, gates.entity_types);
    if (url === '/api/v1/genesis/price') return reply(200, gates.price);
    return reply(404, { detail: `not served here: ${url}` });
  }));
  return posted;
}

describe('Genesis, a journey the screen vetoed', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    localStorage.clear();
  });

  it('a journey whose every candidate was vetoed says nothing can be established, and offers nothing to establish', async () => {
    const posted = serve();
    render(<MemoryRouter initialEntries={['/genesis']}><GenesisJourney /></MemoryRouter>);
    fireEvent.change(screen.getByPlaceholderText(/Describe the problem to solve/), { target: { value: vetoed.request.problem } });
    fireEvent.click(screen.getByRole('button', { name: vetoed.request.domain }));
    fireEvent.click(screen.getByText('Launch Genesis Journey'));
    expect(vetoed.journey.status).toBe('blocked_by_screen');
    await waitFor(() => expect(screen.getByTestId('establish-blocked').textContent?.replace(/\s+/g, ' ').trim()).toBe(
      'Every candidate was vetoed by the §11 screen, so no approach was selected and no enterprise can be established from this journey.'));
    const button = screen.getByRole('button', { name: /Blocked — nothing to establish/ });
    expect((button as HTMLButtonElement).disabled).toBe(true);
    expect(posted).toEqual([vetoed.request]);
  }, 20000);
});
