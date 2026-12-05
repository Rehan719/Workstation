// W1771 (merged round M39; FU-399 parts 114 and 115; P2.40 and P2.41) - two of the Deliverables page's legs that only
// source scans held:
// - the Living-QMS chip and its tooltips (on the list row and on the open deliverable), drawn through qmsChip() from the
//   deliverable's own quality record (test_w449's scan): here from the deliverables routes' own answers on a fresh store
//   (Deliverables.fixture.json, captured by w989_capture.py: a made-up brief on the deterministic floor, so the gate is
//   "not assessable" and the chip says so, with the route's own basis as its tooltip);
// - while the work budget holds, the homeostasis chip says why admission is held at 1, in the budget's own words
//   (test_w756_fu1114's scan): here from a deliverable produced while the budget held (Deliverables.held.fixture.json,
//   captured by w1761_capture_held.py, a test that switched the budget on through monkeypatch in its own process).
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from './Deliverables.fixture.json';
import held from './Deliverables.held.fixture.json';
import { Deliverables } from './Deliverables';
import { qmsChip } from '../lib/api';

type Fx = typeof captured | typeof held;

function serve(fx: Fx) {
  const one = fx.one as any;
  const base: Record<string, unknown> = {
    '/api/v1/deliverables': fx.list, '/api/v1/deliverables/types': fx.types,
    '/api/v1/deliverables/output-formats': fx.formats, [`/api/v1/deliverables/${one.id}`]: one,
  };
  vi.stubGlobal('fetch', vi.fn(async (url: string) => {
    const ok = url in base;
    return { ok, status: ok ? 200 : 404, statusText: '', json: async () => (ok ? base[url] : { detail: `not served: ${url}` }) };
  }));
}

async function open(fx: Fx) {
  const one = fx.one as any;
  fireEvent.click(await screen.findByRole('button', { name: new RegExp(one.title) }));
  await screen.findByText(`${one.type} · v${one.versions.length}`);
}

describe('Deliverables, the QMS chip and the work budget\'s hold, rendered', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('the list row\'s QMS mark and the open deliverable\'s Living-QMS chip say the gate\'s verdict and its basis', async () => {
    const q = captured.one.quality_assurance.quality as any;
    const row = captured.list.deliverables[0] as any;
    expect(q.qms_gate_passed).toBeNull();       // the state this answer is in: floor-served, not assessable
    serve(captured);
    render(<Deliverables />);
    const rc = qmsChip({ qms_gate_passed: row.qms_gate_passed, stub_found: row.stub_found,
                         stub_marker_found: row.stub_marker_found, substantive_length: row.substantive_length } as any)!;
    const mark = await screen.findByText('● QMS structure');
    expect(mark.getAttribute('title')).toBe(`Living-QMS structure gate: ${rc.verdict} — ${rc.title}`);
    await open(captured);
    const c = qmsChip(q, 'Living-QMS gate:')!;
    expect(c.verdict).toBe('not assessable');
    const chip = screen.getByText(c.label);
    expect(chip.getAttribute('title')!.startsWith(`${q.qms_basis}\n§10 Solution-Quality Bar — `)).toBe(true);
    expect(chip.getAttribute('title')).toContain(`§10 Solution-Quality Bar — ${q.bar_measured.summary}`);
    expect(screen.queryByText(/structure pass/)).toBeNull();
  });

  //  W1976 part 3 (test_t2_a_stub_finding_stands_when_the_coverage_gate_cannot_run's scan). THE FIXTURE IS EDITED in this
  //  test: the captured list row's stub_marker_found is set true (no capture holds a floor-served row whose stub marker was
  //  found). Its gate is still the captured one (not assessable), and the row says the page's own words for the finding
  //  beside its QMS mark: the finding stands though the coverage gate cannot run.
  it('a row whose gate cannot run still says a stub marker it found, beside its QMS mark', async () => {
    const fx = JSON.parse(JSON.stringify(captured));
    fx.list.deliverables[0].stub_marker_found = true;
    expect(fx.list.deliverables[0].qms_gate_passed).toBeNull();
    serve(fx);
    render(<Deliverables />);
    await waitFor(() => expect(screen.getByTestId('deliv-row-stub-flag').textContent).toBe('stub marker found'));
    expect(screen.getByText('● QMS structure').getAttribute('title')).toContain('not assessable');
  });

  it('while the work budget holds, the open deliverable says it was held at 1, in the budget\'s own words', async () => {
    const wb = (held.one as any).homeostasis.work_budget;
    expect(wb.holds).toBe(true);      // the state this answer is in
    serve(held);
    render(<Deliverables />);
    await open(held);
    await waitFor(() => expect(screen.getByTestId('deliverable-work-budget-reason').textContent).toBe(
      ` · held at 1 by the work budget: ${wb.basis}`));
  });

  it('a deliverable produced while the budget did not hold says no hold', async () => {
    serve(captured);
    render(<Deliverables />);
    await open(captured);
    expect(screen.queryByTestId('deliverable-work-budget-reason')).toBeNull();
  });
});
