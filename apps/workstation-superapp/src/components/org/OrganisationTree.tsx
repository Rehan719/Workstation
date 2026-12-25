// G113 (P18.7; FU-3213, draft row 4195) - THE ORGANISATION TREE, drawn from GET /api/v1/org/{scope}/tree alone: Owner, Chief,
// Board, AI CEO, C-suite, the centres with their units and the Business Transformation Office with its units, each seat
// with the state the server says (active, latent, pooled, charter only, retired) - a seat nothing engages is shown
// charter only, never active. The IVVA agency stands beside the Board on its own line to the Owner and the Board: read
// only, with no control that could direct it. Each seat is a button that opens its role's page; every level is a named
// region. A refusal is said in the server's own words and nothing is drawn.
// G136c (FU-3217 (b)) - the IVVA node draws IVVA's runs, findings and readiness reports as the server read them (G119's
// status read for Workstation, an entity's own IVVA for an entity): a list, read only, with no control on it.
import React, { useEffect, useRef, useState } from 'react';
import { apiJson, errorMessage } from '../../lib/api';

export interface TreeNode {
  seat_id: string | null; title: string; tier: string; parent: string | null; reporting_line?: string;
  state: string | null; shown: string; runs: string; said?: string; shown_because?: string;
}
export interface IvvaRuns {
  read_from: string | null; switch_on: boolean | null; open_requests: number; rows_filed: string[];
  runs: { check: string | null; state: string | null; finished_at: string | null; said: string | null }[];
  readiness_reports: { read_from: string; counts?: Record<string, unknown> | null; said?: string }[];
  read_only: boolean; directs: boolean; said: string;
}
export interface TreeAnswer {
  scope: string; designed: boolean | null; basis: string;
  levels: { level: string; label: string; nodes: TreeNode[] }[];
  beside_the_board: { agency: TreeNode | null; seats: TreeNode[]; line: string; reports_to: string[];
    read_only: boolean; directs: boolean; said: string; runs: string; ivva_runs?: IvvaRuns };
  left_out: { seat_id: string; title: string; why: string }[];
  counts: Record<string, number>; states: string[];
}

//  each state's chip: its own text on its own tint (the contrast census measures every pair, both themes)
export const STATE_CHIP: Record<string, string> = {
  'active': 'bg-ok/15 text-ok',
  'pooled': 'bg-info/15 text-info',
  'latent': 'bg-surface-raised text-ink-secondary',
  'charter only': 'bg-warn/15 text-warn',
  'retired': 'bg-danger/15 text-danger',
  'a person': 'bg-accent-2/15 text-accent-2',
};

export const StateChip: React.FC<{ shown: string }> = ({ shown }) => (
  <span className={`px-2 py-0.5 rounded-full text-xs font-semibold ${STATE_CHIP[shown] ?? 'bg-surface-raised text-ink-secondary'}`}>
    {shown}
  </span>
);

const Seat: React.FC<{ n: TreeNode; onOpen: (seatId: string) => void }> = ({ n, onOpen }) => (
  <li>
    {n.seat_id ? (
      <button type="button" data-testid={`tree-seat-${n.seat_id}`} onClick={() => onOpen(n.seat_id!)}
        aria-label={`${n.title}: ${n.shown}. Open its role's page`}
        className="w-full text-left p-2 rounded-xl border border-subtle bg-surface hover:bg-surface-raised focus-visible:ring-2 focus-visible:ring-focus space-y-1">
        <span className="block text-xs font-semibold text-ink">{n.title}</span>
        <span className="flex items-center gap-2 flex-wrap">
          <StateChip shown={n.shown} />
          <span className="text-xs text-ink-muted">{n.runs}</span>
        </span>
        {n.shown_because && <span className="block text-xs text-ink-muted">{n.shown_because}</span>}
      </button>
    ) : (
      <p data-testid="tree-owner" className="p-2 rounded-xl border border-subtle text-xs text-ink-secondary">
        {n.title}: {n.said}
      </p>
    )}
  </li>
);

