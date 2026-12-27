// FU-3771 - THE ONE TICK BOX AND THE REQUEST THAT CARRIES IT. The Owner's ruling of 27 December 2026: asked "Should text
// that people type go to an outside AI only when they tick that request as OK to send?", they said "Yes, tick each request".
// The real wrappers of lib/auth.ts are installed over a made-up network, so what is read here is what would be sent.
import { act, fireEvent, render, screen, waitFor } from '@testing-library/react';
import axios from 'axios';
import React from 'react';
import { afterEach, beforeAll, beforeEach, describe, expect, it, vi } from 'vitest';

import { installAuth } from '../lib/auth';
import { FROM_HEADER, SEND_HEADER, doorMatches, fromBox, setSendState } from '../lib/sendOutside';
import { NOT_KNOWN, NOT_TICKED_AFTER, SendOutside, TICK_NOT_USED } from './SendOutside';

type Call = { url: string; method: string; headers: Record<string, string> };
const calls: Call[] = [];
let answers: Array<{ status: number; body: unknown }> = [];
let outcome: unknown;

//  the made-up network under fetch, and under axios (its adapter)
const net = async (url: string, method: string, headers: Record<string, string>) => {
  if (url.startsWith('/api/v1/send-outside/requests/')) return { status: 200, body: outcome };
  calls.push({ url, method, headers });
  return answers.shift() ?? { status: 200, body: { ok: true } };
};
beforeAll(() => {
  window.fetch = (async (url: string, init?: RequestInit) => {
    const a = await net(url, init?.method ?? 'GET', { ...(init?.headers as Record<string, string>) });
    return new Response(JSON.stringify(a.body), { status: a.status });
  }) as typeof window.fetch;
  axios.defaults.adapter = async cfg => {
    const a = await net(String(cfg.url), String(cfg.method).toUpperCase(), { ...(cfg.headers as unknown as Record<string, string>) });
    const r = { data: a.body, status: a.status, statusText: '', headers: {}, config: cfg };
    if (a.status >= 400) throw Object.assign(new Error('refused'), { config: cfg, response: r, isAxiosError: true });
    return r;
  };
  installAuth();
});

const RUN = '/api/v1/projects/{project_id}/run';
const CHAT = '/api/v1/avatar/chat';
const on = (doors = [RUN, CHAT]) => setSendState({ possible: true, to: 'anthropic', doors: doors.map(d => `POST ${d}`) });
const box = (id = 'send-outside') => screen.queryByTestId(`${id}-box`) as HTMLInputElement | null;
const after = (id = 'send-outside') => screen.queryByTestId(`${id}-after`)?.textContent ?? '';
const run = () => act(async () => { await window.fetch('/api/v1/projects/p-1/run', { method: 'POST', body: '{}' }); });

