import { SendOutside } from '../../components/SendOutside';   // FU-3621 - the person's own tick, for this one request
import { aguiPost } from '../../lib/agui';   // W3314 - the one AG-UI client (W1008's one reader, now with resume and stop)
import { RunKept } from '../../components/RunKept';   // G160 (P17.16) - the page says its run is kept
import React, { useState, useRef, useEffect } from 'react';
import { Card, Button } from '@workstation/ui';
import {
  Sparkles, Loader2, AlertCircle,
  ChevronDown, ChevronUp, Brain, Eye, Layers,
  Code2, BookOpen, FlaskConical, Briefcase, Network, Square,
} from 'lucide-react';
import { StageMark, StageBadge, stageOutcome, isStageResult, ranCount, FLOOR_STAGE_NOTE, type StageData } from '../../components/StageOutcome';
import { RichText } from '../../components/RichText';   // W2701 - a floor or model answer is drawn clean, never raw markdown or the floor's own notes

// ── Types ─────────────────────────────────────────────────────────────────────

interface NexusEvent {
  stage: string;
  label: string;
  content: string;
  data?: {
    engines?: string[];
    phases?: string[];
    layer?: number;
    engine?: string;
    lenses?: number;
    layers_completed?: number;
    layers_total?: number;
    cognitive_lenses?: number;
    engine_decided?: boolean;
    decision?: { decided?: boolean; by?: string; reason?: string };
    mjm_phases?: number;
    stage_num?: number;
    total?: number;
    served_by?: string | null;
    is_external?: boolean;
    failed?: boolean;
  };
}

//  W1008 - the stream reader is one for the five pages that each carried a copy: lib/agui.ts from W3314

// ── Constants ─────────────────────────────────────────────────────────────────

const ACTIVITY_OPTIONS = [
  { id: 'auto',        label: 'Auto',        icon: Sparkles,    desc: 'A model picks the engine; with no model, BDP by default (the page says so)' },
  { id: 'synthesis',   label: 'Synthesis',   icon: Briefcase,   desc: 'Business Development Process' },
  { id: 'research',    label: 'Research',    icon: FlaskConical, desc: 'Scientific Process Intelligence' },
  { id: 'authorship',  label: 'Authorship',  icon: BookOpen,    desc: 'Scholarship & Authorship' },
  { id: 'development', label: 'Development', icon: Code2,       desc: 'Design & Development' },
];

const DOMAINS = [
  'enterprise', 'science', 'law', 'care', 'education', 'career',
  'fintech', 'healthtech', 'edtech',
];

const NEXUS_LAYERS = [
  { key: 'cognitive', label: 'Cognitive Lenses',   icon: Brain,       desc: 'One prompt headed by 6 lenses: Inkashaf → Samajh → Soch → Aqal → Hoshiyari → Iman' },
  { key: 'mjm',       label: 'MJM Assessment',     icon: Eye,         desc: 'One prompt: Mushahida → Jaiza → Muaina, over the lens output' },
  { key: 'engine',    label: 'Primary Engine',      icon: Network,     desc: 'The chosen pipeline, one prompt per stage, given the lens and MJM output' },
  { key: 'synthesis', label: 'Nexus Synthesis',     icon: Layers,      desc: 'One prompt over the lens, MJM and engine outputs' },
];

// Stage events that belong to the "primary engine" layer (not cognitive/MJM/nexus)
const ENGINE_META_STAGES = new Set([
  'init', 'cognitive_start', 'cognitive_complete',
  'mjm_start', 'mjm_complete', 'routing', 'engine_selected',
  'synthesis_start', 'nexus_complete',
]);

function layerFromStage(stage: string): 'cognitive' | 'mjm' | 'engine' | 'synthesis' | null {
  if (stage === 'cognitive_complete') return 'cognitive';
  if (stage === 'mjm_complete') return 'mjm';
  if (stage === 'nexus_complete') return 'synthesis';
  if (!ENGINE_META_STAGES.has(stage) && !stage.endsWith('_start')) return 'engine';
  return null;
}

