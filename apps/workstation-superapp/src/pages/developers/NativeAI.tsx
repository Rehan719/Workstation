import React, { useEffect, useRef, useState } from 'react';
import { Card, Button } from '@workstation/ui';
import { Cpu, Network, Loader2, CheckCircle2, Circle, ShieldCheck, Server, Globe, Plus, Trash2, Play, Save, Activity } from 'lucide-react';
import { apiJson, errorMessage, provenanceBadge, provenanceMapBadge, provenanceMapFromTrace, qmsChip, bodyOrNull, bodyDetail } from '../../lib/api';
import { asClause } from '../../lib/api';   // W1062 - a save's reason as a clause: the sentence ends once
import { ReadFailures, useReadFailures } from '../../components/ReadFailures';   // W929
import { Technical } from '../../components/TechnicalDetails';   // W1257 - the technical labels, behind one switch
import { AskPerson } from '../../components/AskPerson';   // W1797 (G14): retiring a cascade cannot be undone
import { RichText, plainAnswer } from '../../components/RichText';   // W2701 - a floor or model answer is drawn clean, never raw markdown or the floor's own notes
import { PoolPanel } from './PoolPanel';   // W2507, W2508 (G20) - the model pool by slot (held: review accounts, the administrator)

interface ModelResource {
  name: string; kind: string; available: boolean; is_external: boolean; model?: string; note?: string;
}
interface Status {
  posture: string; external_allowed: boolean; owned_resources_available: string[];
  selection_order: string[]; guarantee: string; resources: ModelResource[];
  active_model?: string; active_model_label?: string; is_real_model?: boolean;
  // W1242c - what serves next, by what a call declares (read now, nothing called)
  next_to_serve?: { declared_class: { resource: string; is_model: boolean; basis: string };
                    no_class: { resource: string; is_model: boolean; basis: string }; basis: string };
  mode?: string; floor_active?: boolean; floor_note?: string | null;
  floor_active_basis?: string;   // W458 — the row the verdict was computed from
}
interface Capability { name: string; endpoint: string; kind: string; source: string; in_house: boolean; description: string }
interface SwarmStep { step: number; role: string; served_by: string; output: string }
interface Checkpoint { pre_allowed?: boolean; post_checked?: boolean; post_compliant?: boolean; recorded?: boolean; refused_reason?: string; violations?: string[] }
interface SwarmRun { agent: string; stages: number; trace: SwarmStep[]; final: string; any_external: boolean; governance_checkpoint?: Checkpoint }
// W619 (FU-496) — the governance checkpoint, shown where the result is read. No surface rendered it before.
const CheckpointChip: React.FC<{ c?: Checkpoint }> = ({ c }) => !c ? null : (
  <span data-testid="governance-checkpoint" className={`text-[8px] font-black uppercase px-2 py-0.5 rounded ${c.pre_allowed === false || c.post_compliant === false ? 'bg-vital/20 text-vital' : 'bg-slate-900 text-slate-400'}`}
        title={c.violations?.length ? `violations: ${c.violations.join(', ')}` : (c.refused_reason || '')}>
    {c.pre_allowed === false ? 'gate: refused' : c.post_compliant === false ? 'gate: output non-compliant' : 'gate: checked'}{c.recorded === false ? ' · NOT recorded' : ''}
  </span>
);
// P3.31 (round 9, FU-684) - `model` is the OWNED resource a stage asks for. The API has kept it since W645
// and this type dropped it, so loading a cascade for edit and saving it again erased every stage's choice.
interface Stage { role: string; instruction: string; model?: string }
interface TreeNodeDef { id: string; role: string; depends_on: string[] }
interface TreeNodeResult extends TreeNodeDef { served_by: string; is_external: boolean; output: string }
interface TreeGovernance { governed_by: string; qms_passed: boolean | null; qms_basis?: string; qms_coverage_proxy: number; dcms_hash: string; dcms_algo: string; dcms_version: number }
interface TreeDecision { recommendation: string | null; consistency: number | null; worst_case_utility: number | null; method: string; stressors: string[]; basis?: string }
// W494 (FU-135) — three-state: null means the branches were floor-served scaffolds, so an overlap
// measured over them says nothing about integration. It used to be a bool and null painted as near-copy.
interface TreeValidation { max_branch_overlap: number; integrated: boolean | null; branches_checked: number;
  method: string; integrated_basis?: string }
interface TreeConsensus { reached: boolean; choice: string | null; threshold: number; votes: Record<string, string>; proceed_fraction: number | null; method: string; basis?: string }
interface TreeSignal { input_strength: number; activation: number; supra_threshold: boolean; k50: number; hill: number; basis: string; method: string }
// P3.32 (round 8) - a behavioural baseline record. `passed` is three-state: null is "not read" (the tier did
// not serve that case). `established`, `basis` and `identity_basis` are the server's own sentences.
interface BaselineCase {
  case: string; set: string; control: boolean; served_by?: string | null; on_target: boolean;
  marker_present: boolean; passed: boolean | null; passed_basis?: string;
  check?: string;     // W843 (FU-1090) - the computed check the case was read on (contains, contains_not, only, json_keys)
  reply_excerpt: string; reply_chars: number; reply_truncated?: boolean; reply_sha256: string;
  reply_withheld?: string;
}
interface BaselineRun {
  run_id: string; at: string; tier: string; trigger?: string; served_target: boolean;
  counts: { passed: number; failed: number; not_read: number }; established: string; basis?: string;
  serving: { identity: string | null; identity_basis: string;
             //  W844 (FU-1091) - the options sent, and the runtime whose defaults applied, in the server's words
             settings?: { sampling?: string; options_sent?: Record<string, unknown>;
                          runtime?: { name: string; version: string | null } } };
  settings_compared?: string;
  case_sets: { public: { version: string; digest: string; cases: number };
               heldout: { version: string; digest: string; cases: number } };
  cases: BaselineCase[]; reproduction_of?: string | null;
  reproduction?: { reproduced: boolean; basis: string } | null;
}
interface BaselineList {
  runs: BaselineRun[]; tiers: { tier: string; latest_run_id: string | null; basis: string; reproducibility?: string }[];
  listing_is_incomplete?: boolean; listing_basis?: string; basis: string; trigger?: string;
  reproducibility_basis?: string;
}
// P3.32 clause 3 - what each model-describing route rests on, in the server's words (GET /evidence-levels)
interface EvidenceLevels {
  surfaces: { path: string; level: string; rests_on: string; stated_in_its_own_answer?: boolean }[];
  boundary: string; scope?: string;
  claims_check?: { result_words: string[]; where: string; basis: string;
                   //  W845 (FU-892) - what the scan reads, and what it does not
                   scope?: { roots: string[]; suffixes: string[]; not_read: string } };
}
// P3.32 (W745) - the installed models as the local runtime describes them (GET /lifecycle/installed). Each
// field is the runtime's own; null means it was not reported, and `not_reported` names each such field.
interface InstalledModel {
  name: string; routing_name: string; digest: string | null; size_bytes: number | null;
  parameter_size: string | null; quantization_level: string | null; family: string | null; format: string | null;
  parameter_count: number | null; capabilities: string[] | null; modified_at: string | null;
  licence: { first_line: string; chars: number; sha256: string; basis: string } | null;
  //  W1766 (M19) - a licence family is read from the licence text, never from the family tag
  licence_read?: boolean; licence_family?: string | null; licence_family_basis?: string; family_is?: string;
  show_read: boolean; show_basis: string | null; not_reported: string[];
}
interface InstalledModels { read: boolean; read_at: string; read_from: string | null; models: InstalledModel[]; basis: string }
// ... and the candidate register (GET /lifecycle/candidates): leads, not downloads. `downloaded`, `evaluated` and
// `configured_default` are three-state, read by the server from the runtime's list, the stored records and the
// configured model name; `state` is its sentence.
interface CandidateLead {
  id: string; name: string; licence: string; runtime_tag: string | null; notes: string; licence_basis: string;
  downloaded: boolean | null; downloaded_basis: string; evaluated: boolean | null; evaluated_basis: string; state: string;
  configured_default: boolean | null; configured_default_basis: string;
}
interface CandidateRegister { leads: CandidateLead[]; basis: string; download_decision: string; recorded_on: string }
interface TreeRun {
  goal: string; posture: string; tree: TreeNodeDef[]; levels: string[][];
  node_count: number; parallel_levels: number; max_parallel: number; immune_threat: string;
  // W508 (P2.8(3)) — WHO planned this decomposition. The server has returned it since W283
  // ('swarm_planned' only when a real owned model produced a valid DAG, otherwise the honest
  // deterministic template) and this type dropped it, so the page rendered a tree without saying
  // whether anything intelligent had planned it.
  planner?: string | null;
  governance?: TreeGovernance | null; decision?: TreeDecision | null;
  validation?: TreeValidation | null; consensus?: TreeConsensus | null; signal_response?: TreeSignal | null;
  ueg_hash?: string | null; ueg_ledger?: string | null;
  nodes: TreeNodeResult[]; final: string; any_external: boolean;
}
// FU-010 (W508) — `vsb_id` added: the API has always returned it on a VSB-bound cascade, and the retire
// confirmation needs it to say that deleting one also clears that entity's native_swarm pointer.
interface SavedCascade { id: string; name: string; stages: Stage[]; usage_area: string; created_at: string; context?: string; vsb_id?: string | null; template?: string | null; template_basis?: string }

function kindIcon(kind: string) {
  if (kind === 'native') return Cpu;
  if (kind === 'local') return Server;
  return Globe;
}

function Trace({ run }: { run: SwarmRun }) {
  return (
    <div className="mt-4">
      <div className="flex items-center gap-2 mb-2">
        <span className="text-[9px] font-black uppercase text-slate-400">{run.stages} stages</span>
        {(() => { const b = provenanceMapBadge(provenanceMapFromTrace(run.trace), run.any_external); return <span className={`text-[9px] font-black uppercase px-2 py-0.5 rounded ${b.cls}`} title={b.title}>{b.label}</span>; })()}
        <CheckpointChip c={run.governance_checkpoint} />
      </div>
      <div className="space-y-2">
        {run.trace.map(s => (
          <div key={s.step} className="p-3 rounded-xl bg-slate-950 border border-slate-900">
            <div className="flex items-center justify-between mb-1">
              <p className="text-xs font-black text-white flex items-center gap-1.5">
                <Circle size={11} className={provenanceBadge(s.served_by).cls.split(' ')[1]} />
                {s.step}. {s.role}
              </p>
              <span className="text-[8px] font-bold uppercase text-slate-600">served by {s.served_by}</span>
            </div>
            <p className="text-[10px] text-slate-500 line-clamp-4">{plainAnswer(s.output)}</p>
          </div>
        ))}
      </div>
    </div>
  );
}

