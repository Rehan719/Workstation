// G193 (FU-3554) - THE OTHER BOOKS, beside the postings: payouts, the Owner's share, recognised events, a venture's returns and sales.
// GET /api/v1/economy/{vsb_id}/books/entries gives the newest entries, which are reversed and which can be, and, in its own words, how many were
// made before they had an id and stay as they are. A reversal is asked through AskPerson with the entry's id typed back; it is held for an
// administrator, and asked again after approval it makes one opposite entry. Every sentence and refusal drawn is the server's.
import React, { useEffect, useRef, useState } from 'react';
import { apiJson, errorMessage } from '../../lib/api';
import { AskPerson } from '../AskPerson';
import { QuestionHere, ROW_BUTTON } from './QuestionHere';

export interface BookEntry {
  book: string; entry_id: string; at: string | null; amount_wst: number; what: string; reversed_by: string | null; reversible: boolean;
  why_not?: string; unfinished?: boolean;
}
export interface BooksRead {
  entries: BookEntry[]; count: number; without_id: { book: string; count: number; said: string }[];
  pay_runs: { run_id: string; lines: number; reversed: string[]; said: string }[];
}

export const BookReversal: React.FC<{ vsbId: string }> = ({ vsbId }) => {
  const [books, setBooks] = useState<BooksRead | null>(null);
  const [readError, setReadError] = useState('');
  const [asking, setAsking] = useState<BookEntry | null>(null);
  const [reason, setReason] = useState('');
  const [note, setNote] = useState('');
  const [refused, setRefused] = useState('');
  const base = `/api/v1/economy/${encodeURIComponent(vsbId)}/books`;
  const baseRef = useRef(base);
  baseRef.current = base;

  const read = async (issuedFor: string) => {
    try {
      const r = await apiJson<BooksRead>(`${issuedFor}/entries`);
      if (issuedFor !== baseRef.current) return;
      if (!Array.isArray(r?.entries)) throw new Error('the answer carried no entries');
      setBooks(r); setReadError('');
    } catch (e) {
      if (issuedFor !== baseRef.current) return;
      setBooks(null); setReadError(errorMessage(e));
    }
  };

  useEffect(() => {
    setBooks(null); setReadError(''); setAsking(null); setReason(''); setNote(''); setRefused('');
    read(base);
  }, [base]);

  const reverse = async (e: BookEntry) => {
    const issuedFor = base;
    setRefused(''); setNote('');
    try {
      const a = await apiJson<{ note: string }>(`${base}/${e.book}/${encodeURIComponent(e.entry_id)}/reverse`,
        { method: 'POST', body: { reason } });
      if (issuedFor !== baseRef.current) return;
      setNote(a.note); setReason('');
      await read(issuedFor);
    } catch (err) {
      if (issuedFor !== baseRef.current) return;
      setRefused(errorMessage(err));
    }
  };

  return (
    <div data-testid="book-reversal" className="mt-4 space-y-2">
      <h4 className="text-xs font-semibold text-ink-muted">The other books, and correcting an entry by reversal</h4>
      {readError ? (
        <p data-testid="books-unread" role="alert" className="text-xs font-bold text-warn">
          Could not read this entity's other books — {readError}
        </p>
      ) : !books ? (
        <p className="text-xs text-ink-muted">Reading this entity's other books…</p>
      ) : (
        <>
          {books.without_id.map(o => (
            <p key={o.book} data-testid={`books-without-id-${o.book}`} className="text-xs text-ink-muted">{o.said}</p>
          ))}
          {books.count === 0 && <p data-testid="books-empty" className="text-xs text-ink-muted">These books hold no entry.</p>}
          {books.count > books.entries.length && (
            <p className="text-xs text-ink-muted">The newest {books.entries.length} of {books.count} entries.</p>
          )}
          <ul className="space-y-1">
            {books.entries.map(e => (
              <li key={`${e.book}:${e.entry_id}`} data-testid={`book-${e.entry_id}`} className="text-xs text-ink-secondary">
                <span className="font-mono">{e.entry_id}</span> · {e.what} · {e.amount_wst} WST
                {e.reversed_by && !e.unfinished && <span className="block text-ink-muted">Reversed by {e.reversed_by}</span>}
                {e.unfinished && (
                  <span className="block font-semibold text-warn">
                    The reversal was begun by {e.reversed_by} and is not finished: one book still lacks its entry.
                  </span>
                )}
                {e.why_not && <span className="block text-ink-muted">Not reversed here: {e.why_not}</span>}
                {e.reversible && (
                  <button type="button" data-testid={`reverse-entry-${e.entry_id}`}
                    onClick={() => { setAsking(e); setNote(''); setRefused(''); }}
                    className={ROW_BUTTON}>{e.unfinished ? 'Finish the reversal' : 'Correct by reversal'}</button>
                )}
                {asking?.book === e.book && asking.entry_id === e.entry_id && (
                  <QuestionHere>
                    <label className="block text-xs text-ink-muted">
                      Why was entry {asking.entry_id} wrong?
                      <textarea aria-label={`Why was entry ${asking.entry_id} wrong?`} data-testid="entry-reversal-reason" value={reason}
                        onChange={e => setReason(e.target.value)}
                        className="block w-full mt-1 text-xs bg-surface border border-subtle rounded-lg p-2 text-ink-secondary" />
                    </label>
                    <AskPerson
                      question={`Reverse entry ${asking.entry_id}?`}
                      kind="confirmation"
                      options={[
                        { id: 'reverse', label: 'Ask for the reversal',
                          differs: ('files a hold at Change Control for an administrator\'s decision; once it is approved, asking '
                            + 'again makes one opposite entry in each book that holds a side of this one. Nothing already kept is changed'),
                          undo: 'a reversal cannot be undone: if the entry was right after all, make it again' },
                        { id: 'keep', label: 'Keep the entry', differs: 'nothing is filed and nothing is changed',
                          undo: 'there is nothing to undo', recommended: true },
                      ]}
                      typeBack={{ optionId: 'reverse', text: asking.entry_id,
                        label: `Type the entry's identifier (${asking.entry_id}) to ask for its reversal` }}
                      onChoose={id => { const e = asking; setAsking(null); if (id === 'reverse' && e) void reverse(e); }} />
                  </QuestionHere>
                )}
              </li>
            ))}
            {books.pay_runs.map(r => (
              <li key={r.run_id} data-testid={`book-run-${r.run_id}`} className="text-xs text-ink-secondary">
                <span className="font-mono">{r.run_id}</span> · a released pay run · {r.reversed.length} of {r.lines} lines reversed
                <span className="block text-ink-muted">{r.said}</span>
              </li>
            ))}
          </ul>
        </>
      )}
      {note && <p data-testid="entry-reversal-answer" className="text-xs text-ink-secondary">{note}</p>}
      {refused && <p data-testid="entry-reversal-refused" role="alert" className="text-xs font-bold text-warn">{refused}</p>}
    </div>
  );
};

export default BookReversal;
