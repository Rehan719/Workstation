// W2203 (merged round R02; P9.3 clauses 4-5) - AN ENTITY'S ORGANISATION VIEW, drawn from GET /api/v1/org/{vsb_id}/view
// alone: its seats (a person's by display label and state, an AI seat as a platform resource, a vacant seat as vacant),
// each AI seat by its role key with what it can run as the capability census says it (registered and executable, the
// census's own values, never raised), open assignments by seat ("no assignments yet" until assignments exist),
// vacancies, and service identities in a list of their own, never as seats. Every block says where it was read. No
// chart of people, no score and no rank. A refusal (404 for a non-member, 423 for the hold) is said in the server's own
// words and nothing is drawn.
import React, { useEffect, useRef, useState } from 'react';
import { apiJson, errorMessage } from '../../lib/api';

export interface OrgFact { fact: string; on: string; by: string; reason_kind: string | null }
export interface OrgSeat {
  seat_id: string; title: string; filled_by: 'person' | 'platform resource' | 'vacant'; label: string | null;
  state: string | null; terms: { state: string; history: OrgFact[] } | null;
}
export interface OrgRun { capability: string; registered: boolean | string; executable: boolean | string; basis: string }
export interface OrgAi { seat_id: string; role_key: string; said: string; what_it_can_run: OrgRun[] }
//  G136c (FU-3217) - each row as G111's view says it ("service identity: entity", "... ivva", "... {role}"), never a seat
export interface OrgIdentity { said: string; kind?: string; revoked?: boolean; seat?: boolean; counted_as_person?: boolean }
export interface OrgView {
  vsb_id: string; seats: OrgSeat[]; ai_resources: OrgAi[];
  assignments_by_seat: string | Record<string, { open: number; overdue: number }>;
  vacancies: number; service_identities: OrgIdentity[]; basis: Record<string, string>;
}

const said = (v: boolean | string) => (typeof v === 'boolean' ? (v ? 'yes' : 'no') : v);

