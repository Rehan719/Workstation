// G30 (W1806, P5.9 clause 6) - the books view, rendered against the books route's own answers
// (EntityBooksView.fixture.json, captured by scripts/round_tools/captures/g30_books_capture.py on a fresh store with
// two made-up entities): each figure drawn under its own label and never added to another, the totals sentence as the
// server says it, and what could not be read drawn as not read, never as none.
import { render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from './EntityBooksView.fixture.json';
import { BooksFiguresPanel } from './BooksFiguresPanel';

function serve(body: unknown, status = 200) {
  vi.stubGlobal('fetch', vi.fn(async () => ({ ok: status < 400, status, statusText: '', json: async () => body })));
}

describe("BooksFiguresPanel, rendered against the books route's own answers", () => {
  afterEach(() => { vi.unstubAllGlobals(); });

  it('draws every figure under its own label, as many as the server gave, and adds none', async () => {
    serve(captured.books);
    render(<BooksFiguresPanel vsbId={captured.vsb_id} />);
    await waitFor(() => expect(screen.getByTestId('books-said').textContent).toBe(captured.books.said));
    for (const label of ['virtual', 'declared', 'forecast']) {
      const want = captured.books.figures.filter(f => f.label === label);
      const drawn = screen.queryAllByTestId(`books-figure-${label}`);
      expect(drawn.length).toBe(want.length);
      want.forEach((f, i) => expect(drawn[i].textContent).toContain(f.shown as string));
      expect(screen.getByTestId(`books-label-${label}`).textContent).toContain(captured.books.labels[label as 'virtual']);
    }
    expect(screen.getByTestId('books-totals').textContent).toBe(captured.books.totals_said);
    expect(screen.queryByTestId('books-not-read')).toBeNull();
    //  no figure drawn is a sum: GBP 40.00 and GBP 1,250.50 are never drawn as 1,290.50
    expect(document.body.textContent).not.toContain('1,290.50');
    expect(screen.queryByText(/^Total\b/)).toBeNull();
    expect(screen.getByTestId('books-reconciliation').textContent).toContain('0 marked settled with no posting');
  });

  it('draws a section the server could not read as not read, with its reason, and still draws the rest', async () => {
    serve(captured.books_unread);
    render(<BooksFiguresPanel vsbId={captured.vsb_id} />);
    const nr = await screen.findByTestId('books-not-read');
    for (const n of captured.books_unread.not_read) expect(nr.textContent).toContain(`Not read: ${n.section}`);
    expect(screen.queryAllByTestId('books-figure-declared').length).toBe(
      captured.books_unread.figures.filter(f => f.label === 'declared').length);
  });

  it('a failed read is said, never drawn as empty books', async () => {
    serve({ detail: 'VSB x not found.' }, 404);
    render(<BooksFiguresPanel vsbId={captured.vsb_id} />);
    await waitFor(() => expect(screen.getByTestId('books-unread').textContent).toContain('HTTP 404'));
    expect(screen.queryByTestId('books-figures')).toBeNull();
  });
});
