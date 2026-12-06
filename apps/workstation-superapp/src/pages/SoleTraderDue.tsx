// W1693 (P5.9, part 2) - the sole-trader pack's checklist, deadlines calendar and held company pack, on the Owner's
// /sole-trader page below the summary. Each is read from its own read-only route (agentic_core/api/sole_trader.py),
// behind the pack's own gate: the calendar gives every date the pages read gave, with its page and the date it was
// read, as passed or to come on the machine's date, and what was not read as NOT READ; the checklist the Owner works
// through (the ICO fee, the business-name disclosure, registering for Self Assessment, the Owner's own check before
// any trading income, of a personal kind and kept privately), each with its pages or the Owner's ruling it rests on;
// and the company pack, drafted and held behind the four triggers. What the ledger says of each is the route's
// sentence. Nothing here writes, files, pays or sends anything, and no reminder is sent. Amounts are integer pence,
// said by integer arithmetic only.
import React, { useEffect, useState } from 'react';
import { apiJson, errorMessage } from '../lib/api';

const API = '/api/v1/sole-trader';

type Ruling = { id: string; ruled: string; on: string; words: string; plain?: string };   // W2704 - plain: the page's words
type Src = { page?: string | null; page_title?: string; page_status?: string; read_on?: string; read_by?: string;
  plain_title?: string; plain_read_by?: string;   // W2704 - the page's plain words, where the server gives them
  tried_on?: string; page_why?: string };
type Figure = Src & { what: string; pence: number; words: string };
type Rule = Src & { words: string };
type Said = { said: string };
type Item = { id: string; what: string; when: string; how: string; ruling?: Ruling; figures: Figure[]; plain_what?: string; plain_when?: string;
  derived?: { what: string; pence: number; derived: string }; rules: Rule[]; not_read: Src[]; platform: string;
  from_the_ledger?: Said[] | Said };
type Checklist = { items: Item[]; kept: string; said: string };
type Dated = Src & { what: string; date: string; tax_year: string; when: string; derived?: string };
type Undated = Src & { what: string; as_said: string; tax_year?: string; ruling?: Ruling; plain_as_said?: string };
type NotRead = Src & { what: string; why: string; tax_year?: string };
type Calendar = { on: string; dated: Dated[]; undated: Undated[]; not_read: NotRead[]; registering: (Said & { tax_year: string })[];
  reminders: string; said: string };
type Step = { n: number; step: string; figures: Figure[]; rules?: Rule[]; not_read?: string };
type CompanyPack = { held: string; ruling: Ruling; source: string; source_plain?: string; triggers: { n: number; trigger: string; reads: string }[];
  trigger_check: string; takes: (Rule & { as_said: string; plain_as_said?: string })[]; steps: Step[]; contents: { what: string; held: string }[];
  deadlines: Src; said: string };

/** Integer pence said as pounds and pence, by integer arithmetic only (as SoleTrader.tsx's money()). */
export function pounds(p: number): string {
  const whole = Math.abs(p);
  const whole_pounds = Math.floor(whole / 100).toString().replace(/\B(?=(\d{3})+(?!\d))/g, ',');
  return `${p < 0 ? '-' : ''}£${whole_pounds}.${String(whole % 100).padStart(2, '0')}`;
}

/** Where a record was read: its page, title and the date it was read (and by whom, where another session read it),
 *  or NOT READ with why. */
function From({ s }: { s: Src }) {
  if (s.page_status !== 'READ' || !s.page) {
    return <span className="text-amber-400"> NOT READ: {s.page_why}</span>;
  }
  return (
    <span className="text-slate-500"> (<a href={s.page} className="underline" rel="noreferrer" target="_blank">{s.page_title}</a>, read {s.read_on}{(s.plain_read_by || s.read_by) ? ` by ${s.plain_read_by || s.read_by}` : ''})</span>
  );
}

