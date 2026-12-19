// G48 (W1902 + X11, W1910) - the moderation queue and the platform's counts in the admin console, rendered against
// their routes' answers in their shape (written here, not captured: the queue needs sign-in on and a rostered
// moderator). A flagged case says the assist only flagged it; a decision is sent with the moderator's reasons and
// never without them; a count below the minimum group size says "too few to show".
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { IdentityRecords } from './IdentityRecords';
import { ModerationQueue, PlatformCounts } from './ModerationQueue';

type Reply = { status: number; body?: unknown };
const ok = (body: unknown): Reply => ({ status: 200, body });

const CASE = { id: 'mc-0000000000000001', kind: 'account', ref: 'g48-made-up', reason: 'spam', opened_by: 'assist',
  opened_on: '2026-12-15', words: null, reporter: 'the flag-only assist', child: false,
  flag: { by: 'the flag-only assist', call: 'MA-1', said: 'flagged for a person\'s decision' } };

function serve(over: Record<string, Reply> = {}) {
  const calls: { method: string; url: string; body?: unknown }[] = [];
  const base: Record<string, Reply> = {
    'GET /api/v1/qep/admin/moderation': ok({ moderation: { moderators: [{ account: 'admin', named_on: '2026-12-15', ended_on: null }],
      open_cases: 1, open_appeals: 0, waiting_unassigned: 0, takedowns_standing: 0, command: 'x' }, you_moderate: true }),
    'GET /api/v1/qep/moderation/queue': ok({ moderator: 'admin', cases: [CASE], appeals: [], waiting_unassigned: 0,
      outcomes: ['no_action', 'takedown'], appeal_outcomes: ['upheld', 'overturned'] }),
    [`POST /api/v1/qep/moderation/cases/${CASE.id}/decision`]: ok({ decision: { id: 'md-1' } }),
    'GET /api/v1/qep/admin/counts': ok({ counts: { min_group: 5, basis: 'counts of people who gave permission',
      people_counted: { shown: false, count: null, said: 'too few to show' },
      people_in_a_circle: { shown: true, count: 5, said: 'at least 5' } } }),
    'GET /api/v1/qep/admin/identity': ok({ teachers: [{ account: 'g48-made-up-teacher', named_by: 'the Owner',
      basis: 'a made-up basis', recorded_on: '2026-12-15' }], institutions: [{ institution_id: 'in-1', name: 'A made-up institution',
      administrator: 'g48-made-up-admin', members: 2, circles: 1, made_up: true, made_on: '2026-12-15' }], basis: 'Reads only.' }),
  };
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
    const method = (init?.method ?? 'GET').toUpperCase();
    const key = `${method} ${url}`;
    calls.push({ method, url, body: init?.body ? JSON.parse(String(init.body)) : undefined });
    const r = (key in over ? over[key] : base[key]) ?? { status: 404, body: { detail: `not served in this test: ${key}` } };
    return { ok: r.status < 400, status: r.status, statusText: '', json: async () => r.body };
  }));
  return calls;
}

describe('the moderation queue', () => {
  afterEach(() => { vi.unstubAllGlobals(); });

  it('shows a flagged case as the assist\'s flag and sends a decision only with the moderator\'s reasons', async () => {
    const calls = serve();
    render(<ModerationQueue />);
    await waitFor(() => expect(screen.getByTestId(`case-${CASE.id}`).textContent).toContain('Flagged by the flag-only assist'));
    const decide = screen.getAllByRole('button').find(b => (b.textContent || '').includes('no action'))!;
    expect((decide as HTMLButtonElement).disabled).toBe(true);
    fireEvent.change(screen.getByLabelText(`Reasons for ${CASE.id}`), { target: { value: 'made-up reasons' } });
    fireEvent.click(decide);
    await waitFor(() => expect(screen.getByTestId('moderation-result').textContent).toContain('under your name'));
    const sent = calls.find(c => c.method === 'POST');
    expect(sent?.body).toEqual({ outcome: 'no_action', words: 'made-up reasons' });
  });

  it('says too few to show below the minimum group size', async () => {
    serve();
    render(<PlatformCounts />);
    await waitFor(() => expect(screen.getByTestId('count-people_counted').textContent).toBe('too few to show'));
    expect(screen.getByTestId('count-people_in_a_circle').textContent).toBe('at least 5');
  });
});

describe('the identity records', () => {
  afterEach(() => { vi.unstubAllGlobals(); });

  it('draws the onboarding records and the institutions in the server\'s words, with no member named', async () => {
    serve();
    render(<IdentityRecords />);
    await waitFor(() => expect(screen.getByTestId('identity-records').textContent).toContain('named by the Owner'));
    expect(screen.getByTestId('identity-records').textContent).toContain('A made-up institution (made up, for review): administrator g48-made-up-admin, 2 member(s)');
  });
});
