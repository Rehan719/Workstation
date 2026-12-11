import React, { useEffect, useState } from 'react';
import axios from 'axios';
import { immuneReading, bodyDetail } from '../../lib/api';
import { motion } from 'framer-motion';
import { Activity, Brain, Zap, Heart, Wind, Shield, Cpu, FlaskConical, Radio } from 'lucide-react';

interface Biometrics {
  circadian:      { cycle: string };
  cardiovascular: { resource_flow: number; peristaltic_delay: number };
  cognition:      { state: string; primary_drive: string; basis?: string };
  immune:         { health: number; observations_in_window?: number | null; observed_basis?: string | null; threat_level: string; error_rate: number };
  metabolic:      { efficiency: number; energy_ratio?: number | null; energy_basis?: string; energy_scope_said?: string | null; total_projects: number };
  nervous:        { arousal_state: string; signal_rate: number };
  communication:  { neurotransmitter: string; is_active: boolean; basis?: string };
}

// W406 — a SEED object used to live here with immune.health 0.98, metabolic.efficiency 0.92,
// atp_ratio 0.88 and resource_flow 75. It was the INITIAL state, and the loader only replaced it
// on a 200 (the catch did nothing), so a backend that was down or erroring left those figures on
// screen indefinitely — the page reported 98% immune health for a system that was not reporting at
// all. A fabrication that appears exactly when the real data is missing is the worst kind: it is
// most convincing precisely when it is least true.

