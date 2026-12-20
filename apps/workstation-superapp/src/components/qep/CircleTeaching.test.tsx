// W1828 (merged round M44; P5.17 clause 4) — the educator's note pinned to a word and the educator's attestation, held
// from the public, rendered against stand-in answers in the server's shape (made-up accounts; no fixture is read).
// Held, only the server's sentence is drawn; the learner reads the note beside its passage by the word's number and
// deletes it from their view; the educator pins by number (never a typed word) and sees their attestation with the
// platform's sentence around it and "not shown to the learner until a scholar has reviewed this wording".
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { CircleTeaching } from './CircleTeaching';

type Answer = { status: number; body: unknown };

function standIn(answers: Record<string, Answer>) {
  const calls: { url: string; method: string; body: unknown }[] = [];
  const fetchMock = vi.fn(async (url: string, init: RequestInit = {}) => {
    const method = (init.method ?? 'GET').toUpperCase();
    calls.push({ url, method, body: init.body ? JSON.parse(String(init.body)) : undefined });
    const a = answers[`${method} ${url}`] ?? { status: 404, body: { detail: `not served here: ${method} ${url}` } };
    return new Response(JSON.stringify(a.body), { status: a.status, headers: { 'Content-Type': 'application/json' } });
  });
  vi.stubGlobal('fetch', fetchMock);
  return calls;
}

afterEach(() => { vi.unstubAllGlobals(); });

const WORDING = 'An attestation recorded by the circle\'s educator, a sentence of this test';
const HELD_SAID = 'not shown to the learner until a scholar has reviewed this wording';
const LEARNER: Answer = { status: 200, body: {
  as: 'learner', basis: 'notes your educator pinned to a word',
  word_notes: [{ id: 'w-1', assignment: 'a-1', passage: 'quran-uthmani/hafs/1:2', word: 3, note: 'a made-up note on this word',
    pinned_on: '2026-12-01', from: 'made-up-educator' }],
  attestations: [] } };
const EDUCATOR: Answer = { status: 200, body: {
  as: 'educator', basis: 'your own circle only', wording: WORDING, wording_reviewed: false,
  assignments: [{ id: 'a-1', learner: 'made-up-learner-a', passage: 'quran-uthmani/hafs/1:2' }],
  word_notes: [],
  attestations: [{ id: 't-1', learner: 'made-up-learner-a', attested: 'made-up words of the educator', attested_on: '2026-12-01',
    recorded_on: '2026-12-01', wording: WORDING, said: HELD_SAID, shown_to_learner: false }] } };

describe('CircleTeaching (W1828; held)', () => {
  it('held: draws only the server sentence, and asks nothing with sign-in off', async () => {
    const calls = standIn({ 'GET /api/v1/qep/circle/teaching': { status: 423, body: { detail: 'held in this test' } } });
    const { rerender } = render(<CircleTeaching signedIn={false} />);
    expect(calls).toEqual([]);
    rerender(<CircleTeaching signedIn />);
    await waitFor(() => expect(screen.getByTestId('qep-teaching-held').textContent).toBe('held in this test'));
    expect(screen.queryByTestId('qep-teaching')).toBeNull();
  });

  it('the learner reads the note beside its passage by the word number, and deletes it from their view', async () => {
    const calls = standIn({ 'GET /api/v1/qep/circle/teaching': LEARNER,
      'DELETE /api/v1/qep/circle/word-notes/w-1?confirm=delete%20this%20note': { status: 200, body: { deleted: 'w-1' } } });
    render(<CircleTeaching signedIn />);
    await waitFor(() => expect(screen.getByTestId('qep-word-note').textContent).toContain('quran-uthmani/hafs/1:2 · word 3'));
    expect(screen.getByTestId('qep-word-note').textContent).toContain("your educator's words: a made-up note on this word");
    expect(screen.queryByTestId('qep-attestations-learner')).toBeNull();
    expect(screen.queryByTestId('qep-teaching-educator')).toBeNull();
    fireEvent.click(screen.getByTestId('qep-word-note-delete'));
    expect(calls.some(c => c.method === 'DELETE')).toBe(false);          // G58 (FU-2703) - asked first
    fireEvent.change(screen.getByTestId('ask-type-back'), { target: { value: 'delete this note' } });
    fireEvent.click(screen.getByTestId('ask-choose-delete'));
    await waitFor(() => expect(calls.some(c => c.method === 'DELETE' && c.url === '/api/v1/qep/circle/word-notes/w-1?confirm=delete%20this%20note')).toBe(true));
    await waitFor(() => expect(screen.getByTestId('qep-teaching-msg').textContent).toBe('The note is deleted from your view.'));
  });

  it("the educator's held attestation says it is not shown to the learner, and a note is pinned by the word's number", async () => {
    const calls = standIn({ 'GET /api/v1/qep/circle/teaching': EDUCATOR,
      'POST /api/v1/qep/circle/word-notes': { status: 200, body: { word_note: {} } } });
    render(<CircleTeaching signedIn />);
    await waitFor(() => expect(screen.getByTestId('qep-attestation-said').textContent).toBe(HELD_SAID));
    expect(screen.getByTestId('qep-attestation').textContent).toContain(WORDING);
    expect(screen.getByTestId('qep-attestation').textContent).toContain('made-up words of the educator');
    fireEvent.change(screen.getByTestId('qep-word-note-assignment'), { target: { value: 'a-1' } });
    fireEvent.change(screen.getByTestId('qep-word-note-word'), { target: { value: '4' } });
    fireEvent.change(screen.getByTestId('qep-word-note-text'), { target: { value: 'a made-up note' } });
    fireEvent.click(screen.getByTestId('qep-word-note-pin'));
    await waitFor(() => expect(calls.find(c => c.method === 'POST')?.body).toEqual(
      { assignment: 'a-1', word: 4, note: 'a made-up note' }));
  });

  it('a refusal is said in the server words', async () => {
    standIn({ 'GET /api/v1/qep/circle/teaching': EDUCATOR,
      'POST /api/v1/qep/circle/attestations': { status: 409, body: { detail: 'a refusal of this test' } } });
    render(<CircleTeaching signedIn />);
    await waitFor(() => expect(screen.getByTestId('qep-attest-record')).toBeTruthy());
    fireEvent.click(screen.getByTestId('qep-attest-record'));
    await waitFor(() => expect(screen.getByTestId('qep-teaching-msg').textContent).toBe('a refusal of this test'));
  });
});
