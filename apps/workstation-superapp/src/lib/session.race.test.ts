// W1691 - a session renewal whose answer is read after a change of who is signed in stores nothing, removes nothing
// and tells nobody: the sign-in made meanwhile stays as it was made. The boot probe, answered after one, sends nobody to
// sign in and clears nothing.
//
// Found by W1690's builder and registered by it: lib/auth.ts's exchange, the silent renewal a 401 starts (W1253), asked
// whether the sign-in and the refresh token it was asked under were still held once the answer's headers were in, then
// waited again, for the body, and stored the renewed tokens (or, for an answer with no token in it, removed the refresh
// token) without asking again. Driven here on W1690's tree: A's access token has run out and a call answers 401; A's
// renewal is sent, its headers come, its body is held while A signs out and B signs in, then let go: A's renewed token
// and refresh token were stored over B's, the call was sent again under A's renewed token, and the session route then
// named A, though the last thing every panel was told (ws:identity) was B's sign-in. B's browser was A's. Now the
// renewal asks again after its last wait, before it stores or removes anything (the same sign-in, by W1688's rule, and
// the same refresh token), and when either has changed it stores nothing, removes nothing and tells nobody.
//
// Each case drives installAuth()'s fetch path against a server stood in for by one function, answering as the routes
// answer (as lib/session.test.ts's stand-in does): the data and session routes take only an access token now current,
// and POST /api/v1/auth/refresh takes { refresh_token } and answers { access_token, refresh_token, token_type,
// expires_in }. The refresh route's answer comes in two steps, as a fetch's does: its headers, then its body, which a
// case can hold and let go; the session route's answer can be held the same way. The tokens are made up in the shape
// the sign-in hands out (a header, the claims, a signature), each naming its made-up account by a made-up uid, as the
// server's tokens do (W1198b). Every panel's event is recorded with the token stored when it was heard. Every hold is
// let go by its case, or after it, so nothing is left waiting; past twenty calls the stand-in stops answering 401.
import { afterEach, describe, expect, it, vi } from 'vitest';

const DATA = '/api/v1/dashboard/summary';
const ME = '/api/v1/auth/me';
const RENEW = '/api/v1/auth/refresh';
const NAME_A = 'w1691-made-up-a';
const NAME_B = 'w1691-made-up-b';

