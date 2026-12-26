// W1775 and W1776 (merged round M29: W1775, W1776; P5.17) — the studio's device features, held
// by hold H27, rendered against the studio's captured answers (QEPStudio.consent.fixture.json, made-up learner) with
// the hold's answer stood in: held, nothing of them is drawn and no worker is registered; open, "Keep the text for
// offline use" registers the worker at the click only, the learner's own record is kept encrypted under their opt-in,
// and "Remove the offline copy" deletes the cache, the record and the worker. The record's encryption is driven on a
// stand-in IndexedDB: nothing of it is kept in the clear, and it is read back only for the account it was kept for.
// Capture (W1769): QEPStudio.consent.fixture.json - captured again by g168_capture.py; how it was first captured: W1729
// (merged round M14): QEPStudio.consent.fixture.json captured from the app's own routes on the built tree, as W1073
// and W1723 captured the studio's (usage: w1729_capture_consent.py TREE OUT). Its script (w1729_capture_consent.py)
// is not kept in the tree: it imports the Quran content provider's module, which only the religious-domain API may
// import (test_w1724's census of its uses).
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import studio from '../QEPStudio.consent.fixture.json';
import { QEPStudio } from '../QEPStudio';
import { NO_ANSWER_SAID, OFFLINE_PACK_CACHE, OFFLINE_RECORD_DB, keepOwnRecord, keptForThisSignIn, otherSignInSaid, queueOwnProgress,
  readOwnRecord, replayOwnProgress } from '../../lib/offlinePack';

vi.mock('../HifzPractice', () => ({ HifzPractice: () => <p>memorisation practice stand-in</p> }));

type Answer = { status: number; body: unknown };
const UID = studio.uid;
const OPEN = { status: 200, body: { hold: 'H27', open: true, said: 'Review access: not released to the public',
  hear_yourself_said: 'the hear-yourself sentence of this test', offline_said: 'the offline sentence of this test' } };
const MY_TOKEN = 'w1776-learner-a';
const HELD_ANSWER = { status: 200, body: { hold: 'H27', open: false, said: 'held in this test' } };

const token = (uid: string) => `x.${btoa(JSON.stringify({ uid, exp: 4102444800 })).replace(/=+$/, '')}.y`;

function standInIdb() {
  const dbs = new Map<string, Map<string, unknown>>();
  const later = (fn: () => unknown) => {
    const r: Record<string, any> = {};
    setTimeout(() => { try { r.result = fn(); r.onsuccess?.(); } catch (e) { r.error = e; r.onerror?.(); } }, 0);
    return r;
  };
  const api = {
    open: vi.fn((name: string) => {
      const r: Record<string, any> = {};
      setTimeout(() => {
        const fresh = !dbs.has(name);
        if (fresh) dbs.set(name, new Map());
        const store = dbs.get(name)!;
        r.result = {
          createObjectStore: () => undefined, close: () => undefined,
          transaction: () => ({ objectStore: () => ({
            get: (k: string) => later(() => store.get(k)),
            put: (v: unknown, k: string) => later(() => { store.set(k, v); return k; }),
            delete: (k: string) => later(() => { store.delete(k); }),      // G81 - the queue, and the record alone
          }) }),
        };
        if (fresh) r.onupgradeneeded?.();
        r.onsuccess?.();
      }, 0);
      return r;
    }),
    deleteDatabase: vi.fn((name: string) => later(() => { dbs.delete(name); })),
  };
  vi.stubGlobal('indexedDB', api);
  return { dbs, api };
}

function standInWorker() {
  let reg: { active: { scriptURL: string }; unregister: ReturnType<typeof vi.fn> } | undefined;
  const sw = {
    getRegistration: vi.fn(async () => reg),
    register: vi.fn(async () => { reg = { active: { scriptURL: 'http://localhost/sw.js' }, unregister: vi.fn(async () => true) }; return reg; }),
    reg: () => reg,
  };
  Object.defineProperty(navigator, 'serviceWorker', { configurable: true, value: sw });
  const store = { delete: vi.fn(async () => true), open: vi.fn(async () => ({})) };
  vi.stubGlobal('caches', store);
  return { sw, store };
}

