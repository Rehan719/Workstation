/**
 * The adult memorisation journey, driven end to end (W1774, merged round M24; P5.17, FU-1924, the restart's round R4).
 *
 * At phone width (375px) and desktop width (1280px), KEYBOARD ONLY (Tab, Enter, Space and the arrow keys; nothing is
 * clicked), on the Quran page's memorisation tab (/qep?tab=mem), every control found by its role and accessible name (so each step checks the
 * control's accessible name), a learner:
 *   1. find a valid passage        - names surah 1, ayah 1 on the hidden-verse card and begins
 *   2. edition and coverage        - the card says the edition, how many words are shown, the credit and the source's
 *                                    juz and page
 *   3. hidden recall               - the verse stays hidden; a written recall is typed and compared, and the card shows
 *                                    the answer
 *   4. listen from the hidden card - the reference player on the hidden-verse card names the reciter and the riwayah
 *                                    (or says it is not declared), the speed is chosen with the arrow keys, and the
 *                                    verse is still hidden
 *   5. reveal the sourced text     - the whole verse as the route sends it
 *   6. lessons about this verse    - the server's sentence (none is approved yet)
 *   7. mark a trouble spot         - ayaat 2 to 3 of the surah become review cards
 *   8. return from the due card    - the due verse opens on the review card with its source
 * and the three failure cases, each said on the card where it was met:
 *   F1 an invalid reference        - ayah 8 of surah 1 (the route's 422)
 *   F2 a missing verse             - a verse whose text the source did not give and nothing caches (the route's 503)
 *   F3 a source outage             - the recitation publisher not configured (the route's 503)
 *
 * and, at phone width, the font (G191, W3535, FU-3541): on the revealed verse the browser itself is asked which font drew
 * it; then the same element is given every character the pinned text uses, each once and in no order of the text. Both
 * are drawn by the platform's own file and by nothing else, and the page's line says that no scholar has looked. A BLIND
 * goes first: with the font's file refused, the same check must say no, and the line must say what a device may leave out.
 *
 * THE PUBLISHER IS STOOD IN BY CAPTURES: the routes that would reach the Quran text source or the recitation publisher
 * are answered in the browser from the app's own captured answers (HifzPractice.listen.fixture.json and
 * QEPStudio.consent.fixture.json, placeholder words for every verse and made-up reciters on an .invalid host, so no Quran
 * text and no real address is kept); every other request goes to the backend at the base URL (a sandbox: CI's own
 * backend, AI_DISABLE_LOCAL=1, no credential). No credential is used anywhere, and nothing here plays audio from
 * anywhere: the stood-in address is never fetched (the player loads nothing before play, and play is not pressed).
 *
 * Usage:  node scripts/qep_journey.mjs [baseURL]      (CHROME_PATH names a browser to use instead of Playwright's)
 * Exit 0 = every step at both widths; 1 = a step failed (its name, its width and what was seen); 2 = nothing examined
 * (a fixture could not be read).
 */
import { readFileSync } from 'node:fs';

const BASE = process.argv[2] || process.env.JOURNEY_BASE_URL || 'http://localhost:8010';
const SRC = 'apps/workstation-superapp/src/components/';
export const WIDTHS = [375, 1280];
export const STEPS = ['find a valid passage', 'edition and coverage', 'hidden recall', 'listen from the hidden card',
  'reveal the sourced text', 'lessons about this verse', 'mark a trouble spot', 'return from the due card'];
export const FAILURES = ['an invalid reference (422)', 'a missing verse (503)', 'a source outage (503)'];

let listen, studio;
try {
  listen = JSON.parse(readFileSync(SRC + 'HifzPractice.listen.fixture.json', 'utf-8'));
  studio = JSON.parse(readFileSync(SRC + 'QEPStudio.consent.fixture.json', 'utf-8'));
} catch (e) {
  console.error(`JOURNEY examined nothing: a capture could not be read (${e.message})`);
  process.exit(2);
}

