// G15 (W2312 + W2313 + W2319, P10.12 and P10.13) - THE REVIEW TAB: the caller's review runs (GET
// /api/v1/science/reviews), behind the hold of reviews and dossiers (HS-2).
//
// A run is made with its protocol: the question, the frame the person chooses (PICO, PICOS, PECO, PCC or SPIDER), the
// methodology and the search terms. A run opened shows its label in the server's words (a narrative, scoping or rapid
// review is never called systematic; "systematic review" only when two different accounts screened every record
// blind and each disagreement was resolved on record), and its flow counts as the server computed them from the
// run's records, labelled so. Each appraisal tool's form is listed as open, or with the server's sentence why it does
// not open (its terms not read). Nothing here screens, appraises or decides: the person does, by the server's routes.
import React, { useEffect, useState } from 'react';
import { HoldMark } from '../HoldMark';   // G81 - this section names its hold

import { apiJson, errorMessage } from '../../lib/api';
import { Read, TabState, readTab } from './scienceRead';

export const REVIEWS_URL = '/api/v1/science/reviews';

interface Reviews {
  reviews: Array<{ id: string; title: string; version: number; label: string; started: boolean; records: number }>;
  methodologies: string[];
  frames: Record<string, string[]>;
  appraisal_forms: Array<{ tool: string; name: string; opens: boolean; said: string | null }>;
  not_systematic: string;
  counts_said: string;
}

export const ScienceReview: React.FC = () => {
  const [read, setRead] = useState<Read<Reviews>>({ state: 'reading' });
  const [question, setQuestion] = useState('');
  const [terms, setTerms] = useState('');
  const [frame, setFrame] = useState('PICO');
  const [methodology, setMethodology] = useState('narrative');
  const [opened, setOpened] = useState<any>(null);
  const [said, setSaid] = useState('');

  const load = () => readTab<Reviews>(REVIEWS_URL).then(setRead);
  useEffect(() => { load(); }, []);
  if (read.state !== 'ok') return <TabState tab="review" read={read} />;
  const d = read.data;

  const make = async () => {
    try {
      await apiJson(REVIEWS_URL, { method: 'POST', body: { protocol: {
        question, frame, methodology, terms: terms.split(',').map(t => t.trim()).filter(Boolean) } } });
      setSaid('');
      await load();
    } catch (e) {
      setSaid(errorMessage(e));
    }
  };
  const open = async (id: string) => {
    try {
      setOpened(await apiJson(`${REVIEWS_URL}/${encodeURIComponent(id)}`));
      setSaid('');
    } catch (e) {
      setSaid(errorMessage(e));
    }
  };

  return (
    <div data-testid="science-review" className="space-y-6">
      <HoldMark id="H48" />
      <ul data-testid="science-appraisal-forms" className="text-xs text-ink-muted list-disc pl-4">
        {(d.appraisal_forms || []).map(f => (
          <li key={f.tool}>{f.name}: {f.opens ? 'its form opens' : String(f.said)}</li>
        ))}
      </ul>
      <div className="space-y-2">
        <label className="text-xs text-ink-muted flex flex-col gap-1">The review's question
          <textarea value={question} onChange={e => setQuestion(e.target.value)} rows={2} className="bg-surface border border-subtle rounded-lg p-2 text-sm text-ink" />
        </label>
        <label className="text-xs text-ink-muted flex flex-col gap-1">Search terms (comma separated)
          <input value={terms} onChange={e => setTerms(e.target.value)} className="bg-surface border border-subtle rounded-lg p-2 text-sm text-ink" />
        </label>
        <label className="text-xs text-ink-muted flex flex-col gap-1">Question frame
          <select value={frame} onChange={e => setFrame(e.target.value)} className="bg-surface border border-subtle rounded-lg p-2 text-sm text-ink">
            {Object.keys(d.frames || {}).map(f => <option key={f} value={f}>{f}</option>)}
          </select>
        </label>
        <label className="text-xs text-ink-muted flex flex-col gap-1">Methodology
          <select value={methodology} onChange={e => setMethodology(e.target.value)} className="bg-surface border border-subtle rounded-lg p-2 text-sm text-ink">
            {(d.methodologies || []).map(m => <option key={m} value={m}>{m}</option>)}
          </select>
        </label>
        <button type="button" onClick={make} disabled={!question.trim() || !terms.trim()} className="px-4 py-2 rounded-xl text-xs font-black bg-surface-raised text-highlight">Make the review run</button>
      </div>
      {said && <p data-testid="science-review-said" className="text-xs text-warn">{said}</p>}
      <ul data-testid="science-review-list" className="space-y-2">
        {d.reviews.length === 0 && <li className="text-xs text-ink-muted">You have no review runs here yet.</li>}
        {d.reviews.map(r => (
          <li key={r.id} className="text-xs text-ink-secondary">
            <button type="button" onClick={() => open(r.id)} className="underline">{r.title}</button>
            {' '}<span data-testid="science-review-label">{r.label}</span> · version {r.version} · {r.records} records
          </li>
        ))}
      </ul>
      {opened && (
        <div data-testid="science-review-opened" className="text-xs text-ink-secondary space-y-1">
          <p data-testid="science-review-opened-label">{String(opened.label ?? '')}</p>
          {opened.flow ? (
            <dl data-testid="science-review-flow" className="grid grid-cols-2 gap-1">
              <dt>Records identified</dt><dd>{String(opened.flow.identification?.records_identified)}</dd>
              <dt>Duplicates removed</dt><dd>{String(opened.flow.identification?.duplicates_removed)}</dd>
              <dt>Records screened</dt><dd>{String(opened.flow.screening?.records_screened)}</dd>
              <dt>Records excluded</dt><dd>{String(opened.flow.screening?.records_excluded)}</dd>
              <dt>Records included</dt><dd>{String(opened.flow.included?.records_included)}</dd>
              <dt className="col-span-2 text-xs text-ink-muted">{String(opened.flow.said)}</dt>
            </dl>
          ) : <p className="text-xs text-ink-muted">The counts are shown once every screener has recorded each decision.</p>}
        </div>
      )}
    </div>
  );
};

export default ScienceReview;
