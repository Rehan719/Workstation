import React, { useState } from 'react';
import { ApiError, apiJson, errorMessage } from '../../lib/api';

//  W1905 (P6.3 clause 6) - "EXPLAIN THIS PASSAGE". A learner's request is sent to the server, which keeps it (after
//  their opt-in) as their own request and answers "requested" until a scholar on the roster approves an explanation
//  of that verse; only then is the explanation drawn, in the exact text the scholar approved, with the scholar's name
//  and date. Nothing here writes or composes an explanation, and nothing is shown before the server says it is approved.
export type Explanation = { lesson: string; passage: string; version: number; body: string; approved: string };
export type ExplainAnswer = { id: string; passage: string; asked_at?: string; state: 'requested' | 'answered';
  said: string; explanations: Explanation[] };

const said = (e: unknown) => (e instanceof ApiError ? e.detail : errorMessage(e));

export const ApprovedExplanations: React.FC<{ items: Explanation[] }> = ({ items }) => (
  <>
    {items.map(x => (
      <figure key={`${x.lesson}-${x.passage}-${x.version}`} data-testid="explanation-approved" className="text-xs text-ink-secondary mt-1">
        <blockquote className="whitespace-pre-line">{x.body}</blockquote>
        <figcaption data-testid="explanation-approved-by" className="text-xs text-ink-muted">{x.passage} · {x.approved}</figcaption>
      </figure>
    ))}
  </>
);

export const ExplainRequest: React.FC<{ passage: string; request?: ExplainAnswer | null }> = ({ passage, request }) => {
  const [answer, setAnswer] = useState<ExplainAnswer | null>(request ?? null);
  const [msg, setMsg] = useState('');
  const [busy, setBusy] = useState(false);
  const ask = async () => {
    setBusy(true); setMsg('');
    try {
      const r = await apiJson<{ request: ExplainAnswer }>('/api/v1/qep/explanation-requests', { method: 'POST', body: { passage } });
      setAnswer(r.request);
    } catch (e) { setMsg(said(e)); }
    setBusy(false);
  };
  return (
    <div data-testid="explain-request" className="mt-1">
      {!answer && (
        <button type="button" data-testid="explain-request-ask" disabled={busy} onClick={() => void ask()}
          className="text-xs underline text-ink-secondary">Explain this passage ({passage})</button>
      )}
      {answer && <p role="status" data-testid="explain-request-said" className="text-xs text-ink-muted">{answer.said}</p>}
      {answer && answer.state === 'answered' && <ApprovedExplanations items={answer.explanations} />}
      {msg && <p role="alert" data-testid="explain-request-msg" className="text-xs text-warn">{msg}</p>}
    </div>
  );
};
