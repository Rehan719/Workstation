// W1692 (P5.9) - the Owner's sole-trader pack, part 1: a ledger read from a bank's CSV export, each line waiting for the
// Owner's category, a wrong entry answered by a reversal; and a Self Assessment self-employment summary for a chosen
// tax year, from confirmed entries only, every rate, threshold and deadline with the GOV.UK page it was read from and
// the date it was read. Every view says the pack's sentence: prepared, checked, not advice; the Owner is responsible;
// nothing is filed by the platform. The routes answer only on the Owner's own install with sign-in off, or where the
// machine's own setting turns the pack on, and then to the administrator alone (agentic_core/api/sole_trader.py);
// elsewhere the page says the route's refusal. Amounts are integer pence and are said with integer arithmetic only.
// review 2: each line says paid in or paid out as its export gave it; the import's answer says the date order read,
// the earliest and the latest date, and which sign was read as paid in; every confirm and reverse step shows the date
// and the amount it acts on, the confirmation sends them to be held against the line's own, and what the route
// answered is said with them.
// W1693 (part 2): for the tax year 2025 to 2026, whose form was read, each category says its box of the short pages
// by the pack's mapping and the summary lists the boxes with their figures on each basis (boxes a category spans
// together, together); any other year says NOT READ. Below the summary, the checklist, the deadlines calendar and the
// held company pack (SoleTraderDue.tsx), read again whenever the ledger is.
import React, { useCallback, useEffect, useState } from 'react';
import { ApiError, apiJson, errorMessage } from '../lib/api';
import { SoleTraderDue } from './SoleTraderDue';

export const SAID = 'Prepared, checked, not advice: the Owner is responsible for every figure entered with HMRC, and nothing is filed by the platform.';
const API = '/api/v1/sole-trader';

type Category = { category: string; label: string; page?: string; read_on?: string };
type Line = { line_id: string; date: string; description: string; amount_pence: number; state: 'waiting' | 'confirmed';
  category: string | null; entry_id: string | null };
type Entry = { entry_id: string; kind: 'confirm' | 'reversal'; line_id: string; category: string; amount_pence: number;
  date: string; note?: string; reverses?: string; reason?: string };
type Ledger = { lines: Line[]; entries: Entry[]; categories: Category[]; tax_years: string[]; tax_year_shown: string; receipts: string;
  records: string; counts: { lines: number; waiting: number; confirmed: number; entries: number } };
type Sourced = { what: string; page?: string; page_title?: string; read_on?: string; status?: string; why?: string;
  pence?: number; percent?: number; date?: string | null; as_said?: string; derived?: string; words?: string;
  against?: string; figure_pence?: number; test?: string; meets?: boolean; position?: string; rule?: string;
  rule_source?: Sourced };
type BoxSaid = { status: string; why: string; boxes?: string[]; labels?: string[]; split?: string };
type BoxRow = { box: string; label: string; pence: number | null; said: string; notes?: string };
type Boxes = { status: string; why: string; mapping?: string; computes?: string;
  form?: { page: string; page_title: string; read_on?: string; read_by?: string };
  notes?: { page_title: string; page_status: string; page_why?: string; read_on?: string; read_by?: string };
  notes_general?: Record<string, string>;
  bases?: { basis: string; rows: BoxRow[] }[]; groups?: { boxes: string[]; said: string }[];
  box20_only?: { said: string } };
type Summary = {
  tax_year: string; from: string; to: string; counted: string; waiting: string; computes: string;
  income: { total_pence: number; short_pages_box: BoxSaid };
  expenses: { category: string; label: string; total_pence: number; page: string; read_on: string;
    short_pages_box: BoxSaid }[];
  boxes?: Boxes;
  expenses_total_pence: number; not_on_the_pages: { personal_pence: number; transfer_pence: number };
  allowance_compared: { profit_with_expenses_pence: number; profit_with_allowance_pence?: number;
    allowance_deducted_pence?: number; lower: string | null; sentence: string; rule?: string[]; allowance: Sourced };
  checks: Sourced[]; rates: Sourced[]; deadlines: Sourced[];
  tie_out: { lines: { count: number; total_pence: number }; confirmed: { count: number; total_pence: number };
    waiting: { count: number; total_pence: number }; ties: boolean };
  pages: { id: string; page: string; page_title: string; page_status: string; read_on?: string; read_by?: string; tried_on?: string; page_why?: string }[];
};

