// W1672 - the reviewer role, on the page side. An administrator's pages are shown in the sidebar only to an
// administrator, and with sign-in off to the one person, the Owner; a reviewer, and any other account, is not shown
// them, and the server refuses their routes whoever asks (require_admin). While the session is being read, or when it
// cannot be read, they are not shown.
import type { WhoAmI } from './auth';

export const REVIEWER_ROLE = 'reviewer';

/** The sidebar ids of the administrator's pages: the accounts (W1672), the entity control the archived admin panel
 *  left, the organism (half its reads are the platform's own state, admin-only since W505), the Owner's sole-trader
 *  pack (W1692: its routes answer the administrator alone, by their own gate) and sovereign evolution (every read
 *  admin-only). test_w1672 holds that every sidebar page whose reads are all admin-only is listed here. */
export const ADMIN_PAGES: readonly string[] = ['accounts', 'admin', 'feedback-inbox', 'organism', 'safeguarding',
  'sole-trader', 'sovereign-evolution'];   // W1674 - the feedback inbox: its routes answer the administrator alone (require_admin)

/** Whether the session is one an administrator's pages are shown to. */
export function seesAdminPages(identity: WhoAmI | null): boolean {
  if (!identity) return false;
  if (identity.mode === 'auth-off') return true;
  return identity.mode === 'authenticated' && identity.role === 'admin';
}

/** W2204 - the pages kept only for a signed-in person: with sign-in off their routes keep nothing and answer that
 *  they keep nothing (423), so the sidebar does not offer them then, nor while the session is not known (FU-260: no
 *  control that answers nothing). An entity's channels and messages (pages/Messages.tsx) are the first. */
export const SIGNED_IN_PAGES: readonly string[] = ['messages', 'notifications'];   // W2205 - and the notices

/** Whether the sidebar shows the page with this id to this session. */
export function shownTo(identity: WhoAmI | null, id: string): boolean {
  if (SIGNED_IN_PAGES.includes(id) && identity?.mode !== 'authenticated') return false;
  //  G162 (FU-8974) - the safeguarding lead's page: to the lead, and to an administrator while no lead is known
  if (id === 'safeguarding' && identity?.mode === 'authenticated' && !identity.safeguarding) return false;
  return !ADMIN_PAGES.includes(id) || seesAdminPages(identity);
}
