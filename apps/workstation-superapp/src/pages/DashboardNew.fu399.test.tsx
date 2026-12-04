// W1771 (merged round M39; FU-399 part 115, P2.41) - two of the home page's legs that only source scans held:
// - the Living Enterprises card, and the "factory of living enterprises" line, open the page that lists the entities
//   (test_w693's scan): clicked here, the router moves to /vsb-cockpit (read from the router's location);
// - the Host CPU vital carries the window its figure was sampled over (FU-1136, test_w756's scan): read here from the
//   stats route's own answer (cpu_percent over cpu_window_seconds).
// The page is mounted against its routes' own answers on a fresh store (DashboardNew.fixture.json, captured by
// w984_capture.py), as DashboardNew.test.tsx mounts it.
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import axios from 'axios';
import React from 'react';
import { MemoryRouter, useLocation } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from './DashboardNew.fixture.json';
import { DashboardNew } from './DashboardNew';

function serve() {
  const base: Record<string, unknown> = {
    '/api/v1/projects/': captured.projects_empty, '/api/v1/projects/stats/summary': captured.stats,
    '/api/v1/heartbeat/status': captured.heartbeat, '/api/v1/organism/status': captured.organism,
  };
  vi.spyOn(axios, 'get').mockImplementation(async (url: string) => {
    if (!(url in base)) throw Object.assign(new Error('not served in this test'), { isAxiosError: true, response: { status: 404, data: {} } });
    return { status: 200, data: base[url] } as never;
  });
  vi.stubGlobal('fetch', vi.fn(async () => ({ ok: false, status: 404, statusText: '', json: async () => ({}) })));
}

//  where the router is, said as text (the page's own navigate() moves it; no route table is declared here)
function Where() {
  return <p>the router is at {useLocation().pathname}</p>;
}

function mount() {
  return render(
    <MemoryRouter initialEntries={['/']}>
      <DashboardNew />
      <Where />
    </MemoryRouter>,
  );
}

describe('DashboardNew, the Living Enterprises target and the host CPU window, rendered', () => {
  afterEach(() => {
    vi.restoreAllMocks();
    vi.unstubAllGlobals();
  });

  it('the Living Enterprises card opens the page that lists the entities', async () => {
    serve();
    mount();
    const card = await screen.findByText('Living Enterprises');
    expect(screen.getByText('the router is at /')).toBeTruthy();
    fireEvent.click(card.closest('button') ?? card);
    await waitFor(() => expect(screen.getByText('the router is at /vsb-cockpit')).toBeTruthy());
  });

  it('the factory-of-living-enterprises line opens the same page', async () => {
    serve();
    mount();
    const line = await screen.findByText('A factory of living enterprises');
    fireEvent.click(line.closest('button') ?? line);
    await waitFor(() => expect(screen.getByText('the router is at /vsb-cockpit')).toBeTruthy());
  });

  it('the Host CPU vital says the window its figure was sampled over, from the stats route\'s answer', async () => {
    const s = captured.stats;
    expect(typeof s.cpu_percent).toBe('number');
    expect(typeof s.cpu_window_seconds).toBe('number');     // the state this answer is in
    serve();
    mount();
    await waitFor(() => expect(screen.getByText(`${s.cpu_percent.toFixed(1)}% over ${s.cpu_window_seconds} s`)).toBeTruthy());
    const label = screen.getByText('Host CPU');
    expect(label.parentElement?.textContent).toBe(`Host CPU${s.cpu_percent.toFixed(1)}% over ${s.cpu_window_seconds} s`);
  });
});
