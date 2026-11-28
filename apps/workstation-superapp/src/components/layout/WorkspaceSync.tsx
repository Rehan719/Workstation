// W1687 (FU-1962) - the signed-in person's server workspace (My Work and the interface preferences, lib/outputHistory.ts)
// is adopted at boot and once at each change of who is signed in, and at no other time.
//
// App.tsx adopted it at boot and again on every 'ws:user-prefs'. Two things went wrong, both reproduced with the real
// App mounted (W1687): setToken told every listener before it stored the token, so at a sign-in made in the page the
// sync found no token and read nothing (or, signing in over another sign-in, read with the last person's token); and
// adopting a workspace that holds preferences fires 'ws:user-prefs' itself, so a person signed in with preferences
// saved had their workspace read again without end. It is now told by 'ws:identity', which setToken and clearToken
// fire once the token is stored or removed (lib/auth.ts); a change of a preference, or a render, reads nothing. A
// renewal of the session is the same person and fires nothing (lib/auth.ts, exchange). App.tsx renders this once.
import { useEffect } from 'react';
import { syncWorkspaceFromServer } from '../../lib/outputHistory';

export function WorkspaceSync(): null {
  useEffect(() => {
    //  at boot: a no-op when no one is signed in, and with sign-in off
    void syncWorkspaceFromServer();
    const onIdentity = () => { void syncWorkspaceFromServer(); };
    window.addEventListener('ws:identity', onIdentity);
    return () => window.removeEventListener('ws:identity', onIdentity);
  }, []);
  return null;
}
