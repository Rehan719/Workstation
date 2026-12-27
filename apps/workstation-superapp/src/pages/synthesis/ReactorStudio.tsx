import { SendOutside } from '../../components/SendOutside';   // FU-9752 - the person's own tick, for this one request
import React, { useState } from 'react';
import { axiosDetail, bodyOrNull, complianceChip, errorMessage, provenanceMapBadge, qmsChip } from '../../lib/api';
import { Card, Button } from '@workstation/ui';
import { BarChart3, LineChart, ScatterChart, Loader2, Sparkles } from 'lucide-react';
import { RichText } from '../../components/RichText';   // W1255 - the insight is rendered, never raw markdown
//  W2408 (merged round G12, D06; P11.16) - the chart says what it shows, has its table, and draws from the tokens
import { ChartFrame } from '../../components/ChartFrame';

// ── Types ───────────────────────────────────────────────────────────────────
interface StudioPoint { label: string; value: number; z?: number | null }
interface StudioResult {
  title: string; domain: string; chart_type: string; dimensions: number;
  series: StudioPoint[];
  // W506 (FU-170, sweep S5.9) - `tied_with` has been sent since W433 and this interface dropped it,
  // so the renderer named one leader over a tie. A type that omits a field strips it before any
  // renderer can see it, which is the same trap as a response model with an undeclared key.
  analytics: { count: number; total: number; mean: number; range: number;
    min: { label: string; value: number; tied_with?: string[] };
    max: { label: string; value: number; tied_with?: string[] } };
  insight: string;
  ai_provenance: { any_external: boolean; served_by: Record<string, number> };
  quality_assurance?: { quality?: { qms_gate_passed?: boolean | null; qms_basis?: string; document_controlled?: boolean;
    compliance?: { overall?: string; compliant?: boolean; verdicts?: { framework: string; status: string }[] } } };
}

// Parse "label, value[, z]" per line into points (real user data — never invented).
// W489 (sweep S5.10, C3) — A LINE THAT IS NOT A NUMBER IS REFUSED, NOT PLOTTED AS ZERO.
// This coerced any unparseable value to 0 and any empty label to '?', so 'Q4, n/a' (or 'Q4,', or a
// bare 'Q4') became a real plotted bar at zero — directly under a header promising the page never
// invents numbers — and the backend then computed min/mean/range and wrote an insight narrative over
// that manufactured zero. Rejected lines are now named back to the reader by line number and nothing
// is sent for them. Zero is a value someone can mean; it is never something the page supplies.
function parseSeries(text: string): { points: StudioPoint[]; rejected: { line: number; text: string }[] } {
  const points: StudioPoint[] = [];
  const rejected: { line: number; text: string }[] = [];
  text.split('\n').forEach((raw, i) => {
    const line = raw.trim();
    if (!line) return;
    const parts = line.split(/[,|]/).map(p => p.trim());
    const value = parseFloat(parts[1]);
    if (!parts[0] || !Number.isFinite(value)) { rejected.push({ line: i + 1, text: line }); return; }
    const z = parts[2] !== undefined && parts[2] !== '' ? parseFloat(parts[2]) : null;
    points.push({ label: parts[0], value, z: z != null && Number.isFinite(z) ? z : null });
  });
  return { points, rejected };
}

const CHARTS = [
  { id: 'bar', name: 'Bar', icon: BarChart3 },
  { id: 'line', name: 'Line', icon: LineChart },
  { id: 'scatter', name: 'Scatter (+z)', icon: ScatterChart },
];

