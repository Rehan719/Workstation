// G184 review 1 - the worker that keeps the Qur'an platform's texts on this device (public/sw.js), driven here with a cache and
// a network of the test's own: a text no scholar has confirmed is not kept for whoever uses the device next, and one kept
// before is not read again once the server holds it. The words are placeholders.
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { beforeEach, describe, expect, it } from 'vitest';

const AT = 'https://made-up.test';
const VERSE = `${AT}/api/v1/qep/ayah/112/2`;
const SHELL = `${AT}/assets/index-abc.js`;
type Kept = Map<string, Response>;
let stores: Map<string, Kept>;
let network: (url: string) => Promise<Response>;
let on: Record<string, (e: any) => void>;

const answer = (words: string, status = 200, head: Record<string, string> = {}) => {
  const r = new Response(words, { status, headers: head });
  Object.defineProperty(r, 'type', { value: 'basic' });
  r.clone = () => answer(words, status, head);
  return r;
};
const urlOf = (k: any) => (typeof k === 'string' ? k : k.url);
const opened = (m: Kept) => ({
  put: async (k: any, r: Response) => { m.set(urlOf(k), r); },
  delete: async (k: any) => m.delete(urlOf(k)),
  keys: async () => [...m.keys()].map(url => ({ url })),
});
const caches = {
  open: async (n: string) => { if (!stores.has(n)) stores.set(n, new Map()); return opened(stores.get(n)!); },
  has: async (n: string) => stores.has(n),
  match: async (k: any, o: { cacheName: string }) => stores.get(o.cacheName)?.get(urlOf(k)),
};
const ask = async (url: string): Promise<string> => {
  let got: Promise<Response> | undefined;
  on.fetch({ request: { method: 'GET', url, mode: 'cors' }, respondWith: (p: Promise<Response>) => { got = p; } });
  return (await got!).text();
};
const fire = async (name: string) => { let p: any; on[name]({ waitUntil: (x: any) => { p = x; } }); await p; };
const offline = () => { network = async () => { throw new TypeError('no network'); }; };
const keptNow = () => [...stores.get('qep-offline-pack-v1')!.keys()];

beforeEach(async () => {
  stores = new Map(); on = {};
  const self = { addEventListener: (n: string, f: any) => { on[n] = f; }, skipWaiting: () => undefined,
    clients: { claim: async () => undefined }, location: { origin: AT } };
  const code = readFileSync(resolve(process.cwd(), 'public/sw.js'), 'utf8');
  new Function('self', 'caches', 'fetch', code)(self, caches, (r: any) => network(r.url));
  await fire('install');
});

describe('the offline copy of the text', () => {
  it('keeps a text the server lets it keep, and answers it offline', async () => {
    network = async () => answer('confirmed words');
    await ask(VERSE);
    offline();
    expect(await ask(VERSE)).toBe('confirmed words');
  });

  it('keeps nothing the server marks no-store, and lets go of what it had of that edition', async () => {
    network = async () => answer('older words');
    await ask(VERSE); await ask(`${AT}/api/v1/qep/surah/2?edition=quran-uthmani`); await ask(`${VERSE}?edition=quran-simple`); await ask(SHELL);
    network = async () => answer('preview words', 200, { 'Cache-Control': 'no-store' });
    expect(await ask(VERSE)).toBe('preview words');
    expect(keptNow()).toEqual([`${VERSE}?edition=quran-simple`, SHELL]);
    offline();
    await expect(ask(VERSE)).rejects.toThrow('no network');
  });

  it('lets go of the kept text once the server refuses it, whoever asks', async () => {
    network = async () => answer('older words');
    await ask(VERSE);
    network = async () => answer('{"detail":"held"}', 423);
    expect(await ask(VERSE)).toContain('held');
    offline();
    await expect(ask(VERSE)).rejects.toThrow('no network');
  });

  it('starts a new version with no text kept, and the app\'s own code left', async () => {
    const m = stores.get('qep-offline-pack-v1')!;
    m.set(VERSE, answer('older words')); m.set(SHELL, answer('code')); m.set(`${AT}/api/v1/qep/suwar`, answer('list'));
    await fire('activate');
    expect(keptNow()).toEqual([SHELL]);
  });
});
