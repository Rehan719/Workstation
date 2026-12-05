// W1976 (found-row round F06, part 4) - the review options a Care form shows before anything is typed, rendered on their
// own against the answers GET /api/v1/review-options gave (pages/domains/CareHub.fixture.json, captured by the Care
// page's kept capture script named in scripts/round_tools/captures/INDEX.json): review_handover, the reviewer agent with
// no run of its own, and review_risk_made_up_run, the same agent once a made-up run exists. Nothing in either is edited.
import { render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from '../pages/domains/CareHub.fixture.json';
import { ReviewOptions } from './ReviewOptions';

function serve(endpoint: string, body: unknown) {
  const url = `/api/v1/review-options?endpoint=${encodeURIComponent(endpoint)}`;
  vi.stubGlobal('fetch', vi.fn(async (u: string) => (u === url
    ? { ok: true, status: 200, statusText: '', json: async () => body }
    : { ok: false, status: 404, statusText: '', json: async () => ({ detail: `not served in this test: ${u}` }) })));
}

describe('ReviewOptions, the review a Care form has reached and its reviewer agent', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('the care reviewer\'s calibration is said where its reviews are read, with its two rates once it has a run', async () => {
    const r = captured.review_risk_made_up_run.reviewer;
    serve('/api/v1/care/risk-assess', captured.review_risk_made_up_run);
    render(<ReviewOptions endpoint="/api/v1/care/risk-assess" />);
    await waitFor(() => expect(screen.getByTestId('review-option-reviewer').textContent).toBe(
      `Reviewer agent (${r.agent}): ${r.label} — ${r.basis}.`));
    await waitFor(() => expect(screen.getByTestId('review-option-reviewer-rates').textContent).toBe(`${r.rates.basis}.`));
  });

  it('a reviewer with no run of its own is said uncalibrated and no rate is drawn', async () => {
    const r = captured.review_handover.reviewer;
    serve('/api/v1/care/handover', captured.review_handover);
    render(<ReviewOptions endpoint="/api/v1/care/handover" />);
    await waitFor(() => expect(screen.getByTestId('review-option-reviewer').textContent).toBe(
      `Reviewer agent (${r.agent}): ${r.label} — ${r.basis}.`));
    expect(r.rates).toBeNull();
    expect(screen.queryByTestId('review-option-reviewer-rates')).toBeNull();
  });
});
