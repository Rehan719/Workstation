import { apiJson } from '../lib/api';   // the app's one reader of an answer, imported as every page imports it (test_w927)
import { whoami } from './auth';   // G62 (FU-2256) - the session, read once

//  W2402 (P11.5; merged round D02) - THE APPEARANCE HOLD: the light theme and the appearance switch are built and held
//  from the public, ON for the Owner's review accounts. Whether they open is the server's decision for the account
//  signed in (agentic_core/holds.py is_open, asked by GET /api/v1/appearance/hold, the same answer shape as
//  lib/deviceHold.ts's), never this page's: an answer not read, or one that does not say open, is held: no switch is
//  offered, and the default, light, is drawn (a stored dark is kept; the Owner's default, 2026-12-12). The dark lift, the 12px floor and reduced motion are not held.
export const APPEARANCE_HOLD_ROUTE = '/api/v1/appearance/hold';

export interface AppearanceHold {
  hold: string;
  open: boolean;
  said: string;                      // the band or the held sentence, in the server's words
}

export const APPEARANCE_HELD: AppearanceHold = { hold: '', open: false, said: '' };

/** The hold's answer for the account signed in now; held whenever it cannot be read. Never throws. */
export async function readAppearanceHold(): Promise<AppearanceHold> {
  //  G62 (FU-2256, P2.40) - before anyone signs in (the session answered 401) the hold is not asked: it needs a signed-in
  //  session, and the sign-in page asked it for a 401. Held, as for an answer not read. The session read is the one the
  //  boot probe makes (whoami shares a read still out), so this asks nothing more.
  let session: string;
  try { session = (await whoami()).mode; } catch { session = 'unknown'; }   // not known to be signed out: asked as before
  if (session === 'anonymous') return APPEARANCE_HELD;
  try {
    const d = await apiJson<AppearanceHold>(APPEARANCE_HOLD_ROUTE);
    return d && typeof d === 'object' && d.open === true ? d : { ...APPEARANCE_HELD, said: String((d as AppearanceHold | null)?.said ?? '') };
  } catch {
    return APPEARANCE_HELD;          // not read: held, as for everyone the server does not open it for
  }
}
