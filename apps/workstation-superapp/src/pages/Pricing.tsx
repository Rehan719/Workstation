import React, { useEffect, useState } from 'react';
import { HoldMark } from '../components/HoldMark';   // G81 - this section names its hold
import { apiJson, errorMessage } from '../lib/api';

// W1785 (merged round M34, P5.2; FU-1976) - THE COMMERCIAL TERMS, STATED FROM THE BACKEND. Every amount, every term and
// every sentence on this page is a field of a server answer (GET /api/v1/pricing/terms, /estimate and, for an
// administrator, /would-bill); the page types none. The operating offer and the would-bill view are drawn only when
// the server sends them, which it does for an administrator alone (decision 2 of 2026-11-27).
interface Free { name: string; free: boolean; said: string }
interface Gate { gate: string; met: boolean; basis: string }
interface Entity { vsb_id: string; name: string; version: string | null; says: string; means: string[] }
interface Said { price?: string; waived?: string | null; not_charged?: string; credit?: string | null }
interface Quote { offer: string; amount_pence: number; said: Said }
interface Offer { shown_as: string; version: string; status: string; offers: Quote[] }
interface Terms {
  free_always: { qep: Free; domains: Free[]; basis: string; heading: string };
  entities: Entity[]; entities_says: string; nothing_is_charged: string;
  conditions_before_any_charge: Gate[]; operating_offer: Offer | null; operating_offer_says: string | null;
}
interface Estimate { version: string; generation: Quote; means: string[]; nothing_is_charged: string;
  operating_offer: Offer | null; operating_offer_says: string | null }
interface Row { vsb_id: string; name: string; label: string; month?: string; why: string; would_bill_pence: number | null }
interface Usage { said: string; tally_says: string; allowance_says: string }
interface WouldBill { label: string; says: string; shown_as: string; arithmetic: string; entities: Row[];
  would_bill_total_pence: number; truncated?: boolean; entities_total?: number; next_page?: string | null;
  page_says?: string }

//  an entity's month of AI work against its allowance, in the server's sentences (W1784's usage read)
//  G62b (FU-2169) - exported: the Cockpit's terms and usage panel draws the same read (components/CockpitTerms)
export const UsageView: React.FC<{ vsbId: string }> = ({ vsbId }) => {
  const [usage, setUsage] = useState<Usage | null>(null);
  const [unread, setUnread] = useState<string | null>(null);
  useEffect(() => {
    apiJson<Usage>(`/api/v1/pricing/usage/${encodeURIComponent(vsbId)}`).then(setUsage)
      .catch(e => setUnread(errorMessage(e)));
  }, [vsbId]);
  if (unread) return <p data-testid="pricing-usage-unread" className="text-xs text-warn">{unread}</p>;
  if (!usage) return null;
  return (
    <div data-testid="pricing-usage" className="mt-1">
      <p data-testid="pricing-usage-said" className="text-xs text-ink-secondary">{usage.said}</p>
      <p data-testid="pricing-usage-allowance" className="text-xs text-ink-muted">{usage.allowance_says}</p>
      <p data-testid="pricing-usage-tally" className="text-xs text-ink-muted">{usage.tally_says}</p>
    </div>
  );
};

const OfferView: React.FC<{ offer: Offer }> = ({ offer }) => (
  <div data-testid="pricing-operating-offer" className="p-3 rounded-xl border border-amber-900/60 bg-overlay/40">
    <p data-testid="pricing-operating-shown-as" className="text-xs text-warn">{offer.shown_as}</p>
    <ul className="mt-1 space-y-0.5">
      {offer.offers.map(o => (
        <li key={o.offer} data-testid="pricing-operating-quote" className="text-xs text-ink-secondary">{o.said.price}</li>
      ))}
    </ul>
  </div>
);

