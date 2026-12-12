import React, { useState, useEffect } from 'react';
import { provenanceBadge, qmsChip, provenanceMapBadge, provenanceMapFromTrace, complianceChip, immuneReading, apiJson, bodyDetail } from '../../lib/api';
import { ReadFailures, useReadFailures } from '../../components/ReadFailures';   // W929
import { useNavigate } from 'react-router-dom';
import { Card, Button } from '@workstation/ui';
import {
  Boxes, Cpu, FlaskConical, Factory, Dna, ShieldCheck, Layers,
  Check, Loader2, Sparkles, Recycle, Play, X,
  Hammer, Zap, BarChart3, Brain, BookOpen, Code2, Rocket, Package, ArrowRight, Wand2,
} from 'lucide-react';
import { DomainTool } from '../../components/DomainTool';
import { InstrumentCellPanel } from '../../components/InstrumentCellPanel';
import { LabComparePanel } from './LabComparePanel';   // W2504 (G09) - the lab's read panel, held
import { AskPerson } from '../../components/AskPerson';   // W1797 (G14): retiring a design cannot be undone

// ── Process-intelligence studios ────────────────────────────────────────────────
// The Resource Fabric is the single hub for every engine. Each standalone studio below
// is a real §7 surface (its own page/route); launching from here keeps the nav lean while
// nothing is orphaned — the engines remain first-class, reachable in one click from the Fabric.
const STUDIOS: { name: string; desc: string; route: string; icon: React.ComponentType<any> }[] = [
  { name: 'Synthesis Studio',  desc: 'Ingest & synthesise knowledge',      route: '/synthesis',     icon: Sparkles },
  { name: 'Synthesis Nexus',   desc: 'Four-layer engine orchestration',     route: '/nexus',         icon: Sparkles },
  { name: 'Forge Pipeline',    desc: 'Forge digital resources',             route: '/forge-pipeline',icon: Hammer },
  // W495 (FU-127, S8.7) — the page runs ONE domain narrative; it mutates and iterates nothing.
  // (The engine that does iterate variants is the Incubator, on the next line.)
  { name: 'Digital Reactor',   desc: 'Narrate a domain pipeline (nothing executed)', route: '/reactor', icon: Zap },
  { name: 'Incubator',         desc: 'Evolve fitness over generations',     route: '/incubator',     icon: FlaskConical },
  { name: 'Reactor Studio',    desc: '2D/3D visual analytics',              route: '/reactor-studio',icon: BarChart3 },
  { name: 'Factory',           desc: 'Produce deliverables at scale',       route: '/factory',       icon: Factory },
  { name: 'Generator',         desc: 'Generate one artefact (code/schema/…)', route: '/generator',    icon: Wand2 },
  { name: 'Intelligence Lab',  desc: '8-stage BDP / SPI methodology',       route: '/intelligence',  icon: Brain },
  { name: 'Authorship Engine', desc: '9-stage scholarship & authorship',    route: '/authorship',    icon: BookOpen },
  { name: 'Design & Dev',      desc: '9-stage design & development',        route: '/design-dev',    icon: Code2 },
  { name: 'Solutions',         desc: 'Design · Build · Launch a solution',  route: '/solutions',     icon: Rocket },
  { name: 'Build to Order',    desc: 'Bespoke build-to-order pipeline',     route: '/bto',           icon: Package },
];

// ── Types ─────────────────────────────────────────────────────────────────────

interface Resource {
  id: string; name: string; resource_class: string; type: string; description: string;
  capabilities: string[]; reconfigurable_params: Record<string, string>; endpoint: string;
  methods: string[]; reusable: boolean; rerunnable: boolean; biomimetic: boolean; usable_in: string[];
  // W641 (FU-674) — whether composing this resource runs its engine; null = the server could not check
  fabric_runs_engine?: boolean | null; fabric_runs_basis?: string; fabric_handler_kind?: string | null;
  // W815 (FU-911) - what composing it runs, where that is not its declared endpoint
  runs_instead?: string; runs_instead_basis?: string;
}
// W917 (FU-609) — a saved composition's lifecycle, as GET /resources/compositions serves it: derived on each read
// and never stored (W915). expiry_recorded is the beat's record of an expiry, once it has written one (W916).
interface CompositionLifecycle {
  state: string;                      // provisioned · operating · expired · not known
  runnable: boolean;
  expires_at: string | null;
  expired: boolean | null;
  runs_kept: number | null;
  last_run_at: string | null;
  not_known_because: string | null;
  read_at: string;
  basis: string;
  expiry_recorded: { expired_at: string; recorded_at: string; recorded_by: string } | null;
}

// W917 — a refusal's own sentence (the API's detail), so a refused action is never read as done
async function refusalOf(r: Response): Promise<string> {
  try {
    const d = await r.json();
    return bodyDetail(d, `Refused (${r.status}); nothing changed.`);   // W1013 - a field check by its field
  } catch { return `Refused (${r.status}); nothing changed.`; }
}

interface Composition {
  id: string; name: string; usage_area: string;
  resources: { id: string; name: string; resource_class: string }[];
  reusable: boolean; rerunnable: boolean; created_at: string;
  // W273/W284 — living-design lifecycle + the params still unset (for per-run entry)
  version?: number;
  model?: { unset_params?: Record<string, string[]> };
  // W917 (FU-609) — the declared expiry, the lifecycle derived from it, and the composition's own history of it
  expires_at?: string;
  lifecycle?: CompositionLifecycle;
  lifecycle_events?: { event: string; at?: string; by?: string; expires_at?: string | null;
                       previous_expiry?: string | null; recorded_at?: string; recorded_by?: string }[];
}
// W274/W284 — a persisted composition run (GET /resources/compositions/runs)
interface HistoryRun {
  run_id: string; composition_id: string; name: string; version?: number; objective: string;
  qms_gate_passed?: boolean | null; any_external?: boolean; needs_unmet_at_run?: string[];
  specification?: { specification_id?: string; specification_digest?: string } | null; refused?: boolean; refused_reason?: string;   // W766 (FU-904)
  // W491 (refutation) — this declared `ran`, which the API stopped sending, and omitted `outcome`,
  // which it now does: every past run rendered one identical aura chip, so a status read, a facility
  // run and an attempt that raised looked the same on the only surface that reads the persisted record.
  real_resources?: { resource: string; endpoint?: string; kind?: string;
                     outcome?: string; outcome_phrase?: string; error?: string | null;
                     encoded?: boolean | null; served_by?: string | null; is_external?: boolean;
                     // P3.31 (round 9) - a stand-in's row names what it stood in for; the failed row says what was tried
                     alternative_for?: string; stand_in_label?: string;
                     alternative?: { tried: string | null; attempts: number; outcome?: string; basis: string };
                     duration_ms?: number }[];
  plan_binding?: { result?: string; advanced?: boolean; objective_id?: string } | null;
  created_at: string;
}
interface Simulation {
  name: string; usage_area: string; commit_ready: boolean | null; saved: boolean; note?: string; needs_with_this_configuration?: { unmet: { resource: string; basis?: string }[]; basis?: string };
  model: {
    pipeline: string[]; combined_capabilities: string[]; resource_classes: Record<string, number>;
    biomimetic_resources: number; shared_usage_areas: string[]; usage_area_supported_by_all: boolean;
    incompatibilities: { id: string; name: string; reason: string }[];
    unset_params: Record<string, string[]>;
    // W641 (FU-670, FU-674) — selected resources whose engine the fabric will NOT run, with the server's reason
    engines_not_run_by_fabric?: { id: string; name: string; state: string; reason: string }[];
    engines_not_run_basis?: string;
    // §7→§8 — the living organism's state beside this configuration (read-only, pre-commit). W1209 (FU-1842): a
    // composition's stages run one at a time (stage_concurrency 1), and cascade is the org cascade's grant, present
    // only when the composition holds it.
    organism_capacity?: {
      projected_posture?: string; stage_concurrency?: number; stage_concurrency_basis?: string;
      cascade?: { requested_parallel: number; demand_nodes: number; granted_parallel: number; held_by_work_budget: boolean; basis: string } | null;
      work_budget?: { holds?: boolean; basis?: string } | null;
      organism?: { mode?: string; circadian?: string; energy_ratio?: number | null; energy_acts?: boolean; energy_scope_said?: string | null };
    } | null;
  };
  simulation: {
    quality?: { qms_gate_passed?: boolean | null; qms_basis?: string; delivery_coverage?: number; bar?: string[]; document_controlled?: boolean;
      compliance?: { overall?: string; compliant?: boolean; verdicts?: { framework: string; status: string }[] } };
    biomimetic?: { immune?: { health?: number }; circadian?: string };
  };
}
interface CompositionRun {
  composition_id: string; name: string; objective: string; posture: string;
  trace: { step: number; role: string; served_by: string; output: string }[];
  final: string; any_external: boolean;
  // W273/W274/W284 — run-time honesty + plan binding surfaced to the Owner
  run_id?: string; commit_ready?: boolean; usage_area_supported?: boolean;
  stand_ins?: { for: string; resource: string; outcome?: string; label?: string }[]; stand_ins_basis?: string;
  quality_warning?: string | null; run_params_applied?: string[]; needs_at_run?: { unmet: { resource: string; basis?: string }[]; basis?: string };
  plan_binding?: { result?: string; advanced?: boolean; objective_id?: string; status?: string } | null;
  quality_assurance?: { quality?: { qms_gate_passed?: boolean; document_controlled?: boolean;
    compliance?: { overall?: string; compliant?: boolean; verdicts?: { framework: string; status: string }[] } } };
  // §7→§5→§6→§8 — when the config includes the org resource, the real Chief→Build-to-Order cascade also runs.
  org_cascade?: {
    ran?: string; csuite_engaged?: string[]; appraisals?: string[];
    // W495 (FU-123, S4.8) - whose design the roster is. The page asserted "(your design)" for every
    // run, including the runs where nothing was configured and the cascade used its own default
    // roster - which is exactly what the registry's example placeholder produced.
    csuite_designed_by?: string; coe_designed_by?: string;
    // W491 (refutation) — `management_systems` was the cascade dict's KEY list, so this round's rename
    // made the page print a chip reading "operated_basis" (a prose sentence) as a management system.
    management_systems_operated?: string[]; management_systems_catalogue?: string[];
    homeostasis?: { posture?: string }; governance?: string; ueg_hash?: string;
  } | null;
  // §7 deep integration — resources with a real endpoint also execute their genuine engine logic.
  real_resource_runs?: {
    resource: string; output?: string; error?: string;
    // W491 (FU-159) — `ran` was an endpoint label, not evidence a facility ran: eight of these handlers
    // only read state that was already there. The choke point now stamps what actually happened.
    kind?: 'status_read' | 'query' | 'blueprint' | 'facility_run'; kind_phrase?: string;
    // P3.31 (round 9) - a stand-in's row names what it stood in for; the failed row says what was tried
    alternative_for?: string; stand_in_label?: string;
    alternative?: { tried: string | null; attempts: number; outcome?: string; basis: string };
    endpoint?: string; invocation?: string; side_effect?: string;
    // W491 (refutation) — `kind` is what the resource IS; `outcome` is what happened on THIS run
    outcome?: 'produced' | 'read' | 'assessed' | 'specified' | 'narrated' | 'raised' | 'no_calls_ran' | 'refused' | 'withheld' | 'not_composed';   // W656: + narrated; W1730: + not_composed
    outcome_phrase?: string;
    // W1730 (FU-1826) - a form row's tier of review, the floor's note and the sentence naming what the row leaves out
    review?: { tier?: string; label?: string; basis?: string; known?: boolean } | null;
    floor_note?: string | null; provenance_left_out?: string;
    // W672 (ledger v16 R4.3) - the genome engine's own statement of whether it encoded anything
    encoded?: boolean | null; fitness_provenance?: string; encoding_note?: string;
    // W494 (FU-109) — three-state: the floor does not judge viability, so `null` means NOT ASSESSED.
    // `typeof === 'boolean'` used to hide that case entirely, which reads as "no verdict was wanted"
    // rather than "nothing assessed this".
    viable?: boolean | null; viable_basis?: string;
    passages?: number; cognitive_primed?: boolean; engines_used?: string[];
    scenarios_run?: number; generations_run?: number; winner?: string;
    // W495 (FU-127, S8.0) — the composite Reactor's fitness figures were invented on every floor-served
    // run. It now scores nothing it did not score, and these say so on the card.
    variants_scored?: number; evolution_scored?: boolean; studio_basis?: string;
    served_by?: string; is_external?: boolean; stages_run?: number;   // §6 — owned-resource provenance
    // W479 (FU-121 refutation) — the intelligence engines report their calls: a run whose every call failed is
    // not 'ran', and the stage count they send is `stages`
    stages?: number; calls?: number; failed_calls?: number; floor_calls?: number; prime_failed?: boolean; status?: string;
    served_by_map?: Record<string, number>;   // (refutation 2) per-server counts: a mostly-floor run is not a model run
  }[];
}

