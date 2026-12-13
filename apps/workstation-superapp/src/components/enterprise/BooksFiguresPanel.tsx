// G30 (M42: W1806, P5.9 clause 6, the Owner's ruling of 2026-10-12) - ONE READ-ONLY VIEW OF AN ENTITY'S BOOKS. GET
// /api/v1/economy/{vsb_id}/books gives every figure with one label - virtual (simulated WST read from the ledger or the
// invoices now, not money), declared (entered by the Owner) or forecast (declared, about the future) - and the panel
// draws each figure under its own label and never adds one label's figure to another's (it adds nothing at all). What
// the server could not read is drawn as not read, with its reason, and never as none or nought; the reconciliation of
// invoices against postings is drawn as the server names it. Every sentence drawn is the server's.
import React, { useEffect, useRef, useState } from 'react';
import { apiJson, errorMessage } from '../../lib/api';

export interface Figure { figure: string; label: string; value: number | null; unit: string; shown?: string; from: string }
export interface NotRead { section: string; read: boolean; why: string }
export interface Books {
  vsb_id: string;
  labels: Record<string, string>;
  said: string;
  figures: Figure[];
  not_read: NotRead[];
  totals_said: string;
  reconciliation?: { marked_settled_with_no_posting: unknown[]; posting_names_no_invoice: unknown[];
    amount_differs: unknown[]; basis: string };
}

const ORDER = ['virtual', 'declared', 'forecast'];

export const BooksFiguresPanel: React.FC<{ vsbId: string }> = ({ vsbId }) => {
  const [books, setBooks] = useState<Books | null>(null);
  const [readError, setReadError] = useState('');
  const url = `/api/v1/economy/${encodeURIComponent(vsbId)}/books`;
  const urlRef = useRef(url);
  urlRef.current = url;

  useEffect(() => {
    setBooks(null); setReadError('');
    const issuedFor = url;
    apiJson<Books>(issuedFor).then(b => {
      if (issuedFor === urlRef.current) setBooks(b);
    }).catch(e => {
      if (issuedFor === urlRef.current) setReadError(errorMessage(e));
    });
  }, [url]);

  if (readError) {
    return <p data-testid="books-unread" role="alert" className="text-xs font-bold text-warn">
      Could not read this entity's books — {readError}</p>;
  }
  if (!books) return <p className="text-xs text-ink-muted">Reading this entity's books…</p>;
  const rec = books.reconciliation;
  return (
    <div data-testid="books-figures" className="space-y-3">
      <h4 className="text-xs font-semibold text-highlight">Figures, each with its label</h4>
      <p data-testid="books-said" className="text-xs text-ink-secondary">{books.said}</p>
      {ORDER.map(label => {
        const rows = books.figures.filter(f => f.label === label);
        return (
          <section key={label} data-testid={`books-label-${label}`} aria-label={`${label} figures`}>
            <p className="text-xs font-bold text-ink">{label}: <span className="font-normal text-ink-secondary">{books.labels[label]}</span></p>
            {rows.length === 0 ? <p className="text-xs text-ink-muted">No {label} figure is held.</p> : (
              <ul className="space-y-1">
                {rows.map((f, i) => (
                  <li key={i} data-testid={`books-figure-${label}`} className="text-xs text-ink-secondary">
                    <span className="text-ink">{f.figure}</span>: {f.shown ?? `${f.value} ${f.unit}`} ({f.from})
                  </li>
                ))}
              </ul>
            )}
          </section>
        );
      })}
      <p data-testid="books-totals" className="text-xs text-ink-muted">{books.totals_said}</p>
      {books.not_read.length > 0 && (
        <ul data-testid="books-not-read" role="alert" className="space-y-1">
          {books.not_read.map((n, i) => (
            <li key={i} className="text-xs font-bold text-warn">Not read: {n.section} — {n.why}</li>
          ))}
        </ul>
      )}
      {rec && (
        <p data-testid="books-reconciliation" className="text-xs text-ink-secondary">
          Invoices against postings: {rec.marked_settled_with_no_posting.length} marked settled with no posting,{' '}
          {rec.posting_names_no_invoice.length} posting(s) naming no invoice, {rec.amount_differs.length} amount(s)
          that differ. {rec.basis}.
        </p>
      )}
    </div>
  );
};

export default BooksFiguresPanel;