//  a token in the shape the sign-in hands out, issued to one made-up account; `issued` tells one sign-in or renewal
//  from another. Nothing here checks a signature, and the page does not either: the server checks every call
const tokenFor = (uid: string, sub: string, issued: string) => {
  const claims = btoa(JSON.stringify({ sub, uid, type: 'access', w1691_issued: issued }))
    .replace(/=+$/, '').replace(/\+/g, '-').replace(/\//g, '_');
  return `w1691-made-up-head.${claims}.w1691-made-up-signature`;
};
const A_RAN_OUT = tokenFor('w1691-made-up-uid-a', NAME_A, 'first');       // A's access token, run out
const A_RENEWED = tokenFor('w1691-made-up-uid-a', NAME_A, 'renewed');     // the one A's renewal hands out
const A_AGAIN = tokenFor('w1691-made-up-uid-a', NAME_A, 'signed-in-again');
const B_TOKEN = tokenFor('w1691-made-up-uid-b', NAME_B, 'first');
const A_REFRESH = 'w1691-made-up-refresh-a-1';
const A_REFRESH_RENEWED = 'w1691-made-up-refresh-a-2';
const A_REFRESH_AGAIN = 'w1691-made-up-refresh-a-3';
const B_REFRESH = 'w1691-made-up-refresh-b-1';
//  the access tokens the routes take now, and whose each one is
const TAKES: Record<string, string> = { [A_RENEWED]: NAME_A, [A_AGAIN]: NAME_A, [B_TOKEN]: NAME_B };
const EXPIRED = { detail: 'Invalid or expired token: Signature has expired.' };
const RENEWAL = { access_token: A_RENEWED, refresh_token: A_REFRESH_RENEWED, token_type: 'bearer', expires_in: 3600 };
const PANELS = ['ws:output-history', 'ws:user-prefs', 'ws:identity'];

type Call = { url: string; auth: string | null };
type Told = { what: string; token: string | null };
type Reply = { ok: boolean; status: number; json: () => Promise<unknown> };

//  every hold a case makes, let go after it if the case did not, so no promise is left waiting
const holds: Array<() => void> = [];
function hold<T>(after: T) {
  let give!: (v: T | Promise<T>) => void;
  const promise = new Promise<T>(r => { give = r; });
  holds.push(() => give(after));
  return { promise, give };
}

const told: Told[] = [];
const hear = (e: Event) => { told.push({ what: e.type, token: localStorage.getItem('workstation_token') }); };

//  the server. `body`: the refresh route's body is held until the case lets it go; `probe`: the session route's answer
//  is held the same way (it then answers by the token the call carried)
function server(opts: { body?: 'held'; probe?: 'held' } = {}) {
  const calls: Call[] = [];
  const state = { bodyAsked: false, probeAsked: false };
  const body = hold<unknown>(RENEWAL);
  const probe = hold<void>(undefined);
  const reply = (status: number, b: unknown): Reply => ({ ok: status < 400, status, json: async () => b });
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit): Promise<Reply> => {
    const auth = (init?.headers as Record<string, string> | undefined)?.Authorization ?? null;
    calls.push({ url, auth });
    if (calls.length > 20) return reply(503, { detail: 'W1691 stand-in: a call was sent again and again' });
    if (url === RENEW) {
      const sent = JSON.parse(String(init?.body ?? '{}')) as { refresh_token?: string };
      if (sent.refresh_token !== A_REFRESH) return reply(401, EXPIRED);
      //  the headers now; the body when the case lets it go
      return {
        ok: true, status: 200,
        json: () => { state.bodyAsked = true; return opts.body === 'held' ? body.promise : Promise.resolve(RENEWAL); },
      };
    }
    if (url === ME && opts.probe === 'held') { state.probeAsked = true; await probe.promise; }
    const who = auth ? TAKES[auth.replace(/^Bearer /, '')] : undefined;
    if (!who) return reply(401, EXPIRED);
    return reply(200, url === ME ? { user: { username: who, role: 'user' } } : { read: url });
  }));
  return {
    calls, state,
    letGoBody: (b: unknown) => body.give(b),
    bodyCannotBeRead: () => body.give(Promise.reject(new SyntaxError('W1691 stand-in: the body is not JSON'))),
    letGoProbe: () => probe.give(undefined),
  };
}

//  the page's address, with assign recorded instead of followed
function at(pathname: string) {
  const assign = vi.fn();
  vi.stubGlobal('location', { ...window.location, pathname, search: '', hash: '', assign });
  return assign;
}

//  the token layer installed fresh, with what this browser holds at boot; every panel's event heard from then on
async function boot(token: string | null, refresh: string | null) {
  vi.resetModules();
  const auth = await import('./auth');
  const ax = (await import('axios')).default;
  ax.interceptors.request.clear();
  ax.interceptors.response.clear();
  if (token) localStorage.setItem('workstation_token', token);
  if (refresh) localStorage.setItem('workstation_refresh', refresh);
  auth.installAuth();
  PANELS.forEach(p => window.addEventListener(p, hear));
  return auth;
}

