// G162 (FU-3475) - TOLD WITHOUT OPENING A LIST, above every page: an administrator, while no account is known as the
// safeguarding lead's, with a way to the page that says how to name one; and (security review of G162, FU-3477) the lead,
// while a concern waits: that one waits, and nothing of it. The server decides who is told and says it (GET
// /api/v1/auth/me, `safeguarding`). Nobody else is shown anything. Whoever is told, or may be, is asked again at each page,
// after an act on a concern, and every few minutes while the page is on screen; for everybody else nothing is asked again.
import React, { useEffect, useRef, useState } from 'react';
import { Link, useLocation } from 'react-router-dom';
import { forgetProbeAnswer, whoami, type WhoAmI } from '../lib/auth';

//  W959's rule: the silence is named. An answer that could not be had changes nothing: what was said last stays
const sayAsBefore = (): undefined => undefined;

export const ASK_AGAIN_MS = 5 * 60_000;

export const SafeguardingLeadNotice: React.FC<{ identity: WhoAmI | null }> = ({ identity }) => {
  const given = identity?.mode === 'authenticated' ? identity.safeguarding : undefined;
  const [now, setNow] = useState<{ of: WhoAmI | null; s: WhoAmI['safeguarding'] } | null>(null);
  const { pathname } = useLocation();
  const first = useRef(true);
  const told = !!given;
  const [turn, setTurn] = useState(0);
  useEffect(() => {
    if (!told) return undefined;
    const again = () => setTurn(n => n + 1);
    const timer = window.setInterval(() => { if (!document.hidden) again(); }, ASK_AGAIN_MS);
    window.addEventListener('ws:safeguarding', again);
    return () => { window.clearInterval(timer); window.removeEventListener('ws:safeguarding', again); };
  }, [told]);
  useEffect(() => {
    if (first.current) { first.current = false; return undefined; }     // the shell's own read has just said it
    if (!told) return undefined;
    let live = true;
    forgetProbeAnswer();
    whoami().then(w => { if (live && w.mode === 'authenticated') setNow({ of: identity, s: w.safeguarding }); }).catch(sayAsBefore);
    return () => { live = false; };
  }, [pathname, turn, told, identity]);
  //  an answer read for an earlier sign-in is never shown for this one
  const s = now && now.of === identity && given ? now.s : given;
  if (!s || !s.said) return null;
  return (
    <aside aria-label="Safeguarding" data-testid="safeguarding-lead-notice"
      className="mb-4 rounded-xl border border-warn/40 bg-warn/5 p-3 text-sm text-ink">
      <p>{s.said} <Link to="/safeguarding" className="underline font-semibold text-info">Open the Safeguarding page</Link></p>
    </aside>
  );
};

export default SafeguardingLeadNotice;
