// W1700 - a call the server refused (401) after another tab of this browser renewed the same sign-in is sent again,
// once, with that tab's token; and the boot probe ends nobody's session on such a 401.
//
// Registered by W1691's review (driven there once by a scratch test): lib/auth.ts's retryToken sent a refused call
// again only for a renewal made in its own tab (`renewed`), and otherwise, the token held being another than the one the
// call carried, not at all: the call came back 401 to the page, which said it failed, though the session was good. The
// boot probe (sendSignedOutToLogin) answered so did worse: 'anonymous', the renewed token taken for the same sign-in,
// and so goToSignIn, which cleared the renewed tokens (every tab of the browser signed out) and sent the page to
// /login?session=ended. Now a token held that was issued to the same account after the one the call carried (the later
// exp: lib/sameSignIn.ts, newerForSameAccount) is the same person's, and the call is sent again with it, once, asked
// before a renewal is made here and again after that renewal's wait; and the probe acts on 'anonymous' only for the
// token it asked about, or for none.
//
// Each case drives installAuth()'s fetch path, or axios through it, against a server stood in for by one function,
// answering as the routes answer (as lib/session.test.ts's and lib/session.race.test.ts's stand-ins do): the data and
// session routes take only an access token still current, and POST /api/v1/auth/refresh takes { refresh_token } and
// answers in the route's shape; a refresh token already used is refused and ends its sign-in (W1503). A call's answer
// can be held until the case lets it go; it is decided by the token the call carried, as the server decides it when the
// call arrives. Meanwhile "another tab" writes this browser's shared storage as lib/auth.ts's exchange writes it there
// (the renewed token, then the renewed refresh token), and the 'storage' events a browser fires in the other tabs are
// fired here. The tokens are made up in the shape the server issues (a header, the claims, a signature): the claims name
// the made-up account by a made-up uid and carry the time it runs out (exp), as the server's do (W1198b;
// agentic_core/auth/core.py's _make_token). axios goes through its own interceptors to an adapter that stands in for the
// network alone. Every panel's event is recorded with the token stored when it was heard; every hold is let go by its
// case, or after it; past twenty calls the stand-in stops answering.
import axios, { AxiosError, type AxiosAdapter, type AxiosResponse } from 'axios';
import { afterEach, describe, expect, it, vi } from 'vitest';

const DATA = '/api/v1/dashboard/summary';
const ME = '/api/v1/auth/me';
const RENEW = '/api/v1/auth/refresh';
const NAME_A = 'w1700-made-up-a';
const NAME_B = 'w1700-made-up-b';
const ISSUED = 1800000000.25;   // a made-up time, in seconds, the token a call carries was issued at
const LIFETIME = 3600;          // how long the server's access tokens run (ACCESS_TOKEN_TTL's default, 60 minutes)

