// G51 (W1915, P6.7 clause 2) - EVENTS, HELD (H65). An event belongs to a board and is listed only to that board's
// people, its organiser named; an in-person address is never in the list: the server gives it only to the organiser and
// to a person whose RSVP says going, and this page shows it only when the server's answer carries it. An online event
// meets on the platform (no outside link is taken). Every answer is said as the server says it.
import React, { useCallback, useEffect, useState } from 'react';
import { HoldMark } from '../HoldMark';   // G81 - this section names its hold
import { ApiError, apiJson, errorMessage } from '../../lib/api';
import { act, box, field, head, Legal, PostingLinks, ReportControl, small } from './CommunityLinks';

type Event = {
  id: string; board: string; title: string | null; starts_at: string; minutes: number; mode: string; organiser: string;
  organiser_role: string; cancelled_on: string | null; going: number; you_going: boolean; place: string;
  address?: string; note?: string | null; note_label?: string | null; report: { kind: string; ref: string };
};

export const Events: React.FC<{ signedIn: boolean; board?: string }> = ({ signedIn, board }) => {
  const [events, setEvents] = useState<Event[]>([]);
  const [legal, setLegal] = useState<Legal | null>(null);
  const [refused, setRefused] = useState('');
  const [open, setOpen] = useState<Event | null>(null);
  const [form, setForm] = useState({ title: '', starts_at: '', minutes: 60, mode: 'online', address: '', note: '' });
  const [said, setSaid] = useState('');

  const load = useCallback(() => {
    if (!signedIn) return;
    apiJson<{ events: Event[]; legal: Legal }>('/api/v1/qep/community/events').then(r => {
      setEvents(Array.isArray(r?.events) ? r.events : []); setLegal(r?.legal ?? null); setRefused('');
    }).catch(e => setRefused(e instanceof ApiError ? e.detail : errorMessage(e)));
  }, [signedIn]);
  useEffect(load, [load]);

  const read = (id: string) => apiJson<Event>(`/api/v1/qep/community/events/${encodeURIComponent(id)}`).then(setOpen).catch(e => setSaid(errorMessage(e)));
  const rsvp = (id: string, going: boolean) => apiJson<Event>(`/api/v1/qep/community/events/${encodeURIComponent(id)}/rsvp`, { method: 'POST', body: { going } })
    .then(e => { setOpen(e); load(); }).catch(e => setSaid(errorMessage(e)));

  if (!signedIn) return null;
  if (refused) return <section aria-label="Events"><p className={head}>Events</p><p role="alert" className="text-xs text-ink">{refused}</p></section>;
  const organise = (ev: React.FormEvent) => {
    ev.preventDefault();
    if (!board) return;
    apiJson<Event>(`/api/v1/qep/community/boards/${encodeURIComponent(board)}/events`, { method: 'POST', body: { ...form, address: form.mode === 'in_person' ? form.address : null, note: form.note || null } })
      .then(e => { setOpen(e); setSaid('Organised, under your name.'); load(); }).catch(e => setSaid(errorMessage(e)));
  };
  return (
    <section className="space-y-3" aria-label="Events">
      <HoldMark id="H65" />
      <p className={head}>Events</p>
      {events.length === 0 && <p className={small}>No event is listed on your boards.</p>}
      <ul className="space-y-2">
        {events.map(e => (
          <li key={e.id} className={box}>
            <p className="text-xs font-bold text-ink break-words">{e.title}</p>
            <p className={small}>{e.starts_at} for {e.minutes} minutes · {e.mode === 'online' ? 'online' : 'in person'} · organised by {e.organiser} ({e.organiser_role}){e.cancelled_on ? ` · cancelled ${e.cancelled_on}` : ''} · {e.going} going</p>
            <p className={small} data-testid={`event-place-${e.id}`}>{e.place}</p>
            <div className="flex flex-wrap gap-3">
              <button type="button" className={act} onClick={() => void read(e.id)}>Open</button>
              <button type="button" className={act} onClick={() => void rsvp(e.id, true)}>RSVP: going</button>
              <button type="button" className={act} onClick={() => void rsvp(e.id, false)}>RSVP: not going</button>
              <ReportControl kind={e.report.kind} refId={e.report.ref} />
            </div>
          </li>
        ))}
      </ul>
      {open && (
        <div className={box} aria-label="The event">
          <p className="text-xs font-bold text-ink break-words">{open.title}</p>
          <p className={small}>{open.place}</p>
          {open.address && <p className="text-xs text-ink break-words" data-testid="event-address">Address: {open.address}</p>}
          {open.note && <p className={small}><bdi dir="auto">{open.note}</bdi> ({open.note_label})</p>}
        </div>
      )}
      {board && (
        <form className={box} onSubmit={organise} aria-label="Organise an event">
          <label className="block text-xs text-ink">Title<input aria-label="Event title" value={form.title} maxLength={120} onChange={e => setForm({ ...form, title: e.target.value })} className={field} /></label>
          <label className="block text-xs text-ink">Starts at (YYYY-MM-DDTHH:MMZ)<input aria-label="Starts at" value={form.starts_at} onChange={e => setForm({ ...form, starts_at: e.target.value })} className={field} /></label>
          <label className="block text-xs text-ink">Minutes<input aria-label="Minutes" type="number" value={form.minutes} onChange={e => setForm({ ...form, minutes: Number(e.target.value) })} className={field} /></label>
          <label className="block text-xs text-ink">Where
            <select aria-label="Where" value={form.mode} onChange={e => setForm({ ...form, mode: e.target.value })} className={field}><option value="online">Online, on the platform</option><option value="in_person">In person</option></select>
          </label>
          {form.mode === 'in_person' && <label className="block text-xs text-ink">Address (shown only to people who RSVP going)<input aria-label="Address" value={form.address} maxLength={300} onChange={e => setForm({ ...form, address: e.target.value })} className={field} /></label>}
          <label className="block text-xs text-ink">A note<textarea aria-label="Note" value={form.note} maxLength={1000} onChange={e => setForm({ ...form, note: e.target.value })} className={field} /></label>
          <button type="submit" className={act}>Organise (you are named its organiser)</button>
          <PostingLinks legal={legal} />
        </form>
      )}
      <p role="status" aria-live="polite" className={small}>{said}</p>
    </section>
  );
};

export default Events;
