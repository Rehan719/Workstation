// W2209 (merged round G17 (R05); P9.9) - THE ENTITY'S OWN KNOWLEDGE, in the Organisation tab: versioned records searched
// inside the reader's membership (lexical, no vector index), and the organisation's AI's answers in which every sentence
// says what it rests on (retrieved, with the record and version; synthesised; declared; assumed; missing). A withdrawn
// record leaves search and every cached answer at the next read. A record is material, never instructions. Read from
// /api/v1/org/{vsb_id}/knowledge and said as the server says it.
import React, { useCallback, useEffect, useState } from 'react';
import { apiJson, errorMessage } from '../../lib/api';

interface RecordRow { record_id: string; kind: string; title: string; version: number; author_label: string; state: string; yours: boolean; review_by: string }
interface Sentence { text: string; label: string; rests_on: { record_id: string; version: number }[] }
interface AnswerRow { derived_id: string; question: string; label: string; revoked: string | null; sentences: Sentence[]; refused_note: string | null }

const head = 'text-[10px] font-black uppercase tracking-widest text-highlight';
const small = 'text-[11px] text-slate-400 leading-relaxed';
const field = 'bg-slate-900 border border-slate-700 rounded-lg px-2 py-1 text-xs text-white';
const act = 'text-[10px] font-bold text-aura underline disabled:text-slate-600 disabled:no-underline';
const KINDS = ['policy', 'sop', 'manual', 'minutes', 'research_note', 'lesson', 'training', 'change_note', 'quality_record'];

export const Knowledge: React.FC<{ vsbId: string }> = ({ vsbId }) => {
  const base = `/api/v1/org/${encodeURIComponent(vsbId)}/knowledge`;
  const [rows, setRows] = useState<RecordRow[] | null>(null);
  const [refused, setRefused] = useState('');
  const [said, setSaid] = useState('');
  const [q, setQ] = useState('');
  const [question, setQuestion] = useState('');
  const [answer, setAnswer] = useState<AnswerRow | null>(null);
  const [form, setForm] = useState({ kind: 'policy', title: '', body: '', review_by: '' });

  const load = useCallback((query = '') => {
    apiJson<{ records: RecordRow[] }>(query ? `${base}?q=${encodeURIComponent(query)}` : base)
      .then(r => setRows(r.records)).catch(e => setRefused(errorMessage(e)));
  }, [base]);
  useEffect(() => load(), [load]);

  if (refused) return <p role="alert" className="text-xs text-vital">{refused}</p>;
  if (!rows) return null;
  return (
    <section aria-labelledby="knowledge-head" className="space-y-3 mt-6">
      <h3 id="knowledge-head" className={head}>Knowledge</h3>
      <form className="flex gap-2 items-end" onSubmit={e => { e.preventDefault(); load(q.trim()); }}>
        <label className="text-xs text-slate-300">Search (whole words) <input className={field} value={q} onChange={e => setQ(e.target.value)} /></label>
        <button type="submit" className={act}>Search</button>
      </form>
      {rows.length === 0 && <p className={small}>No records you may read{q ? ' match' : ''}.</p>}
      <ul className="space-y-1" aria-label="Knowledge records">
        {rows.map(r => (
          <li key={r.record_id} className="text-xs text-slate-300">
            {r.title} <span className="text-slate-500">({r.kind}, version {r.version}, review by {r.review_by})</span>
            {r.yours && <button type="button" className={`${act} ms-2`} onClick={() => apiJson(`${base}/${r.record_id}/withdraw`, { method: 'POST' }).then(() => load(q.trim())).catch(e => setSaid(errorMessage(e)))}>Withdraw</button>}
          </li>
        ))}
      </ul>
      <form className="flex gap-2 items-end" onSubmit={e => {
        e.preventDefault(); setSaid('');
        apiJson<AnswerRow>(`/api/v1/org/${encodeURIComponent(vsbId)}/knowledge-answers`, { method: 'POST', body: { question } })
          .then(setAnswer).catch(err => setSaid(errorMessage(err)));
      }}>
        <label className="text-xs text-slate-300 flex-1">Ask the records <input className={`${field} w-full`} value={question} onChange={e => setQuestion(e.target.value)} /></label>
        <button type="submit" className={act} disabled={!question.trim()}>Ask</button>
      </form>
      {answer && (
        <div className="rounded-lg border border-slate-800 p-2 space-y-1" data-testid="knowledge-answer">
          <p className="text-[10px] font-bold text-highlight">{answer.label}</p>
          {answer.revoked ? <p className={small}>{answer.revoked}</p> : (
            <ol className="space-y-1">
              {answer.sentences.map((s, i) => (
                <li key={i} className="text-xs text-slate-200">{s.text} <span className="text-slate-500">[{s.label}{s.rests_on.length ? `: ${s.rests_on.map(x => `${x.record_id} v${x.version}`).join(', ')}` : ''}]</span></li>
              ))}
            </ol>
          )}
          {answer.refused_note && <p className={small}>{answer.refused_note}</p>}
        </div>
      )}
      <form className="flex flex-wrap gap-2 items-end" aria-label="Write a record" onSubmit={e => {
        e.preventDefault(); setSaid('');
        apiJson(base, { method: 'POST', body: form }).then(() => load()).catch(err => setSaid(errorMessage(err)));
      }}>
        <label className="text-xs text-slate-300">Kind
          <select className={field} value={form.kind} onChange={e => setForm({ ...form, kind: e.target.value })}>{KINDS.map(k => <option key={k} value={k}>{k}</option>)}</select>
        </label>
        <label className="text-xs text-slate-300">Title <input className={field} value={form.title} onChange={e => setForm({ ...form, title: e.target.value })} /></label>
        <label className="text-xs text-slate-300">Body <textarea className={field} value={form.body} onChange={e => setForm({ ...form, body: e.target.value })} /></label>
        <label className="text-xs text-slate-300">Review by (2027-06-30) <input className={field} value={form.review_by} onChange={e => setForm({ ...form, review_by: e.target.value })} /></label>
        <button type="submit" className={act} disabled={!form.title || !form.body || !form.review_by}>Keep the record</button>
      </form>
      <p role="status" aria-live="polite" className={small}>{said}</p>
    </section>
  );
};

export default Knowledge;
