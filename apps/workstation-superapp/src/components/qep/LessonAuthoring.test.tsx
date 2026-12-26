// W1905 (P6.3 clauses 1 and 6) - a named author's lessons, rendered against made-up answers in the routes' shapes: a
// held answer draws only its sentence; a learner reads the approved version with its approval line and "a newer
// version is in review"; a review account's drafts are drawn banded; an author puts only a draft to the scholars, and a
// new lesson is sent with its passages as a list. No Arabic is typed: passages are numbers.
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { LessonAuthoring } from './LessonAuthoring';

const HELD = 'Held: made-up held sentence for this test.';
const V = { version: 1, track: 'w1905-made-up-track', objective: 'made-up objective', passages: ['2:255'],
  tradition: 'a made-up tradition', body: 'made-up body in English' };
const SHOWN = { ...V, id: 'L-0123456789ab', author: 'an author the Owner named',
  approved: 'Reviewed and approved by Made-up Scholar on 2026-12-04.', newer: 'a newer version is in review', explanations: [] };
const DRAFT = { ...V, version: 2, id: 'L-0123456789ab', author: 'an author the Owner named', state: 'in_review',
  marked: 'draft, not approved by a scholar', band: 'Review access: not released to the public' };

type A = { status: number; body: object };
function serve(answers: Record<string, A>) {
  const sent: { url: string; method: string; body: string | undefined }[] = [];
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
    sent.push({ url, method: String(init?.method ?? 'GET'), body: init?.body as string | undefined });
    //  CHANGED ON PURPOSE (2026-12-05, W2407 first-impression): the author's page is asked only of a plain signed-in
    //  account that is not a review account (the session's answer), so the session answers one, made up
    const a = answers[`${String(init?.method ?? 'GET')} ${url}`] ?? (url === '/api/v1/auth/me'
      ? { status: 200, body: { username: 'w1905-made-up-author', role: 'user' } } : { status: 404, body: { detail: 'not served' } });
    return { ok: a.status < 400, status: a.status, statusText: '', json: async () => a.body } as unknown as Response;
  }));
  return sent;
}
const NOT_AUTHOR = { status: 403, body: { detail: 'made-up: not an author' } };

describe('LessonAuthoring: only what a scholar approved, drafts banded, an author puts drafts (W1905)', () => {
  afterEach(() => { vi.unstubAllGlobals(); });

  //  after W2702 - a delivered feature's answer carries its one plain line, and the page draws it above the lessons
  it('draws the delivered line the server sends', async () => {
    serve({ 'GET /api/v1/qep/authored-lessons': { status: 200, body: { lessons: [SHOWN], said: '1 lesson(s) a scholar approved',
      delivered: 'Delivered for review: a scholar reviews this before it is released to the public.' } }, 'GET /api/v1/qep/authoring': NOT_AUTHOR });
    render(<LessonAuthoring signedIn />);
    await waitFor(() => expect(screen.getByTestId('authored-lessons-delivered').textContent).toBe('Delivered for review: a scholar reviews this before it is released to the public.'));
    expect(screen.getByTestId('authored-lessons-said').textContent).toBe('1 lesson(s) a scholar approved');
  });

  it('draws only the held sentence when the server holds the lessons', async () => {
    serve({ 'GET /api/v1/qep/authored-lessons': { status: 403, body: { detail: HELD } }, 'GET /api/v1/qep/authoring': NOT_AUTHOR });
    render(<LessonAuthoring signedIn />);
    await waitFor(() => expect(screen.getByTestId('authored-lessons-held').textContent).toBe(HELD));
    expect(screen.queryByTestId('authored-lesson')).toBeNull();
    expect(screen.queryByTestId('lesson-authoring')).toBeNull();
  });

  it('shows the approved version with its approval line and the newer version note, and no draft', async () => {
    serve({ 'GET /api/v1/qep/authored-lessons': { status: 200, body: { lessons: [SHOWN], said: '1 lesson(s) a scholar approved' } },
      'GET /api/v1/qep/authoring': NOT_AUTHOR });
    render(<LessonAuthoring signedIn />);
    await waitFor(() => expect(screen.getByTestId('authored-lesson-approved').textContent).toBe(SHOWN.approved));
    expect(screen.getByTestId('authored-lesson-newer').textContent).toBe('a newer version is in review');
    expect(screen.queryByTestId('authored-lesson-draft')).toBeNull();
    expect(screen.getByTestId('explain-request-ask').textContent).toContain('2:255');
  });

  it('draws a review account its drafts, each banded as a draft not approved by a scholar', async () => {
    serve({ 'GET /api/v1/qep/authored-lessons': { status: 200, body: { lessons: [], said: 'none approved', drafts: [DRAFT],
      band: DRAFT.band, drafts_basis: 'made-up reviewer view' } }, 'GET /api/v1/qep/authoring': NOT_AUTHOR });
    render(<LessonAuthoring signedIn />);
    await waitFor(() => expect(screen.getByTestId('authored-lesson-draft-band').textContent).toBe(
      'Review access: not released to the public · draft, not approved by a scholar'));
    expect(screen.queryByTestId('authored-lesson')).toBeNull();
  });

  it('offers an author to put a draft to the scholars, never a version already with them, and sends passages as a list', async () => {
    const own = (id: string, state: string) => ({ id, versions: [{ ...V, state }], decisions: [], shown_said: 'made-up', explanations: {} });
    const sent = serve({ 'GET /api/v1/qep/authored-lessons': { status: 200, body: { lessons: [], said: 'none approved' } },
      'GET /api/v1/qep/authoring': { status: 200, body: { lessons: [own('L-00000000000a', 'draft'), own('L-00000000000b', 'in_review')],
        requested: [{ passage: '2:255', learners: 2 }], tracks: 'made-up tracks', basis: 'made-up basis' } },
      'POST /api/v1/qep/authoring/lessons': { status: 200, body: { said: 'draft version 1 kept' } } });
    render(<LessonAuthoring signedIn />);
    await waitFor(() => expect(screen.getAllByTestId('lesson-own')).toHaveLength(2));
    expect(screen.getAllByTestId('lesson-own-submit')).toHaveLength(1);
    expect(screen.getAllByTestId('lesson-own-state').map(x => x.textContent)).toEqual(['draft', 'in_review']);
    expect(screen.getByTestId('lesson-requested').textContent).toContain('2:255: 2 learner(s)');
    fireEvent.change(screen.getByTestId(`lesson-form-${'track'}`), { target: { value: 'w1905-made-up-track' } });
    fireEvent.change(screen.getByTestId(`lesson-form-${'passages'}`), { target: { value: '2:255, 1:1:1-3' } });
    fireEvent.change(screen.getByTestId('lesson-form-body'), { target: { value: 'made-up body' } });
    fireEvent.click(screen.getByTestId('lesson-form-keep'));
    await waitFor(() => expect(sent.some(s => s.method === 'POST' && s.url === '/api/v1/qep/authoring/lessons')).toBe(true));
    const post = sent.find(s => s.method === 'POST' && s.url === '/api/v1/qep/authoring/lessons');
    expect(JSON.parse(String(post?.body)).passages).toEqual(['2:255', '1:1:1-3']);
    //  G168 (FU-3445)
    await waitFor(() => expect(screen.getByTestId('lesson-authoring-msg').textContent).toBe('draft version 1 kept'));
  });
});
