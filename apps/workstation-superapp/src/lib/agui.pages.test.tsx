// W3314 (AP-15, P17.15; merged round G21) - every page the AG-UI client was given to, rendered against made-up runs.
//
// The five pages that read a stream through streamPost (the Intelligence Lab, the Design & Dev engine, the Authorship
// engine and the Synthesis Nexus; the spawn studio's stream is no longer reached from its page, whose button leads to
// Genesis, so it is held by the static guard only) and the two that kept their own reader (the Factory and the Digital
// Reactor) now read through lib/agui.ts. On each page, as a person uses it: the stop works (the read ends and the
// server is asked to stop the run); a dropped connection resumes from the last event read, the request never sent
// again; and a run's error is shown.
import { fireEvent, render, screen } from '@testing-library/react';
import React from 'react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { IntelligenceLab } from '../pages/IntelligenceLab';
import { DesignDevEngine } from '../pages/developers/DesignDevEngine';
import { AuthorshipEngine } from '../pages/synthesis/AuthorshipEngine';
import { SynthesisNexus } from '../pages/synthesis/SynthesisNexus';
import { Factory } from '../pages/developers/Factory';
import { DigitalReactor } from '../pages/developers/DigitalReactor';

const RID = 'run-fedcba9876543210fedcba9876543210';
const ev = (id: number, e: object) => `id: ${id}\ndata: ${JSON.stringify(e)}\n\n`;
const STARTED = ev(1, { type: 'RUN_STARTED', threadId: 'thread-p', runId: RID });
const FRAME = ev(2, { type: 'CUSTOM', name: 'ws.frame', value: { stage: 'w3314' } });
const FINISHED = (id: number) => ev(id, { type: 'RUN_FINISHED', threadId: 'thread-p', runId: RID, outcome: 'success' });
const FAILED = ev(2, { type: 'RUN_ERROR', message: 'W3314 made-up failure of the run', code: 'failed' });

type Page = { name: string; route: string; start: () => Promise<void>; stop: () => Promise<void>; running: () => boolean };

const typed = (placeholder: string | RegExp, text: string) =>
  fireEvent.change(screen.getByPlaceholderText(placeholder), { target: { value: text } });
const press = async (name: string | RegExp): Promise<void> => { fireEvent.click(await screen.findByRole('button', { name })); };
const stopShown = () => screen.queryByRole('button', { name: 'Stop the run' }) !== null;

const PAGES: Page[] = [
  { name: 'IntelligenceLab', route: '/api/v1/intelligence/bdp',
    start: async () => {
      render(<MemoryRouter><IntelligenceLab /></MemoryRouter>);
      typed('Describe your business challenge, opportunity, or venture concept...', 'W3314 made up: a bakery cooperative');
      await press(/Run BDP Engine/);
    }, stop: () => press('Stop the run'), running: stopShown },
  { name: 'DesignDevEngine', route: '/api/v1/intelligence/design-dev',
    start: async () => {
      render(<MemoryRouter><DesignDevEngine /></MemoryRouter>);
      typed(/^Describe the system or product to design and build/, 'W3314 made up: an order tracker');
      await press(/Run DDPIE/);
    }, stop: () => press('Stop the run'), running: stopShown },
  { name: 'AuthorshipEngine', route: '/api/v1/intelligence/authorship',
    start: async () => {
      render(<MemoryRouter><AuthorshipEngine /></MemoryRouter>);
      typed('State your scholarly topic, thesis, or central research question in detail...', 'W3314 made up: a topic');
      await press(/Run APIE/);
    }, stop: () => press('Stop the run'), running: stopShown },
  { name: 'SynthesisNexus', route: '/api/v1/intelligence/nexus',
    start: async () => {
      render(<MemoryRouter><SynthesisNexus /></MemoryRouter>);
      typed(/^Describe what you want to synthesise/, 'W3314 made up: a challenge');
      await press(/Activate Synthesis Nexus/);
    }, stop: () => press('Stop the run'), running: stopShown },
  { name: 'Factory', route: '/api/v1/factory/produce',
    start: async () => {
      render(<MemoryRouter><Factory /></MemoryRouter>);
      await press(/New Production Line/);
      fireEvent.change(await screen.findByLabelText('Production line name'), { target: { value: 'W3314 made-up line' } });
      fireEvent.change(screen.getByLabelText('Production line description'), { target: { value: 'W3314 made up' } });
      await press('Create Production Line');
      await press(/Produce/);
    }, stop: () => press(/^Stop$/), running: () => screen.queryByRole('button', { name: /^Stop$/ }) !== null },
  { name: 'DigitalReactor', route: '/api/v1/reactor/run',
    start: async () => {
      render(<MemoryRouter><DigitalReactor /></MemoryRouter>);
      await press(/Launch Reactor/);
    }, stop: () => press(/Stop/), running: () => screen.queryByRole('button', { name: /Stop/ }) !== null },
];

