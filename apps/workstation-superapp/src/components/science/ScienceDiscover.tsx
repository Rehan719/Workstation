// G15 (W2310 + W2311, P10.11) - THE DISCOVER TAB: the enquiry assistant (agentic_core/science/enquiry.py through
// POST /api/v1/science/enquiry), behind the hold of scholarly retrieval (HS-1).
//
// The modes' limits are the server's declared table (GET /api/v1/science/enquiry/modes), drawn as it is. An answer
// is drawn in the server's order: each stage's record (its outcome and counts; no model's reasoning is shown, and none
// is reconstructed), then the verified list first, each record with the levels its mode computed, in words; then the
// synthesis, where every sentence shown cites a held span, and the sentences withheld with why; on the floor, the
// server's own "no synthesis on this machine" and the abstracts' own words. The evidence browser opens one of the
// caller's claims with its links and spans (GET /api/v1/science/claims/{id}).
import React, { useEffect, useState } from 'react';
import { HoldMark } from '../HoldMark';   // G81 - this section names its hold

import { apiJson, errorMessage } from '../../lib/api';
import { LevelWords, Read, TabState, readTab } from './scienceRead';

export const MODES_URL = '/api/v1/science/enquiry/modes';
export const ENQUIRY_URL = '/api/v1/science/enquiry';

interface Modes { modes: Record<string, { said: string; records: number }>; routed: Record<string, string>; stages: string[] }

//  G83 (FU-3027, P10.4) - WHO MADE A LINK, where a model made it: "automated" and the maker's kind beside the link, in
//  the server's own words where it gives them (automated_said); a person's link (and a named check's) draws nothing
//  here. The words are the theme's warning ink, which reads in light and dark.
export const AutomatedMark: React.FC<{ link: any }> = ({ link }) => {
  const kind = link?.made_by?.kind;
  if (!(link?.automated === true || kind === 'model')) return null;
  const by = typeof link?.made_by?.served_by === 'string' && link.made_by.served_by ? ` (${link.made_by.served_by})` : '';
  return (
    <span data-testid="science-evidence-automated" className="ml-2 text-xs font-semibold text-warn">
      {' '}automated: made by a {String(kind ?? 'model')}{by}
      {typeof link?.automated_said === 'string' && link.automated_said
        ? <span className="block font-normal text-ink-muted">{link.automated_said}</span> : null}
    </span>
  );
};

export const EvidenceBrowser: React.FC = () => {
  const [id, setId] = useState('');
  const [claim, setClaim] = useState<any>(null);
  const [said, setSaid] = useState('');
  const open = async () => {
    setClaim(null);
    try {
      setClaim(await apiJson(`/api/v1/science/claims/${encodeURIComponent(id.trim())}`));
      setSaid('');
    } catch (e) {
      setSaid(errorMessage(e));
    }
  };
  const c = claim?.claim ?? claim;
  //  G83 (FU-3027, P10.4) - the route answers the links beside the claim ({claim, links}); a claim that carries its own
  //  links is read as before
  const links: any[] = Array.isArray(claim?.links) ? claim.links : (Array.isArray(c?.links) ? c.links : []);
  return (
    <section data-testid="science-evidence-browser" className="space-y-2">
      <h4 className="text-xs font-semibold text-accent-2">Evidence browser</h4>
      <label className="text-xs text-ink-muted flex flex-col gap-1">Claim id
        <input value={id} onChange={e => setId(e.target.value)} className="bg-surface border border-subtle rounded-lg p-2 text-sm text-ink" />
      </label>
      <button type="button" onClick={open} disabled={!id.trim()} className="px-3 py-2 rounded-lg text-xs font-bold bg-surface-raised text-accent-2">Open the claim</button>
      {said && <p data-testid="science-evidence-said" className="text-xs text-warn">{said}</p>}
      {c && (
        <div data-testid="science-evidence-claim" className="space-y-1 text-xs text-ink-secondary">
          <p>{String(c.text ?? '')}</p>
          <ul className="list-disc pl-4">
            {links.map((l: any, i: number) => (
              <li key={i} data-testid="science-evidence-link">
                {String(l?.relation ?? '')}: {l?.span?.text != null ? String(l.span.text)
                  : `the span's text is not kept here (${String(l?.span?.length ?? '?')} characters)`}
                <AutomatedMark link={l} />
              </li>
            ))}
          </ul>
        </div>
      )}
    </section>
  );
};

//  G152 (FU-3013) - records shown with their provider's credit and not kept: no permission to keep them is held here. The
//  server gives them in the answer only, with no abstract; none is on the page when the enquiry is opened again.
export const ShownNotKept: React.FC<{ records?: any[] }> = ({ records }) => {
  if (!records || records.length === 0) return null;
  return (
    <section data-testid="science-shown-not-kept" className="space-y-2">
      <h4 className="text-xs font-semibold text-accent-2">Shown and not kept</h4>
      <ul className="space-y-2">
        {records.map((r: any, i: number) => (
          <li key={i} className="text-xs text-ink-secondary">
            <p className="font-bold">{String(r.title ?? 'a record with no title')}</p>
            <p className="text-ink-muted">
              {[(r.authors || []).join(', '), r.venue, r.ids?.doi, r.ids?.pmid && `PMID ${r.ids.pmid}`].filter(Boolean).map(String).join('; ')}
            </p>
            <p className="text-ink-muted">{String(r.credit ?? '')}; {String(r.said ?? '')}</p>
            {['retracted', 'corrected', 'expression_of_concern'].includes(r.status?.state) && (
              <p className="text-warn">Notice: {String(r.status.state).replace(/_/g, ' ')}</p>
            )}
          </li>
        ))}
      </ul>
    </section>
  );
};

