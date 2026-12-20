// W1777 and W1778 (merged round M33: W1777, W1778; P5.17 clause 4) — the teaching circle on the studio, held by hold
// H28, rendered against stand-in answers in the server's shape (made-up accounts; no fixture is read). Held, only the
// server's sentence is drawn; no circle, nothing; the educator sees their own circle's dated facts (never a score) and
// what was shared with them, and adds and assigns; a learner opens, marks done, practises again through the studio's
// door, shares a note, stops sharing, and reads the recording sentence; a private note is pinned and deleted.
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { CirclePanel } from './CirclePanel';

type Answer = { status: number; body: unknown };
const NOTES: Answer = { status: 200, body: { notes: [], basis: 'your own pinned notes' } };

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

const EDUCATOR: Answer = { status: 200, body: {
  as: 'educator', basis: 'your own circle only',
  circle: { id: 'c-1', made_on: '2026-12-01', learners: [{ account: 'made-up-learner-a', added_on: '2026-12-01' }] },
  facts: [{ id: 'a-1', learner: 'made-up-learner-a', passage: 'quran-uthmani/hafs/1:2', instruction: 'read it twice',
    assigned_on: '2026-12-01', opened_on: '2026-12-02', done_on: null }],
  facts_basis: 'three dated facts only: assigned, opened, marked done',
  shared_with_you: [{ id: 's-1', what: 'note', shared_on: '2026-12-02', until: null, until_said: 'until the learner stops sharing',
    note: 'a made-up note for the educator', from: 'made-up-learner-a' }] } };
const LEARNER: Answer = { status: 200, body: {
  as: 'learner', basis: 'your own assignments', circle: { id: 'c-1', educator: 'made-up-educator' },
  assignments: [
    { id: 'a-1', passage: 'quran-uthmani/hafs/1:2', instruction: null, assigned_on: '2026-12-01', opened_on: null, done_on: null },
    { id: 'a-2', passage: 'quran-uthmani/hafs/1:3', instruction: null, assigned_on: '2026-12-01', opened_on: '2026-12-01',
      done_on: '2026-12-02', practise_again: { ref: '1:3', door: '/api/v1/qep/hifz/practice/1/3' } }],
  facts_basis: 'three dated facts only', recording_said: 'the recording sentence of this test',
  shares: [{ id: 's-1', what: 'note', shared_on: '2026-12-02', until: null, until_said: 'until you stop sharing', note: 'n',
    with: 'made-up-educator' }] } };

