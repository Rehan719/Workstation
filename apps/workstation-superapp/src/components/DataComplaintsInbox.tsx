// G176 (FU-3489) - THE ADMINISTRATORS' SIDE of a complaint about how a person's data is used, on the feedback inbox (an
// administrator's page; the routes refuse anyone else). What waits is listed oldest first. An administrator says they
// are looking into it (with a note that stays theirs), records an outcome and the answer the person reads, or, when the
// person asks, removes what the complaint said: its reference typed again, and it cannot be undone. Every step is the
// server's, kept with who took it and when. A complaint's words are a stranger's: drawn as text and nothing else.
import React, { useCallback, useEffect, useRef, useState } from 'react';
import { AskPerson } from './AskPerson';
import { apiJson, errorMessage } from '../lib/api';

const COMPLAINTS = '/api/v1/support/data-complaints';
type Complaint = {
  reference: string; received_at: string; words: string | null; contact: string | null; state: string; turn: number;
  steps: { did: string; at: string; by: string; note?: string; why?: string }[];
  answers: { at: string; by: string; outcome: string; answer: string }[];
  from_a_child?: boolean; about_the_lead?: boolean; for_the_lead?: string;      // G194 (FU-3594)
};
type Listed = {
  complaints: Complaint[]; waiting: number; finished: number; more_not_shown: number; offset: number; kept: number;
  kept_most: number; outcomes: Record<string, string>; first: string[]; turned_away?: string[];
};

const field = 'block w-full mt-1 rounded bg-surface border border-subtle p-2 text-sm text-ink font-normal';
const button = 'px-3 py-2 rounded-lg bg-surface-raised text-ink text-sm font-bold disabled:opacity-40';

const One: React.FC<{ c: Complaint; outcomes: Record<string, string>; done: (said: string) => void }> = ({ c, outcomes, done }) => {
  const [note, setNote] = useState('');
  const [outcome, setOutcome] = useState('');
  const [answer, setAnswer] = useState('');
  const [removing, setRemoving] = useState(false);
  const [why, setWhy] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const act = async (what: string, body: object, said: string) => {
    if (busy) return;
    setBusy(true); setError('');
    try {
      const r = await apiJson<{ journal?: string }>(`${COMPLAINTS}/${encodeURIComponent(c.reference)}/${what}`, { method: 'POST', body });
      //  a removal says whether a restored backup can bring the words back
      done(`${c.reference}: ${said}${r.journal ? ` Backups: ${r.journal}.` : ''}`);
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setBusy(false);
    }
  };
  return (
    <article data-testid="data-complaint-item" aria-label={`Complaint ${c.reference}`} className="border-t border-subtle pt-4 space-y-3 min-w-0">
      <h3 className="text-sm font-black text-ink break-words">{c.reference}: {c.state}</h3>
      {c.for_the_lead ? <p data-testid="data-complaint-for-the-lead" className="text-sm text-ink">{c.for_the_lead}</p>
        : c.about_the_lead ? <p data-testid="data-complaint-about-the-lead" className="text-sm font-bold text-ink">A child wrote this and says that it is about the safeguarding lead. The lead is not shown it here: do not pass it to them. Read it first for danger. Write your answer in short, plain words: the child reads it.</p>
        : c.from_a_child && <p data-testid="data-complaint-from-a-child" className="text-sm font-bold text-ink">A child wrote this. Only you, the safeguarding lead, can read it. Read it first for danger. Write your answer in short, plain words: the child reads it.</p>}
      {c.words !== null && <p data-testid="data-complaint-item-words" dir="auto" className="text-sm text-ink whitespace-pre-wrap break-words">{c.words}</p>}
      {c.contact && <p className="text-sm text-ink-secondary break-words">To reach them: <bdi>{c.contact}</bdi></p>}
      <ol className="text-xs text-ink-muted space-y-1">
        {c.steps.map((s, i) => (
          <li key={i} className="break-words">{s.at}: {s.did} ({s.by}){s.note ? `. Note: ${s.note}` : ''}{s.why ? `. Why: ${s.why}` : ''}</li>
        ))}
      </ol>
      {c.answers.map((a, i) => (
        <p key={i} className="text-sm text-ink-secondary whitespace-pre-wrap break-words">{outcomes[a.outcome] ?? a.outcome} {a.answer}</p>
      ))}
      {c.state !== 'removed' && !c.for_the_lead && (
        <>
          {c.state !== 'answered' && (
            <div className="space-y-2">
              <label className="block text-xs font-bold text-ink">What you looked at (administrators only)
                <textarea value={note} onChange={e => setNote(e.target.value)} rows={2} maxLength={2000} className={field} />
              </label>
              <button type="button" disabled={busy} className={button}
                onClick={() => act('look', { turn: c.turn, note }, 'marked as being looked into.')}>I am looking into this</button>
            </div>
          )}
          <div className="space-y-2">
            <label className="block text-xs font-bold text-ink">Outcome
              <select value={outcome} onChange={e => setOutcome(e.target.value)} className={field}>
                <option value="">Choose an outcome</option>
                {Object.entries(outcomes).map(([id, said]) => <option key={id} value={id}>{said}</option>)}
              </select>
            </label>
            <label className="block text-xs font-bold text-ink">Answer (the person reads this)
              <textarea value={answer} onChange={e => setAnswer(e.target.value)} rows={4} maxLength={3000} dir="auto" className={field} />
            </label>
            <button type="button" disabled={busy || !outcome || !answer.trim()} className={button}
              onClick={() => act('answer', { turn: c.turn, outcome, answer }, 'answered. The person reads it with their reference and key.')}>
              {c.answers.length ? 'Record another answer' : 'Record the answer'}
            </button>
          </div>
          {!removing && <button type="button" className={button} onClick={() => setRemoving(true)}>Remove what it said</button>}
          {removing && (
            <label className="block text-xs font-bold text-ink">Why it is removed (the person reads this; do not repeat what they said)
              <input value={why} onChange={e => setWhy(e.target.value)} maxLength={300} dir="auto" className={field} />
            </label>
          )}
          {removing && (
            <AskPerson kind="confirmation" question={`Remove what complaint ${c.reference} said?`}
              options={[
                { id: 'keep', label: 'Keep it', differs: 'Nothing changes.', undo: 'There is nothing to undo.', recommended: true },
                { id: 'remove', label: 'Remove it', undo: 'It cannot be undone.',
                  differs: 'Its words, the way to reach the person, the notes and the answers go. The reference and the dated steps stay. Do this when the person asks.' },
              ]}
              typeBack={{ optionId: 'remove', text: c.reference, label: `Type ${c.reference} to remove it` }}
              onChoose={id => {
                setRemoving(false);
                if (id === 'remove') void act('remove', { confirm_reference: c.reference, why }, 'what it said is removed.');
              }} />
          )}
        </>
      )}
      {error && <p role="alert" data-testid="data-complaint-item-error" className="text-sm text-danger font-bold break-words">{error}</p>}
    </article>
  );
};

