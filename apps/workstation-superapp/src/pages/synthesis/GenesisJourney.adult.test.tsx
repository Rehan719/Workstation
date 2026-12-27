// W1261 (the Owner's ruling 4 of 2026-11-27) — Genesis's confirmation that the learners are adults, rendered.
//
// An education journey may use an external AI model only when the person confirms that the learners are adults and that
// no child's details were entered. Genesis shows that confirmation when the domain is education, and only then:
// unticked when it appears, sent with the one journey it was ticked for (and with that journey's own establishment,
// while the idea on the page is still the one it was sent with), unticked again as that journey is sent, and unticked
// when the domain changes. Nothing of it is kept. This mounts the
// real page against the journey route's captured answer (GenesisJourney.fixture.json) and reads what each POST carried.
//
// CHANGED ON PURPOSE by the Owner's ruling of 27 December 2026 ("Yes, tick each request"): the confirmation is part of the
// one tick box a request needs (components/SendOutside.tsx), shown only when an outside AI is turned on and a tick could
// send something. These tests say so to the page (setSendState), as the server would; the last says what is shown without.
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { ADULT_LEARNERS_CONFIRMATION } from '../../components/AdultLearnersConfirm';
import { setSendState } from '../../lib/sendOutside';
import captured from './GenesisJourney.fixture.json';
import { GenesisJourney } from './GenesisJourney';
//  AdultLearnersConfirm builds its ids from the testId the page passes ('adult-learners'), so they are built here too
const ADULT = 'adult-learners';

function serve(possible = true) {
  setSendState(possible ? { possible, to: 'anthropic',
    doors: ['POST /api/v1/genesis/journey', 'POST /api/v1/genesis/establish/stream'] } : null);
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
    const reply = (status: number, body: unknown) => ({ ok: status < 400, status, json: async () => body });
    if (url === '/api/v1/genesis/journey' && init?.method === 'POST') return reply(200, JSON.parse(JSON.stringify(captured.journey)));
    if (url === '/api/v1/economy/entity-types') return reply(200, captured.entity_types);
    if (url === '/api/v1/genesis/price') return reply(200, captured.price);
    //  the stream is refused here, so the page takes the blocking establish, as it does on any stream failure
    if (url === '/api/v1/genesis/establish/stream') return reply(503, { detail: 'the establish stream is not served here' });
    if (url === '/api/v1/genesis/establish' && init?.method === 'POST') return reply(200, captured.establish);
    return reply(200, {});
  }));
}

function mount(domain: string) {
  render(
    <MemoryRouter initialEntries={[`/genesis?domain=${domain}`]}>
      <GenesisJourney />
    </MemoryRouter>,
  );
}

//  the journey's own box; the establishment is a request of its own and has its own (testId 'establish-adult-learners')
const box = () => screen.queryByTestId(`${ADULT}-box`) as HTMLInputElement | null;
const said = () => document.querySelector(`label:has([data-testid="${ADULT}-box"])`)?.textContent ?? '';
const posted = (path: string) => vi.mocked(fetch).mock.calls
  .filter(([u, i]) => u === path && i?.method === 'POST').map(([, i]) => JSON.parse(String(i?.body)));

async function launch() {
  fireEvent.change(screen.getByPlaceholderText(/Describe the problem to solve/), { target: { value: captured.request.problem } });
  const before = posted('/api/v1/genesis/journey').length;
  fireEvent.click(screen.getByText('Launch Genesis Journey'));
  await waitFor(() => expect(posted('/api/v1/genesis/journey')).toHaveLength(before + 1));
  await screen.findByTestId(`rail-state-${1}`);   // the rail's ids are built per tile, as the page builds them
  return posted('/api/v1/genesis/journey')[before];
}

