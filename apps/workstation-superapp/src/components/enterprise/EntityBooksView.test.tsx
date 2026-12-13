// G30 (W1805, W1806; P5.9 clauses 4 to 6) - an entity's books on its page, rendered against the routes' own answers
// (EntityBooksView.fixture.json, captured by scripts/round_tools/captures/g30_books_capture.py): the three panels
// each read their own route, and one that could not read says so while the others still draw.
import { render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from './EntityBooksView.fixture.json';
import { EntityBooksView } from './EntityBooksView';

describe("EntityBooksView, rendered against the routes' own answers", () => {
  afterEach(() => { vi.unstubAllGlobals(); });

  it('draws the figures, the calendar and the funding records, each from its own route', async () => {
    const asked: string[] = [];
    vi.stubGlobal('fetch', vi.fn(async (url: string) => {
      asked.push(url);
      const body = url.endsWith('/books') ? captured.books : url.endsWith('/obligations') ? captured.obligations
        : url.endsWith('/funding') ? null : {};
      const status = body === null ? 503 : 200;
      return { ok: status < 400, status, statusText: '', json: async () => body ?? { detail: 'the funding store could not be read' } };
    }));
    render(<EntityBooksView vsbId={captured.vsb_id} />);
    await waitFor(() => expect(screen.getByTestId('books-said').textContent).toBe(captured.books.said));
    await waitFor(() => expect(screen.getByTestId('obligations-said').textContent).toBe(captured.obligations.said));
    await waitFor(() => expect(screen.getByTestId('funding-unread').textContent).toContain('HTTP 503'));
    expect(asked.sort()).toEqual([`/api/v1/economy/${captured.vsb_id}/books`, `/api/v1/economy/${captured.vsb_id}/funding`,
      `/api/v1/economy/${captured.vsb_id}/obligations`]);
  });
});
