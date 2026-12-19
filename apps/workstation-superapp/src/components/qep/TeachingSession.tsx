// G52 (W1916, W1917; P6.8 clauses 1-3) - LIVE TEACHING SESSIONS, HELD (H15, inside the teaching circle's hold H28).
// The circle's named teacher schedules a one-to-one or group session with learners of their own circle; the room is
// browser to browser on the platform's own network, through the live core's own hook (components/live/useLiveRoom.ts:
// every peer connection made with no ICE servers; a candidate that is not a host candidate is never sent); chat and captions are typed by people; the screen share and whiteboard are
// the live core's own components; shared materials are passage ids shown from their named source. Recording and
// transcription are held for every account, and the page says so in the server's words. Everything shown is read
// from /api/v1/qep/teaching and said as the server says it; a held answer is shown as it comes.
import React, { useCallback, useEffect, useRef, useState } from 'react';
import { ApiError, apiJson, errorMessage } from '../../lib/api';
import { ScreenShare } from '../live/ScreenShare';
import { useLiveRoom } from '../live/useLiveRoom';
import { Whiteboard } from '../live/Whiteboard';

interface Session { id: string; kind: string; title: string; starts_at: string; minutes: number; state: string; you: string | null; teacher: string; learners: number }
interface Held { hold: string; held: boolean; opens_when: string | null; recording: string; said: string }
interface Joined { peer_id: string; peers: string[]; relay: string; you: string }
interface Line { seq: number; kind: string; text: string; label: string }
interface Material { seq: number; kind: string; ref: string; label: string }

const head = 'text-[10px] font-black uppercase tracking-widest text-highlight';
const small = 'text-[11px] text-slate-400 leading-relaxed';
const act = 'text-[10px] font-bold text-aura underline disabled:text-slate-600 disabled:no-underline';
const field = 'bg-transparent border border-slate-600 rounded px-1 text-xs';

const Room: React.FC<{ s: Session; onLeft: () => void }> = ({ s, onLeft }) => {
  const base = `/api/v1/qep/teaching/${encodeURIComponent(s.id)}`;
  const [lines, setLines] = useState<Line[]>([]);
  const [materials, setMaterials] = useState<Material[]>([]);
  const [text, setText] = useState('');
  const [kind, setKind] = useState('chat');
  const [ref, setRef] = useState('');
  const [said, setSaid] = useState('');
  const seen = useRef(0);
  const { joined, join, leave: leaveRoom, shareScreen } = useLiveRoom<Joined>(`${base}/live`, setSaid);

  useEffect(() => {
    if (!joined) return undefined;
    const t = window.setInterval(() => {
      apiJson<{ lines: Line[] }>(`${base}/live/lines?since=${seen.current}`).then(r => {
        const got = Array.isArray(r?.lines) ? r.lines : [];
        if (got.length) { seen.current = got[got.length - 1].seq; setLines(l => [...l, ...got].slice(-100)); }
      }).catch(e => setSaid(errorMessage(e)));
      apiJson<{ materials: Material[] }>(`${base}/live/materials`).then(r => setMaterials(Array.isArray(r?.materials) ? r.materials : [])).catch(e => setSaid(errorMessage(e)));
    }, 1500);
    return () => window.clearInterval(t);
  }, [joined, base]);

  const leave = () => leaveRoom(onLeft);

  const say = (ev: React.FormEvent) => {
    ev.preventDefault();
    if (!text.trim()) return;
    apiJson(`${base}/live/lines`, { method: 'POST', body: { kind, text } }).then(() => setText('')).catch(e => setSaid(errorMessage(e)));
  };

  return (
    <div className="space-y-2" aria-label={`Session ${s.title}`}>
      {!joined ? (
        <button type="button" className={act} onClick={() => { void join(); }}>Join with audio</button>
      ) : (
        <>
          <p className={small} data-testid="teaching-relay">{joined.relay}</p>
          <button type="button" className={act} onClick={leave}>Leave</button>
          <ScreenShare base={`${base}/live`} onTrack={shareScreen} />
          <Whiteboard base={`${base}/live`} leads={joined.you === 'teacher'} />
          <p className={head}>Chat and captions (typed by people)</p>
          <ul className="space-y-1">{lines.map(l => <li key={l.seq} className="text-[11px] text-slate-300">{l.kind === 'caption' ? 'Caption' : 'Chat'} · {l.label}: <bdi dir="auto">{l.text}</bdi></li>)}</ul>
          <form className="flex gap-2 items-center" onSubmit={say}>
            <select aria-label="Line kind" value={kind} onChange={e => setKind(e.target.value)} className={field}><option value="chat">Chat</option><option value="caption">Caption</option></select>
            <input aria-label="Your line" value={text} maxLength={500} onChange={e => setText(e.target.value)} className={field} />
            <button type="submit" className={act}>Send</button>
          </form>
          <p className={head}>Shared materials</p>
          <ul>{materials.map(m => <li key={m.seq} className="text-[11px] text-slate-300">{m.kind} {m.ref} · {m.label}</li>)}</ul>
          {joined.you === 'teacher' && (
            <form className="flex gap-2 items-center" onSubmit={ev => { ev.preventDefault(); apiJson(`${base}/live/materials`, { method: 'POST', body: { kind: 'passage', ref } }).then(() => setRef('')).catch(e => setSaid(errorMessage(e))); }}>
              <input aria-label="Passage id" placeholder="surah:ayah" value={ref} maxLength={7} onChange={e => setRef(e.target.value)} className={field} />
              <button type="submit" className={act}>Share a passage</button>
            </form>
          )}
        </>
      )}
      <button type="button" className={act} onClick={() => apiJson(`${base}/records/capture`, { method: 'POST' }).catch(e => setSaid(errorMessage(e)))}>Record this session</button>
      <p role="status" aria-live="polite" className={small}>{said}</p>
    </div>
  );
};

