// W2207 (merged round R04; P9.7 clauses 1-8) - AN ENTITY'S MEETINGS, in the Organisation tab. A meeting is a record:
// invitees named by seat, an agenda whose links open only where the reader may read the target, notes typed by the
// named note-taker, an AI draft of the minutes made from those notes only (labelled a draft) and minutes adopted only by
// a person, proposed decisions FILED through Change Control (the meeting shows the record's live state, or "not filed"
// in Change Control's words: nothing here marks a decision made), and every participant marked person or AI. Each
// person's own RSVP and "I joined"; the organiser sees counts, never a list of who joined when. Read from
// /api/v1/org/{vsb_id}/meetings and said as it says it (a refusal in the server's own words, nothing drawn).
import React, { useCallback, useEffect, useState } from 'react';
import { apiJson, errorMessage } from '../../lib/api';

interface LinkShown { kind: string; id: string | null; opens: boolean; title: string }
interface Decision { title: string; proposer_label: string; change: { cca_id: string; status: string; impact_tier?: string; awaiting_board_ratification?: boolean } | null; not_filed: string | null }
interface Item { item_id: string; title: string; owner_seat: string | null; links: LinkShown[]; notes: { version: number; text: string | null } | null; decisions: Decision[] }
interface Draft { draft_id: string; text: string; label: string }
export interface MeetingRow {
  meeting_id: string; title: string; kind: string; starts_at: string; minutes_length: number; state: string;
  organiser_label: string; you_organise: boolean; note_taker_label: string | null; you_take_notes: boolean;
  participants: { kind: string; label: string; role: string }[]; your_rsvp: string | null; you_joined: boolean;
  agenda: Item[]; drafts: Draft[];
  minutes: { text: string; adopted_by_label: string; adopted_at: string } | null; actions: string;
  counts?: { going: number; not_going: number; joined: number };
}

const head = 'text-[10px] font-black uppercase tracking-widest text-highlight';
const small = 'text-[11px] text-slate-400 leading-relaxed';
const field = 'bg-slate-900 border border-slate-700 rounded-lg px-2 py-1 text-xs text-white';
const act = 'text-[10px] font-bold text-aura underline disabled:text-slate-600 disabled:no-underline';
const CHANGE_TYPES = ['config_minor', 'config_major', 'policy_amendment', 'capability_add', 'data_schema'];

