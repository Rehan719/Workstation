// W2215 (merged round G17 (R09); P9.13) - THE AI CEO'S OBSERVATIONS, IN COUNTS, to the entity's owner: vacant seats,
// assignments blocked or overdue, announcements awaiting acknowledgement, held meetings with no adopted minutes,
// knowledge past its review-by date. Each may be filed as a proposal (a commission of kind "organisation") for a person
// to decide; the AI CEO never acts on a person. Read from /api/v1/org/{vsb_id}/observations; to anyone but the owner the
// server answers as for nothing, and this panel then draws nothing.
import React, { useCallback, useEffect, useState } from 'react';
import { apiJson, errorMessage } from '../../lib/api';

interface Observation { kind: string; count: number | string; said: string; may_propose: boolean }
//  FU-2945 (merged round G71) - the latest scheduled reading, kept in the entity's own store, shown dated beside the
//  counts read now (counts only); absent until the scheduled job has run for this entity
interface Scheduled { kept: boolean; at?: string; counts?: Record<string, number>; said: string }
interface ObservationsAnswer { by: string; observations: Observation[]; never: string[]; scheduled?: Scheduled }

const head = 'text-xs font-semibold text-highlight';
const small = 'text-xs text-ink-muted leading-relaxed';
const act = 'text-xs font-bold text-accent underline disabled:text-ink-muted disabled:no-underline';

export const Observations: React.FC<{ vsbId: string }> = ({ vsbId }) => {
  const base = `/api/v1/org/${encodeURIComponent(vsbId)}/observations`;
  const [answer, setAnswer] = useState<ObservationsAnswer | null>(null);
  const [said, setSaid] = useState('');
  const load = useCallback(() => { apiJson<ObservationsAnswer>(base).then(setAnswer).catch(() => setAnswer(null)); }, [base]);
  useEffect(load, [load]);
  if (!answer) return null;
  return (
    <section aria-labelledby="observations-head" className="space-y-2 mt-6">
      <h3 id="observations-head" className={head}>Observations ({answer.by})</h3>
      <ul className="space-y-1">
        {answer.observations.map(o => (
          <li key={o.kind} className="text-xs text-ink-secondary">
            {o.said}
            {o.may_propose && (
              <button type="button" className={`${act} ms-2`} onClick={() => {
                setSaid('');
                apiJson<{ commission_id: string }>(`${base}/propose`, { method: 'POST', body: { kind: o.kind } })
                  .then(r => setSaid(`Proposed as commission ${r.commission_id}, for a person to decide.`)).catch(e => setSaid(errorMessage(e)));
              }}>Propose work</button>
            )}
          </li>
        ))}
      </ul>
      {answer.scheduled && (
        <div data-testid="observations-scheduled" className="rounded-lg border border-subtle p-2 space-y-1">
          <p className="text-xs font-bold text-ink">{answer.scheduled.said}</p>
          {answer.scheduled.kept && answer.scheduled.counts && (
            <ul className="text-xs text-ink-muted">
              {Object.entries(answer.scheduled.counts).map(([k, n]) => <li key={k}>{k.replace(/_/g, ' ')}: {n}</li>)}
            </ul>
          )}
        </div>
      )}
      <p className={small}>It never: {answer.never.join('; ')}.</p>
      <p role="status" aria-live="polite" className={small}>{said}</p>
    </section>
  );
};

export default Observations;
