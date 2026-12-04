// W1767 (merged round M31, P5.1) - the Genesis establishment summary offers, for each pending section of the entity it
// registered, "Compose with the model" where the server says a model serves it, and "Write it yourself" (a link to the
// Cockpit, where the box is); never "run again". Mounts the panel GenesisJourney.tsx mounts (components/
// PendingSections.tsx with the Cockpit's address) against components/PendingSections.fixture.json, captured by
// scripts/round_tools/captures/w1767_capture.py.
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from '../../components/PendingSections.fixture.json';
import { PendingSections } from '../../components/PendingSections';

type Answer = { status: number; body: unknown };
const VID = captured.vsb_id;
const HREF = `/vsb-cockpit?vsb=${encodeURIComponent(VID)}`;

function serve(offer: Answer, composed: Answer) {
  const calls: string[] = [];
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
    calls.push(`${init?.method ?? 'GET'} ${url}`);
    const a = (init?.method ?? 'GET') === 'GET' ? offer : composed;
    return { ok: a.status < 400, status: a.status, json: async () => a.body } as unknown as Response;
  }));
  return calls;
}

afterEach(() => { vi.unstubAllGlobals(); });

describe('the Genesis establishment summary\'s pending sections', () => {
  it('with only the floor: write it yourself in the Cockpit, and no compose', async () => {
    serve(captured.offer_floor, captured.compose_floor);
    render(<PendingSections vsbId={VID} writeHref={HREF} />);
    await waitFor(() => expect(screen.getByTestId(`pending-write-concept`).getAttribute('href')).toBe(HREF));
    expect(screen.getByTestId(`pending-write-concept`).textContent).toBe('Write it yourself');
    expect(screen.queryByTestId(`pending-compose-concept`)).toBeNull();
    expect(document.body.textContent || '').not.toMatch(/run (it )?again/i);
  });

  it('where a model serves: compose or write, and the compose is the founder\'s click', async () => {
    const calls = serve(captured.offer_local, captured.composed);
    render(<PendingSections vsbId={VID} writeHref={HREF} />);
    await waitFor(() => expect(screen.getByTestId(`pending-compose-design`).textContent).toBe('Compose with the model'));
    expect(screen.getByTestId(`pending-write-design`).getAttribute('href')).toBe(HREF);
    expect(calls.every(c => c.startsWith('GET '))).toBe(true);
    fireEvent.click(screen.getByTestId(`pending-compose-design`));
    await waitFor(() => expect(screen.getByTestId('pending-sections-message').textContent)
      .toContain(`design: composed by ${(captured.composed.body as any).provenance.who}.`));
    expect(calls).toContain(`POST /api/v1/vsb/${VID}/body/design/compose`);
    expect(document.body.textContent || '').not.toMatch(/run (it )?again/i);
  });
});
