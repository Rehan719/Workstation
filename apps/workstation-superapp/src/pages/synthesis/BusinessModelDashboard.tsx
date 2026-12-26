import React from 'react';
// P2.2 (W511) — this is a props CHILD, not a page: it makes no fetch by design, and its parent
// SynthesisStudio already carries provenance. W1019 — that provenance is the RESULT's: `data` is the simulation
// parsed from the result's content, which never carries served_by, so a badge read from it said "provenance not
// recorded" over every simulation, the floor's included. The studio hands the result's own served_by and
// is_external in beside it; the badge is read from those and never composed here.
import { provenanceBadge } from '../../lib/api';
import { Card, Badge } from '@workstation/ui';
import { BarChart3, Users, Zap, PieChart, ArrowUpRight } from 'lucide-react';
import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer } from 'recharts';
//  W2408 (merged round G12, D06; P11.16) - the chart says what it shows, has its table, and draws from the tokens
import { ChartFrame, CHART_AXIS, CHART_GRID, CHART_SURFACE, SIMULATED_DASH, chartColour } from '../../components/ChartFrame';

// W407 — the four stat cards below were HARDCODED ("$4.2B", "+28%", "2.4x", "0.99") and rendered
// identically whatever the model returned, and the chart read data.projections.* unconditionally.
// Upstream, synthesis/api.py used to graft a fixed template's sim_results and the literal
// projections {4.5e7, 2.1e8, 8.4e8} onto real model output when the model omitted them, so a
// genuine result and invented financials were rendered side by side with nothing distinguishing
// them. Both ends now report absence as absence.
const fmtPct = (n: unknown): string =>
  typeof n === "number" && isFinite(n) ? `${(n * 100).toFixed(0)}%` : "—";
const fmtNum = (n: unknown, suffix = ""): string =>
  typeof n === "number" && isFinite(n) ? `${n}${suffix}` : "—";

// W489 — the four sim_results keys synthesis/api.py actually asks the model for, each with the one
// figure worth showing. A key the model omitted is not rendered; nothing here supplies a default.
const SIM_KEYS: [string, string, (v: any) => string][] = [
  ['ese_adoption', 'ESE Adoption', v => fmtPct(v?.early_adopter?.market_share)],
  ['aro_efficiency', 'ARO Efficiency', v => fmtPct(v?.resource_optimization_gain)],
  ['bto_roadmap', 'BTO Velocity', v => fmtNum(v?.implementation_speed_multiplier, 'x')],
  ['drad_resilience', 'DRAD Resilience', v => fmtNum(v?.adaptation_latency_ms, 'ms')],
];

