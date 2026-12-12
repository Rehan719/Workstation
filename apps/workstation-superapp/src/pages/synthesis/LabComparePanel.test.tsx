// W2504 (O02, P12.5 clause 6; G09 review 2, FU-2686) - THE LAB'S READ PANEL, RENDERED. It is drawn for a review
// account and the administrator and for nobody else (asking nothing then); from a captured /cell/compare answer
// (LabComparePanel.fixture.json) it says measured, failed, stopped and not assessed in words, and shows no weighted
// total. The session and the server's answers are stand-ins: no request leaves the test.
// Capture (W1769): LabComparePanel.fixture.json - its capture script is not kept; how it was captured: W2504 (merged
// round G09, review 2; FU-2686): LabComparePanel.fixture.json captured from agentic_core/api/instrument_cell's
// cell_compare and cell_experiments over one made-up kept run of E1 (synthetic: a stopped run, a baseline that failed
// 7 of 10, a candidate whose criterion was not assessed), each answer dumped as the route gives it. Its capture script
// is not kept in the tree.
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

let who: any = null;
vi.mock('../../lib/useIdentity', () => ({ useIdentity: () => who }));

import captured from './LabComparePanel.fixture.json';
import { LabComparePanel } from './LabComparePanel';

function serve() {
  const asked: string[] = [];
  vi.stubGlobal('fetch', vi.fn(async (url: string) => {
    asked.push(url);
    const body = url.startsWith('/api/v1/resources/cell/experiments') ? captured.experiments
      : url.startsWith('/api/v1/resources/cell/compare') ? captured.compare : null;
    return { ok: body !== null, status: body !== null ? 200 : 404, statusText: '',
             json: async () => body } as unknown as Response;
  }));
  return asked;
}

describe('the lab read panel (W2504, P12.5 clause 6)', () => {
  afterEach(() => { vi.unstubAllGlobals(); who = null; });

  for (const [label, session] of [
    ['a review account', { mode: 'authenticated', username: 'rev', role: 'user', review: true }],
    ['the administrator', { mode: 'authenticated', username: 'adm', role: 'admin' }],
  ] as const) {
    it(`W2504 is drawn for ${label}, in words, with no weighted total`, async () => {
      who = session;
      const asked = serve();
      render(<LabComparePanel />);
      expect(screen.getByTestId('lab-compare-panel')).toBeTruthy();
      fireEvent.click(await screen.findByRole('button', { name: 'Read the comparison' }));
      //  the row's testid is templated from the experiment's id (lab-exp-${e.id}): read it from the captured answer
      const panel = await screen.findByTestId(`lab-exp-${captured.experiments.experiments[0].id}`);
      await waitFor(() => expect(panel.textContent).toContain('keep the incumbent'));
      const text = panel.textContent ?? '';
      expect(text).toContain('passing_fraction measured 0.3 fraction of trials');
      expect(text).toContain('passing_fraction not assessed');
      expect(text).toContain('passing_fraction: unmet');
      expect(text).toContain('baseline 3 of 10 passed, 7 failed, 0 errored, 0 stopped, 0 not run');
      expect(text).toContain('candidate_1 0 of 0 passed, 0 failed, 1 errored, 9 stopped, 0 not run');
      expect(text).toContain('lab-E1-fixture (stopped)');
      expect(text).toContain('No weighted total is computed.');
      expect(text).not.toMatch(/weighted total[^.]*\d/i);
      expect(asked).toEqual(['/api/v1/resources/cell/experiments', '/api/v1/resources/cell/compare?experiment=E1']);
    });
  }

  for (const [label, session] of [
    ['a signed-in person who is neither', { mode: 'authenticated', username: 'p', role: 'user' }],
    ['sign-in off', { mode: 'auth-off' }],
    ['a session not yet known', null],
    ['a signed-out visitor', { mode: 'anonymous' }],
  ] as const) {
    it(`W2504 draws nothing and asks nothing for ${label}`, async () => {
      who = session;
      const asked = serve();
      const { container } = render(<LabComparePanel />);
      await new Promise(r => setTimeout(r, 0));
      expect(container.innerHTML).toBe('');
      expect(asked).toEqual([]);
    });
  }
});
