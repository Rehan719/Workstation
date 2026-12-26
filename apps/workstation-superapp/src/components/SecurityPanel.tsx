import { forgetGenesisAtSignOut } from '../lib/genesisIdea';   // G185 (FU-3513)
import React, { useCallback, useEffect, useState } from 'react';
import { Card, Button } from '@workstation/ui';
import { KeyRound, LogOut, ShieldCheck } from 'lucide-react';
import { apiJson, errorMessage } from '../lib/api';
import { goToSignIn } from '../lib/auth';

// W1900 (P6.1 clause 1) - THE SECURITY PANEL, in Settings. It says whether a second factor guards this account's
// sign-in and whether the account must have one (an administrator's, or one on the scholar roster), from GET
// /api/v1/auth/second-factor/status. Enrolling: the secret is shown once for the authenticator app (POST .../enrol);
// a right code and the account's password, asked again (review 1: a session alone does not enrol a factor that would
// lock its person out), confirm it (POST .../confirm), and the answer's recovery codes are shown here ONCE, held in this
// panel's state only (no browser storage, no other page), cleared when the person says they kept them; every sign-in
// the account held is then ended by the server, so the panel sends the person to sign in again with a code.
// It never shows a recovery code again: the status answers how many are left, a count only.
//
// W1710's sign-out-everywhere (the rider: no page offered it): the person ends every sign-in their account holds. The panel says what
// it ends and what it keeps, asks once, then sends the person to sign in. With sign-in off neither is offered.

type Status = {
  auth_enabled: boolean; enrolled?: boolean; pending?: boolean; required?: boolean; required_why?: string | null;
  enrolled_at?: string | null; recovery_codes_left?: number; said?: string;
};
type Started = { secret: string; otpauth_uri: string; said: string };
type Confirmed = { recovery_codes: string[]; shown_once: string; said: string };
type SignedOut = { ended: number; api_keys_kept: number; said: string; other_accounts: string };

export const SIGN_OUT_EVERYWHERE_ASKS = ('Sign out everywhere? Every sign-in this account holds ends, on every device and '
  + 'browser, this one included, and you sign in again. Your API keys are not sign-ins and are kept.');

