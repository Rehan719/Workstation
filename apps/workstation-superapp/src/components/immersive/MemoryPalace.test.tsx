// W1918 (P6.9 clause 4) - the memory palace, rendered against made-up answers in the route's shape: nothing is asked
// without sign-in; held, only the server's sentence; open, a palace made on request, its places walked in order and
// listed as its text equivalent with their passages, a verse drawn only as the server sent it (aria-hidden, labelled),
// and a passage placed by its numbers only.
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { MemoryPalace } from './MemoryPalace';

const R = '/api/v1/qep/immersive/palace';
const VERSE = [0x628, 0x62a].map(c => String.fromCodePoint(c)).join('');   // two plain letters, built from code points
const step = (n: number, id: string, name: string, passage: object | null, verses?: object[]) => ({
  step: n, locus_id: id, name, room: 'hall', room_name: 'the made-up hall', flat: { x: 10 * n, y: 20 }, at: [n, 0, 0],
  passage, ...(verses ? { verses } : {}) });
const EMPTY = { palace: null, rooms: [{ id: 'hall', name: 'the made-up hall', flat: { x: 5, y: 5, w: 50, h: 100 } }],
  walk: [step(1, 'l1', 'the made-up door', null), step(2, 'l2', 'the made-up lamp', null)], said: 'a memory aid, not a hifz certification' };
const MADE = { ...EMPTY, palace: { palace_id: 'pal-made-up' } };
const PLACED = { ...MADE, walk: [step(1, 'l1', 'the made-up door', { surah: 1, ayah_from: 1, ayah_to: 1, said: 'surah 1, ayah 1' },
  [{ ref: '1:1', passage_id: 'made-up', text_arabic: VERSE, sha256: 'x', said: 'the dataset bytes' }]), EMPTY.walk[1]],
  source: { row: 'made-up-row', notice: 'A made-up notice line\nA second made-up line', page: 'https://example.com/made-up-page' } };

function serve(fixed: Record<string, { status: number; body: object }>) {
  const asked: { url: string; method: string; body?: string }[] = [];
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
    const method = init?.method ?? 'GET';
    asked.push({ url, method, body: init?.body as string | undefined });
    const a = fixed[`${method} ${url}`] ?? { status: 404, body: { detail: `not served: ${method} ${url}` } };
    return { ok: a.status < 400, status: a.status, statusText: '', json: async () => a.body } as unknown as Response;
  }));
  return asked;
}

