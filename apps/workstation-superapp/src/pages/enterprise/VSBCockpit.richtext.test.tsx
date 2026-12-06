// W1255 — the cockpit's Converse tab renders the enterprise's reply as formatted text, through the shared renderer.
//
// The Owner's live test of 2026-11-27 found the cockpit's Converse printing the reply as raw markdown ("## Understanding",
// "- term"): each message was set in a paragraph as it came. A reply is rendered by components/RichText.tsx now, and a
// person's own words are shown as typed. This mounts the real cockpit on the tab against what each route answered for
// an entity established through Genesis on a fresh store with no model (VSBCockpit.chat.fixture.json, W1052's capture).
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import axios from 'axios';
import React from 'react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { RichText } from '../../components/RichText';
import captured from './VSBCockpit.chat.fixture.json';
import { VSBCockpit } from './VSBCockpit';

type Answer = { status: number; body: unknown };
const answers = captured.answers as Record<string, Answer>;
const axiosRefusal = (status: number, data: unknown) =>
  Object.assign(new Error(`Request failed with status code ${status}`), { isAxiosError: true, response: { status, data } });

//  the text as the shared renderer shows it, read off a render of its own
const shownOf = (text: string) => {
  const r = render(<RichText text={text} />);
  const said = r.container.textContent ?? '';
  r.unmount();
  return said;
};

//  each read as its route answered it; the chat answers as it answered the made-up message
function serve() {
  vi.spyOn(axios, 'get').mockImplementation(async (url: string, config?: { params?: unknown; validateStatus?: unknown }) => {
    const key = config?.params ? `${url}?${new URLSearchParams(config.params as Record<string, string>).toString()}` : url;
    const a = answers[key] ?? { status: 404, body: { detail: `not served here: ${key}` } };
    if (a.status >= 400 && !config?.validateStatus) throw axiosRefusal(a.status, a.body);
    return { status: a.status, data: a.body };
  });
  vi.spyOn(axios, 'post').mockImplementation(async (url: string) => {
    if (url !== '/api/v1/avatar/chat') throw axiosRefusal(404, { detail: `not served here: ${url}` });
    return { status: captured.answered.status, data: captured.answered.body };
  });
  vi.stubGlobal('fetch', vi.fn(async (url: string) => ({ ok: false, status: 404, statusText: 'Not Found', json: async () => ({ detail: `not served here: ${url}` }) })));
}

const mount = () => render(<MemoryRouter initialEntries={['/cockpit?tab=chat']}><VSBCockpit /></MemoryRouter>);

describe('VSBCockpit\'s Converse tab, the reply rendered as formatted text', () => {
  afterEach(() => {
    vi.restoreAllMocks();
    vi.unstubAllGlobals();
    localStorage.clear();
    sessionStorage.clear();
  });

  it('renders the reply\'s headings and list items with no marker left, and the person\'s words as typed', async () => {
    serve();
    mount();
    const mine = 'W1255 made up: ## not a heading - **not bold**';
    fireEvent.change(await screen.findByPlaceholderText('Ask about this enterprise…'), { target: { value: mine } });
    fireEvent.click(screen.getByRole('button', { name: /^Send$/ }));
    const reply = (captured.answered.body as { response: string }).response;
    const want = shownOf(reply);
    await waitFor(() => expect(screen.getByTestId('cockpit-chat-reply').textContent).toBe(want));
    const box = screen.getByTestId('cockpit-chat-reply');
    expect(within(box).getAllByRole('heading').map(h => h.textContent)).toEqual(
      reply.split('\n').filter(l => /^#{1,6} /.test(l)).map(l => l.replace(/^#{1,6} +/, '')));
    expect(within(box).getAllByRole('listitem').length).toBe(reply.split('\n').filter(l => l.trimStart().startsWith('- ')).length);
    expect(box.textContent).not.toContain('##');
    expect(box.textContent).not.toContain('_[');
    //  the person's own words: shown as typed, in a line of their own, never read as a heading or bold
    const own = screen.getAllByText(mine).filter(el => el.tagName === 'P');
    expect(own).toHaveLength(1);
    expect(own[0].querySelector('strong, h3, h4, h5, h6')).toBeNull();
    expect(own[0].closest('[data-testid="cockpit-chat-reply"]')).toBeNull();
  });
});
