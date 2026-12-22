/**
 * W442 — the economy ops that existed server-side with no surface.
 *
 *   • VenturePortfolioPanel — GET /ventures/portfolio + POST /ventures/return. The §6 spec promises
 *     "returns recycle into the waterfall", but only pytest could press that button: the product
 *     showed a top-3 invested-only view with no return figures, so a pending 500-WST return was
 *     indistinguishable from nothing. Returns are CALLER-ASSERTED (nothing measures them) — the
 *     backend bounds them at 10× invested and this panel says so rather than implying measurement.
 *   • TransferPanel — POST /transfer between the Owner's own entities. The primitive was fully
 *     governed (tenant-scoped, validate-first, materiality-held, gaas-gated, UEG-logged) but fired
 *     only inside contract settlement. The held branch renders as the SAME amber Change-Control
 *     card the cycle uses — a held transfer is the flow the Owner must see, never a silent no-op.
 *
 * All figures are virtual/simulated WST — no real money moves.
 */
import React, { useEffect, useState } from 'react';
import { Card, Button } from '@workstation/ui';
import { Sprout, Loader2, AlertCircle, ShieldCheck, ArrowRightLeft, Recycle } from 'lucide-react';
import { fundingLabel, bodyOrNull, bodyDetail, apiJson, axiosDetail, errorMessage } from '../../lib/api';
import { ReadFailures, useReadFailures } from '../../components/ReadFailures';   // W1000

// ── §6 Venture Portfolio ──────────────────────────────────────────────────────

interface Holding {
  id: string; name: string; domain?: string; invested_wst: number;
  returned_wst?: number; rounds?: number; last_score?: number; last_return_at?: string;
}

