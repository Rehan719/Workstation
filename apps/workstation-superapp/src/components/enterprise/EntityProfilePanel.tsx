// W1803 (P5.9 clause 1, the Owner's ruling of 2026-10-12) - AN ENTITY'S FINANCIAL PROFILE, on its page. GET
// /api/v1/economy/{vsb_id}/profile gives each field (legal form, jurisdiction, accounting period, registrations, a
// declared note) as the Owner declared it, said "declared by the Owner, not verified" with its date, or "not declared";
// the status, registered or simulated, read from the roster when it was read (or "not known", with the reason); and the
// template that binds the waterfall, said as a template and never as a legal registration. PUT declares a field, or
// takes one back. Every sentence and refusal drawn is the server's; a failed read is said and never drawn as empty.
import React, { useEffect, useRef, useState } from 'react';
import { apiJson, errorMessage } from '../../lib/api';

export interface ProfileField { value: string | null; said: string; declared_at?: string | null; declared_by?: string | null }
export interface Profile {
  vsb_id: string;
  fields: Record<string, ProfileField>;
  status: { status: string; basis: string };
  economic_form: { entity_type: string | null; said: string; read_from: string | null; not_recorded?: string;
    no_company_formed: string };
  not_held: string;
  basis: string;
}

const NAMES: Record<string, string> = {
  legal_form: 'Legal form', jurisdiction: 'Jurisdiction', accounting_period: 'Accounting period',
  registrations: 'Registrations', declared_note: 'A declared note',
};

export const EntityProfilePanel: React.FC<{ vsbId: string }> = ({ vsbId }) => {
  const [profile, setProfile] = useState<Profile | null>(null);
  const [readError, setReadError] = useState('');
  const [field, setField] = useState('legal_form');
  const [value, setValue] = useState('');
  const [refused, setRefused] = useState('');
  const url = `/api/v1/economy/${encodeURIComponent(vsbId)}/profile`;
  const urlRef = useRef(url);
  urlRef.current = url;

  const read = async (issuedFor: string) => {
    try {
      const p = await apiJson<Profile>(issuedFor);
      if (issuedFor !== urlRef.current) return;
      setProfile(p); setReadError('');
    } catch (e) {
      if (issuedFor !== urlRef.current) return;
      setProfile(null); setReadError(errorMessage(e));
    }
  };

  useEffect(() => {
    setProfile(null); setReadError(''); setRefused(''); setValue('');
    read(url);
  }, [url]);

  const declare = async () => {
    const issuedFor = url;
    setRefused('');
    try {
      const p = await apiJson<Profile>(issuedFor, { method: 'PUT', body: { [field]: value.trim() ? value : null } });
      if (issuedFor !== urlRef.current) return;
      setProfile(p); setValue('');
    } catch (e) {
      if (issuedFor !== urlRef.current) return;
      setRefused(errorMessage(e));
    }
  };

  const input = 'bg-slate-950 border border-slate-800 rounded-lg p-2 text-xs text-white';
  return (
    <div data-testid="entity-profile" className="space-y-3">
      <h4 className="text-[10px] font-black uppercase tracking-widest text-highlight">Financial profile</h4>
      {readError ? (
        <p data-testid="entity-profile-unread" role="alert" className="text-[11px] font-bold text-amber-400">
          Could not read this entity's profile — {readError}
        </p>
      ) : !profile ? (
        <p className="text-[10px] text-slate-600">Reading this entity's profile…</p>
      ) : (
        <>
          <p data-testid="entity-profile-status" className="text-[11px] text-slate-300">
            Status: <span className="font-bold text-white">{profile.status.status}</span> — {profile.status.basis}.
          </p>
          <p data-testid="entity-profile-form" className="text-[11px] text-slate-300">
            {profile.economic_form.entity_type ?? profile.economic_form.not_recorded}: {profile.economic_form.said}.
            {' '}{profile.economic_form.no_company_formed}
          </p>
          <ul className="space-y-1">
            {Object.entries(profile.fields).map(([k, f]) => (
              <li key={k} data-testid={`entity-profile-field-${k}`} className="text-[11px] text-slate-300">
                <span className="font-bold text-white">{NAMES[k] ?? k}:</span>{' '}
                {f.value ? <>{f.value} — {f.said}{f.declared_at ? `, ${f.declared_at}` : ''}</> : f.said}
              </li>
            ))}
          </ul>
          <p data-testid="entity-profile-not-held" className="text-[10px] text-slate-500">{profile.not_held}</p>
          <div className="flex flex-wrap gap-2 items-end">
            <label className="text-[10px] text-slate-400">Field
              <select aria-label="Field to declare" data-testid="entity-profile-field" value={field}
                onChange={e => setField(e.target.value)} className={`block mt-1 ${input}`}>
                {Object.keys(profile.fields).map(k => <option key={k} value={k}>{NAMES[k] ?? k}</option>)}
              </select>
            </label>
            <label className="text-[10px] text-slate-400 flex-1">As you declare it (empty takes it back)
              <input aria-label="As you declare it" data-testid="entity-profile-value" value={value}
                onChange={e => setValue(e.target.value)} className={`block w-full mt-1 ${input}`} />
            </label>
            <button type="button" data-testid="entity-profile-declare" onClick={() => void declare()}
              className="text-[10px] font-black uppercase tracking-widest text-white border border-slate-700 rounded-lg px-3 py-2">Declare</button>
          </div>
        </>
      )}
      {refused && <p data-testid="entity-profile-refused" role="alert" className="text-[11px] font-bold text-amber-400">{refused}</p>}
    </div>
  );
};

export default EntityProfilePanel;
