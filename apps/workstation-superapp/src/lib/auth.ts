// §14 (W296) — the front door's token layer. Honest semantics:
//  - AUTH OFF (default single-user mode): everything works with no token; the UI says so plainly.
//  - AUTH ON: the stored bearer token rides on EVERY /api call (fetch + axios) without touching
//    the dozens of existing call sites; 401s surface as a redirect to /login.
//  - W1253: a 401 first renews the session once with the stored refresh token; only one it cannot renew goes to
//    /login, which says the session ended and sends the person back to the page they were on.
// Registration stays Owner-curated (the backend's /register is admin-only by design) — the login
// page never pretends self-serve signup exists.
import { silenceIsRight } from '../components/ReadFailures';   // W961 (FU-1181)
import axios, { AxiosError } from 'axios';
import type { AxiosResponse, InternalAxiosRequestConfig } from 'axios';   // W1253 - an axios call sent again
import { bodyOrNull } from './api';   // W960 (FU-1181)
import { bodyDetail } from './api';   // W1013 - a refusal's reason, in the one reading
import { sameSignIn } from './sameSignIn';   // W1691 - the same-sign-in rule W1688's read and push ask
import { newerForSameAccount } from './sameSignIn';   // W1700 - a token another tab renewed the same sign-in to
//  W1750 (FU-2031) - the sign-in this page load acts for, and whether a call is an act it may not send now
import { installPageSignIn, refusesAct, PAGE_SIGN_IN_CHANGED_ACT } from './pageSignIn';
import { thisTabChangedSignIn } from './pageSignIn';   // G185 (review 2)

import { HELP_KEY, noteHeader, noteHelp, noteResponse } from './helpFirst';   // G190 (FU-3610) - help first, from every answer
import { FROM_HEADER, SEND_HEADER, outsideOn, takeTick } from './sendOutside';   // FU-3771 - the person's own tick
import { heard, pageNow } from './whyStayed';   // FU-3774 - why an answer was not sent outside
import { BUSY_TRIES, busyBody, saysBusy, waitItsTurn } from './busy';   // G155 review 2 - a busy answer is tried again

const KEY = 'workstation_token';
//  W1253 - the refresh token the sign-in hands out beside the access token (lib/auth.ts renews a session with it)
const REFRESH_KEY = 'workstation_refresh';

// §9 (W352) — "My Work" and prefs are a PER-BROWSER store (localStorage). On a shared browser that
// would leak one user's history to the next, contradicting the §9 "personalised to each user's
// history" intent. Clearing the local history+prefs on every identity change (login AND logout)
// closes that at a single choke point covering all call sites. (A durable per-USER server-side
// store is the larger follow-up, tracked in the backlog — this is the honest minimum.)
function _clearLocalUserData(): void {
  try {
    //  W1253 - and the last sign-in's refresh token: it renews only the session it was handed out with
    localStorage.removeItem(REFRESH_KEY);
    localStorage.removeItem('ws_output_history_v1');
    localStorage.removeItem('ws_user_prefs_v1');
    localStorage.removeItem('ws_user_prefs_for_v1');   // G58 (FU-2190) - whose they were goes with them
  } catch { silenceIsRight('with no browser storage there is nothing to clear at sign-out')(); }
}

//  W1687 (FU-1962) - every panel is told that who is signed in has changed only once the token is stored, or removed.
//  setToken told them first and stored the token after, so a panel that read the token when told found the last one:
//  App.tsx's workspace sync read nothing at a sign-in made in the page (or, signing in over another sign-in, read with
//  the last person's token). The same three events, in the same order.
function _tellWhoChanged(): void {
  thisTabChangedSignIn();   // G185 review 2 - before any panel is told, and so before any of them asks the server
  window.dispatchEvent(new CustomEvent('ws:output-history'));
  window.dispatchEvent(new CustomEvent('ws:user-prefs'));
  //  W1076 - and whatever a page holds for the person who was signed in: the avatar's conversation set it aside
  window.dispatchEvent(new CustomEvent('ws:identity'));
}

export const getToken = (): string | null => localStorage.getItem(KEY);
export const setToken = (t: string): void => { _clearLocalUserData(); localStorage.setItem(KEY, t); _tellWhoChanged(); };
export const clearToken = (): void => { localStorage.removeItem(KEY); _clearLocalUserData(); _tellWhoChanged(); };