//  the captured audio answer carries no timings (no tracked file holds a publisher's saved shape): made-up ones for
//  1:1, six word positions, as its placeholder verse has six words
const TIMED = { verse_key: '1:1', from_ms: 1000, to_ms: 7000, words: [1, 2, 3, 4, 5, 6].map(i => ({ word: i, from_ms: 1000 * i, to_ms: 1000 * (i + 1) })) };
const AUDIO_1_1 = { status: listen.audio_1_1_matched.status, body: { ...listen.audio_1_1_matched.body, verses: [TIMED] } };
//  each stood-in route: the captured answer the app's own route gave (made-up words, no Quran text)
let scheduled = false;
function stoodIn(method, path, query) {
  const q = new URLSearchParams(query);
  if (method === 'GET' && path === '/api/v1/qep/hifz/practice/1/1') return q.get('reveal') === 'true' ? listen.reveal_1_1 : listen.hidden_1_1;
  if (method === 'GET' && path === '/api/v1/qep/hifz/practice/1/8') return listen.hidden_1_8;
  if (method === 'GET' && path === '/api/v1/qep/hifz/practice/2/1') return listen.hidden_2_1;
  if (method === 'POST' && path === '/api/v1/qep/tajweed/analyse') return listen.recall_1_1;
  if (method === 'GET' && path === '/api/v1/qep/recitation/reciters') return listen.reciters;
  if (method === 'GET' && path === '/api/v1/qep/recitation/audio/1') return AUDIO_1_1;
  if (method === 'GET' && path === '/api/v1/qep/recitation/audio/2') return listen.audio_outage;
  if (method === 'GET' && path === '/api/v1/qep/lessons') return listen.lessons_1_1;
  if (method === 'POST' && path === '/api/v1/qep/hifz/schedule') { scheduled = true; return studio.scheduled; }
  if (method === 'GET' && path.startsWith('/api/v1/qep/hifz/progress/')) {
    return scheduled ? studio.progress : { status: 200, body: { ...studio.progress.body, due_today: 0, due_refs: [], due_passages: [] } };
  }
  if (method === 'GET' && path === '/api/v1/qep/ayah/1/2') return studio.ayah_1_2;
  return null;
}

//  G80 (FU-2993) - every other Qur'an text route the page asks (the studio's surah list) is answered from the app's own
//  captures as the smoke and the appearance checks answer it (scripts/qep_text_stood_in.mjs): it reaches no backend,
//  so the backend asks the text source nothing (it asked it, and answered 503, on each width)
const { capturedAnswers, answerFor } = await import('./qep_text_stood_in.mjs');
const TEXT = capturedAnswers();
const textAnswered = [];

const { chromium } = await import('playwright');
//  --disable-dev-shm-usage: a container's small shared memory crashed the page mid-run (found driving it, 29 Nov)
//  G80 (FU-3005) - its own Chromium connects nowhere outside this machine (scripts/check_browser_launch.mjs)
const { checkBrowserLaunch, keepPeersHere } = await import('./check_browser_launch.mjs');
const browser = await chromium.launch(checkBrowserLaunch({ args: ['--disable-dev-shm-usage'] }));
keepPeersHere(browser);           //  G80 review 1: a peer connection asks no STUN/TURN server (its UDP skips the proxy)
const failed = [];