/** W1693 - a category's box of the short pages: its boxes by the pack's mapping where the year's form was read, or
 *  the status and why where it was not. */
export function boxSaid(b: BoxSaid): string {
  return b.boxes ? `box ${b.boxes.join(', ')} of the short pages: ${(b.labels || []).join('; ')}` : `box on the short pages: ${b.status}, ${b.why}`;
}

/** review 2 - the money's direction, as the export gave it: above nought is paid in. */
export function direction(p: number): string {
  return p > 0 ? 'paid in' : p < 0 ? 'paid out' : 'nought';
}

/** Integer pence said as pounds and pence, by integer arithmetic only. */
export function money(p: number): string {
  const whole = Math.abs(p);
  const pounds = Math.floor(whole / 100).toString().replace(/\B(?=(\d{3})+(?!\d))/g, ',');
  return `${p < 0 ? '-' : ''}£${pounds}.${String(whole % 100).padStart(2, '0')}`;
}

/** review 2 - an amount with its direction, as the routes say it: '£4.35 paid out'. */
export function shown(p: number): string {
  return p ? `${money(Math.abs(p))} ${direction(p)}` : money(0);
}

const readFile = (f: File): Promise<string> => new Promise((resolve, reject) => {
  const r = new FileReader();
  r.onload = () => resolve(String(r.result ?? ''));
  r.onerror = () => reject(new Error('The file could not be read in this browser.'));
  r.readAsText(f);
});

function Source({ s }: { s: Sourced }) {
  if (s.status === 'NOT READ' || !s.page) {
    return <span className="text-amber-400"> NOT READ: {s.why}</span>;
  }
  return (
    <span className="text-slate-500"> (<a href={s.page} className="underline" rel="noreferrer" target="_blank">{s.page_title}</a>, read {s.read_on})</span>
  );
}

function figure(s: Sourced): string {
  if (typeof s.pence === 'number') return money(s.pence);
  if (typeof s.percent === 'number') return `${s.percent}%`;
  if (s.date) return s.date;
  return s.as_said || '';
}

