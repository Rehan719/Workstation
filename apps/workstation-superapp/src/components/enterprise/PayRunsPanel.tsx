// W1801 (merged round M11; P5.8 clause 2) - AN ENTITY'S VIRTUAL PAY RUNS, on its page. GET /api/v1/people/{vsb_id}/
// pay-runs gives the runs, the seats a person holds (the only seats a run can pay) and the route's three sentences:
// the amount leaves the simulation and pays nobody; no tax, pension or statutory figure is computed; a real payroll
// needs a payroll provider and an accountant. A run is composed from amounts the person enters (never computed), is
// held at Change Control whatever its size and posts nothing; its release is asked after a person's decision. Every
// sentence and refusal is the server's; a failed read is said and never drawn as no runs.
import React, { useEffect, useRef, useState } from 'react';
import { apiJson, errorMessage } from '../../lib/api';
import type { Seat } from './SeatsPanel';

interface Line { seat_id: string; title: string; label: string; amount_wst: number }
interface Run {
  run_id: string; vsb_id: string; lines: Line[]; total_wst: number; currency: string; status: string;
  cca_id: string; composed_by: string; composed_at: string; postings: string[]; released_at: string | null;
  note: string; real_money_moved: boolean;
}
interface Runs { vsb_id: string; runs: Run[]; payable_seats: Seat[]; said: string[]; approver: string | null }

export const PayRunsPanel: React.FC<{ vsbId: string }> = ({ vsbId }) => {
  const [runs, setRuns] = useState<Runs | null>(null);
  const [readError, setReadError] = useState('');
  const [amounts, setAmounts] = useState<Record<string, string>>({});
  const [refused, setRefused] = useState('');
  const [busy, setBusy] = useState(false);
  const base = `/api/v1/people/${encodeURIComponent(vsbId)}/pay-runs`;
  const baseRef = useRef(base);
  baseRef.current = base;

  const read = async (issuedFor: string) => {
    try {
      const r = await apiJson<Runs>(issuedFor);
      if (issuedFor !== baseRef.current) return;
      setRuns(r); setReadError('');
    } catch (e) {
      if (issuedFor !== baseRef.current) return;
      setRuns(null); setReadError(errorMessage(e));
    }
  };

  useEffect(() => {
    setRuns(null); setReadError(''); setRefused(''); setAmounts({}); setBusy(false);
    read(base);
  }, [base]);

  const act = async (url: string, body?: unknown) => {
    const issuedFor = base;
    setBusy(true); setRefused('');
    try {
      await apiJson(url, { method: 'POST', ...(body !== undefined ? { body } : {}) });
      if (issuedFor !== baseRef.current) return;
      setAmounts({});
      await read(issuedFor);
    } catch (e) {
      if (issuedFor !== baseRef.current) return;
      setRefused(errorMessage(e));
    } finally {
      if (issuedFor === baseRef.current) setBusy(false);
    }
  };

  const compose = () => {
    const lines = Object.entries(amounts).filter(([, v]) => v.trim() !== '')
      .map(([seat_id, v]) => ({ seat_id, amount_wst: Number(v) }));
    return act(base, { lines });
  };

  const field = 'bg-slate-950 border border-slate-800 rounded-lg p-2 text-xs text-white';
  return (
    <div data-testid="entity-pay-runs" className="space-y-3">
      <h4 className="text-[10px] font-black uppercase tracking-widest text-highlight">Virtual pay runs</h4>
      {readError ? (
        <p data-testid="pay-runs-unread" role="alert" className="text-[11px] font-bold text-amber-400 leading-relaxed">
          Could not read this entity's pay runs — {readError}
        </p>
      ) : !runs ? (
        <p className="text-[10px] text-slate-600">Reading this entity's pay runs…</p>
      ) : (
        <>
          <ul data-testid="pay-runs-said" className="space-y-1">
            {runs.said.map(s => <li key={s} className="text-[11px] text-slate-300 leading-relaxed">{s}</li>)}
          </ul>
          {runs.approver && <p data-testid="pay-runs-approver" className="text-[10px] text-slate-500">{runs.approver}</p>}
          {runs.payable_seats.length === 0 ? (
            <p data-testid="pay-runs-no-seats" className="text-[10px] text-slate-600">No seat of this entity is held by a person, so no pay run can be composed.</p>
          ) : (
            <div className="space-y-2">
              {runs.payable_seats.map(s => (
                <label key={s.seat_id} className="flex gap-2 items-center text-[11px] text-slate-300">
                  <span>{s.title} — {s.fill.label}</span>
                  <input value={amounts[s.seat_id] ?? ''} inputMode="decimal" aria-label={`Amount in WST for ${s.title}`}
                    placeholder="WST" onChange={e => setAmounts(a => ({ ...a, [s.seat_id]: e.target.value }))} className={field} />
                </label>
              ))}
              <button type="button" disabled={busy} onClick={compose}
                className="text-[10px] font-black uppercase text-sovereign bg-highlight px-3 py-1.5 rounded-lg">Compose a pay run</button>
            </div>
          )}
          {runs.runs.map(r => (
            <div key={r.run_id} data-testid={`pay-run-${r.run_id}`} className="p-3 rounded-xl bg-slate-900 border border-slate-800 space-y-1">
              <p className="text-sm font-black text-white">{r.run_id} — {r.total_wst} {r.currency} (virtual) — {r.status}</p>
              <p className="text-[10px] text-slate-400">Change Control record {r.cca_id}; composed by {r.composed_by} on {r.composed_at}</p>
              {r.lines.map(l => <p key={l.seat_id} className="text-[10px] text-slate-400">{l.title} — {l.label}: {l.amount_wst} WST</p>)}
              <p className="text-[10px] text-slate-300">{r.note}</p>
              {r.status === 'held' && (
                <button type="button" disabled={busy} onClick={() => act(`${base}/${encodeURIComponent(r.run_id)}/release`)}
                  className="text-[10px] font-black uppercase text-slate-300 border border-slate-700 px-3 py-1.5 rounded-lg">Ask for its release</button>
              )}
            </div>
          ))}
          {refused && <p data-testid="pay-runs-refused" role="alert" className="text-[11px] font-bold text-amber-400 leading-relaxed">{refused}</p>}
        </>
      )}
    </div>
  );
};
