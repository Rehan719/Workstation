import { accountOf } from './sameSignIn';
import { getToken } from './auth';

//  W1776 (merged round M29; P5.17, the restart's later item e) - THE QURAN PLATFORM'S OFFLINE COPY.
//  Two things only, each kept on this device after the learner's own click:
//  1. THE TEXT. public/sw.js, the service worker, is registered here, at "Keep the text for offline use" on the Quran
//     platform's studio, and nowhere else in the app. It keeps the answers of the three text routes for the editions
//     whose register row (docs/SOURCES.json, tanzil-text-licence) permits keeping verbatim copies, each answer as the
//     server gave it, with its credit and the Tanzil copyright notice, unchanged; and the app's own code, so the page
//     opens. No translation, no audio, no other route's answer.
//  2. THE LEARNER'S OWN RECORD, only once their religious-data opt-in stands (W1729): the schedule and cards the
//     progress route answered for the account signed in, encrypted on this device (AES-GCM, with a key this browser
//     made and cannot export), in IndexedDB, read back only for that same account, read-only. No change is queued
//     offline: a change made while offline is not sent, and the page says so when it fails.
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

/** G47 (W1903, P6.2 clause 6) - BACKGROUND SYNC OF THE LEARNER'S OWN FACTS. While an offline copy is kept, when this
 *  browser comes back online, `read` (the learner's own progress route, for the account signed in) is asked again and
 *  its answer kept, encrypted, for that same account (keepOwnRecord). Only the learner's own record is synced, and only
 *  towards the device: nothing is ever sent from the device and no change is queued to send later. The editions the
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
