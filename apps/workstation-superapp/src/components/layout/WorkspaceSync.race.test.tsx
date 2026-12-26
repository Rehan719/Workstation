// W1688 - a workspace answer that comes after who is signed in changed adopts nothing, shows nothing and pushes
// nothing, and a push scheduled for one person is never sent under the next person's sign-in.
//
// Found by W1687 and registered by it: syncWorkspaceFromServer (lib/outputHistory.ts) asked who is signed in once,
// before its read, and never after the answer came. Driven on W1687's tree: signed in at boot as A, A's workspace
// answer held while A signed out and B signed in, then let go: A's record and pinned page were adopted into the browser
// store setToken had just cleared for B, shown in B's sidebar, and put, by the push every write of the history
// schedules, into B's server workspace under B's token. The push had the same gap: scheduled for one person, it was
// sent 1.2 s later under whoever was signed in then, with what this browser held then, and a PUT replaces the
// workspace. Each now keeps the token it was asked under and asks again once its answer is in or its time has come
// (lib/outputHistory.ts, stillSignedInAs): an answer for a sign-in no longer held is set aside, and My Work says so; a
// push for one is not sent. A renewal is the same person: a token issued to the same account still matches.
//
// Mounted: the real WorkspaceSync and the real sidebar, as the shell holds them, and the real My Work page, against the
// session and workspace routes' answers W1687 captured (WorkspaceSync.fixture.json: two made-up accounts; A's
// workspace holds one made-up record and "law" pinned, B's was never written). The tokens are made up in the shape the
// sign-in hands out (a header, the claims, a signature), each naming its made-up account by the uid the session route
// answered for it, as the server's tokens do (W1198b); two are plain strings whose account cannot be read. Each route
// answers by the token stored when it is asked, as the server answers by the token the request carries, each answer in
// a later task; a workspace read can be held and let go; every PUT is recorded with the token stored when it was sent
// and its body. Past CAP reads the workspace route holds its answer for ever, so a sync that reads without end ends a
// case red instead of never ending it.
// Capture (W1769; G150): WorkspaceSync.fixture.json - captured again by g150_signin_capture.py; how it was first captured: Capture
// WorkspaceSync.fixture.json from the app's own routes, on a fresh isolated store with sign-in ON and self-serve
// signup on, in this process only (usage: w1687_capture.py TREE OUT). Its script (w1687_capture.py) is not kept in
// the tree: it gives a switch a value in its own process (sign-in or sign-up turned on or off), which no tracked file
// may do; the tree's tests set one only through monkeypatch.
import { act, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from './WorkspaceSync.fixture.json';
import { Sidebar } from './Sidebar';
import { WorkspaceSync } from './WorkspaceSync';
import { clearToken, setToken } from '../../lib/auth';
import { MyWork } from '../../pages/MyWork';

type Answer = { status: number; body: unknown };
type Who = 'a' | 'b';
type Put = { token: string | null; body: unknown };
const ME = '/api/v1/auth/me';
const WORKSPACE = '/api/v1/user/workspace';
const HISTORY = 'ws_output_history_v1';
const PREFS = 'ws_user_prefs_v1';
const NAME_A = captured.me_a.body.username;
const NAME_B = captured.me_b.body.username;

//  a token in the shape the sign-in hands out, issued to one made-up account; `issued` tells a renewed one from the
//  first. Nothing here checks a signature, and the page does not either: the server checks the token on every call
const tokenFor = (uid: string, sub: string, issued: string) => {
  const claims = btoa(JSON.stringify({ sub, uid, type: 'access', w1688_issued: issued }))
    .replace(/=+$/, '').replace(/\+/g, '-').replace(/\//g, '_');
  return `w1688-made-up-head.${claims}.w1688-made-up-signature`;
};
const TOKEN_A = tokenFor(captured.me_a.body.user_id, NAME_A, 'first');
const TOKEN_A_RENEWED = tokenFor(captured.me_a.body.user_id, NAME_A, 'renewed');
const TOKEN_B = tokenFor(captured.me_b.body.user_id, NAME_B, 'first');
const PLAIN_A = 'w1688-made-up-token-a';   // a token whose account cannot be read: it matches only itself
const PLAIN_B = 'w1688-made-up-token-b';
const ACCOUNT: Record<string, Who> = {
  [TOKEN_A]: 'a', [TOKEN_A_RENEWED]: 'a', [PLAIN_A]: 'a', [TOKEN_B]: 'b', [PLAIN_B]: 'b',
};

const RECORD = captured.workspace_a.body.history[0];   // A's one made-up record
const A_BODY = { history: captured.workspace_a.body.history, prefs: captured.workspace_a.body.prefs };
const EMPTY_BODY = { history: [], prefs: {} };
const PINNED = 'Law';          // the page A pinned ("law"): the sidebar's Pinned section shows it once A's workspace is in
const SET_ASIDE = 'Who is signed in changed while the saved work was being read, so what the server sent was set aside';
const CAP = 20;                // the most reads the workspace route answers in one case
const SETTLE_MS = 1600;        // past the push's own wait (1.2 s, lib/outputHistory.ts), so every push due has gone

//  the routes answer by the token stored when they are asked; a workspace read can be held until the test lets it go
function serve() {
  const reads: (string | null)[] = [];
  const puts: Put[] = [];
  const holding = new Set<Who>();
  const waiting: Partial<Record<Who, () => void>> = {};
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
    const token = localStorage.getItem('workstation_token');
    const who: Who | null = token === null ? null : ACCOUNT[token] ?? null;
    let a: Answer;
    if (url === ME) {
      a = who === 'a' ? captured.me_a : who === 'b' ? captured.me_b : captured.me_signed_out;
    } else if (url === WORKSPACE && !init?.method) {
      reads.push(token);
      if (reads.length > CAP) return new Promise<never>(() => undefined);   // read without end: held here, for ever
      //  the answer is the workspace of the token the read was asked with, whenever it is let go
      a = who === 'a' ? captured.workspace_a : who === 'b' ? captured.workspace_b : captured.workspace_signed_out;
      if (who && holding.has(who)) await new Promise<void>(go => { waiting[who] = go; });
    } else if (url === WORKSPACE && init?.method === 'PUT') {
      const body = JSON.parse(String(init.body)) as { history: unknown[] };
      puts.push({ token, body });
      a = who ? { status: 200, body: { ...captured.put_a.body, owner_id: who === 'a' ? NAME_A : NAME_B,
                                        count: body.history.length } }
              : captured.workspace_signed_out;
    } else {
      a = { status: 404, body: { detail: `not served in this test: ${init?.method ?? 'GET'} ${url}` } };
    }
    await new Promise(r => setTimeout(r, 0));
    return { ok: a.status < 400, status: a.status, json: async () => a.body };
  }));
  const hold = (who: Who) => { holding.add(who); };
  const letGo = (who: Who) => { holding.delete(who); waiting[who]?.(); };
  return { reads, puts, hold, letGo };
}

