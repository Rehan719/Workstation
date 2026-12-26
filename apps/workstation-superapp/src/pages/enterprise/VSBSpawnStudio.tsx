import React, { useState, useRef, useEffect } from 'react';
import { aguiPost } from '../../lib/agui';   // W3314 - the one AG-UI client (W1008's one reader, now with resume and stop)
import { RunKept } from '../../components/RunKept';   // G160 (P17.16) - the page says its run is kept
import { provenanceBadge, provenanceMapBadge, provenanceMapFromTrace } from '../../lib/api';
import { errorMessage } from '../../lib/api';   // W1025 - a failure said as what it was
import { ReadFailures, useReadFailures, describeReadFailure, silenceIsRight } from '../../components/ReadFailures';   // W928, W960
import { DOMAINS as CANON_DOMAINS, domainLabel } from '../../lib/taxonomy';   // W735 (FU-831): domainLabel
import { useNavigate } from 'react-router-dom';
import axios from 'axios';
import { Card, Button } from '@workstation/ui';
import {
  Sparkles, Loader2, CheckCircle2, Circle, AlertCircle,
  Brain, Dna, Bot, ShieldCheck, ChevronRight, ListTree, Clock,
  RefreshCw, Network, Play, FileText, Square,
} from 'lucide-react';

//  W1008 - the stream reader is one for the five pages that each carried a copy: lib/agui.ts from W3314

// ── Types ─────────────────────────────────────────────────────────────────────

interface SpawnEvent {
  stage: string;
  label: string;
  content: string;
  data?: Record<string, any>;
}

interface VSBEntity {
  vsb_id: string;
  name: string;
  domain: string;
  status: string;
  stage: string;
  created_at: string;
  has_board?: boolean;
  entity_type?: string;
  business_plan_scope?: string;
}

interface Director { id?: string; title?: string; name?: string }
interface VSBDetail extends VSBEntity {
  challenge?: string;
  board?: { chief?: { title?: string }; directors?: Director[]; governance?: string };
  economy?: { entity_type?: string; entity_name?: string; currency?: string };
  no_company_formed?: string;   // W1757 (M19) - the server's sentence, given at the entity's read
  business_plan_scope?: string;
  native_swarm?: { cascade_id: string; name: string; org: string[]; stages: string[] };
}
interface VSBDeliverable { id: string; type: string; title: string; served_by?: string; versions?: number }
interface SwarmRunResult {
  stages: number; any_external: boolean;
  trace: { step: number; role: string; served_by: string; output: string }[];
}
interface OrchRun {
  cascade: { step: number; tier: string; verified: boolean | null; basis?: string | null; checks?: string }[];   // W461 three-state; W481 check kind
  validation: { verified_stages: number; assessable_stages?: number; stages: number;
    validated: boolean | null; validated_basis?: string };                 // W481 — null = not assessable
  governance: { status: string };
  digital_twin: { projection?: { projected?: number; current?: number; formula?: string; note?: string; of?: string;
    compared_with_current?: string } };
}

// ── Stage config ──────────────────────────────────────────────────────────────

const STAGE_META: Record<string, { icon: React.FC<any>; color: string }> = {
  init:               { icon: Sparkles,    color: 'text-accent' },
  cognitive:          { icon: Brain,       color: 'text-violet-400' },
  // W489 — not a tick: the cascade returns literals, so a green check would report a pass nothing earned
  cognitive_complete: { icon: ListTree,    color: 'text-ink-muted' },
  mjm:                { icon: ListTree,    color: 'text-accent-2' },
  mjm_complete:       { icon: ListTree,    color: 'text-ink-muted' },
  gaas:               { icon: ShieldCheck, color: 'text-info' },
  gaas_complete:      { icon: CheckCircle2,color: 'text-ok' },
  ceo_strategy:       { icon: Bot,         color: 'text-accent' },
  // W670 (ledger v16 R2.7) — these three ticked green whatever happened. The neutral icon is the default;
  // the feed below ticks ceo_complete and genome_complete only when the event's own data says it was earned.
  ceo_complete:       { icon: ListTree,    color: 'text-ink-muted' },
  genome:             { icon: Dna,         color: 'text-pink-400' },
  genome_complete:    { icon: ListTree,    color: 'text-ink-muted' },
  swarm:              { icon: Bot,         color: 'text-orange-400' },
  swarm_complete:     { icon: ListTree,    color: 'text-ink-muted' },
  complete:           { icon: Sparkles,    color: 'text-accent' },
  error:              { icon: AlertCircle, color: 'text-danger' },
};
const STAGE_EARNED = { icon: CheckCircle2 as React.FC<any>, color: 'text-ok' };

