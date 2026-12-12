// W2208 (merged round G17; P9.7 clauses 7 and 8) - the assignments panel, rendered against answers shaped as
// agentic_core/org/assignments.py shows them: the state is open, delivered, accepted or failed (never "done"); an AI
// seat's output is labelled a draft until the named person checks it; only the named reviewer is offered the check.
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { Assignments } from './Assignments';

const DRAFT = 'AI draft: not accepted until the named person checks it against the criterion';
const A = {
  assignment_id: 'as-aaaaaaaaaaaa', commission_id: 'cm-aaaaaaaaaaaa', kind: 'organisation', objective: 'Count the stock',
  state: 'delivered', responsible: { seat: 'chief', holder: 'ai', label: 'AI seat chief' },
  authority: { kind: 'owner_word', said: 'this week' }, expected_output: 'a list', acceptance_criterion: 'every shelf counted',
  human_review: { seat: 'cascade_cto', label: 'Q (CTO)' }, dependencies: [{ assignment_id: null, state: null, title: 'a dependency you cannot open' }],
  uncertainty: 'not stated', due: null, output: { text: 'A list of shelves.', draft: true, label: DRAFT, by_label: "the organisation's AI" },
  checks: [], failure: null, you_review: true, you_are_responsible: false,
};

describe('the assignments panel (W2208)', () => {
  afterEach(() => { vi.unstubAllGlobals(); });

  it('W2208 labels an AI seat\'s output a draft, offers the check to the named reviewer, and never says done', async () => {
    const calls: { url: string; body: unknown }[] = [];
    vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
      calls.push({ url, body: init?.body ? JSON.parse(String(init.body)) : undefined });
      const json = init?.method === 'POST' ? { ...A, state: 'open', checks: [{ met: false, note: 'two shelves missing', by_label: 'Q (CTO)', at: 'x' }] } : { assignments: [A] };
      return { ok: true, status: 200, statusText: '', json: async () => json } as unknown as Response;
    }));
    render(<Assignments vsbId="vsb-a" />);
    expect(await screen.findByText(DRAFT)).toBeTruthy();
    expect(screen.getByText(/a dependency you cannot open/)).toBeTruthy();
    fireEvent.change(screen.getByLabelText(/Your check against the criterion/), { target: { value: 'two shelves missing' } });
    fireEvent.click(screen.getByRole('button', { name: /Not met: keep open/ }));
    await waitFor(() => expect(screen.getByText(/Check by Q \(CTO\): not met: two shelves missing/)).toBeTruthy());
    expect(calls.at(-1)).toEqual({ url: '/api/v1/org/vsb-a/assignments/as-aaaaaaaaaaaa/check', body: { met: false, note: 'two shelves missing' } });
    expect(document.body.textContent).not.toMatch(/\bdone\b/i);
  });

  it('W2208 offers no check to a reader who is not the reviewer', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => ({ ok: true, status: 200, statusText: '', json: async () => ({ assignments: [{ ...A, you_review: false }] }) }) as unknown as Response));
    render(<Assignments vsbId="vsb-a" />);
    await screen.findByText(DRAFT);
    expect(screen.queryByRole('button', { name: /Met: accept/ })).toBeNull();
  });
});
