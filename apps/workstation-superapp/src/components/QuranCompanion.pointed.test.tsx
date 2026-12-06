// W2704 (an adviser demo) - a where-to-read question is pointed: the page draws the server's sentence and the
// references of the passages it found (never their text), or the sentence that nothing is fetched on this machine yet.
// The answers are made-up English; no Qur'an text is composed here.
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { QuranCompanion } from './QuranCompanion';

const ABOUT = { says: 'made-up: I point to approved material', never: 'made-up: never composes', kept: 'nothing', links: [],
  search_so_far: null };
const POINTS = 'made-up: I point to where to look.';
const POINTED = { said: 'made-up: these passages hold the words of your question.', passages: [
  { passage_id: 'made-up-1', surah_number: 2, ayah_number: 7, passage_label: 'Made-up label 2:7' },
  { passage_id: 'made-up-2', surah_number: 3, ayah_number: 9, passage_label: 'Made-up label 3:9' }] };
const NOT_FETCHED = { said: 'made-up: the text has not been fetched on this machine yet.', passages: [] };

function serve(pointed: unknown) {
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
    const [status, body] = url === '/api/v1/qep/quran-companion'
      ? (init?.method === 'POST' ? [200, { said: POINTS, ruling: null, links: [], ...(pointed ? { pointed } : {}) }] : [200, ABOUT])
      : [404, { detail: 'Not Found' }];
    return { ok: status < 400, status, statusText: '', json: async () => body } as unknown as Response;
  }));
}

async function ask() {
  render(<QuranCompanion signedIn />);
  await waitFor(() => expect(screen.getByTestId('quran-companion-says').textContent).toBe(ABOUT.says));
  fireEvent.change(screen.getByTestId('quran-companion-question'), { target: { value: 'Where can I read about patience?' } });
  fireEvent.click(screen.getByTestId('quran-companion-ask'));
  await waitFor(() => expect(screen.getByTestId('quran-companion-said').textContent).toBe(POINTS));
}

afterEach(() => { vi.unstubAllGlobals(); });

describe('QuranCompanion points a where-to-read question (W2704)', () => {
  it('draws the server\'s sentence and each passage\'s reference', async () => {
    serve(POINTED);
    await ask();
    await waitFor(() => expect(screen.getByTestId('quran-companion-pointed-said').textContent).toBe(POINTED.said));
    expect(screen.getAllByTestId('quran-companion-pointer').map(li => li.textContent)).toEqual(['Made-up label 2:7', 'Made-up label 3:9']);
  });

  it('says plainly that nothing is fetched yet, and points to nothing', async () => {
    serve(NOT_FETCHED);
    await ask();
    await waitFor(() => expect(screen.getByTestId('quran-companion-pointed-said').textContent).toBe(NOT_FETCHED.said));
    expect(screen.queryByTestId('quran-companion-pointer')).toBeNull();
  });

  it('draws no pointer for an answer that carries none', async () => {
    serve(null);
    await ask();
    expect(screen.queryByTestId('quran-companion-pointed')).toBeNull();
  });
});
