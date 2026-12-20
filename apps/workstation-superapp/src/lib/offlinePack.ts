import { accountOf } from './sameSignIn';
import { getToken } from './auth';
import { errorMessage } from './api';   // G58 (FU-2879) - a refused queued change said in the server's words

//  W1776 (merged round M29; P5.17, the restart's later item e) - THE QURAN PLATFORM'S OFFLINE COPY.
//  Two things only, each kept on this device after the learner's own click:
//  1. THE TEXT. public/sw.js, the service worker, is registered here, at "Keep the text for offline use" on the Quran
//     platform's studio, and nowhere else in the app. It keeps the answers of the three text routes for the editions
//     whose register row (docs/SOURCES.json, tanzil-text-licence) permits keeping verbatim copies, each answer as the
//     server gave it, with its credit and the Tanzil copyright notice, unchanged; and the app's own code, so the page
//     opens. No translation, no audio, no other route's answer.
//  2. THE LEARNER'S OWN RECORD, only once their religious-data opt-in stands (W1729): the schedule and cards the
//     progress route answered for the account signed in, encrypted on this device (AES-GCM, with a key this browser
//     made and cannot export), in IndexedDB, read back only for that same account, read-only.
//  3. CHANGED ON PURPOSE (merged round G58, FU-2879; the Owner's standing ruling recorded by G47 review 2): THE OFFLINE
//     QUEUE OF THE LEARNER'S OWN PROGRESS FACTS. W1776 queued no change made offline. Now a review of an ayah (the one
//     kind in QUEUED_KINDS: the learner's own progress fact, an adult's own or a child's on its guardian's device) made
//     while offline, with the offline copy kept, is queued here, encrypted like the record, for the account and uid
//     signed in; nothing else is ever queued. On reconnect each is sent to POST /api/v1/qep/offline/replay, which
//     applies it only after the server checks sign-in, consent and holds again, and refuses it otherwise; either way it
//     leaves the queue, and the learner is told. A change queued for another account is never sent: it is dropped.
//  "Remove the offline copy" deletes both and unregisters the worker. Nothing here is sent to anyone.
export const OFFLINE_PACK_CACHE = 'qep-offline-pack-v1';         // the worker's cache (public/sw.js names the same)
export const OFFLINE_RECORD_DB = 'qep-offline-record-v1';        // IndexedDB: the device key and the encrypted record
export const OFFLINE_WORKER = '/sw.js';
const STORE = 'kept';

export interface KeptRecord<T = unknown> { record: T; kept_at: string }

export function offlineSupported(): boolean {
  return typeof navigator !== 'undefined' && !!navigator.serviceWorker && typeof caches !== 'undefined';
}

/** Whether the offline copy of the text is kept on this device now (its worker is registered). */
export async function offlineKept(): Promise<boolean> {
  if (!offlineSupported()) return false;
  const reg = await navigator.serviceWorker.getRegistration('/');
  return !!reg && !!(reg.active || reg.installing || reg.waiting) && String((reg.active || reg.installing || reg.waiting)?.scriptURL ?? '').endsWith(OFFLINE_WORKER);
}

/** At the learner's click only: register the worker that keeps the licensed text. */
export async function keepForOffline(): Promise<void> {
  if (!offlineSupported()) throw new Error('This browser cannot keep an offline copy (no service worker or cache).');
  await navigator.serviceWorker.register(OFFLINE_WORKER, { scope: '/' });
  //  review 1: the copy is made here too, so keeping it again after a Remove (the same worker, not installed again)
  //  keeps the text: the worker keeps an answer only while this cache exists
  if (typeof caches !== 'undefined') await caches.open(OFFLINE_PACK_CACHE);
}

/** "Remove the offline copy": the text's cache, the encrypted record and its key, and the worker, all removed. */
export async function removeOfflineCopy(): Promise<{ cache: boolean; record: boolean; worker: boolean }> {
  const cache = typeof caches !== 'undefined' ? await caches.delete(OFFLINE_PACK_CACHE) : false;
  const record = await forgetOwnRecord();
  let worker = false;
  if (typeof navigator !== 'undefined' && navigator.serviceWorker) {
    const reg = await navigator.serviceWorker.getRegistration('/');
    worker = reg ? await reg.unregister() : false;
  }
  return { cache, record, worker };
}

