// W1826 (merged round M40: W1809, W1826; P5.17 clause 6) — the memorisation practice's sourced Arabic is never handed to
// a screen reader's synthesised voice. Rendered against the routes' own answers (HifzPractice.fixture.json, captured by
// its kept script), each placeholder word replaced by made-up abjad letters built from char codes (never a verse, never
// typed): the hidden verse as its words are shown and once it is whole, and the similar verses' shared words and where
// each continues, are each aria-hidden, labelled just before with the passage by surah and ayah and the human
// recitation, and no Arabic is left anywhere a screen reader reads. The written-recall box is the person's own typing
// and is not a node of sourced Arabic.
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from './HifzPractice.fixture.json';
import { HifzPractice } from './HifzPractice';
import { holdsArabicScript } from '../lib/arabicVoice';

type Answer = { status: number; body: any };
const AR = (n: number) => String.fromCharCode(0x0628 + (n % 4), 0x062A, 0x062B);   // made-up abjad letters
const UID = captured.uid;
const PLAN = `/api/v1/qep/hifz/portions/${UID}`;
const PRACTICE = '/api/v1/qep/hifz/practice/';
const arabic = (a: Answer, n: number): Answer => ({ status: a.status, body: { ...a.body,
  ...(typeof a.body.shown === 'string' ? { shown: AR(n) } : {}), ...(typeof a.body.text === 'string' ? { text: `${AR(n)} ${AR(n + 1)}` } : {}),
  ...(typeof a.body.word === 'string' ? { word: AR(n + 2) } : {}) } });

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

function serve() {
  const sim = captured.similar_112 as Answer;
  const verses: Record<string, Answer> = { '1/1': arabic(captured.hidden_1_1, 1), '1/1?reveal=true': arabic(captured.reveal_1_1, 1) };
  const nexts: Answer[] = (captured.next_1_1 as Answer[]).map((a, i) => arabic(a, i + 3));
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
    const method = init?.method ?? 'GET';
    let a: Answer | undefined;
    if (method === 'GET' && url === PLAN) a = captured.plan;
    else if (url === '/api/v1/qep/hifz/similar?surahs=112') a = { status: 200, body: { ...sim.body,
      pairs: sim.body.pairs.map((p: any, i: number) => ({ ...p, shared: AR(i), a_continues: AR(i + 1), b_continues: AR(i + 2) })) } };
    else if (url.startsWith(PRACTICE)) {
      const m = /^1\/1\/next\?after_words=(\d+)$/.exec(url.slice(PRACTICE.length));
      a = m ? nexts[Number(m[1]) - 1] : verses[url.slice(PRACTICE.length)];
    }
    a = a ?? { status: 404, body: { detail: `not served here: ${method} ${url}` } };
    const body = a.body;
    return { ok: a.status < 400, status: a.status, statusText: '', json: async () => body } as unknown as Response;
  }));
}

const press = (name: string) => fireEvent.click(screen.getByRole('button', { name }));

describe('HifzPractice: the sourced Arabic is hidden from a synthesised voice and points to the human recitation (W1826)', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('hides the verse being practised as its words are shown and once it is whole, labelled with its passage', async () => {
    serve();
    const { container } = render(<HifzPractice uid={UID} />);
    press('Begin');
    await waitFor(() => expect(screen.getByTestId('hifz-hidden-text').textContent).toContain(AR(1)));
    expect(everyArabicNodeHiddenAndLabelled(container, 1)).toContain('The words shown so far of surah 1, ayah 1, from its sourced edition, is not read aloud here by a synthesised voice; to hear it, a human reciter\'s recitation plays with "Listen to a reference recitation", shown with a verse opened for review under the Hifz heading or practised under "Hidden verse".');
    press('Next word');
    await waitFor(() => expect(screen.getByTestId('hifz-hidden-text').textContent).toContain(AR(5)));
    everyArabicNodeHiddenAndLabelled(container, 1);
    press('Show the whole verse');
    await waitFor(() => expect(screen.getByTestId('hifz-hidden-text').textContent).toContain(AR(2)));
    expect(everyArabicNodeHiddenAndLabelled(container, 1).some(l => l.startsWith('The Arabic of surah 1, ayah 1,'))).toBe(true);
  });

  it('hides the shared words of similar verses and where each continues, each labelled', async () => {
    serve();
    const { container } = render(<HifzPractice uid={UID} />);
    fireEvent.change(screen.getByLabelText('Surahs to compare'), { target: { value: '112' } });
    press('Compare');
    await waitFor(() => expect(screen.getByTestId('hifz-similar-basis')).toBeTruthy());
    const p = captured.similar_112.body.pairs[0];
    expect(everyArabicNodeHiddenAndLabelled(container, 1)).toContain(`The words shared by surah 112, ayah 1 and surah 112, ayah 2, from its sourced edition, is not read aloud here by a synthesised voice; to hear it, a human reciter's recitation plays with "Listen to a reference recitation", shown with a verse opened for review under the Hifz heading or practised under "Hidden verse".`);
    fireEvent.click(screen.getByRole('button', { name: `Show where ${p.a} and ${p.b} each continue` }));
    await waitFor(() => expect(screen.getByTestId('hifz-pair-continues')).toBeTruthy());
    const labels = everyArabicNodeHiddenAndLabelled(container, 3);
    expect(labels.filter(l => l.startsWith('How it continues in surah 112,')).length).toBe(2);
  });
});
