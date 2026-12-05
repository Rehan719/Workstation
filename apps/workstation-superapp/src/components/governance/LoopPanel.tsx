// W2007 (P7.12 clauses 1 and 3) - THE LOOP'S PANEL on the Governance Hub, for an administrator only.
//
// It says whether the evolution loop is stopped or running (the suspension record's "loop" scope), the money
// ledger's period (W2003's route), the jobs by state (W2006's queue), and the balance record's age and attestations;
// each figure is labelled by where it comes from: measured (read now from the platform's own record), entered by the
// Owner (the balance record the Owner's command wrote, with the day it was entered), or not available (the read was
// refused or failed, said with the server's reason; never shown as zero). The CI minutes and the session's weekly
// allowance are only ever the Owner's entered words: no API reads either, and nothing here fetches them.
//
// The stop button stops the loop in one act. There is no resume button and no resume route: only the Owner's command
// on the machine resumes it. A session that is not an administrator's (or not known to be one) is shown nothing and
// reads nothing.
import React, { useCallback, useEffect, useState } from 'react';

import { ApiError, apiJson } from '../../lib/api';
import { whoami } from '../../lib/auth';
import { seesAdminPages } from '../../lib/roles';

export const LOOP = '/api/v1/organism/loop';
export const LOOP_STOP = '/api/v1/organism/loop/stop';
export const LEDGER = '/api/v1/organism/ledger';
export const JOBS = '/api/v1/organism/jobs';

const MEASURED = 'measured';
const NOT_AVAILABLE = 'not available';
const READING = 'not read yet';   // N04's review: a read still under way is not said "not available"
const enteredOn = (day: string | null | undefined) => `entered by the Owner on ${day || 'a day not recorded'}`;

type Got = { ok: true; body: any } | { ok: false; why: string };

async function read(url: string): Promise<Got> {
  try {
    return { ok: true, body: await apiJson(url) };
  } catch (e) {
    const status = e instanceof ApiError ? `HTTP ${e.status}: ` : '';
    return { ok: false, why: `${status}${e instanceof Error ? e.message : String(e)}` };
  }
}

const Row: React.FC<{ testid: string; label: string; what: string; value: React.ReactNode }> = (
  { testid, label, what, value }) => (
  <div data-testid={testid} className="flex flex-col gap-0.5 py-1.5 border-b border-slate-800">
    <span className="text-[9px] font-black uppercase tracking-widest text-slate-500">{what}</span>
    <span className="text-xs text-white">{value}</span>
    <span className="text-[9px] text-slate-500">{label}</span>
  </div>
);

