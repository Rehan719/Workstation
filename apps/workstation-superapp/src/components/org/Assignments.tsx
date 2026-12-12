// W2208 (merged round G17 (R05); P9.7 clauses 5, 7 and 8) - AN ENTITY'S ASSIGNMENTS, in the Organisation tab. Each is a
// commission of kind "organisation": an objective, the responsible seat (a person's, or an AI seat), the authority it
// rests on, the expected output, the acceptance criterion and the person named to check it. Its state is open,
// delivered, accepted or failed: never "done". An AI seat's output is the organisation's AI's draft, labelled a draft
// until the named person checks it against the criterion; a check that is not met keeps it open. Read from
// /api/v1/org/{vsb_id}/assignments and said as the server says it.
import React, { useCallback, useEffect, useState } from 'react';
import { apiJson, errorMessage } from '../../lib/api';

export interface AssignmentRow {
  assignment_id: string; commission_id: string; kind: string; objective: string; state: string;
  responsible: { seat: string; holder: string; label: string };
  authority: { kind: string; cca_id?: string; tier?: string; said?: string } | null;
  expected_output: string; acceptance_criterion: string; human_review: { seat: string; label: string };
  dependencies: { assignment_id: string | null; state: string | null; title?: string }[];
  uncertainty: string; due: string | null;
  output: { text: string; draft: boolean; label: string; by_label: string } | null;
  checks: { met: boolean; note: string; by_label: string; at: string }[];
  failure: { error: string; by_label: string } | null;
  you_review: boolean; you_are_responsible: boolean;
}

const head = 'text-[10px] font-black uppercase tracking-widest text-highlight';
const small = 'text-[11px] text-slate-400 leading-relaxed';
const field = 'bg-slate-900 border border-slate-700 rounded-lg px-2 py-1 text-xs text-white';
const act = 'text-[10px] font-bold text-aura underline disabled:text-slate-600 disabled:no-underline';

