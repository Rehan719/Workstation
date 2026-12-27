// W2407 (merged round D05, P11.13) - the main navigation by keyboard, and its way into the palette. Mounted with the
// session route answering sign-in off (the one person, made up here; no other route is served or asked): the arrow
// keys move between the sections' buttons, Home and End to the first and the last; Enter opens a section and says so
// (aria-expanded); a page opened from a section is kept among this sign-in's recents; "Find a page" asks the palette
// to open (the event the palette listens for).
import { act, fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { Sidebar } from './Sidebar';
import { OPEN_PALETTE_EVENT } from '../../lib/navRegistry';
import { readRecents } from '../../lib/recents';
import { setPrefs } from '../../lib/userPrefs';

const ME = '/api/v1/auth/me';
const serve = () => vi.stubGlobal('fetch', vi.fn(async (url: string) => (url === ME
  ? { ok: true, status: 200, json: async () => ({ auth_enabled: false, message: 'Single-user mode — no auth required.' }) }
  : { ok: false, status: 404, json: async () => ({ detail: `not served in this test: ${url}` }) })));
const mount = () => render(<MemoryRouter><Sidebar activeTab="dashboard" setActiveTab={() => undefined} /></MemoryRouter>);

describe('Sidebar, by keyboard (W2407)', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    vi.restoreAllMocks();
    localStorage.clear();
  });

  it('moves between the sections with the arrow keys, Home and End, and opens one with Enter', async () => {
    serve();
    setPrefs({ keepRecents: true });            // G185: recent pages are kept only once the person chose it
    mount();
    await waitFor(() => expect(screen.getByRole('button', { name: 'Administration' })).toBeInTheDocument());
    const nav = screen.getByRole('navigation', { name: 'Main navigation' });
    const home = screen.getByRole('button', { name: 'Home' });
    home.focus();
    fireEvent.keyDown(nav, { key: 'ArrowDown' });
    expect(document.activeElement).toBe(screen.getByRole('button', { name: 'Work and organisation' }));
    fireEvent.keyDown(nav, { key: 'End' });
    expect(document.activeElement).toBe(screen.getByRole('button', { name: 'Administration' }));
    fireEvent.keyDown(nav, { key: 'ArrowUp' });
    expect(document.activeElement).toBe(screen.getByRole('button', { name: 'Settings and governance' }));
    fireEvent.keyDown(nav, { key: 'Home' });
    expect(document.activeElement).toBe(home);
    expect(home.getAttribute('aria-expanded')).toBe('false');
    fireEvent.click(home);                      // a button's Enter and Space are its click
    expect(home.getAttribute('aria-expanded')).toBe('true');
    fireEvent.keyDown(nav, { key: 'ArrowDown' });
    expect(document.activeElement).toBe(screen.getByRole('button', { name: 'Dashboard' }));
    fireEvent.click(screen.getByRole('button', { name: 'My Work' }));
    expect(readRecents()).toEqual(['my-work']);
    expect(screen.queryByRole('button', { name: 'My week' })).toBeNull();   // held (H07): sign-in off keeps nothing
  });

  it('asks the palette to open from "Find a page"', async () => {
    serve();
    const asked = vi.fn();
    window.addEventListener(OPEN_PALETTE_EVENT, asked);
    mount();
    fireEvent.click(screen.getByTestId('nav-find-page'));
    expect(asked).toHaveBeenCalledTimes(1);
    window.removeEventListener(OPEN_PALETTE_EVENT, asked);
    await act(async () => undefined);
  });
});
