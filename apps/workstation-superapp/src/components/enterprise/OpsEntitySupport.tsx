// G18 (W2116 + W2117, P8.15; merged round G18, absorbing A09) - THE SUPPORT PANEL in an entity owner's Cockpit
// (GET /api/v1/support/entity/{vsb_id}; agentic_core/api/support.py).
//
// The entity's support is its own: its tickets, its incidents with their states, the probes that cover its services
// (or the server's sentence that none does yet), its known errors, its consents with every read logged under them, and
// the fixes the platform offered it. The owner may consent for ONE incident (at most 30 days, 14 by default) and
// withdraw it; may accept or decline an offered fix, and apply an accepted one. Nothing here verifies a fix: another
// person does. Anyone but the owner is answered by the server as for an entity that does not exist, and the panel says
// only that it could not read the entity's support. No raw colour: palette names and tokens only.
import React, { useCallback, useEffect, useRef, useState } from 'react';

import { apiJson, errorMessage } from '../../lib/api';

export const entitySupport = (vsbId: string) => `/api/v1/support/entity/${encodeURIComponent(vsbId)}`;

export interface EntityIncident { id: string; service: string; failure_class: string; state: string; record_version: number }
export interface Consent { id: string; incident: string; expires_at: string; withdrawn_at: string | null; current: boolean }
export interface ConsentRead { consent: string; incident: string; by: string; at: string; what: string }
export interface Offer { id: string; fix: string; action_id: string; state: string; said?: string }
export interface Panel {
  vsb_id: string;
  tickets: Array<{ ticket_id: string; state: string; state_words?: string | null }>;
  incidents: EntityIncident[];
  probes: Array<{ probe: string; service: string }>;
  probes_said?: string | null;
  knowledge: Array<{ id: string; failure_class: string; status: string; untrusted_said: string }>;
  consent: { consents: Consent[]; reads: ConsentRead[]; default_days: number; most_days: number };
  actions: { offers: Offer[]; actions: Array<{ action_id: string; what: string; runs: boolean; not_run?: string }> };
  basis: string;
  staffing_sentence?: string;
}

