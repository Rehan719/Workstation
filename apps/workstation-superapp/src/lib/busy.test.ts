// G155 review 2 (FU-3436) - the platform's "busy" answer (agentic_core/overload.py) is tried again after the wait it names,
// through fetch and through axios, a read and a change alike; one still busy is handed to the page with its sentence, and
// any other 503 is never sent again. The server is one made-up function.
import type { InternalAxiosRequestConfig } from 'axios';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { errorMessage } from './api';

const BUSY = { detail: 'The platform is busy, so this request was not started.', busy: true, retry_after_seconds: 10 };
const HELD = { detail: 'held: made up' };

async function installed(answers: { status: number; body: unknown }[]) {
  const seen: { url: string; method: string; body: unknown }[] = [];
  const next = (url: string, method: string, body: unknown) => {
    seen.push({ url, method, body });
    return answers[Math.min(seen.length, answers.length) - 1];
  };
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
    const a = next(url, init?.method ?? 'GET', init?.body);
    return new Response(JSON.stringify(a.body), { status: a.status });
  }));
  vi.resetModules();
  const axios = (await import('axios')).default;
  const { AxiosError } = await import('axios');
  axios.defaults.adapter = async (config: InternalAxiosRequestConfig) => {
    const a = next(String(config.url), String(config.method).toUpperCase(), config.data);
    const response = { data: a.body, status: a.status, statusText: '', headers: {}, config };
    if (a.status >= 400) throw new AxiosError('refused', 'ERR', config, null, response);
    return response;
  };
  (await import('./auth')).installAuth();
  return { seen, axios };
}

beforeEach(() => { vi.useFakeTimers(); });
afterEach(() => { vi.useRealTimers(); vi.unstubAllGlobals(); });

describe('the busy answer', () => {
  it('a read and a change through fetch are sent again after the wait, and the page sees only the answer', async () => {
    for (const init of [undefined, { method: 'POST', body: '{"a":1}' }]) {
      const { seen } = await installed([{ status: 503, body: BUSY }, { status: 200, body: { read: 1 } }]);
      const got = window.fetch('/api/v1/g155-made-up', init);
      await vi.advanceTimersByTimeAsync(9_000);
      expect(seen).toHaveLength(1);
      await vi.advanceTimersByTimeAsync(4_000);
      const r = await got;
      expect([r.status, await r.json()]).toEqual([200, { read: 1 }]);
      expect(seen).toHaveLength(2);
      expect(seen[1]).toEqual(seen[0]);
    }
  });

  it('the same through axios, and one still busy after two more tries says the sentence', async () => {
    const once = await installed([{ status: 503, body: BUSY }, { status: 200, body: { kept: 1 } }]);
    const got = once.axios.post('/api/v1/g155-made-up', { a: 1 });
    await vi.advanceTimersByTimeAsync(13_000);
    expect((await got).data).toEqual({ kept: 1 });
    expect(once.seen[1]).toEqual(once.seen[0]);
    const always = await installed([{ status: 503, body: BUSY }]);
    const refused = always.axios.get('/api/v1/g155-made-up').then(() => 'answered', errorMessage);
    const plain = window.fetch('/api/v1/g155-other');
    await vi.advanceTimersByTimeAsync(60_000);
    expect(await refused).toContain('The platform is busy, so this request was not started.');
    const r = await plain;
    expect(r.status).toBe(503);
    expect((await r.json()).busy).toBe(true);
    expect(always.seen).toHaveLength(6);
  });

  it('any other 503 is handed over at once, and a call the page gave up is not sent again', async () => {
    const held = await installed([{ status: 503, body: HELD }]);
    expect((await window.fetch('/api/v1/g155-made-up')).status).toBe(503);
    await expect(held.axios.get('/api/v1/g155-made-up')).rejects.toBeTruthy();
    expect(held.seen).toHaveLength(2);
    const { seen } = await installed([{ status: 503, body: BUSY }]);
    const stop = new AbortController();
    const got = window.fetch('/api/v1/g155-made-up', { signal: stop.signal });
    stop.abort();
    await vi.advanceTimersByTimeAsync(20_000);
    await got;
    expect(seen).toHaveLength(1);
  });
});
