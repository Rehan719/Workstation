import { SendOutside } from '../../components/SendOutside';   // FU-9752 - the person's own tick, for this one request
import { aguiPost } from '../../lib/agui';   // W3314 - the one AG-UI client (W1008's one reader, now with resume and stop)
import { RunKept } from '../../components/RunKept';   // G160 (P17.16) - the page says its run is kept
import React, { useState, useRef, useEffect } from 'react';
import { Card, Button } from '@workstation/ui';
import {
  BookOpen, Loader2, Circle, AlertCircle,
  ChevronDown, ChevronUp, FileText, PenLine, Search,
  Quote, Star, BookMarked, Send, Zap, Square,
} from 'lucide-react';
import { StageMark, StageBadge, stageOutcome, isStageResult, ranCount, FLOOR_STAGE_NOTE, type StageData } from '../../components/StageOutcome';
import { RichText } from '../../components/RichText';   // W2701 - a floor or model answer is drawn clean, never raw markdown or the floor's own notes

// ── Types ─────────────────────────────────────────────────────────────────────

interface APEvent {
  stage: string;
  label: string;
  content: string;
  data?: Record<string, any>;
}

//  W1008 - the stream reader is one for the five pages that each carried a copy: lib/agui.ts from W3314

// ── Constants ─────────────────────────────────────────────────────────────────

const APIE_STAGES = [
  { key: 'source_discovery',       label: 'Source Discovery',        icon: Search },
  { key: 'argument_architecture',  label: 'Argument Architecture',   icon: PenLine },
  { key: 'structural_outline',     label: 'Structural Outline',      icon: FileText },
  { key: 'draft_synthesis',        label: 'Draft Synthesis',         icon: BookOpen },
  { key: 'evidence_weaving',       label: 'Evidence & Citation',     icon: Quote },
  { key: 'peer_review_simulation', label: 'Peer Review',             icon: Star },
  { key: 'revision_intelligence',  label: 'Revision Intelligence',   icon: PenLine },
  { key: 'integrity_audit',        label: 'Integrity Audit',         icon: BookMarked },
  { key: 'publication_readiness',  label: 'Publication Readiness',   icon: Send },
];

const GENRES = ['academic paper', 'thesis', 'book chapter', 'policy brief', 'literature review', 'essay'];
const CITATION_STYLES = ['APA', 'MLA', 'Chicago', 'IEEE', 'Harvard', 'Vancouver'];
const DOMAINS = ['science', 'law', 'religion', 'education', 'care', 'career', 'philosophy', 'history', 'economics'];

// ── Component ─────────────────────────────────────────────────────────────────

