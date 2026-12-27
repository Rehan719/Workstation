// G193 (FU-3554) - the other books' panel. The entries here are made up, in the shape GET /api/v1/economy/{vsb_id}/books/entries answers
// (integration_tests/test_g193_money.py holds the route to these keys).
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { BookReversal } from './BookReversal';

const BOOKS = {
  vsb_id: 'v-made-up', count: 2, virtual_only: true,
  entries: [
    { book: 'payout', entry_id: 'pay-1', at: '2026-01-01T00:00:00Z', amount_wst: 12, what: 'paid to the owner', reversed_by: null, reversible: true },
    { book: 'payout', entry_id: 'pay-0', at: null, amount_wst: 3, what: 'paid to the owner', reversed_by: 'pay-9', reversible: false },
  ],
  without_id: [{ book: 'return', count: 1, said: 'Returns on 1 holding(s) were recorded before a return had an id.' }],
  pay_runs: [{ run_id: 'run-1', lines: 2, reversed: ['p-1'], said: 'Each line of a released run is a posting.' }],
};
const HELD = { state: 'held', note: 'Held at Change Control for an administrator.' };

let asked: string[] = [];

function serve(read: { status: number; body: unknown }, write: { status: number; body: unknown } = { status: 200, body: HELD }) {
  const sent: { url: string; body: unknown }[] = [];
  asked = [];
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
    const post = init?.method === 'POST';
    if (post) sent.push({ url, body: JSON.parse(String(init?.body ?? 'null')) });
    else asked.push(url);
    const r = post ? write : read;
    return { ok: r.status < 400, status: r.status, statusText: '', json: async () => r.body };
  }));
  return sent;
}

describe('BookReversal', () => {
  afterEach(() => { vi.unstubAllGlobals(); });

  it('says what has no id, offers a reversal only where the server does, and asks it with the id typed back', async () => {
    const sent = serve({ status: 200, body: BOOKS });
    render(<BookReversal vsbId="v-made-up" />);
    fireEvent.click(await screen.findByTestId('reverse-entry-pay-1'));
    expect(asked[0]).toBe('/api/v1/economy/v-made-up/books/entries');
    expect(screen.queryByTestId('reverse-entry-pay-0')).toBeNull();
    expect(screen.getByTestId('book-pay-0').textContent).toContain('Reversed by pay-9');
    expect(screen.getByTestId('books-without-id-return').textContent).toBe(BOOKS.without_id[0].said);
    expect(screen.getByTestId('book-run-run-1').textContent).toContain('1 of 2 lines reversed');
    fireEvent.change(screen.getByTestId('entry-reversal-reason'), { target: { value: 'made up' } });
    const go = screen.getByRole('button', { name: 'Ask for the reversal' }) as HTMLButtonElement;
    expect(go.disabled).toBe(true);
    fireEvent.change(screen.getByTestId('ask-type-back'), { target: { value: 'pay-1' } });
    fireEvent.click(go);
    await waitFor(() => expect(screen.getByTestId('entry-reversal-answer').textContent).toBe(HELD.note));
    expect(sent).toEqual([{ url: '/api/v1/economy/v-made-up/books/payout/pay-1/reverse', body: { reason: 'made up' } }]);
  });

  it('a refused reversal says why, and says nothing was asked for', async () => {
    serve({ status: 200, body: BOOKS }, { status: 409, body: { detail: 'The payout pay-1 was already reversed. Nothing was changed.' } });
    render(<BookReversal vsbId="v-made-up" />);
    fireEvent.click(await screen.findByTestId('reverse-entry-pay-1'));
    fireEvent.change(screen.getByTestId('entry-reversal-reason'), { target: { value: 'made up' } });
    fireEvent.change(screen.getByTestId('ask-type-back'), { target: { value: 'pay-1' } });
    fireEvent.click(screen.getByRole('button', { name: 'Ask for the reversal' }));
    await waitFor(() => expect(screen.getByTestId('entry-reversal-refused').textContent).toContain('was already reversed. Nothing was changed.'));
    expect(screen.queryByTestId('entry-reversal-answer')).toBeNull();
  });

  it('a reversal cut off between two books is said, and can be finished', async () => {
    serve({ status: 200, body: { ...BOOKS, entries: [{ ...BOOKS.entries[1], reversible: true, unfinished: true }] } });
    render(<BookReversal vsbId="v-made-up" />);
    await waitFor(() => expect(screen.getByTestId('reverse-entry-pay-0').textContent).toBe('Finish the reversal'));
    expect(screen.getByTestId('book-pay-0').textContent).toContain('is not finished');
    expect(screen.getByTestId('book-pay-0').textContent).not.toContain('Reversed by');
  });

  it('a failed read is said, never drawn as empty books', async () => {
    serve({ status: 503, body: { detail: 'A book could not be read whole.' } });
    render(<BookReversal vsbId="v-made-up" />);
    await waitFor(() => expect(screen.getByTestId('books-unread').textContent).toContain('A book could not be read whole.'));
    expect(screen.queryByTestId('books-empty')).toBeNull();
  });

  it('the question opens in the pressed entry, in view, with the keyboard in it, and gives the keyboard back', async () => {
    serve({ status: 200, body: BOOKS });
    const seen: Element[] = [];
    Element.prototype.scrollIntoView = function (this: Element) { seen.push(this); };
    render(<BookReversal vsbId="v-made-up" />);
    const button = await screen.findByTestId('reverse-entry-pay-1');
    button.focus();
    fireEvent.click(button);
    const here = screen.getByTestId('question-here');
    expect(screen.getByTestId('book-pay-1').contains(here)).toBe(true);
    expect(here.contains(screen.getByTestId('ask-question'))).toBe(true);
    expect(document.activeElement).toBe(screen.getByTestId('entry-reversal-reason'));
    expect(seen).toEqual([here]);
    //  44 pixels for a finger on a narrow page, 24 on a wide one
    const keep = screen.getAllByRole('button', { name: /^Keep the/ })[0];
    for (const b of [button, keep]) for (const c of ['min-h-[44px]', 'sm:min-h-[24px]']) expect(b.className.split(' ')).toContain(c);
    fireEvent.click(keep);
    expect(screen.queryByTestId('question-here')).toBeNull();
    expect(document.activeElement).toBe(button);
  });
});
