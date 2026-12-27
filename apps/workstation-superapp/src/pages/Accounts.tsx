// W1672 - the administrator's accounts page: every account with its role and whether its access is revoked, and
// "Revoke access" for each that is not an administrator's. Revoking is one step on the server (POST
// /api/v1/auth/users/{name}/revoke): sign-in is refused from then on, every sign-in token and API key the account held
// is refused from its next request, and the account and its records are kept. The page asks once before it revokes,
// and says what the route answered. Anyone but an administrator is refused the list by the route, and the page says
// the route's reason.
import React, { useCallback, useEffect, useState } from 'react';
import { apiJson, errorMessage } from '../lib/api';

type Account = {
  username: string; role: string; created_at?: string; api_keys_count?: number;
  access_revoked?: boolean; revoked_at?: string | null;
  name_reserved?: string;   // W1706 - the route's sentence, on an account under a name no account may hold
  name_shared?: string;   // G186 - the route's sentence, on two accounts whose names are one file on a Windows disk
  tester_role?: string | null; synthetic?: boolean;   // W1673 - none, and false, for a person in no tester role
};
//  W1673 - a synthetic AI tester's account is labelled in agentic_core/auth/testers.py's AI_SIMULATED_LABEL, word for
//  word (test_w1673 compares the two); a tester role names what the account tests and grants nothing
export const AI_SIMULATED_LABEL = "AI-simulated: made up by an AI tester for a test, and not a real person's evidence.";
type Revoked = { revoked_at: string | null; already_revoked: boolean; sign_ins_ended: number; api_keys_revoked: number };

export const Accounts: React.FC = () => {
  const [accounts, setAccounts] = useState<Account[] | null>(null);
  const [readError, setReadError] = useState('');
  const [asking, setAsking] = useState<string | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [said, setSaid] = useState<Record<string, { done: boolean; text: string }>>({});

  const read = useCallback(() => {
    apiJson<{ users: Account[] }>('/api/v1/auth/users')
      .then(d => { setAccounts(d.users); setReadError(''); })
      .catch(e => { setAccounts(null); setReadError(errorMessage(e)); });
  }, []);
  useEffect(() => { read(); }, [read]);

  const revoke = async (name: string) => {
    setAsking(null);
    setBusy(name);
    try {
      const r = await apiJson<Revoked>(`/api/v1/auth/users/${encodeURIComponent(name)}/revoke`, { method: 'POST' });
      setSaid(s => ({ ...s, [name]: { done: true, text: r.already_revoked
        ? `Already revoked (${r.revoked_at ?? 'when not recorded'}): nothing was changed.`
        : `Revoked: ${name} can no longer sign in; ${r.sign_ins_ended} sign-in(s) ended and ${r.api_keys_revoked} API key(s) revoked. The account and its records are kept.` } }));
      read();
    } catch (e) {
      setSaid(s => ({ ...s, [name]: { done: false, text: `Not revoked: ${errorMessage(e)}` } }));
    } finally {
      setBusy(null);
    }
  };

  return (
    <div className="space-y-6 pb-24">
      <header>
        <h1 className="text-3xl font-black text-ink tracking-tighter">Accounts</h1>
        <p className="text-xs text-ink-muted font-semibold">
          Every account and its role. Revoking access ends it in one step: the account can no longer sign in, and
          every sign-in and key it held is refused. The account and its records are kept.
        </p>
        {/* W1900 - the Quran platform's admin console: roles, a reversible suspension, settings, the audit history */}
        <a href="/admin-console" data-testid="accounts-admin-console" className="text-xs font-black uppercase tracking-[0.2em] text-info">
          Open the admin console
        </a>
      </header>
      {readError ? (
        <p data-testid="accounts-read-failed" className="text-sm text-warn break-words">
          The accounts could not be read: {readError}
        </p>
      ) : accounts === null ? (
        <p className="text-sm text-ink-muted">Reading the accounts…</p>
      ) : (
        <ul className="space-y-3">
          {accounts.map(a => (
            <li key={a.username} data-testid={`account-${a.username}`} className="rounded-xl border border-subtle p-4 space-y-2">
              <p className="text-sm font-black text-ink break-words">{a.username}</p>
              <p className="text-xs text-ink-muted">
                Role {a.role}; made {a.created_at || 'when not recorded'}; {a.api_keys_count ?? 0} API key(s);{' '}
                {a.access_revoked ? `access revoked ${a.revoked_at || '(when not recorded)'}` : 'can sign in'}
              </p>
              {a.tester_role && (
                <p data-testid="account-tester-role" className="text-xs text-info">Tester role {a.tester_role}</p>
              )}
              {a.synthetic && (
                <p data-testid="account-ai-simulated" className="text-xs text-warn break-words">{AI_SIMULATED_LABEL}</p>
              )}
              {a.name_reserved && (
                <p data-testid="account-name-reserved" className="text-xs text-warn break-words">{a.name_reserved}</p>
              )}
              {a.name_shared && (
                <p data-testid="account-name-shared" className="text-xs text-warn break-words">{a.name_shared}</p>
              )}
              {a.role !== 'admin' && !a.access_revoked && asking !== a.username && (
                <button type="button" disabled={busy === a.username} onClick={() => setAsking(a.username)}
                  className="text-xs font-black uppercase tracking-[0.2em] text-danger">
                  Revoke access
                </button>
              )}
              {asking === a.username && (
                <div data-testid="revoke-ask" className="space-y-2">
                  <p className="text-xs text-ink-secondary">
                    Revoke {a.username}'s access? They can no longer sign in, and every sign-in and key they hold is
                    refused. Their account and records are kept.
                  </p>
                  <div className="flex gap-3">
                    <button type="button" onClick={() => revoke(a.username)}
                      className="text-xs font-black uppercase tracking-[0.2em] text-danger">Yes, revoke access</button>
                    <button type="button" onClick={() => setAsking(null)}
                      className="text-xs font-black uppercase tracking-[0.2em] text-ink-muted">Keep access</button>
                  </div>
                </div>
              )}
              {said[a.username] && (
                <p data-testid="revoke-said" className={`text-xs break-words ${said[a.username].done ? 'text-ok' : 'text-warn'}`}>
                  {said[a.username].text}
                </p>
              )}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
};
