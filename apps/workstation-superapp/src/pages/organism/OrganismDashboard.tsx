import React, { useEffect, useState, useCallback, useRef } from 'react';
import axios from 'axios';
import { bodyDetail, immuneReading } from '../../lib/api';
import { motion, AnimatePresence } from 'framer-motion';
import {
  Activity, Brain, Shield, Zap, Heart, Wind, Cpu, Dna,
  RefreshCw, AlertTriangle, CheckCircle2, Circle, Wifi,
  TrendingUp, Building2, GitMerge, Clock, Radio,
  ChevronRight, Loader2, Play, Settings,
  type LucideIcon
} from 'lucide-react';

// ── Type definitions ──────────────────────────────────────────────────────────

interface OrganismStatus {
  organism: string;
  version: string;
  timestamp: string;
  composite_health: number;
  // W491 (sweep S8.16, C10) — the API added these two BECAUSE the headline blend is not fully
  // measured (its metabolic term is simulated). This dashboard was the only consumer ignoring them,
  // so it showed the blend as a straight health percentage.
  composite_health_measured_only?: number;
  composite_health_terms?: Record<string, unknown>;
  composite_health_basis?: string;
  // W494 (FU-116) — UNKNOWN is a real state: the organism context errored, so nothing was measured
  // and no mode is decided. It used to be absent from this union and the lookup below fell back to
  // NOMINAL, which printed a healthy blue "Nominal" for a state nothing assessed.
  mode: 'FULL_POWER' | 'NOMINAL' | 'DEGRADED' | 'EMERGENCY' | 'UNKNOWN';
  mode_basis?: string;
  mode_decided_on?: string | null;
  composite_health_measured_weight?: number;
  health_summary: string;
  systems: {
    immune:        { health: number; observations_in_window?: number | null; observed_basis?: string | null; threat_level: string; errors_in_window: number; review_flags_in_window?: number; response_playbook?: string[]; hot_endpoint?: string };
    nervous:       { arousal_state: string; signal_rate_per_second: number; signals_last_60s: number; by_type: Record<string,number>; total_signals: Record<string,number>; reflex_arcs: number };
    self_healing:  { overall_health: number | null; open_circuits: number; recent_events: unknown[] };
    metabolic:     { energy_ratio?: number | null; energy_acts?: boolean; energy_basis?: string; energy_scope_said?: string | null };
    // S18.1 / S18.6 (W743) - the measured budget, the busiest entities' own figures, the derived carrying capacity
    work_budget?: { seconds_spent?: number; capacity_seconds?: number; gate_basis?: string; spend_basis?: string; fraction_basis?: string;
      unavailable?: string; carrying_capacity?: { entities: number | null; basis: string };
      entities?: { entities_measured: number; basis: string };
      by_entity?: { owner_id: string; vsb_id: string | null; least_headroom_seconds: number; bound_by: string[];
        levels: { level: string; capacity_seconds: number; seconds_spent: number }[] }[] };
    circadian:     { cycle: string; is_peak_focus: boolean };
    // W495 (FU-129, S8.2) - the count is of STORED genomes; encoded_genomes says how many were
    // actually encoded by a model (zero on the deterministic floor, which cannot declare traits)
    genome:        { total_genomes: number; encoded_genomes?: number; encoded_basis?: string };
    reconfiguration: { features_active: number; domains_enabled: number; rpm_limit: number; preferred_provider: string;
      // ledger v17 (FU-979) — how many of those switches anything reads
      features_wired?: number | null; domains_wired?: number | null; preferred_provider_wired?: boolean | null;
      rpm_limit_wired?: boolean | null; wiring_basis?: string };
  };
  operations: {
    lifecycle:     { total_projects: number; by_stage: Record<string,number>; running: number; commercialisation_rate: number; pipeline_health: string };
    vsb:           { total: number; operational: number; domains: string[] };
    // W464 — an approval a review made of a HIGH change is counted apart until the Board ratifies it
    change_control: { pending: number; approved: number; awaiting_board_ratification?: number; implemented: number };
  };
  recommended: { temperature: string; should_throttle: boolean; max_parallel_agents: number; priority: string };
}

// W491 (sweep S8.16, C10) — this declared `type` and `ts`; the API sends `signal_type` and
// `age_seconds` (organism/nervous.py recent_signals). So SIGNAL_COLOR[undefined] fell through to the
// grey fallback on EVERY chip and the chip text rendered empty — a feed of 25 signals whose types the
// reader could not see, with the ages the API does send never displayed at all. The sibling page
// OrganismAnatomy.tsx has read these names correctly all along.
interface Signal {
  signal_type: string;
  source: string;
  payload: string;
  intensity: number;
  age_seconds: number;
}

