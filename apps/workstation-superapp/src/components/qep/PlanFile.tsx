import React, { useEffect, useState } from 'react';
import { apiJson, errorMessage } from '../../lib/api';

//  W1908 (P6.4 clause 3) - THE LEARNER'S OWN PORTION PLAN AS A FILE. Export downloads the portions the learner set;
//  import reads a file the learner chooses (bounded here and again by the server), and the server checks every portion,
//  keeps the plan marked "imported by you" and names each field it dropped (a teacher's or circle's among them): this
//  page never says a teacher or a circle set a plan, whatever the file says. Every sentence is the server's.
type Portion = { track: string; unit: string; start: unknown; end: unknown; set_at?: string };
type Kept = { imported_said: string; imported_basis: string; imported_at: string; portions: Portion[]; dropped: string[] };
type Dropped = { field: string; why: string };

export const PlanFile: React.FC<{ uid: string; mostBytes: number }> = ({ uid, mostBytes }) => {
  const [kept, setKept] = useState<Kept | null>(null);
  const [dropped, setDropped] = useState<Dropped[]>([]);
  const [msg, setMsg] = useState('');
  const [busy, setBusy] = useState(false);
  const base = `/api/v1/qep/memorisation/plan/${encodeURIComponent(uid)}`;
  useEffect(() => {
    let live = true;
    apiJson<{ plan: Kept | null }>(`${base}/imported`).then(d => { if (live) setKept(d.plan ?? null); })
      .catch(e => { if (live) setMsg(`Your imported plan could not be read: ${errorMessage(e)}`); });
    return () => { live = false; };
  }, [base]);
  const exportPlan = async () => {
    setMsg('');
    try {
      const d = await apiJson<{ file: object; file_name: string }>(`${base}/export`);
      const url = URL.createObjectURL(new Blob([JSON.stringify(d.file, null, 1)], { type: 'application/json' }));
      const a = document.createElement('a');
      a.href = url; a.download = d.file_name; a.click();
      URL.revokeObjectURL(url);
    } catch (e) { setMsg(errorMessage(e)); }
  };
  const importPlan = async (f: File | undefined) => {
    if (!f) return;
    setMsg(''); setDropped([]);
    if (f.size > mostBytes) { setMsg(`Nothing was kept: a plan file is at most ${mostBytes} bytes.`); return; }
    let doc: unknown;
    try { doc = JSON.parse(await f.text()); } catch { setMsg('Nothing was kept: the file is not JSON text.'); return; }
    setBusy(true);
    try {
      const d = await apiJson<{ plan: Kept; dropped: Dropped[] }>(`${base}/import`, { method: 'POST', body: doc });
      setKept(d.plan); setDropped(d.dropped ?? []);
    } catch (e) { setMsg(errorMessage(e)); }
    setBusy(false);
  };
  return (
    <section data-testid="plan-file" aria-label="Your portion plan as a file" className="mt-2 flex flex-col gap-1">
      <div className="flex gap-2 items-center">
        <button type="button" data-testid="plan-export" onClick={() => void exportPlan()}
          className="text-[9px] text-sky-400 underline">Export my portion plan</button>
        <label className="text-[9px] text-slate-300">
          Import a portion plan
          <input type="file" accept="application/json,.json" data-testid="plan-import" disabled={busy}
            onChange={e => void importPlan(e.target.files?.[0])} className="ml-1 text-[9px]" />
        </label>
      </div>
      {msg && <p role="alert" data-testid="plan-message" className="text-[9px] text-amber-300/90">{msg}</p>}
      {dropped.length > 0 && (
        <ul data-testid="plan-dropped" className="text-[9px] text-amber-200/90">
          {dropped.map((d, i) => <li key={`${i}-${d.field}`}>{d.field}: {d.why}</li>)}
        </ul>
      )}
      {kept && (
        <div data-testid="plan-kept" className="text-[9px] text-slate-300">
          <p data-testid="plan-kept-said" className="font-bold">{kept.imported_said}</p>
          <p className="text-slate-500">{kept.imported_basis}</p>
          <ul>{kept.portions.map(p => <li key={p.track}>{p.track}: {p.unit} {String(p.start)} to {String(p.end)}</li>)}</ul>
        </div>
      )}
    </section>
  );
};
