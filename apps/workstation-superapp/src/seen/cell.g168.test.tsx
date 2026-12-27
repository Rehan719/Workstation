// G168 (FU-3445, FU-2171) - THE INSTRUMENT CELL: what was proposed and what ran, resource by resource. Rendered against
// the cell's captured answers (InstrumentCellPanel.fixture.json) with one part made to disagree at a time: a proposed
// resource that did not run, one that ran unproposed, one that was down at the start, a declaration that is wrong.
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from '../components/InstrumentCellPanel.fixture.json';
import { InstrumentCellPanel } from '../components/InstrumentCellPanel';
import { UNREAD, WHY, ok, serve } from './__tests__/answers';

const c = captured as any;
const SPEC = c.specification.body;
const R = '/api/v1/resources';
const reads = { [`GET ${R}/cell/availability`]: ok(c.availability.body), [`GET ${R}/compositions/runs`]: ok(c.runs.body),
  [`GET ${R}/specifications`]: ok(c.specifications_after.body), [`POST ${R}/cell/propose`]: ok(c.proposed_stated.body) };
const propose = () => {
  fireEvent.change(screen.getByLabelText('Objective'), { target: { value: c.objective } });
  fireEvent.change(screen.getByLabelText('Required capabilities'), { target: { value: c.first_suggestion } });
  fireEvent.click(screen.getByRole('button', { name: 'Propose a set' }));
};

describe('G168 the instrument cell says what does not hold, beside what does', () => {
  afterEach(() => { vi.unstubAllGlobals(); });

  it('G168 a wrong declaration, needs not declared and a requirement nothing covers are each said', async () => {
    const sel = c.proposed_stated.body.selection;
    const one = sel.selected[0];
    serve({ ...reads, [`GET ${R}/cell/availability`]: ok({ ...c.availability.body, declaration_defects: [{ id: 'made_up', basis: 'made-up: its address is not served' }] }),
      [`GET ${R}/compositions/runs`]: UNREAD,
      [`POST ${R}/cell/propose`]: ok({ ...c.proposed_stated.body, selection: { ...sel, uncovered: ['made-up requirement'], uncovered_basis: 'made-up basis',
        selected: [{ ...one, availability: { ...one.availability, needs_state: 'not_declared', needs_per_run: ['made-up engine'], endpoint_state: 'not_served', endpoint_basis: 'made-up: no such route' } }] } }) });
    render(<InstrumentCellPanel />);
    await waitFor(() => expect(screen.getByTestId('cell-declaration-defects').textContent).toBe('made_up — made-up: its address is not served'));
    await waitFor(() => expect(screen.getByTestId('cell-runs-error').textContent).toContain(WHY));
    expect(screen.queryByText('No recorded run is listed, so there is nothing to check yet.')).toBeNull();
    propose();
    await waitFor(() => expect(screen.getByTestId('cell-needs-not-declared').textContent).toContain('Its needs are not declared'));
    await waitFor(() => expect(screen.getByTestId('cell-needs-per-run').textContent).toBe('Runs nothing unless configured: made-up engine.'));
    await waitFor(() => expect(screen.getByTestId('cell-endpoint-defect').textContent).toContain('Its declaration is wrong: made-up: no such route.'));
    await waitFor(() => expect(screen.getByTestId('cell-uncovered').textContent).toBe('Not covered by anything: made-up requirement. made-up basis'));
  });

  it('G168 a kept specification says what is available now and that running it again is no reproduction', async () => {
    serve({ ...reads, [`GET ${R}/specifications/${SPEC.id}`]: ok({ ...SPEC, availability_now: [{ ...SPEC.availability_now[0], available: false, because: 'made-up: its module is missing' }] }) });
    render(<InstrumentCellPanel />);
    fireEvent.click(await screen.findByRole('button', { name: SPEC.id }));
    await waitFor(() => expect(screen.getByTestId('cell-spec-now').textContent).toBe(`${SPEC.availability_now[0].id}: NOT available now. made-up: its module is missing`));
    await waitFor(() => expect(screen.getByTestId('spec-replay-not-reproduction').textContent).toBe(`Not a reproduction: ${SPEC.replay.reproduction_basis}`));
    await waitFor(() => expect(screen.getByTestId('cell-spec-versions').textContent).toContain(`${SPEC.version} = ${SPEC.id}`));
  });

  it('G168 a run from a specification lists what was not attempted, what was not proposed and what was down, and a refused check says why', async () => {
    const run = { run_id: 'run-g168', name: 'made-up run', created_at: '2026-12-01', real_resources: [], specification: { specification_id: SPEC.id, specification_digest: SPEC.digest,
      version: 1, proposed: ['a', 'b'], executed: [{ resource: 'a', outcome: 'composed' }], not_attempted: [{ resource: 'b', why: 'made-up why', basis: 'made-up basis' }],
      not_in_specification: [{ resource: 'z', outcome: 'composed' }], unavailable_at_run: [{ id: 'b', because: 'made-up: it was down' }] } };
    const verdict = { run_id: run.run_id, counts: { met: 0, unmet: 0, not_assessed: 1 }, all_met: false, all_met_basis: 'made-up', criteria: [], attempted: ['a'], not_attempted: ['b'],
      criteria_source_basis: 'made-up: the criteria kept with its specification', stand_ins: [{ resource: 'a', label: 'made-up: a stand-in ran for a' }] };
    let checks = 0;
    serve({ ...reads, [`GET ${R}/compositions/runs`]: ok({ ...c.runs.body, runs: [run] }), [`POST ${R}/cell/verify`]: () => (checks++ ? ok(verdict) : UNREAD) } as any);
    render(<InstrumentCellPanel />);
    await screen.findByText(/run-g168/);
    fireEvent.change(await screen.findByLabelText('Run to check'), { target: { value: run.run_id } });
    await waitFor(() => expect(screen.getByTestId('cell-not-attempted').textContent).toBe('Not attempted: b (made-up why). made-up basis'));
    await waitFor(() => expect(screen.getByTestId('cell-not-in-specification').textContent).toBe('Executed and NOT in the specification: z [composed].'));
    await waitFor(() => expect(screen.getByTestId('cell-unavailable-at-run').textContent).toBe('Unavailable when the run started: b. made-up: it was down'));
    await waitFor(() => expect(screen.getByTestId('cell-proposed-vs-executed').textContent).toContain('Proposed: a, b.'));
    fireEvent.click(screen.getByText('Check it against the criteria kept with its specification'));
    await waitFor(() => expect(screen.getByTestId('cell-verify-error').textContent).toContain(WHY));
    fireEvent.click(screen.getByText('Check it against the criteria kept with its specification'));
    await waitFor(() => expect(screen.getByTestId('cell-stand-in').textContent).toBe('made-up: a stand-in ran for a'));
    await waitFor(() => expect(screen.getByTestId('cell-attempted').textContent).toContain('Attempted: a. Not attempted: b.'));
    await waitFor(() => expect(screen.getByTestId('cell-criteria-source').textContent).toContain('made-up: the criteria kept with its specification'));
  });

  it('G168 a kept specification that could not be opened says why', async () => {
    //  one part of the captured answer is varied here, with a made-up value
    serve({ ...reads, [`GET ${R}/specifications/${SPEC.id}`]: UNREAD });
    render(<InstrumentCellPanel />);
    fireEvent.click(await screen.findByRole('button', { name: SPEC.id }));
    await waitFor(() => expect(screen.getByTestId('cell-spec-error').textContent).toContain(WHY));
  });
});
