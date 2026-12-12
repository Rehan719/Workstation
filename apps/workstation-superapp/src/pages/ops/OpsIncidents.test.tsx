// W2106 + W2107 (P8.7; merged round G06, absorbing A04) - the incidents panel on the Operations page, rendered against
// the incidents route's answer (OpsIncidents.fixture.json: agentic_core/ops/incidents.py listing() over a made-up store -
// one incident investigating with its recovered fact recorded, one parked for the Owner by the time box, and a noisy-rule
// problem). Each incident's four facts are drawn apart, a parked incident is never drawn as resolved, a problem says the
// server's words, there is no control but links, and a session that is not an administrator's reads nothing.
//
// Capture (W1769): OpsIncidents.fixture.json - its capture script is not kept; how it was captured: written by
// agentic_core/ops/incidents.py itself on a fresh made-up data root (record_event for two made-up services, two
// transitions and the recovered fact by a made-up administrator's id, the time box's sweep, noisy_rule_problem), its
// listing() dumped as "listing"; "empty" is listing()'s shape with no record. test_w2107_ holds the fixture to the
// module's shape.
import { render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from './OpsIncidents.fixture.json';
import { FACTS, INCIDENTS, OpsIncidents } from './OpsIncidents';

type Reply = { status: number; body: unknown };
const ok = (body: unknown): Reply => ({ status: 200, body });
const ME = '/api/v1/auth/me';

function serve(me: Reply, listing: Reply) {
  const asked: string[] = [];
  vi.stubGlobal('fetch', vi.fn(async (url: string) => {
    asked.push(url);
    const r = url === ME ? me : url === INCIDENTS ? listing : { status: 404, body: { detail: `not served: ${url}` } };
    return { ok: r.status < 400, status: r.status, statusText: '', json: async () => r.body };
  }));
  return asked;
}

describe('OpsIncidents, the incidents panel', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('draws each incident with its four facts apart, a parked one as waiting, and each problem in the server\'s words', async () => {
    serve(ok({ auth_enabled: false }), ok(captured.listing));
    const { container } = render(<OpsIncidents />);
    await screen.findByTestId('ops-incidents-list');
    const rows = screen.getAllByTestId('ops-incident');
    expect(rows).toHaveLength(captured.listing.incidents.length);
    for (const [i, inc] of captured.listing.incidents.entries()) {
      const row = rows[i];
      expect(row.getAttribute('data-incident')).toBe(inc.id);
      expect(row.querySelector('a')?.getAttribute('href')).toBe(`${INCIDENTS}?incident_id=${inc.id}`);
      expect(row.textContent).toContain(`${inc.failure_class} on ${inc.service}`);
      const state = row.querySelector('[data-testid="ops-incident-state"]')?.textContent ?? '';
      if (inc.state === 'parked_for_owner') expect(state).toContain('parked for the Owner (not resolved)');
      else expect(state).toContain(inc.state);
      for (const f of FACTS) {
        const fact = (inc.facts as Record<string, { at: string } | null>)[f];
        const cell = row.querySelector(`[data-testid="ops-incident-fact-${f}"]`)?.textContent ?? '';
        expect(cell).toBe(fact ? `${f}: ${fact.at}` : `${f}: not recorded`);
      }
    }
    const problems = screen.getAllByTestId('ops-problem');
    expect(problems).toHaveLength(captured.listing.problems.length);
    for (const [i, p] of captured.listing.problems.entries()) {
      expect(problems[i].querySelector('[data-testid="ops-problem-said"]')?.textContent).toBe(p.said);
    }
    expect(screen.getByTestId('ops-incidents-not-assessed').textContent).toBe(captured.listing.not_assessed);
    //  links only, and no score: no button, no input, no element with a click handler but an anchor; no percent
    expect(container.querySelectorAll('button, input, select, textarea, [onclick], [role="button"]')).toHaveLength(0);
    expect(container.textContent).not.toMatch(/%/);
  });

  it('says when no incident is recorded', async () => {
    serve(ok({ auth_enabled: false }), ok(captured.empty));
    render(<OpsIncidents />);
    await waitFor(() => expect(screen.getByTestId('ops-incidents-empty').textContent).toBe('No incident is recorded.'));
  });

  it('a session that is not an administrator\'s is shown nothing and reads no incident', async () => {
    const asked = serve(ok({ user: { username: 'made-up-user', role: 'user' } }), ok(captured.listing));
    const { container } = render(<OpsIncidents />);
    await waitFor(() => expect(asked).toContain(ME));
    expect(container.textContent).toBe('');
    expect(asked).not.toContain(INCIDENTS);
  });
});
