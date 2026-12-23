// G70 (FU-2896; P6.8 clause 2) - breakouts on the teaching page, rendered against the routes' answers in their shape
// (agentic_core/live/breakout.py: split's {breakouts, said}, mine's {breakout_id, groups, said}, end's {ended, groups}).
// The teacher of a group session splits the room's people into groups and ends the split; a learner finds the breakout
// they were put in and moves into it (?room=breakout) and back; a refusal is said in the server's words; nothing is
// drawn for a one-to-one session. Made-up stand-ins only.
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { Breakouts } from './TeachingSession';

const B = '/api/v1/qep/teaching/ts-g70aaaaaaaa';
const SAID = 'G70 stand-in: each group meets in its own room, inside this session\'s own circle only.';

function serve(table: Record<string, { status: number; body: unknown }>) {
  const calls: { method: string; url: string; body?: unknown }[] = [];
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
    const method = (init?.method ?? 'GET').toUpperCase();
    calls.push({ method, url, body: init?.body ? JSON.parse(String(init.body)) : undefined });
    const r = table[`${method} ${url}`] ?? { status: 404, body: { detail: `not served: ${method} ${url}` } };
    return { ok: r.status < 400, status: r.status, statusText: '', json: async () => r.body } as unknown as Response;
  }));
  return calls;
}

describe('Breakouts (G70, FU-2896)', () => {
  afterEach(() => { vi.unstubAllGlobals(); });

  it('the teacher splits the room into groups by peer id and ends the split', async () => {
    const calls = serve({
      [`POST ${B}/live/breakouts`]: { status: 200, body: { breakouts: [{ breakout_id: 'bo-1', peers: ['p1', 'p2'] }, { breakout_id: 'bo-2', peers: ['p3'] }], said: SAID } },
      [`POST ${B}/live/breakouts/end`]: { status: 200, body: { ended: true, groups: 2 } },
    });
    render(<Breakouts base={B} teacher group peers={['p0', 'p1', 'p2', 'p3']} />);
    fireEvent.change(screen.getByLabelText('Breakout groups'), { target: { value: 'p1, p2\np3' } });
    fireEvent.click(screen.getByRole('button', { name: 'Split into breakouts' }));
    await waitFor(() => expect(screen.getByTestId('breakouts-said').textContent).toBe(SAID));
    expect(calls[0]).toEqual({ method: 'POST', url: `${B}/live/breakouts`, body: { groups: [['p1', 'p2'], ['p3']] } });
    expect(screen.getByTestId('breakouts-split').textContent).toContain('Breakout bo-1: p1, p2');
    fireEvent.click(screen.getByRole('button', { name: 'End the breakouts' }));
    await waitFor(() => expect(screen.queryByTestId('breakouts-split')).toBeNull());
    expect(calls[1].url).toBe(`${B}/live/breakouts/end`);
  });

  it("says a refused split in the server's words", async () => {
    const refusal = 'G70 stand-in: a breakout never mixes circles, institutions or entities. Nothing was split.';
    serve({ [`POST ${B}/live/breakouts`]: { status: 403, body: { detail: refusal } } });
    render(<Breakouts base={B} teacher group peers={['p0', 'p1']} />);
    fireEvent.change(screen.getByLabelText('Breakout groups'), { target: { value: 'p1' } });
    fireEvent.click(screen.getByRole('button', { name: 'Split into breakouts' }));
    await waitFor(() => expect(screen.getByTestId('breakouts-said').textContent).toContain(refusal));
  });

  it('a learner finds their breakout, moves into it and back', async () => {
    const calls = serve({
      [`GET ${B}/live/breakouts`]: { status: 200, body: { breakout_id: 'bo-1', groups: 2, said: SAID } },
      [`POST ${B}/live/join?room=breakout`]: { status: 200, body: { peer_id: 'p1', peers: ['p2'], relay: 'none', you: 'learner' } },
      [`GET ${B}/live/signals?room=breakout`]: { status: 200, body: { signals: [] } },
      [`POST ${B}/live/signal?room=breakout`]: { status: 200, body: {} },
      [`POST ${B}/live/leave?room=breakout`]: { status: 200, body: { left: true } },
    });
    render(<Breakouts base={B} teacher={false} group peers={[]} />);
    fireEvent.click(screen.getByRole('button', { name: 'Find my breakout' }));
    await waitFor(() => expect(screen.getByRole('button', { name: 'Move into my breakout' })).toBeTruthy());
    fireEvent.click(screen.getByRole('button', { name: 'Move into my breakout' }));
    await waitFor(() => expect(screen.getByTestId('breakout-joined').textContent).toBe('In your breakout room with 1 other(s).'));
    fireEvent.click(screen.getByRole('button', { name: 'Back to the session' }));
    await waitFor(() => expect(calls.some(c => c.url === `${B}/live/leave?room=breakout`)).toBe(true));
    await waitFor(() => expect(screen.getByRole('button', { name: 'Find my breakout' })).toBeTruthy());
    expect(screen.queryByTestId('breakout-joined')).toBeNull();
  });

  it('a learner not put in a breakout is told so', async () => {
    serve({ [`GET ${B}/live/breakouts`]: { status: 200, body: { breakout_id: null, groups: 0, said: SAID } } });
    render(<Breakouts base={B} teacher={false} group peers={[]} />);
    fireEvent.click(screen.getByRole('button', { name: 'Find my breakout' }));
    await waitFor(() => expect(screen.getByTestId('breakout-none').textContent).toBe('You were not put in a breakout.'));
  });

  it('draws nothing for a one-to-one session', () => {
    const { container } = render(<Breakouts base={B} teacher group={false} peers={[]} />);
    expect(container.textContent).toBe('');
  });
});
