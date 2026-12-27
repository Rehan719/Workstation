import React, { useState, useEffect, useCallback } from 'react';
import { ImmuneDayList, LeverRollback } from './ImmuneDayList';
import { RegulatoryFields } from './RegulatoryFields';
import { PutRightRequest } from './PutRightRequest';
import { ReadFailures, useReadFailures } from '../../components/ReadFailures';   // W931
import axios from 'axios';
import { axiosDetail, errorMessage } from '../../lib/api';   // W1011 - a refusal's detail as text, whatever its shape
import { RichText } from '../../components/RichText';   // W2701 - a floor or model answer is drawn clean, never raw markdown or the floor's own notes
import { motion, AnimatePresence } from 'framer-motion';
import {
  GitBranch, CheckCircle2, XCircle, Clock, Loader2,
  Plus, RefreshCw, ChevronDown, ChevronUp, Zap, Shield, Undo2,
  type LucideIcon
} from 'lucide-react';

// ── Types — matched to the REAL backend contract (agentic_core/api/change_control.py):
//    list rows carry cca_id / impact_tier / lowercase status; the full record (description,
//    review_result, twin_prevalidation) lives on GET /api/v1/cca/{cca_id}. (Ledger cluster 1.)

type Tier = 'LOW' | 'MEDIUM' | 'HIGH' | 'CRITICAL';
type Status = 'submitted' | 'under_review' | 'approved' | 'rejected' | 'implemented' | 'withdrawn';

interface CCARow {
  cca_id: string;
  title: string;
  change_type: string;
  impact_tier: Tier;
  status: Status;
  submitted_by?: string;
  submitted_at: string;
  reviewed_at?: string | null;
  decision?: string | null;
  est_distributable_wst?: number | null;   // W463 — an economy hold's current amount (virtual WST)
  releasable?: boolean;                    // W463 — whether running the economy action can ever release it
  // W464 (FU-012) — what decided it, and whether a review's approval of a HIGH change still waits for the Board
  decision_source?: string | null;
  awaiting_board_ratification?: boolean;
  // W581 (FU-313) — WHAT WAS PROMISED and what it came to. `confidence_is_declared` is the field that
  // keeps the number honest on screen: a confidence a submitter stated is not one this platform measured,
  // and a reviewer looking at 0.7 on a card cannot tell the difference without being told.
  commitment?: {
    committed_rounds?: number | null;
    confidence?: number | null;
    confidence_is_declared?: boolean;
    basis?: string;
    capacity_at_submit?: { median_hours_per_round?: number | null; rounds_measured?: number | null;
                            p25_hours?: number | null; p75_hours?: number | null } | null;
    capacity_basis?: string | null;
  } | null;
  variance?: {
    elapsed_hours?: number | null;
    rounds_equivalent?: number | null;
    over_by_rounds?: number | null;
    within_commitment?: boolean | null;
    derivation?: string;
  } | null;
  variance_basis?: string | null;
  board_ratification?: 'ratified' | 'refused' | null;
  // W509 — the METHOD gate (W508). `auto_approval_withheld` is present only when an automatic approval was
  // withheld, and `method_check` carries the three-state verdict per requirement. Both were produced by the
  // backend and read by nothing, so the platform withheld approvals silently.
  auto_approval_withheld?: string | null;
  // P3.30 r5 - both facts about a change the method gate withheld and a review then decided
  decision_account?: { method_gate?: string; review?: string; decided_by?: string; basis?: string } | null;
  method_check?: {
    method_available?: boolean;
    may_auto_approve?: boolean | null;
    summary?: string | null;
    why_not_approvable?: string | null;
    requirements?: { requirement: string; lesson?: string; state: string; basis?: string;
                     checkable_from?: string }[];
  } | null;
}

interface CCADetail extends CCARow {
  description?: string;
  rationale?: string | null;
  review_result?: string | null;
  rollback_plan?: string | null;
  // W459 — source_label says whether a twin model produced the verdict; decision_source says what
  // decided the review (a model marker, the organism-health rule, or an explicit admin decision)
  // W494 (FU-107) - the fallback gate returns not_assessable, and says what it decided on
  twin_prevalidation?: { verdict?: string; source?: string; source_label?: string;
                         method?: string } | null;
  prevalidation_basis?: string | null;      // W707 - why the record carries no pre-validation verdict
  decision_source?: string | null;
  hold_reason?: string | null;
  recommendation?: { verdict?: string; source?: string } | null;
  // W505 (FU-157) — S1.10: what implementing it actually DID; S1.18: why the tier is not the one the form
  // showed before submitting.
  implementation_effect?: 'applied' | 'recorded_only' | null;
  implementation_effect_basis?: string | null;
  impact_tier_raised_by?: string | null;
  impact_tier_raised_from?: string | null;
  impact_tier_raised_because?: string | null;
  health_gate?: { decided_on?: string | null; measured_health?: number | null;
                  measured_weight?: number | null; verdict?: string; basis?: string } | null;
}

interface CCAStats {
  total: number;
  pending: number;
  awaiting: number;
  approved: number;
  rejected: number;
  implemented: number;
  // ledger v17 (FU-953) — what the implemented ones did, counted from the same rows as the number above
  implementedApplied: number;
  implementedRecordedOnly: number;
  implementedEffectNotRecorded: number;
}

// W464 — what decided a record, in words (a raw token is never shown as the reason)
const DECIDED_BY_WORDS: Record<string, string> = {
  health_threshold_rule: 'organism-health threshold rule (not the model)',
  model_decision_marker: 'the reviewing model’s decision marker',
  admin_override: 'an explicit admin decision',
  board_refusal: 'the Board, on the Owner’s direction — ratification refused',
  low_tier_auto_approval: 'LOW-tier auto-approval (organism healthy, no immune threat)',
  mandate_representative: 'the customer’s own representative, at their own sign-in',   // G87, G164
  immune_defence_reflex: 'the immune system’s defensive reflex',
  unrecorded_decision: 'not recorded (decided before W459) — read as a review’s',
};

