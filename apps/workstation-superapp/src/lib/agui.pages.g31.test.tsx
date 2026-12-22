// W3315 (AP-16, P17.16; merged round G31) - the six streaming readers AP-15 did not move, rendered against made-up runs.
//
// The AI CEO's chat, the Projects hub, Genesis's establishment and the Synthesis studio read a RUN through lib/agui.ts's
// aguiPost: on each page, as a person uses it, the stop works (the read ends and the server is asked to stop the run);
// a dropped connection resumes from the last event read and the request is never sent again; and a run's error is
// shown. The Agent Hub and the channels' Messages read a LIVE FEED through aguiFeed (a feed is no run: nothing to
// resume or stop on the server): the request asks for AG-UI, a frame reaches the page, a refusal is said by its
// reason, and leaving the page ends the read. Every name, id and text here is made up.
import { act, fireEvent, render, screen } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import axios from 'axios';
import React from 'react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { CEOChat } from '../pages/CEOChat';
import { ProjectsHub } from '../pages/projects/ProjectsHub';
import { GenesisJourney } from '../pages/synthesis/GenesisJourney';
import { SynthesisStudio } from '../pages/synthesis/SynthesisStudio';
import AgentHubPanel from '../components/organism/AgentHubPanel';
import { Messages } from '../pages/Messages';
import projects from '../pages/projects/ProjectsHub.fixture.json';
import genesis from '../pages/synthesis/GenesisJourney.fixture.json';
import studio from '../pages/synthesis/SynthesisStudio.fixture.json';
import hub from '../components/organism/AgentHubPanel.fixture.json';
import channels from '../pages/Messages.fixture.json';

const RID = 'run-0123456789abcdef0123456789abcdef';
const ev = (id: number, e: object) => `id: ${id}\ndata: ${JSON.stringify(e)}\n\n`;
const STARTED = ev(1, { type: 'RUN_STARTED', threadId: 'thread-g31', runId: RID });
const frame = (id: number, value: object) => ev(id, { type: 'CUSTOM', name: 'ws.frame', value });
const FINISHED = (id: number) => ev(id, { type: 'RUN_FINISHED', threadId: 'thread-g31', runId: RID, outcome: { type: 'success' } });
const FAILED = ev(3, { type: 'RUN_ERROR', message: 'W3315 made-up failure of the run', code: 'failed' });

type End = 'close' | 'drop' | 'hold';
function body(text: string, end: End, signal?: AbortSignal | null): ReadableStream<Uint8Array> {
  const pieces = [new TextEncoder().encode(text)];
  return new ReadableStream({
    pull(c) {
      const next = pieces.shift();
      if (next) { c.enqueue(next); return undefined; }
      if (end === 'drop') { c.error(new TypeError('network error')); return undefined; }
      if (end === 'close') { c.close(); return undefined; }
      return new Promise<void>(resolve => signal?.addEventListener('abort', () => resolve(), { once: true }));
    },
  });
}

type Call = { url: string; method: string; headers: Record<string, string>; signal?: AbortSignal | null };
type Other = (url: string, init: RequestInit) => unknown;
const plain = (status: number, b: unknown) => ({ ok: status < 400, status, statusText: '', headers: new Headers(),
  body: null, json: async () => JSON.parse(JSON.stringify(b)), clone() { return plain(status, b); } });

//  the route's run answers AG-UI; its resume, its stop and every other read the page makes are answered here
function serve(route: string, run: { text: string; end: End }, resume?: string, other: Other = () => plain(200, {})) {
  const calls: Call[] = [];
  vi.stubGlobal('fetch', vi.fn(async (url: string, init: RequestInit = {}) => {
    calls.push({ url, method: init.method ?? 'GET', headers: (init.headers ?? {}) as Record<string, string>, signal: init.signal });
    const headers = new Headers({ 'X-WS-AGUI': '1' });
    if (url === route) return { ok: true, status: 200, headers, body: body(run.text, run.end, init.signal), json: async () => ({}) };
    if (url === `/api/v1/agui/runs/${RID}/events` && resume !== undefined) {
      return { ok: true, status: 200, headers, body: body(resume, 'close'), json: async () => ({}) };
    }
    if (url === `/api/v1/agui/runs/${RID}/stop`) return { ok: true, status: 200, headers, body: null, json: async () => ({}) };
    return other(url, init);
  }));
  return calls;
}

const press = async (name: string | RegExp): Promise<void> => { fireEvent.click(await screen.findByRole('button', { name })); };
const stopShown = () => screen.queryByRole('button', { name: 'Stop the run' }) !== null;

//  ── the four run pages ────────────────────────────────────────────────────────────────────────────────────────
type RunPage = { name: string; route: string; frame: object; other?: Other; start: () => Promise<void>;
                 error: RegExp };

