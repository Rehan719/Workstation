// G136c (P18.20; FU-3141) - the kind of engagement on a seat, rendered against the seats route's answer (G132): the
// owner chooses one word of the server's own list, "not stated" by default (no word sent); a person's seat draws that
// one word and nothing else about the person - a word outside the server's list is never drawn; the server's
// employees count is drawn as it said it.
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from './SeatsPanel.fixture.json';
import { SeatsPanel } from './SeatsPanel';

const WORDS = ['employee', 'contractor', 'adviser', 'volunteer'];

function serve(read: unknown) {
  const sent: { url: string; method: string; body: unknown }[] = [];
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
    const method = init?.method ?? 'GET';
    if (method !== 'GET') sent.push({ url, method, body: JSON.parse(String(init?.body ?? 'null')) });
    return { ok: true, status: 200, statusText: '', json: async () => (method === 'GET' ? read : {}) };
  }));
  return sent;
}

const withWord = (word: unknown, extra: Record<string, unknown> = {}) => {
  const seats = captured.filled.seats.map(s => (s.fill.kind === 'person' ? { ...s, fill: { ...s.fill, engagement: word, ...extra } } : s));
  return { ...captured.filled, seats, employees: word === 'employee' ? 1 : 0, engagements: WORDS };
};

describe('SeatsPanel, the kind of engagement', () => {
  afterEach(() => { vi.unstubAllGlobals(); });

  it("draws the person's one word and the server's employees count", async () => {
    serve(withWord('employee'));
    render(<SeatsPanel vsbId={captured.vsb_id} />);
    const person = captured.filled.seats.find(s => s.fill.kind === 'person')!;
    await waitFor(() => expect(screen.getByTestId(`seat-engagement-${person.seat_id}`).textContent).toBe('employee'));
    expect(screen.getByTestId('seats-employees').textContent).toBe('Employees: 1');
  });

  it("never draws a word outside the server's list, nor any other field about the person", async () => {
    serve(withWord('staff', { salary: 'made-up 9000', notes: 'made-up note' }));
    render(<SeatsPanel vsbId={captured.vsb_id} />);
    const person = captured.filled.seats.find(s => s.fill.kind === 'person')!;
    await waitFor(() => expect(screen.getByTestId(`seat-${person.seat_id}`)).toBeTruthy());
    expect(screen.queryByTestId(`seat-engagement-${person.seat_id}`)).toBeNull();
    const text = screen.getByTestId('entity-seats').textContent!;
    for (const w of ['staff', 'made-up 9000', 'made-up note']) expect(text).not.toContain(w);
  });

  it("offers the server's four words with not stated as the default, and sends the word chosen only", async () => {
    const sent = serve(withWord(null));
    render(<SeatsPanel vsbId={captured.vsb_id} />);
    const choice = await screen.findByLabelText('Kind of engagement (one word)') as HTMLSelectElement;
    expect(Array.from(choice.options).map(o => o.textContent)).toEqual(['not stated', ...WORDS]);
    expect(choice.value).toBe('');
    fireEvent.change(screen.getByLabelText('Seat'), { target: { value: 'dir_finance' } });
    fireEvent.change(screen.getByLabelText('Display label'), { target: { value: 'Made-up Person' } });
    fireEvent.click(screen.getByText('Put a person in this seat'));
    await waitFor(() => expect(sent).toHaveLength(1));
    expect(sent[0].body).toEqual({ kind: 'person', label: 'Made-up Person' });
    fireEvent.change(screen.getByLabelText('Seat'), { target: { value: 'dir_finance' } });
    fireEvent.change(screen.getByLabelText('Display label'), { target: { value: 'Made-up Person' } });
    fireEvent.change(choice, { target: { value: 'adviser' } });
    fireEvent.click(screen.getByText('Put a person in this seat'));
    await waitFor(() => expect(sent).toHaveLength(2));
    expect(sent[1].body).toEqual({ kind: 'person', label: 'Made-up Person', engagement: 'adviser' });
  });
});
