//  G191 (W3535) - a pause sign stays on its word's line, by the drawing only. The letters are made up, from code points.
import { render } from '@testing-library/react';
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';

import React from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
import { describe, expect, it } from 'vitest';

import { VerseText, VerseWords } from './VerseText';

const W = (n: number) => String.fromCodePoint(0x628 + (n % 5), 0x64E, 0x62A, 0x650);
const PAUSE = String.fromCodePoint(0x6D6), OTHER = String.fromCodePoint(0x6DC), PLACE = String.fromCodePoint(0x6E9), PART = String.fromCodePoint(0x6DE);
const kept = (root: HTMLElement) => [...root.querySelectorAll('span.whitespace-nowrap')].map(s => s.textContent);

describe('VerseText', () => {
  it('keeps each sign with the word before it, two signs too, and changes no character or space', () => {
    const text = `${PART} ${W(1)} ${W(2)} ${PAUSE} ${W(3)}\n${W(4)} ${OTHER} ${PAUSE} ${W(5)}  ${W(6)} ${PLACE}`;
    const { container } = render(<p><VerseText text={text} /></p>);
    expect(container.textContent).toBe(text);
    expect(kept(container)).toEqual([`${W(2)} ${PAUSE}`, `${W(4)} ${OTHER} ${PAUSE}`, `${W(6)} ${PLACE}`]);
  });
  it('draws a text with no sign as it is, a sign with no word before it as it is, and nothing for none', () => {
    for (const text of [`${W(1)} ${W(2)}`, `${PAUSE} ${W(1)}`, '']) {
      const { container, unmount } = render(<p><VerseText text={text} /></p>);
      expect([container.textContent, kept(container).length]).toEqual([text, 0]);
      unmount();
    }
    expect(render(<p><VerseText text={null} /></p>).container.textContent).toBe('');
  });
  it('keeps a sign with its word when each word is drawn alone, and counts the words as given', () => {
    const words = [W(1), W(2), PAUSE, W(3)];
    const { container } = render(<p><VerseWords words={words} draw={(w, i) => <b data-i={i}>{w}{' '}</b>} /></p>);
    expect(container.textContent!.trimEnd()).toBe(words.join(' '));
    expect([...container.querySelectorAll('b')].map(b => [b.getAttribute('data-i'), b.textContent])).toEqual(words.map((w, i) => [String(i), `${w} `]));
    expect(kept(container)).toEqual([`${W(1)} `, `${W(2)} ${PAUSE} `, `${W(3)} `]);
  });
  it('draws every verse of the pinned file character for character, each sign that follows a space inside its word\'s element', () => {
    //  counts and yes or no only: no word of the text is written or printed here
    const file = readFileSync(resolve(process.cwd(), '../../docs/quran/tanzil-uthmani-v1.1.txt'), 'utf8');
    const verses = file.split('\n').map(l => l.replace(/\r$/, '').split('|')).filter(p => p.length === 3 && /^\d+$/.test(p[0]));
    const after = new RegExp(`\\S +(?:\\p{M}|${PLACE})`, 'gu');
    const box = document.createElement('div');
    let changed = 0, signs = 0, held = 0;
    for (const [, , text] of verses) {
      box.innerHTML = renderToStaticMarkup(<VerseText text={text} />);
      if (box.textContent !== text) changed += 1;
      signs += [...text.matchAll(after)].length;
      for (const s of kept(box)) held += [...s!.matchAll(after)].length;
    }
    expect([verses.length, changed, signs === held, signs > 4000]).toEqual([6236, 0, true, true]);
  });
});
