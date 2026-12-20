// W1745 and W1758 (merged round M18; P4.2) - what is kept of a signed-in person's questions on one page, seen and
// deleted by them: their own rows of the interaction log for the page's tools, whole, each with how many recall
// entries were made from it, one Delete on each and "Delete all of them" with a confirmation. The server's own
// sentences are shown: what was deleted, and what a delete does not touch. A failed read or delete is said in the
// server's words, never as an empty list. With sign-in off the route says nothing is kept, and the panel is not drawn
// (each form's own sentence before sign-in stays as it is).
import React, { useCallback, useEffect, useState } from 'react';
import { apiJson, errorMessage } from '../lib/api';
import { AskPerson } from './AskPerson';   // G58 (FU-2703) - a delete that cannot be undone is asked by its words

export type KeptRow = {
  id: string; when: string; agent: string; form: string; question: string; answer: string;
  question_length: number; answer_length: number; recall_entries: number;
};
export type KeptListed = {
  page: string; page_label: string; signed_in: boolean; rows: KeptRow[]; count: number; said: string;
  not_touched: string; question_basis?: string; religion_note?: string;
};

/** The route a page's kept questions are read from: the Law page's own, or the domain pages' one router. */
//  G58 (FU-2703) - the words the server asks typed back (agentic_core/api/_irreversible.py QUESTION_WORDS, QUESTIONS_WORDS)
export const QUESTION_WORDS = 'delete this question';
export const QUESTIONS_WORDS = 'delete my questions';
export const keptUrl = (page: string): string => (page === 'law' ? '/api/v1/law/kept' : `/api/v1/kept/${page}`);

export default function KeptQuestions({ page, title }: { page: string; title: string }) {
  const [listed, setListed] = useState<KeptListed | null>(null);
  const [readErr, setReadErr] = useState<string | null>(null);
  const [said, setSaid] = useState<string | null>(null);
  const [actErr, setActErr] = useState<string | null>(null);
  //  G58 (FU-2703) - the row being asked about ('all' for every row), whose delete waits for its words typed back
  const [asking, setAsking] = useState<string | null>(null);

  const load = useCallback(() => apiJson<KeptListed>(keptUrl(page)).then(
    d => { setListed(d); setReadErr(null); },
    e => { setListed(null); setReadErr(errorMessage(e)); }), [page]);
  useEffect(() => { load(); }, [load]);

  const forget = (id: string | null) => {
    setActErr(null);
    const words = id ? QUESTION_WORDS : QUESTIONS_WORDS;
    apiJson<{ said: string; not_touched: string }>((id ? `${keptUrl(page)}/${encodeURIComponent(id)}` : keptUrl(page))
      + `?confirm=${encodeURIComponent(words)}`,
      { method: 'DELETE' }).then(d => { setSaid(d.said); setAsking(null); return load(); },
      e => { setAsking(null); setActErr(errorMessage(e)); });
  };

  if (readErr) {
    return (
      <section data-testid="kept-questions">
        <h3 className="text-sm font-bold">{title}</h3>
        <p data-testid="kept-read-failed" className="text-xs text-warn">
          What is kept could not be read, so nothing is listed: {readErr}
        </p>
      </section>
    );
  }
  if (!listed) {
    return <section data-testid="kept-questions"><p data-testid="kept-loading" className="text-xs">Reading what is kept...</p></section>;
  }
  if (!listed.signed_in) return null;
  return (
    <section data-testid="kept-questions" className="space-y-2">
      <h3 className="text-sm font-bold">{title}</h3>
      <p data-testid="kept-said" className="text-xs text-ink-secondary">{listed.said}</p>
      {listed.question_basis && <p className="text-xs text-ink-muted">{listed.question_basis}</p>}
      {listed.religion_note && <p data-testid="kept-religion-note" className="text-xs text-ink-muted">{listed.religion_note}</p>}
      {listed.rows.length === 0
        ? <p data-testid="kept-empty" className="text-xs">Nothing of your questions here is kept.</p>
        : (
          <ul className="space-y-2">
            {listed.rows.map(r => (
              <li key={r.id} data-testid="kept-row" className="text-xs border border-subtle rounded p-2">
                <div className="text-ink-muted">{r.when} · {r.form} · question {r.question_length} characters, answer{' '}
                  {r.answer_length} characters · {r.recall_entries} recall entries</div>
                <details><summary>The kept question and answer</summary>
                  {/* the kept texts as data, in plain paragraphs (not composed answers rendered for reading: test_w1255) */}
                  <p data-testid="kept-question" className="text-xs break-words">{r.question}</p>
                  <p data-testid="kept-answer" className="text-xs break-words">{r.answer}</p>
                </details>
                <button data-testid="kept-delete" className="text-danger underline" onClick={() => setAsking(r.id)}>Delete</button>
              </li>
            ))}
          </ul>
        )}
      {listed.rows.length > 0 && !asking && (
        <button data-testid="kept-delete-all" className="text-xs text-danger underline" onClick={() => setAsking('all')}>Delete all of them</button>)}
      {asking && (
        <AskPerson question={asking === 'all' ? `Delete all ${listed.rows.length} of your kept questions here, and their recall entries?`
          : 'Delete this question, its answer and the recall entries made from it?'} kind="confirmation"
          options={[
            { id: 'delete', label: asking === 'all' ? 'Delete all of them' : 'Delete it',
              differs: 'the kept question and answer are overwritten in the log and the recall entries made from them are removed',
              undo: 'it cannot be undone: nothing is kept to restore them' },
            { id: 'keep', label: 'Keep them', differs: 'nothing changes', undo: 'there is nothing to undo', recommended: true },
          ]}
          typeBack={{ optionId: 'delete', text: asking === 'all' ? QUESTIONS_WORDS : QUESTION_WORDS,
            label: `Type "${asking === 'all' ? QUESTIONS_WORDS : QUESTION_WORDS}" to delete` }}
          onChoose={id => { if (id === 'delete') forget(asking === 'all' ? null : asking); else setAsking(null); }} />
      )}
      {said && <p data-testid="kept-done" className="text-xs text-ok">{said}</p>}
      {actErr && <p data-testid="kept-act-failed" className="text-xs text-warn">{actErr}</p>}
      <p data-testid="kept-not-touched" className="text-xs text-ink-muted">{listed.not_touched}</p>
    </section>
  );
}
