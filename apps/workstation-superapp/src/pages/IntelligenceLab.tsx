import { aguiPost } from '../lib/agui';   // W3314 - the one AG-UI client (W1008's one reader, now with resume and stop)
import { RunKept } from '../components/RunKept';   // G160 (P17.16) - the page says its run is kept
import React, { useState, useRef, useEffect } from 'react';
import { DOMAINS as CANON_DOMAINS } from '../lib/taxonomy';
import { Card, Button } from '@workstation/ui';
import {
  TrendingUp, Microscope, Loader2, Circle,
  AlertCircle, Brain, Zap, ChevronDown, ChevronUp, Square,
} from 'lucide-react';
import { StageMark, StageBadge, stageOutcome, isStageResult, ranCount, FLOOR_STAGE_NOTE, type StageData } from '../components/StageOutcome';
import { RichText } from '../components/RichText';   // W2701 - a floor or model answer is drawn clean, never raw markdown or the floor's own notes

// ── SSE helper ────────────────────────────────────────────────────────────────

interface IntelEvent {
  stage: string;
  label: string;
  content: string;
  data?: Record<string, any>;
}

//  W1008 - the stream reader is one for the five pages that each carried a copy: lib/agui.ts from W3314

// ── Stage display ─────────────────────────────────────────────────────────────

const BDP_STAGES = [
  'Market Analysis', 'Value Proposition', 'Customer Discovery',
  'Business Model', 'Go-to-Market', 'Financial Modelling',
  'Risk & Resilience', 'Executive Summary',
];

const SPI_STAGES = [
  'Problem Formulation', 'Literature Synthesis', 'Hypothesis Generation',
  'Methodology Design', 'Data Strategy', 'Validation Plan',
  'Impact Assessment', 'Dissemination Plan',
];

// ── Component ─────────────────────────────────────────────────────────────────