export const OrganisationView: React.FC<{ vsbId: string }> = ({ vsbId }) => {
  const [view, setView] = useState<OrgView | null>(null);
  const [readError, setReadError] = useState('');
  const url = `/api/v1/org/${encodeURIComponent(vsbId)}/view`;
  const urlRef = useRef(url);
  urlRef.current = url;

  useEffect(() => {
    setView(null); setReadError('');
    const issuedFor = url;
    apiJson<OrgView>(issuedFor)
      .then(r => { if (issuedFor === urlRef.current) setView(r); })
      .catch(e => { if (issuedFor === urlRef.current) setReadError(errorMessage(e)); });
  }, [url]);

  const head = 'text-xs font-semibold text-accent-2';
  const basis = 'text-xs text-ink-muted leading-relaxed';
  const cell = 'p-2 text-xs text-ink-secondary align-top';
  return (
    <div data-testid="organisation-view" className="space-y-4">
      <h4 className={head}>This entity's organisation</h4>
      {readError ? (
        <p data-testid="org-view-unread" role="alert" className="text-xs font-bold text-warn leading-relaxed">
          Could not read this entity's organisation — {readError}
        </p>
      ) : !view ? (
        <p className="text-xs text-ink-muted">Reading this entity's organisation…</p>
      ) : (
        <>
          <section aria-labelledby="org-seats-h" className="space-y-2">
            <h5 id="org-seats-h" className={head}>Seats</h5>
            <table data-testid="org-seats-table" className="w-full border border-subtle rounded-xl">
              <caption className="sr-only">Every seat of this entity and what fills it</caption>
              <thead>
                <tr className="text-left text-xs uppercase tracking-widest text-ink-muted">
                  <th scope="col" className="p-2">Seat</th>
                  <th scope="col" className="p-2">Filled by</th>
                  <th scope="col" className="p-2">Who or what</th>
                  <th scope="col" className="p-2">State</th>
                </tr>
              </thead>
              <tbody>
                {view.seats.map(s => {
                  const ai = view.ai_resources.find(a => a.seat_id === s.seat_id);
                  return (
                    <tr key={s.seat_id} data-testid={`org-seat-${s.seat_id}`} className="border-t border-subtle">
                      <th scope="row" className="p-2 text-xs font-black text-ink text-left align-top">{s.title}</th>
                      <td className={s.filled_by === 'vacant' ? 'p-2 text-xs font-black uppercase text-warn align-top' : cell}>{s.filled_by}</td>
                      <td className={cell}>{s.filled_by === 'person' ? s.label : ai ? ai.said : ''}</td>
                      <td className={cell}>
                        {s.state ?? ''}
                        {s.terms && s.terms.history.length > 0 && (
                          <ul className="text-xs text-ink-muted list-disc pl-4">
                            {s.terms.history.map((f, i) => <li key={i}>{f.fact} on {f.on}, by the {f.by}</li>)}
                          </ul>
                        )}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
            <p data-testid="org-basis-seats" className={basis}>{view.basis.seats}</p>
            <p data-testid="org-basis-terms" className={basis}>{view.basis.terms}</p>
            <p data-testid="org-vacancies" className="text-xs font-semibold text-ink-secondary">
              {view.vacancies} of {view.seats.length} seats vacant
            </p>
            <p className={basis}>{view.basis.vacancies}</p>
          </section>

          <section aria-labelledby="org-ai-h" data-testid="org-ai-resources" className="space-y-2">
            <h5 id="org-ai-h" className={head}>AI seats and what each acts through, as the capability census reads it</h5>
            {view.ai_resources.map(a => (
              <div key={a.seat_id} data-testid={`org-ai-${a.seat_id}`} className="p-3 rounded-xl bg-surface border border-subtle space-y-1">
                <p className="text-xs text-ink">{a.said} <span className="text-ink-muted">(role key {a.role_key})</span></p>
                <table className="w-full">
                  <caption className="sr-only">What {a.role_key} acts through, as the capability census reads it</caption>
                  <thead>
                    <tr className="text-left text-xs uppercase tracking-widest text-ink-muted">
                      <th scope="col" className="p-2">Capability</th>
                      <th scope="col" className="p-2">Registered</th>
                      <th scope="col" className="p-2">Executable</th>
                    </tr>
                  </thead>
                  <tbody>
                    {a.what_it_can_run.map(c => (
                      <tr key={c.capability} className="border-t border-subtle">
                        <th scope="row" className="p-2 text-xs text-ink-secondary text-left font-normal align-top">{c.capability}</th>
                        <td className={cell}>{said(c.registered)}</td>
                        <td className={cell}>{said(c.executable)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ))}
            <p data-testid="org-basis-ai" className={basis}>{view.basis.ai_resources}</p>
          </section>

          <section aria-labelledby="org-assign-h" className="space-y-1">
            <h5 id="org-assign-h" className={head}>Open assignments by seat</h5>
            <p data-testid="org-assignments" className="text-xs text-ink-secondary">
              {typeof view.assignments_by_seat === 'string'
                ? view.assignments_by_seat
                : Object.entries(view.assignments_by_seat).map(([sid, n]) => `${sid}: ${n.open} open, ${n.overdue} overdue`).join('; ')}
            </p>
            <p className={basis}>{view.basis.assignments_by_seat}</p>
          </section>

          <section aria-labelledby="org-service-h" data-testid="org-service-identities" className="space-y-1">
            <h5 id="org-service-h" className={head}>Service identities</h5>
            {view.service_identities.length > 0 && (
              <ul className="text-xs text-ink-secondary list-disc pl-4">
                {view.service_identities.map((p, i) => <li key={i}>{p.said}{p.revoked ? ' (revoked)' : ''}</li>)}
              </ul>
            )}
            <p className={basis}>{view.basis.service_identities}</p>
          </section>
        </>
      )}
    </div>
  );
};
