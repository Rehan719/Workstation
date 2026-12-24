// W3314 (AP-15, P17.15; merged round G21) - the one AG-UI client, read against made-up runs.
//
// Each leg stubs fetch: the route's POST answers a run (AG-UI, with ids) or the pages' form; the run's GET .../events
// answers the resumed read from Last-Event-ID. Held: frames handed on once each (dedupe by id); a dropped connection
// resumed from the last id with the request never sent again; a frame that is not JSON, or an event family the client
// does not know, said as an error event, never dropped; a run's error said; the stop asks the server to stop the run;
// a gap's STATE_SNAPSHOT taken; and S-4's delta rules, each refused.
import { afterEach, describe, expect, it, vi } from 'vitest';

import {
  aguiPost, applyDelta, deltaRefusal, GONE, LOST, NOT_JSON, STREAM_HEADER, STREAM_VALUE, UNKNOWN_EVENT,
} from './agui';

const ROUTE = '/api/v1/intelligence/bdp';
const RID = 'run-0123456789abcdef0123456789abcdef';
const EVENTS = `/api/v1/agui/runs/${RID}/events`;

const ev = (id: number | null, e: object) => (id === null ? '' : `id: ${id}\n`) + `data: ${JSON.stringify(e)}\n\n`;
const started = (id = 1) => ev(id, { type: 'RUN_STARTED', threadId: 'thread-x', runId: RID });
const frame = (id: number, value: object) => ev(id, { type: 'CUSTOM', name: 'ws.frame', value });
const finished = (id: number) => ev(id, { type: 'RUN_FINISHED', threadId: 'thread-x', runId: RID, outcome: 'success' });

/** A body that sends `text` in two pieces, then ends (or, with `drop`, fails as a cut connection does). */
function body(text: string, drop = false, hold = false): ReadableStream<Uint8Array> {
  const bytes = new TextEncoder().encode(text);
  const cut = Math.floor(bytes.length / 2);
  const pieces = [bytes.slice(0, cut), bytes.slice(cut)];
  return new ReadableStream({
    pull(c) {
      const next = pieces.shift();
      if (next) { c.enqueue(next); return; }
      if (drop) c.error(new TypeError('network error'));
      else if (!hold) c.close();
      else return new Promise<void>(() => undefined);   // held open: a run still going
      return undefined;
    },
  });
}

type Call = { url: string; method: string; headers: Record<string, string> };

function serve(post: { text: string; drop?: boolean; hold?: boolean; agui?: boolean; status?: number },
               resumes: Array<{ text?: string; status?: number }> = []) {
  const calls: Call[] = [];
  vi.stubGlobal('fetch', vi.fn(async (url: string, init: RequestInit = {}) => {
    const headers = (init.headers ?? {}) as Record<string, string>;
    calls.push({ url, method: init.method ?? 'GET', headers });
    const signal = init.signal as AbortSignal | undefined;
    if (signal?.aborted) throw new DOMException('aborted', 'AbortError');
    if (url === ROUTE) {
      const st = post.status ?? 200;
      return {
        ok: st < 400, status: st, headers: new Headers(post.agui === false ? {} : { 'X-WS-AGUI': '1' }),
        body: body(post.text, post.drop, post.hold), json: async () => ({ detail: 'a made-up refusal' }),
      };
    }
    if (url === EVENTS) {
      const r = resumes.shift() ?? { status: 404 };
      const st = r.status ?? 200;
      return { ok: st < 400, status: st, headers: new Headers({ 'X-WS-AGUI': '1' }),
               body: r.text !== undefined ? body(r.text) : null, json: async () => ({ detail: 'no such run' }) };
    }
    return { ok: true, status: 200, headers: new Headers(), body: null, json: async () => ({}) };
  }));
  return calls;
}

