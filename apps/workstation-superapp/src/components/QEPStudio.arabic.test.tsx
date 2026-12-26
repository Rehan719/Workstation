// W1826 (merged round M40: W1809, W1826; P5.17 clause 6) — the studio's sourced Arabic is never handed to a screen
// reader's synthesised voice. Rendered against the routes' own answers (QEPStudio.fixture.json, captured by
// w1723_capture_studio.py; and, for the words the recitation lights, the answers QEPStudio.listen.test.tsx reads), each
// verse's placeholder text replaced by made-up abjad letters built from char codes (never a verse, never typed): every
// node that shows the Arabic - the reader's verses and Basmala, the review card's verse, word by word while the
// recitation lights it, and a lesson's named verse - is aria-hidden, the label just before it names the passage by its
// surah and ayah and points to the human recitation, and no Arabic is left anywhere a screen reader reads. Kept in its
// own file so W1073's nine cases stay as test_w1073 counts them.
// Capture (W1769): QEPStudio.consent.fixture.json - captured again by g168_capture.py; how it was first captured: W1729
// (merged round M14): QEPStudio.consent.fixture.json captured from the app's own routes on the built tree, as W1073
// and W1723 captured the studio's (usage: w1729_capture_consent.py TREE OUT). Its script (w1729_capture_consent.py)
// is not kept in the tree: it imports the Quran content provider's module, which only the religious-domain API may
// import (test_w1724's census of its uses).
// Capture (W1769): HifzPractice.listen.fixture.json - captured again by g168_capture.py; how it was first captured: W1773
// (merged round M24): HifzPractice.listen.fixture.json captured from the app's own routes on the built tree, as W1723
// and W1729 captured the practice's and the player's (usage: w1773_capture_listen.py TREE OUT). Its script
// (w1773_capture_listen.py) is not kept in the tree: it stands in for the Quran content provider's module, which only
// the religious-domain API may import (test_w1724's census of its uses).
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from './QEPStudio.fixture.json';
import studio from './QEPStudio.consent.fixture.json';
import player from './HifzPractice.listen.fixture.json';
import { QEPStudio } from './QEPStudio';
import { holdsArabicScript } from '../lib/arabicVoice';

vi.mock('./HifzPractice', () => ({ HifzPractice: () => <p>memorisation practice stand-in</p> }));

type Answer = { status: number; body: any };
const AR = (n: number) => String.fromCharCode(0x0628 + (n % 4), 0x062A, 0x062B);   // made-up abjad letters
const words5 = [1, 2, 3, 4, 5].map(AR).join(' ');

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

function serve(lesson?: Answer) {
  const s1 = captured.surah_1.body as any;
  const fixed: Record<string, Answer> = {
    '/api/v1/auth/me': captured.me,
    '/api/v1/qep/suwar': captured.suwar,
    '/api/v1/qep/status': captured.status,
    '/api/v1/qep/translation/status': captured.translation_status,
    [`/api/v1/qep/hifz/progress/${captured.uid}`]: captured.progress_after,
    [`/api/v1/qep/gamification/${captured.uid}`]: captured.gamification,
    '/api/v1/qep/surah/1': { status: 200, body: { ...s1, basmala: AR(0), ayaat: s1.ayaat.map((a: any) => ({ ...a, text_arabic: AR(a.number_in_surah) })) } },
    '/api/v1/qep/ayah/1/2': { status: 200, body: { ...captured.ayah_1_2.body, text_arabic: words5 } },
    '/api/v1/qep/tajweed/lesson': lesson ?? captured.lesson,
  };
  vi.stubGlobal('fetch', vi.fn(async (url: string) => {
    const a = fixed[url] ?? { status: 404, body: { detail: `not served here: ${url}` } };
    return { ok: a.status < 400, status: a.status, statusText: '', json: async () => a.body } as unknown as Response;
  }));
}

const press = (name: string) => fireEvent.click(screen.getByRole('button', { name }));

