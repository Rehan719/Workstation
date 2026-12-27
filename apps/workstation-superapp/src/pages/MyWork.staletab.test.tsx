// W1700 - My Work's "Clear all", and a record's Remove, in a page left open while another tab of this browser signs in
// as someone else, clear nothing of the next person's: the page says why, with a link that reloads it.
//
// The row W1688's review 1 registered ("A page left open while another tab of the browser signs in as someone else
// still shows the last person's work and saves its forms for the next", found by its title). The tabs of one browser
// share its storage, and a sign-in made in one tab tells the others nothing they act by. My Work opened for A; another
// tab signs A out and B in, and reads B's own workspace into this browser's store: this page, told nothing, still lists
// A's record, and "Clear all" cleared whoever was signed in when it was clicked: this browser's copy of B's work and, by
// its DELETE under B's token, B's server workspace. Opened signed out, it cleared B's copy and pushed the emptied store
// over B's server workspace. Now each act of the page asks first whether the person signed in now is the person the page
// was loaded for (lib/outputHistory.ts's stillSignedIn: the same token, or one issued to the same account, read through
// lib/sameSignIn.ts), and when not it does nothing and says so, with a link that reloads the page.
//
// Mounted: the real My Work page, against the routes' own answers (StaleTab.fixture.json, captured by w1700_capture.py on
// a fresh store with sign-in on: two made-up accounts, each with one made-up record in its server workspace). The tokens
// are made up in the shape the server issues, each naming its made-up account by the uid the session route answered for
// it. Each route answers by the token stored when it is asked, as the server answers by the token a request carries
// (lib/auth.ts puts the token held on each call as it is sent), each answer in a later task; every call to the workspace
// route is recorded with that token. "Another tab" writes this browser's shared storage as lib/auth.ts's setToken and the
// workspace read write it there, and fires the 'storage' events a browser fires in the other tabs; this page is told
// nothing else. Each case waits SETTLE_MS, past the push's own wait, before it reads the calls, so a push due is counted.
// Past CAP calls the route stops answering, so a page that called without end would end its case red.
// Capture (W1769; G150): StaleTab.fixture.json - captured again by g150_signin_capture.py; how it was first captured: Capture
// StaleTab.fixture.json from the app's own routes, on a fresh isolated store with sign-in ON and self-serve signup
// on, in this process only (usage: w1700_capture.py TREE OUT). Nothing is written into the tree but OUT. Its script
// (w1700_capture.py) is not kept in the tree: it gives a switch a value in its own process (sign-in or sign-up turned
// on or off), which no tracked file may do; the tree's tests set one only through monkeypatch.
import { act, fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from './StaleTab.fixture.json';
import { MyWork } from './MyWork';

type Answer = { status: number; body: unknown };
type Who = 'a' | 'b';
type Call = { method: string; token: string | null; body?: { history?: unknown } };
const WORKSPACE = '/api/v1/user/workspace';
const HISTORY = 'ws_output_history_v1';
const PREFS = 'ws_user_prefs_v1';
const NAME_A = captured.me_a.body.username;
const NAME_B = captured.me_b.body.username;
const RECORD_A = captured.workspace_a.body.history[0];
const RECORD_B = captured.workspace_b.body.history[0];
//  the sentence the page says (components/SignInChanged.tsx), read here as the person reads it
const REFUSED = 'Nothing was done: who is signed in has changed since this page was opened, in another tab of this browser';
const ISSUED = 1800000000.25;   // a made-up time, in seconds, A's sign-in was issued at
const CAP = 20;
const SETTLE_MS = 1600;         // past the push's own wait (1.2 s, lib/outputHistory.ts)

//  a token in the shape the server issues, to one made-up account, at a made-up time; nothing here checks a signature
const tokenFor = (uid: string, sub: string, issuedAt: number) => {
  const claims = btoa(JSON.stringify({ sub, uid, type: 'access', role: 'user', gen: 0, chain: `w1700-made-up-chain-${sub}`,
                                       exp: issuedAt + 3600 }))
    .replace(/=+$/, '').replace(/\+/g, '-').replace(/\//g, '_');
  return `w1700-made-up-head.${claims}.w1700-made-up-signature`;
};
const TOKEN_A = tokenFor(captured.me_a.body.user_id, NAME_A, ISSUED);
const TOKEN_A_RENEWED = tokenFor(captured.me_a.body.user_id, NAME_A, ISSUED + 3000);
const TOKEN_B = tokenFor(captured.me_b.body.user_id, NAME_B, ISSUED + 3000);
const ACCOUNT: Record<string, Who> = { [TOKEN_A]: 'a', [TOKEN_A_RENEWED]: 'a', [TOKEN_B]: 'b' };

//  the workspace route answers by the token stored when it is asked; every call to it is recorded with that token
function serve() {
  const calls: Call[] = [];
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
    const method = (init?.method ?? 'GET').toUpperCase();
    const token = localStorage.getItem('workstation_token');
    const who: Who | null = token === null ? null : ACCOUNT[token] ?? null;
    let a: Answer;
    //  CHANGED ON PURPOSE (W1797, merged round G14): the clear's DELETE carries the words typed back ('clear all'); a
    //  DELETE without them is not served here, so a clear that sent none would read as not cleared
    if (url.split('?')[0] !== WORKSPACE || (method === 'DELETE' && url !== `${WORKSPACE}?confirm=clear%20all`)) {
      a = { status: 404, body: { detail: `not served in this test: ${method} ${url}` } };
    } else if (calls.push({ method, token, ...(init?.body ? { body: JSON.parse(String(init.body)) } : {}) }) > CAP) {
      a = { status: 503, body: { detail: 'W1700 stand-in: the workspace was called again and again' } };
    } else if (!who) {
      a = { status: 401, body: { detail: 'Not authenticated' } };
    } else if (method === 'GET') {
      a = who === 'a' ? captured.workspace_a : captured.workspace_b;
    } else if (method === 'DELETE') {
      a = { status: 200, body: { ...captured.workspace_cleared.body, owner_id: who === 'a' ? NAME_A : NAME_B } };
    } else {
      a = who === 'a' ? captured.put_a : captured.put_b;
    }
    await new Promise(r => setTimeout(r, 0));
    return { ok: a.status < 400, status: a.status, statusText: '', json: async () => a.body };
  }));
  return calls;
}