export const Introspection: React.FC = () => {
  const [bio, setBio] = useState<Biometrics | null>(null);
  const [bioError, setBioError] = useState("");
  const [everRead, setEverRead] = useState(false);   // W994 - a reading has been shown before

  useEffect(() => {
    const load = () => {
      axios.get<Biometrics>('/api/v1/biometrics/status', { validateStatus: () => true })
        .then(res => {
          if (res.status === 200 && res.data) { setBio(res.data); setBioError(""); setEverRead(true); }
          else {
            //  W994 (FU-399 part 26) - the server's reason beside its status; it said the status alone
            const d = bodyDetail(res.data, '');   // W1013 - a field check by its field (it said JSON)
            setBio(null);
            setBioError(`The organism is not reporting (HTTP ${res.status}${d ? `: ${d}` : ''}).`);
          }
        })
        .catch(() => { setBio(null); setBioError("The organism is not reporting — it could not be reached."); });
    };
    load();
    const t = setInterval(load, 10000);
    return () => clearInterval(t);
  }, []);

  // W406 — these were levels invented from a string equality:
  //     oxytocin: neurotransmitter === "Oxytocin" ? 0.85 : 0.5   (and the same for the other two)
  // Nothing measures a neurotransmitter level. The backend reports WHICH signalling mode is active
  // and whether it is active at all; that is the real fact, so that is what is shown. A bar at 85%
  // implies a measurement that does not exist.
  if (bioError) {
    return (
      <div role="alert" className="p-8 text-vital font-bold">
        {/* W994 - a failed poll after a reading said none was received */}
        {bioError} {everRead
          ? 'The last reading is not shown, because it may no longer be current.'
          : 'No vitals are shown, because none were received.'}
      </div>
    );
  }
  if (!bio) {
    return <div className="p-8 text-aura animate-pulse font-black uppercase tracking-widest">Reading organism vitals…</div>;
  }
  const activeSignal = bio.communication.neurotransmitter;
  // W574 (M1 R4.0) — THIS IS THE IMMUNE SUBSYSTEM'S HEALTH, RENAMED. The immune figure was aliased
  // to `system_health` and printed at 6xl as "System Health", which is a claim about the whole
  // platform that nothing here computes — the organism reports its own composite separately. The
  // alias is gone, so the number is read under the name of the thing that produced it.
  const immuneHealth = bio.immune.health;

  return (
    <motion.div
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      className="space-y-12 animate-in fade-in duration-1000"
    >
      <header>
        <h1 className="text-6xl font-black mb-3 tracking-tighter neon-text uppercase">Self Vision</h1>
        <p className="text-slate-500 font-bold text-lg max-w-2xl leading-relaxed">
          Real-time introspection of the Workstation's <span className="text-aura">biochemical resonance</span> and homeostatic state.
        </p>
      </header>

      <div className="grid grid-cols-1 md:grid-cols-3 gap-8">
        <div className="col-span-full rounded-2xl border border-slate-800 bg-slate-950 p-5">
          <p className="text-[9px] font-black uppercase tracking-widest text-slate-500 mb-1">Signalling</p>
          <p className="text-lg font-black text-white">
            {activeSignal}{bio.communication.is_active ? "" : " · idle"}
          </p>
          <p className="text-[10px] text-slate-500 font-semibold mt-1">
            <span data-testid="signalling-basis">{bio.communication.basis || 'What this name stands for could not be read.'}</span> Levels
            are not measured, so none are shown.
          </p>
        </div>
      </div>

      <div className="grid grid-cols-1 @[440px]:grid-cols-2 gap-12">
        <div className="glass-card p-12 flex flex-col justify-center items-center h-[400px] relative overflow-hidden group">
          <motion.div
             animate={{ scale: [1, 1.1, 1], rotate: 360 }}
             transition={{ duration: 20, repeat: Infinity, ease: "linear" }}
             className="absolute inset-0 opacity-10 bg-aura-glow"
          ></motion.div>
          <Activity size={80} className="text-vital mb-8 animate-pulse z-10" />
          <h3 className="text-4xl font-black z-10">Immune Health</h3>
          <p className="text-6xl font-black neon-text mt-2 z-10" data-testid="introspection-immune-health" title={bio.immune.observed_basis ?? undefined}>{bio.immune.observations_in_window === 0 ? immuneReading(bio.immune) : `${(immuneHealth * 100).toFixed(2)}%`}</p>
          <p className="text-slate-500 mt-3 text-[10px] z-10 max-w-sm text-center leading-relaxed">
            The immune subsystem reporting on itself — not a whole-system figure. Nothing on this page
            measures the platform overall.
          </p>
          {/* W574 (M1 R4.0) — a hardcoded architecture version was printed here as though it were a
              live fact. No such version exists anywhere in the repository: the only Apotheosis
              strings are legacy comments naming far earlier ones, and the organism reports 1.0.0.
              A fabricated version, on the page whose entire subject is the platform telling the
              truth about itself. The exact string is in W574's commit message, not here. */}
        </div>

        <div className="glass-card p-12 h-[400px] flex flex-col justify-between">
          <h3 className="text-2xl font-black flex items-center gap-3">
            <Brain size={24} className="text-aura" />
            Live Biometrics
          </h3>
          <div className="space-y-6">
             {/* W574 (M1 R4.0) — the ATP ratio was shown among the live vitals. The payload that
                 carries it says in its own basis that it is simulated, is not measured and cannot
                 fall, and is "not a live vital". Labelled as the simulation it is. */}
             {/* W994 (FU-399 part 26) - labelled the work budget left, this bar drew `efficiency`, the mean of the
                 budget and the stages' efficiency (95% where the budget was 90%). It draws the budget, and no
                 figure when the budget is not known. */}
             <LoadVisual label="Work budget left" value={bio.metabolic.energy_ratio != null ? Math.round(bio.metabolic.energy_ratio * 100) : null} color="bg-aura" />
             {/* W1765 (S18.1, ruled 2026-11-22) - whose figure it is, in the server's words */}
             {bio.metabolic.energy_scope_said && <p className="text-[9px] text-slate-500" data-testid="introspection-energy-scope">{bio.metabolic.energy_scope_said}</p>}
             {/* W489 (sweep S11.14, C3) — this bar is 100 − host CPU%: a full bar means the HOST IS
                 IDLE, which read as a healthy platform. Labelled for what it measures. */}
             <LoadVisual label={`Host CPU headroom${(bio.cardiovascular as any).host_cpu_window_seconds != null ? ` (over ${(bio.cardiovascular as any).host_cpu_window_seconds} s)` : ''}`} value={Math.round(bio.cardiovascular.resource_flow)} color="bg-highlight" />
             {bio.immune.observations_in_window !== 0 && <LoadVisual label={`Immune Health`} value={Math.round(bio.immune.health * 100)} color="bg-vital" />}
          </div>
          <div className="grid grid-cols-2 gap-3 mt-4">
            {[
              { icon: Radio, label: 'Circadian', val: bio.circadian.cycle.replace('_', ' ') },
              { icon: Brain, label: 'Load state', val: bio.cognition.state },   /* W633 (FU-567): not a cognitive measure */
              { icon: Shield, label: 'Immune', val: bio.immune.threat_level },
              { icon: Cpu, label: 'Nervous', val: bio.nervous.arousal_state },
            ].map(({ icon: Icon, label, val }) => (
              <div key={label} className="flex items-center gap-2 bg-slate-900/40 rounded-xl px-3 py-2" data-testid="introspection-vital">
                <Icon size={12} className="text-slate-500 shrink-0" />
                <div>
                  <p className="text-[8px] font-black uppercase tracking-widest text-slate-600">{label}</p>
                  <p className="text-[10px] font-black text-white">{val}</p>
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>
    </motion.div>
  );
};

const RESONANCE_COLORS: Record<string, { border: string; bg: string; text: string; solid: string }> = {
  '#64ffda': { border: 'border-aura',      bg: 'bg-aura/10',      text: 'text-aura',      solid: 'bg-aura' },
  '#ffd740': { border: 'border-highlight', bg: 'bg-highlight/10', text: 'text-highlight', solid: 'bg-highlight' },
  '#ff5252': { border: 'border-vital',     bg: 'bg-vital/10',     text: 'text-vital',     solid: 'bg-vital' },
};

const ResonanceBall = ({ label, value, color, icon: Icon }: any) => {
  const c = RESONANCE_COLORS[color] ?? RESONANCE_COLORS['#64ffda'];
  return (
    <div className="glass-card p-10 flex flex-col items-center group cursor-pointer overflow-hidden relative">
       <motion.div
          animate={{ y: [0, -10, 0] }}
          transition={{ duration: 4, repeat: Infinity, ease: "easeInOut" }}
          className={`w-20 h-20 rounded-full border-2 flex items-center justify-center mb-6 shadow-2xl relative z-10 ${c.border} ${c.bg}`}
       >
          <Icon size={32} className={c.text} />
       </motion.div>
       <p className="text-[10px] font-black uppercase text-slate-500 tracking-[0.3em] mb-2 z-10">{label} Resonance</p>
       <div className={`text-5xl font-black z-10 ${c.text}`}>{(value * 100).toFixed(1)}%</div>
       <div className="absolute inset-x-0 bottom-0 h-1 bg-white/5 overflow-hidden">
          <motion.div
             initial={{ width: 0 }}
             animate={{ width: `${value * 100}%` }}
             transition={{ duration: 2, ease: "easeOut" }}
             className={`h-full ${c.solid}`}
          />
       </div>
    </div>
  );
};

const LoadVisual = ({ label, value, color }: any) => (
  <div data-testid="load-visual">
    <div className="flex justify-between text-[10px] font-black uppercase text-slate-500 tracking-widest mb-4">
      <span>{label}</span>
      <span className="text-white">{typeof value === 'number' ? `${value}%` : 'not measured'}</span>
    </div>
    <div className="h-2 w-full bg-white/5 rounded-full overflow-hidden shadow-inner">
      <motion.div
        initial={{ width: 0 }}
        animate={{ width: `${typeof value === 'number' ? value : 0}%` }}
        transition={{ duration: 1.5, ease: "circOut" }}
        className={`h-full ${color} shadow-[0_0_15px_rgba(100,255,218,0.3)]`}
      />
    </div>
  </div>
);
