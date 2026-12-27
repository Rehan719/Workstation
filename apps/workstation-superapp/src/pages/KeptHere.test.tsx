// G185 (FU-3513) - the page of what this browser keeps: every generated item is drawn in words with whether it is here; one
// button, asked for by typed words, clears each and nothing else; recent pages are kept only once chosen; signing out
// clears the Genesis memory, and an answer that comes back afterwards is not kept.
import { act, fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { KeptHere } from './KeptHere';
import { KEPT_HERE } from '../lib/keptHere.generated';
import { goToSignIn, openPage } from '../lib/auth';
import { clearKept } from '../lib/clearKept';
import { forgetGenesisAtSignOut, recallGenesis, rememberGenesis } from '../lib/genesisIdea';
import { readRecents, recentsKey, rememberOpened } from '../lib/recents';
import { getPrefs } from '../lib/userPrefs';

const mount = () => render(<MemoryRouter><KeptHere /></MemoryRouter>);
const stored = KEPT_HERE.filter(i => i.kind === 'localStorage' || i.kind === 'sessionStorage');
const keyFor = (key: string) => (key.endsWith('*') ? `${key.slice(0, -1)}made-up` : key);

describe('what this browser keeps (G185, FU-3513)', () => {
  beforeEach(() => { localStorage.clear(); sessionStorage.clear(); });
  afterEach(() => { vi.restoreAllMocks(); vi.unstubAllGlobals(); window.history.pushState({}, '', '/'); });

  it('asks the server for nothing and draws every item in words, with whether it is here now', async () => {
    const asked = vi.fn();
    vi.stubGlobal('fetch', asked);
    localStorage.setItem('ws_tour_seen_v1', '1');
    mount();
    expect(screen.getAllByTestId('kept-item')).toHaveLength(KEPT_HERE.length);
    for (const i of KEPT_HERE) { expect(screen.getByText(i.name)).toBeInTheDocument(); expect(screen.getByText(i.what)).toBeInTheDocument(); }
    const tour = document.querySelector('[data-kept="ws_tour_seen_v1"]')!;
    await waitFor(() => expect(tour.textContent).toContain('Here now'));
    expect(screen.getAllByTestId('kept-now').filter(e => e.textContent === 'Here now')).toHaveLength(1);
    expect(document.querySelector('[data-kept="ws_draft_*"]')!.textContent).toContain('Not here now');
    expect(asked).not.toHaveBeenCalled();
  });

  it('clears every item once the words are typed, and leaves what is not this platform\'s', async () => {
    for (const i of stored) (i.kind === 'localStorage' ? localStorage : sessionStorage).setItem(keyFor(i.key), '{}');
    localStorage.setItem('another-site-tool', 'mine');
    mount();
    fireEvent.click(screen.getByTestId('kept-clear'));
    const clear = screen.getByRole('button', { name: /^Clear it/ });
    expect(clear).toBeDisabled();
    expect(localStorage.getItem('workstation_token')).not.toBeNull();
    fireEvent.change(screen.getByRole('textbox'), { target: { value: 'clear it' } });
    await act(async () => { fireEvent.click(clear); });
    await waitFor(() => expect(screen.getByTestId('kept-said').textContent).toContain('Cleared.'));
    expect(Object.keys(localStorage)).toEqual(['another-site-tool']);
    expect(Object.keys(sessionStorage)).toEqual([]);
  });

  it('takes the keyboard to the question and back to the button, never to nowhere (review 2)', async () => {
    mount();
    fireEvent.click(screen.getByTestId('kept-clear'));
    expect(screen.getByRole('dialog')).toHaveFocus();
    fireEvent.click(screen.getByRole('button', { name: /^Keep it/ }));
    expect(screen.getByTestId('kept-clear')).toHaveFocus();
    fireEvent.click(screen.getByTestId('kept-clear'));
    fireEvent.change(screen.getByRole('textbox'), { target: { value: 'clear it' } });
    await act(async () => { fireEvent.click(screen.getByRole('button', { name: /^Clear it/ })); });
    await waitFor(() => expect(screen.getByTestId('kept-said').textContent).toContain('Cleared.'));
    expect(screen.getByTestId('kept-clear')).toHaveFocus();
  });

  it('takes away the offline helper by its own script, and no other worker (review 2)', async () => {
    const gone: string[] = [];
    let here = ['/sw.js', '/another-tool.js'];
    const reg = (p: string) => ({ active: { scriptURL: `http://localhost${p}` }, unregister: async () => { gone.push(p); here = here.filter(x => x !== p); return true; } });
    Object.defineProperty(navigator, 'serviceWorker', { configurable: true, value: { getRegistrations: async () => here.map(reg) } });
    vi.stubGlobal('caches', { has: async () => false, delete: async () => true });
    try {
      const { left } = await clearKept();
      expect(gone).toEqual(['/sw.js']);
      expect(left).toEqual([]);
    } finally { Reflect.deleteProperty(navigator, 'serviceWorker'); }
  });

  it('names an item that would not go, and never says it was cleared', async () => {
    localStorage.setItem('ws_tour_seen_v1', '1');
    const real = Storage.prototype.removeItem;
    vi.spyOn(Storage.prototype, 'removeItem').mockImplementation(function (this: Storage, k: string) { if (k !== 'ws_tour_seen_v1') real.call(this, k); });
    mount();
    fireEvent.click(screen.getByTestId('kept-clear'));
    fireEvent.change(screen.getByRole('textbox'), { target: { value: 'clear it' } });
    await act(async () => { fireEvent.click(screen.getByRole('button', { name: /^Clear it/ })); });
    await waitFor(() => expect(screen.getByTestId('kept-said').textContent).toContain('Still here, and not cleared: The tour.'));
    expect(screen.getByTestId('kept-said').textContent).not.toContain('Cleared.');
  });

  it('keeps recent pages only once the person chose it, and removes them when they turn it off', () => {
    rememberOpened('law');
    expect(localStorage.getItem(recentsKey())).toBeNull();
    localStorage.setItem(recentsKey(), '["law"]');               // kept by an earlier version, unasked
    expect(readRecents()).toEqual([]);
    expect(localStorage.getItem(recentsKey())).toBeNull();
    mount();
    const box = screen.getByTestId('keep-recents');
    expect(box).not.toBeChecked();
    fireEvent.click(box);
    expect(getPrefs().keepRecents).toBe(true);
    rememberOpened('law');
    expect(readRecents()).toEqual(['law']);
    fireEvent.click(box);
    expect(localStorage.getItem(recentsKey())).toBeNull();
    rememberOpened('law');
    expect(readRecents()).toEqual([]);
  });

  it('clears the Genesis memory at a sign-out, and keeps no later answer for the person who left', () => {
    const token = (uid: string) => `x.${btoa(JSON.stringify({ sub: uid, uid }))}.x`;
    localStorage.setItem('workstation_token', token('one'));
    rememberGenesis({ idea: 'a made-up idea' });
    sessionStorage.setItem('ws_genesis_seed_1', '{}');
    sessionStorage.setItem('ws_draft_genesis-idea', '{}');
    sessionStorage.setItem('ws_draft_cockpit-converse:made-up', '{}');     // review 1
    const by = Object.keys(localStorage).find(k => k.startsWith('ws_genesis_memory_v1:'))!.slice('ws_genesis_memory_v1:'.length);
    forgetGenesisAtSignOut();
    localStorage.removeItem('workstation_token');
    expect(recallGenesis(by)).toBeNull();
    expect(Object.keys(sessionStorage)).toEqual([]);
    expect(rememberGenesis({ resultId: 'late' }, by)).toBe(false);
    expect(recallGenesis(by)).toBeNull();
    localStorage.setItem('workstation_token', token('one'));      // they sign in again: their own, kept as before
    expect(rememberGenesis({ idea: 'again' }, by)).toBe(true);
  });

  it('clears, and an answer still on its way for the person signed in then is not kept again (review 1)', async () => {
    localStorage.setItem('workstation_token', `x.${btoa(JSON.stringify({ sub: 'two', uid: 'two' }))}.x`);
    rememberGenesis({ idea: 'a made-up idea' });
    const by = Object.keys(localStorage).find(k => k.startsWith('ws_genesis_memory_v1:'))!.slice('ws_genesis_memory_v1:'.length);
    await clearKept();
    expect(rememberGenesis({ resultId: 'late' }, by)).toBe(false);
    expect(Object.keys(localStorage)).toEqual([]);
  });

  it('is never sent away from to sign in, nor is the accessibility page', () => {
    expect([openPage('/Kept-In-Your-Browser/'), openPage('/accessibility'), openPage('/accessibility/x'), openPage('/settings')])
      .toEqual([true, true, false, false]);
    localStorage.setItem('workstation_token', 'held');
    window.history.pushState({}, '', '/accessibility');
    goToSignIn(true);
    expect(window.location.pathname).toBe('/accessibility');
    expect(localStorage.getItem('workstation_token')).toBe('held');
  });
});
