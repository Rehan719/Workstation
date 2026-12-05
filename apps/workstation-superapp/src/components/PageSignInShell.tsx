// W1750 (FU-2031, FU-2030) - NOTHING OF THE LAST PERSON'S IS SHOWN. App.tsx wraps the routed pages in this (around the
// route table, not a route). Once another tab of this browser signs in as someone else, or out (lib/pageSignIn.ts), the
// routed page is unmounted, so nothing it read for the last person is drawn, and this notice stands in its place: what
// changed, that nothing was sent since (lib/auth.ts refuses every act), and a button that reloads the page, which the
// person presses (a reload loses what was typed and not saved, and the notice says so). The sidebar's own session read
// stays. W1700's act-level notice (components/SignInChanged.tsx) stays beside My Work's and Settings' acts, a second
// line.
import React from 'react';
import { pageSignInChanged, PAGE_SIGN_IN_CHANGED_EVENT } from '../lib/pageSignIn';

export const PAGE_SIGNED_IN_ELSEWHERE = 'Who is signed in changed in another tab of this browser. Nothing on this page '
  + 'was sent since, and nothing it read for the account signed in before is shown. Reload this page to see, and act '
  + 'on, what the account signed in now holds; what was typed here and not saved is lost on a reload.';

export const PageSignInShell: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [changed, setChanged] = React.useState(pageSignInChanged());
  React.useEffect(() => {
    //  read from the module, not from the event alone: the event says only that it may have changed
    const heard = () => setChanged(pageSignInChanged());
    window.addEventListener(PAGE_SIGN_IN_CHANGED_EVENT, heard);
    heard();
    return () => window.removeEventListener(PAGE_SIGN_IN_CHANGED_EVENT, heard);
  }, []);
  if (!changed) return <>{children}</>;
  return (
    <div role="alert" data-testid="page-signin-changed" className="p-10 max-w-2xl">
      <p className="text-sm font-bold text-amber-400 leading-relaxed">{PAGE_SIGNED_IN_ELSEWHERE}</p>
      <button type="button" data-testid="page-signin-reload" onClick={() => window.location.reload()}
        className="mt-4 px-4 py-2 rounded bg-slate-800 text-sky-300 text-xs font-bold underline">Reload this page</button>
    </div>
  );
};