// ── Chart renderer (real SVG; no fabricated data) ─────────────────────────────
const W = 640, H = 280, PAD = 40;
const Chart: React.FC<{ result: StudioResult }> = ({ result }) => {
  const pts = result.series;
  const vals = pts.map(p => p.value);
  const vmax = Math.max(...vals, 0), vmin = Math.min(...vals, 0);
  const span = vmax - vmin || 1;
  const x = (i: number) => PAD + (pts.length === 1 ? (W - 2 * PAD) / 2 : (i * (W - 2 * PAD)) / (pts.length - 1));
  const y = (v: number) => H - PAD - ((v - vmin) / span) * (H - 2 * PAD);
  const zs = pts.map(p => p.z ?? 0); const zmax = Math.max(...zs, 1);
  return (
    <svg viewBox={`0 0 ${W} ${H}`} className="w-full" role="img" aria-label={`${result.chart_type} chart`}>
      {/* baseline + axis labels */}
      <line x1={PAD} y1={H - PAD} x2={W - PAD} y2={H - PAD} className="stroke-slate-700" strokeWidth={1} />
      <line x1={PAD} y1={PAD} x2={PAD} y2={H - PAD} className="stroke-slate-700" strokeWidth={1} />
      <text x={PAD - 6} y={y(vmax) + 4} textAnchor="end" className="fill-slate-500 text-xs">{vmax}</text>
      <text x={PAD - 6} y={H - PAD + 4} textAnchor="end" className="fill-slate-500 text-xs">{vmin}</text>

      {result.chart_type === 'bar' && pts.map((p, i) => {
        const bw = Math.max(8, (W - 2 * PAD) / pts.length * 0.6);
        const bx = PAD + (i + 0.5) * ((W - 2 * PAD) / pts.length) - bw / 2;
        return <rect key={i} x={bx} y={y(p.value)} width={bw} height={(H - PAD) - y(p.value)}
          className="fill-current text-accent-2" rx={2} />;
      })}

      {result.chart_type === 'line' && (
        <polyline fill="none" className="stroke-current text-accent-2" strokeWidth={2}
          points={pts.map((p, i) => `${x(i)},${y(p.value)}`).join(' ')} />
      )}
      {result.chart_type === 'line' && pts.map((p, i) =>
        <circle key={i} cx={x(i)} cy={y(p.value)} r={3} className="fill-current text-accent-2" />)}

      {result.chart_type === 'scatter' && pts.map((p, i) => {
        const bx = PAD + (i + 0.5) * ((W - 2 * PAD) / pts.length);
        const r = result.dimensions === 3 ? 4 + ((p.z ?? 0) / zmax) * 16 : 6;
        return <circle key={i} cx={bx} cy={y(p.value)} r={r} className="fill-current text-accent" />;
      })}

      {/* point labels */}
      {pts.map((p, i) => {
        const lx = result.chart_type === 'line' ? x(i) : PAD + (i + 0.5) * ((W - 2 * PAD) / pts.length);
        return <text key={i} x={lx} y={H - PAD + 14} textAnchor="middle" className="fill-slate-400 text-xs">{p.label}</text>;
      })}
    </svg>
  );
};

// ── Page ──────────────────────────────────────────────────────────────────────
/**
 * W506 (FU-170, sweep S5.9) - an extremum, with any tie named.
 *
 * The backend has sent `tied_with` since W433; this page's type dropped it, so "Max Q1 (240)" named one
 * leader when Q3 held the same value. An empty `tied_with` renders exactly as before.
 */
const extremum = (e: { label: string; value: number; tied_with?: string[] }): string =>
  e.tied_with && e.tied_with.length
    ? `${[e.label, ...e.tied_with].join(' = ')} (${e.value}) - tied`
    : `${e.label} (${e.value})`;

