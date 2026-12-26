// W2407 (merged round D05, P11.13) - THE PAGES THIS SIGN-IN OPENED LAST, for the palette's "Recent". Only registry ids
// are kept (never an address typed, a query, a record or a name), at most RECENTS_MAX, under a key of the sign-in they
// belong to: ws:recents:<the account the stored token was issued to> (lib/sameSignIn.ts accountOf, the one reader of a
// token), or ws:recents:signed-out with no token (signed out, or the one person with sign-in off). Every read and every
// write first removes every other sign-in's recents, and the palette asks forgetOtherSignIns at each change of who is
// signed in (ws:identity, which setToken and clearToken dispatch, and another tab's change of the token): so a sign-out
// clears the last person's recents, and another sign-in never reads them. Browser storage refused: nothing is kept.
// G185 (FU-3513) - AND ONLY ONCE THE PERSON CHOSE IT (UserPrefs.keepRecents, on the page that says what this browser
// keeps): until then none is written, and any kept before is removed.
import { getToken } from './auth';
import { accountOf } from './sameSignIn';
import { NAV_BY_ID } from './navRegistry';
import { getPrefs } from './userPrefs';
import { silenceIsRight } from '../components/ReadFailures';

export const RECENTS_PREFIX = 'ws:recents:';
export const RECENTS_MAX = 8;

/** The part of the key that names the sign-in held now. */
function signedInAs(): string {
  const token = getToken();
  return token ? (accountOf(token) ?? 'account-not-read') : 'signed-out';
}

/** The key of the sign-in held now. */
export function recentsKey(): string {
  return RECENTS_PREFIX + signedInAs();
}

/** Remove every sign-in's recents but the one held now. */
export function forgetOtherSignIns(): void {
  try {
    const keep = recentsKey();
    const other: string[] = [];
    for (let i = 0; i < localStorage.length; i += 1) {
      const k = localStorage.key(i);
      if (k && k.startsWith(RECENTS_PREFIX) && k !== keep) other.push(k);
    }
    other.forEach(k => localStorage.removeItem(k));
  } catch { silenceIsRight('with no browser storage no sign-in has recents to remove')(); }
}

/** Remove this sign-in's own recents. */
export function forgetRecents(): void {
  try { localStorage.removeItem(recentsKey()); } catch { silenceIsRight('with no browser storage there are no recents to remove')(); }
}

/** This sign-in's recents, newest first: registry ids only. */
export function readRecents(): string[] {
  forgetOtherSignIns();
  if (getPrefs().keepRecents !== true) { forgetRecents(); return []; }
  try {
    const kept: unknown = JSON.parse(localStorage.getItem(recentsKey()) ?? '[]');
    if (!Array.isArray(kept)) return [];
    return kept.filter((id): id is string => typeof id === 'string' && id in NAV_BY_ID).slice(0, RECENTS_MAX);
  } catch {
    return [];                      // storage refused or a value not written here: no recents
  }
}

/** Keep that this sign-in opened the page with this registry id (an id the registry does not hold is not kept). */
export function rememberOpened(id: string): void {
  if (!(id in NAV_BY_ID) || getPrefs().keepRecents !== true) return;
  const next = [id, ...readRecents().filter(x => x !== id)].slice(0, RECENTS_MAX);
  try { localStorage.setItem(RECENTS_PREFIX + signedInAs(), JSON.stringify(next)); } catch {
    silenceIsRight('recents are a convenience of this browser; with storage refused none is kept')();
  }
}
