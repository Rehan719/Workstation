// G185 (review 2; FU-3513, FU-3514) - THE FOOT OF EVERY PAGE THE SHELL DRAWS, signed in or not: the two pages anyone may
// open without an account (lib/auth.ts OPEN_PAGES). They were linked from the sign-in, Support and Settings pages alone, so
// a person stuck on any other page, or on an invitation's page, had no way to them. Plain links, so they work with the
// keyboard, in a new tab and when the rest of a page has failed.
import React from 'react';

export const PageFoot: React.FC = () => (
  <footer data-testid="page-foot" className="mt-10 border-t border-subtle pt-4 pb-2">
    <p className="flex flex-wrap gap-x-6 gap-y-3 text-sm">
      <a href="/accessibility" className="text-accent underline">Accessibility: is something hard to use? Tell us</a>
      <a href="/kept-in-your-browser" className="text-accent underline">What this browser keeps</a>
    </p>
  </footer>
);
