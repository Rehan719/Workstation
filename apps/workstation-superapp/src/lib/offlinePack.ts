import { accountOf } from './sameSignIn';
import { getToken } from './auth';
import { ApiError, errorMessage } from './api';   // G58 (FU-2879) - a refused queued change said in the server's words
import type { DeviceHold } from './deviceHold';   // G81 (FU-2126) - hold H27's last open answer, kept with the record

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
//  4. CHANGED ON PURPOSE (round G81, FU-2126): a TROUBLE SPOT marked offline is queued as a review is; each change's own
//     answer from the server is shown; another sign-in is told that changes made under a different one were not sent and
//     were removed (never what they were or whose); while no one is signed in, or the sign-in could not be read, the
//     queue waits; and one whose answer never came back is said so and not sent twice. With the record are sealed the uid
//     and the opt-in it was kept under and the last answer that opened hold H27 for this account, so with the server out
//     of reach the offer is drawn from that answer, for this account only, for a day at most.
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

//  what is sealed with the record (G81, FU-2126): whose it is, that their opt-in stood, and H27's last open answer
interface SealedRecord<T = unknown> extends KeptRecord<T> { uid?: string; opted_in?: boolean; open_answer?: { hold: DeviceHold; at: string } }
type RecordRow = { account: string; iv: Uint8Array<ArrayBuffer>; sealed: ArrayBuffer; uid?: string };   // uid: rows kept before G81
export const OPEN_ANSWER_HOURS = 24;

/** The sealed record kept for the account signed in now, opened; null when there is none, it is another account's, or it
 *  does not open. It removes nothing and makes no key: readOwnRecord decides what is removed. */
async function sealedRecordNow(): Promise<SealedRecord | null> {
  const row = await idb<RecordRow | undefined>('readonly', s => s.get('record'));
  const now = accountNow();
  if (!row || now === null || row.account !== now) return null;
  try {
    const key = await idb<CryptoKey | undefined>('readonly', s => s.get('key'));
    if (!key) return null;
    const got = JSON.parse(new TextDecoder().decode(await crypto.subtle.decrypt({ name: 'AES-GCM', iv: row.iv }, key, row.sealed)));
    return got && typeof got === 'object' ? { uid: row.uid, ...got } as SealedRecord : null;
  } catch { return null; }
}

/** Keep the learner's own record for offline reading: only theirs, only encrypted, only for the account signed in.
 *  Called only while their opt-in stands; `open` is hold H27's answer when it was read open just now. */
export async function keepOwnRecord(uid: string, record: unknown, open?: DeviceHold): Promise<void> {
  const account = accountNow();
  if (account === null) throw new Error('the account signed in cannot be read, so no record is kept for it');
  const had = open ? null : await sealedRecordNow();
  const at = new Date().toISOString();
  const open_answer = open && open.open === true ? { hold: open, at } : (had?.uid === uid ? had.open_answer : undefined);
  await sealRecord(account, { uid, opted_in: true, record, kept_at: at, open_answer });
}
async function sealRecord(account: string, doc: SealedRecord): Promise<void> {
  const key = await deviceKey();
  const iv = crypto.getRandomValues(new Uint8Array(12));
  const plain = new TextEncoder().encode(JSON.stringify(doc));
  const sealed = await crypto.subtle.encrypt({ name: 'AES-GCM', iv }, key, plain);
  await idb('readwrite', s => s.put({ account, iv, sealed }, 'record'));
}

/** G81 (FU-2126) - the server answered that hold H27 is closed to this account: its kept open answer is let go. */
export async function forgetOpenAnswer(): Promise<void> {
  if (typeof indexedDB === 'undefined' || !(await offlineKept())) return;
  const account = accountNow();
  const had = await sealedRecordNow();
  if (account !== null && had?.open_answer) await sealRecord(account, { ...had, open_answer: undefined });
}