//  W1253 - the refresh token, stored after setToken (which clears the last sign-in's) and replaced at each renewal; a
//  sign-in that handed out none stores none, and then a session that runs out ends as it did before
export const getRefreshToken = (): string | null => localStorage.getItem(REFRESH_KEY);
export const setRefreshToken = (r: string | null | undefined): void => {
  if (r) localStorage.setItem(REFRESH_KEY, r);
  else localStorage.removeItem(REFRESH_KEY);
};

/** W1253 - the page a sign-in sends the person back to: a path on this site, or '/' for anything else. The sign-in page
 *  reads it from its own address (?next=), which anyone can write in a link, so it is never an address on another site
 *  (an open redirect): it starts with one '/', holds no backslash or control character, resolves to this page's own
 *  origin to a path that does not start with '//', and is not the sign-in page itself. */
export function returnPath(raw: string | null | undefined): string {
  if (!raw || !raw.startsWith('/') || raw.startsWith('//') || raw.includes('\\')) return '/';
  if ([...raw].some(c => c.charCodeAt(0) < 32 || c.charCodeAt(0) === 127)) return '/';
  const origin = window.location.origin;
  let u: URL;
  try { u = new URL(raw, origin); } catch { return '/'; }
  const path = u.pathname + u.search + u.hash;
  if (u.origin !== origin || path.startsWith('//') || u.pathname.replace(/\/+$/, '') === '/login') return '/';
  return path;
}

/** W1253 - the sign-in page's address, from the page the person is on: ?session=ended when a session they held ended,
 *  so the sign-in page says so, and ?next= with the page they were on (not the home page), so a sign-in sends them
 *  back to it. */
export function signInAddress(ended: boolean): string {
  const here = window.location;
  const back = returnPath(`${here.pathname}${here.search ?? ''}${here.hash ?? ''}`);
  const q = new URLSearchParams();
  if (ended) q.set('session', 'ended');
  if (back !== '/') q.set('next', back);
  const s = q.toString();
  return s ? `/login?${s}` : '/login';
}

//  G185 - THE PAGES ANYONE MAY READ WITHOUT AN ACCOUNT: what this browser keeps, and what is known of the platform's
//  accessibility. They ask the server for nothing a sign-in guards; the shell around them may, and is refused.
export const OPEN_PAGES = ['/kept-in-your-browser', '/accessibility'];
export const openPage = (pathname: string): boolean => OPEN_PAGES.includes(pathname.replace(/\/+$/, '').toLowerCase());

/** W1233, W1253 - the page goes to the sign-in page, from anywhere but that page. A token still held is one the server
 *  no longer takes, so it is cleared; what the person was typing is kept (lib/drafts.ts). `ended` says a session they
 *  held has ended, and the sign-in page says so. */
export function goToSignIn(ended: boolean): void {
  if (window.location.pathname === '/login') return;
  //  W1671 - the page an invitation's link opens is for a person with no sign-in yet: it is never sent away from, however
  //  its address is written (the router matches it in any case and with a closing '/'), so its token never rides into
  //  ?next=, which the browser sends to the server and its access log (review 2)
  if (window.location.pathname.replace(/\/+$/, '').toLowerCase() === '/set-password') return;
  //  G176 (FU-3489) - nor is the page that takes a complaint about a person's data: it is for people with no account
  if (window.location.pathname.replace(/\/+$/, '').toLowerCase() === '/data-complaint') return;
  //  G185 (FU-3513, FU-3514) - nor the two pages anyone may read without an account
  if (openPage(window.location.pathname)) return;
  if (getToken() || getRefreshToken()) clearToken();
  window.location.assign(signInAddress(ended));
}

