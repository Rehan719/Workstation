// G33 (W2325, W2326; P10.22) - THE SCIENCE INSTRUMENT'S INCREMENTS 1-2, in the Explore tab, read from routes that
// name no instrument: GET /api/v1/science/instruments/navigator (the Scale Navigator) and GET /instruments/patterns
// (the Pattern Explorer's classical cases). Before the Owner's Gate-4 clearance both answer 423 with the server's
// not-cleared sentence, and this panel draws that sentence and nothing else: no value, case or result. Once cleared:
// each dimension's scales on their own log axis as separate marks (no line joins one scale to another), each with its
// source row and licence; a value whose source row is not read is listed as withheld; each case with its declared
// assumptions and limits, run on request at its two step sizes, its errors, tolerance and convergence as the server
// said them.
import React, { useEffect, useState } from 'react';

import { apiJson, errorMessage } from '../../lib/api';
import { Read, TabState, readTab } from './scienceRead';

export const NAVIGATOR_URL = '/api/v1/science/instruments/navigator';
export const PATTERNS_URL = '/api/v1/science/instruments/patterns';

interface Scale { id: string; quantity: string; value: number; unit: string; log10: number; basis: string;
  source: { row: string; licence: string | null; notice?: string } }
interface Navigator { groups: Record<string, Scale[]>; withheld: Array<{ id: string; quantity: string; why: string }>;
  no_continuity: string; axis: string }
interface Case { id: string; title: string; relationship: string; assumptions: string[]; domain_of_validity: string;
  limits: string; stability: string; steps: Array<{ label: string; tolerance: number }> }
interface Cases { cases: Case[]; later_increments_not_built: string[]; said: string }
interface CaseRun { outcome: string; convergence: { said: string };
  steps: Array<{ label: string; outcome: string; max_abs_error: number | null; tolerance: number; within: boolean }> }

// one dimension's scales as separate marks on a log axis: a dot and its label per value, no connecting line
const LogAxis: React.FC<{ name: string; rows: Scale[] }> = ({ name, rows }) => {
  if (rows.length === 0) return null;
  const lo = Math.floor(Math.min(...rows.map(r => r.log10))) - 1;
  const hi = Math.ceil(Math.max(...rows.map(r => r.log10))) + 1;
  const x = (v: number) => 20 + ((v - lo) / (hi - lo)) * 560;
  return (
    <svg data-testid={`scale-axis-${name}`} viewBox="0 0 600 70" role="img"
      aria-label={`${name}: ${rows.length} values on a log axis from 10^${lo} to 10^${hi}`} className="w-full h-auto text-ink-muted">
      <line x1={20} x2={580} y1={40} y2={40} stroke="currentColor" strokeWidth={1} />
      {rows.map((r, i) => (
        <g key={r.id} className="text-accent">
          <circle data-testid="scale-mark" cx={x(r.log10)} cy={40} r={4} fill="currentColor" />
          <text x={x(r.log10)} y={i % 2 ? 62 : 26} textAnchor="middle" fontSize={9} fill="currentColor">{r.id}</text>
        </g>
      ))}
    </svg>
  );
};

export const ScienceIncrements: React.FC = () => {
  const [nav, setNav] = useState<Read<Navigator>>({ state: 'reading' });
  const [cases, setCases] = useState<Read<Cases>>({ state: 'reading' });
  const [ran, setRan] = useState<Record<string, CaseRun | string>>({});
  useEffect(() => {
    let alive = true;
    readTab<Navigator>(NAVIGATOR_URL).then(r => { if (alive) setNav(r); });
    readTab<Cases>(PATTERNS_URL).then(r => { if (alive) setCases(r); });
    return () => { alive = false; };
  }, []);
  const run = async (id: string) => {
    try {
      const got = await apiJson<CaseRun>(`${PATTERNS_URL}/${encodeURIComponent(id)}/run`, { method: 'POST' });
      setRan(prev => ({ ...prev, [id]: got }));
    } catch (e) { setRan(prev => ({ ...prev, [id]: errorMessage(e) })); }
  };
  return (
    <section data-testid="science-increments" className="space-y-4">
      <h4 className="text-sm font-semibold text-ink">Scale Navigator</h4>
      {nav.state !== 'ok' ? <TabState tab="navigator" read={nav} /> : (
        <div className="space-y-3">
          <p className="text-xs text-ink-muted">{nav.data.no_continuity} {nav.data.axis}.</p>
          {Object.entries(nav.data.groups).map(([dim, rows]) => (
            <div key={dim} className="space-y-1">
              <p className="text-xs font-semibold text-ink">{dim}</p>
              <LogAxis name={dim} rows={rows} />
              <ul className="text-xs text-ink-secondary list-disc pl-4">
                {rows.map(r => <li key={r.id} data-testid="scale-row">{r.quantity}: {r.value.toPrecision(10)} {r.unit} ({r.basis}; source {r.source.row}, licence {r.source.licence})</li>)}
              </ul>
              {[...new Set(rows.flatMap(r => r.source.notice ? [r.source.notice] : []))].map(n =>
                <p key={n} data-testid="scale-notice" className="text-xs text-ink-muted">{n}</p>)}
            </div>
          ))}
          {nav.data.withheld.length > 0 && (
            <ul data-testid="scale-withheld" className="text-xs text-warn list-disc pl-4">
              {nav.data.withheld.map(w => <li key={w.id}>{w.quantity}: {w.why}</li>)}
            </ul>
          )}
        </div>
      )}
      <h4 className="text-sm font-semibold text-ink">Pattern Explorer</h4>
      {cases.state !== 'ok' ? <TabState tab="patterns" read={cases} /> : (
        <div className="space-y-3">
          <p className="text-xs text-ink-muted">{cases.data.said}.</p>
          {cases.data.cases.map(c => {
            const r = ran[c.id];
            return (
              <article key={c.id} data-testid="pattern-case" className="rounded-lg border border-subtle p-3 space-y-1 text-xs text-ink-secondary">
                <p className="font-semibold text-ink">{c.title}: {c.relationship}</p>
                <p>Assumptions: {c.assumptions.join('; ')}. Valid for: {c.domain_of_validity}. Limits: {c.limits}.</p>
                <p className="text-ink-muted">Stability: {c.stability}</p>
                <button type="button" onClick={() => run(c.id)} className="px-2 py-1 rounded border border-subtle text-ink">Run at both step sizes</button>
                {typeof r === 'string' && <p className="text-warn">{r}</p>}
                {r && typeof r !== 'string' && (
                  <div data-testid="pattern-result">
                    <p className="text-ink">{r.outcome}</p>
                    <ul className="list-disc pl-4">{r.steps.map(s => <li key={s.label}>{s.label}: {s.outcome}; largest error {s.max_abs_error ?? 'not computed'} against a tolerance of {s.tolerance}{s.within ? ', within' : ', NOT within'}</li>)}</ul>
                    <p>{r.convergence.said}</p>
                  </div>
                )}
              </article>
            );
          })}
          <p className="text-xs text-ink-muted">Listed and not built: {cases.data.later_increments_not_built.join('; ')}.</p>
        </div>
      )}
    </section>
  );
};

export default ScienceIncrements;
