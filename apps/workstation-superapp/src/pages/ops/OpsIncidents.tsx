// W2106 + W2107 (P8.7; merged round G06, absorbing A04) - THE INCIDENTS PANEL on the Operations page, for an administrator
// only (agentic_core/ops/incidents.py; GET /api/v1/ops/incidents).
//
// Each incident is the server's record: its service, failure class, severity, priority (a word from the stated table,
// never a score), its state and its four facts kept apart - responded, acted, recovered, confirmed - each said as
// recorded or "not recorded". A parked incident says it waits for the Owner and is never shown as resolved. Each problem
// says its state in the server's words ("fixed in tree, not deployed" until the Owner's deploy is recorded). The panel
// composes nothing and has no control: links only. A session that is not an administrator's is shown nothing and
// reads nothing.
import React, { useEffect, useState } from 'react';

import { apiJson, errorMessage } from '../../lib/api';
import { whoami } from '../../lib/auth';
import { seesAdminPages } from '../../lib/roles';

export const INCIDENTS = '/api/v1/ops/incidents';
export const FACTS = ['responded', 'acted', 'recovered', 'confirmed'] as const;

export interface Fact { at: string; by: string; evidence?: string[] }
export interface Incident {
  id: string; service: string; failure_class: string; severity: string; priority: string; state: string;
  state_since?: string; event_count?: number; problem?: string | null; made_up?: boolean;
  facts: Partial<Record<(typeof FACTS)[number], Fact | null>>;
}
export interface Problem { id: string; service: string; failure_class: string; state: string; said: string; incidents: string[] }
export interface Listing {
  incidents: Incident[]; problems: Problem[]; not_assessed?: string; basis?: string;
  counts?: Record<string, number>;
}

const FactLine: React.FC<{ name: string; fact?: Fact | null }> = ({ name, fact }) => (
  <span data-testid={`ops-incident-fact-${name}`} className="text-[10px] text-slate-400">
    {name}: {fact ? `${fact.at}` : 'not recorded'}
  </span>
);

const Row: React.FC<{ inc: Incident }> = ({ inc }) => (
  <li data-testid="ops-incident" data-incident={inc.id} className="space-y-0.5">
    <a href={`${INCIDENTS}?incident_id=${inc.id}`} className="text-xs text-white underline decoration-slate-600 hover:text-highlight">
      {inc.failure_class} on {inc.service}
    </a>
    <span className="ml-2 text-[10px] text-slate-400">
      {inc.severity}, {inc.priority}, {inc.event_count ?? 0} event(s)
    </span>
    <div data-testid="ops-incident-state" className="text-[10px] text-slate-300">
      {inc.state === 'parked_for_owner' ? 'parked for the Owner (not resolved)' : inc.state}
      {inc.state_since ? ` since ${inc.state_since}` : ''}
    </div>
    <div className="flex flex-wrap gap-x-3">{FACTS.map(f => <FactLine key={f} name={f} fact={inc.facts?.[f]} />)}</div>
  </li>
);

export const OpsIncidents: React.FC = () => {
  const [admin, setAdmin] = useState<boolean | null>(null);
  const [data, setData] = useState<Listing | null>(null);
  const [said, setSaid] = useState('');

  useEffect(() => {
    let live = true;
    whoami().then(w => { if (live) setAdmin(seesAdminPages(w)); }).catch(() => { if (live) setAdmin(false); });
    return () => { live = false; };
  }, []);

  useEffect(() => {
    if (!admin) return;
    let live = true;
    apiJson(INCIDENTS)
      .then(b => { if (live) setData(b && typeof b === 'object' && 'incidents' in b ? (b as Listing) : null); })
      .catch(e => { if (live) setSaid(errorMessage(e)); });
    return () => { live = false; };
  }, [admin]);

  if (!admin) return null;

  return (
    <section data-testid="ops-incidents" className="p-4 rounded-2xl bg-slate-900 border border-slate-800 space-y-3">
      <h2 className="text-[10px] font-black uppercase tracking-[0.3em] text-slate-500">Incidents and problems</h2>
      {!data && (
        <p data-testid="ops-incidents-none" className="text-xs text-slate-400">
          {said ? `No incidents to show: ${said}` : 'Reading the incidents…'}
        </p>
      )}
      {data && (
        <div data-testid="ops-incidents-list" className="space-y-3">
          {data.basis && <p className="text-[9px] text-slate-500">{data.basis}</p>}
          {data.incidents.length === 0
            ? <p data-testid="ops-incidents-empty" className="text-xs text-slate-400">No incident is recorded.</p>
            : <ul className="space-y-2">{data.incidents.map(i => <Row key={i.id} inc={i} />)}</ul>}
          {data.problems.length > 0 && (
            <div className="space-y-1">
              <h3 className="text-[10px] font-black uppercase tracking-widest text-slate-400">Problems</h3>
              <ul className="space-y-0.5">
                {data.problems.map(p => (
                  <li key={p.id} data-testid="ops-problem" data-problem={p.id} className="text-xs text-white">
                    {p.failure_class} on {p.service}: <span data-testid="ops-problem-said">{p.said}</span>
                    <span className="ml-2 text-[10px] text-slate-500">({p.incidents.length} incident(s))</span>
                  </li>
                ))}
              </ul>
            </div>
          )}
          {data.not_assessed && <p data-testid="ops-incidents-not-assessed" className="text-[10px] text-slate-500">{data.not_assessed}</p>}
        </div>
      )}
    </section>
  );
};
