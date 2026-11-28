// W1256 - the census's reading (src/audit/objectText.ts), held on made-up pages.
//
// vitest.setup.ts reads every rendered test's page with objectTextIn after the test, before the page is cleared, and
// fails a test whose page shows "[object Object]". This holds that the reading finds it in each place a person reads
// (the text, a field's value, a title, a label read aloud, a placeholder, text split across two nodes), names where
// it was, and finds nothing on a page that shows none.
import { describe, expect, it } from 'vitest';

import { OBJECT_TEXT, objectTextIn } from './objectText';

//  a made-up element: its tag, its attributes, and its text or children
function el(tag: string, attrs: Record<string, string> = {}, ...inside: (string | Node)[]): HTMLElement {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) e.setAttribute(k, v);
  for (const x of inside) e.appendChild(typeof x === 'string' ? document.createTextNode(x) : x);
  return e;
}

describe('objectTextIn, the census\'s reading', () => {
  it('finds nothing on a page that shows no object as text', () => {
    const field = el('input') as HTMLInputElement;
    field.value = '12';
    const root = el('div', {}, el('p', {}, 'domains.religion:'), el('ul', {}, el('li', {}, 'enabled: true')), field);
    expect(objectTextIn(root)).toEqual([]);
    expect(objectTextIn(null)).toEqual([]);
  });

  it('finds the text and names the element it is in', () => {
    const said = `domains.religion = ${OBJECT_TEXT}`;
    expect(objectTextIn(el('div', {}, el('p', { 'data-testid': 'w1256-made-up' }, said))))
      .toEqual([`the text of [data-testid="w1256-made-up"]: "${said}"`]);
    expect(objectTextIn(el('div', {}, el('div', {}, el('span', {}, OBJECT_TEXT)))))
      .toEqual([`the text of <span>: "${OBJECT_TEXT}"`]);
  });

  it('finds it in a field\'s value and in the attributes read on hover or aloud', () => {
    const field = el('input', { 'aria-label': 'config value' }) as HTMLInputElement;
    field.value = OBJECT_TEXT;
    const root = el('div', {}, field, el('span', { title: OBJECT_TEXT }, 'x'), el('button', { 'aria-label': OBJECT_TEXT }, 'y'),
      el('textarea', { placeholder: OBJECT_TEXT }));
    expect(objectTextIn(root)).toEqual([
      `the value of <input>: "${OBJECT_TEXT}"`,
      `the title of <span>: "${OBJECT_TEXT}"`,
      `the aria-label of <button>: "${OBJECT_TEXT}"`,
      `the placeholder of <textarea>: "${OBJECT_TEXT}"`,
    ]);
  });

  it('finds it when its two halves are in two text nodes', () => {
    expect(objectTextIn(el('div', {}, el('p', {}, '[object ', 'Object]')))).toEqual(['the page\'s text']);
  });
});