export const VenturePortfolioPanel: React.FC<{ vsbId: string }> = ({ vsbId }) => {
  const [pf, setPf] = useState<any>(null);
  //  W1000 - each read says its own failure, by what it was reading and with the server's reason (a refusal was said
  //  as "HTTP 404" alone, and a refused candidates list was hidden as if there were none)
  const { failures: readFailures, note: noteRead, clear: clearRead } = useReadFailures();
  const [retAmt, setRetAmt] = useState<Record<string, number>>({});
  const [busy, setBusy] = useState('');
  const [msg, setMsg] = useState('');
  const [err, setErr] = useState('');

  // §6's visible loop start: what the next cycle's user_projects allocation selects from
  const [cands, setCands] = useState<any>(null);
  const load = () => {
    // W442 refuter catch: `.then(r => r.json()).then(setPf)` with no r.ok check rendered a
    // tenant-scoped 404 as the "no holdings" empty state — the documented HTTP-status-blindness
    // class apiJson exists to kill.
    apiJson(`/api/v1/economy/ventures/portfolio?vsb_id=${encodeURIComponent(vsbId)}`)
      .then(d => { setPf(d); clearRead('the venture portfolio'); })
      .catch(noteRead('the venture portfolio'));
    apiJson(`/api/v1/economy/ventures/candidates?vsb_id=${encodeURIComponent(vsbId)}&top=5`)
      .then(d => { setCands(d); clearRead('the investment candidates'); })
      .catch(e => { setCands(null); noteRead('the investment candidates')(e); });
  };
  useEffect(() => { load(); }, [vsbId]);

  const recordReturn = async (holdingId: string) => {
    const amount = Number(retAmt[holdingId] || 0);
    setBusy(holdingId); setMsg(''); setErr('');
    try {
      const r = await fetch('/api/v1/economy/ventures/return', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ vsb_id: vsbId, holding_id: holdingId, amount }),
      });
      //  W982 - the status before the body (W927's rule): a refusal that is not JSON says its status
      const d = r.ok ? await r.json() : await bodyOrNull(r);
      if (!r.ok) { setErr(bodyDetail(d, `HTTP ${r.status}`)); setBusy(''); return; }   // W1013 - a field check by its field
      setMsg(`${d.returned_wst.toLocaleString()} WST recorded on ${holdingId} — ${d.recycles}. (${d.amount_source})`);
      setRetAmt({ ...retAmt, [holdingId]: 0 });
      load();
    } catch (e: any) { setErr(errorMessage(e)); }
    setBusy('');
  };

  const holdings: Holding[] = pf?.holdings ?? [];
  return (
    <Card className="p-6">
      <div className="flex items-center justify-between gap-3 flex-wrap mb-1">
        <h3 className="text-xs font-semibold text-ink-muted flex items-center gap-2">
          <Sprout size={14} /> Venture Portfolio (§6) · returns recycle
        </h3>
        {/* W506 (P2.7(7)) — the label is ON the figure. "invested … WST" reads as capital deployed to the
            named investees below, and no investee is ever credited: the position is the investor's own
            record and nothing queues intake for the entity it names. The wording comes from the server's
            funding_basis so this cannot drift from the API. */}
        {pf && <span className="text-xs font-black uppercase px-2 py-0.5 rounded bg-surface-raised text-ink-muted"
                     title={fundingLabel(pf.funding_state, pf.funding_basis).full}>
          invested {(pf.invested_total ?? 0).toLocaleString()} WST
          <span className="text-warn" data-testid="portfolio-funding-label"> ({fundingLabel(pf.funding_state, pf.funding_basis).short})</span>
          {' · '}pending returns {(pf.pending_returns_wst ?? 0).toLocaleString()} WST
        </span>}
      </div>
      <p className="text-xs text-ink-muted font-bold mb-4">
        {/* W502 (FU-163) — this promised "the next metabolic cycle" while autonomous cycles are OFF by
            default, which the entity's own living statement says. A queue is a queue until a cycle runs. */}
        Every holding with its invested capital AND its returns — the recycle half of the §6 loop. A recorded
        return QUEUES as pending intake and enters the §4 waterfall only when a metabolic cycle runs — which
        is not automatic unless Self-run is on and the heartbeat is beating (the Heartbeat page), so until
        then it waits.
        <span className="text-warn"> Returns are caller-asserted (nothing measures them) — cumulative returns bounded at 10× invested. Virtual WST.</span>
      </p>
      <ReadFailures failures={readFailures} />
      {/* W1000 - none is said only of a portfolio that was read: while the read is under way, or when it failed,
          there is no portfolio to say none of */}
      {pf && !readFailures['the venture portfolio'] && holdings.length === 0 && (
        <p className="text-xs text-ink-muted italic">{pf?.note || 'No venture investments yet (virtual) — positions accrue from each cycle’s user_projects allocation.'}</p>
      )}
      <div className="space-y-2">
        {holdings.map(h => (
          <div key={h.id} className="p-3 rounded-xl bg-overlay border border-subtle">
            <div className="flex items-center justify-between gap-3 flex-wrap">
              <div className="min-w-0">
                <p className="text-sm font-black text-ink truncate">{h.name || h.id}</p>
                <p className="text-xs font-mono text-ink-muted">
                  invested {h.invested_wst.toLocaleString()} WST · returned {(h.returned_wst ?? 0).toLocaleString()} WST
                  · {h.rounds ?? 0} rounds{h.last_return_at ? ` · last return ${h.last_return_at.slice(0, 10)}` : ''}
                </p>
              </div>
              <div className="flex items-center gap-2 shrink-0">
                <input type="number" min={0} value={retAmt[h.id] ?? ''} placeholder="WST"
                  onChange={e => setRetAmt({ ...retAmt, [h.id]: Number(e.target.value) })}
                  aria-label={`return amount for ${h.id}`}
                  className="w-24 bg-surface border border-subtle rounded-lg p-2 text-xs text-ink focus:outline-none focus:border-highlight/50" />
                <Button onClick={() => recordReturn(h.id)} disabled={!!busy || !(retAmt[h.id] > 0)}
                  className="flex items-center gap-1.5 bg-highlight text-accent-ink text-xs">
                  {busy === h.id ? <Loader2 size={12} className="animate-spin" /> : <Recycle size={12} />}
                  Record return
                </Button>
              </div>
            </div>
          </div>
        ))}
      </div>
      {msg && <p className="text-ok text-xs font-bold mt-2 flex items-center gap-1.5"><ShieldCheck size={12} /> {msg}</p>}
      {err && <p className="text-danger text-xs font-bold mt-2 flex items-center gap-1.5"><AlertCircle size={12} /> {err}</p>}
      {/* W442 — the §6 loop's visible START: the ranked candidates the next cycle's
          user_projects allocation selects from (read-only; the cycle invests, not this panel). */}
      {cands && (cands.candidates?.length ?? 0) > 0 && (
        <div className="mt-4 pt-3 border-t border-subtle">
          <p className="text-xs font-semibold text-ink-muted mb-2">
            Investment candidates — by eligibility score; the next cycle's user-projects allocation draws on these
            {/* W1751 (FU-2040) - with sign-in on, why the demo set stands in, in the route's words */}
            {cands.using_demo_candidates && <span data-testid="economy-demo-set" className="text-warn">{cands.demo_set_basis
              ? ` · DEMO SET (${cands.demo_set_basis})` : ' · DEMO SET (platform has no real candidates yet)'}</span>}
          </p>
          <div className="space-y-1">
            {cands.candidates.map((c: any) => (
              <div key={c.id} className="flex items-center justify-between gap-2 p-2 rounded-lg bg-overlay border border-subtle text-xs">
                <span className="text-ink-secondary font-bold truncate">{c.name || c.id}<span className="text-ink-muted font-mono"> · {c.domain || '—'}</span></span>
                {/* W489 (sweep S2.12, C3) — "score" read as a measurement of the venture. It is a
                    weighted sum of policy constants, so equal buckets tie exactly and the allocation
                    splits evenly between them; the row now says so where the tie exists. */}
                <span className="font-mono text-ink-muted shrink-0" title={c.score_basis || 'policy constants'}>
                  policy score {c.score}{c.tied_with > 0 ? ` · tied with ${c.tied_with}` : ''}
                </span>
              </div>
            ))}
          </div>
          <p className="text-xs text-ink-muted mt-1.5">{cands.disclaimer}</p>
        </div>
      )}
    </Card>
  );
};

