// W1771 (merged round M39; FU-399 part 114, P2.40) - the Genesis journey's Living-QMS chip and its tooltip, drawn
// through qmsChip() from the journey's own quality record. Until now only a source scan held it (test_w449's: every
// chip routes through the one helper). The page is mounted against the journey route's own answer on the floor
// (GenesisJourney.fixture.json, captured by w1736_capture.py), as GenesisJourney.test.tsx mounts it: the gate is "not
// assessable" on a floor-served journey, and the chip says so, with why as its tooltip.
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from './GenesisJourney.fixture.json';
import { GenesisJourney } from './GenesisJourney';
import { qmsChip } from '../../lib/api';

function serve(journey: unknown) {
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
    const reply = (status: number, body: unknown) => ({ ok: status < 400, status, json: async () => body });
    if (url === '/api/v1/genesis/journey' && init?.method === 'POST') return reply(200, journey);
    if (url === '/api/v1/economy/entity-types') return reply(200, captured.entity_types);
    if (url === '/api/v1/genesis/price') return reply(200, captured.price);
    return reply(404, { detail: `not served in this test: ${url}` });
  }));
}

async function runJourney() {
  render(<MemoryRouter><GenesisJourney /></MemoryRouter>);
  fireEvent.change(screen.getByPlaceholderText(/Describe the problem to solve/), { target: { value: captured.request.problem } });
  fireEvent.click(screen.getByRole('button', { name: captured.request.domain }));
  fireEvent.click(screen.getByText('Launch Genesis Journey'));
  await screen.findByTestId('journey-complete-heading');
}

describe('GenesisJourney, the Living-QMS chip and its tooltip, rendered', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    localStorage.clear();
  });

  it('a floor journey\'s chip says the gate is not assessable, why, and the bar it measured', async () => {
    const q = (captured.journey as any).quality_assurance.quality;
    expect(q.qms_gate_passed).toBeNull();      // the state this answer is in
    serve(captured.journey);
    await runJourney();
    const c = qmsChip(q, 'Living-QMS gate:')!;
    expect(c.verdict).toBe('not assessable');
    const chip = await screen.findByText(c.label);
    expect(chip.getAttribute('title')!.startsWith(`${c.title}\n§10 Solution-Quality Bar — `)).toBe(true);
    expect(screen.queryByText(/structure pass/)).toBeNull();
  });

  it('a journey whose gate ran and passed says a structure pass, never a bare pass, with what the gate measures', async () => {
    const j = JSON.parse(JSON.stringify(captured.journey));
    j.quality_assurance.quality.qms_gate_passed = true;
    serve(j);
    await runJourney();
    const c = qmsChip(j.quality_assurance.quality, 'Living-QMS gate:')!;
    expect(c.label.startsWith('Living-QMS gate: structure pass')).toBe(true);
    await waitFor(() => expect(screen.getByText(c.label)).toBeTruthy());
    expect(screen.getByText(c.label).getAttribute('title')!.startsWith(c.title)).toBe(true);
  });
});