async function run(width) {
  scheduled = false;
  const ctx = await browser.newContext({ viewport: { width, height: width < 600 ? 812 : 800 }, serviceWorkers: 'block' });
  const page = await ctx.newPage();
  page.setDefaultTimeout(8000);
  await page.route('**/api/**', async route => {
    const u = new URL(route.request().url());
    let a = stoodIn(route.request().method(), u.pathname, u.search);
    if (!a) {
      a = answerFor(route.request().method(), u.pathname, TEXT);
      if (a) textAnswered.push(u.pathname);
    }
    if (!a) return route.continue();
    return route.fulfill({ status: a.status, contentType: 'application/json', body: JSON.stringify(a.body) });
  });
  //  the stood-in audio address is never fetched; a request to it fails the run
  await page.route('**/*.invalid/**', route => { failed.push(`${width}px: the player fetched audio before play`); return route.abort(); });

  //  KEYBOARD ONLY: Tab (Shift+Tab back) until the control found by its role and accessible name has the focus
  //  a control is looked for on the card it belongs to (both cards carry the same player), or on the page
  const control = (role, name, on = page) => on.getByRole(role, { name, exact: true }).first();
  const card = () => page.getByTestId('hifz-hidden');
  async function focus(role, name, on = page) {
    const el = control(role, name, on);
    await el.waitFor({ state: 'visible' });
    const label = await el.evaluate(n => n.getAttribute('aria-label') || n.textContent || '');
    if (!label.trim()) throw new Error(`${role} "${name}" has no accessible name`);
    for (let i = 0; i < 400; i++) {
      if (await el.evaluate(n => n === document.activeElement)) return el;
      await page.keyboard.press('Tab');
    }
    throw new Error(`${role} "${name}" was never reached with Tab`);
  }
  async function press(role, name, key = 'Enter', on = page) { await focus(role, name, on); await page.keyboard.press(key); }
  async function typeInto(role, name, text) {
    await focus(role, name);
    await page.keyboard.press('ControlOrMeta+A');
    await page.keyboard.type(text);
  }
  const said = id => page.getByTestId(id).first().textContent();
  async function step(name, fn) {
    try { await fn(); console.log(`JOURNEY ${width}px ok: ${name}`); }
    catch (e) { failed.push(`${width}px ${name}: ${String(e.message).split('\n').slice(0, process.env.JOURNEY_VERBOSE ? 12 : 1).join(' / ')}`); console.log(`JOURNEY ${width}px FAILED: ${name}`); }
  }
  const expect = (ok, what) => { if (!ok) throw new Error(what); };

  await page.goto(BASE + '/qep?tab=mem', { waitUntil: 'domcontentloaded' });
  await page.getByTestId('hifz-practice').waitFor();
  //  a first visit opens the platform's welcome tour, which holds the focus: a keyboard user leaves it by its Close button
  await step('leave the welcome tour', async () => {
    const close = page.getByRole('button', { name: 'Close', exact: true });
    try { await close.first().waitFor({ state: 'visible', timeout: 4000 }); } catch { return; }
    for (let i = 0; i < 4 && await close.count(); i++) await press('button', 'Close');
    expect(!(await close.count()), 'the tour did not close');
  });
  const h = listen.hidden_1_1.body;

  await step(STEPS[0], async () => {
    await typeInto('spinbutton', 'Surah', '1');
    await typeInto('spinbutton', 'Ayah', '1');
    await press('button', 'Begin');
    await page.getByTestId('hifz-hidden').waitFor();
  });
  await step(STEPS[1], async () => {
    const count = await said('hifz-hidden-count');
    expect(count.includes(h.edition) && count.includes(`of ${h.total_words} words shown`), `the card said "${count}"`);
    expect((await said('hifz-hidden-credit')) === h.credit, 'the credit is not the answer\'s');
    expect((await said('hifz-hidden-juz-page')).includes(h.juz_page_basis), 'the juz and page are not the answer\'s');
  });
  await step(STEPS[2], async () => {
    expect(!(await said('hifz-hidden-text')).includes(listen.reveal_1_1.body.text.split(' ').slice(-1)[0]), 'the verse was shown');
    //  abjad letters only, built from their code points: no verse is typed
    await typeInto('textbox', 'Your written recall of this verse', String.fromCodePoint(0x0627, 0x0628, 0x062C, 0x062F));
    await press('button', 'Compare my written recall');
    await page.getByTestId('hifz-recall').waitFor();
    expect((await said('hifz-recall-reason')) === listen.recall_1_1.body.comparison.reason, 'the recall answer is not the route\'s');
  });
  await step(STEPS[3], async () => {
    const hidden = await said('hifz-hidden-text');
    await press('button', 'Listen to a reference recitation', 'Enter', card());
    await card().getByTestId('listen-reciter').waitFor();
    const r = listen.reciters.body.reciters[0];
    const who = await card().getByTestId('listen-reciter').textContent();
    expect(who.includes(r.name) && who.includes('not declared'), 'the reciter or the riwayah is not said');
    await focus('combobox', 'Playback speed', card());
    await page.keyboard.press('ArrowDown');
    expect((await control('combobox', 'Playback speed', card()).inputValue()) !== '1', 'the speed did not move with the arrow key');
    expect((await said('hifz-hidden-text')) === hidden, 'listening revealed the verse');
  });
  await step(STEPS[4], async () => {
    await press('button', 'Show the whole verse');
    await page.waitForFunction(t => document.querySelector('[data-testid="hifz-hidden-text"]')?.textContent?.includes(t),
      listen.reveal_1_1.body.text);
  });
  await step(STEPS[5], async () => {
    await press('button', 'Lessons about this verse', 'Enter', card());
    await page.getByTestId('hifz-lessons-said').waitFor();
    expect((await said('hifz-lessons-said')) === listen.lessons_1_1.body.said, 'the lessons sentence is not the server\'s');
  });
  await step(STEPS[6], async () => {
    await typeInto('spinbutton', 'Trouble spot: first ayah', '2');
    await typeInto('spinbutton', 'Trouble spot: last ayah', '3');
    await press('button', 'Make cards for this spot (SM-2)');
    await control('button', '1:2').waitFor();
  });
  await step(STEPS[7], async () => {
    await press('button', '1:2');
    await page.getByTestId('review-provenance').waitFor();
    expect((await said('review-provenance')).includes(studio.ayah_1_2.body.edition), 'the review card does not say its source');
  });
  await step(FAILURES[0], async () => {
    await typeInto('spinbutton', 'Ayah', '8');
    await press('button', 'Begin');
    await page.waitForFunction(t => document.querySelector('[data-testid="hifz-hidden-error"]')?.textContent?.includes(t), listen.hidden_1_8.body.detail);
  });
  await step(FAILURES[1], async () => {
    await typeInto('spinbutton', 'Surah', '2');
    await typeInto('spinbutton', 'Ayah', '1');
    await press('button', 'Begin');
    await page.waitForFunction(t => document.querySelector('[data-testid="hifz-hidden-error"]')?.textContent?.includes(t), listen.hidden_2_1.body.detail);
  });
  await step(FAILURES[2], async () => {
    //  2:1 has no text, so the hidden card holds 1:1 again and the review card is asked for 2's recitation instead:
    //  the page under test is the hidden card's own player, re-opened on a verse of surah 2 with its text stood in
    await page.route('**/api/v1/qep/hifz/practice/2/1', route => route.fulfill({ status: 200, contentType: 'application/json',
      body: JSON.stringify({ ...listen.hidden_1_1.body, ref: '2:1' }) }));
    await press('button', 'Begin');
    await page.getByTestId('hifz-hidden').waitFor();
    await press('button', 'Listen to a reference recitation', 'Enter', card());
    await page.waitForFunction(t => document.querySelector('[data-testid="hifz-hidden"] [data-testid="listen-refusal"]')?.textContent?.includes(t),
      listen.audio_outage.body.detail);
  });
  await ctx.close();
}

