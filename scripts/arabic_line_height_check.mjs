/**
 * G79 (FU-3032, P11.10) - A RENDERED ARABIC OR URDU INTERFACE STRING CARRIES THE LARGER LINE HEIGHT. Measured in a
 * browser, never photographed: jsdom computes no :lang cascade, so only a browser render can say what line height a
 * string is drawn with.
 *
 * It serves the BUILT SPA (apps/workstation-superapp/dist) from this process on 127.0.0.1 only, and loads its first
 * page in Chromium (Playwright) once per interface language, the language set as a person's stored choice is
 * (localStorage ws_user_prefs_v1, before load; lib/i18n.tsx then sets <html lang> and dir). Every request the page
 * makes to a host other than 127.0.0.1 is refused in the browser, and every /api/ request is answered 404 there: no
 * backend runs and nothing leaves the machine.
 *
 * It reads, for each element drawing a text of its own (visible, not inside an element with a lang of its own, not
 * font-arabic), its computed line height over its font size:
 *   - en: the interface strings are drawn at the type scale's line heights, none at the larger one (1.8);
 *   - ar and ur: every string the dictionary translated (its own text in Arabic script) and that states no line height
 *     of its own (a leading-* class) is drawn at 1.8; at least five such strings are found, or nothing was examined.
 * It prints what it measured and exits 0 when every check holds, 1 otherwise (examining nothing is not a pass).
 *
 * Usage:  node scripts/arabic_line_height_check.mjs [dist directory]   (CHROME_PATH names a browser to use instead of
 *         Playwright's, as scripts/appearance_smoke.mjs reads it)
 */
import http from 'node:http';
import { createRequire } from 'node:module';
import { existsSync, readFileSync, statSync } from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const here = path.dirname(fileURLToPath(import.meta.url));
const DIST = path.resolve(process.argv[2] || path.join(here, '..', 'apps', 'workstation-superapp', 'dist'));
const LARGER = 1.8;
const LANGS = ['en', 'ar', 'ur'];
const TYPES = { '.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css', '.svg': 'image/svg+xml',
  '.json': 'application/json', '.webmanifest': 'application/json', '.png': 'image/png', '.ico': 'image/x-icon' };

if (!existsSync(path.join(DIST, 'index.html'))) {
  console.error(`REFUSING: no built SPA at ${DIST} (index.html missing): examined nothing, which is not a pass`);
  process.exit(1);
}

const server = http.createServer((req, res) => {
  const want = decodeURIComponent(new URL(req.url, 'http://127.0.0.1').pathname);
  let file = path.join(DIST, want);
  if (!file.startsWith(DIST) || !existsSync(file) || statSync(file).isDirectory()) file = path.join(DIST, 'index.html');
  res.writeHead(200, { 'content-type': TYPES[path.extname(file)] || 'application/octet-stream' });
  res.end(readFileSync(file));
});
await new Promise((ok) => server.listen(0, '127.0.0.1', ok));
const BASE = `http://127.0.0.1:${server.address().port}`;

//  in the page: each element with a text of its own, its line height over its font size
function read() {
  const out = [];
  const arabic = /[\u0600-\u06ff\u0750-\u077f\u08a0-\u08ff\ufb50-\ufdff\ufe70-\ufeff]/;
  for (const el of document.body.querySelectorAll('*')) {
    const own = [...el.childNodes].filter((n) => n.nodeType === 3).map((n) => n.textContent).join('').trim();
    if (!own || el.closest('script, style, noscript, svg, .font-arabic')) continue;
    if (el.closest('body [lang]')) continue;                  // a text with a lang of its own is not the interface's
    const st = getComputedStyle(el);
    if (st.display === 'none' || st.visibility === 'hidden' || !el.getClientRects().length) continue;
    const size = parseFloat(st.fontSize);
    const ratio = st.lineHeight === 'normal' ? null : Math.round((parseFloat(st.lineHeight) / size) * 100) / 100;
    const cls = typeof el.className === 'string' ? el.className : '';
    out.push({ ratio, translated: arabic.test(own), states_its_own: /(^|\s)leading-/.test(cls),
               what: `${el.tagName.toLowerCase()}.${cls.trim().split(/\s+/).slice(0, 3).join('.')}` });
  }
  return { lang: document.documentElement.getAttribute('lang'), dir: document.documentElement.getAttribute('dir'),
           body: Math.round((parseFloat(getComputedStyle(document.body).lineHeight) / parseFloat(getComputedStyle(document.body).fontSize)) * 100) / 100,
           strings: out };
}

const { chromium } = createRequire(import.meta.url)('playwright');
const browser = await chromium.launch({ args: ['--disable-dev-shm-usage'],
  ...(process.env.CHROME_PATH ? { executablePath: process.env.CHROME_PATH } : {}) });
const failures = [];
const said = [];
try {
  for (const lang of LANGS) {
    const ctx = await browser.newContext({ viewport: { width: 1280, height: 900 }, reducedMotion: 'reduce' });
    await ctx.route('**/*', (route) => {
      const u = new URL(route.request().url());
      if (u.hostname !== '127.0.0.1') return route.abort();
      if (u.pathname.startsWith('/api/')) {
        return route.fulfill({ status: 404, contentType: 'application/json', body: '{"detail":"not served in this check"}' });
      }
      return route.continue();
    });
    await ctx.addInitScript((l) => { localStorage.setItem('ws_user_prefs_v1', JSON.stringify({ language: l })); }, lang);
    const page = await ctx.newPage();
    await page.goto(`${BASE}/`, { waitUntil: 'domcontentloaded', timeout: 45_000 });
    await page.waitForFunction((l) => document.documentElement.getAttribute('lang') === l
      && (document.querySelector('#root')?.innerText || '').trim().length > 40, lang, { timeout: 30_000 });
    await page.waitForTimeout(1500);
    const r = await page.evaluate(read);
    await ctx.close();
    const larger = r.strings.filter((s) => s.ratio !== null && s.ratio >= LARGER - 0.01);
    if (lang === 'en') {
      said.push(`en: <html lang=${r.lang} dir=${r.dir}>, body ${r.body}, ${r.strings.length} strings, ${larger.length} at ${LARGER}`);
      if (r.strings.length < 5) failures.push(`en: examined ${r.strings.length} strings`);
      if (larger.length) failures.push(`en: ${larger.length} strings drawn at the larger line height: ${larger.slice(0, 3).map((s) => s.what).join(', ')}`);
      if (r.body >= LARGER - 0.01) failures.push(`en: the body is drawn at ${r.body}`);
      continue;
    }
    const translated = r.strings.filter((s) => s.translated && !s.states_its_own);
    const under = translated.filter((s) => s.ratio === null || s.ratio < LARGER - 0.01);
    said.push(`${lang}: <html lang=${r.lang} dir=${r.dir}>, body ${r.body}, ${translated.length} translated strings ` +
              `with no line height of their own, ${translated.length - under.length} at ${LARGER}`);
    if (r.dir !== 'rtl') failures.push(`${lang}: the document is not right-to-left (${r.dir})`);
    if (translated.length < 5) failures.push(`${lang}: examined ${translated.length} translated strings, fewer than five`);
    for (const s of under) failures.push(`${lang}: ${s.what} drawn at ${s.ratio}, not ${LARGER}`);
  }
} finally {
  await browser.close();
  server.close();
}
console.log(said.join('\n'));
if (failures.length) {
  console.error(`${failures.length} failing check(s):\n` + failures.slice(0, 20).map((f) => `  - ${f}`).join('\n'));
  process.exit(1);
}
console.log('every check passed: the Arabic and Urdu interface strings carry the larger line height, English the base');
