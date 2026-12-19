// W1900 (P6.2 clause 1) - THE QURAN PLATFORM'S ADMIN CONSOLE: every account with its role, review kind, whether it is
// suspended and whether a second factor guards it (never a secret or a hash); a role change, a reversible suspension
// and a learner's second factor's reset, each under the administrator's name; the platform's settings (a fixed list of
// keys); and the audit history of every administrator's act, newest first (agentic_core/api/qep_admin.py). The server
// decides who may read and act: only the administrator; a reviewer's account (which reads only its own) and every
// other account are refused the reads, and the page says the route's reason and offers no act. A suspension removes nothing: the page
// asks once before it suspends and says what the route answered. With sign-in off the page says so.
import React, { useCallback, useEffect, useState } from 'react';
import { apiJson, errorMessage } from '../../lib/api';
import { ModerationQueue, PlatformCounts } from '../../components/qep/ModerationQueue';   // G48 (W1902, W1910)
import { IdentityRecords } from '../../components/qep/IdentityRecords';                 // G48 (rides FU-2860)

type Account = {
  username: string; role: string; review_kind: string | null; review_mode: string | null;
  suspended: boolean; suspended_at: string | null; suspended_by: string | null; access_revoked: boolean;
  second_factor_enrolled: boolean | null; second_factor_required: boolean; created_at?: string;
};
type Accounts = { auth_enabled: boolean; may_act: boolean; said: string; accounts: Account[]; assignable_roles?: string[] };
type Act = { at: string; by: string; on: string; act: string; before: unknown; after: unknown };
type Setting = { key: string; value: string | null; says: string; kind: string; choices?: string[]; max?: number };

const said = (x: unknown) => (x === null || x === undefined ? '-' : JSON.stringify(x));

