// W1674 - THE PERSON'S OWN FEEDBACK, on the Contribute page: each item they left (its text, the page, when), the
// AI-simulated label beside an AI tester's item, and what became of it in one state word (new, row drafted,
// duplicate, not a defect, for the Owner). The administrator's note is never shown here: the route does not send it.
import React, { useEffect, useState } from 'react';
import { apiJson, errorMessage } from '../lib/api';

type Item = {
  feedback_id: string; text: string; page: string; left_at: string; state: string;
  ai_simulated: boolean; label?: string; run?: string; steps?: number[]; role_label?: string | null;
};

export const MyFeedback: React.FC = () => {
  const [items, setItems] = useState<Item[] | null>(null);
  const [failed, setFailed] = useState('');

  useEffect(() => {
    let live = true;
    apiJson<{ feedback: Item[] }>('/api/v200/contribute/feedback')
      .then(r => { if (live) setItems(Array.isArray(r?.feedback) ? r.feedback : []); })
      .catch(e => { if (live) setFailed(errorMessage(e)); });
    return () => { live = false; };
  }, []);

  return (
    <section data-testid="my-feedback" className="space-y-3">
      <h4 className="text-xl font-black uppercase tracking-tight">Your feedback</h4>
      {failed && <p data-testid="my-feedback-failed" className="text-xs text-amber-400">Your feedback could not be read: {failed}</p>}
      {!failed && items === null && <p className="text-xs text-slate-500">Reading your feedback…</p>}
      {items !== null && items.length === 0 && (
        <p data-testid="my-feedback-none" className="text-xs text-slate-500">You have left no feedback.</p>
      )}
      {(items || []).map(it => (
        <div key={it.feedback_id} data-testid="my-feedback-item" className="rounded-xl border border-slate-800 p-3 space-y-1">
          <p className="text-xs text-slate-200 break-words">{it.text}</p>
          <p className="text-[10px] text-slate-500">{it.page || '(no page)'} · {it.left_at}</p>
          <p data-testid="my-feedback-state" className="text-[10px] text-slate-400">What became of it: {it.state}</p>
          {it.ai_simulated && (
            <p data-testid="my-feedback-label" className="text-[10px] text-amber-400">{it.label}</p>
          )}
        </div>
      ))}
    </section>
  );
};
