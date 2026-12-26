// G147 (P18.18; FU-3240) - the entity's own IVVA card on its own page, rendered: the readiness counts, each check's state
// with its class and label, the "not independently verified" line, the holds, what may apply and each prepared question
// are the server's own words; the card asks for nothing but its one read and offers no control; a refusal is said; the
// answer for an entity left is never drawn under the next. No violation of the accessibility rules.
import axe from 'axe-core';
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { EntityIvvaCard } from './EntityIvvaCard';

const VID = 'vsb-made-up';
const card = (over = {}) => ({
  seat_set: { state: 'active for the runs its owner starts' },
  readiness: { ran: 1, with_findings: 0, not_run: ['entity_repository_tests'], said: 'a count of its own checks, never a statement that it is ready: its owner decides',
    checks: [{ check: 'entity_holds', state: 'ran', class: 'E2', found: 0 },
      { check: 'entity_repository_tests', state: 'not evaluated', class: null, found: null }] },
  switch: { on: false, said: 'off: nothing is scheduled; only its owner starts a run' },
  checks: [{ id: 'entity_holds', what: 'its holds' }, { id: 'entity_repository_tests', what: 'its repository tests' }],
  runs: [{ id: 'r0', check: 'entity_holds', state: 'ran', label: 'an old label' },
    { id: 'r1', check: 'entity_holds', state: 'ran', label: 'shown red on its planted defect' },
    { id: 'r2', check: 'entity_repository_tests', state: 'not evaluated', said: 'not evaluated: no box here' }],
  holds_by_construction: [{ hold: 'payment', said: 'not available' }],
  may_apply: [{ row: 'uk-dp-dpia', activity: 'a made-up activity', because: 'its app keeps details', said: 'may apply' }],
  said: 'may apply: a list, never a conclusion',
  review_requests: [{ id: 'q1', state: 'prepared', heading: 'DRAFT', professional_kind: 'a solicitor',
    questions: [{ id: 'Q-uk-dp-dpia', asks: 'Does the obligation apply?', activity: 'its app keeps details', obligation: 'an assessment' },
      'an older question in words'] }],
  sent: 'nothing is sent by Workstation', verified: 'not independent of the entity: none of it is independently verified', ...over,
});

function serve(answers: Record<string, { status: number; body: unknown } | Promise<{ status: number; body: unknown }>>) {
  const asked: string[] = [];
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
    asked.push(`${init?.method ?? 'GET'} ${url}`);
    const r = await answers[url];
    return { ok: r.status < 400, status: r.status, statusText: '', json: async () => r.body };
  }));
  return asked;
}
const at = (id: string) => `/api/v1/org/${id}/ivva`;

describe("EntityIvvaCard, the entity's own verification on its own page", () => {
  afterEach(() => { vi.unstubAllGlobals(); });

  it("draws the server's readiness, classes, labels, holds and questions, and offers no control", async () => {
    const asked = serve({ [at(VID)]: { status: 200, body: card() } });
    const { container } = render(<EntityIvvaCard vsbId={VID} />);
    await waitFor(() => expect(screen.getByTestId('entity-ivva-readiness').textContent).toContain('1 of its checks ran; 0 with findings; 1 not run'));
    expect(screen.getByTestId('entity-ivva-readiness').textContent).toContain('never a statement that it is ready');
    const checks = screen.getByTestId('entity-ivva-checks').textContent;
    expect(checks).toContain('its holds: ran (E2: shown red on its planted defect; 0 found)');
    expect(checks).toContain('its repository tests: not evaluated (not evaluated: no box here)');
    expect(screen.getByTestId('entity-ivva-verified').textContent).toContain('none of it is independently verified');
    expect(screen.getByTestId('entity-ivva-holds').textContent).toBe('payment: not available');
    expect(screen.getByTestId('entity-ivva-may-apply').textContent).toContain('may apply, because its app keeps details');
    const requests = screen.getByTestId('entity-ivva-requests').textContent;
    expect(requests).toContain('For a solicitor; prepared.');
    expect(requests).toContain('Does the obligation apply? The activity: its app keeps details. The obligation: an assessment.');
    expect(requests).toContain('an older question in words');
    expect(container.querySelectorAll('button, input, a, form').length).toBe(0);
    expect(asked).toEqual([`GET ${at(VID)}`]);
    const r = await axe.run(container, { runOnly: { type: 'tag', values: ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa'] },
      rules: { 'color-contrast': { enabled: false } }, resultTypes: ['violations'] });
    expect(r.violations.map(v => v.id)).toEqual([]);
  });

  it("says the server's refusal in its own words and draws no card", async () => {
    serve({ [at(VID)]: { status: 404, body: { detail: 'No entity was found by that id.' } } });
    render(<EntityIvvaCard vsbId={VID} />);
    await waitFor(() => expect(screen.getByTestId('entity-ivva-unread').textContent).toContain('No entity was found by that id.'));
    expect(screen.queryByTestId('entity-ivva-readiness')).toBeNull();
  });

  it('never draws the entity left under the next one', async () => {
    let late: (v: { status: number; body: unknown }) => void = () => undefined;
    serve({ [at(VID)]: new Promise(r => { late = r; }), [at('vsb-next')]: { status: 200, body: card({ verified: 'the next one' }) } });
    const { rerender } = render(<EntityIvvaCard vsbId={VID} />);
    rerender(<EntityIvvaCard vsbId="vsb-next" />);
    await waitFor(() => expect(screen.getByTestId('entity-ivva-verified').textContent).toBe('the next one'));
    late({ status: 200, body: card({ verified: 'the one left' }) });
    await new Promise(r => setTimeout(r, 20));
    expect(screen.getByTestId('entity-ivva-verified').textContent).toBe('the next one');
  });

  it("is on the entity's own page, for the entity selected there", () => {
    const page = readFileSync(resolve(__dirname, '../../pages/enterprise/VSBCockpit.tsx'), 'utf8');
    expect(page).toMatch(/\{selected && <Card className="p-6"><EntityIvvaCard vsbId=\{selected\} \/><\/Card>\}/);
  });
});