// G164 review 2 — who has said yes to a change that waits for the Board: never "a review" where a person did
const awaitingWords = (source?: string | null): string =>
  source === 'mandate_representative' ? 'the customer’s representative said yes; both must agree, so it waits for the Board, another person'
    : source === 'admin_override' ? 'approved by a person — awaiting Board ratification'
      : 'approved by review — awaiting Board ratification';

// ── Helpers ───────────────────────────────────────────────────────────────────

const TIER_COLORS: Record<Tier, string> = {
  LOW:      'text-ok bg-ok/10 border-ok/20',
  MEDIUM:   'text-warn bg-warn/10 border-warn/20',
  HIGH:     'text-orange-400 bg-orange-500/10 border-orange-500/20',
  CRITICAL: 'text-danger bg-danger/10 border-danger/20',
};

const STATUS_COLORS: Record<Status, string> = {
  submitted:    'text-warn',
  under_review: 'text-warn',
  approved:     'text-ok',
  rejected:     'text-danger',
  implemented:  'text-info',
  withdrawn:    'text-ink-muted',
};

const STATUS_ICONS: Record<Status, LucideIcon> = {
  submitted:    Clock,
  under_review: Shield,
  approved:     CheckCircle2,
  rejected:     XCircle,
  implemented:  Zap,
  withdrawn:    Undo2,
};

const CHANGE_TYPES = [
  { value: 'config_minor',       label: 'Config — Minor',        tier: 'LOW'      },
  { value: 'config_major',       label: 'Config — Major',        tier: 'MEDIUM'   },
  { value: 'organism_mutation',  label: 'Organism Mutation',     tier: 'HIGH'     },
  { value: 'code_change',        label: 'Code Change',           tier: 'HIGH'     },
  { value: 'constitutional',     label: 'Constitutional Change',  tier: 'CRITICAL' },
];

function fmtDate(iso: string) {
  try { return new Date(iso).toLocaleString(); } catch { return iso; }
}

const isPending = (s: Status) => s === 'submitted' || s === 'under_review';

// ── Entry card ────────────────────────────────────────────────────────────────