export const Pricing: React.FC = () => {
  const [terms, setTerms] = useState<Terms | null>(null);
  const [termsError, setTermsError] = useState<string | null>(null);
  const [estimate, setEstimate] = useState<Estimate | null>(null);
  const [wouldBill, setWouldBill] = useState<WouldBill | null>(null);
  const [commercial, setCommercial] = useState(true);
  const [distributing, setDistributing] = useState(true);

  useEffect(() => {
    apiJson<Terms>('/api/v1/pricing/terms').then(t => {
      setTerms(t);
      if (t.operating_offer) {
        apiJson<WouldBill>('/api/v1/pricing/would-bill').then(setWouldBill).catch(() => setWouldBill(null));
      }
    }).catch(e => setTermsError(errorMessage(e)));
  }, []);

  useEffect(() => {
    //  only the latest description's answer is drawn: an earlier read that lands later is dropped
    let current = true;
    apiJson<Estimate>(`/api/v1/pricing/estimate?commercial=${commercial}&distributing=${distributing}`)
      .then(e => { if (current) setEstimate(e); }).catch(() => { if (current) setEstimate(null); });
    return () => { current = false; };
  }, [commercial, distributing]);

  return (
    <div data-testid="pricing-page" className="p-6 space-y-4 max-w-3xl">
      <HoldMark id="H36" />
      <h1 className="text-xl font-black text-ink">Pricing</h1>
      {termsError && <p data-testid="pricing-terms-error" className="text-xs text-warn">{termsError}</p>}
      {terms && (
        <>
          <section data-testid="pricing-free-always">
            <h2 className="text-xs font-semibold text-ink-muted">{terms.free_always.heading}</h2>
            <ul className="mt-1 space-y-0.5">
              {[terms.free_always.qep, ...terms.free_always.domains].map(f => (
                <li key={f.name} data-testid="pricing-free-item" className="text-xs text-ink-secondary">{f.name} · {f.said}</li>
              ))}
            </ul>
          </section>
          <section data-testid="pricing-entities">
            <p data-testid="pricing-entities-says" className="text-xs text-ink-muted">{terms.entities_says}</p>
            {terms.entities.map(e => (
              <div key={e.vsb_id} data-testid="pricing-entity" className="mt-1">
                <p className="text-xs text-ink">{e.name} · {e.says}</p>
                <ul>{e.means.map(m => <li key={m} data-testid="pricing-entity-means" className="text-xs text-ink-muted">{m}</li>)}</ul>
                <UsageView vsbId={e.vsb_id} />
              </div>
            ))}
          </section>
          <p data-testid="pricing-nothing-charged" className="text-xs text-warn">{terms.nothing_is_charged}</p>
          <ul>
            {terms.conditions_before_any_charge.map(g => (
              <li key={g.gate} data-testid="pricing-gate" className="text-xs text-ink-muted">{g.gate} — {g.basis}</li>
            ))}
          </ul>
          {terms.operating_offer
            ? <OfferView offer={terms.operating_offer} />
            : <p data-testid="pricing-operating-withheld" className="text-xs text-ink-muted">{terms.operating_offer_says}</p>}
        </>
      )}
      <section data-testid="pricing-estimator" className="p-3 rounded-xl border border-subtle">
        <label className="mr-3 text-xs text-ink-secondary">
          <input data-testid="pricing-estimate-commercial" type="checkbox" checked={commercial}
                 onChange={e => setCommercial(e.target.checked)} /> Commercial
        </label>
        <label className="text-xs text-ink-secondary">
          <input data-testid="pricing-estimate-distributing" type="checkbox" checked={distributing}
                 onChange={e => setDistributing(e.target.checked)} /> Distributes its profit
        </label>
        {estimate && (
          <div className="mt-2">
            <p data-testid="pricing-estimate-price" className="text-xs text-ink">{estimate.generation.said.price}</p>
            {estimate.generation.said.waived && (
              <p data-testid="pricing-estimate-waived" className="text-xs text-ink-muted">{estimate.generation.said.waived}</p>
            )}
            <p data-testid="pricing-estimate-not-charged" className="text-xs text-warn">{estimate.generation.said.not_charged}</p>
            <ul>{estimate.means.map(m => <li key={m} data-testid="pricing-estimate-means" className="text-xs text-ink-muted">{m}</li>)}</ul>
          </div>
        )}
      </section>
      {wouldBill && (
        <section data-testid="pricing-would-bill" className="p-3 rounded-xl border border-amber-900/60">
          <p data-testid="pricing-would-bill-label" className="text-xs font-black text-warn">{wouldBill.label}</p>
          <p data-testid="pricing-would-bill-says" className="text-xs text-ink-muted">{wouldBill.says}</p>
          <p data-testid="pricing-would-bill-arithmetic" className="text-xs text-ink-muted">{wouldBill.arithmetic}</p>
          {/* the would-bill fix: the total counts every entity; a capped list says plainly that it is partial */}
          {wouldBill.truncated && (
            <p data-testid="pricing-would-bill-partial" className="text-xs font-black text-warn">
              Partial list: {wouldBill.entities.length} of {wouldBill.entities_total} entities shown; the total counts
              all {wouldBill.entities_total}. {wouldBill.page_says}
            </p>
          )}
          <ul>
            {wouldBill.entities.map(r => (
              <li key={r.vsb_id} data-testid="pricing-would-bill-row" className="text-xs text-ink-muted">{r.label} · {r.name} · {r.why}</li>
            ))}
          </ul>
        </section>
      )}
    </div>
  );
};

export default Pricing;
