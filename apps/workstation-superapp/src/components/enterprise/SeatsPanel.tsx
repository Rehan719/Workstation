// W1800 (merged round M11; P5.8 clause 1) - AN ENTITY'S SEATS, on its page. Every seat is read from the entity's own
// rosters by GET /api/v1/people/{vsb_id}/seats, and says what fills it: a platform resource (the server's sentence), a
// person (a display label and, where they hold an account, its account id, "entered by a person, not verified"), or
// nobody ("vacant"). Every sentence is the server's, the boundary included: no record of a real person other than the
// Owner is kept before sign-in. A refusal is said in the server's own words; a failed read is said and never drawn as
// an empty list.
// W2202 (merged round R02; P9.3 clauses 1-3) - a person's fill has a state (appointed, suspended, ended) and dated facts
// naming a role. The entity's owner (whose answer carries each seat's past) suspends, resumes or ends a fill and reads
// the seat's history; the holder (whose answer carries their own fill's facts and no past) leaves by their own act.
// Ending keeps the fill as history: nothing is removed.
// G136c (P18.20; FU-3141) - THE KIND OF ENGAGEMENT, as G132's server keeps it: the owner chooses one word of the server's
// own fixed list (the answer's engagements; "not stated" is the default and sends no word), and a person's seat draws
// that one word and nothing else about the person - a word the server's list does not hold is never drawn. The panel
// draws the server's employees count beside its basis; an AI seat carries no word, and the page counts nothing itself.
import React, { useEffect, useRef, useState } from 'react';
import { HoldMark } from '../HoldMark';   // G81 - this section names its hold
import { apiJson, errorMessage } from '../../lib/api';

export interface SeatFill {
  kind: 'platform_resource' | 'person' | 'none';
  said: string;
  label?: string;
  account_id?: string | null;
  entered_by?: string;
  entered_at?: string;
  verified?: boolean;
  engagement?: string | null;
  state?: 'appointed' | 'suspended' | 'ended';
  history?: SeatFact[] | null;
}
export interface SeatFact { fact: string; on: string; by: string; reason_kind: string | null }
export interface PastFill { label: string; account_id: string | null; entered_by: string; entered_at: string; state: string; history: SeatFact[] }
export interface Seat { seat_id: string; title: string; mandate: string; source: string; fill: SeatFill; past?: PastFill[] | null }
interface Seats { vsb_id: string; seats: Seat[]; vacant: number; employees: number; engagements: string[]; basis: string; boundary: string }

const SOURCE: Record<string, string> = { board: 'the Board', executive_board: 'the executive board', cascade: 'the delivery cascade' };
//  the one word, only when the server's own list holds it (G132's fixed list); anything else is drawn as nothing
export const engagementWord = (w: unknown, words: string[] | undefined): string | null =>
  typeof w === 'string' && Array.isArray(words) && words.includes(w) ? w : null;
const factSaid = (f: SeatFact) => `${f.fact} on ${f.on}, by the ${f.by}${f.reason_kind ? ` (${f.reason_kind})` : ''}`;