export const Meetings: React.FC<{ vsbId: string }> = ({ vsbId }) => {
  const base = `/api/v1/org/${encodeURIComponent(vsbId)}/meetings`;
  const [rows, setRows] = useState<MeetingRow[] | null>(null);
  const [refused, setRefused] = useState('');
  const [said, setSaid] = useState('');
  const [open, setOpen] = useState('');
  const [form, setForm] = useState({ title: '', starts_at: '', invitees: '', note_taker: '' });
  const [notes, setNotes] = useState<Record<string, string>>({});
  const [item, setItem] = useState('');
  const [decision, setDecision] = useState({ title: '', change_type: 'config_minor', description: '' });
  const [adoptText, setAdoptText] = useState('');
  const [itemTitle, setItemTitle] = useState('');

  const load = useCallback(() => {
    apiJson<{ meetings: MeetingRow[] }>(base).then(r => setRows(r.meetings)).catch(e => setRefused(errorMessage(e)));
  }, [base]);
  useEffect(load, [load]);

  const put = (m: MeetingRow) => setRows(rs => (rs || []).map(x => x.meeting_id === m.meeting_id ? m : x));
  const call = (url: string, method: 'GET' | 'POST' | 'PUT', body?: unknown, then?: (r: any) => void) => {
    setSaid('');
    apiJson(url, { method, body }).then(r => { if (then) then(r); else if (r && (r as MeetingRow).meeting_id) put(r as MeetingRow); else load(); })
      .catch(e => setSaid(errorMessage(e)));
  };

  if (refused) return <p role="alert" className="text-xs text-vital">{refused}</p>;
  if (!rows) return null;
  const m = rows.find(x => x.meeting_id === open);
  const mu = m ? `${base}/${encodeURIComponent(m.meeting_id)}` : '';
  return (
    <section aria-labelledby="meetings-head" className="space-y-4 mt-6">
      <h3 id="meetings-head" className={head}>Meetings</h3>
      <ul className="space-y-1" aria-label="Your meetings">
        {rows.length === 0 && <li className={small}>No meetings of yours in this entity.</li>}
        {rows.map(x => (
          <li key={x.meeting_id}>
            <button type="button" className={`text-xs ${x.meeting_id === open ? 'text-white font-bold' : 'text-slate-300'} underline`}
              aria-pressed={x.meeting_id === open} onClick={() => setOpen(x.meeting_id === open ? '' : x.meeting_id)}>
              {x.title} · {x.starts_at} · {x.state}
            </button>
          </li>
        ))}
      </ul>
      <form className="flex flex-wrap gap-2 items-end" onSubmit={e => {
        e.preventDefault();
        call(base, 'POST', { title: form.title, starts_at: form.starts_at,
          invitees: form.invitees.split(',').map(s => s.trim()).filter(Boolean), note_taker: form.note_taker.trim() || null },
          (r: MeetingRow) => { setRows(rs => [...(rs || []), r]); setOpen(r.meeting_id); });
      }}>
        <label className="text-xs text-slate-300">Title <input className={field} value={form.title} onChange={e => setForm({ ...form, title: e.target.value })} /></label>
        <label className="text-xs text-slate-300">Starts (UTC, 2026-12-20T10:00Z) <input className={field} value={form.starts_at} onChange={e => setForm({ ...form, starts_at: e.target.value })} /></label>
        <label className="text-xs text-slate-300">Invitees (seat ids) <input className={field} value={form.invitees} onChange={e => setForm({ ...form, invitees: e.target.value })} /></label>
        <label className="text-xs text-slate-300">Note-taker (seat id) <input className={field} value={form.note_taker} onChange={e => setForm({ ...form, note_taker: e.target.value })} /></label>
        <button type="submit" className={act} disabled={!form.title || !form.starts_at}>Call a meeting</button>
      </form>
      {m && (
        <article aria-label={`Meeting: ${m.title}`} className="rounded-xl border border-slate-800 bg-slate-950 p-4 space-y-3">
          <p className="text-xs text-white font-bold">{m.title} <span className="text-slate-500 font-normal">({m.kind}, {m.minutes_length} minutes, {m.state})</span></p>
          <p className={small}>Organiser: {m.organiser_label}{m.note_taker_label ? ` · note-taker: ${m.note_taker_label}` : ''}</p>
          <div>
            <p className={head}>Participants</p>
            <ul className="text-[11px] text-slate-300">
              {m.participants.map((p, i) => <li key={i}>{p.kind === 'AI' ? 'AI' : 'Person'}: {p.label} ({p.role})</li>)}
            </ul>
          </div>
          <div className="flex flex-wrap gap-3 items-center">
            <span className={small}>Your answer: {m.your_rsvp || 'none yet'}</span>
            <button type="button" className={act} onClick={() => call(`${mu}/rsvp`, 'PUT', { answer: 'going' })}>Going</button>
            <button type="button" className={act} onClick={() => call(`${mu}/rsvp`, 'PUT', { answer: 'not going' })}>Not going</button>
            <button type="button" className={act} disabled={m.you_joined} onClick={() => call(`${mu}/joined`, 'POST')}>
              {m.you_joined ? 'You said you joined' : 'I joined'}
            </button>
            {m.counts && <span className={small}>Going {m.counts.going} · not going {m.counts.not_going} · joined {m.counts.joined}</span>}
          </div>
          <div>
            <p className={head}>Agenda</p>
            {m.agenda.length === 0 && <p className={small}>No items yet.</p>}
            {m.you_organise && (
              <form className="flex gap-2 items-end" onSubmit={e => {
                e.preventDefault();
                call(`${mu}/agenda`, 'POST', { title: itemTitle, links: [] }, r => { put(r as MeetingRow); setItemTitle(''); });
              }}>
                <label className="text-xs text-slate-300">New item <input className={field} value={itemTitle} onChange={e => setItemTitle(e.target.value)} /></label>
                <button type="submit" className={act} disabled={!itemTitle.trim()}>Add to the agenda</button>
              </form>
            )}
            {m.agenda.map(it => (
              <div key={it.item_id} className="border-t border-slate-800 pt-2 mt-2 space-y-1">
                <p className="text-xs text-white">{it.title}</p>
                {it.links.map((l, i) => <p key={i} className={small}>{l.opens ? `${l.kind}: ${l.id}` : l.title}</p>)}
                {it.notes && <p className={small}>Notes (version {it.notes.version}): {it.notes.text}</p>}
                {m.you_take_notes && (
                  <div className="flex gap-2 items-end">
                    <label className="text-xs text-slate-300 flex-1">Notes
                      <textarea className={`${field} w-full`} value={notes[it.item_id] || ''}
                        onChange={e => setNotes({ ...notes, [it.item_id]: e.target.value })} />
                    </label>
                    <button type="button" className={act} disabled={!(notes[it.item_id] || '').trim()}
                      onClick={() => call(`${mu}/agenda/${it.item_id}/notes`, 'PUT', { text: notes[it.item_id] }, () => call(mu, 'GET'))}>Save notes</button>
                  </div>
                )}
                {it.decisions.map((d, i) => (
                  <p key={i} className={small}>
                    Proposed: {d.title} ({d.proposer_label}) - {d.change ? `change record ${d.change.cca_id}: ${d.change.status}${d.change.awaiting_board_ratification ? ', waiting for the Board' : ''}` : d.not_filed}
                  </p>
                ))}
                <button type="button" className={act} onClick={() => setItem(item === it.item_id ? '' : it.item_id)}>Propose a decision</button>
                <button type="button" className={act} disabled title={m.actions}>Add an action (not built yet: R05)</button>
                {item === it.item_id && (
                  <div className="flex flex-wrap gap-2 items-end">
                    <label className="text-xs text-slate-300">Title <input className={field} value={decision.title} onChange={e => setDecision({ ...decision, title: e.target.value })} /></label>
                    <label className="text-xs text-slate-300">Kind of change
                      <select className={field} value={decision.change_type} onChange={e => setDecision({ ...decision, change_type: e.target.value })}>
                        {CHANGE_TYPES.map(c => <option key={c} value={c}>{c}</option>)}
                      </select>
                    </label>
                    <label className="text-xs text-slate-300">What changes <input className={field} value={decision.description} onChange={e => setDecision({ ...decision, description: e.target.value })} /></label>
                    <button type="button" className={act} disabled={!decision.title || !decision.description}
                      onClick={() => call(`${mu}/agenda/${it.item_id}/decisions`, 'POST', decision, () => call(mu, 'GET'))}>
                      File through Change Control
                    </button>
                  </div>
                )}
              </div>
            ))}
          </div>
          <div className="space-y-1">
            <p className={head}>Minutes</p>
            {m.minutes ? (
              <p className="text-xs text-slate-200 whitespace-pre-wrap">{m.minutes.text}<span className="block text-[10px] text-slate-500">Adopted by {m.minutes.adopted_by_label}, {m.minutes.adopted_at}</span></p>
            ) : <p className={small}>No minutes adopted.</p>}
            {(m.you_organise || m.you_take_notes) && (
              <button type="button" className={act} onClick={() => call(`${mu}/draft-minutes`, 'POST', undefined, () => call(mu, 'GET'))}>
                Ask for an AI draft from the typed notes
              </button>
            )}
            {m.drafts.map(d => (
              <div key={d.draft_id} className="border border-slate-800 rounded-lg p-2">
                <p className="text-[10px] font-bold text-highlight">{d.label}</p>
                <p className="text-xs text-slate-300 whitespace-pre-wrap">{d.text}</p>
                {(m.you_organise || m.you_take_notes) && (
                  <div className="flex gap-2 items-end mt-1">
                    <label className="text-xs text-slate-300 flex-1">Minutes as you adopt them (blank: the draft as it is)
                      <textarea className={`${field} w-full`} value={adoptText} onChange={e => setAdoptText(e.target.value)} />
                    </label>
                    <button type="button" className={act}
                      onClick={() => call(`${mu}/minutes/adopt`, 'POST', { draft_id: d.draft_id, text: adoptText.trim() || null }, () => call(mu, 'GET'))}>
                      Adopt as minutes
                    </button>
                  </div>
                )}
              </div>
            ))}
          </div>
        </article>
      )}
      <p role="status" aria-live="polite" className={small}>{said}</p>
    </section>
  );
};

export default Meetings;