//  G191 - which font drew the verse, as the browser reports it (never as the stylesheet asks for it)
const FONT = 'Scheherazade New';
let characters = [];
try {
  const pinned = readFileSync('docs/quran/tanzil-uthmani-v1.1.txt', 'utf-8').split('\n').map(l => l.split('|'));
  const used = new Set(pinned.filter(p => p.length === 3 && /^\d+$/.test(p[0])).flatMap(p => [...p[2].trim()]));
  characters = [...used].filter(c => c !== ' ').sort();
} catch { /* said below: none examined is a failure */ }
async function fontRun(refused) {
  scheduled = false;
  const ctx = await browser.newContext({ viewport: { width: WIDTHS[0], height: 812 }, serviceWorkers: 'block' });
  const page = await ctx.newPage();
  page.setDefaultTimeout(8000);
  let asked = 0;
  await page.route('**/*.woff2', route => { asked += 1; return refused ? route.abort() : route.continue(); });
  await page.route('**/api/**', route => {
    const u = new URL(route.request().url());
    const a = stoodIn(route.request().method(), u.pathname, u.search) || answerFor(route.request().method(), u.pathname, TEXT);
    return a ? route.fulfill({ status: a.status, contentType: 'application/json', body: JSON.stringify(a.body) }) : route.continue();
  });
  await page.goto(BASE + '/qep?tab=mem', { waitUntil: 'domcontentloaded' });
  await page.getByTestId('hifz-practice').waitFor();
  const close = page.getByRole('button', { name: 'Close', exact: true });
  const type = async (el, key) => { await el.focus(); await page.keyboard.press('ControlOrMeta+A'); await page.keyboard.press(key); };
  try { await close.first().waitFor({ state: 'visible', timeout: 4000 }); await type(close.first(), 'Enter'); } catch { /* no tour */ }
  for (const name of ['Surah', 'Ayah']) await type(page.getByRole('spinbutton', { name, exact: true }).first(), '1');
  await type(page.getByRole('button', { name: 'Begin', exact: true }).first(), 'Enter');
  const verse = page.getByTestId('hifz-hidden-text');
  await verse.waitFor();
  await page.waitForFunction(() => [...document.fonts].some(f => f.family.includes('Scheherazade') && (f.status === 'loaded' || f.status === 'error')));
  const cdp = await ctx.newCDPSession(page);
  await cdp.send('DOM.enable'); await cdp.send('CSS.enable');
  //  asked once the page has drawn again: in the frame where the font arrives the browser can name no font at all. An empty
  //  answer is asked again, for 3 s at most, and is a failure after that; an answer with any other font in it is taken as it is
  const fonts = async () => {
    for (let i = 0; ; i += 1) {
      await page.evaluate(() => new Promise(done => { requestAnimationFrame(() => requestAnimationFrame(() => done())); }));
      const { root } = await cdp.send('DOM.getDocument');
      const { nodeId } = await cdp.send('DOM.querySelector', { nodeId: root.nodeId, selector: '[data-testid="hifz-hidden-text"]' });
      const said = nodeId ? (await cdp.send('CSS.getPlatformFontsForNode', { nodeId })).fonts : [];
      if (said.length || i >= 30) return said;
      await page.waitForTimeout(100);
    }
  };
  const ours = f => f.length === 1 && f[0].isCustomFont && f[0].familyName === FONT && f[0].glyphCount > 0;
  const onPage = await fonts();
  await page.waitForTimeout(100);
  const line = page.getByTestId('hifz-hidden').getByTestId('screen-font-note');
  const says = await line.getAttribute('data-font');
  await verse.evaluate((n, cs) => { n.textContent = cs.map(c => (/\p{M}/u.test(c) ? String.fromCodePoint(0x628) + c : c)).join(' '); }, characters);
  const every = await fonts();
  await ctx.close();
  return { ok: ours(onPage) && ours(every), says, asked, seen: [...onPage, ...every].map(f => f.familyName + (f.isCustomFont ? ' (carried)' : ' (the device\'s)')) };
}
async function theFont() {
  if (characters.length < 60) return failed.push(`the font: ${characters.length} characters of the pinned text could be read, so nothing was examined`);
  try {
    const blind = await fontRun(true);
    if (blind.ok || blind.says !== 'not' || !blind.asked) failed.push(`the font's blind: with the file refused the check said ${blind.ok}, the line "${blind.says}"`);
    const real = await fontRun(false);
    if (!real.ok || real.says !== 'drawn') failed.push(`the font: drawn by ${real.seen.join(', ') || 'nothing'}, the line "${real.says}"`);
    else console.log(`JOURNEY ok: the verse and each of ${characters.length} characters are drawn by the carried font and no other; with its file refused the check says so`);
  } catch (e) { failed.push(`the font: ${String(e.message).split('\n')[0]}`); }
}

for (const w of WIDTHS) await run(w);
await theFont();
await browser.close();
if (failed.length) {
  console.error(`JOURNEY failed: ${failed.length} step(s)\n  ` + failed.join('\n  '));
  process.exit(1);
}
console.log(`  the Qur'an text routes were answered from captures ${textAnswered.length} time(s) beside the journey's own`);
console.log(`JOURNEY ok: ${STEPS.length} steps and ${FAILURES.length} failure cases at ${WIDTHS.join('px and ')}px, keyboard only`);
