// W2210 (merged round G28; P9.10 clause 2) - the mentoring panel: expertise "declared, not verified"; the mentee
// chooses what the mentor sees; feedback in words with no score; the safeguarding lead named.
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { Mentoring } from './Mentoring';

const SAFE = { lead: 'the Owner', said: 'If anything in mentoring worries you, tell the safeguarding lead (the Owner).' };
const pair = (you: 'mentee' | 'mentor') => ({
  pair_id: 'mp-aaaaaaaaaaaa', you_are: you, state: 'active', mentor_label: 'Made-up M', mentee_label: 'Made-up E',
  expertise: 'made-up bookkeeping', expertise_is: 'declared, not verified', opted_in: { mentee: true, mentor: true }, ended: null,
  items: [{ item_id: 'mi-aaaaaaaaaaaa', kind: 'plan', text: 'made-up plan', removed: null, shared: false }],
  feedback: [{ words: 'Made-up words.', at: '2026-12-12T00:00:00Z' }], what_the_mentor_sees: 'only the items the mentee shares',
  meets: 'Mentoring opens no room of its own.', safeguarding: SAFE });

function stub(you: 'mentee' | 'mentor', calls: { url: string; body: unknown }[]) {
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
    if (init?.method === 'POST') calls.push({ url, body: JSON.parse(String(init.body ?? 'null')) });
    return { ok: true, status: 200, statusText: '', json: async () => ({
      offers: [{ offer_id: 'mo-aaaaaaaaaaaa', mentor_label: 'Made-up M', expertise: 'made-up bookkeeping', expertise_is: 'declared, not verified', state: 'open', yours: false }],
      pairs: [pair(you)], who_reads: 'A pair is read by its mentor and its mentee only.', meets: 'x', safeguarding: SAFE }) } as unknown as Response;
  }));
}

describe('the mentoring panel (W2210)', () => {
  afterEach(() => { vi.unstubAllGlobals(); });

  it('W2210 the mentee shares by their own act; expertise is declared; the safeguarding lead is named', async () => {
    const calls: { url: string; body: unknown }[] = [];
    stub('mentee', calls);
    render(<Mentoring vsbId="vsb-a" />);
    expect((await screen.findAllByText(/declared, not verified/)).length).toBeGreaterThan(0);
    expect(screen.getByTestId('safeguarding-lead').textContent).toMatch(/safeguarding lead \(the Owner\)/);
    expect(screen.getByText(/only you see it/)).toBeTruthy();
    fireEvent.click(screen.getByRole('button', { name: 'Share with the mentor' }));
    expect(calls[0]).toEqual({ url: '/api/v1/org/vsb-a/mentoring/pairs/mp-aaaaaaaaaaaa/acts', body: { act: 'share', item_id: 'mi-aaaaaaaaaaaa' } });
    expect(screen.queryByLabelText(/Feedback, in words/)).toBeNull();
    //  G168 (FU-3445)
    await waitFor(() => expect(screen.getByTestId('safeguarding').textContent).toBe('If anything in mentoring worries you, tell the safeguarding lead (the Owner).'));
  });

  it('W2210 the mentor gives feedback in words only: no score is asked for or shown', async () => {
    const calls: { url: string; body: unknown }[] = [];
    stub('mentor', calls);
    render(<Mentoring vsbId="vsb-a" />);
    const box = await screen.findByLabelText(/Feedback, in words/);
    expect(screen.queryByText(/score|rating|rank|stars/i)).toBeNull();
    expect(screen.queryByRole('spinbutton')).toBeNull();
    fireEvent.change(box, { target: { value: 'Made-up: a clear plan.' } });
    fireEvent.click(screen.getByRole('button', { name: 'Give it' }));
    expect(calls[0].body).toEqual({ act: 'feedback', words: 'Made-up: a clear plan.' });
    expect(screen.queryByRole('button', { name: 'Remove' })).toBeNull();
  });
});
