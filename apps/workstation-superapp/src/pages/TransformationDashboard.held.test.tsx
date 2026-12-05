// W1770 (merged round M39; FU-1901, P5.22) - the Transformation page's Next line while the next item is HELD.
//
// An item is held while the item its hold names is open (W1200): it closes only on that one, so the next item is where a
// round works and not what a round can close. The page said only "Next: <slot> <title>". This mounts the real page with
// the plan route's own answer as this tree holds it (TransformationDashboard.held.fixture.json, captured by
// w1761_capture.py: the next item held until another, and the first open build item a round can close), the page's
// other reads answered from TransformationDashboard.fixture.json (w987_capture.py). Every slot, title, hold and count
// is read from the answer; none is typed here.
import { render, screen, waitFor } from '@testing-library/react';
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

const riders = (n: number) => (n ? `${n} follow-up${n === 1 ? '' : 's'} ride it` : 'no follow-ups ride it');

describe('TransformationDashboard, the Next line while the next item is held', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('says the next item is HELD UNTIL the item its hold names, and names the first item a round can close', async () => {
    const plan = held.followups.plan;
    //  the state this answer is in, which decides what the page draws
    expect(plan.next.held).toBe(true);
    expect(plan.next_unheld).not.toBeNull();
    serve(held.followups);
    render(<TransformationDashboard />);
    await waitFor(() => expect(screen.getByTestId('plan-next').textContent).toBe(
      `Next: ${plan.next.slot} ${plan.next.title} — HELD UNTIL ${plan.next.held_until}`));
    const nu = plan.next_unheld!;
    expect(screen.getByTestId('plan-next-unheld').textContent).toBe(
      `The first open build item a round can close: ${nu.slot} ${nu.title} — ${riders(nu.followups)}`);
    // W1976 (F06) - no completion is projected while the backlog is not shrinking, in the plan's own words
    await waitFor(() => expect(screen.getByTestId('plan-pace-not-assessable').textContent).toMatch(/^No projection: the backlog is not shrinking/));
  });

  it('with another first unheld item in the answer, the page names that one: nothing is typed', async () => {
    const f = JSON.parse(JSON.stringify(held.followups));
    const other = f.plan.open_items.find((o: { slot: string }) => o.slot !== f.plan.next_unheld.slot && o.slot !== f.plan.next.slot)
      ?? { ...f.plan.next_unheld, slot: 'P9.99', title: 'A MADE-UP ITEM', followups: 3 };
    f.plan.next_unheld = { ...other, held: false, followups: 3 };
    serve(f);
    render(<TransformationDashboard />);
    await waitFor(() => expect(screen.getByTestId('plan-next-unheld').textContent).toBe(
      `The first open build item a round can close: ${other.slot} ${other.title} — 3 follow-ups ride it`));
    expect(screen.getByTestId('plan-next-unheld').textContent).not.toContain(held.followups.plan.next_unheld!.slot);
  });

  it('every open build item held: the page says so, and names none', async () => {
    const f = JSON.parse(JSON.stringify(held.followups));
    f.plan.next_unheld = null;
    serve(f);
    render(<TransformationDashboard />);
    await waitFor(() => expect(screen.getByTestId('plan-next-unheld').textContent).toBe(
      'The first open build item a round can close: none - every open build item is held.'));
  });

  it('a next item that is not held is said as before, with no hold and no second line', async () => {
    const f = JSON.parse(JSON.stringify(held.followups));
    f.plan.next = { ...f.plan.next, held: false };
    serve(f);
    render(<TransformationDashboard />);
    await waitFor(() => expect(screen.getByTestId('plan-next').textContent).toBe(
      `Next: ${f.plan.next.slot} ${f.plan.next.title} — ${riders(f.plan.next.followups)}`));
    expect(screen.queryByTestId('plan-next-unheld')).toBeNull();
    expect(screen.getByTestId('plan-next').textContent).not.toContain('HELD UNTIL');
  });
});
