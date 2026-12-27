// W1750 (FU-2031, FU-2030) - a page left open while another tab of this browser signs in as someone else acts for nobody
// and shows nothing of the last person's: every act is refused in the browser, before the network, and the routed page
// is replaced by one notice with a reload button; a renewal of the same account by another tab changes nothing.
//
// installAuth() is driven fresh in each case (as lib/session.othertab.test.ts drives it), with axios's network and the
// browser's fetch stood in for by functions that record every call; "another tab" writes this browser's shared storage
// and the 'storage' events a browser fires in the other tabs are fired here. The tokens are made up in the shape the
// server issues (a header, the claims, a signature): the claims name a made-up account by a made-up uid and carry the
// time it runs out (exp). Nothing here reaches a network.
import axios, { type AxiosAdapter, type AxiosResponse } from 'axios';
import { render, screen, waitFor, act } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import captured from '../components/organism/AgentHubPanel.fixture.json';

//  W3315 (AP-16, merged round G31) - the panel reads its feed through lib/agui.ts's aguiFeed (fetch, not EventSource).
//  This test drives the panel, not the reader (lib/agui.pages.test.tsx drives the panel through the real reader), so
//  the feed is the stand-in below: aguiFeed opens the test's EventSource stand-in and hands on what it is told.
vi.mock('./agui', async orig => ({
  ...(await orig<typeof import('./agui')>()),
  aguiFeed: (url: string, onFrame: (f: unknown) => void, onOpen: () => void, onError: (e: string) => void) => {
    const S = (globalThis as unknown as { EventSource: new (u: string) => Record<string, unknown> }).EventSource;
    const s = new S(url);
    s.onopen = onOpen;
    s.onerror = () => onError('the stand-in feed failed');
    s.onmessage = (e: { data: string }) => onFrame(JSON.parse(e.data));
    return s;
  },
}));

const ISSUED = 1800000000.25;
const tokenFor = (uid: string, sub: string, issuedAt: number) => {
  const claims = btoa(JSON.stringify({ sub, uid, type: 'access', role: 'user', gen: 0, chain: `w1750-made-up-chain-${sub}`,
                                       exp: issuedAt + 3600 }))
    .replace(/=+$/, '').replace(/\+/g, '-').replace(/\//g, '_');
  return `w1750-made-up-head.${claims}.w1750-made-up-signature`;
};
const A = tokenFor('w1750-made-up-uid-a', 'w1750-made-up-a', ISSUED);
const A_RENEWED = tokenFor('w1750-made-up-uid-a', 'w1750-made-up-a', ISSUED + 600);
const B = tokenFor('w1750-made-up-uid-b', 'w1750-made-up-b', ISSUED + 600);
const ACT = '/api/v1/vsb/w1750-made-up-entity/ship';
const READ = '/api/v1/dashboard/summary';

type Call = { url: string; method: string; auth: string | null };

function anotherTab(key: string | null, value: string | null) {
  const oldValue = key ? localStorage.getItem(key) : null;
  if (key === null) localStorage.clear();
  else if (value === null) localStorage.removeItem(key);
  else localStorage.setItem(key, value);
  window.dispatchEvent(new StorageEvent('storage', { key, oldValue, newValue: value, storageArea: localStorage }));
}

function network() {
  const calls: Call[] = [];
  vi.stubGlobal('fetch', vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = typeof input === 'string' ? input : input instanceof URL ? input.href : input.url;
    const auth = (init?.headers as Record<string, string> | undefined)?.Authorization ?? null;
    calls.push({ url, method: (init?.method ?? 'GET').toUpperCase(), auth });
    return new Response(JSON.stringify({ sent: url }), { status: 200, headers: { 'Content-Type': 'application/json' } });
  }));
  const adapter: AxiosAdapter = async config => {
    calls.push({ url: String(config.url), method: String(config.method).toUpperCase(),
                 auth: (config.headers?.Authorization as string | undefined) ?? null });
    return { data: { sent: config.url }, status: 200, statusText: '', headers: {}, config } as AxiosResponse;
  };
  return { calls, adapter };
}

let restore: (() => void) | null = null;
async function boot(token: string | null, adapter: AxiosAdapter) {
  vi.resetModules();
  const auth = await import('./auth');
  const api = await import('./api');
  const page = await import('./pageSignIn');
  const ax = (await import('axios')).default;
  ax.interceptors.request.clear();
  ax.interceptors.response.clear();
  const was = ax.defaults.adapter;
  ax.defaults.adapter = adapter;
  restore = () => { ax.defaults.adapter = was; };
  if (token) localStorage.setItem('workstation_token', token);
  auth.installAuth();
  return { auth, api, page, ax };
}

afterEach(() => {
  if (restore) restore();
  restore = null;
  vi.unstubAllGlobals();
  localStorage.clear();
});