interface SignalFeed {
  arousal_state: string;
  signal_rate_per_second: number;
  signals: Signal[];
  count: number;
}

// ── Helpers ───────────────────────────────────────────────────────────────────

const MODE_META: Record<string, { label: string; color: string; glow: string }> = {
  FULL_POWER: { label: 'Full Power',  color: 'text-green-400',  glow: 'shadow-green-500/30' },
  NOMINAL:    { label: 'Nominal',     color: 'text-blue-400',   glow: 'shadow-blue-500/30'  },
  DEGRADED:   { label: 'Degraded',    color: 'text-yellow-400', glow: 'shadow-yellow-500/30'},
  EMERGENCY:  { label: 'Emergency',   color: 'text-red-400',    glow: 'shadow-red-500/40'   },
  // W494 — nothing measured, nothing decided. Never shown as a healthy mode.
  UNKNOWN:    { label: 'Not assessed', color: 'text-slate-400', glow: ''                    },
};

const THREAT_COLOR: Record<string, string> = {
  NONE:     'text-green-400',
  LOW:      'text-blue-400',
  MODERATE: 'text-yellow-400',
  HIGH:     'text-orange-400',
  CRITICAL: 'text-red-500',
};

const AROUSAL_COLOR: Record<string, string> = {
  DORMANT:     'text-slate-400',
  RESTING:     'text-blue-400',
  ALERT:       'text-yellow-400',
  HYPERACTIVE: 'text-red-400',
};

const SIGNAL_COLOR: Record<string, string> = {
  sensory:   'bg-blue-500/20 text-blue-300 border-blue-500/30',
  motor:     'bg-green-500/20 text-green-300 border-green-500/30',
  reflex:    'bg-red-500/20 text-red-300 border-red-500/30',
  cognitive: 'bg-purple-500/20 text-purple-300 border-purple-500/30',
};

function HealthBar({ value, className = '' }: { value: number; className?: string }) {
  const pct = Math.round(value * 100);
  const color = value >= 0.8 ? 'bg-green-400' : value >= 0.5 ? 'bg-blue-400' : value >= 0.2 ? 'bg-yellow-400' : 'bg-red-500';
  return (
    <div className={`h-2 rounded-full bg-white/10 overflow-hidden ${className}`}>
      <motion.div
        className={`h-full rounded-full ${color}`}
        initial={{ width: 0 }}
        animate={{ width: `${pct}%` }}
        transition={{ duration: 0.6, ease: 'easeOut' }}
      />
    </div>
  );
}

function SystemCard({
  icon: Icon, title, children, accent = 'border-white/10'
}: {
  icon: LucideIcon;
  title: string;
  children: React.ReactNode;
  accent?: string;
}) {
  return (
    <div className={`bg-white/5 border ${accent} rounded-xl p-4 flex flex-col gap-3`}>
      <div className="flex items-center gap-2 text-sm font-semibold text-white/70 uppercase tracking-wider">
        <Icon size={14} className="opacity-60" />
        {title}
      </div>
      {children}
    </div>
  );
}

// ── Main component ────────────────────────────────────────────────────────────

