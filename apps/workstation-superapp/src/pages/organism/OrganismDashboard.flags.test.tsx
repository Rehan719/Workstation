// W1976f (F06, part 6) - a compliance REVIEW flag in the immune window is reported beside the errors and is not counted
// as one (W637), on the Organism page and the Anatomy page, rendered against the organism routes' own answers on a
// fresh store with no model installed (OrganismDashboard.flags.fixture.json, captured by w1976f_organism_capture.py: a
// Genesis journey for a made-up idea whose words hold a severe-harm term the section 11 lexicon cannot read the object
// of, which its quality check escalated and recorded with the immune system; then every read the two pages make).
import { render, screen, waitFor } from '@testing-library/react';
import axios from 'axios';
import React from 'react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from './OrganismDashboard.flags.fixture.json';
import { OrganismAnatomy } from './OrganismAnatomy';
import { OrganismDashboard } from './OrganismDashboard';

type Answer = { status: number; body: any };
const answers = captured.answers as unknown as Record<string, Answer>;
const a = (url: string) => answers[url] ?? { status: 404, body: { detail: `not served in this test: ${url}` } };

function serve() {
  vi.spyOn(axios, 'get').mockImplementation(async (url: string) => ({ status: a(url).status, data: a(url).body }) as never);
  vi.stubGlobal('fetch', vi.fn(async (url: string) => {
    const r = a(url);
    return { ok: r.status < 400, status: r.status, statusText: '', json: async () => r.body };
  }));
}

describe('a compliance review flag is reported beside the errors, not counted as one (captured)', () => {
  afterEach(() => { vi.restoreAllMocks(); vi.unstubAllGlobals(); });

  it('the Organism page and the Anatomy page each say the flags in the window, and the errors stay at none', async () => {
    serve();
    const im = answers['/api/v1/organism/status'].body.systems.immune;
    expect([im.review_flags_in_window, im.errors_in_window]).toEqual([1, 0]);
    const { unmount } = render(<MemoryRouter><OrganismDashboard /></MemoryRouter>);
    await waitFor(() => expect(screen.getByTestId('dash-immune-review-flags').textContent).toBe(`${im.review_flags_in_window} review flag(s)`));
    expect(screen.getByText(`${im.errors_in_window} errors`)).toBeTruthy();
    unmount();
    const sys = answers['/api/v1/organism/systems'].body.immune;
    render(<MemoryRouter><OrganismAnatomy /></MemoryRouter>);
    await waitFor(() => expect(screen.getByTestId('immune-review-flags').textContent).toBe(
      `${sys.review_flags_in_window} compliance review flag(s) in window — awaiting a human, not counted as errors`));
    expect(sys.threat_level).toBe('NOMINAL');
  });
});