function run(opts: Parameters<typeof aguiPost>[5] = {}) {
  const frames: unknown[] = [];
  const said: string[] = [];
  const problems: string[] = [];
  let done = 0;
  const p = aguiPost(ROUTE, { challenge: 'made up' }, f => frames.push(f), () => { done += 1; },
    e => said.push(e), { backoffMs: 1, backoffCapMs: 2, onProblem: e => problems.push(e), ...opts });
  return { p, frames, said, problems, done: () => done };
}

describe('the one AG-UI client', () => {
  afterEach(() => { vi.unstubAllGlobals(); });

  it('asks for AG-UI and hands each frame on once, then the run ends', async () => {
    const calls = serve({ text: started() + frame(2, { token: 'a' }) + frame(3, { token: 'b' }) + finished(4) });
    const r = run();
    await r.p;
    expect(calls[0].headers[STREAM_HEADER]).toBe(STREAM_VALUE);
    expect(r.frames).toEqual([{ token: 'a' }, { token: 'b' }]);
    expect(r.done()).toBe(1);
    expect(r.said).toEqual([]);
  });

  //  G86 (FU-2882): the route's text as TEXT_MESSAGE_*, its stages inside STEP_*
  const text = (id: number, type: string, m: string, delta?: string) =>
    ev(id, { type, messageId: m, ...(type === 'TEXT_MESSAGE_START' ? { role: 'assistant' } : {}), ...(delta ? { delta } : {}) });

  it('G86: text messages reach the page as its routes write text, the same text, across a drop once each', async () => {
    serve({ text: started() + text(2, 'TEXT_MESSAGE_START', 'm1') + text(3, 'TEXT_MESSAGE_CONTENT', 'm1', 'One\n'), drop: true },
          [{ text: text(3, 'TEXT_MESSAGE_CONTENT', 'm1', 'One\n') + text(4, 'TEXT_MESSAGE_CONTENT', 'm1', 'two.')
             + text(5, 'TEXT_MESSAGE_END', 'm1') + frame(6, { done: true }) + finished(7) }]);
    const got: Array<{ token?: string; content?: string; done?: boolean }> = [];
    const onDone = vi.fn(); const onError = vi.fn();
    await aguiPost<{ token?: string }>(ROUTE, {}, f => got.push(f), onDone, onError, { backoffMs: 1 });
    expect(got).toEqual([{ token: 'One\n', content: 'One\n', done: false }, { token: 'two.', content: 'two.', done: false },
                         { done: true }]);
    expect(onDone).toHaveBeenCalledTimes(1); expect(onError).not.toHaveBeenCalled();
  });

  it('G86: a stage\'s frame waits for its text (ws_text) and is handed on whole; a run that ends first hands on what came', async () => {
    const stage = { stage: 'complete', stage_key: 'problem' };
    serve({ text: started() + ev(2, { type: 'STEP_STARTED', stepName: 'problem' })
      + frame(3, { ...stage, content: { ws_text: 'm1' } }) + text(4, 'TEXT_MESSAGE_START', 'm1')
      + text(5, 'TEXT_MESSAGE_CONTENT', 'm1', 'First. ') + text(6, 'TEXT_MESSAGE_CONTENT', 'm1', 'Text.')
      + text(7, 'TEXT_MESSAGE_END', 'm1') + ev(8, { type: 'STEP_FINISHED', stepName: 'problem' })
      + frame(9, { ...stage, content: { ws_text: 'm2' } }) + text(10, 'TEXT_MESSAGE_START', 'm2')
      + text(11, 'TEXT_MESSAGE_CONTENT', 'm2', 'Half') + ev(12, { type: 'RUN_ERROR', message: 'stopped' }) });
    const got: object[] = []; const onError = vi.fn();
    await aguiPost<object>(ROUTE, {}, f => got.push(f), vi.fn(), onError);
    expect(got).toEqual([{ ...stage, content: 'First. Text.' }, { ...stage, content: 'Half' }]);
    expect(onError).toHaveBeenCalledWith('stopped');
  });

  it('a dropped connection resumes from the last id, the request never sent again, nothing handed on twice', async () => {
    const calls = serve({ text: started() + frame(2, { token: 'a' }), drop: true },
      [{ text: frame(2, { token: 'a' }) + frame(3, { token: 'b' }) + finished(4) }]);
    const r = run();
    await r.p;
    expect(calls.filter(c => c.url === ROUTE)).toHaveLength(1);
    const again = calls.filter(c => c.url === EVENTS);
    expect(again).toHaveLength(1);
    expect(again[0].method).toBe('GET');
    expect(again[0].headers['Last-Event-ID']).toBe('2');
    expect(r.frames).toEqual([{ token: 'a' }, { token: 'b' }]);
    expect(r.done()).toBe(1);
  });

  it('a read that ends before the run did is resumed too; a run no longer kept is said', async () => {
    serve({ text: started() + frame(2, { token: 'a' }) }, [{ status: 404 }]);
    const r = run();
    await r.p;
    expect(r.said).toEqual([GONE]);
    expect(r.done()).toBe(0);
  });

  it('a connection that never comes back is said, after the capped attempts', async () => {
    serve({ text: started(), drop: true }, [{ status: 503 }, { status: 503 }]);
    const r = run({ retries: 2 });
    await r.p;
    expect(r.said).toEqual([LOST]);
  });

  it('a frame that is not JSON is an error event, never dropped; the run goes on', async () => {
    serve({ text: started() + 'id: 2\ndata: {not json\n\n' + frame(3, { token: 'b' }) + finished(4) });
    const r = run();
    await r.p;
    expect(r.problems).toEqual([NOT_JSON]);
    expect(r.frames).toEqual([{ token: 'b' }]);
    expect(r.done()).toBe(1);
  });

  it('in the pages\' form too: a frame that is not JSON is said, [DONE] is not', async () => {
    serve({ text: 'data: {"token":"a"}\n\ndata: oops\n\ndata: [DONE]\n\n', agui: false });
    const r = run();
    await r.p;
    expect(r.frames).toEqual([{ token: 'a' }]);
    expect(r.problems).toEqual([NOT_JSON]);
    expect(r.done()).toBe(1);
  });

  it('an event family the client does not know is said, never dropped (a reasoning event among them)', async () => {
    serve({ text: started() + ev(2, { type: 'REASONING_START', messageId: 'm' }) + finished(3) });
    const r = run();
    await r.p;
    expect(r.problems).toHaveLength(1);
    expect(r.problems[0].startsWith(UNKNOWN_EVENT)).toBe(true);
  });

  it('a run\'s error is said, and the run is not called done', async () => {
    serve({ text: started() + ev(2, { type: 'RUN_ERROR', message: 'a made-up failure', code: 'failed' }) });
    const r = run();
    await r.p;
    expect(r.said).toEqual(['a made-up failure']);
    expect(r.done()).toBe(0);
  });

  it('a refusal is said by its status and reason', async () => {
    serve({ text: '', status: 422 });
    const r = run();
    await r.p;
    expect(r.said).toEqual(['Failed (HTTP 422): a made-up refusal']);
  });

  it('the stop ends the read and asks the server to stop the run; nothing more is said', async () => {
    const calls = serve({ text: started() + frame(2, { token: 'a' }), hold: true });
    const ctl = new AbortController();
    const r = run({ signal: ctl.signal });
    await vi.waitFor(() => expect(r.frames).toHaveLength(1));
    ctl.abort();
    await r.p;
    await vi.waitFor(() => expect(calls.some(c => c.url === `/api/v1/agui/runs/${RID}/stop` && c.method === 'POST')).toBe(true));
    expect(r.said).toEqual([]);
    expect(r.done()).toBe(0);
  });

  it('landing of G21: a stop pressed before the run was named still stops the run once RUN_STARTED names it', async () => {
    const calls = serve({ text: started() + frame(2, { token: 'a' }), hold: true });
    const ctl = new AbortController();
    const r = run({ signal: ctl.signal });
    ctl.abort();                                        // the request is in flight: no RUN_STARTED read yet
    await r.p;
    await vi.waitFor(() => expect(calls.some(c => c.url === `/api/v1/agui/runs/${RID}/stop` && c.method === 'POST')).toBe(true));
    expect(r.frames).toEqual([]);
    expect(r.said).toEqual([]);
    expect(r.done()).toBe(0);
  });

  it('landing of G21: a stop before the call sends nothing, and the pages\' form ends its read at once', async () => {
    const calls = serve({ text: started() + frame(2, { token: 'a' }), hold: true });
    const ctl = new AbortController();
    ctl.abort();
    const r = run({ signal: ctl.signal });
    await r.p;
    expect(calls).toEqual([]);
    vi.unstubAllGlobals();
    const calls2 = serve({ text: 'data: {"token":"a"}\n\n', hold: true, agui: false });
    const ctl2 = new AbortController();
    const r2 = run({ signal: ctl2.signal });
    await vi.waitFor(() => expect(r2.frames).toHaveLength(1));
    ctl2.abort();
    await r2.p;
    expect(calls2.map(c => c.method)).toEqual(['POST']);
    expect(r2.said).toEqual([]);
  });

  it('a gap\'s snapshot is taken and later deltas apply to it', async () => {
    const seen: unknown[] = [];
    serve({ text: started() + ev(null, { type: 'STATE_SNAPSHOT', snapshot: { stage: 1, ws_gap: true } })
      + ev(2, { type: 'STATE_DELTA', delta: [{ op: 'replace', path: '/stage', value: 2 }] }) + finished(3) });
    const r = run({ onEvent: e => seen.push(e.type) });
    await r.p;
    expect(seen).toEqual(['RUN_STARTED', 'STATE_SNAPSHOT', 'STATE_DELTA', 'RUN_FINISHED']);
    expect(r.problems).toEqual([]);
  });
});

