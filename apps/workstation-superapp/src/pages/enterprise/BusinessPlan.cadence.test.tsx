// W1976g (F06, part 7) - the business plan's living cadence says, in the cadence route's own words, that nothing in the
// platform observes markets or KPIs, so a signal is only one a caller supplies (W620, FU-492). Rendered against the plan
// and cadence routes' own answers on a fresh store (BusinessPlan.fixture.json, captured by w988_capture.py).
import { render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from './BusinessPlan.fixture.json';
import { BusinessPlan } from './BusinessPlan';

const ANSWERS: Record<string, unknown> = {
  '/api/v1/business-plan?scope=workstation': captured.plan_empty,
  '/api/v1/organism/cadence?scope=workstation': captured.cadence,
};

describe('BusinessPlan: the cadence says what fires a signal (captured)', () => {
  afterEach(() => { vi.unstubAllGlobals(); });

  it('the cadence panel draws the route\'s sentence that nothing observes markets or KPIs', async () => {
    vi.stubGlobal('fetch', vi.fn(async (url: string) => {
      const body = ANSWERS[url];
      return body === undefined
        ? { ok: false, status: 404, statusText: '', json: async () => ({ detail: `not served in this test: ${url}` }) }
        : { ok: true, status: 200, statusText: '', json: async () => body };
    }));
    render(<MemoryRouter><BusinessPlan /></MemoryRouter>);
    const basis = (captured.cadence as { signals_basis: string }).signals_basis;
    expect(basis).toContain('nothing in this platform observes markets or KPIs');
    await waitFor(() => expect(screen.getByTestId('cadence-signals').textContent).toBe(`${basis}.`));
  });
});