//  W1253 - ONE SILENT REFRESH. The access token lasts ACCESS_TOKEN_TTL (60 minutes by default). When it ran out, the
//  next /api call answered 401 and the page cleared the token and went to /login with nothing said, and what the person
//  was typing was lost, though the sign-in had handed out a refresh token (REFRESH_TOKEN_TTL, 7 days by default) that
//  the page never kept. Now a 401 to a call that carried the sign-in renews it with the stored refresh token (POST
//  /api/v1/auth/refresh), once, and sends that call again, once:
//  - every 401 that comes while the exchange is out waits for that same exchange (renewing), and one that comes after
//    it is sent again with the token it gave (renewed): concurrent 401s share one refresh;
//  - the exchange and the call sent again go out on the browser's own fetch, past this layer, and an axios call sent
//    again is marked so, so neither can start another: it never loops;
//  - a renewal is the same person: the tokens are replaced in place, and nothing of theirs is cleared;
//  - the routes that hand out tokens are never renewed: their 401 is their answer;
//  - only when the exchange fails, or the call sent again is refused again, is the person sent to sign in.
//  W2701 (an adviser demo; the Owner, 5 Dec 2026) - THE SIGN-IN PAGE SAYS WHY THE SIGN-IN ENDED. A renewal the server
//  refuses carries its reason (agentic_core/auth/core.py: a second factor enrolled - W1957b's ENDED_BY_SECOND_FACTOR -,
//  a password changed, a sign-out everywhere, a reset, a recovery link, a suspension, a replayed token), and the page
//  said only "Your session ended". The sentence is kept in this tab's session storage, only when it is one of the
//  server's own, word for word (ENDED_SENTENCES), and the sign-in page says it once.
export const ENDED_SAID_KEY = 'ws_sign_in_ended_said';
//  W2701 review 1 - the server's sentences, word for word (agentic_core/auth/core.py: every module sentence that begins
//  "This sign-in" or "This refresh token", ENDED_SAID's among them; test_w2701 holds the two lists equal). Only one of
//  these is kept or said, so nothing else in the tab's storage can be shown as a reason, and none names anyone.
export const ENDED_SENTENCES: readonly string[] = [
  "This sign-in was issued before a sign-in could be ended: sign in again.",
  "This sign-in was ended by a change of the account's password: sign in again.",
  "This sign-in has ended: sign in again.",
  "This refresh token was already used, so the sign-in it belongs to is ended, wherever it was used: sign in again.",
  "This sign-in was ended when the account signed out everywhere: sign in again.",
  "This sign-in was ended when a second factor was enrolled on the account: sign in again.",
  "This sign-in was ended when the account's second factor was reset: sign in again.",
  "This sign-in was ended when a recovery link was issued for the account: sign in again.",
  "This sign-in was ended when the account was suspended: sign in again.",
];
export function endedReason(body: { detail?: unknown } | null): string | null {
  const d = body?.detail;
  return typeof d === 'string' && ENDED_SENTENCES.includes(d) ? d : null;
}
function keepEndedSaid(why: string): void {
  try { sessionStorage.setItem(ENDED_SAID_KEY, why); }
  catch { silenceIsRight('with no browser storage the sign-in page says only that the session ended')(); }
}
/** W2701 - the reason kept for the sign-in page, or null; `forget` takes it away once it has been said. */
export function endedSaid(forget = false): string | null {
  try {
    const why = endedReason({ detail: sessionStorage.getItem(ENDED_SAID_KEY) });
    if (forget) sessionStorage.removeItem(ENDED_SAID_KEY);
    return why;
  } catch { return null; }
}

let sendRaw: typeof window.fetch | null = null;
let renewing: Promise<string | null> | null = null;
let renewed: { from: string; to: string } | null = null;
const handsOutTokens = (url: string) =>
  ['/api/v1/auth/token', '/api/v1/auth/refresh', '/api/v1/auth/signup'].includes(url.split('?')[0]);
const fires401 = (url: string) => url.startsWith('/api') && !url.includes('/auth/');

async function exchange(): Promise<string | null> {
  const held = getRefreshToken();
  const from = getToken();
  if (!held || !from || !sendRaw) return null;
  let r: Response;
  try {
    r = await sendRaw('/api/v1/auth/refresh', {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ refresh_token: held }),
    });
  } catch { return null; }
  //  signed in or out while the exchange was out: what it answered belongs to a session that is gone
  if (getRefreshToken() !== held || getToken() !== from) return null;
  const d = r.ok ? await bodyOrNull<{ access_token?: string; refresh_token?: string }>(r) : null;
  const why = r.ok ? null : endedReason(await bodyOrNull<{ detail?: unknown }>(r));   // W2701 - read before the check below
  //  W1691 - and asked again after the last wait, before anything is stored or removed. The body is read after the
  //  headers, and a sign-out, or another person's sign-in, can come while it is read (in this page, or in another tab,
  //  which shares this storage): the renewed tokens were stored over the next person's, so this browser, every tab of
  //  it, went on as the last person though every panel had been told of the next; after a sign-out alone it was signed
  //  back in; and an answer with no token in it removed the next person's refresh token. A renewal is for the sign-in
  //  it started under: the same refresh token (every sign-in, sign-out and renewal replaces it) and the same sign-in by
  //  W1688's rule (lib/sameSignIn.ts). When either has changed it stores nothing, removes nothing and tells nobody.
  if (getRefreshToken() !== held || !sameSignIn(from, getToken())) return null;
  if (!d?.access_token) {
    localStorage.removeItem(REFRESH_KEY);   // refused (run out, or its account removed): it renews nothing now
    if (why) keepEndedSaid(why);            // W2701 - the server's reason, for the sign-in page
    return null;
  }
  localStorage.setItem(KEY, d.access_token);
  setRefreshToken(d.refresh_token ?? held);
  renewed = { from, to: d.access_token };
  return d.access_token;
}

