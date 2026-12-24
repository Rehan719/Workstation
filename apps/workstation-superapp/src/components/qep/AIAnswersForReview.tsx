import React, { useCallback, useEffect, useState } from 'react';
import { Button, Card } from '@workstation/ui';
import { apiJson, errorMessage } from '../../lib/api';
import { DecisionCard } from '../DecisionCard';
import { QuotedText } from './QuotedText';

//  G81 (FU-2997; P6.17 clause 4) - THE KEPT AI ASK-A-SCHOLAR ANSWERS, LISTED FOR A SCHOLAR TO SPOT-CHECK, on the scholar
//  review panel. Drawn only where the server says the list is a scholar's (as_scholar: an account on the roster, or, with
//  sign-in off, the Owner entering a named scholar's review); an asker's own list, a held answer or a list not read draws
//  nothing here. A scholar opens one answer, reads its latest version whole (its sentences, their sources, every earlier
//  version's number and each review), and records one of three reviews as their own act: agrees, corrected with sentences
//  the scholar types (the boxes start empty: nothing is written for them), or does not agree. The review carries the
//  fingerprint of the version shown, and the server refuses it when that is not the latest version's. A review is never a
//  gate and this page recommends none. Who asked is not in the answer and is not shown.
const ANSWERS = '/api/v1/qep/ask-scholar-ai/answers';
export const MOST_SENTENCES = 8;            // the route's own bound (ask_scholar/answers.py MOST_SENTENCES)

type Row = { id: string; asked_at: string; type: string; version: number; reviewed: boolean };
type Listed = { answers: Row[]; as_scholar?: boolean; basis?: string };
type Sentence = { text: string; cites?: string[] };
type Source = { id: string; row: string; text: string; credit?: string };
type Kept = { id: string; asked_at: string; question: string; type: string; sentences: Sentence[]; version: number; by: string;
  body_hash: string; sources: Source[]; versions: { version: number; by: string }[]; reviews: { said: string }[] };
type Verdict = 'agrees' | 'corrected' | 'does_not_agree';

/** The sentences a scholar typed, one to a line; an empty line is none. */
export const typedSentences = (text: string): string[] => text.split('\n').map(l => l.trim()).filter(Boolean);

