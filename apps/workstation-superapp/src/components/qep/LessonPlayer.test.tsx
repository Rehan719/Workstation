// W1906 (P6.3 clause 3) - the lesson player, rendered against made-up answers in the route's shapes: every part the
// server sends is drawn in its order with its text equivalent; the passage's Arabic is the verified source's answer,
// aria-hidden with its label before it, and the named rendering beside it; audio a row does not permit is refused and no
// player is drawn for it, while permitted audio draws the one reference player under its passage only; "no licensed
// video"; the controls are buttons in reading order with no tab index of their own; a review account's draft is banded.
// No Arabic is typed: the stand-in verse is built from code points.
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { LessonPlayer } from './LessonPlayer';

const AR = [0x628, 0x633, 0x645].map(c => String.fromCharCode(c)).join('') + ' ' + String.fromCharCode(0x627, 0x644);
const TE = (s: string) => `made-up text equivalent: ${s}`;
const PARTS = [
  { part: 'objective', text: 'made-up objective', text_equivalent: TE('objective') },
  { part: 'passage', ref: '2:255', verse: '2:255', words: null, source: '/api/v1/qep/ayah/2/255',
    rendering: '/api/v1/qep/translation/2/255', text_equivalent: TE('passage 2:255') },
  { part: 'passage', ref: '1:1:1-3', verse: '1:1', words: '1-3', source: '/api/v1/qep/ayah/1/1',
    rendering: '/api/v1/qep/translation/1/1', text_equivalent: TE('passage 1:1') },
  { part: 'tradition', text: 'a made-up tradition', text_equivalent: TE('tradition') },
  { part: 'lesson', text: 'made-up lesson body', text_equivalent: TE('lesson') },
  { part: 'audio', permitted: false, refused: 'made-up: the row does not permit audio', text_equivalent: TE('audio') },
  { part: 'activity', text: 'made-up: recall the verse', text_equivalent: TE('activity') },
  { part: 'video', licensed: false, said: 'no licensed video', text_equivalent: 'no licensed video' },
];
const LESSON = { id: 'L-0123456789ab', version: 1, track: 'tajwid', track_name: 'Tajwid', parts: PARTS,
  approved: 'Reviewed and approved by Made-up Scholar on 2026-12-04.', author: 'an author the Owner named' };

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
const VERSES = {
  'GET /api/v1/qep/ayah/2/255': { status: 200, body: { text_arabic: AR, credit: 'made-up credit' } },
  'GET /api/v1/qep/ayah/1/1': { status: 200, body: { text_arabic: AR, credit: 'made-up credit' } },
  'GET /api/v1/qep/translation/2/255': { status: 200, body: { translation_text: 'made-up rendering', label: 'made-up label' } },
  'GET /api/v1/qep/translation/1/1': { status: 200, body: { translation_text: 'made-up rendering', label: 'made-up label' } },
};

