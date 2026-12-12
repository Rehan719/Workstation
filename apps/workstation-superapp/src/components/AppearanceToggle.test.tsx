// W2402 (P11.5; merged round D02) - THE APPEARANCE SWITCH AND ITS HOLD, rendered. The light theme and the switch open
// only where the server says the light theme's hold opens for the account signed in (GET /api/v1/appearance/hold, stood
// in here by a fetch that answers open or held); held, nothing is drawn and a stored system resolves to the default,
// light (the Owner's default, 2026-12-12), never to the device's setting. Open, the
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
    //  CHANGED ON PURPOSE (2026-12-12, the Owner's light default): nothing chosen is Light, so the menu opens on it
    //  and ArrowDown then Enter chooses Dark
    expect(items.map(i => i.getAttribute('aria-checked'))).toEqual(['true', 'false', 'false']);
    expect(button.getAttribute('aria-expanded')).toBe('true');
    await waitFor(() => expect(document.activeElement).toBe(items[0]));
    fireEvent.keyDown(items[0], { key: 'ArrowDown' });
    await waitFor(() => expect(document.activeElement).toBe(screen.getAllByRole('menuitemradio')[1]));
    fireEvent.keyDown(document.activeElement!, { key: 'Enter' });
    await waitFor(() => expect(document.documentElement.dataset.appearance).toBe('dark'));
    expect(screen.queryByTestId('appearance-menu')).toBeNull();
    expect(document.activeElement).toBe(button);
    expect(JSON.parse(localStorage.getItem(APPEARANCE_KEY)!).appearance).toBe('dark');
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

//  CHANGED ON PURPOSE (2026-12-12, the Owner's light default): a choice the hold does not offer resolves to the default,
//  now light, so the held case is told apart by a stored system on a device that says dark (beforeEach's matchMedia)
describe('W2402 V2: a stored system under a closed hold resolves to the default, light', () => {
  it('held: the stored system is drawn light; open: the same stored system follows the device, dark', async () => {
    localStorage.setItem(APPEARANCE_KEY, JSON.stringify({ v: 1, appearance: 'system' }));
    holdAnswers(false);
    const first = page();
    await waitFor(() => expect(asked).toBe(1));
    expect([seen!.appearance, seen!.resolved]).toEqual(['system', 'light']);
    expect(document.documentElement.dataset.appearance).toBe('light');
    expect(document.documentElement.style.colorScheme).toBe('light');
    first.unmount();
    holdAnswers(true);
    page();
    await waitFor(() => expect(document.documentElement.dataset.appearance).toBe('dark'));
    expect(document.documentElement.style.colorScheme).toBe('dark');
  });
});
