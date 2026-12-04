// W1817 (P5.15 clauses 8 and 7) — the Review records page says each reviewer agent's misses beside its rates, and the
// money discipline's three rungs. A miss is recorded against an agent's review, never a person's, and never changes
// the review or the rates. Mounted against the listing the records route gave after a made-up agent's review, a made-up
// person's signed review and two misses of one checklist item were recorded (ReviewRecords.misses.fixture.json,
// captured by scripts/round_tools/captures/w1817_capture.py on a fresh store).
import { render, screen, waitFor, within } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from './ReviewRecords.misses.fixture.json';
import { ReviewRecords } from './ReviewRecords';

function serve(listing: unknown) {
  vi.stubGlobal('fetch', vi.fn(async () => ({ ok: true, status: 200, statusText: '', json: async () => listing })));
}

describe('ReviewRecords says an agent\'s misses and the money rungs (W1817)', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('the money discipline\'s rungs are said, in the server\'s words', async () => {
    const listing = captured.records;
    serve(listing);
    render(<ReviewRecords />);
    await waitFor(() => expect(screen.getByTestId('review-records-money').textContent).toBe(listing.money_readiness));
    expect(listing.money_readiness).toContain('stop at the second rung, on paper');
  });

  it('the agent\'s review says its misses beside its rates; the person\'s review says none', async () => {
    const listing = captured.records;
    serve(listing);
    render(<ReviewRecords />);
    const agent = listing.records.find((r: any) => r.tier === 'reviewed_by_workstation_agent') as any;
    const person = listing.records.find((r: any) => r.tier === 'signed_by_a_qualified_person') as any;
    expect(agent.agent_misses.count).toBe(2);
    const row = await screen.findByTestId(`review-record-${agent.record_id}`);
    expect(within(row).getByText(`Misses: ${agent.agent_misses.said}.`)).toBeTruthy();
    const other = screen.getByTestId(`review-record-${person.record_id}`);
    expect(within(other).queryByText(/^Misses:/)).toBeNull();
    expect(person.agent_misses).toBeUndefined();
  });
});
