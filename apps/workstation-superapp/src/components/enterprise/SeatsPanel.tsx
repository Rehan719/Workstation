// W1800 (merged round M11; P5.8 clause 1) - AN ENTITY'S SEATS, on its page. Every seat is read from the entity's own
// rosters by GET /api/v1/people/{vsb_id}/seats, and says what fills it: a platform resource (the server's sentence), a
// person (a display label and, where they hold an account, its account id, "entered by a person, not verified"), or
// nobody ("vacant"). Every sentence is the server's, the boundary included: no record of a real person other than the
// Owner is kept before sign-in. A refusal is said in the server's own words; a failed read is said and never drawn as
// an empty list.
import React, { useEffect, useRef, useState } from 'react';
import { apiJson, errorMessage } from '../../lib/api';

export interface SeatFill {
  kind: 'platform_resource' | 'person' | 'none';
  said: string;
  label?: string;
  account_id?: string | null;
  entered_by?: string;
  entered_at?: string;
  verified?: boolean;
}
export interface Seat { seat_id: string; title: string; mandate: string; source: string; fill: SeatFill }
interface Seats { vsb_id: string; seats: Seat[]; vacant: number; basis: string; boundary: string }

const SOURCE: Record<string, string> = { board: 'the Board', executive_board: 'the executive board', cascade: 'the delivery cascade' };

export const SeatsPanel: React.FC<{ vsbId: string }> = ({ vsbId }) => {
  const [seats, setSeats] = useState<Seats | null>(null);
  const [readError, setReadError] = useState('');
  const [seatId, setSeatId] = useState('');
  const [label, setLabel] = useState('');
  const [accountId, setAccountId] = useState('');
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
    setSeats(null); setReadError(''); setRefused(''); setSeatId(''); setLabel(''); setAccountId(''); setBusy(false);
    read(base);
  }, [base]);

  const send = async (sid: string, body: Record<string, unknown>) => {
    const issuedFor = base;
    setBusy(true); setRefused('');
    try {
      await apiJson(`${issuedFor}/${encodeURIComponent(sid)}/fill`, { method: 'PUT', body });
      if (issuedFor !== baseRef.current) return;
      setLabel(''); setAccountId('');
      await read(issuedFor);
    } catch (e) {
      if (issuedFor !== baseRef.current) return;
      setRefused(errorMessage(e));
    } finally {
      if (issuedFor === baseRef.current) setBusy(false);
    }
  };

  const field = 'bg-slate-950 border border-slate-800 rounded-lg p-2 text-xs text-white';
  return (
    <div data-testid="entity-seats" className="space-y-3">
      <h4 className="text-[10px] font-black uppercase tracking-widest text-highlight">This entity's seats</h4>
      {readError ? (
        <p data-testid="seats-unread" role="alert" className="text-[11px] font-bold text-amber-400 leading-relaxed">
          Could not read this entity's seats — {readError}
        </p>
      ) : !seats ? (
        <p className="text-[10px] text-slate-600">Reading this entity's seats…</p>
      ) : (
        <>
          <p data-testid="seats-boundary" className="text-[11px] text-slate-300 leading-relaxed">{seats.boundary}</p>
          <p data-testid="seats-basis" className="text-[10px] text-slate-500 leading-relaxed">{seats.basis}</p>
          <p data-testid="seats-vacant-count" className="text-[10px] font-black uppercase tracking-widest text-slate-300">
            {seats.vacant} of {seats.seats.length} seats vacant
          </p>
          {seats.seats.map(s => (
            <div key={s.seat_id} data-testid={`seat-${s.seat_id}`} className="p-3 rounded-xl bg-slate-900 border border-slate-800 space-y-1">
              <p className="text-sm font-black text-white">{s.title}</p>
              <p className="text-[10px] text-slate-500">From {SOURCE[s.source] || s.source}. {s.mandate}</p>
              {s.fill.kind === 'none' && <p className="text-[11px] font-black uppercase text-amber-400">{s.fill.said}</p>}
              {s.fill.kind === 'platform_resource' && <p className="text-[11px] text-slate-300">{s.fill.said}</p>}
              {s.fill.kind === 'person' && (
                <div className="flex gap-2 items-center flex-wrap">
                  <p className="text-[11px] text-white">
                    {s.fill.label}{s.fill.account_id ? ` (account ${s.fill.account_id})` : ''} — {s.fill.said}; entered by {s.fill.entered_by} on {s.fill.entered_at}
                  </p>
                  <button type="button" disabled={busy} onClick={() => send(s.seat_id, { kind: 'none' })}
                    className="text-[10px] font-black uppercase text-slate-300 border border-slate-700 px-3 py-1.5 rounded-lg">Clear</button>
                </div>
              )}
            </div>
          ))}
          <div className="grid grid-cols-1 @[560px]:grid-cols-3 gap-2">
            <select value={seatId} aria-label="Seat" onChange={e => setSeatId(e.target.value)} className={field}>
              <option value="">Seat</option>
              {seats.seats.map(s => <option key={s.seat_id} value={s.seat_id}>{s.title}</option>)}
            </select>
            <input value={label} aria-label="Display label" placeholder="Display label" onChange={e => setLabel(e.target.value)} className={field} />
            <input value={accountId} aria-label="Account id, if they hold one" placeholder="Account id (if any)" onChange={e => setAccountId(e.target.value)} className={field} />
          </div>
          <button type="button" disabled={busy || !seatId || !label.trim()}
            onClick={() => send(seatId, { kind: 'person', label, ...(accountId.trim() ? { account_id: accountId.trim() } : {}) })}
            className="text-[10px] font-black uppercase text-sovereign bg-highlight px-3 py-1.5 rounded-lg">Put a person in this seat</button>
          {refused && <p data-testid="seats-refused" role="alert" className="text-[11px] font-bold text-amber-400 leading-relaxed">{refused}</p>}
        </>
      )}
    </div>
  );
};
