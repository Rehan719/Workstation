/**
 * §15 — entity-to-entity service contracts (W394).
 *
 * The backend lifecycle has existed since W330 and had no UI at all, so none of it was reachable:
 *   POST /api/v1/economy/contracts              client offers work to a provider entity
 *   POST /api/v1/economy/contracts/{id}/accept  provider accepts   (provider only)
 *   POST /api/v1/economy/contracts/{id}/deliver provider delivers  (runs a REAL org cascade scoped
 *                                               to the provider, binding its QMS quality verdict)
 *   POST /api/v1/economy/contracts/{id}/settle  client pays        (gaas-gated double-entry transfer)
 *
 * Honesty rules this surface follows, because the backend is honest and the UI must not undo that:
 *   • A delivery's real quality verdict and the resource that served it are shown as returned. A weak
 *     delivery reads as weak — nothing here upgrades it.
 *   • Settlement can be HELD by governance. The backend then leaves the contract at "delivered" and
 *     says so; this shows the hold rather than implying payment succeeded.
 *   • W465 — only a contract that came back SETTLED is reported paid. An unpaid settlement says what it was
 *     (held for the Owner, rejected — retrying the same price is refused —, refused by the gate, a gate error),
 *     never "held" for all of them; a settle already in progress is shown as such.
 *   • Every action reports its real failure. A 409 ("contract is accepted, not offered") is a fact
 *     about state, not a glitch to swallow.
 *   • Money is virtual WST. No real-money rail is involved.
 */

import React, { useEffect, useState, useCallback } from 'react';
import { Card, Button, Badge } from '@workstation/ui';
import { Handshake, Loader2, AlertTriangle, ArrowRight } from 'lucide-react';
import { apiJson, errorMessage, qmsChip, complianceChip, type QmsQuality } from '../../lib/api';

interface Entity { vsb_id: string; name?: string }

interface Contract {
  id: string;
  client_vsb: string;
  provider_vsb: string;
  brief: string;
  price_wst: number;
  status: string;                       // offered | accepted | delivered | settled
  delivery?: { run_id?: string; quality?: unknown; served_by?: unknown;
               kpi_gate?: { applied?: boolean; basis?: string } } | null;   // W672 (ledger v16 R6.9)
  // W465 — outcome says what the last settle attempt was: paid | held | rejected | blocked | gate_error |
  // decided_concurrently | unknown (a contract settled before W465 carries only transfer_id)
  not_for_sale?: { held: boolean; said: string };       // G165 (FU-3441) - held, and why, in the server's words
  settlement?: { transfer_id?: string; held?: boolean; outcome?: string; rejected_by?: string; cca_id?: string;
                 governance?: { status?: string } | null } | null;
  settling?: { since?: string } | null;
  // W502 (FU-037) — a delivery claims before its cascade, so a second Deliver is refused immediately.
  // The claim reaches here the same way a settlement's does: since when, nothing more.
  delivering?: { since?: string } | null;
  // W502 (FU-034) — the provider may DECLINE and the client may CANCEL; what it was withdrawn from is
  // kept, so nothing about the work already done is erased.
  withdrawn?: { by?: string; from_status?: string; at?: string } | null;
  offered_at?: string;
  note?: string;
}

const UNPAID_OUTCOME: Record<string, string> = {
  held: 'held for the Owner',
  rejected: 'payment rejected',
  blocked: 'refused by the gate',
  gate_error: 'governance check failed',
  decided_concurrently: 'decided meanwhile — settle again',
  unknown: 'outcome unknown — settle again',
};

const NEXT_ACTION: Record<string, { verb: string; path: string; who: string }> = {
  offered:   { verb: 'Accept',  path: 'accept',  who: 'provider' },
  accepted:  { verb: 'Deliver', path: 'deliver', who: 'provider' },
  delivered: { verb: 'Settle',  path: 'settle',  who: 'client' },
};

// W502 (FU-034) — WITHDRAWING. Until W502 there was no decline and no cancel at all: a contract that
// could never be settled stayed on the books forever, and the routes answered 405. A settled contract
// is never withdrawn — the payment is recorded and that record stands.
const WITHDRAWALS: { verb: string; path: string; who: string }[] = [
  { verb: 'Decline', path: 'decline', who: 'provider' },
  { verb: 'Cancel',  path: 'cancel',  who: 'client' },
];
const WITHDRAWABLE = new Set(['offered', 'accepted', 'delivered']);