export const AuthorshipEngine: React.FC = () => {
  const [topic, setTopic] = useState('');
  const [genre, setGenre] = useState('academic paper');
  const [domain, setDomain] = useState('science');
  const [audience, setAudience] = useState('academic peers');
  const [citationStyle, setCitationStyle] = useState('APA');
  const [wordCount, setWordCount] = useState('8000');
  const [rigor, setRigor] = useState<'standard' | 'rigorous' | 'exhaustive'>('standard');   // §7 user design control
  const [running, setRunning] = useState(false);
  //  W3314 (AP-15) - the run's stop: aborting it ends the read and asks the server to stop the run
  const stopRef = useRef<AbortController | null>(null);
  const stopRun = () => { stopRef.current?.abort(); stopRef.current = null; setRunning(false); };
  const [events, setEvents] = useState<APEvent[]>([]);
  const [error, setError] = useState('');
  //  W1036 - which stages' cards are open, by stage number. One index held one card, so "Expand All" opened the
  //  first and left the other eight shut
  const [open, setOpen] = useState<Set<number>>(new Set());
  const feedRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (feedRef.current) feedRef.current.scrollTop = feedRef.current.scrollHeight;
  }, [events]);

  const run = async () => {
    if (!topic.trim()) return;
    setRunning(true);
    setEvents([]);
    setError('');
    setOpen(new Set());

    const ctl = new AbortController();
    stopRef.current = ctl;
    await aguiPost<APEvent>(
      '/api/v1/intelligence/authorship',
      { topic, genre, domain, audience, citation_style: citationStyle, word_count: wordCount, rigor },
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
  const byNum = new Map(stageEvents.map(ev => [ev.data?.stage_num as number, ev]));
  const completeEvent = events.find(ev => ev.stage === 'complete');
  const currentStageNum = stageEvents.length;
  const progress = Math.min(100, Math.round((currentStageNum / APIE_STAGES.length) * 100));
  const numOf = (ev: APEvent, i: number): number => (ev.data?.stage_num as number | undefined) ?? i + 1;
  const allOpen = stageEvents.length > 0 && stageEvents.every((ev, i) => open.has(numOf(ev, i)));
  const toggle = (n: number) => setOpen(prev => {
    const next = new Set(prev);
    if (!next.delete(n)) next.add(n);
    return next;
  });

  return (
    <div className="space-y-10 pb-24">
      {/* Header */}
      <header>
        <p className="text-xs font-black uppercase tracking-[0.3em] text-accent mb-2">
          Intelligence Engine · APIE
        </p>
        <h1 className="text-4xl @[640px]:text-5xl font-black tracking-tight text-ink uppercase italic">
          Authorship Intelligence
        </h1>
        <p className="text-ink-muted font-bold mt-2 max-w-2xl leading-relaxed">
          9-stage Scholarship & Authorship pipeline — from source discovery through peer review simulation,
          revision intelligence, and publication readiness. Each stage is one structured prompt through the
          in-house gateway, and each card says what served it. No cognitive lenses or MJM run here.
        </p>
      </header>

      {/* Stage tracker */}
      <Card className="p-6">
        <div className="flex items-center justify-between mb-5">
          <h3 className="text-xs font-semibold text-ink-muted">
            9-Stage Authorship Pipeline
          </h3>
          {running && (
            <span className="text-xs font-semibold text-accent animate-pulse">
              {progress}% returned
            </span>
          )}
        </div>
        <div className="flex gap-2 flex-wrap">
          {APIE_STAGES.map(({ key, label, icon: Icon }, i) => {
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
                    ? 'bg-accent-2/10 text-accent-2 border-accent-2/30 animate-pulse'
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
                className="h-full bg-accent transition-all duration-700 ease-out"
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
            Topic / Thesis / Research Question
          </label>
          <textarea
            value={topic}
            onChange={e => setTopic(e.target.value)}
            placeholder="State your scholarly topic, thesis, or central research question in detail..."
            rows={4}
            className="w-full bg-surface border border-subtle rounded-2xl p-4 text-sm text-ink placeholder:text-ink-muted focus:outline-none focus:border-accent/50 resize-none"
          />
        </div>

        <div className="grid grid-cols-1 @[440px]:grid-cols-2 gap-6">
          {/* Genre */}
          <div>
            <label className="text-xs font-black uppercase tracking-[0.25em] text-ink-muted mb-2 block">
              Genre
            </label>
            <div className="flex flex-wrap gap-2">
              {GENRES.map(g => (
                <button
                  key={g}
                  type="button"
                  onClick={() => setGenre(g)}
                  className={`px-3 py-1.5 rounded-lg text-xs font-semibold transition-all ${
                    genre === g
                      ? 'bg-accent/20 text-accent border border-accent/40'
                      : 'bg-surface text-ink-muted border border-subtle hover:text-ink'
                  }`}
                >
                  {g}
                </button>
              ))}
            </div>
          </div>

          {/* Citation style */}
          <div>
            <label className="text-xs font-black uppercase tracking-[0.25em] text-ink-muted mb-2 block">
              Citation Style
            </label>
            <div className="flex flex-wrap gap-2">
              {CITATION_STYLES.map(cs => (
                <button
                  key={cs}
                  type="button"
                  onClick={() => setCitationStyle(cs)}
                  className={`px-3 py-1.5 rounded-lg text-xs font-semibold transition-all ${
                    citationStyle === cs
                      ? 'bg-accent/20 text-accent border border-accent/40'
                      : 'bg-surface text-ink-muted border border-subtle hover:text-ink'
                  }`}
                >
                  {cs}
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
                    rigor === r ? 'bg-accent/20 text-accent border border-accent/40' : 'bg-surface text-ink-muted border border-subtle hover:text-ink'}`}>
                  {r}
                </button>
              ))}
            </div>
          </div>
        </div>

        {/* Domain + extras */}
        <div className="grid grid-cols-1 @[440px]:grid-cols-3 gap-6">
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
                  className={`px-2.5 py-1 rounded-lg text-xs font-semibold transition-all ${
                    domain === d
                      ? 'bg-accent/20 text-accent border border-accent/40'
                      : 'bg-surface text-ink-muted border border-subtle hover:text-ink'
                  }`}
                >
                  {d}
                </button>
              ))}
            </div>
          </div>

          <div>
            <label className="text-xs font-black uppercase tracking-[0.25em] text-ink-muted mb-2 block">
              Target Audience
            </label>
            <input
              value={audience}
              onChange={e => setAudience(e.target.value)}
              placeholder="e.g. academic peers, policymakers..."
              className="w-full bg-surface border border-subtle rounded-xl p-3 text-sm text-ink placeholder:text-ink-muted focus:outline-none focus:border-accent/50"
            />
          </div>

          <div>
            <label className="text-xs font-black uppercase tracking-[0.25em] text-ink-muted mb-2 block">
              Target Word Count
            </label>
            <input
              value={wordCount}
              onChange={e => setWordCount(e.target.value)}
              placeholder="e.g. 8000"
              className="w-full bg-surface border border-subtle rounded-xl p-3 text-sm text-ink placeholder:text-ink-muted focus:outline-none focus:border-accent/50"
            />
          </div>
        </div>

        <SendOutside doors={['/api/v1/intelligence/authorship']} />
        <div className="flex items-center gap-4 pt-2">
          <Button
            onClick={run}
            disabled={running || !topic.trim()}
            className="flex items-center gap-2 bg-accent text-accent-ink"
          >
            {running ? <Loader2 size={16} className="animate-spin" /> : <BookOpen size={16} />}
            {running ? 'Running Authorship Pipeline...' : 'Run APIE — 9 Stages'}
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
              Pipeline Output — {ranCount(stageEvents)} of {APIE_STAGES.length} stages ran
            </h3>
            {stageEvents.length > 0 && (
              <button
                type="button"
                onClick={() => setOpen(allOpen ? new Set() : new Set(stageEvents.map(numOf)))}
                className="text-xs font-semibold text-ink-muted hover:text-accent transition-colors"
              >
                {allOpen ? 'Collapse All' : 'Expand All'}
              </button>
            )}
          </div>

          {stageEvents.map((ev, i) => {
            const num = numOf(ev, i);
            const stageInfo = APIE_STAGES[num - 1];
            const StageIcon = stageInfo?.icon ?? FileText;
            return (
              <Card key={ev.data?.stage_num ?? i} className="p-0 overflow-hidden border-slate-800/80">
                <button
                  type="button"
                  onClick={() => toggle(num)}
                  aria-expanded={open.has(num)}
                  className="w-full flex items-center justify-between p-5 text-left hover:bg-surface-raised/30 transition-all"
                >
                  <div className="flex items-center gap-3">
                    <div className="w-8 h-8 rounded-xl bg-accent/10 flex items-center justify-center shrink-0">
                      <StageIcon size={14} className="text-accent" />
                    </div>
                    <div>
                      <p className="font-black text-ink text-sm">{ev.label}</p>
                      <p className="text-xs font-bold uppercase text-ink-muted mt-0.5 flex items-center gap-2">
                        Stage {ev.data?.stage_num} of {ev.data?.total ?? APIE_STAGES.length}
                        <StageBadge data={ev.data as StageData} />
                      </p>
                    </div>
                    <StageMark data={ev.data as StageData} className="ml-2" />
                  </div>
                  {open.has(num)
                    ? <ChevronUp size={14} className="text-ink-muted shrink-0" />
                    : <ChevronDown size={14} className="text-ink-muted shrink-0" />}
                </button>
                {open.has(num) && (
                  <div className="px-5 pb-6 border-t border-slate-800/50">
                    {stageOutcome(ev.data as StageData) === 'floor' && (
                      <p className="text-xs font-bold text-warn mt-4">{FLOOR_STAGE_NOTE}</p>
                    )}
                    <div className="mt-4 prose prose-invert prose-sm max-w-none">
                      <div className="text-sm text-ink-secondary leading-relaxed space-y-1" data-answer>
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
            <Card className="p-6 border-accent/30 bg-accent/5">
              <div className="flex items-center gap-3 mb-3">
                <Zap size={18} className="text-accent" />
                <h3 className="font-black text-accent uppercase tracking-widest text-sm">
                  Authorship Pipeline Finished
                </h3>
              </div>
              <p className="text-sm text-ink-secondary leading-relaxed">
                {completeEvent.content} — {(completeEvent.data as any)?.genre ?? genre} ·{' '}
                {(completeEvent.data as any)?.citation_style ?? citationStyle}
              </p>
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
