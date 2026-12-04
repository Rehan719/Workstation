// W1768 (merged round M31, P5.1) - THE COCKPIT'S DOMAINS TAB: the entity reaches the platform's other surfaces.
//
// Drawn from GET /api/v1/vsb/{id}/domains alone (it writes nothing): every Domain and the Quran platform, each with the
// price catalogue's own sentence beside it (this page types no price and no word of one), each Domain's tools with the
// tier of review each has reached and a link to the Domain's page, the records that concern this entity (the caller's
// own agreements, assets and - F03 (W1972) - GMP records, each GMP record with its QA state and never its body), and
// what is not listed, in the server's words.
//
// THE INSTRUMENT CELL, ON AN OBJECTIVE: "What would deliver this?" is the founder's first click: POST
// /api/v1/resources/cell/propose with the objective's own words (and, when the cell suggests capabilities, once more
// with them stated): a proposal, which saves nothing and runs nothing. "Run it" is the second click: the proposal's
// resources composed (POST /api/v1/resources/compose), run (POST /api/v1/resources/compositions/{id}/run) and the run
// read back by the cell (POST /api/v1/resources/cell/verify). Nothing runs on its own. The cell's usage area is the
// entity's Domain where it is one, so a religion or care entity is offered only what declares that area.
import React, { useEffect, useRef, useState } from 'react';
import { errorMessage } from '../lib/api';   // W1015 - a caught failure, said as what it was

type Tool = { tool: string; endpoint: string; tier: string; tier_label: string; tier_basis?: string };
type DomainRow = { domain: string; label: string; page: string; free_always: boolean; price_said: string | null; tools: Tool[] };
type Answer = {
  vsb_id: string; domains: DomainRow[]; qep: { name: string; label?: string; page: string; price_said: string | null };
  records: {
    agreements: { id: string; title?: string }[]; assets: { id: string; what?: string }[]; said: string;
    gmp?: { record_id: string; kind?: string; state?: string }[]; gmp_said?: string;   // F03 (W1972)
  };
  not_listed: string[]; basis: string;
};

async function reason(r: Response): Promise<string> {
  try {
    const d = (await r.json())?.detail;
    return typeof d === 'string' ? d : `the server answered ${r.status}`;
  } catch {
    return `the server answered ${r.status}`;
  }
}

