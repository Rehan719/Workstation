import { SendOutside } from '../../components/SendOutside';   // FU-3621 - the person's own tick, for this one request
import { provenanceMapBadge, apiJson, errorMessage } from '../../lib/api';
import { refusalOf } from '../../lib/agui';   // W1025 - a refused instruction by its reason
import { LocalVoiceButton } from '../../components/LocalVoiceButton';   // FU-2918 (G71) - the Chief's instruction by the local voice
import { RichText } from '../../components/RichText';   // W2701 - a floor or model answer is drawn clean, never raw markdown or the floor's own notes
import React, { useState, useEffect } from 'react';
import { Card, Button } from '@workstation/ui';
import {
  Crown, Loader2, AlertCircle, ShieldCheck, ChevronDown, ChevronUp,
  Users, GitBranch, Sparkles, UserCog,
} from 'lucide-react';

// ── Types ─────────────────────────────────────────────────────────────────────

interface Director { id: string; title: string; mandate: string }
// W398 — GET /api/v1/board/charter had no caller, so the governance INVARIANT it states was
// invisible in the product: direction flows Owner → Chief → Board → AI CEO, and the AI CEO and below
// cannot instruct the board or mutate the genome. That constraint is the point of the structure.
interface Charter {
  owner?: { name?: string; role?: string; vision_summary?: string };
  arms_length_agency?: string;
  applies_to?: string;
  ratification?: string;   // W464 — the Board's ratification duty
}
// W464 (FU-012) — a HIGH change a review approved, waiting for the Board (GET /api/v1/board/ratifications)
interface PendingRatification {
  cca_id: string; title: string; change_type?: string; impact_tier?: string;
  would_do?: string;          // G180 review 2 — what a sensitive record put right would do, and what a no does
  both_must_agree?: string;   // G164 — a customer's switch-over or going live: the representative's yes, waiting for the Board's
  decision_source?: string; decision_source_inferred?: boolean; approved_at?: string | null; submitted_by?: string; vsb_id?: string | null;
  description?: string; review_result?: string;
  twin_prevalidation?: { verdict?: string; source?: string; source_label?: string } | null;
}
interface Status {
  board: string; represents_owner: string; represents_owner_basis?: string; hierarchy: string[];
  chief: Director; directors: Director[]; live?: { organism_health?: number };
  recent_directives?: any[];
  // W671 (ledger v16 R3.5)
  latest_owner_instruction?: { directive_id?: string | null; instruction?: string | null; created_at?: string | null; business_plan_scope?: string | null } | null;
  recent_directives_basis?: string;
}
interface ChiefResult {
  directive_reason?: string | null;   // W633 (FU-565)
  ceo_plan_reason?: string | null;    // W653 (FU-641)
  objectives_fallback?: boolean;      // W651 (FU-686) - the instruction itself, filed in place of a plan
  directive_id: string; owner: string; instruction: string;
  chief_directive: string; ceo_action_plan: string; delegation_chain: string[]; delegation_chain_basis?: string; created_at: string;
  // W270/W284 — the apex runs on the §6 fabric: provenance + gaas verdict + the plan objectives landed
  ai_provenance?: { served_by?: Record<string, number>; any_external?: boolean };
  governance?: { status?: string; screened?: string; covers_directive_content?: boolean; basis?: string };
  objectives_added?: number;
  business_plan_scope?: string;
}
// W279/W284 — a persisted board deliberation (directors' REAL grounded inputs)
interface RecentDirective {
  kind?: string; topic?: string; instruction?: string; created_at?: string;
  directors_engaged?: string[];
  director_inputs?: Record<string, { title: string; live_grounding: string; input: string }>;
}
// P3.30 (ledger v16 R3.11) — what POST /api/v1/board/directive returns: the record it stored
interface BoardDeliberation {
  kind?: string; topic?: string; domain?: string; resolution?: string;
  status?: string; status_basis?: string; chaired_by?: string; created_at?: string;
  directors_engaged?: string[];
  director_inputs?: Record<string, { title?: string; live_grounding?: string; input?: string }>;
  ai_provenance?: { served_by?: Record<string, number>; any_external?: boolean };
}

// ── Component ─────────────────────────────────────────────────────────────────

