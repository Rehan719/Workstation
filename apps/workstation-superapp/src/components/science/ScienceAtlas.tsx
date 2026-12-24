// G25 (W2315; P10.16 clauses 2-3) - THE EVIDENCE ATLAS, in the Explore tab: one graph over the person's own records in
// a scope (a collection, a review or a dossier), as the server computed it on request. Drawn as SVG (sources and
// claims as marks on a circle, each recorded link a line) with a TABLE OF THE SAME EDGES beside it (the accessible
// view: every row is one drawn edge, made_by and date shown). Co-citation is drawn only when asked, each such edge
// labelled "computed: co-citation, not a stated relation" and dashed. Edges the server refused are listed with why.
import React, { useState } from 'react';
import { HoldMark } from '../HoldMark';   // G81 - this section names its hold

import { Read, TabState, readTab } from './scienceRead';

export const ATLAS_URL = (scope: string, id: string, co: boolean) =>
  `/api/v1/science/atlas?scope=${encodeURIComponent(scope)}&id=${encodeURIComponent(id)}${co ? '&cocitation=true' : ''}`;

interface Node { id: string; kind: 'source' | 'claim'; label: string }
interface Edge { id: string; from: string; to: string; kind: string; relation: string; made_by: string; at: string; record: string | null; label?: string | null }
interface Row { from: string; to: string; kind: string; relation: string; made_by: string; at: string; record: string | null; label?: string | null }
export interface Atlas {
  scope: string; id: string; nodes: Node[]; edges: Edge[]; table: Row[]; refused: Array<{ record: string; why: string }>;
  citations: string; what_this_is: string;
}

const box = 'rounded-lg border border-subtle bg-surface text-ink text-xs p-2';

export const AtlasDrawing: React.FC<{ atlas: Atlas }> = ({ atlas }) => {
  const n = Math.max(atlas.nodes.length, 1);
  const at: Record<string, { x: number; y: number }> = {};
  atlas.nodes.forEach((v, i) => {
    const a = (2 * Math.PI * i) / n;
    at[v.id] = { x: 160 + 120 * Math.cos(a), y: 160 + 120 * Math.sin(a) };
  });
  return (
    <svg data-testid="atlas-svg" viewBox="0 0 320 320" role="img" aria-label="The evidence atlas: the table below lists the same edges" className="w-full max-w-md text-ink">
      {atlas.edges.map(e => at[e.from] && at[e.to] ? (
        <line key={e.id} data-testid="atlas-edge" x1={at[e.from].x} y1={at[e.from].y} x2={at[e.to].x} y2={at[e.to].y}
          stroke="currentColor" strokeOpacity={0.6} strokeDasharray={e.kind === 'computed' ? '4 3' : undefined}>
          <title>{e.label || `${e.relation}, made by ${e.made_by}, ${e.at}`}</title>
        </line>
      ) : null)}
      {atlas.nodes.map(v => (
        <g key={v.id} data-testid="atlas-node">
          {v.kind === 'source'
            ? <circle cx={at[v.id].x} cy={at[v.id].y} r={7} fill="currentColor" fillOpacity={0.85}><title>{v.label}</title></circle>
            : <rect x={at[v.id].x - 6} y={at[v.id].y - 6} width={12} height={12} fill="none" stroke="currentColor"><title>{v.label}</title></rect>}
        </g>
      ))}
    </svg>
  );
};

export const ScienceAtlas: React.FC = () => {
  const [scope, setScope] = useState('collection');
  const [id, setId] = useState('');
  const [co, setCo] = useState(false);
  const [read, setRead] = useState<Read<Atlas> | null>(null);
  const draw = () => { setRead({ state: 'reading' }); readTab<Atlas>(ATLAS_URL(scope, id.trim(), co)).then(setRead); };
  return (
    <section data-testid="science-atlas-panel" className="space-y-3">
      <HoldMark id="H50" />
      <h4 className="text-sm font-black text-ink">The evidence atlas</h4>
      <div className="flex flex-wrap gap-2 items-center">
        <select aria-label="Atlas scope" value={scope} onChange={e => setScope(e.target.value)} className={box}>
          <option value="collection">a collection</option><option value="review">a review</option><option value="dossier">a dossier</option>
        </select>
        <input aria-label="Its id" value={id} onChange={e => setId(e.target.value)} className={box} placeholder="col-..., rev-... or dos-..." />
        <label className="text-xs text-ink"><input type="checkbox" checked={co} onChange={e => setCo(e.target.checked)} /> also draw co-citation (computed, not stated)</label>
        <button type="button" className="px-3 py-1 rounded-lg border border-subtle text-ink text-xs" onClick={draw} disabled={!id.trim()}>Draw</button>
      </div>
      {read && read.state !== 'ok' && <TabState tab="atlas" read={read} />}
      {read && read.state === 'ok' && (
        <div className="space-y-2">
          <p data-testid="atlas-said" className="text-xs text-ink-muted">{read.data.what_this_is}. {read.data.citations}.</p>
          <AtlasDrawing atlas={read.data} />
          <table data-testid="atlas-table" className="text-[11px] text-ink w-full">
            <caption className="text-left text-ink-muted">The same edges as the drawing, one row each</caption>
            <thead><tr><th>from</th><th>to</th><th>relation</th><th>made by</th><th>date</th><th>record</th></tr></thead>
            <tbody>
              {read.data.table.map((r, i) => (
                <tr key={i} data-testid="atlas-row">
                  <td>{r.from}</td><td>{r.to}</td><td>{r.label || r.relation}</td><td>{r.made_by}</td><td>{r.at}</td><td>{r.record || 'none: computed'}</td>
                </tr>
              ))}
            </tbody>
          </table>
          {read.data.refused.length > 0 && (
            <ul className="text-[11px] text-warn list-disc pl-4">
              {read.data.refused.map(x => <li key={x.record} data-testid="atlas-refused">not drawn: {x.record}: {x.why}</li>)}
            </ul>
          )}
        </div>
      )}
    </section>
  );
};

export default ScienceAtlas;
