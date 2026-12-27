// G145 (P18.7; FU-3255) - the organisation at work, rendered: Workstation's duties, assignments, role proposals and
// findings are read from the two routes; each act is one person's click posted to the organisation's own route; the
// order and a proposal wait for the id typed back; nothing is asked of IVVA; a refusal is said in the server's words.
import axe from 'axe-core';
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { OrganisationAtWork, type AtWork } from './OrganisationAtWork';

interface Asked { url: string; method: string; body: any }

const PAGE: AtWork = {
  duties: [
    { seat_id: 'cascade_cpo', title: 'Chief Product Officer', duty_key: 'cascade_cpo#0', duty: 'the offer read', every: 'weekly', period: '2026-W52', state: 'due', review_seat: 'owner' },
    { seat_id: 'cascade_cfo', title: 'Chief Financial Officer', duty_key: 'cascade_cfo#0', duty: 'the month read', every: 'monthly', period: '2026-12', state: 'waiting', why: 'one at a time per role', review_seat: 'owner', review_for: 'dir_finance' },
    { seat_id: 'cascade_law', title: 'Law', duty_key: 'cascade_law#0', duty: 'law read', every: 'monthly', period: '2026-12', state: 'not active', review_seat: 'owner' },
  ],
  switch: { on: false, said: 'off (made up)' },
  standing_order: { standing: false, until: null, max_days: 92, said: 'no standing order is given' },
  scorecard: { seats: [{ seat_id: 'cascade_cpo', waiting_for_a_check: 1, open: 1, overdue: 0, accepted: 2, returned: 1, failed: 0, independently_verified: 0 }], said: 'the work, never a person' },
  ivva_findings: [{ key: '0123456789abcdef', title: 'a made-up orphan', check: 'assurance_graph', state: 'stands', to_role: 'coe_quality', assignment_id: null, closes_it: "only IVVA's later run of the check" }],
  proposals: [
    { proposal_id: 'pr-madeup000001', seat_id: 'cascade_cfo', propose: 'latent', duty_key: null, why: 'mostly sent back (made up)', needs: { change_type: 'platform_roster', names: 'platform_roster:cascade_cfo:latent', decided_by: 'a person, ratified by the Board' } },
    { proposal_id: 'pr-madeup000002', seat_id: 'cascade_cpo', propose: 'cadence:monthly', duty_key: 'cascade_cpo#0', why: 'always accepted (made up)', needs: { change_type: 'platform_roster', names: 'platform_roster:cascade_cpo:cadence:monthly', decided_by: 'a person, ratified by the Board' } },
  ],
};
const row = (id: string, state: string, extra = {}) => ({ assignment_id: id, objective: `a made-up duty ${id}`, state, responsible: { seat: 'cascade_cpo', holder: 'ai', label: 'AI seat cascade_cpo' },
  human_review: { label: 'the owner' }, acceptance_criterion: 'names its items', from_duty: { uses: ['resource:products_catalogue'] }, run: null, output: null, you_review: true, ...extra });
const ROWS = [row('as-000000000001', 'open'), row('as-000000000002', 'delivered', { run: { said: 'executed', job_state: 'done' }, output: { text: 'DRAFT (made up)', label: 'AI draft: not accepted until the named person checks it' } })];

function serve(post: (url: string) => { status: number; body: unknown } = () => ({ status: 200, body: {} })) {
  const asked: Asked[] = [];
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
    const method = init?.method ?? 'GET';
    asked.push({ url, method, body: init?.body ? JSON.parse(String(init.body)) : undefined });
    const r = method === 'POST' ? post(url) : { status: 200, body: url.endsWith('/duties') ? PAGE : { assignments: ROWS } };
    return { ok: r.status < 400, status: r.status, statusText: '', json: async () => r.body };
  }));
  return asked;
}
const posted = (asked: Asked[]) => asked.filter(a => a.method === 'POST');

