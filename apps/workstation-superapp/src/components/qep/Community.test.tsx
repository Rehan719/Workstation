// G51 (W1914, W1915; P6.7) - boards, events and Ask a Scholar by people, rendered against their routes' answers in
// their shape (written here, not captured: the routes need sign-in on and the holds open). Every posting surface links
// the terms of use and the privacy notice and says they are not yet published; every post carries a report control
// that reports to G48's moderators; an address is drawn only when the server's answer carries it; an answer awaiting
// its scholar's release shows no text, and a released one says no scholar is verified.
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { AskAScholar } from './AskAScholar';
import { Boards } from './Boards';
import { Events } from './Events';

type Reply = { status: number; body?: unknown };
const ok = (body: unknown): Reply => ({ status: 200, body });
const UNSIGNED = 'not yet published: the Owner signs the platform\'s Terms of Use and Privacy Notice off as the publisher before public release; nothing here claims a legal duty is met';
const LEGAL = {
  terms_of_use: { title: 'Terms of use', href: '/api/v1/qep/community/legal#terms-of-use', published: false, said: UNSIGNED },
  privacy_notice: { title: 'Privacy notice', href: '/api/v1/qep/community/legal#privacy-notice', published: false, said: UNSIGNED },
  claims_no_legal_duty_met: true,
};
const POST = { id: 'bp-0000000000000001', kind: 'question', title: 'A made-up question', text: 'made-up words',
  passages: [{ passage: '2:255', shown_from: '/api/v1/qep/ayah/2/255', label: 'shown from its verified source by its passage id' }],
  author: 'g51-made-up', author_role: 'a learner', yours: true, label: 'typed by a learner; not verified: the typist\'s own words, never Qur\'an text',
  on: '2026-12-19', taken_down: false, reactions: { thanks: 1, agree: 0, helpful: 0 }, mine: [],
  report: { kind: 'board_post', ref: 'bp-0000000000000001', to: '/api/v1/qep/moderation/reports' }, helpful: null, helpful_said: null,
  replies: [] };
const EVENT = { id: 'ce-0000000000000001', board: 'topic.general', title: 'A made-up gathering', starts_at: '2026-12-28T18:00Z',
  minutes: 90, mode: 'in_person', organiser: 'g51-organiser', organiser_role: 'a member', cancelled_on: null, going: 0,
  you_going: false, place: 'shown only to the organiser and to people whose RSVP says they are going',
  report: { kind: 'community_event', ref: 'ce-0000000000000001', to: '/api/v1/qep/moderation/reports' } };

function serve(over: Record<string, Reply> = {}) {
  const calls: { method: string; url: string; body?: any }[] = [];
  const base: Record<string, Reply> = {
    'GET /api/v1/qep/community/boards': ok({ boards: [{ board: 'topic.general', scope: 'topic', name: 'General' }], reactions: ['thanks', 'agree', 'helpful'], legal: LEGAL }),
    'GET /api/v1/qep/community/boards/topic.general/posts': ok({ board: 'topic.general', posts: [POST], legal: LEGAL }),
    'GET /api/v1/qep/community/events': ok({ events: [EVENT], legal: LEGAL }),
    [`GET /api/v1/qep/community/events/${EVENT.id}`]: ok({ ...EVENT, note: null, note_label: null }),
    [`POST /api/v1/qep/community/events/${EVENT.id}/rsvp`]: ok({ ...EVENT, you_going: true, going: 1, address: '1 Made-up Street', place: 'in person, at the address shown' }),
    'POST /api/v1/qep/moderation/reports': ok({ reported: { id: 'mc-1', assigned_to: 'admin' } }),
    'GET /api/v1/qep/community/scholar/questions/mine': ok({ questions: [
      { id: 'sq-1', text: 'A made-up question', label: 'typed by you; not verified', passages: [], on: '2026-12-19',
        answer: { id: 'sa-1', version: 1, scholar_name: 'A made-up scholar', verified: false, verified_said: 'No scholar on this platform is verified yet.', state: 'awaiting', text: null, label: null, passages: [], said: 'awaiting the scholar\'s release through the gate; not shown until then' } },
      { id: 'sq-2', text: 'Another made-up question', label: 'typed by you; not verified', passages: [], on: '2026-12-19',
        answer: { id: 'sa-2', version: 1, scholar_name: 'A made-up scholar', verified: false, verified_said: 'No scholar on this platform is verified yet.', state: 'published', text: 'A made-up scholar\'s answer.', label: 'typed by the scholar; not verified', passages: [], said: 'Answered by A made-up scholar and released by them through the gate on 2026-12-19.' } }],
      verified_said: 'No scholar on this platform is verified yet.', roster_said: null, legal: LEGAL }),
    'GET /api/v1/qep/community/scholar/queue': { status: 403, body: { detail: 'Only a scholar on the roster reads the queue.' } },
  };
  const table = { ...base, ...over };
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
    const method = (init?.method ?? 'GET').toUpperCase();
    calls.push({ method, url, body: init?.body ? JSON.parse(String(init.body)) : undefined });
    const r = table[`${method} ${url}`] ?? { status: 404, body: { detail: 'none' } };
    return { ok: r.status < 400, status: r.status, statusText: '', json: async () => r.body } as unknown as Response;
  }));
  return calls;
}

