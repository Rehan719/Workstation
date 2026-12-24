// G33 (W2322, W2323; P10.17) - THE OBSERVATORY, in the Manage tab: the person's own saved topics, each run by hand
// (a schedule only while the Owner's switch is on, which the server says), and what a run found as the server
// reported it: new records, preprint-to-publication links, status changes on records the person holds, a registry's
// changed status, and an update proposal for a watched review that the person accepts or dismisses (nothing is
// edited in place). Beside it, the second providers' state: each answers only from the Owner's recorded held copy,
// with the licence the Owner recorded; nothing is fetched. A held route (423) draws only the hold's sentence.
import React, { useCallback, useEffect, useRef, useState } from 'react';
import { HoldMark } from '../HoldMark';   // G81 - this section names its hold

import { apiJson, errorMessage } from '../../lib/api';
import { Read, TabState, readTab } from './scienceRead';

export const TOPICS_URL = '/api/v1/science/observatory/topics';
export const HELD_URL = '/api/v1/science/providers/held';

interface Report {
  at: string; by: string; said: string; first: boolean; notice: string;
  new: Array<{ key: string; title?: string; provider: string }>;
  preprint_links: Array<{ preprint: string; publication_doi: string; publication_held: boolean }>;
  status_changes: Array<{ source_id: string; title?: string; from: string; to: string; said_by?: string }>;
  registration_changes: Array<{ key: string; title?: string; from: string; to: string }>;
  proposal: { review: string; proposal_id: string | null; said: string } | null;
}
interface Topic {
  id: string; title: string; question: string; terms: string[]; providers: string[]; cadence: string;
  last_run_at: string | null; runs: Report[];
}
interface Topics { topics: Topic[]; cadences: string[]; scheduled_runs_on: boolean; scheduled_said: string | null; never: string }
interface Held {
  providers: Record<string, { admitted: boolean; why: string | null; provider_name?: string;
    files: Array<{ file: string; licence: string; recorded_at: string; said: string }> }>;
  never: string;
}

const RunReport: React.FC<{ topic: string; r: Report; onDecided: () => void }> = ({ topic, r, onDecided }) => {
  const [said, setSaid] = useState<string | null>(null);
  const decide = async (decision: 'accept' | 'dismiss') => {
    if (!r.proposal?.proposal_id) return;
    try {
      await apiJson(`${TOPICS_URL}/${encodeURIComponent(topic)}/proposals/${encodeURIComponent(r.proposal.proposal_id)}`,
        { method: 'POST', body: { decision } });
      setSaid(decision === 'accept' ? 'Accepted: the review has a new version.' : 'Dismissed: the review is unchanged.');
      onDecided();
    } catch (e) { setSaid(errorMessage(e)); }
  };
  return (
    <div data-testid="observatory-report" className="text-xs text-ink-secondary space-y-1 border-l-2 border-subtle pl-3">
      <p className="text-ink">{r.at} ({r.by}): {r.said}</p>
      {r.new.length > 0 && <ul className="list-disc pl-4">{r.new.map(n => <li key={n.key} data-testid="observatory-new">new: {n.title || n.key} ({n.provider})</li>)}</ul>}
      {r.status_changes.length > 0 && <ul className="list-disc pl-4">{r.status_changes.map(c => <li key={c.source_id + c.to} data-testid="observatory-status">{c.title || c.source_id}: {c.from} to {c.to}{c.said_by ? `, said by ${c.said_by}` : ''}</li>)}</ul>}
      {r.registration_changes.length > 0 && <ul className="list-disc pl-4">{r.registration_changes.map(c => <li key={c.key}>{c.title || c.key}: registry status {c.from} to {c.to}</li>)}</ul>}
      {r.preprint_links.length > 0 && <ul className="list-disc pl-4">{r.preprint_links.map(l => <li key={l.preprint}>{l.preprint} names its publication {l.publication_doi}{l.publication_held ? ' (you hold it)' : ''}</li>)}</ul>}
      {r.proposal && (
        <div data-testid="observatory-proposal" className="space-x-2">
          <span>{r.proposal.said}</span>
          {r.proposal.proposal_id && (<>
            <button type="button" onClick={() => decide('accept')} className="px-2 py-1 rounded border border-subtle text-ink">Accept</button>
            <button type="button" onClick={() => decide('dismiss')} className="px-2 py-1 rounded border border-subtle text-ink">Dismiss</button>
          </>)}
        </div>
      )}
      {said && <p className="text-warn">{said}</p>}
      <p className="text-ink-muted">Notice: {r.notice}</p>
    </div>
  );
};

