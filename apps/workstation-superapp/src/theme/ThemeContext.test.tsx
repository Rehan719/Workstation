// W2401 (P11.4) - ONE APPEARANCE STATE: the dead "legacy/advanced" theme migrated to what each person saw (dark), the
// choice kept in the person's preferences and mirrored for the pre-paint script, a refused storage holding the choice
// for the visit with its reason said, 'system' following the device's own setting, another tab's choice applied, a
// change that never remounts what is open, and the sign-in page drawn inside it. jsdom with matchMedia and storage
// stood in; nothing here reads anything but the stated choice and the device's colour-scheme setting. W2402 (P11.5):
// the root's colour scheme is declared beside the attribute (the light theme's hold: AppearanceToggle.test.tsx).
import { act, fireEvent, render, screen, waitFor } from '@testing-library/react';
import React from 'react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';

import { ThemeProvider, useTheme, type Appearance } from './ThemeContext';
import {
  APPEARANCE_AVAILABLE, APPEARANCE_DEFAULT, APPEARANCE_KEY, APPEARANCE_VERSION, LEGACY_THEME_KEY,
} from './appearanceKey';
import { USER_PREFS_KEY, getPrefs } from '../lib/userPrefs';
import { Login } from '../pages/Login';

const ALL: Appearance[] = ['light', 'dark', 'system'];
const root = () => document.documentElement;

//  the device's colour-scheme setting, stood in: matches and the listeners a change is told to
function standInDevice(dark: boolean) {
  const listeners = new Set<(e: { matches: boolean }) => void>();
  const mq = {
    get matches() { return dark; },
    media: '(prefers-color-scheme: dark)',
    addEventListener: (_: string, fn: (e: { matches: boolean }) => void) => { listeners.add(fn); },
    removeEventListener: (_: string, fn: (e: { matches: boolean }) => void) => { listeners.delete(fn); },
  };
  vi.stubGlobal('matchMedia', vi.fn(() => mq));
  window.matchMedia = vi.fn(() => mq) as unknown as typeof window.matchMedia;
  return { change(next: boolean) { dark = next; act(() => { listeners.forEach(fn => fn({ matches: next })); }); } };
}

let seen: ReturnType<typeof useTheme> | null = null;
function Probe() { seen = useTheme(); return <span>{seen.resolved}</span>; }

beforeEach(() => { localStorage.clear(); seen = null; delete root().dataset.appearance; root().style.colorScheme = ''; });
afterEach(() => { vi.restoreAllMocks(); vi.unstubAllGlobals(); localStorage.clear(); });

describe('W2401 V1: the dead theme is migrated to what each person saw', () => {
  for (const [label, stored] of [['legacy', 'legacy'], ['advanced', 'advanced'], ['garbage', '{not json']] as const) {
    it(`a stored '${label}' becomes dark and the old key is removed`, () => {
      localStorage.setItem(LEGACY_THEME_KEY, stored);
      render(<ThemeProvider><Probe /></ThemeProvider>);
      expect(seen!.appearance).toBe('dark');
      expect(seen!.resolved).toBe('dark');
      expect(root().dataset.appearance).toBe('dark');
      expect(localStorage.getItem(LEGACY_THEME_KEY)).toBeNull();
      expect(JSON.parse(localStorage.getItem(APPEARANCE_KEY)!)).toEqual({ v: APPEARANCE_VERSION, appearance: 'dark' });
    });
  }
  //  CHANGED ON PURPOSE (2026-12-12, the Owner: "i want the light mode to be default"): nothing stored is light
  it('nothing stored is light, and a garbage mirror is read as no choice', () => {
    render(<ThemeProvider><Probe /></ThemeProvider>);
    expect([seen!.appearance, seen!.resolved, APPEARANCE_DEFAULT]).toEqual(['light', 'light', 'light']);
    localStorage.setItem(APPEARANCE_KEY, '{garbage');
    act(() => { window.dispatchEvent(new CustomEvent('ws:user-prefs')); });
    expect(seen!.resolved).toBe('light');
    //  W2402 (P11.5; FU-2191's fix): the root declares the colour scheme it resolves to, beside data-appearance
    expect(root().style.colorScheme).toBe('light');
  });
  it('the deprecated names map to dark and nothing offers light or system yet', () => {
    render(<ThemeProvider><Probe /></ThemeProvider>);
    expect(seen!.theme).toBe('dark');
    expect(APPEARANCE_AVAILABLE).toEqual(['dark']);
    act(() => { seen!.setAppearance('system'); });
    //  CHANGED ON PURPOSE (2026-12-12): what is drawn with nothing chosen is the default, light
    expect([seen!.appearance, seen!.resolved]).toEqual(['light', 'light']);
    expect(getPrefs().appearance).toBeUndefined();
  });
});

