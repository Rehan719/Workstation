// W1813 (P5.21 clause 4) - the MemorisationPractice screen, rendered against its route's own answers. Held, the screen draws the gate's
// sentence from the route's 423 and nothing else; open (in a test process only), the tool in the route's own words.
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from './ChildrenScreens.fixture.json';
import { MemorisationPractice } from './MemorisationPractice';

type Answer = { url: string; status: number; body: unknown };

//  each route as it answered (ChildrenScreens.fixture.json, captured by w1728_capture.py: held with sign-in on, the
//  pack approved and no Owner release; open with the gate opened in that test process only; the verse text made-up
//  tokens), served by its address; anything else is 404
function serve(answers: Answer[]) {
  const sent: { url: string; method: string; body?: unknown }[] = [];
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
    sent.push({ url, method: init?.method ?? 'GET', body: init?.body });
    const a = answers.find(x => x.url === url) ?? { url, status: 404, body: { detail: `not served here: ${url}` } };
    return { ok: a.status < 400, status: a.status, statusText: '', json: async () => a.body } as unknown as Response;
  }));
  return sent;
}

const HELD = captured.held.memorisation;
const OPEN = captured.open.memorisation;
const mount = () => render(<MemoryRouter initialEntries={['/children/memorisation-practice?surah=1&ayah=2']}><MemorisationPractice /></MemoryRouter>);

describe('the MemorisationPractice screen, held behind the gate and in its route\'s words when open', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('held, draws only the gate\'s sentence, as the route\'s 423 said it', async () => {
    const sent = serve([HELD]);
    mount();
    await waitFor(() => expect(screen.getByTestId('children-tool-held-said').textContent).toBe(HELD.body.detail));
    expect(HELD.status).toBe(423);
    expect(document.body.textContent).toBe(HELD.body.detail);
    expect(screen.queryByTestId('children-tool-open')).toBeNull();
    expect(screen.queryAllByRole('button')).toHaveLength(0);
    expect(sent.map(s => s.url)).toEqual([HELD.url]);
  });

  it('open, draws the tool as a child would meet it, in the route\'s own words', async () => {
    serve([OPEN]);
    mount();
    const s = OPEN.body.screen;
    await waitFor(() => expect(screen.getByTestId('children-tool-name').textContent).toBe(s.name));
    expect(screen.getByTestId('children-tool-run-by').textContent).toBe(s.run_by);
    expect([...screen.getByTestId('children-tool-steps').querySelectorAll('li')].map(li => li.textContent)).toEqual(s.steps);
    expect(screen.getByTestId('children-tool-arabic-from').textContent).toBe(s.arabic_from);
    expect(screen.queryByTestId('children-tool-held')).toBeNull();
  });

  it('shows the first word as fetched, the next word and the whole verse only when the adult asks', async () => {
    const sent = serve([OPEN, captured.open.memorisation_next, captured.open.memorisation_whole]);
    mount();
    const w = OPEN.body.screen.wording;
    await waitFor(() => expect(screen.getByTestId('memorisation-shown').textContent?.trim()).toBe(OPEN.body.shown));
    expect(screen.getByTestId('memorisation-say').textContent).toBe(w[0]);
    expect(screen.getByText(w[1])).toBeTruthy();
    expect(screen.getByTestId('memorisation-source').textContent).toBe(`${w[4]} ${OPEN.body.source} (${OPEN.body.edition})`);
    expect(sent.map(x => x.url)).toEqual([OPEN.url]);
    fireEvent.click(screen.getByRole('button', { name: w[2] }));
    await waitFor(() => expect(screen.getByTestId('memorisation-shown').textContent?.trim()).toBe(
      `${OPEN.body.shown} ${captured.open.memorisation_next.body.word}`));
    fireEvent.click(screen.getByRole('button', { name: w[3] }));
    await waitFor(() => expect(screen.getByTestId('memorisation-shown').textContent?.trim()).toBe(
      captured.open.memorisation_whole.body.text));
    expect(sent.map(x => x.url)).toEqual([OPEN.url, captured.open.memorisation_next.url, captured.open.memorisation_whole.url]);
    expect(sent.every(x => x.method === 'GET')).toBe(true);
  });

  it('G168 a next word the server refuses is said in its words, and no word is added', async () => {
    serve([OPEN]);
    mount();
    await waitFor(() => expect(screen.getByTestId('memorisation-shown').textContent).not.toBe(''));
    const before = screen.getByTestId('memorisation-shown').textContent;
    fireEvent.click(screen.getByRole('button', { name: OPEN.body.screen.wording[2] }));
    await waitFor(() => expect(screen.getByTestId('memorisation-refused').textContent).toContain('not served here: /api/v1/qep/children/memorisation/1/2/next?after_words=1'));
    expect(screen.getByTestId('memorisation-shown').textContent).toBe(before);
  });
});
