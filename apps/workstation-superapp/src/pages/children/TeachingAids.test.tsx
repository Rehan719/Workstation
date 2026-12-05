// W1813 (P5.21 clause 4) - the TeachingAids screen, rendered against its route's own answers. Held, the screen draws the gate's
// sentence from the route's 423 and nothing else; open (in a test process only), the tool in the route's own words.
import { render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from './ChildrenScreens.fixture.json';
import { TeachingAids } from './TeachingAids';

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

const HELD = captured.held.sheet;
const OPEN = captured.open.sheet;
const mount = () => render(<MemoryRouter initialEntries={['/children/teaching-aids?surah=1&from=2&to=3']}><TeachingAids /></MemoryRouter>);
//  CHANGED ON PURPOSE (W1971, found-row round F02, 2026-12-04): each verse's line holds, before the verse (hidden from a
//  screen reader's synthesised voice), the label the screen reader reads: the passage by its numbers and the pack's last
//  sentence (TeachingAids.arabic.test.tsx holds the label and the hiding)
const labelled = (ref: string, said: string[]) => `${ref} ${ref.replace(/^(\d+):(\d+)$/, 'surah $1, ayah $2')}: ${said[4]}`;

describe('the TeachingAids screen, held behind the gate and in its route\'s words when open', () => {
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

  it('lists each verse as fetched, names the one not fetched as missing, and names the edition', async () => {
    serve([OPEN]);
    mount();
    const said = OPEN.body.screen.sentences;
    await waitFor(() => expect(screen.getByTestId('sheet-portion').textContent).toBe(said[0]));
    expect(screen.getByTestId('sheet-source').textContent).toBe(`${said[1]} ${OPEN.body.source} (${OPEN.body.edition})`);
    expect(screen.getAllByTestId('sheet-verse').map(v => v.textContent)).toEqual(
      OPEN.body.verses.map(v => `${labelled(v.ref, said)}${v.text}`));
    expect(screen.getByTestId('sheet-missing').textContent).toBe(`${said[3]} ${OPEN.body.missing.join(', ')}`);
  });

  it('for recall practice, shows each verse\'s first word only', async () => {
    const F = captured.open.sheet_first_words;
    serve([F]);
    render(<MemoryRouter initialEntries={['/children/teaching-aids?surah=1&from=4&to=5&first_words=1']}><TeachingAids /></MemoryRouter>);
    await waitFor(() => expect(screen.getAllByTestId('sheet-verse').map(v => v.textContent)).toEqual(
      F.body.verses.map(v => `${labelled(v.ref, F.body.screen.sentences)}${v.shown}`)));
    expect(screen.getByText(F.body.screen.sentences[2])).toBeTruthy();
    expect(screen.queryByTestId('sheet-missing')).toBeNull();
  });
});