//  a token in the shape the server issues, to one made-up account, at a made-up time. Nothing here checks a signature,
//  and the page does not either: the server checks every call
const tokenFor = (uid: string, sub: string, issuedAt: number) => {
  const claims = btoa(JSON.stringify({ sub, uid, type: 'access', role: 'user', gen: 0, chain: `w1700-made-up-chain-${sub}`,
                                       exp: issuedAt + LIFETIME }))
    .replace(/=+$/, '').replace(/\+/g, '-').replace(/\//g, '_');
  return `w1700-made-up-head.${claims}.w1700-made-up-signature`;
};
const A_RAN_OUT = tokenFor('w1700-made-up-uid-a', NAME_A, ISSUED);            // the token A's call carried, run out
const A_ELSEWHERE = tokenFor('w1700-made-up-uid-a', NAME_A, ISSUED + 3000);   // another tab's renewal of A's sign-in
const A_OLDER = tokenFor('w1700-made-up-uid-a', NAME_A, ISSUED - 3000);       // A's, issued before the one the call carried
const B_TOKEN = tokenFor('w1700-made-up-uid-b', NAME_B, ISSUED + 3000);
const A_REFRESH = 'w1700-made-up-refresh-a-1';
const A_REFRESH_ELSEWHERE = 'w1700-made-up-refresh-a-2';
const A_REFRESH_ENDED = 'w1700-made-up-refresh-a-ended';
const B_REFRESH = 'w1700-made-up-refresh-b-1';
const EXPIRED = { detail: 'Invalid or expired token: Signature has expired.' };
const REPLAYED = { detail: 'This refresh token was already used, so the sign-in it belongs to is ended, wherever it was used: sign in again.' };
const PANELS = ['ws:output-history', 'ws:user-prefs', 'ws:identity'];

type Call = { url: string; auth: string | null };
type Told = { what: string; token: string | null };
type Reply = { ok: boolean; status: number; json: () => Promise<unknown> };

//  every hold a case makes, let go after it if the case did not, so no promise is left waiting
const holds: Array<() => void> = [];
function hold() {
  let give!: () => void;
  const promise = new Promise<void>(r => { give = r; });
  holds.push(() => give());
  return { promise, give: () => give() };
}

const told: Told[] = [];
const hear = (e: Event) => { told.push({ what: e.type, token: localStorage.getItem('workstation_token') }); };

//  another tab of this browser writes the storage this one shares, and the browser fires 'storage' here for each write
function anotherTab(writes: [string, string][]) {
  for (const [key, value] of writes) {
    const oldValue = localStorage.getItem(key);
    localStorage.setItem(key, value);
    window.dispatchEvent(new StorageEvent('storage', { key, oldValue, newValue: value, storageArea: localStorage }));
  }
}
const renewedElsewhere = (): [string, string][] => [['workstation_token', A_ELSEWHERE], ['workstation_refresh', A_REFRESH_ELSEWHERE]];

//  the server. `held`: the first call to that url is held until the case lets it go, its answer decided by the token it
//  carried; `renewal`: how this tab's own renewal is met - 'unreachable' (held, then the network fails it) or 'replayed'
//  (the refresh token was used already, by the other tab: refused, and the sign-in it belongs to ended)
function server(opts: { held?: string; renewal?: 'unreachable' | 'replayed' } = {}) {
  const calls: Call[] = [];
  const takes = new Map<string, string>([[A_ELSEWHERE, NAME_A], [B_TOKEN, NAME_B]]);
  const state = { asked: false, renewAsked: false };
  const first = hold();
  const renew = hold();
  const reply = (status: number, b: unknown): Reply => ({ ok: status < 400, status, json: async () => b });
  const answer = async (url: string, auth: string | null, body?: unknown): Promise<{ status: number; body: unknown }> => {
    calls.push({ url, auth });
    if (calls.length > 20) return { status: 503, body: { detail: 'W1700 stand-in: a call was sent again and again' } };
    if (url === RENEW) {
      state.renewAsked = true;
      const sent = (body ?? {}) as { refresh_token?: string };
      if (opts.renewal === 'unreachable') { await renew.promise; throw new TypeError('W1700 stand-in: the network failed'); }
      if (opts.renewal === 'replayed' && sent.refresh_token === A_REFRESH) {
        await renew.promise;
        takes.delete(A_ELSEWHERE);   // W1503: a refresh token used again ends the sign-in it belongs to, wherever it is
        return { status: 401, body: REPLAYED };
      }
      return { status: 401, body: { detail: 'This sign-in has ended: sign in again.' } };
    }
    const who = auth ? takes.get(auth.replace(/^Bearer /, '')) : undefined;   // decided as the call arrives
    if (url === opts.held && calls.filter(c => c.url === url).length === 1) { state.asked = true; await first.promise; }
    if (!who) return { status: 401, body: EXPIRED };
    return { status: 200, body: url === ME ? { user: { username: who, role: 'user' } } : { read: url, for: who } };
  };
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit): Promise<Reply> => {
    const auth = (init?.headers as Record<string, string> | undefined)?.Authorization ?? null;
    const a = await answer(url, auth, init?.body ? JSON.parse(String(init.body)) : undefined);
    return reply(a.status, a.body);
  }));
  //  axios's network, alone: its interceptors (lib/auth.ts's) run as they do in the page
  const adapter: AxiosAdapter = async config => {
    const auth = (config.headers?.Authorization as string | undefined) ?? null;
    const a = await answer(String(config.url), auth);
    const res: AxiosResponse = { data: a.body, status: a.status, statusText: '', headers: {}, config };
    if (a.status >= 400) throw new AxiosError(`Request failed with status code ${a.status}`, 'ERR_BAD_REQUEST', config, null, res);
    return res;
  };
  return { calls, state, adapter, letGo: () => first.give(), letRenewalGo: () => renew.give() };
}

//  the page's address, with assign recorded instead of followed
function at(pathname: string) {
  const assign = vi.fn();
  vi.stubGlobal('location', { ...window.location, pathname, search: '', hash: '', assign });
  return assign;
}

//  the token layer installed fresh, with what this browser holds at boot; every panel's event heard from then on
let booted: { ax: typeof axios; adapter: typeof axios.defaults.adapter } | null = null;
async function boot(token: string | null, refresh: string | null, adapter?: AxiosAdapter) {
  vi.resetModules();
  const auth = await import('./auth');
  const ax = (await import('axios')).default;
  ax.interceptors.request.clear();
  ax.interceptors.response.clear();
  booted = { ax, adapter: ax.defaults.adapter };
  if (adapter) ax.defaults.adapter = adapter;
  if (token) localStorage.setItem('workstation_token', token);
  if (refresh) localStorage.setItem('workstation_refresh', refresh);
  auth.installAuth();
  PANELS.forEach(p => window.addEventListener(p, hear));
  return { auth, ax };
}