// ── Component ─────────────────────────────────────────────────────────────────

export const VSBSpawnStudio: React.FC = () => {
  const [challenge, setChallenge] = useState('');
  const [domain, setDomain] = useState('enterprise');
  const [scope, setScope] = useState('build');
  const [spawning, setSpawning] = useState(false);
  //  W3314 (AP-15) - the run's stop: aborting it ends the read and asks the server to stop the run
  const stopRef = useRef<AbortController | null>(null);
  const stopRun = () => { stopRef.current?.abort(); stopRef.current = null; setSpawning(false); };
  const [events, setEvents] = useState<SpawnEvent[]>([]);
  const [error, setError] = useState('');
  const [entities, setEntities] = useState<VSBEntity[]>([]);
  const [entityFilter, setEntityFilter] = useState('');
  const [showAllEntities, setShowAllEntities] = useState(false);
  const [loadingEntities, setLoadingEntities] = useState(false);
  const navigate = useNavigate();
  const [selected, setSelected] = useState<string | null>(null);
  const [detail, setDetail] = useState<Record<string, VSBDetail>>({});
  const [orch, setOrch] = useState<Record<string, OrchRun>>({});
  const [orchBusy, setOrchBusy] = useState<string | null>(null);
  //  W1039 - each failure is said where it happened: the list's in the list, an entity's in its own panel. All
  //  three were said at the Genesis form above, the list beneath it saying "No VSB entities yet" and an entity
  //  whose read had failed saying "Loading org…" for as long as the page was open
  const [listFailed, setListFailed] = useState('');
  const [detailFailed, setDetailFailed] = useState<Record<string, string>>({});
  const [orchFailed, setOrchFailed] = useState<Record<string, string>>({});
  const without = (rec: Record<string, string>, key: string): Record<string, string> => {
    const rest = { ...rec };
    delete rest[key];
    return rest;
  };
  const feedRef = useRef<HTMLDivElement>(null);

  const fetchEntities = async () => {
    setLoadingEntities(true);
    try {
      const r = await axios.get('/api/v1/vsb');
      setEntities(r.data.entities ?? []);
      setListFailed('');
    } catch (e) {
      //  W960 (FU-1181) - an empty list read as "no entities yet" when the read had failed
      setListFailed(`The entities could not be read, so the list is not what is there: ${describeReadFailure(e)}`);
    }
    setLoadingEntities(false);
  };

  const openDetail = async (vsbId: string) => {
    setSelected(prev => (prev === vsbId ? null : vsbId));
    if (!detail[vsbId]) {
      setDetailFailed(prev => without(prev, vsbId));
      try {
        const r = await axios.get(`/api/v1/vsb/${vsbId}`);
        setDetail(prev => ({ ...prev, [vsbId]: r.data }));
      } catch (e) {
        //  W329; W1025 - it guessed between two; W1039 - said in the entity's own panel
        setDetailFailed(prev => ({ ...prev, [vsbId]: `Could not load ${vsbId}: ${errorMessage(e)}` }));
      }
    }
  };
  const orchestrateVsb = async (vsbId: string) => {
    setOrchBusy(vsbId);
    setOrchFailed(prev => without(prev, vsbId));
    try {
      const r = await axios.post('/api/v1/transformation/orchestrate', { scope: vsbId /* W812 (FU-1153): no owner is sent - the server takes the entity plan's own */ });
      setOrch(prev => ({ ...prev, [vsbId]: r.data }));
    } catch (e: any) {
      //  W329; W1025 - by its reason, not its status; W1039 - said under the entity's own button
      setOrchFailed(prev => ({ ...prev, [vsbId]: `Orchestration failed: ${errorMessage(e)}` }));
    }
    setOrchBusy(null);
  };

  useEffect(() => { fetchEntities(); }, []);

  useEffect(() => {
    if (feedRef.current) {
      feedRef.current.scrollTop = feedRef.current.scrollHeight;
    }
  }, [events]);

  const handleSpawn = async () => {
    if (!challenge.trim()) return;
    setSpawning(true);
    setEvents([]);
    setError('');

    const ctl = new AbortController();
    stopRef.current = ctl;
    await aguiPost<SpawnEvent>(
      '/api/v1/vsb/spawn',
      { challenge, domain, scope, owner_id: 'default' },
      (ev) => setEvents(prev => [...prev, ev]),
      () => {
        setSpawning(false);
        fetchEntities();
      },
      (e) => { setError(e); setSpawning(false); },
      { signal: ctl.signal },
    );
  };

  //  P3.30 r5 (Owner ruling 2026-10-11) - the page's door now leads to Genesis. The words travel through
  //  the same session seed DomainTool and My Work use (read once by GenesisJourney), never through the URL.
  const continueInGenesis = () => {
    if (!challenge.trim()) return;
    const sid = `seed_${Date.now().toString(36)}`;
    try { sessionStorage.setItem(`ws_genesis_${sid}`, JSON.stringify({ title: '', domain, input: challenge, output: '' })); } catch { silenceIsRight('the seed handed to the Genesis journey is browser storage is a per-browser convenience that nothing else depends on')(); }
    const d = (CANON_DOMAINS as readonly string[]).includes(domain) ? `&domain=${encodeURIComponent(domain)}` : '';
    navigate(`/genesis?seed=${sid}${d}`);
  };

  const DOMAINS = ['enterprise', ...CANON_DOMAINS];   // §17.1 (W321) — canonical + the general workspace
  const SCOPES  = ['concept', 'build', 'commercialise'];

  return (
    <div className="space-y-10 pb-24">
      <header>
        <p className="text-xs font-black uppercase tracking-[0.3em] text-accent mb-2">VSB Enterprises</p>
        <h1 className="text-4xl @[640px]:text-5xl font-black tracking-tight text-ink uppercase italic">
          VSB Spawn Studio
        </h1>
        <p className="text-ink-muted font-bold mt-2 max-w-xl leading-relaxed">
          Spawn a Virtual Sovereign Business from a challenge. Runs the pipeline:
          Six Cognitive Engines → MJM → GaaS → CEO Strategy → Genome.
        </p>
        {/* W489 (sweep S2.0, C3) — the header claimed nine cognitive engines over a cascade that runs
            six, each returning a fixed marker, with MJM re-running the same six. The three meta engines
            were planned work then and were BUILT by P3.13 — they compute or refuse with a stated
            basis. They are still not in this pipeline, because they are regulative and the spawn path
            runs the cascade, so the page says what runs here rather than what exists. The two cascade
            rows still carry no green tick for a literal. */}
        <p className="text-xs text-ink-muted font-bold mt-2 max-w-xl leading-relaxed" data-testid="spawn-pipeline-basis">
          The six engines return fixed markers rather than reading your challenge, and MJM re-runs the same six.
          Three meta engines (Niyyah, Tafakkur, Tawazun) now compute — a quorum counted from real
          signatures, drift against a recorded baseline, and a Pareto frontier — but this pipeline does
          not call them: they regulate clearance, not spawning.
        </p>
        {/* P3.30 r5 (Owner ruling 2026-10-11) - one door establishes an enterprise: Genesis. This page's own
            pipeline is no longer started from here; the button carries what was typed to Genesis. */}
        <p className="text-xs text-warn font-bold mt-2 max-w-xl leading-relaxed" data-testid="spawn-one-door">
          Enterprises are now established in Genesis, the one door (Owner ruling 2026-10-11). This page no
          longer creates one: the button below takes what you wrote to Genesis. The pipeline described above
          is kept on the server and is not started from this page. Entities already spawned stay listed below.
        </p>
      </header>

      {/* Input form */}
      <Card className="p-8 space-y-6">
        <div>
          <label className="text-xs font-black uppercase tracking-[0.25em] text-ink-muted mb-2 block">
            Challenge / Business Concept
          </label>
          <textarea
            value={challenge}
            onChange={e => setChallenge(e.target.value)}
            placeholder="Describe the business challenge or opportunity you want to address..."
            rows={4}
            className="w-full bg-surface border border-subtle rounded-2xl p-4 text-sm text-ink placeholder:text-ink-muted focus:outline-none focus:border-accent/50 resize-none"
          />
        </div>

        <div className="flex flex-wrap gap-6">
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
            <label className="text-xs font-black uppercase tracking-[0.25em] text-ink-muted mb-2 block">Scope</label>
            <div className="flex gap-2">
              {SCOPES.map(s => (
                <button
                  key={s}
                  type="button"
                  onClick={() => setScope(s)}
                  className={`px-3 py-1.5 rounded-lg text-xs font-semibold transition-all ${
                    scope === s
                      ? 'bg-accent-2/20 text-accent-2 border border-accent-2/40'
                      : 'bg-surface text-ink-muted border border-subtle hover:text-ink'
                  }`}
                >
                  {s}
                </button>
              ))}
            </div>
          </div>
        </div>

        <div className="flex items-center gap-4 pt-2">
          <Button
            onClick={continueInGenesis}
            disabled={spawning || !challenge.trim()}
            className="flex items-center gap-2"
          >
            {spawning ? <Loader2 size={16} className="animate-spin" /> : <Sparkles size={16} />}
            {spawning ? 'Spawning VSB...' : 'Continue in Genesis'}
          </Button>
          {spawning && (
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

      {/* Live pipeline feed */}
      {events.length > 0 && (
        <Card className="p-6">
          <h3 className="text-sm font-semibold text-ink-muted mb-4">
            Pipeline Feed
          </h3>
          <div
            ref={feedRef}
            className="space-y-3 max-h-[400px] overflow-y-auto pr-2"
          >
            {events.map((ev, i) => {
              // W460 — the gate's row is coloured by its verdict: green only for an evaluated pass
              const meta = ev.stage === 'gaas_complete'
                ? (ev.data?.passed === true ? STAGE_META.gaas_complete
                   : ev.data?.passed === false ? { icon: Circle, color: 'text-danger' }
                   : { icon: ShieldCheck, color: 'text-ink-muted' })
                : ev.stage === 'ceo_complete' && ev.data?.composed === true ? STAGE_EARNED
                : ev.stage === 'genome_complete' && ev.data?.encoded === true ? STAGE_EARNED
                : (STAGE_META[ev.stage] ?? { icon: Circle, color: 'text-ink-muted' });
              const Icon = meta.icon;
              return (
                <div key={i} className="flex gap-3 items-start p-3 rounded-xl bg-overlay/50 border border-subtle">
                  <Icon size={16} className={`mt-0.5 shrink-0 ${meta.color}`} />
                  <div className="min-w-0">
                    <p className="text-xs font-semibold text-ink-muted">
                      {ev.label}
                    </p>
                    <p className="text-sm text-ink-secondary mt-0.5 leading-relaxed line-clamp-3">
                      {ev.content}
                    </p>
                    {ev.data?.vsb_id && (
                      <p className="text-xs font-mono text-accent mt-1">
                        ID: {ev.data.vsb_id}
                      </p>
                    )}
                  </div>
                </div>
              );
            })}
            {spawning && (
              <div className="flex items-center gap-2 p-3 text-ink-muted">
                <Loader2 size={14} className="animate-spin" />
                <span className="text-xs font-bold">Processing next stage...</span>
              </div>
            )}
          </div>
        </Card>
      )}

      {/* Existing VSB entities */}
      <Card className="p-6">
        <div className="flex items-center justify-between gap-3 mb-6 flex-wrap">
          <h3 className="text-sm font-semibold text-ink">
            Spawned Entities ({listFailed ? 'not read' : entities.length})
          </h3>
          <div className="flex items-center gap-2">
            {entities.length > 8 && (
              <input
                aria-label="Filter entities"
                value={entityFilter}
                onChange={e => { setEntityFilter(e.target.value); setShowAllEntities(false); }}
                placeholder="Filter by name, domain, stage, id…"
                className="min-w-[200px] bg-overlay border border-subtle rounded-lg px-3 py-2 text-xs text-ink-secondary"
              />
            )}
            <button
              type="button"
              onClick={fetchEntities}
              aria-label="Refresh VSB entities"
              title="Refresh entities"
              className="p-2 rounded-lg hover:bg-surface-raised text-ink-muted hover:text-ink transition-all"
            >
              <RefreshCw size={14} className={loadingEntities ? 'animate-spin' : ''} />
            </button>
          </div>
        </div>

        {listFailed && (
          <p role="alert" data-testid="spawn-entities-unread" className="text-danger text-xs font-bold mb-4">{listFailed}</p>
        )}
        {entities.length === 0 ? (listFailed ? null : (
          <p className="text-ink-muted text-sm font-bold uppercase tracking-widest text-center py-10">
            No VSB entities yet. Establish your first one in Genesis.
          </p>
        )) : (() => {
          const q = entityFilter.trim().toLowerCase();
          const matched = q
            ? entities.filter(e => `${e.name || ''} ${e.domain || ''} ${e.stage || ''} ${e.vsb_id}`.toLowerCase().includes(q))
            : entities;
          const CAP = 50;
          const visible = showAllEntities ? matched : matched.slice(0, CAP);
          return (
          <div className="space-y-3">
            {matched.length === 0 && (
              <p className="text-ink-muted text-xs font-bold uppercase tracking-widest text-center py-6">No entity matches “{entityFilter}”.</p>
            )}
            {visible.map(e => (
              <React.Fragment key={e.vsb_id}>
              <div
                onClick={() => openDetail(e.vsb_id)}
                className="flex items-center justify-between p-4 rounded-xl bg-overlay/60 border border-subtle hover:border-accent/20 transition-all cursor-pointer"
              >
                <div className="flex items-center gap-4">
                  <div className="w-8 h-8 rounded-xl bg-accent/10 flex items-center justify-center">
                    <Bot size={14} className="text-accent" />
                  </div>
                  <div>
                    <p className="font-black text-ink text-sm">{e.name || e.vsb_id}</p>
                    <div className="flex items-center gap-2 mt-0.5">
                      <span className="text-xs font-bold uppercase text-ink-muted">{domainLabel(e.domain)}</span>
                      <span className="text-ink-muted">•</span>
                      <span className="text-xs font-bold uppercase text-ink-muted">{e.stage}</span>
                    </div>
                  </div>
                </div>
                <div className="flex items-center gap-3">
                  {e.has_board && (
                    <button type="button"
                      onClick={(ev) => { ev.stopPropagation(); navigate(`/vsb-cockpit?vsb=${e.vsb_id}`); }}
                      className="text-xs font-black uppercase px-2 py-1 rounded-lg bg-accent-2/15 text-accent-2 hover:bg-highlight/25 transition-all"
                      title="Open this entity in the Cockpit">
                      Open in Cockpit
                    </button>
                  )}
                  {e.has_board && (
                    <span className="text-xs font-black uppercase px-2 py-1 rounded-lg bg-accent/10 text-accent"
                      title="Has a Board and an economy record">
                      ⬢ {e.entity_type || 'org'}
                    </span>
                  )}
                  <span className={`text-xs font-black uppercase px-2 py-1 rounded-lg ${
                    e.status === 'operating'
                      ? 'bg-ok/10 text-ok'
                      : String(e.status ?? '').startsWith('held')
                      ? 'bg-danger/15 text-danger'
                      : 'bg-surface-raised text-ink-muted'
                  }`}>
                    {e.status || 'spawned'}
                  </span>
                  <div className="flex items-center gap-1 text-xs text-ink-muted">
                    <Clock size={10} />
                    {e.created_at ? new Date(e.created_at).toLocaleDateString() : '—'}
                  </div>
                  <ChevronRight size={14} className={`text-ink-muted transition-transform ${selected === e.vsb_id ? 'rotate-90' : ''}`} />
                </div>
              </div>
              {selected === e.vsb_id && (
                <VSBDetailPanel d={detail[e.vsb_id]} failed={detailFailed[e.vsb_id]} orch={orch[e.vsb_id]}
                  orchFailed={orchFailed[e.vsb_id]}
                  busy={orchBusy === e.vsb_id} onOrchestrate={() => orchestrateVsb(e.vsb_id)} />
              )}
              </React.Fragment>
            ))}
            {!showAllEntities && matched.length > CAP && (
              <button type="button" onClick={() => setShowAllEntities(true)}
                className="w-full text-xs font-semibold text-ink-muted hover:text-ink py-3 rounded-xl border border-subtle hover:border-subtle transition-all">
                Showing {CAP} of {matched.length}{q ? ' matches' : ''} — show all
              </button>
            )}
          </div>
          );
        })()}
      </Card>
    </div>
  );
};

// ── Per-VSB org detail: Board · Economy · Living Plan · Transformation cascade ──
const VSBDetailPanel: React.FC<{
  d?: VSBDetail; failed?: string; orch?: OrchRun; orchFailed?: string; busy: boolean; onOrchestrate: () => void;
}> = ({ d, failed, orch, orchFailed, busy, onOrchestrate }) => {
  const { failures: readFailures, note: noteRead, clear: clearRead } = useReadFailures();   // W928 - a read that fails is said
  const [swarmRun, setSwarmRun] = useState<SwarmRunResult | null>(null);
  const [swarmBusy, setSwarmBusy] = useState(false);
  const [swarmErr, setSwarmErr] = useState('');
  const [deliverables, setDeliverables] = useState<VSBDeliverable[]>([]);
  const [delivBusy, setDelivBusy] = useState(false);
  const [delivErr, setDelivErr] = useState('');     // W960 (FU-1181)
  const [delivType, setDelivType] = useState('brief');
  const [delivTypes, setDelivTypes] = useState<string[]>([]);
  useEffect(() => {
    if (d?.vsb_id) axios.get(`/api/v1/deliverables?vsb_id=${d.vsb_id}`)
      .then(r => { clearRead("this entity's deliverables"); setDeliverables(r.data.deliverables || []); }).catch(noteRead("this entity's deliverables"));
    axios.get('/api/v1/deliverables/types')
      .then(r => setDelivTypes((r.data.types || []).map((t: { id: string }) => t.id))).catch(noteRead('the deliverable types'));
  }, [d?.vsb_id]);
  //  W1039 - a read that failed is said here, where the entity was opened; it said "Loading org…" for good
  if (!d) return failed
    ? <p role="alert" data-testid="spawn-detail-failed" className="ml-4 px-4 py-3 text-xs text-danger font-bold">{failed}</p>
    : <div className="ml-4 px-4 py-3 text-xs text-ink-muted font-bold uppercase tracking-widest">Loading org…</div>;
  const directors = d.board?.directors ?? [];
  const ns = d.native_swarm;

  const produceDeliverable = async () => {
    setDelivBusy(true); setDelivErr('');
    try {
      await axios.post('/api/v1/deliverables/produce', {
        type: delivType, vsb_id: d.vsb_id, domain: d.domain,
        brief: `${delivType} for ${d.name}: ${d.challenge || d.name}`,
      });
      const r = await axios.get(`/api/v1/deliverables?vsb_id=${d.vsb_id}`);
      setDeliverables(r.data.deliverables || []);
    } catch (e) {
      //  W960 (FU-1181) - "None yet" is not that the deliverable was refused or the list could not be read
      setDelivErr(`Not produced, or the list could not be read again: ${describeReadFailure(e)}`);
    }
    setDelivBusy(false);
  };

  const runSwarm = async () => {
    if (!ns) return;
    setSwarmBusy(true); setSwarmRun(null); setSwarmErr('');
    try {
      const r = await axios.post('/api/v1/resources/swarm/run', { swarm_id: ns.cascade_id });
      setSwarmRun(r.data);
    } catch (e: any) {
      //  W1039 - when no reason came, it guessed the backend was down, for a server that had answered
      setSwarmErr(`Could not run this VSB’s swarm: ${errorMessage(e)}`);
    }
    setSwarmBusy(false);
  };
  return (
    <div className="ml-4 mb-2 p-4 rounded-xl bg-overlay border border-accent/15 space-y-4">
      <ReadFailures failures={readFailures} />
      <div>
        <p className="text-xs font-semibold text-accent mb-1.5">Board of Directors (arms-length)</p>
        {/* W492 (refutation) - this fallback asserted a trained twin when the board sent no title */}
        <p className="text-xs font-bold text-ink">{d.board?.chief?.title ?? "Chief — the Owner's standing charter (no twin model trained)"}</p>
        <div className="flex flex-wrap gap-1.5 mt-1.5">
          {directors.map((dir, i) => (
            <span key={i} className="text-xs font-bold px-2 py-0.5 rounded bg-surface text-ink-muted">{dir.title ?? dir.name ?? dir.id}</span>
          ))}
          {directors.length === 0 && <span className="text-xs text-ink-muted">No directors recorded</span>}
        </div>
      </div>
      <div className="grid grid-cols-2 gap-3">
        <div>
          <p className="text-xs font-semibold text-ok mb-1">Economy</p>
          <p className="text-xs text-ink-secondary font-bold">{d.economy?.entity_name ?? d.economy?.entity_type ?? '—'}</p>
          <p className="text-xs text-ink-muted">{d.economy?.currency ?? 'WST (virtual)'}</p>
          {d.no_company_formed && <p data-testid="spawn-no-company-formed" className="text-xs text-ink-muted mt-1 leading-relaxed">{d.no_company_formed}</p>}
        </div>
        <div>
          <p className="text-xs font-semibold text-accent-2 mb-1">Living Business Plan</p>
          <a href={`/business-plan?scope=${d.business_plan_scope ?? d.vsb_id}`} className="text-xs text-accent font-bold underline">Open plan →</a>
        </div>
      </div>
      <div>
        <Button onClick={onOrchestrate} disabled={busy} className="flex items-center gap-2 bg-accent text-accent-ink text-xs">
          {busy ? <Loader2 size={13} className="animate-spin" /> : <Sparkles size={13} />} Orchestrate transformation (Chief → BTO)
        </Button>
        {orchFailed && <p role="alert" data-testid="spawn-orchestrate-failed" className="mt-2 text-xs text-danger font-bold">{orchFailed}</p>}
        {orch && (
          <div className="mt-3 p-3 rounded-xl bg-surface/60 border border-subtle">
            <div className="flex items-center justify-between mb-1.5">
              <span className="text-xs font-black uppercase text-ink-muted">
                {orch.validation.verified_stages}/{orch.validation.assessable_stages ?? orch.validation.stages} assessable · gov {orch.governance.status} · twin projection {String(orch.digital_twin.projection?.projected ?? '—')}
              </span>
              <span className={`text-xs font-black uppercase px-2 py-0.5 rounded ${orch.validation.validated === true ? 'bg-ok/20 text-ok' : orch.validation.validated === false ? 'bg-danger/20 text-danger' : 'bg-surface-raised text-ink-muted'}`}
                    title={orch.validation.validated_basis ?? ''}>
                {orch.validation.validated === true ? 'VALIDATED' : orch.validation.validated === false ? 'NOT VALIDATED' : 'NOT ASSESSABLE'}
              </span>
            </div>
            {/* W481 — a tick is emerald only for a DELIVERY check; presence/decision/artifact are neutral */}
            <div className="flex flex-wrap gap-1">
              {orch.cascade.map(s => (
                <span key={s.step} title={s.basis ?? ''} className="text-xs font-bold px-1.5 py-0.5 rounded bg-overlay text-ink-muted flex items-center gap-1">
                  {s.verified === true ? <CheckCircle2 size={8} className={s.checks === 'delivery' ? 'text-ok' : 'text-ink-muted'} />
                    : s.verified === null ? <span className="text-ink-muted" aria-label="not assessable">—</span>
                    : <Circle size={8} className="text-danger" />}{s.tier.split(' ')[0]}
                </span>
              ))}
            </div>
          </div>
        )}
      </div>

      {ns && (
        <div className="pt-1 border-t border-subtle">
          <p className="text-xs font-semibold text-accent mb-1 mt-3 flex items-center gap-1.5"><Network size={11} /> Native delivery swarm (owned, in-house)</p>
          <p className="text-xs text-ink-muted mb-1.5">{ns.org.join(' → ')}</p>
          {/* W633 (FU-568) — the same sentence the Cockpit carries */}
          <p data-testid="spawn-swarm-template-note" className="text-xs text-warn mb-1.5">Started from the same fixed template every VSB receives — not synthesised or optimised for this solution.</p>
          <div className="flex flex-wrap gap-1 mb-2">
            {ns.stages.map((s, i) => (
              <span key={i} className="text-xs font-bold px-1.5 py-0.5 rounded bg-surface text-accent">{i + 1}. {s}</span>
            ))}
          </div>
          <Button onClick={runSwarm} disabled={swarmBusy} className="flex items-center gap-1.5 bg-surface text-accent text-xs">
            {swarmBusy ? <Loader2 size={12} className="animate-spin" /> : <Play size={12} />} Run this VSB's swarm
          </Button>
          {swarmErr && <p className="mt-2 text-xs text-danger font-bold">{swarmErr}</p>}
          {swarmRun && (
            <div className="mt-2 p-3 rounded-xl bg-surface/60 border border-subtle">
              {(() => { const b = provenanceMapBadge(provenanceMapFromTrace(swarmRun.trace), swarmRun.any_external); return <span className={`text-xs font-black uppercase px-2 py-0.5 rounded ${b.cls}`} title={b.title}>{b.label} · {swarmRun.stages} stages</span>; })()}
              <div className="mt-2 space-y-1">
                {swarmRun.trace.map(t => (
                  <p key={t.step} className="text-xs text-ink-muted"><span className="text-accent font-bold">{t.step}. {t.role}</span> <span className="text-ink-muted">· served by {t.served_by}</span></p>
                ))}
              </div>
            </div>
          )}
        </div>
      )}

      <div className="pt-1 border-t border-subtle">
        <div className="flex items-center justify-between mb-1 mt-3">
          <p className="text-xs font-semibold text-accent-2 flex items-center gap-1.5"><FileText size={11} /> Living deliverables ({"this entity's deliverables" in readFailures ? 'not read' : deliverables.length})</p>
          <div className="flex items-center gap-1.5">
            <select aria-label="Deliverable type" value={delivType} onChange={e => setDelivType(e.target.value)}
              className="text-xs font-black uppercase bg-surface border border-subtle rounded text-ink-secondary px-1.5 py-0.5">
              {(delivTypes.length ? delivTypes : ['brief']).map(t => <option key={t} value={t}>{t}</option>)}
            </select>
            <button onClick={produceDeliverable} disabled={delivBusy} className="text-xs font-black uppercase text-accent flex items-center gap-1 disabled:opacity-50">
              {delivBusy ? <Loader2 size={10} className="animate-spin" /> : <Sparkles size={10} />} Produce
            </button>
          </div>
        </div>
        {delivErr && <p role="alert" data-testid="deliverable-produce-failed" className="text-xs text-danger font-bold">{delivErr}</p>}
        {/* W1039 - an unread list is not said as "None yet" beneath the notice that it was not read */}
        {deliverables.length === 0 && !delivErr && !("this entity's deliverables" in readFailures) && <p className="text-xs text-ink-muted">None yet — produce one, or use the Deliverables page.</p>}
        <div className="space-y-1">
          {deliverables.map(dv => (
            <a key={dv.id} href="/deliverables" className="flex items-center gap-2 text-xs p-1.5 rounded-lg bg-overlay border border-subtle hover:border-accent/30">
              <span className="font-bold text-ink truncate">{dv.title}</span>
              <span className="text-xs text-ink-muted uppercase">{dv.type}</span>
              {dv.served_by && (() => { const b = provenanceBadge(dv.served_by, (dv as any).is_external); return <span className={`ml-auto text-xs font-black uppercase px-1.5 py-0.5 rounded ${b.cls}`} title={b.title}>{b.label}</span>; })()}
            </a>
          ))}
        </div>
      </div>
    </div>
  );
};
