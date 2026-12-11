// W1976g (F06, part 7) - a resource whose fabric handler runs something other than its declared endpoint says so on its
// card, before anything runs (W815: "runs X, not Y", the registration's basis as its tooltip), rendered against the
// resources route's own answer on a fresh store (ResourceFabric.engine.fixture.json, captured by
// scripts/round_tools/captures/w1761_capture.py). A card whose registration declares nothing of the kind says nothing.
import { render, screen, waitFor, within } from '@testing-library/react';
import React from 'react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';

import fx from './ResourceFabric.engine.fixture.json';
import { ResourceFabric } from './ResourceFabric';

function serve() {
  vi.stubGlobal('fetch', vi.fn(async (url: string) => {
    const reply = (status: number, body: unknown) => ({ ok: status < 400, status, json: async () => body });
    if (url === '/api/v1/resources/compositions') return reply(200, fx.compositions);
    if (url.startsWith('/api/v1/resources/compositions/runs')) return reply(200, fx.runs);
    if (url.startsWith('/api/v1/resources?')) return reply(200, fx.resources);
    if (url === '/api/v1/resources/cell/availability') return reply(200, fx.cell_availability);
    if (url === '/api/v1/resources/specifications') return reply(200, fx.specifications);
    return reply(404, { detail: `not served in this test: ${url}` });
  }));
}
const all = fx.resources.resources as any[];

describe('ResourceFabric: a card says what its handler runs when that is not its endpoint (captured)', () => {
  afterEach(() => { vi.unstubAllGlobals(); });

  it('each card whose registration runs something else says what, beside its endpoint, with the registration\'s basis', async () => {
    const drift = all.filter(r => r.runs_instead);
    expect(drift.length).toBeGreaterThanOrEqual(8);
    serve();
    render(<MemoryRouter><ResourceFabric /></MemoryRouter>);
    await waitFor(() => expect(screen.getAllByTestId('resource-runs-instead')).toHaveLength(drift.length));
    for (const r of drift) {
      const card = (await screen.findAllByText(r.name)).map(e => e.closest('button')).find(Boolean) as HTMLElement;
      const chip = within(card).getByTestId('resource-runs-instead');
      expect(chip.textContent).toBe(`runs ${r.runs_instead}, not ${r.endpoint}`);
      expect(chip.getAttribute('title')).toBe(r.runs_instead_basis);
    }
    const plain = all.find(r => !r.runs_instead)!;
    const card = (await screen.findAllByText(plain.name)).map(e => e.closest('button')).find(Boolean) as HTMLElement;
    expect(within(card).queryByTestId('resource-runs-instead')).toBeNull();
  });
});