export const BoardOfDirectors: React.FC = () => {
  const [status, setStatus] = useState<Status | null>(null);
  const [instruction, setInstruction] = useState('');
  const [cascade, setCascade] = useState(true);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState('');
  const [result, setResult] = useState<ChiefResult | null>(null);
  const [open, setOpen] = useState<'directive' | 'plan'>('directive');
  const [charter, setCharter] = useState<Charter | null>(null);
  //  P3.4 (W587) — the Chief's founder model and its BASIS. `null` means NOT LOADED and is never
  //  conflated with a Chief that has no inputs: the second is a fact the model states, the first is not.
  const [chiefModel, setChiefModel] = useState<{
    is_modelled_twin: boolean; reported_as: string; owner_inputs: number;
    carries_owner_record?: boolean;   // P3.30 (ledger v16 R3.8) — the same fact under the name of what it is
    instructions: { count: number }; decisions: { count: number };
    profile: { declared_by_owner: boolean }; basis: string; method?: string;
  } | null>(null);
  const [chiefModelErr, setChiefModelErr] = useState('');
  const [loadErr, setLoadErr] = useState('');
  // W464 (FU-012) — the ratification queue and the Board's decision on it
  const [ratQueue, setRatQueue] = useState<PendingRatification[] | null>(null);
  const [ratLoadErr, setRatLoadErr] = useState('');
  const [ratNotes, setRatNotes] = useState<Record<string, string>>({});
  const [ownerDirection, setOwnerDirection] = useState<Record<string, boolean>>({});
  const [ratBusy, setRatBusy] = useState<string | null>(null);
  // P3.30 (ledger v16 R3.11) — a topic put to the Board from this page
  const [topic, setTopic] = useState('');
  const [topicDomain, setTopicDomain] = useState('');
  const [boardBusy, setBoardBusy] = useState(false);
  const [boardErr, setBoardErr] = useState('');
  const [boardResult, setBoardResult] = useState<BoardDeliberation | null>(null);
  const [ratResult, setRatResult] = useState<{ id: string; ok: boolean; message: string } | null>(null);

  const loadRatifications = async () => {
    try {
      const r = await apiJson<{ pending: PendingRatification[] }>('/api/v1/board/ratifications');
      setRatQueue(r.pending ?? []);
      setRatLoadErr('');
    } catch (e) { setRatLoadErr(`Could not load the ratification queue — ${errorMessage(e)}`); }
  };

  useEffect(() => {
    //  W926 (FU-399 part 7) - each read goes through the checked helper. A refusal's body used to be set as the answer:
    //  a failed read of the Chief's model rendered as "A role, not a modelled twin", and a failed status read blanked
    //  the page. A refusal is now said with the server's reason, and nothing is drawn from it.
    apiJson<Status>('/api/v1/board/status').then(setStatus)
      .catch(e => setLoadErr(`Could not load the board status — ${errorMessage(e)}`));
    apiJson<Charter>('/api/v1/board/charter').then(setCharter)
      .catch(e => setLoadErr(`Could not load the board charter — ${errorMessage(e)}`));
    //  P3.4 (W587) — whether this Chief is a modelled twin or a role, and what it was built from
    apiJson<NonNullable<typeof chiefModel>>('/api/v1/board/chief/model').then(setChiefModel)
      .catch(e => setChiefModelErr(`Could not read whether this Chief is a modelled twin or a role — ${errorMessage(e)}`));
    loadRatifications();
  }, []);

  /* P3.4 (W587) — THE CHIEF'S OWN STANDING, rendered with its basis. A reader meeting their Chief needs
     to know, before they read a word it says, whether it is a twin built from their own record or a role
     speaking the platform's standing values. The two cases are rendered DIFFERENTLY: one rendering for
     both is the defect this item is about. */
  const chiefStanding = () => {
    if (chiefModelErr) return (
      <p role="alert" data-testid="chief-model-error" className="text-xs font-bold text-danger">{chiefModelErr}</p>
    );
    if (!chiefModel) return (
      <p className="text-xs font-bold text-ink-muted animate-pulse">Reading the Chief's standing…</p>
    );
    return chiefModel.is_modelled_twin ? (
      <div data-testid="chief-model-twin" className="space-y-1">
        <p className="text-xs font-semibold text-ok">
          {/* W635 (FU-583) — nothing is modelled: the Chief carries what you wrote */}
          Chief carrying your record — {chiefModel.instructions.count} instruction(s) you wrote ·{' '}
          {chiefModel.decisions.count} decision(s) you made
        </p>
        <p className="text-xs text-ink-muted leading-relaxed">{chiefModel.basis}</p>
      </div>
    ) : (
      <div data-testid="chief-model-role" className="space-y-1">
        {/* AMBER AND SAYING SO: this Chief holds nothing of yours. */}
        <p className="text-xs font-semibold text-warn">
          A role, not a modelled twin
        </p>
        <p className="text-xs text-warn leading-relaxed">{chiefModel.basis}</p>
      </div>
    );
  };

  const decideRatification = async (id: string, decision: 'ratify' | 'refuse') => {
    setRatBusy(id); setRatResult(null);
    try {
      const r = await apiJson<{ decision: string; note?: string; ueg_logged?: boolean }>(
        `/api/v1/board/ratifications/${id}`,
        { method: 'POST', body: { decision, notes: ratNotes[id] ?? '', on_owner_direction: ownerDirection[id] === true } });
      setRatResult({ id, ok: true, message: `${r.decision.toUpperCase()} — ${r.note ?? ''}${r.ueg_logged === false ? ' — the decision STANDS, but its constitutional ledger entry did not land. The gap is recorded on the change record itself and listed under Change Control → ledger gaps (GET /api/v1/cca/ledger-gaps); nothing needs re-deciding.' : ' Recorded on the constitutional ledger.'}` });
    } catch (e) {
      // the backend's own refusal (403 not an admin / no Owner direction, 409 no longer awaiting) — never a success
      setRatResult({ id, ok: false, message: errorMessage(e) });
    } finally {
      setRatBusy(null);
      loadRatifications();
    }
  };

  // P3.30 (ledger v16 R3.11) — the deliberation route had no control on any page. The topic and the optional
  // domain are captured BEFORE the request, and a refusal is shown as text (errorMessage flattens the detail).
  const putTopic = async () => {
    const t = topic.trim();
    if (!t) return;
    const d = topicDomain.trim();
    setBoardBusy(true); setBoardErr(''); setBoardResult(null);
    try {
      const r = await apiJson<BoardDeliberation>('/api/v1/board/directive',
        { method: 'POST', body: d ? { topic: t, domain: d, scope: 'workstation' } : { topic: t, scope: 'workstation' } });
      setBoardResult(r);
      setTopic('');
      apiJson<Status>('/api/v1/board/status').then(setStatus)
        .catch(e => setLoadErr(`The topic was recorded, but the list of recent deliberations could not be re-read — ${errorMessage(e)}`));
    } catch (e) {
      setBoardErr(`Not put to the Board: ${errorMessage(e)}`);
    }
    setBoardBusy(false);
  };

  const instruct = async () => {
    if (!instruction.trim()) return;
    setRunning(true); setError(''); setResult(null);
    try {
      const r = await fetch('/api/v1/board/chief/instruct', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        // W812 (FU-1153) - no owner is sent: the server records the configured owner and says it was not asked for
        body: JSON.stringify({ instruction, cascade_to_ceo: cascade }),
      });
      if (!r.ok) { setError(await refusalOf(r)); setRunning(false); return; }   // W1025
      setResult(await r.json());
    } catch (e: any) { setError(errorMessage(e)); }
    setRunning(false);
  };

  return (
    <div className="space-y-10 pb-24">
      <header>
        <p className="text-xs font-black uppercase tracking-[0.3em] text-accent-2 mb-2">IDBO · Apex Governance</p>
        <h1 className="text-4xl @[640px]:text-5xl font-black tracking-tight text-ink uppercase italic">Board of Directors</h1>
        <p className="text-ink-muted font-bold mt-2 max-w-2xl leading-relaxed">
          The apex governance tier — above the AI CEO. Chaired by your <span className="text-accent-2">Chief</span>,
          standing for you (<span title={status?.represents_owner_basis}>{status?.represents_owner ?? 'the Owner'}</span>) in your presence and absence and directing the
          whole organism on your behalf.
        </p>
        {/* W623 (FU-528, M1 v9 R3.5) — this said "no digital-twin model… Mode 2 is planned" while the same page labelled
            the Chief a modelled twin. The header now renders the one reading the page already computes. */}
        <div className="mt-2 max-w-2xl" data-testid="chief-standing-header">{chiefStanding()}</div>
      </header>

      {loadErr && (
        <p role="alert" className="text-xs font-bold text-danger">{loadErr}</p>
      )}

      {/* W398 — the charter's constitutional invariant, previously fetched by nobody */}
      {charter?.arms_length_agency && (
        <Card className="p-6 border-accent-2/20">
          <h3 className="text-xs font-semibold text-ink-muted mb-3 flex items-center gap-2">
            <ShieldCheck size={13} /> Charter · the constraint that makes this a governance tier
          </h3>
          <p className="text-xs text-ink-secondary font-semibold leading-relaxed">{charter.arms_length_agency}</p>
          {charter.applies_to && (
            <p className="text-xs font-bold text-ink-muted mt-3">Applies to: {charter.applies_to}</p>
          )}
          {charter.ratification && (
            <p className="text-xs text-ink-muted font-semibold leading-relaxed mt-3" data-testid="board-ratification-duty">{charter.ratification}</p>
          )}
          {charter.owner?.role && (
            <p className="text-xs font-semibold text-ink-muted mt-3">
              {charter.owner.name ?? 'Owner'} · {charter.owner.role}
            </p>
          )}
        </Card>
      )}

      {/* W464 (FU-012) — the ratification queue: a HIGH change a review approved waits here; nothing implements it
          until the Board records the Owner's decision. No AI call decides it. */}
      <Card className="p-6 space-y-4 border-orange-400/20" data-testid="board-ratifications">
        <div className="flex items-center justify-between gap-3">
          <h3 className="text-xs font-semibold text-ink-muted flex items-center gap-2">
            <ShieldCheck size={13} /> Pending Board ratification
            {ratQueue && <span className="text-orange-300" data-testid="board-ratification-count">{ratQueue.length}</span>}
          </h3>
          <button type="button" onClick={loadRatifications} className="text-xs font-bold text-ink-muted hover:text-ink-secondary">Refresh</button>
        </div>
        <p className="text-xs text-ink-muted leading-relaxed">
          A HIGH-tier change approved by a review — the reviewing model&rsquo;s decision marker or the organism-health
          threshold rule, not your explicit decision; a decision made before W459 that recorded no source is read as a
          review&rsquo;s — is not implemented until the Board ratifies it on your direction. A change a person approved
          asking for the Board, and a customer&rsquo;s switch-over, going live or sensitive record put right that their representative said yes to, wait
          here too: a person other than that representative confirms it.
          Refusing it rejects the change. Each decision is recorded on the change and, when that write lands, on the
          constitutional ledger (the result below says whether it did).
        </p>
        {ratLoadErr && <p role="alert" className="text-xs font-bold text-danger">{ratLoadErr}</p>}
        {ratQueue && ratQueue.length === 0 && !ratLoadErr && (
          <p className="text-xs text-ink-muted">No change is waiting for ratification.</p>
        )}
        {ratResult && !(ratQueue ?? []).some(q => q.cca_id === ratResult.id) && (
          <p role="status" data-testid="board-ratification-result" className={`text-xs font-bold ${ratResult.ok ? 'text-ok' : 'text-danger'}`}>{ratResult.id}: {ratResult.message}</p>
        )}
        {(ratQueue ?? []).map(q => (
          <div key={q.cca_id} className="p-4 rounded-2xl bg-surface border border-subtle space-y-2" data-testid="board-ratification-row">
            <div className="flex flex-wrap items-center gap-2">
              <p className="text-sm font-black text-ink">{q.title}</p>
              <span className="text-xs font-black uppercase px-1.5 py-0.5 rounded bg-orange-500/15 text-orange-300">{q.impact_tier}</span>
              <span className="text-xs font-mono text-ink-muted">{q.change_type} · {q.cca_id}</span>
            </div>
            <p className="text-xs text-ink-muted">
              approved by: {q.decision_source === 'model_decision_marker' ? 'the reviewing model\u2019s decision marker'
                : q.decision_source === 'health_threshold_rule' ? 'the organism-health threshold rule (not the model)'
                : q.decision_source === 'unrecorded_decision' ? 'a decision made before W459 that recorded no source (read as a review\u2019s)'
                : q.decision_source === 'mandate_representative' ? 'the customer\u2019s own representative, at their own sign-in'
                : q.decision_source === 'admin_override' ? 'an administrator, a person, asking for the Board'
                : q.decision_source}
              {q.decision_source_inferred && (
                <span data-testid="ratification-source-inferred"> (read from the record&rsquo;s shape; the record itself names no source)</span>
              )}
              {q.approved_at ? ` · ${q.approved_at}` : ''}{q.submitted_by ? ` · submitted by ${q.submitted_by}` : ''}{q.vsb_id ? ` · VSB ${q.vsb_id}` : ''}
            </p>
            {q.would_do && <p data-testid="ratification-would-do" className="break-words text-xs text-ink">{q.would_do}</p>}
            {q.both_must_agree && <p data-testid="ratification-both" className="text-xs font-bold text-ink-secondary">{q.both_must_agree}.</p>}
            {!q.change_type?.startsWith('migration_') && <p data-testid="ratification-prevalidation" className="text-xs text-ink-muted">
              §17.5 pre-validation: {q.twin_prevalidation?.verdict
                ? `${q.twin_prevalidation.verdict.toUpperCase()} (${q.twin_prevalidation.source_label ?? q.twin_prevalidation.source})`
                : 'none recorded — implementing it will still need one'}
            </p>}
            {q.description && <p className="text-xs text-ink-muted break-words leading-relaxed">{q.description}</p>}
            {q.review_result && (
              <details className="text-xs text-ink-muted"><summary className="cursor-pointer">The review that approved it</summary>
                <div className="mt-1 space-y-1"><RichText text={q.review_result} /></div></details>
            )}
            <input value={ratNotes[q.cca_id] ?? ''} onChange={e => setRatNotes(n => ({ ...n, [q.cca_id]: e.target.value }))}
              placeholder="Notes for the record (optional)"
              className="w-full bg-overlay border border-subtle rounded-xl px-3 py-2 text-xs text-ink placeholder:text-ink-muted" />
            <label className="flex items-center gap-2 cursor-pointer">
              <input type="checkbox" data-testid="board-ratification-owner-direction" checked={ownerDirection[q.cca_id] === true}
                onChange={e => setOwnerDirection(o => ({ ...o, [q.cca_id]: e.target.checked }))} className="accent-highlight w-4 h-4" />
              <span className="text-xs font-bold text-ink-muted">I record this decision as the Owner&rsquo;s direction</span>
            </label>
            <div className="flex flex-wrap items-center gap-2">
              <Button onClick={() => decideRatification(q.cca_id, 'ratify')} disabled={ratBusy === q.cca_id || ownerDirection[q.cca_id] !== true}
                className="bg-emerald-600/80 text-ink text-xs" data-testid="board-ratify">Ratify</Button>
              <Button onClick={() => decideRatification(q.cca_id, 'refuse')} disabled={ratBusy === q.cca_id || ownerDirection[q.cca_id] !== true}
                className="bg-surface-raised text-ink-secondary text-xs" data-testid="board-refuse">Refuse</Button>
              {ratBusy === q.cca_id && <Loader2 size={14} className="animate-spin text-ink-muted" />}
              {ratResult?.id === q.cca_id && (
                <p role="status" className={`text-xs font-bold ${ratResult.ok ? 'text-ok' : 'text-danger'}`}>{ratResult.message}</p>
              )}
            </div>
          </div>
        ))}
      </Card>

      {/* Hierarchy */}
      {status && (
        <Card className="p-6">
          <h3 className="text-xs font-semibold text-ink-muted mb-4">Governance Hierarchy (arms-length: direction flows down)</h3>
          <div className="flex flex-wrap items-center gap-2">
            {status.hierarchy.map((tier, i) => (
              <React.Fragment key={tier}>
                <span className={`px-3 py-1.5 rounded-lg text-xs font-semibold ${i <= 2 ? 'bg-accent-2/15 text-accent-2 border border-accent-2/30' : 'bg-surface text-ink-muted border border-subtle'}`}>{tier}</span>
                {i < status.hierarchy.length - 1 && <ChevronDown size={12} className="text-ink-muted rotate-[-90deg]" />}
              </React.Fragment>
            ))}
          </div>
        </Card>
      )}

      {/* Chief instruction */}
      <Card className="p-8 space-y-6 border-accent-2/30 bg-accent-2/5">
        <div className="flex items-center gap-3">
          <div className="w-10 h-10 rounded-2xl bg-accent-2/20 flex items-center justify-center"><Crown size={18} className="text-accent-2" /></div>
          <div>
            <h3 className="font-black text-ink text-sm uppercase tracking-wide">Instruct your Chief</h3>
            <p className="text-xs text-ink-muted font-bold">Recorded → Chief directive → AI CEO plan. Each part says what composed it.</p>
          </div>
        </div>
        <textarea
          value={instruction}
          onChange={e => setInstruction(e.target.value)}
          placeholder="Give your Chief an instruction — a wish, a priority, a decision. It is recorded as your instruction and grounds the Chief's direction of the organism."
          rows={3}
          className="w-full bg-surface border border-subtle rounded-2xl p-4 text-sm text-ink placeholder:text-ink-muted focus:outline-none focus:border-accent-2/50 resize-none"
        />
        {/* FU-2918 (G71; P6.13 clause 2, ledger v16 R3.14) — the Chief is instructed by voice heard on this platform
            only (a WAV to the local transcriber, never the browser's speech recognition); what is heard is appended,
            never sent on its own. Where no local transcriber is installed it says so and does not listen. */}
        <div data-testid="chief-instruction-dictate">
          <LocalVoiceButton testId="chief-instruction-voice"
            onTranscript={text => setInstruction(prev => (prev ? prev + ' ' : '') + text)} />
        </div>
        <SendOutside doors={['/api/v1/board/chief/instruct']} />
        <div className="flex flex-wrap items-center gap-4">
          <label className="flex items-center gap-2 cursor-pointer">
            <input type="checkbox" checked={cascade} onChange={e => setCascade(e.target.checked)} className="accent-highlight w-4 h-4" />
            <span className="text-xs font-bold text-ink-muted">Delegate a timelined action plan to the AI CEO</span>
          </label>
          <Button onClick={instruct} disabled={running || !instruction.trim()} className="flex items-center gap-2 bg-highlight text-accent-ink ml-auto">
            {running ? <Loader2 size={16} className="animate-spin" /> : <Sparkles size={16} />}
            {/* W801 (FU-982 R3[3]) - the Chief is the Owner's standing charter and instructions, not an agent
                that deliberates; the label says what the request is doing */}
            {running ? 'Filing the instruction…' : 'Issue Instruction'}
          </Button>
          {error && <p className="text-danger text-xs font-bold flex items-center gap-2"><AlertCircle size={14} /> {error}</p>}
        </div>
      </Card>

      {/* Chief result */}
      {result && (
        <div className="space-y-3">
          <div className="flex items-center gap-2 text-xs font-mono text-ink-muted">
            <ShieldCheck size={12} className="text-ink-muted" /> {result.directive_id} · <span title={result.delegation_chain_basis}>ran: {result.delegation_chain.join(' → ')}</span>
          </div>
          {/* W270/W284 — apex honesty chips: which OWNED resource served, the gaas verdict, what landed on the plan */}
          <div className="flex flex-wrap items-center gap-1.5">
            {result.ai_provenance?.served_by && (
              (() => { const b = provenanceMapBadge(result.ai_provenance?.served_by, result.ai_provenance?.any_external); return <span className={`text-xs font-black uppercase px-1.5 py-0.5 rounded ${b.cls}`} title={`${b.title ? b.title + ' — ' : ''}calls: ${Object.entries(result.ai_provenance?.served_by ?? {}).map(([k, v]) => `${k}×${v}`).join(' · ') || 'none'}`}>{b.label}</span>; })()
            )}
            {/* W505 (FU-195) — WHAT WAS SCREENED, not a clearance. The gate compares the declared INTENT
                against a list of prohibited intents; it never reads the directive's prose. An emerald
                "allowed" beside the directive read as a verdict on the directive, which the gate cannot give.
                Slate for a screen that found nothing, amber when the gate did not run. */}
            {result.governance?.status && (
              <span
                className={`text-xs font-black uppercase px-1.5 py-0.5 rounded ${result.governance.status === 'allowed' ? 'bg-surface-raised text-ink-muted' : 'bg-warn/15 text-warn'}`}
                title={result.governance.basis ?? 'The gaas.v5 pre-gate screens the declared intent, not the directive\'s content.'}
              >
                {result.governance.status === 'allowed'
                  ? `gate: ${result.governance.screened ? 'screened ' + result.governance.screened : 'intent screened'} — not the directive's content`
                  : `gate: ${result.governance.status}`}
              </span>
            )}
            {typeof result.objectives_added === 'number' && (
              <span className={`text-xs font-black uppercase px-1.5 py-0.5 rounded ${result.objectives_added > 0 ? 'bg-accent-2/15 text-accent-2' : 'bg-surface-raised text-ink-muted'}`}>
                {result.objectives_added} objective{result.objectives_added === 1 ? '' : 's'} → living plan{result.business_plan_scope ? ` (${result.business_plan_scope})` : ''}{result.objectives_fallback === true ? ' · your instruction, filed as written' : ''}
              </span>
            )}
          </div>
          <Card className="p-0 overflow-hidden border-slate-800/80">
            <button type="button" onClick={() => setOpen('directive')} className={`w-full flex items-center justify-between p-5 text-left ${open === 'directive' ? 'bg-surface-raised/30' : ''}`}>
              <div className="flex items-center gap-3"><Crown size={14} className="text-accent-2" /><p className="font-black text-ink text-sm">Chief's Board Directive</p></div>
              {open === 'directive' ? <ChevronUp size={14} className="text-ink-muted" /> : <ChevronDown size={14} className="text-ink-muted" />}
            </button>
            {open === 'directive' && <div className="px-5 pb-6 border-t border-slate-800/50 pt-4">
              {/* P3.4 (W587) — the Chief's standing travels WITH its output: a reader of a directive sees
                  whether the Chief that issued it is a twin built from their record or a role. */}
              <div data-testid="chief-standing-with-output" className="mb-3 pb-3 border-b border-slate-800/50">{chiefStanding()}</div>
              {result.directive_reason && <p data-testid="chief-directive-reason" className="text-xs text-warn mb-2">{result.directive_reason}</p>}
              <div className="text-sm text-ink-secondary leading-relaxed space-y-1" data-answer><RichText text={result.chief_directive} /></div></div>}
          </Card>
          {result.ceo_action_plan && (
            <Card className="p-0 overflow-hidden border-slate-800/80">
              <button type="button" onClick={() => setOpen('plan')} className={`w-full flex items-center justify-between p-5 text-left ${open === 'plan' ? 'bg-surface-raised/30' : ''}`}>
                <div className="flex items-center gap-3"><GitBranch size={14} className="text-accent" /><p className="font-black text-ink text-sm">AI CEO Action Plan (delegated)</p></div>
                {open === 'plan' ? <ChevronUp size={14} className="text-ink-muted" /> : <ChevronDown size={14} className="text-ink-muted" />}
              </button>
              {open === 'plan' && <div className="px-5 pb-6 border-t border-slate-800/50 pt-4">
                {typeof result.ceo_plan_reason === 'string' && result.ceo_plan_reason && <p data-testid="ceo-plan-reason" className="text-xs text-warn mb-2">{result.ceo_plan_reason}</p>}
                <div className="text-sm text-ink-secondary leading-relaxed space-y-1" data-answer><RichText text={result.ceo_action_plan} /></div></div>}
            </Card>
          )}
        </div>
      )}

      {/* P3.30 (ledger v16 R3.11) — PUT A TOPIC TO THE BOARD. The specialist deliberation existed as a route no
          screen called. The STATUS is the headline of what comes back and its basis is body text beneath it:
          on the deterministic floor the topic is framed and nothing weighs it, and that must be read before
          the text that follows. */}
      <Card className="p-8 space-y-4 border-subtle" data-testid="board-topic-form">
        <div>
          <h3 className="font-black text-ink text-sm uppercase tracking-wide flex items-center gap-2"><Users size={15} className="text-accent-2" /> Put a topic to the Board</h3>
          <p className="text-xs text-ink-muted font-bold mt-1">What comes back is shown with its own status and with what served it.</p>
        </div>
        <textarea data-testid="board-topic" aria-label="Topic for the Board" value={topic} onChange={e => setTopic(e.target.value)} rows={2}
          placeholder="A question for the Board"
          className="w-full bg-surface border border-subtle rounded-2xl p-4 text-sm text-ink placeholder:text-ink-muted focus:outline-none focus:border-accent-2/50 resize-none" />
        <SendOutside doors={['/api/v1/board/directive']} testId="send-outside-topic" />
        <div className="flex flex-wrap items-center gap-3">
          <input data-testid="board-topic-domain" aria-label="Domain (optional)" value={topicDomain} onChange={e => setTopicDomain(e.target.value)}
            placeholder="Domain (optional)"
            className="bg-surface border border-subtle rounded-xl px-3 py-2 text-xs text-ink placeholder:text-ink-muted w-56" />
          <Button onClick={putTopic} disabled={boardBusy || !topic.trim()} data-testid="board-topic-submit" className="flex items-center gap-2 bg-surface-raised text-ink ml-auto">
            {boardBusy ? <Loader2 size={16} className="animate-spin" /> : <Users size={16} />}
            {boardBusy ? 'Before the Board…' : 'Put to the Board'}
          </Button>
        </div>
        {boardErr && <p role="alert" data-testid="board-topic-error" className="text-danger text-xs font-bold">{boardErr}</p>}
        {boardResult && (
          <div className="space-y-3 pt-3 border-t border-subtle" data-testid="board-topic-result">
            <p data-testid="board-topic-status" className={`text-sm font-black uppercase tracking-wide ${boardResult.status === 'resolved' ? 'text-ok' : 'text-warn'}`}>
              {boardResult.status === 'resolved' ? 'Resolved by the Board'
                : boardResult.status === 'framed_floor_not_deliberated' ? 'Framed by the floor — not deliberated'
                : `Status: ${String(boardResult.status ?? 'not returned')}`}
            </p>
            <p data-testid="board-topic-status-basis" className="text-xs text-ink-secondary leading-relaxed">
              {typeof boardResult.status_basis === 'string' && boardResult.status_basis
                ? boardResult.status_basis : 'The response gave no basis for that status.'}
            </p>
            {boardResult.ai_provenance?.served_by && (() => { const b = provenanceMapBadge(boardResult.ai_provenance?.served_by, boardResult.ai_provenance?.any_external); return (
              <span data-testid="board-topic-provenance" className={`inline-block text-xs font-black uppercase px-1.5 py-0.5 rounded ${b.cls}`} title={b.title}>{b.label}</span>
            ); })()}
            {Object.values(boardResult.director_inputs ?? {}).map((di, i) => (
              <div key={`${String(di.title ?? 'director')}-${i}`} className="border-l-2 border-accent-2/30 pl-3 space-y-0.5">
                <p className="text-xs font-black uppercase text-accent-2">{String(di.title ?? 'director')}</p>
                <p className="text-xs text-ink-muted italic">live grounding: {String(di.live_grounding ?? 'not returned')}</p>
                <p className="text-xs text-ink-secondary leading-relaxed">{String(di.input ?? '').slice(0, 600)}</p>
              </div>
            ))}
            <div>
              <p className="text-xs font-semibold text-ink-muted mb-1">Resolution text — read with the status above</p>
              <p className="text-sm text-ink-secondary leading-relaxed whitespace-pre-wrap">{String(boardResult.resolution ?? '')}</p>
            </div>
          </div>
        )}
      </Card>

      {/* W279/W284 — recent board deliberations: the directors' REAL grounded inputs, previously
          typed on Status but never rendered */}
      {/* W671 (ledger v16 R3.5) — the Owner's own latest instruction, shown whatever the five rows below hold */}
      {status?.latest_owner_instruction?.instruction && (
        <Card className="p-4 border-accent-2/30" data-testid="latest-owner-instruction">
          <p className="text-xs font-semibold text-accent-2 mb-1">Your latest instruction</p>
          <p className="text-sm font-black text-ink">{String(status.latest_owner_instruction.instruction)}</p>
          <p className="text-xs text-ink-muted">
            {String(status.latest_owner_instruction.created_at ?? 'time not recorded')}
            {status.latest_owner_instruction.business_plan_scope ? ` · scope ${String(status.latest_owner_instruction.business_plan_scope)}` : ''}
          </p>
        </Card>
      )}
      {status?.recent_directives_basis && (
        <p className="text-xs text-ink-muted" data-testid="recent-directives-basis">{status.recent_directives_basis}</p>
      )}
      {(status?.recent_directives ?? []).filter((d: RecentDirective) => d.director_inputs || d.topic || d.instruction).length > 0 && (
        <div>
          <h3 className="text-xs font-semibold text-ink-muted mb-3 flex items-center gap-2"><GitBranch size={14} /> Recent Board Deliberations</h3>
          <div className="space-y-3">
            {(status!.recent_directives as RecentDirective[]).slice(-5).reverse().map((d, i) => (
              <Card key={i} className="p-5 space-y-2">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="text-xs font-black uppercase px-1.5 py-0.5 rounded bg-surface text-ink-muted">{d.kind ?? 'chief_instruction'}</span>
                  {(d as any).unprompted === true && (
                    <span data-testid="directive-unprompted" title={String((d as any).instruction_source ?? '')}
                      className="text-xs font-black uppercase px-1.5 py-0.5 rounded bg-warn/15 text-warn">restated by your Chief on a beat — not a new instruction from you</span>
                  )}
                  {(d as any).unprompted === true && (d as any).restated_kind && (
                    <span data-testid="directive-restated-kind"
                      className="text-xs font-black uppercase px-1.5 py-0.5 rounded bg-surface text-ink-muted">
                      {(d as any).restated_kind === 'decision' ? 'restates your last recorded decision' : 'restates your last instruction'}
                    </span>
                  )}
                  {(d as any).status && (
                    <span data-testid="deliberation-status" title={(d as any).status_basis}
                      className={`text-xs font-black uppercase px-1.5 py-0.5 rounded ${(d as any).status === 'resolved' ? 'bg-ok/15 text-ok' : 'bg-warn/15 text-warn'}`}>
                      {(d as any).status === 'resolved' ? 'resolved' : 'framed by the floor — not deliberated'}
                    </span>
                  )}
                  <p className="text-sm font-black text-ink">{d.topic ?? d.instruction}</p>
                  <span className="text-xs text-ink-muted ml-auto">{d.created_at}</span>
                </div>
                {d.director_inputs && Object.values(d.director_inputs).map(di => (
                  <div key={di.title} className="border-l-2 border-accent-2/30 pl-3 space-y-0.5">
                    <p className="text-xs font-black uppercase text-accent-2">{di.title}</p>
                    <p className="text-xs text-ink-muted italic">live grounding: {di.live_grounding}</p>
                    <p className="text-xs text-ink-secondary leading-relaxed">{di.input.slice(0, 400)}{di.input.length > 400 ? '…' : ''}</p>
                  </div>
                ))}
              </Card>
            ))}
          </div>
        </div>
      )}

      {/* Board roster */}
      {status && (
        <div>
          <h3 className="text-xs font-semibold text-ink-muted mb-3 flex items-center gap-2"><Users size={14} /> The Board</h3>
          <div className="grid grid-cols-1 @[560px]:grid-cols-2 gap-3">
            <div className="p-5 rounded-2xl bg-accent-2/10 border border-accent-2/30">
              <div className="flex items-center gap-2 mb-1"><Crown size={15} className="text-accent-2" /><p className="font-black text-ink text-sm">{status.chief.title}</p></div>
              <p className="text-xs text-ink-muted leading-relaxed">{status.chief.mandate}</p>
            </div>
            {status.directors.map(d => (
              <div key={d.id} className="p-5 rounded-2xl bg-surface border border-subtle">
                <div className="flex items-center gap-2 mb-1"><UserCog size={15} className="text-ink-muted" /><p className="font-black text-ink text-sm">{d.title}</p></div>
                <p className="text-xs text-ink-muted leading-relaxed">{d.mandate}</p>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
};