describe('OrganisationAtWork, rendered', () => {
  afterEach(() => { vi.unstubAllGlobals(); });

  it('reads the two routes, files, opens, accepts and sends back, each by one click', async () => {
    const asked = serve();
    render(<OrganisationAtWork scope="platform" />);
    await waitFor(() => expect(screen.getByTestId('organisation-at-work')).toBeTruthy());
    expect(asked.map(a => a.url).sort()).toEqual(['/api/v1/org/platform/assignments', '/api/v1/org/platform/duties']);
    expect(screen.getByTestId('duty-cascade_cfo#0').textContent).toContain('for dir_finance, which no person holds');
    expect(screen.queryByTestId('duty-cascade_law#0')).toBeNull();
    fireEvent.click(screen.getByRole('button', { name: "File it: Chief Product Officer's duty" }));
    await waitFor(() => expect(screen.getByTestId('at-work-said').textContent).toContain('waits for you to open it'));
    fireEvent.click(screen.getByRole('button', { name: /Open its work/ }));
    await waitFor(() => expect(screen.getByTestId('at-work-said').textContent).toContain('Opened'));
    const done = within(screen.getByTestId('work-as-000000000002'));
    expect((done.getByRole('button', { name: 'Met: accept' }) as HTMLButtonElement).disabled).toBe(true);
    fireEvent.change(done.getByLabelText(/Your check/), { target: { value: 'names two of three' } });
    fireEvent.click(done.getByRole('button', { name: 'Not met: send back' }));
    await waitFor(() => expect(screen.getByTestId('at-work-said').textContent).toContain('Sent back'));
    expect(posted(asked).map(a => [a.url, a.body])).toEqual([
      ['/api/v1/org/platform/duties/file', { duty_key: 'cascade_cpo#0' }],
      ['/api/v1/org/platform/assignments/as-000000000001/run', { act: 'draft', uses: ['resource:products_catalogue'], budget_tokens: 8000 }],
      ['/api/v1/org/platform/assignments/as-000000000002/check', { met: false, note: 'names two of three' }]]);
  });

  it('gives the standing order only once the id is typed back, and says a refusal', async () => {
    const asked = serve(() => ({ status: 403, body: { detail: 'A standing order is given by a person (made up)' } }));
    render(<OrganisationAtWork scope="platform" />);
    await waitFor(() => expect(screen.getByTestId('order-act')).toBeTruthy());
    const give = screen.getByTestId('order-act') as HTMLButtonElement;
    fireEvent.change(screen.getByTestId('order-typed'), { target: { value: 'platfor' } });
    expect(give.disabled).toBe(true);
    fireEvent.change(screen.getByTestId('order-typed'), { target: { value: 'platform' } });
    fireEvent.change(screen.getByTestId('order-days'), { target: { value: '93' } });
    expect(give.disabled).toBe(true);
    fireEvent.change(screen.getByTestId('order-days'), { target: { value: '30' } });
    fireEvent.click(give);
    await waitFor(() => expect(screen.getByTestId('at-work-refused').textContent).toContain('given by a person'));
    expect(posted(asked).map(a => [a.url, a.body])).toEqual([['/api/v1/org/platform/duties/standing-order', { given: true, typed: 'platform', days: 30 }]]);
  });

  it("asks for a proposal's record, then applies the decided one, each behind the seat typed back", async () => {
    const asked = serve(url => ({ status: 200, body: url === '/api/v1/cca/submit' ? { cca_id: 'CCA-MADEUP1', status: 'submitted' } : {} }));
    render(<OrganisationAtWork scope="platform" />);
    await waitFor(() => expect(screen.getByTestId('proposal-pr-madeup000002')).toBeTruthy());
    const file = screen.getByTestId('proposal-pr-madeup000002-file') as HTMLButtonElement;
    expect(file.disabled).toBe(true);
    fireEvent.change(screen.getByTestId('proposal-pr-madeup000002-typed'), { target: { value: 'cascade_cpo' } });
    fireEvent.click(file);
    await waitFor(() => expect(screen.getByTestId('proposal-pr-madeup000002').textContent).toContain('Nothing has changed'));
    fireEvent.click(screen.getByTestId('proposal-pr-madeup000002-apply'));
    await waitFor(() => expect(posted(asked)).toHaveLength(2));
    expect(posted(asked)[0].body.affected_systems).toEqual(['platform_roster:cascade_cpo:cadence:monthly']);
    expect(posted(asked)[1]).toEqual({ url: '/api/v1/org/platform/roster/cascade_cpo', method: 'POST', body: {
      op: 'cadence', typed: 'cascade_cpo', cca_id: 'CCA-MADEUP1', proposal_id: 'pr-madeup000002', value: 'monthly', duty_key: 'cascade_cpo#0' } });
  });

  it('gives a finding to its role on the organisation\'s own route and asks nothing of IVVA', async () => {
    const asked = serve();
    render(<OrganisationAtWork scope="platform" />);
    await waitFor(() => expect(screen.getByTestId('finding-0123456789abcdef')).toBeTruthy());
    fireEvent.click(screen.getByRole('button', { name: /Give it to its role, coe_quality/ }));
    await waitFor(() => expect(screen.getByTestId('at-work-said').textContent).toContain('coe_quality'));
    expect(posted(asked).map(a => a.url)).toEqual(['/api/v1/org/platform/duties/ivva-finding']);
    expect(asked.some(a => a.url.startsWith('/api/v1/ivva') || /\/ivva\//.test(a.url))).toBe(false);
  });

  it('G168 an organisation with nothing kept says so for each list, and one that cannot be read says why', async () => {
    const empty = { ...PAGE, ivva_findings: [], proposals: [] };   // made up: PAGE with its lists emptied
    vi.stubGlobal('fetch', vi.fn(async (url: string) => ({ ok: true, status: 200, statusText: '',
      json: async () => (url.endsWith('/duties') ? empty : { assignments: [] }) })));
    const { unmount } = render(<OrganisationAtWork scope="platform" />);
    await waitFor(() => expect(screen.getByTestId('at-work-none').textContent).toBe('No assignment yet.'));
    expect(screen.getByTestId('at-work-no-proposals').textContent).toBe('No role change is proposed.');
    expect(screen.getByTestId('at-work-no-findings').textContent).toBe('No finding is recorded.');
    unmount();
    vi.stubGlobal('fetch', vi.fn(async () => ({ ok: false, status: 503, statusText: '', json: async () => ({ detail: 'made-up: not read' }) })));
    render(<OrganisationAtWork scope="platform" />);
    await waitFor(() => expect(screen.getByTestId('at-work-unread').textContent).toBe('Could not read the organisation at work — Failed (HTTP 503): made-up: not read'));
  });

  it('shows no violation of the rule engine', async () => {
    serve();
    const { container } = render(<OrganisationAtWork scope="platform" />);
    await waitFor(() => expect(screen.getByTestId('at-work-card')).toBeTruthy());
    const r = await axe.run(container, { runOnly: { type: 'tag', values: ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa'] },
      rules: { 'color-contrast': { enabled: false } }, resultTypes: ['violations'] });
    expect(r.violations.flatMap(v => v.nodes.map(x => `${v.id}: ${x.target.join(' ')}`))).toEqual([]);
  });
});
