// G113 (P18.7; FU-3214) - one role's page, rendered against the role route's own answers (OrganisationHierarchy.fixture.json:
// Workstation's CFO and an IVVA seat, captured from agentic_core/org/hierarchy.py on a fresh store) and against a made-up
// entity's answer of the same shape (a person holding the seat by their one engagement word, a run with its draft and
// outcomes, a lesson): its remit and the acts reserved to a person, its holder never by name, its duties, runs, outcomes
// and lessons, the owner's acts only where the server offers them (none on an IVVA seat), the back button focused on
// open, and no violation of G105's rules.
import axe from 'axe-core';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from './OrganisationHierarchy.fixture.json';
import { RoleDetail } from './RoleDetail';

function serve(status: number, body: unknown) {
  const asked: string[] = [];
  vi.stubGlobal('fetch', vi.fn(async (url: string) => {
    asked.push(url);
    return { ok: status < 400, status, statusText: '', json: async () => body };
  }));
  return asked;
}

async function violations(where: Element): Promise<string[]> {
  const r = await axe.run(where, { runOnly: { type: 'tag', values: ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa'] },
    rules: { 'color-contrast': { enabled: false } }, resultTypes: ['violations'] });
  return r.violations.flatMap(v => v.nodes.map(n => `${v.id} (${v.impact}): ${n.target.join(' ')}`));
}

const ENTITY = {
  ...captured.role_platform, scope: 'vsb-made-up', seat_id: 'dir_finance', title: 'Director of Finance & Capital',
  holder: { kind: 'person', engagement: 'contractor', state: 'appointed', said: 'a person (contractor)' },
  runs: [{ assignment_id: 'as-made-up-1', objective: 'a made-up note on the month', state: 'open', from_duty: false,
    run: { said: 'executed', job_state: 'done' }, draft: { draft: true, label: 'a draft by the AI', at: '2026-12-25' },
    checks: [{ met: false, at: '2026-12-25' }],
    outcomes: [{ kind: 'returned', evidence_class: 'E0', at: '2026-12-25', independent: 'not independently verified' }] }],
  lessons: [{ record_id: 'kr-made-up', version: 1, text: 'made-up: name the third figure' }],
  acts: [], acts_said: 'No act is offered here: the Board is the entity\'s own record, composed at birth',
};

describe('RoleDetail, rendered against the role route', () => {
  afterEach(() => { vi.unstubAllGlobals(); });

  it("draws Workstation's CFO: its remit, what is reserved to a person, its holder, its duties and its act", async () => {
    const asked = serve(200, captured.role_platform);
    render(<RoleDetail scope="platform" seatId="cascade_cfo" onBack={() => undefined} />);
    await waitFor(() => expect(screen.getByRole('heading', { name: captured.role_platform.title })).toBeTruthy());
    expect(asked).toEqual(['/api/v1/org/platform/roles/cascade_cfo']);
    expect(screen.getByTestId('role-remit').textContent).toBe(captured.role_platform.record.remit);
    expect(screen.getByTestId('role-reserved').textContent).toContain('approve a change');
    expect(screen.getByTestId('role-holder').textContent).toBe('an AI seat');
    expect(screen.getByTestId('role-no-runs')).toBeTruthy();
    expect(screen.getByTestId('role-runs-basis').textContent).toBe(captured.role_platform.runs_basis);
    expect(screen.getByTestId('role-act-retire')).toBeTruthy();
    expect(document.activeElement).toBe(screen.getByTestId('role-back'));
  });

  it("an entity's role: a person by their one word, the run's draft and outcomes, the lesson; no name anywhere", async () => {
    serve(200, ENTITY);
    render(<RoleDetail scope="vsb-made-up" seatId="dir_finance" onBack={() => undefined} />);
    await waitFor(() => expect(screen.getByTestId('role-holder').textContent).toBe('a person (contractor)'));
    const run = screen.getByTestId('role-run-as-made-up-1');
    expect(run.textContent).toContain('a draft by the AI');
    expect(run.textContent).toContain('returned (not independently verified)');
    expect(screen.getByTestId('role-lessons').textContent).toContain('made-up: name the third figure');
    expect(screen.queryByTestId('role-acts')).toBeNull();
    expect(screen.getByTestId('role-acts-said').textContent).toContain('the Board');
  });

  it('an IVVA seat is read only: no act, its runs said honestly', async () => {
    serve(200, captured.role_ivva);
    render(<RoleDetail scope="platform" seatId="ivva_evidence_integrity" onBack={() => undefined} />);
    await waitFor(() => expect(screen.getByTestId('role-runs-basis').textContent).toBe(captured.role_ivva.runs_basis));
    expect(screen.queryByTestId('role-acts')).toBeNull();
    expect(screen.getByTestId('role-acts-said').textContent).toContain('nothing on this page directs it');
  });

  it('the back button returns to the tree; a refusal is said in the server\'s words', async () => {
    serve(404, { detail: "No role 'x' is in this organisation's tree." });
    const back = vi.fn();
    render(<RoleDetail scope="platform" seatId="x" onBack={back} />);
    await waitFor(() => expect(screen.getByTestId('role-unread').textContent).toContain("No role 'x' is in this organisation's tree."));
    fireEvent.click(screen.getByTestId('role-back'));
    expect(back).toHaveBeenCalledTimes(1);
  });

  it("G168 a role's work is counted in words, and a count the server did not give is 0", async () => {
    serve(200, { ...ENTITY, scorecard: { row: { waiting_for_a_check: 1, overdue: 2, accepted: 3, returned: 4, failed: 5 }, said: 'made-up: the work' } });
    render(<RoleDetail scope="vsb-made-up" seatId="dir_finance" onBack={() => undefined} />);
    await waitFor(() => expect(screen.getByTestId('role-card').textContent).toBe(
      '1 waiting for a check, 2 overdue, 3 accepted, 4 sent back, 5 failed, 0 not independently verified.'));
  });

  it('shows no violation of the rule engine', async () => {
    serve(200, ENTITY);
    const { container } = render(<RoleDetail scope="vsb-made-up" seatId="dir_finance" onBack={() => undefined} />);
    await waitFor(() => expect(screen.getByTestId('role-runs')).toBeTruthy());
    expect(await violations(container)).toEqual([]);
  });
});
