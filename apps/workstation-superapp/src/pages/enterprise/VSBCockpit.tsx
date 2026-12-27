import { fromBox } from '../../lib/sendOutside';   // FU-3771 - which box's tick this request may carry
import { SendOutside } from '../../components/SendOutside';   // FU-3771 - the person's own tick, for this one request
import React, { useEffect, useRef, useState } from 'react';
import { errorMessage } from '../../lib/api';   // W1015 - a caught failure, said as what it was
import { useTab } from '../../lib/useTab';   // W1027 - the tab is in the address
import { asClause, axiosDetail, bodyDetail, provenanceBadge, provenanceMapBadge, provenanceMapFromTrace, bodyOrNull } from '../../lib/api';   // W1011: axiosDetail; W1012: bodyDetail
import { ReadFailures, useReadFailures, silenceIsRight } from '../../components/ReadFailures';   // W928
import { VBSSystemsPanel } from '../../components/VBSSystemsPanel';
import { downloadExport } from '../../lib/download';
import { openExport } from '../../lib/download';   // W2704 - the website opened through the authenticated fetch
import axios from 'axios';
import { Card, Button, Badge } from '@workstation/ui';
import { Building2, Crown, Users, Target, ShieldCheck, Workflow, Loader2, Play, Boxes, ScrollText, MessageCircle, Send, Coins, Mic, Volume2, Paperclip, Download, Globe } from 'lucide-react';
import { PlanOpening } from '../../components/PlanOpening';   // W505 (FU-074)
import { EntityChip } from '../../components/EntityChip';   // W2411 (G14; P11.20) - the entity's identity, on its chip only
import { DecisionCard } from '../../components/DecisionCard';   // W1798 (G14) - a review gate is decided on a decision card
import { layerSource } from './BusinessPlan';                  // W822 (FU-830) - one helper, both pages
import { browserHears, browserReads, HEARD_ELSEWHERE, NO_BROWSER_VOICE, openRecogniser, READ_ELSEWHERE, READ_NOT_HERE,
         READ_ON_DEVICE, readAloud, stopReading, useClosedToBrowserVoice, useReadsOnDevice } from '../../lib/browserSpeech';   // G185 (FU-3512)
import { DictateButton } from '../../components/DictateButton';   // P3.30 (ledger v16 R3.14, R2.9)
import { LocalVoiceButton } from '../../components/LocalVoiceButton';   // FU-2918 (G71) - the Chief's instruction by the local voice
import { getPrefs } from '../../lib/userPrefs';
import { domainLabel } from '../../lib/taxonomy';                 // P3.30 (ledger v16 R5.7)
import { EntitySpecialists } from '../../components/EntitySpecialists';   // W933 (P5.15 clause 6, FU-1178)
import { EntityWorkReview } from '../../components/EntityWorkReview';     // W935 (P5.15 clauses 5-6, FU-1178)
import { SeatsPanel } from '../../components/enterprise/SeatsPanel';       // W1800 (P5.8 clause 1)
import { EntityAssetsPanel } from '../../components/enterprise/EntityAssetsPanel';     // G136c (FU-3141) - an entity's assets, read
import { ServiceIdentityPanel } from '../../components/enterprise/ServiceIdentityPanel';   // G136c (FU-3129) - the owner's make act
import { EntityIvvaCard } from '../../components/enterprise/EntityIvvaCard';   // G147 (FU-3240) - its own IVVA's card
import { PayRunsPanel } from '../../components/enterprise/PayRunsPanel';   // W1801 (P5.8 clause 2)
import { BookReversal } from '../../components/enterprise/BookReversal';               // G193 (FU-3554)
import { PostingReversal } from '../../components/enterprise/PostingReversal';         // W1803 (P5.9 clause 3)
import { EntityProfilePanel } from '../../components/enterprise/EntityProfilePanel';   // W1803 (P5.9 clause 1)
import { InvoicesPanel } from '../../components/enterprise/InvoicesPanel';             // W1804 (P5.9 clause 2)
import { CustomersPanel } from '../../components/enterprise/CustomersPanel';           // FU-2922 (G71; P6.15)
import { EntityBooksView } from '../../components/enterprise/EntityBooksView';         // G30 (W1805, W1806; P5.9 clauses 4-6)
import { converseDraft, dropDraft, keepDraft, takeDraft } from '../../lib/drafts';   // W1253 - Converse keeps what is written
import { RichText } from '../../components/RichText';   // W1255 - a composed answer is rendered, never raw markdown
import { voiceable } from '../../lib/arabicVoice';   // W1826 (M40) - no synthesised voice reads Arabic script
import { PendingSections } from '../../components/PendingSections';   // W1767 (M31) - compose or write a pending section
import { CockpitDomains } from '../../components/CockpitDomains';     // W1768 (M31) - the Domains tab
import { Meetings } from '../../components/org/Meetings';   // W2207 (R04) - the entity's meetings
import { Assignments } from '../../components/org/Assignments';   // W2208 (G17) - the entity's assignments
import { Knowledge } from '../../components/org/Knowledge';   // W2209 (G17) - the entity's knowledge
import { Observations } from '../../components/org/Observations';   // W2215 (G17) - the AI CEO's counts, to the owner
import { OrganisationView } from '../../components/org/OrganisationView';   // W2203 (R02) - the organisation view tab
import { Community } from '../../components/org/Community';   // W2210 (G28) - communities and challenges
import { Mentoring } from '../../components/org/Mentoring';   // W2210 (G28) - mentoring and pathways
import { Headquarters } from '../../components/org/Headquarters';   // W2211, W2212 (G28) - the headquarters and the 3D viewer
import { CommissionTrace } from '../../components/governance/CommissionTrace';   // W2014 (G07) - the entity's own commissions
import { OpsEntitySupport } from '../../components/enterprise/OpsEntitySupport';   // G18 (W2116) - the entity's own support
import { CockpitTerms } from '../../components/CockpitTerms';   // G62b (FU-2169) - the entity's terms and usage

// The VSB Enterprise Cockpit — interact with a generated living VSB IDBO Enterprise: its
// organisational structure, the Chief's digital twin + Board, the living business plan
// (vision / strategy / aims / objectives / roadmap), the living management systems (BMS/QMS/DCS/EMS),
// and a one-click end-to-end transformation run (Chief → Build-to-Order + products/services catalogue).
// All data is live from the in-house backend; nothing is fabricated.

interface VSBRow { vsb_id: string; name?: string; domain?: string; has_board?: boolean; entity_type?: string; has_website?: boolean }
type Dict = Record<string, any>;

const TABS = [
  ['org', 'Organisation', Building2],
  ['chief', 'Chief & Board', Crown],
  ['plan', 'Business Plan', Target],
  ['deliverables', 'Deliverables', ScrollText],
  ['systems', 'Living Systems', ShieldCheck],
  ['economy', 'Economy', Coins],
  ['transform', 'Transformation', Workflow],
  ['chat', 'Converse', MessageCircle],
  ['domains', 'Domains', Globe],   // W1768 (M31) - every Domain and the Quran platform, as the server answers
  ['people', 'People and AI', Users],   // W2203 (R02) - the organisation view: seats, AI seats, vacancies (members only)
] as const;
const TAB_IDS = TABS.map(([id]) => id);

interface ChatMsg { role: 'you' | 'vsb'; text: string; served_by?: string; is_external?: boolean; attached?: boolean; image_understood?: boolean; image_served_by?: string | null; image_is_external?: boolean;
  // W490 (refutation) — the cockpit is the SECOND reader of these avatar fields and had neither of
  // the notes the conversation panel got; its vision badge showed 'via openai' for a call that
  // FAILED, which reads as a served analysis.
  image_status?: string; attached_requested?: boolean; language_requested?: string | null; language_honoured?: string | null }


// §7 (W508, P2.8(2)) — RECONFIGURE THE ENTITY'S DELIVERY CASCADE, from the Cockpit that shows it.
//
// The edit posts to PUT /api/v1/resources/swarm/{id}, whose own contract is that POST /swarm/run re-reads the
// saved stages: an edit therefore applies to the NEXT run without a separate "apply" step, and the copy says
// so rather than leaving a user to wonder whether it took.
//
// A blank role or instruction is refused HERE as well as by the server. W460 found that `define` refused one
// and `PUT` let a saved cascade be edited into one; the API now refuses both, and disabling the save is the
// honest way to say so before a request rather than after it.
const EditCascade: React.FC<{ cascadeId: string; onSaved: () => void }> = ({ cascadeId, onSaved }) => {
  const [open, setOpen] = React.useState(false);
  // P3.31 (round 9, FU-684) - `model` rides with the stage: this editor loaded two fields and its PUT replaces
  // the stage list whole, so an entity's cascade lost every per-stage model the first time it was edited here.
  const [stages, setStages] = React.useState<{ role: string; instruction: string; model?: string }[] | null>(null);
  const [busy, setBusy] = React.useState(false);
  const [msg, setMsg] = React.useState<string | null>(null);
  const [err, setErr] = React.useState<string | null>(null);

  const start = async () => {
    setOpen(true); setErr(null); setMsg(null);
    try {
      const r = await fetch(`/api/v1/resources/swarm/${cascadeId}`);
      //  W982 - the status before the body (W927's rule): a refusal that is not JSON says its status
      const b = r.ok ? await r.json() : await bodyOrNull(r);
      if (!r.ok) throw new Error(bodyDetail(b, `HTTP ${r.status}`));   // W1013 - a field check by its field
      setStages((b.stages || []).map((st: any) => ({ role: st.role || '', instruction: st.instruction || '',
                                                     ...(st.model ? { model: String(st.model) } : {}) })));
    //  W1056 - says what failed: a bare reason said nothing of whether the cascade was read
    } catch (e: any) { setErr(`The cascade could not be read: ${errorMessage(e)}`); }
  };

  const blank = (stages || []).some(st => !st.role.trim() || !st.instruction.trim());

  const save = async () => {
    if (!stages || blank) return;
    setBusy(true); setErr(null); setMsg(null);
    try {
      const r = await fetch(`/api/v1/resources/swarm/${cascadeId}`, {
        method: 'PUT', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ stages }),
      });
      //  W982 - the status before the body (W927's rule): a refusal that is not JSON says its status
      const b = r.ok ? await r.json() : await bodyOrNull(r);
      if (!r.ok) throw new Error(bodyDetail(b, `HTTP ${r.status}`));   // W1013 - a field check by its field
      setMsg(`Saved ${(b.stages || []).length} stages. The next run of this cascade re-reads them — nothing further to apply.`);
      onSaved();
    } catch (e: any) { setErr(`The cascade was not saved: ${errorMessage(e)}`); }   // W1056 - and what failed
    setBusy(false);
  };

  if (!open) {
    return (
      <button type="button" onClick={start} data-testid="cascade-edit-open"
              className="mt-2 text-xs font-semibold text-accent hover:text-ink transition-colors">
        Edit cascade
      </button>
    );
  }

  return (
    <div className="mt-3 p-3 rounded-xl bg-overlay border border-subtle" data-testid="cascade-edit">
      <p className="text-xs font-semibold text-ink-muted mb-2">Reconfigure the delivery cascade</p>
      {err && <p role="alert" data-testid="cascade-edit-error" className="text-xs font-bold text-danger mb-2">{err}</p>}
      {stages === null && !err && <Loader2 size={13} className="animate-spin text-ink-muted" />}
      {(stages || []).map((st, i) => (
        <div key={i} className="flex gap-2 mb-2">
          <input value={st.role} placeholder="role"
                 onChange={e => setStages(stages!.map((x, j) => j === i ? { ...x, role: e.target.value } : x))}
                 className="w-1/3 bg-surface border border-subtle rounded-lg px-2 py-1.5 text-xs text-ink focus:outline-none focus:border-accent/30" />
          <input value={st.instruction} placeholder="instruction"
                 onChange={e => setStages(stages!.map((x, j) => j === i ? { ...x, instruction: e.target.value } : x))}
                 className="flex-1 bg-surface border border-subtle rounded-lg px-2 py-1.5 text-xs text-ink focus:outline-none focus:border-accent/30" />
          {st.model && (
            <span data-testid="cascade-edit-stage-model" className="self-center text-xs font-mono text-ink-muted">
              asks for {st.model}
              <span className="block font-sans text-ink-muted" data-testid="cascade-edit-stage-model-where">
                kept when you save; change it in the cascade designer on the Native AI page
              </span>
            </span>
          )}
          <button type="button" aria-label="Remove this stage"
                  onClick={() => setStages(stages!.filter((_, j) => j !== i))}
                  className="px-2 text-ink-muted hover:text-danger">×</button>
        </div>
      ))}
      {stages !== null && (
        <div className="flex items-center gap-2 flex-wrap mt-2">
          <button type="button" onClick={() => setStages([...(stages || []), { role: '', instruction: '' }])}
                  className="text-xs font-semibold text-ink-muted hover:text-ink">+ stage</button>
          <Button type="button" onClick={save} disabled={busy || blank || stages.length === 0}
                  data-testid="cascade-edit-save" className="text-xs">
            {busy ? <Loader2 size={12} className="animate-spin" /> : null} Save
          </Button>
          <button type="button" onClick={() => setOpen(false)}
                  className="text-xs font-semibold text-ink-muted hover:text-ink">Close</button>
          {/* the refusal is stated BEFORE the request, not after it */}
          {blank && <span className="text-xs text-warn font-bold" data-testid="cascade-edit-blank">
            every stage needs a role and an instruction — a cascade cannot be saved with a blank one
          </span>}
          {stages.length === 0 && <span className="text-xs text-warn font-bold">a cascade needs at least one stage</span>}
        </div>
      )}
      {msg && <p className="text-xs text-ok font-bold mt-2" data-testid="cascade-edit-saved">{msg}</p>}
    </div>
  );
};

