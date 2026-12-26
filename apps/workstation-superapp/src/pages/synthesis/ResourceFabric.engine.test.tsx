// W1771 (merged round M39; FU-399 parts 114 and 115; P2.40 and P2.41) - three of the fabric page's legs that only
// source scans held:
// - THE ENGINE CLAIM (ledger v17 R4.2, test_t1_r42's scan): a resource whose handler runs no engine says so on its card
//   ("narrative only — no engine run", the route's own basis as its tooltip), and a facility run says nothing of the kind;
// - THE RUN ROW (R4.1, test_t1_r41's scan): a stored run whose genome engine ran on defaults and encoded nothing says
//   "ran · defaults, not encoded" in amber, and the twin's row says it is narrative with no engine;
//   both from the resources routes' own answers on a fresh store (ResourceFabric.engine.fixture.json, captured by
//   w1761_capture.py: the resource list, and one made-up composition of the genome and the twin, run on the floor);
// - THE HOLD (test_w756_fu1114's scan): while the work budget holds, the simulation says why its admission is held, in
//   the budget's own words (ResourceFabric.held.fixture.json, captured by w1761_capture_held.py, a test that switched the
//   budget on through monkeypatch in its own process).
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import React from 'react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';

import fx from './ResourceFabric.engine.fixture.json';
import held from './ResourceFabric.held.fixture.json';
import { ResourceFabric } from './ResourceFabric';

function serve(simulate?: unknown) {
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
    const reply = (status: number, body: unknown) => ({ ok: status < 400, status, json: async () => body });
    if (url === '/api/v1/resources/compose/simulate' && init?.method === 'POST' && simulate) return reply(200, simulate);
    if (url === '/api/v1/resources/compositions') return reply(200, fx.compositions);
    if (url.startsWith('/api/v1/resources/compositions/runs')) return reply(200, fx.runs);
    if (url.startsWith('/api/v1/resources?')) return reply(200, fx.resources);
    if (url === '/api/v1/resources/cell/availability') return reply(200, fx.cell_availability);
    if (url === '/api/v1/resources/specifications') return reply(200, fx.specifications);
    return reply(404, { detail: `not served in this test: ${url}` });
  }));
}

const mount = () => render(<MemoryRouter><ResourceFabric /></MemoryRouter>);
const resource = (id: string) => (fx.resources.resources as any[]).find(r => r.id === id);
async function card(id: string) {
  const r = resource(id);
  const el = (await screen.findAllByText(r.name)).map(e => e.closest('button')).find(Boolean) as HTMLElement;
  return el;
}

describe('ResourceFabric, the engine claim, a stored run row and the work budget\'s hold, rendered', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('a resource whose fabric runs no engine says so on its card, with the route\'s basis; a facility run does not', async () => {
    const twin = resource('digital_twin');
    const genome = resource('genome');
    expect([twin.fabric_runs_engine, twin.fabric_handler_kind, genome.fabric_runs_engine]).toEqual([false, 'narrative', true]);
    serve();
    mount();
    const t = await card('digital_twin');
    const chip = within(t).getByTestId('resource-not-run');
    expect(chip.textContent).toBe('narrative only — no engine run');
    expect(chip.getAttribute('title')).toBe(twin.fabric_runs_basis);
    expect(within(await card('genome')).queryByTestId('resource-not-run')).toBeNull();
    //  every card that says no engine runs is one the route says runs none
    const said = screen.getAllByTestId('resource-not-run').length;
    expect(said).toBe((fx.resources.resources as any[]).filter(r => r.fabric_runs_engine === false).length);
    // W1976 (F06) - a spawner resource says it establishes an entity through Genesis, not a composition
    await waitFor(() => expect(screen.getAllByTestId('resource-spawner')[0].textContent).toBe('establishes an entity — use Genesis, not a composition'));
  });

  it('a stored run row says the genome ran on defaults and encoded nothing, and the twin ran no engine', async () => {
    const run = (fx.runs.runs as any[])[0];
    const g = run.real_resources.find((x: any) => x.resource === 'genome');
    const tw = run.real_resources.find((x: any) => x.resource === 'digital_twin');
    expect([g.outcome, g.encoded, tw.outcome]).toEqual(['produced', false, 'narrated']);   // the state of this answer
    serve();
    mount();
    fireEvent.click(await screen.findByRole('button', { name: 'Run history' }));
    //  the row's id is built from the resource the run row names (history-outcome-<resource>), read from the answer
    const gRow = await screen.findByTestId(`history-outcome-${g.resource}`);
    expect(gRow.textContent).toBe('genome (ran · defaults, not encoded)');
    //  CHANGED ON PURPOSE (G144): the page draws the semantic name, so the test reads it
    expect(gRow.className).toContain('text-warn');
    expect(gRow.getAttribute('title')).toBe(g.outcome_phrase);
    expect(screen.getByTestId(`history-outcome-${tw.resource}`).textContent).toBe('digital_twin (narrative, no engine)');
    // W1976 (F06) - the run says what it ran without
    await waitFor(() => expect(screen.getByTestId('fabric-history-needs-unmet').textContent).toBe('run without what it needs: genome'));
  });

  it('while the work budget holds, the simulation says the platform\'s budget holds the org cascade, in its own words', async () => {
    const cap = (held.simulate as any).model.organism_capacity;
    expect(cap.work_budget.holds).toBe(true);     // the state this answer is in
    serve(held.simulate);
    mount();
    fireEvent.click(await card(held.request.resource_ids[0]));
    fireEvent.click(screen.getByRole('button', { name: /Model before commit/ }));
    await waitFor(() => expect(screen.getByTestId('fabric-work-budget-reason').textContent).toBe(
      ` · the platform's work budget; in this composition it holds only the org cascade: ${cap.work_budget.basis}`));
  });
});