describe('Genesis, the confirmation that the learners are adults, rendered', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    setSendState(null);
  });

  it('shows for education only, unticked, goes with one journey and its establishment, and is unticked as it is sent', async () => {
    serve();
    mount('education');
    expect(box()?.checked).toBe(false);
    expect(said()).toContain(ADULT_LEARNERS_CONFIRMATION);
    expect(screen.getByTestId(`${ADULT}-said`).textContent).toContain('Not ticked, so this journey is answered on this platform only');
    fireEvent.click(box() as HTMLInputElement);
    expect(box()?.checked).toBe(true);
    const first = await launch();
    expect([first.domain, first.adult_learners_confirmed]).toEqual(['education', true]);
    expect(box()?.checked).toBe(false);
    //  the journey's own establishment carries what that journey was sent with
    const name = screen.queryByLabelText('Name for the enterprise');
    if (name) fireEvent.change(name, { target: { value: 'w1261 adult learning circle' } });
    //  W1504 - the captured journey was answered by the fallback alone: the second confirmation is given first
    fireEvent.click(screen.getByRole('checkbox', { name: 'I understand that no AI model wrote any of this, and I want to establish the enterprise anyway' }));
    fireEvent.click(screen.getByText('Establish VSB IDBO Entity'));
    await waitFor(() => expect(posted('/api/v1/genesis/establish')).toHaveLength(1));
    expect(posted('/api/v1/genesis/establish/stream')[0].adult_learners_confirmed).toBe(true);
    expect(posted('/api/v1/genesis/establish')[0].adult_learners_confirmed).toBe(true);
    expect((screen.queryByTestId('establish-adult-learners-box') as HTMLInputElement | null)?.checked ?? false).toBe(false);
    //  the next journey asks again: sent unticked, it says false
    const second = await launch();
    expect(second.adult_learners_confirmed).toBe(false);
  });

  it('goes with an establishment only while the idea is the one its journey was sent with', async () => {
    serve();
    mount('education');
    fireEvent.click(box() as HTMLInputElement);
    const first = await launch();
    expect(first.adult_learners_confirmed).toBe(true);
    //  the idea is changed after the journey: what would be established now is not what the tick was given for
    fireEvent.change(screen.getByPlaceholderText(/Describe the problem to solve/),
      { target: { value: `${captured.request.problem} w1261 changed after the journey.` } });
    const name = screen.queryByLabelText('Name for the enterprise');
    if (name) fireEvent.change(name, { target: { value: 'w1261 adult learning circle' } });
    //  W1504 - the captured journey was answered by the fallback alone: the second confirmation is given first
    fireEvent.click(screen.getByRole('checkbox', { name: 'I understand that no AI model wrote any of this, and I want to establish the enterprise anyway' }));
    fireEvent.click(screen.getByText('Establish VSB IDBO Entity'));
    await waitFor(() => expect(posted('/api/v1/genesis/establish')).toHaveLength(1));
    expect(posted('/api/v1/genesis/establish/stream')[0].adult_learners_confirmed).toBe(false);
    expect(posted('/api/v1/genesis/establish')[0].adult_learners_confirmed).toBe(false);
  });

  it('is unticked when the domain changes, and no other domain shows it or sends it ticked', async () => {
    serve();
    mount('education');
    fireEvent.click(box() as HTMLInputElement);
    expect(box()?.checked).toBe(true);
    fireEvent.click(screen.getByRole('button', { name: 'science' }));
    expect(box()).toBeNull();
    fireEvent.click(screen.getByRole('button', { name: 'education' }));
    expect(box()?.checked).toBe(false);
    for (const d of ['care', 'religion', 'science']) {
      fireEvent.click(screen.getByRole('button', { name: d }));
      expect(box()).toBeNull();
      //  care and religion never leave (ruling 4 of 27 November 2026): no box at all is offered for them
      expect(!!screen.queryByTestId('send-outside')).toBe(d === 'science');
      const body = await launch();
      expect([body.domain, body.adult_learners_confirmed]).toEqual([d, false]);
    }
  });
  it('is not shown when no send is possible, and the journey then says the learners are not confirmed', async () => {
    serve(false);
    mount('education');
    expect(box()).toBeNull();
    expect((await launch()).adult_learners_confirmed).toBe(false);
  });
});
