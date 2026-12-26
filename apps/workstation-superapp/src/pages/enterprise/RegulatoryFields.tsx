import React, { useCallback, useEffect, useState } from 'react';
import { apiJson, errorMessage } from '../../lib/api';

// G146 (FU-3265, P18.14) - THE OWNER CONFIRMS OR CORRECTS A REGULATORY ROW'S FOUR DRAFTED FIELDS. Drawn from
// GET /api/v1/cca/regulatory-fields alone: each field's drafted words, and what the Owner has confirmed of them. One act
// names one field exactly as it is shown (its digest), so a draft that changed since is refused by the server. The page
// offers the act only when the server says this session may make it; anyone else reads the server's refusal.

type Confirmed = { value: string | string[]; source: string; on: string; digest: string; of_this_draft: boolean };
type FieldRow = { value: string | string[]; status: string; source: string; shown: string; confirmed: Confirmed | null };
type Row = { id: string; jurisdiction: string; activity: string; fields: Record<string, FieldRow> };
export type RegulatoryFieldsAnswer = { rows: Row[]; fields: number; not_confirmed: number; may_confirm: boolean;
  refusal: string | null; said: string };

const NAMES: Record<string, string> = { intended_purpose: 'Intended purpose', customer_group: 'Customer group',
  data_classes: 'Data classes', decision_owner: 'Decision owner' };
const words = (v: string | string[]) => (Array.isArray(v) ? v.join(', ') : v);
const button = 'rounded border border-subtle px-2 py-1 disabled:cursor-not-allowed disabled:text-ink-muted';

function OneField({ row, name, field, may, act }: { row: string; name: string; field: FieldRow; may: boolean;
  act: (row: string, name: string, field: FieldRow, value?: string | string[]) => void }) {
  const [typed, setTyped] = useState('');
  const id = `${row}-${name}`;
  const corrected = typed.trim();
  return (
    <li data-testid={`regulatory-field-${id}`} className="space-y-1 rounded border border-subtle p-2">
      <p><span className="font-semibold">{NAMES[name] ?? name}</span>: {words(field.value)}</p>
      <p className="text-ink-muted">{field.status}; from {field.source}</p>
      {field.confirmed && (
        <p data-testid={`regulatory-confirmed-${id}`} className="text-ink-secondary">
          The Owner confirmed on {field.confirmed.on}: {words(field.confirmed.value)}
          {!field.confirmed.of_this_draft && ' (of an earlier draft: the words above changed since)'}
        </p>)}
      {may && (
        <div className="flex flex-wrap items-center gap-2">
          <button type="button" data-testid={`regulatory-confirm-${id}`} className={button}
            onClick={() => act(row, name, field)}>Confirm as shown</button>
          <label className="flex-1">Or the corrected words{' '}
            <input data-testid={`regulatory-correct-${id}`} value={typed} onChange={e => setTyped(e.target.value)}
              className="w-full rounded border border-subtle bg-surface px-1 text-ink" /></label>
          <button type="button" data-testid={`regulatory-save-${id}`} disabled={!corrected} className={button}
            onClick={() => act(row, name, field, Array.isArray(field.value)
              ? corrected.split(',').map(w => w.trim()).filter(Boolean) : corrected)}>Save the correction</button>
        </div>)}
    </li>
  );
}

export function RegulatoryFields() {
  const [answer, setAnswer] = useState<RegulatoryFieldsAnswer | null>(null);
  const [err, setErr] = useState('');
  const [said, setSaid] = useState('');
  const load = useCallback(() => {
    setErr('');
    apiJson<RegulatoryFieldsAnswer>('/api/v1/cca/regulatory-fields').then(setAnswer)
      .catch(e => { setAnswer(null); setErr(errorMessage(e)); });
  }, []);
  useEffect(() => { load(); }, [load]);
  const act = (row: string, name: string, field: FieldRow, value?: string | string[]) => {
    setSaid('');
    apiJson<{ value: string | string[]; owner_record: { on: string }; said: string }>(
      '/api/v1/cca/regulatory-fields/confirm', { method: 'POST',
        body: { row, field: name, shown: field.shown, ...(value === undefined ? {} : { value }) } })
      .then(a => { setSaid(`${row}, ${NAMES[name] ?? name}: confirmed on ${a.owner_record.on}. ${a.said}`); load(); })
      .catch(e => setSaid(errorMessage(e)));
  };
  return (
    <section data-testid="regulatory-fields" className="space-y-2 rounded-xl border border-subtle p-4 text-xs text-ink">
      <h2 className="text-sm font-semibold">A regulatory row's drafted fields</h2>
      {err && <p data-testid="regulatory-fields-unread" role="alert" className="text-ink-muted">{err}</p>}
      {answer && <>
        <p className="text-ink-muted">{answer.said}</p>
        <p data-testid="regulatory-fields-left">{answer.not_confirmed} of {answer.fields} fields wait for the Owner.</p>
        {!answer.may_confirm && <p data-testid="regulatory-fields-refused" className="text-ink-secondary">{answer.refusal}</p>}
        <ul className="space-y-2">{answer.rows.map(r => (
          <li key={r.id}><details data-testid={`regulatory-row-${r.id}`}>
            <summary className="cursor-pointer font-semibold">{r.id} ({r.jurisdiction})</summary>
            <p className="text-ink-muted">{r.activity}</p>
            <ul className="space-y-2">{Object.entries(r.fields).map(([k, f]) => (
              <OneField key={`${k}-${f.shown}`} row={r.id} name={k} field={f} may={answer.may_confirm} act={act} />))}</ul>
          </details></li>))}</ul>
      </>}
      {said && <p data-testid="regulatory-fields-said" role="status" className="text-ink-secondary">{said}</p>}
    </section>
  );
}
