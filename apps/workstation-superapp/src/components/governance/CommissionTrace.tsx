// W2014 (P7.12 clause 2; merged round G07, absorbing N07) - THE COMMISSION TRACE: each commission with its chain -
// source, Change Control record, specification, jobs, sandbox and verifier results, the loop reviewer's outcome, the
// package, whether the chain landed it and the rows it closes - every figure with its label as the route gives it:
// measured (read now from the platform's own record), entered by the Owner, or not available (with the server's why,
// never shown as zero or as done). The product never lands a package: "landed" is always the chain's to say.
//
// On the Governance Hub it shows the platform's commissions, to an administrator only (a session that is not an
// administrator's is shown nothing and reads nothing). In an entity's cockpit (`entity`) it shows that entity's
// commissions, which the routes answer to its founder only (W2013); anyone else is answered as for no commission.
//
// FU-2944 (merged round G71; P9.14) - in an entity's cockpit an authorised commission's founder starts ITS job (the kind
// is the server's, fixed: entity.commission) with one button, and the drafts the job delivered are shown, labelled as
// drafts composed on the native floor with the level they rest on, read from the founder-only drafts route.
// FU-2953 (G71; P17.22) - the trace lists the ACP runs the engineering cascade recorded for a commission.
import React, { useCallback, useEffect, useState } from 'react';

import { apiJson, errorMessage } from '../../lib/api';
import { whoami } from '../../lib/auth';
import { seesAdminPages } from '../../lib/roles';

export const COMMISSIONS = '/api/v1/organism/commissions';
export const traceUrl = (id: string) => `${COMMISSIONS}/${encodeURIComponent(id)}/trace`;

const PARTS: Array<[string, string]> = [
  ['state', 'State'], ['source', 'Source'], ['change_control', 'Change Control record'],
  ['specification', 'Specification'], ['jobs', 'Jobs'], ['sandbox_and_verifier', 'Sandbox and verifier'],
  ['reviewer', "The loop reviewer's outcome"], ['package', 'Package'], ['landed', 'Landed by the chain'],
  ['rows', 'Rows'], ['acp_runs', 'ACP runs'], ['verification', 'Verification'],
];
export const entityJobUrl = (id: string) => `${COMMISSIONS}/${encodeURIComponent(id)}/entity-job`;
export const draftsUrl = (vsb: string) => `${COMMISSIONS}/entity/${encodeURIComponent(vsb)}/drafts`;
export const turnsUrl = (id: string) => `${COMMISSIONS}/${encodeURIComponent(id)}/agent-turns`;
export const startTurnUrl = (id: string) => `${turnsUrl(id)}/start`;
type Turn = { approval_id: string; agent: string; prompt: string; payload_digest: string; expires_at: string; cannot: string[] };
type Turns = { agents: Array<{ name: string; product: string; cannot: string[] }>; turns: Turn[]; said: string };
type Draft = { commission_id: string; state: string; what: string;
  draft: { text: string; label: string; at?: string; evidence_level?: string | null; evidence_basis?: string } };

type Fig = { value: unknown; label: string; why?: string };

const show = (v: unknown): string => {
  if (v === null || v === undefined) return '-';
  if (Array.isArray(v)) return v.length ? v.map(show).join(' · ') : 'none';
  if (typeof v === 'object') {
    return Object.entries(v as Record<string, unknown>).map(([k, x]) => `${k.replace(/_/g, ' ')}: ${show(x)}`).join(', ');
  }
  return String(v);
};

