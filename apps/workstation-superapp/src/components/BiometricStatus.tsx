/**
 * BiometricStatus — a unified ECG-style biomimetic status widget.
 *
 * Three dots correspond to three real biomimetic rhythms, each with a
 * naturally-derived colour and pulse frequency:
 *
 *   Dot 1 — Cardiovascular  (heartbeat, 60–90 BPM ≈ 0.7–1.0 s per cycle)
 *            W489: the reading is HOST CPU HEADROOM (100 − cpu%), so high means the host is idle.
 *            green = host has spare capacity (>80%), teal = host busy (40–80%), red = host saturated
 *            (<40%). It says nothing about whether the platform is doing any work.
 *
 *   Dot 2 — Cognition       (brainwave rhythm, spaced 300 ms after heartbeat)
 *            violet = FLOURISHING, blue = STABLE, amber = STRESSED
 *
 *   Dot 3 — Communication   (neurotransmitter signal, spaced 600 ms after heartbeat)
 *            cyan  = Dopamine (novelty / reward)
 *            green = Serotonin (stability / focus)
 *            pink  = Oxytocin  (W489: the backend's NOTHING-IS-HAPPENING branch — no open channel
 *                               and no running project. It is not connection, and not urgency.)
 *
 *   ECG icon — Activity (lucide) whose pulse speed mirrors the circadian phase:
 *            ACTIVE_FOCUS 0.8 s | ACTIVE_REST 2.5 s
 *            MAINTENANCE_FOCUS 1.2 s | MAINTENANCE_REST 4 s
 *
 * compact=true  → tight horizontal row of dots + icon (used when the fourth
 *                 column panel is collapsed to its button-rail width)
 * compact=false → badge row + system-state label below (used when expanded)
 */

import React from 'react';
import { Activity } from 'lucide-react';
import type {
  WorkstationBiometrics,
  CircadianCycle,
  CognitionState,
  NeurotransmitterState,
  SystemState,
} from '../hooks/useWorkstationBiometrics';
import { ASKED_ONCE } from '../hooks/useWorkstationBiometrics';   // W2708 review 1 - read once per session

interface BiometricStatusProps {
  biometrics: WorkstationBiometrics;
  compact?: boolean;
}

// ─── biomimetic mappings ──────────────────────────────────────────────────────

// Circadian cycle → ECG pulse duration (mirrors ultradian rhythm)
function ecgDuration(cycle: CircadianCycle): string {
  switch (cycle) {
    case 'ACTIVE_FOCUS':      return '[animation-duration:0.8s]';
    case 'ACTIVE_REST':       return '[animation-duration:2.5s]';
    case 'MAINTENANCE_FOCUS': return '[animation-duration:1.2s]';
    case 'MAINTENANCE_REST':  return '[animation-duration:4s]';
  }
}

// Cardiovascular resource flow → heartbeat dot colour.
// W329 — honest: without LIVE readings the dot is grey 'offline', never fabricated green health.
function cardioClass(flow: number, live: boolean = true): string {
  if (!live) return 'bg-slate-600';          // backend unreachable — unknown, not healthy
  // W489 — the labels named the wrong thing: 'healthy' was the host being IDLE and 'working' was the
  // host being busy. The colours are unchanged; what they mean is now stated correctly.
  if (flow > 80) return 'bg-emerald-500';   // host has spare capacity — green
  if (flow > 40) return 'bg-aura';           // host busy — teal
  return 'bg-vital';                          // host saturated — red
}

// Cardiovascular flow → heartbeat pulse speed (high flow = faster pump)
function cardioDuration(flow: number): string {
  if (flow > 80) return '[animation-duration:0.8s]';   // 75 BPM
  if (flow > 40) return '[animation-duration:1.0s]';   // ~60 BPM
  return '[animation-duration:0.5s]';                   // stressed, rapid
}

// Cognition motivational state → brainwave dot colour
function cognitionClass(state: CognitionState): string {
  switch (state) {
    case 'FLOURISHING': return 'bg-violet-500';
    case 'STABLE':      return 'bg-blue-400';
    case 'STRESSED':    return 'bg-amber-500';
  }
}

