// W1829 (merged round M44; P5.17 clause 5) — competitions that rank nobody, held from the public, rendered against
// stand-in answers in the server's shape (made-up accounts; no fixture is read). Held, only the server's sentence is
// drawn; the personal challenge shows the learner's own counts against their own past; the circle's total is the
// circle's sum or the server's "not shown"; a judged event says it is held until a real marking scheme is read, and
// once open its entrants are drawn in the order the server gave, never re-ordered by their sums.
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { Competitions } from './Competitions';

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

const FACTS = { verse_opened: 'the verses you opened to practise hidden', returned_to: 'the verses you returned to on a later day' };
const CHALLENGE: Answer = { status: 200, body: {
  challenge: { fact: 'verse_opened', fact_said: 'the verses you opened to practise hidden', against: 'last_week',
    against_said: 'your own last week', set_on: '2026-12-01' },
  this_week: { week_of: '2026-11-30', count: 5 }, earlier_weeks: [{ week_of: '2026-11-23', count: 3 }],
  against_count: 3, beaten: true, facts: FACTS, basis: 'a count of what you did, never how well' } };
const HELD_SCHEME = 'Held: this event cannot be opened to learners until a real marking scheme is read (this test).';
const EVENTS_HELD: Answer = { status: 200, body: { scheme_read: false, scheme_said: HELD_SCHEME, basis: 'b',
  events: [{ id: 'e-1', title: 'a made-up event', criteria: [{ name: 'a made-up criterion', most: 10 }], organiser: 'made-up-educator',
    judges: ['made-up-judge'], open: false, said: HELD_SCHEME, as: 'organiser', entrants: [] }] } };
const EVENTS_OPEN: Answer = { status: 200, body: { scheme_read: true, scheme_said: 'nobody is ranked (this test)', basis: 'b',
  events: [{ id: 'e-1', title: 'a made-up event', criteria: [{ name: 'c1', most: 10 }], organiser: 'made-up-educator',
    judges: ['made-up-judge'], open: true, said: 'listed in the order they entered (this test)', as: 'organiser',
    entrants: [
      { account: 'made-up-first', entered_on: '2026-12-01', per_criterion: [{ criterion: 'c1', judges_entered: 1, sum: 2 }], sum_of_all: 2 },
      { account: 'made-up-second', entered_on: '2026-12-02', per_criterion: [{ criterion: 'c1', judges_entered: 1, sum: 9 }], sum_of_all: 9 }] }] } };