/** G81 (FU-2126) - with the server out of reach: whose record is kept for the account signed in now, and hold H27's last
 *  open answer while it is less than a day old by this device's clock. Null for any other account. Removes nothing. */
export async function keptForThisSignIn(): Promise<{ uid: string; open: DeviceHold | null } | null> {
  if (typeof indexedDB === 'undefined' || !(await offlineKept())) return null;
  const got = await sealedRecordNow();
  if (!got || typeof got.uid !== 'string' || got.opted_in !== true) return null;
  const age = Date.now() - Date.parse(got.open_answer?.at ?? '');
  const fresh = age >= 0 && age < OPEN_ANSWER_HOURS * 3600_000;
  return { uid: got.uid, open: fresh && got.open_answer?.hold?.open === true ? got.open_answer.hold : null };
}

/** The kept record, if it is this uid's and was kept for the account signed in now; anyone else's is removed. */
export async function readOwnRecord<T = unknown>(uid: string): Promise<KeptRecord<T> | null> {
  const kept = await idb<RecordRow | undefined>('readonly', s => s.get('record'));
  if (!kept) return null;
  const now = accountNow();
  if (now === null || kept.account !== now) {
    await dropRecord();                      // kept for another account: it is never shown, and it is removed
    return null;
  }
  //  review 2: the key is read, never made, here: a record whose key the browser no longer holds (cleared, or made
  //  again), or that does not open whole under it, is removed and nothing of it is shown; AES-GCM opens all or nothing
  let opened: KeptRecord<T> | null = null;
  try {
    const key = await idb<CryptoKey | undefined>('readonly', s => s.get('key'));
    const got = key ? JSON.parse(new TextDecoder().decode(await crypto.subtle.decrypt({ name: 'AES-GCM', iv: kept.iv }, key, kept.sealed))) : null;
    if (got && typeof got === 'object' && typeof got.kept_at === 'string' && 'record' in got
      && (got.uid ?? kept.uid) === uid) opened = { record: got.record as T, kept_at: got.kept_at };
  } catch (e) {
    console.warn('the offline copy of the record did not open under this browser\'s key, so it is removed', e);
  }
  if (opened === null) await dropRecord();
  return opened;
}

/** The record removed. Changes waiting to be sent stay (replayOwnProgress says what becomes of them); with none waiting
 *  the whole store goes, its key with it. */
async function dropRecord(): Promise<void> {
  if (await idb('readonly', s => s.get('queue'))) await idb('readwrite', s => s.delete('record'));
  else await forgetOwnRecord();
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
//  CHANGED ON PURPOSE (G81, FU-2126): a trouble spot too, the learner's own mark of one to five ayaat to practise
export const QUEUED_KINDS = ['hifz_review', 'trouble_spot'] as const;
export const QUEUE_MOST = 200;
export type QueuedChange =
  | { kind: 'hifz_review'; uid: string; ayah_ref: string; quality: number; made_at: string }
  | { kind: 'trouble_spot'; uid: string; surah_number: number; ayaat_range: [number, number]; made_at: string };
/** What became of one change: the server's own sentence for it, or why it was not recorded. */
export interface QueueAnswer { what: string; ok: boolean; said: string }
export interface Replayed { applied: number; refused: string[]; answers: QueueAnswer[]; waiting: number }
export const whatWas = (c: QueuedChange) => (c.kind === 'hifz_review' ? `the review of ${c.ayah_ref}`
  : `the trouble spot ${c.surah_number}:${c.ayaat_range[0]}-${c.ayaat_range[1]}`);
export const NO_ANSWER_SAID = 'it was sent, and the connection went before an answer came back, so it is not sent again: look at your schedule to see whether it was recorded';
export const otherSignInSaid = (n: number) => `${n} change(s) made offline in this browser under a different sign-in were not sent and were removed from this device: a change is sent only under the sign-in it was made in`;
type SealedQueue = { account: string; iv: Uint8Array<ArrayBuffer>; sealed: ArrayBuffer };

//  one at a time in this tab, and across this browser's tabs where it has locks: a change is never taken twice
let turn: Promise<unknown> = Promise.resolve();
//  W959 (FU-1181), batch 3 landing: the NEXT turn waits only for this one to end; how it ended is this turn's caller's
//  to hear (mine is returned to it, its failure included), so the chain itself keeps nothing of it
const turnEnded = (): undefined => undefined;
function inTurn<T>(run: () => Promise<T>): Promise<T> {
  const locks = typeof navigator !== 'undefined' ? navigator.locks : undefined;
  const mine = turn.then(() => (locks ? locks.request('qep-offline-queue', run) as Promise<T> : run()));
  turn = mine.catch(turnEnded);
  return mine;
}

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
  if (account !== 'local' && uid === 'local') throw new Error('who is signed in could not be read, so nothing is kept to send later');
  if (!(await offlineKept())) throw new Error('nothing is kept to send later unless the offline copy is kept');
  await inTurn(async () => {
    const had = await readQueue();
    const changes = had && had.account === account ? had.changes.filter(c => c.uid === uid) : [];
    if (changes.length >= QUEUE_MOST) throw new Error(`at most ${QUEUE_MOST} changes are kept to send later`);
    const one: QueuedChange = change.kind === 'hifz_review'
      ? { kind: change.kind, uid, ayah_ref: change.ayah_ref, quality: change.quality, made_at: change.made_at }
      : { kind: change.kind, uid, surah_number: change.surah_number, ayaat_range: change.ayaat_range, made_at: change.made_at };
    await writeQueue(account, [...changes, one]);
  });
}