// Cognition state → brainwave rhythm (alpha ≈ 1.5 s, theta ≈ 0.5 s, beta ≈ 0.25 s)
function cognitionDuration(state: CognitionState): string {
  switch (state) {
    case 'FLOURISHING': return '[animation-duration:0.5s]';  // beta — high engagement
    case 'STABLE':      return '[animation-duration:1.5s]';  // alpha — calm focus
    case 'STRESSED':    return '[animation-duration:0.3s]';  // high-beta — anxious
  }
}

// Neurotransmitter → communication dot colour
function commClass(nt: NeurotransmitterState): string {
  switch (nt) {
    case 'Dopamine':  return 'bg-cyan-400';   // novelty / reward
    case 'Serotonin': return 'bg-green-400';  // stability / focus
    // W489 — Oxytocin is the backend's NOTHING-IS-HAPPENING branch (no open channel, no running
    // project), so calling it 'urgency' inverted it exactly as the state label did.
    case 'Oxytocin':  return 'bg-pink-400';   // no channel and no running project
  }
}

// Communication activity → signal pulse speed
function commDuration(isActive: boolean, nt: NeurotransmitterState): string {
  if (!isActive) return '[animation-duration:4s]';              // idle — very slow
  if (nt === 'Oxytocin') return '[animation-duration:0.4s]';   // (unreachable: Oxytocin means inactive)
  if (nt === 'Dopamine') return '[animation-duration:0.6s]';   // active — fast
  return '[animation-duration:1.2s]';                           // Serotonin — steady
}

// ECG icon colour follows the dominant signal
function ecgColor(b: WorkstationBiometrics): string {
  if (b.communication.is_active) {
    switch (b.communication.neurotransmitter) {
      case 'Dopamine':  return 'text-cyan-400';
      case 'Oxytocin':  return 'text-pink-400';
      case 'Serotonin': return 'text-green-400';
    }
  }
  switch (b.cognition.state) {
    case 'FLOURISHING': return 'text-violet-400';
    case 'STRESSED':    return 'text-amber-400';
    default:            return 'text-emerald-400';
  }
}

// Derived system state → short display label
function stateLabel(s: SystemState): string {
  switch (s) {
    case 'WORKING':       return 'Work';
    case 'COMMUNICATING': return 'Comm';
    case 'RESTING':       return 'Rest';
    case 'MAINTENANCE':   return 'Maint';
    case 'IDLE':          return 'Idle';
  }
}

// ─── component ────────────────────────────────────────────────────────────────

