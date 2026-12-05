// W1825 (merged round M45, P5.1's ACCEPT, the summary) - THE ONE-TENANT JOURNEY'S SUMMARY, STAGE BY STAGE.
//
// The server reads each stage of a journey back from the store it was written to (the journey's record, the entity, its
// deliverables and the version accepted, the price recomputed from the declared cost, the sale's receipts, the shipped
// body, the export, the cycles) and says what each produced and what served it, or "produced nothing" with the reason
// (GET /api/v1/genesis/journey/{id}/summary). This panel draws that answer and nothing else: every sentence and figure
// shown is the server's, computed when it was read; "Read again" asks for it afresh, since the later stages happen on
// other pages. A summary that could not be read is said as not read, never drawn as a journey that produced nothing.
import React, { useEffect, useRef, useState } from 'react';
import { bodyOrNull } from '../lib/api';

type Stage = {
  stage: string; title: string; produced: boolean; what: string; served_by_said: string | null; store: string;
};
type Summary = { journey_id: string; stages: Stage[]; figures: Record<string, unknown>; basis: string; computed_at: string };

async function said(r: Response): Promise<string> {
  try {
    const b = await r.json();
    const d = b?.detail;
    return typeof d === 'string' ? d : `the server answered ${r.status} with no reason`;
  } catch {
    return `the server answered ${r.status} with no reason`;
  }
}

export const JourneySummary: React.FC<{ journeyId: string }> = ({ journeyId }) => {
  const [summary, setSummary] = useState<Summary | null>(null);
  const [unread, setUnread] = useState('');
  const asked = useRef(journeyId);
  asked.current = journeyId;

  const read = async (id: string) => {
    try {
      const r = await fetch(`/api/v1/genesis/journey/${encodeURIComponent(id)}/summary`);
      if (asked.current !== id) return;
      if (!r.ok) { setSummary(null); setUnread(`The summary could not be read: ${await said(r)}`); return; }
      const b = await bodyOrNull<Summary>(r);
      if (asked.current !== id) return;
      if (b === null || !Array.isArray(b?.stages)) { setSummary(null); setUnread('The summary could not be read: the server\'s answer listed no stages.'); return; }
      setSummary(b); setUnread('');
    } catch {
      if (asked.current === id) { setSummary(null); setUnread('The summary could not be read: the backend did not answer.'); }
    }
  };
  useEffect(() => { setSummary(null); setUnread(''); if (journeyId) read(journeyId); }, [journeyId]);

  return (
    <div data-testid="journey-summary" className="p-4 rounded-xl border border-slate-800 bg-slate-950 space-y-2">
      <div className="flex items-center justify-between gap-3 flex-wrap">
        <h4 className="text-[10px] font-black uppercase tracking-widest text-slate-400">What this journey produced, stage by stage</h4>
        <button type="button" data-testid="journey-summary-reread" onClick={() => read(journeyId)}
          className="text-[10px] font-bold text-slate-400 underline">Read again</button>
      </div>
      {unread && <p role="alert" data-testid="journey-summary-unread" className="text-[10px] font-bold text-amber-400/90">{unread}</p>}
      {summary && (
        <>
          <ol className="space-y-1.5">
            {summary.stages.map(s => (
              <li key={s.stage} data-testid={`journey-summary-stage-${s.stage}`} className="text-[10px] leading-relaxed">
                <span className="font-black text-white">{s.title}: </span>
                <span className={s.produced ? 'text-slate-300' : 'text-amber-400/90'}>{s.what}</span>
                {s.produced && s.served_by_said && <span className="text-slate-500"> · served by {s.served_by_said}</span>}
              </li>
            ))}
          </ol>
          <p data-testid="journey-summary-basis" className="text-[9px] text-slate-500 leading-relaxed">{summary.basis} Read at {summary.computed_at}.</p>
        </>
      )}
    </div>
  );
};