export const AIAnswersForReview: React.FC<{ chosen: string; chosenName: string }> = ({ chosen, chosenName }) => {
  const [listed, setListed] = useState<Listed | null>(null);
  const [open, setOpen] = useState<Kept | null>(null);
  const [typed, setTyped] = useState('');
  const [note, setNote] = useState('');
  const [deciding, setDeciding] = useState(false);
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState('');

  const load = useCallback(async () => {
    try { setListed(await apiJson<Listed>(ANSWERS)); }
    catch { setListed(null); }             // held, or not this account's to read: nothing of it is drawn
  }, []);
  useEffect(() => { void load(); }, [load]);

  const read = async (id: string) => {
    setMsg(''); setDeciding(false); setOpen(null); setTyped(''); setNote('');
    try { setOpen(await apiJson<Kept>(`${ANSWERS}/${encodeURIComponent(id)}`)); }
    catch (e) { setMsg(`That answer could not be read: ${errorMessage(e)}`); }
  };
  const sentences = typedSentences(typed);
  const review = async (verdict: Verdict) => {
    if (!open || !chosen) return;
    setDeciding(false); setBusy(true); setMsg('');
    try {
      const after = await apiJson<Kept>(`${ANSWERS}/${encodeURIComponent(open.id)}/review`, { method: 'POST', body: {
        scholar_id: chosen, seen_hash: open.body_hash, verdict, note, ...(verdict === 'corrected' ? { sentences } : {}) } });
      setOpen(after); setTyped(''); setNote('');
      setMsg('The review is recorded.');
      await load();
    } catch (e) { setMsg(`Not recorded. ${errorMessage(e)}`); }
    setBusy(false);
  };

  if (!listed || listed.as_scholar !== true) return null;
  return (
    <div data-testid="scholar-ai-answers"><Card className="p-6 border-subtle bg-surface/40">
      <h4 className="text-xs font-semibold text-ink-muted mb-3">Kept AI answers to spot-check ({listed.answers.length})</h4>
      <p data-testid="scholar-ai-answers-basis" className="text-xs text-ink-muted mb-2">{listed.basis}</p>
      {listed.answers.length === 0 && <p data-testid="scholar-ai-answers-none" className="text-xs text-ink-muted">No AI answer is kept.</p>}
      <ul>
        {listed.answers.map(a => (
          <li key={a.id} data-testid="scholar-ai-answer-row" className="text-xs text-ink-secondary mb-1">
            {a.type} · asked {String(a.asked_at).slice(0, 10)} · version {a.version} · {a.reviewed ? 'reviewed' : 'not reviewed by a scholar'}{' '}
            <Button type="button" onClick={() => void read(a.id)} disabled={busy} className="text-xs">Read this answer</Button>
          </li>
        ))}
      </ul>
      {open && (
        <div data-testid="scholar-ai-answer" className="p-3 rounded-xl bg-overlay border border-subtle mt-2">
          <p className="text-xs text-ink">Question: {open.question}</p>
          <p data-testid="scholar-ai-answer-by" className="text-xs text-warn">Version {open.version}, by {open.by}</p>
          <ol data-testid="scholar-ai-answer-sentences" className="text-xs text-ink-secondary list-decimal pl-4 mt-1">
            {open.sentences.map((s, i) => <li key={i}><QuotedText text={s.text} /> [{(s.cites ?? []).join(', ')}]</li>)}
          </ol>
          <ul className="text-xs text-ink-muted mt-1">
            {open.sources.map(s => <li key={s.id}>{s.id} ({s.row}): {s.text} {s.credit}</li>)}
          </ul>
          {open.reviews.map((r, i) => <p key={i} data-testid="scholar-ai-answer-review" className="text-xs text-warn mt-1">{r.said}</p>)}
          <label className="block text-xs text-ink-muted mt-2">Your corrected sentences, one to a line, typed by you (at most {MOST_SENTENCES}); leave empty unless you correct the answer
            <textarea data-testid="scholar-ai-answer-typed" value={typed} onChange={e => setTyped(e.target.value)} rows={4}
              className="w-full bg-overlay border border-subtle rounded-lg px-2 py-1 text-xs text-ink" />
          </label>
          <label className="block text-xs text-ink-muted mt-1">A note, if you wish
            <input data-testid="scholar-ai-answer-note" value={note} onChange={e => setNote(e.target.value)}
              className="w-full bg-overlay border border-subtle rounded-lg px-2 py-1 text-xs text-ink" />
          </label>
          <Button type="button" data-testid="scholar-ai-answer-decide" disabled={busy || !chosen} onClick={() => setDeciding(true)} className="text-xs mt-2">Record a review</Button>
          {!chosen && <p className="text-xs text-ink-muted">Choose the scholar the review is entered for, above.</p>}
          {deciding && chosen && (
            <DecisionCard question={`Record a review of this answer as ${chosenName || chosen}?`}
              why="the review is the scholar's own, on the version shown above; the platform neither agrees nor leans either way"
              options={[
                { id: 'agrees', label: 'Agrees', differs: 'recorded as agreeing with the version shown, under the scholar\'s name and date', undo: 'a later review can say otherwise; every review stays recorded' },
                ...(sentences.length > 0 && sentences.length <= MOST_SENTENCES ? [{ id: 'corrected', label: 'Corrected', differs: `the ${sentences.length} sentence(s) typed above become the next version, by the scholar`, undo: 'every earlier version stays; a later review can correct it again' }] : []),
                { id: 'does_not_agree', label: 'Does not agree', differs: 'recorded as not agreeing with the version shown, under the scholar\'s name and date', undo: 'a later review can say otherwise; every review stays recorded' },
              ]}
              onChoose={id => void review(id as Verdict)} onNotNow={() => setDeciding(false)} />
          )}
        </div>
      )}
      {msg && <p role="status" data-testid="scholar-ai-answers-msg" className="text-xs text-ink-secondary mt-2">{msg}</p>}
    </Card></div>
  );
};

export default AIAnswersForReview;
