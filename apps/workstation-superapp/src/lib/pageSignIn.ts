// W1750 (FU-2031, FU-2030) - THE SIGN-IN THIS PAGE LOAD ACTS FOR. The tabs of one browser share its storage, so a sign-in
// made in one tab is the token every other tab sends from then on: a page left open for one person sent its acts under
// the next person's sign-in (an administrator's included) and went on showing what it had read for the last one. This
// module holds the token the page was loaded with, replaced only by a sign-in or a sign-out made IN THIS TAB (setToken and
// clearToken dispatch 'ws:identity' in their own tab only, once the token is stored or removed). It hears 'storage' for
// workstation_token, and a whole-store clear (key null), as a browser fires it in the other tabs, and asks lib/
// sameSignIn.ts whether the token held now is the same person's: a renewal by another tab is (the same account), and a
// sign-in as anyone else, a sign-out or a clear is not. Once not, the page is CHANGED until it is reloaded, and
// 'ws:page-signin-changed' is dispatched once. lib/auth.ts's two wrappers then refuse every act (a non-GET /api call but
// the sign-in routes) before it reaches the network, App.tsx's <PageSignInShell> shows a notice in place of the routed
// page, the workspace push sends nothing, and the streams close. A page that held no sign-in (signed out, or sign-in off)
// takes the one another tab makes: it showed and acted for no one. Nothing here clears a token, signs anyone out or
// reloads the page: the person chooses to reload.
import { sameSignIn } from './sameSignIn';

const KEY = 'workstation_token';
export const PAGE_SIGN_IN_CHANGED_EVENT = 'ws:page-signin-changed';
//  the sentence a refused act answers with (axios's error response and fetch's Response, status 409, as { detail })
export const PAGE_SIGN_IN_CHANGED_ACT = 'Not sent: who is signed in changed in another tab of this browser since this '
  + 'page was opened, so nothing this page asks to do is sent. Reload this page to act as the account signed in now.';

let actsFor: string | null = null;
let changed = false;
let installed = false;

function held(): string | null {
  try { return localStorage.getItem(KEY); } catch { return null; }
}

/** Whether another tab of this browser signed in as someone else, or out, since this page was loaded. */
export function pageSignInChanged(): boolean { return changed; }

/** G185 (review 2) - this tab signed in or out itself, and tells its panels next (lib/auth.ts _tellWhoChanged): the page acts
 *  for that sign-in from now. A panel told first may read /api at once, before 'ws:identity' is heard here, and askedNow
 *  below then took this tab's own sign-out for another tab's: the page was replaced by a notice that said so, and what
 *  the person had just been told (what this browser keeps: "Cleared") was gone. */
export function thisTabChangedSignIn(): void { if (installed && !changed) actsFor = held(); }

function becameChanged(): void {
  if (changed) return;
  changed = true;
  //  review 1 - no catch of its own (test_w960's census of empty catch blocks): with no window there is nothing to tell
  if (typeof window !== 'undefined') window.dispatchEvent(new CustomEvent(PAGE_SIGN_IN_CHANGED_EVENT));
}

/** Heard once, at boot (lib/auth.ts's installAuth): the sign-in this page load acts for is the token held now. */
export function installPageSignIn(): void {
  if (installed) return;
  installed = true;
  actsFor = held();
  //  a sign-in or a sign-out made in this tab: the page acts for whoever this tab signed in
  window.addEventListener('ws:identity', () => { if (!changed) actsFor = held(); });
  window.addEventListener('storage', (e: StorageEvent) => {
    if (changed) return;
    if (e.key !== KEY && e.key !== null) return;                    // another key; null is a clear of the whole store
    if (e.storageArea && e.storageArea !== localStorage) return;     // this tab's session storage is not shared
    const now = held();
    if (actsFor === null) { actsFor = now; return; }               // it acted for no one: nothing of anyone's is shown
    if (now !== null && sameSignIn(actsFor, now)) { actsFor = now; return; }   // a renewal of the same account
    becameChanged();
  });
}

//  review 1 - the routes that hand out tokens, and no other /api/v1/auth/ route: an invitation, a register, an API key,
//  an account's revoke and sign-out-everywhere each act under the token held, the next person's, so they are refused too
const HANDS_OUT_TOKENS = ['/api/v1/auth/token', '/api/v1/auth/refresh', '/api/v1/auth/signup'];

//  review 2 - THE WINDOW BEFORE THE 'storage' EVENT. A browser delivers 'storage' to the other tabs as a task of their
//  own, after the write: until it runs, this page's timers and handlers went on, and every /api call read the token
//  held now (lib/auth.ts's getToken), which is the next person's. So the token held is asked again at every call the
//  two wrappers see, before anything is sent: a token this tab did not store, and that is not a renewal of the same
//  sign-in, makes the page CHANGED there and then, as the event would.
function askedNow(): void {
  if (!installed || changed || actsFor === null) return;
  const now = held();
  if (now === actsFor) return;
  if (now !== null && sameSignIn(actsFor, now)) { actsFor = now; return; }   // a renewal of the same account
  becameChanged();
}

/** Whether a call is an act this page may not send now: CHANGED, an /api call that is not a read (GET or HEAD), and not
 *  one of the routes that hand out tokens (a sign-in, its renewal, a signup), which ask nothing of the token held. */
export function refusesAct(method: string | undefined, url: string): boolean {
  if (url.startsWith('/api')) askedNow();
  if (!changed || !url.startsWith('/api')) return false;
  if (HANDS_OUT_TOKENS.includes(url.split('?')[0])) return false;
  const m = (method || 'GET').toUpperCase();
  return m !== 'GET' && m !== 'HEAD';
}
