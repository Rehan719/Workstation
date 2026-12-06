// W1976g (F06, part 7) - the Organism page's work budget while entities have spent against it (W743): each busy
// entity's own share and what binds it, busiest first, how many entities were measured, and the carrying capacity
// derived from them, each with its basis printed as text, never only in a tooltip. Rendered against the organism
// routes' own answers on a fresh store (OrganismDashboard.budget.fixture.json, captured by w1976g_budget_capture.py:
// three made-up runs booked through the budget's own writer for made-up entities of two made-up owners).
import { render, screen, waitFor } from '@testing-library/react';
import axios from 'axios';
import React from 'react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from './OrganismDashboard.budget.fixture.json';
import { OrganismDashboard } from './OrganismDashboard';

type Answer = { status: number; body: any };
const answers = captured.answers as unknown as Record<string, Answer>;
const a = (url: string) => answers[url] ?? { status: 404, body: { detail: `not served in this test: ${url}` } };
const flat = (s: string | null | undefined) => (s ?? '').replace(/\s+/g, ' ').trim();

function serve() {
  vi.spyOn(axios, 'get').mockImplementation(async (url: string) => ({ status: a(url).status, data: a(url).body }) as never);
  vi.stubGlobal('fetch', vi.fn(async (url: string) => {
    const r = a(url);
    return { ok: r.status < 400, status: r.status, statusText: '', json: async () => r.body };
  }));
}

describe('the Organism page says each entity\'s work budget and the carrying capacity, with their bases (captured)', () => {
  afterEach(() => { vi.restoreAllMocks(); vi.unstubAllGlobals(); });

  it('each busy entity is listed busiest first with what binds it, the count measured and the derived capacity, each basis in text', async () => {
    serve();
    const w = answers['/api/v1/organism/status'].body.systems.work_budget;
    render(<MemoryRouter><OrganismDashboard /></MemoryRouter>);
    await waitFor(() => expect(screen.getAllByTestId('organism-entity-budget')).toHaveLength(w.by_entity.length));
    const rows = screen.getAllByTestId('organism-entity-budget').map(r => flat(r.textContent));
    w.by_entity.forEach((e: any, i: number) => {
      const own = e.levels[e.levels.length - 1];
      expect(rows[i]).toBe(flat(`${e.vsb_id}: ${own.seconds_spent}s of its derived ${own.capacity_seconds}s; least headroom on its chain ${e.least_headroom_seconds}s (bound by ${e.bound_by.join(', ')})`));
    });
    expect(w.by_entity.map((e: any) => e.vsb_id)).toEqual(['vsb-w1976g-made-up-1', 'vsb-w1976g-made-up-3', 'vsb-w1976g-made-up-2']);
    expect(flat(screen.getByTestId('organism-entities-measured').textContent)).toBe(
      flat(`The busiest ${w.by_entity.length} of ${w.entities.entities_measured} entities measured this window. ${w.entities.basis}`));
    expect(flat(screen.getByTestId('organism-carrying-capacity').textContent)).toBe(
      flat(`Carrying capacity: ${w.carrying_capacity.entities} entities — ${w.carrying_capacity.basis}`));
    expect(screen.getByTestId('organism-work-budget').querySelector('[title]')).toBeNull();
  });
});
