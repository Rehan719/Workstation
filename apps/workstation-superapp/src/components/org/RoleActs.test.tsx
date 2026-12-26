// G113 (P18.7; FU-3216) - the owner's acts on a role, rendered: nothing is asked of the server until the seat's id is
// typed back and a reason given; the first step files a Change Control request (POST /api/v1/cca/submit, the change
// the role's page names) and says nothing has changed; the second (an entity's) applies an approved record through the
// design route, and a refusal (a machine, an approval no person made) is said in the server's words. Workstation's act
// is applied by the Owner through the roster route, the seat's id typed back (G136c). No violation of G105's rules.
import axe from 'axe-core';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from './OrganisationHierarchy.fixture.json';
import { RoleActs } from './RoleActs';

interface Asked { url: string; method: string; body: any }

function serve(answer: (url: string) => { status: number; body: unknown }) {
  const asked: Asked[] = [];
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
    asked.push({ url, method: init?.method ?? 'GET', body: init?.body ? JSON.parse(String(init.body)) : undefined });
    const r = answer(url);
    return { ok: r.status < 400, status: r.status, statusText: '', json: async () => r.body };
  }));
  return asked;
}

async function violations(where: Element): Promise<string[]> {
  const r = await axe.run(where, { runOnly: { type: 'tag', values: ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa'] },
    rules: { 'color-contrast': { enabled: false } }, resultTypes: ['violations'] });
  return r.violations.flatMap(v => v.nodes.map(n => `${v.id} (${v.impact}): ${n.target.join(' ')}`));
}

const ACTS = [{ act: 'active', change_type: 'vsb_evolution', tier: 'MEDIUM', names: 'organisation_design:cascade_chro:active',
  needs: "the entity's approved Change Control record, decided by a person",
  applied_by: 'POST /api/v1/org/{vsb_id}/design/roles/{seat_id} by the entity\'s owner' }];

describe('RoleActs, rendered: the page only starts the act', () => {
  afterEach(() => { vi.unstubAllGlobals(); });

  it('asks nothing until the seat is typed back, then files the request and says nothing has changed', async () => {
    const asked = serve(() => ({ status: 200, body: { cca_id: 'CCA-MADEUP1', status: 'submitted', impact_tier: 'MEDIUM' } }));
    render(<RoleActs scope="vsb-made-up" seatId="cascade_chro" title="Chief People Officer" acts={ACTS} onApplied={() => undefined} />);
    fireEvent.click(screen.getByTestId('role-act-active'));
    const file = screen.getByTestId('role-act-file') as HTMLButtonElement;
    fireEvent.change(screen.getByLabelText('Your reason'), { target: { value: 'made-up: a person joins' } });
    fireEvent.change(screen.getByLabelText(/Type the seat's id/), { target: { value: 'cascade_chr' } });
    expect(file.disabled).toBe(true);
    fireEvent.click(file);
    expect(asked).toEqual([]);
    fireEvent.change(screen.getByLabelText(/Type the seat's id/), { target: { value: 'cascade_chro' } });
    expect(file.disabled).toBe(false);
    fireEvent.click(file);
    await waitFor(() => expect(screen.getByTestId('role-act-said').textContent).toContain('Nothing has changed'));
    expect(asked).toHaveLength(1);
    expect(asked[0].url).toBe('/api/v1/cca/submit');
    expect(asked[0].method).toBe('POST');
    expect(asked[0].body.change_type).toBe('vsb_evolution');
    expect(asked[0].body.vsb_id).toBe('vsb-made-up');
    expect(asked[0].body.affected_systems).toEqual(['organisation_design:cascade_chro:active']);
    expect((screen.getByLabelText(/the record's id/) as HTMLInputElement).value).toBe('CCA-MADEUP1');
  });

  it("applies an approved record through the design route, and says the server's refusal", async () => {
    const asked = serve(url => (url.includes('/design/roles/')
      ? { status: 403, body: { detail: "A machine, a loop principal or an entity's service identity never changes an organisation's design" } }
      : { status: 200, body: {} }));
    render(<RoleActs scope="vsb-made-up" seatId="cascade_chro" title="Chief People Officer" acts={ACTS} onApplied={() => undefined} />);
    fireEvent.click(screen.getByTestId('role-act-active'));
    fireEvent.change(screen.getByLabelText('Your reason'), { target: { value: 'made-up' } });
    fireEvent.change(screen.getByLabelText(/Type the seat's id/), { target: { value: 'cascade_chro' } });
    fireEvent.change(screen.getByLabelText(/the record's id/), { target: { value: 'CCA-MADEUP2' } });
    fireEvent.click(screen.getByTestId('role-act-apply'));
    await waitFor(() => expect(screen.getByTestId('role-act-refused').textContent).toContain('never changes an organisation'));
    expect(asked.map(a => [a.method, a.url])).toEqual([['POST', '/api/v1/org/vsb-made-up/design/roles/cascade_chro']]);
    expect(asked[0].body).toEqual({ to: 'active', reason: 'made-up', cca_id: 'CCA-MADEUP2', typed: 'cascade_chro' });
  });

  it("Workstation's act files the HIGH record, then the Owner applies the ratified record by the roster route (G136c)", async () => {
    const asked = serve(url => (url.includes('/roster/')
      ? { status: 200, body: { said: 'Applied with record CCA-MADEUP4: cascade_cfo retire.' } }
      : { status: 200, body: { cca_id: 'CCA-MADEUP3', status: 'submitted', impact_tier: 'HIGH' } }));
    render(<RoleActs scope="platform" seatId="cascade_cfo" title="Chief Financial Officer"
      acts={captured.role_platform.acts} onApplied={() => undefined} />);
    fireEvent.click(screen.getByTestId('role-act-retire'));
    expect(screen.getByTestId('role-act-needs').textContent).toContain('/api/v1/org/platform/roster/');
    const apply = screen.getByTestId('role-act-apply') as HTMLButtonElement;
    fireEvent.change(screen.getByLabelText('Your reason'), { target: { value: 'made-up' } });
    fireEvent.change(screen.getByLabelText(/the record's id/), { target: { value: 'CCA-MADEUP4' } });
    fireEvent.change(screen.getByLabelText(/Type the seat's id/), { target: { value: 'cascade_cf' } });
    expect(apply.disabled).toBe(true);
    fireEvent.click(apply);
    expect(asked).toEqual([]);
    fireEvent.change(screen.getByLabelText(/Type the seat's id/), { target: { value: 'cascade_cfo' } });
    fireEvent.click(apply);
    await waitFor(() => expect(screen.getByTestId('role-act-said').textContent).toContain('Applied with record CCA-MADEUP4'));
    expect(asked.map(a => [a.method, a.url])).toEqual([['POST', '/api/v1/org/platform/roster/cascade_cfo']]);
    expect(asked[0].body).toEqual({ op: 'retire', cca_id: 'CCA-MADEUP4', typed: 'cascade_cfo' });
  });

  it('shows no violation of the rule engine', async () => {
    serve(() => ({ status: 200, body: {} }));
    const { container } = render(<RoleActs scope="vsb-made-up" seatId="cascade_chro" title="Chief People Officer" acts={ACTS}
      onApplied={() => undefined} />);
    fireEvent.click(screen.getByTestId('role-act-active'));
    expect(await violations(container)).toEqual([]);
  });
});