describe('a 401 after another tab renewed the same sign-in is sent again with that tab\'s token, and the boot probe ends no session on it (W1700)', () => {
  afterEach(async () => {
    holds.splice(0).forEach(go => go());
    await new Promise(r => setTimeout(r, 0));
    PANELS.forEach(p => window.removeEventListener(p, hear));
    told.length = 0;
    if (booted) booted.ax.defaults.adapter = booted.adapter;
    booted = null;
    vi.unstubAllGlobals();
    localStorage.clear();
  });

  it('a call answered 401 after another tab renewed A\'s sign-in is sent again once with that tab\'s token, and answered', async () => {
    const assign = at('/my-work');
    const srv = server({ held: DATA });
    const { auth } = await boot(A_RAN_OUT, A_REFRESH);
    const pending = window.fetch(DATA);
    await vi.waitFor(() => expect(srv.state.asked).toBe(true));
    anotherTab(renewedElsewhere());
    srv.letGo();
    const res = await pending;
    expect(res.status).toBe(200);
    expect(await res.json()).toEqual({ read: DATA, for: NAME_A });
    expect(srv.calls.map(c => [c.url, c.auth])).toEqual([[DATA, `Bearer ${A_RAN_OUT}`], [DATA, `Bearer ${A_ELSEWHERE}`]]);
    expect([auth.getToken(), auth.getRefreshToken()]).toEqual([A_ELSEWHERE, A_REFRESH_ELSEWHERE]);
    expect(told).toEqual([]);
    expect(assign).not.toHaveBeenCalled();
  });

  it('an axios call answered 401 after another tab renewed A\'s sign-in is sent again once with that tab\'s token, and answered', async () => {
    const assign = at('/my-work');
    const srv = server({ held: DATA });
    const { auth, ax } = await boot(A_RAN_OUT, A_REFRESH, srv.adapter);
    const pending = ax.get(DATA);
    await vi.waitFor(() => expect(srv.state.asked).toBe(true));
    anotherTab(renewedElsewhere());
    srv.letGo();
    const res = await pending;
    expect(res.status).toBe(200);
    expect(res.data).toEqual({ read: DATA, for: NAME_A });
    expect(srv.calls.map(c => [c.url, c.auth])).toEqual([[DATA, `Bearer ${A_RAN_OUT}`], [DATA, `Bearer ${A_ELSEWHERE}`]]);
    expect([auth.getToken(), auth.getRefreshToken()]).toEqual([A_ELSEWHERE, A_REFRESH_ELSEWHERE]);
    expect(told).toEqual([]);
    expect(assign).not.toHaveBeenCalled();
  });

  it('the boot probe answered 401 after another tab renewed A\'s sign-in keeps the renewed tokens and sends nobody to sign in', async () => {
    const assign = at('/my-work');
    const srv = server({ held: ME });
    const { auth } = await boot(A_RAN_OUT, A_REFRESH);
    const probe = auth.sendSignedOutToLogin();
    await vi.waitFor(() => expect(srv.state.asked).toBe(true));
    anotherTab(renewedElsewhere());
    srv.letGo();
    await probe;
    expect(srv.calls.map(c => [c.url, c.auth])).toEqual([[ME, `Bearer ${A_RAN_OUT}`], [ME, `Bearer ${A_ELSEWHERE}`]]);
    expect([auth.getToken(), auth.getRefreshToken()]).toEqual([A_ELSEWHERE, A_REFRESH_ELSEWHERE]);
    expect(told).toEqual([]);
    expect(assign).not.toHaveBeenCalled();
    expect(await auth.whoami()).toEqual({ mode: 'authenticated', username: NAME_A, role: 'user' });
  });

  it('a call whose own renewal could not reach the server while another tab renewed A\'s sign-in is sent again with that tab\'s token', async () => {
    const assign = at('/my-work');
    const srv = server({ renewal: 'unreachable' });
    const { auth } = await boot(A_RAN_OUT, A_REFRESH);
    const pending = window.fetch(DATA);
    await vi.waitFor(() => expect(srv.state.renewAsked).toBe(true));
    anotherTab(renewedElsewhere());
    srv.letRenewalGo();
    const res = await pending;
    expect(res.status).toBe(200);
    expect(srv.calls.map(c => [c.url, c.auth])).toEqual([[DATA, `Bearer ${A_RAN_OUT}`], [RENEW, null], [DATA, `Bearer ${A_ELSEWHERE}`]]);
    expect([auth.getToken(), auth.getRefreshToken()]).toEqual([A_ELSEWHERE, A_REFRESH_ELSEWHERE]);
    expect(told).toEqual([]);
    expect(assign).not.toHaveBeenCalled();
  });

  it('a call whose own renewal is answered as a replay is sent again once with that tab\'s token, and refused, so the page says the session ended', async () => {
    const assign = at('/my-work');
    const srv = server({ renewal: 'replayed' });
    const { auth } = await boot(A_RAN_OUT, A_REFRESH);
    const pending = window.fetch(DATA);
    await vi.waitFor(() => expect(srv.state.renewAsked).toBe(true));
    anotherTab(renewedElsewhere());
    srv.letRenewalGo();
    const res = await pending;
    expect(res.status).toBe(401);
    expect(srv.calls.map(c => [c.url, c.auth])).toEqual([[DATA, `Bearer ${A_RAN_OUT}`], [RENEW, null], [DATA, `Bearer ${A_ELSEWHERE}`]]);
    expect([auth.getToken(), auth.getRefreshToken()]).toEqual([null, null]);
    expect(assign).toHaveBeenCalledTimes(1);
    expect(assign).toHaveBeenCalledWith('/login?session=ended&next=%2Fmy-work');
  });

  it('the boot probe answered 401 after another tab stored an older token of A\'s ends no session: it acts only for the token it asked about', async () => {
    const assign = at('/my-work');
    const srv = server({ held: ME });
    const { auth } = await boot(A_RAN_OUT, A_REFRESH);
    const probe = auth.sendSignedOutToLogin();
    await vi.waitFor(() => expect(srv.state.asked).toBe(true));
    anotherTab([['workstation_token', A_OLDER]]);
    srv.letGo();
    await probe;
    expect(srv.calls.map(c => [c.url, c.auth])).toEqual([[ME, `Bearer ${A_RAN_OUT}`]]);
    expect([auth.getToken(), auth.getRefreshToken()]).toEqual([A_OLDER, A_REFRESH]);
    expect(told).toEqual([]);
    expect(assign).not.toHaveBeenCalled();
  });

  it('a call answered 401 after another tab stored an older token of A\'s is not sent again with it, as before', async () => {
    const assign = at('/my-work');
    const srv = server({ held: DATA });
    const { auth } = await boot(A_RAN_OUT, A_REFRESH);
    const pending = window.fetch(DATA);
    await vi.waitFor(() => expect(srv.state.asked).toBe(true));
    anotherTab([['workstation_token', A_OLDER]]);
    srv.letGo();
    const res = await pending;
    expect(res.status).toBe(401);
    expect(srv.calls.map(c => [c.url, c.auth])).toEqual([[DATA, `Bearer ${A_RAN_OUT}`]]);
    expect([auth.getToken(), auth.getRefreshToken()]).toEqual([A_OLDER, A_REFRESH]);
    expect(assign).not.toHaveBeenCalled();
  });

  it('a call answered 401 after another tab signed B in is not sent again with B\'s token, as before', async () => {
    const assign = at('/my-work');
    const srv = server({ held: DATA });
    const { auth } = await boot(A_RAN_OUT, A_REFRESH);
    const pending = window.fetch(DATA);
    await vi.waitFor(() => expect(srv.state.asked).toBe(true));
    anotherTab([['workstation_token', B_TOKEN], ['workstation_refresh', B_REFRESH]]);
    srv.letGo();
    const res = await pending;
    expect(res.status).toBe(401);
    expect(srv.calls.map(c => [c.url, c.auth])).toEqual([[DATA, `Bearer ${A_RAN_OUT}`]]);
    expect([auth.getToken(), auth.getRefreshToken()]).toEqual([B_TOKEN, B_REFRESH]);
    expect(assign).not.toHaveBeenCalled();
  });

  it('the boot probe answered 401 for the token it asked about, which cannot be renewed, still sends the page to sign in, saying the session ended', async () => {
    const assign = at('/my-work');
    const srv = server();
    const { auth } = await boot(A_RAN_OUT, A_REFRESH_ENDED);
    await auth.sendSignedOutToLogin();
    expect(srv.calls.map(c => [c.url, c.auth])).toEqual([[ME, `Bearer ${A_RAN_OUT}`], [RENEW, null]]);
    expect([auth.getToken(), auth.getRefreshToken()]).toEqual([null, null]);
    expect(assign).toHaveBeenCalledTimes(1);
    expect(assign).toHaveBeenCalledWith('/login?session=ended&next=%2Fmy-work');
  });
});