describe('a renewal or the boot probe answered after a change of who is signed in stores, removes and tells nothing (W1691)', () => {
  afterEach(async () => {
    holds.splice(0).forEach(go => go());
    await new Promise(r => setTimeout(r, 0));
    PANELS.forEach(p => window.removeEventListener(p, hear));
    told.length = 0;
    vi.unstubAllGlobals();
    localStorage.clear();
  });

  it('a renewal answered after A signed out and B signed in stores nothing: B\'s sign-in stays B\'s, and nobody is told', async () => {
    const assign = at('/my-work');
    const srv = server({ body: 'held' });
    const auth = await boot(A_RAN_OUT, A_REFRESH);
    const pending = window.fetch(DATA);
    await vi.waitFor(() => expect(srv.state.bodyAsked).toBe(true));
    auth.clearToken();
    auth.setToken(B_TOKEN);
    auth.setRefreshToken(B_REFRESH);
    expect(told.filter(t => t.what === 'ws:identity').map(t => t.token)).toEqual([null, B_TOKEN]);
    const before = told.length;
    srv.letGoBody(RENEWAL);
    const res = await pending;
    expect([auth.getToken(), auth.getRefreshToken()]).toEqual([B_TOKEN, B_REFRESH]);
    expect(told.slice(before)).toEqual([]);
    //  A's call is not sent again, under A's renewed token or any other
    expect(res.status).toBe(401);
    expect(srv.calls.map(c => [c.url, c.auth])).toEqual([[DATA, `Bearer ${A_RAN_OUT}`], [RENEW, null]]);
    expect(assign).not.toHaveBeenCalled();
    //  and the session this browser holds is B's, as every panel was told
    expect(await auth.whoami()).toEqual({ mode: 'authenticated', username: NAME_B, role: 'user' });
  });

  it('a renewal answered after A signed out stores nothing: the browser stays signed out, and nobody is told', async () => {
    const assign = at('/my-work');
    const srv = server({ body: 'held' });
    const auth = await boot(A_RAN_OUT, A_REFRESH);
    const pending = window.fetch(DATA);
    await vi.waitFor(() => expect(srv.state.bodyAsked).toBe(true));
    auth.clearToken();
    const before = told.length;
    srv.letGoBody(RENEWAL);
    const res = await pending;
    expect([auth.getToken(), auth.getRefreshToken()]).toEqual([null, null]);
    expect(told.slice(before)).toEqual([]);
    expect(res.status).toBe(401);
    expect(assign).not.toHaveBeenCalled();
    expect(await auth.whoami()).toEqual({ mode: 'anonymous' });
  });

  it('a renewal whose answer cannot be read, after A signed out and B signed in, removes nothing: B\'s refresh token stays', async () => {
    const assign = at('/my-work');
    const srv = server({ body: 'held' });
    const auth = await boot(A_RAN_OUT, A_REFRESH);
    const pending = window.fetch(DATA);
    await vi.waitFor(() => expect(srv.state.bodyAsked).toBe(true));
    auth.clearToken();
    auth.setToken(B_TOKEN);
    auth.setRefreshToken(B_REFRESH);
    const before = told.length;
    srv.bodyCannotBeRead();
    const res = await pending;
    expect([auth.getToken(), auth.getRefreshToken()]).toEqual([B_TOKEN, B_REFRESH]);
    expect(told.slice(before)).toEqual([]);
    expect(res.status).toBe(401);
    expect(assign).not.toHaveBeenCalled();
  });

  it('a renewal answered after A signed out and signed in again keeps the new sign-in\'s tokens', async () => {
    at('/my-work');
    const srv = server({ body: 'held' });
    const auth = await boot(A_RAN_OUT, A_REFRESH);
    const pending = window.fetch(DATA);
    await vi.waitFor(() => expect(srv.state.bodyAsked).toBe(true));
    auth.clearToken();
    auth.setToken(A_AGAIN);
    auth.setRefreshToken(A_REFRESH_AGAIN);
    const before = told.length;
    srv.letGoBody(RENEWAL);
    await pending;
    expect([auth.getToken(), auth.getRefreshToken()]).toEqual([A_AGAIN, A_REFRESH_AGAIN]);
    expect(told.slice(before)).toEqual([]);
  });

  it('a renewal answered after another tab stored B\'s token and left the refresh token as it was keeps B\'s token', async () => {
    at('/my-work');
    const srv = server({ body: 'held' });
    const auth = await boot(A_RAN_OUT, A_REFRESH);
    const pending = window.fetch(DATA);
    await vi.waitFor(() => expect(srv.state.bodyAsked).toBe(true));
    //  a tab still open on the page from before W1253 signs in this way: it stores the access token and knows nothing
    //  of the refresh token
    localStorage.setItem('workstation_token', B_TOKEN);
    srv.letGoBody(RENEWAL);
    await pending;
    expect([auth.getToken(), auth.getRefreshToken()]).toEqual([B_TOKEN, A_REFRESH]);
    expect(told).toEqual([]);
  });

  it('the ordinary renewal, answered while A is still signed in, stores the renewed tokens, sends the call again with them, and tells nobody', async () => {
    const assign = at('/my-work');
    const srv = server({ body: 'held' });
    const auth = await boot(A_RAN_OUT, A_REFRESH);
    const pending = window.fetch(DATA);
    await vi.waitFor(() => expect(srv.state.bodyAsked).toBe(true));
    srv.letGoBody(RENEWAL);
    const res = await pending;
    expect(res.status).toBe(200);
    expect([auth.getToken(), auth.getRefreshToken()]).toEqual([A_RENEWED, A_REFRESH_RENEWED]);
    expect(srv.calls.map(c => [c.url, c.auth])).toEqual([
      [DATA, `Bearer ${A_RAN_OUT}`], [RENEW, null], [DATA, `Bearer ${A_RENEWED}`]]);
    expect(told).toEqual([]);
    expect(assign).not.toHaveBeenCalled();
    expect(await auth.whoami()).toEqual({ mode: 'authenticated', username: NAME_A, role: 'user' });
  });

  it('the boot probe answered after another tab signed B in clears nothing and sends nobody to sign in', async () => {
    const assign = at('/my-work');
    const srv = server({ probe: 'held' });
    const auth = await boot(null, null);
    const probe = auth.sendSignedOutToLogin();
    await vi.waitFor(() => expect(srv.state.probeAsked).toBe(true));
    auth.setToken(B_TOKEN);
    auth.setRefreshToken(B_REFRESH);
    const before = told.length;
    srv.letGoProbe();
    await probe;
    expect([auth.getToken(), auth.getRefreshToken()]).toEqual([B_TOKEN, B_REFRESH]);
    expect(told.slice(before)).toEqual([]);
    expect(assign).not.toHaveBeenCalled();
  });

  it('the boot probe answered while nobody signed in still sends the visitor to sign in', async () => {
    const assign = at('/my-work');
    const srv = server({ probe: 'held' });
    const auth = await boot(null, null);
    const probe = auth.sendSignedOutToLogin();
    await vi.waitFor(() => expect(srv.state.probeAsked).toBe(true));
    srv.letGoProbe();
    await probe;
    expect(assign).toHaveBeenCalledTimes(1);
    expect(assign).toHaveBeenCalledWith('/login?next=%2Fmy-work');
    expect([auth.getToken(), auth.getRefreshToken()]).toEqual([null, null]);
  });

  it('the boot probe answered after the sign-in it asked about was signed out still sends the page to sign in', async () => {
    const assign = at('/my-work');
    const srv = server({ probe: 'held' });
    const auth = await boot(A_RAN_OUT, A_REFRESH);
    const probe = auth.sendSignedOutToLogin();
    await vi.waitFor(() => expect(srv.state.probeAsked).toBe(true));
    auth.clearToken();
    srv.letGoProbe();
    await probe;
    expect(assign).toHaveBeenCalledTimes(1);
    expect(assign).toHaveBeenCalledWith('/login?next=%2Fmy-work');
    expect(srv.calls.map(c => c.url)).toEqual([ME]);
  });
});
