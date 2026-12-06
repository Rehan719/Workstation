// W1976f (F06, part 6) - the Resource Fabric's run history and its compose preview, rendered against the resources
// routes' own answers on a fresh store on the native floor (ResourceFabric.spec.fixture.json, captured by
// w1976f_fabric_capture.py): a made-up objective's proposal kept, composed and run from that kept proposal, and run
// again with the constitutional pre-gate made to halt in the capture's own process, which the fabric records as
// refused (W766); a preview of the engine whose branch the capture took away, named as one the fabric will not run;
// and, with the availability check made to fail in the capture's process, a preview that says it did not check and a
// resource list whose every card says its engine run was not checked (W641). The page's own buttons ask each.
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import React from 'react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';

import fx from './ResourceFabric.spec.fixture.json';
import { ResourceFabric } from './ResourceFabric';

const c = fx as unknown as Record<string, any>;

function serve(o: { simulate?: any; resources?: any } = {}) {
  const asked: unknown[] = [];
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
    const reply = (status: number, body: unknown) => ({ ok: status < 400, status, json: async () => body });
    if (url === '/api/v1/resources/compose/simulate' && init?.method === 'POST' && o.simulate) {
      asked.push(JSON.parse(String(init.body)));
      return reply(200, o.simulate.body);
    }
    if (url === '/api/v1/resources/compositions') return reply(200, c.compositions);
    if (url.startsWith('/api/v1/resources/compositions/runs')) return reply(200, c.runs);
    if (url.startsWith('/api/v1/resources?')) return reply(200, o.resources ?? c.resources);
    if (url === '/api/v1/resources/cell/availability') return reply(200, c.cell_availability);
    if (url === '/api/v1/resources/specifications') return reply(200, c.specifications);
    return reply(404, { detail: `not served in this test: ${url}` });
  }));
  return asked;
}

const mount = () => render(<MemoryRouter><ResourceFabric /></MemoryRouter>);
async function card(resources: any, id: string) {
  const r = (resources.resources as any[]).find(x => x.id === id);
  return (await screen.findAllByText(r.name)).map(e => e.closest('button')).find(Boolean) as HTMLElement;
}

describe('ResourceFabric: runs from a kept proposal, a refused run, and what the preview did not run or check (captured)', () => {
  afterEach(() => { vi.unstubAllGlobals(); });

  it('the run history marks the run from a kept proposal and the run refused before anything ran', async () => {
    const spec = c.specifications.specifications?.[0] ?? c.specifications.items?.[0];
    const fromSpec = (c.runs.runs as any[]).find(h => !h.refused);
    const refused = (c.runs.runs as any[]).find(h => h.refused);
    expect([fromSpec.specification.specification_id, refused.specification.specification_id]).toEqual([spec.id, spec.id]);
    serve();
    mount();
    fireEvent.click(await screen.findByRole('button', { name: 'Run history' }));
    await waitFor(() => expect(screen.getAllByTestId('fabric-history-from-spec')).toHaveLength(2));
    for (const el of screen.getAllByTestId('fabric-history-from-spec')) expect(el.textContent).toBe(`from kept proposal ${spec.id}`);
    const chip = await screen.findByTestId('fabric-history-refused');
    expect(chip.textContent).toBe('refused before anything ran');
    expect(chip.getAttribute('title')).toBe(refused.refused_reason);
    expect(screen.getAllByTestId('fabric-history-refused')).toHaveLength(1);
  });

  it('a preview names the engine the fabric will not run, with its reason', async () => {
    const sim = c.simulate_not_run;
    const asked = serve({ simulate: sim });
    mount();
    fireEvent.click(await card(c.resources, c.engine));
    fireEvent.click(screen.getByRole('button', { name: /Model before commit/ }));
    const e = sim.body.model.engines_not_run_by_fabric[0];
    await waitFor(() => expect(screen.getByTestId('engines-not-run').textContent).toBe(
      `Engine not run by the fabric:${e.name} — ${e.reason}`));
    expect(screen.queryByTestId('engines-not-run-unchecked')).toBeNull();
    expect((asked[0] as { resource_ids: string[] }).resource_ids).toEqual(sim.request.resource_ids);
  });

  it('with the check failed, the preview says it did not check, and every card says its engine run was not checked', async () => {
    const sim = c.simulate_unchecked;
    serve({ simulate: sim, resources: c.resources_unchecked });
    mount();
    const eng = await card(c.resources_unchecked, c.engine);
    const r = (c.resources_unchecked.resources as any[]).find(x => x.id === c.engine);
    await waitFor(() => expect(within(eng).getByTestId('resource-run-unchecked').textContent).toBe('engine run not checked'));
    expect(within(eng).getByTestId('resource-run-unchecked').getAttribute('title')).toBe(r.fabric_runs_basis);
    expect(screen.getAllByTestId('resource-run-unchecked')).toHaveLength(c.resources_unchecked.resources.length);
    fireEvent.click(eng);
    fireEvent.click(screen.getByRole('button', { name: /Model before commit/ }));
    await waitFor(() => expect(screen.getByTestId('engines-not-run-unchecked').textContent).toBe(sim.body.model.engines_not_run_basis));
    expect(screen.queryByTestId('engines-not-run')).toBeNull();
  });
});
