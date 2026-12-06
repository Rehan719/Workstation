// W2704 (an adviser demo) - the Genesis page lists the person's ideas so far (GET /api/v1/vsb, their own), each with a
// link to its plan and its documents in the cockpit and to its rendered website where one is kept. Made-up entities.
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { GenesisIdeas } from './GenesisIdeas';

function serve(status: number, body: unknown) {
  const asked: string[] = [];
  vi.stubGlobal('fetch', vi.fn(async (url: string) => {
    asked.push(url);
    const [s, b] = url === '/api/v1/vsb' ? [status, body] : [404, { detail: 'Not Found' }];
    return { ok: s < 400, status: s, statusText: '', json: async () => b } as unknown as Response;
  }));
  return asked;
}
const mount = () => render(<MemoryRouter><GenesisIdeas /></MemoryRouter>);

afterEach(() => { vi.unstubAllGlobals(); });

describe('GenesisIdeas (W2704)', () => {
  it('lists each idea with its plan, its documents and, where one is kept, its website', async () => {
    const asked = serve(200, { entities: [
      { vsb_id: 'vsb-madeup1', name: 'Made-up Loaf', has_website: true },
      { vsb_id: 'vsb-madeup2', name: 'Made-up Shop', has_website: false }], total: 2 });
    mount();
    await waitFor(() => expect(screen.getAllByTestId('genesis-idea').length).toBe(2));
    expect(screen.getAllByTestId('genesis-idea-name').map(e => e.textContent)).toEqual(['Made-up Loaf', 'Made-up Shop']);
    expect(screen.getAllByTestId('genesis-idea-plan').map(a => a.getAttribute('href')))
      .toEqual(['/vsb-cockpit?vsb=vsb-madeup1&tab=plan', '/vsb-cockpit?vsb=vsb-madeup2&tab=plan']);
    expect(screen.getAllByTestId('genesis-idea-documents').map(a => a.getAttribute('href')))
      .toEqual(['/vsb-cockpit?vsb=vsb-madeup1&tab=deliverables', '/vsb-cockpit?vsb=vsb-madeup2&tab=deliverables']);
    expect(screen.getAllByTestId('genesis-idea-website').length).toBe(1);
    expect(screen.getAllByTestId('genesis-idea-no-website').length).toBe(1);
    expect(asked).toEqual(['/api/v1/vsb']);
    //  the website is asked through the authenticated fetch, never a raw link; a refusal is said
    fireEvent.click(screen.getByTestId('genesis-idea-website'));
    await waitFor(() => expect(asked).toEqual(['/api/v1/vsb', '/api/v1/vsb/vsb-madeup1/website/page/index']));
    await waitFor(() => expect(screen.getByTestId('genesis-idea-website-error').textContent).toContain('HTTP 404'));
  });

  it('draws nothing when there is no idea yet', async () => {
    const asked = serve(200, { entities: [], total: 0 });
    mount();
    await waitFor(() => expect(asked).toEqual(['/api/v1/vsb']));
    expect(screen.queryByTestId('genesis-ideas')).toBeNull();
  });

  it('says a list it could not read, never as none', async () => {
    serve(503, { detail: 'made-up: the store could not be read' });
    mount();
    await waitFor(() => expect(screen.getByTestId('genesis-ideas-unread').textContent).toContain('made-up: the store could not be read'));
    expect(screen.queryByTestId('genesis-idea')).toBeNull();
  });
});