export const AdminConsole: React.FC = () => {
  const [data, setData] = useState<Accounts | null>(null);
  const [acts, setActs] = useState<Act[]>([]);
  const [settings, setSettings] = useState<Setting[]>([]);
  const [readError, setReadError] = useState('');
  const [asking, setAsking] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<{ done: boolean; text: string } | null>(null);
  const [draft, setDraft] = useState<Record<string, string>>({});

  const read = useCallback(() => {
    Promise.all([
      apiJson<Accounts>('/api/v1/qep/admin/accounts'),
      apiJson<{ actions: Act[] }>('/api/v1/qep/admin/actions'),
      apiJson<{ settings: Setting[] }>('/api/v1/qep/admin/settings'),
    ]).then(([a, h, s]) => { setData(a); setActs(h.actions || []); setSettings(s.settings || []); setReadError(''); })
      .catch(e => { setData(null); setReadError(errorMessage(e)); });
  }, []);
  useEffect(() => { read(); }, [read]);

  const act = async (path: string, body: unknown, done: string) => {
    setAsking(null); setBusy(true);
    try {
      await apiJson(path, { method: 'POST', body });
      setResult({ done: true, text: done });
      read();
    } catch (e) {
      setResult({ done: false, text: `Not done: ${errorMessage(e)}` });
    }
    setBusy(false);
  };
  const acct = (name: string, what: string) => `/api/v1/qep/admin/accounts/${encodeURIComponent(name)}/${what}`;

  if (readError) {
    return (
      <div className="space-y-6 pb-24">
        <h1 className="text-3xl font-black text-white tracking-tighter">Admin console</h1>
        <p data-testid="console-read-failed" className="text-sm text-amber-400 break-words">The console could not be read: {readError}</p>
      </div>
    );
  }
  if (data === null) return <p className="text-sm text-slate-500">Reading the console…</p>;
  if (!data.auth_enabled) {
    return (
      <div className="space-y-6 pb-24">
        <h1 className="text-3xl font-black text-white tracking-tighter">Admin console</h1>
        <p data-testid="console-sign-in-off" className="text-sm text-amber-300">{data.said}</p>
      </div>
    );
  }
  const may = data.may_act;
  return (
    <div className="space-y-8 pb-24">
      <header className="space-y-2">
        <h1 className="text-3xl font-black text-white tracking-tighter">Admin console</h1>
        <p data-testid="console-said" className="text-xs text-slate-500 font-semibold">{data.said}</p>
      </header>
      {result && (
        <p data-testid="console-result" className={`text-xs break-words ${result.done ? 'text-emerald-400' : 'text-amber-400'}`}>{result.text}</p>
      )}

      <section className="space-y-3">
        <h2 className="text-sm font-black text-white uppercase tracking-wide">Accounts and roles</h2>
        <ul className="space-y-3">
          {data.accounts.map(a => (
            <li key={a.username} data-testid={`console-account-${a.username}`} className="rounded-xl border border-slate-800 p-4 space-y-2">
              <p className="text-sm font-black text-white break-words">{a.username}</p>
              <p className="text-xs text-slate-400">
                Role {a.role}{a.review_kind ? `; review account (${a.review_kind} ${a.review_mode ?? ''})` : ''};{' '}
                {a.suspended ? `suspended ${a.suspended_at ?? ''} by ${a.suspended_by ?? '-'}` : a.access_revoked ? 'access revoked' : 'can sign in'};{' '}
                second factor {a.second_factor_enrolled === null ? 'not read' : a.second_factor_enrolled ? 'enrolled' : 'not enrolled'}
                {a.second_factor_required ? ' (required)' : ''}
              </p>
              {may && a.role !== 'admin' && (
                <div data-testid="console-acts" className="flex flex-wrap gap-3 items-center">
                  {!a.review_kind && (
                    <select aria-label={`Role of ${a.username}`} value={a.role} disabled={busy}
                      onChange={e => act(acct(a.username, 'role'), { role: e.target.value }, `${a.username}'s role is now ${e.target.value}.`)}
                      className="bg-slate-900 border border-slate-800 rounded-lg p-1.5 text-xs text-white">
                      {(data.assignable_roles ?? []).includes(a.role) ? null : <option value={a.role}>{a.role}</option>}
                      {(data.assignable_roles ?? []).map(r => <option key={r} value={r}>{r}</option>)}
                    </select>
                  )}
                  {a.suspended ? (
                    <button type="button" disabled={busy} onClick={() => act(acct(a.username, 'unsuspend'), undefined, `${a.username}'s suspension is lifted: it signs in again.`)}
                      className="text-[10px] font-black uppercase tracking-[0.2em] text-emerald-400">Lift the suspension</button>
                  ) : asking === `suspend:${a.username}` ? (
                    <span data-testid="suspend-ask" className="flex gap-3 items-center">
                      <span className="text-xs text-slate-300">Suspend {a.username}? Every sign-in ends; nothing is removed; you can lift it.</span>
                      <button type="button" onClick={() => act(acct(a.username, 'suspend'), undefined, `${a.username} is suspended under your name. Nothing was removed.`)}
                        className="text-[10px] font-black uppercase tracking-[0.2em] text-vital">Yes, suspend</button>
                      <button type="button" onClick={() => setAsking(null)} className="text-[10px] font-black uppercase tracking-[0.2em] text-slate-400">Keep</button>
                    </span>
                  ) : (
                    <button type="button" disabled={busy} onClick={() => setAsking(`suspend:${a.username}`)}
                      className="text-[10px] font-black uppercase tracking-[0.2em] text-vital">Suspend</button>
                  )}
                  {a.second_factor_enrolled && (asking === `reset:${a.username}` ? (
                    <span className="flex gap-3 items-center">
                      <span className="text-xs text-slate-300">Reset {a.username}'s second factor? Every sign-in ends.</span>
                      <button type="button" onClick={() => act(acct(a.username, 'second-factor/reset'), undefined, `${a.username}'s second factor is reset.`)}
                        className="text-[10px] font-black uppercase tracking-[0.2em] text-vital">Yes, reset</button>
                      <button type="button" onClick={() => setAsking(null)} className="text-[10px] font-black uppercase tracking-[0.2em] text-slate-400">Keep</button>
                    </span>
                  ) : (
                    <button type="button" disabled={busy} onClick={() => setAsking(`reset:${a.username}`)}
                      className="text-[10px] font-black uppercase tracking-[0.2em] text-slate-400">Reset second factor</button>
                  ))}
                </div>
              )}
            </li>
          ))}
        </ul>
      </section>

      <section className="space-y-3">
        <h2 className="text-sm font-black text-white uppercase tracking-wide">Platform settings</h2>
        <ul className="space-y-2">
          {settings.map(s => (
            <li key={s.key} data-testid={`console-setting-${s.key}`} className="text-xs text-slate-400 space-y-1">
              <p><span className="text-white font-bold">{s.key}</span>: {s.value ?? 'not set'} ({s.says})</p>
              {may && (
                <span className="flex gap-2 items-center">
                  {s.kind === 'choice' ? (
                    <select aria-label={`New value for ${s.key}`} value={draft[s.key] ?? s.value ?? ''} onChange={e => setDraft({ ...draft, [s.key]: e.target.value })}
                      className="bg-slate-900 border border-slate-800 rounded-lg p-1.5 text-xs text-white">
                      <option value="">choose</option>
                      {(s.choices ?? []).map(c => <option key={c} value={c}>{c}</option>)}
                    </select>
                  ) : (
                    <input aria-label={`New value for ${s.key}`} value={draft[s.key] ?? ''} maxLength={s.max}
                      onChange={e => setDraft({ ...draft, [s.key]: e.target.value })}
                      className="bg-slate-900 border border-slate-800 rounded-lg p-1.5 text-xs text-white" />
                  )}
                  <button type="button" disabled={busy || !(draft[s.key] ?? '').trim()}
                    onClick={() => act('/api/v1/qep/admin/settings', { key: s.key, value: draft[s.key] }, `${s.key} is changed.`)}
                    className="text-[10px] font-black uppercase tracking-[0.2em] text-sky-300">Save</button>
                </span>
              )}
            </li>
          ))}
        </ul>
      </section>

      <ModerationQueue />
      <PlatformCounts />
      <IdentityRecords />

      <section className="space-y-3">
        <h2 className="text-sm font-black text-white uppercase tracking-wide">Audit history</h2>
        {acts.length === 0 ? (
          <p data-testid="console-history-none" className="text-xs text-slate-500">No administrator's act is recorded yet.</p>
        ) : (
          <ul data-testid="console-history" className="space-y-1">
            {acts.map((x, i) => (
              <li key={`${x.at}-${i}`} className="text-xs text-slate-400 break-words">
                {x.at}: {x.by} - {x.act} - {x.on} ({said(x.before)} to {said(x.after)})
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  );
};

export default AdminConsole;