/** W1253 - the token to send a call the server refused (401) again with, or null when it is not sent again: it carried
 *  no sign-in, it went to a route that hands out tokens, the sign-in changed while it was out, or the exchange failed.
 *  W1700 - or the token another tab renewed the same sign-in to (below). */
async function retryToken(sentWith: string | null | undefined, url: string): Promise<string | null> {
  if (!sentWith || handsOutTokens(url)) return null;
  const now = getToken();
  if (renewed && renewed.from === sentWith && now === renewed.to) return now;   // renewed while this call was out
  //  W1700 - RENEWED IN ANOTHER TAB. The tabs of one browser share this storage, and `renewed` is this tab's alone: a
  //  call refused after another tab renewed the same sign-in was not sent again (the token held was not the one it
  //  carried), so the page said it failed though the session was good. A token held now that was issued to the same
  //  account after the one the call carried (lib/sameSignIn.ts) is the same person's: the call is sent again with it,
  //  once, as with a renewal made here.
  if (newerForSameAccount(sentWith, now)) return now;
  if (now !== sentWith) return null;
  if (!renewing) renewing = exchange().finally(() => { renewing = null; });
  const renewedHere = await renewing;
  if (renewedHere) return renewedHere;
  //  W1700 - and asked again after the last wait: a renewal made here renews nothing when another tab's renewal replaced
  //  the refresh token while it was out (exchange sets its answer aside then), and that tab's token is the same
  //  person's: the call is sent again with it, once.
  const later = getToken();
  return newerForSameAccount(sentWith, later) ? later : null;
}

/** W1253 - a 401 nothing renewed: the session the call was sent under has ended, and the page goes to sign in, saying
 *  so when the call carried a sign-in. A call sent under an earlier sign-in (the one held changed while it was out)
 *  ends nothing, and a sign-in call (/auth/ in the url) never sends the page anywhere: its own page says why. */
function ended401(sentWith: string | null | undefined, url: string): void {
  if (!fires401(url) || getToken() !== (sentWith ?? null)) return;
  goToSignIn(!!sentWith);
}

/** FU-3774 - a fetch's answer read beside the page's own reading, for why it was not sent outside. A streamed one is read by
 *  lib/agui.ts frame by frame, never here: a second reader would keep a stopped stream running. */
function hearing(res: Response, url: string, method: string, from: string): Response {
  if (outsideOn() && res.ok && url.startsWith('/api') && (res.headers.get('content-type') ?? '').includes('json')) {
    void bodyOrNull(res.clone()).then(d => heard(d, method, from));
  }
  return res;
}

let installed = false;

