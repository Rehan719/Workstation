/**
 * G180 (FU-3494, P16.25) - THE COMMAND CENTRE'S AUTHORITY REGISTER, DRIVEN IN A BROWSER BY THE KEYBOARD ONLY, at 375 px and
 * 320 px, light and dark: an object type registered, a function planned, moved on to its cutover and returned, and the yes
 * to a sensitive record put right read with what it would do. jsdom lays nothing out, so only a browser can say that a
 * control is reached by Tab, that its focus is seen, and that nothing is wider than the page.
 *
 * It opens the BUILT SPA (apps/workstation-superapp/dist). There is no listener and no backend: every request the page
 * makes is answered in the browser, the app's own files from the build, the mandate's routes by a made-up register kept
 * here, any other /api/ path 404, and a request to any other host is refused. Made-up names only.
 *
 * Usage:  node scripts/centre_register_check.mjs [dist directory]      (CHROME_PATH names a browser to use instead)
 */
import { createRequire } from 'node:module';
import { existsSync, readFileSync, statSync } from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { checkBrowserLaunch } from './check_browser_launch.mjs';

const here = path.dirname(fileURLToPath(import.meta.url));
const DIST = path.resolve(process.argv[2] || path.join(here, '..', 'apps', 'workstation-superapp', 'dist'));
const BASE = 'http://127.0.0.1';
const TYPES = { '.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css', '.svg': 'image/svg+xml',
  '.json': 'application/json', '.webmanifest': 'application/json', '.png': 'image/png' };
const MID = '0b3f1c2e-1111-4a2b-9c3d-000000000180';
const STATES = ['shadow', 'staged', 'verified', 'parallel', 'authorised', 'transferred', 'stabilised', 'accepted'];
const FN = 'made-up issue of invoices to every customer of the whole business'; // long on purpose: it has to wrap
const OT = 'made-up-invoice-with-a-long-unbroken-name-that-must-wrap-within-the-page-too';
const DIG = 'cd'.repeat(32);
const fence = (s) => ({ untrusted: JSON.stringify(s) });

if (!existsSync(path.join(DIST, 'index.html'))) {
  console.error(`REFUSING: no built SPA at ${DIST} (index.html missing): examined nothing, which is not a pass`);
  process.exit(1);
}

/** The made-up register: the routes' own rules, and every act it was sent. */
function made() {
  const reg = { objects: [], functions: [], used: [], sent: [] };
  const act = (name, b) => {
    reg.sent.push([name, b.to || b.approval_id || null]);
    if (name === 'register') { reg.objects.push({ ...b, fence: 1 }); return [200, {}]; }
    if (name === 'plan') { reg.functions.push({ ...b, state: 'shadow' }); return [200, {}]; }
    const f = reg.functions.find((x) => x.function === b.function);
    const need = name === 'revert' ? 'cca-back' : b.to === 'authorised' ? 'cca-forward' : null;
    if (name === 'advance' && STATES[STATES.indexOf(f.state) + 1] !== b.to) return [422, { detail: 'made-up: one state at a time' }];
    if (need && (b.approval_id !== need || reg.used.includes(need))) return [403, { detail: 'made-up: both must agree' }];
    if (need) reg.used.push(need);
    f.state = name === 'revert' ? 'parallel' : b.to;
    return [200, {}];
  };
  const status = () => ({ mandate_id: MID, entry: { kind: 'existing', word: 'established business' },
    mandate: { state: 'current', versions: [], entity: null }, restricted: null, steps: [], levels: [],
    approvals_waiting: [{ kind: 'change', id: 'cca-0000000180', action: 'migration.remediate_sensitive', tier: 'high', payload_sha256: DIG,
      yours: true, basis: 'made-up: waits for you', what: { open: true, basis: `it joins the source record shown here to the existing record ws-${'b'.repeat(20)}`,
        object_type: 'person', source: fence('files'), source_id: fence(OT) } }],
    sources: { items: [], zones: {}, basis: '' }, ledger: { by_disposition: {}, ledgers: 0, basis: '' },
    exceptions: { crosswalk: [{ exception_id: 'xw-0000000000000001', object_type: 'person', source: fence('files'), source_id: fence(OT), candidates: 2, state: 'open' }], staging: 0, basis: '' },
    authority: { objects: reg.objects.map((o) => ({ ...o, object_type: fence(o.object_type) })), cutovers: [], basis: 'made-up basis',
      functions: reg.functions.map((f) => ({ function: fence(f.function), state: f.state, object_types: f.object_types.map(fence) })) },
    equivalence: { rows: [], basis: '' }, unread: [], sentence: 'made-up', operator_sentence: 'made-up' });
  const answer = (url, body) => {
    if (url === '/api/v1/migrations/centre') return [200, { mandates: [{ mandate_id: MID, entry: { kind: 'existing', word: 'x' }, state: 'current', versions: 1 }], entries: [], sentence: '', operator_sentence: '' }];
    if (url === `/api/v1/migrations/${MID}/centre`) return [200, status()];
    if (url.startsWith(`/api/v1/migrations/${MID}/authority/`)) return act(url.split('/').pop(), body);
    return [404, { detail: 'not served in this check' }];
  };
  return { reg, answer };
}

