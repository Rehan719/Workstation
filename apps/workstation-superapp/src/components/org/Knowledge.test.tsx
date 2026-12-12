// W2209 (merged round G17; P9.9) - the knowledge panel: every sentence of an AI answer says what it rests on, a refused
// sentence is counted, and a revoked answer shows nothing of itself.
import { fireEvent, render, screen } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { Knowledge } from './Knowledge';

const R = { record_id: 'kr-aaaaaaaaaaaa', kind: 'sop', title: 'Opening', version: 2, author_label: 'P', state: 'active', yours: false, review_by: '2027-01-01' };

function stub(answer: unknown) {
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => ({
    ok: true, status: 200, statusText: '', json: async () => (init?.method === 'POST' ? answer : { records: [R] }),
  }) as unknown as Response));
}

describe('the knowledge panel (W2209)', () => {
  afterEach(() => { vi.unstubAllGlobals(); });

  it('W2209 labels each sentence with what it rests on and counts a refused one', async () => {
    stub({ derived_id: 'ka-aaaaaaaaaaaa', question: 'q', label: 'AI answer over the entity\'s records: each sentence says what it rests on', revoked: null,
      sentences: [{ text: 'The stall opens at nine.', label: 'retrieved', rests_on: [{ record_id: 'kr-aaaaaaaaaaaa', version: 2 }] },
        { text: 'Assumed: five days.', label: 'assumed', rests_on: [] }],
      refused_note: '1 sentence(s) of the AI\'s draft were left out: nothing in the records supports them' });
    render(<Knowledge vsbId="vsb-a" />);
    await screen.findByText(/Opening/);
    fireEvent.change(screen.getByLabelText(/Ask the records/), { target: { value: 'when does it open' } });
    fireEvent.click(screen.getByRole('button', { name: 'Ask' }));
    expect(await screen.findByText(/\[retrieved: kr-aaaaaaaaaaaa v2\]/)).toBeTruthy();
    expect(screen.getByText(/\[assumed\]/)).toBeTruthy();
    expect(screen.getByText(/were left out: nothing in the records supports them/)).toBeTruthy();
  });

  it('W2209 shows a revoked answer as revoked, with none of its sentences', async () => {
    stub({ derived_id: 'ka-aaaaaaaaaaaa', question: 'q', label: 'x', revoked: 'withdrawn: a record this answer rested on was withdrawn', sentences: [], refused_note: null });
    render(<Knowledge vsbId="vsb-a" />);
    await screen.findByText(/Opening/);
    fireEvent.change(screen.getByLabelText(/Ask the records/), { target: { value: 'q' } });
    fireEvent.click(screen.getByRole('button', { name: 'Ask' }));
    expect(await screen.findByText(/withdrawn: a record this answer rested on was withdrawn/)).toBeTruthy();
    expect(screen.queryByRole('list', { name: /sentences/ })).toBeNull();
  });
});
