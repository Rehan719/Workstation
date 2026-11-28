// W1504 (R9-07, the retest's finding 2) — Genesis asks a second, explicit confirmation before it establishes an
// enterprise from a journey no AI model wrote.
//
// When every call of a journey was served by the fallback (its answer carries no_model), the page says so in plain words
// above the establish button, and the button waits until the person ticks, for that journey, that they want it
// established anyway; the establishment then carries the tick, and the server refuses one without it (409). A journey a
// model answered asks nothing more. The one-call path (establish on completion) is refused by the server on a journey
// no model wrote, and the page then offers the same confirmation, establishing in a second step. This mounts the real
// page against the journey route's captured answer (GenesisJourney.fixture.json, captured on the floor) and reads what
// is shown and what each POST carried. Every name and id here is made up.
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from './GenesisJourney.fixture.json';
import { GenesisJourney } from './GenesisJourney';

const SAID = 'No AI model wrote any of this journey. Every step above is the fallback, which repeats your own words '
  + 'under its headings.';
const WHAT = 'An enterprise established from it keeps only your own words, registered with its body pending: the '
  + 'sections a model would write wait for one. So establishing it asks you to confirm a second time.';
const NEEDED = 'Tick the box to establish it. Nothing is registered until you do.';
const NOT_REGISTERED = 'It was not registered on completion: an enterprise is established from a journey no model wrote '
  + 'only after this second confirmation.';
const TICK = 'I understand that no AI model wrote any of this, and I want to establish the enterprise anyway';

// eslint-disable-next-line @typescript-eslint/no-explicit-any
function serve(edits: ((j: any, n: number) => void)[] = []) {
  let n = 0;
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
    const reply = (status: number, body: unknown) => ({ ok: status < 400, status, json: async () => body });
    if (url === '/api/v1/genesis/journey' && init?.method === 'POST') {
      const journey = JSON.parse(JSON.stringify(captured.journey));
      for (const e of edits) e(journey, n);
      n += 1;
      return reply(200, journey);
    }
    if (url === '/api/v1/economy/entity-types') return reply(200, captured.entity_types);
    if (url === '/api/v1/genesis/price') return reply(200, captured.price);
    //  the stream is refused here, so the page takes the blocking establish, as it does on any stream failure
    if (url === '/api/v1/genesis/establish/stream') return reply(503, { detail: 'w1504 made up: the stream is not served here' });
    if (url === '/api/v1/genesis/establish' && init?.method === 'POST') return reply(200, captured.establish);
    return reply(200, {});
  }));
}
// eslint-disable-next-line @typescript-eslint/no-explicit-any
const posted = (path: string): any[] => vi.mocked(fetch).mock.calls
  .filter(([u, i]) => u === path && i?.method === 'POST').map(([, i]) => JSON.parse(String(i?.body)));
const establishButton = () => screen.getByText('Establish VSB IDBO Entity').closest('button') as HTMLButtonElement;
const tick = () => screen.queryByRole('checkbox', { name: TICK }) as HTMLInputElement | null;

async function journey(oneCall = false) {
  fireEvent.change(screen.getByPlaceholderText(/Describe the problem to solve/), { target: { value: captured.request.problem } });
  fireEvent.click(screen.getByRole('button', { name: captured.request.domain }));   // W1254 - no domain is chosen for the person
  if (oneCall) {
    fireEvent.click(screen.getByLabelText('Establish a VSB on completion'));
    fireEvent.change(screen.getByLabelText('Enterprise name'), { target: { value: 'W1504 Made Up Repairs' } });
  }
  const before = posted('/api/v1/genesis/journey').length;
  fireEvent.click(screen.getByText(oneCall ? 'Launch Journey → Establish VSB' : 'Launch Genesis Journey'));
  await waitFor(() => expect(posted('/api/v1/genesis/journey')).toHaveLength(before + 1));
  await screen.findByTestId(`rail-state-${1}`);   // the rail's ids are built per tile, as the page builds them
}

function mount() {
  render(<MemoryRouter initialEntries={['/genesis']}><GenesisJourney /></MemoryRouter>);
}

