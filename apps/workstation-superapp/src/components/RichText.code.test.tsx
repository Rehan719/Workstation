// W1255 — a block of code in a composed answer is shown as typed (components/RichText.tsx's fence rule), rendered.
//
// The shared renderer read every line as prose, so code a model wrote inside an answer lost its shape: a "# comment"
// became a heading and YAML's "- " lines became a list. A fence of three backticks or more opens a block that is shown
// whole, as typed, in one <pre>, and read by no other rule, until a fence as long closes it. This holds the rule on
// made-up text.
import { render } from '@testing-library/react';
import React from 'react';
import { describe, expect, it } from 'vitest';

import { RichText } from './RichText';

const shown = (text: string) => render(<RichText text={text} />).container;
const FENCE = '```';

describe('RichText, a block of code shown as typed', () => {
  it('keeps a "# comment" and YAML "- " lines inside a fence as typed, in one block read by no other rule', () => {
    const code = '# W1255 made up: a comment\nsteps:\n  - name: build\n  - name: test\n\nkey: **not bold** `not code` _not em_';
    const box = shown(`## Setup\n${FENCE}yaml\n${code}\n${FENCE}\nafter the block`);
    const blocks = box.querySelectorAll('pre');
    expect(blocks.length).toBe(1);
    expect(blocks[0].textContent).toBe(code);
    expect(blocks[0].querySelector('strong, em, h3, h4, h5, h6, ul, li, p')).toBeNull();
    expect([...box.querySelectorAll('h3, h4, h5, h6')].map(h => h.textContent)).toEqual(['Setup']);
    expect(box.querySelector('ul')).toBeNull();
    expect(box.querySelector('p')?.textContent).toBe('after the block');
    expect(box.textContent).not.toContain(FENCE);
    expect(box.textContent).not.toContain('yaml');
  });

  it('keeps indentation and blank lines, and a block never closed runs to the end of the text', () => {
    const box = shown(`${FENCE}python\ndef f():\n    # W1255 made up\n\n    return 1`);
    expect(box.querySelector('pre')?.textContent).toBe('def f():\n    # W1255 made up\n\n    return 1');
    expect(box.querySelector('h3, h4, h5, h6, p, ul')).toBeNull();
  });

  it('closes a block only with a fence as long as the one that opened it', () => {
    const box = shown(`${FENCE}\`\n${FENCE}\ninner\n${FENCE}\n${FENCE}\`\nW1255 made up: prose after`);
    expect([...box.querySelectorAll('pre')].map(p => p.textContent)).toEqual([`${FENCE}\ninner\n${FENCE}`]);
    expect(box.querySelector('p')?.textContent).toBe('W1255 made up: prose after');
  });

  it('shows markup inside a block as text and never as HTML', () => {
    const box = shown(`${FENCE}html\n<img src="x" onerror="alert(1)">\n<b>W1255 made up</b>\n${FENCE}`);
    expect(box.querySelector('img, b')).toBeNull();
    expect(box.querySelector('pre')?.textContent).toBe('<img src="x" onerror="alert(1)">\n<b>W1255 made up</b>');
  });

  it('keeps the prose rules around a block: a list before it and a heading after it', () => {
    const box = shown(`- first\n- second\n${FENCE}\n- not an item\n${FENCE}\n## After`);
    expect([...box.querySelectorAll('li')].map(li => li.textContent)).toEqual(['•first', '•second']);
    expect(box.querySelector('pre')?.textContent).toBe('- not an item');
    expect([...box.querySelectorAll('h3, h4, h5, h6')].map(h => h.textContent)).toEqual(['After']);
  });
});