//  another tab of this browser writes the storage this one shares, and the browser fires 'storage' here for each write
function anotherTab(writes: [string, string | null][]) {
  act(() => {
    for (const [key, value] of writes) {
      const oldValue = localStorage.getItem(key);
      if (value === null) localStorage.removeItem(key); else localStorage.setItem(key, value);
      window.dispatchEvent(new StorageEvent('storage', { key, oldValue, newValue: value, storageArea: localStorage }));
    }
  });
}
//  ...as its sign-in page signs B in there (setToken: the last person's data cleared, then B's token stored; then B's
//  refresh token), and its workspace read adopts B's own workspace into this browser's store
const bSignsInElsewhere = (): [string, string | null][] => [
  ['workstation_refresh', null], [HISTORY, null], [PREFS, null], ['workstation_token', TOKEN_B],
  ['workstation_refresh', 'w1700-made-up-refresh-b'],
  [HISTORY, JSON.stringify(captured.workspace_b.body.history)], [PREFS, JSON.stringify(captured.workspace_b.body.prefs)],
];

const stored = (key: string): unknown => {
  const raw = localStorage.getItem(key);
  return raw === null ? null : JSON.parse(raw);
};
const settle = () => act(async () => { await new Promise(r => setTimeout(r, SETTLE_MS)); });
const refusal = () => screen.queryAllByRole('alert').filter(e => (e.textContent ?? '').includes(REFUSED));
const page = () => render(<MemoryRouter><MyWork /></MemoryRouter>);

//  "Clear all", answered as the person answers it: the question, "clear all" typed back, and the choice
async function clearAll() {
  fireEvent.click(await screen.findByRole('button', { name: /Clear all/ }));
  fireEvent.change(screen.getByLabelText('Type "clear all" to clear them'), { target: { value: 'clear all' } });
  fireEvent.click(screen.getByRole('button', { name: 'Clear them all' }));
}

