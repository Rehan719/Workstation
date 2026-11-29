// W1804 (P5.9 clause 2, the Owner's ruling of 2026-10-12) - AN ENTITY'S INVOICES AND BILLS, on its page, in virtual
// WST. GET /api/v1/economy/invoices?vsb_id= gives every invoice naming the entity as issuer or payer, each with the state
// it is stored in and the state it READS (settled only when its transfer's debit is in the payer's ledger). The entity
// raises a draft on another registered entity (each line's amount and the total entered, never computed here); a
// person approves it, and it is the payer's bill from then on; the payer settles it, held at Change Control whatever
// its size, and settles again once approved. Every sentence and refusal drawn is the server's, the sign-in-off
// sentence included; a failed read is said and never drawn as no invoices.
import React, { useEffect, useRef, useState } from 'react';
import { apiJson, errorMessage } from '../../lib/api';

interface Line { description: string; amount_wst: number }
export interface Invoice {
  invoice_id: string; issuer_vsb: string; payer_vsb: string; number: string; lines: Line[]; total_wst: number;
  currency: string; vat: string; state: string; reads: string; reads_basis: string; note?: string;
  approver_said?: string; settlement?: { outcome?: string; cca_id?: string | null; note?: string | null };
}
interface Listing { invoices: Invoice[]; settled_from: string; vat: string }

export const InvoicesPanel: React.FC<{ vsbId: string }> = ({ vsbId }) => {
  const [listing, setListing] = useState<Listing | null>(null);
  const [readError, setReadError] = useState('');
  const [payer, setPayer] = useState('');
  const [number, setNumber] = useState('');
  const [description, setDescription] = useState('');
  const [amount, setAmount] = useState('');
  const [said, setSaid] = useState('');
  const [approverSaid, setApproverSaid] = useState('');
  const [refused, setRefused] = useState('');
  const url = `/api/v1/economy/invoices?vsb_id=${encodeURIComponent(vsbId)}`;
  const urlRef = useRef(url);
  urlRef.current = url;

  const read = async (issuedFor: string) => {
    try {
      const l = await apiJson<Listing>(issuedFor);
      if (issuedFor !== urlRef.current) return;
      setListing(l); setReadError('');
    } catch (e) {
      if (issuedFor !== urlRef.current) return;
      setListing(null); setReadError(errorMessage(e));
    }
  };

  useEffect(() => {
    setListing(null); setReadError(''); setSaid(''); setRefused(''); setApproverSaid('');
    read(url);
  }, [url]);

  const act = async (path: string, body?: unknown) => {
    const issuedFor = url;
    setRefused(''); setSaid('');
    try {
      const a = await apiJson<Invoice>(path, { method: 'POST', ...(body !== undefined ? { body } : {}) });
      if (issuedFor !== urlRef.current) return;
      setSaid(a.note ?? ''); setApproverSaid(a.approver_said ?? '');
      await read(issuedFor);
    } catch (e) {
      if (issuedFor !== urlRef.current) return;
      setRefused(errorMessage(e));
    }
  };

  const raise = () => {
    const a = Number(amount);
    return act('/api/v1/economy/invoices', {
      issuer_vsb: vsbId, payer_vsb: payer.trim(), number: number.trim(),
      lines: [{ description, amount_wst: a }], total_wst: a,
    });
  };

  const input = 'bg-slate-950 border border-slate-800 rounded-lg p-2 text-xs text-white';
  const button = 'text-[9px] font-black uppercase tracking-widest text-white border border-slate-700 rounded-lg px-3 py-2';
  return (
    <div data-testid="entity-invoices" className="space-y-3">
      <h4 className="text-[10px] font-black uppercase tracking-widest text-highlight">Invoices and bills (virtual WST)</h4>
      {readError ? (
        <p data-testid="invoices-unread" role="alert" className="text-[11px] font-bold text-amber-400">
          Could not read this entity's invoices — {readError}
        </p>
      ) : !listing ? (
        <p className="text-[10px] text-slate-600">Reading this entity's invoices…</p>
      ) : (
        <>
          <p data-testid="invoices-settled-from" className="text-[10px] text-slate-500">{listing.settled_from}. VAT: {listing.vat}.</p>
          <ul className="space-y-2">
            {listing.invoices.map(i => (
              <li key={i.invoice_id} data-testid={`invoice-${i.invoice_id}`} className="text-[11px] text-slate-300 space-y-1">
                <span className="block"><span className="font-bold text-white">{i.number}</span> · {i.issuer_vsb} → {i.payer_vsb} · {i.total_wst} {i.currency}</span>
                <span data-testid={`invoice-reads-${i.invoice_id}`} className="block">Reads: <span className="font-bold">{i.reads}</span> — {i.reads_basis}</span>
                {i.settlement?.note && <span data-testid={`invoice-settlement-${i.invoice_id}`} className="block text-slate-500">{i.settlement.note}</span>}
                {i.state === 'draft' && i.issuer_vsb === vsbId && (
                  <button type="button" data-testid={`invoice-approve-${i.invoice_id}`} className={button}
                    onClick={() => void act(`/api/v1/economy/invoices/${encodeURIComponent(i.invoice_id)}/approve`)}>Approve</button>
                )}
                {(i.state === 'approved' || i.state === 'settlement_held') && i.payer_vsb === vsbId && (
                  <button type="button" data-testid={`invoice-settle-${i.invoice_id}`} className={button}
                    onClick={() => void act(`/api/v1/economy/invoices/${encodeURIComponent(i.invoice_id)}/settle`)}>Settle</button>
                )}
              </li>
            ))}
          </ul>
          <div className="flex flex-wrap gap-2 items-end">
            <label className="text-[10px] text-slate-400">Payer entity
              <input aria-label="Payer entity" data-testid="invoice-payer" value={payer} onChange={e => setPayer(e.target.value)} className={`block mt-1 ${input}`} />
            </label>
            <label className="text-[10px] text-slate-400">Number
              <input aria-label="Invoice number" data-testid="invoice-number" value={number} onChange={e => setNumber(e.target.value)} className={`block mt-1 ${input}`} />
            </label>
            <label className="text-[10px] text-slate-400">What it is for
              <input aria-label="What the invoice is for" data-testid="invoice-description" value={description} onChange={e => setDescription(e.target.value)} className={`block mt-1 ${input}`} />
            </label>
            <label className="text-[10px] text-slate-400">Amount in WST
              <input aria-label="Amount in WST" data-testid="invoice-amount" value={amount} onChange={e => setAmount(e.target.value)} className={`block mt-1 ${input}`} />
            </label>
            <button type="button" data-testid="invoice-raise" className={button} onClick={() => void raise()}>Raise a draft</button>
          </div>
        </>
      )}
      {said && <p data-testid="invoice-said" className="text-[11px] text-slate-300">{said}</p>}
      {approverSaid && <p data-testid="invoice-approver-said" className="text-[10px] text-slate-400">{approverSaid}</p>}
      {refused && <p data-testid="invoice-refused" role="alert" className="text-[11px] font-bold text-amber-400">{refused}</p>}
    </div>
  );
};

export default InvoicesPanel;
