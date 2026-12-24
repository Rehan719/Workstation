/**
 * The appearance, measured on every Spine run (W2403, merged round D02; P11.7). Measured, never photographed.
 *
 * For each deep route of scripts/browser_smoke.mjs (its ROUTES table, read from that file as text by the parse below:
 * nothing is imported from it) x appearance {dark, light} x width {375, 1280}, in a browser whose device asks for
 * reduced motion, it loads the page and measures:
 *   a. APPEARANCE   - the root's data-appearance is the leg's (the choice is set before load, as a person's stored
 *                     choice is, and the light theme's hold is answered open by this page's own route stand-in);
 *   b. OVERFLOW     - no page-level horizontal overflow (the scrolling element is no wider than the window, +1px);
 *   c. CONTRAST     - every visible text node (not empty, rendered, not aria-hidden, not inside an <svg>): its computed
 *                     colour against the first opaque background up the tree, each semi-transparent layer between
 *                     alpha-composited, at the formula of lib/highContrast.ts; at least 4.5, or 3 for text of 24px, or
 *                     of 18.66px in bold; text over a gradient or an image, or drawn transparent, is not measurable and
 *                     is counted as such, never passed; the worst ten are listed;
 *   d. LEGIBILITY   - every such text node is drawn at 12px or more (the floor of styles/legibility.css);
 *   e. FOCUS        - three presses of Tab: each element focused has an outline or a box-shadow that differs from its
 *                     own unfocused one;
 *   f. MOTION       - with reduced motion asked for, no running animation repeats forever except a spinner
 *                     (animate-spin: it marks real work);
 *   g. CONSOLE      - no console error;
 *   h. AXE          - G105 (FU-2241; P11.7's MQ32): the accessibility rule engine axe-core, evaluated unmodified in
 *                     the same load (scripts/a11y_axe.mjs: WCAG 2.0/2.1 A and AA rules, colour contrast left to c.);
 *                     each violation is a finding (its rule, impact and element), registered only with its rule id
 *                     and its element.
 *                     Used on the Owner's word of 23 Dec 2026, for tests only (docs/LICENCE_ADMISSIONS.json):
 *                     "yes approve axe-core for tests and allow the parse5 fix". Before any route, the engine is run on a
 *                     planted unlabelled control: when it does not name that control, the run fails (an engine that
 *                     finds nothing is not a pass). Its seconds are said apart from the step's.
 * It then prints which checks ran and how many passed. It says nothing more of the pages than that.
 *
 * THE HOLD IS STOOD IN PAGE-SIDE ONLY: GET /api/v1/appearance/hold is answered open by Playwright's route interception
 * in this script's own browser contexts (separate from the smoke's and the journey's), so nothing on the server reads a
 * variable for it and the shipped server decides the hold as it always does.
 *
 * ON A FAILURE ONLY: a full-page screenshot of each failing combination is written to ./appearance-failures/ (the
 * workflow uploads that folder only when the job fails, kept 3 days), and none is written once 25 MB have been, the
 * number skipped said. Nothing is written on a green run, and no image is ever compared with a kept one.
 *
 * Usage:  node scripts/appearance_smoke.mjs [baseURL]     (CHROME_PATH names a browser to use instead of Playwright's)
 *   APPEARANCE_PARSE_ONLY=1      read the route table, print what would be loaded, start no browser
 *   APPEARANCE_SMOKE_SOURCE=f    read the route table from another copy of browser_smoke.mjs
 *   APPEARANCE_ROUTES=a,b        load only these routes (a run by hand; CI passes none)
 * Exit 0 = every check passed on every combination; 1 = a check failed, or the route table parsed to no route (nothing
 * examined is not a pass).
 */
import { readFileSync, readdirSync, statSync, mkdirSync, writeFileSync, appendFileSync, existsSync } from 'node:fs';
import { gzipSync } from 'node:zlib';

