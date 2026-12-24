// G80 (FU-2256, P2.40) - THE SESSION READ ONCE ON THE FIRST SCREEN, the last of it. G62b measured /auth/me asked twice
// at 375px: the boot probe's read was answered before the shell's identity hook mounted, and nothing was kept after an
// answer. The probe's settled answer is now handed to the readers that mount after it, for the token it asked about,
// until who is signed in changes or the first screen (PROBE_KEPT_MS) has passed. Every answer is made up in the
// route's shape.
import { renderHook, waitFor } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { PROBE_KEPT_MS, forgetProbeAnswer, sendSignedOutToLogin, sessionBody, setToken, whoami } from './auth';
import { useIdentity } from './useIdentity';
import { readAppearanceHold, APPEARANCE_HOLD_ROUTE } from './appearanceHold';

const ME = '/api/v1/auth/me';

function serve(me: () => { status: number; body: unknown } | 'down') {
  const asked: string[] = [];
  vi.stubGlobal('fetch', vi.fn(async (url: string) => {
    asked.push(String(url));
    const a = String(url) === ME ? me() : { status: 404, body: { detail: 'not served here' } };
    if (a === 'down') throw new TypeError('the server could not be reached (made up)');
    return new Response(JSON.stringify(a.body), { status: a.status, headers: { 'Content-Type': 'application/json' } });
  }));
  return asked;
}

const onLogin = () => vi.stubGlobal('location', { ...window.location, pathname: '/login', search: '', hash: '', assign: vi.fn() });

describe('G80 - the boot probe\'s answer is handed to the readers that mount after it', () => {
  afterEach(() => { forgetProbeAnswer(); vi.unstubAllGlobals(); vi.restoreAllMocks(); localStorage.clear(); });

  it('signed out on the sign-in page: the probe asks once, and the identity hook, the appearance hold and the session body mounting after it ask nothing', async () => {
    onLogin();
    const asked = serve(() => ({ status: 401, body: { detail: 'Not authenticated' } }));
    await sendSignedOutToLogin();
    expect(asked.filter(u => u === ME)).toHaveLength(1);
    const { result } = renderHook(() => useIdentity());
    await waitFor(() => expect(result.current?.mode).toBe('anonymous'));
    expect((await readAppearanceHold()).open).toBe(false);
    expect(await sessionBody()).toBeNull();
    expect((await whoami()).mode).toBe('anonymous');
    expect(asked.filter(u => u === ME)).toHaveLength(1);
    expect(asked).not.toContain(APPEARANCE_HOLD_ROUTE);
  });

  it('the body is handed too, and a sign-in (ws:identity) makes the next reader ask again', async () => {
    const asked = serve(() => ({ status: 200, body: { auth_enabled: false, g80: 'made up' } }));
    await sendSignedOutToLogin();
    expect(await sessionBody()).toEqual({ auth_enabled: false, g80: 'made up' });
    expect(asked.filter(u => u === ME)).toHaveLength(1);
    setToken('g80-made-up-token');
    await whoami();
    expect(asked.filter(u => u === ME)).toHaveLength(2);
  });

  it('kept for the first screen only: after PROBE_KEPT_MS a reader asks again', async () => {
    const asked = serve(() => ({ status: 200, body: { auth_enabled: false } }));
    const t0 = Date.now();
    await sendSignedOutToLogin();
    vi.spyOn(Date, 'now').mockReturnValue(t0 + 2 * PROBE_KEPT_MS);
    await whoami();
    expect(asked.filter(u => u === ME)).toHaveLength(2);
  });

  it('an unknown answer (the server not reached) is not kept, and no other reader\'s answer is kept', async () => {
    let down = true;
    const asked = serve(() => (down ? 'down' : { status: 200, body: { auth_enabled: false } }));
    await sendSignedOutToLogin();
    down = false;
    expect((await whoami()).mode).toBe('auth-off');
    expect(asked.filter(u => u === ME)).toHaveLength(2);
    await whoami();                                       // a reader's own answer (G62's rule): nothing kept
    expect(asked.filter(u => u === ME)).toHaveLength(3);
  });

  it('another tab changing the stored token makes the next reader ask again', async () => {
    const asked = serve(() => ({ status: 200, body: { auth_enabled: false } }));
    await sendSignedOutToLogin();
    window.dispatchEvent(new StorageEvent('storage', { key: 'workstation_token' }));
    await whoami();
    expect(asked.filter(u => u === ME)).toHaveLength(2);
  });
});