const STATUS_TONE: Record<string, string> = {
  declined:  'text-ink-muted',
  cancelled: 'text-ink-muted',
  offered:   'text-ink-muted',
  accepted:  'text-accent-2',
  delivered: 'text-accent',
  settled:   'text-ok',
};

/** Formats `served_by` whatever shape it arrives in.
 *
 * W394d — this was typed as a string and rendered raw, which crashed the WHOLE /economy route with
 * React error #31 ("Objects are not valid as a React child"). POST /native-ai/complete does return a
 * string, but a CASCADE returns a count map — the real delivery came back {"ollama": 7, "native": 15}.
 * Checking the actual response instead of assuming the shape would have caught it.
 */
function servedByText(s: unknown): string | null {
  if (s === null || s === undefined) return null;
  if (typeof s === 'string' || typeof s === 'number') return String(s);
  if (typeof s === 'object') {
    const pairs = Object.entries(s as Record<string, unknown>)
      .filter(([, v]) => typeof v === 'number' || typeof v === 'string');
    if (!pairs.length) return null;
    return pairs.map(([k, v]) => `${k} ${v}`).join(' · ');
  }
  return null;
}

/** Summarises the delivery's real QMS verdict.
 *
 * A first version fell back to JSON.stringify and printed the `bar` criteria list — 90 characters of
 * SHOUTING JSON that told the reader nothing. The verdict actually carries the useful signals:
 * whether the QMS gate passed, delivery coverage, the non-conformance rate, defects against gates
 * run, and whether a stub was detected. A weak delivery must read as weak, so a failed gate and open
 * defects are stated first and plainly.
 */
function qualityText(q: unknown): string | null {
  if (q === null || q === undefined) return null;
  if (typeof q === 'string' || typeof q === 'number') return String(q);
  if (typeof q !== 'object') return null;
  const o = q as Record<string, any>;

  const simple = o.verdict ?? o.overall ?? o.score ?? o.grade;
  if (simple !== undefined && typeof simple !== 'object') return String(simple);

  const parts: string[] = [];
  const chip = qmsChip(o as QmsQuality);
  if (chip) parts.push(chip.verdict === 'pass' ? 'QMS structure pass' : chip.verdict === 'fail' ? 'QMS structure FAIL' : 'QMS not assessable');
  if (typeof o.delivery_coverage === 'number') parts.push(`coverage ${Math.round(o.delivery_coverage * 100)}%`);
  const d = o.qms_defects as Record<string, any> | undefined;
  if (d && typeof d.defects_total === 'number' && typeof d.gates_run === 'number') {
    // W502 (FU-163) — a ZERO here is reassurance, and beside a gate that is NOT ASSESSABLE it is the
    // zero you get from gates that could not fail rather than from a delivery that passed them. The
    // count still shows; what it does not do any more is stand on its own as a clean bill.
    const zeroUnassessed = d.defects_total === 0 && chip && chip.verdict !== 'pass';
    parts.push(`${d.defects_total} defect${d.defects_total === 1 ? '' : 's'}/${d.gates_run} gates`
               + (zeroUnassessed ? ' (none of them assessed this delivery — a zero here is not a pass)' : ''));
  } else if (o.qms_non_conformance_rate === null) {
    parts.push('non-conformance not measured (0 gates run)');   // W635 (FU-575)
  } else if (typeof o.qms_non_conformance_rate === 'number') {
    // W489 (refutation) — a per-deliverable row showing the PLATFORM-WIDE rate read as this
    // deliverable's. One QMS store serves every entity and tenant; the label now says so.
    parts.push(`non-conformance ${(o.qms_non_conformance_rate * 100).toFixed(1)}% (platform-wide)`);
  }
  if (o.stub_found === true) parts.push('STUB DETECTED');
  const comp = o.compliance as Record<string, any> | undefined;
  // W483 - one rule for every section-11 read: a bare 'compliance pass' is the claim this
  // round removed everywhere else. complianceChip qualifies a pass nothing assessed.
  if (comp && typeof comp.overall === 'string') parts.push(complianceChip(comp).label);

  return parts.length ? parts.join(' · ') : null;
}