type Call = { url: string; method: string; headers: Record<string, string> };

function body(text: string, end: 'close' | 'drop' | 'hold'): ReadableStream<Uint8Array> {
  const pieces = [new TextEncoder().encode(text)];
  return new ReadableStream({
    pull(c) {
      const next = pieces.shift();
      if (next) { c.enqueue(next); return undefined; }
      if (end === 'drop') { c.error(new TypeError('network error')); return undefined; }
      if (end === 'close') { c.close(); return undefined; }
      return new Promise<void>(() => undefined);
    },
  });
}

function serve(route: string, post: { text: string; end: 'close' | 'drop' | 'hold' }, resume?: string) {
  const calls: Call[] = [];
  vi.stubGlobal('fetch', vi.fn(async (url: string, init: RequestInit = {}) => {
    calls.push({ url, method: init.method ?? 'GET', headers: (init.headers ?? {}) as Record<string, string> });
    const headers = new Headers({ 'X-WS-AGUI': '1' });
    if (url === route) return { ok: true, status: 200, headers, body: body(post.text, post.end), json: async () => ({}) };
    if (url === `/api/v1/agui/runs/${RID}/events` && resume !== undefined) {
      return { ok: true, status: 200, headers, body: body(resume, 'close'), json: async () => ({}) };
    }
    if (url === `/api/v1/agui/runs/${RID}/stop`) return { ok: true, status: 200, headers, body: null, json: async () => ({}) };
    //  every other read a page makes on mount (its lists) answers nothing to show
    return { ok: true, status: 200, headers: new Headers(), body: null, json: async () => ([]) };
  }));
  return calls;
}

describe.each(PAGES)('$name reads its run through the one AG-UI client', page => {
  beforeEach(() => {
    Element.prototype.scrollTo = () => undefined;
    Element.prototype.scrollIntoView = () => undefined;
  });
  afterEach(() => { vi.unstubAllGlobals(); });

  it('the stop works: the read ends and the server is asked to stop the run', async () => {
    const calls = serve(page.route, { text: STARTED + FRAME, end: 'hold' });
    await page.start();
    await vi.waitFor(() => expect(calls.some(c => c.url === page.route && c.method === 'POST')).toBe(true));
    await new Promise(r => setTimeout(r, 50));                // the run's first events read
    expect(page.running()).toBe(true);
    await page.stop();
    await vi.waitFor(() => expect(calls.some(c => c.url === `/api/v1/agui/runs/${RID}/stop` && c.method === 'POST')).toBe(true));
    await vi.waitFor(() => expect(page.running()).toBe(false));
  });

  it('a dropped connection resumes from the last event read, and the request is not sent again', async () => {
    const calls = serve(page.route, { text: STARTED + FRAME, end: 'drop' }, FRAME + FINISHED(3));
    await page.start();
    await vi.waitFor(() => expect(calls.some(c => c.url.endsWith('/events'))).toBe(true), { timeout: 4000 });
    const again = calls.filter(c => c.url.endsWith('/events'));
    expect(again[0].method).toBe('GET');
    expect(again[0].headers['Last-Event-ID']).toBe('2');
    expect(calls.filter(c => c.url === page.route)).toHaveLength(1);
    await vi.waitFor(() => expect(page.running()).toBe(false), { timeout: 4000 });
  });

  it('a run\'s error is shown', async () => {
    serve(page.route, { text: STARTED + FAILED, end: 'close' });
    await page.start();
    expect(await screen.findByText(/W3314 made-up failure of the run/)).toBeTruthy();
  });
});
