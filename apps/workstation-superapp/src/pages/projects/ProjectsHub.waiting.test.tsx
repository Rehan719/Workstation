// W1976f (F06, part 6) - a project that waits on a person says so (W867), rendered against what the projects routes
// answered on a fresh store with no model installed (ProjectsHub.waiting.fixture.json, captured by
// w1976f_projects_capture.py: a made-up project whose concept stage the native engine ran and whose advance was
// proposed, a decision only a person makes; then a second made-up project with no proposal, and a made-up unreadable
// record in the capture's own proposal store). The list marks the waiting project; the second project, opened, says
// that whether it waits is not known, in the server's sentence, never that nothing waits.
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import axios from 'axios';
import React from 'react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from './ProjectsHub.waiting.fixture.json';
import { ProjectsHub } from './ProjectsHub';

type Answer = { status: number; body: any; request?: { title: string } };
const c = captured as unknown as Record<string, Answer>;
const axiosRefusal = (status: number, data: unknown) =>
  Object.assign(new Error(`Request failed with status code ${status}`), { isAxiosError: true, response: { status, data } });

function serve(list: Answer, projects: Record<string, Answer>) {
  vi.spyOn(axios, 'get').mockImplementation(async (url: string) => {
    const a = url === '/api/v1/projects/' ? list : projects[url];
    if (!a) throw axiosRefusal(404, { detail: `not served here: ${url}` });
    return { status: a.status, data: a.body };
  });
  vi.spyOn(axios, 'post').mockImplementation(async (url: string) => { throw axiosRefusal(404, { detail: `not served here: ${url}` }); });
  vi.stubGlobal('fetch', vi.fn(async (url: string) => ({ ok: false, status: 404, statusText: '', body: null, json: async () => ({ detail: `not served: ${url}` }) })));
}

function mount() {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(<QueryClientProvider client={qc}><MemoryRouter><ProjectsHub /></MemoryRouter></QueryClientProvider>);
}

describe('ProjectsHub: a project that waits on a person, on captured answers', () => {
  afterEach(() => { vi.restoreAllMocks(); vi.unstubAllGlobals(); });

  it('the list marks the project whose advance waits on a person', async () => {
    serve(c.listed_waiting, {});
    mount();
    const row = await screen.findByRole('button', { name: new RegExp(`^${c.created.request!.title}`) });
    await waitFor(() => expect(within(row).getByTestId('project-list-waiting').textContent).toBe('waiting on a person'));
    const w = c.listed_waiting.body[0].waiting_on_person;
    expect(w.waiting).toBe(true);
    expect(within(row).getByTestId('project-list-waiting').getAttribute('title')).toBe(w.basis);
  });

  it('a project whose proposals could not all be read says that whether it waits is not known', async () => {
    const pid2 = c.created_second.body.id;
    serve(c.listed_unread, { [`/api/v1/projects/${pid2}`]: c.project_unread });
    mount();
    fireEvent.click(await screen.findByRole('button', { name: new RegExp(`^${c.created_second.request!.title}`) }));
    const w = c.project_unread.body.waiting_on_person;
    await waitFor(() => expect(screen.getByTestId('project-waiting-not-known').textContent).toBe(w.basis));
    expect(w.waiting).toBeNull();
    expect(screen.queryByTestId('project-waiting-on-person')).toBeNull();
  });
});