export const ScienceObservatory: React.FC = () => {
  const [read, setRead] = useState<Read<Topics>>({ state: 'reading' });
  const [heldRead, setHeldRead] = useState<Read<Held>>({ state: 'reading' });
  const [question, setQuestion] = useState('');
  const [terms, setTerms] = useState('');
  const [said, setSaid] = useState<string | null>(null);
  const alive = useRef(true);
  const load = useCallback(() => {
    readTab<Topics>(TOPICS_URL).then(r => { if (alive.current) setRead(r); });
    readTab<Held>(HELD_URL).then(r => { if (alive.current) setHeldRead(r); });
  }, []);
  useEffect(() => { alive.current = true; load(); return () => { alive.current = false; }; }, [load]);
  const save = async () => {
    try {
      await apiJson(TOPICS_URL, { method: 'POST',
        body: { question, terms: terms.split(',').map(t => t.trim()).filter(Boolean) } });
      setSaid('Saved: it runs when you run it.');
      load();
    } catch (e) { setSaid(errorMessage(e)); }
  };
  const run = async (id: string) => {
    try {
      await apiJson(`${TOPICS_URL}/${encodeURIComponent(id)}/run`, { method: 'POST' });
      setSaid(null);
      load();
    } catch (e) { setSaid(errorMessage(e)); }
  };
  return (
    <section data-testid="science-observatory" className="space-y-4">
      <HoldMark id="H49" />
      <h4 className="text-sm font-semibold text-ink">Observatory: your saved topics</h4>
      {read.state !== 'ok' ? <TabState tab="observatory" read={read} /> : (
        <div className="space-y-3">
          <p data-testid="observatory-schedule" className="text-xs text-ink-muted">
            {read.data.scheduled_runs_on ? `Schedules offered: ${read.data.cadences.join(', ')}.` : read.data.scheduled_said} {read.data.never}.
          </p>
          <div className="flex flex-wrap gap-2">
            <input aria-label="Topic question" value={question} onChange={e => setQuestion(e.target.value)}
              placeholder="Your question" className="flex-1 min-w-0 rounded border border-subtle bg-surface px-2 py-1 text-xs text-ink" />
            <input aria-label="Topic terms" value={terms} onChange={e => setTerms(e.target.value)}
              placeholder="Your terms, separated by commas" className="flex-1 min-w-0 rounded border border-subtle bg-surface px-2 py-1 text-xs text-ink" />
            <button type="button" onClick={save} className="px-3 py-1 rounded bg-accent text-accent-ink text-xs">Save topic</button>
          </div>
          {said && <p data-testid="observatory-said" className="text-xs text-warn">{said}</p>}
          {read.data.topics.length === 0 && <p className="text-xs text-ink-muted">No topic saved yet.</p>}
          {read.data.topics.map(t => (
            <article key={t.id} data-testid="observatory-topic" className="rounded-lg border border-subtle p-3 space-y-2">
              <div className="flex flex-wrap items-center gap-2">
                <span className="text-xs font-semibold text-ink">{t.title}</span>
                <span className="text-xs text-ink-muted">{t.cadence}; {t.providers.join(', ')}</span>
                <button type="button" onClick={() => run(t.id)} className="ml-auto px-2 py-1 rounded border border-subtle text-xs text-ink">Run now</button>
              </div>
              {(t.runs || []).slice(-1).map(r => <RunReport key={r.at} topic={t.id} r={r} onDecided={load} />)}
            </article>
          ))}
        </div>
      )}
      <h4 className="text-sm font-semibold text-ink">Second providers (held copies)</h4>
      {heldRead.state !== 'ok' ? <TabState tab="held" read={heldRead} /> : (
        <ul data-testid="held-providers" className="text-xs text-ink-secondary list-disc pl-4 space-y-1">
          {Object.entries(heldRead.data.providers).map(([k, p]) => (
            <li key={k} data-testid="held-provider">
              {p.provider_name || k}: {p.admitted ? 'answers from the Owner\'s held copy' : p.why}
              {(p.files || []).map(f => <span key={f.file} className="block text-ink-muted">{f.file}, licence as recorded: {f.licence}; {f.said}</span>)}
            </li>
          ))}
          <li className="text-ink-muted">{heldRead.data.never}.</li>
        </ul>
      )}
    </section>
  );
};

export default ScienceObservatory;
