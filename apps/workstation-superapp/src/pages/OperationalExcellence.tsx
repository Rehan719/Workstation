import React, { useEffect, useState } from 'react';
import { provenanceBadge, apiJson } from '../lib/api';
import { ReadFailures, useReadFailures } from '../components/ReadFailures';   // W986
import { OpsToday } from './ops/OpsToday';   // W2105 (merged round A03): the morning brief's "Today" panel
import { OpsIncidents } from './ops/OpsIncidents';   // W2106 (merged round G06): incidents and problems, read only
import { Card } from '@workstation/ui';
import { Gauge, TrendingUp, Cpu, CheckCircle2, Loader2 } from 'lucide-react';

// W495 (FU-125, S7.3) - `success` was recorded as "the run returned text", which the deterministic
// floor always does, so every rate here was 1.0 by construction. The rate now covers gate-ASSESSED runs
// only and is NULL when none were assessed; `produced` is the separate, weaker fact.
interface Summary {
  total_runs: number; success_rate: number | null; in_house_rate: number | null;   // W986 - null: no run recorded
  distinct_resources: number; top_resource: string | null; kinds: string[];
  assessed_runs?: number; unassessed_runs?: number;
  success_rate_basis?: string; produced_rate?: number;
  // W672 (ledger v16 R4.7) - how much of the in-house rate is a caller's claim
  caller_reported_runs?: number; in_house_rate_excluding_caller_reported?: number | null; in_house_rate_basis?: string;
  // W855 (FU-1142) - how many of the rows read were recorded before the suite's store was isolated; they stay by decision
  rows_before_suite_isolation?: number; rows_undated?: number; rows_before_suite_isolation_basis?: string;
  //  W1762 (P3.30) - what the Learning Loop shows, in the server's words, and the composition runs that started and did
  //  not finish (their process ended before they returned)
  shows?: string;
  not_finished?: { read: boolean; count: number | null; said: string;
                   runs: { run_id: string; name?: string; composition_id?: string; started_at?: string; state: string }[] };
}
// W583 (P3.25) — what the platform records when it FAILS. `state` is three-valued on purpose and the
// page MUST distinguish the last two: no failures over a populated ledger is a reliability statement; no
// failures over an EMPTY one is the absence of any statement, and showing both as a green zero is exactly
// the untruth this item was written against.
interface FailureRow {
  route?: string; method?: string | null; failure_class?: string | null;
  at?: string; cause_established?: boolean; basis?: string;
}
interface Failures {
  failures: FailureRow[];
  total_failures: number;
  ledger_rows: number;
  state: 'failures_recorded' | 'none_recorded' | 'nothing_recorded_at_all';
  basis: string;
  recording_since?: string | null;
}

interface Ranking {
  resource: string; kind: string; runs: number; success_rate: number | null;
  avg_duration_ms: number; in_house_rate: number; last_seen: string;
  assessed_runs?: number; unassessed_runs?: number;
  produced_rate?: number; success_basis?: string;
}
interface Outcome {
  id: string; kind: string; resource: string; served_by: string;
  is_external: boolean; duration_ms: number; success: boolean | null; created_at: string;
  produced?: boolean; quality_gate?: boolean | null; success_basis?: string;
  reported_by?: string;   // W672 - 'caller' when the row was written over the public route
  budget?: string;        // W847 (FU-1121) - whether this run's seconds were spent, or held by the run around it
}
interface ModelHealth { name: string; runs: number; success_rate: number; avg_ms: number; deprioritised: boolean;
  // W577 (FU-298) — a declared baseline that could not be read does not leave a model unscored: it
  // scores it on rows the baseline was declared to EXCLUDE, so the rate reads worse than the truth
  // and the colour below — which means "the orchestrator demoted this" — can be wrong.
  success_rate_is_incomplete?: boolean; success_rate_basis?: string }

//  W986 - a rate the server did not give is not a zero
const pct = (n: number | null | undefined) => (typeof n === 'number' ? `${Math.round(n * 100)}%` : 'not measured');