export const Assignments: React.FC<{ vsbId: string }> = ({ vsbId }) => {
  const base = `/api/v1/org/${encodeURIComponent(vsbId)}/assignments`;
  const [rows, setRows] = useState<AssignmentRow[] | null>(null);
  const [refused, setRefused] = useState('');
  const [said, setSaid] = useState('');
  const [note, setNote] = useState<Record<string, string>>({});
  const [output, setOutput] = useState<Record<string, string>>({});
  const [form, setForm] = useState({ objective: '', responsible_seat: '', expected_output: '', acceptance_criterion: '', review_seat: '', owner_word: '' });

  const load = useCallback(() => {
    apiJson<{ assignments: AssignmentRow[] }>(base).then(r => setRows(r.assignments)).catch(e => setRefused(errorMessage(e)));
  }, [base]);
  useEffect(load, [load]);

  const call = (url: string, body?: unknown) => {
    setSaid('');
    apiJson<AssignmentRow>(url, { method: 'POST', body })
      .then(a => setRows(rs => { const r = rs || []; return r.some(x => x.assignment_id === a.assignment_id) ? r.map(x => x.assignment_id === a.assignment_id ? a : x) : [...r, a]; }))
      .catch(e => setSaid(errorMessage(e)));
  };

  if (refused) return <p role="alert" className="text-xs text-vital">{refused}</p>;
  if (!rows) return null;
  return (
    <section aria-labelledby="assignments-head" className="space-y-3 mt-6">
      <h3 id="assignments-head" className={head}>Assignments</h3>
      <p className={small}>An assignment is open, delivered, accepted or failed; it is accepted only by the named person&apos;s check against its criterion.</p>
      {rows.length === 0 && <p className={small}>No assignments of yours in this entity.</p>}
      <ul className="space-y-2" aria-label="Your assignments">
        {rows.map(a => (
          <li key={a.assignment_id} data-testid={`assignment-${a.assignment_id}`} className="rounded-lg border border-slate-800 p-2 space-y-1">
            <p className="text-xs text-white font-bold">{a.objective} <span className="text-slate-500 font-normal">({a.state})</span></p>
            <p className={small}>Responsible: {a.responsible.label} · checked by {a.human_review.label} · criterion: {a.acceptance_criterion}</p>
            <p className={small}>Authority: {a.authority?.kind === 'cca' ? `change record ${a.authority.cca_id} (${a.authority.tier})` : `the owner's word: ${a.authority?.said || ''}`}</p>
            {a.dependencies.map((d, i) => <p key={i} className={small}>Depends on: {d.assignment_id ? `${d.assignment_id} (${d.state})` : d.title}</p>)}
            {a.output && (
              <div className="border border-slate-800 rounded p-2">
                <p className="text-[10px] font-bold text-highlight">{a.output.label}</p>
                <p className="text-xs text-slate-300 whitespace-pre-wrap">{a.output.text}</p>
              </div>
            )}
            {a.checks.map((c, i) => <p key={i} className={small}>Check by {c.by_label}: {c.met ? 'met' : 'not met'}: {c.note}</p>)}
            {a.failure && <p className={small}>Failed: {a.failure.error} ({a.failure.by_label})</p>}
            {a.state === 'open' && a.responsible.holder === 'person' && a.you_are_responsible && (
              <div className="flex gap-2 items-end">
                <label className="text-xs text-slate-300 flex-1">Output
                  <textarea className={`${field} w-full`} value={output[a.assignment_id] || ''} onChange={e => setOutput({ ...output, [a.assignment_id]: e.target.value })} />
                </label>
                <button type="button" className={act} disabled={!(output[a.assignment_id] || '').trim()} onClick={() => call(`${base}/${a.assignment_id}/output`, { text: output[a.assignment_id] })}>Hand in</button>
              </div>
            )}
            {a.state === 'open' && a.responsible.holder === 'ai' && (
              <button type="button" className={act} onClick={() => call(`${base}/${a.assignment_id}/ai-draft`)}>Ask the AI seat for a draft</button>
            )}
            {a.state === 'delivered' && a.you_review && (
              <div className="flex gap-2 items-end">
                <label className="text-xs text-slate-300 flex-1">Your check against the criterion
                  <input className={`${field} w-full`} value={note[a.assignment_id] || ''} onChange={e => setNote({ ...note, [a.assignment_id]: e.target.value })} />
                </label>
                <button type="button" className={act} disabled={!(note[a.assignment_id] || '').trim()} onClick={() => call(`${base}/${a.assignment_id}/check`, { met: true, note: note[a.assignment_id] })}>Met: accept</button>
                <button type="button" className={act} disabled={!(note[a.assignment_id] || '').trim()} onClick={() => call(`${base}/${a.assignment_id}/check`, { met: false, note: note[a.assignment_id] })}>Not met: keep open</button>
              </div>
            )}
          </li>
        ))}
      </ul>
      <form className="flex flex-wrap gap-2 items-end" aria-label="Make an assignment" onSubmit={e => {
        e.preventDefault();
        call(base, { ...form, owner_word: form.owner_word.trim() || null });
      }}>
        <label className="text-xs text-slate-300">Objective <input className={field} value={form.objective} onChange={e => setForm({ ...form, objective: e.target.value })} /></label>
        <label className="text-xs text-slate-300">Responsible seat <input className={field} value={form.responsible_seat} onChange={e => setForm({ ...form, responsible_seat: e.target.value })} /></label>
        <label className="text-xs text-slate-300">Expected output <input className={field} value={form.expected_output} onChange={e => setForm({ ...form, expected_output: e.target.value })} /></label>
        <label className="text-xs text-slate-300">Acceptance criterion <input className={field} value={form.acceptance_criterion} onChange={e => setForm({ ...form, acceptance_criterion: e.target.value })} /></label>
        <label className="text-xs text-slate-300">Checked by (seat) <input className={field} value={form.review_seat} onChange={e => setForm({ ...form, review_seat: e.target.value })} /></label>
        <label className="text-xs text-slate-300">The owner&apos;s word <input className={field} value={form.owner_word} onChange={e => setForm({ ...form, owner_word: e.target.value })} /></label>
        <button type="submit" className={act} disabled={!form.objective || !form.acceptance_criterion || !form.review_seat}>Make the assignment</button>
      </form>
      <p role="status" aria-live="polite" className={small}>{said}</p>
    </section>
  );
};

export default Assignments;
