// W1976f (F06, part 6) - a page left open while another tab of this browser signs in as someone else shows nothing of
// the last person's (W1750): the shell App.tsx wraps the routed pages in, around a real page drawn on its routes' own
// answers (the agent hub, AgentHubPanel.fixture.json, captured by w1066_capture.py). Once the page has drawn what it
// read, "another tab" writes this browser's shared storage with another account's sign-in and fires the 'storage'
// event a browser fires in the other tabs (the tokens made up in the shape the server issues); the page is replaced by
// the notice and its reload button, which reloads only when pressed.
import { act, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from './organism/AgentHubPanel.fixture.json';
import AgentHubPanel from './organism/AgentHubPanel';
import { PageSignInShell, PAGE_SIGNED_IN_ELSEWHERE } from './PageSignInShell';
import { installPageSignIn } from '../lib/pageSignIn';

//  W3315 (AP-16, merged round G31) - the panel reads its feed through lib/agui.ts's aguiFeed (fetch, not EventSource).
//  This test drives the panel, not the reader (lib/agui.pages.test.tsx drives the panel through the real reader), so
//  the feed is the stand-in below: aguiFeed opens the test's EventSource stand-in and hands on what it is told.
vi.mock('../lib/agui', async orig => ({
  ...(await orig<typeof import('../lib/agui')>()),
  aguiFeed: (url: string, onFrame: (f: unknown) => void, onOpen: () => void, onError: (e: string) => void) => {
    const S = (globalThis as unknown as { EventSource: new (u: string) => Record<string, unknown> }).EventSource;
    const s = new S(url);
    s.onopen = onOpen;
    s.onerror = () => onError('the stand-in feed failed');
    s.onmessage = (e: { data: string }) => onFrame(JSON.parse(e.data));
    return s;
  },
}));

const tokenFor = (uid: string, sub: string) => {
  const claims = btoa(JSON.stringify({ sub, uid, type: 'access', role: 'user', gen: 0, chain: `w1976f-made-up-chain-${sub}`,
                                       exp: 1800003600 }))
    .replace(/=+$/, '').replace(/\+/g, '-').replace(/\//g, '_');
  return `w1976f-made-up-head.${claims}.w1976f-made-up-signature`;
};
const A = tokenFor('w1976f-made-up-uid-a', 'w1976f-made-up-a');
const B = tokenFor('w1976f-made-up-uid-b', 'w1976f-made-up-b');

function anotherTab(key: string, value: string) {
  const oldValue = localStorage.getItem(key);
  localStorage.setItem(key, value);
  window.dispatchEvent(new StorageEvent('storage', { key, oldValue, newValue: value, storageArea: localStorage }));
}

describe('PageSignInShell: a page left open across another tab\'s sign-in (captured page)', () => {
  afterEach(() => { vi.unstubAllGlobals(); localStorage.clear(); });

  it('the page drawn for the first person is replaced by the notice and its reload button once another tab signs in', async () => {
    class Stream { onopen = null; onerror = null; onmessage = null; close() { return undefined; } }
    vi.stubGlobal('EventSource', Stream);
    const served: Record<string, unknown> = { '/api/v1/hub/agents': captured.agents.body,
      '/api/v1/hub/messages?limit=30': captured.messages.body, '/api/v1/hub/handoffs?limit=20': captured.handoffs.body };
    vi.stubGlobal('fetch', vi.fn(async (url: string) => new Response(JSON.stringify(served[url] ?? {}),
      { status: url in served ? 200 : 404, headers: { 'Content-Type': 'application/json' } })));
    localStorage.setItem('workstation_token', A);
    installPageSignIn();
    render(<PageSignInShell><AgentHubPanel /></PageSignInShell>);
    const role = captured.agents.body.platform_roster[0].role;
    await waitFor(() => expect(screen.getAllByText(role, { exact: false }).length).toBeGreaterThan(0));
    expect(screen.queryByTestId('page-signin-changed')).toBeNull();
    act(() => { anotherTab('workstation_token', B); });
    await waitFor(() => expect(screen.getByTestId('page-signin-changed').textContent).toBe(`${PAGE_SIGNED_IN_ELSEWHERE}Reload this page`));
    expect(screen.queryAllByText(role, { exact: false })).toHaveLength(0);
    const reload = vi.fn();
    vi.stubGlobal('location', { ...window.location, reload });
    await waitFor(() => expect(screen.getByTestId('page-signin-reload').textContent).toBe('Reload this page'));
    expect(reload).not.toHaveBeenCalled();
    screen.getByTestId('page-signin-reload').click();
    expect(reload).toHaveBeenCalledTimes(1);
  });
});
