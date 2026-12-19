// Merged round G22 (W3318-W3320) - the composed views page, rendered against answers shaped as agentic_core/api/a2ui.py
// gives them: a template drawn in its frame, a button that opens the page the server names (nothing done here), an
// existing page answered by a link, a generated surface labelled, the static fallback said, a refusal in the server's
// words. Every assertion waits for the text it reads (w1014).
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { MemoryRouter, useLocation } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { RULES } from '@workstation/ui/catalogue';
import { ComposedViews } from './ComposedViews';

const SURFACE = {
  version: '1.0', surfaceId: 'start-here', root: 'col',
  components: [
    { id: 'col', component: 'Column', children: ['head', 'b1'] },
    { id: 'head', component: 'Heading', level: '2', text: 'Where to begin' },
    { id: 'b1', component: 'Button', action: 'open.projects' },
  ],
  dataModel: {},
};
const answer = (over: Record<string, unknown> = {}) => ({
  source: 'template', surface: SURFACE, link: null, generated: false, said: null, direction: 'ltr', ...over });

function serve(reply: (body: any) => { status: number; body: any }) {
  const asked: any[] = [];
  vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
    const body = init?.body ? JSON.parse(String(init.body)) : null;
    asked.push({ url, body });
    const a = url === '/api/v1/a2ui/action'
      ? { status: 200, body: body.action === 'open.projects' ? { ok: true, page: '/projects' } : { ok: false, refusal: 'refused: no such action' } }
      : reply(body);
    return { ok: a.status < 400, status: a.status, statusText: '', json: async () => a.body } as unknown as Response;
  }));
  return asked;
}
//  where the router is now (App.tsx is the only file that defines routes, so none is declared here)
const Where = () => <p>{`Now at ${useLocation().pathname}`}</p>;
const page = () => render(
  <MemoryRouter initialEntries={['/composed']}>
    <ComposedViews />
    <Where />
  </MemoryRouter>);

describe('the composed views page (G22)', () => {
  afterEach(() => { vi.unstubAllGlobals(); });

  it('draws a template in its frame, and a button opens the page the server names', async () => {
    const asked = serve(() => ({ status: 200, body: answer() }));
    page();
    expect(await screen.findByText('Where to begin', { selector: 'h2' })).toBeTruthy();
    expect(screen.getByText(RULES.generation.band)).toBeTruthy();
    expect(screen.getByText('From a reviewed template')).toBeTruthy();
    fireEvent.click(screen.getByRole('button', { name: RULES.actions['open.projects'].label }));
    expect(await screen.findByText('Now at /projects')).toBeTruthy();
    expect(asked[0]).toEqual({ url: '/api/v1/a2ui/surface', body: { page: '/composed', intent: 'start_here', direction: 'ltr', generate: false } });
    expect(asked.some(a => a.url === '/api/v1/a2ui/action' && a.body.action === 'open.projects')).toBe(true);
  });

  it('says a generated surface is AI-generated, and asks for generation only when the person ticks it', async () => {
    const asked = serve(body => ({ status: 200, body: body.generate ? answer({ source: 'generated', generated: true }) : answer() }));
    page();
    await screen.findByText('From a reviewed template');
    fireEvent.click(screen.getByLabelText(/Ask the platform's own model/));
    expect(await screen.findByText('AI-generated')).toBeTruthy();
    expect(screen.getByText('Proposed by the local model')).toBeTruthy();
    await waitFor(() => expect(asked.filter(a => a.url === '/api/v1/a2ui/surface').pop().body.generate).toBe(true));
  });

  it('answers an existing page by a link, and the fallback by its sentence', async () => {
    serve(body => ({ status: 200, body: body.intent === 'projects'
      ? answer({ source: 'page', surface: null, link: '/projects' })
      : answer({ source: 'fallback', surface: null, said: RULES.fallback.said, why: 'no A2UI surface is drawn on a trusted page' }) }));
    page();
    expect(await screen.findByText(RULES.fallback.said)).toBeTruthy();
    expect(screen.getByText('no A2UI surface is drawn on a trusted page')).toBeTruthy();
    fireEvent.change(screen.getByLabelText('View'), { target: { value: 'projects' } });
    expect(await screen.findByRole('link', { name: 'open it' })).toBeTruthy();
  });

  it('says a refusal in the server\'s words, and draws nothing', async () => {
    serve(() => ({ status: 403, body: { detail: 'Not open to you' } }));
    const { container } = page();
    expect(await screen.findByRole('alert')).toBeTruthy();
    expect(container.querySelector('[data-a2ui-frame]')).toBeNull();
  });
});