// ── Federation transfer (Owner-initiated, between the Owner's own entities) ───

export const TransferPanel: React.FC<{ fromVsb: string; entities: { vsb_id: string; name?: string }[]; onDone?: () => void;
                                        onBusyChange?: (busy: boolean) => void }> =
  ({ fromVsb, entities, onDone, onBusyChange }) => {
  const [to, setTo] = useState('');
  const [amount, setAmount] = useState(0);
  const [memo, setMemo] = useState('');
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<any>(null);
  const [held, setHeld] = useState<any>(null);
  const [err, setErr] = useState('');
  // W466 (FU-023) — a transfer the server says DEBITED the sender without crediting the receiver: its id, and the
  // completion's own answer
  const [stranded, setStranded] = useState<string | null>(null);
  // G62 (FU-2429) - a transfer the constitutional gate could not judge is refused (W3201: a 503, nothing debited by
  // this attempt); the refusal is said as the gate's, in the route's own sentence, never as a generic failure
  const [gateRefused, setGateRefused] = useState(false);
  const [completing, setCompleting] = useState(false);
  const [completeMsg, setCompleteMsg] = useState('');
  const [completeErr, setCompleteErr] = useState('');
  // W466 (refutation) — the server's list of this sender's open legs, so a stranded transfer is still offered for
  // completion after an entity switch or a reload (the id from the failed answer alone lived only in this component)
  const [openLegs, setOpenLegs] = useState<{ transfer_id: string; to_vsb: string; amount_wst: number; receiver_unknown?: boolean }[]>([]);
  const [openErr, setOpenErr] = useState('');
  // W466 (third refutation) — "could not check" is unknown, never "nothing stranded": a fresh mount knows no legs, so
  // Transfer stays locked until a check has actually read the ledger
  const [openChecked, setOpenChecked] = useState(false);
  //  W1000 - a check that could not be made says why: the server's status and reason, or that it was not reached
  const CHECK = 'Could not check for debited transfers awaiting completion';
  const loadOpen = () =>
    fetch(`/api/v1/economy/transfers/open?from_vsb=${encodeURIComponent(fromVsb)}`)
      .then(async r => {
        const d = await bodyOrNull(r);
        if (!r.ok || !d || !Array.isArray(d.open)) {
          setOpenChecked(false);
          setOpenErr(!r.ok ? `${CHECK} — Failed (HTTP ${r.status}): ${axiosDetail({ response: { data: d } }, 'no reason given')}`
            : `${CHECK} — the answer held no list of them.`);
          return;
        }
        // an answer that could not read the ledger lists nothing it could not see: keep what is already known
        if (d.ledger_unreadable) { setOpenChecked(false); setOpenErr('The ledger could not be read to check for debited transfers awaiting completion.'); return; }
        setOpenErr(d.receiver_queue_unreadable ? 'The receivers\' queues could not be read — a listed transfer may already have reached its receiver; completing it credits nothing twice.' : '');
        setOpenLegs(d.open);
        setOpenChecked(true);
      }).catch(e => { setOpenChecked(false); setOpenErr(`${CHECK} — ${errorMessage(e)}`); });
  useEffect(() => { loadOpen(); }, [fromVsb]);
  // W820 (FU-826) - where this entity's recorded credits came from. A credit from a scope that is not a registered
  // living entity is FLAGGED, not reversed (Owner ruling 2026-10-10); nothing here moves or reverses anything
  const [intake, setIntake] = useState<{ basis?: string; credits?: { id?: string | null; sender?: string | null;
    amount_wst?: number | null; flag?: string | null }[] } | null>(null);
  //  W1000 - a refused read of where the credits came from is said, with the server's reason: it was hidden, so an
  //  unread record looked like one with nothing to flag
  const [intakeErr, setIntakeErr] = useState('');
  useEffect(() => {
    let alive = true;
    setIntakeErr('');
    apiJson(`/api/v1/economy/transfers/intake-sources?vsb_id=${encodeURIComponent(fromVsb)}`)
      .then(d => { if (alive) setIntake(d); })
      .catch(e => { if (alive) { setIntake(null); setIntakeErr(errorMessage(e)); } });
    return () => { alive = false; };
  }, [fromVsb]);
  const strandedIds = Array.from(new Set([...(stranded ? [stranded] : []), ...openLegs.map(l => l.transfer_id)]));

  const targets = entities.filter(e => e.vsb_id !== fromVsb);

  const doTransfer = async () => {
    // W465 — the page is told while a transfer runs, so the entity picker stays locked and this panel (keyed by the
    // sending entity) is never replaced before the answer — a transfer id, a hold, or "do NOT re-run" — is shown
    setBusy(true); onBusyChange?.(true); setErr(''); setResult(null); setHeld(null); setGateRefused(false);
    setStranded(null); setCompleteMsg(''); setCompleteErr('');
    try {
      const r = await fetch('/api/v1/economy/transfer', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ from_vsb: fromVsb, to_vsb: to, amount, memo }),
      });
      // W466 — a failure can answer with no JSON at all (a bare 500 read as a parse error before): never guess it
      // posted nothing
      const d = await bodyOrNull(r);
      if (!r.ok) {
        setErr(bodyDetail(d,   // W1013 - a field check by its field; "no details" only when there were none
          `The transfer failed (HTTP ${r.status}) and returned no details — it may have debited ${fromVsb}. Check its ledger before sending it again.`));
        const debited = r.headers.get('X-Transfer-Debited');
        const tid = r.headers.get('X-Transfer-Id');
        setGateRefused(r.status === 503 && r.headers.get('X-Transfer-Refused-By') === 'gate');
        // Complete is offered only for a debit whose receiver credit is missing (or unknown), never for one that posted
        setStranded(debited === 'true' && tid && r.headers.get('X-Transfer-Receiver') !== 'credited' ? tid : null);
        return;
      }
      if (!d) { setErr('The transfer answered without a body — check the sender\'s ledger before sending it again.'); return; }
      if (d.transfer == null) { setHeld(d.governance ?? { note: 'The transfer returned no result.' }); return; }
      setResult({ ...d.transfer, governance: d.governance });
      setAmount(0); setMemo('');
      onDone?.();
    } catch (e: any) { setErr(errorMessage(e)); }
    finally { setBusy(false); onBusyChange?.(false); loadOpen(); }
  };

  const completeStranded = async (tid: string) => {
    setCompleting(true); onBusyChange?.(true); setCompleteMsg(''); setCompleteErr('');
    try {
      const r = await fetch(`/api/v1/economy/transfers/${encodeURIComponent(tid)}/complete`, {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ from_vsb: fromVsb }),
      });
      const d = await bodyOrNull(r);
      if (!r.ok) {
        setCompleteErr(bodyDetail(d, `The completion failed (HTTP ${r.status}) — nothing was debited; try again.`));   // W1013 - a field check by its field
        return;
      }
      setCompleteMsg(`${d?.status === 'completed' ? 'Completed' : 'Already credited'} · ${tid} — ${d?.note ?? ''}`);
      if (stranded === tid) { setStranded(null); setErr(''); }
      setOpenLegs(legs => legs.filter(l => l.transfer_id !== tid));
      onDone?.();
    } catch (e: any) { setCompleteErr(errorMessage(e)); }
    finally { setCompleting(false); onBusyChange?.(false); loadOpen(); }
  };

  return (
    <Card className="p-6">
      <h3 className="text-xs font-semibold text-ink-muted flex items-center gap-2 mb-1">
        <ArrowRightLeft size={14} /> Transfer WST between your entities (federation)
      </h3>
      <p className="text-xs text-ink-muted font-bold mb-4">
        {/* W502 (FU-163) — same promise, same correction. The transfer's own answer now carries the
            computed sentence, and a completed transfer shows that instead of this general one. */}
        The sender pays from its reserve fund (double-entry, refused on insufficient virtual funds); the
        receiver's intake QUEUES and enters its §4 waterfall when a metabolic cycle runs — automatic only
        while Self-run is on and the heartbeat beats. Material transfers are HELD for
        Change Control. <span className="text-warn">Virtual WST only — no real funds.</span>
      </p>
      {targets.length === 0 ? (
        <p className="text-xs text-ink-muted italic">No other living entities to transfer to — establish a second entity first (the receiver must be a registered living VSB).</p>
      ) : (
        <div className="flex items-end gap-3 flex-wrap">
          <div>
            <label className="text-xs font-black uppercase tracking-[0.25em] text-ink-muted mb-2 block">From</label>
            <span className="inline-block bg-overlay border border-subtle rounded-xl px-3 py-2.5 text-xs font-mono text-ink-muted">{fromVsb}</span>
          </div>
          <div>
            <label className="text-xs font-black uppercase tracking-[0.25em] text-ink-muted mb-2 block">To</label>
            <select value={to} onChange={e => setTo(e.target.value)} aria-label="transfer receiver"
              className="text-xs bg-surface border border-subtle rounded-xl px-3 py-2.5 text-ink focus:outline-none focus:border-highlight/50">
              <option value="">select receiver…</option>
              {targets.map(t => <option key={t.vsb_id} value={t.vsb_id}>{t.name || t.vsb_id}</option>)}
            </select>
          </div>
          <div>
            <label className="text-xs font-black uppercase tracking-[0.25em] text-ink-muted mb-2 block">Amount (WST)</label>
            <input type="number" min={0} value={amount || ''} onChange={e => setAmount(Number(e.target.value))}
              aria-label="transfer amount"
              className="w-28 bg-surface border border-subtle rounded-xl p-2.5 text-xs text-ink focus:outline-none focus:border-highlight/50" />
          </div>
          <div className="flex-1 min-w-[140px]">
            <label className="text-xs font-black uppercase tracking-[0.25em] text-ink-muted mb-2 block">Memo</label>
            <input value={memo} onChange={e => setMemo(e.target.value)} aria-label="transfer memo"
              className="w-full bg-surface border border-subtle rounded-xl p-2.5 text-xs text-ink focus:outline-none focus:border-highlight/50" />
          </div>
          <Button onClick={doTransfer} disabled={busy || completing || !openChecked || strandedIds.length > 0 || !to || amount <= 0}
            title={strandedIds.length > 0 ? 'Complete the debited transfer first — sending it again would debit the sender again.'
              : !openChecked ? 'Checking for debited transfers awaiting completion — a transfer is offered once that check has read the ledger.' : undefined}
            className="flex items-center gap-2 bg-highlight text-accent-ink text-xs">
            {busy ? <Loader2 size={14} className="animate-spin" /> : <ArrowRightLeft size={14} />}
            Transfer
          </Button>
        </div>
      )}
      {held && (
        <div className={`mt-4 p-4 rounded-2xl border ${['blocked', 'halted'].includes(held.status) ? 'border-vital/40 bg-vital/5' : 'border-amber-500/40 bg-amber-500/5'}`}>
          {/* W442 refuter catch: a constitutional-gate BLOCK rendered as "Held for Change Control —
              Owner approval required" — both claims false (no CCA request exists; approval won't
              release it). The three verdicts are distinct and say distinct things. */}
          <p className={`text-xs font-semibold flex items-center gap-2 ${['blocked', 'halted'].includes(held.status) ? 'text-danger' : 'text-warn'}`}>
            <ShieldCheck size={13} /> {['blocked', 'halted'].includes(held.status)
              ? `Blocked by the constitutional gate (${held.status}) — nothing ran, nothing posted`
              : held.status === 'rejected_by_change_control' ? 'Rejected by Change Control'
              // W464 (refutation) — no decision is pending in these two cases: never send the Owner to decide one
              : held.decided_concurrently ? 'Held — the change request was decided while this transfer ran; transfer again'
              : !held.cca_id ? 'Held — the governance check could not complete; no WST moved'
              : 'Held for Change Control — awaiting the Owner\'s decision'}
          </p>
          <p className="text-xs text-ink-muted mt-1.5 leading-relaxed">{held.note || (['blocked', 'halted'].includes(held.status)
            ? 'The gaas.v5 constitutional gate refused this transfer; no WST moved and no Change Control request exists.'
            : 'This transfer is material: no WST moves until the Owner approves it in the Sovereign Sanctum.')}</p>
          {held.cca_id && (held.decided_concurrently ? (
            <p className="text-xs font-mono text-ink-muted mt-1.5" data-testid="transfer-decided-concurrently">
              Change request: <span className="text-accent">{held.cca_id}</span> — decided while this transfer ran. Transfer again.
            </p>
          ) : held.status === 'rejected_by_change_control' ? (
            // W463 — a rejected record cannot be reviewed: the same transfer stays refused; a changed one is asked again
            <p className="text-xs font-mono text-ink-muted mt-1.5" data-testid="transfer-rejected">
              {/* W463 — a rejection is not always the Owner's: say what rejected it */}
              Change request: <span className="text-accent">{held.cca_id}</span> — rejected {held.rejected_by === 'admin_override' ? 'by an explicit decision'
                : held.rejected_by === 'model_decision_marker' ? "by the reviewing model's decision marker"
                : held.rejected_by === 'health_threshold_rule' ? 'by the organism-health threshold rule' : 'by Change Control'} for exactly this transfer. Sending the same
              transfer again is refused; a different amount is asked again as a fresh hold.
            </p>
          ) : held.follows_rejection ? (
            // W463 — a hold filed after a rejection says so. W464: every material hold is decided only by the Owner
            <p className="text-xs font-mono text-ink-muted mt-1.5" data-testid="transfer-follows-rejection">
              Change request: <span className="text-accent">{held.cca_id}</span> — it follows the rejection of {held.follows_rejection}.
              Only your explicit decision decides it: decide it in the{' '}
              <a href="/governance-hub" className="text-accent underline underline-offset-2">Governance hub's Sovereign Sanctum</a>, then transfer again.
            </p>
          ) : (
            // W464 (FU-014) — a material transfer is CRITICAL: a review never decides it, so the page no longer sends the
            // Owner to request one
            <p className="text-xs font-mono text-ink-muted mt-1.5" data-testid="transfer-held-sanctum">
              Change request: <span className="text-accent">{held.cca_id}</span> — a material transfer is decided only by your explicit
              decision: decide it in the{' '}
              <a href="/governance-hub" className="text-accent underline underline-offset-2">Governance hub's Sovereign Sanctum</a>, then transfer again.
            </p>
          ))}
        </div>
      )}
      {result && (
        <div className="mt-4 p-4 rounded-2xl border border-emerald-500/30 bg-emerald-500/5">
          <p className="text-xs font-semibold text-ok flex items-center gap-2">
            <ShieldCheck size={13} /> Transfer posted · {result.transfer_id}
          </p>
          <p className="text-xs text-ink-muted mt-1.5">
            {result.amount_wst.toLocaleString()} WST → {result.to_vsb} · sender reserve after: {result.sender_reserve_fund_after_wst.toLocaleString()} WST
          </p>
          <p className="text-xs text-ink-muted mt-1">{result.settlement}</p>
          {/* G62 (FU-2429) - W3201 retired 'ungated_bypass_logged' (a gate that cannot answer refuses, below) and
              'allowed_action_retried' (the retry runs inside the gate and answers the gate's own status) */}
          {result.governance?.retried_inside_gate && (
            <p className="text-xs font-black text-warn mt-1.5" data-testid="transfer-retried-inside-gate">the gate allowed the transfer and it raised part-way; it was retried once, inside the gate, and posted under the same transfer id — a loud UEG event was logged.</p>
          )}
          {result.governance?.status === 'gate_raised_after_execution' && (
            <p className="text-xs font-black text-warn mt-1.5">the transfer posted, then the governance gate raised while recording it — a loud UEG event was logged.</p>
          )}
          <p className="text-xs text-warn italic mt-1">{result.disclaimer}</p>
        </div>
      )}
      {err && gateRefused && (
        <div className="mt-3 p-3 rounded-2xl border border-vital/40 bg-vital/5" data-testid="transfer-gate-refused">
          <p className="text-xs font-semibold text-danger flex items-center gap-1.5"><ShieldCheck size={12} /> Refused by the constitutional gate</p>
          <p className="text-xs text-ink-muted mt-1.5 leading-relaxed">{err}</p>
        </div>
      )}
      {err && !gateRefused && <p className="text-danger text-xs font-bold mt-3 flex items-center gap-1.5"><AlertCircle size={12} /> {err}</p>}
      {strandedIds.map(tid => {
        const leg = openLegs.find(l => l.transfer_id === tid);
        return (
          <div key={tid} className="mt-3 p-3 rounded-2xl border border-amber-500/40 bg-amber-500/5" data-testid="transfer-stranded">
            <p className="text-xs text-warn font-bold leading-relaxed">
              Transfer <span className="font-mono">{tid}</span>{leg ? ` (${leg.amount_wst.toLocaleString()} WST → ${leg.to_vsb})` : ''} debited {fromVsb} but
              {leg?.receiver_unknown ? ' may not have reached' : ' has not reached'} the receiver. Do not send it again — complete it: the receiver is credited once and nothing is debited again.
            </p>
            <Button onClick={() => completeStranded(tid)} disabled={completing} data-testid="transfer-complete"
              className="mt-2 flex items-center gap-2 bg-highlight text-accent-ink text-xs">
              {completing ? <Loader2 size={14} className="animate-spin" /> : <ArrowRightLeft size={14} />}
              Complete transfer
            </Button>
          </div>
        );
      })}
      {openErr && (
        <p className="text-warn text-xs font-bold mt-3 flex items-center gap-2" data-testid="transfer-open-error">
          {openErr}
          {!openChecked && (
            <button type="button" onClick={loadOpen} data-testid="transfer-open-retry"
              className="underline underline-offset-2 text-warn hover:text-ink">Check again</button>
          )}
        </p>
      )}
      {completeMsg && <p className="text-ok text-xs font-bold mt-3" data-testid="transfer-complete-result">{completeMsg}</p>}
      {intakeErr && (
        <p className="text-warn text-xs font-bold mt-3" data-testid="transfer-intake-unread">
          Where this entity's recorded credits came from could not be read — {intakeErr}
        </p>
      )}
      {intake?.basis && (
        <div className="mt-4 space-y-1" data-testid="transfer-intake-sources">
          <p className="text-xs text-ink-muted">{intake.basis}</p>
          {(intake.credits ?? []).filter(c => c.flag).map((c, i) => (
            <p key={c.id ?? i} className="text-xs text-warn font-bold" data-testid="transfer-intake-flagged">
              {c.amount_wst ?? '?'} WST from {c.sender ?? 'an unnamed sender'}: {c.flag}
            </p>
          ))}
        </div>
      )}
      {completeErr && <p className="text-danger text-xs font-bold mt-3 flex items-center gap-1.5" data-testid="transfer-complete-error"><AlertCircle size={12} /> {completeErr}</p>}
    </Card>
  );
};