describe('Genesis asks a second time before it establishes from a journey no model wrote (W1504)', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    localStorage.clear();
  });

  it('says so above the button in plain words, and registers nothing until the person ticks it', async () => {
    serve();
    mount();
    await journey();
    expect(captured.journey.no_model).toBeTruthy();
    const box = screen.getByTestId('genesis-floor-confirm');
    expect(screen.getByTestId('genesis-floor-confirm-said').textContent).toBe(SAID);
    expect(screen.getByTestId('genesis-floor-confirm-what').textContent).toBe(WHAT);
    expect(screen.getByTestId('genesis-floor-confirm-needed').textContent).toBe(NEEDED);
    expect(screen.queryByTestId('genesis-floor-confirm-not-registered')).toBeNull();
    //  the confirmation comes before the button it governs
    expect(box.compareDocumentPosition(establishButton()) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(tick()?.checked).toBe(false);
    //  named, but not confirmed: the button waits, and a click sends nothing
    fireEvent.change(screen.getByLabelText('Name for the enterprise'), { target: { value: 'W1504 Made Up Repairs' } });
    expect(establishButton().disabled).toBe(true);
    fireEvent.click(establishButton());
    expect(posted('/api/v1/genesis/establish/stream')).toEqual([]);
    expect(posted('/api/v1/genesis/establish')).toEqual([]);
    //  confirmed: the establishment carries the tick, on the stream and on the blocking route it falls back to
    fireEvent.click(tick() as HTMLInputElement);
    expect(tick()?.checked).toBe(true);
    expect(screen.queryByTestId('genesis-floor-confirm-needed')).toBeNull();
    expect(establishButton().disabled).toBe(false);
    fireEvent.click(establishButton());
    await waitFor(() => expect(posted('/api/v1/genesis/establish')).toHaveLength(1));
    expect(posted('/api/v1/genesis/establish/stream').map(b => [b.floor_served_confirmed, b.journey_id]))
      .toEqual([[true, captured.journey.journey_id]]);
    expect(posted('/api/v1/genesis/establish').map(b => [b.floor_served_confirmed, b.journey_id]))
      .toEqual([[true, captured.journey.journey_id]]);
  }, 15000);   // a whole page and a journey: more than the default five seconds on a loaded runner

  it('a journey a model answered asks nothing more, and its establishment says no confirmation was given', async () => {
    serve([j => { j.no_model = null; j.ai_provenance.served_by = { 'ollama:w1504-made-up': 14 }; }]);
    mount();
    await journey();
    expect(screen.queryByTestId('genesis-floor-confirm')).toBeNull();
    expect(tick()).toBeNull();
    fireEvent.change(screen.getByLabelText('Name for the enterprise'), { target: { value: 'W1504 Made Up Repairs' } });
    expect(establishButton().disabled).toBe(false);
    fireEvent.click(establishButton());
    await waitFor(() => expect(posted('/api/v1/genesis/establish')).toHaveLength(1));
    expect(posted('/api/v1/genesis/establish')[0].floor_served_confirmed).toBe(false);
  }, 15000);

  it('the one-call path: the server registered nothing, and the page asks the confirmation before the second step', async () => {
    //  the journey route's answer when establish on completion met a journey no model wrote (agentic_core/api/genesis.py)
    serve([j => {
      j.established_vsb = { error: 'not established: no AI model wrote any of this journey, and establishing an entity '
        + 'from it needs a second confirmation', needs_confirmation: 'floor_served_unconfirmed' };
      j.enterprise_established = false;
    }]);
    mount();
    await journey(true);
    expect(posted('/api/v1/genesis/journey')[0].establish).toBe(true);
    expect(posted('/api/v1/genesis/journey')[0].floor_served_confirmed).toBeUndefined();   // never sent unasked
    expect(screen.getByTestId('genesis-floor-confirm-not-registered').textContent).toBe(NOT_REGISTERED);
    expect(screen.getByTestId('genesis-floor-confirm-said').textContent).toBe(SAID);
    expect(establishButton().disabled).toBe(true);
    fireEvent.click(tick() as HTMLInputElement);
    expect(establishButton().disabled).toBe(false);
    fireEvent.click(establishButton());
    await waitFor(() => expect(posted('/api/v1/genesis/establish')).toHaveLength(1));
    expect([posted('/api/v1/genesis/establish')[0].floor_served_confirmed, posted('/api/v1/genesis/establish')[0].name])
      .toEqual([true, 'W1504 Made Up Repairs']);
  }, 15000);

  it('the tick is the one journey\'s it was given for: the next journey asks again', async () => {
    serve([(j, n) => { j.journey_id = `jny-w1504madeup${n}`; }]);
    mount();
    await journey();
    fireEvent.change(screen.getByLabelText('Name for the enterprise'), { target: { value: 'W1504 Made Up Repairs' } });
    fireEvent.click(tick() as HTMLInputElement);
    expect(establishButton().disabled).toBe(false);
    await journey();
    await waitFor(() => expect(tick()?.checked).toBe(false));
    expect(screen.getByTestId('genesis-floor-confirm-needed').textContent).toBe(NEEDED);
    expect(establishButton().disabled).toBe(true);
  }, 15000);
});
