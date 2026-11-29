//  W1810 (P5.18 clause 5) - PREMISES, on the Law page's agreements panel: the right to occupy as the document states
//  it. Everything here is the route's own (agentic_core/api/agreements.py): each term as a person entered it, against
//  the clause it was read from, with who and when; a term not entered is said as not entered, never filled in; the
//  kind is a licence, a lease or "not stated" as the document states it, and nothing here decides which it is. The
//  statute's row and the row of the review under way are drawn as the register of sources holds them, and the route
//  says that no renewal right is stated for anyone. A change is made from the record's hash, and a change ends an
//  approval of the agreement; the agreement's own record says so. Each action says its own failure, in its own place.
import React, { useEffect, useState } from 'react';
import { apiJson, errorMessage } from '../../lib/api';

const BASE = '/api/v1/agreements';
const FIELDS = ['kind', 'term', 'break', 'repair', 'insurance', 'consent_for_use', 'consent_for_alteration'] as const;
type Field = typeof FIELDS[number];
const KINDS = ['licence', 'lease', 'not stated'];
const field = 'w-full p-2 rounded-lg bg-slate-950 border border-slate-800 text-[11px] text-slate-200';
const button = 'px-3 py-1.5 rounded-lg bg-slate-800 text-[10px] font-black uppercase tracking-widest text-aura disabled:opacity-40';

type Term = { as_stated: string; clause: string; entered_by: string; entered_at: string };
type Row = { id: string; names?: string[]; page?: string; read_on?: string; read_by?: string; not_read?: string;
  stands?: string; recently_checked?: boolean; checked_basis?: string; said?: string };
export type Premises = { recorded: boolean; said?: string; version?: number; hash?: string;
  terms?: Partial<Record<Field, Term>>; not_entered?: Field[]; not_entered_said?: string;
  names?: Record<Field, string>; history?: any[]; basis?: string;
  renewal?: { rows: Row[]; basis: string; said?: string } };

const blank = () => Object.fromEntries(FIELDS.map(k => [k, { as_stated: '', clause: '' }])) as Record<Field, { as_stated: string; clause: string }>;

export default function PremisesPanel({ agreementId, premises, ended, onRecorded }: {
  agreementId: string; premises?: Premises; ended: boolean; onRecorded: (a: any) => void;
}) {
  const [form, setForm] = useState(blank);
  const [err, setErr] = useState('');
  const [busy, setBusy] = useState(false);
  //  what was typed for one agreement is never offered for the next
  useEffect(() => { setForm(blank()); setErr(''); }, [agreementId]);
  if (!premises) return null;
  const names = premises.names;
  const label = (k: Field) => names?.[k] ?? k;

  const record = async () => {
    setErr(''); setBusy(true);
    const terms: Record<string, { as_stated: string; clause: string }> = {};
    for (const k of FIELDS) {
      const t = form[k];
      if (t.as_stated.trim() || t.clause.trim()) terms[k] = { as_stated: t.as_stated, clause: t.clause };
    }
    const change = premises.recorded;
    try {
      const a = await apiJson(`${BASE}/${agreementId}/premises`, {
        method: change ? 'PUT' : 'POST', body: change ? { from_hash: premises.hash, ...terms } : terms });
      setForm(blank());
      onRecorded(a);
    } catch (e) {
      setErr(`Not recorded: ${errorMessage(e)}`);
    } finally { setBusy(false); }
  };

  return (
    <div className="space-y-1" data-testid="premises-panel">
      <p className="text-[11px] font-black text-slate-100">Premises: the right to occupy, as the document states it</p>
      {!premises.recorded ? (
        <p data-testid="premises-none" className="text-[11px] text-slate-500">{premises.said}</p>
      ) : (
        <>
          <p data-testid="premises-version" className="text-[10px] text-slate-400">
            {`The premises record as it stands is version ${premises.version} (${premises.hash}).${(premises.history ?? []).length ? ` ${(premises.history ?? []).length} earlier version(s) kept.` : ''}`}
          </p>
          <ul className="space-y-1">
            {FIELDS.map(k => {
              const t = premises.terms?.[k];
              return t ? (
                <li key={k} data-testid="premises-term" className="text-[11px] text-slate-300">
                  {`${label(k)}: ${t.as_stated} (${t.clause}), entered by ${t.entered_by} at ${t.entered_at}.`}
                </li>
              ) : (
                <li key={k} data-testid="premises-not-entered" className="text-[11px] text-slate-500">
                  {`${label(k)}: `}{premises.not_entered_said}
                </li>
              );
            })}
          </ul>
          <p data-testid="premises-basis" className="text-[10px] text-slate-500">{premises.basis}</p>
          {premises.renewal && (
            <div className="space-y-1" data-testid="premises-renewal">
              <p data-testid="premises-renewal-basis" className="text-[10px] text-amber-300">{premises.renewal.basis}</p>
              {premises.renewal.said && <p data-testid="premises-renewal-unread" className="text-[10px] text-rose-300">{premises.renewal.said}</p>}
              <ul className="space-y-1">
                {premises.renewal.rows.map(row => (
                  <li key={row.id} data-testid="premises-source" className="text-[10px] text-slate-400">
                    {row.said ? `${row.id}: ${row.said}` : `${(row.names ?? [row.id]).join('; ')}: read on ${row.read_on} at ${row.page}${row.recently_checked ? '' : ` (${row.checked_basis})`}. `}
                    {!row.said && <span data-testid="premises-source-not-read">{row.not_read}</span>}
                  </li>
                ))}
              </ul>
            </div>
          )}
        </>
      )}
      {!ended && (
        <div className="grid grid-cols-2 gap-2" data-testid="premises-form">
          {FIELDS.map(k => (
            <React.Fragment key={k}>
              {k === 'kind' ? (
                <select aria-label="Licence or lease, as the document states it" className={field} value={form.kind.as_stated}
                  onChange={e => setForm({ ...form, kind: { ...form.kind, as_stated: e.target.value } })}>
                  <option value="">{premises.recorded ? 'Licence or lease: unchanged' : 'Licence or lease: not entered'}</option>
                  {KINDS.map(x => <option key={x} value={x}>{x}</option>)}
                </select>
              ) : (
                <input aria-label={`${label(k)}, as the document states it`} className={field} placeholder={`${label(k)}, in the document's words`}
                  value={form[k].as_stated} onChange={e => setForm({ ...form, [k]: { ...form[k], as_stated: e.target.value } })} />
              )}
              <input aria-label={`The clause for ${label(k).toLowerCase()}`} className={field} placeholder="The clause it was read from"
                value={form[k].clause} onChange={e => setForm({ ...form, [k]: { ...form[k], clause: e.target.value } })} />
            </React.Fragment>
          ))}
          <button type="button" className={button} disabled={busy} onClick={record}>
            {premises.recorded ? `Save the premises as version ${(premises.version ?? 0) + 1}` : 'Record the premises'}
          </button>
        </div>
      )}
      {err && <p data-testid="premises-error" className="text-[11px] text-rose-300">{err}</p>}
    </div>
  );
}
