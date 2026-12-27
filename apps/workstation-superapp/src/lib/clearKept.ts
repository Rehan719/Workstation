// G185 (FU-3513) - CLEAR WHAT THIS PLATFORM KEPT IN THIS BROWSER, item by item, from the same list the page draws
// (lib/keptHere.generated.ts), so nothing named there is missed and nothing else of the browser's is touched. It says
// what is still there afterwards, read back, never that all is gone because it was asked to go.
import { clearToken } from './auth';
import { forgetGenesisAtSignOut } from './genesisIdea';
import { KEPT_HERE, type KeptItem } from './keptHere.generated';
import { offlineSupported, OFFLINE_WORKER } from './offlinePack';

const matches = (item: KeptItem, key: string): boolean =>
  item.key.endsWith('*') ? key.startsWith(item.key.slice(0, -1)) : key === item.key;

function keysOf(item: KeptItem): string[] {
  const store = item.kind === 'localStorage' ? localStorage : sessionStorage;
  return Array.from({ length: store.length }, (_, i) => store.key(i)).filter((k): k is string => k !== null && matches(item, k));
}

async function worker(item: KeptItem): Promise<ServiceWorkerRegistration | undefined> {
  if (!offlineSupported()) return undefined;
  const script = item.key === 'offline-worker' ? OFFLINE_WORKER : item.key;
  const all = await navigator.serviceWorker.getRegistrations();
  return all.find(r => String((r.active || r.waiting || r.installing)?.scriptURL ?? '').endsWith(script));
}

/** Whether this browser holds the item now; null when it cannot be read here (a cookie the page may not see). */
export async function holdsNow(item: KeptItem): Promise<boolean | null> {
  try {
    if (item.kind === 'localStorage' || item.kind === 'sessionStorage') return keysOf(item).length > 0;
    if (item.kind === 'caches') return typeof caches === 'undefined' ? false : await caches.has(item.key);
    if (item.kind === 'indexedDB') {
      if (typeof indexedDB === 'undefined') return false;
      if (typeof indexedDB.databases !== 'function') return null;
      return (await indexedDB.databases()).some(d => d.name === item.key);
    }
    if (item.kind === 'service_workers') return !!(await worker(item));
    return null;
  } catch { return null; }
}

const dropDatabase = (name: string): Promise<void> => new Promise(done => {
  if (typeof indexedDB === 'undefined') { done(); return; }
  const r = indexedDB.deleteDatabase(name);
  r.onsuccess = () => done(); r.onerror = () => done(); r.onblocked = () => done();   // read back below, whatever it says
});

/** Clear every item, and give back the ones still there, or that cannot be read, afterwards. */
export async function clearKept(): Promise<{ left: KeptItem[]; unread: KeptItem[] }> {
  forgetGenesisAtSignOut();           // review 1: a Genesis answer still on its way is not kept again
  clearToken();                       // first: every panel lets go of what it holds for the person, then the stores go
  for (const item of KEPT_HERE) {
    try {
      if (item.kind === 'service_workers') await (await worker(item))?.unregister();
      else if (item.kind === 'caches' && typeof caches !== 'undefined') await caches.delete(item.key);
      else if (item.kind === 'indexedDB') await dropDatabase(item.key);
      else if (item.kind === 'localStorage' || item.kind === 'sessionStorage') {
        const store = item.kind === 'localStorage' ? localStorage : sessionStorage;
        keysOf(item).forEach(k => store.removeItem(k));
      }
    } catch { continue; }             // read back below: an item that would not go is named
  }
  const left: KeptItem[] = [], unread: KeptItem[] = [];
  for (const item of KEPT_HERE) {
    if (item.kind === 'cookies') continue;                      // said on the page: this page cannot remove it
    const held = await holdsNow(item);
    if (held === true) left.push(item);
    if (held === null) unread.push(item);
  }
  return { left, unread };
}