// W479 (FU-121) — a layer's outcome is what served its call(s): 'failed' when none ran, 'partial' when some
// did not run (amber: never hidden behind a neutral or green mark), 'floor' when any ran on the structured
// floor, 'model' only when every stage was model-served.
function layerOutcome(evs: NexusEvent[]): 'model' | 'external' | 'floor' | 'failed' | 'partial' | null {
  if (!evs.length) return null;
  const k = evs.map(e => stageOutcome(e.data as StageData));
  if (k.every(x => x === 'failed')) return 'failed';
  if (k.some(x => x === 'failed')) return 'partial';
  // (refutation 3) ANY external stage makes the layer amber, even beside floor stages: never hidden behind the floor mark
  if (k.some(x => x === 'external')) return 'external';
  if (k.every(x => x === 'model')) return 'model';
  return 'floor';
}

function engineIcon(engineId: string) {
  if (engineId === 'apie') return BookOpen;
  if (engineId === 'ddpie') return Code2;
  if (engineId === 'spi') return FlaskConical;
  return Briefcase;
}

// ── Component ─────────────────────────────────────────────────────────────────

export const SynthesisNexus: React.FC = () => {
  const [challenge, setChallenge] = useState('');
  const [domain, setDomain] = useState('enterprise');
  const [activity, setActivity] = useState('auto');
  const [running, setRunning] = useState(false);
  //  W3314 (AP-15) - the run's stop: aborting it ends the read and asks the server to stop the run
  const stopRef = useRef<AbortController | null>(null);
  const stopRun = () => { stopRef.current?.abort(); stopRef.current = null; setRunning(false); };
  const [events, setEvents] = useState<NexusEvent[]>([]);
  const [error, setError] = useState('');
  const [expanded, setExpanded] = useState<string | null>(null);
  const feedRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (feedRef.current) feedRef.current.scrollTop = feedRef.current.scrollHeight;
  }, [events]);

  const run = async () => {
    if (!challenge.trim()) return;
    setRunning(true);
    setEvents([]);
    setError('');
    setExpanded(null);

    const ctl = new AbortController();
    stopRef.current = ctl;
    await aguiPost<NexusEvent>(
      '/api/v1/intelligence/nexus',
      { challenge, domain, activity },
      ev => setEvents(prev => [...prev, ev]),
      () => setRunning(false),
      e => { setError(e); setRunning(false); },
      { signal: ctl.signal },
    );
  };

  // Layer completion tracking
  const cognitiveEvent = events.find(e => e.stage === 'cognitive_complete');
  const mjmEvent = events.find(e => e.stage === 'mjm_complete');
  const engineSelectedEvent = events.find(e => e.stage === 'engine_selected');
  const nexusCompleteEvent = events.find(e => e.stage === 'nexus_complete');
  const selectedEngine = engineSelectedEvent?.data?.engine ?? '';

  // only stage RESULT events (they carry a stage number), keyed by it
  const engineStageEvents = events.filter(e => layerFromStage(e.stage) === 'engine' && isStageResult(e));
  const decision = engineSelectedEvent?.data?.decision;

  const synthesisStarted = events.some(e => e.stage === 'synthesis_start');
  const outcomes: Record<string, ReturnType<typeof layerOutcome>> = {
    cognitive: cognitiveEvent ? layerOutcome([cognitiveEvent]) : null,
    mjm: mjmEvent ? layerOutcome([mjmEvent]) : null,
    engine: synthesisStarted || nexusCompleteEvent ? layerOutcome(engineStageEvents) : null,
    synthesis: nexusCompleteEvent ? layerOutcome([nexusCompleteEvent]) : null,
  };
  // (W479 refutation) a layer RAN when at least one of its calls ran; a failed layer is returned, not run
  const layersComplete = Object.values(outcomes).filter(o => o !== null && o !== 'failed').length;

  return (
    <div className="space-y-10 pb-24">
      {/* Header */}
      <header>
        <p className="text-xs font-black uppercase tracking-[0.3em] text-accent-2 mb-2">
          Intelligence Engine · Nexus
        </p>
        <h1 className="text-4xl @[640px]:text-5xl font-black tracking-tight text-ink uppercase italic">
          Synthesis Nexus
        </h1>
        <p className="text-ink-muted font-bold mt-2 max-w-2xl leading-relaxed">
          Four layers, each passed to the next: the six cognitive lenses (one prompt), MJM (one prompt),
          a primary engine (one prompt per stage) and a synthesis (one prompt). Every layer says what
          served it, and the page says whether a model chose the engine or it was a default.
        </p>
      </header>

      {/* Layer tracker */}
      <Card className="p-6">
        <h3 className="text-xs font-semibold text-ink-muted mb-5">
          4-Layer Intelligence Architecture
        </h3>
        <div className="grid grid-cols-2 @[640px]:grid-cols-4 gap-3">
          {NEXUS_LAYERS.map(({ key, label, icon: Icon, desc }, i) => {
            const outcome = outcomes[key];
            const done = outcome !== null;
            const active =
              running && !done &&
              ((key === 'cognitive' && !cognitiveEvent) ||
               (key === 'mjm' && !!cognitiveEvent && !mjmEvent) ||
               (key === 'engine' && !!mjmEvent && !synthesisStarted && !nexusCompleteEvent) ||
               (key === 'synthesis' && synthesisStarted && !nexusCompleteEvent));

            return (
              <div
                key={key}
                className={`p-4 rounded-2xl border transition-all ${
                  done
                    ? 'bg-accent-2/10 border-accent-2/20'
                    : active
                    ? 'bg-accent/10 border-accent/30 animate-pulse'
                    : 'bg-surface border-subtle'
                }`}
              >
                <div className="flex items-center gap-2 mb-2">
                  <div className={`w-7 h-7 rounded-lg flex items-center justify-center shrink-0 ${
                    done ? 'bg-accent-2/20' : active ? 'bg-accent/20' : 'bg-surface-raised'
                  }`}>
                    {done
                      ? (outcome === 'partial'
                        ? <AlertCircle size={12} className="text-warn shrink-0" aria-label="some stages did not run" />
                        : <StageMark data={outcome === 'model' ? { served_by: 'model' } : outcome === 'external' ? { served_by: 'external', is_external: true } : outcome === 'failed' ? { failed: true } : null} size={12} />)
                      : active
                      ? <Loader2 size={12} className="text-accent animate-spin" />
                      : <Icon size={12} className="text-ink-muted" />}
                  </div>
                  <span className={`text-xs font-semibold ${
                    done ? 'text-accent-2' : active ? 'text-accent' : 'text-ink-muted'
                  }`}>
                    Layer {i + 1}
                  </span>
                </div>
                <p className={`text-xs font-black mb-1 ${done ? 'text-ink' : 'text-ink-muted'}`}>
                  {label}
                </p>
                <p className="text-xs text-ink-muted leading-relaxed">{desc}</p>
              </div>
            );
          })}
        </div>

        {running && (
          <div className="mt-4">
            <div className="w-full h-1 bg-surface rounded-full overflow-hidden">
              <div
                className="h-full bg-gradient-to-r from-highlight to-aura transition-all duration-700 ease-out"
                style={{ width: `${Math.min(100, (layersComplete / 4) * 100)}%` }}
              />
            </div>
            <p className="text-xs font-bold text-ink-muted mt-1.5 uppercase tracking-widest">
              {layersComplete} of 4 layers ran
            </p>
          </div>
        )}
      </Card>

      {/* Input form */}
      <Card className="p-8 space-y-7">
        <div>
          <label className="text-xs font-black uppercase tracking-[0.25em] text-ink-muted mb-2 block">
            Challenge / Goal / System
          </label>
          <textarea
            value={challenge}
            onChange={e => setChallenge(e.target.value)}
            placeholder="Describe what you want to synthesise, design, research, or build. Pick an activity, or leave Auto: a model picks the engine when one is available, otherwise BDP runs by default and the page says so..."
            rows={4}
            className="w-full bg-surface border border-subtle rounded-2xl p-4 text-sm text-ink placeholder:text-ink-muted focus:outline-none focus:border-accent-2/50 resize-none"
          />
        </div>

        {/* Activity selector */}
        <div>
          <label className="text-xs font-black uppercase tracking-[0.25em] text-ink-muted mb-3 block">
            Activity Mode
          </label>
          <div className="grid grid-cols-2 @[440px]:grid-cols-5 gap-2">
            {ACTIVITY_OPTIONS.map(({ id, label, icon: Icon, desc }) => (
              <button
                key={id}
                type="button"
                onClick={() => setActivity(id)}
                className={`p-3 rounded-xl border text-left transition-all ${
                  activity === id
                    ? 'bg-accent-2/15 border-accent-2/40'
                    : 'bg-surface border-subtle hover:border-subtle'
                }`}
              >
                <Icon size={14} className={activity === id ? 'text-accent-2 mb-1.5' : 'text-ink-muted mb-1.5'} />
                <p className={`text-xs font-semibold ${
                  activity === id ? 'text-accent-2' : 'text-ink-muted'
                }`}>
                  {label}
                </p>
                <p className="text-xs text-ink-muted mt-0.5 leading-tight">{desc}</p>
              </button>
            ))}
          </div>
        </div>

        {/* Domain */}
        <div>
          <label className="text-xs font-black uppercase tracking-[0.25em] text-ink-muted mb-2 block">
            Domain
          </label>
          <div className="flex flex-wrap gap-2">
            {DOMAINS.map(d => (
              <button
                key={d}
                type="button"
                onClick={() => setDomain(d)}
                className={`px-3 py-1.5 rounded-lg text-xs font-semibold transition-all ${
                  domain === d
                    ? 'bg-accent-2/20 text-accent-2 border border-accent-2/40'
                    : 'bg-surface text-ink-muted border border-subtle hover:text-ink'
                }`}
              >
                {d}
              </button>
            ))}
          </div>
        </div>

        <SendOutside doors={['/api/v1/intelligence/nexus']} />
        <div className="flex items-center gap-4 pt-2">
          <Button
            onClick={run}
            disabled={running || !challenge.trim()}
            className="flex items-center gap-2 bg-highlight text-accent-ink"
          >
            {running
              ? <Loader2 size={16} className="animate-spin" />
              : <Sparkles size={16} />}
            {running ? 'Nexus Running...' : 'Activate Synthesis Nexus'}
          </Button>
          {running && (
            <Button type="button" onClick={stopRun} aria-label="Stop the run"
                    className="flex items-center gap-2 bg-surface text-ink border border-subtle">
              <Square size={14} fill="currentColor" /> Stop
            </Button>
          )}
          {error && (
            <p className="text-danger text-xs font-bold flex items-center gap-2">
              <AlertCircle size={14} /> {error}
            </p>
          )}
        </div>
        <RunKept className="pt-2" />
      </Card>

      {/* Live event feed */}
      {events.length > 0 && (
        <div className="space-y-4" ref={feedRef}>

          {/* Layer 1: Cognitive Cascade */}
          {cognitiveEvent && (
            <Card className="p-0 overflow-hidden border-slate-700/50">
              <button
                type="button"
                onClick={() => setExpanded(expanded === 'cognitive' ? null : 'cognitive')}
                className="w-full flex items-center justify-between p-5 text-left hover:bg-surface-raised/30 transition-all"
              >
                <div className="flex items-center gap-3">
                  <div className="w-8 h-8 rounded-xl bg-accent-2/10 flex items-center justify-center shrink-0">
                    <Brain size={14} className="text-accent-2" />
                  </div>
                  <div>
                    <p className="font-black text-ink text-sm">Cognitive Lenses</p>
                    <p className="text-xs font-bold uppercase text-ink-muted mt-0.5 flex items-center gap-2">
                      Layer 1 · one prompt headed by {cognitiveEvent.data?.lenses ?? cognitiveEvent.data?.engines?.length ?? 6} lenses
                      <StageBadge data={cognitiveEvent.data as StageData} />
                    </p>
                  </div>
                  <StageMark data={cognitiveEvent.data as StageData} className="ml-2" />
                </div>
                {expanded === 'cognitive'
                  ? <ChevronUp size={14} className="text-ink-muted shrink-0" />
                  : <ChevronDown size={14} className="text-ink-muted shrink-0" />}
              </button>
              {expanded === 'cognitive' && (
                <div className="px-5 pb-6 border-t border-slate-800/50">
                  {stageOutcome(cognitiveEvent.data as StageData) === 'floor' && (
                    <p className="text-xs font-bold text-warn mt-4">{FLOOR_STAGE_NOTE}</p>
                  )}
                  <div className="flex flex-wrap gap-1.5 my-3">
                    {(stageOutcome(cognitiveEvent.data as StageData) === 'failed' ? [] : (cognitiveEvent.data?.engines ?? [])).map(eng => (
                      <span key={eng} className="px-2 py-0.5 rounded-md bg-accent-2/10 text-accent-2 text-xs font-black uppercase tracking-wider">
                        {eng}
                      </span>
                    ))}
                  </div>
                  <div className="text-sm text-ink-secondary leading-relaxed space-y-1" data-answer>
                    <RichText text={cognitiveEvent.content} />
                  </div>
                </div>
              )}
            </Card>
          )}

          {/* Layer 2: MJM */}
          {mjmEvent && (
            <Card className="p-0 overflow-hidden border-slate-700/50">
              <button
                type="button"
                onClick={() => setExpanded(expanded === 'mjm' ? null : 'mjm')}
                className="w-full flex items-center justify-between p-5 text-left hover:bg-surface-raised/30 transition-all"
              >
                <div className="flex items-center gap-3">
                  <div className="w-8 h-8 rounded-xl bg-accent/10 flex items-center justify-center shrink-0">
                    <Eye size={14} className="text-accent" />
                  </div>
                  <div>
                    <p className="font-black text-ink text-sm">MJM Meta-Assessment</p>
                    <p className="text-xs font-bold uppercase text-ink-muted mt-0.5 flex items-center gap-2">
                      Layer 2 · one prompt · Mushahida · Jaiza · Muaina
                      <StageBadge data={mjmEvent.data as StageData} />
                    </p>
                  </div>
                  <StageMark data={mjmEvent.data as StageData} className="ml-2" />
                </div>
                {expanded === 'mjm'
                  ? <ChevronUp size={14} className="text-ink-muted shrink-0" />
                  : <ChevronDown size={14} className="text-ink-muted shrink-0" />}
              </button>
              {expanded === 'mjm' && (
                <div className="px-5 pb-6 border-t border-slate-800/50">
                  {stageOutcome(mjmEvent.data as StageData) === 'floor' && (
                    <p className="text-xs font-bold text-warn mt-4">{FLOOR_STAGE_NOTE}</p>
                  )}
                  <div className="flex flex-wrap gap-1.5 my-3">
                    {(mjmEvent.data?.phases ?? ['Mushahida','Jaiza','Muaina']).map(ph => (
                      <span key={ph} className="px-2 py-0.5 rounded-md bg-accent/10 text-accent text-xs font-black uppercase tracking-wider">
                        {ph}
                      </span>
                    ))}
                  </div>
                  <div className="text-sm text-ink-secondary leading-relaxed space-y-1" data-answer>
                    <RichText text={mjmEvent.content} />
                  </div>
                </div>
              )}
            </Card>
          )}

          {/* Engine selection banner */}
          {engineSelectedEvent && (
            <div className="flex items-center gap-3 px-4 py-2.5 rounded-xl bg-surface border border-subtle">
              {React.createElement(engineIcon(selectedEngine), { size: 12, className: 'text-accent-2 shrink-0' })}
              {decision?.decided === false ? (
                //  W1041 - the words are spaced by spaces, not by margins: the text read "defaulted toBDPbecause"
                <p data-testid="nexus-engine-not-selected" className="text-xs font-semibold text-warn">
                  Not selected: defaulted to{' '}
                  <span>{selectedEngine.toUpperCase()}</span>{' '}
                  <span className="normal-case tracking-normal font-bold text-ink-muted">because {decision.reason}</span>
                </p>
              ) : (
                <p data-testid="nexus-engine-primary" className="text-xs font-semibold text-ink-muted">
                  Primary engine:{' '}
                  <span className="text-accent-2">{selectedEngine.toUpperCase()}</span>
                  {decision?.reason && <>{' '}<span className="normal-case tracking-normal font-bold text-ink-muted">({decision.reason})</span></>}
                </p>
              )}
            </div>
          )}

          {/* Layer 3: Primary engine stages */}
          {engineStageEvents.length > 0 && (
            <div className="space-y-2">
              <p className="text-xs font-semibold text-ink-muted px-1">
                Layer 3 · {selectedEngine.toUpperCase()} Pipeline — {ranCount(engineStageEvents)} of {engineStageEvents[0]?.data?.total ?? engineStageEvents.length} stages ran
              </p>
              {engineStageEvents.map((ev, i) => {
                const EngIcon = engineIcon(selectedEngine);
                const evKey = `engine-${ev.data?.stage_num ?? i}`;
                return (
                  <Card key={evKey} className="p-0 overflow-hidden border-slate-800/80">
                    <button
                      type="button"
                      onClick={() => setExpanded(expanded === evKey ? null : evKey)}
                      className="w-full flex items-center justify-between p-5 text-left hover:bg-surface-raised/30 transition-all"
                    >
                      <div className="flex items-center gap-3">
                        <div className="w-7 h-7 rounded-xl bg-surface-raised flex items-center justify-center shrink-0">
                          <EngIcon size={12} className="text-ink-muted" />
                        </div>
                        <div>
                          <p className="font-black text-ink text-sm">{ev.label}</p>
                          <p className="text-xs font-bold uppercase text-ink-muted mt-0.5 flex items-center gap-2">
                            Stage {ev.data?.stage_num}
                            {ev.data?.total ? ` of ${ev.data.total}` : ''} · {selectedEngine.toUpperCase()}
                            <StageBadge data={ev.data as StageData} />
                          </p>
                        </div>
                        <StageMark data={ev.data as StageData} size={12} className="ml-2" />
                      </div>
                      {expanded === evKey
                        ? <ChevronUp size={14} className="text-ink-muted shrink-0" />
                        : <ChevronDown size={14} className="text-ink-muted shrink-0" />}
                    </button>
                    {expanded === evKey && (
                      <div className="px-5 pb-5 border-t border-slate-800/50">
                        {stageOutcome(ev.data as StageData) === 'floor' && (
                          <p className="text-xs font-bold text-warn mt-4">{FLOOR_STAGE_NOTE}</p>
                        )}
                        <div className="mt-4 text-sm text-ink-secondary leading-relaxed space-y-1" data-answer>
                          <RichText text={ev.content} />
                        </div>
                      </div>
                    )}
                  </Card>
                );
              })}
            </div>
          )}

          {/* Layer 4: Nexus Synthesis */}
          {nexusCompleteEvent && (
            <Card className="p-0 overflow-hidden border-accent-2/30 bg-accent-2/5">
              <button
                type="button"
                onClick={() => setExpanded(expanded === 'nexus' ? null : 'nexus')}
                className="w-full flex items-center justify-between p-5 text-left hover:bg-accent-2/5 transition-all"
              >
                <div className="flex items-center gap-3">
                  <div className="w-8 h-8 rounded-xl bg-accent-2/20 flex items-center justify-center shrink-0">
                    <Layers size={14} className="text-accent-2" />
                  </div>
                  <div>
                    <p className="font-black text-accent-2 text-sm uppercase tracking-wide">Nexus Synthesis</p>
                    <p className="text-xs font-bold uppercase text-ink-muted mt-0.5 flex items-center gap-2">
                      Layer 4 · one prompt ·{' '}
                      {nexusCompleteEvent.data?.layers_completed ?? '—'} of {nexusCompleteEvent.data?.layers_total ?? 4} layers ran ·{' '}
                      {nexusCompleteEvent.data?.cognitive_lenses ?? '—'} lenses
                      <StageBadge data={nexusCompleteEvent.data as StageData} />
                    </p>
                  </div>
                  <StageMark data={nexusCompleteEvent.data as StageData} className="ml-2" />
                </div>
                {expanded === 'nexus'
                  ? <ChevronUp size={14} className="text-ink-muted shrink-0" />
                  : <ChevronDown size={14} className="text-ink-muted shrink-0" />}
              </button>
              {expanded === 'nexus' && (
                <div className="px-5 pb-6 border-t border-accent-2/20">
                  {stageOutcome(nexusCompleteEvent.data as StageData) === 'floor' && (
                    <p className="text-xs font-bold text-warn mt-4">{FLOOR_STAGE_NOTE}</p>
                  )}
                  <div className="mt-4 text-sm text-ink-secondary leading-relaxed space-y-1" data-answer>
                    <RichText text={nexusCompleteEvent.content} />
                  </div>
                </div>
              )}
            </Card>
          )}

          {running && (
            <div className="flex items-center gap-2 p-4 text-ink-muted">
              <Loader2 size={14} className="animate-spin" />
              <span className="text-xs font-bold">Processing next layer...</span>
            </div>
          )}
        </div>
      )}
    </div>
  );
};
