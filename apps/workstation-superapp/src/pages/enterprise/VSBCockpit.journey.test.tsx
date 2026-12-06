// W1825 (merged round M45, P5.10 clause 6) - the Cockpit, opened on the entity the one-tenant journey left, says its
// deliverable was composed by the floor.
//
// Mounted against every read the Cockpit makes on opening, as each route answered it for one made-up entity taken on the
// floor from a stated problem to a sold, exported and cycled output (VSBCockpit.journey.fixture.json, captured by
// scripts/round_tools/captures/w1824_capture.py with sign-in on only by monkeypatch). The deliverables tab lists the
// journey's deliverable with the label its record's served_by earns ("native": the floor, not model analysis).
import { render, screen, waitFor } from '@testing-library/react';
import axios from 'axios';
import React from 'react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from './VSBCockpit.journey.fixture.json';
import { VSBCockpit } from './VSBCockpit';

type Answer = { status: number; body: unknown };
const answers = captured.answers as Record<string, Answer>;
const LIST = `/api/v1/deliverables?vsb_id=${captured.vsb_id}`;
const axiosRefusal = (status: number, data: unknown) =>
  Object.assign(new Error(`Request failed with status code ${status}`), { isAxiosError: true, response: { status, data } });

function serve() {
  vi.spyOn(axios, 'get').mockImplementation(async (url: string, config?: { params?: unknown; validateStatus?: unknown }) => {
    const key = config?.params ? `${url}?${new URLSearchParams(config.params as Record<string, string>).toString()}` : url;
    const a = answers[key] ?? { status: 404, body: { detail: `not served here: ${key}` } };
    if (a.status >= 400 && !config?.validateStatus) throw axiosRefusal(a.status, a.body);
    return { status: a.status, data: a.body };
  });
  vi.spyOn(axios, 'post').mockImplementation(async (url: string) => { throw axiosRefusal(404, { detail: `not served here: ${url}` }); });
  vi.stubGlobal('fetch', vi.fn(async (url: string) => ({ ok: false, status: 404, statusText: 'Not Found', json: async () => ({ detail: `not served here: ${url}` }) })));
}

describe('the Cockpit on the journey\'s entity says its deliverable was composed by the floor (W1825)', () => {
  afterEach(() => {
    vi.restoreAllMocks();
    vi.unstubAllGlobals();
  });

  it('lists the journey\'s deliverable with the floor\'s label, as its record says the floor served it', async () => {
    serve();
    render(<MemoryRouter initialEntries={['/cockpit?tab=deliverables']}><VSBCockpit /></MemoryRouter>);
    const rows = (answers[LIST].body as { deliverables: { title: string; served_by: string }[] }).deliverables;
    expect(rows.map(r => r.served_by)).toEqual(['native']);
    await waitFor(() => expect(screen.getByText(/^Outputs \(/).textContent).toBe(`Outputs (${rows.length})`));
    const title = await screen.findByText(rows[0].title);
    const row = title.closest('div.min-w-0') as HTMLElement;
    expect(row.textContent).toContain('structured floor — not model analysis');
  });
});
