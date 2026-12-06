import { useState, useEffect, useRef } from 'react';
import axios from 'axios';
import { bodyDetail, errorMessage } from '../lib/api';   // W1078 - a refused reading is said by its reason

export type CircadianCycle =
  | 'ACTIVE_FOCUS'
  | 'ACTIVE_REST'
  | 'MAINTENANCE_FOCUS'
  | 'MAINTENANCE_REST';

export type CognitionState = 'FLOURISHING' | 'STABLE' | 'STRESSED';
export type NeurotransmitterState = 'Dopamine' | 'Serotonin' | 'Oxytocin';
export type SystemState = 'WORKING' | 'COMMUNICATING' | 'RESTING' | 'IDLE' | 'MAINTENANCE';

export interface WorkstationBiometrics {
  circadian: {
    cycle: CircadianCycle;
  };
  cardiovascular: {
    // W489 — host CPU HEADROOM (100 − cpu%), i.e. the host's spare capacity. High means the host is
    // IDLE. It is not a measure of the platform's workload and must not be used to label one.
    resource_flow: number;    // 0–100
    peristaltic_delay: number; // host memory percent ÷ 20 — a load index, not milliseconds
    host_cpu_percent?: number;
    host_cpu_window_seconds?: number | null;   // W1078 - the window the CPU figure covers (W756)
    resource_flow_basis?: string;
    peristaltic_delay_basis?: string;
  };
  // W489 — the platform's OWN work, which is what a 'working' label is derived from
  workload?: {
    platform_busy: boolean;
    active_projects: number;
    open_channels: number;
    basis?: string;
  };
  cognition: {
    state: CognitionState;
    primary_drive: string;
    basis?: string;   // W1078 - the route's own sentence for what this reading is
  };
  communication: {
    active_channels: string[];
    neurotransmitter: NeurotransmitterState;
    is_active: boolean;
    basis?: string;   // W1078 - the route's own sentence for what this label is
  };
  systemState: SystemState;
  loaded: boolean;
  live: boolean;   // W329 — true ONLY when the readings came from the backend (never for defaults)
  //  W1078 - whether any reading has come back, and why the newest is not live: a first read that failed left the
  //  hook's defaults on screen as the host's figures, and a refusal's reason was dropped
  everRead: boolean;
  unread: string | null;
  //  W2704 - whether the server answers the live stream's handshake (null until a reading says): the shell opens the
  //  stream only when this is true, so a server with no WebSocket library is never asked for it
  streamsServed: boolean | null;
}

const DEFAULT: WorkstationBiometrics = {
  circadian:      { cycle: 'ACTIVE_FOCUS' },
  cardiovascular: { resource_flow: 100, peristaltic_delay: 5 },   // never shown as live (live:false)
  cognition:      { state: 'STABLE', primary_drive: 'ACHIEVEMENT' },
  communication:  { active_channels: [], neurotransmitter: 'Serotonin', is_active: false },
  systemState:    'IDLE',
  loaded:         false,
  live:           false,
  everRead:       false,
  unread:         null,
  streamsServed:  null,
};

function deriveSystemState(b: Omit<WorkstationBiometrics, 'systemState' | 'loaded' | 'live' | 'everRead' | 'unread' | 'streamsServed'>): SystemState {
  if (b.communication.is_active)                                          return 'COMMUNICATING';
  if (b.circadian.cycle === 'MAINTENANCE_FOCUS' ||
      b.circadian.cycle === 'MAINTENANCE_REST')                           return 'MAINTENANCE';
  if (b.circadian.cycle === 'ACTIVE_REST')                               return 'RESTING';
  // W489 (sweep S11.14, C3) — THE LABEL WAS INVERTED. This read `resource_flow > 60`, and
  // resource_flow is 100 − host CPU%: the condition was true exactly when the host was IDLE, so a
  // machine doing nothing displayed 'Work' (and 'Mesh Work' to a screen reader). Working is now
  // derived from the platform's own running projects and open channels. When the backend does not
  // report that (an older payload), no work is claimed — IDLE is the honest default.
  if (b.workload?.platform_busy)                                         return 'WORKING';
  return 'IDLE';
}

//  W2407 first-impression pass (2026-12-05; the Owner's check, D4) - NOTHING IS ASKED BEFORE SIGN-IN. The vitals route
//  needs a signed-in session; the shell asked it every six seconds on the sign-in page too (about twenty 401s while a
//  person typed their password). The shell passes `asking`: true once the session says a signed-in account or
//  sign-in off; while it is false nothing is asked and nothing polls, and the reading says why it is not live
export const NOT_ASKED_SIGNED_OUT = 'not read while no one is signed in';