export const ServiceContracts: React.FC<{ entities: Entity[] }> = ({ entities }) => {
  const [contracts, setContracts] = useState<Contract[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  // W465 — the list's own load error: the reload after an action used to clear the action's error, so the note
  // of an unpaid settlement (held for the Owner, rejected, refused) vanished the moment it was shown
  const [loadErr, setLoadErr] = useState('');
  const [busy, setBusy] = useState<string | null>(null);
  const [elapsed, setElapsed] = useState(0);
  const [notice, setNotice] = useState('');

  const [client, setClient] = useState('');
  const [provider, setProvider] = useState('');
  const [brief, setBrief] = useState('');
  const [price, setPrice] = useState('100');
  const [offering, setOffering] = useState(false);

  const load = useCallback(() => {
    setLoading(true);
    apiJson<{ contracts?: Contract[] }>('/api/v1/economy/contracts')
      .then(d => { setContracts(d.contracts ?? []); setLoadErr(''); })
      .catch(e => setLoadErr(errorMessage(e)))
      .finally(() => setLoading(false));
  }, []);
  useEffect(load, [load]);

  const offer = async () => {
    if (!client || !provider || !brief.trim()) return;
    setOffering(true); setError(''); setNotice('');
    try {
      await apiJson('/api/v1/economy/contracts', {
        method: 'POST',
        body: { client_vsb: client, provider_vsb: provider, brief: brief.trim(), price_wst: Number(price) || 0 },
      });
      setBrief('');
      setNotice('Contract offered. The provider must accept before any work or money moves.');
      load();
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setOffering(false);
    }
  };

  // W502 (FU-034) — `path` names a WITHDRAWAL (decline/cancel), which is not the "next action" for a
  // status. Without it these buttons would have run accept/deliver/settle instead.
  const advance = async (c: Contract, path?: string) => {
    const step = path ? { verb: path, path, who: '' } : NEXT_ACTION[c.status];
    if (!step) return;
    setBusy(c.id); setError(''); setNotice('');
    // Deliver runs the full org cascade — roughly 22 model calls across Chief → Board → AI CEO →
    // C-Suite → CoE → BTO → catalogue. On a local model that is 15–25 minutes. Measured, not
    // guessed: a first run was still going at 15 minutes. Without this the button just spins in
    // silence and reads as a hang, which is precisely the failure this surface exists to avoid.
    let tick: ReturnType<typeof setInterval> | null = null;
    if (step.path === 'deliver') {
      const t0 = Date.now();
      setElapsed(0);
      tick = setInterval(() => setElapsed(Math.round((Date.now() - t0) / 1000)), 1000);
    }
    try {
      const res = await apiJson<Contract>(`/api/v1/economy/contracts/${c.id}/${step.path}`, { method: 'POST' });
      // W465 — a settle is reported paid only when the contract came back settled; anything else says what it was
      if (step.path === 'settle') {
        if (res.status === 'settled') {
          setNotice(`Settled — transfer ${res.settlement?.transfer_id ?? '(id not returned)'} (virtual WST).${res.note ? ` ${res.note}` : ''}`);
        } else {
          setError(res.note || 'The settlement did not complete — the contract stays delivered and nothing was paid.');
        }
      } else if (step.path === 'decline' || step.path === 'cancel') {
        //  W997 (FU-399 part 29) - `by ?? isDecline ? a : b` parsed as `(by ?? isDecline) ? a : b`, so whenever the server
        //  named who withdrew the page said "by the provider": a client's cancellation was announced as the provider's
        setNotice(`Contract ${res.status} by the ${res.withdrawn?.by ?? (step.path === 'decline' ? 'provider' : 'client')}`
                  + `${res.withdrawn?.from_status ? ` (it was ${res.withdrawn.from_status})` : ''} — nothing was paid.`);
      } else {
        setNotice(`Contract ${res.status}.`);
      }
      load();
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      if (tick) clearInterval(tick);
      setElapsed(0);
      setBusy(null);
    }
  };

  const nameOf = (id: string) => entities.find(e => e.vsb_id === id)?.name || id;

  return (
    <Card className="p-5 space-y-4">
      <div>
        <h3 className="text-xs font-semibold text-ink-muted flex items-center gap-2">
          <Handshake size={14} /> §15 · Service contracts between entities
        </h3>
        <p className="text-ink-muted text-xs font-semibold mt-2 leading-relaxed max-w-3xl">
          One entity commissions another. The provider accepts, then delivers — which runs a real
          org cascade scoped to that entity and binds its quality verdict — and the client settles
          through the governed transfer rail. Virtual WST; no real-money rail is involved.
        </p>
      </div>

      {/* Offer */}
      <div className="grid grid-cols-1 @[720px]:grid-cols-2 gap-3">
        <label className="flex flex-col gap-1">
          <span className="text-xs font-semibold text-ink-muted">Client (commissions &amp; pays)</span>
          <select value={client} onChange={e => setClient(e.target.value)} aria-label="Client entity"
            className="bg-surface border border-subtle rounded-xl p-2.5 text-xs text-ink">
            <option value="">Select an entity…</option>
            {entities.map(e => <option key={e.vsb_id} value={e.vsb_id}>{e.name || e.vsb_id}</option>)}
          </select>
        </label>
        <label className="flex flex-col gap-1">
          <span className="text-xs font-semibold text-ink-muted">Provider (accepts &amp; delivers)</span>
          <select value={provider} onChange={e => setProvider(e.target.value)} aria-label="Provider entity"
            className="bg-surface border border-subtle rounded-xl p-2.5 text-xs text-ink">
            <option value="">Select an entity…</option>
            {entities.filter(e => e.vsb_id !== client).map(e => <option key={e.vsb_id} value={e.vsb_id}>{e.name || e.vsb_id}</option>)}
          </select>
        </label>
        <label className="flex flex-col gap-1 @[720px]:col-span-2">
          <span className="text-xs font-semibold text-ink-muted">Brief</span>
          <textarea value={brief} onChange={e => setBrief(e.target.value)} rows={2}
            placeholder="What is being commissioned?"
            className="bg-surface border border-subtle rounded-xl p-2.5 text-xs text-ink resize-none" />
        </label>
        <label className="flex flex-col gap-1">
          <span className="text-xs font-semibold text-ink-muted">Price (WST, virtual)</span>
          <input type="number" min="0" value={price} onChange={e => setPrice(e.target.value)}
            className="bg-surface border border-subtle rounded-xl p-2.5 text-xs text-ink" />
        </label>
        <div className="flex items-end">
          <Button type="button" onClick={offer} disabled={offering || !client || !provider || !brief.trim()}>
            {offering ? <Loader2 size={13} className="animate-spin" /> : 'Offer contract'}
          </Button>
        </div>
      </div>

      {error && (
        <div role="alert" data-testid="contract-action-error" className="flex items-start gap-2 rounded-xl border border-danger/30 bg-danger/10 px-3 py-2">
          <AlertTriangle size={12} className="text-danger shrink-0 mt-0.5" />
          <p className="text-xs font-bold text-danger leading-relaxed">{error}</p>
        </div>
      )}
      {loadErr && (
        <div role="alert" data-testid="contracts-load-error" className="flex items-start gap-2 rounded-xl border border-danger/30 bg-danger/10 px-3 py-2">
          <AlertTriangle size={12} className="text-danger shrink-0 mt-0.5" />
          <p className="text-xs font-bold text-danger leading-relaxed">{loadErr}</p>
        </div>
      )}
      {notice && (
        <div role="status" className="rounded-xl border border-accent/30 bg-accent/10 px-3 py-2">
          <p className="text-xs font-bold text-accent leading-relaxed">{notice}</p>
        </div>
      )}

      {/* Ledger of contracts */}
      {loading ? (
        <p className="text-xs font-bold text-ink-muted flex items-center gap-2"><Loader2 size={11} className="animate-spin" /> Loading contracts…</p>
      ) : contracts.length === 0 ? (loadErr ? (
        //  W997 - a refused read showed its failure and, below it, "No contracts yet": an unread list as an empty one
        <p className="text-xs text-warn font-bold py-4" data-testid="contracts-unread">
          The contracts could not be read, so this is not a list of none.
        </p>
      ) : (
        <p className="text-xs text-ink-muted italic py-4">
          No contracts yet. Offer one above — nothing is created until you do.
        </p>
      )) : (
        <div className="space-y-2">
          {contracts.map(c => {
            const step = NEXT_ACTION[c.status];
            const q = qualityText(c.delivery?.quality);
            return (
              <div key={c.id} className="rounded-xl border border-subtle bg-overlay/50 p-3 space-y-1.5">
                <div className="flex items-center justify-between gap-2 flex-wrap">
                  <div className="flex items-center gap-2 text-xs font-bold text-ink-muted min-w-0">
                    <span className="truncate max-w-[180px]">{nameOf(c.client_vsb)}</span>
                    <ArrowRight size={11} className="text-ink-muted shrink-0" />
                    <span className="truncate max-w-[180px]">{nameOf(c.provider_vsb)}</span>
                  </div>
                  <span className={`text-xs font-semibold ${STATUS_TONE[c.status] ?? 'text-ink-muted'}`}>
                    {c.status}
                  </span>
                </div>
                <p className="text-xs text-ink-muted leading-relaxed">{c.brief}</p>
                {c.not_for_sale?.said && <p role="note" data-testid="contract-not-for-sale" className="text-xs text-warn font-bold leading-relaxed">{c.not_for_sale.said}</p>}
                <div className="flex items-center justify-between gap-2 flex-wrap">
                  <div className="flex items-center gap-2 flex-wrap text-xs font-semibold text-ink-muted">
                    <span className="text-accent">{c.price_wst.toLocaleString()} WST</span>
                    {q && <><span>·</span><span>quality {q}</span></>}
                    {servedByText(c.delivery?.served_by) && <><span>·</span><span>served by {servedByText(c.delivery?.served_by)}</span></>}
                    {c.delivery?.kpi_gate?.applied === false && (
                      <><span>·</span><span data-testid="contract-kpi-gate" className="text-warn" title={c.delivery.kpi_gate.basis}>no KPI check on this delivery</span></>
                    )}
                    {c.status !== 'settled' && c.settlement && (c.settlement.outcome ? UNPAID_OUTCOME[c.settlement.outcome] : c.settlement.held) && (
                      <Badge className="text-xs" data-testid="contract-settlement-outcome">
                        {c.settlement.outcome ? UNPAID_OUTCOME[c.settlement.outcome] : 'settlement held'}
                      </Badge>
                    )}
                    {c.settling?.since && <Badge className="text-xs">settlement in progress</Badge>}
                    {c.delivering?.since && (
                      <Badge className="text-xs" data-testid="contract-delivering">delivery in progress</Badge>
                    )}
                    {c.withdrawn?.from_status && (
                      <Badge className="text-xs" data-testid="contract-withdrawn">
                        {c.status} by the {c.withdrawn.by} — from {c.withdrawn.from_status}
                      </Badge>
                    )}
                    {c.status === 'settled' && c.settlement?.transfer_id && <><span>·</span><span>transfer {String(c.settlement.transfer_id)}</span></>}
                    {c.status === 'accepted' && (
                      <span className="normal-case tracking-normal font-semibold text-ink-muted">
                        · delivering runs a full org cascade (~22 model calls) — expect 15–25 minutes
                      </span>
                    )}
                  </div>
                  <div className="flex items-center gap-1.5">
                  {WITHDRAWABLE.has(c.status) && !c.settling?.since && !c.delivering?.since && WITHDRAWALS.map(w => (
                    <Button key={w.path} type="button" onClick={() => advance(c, w.path)} disabled={busy === c.id}
                      data-testid={`contract-${w.path}`}
                      className="text-xs px-2 py-1.5 bg-transparent border border-subtle text-ink-muted">
                      {`${w.verb} (${w.who})`}
                    </Button>
                  ))}
                  {step && (
                    <Button type="button" onClick={() => advance(c)} disabled={busy === c.id}
                      className="text-xs px-3 py-1.5">
                      {busy === c.id
                        ? <span className="flex items-center gap-1.5"><Loader2 size={11} className="animate-spin" />
                            {step.path === 'deliver' ? `${elapsed}s` : ''}</span>
                        : `${step.verb} (${step.who})`}
                    </Button>
                  )}
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      )}
    </Card>
  );
};