const axiosAnswer = (status: number, data: unknown) => {
  if (status >= 400) throw Object.assign(new Error(`Request failed with status code ${status}`), { isAxiosError: true, response: { status, data } });
  return { status, data };
};
const PID = projects.created.body.id;
const FILE = studio.files[0];

const RUN_PAGES: RunPage[] = [
  { name: 'CEOChat', route: '/api/v138/ceo/chat', frame: { content: 'W3315 made-up answer', done: false },
    start: async () => {
      render(<MemoryRouter><CEOChat /></MemoryRouter>);
      fireEvent.change(screen.getByPlaceholderText('Ask the AI CEO — priorities, the plan, the C-Suite…'),
        { target: { value: 'W3315 made up: what is first this week?' } });
      await press('Send message');
    }, error: /W3315 made-up failure of the run/ },
  { name: 'ProjectsHub', route: `/api/v1/projects/${PID}/run`, frame: { token: 'W3315 made-up stage text' },
    start: async () => {
      vi.spyOn(axios, 'get').mockImplementation(async (url: string) => {
        if (url === '/api/v1/projects/') return axiosAnswer(200, [projects.created.body]) as never;
        if (url === `/api/v1/projects/${PID}`) return axiosAnswer(200, projects.created.body) as never;
        return axiosAnswer(404, { detail: `not served here: ${url}` }) as never;
      });
      const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
      render(<QueryClientProvider client={qc}><MemoryRouter><ProjectsHub /></MemoryRouter></QueryClientProvider>);
      await press(new RegExp(`^${projects.ask.title}`));
      await press(/^Run concept$/);
    }, error: /W3315 made-up failure of the run/ },
  { name: 'GenesisJourney', route: '/api/v1/genesis/establish/stream',
    frame: { stage: 'init', label: 'Establishment Initiated', content: 'W3315 made up' },
    other: (url, init) => {
      if (url === '/api/v1/genesis/journey' && init.method === 'POST') return plain(200, genesis.journey);
      if (url === '/api/v1/economy/entity-types') return plain(200, genesis.entity_types);
      if (url === '/api/v1/genesis/price') return plain(200, genesis.price);
      return plain(200, {});
    },
    start: async () => {
      render(<MemoryRouter initialEntries={['/genesis']}><GenesisJourney /></MemoryRouter>);
      fireEvent.change(screen.getByPlaceholderText(/Describe the problem to solve/), { target: { value: genesis.request.problem } });
      fireEvent.click(screen.getByRole('button', { name: genesis.request.domain }));
      fireEvent.click(screen.getByText('Launch Genesis Journey'));
      await screen.findByTestId('rail-state-1');
      fireEvent.change(screen.getByLabelText('Name for the enterprise'), { target: { value: 'W3315 Made Up Shelf' } });
      fireEvent.click(screen.getByRole('checkbox', {
        name: 'I understand that no AI model wrote any of this, and I want to establish the enterprise anyway' }));
      fireEvent.click(screen.getByText('Establish VSB IDBO Entity'));
    }, error: /Establishment failed: W3315 made-up failure of the run/ },
  { name: 'SynthesisStudio', route: '/api/v1/synthesis/stream', frame: { token: 'W3315 made-up report text' },
    start: async () => {
      vi.stubGlobal('ResizeObserver', class { observe() {} unobserve() {} disconnect() {} });
      vi.spyOn(axios, 'get').mockImplementation(async (url: string) => {
        if (url === '/api/v1/ingest/list') return axiosAnswer(200, studio.files) as never;
        if (url === '/api/v1/synthesis/history') return axiosAnswer(200, studio.history) as never;
        return axiosAnswer(404, { detail: `not served here: ${url}` }) as never;
      });
      render(<MemoryRouter><SynthesisStudio /></MemoryRouter>);
      fireEvent.click(await screen.findByText(FILE.filename));
      await press(/^Generate/);
    }, error: /Generation failed for report: W3315 made-up failure of the run/ },
];