//  W2708 (an adviser demo's laptop dry run: the vitals were asked every six seconds on every page, while the laptop's
//  model was busy) - ONCE PER SESSION when pollIntervalMs is 0 (the shell's choice): one request when the session says a
//  signed-in account or sign-in off, its reading kept for this tab's session (a remount does not ask again; signing out
//  forgets it), and after ONCE_FRESH_MS it is said as the last reading, not live, with this sentence (the chrome's
//  label then reads "Read once", review 1, rather than "Unread")
export const ASKED_ONCE = 'read once when this session began; not asked again on every page';
export const ONCE_FRESH_MS = 60000;
let sessionReading: WorkstationBiometrics | null = null;
let sessionAsked = false;
/** For tests: forget this session's reading. */
export function forgetSessionReading(): void { sessionReading = null; sessionAsked = false; }
const asLastReading = (b: WorkstationBiometrics): WorkstationBiometrics =>
  (b.live ? { ...b, live: false, unread: ASKED_ONCE } : b);

export function useWorkstationBiometrics(pollIntervalMs = 6000, asking = true): WorkstationBiometrics {
  const [data, setData] = useState<WorkstationBiometrics>(DEFAULT);
  const timerRef = useRef<ReturnType<typeof setInterval> | null>(null);

  const fetch = async () => {
    try {
      const res = await axios.get('/api/v1/biometrics/status', { timeout: 3000, validateStatus: () => true });
      if (res.status !== 200) {
        // W746 - a refusal (503: the host could not be read) is not a live reading. The previous figures stay,
        // but the dot goes grey rather than presenting them as current.
        setData(prev => ({ ...prev, loaded: true, live: false,
          unread: bodyDetail(res.data, `the vitals route answered ${res.status}`) }));
        return;
      }
      const r = res.data ?? {};
      //  W2704 - a machine with no host reader answers 200, not measured, with its sentence and no figure: said as not
      //  live (never the defaults as the host's figures), and not asked again, since nothing will change while it runs
      if (r.measured === false) {
        if (timerRef.current) { clearInterval(timerRef.current); timerRef.current = null; }
        setData(prev => ({ ...prev, loaded: true, live: false,
          unread: String(r.said ?? 'the host is not read on this machine'),
          streamsServed: r.communication?.streams_served === true }));
        return;
      }

      const next: Omit<WorkstationBiometrics, 'systemState' | 'loaded' | 'live' | 'everRead' | 'unread' | 'streamsServed'> = {
        circadian: {
          cycle: r.circadian?.cycle ?? 'ACTIVE_FOCUS',
        },
        cardiovascular: {
          resource_flow:    r.cardiovascular?.resource_flow    ?? 100,
          peristaltic_delay: r.cardiovascular?.peristaltic_delay ?? 5,
          host_cpu_percent: r.cardiovascular?.host_cpu_percent,
          host_cpu_window_seconds: r.cardiovascular?.host_cpu_window_seconds ?? null,
          resource_flow_basis: r.cardiovascular?.resource_flow_basis,
          peristaltic_delay_basis: r.cardiovascular?.peristaltic_delay_basis,
        },
        // W489 — carried through, because the state label is derived from it
        workload: r.workload ? {
          platform_busy: Boolean(r.workload.platform_busy),
          active_projects: Number(r.workload.active_projects ?? 0),
          open_channels: Number(r.workload.open_channels ?? 0),
          basis: r.workload.basis,
        } : undefined,
        cognition: {
          state:         r.cognition?.state         ?? 'STABLE',
          primary_drive: r.cognition?.primary_drive ?? 'ACHIEVEMENT',
          basis:         r.cognition?.basis,
        },
        communication: {
          active_channels: r.communication?.active_channels ?? [],
          neurotransmitter: r.communication?.neurotransmitter ?? 'Serotonin',
          is_active: (r.communication?.active_channels ?? []).length > 0,
          basis: r.communication?.basis,
        },
      };

      setData({ ...next, streamsServed: r.communication?.streams_served === true,
        systemState: deriveSystemState(next), loaded: true, live: true, everRead: true, unread: null });
    } catch (e) {
      // Backend unavailable — loaded (no spinner) but NOT live: the chrome must not fabricate health
      setData(prev => ({ ...prev, loaded: true, live: false, unread: errorMessage(e) }));
    }
  };

  useEffect(() => {
    if (!asking) {
      forgetSessionReading();   // W2708 - a new sign-in is a new session
      setData(prev => ({ ...prev, loaded: true, live: false, unread: NOT_ASKED_SIGNED_OUT }));
      return undefined;
    }
    if (pollIntervalMs <= 0) {   // W2708 - once per session: asked once, kept, then said as the last reading
      //  review 1: a remount before the first answer came (its reading never kept) asks again, rather than show nothing
      if (sessionAsked && sessionReading) {
        setData(asLastReading(sessionReading));
        return undefined;
      }
      sessionAsked = true;
      let stale: ReturnType<typeof setTimeout> | null = null;
      void fetch().then(() => setData(prev => { sessionReading = prev; return prev; }));
      stale = setTimeout(() => setData(prev => asLastReading(prev)), ONCE_FRESH_MS);
      return () => { if (stale) clearTimeout(stale); };
    }
    fetch();
    timerRef.current = setInterval(fetch, pollIntervalMs);
    return () => { if (timerRef.current) clearInterval(timerRef.current); };
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [pollIntervalMs, asking]);

  return data;
}