const CLASS_ICON: Record<string, React.ComponentType<any>> = {
  process_intelligence: Cpu, digital_resource: FlaskConical,
  organism_system: Dna, enterprise_org: Factory,
};
const CLASS_LABEL: Record<string, string> = {
  process_intelligence: 'Process Intelligence', digital_resource: 'Digital Resource',
  organism_system: 'Organism System', enterprise_org: 'Enterprise / Org',
};

// Surfaced resources that can be RUN inline from the fabric (on Workstation's OWN in-house engines).
// Each maps to a <DomainTool> config. Resources needing richer inputs (e.g. truth_consensus' list of
// claim objects) are intentionally absent until DomainTool can express them.
const RUN_CONFIGS: Record<string, React.ComponentProps<typeof DomainTool>> = {
  mega_project: {
    title: 'Mega-Project Synthesis',
    description: <>Synthesise a mega-project concept into a structured deliverable — in-house, with no fabricated figures.</>,
    endpoint: '/api/v1/mega-project/synthesise',
    resultKey: 'deliverable',
    submitLabel: 'Synthesise',
    fields: [
      { name: 'concept', label: 'Concept', type: 'textarea', placeholder: 'e.g. a carbon-negative shipping network' },
      { name: 'domain', label: 'Domain', type: 'text', default: 'enterprise' },
    ],
  },
  resource_optimizer: {
    title: 'Resource Allocation',
    description: <>Verify → schedule → assemble → allocate a resource request. Capacity is a single-node simulated baseline.</>,
    endpoint: '/api/v1/optimizer/allocate',
    resultKey: '_full',   // no such key → DomainTool shows the full JSON allocation result
    submitLabel: 'Allocate',
    fields: [
      { name: 'domain', label: 'Domain', type: 'text', default: 'science' },
      { name: 'requirements', label: 'Requirements (key: value per line)', type: 'keyvalue', default: 'CPU: 4\nRAM: 1024' },
      { name: 'tier', label: 'Tier', type: 'text', default: 'standard' },
    ],
  },
  experimentation: {
    title: 'Reactor · Experimentation (what-if)',
    // W497 (FU-219, class C1) — "ranked, QMS-gated" asserted two things the run did not do on the
    // floor: the Ranking section came back as a generic scaffold, and the QMS gate returned
    // not-assessable. The gate's real verdict is now shown as a chip (W495), and the ranking is
    // reported by the response rather than promised by this description.
    description: <>Project and compare the outcomes of what-if scenarios against a subject, on the owned
      fabric. The run reports whether the comparison actually ranked them, and carries the QMS gate's
      verdict — including when the gate could not assess it.</>,
    endpoint: '/api/v1/reactor/experiment',
    resultKey: 'comparison',
    submitLabel: 'Run experiment',
    fields: [
      { name: 'subject', label: 'Subject', type: 'textarea', placeholder: 'e.g. our halal meal-service pricing model' },
      { name: 'scenarios', label: 'What-if scenarios (one per line)', type: 'list', default: 'What if we cut price 20%?\nWhat if we add a subscription tier?\nWhat if we expand to a second city?' },
      { name: 'domain', label: 'Domain', type: 'text', default: 'enterprise' },
    ],
  },
  truth_consensus: {
    title: 'Truth Consensus',
    description: <>Reputation-weighted consensus over a set of claims — accepts a claim when its weighted confidence clears the threshold.</>,
    endpoint: '/api/v1/collective/consensus',
    resultKey: '_full',   // no such key → DomainTool shows the full JSON consensus result
    submitLabel: 'Reach consensus',
    fields: [
      { name: 'claims', label: 'Claims (claim | confidence | reputation, one per line)', type: 'claims', default: 'halal supply is verified | 0.95 | 2\nprice is optimal | 0.4 | 1' },
      { name: 'threshold', label: 'Threshold', type: 'text', default: '0.85' },
    ],
  },
};

// ── Component ─────────────────────────────────────────────────────────────────

