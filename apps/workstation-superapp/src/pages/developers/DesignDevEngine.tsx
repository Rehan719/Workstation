import { SendOutside } from '../../components/SendOutside';   // FU-3771 - the person's own tick, for this one request
import { aguiPost } from '../../lib/agui';   // W3314 - the one AG-UI client (W1008's one reader, now with resume and stop)
import { RunKept } from '../../components/RunKept';   // G160 (P17.16) - the page says its run is kept
import React, { useState, useRef, useEffect } from 'react';
import { DOMAINS as CANON_DOMAINS } from '../../lib/taxonomy';
import { Card, Button } from '@workstation/ui';
import {
  Code2, Loader2, AlertCircle,
  ChevronDown, ChevronUp, Layout, Database, Lock,
  Map, TestTube2, Rocket, ShieldCheck, FileCode2, Zap, ListChecks, Square,
} from 'lucide-react';
import { StageMark, StageBadge, stageOutcome, isStageResult, ranCount, FLOOR_STAGE_NOTE, type StageData } from '../../components/StageOutcome';
import { RichText } from '../../components/RichText';   // W2701 - a floor or model answer is drawn clean, never raw markdown or the floor's own notes

// ── Types ─────────────────────────────────────────────────────────────────────

interface DDEvent {
  stage: string;
  label: string;
  content: string;
  data?: Record<string, any>;
}

//  W1008 - the stream reader is one for the five pages that each carried a copy: lib/agui.ts from W3314

// ── Constants ─────────────────────────────────────────────────────────────────

const DDPIE_STAGES = [
  { key: 'requirements_intelligence', label: 'Requirements',         icon: ListChecks },
  { key: 'architecture_design',       label: 'Architecture',         icon: Layout },
  { key: 'domain_modelling',          label: 'Domain Modelling',     icon: Database },
  { key: 'api_contract',              label: 'API Contract',         icon: FileCode2 },
  { key: 'security_architecture',     label: 'Security',             icon: Lock },
  { key: 'implementation_blueprint',  label: 'Implementation',       icon: Map },
  { key: 'test_strategy',             label: 'Test Strategy',        icon: TestTube2 },
  { key: 'devops_pipeline',           label: 'DevOps Pipeline',      icon: Rocket },
  { key: 'technical_review',          label: 'Technical Review',     icon: ShieldCheck },
];

const SCALES = ['startup', 'scaleup', 'enterprise'];
const DEPLOYMENT_TARGETS = ['cloud', 'on-prem', 'hybrid', 'serverless', 'edge'];
const DOMAINS = ['enterprise', ...CANON_DOMAINS];   // §17.1 (W321)
const PRESET_STACKS = [
  'Python / FastAPI / React / PostgreSQL',
  'Node.js / Express / Next.js / MongoDB',
  'Java / Spring Boot / Angular / MySQL',
  'Go / Gin / React / PostgreSQL',
  '.NET / C# / Blazor / SQL Server',
  'Python / Django / Vue.js / Redis',
];

// ── Component ─────────────────────────────────────────────────────────────────

