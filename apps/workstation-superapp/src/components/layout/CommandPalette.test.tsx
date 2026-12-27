// W2407 (merged round D05, P11.13) - the palette opens pages and nothing else. Mounted with the session route answering
// made-up accounts (an ordinary account, an administrator, one of the Owner's review accounts, by the token stored when
// it is asked; no other route is served, and none is asked): it lists what the navigation registry admits for the
// account, as the sidebar admits it (an administrator's page only to an administrator); a held page apart, with its
// hold's sentence; it filters by the pages' labels alone; Enter opens a page; Escape gives focus back; the recents of
// one sign-in are never shown under another and are gone at sign-out.
import { act, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import React, { useState } from 'react';
import { MemoryRouter, useLocation } from 'react-router-dom';
import { afterAll, afterEach, beforeAll, describe, expect, it, vi } from 'vitest';

import { CommandPalette } from './CommandPalette';
import { clearToken, setToken } from '../../lib/auth';
import { paletteFor } from '../../lib/navRegistry';
import { RECENTS_PREFIX } from '../../lib/recents';
import { setPrefs } from '../../lib/userPrefs';
import type { WhoAmI } from '../../lib/auth';

const ME = '/api/v1/auth/me';
//  made-up tokens that say which made-up account they were issued to (lib/sameSignIn.ts accountOf reads uid)
const token = (uid: string) => `w2407.${btoa(JSON.stringify({ uid }))}.made-up`;
const A = token('w2407-made-up-a');
const B = token('w2407-made-up-b');
const ADMIN = token('w2407-made-up-admin');
const REVIEW = token('w2407-made-up-review');
const BODY: Record<string, unknown> = {
  [A]: { user_id: 'w2407-made-up-a', username: 'w2407-made-up-a', role: 'user' },
  [B]: { user_id: 'w2407-made-up-b', username: 'w2407-made-up-b', role: 'user' },
  [ADMIN]: { user_id: 'w2407-made-up-admin', username: 'w2407-made-up-admin', role: 'admin' },
  [REVIEW]: { user_id: 'w2407-made-up-review', username: 'w2407-made-up-review', role: 'reviewer',
    review_account: { kind: 'reviewer', mode: 'adult' } },
};

function serve() {
  const asked: string[] = [];
  vi.stubGlobal('fetch', vi.fn(async (url: string) => {
    asked.push(url);
    if (url !== ME) return { ok: false, status: 404, json: async () => ({ detail: `not served in this test: ${url}` }) };
    const t = localStorage.getItem('workstation_token');
    if (!t || !BODY[t]) return { ok: false, status: 401, json: async () => ({ detail: 'Not authenticated' }) };
    return { ok: true, status: 200, json: async () => BODY[t] };
  }));
  return asked;
}

const Where = () => <p role="note" aria-label="where">{useLocation().pathname}</p>;
const Harness = () => {
  const [open, setOpen] = useState(false);
  return (<><button type="button">Somewhere on the page</button><CommandPalette open={open} setOpen={setOpen} setActiveTab={() => undefined} /><Where /></>);
};
const mount = () => render(<MemoryRouter initialEntries={['/settings']}><Harness /></MemoryRouter>);
const openPalette = () => act(() => { fireEvent.keyDown(document, { key: 'k', ctrlKey: true }); });
const dialog = () => screen.getByRole('dialog', { name: 'Find a page' });
const rows = (prefix: string) => Array.from(dialog().querySelectorAll(`[data-nav-row^="${prefix}"]`))
  .map(n => (n.getAttribute('data-nav-row') ?? '').slice(prefix.length));
const signIn = (t: string) => act(() => setToken(t));
const recentKeys = () => Object.keys(localStorage).filter(k => k.startsWith(RECENTS_PREFIX));

//  jsdom draws no layout: nothing to scroll, and no size to observe (cmdk asks both)
const scroll = Element.prototype.scrollIntoView;
const hadObserver = 'ResizeObserver' in globalThis;
beforeAll(() => {
  Element.prototype.scrollIntoView = () => undefined;
  if (!hadObserver) (globalThis as any).ResizeObserver = class { observe() {} unobserve() {} disconnect() {} };
});
afterAll(() => {
  Element.prototype.scrollIntoView = scroll;
  if (!hadObserver) delete (globalThis as any).ResizeObserver;
});

describe('the palette (W2407)', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    vi.restoreAllMocks();
    localStorage.clear();
  });

  it('lists for an account that is not an administrator no administrator\'s page, and for an administrator each, as the sidebar decides them', async () => {
    serve();
    signIn(A);
    mount();
    openPalette();
    await waitFor(() => expect(rows('page:')).toContain('law'));
    const user: WhoAmI = { mode: 'authenticated', username: 'w2407-made-up-a', role: 'user' };
    expect(rows('page:')).toEqual(paletteFor(user).sections.flatMap(s => s.entries.map(e => e.id)));
    for (const id of ['accounts', 'admin-console', 'organism', 'sovereign-evolution', 'feedback-inbox', 'sole-trader', 'admin'])
      expect([id, rows('page:').includes(id) || rows('held:').includes(id)]).toEqual([id, false]);
    act(() => { fireEvent.keyDown(dialog(), { key: 'Escape' }); });
    signIn(ADMIN);
    openPalette();
    await waitFor(() => expect(rows('page:')).toContain('accounts'));
    const admin: WhoAmI = { mode: 'authenticated', username: 'w2407-made-up-admin', role: 'admin' };
    expect(rows('page:')).toEqual(paletteFor(admin).sections.flatMap(s => s.entries.map(e => e.id)));
    expect(rows('page:')).toContain('admin-console');
    //  Entity Control's address shows no page: listed apart, with its sentence, and not offered to open
    const planned = dialog().querySelector('[data-nav-row="held:admin"]')!;
    expect(planned.textContent).toContain('Not built yet: the address /admin opens the home page');
    expect(planned.getAttribute('aria-disabled')).toBe('true');
    //  review 1 (2026-12-05) - a page not built that has a page of its own (CoE Hub was in the sidebar before W2407) is
    //  listed apart with its sentence and still opens: the page audit moved it to the finder, not out of reach
    const coe = dialog().querySelector('[data-nav-row="held:coe"]')!;
    expect(coe.textContent).toContain('Not built yet: no centre of excellence exists');
    expect(coe.getAttribute('aria-disabled')).toBe('false');
    act(() => { fireEvent.click(coe); });
    await waitFor(() => expect(screen.getByRole('note', { name: 'where' }).textContent).toBe('/coe'));
    expect(screen.queryByRole('dialog')).toBeNull();
  });

  it('lists a held page apart with its hold\'s sentence, and a review account finds it among its pages', async () => {
    serve();
    signIn(A);
    mount();
    openPalette();
    await waitFor(() => expect(rows('held:')).toContain('my-week'));
    expect(within(dialog()).getByText('Held or not built yet')).toBeInTheDocument();
    expect(dialog().querySelector('[data-nav-row="held:my-week"]')!.textContent).toContain(
      'Held (H07): my week, the wellbeing record. Built, held from the public, open for the Owner\'s review accounts; '
      + 'it opens to the public when the solicitor has read the DPIA and the Owner\'s dated release.');
    expect(rows('page:')).not.toContain('my-week');
    act(() => { fireEvent.keyDown(dialog(), { key: 'Escape' }); });
    signIn(REVIEW);
    openPalette();
    await waitFor(() => expect(rows('page:')).toContain('my-week'));
    expect(rows('held:')).not.toContain('my-week');
  });

  it('filters by the label alone; Enter opens the page and asks for nothing', async () => {
    const asked = serve();
    signIn(A);
    mount();
    openPalette();
    await waitFor(() => expect(rows('page:')).toContain('care'));
    const input = screen.getByRole('combobox');
    fireEvent.change(input, { target: { value: 'qep' } });                 // an id, not a label: nothing found
    await waitFor(() => expect(within(dialog()).getByText('No page has that name.')).toBeInTheDocument());
    fireEvent.change(input, { target: { value: '/law' } });                // an address, not a label: nothing found
    await waitFor(() => expect(rows('page:')).toEqual([]));
    fireEvent.change(input, { target: { value: 'law' } });
    await waitFor(() => expect(rows('page:')).toEqual(['law']));
    expect(rows('page:')).not.toContain('care');
    act(() => { fireEvent.keyDown(input, { key: 'Enter' }); });
    await waitFor(() => expect(screen.getByRole('note', { name: 'where' }).textContent).toBe('/law'));
    expect(screen.queryByRole('dialog')).toBeNull();
    expect(asked.filter(u => u !== ME)).toEqual([]);
    expect(document.body.textContent ?? '').not.toMatch(/command/i);
  });

  it('gives focus back to where it was when Escape closes it', async () => {
    serve();
    mount();
    const before = screen.getByRole('button', { name: 'Somewhere on the page' });
    before.focus();
    openPalette();
    await waitFor(() => expect(document.activeElement).toBe(screen.getByRole('combobox')));
    act(() => { fireEvent.keyDown(dialog(), { key: 'Escape' }); });
    expect(screen.queryByRole('dialog')).toBeNull();
    expect(document.activeElement).toBe(before);
  });

  it('keeps the recents of a sign-in under it alone, and none survives its sign-out', async () => {
    serve();
    signIn(A);
    setPrefs({ keepRecents: true });                                       // G185: kept only once the person chose it
    mount();
    openPalette();
    await waitFor(() => expect(rows('page:')).toContain('law'));
    act(() => { fireEvent.click(dialog().querySelector('[data-nav-row="page:law"]')!); });
    openPalette();
    await waitFor(() => expect(rows('recent:')).toEqual(['law']));
    expect(within(dialog()).getByText('Recent')).toBeInTheDocument();
    expect(JSON.parse(localStorage.getItem(recentKeys()[0])!)).toEqual(['law']);   // page ids only
    act(() => { fireEvent.keyDown(dialog(), { key: 'Escape' }); });
    signIn(B);                                                             // another person signs in over A
    expect(recentKeys()).toEqual([]);
    setPrefs({ keepRecents: true });
    openPalette();
    await waitFor(() => expect(rows('page:')).toContain('care'));
    expect(rows('recent:')).toEqual([]);
    act(() => { fireEvent.click(dialog().querySelector('[data-nav-row="page:care"]')!); });
    expect(recentKeys().length).toBe(1);
    act(() => clearToken());                                               // B signs out
    expect(recentKeys()).toEqual([]);
    signIn(A);
    setPrefs({ keepRecents: true });
    openPalette();
    await waitFor(() => expect(rows('page:')).toContain('law'));
    expect(rows('recent:')).toEqual([]);
  });
});
