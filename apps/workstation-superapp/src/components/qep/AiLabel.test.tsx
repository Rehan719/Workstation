// W1953 (P6.16 clauses 4-5; merged round G53) - the one AI-generated label, rendered against made-up blocks in the
// server's shape: the label with its scope, confidence and sources; the child's words above it for the child's form;
// a block not whole draws the refusal (the caller then draws no result). Also the guardian's one switch per feature
// (which feature, which child, on or off) and the hand-over saying first how the guardian takes the device back.
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { AiLabel, aiLabelOf } from './AiLabel';
import { GuardianInsights, GuardianPanel } from '../GuardianPanel';

const BLOCK = {
  label: 'made-up label', child_label: 'A made-up computer made these tips.', spot_check: 'made-up spot-check',
  never: 'made-up never', scope: { version: 1, assessed: ['made-up rule'], not_assessed_said: 'Made-up not assessed.' },
  confidence: { said: 'made-up confidence said', rules: [{ rule: 'r', label: 'made-up rule', calibrated: false, said: 'made-up not calibrated' }] },
  sources: [{ id: 'made-up-row', said: 'made-up source said' }],
};

function network(answers: (url: string, method: string) => [number, unknown]) {
  const calls: { url: string; method: string; body: unknown }[] = [];
  vi.stubGlobal('fetch', vi.fn(async (u: unknown, init: RequestInit = {}) => {
    const url = String(u);
    const method = init.method || 'GET';
    calls.push({ url, method, body: init.body ? JSON.parse(String(init.body)) : undefined });
    const [status, body] = answers(url, method);
    return new Response(JSON.stringify(body), { status });
  }));
  return calls;
}

afterEach(() => { vi.unstubAllGlobals(); });

describe('AiLabel: the one label, with its scope, confidence and sources (W1953)', () => {
  it('draws the label, its scope, confidence and sources, and the child\'s words for the child\'s form', () => {
    render(<AiLabel block={aiLabelOf({ ai_label: BLOCK })} child />);
    expect(screen.getByTestId('ai-label-text').textContent).toBe('made-up label');
    expect(screen.getByTestId('ai-label-child').textContent).toBe('A made-up computer made these tips.');
    expect(screen.getByTestId('ai-label-scope').textContent).toBe('Scope (version 1): made-up rule. Made-up not assessed.');
    expect(screen.getByTestId('ai-label-confidence').textContent).toContain('made-up rule: made-up not calibrated');
    expect(screen.getByTestId('ai-label-sources').textContent).toContain('made-up-row: made-up source said');
  });

  it('refuses a block that is not whole: no sources, no label', () => {
    expect(aiLabelOf({ ai_label: { ...BLOCK, sources: [] } })).toBeNull();
    expect(aiLabelOf({ ai_label: { ...BLOCK, label: '' } })).toBeNull();
    expect(aiLabelOf({})).toBeNull();
    render(<AiLabel block={null} />);
    expect(screen.getByTestId('ai-label-missing').textContent).toContain('without its AI-generated label');
  });
});

describe('the guardian\'s one switch and the hand-over (W1953, FU-2880)', () => {
  it('names the feature and the child on the switch, says whether it is on, and says the built status', async () => {
    const page = { no_ranking: 'n', privacy: 'p', headings: [],
      children: [{ child: 'g53-child', display_name: 'Made-up Child', age_band: '8-10', who: 'g53-adult', when: '2026-12-19',
        how_verified: 'made-up', what_for: ['Recitation scoring (AI-generated)'],
        notice: [{ feature: 'recitation_scoring', name: 'Recitation scoring', does: 'd', on: true, ai: 'a',
          now: 'Built (W1953), and not yet working on this machine (made-up).', switch: 's' }] }] };
    const calls = network(url => (url === '/api/v1/child-mode/guardian' ? [200, page] : [404, { detail: 'not here' }]));
    render(<GuardianPanel />);
    await waitFor(() => expect(screen.getByTestId('guardian-switch')).toBeTruthy());
    const sw = screen.getByTestId('guardian-switch');
    expect(sw.getAttribute('aria-pressed')).toBe('true');
    expect(sw.getAttribute('aria-label')).toBe('Recitation scoring for Made-up Child: on; press to switch off');
    expect(screen.getByTestId('guardian-feature-coming').textContent).toContain('not yet working on this machine');
    fireEvent.click(sw);
    await waitFor(() => expect(calls.some(c => c.method === 'POST')).toBe(true));
    expect(calls.find(c => c.method === 'POST')?.body).toEqual({ on: false });
    //  G168 (FU-3445)
    await waitFor(() => expect(screen.getByTestId('guardian-said').textContent).toBe('Failed (HTTP 404): not here'));
  });

  it('says before the hand-over that the guardian signs in again to take the device back', async () => {
    const view = { child: 'g53-child', display_name: 'Made-up Child', theme: 'light', days: [], digest: [], not_a_score: 'n', sent: 's',
      limits: { sitting_minutes: 30, daily_minutes: null }, choices: { sitting_minutes: [30], daily_minutes: [null], themes: ['light'] } };
    const calls = network(url => (url.endsWith('/view') ? [200, view] : [404, { detail: 'not here' }]));
    render(<GuardianInsights child="g53-child" />);
    await waitFor(() => expect(screen.getByTestId('guardian-hand-over-said')).toBeTruthy());
    expect(screen.getByTestId('guardian-hand-over-said').textContent).toContain('you sign in again with your own password to take the device back');
    expect(calls.every(c => c.method === 'GET')).toBe(true);
  });
});