const shell = () => (
  <MemoryRouter>
    <WorkspaceSync />
    <Sidebar activeTab="dashboard" setActiveTab={() => undefined} />
  </MemoryRouter>
);
const stored = (key: string): unknown => {
  const raw = localStorage.getItem(key);
  return raw === null ? null : JSON.parse(raw);
};
//  every push due is waited for before the pushes are read
const settle = () => act(async () => { await new Promise(r => setTimeout(r, SETTLE_MS)); });

describe('the workspace, across a change of who is signed in (W1688)', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    vi.restoreAllMocks();
    localStorage.clear();
  });

  it('an answer for A that comes after A signed out and B signed in is not adopted, shown or pushed', async () => {
    localStorage.setItem('workstation_token', TOKEN_A);
    const { reads, puts, hold, letGo } = serve();
    hold('a');
    render(shell());
    await waitFor(() => expect(reads).toEqual([TOKEN_A]));
    act(() => clearToken());
    act(() => setToken(TOKEN_B));
    await waitFor(() => expect(screen.getByText(NAME_B)).toBeInTheDocument());
    await waitFor(() => expect(stored(HISTORY)).toEqual([]));   // B's own workspace, adopted
    await act(async () => { letGo('a'); });
    await settle();
    expect(reads).toEqual([TOKEN_A, TOKEN_B]);
    //  nothing of A's on B's page, or in this browser's store
    expect(screen.queryByRole('button', { name: PINNED })).toBeNull();
    expect(stored(HISTORY)).toEqual([]);
    expect(localStorage.getItem(PREFS)).toBeNull();
    //  one push, B's own, under B's token, and nothing of A's in it
    expect(puts).toEqual([{ token: TOKEN_B, body: EMPTY_BODY }]);
    expect(JSON.stringify(puts)).not.toContain(RECORD.id);
  }, 15000);

  it('the answer for the person still signed in is adopted, shown and pushed, as before', async () => {
    localStorage.setItem('workstation_token', TOKEN_A);
    const { reads, puts, hold, letGo } = serve();
    hold('a');
    render(shell());
    await waitFor(() => expect(reads).toEqual([TOKEN_A]));
    expect(screen.queryByRole('button', { name: PINNED })).toBeNull();
    await act(async () => { letGo('a'); });
    await waitFor(() => expect(screen.getByRole('button', { name: PINNED })).toBeInTheDocument());
    await settle();
    expect(stored(HISTORY)).toEqual([RECORD]);
    expect(stored(PREFS)).toEqual(captured.workspace_a.body.prefs);
    expect(puts).toEqual([{ token: TOKEN_A, body: A_BODY }]);
  }, 15000);

  it('a push scheduled for B is never sent under A\'s sign-in, over what the server holds for A', async () => {
    localStorage.setItem('workstation_token', TOKEN_B);
    const { reads, puts, hold, letGo } = serve();
    render(shell());
    await waitFor(() => expect(screen.getByText(NAME_B)).toBeInTheDocument());
    await waitFor(() => expect(stored(HISTORY)).toEqual([]));   // B's workspace adopted: its push is scheduled
    hold('a');
    act(() => clearToken());
    act(() => setToken(TOKEN_A));
    await waitFor(() => expect(reads).toEqual([TOKEN_B, TOKEN_A]));
    //  past the time B's push was due, A's read still out: nothing is sent under A's token
    await settle();
    expect(puts).toEqual([]);
    await act(async () => { letGo('a'); });
    await waitFor(() => expect(screen.getByRole('button', { name: PINNED })).toBeInTheDocument());
    await settle();
    //  A's own push, of A's own workspace
    expect(puts).toEqual([{ token: TOKEN_A, body: A_BODY }]);
  }, 15000);

  it('a read whose token is renewed while it is out is the same person\'s, and is adopted', async () => {
    localStorage.setItem('workstation_token', TOKEN_A);
    const { reads, puts, hold, letGo } = serve();
    hold('a');
    render(shell());
    await waitFor(() => expect(reads).toEqual([TOKEN_A]));
    //  renewed in place, as lib/auth.ts's exchange stores a renewed token: the same account, and nothing told
    act(() => { localStorage.setItem('workstation_token', TOKEN_A_RENEWED); });
    await act(async () => { letGo('a'); });
    await waitFor(() => expect(screen.getByRole('button', { name: PINNED })).toBeInTheDocument());
    await settle();
    expect(reads).toEqual([TOKEN_A]);
    expect(stored(HISTORY)).toEqual([RECORD]);
    expect(puts).toEqual([{ token: TOKEN_A_RENEWED, body: A_BODY }]);
  }, 15000);

  it('My Work says so when another tab signs in while its read is out, and lists nothing of the last person\'s', async () => {
    localStorage.setItem('workstation_token', PLAIN_A);
    const { reads, puts, hold, letGo } = serve();
    hold('a');
    render(<MemoryRouter><MyWork /></MemoryRouter>);
    await waitFor(() => expect(reads).toEqual([PLAIN_A]));
    expect(screen.queryByRole('alert')).toBeNull();
    //  another tab of this browser signs A out and B in: it shares this storage, and this page is told nothing
    act(() => {
      localStorage.removeItem('workstation_refresh');
      localStorage.removeItem(HISTORY);
      localStorage.removeItem(PREFS);
      localStorage.setItem('workstation_token', PLAIN_B);
    });
    await act(async () => { letGo('a'); });
    await waitFor(() => expect(screen.getByRole('alert').textContent).toContain(SET_ASIDE));
    expect(screen.queryByText(RECORD.title)).toBeNull();
    await settle();
    expect(localStorage.getItem(HISTORY)).toBeNull();
    expect(puts).toEqual([]);
    expect(reads).toEqual([PLAIN_A]);
  }, 15000);
});