describe('S-4: a state delta, by the server\'s own rules', () => {
  const state = { a: { b: [1, 2] }, c: 'x' };

  it('add, replace and remove apply to a copy', () => {
    const out = applyDelta(state, [{ op: 'add', path: '/a/b/-', value: 3 }, { op: 'replace', path: '/c', value: 'y' },
      { op: 'remove', path: '/a/b/0' }]);
    expect(out).toEqual({ a: { b: [2, 3] }, c: 'y' });
    expect(state).toEqual({ a: { b: [1, 2] }, c: 'x' });
  });

  it('move, copy and test are refused', () => {
    for (const op of ['move', 'copy', 'test']) {
      expect(deltaRefusal([{ op, path: '/c', from: '/a' }])).toMatch(/add, replace and remove only/);
    }
  });

  it('__proto__, constructor and prototype segments are refused, and nothing is polluted', () => {
    for (const seg of ['__proto__', 'constructor', 'prototype']) {
      expect(() => applyDelta(state, [{ op: 'add', path: `/${seg}/polluted`, value: true }])).toThrow(/never written/);
    }
    expect(({} as Record<string, unknown>).polluted).toBeUndefined();
  });

  it('over 200 operations, over 64 KB, deeper than 8 and outside the schema are refused', () => {
    expect(deltaRefusal(Array.from({ length: 201 }, () => ({ op: 'replace', path: '/c', value: 'y' })))).toMatch(/200/);
    expect(deltaRefusal([{ op: 'replace', path: '/c', value: 'x'.repeat(70000) }])).toMatch(/64 KB/);
    expect(deltaRefusal([{ op: 'add', path: '/a/b/c/d/e/f/g/h/i', value: 1 }])).toMatch(/8 deep/);
    let deep: unknown = 1;
    for (let i = 0; i < 9; i += 1) deep = { d: deep };
    expect(deltaRefusal([{ op: 'add', path: '/z', value: deep }])).toMatch(/8 deep/);
    expect(deltaRefusal([{ op: 'add', path: '/z', value: 1 }], ['a', 'c'])).toMatch(/schema/);
  });
});