describe('MemoryPalace: a private memory aid, ids only, its verses the dataset bytes (W1918)', () => {
  afterEach(() => { vi.unstubAllGlobals(); });

  it('asks nothing without sign-in, and draws only the held sentence when held', async () => {
    const asked = serve({ 'GET /api/v1/qep/immersive': { status: 200, body: { hold: 'Hxx', open: false, said: 'held (made-up)' } } });
    const { unmount } = render(<MemoryPalace signedIn={false} />);
    expect(screen.queryByTestId('memory-palace')).toBeNull();
    expect(asked).toEqual([]);
    unmount();
    render(<MemoryPalace signedIn />);
    await waitFor(() => expect(screen.getByTestId('memory-palace-held').textContent).toBe('held (made-up)'));
    expect(asked.map(a => a.url)).toEqual(['/api/v1/qep/immersive']);
  });

  it('makes the palace, walks it in order, lists the places and passages, draws the verse labelled and places by numbers', async () => {
    const asked = serve({
      'GET /api/v1/qep/immersive': { status: 200, body: { hold: 'Hxx', open: true, said: 'Review access (made-up)' } },
      [`GET ${R}`]: { status: 200, body: EMPTY },
      [`POST ${R}`]: { status: 200, body: PLACED },
      [`PUT ${R}/pal-made-up/loci/l2`]: { status: 200, body: PLACED },
    });
    render(<MemoryPalace signedIn />);
    await waitFor(() => expect(screen.getByTestId('memory-palace-said').textContent).toBe('a memory aid, not a hifz certification'));
    fireEvent.click(screen.getByTestId('memory-palace-make'));
    await waitFor(() => expect(screen.getAllByTestId('scene-item').length).toBe(3));
    expect(screen.getAllByTestId('scene-item').map(i => i.textContent)).toEqual([
      '1. the made-up hall, the made-up door: surah 1, ayah 1', '2. the made-up hall, the made-up lamp: nothing placed here',
      '3. Room: the made-up hall']);
    fireEvent.click(screen.getByTestId('memory-palace-walk'));
    await waitFor(() => expect(screen.getByTestId('memory-palace-place').textContent).toContain('Place 1: the made-up hall, the made-up door'));
    const verse = screen.getByTestId('memory-palace-verse');
    const ar = verse.querySelector('[lang="ar"]');
    expect(ar?.textContent).toBe(VERSE);
    expect(ar?.getAttribute('aria-hidden')).toBe('true');
    expect(verse.querySelector('[data-testid="arabic-label"]')).toBeTruthy();
    //  G187 review 2 - the pinned file's words stand with its notice and a link to its publisher
    const credit = screen.getByTestId('memory-palace-source');
    expect(credit.textContent).toContain('A made-up notice line · A second made-up line');
    expect(credit.querySelector('a')?.getAttribute('href')).toBe('https://example.com/made-up-page');
    //  G187 review 1 - the words are said to be confirmed by no scholar, just after them
    expect(screen.getByTestId('memory-palace-not-confirmed').textContent).toBe('No scholar has confirmed this text for this platform yet.');
    expect(ar?.nextElementSibling).toBe(screen.getByTestId('memory-palace-not-confirmed'));
    fireEvent.click(screen.getByTestId('memory-palace-next'));
    await waitFor(() => expect(screen.getByTestId('memory-palace-place').textContent).toContain('Place 2'));
    expect(screen.queryByTestId('memory-palace-source')).toBeNull();
    fireEvent.change(screen.getByTestId('palace-surah'), { target: { value: '2' } });
    fireEvent.change(screen.getByTestId('palace-from'), { target: { value: '1' } });
    fireEvent.change(screen.getByTestId('palace-to'), { target: { value: '5' } });
    fireEvent.click(screen.getByTestId('memory-palace-put'));
    await waitFor(() => expect(asked.some(a => a.method === 'PUT')).toBe(true));
    const put = asked.find(a => a.method === 'PUT');
    expect(JSON.parse(String(put?.body))).toEqual({ surah: 2, ayah_from: 1, ayah_to: 5 });
    expect(document.body.textContent).not.toMatch(/certified|score|your result|well done/i);
  });

  it('says the server refusal of a placement', async () => {
    serve({
      'GET /api/v1/qep/immersive': { status: 200, body: { hold: 'Hxx', open: true, said: 'open (made-up)' } },
      [`GET ${R}`]: { status: 200, body: MADE },
      [`PUT ${R}/pal-made-up/loci/l1`]: { status: 422, body: { detail: 'Nothing was kept (made-up).' } },
    });
    render(<MemoryPalace signedIn />);
    await waitFor(() => expect(screen.getAllByTestId('scene-item').length).toBe(3));
    fireEvent.click(screen.getAllByTestId('scene-item')[0]);
    await waitFor(() => expect(screen.getByTestId('memory-palace-place')).toBeTruthy());
    fireEvent.click(screen.getByTestId('memory-palace-put'));
    await waitFor(() => expect(screen.getByTestId('memory-palace-err').textContent).toContain('Nothing was kept (made-up).'));
  });

  it("says a scholar's dated confirmation of the file beside the verse, in place of the sentence that none is there (G184)", async () => {
    const DATED = 'A scholar confirmed this edition for this platform on 2026-12-28.';
    const [first, ...rest] = PLACED.walk as { verses?: object[] }[];
    serve({
      'GET /api/v1/qep/immersive': { status: 200, body: { hold: 'Hxx', open: true, said: 'open (made-up)' } },
      [`GET ${R}`]: { status: 200, body: { ...PLACED, walk: [{ ...first, verses: [{ ...first.verses?.[0], not_confirmed: null, confirmed: DATED }] }, ...rest] } },
    });
    render(<MemoryPalace signedIn />);
    fireEvent.click(await screen.findByTestId('memory-palace-walk'));
    await waitFor(() => expect(screen.getByTestId('memory-palace-not-confirmed').textContent).toBe(DATED));
  });
});
