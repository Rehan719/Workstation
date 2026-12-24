// G25 (W2320, W2321; P10.14, P10.23) - DOSSIERS, in the Review tab: a dossier of a declared type assembled by the
// server from the person's own enquiries, reviews, library sources and collections, in eight parts. The executive
// summary shows only sentences citing a span held in the person's store (the rest are listed as withheld, with why);
// the R&D opportunities are labelled as a model's suggestions, never findings; each translation section carries the
// server's sentence that it is not advice. Each dossier leaves as a file through the deliverables route, in the
// server's formats; every file is read back by the server before it is given. A held route (423) draws only the
// hold's sentence.
import React, { useCallback, useEffect, useRef, useState } from 'react';
import { HoldMark } from '../HoldMark';   // G81 - this section names its hold

import { apiJson, errorMessage } from '../../lib/api';
import { Read, TabState, readTab } from './scienceRead';

export const TYPES_URL = '/api/v1/science/dossier/types';
export const DOSSIERS_URL = '/api/v1/science/dossiers';
export const DOSSIER_URL = '/api/v1/science/dossier';
export const FORMATS = ['md', 'pdf', 'docx', 'pptx', 'xlsx', 'csv', 'json', 'bibtex', 'ris', 'html', 'txt'];

interface Types { types: Array<{ id: string; name: string; focus: string }>; parts: string[]; translation_said: string }
interface Listed { dossiers: Array<{ id: string; title: string; type: string; versions: number }> }
interface Version {
  version: number; evidence_cutoff: string; what_this_is: string; source_ids: string[];
  parts: {
    executive_summary: { sentences: Array<{ sentence: string; cites: string[] }>; withheld: Array<{ sentence: string; why: string }>; said: string };
    landscape: { by_year: Record<string, number>; said: string };
    rd_opportunities: { said: string; suggestions: string[] };
    translation: Array<{ section: string; said: string; assessment: string }>;
  };
}
export interface Dossier { id: string; title: string; type_name: string; versions: Version[] }

const box = 'rounded-lg border border-subtle bg-surface text-ink text-xs p-2';
const ids = (s: string) => s.split(/[\s,]+/).map(x => x.trim()).filter(Boolean);

export const DossierView: React.FC<{ d: Dossier }> = ({ d }) => {
  const v = d.versions[d.versions.length - 1];
  const p = v.parts;
  return (
    <article data-testid="dossier" className="space-y-2 text-xs text-ink border border-subtle rounded-lg p-3">
      <h5 className="font-black">{d.title} (version {v.version})</h5>
      <p data-testid="dossier-what" className="text-ink-muted">{v.what_this_is}. Evidence cutoff: {v.evidence_cutoff}.</p>
      <ul className="list-disc pl-4">
        {p.executive_summary.sentences.map((s, i) => <li key={i} data-testid="dossier-sentence">{s.sentence} [{s.cites.join(', ')}]</li>)}
      </ul>
      {p.executive_summary.withheld.length > 0 && (
        <ul className="list-disc pl-4 text-ink-muted">
          {p.executive_summary.withheld.map((s, i) => <li key={i} data-testid="dossier-withheld">Withheld: {s.why}</li>)}
        </ul>
      )}
      <p className="text-ink-muted">{p.executive_summary.said}</p>
      <p data-testid="dossier-landscape">{p.landscape.said}: {Object.entries(p.landscape.by_year).map(([y, n]) => `${y} (${n})`).join(', ')}</p>
      <p data-testid="dossier-rd">{p.rd_opportunities.said}</p>
      {p.rd_opportunities.suggestions.length > 0 && <ul className="list-disc pl-4">{p.rd_opportunities.suggestions.map((s, i) => <li key={i}>{s}</li>)}</ul>}
      {p.translation.map(t => (
        <p key={t.section} data-testid="dossier-translation">{t.section.replace(/_/g, ' ')}: {t.said}. {t.assessment}.</p>
      ))}
      <p className="space-x-2">Take it as:
        {FORMATS.map(f => (
          <a key={f} data-testid="dossier-export" className="underline text-ink-secondary ml-2"
            href={`/api/v1/deliverables/science/${encodeURIComponent(d.id)}/export?format=${f}`}>{f}</a>
        ))}
      </p>
    </article>
  );
};

export const ScienceDossier: React.FC = () => {
  const [types, setTypes] = useState<Read<Types>>({ state: 'reading' });
  const [listed, setListed] = useState<Read<Listed>>({ state: 'reading' });
  const [type, setType] = useState('');
  const [inputs, setInputs] = useState('');
  const [made, setMade] = useState<Dossier | null>(null);
  const [said, setSaid] = useState<string | null>(null);
  const alive = useRef(true);
  const load = useCallback(() => {
    readTab<Types>(TYPES_URL).then(r => { if (alive.current) setTypes(r); });
    readTab<Listed>(DOSSIERS_URL).then(r => { if (alive.current) setListed(r); });
  }, []);
  useEffect(() => { alive.current = true; load(); return () => { alive.current = false; }; }, [load]);
  const make = async () => {
    const all = ids(inputs);
    const by = (p: string) => all.filter(x => x.startsWith(p));
    try {
      setMade(await apiJson<Dossier>(DOSSIER_URL, { method: 'POST', body: { type: type || (types.state === 'ok' ? types.data.types[0].id : ''),
        inputs: { enquiry_ids: by('enq-'), review_ids: by('rev-'), source_ids: by('src-'), collection_ids: by('col-'), run_ids: by('run-') } } }));
      setSaid(null);
      load();
    } catch (e) { setSaid(errorMessage(e)); }
  };
  const open = async (id: string) => {
    try { setMade(await apiJson<Dossier>(`${DOSSIER_URL}/${encodeURIComponent(id)}`)); } catch (e) { setSaid(errorMessage(e)); }
  };
  if (types.state !== 'ok') return <TabState tab="dossier" read={types} />;
  return (
    <section data-testid="science-dossier" className="space-y-3">
      <HoldMark id="H48" />
      <h4 className="text-sm font-black text-ink">Dossiers</h4>
      <p className="text-xs text-ink-muted">Eight parts, each from your own records: {types.data.parts.map(p => p.replace(/_/g, ' ')).join(', ')}. Translation: {types.data.translation_said}.</p>
      <div className="flex flex-wrap gap-2">
        <select aria-label="Dossier type" value={type} onChange={e => setType(e.target.value)} className={box}>
          {types.data.types.map(t => <option key={t.id} value={t.id}>{t.name}</option>)}
        </select>
        <input aria-label="Records it draws on" value={inputs} onChange={e => setInputs(e.target.value)} className={box} placeholder="enq-..., rev-..., src-..., col-..., run-..." />
        <button type="button" className="px-3 py-1 rounded-lg border border-subtle text-ink text-xs" onClick={make} disabled={!ids(inputs).length}>Assemble</button>
      </div>
      {said && <p data-testid="dossier-said" className="text-xs text-warn">{said}</p>}
      {listed.state === 'ok' && listed.data.dossiers.map(x => (
        <button key={x.id} type="button" data-testid="dossier-listed" className="block text-xs underline text-ink-secondary" onClick={() => open(x.id)}>
          {x.title} ({x.versions} versions)
        </button>
      ))}
      {made && <DossierView d={made} />}
    </section>
  );
};

export default ScienceDossier;
