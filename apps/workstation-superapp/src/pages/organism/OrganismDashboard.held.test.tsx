// W1771 (merged round M39; FU-399 part 115, P2.41; FU-1114's leg) - while the work budget holds, the Organism page says
// that the swarm's admission is held at 1, and why, in the budget's own words. Until now only a source scan held it
// (test_w756_fu1114). The page is mounted against its three routes' answers taken while the budget held
// (OrganismDashboard.held.fixture.json, captured by w1761_capture_held.py, a test that switched the budget on through
// monkeypatch in its own process and spent the window's capacity).
import { render, screen, waitFor } from '@testing-library/react';
import axios from 'axios';
import React from 'react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';

import held from './OrganismDashboard.held.fixture.json';
import { OrganismDashboard } from './OrganismDashboard';

function serve(homeostasis: unknown) {
  vi.spyOn(axios, 'get').mockImplementation(async (url: string) => {
    if (url.startsWith('/api/v1/organism/status')) return { status: 200, data: held.status } as never;
    if (url.startsWith('/api/v1/organism/signals')) return { status: 200, data: held.signals } as never;
    if (url.startsWith('/api/v1/native-ai/homeostasis')) return { status: 200, data: homeostasis } as never;
    return { status: 404, data: null } as never;
  });
}

const mount = () => render(<MemoryRouter><OrganismDashboard /></MemoryRouter>);

describe('OrganismDashboard, the swarm\'s admission held at 1 by the work budget, rendered', () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it('says the admission is held at 1 by the work budget, with the budget\'s own reason', async () => {
    const h = held.homeostasis as any;
    expect(h.work_budget.holds).toBe(true);     // the state this answer is in
    serve(h);
    mount();
    await waitFor(() => expect(screen.getByTestId('organism-work-budget-reason').textContent).toBe(
      ` — held at 1 by the work budget: ${h.work_budget.basis}`));
    expect(screen.getByText(String(h.max_parallel))).toBeTruthy();
  });

  it('the same answer with the budget not holding says no hold', async () => {
    const h = JSON.parse(JSON.stringify(held.homeostasis));
    h.work_budget.holds = false;
    serve(h);
    mount();
    await screen.findByText(/Max parallel agents now:/);
    expect(screen.queryByTestId('organism-work-budget-reason')).toBeNull();
  });
});
