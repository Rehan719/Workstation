import React, { useState } from 'react';
import { apiJson, errorMessage } from '../../lib/api';

//  W1807 (P5.20 clause 1) - ONE PAGE OF OFFICIAL GUIDANCE, WORD FOR WORD, FROM GOV.UK. Only a page that is a row of the
//  register of sources is fetched, and only when asked; nothing here is composed by a model, and the page's words,
//  publisher, address, dates and licence are the server's answer as it gave them.
type Part = { kind: string; text: string };
export type Licence = { row: string; name: string; says: string; page: string; read_on: string;
  licence_text?: { row: string; status: string; not_read?: string | null } };
type Guidance = {
  title: string | null; parts: Part[]; publisher: string; address: string; read_at: string; fetched_at: string;
  publisher_updated: string | null; licence: Licence; register_row: string; not_shown?: string; kept: string;
  what_this_is: string; fidelity: { checked: boolean; matches: boolean; basis: string };
};

export const licenceSaid = (l: Licence) =>
  `Licence: ${l.name}. ${l.says} (the register's row ${l.row}, read at ${l.page} on ${l.read_on}).`;

const GuidancePanel: React.FC = () => {
  const [path, setPath] = useState('');
  const [busy, setBusy] = useState(false);
  const [got, setGot] = useState<Guidance | null>(null);
  const [refusal, setRefusal] = useState('');

  const read = async () => {
    setBusy(true); setRefusal(''); setGot(null);
    const p = path.trim().replace(/^\/+/, '').split('/').map(encodeURIComponent).join('/');
    try { setGot(await apiJson(`/api/v1/law/guidance/${p}`)); } catch (e) { setRefusal(errorMessage(e)); }
    setBusy(false);
  };
  const field = 'bg-slate-900 border border-slate-800 rounded-lg px-2 py-1 text-[11px] text-slate-200';

  return (
    <div data-testid="law-guidance-panel" className="space-y-3">
      <h3 className="text-sm font-black text-white uppercase tracking-tight">Read official guidance itself</h3>
      <p className="text-[10px] text-slate-500">
        One GOV.UK page, word for word, fetched from GOV.UK when you ask. Only a page in this platform's register of
        sources is fetched. It is not advice and not an explanation.
      </p>
      <div className="flex flex-wrap gap-2 items-end">
        <label className="text-[9px] text-slate-500">GOV.UK page<br />
          <input aria-label="GOV.UK page" value={path} onChange={e => setPath(e.target.value)} placeholder="/employment-tribunals"
            className={`${field} w-64`} /></label>
        <button type="button" onClick={read} disabled={busy || !path.trim()}
          className="px-3 py-1.5 rounded-lg bg-slate-800 text-aura text-[10px] font-black uppercase disabled:opacity-40">
          {busy ? 'Fetching…' : 'Read the page'}
        </button>
      </div>
      {refusal && <p data-testid="law-guidance-refusal" className="text-[11px] text-amber-300/90">{refusal}</p>}
      {got && (
        <div data-testid="law-guidance-text" className="p-3 rounded-xl bg-slate-950 border border-slate-900">
          <p className="text-[12px] text-white font-bold">{got.title ?? 'title not given by the publisher'}</p>
          <div className="mt-2 space-y-1">
            {got.parts.map((p, i) => (
              <p key={i} className={p.kind === 'heading' ? 'text-[12px] text-white font-bold pt-1' : 'text-[12px] text-slate-200 leading-relaxed'}>
                {p.kind === 'item' && <span className="text-slate-500">• </span>}{p.text}
              </p>
            ))}
          </div>
          <div data-testid="law-guidance-source" className="mt-3 pt-2 border-t border-slate-900 text-[9px] text-slate-500 space-y-0.5">
            <p>{got.what_this_is}.</p>
            <p data-testid="law-guidance-publisher">Publisher: {got.publisher} · <a href={got.address} target="_blank" rel="noreferrer" className="underline text-sky-400">{got.address}</a> · fetched {got.fetched_at}</p>
            <p>Last updated by the publisher: {got.publisher_updated ?? 'not stated'} · read at {got.read_at}</p>
            {got.not_shown && <p className="text-amber-300/90">{got.not_shown}.</p>}
            <p data-testid="law-guidance-fidelity">{got.fidelity.basis}</p>
            <p data-testid="law-guidance-licence">{licenceSaid(got.licence)}</p>
            <p>{got.kept}.</p>
          </div>
        </div>
      )}
    </div>
  );
};

export default GuidancePanel;