/** W2708 (decided for an adviser demo, and for every visitor) - a ruling's facts as the page draws them: the plain
 *  words without their "decided by the Owner on <date>: " provenance, which the record and the API keep unchanged. */
export function rulingFact(plain: string): string {
  return plain.replace(/^decided by the Owner on [^:]{1,40}:\s*/, '');
}

/** The Owner's ruling a record rests on: W2704 - in the server's plain words where it gives them (a visitor read
 *  "decision 8", "the outside reviewer" and "the AI testers"), else in its recorded words. */
function Ruled({ r }: { r: Ruling }) {
  return r.plain ? <span className="text-slate-500"> ({rulingFact(r.plain)})</span>
    : <span className="text-slate-500"> ({r.ruled}: “{r.words}”)</span>;
}

function ledgerSaid(f: Item['from_the_ledger']): string[] {
  if (!f) return [];
  return Array.isArray(f) ? f.map(x => x.said) : [f.said];
}

export const SoleTraderDue: React.FC<{ refresh?: unknown }> = ({ refresh }) => {
  const [calendar, setCalendar] = useState<Calendar | null>(null);
  const [calendarError, setCalendarError] = useState('');
  const [checklist, setChecklist] = useState<Checklist | null>(null);
  const [checklistError, setChecklistError] = useState('');
  const [pack, setPack] = useState<CompanyPack | null>(null);
  const [packError, setPackError] = useState('');

  //  read again when the ledger is read again, so what the ledger says of each is current
  useEffect(() => {
    apiJson<Calendar>(`${API}/calendar`)
      .then(d => { setCalendar(d); setCalendarError(''); })
      .catch(e => { setCalendar(null); setCalendarError(errorMessage(e)); });
    apiJson<Checklist>(`${API}/checklist`)
      .then(d => { setChecklist(d); setChecklistError(''); })
      .catch(e => { setChecklist(null); setChecklistError(errorMessage(e)); });
    apiJson<CompanyPack>(`${API}/company-pack`)
      .then(d => { setPack(d); setPackError(''); })
      .catch(e => { setPack(null); setPackError(errorMessage(e)); });
  }, [refresh]);

  return (
    <>
      <section data-testid="due-calendar" className="space-y-2 text-sm text-slate-300">
        <h2 className="text-lg font-black text-white">What is due, and when</h2>
        {calendarError && <p data-testid="due-calendar-failed" className="text-sm text-amber-400 break-words">The calendar could not be read: {calendarError}</p>}
        {calendar && (
          <>
            <p data-testid="due-reminders" className="text-xs text-slate-500">On {calendar.on}, the machine's date. {calendar.reminders}</p>
            <ul data-testid="due-dated" className="space-y-1">
              {calendar.dated.map(d => (
                <li key={`${d.tax_year}-${d.what}`}>{d.date} · {d.tax_year} · {d.what} · {d.when}{d.derived ? ` (${d.derived})` : ''}<From s={d} /></li>
              ))}
            </ul>
            <ul data-testid="due-undated" className="space-y-1">
              {calendar.undated.map(u => (
                <li key={u.what}>{u.what}: {u.plain_as_said || u.as_said}{u.ruling ? <Ruled r={u.ruling} /> : <From s={u} />}</li>
              ))}
            </ul>
            <ul data-testid="due-not-read" className="space-y-1 text-xs">
              {calendar.not_read.map(n => (
                <li key={n.what} className="text-amber-400">{n.what}{n.tax_year ? ` (${n.tax_year})` : ''}: NOT READ: {n.why}</li>
              ))}
            </ul>
            <ul data-testid="due-registering" className="space-y-1 text-xs">
              {calendar.registering.map(r => <li key={r.tax_year}>{r.said}</li>)}
            </ul>
            <p className="text-xs text-slate-500">{calendar.said}</p>
          </>
        )}
      </section>

      <section data-testid="due-checklist" className="space-y-2 text-sm text-slate-300">
        <h2 className="text-lg font-black text-white">The checklist you work through</h2>
        {checklistError && <p data-testid="due-checklist-failed" className="text-sm text-amber-400 break-words">The checklist could not be read: {checklistError}</p>}
        {checklist && (
          <>
            <p data-testid="due-kept" className="text-xs text-slate-500">{checklist.kept}</p>
            <ol className="space-y-3">
              {checklist.items.map(it => (
                <li key={it.id} data-testid={`due-item-${it.id}`} className="rounded-xl border border-slate-800 p-3 space-y-1">
                  <p className="font-bold text-white">{it.plain_what || it.what}</p>
                  <p>When: {it.plain_when || it.when}{it.ruling && <Ruled r={it.ruling} />}</p>
                  <p>How: {it.how}</p>
                  {it.figures.length > 0 && (
                    <ul>
                      {it.figures.map(f => <li key={f.what}>{f.what}: {pounds(f.pence)}<From s={f} /></li>)}
                      {it.derived && <li>{it.derived.what}: {pounds(it.derived.pence)} ({it.derived.derived})</li>}
                    </ul>
                  )}
                  <ul className="text-xs text-slate-400">
                    {it.rules.map((r, i) => <li key={`${it.id}-rule-${i}`}>“{r.words}”<From s={r} /></li>)}
                    {it.not_read.map(n => <li key={`${it.id}-${n.page_title}`} className="text-amber-400">{n.plain_title || n.page_title}: NOT READ: {n.page_why}</li>)}
                  </ul>
                  {ledgerSaid(it.from_the_ledger).map(s => <p key={s} className="text-xs text-slate-300">{s}</p>)}
                  <p className="text-xs text-slate-500">{it.platform}</p>
                </li>
              ))}
            </ol>
            <p className="text-xs text-slate-500">{checklist.said}</p>
          </>
        )}
      </section>

      <section data-testid="due-company-pack" className="space-y-2 text-sm text-slate-300">
        <h2 className="text-lg font-black text-white">The company pack, held</h2>
        {packError && <p data-testid="due-company-pack-failed" className="text-sm text-amber-400 break-words">The company pack could not be read: {packError}</p>}
        {pack && (
          <>
            <p data-testid="due-held" className="font-bold">{pack.held}<Ruled r={pack.ruling} /></p>
            <p data-testid="due-trigger-check">{pack.trigger_check}</p>
            <ol data-testid="due-triggers" className="space-y-1">
              {pack.triggers.map(t => <li key={t.n}>{t.n}. {t.trigger} {t.reads}</li>)}
            </ol>
            <ul className="text-xs text-slate-400">
              {pack.takes.map(x => <li key={x.words}>“{x.words}”<From s={x} /> ({x.plain_as_said || x.as_said})</li>)}
            </ul>
            <ol data-testid="due-steps" className="space-y-2">
              {pack.steps.map(s => (
                <li key={s.n}>
                  <p>{s.n}. {s.step}</p>
                  <ul className="text-xs text-slate-400">
                    {s.figures.map(f => <li key={f.what}>{f.what}: {pounds(f.pence)}<From s={f} /></li>)}
                    {(s.rules || []).map((r, i) => <li key={`${s.n}-rule-${i}`}>“{r.words}”<From s={r} /></li>)}
                    {s.not_read && <li className="text-amber-400">{s.not_read}</li>}
                  </ul>
                </li>
              ))}
            </ol>
            <ul data-testid="due-contents" className="text-xs text-slate-400">
              {pack.contents.map(c => <li key={c.what}>{c.what}: {c.held}</li>)}
            </ul>
            <p className="text-xs text-amber-400">{pack.deadlines.page_title}: NOT READ: {pack.deadlines.page_why}</p>
            <p className="text-xs text-slate-500">Drawn from {pack.source_plain || pack.source}. {pack.said}</p>
          </>
        )}
      </section>
    </>
  );
};
