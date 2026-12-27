// W1700 - Settings left open while another tab of this browser signs in as someone else saves nothing and clears
// nothing for the next person: each of its acts says why it did nothing, beside its button, with a link that reloads.
//
// The row W1688's review 1 registered ("A page left open while another tab of the browser signs in as someone else
// still shows the last person's work and saves its forms for the next", found by its title). The tabs of one browser
// share its storage, and a sign-in made in one tab tells the others nothing they act by. Settings opened for A reads
// A's preferences from this browser and A's profile from the server; another tab signs A out and B in (and adopts B's
// own preferences into this browser's store). This page, told nothing, still holds A's forms, and each act did what it
// does for whoever was signed in when it was clicked: Save profile sent A's profile into B's account under B's token,
// Save preferences wrote A's preferences over B's in this browser's store (which the next push sends to B's workspace),
// Delete profile deleted B's, and Clear preferences & history cleared B's copy and B's server workspace. Now each asks
// first whether the person signed in now is the person the page was loaded for (lib/outputHistory.ts's stillSignedIn:
// the same token, or one issued to the same account, read through lib/sameSignIn.ts), and when not it does nothing and
// says so. Review 1: and so do the acts of the three panels the page draws (each keeps the sign-in it was loaded for
// itself): Record approval recorded a standing approval in B's account under B's token, with what was typed on A's
// page; Withdraw, Name these as protected and Create the invitation were sent under B's token.
//
// Mounted: the real Settings page, against the routes' own answers: the profile, the session and the workspace from
// StaleTab.fixture.json (captured by w1700_capture.py on a fresh store with sign-in on: two made-up accounts, each with a
// made-up profile and one made-up record), and the panels' own reads and the approval's answer from Settings.fixture.json
// (W980's capture); A's session is an administrator's where a case says so (the invite panel is shown to no one else). The tokens are made up in the shape the server issues, each naming its made-up account by the
// uid the session route answered for it. Each route answers by the token stored when it is asked, as the server answers
// by the token a request carries; every call is recorded with that token. "Another tab" writes this browser's shared
// storage as lib/auth.ts's setToken and the workspace read write it there, and fires the 'storage' events a browser
// fires in the other tabs. A case that clears waits SETTLE_MS, past the push's own wait, before it reads the calls.
// Past CAP calls the routes stop answering.
// Capture (W1769; G150): StaleTab.fixture.json - captured again by g150_signin_capture.py; how it was first captured: Capture
// StaleTab.fixture.json from the app's own routes, on a fresh isolated store with sign-in ON and self-serve signup
// on, in this process only (usage: w1700_capture.py TREE OUT). Nothing is written into the tree but OUT. Its script
// (w1700_capture.py) is not kept in the tree: it gives a switch a value in its own process (sign-in or sign-up turned
// on or off), which no tracked file may do; the tree's tests set one only through monkeypatch.
import { act, fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from './StaleTab.fixture.json';
import panels from './Settings.fixture.json';
import { Settings } from './Settings';

type Answer = { status: number; body: unknown };
type Who = 'a' | 'b';
type Call = { method: string; url: string; token: string | null; body?: unknown };
const PROFILE = '/api/v1/user/profile';
const WORKSPACE = '/api/v1/user/workspace';
const HISTORY = 'ws_output_history_v1';
const PREFS = 'ws_user_prefs_v1';
const NAME_A = captured.me_a.body.username;
const NAME_B = captured.me_b.body.username;
const PROFILE_A = captured.profile_a.body.profile;
//  the sentence the page says (components/SignInChanged.tsx), read here as the person reads it
const REFUSED = 'Nothing was done: who is signed in has changed since this page was opened, in another tab of this browser';
const TYPED = 'w1700 made up: typed at this tab after the other tab signed in';
const RATIFY = '/api/v1/avatar/ratifications';
const PURPOSE = 'w1700 made up: help me revise, typed at this tab';
const INVITEE = 'A Made-up Invitee of W1700';
const ISSUED = 1800000000.25;
const CAP = 30;
const SETTLE_MS = 1600;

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

//  each route answers by the token stored when it is asked; every call is recorded with that token
function serve(opts: { admin?: boolean } = {}) {
  const calls: Call[] = [];
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
    const method = (init?.method ?? 'GET').toUpperCase();
    const token = localStorage.getItem('workstation_token');
    const who: Who | null = token === null ? null : ACCOUNT[token] ?? null;
    const of = <T,>(a: T, b: T) => (who === 'a' ? a : b);
    let a: Answer;
    if (calls.push({ method, url, token, body: init?.body ? JSON.parse(String(init.body)) : undefined }) > CAP) {
      a = { status: 503, body: { detail: 'W1700 stand-in: called again and again' } };
    } else if (url === RATIFY && method === 'GET') {
      a = { status: 200, body: who === 'a' ? panels.ratifications : panels.ratifications_empty };
    } else if (url === '/api/v1/avatar/balance-objectives') {
      a = { status: 200, body: panels.goals };
    } else if (url === '/api/v1/economy/protected-entities' && method === 'GET') {
      a = { status: 200, body: panels.protected_unnamed };
    } else if (!who) {
      a = { status: 401, body: { detail: 'Not authenticated' } };
    } else if (url === '/api/v1/auth/me') {
      a = of(opts.admin ? { status: 200, body: { ...captured.me_a.body, role: 'admin' } } : captured.me_a, captured.me_b);
    } else if (url === RATIFY && method === 'POST') {
      a = { status: 200, body: panels.ratification_recorded };
    } else if (url === PROFILE && method === 'GET') {
      a = of(captured.profile_a, captured.profile_b);
    } else if (url === PROFILE && method === 'PUT') {
      a = of(captured.profile_put_a, captured.profile_put_b);
    } else if (url === PROFILE && method === 'DELETE') {
      a = { status: 200, body: { ...captured.profile_deleted.body, owner_id: of(NAME_A, NAME_B) } };
    } else if (url === WORKSPACE && method === 'DELETE') {
      a = { status: 200, body: { ...captured.workspace_cleared.body, owner_id: of(NAME_A, NAME_B) } };
    } else if (url === WORKSPACE && method === 'PUT') {
      a = of(captured.put_a, captured.put_b);
    } else {
      a = { status: 404, body: { detail: `not served in this test: ${method} ${url}` } };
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
//  refresh token), and its workspace read adopts B's own records and preferences into this browser's store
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
const refusals = () => screen.queryAllByRole('alert').filter(e => (e.textContent ?? '').includes(REFUSED));
const acts = (calls: Call[], from: number) => calls.slice(from).filter(c => c.method !== 'GET');

//  Settings opened for A: A's preferences in this browser (as A's workspace read adopted them), A's profile read
async function openedForA(token = TOKEN_A, opts: { admin?: boolean } = {}) {
  localStorage.setItem('workstation_token', token);
  localStorage.setItem(HISTORY, JSON.stringify(captured.workspace_a.body.history));
  localStorage.setItem(PREFS, JSON.stringify(captured.workspace_a.body.prefs));
  const calls = serve(opts);
  render(<Settings />);
  await waitFor(() => expect((screen.getByLabelText('About you') as HTMLTextAreaElement).value).toBe(PROFILE_A.about_you));
  return calls;
}

describe('Settings left open while another tab signs in as someone else (W1700)', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    vi.restoreAllMocks();
    localStorage.clear();
  });

  it('Save profile after another tab signed A out and B in sends nothing, and says why beside it, with a link to reload', async () => {
    const calls = await openedForA();
    const before = calls.length;
    anotherTab(bSignsInElsewhere());
    fireEvent.change(screen.getByLabelText('About you'), { target: { value: TYPED } });
    fireEvent.click(screen.getByRole('button', { name: 'Save profile' }));
    await waitFor(() => expect(refusals()).toHaveLength(1));
    expect(acts(calls, before)).toEqual([]);
    expect(refusals()[0].previousElementSibling?.textContent).toContain('Save profile');
    expect(screen.getByRole('link', { name: 'Reload this page' }).getAttribute('href')).toBe(window.location.href.split('#')[0]);
  }, 20000);

  it('Save preferences after another tab signed A out and B in writes nothing over B\'s', async () => {
    const calls = await openedForA();
    const before = calls.length;
    anotherTab(bSignsInElsewhere());
    fireEvent.click(screen.getByRole('button', { name: 'Save preferences' }));
    await settle();
    expect(stored(PREFS)).toEqual(captured.workspace_b.body.prefs);
    expect(acts(calls, before)).toEqual([]);
    expect(refusals()).toHaveLength(1);
    expect(refusals()[0].previousElementSibling?.textContent).toContain('Save preferences');
  }, 20000);

  it('Delete profile after another tab signed A out and B in deletes nothing of B\'s', async () => {
    const calls = await openedForA();
    const before = calls.length;
    anotherTab(bSignsInElsewhere());
    fireEvent.click(screen.getByRole('button', { name: 'Delete profile' }));
    //  W1797 (G14): the question is answered as the person answers it, then the sign-in check refuses
    fireEvent.change(screen.getByTestId('ask-type-back'), { target: { value: 'delete my profile' } });
    fireEvent.click(screen.getByTestId('ask-choose-delete'));
    await waitFor(() => expect(refusals()).toHaveLength(1));
    expect(acts(calls, before)).toEqual([]);
    expect(refusals()[0].previousElementSibling?.textContent).toContain('Delete profile');
  }, 20000);

  it('Clear preferences & history after another tab signed A out and B in clears nothing of B\'s, here or on the server', async () => {
    const calls = await openedForA();
    const before = calls.length;
    anotherTab(bSignsInElsewhere());
    fireEvent.click(screen.getByRole('button', { name: 'Clear preferences & history' }));
    fireEvent.change(screen.getByTestId('ask-type-back'), { target: { value: 'clear all' } });   // W1797 (G14)
    fireEvent.click(screen.getByTestId('ask-choose-clear'));
    await settle();
    expect(acts(calls, before)).toEqual([]);
    expect(stored(HISTORY)).toEqual(captured.workspace_b.body.history);
    expect(stored(PREFS)).toEqual(captured.workspace_b.body.prefs);
    expect(refusals()).toHaveLength(1);
    expect(refusals()[0].previousElementSibling?.textContent).toContain('Clear preferences & history');
  }, 20000);

  it('Save profile for the person the page was loaded for sends the form under their sign-in, as before', async () => {
    const calls = await openedForA();
    const before = calls.length;
    fireEvent.change(screen.getByLabelText('About you'), { target: { value: TYPED } });
    fireEvent.click(screen.getByRole('button', { name: 'Save profile' }));
    await waitFor(() => expect(acts(calls, before)).toHaveLength(1));
    expect(acts(calls, before)).toEqual([{ method: 'PUT', url: PROFILE, token: TOKEN_A, body: { ...PROFILE_A, about_you: TYPED } }]);
    expect(refusals()).toHaveLength(0);
  }, 20000);

  it('Save profile after another tab renewed A\'s sign-in is the same person\'s, and is sent', async () => {
    const calls = await openedForA();
    const before = calls.length;
    //  as lib/auth.ts's exchange stores a renewal there: the renewed token, then the renewed refresh token, nothing told
    anotherTab([['workstation_token', TOKEN_A_RENEWED], ['workstation_refresh', 'w1700-made-up-refresh-a-2']]);
    fireEvent.change(screen.getByLabelText('About you'), { target: { value: TYPED } });
    fireEvent.click(screen.getByRole('button', { name: 'Save profile' }));
    await waitFor(() => expect(acts(calls, before)).toHaveLength(1));
    expect(acts(calls, before)).toEqual([{ method: 'PUT', url: PROFILE, token: TOKEN_A_RENEWED, body: { ...PROFILE_A, about_you: TYPED } }]);
    expect(refusals()).toHaveLength(0);
  }, 20000);

  //  review 1: the panels the page draws
  it('Record approval after another tab signed A out and B in records nothing in B\'s account, and says why beside it', async () => {
    const calls = await openedForA();
    const before = calls.length;
    anotherTab(bSignsInElsewhere());
    fireEvent.change(screen.getByPlaceholderText('e.g. help me revise maths'), { target: { value: PURPOSE } });
    fireEvent.click(screen.getByRole('button', { name: 'Record approval' }));
    await waitFor(() => expect(refusals()).toHaveLength(1));
    expect(acts(calls, before)).toEqual([]);
    expect(refusals()[0].previousElementSibling?.textContent).toContain('Record approval');
  }, 20000);

  it('Withdraw after another tab signed A out and B in sends nothing under B\'s sign-in, and says why', async () => {
    const calls = await openedForA();
    await waitFor(() => expect(screen.getByRole('button', { name: 'Withdraw' })).toBeInTheDocument());   // A's approval, read
    const before = calls.length;
    anotherTab(bSignsInElsewhere());
    fireEvent.click(screen.getByRole('button', { name: 'Withdraw' }));
    await waitFor(() => expect(refusals()).toHaveLength(1));
    expect(acts(calls, before)).toEqual([]);
  }, 20000);

  it('Name these as protected after another tab signed A out and B in sends nothing under B\'s sign-in, and says why beside it', async () => {
    //  CHANGED ON PURPOSE (2026-12-05, W2407 first-impression): the protected-entities record is the Owner's, so its
    //  panel is drawn for an administrator (A, as in the invitation's case below) and not for any other account
    const calls = await openedForA(TOKEN_A, { admin: true });
    await screen.findByLabelText('Enterprise id 1');
    const before = calls.length;
    anotherTab(bSignsInElsewhere());
    fireEvent.change(screen.getByLabelText('Enterprise id 1'), { target: { value: 'vsb-w1700-made-up' } });
    fireEvent.click(screen.getByLabelText("This is the Owner's own direction."));
    fireEvent.click(screen.getByRole('button', { name: 'Name these as protected' }));
    await waitFor(() => expect(refusals()).toHaveLength(1));
    expect(acts(calls, before)).toEqual([]);
    expect(refusals()[0].previousElementSibling?.textContent).toContain('Name these as protected');
  }, 20000);

  it('Create the invitation after another tab signed A out and B in sends nothing under B\'s sign-in, and says why beside it', async () => {
    const calls = await openedForA(TOKEN_A, { admin: true });
    const create = await screen.findByRole('button', { name: 'Create the invitation' });   // shown to A, an administrator
    const before = calls.length;
    anotherTab(bSignsInElsewhere());
    fireEvent.change(screen.getByLabelText('Name'), { target: { value: INVITEE } });
    fireEvent.change(screen.getByLabelText('Email address'), { target: { value: 'invitee@example.com' } });
    fireEvent.click(create);
    await waitFor(() => expect(refusals()).toHaveLength(1));
    expect(acts(calls, before)).toEqual([]);
    expect(refusals()[0].previousElementSibling?.textContent).toContain('Create the invitation');
  }, 20000);

  it('Record approval for the person the page was loaded for is sent under their sign-in, as before', async () => {
    const calls = await openedForA();
    const before = calls.length;
    fireEvent.change(screen.getByPlaceholderText('e.g. help me revise maths'), { target: { value: PURPOSE } });
    fireEvent.click(screen.getByRole('button', { name: 'Record approval' }));
    await waitFor(() => expect(acts(calls, before)).toHaveLength(1));
    expect(acts(calls, before)).toEqual([{ method: 'POST', url: RATIFY, token: TOKEN_A, body: { purpose: PURPOSE, modes: ['instructor'] } }]);
    expect(refusals()).toHaveLength(0);
  }, 20000);
});