/** Install the token onto every /api call (fetch + axios). Idempotent; call once at app boot. */
export function installAuth(): void {
  if (installed) return;
  installed = true;
  //  W1750 (FU-2031) - A PAGE LEFT OPEN ACROSS ANOTHER TAB'S SIGN-IN ACTS FOR NOBODY. The sign-in this page load acts for
  //  is held from here (lib/pageSignIn.ts); once another tab signs in as someone else, or out, both wrappers below refuse
  //  every act (an /api call that is not GET or HEAD, but the sign-in routes) in the browser, before anything reaches the
  //  network: axios with an error whose response is 409 and the sentence, fetch with a Response(409) that carries it. A
  //  read is let through (it answers for the account signed in now, and App.tsx's shell shows none of it). The renewal's
  //  own send (sendRaw) is not wrapped: it carries the token it renews.
  installPageSignIn();
  // §14 (W317) — the documented 401→/login redirect is REAL now: a session that expires (or a
  // token that was revoked) lands the user on the login page instead of an app full of silently
  // failing calls. The login page itself is exempt so its own error text keeps working.
  // W1233 - it fires on a 401 from an /api call whether or not a token was held, and clears a held one first. It
  // used to fire only for a session that held a token, so a visitor who never signed in was shown the Command
  // Center with every read failing (HTTP 401) instead of the sign-in page. Sign-in calls (/auth/ in the url) never
  // fire it, on either path. Auth-off mode never answers 401, so it never redirects.
  // W1253 - and first, one silent refresh (retryToken); only a 401 it could not cure goes to sign in (ended401).
  type Sent = { _w1253SentWith?: string | null; _w1253Again?: boolean; _g155Busy?: number; _g181Asked?: boolean; _w3544From?: string };
  axios.interceptors.request.use(cfg => {
    if (refusesAct(cfg.method, cfg.url ?? '')) {   // W1750 - not sent: the page's sign-in changed in another tab
      const data = { detail: PAGE_SIGN_IN_CHANGED_ACT };
      return Promise.reject(new AxiosError(PAGE_SIGN_IN_CHANGED_ACT, 'ERR_PAGE_SIGN_IN_CHANGED', cfg, null,
        { data, status: 409, statusText: 'Conflict', headers: {}, config: cfg } as AxiosResponse));
    }
    const t = getToken();
    if (t && (cfg.url ?? '').startsWith('/api')) {
      cfg.headers = cfg.headers ?? {};
      (cfg.headers as Record<string, string>)['Authorization'] = `Bearer ${t}`;
    }
    //  FU-3771 - the person's own tick, when the form that sends this has one (lib/sendOutside.ts). Asked once for each
    //  call: one sent again keeps the mark it has, and never takes another
    const c = cfg as typeof cfg & Sent;
    if (!c._g181Asked && (cfg.url ?? '').startsWith('/api')) {
      c._g181Asked = true;
      const h = (cfg.headers = cfg.headers ?? {}) as unknown as Record<string, string>;
      const mark = takeTick(cfg.method, cfg.url ?? '', h[FROM_HEADER]);
      delete h[FROM_HEADER];
      if (mark) h[SEND_HEADER] = mark;
    }
    c._w3544From ??= pageNow();                      // FU-3774 - the page its answer is for
    (cfg as typeof cfg & Sent)._w1253SentWith = t;   // W1253 - the sign-in this call carries
    return cfg;
  });
  //  W1253 - a refused axios call is renewed and sent again once (_w1253Again marks the second send), whether axios
  //  threw for it or the caller takes every status (validateStatus); the second send's own 401 comes back through here
  const again = async (cfg: (InternalAxiosRequestConfig & Sent) | undefined, url: string): Promise<AxiosResponse | null> => {
    if (!cfg || cfg._w1253Again) return null;
    const fresh = await retryToken(cfg._w1253SentWith, url);
    if (!fresh) return null;
    cfg._w1253Again = true;
    return axios.request(cfg);
  };
  //  G155 review 2 - a call the platform was too busy to start is sent again after the wait it names (lib/busy.ts); the
  //  second send passes the request interceptor above, so a page whose sign-in changed meanwhile still sends no act
  const patiently = async (r: AxiosResponse | undefined, cfg: (InternalAxiosRequestConfig & Sent) | undefined):
      Promise<AxiosResponse | null> => {
    const tried = cfg?._g155Busy ?? 0;
    if (!cfg || tried >= BUSY_TRIES || !String(cfg.url ?? '').startsWith('/api') || !saysBusy(r?.status, r?.data)) return null;
    if (!await waitItsTurn(r?.data, cfg.signal as AbortSignal | undefined)) return null;
    cfg._g155Busy = tried + 1;
    return axios.request(cfg);
  };
  //  G190 (FU-3610) - help first: an answer that carries it is drawn by the one component, and the page is handed the rest
  const helpOf = (r: AxiosResponse | undefined) => {
    noteHeader(r?.headers?.['x-help-first'], String(r?.config?.method ?? 'get').toUpperCase() === 'GET');
    if (!r?.data || typeof r.data !== 'object' || !(HELP_KEY in r.data)) return;
    noteHelp(r.data, String(r.config?.method ?? 'get').toUpperCase() === 'GET');
    delete r.data[HELP_KEY];
  };
  axios.interceptors.response.use(
    async r => {
      const url = String(r?.config?.url ?? '');
      const turn = await patiently(r, r?.config as InternalAxiosRequestConfig & Sent);
      if (turn) return turn;
      helpOf(r);
      if (r?.status < 300 && url.startsWith('/api')) {    // FU-3774 - why it was not sent outside, when it says so
        heard(r.data, r.config?.method, (r.config as InternalAxiosRequestConfig & Sent)._w3544From ?? '');
      }
      if (r?.status !== 401 || !url.startsWith('/api')) return r;
      const cfg = r.config as InternalAxiosRequestConfig & Sent;
      const second = await again(cfg, url);
      if (second) return second;
      ended401(cfg?._w1253SentWith, url);
      return r;
    },
    async err => {
      const url = String(err?.config?.url ?? '');
      const turn = await patiently(err?.response, err?.config);
      if (turn) return turn;
      helpOf(err?.response);
      if (err?.response?.status === 401 && url.startsWith('/api')) {
        const cfg = err.config as InternalAxiosRequestConfig & Sent;
        const second = await again(cfg, url);
        if (second) return second;
        ended401(cfg?._w1253SentWith, url);
      }
      return Promise.reject(err);
    },
  );
  const rawFetch = window.fetch.bind(window);
  sendRaw = rawFetch;
  //  G155 review 2 - the same for fetch. A Request's body is used up by a send, so a copy is kept; a body that is itself a
  //  stream cannot be sent twice and is not
  const origFetch = async (input: RequestInfo | URL, init?: RequestInit): Promise<Response> => {
    const asRequest = typeof Request !== 'undefined' && input instanceof Request;
    const url = typeof input === 'string' ? input : input instanceof URL ? input.href : input.url;
    if (!url.startsWith('/api') || (typeof ReadableStream !== 'undefined' && init?.body instanceof ReadableStream)) {
      return rawFetch(input, init);
    }
    for (let tried = 0; ; tried += 1) {
      const spare = asRequest && tried < BUSY_TRIES ? (input as Request).clone() : input;
      const res = noteResponse(await rawFetch(input, init), init?.method ?? (asRequest ? (input as Request).method : 'GET'), url);
      const busy = tried < BUSY_TRIES ? await busyBody(res) : null;
      if (!busy || !await waitItsTurn(busy, init?.signal ?? (asRequest ? (input as Request).signal : null))) return res;
      if (refusesAct(init?.method ?? (asRequest ? (input as Request).method : 'GET'), url)) return res;
      input = spare;
    }
  };
  window.fetch = async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = typeof input === 'string' ? input : input instanceof URL ? input.href : input.url;
    //  W1750 - an act is answered here, in the browser, once the page's sign-in changed in another tab: nothing is sent
    const method = init?.method ?? (typeof Request !== 'undefined' && input instanceof Request ? input.method : 'GET');
    if (refusesAct(method, url)) {
      return new Response(JSON.stringify({ detail: PAGE_SIGN_IN_CHANGED_ACT }),
                          { status: 409, headers: { 'Content-Type': 'application/json' } });
    }
    const t = getToken();
    //  W1253 - a call that may be sent again keeps a copy of its Request, whose body the first send uses up
    const spare = t && url.startsWith('/api') && typeof Request !== 'undefined' && input instanceof Request ? input.clone() : input;
    if (t && url.startsWith('/api')) {
      init = init ?? {};
      init.headers = { ...(init.headers as Record<string, string> ?? {}), Authorization: `Bearer ${t}` };
    }
    //  FU-3771 - the person's own tick, taken once here; the sends below that try again carry the same mark
    if (url.startsWith('/api')) {
      const { [FROM_HEADER]: from, ...rest } = (init?.headers ?? {}) as Record<string, string>;
      const mark = takeTick(method, url, from);
      if (mark || from) init = { ...init, headers: { ...rest, ...(mark ? { [SEND_HEADER]: mark } : {}) } };
    }
    const from = pageNow();
    const res = await origFetch(input, init);
    if (res.status !== 401 || !url.startsWith('/api')) return hearing(res, url, method, from);
    const fresh = await retryToken(t, url);
    if (!fresh) {
      ended401(t, url);
      return res;
    }
    const second = await origFetch(spare, {
      ...init, headers: { ...(init?.headers as Record<string, string> ?? {}), Authorization: `Bearer ${fresh}` },
    });
    if (second.status === 401) ended401(fresh, url);
    return hearing(second, url, method, from);
  };
}

