// W1736 and W1757 (merged round M19) — Genesis's establishment, rendered against its routes' own answers.
//
// W1736 (FU-1869): one journey establishes one entity. When the establishment stream is cut before its complete frame,
// the page falls back to the blocking establish with the same body; the server now answers a journey already
// established with a 409 naming the entity it made (captured from the route: GenesisJourney.fixture.json's
// establish_repeat, by S/w1736_capture.py). The page says that journey already established that entity and nothing new
// was made, with a link to open it, never "Establishment failed"; every other 409 is said as before.
// W1757 (FU-1868): beside the form the page draws the server's sentence that no company is formed
// (entity_types.no_company_formed), and the establishment's own answer says it under the entity (establish.no_company_formed).
// Every name and id here is made up or captured.
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from './GenesisJourney.fixture.json';
import { GenesisJourney } from './GenesisJourney';

const TICK = 'I understand that no AI model wrote any of this, and I want to establish the enterprise anyway';

// eslint-disable-next-line @typescript-eslint/no-explicit-any
const reply = (status: number, body: unknown): any => {
  const r = { ok: status < 400, status, json: async () => JSON.parse(JSON.stringify(body)), clone: () => reply(status, body) };
  return r;
};

//  a stream that sends its first frame and is then cut: no complete frame arrives
const cutStream = () => {
  const frame = new TextEncoder().encode(`data: ${JSON.stringify({ stage: 'init', label: 'Establishment Initiated', content: 'w1736 made up' })}\n\n`);
  let sent = false;
  return { ok: true, status: 200, body: { getReader: () => ({ read: async () => (sent ? { done: true, value: undefined } : (sent = true, { done: false, value: frame })) }) } };
};

function serve(establish: () => unknown) {
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
    if (url === '/api/v1/genesis/journey' && init?.method === 'POST') return reply(200, captured.journey);
    if (url === '/api/v1/economy/entity-types') return reply(200, captured.entity_types);
    if (url === '/api/v1/genesis/price') return reply(200, captured.price);
    if (url === '/api/v1/genesis/establish/stream') return cutStream();
    if (url === '/api/v1/genesis/establish' && init?.method === 'POST') return establish();
    return reply(200, {});
  }));
}

async function journeyThenEstablish() {
  render(<MemoryRouter initialEntries={['/genesis']}><GenesisJourney /></MemoryRouter>);
  fireEvent.change(screen.getByPlaceholderText(/Describe the problem to solve/), { target: { value: captured.request.problem } });
  fireEvent.click(screen.getByRole('button', { name: captured.request.domain }));
  fireEvent.click(screen.getByText('Launch Genesis Journey'));
  await screen.findByTestId(`rail-state-${1}`);
  fireEvent.change(screen.getByLabelText('Name for the enterprise'), { target: { value: 'W1736 Made Up Shelf' } });
  fireEvent.click(screen.getByRole('checkbox', { name: TICK }));
  fireEvent.click(screen.getByText('Establish VSB IDBO Entity'));
}

// eslint-disable-next-line @typescript-eslint/no-explicit-any
const posted = (path: string): any[] => vi.mocked(fetch).mock.calls
  .filter(([u, i]) => u === path && i?.method === 'POST').map(([, i]) => JSON.parse(String(i?.body)));

describe('Genesis establishes one entity from one journey, and says no company is formed (M19: W1736, W1757)', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    localStorage.clear();
  });

  it('a cut stream, then the fallback answered "already established": the entity is named with a link, no failure', async () => {
    const rep = captured.establish_repeat;
    serve(() => reply(rep.status, rep.body));
    await journeyThenEstablish();
    await waitFor(() => expect(screen.getByTestId('genesis-already-established').textContent).toContain(rep.body.detail.message));
    expect(rep.body.detail.message).toContain(rep.body.detail.vsb_id);
    expect(rep.body.detail.message).toContain('nothing new was made');
    expect(posted('/api/v1/genesis/establish/stream')).toHaveLength(1);
    expect(posted('/api/v1/genesis/establish').map(b => b.journey_id)).toEqual([captured.journey.journey_id]);
    expect(document.body.textContent).not.toContain('Establishment failed');
    expect(screen.getByTestId('genesis-already-established-open').textContent).toContain('Open it');
  }, 15000);

  it('any other 409 is still said as a failure, with its reason', async () => {
    serve(() => reply(409, { detail: { message: 'w1736 made up: the stated parent is not on the living roster' } }));
    await journeyThenEstablish();
    await waitFor(() => expect(document.body.textContent).toContain('Establishment failed (HTTP 409)'));
    expect(document.body.textContent).toContain('the stated parent is not on the living roster');
    expect(screen.queryByTestId('genesis-already-established')).toBeNull();
  }, 15000);

  it('the form step and the establishment summary draw the server\'s sentence that no company is formed', async () => {
    serve(() => reply(200, captured.establish));
    await journeyThenEstablish();
    const said = captured.entity_types.no_company_formed;
    expect(said).toContain('forms no company');
    await waitFor(() => expect(screen.getByTestId('genesis-vsb-no-company-formed').textContent).toBe(captured.establish.no_company_formed));
    expect(captured.establish.no_company_formed).toBe(said);
  }, 15000);

  it('beside the form, before anything is established, the sentence is the server\'s', async () => {
    serve(() => reply(200, captured.establish));
    render(<MemoryRouter initialEntries={['/genesis']}><GenesisJourney /></MemoryRouter>);
    fireEvent.change(screen.getByPlaceholderText(/Describe the problem to solve/), { target: { value: captured.request.problem } });
    fireEvent.click(screen.getByRole('button', { name: captured.request.domain }));
    fireEvent.click(screen.getByText('Launch Genesis Journey'));
    await screen.findByTestId(`rail-state-${1}`);
    await waitFor(() => expect(screen.getByTestId('genesis-no-company-formed').textContent).toBe(captured.entity_types.no_company_formed));
  }, 15000);
});
