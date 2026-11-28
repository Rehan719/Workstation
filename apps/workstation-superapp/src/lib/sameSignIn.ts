// W1691 - WHETHER A TOKEN IS STILL THE SAME SIGN-IN, the one rule every check made after a wait asks. W1688 wrote it in
// lib/outputHistory.ts for the workspace read and push, and W1690's saves of an AI answer ask it there
// (stillSignedInAs). The session renewal (lib/auth.ts, exchange) and the boot probe (sendSignedOutToLogin) ask it too,
// and outputHistory.ts imports auth.ts, so auth.ts could not import the rule from there without an import cycle: it
// lives here, in a module that imports nothing, and both import it.
//
// The same sign-in is the same token, or one issued to the same account (a renewal stores a new token for the same
// person). The account is the token's uid, read as lib/drafts.ts reads it (W1198b), not checked: the server checks the
// token on every call. A token whose account cannot be read matches only itself.
function accountOf(t: string | null): string | null {
  if (!t) return null;
  try {
    const part = (t.split('.')[1] ?? '').replace(/-/g, '+').replace(/_/g, '/');
    const claims = JSON.parse(atob(part.padEnd(Math.ceil(part.length / 4) * 4, '=')));
    const uid = claims?.uid ?? claims?.sub;
    return typeof uid === 'string' && uid ? uid : null;
  } catch { return null; }
}

/** Whether `now`, the token held now, is the same sign-in as `asked`, the token held when the wait began. */
export function sameSignIn(asked: string | null, now: string | null): boolean {
  if (now === asked) return true;
  const was = accountOf(asked);
  return was !== null && was === accountOf(now);
}
