// W1826 (merged round M40: W1809, W1826; P5.17 clause 6) — the hub's one sourced verse is never handed to a screen
// reader's synthesised voice. Rendered against its route's own answer (QEPReligionHub.fixture.json, captured by its kept
// script), the placeholder verse, its separated Basmala and the source's name for the surah replaced by made-up abjad
// letters built from char codes (never a verse, never typed): each is aria-hidden, labelled just before with the passage
// by surah and ayah and the human recitation, and no Arabic is left anywhere a screen reader reads. The hub's other
// cards are stand-ins here, as in QEPReligionHub.test.tsx.
import { render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from './QEPReligionHub.fixture.json';
import { holdsArabicScript } from '../../lib/arabicVoice';

vi.mock('../../components/QEPStudio', () => ({ QEPStudio: () => <p>studio stand-in</p> }));
vi.mock('../../components/qep/QEPIntelligence', () => ({ default: () => <p>intelligence stand-in</p> }));
vi.mock('../../components/QepDonorStatement', () => ({ default: () => <p>donor statement stand-in</p> }));
vi.mock('../../components/qep/ScholarReviewPanel', () => ({ default: () => <p>scholar review stand-in</p> }));

import { QEPReligionHub } from './QEPReligionHub';

type Answer = { status: number; body: any };
const AR = (n: number) => String.fromCharCode(0x0628 + (n % 4), 0x062A, 0x062B);   // made-up abjad letters

//  every text a screen reader would voice: the text nodes under no aria-hidden element
function voiced(root: HTMLElement): string[] {
  const out: string[] = [];
  const walk = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
  for (let n = walk.nextNode(); n; n = walk.nextNode()) {
    if (!n.parentElement?.closest('[aria-hidden="true"]')) out.push(n.textContent ?? '');
  }
  return out;
}
//  the label stands just before the hidden node, or before the element that holds it
function labelBefore(el: Element): string {
  for (let e: Element | null = el, up = 0; e && up < 3; e = e.parentElement, up++) {
    const prev = e.previousElementSibling;
    if (prev?.getAttribute('data-testid') === 'arabic-label') return prev.textContent ?? '';
  }
  return '';
}
function everyArabicNodeHiddenAndLabelled(root: HTMLElement, atLeast: number): string[] {
  expect(voiced(root).filter(holdsArabicScript)).toEqual([]);
  const nodes = Array.from(root.querySelectorAll('[lang="ar"], .font-arabic')).filter(n => !['TEXTAREA', 'INPUT'].includes(n.tagName));
  expect(nodes.length).toBeGreaterThanOrEqual(atLeast);
  return nodes.map(n => {
    expect(n.getAttribute('aria-hidden')).toBe('true');
    const label = labelBefore(n);
    expect(label).toMatch(/surah \d+/);
    expect(label).toContain('"Listen to a reference recitation"');
    expect(holdsArabicScript(label)).toBe(false);
    return label;
  });
}

function serve(a: Answer) {
  vi.stubGlobal('fetch', vi.fn(async (url: string) => {
    const r = url === '/api/v1/qep/ayah/2/1' ? a : { status: 404, body: { detail: `not served here: ${url}` } };
    return { ok: r.status < 400, status: r.status, statusText: '', json: async () => r.body } as unknown as Response;
  }));
}

describe('QEPReligionHub: the sourced verse is hidden from a synthesised voice and points to the human recitation (W1826)', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('hides the verse, its separated Basmala and the surah\'s name in Arabic, each labelled with its passage', async () => {
    const v = captured.verse.body as any;
    serve({ status: 200, body: { ...v, text_arabic: AR(1), surah_name: AR(2), basmala: AR(3), basmala_separated: true } });
    const { container } = render(<MemoryRouter initialEntries={['/qep']}><QEPReligionHub /></MemoryRouter>);
    await waitFor(() => expect(screen.getByText(AR(1))).toBeTruthy());
    const labels = everyArabicNodeHiddenAndLabelled(container, 3);
    expect(labels).toEqual([
      'The name in Arabic of the surah of surah 2, ayah 1, from its sourced edition, is not read aloud here by a synthesised voice; to hear it, a human reciter\'s recitation plays with "Listen to a reference recitation", shown with a verse opened for review under the Hifz heading or practised under "Hidden verse" (both in the Quran studio, on this page\'s Memorization tab).',
      'The Basmala separated from surah 2, ayah 1, from its sourced edition, is not read aloud here by a synthesised voice; to hear it, a human reciter\'s recitation plays with "Listen to a reference recitation", shown with a verse opened for review under the Hifz heading or practised under "Hidden verse" (both in the Quran studio, on this page\'s Memorization tab).',
      'The Arabic of surah 2, ayah 1, from its sourced edition, is not read aloud here by a synthesised voice; to hear it, a human reciter\'s recitation plays with "Listen to a reference recitation", shown with a verse opened for review under the Hifz heading or practised under "Hidden verse" (both in the Quran studio, on this page\'s Memorization tab).',
    ]);
  });
});