describe('Competitions (W1829; held)', () => {
  //  after W2702 - a delivered feature's answer carries its one plain line, and the page draws it above the challenge
  it('draws the delivered line the server sends', async () => {
    standIn({ 'GET /api/v1/qep/challenge': { status: 200, body: { ...(CHALLENGE.body as object), delivered: 'Delivered for review: a scholar reviews this before it is released to the public.' } },
      'GET /api/v1/qep/circle/total': { status: 200, body: { shown: false, said: 'Not shown (this test).', basis: 'b' } } });
    render(<Competitions signedIn />);
    await waitFor(() => expect(screen.getByTestId('qep-compete-delivered').textContent).toBe('Delivered for review: a scholar reviews this before it is released to the public.'));
  });

  //  after W2702 (2026-12-06) - with sign-in off the challenge is drawn and the teaching circle's reads are never asked
  it('with sign-in off asks the challenge only, never the circle total or events', async () => {
    const calls = standIn({ 'GET /api/v1/qep/challenge': CHALLENGE });
    render(<Competitions signedIn circleReads={false} />);
    await waitFor(() => expect(screen.getByTestId('qep-challenge')).toBeTruthy());
    expect(calls.filter(c => c.url.includes('/circle/'))).toEqual([]);
  });

  it('held: draws only the server sentence, and asks nothing with sign-in off', async () => {
    const calls = standIn({ 'GET /api/v1/qep/challenge': { status: 423, body: { detail: 'held in this test' } } });
    const { rerender } = render(<Competitions signedIn={false} />);
    expect(calls).toEqual([]);
    rerender(<Competitions signedIn />);
    await waitFor(() => expect(screen.getByTestId('qep-compete-held').textContent).toBe('held in this test'));
    expect(screen.queryByTestId('qep-compete')).toBeNull();
  });

  it("the challenge is the learner's own counts against their own past, and the total is the server's sentence", async () => {
    const calls = standIn({ 'GET /api/v1/qep/challenge': CHALLENGE,
      'GET /api/v1/qep/circle/total': { status: 200, body: { shown: false, said: 'Not shown: fewer than three (this test).', basis: 'the circle sum' } },
      'POST /api/v1/qep/challenge': { status: 200, body: { challenge: {} } } });
    render(<Competitions signedIn />);
    await waitFor(() => expect(screen.getByTestId('qep-challenge-said').textContent).toContain(
      'the verses you opened to practise hidden: 5 this week, against your own last week (3)'));
    expect(screen.getByTestId('qep-circle-total-said').textContent).toBe('Not shown: fewer than three (this test).');
    fireEvent.change(screen.getByTestId('qep-challenge-fact'), { target: { value: 'returned_to' } });
    fireEvent.click(screen.getByTestId('qep-challenge-set'));
    await waitFor(() => expect(calls.find(c => c.method === 'POST')?.body).toEqual({ fact: 'returned_to', against: 'last_week' }));
    //  G168 (FU-3445)
    await waitFor(() => expect(screen.getByTestId('qep-compete-msg').textContent).toBe('Your challenge is set.'));
  });

  it("review 1 (M44): a week the server does not show is said as not shown, never drawn as a count", async () => {
    standIn({ 'GET /api/v1/qep/challenge': CHALLENGE,
      'GET /api/v1/qep/circle/total': { status: 200, body: { shown: true, basis: 'the circle sum',
        this_week: { week_of: '2026-11-30', portions_done: 4 },
        earlier_weeks: [{ week_of: '2026-11-23', portions_done: null, said: 'not shown (this test)' },
          { week_of: '2026-11-16', portions_done: 0 }] } } });
    render(<Competitions signedIn />);
    await waitFor(() => expect(screen.getByTestId('qep-circle-total-said').textContent).toBe(
      'this week, the circle marked portions done: 4; earlier weeks: not shown (this test), 0'));
  });

  it('a judged event says it is held until a real marking scheme is read', async () => {
    standIn({ 'GET /api/v1/qep/challenge': CHALLENGE, 'GET /api/v1/qep/circle/events': EVENTS_HELD });
    render(<Competitions signedIn />);
    await waitFor(() => expect(screen.getByTestId('qep-event-said').textContent).toBe(HELD_SCHEME));
    expect(screen.getByTestId('qep-events-scheme').textContent).toBe(HELD_SCHEME);
    expect(screen.queryByTestId('qep-event-enter')).toBeNull();
  });

  it("an open event's entrants are drawn in the server's order, never re-ordered by their sums", async () => {
    standIn({ 'GET /api/v1/qep/challenge': CHALLENGE, 'GET /api/v1/qep/circle/events': EVENTS_OPEN });
    render(<Competitions signedIn />);
    await waitFor(() => expect(screen.getByTestId('qep-event-entrants').children.length).toBe(2));
    const rows = Array.from(screen.getByTestId('qep-event-entrants').children).map(li => li.textContent ?? '');
    expect(rows[0]).toContain('made-up-first');
    expect(rows[1]).toContain('made-up-second');
    expect(rows.join(' ')).not.toMatch(/rank|place|1st|winner/i);
  });

  //  W1953 (P6.16 clause 6, X2; merged round G53) - an adult practice competition draws the server's practice sentence,
  //  the one AI-generated label and that prizes are judged by people; the organiser's choice and prize are sent
  it('X2: a practice competition draws its label and says prizes are judged by people (W1953)', async () => {
    const label = { label: 'made-up label: AI-generated', spot_check: 's', never: 'n',
      scope: { version: 1, assessed: ['made-up rule'], not_assessed_said: 'made-up not assessed.' },
      confidence: { said: 'made-up confidence', rules: [] }, sources: [{ id: 'verified-text', said: 'made-up source' }] };
    const ev = { ...(EVENTS_HELD.body as { events: object[] }).events[0], prize: 'a made-up book token',
      prizes_said: 'Prizes are judged by people (this test).', practice_ai: { on: true, said: 'made-up practice said', ai_label: label } };
    const calls = standIn({ 'GET /api/v1/qep/challenge': CHALLENGE,
      'GET /api/v1/qep/circle/events': { status: 200, body: { ...(EVENTS_HELD.body as object), events: [ev] } },
      'POST /api/v1/qep/circle/events': { status: 200, body: { event: ev } } });
    render(<Competitions signedIn />);
    await waitFor(() => expect(screen.getByTestId('qep-event-practice').textContent).toContain('made-up practice said'));
    expect(screen.getByTestId('qep-event-practice').querySelector('[data-testid="ai-label-text"]')?.textContent).toBe('made-up label: AI-generated');
    expect(screen.getByTestId('qep-event-prize').textContent).toBe('Prize: a made-up book token');
    expect(screen.getByTestId('qep-event-prizes-said').textContent).toBe('Prizes are judged by people (this test).');
    fireEvent.change(screen.getByTestId('qep-event-title'), { target: { value: 'made-up title' } });
    fireEvent.click(screen.getByTestId('qep-event-practice-ai'));
    fireEvent.change(screen.getByTestId('qep-event-prize-input'), { target: { value: 'a made-up prize' } });
    fireEvent.click(screen.getByTestId('qep-event-make'));
    await waitFor(() => expect(calls.some(c => c.method === 'POST' && c.url === '/api/v1/qep/circle/events')).toBe(true));
    const sent = calls.find(c => c.method === 'POST' && c.url === '/api/v1/qep/circle/events')?.body as Record<string, unknown>;
    expect(sent.practice_ai).toBe(true);
    expect(sent.prize).toBe('a made-up prize');
  });
});
