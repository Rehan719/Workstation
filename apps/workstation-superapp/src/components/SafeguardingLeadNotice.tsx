// G162 (FU-8974) - TOLD WITHOUT OPENING A LIST: while no account is known as the safeguarding lead's, an administrator is
// told so above every page, with a way to the page that says how to name one. The server decides who is told and says it
// (GET /api/v1/auth/me, `safeguarding`), in the same words whether or not a concern waits. Nobody else is shown anything.
import React from 'react';
import { Link } from 'react-router-dom';
import type { WhoAmI } from '../lib/auth';

export const SafeguardingLeadNotice: React.FC<{ identity: WhoAmI | null }> = ({ identity }) => {
  const s = identity?.mode === 'authenticated' ? identity.safeguarding : undefined;
  if (!s || s.lead || !s.said) return null;
  return (
    <aside aria-label="No safeguarding lead is known" data-testid="safeguarding-lead-notice"
      className="mb-4 rounded-xl border border-warn/40 bg-warn/5 p-3 text-sm text-ink">
      <p>{s.said} <Link to="/safeguarding" className="underline font-semibold text-info">Open the Safeguarding page</Link></p>
    </aside>
  );
};

export default SafeguardingLeadNotice;
