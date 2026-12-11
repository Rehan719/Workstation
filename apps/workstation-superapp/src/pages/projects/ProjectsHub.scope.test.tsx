// W1976g (F06, part 7) - the Projects page says what a project is not, beside the list of what the projects route
// answered (W620, FU-483: a project is not the enterprise lifecycle and never becomes a living entity; Genesis
// establishes those). Rendered against the projects route's own answer on a fresh store with no model installed
// (ProjectsHub.waiting.fixture.json, captured by w1976f_projects_capture.py: made-up projects).
import { render, screen, waitFor } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import axios from 'axios';
import React from 'react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from './ProjectsHub.waiting.fixture.json';
import { ProjectsHub } from './ProjectsHub';

type Answer = { status: number; body: any; request?: { title: string } };
const c = captured as unknown as Record<string, Answer>;

describe('ProjectsHub: a project is said not to become a living entity (captured)', () => {
  afterEach(() => { vi.restoreAllMocks(); vi.unstubAllGlobals(); });

  it('beside the listed projects, the page says a project is not the enterprise lifecycle and never becomes a living entity', async () => {
    vi.spyOn(axios, 'get').mockImplementation(async (url: string) => {
      if (url !== '/api/v1/projects/') throw Object.assign(new Error('not served'), { isAxiosError: true, response: { status: 404, data: { detail: `not served here: ${url}` } } });
      return { status: c.listed_waiting.status, data: c.listed_waiting.body };
    });
    vi.stubGlobal('fetch', vi.fn(async (url: string) => ({ ok: false, status: 404, statusText: '', body: null, json: async () => ({ detail: `not served: ${url}` }) })));
    const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(<QueryClientProvider client={qc}><MemoryRouter><ProjectsHub /></MemoryRouter></QueryClientProvider>);
    await screen.findByRole('button', { name: new RegExp(`^${c.created.request!.title}`) });
    await waitFor(() => expect(screen.getByTestId('projects-scope-note').textContent?.replace(/\s+/g, ' ').trim()).toBe(
      'AI deliverable projects (concept → prototype → commercialise). Not the §4 enterprise lifecycle: a project never becomes a living VSB — Genesis establishes those.'));
  });
});
