// W2504 (O02, P12.5 clause 6; merged round G09) - ONE READ PANEL FOR THE LAB: the experiments of the one register,
// their kept runs and the comparison, in words (measured, failed, stopped, not assessed). It reads
// GET /api/v1/resources/cell/experiments and /cell/compare, which run nothing. Held: drawn only for the Owner's review
// accounts (/me's review_account) and the administrator; for anyone else, and with sign-in off for a session the
// server did not name, nothing is drawn. No weighted total is shown: none is computed.
import React, { useEffect, useState } from 'react';
import { useIdentity } from '../../lib/useIdentity';
import { asClause, errorMessage } from '../../lib/api';
import { refusalOf } from '../../lib/stream';

type Exp = { id: string; kind?: string; hypothesis?: string; runs: number };
type Arm = { values: Record<string, { value: number | string; units?: string }>; hard: Record<string, string>;
             meets_every_hard: boolean };
type Compared = { verdict: string; non_dominated: string[]; arms: Record<string, Arm>;
                  runs: { run_id: string; stopped?: boolean; arms: Record<string, { passing?: number; denominator?: number;
                          counts?: Record<string, number> }> }[] };

export function LabComparePanel() {
  const who = useIdentity();
  const open = !!who && who.mode === 'authenticated' && (who.review === true || who.role === 'admin');
  const [exps, setExps] = useState<Exp[] | null>(null);
  const [said, setSaid] = useState<string | null>(null);
  const [cmp, setCmp] = useState<Record<string, Compared | string>>({});
  useEffect(() => {
    if (!open) return;
    fetch('/api/v1/resources/cell/experiments')
      //  W1025 / W1015 - a refusal is said by its status and the server's reason, a failure through errorMessage
      .then(async r => { if (!r.ok) throw new Error(await refusalOf(r)); return r.json(); })
      .then(d => setExps(Array.isArray(d?.experiments) ? d.experiments : []))
      .catch(e => setSaid(`The experiments could not be read: ${asClause(errorMessage(e))}.`));
  }, [open]);
  if (!open) return null;
  const compare = (id: string) => {
    fetch(`/api/v1/resources/cell/compare?experiment=${encodeURIComponent(id)}`)
      .then(async r => (r.ok ? r.json() : `No kept run of ${id} could be read: ${asClause(await refusalOf(r))}.`))
      .then(d => setCmp(c => ({ ...c, [id]: d })))
      .catch(e => setCmp(c => ({ ...c, [id]: `The comparison could not be read: ${asClause(errorMessage(e))}.` })));
  };
  return (
    <section aria-label="The lab: experiments and comparisons" data-testid="lab-compare-panel">
      <h3>The lab (held: review accounts and the administrator)</h3>
      {said && <p role="status">{said}</p>}
      {exps === null && !said && <p>Reading the experiments…</p>}
      {exps && exps.length === 0 && <p>No experiment is in the register.</p>}
      {exps && exps.map(e => {
        const c = cmp[e.id];
        return (
          <div key={e.id} data-testid={`lab-exp-${e.id}`}>
            <p><strong>{e.id}</strong> ({e.kind ?? 'experiment'}): {e.hypothesis} · {e.runs} kept run(s) you may read</p>
            {e.runs > 0 && !c && <button type="button" onClick={() => compare(e.id)}>Read the comparison</button>}
            {typeof c === 'string' && <p role="status">{c}</p>}
            {c && typeof c !== 'string' && (
              <div>
                <p>{c.verdict}. Not dominated: {c.non_dominated.join(', ') || 'none'}. No weighted total is computed.</p>
                <ul>
                  {Object.entries(c.arms).map(([arm, a]) => (
                    <li key={arm}>{arm}: {Object.entries(a.values).map(([k, v]) =>
                      `${k} ${typeof v.value === 'number' ? `measured ${v.value} ${v.units ?? ''}` : 'not assessed'}`).join('; ')}
                      {' '}({Object.entries(a.hard).map(([k, s]) => `${k}: ${s}`).join('; ') || 'no hard constraint'})</li>
                  ))}
                </ul>
                {c.runs.map(r => (
                  <p key={r.run_id}>{r.run_id}{r.stopped ? ' (stopped)' : ''}: {Object.entries(r.arms).map(([arm, a]) =>
                    `${arm} ${a.passing ?? 0} of ${a.denominator ?? 0} passed, ${a.counts?.fail ?? 0} failed, `
                    + `${a.counts?.error ?? 0} errored, ${a.counts?.stopped ?? 0} stopped, ${a.counts?.['not run'] ?? 0} not run`).join('; ')}</p>
                ))}
              </div>
            )}
          </div>
        );
      })}
    </section>
  );
}
