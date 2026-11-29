// M17 (W1751; FU-2040) — the venture candidates with sign-in on, rendered against the venture routes' own answers to
// an entity's owner none of whose readable records is a candidate.
//
// With sign-in on the harvest is read as the entity's owner may read it (W442, W1695, W1704), so the curated demo set
// stands in whenever none of the owner's own projects and entities is a candidate, while other people's records stand
// on the platform; the panel said "DEMO SET (platform has no real candidates yet)". This mounts the real panel against
// what the portfolio and candidates routes answered the second of two made-up people for their own entity
// (EconomyOperations.demo.fixture.json, captured by w1751_capture.py; no token kept): the demo set is said with the
// route's own reason (demo_set_basis).
import { render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from './EconomyOperations.demo.fixture.json';
import { VenturePortfolioPanel } from './EconomyOperations';

const V = captured.vsb_id;
const SERVED: Record<string, { status: number; body: unknown }> = {
  [`/api/v1/economy/ventures/portfolio?vsb_id=${V}`]: captured.portfolio,
  [`/api/v1/economy/ventures/candidates?vsb_id=${V}&top=5`]: captured.candidates,
};

describe('VenturePortfolioPanel\'s demo set with sign-in on', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('says why the demo set stands in, in the route\'s words, never that the platform has no candidates', async () => {
    vi.stubGlobal('fetch', vi.fn(async (url: string) => {
      const r = SERVED[url] ?? { status: 404, body: { detail: `not served in this test: ${url}` } };
      return { ok: r.status < 400, status: r.status, statusText: '', headers: { get: () => null }, json: async () => r.body };
    }));
    render(<VenturePortfolioPanel vsbId={V} />);
    const body = captured.candidates.body as { using_demo_candidates: boolean; demo_set_basis: string };
    expect(body.using_demo_candidates).toBe(true);
    await waitFor(() => expect(screen.getByTestId('economy-demo-set').textContent).toBe(` · DEMO SET (${body.demo_set_basis})`));
    expect(screen.queryByText(/platform has no real candidates yet/)).toBeNull();
  });
});