export interface WhoAmI {
  mode: 'auth-off' | 'authenticated' | 'anonymous' | 'unknown';
  username?: string; role?: string;
  basis?: string;   // W930 - why the session is not known, when it is not
  //  W2407 (P11.13) - the server named this account one of the Owner's review accounts (/me's review_account): held
  //  pages open for it (lib/navRegistry.ts holdOpens). Said only when the answer says so; nothing else of it is kept
  review?: true;
  //  G162 (FU-3475) - said only to an administrator: this account is the safeguarding lead's, or no lead is known (`said`)
  safeguarding?: { lead: boolean; said?: string };
}

/** Honest identity probe: distinguishes auth-off single-user mode from a real session.
 *  W930 - "auth off" is the server's own word (auth_enabled: false), never what a failed read is taken to mean: a
 *  refusal, an unreachable server, or an answer that names no user and does not say sign-in is off is 'unknown',
 *  with its reason. It used to be 'auth-off', so a 503 told a signed-out person the platform needs no sign-in. */
export async function whoami(): Promise<WhoAmI> {
  //  G62 (FU-2256, P2.40) - THE SESSION READ ONCE. Every reader of the session asked GET /auth/me itself, so the first
  //  screen asked it five times at once. A read still out for the token held now is shared: a reader that asks while it
  //  is out gets its answer. A read for another token (a sign-in or a renewal since, W1691/W1700) is never shared, and
  //  nothing is kept once the answer is in, so a later reader asks again.
  let held: string | null = null;
  try { held = getToken(); } catch { held = null; }
  if (_whoOut && _whoOut.token === held) return _whoOut.answer;
  const kept = _probeAnswerFor(held);
  if (kept) return kept.who;
  const seen: { ok: boolean; body: any } = { ok: false, body: null };   // G62b - for sessionBody's readers
  const answer = (async (): Promise<WhoAmI> => {
    let r: Response;
    try {
      r = await fetch('/api/v1/auth/me');
    } catch {
      return { mode: 'unknown', basis: 'the server could not be reached' };
    }
    if (r.status === 401) return { mode: 'anonymous' };
    let d: any = null;
    d = await bodyOrNull(r);              // W960 (FU-1181) - no body is said just below
    seen.ok = r.ok; seen.body = d;
    if (!r.ok) {
      return { mode: 'unknown', basis: `Failed (HTTP ${r.status}): ${bodyDetail(d, 'no reason given')}` };   // W1013 - a field check by its field
    }
    const u = d?.user ?? d;
    if (u?.username) return { mode: 'authenticated', username: u.username, role: u.role, ...(d?.review_account ? { review: true as const } : {}),
      ...(d?.safeguarding ? { safeguarding: { lead: d.safeguarding.lead === true, said: d.safeguarding.said } } : {}) };
    if (d?.auth_enabled === false) return { mode: 'auth-off' };
    return { mode: 'unknown', basis: 'the session answer named no user and did not say sign-in is off' };
  })().then(w => { _seenOf.set(w, seen); return w; });   // G80 - the body this answer was read from, for the probe
  const out = { token: held, answer, seen };
  _whoOut = out;
  try { return await answer; } finally { if (_whoOut === out) _whoOut = null; }
}