describe('QEPStudio: the sourced Arabic is hidden from a synthesised voice and points to the human recitation (W1826)', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('hides each verse and the Basmala the reader shows, each labelled with its surah and ayah', async () => {
    serve();
    const { container } = render(<QEPStudio />);
    await waitFor(() => expect(screen.getAllByRole('option').length).toBe(2));
    press('Read');
    await waitFor(() => expect(screen.getByTestId('reader-basmala')).toBeTruthy());
    const labels = everyArabicNodeHiddenAndLabelled(container, 8);
    expect(labels).toContain('The Arabic of surah 1, ayah 2, from its sourced edition, is not read aloud here by a synthesised voice; to hear it, a human reciter\'s recitation plays with "Listen to a reference recitation", shown with a verse opened for review under the Hifz heading or practised under "Hidden verse".');
    expect(labels[0]).toMatch(/^The Basmala above surah 1,/);
  });

  it('says, beside the reader and the review card, when an opening line was not told apart from the verse (review of G156)', async () => {
    const said = 'not checked \u2014 the reference text for the prefix (ayah 1:1) could not be sourced, so no boundary is asserted and nothing was removed';
    serve();
    const answered = globalThis.fetch as any;
    let on = true;
    vi.stubGlobal('fetch', vi.fn(async (url: string) => {
      const r = await answered(url);
      const extra = url === '/api/v1/qep/surah/1' ? { basmala: null, basmala_note: said } : url === '/api/v1/qep/ayah/1/2' ? { basmala_basis: said } : null;
      return on && extra ? { ...r, json: async () => ({ ...(await r.json()), ...extra }) } : r;
    }));
    render(<QEPStudio />);
    await waitFor(() => expect(screen.getAllByRole('option').length).toBe(2));
    press('Read');
    await waitFor(() => expect(screen.getByTestId('reader-basmala-not-checked').textContent).toBe(`Verse 1 may open with the Basmala: ${said}`));
    press('1:2');
    await waitFor(() => expect(screen.getByTestId('review-basmala-not-checked').textContent).toContain(said));
    on = false;                                                    // told apart: neither sentence stays
    press('Read');
    await waitFor(() => expect(screen.getByTestId('reader-basmala')).toBeTruthy());
    expect(screen.queryByTestId('reader-basmala-not-checked')).toBeNull();
  });

  it('hides the verse under review and a lesson\'s named verse, each labelled', async () => {
    const base = captured.lesson.body as any;
    serve({ status: 200, body: { ...base, lesson_plan: 'an approved outline naming 1:2', review_state: 'approved',
      scholar_reviewed: true, withheld_note: null,
      example_passages: [{ ref: '1:2', passage_id: 'quran-uthmani/hafs-an-asim/1:2', text_arabic: AR(9), byte_checked: true, credit: 'the credit' }] } });
    const { container } = render(<QEPStudio />);
    await waitFor(() => expect(screen.getByRole('button', { name: '1:2' })).toBeTruthy());
    press('1:2');
    await waitFor(() => expect(screen.getByTestId('review-credit')).toBeTruthy());
    press('Generate');
    await waitFor(() => expect(screen.getAllByTestId('qep-lesson-passage').length).toBe(1));
    const labels = everyArabicNodeHiddenAndLabelled(container, 2);
    expect(labels.filter(l => l.startsWith('The Arabic of surah 1, ayah 2,')).length).toBe(2);
  });
});

//  the words the recitation lights are separate nodes: hidden with their verse, the lit word named by its place
const UID = studio.uid;
const TIMED = { verse_key: '1:2', from_ms: 1000, to_ms: 6000, words: [1, 2, 3, 4, 5].map(i => ({ word: i, from_ms: 1000 * i, to_ms: 1000 * (i + 1) })) };
function serveListen() {
  const a = player.audio_1_1_matched;
  const fixed: Record<string, Answer> = {
    '/api/v1/auth/me': studio.me,
    '/api/v1/qep/suwar': studio.suwar,
    '/api/v1/qep/status': studio.status,
    '/api/v1/qep/translation/status': studio.translation_status,
    '/api/v1/qep/consent': { status: 200, body: { needed: true, ...(studio.opted_in.body as object) } },
    [`/api/v1/qep/hifz/progress/${UID}`]: studio.progress,
    [`/api/v1/qep/gamification/${UID}`]: studio.gamification,
    '/api/v1/qep/ayah/1/2': studio.ayah_1_2,
    '/api/v1/qep/recitation/reciters': player.reciters,
    '/api/v1/qep/recitation/audio/1?reciter_id=7&verse=2': { status: 200, body: { ...a.body, verses: [TIMED], timings_text: { ...a.body.timings_text, verse_key: '1:2' } } },
  };
  vi.stubGlobal('fetch', vi.fn(async (url: string) => {
    const r = fixed[url] ?? { status: 404, body: { detail: `not served here: ${url}` } };
    return { ok: r.status < 400, status: r.status, statusText: '', json: async () => r.body } as unknown as Response;
  }));
}

describe('QEPStudio: the lit word is named by its place in the verse, never voiced (W1826)', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('labels the verse and the word the recitation lights, and the words stay hidden', async () => {
    serveListen();
    const { container } = render(<QEPStudio />);
    await waitFor(() => expect(screen.getByRole('button', { name: '1:2' })).toBeTruthy());
    press('1:2');
    await waitFor(() => expect(screen.getByRole('button', { name: 'Listen to a reference recitation' })).toBeTruthy());
    press('Listen to a reference recitation');
    await waitFor(() => expect(container.querySelector('audio')).toBeTruthy());
    const audioEl = container.querySelector('audio') as HTMLAudioElement;
    Object.defineProperty(audioEl, 'currentTime', { configurable: true, get: () => 2.5, set: () => undefined });
    fireEvent.timeUpdate(audioEl);
    await waitFor(() => expect(document.querySelector('[data-testid="listen-word-lit"]')).toBeTruthy());
    //  at 2.5 s the second word is lit (the timings give each word a second from 1 s)
    const lit = document.querySelector('[data-testid="listen-word-lit"]') as HTMLElement;
    expect(lit.closest('[aria-hidden="true"]')).toBeTruthy();
    const labels = everyArabicNodeHiddenAndLabelled(container, 1);
    expect(labels.some(l => /^The Arabic of surah 1, ayah 2, word 2 of 5, lit as the recitation plays,/.test(l))).toBe(true);
  });
});