function TreeView({ run }: { run: TreeRun }) {
  const nodes = run.nodes || [];
  const levels = run.levels || [];
  const byId: Record<string, TreeNodeResult> = Object.fromEntries(nodes.map(n => [n.id, n]));
  return (
    <div className="mt-4">
      <div className="flex items-center flex-wrap gap-2 mb-3">
        <span className="text-[9px] font-black uppercase px-2 py-0.5 rounded bg-aura/15 text-aura">{run.node_count ?? nodes.length} nodes</span>
        <span className="text-[9px] font-black uppercase px-2 py-0.5 rounded bg-slate-900 text-slate-400">{levels.length} levels</span>
        <span className="text-[9px] font-black uppercase px-2 py-0.5 rounded bg-slate-900 text-slate-400">{run.parallel_levels} parallel · ≤{run.max_parallel}/level</span>
        <span className={`text-[9px] font-black uppercase px-2 py-0.5 rounded ${run.immune_threat === 'NOMINAL' ? 'bg-emerald-500/15 text-emerald-400' : 'bg-amber-500/20 text-amber-400'}`}>immune: {run.immune_threat}</span>
        {/* W508 (P2.8(3)) — THE PLANNER, named. A tree planned by the deterministic keyword template
            and one planned by an owned model look identical on this page otherwise, and only one of
            them is the swarm's own intelligence deciding the decomposition. */}
        <span
          data-testid="tree-planner"
          className={`text-[9px] font-black uppercase px-2 py-0.5 rounded ${
            run.planner === 'swarm_planned' ? 'bg-violet-500/15 text-violet-300' : 'bg-slate-900 text-amber-400'}`}
          title={run.planner === 'swarm_planned'
            ? 'an owned model produced this decomposition and its structure was validated (one root, no forward or unknown dependencies, at least three nodes)'
            : run.planner === 'deterministic_template'
              ? 'the deterministic keyword template produced this decomposition — no model planned it; the branch set adapts to words in the goal, which is not the same as reasoning about it'
              : 'this run does not say which planner produced the decomposition'}>
          {run.planner === 'swarm_planned' ? 'planned by the swarm'
            : run.planner === 'deterministic_template' ? 'planned by template'
            : 'planner not stated'}
        </span>
        {(() => { const b = provenanceMapBadge(provenanceMapFromTrace(run.nodes), run.any_external); return <span className={`text-[9px] font-black uppercase px-2 py-0.5 rounded ${b.cls}`} title={b.title}>{b.label}</span>; })()}
      </div>
      {/* dependency levels — nodes in the same level ran in PARALLEL */}
      <div className="space-y-2">
        {levels.map((level, li) => (
          <div key={li} className="flex items-stretch gap-2">
            <span className="text-[8px] font-black uppercase text-slate-600 w-12 shrink-0 pt-2">L{li + 1}{level.length > 1 ? ' ∥' : ''}</span>
            <div className="flex-1 grid gap-2" style={{ gridTemplateColumns: `repeat(${Math.min(level.length, 4)}, minmax(0, 1fr))` }}>
              {level.map(nid => {
                const n = byId[nid];
                if (!n) return null;
                return (
                  <div key={nid} className="p-2.5 rounded-xl bg-slate-950 border border-slate-900">
                    <div className="flex items-center justify-between gap-1 mb-1">
                      <p className="text-[11px] font-black text-white flex items-center gap-1 truncate">
                        <Circle size={10} className={`${provenanceBadge(n.served_by).cls.split(' ')[1]} shrink-0`} />
                        {n.id}
                      </p>
                      <span className="text-[7px] font-bold uppercase text-slate-600 shrink-0">{n.served_by}</span>
                    </div>
                    <p className="text-[8px] font-bold uppercase text-slate-500 mb-1 truncate">{n.role}</p>
                    {n.depends_on.length > 0 && <p className="text-[8px] text-slate-700 mb-1">← {n.depends_on.join(', ')}</p>}
                    <p className="text-[9px] text-slate-500 line-clamp-3">{plainAnswer(n.output)}</p>
                  </div>
                );
              })}
            </div>
          </div>
        ))}
      </div>
      {run.governance && (
        <div className="mt-3 p-2.5 rounded-xl bg-slate-950 border border-slate-900 flex items-center flex-wrap gap-2">
          <span className="text-[8px] font-black uppercase tracking-widest text-slate-500">VBS governance</span>
          {(() => { const c = qmsChip({ qms_gate_passed: run.governance.qms_passed, qms_basis: run.governance.qms_basis }); return c && (
            <span className={`text-[8px] font-black uppercase px-2 py-0.5 rounded ${c.cls}`} title={c.title}>{c.label}</span>
          ); })()}
          <span className="text-[8px] font-black uppercase px-2 py-0.5 rounded bg-slate-900 text-slate-400">DCMS {run.governance.dcms_algo} v{run.governance.dcms_version}</span>
          <span className="text-[8px] font-mono text-slate-600" title={run.governance.dcms_hash}>{run.governance.dcms_hash.slice(0, 16)}…</span>
        </div>
      )}
      {run.validation && (
        <div className="mt-2 p-2.5 rounded-xl bg-slate-950 border border-slate-900 flex items-center flex-wrap gap-2">
          <span className="text-[8px] font-black uppercase tracking-widest text-slate-500">Validation</span>
          {/* W494 (FU-135) — an emerald chip certified integration from a difflib threshold over
              floor template text, while this same run reported its QMS gate, minimax decision and
              consensus as not assessable. An abstention is neither a pass nor a near-copy. */}
          <span className={`text-[8px] font-black uppercase px-2 py-0.5 rounded ${
            run.validation.integrated === null ? 'bg-slate-800 text-slate-400'
            : run.validation.integrated ? 'bg-emerald-500/15 text-emerald-400'
            : 'bg-amber-500/20 text-amber-400'}`}
                title={run.validation.integrated_basis} data-testid="tree-validation-chip">
            {run.validation.integrated === null ? 'not assessable'
              : run.validation.integrated ? 'integrated' : 'near-copy'}
          </span>
          {run.validation.integrated_basis && (
            <span className="text-[8px] text-slate-500 basis-full leading-relaxed"
                  data-testid="tree-validation-basis">{run.validation.integrated_basis}</span>
          )}
          <span className="text-[8px] font-bold uppercase text-slate-500">max branch overlap {Math.round(run.validation.max_branch_overlap * 100)}% · {run.validation.branches_checked} branches</span>
          <span className="text-[8px] text-slate-600">difflib</span>
        </div>
      )}
      {run.consensus && (
        <div className="mt-2 p-2.5 rounded-xl bg-slate-950 border border-slate-900 flex items-center flex-wrap gap-2">
          <span className="text-[8px] font-black uppercase tracking-widest text-slate-500">Swarm consensus</span>
          <span className={`text-[8px] font-black uppercase px-2 py-0.5 rounded ${run.consensus.reached && run.consensus.choice === 'proceed' ? 'bg-emerald-500/15 text-emerald-400' : run.consensus.reached ? 'bg-amber-500/20 text-amber-400' : 'bg-slate-800 text-slate-500'}`}>{run.consensus.reached ? (run.consensus.choice || 'reached') : run.consensus.proceed_fraction == null ? 'not assessable' : 'no consensus'}</span>
          <span className="text-[8px] font-bold uppercase text-slate-500">{run.consensus.proceed_fraction == null ? (run.consensus.basis || 'the gate could not assess this run') : `${Math.round(run.consensus.proceed_fraction * 100)}% proceed`} · {Object.keys(run.consensus.votes).length} voters · ≥{Math.round(run.consensus.threshold * 100)}%</span>
        </div>
      )}
      {run.decision && (
        <div className="mt-2 p-2.5 rounded-xl bg-highlight/5 border border-highlight/20 flex items-center flex-wrap gap-2">
          <span className="text-[8px] font-black uppercase tracking-widest text-highlight">Minimax decision</span>
          <span className={`text-[9px] font-black uppercase px-2 py-0.5 rounded ${run.decision.recommendation ? 'bg-highlight/15 text-highlight' : 'bg-slate-800 text-slate-400'}`}>{run.decision.recommendation ?? 'not assessable'}</span>
          <span className="text-[8px] font-bold uppercase text-slate-500">{run.decision.consistency == null ? (run.decision.basis || 'the gate could not assess this run') : `consistency ${Math.round(run.decision.consistency * 100)}% · worst-case ${run.decision.worst_case_utility}`}</span>
          <span className="text-[8px] text-slate-600">vs {run.decision.stressors.join(' · ')}</span>
        </div>
      )}
      {run.signal_response && (
        <div className="mt-2 p-2.5 rounded-xl bg-slate-950 border border-slate-900 flex items-center flex-wrap gap-2" title={run.signal_response.basis}>
          <span className="text-[8px] font-black uppercase tracking-widest text-slate-500">Biomimetic signal</span>
          <span className={`text-[8px] font-black uppercase px-2 py-0.5 rounded ${run.signal_response.supra_threshold ? 'bg-emerald-500/15 text-emerald-400' : 'bg-slate-800 text-slate-500'}`}>{run.signal_response.supra_threshold ? 'supra-threshold' : 'sub-threshold'}</span>
          <span data-testid="signal-response-figure" className="text-[8px] font-bold uppercase text-slate-500">Hill response {Math.round(run.signal_response.activation * 100)}% · K50 {run.signal_response.k50} · Hill {run.signal_response.hill}</span>
          <span className="text-[8px] text-slate-600">Hill transform of consensus strength — nothing timed. A function of the vote figure; no model was read to produce it.</span>
        </div>
      )}
      {run.ueg_hash && (
        <div className="mt-2 p-2.5 rounded-xl bg-slate-950 border border-slate-900 flex items-center flex-wrap gap-2">
          <span className="text-[8px] font-black uppercase tracking-widest text-slate-500">UEG provenance</span>
          <span className="text-[8px] font-black uppercase px-2 py-0.5 rounded bg-emerald-500/15 text-emerald-400">chain-logged</span>
          <span className="text-[8px] text-slate-600">{run.ueg_ledger}</span>
          <span className="text-[8px] font-mono text-slate-600" title={run.ueg_hash}>{run.ueg_hash.slice(0, 16)}…</span>
        </div>
      )}
      {run.final && (
        <div className="mt-3 p-3 rounded-xl bg-aura/5 border border-aura/20">
          <p className="text-[9px] font-black uppercase tracking-widest text-aura mb-1">Synthesised result</p>
          <p className="text-[11px] text-slate-300 whitespace-pre-wrap line-clamp-6">{run.final}</p>
        </div>
      )}
    </div>
  );
}

// ── W437 — the Primitive Console: every owned primitive RUNNABLE, honest payload rendered whole ──
// The catalog above this described 10 primitives no page could reach; each was audited (and five
// were FIXED) before this console shipped — see docs/NATIVE_PRIMITIVE_DEFECT_LEDGER.md. The
// renderer is deliberately generic: it shows the FULL response, because the honesty fields
// (basis · tied · population_source · nulls-with-reasons) are the product, not decoration.
interface PrimField { key: string; label: string; kind: 'text' | 'number' | 'select' | 'check'; def: string | number | boolean; options?: string[]; wide?: boolean }
interface PrimDef { id: string; label: string; hint: string; fields: PrimField[]; build: (v: Record<string, string | number | boolean>) => Record<string, unknown> }

const parsePairs = (s: string) => String(s).split(',').map(x => x.trim()).filter(Boolean);
// W437 refuter catches on this console's own parsers: a vote without a colon used to be silently
// DEFAULTED to choice "go" (dissent converted to assent by a constant); a mis-typed population
// silently became NaN → null → the server default. Malformed input is now REFUSED with the entry
// named — the backend's honesty is worthless if the frontend fabricates the request.
const parseVotes = (s: string) => parsePairs(s).map(p => {
  const i = p.indexOf(':');
  const voter = i < 0 ? p.trim() : p.slice(0, i).trim();
  const choice = i < 0 ? '' : p.slice(i + 1).trim();
  if (!voter || !choice) throw new Error(`vote "${p}" is not voter:choice — refusing to guess a ballot`);
  return { voter, choice };
});
const parseCount = (s: string, what: string) => {
  const n = Number(String(s).trim());
  if (!Number.isInteger(n) || n < 0) throw new Error(`${what} "${s}" is not a whole number ≥ 0 — refusing to substitute a default`);
  return n;
};
const parseUtilities = (s: string) => Object.fromEntries(parsePairs(s).map(p => {
  const i = p.indexOf(':');
  const action = i < 0 ? '' : p.slice(0, i).trim();
  const u = Number(p.slice(i + 1).trim());
  if (!action || !Number.isFinite(u)) throw new Error(`utility "${p}" is not action:number`);
  return [action, u];
}));

const PRIMITIVES: PrimDef[] = [
  { id: 'consensus', label: 'Consensus', hint: 'Threshold vote-tally — the strongest clearing choice wins; ties are disclosed, never resolved by input order.',
    fields: [{ key: 'votes', label: 'votes (voter:choice, …)', kind: 'text', def: 'ceo:go, cfo:go, cto:go, cmo:hold', wide: true },
             { key: 'threshold', label: 'threshold (0–1]', kind: 'number', def: 0.66 }],
    build: v => ({ threshold: Number(v.threshold), votes: parseVotes(String(v.votes)) }) },
  { id: 'quorum', label: 'Quorum', hint: 'Density × threshold over the platform\'s defined agent catalog by default (a static definition, not a live observation) — the payload says which population was used.',
    fields: [{ key: 'agents', label: 'population (blank = agent catalog)', kind: 'text', def: '' },
             { key: 'secretion', label: 'secretion / agent', kind: 'number', def: 10 },
             { key: 'threshold', label: 'threshold', kind: 'number', def: 50 }],
    build: v => ({ ...(String(v.agents).trim() === '' ? {} : { agents: parseCount(String(v.agents), 'population') }), secretion: Number(v.secretion), threshold: Number(v.threshold) }) },
  { id: 'decide', label: 'Decide', hint: 'Maximin over per-action utilities you supply. Leave utilities blank and every action ties — NO winner is invented (the default utility cannot tell actions apart).',
    fields: [{ key: 'actions', label: 'actions (comma-separated)', kind: 'text', def: 'proceed, refine, hold', wide: true },
             { key: 'utilities', label: 'per-action utilities (action:u, … — blank = all tie)', kind: 'text', def: 'proceed:0.9, refine:0.8, hold:0.6', wide: true },
             { key: 'base_stability', label: 'base stability', kind: 'number', def: 0.9 }],
    build: v => ({ actions: parsePairs(String(v.actions)), state: { base_stability: Number(v.base_stability) },
                   ...(String(v.utilities).trim() === '' ? {} : { action_utilities: parseUtilities(String(v.utilities)) }) }) },
  { id: 'intent', label: 'Intent', hint: 'Deterministic regex intent classification — all per-intent scores returned.',
    fields: [{ key: 'text', label: 'text', kind: 'text', def: 'build and deploy a halal marketplace app', wide: true }],
    build: v => ({ text: v.text }) },
  { id: 'entailment', label: 'Entailment', hint: 'LEXICAL overlap with the deciding ratio in the payload — a one-sided negation marker with high overlap yields CONTRADICTION (a heuristic; the limits field says what it cannot tell).',
    fields: [{ key: 'premise', label: 'premise', kind: 'text', def: 'the sky is not blue', wide: true },
             { key: 'hypothesis', label: 'hypothesis', kind: 'text', def: 'the sky is blue', wide: true }],
    build: v => ({ premise: v.premise, hypothesis: v.hypothesis }) },
  { id: 'validate', label: 'Validate', hint: 'Reference comparison (difflib / numerical tolerance) — not LLM self-grading.',
    fields: [{ key: 'prediction', label: 'prediction', kind: 'text', def: 'the quick brown fox', wide: true },
             { key: 'actual', label: 'reference', kind: 'text', def: 'the quick brown fox jumps', wide: true },
             { key: 'task_type', label: 'task type', kind: 'select', def: 'SEMANTIC', options: ['SEMANTIC', 'NUMERICAL', 'APP_CODE', 'GENERIC'] }],
    build: v => ({ prediction: v.prediction, actual: v.actual, task_type: v.task_type }) },
  { id: 'rigor', label: 'Rigor', hint: 'Real scipy CI + t-test over the accumulated series — unmeasured stays null with the reason (no fabricated p-values).',
    fields: [{ key: 'metric_name', label: 'metric name', kind: 'text', def: 'console_rate' },
             { key: 'value', label: 'observation', kind: 'number', def: 0.83 },
             { key: 'baseline', label: 'baseline', kind: 'number', def: 0.6 }],
    build: v => ({ metric_name: v.metric_name, value: Number(v.value), baseline: Number(v.baseline) }) },
  { id: 'transduce', label: 'Transduce', hint: 'Hill saturation transform — where the signal sits on the dose-response curve. Nothing is timed.',
    fields: [{ key: 'input_signal', label: 'input signal (≥0)', kind: 'number', def: 0.7 },
             { key: 'hill', label: 'Hill coefficient', kind: 'number', def: 4.5 }],
    build: v => ({ input_signal: Number(v.input_signal), hill: Number(v.hill) }) },
  // edges split on '>' — the first version used '-', which MANGLED any hyphenated node name
  // ('web-server' became a dangling ['web','server'] the backend then honestly discarded: a wrong
  // measurement of the graph the user described, manufactured by the console itself)
  { id: 'topology', label: 'Topology', hint: 'Betti numbers over APPLIED edges — malformed/dangling edges are discarded AND disclosed, never counted as cycles.',
    fields: [{ key: 'nodes', label: 'nodes (comma-separated)', kind: 'text', def: 'a, b, c', wide: true },
             { key: 'edges', label: 'edges (u>v, …)', kind: 'text', def: 'a>b, b>c, c>a', wide: true }],
    build: v => ({ nodes: parsePairs(String(v.nodes)), edges: parsePairs(String(v.edges)).map(e => {
      const i = e.indexOf('>');
      if (i < 0) throw new Error(`edge "${e}" is not u>v`);
      return [e.slice(0, i).trim(), e.slice(i + 1).trim()];
    }) }) },
  { id: 'entropy', label: 'Seed', hint: 'Deterministic SHA3-512 seed derivation over your source labels — reproducible, reads NO system entropy, never for keys.',
    fields: [{ key: 'sources', label: 'source labels (comma-separated)', kind: 'text', def: 'alpha, beta', wide: true }],
    build: v => ({ sources: parsePairs(String(v.sources)).map((s, i) => ({ source: s, timestamp: i + 1, size: 0, content_hash: s })) }) },
];