export const OrganismDashboard: React.FC = () => {
  const [status, setStatus] = useState<OrganismStatus | null>(null);
  const [signals, setSignals] = useState<SignalFeed | null>(null);
  const [loading, setLoading] = useState(true);
  const [homeostasisLoading, setHomeostasisLoading] = useState(false);
  const [homeostasisResult, setHomeostasisResult] = useState<string | null>(null);
  const [lastUpdated, setLastUpdated] = useState<string>('');
  const [cognition, setCognition] = useState<any>(null);   // §8→§6: how the organism governs the AI fabric
  //  W2407 first-impression pass (2026-12-05; the page audit's B8) - A REFUSAL IS NOT A SERVER STARTING UP. The status
  //  route answers 403 to any account that is not an administrator; the page said "backend may be starting up", the
  //  wrong reason, and asked again every ten seconds. A 403 now says the page is the administrator's, with the
  //  server's own reason, and the page stops asking
  const [refused, setRefused] = useState('');
  const refusedRef = useRef(false);

  const loadAll = useCallback(() => {
    if (refusedRef.current) return;
    Promise.all([
      axios.get<OrganismStatus>('/api/v1/organism/status', { validateStatus: () => true }),
      axios.get<SignalFeed>('/api/v1/organism/signals?n=30', { validateStatus: () => true }),
      axios.get('/api/v1/native-ai/homeostasis', { validateStatus: () => true }),
    ]).then(([statusRes, sigRes, cogRes]) => {
      if (statusRes.status === 403) {
        refusedRef.current = true;
        setRefused(bodyDetail(statusRes.data, 'no reason given'));
      }
      if (statusRes.status === 200 && statusRes.data) setStatus(statusRes.data);
      if (sigRes.status === 200 && sigRes.data) setSignals(sigRes.data);
      if (cogRes.status === 200 && cogRes.data?.organism) setCognition(cogRes.data);
      setLastUpdated(new Date().toLocaleTimeString());
      setLoading(false);
    }).catch(() => setLoading(false));
  }, []);

  useEffect(() => {
    loadAll();
    const t = setInterval(loadAll, 10000);
    return () => clearInterval(t);
  }, [loadAll]);

  const triggerHomeostasis = async () => {
    setHomeostasisLoading(true);
    setHomeostasisResult(null);
    try {
      const res = await axios.post('/api/v1/organism/homeostasis', { reason: 'manual_dashboard' });
      const d = res.data;
      // W495 (FU-129, S8.6) — this counted every entry in adjustments_made and called them all
      // "adjustments made". Two of the four actions the endpoint can append (elevated_monitoring,
      // defer_non_urgent) are recorded and read by NOTHING, so nothing was monitored or deferred. The
      // two kinds are counted apart, and the AI text is labelled with what served it.
      const eff = d.adjustments_effective_count ?? 0;
      const obs = d.observations_only_count ?? 0;
      const served = d.ai_recommendation_served_by;
      setHomeostasisResult(
        `Homeostasis ran. ${eff} change${eff !== 1 ? 's' : ''} made`
        + (obs > 0 ? `, ${obs} observation${obs !== 1 ? 's' : ''} recorded that nothing acts on` : '')
        + `. Mode: ${d.organism_mode}.`
        + (d.adjustments_basis ? `\n${d.adjustments_basis}` : '')
        + (d.ai_recommendation
            ? `\n\n[${served ? `served by ${served}${d.ai_recommendation_is_external ? ' (external)' : ''}`
                             : 'provenance not recorded'}]\n${d.ai_recommendation}`
            : '')
      );
    } catch {
      setHomeostasisResult('Homeostasis call failed — check organism status.');
    } finally {
      setHomeostasisLoading(false);
      loadAll();
    }
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center h-64 text-white/40">
        <Loader2 size={28} className="animate-spin mr-3" />
        <span className="font-mono text-sm tracking-widest uppercase">Connecting to IDBO Organism...</span>
      </div>
    );
  }

  if (!status && refused) {
    return (
      <div className="p-8 space-y-2" data-testid="organism-administrators">
        <p className="text-sm font-black text-white uppercase tracking-tight">The organism's status is the administrator's page</p>
        <p className="text-xs text-slate-400 font-bold leading-relaxed">
          Only an administrator's account reads it, so nothing of it is shown here (the server answered: {refused}).
        </p>
      </div>
    );
  }

  if (!status) {
    return (
      <div className="p-8 text-red-400 font-mono">
        Organism status unavailable — backend may be starting up.
      </div>
    );
  }

  // W494 — an unrecognised mode fell back to NOMINAL, so a state this page could not read printed
  // as healthy. An unknown mode is shown as unknown.
  const mode = MODE_META[status.mode] ?? MODE_META.UNKNOWN;
  const { systems, operations, recommended } = status;

  return (
    <div className="p-6 space-y-6 max-w-7xl mx-auto">

      {/* ── Header ─────────────────────────────────────────────────────── */}
      <div className="flex items-start justify-between">
        <div>
          <h1 className="text-2xl font-black text-white tracking-tight flex items-center gap-3">
            <Wifi size={22} className="text-green-400 animate-pulse" />
            IDBO Organism
          </h1>
          <p className="text-sm text-white/40 mt-1 font-mono">
            {status.organism} v{status.version} &nbsp;·&nbsp; Updated {lastUpdated}
          </p>
        </div>
        <div className="flex items-center gap-3">
          <button
            onClick={loadAll}
            className="p-2 rounded-lg bg-white/5 hover:bg-white/10 text-white/50 hover:text-white/80 transition-colors"
            title="Refresh"
          >
            <RefreshCw size={15} />
          </button>
          <button
            onClick={triggerHomeostasis}
            disabled={homeostasisLoading}
            className="flex items-center gap-2 px-4 py-2 rounded-lg bg-purple-600/30 hover:bg-purple-600/50 text-purple-300 border border-purple-500/30 text-sm font-semibold transition-all disabled:opacity-50"
          >
            {homeostasisLoading ? <Loader2 size={14} className="animate-spin" /> : <Play size={14} />}
            Trigger Homeostasis
          </button>
        </div>
      </div>

      {/* ── §8 → §6 — the organism governs the native AI fabric's cognition ── */}
      {cognition?.organism && (
        <div className="bg-violet-500/5 border border-violet-500/25 rounded-2xl p-4">
          <div className="flex items-center justify-between mb-2">
            <span className="text-xs font-black uppercase tracking-widest text-violet-300 flex items-center gap-2">
              <Cpu size={14} /> Cognition control · native AI fabric (§6)
            </span>
            <span className={`text-[10px] font-black uppercase px-2 py-1 rounded ${
              cognition.posture === 'full' ? 'bg-green-500/20 text-green-400'
              : cognition.posture === 'reduced' ? 'bg-amber-500/20 text-amber-400'
              : 'bg-red-500/20 text-red-400'}`}>{cognition.posture}</span>
          </div>
          <p className="text-[11px] text-white/45 leading-relaxed">
            {/* W633 (FU-570) — said from the model's own flags: on the current model ATP cannot fall */}
            The organism is governing how much AI cognition the swarm admits. {cognition.organism?.atp_can_fall === false
              ? 'ATP here is a SIMULATION that cannot fall (production always exceeds consumption), so it does not limit runs.'
              : 'Each run expends simulated ATP.'} Max parallel agents now: <span className="text-violet-300 font-bold">{cognition.max_parallel}</span>
            {/* W756 (FU-1114) */}{cognition.work_budget?.holds && <span data-testid="organism-work-budget-reason"> — held at 1 by the work budget: {cognition.work_budget.basis}</span>}
            {cognition.organism.should_throttle && <span className="text-amber-400"> · throttling</span>}.
          </p>
        </div>
      )}

      {/* ── Composite Health Banner ─────────────────────────────────────── */}
      <motion.div
        initial={{ opacity: 0, y: -10 }}
        animate={{ opacity: 1, y: 0 }}
        className={`bg-white/5 border border-white/10 rounded-2xl p-5 shadow-lg ${mode.glow}`}
      >
        <div className="flex items-center justify-between mb-3">
          <div className="flex items-center gap-3">
            <span className={`text-lg font-black uppercase tracking-widest ${mode.color}`}>
              {mode.label}
            </span>
            <span className="text-white/30 text-sm">|</span>
            <span className="text-white/60 text-sm font-mono">
              {systems.circadian.cycle.replace('_', ' ')}
              {systems.circadian.is_peak_focus && (
                <span className="ml-2 text-green-400 text-xs">PEAK FOCUS</span>
              )}
            </span>
          </div>
          {/* W494 (FU-110) — the headline was the BLENDED figure, of which 60% is not measured when
              no circuit is tracked: a self-healing term defaulted to 1.0 and a simulated metabolic
              term. The measured figure is the headline now, and the blend is stated beside it. */}
          <span className="text-3xl font-black text-white" data-testid="composite-health-headline">
            {/* W494 (refutation) - the else-arm fell back to the BLEND, which on the organism's error
                path is the constant 0.9 with no term measured: the headline then read 90% under the
                label "measured". Nothing measured is its own state. */}
            {typeof status.composite_health_measured_only === 'number'
              ? <>{Math.round(status.composite_health_measured_only * 100)}<span className="text-sm font-normal text-white/40">%</span></>
              : <span className="text-base font-bold text-slate-400">not measured</span>}
            <span className="block text-[9px] font-bold text-white/40 tracking-normal text-right"
                  title={status.composite_health_basis}>
              {typeof status.composite_health_measured_only === 'number'
                ? `measured · blended ${Math.round(status.composite_health * 100)}%`
                : 'blended'}
            </span>
          </span>
        </div>
        <HealthBar value={typeof status.composite_health_measured_only === 'number'
                     ? status.composite_health_measured_only : 0} />
        {status.mode_basis && (
          <p className="text-[10px] text-slate-400 mt-1" data-testid="mode-basis">{status.mode_basis}</p>
        )}
        {/* W491 (refutation) - this rendered only while the two numbers DIFFERED. The metabolic term is
            an ATP simulator that climbs monotonically to its cap, so on any server polled for ~20s the
            blend equals the measured-only value and the caveat vanished at exactly 100% - the case where
            the simulated term is doing the most work. Driven by which terms are MEASURED instead. */}
        {(() => {
          const terms = (status.composite_health_terms || {}) as Record<string, { weight?: number; measured?: boolean; basis?: string }>;
          const unmeasured = Object.entries(terms).filter(([, t]) => t && t.measured === false);
          if (!unmeasured.length) return null;
          const share = unmeasured.reduce((a, [, t]) => a + (Number(t.weight) || 0), 0);
          return (
            <p className="text-[10px] text-amber-400/80 font-bold mt-1" data-testid="composite-health-basis"
               title={unmeasured.map(([k, t]) => `${k}: ${t.basis || 'not measured'}`).join(' | ')}>
              {/* W494 — the headline above is now the MEASURED figure, so this names the BLEND it is
                  shown beside rather than describing the displayed number as part-unmeasured. */}
              The blended composite is {Math.round(status.composite_health * 100)}%, of which
              {' '}{Math.round(share * 100)}% is not measured
              ({unmeasured.map(([k]) => k.replace(/_/g, ' ')).join(', ')}).
            </p>
          );
        })()}
        <p className="text-xs text-white/40 mt-2 font-mono">{status.health_summary}</p>

        {/* Recommended behaviour chips */}
        <div className="flex gap-2 mt-3 flex-wrap">
          <span className={`px-2 py-0.5 rounded text-xs font-mono border ${recommended.should_throttle ? 'bg-red-500/15 text-red-300 border-red-500/30' : 'bg-green-500/15 text-green-300 border-green-500/30'}`}>
            {recommended.should_throttle ? 'THROTTLE' : 'FULL THROUGHPUT'}
          </span>
          <span className="px-2 py-0.5 rounded text-xs font-mono bg-white/5 text-white/50 border border-white/10">
            {recommended.max_parallel_agents} parallel agents
          </span>
          <span className="px-2 py-0.5 rounded text-xs font-mono bg-white/5 text-white/50 border border-white/10">
            temp: {recommended.temperature}
          </span>
          <span className="px-2 py-0.5 rounded text-xs font-mono bg-white/5 text-white/50 border border-white/10">
            {systems.reconfiguration.preferred_provider} provider{systems.reconfiguration.preferred_provider_wired === false ? ' · stored only' : ''}
          </span>
          <span className="px-2 py-0.5 rounded text-xs font-mono bg-white/5 text-white/50 border border-white/10">
            {systems.reconfiguration.rpm_limit} RPM
          </span>
        </div>
      </motion.div>

      {/* ── Homeostasis result ──────────────────────────────────────────── */}
      <AnimatePresence>
        {homeostasisResult && (
          <motion.div
            initial={{ opacity: 0, height: 0 }}
            animate={{ opacity: 1, height: 'auto' }}
            exit={{ opacity: 0, height: 0 }}
            className="bg-purple-900/20 border border-purple-500/30 rounded-xl p-4 text-sm text-purple-200 font-mono whitespace-pre-wrap"
          >
            {homeostasisResult}
          </motion.div>
        )}
      </AnimatePresence>

      {/* ── Biomimetic Systems Grid ─────────────────────────────────────── */}
      <div>
        <h2 className="text-xs uppercase tracking-widest text-white/30 font-semibold mb-3">Biomimetic Systems</h2>
        <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">

          {/* Immune */}
          <SystemCard icon={Shield} title="Immune" accent={systems.immune.health < 0.5 ? 'border-red-500/30' : 'border-white/10'}>
            {/* W658 - with no call observed the figure is the absence of failures, not a reading: say so, draw no bar */}
            <div data-testid="dash-immune-reading" className="text-2xl font-black text-white" title={systems.immune.observed_basis ?? undefined}>{immuneReading(systems.immune)}</div>
            {systems.immune.observations_in_window !== 0 && <HealthBar value={systems.immune.health} />}
            <div className="flex justify-between text-xs text-white/40 font-mono">
              <span className={THREAT_COLOR[systems.immune.threat_level] ?? 'text-white/40'}>
                {systems.immune.threat_level}
              </span>
              <span>{systems.immune.errors_in_window} errors</span>
              {(systems.immune.review_flags_in_window ?? 0) > 0 && (
                <span data-testid="dash-immune-review-flags" className="text-amber-400">{systems.immune.review_flags_in_window} review flag(s)</span>
              )}
            </div>
          </SystemCard>

          {/* Nervous */}
          <SystemCard icon={Brain} title="Nervous" accent="border-white/10">
            <div className="flex items-end gap-1">
              <span className="text-2xl font-black text-white">{systems.nervous.signals_last_60s}</span>
              <span className="text-xs text-white/40 mb-1">signals/60s</span>
            </div>
            <div className="text-xs font-mono space-y-0.5">
              <div className={`${AROUSAL_COLOR[systems.nervous.arousal_state] ?? 'text-white/50'} font-semibold`}>
                {systems.nervous.arousal_state}
              </div>
              <div className="text-white/30">{systems.nervous.signal_rate_per_second.toFixed(2)} sig/s</div>
              <div className="text-white/30">{systems.nervous.reflex_arcs} reflex arcs</div>
            </div>
          </SystemCard>

          {/* Self-Healing */}
          <SystemCard icon={Heart} title="Self-Healing" accent={systems.self_healing.open_circuits > 0 ? 'border-yellow-500/30' : 'border-white/10'}>
            {systems.self_healing.overall_health === null ? (
              <div className="text-lg font-black text-white/40">no data yet</div>
            ) : (<>
              <div className="text-2xl font-black text-white">{Math.round(systems.self_healing.overall_health * 100)}%</div>
              <HealthBar value={systems.self_healing.overall_health} />
            </>)}
            <div className="text-xs font-mono text-white/40">
              {systems.self_healing.open_circuits === 0
                ? <span className="text-green-400">All circuits closed</span>
                : <span className="text-yellow-400">{systems.self_healing.open_circuits} circuit{systems.self_healing.open_circuits !== 1 ? 's' : ''} open</span>
              }
            </div>
          </SystemCard>

          {/* Metabolic */}
          <SystemCard icon={Zap} title="Metabolic" accent="border-white/10">
            {/* W902 (FU-1112, S18.1) - the figure is derived from the work budget, with its basis */}
            <div className="flex items-end gap-1">
              <span className="text-2xl font-black text-white" data-testid="organism-work-budget-left">
                {systems.metabolic.energy_ratio != null ? `${Math.round(systems.metabolic.energy_ratio * 100)}%` : '—'}
              </span>
            </div>
            <HealthBar value={systems.metabolic.energy_ratio ?? 0} />
            <div className="text-xs font-mono text-white/30" title={systems.metabolic.energy_basis}>
              work budget left · {systems.metabolic.energy_acts ? 'the energy thresholds read it' : 'read by nothing while the budget is switched off'}
            </div>
            {/* W1765 (S18.1, ruled 2026-11-22) - whose figure it is, in the server's words */}
            {systems.metabolic.energy_scope_said && <div className="text-xs font-mono text-white/40" data-testid="organism-energy-scope">{systems.metabolic.energy_scope_said}</div>}
            {/* S18.1 / S18.6 (W743) - the budget that CAN run down, in seconds, each busy entity's own share of it
                and the carrying capacity derived from them: every figure with its basis, in text */}
            {systems.work_budget && (systems.work_budget.unavailable
              ? <div className="text-[10px] font-mono text-amber-400/80">Work budget unreadable: {systems.work_budget.unavailable}</div>
              : <div className="mt-2 space-y-1 text-[10px] font-mono text-white/50" data-testid="organism-work-budget">
                  <div>Work budget: {systems.work_budget.seconds_spent}s of {systems.work_budget.capacity_seconds}s this window — {systems.work_budget.gate_basis}. {systems.work_budget.spend_basis}</div>
                  {systems.work_budget.fraction_basis && <div data-testid="organism-work-budget-fraction">{systems.work_budget.fraction_basis}</div>}
                  <div data-testid="organism-carrying-capacity">
                    Carrying capacity: {systems.work_budget.carrying_capacity?.entities != null ? `${systems.work_budget.carrying_capacity?.entities} entities` : 'unmeasured'} — {systems.work_budget.carrying_capacity?.basis}
                  </div>
                  {(systems.work_budget.by_entity ?? []).length > 0 && (
                    <div data-testid="organism-entities-measured">The busiest {systems.work_budget.by_entity?.length} of {systems.work_budget.entities?.entities_measured} entities measured this window. {systems.work_budget.entities?.basis}</div>
                  )}
                  {(systems.work_budget.by_entity ?? []).map(e => {
                    const own = e.levels[e.levels.length - 1];
                    return (
                      <div key={`${e.owner_id}/${e.vsb_id}`} data-testid="organism-entity-budget">
                        {e.vsb_id}: {own.seconds_spent}s of its derived {own.capacity_seconds}s; least headroom on its chain {e.least_headroom_seconds}s (bound by {e.bound_by.join(', ')})
                      </div>
                    );
                  })}
                </div>)}
          </SystemCard>

          {/* Circadian */}
          <SystemCard icon={Clock} title="Circadian" accent="border-white/10">
            <div className="text-sm font-black text-white">{systems.circadian.cycle.replace(/_/g, ' ')}</div>
            <div className={`text-xs font-mono ${systems.circadian.is_peak_focus ? 'text-green-400' : 'text-white/40'}`}>
              {systems.circadian.is_peak_focus ? 'Peak focus window' : 'Off-peak window'}
            </div>
          </SystemCard>

          {/* Genome */}
          <SystemCard icon={Dna} title="Genome" accent="border-white/10">
            {/* W495 (FU-129, S8.2) - this printed the number of JSON files in genomes/ under a label
                claiming they were all ENCODED, while every stored genome carries encoded:false: the
                deterministic floor cannot declare traits, and each record says its vector is not an
                analysis of the entity. The count is labelled "stored" and the encoded number is stated
                separately. (The old label is not quoted here - a guard forbids that phrase in this file.) */}
            <div className="text-2xl font-black text-white" data-testid="genome-count">{systems.genome.total_genomes}</div>
            <div className="text-xs font-mono text-white/30">
              stored genomes
              {typeof systems.genome.encoded_genomes === 'number'
                ? ` · ${systems.genome.encoded_genomes} encoded` : ''}
            </div>
            {systems.genome.encoded_basis && systems.genome.encoded_genomes === 0 && systems.genome.total_genomes > 0 && (
              <div className="text-[9px] text-amber-400/80 mt-1 leading-relaxed" data-testid="genome-encoded-basis">
                {systems.genome.encoded_basis}
              </div>
            )}
          </SystemCard>

          {/* Reconfiguration */}
          <SystemCard icon={Settings} title="Reconfig" accent="border-white/10">
            <div className="text-xs font-mono space-y-1">
              <div className="flex justify-between">
                <span className="text-white/40">Features active</span>
                <span className="text-white">{systems.reconfiguration.features_active}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-white/40">Domains on</span>
                <span className="text-white">{systems.reconfiguration.domains_enabled}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-white/40">RPM limit</span>
                <span className="text-white">{systems.reconfiguration.rpm_limit}</span>
              </div>
              {systems.reconfiguration.wiring_basis && (
                <p data-testid="reconfig-wiring-basis" className="text-[10px] text-amber-300/80 leading-snug pt-1">
                  {systems.reconfiguration.wiring_basis}
                </p>
              )}
            </div>
          </SystemCard>

          {/* Nervous signal types */}
          <SystemCard icon={Activity} title="Signal Types" accent="border-white/10">
            {Object.entries(systems.nervous.by_type).length > 0 ? (
              <div className="text-xs font-mono space-y-1">
                {Object.entries(systems.nervous.by_type).map(([type, count]) => (
                  <div key={type} className="flex justify-between">
                    <span className={SIGNAL_COLOR[type]?.split(' ')[1] ?? 'text-white/40'}>{type}</span>
                    <span className="text-white">{count as number}</span>
                  </div>
                ))}
              </div>
            ) : (
              <div className="text-xs text-white/30 font-mono">No signals yet</div>
            )}
          </SystemCard>

        </div>
      </div>

      {/* ── Operations: Lifecycle + VSB + CCA ──────────────────────────── */}
      <div>
        <h2 className="text-xs uppercase tracking-widest text-white/30 font-semibold mb-3">Operations</h2>
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-3">

          {/* Lifecycle pipeline */}
          <div className="bg-white/5 border border-white/10 rounded-xl p-4">
            <div className="flex items-center gap-2 text-xs font-semibold text-white/60 uppercase tracking-wider mb-4">
              <TrendingUp size={13} className="opacity-60" />
              Concept → Commercialise
            </div>
            <div className="flex items-center gap-1 mb-3">
              {(['concept', 'prototype', 'commercialise'] as const).map((stage, i) => {
                const count = operations.lifecycle.by_stage[stage] ?? 0;
                return (
                  <React.Fragment key={stage}>
                    {i > 0 && <ChevronRight size={12} className="text-white/20 flex-shrink-0" />}
                    <div className={`flex-1 text-center p-2 rounded-lg ${count > 0 ? 'bg-blue-500/20 border border-blue-500/30' : 'bg-white/3 border border-white/5'}`}>
                      <div className="text-lg font-black text-white">{count}</div>
                      <div className="text-xs text-white/40 capitalize">{stage}</div>
                    </div>
                  </React.Fragment>
                );
              })}
            </div>
            <div className="flex justify-between text-xs font-mono text-white/40">
              <span>{operations.lifecycle.total_projects} total</span>
              <span className={`${operations.lifecycle.pipeline_health === 'FLOURISHING' ? 'text-green-400' : 'text-white/40'}`}>
                {operations.lifecycle.pipeline_health}
              </span>
              <span>{Math.round(operations.lifecycle.commercialisation_rate * 100)}% commercial</span>
            </div>
          </div>

          {/* VSB entities */}
          <div className="bg-white/5 border border-white/10 rounded-xl p-4">
            <div className="flex items-center gap-2 text-xs font-semibold text-white/60 uppercase tracking-wider mb-4">
              <Building2 size={13} className="opacity-60" />
              VSB Entities
            </div>
            <div className="flex gap-4 mb-3">
              <div className="text-center">
                <div className="text-3xl font-black text-white">{operations.vsb.total}</div>
                <div className="text-xs text-white/40">total</div>
              </div>
              <div className="text-center">
                <div className="text-3xl font-black text-green-400">{operations.vsb.operational}</div>
                <div className="text-xs text-white/40">operational</div>
              </div>
            </div>
            {operations.vsb.domains.length > 0 && (
              <div className="flex flex-wrap gap-1">
                {operations.vsb.domains.slice(0, 6).map(d => (
                  <span key={d} className="px-2 py-0.5 rounded text-xs bg-blue-500/15 text-blue-300 border border-blue-500/20 font-mono">
                    {d}
                  </span>
                ))}
              </div>
            )}
          </div>

          {/* Change Control Agency */}
          <div className="bg-white/5 border border-white/10 rounded-xl p-4">
            <div className="flex items-center gap-2 text-xs font-semibold text-white/60 uppercase tracking-wider mb-4">
              <GitMerge size={13} className="opacity-60" />
              Change Control Agency
            </div>
            <div className="grid grid-cols-4 gap-2 text-center">
              {[
                { label: 'Pending',     count: operations.change_control.pending,     color: 'text-yellow-400' },
                { label: 'Awaiting Board', count: operations.change_control.awaiting_board_ratification ?? 0, color: 'text-orange-300' },
                { label: 'Approved',    count: operations.change_control.approved,    color: 'text-green-400'  },
                { label: 'Implemented', count: operations.change_control.implemented, color: 'text-blue-400'   },
              ].map(({ label, count, color }) => (
                <div key={label} className="bg-white/5 rounded-lg p-2">
                  <div className={`text-2xl font-black ${color}`}>{count}</div>
                  <div className="text-xs text-white/40">{label}</div>
                </div>
              ))}
            </div>
            {operations.change_control.pending > 0 && (
              <div className="mt-3 flex items-center gap-2 text-xs text-yellow-300 font-mono bg-yellow-500/10 border border-yellow-500/20 rounded-lg p-2">
                <AlertTriangle size={12} />
                {operations.change_control.pending} change{operations.change_control.pending !== 1 ? 's' : ''} awaiting review
              </div>
            )}
            {(operations.change_control.awaiting_board_ratification ?? 0) > 0 && (
              <a href="/ceo?tab=board" data-testid="organism-awaiting-ratification"
                 className="mt-2 flex items-center gap-2 text-xs text-orange-300 font-mono bg-orange-500/10 border border-orange-500/20 rounded-lg p-2">
                <AlertTriangle size={12} />
                {operations.change_control.awaiting_board_ratification} approved by review — awaiting Board ratification
              </a>
            )}
          </div>

        </div>
      </div>

      {/* ── Signal Feed ────────────────────────────────────────────────── */}
      {signals && signals.signals.length > 0 && (
        <div>
          <div className="flex items-center justify-between mb-3">
            <h2 className="text-xs uppercase tracking-widest text-white/30 font-semibold flex items-center gap-2">
              <Radio size={12} className="opacity-60 animate-pulse" />
              Nervous System Signal Feed
            </h2>
            <span className={`text-xs font-mono ${AROUSAL_COLOR[signals.arousal_state] ?? 'text-white/40'}`}>
              {signals.arousal_state} &middot; {signals.signal_rate_per_second.toFixed(2)} sig/s
            </span>
          </div>
          {/* W491 (refutation) - this feed is a page, not the trail: it fetches 30 and shows 25, and the
              nervous system's own lifetime total is already on the status payload this page reads. */}
          <p className="text-[10px] text-white/35 font-bold mb-2" data-testid="signal-feed-scope">
            latest {Math.min(25, signals.signals.length)} of {signals.signals.length} fetched
            {systems?.nervous?.total_signals
              ? ` · ${Object.values(systems.nervous.total_signals).reduce((a, b) => a + (Number(b) || 0), 0)} signals since start`
              : ''} · not the whole trail
          </p>
          <div className="bg-white/3 border border-white/8 rounded-xl p-3 max-h-52 overflow-y-auto space-y-1">
            {/* W491 (refutation) - the feed fetches 30 and renders 25; the caption below says so */}
            {signals.signals.slice(0, 25).map((sig, i) => (
              <motion.div
                key={i}
                initial={{ opacity: 0, x: -8 }}
                animate={{ opacity: 1, x: 0 }}
                transition={{ delay: i * 0.02 }}
                className="flex items-center gap-2 text-xs font-mono"
              >
                <span className={`px-1.5 py-0.5 rounded border text-[10px] uppercase ${SIGNAL_COLOR[sig.signal_type] ?? 'bg-white/5 text-white/40 border-white/10'}`}>
                  {sig.signal_type}
                </span>
                <span className="text-white/30 text-[10px] flex-shrink-0">{sig.age_seconds}s ago</span>
                <span className="text-white/30 flex-shrink-0 w-32 truncate">{sig.source}</span>
                <span className="text-white/50 flex-1 truncate">{sig.payload}</span>
                <span className="text-white/20 flex-shrink-0">
                  {(sig.intensity * 100).toFixed(0)}%
                </span>
              </motion.div>
            ))}
          </div>
        </div>
      )}

    </div>
  );
};

export default OrganismDashboard;
