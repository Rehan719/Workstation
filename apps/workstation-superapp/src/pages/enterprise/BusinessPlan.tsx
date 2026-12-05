import React, { useState, useEffect } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { Card, Button } from '@workstation/ui';
import { Target, Loader2, Sparkles, Plus, CheckCircle2, Clock, AlertCircle, Crown, PenLine } from 'lucide-react';
import { provenanceMapBadge, provenanceMapFromTrace, bodyOrNull, bodyDetail, apiJson, errorMessage } from '../../lib/api';
import { PlanOpening } from '../../components/PlanOpening';   // W505 (FU-074) — one component, both pages
import { CadencePanel } from '../../components/CadencePanel';   // W620 (FU-492)

interface Objective {
  id: string; title: string; kpi: string; timeline: string; owner_role: string;
  progress_pct: number; status: string;
  // W265/W284 — the Board directive that landed this objective on the plan (apex traceability)
  directive_id?: string;
  // W266/W274/W280/W284 — the delivery reviews written back by governed runs
  reviews?: { at: string; status?: string; note?: string;
    org_cascade_run?: { run_id: string };
    // W491 (refutation) - the review records WHAT each composed resource did; a bare id list read as
    // "these delivered the objective" when most of them only read state that was already there.
    composition_run?: { run_id: string; real_resources?: { resource: string; outcome?: string }[] };
    transformation?: { transformation_id: string } }[];
}
interface RoadmapPhase { timeline: string; progress_pct: number; complete: boolean; count: number; objectives: { title: string }[] }
interface Roadmap { living: boolean; phases: RoadmapPhase[]; overall_progress_pct: number; current_phase: string | null; next_milestone: { phase: string; title: string } | null; note?: string; unscheduled_count?: number; unparsed_timelines?: string[] }
// W471 — who wrote the opening (the generation's provenance) and which fields the owner set
interface PlanProvenance { served_by?: Record<string, number>; any_external?: boolean; generated_at?: string; preamble?: string; body_pending?: string[]; written?: string[] }
// P3.30 (ledger v16 R3.9) — one §17.3 cadence refresh as the plan stores it (agentic_core/organism/cadence.py)
interface PlanRefresh { layer?: string; at?: string; plan_field?: string; content?: string; applied?: boolean; withheld_reason?: string | null; served_by?: string; is_external?: boolean; provenance_basis?: string; trigger?: string }
interface Plan { provenance?: PlanProvenance; owner_edits?: Record<string, string>; scope: string; owner: string; executive_summary: string; concept: string; mission: string; vision: string; strategy: string; aims: string[]; objectives: Objective[]; roadmap?: Roadmap; updated_at: string | null;
  action_plan?: string; refreshes?: PlanRefresh[] }

// P3.30 (ledger v16 R3.9) — WHAT WROTE THE TEXT ON SCREEN. The latest cadence refresh that was WRITTEN to this
// field, and only while the field still holds that refresh's text: an Owner's edit or a model's draft made
// since is not the cadence's, and saying so would mislabel it. Null means no such refresh is on record.
// W822 (FU-830) - exported: the Cockpit's plan tab reads what wrote a layer through this same helper
export const layerSource = (plan: Plan, field: 'strategy' | 'action_plan'): string | null => {
  const rows = (plan.refreshes ?? []).filter(r => !!r && r.plan_field === field && r.applied !== false);
  const last = rows[rows.length - 1];
  if (!last) return null;
  if (String(last.content ?? '') !== String(plan[field] ?? '')) return null;
  return `Written by the ${field === 'strategy' ? 'strategic' : 'action-plan'} cadence on ${String(last.at ?? '').slice(0, 10) || 'a date not recorded'} — served by ${String(last.served_by ?? 'not recorded')}. ${String(last.provenance_basis ?? 'No basis was recorded for it.')}`;
};

const STATUS_TONE: Record<string, string> = { done: 'text-emerald-400', in_progress: 'text-highlight', blocked: 'text-vital', planned: 'text-slate-500' };

