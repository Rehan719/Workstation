// W1066 (FU-399 part 79) — the organism's Agent Collaboration Hub, rendered against its routes' own answers.
//
// The panel shows the hub's participants, its message bus (with a live stream) and its work-order letterbox, posts to
// the general channel as USER, and moves a work-order's status. This mounts the real panel against what each route
// answered on a fresh store (AgentHubPanel.fixture.json, captured by w1066_capture.py: an empty hub, a message posted
// as the panel posts it, a made-up work-order filed through the hub's own route and moved as the panel moves it, the
// route's refusal of a work-order it does not hold, and the two list routes' own 500s). jsdom has no EventSource, so
// the stream is a stand-in the test opens or fails. Rendering found the panel saying each list as empty before it was
// read, a failed read without its reason, a refused status change away from its work-order, and the hub stamping a
// work-order a person claimed as "claimed by an executor", which the panel itself says does not exist. Fixed here.
import { act, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from './AgentHubPanel.fixture.json';
import AgentHubPanel from './AgentHubPanel';

//  W3315 (AP-16, merged round G31) - the panel reads its feed through lib/agui.ts's aguiFeed (fetch, not EventSource).
//  This test drives the panel, not the reader (lib/agui.pages.test.tsx drives the panel through the real reader), so
//  the feed is the stand-in below: aguiFeed opens the test's EventSource stand-in and hands on what it is told.
vi.mock('../../lib/agui', async orig => ({
  ...(await orig<typeof import('../../lib/agui')>()),
  aguiFeed: (url: string, onFrame: (f: unknown) => void, onOpen: () => void, onError: (e: string) => void) => {
    const S = (globalThis as unknown as { EventSource: new (u: string) => Record<string, unknown> }).EventSource;
    const s = new S(url);
    s.onopen = onOpen;
    s.onerror = () => onError('the stand-in feed failed');
    s.onmessage = (e: { data: string }) => onFrame(JSON.parse(e.data));
    return s;
  },
}));
import { setTechnicalDetails } from '../TechnicalDetails';   // W1257

type Answer = { status: number; body: unknown };
type Reply = Answer | 'unreachable' | Promise<Answer | 'unreachable'>;
const AGENTS = '/api/v1/hub/agents';
const MESSAGES = '/api/v1/hub/messages?limit=30';
const HANDOFFS = '/api/v1/hub/handoffs?limit=20';
const POST = '/api/v1/hub/message';
const HANDOFF = captured.handoffs_after.body.handoffs[0];
const MOVE = `/api/v1/hub/handoffs/${HANDOFF.handoff_id}/status`;
const QUIET = 'no messages — the bus is real, and currently quiet';
const NOBODY = 'none — no external agent session has registered on the hub';

//  the live stream, as a stand-in the test opens or fails
class Stream {
  static last: Stream | null = null;
  onopen: (() => void) | null = null;
  onerror: (() => void) | null = null;
  onmessage: ((e: { data: string }) => void) | null = null;
  closed = false;
  constructor(public url: string) { Stream.last = this; }
  close() { this.closed = true; }
}

//  each route as it answered; each read of the bus or the letterbox takes the next answer in its list (the last
//  stays), each status move the next in `moves`
function serve(plan: { agents?: Reply; messages?: Reply[]; handoffs?: Reply[]; post?: Reply; moves?: Reply[] } = {}) {
  const msgs = [...(plan.messages ?? [captured.messages, captured.messages_after])];
  const boxes = [...(plan.handoffs ?? [captured.handoffs_after, captured.handoffs_moved])];
  const moves = [...(plan.moves ?? [captured.moved])];
  const sent: { url: string; body: unknown }[] = [];
  const next = (list: Reply[]) => (list.length > 1 ? list.shift()! : list[0]);
  vi.stubGlobal('EventSource', Stream);
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
    const method = init?.method ?? 'GET';
    if (method === 'POST') sent.push({ url, body: JSON.parse(String(init?.body)) });
    let r: Reply;
    if (method === 'GET' && url === AGENTS) r = plan.agents ?? captured.agents;
    else if (method === 'GET' && url === MESSAGES) r = next(msgs);
    else if (method === 'GET' && url === HANDOFFS) r = next(boxes);
    else if (method === 'POST' && url === POST) r = plan.post ?? captured.posted;
    else if (method === 'POST' && url === MOVE) r = next(moves);
    else r = { status: 404, body: { detail: `not served here: ${method} ${url}` } };
    const a = await r;
    if (a === 'unreachable') throw new TypeError('Failed to fetch');
    return { ok: a.status < 400, status: a.status, statusText: '', json: async () => a.body } as unknown as Response;
  }));
  return sent;
}

//  an answer held back until the test lets it go
function held(a: Answer | 'unreachable') {
  let letGo: () => void = () => undefined;
  const reply = new Promise<Answer | 'unreachable'>(go => { letGo = () => go(a); });
  return { reply, letGo: () => letGo() };
}

const mount = () => render(<AgentHubPanel />);
const row = () => screen.getByText(HANDOFF.task_title).closest('div.p-3') as HTMLElement;