export default function SecurityPanel() {
  const [status, setStatus] = useState<Status | null>(null);
  const [readError, setReadError] = useState('');
  const [started, setStarted] = useState<Started | null>(null);
  const [code, setCode] = useState('');
  const [password, setPassword] = useState('');
  const [codes, setCodes] = useState<Confirmed | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [asking, setAsking] = useState(false);
  const [signedOut, setSignedOut] = useState<SignedOut | null>(null);

  const read = useCallback(() => {
    apiJson<Status>('/api/v1/auth/second-factor/status')
      .then(d => { setStatus(d); setReadError(''); })
      .catch(e => { setStatus(null); setReadError(errorMessage(e)); });
  }, []);
  useEffect(() => { read(); }, [read]);

  const start = async () => {
    setBusy(true); setError('');
    try { setStarted(await apiJson<Started>('/api/v1/auth/second-factor/enrol', { method: 'POST' })); setCode(''); }
    catch (e) { setError(errorMessage(e)); }
    setBusy(false);
  };

  const confirm = async () => {
    if (!code.trim() || !password) return;
    setBusy(true); setError('');
    try {
      const d = await apiJson<Confirmed>('/api/v1/auth/second-factor/confirm', { method: 'POST', body: { code: code.trim(), password } });
      setStarted(null); setCode(''); setPassword(''); setCodes(d);
    } catch (e) { setError(errorMessage(e)); setPassword(''); }
    setBusy(false);
  };

  const signOutEverywhere = async () => {
    setAsking(false); setBusy(true); setError('');
    try { setSignedOut(await apiJson<SignedOut>('/api/v1/auth/sign-out-everywhere', { method: 'POST' })); forgetGenesisAtSignOut(); }
    catch (e) { setError(errorMessage(e)); }
    setBusy(false);
  };

  if (readError) {
    return (
      <Card className="p-8 space-y-2">
        <h3 className="text-sm font-black text-ink uppercase tracking-wide">Security</h3>
        <p data-testid="security-read-failed" className="text-xs text-warn break-words">
          Whether a second factor guards this account could not be read: {readError}
        </p>
      </Card>
    );
  }
  if (status === null) return null;
  if (!status.auth_enabled) {
    return (
      <Card className="p-8 space-y-2">
        <h3 className="text-sm font-black text-ink uppercase tracking-wide">Security</h3>
        <p data-testid="security-sign-in-off" className="text-xs text-ink-muted leading-relaxed">{status.said}</p>
      </Card>
    );
  }
  return (
    <Card className="p-8 space-y-4">
      <h3 className="text-sm font-black text-ink uppercase tracking-wide flex items-center gap-2"><ShieldCheck size={14} /> Security</h3>
      <p data-testid="security-status" className={`text-xs leading-relaxed ${status.required && !status.enrolled ? 'text-warn' : 'text-ink-muted'}`}>
        {status.said}
      </p>

      {codes ? (
        <div data-testid="recovery-codes" className="space-y-3 rounded-xl border border-warn/30 p-4">
          <p className="text-xs text-warn font-bold">{codes.shown_once}</p>
          <ul className="grid grid-cols-2 gap-1 font-mono text-sm text-ink">
            {codes.recovery_codes.map(c => <li key={c}>{c}</li>)}
          </ul>
          <p className="text-xs text-ink-muted">{codes.said}</p>
          <Button type="button" data-testid="recovery-codes-kept" onClick={() => { setCodes(null); goToSignIn(false); }}
            className="bg-highlight text-accent-ink text-xs w-fit">I have kept them: sign in again</Button>
        </div>
      ) : started ? (
        <div data-testid="enrol-started" className="space-y-3">
          <p className="text-xs text-ink-secondary leading-relaxed">{started.said}</p>
          <p className="text-xs text-ink font-mono break-all" data-testid="enrol-secret">{started.secret}</p>
          <p className="text-xs text-ink-muted break-all">{started.otpauth_uri}</p>
          <input data-testid="enrol-code" value={code} onChange={e => setCode(e.target.value)} placeholder="6-digit code"
            autoComplete="one-time-code" inputMode="numeric"
            className="w-full bg-surface border border-subtle rounded-xl p-3 text-sm text-ink placeholder:text-ink-muted" />
          <input data-testid="enrol-password" type="password" value={password} onChange={e => setPassword(e.target.value)}
            placeholder="Your password, asked again" autoComplete="current-password" aria-label="Your password, asked again"
            className="w-full bg-surface border border-subtle rounded-xl p-3 text-sm text-ink placeholder:text-ink-muted" />
          <Button type="button" data-testid="enrol-confirm" onClick={confirm} disabled={busy || !code.trim() || !password}
            className="bg-highlight text-accent-ink text-xs w-fit"><KeyRound size={14} /> Confirm</Button>
        </div>
      ) : !status.enrolled ? (
        <Button type="button" data-testid="enrol-start" onClick={start} disabled={busy}
          className="bg-highlight text-accent-ink text-xs w-fit"><KeyRound size={14} /> Enrol an authenticator app</Button>
      ) : null}

      <div className="space-y-2 border-t border-subtle pt-4">
        {signedOut ? (
          <div data-testid="signed-out-everywhere" className="space-y-2">
            <p className="text-xs text-ok leading-relaxed">{signedOut.said}</p>
            <Button type="button" onClick={() => goToSignIn(false)} className="bg-highlight text-accent-ink text-xs w-fit">Sign in again</Button>
          </div>
        ) : asking ? (
          <div data-testid="sign-out-everywhere-ask" className="space-y-2">
            <p className="text-xs text-ink-secondary leading-relaxed">{SIGN_OUT_EVERYWHERE_ASKS}</p>
            <div className="flex gap-3">
              <button type="button" data-testid="sign-out-everywhere-yes" onClick={signOutEverywhere}
                className="text-xs font-black uppercase tracking-[0.2em] text-danger">Yes, sign out everywhere</button>
              <button type="button" onClick={() => setAsking(false)}
                className="text-xs font-black uppercase tracking-[0.2em] text-ink-muted">Stay signed in</button>
            </div>
          </div>
        ) : (
          <Button type="button" data-testid="sign-out-everywhere" onClick={() => setAsking(true)} disabled={busy}
            variant="outline" className="text-xs border-subtle text-ink-muted w-fit"><LogOut size={14} /> Sign out everywhere</Button>
        )}
      </div>
      {error && <p data-testid="security-error" className="text-xs text-warn break-words">{error}</p>}
    </Card>
  );
}