export const SeatsPanel: React.FC<{ vsbId: string }> = ({ vsbId }) => {
  const [seats, setSeats] = useState<Seats | null>(null);
  const [readError, setReadError] = useState('');
  const [seatId, setSeatId] = useState('');
  const [label, setLabel] = useState('');
  const [accountId, setAccountId] = useState('');
  const [engagement, setEngagement] = useState('');
  const [refused, setRefused] = useState('');
  const [busy, setBusy] = useState(false);
  const base = `/api/v1/people/${encodeURIComponent(vsbId)}/seats`;
  const baseRef = useRef(base);
  baseRef.current = base;

  const read = async (issuedFor: string) => {
    try {
      const r = await apiJson<Seats>(issuedFor);
      if (issuedFor !== baseRef.current) return;
      setSeats(r); setReadError('');
    } catch (e) {
      if (issuedFor !== baseRef.current) return;
      setSeats(null); setReadError(errorMessage(e));
    }
  };

  useEffect(() => {
    setSeats(null); setReadError(''); setRefused(''); setSeatId(''); setLabel(''); setAccountId(''); setEngagement(''); setBusy(false);
    read(base);
  }, [base]);

  const send = async (sid: string, body: Record<string, unknown> | undefined, path = 'fill', method: 'PUT' | 'POST' = 'PUT') => {
    const issuedFor = base;
    setBusy(true); setRefused('');
    try {
      await apiJson(`${issuedFor}/${encodeURIComponent(sid)}/${path}`, body === undefined ? { method } : { method, body });
      if (issuedFor !== baseRef.current) return;
      setLabel(''); setAccountId(''); setEngagement('');
      await read(issuedFor);
    } catch (e) {
      if (issuedFor !== baseRef.current) return;
      setRefused(errorMessage(e));
    } finally {
      if (issuedFor === baseRef.current) setBusy(false);
    }
  };

  const field = 'bg-overlay border border-subtle rounded-lg p-2 text-xs text-ink';
  return (
    <div data-testid="entity-seats" className="space-y-3">
      <HoldMark id="H26" />
      <h4 className="text-xs font-semibold text-accent-2">This entity's seats</h4>
      {readError ? (
        <p data-testid="seats-unread" role="alert" className="text-xs font-bold text-warn leading-relaxed">
          Could not read this entity's seats — {readError}
        </p>
      ) : !seats ? (
        <p className="text-xs text-ink-muted">Reading this entity's seats…</p>
      ) : (
        <>
          <p data-testid="seats-boundary" className="text-xs text-ink-secondary leading-relaxed">{seats.boundary}</p>
          <p data-testid="seats-basis" className="text-xs text-ink-muted leading-relaxed">{seats.basis}</p>
          <p data-testid="seats-vacant-count" className="text-xs font-semibold text-ink-secondary">
            {seats.vacant} of {seats.seats.length} seats vacant
          </p>
          {typeof seats.employees === 'number' && (
            <p data-testid="seats-employees" className="text-xs font-semibold text-ink-secondary">
              Employees: {seats.employees}
            </p>
          )}
          {seats.seats.map(s => (
            <div key={s.seat_id} data-testid={`seat-${s.seat_id}`} className="p-3 rounded-xl bg-surface border border-subtle space-y-1">
              <p className="text-sm font-black text-ink">{s.title}</p>
              <p className="text-xs text-ink-muted">From {SOURCE[s.source] || s.source}. {s.mandate}</p>
              {s.fill.kind === 'none' && <p className="text-xs font-black uppercase text-warn">{s.fill.said}</p>}
              {s.fill.kind === 'platform_resource' && <p className="text-xs text-ink-secondary">{s.fill.said}</p>}
              {s.fill.kind === 'person' && (
                <div className="flex gap-2 items-center flex-wrap">
                  <p className="text-xs text-ink">
                    {s.fill.label}{s.fill.account_id ? ` (account ${s.fill.account_id})` : ''} — {s.fill.said}{s.fill.entered_by ? `; entered by ${s.fill.entered_by} on ${s.fill.entered_at}` : ''}
                  </p>
                  {engagementWord(s.fill.engagement, seats.engagements) && (
                    <p data-testid={`seat-engagement-${s.seat_id}`} className="text-xs font-semibold text-ink-secondary">
                      {engagementWord(s.fill.engagement, seats.engagements)}
                    </p>
                  )}
                  {s.fill.state && (
                    <p data-testid={`seat-state-${s.seat_id}`} className={`text-xs font-black uppercase ${s.fill.state === 'appointed' ? 'text-ink-secondary' : 'text-warn'}`}>{s.fill.state}</p>
                  )}
                  {Array.isArray(s.past) && s.fill.state === 'appointed' && (
                    <button type="button" disabled={busy} onClick={() => send(s.seat_id, { to: 'suspended', reason_kind: 'by the owner' }, 'fill/state')}
                      className="text-xs font-black uppercase text-ink-secondary border border-subtle px-3 py-1.5 rounded-lg">Suspend</button>
                  )}
                  {Array.isArray(s.past) && s.fill.state === 'suspended' && (
                    <button type="button" disabled={busy} onClick={() => send(s.seat_id, { to: 'appointed', reason_kind: 'by the owner' }, 'fill/state')}
                      className="text-xs font-black uppercase text-ink-secondary border border-subtle px-3 py-1.5 rounded-lg">Resume</button>
                  )}
                  {Array.isArray(s.past) ? (
                    <button type="button" disabled={busy} onClick={() => send(s.seat_id, { kind: 'none' })}
                      className="text-xs font-black uppercase text-ink-secondary border border-subtle px-3 py-1.5 rounded-lg">End</button>
                  ) : Array.isArray(s.fill.history) && (
                    <button type="button" disabled={busy} onClick={() => send(s.seat_id, undefined, 'leave', 'POST')}
                      className="text-xs font-black uppercase text-ink-secondary border border-subtle px-3 py-1.5 rounded-lg">Leave this seat</button>
                  )}
                </div>
              )}
              {s.fill.kind === 'person' && Array.isArray(s.fill.history) && s.fill.history.length > 0 && (
                <ul data-testid={`seat-history-${s.seat_id}`} className="text-xs text-ink-muted list-disc pl-4">
                  {s.fill.history.map((f, i) => <li key={i}>{factSaid(f)}</li>)}
                </ul>
              )}
              {Array.isArray(s.past) && s.past.length > 0 && (
                <div data-testid={`seat-past-${s.seat_id}`} className="text-xs text-ink-muted space-y-1">
                  <p className="font-black uppercase tracking-widest">Earlier in this seat (kept as its history)</p>
                  {s.past.map((p, i) => (
                    <p key={i}>{p.label}{p.account_id ? ` (account ${p.account_id})` : ''} — {p.state}: {p.history.map(factSaid).join('; ') || 'kept before its facts were recorded'}</p>
                  ))}
                </div>
              )}
            </div>
          ))}
          <div className="grid grid-cols-1 @[560px]:grid-cols-4 gap-2">
            <select value={seatId} aria-label="Seat" onChange={e => setSeatId(e.target.value)} className={field}>
              <option value="">Seat</option>
              {seats.seats.map(s => <option key={s.seat_id} value={s.seat_id}>{s.title}</option>)}
            </select>
            <input value={label} aria-label="Display label" placeholder="Display label" onChange={e => setLabel(e.target.value)} className={field} />
            <input value={accountId} aria-label="Account id, if they hold one" placeholder="Account id (if any)" onChange={e => setAccountId(e.target.value)} className={field} />
            <select value={engagement} aria-label="Kind of engagement (one word)" data-testid="seat-engagement-choice" onChange={e => setEngagement(e.target.value)} className={field}>
              <option value="">not stated</option>
              {(seats.engagements ?? []).map(w => <option key={w} value={w}>{w}</option>)}
            </select>
          </div>
          <button type="button" disabled={busy || !seatId || !label.trim()}
            onClick={() => send(seatId, { kind: 'person', label, ...(accountId.trim() ? { account_id: accountId.trim() } : {}),
              ...(engagementWord(engagement, seats.engagements) ? { engagement } : {}) })}
            className="text-xs font-black uppercase text-accent-ink bg-highlight px-3 py-1.5 rounded-lg">Put a person in this seat</button>
          {refused && <p data-testid="seats-refused" role="alert" className="text-xs font-bold text-warn leading-relaxed">{refused}</p>}
        </>
      )}
    </div>
  );
};
