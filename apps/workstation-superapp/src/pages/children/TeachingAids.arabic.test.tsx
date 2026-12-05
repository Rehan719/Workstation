// F02 (W1971; the row W1809 found) - a teacher's sheet never hands a verse to a screen reader's synthesised voice.
// Rendered against its route's own answer (ChildrenScreens.fixture.json, captured by w1728_capture.py; open in a test
// process only), the stand-in words replaced by made-up abjad letters built from char codes (never a verse, never typed):
// each verse is aria-hidden, and just before it a label names the passage by its numbers and says, in the pack's own
// words (the sheet's last sentence, which the scholar and the safeguarding review sign off with the pack), that no
// recitation is offered on the sheet. Held, the screen still draws only the gate's sentence.
import { render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from './ChildrenScreens.fixture.json';
import { holdsArabicScript } from '../../lib/arabicVoice';
import { TeachingAids } from './TeachingAids';

type Answer = { url: string; status: number; body: any };
const AR = (n: number) => String.fromCharCode(0x0628 + (n % 4), 0x062A, 0x062B);   // made-up abjad letters

function voiced(root: HTMLElement): string[] {
  const out: string[] = [];
  const walk = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
  for (let n = walk.nextNode(); n; n = walk.nextNode()) {
    if (!n.parentElement?.closest('[aria-hidden="true"]')) out.push(n.textContent ?? '');
  }
  return out;
}

function serve(answers: Answer[]) {
  vi.stubGlobal('fetch', vi.fn(async (url: string) => {
    const a = answers.find(x => x.url === url) ?? { url, status: 404, body: { detail: `not served here: ${url}` } };
    return { ok: a.status < 400, status: a.status, statusText: '', json: async () => a.body } as unknown as Response;
  }));
}

const OPEN = captured.open.sheet;
const mount = () => render(<MemoryRouter initialEntries={['/children/teaching-aids?surah=1&from=2&to=3']}><TeachingAids /></MemoryRouter>);

describe('TeachingAids: each verse is hidden from a synthesised voice, labelled in the pack\'s words (F02, W1971)', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('hides each verse, the label naming its passage and saying no recitation is offered', async () => {
    const said: string[] = OPEN.body.screen.sentences;
    expect(said).toHaveLength(5);
    expect(said[4]).toContain('no recitation is offered on this sheet');
    const verses = [{ ref: '1:2', text: `${AR(1)} ${AR(2)}` }, { ref: '1:3', shown: AR(3), hidden_words: 2 }];
    serve([{ ...OPEN, body: { ...OPEN.body, verses, missing: [], complete: true } }]);
    const { container } = mount();
    await waitFor(() => expect(screen.getAllByTestId('sheet-verse')).toHaveLength(2));
    //  W1976 part 3 (test_w1971_the_childrens_pages_...'s scan): one label per verse, each in the pack's words
    expect(screen.getAllByTestId('arabic-label').map(l => l.textContent)).toEqual(
      [2, 3].map(a => `surah 1, ayah ${a}: ${said[4]}`));
    const nodes = Array.from(container.querySelectorAll('[lang="ar"]'));
    expect(nodes).toHaveLength(2);
    nodes.forEach((n, i) => {
      expect(n.getAttribute('aria-hidden')).toBe('true');
      const label = n.previousElementSibling;
      expect(label?.getAttribute('data-testid')).toBe('arabic-label');
      expect(label?.textContent).toBe(`surah 1, ayah ${i + 2}: ${said[4]}`);
    });
    expect(voiced(container).filter(holdsArabicScript)).toEqual([]);
  });

  it('held, still draws only the gate\'s sentence: no label and no verse', async () => {
    serve([captured.held.sheet]);
    mount();
    await waitFor(() => expect(screen.getByTestId('children-tool-held-said')).toBeTruthy());
    expect(document.body.textContent).toBe(captured.held.sheet.body.detail);
    expect(screen.queryByTestId('arabic-label')).toBeNull();
  });
});