// FU-3067 (G149; P17.37) - an administrator asks for one turn of a coding agent here. The page shows the exact prompt the
// approval is bound to, beside its digest, and says before anybody is asked why a turn could not run (every agent's switch
// is the Owner's, off). The approval itself is a person's, on the approvals page; nothing here approves anything.
const AgentTurns: React.FC<{ id: string }> = ({ id }) => {
  const [got, setGot] = useState<Turns | null>(null);
  const [agent, setAgent] = useState('');
  const [prompt, setPrompt] = useState('');
  const [said, setSaid] = useState('');

  const load = useCallback(async () => {
    try { setGot((await apiJson(turnsUrl(id))) as Turns); } catch (e) { setGot(null); setSaid(`Not available: ${errorMessage(e)}`); }
  }, [id]);
  useEffect(() => { load(); }, [load]);

  const send = async (url: string, body: unknown, done: string) => {
    setSaid('');
    try { await apiJson(url, { method: 'POST', body }); setSaid(done); } catch (e) { setSaid(errorMessage(e)); }
    load();
  };
  const chosen = got?.agents.find(a => a.name === agent);
  const cannot = chosen?.cannot ?? [];

  return (
    <div data-testid="agent-turns" className="space-y-2 pt-2">
      <h3 className="text-xs font-semibold text-ink-muted">Ask a coding agent for a turn</h3>
      {got && (
        <>
          <p className="text-xs text-ink-muted">{got.said}</p>
          <label className="block text-xs text-ink">Agent{' '}
            <select data-testid="agent-turns-agent" value={agent} onChange={e => setAgent(e.target.value)}
              className="bg-surface border border-subtle rounded p-1 text-ink">
              <option value="">choose one</option>
              {got.agents.map(a => <option key={a.name} value={a.name}>{a.product}</option>)}
            </select>
          </label>
          {chosen && cannot.length > 0 && (
            <div data-testid="agent-turns-cannot" className="text-xs text-warn">
              <p>A turn could not run now, so nobody can be asked to approve one:</p>
              <ul className="list-disc pl-4">{cannot.map(w => <li key={w}>{w}</li>)}</ul>
            </div>
          )}
          <label className="block text-xs text-ink">The exact prompt
            <textarea data-testid="agent-turns-prompt" value={prompt} onChange={e => setPrompt(e.target.value)} rows={4}
              className="block w-full bg-surface border border-subtle rounded p-1 text-ink" />
          </label>
          <button type="button" data-testid="agent-turns-ask" disabled={!chosen || cannot.length > 0 || !prompt.trim()}
            onClick={() => void send(turnsUrl(id), { agent, prompt }, 'Asked. A person decides it on the approvals page.')}
            className="text-xs font-bold text-accent underline disabled:text-ink-muted disabled:no-underline">
            Ask for approval of this prompt</button>
          {got.turns.map(t => (
            <div key={t.approval_id} data-testid={`agent-turn-${t.approval_id}`} className="rounded-xl border border-subtle p-2 space-y-1">
              <p className="text-xs text-ink-muted break-words">{t.agent} · approval {t.approval_id} · bound to {t.payload_digest} · until {t.expires_at}</p>
              <pre data-testid={`agent-turn-prompt-${t.approval_id}`} className="text-xs text-ink whitespace-pre-wrap break-words">{t.prompt}</pre>
              {t.cannot.length > 0
                ? <p className="text-xs text-warn">It could not run now: {t.cannot.join('; ')}</p>
                : <button type="button" data-testid={`agent-turn-start-${t.approval_id}`}
                    onClick={() => void send(startTurnUrl(id), { approval_id: t.approval_id }, 'Started: its job is queued here.')}
                    className="text-xs font-bold text-accent underline">Start it once it is approved</button>}
            </div>
          ))}
        </>
      )}
      {said && <p role="status" data-testid="agent-turns-said" className="text-xs text-ink-secondary">{said}</p>}
    </div>
  );
};

