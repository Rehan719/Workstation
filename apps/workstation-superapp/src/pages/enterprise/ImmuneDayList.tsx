import React, { useCallback, useEffect, useState } from 'react';
import { apiJson, errorMessage } from '../../lib/api';

// Merged round G88 (FU-2942, P7.6; FU-2941, P8.9) - TWO OF A PERSON'S ACTS ON CHANGE CONTROL'S PAGE.
// The day's held immune defences: the Owner's own signed-in account approves the shown list in one act, each defence by
// its id, the list's digest typed back; any other account (another administrator included) is refused in the server's
// words and decides each held defence on its own below. And lever.set's rollback: an administrator sets the lever a
// change set back to its recorded prior value; a different person verifies the rollback on the support page.

type Day = { day: string; digest: string | null; said: string;
  held: { cca_id: string; threat: string; lever: string; value: unknown; tier: string; filed: string }[] };

export function ImmuneDayList() {
  const [day, setDay] = useState<Day | null>(null);
  const [err, setErr] = useState('');
  const [typed, setTyped] = useState('');
  const [said, setSaid] = useState('');
  const load = useCallback(() => {
    setErr('');
    apiJson<Day>('/api/v1/cca/immune-day').then(setDay).catch(e => setErr(errorMessage(e)));
  }, []);
  useEffect(() => { load(); }, [load]);
  const approve = () => {
    if (!day) return;
    setSaid('');
    apiJson<{ approved: string[]; said: string }>('/api/v1/cca/immune-day/approve', { method: 'POST',
      body: { day: day.day, ids: day.held.map(h => h.cca_id), digest: typed } })
      .then(a => { setSaid(`Approved ${a.approved.length}: ${a.approved.join(', ')}. ${a.said}.`); setTyped(''); load(); })
      .catch(e => setSaid(errorMessage(e)));
  };
  return (
    <section data-testid="cca-immune-day" className="space-y-2 rounded-xl border border-subtle p-4 text-xs text-ink">
      <h2 className="text-sm font-semibold">The day's held immune defences</h2>
      {err && <p data-testid="cca-immune-day-unread" className="text-ink-muted">{err}</p>}
      {day && day.held.length === 0 && <p data-testid="cca-immune-day-none" className="text-ink-muted">No immune defence is held for {day.day}.</p>}
      {day && day.held.length > 0 && <>
        <ul className="space-y-0.5">{day.held.map(h => (
          <li key={h.cca_id}>{h.cca_id}: threat {h.threat}, {h.lever} = {JSON.stringify(h.value)} ({h.tier}, filed {h.filed})</li>))}</ul>
        <p className="text-ink-muted">{day.said}</p>
        <p>The list's sha256: <code data-testid="cca-immune-day-digest">{day.digest}</code></p>
        <label className="block">Type the digest back to approve every defence on this list{' '}
          <input data-testid="cca-immune-day-typed" value={typed} onChange={e => setTyped(e.target.value)}
            className="rounded border border-subtle bg-surface text-ink px-1" /></label>
        <button type="button" data-testid="cca-immune-day-approve" disabled={typed.trim().toLowerCase() !== day.digest}
          onClick={approve} className="rounded border border-subtle px-2 py-1 disabled:cursor-not-allowed disabled:text-ink-muted">Approve the day's list</button>
      </>}
      {said && <p data-testid="cca-immune-day-said" className="text-ink-secondary">{said}</p>}
    </section>
  );
}

export function LeverRollback() {
  const [cca, setCca] = useState('');
  const [said, setSaid] = useState('');
  const send = () => {
    setSaid('');
    apiJson<{ run: { id: string; rollback: { outcome: string } }; said: string }>(
      `/api/v1/ops/recover/lever/${encodeURIComponent(cca.trim())}/rollback`, { method: 'POST' })
      .then(a => setSaid(`${a.run.id}: the rollback ${a.run.rollback.outcome}; ${a.said}`))
      .catch(e => setSaid(errorMessage(e)));
  };
  return (
    <section data-testid="cca-lever-rollback" className="space-y-2 rounded-xl border border-subtle p-4 text-xs text-ink">
      <h2 className="text-sm font-semibold">Roll back a lever a change set</h2>
      <p className="text-ink-muted">The lever goes back to the value the change recorded before it; the rollback is recorded as a run, and another person verifies it on the support page.</p>
      <input data-testid="cca-lever-rollback-id" aria-label="the change's id" value={cca} onChange={e => setCca(e.target.value)}
        className="rounded border border-subtle bg-surface text-ink px-1" />{' '}
      <button type="button" data-testid="cca-lever-rollback-send" disabled={!cca.trim()} onClick={send}
        className="rounded border border-subtle px-2 py-1 disabled:cursor-not-allowed disabled:text-ink-muted">Roll back</button>
      {said && <p data-testid="cca-lever-rollback-said" className="text-ink-secondary">{said}</p>}
    </section>
  );
}
