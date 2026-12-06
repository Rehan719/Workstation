// W1976f (F06, part 6) - a Genesis journey's Develop stage and the Board Pack of the entity it established, rendered
// against the routes' own answers on a fresh store with no model installed (GenesisJourney.pack.fixture.json, captured
// by w1976f_genesis_capture.py: a made-up idea's journey on the native floor; the entity established in a second step
// with a made-up name and the founder's second confirmation; the Board Pack assembled for it). The Develop card (phase 2, opened
// as a person opens it) says whether its artefact checks out in the journey's words (W597); the pack says the entity's section 11 verdict apart
// from the pack's own and what the pack's verdict read (W485), which layers hold content and how many are empty (W496),
// and its version (W471). The establish stream is refused here, so the page takes the blocking establish, as it does
// on any stream failure.
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from './GenesisJourney.pack.fixture.json';
import { GenesisJourney } from './GenesisJourney';

const c = captured as unknown as Record<string, any>;

function serve() {
  const posted: string[] = [];
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
    const reply = (status: number, body: unknown) => ({ ok: status < 400, status, json: async () => body, clone() { return this; } });
    if (init?.method === 'POST') posted.push(url);
    if (url === '/api/v1/genesis/journey' && init?.method === 'POST') return reply(200, c.journey);
    if (url === '/api/v1/economy/entity-types') return reply(200, c.entity_types);
    if (url === '/api/v1/genesis/price') return reply(200, c.price);
    if (url === '/api/v1/genesis/establish/stream') return reply(503, { detail: 'the establish stream is not served here' });
    if (url === '/api/v1/genesis/establish' && init?.method === 'POST') return reply(200, c.establish);
    if (url === `/api/v1/vsb/${c.establish.vsb_id}/board-pack` && init?.method === 'POST') return reply(200, c.pack);
    return reply(200, {});
  }));
  return posted;
}

async function runJourney() {
  render(<MemoryRouter><GenesisJourney /></MemoryRouter>);
  fireEvent.change(screen.getByPlaceholderText(/Describe the problem to solve/), { target: { value: c.request.problem } });
  fireEvent.click(screen.getByRole('button', { name: c.request.domain }));
  fireEvent.click(screen.getByText('Launch Genesis Journey'));
  await screen.findByTestId(`rail-state-${1}`);   // the rail's ids are built per tile, as the page builds them
}

describe('GenesisJourney: the Develop stage and the established entity\'s Board Pack (captured)', () => {
  afterEach(() => { vi.unstubAllGlobals(); localStorage.clear(); });

  it('the Develop card says whether its artefact checks out, in the journey\'s own words', async () => {
    serve();
    await runJourney();
    const v = c.journey.stage_verifications.develop;
    expect(v.verified).toBeNull();
    expect(screen.queryByTestId('genesis-develop')).toBeNull();          // phase 2 is closed until it is opened
    fireEvent.click(screen.getByText('Phase 2 · Design & Development'));
    await waitFor(() => expect(screen.getByTestId('genesis-develop-verdict').textContent).toBe(
      `No pass or fail is claimed for this artefact. ${v.basis}`));
    expect(screen.getByTestId('genesis-develop').textContent).toContain('§4.6 Develop — buildable artefact');
  });

  it('the Board Pack says the entity\'s section 11 verdict apart from the pack\'s, which layers hold content, and its version', async () => {
    const posted = serve();
    await runJourney();
    fireEvent.change(screen.getByLabelText('Name for the enterprise'), { target: { value: 'W1976f made up: Repair Cafe' } });
    fireEvent.click(screen.getByRole('checkbox', { name: 'I understand that no AI model wrote any of this, and I want to establish the enterprise anyway' }));
    fireEvent.click(screen.getByText('Establish VSB IDBO Entity'));
    fireEvent.click(await screen.findByRole('button', { name: /Assemble Board Pack/ }));
    const p = c.pack;
    await waitFor(() => expect(screen.getByTestId('pack-entity-compliance').textContent).toBe(
      `Entity §11: ${p.entity_compliance.verdict} — ${p.entity_compliance.basis}`));
    expect(p.entity_compliance.known).toBe(true);
    expect(screen.getByTestId('pack-screened-subject').textContent).toBe(
      `The pack's §11 verdict read ${p.quality_assurance.quality.compliance.screened_subject}.`);
    expect(screen.getByTestId('pack-layers-present').textContent).toBe(p.layers_present.join(' · '));
    const empty = Object.keys(p.layers).length - p.layers_present.length;
    expect(empty).toBeGreaterThan(0);
    expect(screen.getByTestId('pack-layers-empty').textContent).toBe(`${empty} empty`);
    expect(screen.getByTestId('pack-version').textContent).toBe(
      `v${p.version}${p.unchanged && p.unchanged_since ? ` · unchanged since ${p.unchanged_since}` : ''}`);
    expect(posted).toContain(`/api/v1/vsb/${c.establish.vsb_id}/board-pack`);
  });
});
