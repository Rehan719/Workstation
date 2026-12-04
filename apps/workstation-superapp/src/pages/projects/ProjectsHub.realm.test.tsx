// W1771 (merged round M39; FU-399 part 115, P2.41; FU-969's leg) - a New project opens on the first canonical realm.
// The form and its URL default opened on 'technology', a legacy value outside the six-domain, four-realm taxonomy, and
// the picker then offered it; until now only a source scan held the fix (test_w786_fu969). Here the form a person opens
// is read: its subject is the first of the canonical realms every project route files under (ProjectsHub.realms.fixture.json,
// captured by w1761_capture.py from agentic_core.taxonomy.REALMS), and the picker offers exactly those realms. The list
// read is the projects route's own answer (ProjectsHub.fixture.json, captured by w1044_capture.py).
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import axios from 'axios';
import React from 'react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';

import captured from './ProjectsHub.fixture.json';
import canon from './ProjectsHub.realms.fixture.json';
import { ProjectsHub } from './ProjectsHub';

function serve() {
  vi.spyOn(axios, 'get').mockImplementation(async (url: string) => {
    if (url === '/api/v1/projects/') return { status: captured.empty.status, data: captured.empty.body } as never;
    throw Object.assign(new Error('not served here'), { isAxiosError: true, response: { status: 404, data: { detail: `not served here: ${url}` } } });
  });
  vi.stubGlobal('fetch', vi.fn(async () => ({ ok: false, status: 404, statusText: '', json: async () => ({}) })));
}

function mount(at = '/projects') {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={qc}>
      <MemoryRouter initialEntries={[at]}>
        <ProjectsHub />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

describe('ProjectsHub, the New-project form opens on the first canonical realm, rendered', () => {
  afterEach(() => {
    vi.restoreAllMocks();
    vi.unstubAllGlobals();
  });

  it('a plain New project opens on the first canonical realm, and the picker offers only the canonical realms', async () => {
    serve();
    mount();
    fireEvent.click(await screen.findByRole('button', { name: 'New project' }));
    const subject = await screen.findByTestId('project-subject') as HTMLSelectElement;
    expect(subject.value).toBe(canon.realms[0]);
    expect(Array.from(subject.options).map(o => o.value)).toEqual(canon.realms);
    expect(Array.from(subject.options).map(o => o.value)).not.toContain('technology');
  });

  it('the form opened by its address with no realm opens on the same realm', async () => {
    serve();
    mount('/projects?new=1');
    const subject = await screen.findByTestId('project-subject') as HTMLSelectElement;
    await waitFor(() => expect(subject.value).toBe(canon.realms[0]));
  });
});
