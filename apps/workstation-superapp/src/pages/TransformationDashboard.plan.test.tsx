// W1976e (F06, part 5) - the Transformation page's plan block in two states the register in this tree is never in,
// rendered against the plan route's own answer (TransformationDashboard.held.fixture.json, captured by
// w1761_capture.py) with the page's other reads answered from TransformationDashboard.fixture.json (w987_capture.py).
// Each state is the captured answer EDITED here, and said where it is: the route reads the repository's own register,
// which a fresh store cannot break, and the register in this tree has no row riding no open item. What is asserted is
// the page's own words around the answer's values.
import { render, screen, waitFor, within } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from './TransformationDashboard.fixture.json';
import held from './TransformationDashboard.held.fixture.json';
import { TransformationDashboard } from './TransformationDashboard';

type Reply = { status: number; body: unknown };
const ok = (body: unknown): Reply => ({ status: 200, body });

function serve(followups: unknown) {
  const base: Record<string, Reply> = {
    '/api/v1/transformation': ok(captured.picture), '/api/v1/transformation/orchestrate/runs': ok(captured.runs),
    '/api/v1/plan/followups': ok(followups),
  };
  vi.stubGlobal('fetch', vi.fn(async (url: string) => {
    const r = base[url] ?? { status: 404, body: { detail: `not served in this test: ${url}` } };
    return { ok: r.status < 400, status: r.status, statusText: '', json: async () => r.body };
  }));
}
const copy = <T,>(x: T): T => JSON.parse(JSON.stringify(x));

describe('TransformationDashboard, the plan block when the plan cannot be read and when a row rides no item', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('a plan that could not be read says nothing here is next or done, and names no next item', async () => {
    //  edited here: the captured answer with the plan marked unreadable, as the route marks a plan it found no items in
    const f = copy(held.followups);
    f.plan.readable = false;
    serve(f);
    render(<TransformationDashboard />);
    await waitFor(() => expect(screen.getByTestId('plan-unreadable').textContent?.trim()).toBe(
      'The delivery plan could not be read — no items were found in it, so nothing here says what is next or done.'));
    expect(within(screen.getByTestId('plan-now')).queryByTestId('plan-next')).toBeNull();
  });

  it('a row riding no open plan item is listed as unscheduled, with its slot, never under an item', async () => {
    //  edited here: the captured answer with its first scheduled row moved (taken from its item) to the unscheduled list
    const f = copy(held.followups);
    const row = f.schedule[0].items.shift()!;
    (f as { unscheduled: unknown[] }).unscheduled = [row];
    serve(f);
    render(<TransformationDashboard />);
    await waitFor(() => expect(screen.getByTestId('plan-unscheduled')).toBeTruthy());
    const box = screen.getByTestId('plan-unscheduled');
    expect(box.firstElementChild?.textContent).toBe('Unscheduled — riding no open plan item; each needs a slot');
    expect(box.children[1].textContent).toBe(`${row.id} · slot ${row.slot} ${row.title}`);
    //  W1976e review - and it is drawn there only, under no item
    expect(document.body.textContent!.split(row.id).length - 1).toBe(1);
  });
});