describe('W2401 V2: storage refused', () => {
  //  CHANGED ON PURPOSE (2026-12-12): the default drawn is light; the choice made for the visit is dark
  it('on read and on write: light is drawn, nothing is thrown, and the reason is said', () => {
    vi.spyOn(Storage.prototype, 'getItem').mockImplementation(() => { throw new Error('refused'); });
    vi.spyOn(Storage.prototype, 'setItem').mockImplementation(() => { throw new Error('refused'); });
    vi.spyOn(Storage.prototype, 'removeItem').mockImplementation(() => { throw new Error('refused'); });
    expect(() => render(<ThemeProvider available={ALL}><Probe /></ThemeProvider>)).not.toThrow();
    expect(seen!.resolved).toBe('light');
    expect(seen!.storageSaid).toMatch(/refused its storage/);
    expect(() => act(() => { seen!.setAppearance('dark'); })).not.toThrow();
    //  the choice holds for the visit
    expect([seen!.appearance, seen!.resolved]).toEqual(['dark', 'dark']);
    expect(seen!.storageSaid).toMatch(/for this visit only/);
  });
});

describe('W2401 V3: follow this device', () => {
  it('system follows a change of the device\'s colour-scheme setting', () => {
    const device = standInDevice(true);
    render(<ThemeProvider available={ALL}><Probe /></ThemeProvider>);
    act(() => { seen!.setAppearance('system'); });
    expect(seen!.resolved).toBe('dark');
    device.change(false);
    expect(seen!.resolved).toBe('light');
    expect(root().dataset.appearance).toBe('light');
    expect(root().style.colorScheme).toBe('light');
    device.change(true);
    expect(root().dataset.appearance).toBe('dark');
    expect(root().style.colorScheme).toBe('dark');
  });
  //  CHANGED ON PURPOSE (2026-12-12): the default it falls to is light, and the device here says dark
  it('while system is not available it resolves to the default, light, whatever the device says', () => {
    standInDevice(true);
    localStorage.setItem(APPEARANCE_KEY, JSON.stringify({ v: 1, appearance: 'system' }));
    render(<ThemeProvider><Probe /></ThemeProvider>);
    expect([seen!.appearance, seen!.resolved]).toEqual(['system', 'light']);
  });
});

