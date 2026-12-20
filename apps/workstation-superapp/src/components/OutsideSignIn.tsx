// G58 (FU-2862; P6.1 clause 2) - SIGN-IN WITH AN OUTSIDE IDENTITY PROVIDER, FROM THE PAGES. Held (hold H10): nothing
// here is drawn unless the server's own status (GET /api/v1/auth/outside/status) says it is open, which it is only with
// its switch on, a provider configured and the Owner's dated release (agentic_core/auth/outside_signin.py); the switch
// stays off in the tree. The sign-in page starts a sign-in, Settings starts a link of the signed-in account, and the
// provider sends the browser back to the callback page (pages/OutsideSignInCallback.tsx), which finishes either and
// keeps the sign-in's pair as the password sign-in does.
import React, { useEffect, useState } from 'react';
import { apiJson, errorMessage } from '../lib/api';

export interface OutsideStatus { held: boolean; said: string }
export const OUTSIDE_STATUS_URL = '/api/v1/auth/outside/status';

export function useOutsideStatus(): OutsideStatus | null {
  const [st, setSt] = useState<OutsideStatus | null>(null);
  useEffect(() => {
    let live = true;
    apiJson<OutsideStatus>(OUTSIDE_STATUS_URL).then(s => { if (live) setSt(s); }, () => { if (live) setSt(null); });
    return () => { live = false; };
  }, []);
  return st;
}

/** The sign-in page's start: drawn only when the server says outside sign-in is open. */
export const OutsideSignInStart: React.FC<{ back: string }> = ({ back }) => {
  const st = useOutsideStatus();
  const [err, setErr] = useState('');
  if (!st || st.held) return null;
  const go = () => {
    setErr('');
    apiJson<{ authorize_url: string }>(`/api/v1/auth/outside/start?return_to=${encodeURIComponent(back)}`)
      .then(d => window.location.assign(d.authorize_url), e => setErr(errorMessage(e)));
  };
  return (
    <div data-testid="outside-signin-start" className="space-y-1">
      <button type="button" onClick={go} className="text-sm font-bold text-accent underline">Sign in with your outside account</button>
      {err && <p role="alert" data-testid="outside-signin-failed" className="text-xs text-danger">{err}</p>}
    </div>
  );
};

/** Settings: link (or unlink) the signed-in account to an outside sign-in, drawn only when it is open. */
export const OutsideSignInLink: React.FC = () => {
  const st = useOutsideStatus();
  const [said, setSaid] = useState('');
  if (!st || st.held) return null;
  const link = () => {
    setSaid('');
    apiJson<{ authorize_url: string }>('/api/v1/auth/outside/link', { method: 'POST', body: { return_to: '/settings' } })
      .then(d => window.location.assign(d.authorize_url), e => setSaid(errorMessage(e)));
  };
  const unlink = () => {
    setSaid('');
    apiJson<{ unlinked: number }>('/api/v1/auth/outside/unlink', { method: 'POST' })
      .then(d => setSaid(d.unlinked ? 'Your account is no longer linked to an outside sign-in.' : 'Your account was not linked.'),
        e => setSaid(errorMessage(e)));
  };
  return (
    <section data-testid="outside-signin-link" className="space-y-1">
      <h3 className="text-sm font-bold text-ink">Outside sign-in</h3>
      <p className="text-xs text-ink-muted">Only you link your account, from here; no email address is ever read to link it.</p>
      <button type="button" onClick={link} className="text-xs font-bold text-accent underline mr-3">Link an outside sign-in</button>
      <button type="button" onClick={unlink} className="text-xs font-bold text-ink-muted underline">Unlink it</button>
      {said && <p role="status" data-testid="outside-signin-said" className="text-xs text-ink-secondary">{said}</p>}
    </section>
  );
};