export const OpsEntitySupport: React.FC<{ vsbId: string }> = ({ vsbId }) => {
  const [panel, setPanel] = useState<Panel | null>(null);
  const [said, setSaid] = useState('');
  const [acted, setActed] = useState('');

  // review 2 of G18 - the entity this panel is open for now: an answer that comes back after another entity was
  // opened is dropped, so one entity's support is never drawn under another's
  const current = useRef(vsbId);
  current.current = vsbId;

  const load = useCallback(async () => {
    const asked = vsbId;
    try {
      const got = await apiJson<Panel>(entitySupport(asked));
      if (current.current !== asked) return;
      setPanel(got);
      setSaid('');
    } catch (e) {
      if (current.current !== asked) return;
      setPanel(null);
      setSaid(errorMessage(e));
    }
  }, [vsbId]);

  useEffect(() => { setPanel(null); setSaid(''); setActed(''); load(); }, [load]);

  const post = async (url: string, body?: unknown) => {
    const asked = vsbId;
    try {
      await apiJson(url, { method: 'POST', body });
      if (current.current !== asked) return;
      setActed('');
      await load();
    } catch (e) {
      if (current.current !== asked) return;
      setActed(errorMessage(e));
    }
  };

  if (!panel) {
    return (
      <section data-testid="entity-support" className="space-y-2">
        <h4 className="text-[10px] font-black uppercase tracking-widest text-highlight">Support</h4>
        <p data-testid="entity-support-none" className="text-xs text-slate-400">
          {said ? `This entity's support could not be read: ${said}` : 'Reading this entity\'s support…'}
        </p>
      </section>
    );
  }
  const base = entitySupport(vsbId);
  return (
    <section data-testid="entity-support" className="space-y-3">
      <h4 className="text-[10px] font-black uppercase tracking-widest text-highlight">Support</h4>
      <p data-testid="entity-support-basis" className="text-[10px] text-slate-500">{panel.basis}</p>
      {acted && <p role="alert" data-testid="entity-support-refused" className="text-xs text-vital">{acted}</p>}

      <div>
        <h5 className="text-[10px] font-black uppercase tracking-widest text-slate-400">Tickets</h5>
        {panel.tickets.length === 0
          ? <p className="text-xs text-slate-400">No ticket names this entity.</p>
          : <ul>{panel.tickets.map(t => <li key={t.ticket_id} data-testid="entity-support-ticket" className="text-xs text-slate-300">{t.ticket_id}: {t.state_words ?? t.state}</li>)}</ul>}
      </div>

      <div>
        <h5 className="text-[10px] font-black uppercase tracking-widest text-slate-400">Incidents</h5>
        {panel.incidents.length === 0
          ? <p data-testid="entity-support-no-incident" className="text-xs text-slate-400">No incident is recorded for this entity.</p>
          : (
            <ul className="space-y-1">
              {panel.incidents.map(i => {
                const c = panel.consent.consents.find(x => x.incident === i.id && x.current);
                return (
                  <li key={i.id} data-testid="entity-support-incident" data-incident={i.id} className="text-xs text-slate-300">
                    {i.failure_class} on {i.service}: {i.state}
                    {c
                      ? (
                        <span data-testid="entity-support-consented" className="ml-2 text-slate-400">
                          the platform may read it until {c.expires_at}
                          <button type="button" data-testid="entity-support-withdraw" className="ml-2 underline"
                            onClick={() => post(`${base}/consent/${encodeURIComponent(c.id)}/withdraw`)}>Withdraw</button>
                        </span>
                      )
                      : (
                        <button type="button" data-testid="entity-support-consent" className="ml-2 underline text-slate-400"
                          onClick={() => post(`${base}/consent`, { incident_id: i.id })}>
                          Let the platform read this incident for {panel.consent.default_days} days
                        </button>
                      )}
                  </li>
                );
              })}
            </ul>
          )}
      </div>

      <div>
        <h5 className="text-[10px] font-black uppercase tracking-widest text-slate-400">Reads under your consents</h5>
        {panel.consent.reads.length === 0
          ? <p data-testid="entity-support-no-read" className="text-xs text-slate-400">Nobody on the platform has read your incidents.</p>
          : <ul>{panel.consent.reads.map((r, n) => <li key={n} data-testid="entity-support-read" className="text-xs text-slate-300">{r.at}: {r.what} ({r.incident})</li>)}</ul>}
      </div>

      <div>
        <h5 className="text-[10px] font-black uppercase tracking-widest text-slate-400">Probes</h5>
        {panel.probes.length === 0
          ? <p data-testid="entity-support-probes-said" className="text-xs text-slate-400">{panel.probes_said}</p>
          : <ul>{panel.probes.map(p => <li key={p.probe} className="text-xs text-slate-300">{p.probe}: {p.service}</li>)}</ul>}
      </div>

      <div>
        <h5 className="text-[10px] font-black uppercase tracking-widest text-slate-400">Known errors</h5>
        {panel.knowledge.length === 0
          ? <p className="text-xs text-slate-400">No known error is recorded for this entity.</p>
          : <ul>{panel.knowledge.map(k => <li key={k.id} data-testid="entity-support-knowledge" className="text-xs text-slate-300">{k.failure_class} ({k.status}) <span className="text-amber-400">{k.untrusted_said}</span></li>)}</ul>}
      </div>

      <div>
        <h5 className="text-[10px] font-black uppercase tracking-widest text-slate-400">Fixes offered</h5>
        {panel.actions.offers.length === 0
          ? <p data-testid="entity-support-no-offer" className="text-xs text-slate-400">No fix is offered to this entity.</p>
          : (
            <ul className="space-y-1">
              {panel.actions.offers.map(o => (
                <li key={o.id} data-testid="entity-support-offer" data-state={o.state} className="text-xs text-slate-300">
                  {o.action_id}: {o.state}
                  {o.state === 'offered' && (
                    <>
                      <button type="button" data-testid="entity-support-accept" className="ml-2 underline"
                        onClick={() => post(`${base}/fixes/${encodeURIComponent(o.id)}/accept`)}>Accept</button>
                      <button type="button" data-testid="entity-support-decline" className="ml-2 underline"
                        onClick={() => post(`${base}/fixes/${encodeURIComponent(o.id)}/decline`)}>Decline</button>
                    </>
                  )}
                  {o.state === 'accepted' && (
                    <button type="button" data-testid="entity-support-apply" className="ml-2 underline"
                      onClick={() => post(`${base}/fixes/${encodeURIComponent(o.id)}/apply`)}>Apply</button>
                  )}
                  {o.state === 'applied' && <span className="ml-2 text-slate-400">applied; another person verifies it</span>}
                </li>
              ))}
            </ul>
          )}
      </div>
      {panel.staffing_sentence && <p className="text-[10px] text-amber-400">{panel.staffing_sentence}</p>}
    </section>
  );
};
