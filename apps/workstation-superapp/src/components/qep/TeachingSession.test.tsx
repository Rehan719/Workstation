// G52 (W1916, P6.8 clauses 1 and 3) - live teaching: held in the server's words; recording held for every account.
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { TeachingSession } from './TeachingSession';

const HELD = 'Held: live teaching sessions and their recording and transcription store are built and held from the public until the first stage\'s review.';
const CAPTURE = 'held: no recording policy is approved. Recording, transcription and live transcription are held for every account.';
const ok = (body: unknown) => ({ ok: true, status: 200, statusText: '', json: async () => body }) as unknown as Response;
const no = (status: number, detail: string) => ({ ok: false, status, statusText: '', json: async () => ({ detail }) }) as unknown as Response;

describe('live teaching (W1916)', () => {
  afterEach(() => { vi.unstubAllGlobals(); });

  it('W1916 shows the hold in the server\'s words', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => no(423, HELD)));
    render(<TeachingSession signedIn />);
    await waitFor(() => expect(screen.getByRole('alert').textContent).toBe(HELD));
  });

  it('W1916 lists the caller\'s sessions and says recording is held', async () => {
    vi.stubGlobal('fetch', vi.fn(async (url: string) => (url.endsWith('/records/capture') ? no(423, CAPTURE) : ok({
      sessions: [{ id: 'ts-aaaaaaaaaaaa', kind: 'one_to_one', title: 'Made-up session', starts_at: '2026-12-21T10:00Z', minutes: 45, state: 'scheduled', you: 'learner', teacher: 'made-up-teacher', learners: 1 }],
      held: { hold: 'H15', held: true, opens_when: 'a policy', recording: CAPTURE, said: 'Led by the circle\'s named teacher.' } }))));
    render(<TeachingSession signedIn />);
    await waitFor(() => expect(screen.getByText(/Made-up session/)).toBeTruthy());
    expect(screen.getByTestId('teaching-held').textContent).toContain('Held (H15)');
    fireEvent.click(screen.getByRole('button', { name: 'Open' }));
    fireEvent.click(screen.getByRole('button', { name: 'Record this session' }));
    await waitFor(() => expect(screen.getAllByRole('status').some(s => (s.textContent ?? '').includes('no recording policy is approved'))).toBe(true));
  });

  it('G158 (FU-2895) asks for a transcript of the made-up recordings: held in the server\'s words, or each line labelled a machine\'s', async () => {
    const SESSIONS = { sessions: [{ id: 'ts-aaaaaaaaaaaa', kind: 'one_to_one', title: 'Made-up session', starts_at: '2026-12-21T10:00Z', minutes: 45, state: 'scheduled', you: 'learner', teacher: 'made-up-teacher', learners: 1 }],
      held: { hold: 'H15', held: true, opens_when: 'a policy', recording: CAPTURE, said: '' } };
    let answer = no(423, CAPTURE);
    vi.stubGlobal('fetch', vi.fn(async (url: string) => (url.endsWith('/records/transcribe') ? answer : ok(SESSIONS))));
    render(<TeachingSession signedIn />);
    fireEvent.click(await screen.findByRole('button', { name: 'Open' }));
    fireEvent.click(screen.getByRole('button', { name: 'Transcribe the made-up recordings' }));
    await waitFor(() => expect(screen.getAllByRole('status').some(s => (s.textContent ?? '').includes(CAPTURE))).toBe(true));
    expect(screen.queryByTestId('teaching-transcripts')).toBeNull();
    answer = ok({ said: '1 made-up recording(s) transcribed on this machine.', items: [
      { item_id: 'tr-1', kind: 'recording', label: 'made-up recording', participant_label: 'the teacher', text: null },
      { item_id: 'tr-2', kind: 'transcript', label: 'machine transcription of a made-up recording, not checked by a person', participant_label: 'the teacher', text: 'made-up words' }] });
    fireEvent.click(screen.getByRole('button', { name: 'Transcribe the made-up recordings' }));
    const list = await screen.findByTestId('teaching-transcripts');
    expect(list.textContent).toBe('the teacher (machine transcription of a made-up recording, not checked by a person): made-up words');
  });
});
