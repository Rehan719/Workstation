// W1908 (P6.4 clause 1) - the map of the learner's own reviews, rendered against a made-up answer in the route's shape:
// the server's sentence that it is a count and not a certification, a grid of the 114 surahs moved by the keyboard, and
// the same counts as a table. A held answer's sentence is shown and nothing else.
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { ReviewMap } from './ReviewMap';
import { MemorisationExtras } from './MemorisationExtras';

const SAID = 'A count of your reviews, not a hifz certification (made-up).';
const MAP = {
  said: SAID, reviews_counted: 4, by_surah: [{ surah: 2, reviews: 3 }, { surah: 114, reviews: 1 }],
  by_page: [{ page: 2, reviews: 3 }], page_not_known: 1, counts_basis: 'made-up counts basis.', page_basis: 'made-up page basis.',
};

function serve(fixed: Record<string, { status: number; body: object }>) {
  const asked: string[] = [];
  vi.stubGlobal('fetch', vi.fn(async (url: string) => {
    asked.push(url);
    const a = fixed[url] ?? { status: 404, body: { detail: `not served: ${url}` } };
    return { ok: a.status < 400, status: a.status, statusText: '', json: async () => a.body } as unknown as Response;
  }));
  return asked;
}

describe('ReviewMap: a count of the learner own reviews, never a certification (W1908)', () => {
  afterEach(() => { vi.unstubAllGlobals(); });

  it('says it is a count, draws the 114 surahs with the counts, and moves by the keyboard', async () => {
    serve({ '/api/v1/qep/memorisation/map/w1908-made-up': { status: 200, body: MAP } });
    render(<ReviewMap uid="w1908-made-up" />);
    await waitFor(() => expect(screen.getByTestId('review-map-said').textContent).toBe(SAID));
    const cells = screen.getAllByTestId('review-map-cell');
    expect(cells.length).toBe(114);
    expect(cells[1].getAttribute('aria-label')).toBe('Surah 2: 3 review(s)');
    expect(cells[113].getAttribute('aria-label')).toBe('Surah 114: 1 review(s)');
    expect(cells[0].getAttribute('tabindex')).toBe('0');
    cells[0].focus();
    fireEvent.keyDown(screen.getByTestId('review-map-grid'), { key: 'ArrowRight' });
    expect(document.activeElement).toBe(cells[1]);
    fireEvent.keyDown(screen.getByTestId('review-map-grid'), { key: 'ArrowDown' });
    expect(document.activeElement).toBe(cells[11]);
    fireEvent.keyDown(screen.getByTestId('review-map-grid'), { key: 'End' });
    expect(document.activeElement).toBe(cells[113]);
    fireEvent.click(screen.getByTestId('review-map-as-table'));
    await waitFor(() => expect(screen.getByTestId('review-map-tables').textContent).toContain('Reviews by page'));
    expect(screen.getAllByRole('row').length).toBe(1 + 2 + 1 + 1);   // two heads, two surahs, one page
    expect(document.body.textContent).not.toMatch(/memorised|certified|well done|score/i);
  });

  it('says the server refusal when the map is held', async () => {
    serve({ '/api/v1/qep/memorisation/map/w1908-made-up': { status: 403, body: { detail: 'held (made-up)' } } });
    render(<ReviewMap uid="w1908-made-up" />);
    await waitFor(() => expect(screen.getByTestId('review-map-error').textContent).toContain('held (made-up)'));
  });

  it('draws only the held sentence and the tips answer when the extras are held', async () => {
    const asked = serve({
      '/api/v1/qep/memorisation/extras': { status: 200, body: { hold: 'Hxx', open: false, said: 'held (made-up)' } },
      '/api/v1/qep/memorisation/tips': { status: 200, body: { tips: [], said: 'held: no reviewed method source yet (made-up)' } },
    });
    render(<MemorisationExtras uid="w1908-made-up" />);
    await waitFor(() => expect(screen.getByTestId('memorisation-extras-said').textContent).toBe('held (made-up)'));
    await waitFor(() => expect(screen.getByTestId('method-tips-said').textContent).toContain('no reviewed method source'));
    expect(screen.queryByTestId('review-map')).toBeNull();
    expect(screen.queryByTestId('plan-file')).toBeNull();
    expect(screen.queryByTestId('method-tip')).toBeNull();
    expect(asked.some(u => u.includes('/memorisation/map/'))).toBe(false);
  });
});
