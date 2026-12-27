// W1687 (FU-1962) - after a sign-in made in the page, the shell reads the session and the person's server workspace
// with the token just stored, and reads the workspace once for each change of who is signed in, never again.
//
// Found by W1237's builder and not reproduced then: setToken told every listener before it stored the token, so
// App.tsx's workspace sync, which ran on 'ws:user-prefs', found no token at a sign-in made in the page and read nothing;
// and adopting a workspace that holds preferences fires 'ws:user-prefs' itself, so a person signed in with preferences
// saved was read again without end. Reproduced by W1687 with the real App mounted at the base: signed in at boot with
// "law" pinned on the server, the workspace was read 41 times in 300 ms (every read the stub would answer, and one
// more); after a sign-in made in the page, not once. The sync is now WorkspaceSync, which App.tsx renders, told by
// 'ws:identity' once the token is stored. This mounts the real WorkspaceSync and the real sidebar, as the shell holds
// them, against what the session and workspace routes answered on a fresh store with sign-in on
// (WorkspaceSync.fixture.json, captured by w1687_capture.py: two made-up accounts; A's workspace holds one made-up
// record and "law" pinned, B's was never written). Each route is answered by the token stored when it is asked, as the
// server answers by the token the request carries, and each answer comes in a later task, as a network answer does.
// Past CAP reads the workspace route holds its answer for ever, so a sync that reads without end ends a case red
// instead of never ending it.
// Capture (W1769; G150): WorkspaceSync.fixture.json - captured again by g150_signin_capture.py; how it was first captured: Capture
// WorkspaceSync.fixture.json from the app's own routes, on a fresh isolated store with sign-in ON and self-serve
// signup on, in this process only (usage: w1687_capture.py TREE OUT). Its script (w1687_capture.py) is not kept in
// the tree: it gives a switch a value in its own process (sign-in or sign-up turned on or off), which no tracked file
// may do; the tree's tests set one only through monkeypatch.
import { act, fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from './WorkspaceSync.fixture.json';
import { Sidebar } from './Sidebar';
import { WorkspaceSync } from './WorkspaceSync';
import { clearToken, setToken } from '../../lib/auth';

type Answer = { status: number; body: unknown };
const ME = '/api/v1/auth/me';
const WORKSPACE = '/api/v1/user/workspace';
const TOKEN_A = 'w1687-made-up-token-a';
const TOKEN_B = 'w1687-made-up-token-b';
const NAME_A = captured.me_a.body.username;
const NAME_B = captured.me_b.body.username;
const PINNED = 'Law';          // the page A pinned ("law"): the sidebar's Pinned section shows it once A's workspace is in
const SIGN_IN = 'Sign in →';
const CAP = 20;                // the most reads the workspace route answers in one case
const WINDOW_MS = 300;         // how long a case waits for reads that should not come

//  the two routes answer by the token stored when they are asked; every read of the workspace is counted
function serve() {
  const reads: (string | null)[] = [];
  const asked: (string | null)[] = [];
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
    const token = localStorage.getItem('workstation_token');
    let a: Answer;
    if (url === ME) {
      asked.push(token);
      a = token === TOKEN_A ? captured.me_a : token === TOKEN_B ? captured.me_b : captured.me_signed_out;
    } else if (url === WORKSPACE && !init?.method) {
      reads.push(token);
      if (reads.length > CAP) return new Promise<never>(() => undefined);   // read without end: held here, for ever
      a = token === TOKEN_A ? captured.workspace_a : token === TOKEN_B ? captured.workspace_b : captured.workspace_signed_out;
    } else {
      a = { status: 404, body: { detail: `not served in this test: ${init?.method ?? 'GET'} ${url}` } };
    }
    await new Promise(r => setTimeout(r, 0));
    return { ok: a.status < 400, status: a.status, json: async () => a.body };
  }));
  return { reads, asked };
}

//  the token stored at the moment each of the three events a change of who is signed in fires is heard
const EVENTS = ['ws:output-history', 'ws:user-prefs', 'ws:identity'] as const;
const stopHearing: (() => void)[] = [];
function told() {
  const heard: Record<string, (string | null)[]> = {};
  for (const name of EVENTS) {
    heard[name] = [];
    const hear = () => { heard[name].push(localStorage.getItem('workstation_token')); };
    window.addEventListener(name, hear);
    stopHearing.push(() => window.removeEventListener(name, hear));
  }
  return heard;
}