export const ScienceDiscover: React.FC = () => {
  const [modes, setModes] = useState<Read<Modes>>({ state: 'reading' });
  const [question, setQuestion] = useState('');
  const [mode, setMode] = useState('quick');
  const [answer, setAnswer] = useState<any>(null);
  const [said, setSaid] = useState('');
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    let alive = true;
    readTab<Modes>(MODES_URL).then(r => { if (alive) setModes(r); });
    return () => { alive = false; };
  }, []);

  if (modes.state !== 'ok') return <TabState tab="discover" read={modes} />;
  const table = modes.data.modes || {};

  const ask = async () => {
    setBusy(true);
    setAnswer(null);
    try {
      setAnswer(await apiJson(ENQUIRY_URL, { method: 'POST', body: { question, mode } }));
      setSaid('');
    } catch (e) {
      setSaid(errorMessage(e));
    } finally {
      setBusy(false);
    }
  };
  const syn = answer?.answer?.synthesis;

  return (
    <div data-testid="science-discover" className="space-y-6">
      <HoldMark id="H46" />
      <table data-testid="science-modes-table" className="text-xs text-ink-secondary w-full">
        <caption className="text-left text-xs text-ink-muted pb-1">Each mode's limits, as the server declares them</caption>
        <tbody>
          {Object.entries(table).map(([k, m]) => (
            <tr key={k}><th scope="row" className="text-left pr-3 text-accent-2">{k}</th><td>{m.said}</td></tr>
          ))}
          {Object.entries(modes.data.routed || {}).map(([k, w]) => (
            <tr key={k}><th scope="row" className="text-left pr-3 text-ink-muted">{k}</th><td>{w}</td></tr>
          ))}
        </tbody>
      </table>
      <div className="space-y-2">
        <label className="text-xs text-ink-muted flex flex-col gap-1">Your question
          <textarea value={question} onChange={e => setQuestion(e.target.value)} rows={3} className="bg-surface border border-subtle rounded-lg p-2 text-sm text-ink" />
        </label>
        <label className="text-xs text-ink-muted flex flex-col gap-1">Mode
          <select value={mode} onChange={e => setMode(e.target.value)} className="bg-surface border border-subtle rounded-lg p-2 text-sm text-ink">
            {Object.keys(table).map(k => <option key={k} value={k}>{k}</option>)}
          </select>
        </label>
        <button type="button" onClick={ask} disabled={busy || !question.trim()} className="px-4 py-2 rounded-xl text-xs font-black bg-surface-raised text-accent-2">Ask</button>
      </div>
      {said && <p data-testid="science-enquiry-said" className="text-xs text-warn">{said}</p>}
      {answer && (
        <div className="space-y-4">
          <ol data-testid="science-stages" className="text-xs text-ink-muted space-y-1">
            {(answer.stages || []).map((s: any, i: number) => (
              <li key={i}>{String(s.stage)}: {String(s.outcome)}
                {s.counts && Object.keys(s.counts).length > 0
                  ? ` (${Object.entries(s.counts).map(([k, v]) => `${k} ${typeof v === 'object' ? JSON.stringify(v) : String(v)}`).join(', ')})` : ''}
              </li>
            ))}
          </ol>
          <ul data-testid="science-verified" className="space-y-3">
            {(answer.answer?.verified || []).map((r: any) => (
              <li key={r.source_id} className="text-xs text-ink-secondary">
                <p className="font-bold">{String(r.title ?? 'a record with no title')}</p>
                <p className="text-xs text-ink-muted">{String(r.from ?? '')}</p>
                <LevelWords words={r.words} />
                {(r.also_said || []).map((w: any, i: number) => <p key={i} data-testid="science-also-said" className="text-xs text-warn">{String(w)}</p>)}
                {r.abstract && <p data-testid="science-abstract" className="text-xs text-ink-muted">{String(r.abstract)} ({String(r.abstract_said_by ?? 'its provider')}'s words)</p>}
              </li>
            ))}
          </ul>
          <ShownNotKept records={answer.answer?.shown_not_kept} />
          <div data-testid="science-synthesis" className="text-xs text-ink-secondary space-y-1">
            <p className="text-xs text-ink-muted">{String(syn?.said ?? '')}</p>
            {(syn?.sentences || []).map((s: any, i: number) => <p key={i}>{String(s.sentence)}</p>)}
            {(syn?.withheld || []).length > 0 && (
              <ul data-testid="science-withheld" className="text-xs text-warn list-disc pl-4">
                {syn.withheld.map((w: any, i: number) => <li key={i}>Withheld: {String(w.sentence)} ({String(w.why)})</li>)}
              </ul>
            )}
          </div>
        </div>
      )}
      <EvidenceBrowser />
    </div>
  );
};

export default ScienceDiscover;
