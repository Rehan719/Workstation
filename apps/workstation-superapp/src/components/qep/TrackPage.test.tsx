// W1906 (P6.3 clauses 2, 5 and 7) - the four tracks, rendered against made-up answers in the routes' shapes: a held
// answer draws only its sentence (which says what opens it); the tracks are drawn in the server's order with what is
// missing; the next lesson is asked with the goal the learner stated in Settings and its why drawn; the record of
// completion is drawn with the server's sentence and is_credential false.
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { TrackPage } from './TrackPage';

type A = { status: number; body: object };
function serve(answers: Record<string, A>) {
  const sent: { url: string; method: string }[] = [];
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
    sent.push({ url, method: String(init?.method ?? 'GET') });
    const a = answers[`${String(init?.method ?? 'GET')} ${url}`] ?? { status: 404, body: { detail: 'not served' } };
    return { ok: a.status < 400, status: a.status, statusText: '', json: async () => a.body } as unknown as Response;
  }));
  return sent;
}
const shut = (id: string, name: string, order: number) => ({ id, name, order, state: 'not open', open: false,
  missing: ['no licensed text recorded for this track', 'no scholar rostered for this track'], course: [],
  said: `${name}: not open - no licensed text recorded for this track; no scholar rostered for this track` });
const TAJWID = { id: 'tajwid', name: 'Tajwid', order: 2, state: 'open', open: true, missing: [], said: 'Tajwid: open',
  course: [{ id: 'L-0123456789ab', version: 1, objective: 'made-up objective' }],
  finished: { lessons: 1, finished: ['L-0123456789ab'], complete: true } };
const TRACKS = { tracks: [shut('reading-foundations', 'Reading foundations', 1), TAJWID, shut('quranic-arabic', 'Quranic Arabic', 3),
  shut('tafsir', 'Tafsir', 4)], order: 'made-up order', basis: 'made-up basis' };

describe('TrackPage: the four tracks, the next lesson and the record of completion (W1906)', () => {
  afterEach(() => { vi.unstubAllGlobals(); localStorage.clear(); });

  //  after W2702 - a delivered feature's answer carries its one plain line, and the page draws it with the tracks
  it('draws the delivered line the server sends', async () => {
    serve({ 'GET /api/v1/qep/tracks': { status: 200, body: { ...TRACKS, delivered: 'Delivered for review: a scholar reviews this before it is released to the public.' } } });
    render(<TrackPage signedIn />);
    await waitFor(() => expect(screen.getByTestId('track-page-delivered').textContent).toBe('Delivered for review: a scholar reviews this before it is released to the public.'));
    expect(screen.getAllByTestId('track-state')).toHaveLength(4);
  });

  it('draws only the held sentence when the server holds the tracks', async () => {
    serve({ 'GET /api/v1/qep/tracks': { status: 403, body: { detail: 'Held: made-up. What opens them: made-up.' } } });
    render(<TrackPage signedIn />);
    await waitFor(() => expect(screen.getByTestId('track-page-held').textContent).toBe('Held: made-up. What opens them: made-up.'));
    expect(screen.queryByTestId('track')).toBeNull();
    expect(screen.queryByTestId('next-lesson')).toBeNull();
  });

  it('draws the tracks in order with what is missing, the suggestion for the stated goal and its why', async () => {
    localStorage.setItem('ws_user_prefs_v1', JSON.stringify({ learningGoal: 'recite-with-tajwid' }));
    const sent = serve({ 'GET /api/v1/qep/tracks': { status: 200, body: TRACKS },
      'GET /api/v1/qep/next-lesson?goal=recite-with-tajwid': { status: 200, body: { goal: 'recite-with-tajwid',
        lesson: { id: 'L-0123456789ab', objective: 'made-up objective', track: 'tajwid' }, why: 'made-up why', order: [] } },
      'POST /api/v1/qep/courses/tajwid/completion-record': { status: 200, body: { record: { is_credential: false,
        status: 'RECORDED' }, said: 'made-up: a record of completion, not a credential', is_credential: false } } });
    render(<TrackPage signedIn />);
    await waitFor(() => expect(screen.getAllByTestId('track-state').map(x => x.textContent)).toEqual(TRACKS.tracks.map(t => t.said)));
    await waitFor(() => expect(screen.getByTestId('next-lesson-why').textContent).toBe('made-up why'));
    expect(sent.some(s => s.url === '/api/v1/qep/next-lesson?goal=recite-with-tajwid')).toBe(true);
    expect(screen.getAllByTestId('track-record-ask')).toHaveLength(1);
    fireEvent.click(screen.getByTestId('track-record-ask'));
    await waitFor(() => expect(screen.getByTestId('track-record-said').textContent).toBe(
      'made-up: a record of completion, not a credential (is_credential: false)'));
  });
});
