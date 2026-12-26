/**
 * The appearance, measured on every Spine run (W2403, merged round D02; P11.7). Measured, never photographed.
 *
 * For each deep route of scripts/browser_smoke.mjs (its ROUTES table, read from that file as text by the parse below:
 * nothing is imported from it) x appearance {dark, light} x width {375, 1280}, in a browser whose device asks for
 * reduced motion, it loads the page and measures:
 *   a. APPEARANCE   - the root's data-appearance is the leg's (the choice is set before load, as a person's stored
 *                     choice is, and the light theme's hold is answered open by this page's own route stand-in);
 *   b. OVERFLOW     - no page-level horizontal overflow (the scrolling element is no wider than the window, +1px);
 *                     and (review of G144) nothing in the page column cut off past its edge: the column hides what is
 *                     wider than itself, so the window's own width never shows it;
 *   b2. REFLOW      - G144 (P11.14): each load at 375 is then drawn 320 pixels wide and measured again: no page-level
 *                     horizontal overflow there either (counted with b., named with 320px);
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
 *   i. PICTURED     - G156 (P11.21): at 1280, a page of the design slice's eleven views still draws what its kept picture
 *                     shows (scripts/design_drawn.mjs: its headings, colours and tokens, never its pixels); one that
 *                     does not is a finding, and `node scripts/design_views.mjs --take FOLDER` pictures them again.
 * G144 (P11.7) - BEFORE ANY ROUTE, THE CHECKS ARE RUN ON PLANTED DEFECTS: a page of this script's own with a text pair at
 * about 2:1, a 9px label, an element 2000px wide and an animation that repeats forever under reduced motion. When a check does not
 * name its own defect the run fails: a check that finds nothing is not a pass.
 * G144 (P11.14) - AND THE SHELL IN ARABIC AND URDU: in light and dark at 1280px, <html dir="rtl"> is drawn with the
 * navigation at the right of the page and the dock at its left, and in English the other way round.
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
export const REFLOW = 320;                 // b2., measured on the load at 375, drawn again at this width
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
const KEY = /`appearance smoke: ([a-z]+) (\S+) (dark|light|\*) (320|375|1280|\*)(?: "([^"`]*)")?`/g;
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
const { drawnOn, drawnDigest, pictured } = await import('./design_drawn.mjs');
const { axeFindings, axeKeyText, axeSource, PLANTED } = await import('./a11y_axe.mjs');
const AXE = axeSource();
let axeMs = 0;
//  G80 (FU-3005) - its own Chromium connects nowhere outside this machine (scripts/check_browser_launch.mjs)
const { checkBrowserLaunch, keepPeersHere } = await import('./check_browser_launch.mjs');
const browser = await chromium.launch(checkBrowserLaunch({ args: ['--disable-dev-shm-usage'] }));
keepPeersHere(browser);           //  G80 review 1: a peer connection asks no STUN/TURN server (its UDP skips the proxy)
const failures = [];
const picturedOn = { asked: 0, same: 0 };   // i., only the slice's eleven views in each theme, so counted apart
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
//  b. and f., in the page: the widths, and the animations that repeat forever (a spinner marks real work)
//  Review of G144: and what is cut off. The page column (main) hides what is wider than itself (overflow-x-hidden), so the
//  document never grows and a control past the column's edge could not be reached while the width above passed (the shell
//  hides what is past the window the same way): every text and every control that ends past its edge, main's or for the
//  shell the window's, is named, unless a box of its own inside it scrolls to it, or it is words a line inside the edge says
//  it shortens (an ellipsis).
const measureWidth = () => {
  const main = document.querySelector('main');
  const cut = [];
  const page = { left: 0, right: window.innerWidth };
  {
    const column = main ? main.getBoundingClientRect() : page;
    for (const el of document.body.querySelectorAll('*')) {
      const edge = main && main.contains(el) ? column : page;
      const says = /^(BUTTON|INPUT|SELECT|TEXTAREA|A)$/.test(el.tagName)
        || [...el.childNodes].some((n) => n.nodeType === 3 && n.textContent.trim());
      if (!says || !el.getClientRects().length || el.closest('svg, [aria-hidden="true"], .sr-only')) continue;
      if (getComputedStyle(el).visibility === 'hidden') continue;
      const r = el.getBoundingClientRect();
      if (r.width < 2 || (r.right <= edge.right + 1 && r.left >= edge.left - 1)) continue;
      let reached = false;
      for (let p = el.parentElement; p && p !== main && p !== document.body && !reached; p = p.parentElement) {
        const ps = getComputedStyle(p);
        reached = /auto|scroll/.test(ps.overflowX)
          || (ps.textOverflow === 'ellipsis' && !/^(BUTTON|INPUT|SELECT|TEXTAREA|A)$/.test(el.tagName) && p.getBoundingClientRect().right <= edge.right + 1);
      }
      if (!reached) cut.push(`${el.tagName.toLowerCase()} "${(el.textContent || el.getAttribute('aria-label') || el.getAttribute('placeholder') || '').trim().replace(/\s+/g, ' ').slice(0, 40)}" ${Math.round(Math.max(r.right - edge.right, edge.left - r.left))}px`);
    }
  }
  return { w: document.scrollingElement.scrollWidth, v: window.innerWidth, cut };
};
const measureLoops = () => document.getAnimations().filter((a) => {
  const t = a.effect && a.effect.getComputedTiming ? a.effect.getComputedTiming() : {};
  const el = a.effect && a.effect.target;
  return a.playState === 'running' && t.iterations === Infinity && !(el && el.closest && el.closest('.animate-spin'));
}).map((a) => `${a.animationName || a.constructor.name} on ${a.effect.target?.tagName?.toLowerCase() || '?'}`);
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

//  THE PLANTED DEFECTS (P11.7's ACCEPT): #b8b8b8 on white is about 2:1; each check must name its own
const DEFECTS = `<!doctype html><html><head><style>
  body { background: #ffffff; color: #111111; margin: 0; }
  #planted-pair { color: #b8b8b8; font-size: 16px; }
  #planted-small { font-size: 9px; }
  #planted-wide { width: 2000px; height: 10px; }
  #planted-main { width: 300px; overflow-x: hidden; }
  #planted-cut { margin-left: 400px; width: 90px; }
  @keyframes planted-pulse { 50% { opacity: 0.4; } }
  #planted-pulse { animation: planted-pulse 1s infinite; }
</style></head><body><p id="planted-pair">planted pair</p><p id="planted-small">planted small</p><div id="planted-wide"></div><p id="planted-pulse">planted pulse</p><main id="planted-main"><button id="planted-cut">planted cut</button></main></body></html>`;
{
  const own = await browser.newContext({ viewport: { width: 1280, height: 900 }, reducedMotion: 'reduce' });
  const page = await own.newPage();   // the script's own page: it asks no route
  const before = failures.length;
  try {
    await page.setContent(DEFECTS);
    const t = await page.evaluate(measureText);
    const w = await page.evaluate(measureWidth);
    const loops = await page.evaluate(measureLoops);
    if (!t.failing.some((f) => f.text === 'planted pair' && f.ratio < 2.2)) failures.push('planted: contrast: the 2:1 text pair was not named');
    if (!t.small.some((f) => f.text === 'planted small')) failures.push('planted: legibility: the 9px label was not named');
    if (!(w.w > w.v + 1)) failures.push('planted: overflow: the 2000px element was not named');
    if (!w.cut.some((c) => c.includes('planted cut'))) failures.push('planted: overflow: the control past the page column\'s edge was not named');
    if (!loops.some((l) => l.startsWith('planted-pulse'))) failures.push('planted: motion: the endless animation was not named');
  } catch (err) {
    failures.push(`planted: the defects could not be measured: ${String(err).slice(0, 160)}`);
  } finally {
    await own.close();
  }
  console.log(`  ${'planted pair, size, width and motion'.padEnd(36)} ${failures.length > before ? 'FAILED' : 'ok'}`);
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
      const find = (check, text, detail, at = width) => {
        const row = registeredBy(check, route, appearance, at, text);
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
        //  i. the design slice's picture of this page, on the load at its width; its own reads are given time to answer
        const kept = width === WIDTHS[1] ? pictured(route, appearance) : null;
        if (kept) {
          let now = null;
          for (let i = 0; i < 20 && now !== kept.drawn; i++) {
            if (i) await page.waitForTimeout(400);
            now = drawnDigest(await page.evaluate(drawnOn));
          }
          picturedOn.asked++;
          if (now === kept.drawn) picturedOn.same++;
          else find('pictured', '', `${kept.drawn ? 'this page changed since' : 'no'} picture ${kept.view} was taken: node scripts/design_views.mjs --take FOLDER`);
        }
        //  b. overflow
        const o = await page.evaluate(measureWidth);
        if (o.w > o.v + 1) find('overflow', String(o.w), `the page is ${o.w}px wide in a ${o.v}px window`);
        if (o.cut.length) find('overflow', '', `cut off past the page's edge: ${o.cut.slice(0, 5).join('; ')} (${o.cut.length})`);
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
        const loops = await page.evaluate(measureLoops);
        for (const l of loops) find('motion', '', `an animation repeats forever under reduced motion: ${l}`);
        //  g. console
        for (const e of errors) find('console', '', e);
        //  h. the rule engine, on the same load
        const t0 = Date.now();
        for (const f of await axeFindings(page, AXE)) find('axe', axeKeyText(f), `${f.rule} (${f.impact}) ${f.target}: ${f.help}`);
        axeMs += Date.now() - t0;
        //  b2. the same page at 320px, last: the shell reflows and nothing makes the page scroll sideways
        if (width === WIDTHS[0]) {
          await page.setViewportSize({ width: REFLOW, height: 900 });
          await page.waitForTimeout(200);
          const n = await page.evaluate(measureWidth);
          if (n.v !== REFLOW) find('overflow', '', `the window was ${n.v}px, not ${REFLOW}px, so nothing was measured there`);
          else if (n.w > n.v + 1) find('overflow', String(n.w), `the page is ${n.w}px wide in a ${n.v}px window`, REFLOW);
          if (n.v === REFLOW && n.cut.length) find('overflow', '', `cut off past the page's edge: ${n.cut.slice(0, 5).join('; ')} (${n.cut.length})`, REFLOW);
        }
      } catch (err) {
        find('measured', '', `the page could not be measured: ${String(err).slice(0, 160)}`);
      } finally {
        page.off('console', onConsole);
      }
      for (const c of [...CHECKS, ...ENGINE_CHECKS]) if (!failed.has(c) && !failed.has('measured')) passed[c]++;
      if (failures.length > before) await shot(page, `${route.replace(/[^a-z0-9]+/gi, '_')}-${appearance}-${width}`);
      console.log(`  ${leg.padEnd(36)} ${failures.length > before ? 'FAILED' : 'ok'}`);
      if (width === WIDTHS[0]) await page.setViewportSize({ width, height: 900 });
    }
    await ctx.close();
  }
}
//  G144 (P11.14) - the shell mirrored: where the navigation and the dock are drawn beside the page
let mirroredOk = 0;
const MIRRORED = [['en', 'dark'], ['ar', 'dark'], ['ar', 'light'], ['ur', 'dark']];
for (const [lang, appearance] of MIRRORED) {
  const leg = `/ ${appearance} 1280px in ${lang}`;
  const ctx = await browser.newContext({ viewport: { width: 1280, height: 900 }, reducedMotion: 'reduce' });
  try {
    await ctx.addInitScript(([l, a]) => {
      try {
        localStorage.setItem('ws_user_prefs_v1', JSON.stringify({ language: l }));
        localStorage.setItem('ws:appearance', JSON.stringify({ v: 1, appearance: a }));
      } catch (e) { /* the page says it */ }
    }, [lang, appearance]);
    await ctx.route(HOLD_ROUTE, (route) => route.fulfill({ status: 200, contentType: 'application/json',
      body: JSON.stringify({ hold: 'stood-in', open: true, said: 'stood in by scripts/appearance_smoke.mjs, in its own browser only', basis: '' }) }));
    await standInQuranText(ctx);
    const page = await ctx.newPage();
    await page.goto(`${BASE}/`, { waitUntil: 'domcontentloaded', timeout: 45_000 });
    await page.waitForFunction((l) => document.documentElement.getAttribute('lang') === l
      && !!document.querySelector('[data-testid="shell-dock"]') && !!document.querySelector('nav[aria-label="Main navigation"]'), lang, { timeout: 30_000 });
    await page.waitForTimeout(400);
    const at = await page.evaluate(() => {
      const mid = (q) => { const r = document.querySelector(q)?.getBoundingClientRect(); return r && r.width > 0 ? r.left + r.width / 2 : null; };
      return { dir: document.documentElement.getAttribute('dir'), nav: mid('nav[aria-label="Main navigation"]'),
        page: mid('main'), dock: mid('[data-testid="shell-dock"]'), w: document.scrollingElement.scrollWidth, v: window.innerWidth };
    });
    const rtl = lang !== 'en';
    const right = at.nav !== null && at.page !== null && at.dock !== null && at.dir === (rtl ? 'rtl' : 'ltr')
      && (rtl ? at.dock < at.page && at.page < at.nav : at.nav < at.page && at.page < at.dock) && at.w <= at.v + 1;
    if (right) mirroredOk++;
    else failures.push(`${leg}: mirrored: the shell is drawn ${JSON.stringify(at)}`);
    console.log(`  ${leg.padEnd(36)} ${right ? 'ok' : 'FAILED'}`);
  } catch (err) {
    failures.push(`${leg}: mirrored: the shell could not be measured: ${String(err).slice(0, 160)}`);
  } finally {
    await ctx.close();
  }
}
await browser.close();

const seconds = Math.round((Date.now() - started) / 1000);
const lines = [`Appearance checks: ${ROUTES.length} route(s) x ${APPEARANCES.length} appearances x ${WIDTHS.length} widths = ${loads} load(s), ${seconds} s`,
  ...[...CHECKS, ...ENGINE_CHECKS].map((c) => `  ${c}: passed on ${passed[c]} of ${loads} (a load passes a check with no finding a row does not name)`),
  `  reflow: each load at ${WIDTHS[0]}px drawn again at ${REFLOW}px, its overflow counted with overflow above`,
  `  mirrored: the navigation and the dock on their sides on ${mirroredOk} of ${MIRRORED.length} (English, Arabic, Urdu)`,
  `  axe (the rule engine, h.): ${Math.round(axeMs / 100) / 10} s of the ${seconds} s, the planted control's run included; its findings are findings, never a verdict on the pages`,
  `  registered findings (each named by an open row of docs/FOLLOWUPS.json): ${known.length}`,
  `  pictured: ${picturedOn.same} of ${picturedOn.asked} views of the design slice keep the headings, colours and tokens of their kept picture (a changed layout or body text is not seen here)`,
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