export const BiometricStatus: React.FC<BiometricStatusProps> = ({
  biometrics: b,
  compact = false,
}) => {
  // W617 (FU-497, M2 v8 R4.4) — the dot is HOST CPU HEADROOM under an anatomical name; there is no
  // circulatory subsystem. The backend sends that basis and the shell never showed it.
  //  W1078 - a reading that is not live is said as that, with the reason: a first read that failed was titled with the
  //  hook's default headroom (100%) and labelled Idle, and a refused read kept the last figures as though current
  const notLive = b.live ? '' : ` — the last reading, not live now: ${b.unread ?? 'not read again yet'}`;
  const CARDIO_TITLE = !b.live && !b.everRead
    ? `Cardiovascular — host CPU headroom not read: ${b.unread ?? 'the vitals have not been read yet'}`
    : `Cardiovascular — host CPU headroom ${b.cardiovascular.resource_flow != null ? Math.round(b.cardiovascular.resource_flow) + '%' : ''}${b.cardiovascular.host_cpu_window_seconds != null ? ` (CPU sampled over ${b.cardiovascular.host_cpu_window_seconds} s)` : ''} (spare capacity on this machine, not workload; there is no circulatory subsystem)${notLive}`;
  const LOAD_TITLE = !b.live && !b.everRead
    ? `Load state — not read: ${b.unread ?? 'the vitals have not been read yet'}`
    : `Load state — ${b.cognition.basis ?? "derived from host CPU and running projects; no cognitive engine is read"}${notLive}`;
  const COMM_TITLE = !b.live && !b.everRead
    ? `Communication — not read: ${b.unread ?? 'the vitals have not been read yet'}`
    : `Communication — ${b.communication.basis ?? 'whether a channel is open'}${notLive}`;
  const cardioCol  = cardioClass(b.cardiovascular.resource_flow, b.live);
  const cardioDur  = cardioDuration(b.cardiovascular.resource_flow);
  const cogCol     = cognitionClass(b.cognition.state);
  const cogDur     = cognitionDuration(b.cognition.state);
  const commCol    = commClass(b.communication.neurotransmitter);
  const commDur    = commDuration(b.communication.is_active, b.communication.neurotransmitter);
  const ecgDur     = ecgDuration(b.circadian.cycle);
  const iconColor  = ecgColor(b);
  //  W1078 - no state is claimed of a reading not live; W2708 (review 1) - a reading taken once when the session began
  //  (the shell asks once per session) is said as that, "Read once", not "Unread": it was read, and is not current
  const label      = b.live ? stateLabel(b.systemState) : (b.unread === ASKED_ONCE ? 'Read once' : 'Unread');

  // Single layout that works at any container width:
  //   < ~56px  → vertical dots + icon only (no label, no pill)
  //   ≥ ~56px  → vertical dots + icon + state label below
  //   ≥ ~90px  → switch to horizontal pill + label (more room)
  // The `compact` prop is kept for API compatibility but no longer changes structure —
  // the @container queries handle the transition automatically.
  return (
    <div data-testid="vitals-mesh" className="w-full h-full flex items-center justify-center" aria-label={`Mesh ${label}`}>
      {/* Narrow: vertical stack */}
      <div className="flex flex-col items-center gap-1 @[90px]:hidden">
        <span
          className={`w-1.5 h-1.5 rounded-full shrink-0 ${cardioCol} animate-pulse ${cardioDur}`}
          title={CARDIO_TITLE}
        />
        <Activity
          size={11}
          className={`shrink-0 ${iconColor} animate-pulse ${ecgDur}`}
          aria-hidden="true"
        />
        <span
          className={`w-1.5 h-1.5 rounded-full shrink-0 ${cogCol} animate-pulse ${cogDur} [animation-delay:300ms]`}
          title={LOAD_TITLE}
        />
        <span
          className={`w-1.5 h-1.5 rounded-full shrink-0 ${commCol} animate-pulse ${commDur} [animation-delay:600ms]`}
          title={COMM_TITLE}
        />
        <span className="hidden @[56px]:block text-[7px] font-black uppercase tracking-widest text-slate-500 mt-0.5">
          {label}
        </span>
      </div>

      {/* Wide: horizontal pill + label */}
      <div className="hidden @[90px]:flex flex-col items-center gap-1">
        <div className="flex items-center gap-1.5 px-2.5 py-1 rounded-full border border-slate-700/60 bg-slate-900/60">
          <span
            className={`w-1.5 h-1.5 rounded-full shrink-0 ${cardioCol} animate-pulse ${cardioDur}`}
            title={CARDIO_TITLE}
          />
          <Activity
            size={12}
            className={`shrink-0 ${iconColor} animate-pulse ${ecgDur}`}
            aria-hidden="true"
          />
          <span
            className={`w-1.5 h-1.5 rounded-full shrink-0 ${cogCol} animate-pulse ${cogDur} [animation-delay:300ms]`}
            title={LOAD_TITLE}
          />
          <span
            className={`w-1.5 h-1.5 rounded-full shrink-0 ${commCol} animate-pulse ${commDur} [animation-delay:600ms]`}
            title={COMM_TITLE}
          />
        </div>
        <span className="text-[8px] font-black uppercase tracking-widest text-slate-400 truncate">
          {label}
        </span>
      </div>
    </div>
  );
};
