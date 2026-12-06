// W1976e (F06, part 5) - the Genesis journey's quality bar in plain words (W1257: the "§10 bar:" chip is a technical
// label; the sentence a person reads says how many of the bar's points the platform itself checked), rendered against
// the journey route's own answer (GenesisJourney.gates.fixture.json, captured by w1738_capture.py and re-captured by
// w1824_recapture.py: one journey of a
// made-up problem on a fresh store with no model installed). The figures are the answer's; the words are the page's.
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from './GenesisJourney.gates.fixture.json';
import { GenesisJourney } from './GenesisJourney';

// eslint-disable-next-line @typescript-eslint/no-explicit-any
const reply = (status: number, body: unknown): any => ({ ok: status < 400, status, statusText: status < 400 ? 'OK' : 'Not Found',
  json: async () => JSON.parse(JSON.stringify(body)) });

function serve() {
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
    if (url === '/api/v1/genesis/journey' && init?.method === 'POST') return reply(200, captured.journey);
    if (url === '/api/v1/economy/entity-types') return reply(200, captured.entity_types);
    if (url === '/api/v1/genesis/price') return reply(200, captured.price);
    return reply(404, { detail: `not served here: ${url}` });
  }));
}

describe('Genesis says the quality bar in plain words, from the journey\'s own figures', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    localStorage.clear();
  });

  it('a journey says how many of the bar\'s points the platform itself checked, how many rest on the run\'s own word, and how many were not checked', async () => {
    serve();
    render(<MemoryRouter initialEntries={['/genesis']}><GenesisJourney /></MemoryRouter>);
    fireEvent.change(screen.getByPlaceholderText(/Describe the problem to solve/), { target: { value: captured.request.problem } });
    fireEvent.click(screen.getByRole('button', { name: captured.request.domain }));
    fireEvent.click(screen.getByText('Launch Genesis Journey'));
    const bar = captured.journey.quality_assurance.quality.bar_measured;
    expect([bar.measured, bar.attested, bar.total]).toEqual([0, 1, 16]);
    await waitFor(() => expect(screen.getByTestId('journey-quality-plain').textContent).toBe(
      'Quality: the platform itself checked 0 of the 16 quality points; 1 rests only on what the run reported about itself; '
      + '15 were not checked. Turn on "Show technical details" at the top of the page to see the quality record\'s own figures.'));
  }, 20000);
});