describe('AgentHubPanel, rendered against its routes\' own answers', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    Stream.last = null;
    act(() => { setTechnicalDetails(false); });
  });

  it('says on opening what each read answered: nobody registered, the roster, a quiet bus, and the letterbox', async () => {
    serve({ handoffs: [captured.handoffs] });
    mount();
    await waitFor(() => expect(screen.getByText(QUIET)).toBeTruthy());
    expect(screen.getByText(NOBODY)).toBeTruthy();
    for (const a of captured.agents.body.platform_roster) expect(screen.getAllByText(a.role).length).toBeGreaterThan(0);
    await waitFor(() => expect(screen.getByText('no work-orders filed')).toBeTruthy());
    expect(screen.getByText('Connecting…')).toBeTruthy();
    await act(async () => { Stream.last!.onopen!(); });
    expect(screen.getByText('Live: new messages appear as they arrive.')).toBeTruthy();
    expect(screen.queryByText('stream connected (SSE)')).toBeNull();
    expect(Stream.last!.url).toBe('/api/v1/hub/stream');
  });

  // W1257 - the feed is said in plain words; how it is carried is shown only with "Show technical details" on
  it('says how the feed updates in plain words, and how it is carried only with technical details on', async () => {
    serve({ handoffs: [captured.handoffs] });
    mount();
    await waitFor(() => expect(screen.getByText(QUIET)).toBeTruthy());
    await act(async () => { Stream.last!.onerror!(); });
    expect(screen.getByTestId('hub-feed-plain').textContent).toBe('Updates every 10 seconds.');
    expect(screen.queryByTestId('hub-feed-technical')).toBeNull();
    expect(document.body.textContent).not.toContain('SSE unavailable');
    act(() => { setTechnicalDetails(true); });
    expect(screen.getByTestId('hub-feed-technical').textContent).toBe(
      'polling every 10s — live SSE unavailable (auth mode or stream error)');
    expect(screen.getByTestId('hub-feed-plain').textContent).toBe('Updates every 10 seconds.');
    await act(async () => { Stream.last!.onopen!(); });
    expect(screen.getByTestId('hub-feed-plain').textContent).toBe('Live: new messages appear as they arrive.');
    expect(screen.getByTestId('hub-feed-technical').textContent).toBe('stream connected (SSE)');
    act(() => { setTechnicalDetails(false); });
    expect(screen.queryByTestId('hub-feed-technical')).toBeNull();
  });

  it('says no list is empty, or unavailable, before it has been read', async () => {
    const agents = held(captured.agents);
    const msgs = held(captured.messages);
    const box = held(captured.handoffs);
    serve({ agents: agents.reply, messages: [msgs.reply], handoffs: [box.reply] });
    mount();
    await waitFor(() => expect(screen.getByText('Connecting…')).toBeTruthy());
    expect(screen.queryByText(QUIET)).toBeNull();
    expect(screen.queryByText(NOBODY)).toBeNull();
    expect(screen.queryByText(/^letterbox unavailable/)).toBeNull();
    expect(screen.queryByText('no work-orders filed')).toBeNull();
    await act(async () => { agents.letGo(); msgs.letGo(); box.letGo(); });
    await waitFor(() => expect(screen.getByText(QUIET)).toBeTruthy());
    expect(screen.getByText(NOBODY)).toBeTruthy();
    expect(screen.getByText('no work-orders filed')).toBeTruthy();
  });

  it('says each list it could not read with the route\'s reason', async () => {
    serve({ messages: [captured.messages_failed], handoffs: [captured.handoffs_failed] });
    mount();
    await waitFor(() => expect(screen.getByTestId('hub-messages-unread').textContent).toBe(
      `The message feed could not be read: Failed (HTTP 500): ${captured.messages_failed.body.detail} This is not a quiet bus.`));
    expect(screen.getByTestId('hub-handoffs-unread').textContent).toBe(
      `The letterbox could not be read: Failed (HTTP 500): ${captured.handoffs_failed.body.detail} No work-order is listed.`);
    expect(screen.queryByText(QUIET)).toBeNull();
    expect(screen.queryByText('no work-orders filed')).toBeNull();
  });

  it('posts what the person typed, says no live subscriber received it, and reads the bus again', async () => {
    const sent = serve();
    mount();
    await waitFor(() => expect(screen.getByText(QUIET)).toBeTruthy());
    fireEvent.change(screen.getByLabelText('hub message'), { target: { value: captured.post_ask.content } });
    fireEvent.click(screen.getByRole('button', { name: /Post/ }));
    await waitFor(() => expect(screen.getByText(/^Stored — no live subscribers received it/)).toBeTruthy());
    expect(sent.find(s => s.url === POST)!.body).toEqual(captured.post_ask);
    await waitFor(() => expect(screen.getByText(captured.post_ask.content)).toBeTruthy());
  });

  it('moves a work-order as asked, and says a refused move beside that work-order', async () => {
    const sent = serve({ moves: [captured.move_missing, captured.moved] });
    mount();
    await waitFor(() => expect(row()).toBeTruthy());
    expect(within(row()).getByText(HANDOFF.status)).toBeTruthy();
    fireEvent.click(within(row()).getByRole('button', { name: 'claim' }));
    await waitFor(() => expect(within(row()).getByTestId('hub-handoff-move-error').textContent).toBe(
      `Not moved: Failed (HTTP 404): ${captured.move_missing.body.detail}`));
    expect(sent.find(s => s.url === MOVE)!.body).toEqual({ status: 'in_progress' });
    fireEvent.click(within(row()).getByRole('button', { name: 'claim' }));
    await waitFor(() => expect(within(row()).getByText('in_progress')).toBeTruthy());
    expect(within(row()).queryByTestId('hub-handoff-move-error')).toBeNull();
    //  and the hub's note says who moved it: it said "claimed by an executor", and no executor is subscribed
    const moved = captured.handoffs_moved.body.handoffs[0];
    expect(moved.status_note).toBe('claimed by the operator of this single-user deployment');
    expect(within(row()).getByText(moved.status_note)).toBeTruthy();
    expect(row().textContent).not.toContain('executor');
  });
});
