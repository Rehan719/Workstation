import { SendOutside } from '../SendOutside';   // FU-3621 - the person's own tick, for this one request
import React, { useState, useEffect, useRef } from 'react';
import { ReadFailures, useReadFailures } from '../../components/ReadFailures';   // W931
import { qmsChip, provenanceMapBadge, complianceChip, errorMessage, layerTitle, axiosDetail, immuneReading, bodyOrNull, bodyDetail } from '../../lib/api';
import axios from 'axios';
import { Loader2, Send, Cpu, RefreshCw, Zap, ChevronDown, ChevronUp } from 'lucide-react';
//  W2408 (merged round G12, D06; P11.16) - the scatter says what it shows, has its table, and draws from the tokens
import { ChartFrame, CHART_AXIS, CHART_GRID, chartColour } from '../ChartFrame';

interface SwarmRun {
  run_id: string;
  task: string;
  agents_engaged?: string[];
  agent_ids?: string[];           // fallback
  routing_source?: string;        // W491 — caller | router | fallback
  ceo_synthesis?: string;
  result?: string;                // fallback
  duration_ms?: number;
  fitness?: number;
  status?: string;
  created_at?: string;
}

const STATUS_COLOR: Record<string, string> = {
  STABLE:   'border-ok  text-ok',
  EVOLVING: 'border-yellow-400 text-warn',
  COMPLETE: 'border-blue-400   text-info',
  FAILED:   'border-danger    text-danger',
  default:  'border-white/20   text-ink',
};

function RunCard({ run }: { run: SwarmRun }) {
  const [open, setOpen] = useState(false);
  const agents = run.agents_engaged ?? run.agent_ids ?? [];
  const synthesis = run.ceo_synthesis ?? run.result;
  // W344 — HONEST fields only: runs carry no 'status' or 'fitness' (audit-proven) — the old code
  // invented a synthetic fitness % from duration and a fabricated COMPLETE badge. What a run
  // GENUINELY has: duration_ms + the real QMS verdict.
  const qmsC = qmsChip((run as any)?.quality);   // W449 — three states through the one helper (rule 26)
  const colorCls = qmsC?.verdict === 'fail' ? (STATUS_COLOR.FAILED ?? STATUS_COLOR.default) : STATUS_COLOR.default;

  return (
    <div className={`p-2.5 bg-[#111] mb-2 rounded-md border-l-[3px] ${colorCls.split(' ')[0]} cursor-pointer`} onClick={() => setOpen(o => !o)}>
      <div className="flex justify-between items-start">
        <div>
          <div className="text-xs font-bold text-ink truncate max-w-[200px]">{run.task.slice(0, 50)}{run.task.length > 50 ? '…' : ''}</div>
          <div className="text-xs text-[#666] mt-0.5">
            {agents.length > 0 ? `${agents.join(', ')}` : 'Swarm'}
    {/* W491 — whether the CEO router chose these, or the default set ran because it could not */}
    {run.routing_source === 'fallback' && (
      <span className="text-warn" data-testid="routing-fallback"> (default set — the router named nothing usable)</span>
    )}
    {' · '}{run.run_id.slice(-8)}
          </div>
        </div>
        <div className="text-right shrink-0 ml-2">
          <div className={`text-xs ${colorCls.split(' ')[1] ?? 'text-ink'}`} title={qmsC?.title}>
            {qmsC ? qmsC.label : `${run.duration_ms ?? '—'}ms`}
          </div>
          {open ? <ChevronUp size={10} className="ml-auto text-ink mt-1" /> : <ChevronDown size={10} className="ml-auto text-ink mt-1" />}
        </div>
      </div>
      {open && synthesis && (
        <pre className="mt-2 text-xs text-ink font-mono whitespace-pre-wrap leading-relaxed max-h-40 overflow-y-auto border-t border-white/8 pt-2">
          {synthesis.slice(0, 800)}{synthesis.length > 800 ? '\n…' : ''}
        </pre>
      )}
    </div>
  );
}

const CSUITE_POOL = ['CSO', 'CFO', 'CTO', 'CPO', 'COO', 'CIO', 'CLO', 'Forecasting', 'Policy'];
// W671 (ledger v16 R3.6) — the ONE place this tab's axis is fixed. The request body and both notices read it,
// so the sentence on the page cannot drift from what is posted.
const CASCADE_AXIS = { domain: 'enterprise', realm: 'enterprise' } as const;
//  W1063 - what the hub's read-failure list calls a plan it could not read
const PLAN_READ = "the living plan's objectives";