export const BusinessModelDashboard: React.FC<{ data: any; servedBy?: string | null; isExternal?: boolean }> = (
  { data, servedBy, isExternal }) => {
  const sim = data?.sim_results ?? null;
  const proj = data?.projections ?? null;
  //  G165 (FU-3443) - what a person must supply before a figure could be worked out. The route gives no projected figure any
  //  more; the chart and the parameters below draw only a simulation kept from before
  const asks: { assumption: string; why_it_matters?: string }[] =
    Array.isArray(data?.assumptions_to_supply) ? data.assumptions_to_supply : [];
  const chartData = proj
    ? [
        { name: "Year 1", value: proj.year_1 },
        { name: "Year 3", value: proj.year_3 },
        { name: "Year 5", value: proj.year_5 },
      ].filter(d => typeof d.value === "number")
    : [];

  // P2.2 (W511) — read from the SERVER's field, so a model result and a floor-composed one are distinguishable on
  // the page that shows their numbers. W1019 — the result's field, handed in: the simulation's JSON is the model's
  // own, and a served_by in it would be the model naming its own server.
  const prov = provenanceBadge(servedBy, isExternal);
  return (
    <div className="space-y-8 animate-in fade-in slide-in-from-bottom-4 duration-700">
      <div className="flex items-center gap-2">
        <span data-testid="model-provenance" title={prov.title}
              className={`text-xs font-black uppercase px-2 py-0.5 rounded ${prov.cls}`}>
          {prov.label}
        </span>
      </div>
      {(data?.sim_results_note || data?.projections_note || data?.generated === false) && (
        <p role="status" className="text-xs font-bold text-warn leading-relaxed">
          {data?.detail || data?.sim_results_note || data?.projections_note}
        </p>
      )}
      {data?.sim_results_note && data?.projections_note && (
        <p data-testid="no-projection" className="text-xs text-ink-muted leading-relaxed">{data.projections_note}</p>
      )}
      <Card className="p-8 border-subtle bg-overlay/40">
         <h3 className="text-sm font-semibold text-ink mb-4">What you need to supply</h3>
         {asks.length === 0 ? (
            <p data-testid="no-assumptions" className="text-xs text-ink-muted leading-relaxed">
               No assumption was listed. A figure needs one from you before it can be worked out.
            </p>
         ) : (
            <ul data-testid="assumptions" className="space-y-3">
               {asks.map((a, i) => (
                  <li key={i} className="text-xs text-ink leading-relaxed">
                     <span className="font-bold">{a.assumption}</span>
                     {a.why_it_matters && <span className="text-ink-muted"> — {a.why_it_matters}</span>}
                     <span className="block text-ink-muted">Yours to supply: not given</span>
                  </li>
               ))}
            </ul>
         )}
      </Card>
      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
         {/* W1019 — a "Market Size" card read data.market_size, a field the route never asks the model for and no
             writer of a simulation emits, so it said "—" over every one. Removed, as the alignment card was. */}
         <StatCard label="ROI Efficiency" value={fmtPct(sim?.aro_efficiency?.resource_optimization_gain)} icon={Zap} color="text-accent-2" />
         <StatCard label="Swarm Multiplier" value={fmtNum(sim?.bto_roadmap?.implementation_speed_multiplier, "x")} icon={Users} color="text-danger" />
         {/* W460 (P1.12) — a green "GaaS Alignment" card showed a number the MODEL invented in its JSON; the
             constitutional gate never scored this plan. Removed rather than relabelled. */}
      </div>
      <div className="grid grid-cols-1 @[440px]:grid-cols-12 gap-8">
         <Card className="@[440px]:col-span-8 p-8 border-subtle bg-overlay/40">
            <h3 className="text-sm font-semibold text-ink mb-10 flex items-center gap-3">
               <BarChart3 size={18} className="text-accent" />
               Revenue Projections (LTSA Offering)
            </h3>
            {chartData.length === 0 ? (
               <p className="text-xs text-ink-muted italic py-10">
                  No projected figure is given here, so none is charted.
               </p>
            ) : (
            <ChartFrame
               title="Projected revenue, years 1, 3 and 5"
               units="Revenue as the model returned it (no currency is stated in its answer)"
               source={`Source: this simulation's projections (${prov.label}); projected, not measured.`}
               basis="simulated"
               table={{ columns: ['Year', 'Projected revenue'], rows: chartData.map(d => [d.name, d.value]) }}
               data-testid="projections-chart"
            >
            <div className="h-[300px] w-full">
               <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={chartData}>
                     <CartesianGrid strokeDasharray="3 3" stroke={CHART_GRID} vertical={false} />
                     <XAxis dataKey="name" axisLine={false} tickLine={false} tick={{fill: CHART_AXIS, fontSize: 12}} />
                     <YAxis axisLine={false} tickLine={false} tick={{fill: CHART_AXIS, fontSize: 12}} />
                     <Tooltip
                        contentStyle={{backgroundColor: CHART_SURFACE, border: `1px solid ${CHART_GRID}`, borderRadius: '12px'}}
                        itemStyle={{color: chartColour(0), fontSize: '12px'}}
                     />
                     {/* a projection is a simulation: its bars are dashed and only lightly filled */}
                     <Bar dataKey="value" radius={[8, 8, 0, 0]} fill={chartColour(0)} fillOpacity={0.35}
                        stroke={chartColour(0)} strokeDasharray={SIMULATED_DASH} />
                  </BarChart>
               </ResponsiveContainer>
            </div>
            </ChartFrame>
            )}
         </Card>

         <Card className="@[440px]:col-span-4 p-8 bg-accent/5 border-accent/20 flex flex-col justify-between">
            <div>
               {/* W489 (sweep S5.13, C3) — these were JSX LITERALS: a hard-coded attrition-reduction
                   figure, a constant adoption verdict and a three-quarters-full meter, all rendered
                   whatever the model returned and even when it returned nothing (generated:false),
                   directly beneath the amber note saying no parseable simulation came back. They were
                   the removed template's numbers, surviving in markup after the module that produced
                   them started stamping itself measured:false. The strategy text is now the model's
                   own or absent; the meter is gone, because nothing measures adoption velocity. */}
               {/* (refutation) The first cut of this read `data.market_strategy` — a field NO writer in
                   the repo emits — so the card permanently said the model returned nothing while the
                   model's real market_summary and roi_analysis were rendered nowhere at all. Reading a
                   field that does not exist is the same defect as inventing one. These two are what
                   synthesis/api.py actually asks the model for. */}
               <h3 className="text-sm font-semibold text-ink mb-6">Market Summary</h3>
               {data?.market_summary || data?.roi_analysis ? (
                 <div className="space-y-3">
                   {data?.market_summary && (
                     <p className="text-xs text-ink-muted font-bold leading-relaxed">{data.market_summary}</p>
                   )}
                   {data?.roi_analysis && (
                     <p className="text-xs text-ink-muted font-bold leading-relaxed">
                       <span className="text-ink-muted uppercase tracking-widest text-xs block mb-1">ROI analysis</span>
                       {data.roi_analysis}
                     </p>
                   )}
                 </div>
               ) : (
                 <p className="text-xs text-ink-muted font-bold leading-relaxed" data-testid="no-market-strategy">
                   The model returned no market summary, so none is shown.
                 </p>
               )}
            </div>
            {/* W1019 — a "Download Strategy PDF" button here downloaded nothing: it showed a toast promising the
                export in a later release and sent the reader to the CEO chat, which holds none of this simulation.
                The result's own Download, above this dashboard, saves the simulation as the route wrote it. */}
         </Card>
      </div>

      {/* W489 (sweep S5.13, C3) — this card held three hard-coded parameters (a market share, an
          efficiency gain and a velocity multiplier) copied from a template that has since been
          deleted, rendered even when the model returned nothing at all. It now shows the simulation's
          OWN parameters, and says so when there are none rather than showing someone else's numbers
          as this run's. */}
      <Card className="p-8 border-subtle bg-overlay/20">
         <h3 className="text-sm font-semibold text-ink mb-6 flex items-center gap-3">
            <PieChart size={18} className="text-accent-2" />
            Simulation Parameters
         </h3>
         {/* (refutation) The first cut read a parameters array on sim_results that no writer emits, so this
             card permanently claimed no parameters were returned on the very screen whose StatCards
             render sim_results.aro_efficiency and sim_results.bto_roadmap. These four are the keys
             synthesis/api.py actually specifies; each renders only when the model supplied it. */}
         {sim && SIM_KEYS.some(([k]) => sim[k] != null) ? (
            <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
               {SIM_KEYS.filter(([k]) => sim[k] != null).map(([k, label, pick]) => (
                  <SimParam key={k} label={label} value={pick(sim[k])} detail={k} />
               ))}
            </div>
         ) : (
            <p className="text-xs text-ink-muted font-bold leading-relaxed" data-testid="no-sim-parameters">
               No simulation parameters were returned{data?.generated === false ? ' — the model produced no simulation for this model' : ''}.
               Nothing is shown here rather than a set of example figures.
            </p>
         )}
      </Card>
    </div>
  );
};

const StatCard = ({ label, value, icon: Icon, color }: any) => (
  <Card className="p-6 flex items-center gap-6 bg-overlay/40 border-subtle">
     <div className={`p-4 rounded-2xl bg-surface border border-subtle ${color}`}>
        <Icon size={24} />
     </div>
     <div>
        <p className="text-xs font-black text-ink-muted uppercase tracking-widest">{label}</p>
        <p className="text-2xl font-black text-ink">{value}</p>
     </div>
  </Card>
);

const SimParam = ({ label, value, detail }: any) => (
  <div className="p-6 rounded-2xl bg-surface/50 border border-subtle">
     <p className="text-xs font-semibold text-ink-muted mb-1">{label}</p>
     <p className="text-sm font-black text-ink uppercase">{value}</p>
     <p className="text-xs text-accent font-bold mt-2">{detail}</p>
  </div>
);
