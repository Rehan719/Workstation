import React, { useState, useEffect } from 'react';
import { GenerationPrice } from '../../components/GenerationPrice';
import { GenesisFreeList } from '../../components/GenesisFreeList';   // G62b (FU-2169) - what is always free
import { qmsChip, provenanceMapBadge, complianceChip, layerTitle, immuneReading, apiJson, errorMessage, bodyOrNull, bodyDetail } from '../../lib/api';
import { asClause } from '../../lib/api';   // W1062 - the establishment's reason, whole and as a clause
import { aguiPost, refusalOf } from '../../lib/agui';   // W1025 - a refusal by its reason, not its status alone; W3315 - the one AG-UI client
import { RunKept } from '../../components/RunKept';   // G160 (P17.16) - the page says its run is kept
import { ReadFailures, useReadFailures, silenceIsRight } from '../../components/ReadFailures';   // W928
import { REALMS as CANON_REALMS, DOMAINS as CANON_DOMAINS, PRODUCTS, PRODUCT_LABELS } from '../../lib/taxonomy';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { GENESIS_DRAFT, dropDraft, keepDraft, takeDraft } from '../../lib/drafts';   // W1253 - the idea box keeps what is typed
import { saveOutput } from '../../lib/outputHistory';
import { ANSWER_SET_ASIDE, signInNow, stillSignedIn } from '../../lib/outputHistory';   // W1690 - kept for who sent it
import { isSignedIn, listOutputs, syncWorkspaceFromServer } from '../../lib/outputHistory';   // W1254 - the result, in My Work
//  W1254 - the check an idea passes before it is sent, the domain its words point to, and what is kept for the person
import { IDEA_RULE, forgetGenesis, genesisPerson, ideaCheck, inferDomain, recallGenesis, rememberGenesis, withAnswers } from '../../lib/genesisIdea';
import { openExport } from '../../lib/download';
import { Card, Button } from '@workstation/ui';
import { AttachDocument, appendDocBlock } from '../../components/AttachDocument';
import { DictateButton } from '../../components/DictateButton';
import { DescribeMedia } from '../../components/DescribeMedia';   // W1923 (G55) - Describe in every medium
import { Technical } from '../../components/TechnicalDetails';   // W1257 - the quality bar's chip is a technical label
import { qualityBarPlain } from '../../lib/plainWords';   // W1257 - the quality bar in plain words
import { RichText, plainAnswer } from '../../components/RichText';   // W1255 - a stage's text is rendered, never raw markdown
import { getPrefs } from '../../lib/userPrefs';
import { JourneySummary } from '../../components/JourneySummary';   // W1825 (M45) - the journey's summary, stage by stage
import { PendingSections } from '../../components/PendingSections';   // W1767 (M31) - the establishment's pending sections
import { SendOutside } from '../../components/SendOutside';   // FU-9752 - the person's own tick, for this one request
import { AdultLearnersConfirm } from '../../components/AdultLearnersConfirm';   // W1261 (the Owner's ruling 4 of 2026-11-27)
import { GenesisIdeas } from '../../components/GenesisIdeas';   // W2704 - the person's ideas so far, with their plan, documents and website
import { DecisionCard } from '../../components/DecisionCard';
import { FACTS } from '../../lib/facts.generated';   // W1831 (G14) - the facts the page states, from agentic_core/facts.py   // W1798 (G14) - a review gate is decided on a decision card
import {
  Sparkles, Loader2, AlertCircle, ChevronDown, ChevronUp,
  Lightbulb, Layers, Rocket, ShieldCheck, Brain, Eye, FileText, Presentation, Square,
} from 'lucide-react';

// ── Types ─────────────────────────────────────────────────────────────────────

interface JourneyResult {
  problem: string;
  domain: string;
  realm: string;
  product?: string; product_label?: string; product_source?: string;   // W620 — FU-502's record, shown
  phase_1_conceptualisation: { cognitive_cascade: string; mjm_assessment: string; concept: string };
  stage_3_innovate_research?: string;   // §4.3 — best/latest approaches + innovative options
  research_basis?: string;              // W2300 (SC01, P10.1) - what stage 3 is: no retrieval, no evidence cutoff
  //  W2327 (SC15, P10.24 cl 1) - the founder's own enquiry or dossier, read for stage 3: its verified list and cited
  //  sentences with the evidence cutoff, in the records' own words (null when none was given)
  research_evidence?: {
    kind: string; id: string; evidence_cutoff: string; said: string;
    verified: { source_id: string; title: string | null; levels: string[] }[];
    cited_sentences: { sentence: string; cites: string[] }[];
  } | null;
  // §4.5 — candidate solutions modelled + evidence-ranked → best selected.
  stage_5_model_simulate_rank?: {
    // W485 — `selected` is null when every candidate was vetoed; nothing is carried forward then.
    method: string; selected: string | null; selection_basis: string;
    vetoed?: string[]; blocked_by_screen?: boolean; blocked_reason?: string | null;
    // W797 - rank and score are null when the candidates are not alternatives: nothing was compared
    candidates: { id: string; framing: string; rank: number | null; score: number | null; coverage: number;
      specificity: number; structure: number; approach: string; not_ranked_basis?: string }[];
    // W434/W436 — whether the "alternatives" genuinely differ. When they do not, ranking them is a
    // comparison that never happened, and the note replaces the ranked cards.
    candidates_are_alternatives?: boolean;
    comparison_note?: string | null;
    honesty?: string;
    criteria_not_measured?: Record<string, string>;
  };
  phase_2_design_development: string;
  stage_6_develop?: string;                    // §4.6 (P3.1) — the costed, checkable artefact
  stage_7_operational_intelligence?: string;   // §4.7 — deliverability · compliance · operability
  phase_3_commercialisation: string;
  // W494 (FU-130) - the shared intent-gate result carries what it screened
  governance: { status: string; checkpoint: string | null; node: string;
                scope?: string; screened?: string; content_screened?: boolean };
  // §5 — each stage verified/tested/validated on real measured proxies.
  // W436 — `verified: null` means NOT ASSESSABLE (floor-served): the proxies cannot fail on floor
  // output, so no verdict is claimed. Null is a third state, never rendered as pass OR fail.
  // W573 (M1 R2.3) — `ran` is present and FALSE only for a stage the journey never reached (a §11
  // veto stops it after Stage 5). It is ABSENT on a complete journey, so "absent" means ran, and
  // `verified: null` means ran-but-not-assessable. Three different things, none of them "done".
  journey_id?: string;   // W668 - the server keeps its own record of the journey under this id
  // W800 - floor_served: the deterministic floor, not a model, served this stage
  stage_verifications?: Record<string, { verified: boolean | null; ran?: boolean; score: number; sections_present: string; basis?: string; floor_served?: boolean }>;
  stages_verified?: string;
  stages_floor_served?: number;
  stages_note?: string | null;
  ai_provenance?: { posture?: string; served_by?: Record<string, number>; any_external?: boolean };
  quality_assurance?: {
    quality?: { qms_gate_passed?: boolean | null; qms_basis?: string; delivery_coverage?: number; bar?: string[];
      // §10 (W419/W436) — the bar's real shape: measured by the gate vs merely attested by a caller.
      bar_measured?: { measured: number; attested: number; not_measured: number; summary?: string;
        measured_criteria?: string[]; attested_criteria?: string[]; gate_measurements_summary?: string };
      quality_record_hash?: string; document_controlled?: boolean;
      compliance?: { overall?: string; compliant?: boolean; verdicts?: { framework: string; status: string }[] };
      compliance_error?: string };
    biomimetic?: { immune?: { health?: number }; circadian?: string; layers?: string[]; self?: string };
  };
  engines_used: string[];
  engines_used_basis?: string;
  deliverable: string;
  status: string;
  //  W1242 - what the journey's calls declared, and the plain notice when no model answered any of them (null otherwise)
  external_ai?: { data_class: string | null; may_leave: boolean; basis: string };
  no_model?: { said: string; saved: string; how: string; all_calls_floor_served?: number } | null;
}
interface RepoManifest {
  // W574 (M1 R2.2) — count_basis states WHAT was counted (everything on disk bar .git and the
  // manifest, which describes a tree it is itself in), so the totals are explainable on the card.
  vsb_id: string; name: string; file_count: number; total_bytes: number; count_basis?: string; tree: string[];
  integrated_surfaces: { website: string; webapp: string; mobile: string };
  quality_assurance?: { quality?: { qms_gate_passed?: boolean; document_controlled?: boolean;
    compliance?: { overall?: string; compliant?: boolean } } };
}
interface WebsiteManifest {
  vsb_id: string; name: string; kind: string; page_count: number; total_bytes: number;
  nav: { label: string; href: string }[]; preview: string;
  quality_assurance?: { quality?: { qms_gate_passed?: boolean; document_controlled?: boolean;
    compliance?: { overall?: string; compliant?: boolean } } };
}
interface WebAppManifest {
  vsb_id: string; name: string; kind: string; interactive: boolean; file_count: number;
  features: string[]; preview: string;
  note?: string;   // P3.30 (ledger v15 R2[7]) — the manifest's own statement that this is the standard template
  quality_assurance?: { quality?: { qms_gate_passed?: boolean; document_controlled?: boolean;
    compliance?: { overall?: string; compliant?: boolean } } };
}
interface PwaManifest {
  vsb_id: string; name: string; kind: string; installable: boolean; offline_capable: boolean;
  file_count: number; features: string[]; preview: string;
  note?: string;   // P3.30 (ledger v15 R2[7])
  quality_assurance?: { quality?: { qms_gate_passed?: boolean; document_controlled?: boolean;
    compliance?: { overall?: string; compliant?: boolean } } };
}
// W573 (M1 R2.3) — THE §4 RAIL TOOK ALL SIX TILES FROM ONE FLAG: `const done = !!result`. Any journey
// that returned anything lit every stage as complete, including a journey the §11 screen vetoed after
// Stage 5, whose own payload says design, operations and commercialisation never ran. The page already
// handled the blocked case correctly in two other places; this rail did not look.
//
// THE CONTRACT IS MEASURED, not assumed, because it is subtle in both directions:
//   · `ran` is present and FALSE only for a stage the journey never reached.
//   · `ran` is ABSENT on a complete journey, so absent means it ran — not that it is unknown.
//   · `verified: null` means it ran and the floor's proxies cannot fail by construction, which is
//     "not assessable", not "verified" and not "failed".
//   · Model · Simulate · Rank HAS NO VERIFICATION ENTRY at all. Its evidence is the candidates it
//     ranked, and it carries no verification — so the tile says that rather than borrowing another
//     stage's. Key PRESENCE is not evidence: on a blocked journey `phase_2_design_development` is
//     present and 133 characters long, holding the "no deliverable" placeholder.
type RailState = { done: boolean; label: 'verified' | 'ran' | 'not ranked' | 'not run' | 'not known'; why: string };
const railState = (key: string | null, r: JourneyResult | null): RailState => {
  if (!r) return { done: false, label: 'not known', why: 'no journey has been run in this session' };
  if (!key) {
    const ranked = (r.stage_5_model_simulate_rank?.candidates ?? []).length;
    //  W699 (a RETURNED audit finding) — the sentence said nothing was ranked, in a tooltip, under a lit tile
    //  chipped "ran". When the server says the candidates are not alternatives the tile is NOT lit and its
    //  chip says so; the sentence is printed under every chip, so no state's reason lives in a tooltip.
    if (ranked && r.stage_5_model_simulate_rank?.candidates_are_alternatives === false) {
      return { done: false, label: 'not ranked',
               why: `${ranked} candidate text(s) were produced and they are not alternatives (the server found them identical or tied), so nothing was modelled apart or ranked. This stage carries no §10 verification entry.` };
    }
    return ranked
      ? { done: true, label: 'ran',
          why: `${ranked} candidate(s) were modelled and ranked. This stage carries no §10 verification entry, so nothing has been verified about it.` }
      : { done: false, label: 'not run', why: 'no candidates were modelled or ranked on this journey' };
  }
  const v = r.stage_verifications?.[key];
  if (!v) return { done: false, label: 'not known',
                   why: `the journey recorded no verification entry for "${key}", so whether this stage ran is not known` };
  if (v.ran === false) return { done: false, label: 'not run',
                                why: v.basis || 'the journey did not reach this stage' };
  if (v.verified === true) return { done: true, label: 'verified', why: v.basis || 'verified by the §10 gate' };
  return { done: true, label: 'ran',
           why: v.basis || 'this stage ran; its verification is not assessable' };
};

interface BoardPack {
  vsb_id: string; name: string; kind: string; narrative: string; dcs_registered: boolean; dcs_hash?: string;
  dcs_scope?: string; dcs_covers?: string;   // W656 (ledger v15 R3.1)
  layers: Record<string, any>;
  // W496 (FU-104) — the measured list of layers that hold anything
  layers_present?: string[];
  // W573 (M1 R3.1) — what each layer HOLDS (content · placeholder · other · empty) and why. The
  // basis used to be reachable only through the "N empty" tooltip, which renders only when a layer
  // is missing — so while the count was wrong, nothing on the page could show that it was.
  layers_state?: Record<string, { holds?: string; basis?: string }>;
  // W471 — who composed the narrative, and whether this assembly changed anything
  ai_provenance?: { served_by?: Record<string, number>; any_external?: boolean };
  version?: number; unchanged?: boolean; unchanged_since?: string; generated_at?: string;
  concept_source?: string; concept_note?: string;
  // W485 — the ENTITY's latest §11 verdict, a different question from the pack's own.
  entity_compliance?: { verdict?: string | null; basis?: string;
    // W485 — `known` false means the question could not be answered, which is not 'never screened'.
    known?: boolean; never_screened?: boolean } | null;
  quality_assurance?: { quality?: { qms_gate_passed?: boolean; document_controlled?: boolean;
    // W485 — `screened_subject` says WHOSE text the §11 verdict is about; on a pending narrative it is
    // the placeholder sentence, and `assessable` is false.
    compliance?: { overall?: string; compliant?: boolean | null; screened_subject?: string;
      assessable?: boolean } } };
}
interface ReviewGates {
  mode: string; stages: string[];
  lifecycle: { id: string; name: string; description: string }[];
  statuses: { stage: string; gated: boolean; status: string; blocks_progress: boolean }[];
  holds?: string[]; not_held?: string[]; holds_basis?: string;   // P3.30 (ledger v14 R3[7]) — the server's own list
}

//  W1736 (M19; FU-1869) - the server's 409 for a journey that already established an entity: its id and its own
//  message, read from a body held in its own variable; null for every other refusal, which is said as before
function alreadyEstablishedOf(body: any): { vsb_id: string; message: string } | null {
  const d = body && typeof body === 'object' ? body.detail : null;
  if (!d || typeof d !== 'object' || d.already_established !== true || typeof d.vsb_id !== 'string') return null;
  return { vsb_id: d.vsb_id,
           message: typeof d.message === 'string' && d.message ? d.message : `This journey already established ${d.vsb_id}; nothing new was made.` };
}

// W303 — idempotent seed reader: module-level cache survives React StrictMode's double-mount
// (a side-effectful useState initializer would consume the seed on the discarded first mount).
// W806 (FU-837) - output_withheld: why the domain tool's answer is absent (the scholar gate withheld it)
const _seedCache: Record<string, { title?: string; domain?: string; input?: string; output?: string; output_withheld?: string } | null> = {};
function readGenesisSeed(sid: string) {
  if (!(sid in _seedCache)) {
    try {
      const raw = sessionStorage.getItem(`ws_genesis_${sid}`);
      _seedCache[sid] = raw ? JSON.parse(raw) : null;
      sessionStorage.removeItem(`ws_genesis_${sid}`);
    } catch { _seedCache[sid] = null; }
  }
  return _seedCache[sid];
}

const REALMS: string[] = [...CANON_REALMS];   // §17.1 (W321) — the one canonical source
// §17.1 — the six canonical Domains (matches the Domains section hubs). Realm (who you are) is separate.
const DOMAINS: string[] = [...CANON_DOMAINS];

// ── Component ─────────────────────────────────────────────────────────────────

//  FU-9752 - the two requests of this page that take the person's own tick, and the domains the Owner keeps on the
//  platform whatever is ticked (ruling 4 of 27 November 2026), where no box is offered
const JOURNEY_DOOR = ['/api/v1/genesis/journey'];
const ESTABLISH_DOOR = ['/api/v1/genesis/establish/stream'];
const KEPT_DOMAINS = ['religion', 'care'];

