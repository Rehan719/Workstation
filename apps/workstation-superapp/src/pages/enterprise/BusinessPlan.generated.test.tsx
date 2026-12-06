// W1976f (F06, part 6) - the platform's Business Plan generated on the deterministic floor, and an objective delivered
// through its decision tree, rendered against the plan routes' own answers on a fresh store with no model installed
// (BusinessPlan.generated.fixture.json, captured by w1976f_plan_capture.py: the plan and its cadence on opening;
// Generate with the Chief, which writes nothing on the floor and says why; the plan read again; one made-up objective
// added and its tree orchestrated). The note after Generate is the route's reason (W471, W671); the fields left
// pending the owned model are named (W471); the owner's edit opens on the page's own button (W471); the tree says what
// composed its nodes (W490). Each action is the page's own button.
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { provenanceMapBadge, provenanceMapFromTrace } from '../../lib/api';
import captured from './BusinessPlan.generated.fixture.json';
import { BusinessPlan } from './BusinessPlan';

type Answer = { status: number; body: any; request?: any };
const c = captured as unknown as Record<string, Answer>;
const PLAN = '/api/v1/business-plan?scope=workstation';
const CAD = '/api/v1/organism/cadence?scope=workstation';

function serve(start: Answer) {
  const sent: { url: string; body: unknown }[] = [];
  let plan = start;
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
    const method = String(init?.method ?? 'GET').toUpperCase();
    let a: Answer | undefined;
    if (method === 'POST') {
      sent.push({ url, body: init?.body ? JSON.parse(String(init.body)) : undefined });
      if (url === '/api/v1/business-plan/generate') { a = c.generated; plan = c.plan_generated; }
      else if (url.endsWith('/orchestrate')) { a = c.orchestrated; plan = c.plan_after; }
    } else if (url === PLAN) a = plan;
    else if (url === CAD) a = c.cadence;
    a = a ?? { status: 404, body: { detail: `not served in this test: ${method} ${url}` } };
    const got = a;
    return { ok: got.status < 400, status: got.status, statusText: '', json: async () => got.body };
  }));
  return sent;
}
const mount = () => render(<MemoryRouter><BusinessPlan /></MemoryRouter>);

describe('BusinessPlan: generated on the floor, and an objective delivered through its tree (captured)', () => {
  afterEach(() => { vi.unstubAllGlobals(); });

  it('Generate says why nothing was written, names the fields pending the owned model, and the owner\'s edit opens', async () => {
    const sent = serve(c.plan);
    mount();
    fireEvent.click(await screen.findByRole('button', { name: /Chief: AI-Generate/ }));
    await waitFor(() => expect(screen.getByTestId('plan-generate-note').textContent).toBe(c.generated.body.reason));
    const pending = c.plan_generated.body.provenance.body_pending as string[];
    await waitFor(() => expect(screen.getAllByTestId('plan-pending').length).toBeGreaterThan(0));
    for (const el of screen.getAllByTestId('plan-pending')) expect(el.textContent).toBe(`pending the owned model: ${pending.join(' · ')}`);
    expect(sent[0]).toEqual({ url: '/api/v1/business-plan/generate', body: c.generated.request });
    fireEvent.click(screen.getByRole('button', { name: /Owner: edit/ }));
    await waitFor(() => expect(screen.getByTestId('plan-owner-edit').textContent).toContain('Owner edit — set or clear the opening and strategic layers'));
  });

  it('an objective delivered through its tree says what composed the tree\'s nodes', async () => {
    serve(c.plan_after);
    mount();
    fireEvent.click(await screen.findByRole('button', { name: /Chief: deliver via tree/ }));
    const tree = c.orchestrated.body.tree;
    const b = provenanceMapBadge(provenanceMapFromTrace(tree.nodes), tree.any_external);
    await waitFor(() => expect(screen.getByTestId('plan-tree-provenance').textContent).toBe(b.label));
    expect(screen.getByTestId('plan-tree-provenance').getAttribute('title')).toBe(b.title);
  });
});