describe('LessonPlayer: the approved version part by part, each with its text equivalent (W1906)', () => {
  afterEach(() => { vi.unstubAllGlobals(); });

  it('draws every part in order with its text equivalent, the verse from the source and no audio a row refuses', async () => {
    const sent = serve({ 'GET /api/v1/qep/player/L-0123456789ab': { status: 200, body: { lesson: LESSON, basis: 'made-up' } },
      ...VERSES });
    render(<LessonPlayer lessonId="L-0123456789ab" />);
    await waitFor(() => expect(screen.getAllByTestId('player-part').map(x => x.getAttribute('data-part'))).toEqual(
      PARTS.map(p => p.part)));
    expect(screen.getAllByTestId('player-text-equivalent').map(x => x.textContent)).toEqual(
      PARTS.map(p => `Text equivalent: ${p.text_equivalent}`));
    await waitFor(() => expect(screen.getAllByTestId('player-rendering')).toHaveLength(2));
    const arabic = Array.from(document.querySelectorAll('[lang="ar"]'));
    expect(arabic).toHaveLength(2);
    for (const n of arabic) { expect(n.getAttribute('aria-hidden')).toBe('true'); expect(n.textContent).toBe(AR); }
    expect(screen.getAllByTestId('arabic-label')).toHaveLength(2);
    expect(screen.getByTestId('player-audio-refused').textContent).toBe('made-up: the row does not permit audio');
    expect(screen.queryByText('Listen to a reference recitation')).toBeNull();
    expect(sent.some(s => s.url.includes('/recitation/'))).toBe(false);
    expect(screen.getAllByTestId('player-part')[7].textContent).toContain('no licensed video');
    expect(screen.getByTestId('player-approved').textContent).toBe(LESSON.approved);
  });

  it('draws the one reference player under the passage whose audio its row permits, and under no other', async () => {
    const parts = PARTS.map(p => (p.part === 'audio' ? { part: 'audio', permitted: true, verse: '1:1', row: 'made-up-row',
      said: 'made-up: fetched per request, never kept', text_equivalent: TE('audio') } : p));
    serve({ 'GET /api/v1/qep/player/L-0123456789ab': { status: 200, body: { lesson: { ...LESSON, parts }, basis: 'made-up' } },
      ...VERSES });
    render(<LessonPlayer lessonId="L-0123456789ab" />);
    await waitFor(() => expect(screen.getAllByText('Listen to a reference recitation')).toHaveLength(1));
    await waitFor(() => expect(screen.getAllByTestId('arabic-label')).toHaveLength(2));   // both verses read, as in CI
    const passages = screen.getAllByTestId('player-passage');
    //  the control, not its name: the Arabic label's pointer (W1826) quotes the control's name in every passage
    const listen = (n: HTMLElement) => within(n).queryAllByRole('button', { name: 'Listen to a reference recitation' });
    expect(listen(passages[0])).toHaveLength(0);
    expect(listen(passages[1])).toHaveLength(1);
  });

  it('keeps the keyboard order: buttons only, in reading order, none with a tab index of its own', async () => {
    serve({ 'GET /api/v1/qep/player/L-0123456789ab': { status: 200, body: { lesson: LESSON, basis: 'made-up' } },
      'POST /api/v1/qep/player/L-0123456789ab/completion': { status: 200, body: { said: 'made-up: finished, a fact' } },
      ...VERSES });
    render(<LessonPlayer lessonId="L-0123456789ab" onClose={() => undefined} />);
    await waitFor(() => expect(screen.getByTestId('lesson-player-finish').textContent).toBe("I finished this lesson's activity"));
    const controls = Array.from(document.querySelectorAll('button, a[href], input, select, textarea, [tabindex]'));
    //  moved on purpose 2026-12-05: W1918 (P6.9) - the articulation view is offered beside a lesson, one button in reading order
    expect(controls.map(c => c.getAttribute('data-testid'))).toEqual(['lesson-player-finish', 'articulation-open', 'lesson-player-close']);
    expect(controls.every(c => !c.hasAttribute('tabindex') || Number(c.getAttribute('tabindex')) <= 0)).toBe(true);
    fireEvent.click(screen.getByTestId('lesson-player-finish'));
    await waitFor(() => expect(screen.getByTestId('lesson-player-msg').textContent).toBe('made-up: finished, a fact'));
  });

  it('draws a review account the draft banded, with no completion offered on it', async () => {
    const draft = { ...LESSON, version: 2, approved: undefined, marked: 'draft, not approved by a scholar',
      band: 'Review access: not released to the public' };
    serve({ 'GET /api/v1/qep/player/L-0123456789ab': { status: 200, body: { lesson: null, draft, drafts_basis: 'made-up view',
      basis: 'made-up' } }, ...VERSES });
    render(<LessonPlayer lessonId="L-0123456789ab" />);
    await waitFor(() => expect(screen.getByTestId('player-draft-band').textContent).toBe(
      'Review access: not released to the public · draft, not approved by a scholar'));
    expect(screen.queryByTestId('player-lesson')).toBeNull();
    expect(screen.queryByTestId('lesson-player-finish')).toBeNull();
  });

  it('draws only the server\'s sentence when the lesson is held or not played', async () => {
    serve({ 'GET /api/v1/qep/player/L-0123456789ab': { status: 403, body: { detail: 'Held: made-up held sentence.' } } });
    render(<LessonPlayer lessonId="L-0123456789ab" />);
    await waitFor(() => expect(screen.getByTestId('lesson-player-err').textContent).toBe('Held: made-up held sentence.'));
    expect(screen.queryByTestId('player-part')).toBeNull();
  });

  it('G168 says a verse the source did not give, a quiz not approved yet, and a refused check of the answers', async () => {
    const Q = '/api/v1/qep/lesson-quizzes/L-0123456789ab';
    const player = { 'GET /api/v1/qep/player/L-0123456789ab': { status: 200, body: { lesson: LESSON, basis: 'made-up' } } };
    serve({ ...player, [`GET ${Q}`]: { status: 200, body: { quiz: null, said: 'made-up quiz', withheld: 'made-up: no scholar has approved it' } } });
    const first = render(<LessonPlayer lessonId="L-0123456789ab" />);
    expect((await screen.findAllByTestId('player-passage-err'))[0].textContent).toContain('not served');
    await waitFor(() => expect(screen.getByTestId('lesson-quiz-withheld').textContent).toBe('made-up: no scholar has approved it'));
    first.unmount();
    serve({ ...player, ...VERSES, [`GET ${Q}`]: { status: 200, body: { said: 'made-up quiz', quiz: { version: 1, approved: 'made-up approved',
      said: 's', questions: [{ n: 1, prompt: 'made-up question', choices: ['a', 'b'] }] } } },
      [`POST ${Q}/answers`]: { status: 409, body: { detail: 'made-up: a newer version was approved, so nothing was checked' } } });
    render(<LessonPlayer lessonId="L-0123456789ab" />);
    fireEvent.click(await screen.findByTestId('lesson-quiz-send'));
    await waitFor(() => expect(screen.getByTestId('lesson-quiz-err').textContent).toBe('made-up: a newer version was approved, so nothing was checked'));
  });
});