export const CommissionTrace: React.FC<{ entity?: string }> = ({ entity }) => {
  const [may, setMay] = useState<boolean | null>(entity ? true : null);
  const [list, setList] = useState<{ ok: true; rows: any[] } | { ok: false; why: string } | null>(null);
  const [open, setOpen] = useState<string | null>(null);
  const [trace, setTrace] = useState<{ ok: true; body: Record<string, Fig> } | { ok: false; why: string } | null>(null);
  const [drafts, setDrafts] = useState<Draft[] | null>(null);
  const [started, setStarted] = useState('');

  useEffect(() => {
    if (entity) return undefined;
    let live = true;
    whoami().then(w => { if (live) setMay(seesAdminPages(w)); }).catch(() => { if (live) setMay(false); });
    return () => { live = false; };
  }, [entity]);

  const load = useCallback(async () => {
    try {
      const body = await apiJson(COMMISSIONS);
      const rows = (body?.commissions ?? []).filter((c: any) => (entity ? c.scope === entity : c.scope === 'platform'));
      setList({ ok: true, rows });
    } catch (e) {
      setList({ ok: false, why: errorMessage(e) });
    }
    if (entity) {
      try { setDrafts(((await apiJson(draftsUrl(entity)))?.drafts ?? []) as Draft[]); } catch { setDrafts(null); }
    }
  }, [entity]);

  const startJob = async (id: string) => {
    setStarted('');
    try {
      const body = await apiJson(entityJobUrl(id), { method: 'POST', body: { from_state: 'authorised' } });
      setStarted(`Started: job ${String(body?.job?.id ?? '')} is queued. ${String(body?.said ?? '')}`);
      load();
    } catch (e) {
      setStarted(`Not started: ${errorMessage(e)}`);
    }
  };

  useEffect(() => { if (may) load(); }, [may, load]);

  const pick = async (id: string) => {
    setOpen(id);
    setTrace(null);
    try {
      const body = await apiJson(traceUrl(id));
      setTrace({ ok: true, body: body?.trace ?? {} });
    } catch (e) {
      setTrace({ ok: false, why: errorMessage(e) });
    }
  };

  if (!may) return null;

  return (
    <section data-testid="commission-trace" className="p-4 rounded-2xl bg-surface border border-subtle space-y-2">
      <h2 className="text-xs font-black uppercase tracking-[0.3em] text-ink-muted">
        {entity ? "This entity's commissions" : "The loop's commissions"}
      </h2>
      {list === null && <p className="text-xs text-ink-muted">reading…</p>}
      {list && !list.ok && <p data-testid="commission-trace-unread" className="text-xs text-warn">
        not available ({list.why})</p>}
      {list && list.ok && list.rows.length === 0 && <p data-testid="commission-trace-none" className="text-xs text-ink-muted">
        No commission is recorded.</p>}
      {list && list.ok && list.rows.map((c: any) => (
        <div key={c.id} className="flex flex-wrap items-center gap-2">
          <button type="button" data-testid={`commission-trace-open-${c.id}`} onClick={() => pick(c.id)}
            className="block text-left text-xs text-ink hover:text-accent">
            {c.id} · {c.state} · {String(c.need?.what ?? '')}
          </button>
          {entity && c.state === 'authorised' && (
            <button type="button" data-testid={`commission-start-job-${c.id}`} onClick={() => void startJob(c.id)}
              className="text-xs font-bold text-accent underline">Start its job</button>
          )}
        </div>
      ))}
      {started && <p role="status" data-testid="commission-start-said" className="text-xs text-ink-secondary">{started}</p>}
      {entity && drafts && drafts.length > 0 && (
        <div data-testid="commission-drafts" className="space-y-2 pt-2">
          <h3 className="text-xs font-semibold text-ink-muted">Delivered drafts</h3>
          {drafts.map(d => (
            <div key={d.commission_id} data-testid={`commission-draft-${d.commission_id}`} className="rounded-xl border border-subtle p-2 space-y-1">
              <p className="text-xs font-bold text-warn">{d.draft.label}</p>
              <p className="text-xs text-ink-muted">{d.commission_id} · {d.what} · {d.draft.at ?? 'time not recorded'} · level: {d.draft.evidence_level ?? 'none stated'}</p>
              <p className="text-xs text-ink whitespace-pre-wrap">{d.draft.text}</p>
            </div>
          ))}
        </div>
      )}
      {open && trace === null && <p className="text-xs text-ink-muted">reading the chain…</p>}
      {open && trace && !trace.ok && <p data-testid="commission-trace-refused" className="text-xs text-warn">
        The chain could not be read ({trace.why}).</p>}
      {open && trace && trace.ok && (
        <div data-testid="commission-trace-chain" className="space-y-1">
          {PARTS.map(([key, what]) => {
            const f = trace.body[key] as Fig | undefined;
            return (
              <div key={key} data-testid={`commission-trace-${key}`} className="flex flex-col gap-0.5 py-1 border-b border-subtle">
                <span className="text-xs font-semibold text-ink-muted">{what}</span>
                <span className="text-xs text-ink">{f ? show(f.value) : '-'}</span>
                <span className="text-xs text-ink-muted">{f ? `${f.label}${f.why ? `: ${f.why}` : ''}` : 'not available: the route gave no figure'}</span>
              </div>
            );
          })}
          {!entity && trace.body.state?.value === 'in_progress' && <AgentTurns key={open} id={open} />}
        </div>
      )}
    </section>
  );
};
