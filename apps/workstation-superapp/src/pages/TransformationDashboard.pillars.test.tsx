// W1976g (F06, part 7) - a vision pillar whose check is not met says why in text, and the governance pillar is never
// read as realised while the platform holds no gate on every output (W620, FU-508). Rendered against the routes' own
// answers on a fresh store (TransformationDashboard.fixture.json, captured by w987_capture.py).
import { render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from './TransformationDashboard.fixture.json';
import { TransformationDashboard } from './TransformationDashboard';

const ANSWERS: Record<string, unknown> = {
  '/api/v1/transformation': captured.picture, '/api/v1/transformation/orchestrate/runs': captured.runs,
  '/api/v1/plan/followups': captured.followups,
};

describe('TransformationDashboard: an unmet check says its basis as text (captured)', () => {
  afterEach(() => { vi.unstubAllGlobals(); });

  it('the GaaS invariant is shown not met with its basis printed, and its pillar says checks present, never realised', async () => {
    vi.stubGlobal('fetch', vi.fn(async (url: string) => {
      const body = ANSWERS[url];
      return body === undefined
        ? { ok: false, status: 404, statusText: '', json: async () => ({ detail: `not served in this test: ${url}` }) }
        : { ok: true, status: 200, statusText: '', json: async () => body };
    }));
    render(<TransformationDashboard />);
    const pillars = captured.picture.realisation.pillars as any[];
    const gov = pillars.find(p => p.id === 'governance');
    const inv = gov.evidence.find((e: any) => e.label.startsWith('GaaS gate on EVERY output'));
    expect([inv.met, gov.status]).toEqual([false, 'partial']);
    expect(inv.basis).toContain('NOT held');
    await waitFor(() => expect(screen.getAllByTestId('pillar-evidence-basis').map(e => e.textContent)).toContain(inv.basis));
    const unmet = pillars.flatMap(p => p.evidence.filter((e: any) => e.met === false && e.basis).map((e: any) => e.basis));
    expect(screen.getAllByTestId('pillar-evidence-basis').map(e => e.textContent)).toEqual(unmet);
    expect(screen.getByText(inv.label).getAttribute('title')).toBe(inv.basis);
    expect(screen.getAllByTestId('pillar-checks').map(e => e.textContent)).toContain(
      `${gov.checks_met} of ${gov.checks_assessed} checks present · coverage, not delivery`);
    expect(document.body.textContent).not.toMatch(/\brealised\b/i);
  });
});