//  ── the learner's own record, encrypted ──
function db(): Promise<IDBDatabase> {
  return new Promise((resolve, reject) => {
    const req = indexedDB.open(OFFLINE_RECORD_DB, 1);
    req.onupgradeneeded = () => { req.result.createObjectStore(STORE); };
    req.onsuccess = () => resolve(req.result);
    req.onerror = () => reject(req.error ?? new Error('the offline record store could not be opened'));
  });
}
function idb<T>(mode: IDBTransactionMode, run: (s: IDBObjectStore) => IDBRequest): Promise<T> {
  return db().then(d => new Promise<T>((resolve, reject) => {
    const req = run(d.transaction(STORE, mode).objectStore(STORE));
    req.onsuccess = () => { resolve(req.result as T); d.close(); };
    req.onerror = () => { reject(req.error ?? new Error('the offline record store could not be read')); d.close(); };
  }));
}
async function deviceKey(): Promise<CryptoKey> {
  const had = await idb<CryptoKey | undefined>('readonly', s => s.get('key'));
  if (had) return had;
  //  made here, never exportable: the encrypted record can be read back only by this browser's own scripts
  const k = await crypto.subtle.generateKey({ name: 'AES-GCM', length: 256 }, false, ['encrypt', 'decrypt']);
  await idb('readwrite', s => s.put(k, 'key'));
  return k;
}
/** The account the token held now was issued to: 'local' with sign-in off (no token), null when it cannot be read. */
export function accountNow(): string | null {
  let t: string | null;
  try { t = getToken(); } catch { return null; }
  if (!t) return 'local';
  return accountOf(t);
}

/** Keep the learner's own record for offline reading: only theirs, only encrypted, only for the account signed in. */
export async function keepOwnRecord(uid: string, record: unknown): Promise<void> {
  const account = accountNow();
  if (account === null) throw new Error('the account signed in cannot be read, so no record is kept for it');
  const key = await deviceKey();
  const iv = crypto.getRandomValues(new Uint8Array(12));
  const plain = new TextEncoder().encode(JSON.stringify({ record, kept_at: new Date().toISOString() }));
  const sealed = await crypto.subtle.encrypt({ name: 'AES-GCM', iv }, key, plain);
  await idb('readwrite', s => s.put({ uid, account, iv, sealed }, 'record'));
}

/** The kept record, if it is this uid's and was kept for the account signed in now; anyone else's is removed. */
export async function readOwnRecord<T = unknown>(uid: string): Promise<KeptRecord<T> | null> {
  const kept = await idb<{ uid: string; account: string; iv: Uint8Array<ArrayBuffer>; sealed: ArrayBuffer } | undefined>('readonly', s => s.get('record'));
  if (!kept) return null;
  const now = accountNow();
  if (now === null || kept.uid !== uid || kept.account !== now) {
    await forgetOwnRecord();                 // kept for another account: it is never shown, and it is removed
    return null;
  }
  //  review 2: the key is read, never made, here: a record whose key the browser no longer holds (cleared, or made
  //  again), or that does not open whole under it, is removed and nothing of it is shown; AES-GCM opens all or nothing
  let opened: KeptRecord<T> | null = null;
  try {
    const key = await idb<CryptoKey | undefined>('readonly', s => s.get('key'));
    const got = key ? JSON.parse(new TextDecoder().decode(await crypto.subtle.decrypt({ name: 'AES-GCM', iv: kept.iv }, key, kept.sealed))) : null;
    if (got && typeof got === 'object' && typeof got.kept_at === 'string' && 'record' in got) opened = got as KeptRecord<T>;
  } catch (e) {
    console.warn('the offline copy of the record did not open under this browser\'s key, so it is removed', e);
  }
  if (opened === null) await forgetOwnRecord();
  return opened;
}

/** The encrypted record and its key, removed (the opt-in withdrawn, the record deleted, or the copy removed). */
export function forgetOwnRecord(): Promise<boolean> {
  if (typeof indexedDB === 'undefined') return Promise.resolve(false);
  return new Promise(resolve => {
    const req = indexedDB.deleteDatabase(OFFLINE_RECORD_DB);
    req.onsuccess = () => resolve(true);
    req.onerror = () => resolve(false);
    req.onblocked = () => resolve(false);
  });
}

//  ── G58 (FU-2879) - the queue of the learner's own progress facts made offline ──
export const QUEUED_KINDS = ['hifz_review'] as const;
export const QUEUE_MOST = 200;
export interface QueuedChange { kind: 'hifz_review'; uid: string; ayah_ref: string; quality: number; made_at: string }
type SealedQueue = { account: string; iv: Uint8Array<ArrayBuffer>; sealed: ArrayBuffer };