export const VSBCockpit: React.FC = () => {
  const { failures: readFailures, note: noteRead, clear: clearRead } = useReadFailures();   // W928 - a read that fails is said
  const [vsbs, setVsbs] = useState<VSBRow[]>([]);
  const [siteErr, setSiteErr] = useState('');   // W2704 - why the website could not be opened
  const [vsbFilter, setVsbFilter] = useState('');
  const [selected, setSelected] = useState<string>('');
  // W468 (refutation) — the entity on screen now: a late ledger or cycle answer for a previously selected entity is dropped
  const selectedRef = useRef(selected);
  selectedRef.current = selected;
  const [detail, setDetail] = useState<Dict | null>(null);
  const [plan, setPlan] = useState<Dict | null>(null);
  const [objOrch, setObjOrch] = useState('');                 // objective id being delivered by the Chief
  const [objOrchResult, setObjOrchResult] = useState<Dict>({}); // tree result per objective id
  const [deliverables, setDeliverables] = useState<Dict[]>([]); // this VSB's living outputs (§13)
  const [delivReadErr, setDelivReadErr] = useState('');   // W1050 - a list that could not be read is not a list of none
  const [delivErr, setDelivErr] = useState('');           // W1050 - a production's failure, beside its button
  const [delivDlErr, setDelivDlErr] = useState<{ id: string; msg: string } | null>(null);   // W1054 - an export's, under its row
  //  P3.2 clause (3) — THE OPERATING STATE, read from the server. Measured W598: this page showed none of
  //  last_operated, operating_cycles or the governing flags, so the clause's own failure case ("a page that
  //  shows 0 cycles for an entity that has run") was not even reachable — there was no cycle count to be
  //  wrong. Fetched as its own call so an unreadable roster leaves this panel saying so rather than
  //  blanking the cockpit around it.
  const [operating, setOperating] = useState<Dict | null>(null);
  const [operatingErr, setOperatingErr] = useState('');
  //  FU-869 (W833) - proposing the restore of a retired entity, and what Change Control answered
  const [restoreWhy, setRestoreWhy] = useState('');
  const [restoreNote, setRestoreNote] = useState('');
  const [lifecycleMsg, setLifecycleMsg] = useState('');   // W1053 - a life-cycle change refused or not made, beside its toggle
  const [delivType, setDelivType] = useState('report');
  const [delivBrief, setDelivBrief] = useState('');
  const [delivProducing, setDelivProducing] = useState(false);
  const [delivFormat, setDelivFormat] = useState('md');
  const [delivFormats, setDelivFormats] = useState<{ id: string; label: string }[]>([{ id: 'md', label: 'Markdown (.md)' }]);
  const [standards, setStandards] = useState<Dict[]>([]);
  // W440 — deep-linkable (?tab=), matching the app's hub pattern. W1027 - and written back, as on the hubs: a tab
  // chosen here was lost on a reload
  const [tab, setTab] = useTab(TAB_IDS, 'org');
  const [loading, setLoading] = useState(false);
  const [cascadeTick, setCascadeTick] = useState(0);   // W508 (P2.8(2)) — bumped when a cascade edit saves
  const [tx, setTx] = useState<Dict | null>(null);
  const [txRunning, setTxRunning] = useState(false);
  const [messages, setMessages] = useState<ChatMsg[]>([]);
  const [chatInput, setChatInput] = useState('');
  const [chatting, setChatting] = useState(false);
  const [chatErr, setChatErr] = useState('');   // W1052 - a reply that did not come, said beside the input
  const [keptMsg, setKeptMsg] = useState('');   // W1253 - what was being written to this entity, put back in the box
  const [pendingImage, setPendingImage] = useState<{ b64: string; name: string } | null>(null);
  const [chatLang, setChatLang] = useState('');   // '' = English; otherwise respond in this language
  const [ledger, setLedger] = useState<Dict | null>(null);
  // W468 — a ledger that could not be loaded used to read "No ledger yet — run an economic cycle to seed it"
  const [ledgerErr, setLedgerErr] = useState('');
  // W488 (refutation) — the plan's 503 (FU-137: read whole or refused, never replaced) used to be
  // swallowed by `.catch(() => null)`, and `{tab === 'plan' && plan && (` then rendered a COMPLETELY
  // BLANK tab: the Owner saw nothing where the system knew the file existed and could not be read.
  // The same serverDetail helper the ledger already uses (W468) carries the reason here.
  const [planErr, setPlanErr] = useState('');
  // W505 (FU-074) — re-read just the plan after an owner edit, so a saved field shows its mark at once.
  const reloadPlan = () => {
    if (!selected) return;
    axios.get('/api/v1/business-plan', { params: { scope: selected } })
      .then(r => { setPlan(r.data); setPlanErr(''); })
      .catch(e => setPlanErr(serverDetail(e, 'Could not reload the business plan')));
  };
  const serverDetail = (e: any, fallback: string): string => {
    const d = e?.response?.data?.detail;
    if (typeof d === 'string') return d;
    // a refused input (422) carries a list of reasons, not a string
    const reasons = Array.isArray(d)
      ? d.map((x: any) => x?.msg && `${Array.isArray(x.loc) && x.loc.length ? `${x.loc[x.loc.length - 1]}: ` : ''}${x.msg}`)
        .filter(Boolean).join('; ') : '';
    if (reasons) return `${fallback}: ${asClause(reasons)}.`;   // W1059 - one full stop
    //  W1030 - an object reason is said too (its message, or the object): it was the status alone
    return e?.response ? `${fallback} (HTTP ${e.response.status}): ${asClause(axiosDetail(e, 'no reason given'))}.`
      : `${fallback} — backend unreachable.`;
  };
  const [lastCycle, setLastCycle] = useState<Dict | null>(null);
  const [cycling, setCycling] = useState(false);
  const [cycleRevenue, setCycleRevenue] = useState('');
  const [btoComponents, setBtoComponents] = useState<Dict[]>([]);
  const [btoSel, setBtoSel] = useState<string[]>(['vsb', 'csuite', 'coe', 'domains']);
  const [btoBlueprint, setBtoBlueprint] = useState<Dict | null>(null);
  const [btoBusy, setBtoBusy] = useState(false);
  const [listening, setListening] = useState(false);
  const [speakReplies, setSpeakReplies] = useState(false);
  const recognitionRef = React.useRef<any>(null);
  //  G185 (FU-3512) - the browser's own speech engines, NOT this platform's: a browser may send the voice, or the words
  //  it reads aloud, to its maker. Said beside each control before it is pressed (lib/browserSpeech.ts), and the
  //  microphone is closed for an entity of faith, care or law (and until the entity's domain has been read)
  const canHear = browserHears();
  const canSpeak = browserReads();
  const closedSubject = useClosedToBrowserVoice(detail?.domain);
  //  review 1 - and while the entity chosen is not the one read: another entity's domain says nothing of it
  const voiceClosed = closedSubject || !detail || (!!detail.vsb_id && detail.vsb_id !== selected);
  const voiceClosedNow = React.useRef(voiceClosed);
  voiceClosedNow.current = voiceClosed;
  const readsHere = useReadsOnDevice();

  // W440 refuter catch: nothing tracked the LIST fetch — the "no VSBs" empty state (and the
  // platform panel) rendered on first paint before the list arrived, and FOREVER after a failed
  // fetch, asserting "no VSBs" when the truth was "list unknown".
  const [vsbsState, setVsbsState] = useState<'loading' | 'ready' | 'error'>('loading');
  const [vsbsErr, setVsbsErr] = useState('');   // W1049 - what the failed read of the list was
  useEffect(() => {
    axios.get('/api/v1/vsb').then(r => {
      const ents: VSBRow[] = r.data.entities || [];
      setVsbs(ents);
      setVsbsState('ready');
      // Honour a ?vsb=<id> deep-link (e.g. "Open in Cockpit" from the Spawn Studio); else prefer an established VSB.
      const want = new URLSearchParams(window.location.search).get('vsb');
      //  W1253 - with no ?vsb=, the entity whose Converse message is kept comes first: a sign-in returns to it
      const chosen = (want && ents.find(e => e.vsb_id === want)) || ents.find(e => !!takeDraft(converseDraft(e.vsb_id)))
        || ents.find(e => e.has_board) || ents[0];
      if (chosen) setSelected(chosen.vsb_id);
    }).catch((e: unknown) => { setVsbsErr(errorMessage(e)); setVsbsState('error'); });
    axios.get('/api/v1/mgmt/standards').then(r => setStandards(r.data.standards || [])).catch(noteRead('the management standards'));
    axios.get('/api/v1/bto/components').then(r => setBtoComponents(r.data.components || [])).catch(noteRead('the transformation components'));
    axios.get('/api/v1/deliverables/output-formats').then(r => {
      if (Array.isArray(r.data?.live) && r.data.live.length) setDelivFormats(r.data.live.map((f: any) => ({ id: f.id, label: f.label })));
    }).catch(noteRead('the output formats'));
  }, []);

  // §13 (W338) — drift honesty reaches the USER: the shipped-body manifest (stale flag + reason)
  // is read on selection and after every ship — previously no UI ever read the stale flag, so a
  // drifted shipped body was invisible end-to-end.
  const [shipState, setShipState] = useState<Dict | null>(null);
  const [shipErr, setShipErr] = useState('');   // W1049 - a failed read of the shipped body that is not a 404
  //  P3.7 (W586) — §13 the repo's own tree, its files and the archive. `repoTree === null` means NOT
  //  LOADED and is never conflated with an empty repo; `repoNone` carries the backend's own sentence for
  //  an entity that HAS no repo, which is a different fact from one whose declared tree is empty.
  const [repoTree, setRepoTree] = useState<string[] | null>(null);
  const [repoNone, setRepoNone] = useState('');
  const [repoErr, setRepoErr] = useState('');
  const [repoFile, setRepoFile] = useState<{ path: string; text: string; bytes: string } | null>(null);
  const [repoBusy, setRepoBusy] = useState('');
  //  a BRACED function, deliberately: inserting a statement into a concise arrow body silently makes the inserted
  //  line the return value.
  const loadRepoTree = (vid: string) => {
    setRepoTree(null); setRepoNone(''); setRepoErr(''); setRepoFile(null);
    axios.get(`/api/v1/vsb/${vid}/repo`, { validateStatus: () => true }).then(r => {
      if (vid !== selectedRef.current) return;   // W1057 - said under the entity it was read for, never the next
      if (r.status === 200 && Array.isArray(r.data?.tree)) { setRepoTree(r.data.tree as string[]); }
      else if (r.status === 404) { setRepoNone(bodyDetail(r.data, 'This entity has no repository.')); }   // W1012
      else { setRepoErr(`The repository could not be read (HTTP ${r.status}): ${asClause(bodyDetail(r.data, 'no reason given'))}. No tree is shown.`); }   // W1025
    }).catch(() => { if (vid === selectedRef.current) setRepoErr('The repository could not be reached. No tree is shown.'); });
  };
  //  W1049 - a 404 is an entity never shipped, and shows nothing. Every other failure showed nothing too, so a body
  //  whose manifest could not be read gave no sign that whether it is current was unknown; it is said
  const loadShipState = (vid: string) => {
    setShipErr(''); setShipState(null);   // W1057 - another entity's state is never left standing while this one is read
    axios.get(`/api/v1/vsb/${vid}/repo/ship`).then(r => { if (vid === selectedRef.current) setShipState(r.data); })
      .catch((e: any) => {
        if (vid !== selectedRef.current) return;
        setShipState(null);
        if (e?.response?.status !== 404) setShipErr(`Whether the shipped body is current could not be read: ${errorMessage(e)}`);
      });
  };

  useEffect(() => {
    if (!selected) return;
    setLoading(true); setTx(null); setMessages([]); setLastCycle(null); setLedgerErr(''); setTxErr(''); setOrchErr({}); setCycleErr(''); setBtoErr(''); setPlanErr(''); setChatErr(''); setLifecycleMsg(''); setRestoreNote('');
    setCycleHold(null); setGrowthResult(null);   // W503 (FU-059) — never another entity's answer
    const issuedFor = selected;
    Promise.all([
      //  W959 (FU-1181) - a failed read of the entity was the no-entity panel, as if nothing were selected
      axios.get(`/api/v1/vsb/${selected}`)
        .then(r => { if (issuedFor === selectedRef.current) clearRead('the entity'); return r.data; })
        .catch(e => { if (issuedFor === selectedRef.current) noteRead('the entity')(e); return null; }),
      axios.get('/api/v1/business-plan', { params: { scope: selected } }).then(r => ({ data: r.data, err: '' }))
        .catch(e => ({ data: null, err: serverDetail(e, 'Could not load the business plan') })),
      axios.get(`/api/v1/economy/ledger/${selected}`).then(r => ({ data: r.data, err: '' }))
        .catch(e => ({ data: null, err: serverDetail(e, 'Could not load the ledger') })),
    ]).then(([d, p, l]) => {
      if (issuedFor !== selectedRef.current) return;
      setDetail(d); setPlan(p.data); setPlanErr(p.err); setLedger(l.data); setLedgerErr(l.err); setLoading(false);
    });
    loadDeliverables(selected);
    loadShipState(selected);
    loadRepoTree(selected);          // P3.7 (W586) — §13 the repo's declared tree, per entity
    // W508 (P2.8(2)) — `cascadeTick` is in the deps so saving a cascade edit re-reads the entity and
    // the stage count on the summary line above is not left stale after a change the user just made.
  }, [selected, cascadeTick]);

  // W299 — the §13 GROWTH machinery reaches the user for THEIR entity (repo ship · repo cascade ·
  // evolve had zero UI callers); W300 — instruct THEIR Chief (apex delegation scoped to this VSB).
  const [growthBusy, setGrowthBusy] = useState('');
  //  W344 - actions never fail silently. W1051 - and each says its failure beside its own button: one line above the
  //  entity picker said all four, away from the tab each is on, and three of them never cleared it
  const [txErr, setTxErr] = useState('');
  const [orchErr, setOrchErr] = useState<Record<string, string>>({});
  const [cycleErr, setCycleErr] = useState('');
  const [btoErr, setBtoErr] = useState('');
  const [growthResult, setGrowthResult] = useState<Dict | null>(null);

  //  P3.7 (W586) — a tree entry opens its file THROUGH axios, so the Bearer that lib/auth.ts's request
  //  interceptor attaches travels with it. A raw anchor to this user-scoped route would carry no token
  //  and 401 the moment auth is on, which is the D-BEARER class the bar names. `selected` is the
  //  component-level entity; the effect's own `issuedFor` is local to the effect and invisible here.
  const openRepoFile = (path: string) => {
    if (!selected) return;
    const issuedFor = selected;   // W1057 - a file opened for one entity is never shown under the next
    setRepoBusy(path); setRepoFile(null); setRepoErr('');
    axios.get(`/api/v1/vsb/${selected}/repo/file`, {
      params: { path }, responseType: 'text', transformResponse: [(d: unknown) => d],
      validateStatus: () => true,
    }).then(r => {
      if (issuedFor !== selectedRef.current) return;
      if (r.status === 200) setRepoFile({ path, text: String(r.data ?? ''), bytes: String(r.headers?.['x-repo-bytes'] ?? '') });
      //  W1030 - the refusal's reason, read from the text the read asked for: it said the status alone
      else {
        const why = (() => { try { return bodyDetail(JSON.parse(String(r.data ?? '')), 'no reason given'); }
                             catch { return 'no reason given'; } })();
        setRepoErr(`${path} did not open (HTTP ${r.status}): ${asClause(why)}. Nothing is shown as its contents.`);
      }
    }).catch(() => { if (issuedFor === selectedRef.current) setRepoErr(`${path} could not be fetched. Nothing is shown as its contents.`); })
      .finally(() => setRepoBusy(''));
  };

  //  P3.7 (W586) — LIST THIS ENTITY'S PRODUCTS on the marketplace. The route exists and the clause says
  //  the products ARE listed, so something has to invoke it: a mechanism nobody calls leaves the claim
  //  exactly as true as the commercialise stage's label was. Through axios, because the route checks
  //  that the caller owns the entity.
  const [listedResult, setListedResult] = useState<Dict | null>(null);
  useEffect(() => { setListedResult(null); }, [selected]);   // W1057 - one entity's listing never stands under the next
  const listEntityProducts = () => {
    if (!selected) return;
    const issuedFor = selected;   // W1057 - said under the entity it was asked for, never the next
    setRepoBusy('listing'); setListedResult(null); setRepoErr('');
    axios.post(`/api/v1/marketplace/listings/from-entity/${selected}`, {}, { validateStatus: () => true })
      .then(r => {
        if (issuedFor !== selectedRef.current) return;
        if (r.status === 200) setListedResult(r.data as Dict);
        else setRepoErr(`The products were not listed (HTTP ${r.status}): ${asClause(bodyDetail(r.data, 'no reason given'))}. Nothing was added to the marketplace.`);   // W1025
      })
      .catch(() => { if (issuedFor === selectedRef.current) setRepoErr('The marketplace could not be reached. Nothing was listed.'); })
      .finally(() => setRepoBusy(''));
  };

  //  the archive is fetched as a blob through the SAME authenticated client and saved from an object
  //  URL, so the download carries the token instead of being a link the browser follows unauthenticated.
  const downloadRepoZip = () => {
    if (!selected) return;
    const issuedFor = selected;   // W1057 - its failure is said under the entity it was asked for
    setRepoBusy('zip'); setRepoErr('');
    axios.get(`/api/v1/vsb/${selected}/repo/zip`, { responseType: 'blob', validateStatus: () => true })
      .then(async r => {
        //  W1025 - the archive is asked for as a blob, so a refusal's body is a blob too: its reason is read from it
        if (r.status !== 200) {
          const why = await (r.data as Blob).text().then(t => bodyDetail(JSON.parse(t), 'no reason given'), () => 'no reason given');
          if (issuedFor === selectedRef.current) setRepoErr(`The archive was not produced (HTTP ${r.status}): ${why}`);
          return;
        }
        const url = URL.createObjectURL(r.data as Blob);
        const a = document.createElement('a');
        a.href = url; a.download = `${selected}-repo.zip`;
        document.body.appendChild(a); a.click(); a.remove();
        URL.revokeObjectURL(url);
      })
      .catch(() => { if (issuedFor === selectedRef.current) setRepoErr('The archive could not be fetched.'); })
      .finally(() => setRepoBusy(''));
  };
  // W503 (FU-059) — a 200 that HELD, kept apart from a cycle that ran
  const [cycleHold, setCycleHold] = useState<Dict | null>(null);
  const [chiefText, setChiefText] = useState('');
  const [chiefBusy, setChiefBusy] = useState(false);
  const [chiefResult, setChiefResult] = useState<Dict | null>(null);
  //  W1055 - one entity's instruction, answer and failure are never left under another's Chief
  useEffect(() => { setChiefText(''); setChiefResult(null); setChiefBusy(false); }, [selected]);
  //  W1715 (FU-1860) - THE ENTITY'S OWN BOARD AND WORK-BUDGET FIGURE, from its own routes (a founder's, with sign-in
  //  on), each read tied to the entity it was asked for (the W503 pattern) and its failure said in its place
  const [entityBoard, setEntityBoard] = useState<Dict | null>(null);
  const [entityBudget, setEntityBudget] = useState<Dict | null>(null);
  const [boardErr, setBoardErr] = useState('');
  const [budgetErr, setBudgetErr] = useState('');
  useEffect(() => {
    setEntityBoard(null); setEntityBudget(null); setBoardErr(''); setBudgetErr('');
    if (!selected || tab !== 'chief') return;
    const issuedFor = selected;
    axios.get(`/api/v1/vsb/${issuedFor}/board`)
      .then(r => { if (issuedFor === selectedRef.current) setEntityBoard(r.data); })
      .catch(e => { if (issuedFor === selectedRef.current) setBoardErr(`This entity's Board could not be read: ${axiosDetail(e, errorMessage(e))}`); });
    axios.get(`/api/v1/vsb/${issuedFor}/work-budget`)
      .then(r => { if (issuedFor === selectedRef.current) setEntityBudget(r.data); })
      .catch(e => { if (issuedFor === selectedRef.current) setBudgetErr(`This entity's work-budget figure could not be read: ${axiosDetail(e, errorMessage(e))}`); });
  }, [selected, tab]);
  //  W1715 (FU-1971) - the founder turns their entity's tending on or off; the re-screen is not theirs to turn off
  const [tendingBusy, setTendingBusy] = useState(false);
  const [tendingMsg, setTendingMsg] = useState('');
  useEffect(() => { setTendingBusy(false); setTendingMsg(''); }, [selected]);
  const setTending = async (on: boolean) => {
    if (!selected) return;
    const issuedFor = selected;
    setTendingBusy(true); setTendingMsg('');
    try {
      const r = await axios.post(`/api/v1/vsb/${issuedFor}/tending`, { auto_economy: on });
      if (issuedFor !== selectedRef.current) return;
      const flags = (r.data as any)?.flags ?? {};
      setOperating(o => (o ? { ...o, auto_economy: flags.auto_economy, auto_compliance: flags.auto_compliance } : o));
      setTendingMsg(String((r.data as any)?.basis ?? ''));
    } catch (e: any) {
      if (issuedFor !== selectedRef.current) return;
      setTendingMsg(`Not changed: ${axiosDetail(e, errorMessage(e))}`);
    } finally {
      if (issuedFor === selectedRef.current) setTendingBusy(false);
    }
  };

  // W452 — a Mode 3 gate refusal arrives as a dict {error, gate, status, …}: render the gate, not '[object Object]'
  const detailText = (d: any): string => (d && typeof d === 'object')
    ? (d.error ? `${d.error} — gate '${d.gate}' is ${d.status}${typeof d.clear_by === 'string' ? `. ${d.clear_by}` : ''}` : JSON.stringify(d))
    : String(d ?? 'failed');
  // W503 (FU-263) — 'apply' was missing entirely: the cockpit filed proposals and Change Control
  // approved them, and nothing in the product then APPLIED one, so the genome mutation needed an API
  // call the Owner could not make. W493's self-check saw the symptom — `generation_advanced` produced
  // and read by nothing.
  const runGrowth = async (kind: 'ship' | 'cascade' | 'evolve' | 'apply') => {
    if (!selected) return;
    // W503 (FU-059) — TIED TO THE ENTITY IT WAS ISSUED FOR. These read `selected` after the await, so
    // switching entity mid-request showed one enterprise's answer on another's screen. W468 fixed this
    // for the ledger with exactly this pattern; the growth actions never got it.
    const issuedFor = selected;
    setGrowthBusy(kind); setGrowthResult(null);
    try {
      const url = kind === 'ship' ? `/api/v1/vsb/${issuedFor}/repo/ship`
        : kind === 'cascade' ? `/api/v1/vsb/${issuedFor}/repo/cascade`
        : kind === 'apply' ? `/api/v1/vsb/${issuedFor}/evolution/apply`
        : `/api/v1/vsb/${issuedFor}/evolve`;
      const body = kind === 'evolve' ? { trigger: 'cockpit' } : {};
      const r = await axios.post(url, body);
      if (issuedFor !== selectedRef.current) { setGrowthBusy(''); return; }   // W503 — another entity is on screen now
      setGrowthResult({ kind, ...r.data });
      loadShipState(selected);   // W338 — the staleness banner reflects the ship immediately
      loadRepoTree(selected);    // P3.7 (W586) — a ship REGENERATES the repo, so the tree is re-read too
    } catch (e: any) {
      setGrowthResult({ kind, forEntity: issuedFor,
                        error: (issuedFor !== selectedRef.current ? `${issuedFor}: ` : '')
                               + detailText(e?.response?.data?.detail ?? errorMessage(e)) });
    }
    setGrowthBusy('');
  };

  // W663 (FU-704) - THE REVIEW GATES OF THE ENTITY ON SCREEN. A pending gate could be decided only on the
  // Genesis page in the session that established the entity; this page opens any entity, so it decides here.
  const [gates, setGates] = useState<Dict | null>(null);
  const [gateMsg, setGateMsg] = useState('');
  // TIED TO THE ENTITY IT WAS ISSUED FOR (the W503 pattern above): an answer that arrives after the founder
  // has switched entity is not shown on the entity now on screen.
  const loadGates = async (id: string) => {
    try {
      const r = await axios.get(`/api/v1/vsb/${id}/review-gates`);
      if (id !== selectedRef.current) return;
      setGates(r.data);
    } catch (e: any) {
      if (id !== selectedRef.current) return;
      setGates(null); setGateMsg(`Review gates could not be read: ${detailText(e?.response?.data?.detail ?? errorMessage(e))}`);
    }
  };
  useEffect(() => { setGates(null); setGateMsg(''); if (selected && tab === 'chief') loadGates(selected); }, [selected, tab]);
  //  W1798 (G14; P5.14 clause 6): Approve and Reject open the decision card for the gate; it is decided only from it
  const [decidingGate, setDecidingGate] = useState<string | null>(null);
  const decideGate = async (stage: string, decision: 'approve' | 'reject') => {
    setDecidingGate(null);
    if (!selected) return;
    const issuedFor = selected;
    setGateMsg('');
    try {
      const r = await axios.post(`/api/v1/vsb/${issuedFor}/review-gates/${stage}/decision`, { decision });
      if (issuedFor !== selectedRef.current) return;
      setGateMsg(`${stage}: ${r.data?.status ?? decision}. The entity now reads "${r.data?.entity_status ?? 'status not returned'}".`);
      await loadGates(issuedFor);
    } catch (e: any) {
      if (issuedFor !== selectedRef.current) return;
      setGateMsg(`Not decided: ${detailText(e?.response?.data?.detail ?? errorMessage(e))}`);
    }
  };

  // P3.30 (ledger v16 R3.10) - THE BOARD PACK OF THE ENTITY ON SCREEN. It could be assembled only on the Genesis
  // page in the session that established the entity, and its history was read by nothing. Every answer is
  // TIED TO THE ENTITY IT WAS ISSUED FOR (the W503 pattern above), and a refusal - a review gate holds the
  // pack, as does a pending name or a missing concept - is shown as text through detailText.
  const [pack, setPack] = useState<Dict | null>(null);
  const [packList, setPackList] = useState<Dict | null>(null);
  const [packBusy, setPackBusy] = useState(false);
  const [packMsg, setPackMsg] = useState('');
  const loadPacks = async (id: string) => {
    try {
      const r = await axios.get(`/api/v1/vsb/${id}/board-packs`);
      if (id !== selectedRef.current) return;
      setPackList(r.data);
    } catch (e: any) {
      if (id !== selectedRef.current) return;
      setPackList(null); setPackMsg(`The board pack history could not be read: ${detailText(e?.response?.data?.detail ?? errorMessage(e))}`);
    }
  };
  const loadLatestPack = async (id: string) => {
    try {
      const r = await axios.get(`/api/v1/vsb/${id}/board-pack`);
      if (id !== selectedRef.current) return;
      setPack(r.data);
    } catch (e: any) {
      if (id !== selectedRef.current) return;
      setPack(null);
      // a 404 is "none assembled yet", which the history's own count says; anything else is said here
      if (e?.response?.status !== 404) setPackMsg(`The latest board pack could not be read: ${detailText(e?.response?.data?.detail ?? errorMessage(e))}`);
    }
  };
  useEffect(() => {
    setPack(null); setPackList(null); setPackMsg(''); setPackBusy(false);
    if (selected && tab === 'chief') { loadPacks(selected); loadLatestPack(selected); }
  }, [selected, tab]);
  const assemblePack = async () => {
    if (!selected) return;
    const issuedFor = selected;
    setPackBusy(true); setPackMsg('');
    try {
      const r = await axios.post(`/api/v1/vsb/${issuedFor}/board-pack`);
      if (issuedFor !== selectedRef.current) return;
      setPack(r.data);
      await loadPacks(issuedFor);
    } catch (e: any) {
      if (issuedFor !== selectedRef.current) return;
      setPackMsg(`Not assembled: ${detailText(e?.response?.data?.detail ?? errorMessage(e))}`);
    }
    if (issuedFor === selectedRef.current) setPackBusy(false);
  };

  // P3.30 (ledger v16 R2.9) - A FOUNDER WRITES A BODY SECTION IN THEIR OWN WORDS. The route has existed since
  // W655 and no page called it, so an entity born on the floor could never leave "body pending" from the UI.
  // Which sections are offered is read from the entity's own record (body_pending / body_absent), never typed
  // here; the server decides what it accepts and its refusal is shown as text. The concept has its own route.
  const [bodyDraft, setBodyDraft] = useState<Record<string, string>>({});
  const [bodyBusy, setBodyBusy] = useState('');
  const [bodyMsg, setBodyMsg] = useState('');
  useEffect(() => { setBodyDraft({}); setBodyBusy(''); setBodyMsg(''); }, [selected]);
  const saveBodySection = async (section: string) => {
    if (!selected) return;
    const issuedFor = selected;
    const text = (bodyDraft[section] ?? '').trim();
    if (!text) return;
    setBodyBusy(section); setBodyMsg('');
    let saved: Dict | null = null;
    try {
      const r = section === 'concept'
        ? await axios.post(`/api/v1/vsb/${issuedFor}/concept`, { concept: text })
        : await axios.post(`/api/v1/vsb/${issuedFor}/body/${encodeURIComponent(section)}`, { text });
      saved = r.data ?? {};
    } catch (e: any) {
      if (issuedFor === selectedRef.current) {
        setBodyMsg(`${section}: NOT recorded — ${detailText(e?.response?.data?.detail ?? errorMessage(e))}`);
        setBodyBusy('');
      }
      return;
    }
    if (issuedFor !== selectedRef.current) return;
    setBodyDraft(d => ({ ...d, [section]: '' }));
    setBodyMsg(`${section}: recorded as your own words. The entity now reads "${String(saved?.status ?? 'status not returned')}"${saved?.status_basis ? ` — ${String(saved.status_basis)}` : ''}.`);
    try {
      const d = await axios.get(`/api/v1/vsb/${issuedFor}`);
      if (issuedFor === selectedRef.current) setDetail(d.data);
    } catch {
      if (issuedFor === selectedRef.current) setBodyMsg(m => `${m} The record could not be re-read, so the list above may be out of date: reload the page.`);
    }
    if (issuedFor === selectedRef.current) setBodyBusy('');
  };

  const instructChief = async () => {
    if (!selected || !chiefText.trim()) return;
    const issuedFor = selected;   // W1055 - the answer is said under the entity it was issued for (the W503 pattern)
    setChiefBusy(true); setChiefResult(null);
    try {
      //  W1714 (FU-1859) - the entity's own Chief route: it names no owner and no scope (the server stamps both)
      const r = await axios.post(`/api/v1/vsb/${issuedFor}/chief/instruct`, {
        instruction: chiefText, cascade_to_ceo: true,
      });
      if (issuedFor !== selectedRef.current) return;
      setChiefResult(r.data);
      setChiefText('');
    } catch (e: any) {
      if (issuedFor !== selectedRef.current) return;
      //  W1055 - said as an instruction not passed: the bare reason said nothing of what had failed
      setChiefResult({ error: `Not instructed: ${axiosDetail(e, errorMessage(e))}` });
    }
    setChiefBusy(false);
  };

  const runTransformation = async () => {
    if (!selected) return;
    setTxRunning(true); setTx(null); setTxErr('');
    try {
      const objective = plan?.mission || detail?.challenge || `Advance ${detail?.name || 'the venture'}`;
      const r = await axios.post('/api/v1/transformation/orchestrate',
        { objective, scope: selected, owner_id: detail?.owner_id || 'Owner', deep: false });
      setTx(r.data);
      //  W1028 - a refusal is said by its reason: this said every failure, a refusal included, as an unreachable server
    } catch (e) { setTxErr(`The transformation failed: ${errorMessage(e)}`); }   // W344
    setTxRunning(false);
  };

  // The Chief delivers a single objective via the autonomous in-house workflow TREE — grounded in THIS
  // VSB (scope=selected), governed + sealed into the UEG chain. Mirrors the Business Plan page action.
  const orchestrateObjective = async (oid: string) => {
    if (!selected) return;
    setObjOrch(oid); setOrchErr(m => ({ ...m, [oid]: '' }));
    try {
      const r = await axios.post(`/api/v1/business-plan/objective/${oid}/orchestrate`, { scope: selected });
      if (r.data?.tree) setObjOrchResult(m => ({ ...m, [oid]: r.data.tree }));
      else setOrchErr(m => ({ ...m, [oid]: 'Orchestration ran but returned no delivery tree.' }));
    } catch (e: any) { setOrchErr(m => ({ ...m, [oid]: `Orchestration failed: ${detailText(e?.response?.data?.detail ?? errorMessage(e))}` })); }   // W1028
    setObjOrch('');
  };

  //  P3.2 clause (3) — the roster row for the entity on screen, with BOTH cycle counts and their basis.
  useEffect(() => {
    if (!selected) { setOperating(null); return; }
    axios.get<Dict>('/api/v1/economy/living-vsbs', { validateStatus: () => true })
      .then(r => {
        if (r.status !== 200 || !r.data) {
          setOperating(null);
          //  W1025 - with the server's reason when it gave one
          setOperatingErr(`The living roster is not reporting (HTTP ${r.status}): ${asClause(bodyDetail(r.data, 'no reason given'))}. That is a statement about `
            + `reachability, not about whether this entity has operated.`);
          return;
        }
        const rows: Dict[] = (r.data as any).living_vsbs || [];
        const row = rows.find((v: any) => v.vsb_id === selected) || null;
        setOperating(row ? { ...row, _counts_basis: (r.data as any).cycle_counts_basis } : null);
        setOperatingErr(row ? '' : 'This entity is not on the living roster, so the organism is not tending '
          + 'it — which is different from its having run no cycles.');
      })
      .catch(() => {
        setOperating(null);
        setOperatingErr('The living roster could not be reached.');
      });
  }, [selected]);

  // This VSB's living deliverables (§13) — its actual outputs, produced on the native fabric and
  // exportable in any of the in-house formats.
  const loadDeliverables = (vid: string) =>
    axios.get('/api/v1/deliverables', { params: { vsb_id: vid } })
      .then(r => { setDeliverables(r.data.deliverables || []); setDelivReadErr(''); })
      //  W1050 - said as unread: it set the list to none, so the tab counted no outputs for a list it had not read
      .catch((e: unknown) => { setDeliverables([]); setDelivReadErr(`This entity's deliverables could not be read, so the list is not what is there: ${errorMessage(e)}`); });

  const produceDeliverable = async () => {
    if (!selected || !delivBrief.trim()) return;
    setDelivProducing(true); setDelivErr('');
    try {
      await axios.post('/api/v1/deliverables/produce', { type: delivType, brief: delivBrief, vsb_id: selected });
      setDelivBrief('');
      await loadDeliverables(selected);
    } catch (e: any) { setDelivErr(`Produce failed: ${errorMessage(e)}`); }   // W1028 - a refusal with no reason was said as an unreachable server
    setDelivProducing(false);
  };

  const speak = (text: string) => {
    if (!speakReplies || !canSpeak || !text || voiceClosed || voiceClosedNow.current) return;
    try { stopReading(); readAloud(voiceable(text.slice(0, 600)).text, {}); } catch { silenceIsRight('reading a reply aloud is an optional browser feature; the reply is on the page')(); }
  };

  //  W1253 - the Converse box holds what was being written to the entity on screen: kept in this tab as it is typed,
  //  put back when that entity opens again (after a sign-in, a reload or a visit elsewhere), dropped once a reply came
  useEffect(() => {
    const kept = selected ? takeDraft(converseDraft(selected)) : '';
    setKeptMsg(kept);
    setChatInput(kept);
  }, [selected]);

  const sendChat = async (override?: string) => {
    const msg = (override ?? chatInput).trim();
    if ((!msg && !pendingImage) || chatting || !selected) return;
    const img = pendingImage;
    setMessages(m => [...m, { role: 'you', text: msg || '(image)', attached: !!img }]);
    setChatInput(''); setPendingImage(null); setChatting(true); setChatErr('');
    try {
      const body: Record<string, any> = { message: msg || 'What is in this image?', context: 'vsb', vsb_id: selected };
      if (img) body.image_base64 = img.b64;
      if (chatLang) body.language = chatLang;
      const r = await axios.post('/api/v1/avatar/chat', body, { headers: fromBox('cockpit-converse') });
      const reply = r.data.response || '(no response)';
      setMessages(m => [...m, { role: 'vsb', text: reply, served_by: r.data.served_by, is_external: r.data.is_external,
                               image_understood: r.data.image_understood, image_served_by: r.data.image_served_by, image_is_external: r.data.image_is_external,
                               image_status: r.data.image_status, attached_requested: Boolean(pendingImage),
                               language_requested: r.data.language ?? null, language_honoured: r.data.language ?? null }]);
      dropDraft(converseDraft(selected), msg);   // W1253 - the message has done its work: a reply came
      speak(reply);
    } catch (e: unknown) {
      //  W1052 - said as the failure it was, beside the input: it was put in the conversation in the avatar's own voice,
      //  one fixed sentence whatever the failure was
      setChatErr(`No reply came: ${errorMessage(e)}`);
    }
    setChatting(false);
  };

  const attachImage = (file?: File) => {
    if (!file) return;
    const reader = new FileReader();
    reader.onload = () => {
      const dataUrl = String(reader.result || '');
      const b64 = dataUrl.includes(',') ? dataUrl.split(',')[1] : dataUrl;   // strip data: prefix
      if (b64) setPendingImage({ b64, name: file.name });
    };
    reader.readAsDataURL(file);
  };

  //  G185 - a listening still open when the entity on screen becomes a closed one is stopped, its words dropped; and a
  //  reply being read is stopped (review 1)
  useEffect(() => {
    if (voiceClosed) { stopReading(); try { recognitionRef.current?.abort?.(); } catch { silenceIsRight('the browser speech recognition may already have stopped')(); } }
  }, [voiceClosed]);

  const listenVoice = () => {
    if (!canHear || voiceClosed) return;
    if (listening) { try { recognitionRef.current?.stop(); } catch { silenceIsRight('the browser speech recognition may already have stopped')(); } return; }
    const rec = openRecogniser('en-GB');
    recognitionRef.current = rec;
    rec.interimResults = false; rec.maxAlternatives = 1;
    rec.onresult = (e: any) => {
      const transcript = e.results?.[0]?.[0]?.transcript || '';
      if (transcript) { setChatInput(transcript); sendChat(transcript); }   // speak → transcribe → send
    };
    rec.onend = () => setListening(false);
    rec.onerror = () => setListening(false);
    try { rec.start(); setListening(true); } catch { setListening(false); }
  };

  const runCycle = async () => {
    if (!selected || cycling) return;
    const issuedFor = selected;
    setCycling(true); setCycleErr('');
    try {
      // W414 — this posted only { vsb_id }, and the backend defaulted revenue to 10000.0. Every
      // click therefore ran a cycle on ten thousand WST that nobody earned, writing the resulting
      // distributions to the real ledger. The figure is now supplied explicitly, and zero is zero.
      const r = await axios.post('/api/v1/economy/cycle', {
        vsb_id: issuedFor,
        revenue: Number(cycleRevenue) || 0,
      });
      const l = await axios.get(`/api/v1/economy/ledger/${issuedFor}`).then(x => ({ data: x.data, err: '' }))
        .catch(e => ({ data: null, err: serverDetail(e, 'Could not load the ledger') }));
      if (issuedFor === selectedRef.current) {
        setLastCycle(r.data.cycle || null);
        // W503 (FU-059) — a 200 whose `cycle` is null is a HOLD, and `governance` said why. Both were
        // discarded, so a held cycle rendered as nothing at all: the "Latest metabolic cycle" card
        // simply vanished, which reads as an entity that has never run one.
        setCycleHold(r.data.cycle ? null : (r.data.governance
          || { status: 'no_cycle', note: 'The cycle returned no result and no reason.' }));
        setLedger(l.data); setLedgerErr(l.err);
      }
    } catch (e: any) {
      // W344 · W468 — the server's reason, when it gave one; named for its entity when another is on screen by now
      setCycleErr((issuedFor !== selectedRef.current ? `${issuedFor}: ` : '') + serverDetail(e, 'The cycle failed'));
    }
    setCycling(false);
  };

  const configureBto = async () => {
    if (btoBusy) return;
    setBtoBusy(true); setBtoErr('');
    try {
      const r = await axios.post('/api/v1/bto/configure',
        { entity_name: detail?.name || 'Enterprise', components: btoSel, product_resources: [] });
      setBtoBlueprint(r.data);
      //  W1028 - a refusal is said by its reason: this said every failure, a refusal included, as an unreachable server
    } catch (e) { setBtoErr(`The configuration failed: ${errorMessage(e)}`); }   // W344
    setBtoBusy(false);
  };

  const board = detail?.board || {};
  const economy = detail?.economy || {};
  const waterfall: Dict = economy.waterfall || {};
  const chief = board.chief || {};
  const directors: Dict[] = board.directors || [];
  const swarm = detail?.native_swarm || {};

  return (
    <div className="space-y-8 pb-24">
      <ReadFailures failures={readFailures} />
      <header>
        <p className="text-xs font-black uppercase tracking-[0.3em] text-accent-2 mb-2">IDBO · VSB Enterprise</p>
        <h1 className="text-4xl @[640px]:text-5xl font-black tracking-tight text-ink uppercase italic">VSB Cockpit</h1>
        <p className="text-ink-muted font-bold mt-2 max-w-2xl leading-relaxed">
          Interact with a generated VSB IDBO Enterprise — its organisational structure, the Chief
          &amp; Board, its business plan, the management systems (BMS · QMS · DCS · EMS),
          and an end-to-end transformation run. All live from Workstation's <span className="text-accent-2">own</span> in-house systems.
          Each entity's own status, and what it was derived from, is shown on its card.
        </p>
        {/* W2411 (G14; P11.20 clause 1) - the entity on screen: name, mark and accent on its chip, for every tab */}
        {selected && <div className="mt-3"><EntityChip key={selected} vsbId={selected} /></div>}
      </header>

      {/* VSB selector — searchable (the established-VSB list can grow large) */}
      {(() => {
        const q = vsbFilter.trim().toLowerCase();
        // W394 — this store holds 1,552 entities across only 45 distinct names, so the list was
        // rendered in raw API order and the entity you just created sat hundreds of rows down a
        // 1,552-option <select>. Newest first, and only a capped window is rendered: a dropdown with
        // fifteen hundred children is not a chooser, it is a wall.
        const recent = [...vsbs].sort((a, b) => {
          const ts = (v: VSBRow) => {
            const c: unknown = (v as unknown as { created_at?: unknown }).created_at;
            if (typeof c === 'number') return c;
            const parsed = Date.parse(String(c ?? ''));
            return Number.isNaN(parsed) ? 0 : parsed;
          };
          return ts(b) - ts(a);
        });
        const filtered = q
          ? recent.filter(v => `${v.name || ''} ${v.domain || ''} ${v.entity_type || ''} ${v.vsb_id}`.toLowerCase().includes(q))
          : recent;
        const OPTION_CAP = 50;
        const capped = filtered.slice(0, OPTION_CAP);
        const hiddenCount = filtered.length - capped.length;
        // keep the current selection selectable even if filtered or capped out
        const options = (selected && !capped.some(v => v.vsb_id === selected))
          ? [...capped, ...vsbs.filter(v => v.vsb_id === selected)]
          : capped;
        // W393 — with no established VSB the whole page is inert: `detail` is null, so nothing below
        // renders, and the only guidance used to be an UNSELECTABLE <option> inside a dropdown —
        // text that tells you to go somewhere and does nothing when you click it. Give the dead end
        // a real way out instead.
        if (vsbsState === 'error') {
          return (
            <Card className="p-8 text-center border-dashed border-subtle">
              {/* W1049 - with what happened: it said the backend was unreachable whatever the failure was */}
              <p role="alert" data-testid="cockpit-list-error" className="text-warn font-black text-xs">
                The VSB list could not be read, so this is not &ldquo;no VSBs&rdquo;: the list is unknown. {vsbsErr}
              </p>
            </Card>
          );
        }
        if (vsbsState === 'ready' && vsbs.length === 0) {
          return (
            <Card className="p-8 text-center border-dashed border-subtle">
              <Building2 size={26} className="mx-auto text-ink-muted mb-3" />
              <p className="text-ink-secondary font-semibold text-xs mb-2">
                No established VSB enterprises yet
              </p>
              <p className="text-ink-muted text-xs font-semibold max-w-md mx-auto leading-relaxed mb-5">
                The cockpit opens a VSB IDBO enterprise — its Board, business plan and
                management systems. Establish one first and it will appear here.
              </p>
              <div className="flex gap-2 justify-center flex-wrap">
                <Button type="button" onClick={() => { window.location.href = '/vsb-spawn'; }}>
                  Open VSB Spawn Studio
                </Button>
                <Button
                  type="button"
                  variant="outline"
                  onClick={() => { window.location.href = '/genesis'; }}
                  className="border-subtle text-ink-muted"
                >
                  Start a Genesis journey
                </Button>
              </div>
            </Card>
          );
        }
        return (
          <Card className="p-5 flex items-center gap-3 flex-wrap">
            <Building2 size={18} className="text-accent-2 shrink-0" />
            {vsbs.length > 8 && (
              <input aria-label="Filter VSBs" value={vsbFilter} onChange={e => setVsbFilter(e.target.value)}
                placeholder="Filter by name, domain, type, id…"
                className="min-w-[180px] bg-overlay border border-subtle rounded-xl p-3 text-xs text-ink-secondary" />
            )}
            <select aria-label="Select VSB" value={selected} onChange={e => setSelected(e.target.value)}
              className="flex-1 min-w-[240px] bg-surface border border-subtle rounded-xl p-3 text-sm text-ink">
              {vsbs.length === 0 && <option value="">No established VSBs yet — spawn one in the VSB Spawn Studio</option>}
              {vsbs.length > 0 && options.length === 0 && <option value="">No VSB matches “{vsbFilter}”</option>}
              {options.map(v => <option key={v.vsb_id} value={v.vsb_id}>{v.name || v.vsb_id}{v.domain ? ` · ${domainLabel(v.domain)}` : ''}{v.has_board ? ' ✓' : ''}</option>)}
            </select>
            {vsbs.length > 8 && (
              // Never truncate silently: a capped list that looks complete is worse than a long one.
              <span className="text-xs font-black uppercase text-ink-muted shrink-0">
                {hiddenCount > 0
                  ? `newest ${capped.length} of ${filtered.length}${q ? '' : ` · ${vsbs.length} total`} — filter to narrow`
                  : q ? `${filtered.length} of ${vsbs.length}` : `${vsbs.length} VSBs`}
              </span>
            )}
            {loading && <Loader2 size={16} className="animate-spin text-accent-2" />}
          </Card>
        );
      })()}

      {/* W440 — the VBS management systems are PLATFORM singletons, not per-VSB state: they
          operate (and render) even before any VSB is established, so the honest empty state above
          is not a dead end and CI (which has no VSBs) still exercises the panel. */}
      {!detail && vsbsState !== 'loading' && (
        <div className="space-y-3">
          <h4 className="text-xs font-semibold text-ink-muted">Platform management systems — operating now (no VSB required)</h4>
          <VBSSystemsPanel />
        </div>
      )}

      {detail && (
        <>
          <div className="flex gap-2 flex-wrap p-1 rounded-2xl bg-surface border border-subtle w-fit">
            {TABS.map(([id, label, Icon]) => (
              <button key={id} type="button" onClick={() => setTab(id)}
                className={`px-4 py-2 rounded-xl text-xs font-semibold transition-all flex items-center gap-2 ${tab === id ? 'bg-surface-raised text-accent-2 shadow-lg' : 'text-ink-muted hover:text-ink'}`}>
                <Icon size={13} /> {label}
              </button>
            ))}
          </div>

          {/* Organisation */}
          {tab === 'org' && (
            <div className="space-y-4">
              {selected && <Card className="p-6"><SeatsPanel vsbId={selected} /></Card>}{/* W1800 (P5.8 clause 1) */}
              {selected && <Card className="p-6"><EntityAssetsPanel vsbId={selected} /></Card>}{/* G136c (FU-3141) */}
              {selected && <Card className="p-6"><ServiceIdentityPanel vsbId={selected} /></Card>}{/* G136c (FU-3129) */}
              {selected && <Card className="p-6"><EntityIvvaCard vsbId={selected} /></Card>}{/* G147 (FU-3240) */}
              <Card className="p-6 space-y-3">
                <div className="flex items-center justify-between flex-wrap gap-2">
                  <h3 className="text-lg font-black text-ink">{detail.name}{detail.name_pending && <span className="ml-2 align-middle text-xs font-semibold px-1.5 py-0.5 rounded bg-warn/15 text-warn" title="a working slug from the founder's words — name it on the Genesis page">working name — pending the founder's</span>}</h3>
                  <div className="flex gap-2">
                    {/* P3.30 (ledger v16 R5.7) — a value outside the six domains is shown as itself and named as that */}
                    {detail.domain && <Badge color="highlight">{domainLabel(detail.domain)}</Badge>}
                    {/* W496 (FU-100) - an emerald badge asserted a healthy state for every status the
                        entity could carry, including "held" and "body pending". */}
                    {detail.status && (
                      <Badge color={detail.status === 'operating' ? 'emerald-500'
                                    : String(detail.status).startsWith('held') ? 'vital' : 'slate-500'}>{detail.status}</Badge>
                    )}
                    {(detail as any).status_basis && (
                      <span className="text-xs text-ink-muted" data-testid="cockpit-status-basis">{(detail as any).status_basis}</span>
                    )}
                    {/* P3.30 r6 (ledger v16 R2.12) - what "operating" does and does not mean, from the server */}
                    {(detail as any).operating_means && (
                      <span className="basis-full text-xs text-warn" data-testid="cockpit-operating-means">{(detail as any).operating_means}</span>
                    )}
                    {/* W573 (M1 R2.1) — this badge printed "commercialise" on every entity ever
                        established, beside a status of "body pending" whose own basis named four
                        sections still awaiting the owned model. The stage is now DERIVED, and a
                        derived stage can be absent: rendering nothing would leave a reader unable
                        to tell "no stage reached" from "the field did not load", so it is said. */}
                    {detail.stage
                      ? <Badge color="aura">{detail.stage}</Badge>
                      : <Badge color="slate-500">no stage reached</Badge>}
                    {(detail as any).stage_basis && (
                      <span className="text-xs text-ink-muted" data-testid="cockpit-stage-basis">{(detail as any).stage_basis}</span>
                    )}
                  </div>
                </div>
                <p className="text-xs text-ink-muted leading-relaxed">{detail.challenge}</p>
                <p className="text-xs font-mono text-ink-muted">{detail.vsb_id} · realm: {detail.realm} · owner: {detail.owner_id}
                  {/* W753 (FU-1048) — an old record under the single-user label says so; the server gives the label at the read and does not store it */}
                  {detail.owner_stamp?.label && (
                    <span className="ml-1 text-ink-muted" data-testid="cockpit-owner-stamp" title={detail.owner_stamp?.basis || ''}>({detail.owner_stamp.label})</span>
                  )}
                </p>
                {/* W735 (FU-853) — which door established this entity, from its record; the server says when it is not recorded */}
                <p className="text-xs text-ink-muted" data-testid="cockpit-established-through">
                  {(detail as any).established_through
                    ? `Established through the ${String((detail as any).established_through).replace(/_/g, ' ')}.`
                    : `Established through: ${String((detail as any).established_through_basis ?? 'not returned by the server')}`}
                </p>
                {/* W1757 (M19) - the entity's form is a template on this platform: the server's sentence, given at its read */}
                {(detail as any).no_company_formed && (
                  <p className="text-xs text-ink-muted leading-relaxed" data-testid="cockpit-no-company-formed">
                    {(detail as any).economy?.entity_name ? `Template: ${(detail as any).economy.entity_name}. ` : ''}{(detail as any).no_company_formed}
                  </p>
                )}
                {/* P3.30 (ledger v16 R2.9) — the sections this entity's own record lists as awaiting the owned model
                    or never provided, each with a box for the founder's own words. Nothing is listed here that the
                    record does not list. */}
                {(() => {
                  const pend: Record<string, any> = (detail.body_pending && typeof detail.body_pending === 'object') ? detail.body_pending : {};
                  const absent: Record<string, any> = (detail.body_absent && typeof detail.body_absent === 'object') ? detail.body_absent : {};
                  const names = Array.from(new Set([...Object.keys(pend).filter(k => !!pend[k]), ...Object.keys(absent).filter(k => !!absent[k])]));
                  if (names.length === 0) return null;
                  return (
                    <div className="mt-3 pt-3 border-t border-subtle space-y-3" data-testid="cockpit-body-sections">
                      <p className="text-xs font-semibold text-warn">Sections of this entity's body that are not written ({names.length})</p>
                      <p className="text-xs text-ink-muted leading-relaxed">Write any of them in your own words. The server records it as the founder's text, derives the status again, and marks a body that was already shipped as stale.</p>
                      {/* W1767 (M31) - what each section waits on, and "Compose with the model" where the server says a model
                          serves it (the founder's click); "Write it yourself" opens the box below */}
                      <PendingSections vsbId={selected}
                        onWrite={sec => document.getElementById(`cockpit-body-text-${sec}`)?.focus()}
                        onComposed={() => { const id = selected; axios.get(`/api/v1/vsb/${id}`).then(d => { if (id === selectedRef.current) setDetail(d.data); }).catch(noteRead('the entity, after a section was composed')); }} />
                      {names.map(sec => (
                        <div key={sec} className="space-y-1.5" data-testid={`cockpit-body-section-${sec}`}>
                          <p className="text-xs font-bold text-ink-secondary">{sec} <span className="font-normal text-ink-muted">— {pend[sec] ? 'awaiting the owned model' : 'never provided'}</span></p>
                          <textarea id={`cockpit-body-text-${sec}`} aria-label={`Your own words for ${sec}`} value={bodyDraft[sec] ?? ''} onChange={e => setBodyDraft(d => ({ ...d, [sec]: e.target.value }))} rows={3}
                            placeholder={`Write the ${sec} in your own words`}
                            className="w-full bg-surface border border-subtle rounded-xl p-3 text-sm text-ink placeholder:text-ink-muted focus:outline-none focus:border-accent-2/50" />
                          <div className="flex flex-wrap items-center gap-2">
                            <DictateButton subject={detail?.domain} lang={getPrefs().dictationLanguage || getPrefs().language || 'en-US'}
                              onTranscript={text => setBodyDraft(d => ({ ...d, [sec]: (d[sec] ? d[sec] + ' ' : '') + text }))} />
                            <Button type="button" data-testid={`cockpit-body-save-${sec}`} onClick={() => saveBodySection(sec)}
                              disabled={bodyBusy === sec || !(bodyDraft[sec] ?? '').trim()} className="text-xs px-3 py-1">
                              {bodyBusy === sec ? 'Recording…' : `Record my ${sec}`}
                            </Button>
                          </div>
                        </div>
                      ))}
                      {bodyMsg && <p role="status" data-testid="cockpit-body-message" className="text-xs text-warn font-bold">{bodyMsg}</p>}
                    </div>
                  );
                })()}
              </Card>
              <Card className="p-6">
                {/* W574 (M1 R4.4) — THIS IS THE PLATFORM'S STANDING STRUCTURE, NOT THIS ENTITY'S
                    DESIGN. The seven tiers below are a literal in this file and the officer roster
                    behind them is a module literal in swarm.py; no route anywhere creates, renames
                    or removes an officer or a tier, so nothing a user does can change either. Headed
                    "Organisational hierarchy" on an entity's own cockpit, it read as that entity's
                    structure — something the founder had or could have designed. What IS editable
                    is the delivery cascade below, and that is now the distinction the heading makes
                    rather than one a reader has to discover. */}
                <h4 className="text-xs font-semibold text-ink-muted mb-1 flex items-center gap-2"><Workflow size={14} /> The platform's standing organisational structure (apex → operational delivery)</h4>
                <p className="text-xs text-ink-muted mb-4 leading-relaxed">
                  Identical for every VSB and not editable: these seven tiers and the officer roster behind
                  them are fixed in the platform. This entity has not designed them. The delivery cascade
                  below <span className="text-accent">is</span> this entity's own and can be edited.
                </p>
                <div className="flex flex-wrap items-center gap-2 text-xs font-black uppercase tracking-wider">
                  {['Chief of Board', 'Board of Directors', 'AI CEO', 'C-Suite', 'Centres of Excellence', 'Business Transformation Office', 'Build-to-Order'].map((t, i, a) => (
                    <React.Fragment key={t}>
                      <span className="px-3 py-1.5 rounded-lg bg-surface border border-subtle text-ink-secondary">{t}</span>
                      {i < a.length - 1 && <span className="text-accent-2">→</span>}
                    </React.Fragment>
                  ))}
                </div>
                {swarm.org && (
                  <p className="text-xs text-ink-muted mt-4" data-testid="vsb-swarm-template-note">Native delivery swarm: <span className="text-accent font-bold">{swarm.name || swarm.cascade_id}</span> · {(swarm.stages || []).length} stages · posture {swarm.posture || 'in-house'} · {/* W627 (FU-532); G109 (FU-3145): composed for an entity the designer read, else the fixed template */}{swarm.composed_by ? <>composed for this entity from its own record by the organisation designer (no model); edit its stages to change them</> : <>started from the same fixed template every VSB receives — not synthesised or optimised for this solution; edit its stages to make it this entity's own</>}</p>
                )}
                {/* W508 (P2.8(2)) — EDIT CASCADE. The Cockpit showed the entity's delivery swarm and offered
                    no way to reconfigure it, while PUT /resources/swarm/{id} has done exactly that since
                    W267 — and POST /swarm/run re-reads the saved stages, so an edit takes effect on the next
                    run with nothing further to do. That second half is what the criterion asks be provable. */}
                {/* W1056 - keyed by the cascade it edits: the tab stays mounted while another entity is opened, so an
                    open editor kept one entity's stages under the other's, and its Save put them to the other's */}
                {swarm.cascade_id && <EditCascade key={swarm.cascade_id} cascadeId={swarm.cascade_id} onSaved={() => setCascadeTick(t => t + 1)} />}
              </Card>
            </div>
          )}

          {/* Chief & Board */}
          {tab === 'chief' && (
            <div className="space-y-4">
              {/* W663 (FU-704) - the entity's review gates, decidable here after any reload */}
              {gates && Array.isArray(gates.statuses) && gates.statuses.some((g: any) => g?.gated) && (
                <Card className="p-6 space-y-3" data-testid="cockpit-review-gates">
                  <h4 className="text-xs font-semibold text-ink-muted">Review gates on this entity</h4>
                  {/* T2B (row 4) - what a blocking gate holds, from the answer's own list (`holds`: one tuple in
                      api/vsb.py). The row below said three movers; the list has every one. */}
                  <p className="text-xs text-ink-muted leading-relaxed" data-testid="cockpit-gate-holds">
                    A pending or rejected gate holds: {Array.isArray(gates.holds) && gates.holds.length > 0 ? gates.holds.map((h: any) => String(h)).join(' · ') : 'the list was not returned with this response'}.{typeof gates.holds_basis === 'string' && gates.holds_basis ? ` ${gates.holds_basis}` : ''}
                  </p>
                  {gates.statuses.filter((g: any) => g?.gated).map((g: any) => (
                    <div key={String(g.stage)} className="flex flex-wrap items-center gap-3 text-xs text-ink-secondary">
                      <span className="font-black uppercase">{String(g.stage)}</span>
                      <span data-testid="cockpit-gate-status" className={g.blocks_progress ? 'text-warn font-bold' : 'text-ink-muted'}>{String(g.status)}{g.blocks_progress ? ' — blocks every mover listed above' : ''}</span>
                      {g.decision?.decided_by && <span className="text-xs text-ink-muted">decided by: {String(g.decision.decided_by)}</span>}
                      {g.blocks_progress && (
                        <>
                          <Button type="button" data-testid="cockpit-gate-approve" onClick={() => setDecidingGate(String(g.stage))} className="text-xs px-3 py-1">Approve</Button>
                          <Button type="button" variant="outline" onClick={() => setDecidingGate(String(g.stage))} className="text-xs px-3 py-1">Reject</Button>
                        </>
                      )}
                      {g.blocks_progress && decidingGate === String(g.stage) && (
                        <DecisionCard question={`Decide the ${String(g.stage)} review gate?`}
                          options={[{ id: 'approve', label: 'Approve', differs: `the ${String(g.stage)} gate stops holding the movers listed above, recorded as decided by you`, undo: 'the decision stays recorded; a later gate can hold the entity again' },
                                    { id: 'reject', label: 'Reject', differs: `the ${String(g.stage)} gate keeps holding the movers listed above, recorded as decided by you`, undo: 'the decision stays recorded; the gate can be decided again' }]}
                          onChoose={id => void decideGate(String(g.stage), id === 'approve' ? 'approve' : 'reject')} onNotNow={() => setDecidingGate(null)} />
                      )}
                    </div>
                  ))}
                </Card>
              )}
              {gateMsg && <p data-testid="cockpit-gate-message" className="text-xs text-warn font-bold">{gateMsg}</p>}
              {/* P3.30 (ledger v16 R3.10) — assemble the Board Pack here, and read its layers and history. Each layer
                  is a LINE with its basis in body text; the history is the server's list, newest first. */}
              <Card className="p-6 space-y-3" data-testid="cockpit-board-pack">
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <h4 className="text-xs font-semibold text-ink-muted flex items-center gap-2"><ScrollText size={14} /> Board Pack (§17.3)</h4>
                  <Button type="button" data-testid="cockpit-pack-assemble" onClick={assemblePack} disabled={packBusy} className="text-xs px-3 py-1 flex items-center gap-2">
                    {packBusy ? <Loader2 size={12} className="animate-spin" /> : <ScrollText size={12} />} {packBusy ? 'Assembling…' : 'Assemble Board Pack'}
                  </Button>
                </div>
                {packMsg && <p role="alert" data-testid="cockpit-pack-message" className="text-xs text-warn font-bold">{packMsg}</p>}
                {pack ? (
                  <div className="space-y-2" data-testid="cockpit-pack-latest">
                    <p className="text-xs text-ink-secondary font-bold">
                      Version {String(pack.version ?? 'not stated')} · assembled {String(pack.generated_at ?? 'at a time not recorded')}
                      {pack.unchanged && pack.unchanged_since ? ` · unchanged since ${String(pack.unchanged_since)}` : ''}
                    </p>
                    {(() => { const b = provenanceMapBadge(pack.ai_provenance?.served_by, pack.ai_provenance?.any_external);
                      return <span data-testid="cockpit-pack-provenance" className={`inline-block text-xs font-black uppercase px-1.5 py-0.5 rounded ${b.cls}`} title={b.title}>{b.label}</span>; })()}
                    <p className="text-xs text-ink-muted" data-testid="cockpit-pack-dcs">
                      Document control: {pack.dcs_covers ? String(pack.dcs_covers) : (pack.dcs_registered ? 'registered' : 'NOT registered')}
                    </p>
                    {Object.entries((pack.layers_state && typeof pack.layers_state === 'object') ? pack.layers_state as Record<string, any> : {}).map(([k, v]) => (
                      <p key={k} className="text-xs text-ink-muted leading-relaxed" data-testid={`cockpit-pack-layer-${k}`}>
                        <span className="font-black uppercase text-ink-secondary">{k.replace('_', ' ')}</span>: holds {String(v?.holds ?? 'not stated')} — {String(v?.basis ?? 'no basis is recorded for this layer')}
                      </p>
                    ))}
                    {pack.layers?.constitutional && typeof pack.layers.constitutional === 'object' && (
                      <p className="text-xs text-ink-muted leading-relaxed" data-testid="cockpit-pack-constitutional-sources">
                        Mission: {String(pack.layers.constitutional.mission_source ?? 'source not stated')}. Vision: {String(pack.layers.constitutional.vision_source ?? 'source not stated')}. Values: {String(pack.layers.constitutional.values_source ?? 'source not stated')}.
                      </p>
                    )}
                    {pack.entity_compliance && typeof pack.entity_compliance === 'object' && (
                      <p className="text-xs text-ink-muted">
                        Entity §11: {pack.entity_compliance.known === false ? 'not known' : String(pack.entity_compliance.verdict ?? 'never screened')} — {String(pack.entity_compliance.basis ?? '')}
                      </p>
                    )}
                    {pack.concept_note && <p className="text-xs text-warn">{String(pack.concept_note)}</p>}
                    {/* W1255 - the pack's narrative, rendered by the shared renderer */}
                    <div data-testid="cockpit-pack-narrative" className="text-xs text-ink-muted leading-relaxed max-h-48 overflow-y-auto space-y-1"><RichText text={String(pack.narrative ?? '').slice(0, 1200)} /></div>
                  </div>
                ) : (
                  packList && Number(packList.total ?? 0) === 0 && (
                    <p className="text-xs text-ink-muted" data-testid="cockpit-pack-none">No board pack has been assembled for this entity.</p>
                  )
                )}
                {packList && Array.isArray(packList.board_packs) && packList.board_packs.length > 0 && (
                  <div className="pt-2 border-t border-subtle space-y-1" data-testid="cockpit-pack-history">
                    <p className="text-xs font-semibold text-ink-muted">
                      History — {String(packList.total ?? packList.board_packs.length)} assembl{Number(packList.total ?? packList.board_packs.length) === 1 ? 'y' : 'ies'}, {String(packList.versions ?? 'an unstated number of')} distinct version(s)
                    </p>
                    {packList.note && <p className="text-xs text-ink-muted">{String(packList.note)}</p>}
                    {(packList.board_packs as Dict[]).slice(0, 10).map((p, i) => (
                      <p key={`${String(p.generated_at)}-${i}`} className="text-xs font-mono text-ink-muted">
                        {String(p.generated_at ?? 'time not recorded')} · v{String(p.version ?? '?')} · {p.dcs_registered ? 'DCS-registered' : 'not DCS-registered'} · {String(p.content_hash ?? '').slice(0, 12) || 'no content hash'}
                      </p>
                    ))}
                  </div>
                )}
              </Card>
              {/* W1715 (FU-1860) — this entity's own Board and its own work-budget figure, from its own routes */}
              <Card className="p-6 space-y-3" data-testid="cockpit-entity-board">
                <h4 className="text-xs font-semibold text-ink-muted">This entity's Board</h4>
                {boardErr && <p data-testid="cockpit-entity-board-error" role="alert" className="text-xs text-danger">{boardErr}</p>}
                {entityBoard && (
                  <>
                    <p data-testid="cockpit-entity-board-name" className="text-xs font-bold text-ink">{String(entityBoard.board ?? '')}</p>
                    <p className="text-xs text-ink-muted">Chief: {String((entityBoard.chief as any)?.title ?? 'not recorded')}</p>
                    <p data-testid="cockpit-entity-board-directors" className="text-xs text-ink-muted">
                      Directors: {Array.isArray(entityBoard.directors) && entityBoard.directors.length > 0
                        ? entityBoard.directors.map((d: any) => String(d?.title ?? d?.id ?? '')).join(' · ') : 'none recorded'}
                    </p>
                    <div data-testid="cockpit-entity-board-directives" className="space-y-1">
                      {Array.isArray(entityBoard.recent_directives) && entityBoard.recent_directives.length > 0
                        ? entityBoard.recent_directives.map((r: any, i: number) => (
                          <p key={`${String(r?.directive_id ?? i)}-${i}`} className="text-xs text-ink-muted">
                            {String(r?.created_at ?? 'time not recorded')} · {String(r?.instruction ?? r?.topic ?? r?.kind ?? '')}
                          </p>))
                        : <p className="text-xs text-ink-muted">No directive has been issued to this entity's Board.</p>}
                    </div>
                    {typeof entityBoard.recent_directives_basis === 'string' && <p className="text-xs text-ink-muted">{entityBoard.recent_directives_basis}</p>}
                  </>
                )}
                {budgetErr && <p data-testid="cockpit-entity-budget-error" role="alert" className="text-xs text-danger">{budgetErr}</p>}
                {entityBudget && (
                  <div data-testid="cockpit-entity-budget" className="space-y-1">
                    <p className="text-xs font-bold text-ink-secondary">Work budget this window ({String(entityBudget.unit ?? '')})</p>
                    {Array.isArray(entityBudget.levels) && entityBudget.levels.map((l: any) => (
                      <p key={String(l?.level)} className="text-xs font-mono text-ink-muted">
                        {String(l?.level)}{l?.platform_wide ? ' (platform-wide)' : ''}: {String(l?.seconds_spent)} s of {String(l?.capacity_seconds)} s
                      </p>))}
                    <p data-testid="cockpit-entity-budget-note" className="text-xs text-warn">{String(entityBudget.note ?? '')}</p>
                  </div>
                )}
              </Card>
              {/* W300 — instruct THIS entity's Chief: apex delegation scoped to the VSB's own plan */}
              <Card className="p-6 space-y-3 border-accent-2/30 bg-accent-2/5">
                <h4 className="text-xs font-semibold text-accent-2 flex items-center gap-2"><Crown size={14} /> Instruct this entity's Chief</h4>
                <textarea value={chiefText} onChange={e => setChiefText(e.target.value)} rows={2}
                  placeholder="Give the Chief an instruction — it is recorded on THIS entity's living plan and passed to its AI CEO. The result says what came back."
                  className="w-full bg-surface border border-subtle rounded-xl p-3 text-sm text-ink placeholder:text-ink-muted focus:outline-none focus:border-accent-2/50 resize-none" />
                {/* FU-2918 (G71; P6.13 clause 2, ledger v16 R3.14) — the Chief's instruction by voice heard on this platform
                    only (the local transcriber); appended, never sent on its own */}
                <div data-testid="cockpit-chief-dictate">
                  <LocalVoiceButton testId="cockpit-chief-voice"
                    onTranscript={text => setChiefText(prev => (prev ? prev + ' ' : '') + text)} />
                </div>
                <SendOutside doors={['/api/v1/vsb/{vsb_id}/chief/instruct']} testId="send-outside-chief" key={selected} />
                <Button type="button" onClick={instructChief} disabled={chiefBusy || !chiefText.trim()}
                  className="bg-highlight text-accent-ink text-xs flex items-center gap-2">
                  {chiefBusy ? <Loader2 size={13} className="animate-spin" /> : <Crown size={13} />} Issue instruction
                </Button>
                {chiefResult && (
                  <div className="p-3 rounded-xl bg-overlay border border-subtle text-xs text-ink-secondary space-y-1">
                    {chiefResult.error ? <p data-testid="cockpit-chief-error" role="alert" className="text-danger">{String(chiefResult.error)}</p> : (
                      <>
                        {/* W490 (sweep S1.3, C7) — the directive below is often the floor's own framing of the
                    prompt and never mentions the Owner's instruction; the response already carried
                    ai_provenance {'{'}served_by: {'{'}native: 2{'}'}{'}'} and the panel rendered none of it. */}
                {(() => { const b = provenanceMapBadge(chiefResult.ai_provenance?.served_by, chiefResult.ai_provenance?.any_external);
                  return <span data-testid="chief-directive-provenance" className={`text-xs font-black uppercase px-1.5 py-0.5 rounded ${b.cls}`} title={b.title}>{b.label}</span>; })()}
                <p className="text-ink-secondary font-bold">{chiefResult.objectives_fallback === true
                  ? <span data-testid="cockpit-objectives-fallback">your instruction was recorded as ONE objective in place of a plan</span>
                  : <>{chiefResult.objectives_added ?? 0} objective(s) landed on this entity's plan</>} · {/* W505 (FU-158/FU-195) — what the gate screened, and no emerald: it compares the declared intent against a list and never reads the directive. */}
                  intent gate: <span className={chiefResult.governance?.status === 'allowed' ? 'text-ink-muted' : chiefResult.governance?.status ? 'text-warn' : 'text-ink-muted'} title={chiefResult.governance?.basis ?? chiefResult.governance?.scope ?? 'the gaas.v5 pre-gate screens the declared intent, not the content'}>{chiefResult.governance?.status ?? '—'}{chiefResult.governance?.content_screened === false || chiefResult.governance?.covers_directive_content === false ? ' (intent only)' : ''}</span></p>
                {/* W490 — W488 gave the API a reason when the directive's objectives could NOT be
                    added (an unreadable plan); the reached page showed only the bare 0. */}
                {/* W661 (FU-707) - the reasons the Board page shows, here too: what the directive and the plan ARE */}
                {typeof chiefResult.directive_reason === 'string' && chiefResult.directive_reason && (
                  <p data-testid="cockpit-directive-reason" className="text-xs font-bold text-warn">{chiefResult.directive_reason}</p>
                )}
                {typeof chiefResult.ceo_plan_reason === 'string' && chiefResult.ceo_plan_reason && (
                  <p data-testid="cockpit-ceo-plan-reason" className="text-xs font-bold text-warn">{chiefResult.ceo_plan_reason}</p>
                )}
                {chiefResult.objectives_not_added_reason && (
                  <p data-testid="objectives-not-added" className="text-xs font-bold text-warn">
                    {chiefResult.objectives_not_added_reason}
                  </p>
                )}
                        {/* W1255 - the Chief's directive, rendered by the shared renderer; it scrolls where it was cut at six lines */}
                        <div data-testid="cockpit-chief-directive" className="max-h-40 overflow-y-auto space-y-1"><RichText text={chiefResult.chief_directive} /></div>
                      </>
                    )}
                  </div>
                )}
              </Card>
              <Card className="p-6 space-y-2 border-accent/30">
                <h4 className="text-xs font-semibold text-accent flex items-center gap-2"><Crown size={14} /> Chief of the Board (the founder's charter — no twin model is trained)</h4>
                <p className="text-ink font-black">{chief.title || chief.name || `Chief of the Board — ${board.owner || detail.owner_id || 'the founder'}'s charter and instructions (no twin model)`}</p>
                {chief.role && <p className="text-xs text-ink-muted">{chief.role}</p>}
                {board.vision_summary && <p className="text-xs text-ink-muted leading-relaxed mt-2">{board.vision_summary}</p>}
                {board.governance && <p className="text-xs font-mono text-ink-muted mt-2">{typeof board.governance === 'string' ? board.governance : JSON.stringify(board.governance)}</p>}
              </Card>
              <Card className="p-6">
                <h4 className="text-xs font-semibold text-ink-muted mb-3 flex items-center gap-2"><Users size={14} /> Board of Directors ({directors.length})</h4>
                <div className="grid grid-cols-1 @[560px]:grid-cols-2 gap-3">
                  {directors.length === 0 && <p className="text-ink-muted text-xs">No directors recorded.</p>}
                  {directors.map((d, i) => (
                    <div key={i} className="p-4 rounded-xl bg-surface border border-subtle">
                      <p className="font-black text-ink text-sm">{d.title || d.name || d.role || `Director ${i + 1}`}</p>
                      {(d.specialism || d.theme || d.focus) && <p className="text-xs text-ink-muted mt-1">{d.specialism || d.theme || d.focus}</p>}
                    </div>
                  ))}
                </div>
              </Card>
            </div>
          )}

          {/* Business Plan */}
          {/* W488 — a plan that could not be read says so here, instead of an empty tab */}
          {tab === 'plan' && !plan && planErr && (
            <Card className="p-6 border-danger/50 bg-danger/5" data-testid="cockpit-plan-unreadable">
              <h3 className="text-sm font-black text-danger uppercase tracking-wide">The plan was not read — and not replaced</h3>
              <p className="text-xs text-ink-secondary font-bold mt-2 leading-relaxed">{planErr}</p>
              <p className="text-xs text-ink-muted font-bold mt-2">Nothing was overwritten. Fix or restore the file and reselect this VSB.</p>
            </Card>
          )}
          {tab === 'plan' && plan && (
            <div className="space-y-4">
              {/* W505 (FU-074) — THE SHARED COMPONENT. The founder could read the opening here and not set or
                  clear a single field, because W471 wired the owner-edit form into BusinessPlan.tsx only; and
                  fields they had already set carried no mark. Same component both pages now, so the two cannot
                  drift apart again — which is how this gap opened. It also carries FU-158's per-field template
                  marks: on the establish path these fields are code templates, not the Chief's words. */}
              <PlanOpening plan={plan as any} scope={selected}
                           onSaved={reloadPlan} onError={setPlanErr} />
              {[['Mission', plan.mission], ['Strategy', plan.strategy]].map(([label, val]) => (
                <Card key={label as string} className="p-6">
                  <h4 className="text-xs font-semibold text-accent-2 mb-2">{label}</h4>
                  <p className="text-sm text-ink-secondary leading-relaxed">{(val as string) || <span className="text-ink-muted">Not set.</span>}</p>
                </Card>
              ))}
              {/* W822 (FU-830) - THE ACTION-PLAN LAYER, as the Business Plan page shows it: what wrote it, or its
                  absence said */}
              <div data-testid="cockpit-plan-action-plan">
                <Card className="p-6">
                  <h4 className="text-xs font-semibold text-accent-2 mb-2">Action plan (§17.3)</h4>
                  {typeof plan.action_plan === 'string' && plan.action_plan.trim() ? (
                    <>
                      {/* W1255 - the action plan, rendered by the shared renderer */}
                      <div data-testid="cockpit-plan-action-plan-text" className="text-sm text-ink-secondary leading-relaxed space-y-1"><RichText text={plan.action_plan} /></div>
                      <p className="text-xs text-warn mt-1 leading-relaxed" data-testid="cockpit-plan-action-plan-source">
                        {layerSource(plan as any, 'action_plan') ?? 'No cadence refresh on record matches this text, so what composed it is not recorded here.'}
                      </p>
                    </>
                  ) : (
                    <p className="text-xs text-ink-muted" data-testid="cockpit-plan-action-plan-absent">No action plan is recorded for this scope: no action-plan refresh has been written to it.</p>
                  )}
                </Card>
              </div>
              {Array.isArray(plan.aims) && plan.aims.length > 0 && (
                <Card className="p-6">
                  <h4 className="text-xs font-semibold text-accent-2 mb-2">Aims</h4>
                  <ul className="list-disc list-inside text-sm text-ink-secondary space-y-1">{plan.aims.map((a: string, i: number) => <li key={i}>{a}</li>)}</ul>
                </Card>
              )}
              {plan.roadmap && plan.roadmap.phases?.length > 0 && (
                <Card className="p-6 border-accent-2/30">
                  <div className="flex items-center justify-between flex-wrap gap-2 mb-3">
                    <h4 className="text-xs font-semibold text-accent-2 flex items-center gap-2"><Workflow size={14} /> Living roadmap</h4>
                    <span className="text-xs font-black uppercase text-ink-muted">overall {plan.roadmap.overall_progress_pct}% · current: {plan.roadmap.current_phase || '—'}</span>
                  </div>
                  <div className="space-y-3">
                    {plan.roadmap.phases.map((ph: Dict, i: number) => (
                      <div key={i} className={`p-3 rounded-xl border ${ph.timeline === plan.roadmap.current_phase ? 'bg-accent-2/5 border-accent-2/40' : 'bg-surface border-subtle'}`}>
                        <div className="flex items-center justify-between gap-2">
                          <p className="text-xs font-black uppercase tracking-wider text-ink">{ph.timeline}</p>
                          <span className="text-xs font-black text-accent-2">{ph.progress_pct}% · {ph.count} objective{ph.count === 1 ? '' : 's'}{ph.complete ? ' ✓' : ''}</span>
                        </div>
                        <div className="mt-2 h-1.5 rounded-full bg-surface-raised overflow-hidden"><div className="h-full bg-highlight" style={{ width: `${ph.progress_pct}%` }} /></div>
                        <div className="mt-2 flex flex-wrap gap-1.5">
                          {(ph.objectives || []).map((o: Dict, j: number) => <span key={j} className="text-xs text-ink-muted">· {o.title}</span>)}
                        </div>
                      </div>
                    ))}
                  </div>
                  {plan.roadmap.next_milestone && <p className="text-xs text-ink-muted mt-3">Next milestone: <span className="text-ink font-bold">{plan.roadmap.next_milestone.title}</span> ({plan.roadmap.next_milestone.phase})</p>}
                  <p className="text-xs text-ink-muted italic mt-2">{plan.roadmap.note}</p>
                </Card>
              )}
              <Card className="p-6">
                <h4 className="text-xs font-semibold text-accent-2 mb-3">Objectives ({(plan.objectives || []).length})</h4>
                <div className="space-y-3">
                  {(plan.objectives || []).map((o: Dict, i: number) => (
                    <div key={o.id || i} className="p-4 rounded-xl bg-surface border border-subtle">
                      <div className="flex items-center justify-between gap-2 flex-wrap">
                        <p className="font-black text-ink text-sm">{o.title}</p>
                        <div className="flex items-center gap-2">
                          {o.timeline && <span className="text-xs font-black uppercase text-ink-muted">{o.timeline}</span>}
                          {o.status && <Badge color={o.status === 'done' ? 'emerald-500' : 'aura'}>{o.status}</Badge>}
                        </div>
                      </div>
                      <div className="mt-2 h-1.5 rounded-full bg-surface-raised overflow-hidden">
                        <div className="h-full bg-highlight" style={{ width: `${Math.max(0, Math.min(100, o.progress_pct || 0))}%` }} />
                      </div>
                      <button type="button" onClick={() => orchestrateObjective(o.id)} disabled={objOrch === o.id}
                        className="mt-2 text-xs font-semibold text-accent border border-accent/30 px-2 py-1 rounded flex items-center gap-1 disabled:opacity-50">
                        {objOrch === o.id ? <Loader2 size={10} className="animate-spin" /> : <Crown size={10} />} Chief: deliver via tree
                      </button>
                      {orchErr[o.id] && <p data-testid="cockpit-orchestration-error" role="alert" className="text-xs font-bold text-danger mt-1">{orchErr[o.id]}</p>}
                      {objOrchResult[o.id] && (
                        <div className="mt-2 p-2 rounded-lg bg-accent/5 border border-accent/20">
                          <div className="flex items-center flex-wrap gap-1.5">
                            <span className="text-xs font-semibold text-accent">Chief workflow-tree</span>
                            {/* W490 (sweep S1.4, C7) — what served each node of the tree whose `final`
                                text is shown below as the delivered decision. */}
                            {(() => { const t = objOrchResult[o.id];
                              const b = provenanceMapBadge(provenanceMapFromTrace(t.nodes), t.any_external);
                              return <span data-testid="tree-provenance" className={`text-xs font-black uppercase px-1.5 py-0.5 rounded ${b.cls}`} title={b.title}>{b.label}</span>; })()}
                            <span className="text-xs font-black uppercase px-1.5 py-0.5 rounded bg-accent-2/15 text-accent-2">decision: {objOrchResult[o.id].decision?.recommendation ?? '—'}</span>
                            <span className={`text-xs font-black uppercase px-1.5 py-0.5 rounded ${objOrchResult[o.id].consensus?.choice === 'proceed' ? 'bg-ok/15 text-ok' : 'bg-surface-raised text-ink-muted'}`}>consensus: {objOrchResult[o.id].consensus?.choice ?? 'none'}</span>
                            <span className="text-xs font-black uppercase px-1.5 py-0.5 rounded bg-surface text-ink-muted">{objOrchResult[o.id].node_count} nodes</span>
                            {objOrchResult[o.id].ueg_hash && <span className="text-xs font-mono text-ink-muted" title={objOrchResult[o.id].ueg_hash}>UEG {String(objOrchResult[o.id].ueg_hash).slice(0, 12)}…</span>}
                          </div>
                          {/* W1255 - the delivered decision, rendered by the shared renderer; it scrolls where it was cut at three lines */}
                          {objOrchResult[o.id].final && <div data-testid="cockpit-tree-final" className="text-xs text-ink-muted leading-relaxed max-h-24 overflow-y-auto mt-1 space-y-1"><RichText text={objOrchResult[o.id].final} /></div>}
                        </div>
                      )}
                    </div>
                  ))}
                  {(plan.objectives || []).length === 0 && <p className="text-ink-muted text-xs">No objectives yet.</p>}
                </div>
              </Card>
            </div>
          )}

          {/* Deliverables — this VSB's living outputs (§13), exportable in any in-house format */}
          {tab === 'deliverables' && (
            <div className="space-y-4">
              {/* W2704 (an adviser demo) - the rendered website, opened from the page: it was reachable only by typing the
                  preview's API address, and the Transformation tab showed its HTML source */}
              {selected && (
                <Card className="p-4" data-testid="cockpit-website">
                  {vsbs.find(v => v.vsb_id === selected)?.has_website ? (
                    <>
                      {/* opened through the authenticated fetch (openExport), never a raw link (the D-BEARER class) */}
                      <button type="button" data-testid="cockpit-website-open"
                        onClick={() => { setSiteErr(''); openExport(`/api/v1/vsb/${encodeURIComponent(selected)}/website/page/index`).catch(e => setSiteErr(errorMessage(e))); }}
                        className="text-xs font-bold underline text-accent-2">
                        Open its website (a new tab)
                      </button>
                      {siteErr && <p role="alert" data-testid="cockpit-website-error" className="text-xs text-warn">{siteErr}</p>}
                    </>
                  ) : (
                    <p data-testid="cockpit-website-none" className="text-xs text-ink-muted">No website has been made for this enterprise yet.</p>
                  )}
                </Card>
              )}
              {/* W933 (P5.15 clause 6) - the entity's own specialists, beside the work they review */}
              {selected && <Card className="p-6"><EntitySpecialists vsbId={selected} /></Card>}
              {/* W935 (P5.15 clauses 5 and 6) - the review each of its deliverables has reached, and the signing */}
              {selected && <Card className="p-6"><EntityWorkReview vsbId={selected} /></Card>}
              <Card className="p-6">
                <h4 className="text-xs font-semibold text-accent-2 mb-3 flex items-center gap-2"><ScrollText size={14} /> Produce a living deliverable for this VSB</h4>
                <div className="mb-2 empty:hidden"><SendOutside doors={['/api/v1/deliverables/produce']} testId="send-outside-produce" key={selected} /></div>
                <div className="grid grid-cols-1 @[560px]:grid-cols-4 gap-2 mb-2">
                  <select value={delivType} onChange={e => setDelivType(e.target.value)} aria-label="Deliverable type" className="bg-overlay border border-subtle rounded-lg p-2.5 text-sm text-ink-secondary">
                    {['report', 'presentation', 'website', 'brief', 'service', 'app_spec'].map(t => <option key={t} value={t}>{t}</option>)}
                  </select>
                  <input value={delivBrief} onChange={e => setDelivBrief(e.target.value)} placeholder="Brief — what should it cover?" className="bg-overlay border border-subtle rounded-lg p-2.5 text-sm text-ink @[560px]:col-span-2" />
                  <Button onClick={produceDeliverable} disabled={delivProducing || !delivBrief.trim()} className="bg-highlight text-accent-ink text-xs flex items-center gap-2">
                    {delivProducing ? <Loader2 size={14} className="animate-spin" /> : <ScrollText size={14} />} Produce
                  </Button>
                </div>
                {delivErr && <p data-testid="cockpit-deliverable-error" role="alert" className="text-xs font-bold text-danger mb-2">{delivErr}</p>}
                <p className="text-xs text-ink-muted">Filed under this VSB. Each row says what composed it — the
                  deterministic floor arranges headings and supplies no analysis.</p>
              </Card>
              <Card className="p-6">
                <div className="flex items-center justify-between gap-2 flex-wrap mb-3">
                  <h4 className="text-xs font-semibold text-accent-2">Outputs ({delivReadErr ? 'not read' : deliverables.length})</h4>
                  <select value={delivFormat} onChange={e => setDelivFormat(e.target.value)} aria-label="Export format" className="text-xs bg-overlay border border-subtle rounded-lg p-1.5 text-ink-secondary">
                    {delivFormats.map(f => <option key={f.id} value={f.id}>{f.label}</option>)}
                  </select>
                </div>
                {delivReadErr && <p data-testid="cockpit-deliverables-unread" role="alert" className="text-xs font-bold text-danger mb-2">{delivReadErr}</p>}
                <div className="space-y-2">
                  {deliverables.map((d: Dict) => (
                    <div key={d.id} className="flex items-center justify-between gap-2 p-3 rounded-xl bg-surface border border-subtle">
                      <div className="min-w-0">
                        <p className="text-sm font-black text-ink truncate">{d.title}</p>
                        <p className="text-xs text-ink-muted uppercase tracking-widest flex items-center gap-1.5 flex-wrap">
                          <span>{d.type} · {d.versions} version{d.versions === 1 ? '' : 's'}</span>
                          {/* W490 (refutation) — the SECOND deliverables list. It printed the raw
                              served_by token with a 'native' DEFAULT (so a record with none claimed the
                              floor), under a caption crediting the AI fabric. */}
                          {(() => { const b = provenanceBadge(d.served_by, d.is_external);
                            return <span className={`px-1.5 py-0.5 rounded ${b.cls}`} title={b.title}>{b.label}</span>; })()}
                        </p>
                        {/* P3.2 clause (4) — "last screened <time>", and a deliverable with no screening
                            SAYS so. FOUR states, not the three the clause names: the code produced a fourth
                            (the screen could not RUN — no screenable text, an unreadable store), which must
                            not collapse into "not screened yet". A broken screen is not a young
                            deliverable, and the clause's own words are "never a blank". */}
                        <p data-testid={`deliverable-screened-${d.id}`} className="text-xs text-ink-muted leading-relaxed">
                          {d.last_screened
                            ? `last screened ${String(d.last_screened)}${d.last_screened_verdict ? ` — ${String(d.last_screened_verdict)}` : ''}`
                            : d.last_screened_error
                              ? `COULD NOT BE SCREENED: ${String(d.last_screened_error)}`
                              : 'not screened yet — the compliance beat screens one deliverable per beat and has not reached this one. That is not a clean verdict.'}
                        </p>
                        {delivDlErr && delivDlErr.id === d.id && <p data-testid="cockpit-export-error" role="alert" className="text-xs font-bold text-danger mt-1">{delivDlErr.msg}</p>}
                      </div>
                      {/* W338 — bearer-carrying export (a raw anchor 401s under auth) */}
                      <button type="button" onClick={async () => {
                          setDelivDlErr(null);
                          try { await downloadExport(`/api/v1/deliverables/${d.id}/export?format=${delivFormat}`, `${d.title || 'deliverable'}.${delivFormat}`); }
                          //  W1054 - under its row: a browser alert said nothing on the page about which row failed
                          catch (e: any) { setDelivDlErr({ id: d.id, msg: errorMessage(e) }); }
                        }}
                        className="shrink-0 text-xs font-black uppercase text-accent-ink bg-accent px-3 py-1.5 rounded-lg flex items-center gap-1 hover:opacity-90"><Download size={11} /> Export</button>
                    </div>
                  ))}
                  {deliverables.length === 0 && !delivReadErr && <p className="text-ink-muted text-xs">No deliverables yet — produce one above.</p>}
                </div>
              </Card>
            </div>
          )}

          {/* Living Systems */}
          {tab === 'systems' && (
            <div className="space-y-4">
              <Card className="p-6">
                <h4 className="text-xs font-semibold text-ink-muted mb-4 flex items-center gap-2"><ShieldCheck size={14} /> Standards the generators can draft against</h4>
                {/* W491 (sweep S1.16, C10) — this heading used to name four management systems in the
                    present tense over a CONSTANT catalogue the API itself calls "supported management
                    standards" — nine rows including ISO 27001, ISO 45001, CMMI and Cyber Essentials
                    Plus, identical for every entity, none of them operated or certified for this VSB.
                    One of the four it named is not in that list at all. The systems that genuinely
                    operate are in the panel below. */}
                <p className="text-xs text-ink-muted mb-3" data-testid="standards-catalogue-basis">
                  A catalogue of standards the document generators can draft against. None of these is
                  operated or certified for this entity — the systems that actually run are below.
                </p>
                <div className="grid grid-cols-1 @[560px]:grid-cols-2 @[900px]:grid-cols-3 gap-3">
                  {standards.map((s, i) => (
                    <div key={s.id || i} className="p-4 rounded-xl bg-surface border border-subtle">
                      <p className="font-black text-ink text-sm">{s.name || s.id}</p>
                      {s.standard && <p className="text-xs font-mono text-accent mt-1">{s.standard}</p>}
                      {s.description && <p className="text-xs text-ink-muted mt-1 leading-relaxed">{s.description}</p>}
                    </div>
                  ))}
                  {standards.length === 0 && <p className="text-ink-muted text-xs">Management systems unavailable.</p>}
                </div>
              </Card>

              {/* W440 — the OPERATING systems, not just their standards: real QMS gates + the
                  defect loop, SHA3-512 document control, BMS/EMS with disclosed simulations, and
                  the mycelial backbone with honest names for its simulated figures */}
              <VBSSystemsPanel />
            </div>
          )}

          {/* Economy — the VSB's economic metabolism (virtual WST only; capital-preserving waterfall) */}
          {tab === 'economy' && (
            <div className="space-y-4">
              {selected && <Card className="p-6"><PayRunsPanel vsbId={selected} /></Card>}{/* W1801 (P5.8 clause 2) */}
              {selected && <Card className="p-6"><EntityProfilePanel vsbId={selected} /></Card>}{/* W1803 (P5.9 clause 1) */}
              {selected && <Card className="p-6"><InvoicesPanel vsbId={selected} /></Card>}{/* W1804 (P5.9 clause 2) */}
              {selected && <Card className="p-6"><CustomersPanel vsbId={selected} /></Card>}{/* FU-2922 (G71; P6.15): customers, and one customer's erasure */}
              {selected && <Card className="p-6"><EntityBooksView vsbId={selected} /></Card>}{/* G30 (W1805, W1806; P5.9 clauses 4-6) */}
              {selected && <Card className="p-6"><CommissionTrace entity={selected} /></Card>}{/* W2013, W2014 (P7.14, P7.12): the founder's own commissions */}
              {selected && <Card className="p-6"><OpsEntitySupport vsbId={selected} /></Card>}{/* G18 (W2116, W2117; P8.15): the entity's own support */}
              {selected && <Card className="p-6"><CockpitTerms vsbId={selected} /></Card>}{/* G62b (FU-2169): its terms and usage, the server's words */}
              <Card className="p-6 space-y-3">
                <div className="flex items-center justify-between flex-wrap gap-2">
                  <h4 className="text-xs font-semibold text-ink-muted flex items-center gap-2"><Coins size={14} /> Economic model — {economy.entity_name || economy.entity_type || 'entity'}</h4>
                  <span className="text-xs font-black uppercase px-2 py-1 rounded bg-warn/15 text-warn">{economy.currency || 'WST (virtual)'}</span>
                </div>
                {/* W493 (FU-193, sweep S1.23, C4) - this said the endowment base "is protected". The
                    only thing capital_preserved enforces is that the waterfall's capital_fund share is
                    greater than zero (metabolism.py): no endowment base is recorded, and nothing guards
                    one. The rule that exists is stated, and the one that does not is named. */}
                {economy.capital_preserved && (
                  <p className="text-xs text-ok font-bold" data-testid="capital-preserved-basis">
                    Capital-preserving (waqf principle): this entity form requires a non-zero capital_fund
                    share in its waterfall, and that is the whole of what is enforced — no endowment base
                    is recorded or guarded yet.
                  </p>
                )}
                <div>
                  <p className="text-xs font-semibold text-ink-muted mb-2">Profit waterfall</p>
                  <div className="space-y-1.5">
                    {Object.entries(waterfall).map(([k, v]) => (
                      <div key={k} className="flex items-center gap-3">
                        <span className="text-xs font-bold text-ink-muted w-32 capitalize">{k.replace(/_/g, ' ')}</span>
                        <div className="flex-1 h-2 rounded-full bg-surface-raised overflow-hidden"><div className="h-full bg-highlight" style={{ width: `${Math.round((v as number) * 100)}%` }} /></div>
                        <span className="text-xs font-black text-accent-2 w-10 text-right">{Math.round((v as number) * 100)}%</span>
                      </div>
                    ))}
                    {Object.keys(waterfall).length === 0 && <p className="text-ink-muted text-xs">No waterfall configured.</p>}
                  </div>
                </div>
              </Card>

              <Card className="p-6">
                <div className="flex items-center justify-between flex-wrap gap-2 mb-3">
                  <h4 className="text-xs font-semibold text-ink-muted">Virtual ledger {ledger?.currency ? `· ${ledger.currency}` : ''}</h4>
                  <input
                    type="number"
                    min="0"
                    value={cycleRevenue}
                    onChange={e => setCycleRevenue(e.target.value)}
                    placeholder="Revenue this cycle (WST)"
                    aria-label="Revenue for this economic cycle in virtual WST"
                    className="w-52 bg-overlay border border-subtle rounded-xl px-3 py-2 text-xs text-ink"
                  />
                  <Button type="button" onClick={runCycle} disabled={cycling} className="bg-highlight text-accent-ink flex items-center gap-2 text-xs">
                    {cycling ? <Loader2 size={14} className="animate-spin" /> : <Play size={14} />} Run economic cycle
                  </Button>
                </div>
                {cycleErr && <p data-testid="cockpit-cycle-error" role="alert" className="text-xs font-bold text-danger">{cycleErr}</p>}
                {ledger ? (
                  <>
                    <div className="grid grid-cols-2 @[560px]:grid-cols-4 gap-3">
                      {Object.entries(ledger.balances || {}).map(([k, v]) => (
                        <div key={k} className="p-3 rounded-xl bg-surface border border-subtle">
                          <p className="text-xs font-black uppercase tracking-wider text-ink-muted capitalize">{k.replace(/_/g, ' ')}</p>
                          <p className="text-sm font-black text-ink mt-0.5">{Number(v).toLocaleString()}</p>
                        </div>
                      ))}
                    </div>
                    <p className="text-xs text-ink-muted mt-3">Total revenue (the pots' cumulative view): <span className="text-ink font-bold">{Number(ledger.total_revenue || 0).toLocaleString()}</span> · distributed: <span className="text-ink font-bold">{Number(ledger.total_distributed || 0).toLocaleString()}</span> · entries: {ledger.entry_count ?? 0}</p>
                    {/* W862 (FU-1004) - the book of record is the double-entry book; the two are reconciled, never blended */}
                    {ledger.revenue_reconciliation && (
                      <div className="mt-1 space-y-0.5" data-testid="ledger-book-of-record" title={ledger.revenue_reconciliation.basis}>
                        <p className="text-xs text-ink-muted">
                          Book of record: {String(ledger.book_of_record ?? ledger.revenue_reconciliation.book_of_record ?? '').replace('_', '-')} - the totals above are the {String(ledger.totals_book ?? 'pots')}'.
                          {' '}Revenue on the book of record: <span className="text-ink font-bold">{Number(ledger.revenue_reconciliation.revenue_double_entry_wst || 0).toLocaleString()}</span>
                          {' '}· on the pots: {Number(ledger.revenue_reconciliation.revenue_pots_wst || 0).toLocaleString()}
                        </p>
                        {Number(ledger.revenue_reconciliation.difference_wst || 0) !== 0 && (
                          <p className="text-xs text-warn" data-testid="ledger-reconciliation-gap">
                            The pots hold {Number(ledger.revenue_reconciliation.difference_wst).toLocaleString()} more:
                            {' '}{Number(ledger.revenue_reconciliation.pots_revenue_before_double_entry_wst || 0).toLocaleString()} recorded before double-entry began{ledger.revenue_reconciliation.double_entry_began ? ` (${ledger.revenue_reconciliation.double_entry_began})` : ''}
                            {' '}and {Number(ledger.revenue_reconciliation.pots_revenue_unposted_since_wst || 0).toLocaleString()} since then with no posting
                            {(ledger.revenue_reconciliation.pots_revenue_unposted_since ?? []).slice(0, 3).map((u: any) => ` · ${u.ts}: ${u.amount_wst} (${u.memo})`)}.
                          </p>
                        )}
                      </div>
                    )}
                    {/* W881 (FU-1010) - where this ledger's revenue entered, as each cycle's intake recorded it */}
                    {ledger.revenue_entered?.basis && (
                      <p data-testid="ledger-revenue-entered" className="text-xs text-ink-muted mt-1">{String(ledger.revenue_entered.basis)}</p>
                    )}
                    {/* W503 (FU-169, S1.19 C5) — the tiles above are the CUMULATIVE view. The server has
                        said so since W442 (`balances_note`, `reserve_fund_wst`) and this page printed
                        neither, so a tile read "reserves 2,020" while the fund held 2,019 after a 1 WST
                        transfer left it. The live balance is named whenever it differs from its tile. */}
                    {ledger.reserve_fund_wst != null && Number(ledger.reserve_fund_wst) !== Number((ledger.balances || {}).reserves ?? ledger.reserve_fund_wst) && (
                      <p className="text-xs text-warn mt-1" data-testid="ledger-reserve-split">
                        The reserve fund holds {Number(ledger.reserve_fund_wst).toLocaleString()} WST now — the tile
                        above is cumulative. {String(ledger.balances_note ?? '')}
                      </p>
                    )}
                  </>
                ) : ledgerErr ? <p role="alert" className="text-danger text-xs font-bold" data-testid="ledger-error">{ledgerErr}</p>
                  : <p className="text-ink-muted text-xs">No ledger yet — run an economic cycle to seed it.</p>}
                {ledger?.disclaimer && <p className="text-xs text-ink-muted italic mt-3">{ledger.disclaimer}</p>}
                {selected && <PostingReversal vsbId={selected} />}{/* W1803 (P5.9 clause 3) */}
                {selected && <BookReversal vsbId={selected} />}{/* G193 (FU-3554) */}
              </Card>

              {cycleHold && (
                <Card className="p-6 border-warn/40" data-testid="cockpit-cycle-hold">
                  <h4 className="text-xs font-semibold text-warn mb-2">No cycle ran</h4>
                  <p className="text-xs text-ink-secondary">
                    The cycle was held: <span className="font-bold text-warn">{String(cycleHold.status ?? 'reason not reported')}</span>
                    {cycleHold.note ? <> — {String(cycleHold.note)}</> : null}
                  </p>
                  <p className="text-xs text-ink-muted mt-2">
                    Nothing was distributed and nothing was posted to the books. Recognised revenue stays pending.
                  </p>
                </Card>
              )}
              {lastCycle && (
                <Card className="p-6 border-accent-2/30">
                  <h4 className="text-xs font-semibold text-accent-2 mb-3">Latest metabolic cycle</h4>
                  <div className="grid grid-cols-2 @[560px]:grid-cols-3 gap-3 text-xs">
                    {/* W1139 (FU-1281) - P5.16 clauses 3 and 4: the platform's fee, taken first, and what the entity's split was over */}
                    {[['Intake revenue', lastCycle.intake_revenue], ['Operating costs', lastCycle.operating_costs], ['Reserve', lastCycle.homeostasis_reserves], ['Distributable profit', lastCycle.distributable_profit], ['Platform fee', lastCycle.platform_fee?.fee_wst], ['Split over', lastCycle.split_base_wst], [lastCycle.metabolic_energy_basis ? 'Metabolic energy' : 'Metabolic energy (simulated, not measured)', lastCycle.metabolic_energy]].map(([label, val]) => val != null && (
                      <div key={label as string}><span className="text-ink-muted">{label}: </span><span className="text-ink font-bold">{typeof val === 'number' ? Number(val).toLocaleString() : String(val)}</span></div>
                    ))}
                    {/* W503 (FU-169, S1.20 C10) — `giving_back` is charity.allocate's dict
                        ({budget_wst, grants, excluded_by_compliance}) and went through the generic
                        String(val) above, so the screen printed the literal text '[object Object]'
                        where an amount belonged. The budget and the grant count are named instead, and
                        a budget the §11 screen withheld in full says so rather than reading as zero
                        generosity. */}
                    {lastCycle.giving_back && (
                      <div data-testid="cockpit-giving-back">
                        <span className="text-ink-muted">Giving back: </span>
                        <span className="text-ink font-bold">{Number(lastCycle.giving_back.budget_wst ?? 0).toLocaleString()}</span>
                        <span className="text-ink-muted"> across {(lastCycle.giving_back.grants || []).length} grant(s)</span>
                        {(lastCycle.giving_back.excluded_by_compliance || []).length > 0 && (
                          <span className="text-warn"> · {(lastCycle.giving_back.excluded_by_compliance || []).length} cause(s) withheld by the compliance screen</span>
                        )}
                      </div>
                    )}
                  </div>
                  {/* W1139 (FU-1281) - the fee's own sentence, as the cycle said it and the economy page says it */}
                  {lastCycle.platform_fee?.basis && (
                    <p className="text-xs text-ink-muted mt-3" data-testid="cockpit-platform-fee">Platform fee: {String(lastCycle.platform_fee.basis)}.</p>
                  )}
                  {/* W1765 (S18.1, ruled 2026-11-22) - whose figure it is, in the server's words */}
                  {lastCycle.metabolic_energy_scope_said && <p className="text-xs text-ink-muted mt-3" data-testid="cockpit-energy-scope">Metabolic energy: {String(lastCycle.metabolic_energy_scope_said)}</p>}
                  {lastCycle.disclaimer && <p className="text-xs text-ink-muted italic mt-3">{lastCycle.disclaimer}</p>}
                </Card>
              )}
            </div>
          )}

          {/* Transformation */}
          {tab === 'transform' && (
            <div className="space-y-4">
              {/* §13 (W338) — drift honesty: the stale flag is finally VISIBLE, with the re-ship
                  action right beside it. Amber = the shipped body lags the living record. */}
              {shipState?.stale && (
                <Card className="p-4 border-warn/40 bg-warn/5">
                  <p className="text-xs font-semibold text-warn">Shipped body is STALE</p>
                  <p className="text-xs text-ink-muted mt-1">
                    The living record moved since the last ship{shipState?.stale_reason ? <> — {String(shipState.stale_reason)}</> : null}
                    {shipState?.stale_since ? <> (since {String(shipState.stale_since)})</> : null}.
                    Use “Ship the repo” below to regenerate every surface from the current life.
                  </p>
                </Card>
              )}
              {shipState && !shipState.stale && (
                <p className="text-xs font-semibold text-ok">Shipped body is current (shipped {String(shipState.shipped_at ?? '')})</p>
              )}
              {shipErr && <p role="alert" data-testid="cockpit-ship-error" className="text-xs font-bold text-danger">{shipErr}</p>}
              {/* W503 (FU-264) — THE EVOLUTION LIFECYCLE, WHICH REACHED NO SURFACE. The record has
                  carried all of this since W493 and no page read any of it: a founder could run ten
                  cycles and see no trace, and an entity that never applied a mutation looked the same as
                  one evolving daily. The cycle count and the applied generation are kept APART on
                  purpose — W493 was registered because a counter that advanced on FILING implied traits
                  had changed when nothing had. */}
              {/* P3.2 clause (3) — WHAT THE ORGANISM HAS DONE TO THIS ENTITY. Measured W598: this page
                  showed none of last_operated, operating_cycles or the governing flags, so the clause's own
                  failure case ("a page showing 0 cycles for an entity that has run") was not even
                  reachable — there was no cycle count here to be wrong. Every figure comes from the roster;
                  each of the three not-a-number states is SAID rather than printed as a zero or a blank. */}
              <Card className="p-6 border-subtle" data-testid="cockpit-operating-state">
                <h4 className="text-xs font-semibold text-ink-muted mb-3">
                  What the organism has done to this entity
                </h4>
                {operatingErr && (
                  <p data-testid="cockpit-operating-unavailable" className="text-xs text-warn leading-relaxed">
                    {operatingErr}
                  </p>
                )}
                {operating && (
                  <>
                    {/* last_operated: None is NEVER OPERATED, not an empty cell */}
                    <p data-testid="cockpit-last-operated" className="text-xs text-ink-secondary font-bold">
                      {operating.last_operated
                        ? `Last operated ${String(operating.last_operated)}`
                        : 'NEVER OPERATED — the organism has not run a cycle for this entity yet.'}
                    </p>
                    {/* BOTH counts: operating_cycles counts only what THIS roster ran, so showing it alone
                        produces the clause's own failure case for an entity cycled another way. */}
                    <p data-testid="cockpit-cycle-counts" className="text-xs text-ink-secondary mt-1 font-medium">
                      {Number(operating.operating_cycles ?? 0)} cycle(s) run by the roster's operate step
                      {Number(operating.establishment_cycles ?? 0) > 0
                        ? ` (${Number(operating.establishment_cycles)} of them at establishment, not by the autonomous beat)` : ''}
                      {' · '}
                      {operating.ledger_cycles === null || operating.ledger_cycles === undefined
                        ? 'the ledger count could not be read'
                        : `${Number(operating.ledger_cycles)} posted in its ledger`}
                    </p>
                    {/* a ledger that could not be READ is not zero, and it says why */}
                    {operating.ledger_cycles_unavailable && (
                      <p data-testid="cockpit-ledger-unavailable" className="text-xs text-danger mt-1 leading-relaxed">
                        The ledger count is NOT zero — it could not be read: {String(operating.ledger_cycles_unavailable)}
                      </p>
                    )}
                    <p data-testid="cockpit-cycle-counts-basis" className="text-xs text-ink-muted mt-1 leading-relaxed">
                      {String(operating._counts_basis ?? operating.operating_cycles_basis ?? '')}
                    </p>
                    {/* P3.26 clause (2) — the life cycle; dormancy is self-service and reversible */}
                    <p data-testid="cockpit-lifecycle" className="text-xs text-ink-secondary mt-2">
                      Life cycle: {operating.lifecycle_state ? String(operating.lifecycle_state) : 'UNRECORDED (registered before the life cycle existed; operated as before)'}
                      {' '}
                      {operating.lifecycle_state !== 'retired' && (
                        <button type="button" data-testid="cockpit-lifecycle-toggle"
                          className="ml-2 px-2 py-0.5 rounded border border-subtle text-xs text-ink-secondary hover:bg-surface-raised"
                          onClick={async () => {
                            const to = operating.lifecycle_state === 'dormant' ? 'awake' : 'dormant';
                            setLifecycleMsg('');
                            //  W1053 - a call that reached no server is said: nothing caught it, so the press did nothing visible. A
                            //  refusal is said beside the toggle, not in the roster's own line above the panel
                            try {
                              const r = await axios.post<Dict>(`/api/v1/economy/living-vsbs/${selected}/lifecycle`, { to }, { validateStatus: () => true });
                              if (r.status === 200 && r.data) setOperating({ ...operating, lifecycle_state: (r.data as Dict).to, lifecycle_basis: (r.data as Dict).basis });
                              else setLifecycleMsg(`The life-cycle change was refused (HTTP ${r.status}): ${String((r.data as any)?.detail?.basis ?? bodyDetail(r.data, 'no reason given'))}`);
                            } catch (e: unknown) { setLifecycleMsg(`The life-cycle change was not made: ${errorMessage(e)}`); }
                          }}>
                          {operating.lifecycle_state === 'dormant' ? 'Wake' : 'Make dormant'}
                        </button>
                      )}
                    </p>
                    {lifecycleMsg && <p role="alert" data-testid="cockpit-lifecycle-error" className="text-xs font-bold text-danger">{lifecycleMsg}</p>}
                    {operating.lifecycle_basis && <p className="text-xs text-ink-muted leading-relaxed">{String(operating.lifecycle_basis)}</p>}
                    {/* FU-869 (W833) - a retired entity can be brought back: the Owner proposes a restore through Change Control */}
                    {operating.lifecycle_state === 'retired' && (
                      <div data-testid="cockpit-restore" className="mt-2 space-y-1">
                        <div className="flex gap-2">
                          <input value={restoreWhy} onChange={e => setRestoreWhy(e.target.value)} placeholder="Why restore it?"
                            className="flex-1 text-xs bg-overlay border border-subtle rounded px-2 py-1 text-ink-secondary" />
                          <button type="button" data-testid="cockpit-restore-propose" disabled={!restoreWhy.trim()}
                            className="px-2 py-0.5 rounded border border-subtle text-xs text-ink-secondary hover:bg-surface-raised disabled:opacity-40"
                            onClick={async () => {
                              setRestoreNote('');
                              try {   // W1053 - a call that reached no server is said, as above
                                const r = await axios.post<Dict>(`/api/v1/economy/living-vsbs/${selected}/propose-restore`, { why: restoreWhy }, { validateStatus: () => true });
                                setRestoreNote(r.status === 200 && r.data
                                  ? String((r.data as Dict).basis ?? 'filed through Change Control')
                                  : `The restore was not filed (HTTP ${r.status}): ${String((r.data as any)?.detail?.basis ?? bodyDetail(r.data, 'no reason given'))}`);
                              } catch (e: unknown) { setRestoreNote(`The restore was not filed: ${errorMessage(e)}`); }
                            }}>
                            Propose a restore
                          </button>
                        </div>
                        {restoreNote && <p data-testid="cockpit-restore-note" className="text-xs text-ink-muted leading-relaxed">{restoreNote}</p>}
                        <p className="text-xs text-ink-muted leading-relaxed">
                          A restore is filed through Change Control and applied only when it is approved and implemented. It returns
                          the entity to the state it was retired from; the balance its retirement moved to the Capital Fund stays in the fund.
                        </p>
                      </div>
                    )}
                    {/* FU-470 — the lineage: whom this entity descends from, and how deep it sits */}
                    <p data-testid="cockpit-lineage" className="text-xs text-ink-muted mt-2 leading-relaxed">
                      {operating.lineage_state === 'resolved'
                        ? <>Lineage: child of {String(operating.parent_vsb)} · lineage depth {String(operating.lineage_generation ?? operating.generation ?? 'unrecorded')} (depth from its founder, NOT the number of evolutions applied)</>
                        : operating.lineage_state === 'no_parent'
                          ? <>Lineage: established directly by its founder · lineage depth 0 (a root)</>
                          : operating.lineage_state === 'unresolved'
                            ? <>Lineage: a parent was stated and could not be resolved, so the depth is UNKNOWN</>
                            : <>Lineage: not recorded (this entity predates the lineage field)</>}
                      {operating.lineage_basis && <span className="block text-ink-muted">{String(operating.lineage_basis)}</span>}
                    </p>
                    {/* P3.28 clause (4) — the last money cycle's governance, with what the gate did NOT read */}
                    <p data-testid="cockpit-last-governance" className="text-xs text-ink-muted mt-2 leading-relaxed">
                      {operating.last_governance && typeof operating.last_governance === 'object'
                        ? <>Last cycle governance: {String((operating.last_governance as Dict).status ?? 'unrecorded')} by {String((operating.last_governance as Dict).gate ?? 'an unnamed gate')}
                            {(operating.last_governance as Dict).screened ? ` · screened: ${String((operating.last_governance as Dict).screened)} ("${String((operating.last_governance as Dict).label_screened ?? '')}")` : ''}
                            {(operating.last_governance as Dict).coverage_limit ? <span className="block text-ink-muted">Limit: {String((operating.last_governance as Dict).coverage_limit)}</span> : null}</>
                        : <>No governed cycle is recorded for this entity yet, so no governance status is shown.</>}
                    </p>
                    {/* the governing flags, per entity, with ABSENT distinguished from stated-off */}
                    <p data-testid="cockpit-tending-flags" className="text-xs text-ink-muted mt-2 leading-relaxed">
                      Tending: auto_economy {operating.auto_economy === false ? 'OFF' : 'on'}
                      {' · '}auto_compliance {operating.auto_compliance === false ? 'OFF' : 'on'} (recorded; the re-screen does not read it)
                      {operating.auto_economy === undefined && operating.auto_compliance === undefined
                        ? ' — neither flag is recorded on this entity: it was registered before the fields '
                          + 'existed, and absent is read as ON because the organism was already tending it.'
                        : ''}
                    </p>
                    {/* W799 (FU-1161) - which flag the beat reads. Both were shown as deciding tending, and neither
                        was read; the economy cycle now reads its flag, and the re-screen deliberately reads none. */}
                    {/* W1715 (FU-1971) - the founder's own choice: tending on or off. The re-screen stays on. */}
                    <div className="flex items-center gap-2 mt-1">
                      <Button type="button" data-testid="cockpit-tending-toggle" disabled={tendingBusy}
                        onClick={() => setTending(operating.auto_economy === false)}
                        className="text-xs bg-surface-raised text-ink-secondary">
                        {operating.auto_economy === false ? 'Turn tending on' : 'Turn tending off'}
                      </Button>
                      {tendingMsg && <span data-testid="cockpit-tending-message" className="text-xs text-ink-muted">{tendingMsg}</span>}
                    </div>
                    <p data-testid="cockpit-tending-basis" className="text-xs text-ink-muted mt-1 leading-relaxed">
                      The economy cycle needs BOTH: the organism beating with its own lever on, and this entity's
                      auto_economy flag. The §11 re-screen reads no entity flag: an entity may not opt out of being
                      re-screened, so it takes every living entity in turn while the organism's re-screen lever is on.
                      A flag on an entity the heartbeat is not running for tends nothing.
                    </p>
                  </>
                )}
              </Card>

              {detail && (
                <Card className="p-6 border-ok/20" data-testid="cockpit-evolution-timeline">
                  <h4 className="text-xs font-semibold text-ok mb-3">Evolution so far</h4>
                  <div className="grid grid-cols-1 @[560px]:grid-cols-3 gap-3 text-xs">
                    <div>
                      <p className="text-ink-muted">Cycles run</p>
                      <p className="text-ink font-bold">{Number(detail.evolution_cycles_run ?? 0).toLocaleString()}</p>
                      <p className="text-xs text-ink-muted">a cycle FILES proposals; it does not change the traits</p>
                    </div>
                    <div>
                      <p className="text-ink-muted">Last cycle</p>
                      <p className="text-ink font-bold">{detail.last_evolution_cycle ? String(detail.last_evolution_cycle) : 'never run'}</p>
                    </div>
                    <div>
                      <p className="text-ink-muted">Generation</p>
                      <p className="text-ink font-bold">{Number(detail.generation ?? 0)}</p>
                      <p className="text-xs text-ink-muted">
                        {detail.last_evolved
                          ? <>a mutation was last APPLIED {String(detail.last_evolved)}</>
                          : <>no mutation has ever been applied{Number(detail.evolution_cycles_run ?? 0) > 0 ? ' — the cycles above only filed proposals' : ''}</>}
                      </p>
                    </div>
                  </div>
                  {/* P3.2 clause (5) — the per-instance living-plan pillar, re-scored only after an APPLIED evolution */}
                  <p className="text-xs text-ink-muted mt-3" data-testid="cockpit-living-pillar">
                    {detail.living_pillar && typeof detail.living_pillar === 'object'
                      ? <>Living-plan pillar: {String((detail.living_pillar as Dict).status ?? 'unrecorded')} at generation {String((detail.living_pillar as Dict).scored_at_generation ?? '—')}, scored {String((detail.living_pillar as Dict).scored_at ?? 'at an unrecorded time')} · {String((detail.living_pillar as Dict).basis ?? '')}</>
                      : <>Living-plan pillar: not scored. It is re-scored only after an approved evolution is applied, and {Number(detail.generation ?? 0) > 0 ? 'none has been scored since this instance evolved' : 'this instance has not evolved yet'}.</>}
                  </p>
                  {detail.evolution_pending_cca ? (
                    <p className="text-xs text-warn mt-3" data-testid="cockpit-evolution-pending">
                      A review is pending: change record {String(detail.evolution_pending_cca)} is awaiting your decision
                      in Change Control. Approve it there, then use “Apply an approved evolution” below — approval
                      alone does not mutate the genome.
                    </p>
                  ) : (
                    <p className="text-xs text-ink-muted mt-3">No evolution review is pending.</p>
                  )}
                  {(detail.evolution_proposals || []).length > 0 && (
                    <ul className="mt-2 space-y-1">
                      {(detail.evolution_proposals || []).map((p: any, i: number) => (
                        <li key={i} className="text-xs text-ink-muted">
                          <span className="text-ink-secondary font-bold">{String(p.trait ?? '?')}</span>: {String(p.proposed_change ?? '')}
                        </li>
                      ))}
                    </ul>
                  )}
                </Card>
              )}
              {/* P3.7 (W586) — §13 THE REPO ITSELF: its declared tree, each file openable, and the
                  archive. Every fetch goes through axios so the Bearer travels; a raw anchor to this
                  user-scoped route would 401 the moment auth is on. An entity with NO repo is SAID to
                  have none, never drawn as an empty tree. */}
              <Card className="p-6 border-info/30" data-testid="cockpit-repo">
                <div className="flex items-center justify-between gap-2 mb-2">
                  <h4 className="text-xs font-semibold text-info">The repository (§13)</h4>
                  {repoTree && repoTree.length > 0 && (
                    <Button type="button" onClick={downloadRepoZip} disabled={!!repoBusy}
                      data-testid="cockpit-repo-zip"
                      className="bg-info/15 text-info text-xs flex items-center gap-1.5">
                      {repoBusy === 'zip' ? <Loader2 size={12} className="animate-spin" /> : null}
                      Download all {repoTree.length} file(s) as a zip
                    </Button>
                  )}
                </div>
                {repoErr && <p role="alert" data-testid="cockpit-repo-error" className="text-xs font-bold text-danger">{repoErr}</p>}
                {/* P3.7 (W586) — §12 × §13: this entity's own products onto the marketplace, UNPRICED.
                    Nothing here sets a price: what an entity charges is the Owner's to decide, and a
                    default would read as a price somebody chose. */}
                <div className="flex items-center gap-2 flex-wrap border-t border-subtle pt-2 mt-1">
                  <Button type="button" onClick={listEntityProducts} disabled={!!repoBusy}
                    data-testid="cockpit-list-products"
                    className="bg-accent/10 text-accent text-xs flex items-center gap-1.5">
                    {repoBusy === 'listing' ? <Loader2 size={12} className="animate-spin" /> : null}
                    List this entity's products on the marketplace (§12)
                  </Button>
                  {listedResult && (
                    <p data-testid="cockpit-listed-result" className="text-xs font-bold text-ink-muted leading-relaxed">
                      {String(listedResult.basis ?? '')}
                    </p>
                  )}
                </div>
                {/* NO EMPTY TREE HERE, BY DESIGN — the backend's own sentence, which distinguishes
                    "never generated" from "a manifest whose files are gone". */}
                {repoNone && (
                  <p data-testid="cockpit-repo-none" className="text-xs font-bold text-warn leading-relaxed">{repoNone}</p>
                )}
                {!repoNone && !repoErr && repoTree === null && (
                  <p className="text-xs font-bold text-ink-muted animate-pulse">Reading the repository…</p>
                )}
                {repoTree && (
                  <div className="grid grid-cols-1 @[820px]:grid-cols-2 gap-3">
                    <div className="max-h-56 overflow-y-auto space-y-0.5" data-testid="cockpit-repo-tree">
                      {repoTree.map(p => (
                        <button key={p} type="button" onClick={() => openRepoFile(p)} disabled={!!repoBusy}
                          data-testid={`repo-file-${p}`}
                          className={`w-full text-left px-2 py-1 rounded text-xs font-mono transition-colors ${repoFile?.path === p ? 'bg-info/10 text-info' : 'text-ink-muted hover:bg-surface hover:text-ink-secondary'}`}>
                          {repoBusy === p ? '… ' : ''}{p}
                        </button>
                      ))}
                      {repoTree.length === 0 && (
                        <p className="text-xs font-bold text-warn">This repository declares no files at all — a fact about the manifest, not a view of an empty folder.</p>
                      )}
                    </div>
                    <div className="p-2 rounded-lg bg-overlay border border-subtle min-h-[6rem]">
                      {repoFile ? (
                        <>
                          <p className="text-xs font-semibold text-info mb-1">
                            {repoFile.path}{repoFile.bytes ? ` · ${repoFile.bytes} bytes` : ''}
                          </p>
                          <pre data-testid="cockpit-repo-preview" className="text-xs text-ink-muted whitespace-pre-wrap break-all max-h-44 overflow-y-auto">{repoFile.text.slice(0, 4000)}</pre>
                        </>
                      ) : (
                        <p className="text-xs font-bold text-ink-muted">Select a file to preview it. Its contents are fetched from this entity's repo, not rendered from the manifest.</p>
                      )}
                    </div>
                  </div>
                )}
              </Card>

              {/* W299 — §13 growth machinery, now reachable for THIS entity (previously API-only) */}
              <Card className="p-6 border-ok/30">
                <h4 className="text-xs font-semibold text-ok mb-2">Grow this enterprise (§13)</h4>
                <div className="flex flex-wrap gap-2">
                  <Button type="button" onClick={() => runGrowth('ship')} disabled={!!growthBusy}
                    className="bg-ok/15 text-ok text-xs flex items-center gap-1.5">
                    {growthBusy === 'ship' ? <Loader2 size={13} className="animate-spin" /> : <Play size={13} />} Ship the repo (all surfaces, one whole)
                  </Button>
                  <Button type="button" onClick={() => runGrowth('cascade')} disabled={!!growthBusy}
                    className="bg-ok/15 text-ok text-xs flex items-center gap-1.5">
                    {growthBusy === 'cascade' ? <Loader2 size={13} className="animate-spin" /> : <Play size={13} />} Run the repo's cascade
                  </Button>
                  <Button type="button" onClick={() => runGrowth('evolve')} disabled={!!growthBusy}
                    className="bg-ok/15 text-ok text-xs flex items-center gap-1.5">
                    {growthBusy === 'evolve' ? <Loader2 size={13} className="animate-spin" /> : <Play size={13} />} Evolve (re-ships the repo)
                  </Button>
                  {/* W503 (FU-263) — apply an evolution the Owner has already APPROVED in Change Control.
                      Filing a proposal is not a mutation: the genome advances only when this runs. */}
                  <Button type="button" onClick={() => runGrowth('apply')} disabled={!!growthBusy}
                    data-testid="cockpit-apply-evolution"
                    className="bg-ok/15 text-ok text-xs flex items-center gap-1.5">
                    {growthBusy === 'apply' ? <Loader2 size={13} className="animate-spin" /> : <Play size={13} />} Apply an approved evolution
                  </Button>
                </div>
                {growthResult && (
                  <div className="mt-3 p-3 rounded-xl bg-overlay border border-subtle text-xs text-ink-secondary space-y-1">
                    {growthResult.error ? (
                      <p className="text-danger">{String(growthResult.error)}</p>
                    ) : growthResult.kind === 'apply' ? (
                      /* W503 (FU-263) — `applied` and `generation_advanced` are the facts that separate a
                         real mutation from a filing, which is the distinction W493 found the old counter
                         collapsing. A refusal says its own reason rather than reading as a success. */
                      <p data-testid="cockpit-apply-result">
                        {growthResult.applied
                          ? <>Applied · record {String(growthResult.cca_id ?? '—')} · {String(growthResult.mutations_applied ?? 0)} mutation(s) · generation {String(growthResult.generation ?? '—')}
                              {growthResult.generation_advanced
                                ? ' (advanced by this apply)'
                                : ' (NOT advanced)'}
                              {growthResult.generation_basis && <span className="block text-ink-muted">{String(growthResult.generation_basis)}</span>}
                              {growthResult.living_pillar_rescore && (
                                <span className="block text-ink-muted" data-testid="cockpit-apply-pillar">
                                  Living-plan pillar: {growthResult.living_pillar_rescore.rescored ? 're-scored' : `not re-scored (${String(growthResult.living_pillar_rescore.refused ?? 'no reason reported')})`} · {String(growthResult.living_pillar_rescore.basis ?? '')}
                                </span>
                              )}
                            </>
                          : <>Nothing was applied — {String(growthResult.reason ?? 'no reason reported')}{growthResult.detail ? `: ${String(growthResult.detail)}` : ''}. An evolution must be APPROVED in Change Control first; filing a proposal does not mutate the genome.</>}
                      </p>
                    ) : growthResult.kind === 'ship' ? (
                      <p>Shipped {Object.values(growthResult.surfaces || {}).filter((s: any) => s && !s.error && !s.deferred).length} of {Object.keys(growthResult.surfaces || {}).length} surfaces · all surfaces written: {String(growthResult.coherent_whole)}{growthResult.coherent_whole_basis ? ` (${growthResult.coherent_whole_basis})` : ''} · {growthResult.version_control?.commit ? `commit ${growthResult.version_control.commit}` : `not committed: ${String(growthResult.version_control?.note ?? 'no reason reported')}`}</p>
                    ) : growthResult.kind === 'cascade' ? (
                      <p>Cascade run {growthResult.repo_run?.run_id} · plan: {growthResult.repo_run?.plan_binding?.result ?? '—'} · {growthResult.version_control?.commit ? `committed ${growthResult.version_control.commit}` : `not committed: ${String(growthResult.version_control?.note ?? 'no reason reported')}`}</p>
                    ) : (
                      /* W493 (FU-165, C4) - this read "Generation 1 · 1 proposals" for a cycle that
                         applied nothing: the counter advanced on FILING, while the genome mutates only
                         after the Owner approves the change record. Both facts are shown. */
                      <>
                        <p data-testid="evolve-outcome">
                          {growthResult.applied
                            ? `Generation ${growthResult.generation} applied`
                            : `Still generation ${growthResult.generation} — nothing applied yet`}
                          {' · '}cycle {growthResult.evolution_cycles_run ?? '—'}
                          {' · '}{(growthResult.proposals || []).length} proposal(s)
                          {' · '}repo: {growthResult.repo_refresh?.action ?? 'no repo yet'}
                        </p>
                        {growthResult.outcome_basis && (
                          <p className="text-xs text-ink-muted leading-relaxed" data-testid="evolve-outcome-basis">
                            {growthResult.outcome_basis}
                          </p>
                        )}
                        {/* the API also says what the generation counter MEANS; the self-check found this
                            field was produced and rendered nowhere */}
                        {growthResult.generation_basis && (
                          <p className="text-xs text-ink-muted leading-relaxed" data-testid="evolve-generation-basis">
                            {growthResult.generation_basis}
                          </p>
                        )}
                        {/* W493 (self-check) - both of these were produced by the API and reached no
                            page until the corrected `keys` check named them. */}
                        {growthResult.pending_cca_is_from_an_earlier_cycle && (
                          <p className="text-xs text-warn leading-relaxed" data-testid="evolve-inherited-cca">
                            This cycle proposed nothing — the pending review is from an EARLIER cycle, not this one.
                          </p>
                        )}
                      </>
                    )}
                  </div>
                )}
              </Card>
              <Card className="p-6">
                <div className="flex items-center justify-between gap-3 flex-wrap">
                  <div>
                    <h4 className="text-sm font-black text-ink uppercase tracking-wide">End-to-end Transformation</h4>
                    {/* W493 (refutation) - "simulated on a digital twin" names a twin model that does
                        not exist; the cascade runs as staged prompts on the in-house fabric. */}
                    <p className="text-xs text-ink-muted mt-1">Run the whole org cascade for this VSB: Chief of the Board → Board → AI CEO → C-Suite → CoE → BTO → Build-to-Order, governed arms-length and run as staged prompts on the in-house fabric — no twin model is simulated.</p>
                  </div>
                  <Button type="button" onClick={runTransformation} disabled={txRunning} className="bg-highlight text-accent-ink flex items-center gap-2 text-xs shrink-0">
                    {txRunning ? <Loader2 size={14} className="animate-spin" /> : <Play size={14} />} Run transformation
                  </Button>
                </div>
                {txErr && <p data-testid="cockpit-transformation-error" role="alert" className="text-xs font-bold text-danger mt-2">{txErr}</p>}
              </Card>
              {tx && (
                <>
                  <Card className="p-6">
                    {/* W481 (FU-122) — 'validated' is three-state and a presence check is never a verification */}
                    <h4 className="text-xs font-semibold text-ink-muted mb-3">Cascade ({(tx.cascade || []).length} stages · {tx.validation?.verified_stages ?? 0}/{tx.validation?.assessable_stages ?? '—'} assessable verified · {tx.validation?.validated === true ? 'validated' : tx.validation?.validated === false ? 'not validated' : 'not assessable'})</h4>
                    {tx.validation?.validated_basis && (
                      <p className="text-xs text-warn font-semibold mb-3 leading-relaxed">{tx.validation.validated === true ? 'Validated — ' : tx.validation.validated === false ? 'Not validated — ' : 'Not assessable — '}{tx.validation.validated_basis}</p>
                    )}
                    <div className="space-y-2">
                      {(tx.cascade || []).map((s: Dict, i: number) => (
                        <div key={i} title={s.basis ?? ''} className="flex items-start gap-3 text-xs">
                          <span className="text-accent-2 font-black shrink-0">{s.step}.</span>
                          <div>
                            <span className="text-ink font-black uppercase tracking-wide">{s.tier}</span>
                            {s.delegates_to && <span className="text-ink-muted"> → {s.delegates_to}</span>}
                            <p className="text-ink-muted">{s.action}</p>
                            {s.basis && <p className="text-ink-muted text-xs leading-relaxed">{s.checks === 'presence' ? 'presence check: ' : ''}{s.basis}</p>}
                          </div>
                          {/* W461 — three states: verified · not assessable (nothing is checked) · checked and failed */}
                          {s.verified === true ? (s.checks === 'delivery'
                              ? <ShieldCheck size={12} className="text-ok ml-auto shrink-0 mt-0.5" />
                              : <ShieldCheck size={12} className="text-ink-muted ml-auto shrink-0 mt-0.5" aria-label={`${s.checks} check only`} />)
                            : s.verified === null ? <span className="text-ink-muted ml-auto shrink-0 font-black" aria-label="not assessable">—</span>
                            : <span className="text-warn ml-auto shrink-0 font-black" aria-label="checked and not verified">○</span>}
                        </div>
                      ))}
                    </div>
                  </Card>
                  <div className="grid grid-cols-1 @[700px]:grid-cols-2 gap-4">
                    <Card className="p-6">
                      <h4 className="text-xs font-semibold text-ink-muted mb-3 flex items-center gap-2"><Boxes size={14} /> Operational delivery resources</h4>
                      <div className="flex flex-wrap gap-1.5">{(tx.operational_delivery_resources || []).map((r: string, i: number) => <span key={i} className="px-2 py-1 rounded-md bg-surface-raised text-xs font-black uppercase text-ink-secondary">{r}</span>)}</div>
                    </Card>
                    <Card className="p-6">
                      <h4 className="text-xs font-semibold text-ink-muted mb-3 flex items-center gap-2"><ScrollText size={14} /> Products / Services catalogue ({(tx.products_services_catalogue || []).length})</h4>
                      <ul className="text-xs text-ink-secondary space-y-1">{(tx.products_services_catalogue || []).slice(0, 10).map((p: Dict, i: number) => <li key={i}>· {p.name}</li>)}</ul>
                    </Card>
                  </div>
                  {tx.digital_twin?.projection && (
                    <Card className="p-6">
                      <h4 className="text-xs font-semibold text-ink-muted mb-2">Structural twin · projection (not a simulation)</h4>
                      <p className="text-xs text-ink-muted">API-surface coverage projected: <span className="text-accent-2 font-black">{String(tx.digital_twin.projection.projected ?? '—')}</span> (current {String(tx.digital_twin.projection.current ?? '—')}, {tx.digital_twin.projection.formula}) · intent gate: {tx.governance?.status}{tx.governance?.content_screened === false ? ' (the intent only — not this projection)' : ''}</p>
                      <p className="text-xs text-warn font-semibold mt-1.5 leading-relaxed">{tx.digital_twin.projection.note}</p>
                    </Card>
                  )}
                </>
              )}

              {/* Build-to-Order configurator — assemble the entity's components into a build blueprint */}
              <Card className="p-6 space-y-4">
                <h4 className="text-sm font-black text-ink uppercase tracking-wide flex items-center gap-2"><Boxes size={15} className="text-accent" /> Build-to-Order configurator</h4>
                <p className="text-xs text-ink-muted">Select the components to assemble into this entity's build blueprint.</p>
                <div className="flex flex-wrap gap-2">
                  {btoComponents.map(comp => {
                    const on = btoSel.includes(comp.id);
                    return (
                      <button key={comp.id} type="button"
                        onClick={() => setBtoSel(s => on ? s.filter(x => x !== comp.id) : [...s, comp.id])}
                        className={`px-3 py-1.5 rounded-lg text-xs font-semibold transition-all ${on ? 'bg-accent/20 text-accent border border-accent/40' : 'bg-surface text-ink-muted border border-subtle hover:text-ink'}`}>
                        {comp.label || comp.id}
                      </button>
                    );
                  })}
                </div>
                <Button type="button" onClick={configureBto} disabled={btoBusy || btoSel.length === 0} className="bg-accent text-accent-ink flex items-center gap-2 text-xs">
                  {btoBusy ? <Loader2 size={14} className="animate-spin" /> : <Boxes size={14} />} Configure build ({btoSel.length})
                </Button>
                {btoErr && <p data-testid="cockpit-configuration-error" role="alert" className="text-xs font-bold text-danger">{btoErr}</p>}
                {btoBlueprint && (
                  <div className="p-4 rounded-xl bg-surface border border-subtle space-y-2">
                    <p className="text-xs text-ink-secondary"><span className="text-ink font-black">{btoBlueprint.entity_name}</span> — {btoBlueprint.component_count} components · {btoBlueprint.resource_count} product resources</p>
                    {((btoBlueprint.unknown_slugs?.length ?? 0) + (btoBlueprint.unknown_components?.length ?? 0)) > 0 && (
                      <p data-testid="cockpit-bto-unknown" className="text-xs text-warn">
                        Not recognised, and in neither count: {[...(btoBlueprint.unknown_components ?? []), ...(btoBlueprint.unknown_slugs ?? [])].map(String).join(' · ')}
                      </p>
                    )}
                    <div className="flex flex-wrap gap-1.5">
                      {Object.keys(btoBlueprint.components || {}).map(k => <span key={k} className="px-2 py-0.5 rounded-md bg-surface-raised text-xs font-black uppercase text-ink-secondary">{k}</span>)}
                    </div>
                    <p className="text-xs font-mono text-ink-muted">blueprint {String(btoBlueprint.blueprint_id).slice(0, 8)}</p>
                  </div>
                )}
              </Card>
            </div>
          )}

          {/* Converse — chat with the living VSB's avatar, grounded in this entity, in-house */}
          {/* W1768 (M31) - the Domains tab: drawn from GET /api/v1/vsb/{id}/domains alone; the plan's objectives ask the
              Instrument Cell, and only the founder's second click runs anything */}
          {/* W2203 (R02) - the organisation view: GET /api/v1/org/{id}/view alone, drawn when this tab is opened */}
          {tab === 'people' && selected && <Card className="p-6"><OrganisationView vsbId={selected} /><Meetings vsbId={selected} /><Assignments vsbId={selected} /><Knowledge vsbId={selected} /><Community vsbId={selected} /><Mentoring vsbId={selected} /><Headquarters vsbId={selected} /><Observations vsbId={selected} /></Card>}

          {tab === 'domains' && selected && (
            <Card className="p-6">
              <CockpitDomains vsbId={selected} domain={detail?.domain}
                objectives={((plan?.objectives || []) as Dict[]).map(o => String(o.title || '')).filter(Boolean)} />
            </Card>
          )}

          {tab === 'chat' && (
            <Card className="p-6 space-y-4">
              <h4 className="text-xs font-semibold text-ink-muted flex items-center gap-2">
                <MessageCircle size={14} /> Converse with {detail.name} <span className="text-ink-muted normal-case font-bold">— grounded in this entity's record, in-house</span>
              </h4>
              <div className="space-y-3 max-h-[440px] overflow-y-auto">
                {messages.length === 0 && (
                  <p className="text-xs text-ink-muted">Ask the enterprise about its mission, plan, next steps, or risks — its avatar answers grounded in this VSB, on Workstation's own fabric.</p>
                )}
                {messages.map((m, i) => (
                  <div key={i} className={m.role === 'you' ? 'text-right' : ''}>
                    <div className={`inline-block max-w-[85%] text-left p-3 rounded-2xl text-[12px] leading-relaxed ${m.role === 'you' ? 'bg-accent-2/15 text-ink-secondary' : 'bg-surface border border-subtle text-ink-secondary'}`}>
                      {m.attached && <span className="inline-flex items-center gap-1 text-xs font-black uppercase text-accent mb-1"><Paperclip size={10} /> image attached</span>}
                      {/* W1255 - the enterprise's reply is rendered by the shared renderer: set in a paragraph as it came, the
                          floor's frame reached the person as raw markdown. A person's own words are shown as typed. */}
                      {m.role === 'vsb'
                        ? <div data-testid="cockpit-chat-reply" className="space-y-1"><RichText text={m.text} /></div>
                        : <p className="whitespace-pre-wrap font-sans">{m.text}</p>}
                      <div className="flex flex-wrap gap-1.5 mt-2">
                        {m.role === 'vsb' && m.served_by && (
                          (() => { const b = provenanceBadge(m.served_by, m.is_external); return <span className={`text-xs font-black uppercase px-2 py-0.5 rounded ${b.cls}`} title={b.title}>{b.label}</span>; })()
                        )}
                        {/* W490 (refutation) — a badge naming the provider is only true when it READ the
                            image. On the failure path image_served_by is set (transmission was attempted)
                            while image_understood stays false, so the badge said 'vision · via openai'
                            about an analysis that never happened. */}
                        {m.role === 'vsb' && m.image_served_by && m.image_understood && (
                          (() => { const b = provenanceBadge(m.image_served_by, m.image_is_external); return <span className={`text-xs font-black uppercase px-2 py-0.5 rounded ${b.cls}`} title={b.title}>vision · {b.label}</span>; })()
                        )}
                        {m.role === 'vsb' && m.attached_requested && m.image_understood === false && (
                          <span data-testid="cockpit-image-not-read" className="text-xs font-black uppercase px-2 py-0.5 rounded bg-warn/20 text-warn">
                            {m.image_status === 'failed_external'
                              ? 'image SENT externally and not read'
                              : m.image_status === 'blocked_by_policy'
                              ? 'image not sent, not read'
                              : 'image not read'}
                          </span>
                        )}
                      </div>
                    </div>
                  </div>
                ))}
              </div>
              {pendingImage && (
                <div className="flex items-center gap-2 text-xs text-accent">
                  <Paperclip size={11} /> {pendingImage.name}
                  <button type="button" onClick={() => setPendingImage(null)} className="text-ink-muted hover:text-ink">✕</button>
                </div>
              )}
              <SendOutside doors={['/api/v1/avatar/chat']} testId="send-outside-converse" name="cockpit-converse" key={selected} />
              {/* G185 (review 2) - on a phone, or enlarged, the box takes a line of its own and the controls wrap under it: in
                  one row the box was a sliver and Send was cut off past the page's edge */}
              <div data-testid="cockpit-composer" className="flex flex-wrap items-center gap-2">
                <input aria-label="Message the VSB" value={chatInput} onChange={e => { setChatInput(e.target.value); keepDraft(converseDraft(selected), e.target.value); }}
                  onKeyDown={e => { if (e.key === 'Enter') sendChat(); }}
                  placeholder={listening ? 'Listening…' : 'Ask about this enterprise…'}
                  className="flex-1 min-w-[12rem] text-xs bg-overlay border border-subtle rounded-xl p-3 text-ink-secondary" />
                <label aria-label="Attach an image" title="Attach an image (analysed by the in-house vision model)"
                  className="p-3 rounded-xl shrink-0 bg-surface-raised text-ink-muted hover:text-ink cursor-pointer transition-all">
                  <Paperclip size={14} />
                  <input type="file" accept="image/*" className="hidden" onChange={e => attachImage(e.target.files?.[0])} />
                </label>
                {canHear && !voiceClosed && (
                  <button type="button" onClick={listenVoice} aria-label={listening ? 'Stop listening' : 'Speak to the enterprise'}
                    title="Speak, and your browser turns it into words" aria-describedby="cockpit-voice-where"
                    className={`p-3 rounded-xl shrink-0 transition-all ${listening ? 'bg-danger/20 text-danger animate-pulse' : 'bg-surface-raised text-ink-muted hover:text-ink'}`}>
                    <Mic size={14} />
                  </button>
                )}
                {canSpeak && (
                  <button type="button" onClick={() => setSpeakReplies(s => !s)} aria-label="Toggle spoken replies"
                    title="Your browser reads the enterprise's replies aloud" aria-describedby="cockpit-read-where"
                    className={`p-3 rounded-xl shrink-0 transition-all ${speakReplies ? 'bg-accent/20 text-accent' : 'bg-surface-raised text-ink-muted hover:text-ink'}`}>
                    <Volume2 size={14} />
                  </button>
                )}
                <select aria-label="Response language" value={chatLang} onChange={e => setChatLang(e.target.value)}
                  title="Respond in this language (in-house)"
                  className="text-xs font-black uppercase bg-surface-raised border border-subtle rounded-xl text-ink-secondary px-2 py-3 shrink-0">
                  {['', 'Arabic', 'Urdu', 'French', 'Spanish', 'Hindi', 'Bengali', 'Mandarin', 'Turkish', 'Malay', 'Swahili'].map(l => (
                    <option key={l || 'en'} value={l}>{l || 'English'}</option>
                  ))}
                </select>
                <Button type="button" onClick={() => sendChat()} disabled={chatting || (!chatInput.trim() && !pendingImage)} className="bg-highlight text-accent-ink flex items-center gap-2 text-xs shrink-0">
                  {chatting ? <Loader2 size={14} className="animate-spin" /> : <Send size={14} />} Send
                </Button>
              </div>
              {chatErr && <p role="alert" data-testid="cockpit-chat-error" className="text-xs font-bold text-danger">{chatErr}</p>}
              {/* W1253 - what was being written to this enterprise before is back in the box, and said so */}
              {keptMsg && chatInput === keptMsg && (
                <p role="status" data-testid="cockpit-draft-restored" className="text-xs font-semibold text-info">
                  What you were writing to this enterprise before is back in the box. It is kept in this browser tab until a
                  reply comes. Press Send when you are ready.
                </p>
              )}
              {canHear && <p id="cockpit-voice-where" data-testid="cockpit-voice-where" className="text-xs text-ink-muted">
                {voiceClosed ? NO_BROWSER_VOICE : HEARD_ELSEWHERE}</p>}
              {canSpeak && <p id="cockpit-read-where" data-testid="cockpit-read-where" className="text-xs text-ink-muted">
                {voiceClosed ? READ_NOT_HERE : readsHere ? READ_ON_DEVICE : READ_ELSEWHERE}</p>}
              <p className="text-xs text-ink-muted">An image is read by a vision model on this platform when one is set up; the reply says which read it, and says so when none did.</p>
            </Card>
          )}
        </>
      )}
    </div>
  );
};
