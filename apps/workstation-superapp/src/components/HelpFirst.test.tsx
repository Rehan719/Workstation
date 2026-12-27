// G190 (FU-3610) - the one component: read from every answer, focus moved for plain words, announced for the rest, and the
// steps drawn as the server gave them.
import { act, cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import axios from 'axios';
import React from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import App from '../App?raw';
import { closeHelp, noteComment, noteHelp, noteResponse, type Help } from '../lib/helpFirst';
import { HelpFirst } from './HelpFirst';

const HELP: Help = {
  level: 'first', child: false, heading: 'Please get help first', first: ['Call 999 now if someone is in danger.', 'Second step.'],
  routes: [{ id: 'r', situation: 's', nations: ['England'], steps: [], here: null, sources: [],
    places: [{ nation: 'Wales', name: 'A made-up line', number: '000', link: null, own_site: 'not opened' }] }],
  route: { route: 'Please speak to a person you trust.' }, statement: 'I am not a person.', said: ['Kept words.'],
  nobody_told: 'Told nobody.', awaiting: 'A draft.',
};
const json = (body: unknown) => new Response(JSON.stringify(body), { headers: { 'content-type': 'application/json' } });
afterEach(() => { act(() => closeHelp()); cleanup(); vi.restoreAllMocks(); });

describe('G190 help first', () => {
  it('plain words open it with the steps first, take focus, and close back to the page', async () => {
    render(<><button>before</button><HelpFirst /></>);
    screen.getByText('before').focus();
    act(() => noteHelp({ help_first: HELP }));
    const words = screen.getByTestId('help-first-words');
    expect(document.activeElement).toBe(words);
    expect(words.textContent?.startsWith(HELP.first[0])).toBe(true);
    expect(words.className).toContain('text-base');
    expect(screen.getByRole('dialog', { name: HELP.heading })).toBeTruthy();
    expect(screen.getByTestId('help-first-place').textContent).toContain('A made-up line, 000');
    expect(screen.getByTestId('help-first-awaiting').textContent).toBe(HELP.awaiting);
    fireEvent.click(screen.getByTestId('help-first-close'));
    await waitFor(() => expect(screen.queryByTestId('help-first')).toBeNull());
    expect(document.activeElement).toBe(screen.getByText('before'));
  });

  it('takes focus from the control a browser focuses as a dialog opens, and says no number twice', () => {
    const show = vi.fn(function (this: HTMLDialogElement) { this.setAttribute('open', ''); this.querySelector('button')?.focus(); });
    Object.defineProperty(HTMLDialogElement.prototype, 'showModal', { configurable: true, value: show });
    try {
      render(<HelpFirst />);
      const place = { nation: 'UK-wide', name: '999', number: '999', link: null, own_site: 'x' };
      act(() => noteHelp({ help_first: { ...HELP, routes: [{ ...HELP.routes[0], places: [place] }] } }));
      expect(show).toHaveBeenCalled();
      expect(document.activeElement).toBe(screen.getByTestId('help-first-words'));
      expect(screen.queryByTestId('help-first-place')).toBeNull();
    } finally { delete (HTMLDialogElement.prototype as { showModal?: unknown }).showModal; }
  });

  it('words that may mean something else, and a search being typed, take no focus and are announced', () => {
    render(<><input aria-label="search" /><HelpFirst /></>);
    screen.getByLabelText('search').focus();
    expect(screen.getByTestId('help-first-said').textContent).toBe('');
    act(() => noteHelp({ help_first: HELP }, true));
    expect(screen.getByTestId('help-first-beside')).toBeTruthy();
    expect(document.activeElement).toBe(screen.getByLabelText('search'));
    expect(screen.getByTestId('help-first-said').getAttribute('role')).toBe('status');
    expect(screen.getByTestId('help-first-said').textContent).toContain(HELP.first[0]);
    act(() => noteHelp({ help_first: HELP }));                              // then sent: it opens
    expect(screen.getByTestId('help-first')).toBeTruthy();
    act(() => noteHelp({ help_first: { ...HELP, level: 'beside' } }));      // and a lesser one never takes its place
    expect(screen.getByTestId('help-first')).toBeTruthy();
  });

  it('is read from a fetch answer, a refusal and a stream, and the page still reads its own answer whole', async () => {
    render(<HelpFirst />);
    const res = noteResponse(json({ help_first: HELP, reply: 'r' }), 'POST', '/api/x');
    expect(await res.json()).toEqual({ reply: 'r' });                       // the page keeps no note of it
    const said = noteResponse(json({ help_first: HELP, reply: 'r' }), 'POST', '/api/x');
    expect(JSON.parse(await said.text())).toEqual({ reply: 'r' });
    await waitFor(() => expect(screen.getByTestId('help-first')).toBeTruthy());
    act(() => closeHelp());
    act(() => noteComment(`: help_first ${JSON.stringify(HELP)}`));
    expect(screen.getByTestId('help-first')).toBeTruthy();
    act(() => closeHelp());
    noteResponse(new Response('[]', { headers: { 'content-type': 'application/json', 'x-help-first': JSON.stringify(HELP) } }), 'POST', '/api/x');
    await waitFor(() => expect(screen.getByTestId('help-first')).toBeTruthy());
    act(() => closeHelp());
    act(() => noteComment(': ping'));
    noteResponse(json({ reply: 'help_first' }), 'POST', '/api/x');
    await new Promise(r => setTimeout(r, 5));
    expect(screen.queryByTestId('help-first')).toBeNull();
  });

  it('is read from every axios answer once sign-in is installed, a refusal too', async () => {
    const { installAuth } = await import('../lib/auth');
    installAuth();
    render(<HelpFirst />);
    const adapter = (status: number) => async (config: any) => {
      const response = { data: { help_first: HELP, detail: 'd' }, status, statusText: '', headers: {}, config };
      if (status >= 400) throw Object.assign(new Error('refused'), { response, config, isAxiosError: true });
      return response;
    };
    const ok = await axios.post('/api/x', { a: 1 }, { adapter: adapter(200) as any });
    expect(ok.data).toEqual({ detail: 'd' });
    await waitFor(() => expect(screen.getByTestId('help-first')).toBeTruthy());
    act(() => closeHelp());
    await axios.post('/api/x', { a: 1 }, { adapter: adapter(409) as any }).catch(() => undefined);
    await waitFor(() => expect(screen.getByTestId('help-first')).toBeTruthy());
  });

  it('is closed when who is signed in changes, so the next person never sees it', () => {
    render(<HelpFirst />);
    act(() => noteHelp({ help_first: HELP }));
    expect(screen.getByTestId('help-first')).toBeTruthy();
    act(() => { window.dispatchEvent(new CustomEvent('ws:identity')); });
    expect(screen.queryByTestId('help-first')).toBeNull();
  });

  it('is mounted once, outside the gate that draws a child\'s page', () => {
    expect(App.split('<HelpFirst />').length).toBe(2);
    expect(App.indexOf('<HelpFirst />')).toBeLessThan(App.indexOf('<ChildModeGate>'));
  });
});
