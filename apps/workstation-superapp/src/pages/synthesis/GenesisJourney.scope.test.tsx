// W1976g (F06, part 7) - Genesis says what a review gate does NOT do, beside the server's list of what it holds (W620,
// FU-483: the journey has already run, so no stage is paused; the gate vocabulary is its own list). The real page is
// mounted against what the routes answered for a journey and the entity established from it on a fresh store with no
// model installed (GenesisJourney.gates.fixture.json, captured by w1738_capture.py, re-captured by w1824_recapture.py; every name and id made up or
// captured). The establish stream is cut after its first frame, so the page takes the blocking establish.
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from './GenesisJourney.gates.fixture.json';
import { GenesisJourney } from './GenesisJourney';

const TICK = 'I understand that no AI model wrote any of this, and I want to establish the enterprise anyway';
const VID = captured.establish.vsb_id;

// eslint-disable-next-line @typescript-eslint/no-explicit-any
const reply = (status: number, body: unknown): any => {
  const r = { ok: status < 400, status, statusText: status < 400 ? 'OK' : 'Not Found',
              json: async () => JSON.parse(JSON.stringify(body)), clone: () => reply(status, body) };
  return r;
};

//  a stream that sends its first frame and is then cut: the page falls back to the blocking establish
const cutStream = () => {
  const frame = new TextEncoder().encode(`data: ${JSON.stringify({ stage: 'init', label: 'Establishment Initiated', content: 'w1738 made up' })}\n\n`);
  let sent = false;
  return { ok: true, status: 200, body: { getReader: () => ({ read: async () => (sent ? { done: true, value: undefined } : (sent = true, { done: false, value: frame })) }) } };
};

function serve(o: { gatesRefused?: boolean } = {}) {
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
    if (url === '/api/v1/genesis/journey' && init?.method === 'POST') return reply(200, captured.journey);
    if (url === '/api/v1/economy/entity-types') return reply(200, captured.entity_types);
    if (url === '/api/v1/genesis/price') return reply(200, captured.price);
    if (url === '/api/v1/genesis/establish/stream') return cutStream();
    if (url === '/api/v1/genesis/establish' && init?.method === 'POST') return reply(200, captured.establish);
    if (url === `/api/v1/vsb/${VID}/webapp` && init?.method === 'POST') return reply(200, captured.webapp);
    if (url === `/api/v1/vsb/${VID}/mobile` && init?.method === 'POST') return reply(200, captured.mobile);
    if (url === `/api/v1/vsb/${VID}/review-gates`) {
      return o.gatesRefused ? reply(captured.gates_refused.status, captured.gates_refused.body) : reply(200, captured.gates);
    }
    return reply(200, {});
  }));
}

async function establish() {
  render(<MemoryRouter initialEntries={['/genesis']}><GenesisJourney /></MemoryRouter>);
  fireEvent.change(screen.getByPlaceholderText(/Describe the problem to solve/), { target: { value: captured.request.problem } });
  fireEvent.click(screen.getByRole('button', { name: captured.request.domain }));
  fireEvent.click(screen.getByText('Launch Genesis Journey'));
  await screen.findByTestId(`rail-state-${1}`);
  fireEvent.change(screen.getByLabelText('Name for the enterprise'), { target: { value: 'W1738 Hall Bookings' } });
  fireEvent.click(screen.getByRole('checkbox', { name: TICK }));
  fireEvent.click(screen.getByText('Establish VSB IDBO Entity'));
  await screen.findByText('Human review gates (Mode 3)', {}, { timeout: 10000 });
}

describe('Genesis says a gate holds the movers, and does not pause the stage it is named after (captured)', () => {
  afterEach(() => { vi.unstubAllGlobals(); localStorage.clear(); });

  it('beside the server\'s list of what a gate holds, the page says no stage is paused and the gate vocabulary is its own list', async () => {
    serve();
    await establish();
    fireEvent.click(screen.getByText('Human review gates (Mode 3)'));
    await waitFor(() => expect(screen.getByTestId('gates-holds').textContent).toContain((captured.gates.holds as string[]).join(' · ')));
    expect(screen.getByTestId('gates-scope-note').textContent).toBe(
      'A gate does not pause the stage it is named after: the journey that composed this enterprise has already run. '
      + 'It holds the movers above. These eight gate stages are the gate vocabulary; the journey\'s own stages and a Project\'s three are different lists.');
    expect(captured.gates.lifecycle).toHaveLength(8);
  }, 20000);
});
