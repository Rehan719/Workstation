// G51 (FU-2907; the Owner's ruling of 20 Dec) - an educator who leads more than one circle (hold H11, shown for review)
// picks the circle the page shows. Rendered against stand-in answers in the server's shape (made-up accounts): the
// picker is drawn only where the answer lists more than one of the educator's own circles; a pick names that circle
// (circle_id) on the next read and is held for the session; a held choice the answer does not list as the educator's
// own (another educator's id) is dropped and the page reads as before; a learner never sees a picker.
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { CirclePanel } from './CirclePanel';
import { setViewedCircle, viewedCircle } from './circleFound';

type Answer = { status: number; body: unknown };

function standIn(answer: (url: string) => Answer) {
  const calls: string[] = [];
  vi.stubGlobal('fetch', vi.fn(async (url: string, init: RequestInit = {}) => {
    const method = (init.method ?? 'GET').toUpperCase();
    calls.push(`${method} ${url}`);
    const a = url.startsWith('/api/v1/qep/notes') ? { status: 200, body: { notes: [] } } : answer(url);
    return new Response(JSON.stringify(a.body), { status: a.status, headers: { 'Content-Type': 'application/json' } });
  }));
  return calls;
}

const CIRCLES = [{ id: 'c-1', made_on: '2026-12-01', learners: 1 }, { id: 'c-2', made_on: '2026-12-03', learners: 1 }];
const educator = (id: string, circles = CIRCLES): Answer => ({ status: 200, body: {
  as: 'educator', basis: 'your own circle only', circles, may_make_circle: false,
  circle: { id, made_on: '2026-12-01', learners: [{ account: `made-up-learner-of-${id}`, added_on: '2026-12-01' }] },
  facts: [], shared_with_you: [] } });
const byUrl = (url: string): Answer => (url === '/api/v1/qep/circle?circle_id=c-2' ? educator('c-2')
  : url === '/api/v1/qep/circle' ? educator('c-1')
    : { status: 404, body: { detail: 'There is no such circle here.' } });

beforeEach(() => { setViewedCircle(null); });
afterEach(() => { vi.unstubAllGlobals(); setViewedCircle(null); });

describe('G51 (FU-2907) - the circle picker', () => {
  it('draws the picker for more than one circle; a pick reads that circle and is held for the session', async () => {
    const calls = standIn(byUrl);
    render(<CirclePanel signedIn onPractise={() => undefined} />);
    const pick = await screen.findByTestId('qep-circle-pick');
    expect(await screen.findByText(/made-up-learner-of-c-1 · added/)).toBeTruthy();
    expect((pick as HTMLSelectElement).options.length).toBe(2);
    fireEvent.change(pick, { target: { value: 'c-2' } });
    expect(await screen.findByText(/made-up-learner-of-c-2 · added/)).toBeTruthy();
    expect(calls).toContain('GET /api/v1/qep/circle?circle_id=c-2');
    expect(window.sessionStorage.getItem('qep.circle.viewed')).toBe('c-2');
    expect(screen.queryByText(/made-up-learner-of-c-1 · added/)).toBeNull();
  });

  it('drops a held choice that is not one of the educator\'s own circles and reads as before', async () => {
    setViewedCircle('c-9');           // another educator's id, held from before
    const calls = standIn(byUrl);
    render(<CirclePanel signedIn onPractise={() => undefined} />);
    expect(await screen.findByText(/made-up-learner-of-c-1 · added/)).toBeTruthy();
    await waitFor(() => expect(viewedCircle()).toBeNull());
    expect(calls).toContain('GET /api/v1/qep/circle?circle_id=c-9');
    expect(calls).toContain('GET /api/v1/qep/circle');
  });

  it('draws no picker for one circle, nor for a learner', async () => {
    standIn(url => (url === '/api/v1/qep/circle' ? educator('c-1', [CIRCLES[0]]) : { status: 404, body: { detail: 'no' } }));
    const one = render(<CirclePanel signedIn onPractise={() => undefined} />);
    expect(await screen.findByText(/made-up-learner-of-c-1 · added/)).toBeTruthy();
    expect(screen.queryByTestId('qep-circle-pick')).toBeNull();
    one.unmount();
    vi.unstubAllGlobals();
    standIn(url => (url === '/api/v1/qep/circle' ? { status: 200, body: { as: 'learner', basis: 'your own assignments',
      circle: { id: 'c-1' }, circles: CIRCLES, assignments: [], shares: [], recording_said: 'recordings are held' } }
      : { status: 404, body: { detail: 'no' } }));
    render(<CirclePanel signedIn onPractise={() => undefined} />);
    expect(await screen.findByText('recordings are held')).toBeTruthy();
    expect(screen.queryByTestId('qep-circle-pick')).toBeNull();
  });
});
