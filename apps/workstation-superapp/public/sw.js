/* W1776 (merged round M29; P5.17, the restart's later item e) - THE QURAN PLATFORM'S OFFLINE COPY OF THE TEXT.
 *
 * Registered only by the Quran platform's studio, at the learner's click on "Keep the text for offline use"
 * (src/lib/offlinePack.ts). It keeps, in one cache on this device, the answers of the text routes for the editions
 * whose register row permits keeping verbatim copies (docs/SOURCES.json, tanzil-text-licence: "bundle verbatim copies
 * in an application on those conditions": the Tanzil Project credited with a link and its copyright notice kept),
 * each answer exactly as the server gave it, with its credit and that notice, never changed; and the app's own code
 * (the page and its built files), so the page opens with the network gone. Nothing else: no translation (its terms are
 * its translator's), no audio, no learner's record (the page keeps the learner's own, encrypted, after their opt-in),
 * no other route's answer, and nothing from another site. G184 review 1: a text the server marks no-store (an edition no
 * scholar has confirmed, shown to its preview's readers alone) is not kept, because whoever uses this device next would
 * read it offline; such an answer, or a refusal, takes away every kept text of that edition; and a new version of this worker starts with no text
 * kept, so an older copy never stands in for one now held. Every request is sent to the network first; the copy
 * answers only when the network does not. Nothing here sends anything anywhere.
 */
const PACK = 'qep-offline-pack-v1';
//  the editions the register's Tanzil row covers, as agentic_core/religious_domain/api.py _EDITION_ROWS names them
//  G47 (W1903, P6.2 clause 6): exactly the editions whose register rows allow device storage (api.py
//  device_storable_editions; test_w1903_ compares the two), so the copy holds no asset whose row forbids it
const TEXT_EDITIONS = ['quran-uthmani', 'quran-simple', 'quran-simple-enhanced'];
//  the text routes: a surah, a verse, and the list of surahs the text is read by
const TEXT_ROUTES = [/^\/api\/v1\/qep\/surah\/\d{1,3}$/, /^\/api\/v1\/qep\/ayah\/\d{1,3}\/\d{1,3}$/, /^\/api\/v1\/qep\/suwar$/];
//  the app's own code: the page, and the files the build writes under /assets/
const SHELL = [/^\/assets\/[A-Za-z0-9_.-]+\.(?:js|css|woff2?)$/];
//  review 1: the server's own paths that are not the page (agentic_core/app_mvp.py _API_PREFIXES): never kept as it
const NOT_THE_PAGE = /^\/(?:api|docs|openapi|redoc|health|ws)(?:[/.]|$)/;

//  the answers that say that whoever asks now may not read the text
const REFUSED = [401, 403, 423];
//  the edition an address asks for, as the server reads it: none named is the first
const editionOf = address => new URL(address).searchParams.get('edition') || TEXT_EDITIONS[0];

function kept(url) {
  if (url.origin !== self.location.origin) return false;
  if (TEXT_ROUTES.some(r => r.test(url.pathname))) {
    const asked = [...url.searchParams.keys()];
    if (asked.some(k => k !== 'edition')) return false;
    const edition = url.searchParams.get('edition');
    return edition === null || TEXT_EDITIONS.includes(edition);
  }
  return !url.search && SHELL.some(r => r.test(url.pathname));
}

self.addEventListener('install', e => { self.skipWaiting(); e.waitUntil(caches.open(PACK)); });
self.addEventListener('activate', e => { e.waitUntil(dropTexts().then(() => self.clients.claim())); });

//  G184 review 1: every text kept by an earlier version goes; the app's own code stays
async function dropTexts(edition) {
  if (!await caches.has(PACK)) return;
  const c = await caches.open(PACK);
  for (const req of await c.keys()) {
    if (TEXT_ROUTES.some(r => r.test(new URL(req.url).pathname)) && (!edition || editionOf(req.url) === edition)) await c.delete(req);
  }
}

self.addEventListener('fetch', e => {
  const req = e.request;
  if (req.method !== 'GET') return;
  const url = new URL(req.url);
  const page = req.mode === 'navigate' && url.origin === self.location.origin && !NOT_THE_PAGE.test(url.pathname);
  if (!page && !kept(url)) return;                 // everything else goes to the network as if no worker were here
  e.respondWith(networkFirst(req, page ? '/' : req.url, page));
});

async function networkFirst(req, key, page) {
  try {
    const r = await fetch(req);
    //  review 1: a page is kept only when it is the app's page (HTML), never another file a navigation reached
    //  review 1: kept only while the copy exists: once Remove has deleted it, this worker (which still answers the
    //  page until it is reloaded) keeps nothing more
    //  G184 review 1: a text not to be kept, or refused to whoever asks now, is not answered from here later either
    if (!page && TEXT_ROUTES.some(x => x.test(new URL(key).pathname)) && (REFUSED.includes(r.status) || (r.headers.get('cache-control') || '').includes('no-store'))) {
      await dropTexts(editionOf(key));
      return r;
    }
    if (r.ok && r.type === 'basic' && (!page || (r.headers.get('content-type') || '').startsWith('text/html'))
        && await caches.has(PACK)) {
      const c = await caches.open(PACK);
      await c.put(key, r.clone());
    }
    return r;
  } catch (err) {
    const hit = await caches.match(key, { cacheName: PACK });   // review 1: read only, never makes the copy again
    if (hit) return hit;
    throw err;
  }
}
