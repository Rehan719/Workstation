// W1691 - WHETHER A TOKEN IS STILL THE SAME SIGN-IN, the one rule every check made after a wait asks. W1688 wrote it in
// lib/outputHistory.ts for the workspace read and push, and W1690's saves of an AI answer ask it there
// (stillSignedInAs). The session renewal (lib/auth.ts, exchange) and the boot probe (sendSignedOutToLogin) ask it too,
// and outputHistory.ts imports auth.ts, so auth.ts could not import the rule from there without an import cycle: it
// lives here, in a module that imports nothing, and both import it.
//
// The same sign-in is the same token, or one issued to the same account (a renewal stores a new token for the same
// person). The account is the token's uid (W1198b), read here, not checked: the server checks the token on every call.
// A token whose account cannot be read matches only itself.
//
// W1700 - THE ONE READER OF A TOKEN. The reading of the account a token was issued to stood in three copies, line for
// line: here, in lib/drafts.ts (draftOwner, W1253) and in lib/genesisIdea.ts (genesisPerson, W1254). It is made here
// alone now: claimsOf decodes what a token says of itself (nothing in the page checks a signature: the server checks
// the token on every call), accountOf reads the account from that, and the two other files ask accountOf. The token
// layer asks here too whether a token held now was issued after the one a refused call carried, to the same account
// (newerForSameAccount).
function claimsOf(t: string | null): Record<string, unknown> | null {
  if (!t) return null;
  try {
    const part = (t.split('.')[1] ?? '').replace(/-/g, '+').replace(/_/g, '/');
    const claims = JSON.parse(atob(part.padEnd(Math.ceil(part.length / 4) * 4, '=')));
    return claims && typeof claims === 'object' ? claims : null;
  } catch { return null; }
}

/** The account a token was issued to: its uid, else its sub; null when it names none that can be read. */
export function accountOf(t: string | null): string | null {
  const claims = claimsOf(t);
  const uid = claims?.uid ?? claims?.sub;
  return typeof uid === 'string' && uid ? uid : null;
}

/** Whether `now`, the token held now, is the same sign-in as `asked`, the token held when the wait began. */
export function sameSignIn(asked: string | null, now: string | null): boolean {
  if (now === asked) return true;
  const was = accountOf(asked);
  return was !== null && was === accountOf(now);
}

/** W1700 - whether `now`, the token held now, was issued to the same account as `sent`, the token a refused call
 *  carried, and after it: another tab's renewal (the tabs share this storage) stores such a token while the call is out.
 *  A token's exp is when it runs out, the lifetime every access token is given counted from when it is issued
 *  (agentic_core/auth/core.py, _make_token), so the later exp is the later token. A token whose account or exp cannot
 *  be read is never the newer. */
export function newerForSameAccount(sent: string | null, now: string | null): boolean {
  if (!sent || !now || now === sent) return false;
  const was = accountOf(sent);
  if (was === null || was !== accountOf(now)) return false;
  const before = claimsOf(sent)?.exp, after = claimsOf(now)?.exp;
  return typeof before === 'number' && typeof after === 'number' && after > before;
}