export const TeachingSession: React.FC<{ signedIn: boolean }> = ({ signedIn }) => {
  const [sessions, setSessions] = useState<Session[]>([]);
  const [held, setHeld] = useState<Held | null>(null);
  const [refused, setRefused] = useState('');
  const [open, setOpen] = useState<string | null>(null);
  const [form, setForm] = useState({ kind: 'one_to_one', learners: '', starts_at: '', minutes: 45, title: '' });
  const [said, setSaid] = useState('');

  const load = useCallback(() => {
    if (!signedIn) return;
    apiJson<{ sessions: Session[]; held: Held }>('/api/v1/qep/teaching').then(r => {
      setSessions(Array.isArray(r?.sessions) ? r.sessions : []);
      setHeld(r?.held ?? null);
      setRefused('');
    }).catch(e => setRefused(e instanceof ApiError ? e.detail : errorMessage(e)));   // the server's own words
  }, [signedIn]);
  useEffect(load, [load]);

  if (!signedIn) return null;
  if (refused) return <section aria-label="Live teaching"><p className={head}>Live teaching</p><p role="alert" className="text-xs text-vital">{refused}</p></section>;
  const schedule = (ev: React.FormEvent) => {
    ev.preventDefault();
    apiJson('/api/v1/qep/teaching', { method: 'POST', body: { ...form, learners: form.learners.split(',').map(x => x.trim()).filter(Boolean) } })
      .then(() => { setSaid('Scheduled.'); load(); }).catch(e => setSaid(errorMessage(e)));
  };
  return (
    <section className="space-y-2" aria-label="Live teaching">
      <p className={head}>Live teaching</p>
      {held && <p className={small} data-testid="teaching-held">{held.said} Held ({held.hold}) until {held.opens_when}. {held.recording}</p>}
      {sessions.length === 0 && <p className={small}>No teaching session is scheduled for you.</p>}
      <ul className="space-y-2">
        {sessions.map(s => (
          <li key={s.id} className="text-xs text-slate-300">
            {s.title} · {s.kind === 'one_to_one' ? 'one-to-one' : 'group'} · {s.starts_at} for {s.minutes} minutes · {s.state} · teacher: {s.teacher}
            {s.state === 'scheduled' && (open === s.id
              ? <Room s={s} onLeft={() => setOpen(null)} />
              : <button type="button" className={`${act} ms-2`} onClick={() => setOpen(s.id)}>Open</button>)}
          </li>
        ))}
      </ul>
      <form className="flex flex-wrap gap-2 items-center" onSubmit={schedule} aria-label="Schedule a session">
        <select aria-label="Kind" value={form.kind} onChange={e => setForm({ ...form, kind: e.target.value })} className={field}><option value="one_to_one">One-to-one</option><option value="group">Group</option></select>
        <input aria-label="Learners" placeholder="learners, comma separated" value={form.learners} onChange={e => setForm({ ...form, learners: e.target.value })} className={field} />
        <input aria-label="Starts at" placeholder="YYYY-MM-DDTHH:MMZ" value={form.starts_at} onChange={e => setForm({ ...form, starts_at: e.target.value })} className={field} />
        <input aria-label="Title" value={form.title} maxLength={120} onChange={e => setForm({ ...form, title: e.target.value })} className={field} />
        <button type="submit" className={act}>Schedule (the circle's teacher)</button>
      </form>
      <p role="status" aria-live="polite" className={small}>{said}</p>
    </section>
  );
};

export default TeachingSession;
