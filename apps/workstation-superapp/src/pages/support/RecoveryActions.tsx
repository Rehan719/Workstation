import React, { useCallback, useEffect, useState } from 'react';
import { apiJson, errorMessage } from '../../lib/api';

// Merged round G88 (FU-2941, P8.9) - THE ADMINISTRATOR'S RECOVERY ACTIONS ON THE SUPPORT PAGE. Folded until opened (an
// account that is not an administrator's is answered with the server's refusal, said as it is). A typed action is
// queued by its id, its one target, its typed arguments and the standing approval it runs under; nothing runs here (the
// job runs only while its switch is on, through the one runner and its gate). Each run is listed with its rollback,
// and a person who neither asked for nor ran it verifies the rollback: each critical check said PASS, FAIL or not
// assessed, never assumed.

const CHECKS = ['action_ran', 'right_target', 'condition_absent', 'function_works', 'security_intact'] as const;
const RESULTS = ['NOT_ASSESSED', 'PASS', 'FAIL'] as const;
type Run = { id: string; action_id: string; targets: string[]; state: string; at: string;
  rollback: { ran: boolean | null; outcome: string | null; at: string | null };
  verified: { verified: boolean | null; said?: string; outcome?: string } | null };
type Listing = { jobs: { job: string; state: string; action_id: string; target: string }[] | null; runs: Run[]; said: string };

function VerifyRollback({ run, onDone }: { run: Run; onDone: () => void }) {
  const [checks, setChecks] = useState<Record<string, string>>({});
  const [evidence, setEvidence] = useState('');
  const [said, setSaid] = useState('');
  const send = () => {
    const body: Record<string, { result: string; evidence: string[] }> = {};
    for (const c of CHECKS) {
      if (checks[c] && checks[c] !== 'NOT_ASSESSED') body[c] = { result: checks[c], evidence: evidence.trim() ? [evidence.trim()] : [] };
    }
    apiJson<{ outcome: string; said: string }>(`/api/v1/ops/recover/runs/${encodeURIComponent(run.id)}/verify`,
      { method: 'POST', body: { checks: body } })
      .then(a => { setSaid(`${a.outcome}: ${a.said}`); onDone(); }).catch(e => setSaid(errorMessage(e)));
  };
  return (
    <div data-testid={`recovery-verify-${run.id}`} className="space-y-1 pl-3">
      {CHECKS.map(c => (
        <label key={c} className="mr-2 inline-block">{c}{' '}
          <select value={checks[c] || 'NOT_ASSESSED'} onChange={e => setChecks({ ...checks, [c]: e.target.value })}
            className="rounded border border-subtle bg-surface text-ink px-1">{RESULTS.map(r => <option key={r} value={r}>{r}</option>)}</select>
        </label>))}
      <label className="mr-2 inline-block">What you read (an evidence ref){' '}
        <input data-testid={`recovery-verify-evidence-${run.id}`} value={evidence} onChange={e => setEvidence(e.target.value)}
          className="rounded border border-subtle bg-surface text-ink px-1" /></label>
      <button type="button" data-testid={`recovery-verify-send-${run.id}`} onClick={send}
        className="rounded border border-subtle px-2 py-0.5">Verify the rollback</button>
      {said && <p data-testid={`recovery-verify-said-${run.id}`} className="text-ink-secondary">{said}</p>}
    </div>
  );
}

export function RecoveryActions() {
  const [open, setOpen] = useState(false);
  const [list, setList] = useState<Listing | null>(null);
  const [err, setErr] = useState('');
  const [form, setForm] = useState({ action_id: '', target: '', approval_id: '', args: '{}' });
  const [said, setSaid] = useState('');
  const load = useCallback(() => {
    setErr('');
    apiJson<Listing>('/api/v1/ops/recover').then(setList).catch(e => setErr(errorMessage(e)));
  }, []);
  useEffect(() => { if (open) load(); }, [open, load]);
  const queue = () => {
    setSaid('');
    let args: unknown;
    try { args = JSON.parse(form.args || '{}'); } catch { setSaid('The typed arguments are not JSON; nothing was sent.'); return; }
    apiJson<{ job: string; said: string }>('/api/v1/ops/recover', { method: 'POST',
      body: { action_id: form.action_id.trim(), target: form.target.trim(), approval_id: form.approval_id.trim(), args } })
      .then(a => { setSaid(`${a.job}: ${a.said}`); load(); }).catch(e => setSaid(errorMessage(e)));
  };
  const field = (k: keyof typeof form, label: string) => (
    <label className="mr-2 inline-block">{label}{' '}
      <input data-testid={`recovery-${k}`} value={form[k]} onChange={e => setForm({ ...form, [k]: e.target.value })}
        className="rounded border border-subtle bg-surface text-ink px-1" /></label>);
  return (
    <details data-testid="recovery-actions" className="rounded-xl border border-subtle p-4 text-xs text-ink"
      onToggle={e => setOpen((e.target as HTMLDetailsElement).open)}>
      <summary className="cursor-pointer font-semibold">Recovery actions (the administrator's)</summary>
      {err && <p data-testid="recovery-unread" className="text-ink-muted">{err}</p>}
      {list && <div className="space-y-3 pt-2">
        <div className="space-y-1">
          {field('action_id', 'Action')}{field('target', 'Target')}{field('approval_id', 'Standing approval')}{field('args', 'Typed arguments')}
          <button type="button" data-testid="recovery-queue" disabled={!form.action_id || !form.target || !form.approval_id}
            onClick={queue} className="rounded border border-subtle px-2 py-1 disabled:cursor-not-allowed disabled:text-ink-muted">Queue it</button>
          {said && <p data-testid="recovery-said" className="text-ink-secondary">{said}</p>}
        </div>
        <ul data-testid="recovery-jobs">{(list.jobs || []).map(j => <li key={j.job}>{j.job}: {j.action_id} on {j.target}, {j.state}</li>)}</ul>
        <ul data-testid="recovery-runs" className="space-y-1">{list.runs.map(r => (
          <li key={r.id}>{r.id}: {r.action_id} on {r.targets.join(', ')}, {r.state}; rollback {r.rollback.ran ? r.rollback.outcome : 'not run'}
            {r.verified && <span className="text-ink-muted"> ({r.verified.verified === null ? r.verified.said : `verified ${r.verified.outcome}`})</span>}
            {r.rollback.ran && <VerifyRollback run={r} onDone={load} />}</li>))}
          {list.runs.length === 0 && <li>No run yet.</li>}</ul>
        <p className="text-ink-muted">{list.said}</p>
      </div>}
    </details>
  );
}
