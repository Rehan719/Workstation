// W1255 — the Support page's answer is rendered as formatted text, through the shared renderer.
//
// The Owner's live test of 2026-11-27 found the answer printed as raw markdown ("## Understanding", "- term"): the
// page set the answer in a paragraph as it came. It is rendered by components/RichText.tsx now. This mounts the real
// page against the answer the support route gave on a fresh store with no model (Support.fixture.json, W995's
// capture): headings are headings, the terms are a list and no marker is left.
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import axios from 'axios';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { RichText } from '../../components/RichText';
import captured from './Support.fixture.json';
import { Support } from './Support';

type Reply = { status: number; body: unknown };
const ok = (body: unknown): Reply => ({ status: 200, body });

//  the text as the shared renderer shows it, read off a render of its own
const shownOf = (text: string) => {
  const r = render(<RichText text={text} />);
  const said = r.container.textContent ?? '';
  r.unmount();
  return said;
};

//  the page reads through axios; the help and claims panels read through fetch
function serve(asked: unknown = captured.ask) {
  const page: Record<string, Reply> = {
    'GET /api/v1/support/sla': ok(captured.sla), 'GET /api/v1/support/satisfaction': ok(captured.satisfaction),
    'POST /api/v1/support/ask': ok(asked),
  };
  const answer = (key: string) => {
    const r = page[key];
    if (!r) throw new Error(`not served in this test: ${key}`);
    return { status: r.status, data: r.body };
  };
  vi.spyOn(axios, 'get').mockImplementation(async (url: string) => answer(`GET ${url}`));
  vi.spyOn(axios, 'post').mockImplementation(async (url: string) => answer(`POST ${url}`));
  const panels: Record<string, unknown> = {
    '/api/v1/support/where-help-is': captured.help, '/api/v1/support/claims': captured.claims,
    '/api/v1/deliverables': captured.deliverables,
  };
  vi.stubGlobal('fetch', vi.fn(async (url: string) => {
    const known = url in panels;
    return { ok: known, status: known ? 200 : 404, statusText: '', json: async () => (known ? panels[url] : { detail: 'not served' }) };
  }));
}

describe('Support, the answer rendered as formatted text', () => {
  afterEach(() => {
    vi.restoreAllMocks();
    vi.unstubAllGlobals();
  });

  it('renders the answer\'s headings and list items, with no markdown marker left', async () => {
    serve();
    render(<Support />);
    fireEvent.change(screen.getByPlaceholderText('What is going wrong?'), { target: { value: 'W1255 made up: ## the export button does nothing' } });
    fireEvent.click(screen.getByRole('button', { name: 'Ask' }));
    const said = captured.ask.answer;
    const want = shownOf(said);
    await waitFor(() => expect(screen.getByTestId('support-answer').textContent).toBe(want));
    const box = screen.getByTestId('support-answer');
    expect(within(box).getAllByRole('heading').map(h => h.textContent)).toEqual(
      said.split('\n').filter(l => /^#{1,6} /.test(l)).map(l => l.replace(/^#{1,6} +/, '')));
    expect(within(box).getAllByRole('listitem').length).toBe(said.split('\n').filter(l => l.trimStart().startsWith('- ')).length);
    expect(box.textContent).not.toContain('##');
    expect(box.querySelector('pre')).toBeNull();
    for (const el of box.querySelectorAll('p, li, h3, h4, h5, h6')) expect(el.textContent?.startsWith('- ')).toBe(false);
  });

  it('draws where help is when no ticket was opened, and does not fall to the error screen', async () => {
    //  the server's own shape for words of distress (agentic_core/api/support.py, reserved_help_answer): ticket_id and ledger null
    serve({ ticket_id: null, answered: false, answer: 'Please get help first.\n\nMade-up line of help.', resolved: null, ledger: null,
      escalated: false, next_step: 'see where help is, in the answer above', refused: true, rule: 'help_first',
      provenance: { served_by: 'none', is_external: false, composed: false } });
    render(<Support />);
    fireEvent.change(screen.getByPlaceholderText('What is going wrong?'), { target: { value: 'made up' } });
    fireEvent.click(screen.getByRole('button', { name: 'Ask' }));
    const box = await screen.findByTestId('support-help-answer');
    expect(box.textContent).toContain('Made-up line of help.');
    expect(box.textContent).toContain('No ticket was opened');
    expect(screen.queryByText('This resolved it')).toBeNull();
    expect(screen.queryByText(/ms measured/)).toBeNull();
  });
});
