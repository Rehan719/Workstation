// G113 (P18.7; FU-3216) - THE OWNER'S ACTS ON A ROLE, EACH A PERSON'S CLICK THAT ONLY STARTS THE EXISTING CHANGE CONTROL
// PATH. Two steps, each behind the seat's id typed back:
//   1. file the request: POST /api/v1/cca/submit, the change the role's page names (an entity: vsb_evolution naming
//      organisation_design:{seat}:{to}; Workstation: platform_roster naming platform_roster:{seat}:{op}). Nothing is
//      active after it: a person decides the record in Change Control.
//   2. (an entity) apply an approved record: POST /api/v1/org/{vsb_id}/design/roles/{seat_id} with the record's id and the
//      seat's id typed back (read by the server too, G145), the owner's own act, which the server refuses for a machine and for an approval no person made.
//   2. (Workstation, G136c; FU-3217 (a)) apply a ratified record: POST /api/v1/org/platform/roster/{seat_id} with the
//      change, the record's id and the seat's id typed back - the Owner's own act at their own session, which the
//      server refuses for a machine, a service identity and an issued key, and which applies a record once.
// This page approves, ratifies and implements nothing, and applies nothing by itself: every write is a person's click.
import React, { useState } from 'react';
import { apiJson, errorMessage } from '../../lib/api';

export interface RoleAct { act: string; change_type: string; tier: string; names: string; needs: string; applied_by: string; held_with?: boolean }

const field = 'w-full p-2 rounded-xl border border-subtle bg-surface text-xs text-ink focus-visible:ring-2 focus-visible:ring-focus';
const go = 'px-3 py-1 rounded-xl text-xs font-semibold bg-accent text-accent-ink disabled:opacity-50 focus-visible:ring-2 focus-visible:ring-focus';

export const RoleActs: React.FC<{ scope: string; seatId: string; title: string; acts: RoleAct[]; onApplied: () => void }> = ({
  scope, seatId, title, acts, onApplied,
}) => {
  const [chosen, setChosen] = useState<string>('');
  const [reason, setReason] = useState('');
  const [typed, setTyped] = useState('');
  const [record, setRecord] = useState('');
  const [holder, setHolder] = useState('');
  const [said, setSaid] = useState('');
  const [refused, setRefused] = useState('');
  const [busy, setBusy] = useState(false);
  const act = acts.find(a => a.act === chosen) ?? null;
  const platform = scope === 'platform';
  const ready = !!act && reason.trim().length > 0 && typed === seatId && !busy;

  const reset = (to: string) => { setChosen(to); setTyped(''); setSaid(''); setRefused(''); };

  const file = async () => {
    if (!act || typed !== seatId) return;
    setBusy(true); setSaid(''); setRefused('');
    try {
      const r = await apiJson<{ cca_id: string; status: string; impact_tier: string }>('/api/v1/cca/submit', { method: 'POST', body: {
        title: `${title}: ${act.act} (${act.names})`, change_type: act.change_type, description: reason.trim(),
        rationale: `The owner's request from the role's page: ${reason.trim()}`, affected_systems: [act.names],
        ...(platform ? {} : { vsb_id: scope }),
      } });
      setRecord(r.cca_id);
      setSaid(`Filed: Change Control record ${r.cca_id} (${r.impact_tier}), ${r.status}. Nothing has changed: a person decides it in Change Control.`);
    } catch (e) { setRefused(errorMessage(e)); }
    setBusy(false);
  };

  const apply = async () => {
    if (!act || typed !== seatId || !record.trim()) return;
    setBusy(true); setSaid(''); setRefused('');
    try {
      if (platform) {
        const r = await apiJson<{ said: string }>(`/api/v1/org/platform/roster/${encodeURIComponent(seatId)}`, { method: 'POST', body: {
          op: act.act, cca_id: record.trim(), typed, ...(act.held_with ? { holder: holder.trim() } : {}) } });
        setSaid(r.said);
      } else {
        await apiJson(`/api/v1/org/${encodeURIComponent(scope)}/design/roles/${encodeURIComponent(seatId)}`, { method: 'POST', body: {
          to: act.act, reason: reason.trim(), cca_id: record.trim(), typed } });
        setSaid(`Applied with record ${record.trim()}: the role is ${act.act}.`);
      }
      onApplied();
    } catch (e) { setRefused(errorMessage(e)); }
    setBusy(false);
  };

  return (
    <div data-testid="role-acts" className="space-y-3">
      <fieldset className="space-y-2">
        <legend className="text-xs text-ink-secondary">Choose the change to ask for</legend>
        <div className="flex gap-2 flex-wrap">
          {acts.map(a => (
            <button key={a.act} type="button" data-testid={`role-act-${a.act}`} aria-pressed={chosen === a.act}
              onClick={() => reset(a.act)}
              className={`px-3 py-1 rounded-xl text-xs font-semibold border border-subtle focus-visible:ring-2 focus-visible:ring-focus ${
                chosen === a.act ? 'bg-accent text-accent-ink' : 'text-ink-secondary hover:bg-surface-raised'}`}>
              {platform && (a.act === 'retire' || a.act === 'restore') ? a.act : `make it ${a.act}`}
            </button>
          ))}
        </div>
      </fieldset>
      {act && (
        <form aria-label={`Ask for ${seatId} to be ${act.act}`} onSubmit={e => { e.preventDefault(); void file(); }} className="space-y-2">
          <p data-testid="role-act-needs" className="text-xs text-ink-muted leading-relaxed">
            Needs a {act.change_type} record ({act.tier}) naming {act.names}: {act.needs}. {act.applied_by}
          </p>
          <label htmlFor="role-act-reason" className="block text-xs text-ink-secondary">Your reason</label>
          <textarea id="role-act-reason" data-testid="role-act-reason" value={reason} maxLength={300}
            onChange={e => setReason(e.target.value)} className={field} rows={2} />
          <label htmlFor="role-act-typed" className="block text-xs text-ink-secondary">Type the seat's id, {seatId}, to confirm</label>
          <input id="role-act-typed" data-testid="role-act-typed" value={typed} onChange={e => setTyped(e.target.value)}
            autoComplete="off" className={field} />
          <button type="submit" data-testid="role-act-file" disabled={!ready} className={go}>File the Change Control request</button>
          <div className="space-y-2 pt-2 border-t border-subtle">
              <label htmlFor="role-act-record" className="block text-xs text-ink-secondary">
                {platform ? 'Once a person has approved it and the Board has ratified it: the record\'s id'
                  : 'Once a person has approved it: the record\'s id'}
              </label>
              <input id="role-act-record" data-testid="role-act-record" value={record} onChange={e => setRecord(e.target.value)}
                autoComplete="off" className={field} />
              {act.held_with && (<>
                <label htmlFor="role-act-holder" className="block text-xs text-ink-secondary">The id of the seat it is pooled with</label>
                <input id="role-act-holder" data-testid="role-act-holder" value={holder} onChange={e => setHolder(e.target.value)}
                  autoComplete="off" className={field} />
              </>)}
              <button type="button" data-testid="role-act-apply" disabled={!ready || !record.trim() || (!!act.held_with && !holder.trim())} onClick={() => { void apply(); }}
                className={go}>Apply the approved record</button>
          </div>
        </form>
      )}
      {said && <p data-testid="role-act-said" role="status" className="text-xs text-ink-secondary">{said}</p>}
      {refused && <p data-testid="role-act-refused" role="alert" className="text-xs font-bold text-warn">Refused — {refused}</p>}
    </div>
  );
};
