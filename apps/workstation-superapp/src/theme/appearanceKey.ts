//  W2401 (P11.4) - the one appearance state's shared constants. theme/ThemeContext.tsx reads them, and index.html's
//  pre-paint script carries the same literals (it runs before any module loads, so it cannot import them);
//  theme/ThemeContext.test.tsx reads the script and asserts its key, version, default and available list are these.
export type Appearance = 'light' | 'dark' | 'system';
export type ResolvedAppearance = 'light' | 'dark';

export const APPEARANCES: Appearance[] = ['light', 'dark', 'system'];
/** the mirror the pre-paint script reads: JSON {v: 1, appearance} (the choice itself is UserPrefs.appearance) */
export const APPEARANCE_KEY = 'ws:appearance';
export const APPEARANCE_VERSION = 1;
/** DQ3 (RECOMMENDED, the brief): dark for someone who never chose, until the Owner has seen the light theme */
export const APPEARANCE_DEFAULT: ResolvedAppearance = 'dark';
/** what may be chosen and drawn while the light theme's hold is held (every account the server does not open it for,
 *  and the pre-paint script, which runs before any answer is read): light and system resolve to dark */
export const APPEARANCE_AVAILABLE: Appearance[] = ['dark'];
/** W2402 (P11.5) - what may be chosen once the light theme's hold opens for the account signed in (lib/appearanceHold.ts),
 *  in the order the switch offers them */
export const APPEARANCE_OPEN: Appearance[] = ['light', 'dark', 'system'];
/** the dead theme's key: read once by the migration, then removed */
export const LEGACY_THEME_KEY = 'workstation-theme';
export const DARK_QUERY = '(prefers-color-scheme: dark)';

/** the mirror's one writer (it throws where this browser refuses its storage: the caller says why) */
export function writeAppearanceMirror(appearance: Appearance): void {
  localStorage.setItem(APPEARANCE_KEY, JSON.stringify({ v: APPEARANCE_VERSION, appearance }));
}