let _whoOut: { token: string | null; answer: Promise<WhoAmI>; seen: { ok: boolean; body: any } } | null = null;

/** G80 (FU-2256, P2.40) - THE BOOT PROBE'S ANSWER IS HANDED TO THE READERS THAT MOUNT AFTER IT. G62 shared a read still
 *  out and kept nothing once it was in; at 375px the probe (sendSignedOutToLogin, run at module load) was answered
 *  before the shell's identity hook mounted, so /auth/me was asked twice on the first screen. The probe's settled
 *  answer is now kept for the token it asked about, and a reader of that same token is given it, until any of these:
 *  the token changes (a sign-in, a sign-out or a renewal, here or in another tab), 'ws:identity' is dispatched,
 *  another tab changes the stored token, or PROBE_KEPT_MS pass (the first screen; after it every reader asks again,
 *  as before). Only an answer the server gave is kept ('anonymous', 'authenticated', 'auth-off'): 'unknown' (a
 *  refusal or an unreachable server) is asked again by the next reader. Only the probe's answer is kept, never any
 *  other reader's. */
export const PROBE_KEPT_MS = 15_000;
const _seenOf = new WeakMap<WhoAmI, { ok: boolean; body: any }>();
let _probeKept: { token: string | null; who: WhoAmI; seen: { ok: boolean; body: any }; at: number } | null = null;
let _probeListening = false;

