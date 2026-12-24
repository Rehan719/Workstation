/**
 * G105 (FU-2241; P11.7's MQ32) - THE ACCESSIBILITY RULE ENGINE OF THE APPEARANCE STEP. Findings, never compliance.
 *
 * axe-core (MPL-2.0) is used here on the Owner's word of 23 Dec 2026,
 * "yes approve axe-core for tests and allow the parse5 fix",
 * recorded as the Owner's in docs/LICENCE_ADMISSIONS.json: for TESTS ONLY. It is pinned exactly as a root
 * devDependency, read unmodified from node_modules/axe-core/axe.min.js and evaluated in each page the step already
 * loads (scripts/appearance_smoke.mjs, check h.); it never enters the app bundle, the backend or a runtime dependency
 * (scripts/capability_census.py licence_admission_problems; integration_tests/test_g105_axe_parse5.py).
 * Nothing is fetched: the engine is the installed file, and the page is the one the step loaded.
 *
 * Its rules are the WCAG 2.0 and 2.1 A and AA tags. colour-contrast is OFF here: the step's own contrast check (c.)
 * measures every text node, composited, at the app's own formula. A rule axe cannot decide ("incomplete") is not
 * listed and never passed. Each violation is a finding: its rule id, its impact and the element axe names.
 *
 * Usage:  node scripts/a11y_axe.mjs --planted   the leg's own check, in Chromium: a page with one planted unlabelled
 *         control beside its labelled twin. Exit 0 only when the engine names the planted control (rule "label") and
 *         nothing else; 1 otherwise (an engine that finds nothing on a planted control is not a pass).
 */
import { createRequire } from 'node:module';
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';

const require = createRequire(import.meta.url);
export const AXE_TAGS = ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa'];
export const AXE_RULES_OFF = { 'color-contrast': { enabled: false } };
export const PLANTED = '<!doctype html><html lang="en"><head><title>planted</title></head><body><main><h1>Planted</h1>'
  + '<input id="planted-unlabelled" type="text">'
  + '<label for="labelled-twin">Your name</label><input id="labelled-twin" type="text"></main></body></html>';

/** The text a finding is registered by (G105 review 1): its rule id AND the element axe names, so a row excuses the
 *  barriers it lists and no other: a new unlabelled field on a listed route, or a new scrolling region, still fails.
 *  A key's text cannot hold a double quote, so the element's double quotes are written as single ones. */
export function axeKeyText(f) {
  return `${f.rule} ${f.target}`.replace(/"/g, "'");
}

export function axeSource() {
  return readFileSync(require.resolve('axe-core/axe.min.js'), 'utf-8');
}

/** The violations axe finds in the page as loaded: [{rule, impact, target, help}]. The engine is evaluated in the
 *  page through the browser's own evaluate (a page's Content-Security-Policy is not asked to admit an inline script). */
export async function axeFindings(page, source = axeSource()) {
  await page.evaluate(source);
  return page.evaluate(async ({ tags, off }) => {
    if (!window.axe) throw new Error('axe-core did not load in the page');
    const r = await window.axe.run(document, { runOnly: { type: 'tag', values: tags }, rules: off,
      resultTypes: ['violations'] });
    return r.violations.flatMap((v) => v.nodes.map((n) => ({ rule: v.id, impact: v.impact || '',
      target: n.target.join(' ').slice(0, 120), help: v.help })));
  }, { tags: AXE_TAGS, off: AXE_RULES_OFF });
}

if (process.argv[1] && fileURLToPath(import.meta.url) === process.argv[1] && process.argv.includes('--planted')) {
  const started = Date.now();
  const { chromium } = await import('playwright');
  //  batch 3 landing: the planted leg's own Chromium is launched as G80's browser checks launch theirs (FU-3005: its
  //  proxy a closed port on this machine, its background services off; CHROME_PATH still honoured there)
  const { checkBrowserLaunch, keepPeersHere } = await import('./check_browser_launch.mjs');
  const browser = await chromium.launch(checkBrowserLaunch({ args: ['--disable-dev-shm-usage'] }));
  keepPeersHere(browser);
  let found = [];
  try {
    const page = await browser.newPage();
    await page.setContent(PLANTED);
    found = await axeFindings(page);
  } finally {
    await browser.close();
  }
  const ms = Date.now() - started;
  for (const f of found) console.log(`  axe: ${f.rule} (${f.impact}) ${f.target}: ${f.help}`);
  const named = found.filter((f) => f.rule === 'label' && f.target === '#planted-unlabelled');
  const other = found.filter((f) => !(f.rule === 'label' && f.target === '#planted-unlabelled'));
  if (named.length !== 1 || other.length) {
    console.error(`FAILED: the planted unlabelled control was ${named.length ? '' : 'NOT '}named` +
                  (other.length ? `, and ${other.length} other finding(s) were listed` : ''));
    process.exit(1);
  }
  console.log(`ok - axe named the planted unlabelled control and nothing on its labelled twin (${ms} ms)`);
}
