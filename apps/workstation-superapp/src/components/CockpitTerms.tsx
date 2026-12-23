import React, { useEffect, useState } from 'react';
import { apiJson, errorMessage } from '../lib/api';
import { UsageView } from '../pages/Pricing';

// G62b (FU-2169, P5.1) - THE COCKPIT'S TERMS AND USAGE PANEL. W1785's scope named it; W1784 drew the terms and an
// entity's usage on the pricing page only. The Cockpit's economy tab now draws, for the entity open there, what the
// server says of it: its line of GET /api/v1/pricing/terms (the entity's terms and what they mean), that nothing is
// charged, and its month of AI work against its allowance (GET /api/v1/pricing/usage/{vsb_id}, the pricing page's own
// reader). Every sentence is a field of a server answer; the panel types none. An entity the terms do not list is said
// as such (the terms list the caller's own entities only), and a read that fails is said with its reason.
interface Entity { vsb_id: string; name: string; says: string; means: string[] }
interface Terms { entities: Entity[]; nothing_is_charged: string }

export const CockpitTerms: React.FC<{ vsbId: string }> = ({ vsbId }) => {
  const [terms, setTerms] = useState<Terms | null>(null);
  const [unread, setUnread] = useState<string | null>(null);
  useEffect(() => {
    let live = true;
    setTerms(null); setUnread(null);
    apiJson<Terms>('/api/v1/pricing/terms').then(t => { if (live) setTerms(t); })
      .catch(e => { if (live) setUnread(errorMessage(e)); });
    return () => { live = false; };
  }, [vsbId]);
  if (unread) return <p data-testid="cockpit-terms-unread" className="text-xs text-warn">The terms could not be read: {unread}</p>;
  if (!terms) return null;
  const mine = (terms.entities || []).find(e => e.vsb_id === vsbId);
  return (
    <section data-testid="cockpit-terms" className="space-y-1">
      <h4 className="text-xs font-semibold text-ink-secondary">Terms and usage</h4>
      {mine ? (
        <>
          <p data-testid="cockpit-terms-says" className="text-xs text-ink">{mine.says}</p>
          <ul>{mine.means.map(m => <li key={m} data-testid="cockpit-terms-means" className="text-xs text-ink-secondary">{m}</li>)}</ul>
        </>
      ) : (
        <p data-testid="cockpit-terms-not-listed" className="text-xs text-ink-secondary">The terms the server gives list no line for this entity.</p>
      )}
      <p data-testid="cockpit-terms-nothing-charged" className="text-xs text-warn">{terms.nothing_is_charged}</p>
      <UsageView vsbId={vsbId} />
    </section>
  );
};

export default CockpitTerms;
