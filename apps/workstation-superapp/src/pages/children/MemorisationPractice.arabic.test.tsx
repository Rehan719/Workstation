// F02 (W1971; the row W1809 found) - the children's memorisation practice never hands the verse to a screen reader's
// synthesised voice. Rendered against its route's own answers (ChildrenScreens.fixture.json, captured by w1728_capture.py;
// open in a test process only), the stand-in words replaced by made-up abjad letters built from char codes (never a
// verse, never typed): the verse is aria-hidden as the first word, the next word and the whole verse are shown, and just
// before it a label names the passage by its numbers and says, in the pack's own words (the screen's last wording line,
// which the scholar and the safeguarding review sign off with the pack), that no recitation is offered here. Held, the
// screen still draws only the gate's sentence.
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from './ChildrenScreens.fixture.json';
import { holdsArabicScript } from '../../lib/arabicVoice';
import { MemorisationPractice } from './MemorisationPractice';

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

const O = captured.open;
const mount = () => render(<MemoryRouter initialEntries={['/children/memorisation-practice?surah=1&ayah=2']}><MemorisationPractice /></MemoryRouter>);

describe('MemorisationPractice: the verse is hidden from a synthesised voice, labelled in the pack\'s words (F02, W1971)', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('hides the first word, the next word and the whole verse, the label naming the passage and no recitation', async () => {
    const w: string[] = O.memorisation.body.screen.wording;
    expect(w).toHaveLength(6);
    expect(w[5]).toContain('no recitation is offered on this screen');
    serve([{ ...O.memorisation, body: { ...O.memorisation.body, shown: AR(1) } },
      { ...O.memorisation_next, body: { ...O.memorisation_next.body, word: AR(2) } },
      { ...O.memorisation_whole, body: { ...O.memorisation_whole.body, shown: AR(1), text: `${AR(1)} ${AR(2)} ${AR(3)}` } }]);
    const { container } = mount();
    await waitFor(() => expect(screen.getByTestId('memorisation-shown').textContent?.trim()).toBe(AR(1)));
    const check = () => {
      const node = screen.getByTestId('memorisation-shown');
      expect(node.getAttribute('aria-hidden')).toBe('true');
      expect(node.previousElementSibling?.getAttribute('data-testid')).toBe('arabic-label');
      expect(node.previousElementSibling?.textContent).toBe(`surah 1, ayah 2: ${w[5]}`);
      expect(holdsArabicScript(node.previousElementSibling?.textContent ?? '')).toBe(false);
      expect(voiced(container).filter(holdsArabicScript)).toEqual([]);
    };
    check();
    fireEvent.click(screen.getByRole('button', { name: w[2] }));
    await waitFor(() => expect(screen.getByTestId('memorisation-shown').textContent?.trim()).toBe(`${AR(1)} ${AR(2)}`));
    check();
    fireEvent.click(screen.getByRole('button', { name: w[3] }));
    await waitFor(() => expect(screen.getByTestId('memorisation-shown').textContent?.trim()).toBe(`${AR(1)} ${AR(2)} ${AR(3)}`));
    check();
  });

  it('held, still draws only the gate\'s sentence: no label and no verse', async () => {
    serve([captured.held.memorisation]);
    mount();
    await waitFor(() => expect(screen.getByTestId('children-tool-held-said')).toBeTruthy());
    expect(document.body.textContent).toBe(captured.held.memorisation.body.detail);
    expect(screen.queryByTestId('arabic-label')).toBeNull();
  });
});
