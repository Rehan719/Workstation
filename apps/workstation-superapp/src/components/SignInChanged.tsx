// W1700 - SAID WHEN A PAGE LEFT OPEN ACROSS ANOTHER TAB'S SIGN-IN DOES NOT ACT. The tabs of one browser share its
// storage, and a sign-in made in one tells the others nothing they read again by: a page opened for one person still
// shows what it read for them after another tab signs in as someone else. My Work's and Settings' acts that clear or
// save ask first whether the person signed in now is the one the page was loaded for (lib/outputHistory.ts's
// stillSignedIn, which reads a token's account through lib/sameSignIn.ts), and when not they do nothing and show this:
// why, and a link that reloads the page. A reload is a whole new page load, which reads everything again for whoever is
// signed in then.
import React from 'react';

export const PAGE_SIGN_IN_CHANGED = 'Nothing was done: who is signed in has changed since this page was opened, in '
  + 'another tab of this browser, so this page may still show what it read for the account signed in before.';

export const SignInChanged: React.FC = () => {
  //  this page's own address, without its fragment: a link to the same address with one would only scroll
  const here = window.location.href.split('#')[0];
  return (
    <p role="alert" className="text-[11px] font-bold text-amber-400 mt-2 leading-relaxed max-w-2xl">
      {PAGE_SIGN_IN_CHANGED}{' '}
      <a href={here} className="underline text-sky-300 hover:text-sky-200">Reload this page</a>
      {' '}to see, and act on, what the account signed in now holds.
    </p>
  );
};