export const GenesisJourney: React.FC = () => {
  const { failures: readFailures, note: noteRead, clear: clearRead } = useReadFailures();   // W928 - a read that fails is said
  const navigate = useNavigate();
  const [sp] = useSearchParams();   // seedable from a domain tool (offering 1 -> offering 2, §3A)
  //  W1254 - what was kept here for the person signed in (lib/genesisIdea.ts): the idea, its domain, the enterprise's
  //  name and the latest result's id in My Work. The idea, domain and name are put back only when the page is opened
  //  with nothing handed to it (no seed, no ?problem=).
  const [recalled] = useState(() => recallGenesis());
  const [restoring, setRestoring] = useState(() => !!recalled && !sp.get('seed') && !sp.get('problem'));
  // W303 - the bridge carries the user's actual WORK PRODUCT (not a truncated input slice):
  // a sessionStorage seed written by DomainTool / My Work is folded into the problem once.
  //  W1253 - the idea typed here before (before a sign-in, a reload or a visit elsewhere), kept in this tab for the
  //  account signed in; a seed handed from another page, or ?problem=, comes first
  const [keptIdea] = useState<string>(() => takeDraft(GENESIS_DRAFT));
  const [problem, setProblem] = useState<string>(() => {
    const sid = sp.get('seed');
    if (sid) {
      const seed = readGenesisSeed(sid);
      if (seed) {
        const base = String(seed.input || seed.title || '').slice(0, 600);
        const work = String(seed.output || '').slice(0, 12000);
        return work
          ? `${base}\n\nPRIOR DOMAIN WORK (Offering-1 output — build on this):\n${work}`
          : base;
      }
    }
    return sp.get('problem') || keptIdea;
  });
  useEffect(() => { keepDraft(GENESIS_DRAFT, problem); }, [problem]);   // W1253 - kept as it is typed, dictated or attached
  // W806 (FU-837) - a withheld answer is said, so a journey seeded from the question alone does not read as a full seed
  const [seedWithheld] = useState<string>(() => {
    const sid = sp.get('seed');
    const s = sid ? readGenesisSeed(sid) : null;
    return s?.output_withheld ? String(s.output_withheld) : '';
  });
  //  W1254 - NO DOMAIN IS CHOSEN FOR THE PERSON. It started on Science. Now it is the one handed by the page they came
  //  from (a domain tool, My Work), the one kept from their last visit, or none; with none, the page offers the domain
  //  their words point to, for them to confirm, and nothing is sent until one is chosen.
  const [domain, setDomain] = useState<string>(() => {
    const d = sp.get('domain') || (restoring ? recalled?.domain ?? '' : '');
    return DOMAINS.includes(d) ? d : '';
  });
  const [realm, setRealm] = useState(() => { const r = sp.get('realm') || 'enterprise'; return REALMS.includes(r) ? r : 'enterprise'; });
  // W619 (FU-502) — the Products axis is chosen here; null means none chosen, and then none is sent
  const [evidenceId, setEvidenceId] = useState('');   // W2327 - an enquiry or dossier id of the founder's own, optional
  const [product, setProduct] = useState<string | null>(() => { const p = sp.get('product'); return p && (PRODUCTS as readonly string[]).includes(p) ? p : null; });
  const [running, setRunning] = useState(false);
  //  W1690 - a journey's answer set aside because who is signed in changed while it was out, said beside the button
  const [answerAside, setAnswerAside] = useState('');
  const [error, setError] = useState('');
  const [result, setResult] = useState<JourneyResult | null>(null);
  const [open, setOpen] = useState<string>('phase1');
  const [establishing, setEstablishing] = useState(false);
  //  W3315 (AP-16) - the establishment run's stop: aborting it ends the read and asks the server to stop the run
  const establishStop = React.useRef<AbortController | null>(null);
  // §5 — the live birth log: each entry is a REAL completed establishment step from the SSE stream
  const [birthStages, setBirthStages] = useState<{ stage: string; label: string; content: string }[]>([]);
  const [vsb, setVsb] = useState<{ vsb_id: string; name: string; dashboard: string; governance?: any;
    name_pending?: boolean; name_source?: string; body_pending?: Record<string, boolean>; initial_ship?: any;
    // W496 (FU-100) — the entity's DERIVED status and the facts it was derived from
    status?: string; status_basis?: string; operating_means?: string | null;
    // W573 (M1 R2.0) — the entity has always said whether anything actually tends it; the page just
    // never read it, and ticked "Operate" from the existence of a repo instead.
    living?: { autonomous_cycles?: boolean; autonomous_operation?: string };
    // W1242c - the establishment's own no-model notice, naming the entity that keeps the founder's words
    no_model?: JourneyResult['no_model'];
    // W1757 (M19) - the server's sentence that the form chosen forms no company
    no_company_formed?: string } | null>(null);
  //  W1736 (M19) - a repeat of a journey already established: the entity it made, never a failure
  const [alreadyEstablished, setAlreadyEstablished] = useState<{ vsb_id: string; message: string } | null>(null);
  //  W1757 (M19) - the server's sentence beside the forms (GET /economy/entity-types), never typed here
  const [noCompanyFormed, setNoCompanyFormed] = useState('');
  // W450 (P1.2) — the founder names the enterprise: optionally before the journey, or on the newborn card
  const [enterpriseName, setEnterpriseName] = useState(() => (restoring ? recalled?.name ?? '' : ''));   // W1254 - kept
  const [naming, setNaming] = useState(false);
  const nameEnterprise = async () => {
    if (!vsb || !enterpriseName.trim() || naming) return;
    setNaming(true); setError('');
    try {
      const res = await fetch(`/api/v1/vsb/${vsb.vsb_id}/name`, {
        method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ name: enterpriseName.trim() }),
      });
      if (!res.ok) throw new Error(await refusalOf(res));   // W1025
      const d = await res.json();
      setVsb({ ...vsb, name: d.name, name_pending: false, name_source: 'founder', initial_ship: d.ship ?? vsb.initial_ship });
    } catch (e: any) { setError(`Naming failed: ${errorMessage(e)} Nothing changed.`); }
    setNaming(false);
  };
  // §2 — the VSB's legal/economic form, selected by the user at generation (wired to the economy templates)
  const [entityTypes, setEntityTypes] = useState<{ id: string; name: string; description: string }[]>([]);
  const [entityType, setEntityType] = useState('waqf_ltd_hybrid');
  const [establishOnComplete, setEstablishOnComplete] = useState(false);   // §5 — one continuous workflow → living enterprise
  //  W1261 (the Owner's ruling 4 of 2026-11-27) - AN EDUCATION JOURNEY MAY USE AN EXTERNAL AI MODEL ONLY ON THE PERSON'S
  //  CONFIRMATION that the learners are adults and no child's details were entered. The box starts unticked, is shown
  //  for the education domain only, and is never kept (not in a draft, not in what the page remembers, not in My Work).
  //  It goes with the one journey it is ticked for: unticked as that journey is sent, and when the domain changes.
  //  `journeyAdult` is the idea that journey was sent with ticked, or null: its own two-step establishment carries the
  //  tick only while the idea on the page is still that one, so an idea changed after the journey asks again.
  const [adultLearners, setAdultLearners] = useState(false);
  const [journeyAdult, setJourneyAdult] = useState<string | null>(null);
  //  W1504 (R9-07) - A SECOND, EXPLICIT CONFIRMATION BEFORE AN ENTERPRISE IS ESTABLISHED FROM A JOURNEY NO MODEL WROTE.
  //  When every call of the journey was served by the fallback (its answer carries no_model), the establish button
  //  waits until the person ticks, for that journey, that they want it established anyway; the server refuses it
  //  without (409). `floorConfirmedFor` is the id of the journey the tick was given for, so the next journey asks
  //  again. Never kept.
  const [floorConfirmedFor, setFloorConfirmedFor] = useState<string | null>(null);
  //  the establishment is a request of its own, so it has a tick of its own (the Owner's ruling of 27 December 2026)
  const [establishAdult, setEstablishAdult] = useState(false);
  useEffect(() => { setAdultLearners(false); setJourneyAdult(null); }, [domain]);

  useEffect(() => {
    apiJson('/api/v1/economy/entity-types')
      .then(d => {
        setEntityTypes(d.types ?? []); if (d.default) setEntityType(d.default);
        setNoCompanyFormed(typeof d.no_company_formed === 'string' ? d.no_company_formed : '');   // W1757
      })
      .catch(noteRead('the entity types'));
  }, []);
  // §13 — the VSB IDBO Entity Repository (integrated Website · Web app · Phone app scaffold)
  const [repo, setRepo] = useState<RepoManifest | null>(null);
  const [repoBusy, setRepoBusy] = useState(false);
  const [site, setSite] = useState<WebsiteManifest | null>(null);
  const [siteBusy, setSiteBusy] = useState(false);
  const [webapp, setWebapp] = useState<WebAppManifest | null>(null);
  const [webappBusy, setWebappBusy] = useState(false);
  const [pwa, setPwa] = useState<PwaManifest | null>(null);
  const [pwaBusy, setPwaBusy] = useState(false);
  const [pack, setPack] = useState<BoardPack | null>(null);
  const [packBusy, setPackBusy] = useState(false);
  const [gates, setGates] = useState<ReviewGates | null>(null);
  const [decidingGate, setDecidingGate] = useState<string | null>(null);   // W1798 (G14; P5.14 clause 6)
  // W614 (FU-482) — the entity's status is derived again by every gate decision; show what it now reads
  const [entityStatus, setEntityStatus] = useState<{ status?: string; basis?: string } | null>(null);
  const [gatesOpen, setGatesOpen] = useState(false);

  //  W1254 - THE IDEA, DOMAIN AND NAME ARE KEPT, and the idea goes back in the box when it opens empty (a seed, ?problem=
  //  or a draft kept by another part of the page comes first). On the first pass, with a kept idea still to go back in
  //  the box, nothing is written, so an empty box is never kept over it.
  const mounted = React.useRef(false);
  const primed = React.useRef(false);
  useEffect(() => {
    mounted.current = true;
    if (restoring && recalled?.idea) setProblem(p => (p.trim() ? p : recalled.idea));
    return () => { mounted.current = false; };
  }, []);
  useEffect(() => {
    if (!primed.current) {
      primed.current = true;
      if (restoring && recalled?.idea && !problem.trim()) return;
    }
    rememberGenesis({ idea: problem, domain, name: enterpriseName });
  }, [problem, domain, enterpriseName]);

  //  W1254 - WHERE THE RESULT IS KEPT. `here` is this visit's journey: its place in My Work is fixed before it is sent,
  //  so the page can say where the result will be while it runs, and link to it once it is saved. `before` is the last
  //  visit's, found in My Work by its id: a journey left running is saved there by the page that sent it when its
  //  answer comes, even after the person went to another page, and is offered here once it is.
  const [here, setHere] = useState<{ id: string; state: 'running' | 'saved' | 'not saved' } | null>(null);
  const [before, setBefore] = useState<{ state: 'saved' | 'missing' | 'running'; id: string; title?: string; ts?: number;
                                         vsbId?: string; away?: boolean } | null>(null);
  useEffect(() => {
    if (!recalled || (!recalled.resultId && !recalled.running)) return;
    let live = true;
    //  signed in, My Work is the account's workspace on the server: it is read before a result is said not to be there
    let read = !isSignedIn();
    //  a result that came while the person was away is said so for the whole visit: the next look (the workspace
    //  read, its save to the server, another page's save) finds it already seen, and must not say it as the last one
    let away = false;
    const look = () => {
      const m = recallGenesis();
      if (!live || !m || (!m.resultId && !m.running)) return;
      const recs = listOutputs();
      const left = m.running;
      const came = left ? recs.find(r => r.id === left.recordId) : undefined;
      if (left && !came) { setBefore({ state: 'running', id: left.recordId, ts: left.startedAt }); return; }
      const rec = came ?? recs.find(r => r.id === m.resultId);
      if (!rec && !read) return;
      if (came || m.seen === false) {
        away = true;
        rememberGenesis({ ...(came ? { resultId: came.id, running: null } : {}), seen: true });
      }
      setBefore(rec ? { state: 'saved', id: rec.id, title: rec.title, ts: rec.ts, vsbId: rec.vsb_id, away }
                    : { state: 'missing', id: m.resultId ?? '' });
    };
    look();
    if (!read) {
      const done = () => { read = true; look(); };
      void syncWorkspaceFromServer().then(done, done);
    }
    //  a save made by the page that sent a journey is said as soon as it is made (after that page's own record of it)
    const later = () => queueMicrotask(look);
    window.addEventListener('ws:output-history', later);
    return () => { live = false; window.removeEventListener('ws:output-history', later); };
  }, []);

  //  W1254 - BEFORE ANYTHING IS SENT. The idea is checked by a fixed rule (lib/genesisIdea.ts ideaCheck, IDEA_RULE: no
  //  model is asked), a domain must be chosen, and an enterprise to be registered must have its name. What is missing
  //  is asked in one card, and nothing is sent, and no enterprise registered, until it is answered: the questions
  //  about the idea can be answered or passed with "Go ahead anyway"; the domain and the name cannot be passed.
  const check = ideaCheck(problem);
  const guess = inferDomain(problem);
  const needsName = establishOnComplete && !enterpriseName.trim();
  const [asking, setAsking] = useState(false);
  const [answers, setAnswers] = useState<Record<string, string>>({});
  const answered = check.questions.every(q => (answers[q.key] ?? '').trim());
  const run = () => {
    if (!problem.trim() || running) return;
    if (check.thin || !domain || needsName) { setAsking(true); return; }
    setAsking(false);
    void launch(problem);
  };
  const startAnswered = () => {
    if (!domain || needsName || !answered) return;
    const idea = withAnswers(problem, check.questions, answers);
    setProblem(idea);
    setAnswers({});
    setAsking(false);
    void launch(idea);
  };
  const goAheadAnyway = () => {
    if (!domain || needsName) return;
    const idea = withAnswers(problem, check.questions, answers);   // the answers typed so far are sent, not dropped
    setProblem(idea);
    setAnswers({});
    setAsking(false);
    void launch(idea);
  };
  //  W1254 - "Start over": the idea, domain, name and result are let go, here and in what is kept. My Work keeps the
  //  results already saved there.
  const startOver = () => {
    forgetGenesis();
    setProblem(''); setDomain(''); setEnterpriseName(''); setAnswers({}); setAsking(false);
    setResult(null); setVsb(null); setError(''); setHere(null); setBefore(null); setRestoring(false);
  };

  const launch = async (idea: string) => {
    if (!idea.trim()) return;
    setRunning(true);
    setError('');
    setAnswerAside('');   // W1690
    //  W1261 - the confirmation is this journey's alone: read once as it is sent, then the box is unticked
    const adultSent = domain === 'education' && adultLearners;
    setJourneyAdult(adultSent ? idea : null);
    setAdultLearners(false);
    const withAdultLearners = (b: Record<string, unknown>) => JSON.stringify({ ...b, adult_learners_confirmed: adultSent });
    setResult(null);
    setVsb(null);
    //  W1254 - the result's place in My Work, fixed before the journey is sent and kept with it, so a journey left
    //  running is found there on return
    const savedAs = `out-genesis-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 8)}`;
    //  what comes back is kept for the account that sent it: a session that ends while the journey is out answers 401,
    //  and the sign-in is cleared before the page reads that answer
    const owner = genesisPerson();
    rememberGenesis({ idea, domain, name: enterpriseName, running: { recordId: savedAs, startedAt: Date.now() } }, owner);
    setHere({ id: savedAs, state: 'running' });
    setBefore(null);
    const askedAs = signInNow();   // W1690 - the sign-in this journey is sent under, kept as it goes
    try {
      const res = await fetch('/api/v1/genesis/journey', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        // §5 — when "establish on completion" is on, ONE continuous workflow takes the challenge all the way
        // to a living VSB enterprise (W222 seam); else the journey stops at the blueprint (two-step establish).
        body: withAdultLearners(establishOnComplete
          ? { problem: idea, domain, realm, establish: true, entity_type: entityType, ...(product ? { product } : {}),
              ...(enterpriseName.trim() ? { name: enterpriseName.trim() } : {}),   // W450 — the founder's name, when given
              ...(evidenceId.trim() ? { evidence_id: evidenceId.trim() } : {}) }   // W2327 - the founder's own evidence
          : { problem: idea, domain, realm, ...(product ? { product } : {}),
              ...(evidenceId.trim() ? { evidence_id: evidenceId.trim() } : {}) }),
      });
      if (!res.ok) {
        rememberGenesis({ running: null }, owner);   // W1254 - refused: nothing will be saved for it
        setHere(null);
        setError(await refusalOf(res)); setRunning(false); return;   // W1025
      }
      const data = await res.json();
      //  W1690 - an answer that comes after a change of who is signed in (in this page, in another tab, or after the person
      //  left the page and the launch ran on) is set aside: not shown, not kept in My Work, not pushed. The account that
      //  sent it has its record of the run let go, so the journey is not said to be running for it for ever
      if (!stillSignedIn(askedAs)) {
        rememberGenesis({ running: null }, owner);
        setHere(null);
        setAnswerAside(ANSWER_SET_ASIDE);
        setRunning(false);
        return;
      }
      setResult(data);
      dropDraft(GENESIS_DRAFT, problem);   // W1253 - the idea has done its work: the journey ran
      if (data?.established_vsb && !data.established_vsb.error) setVsb(data.established_vsb);   // one-call living enterprise
      // W303 - the My Work claim is TRUE now: every Genesis journey persists automatically.
      try {
        const stages = [data?.phase_1_conceptualisation?.concept, data?.stage_3_innovate_research,
          data?.phase_2_design_development, data?.phase_3_commercialisation]
          .filter(Boolean).map(String).join('\n\n---\n\n');
        saveOutput({ id: savedAs, kind: 'genesis', title: `Genesis: ${idea.slice(0, 70)}`, domain, input: idea,   // W1254
          output: (stages || JSON.stringify(data).slice(0, 4000)),
          provenance: data?.ai_provenance ?? null,
          vsb_id: data?.established_vsb?.vsb_id }, askedAs);   // W1690 - kept only for the sign-in it was sent under
      } catch { silenceIsRight('the local history of outputs is browser storage is a per-browser convenience that nothing else depends on')(); }
      //  W1254 - whether My Work holds it now is read, not assumed: a browser that refused the save is said as one. When
      //  the person has left the page, the result is kept as not yet seen, and offered when they come back.
      const kept = listOutputs().some(r => r.id === savedAs);
      rememberGenesis(kept ? { resultId: savedAs, running: null, seen: mounted.current } : { running: null }, owner);
      setHere({ id: savedAs, state: kept ? 'saved' : 'not saved' });
    } catch (e: any) {
      rememberGenesis({ running: null }, owner);   // W1254 - no answer came: nothing will be saved for it
      setHere(null);
      setError(errorMessage(e));
    }
    setRunning(false);
  };

  // §4.9 (W306) — the journey's own text becomes a LIVING deliverable (verbatim ingest, QMS-gated)
  // and every live export format is reachable for it: real renders, never regenerated.
  const [exporting, setExporting] = useState('');
  const exportJourney = async (kind: 'report' | 'presentation') => {
    if (!result) return;
    setExporting(kind);
    try {
      // W849 (FU-454) - the stage that chose what the design is built on travels with the document too
      const r5 = result?.stage_5_model_simulate_rank;
      const rankSection = !r5 ? 'This stage did not run on this journey.'
        : r5.candidates_are_alternatives === false
          ? String(r5.comparison_note || 'The candidates returned the same text, so no comparison was possible and no ranking is given.')
          : [`Selected: ${r5.selected ?? 'none - every candidate was vetoed'}. ${r5.selection_basis}`,
             ...(r5.candidates ?? []).map(c => `- ${c.framing}${c.id === r5.selected ? ' (selected)' : ''}`
               + `${(r5.vetoed ?? []).includes(c.id) ? ' (vetoed by the section 11 screen)' : ''} - `
               + (c.rank != null ? `rank ${c.rank}, score ${c.score}` : (c.not_ranked_basis || 'not ranked')))].join('\n');
      const content = [
        `# Genesis: ${problem.slice(0, 80)}`,
        '## Concept', String(result?.phase_1_conceptualisation?.concept ?? ''),
        '## Innovate & Research', String(result?.stage_3_innovate_research ?? ''),
        '## Model · Simulate · Optimise · Rank', rankSection,
        '## Design & Development', String(result?.phase_2_design_development ?? ''),
        // P3.1 - the 6.4.6 Develop stage and its costed bill of materials. An export that skipped it
        // would hand a founder five stages of a six-stage journey.
        '## Develop (buildable artefact)', String(result?.stage_6_develop ?? ''),
        '## Operational Intelligence', String(result?.stage_7_operational_intelligence ?? ''),
        '## Commercialisation', String(result?.phase_3_commercialisation ?? ''),
      ].join('\n\n');
      const res = await fetch('/api/v1/deliverables/produce', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          type: kind, title: `Genesis: ${problem.slice(0, 60)}`, brief: problem.slice(0, 400),
          // §17.1 (W427) — the realm the user selected for this journey must govern the deliverable
          // it produces too, and be STORED on it so a later regeneration keeps the same register.
          // The journey POST above already sends realm; without this line the deliverable produced
          // from that very journey silently reverted to "enterprise".
          domain, realm, content, vsb_id: vsb?.vsb_id ?? (result as any)?.established_vsb?.vsb_id ?? undefined,
          // W449 — the deliverable is this journey's text VERBATIM: tell the gate who served it, so
          // a floor journey saved as a report is 'not assessable', never certified 'pass'.
          // W479 (FU-121 refutation 4) — the servers of the SAVED text only (its body stages), never the whole
          // journey's calls: a model-served lens or candidate call must not make floor-served body text assessable
          source_served_by: (result?.ai_provenance as any)?.body_served_by ?? result?.ai_provenance?.served_by ?? null,
        }),
      });
      if (!res.ok) throw new Error(await refusalOf(res));   // W1025
      const d = await res.json();
      // W338 — bearer-carrying open (a raw window.open 401s under auth)
      await openExport(`/api/v1/deliverables/${d.id}/export?format=${kind === 'presentation' ? 'slides' : 'html'}`);
    } catch (e: any) {
      setError(errorMessage(e));
    }
    setExporting('');
  };

  //  W1504 - every call of this journey served by the fallback, and whether the second confirmation was given for it
  const floorOnly = !!result?.no_model;
  const floorConfirmed = floorOnly && floorConfirmedFor !== null && floorConfirmedFor === (result?.journey_id ?? '');
  const floorUnconfirmed = floorOnly && !floorConfirmed;
  const establish = async () => {
    if (!result || !enterpriseName.trim()) return;   // W1254 - the name is asked before an enterprise is registered
    if (floorUnconfirmed) return;   // W1504 - nothing is registered from a journey no model wrote until it is confirmed
    setEstablishing(true);
    setBirthStages([]);
    setAlreadyEstablished(null);   // W1736
    const cands = result?.stage_5_model_simulate_rank?.candidates ?? [];
    const body = JSON.stringify({
      problem, domain, realm, entity_type: entityType,
      concept: result.phase_1_conceptualisation.concept,
      design: result.phase_2_design_development,
      commercialisation: result.phase_3_commercialisation,
      // W304 — the FULL journey record survives establishment (research · winning candidate ·
      // operational intelligence · stage verifications), not just the three blueprint phases.
      research: result?.stage_3_innovate_research ?? '',
      operations: result?.stage_7_operational_intelligence ?? '',
      selected_candidate: cands[0] ?? {},
      stage_verifications: result?.stage_verifications ?? {},
      // W668 - the server reads the candidate, the tie and the verifications from its own record of this journey
      journey_id: result?.journey_id ?? '',
      // W450 — the two-step path carries the journey's provenance too, so a floor-served field
      // becomes an honest pending state in the body instead of scaffold
      ai_provenance: (result as any)?.ai_provenance ?? {},
      //  W1261 - the confirmation the journey was sent with, for its own establishment of the same idea; never a later
      //  journey's, and not once the idea on the page has been changed
      adult_learners_confirmed: domain === 'education' && (establishAdult || (journeyAdult !== null && journeyAdult === problem)),
      //  W1504 - the second confirmation, given for this journey; true only when every call was served by the fallback
      floor_served_confirmed: floorConfirmed,
      ...(enterpriseName.trim() ? { name: enterpriseName.trim() } : {}),
    });
    //  W3315 (AP-16, P17.16; merged round G31) - the birth is read by lib/agui.ts's aguiPost, the one AG-UI client: the
    //  run is kept in the founder's own run log, a dropped connection resumes from the last event read (the request is
    //  never sent twice), and the stop ends the run. A stop says so and falls back to nothing.
    const ctl = new AbortController();
    establishStop.current = ctl;
    try {
      // §5 — watch the VSB being born: each SSE event reflects a REAL completed establishment step
      //  W1025 - a refusal by its reason; a 2xx with no stream is said as one (aguiPost's sentences)
      let complete: any = null;
      let failed = '';
      let started = false;   // the server opened the run: a failure after it is the run's, never retried by the fallback
      await aguiPost<any>('/api/v1/genesis/establish/stream', JSON.parse(body),
        ev => {
          if (!ev || typeof ev !== 'object') return;
          setBirthStages(s => [...s, { stage: ev.stage, label: ev.label, content: ev.content }]);
          if (ev.stage === 'complete' && ev.data) complete = ev.data;
        },
        () => undefined,
        why => { failed = why; },
        { signal: ctl.signal, onEvent: ev => { if (ev.type === 'RUN_STARTED') started = true; } },
      );
      establishStop.current = null;
      if (failed && started && !complete) {
        //  the run was the server's and it ended without its entity: said, and not sent again through the blocking
        //  door (the server's run may still hold the journey's claim, W1736)
        setError(`Establishment failed: ${asClause(failed)}.`);
        setEstablishing(false);
        return;
      }
      if (ctl.signal.aborted && !complete) {
        setError('Establishment stopped: the run was stopped here, so nothing is shown as established.');
        setEstablishing(false);
        return;
      }
      if (failed) throw new Error(failed);
      if (!complete) throw new Error('stream ended without completion');
      setVsb(complete);
    } catch {
      // fallback — the blocking establish (same machinery, no live stages). Ledger cluster 1:
      // an error body must NEVER render as a born VSB, and a failure must be VISIBLE.
      try {
        const res = await fetch('/api/v1/genesis/establish', {
          method: 'POST', headers: { 'Content-Type': 'application/json' }, body,
        });
        //  W1736 - a journey already established is answered with its entity (read from a copy of the body, held in
        //  its own variable); every other refusal is said as before
        const repeat = !res.ok && res.status === 409 && typeof res.clone === 'function'
          ? alreadyEstablishedOf(await bodyOrNull(res.clone())) : null;
        if (repeat) {
          setAlreadyEstablished(repeat);
        } else if (!res.ok) {
          const detail = bodyDetail(await bodyOrNull(res), '');   // W1012 - text, whatever its shape
          setError(`Establishment failed (HTTP ${res.status})${detail ? `: ${asClause(detail)}` : ''}.`);
        } else {
          setVsb(await res.json());
        }
      } catch {
        setError('Establishment failed — backend unreachable.');
      }
    }
    setEstablishing(false);
  };

  // §13 — generate the bespoke VSB IDBO Entity Repository (integrated Website · Web app · Phone app scaffold)
  const generateRepo = async () => {
    if (!vsb) return;
    setRepoBusy(true); setRepo(null);
    try {
      const res = await fetch(`/api/v1/vsb/${vsb.vsb_id}/repo`, { method: 'POST' });
      if (res.ok) setRepo(await res.json()); else setError(await refusalText(res));
    } catch { setError('Action failed — backend unreachable; nothing changed.'); }   // W344 — never a silent click
    setRepoBusy(false);
  };

  // §13 increment 2 — generate the integrated Website (real multi-page static HTML/CSS into the repo)
  const generateWebsite = async () => {
    if (!vsb) return;
    setSiteBusy(true); setSite(null);
    try {
      const res = await fetch(`/api/v1/vsb/${vsb.vsb_id}/website`, { method: 'POST' });
      if (res.ok) setSite(await res.json()); else setError(await refusalText(res));
    } catch { setError('Action failed — backend unreachable; nothing changed.'); }   // W344 — never a silent click
    setSiteBusy(false);
  };

  // §13 increment 3 — generate the interactive Web app (real client-side vanilla-JS app into the repo)
  const generateWebApp = async () => {
    if (!vsb) return;
    setWebappBusy(true); setWebapp(null);
    try {
      const res = await fetch(`/api/v1/vsb/${vsb.vsb_id}/webapp`, { method: 'POST' });
      if (res.ok) setWebapp(await res.json()); else setError(await refusalText(res));
    } catch { setError('Action failed — backend unreachable; nothing changed.'); }   // W344 — never a silent click
    setWebappBusy(false);
  };

  // §13 increment 4 — generate the Phone app (real installable PWA into the repo's mobile/)
  const generatePhoneApp = async () => {
    if (!vsb) return;
    setPwaBusy(true); setPwa(null);
    try {
      const res = await fetch(`/api/v1/vsb/${vsb.vsb_id}/mobile`, { method: 'POST' });
      if (res.ok) setPwa(await res.json()); else setError(await refusalText(res));
    } catch { setError('Action failed — backend unreachable; nothing changed.'); }   // W344 — never a silent click
    setPwaBusy(false);
  };

  // W669 (ledger v16 R3.3) - a refusal's detail is a string from some routes and an object from the review
  // gates ({error, clear_by}); an object was dropped and the founder shown only the status number.
  const refusalText = async (res: Response): Promise<string> => {
    const d = await bodyOrNull(res);
    const det = d?.detail;
    if (typeof det === 'string' && det) return det;
    //  W1013 - a field check (a list) by its field; it was said as "the server gave no reason"
    if (Array.isArray(det)) return bodyDetail(d, `Action failed (HTTP ${res.status}) and the server gave no reason.`);
    if (det && typeof det === 'object') {
      const parts = [det.error, det.reason, det.clear_by ? `Clear by: ${det.clear_by}` : ''].filter(x => typeof x === 'string' && x);
      if (parts.length) return parts.join(' ');
    }
    return `Action failed (HTTP ${res.status}) and the server gave no reason.`;
  };

  // §17.3 — assemble the Living Business System's on-demand Board Pack (DCS-registered)
  const generateBoardPack = async () => {
    if (!vsb) return;
    setPackBusy(true); setPack(null);
    try {
      const res = await fetch(`/api/v1/vsb/${vsb.vsb_id}/board-pack`, { method: 'POST' });
      if (res.ok) setPack(await res.json());
      else setError(await refusalText(res));   // W471, W669 — the server's reason, whatever its shape
    } catch { setError('Action failed — backend unreachable; nothing changed.'); }   // W344 — never a silent click
    setPackBusy(false);
  };

  // §17.4 Mode 3 — configure optional human review gates (genome-set) for the VSB
  const openGates = async () => {
    setGatesOpen(true);
    if (!vsb) return;
    try { setGates(await apiJson(`/api/v1/vsb/${vsb.vsb_id}/review-gates`)); } catch (e) { setError(`Could not load review gates — ${errorMessage(e)}`); }
  };
  const toggleGate = async (stageId: string) => {
    if (!vsb || !gates) return;
    const next = gates.stages.includes(stageId) ? gates.stages.filter(s => s !== stageId) : [...gates.stages, stageId];
    try {
      const res = await fetch(`/api/v1/vsb/${vsb.vsb_id}/review-gates`, {
        method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ stages: next }),
      });
      if (res.ok) setGates(await res.json()); else setError(await refusalText(res));
    } catch { setError('Action failed — backend unreachable; nothing changed.'); }   // W344
  };
  const decideGate = async (stage: string, decision: 'approve' | 'reject') => {
    setDecidingGate(null);
    if (!vsb) return;
    try {
      const res = await fetch(`/api/v1/vsb/${vsb.vsb_id}/review-gates/${stage}/decision`, {
        method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ decision }),
      });
      // Ledger cluster 1 — the Owner's gate decision must never silently no-op on a 4xx/5xx
      //  W1030 - the refusal's reason (it said the status alone, so a refused decision gave the Owner no reason)
      if (!res.ok) { setError(`Gate ${decision} failed (HTTP ${res.status}): ${await refusalText(res)}`); return; }
      const dj = await res.json();
      setEntityStatus({ status: dj.entity_status, basis: dj.entity_status_basis });
      //  W927 - the decision is recorded by now: a failed re-read is said as that, never as "nothing changed"
      try { setGates(await apiJson(`/api/v1/vsb/${vsb.vsb_id}/review-gates`)); }
      catch (e) { setError(`The decision was recorded, but the gates could not be read again — ${errorMessage(e)}`); }
    } catch { setError('Action failed — backend unreachable; nothing changed.'); }   // W344
  };

  //  W1242b - every call floor-served: the fallback's frames are folded, each heading behind its own toggle
  const fold = !!result?.no_model;
  //  W1242c - once an entity is established, the notice is the establishment's: it names the entity, where the
  //  journey's said none was registered
  const notice = vsb && 'no_model' in vsb ? vsb.no_model : result?.no_model;
  const phases = result ? [
    { key: 'phase1', n: 1, icon: Lightbulb, label: 'Conceptualisation',
      blurb: 'Understand → analyse → optimal solution concept',
      body: (
        <div className="space-y-5">
          {/* W479 — one gateway prompt headed by six lenses, not six engines (FU-121 / refutation 3) */}
          <Section icon={Brain} title="Cognitive lenses (one prompt, 6 lenses)" text={result.phase_1_conceptualisation.cognitive_cascade} fold={fold} />
          <Section icon={Eye} title="MJM Assessment" text={result.phase_1_conceptualisation.mjm_assessment} fold={fold} />
          {/* W1831 (G14; P5.10 clause 3): the heading is the concept stage's own, read from the one source */}
          <Section icon={Lightbulb} title={FACTS.CONCEPT_SECTIONS[1]} text={result.phase_1_conceptualisation.concept} highlight fold={fold} />
        </div>
      ) },
    { key: 'phase2', n: 2, icon: Layers, label: 'Design & Development',
      blurb: 'Concept → buildable solution design → a costed, checkable artefact',
      body: (
        <div className="space-y-5">
          <PlainText text={result.phase_2_design_development} fold={fold} />
          {/* P3.1 — this card is labelled Design & DEVELOPMENT and showed only the design body, while
              the field behind it (phase_2_design_development) carries only design too. §4.6 Develop now
              runs as its own stage and produces a costed bill of materials whose pass/fail is its own
              arithmetic, so the card shows it — with the VERDICT, because an artefact shown without
              whether it checks out is the thing this stage exists to stop. */}
          {result.stage_6_develop && (
            <div data-testid="genesis-develop">
              <p className="text-xs font-semibold text-accent-2 mb-2">§4.6 Develop — buildable artefact</p>
              <PlainText text={result.stage_6_develop} fold={fold} />
              {result.stage_verifications?.develop && (
                <p data-testid="genesis-develop-verdict" className="text-xs text-ink-muted mt-2 leading-relaxed">
                  {result.stage_verifications.develop.verified === true
                    ? 'The bill of materials CHECKS OUT: its line items sum to the total it states. '
                    : result.stage_verifications.develop.verified === false
                      ? 'The bill of materials DOES NOT CHECK OUT. '
                      : 'No pass or fail is claimed for this artefact. '}
                  {result.stage_verifications.develop.basis}
                </p>
              )}
            </div>
          )}
        </div>
      ) },
    { key: 'phase3', n: 3, icon: Rocket, label: 'Enterprise Commercialisation',
      blurb: 'Go-to-market + the user’s own living VSB',
      body: <PlainText text={result.phase_3_commercialisation} fold={fold} /> },
  ] : [];

  return (
    <div className="space-y-10 pb-24">
      <ReadFailures failures={readFailures} />
      <header>
        <p className="text-xs font-black uppercase tracking-[0.3em] text-accent-2 mb-2">
          Workstation IDBO · Offering 2 · Build an Enterprise
        </p>
        <h1 className="text-4xl @[640px]:text-5xl font-black tracking-tight text-ink uppercase italic">
          Genesis
        </h1>
        <p className="text-ink-muted font-bold mt-2 max-w-2xl leading-relaxed">
          One progressive, intelligently-autonomous workflow that takes a problem from
          <span className="text-accent-2"> Conceptualisation → Design &amp; Development → Commercialisation</span> —
          {/* W623 (FU-517, M1 v9 R2.0) — what the backend actually runs, as /genesis/status reports it */}
          {/* W2704 review 2 (an adviser demo) - the first lines of the page in plain words: "one MJM prompt" and "the
              gaas.v5 intent gate" read as noise to a visitor; the technical names stay on the result's own panels */}
          through one cognitive-lens prompt (six lenses), one prompt that weighs the concept, the journey's stage
          prompts and a check of what the request intends — a plan you can establish as a business of its own.
        </p>
      </header>

      {/* W2704 (an adviser demo) - the ideas Genesis has already turned into enterprises, reachable from here */}
      <GenesisIdeas />

      {/* the price of generating an entity, and that nothing is charged yet - in the server's words */}
      <GenerationPrice />
      <GenesisFreeList />

      {/* Whole-journey progress map (§4 / §9) — the full Concept→Commercialisation arc + where you are now.
          Each milestone lights from REAL state (no fabrication): described → explored → established →
          surfaces generated → operating. */}
      {(() => {
        const surfaces = !!(repo || site || webapp || pwa);
        const steps = [
          { id: 'describe',  label: 'Describe',     done: !!problem.trim(), hint: 'Your challenge / concept' },
          { id: 'explore',   label: 'Explore',      done: !!result,         hint: 'Conceptualise · Design · Commercialise' },
          // W646 (FU-681) — "living" stated a status on every registered entity; the hint prints the entity's own
          { id: 'establish', label: 'Establish',    done: !!vsb,            hint: vsb ? `Your VSB IDBO entity — ${vsb.status ?? 'status not returned'}` : 'Your VSB IDBO entity' },
          { id: 'deliver',   label: 'Deliver',      done: surfaces,         hint: 'Repo · Website · Web app · Phone app' },
          // W573 (M1 R2.0) — THIS TICKED THE MOMENT A REPO EXISTED. `!!vsb && surfaces` says a VSB
          // was established and files were generated; it says nothing about anything RUNNING, and
          // the entity's own record on the same page says autonomous cycles are off by default. So a
          // founder was told their enterprise was running, defending and improving itself because a
          // repository had been written. Operating is a fact the living roster reports, and the
          // entity carries it — the page simply never read it.
          { id: 'operate',   label: 'Operate',      done: !!vsb?.living?.autonomous_cycles,
            hint: vsb
              ? (vsb.living?.autonomous_cycles ? 'Run · defend · improve · grow'
                 : 'Not operating — the heartbeat’s Self-run lever is off')
              : 'Run · defend · improve · grow' },
        ];
        const currentIdx = steps.findIndex(s => !s.done);
        return (
          <div role="region" aria-label="Steps of the journey" tabIndex={0} className="flex items-stretch gap-2 overflow-x-auto pb-1">
            {steps.map((s, i) => {
              const isCurrent = i === currentIdx;
              return (
                <div key={s.id} className="flex items-center gap-2 shrink-0">
                  <div className={`px-3 py-2 rounded-xl border min-w-[112px] transition-all ${
                    s.done ? 'bg-accent-2/10 border-accent-2/30' : isCurrent ? 'bg-accent/10 border-accent/40' : 'bg-surface border-subtle'}`}>
                    <div className="flex items-center gap-1.5">
                      <span className={`w-4 h-4 rounded-full flex items-center justify-center text-xs font-black ${
                        s.done ? 'bg-highlight text-accent-ink' : isCurrent ? 'bg-accent text-accent-ink' : 'bg-surface-raised text-ink-muted'}`}>
                        {s.done ? '✓' : i + 1}
                      </span>
                      <span className={`text-xs font-semibold ${s.done ? 'text-accent-2' : isCurrent ? 'text-accent' : 'text-ink-muted'}`}>{s.label}</span>
                    </div>
                    <p className="text-xs text-ink-muted mt-1 leading-tight">{s.hint}</p>
                  </div>
                  {i < steps.length - 1 && <div className={`w-4 h-px ${s.done ? 'bg-highlight/40' : 'bg-surface-raised'}`} />}
                </div>
              );
            })}
          </div>
        );
      })()}

      {/* Stage rail — the §4 fine-resolution Concept → Commercialisation lifecycle the journey runs */}
      <Card className="p-6">
        <h3 className="text-xs font-semibold text-ink-muted mb-5">Concept → Commercialisation · fine-resolution lifecycle (§4)</h3>
        <div className="grid grid-cols-1 @[560px]:grid-cols-3 @[900px]:grid-cols-6 gap-3">
          {[
            { icon: Lightbulb,  key: 'concept',           label: 'Conceptualise',          desc: 'Six ways of looking at the idea → the best concept' },   // W2704 review 2 - plain words
            { icon: Eye,        key: 'research',          label: 'Innovate & Research',     desc: 'Best/latest approaches: science·tech·business·law' },
            { icon: Brain,      key: null,                label: 'Model · Simulate · Rank', desc: 'Candidate solutions compared' },
            { icon: Layers,     key: 'design',            label: 'Design & Development',    desc: 'Architecture, components, MVP scope' },
            { icon: ShieldCheck,key: 'operations',        label: 'Operational Intelligence',desc: 'Deliverability · compliance · operability (§11 screens it)' },
            { icon: Rocket,     key: 'commercialisation', label: 'Commercialise',           desc: 'GTM + revenue + VSB blueprint' },
          ].map(({ icon: Icon, key, label, desc }, i) => {
            const st = railState(key, result);
            const done = st.done;
            return (
              <div key={label} className={`p-4 rounded-2xl border transition-all ${done ? 'bg-accent-2/10 border-accent-2/20' : running ? 'bg-accent/10 border-accent/30 animate-pulse' : 'bg-surface border-subtle'}`}>
                <div className="flex items-center gap-2 mb-2">
                  <div className={`w-7 h-7 rounded-lg flex items-center justify-center ${done ? 'bg-accent-2/20' : 'bg-surface-raised'}`}>
                    <Icon size={12} className={done ? 'text-accent-2' : 'text-ink-muted'} />
                  </div>
                  <span className={`text-xs font-semibold ${done ? 'text-accent-2' : 'text-ink-muted'}`}>Stage {i + 1}</span>
                </div>
                <p className={`text-xs font-black mb-1 ${done ? 'text-ink' : 'text-ink-muted'}`}>{label}</p>
                <p className="text-xs text-ink-muted leading-relaxed">{desc}</p>
                {/* W573 (M1 R2.3) — what this stage actually did, with the journey's own basis behind
                    it. "ran" and "verified" are not the same claim and neither is "complete". */}
                {result && (
                  <span data-testid={`rail-state-${i + 1}`}
                        className={`inline-block mt-2 text-xs font-black uppercase px-1.5 py-0.5 rounded ${
                          st.label === 'verified' ? 'bg-ok/15 text-ok'
                          : st.label === 'ran' ? 'bg-info/15 text-info'
                          : st.label === 'not run' || st.label === 'not ranked' ? 'bg-warn/20 text-warn'
                          : 'bg-surface-raised text-ink-muted'}`}>
                    {st.label}
                  </span>
                )}
                {/* W1242b - the stage's reason is kept whole, in a disclosure: plain words first */}
                {result && (
                  <details className="mt-1">
                    <summary className="text-xs font-semibold text-ink-muted cursor-pointer select-none">details</summary>
                    <p data-testid={`rail-why-${i + 1}`} className="text-xs text-ink-muted mt-1 leading-relaxed">{st.why}</p>
                  </details>
                )}
              </div>
            );
          })}
        </div>
      </Card>

      {/* Input */}
      <Card className="p-8 space-y-7">
        <div>
          <label className="text-xs font-black uppercase tracking-[0.25em] text-ink-muted mb-2 block">Problem / Goal / Concept</label>
          <textarea
            value={problem}
            onChange={e => setProblem(e.target.value)}
            placeholder="Describe the problem to solve or the concept to commercialise. Genesis drives it end-to-end into your own VSB."
            rows={4}
            className="w-full bg-surface border border-subtle rounded-2xl p-4 text-sm text-ink placeholder:text-ink-muted focus:outline-none focus:border-accent-2/50 resize-none"
          />
          {/* W1253 - the idea typed here before is back in the box, and said so */}
          {/* W1254 - said once: when the page's memory put the same idea back, its own line says so, and this one
              is not said beside it */}
          {!(restoring && recalled?.idea === keptIdea) && <>
          {keptIdea && problem === keptIdea && !result && (
            <p role="status" data-testid="genesis-draft-restored" className="mt-2 text-xs text-info font-semibold leading-relaxed">
              What you typed here before is back in the box. It is kept in this browser tab until the journey runs. Run it
              when you are ready, or clear the box to start again.
            </p>
          )}
          </>}
          {seedWithheld && (
            <p role="status" data-testid="genesis-seed-withheld" className="mt-2 text-xs text-warn font-semibold leading-relaxed">
              The domain tool's answer was withheld, so this journey starts from your question only: {seedWithheld}
            </p>
          )}
          {/* §9 — multimodal input: attach your own data and/or dictate the challenge by voice */}
          <div className="mt-2 flex items-start gap-2 flex-wrap">
            <AttachDocument
              hint="bring your own data — research report, brief, dataset (read in-browser, stays with this request)"
              onText={block => setProblem(p => appendDocBlock(p, block))} />
            <DictateButton subject={domain} lang={getPrefs().dictationLanguage || getPrefs().language || 'en-US'} onTranscript={text => setProblem(p => (p ? p + ' ' : '') + text)} />
            <DescribeMedia onText={block => setProblem(p => appendDocBlock(p, block))} />
          </div>
        </div>
        <div className="grid grid-cols-1 @[440px]:grid-cols-2 gap-6">
          <div>
            <label className="text-xs font-black uppercase tracking-[0.25em] text-ink-muted mb-2 block">Realm</label>
            <div className="flex flex-wrap gap-2">
              {REALMS.map(r => (
                <button key={r} type="button" onClick={() => setRealm(r)}
                  className={`px-3 py-1.5 rounded-lg text-xs font-semibold transition-all ${realm === r ? 'bg-accent-2/20 text-accent-2 border border-accent-2/40' : 'bg-surface text-ink-muted border border-subtle hover:text-ink'}`}>{r}</button>
              ))}
            </div>
          </div>
          <div>
            <label className="text-xs font-black uppercase tracking-[0.25em] text-ink-muted mb-2 block">Domain</label>
            <div className="flex flex-wrap gap-2">
              {DOMAINS.map(d => (
                <button key={d} type="button" onClick={() => setDomain(d)} aria-pressed={domain === d}
                  className={`px-3 py-1.5 rounded-lg text-xs font-semibold transition-all ${domain === d ? 'bg-accent-2/20 text-accent-2 border border-accent-2/40' : 'bg-surface text-ink-muted border border-subtle hover:text-ink'}`}>{d}</button>
              ))}
            </div>
            {/* W1254 - no domain is chosen for the person: the one their own words point to is offered, to confirm */}
            {!domain && (
              <p data-testid="genesis-domain-said" className="text-xs text-ink-muted mt-2 leading-relaxed">
                {guess.domain ? (
                  <>
                    From your words ({guess.words.map(w => `"${w}"`).join(', ')}), this looks like {guess.label}.{' '}
                    <button type="button" data-testid="genesis-domain-confirm" onClick={() => setDomain(guess.domain ?? '')}
                      className="underline underline-offset-2 text-accent-2 font-bold">Choose {guess.label}</button>
                    {' '}to confirm it, or choose another domain above.
                  </>
                ) : 'No domain is chosen yet. Choose the one this idea belongs to.'}
              </p>
            )}
          </div>
        </div>
        {/* W1261 - for an education journey only: the person's confirmation, unticked until they tick it */}
        {domain === 'education' && (
          <AdultLearnersConfirm checked={adultLearners} onChange={setAdultLearners} doors={JOURNEY_DOOR} what="journey" testId="adult-learners" />
        )}
        {!['education', ...KEPT_DOMAINS].includes(domain) && <SendOutside key={domain} doors={JOURNEY_DOOR} />}
        <div>
          <label className="text-xs font-black uppercase tracking-[0.25em] text-ink-muted mb-2 block">Product (optional)</label>
          <div className="flex flex-wrap gap-2" data-testid="genesis-product-picker">
            {PRODUCTS.map(p => (
              <button key={p} type="button" onClick={() => setProduct(product === p ? null : p)} title={PRODUCT_LABELS[p]}
                className={`px-3 py-1.5 rounded-lg text-xs font-semibold transition-all ${product === p ? 'bg-accent-2/20 text-accent-2 border border-accent-2/40' : 'bg-surface text-ink-muted border border-subtle hover:text-ink'}`}>{p}</button>
            ))}
          </div>
          <p className="text-xs text-ink-muted mt-1">{product ? PRODUCT_LABELS[product] : 'None chosen — the journey records that no product was chosen.'}</p>
          {/* W628 (FU-537) — the choice is recorded with the journey and does not yet change how any stage runs */}
          <p data-testid="genesis-product-record-only" className="text-xs text-warn mt-1">Recorded only: the product is saved with this journey and its entity, but no stage runs differently by product yet.</p>
        </div>
        {/* W2327 (SC15, P10.24 cl 1) - stage 3 may read the founder's own evidence: one enquiry or dossier id, nothing else */}
        <div>
          <label htmlFor="genesis-evidence-id" className="text-xs font-black uppercase tracking-[0.25em] text-ink-muted mb-2 block">Your evidence (optional)</label>
          <input id="genesis-evidence-id" data-testid="genesis-evidence-id" value={evidenceId} maxLength={40}
            onChange={e => setEvidenceId(e.target.value)} placeholder="enq-… or dos-…"
            className="bg-surface border border-subtle rounded-lg text-xs text-ink px-3 py-2 w-56" />
          <p className="text-xs text-ink-muted mt-1">An enquiry or a dossier of your own from the Science hub. Stage 3 reads its verified list and cited sentences with their evidence cutoff; never a run, never your library.</p>
        </div>
        {/* §5 — one continuous workflow: optionally take the challenge all the way to a living VSB enterprise */}
        <div className="pt-2 flex flex-col @[560px]:flex-row @[560px]:items-end gap-3 flex-wrap">
          <label className="flex items-center gap-2 cursor-pointer select-none">
            <input type="checkbox" checked={establishOnComplete} onChange={e => setEstablishOnComplete(e.target.checked)}
              className="accent-highlight w-4 h-4" aria-label="Establish a VSB on completion" />
            <span className="text-xs font-semibold text-ink-muted">Establish a VSB on completion <span className="text-ink-muted normal-case">(one continuous workflow; the result says whether it is established or its body is still pending)</span></span>
          </label>
          {establishOnComplete && (
            <div>
              <label className="text-xs font-black uppercase tracking-[0.25em] text-ink-muted mb-1 block">Enterprise name <span className="normal-case tracking-normal text-ink-muted">(needed: the enterprise is registered under this name)</span></label>
              <input aria-label="Enterprise name" value={enterpriseName} onChange={e => setEnterpriseName(e.target.value)} maxLength={60}
                placeholder="Name your enterprise"
                className="bg-surface border border-subtle rounded-lg text-xs text-ink-secondary px-3 py-2 focus:outline-none focus:border-accent-2/50 w-56" />
            </div>
          )}
          {establishOnComplete && entityTypes.length > 0 && (
            <div>
              <label className="text-xs font-black uppercase tracking-[0.25em] text-ink-muted mb-1 block">Legal / economic form</label>
              <select aria-label="Legal / economic form" value={entityType} onChange={e => setEntityType(e.target.value)}
                className="bg-surface border border-subtle rounded-lg text-xs font-black uppercase text-ink-secondary px-3 py-2 focus:outline-none focus:border-accent-2/50">
                {entityTypes.map(t => <option key={t.id} value={t.id}>{t.name}</option>)}
              </select>
              {/* W1757 (M19) - the server's sentence beside the form */}
              {noCompanyFormed && <p data-testid="genesis-no-company-formed-first" className="text-xs text-ink-muted mt-1 max-w-md leading-relaxed">{noCompanyFormed}</p>}
            </div>
          )}
        </div>
        <div className="flex items-center gap-4 pt-2">
          <Button onClick={run} disabled={running || !problem.trim()} className="flex items-center gap-2 bg-highlight text-accent-ink">
            {running ? <Loader2 size={16} className="animate-spin" /> : <Sparkles size={16} />}
            {/* W2708 (an adviser demo) - plain words while it runs */}
            {running ? (establishOnComplete ? 'Concept → enterprise…' : 'Running the journey…')
                     : (establishOnComplete ? 'Launch Journey → Establish VSB' : 'Launch Genesis Journey')}
          </Button>
          {/* W1690 - beside the button: the journey's answer was set aside, because who is signed in changed while it was out */}
          {answerAside && <p role="status" className="text-warn text-xs font-bold leading-relaxed">{answerAside}</p>}
          {error && <p className="text-danger text-xs font-bold flex items-center gap-2"><AlertCircle size={14} /> {error}</p>}
          {/* W1736 (M19) - a repeat of a journey already established names the entity it made, with a link to it */}
          {alreadyEstablished && (
            <p role="status" data-testid="genesis-already-established" className="text-warn text-xs font-bold leading-relaxed">
              {alreadyEstablished.message}{' '}
              <button type="button" data-testid="genesis-already-established-open" className="underline text-accent-2"
                      onClick={() => navigate(`/vsb-cockpit?vsb=${encodeURIComponent(alreadyEstablished.vsb_id)}`)}>
                Open it →
              </button>
            </p>
          )}
        </div>
        {/* W1254 - BEFORE GENESIS STARTS: what the idea leaves out, the domain and the enterprise's name are asked here,
            and nothing is sent, and no enterprise is registered, until they are answered (the questions about the idea
            can be passed with "Go ahead anyway") */}
        {asking && (
          <div role="region" aria-label="Before Genesis starts" data-testid="genesis-asking"
            className="p-5 rounded-2xl border border-warn/30 bg-warn/5 space-y-4">
            <p data-testid="genesis-asking-said" className="text-sm font-bold text-warn leading-relaxed">
              {check.thin
                ? 'Your idea does not yet say enough for Genesis to plan from, so nothing has been sent and no enterprise has been registered. Answer the questions below, or go ahead anyway.'
                : 'Before Genesis starts, it needs what is listed below. Nothing has been sent and no enterprise has been registered.'}
            </p>
            {check.thin && (
              <>
                <p data-testid="genesis-asking-rule" className="text-xs text-ink-muted leading-relaxed">{IDEA_RULE}</p>
                <ol data-testid="genesis-questions" className="space-y-3">
                  {check.questions.map(q => (
                    <li key={q.key}>
                      <label className="text-xs font-bold text-ink block">
                        {q.ask}
                        <input aria-label={q.ask} value={answers[q.key] ?? ''} maxLength={300}
                          onChange={e => { const v = e.target.value; setAnswers(a => ({ ...a, [q.key]: v })); }}
                          className="mt-1 w-full bg-surface border border-subtle rounded-lg text-xs text-ink-secondary px-3 py-2 font-normal focus:outline-none focus:border-warn/50" />
                      </label>
                      <p className="text-xs text-ink-muted mt-1">{q.example}</p>
                    </li>
                  ))}
                </ol>
              </>
            )}
            {!domain && (
              <p data-testid="genesis-asking-domain" className="text-xs text-ink-secondary leading-relaxed">
                Choose the domain this idea belongs to, under Domain above.
                {guess.domain ? ` From your words, it looks like ${guess.label}.` : ''}
              </p>
            )}
            {needsName && (
              <p data-testid="genesis-asking-name" className="text-xs text-ink-secondary leading-relaxed">
                Type the enterprise&apos;s name in Enterprise name above. The enterprise is registered under that name, so the
                name is asked before anything is registered.
              </p>
            )}
            <div className="flex items-center gap-3 flex-wrap">
              <Button type="button" data-testid="genesis-asking-start" onClick={startAnswered}
                disabled={!domain || needsName || !answered} className="bg-highlight text-accent-ink text-xs">
                {check.thin ? 'Add my answers and start' : 'Start the journey'}
              </Button>
              {check.thin && (
                <Button type="button" data-testid="genesis-asking-anyway" onClick={goAheadAnyway} disabled={!domain || needsName}
                  variant="outline" className="text-xs border-subtle text-ink-secondary">Go ahead anyway</Button>
              )}
              <button type="button" data-testid="genesis-asking-close" onClick={() => setAsking(false)}
                className="text-xs font-bold text-ink-muted underline underline-offset-2">Back to my idea</button>
            </div>
            {(!domain || needsName || (check.thin && !answered)) && (
              <p data-testid="genesis-asking-needs" className="text-xs text-warn leading-relaxed">
                {[!domain ? 'Choose a domain first.' : '',
                  needsName ? 'Give the enterprise a name first.' : '',
                  check.thin && !answered ? 'Answer each question to add it to your idea, or go ahead anyway with what you have written so far.' : '',
                ].filter(Boolean).join(' ')}
              </p>
            )}
          </div>
        )}
      </Card>

      {/* W1254 - WHERE THE RESULT IS KEPT: said while the journey runs and once it is saved, with a link to it in My
          Work; on return, the last result (or a journey left running) is found in My Work and offered; "Start over"
          lets the idea, domain, name and result go */}
      {(here || before || (restoring && !!recalled?.idea)) && (() => {
        const when = (ts?: number) => (ts ? new Date(ts).toLocaleString() : 'an earlier visit');
        const said = here
          ? (here.state === 'running'
              ? 'Genesis is working on your journey. Your result will be saved in My Work as soon as it finishes, even if you go to another page in Workstation. If you reload or close this tab before then, it is not saved.'
              : here.state === 'saved' ? 'Your result is saved in My Work.'
              : 'Your result could not be saved in My Work, because this browser did not keep it. Export it below before you leave this page.')
          : before?.state === 'saved'
            ? `${before.away ? 'Your journey finished while you were away. Your result is saved in My Work' : 'Your last result is saved in My Work'}: "${before.title}", saved ${when(before.ts)}.`
          : before?.state === 'running'
            ? `A journey you started here at ${when(before.ts)} had not come back when you left this page, and its result is not in My Work yet. If you went to another page in Workstation, it is still running, and its result will be saved in My Work and shown here when it finishes. If the page was reloaded or closed, the result was not saved: run the journey again.`
          : before?.state === 'missing'
            ? 'Your last result is not in My Work any more: it may have been removed there. You can run the journey again.'
            : '';
        const linkId = here ? (here.state === 'not saved' ? '' : here.id) : before?.state === 'saved' ? before.id : '';
        const to = linkId ? `/my-work?item=${encodeURIComponent(linkId)}` : '/my-work';
        const linkText = here?.state === 'running' ? 'Open My Work' : linkId ? 'Open it in My Work' : 'Open My Work';
        return (
          <Card className="p-5 border-info/30 bg-info/5">
            <div role="status" data-testid="genesis-my-work" className="space-y-2">
              {said && <p data-testid="genesis-my-work-said" className="text-sm font-bold text-info leading-relaxed">{said}</p>}
              {restoring && !!recalled?.idea && !here && problem === recalled.idea && (
                <p data-testid="genesis-restored" className="text-xs text-ink-secondary leading-relaxed">
                  {(() => {
                    const also = [recalled?.domain && domain === recalled.domain ? 'domain' : '',
                                  recalled?.name && enterpriseName === recalled.name ? 'name' : ''].filter(Boolean);
                    return `What you typed here last time is back in the box${also.length ? `, with the ${also.join(' and ')} you chose` : ''}. `
                      + `To clear ${also.length ? 'them' : 'it'}, choose Start over.`;
                  })()}
                </p>
              )}
              <div className="flex items-center gap-4 flex-wrap">
                {(here?.state !== 'not saved') && (here || before) && (
                  <a href={to} data-testid="genesis-my-work-link" onClick={e => { e.preventDefault(); navigate(to); }}
                    className="text-xs font-black text-info underline underline-offset-2">{linkText}</a>
                )}
                {!here && before?.state === 'saved' && before.vsbId && (
                  <button type="button" data-testid="genesis-my-work-enterprise"
                    onClick={() => navigate(`/vsb-cockpit?vsb=${encodeURIComponent(before.vsbId ?? '')}`)}
                    className="text-xs font-black text-info underline underline-offset-2">Open its enterprise</button>
                )}
                {!running && (
                  <button type="button" data-testid="genesis-start-over" onClick={startOver}
                    className="text-xs font-bold text-ink-muted underline underline-offset-2">Start over</button>
                )}
              </div>
            </div>
          </Card>
        );
      })()}

      {/* Result */}
      {result && (
        <div className="space-y-4">
          {/* W1242b (the Owner's ruling of 2026-11-22) - NO MODEL ANSWERED: said first, in the route's own plain words:
              that the steps wrote nothing, what was saved, and how a model is added */}
          {notice && (
            <Card className="p-5 border-warn/40 bg-warn/5">
              <div role="status" data-testid="genesis-no-model" className="space-y-2">
                <p data-testid="genesis-no-model-said" className="text-sm font-bold text-warn leading-relaxed">{notice.said}</p>
                <p data-testid="genesis-no-model-saved" className="text-xs text-ink-secondary leading-relaxed">{notice.saved}</p>
                <p data-testid="genesis-no-model-how" className="text-xs text-ink-secondary leading-relaxed">{notice.how}</p>
              </div>
            </Card>
          )}
          {result.product_source && (
            <p className="text-xs text-ink-muted" data-testid="journey-product">
              Product: {result.product_label || result.product} — {result.product_source}
            </p>
          )}
          {/* §4.9 (W306) — take the journey out in any selectable live format */}
          <Card className="p-4 border-subtle flex items-center justify-between gap-3 flex-wrap">
            <p className="text-xs font-semibold text-ink-muted">Export the journey (§4.9) as a deliverable</p>
            <div className="flex items-center gap-2">
              <Button onClick={() => exportJourney('report')} disabled={!!exporting}
                className="flex items-center gap-2 bg-surface text-accent-2 text-xs">
                {exporting === 'report' ? <Loader2 size={12} className="animate-spin" /> : <FileText size={12} />} Report
              </Button>
              <Button onClick={() => exportJourney('presentation')} disabled={!!exporting}
                className="flex items-center gap-2 bg-surface text-accent text-xs">
                {exporting === 'presentation' ? <Loader2 size={12} className="animate-spin" /> : <Presentation size={12} />} Presentation
              </Button>
            </div>
          </Card>
          {/* W1242b - what served each call and the stage checks are kept whole, in one closed disclosure */}
          <details data-testid="genesis-technical-details" className="space-y-4">
            <summary className="text-xs font-semibold text-ink-muted cursor-pointer select-none">Details: what answered each call, and the stage checks</summary>
          {/* §6 × §10 (W436, v10 item 1a) — WHO SERVED THIS, above the results. The floor was
              disclosed on exactly one developer page while this journey showed a green "5/5
              verified" over floor-served output. The user must see what produced their result
              BEFORE they read the verification chips below it. */}
          {result.ai_provenance?.served_by && (
            <Card className={`p-4 ${provenanceMapBadge(result.ai_provenance.served_by, result.ai_provenance.any_external).cls.includes('amber') ? 'border-warn/30 bg-warn/5' : 'border-ok/20'}`}>
              <div className="flex items-center justify-between gap-3 flex-wrap">
                <h3 className="text-xs font-semibold text-ink-muted">What served this journey</h3>
                <span className="text-xs font-mono text-ink-muted">
                  {Object.entries(result.ai_provenance.served_by).map(([k, n]) => `${k} ×${n}`).join(' · ')}
                  {result.ai_provenance.any_external ? ' · external used' : ' · no external'}
                  {((result.ai_provenance as any).failed_calls || 0) > 0 && (
                    <span className="text-danger"> · {(result.ai_provenance as any).failed_calls} calls did not run</span>
                  )}
                </span>
              </div>
              {(result.ai_provenance.served_by['native'] || 0) > 0 && (
                <p className="text-xs text-warn font-semibold mt-1.5 leading-relaxed">
                  The deterministic native floor served {result.ai_provenance.served_by['native']} of
                  these calls — honest structured composition from your inputs, not generative model
                  reasoning. Run a local model (see /native-ai) for generative output.
                </p>
              )}
              {result.stages_note && (
                <p className="text-xs text-ink-muted font-semibold mt-1 leading-relaxed">{result.stages_note}</p>
              )}
            </Card>
          )}
          {/* W1825 (M45) - the journey's summary, stage by stage, as the server reads each stage back from its store */}
          {result.journey_id && <JourneySummary journeyId={result.journey_id} />}
          {/* §5 — each stage verified/tested/validated (real measured proxies).
              W436 — three states, honestly: verified (green) · not verified (amber) · NOT ASSESSABLE
              (slate — floor-served, where the proxies cannot fail and so prove nothing). */}
          {result.stage_verifications && (
            <Card className="p-4 border-ok/20">
              <div className="flex items-center justify-between gap-3 flex-wrap mb-2">
                <h3 className="text-xs font-semibold text-ink-muted flex items-center gap-2"><ShieldCheck size={13} className="text-ink-muted" /> Stage checks — coverage and structure proxies, not tests (§5)</h3>
                {result.stages_verified && (
                  // W460 — "0/0 verified" was green: emerald only when every ASSESSABLE stage verified
                  <span className={`text-xs font-black uppercase ${(() => { const [n, m] = String(result.stages_verified).split('/').map(Number); return m > 0 && n === m ? 'text-ok' : m === 0 ? 'text-ink-muted' : 'text-warn'; })()}`}>
                    {result.stages_verified} verified
                    {(result.stages_floor_served || 0) > 0 && (
                      <span className="text-ink-muted"> · {result.stages_floor_served} floor-served, not assessable</span>
                    )}
                  </span>
                )}
              </div>
              <div className="flex flex-wrap gap-2">
                {Object.entries(result.stage_verifications).map(([stage, v]) => (
                  <span key={stage} title={v.verified === null ? (v.basis || 'not assessable — floor-served') : `score ${v.score} · sections ${v.sections_present}`}
                    className={`text-xs font-black uppercase px-2 py-1 rounded ${v.verified === null ? 'bg-surface-raised text-ink-muted' : v.verified ? 'bg-ok/15 text-ok' : 'bg-warn/15 text-warn'}`}>
                    {v.verified === null ? '—' : v.verified ? '✓' : '⚠'} {stage} · {/* W631 (FU-551) — no percentage on a stage the backend calls not assessable */}{v.verified === null ? 'n/a' : `${Math.round(v.score * 100)}%`}
                  </span>
                ))}
              </div>
            </Card>
          )}
          </details>
          {phases.map(p => (
            <Card key={p.key} className="p-0 overflow-hidden border-slate-800/80">
              <button type="button" onClick={() => setOpen(open === p.key ? '' : p.key)}
                className="w-full flex items-center justify-between p-5 text-left hover:bg-surface-raised/30 transition-all">
                <div className="flex items-center gap-3">
                  <div className="w-8 h-8 rounded-xl bg-accent-2/10 flex items-center justify-center"><p.icon size={14} className="text-accent-2" /></div>
                  <div>
                    <p className="font-black text-ink text-sm">Phase {p.n} · {p.label}</p>
                    <p className="text-xs font-bold uppercase text-ink-muted mt-0.5">{p.blurb}</p>
                  </div>
                </div>
                {open === p.key ? <ChevronUp size={14} className="text-ink-muted" /> : <ChevronDown size={14} className="text-ink-muted" />}
              </button>
              {open === p.key && <div className="px-5 pb-6 border-t border-slate-800/50 pt-4">{p.body}</div>}
            </Card>
          ))}

          {/* §4.3 — Innovate & Research: best/latest approaches across science·tech·business·ops·law */}
          {result.stage_3_innovate_research && (
            <Card className="p-5 border-subtle">
              <div className="flex items-center gap-2 mb-2">
                <Eye size={15} className="text-accent" />
                <h3 className="text-xs font-semibold text-accent">Innovate &amp; Research (§4.3)</h3>
              </div>
              {/* W800 (FU-981, ledger v17 R2[1]) - the subtitle follows what served the stage. It promised the
                  best and latest approaches across five fields over a frame the floor built from the founder's
                  own words. */}
              <p data-testid="genesis-research-subtitle" className="text-xs text-ink-muted mb-2">
                {result.stage_verifications?.research?.floor_served === true
                  ? 'The structured floor served this stage, not a model: what follows is a frame built from your own words under the requested headings. No approach was found, researched or compared.'
                  : 'Best & latest approaches + innovative options across science · technology · business · operations · law — feeding the candidate solutions below.'}
              </p>
              {/* W2300 (SC01, P10.1 cl 5) - beside the stage, in the server's words: no retrieval, no evidence cutoff */}
              {result.research_basis && <p data-testid="genesis-research-basis" className="text-xs text-warn mb-2">{result.research_basis}</p>}
              {/* W2327 (SC15, P10.24 cl 1) - the founder's own evidence beside the stage, in the records' own words */}
              {result.research_evidence && (
                <div data-testid="genesis-research-evidence" className="mb-3 border border-subtle rounded-lg p-2 bg-surface">
                  <p data-testid="genesis-research-evidence-cutoff" className="text-xs text-ink">Evidence cutoff: {result.research_evidence.evidence_cutoff}</p>
                  <ul className="mt-1 space-y-1">
                    {result.research_evidence.cited_sentences.map((s, i) => (
                      <li key={`s${i}`} data-testid="genesis-research-evidence-sentence" className="text-xs text-ink">{s.sentence}</li>
                    ))}
                  </ul>
                  <ul className="mt-1 space-y-1">
                    {result.research_evidence.verified.map(v => (
                      <li key={v.source_id} data-testid="genesis-research-evidence-reference" className="text-xs text-ink-muted">
                        {(v.title || v.source_id) + (v.levels.length ? ` (${v.levels.join('; ')})` : '')}
                      </li>
                    ))}
                  </ul>
                </div>
              )}
              <PlainText text={result.stage_3_innovate_research} fold={fold} />
            </Card>
          )}

          {/* §4.5 — Model · Simulate · Optimise · Rank: candidate solutions evidence-ranked, best selected */}
          {result.stage_5_model_simulate_rank && (
            <Card className="p-5 border-accent/30 bg-accent/5">
              <div className="flex items-center gap-2 mb-1">
                <Layers size={15} className="text-accent" />
                <h3 className="text-xs font-semibold text-accent">Model · Simulate · Optimise · Rank (§4.5)</h3>
              </div>
              <details data-testid="rank-method-details" className="mb-3">
                <summary className="text-xs font-semibold text-ink-muted cursor-pointer select-none">Details: how the candidates were compared</summary>
                <p className="text-xs text-ink-muted mt-1">{result.stage_5_model_simulate_rank.method}</p>
              </details>
              {/* W436 (v10 item 1d) — when the three "alternatives" came back IDENTICAL, ranking
                  them is a comparison that never happened. W434 put the disclosure in the payload;
                  this renders it IN PLACE OF the ranked cards, which would otherwise imply three
                  distinct options were weighed. */}
              {result.stage_5_model_simulate_rank.candidates_are_alternatives === false ? (
                <div role="status" data-testid="rank-not-alternatives" className="p-3 rounded-xl border border-warn/30 bg-warn/5 mb-2">
                  <p className="text-xs font-bold text-warn leading-relaxed">
                    {result.stage_5_model_simulate_rank.comparison_note ||
                      'All candidates returned identical text — no comparison was possible, so no ranking is shown.'}
                  </p>
                </div>
              ) : (
              <div className="space-y-2">
                {result.stage_5_model_simulate_rank.candidates.map(c => {
                  const isWin = c.id === result.stage_5_model_simulate_rank!.selected;
                  return (
                    <div key={c.id} data-testid={`rank-candidate-${c.id}`} className={`p-3 rounded-xl border ${isWin ? 'border-accent/50 bg-accent/10' : 'border-subtle bg-overlay'}`}>
                      <div className="flex items-center justify-between gap-2">
                        <div className="flex items-center gap-2 min-w-0">
                          <span className={`text-xs font-black w-5 h-5 rounded-full flex items-center justify-center ${isWin ? 'bg-accent text-accent-ink' : 'bg-surface-raised text-ink-muted'}`}>{c.rank}</span>
                          <span className="text-xs font-black text-ink uppercase tracking-wide truncate">{c.id}</span>
                          {isWin && <span data-testid="rank-selected" className="text-xs font-black uppercase px-1.5 py-0.5 rounded bg-accent/20 text-accent shrink-0">selected</span>}
                          {/* W485 — a vetoed candidate is SHOWN as vetoed. The page used to print the veto
                              sentence while chipping the same candidate 'selected' and carrying it into Design. */}
                          {(result.stage_5_model_simulate_rank!.vetoed || []).includes(c.id) &&
                            <span data-testid="rank-vetoed" className="text-xs font-black uppercase px-1.5 py-0.5 rounded bg-danger/20 text-danger shrink-0"
                              title="§11 screen FAIL — this candidate cannot be selected">vetoed</span>}
                        </div>
                        <span className="text-xs font-mono text-ink-muted shrink-0" title={`coverage ${c.coverage} · specificity ${c.specificity} · structure ${c.structure}`}>
                          score {c.score}
                          {/* §4.5 (W305) — the ranking's simulated-evidence component, declared */}
                          {/* W635 (FU-574) — shown only when a simulation produced one; the tooltip reads the record */}
                          {(c as any).simulation_score != null && (
                            <span className="text-accent ml-1" title={(c as any).simulation_score_basis ?? 'forward-simulated through the owned digital-twin pattern (declared weights 60/40)'}>· sim {(c as any).simulation_score}</span>
                          )}
                        </span>
                      </div>
                      <p className="text-xs text-ink-muted mt-1 leading-snug">{c.framing}</p>
                    </div>
                  );
                })}
              </div>
              )}
              <p data-testid="rank-selection-basis" className="text-xs text-ink-muted mt-2">
                {result.stage_5_model_simulate_rank.selection_basis}
                {result.stage_5_model_simulate_rank.blocked_by_screen
                  ? " — nothing is carried into Design: the journey stops here."
                  : result.stage_5_model_simulate_rank.candidates_are_alternatives === false
                    ? " — that one text is carried into Design; nothing was chosen over anything."
                    : " — the winner is carried into Design."}
              </p>
              {/* W485 (ledger v5 R1.3) — every candidate vetoed means the journey STOPPED. Said where the
                  reader is, not only in the payload. */}
              {result.stage_5_model_simulate_rank.blocked_by_screen && (
                <div role="status" data-testid="rank-blocked" className="mt-2 p-3 rounded-xl border border-danger/40 bg-danger/5">
                  <p className="text-xs font-semibold text-danger mb-1">Blocked by the §11 screen</p>
                  <p className="text-xs font-bold text-ink-secondary leading-relaxed">
                    {result.stage_5_model_simulate_rank.blocked_reason
                      || 'Every candidate was vetoed, so no approach was selected.'}
                  </p>
                </div>
              )}
              {/* W436 (v10 item 1b) — what this ranking measured and what it honestly could not,
                  rendered beside the scores rather than left in the payload. */}
              <details data-testid="rank-measured-details" className="mt-1.5">
                <summary className="text-xs font-semibold text-ink-muted cursor-pointer select-none">Details: what this comparison measured</summary>
              {result.stage_5_model_simulate_rank.honesty && (
                <p className="text-xs text-ink-muted mt-1.5 leading-relaxed">{result.stage_5_model_simulate_rank.honesty}</p>
              )}
              {result.stage_5_model_simulate_rank.criteria_not_measured && (
                <p className="text-xs text-ink-muted mt-1 leading-relaxed">
                  Not measured at selection time:{' '}
                  {Object.entries(result.stage_5_model_simulate_rank.criteria_not_measured)
                    .map(([k, why]) => `${k} (${why})`).join(' · ')}.
                </p>
              )}
              </details>
            </Card>
          )}

          {/* §4.7 — Enhance via Operational Intelligence: deliverability · compliance · operability */}
          {result.stage_7_operational_intelligence && (
            <Card className="p-5 border-subtle">
              <div className="flex items-center gap-2 mb-2">
                <ShieldCheck size={15} className="text-accent" />
                <h3 className="text-xs font-semibold text-accent">Operational Intelligence (§4.7)</h3>
              </div>
              <p data-testid="genesis-operations-subtitle" className="text-xs text-ink-muted mb-2">
                {result.stage_verifications?.operations?.floor_served === true
                  ? 'The structured floor served this stage, not a model: the headings below name deliverability, compliance and operability, and nothing under them assessed any of the three.'
                  : 'Addresses deliverability, compliance (legal · regulatory · EHS · Sharia · ethical) and operability before commercialisation.'}
                {' '}The §11 screen below reads the design and commercialisation text — a keyword and vocabulary screen, not a certification.
              </p>
              <PlainText text={result.stage_7_operational_intelligence} fold={fold} />
            </Card>
          )}

          <Card className="p-6 border-accent-2/30 bg-accent-2/5">
            <div className="flex items-center gap-3 mb-3">
              <ShieldCheck size={18} className="text-accent-2" />
              {/* W623 (FU-534) — the heading names what the journey produced, not a sovereign enterprise it may not have */}
              <h3 className="font-black text-accent-2 uppercase tracking-widest text-sm" data-testid="journey-complete-heading">
                {(result as any).status === 'blocked_by_screen' ? 'Journey Stopped — vetoed by the §11 screen'
                  /* W633 (FU-562) — a body still pending is registered, not established */
                  : (result as any).enterprise_established && Object.values(((result as any).established_vsb?.body_pending) || {}).some(Boolean) ? 'Enterprise Registered — body pending'
                  : (result as any).enterprise_established ? 'Journey Complete — Enterprise Established'
                  : 'Journey Complete — Record Only (no enterprise established)'}
              </h3>
            </div>
            <p className="text-sm text-ink-secondary leading-relaxed">{result.deliverable}</p>
            {/* W1242b - the calls, the intent gate and the quality chips are kept whole, in one closed disclosure */}
            <details data-testid="genesis-journey-details" className="mt-4">
              <summary className="text-xs font-semibold text-ink-muted cursor-pointer select-none">Details: the calls this journey made, the intent gate and the quality checks</summary>
            {result.engines_used_basis && (
              <p className="text-xs text-ink-muted leading-relaxed mt-4" data-testid="journey-engines-basis">{result.engines_used_basis}</p>
            )}
            <div className="flex flex-wrap items-center gap-2 mt-4">
              {result.engines_used.map(e => (
                <span key={e} className="px-2 py-0.5 rounded-md bg-accent-2/10 text-accent-2 text-xs font-black uppercase tracking-wider">{e}</span>
              ))}
            </div>
            {/* P3.30 (ledger v13 R2[1]) — the chips name the CALLS this journey made. On an all-floor journey they read
                as six lenses and MJM having reasoned. What served the journey's calls is read from the journey's
                own provenance and said beneath the chips. */}
            {(() => {
              const sb = result.ai_provenance?.served_by;
              const served = sb ? Object.keys(sb).filter(k => Number(sb[k] ?? 0) > 0) : [];
              const floorCalls = sb ? Number(sb['native'] ?? 0) : 0;
              return (
                <p className="text-xs text-ink-muted mt-2 leading-relaxed" data-testid="engines-used-basis">
                  {served.length === 0
                    ? 'These are the calls this journey made. What served them was not returned with it.'
                    : served.every(k => k === 'native')
                      ? `These are the calls this journey made, not engines that reasoned: all ${floorCalls} of its AI calls were served by the deterministic floor, which answers each with a structured frame. gaas.v5 is the intent gate.`
                      : floorCalls > 0
                        ? `These are the calls this journey made. ${floorCalls} of its AI calls were served by the deterministic floor (a structured frame); the rest by ${served.filter(k => k !== 'native').join(', ')}. gaas.v5 is the intent gate.`
                        : `These are the calls this journey made, served by ${served.join(', ')}. gaas.v5 is the intent gate.`}
                </p>
              );
            })()}
            {/* W494 (FU-130 refutation) — same verdict, same omission: this gate saw the intent and
                the domain, not the journey's content. */}
            <p className="text-xs font-mono text-ink-muted mt-3" data-testid="journey-intent-gate"
               title={result.governance.scope}>
              intent gate: {result.governance.status}
              {result.governance.content_screened === false ? ' · content not screened' : ''}
              {' · '}checkpoint {result.governance.checkpoint ?? '—'}
            </p>
            {/* Continual operational delivery within the living QMS — §10 bar + §8 organism */}
            {result.quality_assurance?.quality && (
              <div className="flex flex-wrap items-center gap-2 mt-2">
                {/* §10 (W436, v10 item 1b) — the OLD tooltip listed all 16 bar names under a green
                    PASS badge, beside a payload recording six of them as met:null. Now mirrors
                    Deliverables.tsx exactly: measured vs attested vs not-measured, stated apart. */}
                {(() => { const c = qmsChip(result.quality_assurance.quality, 'Living-QMS gate:'); return c && (
                  <span className={`text-xs font-black uppercase px-2 py-0.5 rounded ${c.cls}`}
                    title={`${c.title}
§10 Solution-Quality Bar — ${result.quality_assurance.quality.bar_measured?.summary ?? 'per-criterion breakdown unavailable'}
MEASURED by this gate, of the bar's sixteen: ${(result.quality_assurance.quality.bar_measured?.measured_criteria || []).join(' · ') || 'none'}
STRUCTURE EVIDENCE (not a bar criterion): ${result.quality_assurance.quality.bar_measured?.gate_measurements_summary ?? 'not recorded on this run'}
ATTESTED by the journey (a claim about a run, not a measurement): ${(result.quality_assurance.quality.bar_measured?.attested_criteria || []).join(' · ') || 'none'}
The full 16: ${(result.quality_assurance.quality.bar || []).join(' · ')}${result.quality_assurance.quality.quality_record_hash ? `
Document-controlled under the QMS (DCMS) · record ${result.quality_assurance.quality.quality_record_hash.slice(0, 16)}…` : ''}`}>
                    {c.label}
                  </span>
                ); })()}
                {/* W1257 - the quality bar in plain words; its "§10 bar:" chip is a technical label */}
                {(() => { const plain = qualityBarPlain(result.quality_assurance.quality.bar_measured); return plain && (
                  <p data-testid="journey-quality-plain" className="w-full text-xs text-ink-secondary leading-relaxed">{plain}</p>
                ); })()}
                {result.quality_assurance.quality.bar_measured && (
                  <Technical>
                  <span className="text-xs font-black uppercase px-2 py-0.5 rounded bg-slate-700/40 text-ink-secondary"
                    title="§10 — measured: this gate computed it. attested: the journey asserted it from its own run. not measured: nothing established it.">
                    §10 bar: {result.quality_assurance.quality.bar_measured.summary
                      ?? `${result.quality_assurance.quality.bar_measured.measured} of 16 measured`}
                  </span>
                  </Technical>
                )}
                {result.quality_assurance.biomimetic?.immune && (
                  <span className="text-xs font-black uppercase px-2 py-0.5 rounded bg-violet-500/15 text-violet-300"
                    title={layerTitle(result.quality_assurance.biomimetic)}>
                    organism: immune {immuneReading(result.quality_assurance.biomimetic.immune)} · {result.quality_assurance.biomimetic.circadian}
                  </span>
                )}
                {result.quality_assurance.quality?.compliance && (
                  (() => { const _c = complianceChip(result.quality_assurance.quality.compliance); return (
                    <span className={`text-xs font-black uppercase px-2 py-0.5 rounded ${_c.cls}`} title={_c.title}>
                      {_c.label}
                    </span>); })()
                )}
                {/* W460 — a screen that raised (or never ran) used to render nothing at all */}
                {result.quality_assurance.quality && !result.quality_assurance.quality.compliance && (
                  <span className="text-xs font-black uppercase px-2 py-0.5 rounded bg-surface-raised text-ink-muted"
                    title={result.quality_assurance.quality.compliance_error ? `§11 screen raised: ${result.quality_assurance.quality.compliance_error}` : '§11 did not screen this run'}>
                    compliance: not screened
                  </span>
                )}
              </div>
            )}
            </details>

            <div className="mt-5 pt-4 border-t border-accent-2/20">
              <p className="text-xs font-semibold text-ink-muted mb-3">
                Deliver the outcome — generate the living Enterprise IDBO
              </p>
              {!vsb ? (
                <div className="space-y-3">
                  {/* §2 — select the VSB's legal / economic form at generation */}
                  {entityTypes.length > 0 && (
                    <div>
                      <label className="text-xs font-black uppercase tracking-[0.25em] text-ink-muted mb-1.5 block">Legal / economic form</label>
                      <select aria-label="Legal / economic form" value={entityType} onChange={e => setEntityType(e.target.value)}
                        className="w-full @[480px]:w-auto bg-surface border border-subtle rounded-lg text-xs font-black uppercase text-ink-secondary px-3 py-2 focus:outline-none focus:border-accent-2/50">
                        {entityTypes.map(t => <option key={t.id} value={t.id}>{t.name}</option>)}
                      </select>
                      <p className="text-xs text-ink-muted mt-1">{entityTypes.find(t => t.id === entityType)?.description}</p>
                      {/* W1757 (M19) - the server's sentence beside the form, never typed here */}
                      {noCompanyFormed && <p data-testid="genesis-no-company-formed" className="text-xs text-ink-muted mt-1 leading-relaxed">{noCompanyFormed}</p>}
                    </div>
                  )}
                  {/* W485 (refutation) — THE ONE CONTROL THAT CREATES THE ENTERPRISE honours the veto.
                      The page showed the veto and the payload said blocked, while this button still
                      POSTed the vetoed candidate and a living VSB was born from it. The server refuses
                      it too (409); this says so before the click rather than after. */}
                  {/* W1254 - the name is asked before the enterprise is registered: it was asked only after, on a card
                      that said the body was pending */}
                  {result.status !== 'blocked_by_screen' && (
                    <div>
                      <label className="text-xs font-black uppercase tracking-[0.25em] text-ink-muted mb-1.5 block">
                        Name for the enterprise
                        <input aria-label="Name for the enterprise" value={enterpriseName} maxLength={60}
                          onChange={e => setEnterpriseName(e.target.value)} placeholder="The name it is registered under"
                          className="mt-1 w-full @[480px]:w-72 block bg-surface border border-subtle rounded-lg text-xs text-ink-secondary px-3 py-2 normal-case tracking-normal font-normal focus:outline-none focus:border-accent-2/50" />
                      </label>
                      {!enterpriseName.trim() && (
                        <p data-testid="genesis-establish-name-needed" className="text-xs text-warn mt-1 leading-relaxed">
                          Give the enterprise a name first. It is registered under that name, so the name is asked before
                          anything is registered.
                        </p>
                      )}
                    </div>
                  )}
                  {/* W1504 (R9-07) - a journey no model wrote is established only on a second confirmation, asked
                      here in plain words before the button; the server refuses it without (409) */}
                  {result.status !== 'blocked_by_screen' && floorOnly && (
                    <div role="group" aria-label="Establish although no model wrote this" data-testid="genesis-floor-confirm"
                      className="p-3 rounded-xl border border-warn/30 bg-warn/5 space-y-2">
                      {(result as any).established_vsb?.needs_confirmation && (
                        <p data-testid="genesis-floor-confirm-not-registered" className="text-xs text-warn leading-relaxed">
                          It was not registered on completion: an enterprise is established from a journey no model wrote
                          only after this second confirmation.
                        </p>
                      )}
                      <p data-testid="genesis-floor-confirm-said" className="text-xs font-bold text-warn leading-relaxed">
                        No AI model wrote any of this journey. Every step above is the fallback, which repeats your own
                        words under its headings.
                      </p>
                      <p data-testid="genesis-floor-confirm-what" className="text-xs text-ink-secondary leading-relaxed">
                        An enterprise established from it keeps only your own words, registered with its body pending: the
                        sections a model would write wait for one. So establishing it asks you to confirm a second time.
                      </p>
                      <label className="flex items-start gap-2 cursor-pointer select-none">
                        <input type="checkbox" checked={floorConfirmed} className="accent-highlight w-4 h-4 mt-0.5"
                          aria-label="I understand that no AI model wrote any of this, and I want to establish the enterprise anyway"
                          onChange={e => setFloorConfirmedFor(e.target.checked ? (result.journey_id ?? '') : null)} />
                        <span className="text-xs text-ink-secondary leading-relaxed">
                          I understand that no AI model wrote any of this, and I want to establish the enterprise anyway.
                        </span>
                      </label>
                      {!floorConfirmed && (
                        <p data-testid="genesis-floor-confirm-needed" className="text-xs text-warn leading-relaxed">
                          Tick the box to establish it. Nothing is registered until you do.
                        </p>
                      )}
                    </div>
                  )}
                  {!vsb && <RunKept />}
                  {domain === 'education' && (
                    <AdultLearnersConfirm checked={establishAdult} onChange={setEstablishAdult} doors={ESTABLISH_DOOR} testId="establish-adult-learners" />
                  )}
                  {!['education', ...KEPT_DOMAINS].includes(domain) && <SendOutside key={domain} doors={ESTABLISH_DOOR} testId="send-outside-establish" />}
                  <Button onClick={establish}
                    disabled={establishing || result.status === 'blocked_by_screen' || !enterpriseName.trim() || floorUnconfirmed}
                    title={result.status === 'blocked_by_screen'
                      ? 'Blocked by the §11 screen — every candidate was vetoed, so there is no approach to establish'
                      : undefined}
                    className="flex items-center gap-2 bg-highlight text-accent-ink">
                    {establishing ? <Loader2 size={16} className="animate-spin" /> : <Rocket size={16} />}
                    {result.status === 'blocked_by_screen'
                      ? 'Blocked — nothing to establish'
                      : establishing ? 'Establishing VSB…' : 'Establish VSB IDBO Entity'}
                  </Button>
                  {establishing && (
                    <Button type="button" onClick={() => establishStop.current?.abort()} aria-label="Stop the run"
                            className="flex items-center gap-2 bg-surface text-ink border border-subtle">
                      <Square size={14} fill="currentColor" /> Stop
                    </Button>
                  )}
                  {result.status === 'blocked_by_screen' && (
                    <p className="text-xs text-danger mt-1 font-bold" data-testid="establish-blocked">
                      Every candidate was vetoed by the §11 screen, so no approach was selected and no
                      enterprise can be established from this journey.
                    </p>
                  )}
                  {birthStages.length > 0 && (
                    <div className="mt-3 p-3 rounded-2xl bg-overlay border border-subtle space-y-1.5">
                      <p className="text-xs font-black uppercase tracking-[0.25em] text-ink-muted">The VSB being born — live</p>
                      {birthStages.map((s, i) => (
                        <div key={`${s.stage}-${i}`} className="flex items-start gap-2">
                          <span className={`mt-1 w-1.5 h-1.5 rounded-full shrink-0 ${s.stage === 'complete' ? 'bg-emerald-400' : 'bg-highlight'}`} />
                          <p className="text-xs text-ink-secondary leading-snug">
                            <span className="font-black uppercase tracking-widest text-ink-muted">{s.label}</span>
                            <span className="text-ink-muted"> — {plainAnswer(s.content)}</span>
                          </p>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              ) : (
                <div className="p-4 rounded-2xl bg-overlay border border-subtle">
                  <div className="flex items-center gap-2 mb-1">
                    <ShieldCheck size={14} className="text-ink-muted" />
                    <p className="font-black text-ink text-sm">{vsb.name}</p>
                    {vsb.name_pending && <span className="text-xs font-semibold px-1.5 py-0.5 rounded bg-warn/15 text-warn" title="a working slug from your own words — not a chosen name">working name — pending yours</span>}
                  </div>
                  {/* W450 (P1.2) — no name could be composed on the floor: the founder names it, then the body ships */}
                  {vsb.name_pending && (
                    <div className="mt-2 p-3 rounded-xl bg-warn/5 border border-warn/20">
                      <p className="text-xs text-warn leading-snug">
                        The owned model could not compose a name, so nothing has shipped under one. Name the enterprise and its body ships{vsb.initial_ship?.deferred ? ' now' : ''}.
                      </p>
                      <div className="flex gap-2 mt-2">
                        <input aria-label="Enterprise name" value={enterpriseName} onChange={e => setEnterpriseName(e.target.value)} maxLength={60}
                          placeholder="Name your enterprise" className="flex-1 bg-surface border border-subtle rounded-lg text-xs text-ink-secondary px-3 py-1.5 focus:outline-none focus:border-warn/50" />
                        <Button onClick={nameEnterprise} disabled={naming || !enterpriseName.trim()} className="bg-surface text-warn text-xs">
                          {naming ? <Loader2 size={12} className="animate-spin" /> : 'Name & ship'}
                        </Button>
                      </div>
                    </div>
                  )}
                  {vsb.body_pending && Object.values(vsb.body_pending).some(Boolean) && (
                    <p className="text-xs text-warn mt-1" data-testid="genesis-vsb-pending">
                      Pending the owned model: {Object.entries(vsb.body_pending).filter(([, v]) => v).map(([k]) => k).join(' · ')} — the body ships the founder's words plus an honest pending state, never floor scaffold.
                      {' '}The deterministic floor served these stages; their text is not this enterprise's own.{' '}
                      <button type="button" data-testid="genesis-vsb-write-sections" className="underline text-warn"
                              onClick={() => navigate(`/vsb-cockpit?vsb=${encodeURIComponent(vsb.vsb_id)}`)}>
                        Write these sections in the Cockpit →
                      </button>
                    </p>
                  )}
                  {/* W496 (FU-100) - "operational" was a LITERAL here, printed over entities with four
                      body sections pending, a failed first compliance screen and Self-run off. The
                      backend now derives the status from those facts and sends its basis. */}
                  <p className="text-xs text-ink-muted font-mono" data-testid="genesis-vsb-status">
                    {/* W505 (FU-158, S3.19) — the gate screened the establish INTENT and domain, never the
                        enterprise's content, so a bare "governance allowed" sat beside a failed compliance
                        screen and read as a clearance. The strip above this page's result already says so;
                        this line did not. */}
                    {vsb.vsb_id} · {vsb.status ?? 'status not reported'} · intent gate {vsb.governance?.status ?? 'not reported'}
                    {vsb.governance?.content_screened === false ? ' (the intent only — not this enterprise\'s content)' : ''}
                  </p>
                  {vsb.status_basis ? (
                    <p className="text-xs text-ink-muted mt-1" data-testid="genesis-vsb-status-basis">{vsb.status_basis}</p>
                  ) : (
                    <p className="text-xs text-ink-muted mt-1" data-testid="genesis-vsb-status-basis-absent">The response did not say what this status was derived from.</p>
                  )}
                  {vsb.operating_means && (
                    <p className="text-xs text-ink-muted mt-1" data-testid="genesis-vsb-operating-means">{vsb.operating_means}</p>
                  )}
                  {/* W496 (FU-100) - emerald asserted a healthy outcome; the colour follows the state */}
                  <p className={`text-xs font-bold mt-1 ${vsb.status === 'operating' ? 'text-ok' : 'text-ink-muted'}`}>
                    {/* W646 (FU-681) — the status is the entity's derived one, not the word "Living" */}
                    Enterprise IDBO registered — {vsb.status ?? 'status not returned'} — dashboard {vsb.dashboard}
                  </p>
                  {/* W1767 (M31) - a body left pending: each section's offer, compose with the model (where the server
                      says one serves) or write it yourself in the Cockpit; never run again */}
                  {Object.values(vsb.body_pending || {}).some(Boolean) && (
                    <div className="mt-3" data-testid="genesis-pending-sections">
                      <PendingSections vsbId={vsb.vsb_id} writeHref={`/vsb-cockpit?vsb=${encodeURIComponent(vsb.vsb_id)}`} />
                    </div>
                  )}
                  {/* W1757 (M19) - the establishment's own answer says the form chosen forms no company */}
                  {vsb.no_company_formed && (
                    <p className="text-xs text-ink-muted mt-1 leading-relaxed" data-testid="genesis-vsb-no-company-formed">{vsb.no_company_formed}</p>
                  )}
                  <div className="flex flex-wrap gap-2 mt-3">
                    <button type="button" onClick={() => navigate(`/business-plan?scope=${encodeURIComponent(vsb.vsb_id)}`)}
                      className="text-xs font-semibold text-accent-2 border border-accent-2/40 px-3 py-1.5 rounded-lg hover:bg-accent-2/10 transition-colors">
                      Open the VSB’s Business Plan →
                    </button>
                    <button type="button" onClick={() => navigate(`/vsb-cockpit?vsb=${encodeURIComponent(vsb.vsb_id)}`)}
                      className="text-xs font-semibold text-accent border border-accent/40 px-3 py-1.5 rounded-lg hover:bg-accent/10 transition-colors">
                      VSB Cockpit →
                    </button>
                  </div>
                  <p className="text-xs text-ink-muted mt-2 leading-relaxed">
                    Its plan opens with TEMPLATED Executive Summary · Concept · Vision fields built from your request — edit them to make them yours.
                  </p>
                  {birthStages.length > 0 && (
                    <div className="mt-3 p-3 rounded-2xl bg-surface/60 border border-subtle space-y-1.5">
                      <p className="text-xs font-black uppercase tracking-[0.25em] text-ink-muted">Birth record — every step really happened</p>
                      {birthStages.map((s, i) => (
                        <div key={`br-${s.stage}-${i}`} className="flex items-start gap-2">
                          <span className={`mt-1 w-1.5 h-1.5 rounded-full shrink-0 ${s.stage === 'complete' ? 'bg-emerald-400' : 'bg-highlight'}`} />
                          {/* W2701 - a step's text (the CEO's specification among them) said as one plain line */}
                          <p className="text-xs text-ink-secondary leading-snug">
                            <span className="font-black uppercase tracking-widest text-ink-muted">{s.label}</span>
                            <span className="text-ink-muted"> — {plainAnswer(s.content)}</span>
                          </p>
                        </div>
                      ))}
                    </div>
                  )}

                  {/* §13 — generate the bespoke VSB IDBO Entity Repository (Website · Web app · Phone app scaffold) */}
                  <div className="mt-3 pt-3 border-t border-subtle">
                    <Button onClick={generateRepo} disabled={repoBusy} className="flex items-center gap-2 bg-surface text-accent-2 text-xs">
                      {repoBusy ? <Loader2 size={13} className="animate-spin" /> : <Layers size={13} />}
                      {repoBusy ? 'Generating repository…' : 'Generate VSB Repository'}
                    </Button>
                    {repo && (
                      <div className="mt-3 p-3 rounded-xl bg-surface/60 border border-subtle space-y-2">
                        <div className="flex flex-wrap items-center gap-1.5">
                          <span className="text-xs font-semibold text-accent-2">Repository</span>
                          {/* W574 (M1 R2.2) — these counted only the files ONE generator wrote, so
                              the card read "9 files · 10656 bytes" for a repository holding 30
                              files, with every Website, Web-app and Phone-app file missing. They
                              are counted from disk now, and count_basis says what was counted. */}
                          <span className="text-xs font-mono text-ink-muted"
                                data-testid="repo-count" title={repo.count_basis}>{repo.file_count} files · {repo.total_bytes} bytes</span>
                          {(() => { const c = qmsChip(repo.quality_assurance?.quality, 'QMS:'); return c && (
                            <span className={`text-xs font-black uppercase px-1.5 py-0.5 rounded ${c.cls}`} title={c.title}>{c.label}</span>
                          ); })()}
                          {repo.quality_assurance?.quality?.compliance && (
                            (() => { const _c = complianceChip(repo.quality_assurance.quality.compliance); return (
                              <span className={`text-xs font-black uppercase px-1.5 py-0.5 rounded ${_c.cls}`} title={_c.title}>
                                {_c.label}
                              </span>); })()
                          )}
                        </div>
                        <p className="text-xs font-mono text-ink-muted leading-relaxed">{repo.tree.join('  ·  ')}</p>
                        <p className="text-xs text-ink-muted">Integrated surfaces — Website: <span className="text-ink-muted">{repo.integrated_surfaces.website}</span> · Web app: <span className="text-ink-muted">{repo.integrated_surfaces.webapp}</span> · Phone app: <span className="text-ink-muted">{repo.integrated_surfaces.mobile}</span></p>
                      </div>
                    )}

                    {/* §13 increment 2 — generate the integrated Website (real multi-page static HTML/CSS) */}
                    <div className="mt-3">
                      <Button onClick={generateWebsite} disabled={siteBusy} className="flex items-center gap-2 bg-surface text-accent text-xs">
                        {siteBusy ? <Loader2 size={13} className="animate-spin" /> : <Layers size={13} />}
                        {siteBusy ? 'Generating website…' : 'Generate integrated Website'}
                      </Button>
                      {site && (
                        <div className="mt-3 p-3 rounded-xl bg-surface/60 border border-subtle space-y-2">
                          <div className="flex flex-wrap items-center gap-1.5">
                            <span className="text-xs font-semibold text-accent">Website · {site.kind}</span>
                            <span className="text-xs font-mono text-ink-muted">{site.page_count} pages · {site.total_bytes} bytes</span>
                            {(() => { const c = qmsChip(site.quality_assurance?.quality, 'QMS:'); return c && (
                              <span className={`text-xs font-black uppercase px-1.5 py-0.5 rounded ${c.cls}`} title={c.title}>{c.label}</span>
                            ); })()}
                            {site.quality_assurance?.quality?.compliance && (
                              (() => { const _c = complianceChip(site.quality_assurance.quality.compliance); return (
                                <span className={`text-xs font-black uppercase px-1.5 py-0.5 rounded ${_c.cls}`} title={_c.title}>
                                  {_c.label}
                                </span>); })()
                            )}
                          </div>
                          <p className="text-xs text-ink-muted">Pages: {site.nav.map(n => n.label).join(' · ')}</p>
                          <button type="button" onClick={() => openExport(site.preview).catch(e => setError(`Preview failed: ${errorMessage(e)}`))}
                            className="inline-block text-xs font-semibold text-accent border border-accent/40 px-3 py-1.5 rounded-lg hover:bg-accent/10 transition-colors">
                              Open the live site →
                            </button>
                        </div>
                      )}

                      {/* §13 increment 3 — generate the interactive Web app (real client-side vanilla JS) */}
                      <div className="mt-3">
                        <Button onClick={generateWebApp} disabled={webappBusy} className="flex items-center gap-2 bg-surface text-accent-2 text-xs">
                          {webappBusy ? <Loader2 size={13} className="animate-spin" /> : <Layers size={13} />}
                          {webappBusy ? 'Generating web app…' : 'Generate interactive Web app'}
                        </Button>
                        {webapp && (
                          <div className="mt-3 p-3 rounded-xl bg-surface/60 border border-subtle space-y-2">
                            <div className="flex flex-wrap items-center gap-1.5">
                              <span className="text-xs font-semibold text-accent-2">Web app · {webapp.kind}</span>
                              {webapp.interactive && <span className="text-xs font-black uppercase px-1.5 py-0.5 rounded bg-accent/15 text-accent">interactive</span>}
                              {(() => { const c = qmsChip(webapp.quality_assurance?.quality, 'QMS:'); return c && (
                                <span className={`text-xs font-black uppercase px-1.5 py-0.5 rounded ${c.cls}`} title={c.title}>{c.label}</span>
                              ); })()}
                              {webapp.quality_assurance?.quality?.compliance && (
                                (() => { const _c = complianceChip(webapp.quality_assurance.quality.compliance); return (
                                  <span className={`text-xs font-black uppercase px-1.5 py-0.5 rounded ${_c.cls}`} title={_c.title}>
                                    {_c.label}
                                  </span>); })()
                              )}
                            </div>
                            <p className="text-xs text-ink-muted">{webapp.features.join(' · ')}</p>
                            {/* P3.30 (ledger v15 R2[7]) — the manifest has said this since W618; the card did not */}
                            <p className="text-xs text-warn leading-relaxed" data-testid="webapp-template-note">
                              {typeof webapp.note === 'string' && webapp.note ? webapp.note : 'The server sent no note saying what this app is.'}
                            </p>
                            <button type="button" onClick={() => openExport(webapp.preview).catch(e => setError(`Preview failed: ${errorMessage(e)}`))}
                              className="inline-block text-xs font-semibold text-accent-2 border border-accent-2/40 px-3 py-1.5 rounded-lg hover:bg-accent-2/10 transition-colors">
                                Open the web app →
                              </button>
                          </div>
                        )}
                      </div>

                      {/* §13 increment 4 — generate the Phone app (real installable PWA) */}
                      <div className="mt-3">
                        <Button onClick={generatePhoneApp} disabled={pwaBusy} className="flex items-center gap-2 bg-surface text-accent text-xs">
                          {pwaBusy ? <Loader2 size={13} className="animate-spin" /> : <Layers size={13} />}
                          {pwaBusy ? 'Generating phone app…' : 'Generate Phone app (PWA)'}
                        </Button>
                        {pwa && (
                          <div className="mt-3 p-3 rounded-xl bg-surface/60 border border-subtle space-y-2">
                            <div className="flex flex-wrap items-center gap-1.5">
                              <span className="text-xs font-semibold text-accent">Phone app · {pwa.kind}</span>
                              {/* W657 (ledger v14 FU-635, v15 FU-697) - both hold only once the app is HOSTED at its own address.
                                  The platform previews it and does not host it, so the chips say the condition and are not emerald. */}
                              {pwa.installable && <span data-testid="pwa-installable-chip" title="Installable once hosted at its own address. The platform previews this app; it does not host it." className="text-xs font-black uppercase px-1.5 py-0.5 rounded bg-surface-raised text-ink-secondary">installable when hosted</span>}
                              {pwa.offline_capable && <span data-testid="pwa-offline-chip" title="Works offline once hosted at its own address: in this preview its service worker has nothing it can cache." className="text-xs font-black uppercase px-1.5 py-0.5 rounded bg-surface-raised text-ink-secondary">offline when hosted</span>}
                              {(() => { const c = qmsChip(pwa.quality_assurance?.quality, 'QMS:'); return c && (
                                <span className={`text-xs font-black uppercase px-1.5 py-0.5 rounded ${c.cls}`} title={c.title}>{c.label}</span>
                              ); })()}
                              {pwa.quality_assurance?.quality?.compliance && (
                                (() => { const _c = complianceChip(pwa.quality_assurance.quality.compliance); return (
                                  <span className={`text-xs font-black uppercase px-1.5 py-0.5 rounded ${_c.cls}`} title={_c.title}>
                                    {_c.label}
                                  </span>); })()
                              )}
                            </div>
                            <p className="text-xs text-ink-muted">{pwa.features.join(' · ')}</p>
                            <p className="text-xs text-warn leading-relaxed" data-testid="pwa-template-note">
                              {typeof pwa.note === 'string' && pwa.note ? pwa.note : 'The server sent no note saying what this app is.'}
                            </p>
                            <button type="button" onClick={() => openExport(pwa.preview).catch(e => setError(`Preview failed: ${errorMessage(e)}`))}
                              className="inline-block text-xs font-semibold text-accent border border-accent/40 px-3 py-1.5 rounded-lg hover:bg-accent/10 transition-colors">
                                Open the phone app →
                              </button>
                          </div>
                        )}
                      </div>

                      {/* §17.3 — the Living Business System's on-demand Board Pack (assembled fresh, DCS-registered) */}
                      <div className="mt-3">
                        <Button onClick={generateBoardPack} disabled={packBusy} className="flex items-center gap-2 bg-surface text-accent-2 text-xs">
                          {packBusy ? <Loader2 size={13} className="animate-spin" /> : <ShieldCheck size={13} />}
                          {packBusy ? 'Assembling board pack…' : 'Assemble Board Pack'}
                        </Button>
                        {pack && (
                          <div className="mt-3 p-3 rounded-xl bg-surface/60 border border-subtle space-y-2">
                            <div className="flex flex-wrap items-center gap-1.5" data-testid="pack-layer-chips">
                              <span className="text-xs font-semibold text-accent-2">Board Pack</span>
                              {/* W496 (FU-104) - this chipped the KEY NAMES of the layers dict, so all four
                                  always appeared: an empty strategic layer ({"ceo": {}}) read as present. */}
                              <span className="text-xs font-black uppercase px-1.5 py-0.5 rounded bg-info/15 text-info"
                                    data-testid="pack-layers-present"
                                    title="a layer counts as present only if it holds something; the pack says which">
                                {(pack.layers_present ?? []).length
                                  ? (pack.layers_present ?? []).join(' · ')
                                  : 'none hold content'}
                              </span>
                              {/* W573 (M1 R3.1) — EVERY LAYER'S STATE, EACH CARRYING ITS OWN BASIS.
                                  Until now a basis could only be read from the "N empty" chip below,
                                  which renders only when a layer is absent: with all four counted
                                  present nothing on the page could be opened, including action_plan's
                                  own admission that a roster is not a plan of action. */}
                              {Object.entries(pack.layers_state ?? {}).map(([k, v]) => (
                                <span key={k} data-testid={`pack-layer-${k}`}
                                      title={v?.basis || 'no basis is recorded for this layer'}
                                      className={`text-xs font-black uppercase px-1.5 py-0.5 rounded ${
                                        v?.holds === 'content' ? 'bg-ok/15 text-ok'
                                        : v?.holds === 'placeholder' ? 'bg-warn/20 text-warn'
                                        : v?.holds === 'other' ? 'bg-info/15 text-info'
                                        : 'bg-surface-raised text-ink-muted'}`}>
                                  {k}: {v?.holds ?? 'not stated'}
                                </span>
                              ))}
                              {(pack.layers_present ?? []).length < Object.keys(pack.layers).length && (
                                <span className="text-xs font-black uppercase px-1.5 py-0.5 rounded bg-surface-raised text-ink-muted"
                                      data-testid="pack-layers-empty"
                                      title={Object.entries(pack.layers).filter(([k, v]) => !(pack.layers_present ?? []).includes(k)).map(([k, v]) => `${k}: ${(v as any)?.basis ?? 'empty'}`).join(' | ')}>
                                  {Object.keys(pack.layers).length - (pack.layers_present ?? []).length} empty
                                </span>
                              )}
                              {pack.dcs_registered && pack.dcs_scope === 'pack' && <span className="text-xs font-black uppercase px-1.5 py-0.5 rounded bg-ok/15 text-ok" title={`${pack.dcs_covers ?? ''} · ${pack.dcs_hash ?? ''}`} data-testid="pack-dcs">DCS-registered</span>}
                              {pack.dcs_registered && pack.dcs_scope !== 'pack' && <span className="text-xs font-black uppercase px-1.5 py-0.5 rounded bg-surface-raised text-ink-muted" title="an older pack: only its narrative's quality record was sealed, not the pack">narrative record only</span>}
                              {pack.ai_provenance?.served_by && (() => { const b = provenanceMapBadge(pack.ai_provenance.served_by, pack.ai_provenance.any_external); return (
                                <span className={`text-xs font-black uppercase px-1.5 py-0.5 rounded ${b.cls}`} title={b.title} data-testid="pack-provenance">{b.label}</span>
                              ); })()}
                              {pack.version && (
                                <span className="text-xs font-black uppercase px-1.5 py-0.5 rounded bg-surface-raised text-ink-secondary" data-testid="pack-version" title="the version moves only when what the pack carries changes">
                                  v{pack.version}{pack.unchanged && pack.unchanged_since ? ` · unchanged since ${pack.unchanged_since}` : ''}
                                </span>
                              )}
                              {(() => { const c = qmsChip(pack.quality_assurance?.quality, 'QMS:'); return c && (
                                <span className={`text-xs font-black uppercase px-1.5 py-0.5 rounded ${c.cls}`} title={c.title}>{c.label}</span>
                              ); })()}
                              {pack.quality_assurance?.quality?.compliance && (
                                (() => { const _c = complianceChip(pack.quality_assurance.quality.compliance); return (
                                  <span className={`text-xs font-black uppercase px-1.5 py-0.5 rounded ${_c.cls}`} title={_c.title}>
                                    {_c.label}
                                  </span>); })()
                              )}
                            </div>
                            {/* W485 (ledger v5 R2.3) — the pack's §11 verdict and the ENTITY's are different
                                questions, and were being read as one: a pack screened green off a pending-state
                                sentence while its enterprise stood at FAIL. Both are shown, each labelled. */}
                            {pack.entity_compliance && (
                              <p className="text-xs text-ink-muted" data-testid="pack-entity-compliance">
                                {/* W485 (refutation) — THREE states. Rendering `verdict ?? 'not screened'`
                                    collapsed "we could not ask" back into "never screened", the exact
                                    conflation the backend had just separated, and contradicted the basis
                                    printed beside it. */}
                                Entity §11: <span className="font-black text-ink-secondary">
                                  {pack.entity_compliance.known === false
                                    ? 'not known'
                                    : (pack.entity_compliance.verdict ?? 'never screened')}
                                </span>
                                {' — '}{pack.entity_compliance.basis}
                              </p>
                            )}
                            {pack.quality_assurance?.quality?.compliance?.screened_subject && (
                              <p className="text-xs text-ink-muted" data-testid="pack-screened-subject">
                                The pack's §11 verdict read {pack.quality_assurance.quality.compliance.screened_subject}.
                              </p>
                            )}
                            {pack.concept_note && <p className="text-xs text-warn" data-testid="pack-concept-note">{pack.concept_note}</p>}
                            {/* W1255 - the pack's narrative, rendered by the shared renderer */}
                            <div data-testid="genesis-pack-narrative" className="text-xs text-ink-muted leading-relaxed max-h-48 overflow-y-auto space-y-1"><RichText text={pack.narrative.slice(0, 1200)} /></div>
                          </div>
                        )}
                      </div>

                      {/* §17.4 Mode 3 — optional human review gates at any Concept→Commercialisation stage */}
                      <div className="mt-3">
                        <Button onClick={openGates} disabled={gatesOpen && !!gates} className="flex items-center gap-2 bg-surface text-accent text-xs">
                          <ShieldCheck size={13} /> Human review gates (Mode 3)
                        </Button>
                        {gatesOpen && gates && (
                          <div className="mt-3 p-3 rounded-xl bg-surface/60 border border-subtle space-y-2">
                            <p className="text-xs text-ink-muted">{gates.mode} — tap a stage to gate/ungate; each change is DCS-audited.</p>
                            {entityStatus?.status && (
                              <p className="text-xs text-ink-muted" data-testid="gate-entity-status" title={entityStatus.basis}>
                                entity status now: {entityStatus.status}{entityStatus.basis ? ` — ${entityStatus.basis}` : ''}
                              </p>
                            )}
                            {/* W452 (P1.4) — the copy says what a gate DOES: it used to say only that decisions were recorded */}
                            <p className="text-xs text-warn" data-testid="gates-holds">A gated stage that is <b>pending</b> or <b>rejected</b> holds these movers of this enterprise, each refused with a 409 that names the gate until a human approves it (or ungates the stage): <b>{Array.isArray(gates.holds) && gates.holds.length > 0 ? gates.holds.join(' · ') : 'the list was not returned with this response'}</b>.{typeof gates.holds_basis === 'string' && gates.holds_basis ? ` ${gates.holds_basis}` : ''}</p>
                            {/* W620 (FU-483) — what a gate does NOT do: the journey has already run, so no stage is paused */}
                            <p className="text-xs text-ink-muted" data-testid="gates-scope-note">A gate does not pause the stage it is named after: the journey that composed this enterprise has already run. It holds the movers above. These eight gate stages are the gate vocabulary; the journey's own stages and a Project's three are different lists.</p>
                            <div className="flex flex-wrap gap-1.5">
                              {gates.lifecycle.map(stage => {
                                const st = gates.statuses.find(s => s.stage === stage.id);
                                const gated = !!st?.gated;
                                const tone = !gated ? 'bg-surface-raised text-ink-muted border-subtle'
                                  : st?.status === 'approved' ? 'bg-ok/15 text-ok border-ok/40'
                                  : st?.status === 'rejected' ? 'bg-danger/15 text-danger border-danger/40'
                                  : 'bg-warn/15 text-warn border-warn/40';
                                return (
                                  <div key={stage.id} className={`flex items-center gap-1 rounded-lg border px-2 py-1 ${tone}`}>
                                    <button type="button" onClick={() => toggleGate(stage.id)} title={stage.description}
                                      className="text-xs font-black uppercase tracking-wider">
                                      {stage.name}{gated ? ` · ${st?.status}` : ''}
                                    </button>
                                    {gated && st?.status === 'pending' && (
                                      <>
                                        <button type="button" onClick={() => setDecidingGate(stage.id)} className="text-ok text-xs font-black" title="Approve">✓</button>
                                        <button type="button" onClick={() => setDecidingGate(stage.id)} className="text-danger text-xs font-black" title="Reject">✗</button>
                                      </>
                                    )}
                                    {gated && st?.status === 'pending' && decidingGate === stage.id && (
                                      <DecisionCard question={`Decide the ${stage.name} review gate?`}
                                        options={[{ id: 'approve', label: 'Approve', differs: `the ${stage.name} stage may go ahead, recorded as decided by you`, undo: 'the decision stays recorded; a gate can be set again' },
                                                  { id: 'reject', label: 'Reject', differs: `the ${stage.name} stage stays held, recorded as decided by you`, undo: 'the decision stays recorded; the gate can be decided again' }]}
                                        onChoose={id => void decideGate(stage.id, id === 'approve' ? 'approve' : 'reject')} onNotNow={() => setDecidingGate(null)} />
                                    )}
                                  </div>
                                );
                              })}
                            </div>
                          </div>
                        )}
                      </div>
                    </div>
                  </div>
                </div>
              )}
            </div>
          </Card>
        </div>
      )}
    </div>
  );
};

// ── Helpers ───────────────────────────────────────────────────────────────────

//  W1242b - WHAT THE FALLBACK PRODUCED, FOLDED. With every call floor-served each stage's text is the fallback's frame
//  of the founder's own words; it is shown only when asked for, each heading on its own, and never removed.
const FloorFold: React.FC<{ fold?: boolean; children: React.ReactNode }> = ({ fold, children }) => {
  const [shown, setShown] = useState(false);
  if (!fold) return <>{children}</>;
  return (
    <div>
      <button type="button" data-testid="floor-fold-toggle" aria-expanded={shown} onClick={() => setShown(s => !s)}
        className="text-xs font-semibold text-ink-muted hover:text-ink underline underline-offset-2">
        {shown ? 'Hide what the fallback produced' : 'Show what the fallback produced'}
      </button>
      {shown && <div data-testid="floor-fold-text" className="mt-2">{children}</div>}
    </div>
  );
};

//  W1255 - A STAGE'S TEXT IS RENDERED by the shared renderer (components/RichText.tsx): printed as it came, the
//  fallback's frame reached the founder as raw markdown (the Owner's live test of 2026-11-27 counted 39 "##" headings
//  on this page). PlainText and Section are every stage's text.
const PlainText: React.FC<{ text: string; fold?: boolean }> = ({ text, fold }) => (
  <FloorFold fold={fold}>
    <div data-testid="genesis-stage-text" className="text-sm text-ink-secondary leading-relaxed space-y-1"><RichText text={text} /></div>
  </FloorFold>
);

const Section: React.FC<{ icon: React.ComponentType<any>; title: string; text: string; highlight?: boolean; fold?: boolean }> = ({ icon: Icon, title, text, highlight, fold }) => (
  <div className={`p-4 rounded-xl border ${highlight ? 'border-accent-2/30 bg-accent-2/5' : 'border-subtle bg-overlay'}`}>
    <div className="flex items-center gap-2 mb-2">
      <Icon size={13} className={highlight ? 'text-accent-2' : 'text-ink-muted'} />
      <p className={`text-xs font-semibold ${highlight ? 'text-accent-2' : 'text-ink-muted'}`}>{title}</p>
    </div>
    <FloorFold fold={fold}>
      <div data-testid="genesis-stage-text" className="text-sm text-ink-secondary leading-relaxed space-y-1"><RichText text={text} /></div>
    </FloorFold>
  </div>
);