export const DataComplaintsInbox: React.FC = () => {
  const [show, setShow] = useState<'waiting' | 'finished'>('waiting');
  const [offset, setOffset] = useState(0);
  const [listed, setListed] = useState<Listed | null>(null);
  const [failed, setFailed] = useState('');
  const [said, setSaid] = useState('');
  const saidAt = useRef<HTMLParagraphElement>(null);   // review 2: a step redraws the list, so the focus goes to what was done
  const read = useCallback(() => {
    apiJson<Listed>(`${COMPLAINTS}?show=${show}&offset=${offset}`)
      .then(r => { setListed(r); setFailed(''); })
      .catch(e => { setListed(null); setFailed(errorMessage(e)); });
  }, [show, offset]);
  useEffect(() => { read(); }, [read]);
  return (
    <section data-testid="data-complaints-inbox" className="rounded-xl border border-subtle p-4 space-y-4 min-w-0">
      <h2 className="text-xl font-black text-ink">Complaints about how data is used</h2>
      <p className="text-xs text-ink-muted">
        Anyone can make one, with an account or without. The person has a reference and a key, and reads your answer with
        them. This platform sends them nothing.
      </p>
      <label className="block text-xs font-bold text-ink">Show
        <select value={show} onChange={e => { setShow(e.target.value as 'waiting' | 'finished'); setOffset(0); }} className={field}>
          <option value="waiting">waiting, oldest first</option>
          <option value="finished">answered or removed, newest first</option>
        </select>
      </label>
      <p role="status" ref={saidAt} tabIndex={-1} className="text-xs text-ink-secondary">{said}</p>
      {failed && <p role="alert" data-testid="data-complaints-failed" className="text-sm text-danger font-bold">The complaints could not be read: {failed}</p>}
      {listed && (
        <>
          <div data-testid="data-complaints-first" className="text-sm text-ink space-y-1 break-words">
            {listed.first.map((s, i) => <p key={s} className={i === 0 ? 'font-bold text-danger' : ''}>{s}</p>)}
          </div>
          {listed.turned_away?.map(s => <p key={s} role="alert" data-testid="data-complaints-turned-away" className="text-sm font-bold text-warn">{s}</p>)}
          <p data-testid="data-complaints-counts" className="text-xs text-ink-secondary">
            Waiting: {listed.waiting}. Answered or removed: {listed.finished}. Kept: {listed.kept}. At most {listed.kept_most} can wait
            at once; near that number the page takes no more until some are answered or removed.
          </p>
          {listed.complaints.length === 0 && <p className="text-sm text-ink-muted">None here.</p>}
          {listed.complaints.map(c => (
            <One key={`${c.reference}:${c.turn}`} c={c} outcomes={listed.outcomes} done={s => { setSaid(s); saidAt.current?.focus(); read(); }} />
          ))}
          <div className="flex gap-2 flex-wrap">
            {offset > 0 && <button type="button" className={button} onClick={() => setOffset(Math.max(0, offset - 50))}>Earlier in the list</button>}
            {listed.more_not_shown > 0 && <button type="button" className={button} onClick={() => setOffset(offset + 50)}>{listed.more_not_shown} more</button>}
          </div>
        </>
      )}
    </section>
  );
};
