// W1976g (F06, part 7) - a cascade that gave its tiers the development actions an earlier cycle set says so in its
// appraisal heading: the action was given, and whether each tier acted on it is not assessed, with the run's own basis
// (W818). Rendered against what the routes answered on a fresh store with no model installed
// (SwarmIntelligence.development.fixture.json, captured by w1976g_cascade_capture.py: one made-up entity established
// through Genesis, a first cascade, a made-up development action written for each tier it appraised through the
// platform's own writer in the capture's process, and the second cascade, which gave them).
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import axios from 'axios';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from './SwarmIntelligence.development.fixture.json';
import SwarmIntelligence from './SwarmIntelligence';

type Answer = { status: number; body: any };
const c = captured as unknown as Record<string, any>;
const VID = c.vsb_id as string;
const GETS: Record<string, Answer> = {
  '/api/v1/swarm/runs': c.runs, '/api/v1/swarm/cascade/runs': c.cascade_runs, '/api/v1/vsb': c.entities,
  [`/api/v1/business-plan?scope=${encodeURIComponent(VID)}`]: c.plan,
};
const refusal = (a: Answer) => Object.assign(new Error(`Request failed with status code ${a.status}`),
  { isAxiosError: true, response: { status: a.status, data: a.body } });

function serve() {
  const sent: unknown[] = [];
  vi.spyOn(axios, 'get').mockImplementation(async (url: string) => {
    const a = GETS[url];
    if (!a) throw refusal({ status: 404, body: { detail: `not served here: ${url}` } });
    return { status: a.status, data: a.body } as never;
  });
  vi.spyOn(axios, 'post').mockImplementation(async (url: string) => { throw refusal({ status: 404, body: { detail: `not served here: ${url}` } }); });
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
    if (url === '/api/v1/swarm/cascade' && init?.method === 'POST') {
      sent.push(JSON.parse(String(init.body)));
      return { ok: true, status: 200, json: async () => c.cascade.body } as unknown as Response;
    }
    return { ok: false, status: 404, json: async () => ({ detail: `not served here: ${url}` }) } as unknown as Response;
  }));
  return sent;
}

describe('SwarmIntelligence: a development action given is said as given, its effect not assessed (captured)', () => {
  afterEach(() => { vi.restoreAllMocks(); vi.unstubAllGlobals(); });

  it('the appraisal heading says how many tiers were given an earlier cycle\'s action, and carries the run\'s basis', async () => {
    const sent = serve();
    render(<SwarmIntelligence />);
    const entity = c.entities.body.entities[0];
    await waitFor(() => expect(screen.getByRole('option', { name: entity.name })).toBeTruthy());
    fireEvent.change(screen.getAllByRole('combobox')[0], { target: { value: VID } });
    fireEvent.change(screen.getByPlaceholderText('Describe the mission for the agent swarm...'), { target: { value: c.mission } });
    fireEvent.click(screen.getByRole('button', { name: 'Cascade' }));
    const b = c.cascade.body;
    const given = Object.keys(b.development_applied).filter(k => k !== 'not_persisted');
    expect(given.sort()).toEqual(c.appraised_first);
    await waitFor(() => expect(screen.getByTestId('cascade-appraisal-heading').textContent).toContain(
      `an earlier cycle's development action was given to ${given.length} tier`));
    const heading = screen.getByTestId('cascade-appraisal-heading');
    expect(heading.textContent).toContain('whether each acted on it is not assessed');
    expect(heading.textContent).not.toContain('develops the one below');
    expect(heading.getAttribute('title')).toBe(b.development_applied_basis);
    expect(sent).toEqual([c.ask]);
    expect(screen.queryByTestId('cascade-withheld')).toBeNull();
  });

  it('says what a cascade ran without, when the server says so', async () => {
    serve();
    const said = 'Made up: none of the platform\'s own plan was used here.';
    vi.stubGlobal('fetch', vi.fn(async () => ({ ok: true, status: 200, json: async () => ({ ...c.cascade.body, withheld: said }) })));
    render(<SwarmIntelligence />);
    fireEvent.change(screen.getByPlaceholderText('Describe the mission for the agent swarm...'), { target: { value: c.mission } });
    fireEvent.click(screen.getByRole('button', { name: 'Cascade' }));
    await waitFor(() => expect(screen.getByTestId('cascade-withheld').textContent).toBe(said));
  });
});