describe('the one tick box', () => {
  beforeEach(() => {
    calls.length = 0; answers = [];
    outcome = { known: true, answered: true, sent_to: ['anthropic'], why: null };
  });
  afterEach(() => { act(() => setSendState(null)); });

  it('is not there when no send is possible, or when its request goes to a door that takes none', () => {
    const { rerender } = render(<SendOutside doors={[RUN]} />);
    expect(box()).toBeNull();
    act(() => on([CHAT]));
    expect(box()).toBeNull();
    act(() => on());
    expect(box()).not.toBeNull();
    rerender(<SendOutside doors={['/api/v1/care/care-plan']} />);
    expect(box()).toBeNull();
  });

  it('starts unticked and says what would leave, to whom, and that the platform answers without it', () => {
    on();
    render(<SendOutside doors={[RUN]} />);
    expect(box()?.checked).toBe(false);
    expect(screen.getByRole('checkbox', { name: 'OK to send this request to Anthropic, an AI service outside this platform' })).toBe(box());
    const said = screen.getByTestId('send-outside-said').textContent ?? '';
    for (const words of ['the platform answers this itself', 'goes to Anthropic', 'your saved profile', 'What you asked before is not sent, except as part of the work on this page',
      'other people\'s details']) expect(said).toContain(words);
  });

  it('goes with one request only, unticks as it goes, and says afterwards that it was sent', async () => {
    on();
    render(<SendOutside doors={[RUN]} />);
    fireEvent.click(box() as HTMLInputElement);
    await run();
    expect(calls[0].headers[SEND_HEADER]).toMatch(/^this-request [0-9a-f]{64}$/);
    expect(box()?.checked).toBe(false);
    await waitFor(() => expect(after()).toBe('That request was sent outside the platform, to Anthropic, because you ticked it.'), { timeout: 4000 });
    await run();
    expect(calls[1].headers[SEND_HEADER]).toBeUndefined();
    await waitFor(() => expect(after()).toBe(NOT_TICKED_AFTER));
  });

  it('says why nothing left though it was ticked, and says so when that cannot be read', async () => {
    on();
    outcome = { known: true, answered: true, sent_to: [], why: 'not sent: it names a child' };
    render(<SendOutside doors={[RUN]} />);
    fireEvent.click(box() as HTMLInputElement);
    await run();
    await waitFor(() => expect(after()).toBe('Nothing of that request left the platform, though you ticked it: it names a child or a children\'s stage of education, and children\'s data is not sent outside.'), { timeout: 4000 });
    outcome = null;
    fireEvent.click(box() as HTMLInputElement);
    vi.useFakeTimers();
    try { await run(); await act(async () => { await vi.advanceTimersByTimeAsync(60000); }); } finally { vi.useRealTimers(); }
    expect(after()).toBe(NOT_KNOWN);
  });

  it('is never taken by another route, a read, or a request of another form on the page', async () => {
    on();
    render(<><SendOutside doors={[CHAT]} testId="panel" name="panel" /><SendOutside doors={[CHAT]} testId="page" /></>);
    fireEvent.click(box('panel') as HTMLInputElement);
    await act(async () => {
      await window.fetch('/api/v1/avatar/chat');
      await axios.post('/api/v1/avatar/session', {});
      await axios.post(CHAT, {});
    });
    expect(calls.map(c => c.headers[SEND_HEADER])).toEqual([undefined, undefined, undefined]);
    expect(box('panel')?.checked).toBe(true);
    await act(async () => { await axios.post(CHAT, {}, { headers: fromBox('panel') }); });
    expect(calls[3].headers[SEND_HEADER]).toMatch(/^this-request /);
    expect(calls[3].headers[FROM_HEADER]).toBeUndefined();
    expect(box('panel')?.checked).toBe(false);
  });

  it('gives no tick at all when two boxes could be meant', async () => {
    on();
    render(<><SendOutside doors={[RUN]} testId="one" /><SendOutside doors={[RUN]} testId="two" /></>);
    fireEvent.click(box('one') as HTMLInputElement);
    await run();
    expect(calls[0].headers[SEND_HEADER]).toBeUndefined();
    expect(box('one')?.checked).toBe(false);
  });

  it('keeps the same mark when a busy platform makes the same request go again', async () => {
    on();
    render(<SendOutside doors={[RUN, CHAT]} />);
    vi.useFakeTimers();
    try {
      for (const send of [() => window.fetch('/api/v1/projects/p-1/run', { method: 'POST' }), () => axios.post(CHAT, {})]) {
        calls.length = 0;
        answers = [{ status: 503, body: { busy: true, retry_after_seconds: 1 } }];
        fireEvent.click(box() as HTMLInputElement);
        await act(async () => { const p = send(); await vi.advanceTimersByTimeAsync(5000); await p; });
        expect(calls).toHaveLength(2);
        expect(calls[0].headers[SEND_HEADER]).toMatch(/^this-request /);
        expect(calls[1].headers[SEND_HEADER]).toBe(calls[0].headers[SEND_HEADER]);
      }
    } finally { vi.useRealTimers(); }
  });

  it('says it in fewer words where there is little room, and still what leaves, to whom, and that it is answered without', () => {
    setSendState({ possible: true, to: 'anthropic', doors: ['POST /api/v1/avatar/chat'] });
    render(<SendOutside doors={['/api/v1/avatar/chat']} short />);
    const said = screen.getByTestId('send-outside-said').textContent ?? '';
    for (const w of ['answered here', 'nothing goes to Anthropic', 'saved profile', 'other people']) expect(said).toContain(w);
    fireEvent.click(screen.getByTestId('send-outside-box'));
    expect(screen.getByTestId('send-outside-said').textContent).toContain('this one message: it may be sent to Anthropic');
  });

  //  G181 review 2: what the box says is so
  it('names every company the request could reach, and a tick given for one is not a tick for another', () => {
    setSendState({ possible: true, to: 'anthropic', mayGoTo: ['anthropic', 'openai'], doors: [`POST ${RUN}`] });
    render(<SendOutside doors={[RUN]} />);
    expect(screen.getByRole('checkbox', { name: 'OK to send this request to Anthropic or OpenAI, AI services outside this platform' })).toBe(box());
    expect(screen.getByTestId('send-outside-said').textContent).toContain('goes to Anthropic or OpenAI');
    act(() => setSendState({ possible: true, to: 'anthropic', doors: [`POST ${RUN}`] }));
    fireEvent.click(box() as HTMLInputElement);
    expect(box()?.checked).toBe(true);
    act(() => setSendState({ possible: true, to: 'openai', doors: [`POST ${RUN}`] }));
    expect(box()?.checked).toBe(false);
  });

  it('says once ticked that the saved profile goes, and never that everything private is kept back', () => {
    on();
    const { rerender } = render(<SendOutside doors={[RUN]} />);
    const words = () => screen.getByTestId('send-outside-said').textContent ?? '';
    expect(words()).toContain('does not recognise them all');
    fireEvent.click(box() as HTMLInputElement);
    expect(words()).toContain('with your saved profile');
    expect(words()).toContain('does not recognise them all');
    rerender(<SendOutside doors={[RUN]} short />);
    expect(words()).toContain('with your saved profile');
    expect(words()).toContain('only where the platform recognises them');
    expect(words()).toContain('Bank details stay here even when ticked');
  });

  it('says what happens without the tick where the platform does not answer itself', () => {
    on();
    render(<SendOutside doors={[RUN]} without="nothing is composed" />);
    const said = screen.getByTestId('send-outside-said').textContent ?? '';
    expect(said).toContain('Not ticked: nothing is composed, and nothing you type here goes to Anthropic');
    expect(said).not.toContain('answers this itself');
  });

  it('does not say "not ticked" of a tick it could not use', async () => {
    on();
    render(<><SendOutside doors={[RUN]} testId="one" /><SendOutside doors={[RUN]} testId="two" /></>);
    fireEvent.click(box('one') as HTMLInputElement);
    await run();
    expect(screen.getByTestId('one-after').textContent).toBe(TICK_NOT_USED);
    expect(screen.getByTestId('two-after').textContent).toBe(NOT_TICKED_AFTER);
  });

  it('is heard: each box has its own description, and the place the outcome is said stands there before it', () => {
    on();
    render(<><SendOutside doors={[RUN]} /><SendOutside doors={[RUN]} /></>);
    const [a, b] = screen.getAllByRole('checkbox').map(x => x.getAttribute('aria-describedby') ?? '');
    expect(a).not.toBe(b);
    expect(document.getElementById(b)).toBe(screen.getAllByTestId('send-outside-said')[1]);
    //  display:none until it has words would keep it from a screen reader when they come
    for (const p of screen.getAllByRole('status')) expect(p.className).not.toMatch(/hidden/);
  });

  it('keeps nothing in the browser, and a box drawn again is unticked', () => {
    on();
    const first = render(<SendOutside doors={[RUN]} />);
    fireEvent.click(box() as HTMLInputElement);
    expect(JSON.stringify({ ...localStorage }) + JSON.stringify({ ...sessionStorage })).not.toMatch(/send|outside/i);
    first.unmount();
    render(<SendOutside doors={[RUN]} />);
    expect(box()?.checked).toBe(false);
  });

  it('knows a door by its template, and nothing longer or shorter', () => {
    expect(doorMatches(`POST ${RUN}`, '/api/v1/projects/p-1/run?x=1')).toBe(true);
    expect(doorMatches(`POST ${RUN}`, '/api/v1/projects/p-1/run/again')).toBe(false);
    expect(doorMatches(`POST ${RUN}`, '/api/v1/projects/p-1')).toBe(false);
  });
});
