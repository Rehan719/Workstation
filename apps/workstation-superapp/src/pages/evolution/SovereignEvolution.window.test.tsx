// W1771 (merged round M39; FU-399 part 115, P2.41; FU-1136's leg) - the cycle page's Host CPU metric says the window its
// figure was sampled over. Until now only a source scan held it (test_w756_fu1136); here the metric a person reads after
// running a cycle is drawn from the cycle route's own answer (SovereignEvolution.fixture.json, captured by
// w992_capture.py), as SovereignEvolution.test.tsx mounts it.
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from './SovereignEvolution.fixture.json';
import { SovereignEvolution } from './SovereignEvolution';

const ROADMAP = '/api/v1/sovereign-evolution/roadmap';
const HEARTBEAT = '/api/v1/heartbeat/status';
const CYCLE = '/api/v1/sovereign-evolution/cycle';

function serve(cycle: unknown) {
  const base: Record<string, unknown> = { [ROADMAP]: captured.roadmap_none, [HEARTBEAT]: captured.heartbeat, [CYCLE]: cycle };
  vi.stubGlobal('fetch', vi.fn(async (url: string) => {
    const ok = url in base;
    return { ok, status: ok ? 200 : 404, statusText: '', json: async () => (ok ? base[url] : { detail: `not served: ${url}` }) };
  }));
}

const metric = (label: string) => screen.getAllByText(label).map(e => e.parentElement!).find(p => p.title !== undefined);

describe('SovereignEvolution, the Host CPU metric and its sampling window, rendered', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('after a cycle, the Host CPU metric is the cycle\'s figure over the window the cycle sampled', async () => {
    const res = (captured.cycle.introspection as any).resources;
    expect(typeof res.cpu_window_seconds).toBe('number');     // the state this answer is in
    serve(captured.cycle);
    render(<SovereignEvolution />);
    await screen.findByTestId('evolution-no-cycle');
    fireEvent.click(screen.getByRole('button', { name: /Run a Curation Cycle Now/ }));
    await waitFor(() => expect(screen.getByText(`${res.cpu_percent}% over ${res.cpu_window_seconds} s`)).toBeTruthy());
    expect(metric('Host CPU')!.textContent).toBe(`${res.cpu_percent}% over ${res.cpu_window_seconds} sHost CPU`);
  });

  it('a cycle whose answer names no window shows the figure alone', async () => {
    const c = JSON.parse(JSON.stringify(captured.cycle));
    c.introspection.resources.cpu_window_seconds = null;
    serve(c);
    render(<SovereignEvolution />);
    await screen.findByTestId('evolution-no-cycle');
    fireEvent.click(screen.getByRole('button', { name: /Run a Curation Cycle Now/ }));
    await waitFor(() => expect(screen.getByText(`${c.introspection.resources.cpu_percent}%`)).toBeTruthy());
  });
});