function _probeAnswerFor(held: string | null): { who: WhoAmI; seen: { ok: boolean; body: any } } | null {
  const k = _probeKept;
  if (!k) return null;
  if (k.token !== held || Date.now() - k.at > PROBE_KEPT_MS) { _probeKept = null; return null; }
  return k;
}

/** Forget the probe's kept answer (a change of who is signed in does this itself). */
export function forgetProbeAnswer(): void { _probeKept = null; }

function _keepProbeAnswer(token: string | null, who: WhoAmI, seen: { ok: boolean; body: any }): void {
  if (who.mode === 'unknown') return;
  _probeKept = { token, who, seen, at: Date.now() };
  if (!_probeListening && typeof window !== 'undefined') {
    _probeListening = true;
    window.addEventListener('ws:identity', forgetProbeAnswer);
    window.addEventListener('storage', forgetProbeAnswer);
  }
}

/** G62b (FU-2256, P2.40) - THE SESSION ANSWER'S BODY, FROM WHOAMI'S ONE READ. The child-mode gate and the review band
 *  read /auth/me's review_account, which whoami does not keep; each asked GET /auth/me itself, two reads beside
 *  whoami's. They now read it here: the read still out for the token held now is shared (whoami's own), or one is
 *  asked through whoami. The body when the server answered 2xx with a JSON object; null otherwise (a 401, a refusal,
 *  an unreachable server or an answer that is not JSON), as each reader's own `r.ok ? r.json() : null` had it.
 *  Nothing is kept once the answer is in. */
export async function sessionBody(): Promise<any> {
  let held: string | null = null;
  try { held = getToken(); } catch { held = null; }
  const kept = _probeAnswerFor(held);
  if (kept) return kept.seen.ok ? kept.seen.body : null;
  const shared = _whoOut && _whoOut.token === held ? _whoOut : null;
  const asked = shared ? shared.answer : whoami();
  const mine = shared ?? _whoOut;           // whoami() sets its read before its first wait
  await asked;
  return mine && mine.seen.ok ? mine.seen.body : null;
}

/** W1233 - the boot probe: a signed-out visitor is sent to the sign-in page before the shell's reads fail one by
 *  one. Only 'anonymous' (the server answered 401) redirects, and never from /login itself: 'auth-off' needs no
 *  sign-in, and 'unknown' (a refusal or an unreachable server) is not known to be signed out, so the page stays and
 *  says why. A token still held is one the server no longer takes, so it is cleared.
 *  W1253 - whoami's own call is renewed like any other, so 'anonymous' here is a session the refresh could not renew,
 *  or none: when one was held, the sign-in page says it ended. The page the visitor asked for goes with them as
 *  ?next=, now that the sign-in page reads it (goToSignIn). */
export async function sendSignedOutToLogin(): Promise<void> {
  //  W1691 - the sign-in the probe asks about; with no browser storage there is none, and nothing to send anywhere
  let asked: string | null;
  try { asked = getToken(); } catch { return; }
  const who = await whoami();
  //  G80 (FU-2256) - the answer is kept for the readers that mount after it, for the token it was asked about only
  const seen = _seenOf.get(who);
  if (seen && getToken() === asked) _keepProbeAnswer(asked, who, seen);
  //  W1691 - asked again once the answer is in. A sign-in made while the probe was out (in another tab, which shares
  //  this storage) is not the session the answer was about: it was cleared, and the page sent to sign in. Now it is
  //  left as it is, and the page stays. With nobody signed in now the answer holds for now as well, so the page goes to
  //  sign in as before.
  //  W1700 - and so is a renewal made while it was out. 'anonymous' was the server's answer for the token the probe
  //  asked about; a token held now that is any other, though it is the same person's (another tab renewed the sign-in:
  //  the probe's call is sent again with it when it is the newer, lib/auth.ts's retryToken), is not what the server
  //  refused. Taken for the same sign-in, it was cleared, which signed the person out of every tab of the browser, and
  //  the page was sent to sign in. The probe acts on 'anonymous' only for the token it asked about, or for none.
  const now = getToken();
  if (now && now !== asked) return;
  if (who.mode === 'anonymous') goToSignIn(!!(getToken() || getRefreshToken()));
}