async function readQueue(): Promise<{ account: string; changes: QueuedChange[] } | null> {
  const kept = await idb<SealedQueue | undefined>('readonly', s => s.get('queue'));
  if (!kept) return null;
  try {
    const key = await idb<CryptoKey | undefined>('readonly', s => s.get('key'));
    if (!key) return null;
    const got = JSON.parse(new TextDecoder().decode(await crypto.subtle.decrypt({ name: 'AES-GCM', iv: kept.iv }, key, kept.sealed)));
    return Array.isArray(got) ? { account: kept.account, changes: got as QueuedChange[] } : null;
  } catch (e) {
    console.warn('the changes kept to send later did not open under this browser\'s key, so none is sent', e);
    return null;
  }
}
async function writeQueue(account: string, changes: QueuedChange[]): Promise<void> {
  if (changes.length === 0) { await idb('readwrite', s => s.delete('queue')); return; }
  const key = await deviceKey();
  const iv = crypto.getRandomValues(new Uint8Array(12));
  const sealed = await crypto.subtle.encrypt({ name: 'AES-GCM', iv }, key, new TextEncoder().encode(JSON.stringify(changes)));
  await idb('readwrite', s => s.put({ account, iv, sealed }, 'queue'));
}

/** Queue one of the learner's OWN progress facts made while offline: only a kind of QUEUED_KINDS, only for the uid
 *  and account signed in now, only while the offline copy is kept. Anything else is refused and nothing is queued. */
export async function queueOwnProgress(uid: string, change: QueuedChange): Promise<void> {
  if (!(QUEUED_KINDS as readonly string[]).includes(change.kind)) throw new Error('only your own progress facts are kept to send later');
  if (change.uid !== uid) throw new Error('only your own progress facts are kept to send later');
  const account = accountNow();
  if (account === null) throw new Error('the account signed in cannot be read, so nothing is kept to send later');
  if (!(await offlineKept())) throw new Error('nothing is kept to send later unless the offline copy is kept');
  const had = await readQueue();
  const changes = had && had.account === account ? had.changes.filter(c => c.uid === uid) : [];
  if (changes.length >= QUEUE_MOST) throw new Error(`at most ${QUEUE_MOST} changes are kept to send later`);
  await writeQueue(account, [...changes, { kind: change.kind, uid, ayah_ref: change.ayah_ref, quality: change.quality, made_at: change.made_at }]);
}

/** On reconnect: every queued change of THIS account and uid sent to the replay route, which checks again; each leaves
 *  the queue whatever the answer. A queue kept for another account (or uid) is dropped, never sent. */
export async function replayOwnProgress(uid: string, send: (c: QueuedChange) => Promise<void>): Promise<{ applied: number; refused: string[] }> {
  const had = await readQueue();
  const out = { applied: 0, refused: [] as string[] };
  if (!had) return out;
  const account = accountNow();
  await idb('readwrite', s => s.delete('queue'));                       // taken whole: never sent twice
  if (account === null || had.account !== account) return out;        // another account's: dropped, never sent
  for (const c of had.changes) {
    if (c.uid !== uid || !(QUEUED_KINDS as readonly string[]).includes(c.kind)) continue;
    try { await send(c); out.applied += 1; }
    catch (e) { out.refused.push(`${c.ayah_ref}: ${errorMessage(e)}`); }
  }
  return out;
}

/** Listen for the browser coming back online and replay the queue then (and once now, if online). */
export function replayOwnProgressWhenOnline(uid: string, send: (c: QueuedChange) => Promise<void>,
  told: (r: { applied: number; refused: string[] }) => void): () => void {
  if (typeof window === 'undefined' || typeof indexedDB === 'undefined') return () => undefined;
  const run = () => {
    void offlineKept().then(kept => (kept ? replayOwnProgress(uid, send) : null))
      .then(r => { if (r && (r.applied || r.refused.length)) told(r); })
      .catch(e => console.warn('the changes kept to send later could not be read this time; nothing was sent', e));
  };
  window.addEventListener('online', run);
  if (typeof navigator !== 'undefined' && navigator.onLine) run();
  return () => window.removeEventListener('online', run);
}

/** G47 (W1903, P6.2 clause 6) - BACKGROUND SYNC OF THE LEARNER'S OWN FACTS. While an offline copy is kept, when this
 *  browser comes back online, `read` (the learner's own progress route, for the account signed in) is asked again and
 *  its answer kept, encrypted, for that same account (keepOwnRecord). Only the learner's own record is synced towards
 *  the device here; the learner's own progress facts made offline are queued and sent by replayOwnProgress (G58). The editions the
 *  worker keeps are the ones whose register row allows device storage (public/sw.js TEXT_EDITIONS, checked against the
 *  server's list by test_w1903_). Returns the function that stops listening. */
export function syncOwnRecordWhenOnline(uid: string, read: () => Promise<unknown | null>, synced?: (at: string) => void): () => void {
  if (typeof window === 'undefined') return () => undefined;
  const run = async () => {
    try {
      if (!(await offlineKept())) return;
      const record = await read();
      if (record === null || record === undefined) return;
      await keepOwnRecord(uid, record);
      synced?.(new Date().toISOString());
    } catch (e) {
      console.warn('background sync did not keep your record this time; the copy kept before stays', e);
    }
  };
  window.addEventListener('online', run);
  return () => window.removeEventListener('online', run);
}
