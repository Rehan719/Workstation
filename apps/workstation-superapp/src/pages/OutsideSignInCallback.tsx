// G58 (FU-2862; P6.1 clause 2) - THE PAGE THE OUTSIDE PROVIDER SENDS THE BROWSER BACK TO. It reads the code and the
// state from its own address and asks the server's callback (GET /api/v1/auth/outside/callback; the state's cookie and,
// for a link, the account's own bearer ride with it), which verifies everything before anyone is signed in. A sign-in's
// answer is the same pair the password sign-in hands out, kept the same way (setToken, setRefreshToken), and the page
// goes back to the path the sign-in started from (returnPath: only ever a path on this site). A link's answer is said.
// Anything refused is said in the server's own words, and nothing is kept. Held (hold H10): with the switch off the
// server answers 423 and the page says so.
// G70 (FU-2928; P6.1 clause 2) - AN ACCOUNT WITH A SECOND FACTOR ENROLLED: the server answers the callback with the
// second factor's step (401, second_factor_needed, a step token that opens only the verify route), as it answers a right
// password. The page takes the step here, as the sign-in page does: it asks for the code from the authenticator app (or a
// recovery code), sends nothing until one is typed, and keeps the pair only from the verify route's answer. The step
// token is held in this page's state only and is never kept.
import React, { useEffect, useRef, useState } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { bodyDetail, bodyOrNull, errorMessage } from '../lib/api';
import { returnPath, setRefreshToken, setToken } from '../lib/auth';

type Answer = { access_token?: string; refresh_token?: string; return_to?: string; linked?: boolean; said?: string;
  second_factor_needed?: boolean; step_token?: string; detail?: unknown };

export const OutsideSignInCallback: React.FC = () => {
  const [sp] = useSearchParams();
  const nav = useNavigate();
  const [said, setSaid] = useState('Finishing the sign-in...');
  const [failed, setFailed] = useState(false);
  const [step, setStep] = useState<string | null>(null);    // FU-2928 - the step token, this page's state only
  const [code, setCode] = useState('');
  const [useRecovery, setUseRecovery] = useState(false);
  const [busy, setBusy] = useState(false);
  const back = useRef('/');
  const asked = useRef(false);
  const signedIn = (d: Answer, to: string) => {
    setToken(d.access_token as string);
    setRefreshToken(d.refresh_token as string);
    nav(returnPath(to));
  };
  useEffect(() => {
    if (asked.current) return;          // the code and the state are single-use: asked once
    asked.current = true;
    const q = new URLSearchParams({ code: sp.get('code') ?? '', state: sp.get('state') ?? '' });
    fetch(`/api/v1/auth/outside/callback?${q.toString()}`).then(async r => {
      const d = (await bodyOrNull<Answer>(r)) ?? {};
      //  FU-2928 - the account asks for its second factor: the code step, no pair yet
      if (r.status === 401 && d.second_factor_needed && d.step_token) {
        setStep(d.step_token);
        setSaid(bodyDetail(d, 'This account asks for its second factor.'));
        return;
      }
      if (!r.ok) { setFailed(true); setSaid(bodyDetail(d, r.statusText || `HTTP ${r.status}`)); return; }
      if (d.access_token && d.refresh_token) { signedIn(d, d.return_to ?? '/'); return; }
      back.current = d.return_to ?? '/';
      setSaid(d.said ?? (d.linked ? 'Your account is linked.' : 'Nothing was done.'));
    }).catch(e => { setFailed(true); setSaid(errorMessage(e)); });
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [sp, nav]);
  const verify = async (ev: React.FormEvent) => {
    ev.preventDefault();
    if (!step || !code.trim()) return;   // nothing is sent until a code is typed
    setBusy(true);
    try {
      const r = await fetch('/api/v1/auth/second-factor/verify', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(useRecovery ? { step_token: step, recovery_code: code.trim() } : { step_token: step, code: code.trim() }),
      });
      const d = (await bodyOrNull<Answer>(r)) ?? {};
      setCode('');
      if (!r.ok) { setFailed(true); setSaid(bodyDetail(d, r.statusText || `HTTP ${r.status}`)); setBusy(false); return; }
      setStep(null);
      if (d.access_token && d.refresh_token) { signedIn(d, back.current); return; }
      setSaid('Nothing was done.');
    } catch (e) { setFailed(true); setSaid(errorMessage(e)); }
    setBusy(false);
  };
  return (
    <div className="max-w-lg mx-auto pt-10 space-y-3">
      <h1 className="text-2xl font-black text-ink">Outside sign-in</h1>
      <p role={failed ? 'alert' : 'status'} data-testid="outside-callback-said"
        className={failed ? 'text-sm text-danger' : 'text-sm text-ink-secondary'}>{said}</p>
      {step && (
        <form onSubmit={ev => { void verify(ev); }} className="space-y-2" aria-label="Second factor">
          <label className="block text-xs text-ink">
            {useRecovery ? 'Type one of your recovery codes. Each works once.' : 'Type the code your authenticator app shows.'}
            <input data-testid="outside-second-factor-code" value={code} onChange={e => setCode(e.target.value)}
              placeholder={useRecovery ? 'Recovery code' : '6-digit code'} autoComplete="one-time-code"
              className="mt-1 block w-full rounded-xl border border-subtle bg-surface p-3 text-sm text-ink placeholder:text-ink-muted" />
          </label>
          <button type="submit" disabled={busy || !code.trim()} data-testid="outside-second-factor-verify"
            className="text-sm font-bold text-accent underline disabled:text-ink-muted disabled:no-underline">Verify</button>
          <button type="button" onClick={() => { setUseRecovery(u => !u); setCode(''); }}
            className="ms-3 text-xs text-accent underline">{useRecovery ? 'Use a code from the app' : 'Use a recovery code'}</button>
        </form>
      )}
      <a href="/login" className="text-xs text-accent underline">Back to the sign-in page</a>
    </div>
  );
};

export default OutsideSignInCallback;
