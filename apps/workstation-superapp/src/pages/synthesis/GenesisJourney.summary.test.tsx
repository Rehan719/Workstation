// W1825 (merged round M45, P5.1's ACCEPT and P5.10 clause 6) - the Genesis journey page draws the journey's summary,
// stage by stage, in the state the one-tenant journey leaves.
//
// The page is mounted against the routes' own answers for one made-up entity taken on the floor from a stated problem
// to a sold, exported and cycled output (GenesisJourney.summary.fixture.json, captured by
// scripts/round_tools/captures/w1824_capture.py with sign-in on only by monkeypatch): the journey's answer, and its
// summary read MIDWAY (a deliverable made, no cost declared, nothing accepted, sold or cycled), FINAL (every stage), and
// as the second founder reads it (not found). Each stage is read as a person sees it, in the server's own words: what
// it produced and what served it, or "produced nothing" with the server's reason.
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from './GenesisJourney.summary.fixture.json';
import { GenesisJourney } from './GenesisJourney';

type Stage = { stage: string; title: string; produced: boolean; what: string; served_by_said: string | null };
type Which = 'summary_midway' | 'summary_final' | 'summary_other';
const JID = captured.journey.journey_id;

function serve(which: Which) {
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
    const reply = (status: number, body: unknown) => ({ ok: status < 400, status, json: async () => body });
    if (url === '/api/v1/genesis/journey' && init?.method === 'POST') return reply(200, captured.journey);
    if (url === `/api/v1/genesis/journey/${JID}/summary`) return reply(captured[which].status, captured[which].body);
    if (url === '/api/v1/economy/entity-types') return reply(200, captured.entity_types);
    if (url === '/api/v1/genesis/price') return reply(200, captured.price);
    return reply(200, {});
  }));
}

async function launch() {
  render(<MemoryRouter initialEntries={['/genesis']}><GenesisJourney /></MemoryRouter>);
  fireEvent.change(screen.getByPlaceholderText(/Describe the problem to solve/), { target: { value: captured.request.problem } });
  fireEvent.click(screen.getByRole('button', { name: captured.request.domain }));
  fireEvent.click(screen.getByText('Launch Genesis Journey'));
  await screen.findByTestId('journey-summary');
}

//  the page declares each stage's row as a template (journey-summary-stage-<stage>); the stage names are the server's
const stageId = (stage: string) => `journey-summary-stage-${stage}`;
const seen = (s: Stage) => `${s.title}: ${s.what}${s.produced && s.served_by_said ? ` · served by ${s.served_by_said}` : ''}`;

describe('the Genesis journey page draws the journey\'s summary in the state the journey leaves (W1825)', () => {
  afterEach(() => {
    vi.restoreAllMocks();
    vi.unstubAllGlobals();
  });

  it('midway: each stage as the server reads it, and an empty stage says it produced nothing, with the server\'s reason', async () => {
    serve('summary_midway');
    await launch();
    const stages = captured.summary_midway.body.stages as Stage[];
    for (const s of stages) {
      await waitFor(() => expect(screen.getByTestId(stageId(s.stage)).textContent).toBe(seen(s)));
    }
    const price = stages.find(s => s.stage === 'price') as Stage;
    expect(price.produced).toBe(false);
    expect(price.what.startsWith('produced nothing: ')).toBe(true);
    expect(price.what).toContain('no cost has been declared');
    expect(screen.getByTestId(stageId('price')).textContent).toContain(price.what);
    expect(screen.getByTestId(stageId('price')).textContent).not.toContain('served by');
    const deliverable = stages.find(s => s.stage === 'deliverable') as Stage;
    expect(screen.getByTestId(stageId('deliverable')).textContent).toContain(`served by ${deliverable.served_by_said}`);
    expect(deliverable.served_by_said).toBe('the deterministic floor (native)');
    expect(screen.getByTestId('journey-summary-basis').textContent).toBe(
      `${captured.summary_midway.body.basis} Read at ${captured.summary_midway.body.computed_at}.`);
  });

  it('final: every stage produced, the price, the sale and the cycle in the server\'s words', async () => {
    serve('summary_final');
    await launch();
    const stages = captured.summary_final.body.stages as Stage[];
    expect(stages.every(s => s.produced)).toBe(true);
    for (const s of stages) {
      await waitFor(() => expect(screen.getByTestId(stageId(s.stage)).textContent).toBe(seen(s)));
    }
    expect(screen.getByTestId(stageId('sale')).textContent).toContain(
      (captured.summary_final.body.stages.find(s => s.stage === 'sale') as Stage).what);
  });

  it('a summary that cannot be read is said as not read, in the server\'s words, never as a journey that produced nothing', async () => {
    serve('summary_other');
    await launch();
    await waitFor(() => expect(screen.getByTestId('journey-summary-unread').textContent).toBe(
      `The summary could not be read: ${captured.summary_other.body.detail}`));
    expect(screen.queryByTestId(stageId('price'))).toBeNull();
  });
});
