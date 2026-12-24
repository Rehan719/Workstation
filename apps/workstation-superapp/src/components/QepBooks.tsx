// G56 (W1921, P6.11 clauses 1, 4-7; hold H18) - QEP'S OWN BOOKS, KEPT AS A TRUST: the giving page and the dashboard. A
// gift is given through the existing routes (POST /api/v1/qep/contribute/zakat and /sponsor-a-student, to QEP's trust)
// and booked to that channel's purpose in QEP's own ledger, never the Workstation's books or the shared Capital Fund.
// The dashboard draws the published books exactly as the server generates them from that ledger: closed months only,
// income and spending by purpose, a figure withheld where too few givers stand behind it, no donor or learner named;
// below, the person's own gifts. Virtual WST only. A held answer (423) draws its sentence only. Semantic tokens only:
// reads in light and dark.
import React, { useCallback, useEffect, useState } from 'react';
import { HoldMark } from './HoldMark';   // G81 - this section names its hold
import { ApiError, apiJson, errorMessage } from '../lib/api';

type Cell = { amount_wst?: number; count?: number; withheld?: boolean };
type Side = { by_purpose: Record<string, Cell>; total_shown_wst: number; withheld_cells: number };
type Month = { month: string; income: Side; spending: Side };
type Books = {
  trust_id: string; purposes: Record<string, string>; months: Month[]; minimum_count: number; currency: string;
  totals_shown_wst: { income: Record<string, number>; spending: Record<string, number> };
  said: string; status_said: string; impact_said: string;
};
type Mine = { gifts: { gift_id: string; at: string; purpose: string; amount_wst: number }[]; total_wst: number };

const TRUST = 'qep-trust';
const CHANNELS: { path: string; purpose: string; label: string }[] = [
  { path: '/api/v1/qep/contribute/zakat', purpose: 'zakat', label: 'Give to Zakat-designated funds' },
  { path: '/api/v1/qep/contribute/sponsor-a-student', purpose: 'sponsor_a_student', label: 'Give to Sponsor-a-Student' },
];
const said = (e: unknown) => (e instanceof ApiError ? e.detail : errorMessage(e));
const small = 'text-xs text-ink-muted leading-relaxed';

function booksOf(d: any): Books | null {
  return d && Array.isArray(d.months) && d.purposes && d.totals_shown_wst ? d : null;
}

function cellText(c: Cell | undefined): string {
  if (!c) return '0 WST';
  if (c.withheld) return 'withheld (too few givers to show)';
  return `${c.amount_wst ?? 0} WST (${c.count ?? 0})`;
}

export const QepBooks: React.FC = () => {
  const [books, setBooks] = useState<Books | null>(null);
  const [mine, setMine] = useState<Mine | null>(null);
  const [held, setHeld] = useState('');
  const [note, setNote] = useState('');
  const [amount, setAmount] = useState('');
  const load = useCallback(async () => {
    try {
      setBooks(booksOf(await apiJson('/api/v1/qep/trust/books'))); setHeld('');
      const m = await apiJson<Mine>('/api/v1/qep/trust/mine');
      setMine(m && Array.isArray(m.gifts) ? m : null);
    } catch (e) { setBooks(null); setMine(null); setHeld(said(e)); }
  }, []);
  useEffect(() => { void load(); }, [load]);
  const give = async (path: string) => {
    const n = Number(amount);
    if (!(n > 0)) { setNote('Give an amount of WST above zero.'); return; }
    try {
      const r = await apiJson<{ amount_wst: number; purpose_label: string }>(path, { method: 'POST', body: { vsb_id: TRUST, amount_wst: n } });
      setNote(`Given: ${r.amount_wst} WST (virtual) to ${r.purpose_label}, booked in QEP's own ledger.`); setAmount('');
      void load();
    } catch (e) { setNote(said(e)); }
  };
  if (held) return <p data-testid="qep-books-held" className={small}>{held}</p>;
  if (!books) return <p className={small}>Reading QEP's books…</p>;
  return (
    <section data-testid="qep-books" className="space-y-2 text-xs text-ink">
      <HoldMark id="H18" />
      <h3 className="text-sm font-bold text-ink">QEP's own books</h3>
      <p className={small} data-testid="qep-books-said">{books.said}</p>
      <p className={small} data-testid="qep-books-status">{books.status_said}</p>
      <div className="flex flex-wrap gap-2 items-center">
        <input aria-label="Amount in virtual WST" value={amount} onChange={e => setAmount(e.target.value)} inputMode="decimal"
          className="bg-surface border border-strong rounded px-2 py-1 text-xs text-ink w-28" data-testid="qep-give-amount" />
        {CHANNELS.map(c => (
          <button key={c.purpose} type="button" onClick={() => void give(c.path)} data-testid={`qep-give-${c.purpose}`}
            className="text-xs font-bold text-accent underline">{c.label}</button>
        ))}
      </div>
      {note && <p role="status" data-testid="qep-give-note" className={small}>{note}</p>}
      <table className="w-full text-xs" data-testid="qep-books-table">
        <thead><tr className="text-ink-muted text-left"><th>Month</th><th>Purpose</th><th>Income</th><th>Spending</th></tr></thead>
        <tbody>
          {books.months.length === 0 && <tr><td colSpan={4} className="text-ink-muted">No closed month has figures yet.</td></tr>}
          {books.months.flatMap(m => Object.keys(books.purposes).map(p => (
            <tr key={`${m.month}-${p}`} className="border-t border-subtle">
              <td>{m.month}</td><td>{books.purposes[p]}</td>
              <td>{cellText(m.income.by_purpose[p])}</td><td>{cellText(m.spending.by_purpose[p])}</td>
            </tr>
          )))}
        </tbody>
      </table>
      <p data-testid="qep-books-totals">
        Totals of the figures shown: income {books.totals_shown_wst.income.all ?? 0} WST, spending {books.totals_shown_wst.spending.all ?? 0} WST ({books.currency}).
      </p>
      <p className={small} data-testid="qep-books-impact">{books.impact_said}</p>
      {mine && (
        <div data-testid="qep-books-mine" className="space-y-1">
          <p className="font-bold text-ink">Your own gifts: {mine.total_wst} WST</p>
          {mine.gifts.map(g => <p key={g.gift_id} className={small}>{g.at.slice(0, 10)} · {books.purposes[g.purpose] ?? g.purpose} · {g.amount_wst} WST</p>)}
        </div>
      )}
    </section>
  );
};

export default QepBooks;