function serve(hold: Answer) {
  const fixed: Record<string, Answer> = {
    '/api/v1/auth/me': studio.me,
    '/api/v1/qep/suwar': studio.suwar,
    '/api/v1/qep/status': studio.status,
    '/api/v1/qep/translation/status': studio.translation_status,
    '/api/v1/qep/consent': { status: 200, body: { needed: true, ...(studio.opted_in.body as object) } },
    [`/api/v1/qep/hifz/progress/${UID}`]: studio.progress,
    [`/api/v1/qep/gamification/${UID}`]: studio.gamification,
    '/api/v1/qep/ayah/1/2': studio.ayah_1_2,
    '/api/v1/qep/device-features': hold,
  };
  const calls: string[] = [];
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
    calls.push(`${(init?.method ?? 'GET').toUpperCase()} ${url}`);
    const a = fixed[url] ?? { status: 404, body: { detail: `not served here: ${url}` } };
    return { ok: a.status < 400, status: a.status, statusText: '', json: async () => a.body } as unknown as Response;
  }));
  return calls;
}

afterEach(() => { vi.unstubAllGlobals(); localStorage.clear(); });

describe('W1775, W1776: the device features on the studio, held by H27', () => {
  it('held: nothing of them is drawn, no worker is registered and no recorder is offered', async () => {
    standInIdb();
    const { sw } = standInWorker();
    serve(HELD_ANSWER);
    render(<QEPStudio />);
    await waitFor(() => expect(screen.getByRole('button', { name: '1:2' })).toBeTruthy());
    fireEvent.click(screen.getByRole('button', { name: '1:2' }));
    await waitFor(() => expect(screen.getByRole('button', { name: 'Listen to a reference recitation' })).toBeTruthy());
    expect(screen.queryByTestId('qep-offline')).toBeNull();
    expect(screen.queryByTestId('hear-yourself')).toBeNull();
    expect(sw.register).not.toHaveBeenCalled();
  });

  it('open: the recorder beside the player, the worker registered at the click only, removed whole', async () => {
    localStorage.setItem('workstation_token', token('w1776-learner-a'));
    const idb = standInIdb();
    const { sw, store } = standInWorker();
    serve(OPEN);
    render(<QEPStudio />);
    await waitFor(() => expect(screen.getByTestId('qep-offline-said').textContent).toBe('the offline sentence of this test'));
    expect(sw.register).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole('button', { name: '1:2' }));
    await waitFor(() => expect(screen.getByTestId('hear-yourself-said').textContent).toBe('the hear-yourself sentence of this test'));
    expect(navigator.serviceWorker.register).not.toHaveBeenCalled();
    fireEvent.click(screen.getByTestId('qep-offline-keep'));
    await waitFor(() => expect(screen.getByTestId('qep-offline-remove')).toBeTruthy());
    expect(sw.register).toHaveBeenCalledTimes(1);
    expect(sw.register).toHaveBeenCalledWith('/sw.js', { scope: '/' });
    expect(store.open).toHaveBeenCalledWith(OFFLINE_PACK_CACHE);   // review 1: the copy made at the click, kept again after a Remove
    //  the opt-in stands in the fixture: the learner's own record is kept, sealed
    await waitFor(() => expect(idb.dbs.get(OFFLINE_RECORD_DB)?.get('record')).toBeTruthy());
    const kept = idb.dbs.get(OFFLINE_RECORD_DB)!.get('record') as Record<string, unknown>;
    //  CHANGED ON PURPOSE (round G81, FU-2126): the uid and the opt-in are inside the sealed bytes, not beside them
    expect(Object.keys(kept).sort()).toEqual(['account', 'iv', 'sealed']);
    fireEvent.click(screen.getByTestId('qep-offline-remove'));
    await waitFor(() => expect(screen.getByTestId('qep-offline-keep')).toBeTruthy());
    expect(store.delete).toHaveBeenCalledWith(OFFLINE_PACK_CACHE);
    expect(sw.reg()!.unregister).toHaveBeenCalled();
    await waitFor(() => expect(idb.dbs.has(OFFLINE_RECORD_DB)).toBe(false));
    //  G168 (FU-3445)
    await waitFor(() => expect(screen.getByTestId('qep-offline-message').textContent).toBe('The offline copy was removed from this device.'));
  });
});

