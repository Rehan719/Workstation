// W2408 (merged round G12, D06; P11.16) - A CHART SAYS WHAT IT SHOWS AND HAS A TABLE.
//
// Every chart a page draws (recharts or inline SVG) sits in this frame: its title; its units; the line that says where
// its numbers came from; "Simulated" where the data is a simulation or a model's projection (its marks dashed), or
// "Measured" where the data is a measurement, or "Entered by you" where the person typed the series; and the same
// numbers as a table behind a toggle, so nothing is said only by a colour or a shape. The chart's colours are the token
// file's (docs/DESIGN_TOKENS.json charts.categorical, six names every two of which stay apart under the common
// colour-vision deficiencies: scripts/contrast_census.py's charts leg), drawn from their CSS variables, never a hex.
import React, { useId, useState } from 'react';

/** docs/DESIGN_TOKENS.json charts.categorical, in order (test_w2408 holds the two equal). */
export const CHART_CATEGORICAL = ['blue-300', 'yellow-400', 'emerald-400', 'fuchsia-500', 'rose-500', 'sky-100'] as const;
/** docs/DESIGN_TOKENS.json charts.simulated_dash: a simulated series' marks. */
export const SIMULATED_DASH = '4 3';

/** The categorical colour i (wrapping), as the CSS the token file renders. */
export const chartColour = (i: number): string => `rgb(var(--ws-${CHART_CATEGORICAL[i % CHART_CATEGORICAL.length]}))`;
/** The chart's grid and axis, from the token file's names. */
export const CHART_GRID = 'rgb(var(--ws-slate-800))';
export const CHART_AXIS = 'rgb(var(--ws-slate-400))';
export const CHART_SURFACE = 'rgb(var(--ws-sovereign))';

export type ChartBasis = 'simulated' | 'measured' | 'entered';

const BASIS: Record<ChartBasis, { label: string; cls: string }> = {
  simulated: { label: 'Simulated', cls: 'text-simulated border-violet-400/40' },
  measured: { label: 'Measured', cls: 'text-ok border-emerald-400/40' },
  entered: { label: 'Entered by you', cls: 'text-info border-sky-300/40' },
};

interface ChartFrameProps {
  title: string;
  units: string;
  source: string;
  basis?: ChartBasis | null;
  table: { columns: string[]; rows: (string | number)[][] };
  children: React.ReactNode;
  'data-testid'?: string;
}

export const ChartFrame: React.FC<ChartFrameProps> = ({ title, units, source, basis, table, children, ...rest }) => {
  const [asTable, setAsTable] = useState(false);
  const id = useId();
  const b = basis ? BASIS[basis] : null;
  return (
    <figure className="space-y-3" data-testid={rest['data-testid'] ?? 'chart-frame'} aria-labelledby={`${id}-title`}>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="min-w-0">
          <p id={`${id}-title`} className="text-sm font-semibold text-ink" data-testid="chart-title">{title}</p>
          <p className="text-xs text-ink-muted" data-testid="chart-units">{units}</p>
        </div>
        <div className="flex items-center gap-2 shrink-0">
          {b && (
            <span data-testid="chart-basis" className={`text-xs font-semibold px-2 py-0.5 rounded border ${b.cls}`}>{b.label}</span>
          )}
          <button type="button" onClick={() => setAsTable(v => !v)} aria-pressed={asTable} data-testid="chart-table-toggle"
            className="text-xs font-semibold px-2.5 py-1 rounded-lg border border-subtle text-ink-secondary hover:text-ink">
            {asTable ? 'Show the chart' : 'Show the table'}
          </button>
        </div>
      </div>
      {asTable ? (
        <table className="w-full text-xs text-ink-secondary" data-testid="chart-table">
          <caption className="sr-only">{title}: {units}</caption>
          <thead>
            <tr>{table.columns.map(c => <th key={c} scope="col" className="text-start font-semibold text-ink-muted py-1">{c}</th>)}</tr>
          </thead>
          <tbody>
            {table.rows.map((r, i) => (
              <tr key={i} className="border-t border-subtle">
                {r.map((v, j) => <td key={j} className="py-1">{String(v)}</td>)}
              </tr>
            ))}
          </tbody>
        </table>
      ) : children}
      <figcaption className="text-xs text-ink-muted" data-testid="chart-source">{source}</figcaption>
    </figure>
  );
};
