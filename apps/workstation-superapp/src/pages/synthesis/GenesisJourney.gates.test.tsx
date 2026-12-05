// W1738 (merged round M23; FU-399 part 112, P3.30) — Genesis's gate list, template notes and attach line, rendered
// against the routes' own answers.
//
// test_p3b_r4 holds these three by reading the page's source (its D2, D7 and D9 legs; the scans stay). Here the real
// page is mounted against what the routes answered for a journey and the entity established from it on a fresh store
// with no model installed (GenesisJourney.gates.fixture.json, captured by S/w1738_capture.py, never typed): the web
// app's and the phone app's template notes are the server's own sentences, the review gates say what a gate holds
// from the server's list in its words, a refused gates read is said as refused, and the attach control's sentence
// agrees with what it accepts. Every name and id here is made up or captured.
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

describe('Genesis says what a gate holds, what each generated app is and what it does not read, in the server\'s words (M23: W1738)', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    localStorage.clear();
  });

  it('the web app\'s and the phone app\'s template notes are the server\'s sentences', async () => {
    serve();
    await establish();
    fireEvent.click(screen.getByText('Generate interactive Web app'));
    await waitFor(() => expect(screen.getByTestId('webapp-template-note').textContent?.trim()).toBe(captured.webapp.note));
    expect(captured.webapp.note).toContain('STANDARD TEMPLATE');
    fireEvent.click(screen.getByText('Generate Phone app (PWA)'));
    await waitFor(() => expect(screen.getByTestId('pwa-template-note').textContent?.trim()).toBe(captured.mobile.note));
    expect(captured.mobile.note).toContain('STANDARD TEMPLATE');
  }, 20000);

  it('the gate list is the server\'s list, said with its basis', async () => {
    serve();
    await establish();
    fireEvent.click(screen.getByText('Human review gates (Mode 3)'));
    const holds = captured.gates.holds as string[];
    expect(holds.length).toBeGreaterThan(3);
    await waitFor(() => expect(screen.getByTestId('gates-holds').textContent).toContain(holds.join(' · ')));
    expect(screen.getByTestId('gates-holds').textContent).toContain(String(captured.gates.holds_basis));
    expect(screen.getByTestId('gates-holds').textContent).not.toContain('the list was not returned with this response');
  }, 20000);

  it('a refused gates read is said as refused, with the server\'s reason, and no list is drawn', async () => {
    serve({ gatesRefused: true });
    await establish();
    fireEvent.click(screen.getByText('Human review gates (Mode 3)'));
    const why = String((captured.gates_refused.body as { detail: string }).detail);
    await waitFor(() => expect(document.body.textContent).toContain(
      `Could not load review gates — Failed (HTTP ${captured.gates_refused.status}): ${why}`));
    expect(screen.queryByTestId('gates-holds')).toBeNull();
  }, 20000);

  it('the attach line says what is not read, and the control accepts nothing it says is not read', async () => {
    serve();
    render(<MemoryRouter initialEntries={['/genesis']}><GenesisJourney /></MemoryRouter>);
    await waitFor(() => expect(screen.getByTestId('attach-not-read').textContent).toContain('images, audio and video are not read'));
    const input = document.querySelector('input[type="file"]') as HTMLInputElement | null;
    expect(input).not.toBeNull();
    const accept = String(input?.getAttribute('accept') ?? '');
    expect(accept.length).toBeGreaterThan(0);
    for (const media of ['image/', 'audio/', 'video/', '.png', '.jpg', '.jpeg', '.gif', '.webp', '.mp3', '.mp4', '.wav']) {
      expect(accept).not.toContain(media);
    }
  }, 20000);
});
