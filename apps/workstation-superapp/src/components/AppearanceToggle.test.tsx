// W2402 (P11.5; merged round D02) - THE APPEARANCE SWITCH AND ITS HOLD, rendered. The light theme and the switch open
// only where the server says the light theme's hold opens for the account signed in (GET /api/v1/appearance/hold, stood
// in here by a fetch that answers open or held); held, nothing is drawn and a stored light resolves dark. Open, the
// switch is a button with a menu of three radio items (Light, Dark, Follow this device) worked by the keyboard alone.
// jsdom; matchMedia and the server's answer stood in; no class of any page is read.
import { act, fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { AppearanceToggle } from './AppearanceToggle';
import { ThemeProvider, useTheme } from '../theme/ThemeContext';
import { APPEARANCE_KEY } from '../theme/appearanceKey';

const HOLD = '/api/v1/appearance/hold';
let asked = 0;
function holdAnswers(open: boolean | 'unread') {
  asked = 0;
  vi.stubGlobal('fetch', vi.fn(async (url: string) => {
    if (String(url).endsWith(HOLD)) asked++;
    if (open === 'unread') throw new Error('not reachable in this test');
    return { ok: true, status: 200, statusText: 'OK',
      json: async () => ({ hold: 'H00', open, said: open ? 'Review access: not released to the public' : 'held' }) } as unknown as Response;
  }));
}
let seen: ReturnType<typeof useTheme> | null = null;
function Probe() { seen = useTheme(); return <span>{seen.resolved}</span>; }
const page = () => render(<ThemeProvider><AppearanceToggle /><Probe /></ThemeProvider>);

beforeEach(() => {
  localStorage.clear(); seen = null; delete document.documentElement.dataset.appearance;
  window.matchMedia = vi.fn(() => ({ matches: true, media: '', addEventListener: () => undefined, removeEventListener: () => undefined })) as unknown as typeof window.matchMedia;
});
afterEach(() => { vi.restoreAllMocks(); vi.unstubAllGlobals(); localStorage.clear(); });

describe('W2402 V1: the switch is drawn only where the hold opens', () => {
  it('held: the hold is read and nothing is drawn; not read: nothing is drawn', async () => {
    holdAnswers(false);
    page();
    await waitFor(() => expect(asked).toBe(1));
    await act(async () => { await Promise.resolve(); });
    expect(screen.queryByTestId('appearance-toggle')).toBeNull();
    expect(seen!.available).toEqual(['dark']);
  });
  it('a hold that cannot be read is held', async () => {
    holdAnswers('unread');
    page();
    await act(async () => { await Promise.resolve(); await Promise.resolve(); });
    expect(screen.queryByTestId('appearance-toggle')).toBeNull();
  });
  it('open: a button with a menu of three radio items, worked by the keyboard alone', async () => {
    holdAnswers(true);
    page();
    await waitFor(() => expect(screen.queryByTestId('appearance-toggle')).not.toBeNull());
    const button = screen.getByTestId('appearance-toggle');
    expect(button.getAttribute('aria-haspopup')).toBe('menu');
    expect(button.getAttribute('aria-expanded')).toBe('false');
    button.focus();
    fireEvent.keyDown(button, { key: 'ArrowDown' });
    const items = screen.getAllByRole('menuitemradio');
    expect(items.map(i => i.textContent)).toEqual(['Light', 'Dark', 'Follow this device']);
    expect(items.map(i => i.getAttribute('aria-checked'))).toEqual(['false', 'true', 'false']);
    expect(button.getAttribute('aria-expanded')).toBe('true');
    await waitFor(() => expect(document.activeElement).toBe(items[1]));
    fireEvent.keyDown(items[1], { key: 'ArrowUp' });
    await waitFor(() => expect(document.activeElement).toBe(screen.getAllByRole('menuitemradio')[0]));
    fireEvent.keyDown(document.activeElement!, { key: 'Enter' });
    await waitFor(() => expect(document.documentElement.dataset.appearance).toBe('light'));
    expect(screen.queryByTestId('appearance-menu')).toBeNull();
    expect(document.activeElement).toBe(button);
    expect(JSON.parse(localStorage.getItem(APPEARANCE_KEY)!).appearance).toBe('light');
    //  Escape closes it without a change; End then Space chooses the last
    fireEvent.keyDown(button, { key: 'ArrowDown' });
    fireEvent.keyDown(document.activeElement!, { key: 'Escape' });
    expect(screen.queryByTestId('appearance-menu')).toBeNull();
    fireEvent.keyDown(button, { key: 'ArrowDown' });
    fireEvent.keyDown(document.activeElement!, { key: 'End' });
    await waitFor(() => expect(document.activeElement?.textContent).toBe('Follow this device'));
    fireEvent.keyDown(document.activeElement!, { key: ' ' });
    await waitFor(() => expect(seen!.appearance).toBe('system'));
    //  a press outside closes it without a change; a press inside it does not (review of D02)
    fireEvent.keyDown(button, { key: 'ArrowDown' });
    fireEvent.pointerDown(screen.getAllByRole('menuitemradio')[0]);
    expect(screen.queryByTestId('appearance-menu')).not.toBeNull();
    fireEvent.pointerDown(document.body);
    await waitFor(() => expect(screen.queryByTestId('appearance-menu')).toBeNull());
    expect(seen!.appearance).toBe('system');
  });
});

describe('W2402 V2: a stored light under a closed hold resolves dark', () => {
  it('held: the stored light is drawn dark; open: the same stored light is drawn light', async () => {
    localStorage.setItem(APPEARANCE_KEY, JSON.stringify({ v: 1, appearance: 'light' }));
    holdAnswers(false);
    const first = page();
    await waitFor(() => expect(asked).toBe(1));
    expect([seen!.appearance, seen!.resolved]).toEqual(['light', 'dark']);
    expect(document.documentElement.dataset.appearance).toBe('dark');
    expect(document.documentElement.style.colorScheme).toBe('dark');
    first.unmount();
    holdAnswers(true);
    page();
    await waitFor(() => expect(document.documentElement.dataset.appearance).toBe('light'));
    expect(document.documentElement.style.colorScheme).toBe('light');
  });
});
