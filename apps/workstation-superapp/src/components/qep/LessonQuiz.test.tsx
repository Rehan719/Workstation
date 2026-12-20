// G49 (W1907, FU-2878) - the lesson player's quiz and its pacing, rendered against made-up answers in the routes'
// shapes: the quiz is drawn only as the server answers it (never a key), the choices are sent as one per question and
// the server's sentence that it says nothing about recitation is shown; badges are read only after the learner finishes;
// with the person's pacing "unhurried" a lesson is played one part at a time. No Arabic is typed.
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { LessonPlayer } from './LessonPlayer';

const LID = 'L-0123456789ab';
const PARTS = [
  { part: 'objective', text: 'made-up objective', text_equivalent: 'te objective' },
  { part: 'tradition', text: 'a made-up tradition', text_equivalent: 'te tradition' },
  { part: 'lesson', text: 'made-up lesson body', text_equivalent: 'te lesson' },
];
const LESSON = { id: LID, version: 1, track: 'tajwid', track_name: 'Tajwid', parts: PARTS, approved: 'made-up approval',
  author: 'an author the Owner named' };
const NOT_RECITATION = 'made-up: a check of written knowledge only; it says nothing about your recitation.';
const QUIZ = { quiz: { version: 1, approved: 'made-up approval of the quiz', said: NOT_RECITATION,
  questions: [{ n: 1, prompt: 'made-up question one', choices: ['first', 'second'] },
              { n: 2, prompt: 'made-up question two', choices: ['a', 'b', 'c'] }] }, said: NOT_RECITATION };

type A = { status: number; body: object };
function serve(answers: Record<string, A>) {
  const sent: { url: string; method: string; body?: string }[] = [];
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
    sent.push({ url, method: String(init?.method ?? 'GET'), body: init?.body as string | undefined });
    const a = answers[`${String(init?.method ?? 'GET')} ${url}`] ?? { status: 404, body: { detail: 'not served' } };
    return { ok: a.status < 400, status: a.status, statusText: '', json: async () => a.body } as unknown as Response;
  }));
  return sent;
}

describe('LessonPlayer: the quiz (W1907) and the pacing (FU-2878)', () => {
  afterEach(() => { vi.unstubAllGlobals(); localStorage.clear(); });

  it('draws the approved quiz without a key, sends one choice per question and says the server\'s sentence', async () => {
    const sent = serve({ [`GET /api/v1/qep/player/${LID}`]: { status: 200, body: { lesson: LESSON, basis: 'b' } },
      [`GET /api/v1/qep/lesson-quizzes/${LID}`]: { status: 200, body: QUIZ },
      [`POST /api/v1/qep/lesson-quizzes/${LID}/answers`]: { status: 200, body: {
        each: [{ n: 1, matches_key: true }, { n: 2, matches_key: false }], said: `1 of 2. ${NOT_RECITATION}`,
        kept_said: 'made-up: kept' } } });
    render(<LessonPlayer lessonId={LID} />);
    await waitFor(() => expect(screen.getAllByTestId('lesson-quiz-question')).toHaveLength(2));
    expect(screen.getByTestId('lesson-quiz-said').textContent).toBe(NOT_RECITATION);
    expect(document.body.textContent).not.toMatch(/\bkey:/i);
    fireEvent.click(screen.getByLabelText('second'));
    fireEvent.click(screen.getByLabelText('c'));
    fireEvent.click(screen.getByTestId('lesson-quiz-send'));
    await waitFor(() => expect(screen.getByTestId('lesson-quiz-result').textContent).toContain(NOT_RECITATION));
    const post = sent.find(s => s.method === 'POST');
    expect(JSON.parse(String(post?.body))).toEqual({ version: 1, answers: [1, 2] });
    expect(screen.getAllByTestId('lesson-quiz-each').map(x => x.textContent)).toEqual([
      'Matches the key a scholar approved.', 'Does not match the key a scholar approved.']);
    expect(sent.some(s => s.url === '/api/v1/qep/badges')).toBe(false);       // badges only after finishing
  });

  it('reads badges only after the learner finishes, and shows the server\'s sentence', async () => {
    serve({ [`GET /api/v1/qep/player/${LID}`]: { status: 200, body: { lesson: LESSON, basis: 'b' } },
      [`POST /api/v1/qep/player/${LID}/completion`]: { status: 200, body: { said: 'made-up: finished' } },
      'GET /api/v1/qep/badges': { status: 200, body: { badges: [{ badge: 'Finished a lesson\'s activity', of: LID, on: '2026-12-19' }],
        said: 'made-up: none is for your recitation' } } });
    render(<LessonPlayer lessonId={LID} />);
    await waitFor(() => expect(screen.getByTestId('lesson-player-finish')).toBeTruthy());
    expect(screen.queryByTestId('lesson-badges')).toBeNull();
    fireEvent.click(screen.getByTestId('lesson-player-finish'));
    await waitFor(() => expect(screen.getByTestId('lesson-badges').textContent).toContain('none is for your recitation'));
  });

  it('plays one part at a time when the person chose an unhurried pacing, every part otherwise', async () => {
    serve({ [`GET /api/v1/qep/player/${LID}`]: { status: 200, body: { lesson: LESSON, basis: 'b' } } });
    localStorage.setItem('ws_user_prefs_v1', JSON.stringify({ pacing: 'unhurried' }));
    const { unmount } = render(<LessonPlayer lessonId={LID} />);
    await waitFor(() => expect(screen.getAllByTestId('player-part')).toHaveLength(1));
    fireEvent.click(screen.getByTestId('player-next-part'));
    expect(screen.getAllByTestId('player-part')).toHaveLength(2);
    fireEvent.click(screen.getByTestId('player-next-part'));
    expect(screen.getAllByTestId('player-part')).toHaveLength(3);
    expect(screen.queryByTestId('player-next-part')).toBeNull();
    unmount();
    localStorage.setItem('ws_user_prefs_v1', JSON.stringify({ pacing: 'standard' }));
    render(<LessonPlayer lessonId={LID} />);
    await waitFor(() => expect(screen.getAllByTestId('player-part')).toHaveLength(3));
    expect(screen.queryByTestId('player-next-part')).toBeNull();
  });
});