export const SoleTrader: React.FC = () => {
  const [ledger, setLedger] = useState<Ledger | null>(null);
  const [readError, setReadError] = useState('');
  const [imported, setImported] = useState('');
  const [said, setSaid] = useState<Record<string, string>>({});
  const [chosen, setChosen] = useState<Record<string, { category: string; note: string }>>({});
  const [reversing, setReversing] = useState<string | null>(null);
  const [reason, setReason] = useState('');
  const [year, setYear] = useState('');
  const [summary, setSummary] = useState<Summary | null>(null);
  const [summaryError, setSummaryError] = useState('');
  //  W2407 first-impression pass (2026-12-05; the page audit's B5) - A PACK THAT IS OFF IS SAID PLAINLY. Every pack
  //  route answers 404 with the pack's own sentence where the pack is off on this machine (sign-in on without
  //  SOLE_TRADER_PACK_ENABLED, or a production deployment); that was drawn as "could not be read: Failed (HTTP 404)"
  //  beside three more failures. A 404 is now the server's sentence alone, and nothing else of the pack is asked
  const [packOff, setPackOff] = useState('');

  const read = useCallback(() => {
    apiJson<Ledger>(`${API}/ledger`)
      .then(d => { setLedger(d); setReadError(''); setPackOff(''); setYear(y => y || d.tax_year_shown); })
      .catch(e => {
        setLedger(null);
        if (e instanceof ApiError && e.status === 404) { setPackOff(e.detail); setReadError(''); return; }
        setReadError(errorMessage(e));
      });
  }, []);
  useEffect(() => { read(); }, [read]);

  const readSummary = useCallback((y: string) => {
    if (!y) return;
    apiJson<Summary>(`${API}/summary?tax_year=${encodeURIComponent(y)}`)
      .then(d => { setSummary(d); setSummaryError(''); })
      .catch(e => { setSummary(null); setSummaryError(errorMessage(e)); });
  }, []);
  useEffect(() => { readSummary(year); }, [year, readSummary, ledger]);

  const upload = async (f: File | undefined) => {
    if (!f) return;
    try {
      const csv = await readFile(f);
      const r = await apiJson<{ read: number; added: number; already_held: number; shape: string;
        dates: { said: string }; signs: { said: string } }>(`${API}/ledger/import`, { method: 'POST', body: { csv } });
      setImported(`Read ${r.read} line(s) as ${r.shape}: ${r.added} added, ${r.already_held} already held. ${r.dates.said} ${r.signs.said} Each line added waits for your category.`);
      read();
    } catch (e) {
      setImported(`Not imported: ${errorMessage(e)}`);
    }
  };

  const confirm = async (line: Line) => {
    const c = chosen[line.line_id];
    if (!c?.category) { setSaid(s => ({ ...s, [line.line_id]: 'Choose a category first: nothing is confirmed by default.' })); return; }
    try {
      const r = await apiJson<{ entry: Entry; confirmed: string }>(`${API}/ledger/confirm`, { method: 'POST',
        body: { line_id: line.line_id, category: c.category, note: c.note, amount_pence: line.amount_pence, date: line.date } });
      setSaid(s => ({ ...s, [line.line_id]: `Confirmed: ${r.confirmed}` }));
      read();
    } catch (e) {
      setSaid(s => ({ ...s, [line.line_id]: `Not confirmed: ${errorMessage(e)}` }));
    }
  };

  const reverse = async (line: Line) => {
    try {
      const r = await apiJson<{ entry: Entry; reversed: string }>(`${API}/ledger/reverse`, { method: 'POST',
        body: { entry_id: line.entry_id, reason } });
      setSaid(s => ({ ...s, [line.line_id]: `Reversed: ${r.reversed} The line waits for your category again, and both entries stay in the ledger.` }));
      setReversing(null);
      setReason('');
      read();
    } catch (e) {
      setSaid(s => ({ ...s, [line.line_id]: `Not reversed: ${errorMessage(e)}` }));
    }
  };

  const label = (id: string | null) => ledger?.categories.find(c => c.category === id)?.label || id || '';

  return (
    <div className="space-y-6 pb-24">
      <header className="space-y-2">
        <h1 className="text-3xl font-black text-white tracking-tighter">Sole trader</h1>
        <p data-testid="sole-trader-said" className="text-sm font-bold text-amber-300">{SAID}</p>
        <p className="text-xs text-slate-500">
          The Owner's own ledger and Self Assessment self-employment summary, kept on this machine. Each bank line
          waits for your category; nothing is counted until you confirm it, and a wrong entry is answered by a
          reversal, never edited.
        </p>
      </header>

      {packOff ? (
        <p data-testid="sole-trader-off" className="text-sm text-slate-300 font-bold break-words">{packOff}</p>
      ) : readError ? (
        <p data-testid="sole-trader-read-failed" className="text-sm text-amber-400 break-words">
          The sole-trader pack could not be read: {readError}
        </p>
      ) : ledger === null ? (
        <p className="text-sm text-slate-500">Reading the ledger…</p>
      ) : (
        <>
          <section className="space-y-2">
            <h2 className="text-lg font-black text-white">Import a bank's CSV export</h2>
            <input data-testid="sole-trader-file" type="file" accept=".csv,text/csv" aria-label="A bank's CSV export"
              onChange={e => upload(e.target.files?.[0])} />
            {imported && <p data-testid="sole-trader-import-said" className="text-xs text-slate-300 break-words">{imported}</p>}
            <p className="text-xs text-slate-500">{ledger.receipts} The records are {ledger.records}.</p>
          </section>

          <section className="space-y-2">
            <h2 className="text-lg font-black text-white">The ledger: {ledger.counts.waiting} waiting, {ledger.counts.confirmed} confirmed</h2>
            <p data-testid="sole-trader-signs" className="text-xs text-slate-500">
              Each line says paid in or paid out as its export gave it: above nought is paid in. A card's export that
              writes a purchase above nought shows that purchase here as paid in, so check each line's direction
              before you confirm it.
            </p>
            <ul className="space-y-3">
              {ledger.lines.map(line => (
                <li key={line.line_id} data-testid={`line-${line.line_id}`} className="rounded-xl border border-slate-800 p-3 space-y-2">
                  <p className="text-sm text-white break-words">{line.date} · {line.description} · {money(line.amount_pence)} · {direction(line.amount_pence)}</p>
                  {line.state === 'waiting' ? (
                    <div className="flex flex-wrap gap-2 items-center">
                      <span className="text-xs text-amber-300">Waits for your category.</span>
                      <select aria-label={`Category for ${line.line_id}`} value={chosen[line.line_id]?.category || ''}
                        onChange={e => setChosen(c => ({ ...c, [line.line_id]: { category: e.target.value, note: c[line.line_id]?.note || '' } }))}>
                        <option value="">Choose a category</option>
                        {ledger.categories.map(c => <option key={c.category} value={c.category}>{c.label}</option>)}
                      </select>
                      <input aria-label={`Note for ${line.line_id}`} placeholder="Where the receipt is kept (a note only)"
                        value={chosen[line.line_id]?.note || ''}
                        onChange={e => setChosen(c => ({ ...c, [line.line_id]: { category: c[line.line_id]?.category || '', note: e.target.value } }))} />
                      <button type="button" onClick={() => confirm(line)} className="text-[10px] font-black uppercase tracking-[0.2em] text-vital">Confirm {line.date}, {shown(line.amount_pence)}</button>
                    </div>
                  ) : (
                    <div className="flex flex-wrap gap-2 items-center">
                      <span className="text-xs text-emerald-400">Confirmed as {label(line.category)} ({line.entry_id}).</span>
                      {reversing !== line.line_id ? (
                        <button type="button" onClick={() => { setReversing(line.line_id); setReason(''); }}
                          className="text-[10px] font-black uppercase tracking-[0.2em] text-slate-300">Reverse</button>
                      ) : (
                        <>
                          <input aria-label={`Why ${line.entry_id} is reversed`} value={reason} onChange={e => setReason(e.target.value)}
                            placeholder="Why the entry is wrong" />
                          <button type="button" onClick={() => reverse(line)} className="text-[10px] font-black uppercase tracking-[0.2em] text-vital">Reverse the entry: {line.date}, {shown(line.amount_pence)}</button>
                        </>
                      )}
                    </div>
                  )}
                  {said[line.line_id] && <p data-testid={`line-said-${line.line_id}`} className="text-xs text-slate-300 break-words">{said[line.line_id]}</p>}
                </li>
              ))}
            </ul>
            <details>
              <summary className="text-xs text-slate-400">Every entry, in the order written ({ledger.entries.length})</summary>
              <ul data-testid="sole-trader-entries" className="text-xs text-slate-400 space-y-1">
                {ledger.entries.map(e => (
                  <li key={e.entry_id}>{e.entry_id} · {e.kind} · {e.line_id} · {label(e.category)} · {money(e.amount_pence)}{e.reverses ? ` · reverses ${e.reverses}: ${e.reason}` : ''}</li>
                ))}
              </ul>
            </details>
          </section>
        </>
      )}

      {!packOff && (
      <section className="space-y-3">
        <h2 className="text-lg font-black text-white">Self Assessment: the self-employment summary</h2>
        {ledger && (
          <select aria-label="Tax year" value={year} onChange={e => setYear(e.target.value)}>
            {ledger.tax_years.map(y => <option key={y} value={y}>{y}</option>)}
          </select>
        )}
        {summaryError && <p data-testid="sole-trader-summary-failed" className="text-sm text-amber-400 break-words">The summary could not be read: {summaryError}</p>}
        {summary && (
          <div data-testid="sole-trader-summary" className="space-y-3 text-sm text-slate-300">
            <p>{summary.from} to {summary.to}: {summary.counted}. <span data-testid="summary-waiting">{summary.waiting}</span></p>
            <p data-testid="summary-income">Income from the trade: {money(summary.income.total_pence)} ({boxSaid(summary.income.short_pages_box)})</p>
            <ul data-testid="summary-expenses">
              {summary.expenses.map(x => (
                <li key={x.category}>{x.label}: {money(x.total_pence)} (<a href={x.page} className="underline" rel="noreferrer" target="_blank">the guide</a>, read {x.read_on}; {x.short_pages_box.boxes ? boxSaid(x.short_pages_box) : `box: ${x.short_pages_box.status}`})</li>
              ))}
            </ul>
            <p data-testid="summary-expenses-total">Allowable expenses in all: {money(summary.expenses_total_pence)}. Not on the pages: personal {money(summary.not_on_the_pages.personal_pence)}, transfers between your own accounts {money(summary.not_on_the_pages.transfer_pence)}.</p>
            {summary.boxes && (summary.boxes.status === 'READ' && summary.boxes.bases ? (
              <div data-testid="summary-boxes" className="space-y-1">
                <p>The short pages' boxes for {summary.tax_year}: {summary.boxes.why}{summary.boxes.form && <span className="text-slate-500"> (<a href={summary.boxes.form.page} className="underline" rel="noreferrer" target="_blank">{summary.boxes.form.page_title}</a>, read {summary.boxes.form.read_on}{summary.boxes.form.read_by ? ` by ${summary.boxes.form.read_by}` : ''})</span>}</p>
                {summary.boxes.bases.map(b => (
                  <div key={b.basis}>
                    <p className="font-bold">The boxes {b.basis}:</p>
                    <ul data-testid="summary-box-rows">
                      {b.rows.map(r => <li key={`${b.basis}-${r.box}`}>Box {r.box} ({r.label}): {r.said}{r.notes ? ` (the notes: ${r.notes})` : ''}</li>)}
                    </ul>
                  </div>
                ))}
                {(summary.boxes.groups || []).map(g => <p key={g.boxes.join('-')} className="text-xs text-slate-400">{g.said}</p>)}
                {summary.boxes.box20_only && <p data-testid="summary-box20">{summary.boxes.box20_only.said}</p>}
                <p className="text-xs text-slate-500">{summary.boxes.mapping} {summary.boxes.computes}</p>
                {summary.boxes.notes && (summary.boxes.notes.page_status === 'READ' ? (
                  <p data-testid="summary-box-notes" className="text-xs text-slate-500">{summary.boxes.notes.page_title}: read {summary.boxes.notes.read_on}{summary.boxes.notes.read_by ? ` by ${summary.boxes.notes.read_by}` : ''}{summary.boxes.notes_general ? `: ${Object.values(summary.boxes.notes_general).join('; ')}` : ''}</p>
                ) : (
                  <p className="text-xs text-amber-400">{summary.boxes.notes.page_title}: NOT READ ({summary.boxes.notes.page_why})</p>
                ))}
              </div>
            ) : (
              <p data-testid="summary-boxes" className="text-xs text-amber-400">The short pages' boxes for {summary.tax_year}: NOT READ: {summary.boxes.why}</p>
            ))}
            <div data-testid="summary-allowance" className="space-y-1">
              <p>Profit with the actual expenses: {money(summary.allowance_compared.profit_with_expenses_pence)}.</p>
              {typeof summary.allowance_compared.profit_with_allowance_pence === 'number' && (
                <p>Profit with the trading allowance ({money(summary.allowance_compared.allowance_deducted_pence ?? 0)} deducted): {money(summary.allowance_compared.profit_with_allowance_pence)}.<Source s={summary.allowance_compared.allowance} /></p>
              )}
              <p data-testid="summary-lower" className="font-bold">{summary.allowance_compared.sentence}</p>
              {(summary.allowance_compared.rule || []).map(r => <p key={r} className="text-xs text-slate-500">“{r}”</p>)}
            </div>
            <ul data-testid="summary-checks">
              {summary.checks.map((c, i) => (
                <li key={`${c.what}-${i}`}>{c.what}: {figure(c)}{typeof c.figure_pence === 'number' ? `; ${c.against} ${money(c.figure_pence)}, ${c.position} (${c.rule})` : ''}<Source s={c} />{c.rule_source && <Source s={c.rule_source} />}</li>
              ))}
            </ul>
            <ul data-testid="summary-rates">
              {summary.rates.map(r => <li key={r.what}>{r.what}: {figure(r)}<Source s={r} /></li>)}
            </ul>
            <ul data-testid="summary-deadlines">
              {summary.deadlines.map(d => <li key={d.what}>{d.what}: {d.status === 'NOT READ' ? '' : figure(d)}{d.derived ? ` (${d.derived})` : ''}<Source s={d} /></li>)}
            </ul>
            <p data-testid="summary-tie-out">
              Ties to the ledger: {summary.tie_out.ties ? 'yes' : 'NO'}. Lines {summary.tie_out.lines.count}, {money(summary.tie_out.lines.total_pence)};
              confirmed {summary.tie_out.confirmed.count}, {money(summary.tie_out.confirmed.total_pence)};
              waiting {summary.tie_out.waiting.count}, {money(summary.tie_out.waiting.total_pence)}.
            </p>
            <p className="text-xs text-slate-500">{summary.computes}</p>
            <ul data-testid="summary-pages" className="text-xs text-slate-500">
              {summary.pages.map(p => (
                <li key={p.id}>{p.page_title}: {p.page_status === 'READ' ? `read ${p.read_on}${p.read_by ? ` by ${p.read_by}` : ''}` : `NOT READ (${p.page_why})`}</li>
              ))}
            </ul>
          </div>
        )}
      </section>
      )}

      {/* W2407 - asked once the ledger answered (or failed for another reason): never where the pack is off */}
      {!packOff && (ledger !== null || readError !== '') && <SoleTraderDue refresh={ledger} />}
    </div>
  );
};