describe('community (W1914, W1915)', () => {
  afterEach(() => { vi.unstubAllGlobals(); });

  it('W1914 a board shows the hold in the server\'s words', async () => {
    serve({ 'GET /api/v1/qep/community/boards': { status: 423, body: { detail: 'Held: boards are built and held from the public.' } } });
    render(<Boards signedIn />);
    await waitFor(() => expect(screen.getByRole('alert').textContent).toBe('Held: boards are built and held from the public.'));
  });

  it('W1914 a post is labelled, links the terms and privacy notice, and reports to a named moderator', async () => {
    const calls = serve();
    render(<Boards signedIn />);
    await waitFor(() => expect(screen.getByText('made-up words')).toBeTruthy());
    expect(screen.getByText(/typed by a learner; not verified/)).toBeTruthy();
    expect(screen.getByText(/2:255 \(shown from its verified source/)).toBeTruthy();
    const links = screen.getAllByTestId('posting-links');
    expect(links.length).toBeGreaterThan(0);
    expect(links[0].textContent).toContain('Terms of use');
    expect(links[0].textContent).toContain('Privacy notice');
    expect(links[0].textContent).toContain('nothing here claims a legal duty is met');
    fireEvent.click(screen.getAllByRole('button', { name: 'Report' })[0]);
    fireEvent.click(screen.getByRole('button', { name: 'Send the report' }));
    await waitFor(() => expect(calls.some(c => c.method === 'POST' && c.url === '/api/v1/qep/moderation/reports')).toBe(true));
    const sent = calls.find(c => c.url === '/api/v1/qep/moderation/reports');
    expect(sent?.body).toEqual({ kind: 'board_post', ref: POST.id, reason: 'spam', words: null });
  });

  it('W1915 an address is drawn only when the server\'s answer carries it (after an RSVP)', async () => {
    serve();
    render(<Events signedIn board="topic.general" />);
    await waitFor(() => expect(screen.getByText('A made-up gathering')).toBeTruthy());
    expect(screen.queryByTestId('event-address')).toBeNull();
    expect(screen.getByText(/organised by g51-organiser/)).toBeTruthy();
    fireEvent.click(screen.getByRole('button', { name: 'Open' }));
    await waitFor(() => expect(screen.getByLabelText('The event')).toBeTruthy());
    expect(screen.queryByTestId('event-address')).toBeNull();   // read before an RSVP: the server gave no address
    fireEvent.click(screen.getByRole('button', { name: 'RSVP: going' }));
    await waitFor(() => expect(screen.getByTestId('event-address').textContent).toBe('Address: 1 Made-up Street'));
  });

  it('W1915 an answer awaiting release shows no text; a released one is under the scholar\'s name, not verified', async () => {
    serve();
    render(<AskAScholar signedIn />);
    await waitFor(() => expect(screen.getByTestId('answer-published')).toBeTruthy());
    expect(screen.getByTestId('answer-awaiting').textContent).toContain('awaiting the scholar\'s release');
    expect(screen.getByTestId('answer-published').textContent).toContain('Answered by A made-up scholar');
    expect(screen.getByTestId('answer-published').textContent).toContain('No scholar on this platform is verified yet.');
    expect(screen.getByTestId('scholar-verified').textContent).toBe('No scholar on this platform is verified yet.');
    expect(screen.getByTestId('posting-links').textContent).toContain('Privacy notice');
    expect(screen.queryByText('Questions to answer (you never see who asked)')).toBeNull();
  });
});
