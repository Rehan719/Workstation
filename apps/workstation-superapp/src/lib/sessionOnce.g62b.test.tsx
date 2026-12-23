// G62b (FU-2256, P2.40) - THE SESSION READ ONCE, the rest of it. G62 shared whoami's read among the boot probe, the
// identity hook and the appearance hold's reader; the child-mode gate and the review band still asked GET /auth/me
// themselves (two reads beside whoami's). They now read the answer's body through lib/auth.ts sessionBody, which
// shares whoami's read for the token held now. Here: the gate, the band and three whoami readers at once ask /auth/me
// once between them, and each still draws what the answer says; a refusal is still held by the gate (it fails
// closed) and draws no band. Every answer is made up in the route's shape.
import { render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { sessionBody, whoami } from './auth';
import { ChildModeGate } from '../components/ChildModeGate';
import { ReviewBand } from '../components/ReviewBand';

const ME = '/api/v1/auth/me';
const TOKEN_KEY = 'workstation_token';
const BAND = 'Review access: not released to the public';

function serve(status: number, body: unknown) {
  const asked: string[] = [];
  vi.stubGlobal('fetch', vi.fn(async (url: string) => {
    asked.push(String(url));
    const a = String(url) === ME ? { status, body } : { status: 404, body: { detail: 'not served here' } };
    return new Response(JSON.stringify(a.body), { status: a.status, headers: { 'Content-Type': 'application/json' } });
  }));
  return asked;
}

describe('G62b - the child-mode gate and the review band read the session through whoami\'s one read', () => {
  afterEach(() => { vi.unstubAllGlobals(); vi.restoreAllMocks(); localStorage.clear(); });

  it('the gate, the band and three whoami readers at once ask /auth/me once, and each draws the answer', async () => {
    localStorage.setItem(TOKEN_KEY, 'g62b-made-up-token');
    const asked = serve(200, { username: 'g62b-made-up-adult', role: 'user', review_account: { kind: 'owner-review',
      mode: 'adult', band: BAND, said: "A made-up adult learner's review account." } });
    render(<ChildModeGate><ReviewBand /><p data-testid="g62b-adult-app">G62b made-up adult app</p></ChildModeGate>);
    const who = await Promise.all([whoami(), whoami(), whoami()]);
    expect(who.map(w => w.mode)).toEqual(Array(3).fill('authenticated'));
    await waitFor(() => expect(screen.getByTestId('review-band-text').textContent).toBe(BAND));
    expect(screen.getByTestId('g62b-adult-app').textContent).toBe('G62b made-up adult app');
    expect(asked.filter(u => u === ME)).toHaveLength(1);
  });

  it('a refusal is held by the gate (it fails closed) and draws no band; sessionBody answers null', async () => {
    localStorage.setItem(TOKEN_KEY, 'g62b-made-up-token');
    serve(503, { detail: 'G62b made-up refusal' });
    expect(await sessionBody()).toBeNull();
    render(<ChildModeGate><ReviewBand /><p data-testid="g62b-adult-app">G62b made-up adult app</p></ChildModeGate>);
    await waitFor(() => expect(screen.getByTestId('child-mode-held')).toBeTruthy());
    expect(screen.queryByTestId('g62b-adult-app')).toBeNull();
    expect(screen.queryByTestId('review-band')).toBeNull();
  });

  it('the made-up child is drawn child mode from the shared read', async () => {
    localStorage.setItem(TOKEN_KEY, 'g62b-made-up-token');
    const asked = serve(200, { username: 'g62b-made-up-child', role: 'user', review_account: { kind: 'owner-review',
      mode: 'child', band: BAND, said: "Child mode: a made-up child's review account." } });
    const body = await sessionBody();
    expect(body.review_account.mode).toBe('child');
    expect(asked.filter(u => u === ME)).toHaveLength(1);
  });
});
