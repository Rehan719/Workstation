// W2205 (merged round R04; P9.5 clauses 3-4) - THE PERSON'S OWN NOTICE SETTINGS: one switch per kind (every kind is off
// until the person switches it on), a quiet period, and a daily digest. Read from and written to
// /api/v1/notifications/preferences, the caller's own only. Drawn only for a signed-in session: with sign-in off, or while
// the session is not known, nothing is asked and nothing is drawn (the routes keep nothing then). A refusal (the hold,
// 423) is said in the server's own words. Notices are shown in the platform only; nothing is sent outside it.
import React, { useEffect, useState } from 'react';
import { apiJson, errorMessage } from '../lib/api';
import { useIdentity } from '../lib/useIdentity';

//  G58 (FU-2711) - `fixed`: a kind that is always on and cannot be turned off (a customer's emergency-access notice)
export interface KindPref { on: boolean; label: string; template: string; asks_ack: boolean; default: string; fixed?: boolean }
export interface Preferences {
  kinds: Record<string, KindPref>;
  quiet: { from: string; to: string; timezone: string } | null;
  digest: { on: boolean; time: string | null; kinds: string[]; timezone?: string };
  in_app_only?: string;
}

const URL = '/api/v1/notifications/preferences';
const head = 'text-sm font-black text-ink uppercase tracking-wide';
const small = 'text-xs text-ink-muted leading-relaxed';
const field = 'bg-surface border border-subtle rounded-lg px-2 py-1 text-xs text-ink';

export const NotificationPreferencesForm: React.FC = () => {
  const [prefs, setPrefs] = useState<Preferences | null>(null);
  const [said, setSaid] = useState('');
  const [quiet, setQuiet] = useState({ from: '22:00', to: '07:00', timezone: 'Europe/London' });
  const [digestTime, setDigestTime] = useState('08:00');

  useEffect(() => {
    apiJson<Preferences>(URL).then(p => {
      setPrefs(p);
      if (p.quiet) setQuiet(p.quiet);
      if (p.digest?.time) setDigestTime(p.digest.time);
    }).catch(e => setSaid(errorMessage(e)));
  }, []);

  const send = (body: Record<string, unknown>) => {
    setSaid('');
    apiJson<Preferences>(URL, { method: 'PUT', body }).then(p => { setPrefs(p); setSaid('Saved.'); })
      .catch(e => setSaid(errorMessage(e)));
  };

  if (!prefs) return said ? <p role="status" className={small}>{said}</p> : null;
  const kinds = Object.entries(prefs.kinds);
  const digestKinds = new Set(prefs.digest?.kinds || []);
  return (
    <section aria-labelledby="notice-settings" className="space-y-4">
      <h3 id="notice-settings" className={head}>Notices</h3>
      <p className={small}>
        Every kind of notice is off until you switch it on{kinds.some(([, k]) => k.fixed) ? ', except one that is always on and cannot be turned off' : ''}. {prefs.in_app_only}
      </p>
      <fieldset className="space-y-2">
        <legend className="text-xs font-semibold text-highlight">Kinds</legend>
        {kinds.map(([id, k]) => (
          <div key={id} className="flex items-start gap-2 text-xs text-ink-secondary">
            <label className="flex items-start gap-2">
              <input type="checkbox" checked={k.on || !!k.fixed} disabled={!!k.fixed}
                onChange={e => send({ kinds: { [id]: e.target.checked } })}
                aria-describedby={`kind-${id}`} data-testid={`notice-kind-${id}`} />
              <span>
                <span className="font-bold">{k.label}</span>
                {k.fixed && <span data-testid={`notice-fixed-${id}`} className="ml-1 text-xs text-ink-muted">(always on: it cannot be turned off)</span>}
                <span id={`kind-${id}`} className="block text-xs text-ink-muted">{k.template}</span>
              </span>
            </label>
            <label className="ml-auto flex items-center gap-1 text-xs text-ink-muted">
              <input type="checkbox" checked={digestKinds.has(id)} aria-label={`${k.label}: in the daily digest`}
                onChange={e => {
                  const next = new Set(digestKinds);
                  if (e.target.checked) next.add(id); else next.delete(id);
                  send({ digest: { on: !!prefs.digest?.on, time: prefs.digest?.time || digestTime, kinds: [...next],
                    timezone: quiet.timezone } });
                }} />
              digest
            </label>
          </div>
        ))}
      </fieldset>
      <fieldset className="space-y-2">
        <legend className="text-xs font-semibold text-highlight">Quiet period</legend>
        <p className={small}>
          {prefs.quiet ? `Notices made from ${prefs.quiet.from} to ${prefs.quiet.to} (${prefs.quiet.timezone}) are held until ${prefs.quiet.to}.`
            : 'No quiet period is set.'}
        </p>
        <div className="flex flex-wrap items-center gap-2">
          <label className="text-xs text-ink-secondary">From <input className={field} value={quiet.from} aria-label="Quiet from (HH:MM)"
            onChange={e => setQuiet({ ...quiet, from: e.target.value })} /></label>
          <label className="text-xs text-ink-secondary">to <input className={field} value={quiet.to} aria-label="Quiet to (HH:MM)"
            onChange={e => setQuiet({ ...quiet, to: e.target.value })} /></label>
          <label className="text-xs text-ink-secondary">time zone <input className={field} value={quiet.timezone} aria-label="Time zone"
            onChange={e => setQuiet({ ...quiet, timezone: e.target.value })} /></label>
          <button type="button" className="text-xs font-bold text-accent underline" onClick={() => send({ quiet })}>
            Set quiet period
          </button>
          {prefs.quiet && (
            <button type="button" className="text-xs font-bold text-ink-muted underline"
              onClick={() => send({ clear_quiet: true })}>Clear quiet period</button>
          )}
        </div>
      </fieldset>
      <fieldset className="space-y-2">
        <legend className="text-xs font-semibold text-highlight">Daily digest</legend>
        <div className="flex flex-wrap items-center gap-2">
          <label className="flex items-center gap-1 text-xs text-ink-secondary">
            <input type="checkbox" checked={!!prefs.digest?.on}
              onChange={e => send({ digest: { on: e.target.checked, time: digestTime, kinds: [...digestKinds],
                timezone: quiet.timezone } })} />
            Gather the kinds marked "digest" into one notice a day, at
          </label>
          <input className={field} value={digestTime} aria-label="Digest time (HH:MM)"
            onChange={e => setDigestTime(e.target.value)} />
        </div>
      </fieldset>
      <p role="status" aria-live="polite" className={small}>{said}</p>
    </section>
  );
};

/** The Settings section: drawn only for a signed-in session. */
export const NotificationPreferences: React.FC = () => {
  const identity = useIdentity();
  if (identity?.mode !== 'authenticated') return null;
  return (
    <div className="rounded-xl border border-subtle bg-overlay p-8">
      <NotificationPreferencesForm />
    </div>
  );
};

export default NotificationPreferences;