const SwarmIntelligence: React.FC = () => {
  const { failures: readFailures, note: noteRead, clear: clearRead } = useReadFailures();   // W931 - a read that fails is said
  const [runs, setRuns] = useState<SwarmRun[]>([]);
  // W493 (FU-202) - a read that FAILED is not an empty store; the panel must say which it has
  const [runsErr, setRunsErr] = useState('');
  // W493 (refutation) - the cascade list needs the same state: the fix reached one read of two
  const [cascadeErr, setCascadeErr] = useState('');
  const [loading, setLoading] = useState(true);
  const [task, setTask] = useState('');
  const [delegating, setDelegating] = useState(false);
  const [streamOutput, setStreamOutput] = useState('');
  const [streaming, setStreaming] = useState(false);
  const [cascade, setCascade] = useState<any>(null);   // full org-cascade delivery (Chief → Build-to-Order)
  // §5 user design-control: choose which specialist C-Suite officers run (each drives its own CoE).
  const [csuiteSel, setCsuiteSel] = useState<string[]>(['CSO', 'CFO', 'CTO', 'COO', 'CLO']);
  // W292 — the W280 plan-binding capability reaches the product surface: pick the living plan the
  // cascade grounds in (workstation | an established VSB) and optionally the objective it delivers.
  const [scopes, setScopes] = useState<{ vsb_id: string; name?: string }[]>([]);
  const [scopeSel, setScopeSel] = useState('workstation');
  const [objectives, setObjectives] = useState<{ id: string; title: string; status: string }[]>([]);
  const [objectiveSel, setObjectiveSel] = useState('');
  const outputRef = useRef<HTMLDivElement>(null);

  // W268/W284 — the persisted org-cascade history (appraisals · quality · fabric requisitions ·
  // plan bindings survive the response and are reviewable here)
  const [cascadeRuns, setCascadeRuns] = useState<any[]>([]);
  // W577 (FU-298) — W493 covered the request FAILING. A 200 over a store that could only be read
  // in part still rendered "No persisted cascade runs yet", which is the same untruth arriving by
  // the successful path.
  const [cascadeIncomplete, setCascadeIncomplete] = useState<string | null>(null);
  //  W1063 - the history is said as empty only once a read of it answered, and a refused acceptance is said beside
  //  its own button: it was put in the history's read failure, which took the list it had read off the page
  const [cascadeListed, setCascadeListed] = useState(false);
  const [acceptErr, setAcceptErr] = useState<{ run: string; why: string } | null>(null);

  const loadRuns = async () => {
    // W493 (FU-202, sweep S11.2, C4) - this swallowed the error, so an UNREACHABLE backend produced the
    // same empty list as a genuinely empty store, and the panel then declared the swarm "online -
    // waiting for orchestration signal". A failed read is its own state.
    try {
      const res = await axios.get('/api/v1/swarm/runs');
      setRuns(res.data.runs ?? []);
      setRunsErr('');
    } catch (e) { setRunsErr(errorMessage(e)); }
    finally { setLoading(false); }
  };

  const loadCascadeRuns = async () => {
    try {
      // W493 (refutation) - the FU-202 fix reached loadRuns and left this identical swallow one
      // function below it, so the Org Cascade panel reported an unreadable list as "no cascades".
      const res = await axios.get('/api/v1/swarm/cascade/runs');
      setCascadeRuns(res.data.runs ?? []);
      // W577 (FU-298) — `total` is what a reader takes as "how many cascades have run", and the
      // route says when it is short. This read .runs and dropped the rest.
      setCascadeIncomplete(res.data.total_is_incomplete ? (res.data.total_basis ?? '') : null);
      setCascadeErr('');
      setCascadeListed(true);
    } catch (e) { setCascadeErr(errorMessage(e)); }
  };

  useEffect(() => {
    loadRuns(); loadCascadeRuns();
    axios.get('/api/v1/vsb').then(res => {
      const rows = res.data?.entities ?? res.data?.vsbs ?? [];
      setScopes(Array.isArray(rows) ? rows.filter((v: any) => v?.vsb_id) : []);
    }).catch(noteRead('the entities'));
  }, []);

  // W292 — when a VSB scope is chosen, offer its living plan's OPEN objectives for binding
  useEffect(() => {
    setObjectiveSel('');
    //  W1063 - a plan that could not be read is said, not offered as one with no objective, and only the chosen
    //  plan's answer is used: one that answers after another plan was chosen is dropped
    let live = true;
    setObjectives([]);
    if (scopeSel === 'workstation') { clearRead(PLAN_READ); return; }
    axios.get(`/api/v1/business-plan?scope=${encodeURIComponent(scopeSel)}`).then(res => {
      if (!live) return;
      const objs = (res.data?.plan ?? res.data)?.objectives ?? [];
      setObjectives(objs.filter((o: any) => o.status !== 'done'));
      clearRead(PLAN_READ);
    }).catch(e => { if (live) noteRead(PLAN_READ)(e); });
    return () => { live = false; };
  }, [scopeSel]);

  useEffect(() => {
    if (outputRef.current) outputRef.current.scrollTop = outputRef.current.scrollHeight;
  }, [streamOutput]);

  const delegate = async () => {
    if (!task.trim() || delegating) return;
    setDelegating(true);
    setStreamOutput('');
    setStreaming(false);

    try {
      // Run the FULL org cascade (Chief → Board → AI CEO → C-Suite → CoE → BTO → Build-to-Order →
      // Products) on Workstation's OWN native fabric. The endpoint returns the structured delivery as
      // JSON (every tier + the integrated living management systems + arms-length governance + the
      // UEG provenance seal) — render it, don't treat it as a stream.
      setStreaming(true); setCascade(null); setStreamOutput('');
      const response = await fetch('/api/v1/swarm/cascade', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          mission: task, ...CASCADE_AXIS, csuite_roles: csuiteSel,
          // W292 — the cascade grounds in the SELECTED living plan and can deliver ONE objective
          scope: scopeSel, objective_id: objectiveSel || undefined,
        }),
      });
      if (response.ok) {
        setCascade(await response.json());
      } else if (response.status === 404 || response.status === 405) {
        // the cascade route is not served here: the plain delegation is the only path there is
        // W491 (sweep S11.11, C10) — `n_agents` is not a field of DelegateRequest, so pydantic dropped
        // it silently and the 3 this asked for never had any effect. Asking for something the API
        // cannot honour is the same defect as a count that covers nothing.
        const res = await axios.post('/api/v1/swarm/delegate', { task });
        setStreamOutput(JSON.stringify(res.data, null, 2));
      } else {
        // W649 (FU-640, ledger v14 R3) — A REFUSAL IS THE RESULT. Any non-OK answer used to fall through to
        // the UNGATED delegate route, so a Mode 3 review gate that refused the cascade (409) was hidden and
        // the mission ran anyway by another door. The server's own reason is shown and nothing else is run.
        let reason = `the cascade was refused (HTTP ${response.status})`;
        //  W960 (FU-1181) - a body that is not JSON leaves the status line above standing
        const body = await bodyOrNull(response);
        const d = body?.detail ?? body;
        //  W1013 - a field check (a list) by its field; it was said by the status line alone
        reason = typeof d === 'string' ? d : Array.isArray(d) ? bodyDetail(body, reason)
          : [d?.error, d?.message, d?.note, d?.clear_by && `clear by: ${d.clear_by}`].filter(Boolean).join(' — ') || reason;
        setStreamOutput(`NOT RUN — ${reason}\n\nNothing was delegated by another route.`);
      }
      setStreaming(false);
      await loadRuns();
      await loadCascadeRuns();
      setTask('');
    } catch (e: any) {
      setStreamOutput(`Error: ${axiosDetail(e, errorMessage(e))}`);
      setStreaming(false);
    } finally {
      setDelegating(false);
    }
  };

  // W344 — the old 'Pareto: Accuracy vs Latency' plotted INVENTED fitness against an x that was
  // never latency, with a hardcoded no-data fallback. This is now a REAL scatter of what runs
  // genuinely measure: QMS delivery coverage (y) vs duration (x, scaled) — empty when no runs.
  // W494 (FU-102) - a run whose quality gate could NOT assess it still carried a
  // delivery_coverage, and on the deterministic floor that value is 1.0 by construction: the floor
  // emits every requested heading, so coverage cannot come out low. Each such run therefore plotted
  // as a top-of-chart point on an axis labelled measured. A run the gate could not assess is
  // excluded and counted, so the chart says what it left out instead of silently including it.
  const plottableRuns = runs.filter(r => typeof (r as any)?.quality?.delivery_coverage === 'number' && r.duration_ms);
  const assessedRuns = plottableRuns.filter(r => (r as any)?.quality?.qms_gate_passed === true
                                              || (r as any)?.quality?.qms_gate_passed === false);
  const unassessedRunCount = plottableRuns.length - assessedRuns.length;
  const paretoPoints: { x: number; y: number }[] = assessedRuns
    .slice(0, 8)
    .map(r => ({ x: Math.min(95, 5 + (r.duration_ms! / 60000) * 90),
                 y: (r as any).quality.delivery_coverage }));
  //  W2408 (P11.16) - the chart's table: each plotted run's measured duration, as the run recorded it
  const paretoMs = assessedRuns.slice(0, 8).map(r => r.duration_ms!);

  return (
    <div className="p-5 bg-[#050505] text-ink rounded-2xl border border-[#1a1a1a]">
      <ReadFailures failures={readFailures} />
      <div className="flex items-center justify-between mb-5">
        <h2 className="text-fuchsia-500 text-lg font-bold uppercase">Swarm Intelligence Hub</h2>
        {/* W1063 - it read the delegate runs alone, and had no name */}
        <button type="button" onClick={() => { loadRuns(); loadCascadeRuns(); }} aria-label="Read the run lists again"
          title="Read the run lists again" className="p-1.5 rounded hover:bg-white/5 text-ink hover:text-ink">
          <RefreshCw size={13} />
        </button>
      </div>

      {/* Delegate panel */}
      <div className="mb-5 bg-[#0a0a0a] p-4 rounded-xl border border-[#111]">
        <h3 className="text-xs text-[#666] mb-3 uppercase tracking-widest flex items-center gap-1.5">
          <Cpu size={11} /> Delegate Mission to Swarm
        </h3>
        <div className="mb-3 empty:hidden"><SendOutside doors={['/api/v1/swarm/cascade']} /></div>
        <div className="flex gap-2">
          <input
            value={task}
            onChange={e => setTask(e.target.value)}
            onKeyDown={e => e.key === 'Enter' && delegate()}
            placeholder="Describe the mission for the agent swarm..."
            className="flex-1 bg-[#111] border border-[#222] rounded-lg px-3 py-2 text-xs text-ink placeholder-[#444] focus:outline-none focus:border-fuchsia-800"
          />
          <button
            onClick={delegate}
            disabled={delegating || !task.trim()}
            className="flex items-center gap-1.5 px-3 py-2 rounded-lg bg-fuchsia-900/40 hover:bg-fuchsia-900/60 text-fuchsia-400 border border-fuchsia-800/30 text-xs font-semibold disabled:opacity-50"
          >
            {delegating ? <Loader2 size={12} className="animate-spin" /> : <Send size={12} />}
            {delegating ? 'Cascading…' : 'Cascade'}
          </button>
        </div>

        {/* §5 user design-control — choose which specialist C-Suite officers run (each drives its own CoE) */}
        <div className="mt-2 flex flex-wrap items-center gap-1">
          <span className="text-xs font-semibold text-ink mr-1">C-Suite</span>
          {CSUITE_POOL.map(role => {
            const on = csuiteSel.includes(role);
            return (
              <button key={role} type="button" disabled={delegating}
                onClick={() => setCsuiteSel(s => on ? s.filter(x => x !== role) : [...s, role])}
                className={`text-xs font-semibold px-1.5 py-0.5 rounded border transition-colors disabled:opacity-50 ${on ? 'bg-fuchsia-500/15 text-fuchsia-300 border-fuchsia-500/40' : 'bg-white/5 text-ink border-subtle hover:text-ink'}`}>
                {role}
              </button>
            );
          })}
        </div>

        {/* W292 — ground the cascade in a living plan + optionally deliver ONE of its objectives */}
        <div className="mt-2 flex flex-wrap items-center gap-2">
          <span className="text-xs font-semibold text-ink">Living plan:</span>
          <select value={scopeSel} onChange={e => setScopeSel(e.target.value)} disabled={delegating}
            className="text-xs bg-black/40 border border-subtle rounded px-1.5 py-1 text-ink focus:outline-none">
            <option value="workstation">workstation</option>
            {scopes.map(v => <option key={v.vsb_id} value={v.vsb_id}>{v.name || v.vsb_id}</option>)}
          </select>
          {scopeSel !== 'workstation' && (
            <select value={objectiveSel} onChange={e => setObjectiveSel(e.target.value)} disabled={delegating}
              className="text-xs bg-black/40 border border-subtle rounded px-1.5 py-1 text-ink focus:outline-none max-w-[260px]">
              <option value="">(no objective binding)</option>
              {objectives.map(o => <option key={o.id} value={o.id}>[{o.status}] {o.title.slice(0, 50)}</option>)}
            </select>
          )}
          <span className="text-xs text-ink">the Chief/CEO tiers ground in this plan; a bound QMS-passed run advances the objective</span>
          <span data-testid="cascade-axis-fixed" className="text-xs text-ink">runs as domain {CASCADE_AXIS.domain} · realm {CASCADE_AXIS.realm} — fixed on this tab whatever the mission says; no CoE specialism is sent</span>
        </div>

        {streaming && !cascade && (
          <div className="mt-3 flex items-center gap-2 text-xs text-ink"><Loader2 size={12} className="animate-spin" /> The living organisation is delivering — Chief → Board → AI CEO → C-Suite → CoE → BTO → Build-to-Order…</div>
        )}
        {streamOutput && (
          <div ref={outputRef} className="mt-3 max-h-48 overflow-y-auto font-mono text-xs text-ok bg-black/40 rounded-lg p-3 leading-relaxed whitespace-pre-wrap border border-white/5">
            {streamOutput}
            {streaming && <span className="animate-pulse">█</span>}
          </div>
        )}
        {cascade && (
          <div className="mt-3 space-y-2">
            {/* §5↔§6 — the living organisation's delivery, in-house + governed + provenance-sealed */}
            <div className="flex flex-wrap items-center gap-1.5">
              <span className="text-xs font-semibold text-fuchsia-400">Living-Organisation delivery</span>
              <span data-testid="cascade-axis" className="text-xs font-black uppercase px-1.5 py-0.5 rounded bg-surface-raised text-ink-muted">run as: {CASCADE_AXIS.domain} / {CASCADE_AXIS.realm}</span>
              {(() => { const b = provenanceMapBadge(cascade.ai_provenance?.served_by, cascade.ai_provenance?.any_external); return <span className={`text-xs font-black uppercase px-1.5 py-0.5 rounded ${b.cls}`} title={b.title}>{b.label}</span>; })()}
              {/* W494 (FU-130) — an emerald chip read as governance over the whole cascade. The gate
                  receives the intent label, the domain and a constant attestation sentence; it never
                  sees what any tier produced, so it cannot come out otherwise for a well-formed
                  request. Neutral, and it names what was screened. */}
              {cascade.governance && (
                <span className="text-xs font-black uppercase px-1.5 py-0.5 rounded bg-surface-raised text-ink-muted"
                      title={cascade.governance.scope} data-testid="cascade-gov-chip">
                  intent gate: {cascade.governance.status}
                  {cascade.governance.content_screened === false ? ' · content not screened' : ''}
                </span>
              )}
              {/* W491 (FU-159) - the API stopped sending `integrated` (a static catalogue reported as a
                  record of operation) and sends `operated_this_run` instead. Reading the removed field made
                  this chip vanish silently, so the honest list never reached the page. */}
              {Array.isArray(cascade.management_systems?.operated_this_run) && cascade.management_systems.operated_this_run.length > 0 && (
                <span className="text-xs font-black uppercase px-1.5 py-0.5 rounded bg-info/15 text-info"
                      title={cascade.management_systems.operated_basis}
                      data-testid="mgmt-operated-chip">mgmt operated: {cascade.management_systems.operated_this_run.join('·')}</span>
              )}
              {(() => { const c = qmsChip(cascade.quality, 'QMS gate:'); return c && (
                <span className={`text-xs font-black uppercase px-1.5 py-0.5 rounded ${c.cls}`}
                  title={`${c.title}\n§10 quality bar: ${(cascade.quality.bar || []).join(' · ')}${cascade.quality.quality_record_hash ? `\nDocument-controlled under the QMS (DCMS) · record ${String(cascade.quality.quality_record_hash).slice(0, 16)}…` : ''}`}>
                  {c.label}
                </span>
              ); })()}
              {cascade.biomimetic?.immune && (
                <span className="text-xs font-black uppercase px-1.5 py-0.5 rounded bg-violet-500/15 text-violet-300" title={layerTitle(cascade.biomimetic)}>
                  organism: immune {immuneReading(cascade.biomimetic.immune)} · {cascade.biomimetic.circadian}
                </span>
              )}
              {cascade.quality?.compliance && (
                (() => { const _c = complianceChip(cascade.quality.compliance); return (
                  <span className={`text-xs font-black uppercase px-1.5 py-0.5 rounded ${_c.cls}`} title={_c.title}>
                    {_c.label}
                  </span>); })()
              )}
              {cascade.ueg_hash && <span className="text-xs font-mono text-ink" title={cascade.ueg_hash}>UEG {String(cascade.ueg_hash).slice(0, 12)}…</span>}
              {/* W278/W284 — the organism's posture BEHAVIORALLY shaped this run */}
              {cascade.homeostasis_adaptation && (
                <span className="text-xs font-black uppercase px-1.5 py-0.5 rounded bg-violet-500/15 text-violet-300"
                  title={`honest cognitive demand reported: ${cascade.homeostasis_adaptation.demand_nodes_reported} calls`}>
                  §8 tempo: {cascade.homeostasis_adaptation.csuite_concurrent ? `concurrent ×${cascade.homeostasis_adaptation.granted_parallel}` : 'sequential'} · demand {cascade.homeostasis_adaptation.demand_nodes_reported}
                </span>
              )}
              {/* W280/W284 — the objective this run delivered on the living plan */}
              {cascade.plan_binding && (
                <span className={`text-xs font-black uppercase px-1.5 py-0.5 rounded ${cascade.plan_binding.advanced ? 'bg-ok/15 text-ok' : 'bg-surface-raised text-ink-muted'}`}>
                  plan: {cascade.plan_binding.result}
                </span>
              )}
              {/* W271/W284 — BMS/EMS COMPUTE over this run's own telemetry (simulated constants, honestly labelled) */}
              {cascade.management_systems?.bms && (
                <span className="text-xs font-black uppercase px-1.5 py-0.5 rounded bg-slate-700/40 text-ink-secondary"
                      title={cascade.management_systems.bms.status_basis || cascade.management_systems.bms.caveat}
                      data-testid="bms-chip">
                  BMS {String(cascade.management_systems.bms.status).replace(/_/g, ' ')}
                  {' · '}${cascade.management_systems.bms.cost_per_insight_usd}/insight (sim)
                </span>
              )}
              {/* W489 (sweep S11.7, C3) — this chip was emerald and showed a fixed 0.85 as a percentage
                  presented as this run's efficiency gain, beside the PROCESS-LIFETIME CO₂ total shown as
                  this run's. The run's own estimate and the process total are now separate numbers, and
                  the constant is labelled a constant in a neutral chip like the BMS one above. */}
              {cascade.management_systems?.ems && (
                <span className="text-xs font-black uppercase px-1.5 py-0.5 rounded bg-slate-700/40 text-ink-secondary" title={cascade.management_systems.ems.caveat} data-testid="ems-chip">
                  EMS · CO₂ this run {cascade.management_systems.ems.co2_kg_this_run}kg (est.)
                  {cascade.management_systems.ems.process_total_co2_kg != null
                    ? ` · process total ${cascade.management_systems.ems.process_total_co2_kg}kg` : ''}
                  {' · efficiency '}{cascade.management_systems.ems.efficiency_gain_constant} (constant, not measured)
                </span>
              )}
            </div>
            {([
              // W492 (FU-188) - this label named the Chief as a trained twin model, which does not exist
              ['Chief of the Board (the founder\'s standing charter — no twin model is trained)', cascade.level_0_chief_of_board],
              ['Board of Directors — action plan', cascade.level_0b_board_resolution],
              ['AI CEO — directive', cascade.level_1_ceo_directive],
              ['Business Transformation Office', cascade.level_4_business_transformation_office],
              ['Build-to-Order — operational delivery', cascade.level_5_build_to_order],
              ['Products & Services catalogue', cascade.products_services_catalogue],
            ] as [string, string][]).filter(([, v]) => v).map(([label, text]) => (
              <details key={label} className="bg-black/40 rounded-lg border border-white/5">
                <summary className="text-xs font-semibold text-ink px-3 py-2 cursor-pointer">{label}</summary>
                {/* W1063 - each tier whole: it was cut at 1,400 characters, unmarked, in a box that scrolls */}
                <pre className="text-xs text-ink font-mono whitespace-pre-wrap leading-relaxed max-h-44 overflow-y-auto px-3 pb-3">{String(text)}</pre>
              </details>
            ))}
            {/* §5 — the specialist C-Suite, each officer driving its own Centre of Excellence */}
            {Array.isArray(cascade.csuite_roster?.engaged) && cascade.csuite_roster.engaged.length > 0 && (
              <details className="bg-black/40 rounded-lg border border-white/5">
                <summary className="text-xs font-semibold text-ink px-3 py-2 cursor-pointer">
                  C-Suite → Centres of Excellence ({cascade.csuite_roster.engaged.length} officers, each drives a CoE)
                </summary>
                <div className="px-3 pb-3 space-y-2">
                  {/* W660 (FU-715) - a role that was asked for and did not run is named, with the reason */}
                  {Array.isArray(cascade.csuite_roster.not_run) && cascade.csuite_roster.not_run.length > 0 && (
                    <p data-testid="cascade-roles-not-run" className="text-xs text-warn leading-relaxed">
                      {typeof cascade.csuite_roster.basis === 'string' ? cascade.csuite_roster.basis : 'Some roles asked for did not run.'}{' '}
                      {cascade.csuite_roster.not_run.map((n: any) => `${String(n?.role)}: ${String(n?.why)}`).join(' · ')}
                    </p>
                  )}
                  {cascade.csuite_roster.engaged.map((role: string) => (
                    <div key={role} className="border-t border-white/5 pt-2">
                      <p className="text-xs font-semibold text-fuchsia-300">{role}</p>
                      <pre className="text-xs text-ink font-mono whitespace-pre-wrap leading-relaxed max-h-28 overflow-y-auto">{String(cascade.level_2_csuite?.[role] || '')}</pre>
                      {cascade.level_3_coe?.[`${role} CoE`] && (
                        <pre className="mt-1 text-xs text-info font-mono whitespace-pre-wrap leading-relaxed max-h-24 overflow-y-auto border-l border-info/20 pl-2">↳ CoE — {String(cascade.level_3_coe[`${role} CoE`])}</pre>
                      )}
                    </div>
                  ))}
                </div>
              </details>
            )}
            {cascade.withheld && <p data-testid="cascade-withheld" className="text-xs text-ink">{cascade.withheld}</p>}
            {/* §5 — each tier manages, appraises and develops the tier below (arms-length upward pass) */}
            {cascade.appraisals && Object.keys(cascade.appraisals).length > 0 && (
              <details className="bg-black/40 rounded-lg border border-white/5">
                {/* W801 (FU-982, ledger v17 R3[6]) - the heading follows what the run applied. It said each tier
                    develops the one below on runs that applied no development action at all. */}
                <summary data-testid="cascade-appraisal-heading" title={cascade.development_applied_basis ?? undefined} className="text-xs font-semibold text-ink px-3 py-2 cursor-pointer">
                  {Object.keys(cascade.development_applied ?? {}).filter((k: string) => k !== 'not_persisted').length > 0
                    ? `Management appraisal & development (an earlier cycle's development action was given to ${Object.keys(cascade.development_applied ?? {}).filter((k: string) => k !== 'not_persisted').length} tier(s); whether each acted on it is not assessed)`
                    : 'Management appraisal (this run applied no development action from an earlier cycle)'}
                </summary>
                <div className="px-3 pb-3 space-y-2">
                  {Object.entries(cascade.appraisals).map(([k, v]: any) => (
                    <div key={k} className="border-t border-white/5 pt-2">
                      <p className="text-xs font-semibold text-warn">{String(k).replace(/_/g, ' ')}</p>
                      <pre className="text-xs text-ink font-mono whitespace-pre-wrap leading-relaxed max-h-28 overflow-y-auto">{String(v)}</pre>
                    </div>
                  ))}
                </div>
              </details>
            )}
            {/* W272/W284 — the fabric resources the BTO requisitioned inside this cascade. W491 (FU-159):
                the count covered a mixed population and the heading claimed all of it RAN, while most of
                the eligible resources only read state that was already there. The heading now counts only
                the facilities that ran, and each row says which kind it was. */}
            {Array.isArray(cascade.fabric_requisitions) && cascade.fabric_requisitions.length > 0 && (
              <details className="bg-black/40 rounded-lg border border-white/5">
                <summary className="text-xs font-semibold text-ink px-3 py-2 cursor-pointer"
                         data-testid="fabric-requisitions-heading">
                  §7 fabric requisitioned ({cascade.fabric_requisitions.length}) —{' '}
                  {cascade.fabric_requisitions_summary?.facilities_ran
                    ?? cascade.fabric_requisitions.filter((f: any) => f.kind === 'facility_run').length} ran,{' '}
                  {(cascade.fabric_requisitions_summary?.state_read
                    ?? cascade.fabric_requisitions.filter((f: any) => f.kind === 'status_read').length)
                   + (cascade.fabric_requisitions_summary?.records_queried
                    ?? cascade.fabric_requisitions.filter((f: any) => f.kind === 'query').length)} read only
                </summary>
                <div className="px-3 pb-3 space-y-2">
                  {cascade.fabric_requisitions.map((f: any) => (
                    <div key={f.resource} className="border-t border-white/5 pt-2">
                      <p className="text-xs font-semibold text-accent">{f.resource}{' '}
                        <span className={`font-mono normal-case ${f.kind === 'facility_run' ? 'text-ok' : 'text-ink-muted'}`}
                              data-testid={`fabric-kind-${f.resource}`}>
                          {f.kind === 'facility_run' ? `ran ${f.endpoint ?? ''}` : (f.kind_phrase ?? f.kind ?? 'kind not recorded')}
                        </span> · match ×{f.match_hits}</p>
                      {f.output && <pre className="text-xs text-ink font-mono whitespace-pre-wrap leading-relaxed max-h-24 overflow-y-auto">{String(f.output)}</pre>}
                    </div>
                  ))}
                </div>
              </details>
            )}
            {cascade.management_systems?.document_control && Object.keys(cascade.management_systems.document_control).length > 0 && (
              <p className="text-xs text-ink leading-relaxed">Document-controlled (DCMS, SHA3-512): {Object.entries(cascade.management_systems.document_control).map(([k, v]: any) => `${k} ${String(v).slice(0, 8)}…`).join('  ·  ')}</p>
            )}
          </div>
        )}
      </div>

      <div className="grid grid-cols-2 gap-5">
        {/* Active Swarm Runs */}
        <div className="bg-[#0a0a0a] p-4 rounded-xl border border-[#111]">
          <h3 className="text-xs text-[#666] mb-4 uppercase tracking-widest flex items-center gap-1.5">
            <Zap size={10} /> Recent Swarm Runs
          </h3>
          {loading ? (
            <div className="flex items-center gap-2 text-ink text-xs">
              <Loader2 size={12} className="animate-spin" /> Loading…
            </div>
          ) : runsErr ? (
            /* W493 (refutation) - the page's PRIMARY run list still said "no swarm runs yet" when the
               read had FAILED; the FU-202 fix only reached the feed panel below it. */
            <p className="text-xs text-warn" data-testid="swarm-runs-panel-unreadable">
              The run list could not be read ({runsErr}) — whether any run exists is unknown.
            </p>
          ) : runs.length === 0 ? (
            <p className="text-xs text-[#444]" data-testid="swarm-runs-panel-empty">No delegate run is recorded yet. This panel lists runs of POST /swarm/delegate. The control above does not make one: it runs an org cascade, which is recorded under Org Cascade History.</p>
          ) : (
            <div className="max-h-60 overflow-y-auto">
              {runs.slice(0, 8).map(r => <RunCard key={r.run_id} run={r} />)}
            </div>
          )}
        </div>

        {/* W268/W284 — the persisted org-cascade history: the appraise/develop record SURVIVES */}
        <div className="bg-[#0a0a0a] p-4 rounded-xl border border-[#111]">
          <h3 className="text-xs text-[#666] mb-4 uppercase tracking-widest flex items-center gap-1.5">
            <Zap size={10} /> Org Cascade History (persisted)
          </h3>
          {/* W493 (refutation) - an unreadable cascade list is not an empty one either */}
          {cascadeErr ? (
            <p className="text-xs text-warn" data-testid="cascade-runs-unreadable">
              The cascade history could not be read ({cascadeErr}) — whether any cascade ran is unknown.
            </p>
          ) : !cascadeListed ? (
            <p className="text-xs text-[#666]" data-testid="cascade-runs-reading">Reading the cascade history…</p>
          ) : cascadeRuns.length === 0 ? (
            <p className="text-xs text-[#444]" data-testid="cascade-runs-empty">
              {cascadeIncomplete !== null
                ? "The cascade history could not be read whole, so whether any cascade ran is unknown."
                : "No persisted cascade runs yet."}
            </p>
          ) : (
            <>
            {cascadeIncomplete !== null && (
              <p data-testid="cascade-runs-incomplete" title={cascadeIncomplete || undefined}
                 className="text-xs font-bold text-warn mb-1">
                runs are missing from this history — it could not be read whole
              </p>
            )}
            <div className="max-h-60 overflow-y-auto space-y-2">
              {cascadeRuns.slice(0, 8).map((cr: any) => (
                <div key={cr.run_id} className="border-t border-white/5 first:border-t-0 pt-1.5 first:pt-0">
                  <div className="flex flex-wrap items-center gap-1.5">
                    <span className="text-xs font-mono text-ink">{cr.run_id}</span>
                    <span className="text-xs text-ink font-bold truncate max-w-[180px]" title={cr.mission}>{cr.mission}</span>
                    {(() => { const c = qmsChip(cr.quality); return c && (
                      <span className={`text-xs font-black uppercase px-1 py-0.5 rounded ${c.cls}`} title={c.title}>{c.label}</span>
                    ); })()}
                    {cr.appraisals && <span className="text-xs text-warn">{Object.keys(cr.appraisals).length} appraisals</span>}
                    {/* W491 — a chip on a past run says whether that resource ran or was only read */}
                    {(cr.fabric_requisitions ?? []).map((f: any) => (
                      <span key={f.resource}
                            title={f.kind === 'facility_run' ? `ran ${f.endpoint ?? ''}`
                                   : f.kind ? 'read only — no facility ran for this mission'
                                   : 'what this resource did was not recorded on this run'}
                            className={`text-xs font-black uppercase px-1 py-0.5 rounded ${
                              f.kind === 'facility_run' ? 'bg-accent/10 text-accent' : 'bg-surface-raised text-ink-muted'}`}>
                        {f.resource}{f.kind && f.kind !== 'facility_run' ? ' (read)' : ''}
                      </span>
                    ))}
                    {cr.plan_binding?.result && <span className="text-xs text-ok">plan: {cr.plan_binding.result}</span>}
                  </div>
                  {/* W851 (FU-1049) - a person accepts THIS version of an entity's delivery; acceptance earns nothing by itself */}
                  {cr.acceptance ? (
                    <p data-testid="cascade-run-accepted" className="text-xs text-ok" title={cr.acceptance.earns_basis}>
                      accepted by {cr.acceptance.accepted_by}{cr.acceptance.accepted_by_verified ? '' : ' (not verified)'} at {cr.acceptance.at} — version {String(cr.acceptance.delivery_sha256).slice(0, 12)}
                      {' — '}{cr.acceptance.earned_wst == null ? 'earned nothing by itself' : `earned ${cr.acceptance.earned_wst} WST`}
                    </p>
                  ) : cr.acceptance_basis ? (
                    <p data-testid="cascade-run-acceptance-unread" className="text-xs text-warn">{cr.acceptance_basis}</p>
                  ) : cr.delivery_sha256 && cr.business_plan_scope && cr.business_plan_scope !== 'workstation' ? (
                    <>
                    <button type="button" data-testid="cascade-run-accept"
                      title="Records that you accepted this version of the delivery. Acceptance by itself earns nothing: only an accepted contract's agreed amount is earned."
                      onClick={async () => {
                        setAcceptErr(null);
                        try {
                          await axios.post(`/api/v1/swarm/cascade/runs/${cr.run_id}/accept`, { delivery_sha256: cr.delivery_sha256 });
                          loadCascadeRuns();
                        } catch (e) { setAcceptErr({ run: cr.run_id, why: `Not accepted: ${errorMessage(e)}` }); }
                      }}
                      className="text-xs font-black uppercase px-1.5 py-0.5 rounded border border-subtle text-ink hover:text-ok">
                      accept this delivery
                    </button>
                    {acceptErr && acceptErr.run === cr.run_id && (
                      <p role="alert" data-testid="cascade-run-accept-error" className="text-xs text-warn">{acceptErr.why}</p>
                    )}
                    </>
                  ) : null}
                </div>
              ))}
            </div>
            </>
          )}
        </div>
      </div>

      <div className="grid grid-cols-2 gap-5">
        {/* Pareto Frontier */}
        <div className="bg-[#0a0a0a] p-4 rounded-xl border border-[#111]">
          {/* W344 — a REAL measured scatter (was: invented fitness on an x that was never latency,
              with a hardcoded no-data fallback rendered as live) */}
          <h3 className="text-xs text-[#666] mb-4 uppercase tracking-widest" data-testid="pareto-title">
            QMS coverage vs run duration
            {/* W494 (refutation) - the caption claimed to name what it left out while slice(0, 8)
                dropped assessed runs silently. Both exclusions are named. */}
            {unassessedRunCount > 0
              ? ` — ${unassessedRunCount} run(s) excluded: the quality gate could not assess them`
              : ' (gate-assessed runs only)'}
            {assessedRuns.length > paretoPoints.length
              ? ` — ${assessedRuns.length - paretoPoints.length} more assessed run(s) beyond the 8 plotted`
              : ''}
          </h3>
          <ChartFrame
            title="QMS coverage against run duration"
            units="Coverage: the share of the quality gate's checks met (0 to 1); duration: the run's measured time (the axis spans 0 to 60 s; a slower run sits at its end)"
            source="Source: this session's swarm runs, as each run recorded them; only runs the quality gate assessed are plotted."
            basis="measured"
            table={{ columns: ['Run', 'Coverage', 'Duration (ms)'], rows: paretoPoints.map((p, i) => [i + 1, p.y, paretoMs[i]]) }}
            data-testid="pareto-chart"
          >
          <svg viewBox="0 0 100 100" className="w-full h-[120px]" aria-label="QMS coverage vs duration scatter">
            <line x1="0" y1="100" x2="100" y2="100" stroke={CHART_GRID} strokeWidth="0.5" />
            <line x1="0" y1="0" x2="0" y2="100" stroke={CHART_GRID} strokeWidth="0.5" />
            {paretoPoints.map((p, i) => (
              <circle
                key={i}
                cx={p.x}
                cy={100 - p.y * 95}
                r="2.5"
                fill={chartColour(3)}
              />
            ))}
            {paretoPoints.length === 0 && (
              <text x="50" y="55" fontSize="5" fill={CHART_AXIS} textAnchor="middle">
                {unassessedRunCount > 0
                  ? `no gate-assessed runs — ${unassessedRunCount} run(s) could not be assessed`
                  : 'no measured runs yet — nothing simulated'}
              </text>
            )}
            <text x="95" y="99" fontSize="5" fill={CHART_AXIS} textAnchor="end">Duration</text>
            <text x="4" y="6" fontSize="5" fill={CHART_AXIS}>Coverage</text>
          </svg>
          </ChartFrame>
          {runs.length > 0 && (
            <div className="mt-2 space-y-1">
              {runs.slice(0, 3).map(r => (
                <div key={r.run_id} className="flex justify-between text-xs text-[#555]">
                  <span className="truncate max-w-[140px]">{r.task.slice(0, 30)}…</span>
                  <span className="text-fuchsia-500">{r.duration_ms ? `${r.duration_ms}ms` : '—'}</span>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* Emergence Feed */}
      <div className="mt-5 bg-[#0a0a0a] p-4 rounded-xl border border-[#111]">
        {/* W493 (FU-202) - nothing streams: this renders the last completed delegate runs */}
        <h3 className="text-xs text-[#666] mb-2.5 uppercase tracking-widest" data-testid="emergence-heading">Completed delegate runs (most recent first)</h3>
        <div className="font-mono text-xs text-ok space-y-1">
          {runs.length > 0 ? (
            runs.slice(0, 5).map(r => (
              <div key={r.run_id}>
                [{r.created_at ? new Date(r.created_at).toLocaleTimeString() : '--:--:--'}] SWARM_COMPLETE: {r.task.slice(0, 55)} · {(r.agents_engaged ?? r.agent_ids ?? []).length} agents
              </div>
            ))
          ) : loading ? (
            /* W493 (refutation) - the feed asserted emptiness before the first read had returned */
            <div className="text-[#666]" data-testid="emergence-loading">[--:--:--] READING: loading the run list…</div>
          ) : runsErr ? (
            /* W493 (FU-202) - the run list could not be READ; nothing is known about the swarm */
            <div className="text-warn" data-testid="swarm-runs-unreadable">
              [--:--:--] UNREADABLE: the swarm run list could not be read ({runsErr}) — whether any run
              exists is unknown.
            </div>
          ) : (
            <div className="text-[#666]" data-testid="swarm-runs-empty">
              [--:--:--] EMPTY: no delegate run is recorded. This panel lists completed runs of
              POST /swarm/delegate; it is not a live stream, and an org cascade is recorded separately
              under Org Cascade History.
            </div>
          )}
        </div>
      </div>
    </div>
  );
};

export default SwarmIntelligence;