describe('W1776: the learner\'s own record, encrypted on the device', () => {
  it('keeps nothing in the clear, reads back for the same account only, and removes another account\'s copy', async () => {
    const idb = standInIdb();
    localStorage.setItem('workstation_token', token('w1776-learner-a'));
    const record = { due_refs: ['1:2'], note: 'w1776-made-up-schedule' };
    await keepOwnRecord('w1776a', record);
    const kept = idb.dbs.get(OFFLINE_RECORD_DB)!.get('record') as { sealed: ArrayBuffer };
    const bytes = new TextDecoder().decode(new Uint8Array(kept.sealed));
    expect(bytes).not.toContain('w1776-made-up-schedule');
    expect(JSON.stringify(kept)).not.toContain('w1776-made-up-schedule');
    const key = idb.dbs.get(OFFLINE_RECORD_DB)!.get('key') as CryptoKey;
    expect(key.extractable).toBe(false);
    expect((await readOwnRecord('w1776a'))?.record).toEqual(record);
    expect(await readOwnRecord('w1776-someone-else')).toBeNull();
    expect(idb.dbs.has(OFFLINE_RECORD_DB)).toBe(false);
    await keepOwnRecord('w1776a', record);
    localStorage.setItem('workstation_token', token('w1776-learner-b'));
    expect(await readOwnRecord('w1776a')).toBeNull();
    expect(idb.dbs.has(OFFLINE_RECORD_DB)).toBe(false);
  });

  //  review 2 - the browser cleared the key and kept the record, or holds another key: nothing of the record is shown,
  //  no key is made to read it, and the record is removed
  it('removes a record whose key is gone or is not the one it was sealed with, and shows nothing of it', async () => {
    const idb = standInIdb();
    localStorage.setItem('workstation_token', token('w1776-learner-a'));
    const record = { due_refs: ['1:2'], note: 'w1776-made-up-schedule' };
    await keepOwnRecord('w1776a', record);
    idb.dbs.get(OFFLINE_RECORD_DB)!.delete('key');
    expect(await readOwnRecord('w1776a')).toBeNull();
    expect(idb.dbs.has(OFFLINE_RECORD_DB)).toBe(false);
    await keepOwnRecord('w1776a', record);
    const other = await crypto.subtle.generateKey({ name: 'AES-GCM', length: 256 }, false, ['encrypt', 'decrypt']);
    idb.dbs.get(OFFLINE_RECORD_DB)!.set('key', other);
    expect(await readOwnRecord('w1776a')).toBeNull();
    expect(idb.dbs.has(OFFLINE_RECORD_DB)).toBe(false);
  });
});

