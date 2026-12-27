// W1767 (merged round M31, P5.1) - the Cockpit's body view offers, for each pending section, "Compose with the model"
// only where the server says a model serves it, and "Write it yourself" (the Cockpit's own box); never "run again".
// Mounts the panel the Cockpit mounts (components/PendingSections.tsx, with the Cockpit's onWrite) against what the
// routes answered: components/PendingSections.fixture.json, captured by scripts/round_tools/captures/w1767_capture.py
// (a made-up entity established floor-served; the floor's offer and refusal, then the platform's own model's offer,
// its composition and the offer after).
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from '../../components/PendingSections.fixture.json';
import { PendingSections } from '../../components/PendingSections';

type Answer = { status: number; body: unknown };
const VID = captured.vsb_id;
const OFFER = `/api/v1/vsb/${VID}/body/compose`;
const COMPOSE = `/api/v1/vsb/${VID}/body/design/compose`;

function serve(offers: Answer[], composed: Answer) {
  const calls: { method: string; url: string }[] = [];
  const left = [...offers];
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
    const method = init?.method ?? 'GET';
    calls.push({ method, url });
    let a: Answer;
    if (method === 'GET' && url === OFFER) a = left.length > 1 ? left.shift()! : left[0];
    else if (method === 'POST' && url === COMPOSE) a = composed;
    else a = { status: 404, body: { detail: `not served here: ${method} ${url}` } };
    return { ok: a.status < 400, status: a.status, json: async () => a.body } as unknown as Response;
  }));
  return calls;
}

afterEach(() => { vi.unstubAllGlobals(); });

describe('the Cockpit\'s pending sections, against the routes\' own answers', () => {
  it('with only the floor, each pending section says what it waits on and offers only "Write it yourself"', async () => {
    serve([captured.offer_floor], captured.compose_floor);
    const wrote: string[] = [];
    render(<PendingSections vsbId={VID} onWrite={s => wrote.push(s)} />);
    await waitFor(() => expect(screen.getByTestId('pending-sections-composer').textContent)
      .toBe((captured.offer_floor.body as any).composer.said));
    for (const sec of ['concept', 'design', 'commercialisation', 'operations']) {
      expect(screen.getByTestId(`pending-write-${sec}`).textContent).toBe('Write it yourself');
      expect(screen.queryByTestId(`pending-compose-${sec}`)).toBeNull();
    }
    const design = (captured.offer_floor.body as any).sections.find((s: any) => s.section === 'design');
    expect(screen.getByTestId(`pending-waits-design`).textContent).toBe(`Waits on: ${design.waits_on}`);
    expect(screen.getByTestId('pending-sections').textContent).toContain(`Waits on: ${design.waits_on}`);
    fireEvent.click(screen.getByTestId(`pending-write-design`));
    expect(wrote).toEqual(['design']);
    expect(document.body.textContent || '').not.toMatch(/run (it )?again/i);
  });

  it('where the platform\'s own model serves, "Compose with the model" is the founder\'s click, and the section then reads composed', async () => {
    const calls = serve([captured.offer_local, captured.offer_after], captured.composed);
    let reread = 0;
    render(<PendingSections vsbId={VID} onWrite={() => undefined} onComposed={() => { reread += 1; }} />);
    await waitFor(() => expect(screen.getByTestId(`pending-compose-design`).textContent).toBe('Compose with the model'));
    expect(screen.getByTestId(`pending-write-design`).textContent).toBe('Write it yourself');
    expect(calls.filter(c => c.method === 'POST')).toEqual([]);          // nothing is composed on its own
    fireEvent.click(screen.getByTestId(`pending-compose-design`));
    const who = (captured.composed.body as any).provenance.who;
    await waitFor(() => expect(screen.getByTestId('pending-sections-message').textContent)
      .toBe(`design: composed by ${who}. The entity now reads "${(captured.composed.body as any).status}".`));
    expect(calls.filter(c => c.method === 'POST')).toEqual([{ method: 'POST', url: COMPOSE }]);
    expect(reread).toBe(1);
    await waitFor(() => expect(screen.queryByTestId(`pending-section-design`)).toBeNull());
    expect(screen.getByTestId(`pending-compose-concept`)).toBeTruthy();
    expect(document.body.textContent || '').not.toMatch(/run (it )?again/i);
  });

  it('a refusal is said in the server\'s words, and nothing is drawn as composed', async () => {
    serve([captured.offer_local], captured.compose_floor);
    render(<PendingSections vsbId={VID} onWrite={() => undefined} />);
    await waitFor(() => expect(screen.getByTestId(`pending-compose-design`)).toBeTruthy());
    fireEvent.click(screen.getByTestId(`pending-compose-design`));
    await waitFor(() => expect(screen.getByTestId('pending-sections-message').textContent)
      .toBe(`design: not composed. ${(captured.compose_floor.body as any).detail}`));
    expect(screen.getByTestId(`pending-section-design`)).toBeTruthy();
  });

  it('an offer the server holds is said in its words, with no door drawn', async () => {
    const held = { status: 423, body: { detail: 'the hold\'s own sentence, as the server gives it' } };
    serve([held], captured.compose_floor);
    render(<PendingSections vsbId={VID} onWrite={() => undefined} />);
    await waitFor(() => expect(screen.getByTestId('pending-sections-unread').textContent).toBe(held.body.detail));
    expect(screen.queryByTestId('pending-sections')).toBeNull();
  });
});