describe('CirclePanel (W1777, W1778; hold H28)', () => {
  it('held: draws only the server sentence, and asks nothing with sign-in off', async () => {
    const calls = standIn({ 'GET /api/v1/qep/circle': { status: 423, body: { detail: 'held in this test (hold H28)' } } });
    const { rerender } = render(<CirclePanel signedIn={false} onPractise={() => undefined} />);
    expect(calls).toEqual([]);
    rerender(<CirclePanel signedIn onPractise={() => undefined} />);
    await waitFor(() => expect(screen.getByTestId('qep-circle-held').textContent).toBe('held in this test (hold H28)'));
    expect(screen.queryByTestId('qep-circle')).toBeNull();
  });

  it('no circle for this account: nothing of any circle is drawn', async () => {
    const calls = standIn({ 'GET /api/v1/qep/notes': NOTES });
    render(<CirclePanel signedIn onPractise={() => undefined} />);
    await waitFor(() => expect(calls.map(c => c.url)).toContain('/api/v1/qep/notes'));
    await waitFor(() => expect(screen.getByTestId('qep-notes')).toBeTruthy());
    expect(screen.queryByTestId('qep-circle-educator')).toBeNull();
    expect(screen.queryByTestId('qep-circle-learner')).toBeNull();
    expect(screen.queryByTestId('qep-circle-held')).toBeNull();
  });

  it("the educator sees their circle's dated facts and what was shared, and adds and assigns", async () => {
    const calls = standIn({ 'GET /api/v1/qep/circle': EDUCATOR, 'GET /api/v1/qep/notes': NOTES,
      'POST /api/v1/qep/circle/learners': { status: 200, body: { added: {} } },
      'POST /api/v1/qep/circle/assignments': { status: 200, body: { assignment: {} } } });
    render(<CirclePanel signedIn onPractise={() => undefined} />);
    await waitFor(() => expect(screen.getByTestId('qep-circle-fact').textContent).toContain('opened 2026-12-02'));
    const fact = screen.getByTestId('qep-circle-fact').textContent ?? '';
    expect(fact).toContain('assigned 2026-12-01');
    expect(fact).toContain('marked done not yet');
    expect(fact).toContain('your words: read it twice');
    expect(/score|grade|rank|accuracy|minute|second/i.test(fact)).toBe(false);
    expect(screen.getByTestId('qep-circle-shared').textContent).toContain('a made-up note for the educator');
    fireEvent.change(screen.getByTestId('qep-circle-add-account'), { target: { value: 'made-up-learner-b' } });
    fireEvent.click(screen.getByTestId('qep-circle-add'));
    await waitFor(() => expect(calls.find(c => c.method === 'POST' && c.url === '/api/v1/qep/circle/learners')?.body)
      .toEqual({ account: 'made-up-learner-b' }));
    fireEvent.change(screen.getByTestId('qep-circle-assign-learner'), { target: { value: 'made-up-learner-a' } });
    fireEvent.change(screen.getByTestId('qep-circle-assign-passage'), { target: { value: 'quran-uthmani/hafs/1:4' } });
    fireEvent.click(screen.getByTestId('qep-circle-assign'));
    await waitFor(() => expect(calls.find(c => c.method === 'POST' && c.url === '/api/v1/qep/circle/assignments')?.body)
      .toEqual({ learner: 'made-up-learner-a', passage: 'quran-uthmani/hafs/1:4', instruction: null }));
  });

  it('a learner opens, marks done, practises again through the studio door, shares a note and stops sharing', async () => {
    const practised: string[] = [];
    const calls = standIn({ 'GET /api/v1/qep/circle': LEARNER, 'GET /api/v1/qep/notes': NOTES,
      'POST /api/v1/qep/circle/assignments/a-1/opened': { status: 200, body: {} },
      'POST /api/v1/qep/circle/assignments/a-1/done': { status: 200, body: {} },
      'POST /api/v1/qep/circle/shares': { status: 200, body: { share: {} } },
      'DELETE /api/v1/qep/circle/shares/s-1': { status: 200, body: { stopped: 's-1' } } });
    render(<CirclePanel signedIn onPractise={ref => practised.push(ref)} />);
    await waitFor(() => expect(screen.getAllByTestId('qep-circle-assignment').length).toBe(2));
    expect(screen.getByTestId('qep-circle-recording-said').textContent).toBe('the recording sentence of this test');
    expect(screen.getAllByTestId('qep-circle-practise-again').length).toBe(1);
    fireEvent.click(screen.getByTestId('qep-circle-practise-again'));
    expect(practised).toEqual(['1:3']);
    fireEvent.click(screen.getAllByTestId('qep-circle-open')[0]);
    expect(practised).toEqual(['1:3', '1:2']);
    await waitFor(() => expect(calls.some(c => c.method === 'POST' && c.url === '/api/v1/qep/circle/assignments/a-1/opened')).toBe(true));
    fireEvent.click(screen.getAllByTestId('qep-circle-done')[0]);
    await waitFor(() => expect(calls.some(c => c.url === '/api/v1/qep/circle/assignments/a-1/done')).toBe(true));
    fireEvent.change(screen.getByTestId('qep-circle-share-note'), { target: { value: 'a made-up note' } });
    fireEvent.click(screen.getByTestId('qep-circle-share-note-send'));
    await waitFor(() => expect(calls.find(c => c.method === 'POST' && c.url === '/api/v1/qep/circle/shares')?.body)
      .toEqual({ what: 'note', note: 'a made-up note' }));
    fireEvent.click(screen.getByTestId('qep-circle-stop'));
    await waitFor(() => expect(calls.some(c => c.method === 'DELETE' && c.url === '/api/v1/qep/circle/shares/s-1')).toBe(true));
  });

  it("a private note is pinned and deleted, and a refusal is said in the server's words", async () => {
    const calls = standIn({ 'GET /api/v1/qep/notes': { status: 200, body: { notes: [
      { id: 'n-1', passage: 'quran-uthmani/hafs/1:5', note: 'a made-up private note', pinned_on: '2026-12-03' }] } },
      'POST /api/v1/qep/notes': { status: 409, body: { detail: 'Nothing was kept: the opt-in of this test' } },
      'DELETE /api/v1/qep/notes/n-1?confirm=delete%20this%20note': { status: 200, body: { deleted: 'n-1' } } });
    render(<CirclePanel signedIn onPractise={() => undefined} />);
    await waitFor(() => expect(screen.getByTestId('qep-note').textContent).toContain('a made-up private note'));
    fireEvent.change(screen.getByTestId('qep-note-passage'), { target: { value: 'quran-uthmani/hafs/1:6' } });
    fireEvent.change(screen.getByTestId('qep-note-text'), { target: { value: 'another' } });
    fireEvent.click(screen.getByTestId('qep-note-pin'));
    await waitFor(() => expect(screen.getByTestId('qep-circle-msg').textContent).toBe('Nothing was kept: the opt-in of this test'));
    fireEvent.click(screen.getByTestId('qep-note-delete'));
    //  G58 (FU-2703) - nothing is sent until the note's words are typed back, and then they are sent
    expect(calls.some(c => c.method === 'DELETE')).toBe(false);
    fireEvent.change(screen.getByTestId('ask-type-back'), { target: { value: 'delete this note' } });
    fireEvent.click(screen.getByTestId('ask-choose-delete'));
    await waitFor(() => expect(calls.some(c => c.method === 'DELETE' && c.url === '/api/v1/qep/notes/n-1?confirm=delete%20this%20note')).toBe(true));
  });
});