describe('W2401 V4: another tab', () => {
  it('a storage event for the mirror or the preferences applies the other tab\'s choice', () => {
    render(<ThemeProvider available={ALL}><Probe /></ThemeProvider>);
    localStorage.setItem(USER_PREFS_KEY, JSON.stringify({ appearance: 'light' }));
    act(() => { window.dispatchEvent(new StorageEvent('storage', { key: USER_PREFS_KEY })); });
    expect([seen!.appearance, root().dataset.appearance]).toEqual(['light', 'light']);
    localStorage.setItem(USER_PREFS_KEY, JSON.stringify({}));
    localStorage.setItem(APPEARANCE_KEY, JSON.stringify({ v: 1, appearance: 'dark' }));
    act(() => { window.dispatchEvent(new StorageEvent('storage', { key: APPEARANCE_KEY })); });
    expect([seen!.appearance, root().dataset.appearance]).toEqual(['dark', 'dark']);
  });
  it('the choice is the person\'s preference, so a workspace adopted at sign-in carries it', () => {
    render(<ThemeProvider available={ALL}><Probe /></ThemeProvider>);
    act(() => { seen!.setAppearance('light'); });
    expect(getPrefs().appearance).toBe('light');
    expect(JSON.parse(localStorage.getItem(APPEARANCE_KEY)!)).toEqual({ v: 1, appearance: 'light' });
    localStorage.setItem(USER_PREFS_KEY, JSON.stringify({ appearance: 'dark' }));
    act(() => { window.dispatchEvent(new CustomEvent('ws:user-prefs')); });
    expect(seen!.appearance).toBe('dark');
    expect(JSON.parse(localStorage.getItem(APPEARANCE_KEY)!)).toEqual({ v: 1, appearance: 'dark' });
  });
});

describe('W2401 V5: a change never remounts what is open', () => {
  it('a typed draft and an open details element survive three changes', () => {
    let mounts = 0;
    function Work() {
      React.useEffect(() => { mounts += 1; }, []);
      return (<div><textarea aria-label="draft" defaultValue="" /><details><summary>more</summary>inside</details></div>);
    }
    render(<ThemeProvider available={ALL}><Probe /><Work /></ThemeProvider>);
    const draft = screen.getByLabelText('draft') as HTMLTextAreaElement;
    fireEvent.change(draft, { target: { value: 'a made-up draft, typed and not saved' } });
    const panel = screen.getByText('more').closest('details') as HTMLDetailsElement;
    panel.open = true;
    for (const a of ['light', 'system', 'dark'] as Appearance[]) act(() => { seen!.setAppearance(a); });
    expect(screen.getByLabelText('draft')).toBe(draft);
    expect(draft.value).toBe('a made-up draft, typed and not saved');
    expect(screen.getByText('more').closest('details')).toBe(panel);
    expect(panel.open).toBe(true);
    expect(mounts).toBe(1);
  });
});

describe('W2401 V6: the sign-in page is drawn inside the appearance', () => {
  it('Login renders inside the provider with the attribute set', async () => {
    vi.stubGlobal('fetch', vi.fn(async (url: string) => ({ ok: false, status: 404, statusText: '',
      json: async () => ({ detail: `not served in this test: ${url}` }) }) as unknown as Response));
    render(<ThemeProvider><MemoryRouter><Login /></MemoryRouter></ThemeProvider>);
    await waitFor(() => expect(screen.getByPlaceholderText('Username')).toBeTruthy());
    //  CHANGED ON PURPOSE (2026-12-12): nothing chosen draws the default, light
    expect(root().dataset.appearance).toBe('light');
    expect(root().style.colorScheme).toBe('light');
  });
});

describe('W2401: the pre-paint script and the module share one key and one default', () => {
  it('index.html carries them as appearanceKey.ts says, before the module entry, with nothing dynamic in it', () => {
    const html = readFileSync(join(__dirname, '..', '..', 'index.html'), 'utf-8');
    const script = /<script>([\s\S]*?)<\/script>/.exec(html)![1];
    expect(html.indexOf('<script>')).toBeLessThan(html.indexOf('<script type="module"'));
    expect(html.indexOf('<script>')).toBeLessThan(html.indexOf('</head>'));
    expect(script).toContain(`var key = '${APPEARANCE_KEY}', version = ${APPEARANCE_VERSION}, fallback = '${APPEARANCE_DEFAULT}', available = [${APPEARANCE_AVAILABLE.map(a => `'${a}'`).join(', ')}];`);
    expect(script).toContain(`'${LEGACY_THEME_KEY}'`);
    expect(script).not.toMatch(/\$\{|`|%[A-Z_]+%|\{\{/);
  });
});