export const OrganisationTree: React.FC<{ scope: string; onOpen: (seatId: string) => void }> = ({ scope, onOpen }) => {
  const [tree, setTree] = useState<TreeAnswer | null>(null);
  const [readError, setReadError] = useState('');
  const url = `/api/v1/org/${encodeURIComponent(scope)}/tree`;
  const urlRef = useRef(url);
  urlRef.current = url;

  useEffect(() => {
    setTree(null); setReadError('');
    const issuedFor = url;
    apiJson<TreeAnswer>(issuedFor)
      .then(r => { if (issuedFor === urlRef.current) setTree(r); })
      .catch(e => { if (issuedFor === urlRef.current) setReadError(errorMessage(e)); });
  }, [url]);

  if (readError) {
    return <p data-testid="org-tree-unread" role="alert" className="text-xs font-bold text-warn">Could not read the organisation tree — {readError}</p>;
  }
  if (!tree) return <p role="status" className="text-xs text-ink-muted">Reading the organisation tree…</p>;
  const bb = tree.beside_the_board;
  return (
    <div data-testid="organisation-tree" className="space-y-4">
      <p data-testid="org-tree-basis" className="text-xs text-ink-muted leading-relaxed">{tree.basis}</p>
      <p data-testid="org-tree-counts" className="text-xs text-ink-secondary">
        {tree.states.map(s => `${tree.counts[s] ?? 0} ${s}`).join(' · ')}
      </p>
      <div className="grid gap-4 lg:grid-cols-3">
        <div className="lg:col-span-2 space-y-4">
          {tree.levels.map(lv => (
            <section key={lv.level} aria-labelledby={`org-level-${lv.level}`} data-testid={`tree-level-${lv.level}`} className="space-y-2">
              <h5 id={`org-level-${lv.level}`} className="text-xs font-semibold text-accent-2">{lv.label}</h5>
              <ul className="grid gap-2 sm:grid-cols-2">
                {lv.nodes.map(n => <Seat key={n.seat_id ?? 'owner'} n={n} onOpen={onOpen} />)}
              </ul>
            </section>
          ))}
        </div>
        <aside aria-labelledby="org-ivva-h" data-testid="tree-ivva" className="space-y-2 p-3 rounded-xl border border-subtle">
          <h5 id="org-ivva-h" className="text-xs font-semibold text-accent-2">Independent assurance, beside the Board</h5>
          <p className="text-xs text-ink-secondary leading-relaxed">
            Its own line: to the {bb.reports_to.join(' and the ')}, never through the AI CEO. Read only.
          </p>
          <p data-testid="tree-ivva-said" className="text-xs text-ink-muted leading-relaxed">{bb.said}</p>
          <ul className="space-y-2">
            {bb.agency && <Seat n={bb.agency} onOpen={onOpen} />}
            {bb.seats.map(n => <Seat key={n.seat_id!} n={n} onOpen={onOpen} />)}
          </ul>
          <p data-testid="tree-ivva-runs" className="text-xs text-ink-muted leading-relaxed">{bb.runs}</p>
          {bb.ivva_runs && (
            <div data-testid="tree-ivva-run-list" className="space-y-1">
              <p className="text-xs text-ink-secondary">
                Read from {bb.ivva_runs.read_from ?? 'nowhere'}{bb.ivva_runs.switch_on === null ? '' : `; its switch is ${bb.ivva_runs.switch_on ? 'on' : 'off'}`}; {bb.ivva_runs.open_requests} open request{bb.ivva_runs.open_requests === 1 ? '' : 's'}
              </p>
              {bb.ivva_runs.runs.length > 0 ? (
                <ul aria-label="IVVA's runs" className="text-xs text-ink-muted list-disc pl-4">
                  {bb.ivva_runs.runs.map((r, i) => (
                    <li key={i}>{r.check}: {r.state}{r.finished_at ? `, ${r.finished_at}` : ''}{r.said ? ` — ${r.said}` : ''}</li>
                  ))}
                </ul>
              ) : <p className="text-xs text-ink-muted">No run is recorded.</p>}
              {bb.ivva_runs.rows_filed.length > 0 && (
                <p className="text-xs text-ink-muted">Findings filed as rows: {bb.ivva_runs.rows_filed.join(', ')}</p>
              )}
              {bb.ivva_runs.readiness_reports.map((x, i) => (
                <p key={i} className="text-xs text-ink-muted">
                  Readiness report ({x.read_from}): {x.counts ? Object.entries(x.counts).map(([k, v]) => `${k}: ${Array.isArray(v) ? v.join(' ') : String(v)}`).join(', ') : x.said}
                </p>
              ))}
              {bb.ivva_runs.said !== bb.runs && <p className="text-xs text-ink-muted">{bb.ivva_runs.said}</p>}
            </div>
          )}
        </aside>
      </div>
      {tree.left_out.length > 0 && (
        <section aria-labelledby="org-left-out-h" className="space-y-1">
          <h5 id="org-left-out-h" className="text-xs font-semibold text-accent-2">Not in this organisation</h5>
          <ul className="text-xs text-ink-muted list-disc pl-4">
            {tree.left_out.map(x => <li key={x.seat_id}>{x.title}: {x.why}</li>)}
          </ul>
        </section>
      )}
    </div>
  );
};