export const IntelligenceLab: React.FC = () => {
  const [mode, setMode] = useState<'bdp' | 'spi'>('bdp');
  const [input, setInput] = useState('');
  const [domain, setDomain] = useState('enterprise');
  // §7 user design control — reconfigure the engine's behaviour (honored at run time)
  const [rigor, setRigor] = useState<'standard' | 'rigorous' | 'exhaustive'>('standard');
  const [focus, setFocus] = useState('');
  const [running, setRunning] = useState(false);
  //  W3314 (AP-15) - the run's stop: aborting it ends the read and asks the server to stop the run
  const stopRef = useRef<AbortController | null>(null);
  const stopRun = () => { stopRef.current?.abort(); stopRef.current = null; setRunning(false); };
  const [events, setEvents] = useState<IntelEvent[]>([]);
  const [error, setError] = useState('');
  const [expanded, setExpanded] = useState<number | null>(null);
  const feedRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (feedRef.current) feedRef.current.scrollTop = feedRef.current.scrollHeight;
  }, [events]);

  const isBDP = mode === 'bdp';
  const stageNames = isBDP ? BDP_STAGES : SPI_STAGES;

  const run = async () => {
    if (!input.trim()) return;
    setRunning(true);
    setEvents([]);
    setError('');
    setExpanded(null);

    const url = `/api/v1/intelligence/${mode}`;
    const body = { challenge: input, domain, rigor, focus };

    const ctl = new AbortController();
    stopRef.current = ctl;
    await aguiPost<IntelEvent>(url, body,
      ev => setEvents(prev => [...prev, ev]),
      () => setRunning(false),
      e => { setError(e); setRunning(false); },
      { signal: ctl.signal },
    );
  };

  // W479 (FU-121) — only stage RESULT events count as stages (they carry a stage number); the
  // framing events (init, config, *_start, complete) used to be counted, giving "Stage 17 of 8".
  const stageEvents = events.filter(isStageResult);
  const byNum = new Map(stageEvents.map(ev => [ev.data?.stage_num as number, ev]));
  const completeEvent = events.find(ev => ev.stage === 'complete');
  const currentStageNum = stageEvents.length;
  const progress = Math.min(100, Math.round((currentStageNum / stageNames.length) * 100));

  const DOMAINS = ['enterprise', ...CANON_DOMAINS];   // §17.1 (W321)

  return (
    <div className="space-y-10 pb-24">
      <header>
        <p className="text-xs font-black uppercase tracking-[0.3em] text-accent-2 mb-2">
          Intelligence Engines
        </p>
        <h1 className="text-4xl @[640px]:text-5xl font-black tracking-tight text-ink uppercase italic">
          Intelligence Lab
        </h1>
        <p className="text-ink-muted font-bold mt-2 max-w-xl leading-relaxed">
          {isBDP
            ? 'Business Development Process: 8 stages, each one structured prompt through the in-house gateway. Each card says what served it.'
            : 'Scientific Process Intelligence: 8 stages from problem formulation to dissemination, each one structured prompt through the in-house gateway. Each card says what served it.'}
        </p>
      </header>

      {/* Mode toggle */}
      <div className="flex gap-3">
        <button
          type="button"
          onClick={() => { setMode('bdp'); setEvents([]); setError(''); }}
          className={`flex items-center gap-2 px-5 py-3 rounded-2xl font-black text-sm uppercase tracking-wide transition-all ${
            isBDP
              ? 'bg-accent-2/20 text-accent-2 border border-accent-2/40'
              : 'bg-surface text-ink-muted border border-subtle hover:text-ink'
          }`}
        >
          <TrendingUp size={16} />
          Business Dev (BDP)
        </button>
        <button
          type="button"
          onClick={() => { setMode('spi'); setEvents([]); setError(''); }}
          className={`flex items-center gap-2 px-5 py-3 rounded-2xl font-black text-sm uppercase tracking-wide transition-all ${
            !isBDP
              ? 'bg-accent-2/20 text-accent-2 border border-accent-2/40'
              : 'bg-surface text-ink-muted border border-subtle hover:text-ink'
          }`}
        >
          <Microscope size={16} />
          Science (SPI)
        </button>
      </div>

      {/* Stage tracker */}
      <Card className="p-6">
        <div className="flex items-center justify-between mb-4">
          <h3 className="text-xs font-semibold text-ink-muted">
            8-Stage Pipeline
          </h3>
          {running && (
            <span className="text-xs font-black text-accent-2 uppercase tracking-widest">
              {progress}% returned
            </span>
          )}
        </div>
        <div className="flex gap-2 flex-wrap">
          {stageNames.map((name, i) => {
            const result = byNum.get(i + 1);
            const outcome = result ? stageOutcome(result.data as StageData) : null;
            const active = !result && i === currentStageNum && running;
            return (
              <div
                key={name}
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
                    ? 'bg-accent-2/10 text-accent-2 border-accent-2/30 animate-pulse'
                    : 'bg-surface text-ink-muted border-subtle'
                }`}
              >
                {result ? <StageMark data={result.data as StageData} size={10} /> : active ? <Loader2 size={10} className="animate-spin" /> : <Circle size={10} />}
                {name}
              </div>
            );
          })}
        </div>
      </Card>

      {/* Input */}
      <Card className="p-8 space-y-6">
        <div>
          <label className="text-xs font-black uppercase tracking-[0.25em] text-ink-muted mb-2 block">
            {isBDP ? 'Business Challenge / Opportunity' : 'Research Question / Scientific Problem'}
          </label>
          <textarea
            value={input}
            onChange={e => setInput(e.target.value)}
            placeholder={
              isBDP
                ? 'Describe your business challenge, opportunity, or venture concept...'
                : 'State your research question, hypothesis to investigate, or scientific problem...'
            }
            rows={4}
            className="w-full bg-surface border border-subtle rounded-2xl p-4 text-sm text-ink placeholder:text-ink-muted focus:outline-none focus:border-accent-2/50 resize-none"
          />
        </div>

        <div>
          <label className="text-xs font-black uppercase tracking-[0.25em] text-ink-muted mb-2 block">Domain</label>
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

        {/* §7 user design control — reconfigure the engine before running */}
        <div className="grid grid-cols-1 @[560px]:grid-cols-2 gap-4">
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
          <div>
            <label className="text-xs font-black uppercase tracking-[0.25em] text-ink-muted mb-2 block">Focus lens <span className="text-ink-muted normal-case font-bold">(optional)</span></label>
            <input value={focus} onChange={e => setFocus(e.target.value)}
              placeholder="e.g. unit economics + compliance"
              className="w-full bg-surface border border-subtle rounded-lg px-3 py-1.5 text-xs text-ink placeholder:text-ink-muted focus:outline-none focus:border-accent-2/50" />
          </div>
        </div>

        <div className="flex items-center gap-4 pt-2">
          <Button
            onClick={run}
            disabled={running || !input.trim()}
            className="flex items-center gap-2"
          >
            {running ? <Loader2 size={16} className="animate-spin" /> : <Brain size={16} />}
            {running ? 'Running Intelligence Pipeline...' : `Run ${isBDP ? 'BDP' : 'SPI'} Engine`}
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

      {/* Results: accordion per stage */}
      {stageEvents.length > 0 && (
        <div className="space-y-3" ref={feedRef}>
          <h3 className="text-xs font-semibold text-ink-muted">
            Analysis Results — {ranCount(stageEvents)} of {stageNames.length} stages ran
          </h3>
          {stageEvents.map((ev, i) => (
            <Card key={ev.data?.stage_num ?? i} className="p-0 overflow-hidden">
              <button
                type="button"
                onClick={() => setExpanded(expanded === i ? null : i)}
                className="w-full flex items-center justify-between p-5 text-left hover:bg-surface-raised/30 transition-all"
              >
                <div className="flex items-center gap-3">
                  <StageMark data={ev.data as StageData} />
                  <div>
                    <p className="font-black text-ink text-sm">{ev.label}</p>
                    <p className="text-xs font-bold uppercase text-ink-muted mt-0.5 flex items-center gap-2">
                      Stage {ev.data?.stage_num} of {ev.data?.total ?? stageNames.length}
                      <StageBadge data={ev.data as StageData} />
                    </p>
                  </div>
                </div>
                {expanded === i ? (
                  <ChevronUp size={14} className="text-ink-muted shrink-0" />
                ) : (
                  <ChevronDown size={14} className="text-ink-muted shrink-0" />
                )}
              </button>
              {expanded === i && (
                <div className="px-5 pb-5 border-t border-slate-800/50">
                  {stageOutcome(ev.data as StageData) === 'floor' && (
                    <p className="text-xs font-bold text-warn mt-4">{FLOOR_STAGE_NOTE}</p>
                  )}
                  <div className="text-sm text-ink-secondary leading-relaxed mt-4 space-y-1" data-answer>
                    <RichText text={ev.content} />
                  </div>
                </div>
              )}
            </Card>
          ))}

          {/* Executive summary / complete */}
          {completeEvent && (
            <Card className="p-6 border-accent/20 bg-accent/5">
              <div className="flex items-center gap-3 mb-4">
                <Zap size={18} className="text-accent" />
                <h3 className="font-black text-accent uppercase tracking-widest text-sm">
                  {completeEvent.label}
                </h3>
              </div>
              <div className="text-sm text-ink-secondary leading-relaxed space-y-1" data-answer>
                <RichText text={completeEvent.content} />
              </div>
            </Card>
          )}

          {/* Still streaming */}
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
