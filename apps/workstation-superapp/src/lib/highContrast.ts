//  W1776 (merged round M29; P5.17) - HIGH CONTRAST, the learner's own setting (Settings, userPrefs'
//  highContrast; hold H27). When on, the class below is put on the document's root element and these variables are
//  set there; index.css draws the whole app's text, surfaces and borders from them (the Quran platform's pages
//  included). Every text pair the theme draws is listed, and each meets the stated ratio (WCAG 2.2 1.4.6, enhanced
//  contrast, 7:1), computed by contrastRatio below and checked by the test that reads this file.
export const HIGH_CONTRAST_CLASS = 'ws-high-contrast';
export const STATED_RATIO = 7;

export const HIGH_CONTRAST: Record<string, string> = {
  '--hc-bg': '#000000',
  '--hc-surface': '#111111',
  '--hc-text': '#ffffff',
  '--hc-text-dim': '#e6e6e6',
  '--hc-accent': '#ffe066',
  '--hc-link': '#9fd8ff',
  '--hc-alert': '#ffb3b3',
  '--hc-ok': '#a8f0c6',
  '--hc-border': '#ffffff',
};

//  [text, background]: every pair index.css draws text in
export const TEXT_PAIRS: [string, string][] = [
  ['--hc-text', '--hc-bg'], ['--hc-text-dim', '--hc-bg'], ['--hc-accent', '--hc-bg'], ['--hc-link', '--hc-bg'],
  ['--hc-alert', '--hc-bg'], ['--hc-ok', '--hc-bg'],
  ['--hc-text', '--hc-surface'], ['--hc-text-dim', '--hc-surface'], ['--hc-accent', '--hc-surface'],
  ['--hc-link', '--hc-surface'], ['--hc-alert', '--hc-surface'], ['--hc-ok', '--hc-surface'],
];

function luminance(hex: string): number {
  const m = /^#([0-9a-f]{6})$/i.exec(hex);
  if (!m) throw new Error(`not a six-digit colour: ${hex}`);
  const [r, g, b] = [0, 2, 4].map(i => parseInt(m[1].slice(i, i + 2), 16) / 255)
    .map(c => (c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4));
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

/** The WCAG contrast ratio of two colours, (L1 + 0.05) / (L2 + 0.05), the lighter over the darker. */
export function contrastRatio(a: string, b: string): number {
  const [x, y] = [luminance(a), luminance(b)].sort((p, q) => q - p);
  return (x + 0.05) / (y + 0.05);
}

/** Put the theme on (or take it off) the document's root element. */
export function applyHighContrast(on: boolean, root: HTMLElement = document.documentElement): void {
  root.classList.toggle(HIGH_CONTRAST_CLASS, on);
  for (const [k, v] of Object.entries(HIGH_CONTRAST)) {
    if (on) root.style.setProperty(k, v); else root.style.removeProperty(k);
  }
}
