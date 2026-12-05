import React, { useState, useEffect } from 'react';
import { Card, Button } from '@workstation/ui';
import { provenanceMapBadge, apiJson, errorMessage } from '../../lib/api';
import { ReadFailures, useReadFailures } from '../../components/ReadFailures';   // W931
import {
  Dna, Loader2, AlertCircle, Crown, Briefcase, Award, GitBranch,
  Wrench, Sparkles, Rocket, Bug, ShieldCheck, Activity,
} from 'lucide-react';

// ── Types ─────────────────────────────────────────────────────────────────────

interface Directive {
  id: string; function: string; owner: string; priority: string;
  title: string; rationale: string; verdict?: string | null; effort?: string | null; execution_note?: string;
  // W496 (FU-120) — a directive nobody issued and a verdict nobody gave each say so
  source?: string; source_basis?: string; verdict_source?: string;
}
interface Roadmap {
  cycle_id: string; created_at: string; duration_ms: number;
  introspection: any; ceo_directives: Directive[]; bto_roadmap: string;
  curated_by: string[]; items_proceeding: number; change_control_submissions: any[];
  // W496 (FU-120) — the three verdict states, and what each count covers
  curated_by_basis?: string; items_rejected?: number; items_unevaluated?: number; items_basis?: string;
  // P2.2 (W511) — sovereign_evolution.py accumulates {served_by: {name: count}, any_external, calls}
  // across the cycle's own calls and returns it. The page never read it, so a cycle curated by the
  // deterministic floor was indistinguishable from one a model served.
  served_by?: Record<string, number> | null; any_external?: boolean; calls?: number;
  // W828 (FU-907) - what the previous cycle did, as this cycle read it before its triage: its directives,
  // and the status NOW of each change it submitted to Change Control beside the status recorded then.
  previous_cycle?: {
    read: boolean; created_at: string | null; basis: string;
    directives: { title?: string; function?: string; priority?: string }[];
    submissions: { cca_id?: string; title?: string; status_then?: string | null; status_now?: string; error?: string }[];
  } | null;
  // W2004 (P7.5) - each directive the cycle submitted is a commission; the roadmap reads the state each holds now. A
  // cycle whose every directive was already resolved is dormant: one line, and nothing further was called.
  state?: string;
  dormant?: { line: string; resolved: { commission_id?: string; title?: string }[] } | null;
  resolved_already?: { title: string; commission_id: string; state: string }[];
  commissions?: { read: boolean; basis: string; rows: { commission_id: string; state: string; what?: string | null; cca_id?: string | null }[] };
}

const FN_ICON: Record<string, React.ComponentType<any>> = {
  improvement: Sparkles, maintenance: Wrench, development: Rocket, correction: Bug,
};
const FN_LABEL: Record<string, string> = {
  improvement: 'Self-Improvement', maintenance: 'Self-Maintenance',
  development: 'Self-Development', correction: 'Self-Correction',
};
const ORG_TIERS = [
  { icon: Crown, label: 'AI CEO', desc: 'Triages organism state → directives' },
  { icon: Briefcase, label: 'C-Suite', desc: 'CTO/COO/CFO/CLO evaluate & verdict' },
  { icon: Award, label: 'CoE', desc: 'Quality-gate to standards' },
  { icon: GitBranch, label: 'BTO', desc: 'Sequence into roadmap + governance' },
];

function verdictTone(v?: string) {
  if (v === 'reject') return 'text-vital';
  if (v === 'defer') return 'text-amber-400';
  return 'text-emerald-400';
}

// ── Component ─────────────────────────────────────────────────────────────────

