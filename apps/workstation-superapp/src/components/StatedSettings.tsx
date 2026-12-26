// G47 (W1903, P6.2 clause 4; hold H57) - SETTINGS FROM WHAT YOU STATE, in Settings. The adult chooses an age band, a
// role, a skill and how they like to learn, each from the server's fixed lists; the server works out five settings from
// those four answers alone (POST /api/v1/settings/stated/adapt keeps nothing and reads nothing else: no activity, device,
// voice or history, X6) and says which answer each came from; "Use these settings" puts them into this page's
// preferences, saved by Save preferences like every other one, and each can be changed by hand after. Theme sets the
// appearance and high contrast, density the text size, navigation the guided affordances; pacing is kept as the
// person's stated choice (the lesson player reads it). G143: layout is worked out again and read by the shell (simple starts
// with the dock folded, lib/layoutMemory.ts). Held: with the hold closed (403) nothing is drawn.
import React, { useEffect, useState } from 'react';
import { HoldMark } from './HoldMark';   // G81 - this section names its hold
import { apiJson, errorMessage } from '../lib/api';
import type { UserPrefs } from '../lib/userPrefs';

type Options = { options: Record<string, string[]>; said: string };
type Worked = { settings: Record<string, { value: string; from: string }>; said: string };
const FIELDS: { key: 'age_band' | 'role' | 'skill' | 'preference'; label: string }[] = [
  { key: 'age_band', label: 'Your age band' }, { key: 'role', label: 'Your role' },
  { key: 'skill', label: 'Your experience' }, { key: 'preference', label: 'How you like to learn' },
];

export function prefsFrom(w: Worked['settings']): Partial<UserPrefs> {
  return {
    appearance: 'light', highContrast: w.theme?.value === 'high contrast',
    fontScale: w.density?.value === 'large' ? 'large' : 'standard',
    guidedMode: w.navigation?.value !== 'open',
    pacing: w.pacing?.value === 'unhurried' ? 'unhurried' : 'standard',
    layout: w.layout?.value === 'simple' ? 'simple' : 'standard',
  };
}

export const StatedSettings: React.FC<{ prefs: UserPrefs; update: (patch: Partial<UserPrefs>) => void }> = ({ prefs, update }) => {
  const [opts, setOpts] = useState<Options | null>(null);
  const [worked, setWorked] = useState<Worked | null>(null);
  const [said, setSaid] = useState('');
  const stated = prefs.stated ?? { age_band: '', role: '', skill: '', preference: '' };
  useEffect(() => {
    apiJson<Options>('/api/v1/settings/stated/options')
      .then(o => setOpts(o && o.options ? o : null)).catch(() => setOpts(null));
  }, []);
  if (!opts) return null;
  const all = FIELDS.every(f => stated[f.key]);
  const work = async () => {
    try { setWorked(await apiJson<Worked>('/api/v1/settings/stated/adapt', { method: 'POST', body: stated })); setSaid(''); }
    catch (e) { setWorked(null); setSaid(errorMessage(e)); }
  };
  return (
    <div data-testid="stated-settings" className="pt-2 border-t border-slate-800/60 space-y-2">
      <HoldMark id="H57" />
      <p className="text-xs font-semibold text-ink-muted">Settings from what you state</p>
      <div className="grid grid-cols-1 @[480px]:grid-cols-2 gap-2">
        {FIELDS.map(f => (
          <label key={f.key} className="text-xs text-ink-secondary">{f.label}
            <select data-testid={`stated-${f.key}`} value={stated[f.key]}
              onChange={e => { setWorked(null); update({ stated: { ...stated, [f.key]: e.target.value } }); }}
              className="block w-full mt-1 text-xs bg-surface border border-subtle rounded-lg text-ink-secondary px-2 py-1.5">
              <option value="">Choose</option>
              {(opts.options[f.key] ?? []).map(o => <option key={o} value={o}>{o}</option>)}
            </select>
          </label>
        ))}
      </div>
      <button type="button" data-testid="stated-work" disabled={!all} onClick={() => void work()}
        className="text-xs font-black uppercase px-2 py-1 rounded border border-accent/40 text-accent">Work out my settings</button>
      {worked && (
        <div data-testid="stated-worked" className="space-y-1">
          {Object.entries(worked.settings).map(([k, v]) => (
            <p key={k} className="text-xs text-ink-secondary"><span className="font-bold">{k}: {v.value}</span> (from {v.from})</p>
          ))}
          <button type="button" data-testid="stated-use" onClick={() => update(prefsFrom(worked.settings))}
            className="text-xs font-black uppercase px-2 py-1 rounded border border-accent/40 text-accent">Use these settings</button>
        </div>
      )}
      <p data-testid="stated-said" className="text-xs text-ink-muted">{opts.said}</p>
      {said && <p role="alert" className="text-xs text-ink-muted">{said}</p>}
    </div>
  );
};

export default StatedSettings;