//  G81 (FU-2126) - a stand-in network that goes away and comes back: a review and a trouble spot marked offline are kept
//  sealed, sent once each when it is back, and the server's own answer to each is shown; H27's last open answer draws
//  the offer offline for the same sign-in only, and for a day at most
describe('G81: changes made offline, and the offer drawn offline', () => {
  const online = (v: boolean) => Object.defineProperty(navigator, 'onLine', { configurable: true, value: v });
  afterEach(() => online(true));

  /** serve(), with a network that can go away, and the replay route answering each change in its own words. */
  function network() {
    const calls = serve(OPEN);
    const there = globalThis.fetch;
    const net = { up: true, sent: [] as { url: string; body: any }[], calls };
    vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
      if (!net.up) throw new TypeError('the stand-in network is away');
      if (url === '/api/v1/qep/offline/replay') {
        const body = JSON.parse(String(init?.body));
        net.sent.push({ url, body });
        const a = body.kind === 'trouble_spot' ? { status: 409, body: { detail: 'the spot is refused in this test' } }
          : { status: 200, body: { applied: true, said: 'your review is recorded, as this test says' } };
        return { ok: a.status < 400, status: a.status, statusText: '', json: async () => a.body } as unknown as Response;
      }
      return there(url, init);
    }));
    return net;
  }

  it('keeps a review and a trouble spot, sends each once when the network is back, and shows the answer to each', async () => {
    localStorage.setItem('workstation_token', token(MY_TOKEN));
    const idb = standInIdb();
    standInWorker();
    const net = network();
    render(<QEPStudio />);
    await waitFor(() => expect(screen.getByTestId('qep-offline-keep')).toBeTruthy());
    fireEvent.click(screen.getByTestId('qep-offline-keep'));
    await waitFor(() => expect(idb.dbs.get(OFFLINE_RECORD_DB)?.get('record')).toBeTruthy());
    fireEvent.click(screen.getByRole('button', { name: '1:2' }));
    const quality = await waitFor(() => screen.getByRole('button', { name: '4' }));
    net.up = false;
    online(false);
    fireEvent.click(quality);
    await waitFor(() => expect(screen.getByText(/the review of 1:2 is kept on this device/)).toBeTruthy());
    fireEvent.click(screen.getByRole('button', { name: /Make cards for this spot/ }));
    await waitFor(() => expect(screen.getByText(/the trouble spot 1:1-5 is kept on this device/)).toBeTruthy());
    const queue = idb.dbs.get(OFFLINE_RECORD_DB)!.get('queue') as { sealed: ArrayBuffer };
    expect(new TextDecoder().decode(new Uint8Array(queue.sealed))).not.toContain('ayah_ref');
    expect(net.sent).toEqual([]);
    net.up = true;
    online(true);
    fireEvent(window, new Event('online'));
    await waitFor(() => expect(screen.getAllByTestId('qep-queue-answer').map(x => x.textContent)).toEqual([
      'the review of 1:2: your review is recorded, as this test says',
      'the trouble spot 1:1-5: Failed (HTTP 409): the spot is refused in this test']));
    expect(net.sent.map(x => [x.body.kind, x.body.uid])).toEqual([['hifz_review', UID], ['trouble_spot', UID]]);
    fireEvent(window, new Event('online'));
    await new Promise(r => setTimeout(r, 50));
    expect(net.sent).toHaveLength(2);                                        // each once
    //  G168 (FU-3445)
    await waitFor(() => expect(screen.getByTestId('qep-queue-said').textContent).toBe('1 change(s) made offline were checked again and recorded; 1 answer(s) say a change was not recorded.'));
  });

  it('never sends a change under another sign-in, waits when signed out, and keeps the rest when the network goes', async () => {
    const idb = standInIdb();
    standInWorker();
    vi.stubGlobal('caches', { delete: vi.fn(), open: vi.fn(), has: vi.fn(async () => true) });
    localStorage.setItem('workstation_token', token(MY_TOKEN));
    await navigator.serviceWorker.register('/sw.js', { scope: '/' });
    const change = (n: number) => ({ kind: 'hifz_review' as const, uid: 'a', ayah_ref: `1:${n}`, quality: 4, made_at: '2026-12-24T00:00:00Z' });
    await queueOwnProgress('a', change(1));
    await queueOwnProgress('a', change(2));
    const send = vi.fn(async () => { throw new TypeError('gone'); });
    const first = await replayOwnProgress('a', send);
    expect([send.mock.calls.length, first.waiting, first.answers[0].said]).toEqual([1, 1, NO_ANSWER_SAID]);
    localStorage.removeItem('workstation_token');
    expect((await replayOwnProgress('local', send)).waiting).toBe(1);
    localStorage.setItem('workstation_token', token('w1776-learner-b'));
    const other = await replayOwnProgress('b', send);
    expect([send.mock.calls.length, other.applied, other.answers[0].said]).toEqual([1, 0, otherSignInSaid(1)]);
    expect(idb.dbs.get(OFFLINE_RECORD_DB)?.get('queue')).toBeUndefined();
  });

  it('draws the offer offline for the same sign-in only, for a day, and a failed whoami does not remove the record', async () => {
    localStorage.setItem('workstation_token', token(MY_TOKEN));
    const idb = standInIdb();
    const { sw } = standInWorker();
    await sw.register();
    await keepOwnRecord(UID, studio.progress.body, OPEN.body as never);
    vi.stubGlobal('fetch', vi.fn(async () => { throw new TypeError('the stand-in network is away'); }));
    online(false);
    render(<QEPStudio />);
    await waitFor(() => expect(screen.getByTestId('qep-offline-said').textContent).toBe('the offline sentence of this test'));
    expect(idb.dbs.get(OFFLINE_RECORD_DB)?.get('record')).toBeTruthy();
    expect((await keptForThisSignIn())?.open?.open).toBe(true);
    vi.setSystemTime(Date.now() + 25 * 3600_000);
    expect((await keptForThisSignIn())?.open).toBeNull();                    // lapsed; the record itself stays
    vi.useRealTimers();
    localStorage.setItem('workstation_token', token('w1776-learner-b'));
    expect(await keptForThisSignIn()).toBeNull();
  });
});