describe.each(RUN_PAGES)('$name reads its run through the one AG-UI client (W3315)', page => {
  beforeEach(() => {
    Element.prototype.scrollTo = () => undefined;
    Element.prototype.scrollIntoView = () => undefined;
  });
  afterEach(() => { vi.restoreAllMocks(); vi.unstubAllGlobals(); localStorage.clear(); });

  it(`${page.name}: asks for AG-UI, and the stop ends the read and asks the server to stop the run`, async () => {
    const calls = serve(page.route, { text: STARTED + frame(2, page.frame), end: 'hold' }, undefined, page.other);
    await page.start();
    await vi.waitFor(() => expect(calls.some(c => c.url === page.route && c.method === 'POST')).toBe(true));
    expect(calls.find(c => c.url === page.route)!.headers['X-WS-Stream']).toBe('ag-ui');
    await new Promise(r => setTimeout(r, 50));                // the run's first events read
    expect(stopShown()).toBe(true);
    await press('Stop the run');
    await vi.waitFor(() => expect(calls.some(c => c.url === `/api/v1/agui/runs/${RID}/stop` && c.method === 'POST')).toBe(true));
    await vi.waitFor(() => expect(stopShown()).toBe(false));
  }, 15000);

  it(`${page.name}: a dropped connection resumes from the last event read, and the request is not sent again`, async () => {
    const calls = serve(page.route, { text: STARTED + frame(2, page.frame), end: 'drop' }, FINISHED(3), page.other);
    await page.start();
    await vi.waitFor(() => expect(calls.some(c => c.url.endsWith('/events'))).toBe(true), { timeout: 4000 });
    const again = calls.filter(c => c.url.endsWith('/events'));
    expect(again[0].method).toBe('GET');
    expect(again[0].headers['Last-Event-ID']).toBe('2');
    expect(calls.filter(c => c.url === page.route)).toHaveLength(1);
    await vi.waitFor(() => expect(stopShown()).toBe(false), { timeout: 4000 });
  }, 15000);

  it(`${page.name}: a run's error is shown`, async () => {
    serve(page.route, { text: STARTED + frame(2, page.frame) + FAILED, end: 'close' }, undefined, page.other);
    await page.start();
    expect(await screen.findByText(page.error, {}, { timeout: 4000 })).toBeTruthy();
  }, 15000);
});

//  ── the two feeds ─────────────────────────────────────────────────────────────────────────────────────────────
const C = channels as any;
const CHANNELS = `/api/v1/org/${C.vsb_id}/channels`;
type FeedPage = { name: string; route: string; mount: () => ReturnType<typeof render>; message: object; said: () => string;
                  other: Other; refusedSaid: RegExp };
const H = hub as any;
const FEEDS: FeedPage[] = [
  { name: 'AgentHubPanel', route: '/api/v1/hub/stream',
    mount: () => render(<AgentHubPanel />),
    message: { event: 'message', data: { id: 'w3315-m1', timestamp: '2026-12-21T10:00:00Z', sender_id: 'w3315-made-up',
                                         sender_role: 'AGENT', channel: 'general', content: 'W3315 made-up hub message' } },
    said: () => 'W3315 made-up hub message',
    other: url => (url === '/api/v1/hub/agents' ? plain(200, H.agents.body)
      : url === '/api/v1/hub/messages?limit=30' ? plain(200, [])
        : url === '/api/v1/hub/handoffs?limit=20' ? plain(200, H.handoffs.body) : plain(404, { detail: `not served: ${url}` })),
    refusedSaid: /Updates every 10 seconds\./ },
  { name: 'Messages', route: `${CHANNELS}/stream`,
    mount: () => render(<MemoryRouter initialEntries={[`/messages?entity=${C.vsb_id}`]}><Messages /></MemoryRouter>),
    message: { event: 'message', message: { ...C.messages.messages.find((m: any) => !m.yours && m.body) } },
    said: () => `New message from ${C.messages.messages.find((m: any) => !m.yours && m.body).author_label}`,
    other: url => (url.split('?')[0] === CHANNELS ? plain(200, C.channels) : plain(404, { detail: `not served: ${url}` })),
    refusedSaid: /New messages are not sent to this page as they arrive \(Failed \(HTTP 423\): W3315 made-up hold\)/ },
];

describe.each(FEEDS)('$name reads its live feed through the one AG-UI client (W3315)', page => {
  afterEach(() => { vi.restoreAllMocks(); vi.unstubAllGlobals(); });

  it(`${page.name}: asks for AG-UI, hands a frame to the page, and leaving the page ends the read`, async () => {
    const calls = serve(page.route, { text: STARTED + frame(2, page.message), end: 'hold' }, undefined, page.other);
    const view = page.mount();
    expect(await screen.findByText(page.said(), {}, { timeout: 4000 })).toBeTruthy();
    const feed = calls.find(c => c.url === page.route)!;
    expect(feed.method).toBe('GET');
    expect(feed.headers['X-WS-Stream']).toBe('ag-ui');
    expect(feed.signal?.aborted).toBe(false);
    act(() => { view.unmount(); });
    expect(feed.signal?.aborted).toBe(true);
  });

  it(`${page.name}: a refused feed is said by its reason`, async () => {
    vi.stubGlobal('fetch', vi.fn(async (url: string, init: RequestInit = {}) => (url === page.route
      ? plain(423, { detail: 'W3315 made-up hold' }) : page.other(url, init))));
    page.mount();
    expect(await screen.findByText(page.refusedSaid, {}, { timeout: 4000 })).toBeTruthy();
  });
});