export const DesignDevEngine: React.FC = () => {
  const [system, setSystem] = useState('');
  const [domain, setDomain] = useState('enterprise');
  const [techStack, setTechStack] = useState('Python / FastAPI / React / PostgreSQL');
  const [scale, setScale] = useState('startup');
  const [deploymentTarget, setDeploymentTarget] = useState('cloud');
  const [rigor, setRigor] = useState<'standard' | 'rigorous' | 'exhaustive'>('standard');   // §7 user design control
  const [running, setRunning] = useState(false);
  //  W3314 (AP-15) - the run's stop: aborting it ends the read and asks the server to stop the run
  const stopRef = useRef<AbortController | null>(null);
  const stopRun = () => { stopRef.current?.abort(); stopRef.current = null; setRunning(false); };
  const [events, setEvents] = useState<DDEvent[]>([]);
  const [error, setError] = useState('');
  const [expanded, setExpanded] = useState<number | null>(null);
  const [customStack, setCustomStack] = useState('');
  //  W1037 - what the run was asked, kept when it starts: the output said the form's stack, scale and target as
  //  they stood, so a change after a run relabelled that run's stages
  const [ranWith, setRanWith] = useState<{ stack: string; scale: string; target: string } | null>(null);
  const feedRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (feedRef.current) feedRef.current.scrollTop = feedRef.current.scrollHeight;
  }, [events]);

  const effectiveStack = customStack.trim() || techStack;

  const run = async () => {
    if (!system.trim()) return;
    setRunning(true);
    setEvents([]);
    setError('');
    setExpanded(null);
    setRanWith({ stack: effectiveStack, scale, target: deploymentTarget });

    const ctl = new AbortController();
    stopRef.current = ctl;
    await aguiPost<DDEvent>(
      '/api/v1/intelligence/design-dev',
      { system, domain, tech_stack: effectiveStack, scale, deployment_target: deploymentTarget, rigor },
      ev => setEvents(prev => [...prev, ev]),
      () => setRunning(false),
      e => { setError(e); setRunning(false); },
      { signal: ctl.signal },
    );
  };

  // W479 (FU-121) — only stage RESULT events are stages (they carry a stage number). The old filter let
  // the 'config' event through when rigor was set: "Stage 1 of 9" was Reconfiguration and the page
  // ended on "10 of 9". Cards and the tracker are keyed by stage_num, never by arrival order.
  const stageEvents = events.filter(isStageResult);
  // globalThis.Map: this page imports the lucide `Map` icon, which shadows the built-in
  const byNum = new globalThis.Map<number, DDEvent>(stageEvents.map(ev => [ev.data?.stage_num as number, ev] as [number, DDEvent]));
  const completeEvent = events.find(ev => ev.stage === 'complete');
  const currentStageNum = stageEvents.length;
  const progress = Math.min(100, Math.round((currentStageNum / DDPIE_STAGES.length) * 100));

  return (
    <div className="space-y-10 pb-24">
      {/* Header */}
      <header>
        <p className="text-xs font-black uppercase tracking-[0.3em] text-accent-2 mb-2">
          Intelligence Engine · DDPIE
        </p>
        <h1 className="text-4xl @[640px]:text-5xl font-black tracking-tight text-ink uppercase italic">
          Design & Dev Intelligence
        </h1>
        <p className="text-ink-muted font-bold mt-2 max-w-2xl leading-relaxed">
          9-stage Design & Development pipeline — from requirements engineering through architecture,
          domain modelling, API contract, security, implementation blueprint, test strategy, DevOps,
          and technical review. Each stage is one structured prompt through the in-house gateway, and each
          card says what served it. No cognitive lenses or MJM run here.
        </p>
      </header>

      {/* Stage tracker */}
      <Card className="p-6">
        <div className="flex items-center justify-between mb-5">
          <h3 className="text-xs font-semibold text-ink-muted">
            9-Stage Design & Development Pipeline
          </h3>
          {running && (
            <span className="text-xs font-semibold text-accent-2 animate-pulse">
              {progress}% returned
            </span>
          )}
        </div>
        <div className="flex gap-2 flex-wrap">
          {DDPIE_STAGES.map(({ key, label, icon: Icon }, i) => {
            const result = byNum.get(i + 1);
            const outcome = result ? stageOutcome(result.data as StageData) : null;
            const active = !result && i === currentStageNum && running;
            return (
              <div
                key={key}
                className={`flex items-center gap-1.5 px-3 py-1.5 rounded-xl text-xs font-black uppercase tracking-wider border transition-all ${
                  outcome === 'model'
                    ? 'bg-ok/10 text-ok border-ok/20'
                    : outcome === 'failed'
                    ? 'bg-danger/10 text-danger border-danger/20'
                    : outcome === 'external'
                    ? 'bg-warn/10 text-warn border-warn/20'
                    : outcome === 'floor'
                    ? 'bg-surface-raised text-ink-muted border-subtle'
                    : active
                    ? 'bg-accent/10 text-accent border-accent/30 animate-pulse'
                    : 'bg-surface text-ink-muted border-subtle'
                }`}
              >
                {result
                  ? <StageMark data={result.data as StageData} size={10} />
                  : active
                  ? <Loader2 size={10} className="animate-spin" />
                  : <Icon size={10} />}
                {label}
              </div>
            );
          })}
        </div>
        {running && (
          <div className="mt-4">
            <div className="w-full h-1 bg-surface rounded-full overflow-hidden">
              <div
                className="h-full bg-highlight transition-all duration-700 ease-out"
                style={{ width: `${progress}%` }}
              />
            </div>
          </div>
        )}
      </Card>

      {/* Input form */}
      <Card className="p-8 space-y-7">
        <div>
          <label className="text-xs font-black uppercase tracking-[0.25em] text-ink-muted mb-2 block">
            System / Product Description
          </label>
          <textarea
            value={system}
            onChange={e => setSystem(e.target.value)}
            placeholder="Describe the system or product to design and build — what it does, who it serves, and its key capabilities..."
            rows={4}
            className="w-full bg-surface border border-subtle rounded-2xl p-4 text-sm text-ink placeholder:text-ink-muted focus:outline-none focus:border-accent-2/50 resize-none font-mono"
          />
        </div>

        {/* Scale + Deployment */}
        <div className="grid grid-cols-1 @[440px]:grid-cols-2 gap-6">
          <div>
            <label className="text-xs font-black uppercase tracking-[0.25em] text-ink-muted mb-2 block">
              Scale
            </label>
            <div className="flex gap-2">
              {SCALES.map(s => (
                <button
                  key={s}
                  type="button"
                  onClick={() => setScale(s)}
                  className={`px-4 py-2 rounded-xl text-xs font-semibold transition-all ${
                    scale === s
                      ? 'bg-accent-2/20 text-accent-2 border border-accent-2/40'
                      : 'bg-surface text-ink-muted border border-subtle hover:text-ink'
                  }`}
                >
                  {s}
                </button>
              ))}
            </div>
          </div>

          <div>
            <label className="text-xs font-black uppercase tracking-[0.25em] text-ink-muted mb-2 block">
              Deployment Target
            </label>
            <div className="flex flex-wrap gap-2">
              {DEPLOYMENT_TARGETS.map(dt => (
                <button
                  key={dt}
                  type="button"
                  onClick={() => setDeploymentTarget(dt)}
                  className={`px-3 py-1.5 rounded-lg text-xs font-semibold transition-all ${
                    deploymentTarget === dt
                      ? 'bg-accent-2/20 text-accent-2 border border-accent-2/40'
                      : 'bg-surface text-ink-muted border border-subtle hover:text-ink'
                  }`}
                >
                  {dt}
                </button>
              ))}
            </div>
          </div>
          {/* §7 user design control — rigor (honored at run time) */}
          <div>
            <label className="text-xs font-black uppercase tracking-[0.25em] text-ink-muted mb-2 block">Rigor</label>
            <div className="flex flex-wrap gap-2">
              {(['standard', 'rigorous', 'exhaustive'] as const).map(r => (
                <button key={r} type="button" onClick={() => setRigor(r)}
                  className={`px-3 py-1.5 rounded-lg text-xs font-semibold transition-all ${
                    rigor === r ? 'bg-accent-2/20 text-accent-2 border border-accent-2/40' : 'bg-surface text-ink-muted border border-subtle hover:text-ink'}`}>
                  {r}
                </button>
              ))}
            </div>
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

        {/* Tech stack */}
        <div>
          <label className="text-xs font-black uppercase tracking-[0.25em] text-ink-muted mb-2 block">
            Technology Stack
          </label>
          <div className="flex flex-wrap gap-2 mb-3">
            {PRESET_STACKS.map(ps => (
              <button
                key={ps}
                type="button"
                onClick={() => { setTechStack(ps); setCustomStack(''); }}
                className={`px-3 py-1.5 rounded-lg text-xs font-semibold transition-all font-mono ${
                  techStack === ps && !customStack
                    ? 'bg-accent-2/20 text-accent-2 border border-accent-2/40'
                    : 'bg-surface text-ink-muted border border-subtle hover:text-ink'
                }`}
              >
                {ps}
              </button>
            ))}
          </div>
          <input
            value={customStack}
            onChange={e => setCustomStack(e.target.value)}
            placeholder="Or enter custom stack: e.g. Rust / Axum / SvelteKit / CockroachDB"
            className="w-full bg-surface border border-subtle rounded-xl p-3 text-sm text-ink placeholder:text-ink-muted focus:outline-none focus:border-accent-2/50 font-mono"
          />
          {effectiveStack && (
            <p className="text-xs font-mono text-accent-2 mt-1.5">
              → {effectiveStack}
            </p>
          )}
        </div>

        <SendOutside doors={['/api/v1/intelligence/design-dev']} />
        <div className="flex items-center gap-4 pt-2">
          <Button
            onClick={run}
            disabled={running || !system.trim()}
            className="flex items-center gap-2 bg-highlight text-accent-ink"
          >
            {running ? <Loader2 size={16} className="animate-spin" /> : <Code2 size={16} />}
            {running ? 'Running Design Pipeline...' : 'Run DDPIE — 9 Stages'}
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

      {/* Results */}
      {stageEvents.length > 0 && (
        <div className="space-y-3" ref={feedRef}>
          <div className="flex items-center justify-between">
            <h3 className="text-xs font-semibold text-ink-muted">
              Pipeline Output — {ranCount(stageEvents)} of {DDPIE_STAGES.length} stages ran
            </h3>
            {/* W1037 - the stack, scale and target the run was asked, not the form's as it stands */}
            <div className="flex items-center gap-3 text-xs font-mono text-ink-muted" data-testid="ddpie-ran-with">
              <span>{ranWith?.stack}</span>
              <span>·</span>
              <span className="uppercase">{ranWith?.scale}</span>
              <span>·</span>
              <span className="uppercase">{ranWith?.target}</span>
            </div>
          </div>

          {stageEvents.map((ev, i) => {
            const stageInfo = DDPIE_STAGES[(ev.data?.stage_num ?? i + 1) - 1];
            const StageIcon = stageInfo?.icon ?? Code2;
            return (
              <Card key={ev.data?.stage_num ?? i} className="p-0 overflow-hidden border-slate-800/80">
                <button
                  type="button"
                  onClick={() => setExpanded(expanded === i ? null : i)}
                  className="w-full flex items-center justify-between p-5 text-left hover:bg-surface-raised/30 transition-all"
                >
                  <div className="flex items-center gap-3">
                    <div className="w-8 h-8 rounded-xl bg-accent-2/10 flex items-center justify-center shrink-0">
                      <StageIcon size={14} className="text-accent-2" />
                    </div>
                    <div>
                      <p className="font-black text-ink text-sm">{ev.label}</p>
                      <p className="text-xs font-bold uppercase text-ink-muted mt-0.5 flex items-center gap-2">
                        Stage {ev.data?.stage_num} of {ev.data?.total ?? DDPIE_STAGES.length}
                        <StageBadge data={ev.data as StageData} />
                      </p>
                    </div>
                    <StageMark data={ev.data as StageData} className="ml-2" />
                  </div>
                  {expanded === i
                    ? <ChevronUp size={14} className="text-ink-muted shrink-0" />
                    : <ChevronDown size={14} className="text-ink-muted shrink-0" />}
                </button>
                {expanded === i && (
                  <div className="px-5 pb-6 border-t border-slate-800/50">
                    {stageOutcome(ev.data as StageData) === 'floor' && (
                      <p className="text-xs font-bold text-warn mt-4">{FLOOR_STAGE_NOTE}</p>
                    )}
                    <div className="mt-4">
                      <div className="text-sm text-ink-secondary leading-relaxed text-[12px] space-y-1" data-answer>
                        <RichText text={ev.content} />
                      </div>
                    </div>
                  </div>
                )}
              </Card>
            );
          })}

          {/* Complete banner */}
          {completeEvent && (
            <Card className="p-6 border-accent-2/30 bg-accent-2/5">
              <div className="flex items-center gap-3 mb-3">
                <Zap size={18} className="text-accent-2" />
                <h3 className="font-black text-accent-2 uppercase tracking-widest text-sm">
                  Design & Development Pipeline Finished
                </h3>
              </div>
              <p className="text-sm text-ink-secondary leading-relaxed">
                {completeEvent.content}
              </p>
              <div className="flex items-center gap-3 mt-3 text-xs font-mono text-ink-muted">
                <span>Stack: {(completeEvent.data as any)?.tech_stack ?? ranWith?.stack}</span>
                <span>·</span>
                <span>Scale: {(completeEvent.data as any)?.scale ?? ranWith?.scale}</span>
                <span>·</span>
                <span>Stages: {(completeEvent.data as any)?.stages_completed ?? '—'} of {DDPIE_STAGES.length} ran</span>
              </div>
            </Card>
          )}

          {running && (
            <div className="flex items-center gap-2 p-4 text-ink-muted">
              <Loader2 size={14} className="animate-spin" />
              <span className="text-xs font-bold">Generating next stage...</span>
            </div>
          )}
        </div>
      )}
    </div>
  );
};