export const ReactorStudio: React.FC = () => {
  const [title, setTitle] = useState('Quarterly halal-meal signups');
  const [domain, setDomain] = useState('enterprise');
  const [chartType, setChartType] = useState('bar');
  const [seriesText, setSeriesText] = useState('Q1, 120\nQ2, 180\nQ3, 150\nQ4, 240');
  const [result, setResult] = useState<StudioResult | null>(null);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState('');

  const render = async () => {
    const { points: series, rejected } = parseSeries(seriesText);
    if (rejected.length) {
      // W489 — the reader is told WHICH lines carried no number, instead of seeing them charted as zero
      setError(`Not charted — ${rejected.length} line${rejected.length > 1 ? 's' : ''} had no readable number: `
        + rejected.map(r => `line ${r.line} ("${r.text}")`).join(', ')
        + '. Fix or remove them; nothing was sent, and no zero was supplied on your behalf.');
      setResult(null);
      return;
    }
    if (!series.length) { setError('Add at least one data point (label, value).'); return; }
    setRunning(true); setError(''); setResult(null);
    try {
      const r = await fetch('/api/v1/reactor/studio', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ title, domain, chart_type: chartType, series }),
      });
      //  W1006 - a refusal says the server's status and reason (it said "HTTP 400" alone)
      if (!r.ok) {
        const d = await bodyOrNull(r);
        setError(`Failed (HTTP ${r.status}): ${axiosDetail({ response: { data: d } }, 'no reason given')}`);
        setRunning(false);
        return;
      }
      setResult(await r.json());
    } catch (e) { setError(errorMessage(e)); }   // W1006 - an unreachable server is said as one
    setRunning(false);
  };

  return (
    <div className="space-y-8 pb-24">
      <header>
        <p className="text-xs font-black uppercase tracking-[0.3em] text-accent-2 mb-2">IDBO · Reactor · Studio</p>
        <h1 className="text-4xl @[640px]:text-5xl font-black tracking-tight text-ink uppercase italic">Studio</h1>
        <p className="text-ink-muted font-bold mt-2 max-w-2xl leading-relaxed">
          The Reactor's <span className="text-accent-2">2D/3D visual analytics &amp; insight</span> — render bar, line, or
          scatter charts over a <span className="text-accent-2">real</span> data series, with computed statistics and an
          in-house insight narrative. Visualises the data you provide; never invents numbers.
        </p>
      </header>

      <Card className="p-6 space-y-4">
        <div className="grid grid-cols-1 @[560px]:grid-cols-2 gap-3">
          <input value={title} onChange={e => setTitle(e.target.value)} placeholder="Chart title…"
            className="text-xs font-bold bg-overlay border border-subtle rounded-xl p-2.5 text-ink" />
          <input value={domain} onChange={e => setDomain(e.target.value)} placeholder="Domain…"
            className="text-xs bg-overlay border border-subtle rounded-xl p-2.5 text-ink-secondary" />
        </div>
        <div className="flex flex-wrap gap-2">
          {CHARTS.map(c => (
            <button key={c.id} type="button" onClick={() => setChartType(c.id)}
              className={`flex items-center gap-1.5 text-xs font-black uppercase px-3 py-1.5 rounded-lg ${chartType === c.id ? 'bg-highlight text-accent-ink' : 'bg-surface text-ink-muted'}`}>
              <c.icon size={12} /> {c.name}
            </button>
          ))}
        </div>
        <div>
          <label className="text-xs font-black uppercase tracking-[0.25em] text-ink-muted mb-1 block">
            Data series — one per line: <span className="font-mono normal-case">label, value[, z]</span>
          </label>
          <textarea value={seriesText} onChange={e => setSeriesText(e.target.value)} rows={5}
            className="w-full text-xs font-mono bg-overlay border border-subtle rounded-xl p-3 text-ink-secondary" />
        </div>
        <SendOutside doors={['/api/v1/reactor/studio']} />
        <div className="flex items-center gap-3">
          <Button onClick={render} disabled={running} className="flex items-center gap-2 bg-highlight text-accent-ink">
            {running ? <Loader2 size={15} className="animate-spin" /> : <Sparkles size={15} />} Render analytics
          </Button>
          {error && <p className="text-danger text-xs font-bold">{error}</p>}
        </div>
      </Card>

      {result && (
        <div className="grid grid-cols-1 @[900px]:grid-cols-[1fr_300px] gap-6">
          <Card className="p-6">
            <div className="flex items-center justify-between mb-1">
              <h3 className="text-sm font-black text-ink">{result.title}</h3>
              <span className="text-xs font-black uppercase text-ink-muted">{result.dimensions}D · {result.chart_type}</span>
            </div>
            <ChartFrame
              title={`The series you entered, as a ${result.chart_type} chart`}
              units={`The values you entered${result.dimensions === 3 ? ', with z as each point\'s size' : ''}; no unit is stated`}
              source="Source: the series typed on this page, charted as entered; nothing is measured or simulated here."
              basis="entered"
              table={{ columns: result.dimensions === 3 ? ['Label', 'Value', 'z'] : ['Label', 'Value'],
                       rows: result.series.map(p => (result.dimensions === 3 ? [p.label, p.value, p.z ?? '—'] : [p.label, p.value])) }}
              data-testid="studio-chart"
            >
              <Chart result={result} />
            </ChartFrame>
          </Card>
          <div className="space-y-4">
            <Card className="p-5">
              <h4 className="text-xs font-semibold text-ink-muted mb-3">Analytics</h4>
              <dl className="space-y-1.5 text-xs">
                {[['Points', result.analytics.count], ['Total', result.analytics.total], ['Mean', result.analytics.mean],
                  // W506 (FU-170) - a tie is NAMED. `tied_with` is empty in the ordinary case, so a
                  // real winner still reads as a winner and nothing is invented.
                  ['Max', extremum(result.analytics.max)],
                  ['Min', extremum(result.analytics.min)],
                  ['Range', result.analytics.range]].map(([k, v]) => (
                  <div key={String(k)} className="flex justify-between"><dt className="text-ink-muted">{k}</dt><dd className="text-ink font-bold">{v}</dd></div>
                ))}
              </dl>
            </Card>
            <Card className="p-5">
              <div className="flex flex-wrap items-center gap-1.5 mb-2">
                <h4 className="text-xs font-semibold text-ink-muted">Insight</h4>
                {(() => { const b = provenanceMapBadge(result.ai_provenance.served_by, result.ai_provenance.any_external); return <span className={`text-xs font-black uppercase px-1.5 py-0.5 rounded ${b.cls}`} title={b.title}>{b.label}</span>; })()}
                {(() => {
                  /* W449 — was a hard-coded green 'QMS · doc-controlled' from document_controlled alone (true for
                     every floor delivery); now the real three-state verdict, doc-controlled noted inside it. */
                  const c = qmsChip(result.quality_assurance?.quality); return c && (
                    <span className={`text-xs font-black uppercase px-1.5 py-0.5 rounded ${c.cls}`} title={c.title}>{c.label}</span>
                  );
                })()}
                {result.quality_assurance?.quality?.compliance && (
                  (() => { const _c = complianceChip(result.quality_assurance.quality.compliance); return (
                    <span className={`text-xs font-black uppercase px-1.5 py-0.5 rounded ${_c.cls}`} title={_c.title}>
                      {_c.label}
                    </span>); })()
                )}
              </div>
              {/* W1255 - the insight, rendered by the shared renderer */}
              <div data-testid="reactor-insight" className="text-xs text-ink-muted leading-relaxed max-h-72 overflow-y-auto space-y-1"><RichText text={result.insight} /></div>
            </Card>
          </div>
        </div>
      )}
    </div>
  );
};
