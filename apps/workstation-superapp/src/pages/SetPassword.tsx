import React, { useEffect, useState } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import { Card, Button } from '@workstation/ui';
import { KeyRound, Loader2 } from 'lucide-react';
import { ApiError, apiJson, errorMessage } from '../lib/api';

// W1671 (P4.1) - THE PAGE AN INVITATION'S LINK OPENS: /set-password#token=... The person sets their own password and
// is signed in to nothing; they then sign in on the sign-in page as anyone does. The token rides in the address's
// fragment, which a browser never sends to a server, so no access log holds it; the page reads it once and takes it
// out of the address (and the browser's history) at once, and sends it only in the body of its one call (POST
// /api/v1/auth/set-password, agentic_core/auth/invite.py). The server says a used, expired or unknown link in one
// sentence that does not say which. The page is public: the sign-in redirect leaves it alone (lib/auth.ts).
export const MIN_LENGTH = 12;   // agentic_core/auth/set_password.py's MIN_LENGTH: the server checks it too

const TOKEN = /^#token=([A-Za-z0-9_-]{32,256})$/;

export const SetPassword: React.FC = () => {
  const loc = useLocation();
  const nav = useNavigate();
  //  null while the address is read; '' when it holds no link
  const [token, setToken] = useState<string | null>(null);
  const [password, setPassword] = useState('');
  const [again, setAgain] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [setFor, setSetFor] = useState('');

  useEffect(() => {
    if (loc.hash) {
      const m = TOKEN.exec(loc.hash);
      setToken(m ? m[1] : '');
      nav(`${loc.pathname}${loc.search}`, { replace: true });   // the token leaves the address bar and the history
    } else {
      setToken(t => t ?? '');
    }
  }, [loc.hash]);   // eslint-disable-line react-hooks/exhaustive-deps

  const send = async () => {
    setError('');
    if (password.length < MIN_LENGTH) { setError(`The password is shorter than ${MIN_LENGTH} characters.`); return; }
    if (again !== password) { setError('The two passwords differ.'); return; }
    setBusy(true);
    try {
      const d = await apiJson<{ username?: string }>('/api/v1/auth/set-password', {
        method: 'POST', body: { token, password, password_again: again },
      });
      setSetFor(d?.username || 'your email address');
      setToken('');
      setPassword(''); setAgain('');
    } catch (e) {
      //  the server's own sentence: for a link that cannot be used, the same one whatever the reason
      setError(e instanceof ApiError ? e.detail : errorMessage(e));
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="max-w-lg mx-auto space-y-8 pb-24 pt-10">
      <header>
        <p className="text-[10px] font-black uppercase tracking-[0.3em] text-highlight mb-2">Workstation IDBO · Access</p>
        <h1 className="text-4xl font-black tracking-tight text-white uppercase italic">Set your password</h1>
      </header>

      {setFor ? (
        <Card className="p-6 space-y-3" data-testid="password-set">
          <p role="status" className="text-sm text-white font-bold">
            Your password is set. Sign in with {setFor} and your new password.
          </p>
          <p className="text-[11px] text-slate-400">This page signed you in to nothing, and the link no longer works.</p>
          <Link to="/login" className="text-xs text-highlight font-bold underline">Go to the sign-in page</Link>
        </Card>
      ) : token === null ? (
        <p className="text-[11px] text-slate-400">Reading the link…</p>
      ) : token === '' ? (
        <Card className="p-6" data-testid="no-link">
          <p role="status" className="text-sm text-amber-300 font-bold">
            This address holds no set-password link. Open the link from the message you were sent, whole, or ask the
            person who sent it for a new one.
          </p>
        </Card>
      ) : (
        <Card className="p-6 space-y-4">
          <p className="text-[11px] text-slate-400 leading-relaxed">
            Choose a password of at least {MIN_LENGTH} characters and type it twice. The link works once: once your
            password is set, you sign in on the sign-in page.
          </p>
          <input value={password} onChange={e => setPassword(e.target.value)} placeholder="New password" type="password"
            autoComplete="new-password" aria-label="New password"
            className="w-full bg-slate-900 border border-slate-800 rounded-xl p-3 text-sm text-white placeholder:text-slate-600" />
          <input value={again} onChange={e => setAgain(e.target.value)} placeholder="The same password again" type="password"
            autoComplete="new-password" aria-label="The same password again" onKeyDown={e => e.key === 'Enter' && send()}
            className="w-full bg-slate-900 border border-slate-800 rounded-xl p-3 text-sm text-white placeholder:text-slate-600" />
          <div className="flex items-center gap-3">
            <Button onClick={send} disabled={busy || !password || !again}
              className="flex items-center gap-2 bg-highlight text-sovereign text-sm">
              {busy ? <Loader2 size={15} className="animate-spin" /> : <KeyRound size={15} />} Set my password
            </Button>
          </div>
          {error && <p role="alert" data-testid="set-password-error" className="text-vital text-xs font-bold">{error}</p>}
        </Card>
      )}
    </div>
  );
};
