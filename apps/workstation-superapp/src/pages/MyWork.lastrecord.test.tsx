// A record's Remove is a single delete, the LAST record's too. G14's review 1 made the workspace route refuse a push of an
// empty history over a kept one unless 'clear all' is typed back (409, nothing written), which is right for a clear of
// the history. But My Work's Remove on the last record pushed exactly that, was refused, and the record came back on
// the next load: a person could never remove their last item. The push now names the record it removes (`removed`),
// and the route takes an empty history over the one record it names; a history of several is still not emptied in
// one push without the words.
//
// Mounted: the real My Work page, signed in with a made-up token, against a stand-in of the workspace route that keeps
// the route's own rule (agentic_core/api/user_workspace.py, put_workspace): an empty history over a kept one is
// refused (409) unless the words are typed back, or the kept history holds one record and the push names it removed.
// "A reload" unmounts the page and mounts it again over what this browser kept, as a reload does.
import { act, cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { MyWork } from './MyWork';

const WORKSPACE = '/api/v1/user/workspace';
//  the made-up sign-in's claims written as they are, as DomainTool.education.test.tsx's (the same bytes as before)
const TOKEN = `made-up-head.${btoa(JSON.stringify({ sub: 'made-up-remover', uid: 'made-up-uid' }))}.made-up-signature`;
const SETTLE_MS = 1600;   // past the push's own wait (1.2 s, lib/outputHistory.ts)
type Rec = { id: string; ts: number; kind: string; title: string; output: string };
type Put = { history: Rec[]; prefs: unknown; removed?: string[] };
const made = (n: number): Rec[] => Array.from({ length: n }, (_, i) => ({
  id: `made-up-${i + 1}`, ts: 1800000000000 + i, kind: 'domain-tool', title: `Made-up record ${i + 1}`,
  output: `Made-up output ${i + 1}.`,
}));

//  the route's rule, as put_workspace holds it
function serve(kept: Rec[]) {
  const server = { history: [...kept], puts: [] as { body: Put; status: number }[], deletes: 0 };
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
    const method = (init?.method ?? 'GET').toUpperCase();
    const [path, query = ''] = url.split('?');
    let status = 200;
    let body: unknown;
    if (path !== WORKSPACE) {
      status = 404; body = { detail: `not served in this test: ${method} ${url}` };
    } else if (method === 'GET') {
      body = { history: server.history, prefs: {}, count: server.history.length, count_is_incomplete: false };
    } else if (method === 'PUT') {
      const put = JSON.parse(String(init?.body)) as Put;
      const words = new URLSearchParams(query).get('confirm') === 'clear all';
      const one = server.history.length === 1 && (put.removed ?? []).includes(server.history[0].id);
      if (!put.history.length && server.history.length && !words && !one) {
        status = 409; body = { detail: "Not done: this cannot be undone, so it needs 'clear all' typed back exactly (confirm), and it was not. Nothing was changed." };
      } else {
        server.history = put.history; body = { count: put.history.length };
      }
      server.puts.push({ body: put, status });
    } else if (method === 'DELETE') {
      server.deletes += 1;
      if (url === `${WORKSPACE}?confirm=clear%20all`) server.history = [];
      else { status = 409; body = { detail: 'Not done: typed back' }; }
    }
    await new Promise(r => setTimeout(r, 0));
    return { ok: status < 400, status, statusText: '', json: async () => body };
  }));
  return server;
}

const settle = () => act(async () => { await new Promise(r => setTimeout(r, SETTLE_MS)); });
const page = () => render(<MemoryRouter><MyWork /></MemoryRouter>);

describe('My Work: a record\'s Remove is a single delete, the last record\'s too', () => {
  afterEach(() => {
    cleanup();
    vi.unstubAllGlobals();
    vi.restoreAllMocks();
    localStorage.clear();
  });

  it('removing the last record keeps it removed after a reload', async () => {
    localStorage.setItem('workstation_token', TOKEN);
    const [only] = made(1);
    const server = serve([only]);
    page();
    await waitFor(() => expect(screen.getByText(only.title)).toBeInTheDocument());
    fireEvent.click(screen.getByRole('button', { name: 'Remove' }));
    await settle();
    expect(server.puts.map(p => [p.body.history, p.body.removed, p.status])).toEqual([[[], [only.id], 200]]);
    expect(server.history).toEqual([]);
    expect(server.deletes).toBe(0);
    cleanup();
    page();                                              // the reload
    await waitFor(() => expect(screen.getByText('No saved outputs yet')).toBeInTheDocument());
    await settle();
    expect(screen.queryByText(only.title)).toBeNull();
    expect(server.history).toEqual([]);
    expect(screen.queryByRole('alert')).toBeNull();
  }, 20000);

  it('removing one of three names only that one, and a history of three is not emptied in one push without the words', async () => {
    localStorage.setItem('workstation_token', TOKEN);
    const three = made(3);
    const server = serve(three);
    page();
    await waitFor(() => expect(screen.getByText(three[2].title)).toBeInTheDocument());
    fireEvent.click(screen.getAllByRole('button', { name: 'Remove' })[0]);   // newest first: record 3
    await settle();
    expect(server.puts.map(p => [p.body.history.map(r => r.id).sort(), p.body.removed, p.status]))
      .toEqual([[[three[0].id, three[1].id], [three[2].id], 200]]);
    //  the stand-in's own rule, read as the route reads it: an empty push naming all three, without the words, is refused
    const res = await fetch(WORKSPACE, { method: 'PUT', body: JSON.stringify({ history: [], prefs: {}, removed: three.map(r => r.id) }) });
    expect(res.status).toBe(409);
    expect(server.history.map(r => r.id).sort()).toEqual([three[0].id, three[1].id]);
    //  "Clear all" asks for the words typed back before anything is sent
    fireEvent.click(screen.getByRole('button', { name: /Clear all/ }));
    const clear = screen.getByRole('button', { name: 'Clear them all' }) as HTMLButtonElement;
    expect(clear.disabled).toBe(true);
    expect(server.deletes).toBe(0);
  }, 20000);
});