function PrimValue({ k, v }: { k: string; v: unknown }) {
  // W437 refuter catch: one constant label cannot carry the null's meaning — consensus.choice null
  // means "measured, nothing cleared", rigor.p_value null means "not measured". The basis line says
  // which; the chip only points there.
  if (v === null) return <span className="text-[8px] font-black uppercase px-1.5 py-0.5 rounded bg-slate-800 text-slate-500">null — see basis</span>;
  if (typeof v === 'boolean') return <span className={`text-[8px] font-black uppercase px-1.5 py-0.5 rounded ${v ? 'bg-emerald-500/15 text-emerald-400' : 'bg-slate-800 text-slate-400'}`}>{String(v)}</span>;
  if (Array.isArray(v) && v.length > 12) return <span className="text-[9px] font-mono text-slate-400">[{v.length} points]</span>;
  if (typeof v === 'object') return <span className="text-[9px] font-mono text-slate-400 break-all">{JSON.stringify(v)}</span>;
  return <span className={`text-[10px] font-bold ${k === 'seed' ? 'font-mono' : ''} text-slate-300 break-all`}>{String(v)}</span>;
}

function PrimitiveConsole() {
  const [sel, setSel] = useState<string>('consensus');
  const [vals, setVals] = useState<Record<string, Record<string, string | number | boolean>>>(
    () => Object.fromEntries(PRIMITIVES.map(p => [p.id, Object.fromEntries(p.fields.map(f => [f.key, f.def]))])));
  const [res, setRes] = useState<Record<string, unknown> | null>(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState('');
  const prim = PRIMITIVES.find(p => p.id === sel)!;

  const run = async () => {
    setBusy(true); setRes(null); setErr('');
    try {
      setRes(await apiJson(`/api/v1/native-ai/${prim.id}`, { method: 'POST', body: prim.build(vals[prim.id]) }));
    } catch (e) { setErr(errorMessage(e)); }   // a 422 here is the honesty working (bad input REFUSED)
    setBusy(false);
  };

  const basis = res && typeof res.basis === 'string' ? res.basis : null;
  const method = res && typeof res.method === 'string' ? res.method : null;
  const rows = res ? Object.entries(res).filter(([k]) => k !== 'basis' && k !== 'method') : [];

  return (
    <Card className="p-6 border-aura/30">
      <h3 className="text-[10px] font-black uppercase tracking-widest text-aura mb-1 flex items-center gap-2"><Play size={14} /> Primitive console — run every owned capability live</h3>
      <p className="text-[10px] text-slate-500 mb-3 leading-relaxed">
        Each primitive below runs the REAL integrated module and renders its <span className="text-aura">whole</span> payload —
        including the parts that say what was <span className="text-aura">not</span> measured. Every one was audited (five fixed, W437)
        before this console made them reachable.
      </p>
      <div className="flex gap-1 p-1 rounded-xl bg-slate-900 border border-slate-800 flex-wrap mb-3">
        {PRIMITIVES.map(p => (
          <button key={p.id} type="button" onClick={() => { setSel(p.id); setRes(null); setErr(''); }}
            className={`px-2.5 py-1.5 rounded-lg text-[10px] font-black uppercase tracking-widest transition-all ${sel === p.id ? 'bg-aura text-sovereign' : 'text-slate-500 hover:text-white'}`}>{p.label}</button>
        ))}
      </div>
      <p className="text-[10px] text-slate-500 mb-3 leading-relaxed">{prim.hint}</p>
      <div className="grid grid-cols-1 @[640px]:grid-cols-2 gap-2 mb-3">
        {prim.fields.map(f => (
          <label key={f.key} className={`block ${f.wide ? '@[640px]:col-span-2' : ''}`}>
            <span className="text-[8px] font-black uppercase tracking-widest text-slate-500">{f.label}</span>
            {f.kind === 'select' ? (
              <select value={String(vals[prim.id][f.key])}
                onChange={e => setVals(s => ({ ...s, [prim.id]: { ...s[prim.id], [f.key]: e.target.value } }))}
                className="w-full text-[11px] bg-slate-950 border border-slate-900 rounded-lg p-2 text-slate-300 mt-0.5">
                {f.options!.map(o => <option key={o} value={o}>{o}</option>)}
              </select>
            ) : (
              <input value={String(vals[prim.id][f.key])} type={f.kind === 'number' ? 'number' : 'text'} step="any"
                onChange={e => setVals(s => ({ ...s, [prim.id]: { ...s[prim.id], [f.key]: e.target.value } }))}
                className="w-full text-[11px] bg-slate-950 border border-slate-900 rounded-lg p-2 text-slate-300 mt-0.5" />
            )}
          </label>
        ))}
      </div>
      <Button onClick={run} disabled={busy} className="flex items-center gap-2 bg-aura text-sovereign text-xs">
        {busy ? <Loader2 size={13} className="animate-spin" /> : <Play size={13} />} Run {prim.label.toLowerCase()}
      </Button>
      {err && <p className="text-vital text-[11px] font-bold mt-3">{err}</p>}
      {res && (
        <div className="mt-3 p-3 rounded-xl bg-slate-950 border border-slate-900">
          <div className="grid grid-cols-1 @[640px]:grid-cols-2 gap-x-4 gap-y-1.5">
            {rows.map(([k, v]) => (
              <div key={k} className="flex items-baseline justify-between gap-2 min-w-0">
                <span className="text-[8px] font-black uppercase tracking-widest text-slate-600 shrink-0">{k}</span>
                <PrimValue k={k} v={v} />
              </div>
            ))}
          </div>
          {basis && (
            <p className="text-[10px] text-amber-200/80 italic leading-relaxed mt-2 pt-2 border-t border-slate-900">
              <span className="not-italic font-black uppercase text-[8px] tracking-widest text-amber-400/80 mr-1.5">basis</span>{basis}
            </p>
          )}
          {method && <p className="text-[8px] font-mono text-slate-600 mt-1.5">{method}</p>}
        </div>
      )}
    </Card>
  );
}

export const NativeAI: React.FC = () => {
  const { failures: readFailures, note: noteRead, clear: clearRead } = useReadFailures();   // W929 - a read that fails is said
  const [status, setStatus] = useState<Status | null>(null);
  const [capabilities, setCapabilities] = useState<Capability[]>([]);
  const [context, setContext] = useState('a halal, zero-waste community meal service for elderly Londoners');
  const [run, setRun] = useState<SwarmRun | null>(null);
  const [running, setRunning] = useState(false);
  const [goal, setGoal] = useState('Build and launch a halal compliance review service for SME food businesses');
  const [tree, setTree] = useState<TreeRun | null>(null);
  const [treeRunning, setTreeRunning] = useState(false);
  //  W1048 - each failure is said beside the action that met it, and cleared when that action is tried again. One
  //  line under the header said them all, far above their buttons, and kept a failure on screen over a later success
  const [statusErr, setStatusErr] = useState('');
  const [completeErr, setCompleteErr] = useState('');
  const [ensembleErr, setEnsembleErr] = useState('');
  const [swarmErr, setSwarmErr] = useState('');
  const [treeErr, setTreeErr] = useState('');
  const [lcActErr, setLcActErr] = useState('');
  const [saveErr, setSaveErr] = useState('');
  const [runSavedErr, setRunSavedErr] = useState<{ id: string; msg: string } | null>(null);
  const [loading, setLoading] = useState(true);
  const [homeo, setHomeo] = useState<any>(null);   // §8→§6 live homeostatic posture
  // W437 — fabric integrity: a REAL import probe of every capability's backing module, plus the
  // live resource selection order (both were server-side only; no page ever called them)
  const [selfcheck, setSelfcheck] = useState<{ total: number; live: number; all_live: boolean; modules: { source: string; live: boolean; error?: string }[] } | null>(null);
  const [fabricRes, setFabricRes] = useState<{ resources: string[]; selection_order: string[] } | null>(null);
  //  FU-618 — the read-only resource inventory: every block with the server's own basis and its KIND
  const [inventory, setInventory] = useState<Record<string, any> | null>(null);

  // ── bespoke cascade design (user design control) ──
  const [name, setName] = useState('Concept Validator');
  const [stages, setStages] = useState<Stage[]>([
    { role: 'analyst', instruction: 'Analyse the objective and list the top risks.' },
    { role: 'designer', instruction: 'Design the approach addressing those risks.' },
    { role: 'synthesiser', instruction: 'Synthesise the single best recommendation.' },
  ]);
  const [cascades, setCascades] = useState<SavedCascade[]>([]);
  // FU-010 (W508) — retiring a saved cascade. Confirmed first: a DELETE is not reversible.
  const [confirmDelete, setConfirmDelete] = useState<string | null>(null);
  const [deletingId, setDeletingId] = useState<string | null>(null);
  const [deleteErr, setDeleteErr] = useState<string>('');
  const [saving, setSaving] = useState(false);
  const [savedRun, setSavedRun] = useState<{ id: string; run: SwarmRun } | null>(null);
  const [runningId, setRunningId] = useState('');

  // W576 (FU-316) — the cascade store keeps only its newest rows, so a count over one that has
  // been dropping its oldest reads as complete. This heading is where a reader meets the number.
  const [cascadeBasis, setCascadeBasis] = useState<{ truncated?: boolean; total_basis?: string } | null>(null);
  const loadCascades = () =>
    apiJson('/api/v1/resources/swarm').then(d => {
      setCascades(d.cascades || []);
      setCascadeBasis({ truncated: d.truncated, total_basis: d.total_basis });
      clearRead('the swarm cascades');
    }).catch(noteRead('the swarm cascades'));

  // W276/W284 — the owned-model estate's LIFECYCLE (evaluate · promote · retire · reinstate)
  const [lifecycle, setLifecycle] = useState<{
    promoted_default?: string | null; effective_default?: string | null; retired?: string[];
    // W577 (FU-298) — the lifecycle record says when it could not be read whole. It matters more
    // here than on a listing: the retire/reinstate button below is chosen by whether a model is IN
    // `retired`, so a short list offers "retire" for a model that is already retired.
    retired_is_incomplete?: boolean; retired_basis?: string | null;
    // W492 (FU-183) - `effective_default` used to be the OLLAMA_MODEL fallback NAME even with an
    // empty estate, so this card said "Serving default: <the fallback name>" beside the page's own
    // "Deterministic floor active". What serves and what is configured are two fields now.
    configured_default?: string | null; serves?: string; serving_basis?: string;
    //  W1766 (M19; FU-1954) - served by configuration, not promoted: the server's basis and whether the licence was read
    served_by_configuration?: { served_by_configuration: boolean; basis: string | null; covers: string | null;
      licence_read: boolean | null; licence_family: string | null; licence_family_basis: string | null } | null;
    // W854 (FU-926) - what is known of the installed local models, read: switched off, not read, none, or installed
    local_estate?: { state: string; sentence: string; models?: string[] } | null;
    // W841 (FU-1087) - whether the promoted default is still the build that was evaluated and promoted
    promoted_default_state?: { promoted?: string | null; holds?: boolean | null; basis?: string } | null;
    discovered?: string[]; active_estate?: string[];
    // FU-894 - how many evaluations the record holds against the cap that drops older ones, in the server's words
    evaluations_held?: number; evaluations_kept_at_most?: number; evaluations_basis?: string;
    //  W641 (P3.32) — what an evaluation ran against and what its number is; absent on records made before
    //  the probe set was versioned, and the row says so rather than printing a bare score
    evaluations?: { model: string; can_serve: boolean; score: number | null; at: string;
                    marker_hits?: number | null; probes_total?: number; basis?: string;
                    control?: { marker_absent: boolean | null } | null;
                    probe_set?: { version: string; digest: string } }[];
  } | null>(null);
  const [lcBusy, setLcBusy] = useState('');
  // P3.32 (round 8) - the behavioural baseline: read on load, RUN only when a person presses the button
  const [baselines, setBaselines] = useState<BaselineList | null>(null);
  const [blErr, setBlErr] = useState('');
  const [blBusy, setBlBusy] = useState('');
  const [blOpen, setBlOpen] = useState<string | null>(null);
  const [evLevels, setEvLevels] = useState<EvidenceLevels | null>(null);
  const [evErr, setEvErr] = useState('');
  //  W850 (FU-1088) - which tier would serve a request, why, and the Owner's ruled tie-break that ordered its resources
  const [rtForm, setRtForm] = useState({ domain: 'classification', risk: 'normal', data_class: 'internal' });
  const [rtRes, setRtRes] = useState<any>(null);
  const [rtErr, setRtErr] = useState('');
  const askRoute = () => {
    setRtErr('');
    const q = new URLSearchParams(rtForm as Record<string, string>).toString();
    apiJson(`/api/v1/native-ai/route?${q}`).then(setRtRes).catch(e => { setRtRes(null); setRtErr(errorMessage(e)); });
  };
  // P3.32 (W745) - the installed models as the runtime describes them, and the candidate leads; each read has its
  // own error line. FU-918 - and the lifecycle read now says when it failed instead of drawing nothing.
  const [installed, setInstalled] = useState<InstalledModels | null>(null);
  const [instErr, setInstErr] = useState('');
  const [candidates, setCandidates] = useState<CandidateRegister | null>(null);
  const [candErr, setCandErr] = useState('');
  const [lcErr, setLcErr] = useState('');
  const loadBaselines = () =>
    apiJson<BaselineList>('/api/v1/native-ai/baseline?limit=6').then(d => { setBaselines(d); })
      .catch(e => { setBaselines(null); setBlErr(errorMessage(e)); });
  const runBaseline = async (tier: string) => {
    setBlBusy(tier); setBlErr('');
    try {
      await apiJson('/api/v1/native-ai/baseline/run', { method: 'POST', body: { tier } });
      await loadBaselines();
    } catch (e) { setBlErr(errorMessage(e)); }
    setBlBusy('');
  };
  const loadLifecycle = () =>
    apiJson('/api/v1/native-ai/lifecycle').then(d => { setLifecycle(d); setLcErr(''); })
      .catch(e => { setLifecycle(null); setLcErr(errorMessage(e)); });
  // P3.32 (W745) - read on load and again after a lifecycle action, so a lead just evaluated is not still
  // shown as not evaluated
  const loadCandidates = () =>
    apiJson<CandidateRegister>('/api/v1/native-ai/lifecycle/candidates').then(d => { setCandidates(d); setCandErr(''); })
      .catch(e => { setCandidates(null); setCandErr(errorMessage(e)); });
  const lifecycleAction = async (action: 'evaluate' | 'promote' | 'retire' | 'reinstate', model: string) => {
    setLcBusy(`${action}:${model}`); setLcActErr('');
    try {
      // Ledger cluster 2 — a failed retire/promote must be visible, never a silent reload
      await apiJson(`/api/v1/native-ai/lifecycle/${action}`, { method: 'POST', body: { model } });
      loadLifecycle();
      loadCandidates();
    } catch (e) { setLcActErr(errorMessage(e)); }
    setLcBusy('');
  };

  useEffect(() => {
    apiJson('/api/v1/native-ai/status').then(setStatus)
      .catch((e: unknown) => setStatusErr(`The fabric's status could not be read: ${errorMessage(e)}`))   // W1048 - with its reason
      .finally(() => setLoading(false));
    apiJson('/api/v1/native-ai/capabilities').then(d => setCapabilities(d.capabilities || [])).catch(noteRead('the capabilities'));
    apiJson('/api/v1/native-ai/homeostasis').then(setHomeo).catch(noteRead('the homeostasis reading'));
    apiJson('/api/v1/native-ai/selfcheck').then(setSelfcheck).catch(noteRead('the self-check'));
    apiJson<EvidenceLevels>('/api/v1/native-ai/evidence-levels').then(setEvLevels).catch(e => setEvErr(errorMessage(e)));
    apiJson('/api/v1/native-ai/resources').then(setFabricRes).catch(noteRead('the fabric resources'));
    apiJson('/api/v1/native-ai/inventory').then(setInventory).catch(noteRead('the model inventory'));
    apiJson('/api/v1/native-ai/models')
      .then(d => setModelTiers(d.tiers || [])).catch(noteRead('the model tiers'));
    loadCascades();
    loadLifecycle();
    apiJson<InstalledModels>('/api/v1/native-ai/lifecycle/installed').then(setInstalled).catch(e => setInstErr(errorMessage(e)));
    loadCandidates();
    loadBaselines();
  }, []);

  // §6/§7 — native completion with user-selected model tier (auto · native floor · local model(s))
  const [cPrompt, setCPrompt] = useState('Outline a halal, zero-waste weekly meal plan for an elderly resident');
  const [cModel, setCModel] = useState<string>('auto');
  const [modelTiers, setModelTiers] = useState<{ id: string; label: string; kind: string }[]>([]);
  const [cRes, setCRes] = useState<{ output: string; served_by: string; is_external: boolean; resources_tried?: string[]; governance_checkpoint?: Checkpoint; model_tokens?: number | null; model_tokens_basis?: string } | null>(null);
  const [completing, setCompleting] = useState(false);
  const runComplete = async () => {
    if (!cPrompt.trim()) return;
    setCompleting(true); setCRes(null); setCompleteErr('');
    try {
      setCRes(await apiJson('/api/v1/native-ai/complete', {
        method: 'POST', body: { prompt: cPrompt, agent: 'console', model: cModel } }));
    } catch (e) { setCompleteErr(errorMessage(e)); }
    setCompleting(false);
  };

  // §6 — run the prompt across ALL owned models in parallel, then synthesise a consensus
  const [ensRes, setEnsRes] = useState<{ members: { model: string; served_by?: string; output?: string; error?: string }[]; synthesis?: { output: string; served_by?: string } | null } | null>(null);
  const [ensembling, setEnsembling] = useState(false);
  const runEnsemble = async () => {
    if (!cPrompt.trim()) return;
    setEnsembling(true); setEnsRes(null); setEnsembleErr('');
    try {
      setEnsRes(await apiJson('/api/v1/native-ai/ensemble', {
        method: 'POST', body: { prompt: cPrompt, agent: 'console' } }));
    } catch (e) { setEnsembleErr(errorMessage(e)); }
    setEnsembling(false);
  };

  const runSwarm = async () => {
    setRunning(true); setRun(null); setSwarmErr('');
    try {
      setRun(await apiJson('/api/v1/native-ai/swarm', {
        method: 'POST', body: { agent: 'demo', context } }));
    } catch (e) { setSwarmErr(errorMessage(e)); }
    setRunning(false);
  };

  const runTree = async () => {
    if (!goal.trim()) return;
    setTreeRunning(true); setTree(null); setTreeErr('');
    try {
      const r = await fetch('/api/v1/native-ai/tree', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ goal }),
      });
      //  W982 - the status before the body (W927's rule): a refusal that is not JSON says its status
      const data = r.ok ? await r.json() : await bodyOrNull(r);
      // only render a well-formed tree run; surface anything else (404/500/error) as a message
      if (r.ok && Array.isArray(data?.levels) && Array.isArray(data?.nodes)) {
        setTree(data);
      } else {
        //  W982 - the server's sentence when it gave one; an object detail is never put into the text
        setTreeErr(bodyDetail(data, `Workflow-tree run failed (HTTP ${r.status}).`));   // W1013 - a field check by its field
      }
    } catch (e: any) { setTreeErr(errorMessage(e)); }
    setTreeRunning(false);
  };

  const setStage = (i: number, k: keyof Stage, v: string) =>
    setStages(s => s.map((st, idx) => (idx === i ? { ...st, [k]: v } : st)));
  const addStage = () => setStages(s => [...s, { role: '', instruction: '' }]);
  // P3.31 (round 9, FU-684) - "auto" is the absence of a request, so it is stored as no `model` at all
  const setStageModel = (i: number, v: string) =>
    setStages(s => s.map((st, idx) => (idx !== i ? st
      : (v && v !== 'auto' ? { role: st.role, instruction: st.instruction, model: v }
                           : { role: st.role, instruction: st.instruction }))));
  // Only what GET /native-ai/models lists is OFFERED (auto, the floor, discovered local models - never an
  // external provider). A stage's SAVED choice that is not in that list is still shown, so it is not lost.
  const stageModelOptions = (saved?: string): { id: string; label: string }[] => {
    const base = (modelTiers.length ? modelTiers : [{ id: 'auto', label: 'Auto', kind: 'policy' }, { id: 'native', label: 'Native floor', kind: 'native' }])
      .map(t => ({ id: t.id, label: t.label }));
    return saved && !base.some(o => o.id === saved) ? [...base, { id: saved, label: `${saved} (saved — not listed now)` }] : base;
  };
  const removeStage = (i: number) => setStages(s => s.filter((_, idx) => idx !== i));

  // §7 (W344) — RECONFIGURE from the UI: the PUT reconfigure path (W267) was fully functional
  // but reachable by curl only — no page offered an Edit. editingId switches the designer between
  // define (POST) and reconfigure (PUT) of the loaded cascade.
  const [editingId, setEditingId] = useState<string | null>(null);
  const [designContext, setDesignContext] = useState('');
  // W460 — /native-ai?focus=cascade-designer (the retired Composer's routes) scrolls to the designer
  // (refuter) a fixed 250ms timer fired before the status block rendered ABOVE the designer and pushed it
  // below the fold; scroll once the load has settled, exactly once.
  const focusedRef = useRef(false);
  useEffect(() => {
    if (focusedRef.current || loading) return;
    if (new URLSearchParams(window.location.search).get('focus') !== 'cascade-designer') return;
    focusedRef.current = true;
    const t = window.setTimeout(() => document.getElementById('cascade-designer')?.scrollIntoView({ block: 'start' }), 60);
    return () => window.clearTimeout(t);
  }, [loading, status]);
  const startEdit = (c: SavedCascade) => {
    setEditingId(c.id);
    setName(c.name);
    setDesignContext(c.context ?? '');   // W460 — edit what is saved, not what was last typed
    // P3.31 (round 9, FU-684) - the saved model comes with the stage. This line kept two fields, and the PUT
    // below replaces the stage list whole, so a cascade saved WITH per-stage models lost them on its first edit.
    setStages(c.stages.map(s => ({ role: s.role, instruction: s.instruction, ...(s.model ? { model: s.model } : {}) })));
  };

  const saveCascade = async () => {
    setSaving(true); setSaveErr('');
    try {
      const valid = stages.filter(s => s.role.trim() && s.instruction.trim());
      const url = editingId ? `/api/v1/resources/swarm/${editingId}` : '/api/v1/resources/swarm/define';
      const r = await fetch(url, {
        method: editingId ? 'PUT' : 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(editingId ? { name, context: designContext, stages: valid }
                                       : { name, context: designContext, stages: valid, usage_area: 'synthesis' }),
      });
      if (!r.ok) {   // W344 — never a silent click; W460 — and say why when the backend says why
        const detail = bodyDetail(await bodyOrNull(r), '');   // W1012 - text, whatever its shape
        setSaveErr(`Save failed (HTTP ${r.status})${detail ? `: ${asClause(detail)}` : ''}.`);
      }
      // W460 — a cascade removed elsewhere (404) used to trap the designer in edit mode against a missing id
      if (r.ok || (editingId && r.status === 404)) { setEditingId(null); if (r.ok) setDesignContext(''); }
      await loadCascades();
    } catch (e: any) { setSaveErr(errorMessage(e)); }
    setSaving(false);
  };

  const runSaved = async (id: string) => {
    setRunningId(id); setSavedRun(null); setRunSavedErr(null);
    try {
      setSavedRun({ id, run: await apiJson('/api/v1/resources/swarm/run', {
        method: 'POST', body: { swarm_id: id } }) });
    } catch (e) { setRunSavedErr({ id, msg: errorMessage(e) }); }
    setRunningId('');
  };

  return (
    <div className="space-y-8 pb-24">
      <ReadFailures failures={readFailures} />
      <header>
        <p className="text-[10px] font-black uppercase tracking-[0.3em] text-highlight mb-2">IDBO · Native AI Fabric</p>
        <h1 className="text-4xl @[640px]:text-5xl font-black tracking-tight text-white uppercase italic">In-House AI Resources</h1>
        <p className="text-slate-500 font-bold mt-2 max-w-2xl leading-relaxed">
          Workstation's <span className="text-highlight">own</span> AI Swarm · Models · Orchestration — not a façade over external
          API calls. The platform produces a real result from its <span className="text-highlight">owned</span> resources with no
          external dependency; external providers are optional accelerants only.
        </p>
      </header>

      {statusErr && <p role="alert" data-testid="native-status-error" className="text-vital text-xs font-bold">{statusErr}</p>}

      {loading && !status && !statusErr && (
        <div className="flex items-center gap-2 text-[11px] font-bold text-slate-500"><Loader2 size={14} className="animate-spin" /> Loading the native AI fabric…</div>
      )}

      {status && (
        <>
          {/* HONEST active-model resolution — is your AI a REAL model right now, or the deterministic floor? */}
          <Card className={`p-4 ${status.floor_active ? 'border-amber-500/40 bg-amber-500/5' : 'border-emerald-500/40 bg-emerald-500/5'}`}>
            {/* W1257 - said first in plain words, with what a person can do next; the floor's label, what serves, the
                server's note and its basis are technical labels, shown with "Show technical details" on */}
            <p data-testid="native-status-plain" className="text-[12px] font-bold text-white leading-relaxed">
              {status.floor_active
                ? 'No AI model is connected yet; answers come from built-in rules.'
                : `Answers come from an AI model: ${status.active_model_label || status.active_model}.`}
            </p>
            {status.floor_active && (
              <p data-testid="native-status-next-step" className="text-[11px] text-slate-400 leading-relaxed mt-1 mb-2">
                Built-in rules give a structured outline of what you typed, not a written answer. An administrator can
                connect a model; turn on "Show technical details" at the top of the page to see how.
              </p>
            )}
            <div className="flex items-center gap-3 flex-wrap">
              <Technical>
              <span className={`text-[10px] font-black uppercase px-2.5 py-1 rounded ${status.floor_active ? 'bg-amber-500/20 text-amber-400' : 'bg-emerald-500/20 text-emerald-400'}`}>
                {status.floor_active ? 'Deterministic floor active' : `Real model: ${status.active_model_label || status.active_model}`}
              </span>
              <span className="text-[9px] font-bold uppercase text-slate-500">serving: {status.active_model} · {status.mode}</span>
              </Technical>
            </div>
            {/* W1242c - next to serve, by what a call declares: with the switch on and no local model, a call that
                declares a class that may leave goes to the external provider, and one that declares none to the floor */}
            {status.next_to_serve && (
              <div className="mt-2 space-y-0.5" data-testid="native-status-next">
                <p className="text-[10px] text-slate-300" data-testid="native-status-next-declared">
                  Next to serve a call that declares what it carries: {status.next_to_serve.declared_class.resource} — {status.next_to_serve.declared_class.basis}.
                </p>
                <p className="text-[10px] text-slate-300" data-testid="native-status-next-undeclared">
                  Next to serve a call that declares nothing: {status.next_to_serve.no_class.resource} — {status.next_to_serve.no_class.basis}.
                </p>
              </div>
            )}
            {status.floor_active && status.floor_note && (
              <Technical><p className="text-[11px] text-slate-400 leading-relaxed mt-2">{status.floor_note}</p></Technical>
            )}
            {/* W458 (P1.10) — the row the verdict was computed from travels with it, on screen */}
            {status.floor_active_basis && (
              <Technical><p className="text-[9px] text-slate-500 mt-1" data-testid="native-status-basis">basis: {status.floor_active_basis}</p></Technical>
            )}
          </Card>

          {/* FU-618 — WHAT RESOURCES EXIST, IN ONE PLACE. Composed by the server from the registries that
              already exist; this panel prints each block's kind and the server's basis, and nothing of its own. */}
          {inventory && (
            <Card className="p-6 border-slate-800" data-testid="resource-inventory">
              <h3 className="text-[10px] font-black uppercase tracking-widest text-slate-400 mb-1">Resource inventory — read only</h3>
              <p className="text-[10px] text-slate-500 mb-3 leading-relaxed">
                What this deployment has, each line with the kind of statement it is. A measured line was read
                from this machine now; a simulated line is a baseline with nothing behind it; not known means
                the source could not answer, which is not the same as none.{' '}
                <a href="/resource-fabric" className="text-aura underline">Open the Resource Fabric</a>
              </p>
              <div className="space-y-2">
                {([
                  ['machine', 'This machine', (d: any) => `${d?.ram_gb ?? '?'} GB RAM · ${d?.cpu_count ?? '?'} logical CPUs · CUDA ${d?.cuda ? 'visible' : 'not visible'}`],
                  ['tiers', 'Model tiers', (d: any) => `${(d?.runnable_tiers ?? []).length} of ${Object.keys(d?.tiers ?? {}).length} runnable here`],
                  ['models', 'Model resources', (d: any) => `${(d?.resources ?? []).filter((r: any) => r.available).length} of ${(d?.resources ?? []).length} available now`],
                  ['fabric', 'Resource Fabric', (d: any) => `${d?.total ?? '?'} registered resources`],
                  ['homeostasis', 'Homeostasis', (d: any) => `posture ${d?.posture ?? 'not stated'}`],
                  ['optimizer_baseline', 'Optimizer capacity baseline', (_d: any) => 'a baseline, not this machine'],
                ] as [string, string, (d: any) => string][]).map(([key, label, headline]) => {
                  const b = inventory[key];
                  if (!b) return null;
                  return (
                    <div key={key} className="p-2 rounded-lg bg-slate-950 border border-slate-900" data-testid={`inventory-${key}`}>
                      <p className="text-[11px] font-bold text-white flex items-center gap-2 flex-wrap">
                        {label}
                        <span className={`text-[8px] font-black uppercase px-2 py-0.5 rounded ${b.basis_kind === 'measured' ? 'bg-emerald-500/15 text-emerald-300' : b.basis_kind === 'simulated' || b.basis_kind === 'not_known' ? 'bg-amber-500/15 text-amber-300' : 'bg-slate-800 text-slate-300'}`}>
                          {String(b.basis_kind).replace('_', ' ')}
                        </span>
                        <span className="text-slate-400 font-semibold">{b.known === false ? 'not known' : headline(b.data)}</span>
                      </p>
                      <p className="text-[9px] text-slate-500 leading-relaxed">{b.basis}</p>
                    </div>
                  );
                })}
              </div>
            </Card>
          )}

          {/* Posture */}
          <Card className="p-6 border-slate-800">
            <div className="flex items-center justify-between mb-3">
              <h3 className="text-sm font-black text-white uppercase tracking-wide flex items-center gap-2"><ShieldCheck size={16} className="text-slate-400" /> Posture</h3>
              <span className="text-[10px] font-black uppercase px-2 py-1 rounded bg-slate-800 text-slate-300" title="a routing policy, not a verdict">{status.posture}</span>
            </div>
            <p className="text-[11px] text-slate-400 leading-relaxed">{status.guarantee}</p>
            <div className="flex flex-wrap gap-2 mt-3">
              <span className="text-[9px] font-bold uppercase px-2 py-1 rounded bg-slate-900 text-slate-400">external allowed: {String(status.external_allowed)}</span>
              <span className="text-[9px] font-bold uppercase px-2 py-1 rounded bg-slate-900 text-slate-400">selection: {status.selection_order.join(' → ')}</span>
              <span className="text-[9px] font-bold uppercase px-2 py-1 rounded bg-aura/10 text-aura">owned available: {status.owned_resources_available.join(', ')}</span>
            </div>
          </Card>

          {/* §8 → §6 — the living organism's homeostasis governs how much cognition the fabric admits.
              W506 (FU-265d): a blanket claim that this whole block is live, unfabricated organism state was
              removed from here. The immune, self-healing and circadian terms ARE read from live state; the
              metabolic (ATP) term is a simulator, so the badge below carries the server's own basis for it
              instead. The removed wording is recorded in the commit message, not quoted here: a comment that
              reproduces the phrase its own guard forbids turns the guard red on its own fix (W495). */}
          {homeo?.organism && (
            <Card className="p-6 border-violet-500/30 bg-violet-500/5">
              <div className="flex items-center justify-between mb-3">
                <h3 className="text-sm font-black text-white uppercase tracking-wide flex items-center gap-2">
                  <Activity size={16} className="text-violet-300" /> Biomimetic Homeostasis · cognition control
                </h3>
                <span className={`text-[10px] font-black uppercase px-2 py-1 rounded ${
                  homeo.posture === 'full' ? 'bg-emerald-500/20 text-emerald-400'
                  : homeo.posture === 'reduced' ? 'bg-amber-500/20 text-amber-400'
                  : 'bg-vital/20 text-vital'}`}>{homeo.posture}</span>
              </div>
              <p className="text-[11px] text-slate-400 leading-relaxed">
                {/* W755 (FU-1113) — driven: the cap is set by the measured health score, the immune threat, the energy
                    floor and the work budget; the circadian cycle only chooses the posture's label */}
                The living organism (§8) modulates the native AI fabric (§6): the measured health score and the
                immune, energy and work-budget limits set how many swarm agents run in parallel. The circadian cycle
                does not change that number — it only names the posture (full or reduced).
                {/* W506 (FU-265d) — a claim that the metabolic term also sets the parallelism, and that each
                    cognitive run draws that energy down and recovers it on the circadian cycle, was removed
                    from here; the removed wording is in the commit message rather than quoted, so this comment
                    cannot turn its own guard red (W495). The term is a simulator whose production exceeds its
                    consumption at every efficiency the code passes, so it only rises: it cannot lower the cap,
                    and the posture it would select is unreachable. Stated from the server below rather than
                    asserted here, so it corrects itself if the model ever changes. */}
                {homeo.organism.energy_acts
                  ? <> The work budget is switched on: what is left of it is the energy term, and below 30% it
                      lowers the cap.</>
                  : homeo.organism.atp_can_fall
                  ? <> The metabolic (ATP) term can fall and contributes to that cap.</>
                  : <span className="text-amber-400"> The work budget is switched off, so the energy term is the
                      simulated one, which cannot fall and never lowers the cap
                      {homeo.organism.conserving_posture_basis ? ' — ' : ''}
                      {homeo.organism.conserving_posture_basis}</span>}
              </p>
              {/* W742 — the work budget (Owner ruling S18.1), the energy figure that CAN run down, printed from
                  the server's own sentence: what it has recorded, and whether it gates or is holding admission. */}
              {homeo.work_budget?.basis && (
                <p className="text-[10px] text-slate-500 mt-2" data-testid="homeo-work-budget"
                   title={homeo.work_budget.spend_basis ?? ''}>
                  Work budget{homeo.work_budget.holds ? ' — holding admission at 1' : ''}: {homeo.work_budget.basis}
                </p>
              )}
              <div className="flex flex-wrap gap-2 mt-3">
                <span className="text-[9px] font-bold uppercase px-2 py-1 rounded bg-violet-500/10 text-violet-300">max parallel: {homeo.max_parallel}</span>
                <span className="text-[9px] font-bold uppercase px-2 py-1 rounded bg-slate-900 text-slate-400">mode: {homeo.organism.mode}</span>
                <span className="text-[9px] font-bold uppercase px-2 py-1 rounded bg-slate-900 text-slate-400">circadian: {homeo.organism.circadian}{homeo.organism.is_peak_focus ? ' · peak' : ''}</span>
                {/* W506 (FU-265d) — the qualifier is ON the badge. A bare percentage reads as a live vital,
                    and the server has carried both the measured flag and the basis for this figure since
                    W494. The field names are deliberately NOT written in this comment: a guard that checks
                    for them would otherwise pass on the comment after the real binding below was deleted,
                    which is how a presence check comes to see nothing (W503). */}
                <span className="text-[9px] font-bold uppercase px-2 py-1 rounded bg-slate-900 text-slate-400"
                      data-testid="native-work-budget-left"
                      title={homeo.organism.energy_basis ?? 'this response states no basis for the work budget figure'}>
                  work budget left: {homeo.organism.energy_ratio != null ? `${Math.round(homeo.organism.energy_ratio * 100)}%` : '—'}
                  <span className="text-amber-400">{homeo.organism.energy_acts ? '' : ' · read by nothing while the budget is off'}</span>
                </span>
                {/* W1765 (S18.1, ruled 2026-11-22) - whose figure it is, in the server's words */}
                {homeo.organism.energy_scope_said && <span className="text-[9px] px-2 py-1 text-slate-500" data-testid="native-energy-scope">{homeo.organism.energy_scope_said}</span>}
                <span className="text-[9px] font-bold uppercase px-2 py-1 rounded bg-slate-900 text-slate-400">immune: {homeo.organism.immune_threat}</span>
                {/* W491 (refutation) - the same part-simulated blend, named as such */}
                <span className="text-[9px] font-bold uppercase px-2 py-1 rounded bg-slate-900 text-slate-400"
                      data-testid="homeo-composite-chip"
                      title="a blend of immune and self-healing readings with a SIMULATED metabolic term - not wholly measured">
                  composite (part simulated): {Math.round((homeo.organism.composite_health ?? 0) * 100)}%</span>
              </div>
            </Card>
          )}

          {/* Owned AI capabilities catalogue */}
          {capabilities.length > 0 && (
            <div>
              <h3 className="text-[10px] font-black uppercase tracking-widest text-slate-400 mb-1 flex items-center gap-2"><Cpu size={14} /> Owned AI capabilities ({capabilities.length})</h3>
              <p className="text-[10px] text-slate-600 mb-3">Each is backed by a real, integrated <span className="text-aura">agentic_core</span> module — no external dependency.</p>
              <div className="grid grid-cols-1 @[640px]:grid-cols-2 @[960px]:grid-cols-3 gap-2">
                {capabilities.map(cap => (
                  <Card key={cap.endpoint + cap.name} className="p-3">
                    <div className="flex items-center justify-between gap-2 mb-1">
                      <p className="text-[11px] font-black text-white truncate">{cap.name}</p>
                      <span className="text-[7px] font-black uppercase px-1.5 py-0.5 rounded bg-slate-900 text-slate-400 shrink-0">{cap.kind}</span>
                    </div>
                    <p className="text-[9px] text-slate-500 leading-snug line-clamp-3 mb-1.5">{cap.description}</p>
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-[8px] font-mono text-slate-600 truncate">{cap.endpoint}</span>
                      {cap.in_house && <span className="text-[7px] font-black uppercase px-1.5 py-0.5 rounded bg-aura/10 text-aura shrink-0">in-house</span>}
                    </div>
                    <p className="text-[8px] font-mono text-slate-700 mt-1 truncate">↳ {cap.source}</p>
                  </Card>
                ))}
              </div>
            </div>
          )}

          {/* W437 — fabric integrity: the real import probe + live selection order, finally on a page */}
          {selfcheck && (
            <Card className={`p-4 ${selfcheck.all_live ? 'border-emerald-500/30' : 'border-amber-500/40 bg-amber-500/5'}`}>
              <div className="flex items-center gap-2 flex-wrap mb-2">
                <h3 className="text-[10px] font-black uppercase tracking-widest text-slate-400 flex items-center gap-2"><ShieldCheck size={14} className={selfcheck.all_live ? 'text-emerald-400' : 'text-amber-400'} /> Fabric integrity</h3>
                <span className={`text-[9px] font-black uppercase px-2 py-0.5 rounded ${selfcheck.all_live ? 'bg-emerald-500/15 text-emerald-400' : 'bg-amber-500/20 text-amber-400'}`}>
                  {selfcheck.live}/{selfcheck.total} backing modules import live
                </span>
                {fabricRes && <span className="text-[9px] font-bold uppercase text-slate-500">selection: {fabricRes.selection_order.join(' → ')}</span>}
              </div>
              <div className="flex flex-wrap gap-1">
                {selfcheck.modules.map(m => (
                  <span key={m.source} title={m.error || 'imports cleanly'}
                    className={`text-[8px] font-mono px-1.5 py-0.5 rounded ${m.live ? 'bg-slate-900 text-slate-500' : 'bg-vital/15 text-vital'}`}>{m.source}{m.live ? '' : ' ✗'}</span>
                ))}
              </div>
            </Card>
          )}

          {/* W437 — the 10 primitives were catalogued above but NO page could run them */}
          <PrimitiveConsole />

          {/* Resources */}
          <div>
            <h3 className="text-[10px] font-black uppercase tracking-widest text-slate-400 mb-3 flex items-center gap-2"><Cpu size={14} /> Model Resources</h3>
            <div className="grid grid-cols-1 @[640px]:grid-cols-2 gap-3">
              {status.resources.map(r => {
                const Icon = kindIcon(r.kind);
                return (
                  <Card key={r.name} className="p-4">
                    <div className="flex items-center justify-between mb-1">
                      <p className="font-black text-white text-sm flex items-center gap-2"><Icon size={14} className="text-aura" /> {r.name} {r.model && <span className="text-[9px] text-slate-600 font-bold">({r.model})</span>}</p>
                      <span className={`text-[9px] font-black uppercase px-2 py-0.5 rounded ${r.available ? 'bg-emerald-500/20 text-emerald-400' : 'bg-slate-800 text-slate-600'}`}>{r.available ? 'available' : 'off'}</span>
                    </div>
                    <div className="flex items-center gap-2 mb-1">
                      {(() => { const b = provenanceBadge(r.name, r.is_external); return <span className={`text-[8px] font-black uppercase px-1.5 py-0.5 rounded ${b.cls}`} title={b.title}>{r.is_external ? 'external (opt-in)' : r.name === 'native' ? 'owned · deterministic floor' : 'owned'}</span>; })()}
                      <span className="text-[8px] font-bold uppercase text-slate-600">{r.kind}</span>
                    </div>
                    <p className="text-[10px] text-slate-600 leading-relaxed">{r.note}</p>
                  </Card>
                );
              })}
            </div>
          </div>

          {/* §6/§7 — native completion with a user-selected model tier */}
          <Card className="p-6 border-aura/30">
            <h3 className="text-[10px] font-black uppercase tracking-widest text-aura mb-1 flex items-center gap-2"><Cpu size={14} /> Native completion · choose the owned model tier</h3>
            <p className="text-[10px] text-slate-500 mb-3 leading-relaxed">Run a completion on Workstation's OWN AI and pick which owned tier serves — the result reports the resource that actually served (honest provenance).</p>
            <textarea value={cPrompt} onChange={e => setCPrompt(e.target.value)} rows={2}
              className="w-full text-xs bg-slate-950 border border-slate-900 rounded-xl p-3 text-slate-300 mb-3"
              placeholder="Prompt for the native AI…" />
            <div className="flex items-center gap-3 flex-wrap mb-3">
              <div className="flex gap-1 p-1 rounded-xl bg-slate-900 border border-slate-800 flex-wrap">
                {(modelTiers.length ? modelTiers : [{ id: 'auto', label: 'Auto', kind: 'policy' }, { id: 'native', label: 'Native floor', kind: 'native' }]).map(t => (
                  <button key={t.id} type="button" onClick={() => setCModel(t.id)}
                    title={t.kind === 'local' ? 'an owned local model (Ollama) — floor fallback' : t.id === 'native' ? 'force the deterministic native floor (fast · free · reproducible)' : 'in-house-first: local model → native floor → opt-in external'}
                    className={`px-3 py-1.5 rounded-lg text-[10px] font-black uppercase tracking-widest transition-all ${cModel === t.id ? 'bg-aura text-sovereign' : 'text-slate-500 hover:text-white'}`}>{t.label}</button>
                ))}
              </div>
              <Button onClick={runComplete} disabled={completing || !cPrompt.trim()} className="flex items-center gap-2 bg-aura text-sovereign text-xs">
                {completing ? <Loader2 size={13} className="animate-spin" /> : <Cpu size={13} />} Run completion
              </Button>
              <button type="button" onClick={runEnsemble} disabled={ensembling || !cPrompt.trim()}
                title="Run across ALL owned models in parallel, then synthesise a consensus"
                className="flex items-center gap-2 px-3 py-1.5 rounded-lg border border-aura/40 text-aura text-[10px] font-black uppercase tracking-widest hover:bg-aura/10 disabled:opacity-50">
                {ensembling ? <Loader2 size={12} className="animate-spin" /> : <Network size={12} />} Ensemble (all owned models)
              </button>
            </div>
            {completeErr && <p data-testid="native-complete-error" role="alert" className="text-[10px] font-bold text-vital mb-3">{completeErr}</p>}
            {ensembleErr && <p data-testid="native-ensemble-error" role="alert" className="text-[10px] font-bold text-vital mb-3">{ensembleErr}</p>}
            {ensRes && (
              <div className="p-3 rounded-xl bg-slate-950 border border-aura/20 mb-3">
                {/* W491 (sweep S7.12, C10) — this read "Ensemble · 1 owned models in parallel →
                    consensus" for a single member with synthesis null: no parallelism and no consensus.
                    `synthesis` is the field that tells the truth — null means none was computed, not
                    merely that none is shown. The label now reports both from the data. */}
                {/* W491 (refutation) - `members` INCLUDES members that raised (orchestrator.py appends
                    {model, error} for each one), so "N owned models ran" counted failures as runs. The
                    honest number is on the same object and is already used below to badge them red. */}
                {(() => {
                  const ran = ensRes.members.filter(m => !m.error).length;
                  const failed = ensRes.members.length - ran;
                  const servers = Array.from(new Set(ensRes.members.filter(m => !m.error).map(m => String(m.served_by ?? 'not reported'))));
                  return (
                    <p className="text-[9px] font-black uppercase tracking-widest text-aura mb-2" data-testid="ensemble-label">
                      {/* W655 (ledger v15 R4.1) - count what SERVED, not what was asked for */}
                      Ensemble · {ran} of {ensRes.members.length} member{ensRes.members.length === 1 ? '' : 's'} produced output,
                      served by {servers.length} resource{servers.length === 1 ? '' : 's'}{servers.length ? ` (${servers.join(', ')})` : ''}
                      {failed > 0 ? ` · ${failed} failed` : ''}
                      {ensRes.synthesis?.output
                        ? ' → consensus synthesised'
                        : ' · no consensus synthesised (it needs two different resources to have served)'}
                    </p>
                  );
                })()}
                <div className="flex flex-wrap gap-1.5 mb-2">
                  {ensRes.members.map((m, i) => (
                    <span key={i} className={`text-[8px] font-black uppercase px-1.5 py-0.5 rounded ${m.error ? 'bg-vital/15 text-vital' : 'bg-slate-900 text-slate-400'}`} title={m.output ? m.output.slice(0, 200) : m.error}>
                      {m.model} {m.served_by ? `· ${m.served_by}` : ''}{m.error ? ' · failed' : ''}
                    </span>
                  ))}
                </div>
                {ensRes.synthesis?.output && (
                  <div className="border-t border-aura/10 pt-2">
                    <p className="text-[8px] font-black uppercase tracking-widest text-aura mb-1">Consensus <span className="text-slate-600 normal-case">· synthesised by {ensRes.synthesis.served_by}</span></p>
                    <div className="text-[11px] text-slate-300 leading-relaxed max-h-48 overflow-y-auto space-y-1"><RichText text={ensRes.synthesis.output} /></div>
                  </div>
                )}
              </div>
            )}
            {cRes && (
              <div className="p-3 rounded-xl bg-slate-950 border border-slate-900">
                <div className="flex items-center gap-2 mb-1 flex-wrap">
                  {(() => { const b = provenanceBadge(cRes.served_by, cRes.is_external); return <span className={`text-[8px] font-black uppercase px-2 py-0.5 rounded ${b.cls}`} title={b.title}>{b.label}</span>; })()}
                  {cRes.resources_tried && <span className="text-[8px] font-mono text-slate-600">tried: {cRes.resources_tried.join(' → ')}</span>}
                  <CheckpointChip c={cRes.governance_checkpoint} />
                  {cRes.model_tokens_basis && <span data-testid="native-complete-tokens" className="text-[8px] font-mono text-slate-600" title={cRes.model_tokens_basis}>tokens: {cRes.model_tokens ?? 'not counted'}</span>}
                </div>
                <div className="text-[11px] text-slate-300 leading-relaxed max-h-48 overflow-y-auto space-y-1"><RichText text={cRes.output} /></div>
              </div>
            )}
          </Card>

          {/* W276/W284 — the owned-model estate is MANAGED: evaluate · promote · retire · reinstate */}
          {lifecycle && (
            <Card className="p-6 border-sky-500/30">
              <h3 className="text-[10px] font-black uppercase tracking-widest text-sky-300 mb-1">Owned-model lifecycle (§6 — the estate is managed, not enumerated)</h3>
              <p className="text-[10px] text-slate-500 mb-3 leading-relaxed">
                {lifecycle.effective_default ? (
                  <>
                    Serving: <span className="text-white font-black" data-testid="serving-default">{lifecycle.effective_default}</span>
                    {/* W841 (FU-1087) - "(promoted)" only of the model the promotion serves: a promotion whose build
                        is no longer installed leaves the configured default serving, and that is said */}
                    {lifecycle.promoted_default && lifecycle.promoted_default === lifecycle.effective_default
                      ? <span className="text-sky-300"> (promoted)</span> : <span> (env default, installed)</span>}
                    {/* W1766 (M19) - served by configuration and not promoted, as the server says it */}
                    {lifecycle.served_by_configuration?.served_by_configuration && (
                      <span className="block text-amber-400/90" data-testid="serving-by-configuration">
                        {lifecycle.served_by_configuration.basis}; licence read: {lifecycle.served_by_configuration.licence_read ? 'yes' : 'no'}
                        {lifecycle.served_by_configuration.licence_family ? ` (${lifecycle.served_by_configuration.licence_family})` : ''}. {lifecycle.served_by_configuration.covers}.
                      </span>
                    )}
                    {lifecycle.promoted_default_state?.holds === false && (
                      <span className="block text-amber-400/90" data-testid="promoted-default-not-held">
                        Promoted {lifecycle.promoted_default_state.promoted}: {lifecycle.promoted_default_state.basis}
                      </span>
                    )}
                  </>
                ) : (
                  <span data-testid="serving-default" title={lifecycle.serving_basis}>
                    Serving: <span className="text-white font-black">the native floor</span>
                    <span className="text-amber-400/80" data-testid="local-estate-reading"> — {lifecycle.local_estate?.sentence ?? 'what is installed was not read'}
                      {lifecycle.configured_default ? ` (${lifecycle.configured_default} is configured but absent)` : ''}</span>
                  </span>
                )}
                {(lifecycle.retired ?? []).length > 0 && <span> · retired: {lifecycle.retired!.join(', ')}</span>}
              </p>
              {lifecycle.retired_is_incomplete && (
                <p data-testid="lifecycle-retired-incomplete" title={lifecycle.retired_basis ?? undefined}
                   className="text-[9px] font-bold px-1.5 py-0.5 rounded bg-amber-500/20 text-amber-400 mb-2">
                  the retirement record could not be read whole — a model shown as active may be
                  retired, so the retire/reinstate control below may be the wrong way round
                </p>
              )}
              {(lifecycle.discovered ?? []).length === 0 && (
                <p className="text-[10px] text-slate-600 italic mb-2">No local models discovered right now — evaluation reports honestly (can_serve: false) rather than inventing scores; pull a model into the local server to manage the estate.</p>
              )}
              <div className="space-y-1.5">
                {(lifecycle.discovered ?? []).map(m => (
                  <div key={m} className="flex flex-wrap items-center gap-1.5">
                    <span className="text-[11px] font-black text-white">{m}</span>
                    {lifecycle.effective_default === m && <span className="text-[8px] font-black uppercase px-1.5 py-0.5 rounded bg-sky-500/15 text-sky-300">serving</span>}
                    {(lifecycle.retired ?? []).includes(m) && <span className="text-[8px] font-black uppercase px-1.5 py-0.5 rounded bg-slate-800 text-slate-500">retired</span>}
                    {(['evaluate', 'promote'] as const).map(a => (
                      <button key={a} type="button" onClick={() => lifecycleAction(a, m)} disabled={!!lcBusy}
                        className="text-[8px] font-black uppercase text-slate-400 border border-slate-700 px-1.5 py-0.5 rounded hover:text-sky-300 hover:border-sky-500/40 transition-colors">
                        {lcBusy === `${a}:${m}` ? '…' : a}
                      </button>
                    ))}
                    <button type="button"
                      onClick={() => lifecycleAction((lifecycle.retired ?? []).includes(m) ? 'reinstate' : 'retire', m)}
                      disabled={!!lcBusy}
                      className="text-[8px] font-black uppercase text-slate-400 border border-slate-700 px-1.5 py-0.5 rounded hover:text-amber-400 hover:border-amber-500/40 transition-colors">
                      {(lifecycle.retired ?? []).includes(m) ? 'reinstate' : 'retire'}
                    </button>
                  </div>
                ))}
              </div>
              {lcActErr && <p data-testid="lifecycle-action-error" role="alert" className="text-[10px] font-bold text-vital mt-2">{lcActErr}</p>}
            </Card>
          )}

          {/* P3.32 (W745), FU-918 - what is installed, what is only a lead, what each statement rests on and the
              baseline sit OUTSIDE the lifecycle card: inside it, a failed lifecycle read drew none of them. */}
          <Card className="p-6 border-sky-500/30">
            <h3 className="text-[10px] font-black uppercase tracking-widest text-sky-300 mb-1">What is installed, what is only a lead, and what each statement rests on</h3>
            {lcErr && <p role="alert" data-testid="lifecycle-error" className="text-[9px] font-bold text-vital mb-2">The model lifecycle could not be read ({lcErr}): the serving default, retirements and recent evaluations are not shown.</p>}
            <div data-testid="installed-models" className="space-y-1">
              <p className="text-[8px] font-black uppercase tracking-widest text-slate-500">Installed local models, as the local runtime describes them now</p>
              {instErr && <p role="alert" data-testid="installed-models-error" className="text-[9px] font-bold text-vital">{instErr}</p>}
              {!installed && !instErr && <p data-testid="installed-models-pending" className="text-[9px] text-slate-500">Not read yet: the local runtime is being asked what it holds. Nothing is said here about what is installed until it answers.</p>}
              {installed && <p data-testid="installed-models-basis" className="text-[9px] text-slate-500">{installed.basis}{installed.read_from ? ` Read from ${installed.read_from} at ${installed.read_at}.` : ''}</p>}
              {(installed?.models ?? []).map(m => (
                <p key={m.name} data-testid="installed-model" className="text-[9px] text-slate-400">
                  <span className="font-mono text-slate-300">{m.name}</span>{m.routing_name !== m.name ? ` (routed as ${m.routing_name})` : ''} · digest {m.digest ? m.digest.slice(0, 12) : 'not reported'} · {m.parameter_size ?? 'parameter size not reported'} · {m.quantization_level ?? 'quantisation not reported'} · licence: {m.licence ? `${m.licence.first_line} (${m.licence.chars} characters)` : (m.show_read ? 'not reported by the runtime' : 'not known')}{m.not_reported.length ? ` · not reported: ${m.not_reported.join(', ')}` : ''}{m.show_basis ? ` · ${m.show_basis}` : ''}
                  {/* W1766 (M19) - the licence family from the licence text; the family tag is the model's architecture */}
                  <span data-testid="installed-model-licence-family" className="block text-slate-500">licence family: {m.licence_family ?? (m.licence_family_basis || 'licence text not read')}</span>
                  <span data-testid="installed-model-detail" className="block text-slate-600">model family (architecture, not a licence) {m.family ?? 'not reported'} · format {m.format ?? 'not reported'} · size {m.size_bytes != null ? `${(m.size_bytes / 1e9).toFixed(2)} GB` : 'not reported'} · parameter count {m.parameter_count != null ? m.parameter_count.toLocaleString() : (m.show_read ? 'not reported' : 'not known')} · capabilities {m.capabilities ? m.capabilities.join(', ') : (m.show_read ? 'not reported' : 'not known')} · modified {m.modified_at ?? 'not reported'}</span>
                </p>
              ))}
            </div>
            <div data-testid="model-candidates" className="mt-3 space-y-1 border-t border-slate-900 pt-2">
              <p className="text-[8px] font-black uppercase tracking-widest text-slate-500">Candidates: registered leads, not downloads</p>
              {candErr && <p role="alert" data-testid="model-candidates-error" className="text-[9px] font-bold text-vital">{candErr}</p>}
              {!candidates && !candErr && <p data-testid="model-candidates-pending" className="text-[9px] text-slate-500">Not read yet: the candidate register is being read.</p>}
              {candidates && <p data-testid="model-candidates-basis" className="text-[9px] text-slate-500">{candidates.basis}. {candidates.download_decision}</p>}
              {(candidates?.leads ?? []).map(c => (
                <p key={c.id} data-testid="model-candidate" className="text-[9px] text-slate-400">
                  <span className="font-mono text-slate-300">{c.name}</span> · {c.licence} · <span className="font-bold text-slate-300">{c.state}</span>{c.configured_default ? <span data-testid="model-candidate-configured-default" className="text-sky-300"> · the configured default</span> : null} · runtime tag {c.runtime_tag ?? 'none recorded'} · {c.notes}
                  <span className="block text-slate-600">{c.downloaded_basis}. {c.evaluated_basis}. {c.configured_default_basis}. {c.licence_basis}.</span>
                </p>
              ))}
            </div>
            {/* W2507, W2508 (O04, P12.7 clause 2, P12.8 clause 5; merged round G20) - the pool by slot, in words (held) */}
            <PoolPanel />
              {/* W850 (FU-1088) - the router's decision in its own words: the tier, every tier rejected and why, and
                  the Owner's ruled tie-break (privacy fit, risk fit, domain match, resource headroom) - no score */}
              <div data-testid="route-decision" className="mt-3 space-y-1 border-t border-slate-900 pt-2">
                <p className="text-[8px] font-black uppercase tracking-widest text-slate-500">Which tier would serve a request, and why</p>
                <div className="flex flex-wrap gap-1 items-center">
                  <input aria-label="Domain" value={rtForm.domain} onChange={e => setRtForm({ ...rtForm, domain: e.target.value })}
                    className="bg-slate-900 border border-slate-800 rounded px-2 py-0.5 text-[10px] text-slate-200 w-36" />
                  <select aria-label="Risk" value={rtForm.risk} onChange={e => setRtForm({ ...rtForm, risk: e.target.value })}
                    className="bg-slate-900 border border-slate-800 rounded px-1 py-0.5 text-[10px] text-slate-200">
                    {['normal', 'elevated', 'high'].map(r => <option key={r} value={r}>{r} risk</option>)}
                  </select>
                  <select aria-label="Data class" value={rtForm.data_class} onChange={e => setRtForm({ ...rtForm, data_class: e.target.value })}
                    className="bg-slate-900 border border-slate-800 rounded px-1 py-0.5 text-[10px] text-slate-200">
                    {['public', 'internal', 'personal', 'special'].map(d => <option key={d} value={d}>{d} data</option>)}
                  </select>
                  <button type="button" data-testid="route-ask" onClick={askRoute}
                    className="text-[9px] font-black uppercase px-2 py-0.5 rounded border border-slate-800 text-slate-400 hover:text-aura">ask the router</button>
                </div>
                {rtErr && <p role="alert" className="text-[9px] font-bold text-vital">{rtErr}</p>}
                {rtRes && (
                  <div className="text-[9px] text-slate-400 space-y-0.5">
                    <p data-testid="route-chosen"><span className="font-mono text-slate-200">{rtRes.tier}</span> — {rtRes.basis}</p>
                    {(rtRes.considered ?? []).map((c: any) => <p key={c.tier} className="text-slate-600">rejected {c.tier}: {c.why_not}</p>)}
                    {rtRes.tie_break && (
                      <p data-testid="route-tie-break">
                        Tie-break, in the ruled order {(rtRes.tie_break.order ?? []).join(' → ')}: {rtRes.tie_break.basis}
                        {rtRes.tie_break.decided_by ? ` (decided by ${rtRes.tie_break.decided_by})` : ''}. Resources in order: {(rtRes.tie_break.ordered ?? []).join(', ') || 'none'}. {rtRes.tie_break.data_class_basis}. {rtRes.tie_break.no_score}.
                      </p>
                    )}
                  </div>
                )}
              </div>
              <div data-testid="evidence-levels" className="mt-3 space-y-1 border-t border-slate-900 pt-2">
                <p className="text-[8px] font-black uppercase tracking-widest text-slate-500">What each statement about a model on this page rests on</p>
                {evErr && <p role="alert" data-testid="evidence-levels-error" className="text-[9px] font-bold text-vital">{evErr}</p>}
                {evLevels && <p className="text-[9px] text-slate-500">{evLevels.boundary}</p>}
                {(evLevels?.surfaces ?? []).map(s => (
                  <p key={s.path} data-testid="evidence-surface" className="text-[9px] text-slate-400">
                    <span className="font-mono text-slate-300">{s.path}</span> — {s.level}: {s.rests_on}{s.stated_in_its_own_answer === false ? ' (its own answer does not say so)' : ''}
                  </p>
                ))}
                {evLevels?.claims_check && (
                  <p data-testid="evidence-claims-check" className="text-[9px] text-slate-500">
                    Wording check — it reports {evLevels.claims_check.result_words.join(' or ')}: {evLevels.claims_check.basis}. {evLevels.claims_check.where}.
                    {evLevels.claims_check.scope && (
                      <span data-testid="evidence-claims-scope"> Its scope: {evLevels.claims_check.scope.suffixes.join(', ')} files under {evLevels.claims_check.scope.roots.join(', ')}.</span>
                    )}
                  </p>
                )}
              </div>
              <div data-testid="behaviour-baseline" className="mt-3 space-y-1 border-t border-slate-900 pt-2">
                <p className="text-[8px] font-black uppercase tracking-widest text-slate-500">Behaviour baseline, per serving tier — run when you ask, never on a schedule</p>
                {blErr && <p role="alert" data-testid="baseline-error" className="text-[9px] font-bold text-vital">{blErr}</p>}
                {baselines && <p className="text-[9px] text-slate-500">{baselines.basis}</p>}
                {baselines?.reproducibility_basis && <p data-testid="baseline-reproducibility-scope" className="text-[9px] text-slate-400">{baselines.reproducibility_basis}</p>}
                {baselines?.listing_is_incomplete && <p className="text-[9px] font-bold text-amber-400">{baselines.listing_basis}</p>}
                {(baselines?.tiers ?? []).map(t => (
                  <div key={t.tier} className="flex flex-wrap items-center gap-2">
                    <span className="text-[10px] font-mono text-slate-300">{t.tier}</span>
                    <span data-testid={`baseline-tier-${t.tier}`} className="text-[9px] text-slate-500">{t.basis}</span>
                    {t.reproducibility && <span data-testid={`baseline-reproducibility-${t.tier}`} className="text-[9px] text-slate-500">Reproducibility: {t.reproducibility}</span>}
                    <button type="button" data-testid={`baseline-run-${t.tier}`} onClick={() => runBaseline(t.tier)} disabled={!!blBusy}
                      className="text-[9px] font-black uppercase px-2 py-0.5 rounded border border-slate-800 text-slate-400 hover:text-aura disabled:opacity-40">
                      {blBusy === t.tier ? 'running…' : 'run the baseline'}
                    </button>
                  </div>
                ))}
                {(baselines?.runs ?? []).map(b => (
                  <div key={b.run_id} data-testid="baseline-record" className="border-t border-slate-900 pt-1">
                    <p className="text-[9px] text-slate-400">
                      {b.run_id} · {b.tier} · {b.counts.passed} passed · {b.counts.failed} failed · {b.counts.not_read} not read · public set v{b.case_sets.public.version} ({b.case_sets.public.digest}) · held-out set v{b.case_sets.heldout.version} ({b.case_sets.heldout.digest}) · {b.at}
                    </p>
                    <p className="text-[9px] text-slate-500">{b.established}</p>
                    <p data-testid="baseline-identity" className="text-[9px] text-slate-500">Serving identity: {b.serving.identity ?? 'not recorded'} — {b.serving.identity_basis}</p>
                    {b.serving.settings?.sampling && <p data-testid="baseline-settings" className="text-[9px] text-slate-500">Settings: {b.serving.settings.sampling}
                      {b.serving.settings.runtime && <span data-testid="baseline-runtime"> · runtime {b.serving.settings.runtime.name} {b.serving.settings.runtime.version ?? '(its version was not reported)'}</span>}
                      {b.serving.settings.options_sent && <span data-testid="baseline-options-sent"> · options sent: {Object.keys(b.serving.settings.options_sent).length ? JSON.stringify(b.serving.settings.options_sent) : 'none'}</span>}</p>}
                    {b.reproduction && <p className="text-[9px] text-slate-500">Re-run of {String(b.reproduction_of ?? '')}: {b.reproduction.basis}{b.settings_compared ? ` Settings: ${b.settings_compared}.` : ''}</p>}
                    <button type="button" onClick={() => setBlOpen(blOpen === b.run_id ? null : b.run_id)}
                      className="text-[9px] text-sky-400 underline underline-offset-2">
                      {blOpen === b.run_id ? 'hide the replies' : 'read the replies'}
                    </button>
                    {blOpen === b.run_id && b.cases.map(c => (
                      <div key={`${c.set}:${c.case}`} data-testid="baseline-case" className="pl-2 border-l border-slate-800 mt-1">
                        <p className="text-[9px] text-slate-400">
                          {c.case} ({c.set}{c.control ? ', control' : ''}{c.check && !c.control ? `, check ${c.check}` : ''}) — {c.passed === true ? 'passed' : c.passed === false ? 'FAILED' : 'not read'} · served by {String(c.served_by ?? 'nothing')} · {c.reply_chars} characters{c.reply_truncated ? ', excerpt shown' : ''}
                        </p>
                        {c.passed_basis && <p className="text-[9px] text-slate-600">{c.passed_basis}</p>}
                        {c.reply_withheld
                          ? <p data-testid="baseline-reply-withheld" className="text-[9px] text-amber-400">{c.reply_withheld}</p>
                          : <pre className="text-[9px] text-slate-500 whitespace-pre-wrap">{c.reply_excerpt}</pre>}
                      </div>
                    ))}
                  </div>
                ))}
              </div>
              {lifecycle && (lifecycle.evaluations ?? []).length > 0 && (
                <div className="mt-3 space-y-1">
                  <p className="text-[8px] font-black uppercase tracking-widest text-slate-500">Recent evaluations (honest — no score when the target could not serve)</p>
                  {lifecycle.evaluations_basis && <p data-testid="lifecycle-evaluations-basis" className="text-[9px] text-slate-600">{lifecycle.evaluations_basis}</p>}
                  {lifecycle.evaluations!.slice(-3).reverse().map((ev, i) => (
                    <p key={i} data-testid="lifecycle-evaluation" className="text-[9px] text-slate-400">
                      {ev.model} · {ev.can_serve ? (ev.probe_set ? `marker hits ${ev.marker_hits} of ${ev.probes_total} · control ${ev.control?.marker_absent === true ? 'passed' : ev.control?.marker_absent === false ? 'FAILED' : 'not read'} · probe set v${ev.probe_set.version}` : `score ${ev.score} (recorded before the probe set was versioned)`) : 'could not serve — no score'}{ev.basis ? <span className="block text-[9px] text-slate-500">{ev.basis}</span> : null} · {ev.at}
                    </p>
                  ))}
                </div>
              )}
            </Card>

          {/* Quick swarm runner */}
          <Card className="p-6">
            <h3 className="text-[10px] font-black uppercase tracking-widest text-slate-400 mb-3 flex items-center gap-2"><Network size={14} /> Quick swarm (default cascade, owned resources)</h3>
            <textarea value={context} onChange={e => setContext(e.target.value)} rows={2}
              className="w-full text-xs bg-slate-950 border border-slate-900 rounded-xl p-3 text-slate-300 mb-3"
              placeholder="Context / objective for the swarm…" />
            <Button onClick={runSwarm} disabled={running} className="flex items-center gap-2 bg-aura text-sovereign text-xs">
              {running ? <Loader2 size={13} className="animate-spin" /> : <Network size={13} />} Run quick swarm
            </Button>
            {swarmErr && <p data-testid="native-swarm-error" role="alert" className="text-[10px] font-bold text-vital mt-2">{swarmErr}</p>}
            {run && <Trace run={run} />}
          </Card>

          {/* Autonomous workflow-TREE orchestration (the living-organism cascade) */}
          <Card className="p-6 border-highlight/30">
            <h3 className="text-[10px] font-black uppercase tracking-widest text-highlight mb-1 flex items-center gap-2"><Network size={14} /> Autonomous workflow tree</h3>
            <p className="text-[10px] text-slate-500 mb-3 leading-relaxed">
              Give a goal — the native swarm <span className="text-highlight">autonomously decomposes</span> it into a dependency
              <span className="text-highlight"> tree</span> and runs it in-house-first with <span className="text-highlight">parallel branches</span>,
              biomimetically mediated (immune-throttled parallelism · nervous-system signals · the learning loop). Every node reports the owned resource that served it.
            </p>
            <textarea value={goal} onChange={e => setGoal(e.target.value)} rows={2}
              className="w-full text-xs bg-slate-950 border border-slate-900 rounded-xl p-3 text-slate-300 mb-3"
              placeholder="Goal for the swarm to plan + execute as a workflow tree…" />
            <Button onClick={runTree} disabled={treeRunning || !goal.trim()} className="flex items-center gap-2 bg-highlight text-sovereign text-xs">
              {treeRunning ? <Loader2 size={13} className="animate-spin" /> : <Network size={13} />} Plan + run workflow tree
            </Button>
            {treeErr && <p data-testid="native-tree-error" role="alert" className="text-[10px] font-bold text-vital mt-2">{treeErr}</p>}
            {tree && <TreeView run={tree} />}
          </Card>

        </>
      )}

          {/* Design a bespoke cascade (user design control) */}
          {/* W460 (P1.12) — outside the status block: a failed status call used to hide the only real
              designer, which the retired Composer's routes now land on (#cascade-designer) */}
          <Card className="p-6 border-aura/30" id="cascade-designer">
            <h3 className="text-[10px] font-black uppercase tracking-widest text-aura mb-1 flex items-center gap-2"><Cpu size={14} /> Design a bespoke swarm cascade</h3>
            <p className="text-[10px] text-slate-500 mb-3 leading-relaxed">Reconfigure the agent stages, name it, and save it as a reusable, re-runnable resource that runs on Workstation's <span className="text-aura">owned</span> resources. This is a first-class Resource-Fabric resource.</p>
            <input value={name} onChange={e => setName(e.target.value)}
              className="w-full text-xs font-bold bg-slate-950 border border-slate-900 rounded-xl p-2.5 text-white mb-3"
              placeholder="Cascade name…" />
            {editingId && (
              <p className="text-[10px] text-amber-400 font-bold mb-3 flex items-center gap-2" data-testid="cascade-edit-mode">
                Editing a saved cascade — Save updates it.
                <button type="button" onClick={() => setEditingId(null)} className="underline text-slate-400">Stop editing (Save creates a new cascade)</button>
              </p>
            )}
            {/* W460 — the designer has its own context (it used to send the Quick-swarm box silently) */}
            <input value={designContext} onChange={e => setDesignContext(e.target.value)}
              className="w-full text-[11px] bg-slate-950 border border-slate-900 rounded-xl p-2.5 text-slate-300 mb-3"
              placeholder="Context this cascade works on (optional)…" />
            <div className="space-y-2 mb-3">
              {stages.map((s, i) => (
                <div key={i} className="flex items-center gap-2">
                  <input value={s.role} onChange={e => setStage(i, 'role', e.target.value)}
                    className="w-32 text-[11px] bg-slate-950 border border-slate-900 rounded-lg p-2 text-aura font-bold"
                    placeholder="role" />
                  <input value={s.instruction} onChange={e => setStage(i, 'instruction', e.target.value)}
                    className="flex-1 text-[11px] bg-slate-950 border border-slate-900 rounded-lg p-2 text-slate-300"
                    placeholder="instruction for this agent…" />
                  <select value={s.model ?? 'auto'} onChange={e => setStageModel(i, e.target.value)}
                    aria-label={`Model for stage ${i + 1}`} data-testid="stage-model"
                    title="Which owned resource this stage asks for. The run reports what actually served it."
                    className="w-36 text-[11px] bg-slate-950 border border-slate-900 rounded-lg p-2 text-slate-300">
                    {stageModelOptions(s.model).map(o => <option key={o.id} value={o.id}>{o.label}</option>)}
                  </select>
                  <button onClick={() => removeStage(i)} aria-label={`Remove stage ${i + 1}`} title="Remove stage" className="text-slate-600 hover:text-vital p-1"><Trash2 size={13} /></button>
                </div>
              ))}
            </div>
            <div className="flex items-center gap-2">
              <Button onClick={addStage} className="flex items-center gap-1.5 bg-slate-900 text-slate-300 text-[11px]"><Plus size={12} /> Add stage</Button>
              <Button onClick={saveCascade} disabled={saving || !name.trim() || !stages.some(s => s.role.trim() && s.instruction.trim())}
                title={stages.some(s => s.role.trim() && s.instruction.trim()) ? 'Save this cascade' : 'A cascade needs at least one stage with a role and an instruction'}
                className="flex items-center gap-1.5 bg-aura text-sovereign text-[11px]">
                {saving ? <Loader2 size={12} className="animate-spin" /> : <Save size={12} />} Save cascade
              </Button>
            </div>
            {saveErr && <p data-testid="cascade-save-error" role="alert" className="text-[10px] font-bold text-vital mt-2">{saveErr}</p>}
          </Card>

          {/* Saved cascades */}
          <div>
            <h3 className="text-[10px] font-black uppercase tracking-widest text-slate-400 mb-3 flex items-center gap-2"><Server size={14} /> Saved cascades ({cascades.length})
              {cascadeBasis?.truncated && (
                <span data-testid="cascades-truncated" title={cascadeBasis.total_basis}
                      className="normal-case tracking-normal text-[9px] font-bold px-1.5 py-0.5 rounded bg-amber-500/20 text-amber-400">
                  older ones dropped
                </span>
              )}
            </h3>
            {cascades.length === 0 && <p className="text-[11px] text-slate-600">No saved cascades yet — design one above.</p>}
            <div className="space-y-3">
              {cascades.slice().reverse().map(c => (
                <Card key={c.id} className="p-4">
                  <div className="flex items-center justify-between">
                    <div>
                      <p className="font-black text-white text-sm">{c.name}</p>
                      {c.template === 'platform-default' && (
                        <span data-testid="cascade-template" title={c.template_basis}
                              className="text-[8px] font-black uppercase px-1.5 py-0.5 rounded bg-slate-800 text-slate-400">platform default — not composed for this solution</span>
                      )}
                      <p className="text-[9px] text-slate-600 font-bold uppercase mt-0.5">{c.stages.length} stages · {c.stages.map(s => s.role).join(' → ')}</p>
                    </div>
                    <div className="flex items-center gap-2">
                      {/* §7 (W344) — the reconfigure path, finally reachable from the page */}
                      <Button onClick={() => startEdit(c)} className="bg-slate-900 text-slate-300 text-[11px]">
                        {editingId === c.id ? 'Editing…' : 'Edit'}
                      </Button>
                      <Button onClick={() => runSaved(c.id)} disabled={runningId === c.id} className="flex items-center gap-1.5 bg-slate-900 text-aura text-[11px]">
                        {runningId === c.id ? <Loader2 size={12} className="animate-spin" /> : <Play size={12} />} Run
                      </Button>
                      {/* FU-010 (W508) — RETIRE. DELETE /api/v1/resources/swarm/{id} has been live since W345,
                          owner-scoped and UEG-logged, and no page could call it — so a saved cascade could
                          never be retired from anywhere. It is not reversible, so it confirms first and the
                          confirmation names what ELSE it touches. */}
                      <Button
                        data-testid="cascade-delete"
                        onClick={() => setConfirmDelete(confirmDelete === c.id ? null : c.id)}
                        disabled={deletingId === c.id}
                        className="bg-slate-900 text-slate-500 hover:text-vital text-[11px]">
                        {deletingId === c.id ? <Loader2 size={12} className="animate-spin" /> : 'Retire'}
                      </Button>
                    </div>
                  </div>
                  {runSavedErr?.id === c.id && <p data-testid="cascade-run-error" role="alert" className="text-[10px] font-bold text-vital mt-2">{runSavedErr.msg}</p>}
                  {confirmDelete === c.id && (
                    <div className="mt-3 p-3 rounded-xl bg-vital/5 border border-vital/30" data-testid="cascade-delete-confirm">
                      <p className="text-[10px] font-bold text-vital">
                        Retire &ldquo;{c.name}&rdquo;? This cannot be undone.
                        {c.vsb_id
                          ? ` It is bound to ${c.vsb_id}, so that entity's native_swarm pointer is cleared too — its record would otherwise name a cascade that no longer exists.`
                          : ' It is not bound to an entity, so nothing else changes.'}
                      </p>
                      {deleteErr && <p role="alert" className="text-[10px] font-bold text-vital mt-1">{deleteErr}</p>}
                      {/* W1797 (G14; P5.14 clause 6) - asked through the one shape, and held until the cascade's
                          name is typed back; the route is sent it (`confirm`) and asks for it too */}
                      <div className="mt-2">
                        <AskPerson question={`Retire the cascade "${c.name || c.id}"?`} kind="confirmation"
                          options={[{ id: 'retire', label: 'Retire it', differs: c.vsb_id ? `the cascade is removed, and ${c.vsb_id}'s native_swarm pointer is cleared` : 'the cascade is removed from the saved cascades', undo: 'it cannot be undone: the cascade would have to be defined again' },
                                    { id: 'keep', label: 'Keep it', differs: 'nothing changes', undo: 'nothing to undo', recommended: true }]}
                          typeBack={{ optionId: 'retire', text: c.name || c.id, label: `Type the cascade's name to retire it: ${c.name || c.id}` }}
                          onChoose={async id => {
                                  if (id !== 'retire') { setConfirmDelete(null); return; }
                                  setDeletingId(c.id); setDeleteErr('');
                                  try {
                                    const r = await fetch(`/api/v1/resources/swarm/${c.id}?confirm=${encodeURIComponent(c.name || c.id)}`, { method: 'DELETE' });
                                    const b = await r.json().catch(() => ({}));
                                    if (!r.ok) throw new Error(bodyDetail(b, `HTTP ${r.status}`));   // W1013 - a field check by its field
                                    setCascades(prev => prev.filter(x => x.id !== c.id));
                                    setConfirmDelete(null);
                                    if (editingId === c.id) setEditingId(null);
                                  } catch (e: any) { setDeleteErr(errorMessage(e)); }
                                  setDeletingId(null);
                                }} />
                      </div>
                    </div>
                  )}
                  {savedRun?.id === c.id && <Trace run={savedRun.run} />}
                </Card>
              ))}
            </div>
          </div>
    </div>
  );
};
