//  W1811 (P5.18 clause 6) - EQUIPMENT ARRANGEMENTS, on the Law page's agreements panel beside the premises: purchase,
//  hire, lease, hire-purchase or a service subscription as the document states it. Everything here is the route's own
//  (agentic_core/api/agreements.py): who owns, possesses, maintains and insures the equipment, what is returned and
//  when, each as a person entered it against its clause, with who and when; a term not entered is said as not entered;
//  the supplier's own label is drawn as a label, never as the kind; the accounting treatment is the route's hand-off
//  to the entity's money item, with the reporting regime as the person stated it and the review's row as read, and
//  nothing here states a treatment. An arrangement names an asset record chosen from the person's own, and the asset's
//  page names the arrangement. Each read and each action says its own failure, in its own place.
import React, { useEffect, useState } from 'react';
import { apiJson, errorMessage } from '../../lib/api';

const BASE = '/api/v1/agreements';
const ASSETS = '/api/v1/assets';
const FIELDS = ['kind', 'owns', 'possesses', 'maintains', 'insures', 'returned', 'returned_when'] as const;
type Field = typeof FIELDS[number];
const KINDS = ['purchase', 'hire', 'lease', 'hire-purchase', 'service subscription', 'not stated'];
const field = 'w-full p-2 rounded-lg bg-slate-950 border border-slate-800 text-[11px] text-slate-200';
const button = 'px-3 py-1.5 rounded-lg bg-slate-800 text-[10px] font-black uppercase tracking-widest text-aura disabled:opacity-40';

type Stated = { as_stated: string; clause: string };
type Term = Stated & { entered_by: string; entered_at: string };
export type Arrangement = { id: string; version: number; hash: string; terms: Partial<Record<Field, Term>>;
  not_entered: Field[]; not_entered_said: string;
  supplier_label: (Term & { basis: string }) | { said: string };
  asset: { asset_id: string | null; what?: string; said?: string };
  hand_off: { accounting_treatment: string; listed_as: string; basis: string; said?: string;
    reporting_regime: { as_stated?: string; entered_by?: string; entered_at?: string; said?: string };
    rows: { id: string; names?: string[]; read_on?: string; page?: string; not_read?: string; said?: string;
      recently_checked?: boolean; checked_basis?: string }[] };
  history: any[] };
export type Equipment = { arrangements: Arrangement[]; names: Record<Field, string>; basis: string; said?: string };

const blank = () => ({
  terms: Object.fromEntries(FIELDS.map(k => [k, { as_stated: '', clause: '' }])) as Record<Field, Stated>,
  label: { as_stated: '', clause: '' }, regime: '', asset_id: '',
});