describe('a page left open across another tab\'s sign-in (W1750)', () => {
  it('W1750 L1 another tab signs in as someone else: axios POST, fetch PUT and apiJson DELETE are refused, none sent', async () => {
    const net = network();
    const { api, page, ax } = await boot(A, net.adapter);
    const heard: string[] = [];
    window.addEventListener(page.PAGE_SIGN_IN_CHANGED_EVENT, () => heard.push('changed'));
    anotherTab('workstation_token', B);
    expect(page.pageSignInChanged()).toBe(true);
    let axErr: any = null;
    try { await ax.post(ACT, { w1750: 'made up' }); } catch (e) { axErr = e; }
    expect(axErr?.response?.status).toBe(409);
    expect(axErr?.response?.data?.detail).toBe(page.PAGE_SIGN_IN_CHANGED_ACT);
    expect(api.errorMessage(axErr)).toContain(page.PAGE_SIGN_IN_CHANGED_ACT);
    const put = await window.fetch(ACT, { method: 'PUT', body: '{}' });
    expect(put.status).toBe(409);
    expect((await put.json()).detail).toBe(page.PAGE_SIGN_IN_CHANGED_ACT);
    let delErr: any = null;
    try { await api.apiJson(ACT, { method: 'DELETE' }); } catch (e) { delErr = e; }
    expect(delErr).not.toBeNull();
    expect(api.errorMessage(delErr)).toContain(page.PAGE_SIGN_IN_CHANGED_ACT);
    expect(net.calls).toEqual([]);
    anotherTab('workstation_token', A);                  // and back again: still changed until the page is reloaded
    expect(page.pageSignInChanged()).toBe(true);
    expect(heard).toEqual(['changed']);
  });

  it('W1750 L1b (review 2) before the storage event arrives: the next act is refused all the same, none sent', async () => {
    const net = network();
    const { page, ax } = await boot(A, net.adapter);
    const heard: string[] = [];
    window.addEventListener(page.PAGE_SIGN_IN_CHANGED_EVENT, () => heard.push('changed'));
    localStorage.setItem('workstation_token', A_RENEWED);  // another tab renewed the same sign-in: no event yet
    await ax.post(ACT, {});
    expect(net.calls.map(c => [c.method, c.auth])).toEqual([['POST', `Bearer ${A_RENEWED}`]]);
    expect(page.pageSignInChanged()).toBe(false);
    localStorage.setItem('workstation_token', B);           // another tab signed in as someone else: no event yet
    let axErr: any = null;
    try { await ax.post(ACT, { w1750: 'made up' }); } catch (e) { axErr = e; }
    expect(axErr?.response?.status).toBe(409);
    const sent = await window.fetch(ACT, { method: 'POST', body: '{}' });
    expect(sent.status).toBe(409);
    expect(page.pageSignInChanged()).toBe(true);
    expect(heard).toEqual(['changed']);
    expect(net.calls.length).toBe(1);
  });

  it('W1750 L2 another tab renews the same account\'s sign-in: the next POST is sent, with the renewed token', async () => {
    const net = network();
    const { page, ax } = await boot(A, net.adapter);
    anotherTab('workstation_token', A_RENEWED);
    expect(page.pageSignInChanged()).toBe(false);
    await ax.post(ACT, {});
    await window.fetch(ACT, { method: 'POST', body: '{}' });
    expect(net.calls.map(c => [c.method, c.auth])).toEqual([['POST', `Bearer ${A_RENEWED}`], ['POST', `Bearer ${A_RENEWED}`]]);
  });

  it('W1750 L3 another tab signs out, or clears the whole store: the next POST is refused', async () => {
    for (const how of ['signs out', 'clears the store'] as const) {
      const net = network();
      const { page, ax } = await boot(A, net.adapter);
      if (how === 'signs out') anotherTab('workstation_token', null);
      else anotherTab(null, null);
      expect(page.pageSignInChanged()).toBe(true);
      const r = await window.fetch(ACT, { method: 'POST', body: '{}' });
      expect(r.status).toBe(409);
      await expect(ax.post(ACT, {})).rejects.toMatchObject({ response: { status: 409 } });
      expect(net.calls).toEqual([]);
      localStorage.clear();
      vi.unstubAllGlobals();
    }
  });

  it('W1750 L4 a sign-in made in this tab is not a change: the next POST is sent', async () => {
    const net = network();
    const { auth, page } = await boot(A, net.adapter);
    auth.setToken(B);                                   // this tab's own sign-in: 'ws:identity', and no storage event here
    anotherTab('workstation_token', B);                 // ...which the other tabs hear; this one acts for B now
    expect(page.pageSignInChanged()).toBe(false);
    const r = await window.fetch(ACT, { method: 'POST', body: '{}' });
    expect(r.status).toBe(200);
    expect(net.calls.map(c => [c.method, c.auth])).toEqual([['POST', `Bearer ${B}`]]);
  });

  it('W1750 L5 a read is let through, and so is the sign-in page\'s own call', async () => {
    const net = network();
    const { ax } = await boot(A, net.adapter);
    anotherTab('workstation_token', B);
    expect((await window.fetch(READ)).status).toBe(200);
    expect((await ax.get(READ)).status).toBe(200);
    expect((await window.fetch('/api/v1/auth/token', { method: 'POST', body: 'username=x' })).status).toBe(200);
    expect(net.calls.map(c => [c.method, c.url])).toEqual([['GET', READ], ['GET', READ], ['POST', '/api/v1/auth/token']]);
  });

  it('W1750 L5b (review 1) an act under /api/v1/auth/ that is not a sign-in is refused too: none sent', async () => {
    const net = network();
    const { ax } = await boot(A, net.adapter);
    anotherTab('workstation_token', B);
    for (const url of ['/api/v1/auth/invite', '/api/v1/auth/register', '/api/v1/auth/api-key',
                       '/api/v1/auth/sign-out-everywhere', '/api/v1/auth/users/w1750-made-up-a/revoke']) {
      expect((await window.fetch(url, { method: 'POST', body: '{}' })).status).toBe(409);
      await expect(ax.post(url, {})).rejects.toMatchObject({ response: { status: 409 } });
    }
    expect(net.calls).toEqual([]);
  });

  it('G185 a sign-out made in this tab is never taken for another tab\'s, though a panel reads at once when told', async () => {
    const net = network();
    await boot(A, net.adapter);
    const auth = await import('./auth');
    const page = await import('./pageSignIn');
    const reads = () => { void window.fetch('/api/v1/appearance/hold').catch(() => undefined); };
    window.addEventListener('ws:user-prefs', reads);          // told before 'ws:identity'
    try {
      auth.clearToken();
      expect(page.pageSignInChanged()).toBe(false);
      auth.setToken(B);
      auth.setToken(A);                                       // signing in over another sign-in, in this tab
      expect(page.pageSignInChanged()).toBe(false);
    } finally { window.removeEventListener('ws:user-prefs', reads); }
    anotherTab('workstation_token', B);
    expect(page.pageSignInChanged()).toBe(true);              // another tab's still is
  });

  it('W1750 L6 the shell: after another tab\'s sign-in the page\'s text is gone and the notice with its reload button is shown', async () => {
    const net = network();
    await boot(A, net.adapter);
    const { PageSignInShell, PAGE_SIGNED_IN_ELSEWHERE } = await import('../components/PageSignInShell');
    render(<PageSignInShell><p>W1750 the first person's made-up record</p></PageSignInShell>);
    expect(screen.getByText("W1750 the first person's made-up record")).toBeTruthy();
    act(() => { anotherTab('workstation_token', B); });
    await waitFor(() => expect(screen.getByTestId('page-signin-changed').textContent).toContain(PAGE_SIGNED_IN_ELSEWHERE));
    expect(screen.queryByText("W1750 the first person's made-up record")).toBeNull();
    const reload = vi.fn();
    vi.stubGlobal('location', { ...window.location, reload });
    await waitFor(() => expect(screen.getByTestId('page-signin-reload').textContent).toBe('Reload this page'));
    screen.getByTestId('page-signin-reload').click();
    expect(reload).toHaveBeenCalledTimes(1);
  });

  it('W1750 L7 the workspace push sends nothing, and the hub\'s stream is closed, once the page\'s sign-in changed', async () => {
    vi.useFakeTimers();
    try {
      const net = network();
      await boot(A, net.adapter);
      const history = await import('./outputHistory');
      anotherTab('workstation_token', B);
      //  the push is not even handed to the token layer (which would refuse it too)
      const wrapped = window.fetch;
      let handed = 0;
      window.fetch = ((...a: Parameters<typeof fetch>) => { handed += 1; return wrapped(...a); }) as typeof fetch;
      try {
        history.scheduleWorkspacePush();
        await vi.advanceTimersByTimeAsync(2000);
      } finally { window.fetch = wrapped; }
      expect(handed).toBe(0);
      expect(net.calls).toEqual([]);
    } finally { vi.useRealTimers(); }
    //  the hub's EventSource, a stand-in
    class Stream {
      static last: Stream | null = null;
      onopen: (() => void) | null = null; onerror: (() => void) | null = null;
      onmessage: ((e: { data: string }) => void) | null = null;
      closed = false;
      constructor(public url: string) { Stream.last = this; }
      close() { this.closed = true; }
    }
    vi.stubGlobal('EventSource', Stream);
    const served: Record<string, unknown> = { '/api/v1/hub/agents': captured.agents.body,
      '/api/v1/hub/messages?limit=30': captured.messages.body, '/api/v1/hub/handoffs?limit=20': captured.handoffs_after.body };
    vi.stubGlobal('fetch', vi.fn(async (url: string) => new Response(JSON.stringify(served[url] ?? {}), { status: 200 })));
    localStorage.setItem('workstation_token', A);
    vi.resetModules();
    const page = await import('./pageSignIn');
    page.installPageSignIn();
    const Hub = (await import('../components/organism/AgentHubPanel')).default;
    render(<Hub />);
    await waitFor(() => expect(Stream.last).not.toBeNull());
    expect(Stream.last!.closed).toBe(false);
    act(() => { anotherTab('workstation_token', B); });
    await waitFor(() => expect(Stream.last!.closed).toBe(true));
  });
});
