// G194 (FU-3594, FU-3561) - the three open pages on a child's own screens, rendered against the server's shape. Every word made up.
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { ChildMode } from './ChildMode';

const box = (name: string) => ({ name, about: 'made-up about', ask: `made-up ask ${name}`, who: 'made-up: the lead reads it', not_for_danger: 'made-up: tell someone',
  no_names: 'made-up: no name', grown_up: 'made-up: your grown-up can' });
const HOME = {
  display_name: 'Made-up Child', age_band: '8-10', band: 'made-up band', hello: 'Hello', tools: [], learning: [],
  ways: { my_information: box('Wrong about me'), hard_to_use: box('Hard to use'), kept_here: { name: 'What it remembers', about: ['made-up: signed in'] } },
  tell_someone: { said: 'You can tell someone here.', lead_named: true, lead_said: '', urgent: ['If you are in danger right now, call 999.'] },
  no_ranking: 'none', privacy: 'made-up',
};

function net(status = 200, body: object = { number: 'DC-1', key: 'made-up-key', said: 'made-up: kept', keep: 'made-up: keep both' }) {
  const sent: { url: string; body: any }[] = [];
  const st = { status, body };
  vi.stubGlobal('fetch', vi.fn(async (u: any, init: any = {}) => {
    if (init.method === 'POST') { sent.push({ url: String(u), body: JSON.parse(init.body) }); return new Response(JSON.stringify(st.body), { status: st.status }); }
    return String(u).endsWith('/child-mode/home') ? new Response(JSON.stringify(HOME), { status: 200 }) : new Response('{}', { status: 404 });
  }));
  return { sent, st };
}
const home = async () => { render(<MemoryRouter><ChildMode /></MemoryRouter>); return screen.findAllByTestId('child-mode-way'); };

afterEach(() => { vi.unstubAllGlobals(); delete document.documentElement.dataset.appearance; try { localStorage.clear(); } catch { /* none */ } });

