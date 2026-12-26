// G147 (P18.18; FU-3240) - AN ENTITY'S OWN IVVA, ON THE ENTITY'S OWN PAGE. The card GET /api/v1/org/{vsb_id}/ivva
// answers (G130) and nothing else: its readiness as counts of its own checks, the latest state of each with its evidence
// class and honest label, its holds by construction, what MAY apply, and the review requests prepared for its owner with
// each question's own words. It reads only: no control here starts a run, sets the switch or records a request as sent;
// those stay the owner's acts at their own routes. Every sentence of status is the server's. Only the entity's owner is
// answered; anyone else is told what the server told them.
import React, { useEffect, useState } from 'react';
import { apiJson, errorMessage } from '../../lib/api';

interface CheckRow { check: string; state: string; class: string | null; found: number | null }
interface Question { id: string; asks: string; activity?: string; obligation?: string }
interface Request { id: string; state: string; heading: string; professional_kind: string; questions: (Question | string)[] }
export interface IvvaCard {
  seat_set: { state: string };
  readiness: { checks: CheckRow[]; ran: number; with_findings: number; not_run: string[]; said: string };
  switch: { on: boolean; said: string };
  checks: { id: string; what: string }[];
  runs: { id: string; check: string; state: string; label?: string | null; said?: string | null }[];
  holds_by_construction: { hold: string; said: string }[];
  may_apply: { row: string; activity: string; because: string; said: string }[];
  said: string;
  review_requests: Request[];
  sent: string;
  verified: string;
}

const list = 'text-xs text-ink-secondary list-disc pl-4 space-y-1';

export const EntityIvvaCard: React.FC<{ vsbId: string }> = ({ vsbId }) => {
  const [card, setCard] = useState<IvvaCard | null>(null);
  const [unread, setUnread] = useState('');

  useEffect(() => {
    let current = true;
    setCard(null); setUnread('');
    apiJson<IvvaCard>(`/api/v1/org/${encodeURIComponent(vsbId)}/ivva`)
      .then(r => { if (current) setCard(r); })
      .catch(e => { if (current) setUnread(errorMessage(e)); });
    return () => { current = false; };
  }, [vsbId]);

  const what = (id: string) => card?.checks.find(c => c.id === id)?.what ?? id;
  const lastRun = (id: string) => [...(card?.runs ?? [])].reverse().find(r => r.check === id);
  return (
    <section aria-labelledby="entity-ivva-h" data-testid="entity-ivva" className="space-y-3">
      <h4 id="entity-ivva-h" className="text-xs font-semibold text-accent-2">This entity's own verification (IVVA)</h4>
      {unread ? (
        <p data-testid="entity-ivva-unread" role="alert" className="text-xs font-bold text-warn leading-relaxed">
          Could not read this entity's own verification — {unread}
        </p>
      ) : card === null ? (
        <p role="status" className="text-xs text-ink-muted">Reading this entity's own verification…</p>
      ) : (
        <>
          <p data-testid="entity-ivva-readiness" className="text-xs text-ink leading-relaxed">
            {card.readiness.ran} of its checks ran; {card.readiness.with_findings} with findings; {card.readiness.not_run.length} not run. This is {card.readiness.said}.
          </p>
          <p className="text-xs text-ink-secondary leading-relaxed">Its seats: {card.seat_set.state}. Its schedule is {card.switch.said}.</p>
          <ul data-testid="entity-ivva-checks" aria-label="Its checks" className={list}>
            {card.readiness.checks.map(c => {
              const run = lastRun(c.check);
              return (
                <li key={c.check} className="break-words">
                  {what(c.check)}: <strong className="text-ink">{c.state}</strong>
                  {c.state === 'ran' && ` (${c.class}: ${run?.label ?? 'no label'}; ${c.found} found)`}
                  {c.state !== 'ran' && run?.said ? ` (${run.said})` : ''}
                </li>
              );
            })}
          </ul>
          <p data-testid="entity-ivva-verified" className="text-xs font-semibold text-warn leading-relaxed">{card.verified}</p>
          <h5 className="text-xs font-semibold text-ink">Held by construction</h5>
          <ul data-testid="entity-ivva-holds" className={list}>
            {card.holds_by_construction.map(h => <li key={h.hold}>{h.hold}: {h.said}</li>)}
          </ul>
          <h5 className="text-xs font-semibold text-ink">What may apply</h5>
          <p className="text-xs text-ink-muted leading-relaxed">{card.said}</p>
          <ul data-testid="entity-ivva-may-apply" className={list}>
            {card.may_apply.length === 0 && <li>Its record indicates none.</li>}
            {card.may_apply.map(m => <li key={m.row} className="break-words">{m.activity}: {m.said}, because {m.because}</li>)}
          </ul>
          <h5 className="text-xs font-semibold text-ink">Review requests prepared for you</h5>
          <p data-testid="entity-ivva-sent" className="text-xs text-ink-muted leading-relaxed">{card.sent}</p>
          <ul data-testid="entity-ivva-requests" className={list}>
            {card.review_requests.length === 0 && <li>None is prepared.</li>}
            {card.review_requests.map(r => (
              <li key={r.id} className="break-words">
                {r.heading}. For {r.professional_kind}; {r.state}.
                <ul className="list-[circle] pl-4 space-y-1">
                  {r.questions.map((q, i) => typeof q === 'string' ? <li key={i}>{q}</li> : (
                    <li key={q.id}>{q.asks} The activity: {q.activity}. The obligation: {q.obligation}.</li>
                  ))}
                </ul>
              </li>
            ))}
          </ul>
        </>
      )}
    </section>
  );
};
