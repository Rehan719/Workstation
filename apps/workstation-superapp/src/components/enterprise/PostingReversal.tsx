// W1803 (P5.9 clause 3, the Owner's ruling of 2026-10-12) - CORRECTION BY REVERSAL, on the ledger card. GET
// /api/v1/economy/ledger/{vsb_id} gives the postings with their identifiers, each saying whether it was reversed (and
// by which posting) and whether it can be, and how many postings were made before postings carried an identifier.
// "Correct by reversal" asks through AskPerson, the posting's identifier typed back: a reversal cannot be undone (P5.14
// clause 6). The ask is held at Change Control for an administrator's decision; asked again after approval, one contra
// posting is made, naming the posting, the reason and who asked. Every sentence and refusal drawn is the server's; a
// failed read is said and never drawn as no postings.
import React, { useEffect, useRef, useState } from 'react';
import { apiJson, errorMessage } from '../../lib/api';
import { AskPerson } from '../AskPerson';
import { QuestionHere, ROW_BUTTON } from './QuestionHere';

export interface Posting {
  posting_id: string; ts: string; debit: string; credit: string; amount: number; memo: string; source?: string;
  reverses?: string; reason?: string; requested_by?: string; reversed_by?: string; reversible: boolean;
}
export interface PostingsRead {
  recent: Posting[]; with_id: number; without_id: { count: number; said: string | null }; basis: string;
}
interface Answer { state: string; posting_id: string; posted: boolean; note: string; cca_id?: string | null }

export const PostingReversal: React.FC<{ vsbId: string }> = ({ vsbId }) => {
  const [postings, setPostings] = useState<PostingsRead | null>(null);
  const [readError, setReadError] = useState('');
  const [asking, setAsking] = useState<Posting | null>(null);
  const [reason, setReason] = useState('');
  const [answer, setAnswer] = useState<Answer | null>(null);
  const [refused, setRefused] = useState('');
  const url = `/api/v1/economy/ledger/${encodeURIComponent(vsbId)}`;
  const urlRef = useRef(url);
  urlRef.current = url;

  const read = async (issuedFor: string) => {
    try {
      const r = await apiJson<{ postings?: PostingsRead }>(issuedFor);
      if (issuedFor !== urlRef.current) return;
      if (!r?.postings) throw new Error('the ledger answer carried no postings');
      setPostings(r.postings); setReadError('');
    } catch (e) {
      if (issuedFor !== urlRef.current) return;
      setPostings(null); setReadError(errorMessage(e));
    }
  };

  useEffect(() => {
    setPostings(null); setReadError(''); setAsking(null); setReason(''); setAnswer(null); setRefused('');
    read(url);
  }, [url]);

  const reverse = async (p: Posting) => {
    const issuedFor = url;
    setRefused(''); setAnswer(null);
    try {
      const a = await apiJson<Answer>(
        `/api/v1/economy/${encodeURIComponent(vsbId)}/postings/${encodeURIComponent(p.posting_id)}/reverse`,
        { method: 'POST', body: { reason } });
      if (issuedFor !== urlRef.current) return;
      setAnswer(a); setReason('');
      await read(issuedFor);
    } catch (e) {
      if (issuedFor !== urlRef.current) return;
      setRefused(errorMessage(e));
    }
  };

  return (
    <div data-testid="posting-reversal" className="mt-4 space-y-2">
      <h4 className="text-xs font-semibold text-ink-muted">Postings, and correcting one by reversal</h4>
      {readError ? (
        <p data-testid="postings-unread" role="alert" className="text-xs font-bold text-warn">
          Could not read this entity's postings — {readError}
        </p>
      ) : !postings ? (
        <p className="text-xs text-ink-muted">Reading this entity's postings…</p>
      ) : (
        <>
          {postings.without_id.said && (
            <p data-testid="postings-without-id" className="text-xs text-ink-muted">{postings.without_id.said}</p>
          )}
          <ul className="space-y-1">
            {postings.recent.map(p => (
              <li key={p.posting_id} data-testid={`posting-${p.posting_id}`} className="text-xs text-ink-secondary">
                <span className="font-mono">{p.posting_id}</span> · Dr {p.debit} / Cr {p.credit} · {p.amount} WST · {p.memo}
                {p.reverses && <span data-testid={`posting-reverses-${p.posting_id}`} className="block text-ink-muted">Reverses {p.reverses}: {p.reason} (asked by {p.requested_by})</span>}
                {p.reversed_by && <span data-testid={`posting-reversed-by-${p.posting_id}`} className="block text-ink-muted">Reversed by {p.reversed_by}</span>}
                {p.reversible && (
                  <button type="button" data-testid={`reverse-${p.posting_id}`} onClick={() => { setAsking(p); setAnswer(null); setRefused(''); }}
                    className={ROW_BUTTON}>Correct by reversal</button>
                )}
                {asking?.posting_id === p.posting_id && (
                  <QuestionHere>
                    <label className="block text-xs text-ink-muted">
                      Why was posting {asking.posting_id} wrong?
                      <textarea aria-label={`Why was posting ${asking.posting_id} wrong?`} data-testid="reversal-reason" value={reason}
                        onChange={e => setReason(e.target.value)}
                        className="block w-full mt-1 text-xs bg-surface border border-subtle rounded-lg p-2 text-ink-secondary" />
                    </label>
                    <AskPerson
                      question={`Reverse posting ${asking.posting_id}?`}
                      kind="confirmation"
                      options={[
                        { id: 'reverse', label: 'Ask for the reversal',
                          differs: ('files a hold at Change Control for an administrator\'s decision; once it is approved, asking '
                            + 'again makes one contra posting that names this one, your reason and who asked. Nothing already '
                            + 'posted is changed'),
                          undo: 'a reversal cannot be undone: if the posting was right after all, post that movement again' },
                        { id: 'keep', label: 'Keep the posting', differs: 'nothing is filed and nothing is posted',
                          undo: 'there is nothing to undo', recommended: true },
                      ]}
                      typeBack={{ optionId: 'reverse', text: asking.posting_id,
                        label: `Type the posting's identifier (${asking.posting_id}) to ask for its reversal` }}
                      onChoose={id => { const p = asking; setAsking(null); if (id === 'reverse' && p) void reverse(p); }} />
                  </QuestionHere>
                )}
              </li>
            ))}
          </ul>
        </>
      )}
      {answer && <p data-testid="reversal-answer" className="text-xs text-ink-secondary">{answer.note}</p>}
      {refused && <p data-testid="reversal-refused" role="alert" className="text-xs font-bold text-warn">{refused}</p>}
    </div>
  );
};

export default PostingReversal;