describe('a child\'s own way to the open pages', () => {
  for (const theme of ['light', 'dark']) {
    it(`each stands on the child's home; help comes first and tell someone stays; what is sent and its code are shown (${theme})`, async () => {
      document.documentElement.dataset.appearance = theme;
      const { sent } = net();
      const ways = await home();
      expect(ways.map(b => b.textContent)).toEqual(['Wrong about me', 'Hard to use', 'What it remembers']);
      fireEvent.click(ways[0]);
      const page = screen.getByTestId('child-mode');
      expect(page.textContent?.startsWith(HOME.tell_someone.urgent[0])).toBe(true);
      expect(screen.getAllByTestId('tell-someone').length).toBe(1);
      const words = screen.getByTestId('child-way-words') as HTMLTextAreaElement;
      expect(screen.getByTestId('child-way-who').compareDocumentPosition(words) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
      expect((screen.getByTestId('child-way-send') as HTMLButtonElement).disabled).toBe(true);
      fireEvent.change(words, { target: { value: 'made-up words' } });
      fireEvent.click(screen.getByTestId('child-way-send'));
      await waitFor(() => expect(screen.getByTestId('child-way-key').textContent).toBe('made-up-key'));
      expect(screen.getByTestId('child-way-number').textContent).toBe('DC-1');
      expect(document.activeElement).toBe(screen.getByTestId('child-way-sent'));
      expect(sent).toEqual([{ url: '/api/v1/child-mode/my-information', body: { words: 'made-up words' } }]);
      expect(JSON.stringify({ ...localStorage })).not.toContain('made-up');
    });
  }

  it('a refusal keeps the words in the box; the other way goes to its own door and shows no code', async () => {
    const { sent, st } = net(429, { detail: 'made-up: a lot of tries' });
    fireEvent.click((await home())[1]);
    fireEvent.change(screen.getByTestId('child-way-words'), { target: { value: 'made-up: too small' } });
    fireEvent.click(screen.getByTestId('child-way-send'));
    await waitFor(() => expect(screen.getByTestId('child-way-wrong').textContent).toBe('made-up: a lot of tries'));
    expect((screen.getByTestId('child-way-words') as HTMLTextAreaElement).value).toBe('made-up: too small');
    Object.assign(st, { status: 200, body: { number: 'AX-1', said: 'made-up: kept', keep: 'made-up: a number' } });
    fireEvent.click(screen.getByTestId('child-way-send'));
    await waitFor(() => expect(screen.getByTestId('child-way-number').textContent).toBe('AX-1'));
    expect(screen.queryByTestId('child-way-key')).toBeNull();
    expect(sent.map(x => x.url)).toEqual(['/api/v1/child-mode/hard-to-use', '/api/v1/child-mode/hard-to-use']);
  });

  it('the answer is read by the number and the code, and what the device remembers has no box', async () => {
    const { sent, st } = net(404, { detail: 'made-up: not found' });
    fireEvent.click((await home())[0]);
    fireEvent.change(screen.getByTestId('child-answer-number'), { target: { value: 'DC-1' } });
    fireEvent.change(screen.getByTestId('child-answer-key'), { target: { value: 'k' } });
    fireEvent.click(screen.getByTestId('child-answer-look'));
    await waitFor(() => expect(screen.getByTestId('child-answer-wrong').textContent).toBe('made-up: not found'));
    Object.assign(st, { status: 200, body: { said: 'made-up: answered', answers: ['made-up answer'] } });
    fireEvent.click(screen.getByTestId('child-answer-look'));
    await waitFor(() => expect(screen.getByTestId('child-answer-said').textContent).toBe('made-up: answeredmade-up answer'));
    expect(sent[1]).toEqual({ url: '/api/v1/child-mode/my-information/answer', body: { reference: 'DC-1', key: 'k' } });
    fireEvent.click(screen.getByTestId('child-mode-back'));
    fireEvent.click((await screen.findAllByTestId('child-mode-way'))[2]);
    expect(screen.getByTestId('child-way-kept').textContent).toContain('made-up: signed in');
    expect(screen.queryByTestId('child-way-words')).toBeNull();
  });

  // the Owner, 27 December 2026 ("No, lead only"): said beside each box with nothing pressed, before the words, and no tick
  it('whom to tell of the reader stands before each box; the button for danger sends the same words to tell someone', async () => {
    const { sent, st } = net();
    const about = 'made-up: not about them here';
    const add = { about_reader: about, unsafe: 'made-up: not safe?', unsafe_button: 'made-up tell' };
    const all = [HOME.ways.my_information, HOME.ways.hard_to_use, HOME.tell_someone] as any[];
    all.forEach(o => Object.assign(o, add));
    const before = (a: Element, b: Element) => !!(a.compareDocumentPosition(b) & Node.DOCUMENT_POSITION_FOLLOWING);
    try {
      const ways = await home();
      expect(screen.getByTestId('tell-someone-about-reader').textContent).toBe(about);
      expect(screen.queryByTestId('tell-someone-text')).toBeNull();
      fireEvent.click(screen.getByTestId('tell-someone-open'));
      expect(before(screen.getByTestId('tell-someone-about-reader'), screen.getByTestId('tell-someone-text'))).toBe(true);
      for (const i of [1, 0]) {
        fireEvent.click(i === 1 ? ways[1] : (await screen.findAllByTestId('child-mode-way'))[0]);
        expect(screen.getByTestId('child-way-about-reader').textContent).toBe(about);
        expect(before(screen.getByTestId('child-way-about-reader'), screen.getByTestId('child-way-words'))).toBe(true);
        expect(screen.queryByRole('checkbox')).toBeNull();
        if (i === 1) fireEvent.click(screen.getByTestId('child-mode-back'));
      }
      Object.assign(st, { body: { said: 'made-up: told' } });
      fireEvent.change(screen.getByTestId('child-way-words'), { target: { value: 'made-up danger' } });
      fireEvent.click(screen.getByTestId('child-way-unsafe'));
      await waitFor(() => expect(screen.getByTestId('child-way-told').textContent).toBe('made-up: told'));
      expect(sent).toEqual([{ url: '/api/v1/child-mode/tell-someone', body: { text: 'made-up danger', page: 'my_information' } }]);
    } finally { for (const o of all) for (const k of Object.keys(add)) delete o[k]; }
  });
});
