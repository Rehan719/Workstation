import React, { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react';
import { silenceIsRight } from '../components/ReadFailures';   // W961: every silence names its reason
import { USER_PREFS_KEY, getPrefs, setPrefs } from '../lib/userPrefs';
import { readAppearanceHold } from '../lib/appearanceHold';   // W2402 (P11.5) - the light theme opens only where its hold opens
import {
  APPEARANCES, APPEARANCE_AVAILABLE, APPEARANCE_DEFAULT, APPEARANCE_OPEN, APPEARANCE_KEY, APPEARANCE_VERSION, DARK_QUERY, LEGACY_THEME_KEY,
  type Appearance, type ResolvedAppearance, writeAppearanceMirror,
} from './appearanceKey';

//  W2401 (P11.4) - ONE APPEARANCE STATE: light, dark or follow this device. The choice is the person's own preference
//  (UserPrefs.appearance, so a signed-in person's workspace carries it, W1687), mirrored to ws:appearance for
//  index.html's pre-paint script. Its only effect is the root element's data-appearance attribute: nothing is keyed on
//  it and nothing remounts, so a typed draft or an open panel survives a change. W2402 (P11.5): the root's CSS
//  color-scheme is set beside it, one value each (here and in index.html's pre-paint script), so the browser draws its
//  own parts (page scrollbars, a select's list, a date picker, an unstyled field) in the resolved appearance.
//  Appearance never follows anything but a stated choice or the device's own stated colour-scheme setting (A.9.4).
//  W2402: light and system are offered only where the light theme's hold opens for the account signed in (the server's
//  answer, read at load, at a sign-in or sign-out and when the preferences change); everywhere else, a stored light or
//  system resolves to the default, light (the Owner's default, 2026-12-12), a stored dark is kept, and nothing offers
//  the switch. A provider given `available` (the tests) reads no hold.
export type { Appearance, ResolvedAppearance };

const REFUSED = 'this browser refused its storage, so the appearance holds for this visit only and light is drawn';

interface ThemeContextType {
  appearance: Appearance;
  resolved: ResolvedAppearance;
  setAppearance: (next: Appearance) => void;
  available: Appearance[];
  /** why the choice is held for this visit only (storage refused), or null when it is kept */
  storageSaid: string | null;
  /** @deprecated one round only (W2401): the dead theme's names, each mapping to dark; nothing calls them */
  theme: 'dark';
  /** @deprecated one round only (W2401) */
  setTheme: (_ignored?: unknown) => void;
  /** @deprecated one round only (W2401) */
  toggleTheme: () => void;
}

const ThemeContext = createContext<ThemeContextType | undefined>(undefined);

const isAppearance = (v: unknown): v is Appearance => typeof v === 'string' && (APPEARANCES as string[]).includes(v);

function migrateLegacyTheme(): Appearance | null {
  //  Migration v1: the dead theme's stored value ('legacy' or 'advanced', or anything else) drew the same dark look,
  //  so it becomes dark, what the person saw, and the old key is removed. Null when there was nothing to migrate.
  if (localStorage.getItem(LEGACY_THEME_KEY) === null) return null;
  localStorage.removeItem(LEGACY_THEME_KEY);
  return 'dark';
}

/** The stated choice, in order: the preference, the mirror, the migrated old key, the default. */
function readStored(): { appearance: Appearance; said: string | null } {
  try {
    const fromPrefs = getPrefs().appearance;
    if (isAppearance(fromPrefs)) return { appearance: fromPrefs, said: null };
    let mirrored: unknown = null;
    try { mirrored = JSON.parse(localStorage.getItem(APPEARANCE_KEY) || 'null'); }
    catch { silenceIsRight('an unreadable appearance mirror is read as no choice: the default is drawn')(); }
    const m = mirrored as { v?: unknown; appearance?: unknown } | null;
    if (m && m.v === APPEARANCE_VERSION && isAppearance(m.appearance)) return { appearance: m.appearance, said: null };
    const migrated = migrateLegacyTheme();
    if (migrated) { writeAppearanceMirror(migrated); return { appearance: migrated, said: null }; }
    return { appearance: APPEARANCE_DEFAULT, said: null };
  } catch {
    silenceIsRight('this browser refused its storage, so the appearance holds for this visit only and light is drawn')();
    return { appearance: APPEARANCE_DEFAULT, said: REFUSED };
  }
}

/** Mirror the choice for the pre-paint script: null when kept, the reason when this browser refuses its storage. */
function keepMirror(appearance: Appearance): string | null {
  try { writeAppearanceMirror(appearance); return null; }
  catch {
    silenceIsRight('this browser refused its storage, so the appearance holds for this visit only and light is drawn')();
    return REFUSED;
  }
}

/** The device's own colour-scheme setting, or null where it cannot say (drawn dark). */
function deviceQuery(): MediaQueryList | null {
  try { return typeof window.matchMedia === 'function' ? window.matchMedia(DARK_QUERY) : null; }
  catch { silenceIsRight('a device that cannot say its colour scheme is drawn dark, as it was before W2401')(); return null; }
}

export function resolveAppearance(appearance: Appearance, available: Appearance[], deviceDark: boolean): ResolvedAppearance {
  if (!available.includes(appearance)) return APPEARANCE_DEFAULT;
  if (appearance === 'system') return deviceDark ? 'dark' : 'light';
  return appearance;
}

export const ThemeProvider: React.FC<{ children: React.ReactNode; available?: Appearance[] }> = ({
  children, available: given,
}) => {
  //  W2402 - what may be chosen: given (the tests), else the light theme's hold for the account signed in
  const [opened, setOpened] = useState<Appearance[]>(APPEARANCE_AVAILABLE);
  const available = given ?? opened;
  useEffect(() => {
    if (given !== undefined) return undefined;
    let live = true;
    let asked = 0;
    const ask = () => {
      const n = ++asked;
      void readAppearanceHold().then(h => {
        if (live && n === asked) setOpened(h.open === true ? APPEARANCE_OPEN : APPEARANCE_AVAILABLE);
      });
    };
    //  review 1 of G12: at a change of who is signed in the last person's answer is not the next one's: held (no
    //  switch, so no saved layout or focus mode, lib/layoutMemory.ts; the default, light, drawn unless dark was saved)
    //  until the new sign-in's own answer arrives
    const anew = () => { setOpened(APPEARANCE_AVAILABLE); ask(); };
    ask();
    window.addEventListener('ws:identity', anew);
    window.addEventListener('ws:user-prefs', ask);
    return () => { live = false; window.removeEventListener('ws:identity', anew); window.removeEventListener('ws:user-prefs', ask); };
  }, [given]);
  const [state, setState] = useState(readStored);
  const [deviceDark, setDeviceDark] = useState(() => deviceQuery()?.matches ?? true);
  const { appearance, said } = state;
  const resolved = resolveAppearance(appearance, available, deviceDark);

  //  the attribute and the colour scheme are the only effect: no key, no remount
  useEffect(() => {
    const root = document.documentElement;
    root.dataset.appearance = resolved;
    root.style.colorScheme = resolved;
  }, [resolved]);

  //  a workspace adopted at sign-in (ws:user-prefs, this tab) or another tab's choice (storage) is read again
  useEffect(() => {
    const reread = () => {
      const next = readStored();
      setState(s => (s.appearance === next.appearance && s.said === next.said ? s : next));
      if (next.said === null) keepMirror(next.appearance);
    };
    const onStorage = (e: StorageEvent) => {
      if (e.key === null || e.key === APPEARANCE_KEY || e.key === USER_PREFS_KEY) reread();
    };
    window.addEventListener('ws:user-prefs', reread);
    window.addEventListener('storage', onStorage);
    return () => { window.removeEventListener('ws:user-prefs', reread); window.removeEventListener('storage', onStorage); };
  }, []);

  //  'system' follows the device's own colour-scheme setting, live
  useEffect(() => {
    const mq = appearance === 'system' ? deviceQuery() : null;
    if (mq === null) return undefined;
    const onChange = (e: MediaQueryListEvent) => setDeviceDark(e.matches);
    setDeviceDark(mq.matches);
    mq.addEventListener?.('change', onChange);
    return () => mq.removeEventListener?.('change', onChange);
  }, [appearance]);

  const setAppearance = useCallback((next: Appearance) => {
    if (!isAppearance(next) || !available.includes(next)) return;   // nothing unavailable is offered or stored
    const refused = keepMirror(next);
    setState({ appearance: next, said: refused });
    if (refused === null) setPrefs({ ...getPrefs(), appearance: next });
  }, [available]);

  const value = useMemo<ThemeContextType>(() => ({
    appearance, resolved, setAppearance, available, storageSaid: said,
    theme: 'dark', setTheme: () => setAppearance('dark'), toggleTheme: () => undefined,
  }), [appearance, resolved, setAppearance, available, said]);

  return <ThemeContext.Provider value={value}>{children}</ThemeContext.Provider>;
};

/** W2402 - the appearance state where a provider is above, or null (a part drawn on its own, such as the header in its
 *  own rendered test, draws nothing that needs it) */
export const useThemeIfProvided = () => useContext(ThemeContext) ?? null;

export const useTheme = () => {
  const context = useContext(ThemeContext);
  if (context === undefined) {
    throw new Error('useTheme must be used within a ThemeProvider');
  }
  return context;
};