const BASE = process.argv[2] || process.env.APPEARANCE_BASE_URL || 'http://localhost:8010';
export const APPEARANCES = ['dark', 'light'];
export const WIDTHS = [375, 1280];
export const CHECKS = ['appearance', 'overflow', 'contrast', 'legibility', 'focus', 'motion', 'console'];
export const ENGINE_CHECKS = ['axe'];      // h., counted beside the seven
const SHOT_DIR = 'appearance-failures';
const SHOT_CAP = 25 * 1024 * 1024;
const HOLD_ROUTE = '**/api/v1/appearance/hold';

//  THE ROUTE TABLE, read before any browser starts (FU-920's rule): a table that parses to nothing is refused
const smokeSrc = readFileSync(process.env.APPEARANCE_SMOKE_SOURCE || new URL('./browser_smoke.mjs', import.meta.url), 'utf-8');
const table = /\nconst ROUTES = \[\n([\s\S]*?)\n\];/.exec(smokeSrc);
const parsed = table ? [...table[1].matchAll(/^\s*\[\s*'([^']+)'\s*,\s*\[([^\]]*)\]\s*\]\s*,?\s*$/gm)]
  .map((m) => [m[1], [...m[2].matchAll(/'([^']+)'/g)].map((x) => x[1])]) : [];
if (!parsed.length) {
  console.error('REFUSING: examined nothing - no route was parsed from browser_smoke.mjs\'s ROUTES table, so no page ' +
                'would be measured. That is not a pass.');
  process.exit(1);
}
const only = (process.env.APPEARANCE_ROUTES || '').split(',').map((s) => s.trim()).filter(Boolean);
const ROUTES = only.length ? parsed.filter(([r]) => only.includes(r)) : parsed;
const loads = ROUTES.length * APPEARANCES.length * WIDTHS.length;
if (process.env.APPEARANCE_PARSE_ONLY === '1') {
  console.log(`parsed ${parsed.length} route(s); would load ${ROUTES.length} route(s) x ${APPEARANCES.length} appearances x ` +
              `${WIDTHS.length} widths = ${loads} load(s); parse only, no browser started`);
  process.exit(0);
}

//  REGISTERED FINDINGS: a finding an open row of docs/FOLLOWUPS.json names (a row whose files include this script, its
//  text holding `appearance smoke: <check> <route or *> <dark, light or *> <375, 1280 or *>[ "<the text, as listed>"]`)
//  is listed with the row's title and does not fail the run; every other finding does. A contrast or legibility
//  finding is registered only with its text; a row cannot excuse every text of a page. An overflow finding is
//  registered only with the widest page the row accepts ("<px>"), so a wider one still fails (review of D02: a row
//  naming overflow at 375px alone excused a planted 2000px element).
const KEY = /`appearance smoke: ([a-z]+) (\S+) (dark|light|\*) (375|1280|\*)(?: "([^"`]*)")?`/g;
const keys = [];
try {
  const reg = JSON.parse(readFileSync(new URL('../docs/FOLLOWUPS.json', import.meta.url), 'utf-8'));
  for (const r of reg.items || []) {
    if (!r || r.status !== 'open' || !(r.files || []).includes('scripts/appearance_smoke.mjs')) continue;
    for (const m of `${r.title || ''} ${r.why || ''}`.matchAll(KEY)) {
      keys.push({ check: m[1], route: m[2], appearance: m[3], width: m[4], text: m[5], row: r.title });
    }
  }
} catch (e) {
  console.log(`  the register could not be read (${String(e).slice(0, 80)}): no finding is registered`);
}
function registeredBy(check, route, appearance, width, text) {
  const k = keys.find((k) => k.check === check && (check !== 'axe' || k.text !== undefined)
    && (k.route === '*' || k.route === route)
    && (k.appearance === '*' || k.appearance === appearance) && (k.width === '*' || k.width === String(width))
    && (check === 'overflow' ? k.text !== undefined && /^\d+$/.test(k.text) && Number(text) <= Number(k.text)
      : (k.text === undefined ? !['contrast', 'legibility'].includes(check) : k.text === text)));
  return k ? k.row : null;
}
const known = [];

const started = Date.now();
const { chromium } = await import('playwright');
const { standInQuranText } = await import('./qep_text_stood_in.mjs');
const { axeFindings, axeKeyText, axeSource, PLANTED } = await import('./a11y_axe.mjs');
const AXE = axeSource();
let axeMs = 0;
//  G80 (FU-3005) - its own Chromium connects nowhere outside this machine (scripts/check_browser_launch.mjs)
const { checkBrowserLaunch, keepPeersHere } = await import('./check_browser_launch.mjs');
const browser = await chromium.launch(checkBrowserLaunch({ args: ['--disable-dev-shm-usage'] }));
keepPeersHere(browser);           //  G80 review 1: a peer connection asks no STUN/TURN server (its UDP skips the proxy)
const failures = [];
const passed = Object.fromEntries([...CHECKS, ...ENGINE_CHECKS].map((c) => [c, 0]));
//  h. the engine's own leg first: a planted unlabelled control it must name, or the run fails
{
  const t0 = Date.now();
  const page = await browser.newPage();
  try {
    await page.setContent(PLANTED);
    const planted = await axeFindings(page, AXE);
    if (!planted.some((f) => f.rule === 'label' && f.target === '#planted-unlabelled')) {
      failures.push('planted: axe: the engine did not name the planted unlabelled control');
    }
  } catch (err) {
    failures.push(`planted: axe: the engine could not run: ${String(err).slice(0, 160)}`);
  } finally {
    await page.close();
  }
  axeMs += Date.now() - t0;
  console.log(`  ${'planted unlabelled control (axe)'.padEnd(36)} ${failures.length ? 'FAILED' : 'ok'}`);
}
const notMeasurable = { count: 0 };
let shotBytes = 0;
let shotsSkipped = 0;

//  c. and d., in the page: every visible text node, its colour composited over the layers behind it, and its size
function measureText() {
  const parse = (s) => {
    const m = /rgba?\(\s*([\d.]+)[,\s]+([\d.]+)[,\s]+([\d.]+)(?:\s*[,/]\s*([\d.]+%?))?\s*\)/.exec(s || '');
    if (!m) return null;
    let a = m[4] === undefined ? 1 : (m[4].endsWith('%') ? parseFloat(m[4]) / 100 : parseFloat(m[4]));
    return [parseFloat(m[1]), parseFloat(m[2]), parseFloat(m[3]), a];
  };
  const lin = (c) => { c /= 255; return c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4; };
  const lum = (c) => 0.2126 * lin(c[0]) + 0.7152 * lin(c[1]) + 0.0722 * lin(c[2]);
  const ratio = (a, b) => { const x = lum(a), y = lum(b); return (Math.max(x, y) + 0.05) / (Math.min(x, y) + 0.05); };
  const over = (top, under) => [0, 1, 2].map((i) => top[i] * top[3] + under[i] * (1 - top[3])).concat(1);
  const out = { measured: 0, failing: [], small: [], notMeasurable: 0 };
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  const seen = new Set();
  for (let n = walker.nextNode(); n; n = walker.nextNode()) {
    const el = n.parentElement;
    if (!el || seen.has(el) || !n.textContent.trim()) continue;
    seen.add(el);
    if (el.closest('svg, [aria-hidden="true"], script, style, noscript')) continue;
    const st = getComputedStyle(el);
    if (st.visibility === 'hidden' || st.display === 'none' || !el.getClientRects().length) continue;
    const r = el.getBoundingClientRect();
    if (r.width < 1 || r.height < 1) continue;
    let fade = 1;
    for (let p = el; p; p = p.parentElement) fade *= parseFloat(getComputedStyle(p).opacity || '1');
    if (fade < 0.05) continue;                                      // not drawn
    const size = parseFloat(st.fontSize);
    const label = `${el.tagName.toLowerCase()}${el.className && typeof el.className === 'string' ? '.' + el.className.trim().split(/\s+/).slice(0, 4).join('.') : ''}: "${n.textContent.trim().slice(0, 40)}"`;
    const said = n.textContent.trim().replace(/\s+/g, ' ').slice(0, 40);
    if (size < 12 - 0.01) out.small.push({ text: said, what: label, size });
    const fg = parse(st.color);
    if (!fg || fg[3] === 0 || st.webkitTextFillColor === 'transparent' || st.backgroundClip === 'text') { out.notMeasurable++; continue; }
    const layers = [];
    let base = null;
    let blocked = false;
    for (let p = el; p; p = p.parentElement) {
      const ps = getComputedStyle(p);
      if (ps.backgroundImage && ps.backgroundImage !== 'none') { blocked = true; break; }
      const bg = parse(ps.backgroundColor);
      if (bg && bg[3] > 0) {
        if (bg[3] >= 1) { base = bg; break; }
        layers.push(bg);
      }
    }
    if (blocked) { out.notMeasurable++; continue; }
    if (!base) base = parse(getComputedStyle(document.documentElement).backgroundColor) || [255, 255, 255, 1];
    if (base[3] < 1) base = over(base, [255, 255, 255, 1]);
    let bg = base;
    for (let i = layers.length - 1; i >= 0; i--) bg = over(layers[i], bg);
    const text = over([fg[0], fg[1], fg[2], fg[3] * fade], bg);
    const k = ratio(text, bg);
    const bold = parseInt(st.fontWeight, 10) >= 700;
    const floor = size >= 24 || (size >= 18.66 && bold) ? 3 : 4.5;
    out.measured++;
    if (k < floor) out.failing.push({ ratio: Math.round(k * 100) / 100, floor, what: label, text: said });
  }
  out.failing.sort((a, b) => a.ratio - b.ratio);
  return out;
}

async function shot(page, name) {
  if (shotBytes >= SHOT_CAP) { shotsSkipped++; return; }
  try {
    const png = await page.screenshot({ fullPage: true, timeout: 20_000 });
    if (shotBytes + png.length > SHOT_CAP) { shotsSkipped++; return; }
    mkdirSync(SHOT_DIR, { recursive: true });
    writeFileSync(`${SHOT_DIR}/${name}.png`, png);
    shotBytes += png.length;
  } catch (e) {
    shotsSkipped++;
  }
}

for (const appearance of APPEARANCES) {
  for (const width of WIDTHS) {
    const ctx = await browser.newContext({ viewport: { width, height: 900 }, reducedMotion: 'reduce' });
    await ctx.addInitScript((a) => {
      try { localStorage.setItem('ws:appearance', JSON.stringify({ v: 1, appearance: a })); } catch (e) { /* the page says it */ }
    }, appearance);
    await ctx.route(HOLD_ROUTE, (route) => route.fulfill({
      status: 200, contentType: 'application/json',
      body: JSON.stringify({ hold: 'stood-in', open: true, said: 'stood in by scripts/appearance_smoke.mjs, in its own browser only', basis: '' }),
    }));
    //  W-OUT (FU-3360) - the Qur'an text routes answered from the app's own captures in this browser only, so no load
    //  asks an outside source through the backend (scripts/qep_text_stood_in.mjs)
    await standInQuranText(ctx);
    const page = await ctx.newPage();
    for (const [route] of ROUTES) {
      const leg = `${route} ${appearance} ${width}px`;
      const errors = [];
      const onConsole = (msg) => { if (msg.type() === 'error') errors.push(msg.text().slice(0, 160)); };
      page.on('console', onConsole);
      const before = failures.length;
      const failed = new Set();
      //  one finding: registered (a row names it) or a failure of its check on this load
      const find = (check, text, detail) => {
        const row = registeredBy(check, route, appearance, width, text);
        if (row) { known.push(`${leg}: ${check}: ${detail} (registered: ${row})`); return; }
        failed.add(check);
        failures.push(`${leg}: ${check}: ${detail}`);
      };
      try {
        await page.goto(`${BASE}${route}`, { waitUntil: 'domcontentloaded', timeout: 45_000 });
        await page.waitForFunction(() => (document.querySelector('#root')?.innerText || '').trim().length > 40, null, { timeout: 30_000 });
        await page.evaluate(() => document.fonts.ready.then(() => true));
        //  a. the appearance the leg set, once the hold's answer is in
        const got = await page.waitForFunction((a) => document.documentElement.dataset.appearance === a, appearance, { timeout: 10_000 })
          .then(() => appearance).catch(() => page.evaluate(() => document.documentElement.dataset.appearance || '(none)'));
        if (got !== appearance) find('appearance', '', `the root draws ${got}`);
        await page.waitForTimeout(600);            // deferred renders settle (no animation runs: reduced motion)
        //  the colours drawn once the appearance changed at the hold's answer are measured, not the frames between: a
        //  class's colour transition (transition-all, duration-700) still running is waited for, up to 5 s (review of
        //  D02: a light button read mid-way from its dark colours, at a different ratio on each run)
        await page.waitForFunction(() => !document.getAnimations().some((a) => a.constructor.name === 'CSSTransition'
          && a.playState === 'running'), null, { timeout: 5_000 }).catch(() => {});
        //  b. overflow
        const o = await page.evaluate(() => ({ w: document.scrollingElement.scrollWidth, v: window.innerWidth }));
        if (o.w > o.v + 1) find('overflow', String(o.w), `the page is ${o.w}px wide in a ${o.v}px window`);
        //  c. contrast and d. legibility
        const t = await page.evaluate(measureText);
        notMeasurable.count += t.notMeasurable;
        if (!t.measured) find('contrast', '', 'no text node was measured');
        for (const f of t.failing) find('contrast', f.text, `${f.ratio} < ${f.floor} ${f.what}`);
        for (const f of t.small) find('legibility', f.text, `${f.what} at ${f.size}px`);
        //  e. focus: three presses of Tab, each focused element's ring against its own unfocused look
        await page.evaluate(() => { document.activeElement?.blur?.(); window.scrollTo(0, 0); });
        const rings = [];
        for (let i = 0; i < 3; i++) {
          await page.keyboard.press('Tab');
          rings.push(await page.evaluate((i) => {
            const el = document.activeElement;
            if (!el || el === document.body) return null;
            el.setAttribute('data-appearance-smoke-focus', String(i));
            const s = getComputedStyle(el);
            return { tag: el.tagName.toLowerCase(), ring: `${s.outlineStyle} ${s.outlineWidth} ${s.outlineColor}|${s.boxShadow}` };
          }, i));
        }
        const plain = await page.evaluate(() => {
          document.activeElement?.blur?.();
          return [...document.querySelectorAll('[data-appearance-smoke-focus]')].map((el) => {
            const s = getComputedStyle(el);
            const i = Number(el.getAttribute('data-appearance-smoke-focus'));
            el.removeAttribute('data-appearance-smoke-focus');
            return { i, ring: `${s.outlineStyle} ${s.outlineWidth} ${s.outlineColor}|${s.boxShadow}` };
          });
        });
        rings.forEach((r, i) => {
          if (!r) { find('focus', '', `press ${i + 1} focused nothing`); return; }
          const p = plain.find((x) => x.i === i);
          const shows = !/^none /.test(r.ring) || !/\|none$/.test(r.ring);
          if (!(shows && p && p.ring !== r.ring)) find('focus', '', `press ${i + 1} (${r.tag}) shows no focus ring`);
        });
        //  f. motion
        const loops = await page.evaluate(() => document.getAnimations().filter((a) => {
          const t = a.effect && a.effect.getComputedTiming ? a.effect.getComputedTiming() : {};
          const el = a.effect && a.effect.target;
          return a.playState === 'running' && t.iterations === Infinity && !(el && el.closest && el.closest('.animate-spin'));
        }).map((a) => `${a.animationName || a.constructor.name} on ${a.effect.target?.tagName?.toLowerCase() || '?'}`));
        for (const l of loops) find('motion', '', `an animation repeats forever under reduced motion: ${l}`);
        //  g. console
        for (const e of errors) find('console', '', e);
        //  h. the rule engine, on the same load
        const t0 = Date.now();
        for (const f of await axeFindings(page, AXE)) find('axe', axeKeyText(f), `${f.rule} (${f.impact}) ${f.target}: ${f.help}`);
        axeMs += Date.now() - t0;
      } catch (err) {
        find('measured', '', `the page could not be measured: ${String(err).slice(0, 160)}`);
      } finally {
        page.off('console', onConsole);
      }
      for (const c of [...CHECKS, ...ENGINE_CHECKS]) if (!failed.has(c) && !failed.has('measured')) passed[c]++;
      if (failures.length > before) await shot(page, `${route.replace(/[^a-z0-9]+/gi, '_')}-${appearance}-${width}`);
      console.log(`  ${leg.padEnd(36)} ${failures.length > before ? 'FAILED' : 'ok'}`);
    }
    await ctx.close();
  }
}
await browser.close();

const seconds = Math.round((Date.now() - started) / 1000);
const lines = [`Appearance checks: ${ROUTES.length} route(s) x ${APPEARANCES.length} appearances x ${WIDTHS.length} widths = ${loads} load(s), ${seconds} s`,
  ...[...CHECKS, ...ENGINE_CHECKS].map((c) => `  ${c}: passed on ${passed[c]} of ${loads} (a load passes a check with no finding a row does not name)`),
  `  axe (the rule engine, h.): ${Math.round(axeMs / 100) / 10} s of the ${seconds} s, the planted control's run included; its findings are findings, never a verdict on the pages`,
  `  registered findings (each named by an open row of docs/FOLLOWUPS.json): ${known.length}`,
  `  text not measurable (over a gradient or an image, or drawn transparent): ${notMeasurable.count} node(s), counted, never passed`];
if (shotBytes || shotsSkipped) lines.push(`  screenshots of failing combinations: ${Math.round(shotBytes / 1024)} KB written to ${SHOT_DIR}/, ${shotsSkipped} skipped (the 25 MB cap)`);
//  the production build's five largest chunks: lab figures on this runner, with the commit; nothing is asserted on them
const assets = new URL('../apps/workstation-superapp/dist/assets', import.meta.url).pathname;
const chunks = existsSync(assets) ? readdirSync(assets).filter((f) => /\.(js|css)$/.test(f)).map((f) => {
  const raw = readFileSync(`${assets}/${f}`);
  return { f, bytes: statSync(`${assets}/${f}`).size, gz: gzipSync(raw).length };
}).sort((a, b) => b.bytes - a.bytes).slice(0, 5) : [];
const commit = (process.env.GITHUB_SHA || '').slice(0, 12) || 'this tree';
lines.push(`Largest built chunks (lab figures, ${commit}; not a budget):`, ...chunks.map((c) => `  ${c.f}: ${c.bytes} bytes, ${c.gz} gzip`));
console.log(lines.join('\n'));
if (process.env.GITHUB_STEP_SUMMARY) {
  appendFileSync(process.env.GITHUB_STEP_SUMMARY, ['### Appearance checks (W2403)', '```', ...lines, '```', ''].join('\n'));
}
if (failures.length) {
  console.error(`\n${failures.length} failing check(s):\n` + failures.map((f) => `  - ${f}`).join('\n'));
  process.exit(1);
}
console.log('every check ran and passed on every combination');