export const SovereignEvolution: React.FC = () => {
  const { failures: readFailures, note: noteRead, clear: clearRead } = useReadFailures();   // W931 - a read that fails is said
  const [focus, setFocus] = useState('');
  const [submitCC, setSubmitCC] = useState(false);
  const [running, setRunning] = useState(false);
  // W495 (FU-126, S13.1) - the header said the organism "evolves itself - autonomously" and the
  // button said "Run Autonomous Cycle", while the ONLY autonomous caller is the heartbeat gated on
  // auto_evolve, which is False by default. The page never read that lever. It reads it now, and a
  // lever set to true still does nothing while the heartbeat is stopped, so both are read.
  //  W992 (FU-399 part 24) - undefined: not yet read; null: the read failed or did not say
  const [autoEvolve, setAutoEvolve] = useState<boolean | null | undefined>(undefined);
  const [beating, setBeating] = useState<boolean | null | undefined>(undefined);
  const [noCycle, setNoCycle] = useState(false);   // W992 - the route says no cycle has run
  const [error, setError] = useState('');
  const [roadmap, setRoadmap] = useState<Roadmap | null>(null);

  useEffect(() => {
    apiJson('/api/v1/sovereign-evolution/roadmap')
      .then(d => {
        if (d && d.ceo_directives) setRoadmap(d);
        //  W992 - with no cycle run the route says so (roadmap null), and the page said nothing at all
        else if (d && 'roadmap' in d && d.roadmap === null) setNoCycle(true);
      })
      .catch(noteRead('the roadmap'));
    apiJson('/api/v1/heartbeat/status')
      .then(h => {
        setAutoEvolve(typeof h?.auto_evolve === 'boolean' ? h.auto_evolve : null);
        setBeating(typeof h?.running === 'boolean' ? h.running : null);
      })
      //  W992 - a refused read was caught in silence; it is said where the page's reads are said
      .catch(e => { setAutoEvolve(null); setBeating(null); noteRead("the heartbeat's levers")(e); });
  }, []);

  const runCycle = async () => {
    setRunning(true);
    setError('');
    //  W992 (FU-399 part 24) - a refusal said only "HTTP 503"; apiJson carries the server's status and reason
    try {
      setRoadmap(await apiJson('/api/v1/sovereign-evolution/cycle', {
        method: 'POST', body: { focus, submit_to_change_control: submitCC } }));   // the roadmap replaces no-cycle
    } catch (e) {
      setError(`The cycle was not run: ${errorMessage(e)}`);
    }
    setRunning(false);
  };

  const imm = roadmap?.introspection?.immune;
  const res = roadmap?.introspection?.resources;

  return (
    <div className="space-y-10 pb-24">
      <ReadFailures failures={readFailures} />
      <header>
        <p className="text-[10px] font-black uppercase tracking-[0.3em] text-highlight mb-2">IDBO · Self-Evolution</p>
        <h1 className="text-4xl @[640px]:text-5xl font-black tracking-tight text-white uppercase italic">Sovereign Evolution Office</h1>
        <p className="text-slate-500 font-bold mt-2 max-w-2xl leading-relaxed">
          The <span className="text-highlight">AI CEO → C-Suite → CoE → BTO</span> curate self-improvement,
          maintenance, development and correction into a governed transformation ROADMAP. A cycle writes
          that roadmap; it does not change the organism by itself.
          {' '}
          <span data-testid="evolution-autonomy-basis">
            {autoEvolve === undefined
              ? 'Reading whether a cycle also runs on the beat…'
              : autoEvolve === null
              ? 'Whether a cycle also runs on the beat could not be read.'
              : !autoEvolve
              ? 'Running on the beat is OFF (the Self-evolve lever on the heartbeat), so a cycle happens only when you press the button below.'
              : beating === false
              ? 'The Self-evolve lever is set, but the heartbeat is STOPPED, so no cycle runs on the beat.'
              : beating === null
              ? 'The Self-evolve lever is set (whether the heartbeat beats could not be read).'
              : 'The Self-evolve lever is on and the heartbeat is beating, so a cycle also runs on the paced maintenance tick.'}
          </span>
        </p>
      </header>

      {/* Org curation pipeline */}
      <Card className="p-6">
        <h3 className="text-[10px] font-black uppercase tracking-widest text-slate-500 mb-5">VSB Curation Pipeline</h3>
        <div className="grid grid-cols-2 @[640px]:grid-cols-4 gap-3">
          {ORG_TIERS.map(({ icon: Icon, label, desc }, i) => (
            <div key={label} className="p-4 rounded-2xl border bg-slate-900 border-slate-800">
              <div className="flex items-center gap-2 mb-2">
                <div className="w-7 h-7 rounded-lg bg-highlight/10 flex items-center justify-center"><Icon size={12} className="text-highlight" /></div>
                <span className="text-[9px] font-black uppercase tracking-widest text-slate-500">Tier {i + 1}</span>
              </div>
              <p className="text-[11px] font-black text-white mb-1">{label}</p>
              <p className="text-[9px] text-slate-600 leading-relaxed">{desc}</p>
            </div>
          ))}
        </div>
        <div className="flex flex-wrap gap-2 mt-4">
          {Object.entries(FN_LABEL).map(([k, label]) => {
            const Icon = FN_ICON[k];
            return (
              <span key={k} className="flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-slate-950 border border-slate-800 text-[9px] font-black uppercase tracking-wider text-slate-400">
                <Icon size={11} className="text-highlight" /> {label}
              </span>
            );
          })}
        </div>
      </Card>

      {/* Controls */}
      <Card className="p-8 space-y-6">
        <div>
          <label className="text-[9px] font-black uppercase tracking-[0.25em] text-slate-400 mb-2 block">CEO Focus (optional)</label>
          <input
            value={focus}
            onChange={e => setFocus(e.target.value)}
            placeholder="Steer this cycle, e.g. 'frontend latency' or 'test coverage' — or leave blank for full autonomy"
            className="w-full bg-slate-900 border border-slate-800 rounded-xl p-3 text-sm text-white placeholder:text-slate-600 focus:outline-none focus:border-highlight/50"
          />
        </div>
        <label className="flex items-center gap-3 cursor-pointer">
          <input type="checkbox" checked={submitCC} onChange={e => setSubmitCC(e.target.checked)} className="accent-highlight w-4 h-4" />
          <span className="text-[11px] font-bold text-slate-400">Submit P1 &amp; correction items to the Change Control Agency for governance</span>
        </label>
        <div className="flex items-center gap-4 pt-1">
          <Button onClick={runCycle} disabled={running} className="flex items-center gap-2 bg-highlight text-sovereign">
            {running ? <Loader2 size={16} className="animate-spin" /> : <Dna size={16} />}
            {/* W495 - the button ran the cycle on a click; calling that "Autonomous" named the one
                thing it is not. */}
            {running ? 'Curating Evolution Cycle…' : 'Run a Curation Cycle Now'}
          </Button>
          {error && <p className="text-vital text-xs font-bold flex items-center gap-2" data-testid="evolution-error"><AlertCircle size={14} /> {error}</p>}
        </div>
      </Card>

      {!roadmap && noCycle && (
        <p className="text-[11px] font-bold text-slate-400" data-testid="evolution-no-cycle">
          No evolution cycle has run yet, so there is no roadmap to show. Run one above.
        </p>
      )}

      {roadmap && (
        <div className="space-y-6">
          {/* Introspection snapshot */}
          <Card className="p-6">
            <div className="flex items-center gap-3 mb-4">
              <Activity size={16} className="text-highlight" />
              {/* W492 (FU-212) - /roadmap returns the LAST SAVED cycle, which can be arbitrarily old.
                  The card showed cycle_id and duration but never created_at, so a stale snapshot (its
                  CPU %, its immune reading) read as the organism's current state. */}
              <h3 className="text-[10px] font-black uppercase tracking-widest text-slate-400">Organism Introspection — as of the last cycle</h3>
              <span className="text-[9px] font-mono text-slate-600 ml-auto" data-testid="introspection-as-of">
                cycle {roadmap.cycle_id} · {roadmap.duration_ms}ms · {roadmap.created_at ? `run ${roadmap.created_at}` : 'run time not recorded'}
              </span>
              {/* P2.2 (W511) — what served THIS cycle, read from the server's own count map. The helper
                  handles all three states, including an absent provenance, which is why the value is passed
                  through rather than defaulted here. */}
              {(() => {
                const b = provenanceMapBadge(roadmap.served_by, roadmap.any_external);
                return (
                  <span data-testid="cycle-provenance" title={b.title}
                        className={`text-[9px] font-black uppercase px-2 py-0.5 rounded ${b.cls}`}>
                    {b.label}
                  </span>
                );
              })()}
            </div>
            <p className="text-[9px] text-slate-600 font-bold mb-3" data-testid="introspection-staleness">
              These are the readings that cycle took, not live values. Run a cycle to refresh them.
            </p>
            <div className="grid grid-cols-2 @[560px]:grid-cols-4 gap-3 text-center">
              <Metric label="Projects" value={roadmap.introspection?.projects?.total ?? 0} />
              {/* W492 (FU-212) - this tested two threat levels immune.status() never emits (its levels
                  are NOMINAL, ELEVATED, HIGH, CRITICAL), so the tile was amber for every real reading. */}
              <Metric label="Immune Health" value={imm?.health ?? '—'}
                      title={imm?.threat_level ? `threat level ${imm.threat_level} at that cycle` : 'no threat level recorded'}
                      tone={imm?.threat_level === 'NOMINAL' ? 'good'
                        : imm?.threat_level === 'ELEVATED' ? 'warn'
                        : imm?.threat_level === 'HIGH' || imm?.threat_level === 'CRITICAL' ? 'bad'
                        : undefined} />
              <Metric label="Host CPU" value={res ? `${res.cpu_percent}%${(res as any).cpu_window_seconds != null ? ` over ${(res as any).cpu_window_seconds} s` : ''}` : '—'}
                      title="the whole machine at that cycle - every program on it, not this platform alone" />
              {/* W492 - a count of zero is not a good outcome; the tone follows the figure */}
              {/* W496 (FU-120) - "not rejected" counted a directive the C-Suite never evaluated as
                  proceeding. The counts are shown apart and the tooltip carries the basis. */}
              <Metric label="Items Proceeding" value={roadmap.items_proceeding}
                      title={roadmap.items_basis}
                      tone={roadmap.items_proceeding > 0 ? 'good' : undefined} />
              {typeof roadmap.items_unevaluated === 'number' && roadmap.items_unevaluated > 0 && (
                <Metric label="Not evaluated" value={roadmap.items_unevaluated}
                        title={roadmap.items_basis} tone="warn" />
              )}
            </div>
          </Card>

          {/* CEO directives curated by C-Suite */}
          <Card className="p-6">
            <div className="flex items-center gap-3 mb-5">
              <Crown size={16} className="text-highlight" />
              {/* W496 (FU-120) — the heading asserted the curation; curated_by now lists only the
                  tiers that produced something, and the basis says what the others did. */}
              <h3 className="text-[10px] font-black uppercase tracking-widest text-slate-400">CEO Directives</h3>
              <span className="text-[9px] font-mono text-slate-600 ml-auto" title={roadmap.curated_by_basis}
                    data-testid="evolution-curated-by">{roadmap.curated_by?.join(' → ') || 'no tier produced a directive or a verdict'}</span>
            </div>
            <div className="space-y-3">
              {roadmap.ceo_directives.map(d => {
                const Icon = FN_ICON[d.function] ?? Sparkles;
                return (
                  <div key={d.id} className="p-4 rounded-2xl bg-slate-950 border border-slate-900">
                    <div className="flex items-start justify-between gap-4">
                      <div className="flex items-start gap-3 min-w-0">
                        <div className="w-8 h-8 rounded-xl bg-highlight/10 flex items-center justify-center shrink-0"><Icon size={14} className="text-highlight" /></div>
                        <div className="min-w-0">
                          <p className="font-black text-white text-sm">{d.title}</p>
                          <p className="text-[10px] text-slate-500 font-bold mt-0.5">{d.rationale}</p>
                          {d.source === 'default' && (
                            <p className="text-[9px] text-amber-400/80 mt-1" data-testid="directive-defaulted"
                               title={d.source_basis}>{d.source_basis || 'not issued by the AI CEO — the platform default'}</p>
                          )}
                          {d.execution_note && <p className="text-[10px] text-slate-400 italic mt-1">↳ {d.execution_note}</p>}
                        </div>
                      </div>
                      <div className="flex flex-col items-end gap-1 shrink-0">
                        <span className="text-[9px] font-black uppercase tracking-wider text-highlight">{d.owner}</span>
                        <span className="text-[8px] font-black uppercase text-slate-600">{FN_LABEL[d.function] ?? d.function} · {d.priority}</span>
                        {/* W496 (FU-120) — this printed "proceed · M" for a directive the C-Suite
                            never evaluated: the backend's own default, repeated on the page. */}
                        {d.verdict
                          ? <span className={`text-[9px] font-black uppercase ${verdictTone(d.verdict)}`}>{d.verdict} · {d.effort ?? 'not sized'}</span>
                          : <span className="text-[9px] font-black uppercase text-slate-500"
                                  data-testid="directive-no-verdict"
                                  title={d.verdict_source || 'no C-Suite verdict was parsed for this directive'}>no C-Suite verdict</span>}
                      </div>
                    </div>
                  </div>
                );
              })}
            </div>
          </Card>

          {/* BTO transformation roadmap */}
          <Card className="p-6 border-highlight/30 bg-highlight/5">
            <div className="flex items-center gap-3 mb-3">
              <GitBranch size={16} className="text-highlight" />
              <h3 className="font-black text-highlight uppercase tracking-widest text-sm">BTO Transformation Roadmap</h3>
            </div>
            <p className="text-sm text-slate-200 leading-relaxed whitespace-pre-wrap">{roadmap.bto_roadmap}</p>
          </Card>

          {/* W2004 (P7.5) - a dormant cycle says so, and which resolved commissions made it dormant */}
          {roadmap.state === 'dormant' && roadmap.dormant && (
            <p className="text-xs font-bold text-amber-400" data-testid="evolution-dormant">{roadmap.dormant.line}</p>
          )}
          {(roadmap.resolved_already?.length ?? 0) > 0 && (
            <ul className="space-y-1 text-xs text-slate-400" data-testid="evolution-resolved-already">
              {roadmap.resolved_already!.map(r => (
                <li key={r.commission_id}>{r.title} <span className="font-mono text-[10px] text-slate-500">already {r.state} · {r.commission_id}</span></li>
              ))}
            </ul>
          )}
          {/* W2004 (P7.5) - the roadmap reads its commissions: the state each holds now, from the commission store */}
          {roadmap.commissions && (
            <Card className="p-6" data-testid="evolution-commissions">
              <div className="flex items-center gap-3 mb-2">
                <ShieldCheck size={16} className="text-slate-500" />
                <h3 className="text-[10px] font-black uppercase tracking-widest text-slate-400">Commissions</h3>
              </div>
              <p className={`text-xs mb-3 ${roadmap.commissions.read ? 'text-slate-400' : 'text-amber-400'}`}
                 data-testid="evolution-commissions-basis">{roadmap.commissions.basis}</p>
              {roadmap.commissions.rows.length === 0
                ? <p className="text-xs text-slate-500" data-testid="evolution-commissions-none">This cycle proposed no commission.</p>
                : roadmap.commissions.rows.map(c => (
                  <div key={c.commission_id} className="flex items-center justify-between p-3 bg-slate-950 rounded-lg border border-slate-900 text-xs">
                    <span className="text-slate-300 font-bold truncate">{c.what ?? c.commission_id}</span>
                    <span className="font-mono text-[10px] text-slate-500 shrink-0">{c.state} · {c.commission_id}{c.cca_id ? ` · ${c.cca_id}` : ''}</span>
                  </div>
                ))}
            </Card>
          )}

          {/* Change Control submissions */}
          {roadmap.change_control_submissions?.length > 0 && (
            <Card className="p-6">
              <div className="flex items-center gap-3 mb-4">
                <ShieldCheck size={16} className="text-slate-500" />
                <h3 className="text-[10px] font-black uppercase tracking-widest text-slate-400">Submitted to Change Control Agency</h3>
              </div>
              <div className="space-y-2">
                {roadmap.change_control_submissions.map((s: any, i: number) => (
                  <div key={i} className="flex items-center justify-between p-3 bg-slate-950 rounded-lg border border-slate-900 text-xs">
                    <span className="text-slate-300 font-bold truncate">{s.title ?? s.error ?? 'submission'}</span>
                    {s.cca_id && <span className="font-mono text-[10px] text-slate-500 shrink-0">{s.impact_tier} · {s.cca_id}</span>}
                  </div>
                ))}
              </div>
            </Card>
          )}

          {/* W828 (FU-907) - what the previous cycle did, as this cycle read it before its triage */}
          {roadmap.previous_cycle ? (
            <Card className="p-6" data-testid="evolution-previous-cycle">
              <div className="flex items-center gap-3 mb-2">
                <Activity size={16} className="text-slate-500" />
                <h3 className="text-[10px] font-black uppercase tracking-widest text-slate-400">What the previous cycle did</h3>
              </div>
              <p className={`text-xs mb-3 ${roadmap.previous_cycle.read ? 'text-slate-400' : 'text-amber-400'}`}
                 data-testid="evolution-previous-basis">{roadmap.previous_cycle.basis}</p>
              {roadmap.previous_cycle.directives.length > 0 && (
                <ul className="space-y-1 mb-3 text-xs text-slate-300" data-testid="evolution-previous-directives">
                  {roadmap.previous_cycle.directives.map((d, i) => (
                    <li key={i}><span className="font-mono text-[10px] text-slate-500">{d.function} · {d.priority}</span> {d.title}</li>
                  ))}
                </ul>
              )}
              {roadmap.previous_cycle.submissions.length > 0 && (
                <div className="space-y-2" data-testid="evolution-previous-submissions">
                  {roadmap.previous_cycle.submissions.map((s, i) => (
                    <div key={i} className="flex items-center justify-between p-3 bg-slate-950 rounded-lg border border-slate-900 text-xs">
                      <span className="text-slate-300 font-bold truncate">{s.title ?? s.error ?? 'submission'}</span>
                      {s.cca_id && (
                        <span className="font-mono text-[10px] text-slate-500 shrink-0"
                              title="the status recorded when it was submitted, then the status its change record holds now">
                          {s.status_then ?? 'not recorded'} → {s.status_now} · {s.cca_id}
                        </span>
                      )}
                    </div>
                  ))}
                </div>
              )}
            </Card>
          ) : (
            <p className="text-[10px] text-slate-600" data-testid="evolution-previous-absent">
              This cycle did not record what the previous one did: it ran before a cycle read its predecessor.
            </p>
          )}
        </div>
      )}
    </div>
  );
};

// W492 (FU-212) - `bad` added: the immune tile could only be good or warn, so HIGH and CRITICAL read
// the same as ELEVATED.
const Metric: React.FC<{ label: string; value: any; tone?: 'good' | 'warn' | 'bad'; title?: string }> = ({ label, value, tone, title }) => (
  <div className="p-3 rounded-xl bg-slate-950 border border-slate-900" title={title}>
    <p className={`text-xl font-black ${tone === 'good' ? 'text-emerald-400' : tone === 'warn' ? 'text-amber-400' : tone === 'bad' ? 'text-vital' : 'text-white'}`}>{value}</p>
    <p className="text-[8px] font-black uppercase tracking-widest text-slate-600 mt-1">{label}</p>
  </div>
);
