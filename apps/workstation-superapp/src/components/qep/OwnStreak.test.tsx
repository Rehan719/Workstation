// G70 (FU-2905; P6.4 clause 5, X4) - an adult's own streak on the memorisation extras page, rendered against made-up
// answers in the route's shape (agentic_core/religious_domain/memorisation_extras/streaks.py answer()): off until the
// adult turns it on, then the count and the server's sentence; a child's account (403) draws nothing at all; a held
// answer (423) draws its sentence only.
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { OwnStreak } from './MemorisationExtras';

const PATH = '/api/v1/qep/memorisation/streak/g70-learner';
const OFF = { on: false, said: 'G70 stand-in: your streak is off until you turn it on.' };
const ON = { on: true, days_in_a_row: 3, since: '2026-12-20', said: 'G70 stand-in: days in a row; only you see it.' };

function serve(get: { status: number; body: object }, post?: { status: number; body: object }) {
  const asked: { url: string; method: string; body?: string }[] = [];
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: { method?: string; body?: string }) => {
    asked.push({ url, method: init?.method ?? 'GET', body: init?.body });
    const a = url !== PATH ? { status: 404, body: { detail: `not served: ${url}` } }
      : (init?.method === 'POST' ? (post ?? get) : get);
    return { ok: a.status < 400, status: a.status, statusText: '', json: async () => a.body } as unknown as Response;
  }));
  return asked;
}

describe('OwnStreak: the adult own streak, never for a child (G70, FU-2905)', () => {
  afterEach(() => { vi.unstubAllGlobals(); });

  it('is off until the adult turns it on, then shows the count in the server words', async () => {
    const asked = serve({ status: 200, body: OFF }, { status: 200, body: ON });
    render(<OwnStreak uid="g70-learner" />);
    await waitFor(() => expect(screen.getByTestId('own-streak-said').textContent).toBe(OFF.said));
    expect(screen.queryByTestId('own-streak-count')).toBeNull();
    fireEvent.click(screen.getByTestId('own-streak-switch'));
    await waitFor(() => expect(screen.getByTestId('own-streak-count').textContent).toBe('3 day(s) in a row'));
    expect(screen.getByTestId('own-streak-said').textContent).toBe(ON.said);
    expect(asked[1]).toEqual({ url: PATH, method: 'POST', body: JSON.stringify({ on: true }) });
  });

  it("draws nothing at all for a child's account", async () => {
    const asked = serve({ status: 403, body: { detail: 'G70 stand-in: a streak is never for a child.' } });
    const { container } = render(<OwnStreak uid="g70-learner" />);
    await waitFor(() => expect(asked.length).toBe(1));
    await new Promise(r => setTimeout(r, 20));
    expect(container.textContent).toBe('');
    expect(screen.queryByTestId('own-streak-switch')).toBeNull();
  });

  it('draws the held sentence only when held', async () => {
    serve({ status: 423, body: { detail: 'G70 stand-in: held (H62).' } });
    render(<OwnStreak uid="g70-learner" />);
    await waitFor(() => expect(screen.getByTestId('own-streak-held').textContent).toBe('G70 stand-in: held (H62).'));
    expect(screen.queryByTestId('own-streak-switch')).toBeNull();
  });
});