function CCACard({ entry, onReview, onImplement, refreshing, actionError }: {
  entry: CCARow;
  onReview: (id: string) => void;
  onImplement: (id: string) => void;
  refreshing: string | null;
  actionError: { id: string; message: string } | null;
}) {
  const [expanded, setExpanded] = useState(false);
  const [detail, setDetail] = useState<CCADetail | null>(null);
  const { failures: readFailures, note: noteRead, clear: clearRead } = useReadFailures();   // W931 - a read that fails is said
  const Icon = STATUS_ICONS[entry.status] ?? Clock;

  // The list row is intentionally thin — the description/review live on the detail record.
  const toggle = async () => {
    const opening = !expanded;
    setExpanded(opening);
    if (opening) {   // W459 — refetch on every open: the record may have moved while the card was closed
      try {
        const r = await axios.get(`/api/v1/cca/${entry.cca_id}`);
        setDetail(r.data);
        clearRead("the change's details");
      } catch (e) { noteRead("the change's details")(e); }   // W931 - said in the pane, never "Loading" for ever
    }
  };

  // W459 — the detail was fetched once, so after this page's own review/implement the decision and
  // pre-validation lines stayed stale until a reload; refetch whenever the row itself moves
  useEffect(() => {
    if (!expanded) return;
    axios.get(`/api/v1/cca/${entry.cca_id}`).then(r => { clearRead("the change's details"); setDetail(r.data); }).catch(noteRead("the change's details"));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [entry.status, entry.reviewed_at]);

  return (
    <motion.div
      layout
      initial={{ opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      className="bg-white/4 border border-subtle rounded-xl overflow-hidden"
    >
      <div className="flex items-start gap-3 p-4 cursor-pointer hover:bg-white/3" onClick={toggle}>
        <Icon size={16} className={`mt-0.5 shrink-0 ${STATUS_COLORS[entry.status] ?? 'text-ink'}`} />
        <div className="flex-1 min-w-0">
          <div className="flex items-start justify-between gap-2">
            <p className="text-sm font-semibold text-ink leading-tight">{entry.title}</p>
            <div className="flex items-center gap-2 shrink-0">
              <span className={`text-xs px-2 py-0.5 rounded border font-mono ${TIER_COLORS[entry.impact_tier] ?? TIER_COLORS.MEDIUM}`}>{entry.impact_tier}</span>
              {/* W509 — a record whose automatic approval the method gate withheld says so on the card. A
                  reason shown only to whoever happened to be on the submit form is not recorded anywhere a
                  reviewer looks. */}
              {entry.auto_approval_withheld && (
                <p className="text-xs text-warn mt-2 leading-relaxed" data-testid="cca-method-withheld">
                  <span className="font-black uppercase tracking-widest">Automatic approval withheld · </span>
                  {entry.auto_approval_withheld}
                  {(entry.method_check?.requirements ?? []).some(r => r.state === 'UNMET') && (
                    <span className="block text-ink mt-1">
                      Unmet: {(entry.method_check?.requirements ?? [])
                        .filter(r => r.state === 'UNMET').map(r => r.requirement).join(' · ')}
                    </span>
                  )}
                </p>
              )}
              {/* P3.30 r5 (Owner ruling 2026-10-11) - the record states BOTH facts: what the method gate
                  withheld and why, and what then decided the change at review and why. */}
              {entry.decision_account && (
                <p className="text-xs text-ink-secondary mt-2 leading-relaxed" data-testid="cca-decision-account">
                  {entry.decision_account.method_gate}. Then: {entry.decision_account.review}.
                </p>
              )}
              {entry.decision === 'auto_approved' && (
                <span className="text-xs px-2 py-0.5 rounded border text-ok bg-ok/10 border-ok/20">AUTO</span>
              )}
              {/* W581 (FU-313) — the promise, and whether it was kept. A commitment with no outcome yet
                  shows the promise alone; once there is an outcome the variance shows beside it, and the
                  rounds figure carries its derivation on hover because a round is not a clock unit. */}
              {entry.commitment && (
                <span data-testid="cca-commitment"
                      title={[entry.commitment.basis,
                              // W581 (FU-313) — THE MEASURED CAPACITY, on the surface. A promise in rounds
                              // means nothing without the round length it was made against, and these four
                              // numbers are the only measured thing on this chip.
                              entry.commitment.capacity_at_submit?.median_hours_per_round != null
                                ? `measured capacity: ${entry.commitment.capacity_at_submit.median_hours_per_round}h median round over ${entry.commitment.capacity_at_submit.rounds_measured ?? '?'} rounds`
                                  // W581 — THE SPREAD, not just the median. A promise made against a
                                  // median says nothing about how reliable that base is, and the quartiles
                                  // are the only thing on this record that does.
                                  + (entry.commitment.capacity_at_submit.p25_hours != null
                                      ? ` (quartiles ${entry.commitment.capacity_at_submit.p25_hours}h–${entry.commitment.capacity_at_submit.p75_hours ?? '?'}h)`
                                      : '')
                                : 'capacity was NOT measured at submit',
                              entry.commitment.capacity_basis,
                              entry.variance?.derivation].filter(Boolean).join(' — ')}
                      className="text-xs px-2 py-0.5 rounded border font-mono text-info bg-info/10 border-info/20">
                  {entry.commitment.committed_rounds != null
                    ? `${entry.commitment.committed_rounds}r promised`
                    : 'promised'}
                  {entry.commitment.confidence != null && (
                    <span className="text-ink">
                      {' · '}{Math.round(entry.commitment.confidence * 100)}%
                      {entry.commitment.confidence_is_declared ? ' declared' : ' measured'}
                    </span>
                  )}
                </span>
              )}
              {entry.variance != null && (
                <span data-testid="cca-variance"
                      title={entry.variance.derivation ?? entry.variance_basis ?? undefined}
                      className={`text-xs px-2 py-0.5 rounded border font-mono ${
                        entry.variance.within_commitment === true
                          ? 'text-ok bg-ok/10 border-ok/20'
                          : entry.variance.within_commitment === false
                            ? 'text-warn bg-warn/10 border-warn/20'
                            : 'text-ink bg-white/5 border-subtle'}`}>
                  {entry.variance.rounds_equivalent != null
                    ? `${entry.variance.rounds_equivalent}r actual`
                    : `${entry.variance.elapsed_hours ?? '—'}h actual`}
                  {entry.variance.over_by_rounds != null && entry.variance.over_by_rounds > 0 && (
                    <span>{' · '}+{entry.variance.over_by_rounds}r over</span>
                  )}
                  {entry.variance.rounds_equivalent == null && (
                    <span className="text-ink">{' · not derivable in rounds'}</span>
                  )}
                </span>
              )}
              <span className={`text-xs font-mono uppercase ${STATUS_COLORS[entry.status] ?? 'text-ink'}`}>{entry.status.replace('_', ' ')}</span>
            </div>
          </div>
          <div className="flex flex-wrap items-center gap-x-3 mt-1 text-xs text-ink">
            <span className="font-mono">{entry.change_type}</span>
            <span>·</span>
            <span>{fmtDate(entry.submitted_at)}</span>
            {entry.est_distributable_wst != null && (
              <>
                <span>·</span>
                {/* W463 — the amount a review of this economy hold decides (it is sent with the review) */}
                <span className="font-mono text-warn" data-testid="cca-hold-amount">{entry.est_distributable_wst} WST (virtual)</span>
              </>
            )}
            {entry.submitted_by && (
              <>
                <span>·</span>
                <span className="min-w-0 break-words">{entry.submitted_by}</span>
              </>
            )}
          </div>
        </div>
        {expanded ? <ChevronUp size={14} className="text-ink shrink-0 mt-1" /> : <ChevronDown size={14} className="text-ink shrink-0 mt-1" />}
      </div>

      <AnimatePresence>
        {expanded && (
          <motion.div
            initial={{ height: 0 }} animate={{ height: 'auto' }} exit={{ height: 0 }}
            className="overflow-hidden border-t border-white/8"
          >
            <div className="p-4 space-y-3">
              <ReadFailures failures={readFailures} />
              {detail
                ? <p className="text-sm text-ink">{detail.description || 'No description recorded.'}</p>
                : !Object.keys(readFailures).length && <p className="text-sm text-ink">Loading details…</p>}

              {detail?.review_result && (
                <div className="bg-white/3 border border-white/8 rounded-lg p-3">
                  <p className="text-xs text-ink mb-1 font-semibold uppercase tracking-wider">
                    Review {detail.decision ? `— ${detail.decision.replace('_', ' ')}` : ''}
                  </p>
                  <div className="text-xs text-ink leading-relaxed space-y-1"><RichText text={detail.review_result} /></div>
                </div>
              )}

              {/* W505 (FU-157, S1.10) — WHAT IMPLEMENTING IT DID. A change with no config_change payload
                  applies nothing, and every change submitted from this page's own form is one, yet the record
                  read IMPLEMENTED and counted in the Implemented stat. */}
              {detail?.implementation_effect && (
                <div className="flex items-start gap-2 text-xs" data-testid="cca-implementation-effect">
                  <Shield size={12} className="mt-0.5 shrink-0 text-ink" />
                  <span className={detail.implementation_effect === 'applied' ? 'text-ok' : 'text-warn'}>
                    {detail.implementation_effect === 'applied'
                      ? 'applied — platform behaviour changed'
                      : 'recorded only — nothing was applied to the platform'}
                    {detail.implementation_effect_basis && (
                      <span className="text-ink"> · {detail.implementation_effect_basis}</span>
                    )}
                  </span>
                </div>
              )}
              {detail?.prevalidation_basis && (
                <p className="text-xs font-mono text-ink" data-testid="cca-prevalidation-basis">
                  §17.5 pre-validation: {detail.prevalidation_basis}
                </p>
              )}
              {detail?.twin_prevalidation?.verdict && (
                <p className="text-xs font-mono text-ink" data-testid="cca-twin-line">
                  §17.5 pre-validation:{' '}
                  {/* W494 (FU-107 refutation) - the twin fallback returns 'not_assessable' when too
                      little of the composite is measured to decide. A two-colour ternary painted that
                      RED, which reads as a failed pre-validation: the opposite of "nothing assessed". */}
                  {/* W505 (FU-157, S1.13) — green only for a TWIN verdict. A 'pass' that came from the
                      organism health gate is not a simulation result, and rendering it in the same green as
                      one read as a validated change. */}
                  <span className={detail.twin_prevalidation.verdict === 'pass'
                      ? (detail.twin_prevalidation.source === 'twin_marker' ? 'text-ok' : 'text-warn')
                    : detail.twin_prevalidation.verdict === 'fail' ? 'text-danger' : 'text-ink-muted'}
                        title={detail.twin_prevalidation.method} data-testid="cca-twin-verdict">
                    {detail.twin_prevalidation.verdict.replace(/_/g, ' ').toUpperCase()}
                  </span>{' '}
                  {/* W459 — the label, not the raw token: on the floor there is NO twin model and the
                      verdict is an organism health gate; the old line read as a simulation result */}
                  <span className={detail.twin_prevalidation.source === 'twin_marker' ? 'text-ink' : 'text-warn'}>
                    ({detail.twin_prevalidation.source_label ?? detail.twin_prevalidation.source})
                  </span>
                  {/* P3.30 r6 (ledger v16 R6.11) - HOW the verdict was reached, as text, whenever it was not a
                      twin's: the record's own `method`, which was in the tooltip only */}
                  {detail.twin_prevalidation.source !== 'twin_marker' && detail.twin_prevalidation.method && (
                    <span className="block text-warn mt-1" data-testid="cca-twin-method">{detail.twin_prevalidation.method}</span>
                  )}
                </p>
              )}

              {detail?.decision_source && (detail.decision_source === 'held_awaiting_admin' ? (
                // W459 — a HELD record was decided by nothing; it must never read as "decided by"
                <p className="text-xs font-mono text-warn" data-testid="cca-decision-source">
                  held — awaiting an explicit admin decision
                  {detail.recommendation?.verdict
                    ? ` (recommendation: ${detail.recommendation.verdict}, from ${detail.recommendation.source === 'model_decision_marker' ? 'the reviewing model' : 'the organism-health rule'})`
                    : ''}
                  {/* W802 (FU-982 R3[1]) - a MEDIUM change no model decided is held whoever asks for the review */}
                  {detail.hold_reason === 'nothing_read_the_change'
                    ? ' — nothing read this change (no model returned a decision), so the rule\u2019s verdict is only a recommendation'
                    : ''}
                  {/* W463 — a hold that follows a rejection is held again by any review; only an explicit decision moves it */}
                  {detail.impact_tier === 'CRITICAL' || detail.hold_reason === 'follows_rejection_requires_explicit_decision'
                    || detail.hold_reason === 'nothing_read_the_change'
                    ? ' — decide it in the Governance hub\u2019s Sovereign Sanctum'
                    : ' — a review requested by an admin decides it'}
                </p>
              ) : (
                <p className="text-xs font-mono text-ink" data-testid="cca-decision-source">
                  decided by:{' '}
                  <span className={detail.decision_source === 'health_threshold_rule' ? 'text-warn' : 'text-ink'}>
                    {DECIDED_BY_WORDS[detail.decision_source] ?? detail.decision_source}
                  </span>
                  {/* W464 (FU-012) \u2014 a review's approval of a HIGH change is not final until the Board ratifies it */}
                  {entry.awaiting_board_ratification ? ` \u2014 ${awaitingWords(detail.decision_source)}`
                    : entry.board_ratification === 'ratified' ? ' \u2014 ratified by the Board on the Owner\u2019s direction' : ''}
                </p>
              ))}

              <div className="flex items-center gap-2 pt-1">
                {/* W464 (FU-014) \u2014 a material economy action is CRITICAL: a review never decides it, and requesting
                    one would only freeze the hold's amount; the Owner decides it in the Sanctum */}
                {isPending(entry.status) && entry.change_type === 'economy_material' && (
                  <a href="/governance-hub" onClick={e => e.stopPropagation()} data-testid="cca-economy-sanctum-note"
                     className="text-xs text-warn underline">
                    decided only by the Owner &mdash; in the Governance hub&rsquo;s Sovereign Sanctum
                  </a>
                )}
                {isPending(entry.status) && entry.change_type !== 'economy_material' && (
                  <button
                    onClick={e => { e.stopPropagation(); onReview(entry.cca_id); }}
                    disabled={refreshing === entry.cca_id}
                    className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold bg-blue-600/20 hover:bg-blue-600/35 text-info border border-info/25 disabled:opacity-50"
                  >
                    {refreshing === entry.cca_id ? <Loader2 size={12} className="animate-spin" /> : <Shield size={12} />}
                    Request review
                  </button>
                )}
                {/* W463 — an economy hold is released by running its action; Implement would spend the approval on nothing */}
                {entry.status === 'approved' && entry.change_type === 'economy_material' && entry.releasable !== false && (
                  <span className="text-xs text-warn" data-testid="cca-economy-release-note">
                    approved — run the cycle or transfer it was filed for to release it
                  </span>
                )}
                {/* W463 — a record no economy action can match (filed before the gate's identity rules) is retired */}
                {entry.status === 'approved' && entry.change_type === 'economy_material' && entry.releasable === false && (
                  <button
                    onClick={e => { e.stopPropagation(); onImplement(entry.cca_id); }}
                    disabled={refreshing === entry.cca_id}
                    data-testid="cca-economy-retire"
                    className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold bg-slate-600/20 hover:bg-slate-600/35 text-ink-secondary border border-slate-500/25 disabled:opacity-50"
                  >
                    Retire — no action can release it
                  </button>
                )}
                {entry.status === 'approved' && entry.change_type !== 'economy_material' && entry.awaiting_board_ratification && (
                  <a href="/ceo?tab=board" onClick={e => e.stopPropagation()} data-testid="cca-awaiting-ratification"
                     className="text-xs text-orange-300/90 underline">
                    {awaitingWords(entry.decision_source)} (ratify or refuse it on the Board page)
                  </a>
                )}
                {/* G180 review 2: a customer's migration act is carried out on the Command Centre; marking it implemented here
                    applied nothing and used the agreement up */}
                {entry.status === 'approved' && entry.change_type.startsWith('migration_') && !entry.awaiting_board_ratification && (
                  <span className="text-xs text-ink-secondary" data-testid="cca-migration-note">
                    agreed: it is carried out on the Command Centre by the customer&rsquo;s representative, never here</span>
                )}
                {entry.status === 'approved' && entry.change_type !== 'economy_material' && !entry.change_type.startsWith('migration_') && !entry.awaiting_board_ratification && (
                  <button
                    onClick={e => { e.stopPropagation(); onImplement(entry.cca_id); }}
                    disabled={refreshing === entry.cca_id}
                    className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold bg-green-600/20 hover:bg-green-600/35 text-ok border border-ok/25 disabled:opacity-50"
                  >
                    {refreshing === entry.cca_id ? <Loader2 size={12} className="animate-spin" /> : <Zap size={12} />}
                    Implement
                  </button>
                )}
                <span className="text-xs text-ink font-mono">{entry.cca_id}</span>
              </div>

              {actionError?.id === entry.cca_id && (
                <p className="text-xs text-danger">{actionError.message}</p>
              )}
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </motion.div>
  );
}

// ── Submit form ───────────────────────────────────────────────────────────────

function SubmitForm({ onSubmitted }: { onSubmitted: () => void }) {
  const [open, setOpen] = useState(false);
  const [title, setTitle] = useState('');
  const [desc, setDesc] = useState('');
  const [type, setType] = useState('config_minor');
  // W509 — what the method gate checks. Kept as free text and split on submit rather than a tag widget: the
  // gate checks that something was SAID, and a widget that invents a default would satisfy it with nothing.
  const [rationale, setRationale] = useState('');
  const [systems, setSystems] = useState('');
  const [loading, setLoading] = useState(false);
  const [msg, setMsg] = useState<string | null>(null);
  const [ledger, setLedger] = useState('');   // W1043 - the ledger's word, said apart from the outcome

  const submit = async () => {
    if (!title.trim() || !desc.trim()) return;
    setLoading(true); setMsg(null); setLedger('');
    try {
      const res = await axios.post('/api/v1/cca/submit', {
        title, description: desc, change_type: type, submitted_by: 'workstation-ui',
        // W509 — sent because the method gate CHECKS them. An empty affected_systems is sent as an empty
        // list rather than omitted, so the gate's verdict is about what the user actually supplied.
        rationale,
        affected_systems: systems.split(',').map(s => s.trim()).filter(Boolean),
      });
      // Auto-approval is signalled by the returned status (the backend sends no auto_approved key).
      // W505 (FU-157) — S1.11: "healthy organism" was this page's own words. The gate decides on the
      // MEASURED part of the composite and returns that figure with the share of the weight it covers; the
      // blended composite is 40% a defaulted 1.0 and 20% simulated ATP, which is why the backend stopped
      // deciding on it and why this page must stop describing it as health.
      // S1.18: a phrase in the DESCRIPTION can raise the tier above the one the form showed, so say so.
      const hg = res.data.health_gate ?? null;
      const measured = typeof hg?.measured_health === 'number'
        ? `${Math.round(hg.measured_health * 100)}% measured health over ${Math.round((hg.measured_weight ?? 0) * 100)}% of the composite's weight`
        : 'the health gate returned no measurement';
      const raised = res.data.impact_tier_raised_by
        ? ` — tier raised to ${res.data.impact_tier} (from ${res.data.impact_tier_raised_from}) because the description names "${res.data.impact_tier_raised_by}"`
        : '';
      // W509 — the METHOD gate's outcome travels with the result. Before this the page said only "awaiting
      // review" when the gate had withheld an automatic approval for a stated, checkable reason: the platform
      // knew more than it told, and the user could not tell what to supply.
      const withheld = res.data.auto_approval_withheld as string | undefined;
      // W576 (FU-353) — WHETHER THE DECISION REACHED THE LEDGER. `submit_change` has always returned
      // `ueg_logged` on an approval and this page rendered five other fields and not that one, so a
      // change whose ledger append FAILED looked identical to one that succeeded — on the page whose
      // whole purpose is to show that a change was recorded. false is the case that matters, so it
      // is said loudly; true is said quietly, because silence there is what hid the failure.
      const logged = (res.data as any).ueg_logged as boolean | undefined;
      //  W1043 - said apart from the outcome, as the warning it is when the append failed: it was folded into the
      //  outcome and read in the outcome's green
      setLedger(logged === false
        ? '⚠ NOT RECORDED IN THE GOVERNANCE LEDGER: the decision stands but its append to the UEG failed, so the audit trail does not carry it.'
        : logged === true
          ? 'Recorded in the governance ledger.'
          : '');
      //  W1043 - a LOW change the health gate did not approve says the gate's own reason; it was said only as
      //  waiting for review, though the route says why
      const healthHeld = res.data.status !== 'approved' && res.data.impact_tier === 'LOW' && hg && hg.verdict !== 'pass'
        ? String(hg.basis ?? hg.verdict) : '';
      setMsg((res.data.status === 'approved'
        ? `✓ Auto-approved: LOW tier, ${measured}, immune threat ${res.data.immune_threat_at_submit ?? 'unknown'}`
        : withheld
          ? `✓ Change submitted — the automatic approval was withheld by the delivery-method gate: ${withheld}. It may still be approved by review.`
          : healthHeld
            ? `✓ Change submitted — the health gate did not approve it automatically: ${healthHeld}.`
            : '✓ Change submitted — awaiting review') + raised);
      setTitle(''); setDesc(''); setType('config_minor'); setRationale(''); setSystems('');
      //  W1043 - the queue is read again at once, and the outcome stays until the person closes the form or submits
      //  again: it closed and cleared itself after a second and a half
      onSubmitted();
    } catch (e: any) {
      setMsg(`Error: ${axiosDetail(e, 'request failed')}`);
    } finally { setLoading(false); }
  };

  return (
    <div>
      <button
        onClick={() => setOpen(o => !o)}
        className="flex items-center gap-2 px-4 py-2 rounded-xl bg-blue-600/25 hover:bg-blue-600/40 text-info border border-info/25 font-semibold text-sm"
      >
        <Plus size={14} />
        Submit Change Request
      </button>

      <AnimatePresence>
        {open && (
          <motion.div
            initial={{ opacity: 0, height: 0 }} animate={{ opacity: 1, height: 'auto' }} exit={{ opacity: 0, height: 0 }}
            className="overflow-hidden"
          >
            <div className="mt-3 bg-white/5 border border-white/12 rounded-2xl p-5 space-y-4">
              <h3 className="text-sm font-bold text-ink">New Change Request</h3>

              <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                <div className="flex flex-col gap-1">
                  <label className="text-xs text-ink uppercase tracking-wider font-mono">Title</label>
                  <input
                    value={title} onChange={e => setTitle(e.target.value)}
                    placeholder="Brief change title"
                    className="bg-white/5 border border-white/15 rounded-lg px-3 py-2 text-sm text-ink placeholder-white/30 focus:outline-none focus:border-white/30"
                  />
                </div>
                <div className="flex flex-col gap-1">
                  <label className="text-xs text-ink uppercase tracking-wider font-mono">Change Type</label>
                  <select
                    value={type} onChange={e => setType(e.target.value)}
                    className="bg-white/5 border border-white/15 rounded-lg px-3 py-2 text-sm text-ink focus:outline-none focus:border-white/30"
                  >
                    {CHANGE_TYPES.map(ct => (
                      <option key={ct.value} value={ct.value} className="bg-surface">
                        {ct.label} ({ct.tier})
                      </option>
                    ))}
                  </select>
                </div>
              </div>

              <div className="flex flex-col gap-1">
                <label className="text-xs text-ink uppercase tracking-wider font-mono">Description</label>
                <textarea
                  value={desc} onChange={e => setDesc(e.target.value)}
                  placeholder="Describe the change and its expected impact..."
                  rows={3}
                  className="bg-white/5 border border-white/15 rounded-lg px-3 py-2 text-sm text-ink placeholder-white/30 focus:outline-none focus:border-white/30 resize-none"
                />
              </div>

              {/* W509 — the METHOD gate requires both of these to AUTO-approve anything. The form did not ask
                  for them, so every submission from this page failed two mechanically-checkable requirements
                  and the auto-approval path the help text below describes was unreachable. The labels state
                  the requirement rather than hiding it, because a field whose purpose is invisible gets
                  filled with filler. */}
              <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                <div className="flex flex-col gap-1">
                  <label className="text-xs text-ink uppercase tracking-wider font-mono">
                    Rationale <span className="text-warn normal-case">— what it is FOR (20+ chars, checked)</span>
                  </label>
                  <textarea
                    value={rationale} onChange={e => setRationale(e.target.value)}
                    data-testid="cca-rationale"
                    placeholder="Why this change is being made..."
                    rows={2}
                    className="bg-white/5 border border-white/15 rounded-lg px-3 py-2 text-sm text-ink placeholder-white/30 focus:outline-none focus:border-white/30 resize-none"
                  />
                </div>
                <div className="flex flex-col gap-1">
                  <label className="text-xs text-ink uppercase tracking-wider font-mono">
                    Affected systems <span className="text-warn normal-case">— comma separated, checked</span>
                  </label>
                  <input
                    value={systems} onChange={e => setSystems(e.target.value)}
                    data-testid="cca-systems"
                    placeholder="change_control, economy"
                    className="bg-white/5 border border-white/15 rounded-lg px-3 py-2 text-sm text-ink placeholder-white/30 focus:outline-none focus:border-white/30"
                  />
                </div>
              </div>

              {/* Tier indicator */}
              <div className="flex items-center gap-2 text-xs text-ink">
                <Shield size={12} />
                <span>Tier: <span className={`font-semibold ${TIER_COLORS[CHANGE_TYPES.find(c=>c.value===type)?.tier as Tier ?? 'LOW'].split(' ')[0]}`}>
                  {CHANGE_TYPES.find(c => c.value === type)?.tier}
                </span></span>
                {/* W505 (FU-157, S1.18) — this is the TYPE's tier. A description naming something
                    constitutional or organism-wide raises it to CRITICAL on submit, which made the page
                    appear to contradict itself. */}
                {/* W509 — this sentence listed TWO conditions for an automatic approval and there are now
                    three: W508 added the delivery-method gate, which withholds the automatic approval while a
                    mechanically-checkable requirement is unmet. Leaving the old wording would have been an
                    over-claim on the surface about the platform's own gate. */}
                <span>— this is the type's tier; naming something constitutional or organism-wide in the
                  description raises it to CRITICAL. No change is approved automatically: a person decides
                  each one (W3000). A LOW change carries the rule's recommendation to approve when the measured
                  part of the organism composite is ≥ 60%, immune threat is NOMINAL or ELEVATED, <span className="text-warn">and
                  the delivery-method gate finds no checkable requirement unmet</span> — which is why the
                  rationale and affected systems above are asked for</span>
              </div>

              {msg && (
                <p className={`text-sm ${msg.startsWith('Error') ? 'text-danger' : 'text-ok'}`}>{msg}</p>
              )}
              {ledger && (
                <p role={ledger.startsWith('⚠') ? 'alert' : undefined} data-testid="cca-ledger"
                  className={`text-sm ${ledger.startsWith('⚠') ? 'text-warn font-bold' : 'text-ink'}`}>{ledger}</p>
              )}

              <div className="flex gap-2">
                <button
                  onClick={submit}
                  disabled={loading || !title.trim() || !desc.trim()}
                  className="flex items-center gap-2 px-4 py-2 rounded-xl bg-blue-600/30 hover:bg-blue-600/50 text-info border border-info/25 font-semibold text-sm disabled:opacity-50"
                >
                  {loading ? <Loader2 size={14} className="animate-spin" /> : <Plus size={14} />}
                  Submit
                </button>
                <button onClick={() => { setOpen(false); setMsg(null); setLedger(''); }} className="px-4 py-2 rounded-xl text-sm text-ink hover:text-ink hover:bg-white/5">
                  Cancel
                </button>
              </div>
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}

// ── Main component ────────────────────────────────────────────────────────────

type FilterTab = 'all' | 'pending' | 'awaiting' | 'approved' | 'rejected' | 'implemented';

export const ChangeControlAgency: React.FC = () => {
  const [entries, setEntries] = useState<CCARow[]>([]);
  const [filter, setFilter] = useState<FilterTab>('all');
  const [stats, setStats] = useState<CCAStats>({ total: 0, pending: 0, awaiting: 0, approved: 0, rejected: 0, implemented: 0,
    implementedApplied: 0, implementedRecordedOnly: 0, implementedEffectNotRecorded: 0 });
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [actionId, setActionId] = useState<string | null>(null);
  const [actionError, setActionError] = useState<{ id: string; message: string } | null>(null);

  const load = useCallback(async () => {
    try {
      // NOTE: no trailing slash — the SPA catch-all route intercepts '/api/v1/cca/' before
      // FastAPI's slash-redirect can fire, returning 404. (Discovered by the cluster-1 probe.)
      const allRes = await axios.get('/api/v1/cca');
      const all: CCARow[] = allRes.data.changes ?? [];
      setEntries(all);
      setLoadError(null);
      const pending = all.filter(e => isPending(e.status)).length;
      // W464 — an approval waiting for Board ratification is not counted as approved
      const awaiting = all.filter(e => e.status === 'approved' && e.awaiting_board_ratification).length;
      const approved = all.filter(e => e.status === 'approved' && !e.awaiting_board_ratification).length;
      const rejected = all.filter(e => e.status === 'rejected').length;
      const implemented = all.filter(e => e.status === 'implemented').length;
      const implementedApplied = all.filter(e => e.status === 'implemented' && (e as CCADetail).implementation_effect === 'applied').length;
      const implementedRecordedOnly = all.filter(e => e.status === 'implemented' && (e as CCADetail).implementation_effect === 'recorded_only').length;
      setStats({ total: all.length, pending, awaiting, approved, rejected, implemented,
        implementedApplied, implementedRecordedOnly,
        implementedEffectNotRecorded: implemented - implementedApplied - implementedRecordedOnly });
    } catch (e) {
      //  W1028 - a refused read is said by its reason: this said every failure as an unreachable server
      setLoadError(`The change queue could not be read: ${errorMessage(e)}`);
    } finally { setLoading(false); }
  }, []);

  useEffect(() => { load(); }, [load]);

  // W459 — a 403 is the governance gate answering, not an unreachable backend
  const actionMessage = (e: any): string => {
    const status = e?.response?.status;
    const detail = axiosDetail(e, '');   // W1011 - text, whatever shape the reason came in
    if (status === 403) return detail || 'Refused — an admin decision is required for this action.';
    if (status === 401) return 'Sign in required — this action records an identity.';
    if (status === 409) return detail || 'The record changed while this action was running — reload and retry.';
    if (status === 503) return detail || 'The change record is busy — retry in a moment.';
    return detail || errorMessage(e);   // W1042 - by what it was: the fallback guessed at a backend that was down
  };

  const runAction = async (id: string, act: () => Promise<unknown>) => {
    setActionId(id); setActionError(null);
    try {
      await act();
      await load();
    } catch (e: any) {
      // Surface the real reason — the 409s here (twin pre-validation) are meaningful governance messages.
      setActionError({ id, message: actionMessage(e) });
    } finally { setActionId(null); }
  };

  const triggerReview = (id: string) =>
    // ReviewDecision body is required by the endpoint; no override = "request a review" (a model
    // marker, else the organism-health rule — CRITICAL is always held for an explicit admin decision).
    // W464: never offered for an economy hold (CRITICAL — the Owner decides it in the Sanctum)
    runAction(id, () => axios.post(`/api/v1/cca/${id}/review`, { reviewer_notes: 'Requested via the Change Control Agency UI' }));

  const triggerImplement = (id: string) =>
    runAction(id, () => axios.post(`/api/v1/cca/${id}/implement`));

  const filtered = filter === 'all'
    ? entries
    : filter === 'pending'
      ? entries.filter(e => isPending(e.status))
      : filter === 'awaiting'
        ? entries.filter(e => e.status === 'approved' && e.awaiting_board_ratification)
        : filter === 'approved'
          ? entries.filter(e => e.status === 'approved' && !e.awaiting_board_ratification)
          : entries.filter(e => e.status === filter);

  const FILTER_TABS: { id: FilterTab; label: string; count: number; color: string }[] = [
    { id: 'all',         label: 'All',         count: stats.total,       color: 'text-ink'   },
    { id: 'pending',     label: 'Pending',      count: stats.pending,     color: 'text-warn' },
    { id: 'awaiting',    label: 'Awaiting Board', count: stats.awaiting,  color: 'text-orange-300' },
    { id: 'approved',    label: 'Approved',     count: stats.approved,    color: 'text-ok'  },
    { id: 'rejected',    label: 'Rejected',     count: stats.rejected,    color: 'text-danger'    },
    { id: 'implemented', label: 'Implemented',  count: stats.implemented, color: 'text-info'   },
  ];

  return (
    <div className="p-6 space-y-6 max-w-4xl mx-auto">
      <div>
        <h1 className="text-2xl font-black text-ink tracking-tight flex items-center gap-3">
          <GitBranch size={22} className="text-purple-400" />
          Change Control Agency
        </h1>
        <p className="text-sm text-ink mt-1">Governance gateway — changes submitted here (organism configuration, code changes, economy holds, evolution proposals) are tier-gated, recorded and audit-trailed, and each record says what decided it. The heartbeat's autonomy levers are NOT governed here: they are set directly on the Heartbeat page and leave no Change Control record; each change to one is written to the audit log instead. A review decides MEDIUM and HIGH changes (a HIGH change a review approves waits for Board ratification); CRITICAL changes — every material economy action among them — are decided only by the Owner&rsquo;s explicit decision. Decisions made since W464 are also written to the constitutional ledger (each decision&rsquo;s response says whether its entry landed); earlier decisions are in this store only.</p>
      </div>

      {/* G88 (FU-2942, FU-2941) - the Owner's one act for the day's held defences; a lever's rollback */}
      <ImmuneDayList />
      <RegulatoryFields />
      <LeverRollback />
      <PutRightRequest onFiled={load} />

      {/* Stats row */}
      <div className="grid grid-cols-2 md:grid-cols-5 gap-3">
        {[
          { label: 'Pending', value: stats.pending, color: 'text-warn' },
          { label: 'Awaiting Board', value: stats.awaiting, color: 'text-orange-300' },
          { label: 'Approved', value: stats.approved, color: 'text-ok' },
          { label: 'Rejected', value: stats.rejected, color: 'text-danger' },
          { label: 'Implemented', value: stats.implemented, color: 'text-info',
            sub: `${stats.implementedApplied} applied · ${stats.implementedRecordedOnly} recorded only — nothing applied`
              + (stats.implementedEffectNotRecorded ? ` · ${stats.implementedEffectNotRecorded} effect not recorded` : '') },
        ].map(s => (
          <div key={s.label} className="bg-white/5 border border-subtle rounded-xl p-4 text-center">
            <p className={`text-2xl font-black ${s.color}`}>{s.value}</p>
            <p className="text-xs text-ink mt-1">{s.label}</p>
            {s.sub && <p className="text-xs text-ink mt-1" data-testid="cca-implemented-effect">{s.sub}</p>}
          </div>
        ))}
      </div>

      {/* Tier legend */}
      <div className="flex flex-wrap gap-2 text-xs">
        {CHANGE_TYPES.map(ct => (
          <span key={ct.value} className={`px-2 py-1 rounded border font-mono ${TIER_COLORS[ct.tier as Tier]}`}>
            {ct.tier} — {ct.label}
          </span>
        ))}
      </div>

      {/* Submit + Refresh */}
      <div className="flex items-center gap-3">
        <SubmitForm onSubmitted={load} />
        <button onClick={load} className="flex items-center gap-1.5 px-3 py-2 rounded-xl text-xs font-semibold text-ink hover:text-ink hover:bg-white/5 border border-white/8">
          <RefreshCw size={12} />
          Refresh
        </button>
      </div>

      {/* Filter tabs */}
      <div className="flex flex-wrap gap-2">
        {FILTER_TABS.map(ft => (
          <button
            key={ft.id}
            onClick={() => setFilter(ft.id)}
            className={`px-3 py-1.5 rounded-lg text-sm font-semibold border transition-all ${
              filter === ft.id
                ? 'bg-white/10 border-white/20 text-ink'
                : 'bg-white/3 border-white/8 text-ink hover:text-ink'
            }`}
          >
            {ft.label}
            <span className={`ml-1.5 ${ft.color}`}>{ft.count}</span>
          </button>
        ))}
      </div>

      {/* Entry list */}
      {loading ? (
        <div className="flex items-center justify-center py-20 text-ink">
          <Loader2 size={20} className="animate-spin mr-2" />
          Loading change queue...
        </div>
      ) : loadError ? (
        <div className="text-center py-16">
          <p className="text-sm text-danger">{loadError}</p>
        </div>
      ) : filtered.length === 0 ? (
        <div className="text-center py-16 text-ink">
          <GitBranch size={36} className="mx-auto mb-3 opacity-30" />
          <p className="text-sm">
            {filter === 'all' ? 'No change requests yet. Submit one above.' : `No ${filter} changes.`}
          </p>
        </div>
      ) : (
        <div className="space-y-3">
          <AnimatePresence>
            {filtered.map(entry => (
              <CCACard
                key={entry.cca_id}
                entry={entry}
                onReview={triggerReview}
                onImplement={triggerImplement}
                refreshing={actionId}
                actionError={actionError}
              />
            ))}
          </AnimatePresence>
        </div>
      )}
    </div>
  );
};

export default ChangeControlAgency;
