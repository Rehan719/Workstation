// W2014 (P7.12 clause 2; merged round G07, absorbing N07) - THE COMMISSION TRACE: each commission with its chain -
// source, Change Control record, specification, jobs, sandbox and verifier results, the loop reviewer's outcome, the
// package, whether the chain landed it and the rows it closes - every figure with its label as the route gives it:
// measured (read now from the platform's own record), entered by the Owner, or not available (with the server's why,
// never shown as zero or as done). The product never lands a package: "landed" is always the chain's to say.
//
// On the Governance Hub it shows the platform's commissions, to an administrator only (a session that is not an
// administrator's is shown nothing and reads nothing). In an entity's cockpit (`entity`) it shows that entity's
// commissions, which the routes answer to its founder only (W2013); anyone else is answered as for no commission.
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
  ['rows', 'Rows'], ['verification', 'Verification'],
];

type Fig = { value: unknown; label: string; why?: string };

const show = (v: unknown): string => {
  if (v === null || v === undefined) return '-';
  if (Array.isArray(v)) return v.length ? v.map(show).join(' · ') : 'none';
  if (typeof v === 'object') {
    return Object.entries(v as Record<string, unknown>).map(([k, x]) => `${k.replace(/_/g, ' ')}: ${show(x)}`).join(', ');
  }
  return String(v);
};

export const CommissionTrace: React.FC<{ entity?: string }> = ({ entity }) => {
  const [may, setMay] = useState<boolean | null>(entity ? true : null);
  const [list, setList] = useState<{ ok: true; rows: any[] } | { ok: false; why: string } | null>(null);
  const [open, setOpen] = useState<string | null>(null);
  const [trace, setTrace] = useState<{ ok: true; body: Record<string, Fig> } | { ok: false; why: string } | null>(null);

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
  }, [entity]);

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
    <section data-testid="commission-trace" className="p-4 rounded-2xl bg-slate-900 border border-slate-800 space-y-2">
      <h2 className="text-[10px] font-black uppercase tracking-[0.3em] text-slate-500">
        {entity ? "This entity's commissions" : "The loop's commissions"}
      </h2>
      {list === null && <p className="text-xs text-slate-500">reading…</p>}
      {list && !list.ok && <p data-testid="commission-trace-unread" className="text-xs text-amber-400/90">
        not available ({list.why})</p>}
      {list && list.ok && list.rows.length === 0 && <p data-testid="commission-trace-none" className="text-xs text-slate-400">
        No commission is recorded.</p>}
      {list && list.ok && list.rows.map((c: any) => (
        <button key={c.id} type="button" data-testid={`commission-trace-open-${c.id}`} onClick={() => pick(c.id)}
          className="block text-left text-xs text-white hover:text-aura">
          {c.id} · {c.state} · {String(c.need?.what ?? '')}
        </button>
      ))}
      {open && trace === null && <p className="text-xs text-slate-500">reading the chain…</p>}
      {open && trace && !trace.ok && <p data-testid="commission-trace-refused" className="text-xs text-amber-400/90">
        The chain could not be read ({trace.why}).</p>}
      {open && trace && trace.ok && (
        <div data-testid="commission-trace-chain" className="space-y-1">
          {PARTS.map(([key, what]) => {
            const f = trace.body[key] as Fig | undefined;
            return (
              <div key={key} data-testid={`commission-trace-${key}`} className="flex flex-col gap-0.5 py-1 border-b border-slate-800">
                <span className="text-[9px] font-black uppercase tracking-widest text-slate-500">{what}</span>
                <span className="text-xs text-white">{f ? show(f.value) : '-'}</span>
                <span className="text-[9px] text-slate-500">{f ? `${f.label}${f.why ? `: ${f.why}` : ''}` : 'not available: the route gave no figure'}</span>
              </div>
            );
          })}
        </div>
      )}
    </section>
  );
};
