// G58 (FU-2862; P6.1 clause 2) - THE PAGE THE OUTSIDE PROVIDER SENDS THE BROWSER BACK TO. It reads the code and the
// state from its own address and asks the server's callback (GET /api/v1/auth/outside/callback; the state's cookie and,
// for a link, the account's own bearer ride with it), which verifies everything before anyone is signed in. A sign-in's
// answer is the same pair the password sign-in hands out, kept the same way (setToken, setRefreshToken), and the page
// goes back to the path the sign-in started from (returnPath: only ever a path on this site). A link's answer is said.
// Anything refused is said in the server's own words, and nothing is kept. Held (hold H10): with the switch off the
// server answers 423 and the page says so.
import React, { useEffect, useRef, useState } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { apiJson, errorMessage } from '../lib/api';
import { returnPath, setRefreshToken, setToken } from '../lib/auth';

type Answer = { access_token?: string; refresh_token?: string; return_to?: string; linked?: boolean; said?: string;
  second_factor_needed?: boolean; detail?: string };

export const OutsideSignInCallback: React.FC = () => {
  const [sp] = useSearchParams();
  const nav = useNavigate();
  const [said, setSaid] = useState('Finishing the sign-in...');
  const [failed, setFailed] = useState(false);
  const asked = useRef(false);
  useEffect(() => {
    if (asked.current) return;          // the code and the state are single-use: asked once
    asked.current = true;
    const q = new URLSearchParams({ code: sp.get('code') ?? '', state: sp.get('state') ?? '' });
    apiJson<Answer>(`/api/v1/auth/outside/callback?${q.toString()}`).then(d => {
      if (d.access_token && d.refresh_token) {
        setToken(d.access_token);
        setRefreshToken(d.refresh_token);
        nav(returnPath(d.return_to ?? '/'));
        return;
      }
      if (d.second_factor_needed) {
        setSaid('This account asks for its second factor: sign in with your name and password, then your code.');
        return;
      }
      setSaid(d.said ?? (d.linked ? 'Your account is linked.' : 'Nothing was done.'));
    }, e => { setFailed(true); setSaid(errorMessage(e)); });
  }, [sp, nav]);
  return (
    <div className="max-w-lg mx-auto pt-10 space-y-3">
      <h1 className="text-2xl font-black text-ink">Outside sign-in</h1>
      <p role={failed ? 'alert' : 'status'} data-testid="outside-callback-said"
        className={failed ? 'text-sm text-danger' : 'text-sm text-ink-secondary'}>{said}</p>
      <a href="/login" className="text-xs text-accent underline">Back to the sign-in page</a>
    </div>
  );
};

export default OutsideSignInCallback;
