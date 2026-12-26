/**
 * What a page of the design slice draws, said in what does not follow the machine (G156; P11.21 clause 4): read by
 * scripts/design_views.mjs, which takes the pictures, and by scripts/appearance_smoke.mjs, which draws the same pages on
 * every Spine run and compares this with the digest kept beside each picture (docs/DESIGN_VIEWS.json).
 */
import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';

export const drawnDigest = (d) => createHash('sha256').update(JSON.stringify(d)).digest('hex');

//  the digests on record for one route and theme's picture; null where the route is not one of the slice's views
export function pictured(route, theme) {
  const rec = JSON.parse(readFileSync(new URL('../docs/DESIGN_VIEWS.json', import.meta.url), 'utf-8'));
  const view = rec.views.find((v) => v.route === route);
  if (!view) return null;
  return { view: view.id, drawn: (rec.pictures.find((p) => p.view === view.id && p.theme === theme) || {}).drawn || null };
}

//  runs in the page
export function drawnOn() {
  //  second review of G156: what moves by itself is left out - an amount with its separators (999 to 1,000 and 5 to 5.50 read
  //  as a changed page), a date's month beside its number, and the day of the week - so the check is not red every day
  const month = '(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|June?|July?|Aug(?:ust)?|Sept?(?:ember)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)';
  const still = (t) => t.replace(/\d+(?:[.,:]\d+)*/g, '#')
    .replace(new RegExp(`# ${month}\\b|\\b${month} #`, 'g'), '#')
    .replace(/\b(?:Mon|Tues|Wednes|Thurs|Fri|Satur|Sun)day\b/g, '#')
    .replace(/\s+/g, ' ').trim();
  const look = (el, k) => (el ? getComputedStyle(el)[k] : null);
  const main = document.querySelector('main');
  const shown = [...main.querySelectorAll('h1, h2')].filter((h) => h.getClientRects().length);
  const names = new Set();
  for (const sheet of document.styleSheets) {
    for (const rule of sheet.cssRules) {
      for (const k of rule.selectorText && /:root|data-appearance/.test(rule.selectorText) ? rule.style : []) {
        if (k.startsWith('--')) names.add(k);
      }
    }
  }
  const root = getComputedStyle(document.documentElement);
  return {
    tokens: [...names].sort().map((k) => `${k} ${root.getPropertyValue(k).trim()}`),
    appearance: document.documentElement.dataset.appearance,
    ground: look(document.body, 'backgroundColor'),
    words: look(document.body, 'color'),
    heading: look(shown[0], 'color'),
    headings: shown.map((h) => `${h.tagName} ${still(h.textContent || '')}`),
  };
}