const { chromium } = createRequire(import.meta.url)('playwright');
const browser = await chromium.launch(checkBrowserLaunch({ args: ['--disable-dev-shm-usage'] }));
const failures = [];
const said = [];
try {
  for (const appearance of ['light', 'dark']) for (const width of [375, 320]) {
    const leg = `${appearance} ${width}px`;
    const { reg, answer } = made();
    const ctx = await browser.newContext({ viewport: { width, height: 800 }, reducedMotion: 'reduce', serviceWorkers: 'block' });
    await ctx.route('**/*', (route) => {
      const u = new URL(route.request().url());
      if (u.origin !== BASE) return route.abort();
      if (u.pathname.startsWith('/api/')) {
        const [status, body] = answer(u.pathname, route.request().postData() ? route.request().postDataJSON() : null);
        return route.fulfill({ status, contentType: 'application/json', body: JSON.stringify(body) });
      }
      let file = path.join(DIST, decodeURIComponent(u.pathname));
      if (!file.startsWith(DIST) || !existsSync(file) || statSync(file).isDirectory()) file = path.join(DIST, 'index.html');
      return route.fulfill({ status: 200, contentType: TYPES[path.extname(file)] || 'application/octet-stream', body: readFileSync(file) });
    });
    await ctx.addInitScript((a) => { localStorage.setItem('ws:appearance', JSON.stringify({ v: 1, appearance: a })); }, appearance);
    const page = await ctx.newPage();
    try {
      await page.goto(`${BASE}/centre?tab=migration`, { waitUntil: 'domcontentloaded', timeout: 45_000 });
      await page.getByTestId('centre-mandates').waitFor({ timeout: 45_000 });
      const drawn = await page.evaluate(() => document.documentElement.dataset.appearance);
      if (drawn !== appearance) failures.push(`${leg}: drawn ${drawn}`);
      //  Tab (or Shift+Tab) until the wanted control has the focus; it must be on the page, seen, and inside its width
      const reach = async (want) => {
        for (let i = 0; i < 160; i += 1) {
          const at = await page.evaluate((w) => {
            const el = document.activeElement;
            const hit = el && (el.getAttribute('data-testid') === w || (el.textContent || '').trim() === w
              || el.getAttribute('aria-label') === w || (el.labels && [...el.labels].some((l) => (l.textContent || '').trim().startsWith(w))));
            if (!hit) return null;
            const r = el.getBoundingClientRect();
            const s = getComputedStyle(el);
            return { left: r.left, right: r.right, ring: (s.outlineStyle !== 'none' && parseFloat(s.outlineWidth) > 0) || s.boxShadow !== 'none' };
          }, want);
          if (at) {
            if (at.left < 0 || at.right > width) failures.push(`${leg}: ${want} is drawn outside the page (${Math.round(at.left)} to ${Math.round(at.right)})`);
            if (!at.ring) failures.push(`${leg}: ${want} shows no focus`);
            return;
          }
          await page.keyboard.press('Tab');
        }
        throw new Error(`Tab never reached ${want}`);
      };
      const words = async (w) => page.waitForFunction((t) => (document.querySelector('[data-testid="centre-authority-said"]')?.textContent || '').includes(t)
        && document.activeElement?.getAttribute('data-testid') === 'centre-authority-said', w, { timeout: 15_000 });
      const enter = async (want) => { await reach(want); await page.keyboard.press('Enter'); };
      const write = async (want, text) => { await reach(want); await page.keyboard.type(text); };
      const wide = async (when) => {
        const o = await page.evaluate(() => ({ page: document.documentElement.scrollWidth, over: [...document.querySelectorAll('[data-testid="centre-status"] *')]
          .filter((e) => e.getClientRects().length && e.getBoundingClientRect().right > window.innerWidth + 1).slice(0, 3)
          .map((e) => `${e.tagName.toLowerCase()} "${(e.textContent || '').trim().slice(0, 40)}"`) }));
        if (o.page > width || o.over.length) failures.push(`${leg}: ${when}: the page is ${o.page} wide; past its edge: ${o.over.join('; ')}`);
      };
      await enter(MID);
      await page.getByTestId('centre-register').waitFor();
      await write('An object type to register', OT);
      await page.keyboard.press('Enter');                       // the form's own submit
      await words('Registered.');
      await write('A business function to plan', FN);
      await reach(JSON.stringify(OT));
      await page.keyboard.press('Space');
      await enter('Plan it');
      await words('Planned');
      await wide('planned');
      for (const to of ['staged', 'verified', 'parallel']) {
        await reach(`centre-advance-${FN}`);
        await page.keyboard.press('Enter');
        await page.keyboard.press('Enter');                     // a double press
        await page.getByTestId(`centre-function-${FN}`).getByText(`Move it on to ${STATES[STATES.indexOf(to) + 1]}`).waitFor();
        await words(`it is ${to} now`);
      }
      await write(`centre-approval-${FN}`, 'cca-other');
      await enter(`centre-advance-${FN}`);
      await words('made-up: both must agree');
      await reach(`centre-approval-${FN}`);
      await page.keyboard.press('Control+A');
      await page.keyboard.type('cca-forward');
      await enter(`centre-advance-${FN}`);
      await words('it is authorised now');
      await enter(`centre-advance-${FN}`);
      await words('it is transferred now');
      await wide('transferred');
      await write(`centre-approval-${FN}`, 'cca-back');
      await enter(`centre-revert-${FN}`);
      await words('Returned');
      await write('centre-decide-typed-cca-0000000180', DIG);
      await reach('centre-decide-approved-cca-0000000180');
      await wide('returned');
      const want = 'register,plan,advance staged,advance verified,advance parallel,advance authorised,advance authorised,advance transferred,revert cca-back';
      const got = reg.sent.map(([a, x]) => (x ? `${a} ${x}` : a)).join(',');
      if (got !== want) failures.push(`${leg}: the acts sent were ${got}`);
      said.push(`${leg}: ${reg.sent.length} acts sent by the keyboard, the function ${reg.functions[0].state} again`);
    } catch (e) {
      failures.push(`${leg}: ${String(e).slice(0, 400)}; ${await page.evaluate(() => `${location.pathname} ${(document.body.innerText || '').slice(0, 200)}`).catch(() => 'the page is gone')}`);
    }
    await ctx.close().catch(() => undefined);
  }
} finally {
  await browser.close();
}
console.log(said.join('\n'));
if (failures.length || said.length !== 4) {
  console.error(`${failures.length} failing check(s):\n` + failures.slice(0, 20).map((f) => `  - ${f}`).join('\n'));
  process.exit(1);
}
console.log('every check passed: the authority register is carried out by the keyboard at both widths, light and dark');
