import { SendOutside } from '../../components/SendOutside';   // FU-9752 - the person's own tick, for this one request
import React, { useState } from 'react';
import { WORKSPACE_DOMAINS } from '../../lib/taxonomy';
import { Card, Badge } from '@workstation/ui';
import { Beaker, Trophy, Plus, X, FlaskConical, TrendingUp, Loader2, MinusCircle } from 'lucide-react';
import { motion, AnimatePresence } from 'framer-motion';
import axios from 'axios';
import { provenanceMapBadge } from '../../lib/api';
import { describeReadFailure } from '../../components/ReadFailures';   // W1010

const DOMAINS = WORKSPACE_DOMAINS;   // §17.1 (W321) — one shared workspace list

// W495 (FU-127, S8.0) - these four were typed non-null and rendered as certainties: this page drew
// "Winner V1 - 95%", a 95/90/85 leaderboard and two fixed sentences of Strengths/Weaknesses for runs in
// which NOTHING scored a variant. The backend now returns null for each with `scored` and `score_basis`
// saying why, and the page renders that state instead of inventing a ranking.
interface TournamentVariant {
  variant_id: string;
  rank: number | null;
  fitness_score: number | null;
  response: string;
  strengths: string | null;
  weaknesses: string | null;
  scored: boolean;
  score_basis: string;
}

interface TournamentResult {
  tournament_id: string;
  name: string;
  variants_evaluated: number;
  winner: TournamentVariant | null;
  winner_basis: string;
  scored: boolean;
  leaderboard: TournamentVariant[];
  analysis: string;
  ai_provenance?: { posture?: string; served_by?: Record<string, number>; any_external?: boolean };
  generations_run?: number;
  completed_at: number;
}

interface TournamentRecord {
  id: string;
  name: string;
  domain: string;
  base_prompt: string;
  variants: number;
  iterations: number;
  status: 'pending' | 'running' | 'done' | 'error';
  result?: TournamentResult;
  error?: string;
}

