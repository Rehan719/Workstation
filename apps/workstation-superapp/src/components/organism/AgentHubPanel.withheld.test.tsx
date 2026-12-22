// M17 (W1752; FU-2042, FU-2038) — the Agent Collaboration Hub with sign-in on, rendered against the hub routes' own
// answers to a second person.
//
// With sign-in on a person is listed their own hub records only (W1694), and since W1703 a post's count is of the
// streams their own account opened (delivered_basis says so). The panel said an empty list as nothing being there
// ("none — no external agent session has registered", "no messages — the bus is real, and currently quiet", "no
// work-orders filed") over a hub holding another person's records, and a count of 0 as "no live subscribers received
// it". This mounts the real panel against what the routes answered the second of two made-up people on one store
// (AgentHubPanel.withheld.fixture.json, captured by w1751_capture.py: the first person posted a message and filed a
// work-order; no token kept): each empty list is said in the listing's own words, and the count in delivered_basis's.
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from './AgentHubPanel.withheld.fixture.json';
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

type Answer = { status: number; body: unknown };
const AGENTS = '/api/v1/hub/agents';
const MESSAGES = '/api/v1/hub/messages?limit=30';
const HANDOFFS = '/api/v1/hub/handoffs?limit=20';
const POST = '/api/v1/hub/message';

class Stream {
  onopen: (() => void) | null = null;
  onerror: (() => void) | null = null;
  onmessage: ((e: { data: string }) => void) | null = null;
  constructor(public url: string) { }
  close() { /* nothing is open */ }
}

function serve() {
  const msgs: Answer[] = [captured.messages, captured.messages_after];
  vi.stubGlobal('EventSource', Stream);
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
    const method = init?.method ?? 'GET';
    const a: Answer = method === 'GET' && url === AGENTS ? captured.agents
      : method === 'GET' && url === MESSAGES ? (msgs.length > 1 ? msgs.shift()! : msgs[0])
      : method === 'GET' && url === HANDOFFS ? captured.handoffs
      : method === 'POST' && url === POST ? captured.posted
      : { status: 404, body: { detail: `not served here: ${method} ${url}` } };
    return { ok: a.status < 400, status: a.status, statusText: '', json: async () => a.body } as unknown as Response;
  }));
}

describe('AgentHubPanel with sign-in on, rendered against the answers a second person is given', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('says each empty list as the reader\'s own, in the listing\'s words, never as nothing being there', async () => {
    serve();
    render(<AgentHubPanel />);
    const box = captured.handoffs.body as { work_orders_basis: string; messages_basis: string };
    await waitFor(() => expect(screen.getByTestId('hub-handoffs-withheld').textContent).toBe(
      `no work-orders of yours are listed — ${box.work_orders_basis}`));
    await waitFor(() => expect(screen.getByTestId('hub-messages-withheld').textContent).toBe(
      `no messages of yours are listed — ${box.messages_basis}`));
    await waitFor(() => expect(screen.getByTestId('hub-registered-withheld').textContent).toBe(
      `none of yours is listed — ${(captured.agents.body as { registrations_basis: string }).registrations_basis}`));
    expect(screen.queryByText('no work-orders filed')).toBeNull();
    expect(screen.queryByText('no messages — the bus is real, and currently quiet')).toBeNull();
    expect(screen.queryByText('none — no external agent session has registered on the hub')).toBeNull();
  });

  it('says a post\'s count as the streams the answer counted, in delivered_basis\'s words', async () => {
    serve();
    render(<AgentHubPanel />);
    await waitFor(() => expect(screen.getByTestId('hub-messages-withheld')).toBeTruthy());
    fireEvent.change(screen.getByLabelText('hub message'), { target: { value: captured.post_ask.content } });
    fireEvent.click(screen.getByRole('button', { name: /Post/ }));
    const basis = (captured.posted.body as { delivered_basis: string }).delivered_basis;
    expect((captured.posted.body as { delivered_to_live_subscribers: number }).delivered_to_live_subscribers).toBe(0);
    await waitFor(() => expect(screen.getByText(
      `Stored — none of the streams counted received it; counted as ${basis}.`)).toBeTruthy());
    expect(screen.queryByText(/no live subscribers received it/)).toBeNull();
  });
});