export const OperationalExcellence: React.FC = () => {
  const [summary, setSummary] = useState<Summary | null>(null);
  const [rankings, setRankings] = useState<Ranking[]>([]);
  const [rankingsBasis, setRankingsBasis] = useState('');   // W873 (FU-1039) - what the ranking ranks
  const [outcomes, setOutcomes] = useState<Outcome[]>([]);
  const [models, setModels] = useState<ModelHealth[]>([]);
  const [callerModelBasis, setCallerModelBasis] = useState('');   // W1681 (FU-1904) - a caller's model rows
  const [failures, setFailures] = useState<Failures | null>(null);   // W583 (P3.25)
  const { failures: readFailures, note: noteRead } = useReadFailures();
  const [loading, setLoading] = useState(true);

  //  W986 (FU-399 part 18) - EACH READ STANDS ON ITS OWN. The five sat in one Promise.all, so a refusal of any one
  //  showed "Failed to load operational metrics" in place of all five, without saying which or why. A failure is
  //  said by what it was reading, with the server's reason, and the other sections show what was read.
  useEffect(() => {
    Promise.allSettled([
      apiJson('/api/v1/operations/summary').then(setSummary).catch(noteRead('the summary')),
      apiJson('/api/v1/operations/rankings').then(r => {
        setRankings(r.rankings || []);
        setRankingsBasis(typeof r.basis === 'string' ? r.basis : 'What this ranking ranks was not stated by the server.');
      }).catch(noteRead('the rankings')),
      apiJson('/api/v1/operations/outcomes?limit=40').then(o => setOutcomes(o.outcomes || [])).catch(noteRead('the outcomes')),
      apiJson('/api/v1/operations/model-health').then(m => {
        setModels(m.models || []);
        //  W1681 (FU-1904) - the model rows a caller wrote are kept and score no model: how many, in the route's words
        setCallerModelBasis(typeof m.caller_reported_rows === 'number' && m.caller_reported_rows > 0
          && typeof m.caller_reported_basis === 'string' ? m.caller_reported_basis : '');
      }).catch(noteRead('the model health')),
      apiJson('/api/v1/operations/failures?limit=20')
        .then(f => setFailures(f && typeof f === 'object' && 'state' in f ? (f as Failures) : null))
        .catch(noteRead('the failures')),
    ]).finally(() => setLoading(false));
  }, []);

  return (
    <div className="space-y-8 pb-24">
      <header>
        <p className="text-[10px] font-black uppercase tracking-[0.3em] text-highlight mb-2">IDBO · Operational Excellence</p>
        <h1 className="text-4xl @[640px]:text-5xl font-black tracking-tight text-white uppercase italic">Learning Loop</h1>
        {/* W1762 (P3.30) - what this page shows is the server's sentence: the outcomes recorded, how an attempt that
            did not finish ended, and that a run which started and did not finish is listed below as such */}
        {summary?.shows && (
          <p className="text-slate-500 font-bold mt-2 max-w-2xl leading-relaxed" data-testid="ops-shows">{summary.shows}</p>
        )}
      </header>

      <OpsToday />
      <OpsIncidents />

      <ReadFailures failures={readFailures} />

      {loading && (
        <div className="flex items-center gap-2 text-[11px] font-bold text-slate-500"><Loader2 size={14} className="animate-spin" /> Loading operational metrics…</div>
      )}

      {summary && (
        <div className="grid grid-cols-2 @[640px]:grid-cols-4 gap-3">
          <Stat icon={Gauge} label="Total runs" value={String(summary.total_runs)} />
          {/* W495 (FU-125, S7.3) - this printed "100%" over a figure recorded as "the run returned
              text", which the deterministic floor always does, so it could not come out lower. The rate
              now covers gate-ASSESSED runs only and is null when none were assessed. */}
          <Stat icon={CheckCircle2} label="Success rate (gate-assessed)"
                value={summary.success_rate === null || summary.success_rate === undefined
                  ? 'not assessed' : pct(summary.success_rate)} />
          <Stat icon={Cpu} label="In-house rate" value={pct(summary.in_house_rate)} />
          <Stat icon={TrendingUp} label="Resources" value={String(summary.distinct_resources)} />
        </div>
      )}
      {summary?.in_house_rate_basis && (
        <p className="text-[10px] text-slate-500 leading-relaxed" data-testid="ops-in-house-basis">
          In-house rate: {summary.in_house_rate_basis}
          {(summary.caller_reported_runs ?? 0) > 0 && typeof summary.in_house_rate_excluding_caller_reported === 'number'
            ? ` Without those rows the rate is ${pct(summary.in_house_rate_excluding_caller_reported)}.` : ''}
        </p>
      )}
      {summary?.rows_before_suite_isolation_basis && ((summary.rows_before_suite_isolation ?? 0) > 0 || (summary.rows_undated ?? 0) > 0) && (
        <p className="text-[10px] text-slate-500 leading-relaxed" data-testid="ops-before-isolation">
          {summary.rows_before_suite_isolation_basis}
        </p>
      )}
      {summary?.not_finished && (
        <div className="text-[10px] text-amber-300 leading-relaxed space-y-0.5" data-testid="ops-not-finished">
          <p data-testid="ops-not-finished-said">{summary.not_finished.said}.</p>
          {summary.not_finished.runs.map(r => (
            <p key={r.run_id} data-testid="ops-not-finished-run">{r.name ?? r.composition_id} ({r.run_id}), started {r.started_at}: {r.state}.</p>
          ))}
        </div>
      )}
      {summary?.success_rate_basis && (
        <p className="text-[10px] text-amber-400/80 leading-relaxed" data-testid="ops-success-basis">
          {summary.success_rate_basis}
          {typeof summary.produced_rate === 'number'
            ? ` Output was produced on ${pct(summary.produced_rate)} of runs — a different measure.` : ''}
        </p>
      )}

      {/* Rankings */}
      <div>
        <h3 className="text-[10px] font-black uppercase tracking-widest text-slate-400 mb-3 flex items-center gap-2"><TrendingUp size={14} /> Resource rankings</h3>
        {!loading && rankings.length === 0 && <p className="text-[11px] text-slate-600">No runs recorded yet — run a swarm, produce a deliverable, or orchestrate a transformation, and outcomes will appear here.</p>}
        {rankings.length > 0 && rankingsBasis && (
          <p data-testid="rankings-basis" className="text-[10px] text-slate-500 mb-2 max-w-3xl leading-relaxed">{rankingsBasis}</p>
        )}
        {rankings.length > 0 && (
          <Card className="p-0 overflow-hidden">
            <table className="w-full text-left">
              <thead>
                <tr className="text-[8px] font-black uppercase tracking-widest text-slate-600 border-b border-slate-900">
                  <th className="p-3">Resource</th><th className="p-3">Runs</th><th className="p-3">Success</th>
                  <th className="p-3">In-house</th><th className="p-3">Avg ms</th>
                </tr>
              </thead>
              <tbody>
                {rankings.map((r, i) => (
                  <tr key={r.resource} className={`text-[11px] ${i % 2 ? 'bg-slate-950/40' : ''}`}>
                    <td className="p-3 font-bold text-white">{r.resource} <span className="text-[8px] text-slate-600 uppercase">{r.kind}</span></td>
                    <td className="p-3 text-slate-400">{r.runs}</td>
                    {/* an emerald 100% for a resource nothing ever gate-assessed */}
                    <td className="p-3">
                      {r.success_rate === null || r.success_rate === undefined
                        ? <span className="text-slate-500" title={r.success_basis}>not assessed{typeof r.unassessed_runs === 'number' ? ` (${r.unassessed_runs} run${r.unassessed_runs === 1 ? '' : 's'})` : ''}</span>
                        : <span className="text-emerald-400 font-bold" title={r.success_basis}>{pct(r.success_rate)}
                            <span className="text-[8px] text-slate-500 font-normal"> of {r.assessed_runs} assessed</span>
                          </span>}
                    </td>
                    <td className="p-3"><span className={r.in_house_rate >= 1 ? 'text-aura font-bold' : 'text-amber-400'}>{pct(r.in_house_rate)}</span></td>
                    <td className="p-3 text-slate-500">{r.avg_duration_ms}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </Card>
        )}
      </div>

      {/* Model performance — the fabric's learning (W7) */}
      {models.length > 0 && (
        <div>
          <h3 className="text-[10px] font-black uppercase tracking-widest text-slate-400 mb-1 flex items-center gap-2"><Cpu size={14} /> Model performance — the fabric's learning</h3>
          {/* §6 (W426) — this described the pre-W380 rule. The threshold moved 0.6 -> 0.25 and
              probation was added; the old copy quoted the 0.6 figure as a percentage and never
              mentioned probation, so the page explained a policy the fabric had stopped using.
              The guard forbids that figure appearing anywhere in this file, comments included —
              which is why it is referred to and not reproduced here. */}
          <p className="text-[9px] text-slate-600 mb-3">
            A non-native model ranks <em>below</em> the always-available native floor only when it is
            effectively dead — at least 5 attempts in the window <em>and</em> under 25% success.
            Ordering a model after the floor means it is never tried at all (the floor always
            answers), so demotion is reserved for that, not for merely imperfect: every failure is
            caught by the floor anyway, and the real cost of trying is latency, not a broken
            response. A demoted model is not exiled — after 10 minutes untried it earns one fresh
            attempt (probation) and returns to the preferred set if it succeeds.
          </p>
          <Card className="p-0 overflow-hidden">
            <table className="w-full text-left">
              <thead>
                <tr className="text-[8px] font-black uppercase tracking-widest text-slate-600 border-b border-slate-900">
                  <th scope="col" className="p-3">Model</th><th scope="col" className="p-3">Attempts</th>
                  <th scope="col" className="p-3">Success</th><th scope="col" className="p-3">Avg ms</th><th scope="col" className="p-3">Status</th>
                </tr>
              </thead>
              <tbody>
                {models.map((m, i) => (
                  <tr key={m.name} className={`text-[11px] ${i % 2 ? 'bg-slate-950/40' : ''}`}>
                    <td className="p-3 font-bold text-white">{m.name}</td>
                    <td className="p-3 text-slate-400">{m.runs}</td>
                    {/* §6 (W426) — coloured against the threshold that ACTUALLY governs demotion.
                        W380 moved the floor from 0.6 to 0.25 ("only an effectively-dead model goes
                        behind the floor", orchestrator.py:69) and this cell was never updated, so a
                        model at 0.4 rendered amber — reading as failing — while the orchestrator
                        still preferred it. The colour now means what the system does. */}
                    <td className="p-3"><span className={m.success_rate >= 0.25 ? 'text-emerald-400 font-bold' : 'text-amber-400 font-bold'}
                      title={m.success_rate >= 0.25
                        ? 'Above the 0.25 demotion floor — this model is still preferred by the orchestrator.'
                        : 'Below the 0.25 demotion floor — effectively dead, so it ranks behind the deterministic native floor. It earns one fresh attempt after 10 minutes untried (probation).'}>{pct(m.success_rate)}</span>
                      {m.success_rate_is_incomplete && (
                        <span data-testid="model-rate-incomplete" title={m.success_rate_basis}
                              className="ml-1 text-[8px] font-black uppercase px-1 py-0.5 rounded bg-amber-500/20 text-amber-400">
                          may read worse than the truth
                        </span>
                      )}</td>
                    <td className="p-3 text-slate-500">{m.avg_ms}</td>
                    <td className="p-3">{m.deprioritised
                      ? <span className="text-[8px] font-black uppercase px-1.5 py-0.5 rounded bg-amber-500/20 text-amber-400">deprioritised</span>
                      : <span className="text-[8px] font-black uppercase px-1.5 py-0.5 rounded bg-emerald-500/10 text-emerald-400">preferred</span>}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </Card>
        </div>
      )}

      {/* W1681 (FU-1904) - the model rows a caller wrote through POST /operations/record are kept and score no model:
          how many, said in the route's own words, whether or not any model is measured */}
      {callerModelBasis && (
        <p data-testid="model-caller-reported" className="text-[9px] text-amber-400">{callerModelBasis}</p>
      )}

      {/* W583 (P3.25) — WHAT THE PLATFORM RECORDS WHEN IT FAILS. Until this item, an uncaught 500 left no
          record anywhere: the app had exactly one exception handler and it was for request validation.
          THE EMPTY CASE IS THE HARD PART and the bar names it: "nothing recorded" is its own state, never
          health. So an EMPTY ledger renders amber and says it is not a reliability statement, while no
          failures over a populated ledger renders green and is one. A single green zero for both is the
          untruth this item was written against. No row claims a CAUSE — the handler knows the exception
          class, the route and the time, and a class name is not a diagnosis. */}
      {failures && (
        <div data-testid="ops-failures">
          <h3 className="text-[10px] font-black uppercase tracking-widest text-slate-400 mb-3">
            Recorded failures ({failures.total_failures})
          </h3>
          {failures.state === 'nothing_recorded_at_all' ? (
            <p data-testid="ops-failures-nothing-recorded"
               className="text-[11px] font-bold text-amber-400 leading-relaxed p-3 rounded-lg bg-amber-500/10 border border-amber-500/20">
              Nothing has been recorded at all — the outcome ledger is empty, so this is NOT a statement
              that nothing has failed. {failures.basis}
            </p>
          ) : failures.state === 'none_recorded' ? (
            <p data-testid="ops-failures-none"
               className="text-[11px] font-bold text-emerald-400 leading-relaxed p-3 rounded-lg bg-emerald-500/10 border border-emerald-500/20">
              No failure recorded across {failures.ledger_rows} outcome row(s) — recording is working and
              nothing reached the handler
              {failures.recording_since ? `, with the record starting ${failures.recording_since}` : ''}.
              {' '}{failures.basis}
            </p>
          ) : (
            <div className="space-y-1.5">
              {failures.failures.map((f, i) => (
                <div key={`${f.route}-${f.at}-${i}`}
                     className="text-[10px] p-2 rounded-lg bg-slate-950 border border-amber-900/40">
                  <div className="flex items-center gap-2 flex-wrap">
                    <span className="text-vital font-black">✕</span>
                    <span className="font-mono font-bold text-white">{f.method} {f.route}</span>
                    <span className="font-mono text-amber-400">{f.failure_class}</span>
                    <span className="text-slate-500">{f.at}</span>
                    {/* the record never claims a cause, and the card says so rather than letting a class
                        name read as an explanation */}
                    {f.cause_established === false && (
                      <span data-testid="ops-failure-no-cause"
                            className="text-[9px] font-black uppercase px-1.5 py-0.5 rounded bg-slate-800 text-slate-400">
                        cause not established
                      </span>
                    )}
                  </div>
                  {f.basis && <p className="text-[10px] text-slate-500 mt-1 leading-relaxed">{f.basis}</p>}
                </div>
              ))}
              <p className="text-[10px] text-slate-500 leading-relaxed">{failures.basis}</p>
            </div>
          )}
        </div>
      )}

      {/* Recent outcomes */}
      <div>
        <h3 className="text-[10px] font-black uppercase tracking-widest text-slate-400 mb-3">Recent outcomes ({outcomes.length})</h3>
        <div className="space-y-1.5">
          {outcomes.map(o => (
            <div key={o.id} className="flex items-center gap-2 text-[10px] p-2 rounded-lg bg-slate-950 border border-slate-900">
              {/* W666 (ledger v16 R4.1) - the mark is read from the quality gate; a run nothing assessed is not ticked */}
              {o.quality_gate === true
                ? <span data-testid="outcome-mark" title={o.success_basis || 'passed the quality gate'}><CheckCircle2 size={11} className="text-emerald-400" /></span>
                : o.quality_gate === false || !(o.produced ?? o.success)
                  ? <span data-testid="outcome-mark" className="text-vital" title={o.success_basis || 'did not pass'}>✕</span>
                  : <span data-testid="outcome-mark" className="text-slate-500" title={o.success_basis || 'produced output; nothing assessed it'}>–</span>}
              <span className="font-bold text-white">{o.resource}</span>
              <span className="text-slate-600 uppercase">{o.kind}</span>
              {o.reported_by === 'caller' && (
                <span data-testid="outcome-caller-reported" className="text-[8px] font-black uppercase px-1.5 py-0.5 rounded bg-amber-500/15 text-amber-400"
                      title="written through POST /operations/record: what served this run is the caller's claim, not something the platform observed">caller-reported</span>
              )}
              {(() => { const b = provenanceBadge(o.served_by, o.is_external); return <span className={`ml-auto text-[8px] font-black uppercase px-1.5 py-0.5 rounded ${b.cls}`} title={b.title}>{b.label}</span>; })()}
              <span className="text-slate-600" data-testid="outcome-budget" title={o.budget ?? 'recorded before W847 said whether its seconds were spent'}>
                {o.duration_ms}ms{o.budget?.startsWith('held') ? ' · held by the run around it' : ''}
              </span>
            </div>
          ))}
          {!loading && outcomes.length === 0 && <p className="text-[11px] text-slate-600">No outcomes recorded yet.</p>}
        </div>
      </div>
    </div>
  );
};

const Stat: React.FC<{ icon: React.ElementType; label: string; value: string }> = ({ icon: Icon, label, value }) => (
  <Card className="p-4">
    <div className="flex items-center gap-2 mb-1"><Icon size={14} className="text-aura" /><p className="text-[9px] font-black uppercase tracking-widest text-slate-500">{label}</p></div>
    <p className="text-2xl font-black text-white">{value}</p>
  </Card>
);