describe('My Work left open while another tab signs in as someone else (W1700)', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    vi.restoreAllMocks();
    localStorage.clear();
  });

  it('Clear all after another tab signed A out and B in clears nothing of B\'s, and says why, with a link to reload', async () => {
    localStorage.setItem('workstation_token', TOKEN_A);
    const calls = serve();
    page();
    await waitFor(() => expect(screen.getByText(RECORD_A.title)).toBeInTheDocument());   // A's own workspace, read
    const before = calls.length;
    anotherTab(bSignsInElsewhere());
    await clearAll();
    await settle();
    expect(calls.slice(before)).toEqual([]);
    expect(stored(HISTORY)).toEqual([RECORD_B]);
    expect(stored(PREFS)).toEqual(captured.workspace_b.body.prefs);
    expect(refusal()).toHaveLength(1);
    expect(screen.getByRole('link', { name: 'Reload this page' }).getAttribute('href')).toBe(window.location.href.split('#')[0]);
  }, 20000);

  it('a record\'s Remove after another tab signed A out and B in removes nothing and writes nothing for B', async () => {
    localStorage.setItem('workstation_token', TOKEN_A);
    const calls = serve();
    page();
    await waitFor(() => expect(screen.getByText(RECORD_A.title)).toBeInTheDocument());
    const before = calls.length;
    anotherTab(bSignsInElsewhere());
    fireEvent.click(screen.getByRole('button', { name: 'Remove' }));
    await settle();
    expect(calls.slice(before)).toEqual([]);
    expect(stored(HISTORY)).toEqual([RECORD_B]);
    expect(refusal()).toHaveLength(1);
  }, 20000);

  it('Clear all in a page opened signed out, after another tab signed B in, clears nothing of B\'s and pushes nothing over B\'s workspace', async () => {
    localStorage.setItem(HISTORY, JSON.stringify([RECORD_A]));   // a record kept in this browser while signed out
    const calls = serve();
    page();
    await waitFor(() => expect(screen.getByText(RECORD_A.title)).toBeInTheDocument());
    expect(calls).toEqual([]);   // signed out, the page reads no workspace
    anotherTab(bSignsInElsewhere());
    await clearAll();
    await settle();
    //  the page reads B's workspace when it is next drawn signed in (its own sync, as before); what it acts on is not B's
    expect(calls.filter(c => c.method === 'DELETE')).toEqual([]);
    expect(calls.filter(c => c.method === 'PUT').map(c => c.body?.history)).toEqual(
      calls.filter(c => c.method === 'PUT').map(() => [RECORD_B]));
    expect(calls.every(c => c.token === TOKEN_B)).toBe(true);
    expect(stored(HISTORY)).toEqual([RECORD_B]);
    expect(refusal()).toHaveLength(1);
  }, 20000);

  it('Clear all for the person the page was loaded for clears this browser\'s copy and the server workspace, as before', async () => {
    localStorage.setItem('workstation_token', TOKEN_A);
    const calls = serve();
    page();
    await waitFor(() => expect(screen.getByText(RECORD_A.title)).toBeInTheDocument());
    const before = calls.length;
    await clearAll();
    await waitFor(() => expect(calls.slice(before).filter(c => c.method === 'DELETE')).toEqual([{ method: 'DELETE', token: TOKEN_A }]));
    await settle();
    expect(stored(HISTORY)).toEqual([]);
    expect(calls.slice(before).every(c => c.token === TOKEN_A)).toBe(true);
    expect(screen.queryByText(RECORD_A.title)).toBeNull();
    expect(refusal()).toHaveLength(0);
  }, 20000);

  it('Clear all after another tab renewed A\'s sign-in is the same person\'s, and clears', async () => {
    localStorage.setItem('workstation_token', TOKEN_A);
    localStorage.setItem('workstation_refresh', 'w1700-made-up-refresh-a-1');
    const calls = serve();
    page();
    await waitFor(() => expect(screen.getByText(RECORD_A.title)).toBeInTheDocument());
    const before = calls.length;
    //  as lib/auth.ts's exchange stores a renewal there: the renewed token, then the renewed refresh token, nothing told
    anotherTab([['workstation_token', TOKEN_A_RENEWED], ['workstation_refresh', 'w1700-made-up-refresh-a-2']]);
    await clearAll();
    await waitFor(() => expect(calls.slice(before).filter(c => c.method === 'DELETE')).toEqual([{ method: 'DELETE', token: TOKEN_A_RENEWED }]));
    await settle();
    expect(stored(HISTORY)).toEqual([]);
    expect(refusal()).toHaveLength(0);
  }, 20000);
});
