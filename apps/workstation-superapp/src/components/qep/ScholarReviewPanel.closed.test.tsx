// G184 (W3543) - an item that nobody can approve (a model's commentary on a verse, closed by the Owner's ruling of 27 December
// 2026) stays in the scholars' queue with why, and has no button to decide it; the item beside it has both.
import { render, screen, waitFor, within } from '@testing-library/react';
import React from 'react';
import { afterEach, expect, it, vi } from 'vitest';

import ScholarReviewPanel from './ScholarReviewPanel';

const CLOSED = 'Made up: closed, kept as a record, and it cannot be approved.';
const item = (key: string, closed?: string) => ({ content_key: key, surface: 'religion-research', reference: '', body: `made-up text of ${key}`, state: 'in_review', body_hash: 'x', closed });
const ANSWERS: Record<string, unknown> = {
  '/api/v1/scholar-review/status': { scholars_on_roster: 1, roster_is_empty: false, items: 2, basis: 'made up',
    roster: { s: { name: 'Made-up scholar', credential: 'made up', added_by: 'x', added_at: '2026-12-27' } },
    footing: { authentication: 'off', who_adds_a_scholar: 'x', who_decides: 'x' } },
  '/api/v1/scholar-review/queue': { items: [item('shut', CLOSED), item('open')], total: 2, items_basis: 'made up' },
};

afterEach(() => vi.unstubAllGlobals());

it('a closed item says why and offers no decision, and the item beside it can be decided', async () => {
  vi.stubGlobal('fetch', vi.fn(async (url: string) => ({
    ok: url in ANSWERS, status: url in ANSWERS ? 200 : 404, statusText: '', json: async () => ANSWERS[url] ?? { detail: 'not served here' } })));
  render(<ScholarReviewPanel />);
  await waitFor(() => expect(screen.getAllByTestId('scholar-item')).toHaveLength(2));
  const [shut, open] = screen.getAllByTestId('scholar-item');
  expect(within(shut).getByTestId('scholar-item-closed').textContent).toBe(CLOSED);
  expect(shut.textContent).toContain('made-up text of shut');
  expect(within(shut).queryByRole('button', { name: 'Approve' })).toBeNull();
  expect(within(open).queryByTestId('scholar-item-closed')).toBeNull();
  expect(within(open).getByRole('button', { name: 'Approve' })).toBeTruthy();
});