export default function EquipmentPanel({ agreementId, equipment, ended, onRecorded }: {
  agreementId: string; equipment?: Equipment; ended: boolean; onRecorded: (a: any) => void;
}) {
  const [form, setForm] = useState(blank);
  const [target, setTarget] = useState('');
  const [err, setErr] = useState('');
  const [busy, setBusy] = useState(false);
  const [assets, setAssets] = useState<any[] | null>(null);
  const [assetsErr, setAssetsErr] = useState('');
  //  what was typed for one agreement is never offered for the next
  useEffect(() => { setForm(blank()); setTarget(''); setErr(''); }, [agreementId]);
  //  an asset is chosen from the person's own asset records only, read on their own, once there is a record to draw
  const drawn = !!equipment;
  useEffect(() => {
    if (!drawn) return undefined;
    let live = true;
    (async () => {
      try {
        const r = await apiJson(ASSETS);
        if (live) setAssets(Array.isArray(r?.assets) ? r.assets : []);
      } catch (e) {
        if (live) { setAssets(null); setAssetsErr(`The asset records could not be read (${errorMessage(e)}), so none can be named.`); }
      }
    })();
    return () => { live = false; };
  }, [drawn]);
  if (!equipment) return null;
  const label = (k: Field) => equipment.names?.[k] ?? k;
  const chosen = equipment.arrangements.find(x => x.id === target);

  const record = async () => {
    setErr(''); setBusy(true);
    const body: Record<string, unknown> = {};
    for (const k of FIELDS) {
      const t = form.terms[k];
      if (t.as_stated.trim() || t.clause.trim()) body[k] = { as_stated: t.as_stated, clause: t.clause };
    }
    if (form.label.as_stated.trim() || form.label.clause.trim()) body.supplier_label = form.label;
    if (form.regime.trim()) body.reporting_regime = form.regime;
    if (form.asset_id) body.asset_id = form.asset_id;
    try {
      const a = chosen
        ? await apiJson(`${BASE}/${agreementId}/equipment/${chosen.id}`, { method: 'PUT', body: { from_hash: chosen.hash, ...body } })
        : await apiJson(`${BASE}/${agreementId}/equipment`, { method: 'POST', body });
      setForm(blank());
      onRecorded(a);
    } catch (e) {
      setErr(`Not recorded: ${errorMessage(e)}`);
    } finally { setBusy(false); }
  };
  const setTerm = (k: Field, part: 'as_stated' | 'clause', v: string) =>
    setForm({ ...form, terms: { ...form.terms, [k]: { ...form.terms[k], [part]: v } } });

  return (
    <div className="space-y-1" data-testid="equipment-panel">
      <p className="text-[11px] font-black text-slate-100">Equipment arrangements, as the document states them</p>
      <p data-testid="equipment-basis" className="text-[10px] text-slate-500">{equipment.basis}</p>
      {equipment.arrangements.length === 0 && <p data-testid="equipment-none" className="text-[11px] text-slate-500">{equipment.said}</p>}
      {equipment.arrangements.map(x => (
        <div key={x.id} className="space-y-1 p-2 rounded-lg border border-slate-800" data-testid="equipment-arrangement">
          <p data-testid="equipment-version" className="text-[10px] text-slate-400">
            {`Arrangement ${x.id}, version ${x.version} (${x.hash}).${x.history.length ? ` ${x.history.length} earlier version(s) kept.` : ''}`}
          </p>
          <ul className="space-y-1">
            {FIELDS.map(k => {
              const t = x.terms[k];
              return t ? (
                <li key={k} data-testid="equipment-term" className="text-[11px] text-slate-300">
                  {`${label(k)}: ${t.as_stated} (${t.clause}), entered by ${t.entered_by} at ${t.entered_at}.`}
                </li>
              ) : (
                <li key={k} data-testid="equipment-not-entered" className="text-[11px] text-slate-500">{`${label(k)}: `}{x.not_entered_said}</li>
              );
            })}
          </ul>
          <p data-testid="equipment-label" className="text-[10px] text-slate-400">
            {'basis' in x.supplier_label
              ? `The supplier's label: ${x.supplier_label.as_stated} (${x.supplier_label.clause}). ${x.supplier_label.basis}`
              : x.supplier_label.said}
          </p>
          <p data-testid="equipment-asset" className="text-[10px] text-slate-400">
            {x.asset.what ? `It names the asset record ${x.asset.what} (${x.asset.asset_id}).` : x.asset.said}
          </p>
          <div data-testid="equipment-hand-off" className="space-y-1 text-[10px] text-amber-300">
            <p data-testid="equipment-treatment">{`Accounting treatment: ${x.hand_off.accounting_treatment}; ${x.hand_off.listed_as}.`}</p>
            <p data-testid="equipment-regime">
              {x.hand_off.reporting_regime.as_stated
                ? `Reporting regime, as stated by ${x.hand_off.reporting_regime.entered_by} at ${x.hand_off.reporting_regime.entered_at}: ${x.hand_off.reporting_regime.as_stated}.`
                : x.hand_off.reporting_regime.said}
            </p>
            <p data-testid="equipment-hand-off-basis" className="text-slate-500">{x.hand_off.basis}</p>
            {x.hand_off.said && <p data-testid="equipment-source-unread" className="text-rose-300">{x.hand_off.said}</p>}
            {(x.hand_off.rows ?? []).map(row => (
              <p key={row.id} data-testid="equipment-source" className="text-slate-400">
                {row.said ? `${row.id}: ${row.said}` : `${(row.names ?? [row.id]).join('; ')}: read on ${row.read_on} at ${row.page}${row.recently_checked ? '' : ` (${row.checked_basis})`}. `}
                {!row.said && <span>{row.not_read}</span>}
              </p>
            ))}
          </div>
        </div>
      ))}
      {!ended && (
        <div className="grid grid-cols-2 gap-2" data-testid="equipment-form">
          <select aria-label="Which arrangement" className={field} value={target} onChange={e => setTarget(e.target.value)}>
            <option value="">A new arrangement</option>
            {equipment.arrangements.map(x => <option key={x.id} value={x.id}>{`Change ${x.id} (version ${x.version})`}</option>)}
          </select>
          <span />
          {FIELDS.map(k => (
            <React.Fragment key={k}>
              {k === 'kind' ? (
                <select aria-label="The kind, as the document states it" className={field} value={form.terms.kind.as_stated}
                  onChange={e => setTerm('kind', 'as_stated', e.target.value)}>
                  <option value="">The kind: not entered</option>
                  {KINDS.map(v => <option key={v} value={v}>{v}</option>)}
                </select>
              ) : (
                <input aria-label={`${label(k)}, as the document states it`} className={field} placeholder={`${label(k)}, in the document's words`}
                  value={form.terms[k].as_stated} onChange={e => setTerm(k, 'as_stated', e.target.value)} />
              )}
              <input aria-label={`The clause for ${k === 'kind' ? 'the kind' : label(k).toLowerCase()}`} className={field} placeholder="The clause it was read from"
                value={form.terms[k].clause} onChange={e => setTerm(k, 'clause', e.target.value)} />
            </React.Fragment>
          ))}
          <input aria-label="The supplier's label" className={field} placeholder="What the supplier calls it, kept as a label" value={form.label.as_stated}
            onChange={e => setForm({ ...form, label: { ...form.label, as_stated: e.target.value } })} />
          <input aria-label="The clause for the supplier's label" className={field} placeholder="Where the label appears" value={form.label.clause}
            onChange={e => setForm({ ...form, label: { ...form.label, clause: e.target.value } })} />
          <input aria-label="The reporting regime, as you state it" className={field} placeholder="The entity's reporting regime, as you state it" value={form.regime}
            onChange={e => setForm({ ...form, regime: e.target.value })} />
          <select aria-label="The asset record it names" className={field} value={form.asset_id} onChange={e => setForm({ ...form, asset_id: e.target.value })}>
            <option value="">{chosen ? 'The asset record: unchanged' : 'The asset record: none named'}</option>
            {(assets ?? []).map((x: any) => <option key={x.id} value={x.id}>{x.what}</option>)}
          </select>
          {assetsErr && <p data-testid="equipment-assets-unread" className="text-[11px] text-rose-300">{assetsErr}</p>}
          <button type="button" className={button} disabled={busy} onClick={record}>
            {chosen ? `Save ${chosen.id} as version ${chosen.version + 1}` : 'Record this arrangement'}
          </button>
        </div>
      )}
      {err && <p data-testid="equipment-error" className="text-[11px] text-rose-300">{err}</p>}
    </div>
  );
}
