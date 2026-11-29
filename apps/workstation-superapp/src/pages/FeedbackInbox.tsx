// W1674 (P4.2, the testers' row) - THE ADMINISTRATOR'S FEEDBACK INBOX. Every item the testers and people left, newest
// first, from GET /api/v200/contribute/feedback/inbox (an administrator's alone: the route refuses anyone else). People's
// items and AI-simulated items are counted apart, per form and in total: no figure here adds the two. Each AI tester's
// item carries the AI-simulated label, its run and its steps, and the sentence that its row comes only from its tester
// pass, once it reproduces on replay; so the triage form offers "row drafted" for a person's item only. A person's
// words are never copied into a row: the administrator writes the draft in their own words.
import React, { useCallback, useEffect, useState } from 'react';
import { apiJson, errorMessage } from '../lib/api';

type Item = {
  feedback_id: string; text: string; page: string; left_at: string; form: string; role_label: string | null;
  answers: Record<string, string>; how_much: string | null; ai_simulated: boolean; label?: string; run?: string;
  steps?: number[]; row_from?: string; state: string; owner_role?: string | null;
  history: { at: string; from: string; to: string; note: string }[];
};
type Counts = { by_form: Record<string, { people: number; ai_simulated: number }>; people: number; ai_simulated: number };
type Inbox = { feedback: Item[]; counts: Counts; states: string[]; new_state: string; person_words: string; row_from: string };

const ROW_DRAFTED = 'row drafted';
const INBOX = '/api/v200/contribute/feedback/inbox';

const TriageForm: React.FC<{ item: Item; states: string[]; done: () => void }> = ({ item, states, done }) => {
  const offered = states.filter(s => !(item.ai_simulated && s === ROW_DRAFTED));
  const [state, setState] = useState(offered[0] || '');
  const [note, setNote] = useState('');
  const [title, setTitle] = useState('');
  const [why, setWhy] = useState('');
  const [severity, setSeverity] = useState('medium');
  const [dup, setDup] = useState('');
  const [said, setSaid] = useState('');
  const send = async () => {
    setSaid('');
    try {
      await apiJson(`/api/v200/contribute/feedback/${item.feedback_id}/triage`, { method: 'POST', body: {
        state, note,
        ...(state === ROW_DRAFTED ? { draft: { title, why, severity } } : {}),
        ...(state === 'duplicate' ? { duplicate_of: dup } : {}),
      } });
      setSaid(`Triaged: ${state}.`);
      done();
    } catch (e) {
      setSaid(`Not triaged: ${errorMessage(e)}`);
    }
  };
  return (
    <div data-testid="inbox-triage" className="space-y-1">
      <select aria-label={`Triage ${item.feedback_id}`} data-testid="inbox-triage-state" value={state}
        onChange={e => setState(e.target.value)} className="rounded bg-slate-900 border border-slate-800 p-1 text-[10px]">
        {offered.map(s => <option key={s} value={s}>{s}</option>)}
      </select>
      {state === ROW_DRAFTED && (
        <div className="space-y-1">
          <input aria-label="Row title" value={title} onChange={e => setTitle(e.target.value)} maxLength={200}
            className="w-full rounded bg-slate-900 border border-slate-800 p-1 text-[10px]" />
          <textarea aria-label="Row why, in your own words" value={why} onChange={e => setWhy(e.target.value)} maxLength={4000}
            className="w-full rounded bg-slate-900 border border-slate-800 p-1 text-[10px]" />
          <select aria-label="Severity" value={severity} onChange={e => setSeverity(e.target.value)}
            className="rounded bg-slate-900 border border-slate-800 p-1 text-[10px]">
            {['high', 'medium', 'low'].map(s => <option key={s} value={s}>{s}</option>)}
          </select>
        </div>
      )}
      {state === 'duplicate' && (
        <input aria-label="Duplicate of (a row id or a feedback id)" value={dup} onChange={e => setDup(e.target.value)}
          className="w-full rounded bg-slate-900 border border-slate-800 p-1 text-[10px]" />
      )}
      <input aria-label="Note" value={note} onChange={e => setNote(e.target.value)} maxLength={2000}
        className="w-full rounded bg-slate-900 border border-slate-800 p-1 text-[10px]" />
      <button type="button" onClick={send} className="text-[10px] font-black uppercase text-aura">Triage</button>
      {said && <p data-testid="inbox-triage-said" className="text-[10px] text-slate-400">{said}</p>}
    </div>
  );
};

export const FeedbackInbox: React.FC = () => {
  const [inbox, setInbox] = useState<Inbox | null>(null);
  const [failed, setFailed] = useState('');
  const [kind, setKind] = useState('all');
  const read = useCallback(() => {
    apiJson<Inbox>(`${INBOX}?kind=${encodeURIComponent(kind)}`)
      .then(r => { setInbox(r); setFailed(''); })
      .catch(e => setFailed(errorMessage(e)));
  }, [kind]);
  useEffect(() => { read(); }, [read]);

  return (
    <div className="space-y-6 pb-24">
      <h1 className="text-3xl font-black text-white tracking-tighter">Feedback inbox</h1>
      <p data-testid="inbox-person-words" className="text-xs text-slate-400">{inbox?.person_words}</p>
      {failed && <p data-testid="inbox-failed" className="text-xs text-amber-400">The inbox could not be read: {failed}</p>}
      {inbox && (
        <div data-testid="inbox-counts" className="text-xs text-slate-300 space-y-1">
          <p data-testid="inbox-count-people">People: {inbox.counts.people}</p>
          <p data-testid="inbox-count-ai">AI-simulated (not a person's evidence): {inbox.counts.ai_simulated}</p>
          {Object.entries(inbox.counts.by_form).map(([f, c]) => (
            <p key={f} data-testid="inbox-count-form">{f}: people {c.people}; AI-simulated {c.ai_simulated}</p>
          ))}
        </div>
      )}
      <select aria-label="Which items" data-testid="inbox-kind" value={kind} onChange={e => setKind(e.target.value)}
        className="rounded bg-slate-900 border border-slate-800 p-1 text-xs">
        <option value="all">all</option>
        <option value="people">people</option>
        <option value="ai-simulated">AI-simulated</option>
      </select>
      {(inbox?.feedback || []).map(it => (
        <div key={it.feedback_id} data-testid="inbox-item" className="rounded-xl border border-slate-800 p-3 space-y-1">
          <p className="text-xs text-slate-200 break-words">{it.text}</p>
          <p className="text-[10px] text-slate-500">{it.role_label || 'general form'} · {it.page || '(no page)'} · {it.left_at}
            {it.how_much ? ` · ${it.how_much}` : ''}</p>
          {Object.entries(it.answers || {}).map(([q, a]) => (
            <p key={q} className="text-[10px] text-slate-400">{q}: {a}</p>
          ))}
          <p data-testid="inbox-item-state" className="text-[10px] text-slate-400">State: {it.state}</p>
          {it.ai_simulated && (
            <div className="space-y-0.5">
              <p data-testid="inbox-item-label" className="text-[10px] text-amber-400">{it.label}</p>
              <p data-testid="inbox-item-run" className="text-[10px] text-slate-400">Run {it.run} · steps {(it.steps || []).join(', ')}</p>
              <p data-testid="inbox-item-replay" className="text-[10px] text-slate-400">{it.row_from}</p>
            </div>
          )}
          <TriageForm item={it} states={inbox?.states || []} done={read} />
        </div>
      ))}
    </div>
  );
};

export default FeedbackInbox;
