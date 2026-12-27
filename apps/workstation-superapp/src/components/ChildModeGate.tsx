// W1958 (P6.19) - CHILD MODE IN PLACE OF THE ADULT APP. App.tsx wraps everything it draws in this. With a token held,
// it asks GET /api/v1/auth/me once (and again at a sign-in or sign-out in this tab, 'ws:identity'); when the answer
// says child mode (review_account.mode "child", which the server says only for a made-up child's review account), it
// draws the child's own screens (pages/children/ChildMode) and nothing of the adult app: no shell, no sidebar, no tour,
// no workspace sync. With no token (sign-in off, or signed out) the app is drawn at once, as before. The server is the
// guard: every route outside the child's own screens refuses a child account (core.child_may_call), whatever this draws.
// W1958 review 2 (2026-11-29) - IT FAILS CLOSED. While /me is asked, and when it fails (a refusal, a server error, an
// unreachable server or an answer that is not JSON), a neutral holding screen is drawn, never the adult app; it says
// only that who is signed in is being checked, or could not be, and offers to try again. A 401 there is the boot
// probe's (lib/auth.ts sendSignedOutToLogin): it clears the token and goes to sign in, which 'ws:identity' brings here.
// And a sign-in changed in another tab of this browser ('ws:page-signin-changed') is asked about again, so a child
// signed in there is drawn child mode here too, not the adult shell the page was showing.
// FU-3524 (G174, the coordinator's decision of 27 December 2026) - THE WAYS TO GET HELP ON THE HOLDING SCREEN. The check cannot
// know that a child is waiting, so the three lines of the child's page (HELP, pages/children/ChildMode.tsx) stand first there
// for everybody: at once when the check fails or gets no answer, and when it has taken more than one second. A quick check
// shows none, so nobody sees them flash by; once shown, they stay through a "Try again". Nothing about anyone is stored.
import React, { useEffect, useState } from 'react';
import { getToken, sessionBody } from '../lib/auth';
import { PAGE_SIGN_IN_CHANGED_EVENT } from '../lib/pageSignIn';
import { SessionAnswer } from '../lib/sessionAnswer';
import { ChildMode, HelpFirst } from '../pages/children/ChildMode';
import { PageSignInShell } from './PageSignInShell';

type Mode = 'checking' | 'held' | 'child' | 'adult';

export const CHECKING_SAID = 'Checking who is signed in.';
export const HELD_SAID = 'Who is signed in could not be checked just now, so nothing is shown yet. Try again in a moment.';

//  a check that takes longer than this draws the ways to get help
export const SLOW_AFTER_MS = 1_000;

export function modeOf(d: any): Mode {
  return d && d.review_account && d.review_account.mode === 'child' ? 'child' : 'adult';
}

//  each state's data-testid is a literal string, so the census of declared testids (test_w909) reads both
const Holding: React.FC<{ failed: boolean; help?: boolean; again: () => void }> = ({ failed, help, again }) => (failed ? (
  <div data-testid="child-mode-held" role="status" className="p-10 max-w-xl">
    <HelpFirst />
    <p className="text-base text-ink-secondary">{HELD_SAID}</p>
    <button type="button" data-testid="child-mode-held-again" onClick={again}
      className="mt-4 px-4 py-2 rounded bg-surface-raised text-info text-sm font-bold">Try again</button>
  </div>
) : (
  <div data-testid="child-mode-checking" role="status" className="p-10 max-w-xl">
    {help && <HelpFirst />}
    <p className="text-base text-ink-secondary">{CHECKING_SAID}</p>
  </div>
));

export const ChildModeGate: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [mode, setMode] = useState<Mode>(() => (getToken() ? 'checking' : 'adult'));
  const [asked, setAsked] = useState(0);
  const [answer, setAnswer] = useState<unknown>(undefined);   // G62b - handed to what the gate draws
  const [help, setHelp] = useState(false);
  useEffect(() => {
    if (mode === 'held') { setHelp(true); return undefined; }          // and kept while it is asked again
    if (mode !== 'checking') { setHelp(false); return undefined; }
    const timer = window.setTimeout(() => setHelp(true), SLOW_AFTER_MS);
    return () => window.clearTimeout(timer);
  }, [mode]);
  const again = () => { setMode(getToken() ? 'checking' : 'adult'); setAsked(n => n + 1); };
  useEffect(() => {
    //  another tab's sign-in: asked again, the page drawn as it is until the answer comes
    const elsewhere = () => setAsked(n => n + 1);
    window.addEventListener('ws:identity', again);
    window.addEventListener(PAGE_SIGN_IN_CHANGED_EVENT, elsewhere);
    return () => {
      window.removeEventListener('ws:identity', again);
      window.removeEventListener(PAGE_SIGN_IN_CHANGED_EVENT, elsewhere);
    };
  }, []);
  useEffect(() => {
    if (!getToken()) { setMode('adult'); setAnswer(undefined); return undefined; }
    let live = true;
    //  G62b (FU-2256) - the session answer read once: whoami's read, shared (lib/auth.ts sessionBody)
    sessionBody()
      .then(d => { if (live) { setAnswer(d ?? undefined); setMode(d ? modeOf(d) : 'held'); } })
      .catch(() => { if (live) setMode('held'); });
    return () => { live = false; };
  }, [asked]);
  if (mode === 'checking') return <Holding failed={false} help={help} again={again} />;
  if (mode === 'held') return <Holding failed again={again} />;
  if (mode === 'child') return <PageSignInShell><ChildMode /></PageSignInShell>;
  return <SessionAnswer.Provider value={answer}>{children}</SessionAnswer.Provider>;
};

export default ChildModeGate;
