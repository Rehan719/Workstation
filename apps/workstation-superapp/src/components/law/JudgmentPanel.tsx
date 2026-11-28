import React, { useState } from 'react';
import { apiJson, errorMessage } from '../../lib/api';
import { Licence, licenceSaid } from './GuidancePanel';

//  W1807 (P5.20 clause 1) - ONE JUDGMENT, QUOTED WORD FOR WORD. Named by its neutral citation and fetched only when
//  asked; the paragraphs asked for (at most ten) are quoted as the publisher gave them. There is no search, list or
//  feed of judgments, and nothing here says what a judgment decided beyond its quoted words.
type Quoted = { paragraph: number; blocks: string[] };
type Judgment = {
  citation: string; name: string | null; judgment_dated: string | null; quoted: Quoted[]; publisher: string;
  address: string; fetched_at: string; licence: Licence; not_shown?: string; no_index: string; kept: string;
  what_this_is: string; fidelity: { checked: boolean; matches: boolean; basis: string };
};

const JudgmentPanel: React.FC = () => {
  const [citation, setCitation] = useState('');
  const [paragraph, setParagraph] = useState('');
  const [to, setTo] = useState('');
  const [busy, setBusy] = useState(false);
  const [got, setGot] = useState<Judgment | null>(null);
  const [refusal, setRefusal] = useState('');

  const read = async () => {
    setBusy(true); setRefusal(''); setGot(null);
    const q = `paragraph=${encodeURIComponent(paragraph.trim())}` + (to.trim() ? `&to=${encodeURIComponent(to.trim())}` : '');
    try { setGot(await apiJson(`/api/v1/law/judgment/${encodeURIComponent(citation.trim())}?${q}`)); }
    catch (e) { setRefusal(errorMessage(e)); }
    setBusy(false);
  };
  const field = 'bg-slate-900 border border-slate-800 rounded-lg px-2 py-1 text-[11px] text-slate-200';

  return (
    <div data-testid="law-judgment-panel" className="space-y-3">
      <h3 className="text-sm font-black text-white uppercase tracking-tight">Read a judgment itself</h3>
      <p className="text-[10px] text-slate-500">
        One judgment, named by its neutral citation, fetched from the official judgments service when you ask, and the
        paragraphs you ask for quoted word for word. There is no search. It is not advice and not a summary of what the
        court decided.
      </p>
      <div className="flex flex-wrap gap-2 items-end">
        <label className="text-[9px] text-slate-500">Neutral citation<br />
          <input aria-label="Neutral citation" value={citation} onChange={e => setCitation(e.target.value)} placeholder="[2099] UKSC 1"
            className={`${field} w-48`} /></label>
        <label className="text-[9px] text-slate-500">Paragraph<br /><input aria-label="Paragraph" value={paragraph} onChange={e => setParagraph(e.target.value)} className={`${field} w-16`} /></label>
        <label className="text-[9px] text-slate-500">To paragraph<br /><input aria-label="To paragraph" value={to} onChange={e => setTo(e.target.value)} className={`${field} w-16`} /></label>
        <button type="button" onClick={read} disabled={busy || !citation.trim() || !paragraph.trim()}
          className="px-3 py-1.5 rounded-lg bg-slate-800 text-aura text-[10px] font-black uppercase disabled:opacity-40">
          {busy ? 'Fetching…' : 'Quote it'}
        </button>
      </div>
      {refusal && <p data-testid="law-judgment-refusal" className="text-[11px] text-amber-300/90">{refusal}</p>}
      {got && (
        <div data-testid="law-judgment-text" className="p-3 rounded-xl bg-slate-950 border border-slate-900">
          <p className="text-[12px] text-white font-bold">{got.name ?? 'name not given by the publisher'} — {got.citation}{got.judgment_dated ? ` (${got.judgment_dated})` : ''}</p>
          <div className="mt-2 space-y-2">
            {got.quoted.map(q => (
              <div key={q.paragraph} data-testid="law-judgment-paragraph">
                {q.blocks.map((b, i) => (
                  <p key={i} className="text-[12px] text-slate-200 leading-relaxed">
                    {i === 0 && <span className="text-slate-500">{q.paragraph}. </span>}{b}
                  </p>
                ))}
              </div>
            ))}
          </div>
          <div data-testid="law-judgment-source" className="mt-3 pt-2 border-t border-slate-900 text-[9px] text-slate-500 space-y-0.5">
            <p>{got.what_this_is}.</p>
            <p data-testid="law-judgment-publisher">Publisher: {got.publisher} · <a href={got.address} target="_blank" rel="noreferrer" className="underline text-sky-400">{got.address}</a> · fetched {got.fetched_at}</p>
            {got.not_shown && <p className="text-amber-300/90">{got.not_shown}.</p>}
            <p data-testid="law-judgment-fidelity">{got.fidelity.basis}</p>
            <p data-testid="law-judgment-licence">{licenceSaid(got.licence)}{got.licence.licence_text ? ` The licence's own text: ${got.licence.licence_text.status === 'current' ? 'read' : 'not read by this platform'} (row ${got.licence.licence_text.row}).` : ''}</p>
            <p>{got.no_index}.</p>
            <p>{got.kept}.</p>
          </div>
        </div>
      )}
    </div>
  );
};

export default JudgmentPanel;