async function post(url: string, body: unknown): Promise<any> {
  const r = await fetch(url, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
  if (!r.ok) throw new Error(await reason(r));
  return r.json();
}

const ObjectiveCell: React.FC<{ objective: string; index: number; usageArea?: string }> = ({ objective, index, usageArea }) => {
  const [proposal, setProposal] = useState<any>(null);
  const [run, setRun] = useState<any>(null);
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState('');
  const area = usageArea ? { usage_area: usageArea } : {};
  const ask = async () => {
    setBusy(true); setMsg(''); setRun(null);
    try {
      let p = await post('/api/v1/resources/cell/propose', { objective, ...area });
      const caps = (p?.suggested_requirements || []).map((s: any) => s.capability);
      if (!p?.selection && caps.length) p = await post('/api/v1/resources/cell/propose', { objective, required_capabilities: caps, ...area });
      setProposal(p);
    } catch (e: unknown) { setMsg(`No proposal: ${errorMessage(e)}`); }
    setBusy(false);
  };
  const runIt = async () => {
    const ids = (proposal?.selection?.selected || []).map((s: any) => s.id);
    setBusy(true); setMsg('');
    try {
      const comp = await post('/api/v1/resources/compose', { name: objective.slice(0, 80), resource_ids: ids, ...area });
      const ran = await post(`/api/v1/resources/compositions/${encodeURIComponent(comp.id)}/run`, { objective });
      setRun(await post('/api/v1/resources/cell/verify', { run_id: ran.run_id, criteria: [] }));
    } catch (e: unknown) { setMsg(`Not run: ${errorMessage(e)}`); }
    setBusy(false);
  };
  const selected = proposal?.selection?.selected || [];
  return (
    <div data-testid={`domains-objective-${index}`} className="space-y-1 border-t border-slate-800 pt-2">
      <p className="text-[11px] text-slate-300">{objective}</p>
      <button type="button" data-testid={`domains-cell-ask-${index}`} disabled={busy} onClick={ask}
        className="text-[10px] px-3 py-1 rounded-lg bg-slate-800 text-highlight font-bold">What would deliver this?</button>
      {proposal && (
        <div data-testid={`domains-cell-proposal-${index}`} className="text-[10px] text-slate-400 space-y-1">
          <p>{proposal.what_this_is}</p>
          {selected.length > 0
            ? <p>Proposed: {selected.map((s: any) => s.name || s.id).join(', ')}</p>
            : <p>{proposal.selection?.uncovered_basis || proposal.suggestion_basis}</p>}
          {selected.length > 0 && !run && (
            <button type="button" data-testid={`domains-cell-run-${index}`} disabled={busy} onClick={runIt}
              className="text-[10px] px-3 py-1 rounded-lg border border-slate-700 text-slate-300">Run it</button>
          )}
        </div>
      )}
      {run && (
        <p data-testid={`domains-cell-ran-${index}`} className="text-[10px] text-slate-400">
          Ran as {run.run_id}: attempted {(run.attempted || []).join(', ') || 'nothing'}. {run.attempt_basis}
        </p>
      )}
      {msg && <p role="status" className="text-[10px] text-amber-400" data-testid={`domains-cell-message-${index}`}>{msg}</p>}
    </div>
  );
};

export const CockpitDomains: React.FC<{ vsbId: string; objectives?: string[]; domain?: string }> = ({ vsbId, objectives, domain }) => {
  const [answer, setAnswer] = useState<Answer | null>(null);
  const [unread, setUnread] = useState('');
  const asked = useRef(vsbId);
  asked.current = vsbId;
  useEffect(() => {
    setAnswer(null); setUnread('');
    if (!vsbId) return;
    const id = vsbId;
    fetch(`/api/v1/vsb/${encodeURIComponent(id)}/domains`).then(async r => {
      if (asked.current !== id) return;
      if (!r.ok) { setUnread(await reason(r)); return; }
      setAnswer(await r.json());
    }).catch(() => { if (asked.current === id) setUnread('The Domains could not be read: the backend did not answer.'); });
  }, [vsbId]);
  if (unread) return <p role="status" data-testid="cockpit-domains-unread" className="text-xs text-amber-400">{unread}</p>;
  if (!answer) return <p data-testid="cockpit-domains-reading" className="text-xs text-slate-500">Reading the Domains…</p>;
  const area = answer.domains.some(d => d.domain === domain) ? domain : undefined;
  return (
    <div data-testid="cockpit-domains" className="space-y-4">
      <p className="text-[10px] text-slate-500 leading-relaxed" data-testid="cockpit-domains-basis">{answer.basis}</p>
      <div className="grid md:grid-cols-2 gap-3">
        {answer.domains.map(d => (
          <div key={d.domain} data-testid={`cockpit-domain-${d.domain}`} className="p-3 rounded-xl border border-slate-800 space-y-1">
            <a href={d.page} className="text-sm font-bold text-highlight underline">{d.label}</a>
            {d.price_said && <p className="text-[10px] text-slate-400">{d.price_said}</p>}
            <ul className="space-y-0.5">
              {d.tools.map(t => (
                <li key={t.endpoint} className="text-[10px] text-slate-300">
                  <a href={d.page} className="underline">{t.tool}</a> <span className="text-slate-500">— {t.tier_label}</span>
                </li>
              ))}
            </ul>
          </div>
        ))}
        <div data-testid="cockpit-domain-qep" className="p-3 rounded-xl border border-slate-800 space-y-1">
          <a href={answer.qep.page} className="text-sm font-bold text-highlight underline">{answer.qep.label || answer.qep.name}</a>
          {answer.qep.price_said && <p className="text-[10px] text-slate-400">{answer.qep.price_said}</p>}
        </div>
      </div>
      <div data-testid="cockpit-domains-records" className="space-y-1">
        <p className="text-[10px] font-black uppercase tracking-widest text-slate-400">Records that concern this entity</p>
        <p className="text-[10px] text-slate-500">{answer.records.said}</p>
        {answer.records.agreements.map(a => <p key={a.id} className="text-[11px] text-slate-300">Agreement: {a.title || a.id}</p>)}
        {answer.records.assets.map(a => <p key={a.id} className="text-[11px] text-slate-300">Asset: {a.what || a.id}</p>)}
        {answer.records.gmp_said && <p data-testid="cockpit-domains-gmp-said" className="text-[10px] text-slate-500">{answer.records.gmp_said}</p>}
        {(answer.records.gmp || []).map(g => (
          <p key={g.record_id} data-testid="cockpit-domains-gmp" className="text-[11px] text-slate-300">
            GMP record: {g.record_id}{g.kind ? ` (${g.kind})` : ''}{g.state ? ` - ${g.state}` : ''}
          </p>
        ))}
        {answer.not_listed.map(s => <p key={s} className="text-[10px] text-slate-500">{s}</p>)}
      </div>
      <div data-testid="cockpit-domains-objectives" className="space-y-2">
        <p className="text-[10px] font-black uppercase tracking-widest text-slate-400">Your objectives and the Instrument Cell</p>
        {(objectives || []).length === 0
          ? <p className="text-[10px] text-slate-500">This entity's plan holds no objective yet, so there is nothing to ask the Instrument Cell about.</p>
          : (objectives || []).map((o, i) => <ObjectiveCell key={`${i}-${o}`} objective={o} index={i} usageArea={area} />)}
      </div>
    </div>
  );
};