const shell = () => (
  <MemoryRouter>
    <WorkspaceSync />
    <Sidebar activeTab="dashboard" setActiveTab={() => undefined} />
  </MemoryRouter>
);
//  the reads that should not come are waited for, for WINDOW_MS, before the count is read
const quiet = () => act(async () => { await new Promise(r => setTimeout(r, WINDOW_MS)); });

describe('WorkspaceSync and the sidebar, after a change of who is signed in (W1687)', () => {
  afterEach(() => {
    stopHearing.splice(0).forEach(stop => stop());
    vi.unstubAllGlobals();
    vi.restoreAllMocks();
    localStorage.clear();
  });

  it('a sign-in made in the page is told once the token is stored, and the workspace is read once, with it', async () => {
    const { reads, asked } = serve();
    const heard = told();
    render(shell());
    await waitFor(() => expect(screen.getByRole('button', { name: SIGN_IN })).toBeInTheDocument());
    expect(reads).toEqual([]);
    act(() => setToken(TOKEN_A));
    //  every panel is told after the token is stored, never before
    expect(heard['ws:identity']).toEqual([TOKEN_A]);
    expect(heard['ws:user-prefs'][0]).toBe(TOKEN_A);
    expect(heard['ws:output-history'][0]).toBe(TOKEN_A);
    await waitFor(() => expect(screen.getByRole('button', { name: PINNED })).toBeInTheDocument());
    //  the name comes from the session route's answer, which races the workspace's: on a loaded full run the page
    //  was found showing the pinned page before the name (one red, green alone), so the name is waited for too
    await waitFor(() => expect(screen.getByText(NAME_A)).toBeInTheDocument());
    await quiet();
    expect(reads).toEqual([TOKEN_A]);
    expect(asked).toEqual([null, TOKEN_A]);
  });

  it('signed in at boot with preferences saved, the workspace is read once, and not again for a preference or a render', async () => {
    localStorage.setItem('workstation_token', TOKEN_A);
    const { reads } = serve();
    const { rerender } = render(shell());
    await waitFor(() => expect(screen.getByRole('button', { name: PINNED })).toBeInTheDocument());
    await quiet();
    expect(reads).toEqual([TOKEN_A]);
    //  the person changes a preference: no change of who is signed in
    fireEvent.click(screen.getByTitle('Unpin'));
    await waitFor(() => expect(screen.queryByRole('button', { name: PINNED })).toBeNull());
    rerender(shell());
    rerender(shell());
    await quiet();
    expect(reads).toEqual([TOKEN_A]);
  });

  it('a sign-out reads nothing, and the next sign-in reads that person\'s workspace once', async () => {
    localStorage.setItem('workstation_token', TOKEN_A);
    const { reads, asked } = serve();
    render(shell());
    await waitFor(() => expect(screen.getByRole('button', { name: PINNED })).toBeInTheDocument());
    act(() => clearToken());
    await waitFor(() => expect(screen.getByRole('button', { name: SIGN_IN })).toBeInTheDocument());
    expect(screen.queryByRole('button', { name: PINNED })).toBeNull();
    act(() => setToken(TOKEN_B));
    await waitFor(() => expect(screen.getByText(NAME_B)).toBeInTheDocument());
    await quiet();
    expect(reads).toEqual([TOKEN_A, TOKEN_B]);
    expect(asked).toEqual([TOKEN_A, null, TOKEN_B]);
    expect(screen.queryByRole('button', { name: PINNED })).toBeNull();
  });

  it('signing in as another person over a sign-in never reads with the last person\'s token, nor shows their page', async () => {
    localStorage.setItem('workstation_token', TOKEN_A);
    const { reads } = serve();
    const heard = told();
    render(shell());
    await waitFor(() => expect(screen.getByRole('button', { name: PINNED })).toBeInTheDocument());
    act(() => setToken(TOKEN_B));
    expect(heard['ws:identity']).toEqual([TOKEN_B]);
    await waitFor(() => expect(screen.getByText(NAME_B)).toBeInTheDocument());
    await quiet();
    expect(reads).toEqual([TOKEN_A, TOKEN_B]);
    expect(screen.queryByRole('button', { name: PINNED })).toBeNull();
    expect(screen.queryByText(NAME_A)).toBeNull();
  });

  it('reads nothing once unmounted', async () => {
    const { reads } = serve();
    const removed = vi.spyOn(window, 'removeEventListener');
    const { unmount } = render(<WorkspaceSync />);
    unmount();
    expect(removed.mock.calls.filter(c => c[0] === 'ws:identity')).toHaveLength(1);
    act(() => setToken(TOKEN_A));
    await quiet();
    expect(reads).toEqual([]);
  });
});
