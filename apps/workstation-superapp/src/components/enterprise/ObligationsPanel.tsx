// G30 (M42: W1805, P5.9 clause 4) - WHAT IS OWED, AND WHEN. GET /api/v1/economy/{vsb_id}/obligations gives the calendar:
// only what the Owner entered (what, to whom, the date, the source and the date that source was read), each figure
// labelled declared or forecast, and the approved bills not yet settled, in virtual WST; and the fixed sentence that
// Workstation computes no tax and files nothing. The panel computes nothing: an amount typed in pounds and pence is
// read as text into whole pence (never through a float) and the server checks it again; a refusal is drawn in the
// server's words. A wrong entry is withdrawn by a second record, and the first stays on the calendar.
import React, { useEffect, useRef, useState } from 'react';
import { apiJson, errorMessage } from '../../lib/api';

interface Entry {
  entry_id: string; what: string; to_whom: string; due_on: string; source: string; source_read_on: string;
  label: string; label_said: string; amount_shown: string | null; withdrawn?: { reason: string };
}
interface Bill { invoice_id: string; what: string; to_whom: string; due_said: string; reads: string; amount_wst: number; label: string }
export interface Calendar { entries: Entry[]; bills: Bill[]; bills_read: boolean; bills_not_read?: string; said: string }

//  pounds and pence as text into whole pence, exactly: "1,250.50" -> 125050; anything else is not read
export function pence(text: string): number | null {
  const t = text.trim().replace(/,/g, '');
  const m = /^(\d{1,12})(?:\.(\d{1,2}))?$/.exec(t);
  if (!m) return null;
  return Number(m[1]) * 100 + Number((m[2] ?? '').padEnd(2, '0'));
}

export const ObligationsPanel: React.FC<{ vsbId: string }> = ({ vsbId }) => {
  const [cal, setCal] = useState<Calendar | null>(null);
  const [readError, setReadError] = useState('');
  const [form, setForm] = useState({ what: '', to_whom: '', due_on: '', source: '', source_read_on: '', amount: '' });
  const [refused, setRefused] = useState('');
  const url = `/api/v1/economy/${encodeURIComponent(vsbId)}/obligations`;
  const urlRef = useRef(url);
  urlRef.current = url;

  const read = async (issuedFor: string) => {
    try {
      const c = await apiJson<Calendar>(issuedFor);
      if (issuedFor === urlRef.current) { setCal(c); setReadError(''); }
    } catch (e) {
      if (issuedFor === urlRef.current) { setCal(null); setReadError(errorMessage(e)); }
    }
  };
  useEffect(() => { setCal(null); setReadError(''); setRefused(''); read(url); }, [url]);

  const enter = async () => {
    const issuedFor = url;
    setRefused('');
    const { amount, ...rest } = form;
    let body: Record<string, unknown> = rest;
    if (amount.trim()) {
      const p = pence(amount);
      if (p === null) { setRefused('The amount is not pounds and pence this reads (for example 1,250.50).'); return; }
      body = { ...rest, amount: { minor: p, currency: 'GBP' } };
    }
    try {
      await apiJson(issuedFor, { method: 'POST', body });
      if (issuedFor !== urlRef.current) return;
      setForm({ what: '', to_whom: '', due_on: '', source: '', source_read_on: '', amount: '' });
      await read(issuedFor);
    } catch (e) {
      if (issuedFor === urlRef.current) setRefused(errorMessage(e));
    }
  };

  const withdraw = async (id: string) => {
    const issuedFor = url;
    setRefused('');
    try {
      await apiJson(`${issuedFor}/${encodeURIComponent(id)}/withdraw`, { method: 'POST', body: { reason: 'entered wrongly' } });
      if (issuedFor === urlRef.current) await read(issuedFor);
    } catch (e) {
      if (issuedFor === urlRef.current) setRefused(errorMessage(e));
    }
  };

  const input = 'bg-overlay border border-subtle rounded-lg p-2 text-xs text-ink';
  const field = (k: keyof typeof form, label: string, type = 'text') => (
    <label className="text-xs text-ink-muted">{label}
      <input aria-label={label} data-testid={`obligation-${k}`} type={type} value={form[k]}
        onChange={e => setForm({ ...form, [k]: e.target.value })} className={`block mt-1 ${input}`} />
    </label>
  );
  return (
    <div data-testid="obligations" className="space-y-3">
      <h4 className="text-xs font-semibold text-highlight">What is owed, and when</h4>
      {readError ? (
        <p data-testid="obligations-unread" role="alert" className="text-xs font-bold text-warn">
          Could not read this entity's calendar — {readError}</p>
      ) : !cal ? <p className="text-xs text-ink-muted">Reading this entity's calendar…</p> : (
        <>
          <p data-testid="obligations-said" className="text-xs text-ink-secondary">{cal.said}</p>
          <ul className="space-y-1">
            {cal.entries.map(e => (
              <li key={e.entry_id} data-testid="obligation-entry" className="text-xs text-ink-secondary">
                <span className="text-ink">{e.due_on}: {e.what}</span> to {e.to_whom}
                {e.amount_shown ? <> — {e.amount_shown} ({e.label})</> : null}; source {e.source}, read on {e.source_read_on}.
                {e.withdrawn ? <span className="font-bold"> Withdrawn: {e.withdrawn.reason}.</span> : (
                  <button type="button" onClick={() => void withdraw(e.entry_id)} data-testid={`obligation-withdraw-${e.entry_id}`}
                    className="ml-2 text-xs text-ink border border-subtle rounded px-2">Withdraw</button>
                )}
              </li>
            ))}
            {cal.bills.map(b => (
              <li key={b.invoice_id} data-testid="obligation-bill" className="text-xs text-ink-secondary">
                <span className="text-ink">{b.what}</span> to {b.to_whom}: {b.amount_wst} WST ({b.label}; reads {b.reads}); {b.due_said}.
              </li>
            ))}
          </ul>
          {!cal.bills_read && <p data-testid="obligations-bills-unread" role="alert" className="text-xs font-bold text-warn">{cal.bills_not_read}</p>}
          <div className="flex flex-wrap gap-2 items-end">
            {field('what', 'What')}{field('to_whom', 'To whom')}{field('due_on', 'Due on', 'date')}
            {field('source', 'Source')}{field('source_read_on', 'Source read on', 'date')}{field('amount', 'Amount in pounds (optional)')}
            <button type="button" data-testid="obligation-enter" onClick={() => void enter()}
              className="text-xs font-semibold text-ink border border-subtle rounded-lg px-3 py-2">Enter</button>
          </div>
        </>
      )}
      {refused && <p data-testid="obligation-refused" role="alert" className="text-xs font-bold text-warn">{refused}</p>}
    </div>
  );
};

export default ObligationsPanel;
