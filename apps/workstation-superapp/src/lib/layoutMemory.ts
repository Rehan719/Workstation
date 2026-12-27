// W2406 (merged round G12, D04; P11.12 clause 3) - THE SHELL'S LAYOUT, KEPT FOR THE SIGN-IN THAT MADE IT.
//
// What is kept: the navigation's share of the width, the dock's width, whether the dock is folded to its rail, the
// dock's tab and the footer's height. Nothing else: never a page, a record, a draft, an address or a name.
//
// Where: under a key of the sign-in held now, ws:layout:<the account the stored token was issued to> (lib/sameSignIn.ts
// accountOf, the one reader of a token), or ws:layout:signed-out with no token, exactly as lib/recents.ts keeps the
// palette's recents. Every read and every write first removes every other sign-in's layout, and the shell asks
// forgetOtherLayouts at each change of who is signed in (ws:identity, which setToken and clearToken dispatch, and
// another tab's change of the token): so a sign-out clears the last person's layout, and another sign-in never reads
// it. A reset removes this sign-in's layout and draws the defaults. Browser storage refused: nothing is kept.
//
// Held (H41, with the light theme and its switch; MQ29, ruled 4 Dec): saved layouts and focus mode open only where the
// appearance hold opens for the account signed in (the server's answer, read once by theme/ThemeContext.tsx; the
// provider offers light only then). Everywhere else the shell's layout lives for the visit only: it is never written,
// and nothing kept before is read.
import { useEffect, useState } from 'react';
import { getToken } from './auth';
import { accountOf } from './sameSignIn';
import { silenceIsRight } from '../components/ReadFailures';
import { useThemeIfProvided } from '../theme/ThemeContext';
import { getPrefs } from './userPrefs';

export const LAYOUT_PREFIX = 'ws:layout:';

/** The dock's tabs: the avatar conversation, the history, the channels and the in-house assistant. */
export type DockTabId = 'assistant' | 'projects' | 'channels' | 'agents';
export const DOCK_TABS: DockTabId[] = ['assistant', 'projects', 'channels', 'agents'];

export interface ShellLayout {
  sidebar: number | null;        // the navigation's share of the shell's width, in percent (null: the default)
  dockWidth: number | null;      // the dock's width in px, as the person set it (null: the default, a CSS clamp)
  dockCollapsed: boolean;        // folded to its 56px rail
  dockTab: DockTabId;
  footer: number;                // the footer's height in px
}

export const DEFAULT_LAYOUT: ShellLayout = { sidebar: null, dockWidth: null, dockCollapsed: false, dockTab: 'assistant',
                                             footer: 96 };

/** G143 (P6.2 clause 4) - the layout the person chose in Settings, worked out from what they stated and nothing else
 *  (a change of who is signed in removes the last person's preferences first: lib/auth.ts setToken and clearToken). */
export function statedLayout(): 'simple' | 'standard' {
  return (getPrefs() as { layout?: unknown }).layout === 'simple' ? 'simple' : 'standard';
}

/** Where the shell starts with nothing kept: the defaults, with the dock folded to its rail where the person chose the
 *  simple layout. Presentation only: the dock opens by hand as before, and what is kept for a sign-in still wins. */
export function startLayout(): ShellLayout {
  return { ...DEFAULT_LAYOUT, dockCollapsed: statedLayout() === 'simple' };
}

/** The part of the key that names the sign-in held now. */
function signedInAs(): string {
  const token = getToken();
  return token ? (accountOf(token) ?? 'account-not-read') : 'signed-out';
}

/** The key of the sign-in held now. */
export function layoutKey(): string {
  return LAYOUT_PREFIX + signedInAs();
}

/** Remove every sign-in's layout but the one held now. */
export function forgetOtherLayouts(): void {
  try {
    const keep = layoutKey();
    const other: string[] = [];
    for (let i = 0; i < localStorage.length; i += 1) {
      const k = localStorage.key(i);
      if (k && k.startsWith(LAYOUT_PREFIX) && k !== keep) other.push(k);
    }
    other.forEach(k => localStorage.removeItem(k));
  } catch { silenceIsRight('with no browser storage no sign-in has a layout to remove')(); }
}

const num = (v: unknown, lo: number, hi: number): number | null =>
  typeof v === 'number' && Number.isFinite(v) && v >= lo && v <= hi ? v : null;

/** This sign-in's layout: each field read only if it is one this file writes, else its default. */
export function readLayout(): ShellLayout {
  forgetOtherLayouts();
  try {
    const kept: unknown = JSON.parse(localStorage.getItem(layoutKey()) ?? 'null');
    if (!kept || typeof kept !== 'object' || Array.isArray(kept)) return startLayout();
    const k = kept as Record<string, unknown>;
    return {
      sidebar: num(k.sidebar, 5, 60),
      dockWidth: num(k.dockWidth, 200, 800),
      dockCollapsed: k.dockCollapsed === true,
      dockTab: DOCK_TABS.includes(k.dockTab as DockTabId) ? (k.dockTab as DockTabId) : DEFAULT_LAYOUT.dockTab,
      footer: num(k.footer, 40, 600) ?? DEFAULT_LAYOUT.footer,
    };
  } catch {
    return startLayout();   // storage refused or a value not written here: the defaults
  }
}

/** Keep this sign-in's layout (only the fields above). */
export function saveLayout(layout: ShellLayout): void {
  forgetOtherLayouts();
  const { sidebar, dockWidth, dockCollapsed, dockTab, footer } = layout;
  try { localStorage.setItem(LAYOUT_PREFIX + signedInAs(), JSON.stringify({ sidebar, dockWidth, dockCollapsed, dockTab, footer })); } catch {
    silenceIsRight('a layout is a convenience of this browser; with storage refused none is kept')();
  }
}

/** Remove this sign-in's layout (the reset control). */
export function resetLayout(): void {
  forgetOtherLayouts();
  try { localStorage.removeItem(layoutKey()); } catch {
    silenceIsRight('with no browser storage there is no kept layout to remove')();
  }
}

/** Whether saved layouts and focus mode open for the account signed in: the appearance hold's answer (H41), as the
 *  provider holds it (light is offered only where it opens). Outside a provider, or before the answer: held. */
export function useLayoutsOpen(): boolean {
  const theme = useThemeIfProvided();
  return !!theme && theme.available.includes('light');
}

/** The sign-in held now, as a key that changes at each change of who is signed in: ws:identity in this tab, and any
 *  change another tab makes to this browser's storage (asked about whole, as the palette asks: the asking is cheap,
 *  and the key changes only when the token's account does). */
export function useSignInKey(): string {
  const [key, setKey] = useState<string>(() => signedInAs());
  useEffect(() => {
    const now = () => setKey(signedInAs());
    window.addEventListener('ws:identity', now);
    window.addEventListener('storage', now);
    return () => {
      window.removeEventListener('ws:identity', now);
      window.removeEventListener('storage', now);
    };
  }, []);
  return key;
}
