// G62 (FU-2256, P2.40) - before anyone signs in, nothing that needs a signed-in session is asked, and the session is
// read once. W2407's first-impression pass found the sign-in page asking GET /api/v1/auth/me five times (each reader
// of the session asking it), GET /api/v1/appearance/hold and GET /api/v1/avatar/status (a 401 each). The streams
// socket already waits for the session (W2704; Shell.tsx passes `enabled` from the vitals the session gates).
// Here: concurrent reads of the session share one request for the token held now (and never one for another token);
// the appearance hold is not asked when the session answers 401; and the avatar's status is not asked until the shell
// says the session may be (a sign-in), then asked once. Every answer is made up in the routes' shapes.
import { renderHook, waitFor } from '@testing-library/react';
import axios from 'axios';
import { afterEach, describe, expect, it, vi } from 'vitest';
import React from 'react';
import { MemoryRouter } from 'react-router-dom';

import { whoami } from './auth';
import { readAppearanceHold, APPEARANCE_HOLD_ROUTE } from './appearanceHold';
import { useAvatarSession } from '../hooks/useAvatarSession';

const ME = '/api/v1/auth/me';
const TOKEN_KEY = 'workstation_token';

function serve(me: { status: number; body: unknown }) {
  const asked: string[] = [];
  vi.stubGlobal('fetch', vi.fn(async (url: string) => {
    asked.push(String(url));
    const a = String(url) === ME ? me
      : String(url) === APPEARANCE_HOLD_ROUTE ? { status: 200, body: { hold: 'H41', open: false, said: 'G62 made up' } }
        : { status: 404, body: { detail: 'not served here' } };
    return new Response(JSON.stringify(a.body), { status: a.status, headers: { 'Content-Type': 'application/json' } });
  }));
  return asked;
}

describe('G62 - the sign-in page asks nothing a signed-in session needs', () => {
  afterEach(() => { vi.unstubAllGlobals(); vi.restoreAllMocks(); localStorage.clear(); });

  it('five readers of the session at once share one request; a reader after the answer asks again', async () => {
    const asked = serve({ status: 401, body: { detail: 'Not authenticated' } });
    const answers = await Promise.all([whoami(), whoami(), whoami(), whoami(), whoami()]);
    expect(answers.map(a => a.mode)).toEqual(Array(5).fill('anonymous'));
    expect(asked.filter(u => u === ME)).toHaveLength(1);
    await whoami();
    expect(asked.filter(u => u === ME)).toHaveLength(2);
  });

  it('a read for another token is never shared (a sign-in while a read is out)', async () => {
    const asked = serve({ status: 200, body: { user: { username: 'g62-made-up', role: 'user' } } });
    const first = whoami();
    localStorage.setItem(TOKEN_KEY, 'g62-made-up-token');
    const second = whoami();
    await Promise.all([first, second]);
    expect(asked.filter(u => u === ME)).toHaveLength(2);
  });

  it('the appearance hold is not asked when the session answers 401, and is asked otherwise', async () => {
    let asked = serve({ status: 401, body: { detail: 'Not authenticated' } });
    expect((await readAppearanceHold()).open).toBe(false);
    expect(asked).not.toContain(APPEARANCE_HOLD_ROUTE);
    vi.unstubAllGlobals();
    asked = serve({ status: 200, body: { auth_enabled: false } });
    expect((await readAppearanceHold()).said).toBe('G62 made up');
    expect(asked).toContain(APPEARANCE_HOLD_ROUTE);
  });

  it('the avatar status is not asked until the session may be asked about, then once', async () => {
    const get = vi.spyOn(axios, 'get').mockImplementation(async () => ({ status: 200, data: { online: true } }) as never);
    const wrapper = ({ children }: { children: React.ReactNode }) => <MemoryRouter>{children}</MemoryRouter>;
    const { result, rerender } = renderHook(({ asks }: { asks: boolean }) => useAvatarSession(asks),
      { initialProps: { asks: false }, wrapper });
    await new Promise(r => setTimeout(r, 30));
    expect(get.mock.calls.filter(c => c[0] === '/api/v1/avatar/status')).toHaveLength(0);
    rerender({ asks: true });
    await waitFor(() => expect(result.current.aiStatus).toBe('online'));
    expect(get.mock.calls.filter(c => c[0] === '/api/v1/avatar/status')).toHaveLength(1);
  });
});