export const Incubator: React.FC = () => {
  const [tournaments, setTournaments] = useState<TournamentRecord[]>([]);
  const [selected,    setSelected]    = useState<string | null>(null);
  const [showNew,     setShowNew]     = useState(false);

  // Form state
  const [name,       setName]       = useState('');
  const [domain,     setDomain]     = useState('general');
  const [basePrompt, setBasePrompt] = useState('');
  const [variants,   setVariants]   = useState(3);
  // W495 (FU-127, S8.0) - the page never sent `iterations`, so every tournament ran ONE generation
  // while the fabric card promised fitness evolved "over generations". The backend has honoured
  // iterations (capped 1-4) all along; the user can now choose.
  const [iterations, setIterations] = useState(1);
  const [fitness,    setFitness]    = useState('relevance, clarity, commercial value, originality');

  const updateTournament = (id: string, patch: Partial<TournamentRecord>) =>
    setTournaments(ts => ts.map(t => t.id === id ? { ...t, ...patch } : t));

  const handleCreate = () => {
    if (!name.trim() || !basePrompt.trim()) return;
    const id = `t-${Date.now()}`;
    setTournaments(ts => [...ts, { id, name, domain, base_prompt: basePrompt, variants, iterations, status: 'pending' }]);
    setSelected(id);
    setShowNew(false);
    setName(''); setBasePrompt('');
  };

  const handleRun = async (id: string) => {
    const t = tournaments.find(x => x.id === id);
    if (!t || t.status === 'running') return;
    updateTournament(id, { status: 'running', result: undefined, error: undefined });
    try {
      const { data } = await axios.post<TournamentResult>('/api/v1/incubator/evolve', {
        name: t.name,
        base_prompt: t.base_prompt,
        domain: t.domain,
        variants: t.variants,
        iterations: t.iterations,
        fitness_criteria: fitness,
      });
      updateTournament(id, { status: 'done', result: data });
    } catch (err) {
      //  W1010 - a field check's reason is a list, and rendered as it came it took the page down; a refusal is said
      //  by its status and reason, a field check by its field, and an unreachable server as one
      updateTournament(id, { status: 'error', error: describeReadFailure(err) });
    }
  };

  const selectedT = tournaments.find(t => t.id === selected);

  return (
    <div className="space-y-8 pb-24">
      <header className="flex flex-col @[480px]:flex-row @[480px]:justify-between @[480px]:items-end gap-6">
        <div>
          <h1 className="text-2xl @[480px]:text-3xl @[680px]:text-4xl font-black text-ink uppercase tracking-tighter italic break-words">The Incubator</h1>
          <p className="text-accent font-black uppercase text-xs tracking-[0.3em]">AI Prompt Evolution · Tournament Engine</p>
        </div>
        <button type="button" onClick={() => setShowNew(true)}
          className="flex items-center gap-2 px-5 py-2.5 bg-accent text-accent-ink rounded-xl font-semibold text-xs hover:opacity-90 transition-opacity">
          <Plus size={14} /> New Tournament
        </button>
      </header>

      <div className="grid grid-cols-1 @[440px]:grid-cols-12 gap-8">
        {/* Tournament list */}
        <aside className="@[440px]:col-span-4 space-y-3">
          <h3 className="text-xs font-black uppercase text-ink-muted tracking-[0.2em] px-1">Tournaments</h3>
          {tournaments.length === 0 && (
            <Card className="p-6 text-center">
              <Beaker size={24} className="text-ink-muted mx-auto mb-3" />
              <p className="text-xs text-ink-muted font-bold">No tournaments yet.</p>
              <p className="text-xs text-ink-muted mt-1">Create a tournament to evolve your best prompts.</p>
            </Card>
          )}
          {tournaments.map(t => (
            <motion.div key={t.id} initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }}
              onClick={() => setSelected(t.id)}
              className={`p-4 rounded-2xl border cursor-pointer transition-all ${selected === t.id ? 'border-accent bg-accent/5' : 'border-subtle bg-overlay/50 hover:border-subtle'}`}>
              <div className="flex items-center justify-between gap-2">
                <div className="flex items-center gap-3 min-w-0">
                  <Beaker size={14} className="text-accent shrink-0" />
                  <div className="min-w-0">
                    <p className="text-xs font-black text-ink uppercase truncate">{t.name}</p>
                    <p className="text-xs text-ink-muted capitalize">{t.domain} · {t.variants} variants · {t.iterations} gen</p>
                  </div>
                </div>
                <Badge color={t.status === 'done' ? 'emerald-500' : t.status === 'running' ? 'aura' : t.status === 'error' ? 'vital' : 'slate-500'}>
                  {t.status === 'running' ? 'Evolving…' : t.status}
                </Badge>
              </div>
              {t.result && (
                <div className="mt-3 pt-3 border-t border-subtle flex items-center gap-2">
                  {t.result.scored && t.result.winner && t.result.winner.fitness_score != null ? (
                    <>
                      <Trophy size={10} className="text-yellow-500" />
                      <span className="text-xs text-yellow-500 font-black">Winner V{t.result.winner.rank} · {(t.result.winner.fitness_score * 100).toFixed(0)}%</span>
                    </>
                  ) : (
                    <>
                      <MinusCircle size={10} className="text-ink-muted" />
                      <span className="text-xs text-ink-muted font-black uppercase tracking-wider" title={t.result.winner_basis}>No winner · not scored</span>
                    </>
                  )}
                </div>
              )}
            </motion.div>
          ))}
        </aside>

        {/* Result panel */}
        <main className="@[440px]:col-span-8">
          {selectedT ? (
            <Card className="p-6 space-y-5 min-h-[400px] flex flex-col">
              <div className="flex items-start justify-between shrink-0">
                <div>
                  <h4 className="text-sm font-black text-ink uppercase">{selectedT.name}</h4>
                  <p className="text-xs text-ink-muted mt-0.5">{selectedT.domain} · {selectedT.variants} variants</p>
                </div>
                {selectedT.status !== 'running' && (
                  <button type="button" onClick={() => handleRun(selectedT.id)}
                    className="flex items-center gap-2 px-4 py-2 bg-accent text-accent-ink rounded-xl text-xs font-semibold hover:opacity-90">
                    <FlaskConical size={12} /> {selectedT.status === 'done' ? 'Re-run' : 'Run Evolution'}
                  </button>
                )}
              </div>

              <SendOutside doors={['/api/v1/incubator/evolve']} key={selectedT.id} />
              {selectedT.status === 'running' && (
                <div className="flex-1 flex flex-col items-center justify-center gap-4 opacity-70">
                  <Loader2 size={36} className="text-accent animate-spin" />
                  <p className="text-xs text-accent font-black uppercase tracking-widest">Evolving {selectedT.variants} variants…</p>
                  <p className="text-xs text-ink-muted">This may take 30–60 seconds</p>
                </div>
              )}

              {selectedT.status === 'error' && (
                <div className="flex-1 flex flex-col items-center justify-center gap-3">
                  <p className="text-xs text-danger font-bold">Evolution failed</p>
                  <p className="text-xs text-ink-muted">{selectedT.error}</p>
                </div>
              )}

              {selectedT.status === 'pending' && (
                <div className="flex-1 flex flex-col items-center justify-center gap-3 opacity-40">
                  <Beaker size={36} />
                  <p className="text-xs font-black uppercase tracking-widest">Ready to evolve</p>
                  <p className="text-xs text-ink-muted">Click "Run Evolution" to start the tournament</p>
                </div>
              )}

              {selectedT.status === 'done' && selectedT.result && (
                <div className="flex-1 space-y-5 overflow-y-auto">
                  {/* Provenance — what served this tournament */}
                  {(() => {
                    const pb = provenanceMapBadge(selectedT.result!.ai_provenance?.served_by,
                                                  selectedT.result!.ai_provenance?.any_external);
                    return (
                      <div className="flex items-center gap-2">
                        <span className={`px-2 py-0.5 rounded-full text-xs font-black uppercase tracking-wider ${pb.cls}`} title={pb.title}>{pb.label}</span>
                        <span className="text-xs text-ink-muted uppercase tracking-widest">{selectedT.result!.variants_evaluated} variants · {selectedT.result!.generations_run ?? 1} generation(s)</span>
                      </div>
                    );
                  })()}

                  {/* Winner card — or the stated absence of one */}
                  {selectedT.result.scored && selectedT.result.winner && selectedT.result.winner.fitness_score != null ? (
                    <div className="p-5 rounded-2xl bg-warn/5 border border-warn/30">
                      <div className="flex items-center gap-3 mb-3">
                        <Trophy size={16} className="text-yellow-500" />
                        <span className="text-xs font-black uppercase text-yellow-500 tracking-widest">Winner — Variant {selectedT.result.winner.rank}</span>
                        <span className="ml-auto text-xs font-black text-yellow-500">{(selectedT.result.winner.fitness_score * 100).toFixed(0)}%</span>
                      </div>
                      <p className="text-xs text-ink-secondary leading-relaxed line-clamp-4">{selectedT.result.winner.response}</p>
                      <div className="mt-3 grid grid-cols-2 gap-3">
                        <div className="p-2 rounded-xl bg-ok/10 border border-ok/20">
                          <p className="text-xs font-black text-ok uppercase mb-1">Strengths</p>
                          <p className="text-xs text-ink-muted">{selectedT.result.winner.strengths ?? 'not returned by the evaluator'}</p>
                        </div>
                        <div className="p-2 rounded-xl bg-danger/10 border border-danger/20">
                          <p className="text-xs font-black text-danger uppercase mb-1">Weaknesses</p>
                          <p className="text-xs text-ink-muted">{selectedT.result.winner.weaknesses ?? 'not returned by the evaluator'}</p>
                        </div>
                      </div>
                    </div>
                  ) : (
                    <div className="p-5 rounded-2xl bg-surface/60 border border-subtle">
                      <div className="flex items-center gap-3 mb-2">
                        <MinusCircle size={16} className="text-ink-muted" />
                        <span className="text-xs font-black uppercase text-ink-secondary tracking-widest">No winner — no variant was scored</span>
                      </div>
                      <p className="text-xs text-ink-muted leading-relaxed">{selectedT.result.winner_basis || 'The run returned no fitness score, so no variant was evaluated and none is ranked.'}</p>
                      <p className="text-xs text-ink-muted mt-2">The variants below are what the run produced. They are shown in the order they were generated — that order is not a ranking.</p>
                    </div>
                  )}

                  {/* Leaderboard — a leaderboard only where there are scores to order */}
                  <div>
                    <h5 className="text-xs font-black uppercase text-ink-muted tracking-[0.2em] mb-3">
                      {selectedT.result.scored ? 'Leaderboard' : 'Variants produced (unranked)'}
                    </h5>
                    <div className="space-y-2">
                      {selectedT.result.leaderboard.map((v, i) => (
                        <div key={v.variant_id} className="flex items-center gap-3 p-3 rounded-xl bg-overlay border border-subtle">
                          <span className="text-xs font-black text-ink-muted w-5">{v.rank != null ? `#${v.rank}` : `V${i + 1}`}</span>
                          <div className="flex-1 min-w-0">
                            <p className="text-xs text-ink-muted truncate">{v.response.slice(0, 80)}…</p>
                          </div>
                          <div className="flex items-center gap-2 shrink-0">
                            {v.scored && v.fitness_score != null ? (
                              <>
                                <progress
                                  value={v.fitness_score}
                                  max={1}
                                  aria-label={`Fitness score ${(v.fitness_score * 100).toFixed(0)}%`}
                                  className="w-20 h-1.5 appearance-none rounded-full overflow-hidden [&::-webkit-progress-bar]:bg-slate-800 [&::-webkit-progress-value]:bg-aura [&::-moz-progress-bar]:bg-aura"
                                />
                                <span className="text-xs font-black text-accent">{(v.fitness_score * 100).toFixed(0)}%</span>
                              </>
                            ) : (
                              <span className="text-xs font-black text-ink-muted uppercase tracking-wider" title={v.score_basis || 'the run recorded no fitness score for this variant'}>not scored</span>
                            )}
                          </div>
                        </div>
                      ))}
                    </div>
                    {!selectedT.result.scored && selectedT.result.leaderboard[0]?.score_basis && (
                      <p className="text-xs text-ink-muted mt-3 leading-relaxed">{selectedT.result.leaderboard[0].score_basis}</p>
                    )}
                  </div>

                  {/* Analysis */}
                  {selectedT.result.analysis && (
                    <div className="p-4 rounded-2xl bg-surface/60 border border-subtle">
                      <div className="flex items-center gap-2 mb-2">
                        <TrendingUp size={12} className="text-accent" />
                        <span className="text-xs font-black uppercase text-ink-muted tracking-widest">
                          {selectedT.result.scored ? 'Evolution Analysis' : 'Summary of the run (no fitness was computed)'}
                        </span>
                      </div>
                      <p className="text-xs text-ink-muted leading-relaxed">{selectedT.result.analysis}</p>
                    </div>
                  )}
                </div>
              )}
            </Card>
          ) : (
            <Card className="p-12 flex flex-col items-center justify-center text-center opacity-40 min-h-[400px]">
              <Beaker size={36} className="mb-4" />
              <p className="text-sm font-black uppercase tracking-widest">Select a tournament</p>
              <p className="text-xs text-ink-muted mt-2">or create a new one to evolve your prompts</p>
            </Card>
          )}
        </main>
      </div>

      {/* New tournament modal */}
      <AnimatePresence>
        {showNew && (
          <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}
            className="fixed inset-0 z-50 flex items-center justify-center bg-black/80 backdrop-blur-md p-6">
            <motion.div initial={{ scale: 0.95 }} animate={{ scale: 1 }} exit={{ scale: 0.95 }}
              className="bg-overlay border border-subtle rounded-[2rem] p-8 w-full max-w-lg space-y-6">
              <div className="flex items-center justify-between">
                <h3 className="text-xl font-black text-ink uppercase tracking-tight">New Tournament</h3>
                <button type="button" aria-label="Close" onClick={() => setShowNew(false)} className="text-ink-muted hover:text-ink"><X size={18} /></button>
              </div>

              <div className="space-y-4">
                <div>
                  <label className="text-xs font-semibold text-ink-muted block mb-1">Tournament Name</label>
                  <input value={name} onChange={e => setName(e.target.value)} placeholder="e.g. Growth Hypothesis Round 1"
                    aria-label="Tournament name"
                    className="w-full bg-surface border border-subtle rounded-xl px-4 py-2.5 text-sm text-ink focus:outline-none focus:border-accent" />
                </div>
                <div className="grid grid-cols-2 gap-4">
                  <div>
                    <label className="text-xs font-semibold text-ink-muted block mb-1">Domain</label>
                    <select value={domain} onChange={e => setDomain(e.target.value)} aria-label="Domain"
                      className="w-full bg-surface border border-subtle rounded-xl px-3 py-2 text-xs text-ink focus:outline-none focus:border-accent">
                      {DOMAINS.map(d => <option key={d} value={d}>{d.charAt(0).toUpperCase()+d.slice(1)}</option>)}
                    </select>
                  </div>
                  <div>
                    <label className="text-xs font-semibold text-ink-muted block mb-1">Variants (2–5)</label>
                    <input type="number" min={2} max={5} value={variants}
                      onChange={e => setVariants(Math.min(5, Math.max(2, parseInt(e.target.value) || 2)))}
                      aria-label="Number of variants"
                      className="w-full bg-surface border border-subtle rounded-xl px-3 py-2 text-xs text-ink focus:outline-none focus:border-accent" />
                  </div>
                </div>
                <div>
                  <label className="text-xs font-semibold text-ink-muted block mb-1">Generations (1-4)</label>
                  <input type="number" min={1} max={4} value={iterations}
                    onChange={e => setIterations(Math.min(4, Math.max(1, parseInt(e.target.value) || 1)))}
                    aria-label="Number of generations"
                    className="w-full bg-surface border border-subtle rounded-xl px-3 py-2 text-xs text-ink focus:outline-none focus:border-accent" />
                  <p className="text-xs text-ink-muted mt-1 leading-relaxed">
                    Each generation after the first evolves the previous winner. With more than one
                    generation and nothing scoring the variants, there is no winner to evolve and each
                    generation starts again from your task - the run will say so.
                  </p>
                </div>
                <div>
                  <label className="text-xs font-semibold text-ink-muted block mb-1">Base Prompt / Task</label>
                  <textarea value={basePrompt} onChange={e => setBasePrompt(e.target.value)} rows={4}
                    placeholder="Describe the task you want to evolve the best response for…"
                    aria-label="Base prompt"
                    className="w-full bg-surface border border-subtle rounded-xl px-4 py-2.5 text-xs text-ink focus:outline-none focus:border-accent resize-none" />
                </div>
                <div>
                  <label className="text-xs font-semibold text-ink-muted block mb-1">Fitness Criteria</label>
                  <input value={fitness} onChange={e => setFitness(e.target.value)} aria-label="Fitness criteria"
                    className="w-full bg-surface border border-subtle rounded-xl px-4 py-2.5 text-xs text-ink focus:outline-none focus:border-accent" />
                </div>
              </div>

              <button type="button" onClick={handleCreate} disabled={!name.trim() || !basePrompt.trim()}
                className="w-full py-3 bg-accent text-accent-ink rounded-xl font-semibold text-xs hover:opacity-90 transition-opacity disabled:opacity-40">
                Create Tournament
              </button>
            </motion.div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
};
