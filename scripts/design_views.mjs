/**
 * The design slice's eleven views, pictured (G156; P11.21 clause 4, FU-3446). The views and why they are these eleven are
 * docs/DESIGN_VIEWS.json's `views` and `basis`; this script draws each in light and dark, 1280 x 900, reduced motion.
 *
 *   node scripts/design_views.mjs --take FOLDER [baseURL]   writes the 22 pictures to FOLDER, which must be outside the
 *                                                           repository, and their digests to docs/DESIGN_VIEWS.json
 *   node scripts/design_views.mjs --check [baseURL]         draws them again, writes nothing, and fails where what is
 *                                                           drawn is not what the record says was pictured
 *
 * WHAT IS COMPARED. A picture's own sha256 finds that file again; it is never compared with a fresh picture, whose bytes
 * follow the machine's fonts (docs/DESIGN_SYSTEM.md section 5: no pixel baselines). The record's `drawn` is a digest of
 * what does not: the appearance the page took, its headings of the first two levels in order (numbers left out), and
 * the colours the page's ground, its words and its first heading are drawn in, with every design token in force. A --check that differs means that the
 * page changed since it was pictured: take the pictures again. The appearance checks (scripts/appearance_smoke.mjs),
 * which draw these pages on every Spine run, compare the same digest there.
 *
 * The app is run on a data folder made for this, with sign-in off, so no account, name or record of anyone is on a
 * page; the hold on the light theme and the Qur'an text routes are answered in this browser only, as in the appearance
 * checks. Nothing outside this machine is asked.
 */
import { createHash } from 'node:crypto';
import { mkdirSync, readFileSync, realpathSync, writeFileSync } from 'node:fs';
import { join, relative, resolve, isAbsolute } from 'node:path';
import { fileURLToPath } from 'node:url';

const ROOT = realpathSync(fileURLToPath(new URL('..', import.meta.url)));
const RECORD = join(ROOT, 'docs', 'DESIGN_VIEWS.json');
const THEMES = ['light', 'dark'];
const args = process.argv.slice(2);
const mode = args.shift();
const out = mode === '--take' ? args.shift() : null;
const BASE = args[0] || process.env.APPEARANCE_BASE_URL || 'http://localhost:8010';
if (!['--take', '--check'].includes(mode) || (mode === '--take' && !out)) {
  console.error('usage: node scripts/design_views.mjs --take FOLDER [baseURL] | --check [baseURL]');
  process.exit(2);
}
if (out) {
  mkdirSync(out, { recursive: true });
  const at = relative(ROOT, realpathSync(resolve(out)));
  if (!at || (!at.startsWith('..') && !isAbsolute(at))) {
    console.error('REFUSED: the pictures are kept outside the repository (P11.21 clause 4); name a folder elsewhere.');
    process.exit(2);
  }
}
const record = JSON.parse(readFileSync(RECORD, 'utf-8'));
if (!Array.isArray(record.views) || !record.views.length) {
  console.error('REFUSING: examined nothing - docs/DESIGN_VIEWS.json names no view, so no page would be drawn. That is not a pass.');
  process.exit(1);
}
const sha = (b) => createHash('sha256').update(b).digest('hex');
const { drawnOn, drawnDigest } = await import('./design_drawn.mjs');
const { chromium } = await import('playwright');
const { standInQuranText } = await import('./qep_text_stood_in.mjs');
const { checkBrowserLaunch, keepPeersHere } = await import('./check_browser_launch.mjs');
const browser = await chromium.launch(checkBrowserLaunch({ args: ['--disable-dev-shm-usage'] }));
keepPeersHere(browser);
const pictures = [];
const wrong = [];
for (const theme of THEMES) {
  const ctx = await browser.newContext({ viewport: { width: 1280, height: 900 }, reducedMotion: 'reduce' });
  await ctx.addInitScript((a) => {
    //  the first visit's tour marked seen (components/FirstRunTour.tsx), so a picture is of the page, not the tour over it
    try { localStorage.setItem('ws_tour_seen_v1', '1'); localStorage.setItem('ws:appearance', JSON.stringify({ v: 1, appearance: a })); } catch (e) { /* the check says it */ }
  }, theme);
  await ctx.route('**/api/v1/appearance/hold', (route) => route.fulfill({
    status: 200, contentType: 'application/json',
    body: JSON.stringify({ hold: 'stood-in', open: true, said: 'stood in by scripts/design_views.mjs, in its own browser only', basis: '' }),
  }));
  await standInQuranText(ctx);
  for (const v of record.views) {
    const page = await ctx.newPage();
    try {
      await page.goto(`${BASE}${v.route}`, { waitUntil: 'domcontentloaded', timeout: 45_000 });
      await page.waitForFunction((a) => document.documentElement.dataset.appearance === a
        && document.querySelector('main h1, main h2'), theme, { timeout: 30_000 });
      await page.mouse.move(0, 0);
      //  the page's own reads answered: its headings stay the same for a second and a half
      let seen = null;
      for (let same = 0, i = 0; same < 3 && i < 40; i++) {
        await page.waitForTimeout(500);
        const now = JSON.stringify(await page.evaluate(drawnOn));
        same = now === seen ? same + 1 : 0;
        seen = now;
      }
      const row = { view: v.id, theme, drawn: drawnDigest(JSON.parse(seen)) };
      if (out) {
        const file = `${v.id}-${theme}.jpg`;
        const shot = await page.screenshot({ type: 'jpeg', quality: 60, animations: 'disabled' });
        writeFileSync(join(out, file), shot);
        Object.assign(row, { file, bytes: shot.length, sha256: sha(shot) });
      } else {
        const kept = (record.pictures || []).find((p) => p.view === v.id && p.theme === theme);
        if (!kept) wrong.push(`${v.id} ${theme}: no picture is on record`);
        else if (kept.drawn !== row.drawn) wrong.push(`${v.id} ${theme}: the page is not the one pictured. Drawn now: ${seen.slice(0, 700)}`);
      }
      pictures.push(row);
      if (process.env.DESIGN_VIEWS_SAY === '1') console.log(`${v.id} ${theme} ${seen}`);
    } catch (e) {
      wrong.push(`${v.id} ${theme}: not drawn (${String(e).split('\n')[0].slice(0, 160)})`);
    } finally {
      await page.close();
    }
  }
  await ctx.close();
}
await browser.close();
if (out && !wrong.length) {
  record.pictures = pictures;
  record.taken_on = new Date().toISOString().slice(0, 10);
  writeFileSync(RECORD, `${JSON.stringify(record, null, 1)}\n`);
}
for (const w of wrong) console.error(`  ${w}`);
console.log(`design views: ${record.views.length} view(s) x ${THEMES.length} themes; ${pictures.length} drawn, ${wrong.length} wrong`
            + (out ? (wrong.length ? '; nothing recorded' : '; recorded') : ''));
process.exit(wrong.length || pictures.length !== record.views.length * THEMES.length || !pictures.length ? 1 : 0);