export const LoopPanel: React.FC = () => {
  const [admin, setAdmin] = useState<boolean | null>(null);
  const [loop, setLoop] = useState<Got | null>(null);
  const [ledger, setLedger] = useState<Got | null>(null);
  const [jobs, setJobs] = useState<Got | null>(null);
  const [said, setSaid] = useState('');
  const [stopping, setStopping] = useState(false);

  useEffect(() => {
    let live = true;
    whoami().then(w => { if (live) setAdmin(seesAdminPages(w)); }).catch(() => { if (live) setAdmin(false); });
    return () => { live = false; };
  }, []);

  const load = useCallback(async () => {
    const [l, g, j] = await Promise.all([read(LOOP), read(LEDGER), read(JOBS)]);
    setLoop(l);
    setLedger(g);
    setJobs(j);
  }, []);

  useEffect(() => { if (admin) load(); }, [admin, load]);

  if (!admin) return null;

  const stop = async () => {
    setStopping(true);
    try {
      const r = await apiJson(LOOP_STOP, { method: 'POST', body: { reason: 'stopped from the Governance Hub' } });
      setSaid(String(r?.basis ?? 'the loop is stopped'));
    } catch (e) {
      setSaid(`The stop was refused (${e instanceof ApiError ? `HTTP ${e.status}: ` : ''}${e instanceof Error ? e.message : String(e)}); the loop may still run.`);
    } finally {
      setStopping(false);
      load();
    }
  };

  const lb = ledger && ledger.ok ? ledger.body : null;
  const ledgerRead = lb && lb.state === 'read';
  const ledgerWhy = ledger && !ledger.ok ? ledger.why
    : lb && lb.state !== 'read' ? String(lb.why ?? lb.state ?? 'no reading') : '';
  const entered = ledgerRead ? lb.entered_by_the_owner ?? null : null;
  const stopped = loop && loop.ok ? loop.body.stopped === true : null;

  return (
    <section data-testid="loop-panel" className="p-4 rounded-2xl bg-slate-900 border border-slate-800 space-y-2">
      <h2 className="text-[10px] font-black uppercase tracking-[0.3em] text-slate-500">The loop</h2>
      <Row testid="loop-state" what="Loop"
        value={loop === null ? 'reading…' : loop.ok ? `${stopped ? 'Stopped' : 'Running'}${loop.body.basis ? ` - ${loop.body.basis}` : ''}` : `${NOT_AVAILABLE} (${loop.why})`}
        label={loop === null ? READING : loop.ok ? MEASURED : NOT_AVAILABLE} />
      <Row testid="loop-ledger-period" what="Money ledger's period"
        value={ledger === null ? 'reading…' : ledgerRead ? `${lb.period?.from} to ${lb.period?.to}: reserved ${lb.reserved}, settled ${lb.settled}, uncertain ${lb.uncertain} of a ceiling of ${lb.ceiling} (${lb.currency} micro-units)` : `${NOT_AVAILABLE} (${ledgerWhy})`}
        label={ledger === null ? READING : ledgerRead ? MEASURED : NOT_AVAILABLE} />
      <Row testid="loop-jobs" what="Jobs by state"
        value={jobs === null ? 'reading…' : jobs.ok ? Object.entries(jobs.body.counts ?? {}).map(([k, v]) => `${k} ${v}`).join(' · ') : `${NOT_AVAILABLE} (${jobs.why})`}
        label={jobs === null ? READING : jobs.ok ? MEASURED : NOT_AVAILABLE} />
      <Row testid="loop-record" what="Balance record"
        value={ledger === null ? 'reading…' : ledgerRead ? `entered ${lb.record_age_days} day(s) ago${lb.stale ? ' (stale)' : ''}; purchased balance zero: ${lb.purchased_balance_zero}; auto-reload off: ${lb.auto_reload_off}` : `${NOT_AVAILABLE} (${ledgerWhy})`}
        label={ledger === null ? READING : ledgerRead ? enteredOn(entered?.entered_on) : NOT_AVAILABLE} />
      <Row testid="loop-ci-minutes" what="CI minutes"
        value={ledger === null ? 'reading…' : entered?.ci_minutes ? String(entered.ci_minutes) : NOT_AVAILABLE}
        label={ledger === null ? READING : entered?.ci_minutes ? enteredOn(entered.entered_on) : `${NOT_AVAILABLE}: never fetched, only the Owner's entry is shown`} />
      <Row testid="loop-weekly-allowance" what="Session's weekly allowance"
        value={ledger === null ? 'reading…' : entered?.weekly_allowance ? String(entered.weekly_allowance) : NOT_AVAILABLE}
        label={ledger === null ? READING : entered?.weekly_allowance ? enteredOn(entered.entered_on) : `${NOT_AVAILABLE}: never fetched, only the Owner's entry is shown`} />
      <div className="flex flex-col gap-1 pt-1">
        <button type="button" data-testid="loop-stop" onClick={stop} disabled={stopping || stopped === true}
          className="w-fit px-4 py-2 rounded-xl text-[10px] font-black uppercase tracking-widest bg-slate-800 text-white disabled:opacity-50">
          {stopped ? 'The loop is stopped' : 'Stop the loop'}
        </button>
        <p className="text-[9px] text-slate-500">Only the Owner's command on the machine resumes it.</p>
        {said && <p data-testid="loop-stop-said" className="text-xs text-amber-400/90">{said}</p>}
      </div>
    </section>
  );
};
