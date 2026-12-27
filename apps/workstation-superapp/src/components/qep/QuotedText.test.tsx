// W1956 (P6.18 clause 1) - the renderer: a reference an AI quoted by is drawn with the text the quotes route answers
// for it (the licensed dataset's bytes), aria-hidden with its label before it; while no dataset is pinned the route's
// sentence is drawn; any Arabic script left in the model's own text, and every format character, is not drawn. Test
// Arabic is made-up abjad letters built from char codes (never a verse, never typed). The route's answers here are
// written in its own shape (agentic_core/api/quran_quotes.py), with its own sentences; test_w1956 holds both equal.
import { render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { BLOCKED, NOT_CONFIRMED, NOT_SHOWN, QuotedText, withoutArabic } from './QuotedText';
import { holdsArabicScript } from '../../lib/arabicVoice';

const AR = (n: number) => String.fromCharCode(0x0628 + (n % 4), 0x062A, 0x062B);   // made-up abjad letters
const NO_DATASET = 'Arabic withheld: no licensed dataset is pinned in the platform yet, so the verified source text cannot be shown';
const NOTICE = 'A made-up notice line\nA second made-up notice line';   // the route passes the licence row's notice

function voiced(root: HTMLElement): string[] {
  const out: string[] = [];
  const walk = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
  for (let n = walk.nextNode(); n; n = walk.nextNode()) {
    if (!n.parentElement?.closest('[aria-hidden="true"]')) out.push(n.textContent ?? '');
  }
  return out;
}

function serve(status: number, body: any) {
  const calls: string[] = [];
  vi.stubGlobal('fetch', vi.fn(async (url: string) => {
    calls.push(url);
    return { ok: status < 400, status, statusText: '', json: async () => body } as unknown as Response;
  }));
  return calls;
}

const quote = (arabic: string | null, withheld: string | null) => ({
  quotes: [{ reference: '1:1:1-2', surah: 1, ayah: 1, first_word: 1, last_word: 2, arabic, withheld }],
  dataset_pinned: arabic !== null,
  source: arabic !== null ? { row: 'tanzil-text-licence', notice: NOTICE, page: 'https://example.com/made-up-licence-page' } : null,
  basis: 'made up for this test', hold: 'H00' });

describe('QuotedText: the Arabic drawn is the dataset\'s, never the model\'s (W1956)', () => {
  afterEach(() => { vi.unstubAllGlobals(); });

  it('draws a reference with the route\'s bytes, hidden from a synthesised voice and labelled', async () => {
    const calls = serve(200, quote(`${AR(1)} ${AR(2)}`, null));
    const { container } = render(<QuotedText text={'Patience is named in {{quran:1:1:1-2}} and explained.'} />);
    await waitFor(() => expect(screen.getByTestId('qep-quote-arabic').textContent).toBe(`${AR(1)} ${AR(2)}`));
    expect(calls).toEqual(['/api/v1/quran/quotes?refs=1%3A1%3A1-2']);
    const node = screen.getByTestId('qep-quote-arabic');
    expect(node.getAttribute('aria-hidden')).toBe('true');
    expect(node.getAttribute('lang')).toBe('ar');
    expect(node.className).toContain('text-lg');   // G187 review 2: it was drawn at 12 pixels, too small for its marks
    expect(node.previousElementSibling?.getAttribute('data-testid')).toBe('arabic-label');
    expect(node.previousElementSibling?.textContent).toContain('surah 1, ayah 1 (words 1 to 2)');
    expect(voiced(container).filter(holdsArabicScript)).toEqual([]);
    await waitFor(() => expect(screen.getByTestId('qep-quote-source').textContent).toContain('A made-up notice line · A second made-up notice line'));
    //  G187 review 2 - the file's notice asks for a link to its publisher, and an address written as words is none
    const link = screen.getByTestId('qep-quote-source').querySelector('a');
    expect(link?.getAttribute('href')).toBe('https://example.com/made-up-licence-page');
    expect(link?.getAttribute('rel')).toBe('noopener noreferrer');
    expect(container.textContent).not.toContain('{{quran:');
    //  G187 review 1 - and that no scholar has confirmed the text, beside it, though this answer does not carry the sentence
    expect(screen.getByTestId('qep-quote-not-confirmed').textContent).toContain(NOT_CONFIRMED);
    expect(node.nextElementSibling?.getAttribute('data-testid')).toBe('qep-quote-not-confirmed');
  });

  it('draws the route\'s sentence while no dataset is pinned, and no Arabic', async () => {
    serve(200, quote(null, NO_DATASET));
    const { container } = render(<QuotedText text={'See {{quran:1:1:1-2}}.'} />);
    await waitFor(() => expect(screen.getByTestId('qep-quote-withheld').textContent).toContain(NO_DATASET));
    expect(screen.queryByTestId('qep-quote-not-confirmed')).toBeNull();
    expect(holdsArabicScript(container.textContent ?? '')).toBe(false);
  });

  it('never draws Arabic script left in the model\'s own text, nor a format character', async () => {
    const calls = serve(200, {});
    const zw = String.fromCharCode(0x200D);
    const rlo = String.fromCharCode(0x202E);
    const { container } = render(<QuotedText text={`A line ${AR(1)}${zw}${AR(2)} ${AR(3)} then ${rlo}English.`} />);
    await waitFor(() => expect(screen.getByTestId('qep-quoted-text').textContent).toBe(`A line ${BLOCKED} then English.`));
    expect(holdsArabicScript(container.textContent ?? '')).toBe(false);
    expect(calls).toEqual([]);
    expect(withoutArabic('no Arabic here')).toBe('no Arabic here');
  });

  it('says the source text is not shown when the route does not answer', async () => {
    serve(404, { detail: 'Not Found' });
    render(<QuotedText text={'See {{quran:1:1:1-2}}.'} />);
    await waitFor(() => expect(screen.getByTestId('qep-quote-pending').textContent).toContain(NOT_SHOWN));
  });
});