/** On reconnect: every queued change of THIS account and uid sent to the replay route, which checks again; each leaves
 *  the queue before it is sent, and its answer is kept to show. Another account's queue is refused in words and removed,
 *  never sent. With no one signed in, or a sign-in not read, the queue waits as it is. */
export function replayOwnProgress(uid: string, send: (c: QueuedChange) => Promise<{ said?: string } | void>): Promise<Replayed> {
  return inTurn(async () => {
    const had = await readQueue();
    const out: Replayed = { applied: 0, refused: [], answers: [], waiting: 0 };
    if (!had) return out;
    const account = accountNow();
    const refuse = (what: string, said: string) => { out.refused.push(`${what}: ${said}`); out.answers.push({ what, ok: false, said }); };
    if (account === null || (account === 'local' && had.account !== 'local')
      || (had.account === account && had.changes.some(c => c.uid !== uid))) return { ...out, waiting: had.changes.length };
    await idb('readwrite', s => s.delete('queue'));                       // taken whole: never sent twice
    if (had.account !== account) { refuse('another sign-in', otherSignInSaid(had.changes.length)); return out; }
    for (let i = 0; i < had.changes.length; i += 1) {
      const c = had.changes[i];
      if (!(QUEUED_KINDS as readonly string[]).includes(c.kind)) continue;
      try {
        const a = await send(c);
        out.applied += 1;
        out.answers.push({ what: whatWas(c), ok: true, said: (a && a.said) || 'recorded' });
      } catch (e) {
        if (e instanceof ApiError) { refuse(whatWas(c), errorMessage(e)); continue; }
        refuse(whatWas(c), NO_ANSWER_SAID);                                // the network went: the ones not tried wait
        const rest = had.changes.slice(i + 1);
        await writeQueue(account, rest);
        return { ...out, waiting: rest.length };
      }
    }
    return out;
  });
}

/** Listen for the browser coming back online and replay the queue then (and once now, if online). */
export function replayOwnProgressWhenOnline(uid: string, send: (c: QueuedChange) => Promise<{ said?: string } | void>,
  told: (r: Replayed) => void): () => void {
  if (typeof window === 'undefined' || typeof indexedDB === 'undefined') return () => undefined;
  const run = () => {
    void offlineKept().then(kept => (kept ? replayOwnProgress(uid, send) : null))
      .then(r => { if (r && r.answers.length) told(r); })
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
