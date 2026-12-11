// W1976g (F06, part 7) - a listing read from a store that could not be read whole says entries may be missing, on the
// page that shows it, with the route's own basis (W577, FU-298): the Swarm Intelligence hub's cascade history, the
// Resource Fabric's run history and the Native AI page's retired models. The torn answers are the routes' own on a
// fresh store whose three stores were each written torn with made-up rows (TornStores.fixture.json, captured by
// w1976g_torn_capture.py); every other read each page makes on opening is served from that page's own capture
// (SwarmIntelligence.fixture.json, w1063_capture.py; ResourceFabric.engine.fixture.json, w1761_capture.py;
// NativeAI.fixture.json, W1242c/W1048's captures).
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import axios from 'axios';
import React from 'react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';

import torn from './TornStores.fixture.json';
import swarm from '../components/organism/SwarmIntelligence.fixture.json';
import fabric from './synthesis/ResourceFabric.engine.fixture.json';
import native from './developers/NativeAI.fixture.json';
import SwarmIntelligence from '../components/organism/SwarmIntelligence';
import { ResourceFabric } from './synthesis/ResourceFabric';
import { NativeAI } from './developers/NativeAI';

type Answer = { status: number; body: any };
const t = torn as unknown as Record<string, Answer>;
const reply = (a: Answer) => ({ ok: a.status < 400, status: a.status, statusText: '', json: async () => a.body });
const notServed = (url: string): Answer => ({ status: 404, body: { detail: `not served here: ${url}` } });

describe('a listing from a store not read whole says runs or retirements may be missing (captured)', () => {
  afterEach(() => { vi.restoreAllMocks(); vi.unstubAllGlobals(); });

  it('the cascade history says runs are missing from it, with the route\'s basis', async () => {
    const VID = swarm.vsb_id;
    const GETS: Record<string, Answer> = {
      '/api/v1/swarm/runs': swarm.runs as Answer, '/api/v1/swarm/cascade/runs': t.cascade_runs,
      '/api/v1/vsb': swarm.entities as Answer, [`/api/v1/business-plan?scope=${encodeURIComponent(VID)}`]: swarm.plan as Answer,
    };
    vi.spyOn(axios, 'get').mockImplementation(async (url: string) => {
      const a = GETS[url] ?? notServed(url);
      if (a.status >= 400) throw Object.assign(new Error(`Request failed with status code ${a.status}`), { isAxiosError: true, response: { status: a.status, data: a.body } });
      return { status: a.status, data: a.body } as never;
    });
    vi.stubGlobal('fetch', vi.fn(async (url: string) => reply(notServed(url))));
    render(<SwarmIntelligence />);
    const b = t.cascade_runs.body;
    expect(b.total_is_incomplete).toBe(true);
    await waitFor(() => expect(screen.getByTestId('cascade-runs-incomplete').textContent?.trim()).toBe(
      'runs are missing from this history — it could not be read whole'));
    expect(screen.getByTestId('cascade-runs-incomplete').getAttribute('title')).toBe(b.total_basis);
    expect(screen.queryByTestId('cascade-runs-empty')).toBeNull();
  });

  it('the fabric\'s run history says runs are missing from the list, with the route\'s basis', async () => {
    vi.stubGlobal('fetch', vi.fn(async (url: string) => {
      if (url === '/api/v1/resources/compositions') return reply({ status: 200, body: fabric.compositions });
      if (url.startsWith('/api/v1/resources/compositions/runs')) return reply(t.composition_runs);
      if (url.startsWith('/api/v1/resources?')) return reply({ status: 200, body: fabric.resources });
      if (url === '/api/v1/resources/cell/availability') return reply({ status: 200, body: fabric.cell_availability });
      if (url === '/api/v1/resources/specifications') return reply({ status: 200, body: fabric.specifications });
      return reply(notServed(url));
    }));
    render(<MemoryRouter><ResourceFabric /></MemoryRouter>);
    fireEvent.click(await screen.findByRole('button', { name: 'Run history' }));
    const b = t.composition_runs.body;
    await waitFor(() => expect(screen.getByTestId('fabric-runs-incomplete').getAttribute('title')).toBe(b.listing_basis));
    expect(screen.getByTestId('fabric-runs-incomplete').textContent?.trim()).toBe(
      'the run history could not be read whole — runs are missing from this list');
  });

  it('the retired models say the record could not be read whole, with the route\'s basis', async () => {
    const answers: Record<string, Answer> = { ...(native.answers as Record<string, Answer>), '/api/v1/native-ai/lifecycle': t.lifecycle };
    vi.stubGlobal('fetch', vi.fn(async (url: string, init?: { method?: string }) =>
      reply((init?.method ?? 'GET') === 'GET' ? answers[url] ?? notServed(url) : notServed(url))));
    render(<NativeAI />);
    const b = t.lifecycle.body;
    await waitFor(() => expect(screen.getByTestId('lifecycle-retired-incomplete').getAttribute('title')).toBe(b.retired_basis));
    expect(screen.getByTestId('lifecycle-retired-incomplete').textContent?.replace(/\s+/g, ' ').trim()).toBe(
      'the retirement record could not be read whole — a model shown as active may be retired, so the retire/reinstate control below may be the wrong way round');
    expect(b.retired).toEqual([]);
  });
});
