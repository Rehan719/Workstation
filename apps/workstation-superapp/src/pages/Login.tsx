import React, { useEffect, useState } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import { Card, Button } from '@workstation/ui';
import { KeyRound, Loader2, LogIn, ShieldCheck, UserPlus } from 'lucide-react';
import { forgetGenesisAtSignOut } from '../lib/genesisIdea';   // G185 (FU-3513)
import { clearToken, returnPath, setRefreshToken, setToken, whoami, WhoAmI } from '../lib/auth';   // W1253: returnPath, setRefreshToken
import { endedSaid } from '../lib/auth';   // W2701 - why the sign-in ended, in the server's sentence
import { apiJson, axiosDetail, bodyOrNull, errorMessage } from '../lib/api';   // W927 - a read is used only on a 2xx
import { silenceIsRight } from '../components/ReadFailures';   // W961 - a silence named with its reason (integration of W1900)
import { ChildCodeSignIn } from '../components/ChildCodeSignIn';   // G47 (FU-2838)
import { DataComplaintLink } from '../components/DataComplaintLink';   // G176 (FU-3489)
import { OutsideSignInStart } from '../components/OutsideSignIn';   // G58 (FU-2862) - drawn only once H10 is open

// §14 (W296) — the FRONT DOOR: the multi-user journey can begin. Honest at every edge:
//  - auth-off single-user mode says so (no fake login theatre);
//  - registration is Owner-curated (admin-only backend) — the admin gets an in-page add-user
//    form; everyone else is told to ask the Owner, never shown a fake signup.
export const Login: React.FC = () => {
  const nav = useNavigate();
  //  W1253 - why the person is here, and where a sign-in sends them back to: a session that ended says so, and the
  //  page they were on is where they go, only ever a path on this site (returnPath)
  const [sp] = useSearchParams();
  const ended = sp.get('session') === 'ended';
  //  W2701 - the server's reason, when the renewal it refused gave one (a second factor enrolled, ...): said once
  const [endedWhy] = useState<string | null>(() => (ended ? endedSaid() : null));
  useEffect(() => { if (ended) endedSaid(true); }, [ended]);
  const back = returnPath(sp.get('next'));
  const [who, setWho] = useState<WhoAmI | null>(null);
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [nu, setNu] = useState({ username: '', password: '', role: 'user' });
  const [nuMsg, setNuMsg] = useState('');
  // W297 — signup renders ONLY when the backend truthfully reports the Owner enabled it
  const [cfg, setCfg] = useState<{ self_serve_signup_enabled?: boolean; registration?: string } | null>(null);
  const [su, setSu] = useState({ username: '', password: '' });
  const [suMsg, setSuMsg] = useState('');
  //  W1005 - a setting that was not read is said as unread, never shown as signup being off
  const [cfgErr, setCfgErr] = useState('');
  //  W1900 (P6.1 clause 1) - THE CODE STEP. An account with a second factor is answered "second factor needed" with a
  //  step token that opens only the verify route; the page asks for a code from the authenticator app (or a recovery
  //  code) and sends nothing until one is typed. The step token is held in this page's state only.
  const [step, setStep] = useState<{ token: string; said: string } | null>(null);
  const [code, setCode] = useState('');
  const [useRecovery, setUseRecovery] = useState(false);

  useEffect(() => {
    whoami().then(setWho);
    apiJson('/api/v1/auth/config').then(d => { setCfg(d); setCfgErr(''); })
      .catch(e => { setCfg(null); setCfgErr(errorMessage(e)); });
  }, []);

  //  W1005 - a refusal says the server's status and reason; an object or a list is said by its message, never as
  //  "[object Object]" (a field check answers a list)
  const refusal = (r: Response, d: unknown) => `Failed (HTTP ${r.status}): ${axiosDetail({ response: { data: d } }, 'no reason given')}`;

  const signup = async () => {
    if (!su.username.trim() || !su.password) return;
    setSuMsg('');
    try {
      const r = await fetch('/api/v1/auth/signup', {
        method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(su),
      });
      const d = await bodyOrNull(r);
      setSuMsg(r.ok ? `Account '${su.username}' created — sign in above.` : refusal(r, d));
      if (r.ok) { setUsername(su.username); setSu({ username: '', password: '' }); }
    } catch (e) {
      setSuMsg(errorMessage(e));   // W1005 - a network failure is said, never an unhandled rejection
    }
  };

  const login = async () => {
    if (!username.trim() || !password) return;
    setBusy(true); setError('');
    try {
      const body = new URLSearchParams({ username, password });
      const r = await fetch('/api/v1/auth/token', {
        method: 'POST', headers: { 'Content-Type': 'application/x-www-form-urlencoded' }, body,
      });
      //  W1005 - past the attempt limit the server says when to try again (429); the page said "HTTP 429"
      if (!r.ok) {
        const d = await bodyOrNull(r);
        //  W1900 - the password was right and the account asks for a code: the code step, no pair yet
        if (r.status === 401 && d && typeof d === 'object' && (d as { second_factor_needed?: boolean }).second_factor_needed) {
          const sd = d as { step_token: string; detail: string };
          setStep({ token: sd.step_token, said: sd.detail }); setCode(''); setPassword(''); setBusy(false); return;
        }
        setError(r.status === 401 ? 'Invalid username or password.' : refusal(r, d)); setBusy(false); return;
      }
      await signedIn(await r.json());
    } catch (e) { setError(errorMessage(e)); }
    setBusy(false);
  };

  //  W1253 - the pair kept, and back to the page the person was on. W1900 - an account that must have a second factor
  //  and has none goes to Settings' security panel first: nothing else answers it until it enrols.
  const signedIn = async (d: { access_token: string; refresh_token: string }) => {
    setToken(d.access_token);
    setRefreshToken(d.refresh_token);   // W1253 - so a session that runs out is renewed in place, not ended
    setWho(await whoami());
    let mustEnrol = false;
    try {
      const me = await apiJson<{ second_factor?: { enrolled?: boolean | null; required?: boolean } }>('/api/v1/auth/me');
      mustEnrol = !!me?.second_factor?.required && me.second_factor.enrolled === false;
    } catch { silenceIsRight('an unread account read sends the person back to their page, where every refusal is said in the words of the server, enrol first included')(); }
    if (mustEnrol) { nav('/settings?security=enrol'); return; }
    nav(back);                          // W1253 - back to the page the person was on
  };

  const verify = async () => {
    if (!step || !code.trim()) return;   // W1900 - nothing is sent until a code is typed
    setBusy(true); setError('');
    try {
      const r = await fetch('/api/v1/auth/second-factor/verify', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(useRecovery ? { step_token: step.token, recovery_code: code.trim() }
          : { step_token: step.token, code: code.trim() }),
      });
      const d = await bodyOrNull(r);
      if (!r.ok) { setError(refusal(r, d)); setCode(''); setBusy(false); return; }
      setStep(null); setCode('');
      await signedIn(d as { access_token: string; refresh_token: string });
    } catch (e) { setError(errorMessage(e)); }
    setBusy(false);
  };

  const logout = async () => { forgetGenesisAtSignOut(); clearToken(); setWho(await whoami()); };

  const addUser = async () => {
    if (!nu.username.trim() || !nu.password) return;
    setNuMsg('');
    try {
      const r = await fetch('/api/v1/auth/register', {
        method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(nu),
      });
      const d = await bodyOrNull(r);
      setNuMsg(r.ok ? `Created '${nu.username}' (${d?.role ?? 'its role not said'}).` : refusal(r, d));
      if (r.ok) setNu({ username: '', password: '', role: 'user' });
    } catch {
      setNuMsg('Failed: backend unreachable.');   // cluster 2 — network failure must not reject unhandled
    }
  };

  return (
    <div className="max-w-lg mx-auto space-y-8 pb-24 pt-10">
      <header>
        <p className="text-xs font-black uppercase tracking-[0.3em] text-accent-2 mb-2">Workstation IDBO · Access</p>
        <h1 className="text-4xl font-black tracking-tight text-ink uppercase italic">Sign in</h1>
        {/* G185 (FU-3513, FU-3514) - the two pages anyone may read without an account */}
        <p className="mt-3 flex flex-wrap gap-x-5 gap-y-2 text-sm">
          <Link to="/accessibility" className="text-accent underline">Accessibility: hard to use? Tell us</Link>
          <Link to="/kept-in-your-browser" className="text-accent underline">What this browser keeps</Link>
        </p>
      </header>

      {/* W1253 - a session that ended says so, in plain words, and what happens once the person signs in again */}
      {ended && who?.mode !== 'authenticated' && (
        <Card className="p-5 border-info/30 bg-info/5">
          <div role="status" data-testid="session-ended" className="space-y-1">
            <p className="text-sm text-info font-bold">{endedWhy ?? 'Your session ended. Sign in again to carry on.'}</p>
            {back !== '/' && (
              <p data-testid="session-ended-back" className="text-xs text-ink-secondary leading-relaxed">
                Once you are signed in you will go back to the page you were on. What you were typing in the Genesis idea
                box or in an enterprise's Converse box is still there.
              </p>
            )}
          </div>
        </Card>
      )}

      {who?.mode === 'auth-off' && (
        <Card className="p-5 border-warn/30 bg-warn/5">
          <p className="text-xs text-warn font-bold flex items-center gap-2"><ShieldCheck size={14} />
            Single-user mode — authentication is currently OFF (AUTH_ENABLED=false), so the whole
            platform is open without a sign-in. Multi-user isolation activates when the Owner enables auth.</p>
        </Card>
      )}

      {/* W930 - a session the server's answer did not settle is said, never shown as auth off */}
      {who?.mode === 'unknown' && (
        <p role="status" data-testid="session-not-known" className="text-xs text-warn font-bold">
          Whether you are signed in is not known: {who.basis}
        </p>
      )}

      {who?.mode !== 'authenticated' && step && (
        <Card className="p-6 space-y-4">
          <p data-testid="second-factor-step" className="text-sm text-ink font-bold flex items-center gap-2"><ShieldCheck size={14} />
            {useRecovery ? 'Type one of your recovery codes. Each works once.' : 'Type the code your authenticator app shows.'}</p>
          <p className="text-xs text-ink-muted leading-relaxed">{step.said}</p>
          <input data-testid="second-factor-code" value={code} onChange={e => setCode(e.target.value)}
            placeholder={useRecovery ? 'Recovery code' : '6-digit code'} autoComplete="one-time-code"
            inputMode={useRecovery ? 'text' : 'numeric'} onKeyDown={e => e.key === 'Enter' && verify()}
            className="w-full bg-surface border border-subtle rounded-xl p-3 text-sm text-ink placeholder:text-ink-muted focus:outline-none focus:border-accent-2/50" />
          <div className="flex items-center gap-3">
            <Button onClick={verify} disabled={busy || !code.trim()} data-testid="second-factor-verify" className="flex items-center gap-2 bg-highlight text-accent-ink text-sm">
              {busy ? <Loader2 size={15} className="animate-spin" /> : <KeyRound size={15} />} Verify
            </Button>
            <button type="button" onClick={() => { setUseRecovery(!useRecovery); setCode(''); }}
              className="text-xs font-black uppercase tracking-[0.2em] text-ink-muted">
              {useRecovery ? 'Use a code from the app' : 'Use a recovery code'}
            </button>
            <button type="button" onClick={() => { setStep(null); setCode(''); setError(''); }}
              className="text-xs font-black uppercase tracking-[0.2em] text-ink-muted">Start again</button>
          </div>
          {error && <p className="text-danger text-xs font-bold">{error}</p>}
          <p className="text-xs text-ink-muted">Lost the app and the recovery codes? The platform's administrator can reset a
            learner's second factor; the Owner resets an administrator's on the machine.</p>
        </Card>
      )}

      {who?.mode === 'authenticated' ? (
        <Card className="p-6 space-y-3">
          <p className="text-sm text-ink font-black">Signed in as {who.username} <span className="text-xs font-black uppercase px-1.5 py-0.5 rounded bg-accent-2/15 text-accent-2 ml-1">{who.role}</span></p>
          <Button onClick={logout} className="bg-surface-raised text-ink text-xs">Sign out</Button>
        </Card>
      ) : step ? null : (
        <Card className="p-6 space-y-4">
          <input value={username} onChange={e => setUsername(e.target.value)} placeholder="Username" autoComplete="username"
            className="w-full bg-surface border border-subtle rounded-xl p-3 text-sm text-ink placeholder:text-ink-muted focus:outline-none focus:border-accent-2/50" />
          <input value={password} onChange={e => setPassword(e.target.value)} placeholder="Password" type="password" autoComplete="current-password"
            onKeyDown={e => e.key === 'Enter' && login()}
            className="w-full bg-surface border border-subtle rounded-xl p-3 text-sm text-ink placeholder:text-ink-muted focus:outline-none focus:border-accent-2/50" />
          <div className="flex items-center gap-3">
            <Button onClick={login} disabled={busy || !username.trim() || !password} className="flex items-center gap-2 bg-highlight text-accent-ink text-sm">
              {busy ? <Loader2 size={15} className="animate-spin" /> : <LogIn size={15} />} Sign in
            </Button>
            {error && <p className="text-danger text-xs font-bold">{error}</p>}
          </div>
          <p className="text-xs text-ink-muted flex items-center gap-1.5" data-testid="signup-state"><KeyRound size={12} />
            {cfgErr ? `Whether self-serve signup is on could not be read (${cfgErr}).`
              : cfg === null ? 'Reading whether self-serve signup is on…'
              : cfg.self_serve_signup_enabled
              ? 'Self-serve signup is enabled by the Owner — create an account below.'
              : 'Accounts are Owner-curated — ask the Owner for access. There is no self-serve signup unless the Owner enables it.'}</p>
        </Card>
      )}

      {/* G176 (FU-3489) - a person with no account is sent here, so the page anyone may complain on is named here */}
      <p className="text-sm"><DataComplaintLink to="/data-complaint" /></p>
      {/* G47 (FU-2838) - a child signs in only with the one-time code its guardian gave (or the guardian's device) */}
      {who?.mode !== 'authenticated' && !step && <ChildCodeSignIn onSignedIn={signedIn} />}
      {/* G58 (FU-2862) - sign-in with an outside provider: drawn only when the server says it is open (hold H10) */}
      {who?.mode !== 'authenticated' && !step && <OutsideSignInStart back={back} />}

      {/* W297 — self-serve signup: rendered ONLY when the Owner's flag is genuinely on */}
      {who?.mode !== 'authenticated' && cfg?.self_serve_signup_enabled && (
        <Card className="p-6 space-y-3 border-ok/30">
          <p className="text-xs font-semibold text-ok flex items-center gap-2"><UserPlus size={13} /> Create an account (Owner-enabled self-serve)</p>
          <div className="grid grid-cols-1 @[480px]:grid-cols-2 gap-2">
            <input value={su.username} onChange={e => setSu({ ...su, username: e.target.value })} placeholder="Username (≥3 chars)"
              className="bg-surface border border-subtle rounded-lg p-2.5 text-sm text-ink" />
            <input value={su.password} onChange={e => setSu({ ...su, password: e.target.value })} placeholder="Password (≥8 chars)" type="password"
              className="bg-surface border border-subtle rounded-lg p-2.5 text-sm text-ink" />
          </div>
          <div className="flex items-center gap-3">
            <Button onClick={signup} className="bg-ok/20 text-ok text-xs">Create account</Button>
            {suMsg && <p className="text-xs text-ink-muted">{suMsg}</p>}
          </div>
        </Card>
      )}

      {who?.mode === 'authenticated' && who.role === 'admin' && (
        <Card className="p-6 space-y-3 border-info/30">
          <p className="text-xs font-semibold text-info flex items-center gap-2"><UserPlus size={13} /> Add a user (Owner-curated registration)</p>
          <div className="grid grid-cols-1 @[480px]:grid-cols-3 gap-2">
            <input value={nu.username} onChange={e => setNu({ ...nu, username: e.target.value })} placeholder="Username"
              className="bg-surface border border-subtle rounded-lg p-2.5 text-sm text-ink" />
            <input value={nu.password} onChange={e => setNu({ ...nu, password: e.target.value })} placeholder="Password" type="password"
              className="bg-surface border border-subtle rounded-lg p-2.5 text-sm text-ink" />
            <select value={nu.role} onChange={e => setNu({ ...nu, role: e.target.value })}
              className="bg-surface border border-subtle rounded-lg p-2.5 text-sm text-ink">
              <option value="user">user</option><option value="viewer">viewer</option><option value="admin">admin</option>
            </select>
          </div>
          <div className="flex items-center gap-3">
            <Button onClick={addUser} className="bg-info/20 text-info text-xs">Create user</Button>
            {nuMsg && <p className="text-xs text-ink-muted">{nuMsg}</p>}
          </div>
        </Card>
      )}
    </div>
  );
};
