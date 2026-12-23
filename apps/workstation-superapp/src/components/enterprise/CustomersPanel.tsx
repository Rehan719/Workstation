// FU-2922 (merged round G71; P6.15) - AN ENTITY'S CUSTOMERS, AND ONE CUSTOMER'S ERASURE. The entity's own customers
// (made-up parties only, W1926), read from /api/v1/vsb/{vsb_id}/customers (its owner's or an administrator's; anyone
// else is answered as for nothing, and this panel then draws nothing). A customer's record is erased only once their
// name is typed back (W1797, AskPerson): the server blanks the name, the note and their words, keeps the record's place
// and the scores they gave, and deletes nothing. Nothing here infers a rating.
import React, { useCallback, useEffect, useState } from 'react';
import { apiJson, errorMessage } from '../../lib/api';
import { AskPerson } from '../AskPerson';

interface Customer { customer_id: string; name: string; note?: string | null; erased?: boolean; recorded_at?: string }
interface Listing { customers: Customer[]; said: string }

export const customersUrl = (vsb: string) => `/api/v1/vsb/${encodeURIComponent(vsb)}/customers`;
export const eraseUrl = (vsb: string, id: string, confirm: string) =>
  `${customersUrl(vsb)}/${encodeURIComponent(id)}/erase?confirm=${encodeURIComponent(confirm)}`;

export const CustomersPanel: React.FC<{ vsbId: string }> = ({ vsbId }) => {
  const [listing, setListing] = useState<Listing | null>(null);
  const [asking, setAsking] = useState<Customer | null>(null);
  const [said, setSaid] = useState('');
  const load = useCallback(() => {
    apiJson<Listing>(customersUrl(vsbId)).then(setListing).catch(() => setListing(null));
  }, [vsbId]);
  useEffect(load, [load]);
  if (!listing) return null;

  const erase = async (c: Customer, confirm: string) => {
    setSaid('');
    try {
      await apiJson(eraseUrl(vsbId, c.customer_id, confirm), { method: 'POST' });
      setSaid("The customer's record was erased: their name, note and words were blanked; nothing was deleted.");
      setAsking(null);
      load();
    } catch (e) { setSaid(`Not erased: ${errorMessage(e)}`); }
  };

  return (
    <section data-testid="customers-panel" aria-labelledby="customers-head" className="space-y-2 rounded-2xl border border-subtle p-4">
      <h3 id="customers-head" className="text-[10px] font-black uppercase tracking-widest text-ink-muted">Customers (made-up parties)</h3>
      <p className="text-[11px] text-ink-muted">{listing.said}</p>
      {listing.customers.length === 0 && <p className="text-xs text-ink-muted">No customer is recorded.</p>}
      <ul className="space-y-1">
        {listing.customers.map(c => (
          <li key={c.customer_id} data-testid={`customer-${c.customer_id}`} className="text-xs text-ink flex flex-wrap items-center gap-2">
            <span>{c.name}{c.erased ? ' (erased)' : ''}</span>
            {!c.erased && (
              <button type="button" className="text-[10px] font-bold text-vital underline" onClick={() => { setSaid(''); setAsking(c); }}>
                Erase this customer's record
              </button>
            )}
          </li>
        ))}
      </ul>
      {asking && (
        <AskPerson question={`Erase the record of the customer "${asking.name}"?`} kind="confirmation"
          options={[
            { id: 'erase', label: "Erase the customer's record", differs: 'their name, note and words are blanked; the record keeps its place and the scores they gave stay counted', undo: 'this cannot be undone: the words are not kept anywhere' },
            { id: 'keep', label: 'Keep it', differs: 'nothing changes', undo: 'there is nothing to undo', recommended: true },
          ]}
          typeBack={{ optionId: 'erase', text: String(asking.name ?? ''), label: "Type the customer's name to erase their record" }}
          onChoose={id => { if (id === 'erase') void erase(asking, String(asking.name ?? '')); else setAsking(null); }} />
      )}
      <p role="status" aria-live="polite" data-testid="customers-said" className="text-[11px] text-ink-muted">{said}</p>
    </section>
  );
};

export default CustomersPanel;