export const BusinessPlan: React.FC = () => {
  const [plan, setPlan] = useState<Plan | null>(null);
  const [busy, setBusy] = useState(false);
  const [newObj, setNewObj] = useState({ title: '', kpi: '', timeline: '', owner_role: 'AI CEO' });
  const [orchestrating, setOrchestrating] = useState('');
  const [orchResult, setOrchResult] = useState<Record<string, any>>({});
  const [sp] = useSearchParams();
  const scope = sp.get('scope') || 'workstation';   // workstation IDBO, or a generated VSB (vsb-xxxx)

  // W488 (refutation) — THE REFUSAL REACHES THE OWNER. The API now answers 503 with the filename and
  // "nothing was written" when the plan cannot be read whole (FU-137) — but this loader called
  // `r.json()` with no `r.ok` check, so the refusal body was stored AS the plan and the very next line
  // of render (`plan.objectives.length`) threw: the Owner got "Render Error — Cannot read properties of
  // undefined" where the system knew, and could say, exactly what was wrong. A page that turns a
  // precise refusal into a crash is the same defect as inventing an answer.
  const [planErr, setPlanErr] = useState('');
  //  W2407 first-impression pass (2026-12-05; the page audit's B2) - A 404 IS NO PLAN, NOT A FILE THAT FAILED. The
  //  route answers 404 "No plan for <scope>." where this account has no plan to read (the workstation's plan is the
  //  administrator's, and another person's entity is answered as one that names none); that was drawn as "The plan
  //  was not read ... Fix or restore the file", which a person who never wrote a plan read as their data lost. A 404
  //  is now the empty state; the "not read" card is kept for a real read failure (a 503: the file is there and could
  //  not be read whole), and for a server that could not be reached
  const [planNone, setPlanNone] = useState('');
  const load = async () => {
    try {
      const r = await fetch(`/api/v1/business-plan?scope=${encodeURIComponent(scope)}`);
      const data = await bodyOrNull(r);
      if (r.status === 404) {
        setPlan(null); setPlanErr('');
        setPlanNone(bodyDetail(data, `No plan for ${scope}.`));
        return;
      }
      setPlanNone('');
      if (!r.ok) {
        setPlan(null);
        setPlanErr(bodyDetail(data, `the plan could not be read (HTTP ${r.status})`));   // W1012 - text, whatever its shape
        return;
      }
      setPlanErr(''); setPlan(data);
    } catch (e: any) {
      setPlan(null); setPlanNone('');
      setPlanErr(`the plan could not be fetched (${errorMessage(e)}) — nothing was changed`);
    }
  };
  useEffect(() => { load(); /* eslint-disable-next-line */ }, [scope]);

  const [actErr, setActErr] = useState('');   // W329 — actions never fail silently
  const [genNote, setGenNote] = useState('');  // W471 — a generation that wrote nothing says so
  // P3.30 (ledger v14 R3[8], v15 R3[14]) — the founder's own description for the Chief's draft
  const [genContext, setGenContext] = useState('');
  // W505 (FU-074) — the owner-edit state, the OPENING field list and the save call all moved into
  // components/PlanOpening.tsx, which BOTH this page and the VSB Cockpit's plan tab now render.
  const generate = async () => {
    setBusy(true);
    setActErr('');
    try {
      // P3.30 — the route has always taken `context` and told the model (and the floor) that it is the person's
      // own text; this page sent the scope alone. Captured before the request.
      const context = genContext.trim();
      const r = await fetch('/api/v1/business-plan/generate', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(context ? { scope, context } : { scope }) });
      if (!r.ok) {
        const ed = bodyDetail(await bodyOrNull(r), '');   // W1013 - a field check by its field (it said JSON)
        setActErr(`Generate failed (HTTP ${r.status})${ed ? `: ${ed}` : ''}`);
      }
      else { const d = await bodyOrNull(r); setGenNote(d?.reason || (d?.written?.length ? `Chief wrote: ${d.written.join(', ')}` : '')); }
      await load();
    } catch { setActErr('Backend unreachable — nothing changed'); }
    setBusy(false);
  };
  //  W988 (FU-399 part 20) - A REFUSAL SAYS THE SERVER'S REASON. These said only the status ("Objective not saved
  //  (HTTP 503)", "Review not recorded (HTTP 404)") and dropped what the server said: the plan file it could not
  //  read, the objective it did not hold. apiJson carries the reason; an unreachable server is said as that.
  const addObjective = async () => {
    if (!newObj.title.trim()) return;
    setBusy(true);
    setActErr('');
    try {
      await apiJson('/api/v1/business-plan/objective', { method: 'POST', body: { scope, ...newObj } });
      setNewObj({ title: '', kpi: '', timeline: '', owner_role: 'AI CEO' });   // the typed objective survives an error
    } catch (e) { setActErr(`The objective was NOT saved: ${errorMessage(e)}`); }
    await load();
    setBusy(false);
  };
  const review = async (oid: string, progress_pct: number, status: string) => {
    setActErr('');
    try {
      await apiJson(`/api/v1/business-plan/objective/${oid}/review`, { method: 'POST', body: { scope, progress_pct, status } });
    } catch (e) { setActErr(`The review was NOT recorded: ${errorMessage(e)}`); }
    load();
  };
  const orchestrate = async (oid: string) => {
    setOrchestrating(oid);
    setActErr('');
    // W492 (FU-210) - a 409 from a pending Mode-3 review gate (and any non-ok or non-JSON answer) was
    // swallowed: the spinner stopped, nothing appeared, and the Owner was never told the delivery had
    // been REFUSED - on a page whose own comment says "actions never fail silently".
    try {
      const r = await fetch(`/api/v1/business-plan/objective/${oid}/orchestrate`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ scope }) });
      const data = await bodyOrNull(r);
      if (!r.ok) {
        const d = data?.detail;
        //  W1013 - a structured refusal by its error or reason; a sentence or a field check as bodyDetail reads it
        const why = (d && typeof d === 'object' && !Array.isArray(d) ? (d.error || d.reason) : bodyDetail(data, '')) || data?.error;
        setActErr(why ? `Delivery refused: ${why}` : `Delivery refused (HTTP ${r.status})`);
      } else if (!data?.tree) {
        setActErr('The orchestrator returned no workflow tree, so nothing is shown for this objective.');
      } else {
        setOrchResult(m => ({ ...m, [oid]: data.tree }));
      }
      await load();
    } catch (e) {
      setActErr(`Delivery could not be attempted: ${errorMessage(e)} - nothing changed`);
    }
    setOrchestrating('');
  };

  const objectives = plan?.objectives || [];      // W488 — never index into a body the API refused to give
  //  W988 - a mean over no objective is not a measurement: null, and the page says there is nothing to measure
  const overall = objectives.length ? Math.round(objectives.reduce((s, o) => s + o.progress_pct, 0) / objectives.length) : null;

  return (
    <div className="space-y-10 pb-24">
      {actErr && <p className="text-vital text-xs font-bold" data-testid="plan-action-error">{actErr}</p>}
      {/* W488 — the plan could not be read: say which file and that nothing was written, never a blank page */}
      {planErr && (
        <Card className="p-6 border-vital/50 bg-vital/5" data-testid="plan-unreadable">
          <div className="flex items-start gap-3">
            <AlertCircle size={18} className="text-vital mt-0.5 shrink-0" />
            <div>
              <h3 className="text-sm font-black text-vital uppercase tracking-wide">The plan was not read — and not replaced</h3>
              <p className="text-xs text-slate-300 font-bold mt-2 leading-relaxed">{planErr}</p>
              <p className="text-[11px] text-slate-500 font-bold mt-2">
                Nothing on this plan was overwritten. Fix or restore the file, then reload — the system will not serve
                an empty plan as yours.
              </p>
              <Button onClick={load} className="mt-4 text-xs">Try reading it again</Button>
            </div>
          </div>
        </Card>
      )}
      {planNone && (
        <Card className="p-6 border-slate-800" data-testid="plan-none">
          <h3 className="text-sm font-black text-white uppercase tracking-wide">No plan has been written here yet</h3>
          <p className="text-xs text-slate-400 font-bold mt-2 leading-relaxed" data-testid="plan-none-said">
            Nothing is lost: there is no plan to show for this account yet. A plan belongs to an enterprise; start a
            Genesis to make yours, and its plan is written there.
          </p>
          <Link to="/genesis" data-testid="plan-none-genesis" className="inline-block mt-4 text-xs font-black uppercase tracking-widest text-highlight">
            Start a Genesis
          </Link>
        </Card>
      )}
      <header>
        <p className="text-[10px] font-black uppercase tracking-[0.3em] text-highlight mb-2">{scope === 'workstation' ? 'Workstation IDBO' : `VSB · ${scope}`} · Living Business Plan</p>
        <h1 className="text-4xl @[640px]:text-5xl font-black tracking-tight text-white uppercase italic">Business Plan</h1>
        <p className="text-slate-500 font-bold mt-2 max-w-2xl leading-relaxed">
          {/* W492 (FU-188) - no twin model is trained; the Chief is the Owner's standing charter */}
          The living plan owned by your <span className="text-highlight">Chief</span> (your standing charter — no twin model is trained) and the Board —
          opening with <span className="text-highlight">Executive Summary · Concept · Vision</span>, then mission, strategy,
          and timelined objectives with KPIs, reviewed for progress. You set direction; the org delivers.
        </p>
      </header>

      {plan && (
        <>
          {genNote && <p className="text-[11px] text-amber-400/90 font-bold" data-testid="plan-generate-note">{genNote}</p>}
          {/* W671 (ledger v16 R3.4) — this card was shown only once an opening or its provenance existed, so a
              plan with nothing recorded gave no way to write one. PlanOpening has its own empty state. */}
            <Card className="p-8 border-highlight/40 bg-gradient-to-br from-highlight/10 to-transparent" data-testid="chiefs-opening">
              <div className="flex items-center gap-3 mb-4 flex-wrap">
                <Crown size={18} className="text-highlight" />
                {/* W617 (FU-491, M2 v8 R3.4) — this heading named the Chief unconditionally, above PlanOpening's own
                    heading that says when the Chief wrote nothing. The outer card names the section; the inner one
                    decides whether it is the Chief's. */}
                <h3 className="text-sm font-black text-white uppercase tracking-wide">Plan Opening — Executive Summary · Concept · Vision</h3>
                {/* W471 (P1.14) — who wrote it: the generation's provenance through the shared map helper; pending fields named */}
                {plan.provenance?.served_by && (() => { const b = provenanceMapBadge(plan.provenance.served_by, plan.provenance.any_external); return (
                  <span className={`text-[9px] font-black uppercase tracking-widest px-1.5 py-0.5 rounded ${b.cls}`} title={b.title} data-testid="plan-provenance">{b.label}</span>
                ); })()}
                {(plan.provenance?.body_pending?.length ?? 0) > 0 && (
                  <span className="text-[9px] text-amber-400/80" data-testid="plan-pending" title="the deterministic floor served these; nothing was written — set them yourself, or generate once the owned model serves">pending the owned model: {plan.provenance!.body_pending!.join(' · ')}</span>
                )}
              </div>
              {/* W505 (FU-074) — the shared component renders the opening, its owner-edited marks, FU-158's
                  per-field template marks and the owner-edit form. It replaces the copy that used to live here:
                  the Cockpit's plan tab had none, and a second copy is how the two drifted apart. */}
              <PlanOpening plan={plan as any} scope={scope} onSaved={load} onError={setActErr} />
            </Card>

          <Card className="p-8 border-highlight/30 bg-highlight/5">
            <div className="flex items-center justify-between mb-4">
              <div className="flex items-center gap-3"><Crown size={18} className="text-highlight" /><h3 className="text-sm font-black text-white uppercase tracking-wide">Strategic Layer</h3></div>
              <Button onClick={generate} disabled={busy} className="flex items-center gap-2 bg-highlight text-sovereign text-xs">
                {busy ? <Loader2 size={14} className="animate-spin" /> : <Sparkles size={14} />} Chief: AI-Generate
              </Button>
            </div>
            <div className="mb-4">
              <label htmlFor="plan-generate-context" className="text-[9px] font-black uppercase tracking-widest text-slate-500 mb-1 block">
                What should the plan cover? <span className="normal-case tracking-normal text-slate-600">(optional — sent with Chief: AI-Generate as your own words)</span>
              </label>
              <textarea id="plan-generate-context" data-testid="plan-generate-context" value={genContext} onChange={e => setGenContext(e.target.value)} rows={2}
                placeholder="Describe the enterprise and what you want from this plan"
                className="w-full bg-slate-900 border border-slate-800 rounded-xl p-3 text-sm text-white placeholder:text-slate-600 focus:outline-none focus:border-highlight/50 resize-none" />
            </div>
            {plan.mission && <Field label="Mission" value={plan.mission} edited={plan.owner_edits?.mission} />}
            {plan.strategy && <Field label="Strategy" value={plan.strategy} edited={plan.owner_edits?.strategy} />}
            {/* P3.30 (ledger v16 R3.9) — a Strategy the cadence derived from the plan's own counts read as a strategy
                somebody composed. What wrote it is said beneath it, in body text. */}
            {plan.strategy && layerSource(plan, 'strategy') && (
              <p className="text-[10px] text-amber-300/80 -mt-2 mb-3 leading-relaxed" data-testid="plan-strategy-source">{layerSource(plan, 'strategy')}</p>
            )}
            {/* P3.30 (ledger v16 R3.9) — THE ACTION-PLAN LAYER WAS SHOWN ON NO PAGE. The plan has carried it since the
                §17.3 cadence was built; it is rendered here with what wrote it, and its absence is said. */}
            <div className="mb-3" data-testid="plan-action-plan">
              <p className="text-[9px] font-black uppercase tracking-widest text-slate-500 mb-1">Action plan (§17.3)</p>
              {typeof plan.action_plan === 'string' && plan.action_plan.trim() ? (
                <>
                  <p className="text-sm text-slate-300 leading-relaxed">{plan.action_plan}</p>
                  <p className="text-[10px] text-amber-300/80 mt-1 leading-relaxed" data-testid="plan-action-plan-source">
                    {layerSource(plan, 'action_plan') ?? 'No cadence refresh on record matches this text, so what composed it is not recorded here.'}
                  </p>
                </>
              ) : (
                <p className="text-[11px] text-slate-500" data-testid="plan-action-plan-absent">No action plan is recorded for this scope: no action-plan refresh has been written to it.</p>
              )}
            </div>
            {/* W615 (FU-487) — a cadence refresh never overwrites the Owner's edit; it is kept as a proposal */}
            {(() => {
              const prop = ((plan as any).refreshes || []).filter((r: any) => r.plan_field === 'strategy' && r.applied === false).slice(-1)[0];
              return prop ? (
                <p className="text-[10px] text-amber-300/80 mt-1" data-testid="cadence-proposal" title={String(prop.content || '')}>
                  The strategic cadence proposed a revision on {String(prop.at).slice(0, 10)} ({String(prop.served_by)}); {String(prop.withheld_reason)}.
                </p>
              ) : null;
            })()}
            <div className="mt-3"><CadencePanel scope={scope} /></div>
            {plan.aims?.length > 0 && (
              <div className="mt-3">
                <p className="text-[9px] font-black uppercase tracking-widest text-slate-500 mb-1">Aims</p>
                <div className="flex flex-wrap gap-2">{plan.aims.map((a, i) => <span key={i} className="px-2 py-0.5 rounded-md bg-slate-800 text-slate-300 text-[10px] font-bold">{a}</span>)}</div>
              </div>
            )}
            {/* W988 (FU-399 part 20) - with no objective this printed "0% overall objective progress · 0 objectives" */}
            <div className="flex items-end gap-3 mt-5 pt-4 border-t border-highlight/20" data-testid="plan-overall">
              {overall !== null ? (
                <>
                  <span className="text-3xl font-black text-emerald-400">{overall}%</span>
                  <span className="text-[10px] font-black uppercase tracking-widest text-slate-500 mb-1.5">overall objective progress · {objectives.length} objective{objectives.length === 1 ? '' : 's'}</span>
                </>
              ) : (
                <span className="text-[11px] font-bold text-slate-500">No objective is recorded on this plan yet, so there is no progress to measure.</span>
              )}
            </div>
          </Card>

          {plan.roadmap && plan.roadmap.phases.length > 0 && (
            <Card className="p-6 border-highlight/30">
              <div className="flex items-center justify-between flex-wrap gap-2 mb-3">
                <h3 className="text-[10px] font-black uppercase tracking-widest text-highlight flex items-center gap-2"><Target size={14} /> Living roadmap</h3>
                <span className="text-[9px] font-black uppercase text-slate-500">overall {plan.roadmap.overall_progress_pct}% · current: {plan.roadmap.current_phase ?? '—'}</span>
                {/* W593 (FU-427) — THE PHASES ARE IN TIME ORDER AND WHAT COULD NOT BE PLACED IS SAID.
                    The roadmap excludes an unparseable timeline from current/next; saying nothing about it
                    here would let the page drop that work silently, which is the defect one layer along. */}
                {!!plan.roadmap.unscheduled_count && (
                  <span data-testid="roadmap-unscheduled"
                        title={`not placed in time: ${(plan.roadmap.unparsed_timelines ?? []).join(', ')} — excluded from current and next, never dropped`}
                        className="ml-2 text-[9px] font-black uppercase text-amber-400">
                    · {plan.roadmap.unscheduled_count} unscheduled
                  </span>
                )}
              </div>
              <div className="space-y-3">
                {plan.roadmap.phases.map((ph, i) => (
                  <div key={i} className={`p-3 rounded-xl border ${ph.timeline === plan.roadmap!.current_phase ? 'bg-highlight/5 border-highlight/40' : 'bg-slate-900 border-slate-800'}`}>
                    <div className="flex items-center justify-between gap-2">
                      <p className="text-[11px] font-black uppercase tracking-wider text-white">{ph.timeline}</p>
                      <span className="text-[9px] font-black text-highlight">{ph.progress_pct}% · {ph.count} obj{ph.complete ? ' ✓' : ''}</span>
                    </div>
                    <div className="mt-2 h-1.5 rounded-full bg-slate-800 overflow-hidden"><div className="h-full bg-highlight" style={{ width: `${ph.progress_pct}%` }} /></div>
                    <div className="mt-2 flex flex-wrap gap-x-3 gap-y-0.5">{ph.objectives.map((o, j) => <span key={j} className="text-[9px] text-slate-400">· {o.title}</span>)}</div>
                  </div>
                ))}
              </div>
              {plan.roadmap.next_milestone && <p className="text-[10px] text-slate-500 mt-3">Next milestone: <span className="text-white font-bold">{plan.roadmap.next_milestone.title}</span> ({plan.roadmap.next_milestone.phase})</p>}
            </Card>
          )}

          <div>
            <h3 className="text-[10px] font-black uppercase tracking-widest text-slate-400 mb-3 flex items-center gap-2"><Target size={14} /> Objectives</h3>
            <div className="space-y-3">
              {plan.objectives.map(o => (
                <Card key={o.id} className="p-5">
                  <div className="flex items-start justify-between gap-3 mb-2">
                    <div className="min-w-0">
                      <p className="font-black text-white text-sm">{o.title}</p>
                      <p className="text-[10px] text-slate-500 mt-0.5">
                        {o.kpi && `KPI: ${o.kpi} · `}{o.timeline && `${o.timeline} · `}owner {o.owner_role}
                        {o.directive_id && <span className="text-highlight" title="Landed by a Chief/Board directive (apex traceability)"> · ⌘ {o.directive_id}</span>}
                      </p>
                    </div>
                    <span className={`text-[10px] font-black uppercase shrink-0 ${STATUS_TONE[o.status] ?? 'text-slate-500'}`}>{o.progress_pct}% · {o.status.replace('_', ' ')}</span>
                  </div>
                  <div className="w-full h-1.5 bg-slate-900 rounded-full overflow-hidden mb-3"><div className="h-full bg-highlight transition-all" style={{ width: `${o.progress_pct}%` }} /></div>
                  <div className="flex gap-2 flex-wrap">
                    <button type="button" onClick={() => review(o.id, Math.min(100, o.progress_pct + 25), o.progress_pct + 25 >= 100 ? 'done' : 'in_progress')} className="text-[9px] font-black uppercase text-highlight border border-highlight/30 px-2 py-1 rounded">+25% progress</button>
                    <button type="button" onClick={() => review(o.id, o.progress_pct, 'blocked')} className="text-[9px] font-black uppercase text-vital border border-vital/30 px-2 py-1 rounded">Mark blocked</button>
                    <button type="button" onClick={() => orchestrate(o.id)} disabled={orchestrating === o.id} className="text-[9px] font-black uppercase text-aura border border-aura/30 px-2 py-1 rounded flex items-center gap-1 disabled:opacity-50">
                      {orchestrating === o.id ? <Loader2 size={10} className="animate-spin" /> : <Crown size={10} />} Chief: deliver via tree
                    </button>
                  </div>
                  {/* W284 — the delivery-review history governed runs wrote back (cascade ·
                      composition · transformation), previously invisible */}
                  {(o.reviews ?? []).length > 0 && (
                    <details className="mt-3 bg-slate-950 rounded-xl border border-slate-800">
                      <summary className="text-[9px] font-black uppercase tracking-widest text-slate-500 px-3 py-2 cursor-pointer">
                        Delivery reviews ({o.reviews!.length}) — written back by governed runs
                      </summary>
                      <div className="px-3 pb-3 space-y-1.5">
                        {o.reviews!.slice(-5).reverse().map((rv, i) => (
                          <div key={i} className="flex flex-wrap items-center gap-1.5 border-t border-slate-900 first:border-t-0 pt-1.5 first:pt-0">
                            <span className="text-[8px] text-slate-600">{rv.at}</span>
                            {rv.org_cascade_run && <span className="text-[8px] font-black uppercase px-1.5 py-0.5 rounded bg-fuchsia-500/15 text-fuchsia-300">§5 cascade {rv.org_cascade_run.run_id}</span>}
                            {rv.composition_run && (() => {
                              const rs = rv.composition_run!.real_resources || [];
                              const ran = rs.filter(x => x.outcome === 'produced').length;
                              return (
                                <span className="text-[8px] font-black uppercase px-1.5 py-0.5 rounded bg-aura/15 text-aura"
                                      data-testid={`review-composition-${rv.composition_run!.run_id}`}
                                      title={rs.length
                                        ? rs.map(x => `${x.resource}: ${x.outcome || 'outcome not recorded'}`).join(' | ')
                                        : 'this review records no resource outcomes'}>
                                  §7 composition {rv.composition_run!.run_id}
                                  {rs.length ? ` · ${ran} of ${rs.length} ran an engine` : ''}
                                </span>
                              );
                            })()}
                            {rv.transformation && <span className="text-[8px] font-black uppercase px-1.5 py-0.5 rounded bg-sky-500/15 text-sky-300">transformation {rv.transformation.transformation_id}</span>}
                            {rv.note && <span className="text-[9px] text-slate-400">{rv.note.slice(0, 120)}</span>}
                          </div>
                        ))}
                      </div>
                    </details>
                  )}
                  {orchResult[o.id] && (
                    <div className="mt-3 p-3 rounded-xl bg-aura/5 border border-aura/20">
                      <div className="flex items-center flex-wrap gap-2 mb-1.5">
                        <span className="text-[8px] font-black uppercase tracking-widest text-aura">Chief workflow-tree</span>
                        <span className="text-[8px] font-black uppercase px-1.5 py-0.5 rounded bg-highlight/15 text-highlight">decision: {orchResult[o.id].decision?.recommendation ?? '—'}</span>
                        <span className={`text-[8px] font-black uppercase px-1.5 py-0.5 rounded ${orchResult[o.id].consensus?.choice === 'proceed' ? 'bg-emerald-500/15 text-emerald-400' : 'bg-slate-800 text-slate-400'}`}>consensus: {orchResult[o.id].consensus?.choice ?? 'none'}</span>
                        <span className="text-[8px] font-black uppercase px-1.5 py-0.5 rounded bg-slate-900 text-slate-400">{orchResult[o.id].node_count} nodes</span>
                        {/* W490 (refutation) — the SAME tree the cockpit badges. business_plan.py now
                            sends the per-node served_by trace; this page renders `final` as a delivered
                            decision and said nothing about what composed the nodes. */}
                        {(() => { const tr = orchResult[o.id];
                          const b = provenanceMapBadge(provenanceMapFromTrace(tr.nodes), tr.any_external);
                          return <span data-testid="plan-tree-provenance" className={`text-[8px] font-black uppercase px-1.5 py-0.5 rounded ${b.cls}`} title={b.title}>{b.label}</span>; })()}
                        {orchResult[o.id].ueg_hash && <span className="text-[8px] font-mono text-slate-600" title={orchResult[o.id].ueg_hash}>UEG {orchResult[o.id].ueg_hash.slice(0, 12)}…</span>}
                      </div>
                      <p className="text-[10px] text-slate-400 whitespace-pre-wrap line-clamp-4">{orchResult[o.id].final}</p>
                    </div>
                  )}
                </Card>
              ))}
            </div>
          </div>

          <Card className="p-6">
            <h3 className="text-[10px] font-black uppercase tracking-widest text-slate-400 mb-3 flex items-center gap-2"><Plus size={14} /> Add Objective</h3>
            <div className="grid grid-cols-1 @[560px]:grid-cols-4 gap-2 mb-3">
              <input value={newObj.title} onChange={e => setNewObj({ ...newObj, title: e.target.value })} placeholder="Objective" className="bg-slate-900 border border-slate-800 rounded-lg p-2.5 text-sm text-white @[560px]:col-span-2" />
              <input value={newObj.kpi} onChange={e => setNewObj({ ...newObj, kpi: e.target.value })} placeholder="KPI" className="bg-slate-900 border border-slate-800 rounded-lg p-2.5 text-sm text-white" />
              <input value={newObj.timeline} onChange={e => setNewObj({ ...newObj, timeline: e.target.value })} placeholder="Timeline" className="bg-slate-900 border border-slate-800 rounded-lg p-2.5 text-sm text-white" />
            </div>
            <Button onClick={addObjective} disabled={busy || !newObj.title.trim()} className="bg-highlight text-sovereign text-xs flex items-center gap-2"><Plus size={13} /> Add</Button>
          </Card>
        </>
      )}
    </div>
  );
};

const Field: React.FC<{ label: string; value: string; edited?: string }> = ({ label, value, edited }) => (
  <div className="mb-3">
    <p className="text-[9px] font-black uppercase tracking-widest text-slate-500 mb-1">{label}
      {edited && <span className="ml-2 text-emerald-400/80 normal-case tracking-normal" title={`set by the owner at ${edited}`} data-testid="plan-owner-edited">owner-edited</span>}
    </p>
    <p className="text-sm text-slate-300 leading-relaxed">{value}</p>
  </div>
);