export const ResourceFabric: React.FC = () => {
  const { failures: readFailures, note: noteRead, clear: clearRead } = useReadFailures();   // W929 - a read that fails is said
  const navigate = useNavigate();
  const [resources, setResources] = useState<Resource[]>([]);
  const [askingRetire, setAskingRetire] = useState<{ id: string; name: string } | null>(null);   // W1797 (G14)
  const [usageAreas, setUsageAreas] = useState<string[]>([]);
  const [classes, setClasses] = useState<Record<string, number>>({});
  const [filterArea, setFilterArea] = useState<string>('');
  const [filterClass, setFilterClass] = useState<string>('');
  const [selected, setSelected] = useState<string[]>([]);
  const [name, setName] = useState('');
  const [actErr, setActErr] = useState('');   // W344 — actions never fail silently
  // W917 (FU-609) — an optional expiry for a new composition, and a renewal per saved one (local time, sent as UTC)
  const [expiresAt, setExpiresAt] = useState('');
  const [renewAt, setRenewAt] = useState<Record<string, string>>({});
  const [usageArea, setUsageArea] = useState('synthesis');
  const [composing, setComposing] = useState(false);
  const [compositions, setCompositions] = useState<Composition[]>([]);
  const [runningId, setRunningId] = useState<string | null>(null);
  const [sim, setSim] = useState<Simulation | null>(null);   // §7 — the pre-commit model (a static reading; nothing is run)
  const [simulating, setSimulating] = useState(false);
  // §7 — user design control over each resource's reconfigurable parameters: {resourceId: {param: value}}
  const [paramConfig, setParamConfig] = useState<Record<string, Record<string, string>>>({});
  // §7↔§6↔§5 — run a saved composition on the native swarm
  const [runCompId, setRunCompId] = useState<string | null>(null);
  const [runObjective, setRunObjective] = useState('');
  const [runResult, setRunResult] = useState<CompositionRun | null>(null);
  const [runningComp, setRunningComp] = useState(false);
  // W284 — per-RUN params (previously shown as "Params to set on run" but silently dropped),
  // living-design lifecycle (save-to-design PUT / DELETE), and the persisted runs history.
  const [runParams, setRunParams] = useState<Record<string, Record<string, string>>>({});
  const [savingParams, setSavingParams] = useState(false);
  const [histOpen, setHistOpen] = useState(false);
  const [histRuns, setHistRuns] = useState<HistoryRun[]>([]);
  // W577 (FU-298) — the route reports whether the run store could be read whole, and this page
  // discarded it along with every other key. An unreadable history rendered as "No persisted runs
  // yet — run a composition below", which tells the reader to re-run work that may already exist.
  const [histBasis, setHistBasis] = useState<{ incomplete?: boolean; basis?: string } | null>(null);

  const load = () => {
    const qs = new URLSearchParams();
    if (filterClass) qs.set('resource_class', filterClass);
    if (filterArea) qs.set('usable_in', filterArea);
    apiJson(`/api/v1/resources?${qs.toString()}`).then(d => {
      setResources(d.resources ?? []);
      setUsageAreas(d.usage_areas ?? []);
      setClasses(d.classes ?? {});
      clearRead('the resources');
    }).catch(noteRead('the resources'));
  };
  const loadCompositions = () =>
    apiJson('/api/v1/resources/compositions')
      .then(d => { clearRead('the saved compositions'); setCompositions(d.compositions ?? []); }).catch(noteRead('the saved compositions'));

  useEffect(() => { load(); }, [filterArea, filterClass]);
  useEffect(() => { loadCompositions(); }, []);

  const toggle = (id: string) =>
    setSelected(s => { setSim(null); return s.includes(id) ? s.filter(x => x !== id) : [...s, id]; });

  // set a reconfigurable parameter value for a resource (user design control); invalidates the preview
  const setParam = (rid: string, key: string, val: string) => {
    setSim(null);
    setParamConfig(pc => ({ ...pc, [rid]: { ...(pc[rid] || {}), [key]: val } }));
  };
  // only send params the user actually set (non-empty) so `unset_params` stays honest
  const buildConfig = (): Record<string, Record<string, string>> => {
    const out: Record<string, Record<string, string>> = {};
    selected.forEach(rid => {
      const entries = Object.entries(paramConfig[rid] || {}).filter(([, v]) => String(v).trim() !== '');
      if (entries.length) out[rid] = Object.fromEntries(entries);
    });
    return out;
  };

  // §7 — model & SIMULATE the configuration before commit (gated by the living QMS)
  const simulate = async () => {
    if (selected.length === 0) return;
    setSimulating(true); setSim(null);
    try {
      const r = await fetch('/api/v1/resources/compose/simulate', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ name: name || '(unnamed)', resource_ids: selected, usage_area: usageArea, config: buildConfig() }),
      });
      //  W1029 - a refused simulation is said in the API's own words: its {detail} was taken as the simulation, which
      //  has no model, so nothing was shown and nothing was said
      if (r.ok) { setSim(await r.json()); setActErr(''); } else setActErr(await refusalOf(r));
    } catch { setActErr('Action failed — backend unreachable; nothing changed.'); }   // W344
    setSimulating(false);
  };

  // W284 — only params the user actually typed reach the request (empty strings dropped)
  const cleanRunParams = () => {
    const out: Record<string, Record<string, string>> = {};
    for (const [rid, ps] of Object.entries(runParams)) {
      const kept = Object.fromEntries(Object.entries(ps).filter(([, v]) => v.trim() !== ''));
      if (Object.keys(kept).length) out[rid] = kept;
    }
    return Object.keys(out).length ? out : undefined;
  };

  // §7↔§6↔§5 — run a saved configuration end-to-end on Workstation's OWN native swarm.
  // W284 FIX: the per-run params the UI collects are now genuinely SENT (they were dropped).
  const runComposition = async (cid: string) => {
    setRunningComp(true); setRunResult(null);
    try {
      const r = await fetch(`/api/v1/resources/compositions/${cid}/run`, {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ objective: runObjective || undefined, params: cleanRunParams() }),
      });
      if (!r.ok) { setActErr(await refusalOf(r)); setRunningComp(false); return; }   // W917 - e.g. expired (409)
      setRunResult(await r.json());
    } catch { setActErr('Action failed — backend unreachable; nothing changed.'); }   // W344
    setRunningComp(false);
  };

  // W273/W284 — the saved design is LIVING: persist the entered params onto it (re-simulated,
  // version bumps server-side), or retire it entirely.
  const saveParamsToDesign = async (cid: string) => {
    const cfg = cleanRunParams();
    if (!cfg) return;
    setSavingParams(true);
    try {
      const r = await fetch(`/api/v1/resources/compositions/${cid}`, {
        method: 'PUT', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ config: cfg }),
      });
      //  W1029 - a refused save is said, and the designs are not read again as if it were saved: the answer was
      //  never read
      if (!r.ok) setActErr(await refusalOf(r));
      else { setActErr(''); loadCompositions(); }
    } catch { setActErr('Action failed — backend unreachable; nothing changed.'); }   // W344
    setSavingParams(false);
  };

  // W917 (FU-609) — renew a composition's expiry with a later time, or clear it so it does not expire. A refusal
  // (an expiry that has passed, one that cannot be read) is shown in the API's own words and nothing is cleared.
  const changeExpiry = async (cid: string, clear: boolean) => {
    const when = renewAt[cid];
    if (!clear && !when) return;
    try {
      const r = await fetch(`/api/v1/resources/compositions/${cid}`, {
        method: 'PUT', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(clear ? { clear_expiry: true } : { expires_at: new Date(when).toISOString() }),
      });
      if (!r.ok) { setActErr(await refusalOf(r)); return; }
      setActErr('');
      setRenewAt(p => ({ ...p, [cid]: '' }));
      loadCompositions();
    } catch { setActErr('Action failed — backend unreachable; nothing changed.'); }   // W344
  };

  //  W1797 (G14; P5.14 clause 6): retiring a design cannot be undone, so the page asks through AskPerson and the
  //  route is sent the design's name typed back (`confirm`), as the route asks for it
  const deleteComposition = async (cid: string, name: string) => {
    setAskingRetire(null);
    try {
      const r = await fetch(`/api/v1/resources/compositions/${cid}?confirm=${encodeURIComponent(name)}`, { method: 'DELETE' });
      //  W1029 - a refused retirement is said, and the design stays chosen: the answer was never read, so a refusal
      //  read as retired
      if (!r.ok) { setActErr(await refusalOf(r)); return; }
      setActErr('');
      if (runCompId === cid) setRunCompId(null);
      loadCompositions();
    } catch { setActErr('Action failed — backend unreachable; nothing changed.'); }   // W344
  };

  const loadRunsHistory = () =>
    apiJson('/api/v1/resources/compositions/runs?limit=10')
      .then(d => {
        setHistRuns(d.runs ?? []);
        setHistBasis({ incomplete: !!d.listing_is_incomplete, basis: d.listing_basis });
        clearRead('the run history');
      }).catch(noteRead('the run history'));

  const compose = async () => {
    if (!name.trim() || selected.length === 0) return;
    setComposing(true);
    try {
      const r = await fetch('/api/v1/resources/compose', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ name, resource_ids: selected, usage_area: usageArea, config: buildConfig(),
                               //  W917 (FU-609) - an optional expiry: the local time chosen, sent as UTC
                               expires_at: expiresAt ? new Date(expiresAt).toISOString() : undefined }),
      });
      if (!r.ok) { setActErr(await refusalOf(r)); setComposing(false); return; }   // W917 - said; the form is kept
      setActErr('');
      setName(''); setSelected([]); setSim(null); setParamConfig({}); setExpiresAt('');
      loadCompositions();
    } catch { setActErr('Action failed — backend unreachable; nothing changed.'); }   // W344
    setComposing(false);
  };

  return (
    <div className="space-y-10 pb-24">
      <ReadFailures failures={readFailures} />
      {actErr && <p className="text-vital text-xs font-bold">{actErr}</p>}
      <header>
        <p className="text-[10px] font-black uppercase tracking-[0.3em] text-highlight mb-2">IDBO · Resource Fabric</p>
        <h1 className="text-4xl @[640px]:text-5xl font-black tracking-tight text-white uppercase italic">Resource Fabric</h1>
        <p className="text-slate-500 font-bold mt-2 max-w-2xl leading-relaxed">
          Every resource of the organism — process-intelligence engines, reactors, factories, incubators,
          labs, twins, organism systems, and the enterprise org — in one place to
          <span className="text-highlight"> select, reconfigure, combine, and model before commit</span> across
          Synthesis, Design, Development, Delivery, Build-to-Order, and the Forge.
        </p>
      </header>

      {/* W640 (P3.31) — what the fabric can run now, and a proposal for an objective (saves and runs nothing) */}
      <InstrumentCellPanel />
      <LabComparePanel />

      {/* Process-intelligence studios — every engine, one click from the hub (keeps the nav lean) */}
      <div>
        <div className="flex items-center gap-3 mb-3">
          <Cpu size={16} className="text-highlight" />
          <h3 className="text-[10px] font-black uppercase tracking-[0.25em] text-slate-400">Process-Intelligence Studios</h3>
          <span className="text-[9px] font-mono text-slate-600">{STUDIOS.length} engines</span>
        </div>
        <div className="grid grid-cols-2 @[560px]:grid-cols-3 @[900px]:grid-cols-4 gap-3">
          {STUDIOS.map(s => (
            <button key={s.route} type="button" onClick={() => navigate(s.route)}
              className="group text-left p-4 rounded-2xl bg-slate-900 border border-slate-800 hover:border-highlight/50 transition-all">
              <div className="flex items-center justify-between mb-2">
                <div className="w-8 h-8 rounded-xl bg-highlight/10 flex items-center justify-center"><s.icon size={14} className="text-highlight" /></div>
                <ArrowRight size={13} className="text-slate-600 group-hover:text-highlight transition-colors" />
              </div>
              <p className="font-black text-white text-xs">{s.name}</p>
              <p className="text-[10px] text-slate-500 leading-snug mt-0.5">{s.desc}</p>
            </button>
          ))}
        </div>
      </div>

      {/* Filters */}
      <Card className="p-6 space-y-4">
        <div>
          <p className="text-[9px] font-black uppercase tracking-[0.25em] text-slate-400 mb-2">Usage Area</p>
          <div className="flex flex-wrap gap-2">
            <FilterChip active={filterArea === ''} onClick={() => setFilterArea('')} label="All" />
            {usageAreas.map(a => <FilterChip key={a} active={filterArea === a} onClick={() => setFilterArea(a)} label={a.replace(/_/g, ' ')} />)}
          </div>
        </div>
        <div>
          <p className="text-[9px] font-black uppercase tracking-[0.25em] text-slate-400 mb-2">Class</p>
          <div className="flex flex-wrap gap-2">
            <FilterChip active={filterClass === ''} onClick={() => setFilterClass('')} label="All" />
            {Object.keys(classes).map(k => <FilterChip key={k} active={filterClass === k} onClick={() => setFilterClass(k)} label={`${CLASS_LABEL[k] ?? k} (${classes[k]})`} />)}
          </div>
        </div>
      </Card>

      {/* Resource grid */}
      <div className="grid grid-cols-1 @[560px]:grid-cols-2 @[900px]:grid-cols-3 gap-4">
        {resources.map(r => {
          const Icon = CLASS_ICON[r.resource_class] ?? Boxes;
          const sel = selected.includes(r.id);
          const runnable = !!RUN_CONFIGS[r.id];
          return (
            <div key={r.id} className="relative">
              {/* W810 (FU-900) - a spawner establishes an entity, and a composition cannot hold one */}
              <button type="button" onClick={() => { if (r.type !== 'spawner') toggle(r.id); }} disabled={r.type === 'spawner'}
                className={`w-full h-full text-left p-5 rounded-2xl border transition-all ${sel ? 'bg-highlight/10 border-highlight/50' : 'bg-slate-900 border-slate-800 hover:border-slate-700'}`}>
                <div className="flex items-start justify-between mb-2">
                  <div className="w-9 h-9 rounded-xl bg-highlight/10 flex items-center justify-center"><Icon size={15} className="text-highlight" /></div>
                  <div className={`w-5 h-5 rounded-md border flex items-center justify-center ${sel ? 'bg-highlight border-highlight' : 'border-slate-700'}`}>
                    {sel && <Check size={12} className="text-sovereign" />}
                  </div>
                </div>
                <p className="font-black text-white text-sm">{r.name}</p>
                <p className="text-[9px] font-black uppercase tracking-wider text-slate-500 mt-0.5">{CLASS_LABEL[r.resource_class] ?? r.resource_class} · {r.type}</p>
                <p className="text-[11px] text-slate-500 leading-relaxed mt-2">{r.description}</p>
                <div className="flex flex-wrap gap-1 mt-3">
                  {r.biomimetic && <Tag tone="aura">biomimetic</Tag>}
                  {r.reusable && <Tag>reusable</Tag>}
                  {r.rerunnable && <Tag>rerunnable</Tag>}
                  {r.fabric_runs_engine === false && (
                    <span data-testid="resource-not-run" title={r.fabric_runs_basis}
                      className="text-[8px] font-black uppercase px-1.5 py-0.5 rounded bg-amber-500/15 text-amber-300">
                      {r.fabric_handler_kind === 'narrative' ? 'narrative only — no engine run'
                        : r.fabric_handler_kind === 'status_read' ? 'reads state — no engine run'
                        : r.fabric_handler_kind === 'query' ? 'queries records — no engine run'
                        : r.fabric_handler_kind === 'blueprint' ? 'blueprint only — nothing provisioned'
                        : 'prompt stage only — engine not run'}
                    </span>
                  )}
                  {r.runs_instead && (
                    <span data-testid="resource-runs-instead" title={r.runs_instead_basis}
                      className="text-[8px] font-mono px-1.5 py-0.5 rounded bg-slate-800 text-slate-300">
                      runs {r.runs_instead}, not {r.endpoint}
                    </span>
                  )}
                  {r.type === 'spawner' && (
                    <span data-testid="resource-spawner" className="text-[8px] font-black uppercase px-1.5 py-0.5 rounded bg-slate-800 text-slate-300">
                      establishes an entity — use Genesis, not a composition
                    </span>
                  )}
                  {r.fabric_runs_engine === null && (
                    <span data-testid="resource-run-unchecked" title={r.fabric_runs_basis}
                      className="text-[8px] font-black uppercase px-1.5 py-0.5 rounded bg-slate-800 text-slate-400">
                      engine run not checked
                    </span>
                  )}
                </div>
                <p className="text-[8px] font-mono text-slate-600 mt-2 mb-6">{r.usable_in.join(' · ')}</p>
              </button>
              {runnable && (
                <button type="button" onClick={() => setRunningId(r.id)}
                  className="absolute bottom-3 right-3 px-2.5 py-1 rounded-lg bg-aura/20 text-aura text-[9px] font-black uppercase tracking-widest flex items-center gap-1 hover:bg-aura/30 transition-all">
                  <Play size={10} /> Run
                </button>
              )}
            </div>
          );
        })}
      </div>

      {/* Inline run panel — run a surfaced resource on Workstation's OWN in-house engines */}
      {runningId && RUN_CONFIGS[runningId] && (
        <Card className="p-6 border-aura/30 bg-aura/5">
          <div className="flex items-center justify-between mb-5">
            <h3 className="font-black text-aura uppercase tracking-widest text-sm flex items-center gap-2">
              <Play size={14} /> Run · {resources.find(r => r.id === runningId)?.name ?? runningId}
            </h3>
            <button type="button" onClick={() => setRunningId(null)} className="text-slate-500 hover:text-white"><X size={16} /></button>
          </div>
          <DomainTool {...RUN_CONFIGS[runningId]} claimable={false} />
        </Card>
      )}

      {/* Compose tray */}
      <Card className="p-6 border-highlight/30 bg-highlight/5 sticky bottom-4">
        <div className="flex items-center gap-3 mb-4">
          <Layers size={16} className="text-highlight" />
          <h3 className="font-black text-highlight uppercase tracking-widest text-sm">Compose Combination</h3>
          <span className="text-[10px] font-mono text-slate-500 ml-auto">{selected.length} selected</span>
        </div>
        <div className="flex flex-wrap items-center gap-3">
          <input value={name} onChange={e => setName(e.target.value)} placeholder="Composition name…"
            className="flex-1 min-w-[200px] bg-slate-900 border border-slate-800 rounded-xl p-3 text-sm text-white placeholder:text-slate-600 focus:outline-none focus:border-highlight/50" />
          <select value={usageArea} onChange={e => { setUsageArea(e.target.value); setSim(null); }}
            className="bg-slate-900 border border-slate-800 rounded-xl p-3 text-sm text-white focus:outline-none focus:border-highlight/50">
            {usageAreas.map(a => <option key={a} value={a}>{a.replace(/_/g, ' ')}</option>)}
          </select>
          {/* W917 (FU-609) - an optional expiry: past it a run is refused, and the beat records when it expired */}
          <label className="flex items-center gap-2 text-[10px] font-black uppercase text-slate-500">
            Expires (optional)
            <input type="datetime-local" data-testid="compose-expires-at" value={expiresAt}
              onChange={e => setExpiresAt(e.target.value)}
              className="bg-slate-900 border border-slate-800 rounded-xl p-2 text-xs text-white focus:outline-none focus:border-highlight/50" />
          </label>
          <Button onClick={simulate} disabled={simulating || selected.length === 0} className="flex items-center gap-2 bg-slate-800 text-highlight">
            {simulating ? <Loader2 size={16} className="animate-spin" /> : <FlaskConical size={16} />}
            Model before commit
          </Button>
          <Button onClick={compose} disabled={composing || !name.trim() || selected.length === 0} className="flex items-center gap-2 bg-highlight text-sovereign">
            {composing ? <Loader2 size={16} className="animate-spin" /> : <Sparkles size={16} />}
            Compose
          </Button>
        </div>

        {/* §7 — user design control: reconfigure each selected resource's parameters before commit */}
        {selected.length > 0 && (
          <details className="mt-4 bg-slate-950/60 rounded-2xl border border-slate-800">
            <summary className="cursor-pointer px-4 py-2 text-[9px] font-black uppercase tracking-widest text-slate-400">
              Configure parameters ({selected.length} selected) — user design control
            </summary>
            <div className="px-4 pb-4 space-y-3">
              {selected.map(id => {
                const r = resources.find(x => x.id === id);
                if (!r) return null;
                const params = Object.entries(r.reconfigurable_params || {});
                return (
                  <div key={id} className="border-t border-slate-800/60 pt-2 first:border-t-0">
                    <p className="text-[10px] font-black text-white mb-1.5">{r.name}</p>
                    {params.length === 0 ? (
                      <p className="text-[9px] text-slate-600 italic">No reconfigurable parameters.</p>
                    ) : (
                      <div className="flex flex-wrap gap-2">
                        {params.map(([key, type]) => (
                          <input key={key} value={(paramConfig[id] || {})[key] ?? ''}
                            onChange={e => setParam(id, key, e.target.value)}
                            placeholder={`${key} (${type})`}
                            className="text-[10px] bg-slate-900 border border-slate-800 rounded-lg px-2 py-1 text-white placeholder:text-slate-600 min-w-[150px] focus:outline-none focus:border-highlight/50" />
                        ))}
                      </div>
                    )}
                  </div>
                );
              })}
              <p className="text-[8px] text-slate-600 italic">Set values, then Model before commit — the model shows which parameters remain unset.</p>
            </div>
          </details>
        )}

        {/* §7 — the platform models + simulates the configuration BEFORE commit (gated by the living QMS) */}
        {sim && sim.model && (
          <div className="mt-4 p-4 rounded-2xl bg-slate-950 border border-slate-800 space-y-3">
            <div className="flex flex-wrap items-center gap-2">
              <span className="text-[9px] font-black uppercase tracking-widest text-highlight" title="A static reading of the selection. No resource was run or dry-run.">Modelled before commit — nothing was run</span>
              <span className={`text-[8px] font-black uppercase px-1.5 py-0.5 rounded ${sim.commit_ready === null ? 'bg-slate-800 text-slate-400' : sim.commit_ready ? 'bg-emerald-500/15 text-emerald-400' : 'bg-vital/15 text-vital'}`} title={sim.commit_ready === null ? 'the gate could not assess this simulation — commit at your judgement' : undefined}>
                {sim.commit_ready === null ? 'gate could not assess — commit at your judgement' : sim.commit_ready ? 'commit-ready' : 'not commit-ready'}
              </span>
              {(sim.needs_with_this_configuration?.unmet ?? []).length > 0 && (
                <span data-testid="fabric-sim-needs-unmet" className="text-[8px] font-black uppercase px-1.5 py-0.5 rounded bg-vital/15 text-vital" title={sim.needs_with_this_configuration!.basis}>
                  needs unmet with this configuration: {sim.needs_with_this_configuration!.unmet.map(u => `${u.resource} (${u.basis})`).join(' · ')}
                </span>
              )}
              {(() => { const c = qmsChip(sim.simulation?.quality, 'QMS gate:'); return c && (
                <span className={`text-[8px] font-black uppercase px-1.5 py-0.5 rounded ${c.cls}`}
                  title={`${c.title}\n§10 quality bar: ${(sim.simulation?.quality?.bar || []).join(' · ')}`}>
                  {c.label}
                </span>
              ); })()}
              {sim.simulation?.biomimetic?.immune && (
                <span className="text-[8px] font-black uppercase px-1.5 py-0.5 rounded bg-violet-500/15 text-violet-300">
                  organism: immune {immuneReading(sim.simulation.biomimetic.immune)} · {sim.simulation.biomimetic.circadian}
                </span>
              )}
              {sim.simulation?.quality?.compliance && (
                (() => { const _c = complianceChip(sim.simulation.quality.compliance); return (
                  <span className={`text-[8px] font-black uppercase px-1.5 py-0.5 rounded ${_c.cls}`} title={_c.title}>
                    {_c.label}
                  </span>); })()
              )}
              {sim.model.organism_capacity && (
                <span data-testid="fabric-capacity" className="text-[8px] font-black uppercase px-1.5 py-0.5 rounded bg-violet-500/15 text-violet-300"
                  /* W506 (FU-265d) — the ATP figure is simulated and this tooltip presented it as
                     capacity 'now'. The immune and circadian terms are live; that one is not. */
                  /* W1209 (FU-1842) — this drew 'admits N · over capacity' in amber, the resource count against the
                     grant for four parallel nodes. A composition's stages run one at a time and nothing caps them;
                     only the org cascade runs officer pairs at once, under its own grant. The tooltip says what
                     governs each, in the server's words. */
                  title={`§8 living-organism state now — mode ${sim.model.organism_capacity.organism?.mode}, work budget left ${sim.model.organism_capacity.organism?.energy_ratio != null ? Math.round((sim.model.organism_capacity.organism?.energy_ratio ?? 0) * 100) + '%' : 'unknown'} (${sim.model.organism_capacity.organism?.energy_acts ? "the budget is switched on: below 30%, or once it is spent, it holds this composition's org cascade to one C-Suite pair at a time, and its stages run one at a time whatever it reads" : 'the budget is switched off, so it limits nothing'}), ${sim.model.organism_capacity.organism?.circadian}. ${sim.model.organism_capacity.stage_concurrency_basis ?? ''}${sim.model.organism_capacity.cascade ? '. The org cascade: ' + sim.model.organism_capacity.cascade.basis : ''}.`}>
                  §8 capacity: {sim.model.organism_capacity.projected_posture} · stages run one at a time
                  {/* W1765 (S18.1, ruled 2026-11-22) - whose figure it is, in the server's words */}
                  {sim.model.organism_capacity.organism?.energy_scope_said && <span data-testid="fabric-energy-scope"> · work budget left: {sim.model.organism_capacity.organism.energy_scope_said}</span>}
                  {sim.model.organism_capacity.cascade && <span data-testid="fabric-cascade-grant"> · the org cascade: {sim.model.organism_capacity.cascade.granted_parallel === 1 ? 'one C-Suite pair at a time' : `up to ${sim.model.organism_capacity.cascade.granted_parallel} C-Suite pairs at once`}</span>}
                  {/* W756 (FU-1114) — while the work budget holds, its reason; W1209 — the platform's, and it limits only the org cascade */}
                  {sim.model.organism_capacity.work_budget?.holds && <span data-testid="fabric-work-budget-reason"> · the platform's work budget; in this composition it holds only the org cascade: {sim.model.organism_capacity.work_budget.basis}</span>}
                </span>
              )}
              {/* P3.30 r6 (ledger v16 R4.15) - the tooltip above says the energy figure is simulated; this says it
                  in text, and only while the server reports that it cannot fall */}
              {/* W902 (FU-1112, S18.1) - the energy figure is the work budget's; while the budget is off, said */}
              {sim.model.organism_capacity?.organism && !sim.model.organism_capacity.organism.energy_acts && (
                <span className="text-[8px] font-bold text-amber-400/90" data-testid="fabric-budget-off">
                  the work budget is switched off, so the energy figure in this capacity limits nothing
                </span>
              )}
            </div>
            <p className="text-[10px] text-slate-400"><span className="text-slate-600 font-black uppercase">Pipeline:</span> {sim.model.pipeline.join(' → ')}</p>
            {/* W641 — a selectable resource is not necessarily one the fabric runs: the server names each that
                contributes only a prompt stage, and says so when it could not check */}
            {(sim.model.engines_not_run_by_fabric ?? []).length > 0 && (
              <div data-testid="engines-not-run" className="text-[10px] text-amber-300 space-y-0.5">
                <p className="font-black uppercase">Engine not run by the fabric:</p>
                {(sim.model.engines_not_run_by_fabric ?? []).map(e => (
                  <p key={e.id}><span className="font-bold">{e.name}</span> — {e.reason}</p>
                ))}
              </div>
            )}
            {(sim.model.engines_not_run_basis ?? '').startsWith('NOT CHECKED') && (
              <p data-testid="engines-not-run-unchecked" className="text-[10px] text-slate-400">{sim.model.engines_not_run_basis}</p>
            )}
            <p className="text-[10px] text-slate-400"><span className="text-slate-600 font-black uppercase">Combined capabilities ({sim.model.combined_capabilities.length}):</span> {sim.model.combined_capabilities.slice(0, 12).join(' · ')}{sim.model.combined_capabilities.length > 12 ? ' …' : ''}</p>
            {sim.model.incompatibilities.length > 0 && (
              <p className="text-[10px] text-vital"><span className="font-black uppercase">Incompatible with “{sim.usage_area}”:</span> {sim.model.incompatibilities.map(i => i.name).join(', ')} — change the usage area or remove these.</p>
            )}
            {Object.keys(sim.model.unset_params).length > 0 && (
              <p className="text-[9px] text-slate-500"><span className="text-slate-600 font-black uppercase">Params to set on run:</span> {Object.entries(sim.model.unset_params).map(([rid, ps]) => `${rid}: ${ps.join(', ')}`).join(' · ')}</p>
            )}
            {sim.note && <p className="text-[9px] text-slate-600 italic">{sim.note}</p>}
          </div>
        )}
      </Card>

      {/* Saved compositions */}
      {compositions.length > 0 && (
        <div className="space-y-3">
          <div className="flex items-center gap-3">
            <Recycle size={16} className="text-highlight" />
            <h3 className="text-[10px] font-black uppercase tracking-widest text-slate-400">Reusable Compositions</h3>
            {/* W274/W284 — 'rerunnable, reusable' includes the EVIDENCE of past runs */}
            <button type="button"
              onClick={() => { const o = !histOpen; setHistOpen(o); if (o) loadRunsHistory(); }}
              className="text-[9px] font-black uppercase text-slate-500 border border-slate-700 px-2 py-0.5 rounded-lg hover:text-highlight hover:border-highlight/40 transition-colors">
              {histOpen ? 'Hide run history' : 'Run history'}
            </button>
          </div>
          {histOpen && (
            <Card className="p-4 space-y-2">
              <p className="text-[9px] font-black uppercase tracking-widest text-slate-500">Persisted composition runs (newest first)</p>
              {histBasis?.incomplete && (
                <p data-testid="fabric-runs-incomplete" title={histBasis.basis}
                   className="text-[9px] font-bold px-1.5 py-0.5 rounded bg-amber-500/20 text-amber-400">
                  the run history could not be read whole — runs are missing from this list
                </p>
              )}
              {histRuns.length === 0 && (
                <p className="text-[10px] text-slate-600 italic">
                  {histBasis?.incomplete
                    ? "None could be read — this is NOT the same as none having run, so do not treat it as an empty history."
                    : "No persisted runs yet — run a composition below."}
                </p>
              )}
              {histRuns.map(h => (
                <div key={h.run_id} className="flex flex-wrap items-center gap-1.5 border-t border-slate-800 first:border-t-0 pt-1.5 first:pt-0">
                  <span className="text-[9px] font-mono text-slate-500">{h.run_id}</span>
                  <span className="text-[10px] font-black text-white">{h.name}</span>
                  {h.specification?.specification_id && <span data-testid="fabric-history-from-spec" className="text-[8px] font-black uppercase px-1.5 py-0.5 rounded bg-aura/15 text-aura" title={h.specification.specification_digest}>from kept proposal {h.specification.specification_id}</span>}
                  {h.refused && <span data-testid="fabric-history-refused" className="text-[8px] font-black uppercase px-1.5 py-0.5 rounded bg-vital/15 text-vital" title={h.refused_reason}>refused before anything ran</span>}
                  {(h.needs_unmet_at_run ?? []).length > 0 && <span data-testid="fabric-history-needs-unmet" className="text-[8px] font-black uppercase px-1.5 py-0.5 rounded bg-vital/15 text-vital">run without what it needs: {h.needs_unmet_at_run!.join(' · ')}</span>}
                  {(() => { const c = qmsChip({ qms_gate_passed: h.qms_gate_passed }); return c && (
                    <span className={`text-[8px] font-black uppercase px-1.5 py-0.5 rounded ${c.cls}`} title={c.title}>{c.label}</span>
                  ); })()}
                  {(h.real_resources ?? []).map(rr => (
                    <span key={rr.resource}
                          title={rr.outcome_phrase || rr.error || (rr.outcome ? `outcome: ${rr.outcome}` : 'what this resource did was not recorded on this run')}
                          data-testid={`history-outcome-${rr.resource}`}
                          className={`text-[8px] font-black uppercase px-1.5 py-0.5 rounded ${
                            rr.outcome === 'produced' && rr.encoded === false ? 'bg-amber-500/15 text-amber-300'
                            : rr.outcome === 'produced' ? 'bg-aura/10 text-aura'
                            : rr.outcome === 'raised' || rr.outcome === 'no_calls_ran' ? 'bg-vital/15 text-vital'
                            : rr.outcome ? 'bg-slate-800 text-slate-400'
                            : 'bg-slate-900 text-slate-500'}`}>
                      {rr.alternative_for ? `stand-in for ${rr.alternative_for} (not composed): ` : ''}
                      {rr.resource}{rr.outcome === 'refused' ? ' (refused)' : rr.outcome === 'withheld' ? ' (withheld)'
                        : rr.outcome === 'raised' || rr.outcome === 'no_calls_ran' ? ' (failed)'
                        : rr.outcome === 'read' || rr.outcome === 'assessed' ? ' (read)'
                        : rr.outcome === 'specified' ? ' (blueprint)'
                        : rr.outcome === 'narrated' ? ' (narrative, no engine)'
                        : rr.outcome === 'not_composed' ? ' (not composed, no call served it)'
                        : rr.outcome === 'produced' && rr.encoded === false ? ' (ran · defaults, not encoded)'
                        : rr.outcome ? '' : ' (?)'}
                      {rr.alternative ? (rr.alternative.tried ? ` · ${rr.alternative.tried} tried once in its place` : ' · nothing tried in its place') : ''}
                    </span>
                  ))}
                  {h.plan_binding?.result && (
                    <span className={`text-[8px] font-black uppercase px-1.5 py-0.5 rounded ${h.plan_binding.advanced ? 'bg-emerald-500/15 text-emerald-400' : 'bg-slate-800 text-slate-400'}`}>plan: {h.plan_binding.result}</span>
                  )}
                  <span className="text-[8px] text-slate-600 ml-auto">{h.created_at}</span>
                </div>
              ))}
            </Card>
          )}
          {compositions.slice().reverse().map(c => (
            <Card key={c.id} className="p-5">
              <div className="flex items-center justify-between">
                <div>
                  <p className="font-black text-white text-sm">{c.name}</p>
                  <p className="text-[9px] font-black uppercase text-slate-500 mt-0.5">{c.usage_area} · {c.resources.length} resources · {c.id}{c.version ? ` · v${c.version}` : ''}</p>
                  {/* W917 (FU-609) — the lifecycle the API derived on this read: its state (the basis on hover), its
                      expiry, the runs the history keeps, the beat's record of an expiry, and why a state is not known */}
                  {c.lifecycle && (
                    <div data-testid={`comp-lifecycle-${c.id}`} title={c.lifecycle.basis}
                      className="flex flex-wrap items-center gap-2 mt-1.5 text-[9px] font-black uppercase">
                      <span data-testid="comp-state" className={`px-2 py-0.5 rounded border ${
                        c.lifecycle.state === 'expired' ? 'text-vital border-vital/40'
                          : c.lifecycle.state === 'not known' ? 'text-amber-400 border-amber-400/40'
                            : 'text-highlight border-highlight/40'}`}>{c.lifecycle.state}</span>
                      {c.lifecycle.expires_at && (
                        <span data-testid="comp-expiry" className="text-slate-400">
                          {c.lifecycle.expired ? 'expired at' : 'expires at'} {c.lifecycle.expires_at}
                        </span>
                      )}
                      {c.lifecycle.runs_kept !== null && (
                        <span data-testid="comp-runs-kept" className="text-slate-500">
                          {c.lifecycle.runs_kept} run{c.lifecycle.runs_kept === 1 ? '' : 's'} kept
                          {c.lifecycle.last_run_at ? `, last ${c.lifecycle.last_run_at}` : ''}
                        </span>
                      )}
                      {c.lifecycle.expiry_recorded && (
                        <span data-testid="comp-expiry-recorded" className="text-slate-500 normal-case">
                          recorded by {c.lifecycle.expiry_recorded.recorded_by} at {c.lifecycle.expiry_recorded.recorded_at}
                        </span>
                      )}
                      {c.lifecycle.not_known_because && (
                        <span data-testid="comp-not-known" className="text-amber-400 normal-case">
                          {c.lifecycle.not_known_because}
                        </span>
                      )}
                    </div>
                  )}
                </div>
                <div className="flex items-center gap-2">
                  <button type="button" data-testid={`comp-run-${c.id}`}
                    disabled={c.lifecycle?.runnable === false}
                    title={c.lifecycle?.runnable === false
                      ? 'A run would be refused: renew the expiry below, or retire the design.' : undefined}
                    onClick={() => { setRunCompId(runCompId === c.id ? null : c.id); setRunResult(null); setRunParams({}); }}
                    className="flex items-center gap-1.5 text-[9px] font-black uppercase text-highlight border border-highlight/40 px-2.5 py-1 rounded-lg hover:bg-highlight/10 transition-colors">
                    <Play size={11} /> Run
                  </button>
                  {/* W273/W284 — retire a design (the lifecycle is complete: compose · reconfigure · run · retire) */}
                  <button type="button" onClick={() => setAskingRetire({ id: c.id, name: c.name || c.id })} title="Retire this design"
                    className="text-[9px] font-black uppercase text-slate-500 border border-slate-700 px-2 py-1 rounded-lg hover:text-vital hover:border-vital/40 transition-colors">
                    ✕
                  </button>
                </div>
              </div>
              {askingRetire?.id === c.id && (
                <AskPerson question={`Retire the design "${askingRetire.name}"?`} kind="confirmation"
                  options={[{ id: 'retire', label: 'Retire it', differs: 'the design is removed from the saved designs and can no longer be run', undo: 'it cannot be undone: the design would have to be composed again' },
                            { id: 'keep', label: 'Keep it', differs: 'nothing changes', undo: 'nothing to undo', recommended: true }]}
                  typeBack={{ optionId: 'retire', text: askingRetire.name, label: `Type the design's name to retire it: ${askingRetire.name}` }}
                  onChoose={id => { if (id === 'retire') void deleteComposition(askingRetire.id, askingRetire.name); else setAskingRetire(null); }} />
              )}
              <div className="flex flex-wrap gap-1.5 mt-3">
                {c.resources.map(r => <Tag key={r.id}>{r.name}</Tag>)}
              </div>
              {/* W917 (FU-609) — renew the expiry with a later time, or clear it; a refusal is shown in the API's words */}
              {c.lifecycle?.expires_at && (
                <div data-testid={`comp-renew-${c.id}`} className="flex flex-wrap items-center gap-2 mt-3">
                  <input type="datetime-local" aria-label={`New expiry for ${c.name}`} value={renewAt[c.id] ?? ''}
                    onChange={e => setRenewAt(p => ({ ...p, [c.id]: e.target.value }))}
                    className="bg-slate-900 border border-slate-800 rounded-lg px-2 py-1 text-[11px] text-white focus:outline-none focus:border-highlight/50" />
                  <button type="button" onClick={() => changeExpiry(c.id, false)} disabled={!renewAt[c.id]}
                    className="text-[9px] font-black uppercase text-highlight border border-highlight/40 px-2.5 py-1 rounded-lg disabled:opacity-40">
                    Renew
                  </button>
                  <button type="button" onClick={() => changeExpiry(c.id, true)}
                    className="text-[9px] font-black uppercase text-slate-400 border border-slate-700 px-2.5 py-1 rounded-lg">
                    Clear expiry
                  </button>
                </div>
              )}

              {/* §7↔§6↔§5 — run this configuration end-to-end on Workstation's OWN native swarm */}
              {runCompId === c.id && (
                <div className="mt-4 p-4 rounded-2xl bg-slate-950 border border-slate-800 space-y-3">
                  <p className="text-[9px] font-black uppercase tracking-widest text-highlight">Run on the native swarm (§6)</p>
                  <div className="flex flex-wrap items-center gap-2">
                    <input value={runObjective} onChange={e => setRunObjective(e.target.value)}
                      placeholder="Objective for this run (blank = default)…"
                      className="flex-1 min-w-[200px] text-[11px] bg-slate-900 border border-slate-800 rounded-lg px-3 py-2 text-white placeholder:text-slate-600 focus:outline-none focus:border-highlight/50" />
                    <Button onClick={() => runComposition(c.id)} disabled={runningComp} className="flex items-center gap-1.5 bg-highlight text-sovereign text-[11px]">
                      {runningComp ? <Loader2 size={13} className="animate-spin" /> : <Play size={13} />} Run pipeline
                    </Button>
                  </div>
                  {/* W284 FIX — the unset params are ENTERABLE and genuinely sent with the run
                      (previously the UI listed them but the request dropped them) */}
                  {c.model?.unset_params && Object.keys(c.model.unset_params).length > 0 && (
                    <div className="space-y-1.5">
                      <p className="text-[8px] font-black uppercase tracking-widest text-slate-500">Per-run parameters (blank = the design's defaults)</p>
                      {Object.entries(c.model.unset_params).map(([rid, ps]) => (
                        <div key={rid} className="flex flex-wrap items-center gap-1.5">
                          <span className="text-[9px] font-black uppercase text-slate-400 w-24 shrink-0">{rid}</span>
                          {ps.map(p => (
                            <input key={p} value={runParams[rid]?.[p] ?? ''}
                              onChange={e => setRunParams(rp => ({ ...rp, [rid]: { ...(rp[rid] ?? {}), [p]: e.target.value } }))}
                              placeholder={p}
                              className="w-28 text-[10px] bg-slate-900 border border-slate-800 rounded px-2 py-1 text-white placeholder:text-slate-600 focus:outline-none focus:border-highlight/50" />
                          ))}
                        </div>
                      ))}
                      <button type="button" onClick={() => saveParamsToDesign(c.id)} disabled={savingParams}
                        className="text-[8px] font-black uppercase text-aura border border-aura/40 px-2 py-0.5 rounded hover:bg-aura/10 transition-colors">
                        {savingParams ? 'Saving…' : 'Save params to the design (re-simulates · version bumps)'}
                      </button>
                    </div>
                  )}
                  {runResult && runResult.composition_id === c.id && (
                    <div className="space-y-2">
                      {/* W273/W284 — run-time honesty surfaced: a failed pre-run simulation warns, never silently */}
                      {runResult.quality_warning && (
                        <p className="text-[9px] text-amber-400 border border-amber-500/30 bg-amber-500/5 rounded-lg px-2.5 py-1.5">{runResult.quality_warning}</p>
                      )}
                      <div className="flex flex-wrap items-center gap-1.5">
                        {(() => { const b = provenanceMapBadge(provenanceMapFromTrace(runResult.trace), runResult.any_external); return <span className={`text-[8px] font-black uppercase px-1.5 py-0.5 rounded ${b.cls}`} title={b.title}>{b.label}</span>; })()}
                        {(runResult.run_params_applied ?? []).length > 0 && (
                          <span className="text-[8px] font-black uppercase px-1.5 py-0.5 rounded bg-aura/15 text-aura">per-run params: {runResult.run_params_applied!.join(' · ')}</span>
                        )}
                        {(runResult.needs_at_run?.unmet ?? []).length > 0 && (
                          <span data-testid="fabric-run-needs-unmet" className="text-[8px] font-black uppercase px-1.5 py-0.5 rounded bg-vital/15 text-vital" title={runResult.needs_at_run!.basis}>
                            run without what it needs: {runResult.needs_at_run!.unmet.map(u => `${u.resource} (${u.basis})`).join(' · ')}
                          </span>
                        )}
                        {runResult.plan_binding && (
                          <span className={`text-[8px] font-black uppercase px-1.5 py-0.5 rounded ${runResult.plan_binding.advanced ? 'bg-emerald-500/15 text-emerald-400' : 'bg-slate-800 text-slate-400'}`}>
                            plan: {runResult.plan_binding.result}
                          </span>
                        )}
                        {(() => { const c = qmsChip(runResult.quality_assurance?.quality, 'QMS gate:'); return c && (
                          <span className={`text-[8px] font-black uppercase px-1.5 py-0.5 rounded ${c.cls}`} title={c.title}>{c.label}</span>
                        ); })()}
                        {runResult.quality_assurance?.quality?.compliance && (
                          (() => { const _c = complianceChip(runResult.quality_assurance.quality.compliance); return (
                            <span className={`text-[8px] font-black uppercase px-1.5 py-0.5 rounded ${_c.cls}`} title={_c.title}>
                              {_c.label}
                            </span>); })()
                        )}
                      </div>
                      {/* §7→§5→§6→§8 — the real Chief→Build-to-Order cascade also ran (org resource present) */}
                      {runResult.org_cascade && (
                        <div className="border border-highlight/30 bg-highlight/5 rounded-lg p-2.5 space-y-1">
                          <p className="text-[9px] font-black uppercase tracking-widest text-highlight">§5 Living Organisation · real Chief→Build-to-Order cascade ran</p>
                          {runResult.org_cascade.csuite_engaged && (() => {
                            /* W495 (FU-123, S4.8) - "(your design)" was asserted on every run. The
                               cascade has its own default roster, and a config that set nothing (or set
                               the registry's example placeholder) produced exactly this line. */
                            const _by = runResult.org_cascade!.csuite_designed_by || '';
                            const _yours = _by.startsWith("the composition's");
                            return (
                              <p className="text-[9px] text-slate-400" data-testid="org-csuite-designed-by"
                                 title={_by || 'the response did not say whose design this roster is'}>
                                C-Suite engaged ({_by ? (_yours ? 'your design' : _by) : 'source not stated'}): <span className="text-white">{runResult.org_cascade!.csuite_engaged!.join(' · ')}</span> — each drives a CoE
                              </p>
                            );
                          })()}
                          <div className="flex flex-wrap items-center gap-1.5">
                            {(runResult.org_cascade.management_systems_operated || []).map(m => (
                              <span key={m} data-testid={`org-mgmt-operated-${m}`}
                                    title="a management system that produced a value on this cascade run"
                                    className="text-[8px] font-black uppercase px-1.5 py-0.5 rounded bg-slate-900 text-slate-400">{m}</span>
                            ))}
                            {(runResult.org_cascade.management_systems_catalogue || []).length > 0 && (
                              <span className="text-[8px] font-black uppercase px-1.5 py-0.5 rounded bg-slate-950 text-slate-600"
                                    data-testid="org-mgmt-catalogue"
                                    title={`the catalogue lists ${(runResult.org_cascade.management_systems_catalogue || []).join(', ')} — operating one is a separate fact`}>
                                {(runResult.org_cascade.management_systems_operated || []).length} of {(runResult.org_cascade.management_systems_catalogue || []).length} operated
                              </span>
                            )}
                            {runResult.org_cascade.homeostasis?.posture && (
                              <span className="text-[8px] font-black uppercase px-1.5 py-0.5 rounded bg-violet-500/15 text-violet-300">§8 {runResult.org_cascade.homeostasis.posture}</span>
                            )}
                            {runResult.org_cascade.governance && (
                              <span className="text-[8px] font-black uppercase px-1.5 py-0.5 rounded bg-slate-800 text-slate-400" title="the gate screened the cascade's intent and a fixed attestation — not the delivered output">gov (intent only): {runResult.org_cascade.governance}</span>
                            )}
                            {runResult.org_cascade.ueg_hash && (
                              <span className="text-[8px] font-black uppercase px-1.5 py-0.5 rounded bg-sky-500/15 text-sky-300" title={runResult.org_cascade.ueg_hash}>§6 provenance sealed</span>
                            )}
                          </div>
                          {runResult.org_cascade.appraisals && (
                            <p className="text-[8px] text-slate-600">arms-length appraisals: {runResult.org_cascade.appraisals.length} tiers</p>
                          )}
                        </div>
                      )}
                      {(runResult.real_resource_runs || []).length > 0 && (
                        <div className="border border-aura/30 bg-aura/5 rounded-lg p-2.5 space-y-2">
                          {/* W491 (refutation) — this said "N of M ran an engine, THE REST READ existing
                              state", so a resource whose handler raised was counted as having read
                              something, and a facility whose every call failed was counted as having run
                              (its only failure test was `!r.error`, and a failed-call run carries no
                              error key). Counted from `outcome`, which is what happened this run. */}
                          {(() => {
                            const rs = runResult.real_resource_runs || [];
                            const n = (...k: string[]) => rs.filter(r => k.includes(String(r.outcome))).length;
                            const unknown = rs.filter(r => !r.outcome).length;
                            return (
                              <p className="text-[9px] font-black uppercase tracking-widest text-aura" data-testid="real-runs-heading">
                                §7 {rs.length} composed resource(s) invoked in-process ·{' '}
                                {n('produced')} ran an engine · {n('read', 'assessed')} read existing state ·{' '}
                                {n('specified')} drafted a blueprint · {n('narrated')} wrote a narrative (no engine) ·{' '}
                                {n('raised', 'no_calls_ran')} failed · {n('refused')} refused · {n('withheld')} withheld
                                {/* W1730 (FU-1829) - a form's answer no call served is counted apart, never as an engine run */}
                                {' · '}{n('not_composed')} answered by a form's own route (nothing composed)
                                {unknown > 0 ? ` · ${unknown} not recorded` : ''}
                                {rs.filter(r => r.encoded === false).length > 0
                                  ? ` · ${rs.filter(r => r.encoded === false).length} of those that ran returned defaults (not encoded)` : ''}
                              </p>
                            );
                          })()}
                          {(runResult.real_resource_runs || []).some(r => r.alternative_for) && (
                            <p data-testid="real-runs-stand-ins" className="text-[9px] font-bold text-amber-400">
                              {(runResult.real_resource_runs || []).filter(r => r.alternative_for).length} of the rows below is a stand-in, not a resource you composed. {runResult.stand_ins_basis ?? ''}
                            </p>
                          )}
                          {(runResult.real_resource_runs || []).map((rr, i) => (
                            <div key={i} className="border-t border-aura/10 first:border-t-0 pt-1.5 first:pt-0">
                              <div className="flex flex-wrap items-center gap-1.5">
                                <span className="text-[9px] font-black uppercase text-white">{rr.resource}</span>
                                {rr.alternative_for && (
                                  <span data-testid={`run-stand-in-${rr.resource}`}
                                        className="text-[8px] font-black uppercase px-1.5 py-0.5 rounded bg-amber-500/15 text-amber-400">
                                    stand-in for {rr.alternative_for} — not composed by you
                                  </span>
                                )}
                                {rr.alternative && (
                                  <span data-testid={`run-alternative-${rr.resource}`} className="text-[8px] font-bold text-amber-400">
                                    {rr.alternative.tried
                                      ? `${rr.alternative.tried} was tried once in its place (${rr.alternative.outcome ?? 'outcome not recorded'})`
                                      : 'nothing was tried in its place'} — {rr.alternative.basis}
                                  </span>
                                )}
                                {rr.endpoint && <span className="text-[8px] font-mono text-slate-600">{rr.endpoint}</span>}
                                {rr.error
                                  ? <span className="text-[8px] font-black uppercase px-1.5 py-0.5 rounded bg-vital/15 text-vital">error</span>
                                  : (rr.calls && rr.failed_calls === rr.calls)
                                  ? <span className="text-[8px] font-black uppercase px-1.5 py-0.5 rounded bg-vital/15 text-vital">did not run</span>
                                  : rr.failed_calls
                                  ? <span className="text-[8px] font-black uppercase px-1.5 py-0.5 rounded bg-amber-500/15 text-amber-400">{rr.failed_calls} of {rr.calls} calls did not run</span>
                                  /* W491 — the chip reports the OUTCOME: a status read never earns the
                                     green "ran" chip, and neither does an attempt that raised. */
                                  : rr.outcome === 'read' || rr.outcome === 'assessed'
                                  ? <span className="text-[8px] font-black uppercase px-1.5 py-0.5 rounded bg-slate-800 text-slate-400"
                                          title={rr.outcome_phrase || rr.kind_phrase} data-testid={`run-kind-${rr.resource}`}>read only</span>
                                  : rr.outcome === 'specified'
                                  ? <span className="text-[8px] font-black uppercase px-1.5 py-0.5 rounded bg-violet-500/15 text-violet-300"
                                          title={rr.outcome_phrase} data-testid={`run-kind-${rr.resource}`}>blueprint</span>
                                  : rr.outcome === 'narrated'
                                  /* W656 (ledger v15 R4.0) - 'narrated' matched no branch and fell to the emerald "ran" */
                                  ? <span className="text-[8px] font-black uppercase px-1.5 py-0.5 rounded bg-amber-500/15 text-amber-400"
                                          title={rr.outcome_phrase} data-testid={`run-kind-${rr.resource}`}>narrative · no engine ran</span>
                                  : rr.outcome === 'refused' || rr.outcome === 'withheld'
                                  /* a form that refused, or whose answer was withheld, matched no branch and would have fallen to "ran" */
                                  ? <span className="text-[8px] font-black uppercase px-1.5 py-0.5 rounded bg-amber-500/15 text-amber-400"
                                          title={rr.outcome_phrase} data-testid={`run-kind-${rr.resource}`}>{rr.outcome === 'refused' ? 'refused · nothing produced' : 'withheld · nothing offered'}</span>
                                  : rr.outcome === 'raised' || rr.outcome === 'no_calls_ran'
                                  ? <span className="text-[8px] font-black uppercase px-1.5 py-0.5 rounded bg-vital/15 text-vital"
                                          title={rr.outcome_phrase} data-testid={`run-kind-${rr.resource}`}>did not run</span>
                                  : rr.outcome === 'not_composed'
                                  /* W1730 (FU-1829) - a form's answer no call served: its own chip, before the emerald "ran" */
                                  ? <span className="text-[8px] font-black uppercase px-1.5 py-0.5 rounded bg-slate-800 text-slate-300"
                                          title={rr.outcome_phrase} data-testid={`run-kind-${rr.resource}`}>not composed · no call served it</span>
                                  : !rr.outcome
                                  ? <span className="text-[8px] font-black uppercase px-1.5 py-0.5 rounded bg-slate-800 text-slate-400"
                                          title="what this resource did was not recorded on this run">not recorded</span>
                                  : rr.encoded === false
                                  /* W672 (ledger v16 R4.3) - an engine that ran and encoded nothing is not the green chip */
                                  ? <span className="text-[8px] font-black uppercase px-1.5 py-0.5 rounded bg-amber-500/15 text-amber-400"
                                          title={rr.encoding_note || rr.fitness_provenance || rr.outcome_phrase} data-testid={`run-kind-${rr.resource}`}>ran · returned defaults (not encoded)</span>
                                  : <span className="text-[8px] font-black uppercase px-1.5 py-0.5 rounded bg-emerald-500/15 text-emerald-400"
                                          title={rr.outcome_phrase} data-testid={`run-kind-${rr.resource}`}>ran</span>}
                                {typeof rr.viable === 'boolean' ? (
                                  <span className={`text-[8px] font-black uppercase px-1.5 py-0.5 rounded ${rr.viable ? 'bg-emerald-500/15 text-emerald-400' : 'bg-amber-500/15 text-amber-400'}`}
                                        title={rr.viable_basis} data-testid={`petri-viable-${rr.resource}`}>{rr.viable ? 'viable' : 'not viable'}{rr.passages ? ` · ${rr.passages}p` : ''}</span>
                                ) : rr.viable === null ? (
                                  /* W494 (FU-109) — the verdict used to be "the words 'not viable' are absent",
                                     which the deterministic floor never writes, so every floor-served culture
                                     came back viable. An unassessed culture says so on the card. */
                                  <span className="text-[8px] font-black uppercase px-1.5 py-0.5 rounded bg-slate-800 text-slate-400"
                                        title={rr.viable_basis} data-testid={`petri-viable-${rr.resource}`}>viability not assessed{rr.passages ? ` · ${rr.passages}p` : ''}</span>
                                ) : null}
                                {typeof rr.cognitive_primed === 'boolean' && (
                                  <span className="text-[8px] font-black uppercase px-1.5 py-0.5 rounded bg-slate-900 text-slate-400">{rr.cognitive_primed ? 'cognitive-primed' : rr.prime_failed ? 'prime did not run' : 'context-fed'}</span>
                                )}
                                {typeof rr.scenarios_run === 'number' && (
                                  <span className="text-[8px] font-black uppercase px-1.5 py-0.5 rounded bg-slate-900 text-slate-400">{rr.scenarios_run} scenarios</span>
                                )}
                                {typeof rr.generations_run === 'number' && (
                                  <span className="text-[8px] font-black uppercase px-1.5 py-0.5 rounded bg-slate-900 text-slate-400">{rr.generations_run} generations</span>
                                )}
                                {typeof rr.variants_scored === 'number' && (
                                  rr.variants_scored > 0 ? (
                                    <span className="text-[8px] font-black uppercase px-1.5 py-0.5 rounded bg-slate-900 text-slate-400"
                                          data-testid={`reactor-scored-${rr.resource}`}>{rr.variants_scored} variant(s) scored</span>
                                  ) : (
                                    <span className="text-[8px] font-black uppercase px-1.5 py-0.5 rounded bg-slate-800 text-slate-400"
                                          data-testid={`reactor-scored-${rr.resource}`}
                                          title={rr.studio_basis || 'no variant was scored, so there is no fitness chart and no winner'}>no variant scored · no chart</span>
                                  )
                                )}
                                {typeof rr.stages === 'number' && (
                                  <span className="text-[8px] font-black uppercase px-1.5 py-0.5 rounded bg-slate-900 text-slate-400">{rr.stages} stages ran</span>
                                )}
                                {typeof rr.stages_run === 'number' && (
                                  <span className="text-[8px] font-black uppercase px-1.5 py-0.5 rounded bg-slate-900 text-slate-400">{rr.stages_run} stages</span>
                                )}
                                {rr.served_by && (
                                  (() => { const b = rr.served_by_map ? provenanceMapBadge(rr.served_by_map, rr.is_external) : provenanceBadge(rr.served_by, rr.is_external); return <span className={`text-[8px] font-black uppercase px-1.5 py-0.5 rounded ${b.cls}`} title={b.title}>{b.label}</span>; })()
                                )}
                              </div>
                              {(rr.output || rr.error) && (
                                <p className="text-[10px] text-slate-400 whitespace-pre-wrap leading-relaxed max-h-24 overflow-y-auto mt-1">{rr.error || rr.output}</p>
                              )}
                              {/* W1730 (FU-1826) - under a form row's output: the answer's tier of review (its label and
                                  basis), the floor's note and what the row leaves out, each in the server's words */}
                              {rr.review && (
                                <p className="text-[9px] text-slate-400 mt-1" data-testid={`run-review-${rr.resource}`}>
                                  Tier of review: {rr.review.label ?? rr.review.tier ?? 'not stated'}{rr.review.basis ? ` — ${rr.review.basis}` : ''}
                                </p>
                              )}
                              {rr.floor_note && (
                                <p className="text-[9px] text-amber-300/80 mt-1" data-testid={`run-floor-note-${rr.resource}`}>{rr.floor_note}</p>
                              )}
                              {rr.provenance_left_out && (
                                <p className="text-[9px] text-slate-500 mt-1" data-testid={`run-left-out-${rr.resource}`}>{rr.provenance_left_out}</p>
                              )}
                            </div>
                          ))}
                        </div>
                      )}
                      {runResult.trace.map(t => (
                        <div key={t.step} className="border-t border-slate-800/60 pt-2">
                          <p className="text-[9px] font-black uppercase tracking-widest text-slate-400">{t.step}. {t.role} <span className="text-slate-600 font-mono normal-case">· {t.served_by}</span></p>
                          <p className="text-[10px] text-slate-400 whitespace-pre-wrap leading-relaxed max-h-24 overflow-y-auto">{t.output.slice(0, 360)}</p>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              )}
            </Card>
          ))}
        </div>
      )}
    </div>
  );
};

// ── Helpers ───────────────────────────────────────────────────────────────────

const FilterChip: React.FC<{ active: boolean; onClick: () => void; label: string }> = ({ active, onClick, label }) => (
  <button type="button" onClick={onClick}
    className={`px-3 py-1.5 rounded-lg text-[10px] font-black uppercase tracking-widest transition-all ${active ? 'bg-highlight/20 text-highlight border border-highlight/40' : 'bg-slate-900 text-slate-500 border border-slate-800 hover:text-white'}`}>
    {label}
  </button>
);

const Tag: React.FC<{ children: React.ReactNode; tone?: 'aura' }> = ({ children, tone }) => (
  <span className={`px-2 py-0.5 rounded-md text-[8px] font-black uppercase tracking-wider ${tone === 'aura' ? 'bg-aura/10 text-aura' : 'bg-slate-800 text-slate-400'}`}>
    {children}
  </span>
);
